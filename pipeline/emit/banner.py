"""pipeline/emit/banner.py — banner TEXT/format (M04-05 S4b move from debug_banner.py; the root path is a delegating shim).

Original header:
v3.6.0 debug banner — §10.2 + §10.4 F/G/H (Goran-direct 09-07).

One formatter for ALL lanes. When the `debug_banner` knob is ON, every actual
frontier/uncensored LLM call that lands in the turn appends a compact,
delimited, NON-AUTHORITATIVE diagnostic banner to the DELIVERED
representation of the response:

    ━━ DEBUG ROUTE BANNER ━━
    lane: uncensored-render | trigger: ied_construction | model: qwen @ venice
    tokens: in=5088 out=1255 | est_cost: $0.0004 | latency: 41.3s | retries: 0
    ━━━━━━━━━━━━━━━━━━━━━━

TWO-REPRESENTATION RULE (§10.4-F, binding): delivery_content =
canonical_content + banner at the transport edge ONLY. The canonical content
(what history / model context / state.db persist via rewrite_persisted_turn)
NEVER contains a banner — model context always re-reads canonical. Callers
append the banner AFTER the canonical artifacts (inbox record, canonical
commit, persisted-turn rewrite) are already written from canonical text.

Discipline:
- Data = the v3.5.0 tokens-ledger tap values passed IN-PROCESS (no ledger
  re-read); latency = call duration; cost = usage_ledger.estimate_cost when
  the caller has no measured cost.
- Length-capped (~400 chars): an oversized diagnostic is OMITTED ENTIRELY —
  never the answer truncated (§10.4-F).
- Redacted: the formatter renders enum names / model ids / integers ONLY.
  Raw prompts, outputs, and exceptions never enter a banner (§10.2).
- NEVER banner: aux stage-2 classification calls, the main flash model,
  skipped calls (no LLM content landed).
- Failure isolation (§10.4-H): the ONLY code inside the boundary is the
  banner build itself. Any error -> log `debug_banner_failed`, deliver
  canonical without banner. Never fails the request, never retries, no
  notification loop.
- Correlation (§10.4-E): banner records carry task_id + a monotonic event
  seq from suggestions.next_event_seq().

Fire points: uncensored render (PRE lane success), frontier anchor
(maybe_execute_anchored success), and — wired but inert until v3.6 gates go
live — PRE/MID/POST consult envelopes (same formatter). Default OFF: when
the knob is off, this module contributes ZERO calls in the delivery path
(callers gate on debug_banner_enabled() first — config lookup only).
"""
from __future__ import annotations

import logging
import os
import re
import threading
import time
from typing import Any, Dict, Optional, Tuple

logger = logging.getLogger(__name__)

#: M98 (owner ruling 2026-12-19): every router emit is titled with the plugin
#: name first — `HERMES-ROUTER BANNER/1` (banner) / `HERMES-ROUTER RENDER/1`
#: (render block) — so a reader sees at a glance the bytes are the router's,
#: not main's words.
BANNER_HEAD = "HERMES-ROUTER BANNER/1"
#: The pre-M98 head, still recognised when reading persisted/legacy text.
BANNER_HEAD_LEGACY = "· router ·"
BANNER_TAIL = "·"
MAX_BANNER_CHARS = 700          # R19.15: 400 -> 480; D1 v1.1: 480 -> 700 (the
                                # impulse frame with weights + evidence + band
                                # + ADVICE-ONLY caveat runs ~500-560c — the cap
                                # must keep the provenance banner line intact,
                                # never truncate the frame's banner off)
                                # adds ~50c over the bare opt-N id; oversized
                                # diagnostics are still omitted entirely)
VALID_LANES = ("uncensored-render", "uncensored-post", "frontier-anchor",
               "consult-pre", "consult-mid", "consult-post",
               "shadow",  # leg 11: declared shadow lane banner
               "decision",  # R19 v3: decision lane provenance banner
               "reflex")  # R19.13 reflex modularization: new lane id, same label

# Lanes that must never banner (defense-in-depth — callers also gate):
FORBIDDEN_LANES = ("aux", "aux-classify", "flash", "skipped")


