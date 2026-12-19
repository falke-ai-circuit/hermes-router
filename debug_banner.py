"""v3.6.0 debug banner — §10.2 + §10.4 F/G/H (Goran-direct 09-07).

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
  cap_blocked/skipped calls (no LLM content landed).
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
FORBIDDEN_LANES = ("aux", "aux-classify", "flash", "cap_blocked", "skipped")


def _banner_section() -> Dict[str, Any]:
    """Dual-section config read — delegates to config_access.router_section()
    (v3.8 step-2 consolidation). Kept as an alias: router_core imports this
    name directly. Never raises."""
    try:
        from . import config_access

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
_LANE_LABEL_ROWS = (
    ("shadow", "shadow-self (uncensored)"),
    ("higher-pre", "higher"),
    ("higher-post", "higher"),
    ("decision", "impulse (decision)"),
)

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
    from .lanes.registry import lane as _lane_spec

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
        from .core import shim_identity as _si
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


def build_banner_record(lane: str, task_id: str, **fields: Any) -> Dict[str, Any]:
    """Route-log record for a banner append: task_id + monotonic event seq
    (§10.4-E) + the same bounded fields the banner rendered. Never raises."""
    try:
        from . import suggestions

        rec: Dict[str, Any] = {
            "event_detail": "debug_banner",
            "lane": str(lane or "")[:40],
            "task_id": str(task_id or "")[:40],
            "event_seq": suggestions.next_event_seq(),
        }
        for k in ("trigger", "model", "tokens_in", "tokens_out", "est_cost",
                  "latency_s", "retries", "session_id", "gate", "route_id"):
            if k in fields and fields[k] is not None:
                v = fields[k]
                if isinstance(v, float):
                    rec[k] = round(v, 6)
                elif isinstance(v, int):
                    rec[k] = v
                else:
                    rec[k] = str(v)[:60]
        return rec
    except Exception:  # noqa: BLE001
        return {}


# --- §10.4 anchor-banner delivery parking — OWNERSHIP MOVED (P5) ----------
# park / consume / expire / capture-fallback now live in
# features/banners/lifecycle.py (BannerLifecycle, proposal §2.2). The
# imperative bodies were transplanted verbatim; these thin delegates keep
# the historical names for the call sites and the test suite. The state
# dicts stay HERE (the live test surface) and the lifecycle operates on
# them — behavior byte-identical (Binding 1).
_ANCHOR_BANNERS: Dict[str, str] = {}
_ANCHOR_BANNER_MAX = 32

_MAX_PARK_SEGMENTS = 4
_ANCHOR_TASKS: Dict[str, list] = {}
_ANCHOR_SEGS: Dict[str, list] = {}

# --- R33f-A banner semaphore ------------------------------------------------
# Park records scoped (session_id, event_seq) + TTL = ONE delivery, consumed
# once at the POST attach (conductor brief; live evidence: a stale 19:35
# frontier banner leaked to 4 later turns and double-appended on shadow
# renders — session 20261006_190903_c82cbbcc). The record rides the slot:
# park -> record(event_seq, parked_at); consume -> record dies with the slot;
# a not-landed attach is DROPPED fail-loud (banner_semaphore_expired), never
# re-parked into later turns. claim_banner_ownership lets an uncensored-render
# turn (which appends its OWN fresh banner) release the slot BEFORE any anchor
# consume. Wrong-session touches are structurally impossible: every map is
# keyed by the exact session id and never read across keys.
_PARK_RECORDS: Dict[str, Dict[str, Any]] = {}
_PARK_RECORDS_MAX = 64
# R34-15 item 2: `banner_semaphore_expired` claimed an expiry nothing
# measured (the same mislabelling class as `advisory_chars`). The real
# condition is "the park did not land" -> named for what it is. The old
# constant name stays as an alias so importers do not break; the EMITTED
# event is `banner_park_dropped` with a reason.
BANNER_PARK_DROPPED_EVENT = "banner_park_dropped"
BANNER_PARK_RETAINED_EVENT = "banner_park_retained"
BANNER_OWNERSHIP_CLAIMED_EVENT = "banner_ownership_claimed"


def _next_park_event_seq() -> int:
    """Monotonic event seq for the park record (§10.4-E correlation)."""
    try:
        from . import suggestions

        return int(suggestions.next_event_seq())
    except Exception:  # noqa: BLE001 — a record id must never break a park
        return 0


def _record_park(session_id: str, task_id: str = "") -> None:
    """Register the one-delivery semaphore record for a LIVE park. Bounded
    FIFO; never raises; no-op on an empty session id."""
    try:
        sid = str(session_id or "")
        if not sid:
            return
        while len(_PARK_RECORDS) >= _PARK_RECORDS_MAX:
            _PARK_RECORDS.pop(next(iter(_PARK_RECORDS)), None)
        # R34-15: the park is scoped to the TURN it belongs to. turn_no is
        # the advisory_consumption ledger counter (one user ask = one turn);
        # it is the retention discriminator — same turn -> the banner survives
        # a mid-turn capture failure, later turn -> it is dropped undelivered.
        _turn = 0
        # R34-18 residual 2: the park also carries the IDENTITY of the ask it
        # belongs to. The turn counter drifts (a duplicate transform pass over
        # the same message increments it), so `park_turn < current_turn` alone
        # cannot prove a turn closed; the ask signature can. Same signature at
        # delivery time = the same turn, still delivering.
        _ask_sig = ""
        try:
            from . import advisory_consumption as _ac

            _turn = int(_ac.turn_no(sid) or 0)
            _ask_sig = str(_ac.open_signal(sid) or "")
        except Exception:  # noqa: BLE001 — a stamp must never break a park
            _turn = 0
            _ask_sig = ""
        _PARK_RECORDS[sid] = {
            "event_seq": _next_park_event_seq(),
            "parked_at": time.time(),
            "task_id": str(task_id or "")[:40],
            "turn_no": _turn,
            "ask_sig": _ask_sig[:40],
        }
    except Exception:  # noqa: BLE001 — record failure never breaks the park
        pass


def park_record(session_id: str) -> Dict[str, Any]:
    """The parked banner's semaphore record for this session ({}) when none.
    Scoped (session_id, event_seq) per the R33f-A contract."""
    try:
        rec = _PARK_RECORDS.get(str(session_id or ""))
        return dict(rec) if isinstance(rec, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def _lifecycle():
    """The BannerLifecycle singleton (banner ownership, P5)."""
    from .features.banners.lifecycle import LIFECYCLE

    return LIFECYCLE


def park_anchor_banner(session_id: str, banner_text: str,
                       task_id: str = "") -> None:
    """Delegate: BannerLifecycle.park for the registered "anchor" kind.
    Semantics (R9d per-task replace, R19.16 stack, identical re-park
    dedupe, bounded map) are the kind's stack_policy data — unchanged.
    R33f-A: a LIVE park (the slot now carries this banner) registers the
    one-delivery semaphore record scoped (session_id, event_seq); a no-op
    park (empty text, once-policy loser, dedupe) leaves the PRIOR record
    intact — the prior banner still owns the one delivery."""
    try:
        from .features.banners import kinds as _bk

        _lifecycle().park(_bk.get("anchor"), session_id, task_id, banner_text)
        try:
            # ONE banner per turn (Goran 2026-10-30): the fire-time hook every
            # lane already shares also REGISTERS its segment into the turn
            # record. Emission happens once, at the delivery boundary.
            from .features.banners import turn_record as _turn

            _turn.register(session_id, banner_text, kind="anchor")
        except Exception:  # noqa: BLE001 — registration never breaks a park
            pass
        try:
            sid = str(session_id or "")
            seg = str(banner_text or "").strip()[:MAX_BANNER_CHARS]
            live = _ANCHOR_BANNERS.get(sid, "")
            if seg and (live == seg or seg in live):
                _record_park(sid, task_id)
        except Exception:  # noqa: BLE001 — record never breaks the park
            pass
    except Exception:  # noqa: BLE001
        pass


_TASK_BANNER_PARTS: Dict[str, Dict[str, str]] = {}


def park_task_banner(session_id: str, task_id: str, leg: str,
                     banner_text: str) -> None:
    """R78U M45-25: ONE aggregated banner per task carrying BOTH legs.

    The contract forbids two separate consult banners for one task. Each leg
    registers its segment here instead of parking directly; the composed text
    (pre then post) is parked under the SAME task_id, so the lifecycle's R9d
    per-task replace branch keeps exactly ONE segment for that task — the
    aggregation is a property of the store, not a second banner.

    Never raises; a park failure leaves the previous slot untouched.
    """
    try:
        sid = str(session_id or "")
        tid = str(task_id or "")
        key = "%s\x00%s" % (sid, tid)
        seg = str(banner_text or "").strip()
        if not seg:
            return
        slot = _TASK_BANNER_PARTS.get(key)
        if not isinstance(slot, dict):
            slot = {}
            if len(_TASK_BANNER_PARTS) > 256:
                _TASK_BANNER_PARTS.pop(next(iter(_TASK_BANNER_PARTS)), None)
            _TASK_BANNER_PARTS[key] = slot
        slot[str(leg or "")] = seg
        parts = [slot.get("pre") or "", slot.get("post") or ""]
        composed = "\n".join(p for p in parts if p) or seg
        park_anchor_banner(sid, composed, task_id=tid)
    except Exception:  # noqa: BLE001 — banner must never break a turn
        pass


def consume_parked_banner(session_id: str) -> str:
    """Delegate: BannerLifecycle.consume for the "anchor" kind.
    R33f-A consume-once: the semaphore record dies WITH the slot — one
    delivery total. Wrong-session is a silent miss (never another
    session's key)."""
    try:
        from .features.banners import kinds as _bk

        try:
            _PARK_RECORDS.pop(str(session_id or ""), None)
        except Exception:  # noqa: BLE001
            pass
        return _lifecycle().consume(_bk.get("anchor"), session_id, "",
                                    "claim_release")
    except Exception:  # noqa: BLE001
        return ""


def claim_banner_ownership(session_id: str, edge: str = "") -> bool:
    """R33f-A ownership claim: an uncensored-render turn appends its OWN
    fresh banner, so it claims the parked semaphore BEFORE any anchor
    consume — the parked slot is released WITHOUT attaching (a stale or
    duplicate banner can never double-append onto the render's own
    banner). Returns True when a parked banner was claimed (consumed and
    dropped, by design, with a `banner_ownership_claimed` route event).
    Never raises; wrong-session touches are silent misses."""
    try:
        sid = str(session_id or "")
        had = bool(_ANCHOR_BANNERS.get(sid))
        if had:
            from .features.banners import kinds as _bk

            _lifecycle().consume(_bk.get("anchor"), sid, "", "claim_release")
        _PARK_RECORDS.pop(sid, None)
        if had:
            # The claimed banner is released WITHOUT attaching — it must not
            # resurface through the turn record at a later delivery edge.
            try:
                from .features.banners import turn_record as _turn_claim

                _turn_claim.reset(sid)
            except Exception:  # noqa: BLE001 — claim never breaks delivery
                pass
            try:
                from .core import telemetry as _tlm

                _tlm.log_route("POST",
                               event_detail=BANNER_OWNERSHIP_CLAIMED_EVENT,
                               edge=str(edge or "")[:40], session_id=sid)
            except Exception:  # noqa: BLE001 — telemetry never breaks delivery
                pass
        return had
    except Exception:  # noqa: BLE001
        return False


# --- M33 (operator ruling 2026-11-01): the frontier PRE leg is HELD ---------
# Retained park/segment-store helpers (§4.3): they read the parked block to
# decide whether a PRE leg is still waiting for its POST leg. They never
# produce text for a body.
_FRONTIER_LINE_MARK = "higher-self (frontier)"


def frontier_leg_counts(text: str) -> "tuple":
    """(pre_legs, post_legs) counted in a banner block — M33.

    A leg is counted by what its trigger cell SAYS it is: `pre-check` is the
    PRE consult that runs at turn start, `post-check` the confirmation at turn
    close. Anything else is a one-shot measurement with no second leg coming
    and is never counted, so it can never be held. Never raises; (0, 0) when
    nothing parses.
    """
    pre = post = 0
    try:
        for line in str(text or "").splitlines():
            if _FRONTIER_LINE_MARK not in line:
                continue
            cells = [c.strip().lower() for c in line.split("|")]
            trig = cells[1] if len(cells) > 1 else ""
            if trig.startswith("post-check"):
                post += 1
            elif trig.startswith("pre-check"):
                pre += 1
        return pre, post
    except Exception:  # noqa: BLE001
        return 0, 0


def frontier_pre_only(text: str) -> bool:
    """True when a block carries frontier PRE legs and no POST leg yet."""
    pre, post = frontier_leg_counts(text)
    return pre > 0 and post == 0


def frontier_pre_hold(session_id: str) -> bool:
    """M33: is this turn's parked frontier leg still waiting for its POST leg?

    Release is by evidence, not guesswork: a turn that closed with no POST leg
    (`advisory_consumption.turn_closed`) delivers the PRE banner unchanged —
    pre-only is a normal turn, not an error. Never raises; False means "deliver
    as usual".
    """
    try:
        block = _ANCHOR_BANNERS.get(str(session_id or ""), "")
        if not block or not frontier_pre_only(block):
            return False
        from . import advisory_consumption as _ac

        return not _ac.turn_closed(session_id)
    except Exception:  # noqa: BLE001
        return False


from .features.banners.lifecycle import LIFECYCLE as _LIFECYCLE  # noqa: E402

_CAPTURE_FB_LOCK = _LIFECYCLE._CAPTURE_FB_LOCK          # shared module lock
_CAPTURE_FB_INFLIGHT = _LIFECYCLE._CAPTURE_FB_INFLIGHT  # shared semaphore