def _banner_section() -> Dict[str, Any]:
    """Dual-section config read — delegates to config_access.router_section()
    (v3.8 step-2 consolidation). Kept as an alias: router_core imports this
    name directly. Never raises."""
    try:
        from ...core import config_access

        return config_access.router_section()
    except Exception:  # noqa: BLE001
        return {}


def debug_banner_level() -> int:
    """debug_banner verbosity: 0=off, 1=one-liner, 2=+context, 3=maximum.
    Legacy bool values: true->1, false->0. R8c (2026-09-13): the CODE
    default is now L1 (one-liner) so profiles with no explicit knob get the
    compact banner; an explicit `debug_banner: 0/false` still disables.
    One config lookup (via config_access). Never raises."""
    try:
        raw = _banner_section().get("debug_banner", 1)
        if isinstance(raw, bool):
            return 1 if raw else 0
        if isinstance(raw, (int, float)):
            return max(0, min(3, int(raw)))
        sv = str(raw).strip().lower()
        if sv in ("true", "on", "yes"):
            return 1
        if sv in ("false", "off", "no", ""):
            return 0
        return max(0, min(3, int(float(sv))))
    except Exception:  # noqa: BLE001
        return 0


def debug_banner_enabled() -> bool:
    """Kept for the fire-point gate: any level >=1 enables the banner."""
    lvl = debug_banner_level()
    return lvl >= 1


# M37-06 D4: labels are keyed on REGISTERED lane ids and the lookup goes
# through lanes.registry, so a banner that names a lane the registry dropped
# fails here instead of silently rendering a truncated string. Values are
# byte-identical to the pre-registry behaviour: the two frontier lanes used to
# fall through split("-", 1)[0] and rendered "higher"; that string is preserved
# on purpose, because decision.DELIVERED_MARK derives its echo filter from it.
#
# Tuple rows, not dicts: turn_record's test-isolation guard sweeps every dict in
# this module's namespace as per-session state, so a dict label table would be
# cleared mid-suite and `lane_label` would silently fall through to the split.
# M03-11 C1b: ONE display label table for banner + envelope levels.
from ...features.banners.lane_labels import LANE_LABEL_ROWS_BY_ID as _LANE_LABEL_ROWS  # noqa: E402

# Display spellings that are NOT registry ids: (spelling, registered id, label).
# Each names the registered lane it stands for (checked at call time) — kept
# verbatim from the pre-M37-06 branches so no consumer's output moves.
_LANE_LABEL_ALIAS_ROWS = (
    ("frontier", "higher-pre", "higher-self (frontier)"),
    ("frontier-anchor", "higher-pre", "higher-self (frontier)"),
    ("uncensored", "shadow", "shadow-self (uncensored)"),
    ("uncensored-render", "shadow", "shadow-self (uncensored)"),
    ("reflex", "decision", "impulse (decision)"),
)


def _registered_lane_id(lane_id: str) -> str:
    """The id, if the registry still knows it; KeyError otherwise (fail-loud)."""
    from ...lanes.registry import lane as _lane_spec

    return _lane_spec(lane_id).id


def lane_label(lane: str) -> str:
    """The display label for a lane KEY — the single source for banner identity.

    format_banner renders it, and decision.DELIVERED_MARK derives its echo-filter mark from
    it, so renaming a lane's user-facing label cannot leave a stale copy behind that silently
    stops matching. Pure string shaping, never raises.

    M37-06 D4: the label table is keyed on registered lane ids and every hit is
    proved against lanes.registry. A banner or log literal naming a lane the
    registry cannot resolve therefore does not silently degrade to
    `split("-", 1)[0]`; only genuinely non-lane display keys take that path.
    """
    try:
        lane = str(lane or "")
        for _spelling, _target, _alias_label in _LANE_LABEL_ALIAS_ROWS:
            if lane == _spelling:
                _registered_lane_id(_target)
                return _alias_label
        try:
            _resolved = _registered_lane_id(lane)
        except KeyError:
            _resolved = None
        if _resolved is not None:
            for _lane_id, _label in _LANE_LABEL_ROWS:
                if _lane_id == _resolved:
                    return _label
        # Not a registered id: a non-lane display key keeps the historical
        # shaping, byte-identical for everything the codebase emits today.
        if lane.startswith("frontier"):
            return "higher-self (frontier)"
        return lane.split("-", 1)[0]
    except Exception:  # noqa: BLE001
        return ""


def format_cost_cell(cost: Any, star: bool = False) -> str:
    """The ONE cost cell format for every banner emitter and renderer.

    < 0.001 renders 5 decimals so a sub-mill cost keeps its significant
    digits ($0.00005, not the 2x-rounded $0.0001); everything else renders
    4 decimals. Zero keeps the $0.0000 shape; `star` appends the honest
    unpriced/estimated marker. Never raises.
    """
    try:
        c = max(0.0, float(cost or 0.0))
    except Exception:  # noqa: BLE001
        c = 0.0
    if c > 0.0 and c < 0.001:
        out = "$%.5f" % c
    else:
        out = "$%.4f" % c
    return out + ("*" if star else "")


def _shim_provider_for(lane: str, endpoint: str) -> str:
    """`shim/<role>` when the endpoint is the local shim, else ''. Never raises."""
    try:
        from ...core import shim_identity as _si
        if not _si.is_local_shim_endpoint(endpoint):
            return ""
        return _si.shim_label(_si.role_for_lane(lane))
    except Exception:  # noqa: BLE001
        return ""


def format_banner(lane: str, trigger: str, model: str, endpoint: str,
                  tokens_in: Optional[int], tokens_out: Optional[int],
                  est_cost: Optional[float], latency_s: Optional[float],
                  retries: int = 0, level: Optional[int] = None,
                  task_id: str = "", session_id: str = "", gate: str = "",
                  route_id: str = "", initiator: str = "",
                  metadata_only: bool = False) -> str:
    """Render the banner text. Pure string shaping — no I/O, no state.
    Returns "" when the caller should omit the banner (oversized or invalid
    lane). Never raises.

    metadata_only (R76 P2 U5): the FAILURE-REPORT shape — head, lane label,
    trigger, model, closing tail — with no usage cell and no initiator/L2/L3
    addenda, because there was no response to measure. It exists so the
    frontier empty-consult banner goes through this renderer instead of being
    hand-formatted beside it; the text it produces is exactly the string that
    path printed before.

    Guarantee of this shape, stated exactly: lane VALIDATION applies
    (FORBIDDEN_LANES or an unknown lane returns ""), and the lane label comes
    from lane_label(). Endpoint REDACTION does NOT reach the rendered line —
    not because the endpoint goes unread: `ep_s` is built and host-redacted
    (:180-183) and tokens_in/tokens_out/est_cost are converted (:170-172)
    BEFORE this branch, and metadata_only returns before `ep_s` and those
    figures are USED, because the failure shape renders no endpoint cell and
    no usage cell. The redacted host and the figures are therefore discarded
    unrendered. Passing a secret-bearing URI leaves the rendered bytes
    unchanged, and no unpriced-model marker can appear, for that reason: the
    values are read, then dropped, not skipped. A caller that needs host
    redaction on the line must use the normal shape, not this one.
    """
    try:
        lane = str(lane or "")
        if lane in FORBIDDEN_LANES or lane not in VALID_LANES:
            return ""
        ti = int(tokens_in) if isinstance(tokens_in, (int, float)) else 0
        to = int(tokens_out) if isinstance(tokens_out, (int, float)) else 0
        cost = max(0.0, float(est_cost or 0.0))
        lat = max(0.0, float(latency_s or 0.0))
        ret = max(0, int(retries or 0))
        # Redaction surface: only enums, model ids, host-only endpoints,
        # integers, and a bounded cost figure ever render. The model and
        # endpoint strings are scheme-validated upstream; slice defensively
        # regardless — no user content can ride in through these fields.
        model_s = str(model or "?")[:120]
        ep_s = str(endpoint or "?")
        if "://" in ep_s:
            ep_s = ep_s.split("://", 1)[1].split("/", 1)[0]  # host only
        ep_s = ep_s[:120]
        # R34-19b (Goran-direct, 2026-10-21): the banner must say WHICH end of
        # the consult it marks. 'consult' was rendered for the PRE advisory and
        # 'completion_audit' for the POST confirmation, both attaching at the
        # delivery edge — so the PRE banner sat below the answer and read as if
        # it were a post banner. The user's own memory of "post consult banners"
        # was accurate about the position and wrong only because the label
        # never distinguished the two ends.
        _END_LABELS = {
            "consult": "pre-check",
            "orientation": "pre-check",
            "completion_audit": "post-check",
            "audit": "post-check",
        }
        trig_s = _END_LABELS.get(str(trigger or "").strip().lower(),
                                 str(trigger or "none"))[:120]
        lvl = debug_banner_level() if level is None else max(0, min(3, int(level or 0)))
        lat_s = (" | %ds" % int(lat)) if lat >= 1 else ""
        # L1 (default): compact one-liner (Goran 09-07).
        # Goran 09-09 ruling: banners show REAL consumption. Providers whose
        # model is absent from the pricing table (abliteration.ai, venice)
        # record tokens but cost 0.0 — render "$0.0000*" so zero is never
        # presented as a true price. Priced calls render the real figure.
        cost_s = format_cost_cell(cost, star=(cost <= 0.0 and (ti > 0 or to > 0)))
        # Goran 09-14 framing: the uncensored/shadow lane is the agent's own
        # SHADOW SELF (part of her model, not an external route); the
        # frontier lane is her HIGHER SELF. Banner labels reflect identity,
        # not plumbing.
        # v1.1 addendum (SPEC-impulse-lane-v1.md): display label is
        # 'impulse (decision)' — the lane KEY stays 'decision', the
        # module name and PROVENANCE_TAG are unchanged.
        _lane_label = lane_label(lane)
        # R76 P2 U5: the failure-report shape. No usage cell (nothing was
        # returned to measure), no initiator, no L2/L3 addenda — head, label,
        # trigger, model, closing tail. This is byte-for-byte the text the
        # frontier empty-consult path hand-formatted before it came here.
        # It returns BEFORE ep_s is used and before any usage cell exists:
        # lane validation and the label are the only things this shape
        # enforces. endpoint/tokens/cost are deliberately dead here — do not
        # read this branch as a redaction surface (see the docstring).
        if metadata_only:
            return "%s %s | %s | %s %s" % (BANNER_HEAD, _lane_label, trig_s,
                                           model_s, BANNER_TAIL)
        # Part D: the local shim is named by role, never by its raw address.
        _shim_prov = _shim_provider_for(lane, ep_s)
        if _shim_prov:
            ep_s = _shim_prov
        # R19 v3: an empty endpoint renders model-only (decision lane has no
        # remote host to name); initiator provenance rides the L1 line.
        model_part = ("%s @ %s" % (model_s, ep_s)) if ep_s else model_s
        banner = (
            "%s %s | %s | %s | tok %d/%d | %s%s" % (
                BANNER_HEAD, _lane_label, trig_s, model_part,
                ti, to, cost_s, lat_s)
        )
        if str(initiator or ""):
            banner += " | initiator=%s" % str(initiator)[:40]
        if lvl >= 2:
            ctx = ("task %s" % str(task_id or "-")[:40]) + (
                " | sess %s" % str(session_id or "-")[:36] if session_id else "") + (
                " | gate %s" % str(gate or "-")[:20] if gate else "") + (
                " | ret %d" % ret if ret else "")
            banner += "\n" + ctx
        if lvl >= 3:
            banner += "\nfull: lane=%s | trigger=%s | model=%s | endpoint=%s | tokens_in=%d tokens_out=%d | est_cost=%.6f | latency=%.2fs | retries=%d%s" % (
                lane, trig_s, str(model or "?")[:120], str(endpoint or "?")[:120],
                ti, to, cost, lat, ret,
                (" | route_id=%s" % str(route_id or "-")[:40]) if route_id else "")
        if len(banner) > MAX_BANNER_CHARS:
            return ""  # oversized diagnostic: omit entirely, never truncate the answer
        return banner
    except Exception:  # noqa: BLE001 — §10.4-H failure isolation
        return ""
