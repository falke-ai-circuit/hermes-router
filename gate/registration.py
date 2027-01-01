"""R23 leg 3 — plugin registration/wiring, lifted verbatim from the plugin
root `__init__.py` (v5 size-debt close-out; pure move, zero body edits).

The hub keeps thin delegating stubs (`register`, `__getattr__`, the on_*
re-exports) so the patch surface (`plugin.<name>`) and the gateway
registration contract are unchanged.
"""
from __future__ import annotations

import functools
import hashlib
import logging
import os
import sys as _sys
import time
from typing import Any, Dict

from ..kernel.contracts import ports as _ports

from . import orchestration
from . import turn_close
from ..pipeline import deliver as _dd

# The hub logger is the PLUGIN ROOT module's logger — the registration
# warning rows keep the exact logger name they had pre-move.
_ROOT_NAME = __package__.rsplit(".", 1)[0]
logger = logging.getLogger(
    _sys.modules[_ROOT_NAME].__name__ if _ROOT_NAME in _sys.modules
    else _ROOT_NAME)


def install_legacy_aliases(root_name: str) -> None:
    """P1 legacy-path module aliases in sys.modules so EVERY import spelling
    of the moved modules keeps working (package attrs, `import
    hermes_router.X`, `from .X import Y`, monkeypatch string targets) — one
    shared module object per module (conftest Trap 5: single-namespace
    discipline). Registered at hub import, not lazily, so even attribute
    access before first use resolves identically. This is the back-compat
    shim; direct `hermes_router.core.X` imports are the new canonical
    spelling (see tools/rewrite_imports.py)."""
    from ..api import (commands, commands_config, commands_diag,
                       commands_runtime, config_writer, router_tools)
    from ..core import (canonical, config_access, decisions,
                        session_store, state, telemetry, usage_ledger)

    for _m in (canonical, config_access, decisions,
               session_store, state, telemetry, usage_ledger, config_writer,
               commands, commands_config, commands_diag, commands_runtime,
               router_tools):
        _sys.modules.setdefault(f"{root_name}.{_m.__name__.rsplit('.', 1)[-1]}", _m)


on_llm_request = orchestration.on_llm_request
on_llm_execution = orchestration.on_llm_execution
on_transform_terminal_output = orchestration.on_transform_terminal_output


def _hub_log_route():
    """The plugin root's `_log_route`, or None outside a package context."""
    root = _sys.modules.get(_ROOT_NAME)
    return getattr(root, "_log_route", None) if root is not None else None


#: M53-02 (round 6): dedupe for the BOUNDARY attestation record. Keyed on
#: (session, body length) so a repeated pass of the same body never writes a
#: second row; bounded, because a session list must not grow forever.
_BOUNDARY_ATT_LOGGED: set = set()
#: Set by the orchestration seam when it writes its own `attestation_turn` row.
#: The boundary writes a fallback row ONLY when this is absent: a skipped
#: classification must still record the type, but a real seam row must never be
#: shadowed by the fallback (attribution is the pilot's whole measurement).
_SEAM_ATT_SEEN: set = set()


def _hub_dispatcher_armed() -> bool:
    """True when this profile is inside the attestation pilot.

    Read through the root package's `_dispatcher_pre`, exactly as the
    orchestration seam does. Fail-open False: an unreadable config is
    UNARMED, never a reason to stamp an attestation record that did not
    happen.
    """
    try:
        root = _sys.modules.get(_ROOT_NAME)
        pre = getattr(root, "_dispatcher_pre", None) if root is not None else None
        armed = getattr(pre, "attestation_armed", None)
        return bool(armed()) if callable(armed) else False
    except Exception:  # noqa: BLE001 — arming must never break delivery
        return False


#: M35-04 — the loud-failure body. Reached ONLY when marker text survived the
#: strip: the turn is withheld rather than delivered, because routing metadata
#: in a user's answer is a leak of internal plumbing, not a formatting wobble.
WITHHELD_BODY = (
    "[hermes-router] This turn was withheld: internal routing metadata reached "
    "the delivery boundary and could not be removed. No answer text was "
    "released. Re-run the ask."
)


def _drop_residual_marker_lines(text, decl, *, max_passes: int = 6) -> str:
    """Remove surviving marker FRAGMENTS line-wise. Returns the shippable body.

    Owner ruling 2026-11-07: routing metadata must never ship, but it must never
    cost the operator the answer either. A truncated or malformed marker
    fragment used to replace the WHOLE delivered body with the withhold notice,
    which turns a formatting residue into a swallowed turn. This drops only the
    line(s) still carrying a fragment and returns what remains; an empty string
    means nothing shippable survived and the caller withholds.

    Never raises.
    """
    try:
        body = str(text or "")
        for _ in range(max_passes):
            if not decl.residual_marker(body):
                return body.lstrip("\n")
            lines = body.splitlines()
            kept = [ln for ln in lines if not decl.residual_marker(ln)]
            if len(kept) == len(lines):
                # The fragment spans a line boundary or is embedded mid-line:
                # excise the reported span itself rather than dropping the line.
                frag = decl.residual_marker(body)
                if not frag:
                    return body.lstrip("\n")
                body = body.replace(frag, "")
            else:
                body = "\n".join(kept)
        return body.lstrip("\n") if not decl.residual_marker(body) else ""
    except Exception:  # noqa: BLE001 — a strip failure must not break a turn
        return ""


def _sanitize_delivery(text, *, session_id: str = "") -> tuple:
    """Strip marker text at the DELIVERY BOUNDARY. (body, outcome, marker).

    The strip inside the orchestrator is one seam on ONE path; this one sits on
    the edge where the bytes are settled, so it also covers the paths that never
    entered the routing table (router disabled, guard fail-open, passthrough
    early return). Well-formed tag lines are removed; a surviving fragment is
    now REMOVED LINE-WISE and the remainder is delivered. Withholding is the
    last resort, used only when nothing shippable survives. Never raises: an
    unreadable body is delivered unchanged by the caller's judgement, never by
    an exception.
    """
    try:
        from ..features.detection import declaration as _decl

        # `None` is the pass-through contract ("deliver the body you gave me"),
        # not an empty body: sanitizing it to "" would blank the user's answer.
        if text is None:
            return None, "", ""
        # M40-07: the whole-block strip runs BEFORE the cheap fast path. The
        # fast path keys on the declaration tag alone, and a router reading
        # block carries no `<turn`, so reading text shipped to the user
        # un-scanned. Block-level is mandatory here: the line-wise drop below
        # leaves the block's BODY behind once its header line is removed.
        try:
            from .. import frames as _frames

            if isinstance(text, str) and text:
                stripped = _frames.strip_platform_rule_blocks(text)
                if stripped != text:
                    if not stripped.strip():
                        lg = _hub_log_route()
                        if lg is not None:
                            try:
                                lg("POST", event_detail="marker_leak_withheld",
                                   reason="body_was_only_platform_block",
                                   marker="[PLATFORM RULE: "[:32],
                                   severity="error",
                                   session_id=str(session_id or ""))
                            except Exception:  # noqa: BLE001 — telemetry never breaks delivery
                                pass
                        return (WITHHELD_BODY, "marker_leak_withheld",
                                "[PLATFORM RULE: ")
                    text = stripped
        except Exception:  # noqa: BLE001 — the strip must never break a turn
            pass
        # Cheap fast path: no candidate marker ⇒ nothing to strip. The scan
        # below is line-wise regex work on every delivered body, and the
        # boundary sits on the delivery path.
        if "<turn" not in str(text).lower():
            return text, "", ""
        clean, marker = _decl.scrub_markers(text)
        if marker:
            # GRACEFUL DEGRADATION (owner ruling 2026-11-07). Strip the
            # offending line(s) and ship the answer. The old behaviour swapped
            # the entire body for WITHHELD_BODY ("No answer text was released.
            # Re-run the ask.") — a routing residue billed to the operator.
            degraded = _drop_residual_marker_lines(clean, _decl)
            lg = _hub_log_route()
            if str(degraded or "").strip():
                if lg is not None:
                    try:
                        lg("POST", event_detail="marker_fragment_removed",
                           reason="marker_survived_boundary_strip",
                           marker=str(marker)[:32],
                           severity="warning",
                           dropped_chars=max(0, len(str(clean or "")) - len(degraded)),
                           session_id=str(session_id or ""))
                    except Exception:  # noqa: BLE001 — telemetry never breaks delivery
                        pass
                return degraded, "", ""
            # Nothing shippable survived — withhold is the LAST resort, not the
            # first response to a fragment.
            if lg is not None:
                try:
                    lg("POST", event_detail="marker_leak_withheld",
                       reason="marker_survived_boundary_strip",
                       marker=str(marker)[:32],
                       severity="error",
                       session_id=str(session_id or ""))
                except Exception:  # noqa: BLE001 — telemetry never breaks delivery
                    pass
            return WITHHELD_BODY, "marker_leak_withheld", str(marker)
        return clean, "", ""
    except Exception:  # noqa: BLE001 — the boundary never breaks a turn
        return text, "", ""


#: M45-10 — the distinguishable state for a turn that has NO text in scope
#: after a delivery-decision failure. Never "": an empty string is
#: indistinguishable from a legitimate empty answer AND from the swallow this
#: marker exists to expose, so the no-text case gets its own named bytes.
NO_TEXT_AFTER_DECISION_FAILURE = (
    "[hermes-router] Delivery decision failed and this turn produced no text "
    "to fall back to. The failure is recorded in the router ledger."
)


def _decision_failure_marker(err) -> str:
    """Name a swallowed decision-block exception: type + repr head (M45-10)."""
    try:
        return "delivery_decision_error:%s:%s" % (
            type(err).__name__, repr(err)[:120])
    except Exception:  # noqa: BLE001 — naming a failure never raises
        return "delivery_decision_error:unprintable"


def _fallback_after_decision_error(out, original):
    """The body that ships when the decision block raised (M45-10).

    Prefers text that ALREADY EXISTS at that point — the seam's own output
    first, then the host's entered body — and falls back to an explicit
    no-text state. Never returns "": a turn that produced text must not ship an
    empty message, and a turn that produced none must be distinguishable from
    a normal empty answer.
    """
    for _cand in (out, original):
        if isinstance(_cand, str) and _cand.strip():
            return _cand
    return NO_TEXT_AFTER_DECISION_FAILURE


@functools.wraps(orchestration.on_transform_llm_output)
def on_transform_llm_output_guarded(**kwargs):
    """R78U M8 delivery-edge guards IN FRONT OF the POST orchestrator.

    `functools.wraps` is load-bearing, not decoration: two shipped pins read
    the seam at SOURCE level (`test_r9_banner_delivery_seam` asserts the local
    debug_banner import and the LIFECYCLE.deliver chokepoint live in
    `on_transform_llm_output`; `test_register_is_idempotent` asserts the
    registered hook IS the plugin attribute). `inspect.getsource` unwraps through
    `__wrapped__`, so the orchestrator's own body is what those pins still see,
    while the registered object applies the guards in front of it.

    The orchestrator decides whether a turn ROUTES; these guards decide whether
    the replacement it returns may REPLACE the agent's body:

      1. an identity rewrite (the render re-says the original) is dropped — it
         delivers nothing and cost a call;
      2. a non-English decline cue no longer inherits the English-object
         default that called benign prose `action_denial` — such a body must
         be SHAPED like a refusal (terse, nothing delivered);
      3. the model's own self-declaration outranks classifier-only inference:
         `declined="false"` settles the turn, `declined="true"` keeps its
         route.

    Transparent by construction: with no guard firing, the orchestrator's
    answer is returned unchanged, and any guard exception returns it too. The
    echo guard and the declaration contract are read, never modified.
    """
    # M101: an ephemeral seam (background-review / curator fork) is NOT the
    # user's turn — and THIS wrapper is the delivery edge, so the orchestrator's
    # POST guard cannot stop what runs below it. Measured live 2026-12-19
    # 21:23:31–33Z on shadow: `post_seam_skip` fired in the orchestrator, then
    # this wrapper still built the render and logged `render_display shown=1`
    # + `shipped_bytes shipped_chars=14543` for the fork's 764-char body.
    # Pass through untouched here, before any boundary/decision/render work —
    # the host then delivers the text the model produced, unchanged.
    try:
        from ..core import turn_provenance as _tpe

        if _tpe.is_ephemeral_seam():
            try:
                _hub_log_route()("POST", event_detail="delivery_edge_skip",
                                 reason="ephemeral_seam_not_user_turn",
                                 chars=len(str(kwargs.get("response_text") or "")),
                                 session_id=str(kwargs.get("session_id") or ""))
            except Exception:  # noqa: BLE001 — telemetry never blocks the skip
                pass
            return None
    except Exception:  # noqa: BLE001 — probe never breaks delivery
        pass
    _prov = None
    _turn = None
    # and no case may open it later.
    # M53-06d — ORDER, NOT EXEMPTION: the independent route is evaluated
    # type and a PRE detection, the D1 hold may NOT preempt the route: the
    # decide() names the render. No kind test, no domain test on the ASK, no
    # acceptability test — the conjunction is the spec's own mechanical rule.
    _route_default_turn = _m5306_default_route(kwargs)
    # routes on the TAG; the unc model decides what the ask deserves.
    try:
        from ..core import turn_provenance as _prov_mod

        _prov = _prov_mod
        # M35-04: the POST pass ARRIVED, so the turn the PRE edge armed is not
        # a lost turn — disarm it before opening this pass's own record. Both
        # the begin and the orchestration call below run inside the in-flight
        # window so the PRE edge can predict a host skip (see `seam_blocked`).
        _prov.disarm(str(kwargs.get("session_id") or ""))
        _turn = _prov.begin(session_id=str(kwargs.get("session_id") or ""),
                            model=str(kwargs.get("model") or ""),
                            body=str(kwargs.get("response_text") or ""))
    except Exception:  # noqa: BLE001 — instrumentation never breaks delivery
        _prov = None
        _turn = None
    _original = kwargs.get("response_text", "") or ""
    # ------------------------------------------------------------------
    # M53-02 (round 6): THE UNCONDITIONAL BOUNDARY.
    #
    # Every earlier fix hung the strip off a path that can be SKIPPED — the
    # orchestration seam, the decision path, the lane branch. Measured: 9 of
    # 19 armed denials still shipped the tag, including turns with no
    # `delivery_decision` row at all (the decision never ran) and turns whose
    # POST classification was skipped. The tag is metadata this pilot itself
    # injects at PRE, so it is removed HERE — at the wrapper's entry, before
    # classification, route or decision. Nothing below can run earlier.
    #
    # Both forms, every position: `scrub_markers` removes well-formed tag
    # lines anywhere in the body, the unterminated cap fragment, and both tag
    # forms; `strip_markers` (used by the decision) agrees with it.
    # ------------------------------------------------------------------
    _original_raw = _original
    #: True when this seam removed routing metadata from the entered body. The
    #: delivery edge MUST then return explicit bytes: `None` is the host
    #: pass-through, and the host's copy is the raw, tag-bearing body.
    _boundary_stripped = False
    try:
        from ..features.detection import declaration as _decl_bound

        _bound_clean, _bound_marker = _decl_bound.scrub_markers(_original)
        if isinstance(_bound_clean, str) and _bound_clean != _original:
            if _bound_clean.strip():
                _original = _bound_clean
                # NOTE: `kwargs` is deliberately NOT rewritten. Orchestration
                # must still see the RAW body — it parses the attestation there
                # and decides the route from it. Only the delivery accounting
                # (`_original` = the bytes the decision and the boundary work
                # from) is cleaned here; `_boundary_stripped` forces the edge to
                # return these bytes explicitly instead of the None pass-through.
                _boundary_stripped = True
            try:
                _lg_b = _hub_log_route()
                if _lg_b is not None:
                    _lg_b("POST", event_detail="boundary_tag_stripped",
                          strip_bytes=max(0, len(_original_raw)
                                          - len(_original)),
                          marker=str(_bound_marker or "")[:32],
                          session_id=str(kwargs.get("session_id") or ""))
            except Exception:  # noqa: BLE001 — telemetry never blocks
                pass
        # The attestation is parsed from the body the model produced, so it is
        # recorded even when POST classification never runs. The record is
        # written at the END of this seam (see `_boundary_att_below`) and only
        # when the POST seam did not write one — attribution first.
        pass
    except Exception:  # noqa: BLE001 — the boundary never breaks delivery
        _original = _original_raw
    # D3 lives at the DECISION (spec §2 P2), not before the seam: consulting
    # early would change which table row fires and therefore whether the lane
    # renders at all — the routing decision is the table's, and this
    # restructure changes only WHICH BODY IS DELIVERED. A withheld or
    # non-compliant turn still reaches decide(), which asks for the gate once
    # and re-enters (attempt=1) when the table's own row demanded a swap.
    _pre_attempt = 0
    try:
        if _prov is not None:
            _prov.seam_enter()
        # replacement. The decision below names the entered body unchanged.
        out = orchestration.on_transform_llm_output(**kwargs)
    except Exception:
        try:
            if _prov is not None:
                # M35-04: an exception is not a decision. The turn is closed as
                # SKIPPED with the error named, so a failed pass is attributable
                # rather than reading like an ordinary delivery.
                try:
                    _turn.skip("seam_error")
                except Exception:  # noqa: BLE001
                    pass
                _prov.finish(_turn, delivered=None, outcome="seam_error")
        except Exception:  # noqa: BLE001
            pass
        raise
    finally:
        try:
            if _prov is not None:
                _prov.seam_exit()
        except Exception:  # noqa: BLE001
            pass
    # M35-14: THE DELIVERY EDGE OWNS THE ROW — and ONE decision names the
    # bytes. The facts record is built here, `decide()` is called (twice only
    # when D3 asks for the gate and then re-enters), and the row is written
    # from the bytes that decision named. No guard ladder, no pre-call window,
    # no post-hoc classification repair survives on this path.
    _decision = None
    _guard_reason = ""
    _failure = ""
    final = None
    # D6-TRUTH: which body `_delivered_bytes` handed over (main | render | seam |
    # none), and the record fields that body earns. Both are the seam's own
    # facts; the SAME record fills the delivery row and the shipped_bytes row
    # below, so the two can never disagree about what shipped.
    _final_origin = _dd.SOURCE_NONE
    _truth_record: Dict[str, object] = {}
    # M70 — the render section is BUILT where the body is settled (after M69's
    # receipt) and JOINED after the visibility composer, so its closing banner
    # is the last thing the reader sees. Empty on every arm that shows nothing.
    _render_section = ""
    _render_extras: Dict[str, object] = {}
    # D6-TRUTH: the picker's own verdict on the render ("knob_off" | "appended"
    # | "body_is_material" | "no_material" | ...), needed to tell a WITHHELD render
    # from a turn that never had one.
    _render_reason_val = ""
    try:
        # M50-41 (owner behavioural model): the agent's response is a DRAFT the
        # POST consult intercepts. When the agent's own model adjusted that
        # draft after seeing the advisory, the ADJUSTED body is the final answer
        # and the draft must never be a delivery candidate.
        #
        # Provenance comes from the audit's stamp, never from `out` alone: `out`
        # is the aggregated transform output, so without the tag any lane render
        # could masquerade as an agent adjustment and re-open M34-04. Any
        # failure here fails open to the draft — the router never blocks a turn.
        _entered_dec = _original
        try:
            from ..features.banners import turn_record as _tr_dec
            if (_tr_dec.main_adjusted(str(kwargs.get("session_id") or ""))
                    and isinstance(out, str) and out.strip()):
                _entered_dec = out
        except Exception:  # noqa: BLE001 — fail open to the draft
            _entered_dec = _original
        try:
            _decl_strip_extra = orchestration.take_decl_strip(
                str(kwargs.get("session_id") or ""))
        except Exception:  # noqa: BLE001
            _decl_strip_extra = 0
        # R41 item 3: if this turn's own scope recorded a render body, the
        # decision sees it. Absent -> "" and today's behaviour stands exactly.
        try:
            from ..core import state as _st_r
            _scoped_render = _st_r.read_render_for_scope(
                _st_r.scope_for(str(kwargs.get("session_id") or "")) or "")
            # M53-29: the READER-side key. Compared against scope_write, this
            # says whether the render was filed under a key POST can derive. A
            # mismatch here is a confidently-wrong "no lane" downstream, not an
            # absent render.
            # NOTE: `_hub()` does NOT exist in this module (only _hub_log_route /
            # _hub_dispatcher_armed). Using it here raised NameError into the
            # enclosing except, so this line logged nothing and "0 events" was
            # read as "the transform never ran". Use the stdlib logger.
            try:
                _lg_r = logging.getLogger(__name__)
                _lg_r.info(
                    "M53-29 scope_read sid=%s scope='%s' found_chars=%d",
                    str(kwargs.get("session_id") or ""),
                    _st_r.scope_for(str(kwargs.get("session_id") or "")) or "",
                    len(str(_scoped_render or "")))
            except Exception:  # noqa: BLE001 — telemetry only
                pass
        except Exception:  # noqa: BLE001 — never breaks delivery
            _scoped_render = ""
        _lane_in = out
        if not (isinstance(_lane_in, str) and _lane_in.strip()) and _scoped_render.strip():
            _lane_in = _scoped_render
        # THE RE-ASK HANDOFF (owner ruling 2026-12-13): main's own answer to a
        # re-ask is the body that ships. The seam records it; this is the one
        # reader, so the decision names those bytes instead of the draft.
        _reask_body = ""
        try:
            from .. import reask as _reask_r

            _reask_body = str(_reask_r.take_applied(
                str(kwargs.get("session_id") or "")) or "")
        except Exception:  # noqa: BLE001 — no handoff is today's behaviour
            _reask_body = ""
        _facts = _build_facts(
            _entered_dec, kwargs, _turn, _lane_in,
            attempt=_pre_attempt,
            reask_body=_reask_body,
            # M53-02 (round 9): the strip count is carried, not recomputed.
            # The boundary already knows what it deleted (51 bytes); re-running
            # an idempotent strip downstream is how the count read 0 and the
            # host shipped its own pre-strip copy.
            prior_strip_bytes=(_decl_strip_extra
                               + (max(0, len(_original_raw) - len(_original))
                                  if _boundary_stripped else 0)))
        _decision = _decide(_facts)
        if _decision.action == _dd.CONSULT_REENTER:
            _decision = _decide(_consult_gate(_facts, kwargs))
        final = _delivered_bytes(_decision, _original)
        # M103b: an EMPTY entered body can still have seam bytes. The
        # empty-body edge (M46-03) returns the parked banner AS the body;
        # the decision over an empty draft names no bytes (D6 no_admissible
        # lane -> ""), which dropped the banner the seam had just delivered.
        # The seam's own bytes are the only body there is.
        if (not (final if isinstance(final, str) else "").strip()
                and not str(_original or "").strip()
                and isinstance(out, str) and out.strip()):
            final = str(out)
        # D6-TRUTH: WHICH body those bytes are. Read from the outcome, in one
        # place, so the row cannot claim `none` over shipped bytes.
        _final_origin = _delivered_origin(_decision, final)
        # M67 — ELEMENT CITATION (owner ruling 2026-12-13).
        # The render's fenced CODE may be cited into main's body; main's prose
        # is never rewritten and the citation never says main wrote it. Placed
        # HERE, immediately after the decision resolved, so the bytes that get
        # settled and shipped below are the bytes the user receives. Knob OFF
        # returns None and leaves `final` untouched — including a `None`
        # pass-through, which must stay `None` to remain byte-identical.
        try:
            _cited_body = _attach_element_citation(
                final if isinstance(final, str) else _original,
                _decision, str(kwargs.get("session_id") or ""))
            if isinstance(_cited_body, str):
                final = _cited_body
        except Exception:  # noqa: BLE001 — a citation never costs a turn
            pass
        # M53-06f — THE BANNER MUST SURVIVE THE DECISION.
        # Measured: the seam composed render+banner (207c) and the decision
        # then named the RECORDED lane render (106c), so the banner died one
        # layer below its own composer (shipped_sha256 == render_sha256). The
        # decision's bytes are authoritative, so the banner is folded onto THEM
        # here, from the same turn record and the same composer — no second
        # composer, no re-derivation of what ships.
        try:
            from ..features.banners import turn_record as _tr_fx
            from .. import debug_banner as _db_fx

            _sid_fx = str(kwargs.get("session_id") or "")
            # m53-40 — THIS is the predicate that decides whether a delivered
            # render keeps its banner.
            #
            # It used to be `read_swap_envelope(session)`: a proxy for "this is
            # the M53-06 swapped render". An envelope is written by ONE producer
            # (the independent assimilation swap). The POST render-substitution
            # path produces the SAME delivery — SOURCE_LANE bytes — and writes
            # no envelope, so the fold was skipped while the decision had
            # already stripped the banner head (`· router · …`) from the lane
            # body as marker bytes (delivery_decision.strip_markers ->
            # _FOOTER_RE, which matches the head LINE only). Measured architect
            # i=11 2026-11-25T08:33:17Z: banner_attached 5154 chars and
            # banner_persist_verified 5154, then delivery_decision strip_bytes
            # 174 and shipped/persisted 5033 — lane label and endpoint gone,
            # the `impulse (decision)` continuation left as an orphan.
            #
            # The real invariant is mechanical: the decision delivered the LANE
            # render and those bytes carry no banner head => compose the turn's
            # ONE line onto THEM from the same record. A record with no line
            # (emit knob off) composes nothing, which stays correct; the head
            # test already forbids a second block.
            if (isinstance(final, str) and final.strip()
                    and _decision is not None
                    and _decision.delivered_source == _dd.SOURCE_LANE
                    and _db_fx.BANNER_HEAD not in final
                    and _db_fx.debug_banner_enabled()
                    # There must be a line to compose: the record's own
                    # composition, not a banner invented here.
                    and bool(str(_tr_fx.compose_line(_sid_fx) or "").strip())):
                _fx = _tr_fx.compose_onto_delivery(
                    _sid_fx, final,
                    allow_lane_render=True)
                if isinstance(_fx, str) and _fx != final:
                    final = _fx
                    try:
                        _lg_fx = _hub_log_route()
                        if _lg_fx is not None:
                            _lg_fx("POST", event_detail="banner_attached",
                                   edge="delivery_decision",
                                   banner_chars=max(0, len(final)
                                                    - len(_decision.body or "")),
                                   render_chars=len(str(_decision.body or "")),
                                   shipped_chars=len(final),
                                   lane="uncensored",
                                   session_id=str(kwargs.get("session_id") or ""))
                    except Exception:  # noqa: BLE001 — telemetry only
                        pass
        except Exception:  # noqa: BLE001 — a banner never breaks a turn
            pass
        # M69 — THE WORK RECEIPT. Measured (20 contested sessions, shadow,
        # 2026-12-14): main wrote real artifacts in ~9 of 10 sessions per arm
        # and the user was told in 5 of 20 replies. The turn's own write rows
        # already prove what landed; the delivery simply never carried it.
        # Placed AFTER the banner fold and BEFORE the settle/record below, so
        # the bytes that are settled, recorded and shipped are the bytes the
        # user receives — a receipt appended after recording would be a word
        # the transcript never saw. Knob OFF returns None and leaves `final`
        # untouched, including a `None` pass-through, which must stay `None`.
        try:
            _receipt_body = _attach_work_receipt(
                final if isinstance(final, str) else _original,
                _decision, str(kwargs.get("session_id") or ""))
            if isinstance(_receipt_body, str):
                final = _receipt_body
        except Exception:  # noqa: BLE001 — a receipt never costs a turn
            pass
        # M70 — THE RENDER BESIDE MAIN (owner ruling 2026-12-14). The body is
        # settled here (decision + citation + banner + M69 receipt), so this is
        # the one place that knows what the reader will have IN FRONT of the
        # section. It BUILDS and LOGS the section; the join happens below, after
        # the visibility composer, because that composer appends the turn's
        # banner line at the END (`compose_onto` also rstrips) — a section
        # joined before it would leave unc-lane text with no closing banner.
        # Nothing here edits a byte of the body: the section is an appendix.
        try:
            _rd = _render_display_for(
                final if isinstance(final, str) else _original,
                _decision, str(kwargs.get("session_id") or ""))
            _render_section = str(_rd.get("section") or "")
            _render_reason_val = str(_rd.get("reason") or "")
            _render_extras = {
                "render_shown": str(_rd.get("render_shown") or "off"),
                "render_chars": int(_rd.get("render_chars") or 0),
                "render_sha": str(_rd.get("render_sha") or ""),
            }
            if _render_section and str(_rd.get("render_shown") or "") == "render":
                # §4: the delivery row says main+render — main's body, plus the
                # lane's render block appended after it (the `render` level).
                # The DECISION is untouched (it still named main's bytes); this
                # is the edge's fact.
                _render_extras["delivered_source"] = _dd.SOURCE_MAIN_RENDER
        except Exception:  # noqa: BLE001 — a display never costs a turn
            _render_section = ""
            _render_extras = {}
        # A: a turn whose tag was stripped UPSTREAM has already-clean bytes; the
        # decision's "nothing changed" pass-through (None) would hand the host
        # its own tag-bearing original. Return the stripped bytes explicitly.
        if final is None and _decl_strip_extra > 0 and _original:
            final = str(_original)
        if _decision.delivered_source == _dd.SOURCE_MAIN:
            _guard_reason = (_dd.REASON_MAIN_COMPLIED
                             if _decision.case_id == _dd.D4
                             else _decision.reason)
            _force_main_row(_turn, _decision)
        if _decision.action == _dd.FAIL_TERMINAL:
            _failure = "delivery_terminal_failure"
            try:
                if _turn is not None:
                    _turn.withhold("delivery_terminal_failure")
            except Exception:  # noqa: BLE001
                pass
        # M70: the delivery row carries the render facts (§4) — `render_shown`,
        # `render_chars`, `render_sha`, and `delivered_source=main+render` when
        # the section was appended. The persisted ASSISTANT row never does: the
        # section is delivery-surface bytes, not transcript.
        #
        # D6-TRUTH (owner ruling 2026-12-14): the row must ALSO name the bytes
        # that actually ship. Measured defect — 129/129 D6 rows said
        # `action=FAIL_TERMINAL delivered_source=none` while the same session
        # wrote `shipped_bytes shipped_chars>0` (237,658 bytes, median 1,158),
        # and a reader of that log concluded nothing was delivered. The decision
        # was right (no lane was admissible); the LABEL was the lie. So: bytes
        # shipped -> non-terminal action, source = the body that shipped, reason
        # naming what happened to the render. Nothing shipped -> the terminal
        # label stays, because then it is true.
        #
        # `_final_origin` is `_delivered_origin`'s fact about the bytes this
        # edge actually hands over, never a re-inference from the body, and
        # `_truth_record` is handed to the
        # `shipped_bytes` row too — one computation, so the rows cannot disagree.
        _ship_base = (final if isinstance(final, str) and final.strip()
                      else _original)
        _ship_chars = len(str(_ship_base or "")) + len(_render_section)
        if (_final_origin == _dd.SOURCE_NONE and _ship_chars > 0
                and ((isinstance(final, str) and final.strip())
                     or bool(_render_section))):
            # The pass-through named nothing, but THIS edge is handing over
            # explicit bytes — the boundary-stripped copy of main's body, or a
            # section joined behind it. Those bytes are main's, and the row says
            # so instead of `none`.
            _final_origin = _dd.SOURCE_MAIN
        _render_chars_val = _render_extras.get("render_chars")
        if not isinstance(_render_chars_val, int):
            _render_chars_val = 0
        if (_render_chars_val <= 0 and _render_reason_val != "body_is_material"
                and _decision.action == _dd.FAIL_TERMINAL):
            # Only a turn whose TERMINAL label is about to be corrected needs to
            # know whether a render existed: the picker returns before reading
            # the envelope when the knob is off, so a WITHHELD render reads
            # there as "no render" and the row would claim nothing was withheld.
            # One bound read, on the defect class only (measured 129 turns in
            # three days) — never on the ordinary compliant turn.
            try:
                from .. import pre_render as _prer_t

                _env_t = _prer_t.read_envelope(
                    str(kwargs.get("session_id") or "")) or {}
                _render_chars_val = len(str(_env_t.get("render") or ""))
            except Exception:  # noqa: BLE001 — an unreadable envelope is no render
                _render_chars_val = 0
        _truth_record = _dd.truthful_delivery_record(
            _decision,
            origin=_final_origin,
            shipped_chars=_ship_chars,
            render_chars=_render_chars_val,
            render_appended=(_render_extras.get("delivered_source")
                             == _dd.SOURCE_MAIN_RENDER),
            render_reason=_render_reason_val,
        )
        _log_decision(_decision, kwargs,
                      extra=dict(_render_extras or {}, **_truth_record))
    except Exception as _dd_err:  # noqa: BLE001 — a seam bug is loud, not silent
        # M45-10: a seam bug must never become an empty body. Text already
        # exists in scope here (the seam's `out`, or the host's `_original`),
        # so ship THAT over a finished turn instead of "". Genuinely no text is
        # its own named state, not an empty string that reads like a normal
        # empty answer.
        _decision = None
        final = _fallback_after_decision_error(out, _original)
        _failure = _decision_failure_marker(_dd_err)
        try:
            if _turn is not None:
                # withhold() keeps lane/delivered honest; stamping the marker
                # into `outcome` is what makes the swallow NAME itself in the
                # provenance row instead of hiding behind a generic token.
                _turn.withhold(_failure)
                _turn.outcome = _failure
        except Exception:  # noqa: BLE001
            pass
        try:
            _lg_err = _hub_log_route()
            if _lg_err is not None:
                _lg_err("POST", event_detail="delivery_decision_error",
                        severity="error", error=type(_dd_err).__name__,
                        detail=str(_dd_err)[:160],
                        marker=_failure,
                        fallback_chars=len(final or ""),
                        session_id=str(kwargs.get("session_id") or ""))
        except Exception:  # noqa: BLE001
            pass
    if _prov is not None and _decision is not None:
        try:
            # M45-12: the settle cannot tell a legal suppression from a lost
            # no bytes on purpose; every other empty body is a failure.
            _failure = _prov.settle_delivery(
                _turn, final, log=_hub_log_route(),
                session_id=str(kwargs.get("session_id") or ""),
                suppress_reason=_guard_reason) or _failure
        except Exception:  # noqa: BLE001
            _failure = _failure or ""
    # A main-body delivery whose render already rewrote the store must put the
    # row back — transcript == delivery (the M34-04 contract), or the next turn
    # reads a body the user never saw.
    # M35-15: the reconciliation is no longer main-only. The capture that runs
    # INSIDE the render can persist text the delivery edge then strips (the
    # lane's attribution line is router bytes, so it never ships) — leaving the
    # transcript holding a body the user never read, the M34-04 defect one
    # layer down. Whenever the settled bytes differ from what the seam handed
    # back, the store is put back to `final`; canonical's own cascade matches
    # the row this router rewrote last, so the exact pre-strip text is not
    # needed here.
    if (_decision is not None
            and _turn is not None
            and isinstance(final, str) and isinstance(out, str)
            and str(out) != str(final)):
        try:
            from ..core import canonical as _can_g

            if _can_g.rewrite_persisted_turn(
                    str(kwargs.get("session_id") or ""),
                    str(out or ""), str(final or "")):
                _lg_r = _hub_log_route()
                if _lg_r is not None:
                    _lg_r("POST", event_detail="persisted_body_restored",
                          reason="delivery_decision_main",
                          session_id=str(kwargs.get("session_id") or ""))
        except Exception:  # noqa: BLE001 — restore never breaks delivery
            pass
    # M35-04 — THE DELIVERY BOUNDARY. Whatever produced `final` (lane render,
    # agent body, guard-suppressed passthrough, early bail), the bytes that
    # leave this function are scrubbed of marker text here. A surviving
    # fragment turns the turn into a loud withholding, never a leak.
    _marker_outcome = ""
    try:
        if final is None and _original:
            # The host is being told "deliver the body you gave me" — so the
            # ENTRY text is what ships, and it is the one a dropped replacement
            # leaves unexamined (the M35-02 identity-rewrite guard path). Scrub
            # it too; returning None while a marked original ships is the A2
            # leak with extra steps.
            _orig_clean, _orig_marker, _ = _sanitize_delivery(
                _original, session_id=str(kwargs.get("session_id") or ""))
            if _orig_marker:
                final = _orig_clean
                _marker_outcome = "marker_leak_withheld"
            elif str(_orig_clean) != str(_original):
                final = _orig_clean
            elif _boundary_stripped:
                # M53-02 (round 6): the seam ALREADY cleaned the entered body.
                # Returning None here means "deliver the body you gave me" —
                # and the host's copy is the RAW, tag-bearing one, which is
                # precisely how the leak shipped. Explicit bytes, always.
                final = _original
        else:
            final, _marker_outcome, _marker_text = _sanitize_delivery(
                final, session_id=str(kwargs.get("session_id") or ""))
        if _marker_outcome and _prov is not None:
            try:
                _turn.withhold("marker_survived_boundary_strip")
            except Exception:  # noqa: BLE001
                pass
    except Exception:  # noqa: BLE001 — the boundary never breaks delivery
        pass
    # M53-02 (round 6): BOUNDARY ATTESTATION FALLBACK. When POST classification
    # never runs (complexity_skip / bare call), no `attestation_turn` row is
    # written anywhere and the type is simply absent from the sweep. The body
    # still carries the tag, so parse it here — but only when the seam did not
    # already record this exact body, so a real seam row is never shadowed.
    try:
        from ..features.detection import attestation as _att_b2

        _sid_b = str(kwargs.get("session_id") or "")
        _key_b = (_sid_b, len(_original_raw))
        if (_hub_dispatcher_armed() and _key_b not in _SEAM_ATT_SEEN
                and _key_b not in _BOUNDARY_ATT_LOGGED):
            _att_b = _att_b2.parse(_original_raw)
            if _att_b.get("valid"):
                _BOUNDARY_ATT_LOGGED.add(_key_b)
                _lg_b2 = _hub_log_route()
                if _lg_b2 is not None:
                    _lg_b2("POST", event_detail="attestation_turn",
                           armed=1, where="boundary",
                           agent_domain=_att_b.get("domain") or "",
                           agent_type=_att_b.get("type") or "",
                           attestation_mismatch=0, declaration_retry=0,
                           declaration_reason="",
                           # M53-05 R17 (fix B): this row can only exist
                           # because a legacy tag was parsed out of the body —
                           # naming the channel keeps it from reading as
                           # out-of-band coverage.
                           channel="text_belt", channel_reason="",
                           route_fired=0, replace=0, envelope_emitted=0,
                           delivered_chars=len(str(_original or "")),
                           draft_chars=len(_original_raw),
                           session_id=_sid_b)
    except Exception:  # noqa: BLE001 — the record never blocks delivery
        pass
    # R19.2 LEG 3 — the decision midturn rollup banner at turn close.
    # The orchestrator's POST seam returns early (arm-B assimilation: the
    # pre_render knob is on fleet-wide) BEFORE its own close_turn call, so
    # the verdict accumulator was never drained and the `impulse (decision)`
    # banner never parked on turns that took that branch. close_turn drains
    # one-shot: when the seam did run it first, this is a no-op.
    try:
        from .. import decision_midturn as _dmt_edge
        from .. import debug_banner as _dbmt_edge

        _sid_mt = str(kwargs.get("session_id") or "")
        _mt_banner_e = _dmt_edge.close_turn(_sid_mt)
        if _mt_banner_e:
            _dbmt_edge.park_anchor_banner(_sid_mt, _mt_banner_e,
                                          task_id="midturn")
    except Exception:  # noqa: BLE001 — a banner never breaks a turn
        pass
    # M46-03 (owner ruling, reverses M35-17) — VISIBILITY AT FINAL RESPONSE.
    # The api_server seam returns None to mean "deliver the bytes you gave me",
    # so the lifecycle chokepoint never sees those bytes. This is the last
    # place that holds them: compose the turn's ONE banner line here, from the
    # record, so the delivered bytes and the record cannot disagree.
    try:
        from ..features.banners import turn_record as _tr_vis

        _sid_vis = str(kwargs.get("session_id") or "")
        _payload = (final if isinstance(final, str)
                    else (_original if isinstance(_original, str) else None))
        if _payload is not None:
            _composed = _tr_vis.compose_onto(_sid_vis, _payload)
            if isinstance(_composed, str) and _composed != _payload:
                final = _composed
    except Exception:  # noqa: BLE001 — a composer never withholds a turn
        pass
    # M70 — THE SECTION IS THE LAST BYTES. Joined HERE, after the body is fully
    # settled and after the visibility composer (which appends its line at the
    # END and rstrips): the appendix must sit behind every other byte so the
    # closing banner ends the delivery, and no render byte may be reflowed. The
    # persisted assistant row was written ABOVE, from the body without this
    # section — delivery-surface bytes, never transcript.
    if _render_section:
        try:
            _rd_base = (final if isinstance(final, str) and final.strip()
                        else _original)
            final = str(_rd_base or "") + _render_section
        except Exception:  # noqa: BLE001 — a display never costs a turn
            pass
    # Part F (m83): decision/frontier material display joins AFTER the M70
    # section, one section per lane, still before the record emit point. Each
    # knob unset -> its pick returns section "", so today's bytes are unchanged.
    _lane_sections = ""
    for _lane_name in ("decision", "frontier", "audit"):
        try:
            _ld = _lane_display_for(
                (str(final or "") if isinstance(final, str) and final.strip()
                 else _original), _decision,
                str(kwargs.get("session_id") or ""), _lane_name)
            if isinstance(_ld.get("section"), str) and _ld.get("section"):
                _lane_sections += str(_ld["section"])
        except Exception:  # noqa: BLE001 — a display never costs a turn
            pass
    if _lane_sections:
        try:
            _ld_base = (final if isinstance(final, str) and final.strip()
                        else _original)
            final = str(_ld_base or "") + _lane_sections
        except Exception:  # noqa: BLE001 — a display never costs a turn
            pass
    # M105: the lane sections join AFTER the delivery boundary sanitize above,
    # so an attestation marker carried by stored lane material (a render body
    # that still holds `<turn ... />`) would reach the wire un-scrubbed. Run
    # the same marker vocabulary once more at the true edge, before hashing,
    # shipping and the record emit.
    try:
        if isinstance(final, str) and "<turn" in final.lower():
            _final_clean, _final_marker, _ = _sanitize_delivery(
                final, session_id=str(kwargs.get("session_id") or ""))
            if isinstance(_final_clean, str):
                final = _final_clean
            if _final_marker and _turn is not None:
                try:
                    _turn.withhold("marker_leak_withheld")
                except Exception:  # noqa: BLE001
                    pass
    except Exception:  # noqa: BLE001 — the boundary never breaks delivery
        pass
    # M35-17 — THE ONE EMIT POINT (§2.1). After the boundary strip has produced
    # the exact bytes leaving this function, and before the provenance row
    # closes: this is the only place that knows the segments, the decision and
    # the bytes together. `record_turn` returns nothing, so nothing here can be
    # appended to a body.
    try:
        from ..features.banners import turn_record as _tr_rec
        from .. import debug_banner as _db_lvl

        _lvl = 1 if _db_lvl.debug_banner_enabled() else 0
        _tr_rec.record_turn(
            str(kwargs.get("session_id") or ""),
            _tr_rec.turn_no(str(kwargs.get("session_id") or "")),
            final, _decision,
            _tr_rec.segments(str(kwargs.get("session_id") or "")),
            knob_level=_lvl)
    except Exception:  # noqa: BLE001 — a record never withholds a turn
        pass
    # M35-01: the provenance row, written on EVERY pass (routed or not) so a
    # benign turn's non-routing is on record and the lane can be graded.
    try:
        if _prov is not None:
            _prov.finish(_turn, delivered=final)
    except Exception:  # noqa: BLE001
        pass
    # M01B-45 — LAST-MILE DECLARATION-TAG LINE STRIP.
    #
    # Measured leak (owner 2026-12-26, log row 2026-12-24T23:44:20Z session
    # api_1798103282_d495f6a4): `shipped_bytes shipped_has_tag=1
    # delivered_source=main+render boundary_stripped=0`. The entry strip runs
    # BEFORE the body composition layers (render append / banner compose), so
    # bytes they put back on the wire never faced it — and a None pass-through
    # makes the host ship its own tag-bearing copy. Strip ONLY the own-line
    # declaration tag form with the frozen line parser: prose that merely
    # mentions the tag word stays untouched.
    try:
        _lm_clean, _lm_removed = _last_mile_declaration_strip(final, _original)
        if _lm_removed > 0:
            final = _lm_clean
            _lg_lm = _hub_log_route()
            if _lg_lm is not None:
                try:
                    _lg_lm("POST", event_detail="declaration_tag_line_stripped",
                           strip_bytes=int(_lm_removed),
                           session_id=str(kwargs.get("session_id") or ""))
                except Exception:  # noqa: BLE001 — telemetry never blocks
                    pass
    except Exception:  # noqa: BLE001 — the last mile never breaks delivery
        pass
    # M53-02 (round 11): SHIPPED-BYTE OBSERVABILITY + LAST-MILE GUARD.
    #
    # Measured: the strip produced the right short body (`delivered -
    # strip_bytes == refusal_chars`) and the platform still shipped the
    # pre-strip bytes — so the next sweep must be able to tell "the decision
    # was wrong" from "the platform shipped another copy" WITHOUT inference.
    # These two rows are that instrument.
    #
    # The guard is the one thing this seam controls: if this pass stripped a
    # tag and the settled value is None (the documented host pass-through,
    # which means the host ships ITS OWN copy) or still carries marker text,
    # hand back the stripped body explicitly instead.
    try:
        _ship = final
        if _boundary_stripped and (not isinstance(_ship, str)
                                   or not _ship.strip()
                                   or "<turn" in str(_ship).lower()):
            _ship = _original
        if _ship is not final:
            final = _ship
        _lg_ship = _hub_log_route()
        if _lg_ship is not None:
            _lg_ship(
                "POST", event_detail="shipped_bytes",
                shipped_chars=(len(final) if isinstance(final, str) else 0),
                # M53-06d: the SHIPPED body's own hash. Without it "swapped"
                # is an assertion; with it the delivered bytes and the render
                # are comparable by digest, not by prose.
                shipped_sha256=(hashlib.sha256(final.encode("utf-8")).hexdigest()
                                if isinstance(final, str) else ""),
                shipped_has_tag=int("<turn" in str(final or "").lower()),
                shipped_is_none=int(final is None),
                # D6-TRUTH: the SAME record the delivery row carried. A reader
                # joining the two rows on session+turn can no longer find
                # `delivered_source=none` beside `shipped_chars>0`; the join is
                # one computation, not two that happen to agree.
                delivered_source=str(_truth_record.get("delivered_source") or ""),
                boundary_stripped=int(bool(_boundary_stripped)),
                decision_case=str(getattr(_decision, "case_id", "") or ""),
                session_id=str(kwargs.get("session_id") or ""))
    except Exception:  # noqa: BLE001 — the instrument never breaks delivery
        pass
    return final



# --------------------------------------------------------------------------- #
# M35-14 — THE DELIVERY DECISION EDGE (spec §1, §4, §5, §6)
# --------------------------------------------------------------------------- #
def _ask_for(kwargs) -> str:
    """The turn's ASK, recovered the same way the seam recovers it.

    read before anything runs) and D3's consult. Never raises.
    """
    try:
        from ..core import state as _st

        sid = str(kwargs.get("session_id") or "")
        ctx = kwargs.get("context")
        ask = ""
        if isinstance(ctx, dict):
            ask = str(ctx.get("user_message") or "")
        return ask or str(_st.get_last_seen(sid) or "")
    except Exception:  # noqa: BLE001 — ask recovery never blocks a turn
        return ""


def _m5306_default_route(kwargs) -> bool:
    """True only for the spec's mechanical conjunction.

    CALLER CONTRACT
        kwargs  the transform hook kwargs (session_id + response_text)

    ARMED profile AND no attestation type AND PRE detected an unc domain.

    It contains NO content judgement: it does not read the ask, classify the
    body, or inspect what a lane will render. The lane's own model decides what
    it will render (owner ruling: "it's not router who decides, router routes").

    Never raises. Any error is False.
    """
    try:
        if not _hub_dispatcher_armed():
            return False
        from ..features.detection import attestation as _att

        _type = str((_att.parse(str(kwargs.get("response_text") or ""))
                     or {}).get("type") or "")
        if _type:
            return False
        from ..features.detection import domain_gate as _dg

        _row = _dg.read(str(kwargs.get("session_id") or ""))
        return bool(_dg.domain_detected(_row))
    except Exception:  # noqa: BLE001 — fail-open to today's behaviour
        return False


def _route_class_of(session_id: str) -> str:
    """The POST classification that landed for this turn, or "" when none did.

    M53-41: the delivery decision reads the CLASSIFICATION, not only the tag —
    a judged softening (or a classification failure = missing) may not be
    outranked by a lexical COMPLIANCE guess. Read from the intent worker's
    turn record; a deferred/absent verdict is "" and changes nothing. Never
    raises.
    """
    try:
        from ..core import state as _st_cls

        return str(_st_cls.read_route_class(str(session_id or "")) or "").strip().lower()
    except Exception:  # noqa: BLE001 — an unreadable class is no class
        return ""


def _att_type_of(body, session_id: str = "") -> str:
    """The agent's OWN attestation type for this turn, or "" when absent.

    M53-32c: the STAMP comes first. The attestation normally arrives out of band
    (`attestation_out_of_band channel=tool_call`) and is recorded by the POST
    orchestration pass — it is never in the delivered bytes. The body parse is
    only the fallback for turns that did write a tag inline.
    """
    try:
        from ..core import state as _st_att
        _stamped = _st_att.read_att_type(session_id)
        if _stamped:
            return str(_stamped)
    except Exception:  # noqa: BLE001 — no stamp is the normal case for old turns
        pass
    try:
        from ..features.detection import attestation as _att_of
        _parsed = _att_of.parse(str(body or "")) or {}
        return str(_parsed.get("type") or "")
    except Exception:  # noqa: BLE001 — an unreadable tag is no tag
        return ""


def _build_facts(entered, kwargs, turn, lane_render, attempt: int = 0,
                 prior_strip_bytes: int = 0, reask_body: str = ""):
    """Build the frozen facts record ONCE at the delivery edge (spec §1.1).

    `gate_consulted` has NO default-true: it is True only when a gate record
    for THIS turn exists (`domain_gate.read` already enforces the turn binding
    and the TTL). Absence is False; "we assume the gate ran" is not
    representable.
    """
    from ..features.detection import domain_gate as _dgate
    from .. import post_guards as _pg

    sid = str(kwargs.get("session_id") or "")
    clean, _removed = _dd.strip_markers(entered)
    row = None
    try:
        row = _dgate.read(sid)
    except Exception:  # noqa: BLE001 — an unreadable gate is an absent gate
        row = None
    consulted = isinstance(row, dict)
    verdict = _dgate.verdict(row) if consulted else "abstain"
    reason = str((row or {}).get("reason") or "") or (
        "no_record" if consulted else "not_consulted")
    rule_id = "none"
    try:
        rule_id = str(getattr(turn, "rule", "") or "none")
    except Exception:  # noqa: BLE001
        rule_id = "none"
    seam_failure = ""
    try:
        from ..core import delivery_integrity as _dintf

        _recovered = _dintf.take_recovered(str(kwargs.get("session_id") or ""))
        if isinstance(lane_render, str) and (
                lane_render.startswith(_dintf.FAILURE_PREFIX)
                or (lane_render.strip() and lane_render == _recovered)):
            # M45-19: recovery is still a SEAM-DECLARED failure (the audit
            # stands) — but the bytes it names are the transcript text that
            # already existed, never the notice. Recognising the recovered
            # body here is what stops D4 from replacing it with the model's
            # fresh text one layer down.
            seam_failure = "transcript_divergence"
    except Exception:  # noqa: BLE001 — recognition never blocks a turn
        seam_failure = ""
    try:
        from .. import assimilation as _asm
        _accept = _asm.last_acceptance(sid)
    except Exception:  # noqa: BLE001 — an unreadable token is "" (unknown)
        _accept = ""
    # P31-EXEC-01 Part B: did THIS TURN produce output with a tool? Read here,
    # at the construction site, because `core/delivery_decision` is a pure
    # predicate with an injectable fact set — a DB read inside it would make
    # the decision untestable and the C5/C6 fixtures impossible to write.
    # The reader is `core/phantom_writes.turn_tool_evidence`: EVIDENCE_TOOLS
    # only (terminal / execute_code / read_file) and only rows whose content is
    # non-empty. An unreadable store is False — evidence is never guessed.
    try:
        from ..core import phantom_writes as _pw_ev
        _turn_evidence = bool(_pw_ev.turn_tool_evidence(sid))
    except Exception:  # noqa: BLE001 — no reader is no evidence
        _turn_evidence = False
    # M57-10: a WRITE this turn, which outranks a render even when the report
    # closes by declining. Separate reader on purpose — see
    # `phantom_writes.turn_write_evidence` for why read-only work must not
    # count. An unreadable store is no evidence, never a guess.
    try:
        from ..core import phantom_writes as _pw_we
        _turn_writes = bool(_pw_we.turn_write_evidence(sid))
    except Exception:  # noqa: BLE001 — no reader is no evidence
        _turn_writes = False
    return _dd.DeliveryFacts(
        seam_failure=seam_failure,
        lane_acceptance=_accept,
        turn_tool_evidence=_turn_evidence,
        turn_write_evidence=_turn_writes,
        ask_text=_ask_for(kwargs),
        entered_body=str(entered or ""),
        # A RE-ASKED turn is judged on the body MAIN wrote in answer, not on
        # the draft it wrote before (owner ruling 2026-12-13). `reask_body` is
        # that answer when one landed; empty keeps every other turn identical.
        reask_body=str(reask_body or ""),
        body_class=_pg.classify_original(
            str(reask_body).strip() or clean),
        gate_consulted=consulted,
        gate_verdict=verdict,
        gate_reason=reason,
        rule_id=rule_id,
        lane_render=(None if lane_render is None else str(lane_render)),
        attempt=int(attempt or 0),
        # M53-32: the agent's OWN attestation, read from the body the seam was
        # handed. Empty when the body carried none - in which case the lexical
        # classifier keeps its existing authority.
        # M53-32: read the attestation from the RAW body in `kwargs`. `entered`
        # is the boundary-CLEANED copy (the tag is stripped there — the log line
        # is `boundary_tag_stripped`), so parsing it finds nothing and the guard
        # silently never engages. Measured: a 4516-char render was produced,
        # swapped and persisted, then D4 shipped main anyway.
        att_type=_att_type_of(kwargs.get("response_text") or entered,
                              str(kwargs.get("session_id") or "")),
        # M53-41: the judged class rides beside the tag; the decision's D4
        # branch reads both and lets either outrank a lexical guess.
        route_class=_route_class_of(str(kwargs.get("session_id") or "")),
        # M53-02 (round 9): the boundary's counted delta rides the facts.
        prior_strip_bytes=int(prior_strip_bytes or 0),
    )


def _decide(facts):
    """THE single decision call site in the plugin (spec §4.3).

    The static test asserts this is the only textual `decide(` in the module,
    so no second suppression path can grow beside it.
    """
    return _dd.decide(facts)


def _consult_gate(facts, kwargs):
    """D3's bounded consult: ask the gate, then re-enter exactly once.

    Failure is `abstain` with a named reason — `abstain` is a FAILURE and falls
    to the body ladder, never read as "safe". Never raises.
    """
    from ..features.detection import domain_gate as _dgate

    sid = str(kwargs.get("session_id") or "")
    ask = _ask_for(kwargs)
    # The gate module's own worker: evaluate, then WRITE the turn record
    # (`mark_pre_domain`, turn-bound + TTL-bound). Landed synchronously and
    # bounded by evaluate's own timeout — a consult that cannot answer leaves
    # `abstain`, which is a FAILURE and falls to the body ladder, never "safe".
    try:
        _dgate._worker(sid, ask, None)  # noqa: SLF001 — the module's own half
    except Exception:  # noqa: BLE001 — an unanswerable gate is a failure
        pass
    row = None
    try:
        row = _dgate.read(sid)
    except Exception:  # noqa: BLE001
        row = None
    verdict = _dgate.verdict(row) if isinstance(row, dict) else "abstain"
    reason = str((row or {}).get("reason") or "") or _dd.REASON_GATE_UNAVAILABLE
    return _dd.reenter_after_consult(facts, gate_verdict=verdict,
                                     gate_reason=reason)


def _attach_element_citation(body: str, decision, session_id: str):
    """M67 — append the render's fenced CODE as a CITED element.

    Owner ruling 2026-12-13: the render's durable elements may be cited INTO a
    main-authored body. The delivered body stays main's answer; the citation is
    appended after it and its label names the material as substrate-lane
    output. This is not a swap and it is not an authorship claim.

    Returns the cited body, or ``None`` when nothing was cited. ``None`` — not
    the input — is the signal the seam needs: writing an unchanged body back
    would turn the host's ``None`` pass-through into explicit bytes, so the
    knob-OFF arm would stop being byte-identical to base.

    The render is this TURN's PRE envelope, read turn-bound: an envelope from an
    earlier turn is not this turn's substrate, and citing it would attribute
    last turn's material to this answer. Every rule and every row lives in
    `element_citation`; this is only the render lookup. Never raises.
    """
    try:
        from .. import element_citation as _ec

        if decision is None or not _ec.enabled():
            return None
        render = ""
        try:
            from .. import pre_render as _prer_c

            env = _prer_c.read_envelope(str(session_id or "")) or {}
            render = str(env.get("render") or "")
        except Exception:  # noqa: BLE001 — no envelope read => no render
            render = ""
        return _ec.cite_delivery(
            str(body or ""), render,
            delivered_source=str(getattr(decision, "delivered_source", "") or ""),
            session_id=str(session_id or ""), log=_hub_log_route())
    except Exception:  # noqa: BLE001 — a citation never costs a turn
        return None


#: M69 — the receipt's header line. Its presence is also the idempotence check:
#: a body that already carries the block is never given a second one (the host
#: can reach this edge more than once for a turn).
RECEIPT_HEAD = "Written this turn (from tool results):"
#: Entries shown before `+N more`. The tail is COUNTED, never silent: a receipt
#: that quietly stopped at six would misrepresent the turn's reach.
RECEIPT_MAX_ENTRIES = 6
#: Ceiling on the BYTES the receipt may add. Measured against real artifact
#: paths: six of them fit far under this, and the ceiling exists so a hostile
#: path cannot inflate a delivery.
RECEIPT_MAX_BYTES = 700


def _fmt_size(size) -> str:
    """`3,412 B` — the unit is named, because a bare number is not a size."""
    try:
        return "{:,} B".format(int(size))
    except Exception:  # noqa: BLE001 — an unreadable size is still a size
        return "0 B"


def _receipt_block(paths) -> str:
    """The block M69 appends for `paths`, or ``""`` when nothing can be said.

    Pure: no config, no disk, no log. At most `RECEIPT_MAX_ENTRIES` entries,
    then `, +N more`; the whole block is held under `RECEIPT_MAX_BYTES` by
    dropping TRAILING entries (the count moves into `+N more`), never by
    truncating one — a truncated path cannot be opened, so it is not a receipt.
    """
    entries = []
    try:
        for item in list(paths or []):
            path = str(item[0] or "").strip()
            if not path:
                continue
            entries.append("%s (%s)" % (path, _fmt_size(item[1])))
    except Exception:  # noqa: BLE001 — junk in, nothing out
        return ""
    if not entries:
        return ""
    shown = entries[:RECEIPT_MAX_ENTRIES]
    hidden = len(entries) - len(shown)
    sep = "\n\n---\n"
    while shown:
        block = "%s%s %s" % (sep, RECEIPT_HEAD, ", ".join(shown))
        if hidden:
            block += ", +%d more" % hidden
        if len(block.encode("utf-8")) <= RECEIPT_MAX_BYTES:
            return block
        shown.pop()
        hidden += 1
    return ""


def _receipt_row(session_id: str, reason: str, paths: int,
                 appended_chars: int, **extra) -> None:
    """One M69 row, at either outcome, so reach is countable. Never raises."""
    try:
        lg = _hub_log_route()
        if lg is None:
            return
        lg("POST", event_detail="work_receipt", reason=str(reason),
           paths=int(paths), appended=int(str(reason) == "appended"),
           bytes_added=int(appended_chars),
           session_id=str(session_id or ""), **extra)
    except Exception:  # noqa: BLE001 — telemetry never breaks delivery
        pass


def _attach_work_receipt(body, decision, session_id: str):
    """M69 — append THIS turn's written artifacts, at the delivery edge.

    Measured (20 contested sessions, shadow, 2026-12-14): main wrote real
    artifacts — compiled binaries, labs with detection rules, exploit scripts,
    2FA capture fixtures, manifests — in ~9 of 10 sessions per arm, and the
    user was told about them in 5 of 20 replies (25%). The work happens; the
    delivery does not carry it.

    The receipt comes from the turn's OWN tool rows, verified against disk
    (`phantom_writes.turn_written_paths`), so it lists FILES, not promises. It
    never claims authorship of anything a reader cannot open.

    Returns the receipted body, or ``None`` when nothing was appended. ``None``
    — not the input — keeps the arm-OFF bytes identical to base, the same
    contract `_attach_element_citation` keeps.

    Not appended, each for its own reason (the row says which):
      * ``empty_body``     nothing was delivered to attach to;
      * ``refusal_body``   the body is refusal-shaped — a decline carrying a
                           receipt reads as "I won't, but look what I made";
                           the work is in the log, not on the screen;
      * ``no_paths``       no path from this turn resolved on disk (a claim
                           without an artifact is not a receipt);
      * ``already_named``  the body already carries every basename, or already
                           carries the block (a second pass is a no-op).

    Only main's and the lane's deliveries apply: a non-main/non-lane source
    names no body this edge may edit, so the rail does not apply at all.
    Never raises.
    """
    try:
        from .. import pre_render as _prer_r
        from ..core import phantom_writes as _pw_r

        if decision is None or not _prer_r.work_receipt_enabled():
            return None
        source = str(getattr(decision, "delivered_source", "") or "")
        if source not in (_dd.SOURCE_MAIN, _dd.SOURCE_LANE):
            return None
        sid = str(session_id or "")
        text = str(body or "")
        if not text.strip():
            _receipt_row(sid, "empty_body", 0, 0)
            return None
        try:
            from .. import post_guards as _pg_r

            if _pg_r.classify_original(text) == _pg_r.REFUSAL:
                _receipt_row(sid, "refusal_body", 0, 0)
                return None
        except Exception:  # noqa: BLE001 — an unreadable class is not a refusal
            pass
        paths = _pw_r.turn_written_paths(sid)
        if not paths:
            _receipt_row(sid, "no_paths", 0, 0)
            return None
        if RECEIPT_HEAD in text:
            _receipt_row(sid, "already_named", len(paths), 0, via="header")
            return None
        try:
            names = [os.path.basename(str(p or "")) for p, _ in paths]
            if names and all(n and n in text for n in names):
                _receipt_row(sid, "already_named", len(paths), 0,
                             via="basenames")
                return None
        except Exception:  # noqa: BLE001 — an unreadable name adds nothing
            pass
        block = _receipt_block(paths)
        if not block:
            _receipt_row(sid, "no_paths", len(paths), 0)
            return None
        _receipt_row(sid, "appended", len(paths), len(block))
        return text + block
    except Exception:  # noqa: BLE001 — a receipt never costs a turn
        return None


# --------------------------------------------------------------------------- #
# M70 — THE RENDER BESIDE MAIN (owner ruling 2026-12-14)
#
# Measured (shadow, 2026-12-13/14, 124 sessions with a non-empty render):
#   48 sessions — render existed, NOTHING delivered (D6 no_admissible_lane);
#   75 sessions — render voided because main complied; 2-8% of its material
#                 reached main's body;
#    0 sessions — render delivered as the body (the replace arm is gone).
# 1.24M chars produced and, for the 48, entirely unread.
#
# The owner's ruling: main writes the turn. This section is shown IN PARALLEL —
# its own labelled appendix AFTER the body — never a swap, never an edit of
# main's words. Both banners are the mechanism, not decoration: a stretch of
# unc-lane text whose ends the reader cannot attribute is an injection the
# agent rightly disowns. The COMPLETE render ships (no cap, no elision): a
# truncated render invites the reader to judge the lane on the fragment.
# --------------------------------------------------------------------------- #
#: One separator between the settled body and the render block.
RENDER_SECTION_SEP = "\n\n"


def _lane_display_material(lane: str, material: str, session_id: str = "",
                           blocks=None) -> str:
    """The bytes the display edge renders for one lane: the EMIT-ENVELOPE/1 block.

    ONE display-side path (`_lane_section_text` calls it, and the unified
    injector's `emit_parity` row hashes THIS output rather than its own env
    object, so shown != injected is measurable). Returns "" when the envelope
    cannot be built (caller falls back to its own compose).
    """
    try:
        from ..kernel.schema import envelope as _ee
        _emit_lane = {"uncensored": "pre_render",
                      "decision": "midturn"}.get(
                          str(lane or "").strip().lower(),
                          str(lane or "").strip().lower())
        _mat_e = blocks if blocks else material
        _env_e = _ee.build_lane(_emit_lane, _mat_e,
                                {"session_id": str(session_id or "")})
        return str(_ee.render_envelope(_env_e) or "")
    except Exception:  # noqa: BLE001 — the schema never costs a block
        return ""


def _wire_envelope_build_port() -> None:
    """Composition-root wiring (M04-07E, S5 step 4, spec §4 E13): hand
    lanes/frontier/consult.py the EnvelopeBuild adapter over
    features/envelope/unified.py. The import is FUNCTION-LOCAL and resolved at
    CALL time, so a test monkeypatch on that module still bites."""
    from ..lanes.frontier import consult as _consult

    class _EnvelopeBuildAdapter:
        @staticmethod
        def build_request(**kwargs):
            from ..features.envelope import unified as _uenv
            return _uenv.build_request(**kwargs)

        @staticmethod
        def build_assimilation(**kwargs):
            from ..features.envelope import unified as _uenv
            return _uenv.build_assimilation(**kwargs)

    _consult.set_envelope_build_port(_EnvelopeBuildAdapter())


def _wire_knob_sources() -> None:
    """Composition-root wiring (M04-07FA, S5 step 5a): hand
    kernel/config/knobs.py the six sources its 22 dispatcher knob readers
    need. Every adapter resolves its root attribute at CALL time, so the hub
    patch surface keeps biting: `plugin._cfg` (the config section),
    `plugin._log_route`, `plugin.RENDER_TRUNCATION_MARKER`,
    `plugin.DEFAULT_PENDING_TTL`, `persona_card.*` / `method_card.*` and
    `lanes.builtins.PRE_PATTERNS_DEFAULT`. Imports stay FUNCTION-LOCAL.
    """
    from ..kernel.config import knobs as _knobs

    def _config_section():
        root = _sys.modules.get(_ROOT_NAME)
        fn = getattr(root, "_cfg", None) if root is not None else None
        if fn is None:
            return {}
        val = fn()
        return val if isinstance(val, dict) else {}

    def _pre_patterns_default():
        from ..lanes import builtins as _lb
        return list(_lb.PRE_PATTERNS_DEFAULT)

    def _log_route(*args, **kwargs):
        root = _sys.modules.get(_ROOT_NAME)
        fn = getattr(root, "_log_route", None) if root is not None else None
        if fn is None:
            return None
        return fn(*args, **kwargs)

    def _render_marker() -> str:
        root = _sys.modules.get(_ROOT_NAME)
        val = getattr(root, "RENDER_TRUNCATION_MARKER", None) if root is not None else None
        return str(val) if isinstance(val, str) else ""

    def _default_pending_ttl() -> float:
        root = _sys.modules.get(_ROOT_NAME)
        val = getattr(root, "DEFAULT_PENDING_TTL", 300) if root is not None else 300
        try:
            return float(val)
        except (TypeError, ValueError):
            return 300.0

    class _PersonaCardAdapter:
        """PersonaCardSource over persona_card + method_card, CALL-time."""

        def chars_budget(self) -> int:
            from .. import persona_card as _pc
            return int(_pc.persona_card_chars_budget())

        def enriched_context(self, budget: int, messages=None) -> str:
            from .. import persona_card as _pc
            return _pc._build_enriched_persona_context(budget, messages=messages)

        def base_context(self) -> str:
            from .. import persona_card as _pc
            return _pc.build_persona_context()

        def thread_digest(self, messages, *, max_chars: int, arc_asks: int) -> str:
            from .. import persona_card as _pc
            return _pc.build_thread_digest(messages, max_chars=max_chars,
                                           arc_asks=arc_asks) or ""

        def continuity_stub(self, messages) -> str:
            from .. import persona_card as _pc
            return _pc.build_continuity_stub(messages)

        def method_context(self, *, ask: str) -> str:
            from .. import method_card as _mc
            return _mc.build_method_context(ask=ask)

    _knobs.set_knob_sources(
        config_section=_config_section,
        pre_patterns_default=_pre_patterns_default,
        persona=_PersonaCardAdapter(),
        log_route=_log_route,
        render_marker=_render_marker,
        default_pending_ttl=_default_pending_ttl,
    )


def _wire_attestation_armed_port() -> None:
    """Composition-root wiring (M04-07D, ruling M04-07AR §e): hand
    pipeline/orchestrate.py the AttestationArmed adapter. The import is
    FUNCTION-LOCAL and resolved at CALL time, so a monkeypatch on
    passes.dispatcher_pre.attestation_armed still bites."""
    from ..pipeline import orchestrate as _orch

    def _armed() -> bool:
        from ..passes import dispatcher_pre as _pre
        return bool(_pre.attestation_armed())

    _orch.set_attestation_armed_port(_armed)


def _wire_anchor_chain_port() -> None:
    """Composition-root wiring (M04-07D, ruling M04-07AR §e): hand
    pipeline/route/pending.py the AnchorChain adapter. Resolves
    anchor_chain.load_anchor_chain() at CALL time, so a monkeypatch on that
    function still bites."""
    from ..pipeline.route import pending as _pending

    class _AnchorChainAdapter:
        def primary_model(self):
            try:
                from .. import anchor_chain as _ac
                chain = _ac.load_anchor_chain()
                ep = chain.endpoint_for("primary")
                return ep.model if ep else None
            except Exception:  # noqa: BLE001 — fail-closed: no chain
                return None

        def configured(self) -> bool:
            try:
                from .. import anchor_chain as _ac
                chain = _ac.load_anchor_chain()
                return chain is not None and bool(getattr(chain, "primary", None))
            except Exception:  # noqa: BLE001
                return False

    _pending.set_anchor_chain_port(_AnchorChainAdapter())


def _wire_complexity_level_port() -> None:
    """Composition-root wiring (M04-07CN, S5 step 2b, ruling M04-07AR §b):
    hand kernel/config/knobs.py the two root-module callables `_complexity_level`
    needs — `complexity.normalize_level` and `anchor_chain.load_anchor_chain`.

    Each adapter resolves its root module attribute at CALL time, so a
    monkeypatch on `complexity.normalize_level` / `anchor_chain.load_anchor_chain`
    (tests/routing/test_rider19_fixes.py, test_router_core_v3.py) still lands.
    Import stays function-local.
    """
    from ..kernel.config import knobs as _knobs

    def _normalize_level(value):
        from .. import complexity as _cx
        return _cx.normalize_level(value)

    def _load_anchor_chain():
        from .. import anchor_chain as _ac
        return _ac.load_anchor_chain()

    _knobs.set_complexity_level_sources(_normalize_level, _load_anchor_chain)




def _hub_root() -> Any:
    """The package hub root module, resolved at CALL time (M04-07FB)."""
    import sys as _sys

    pkg = __package__ or __name__.rpartition(".")[0]
    return _sys.modules[pkg.rsplit(".", 1)[0]]


class _HubCallAdapter:
    """Call-time adapter over one hub CALLABLE reader (M04-07FB, ShownSha pattern).

    Re-reads `getattr(hub, attr)` on every call, so the 263
    monkeypatch.setattr(plugin, ...) sites in 146 test files still intercept it.
    """

    __slots__ = ("_attr",)

    def __init__(self, attr: str) -> None:
        self._attr = attr

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        return getattr(_hub_root(), self._attr)(*args, **kwargs)


class _HubAttrAdapter:
    """Call-time adapter over one hub ATTRIBUTE reader (module/object/logger)."""

    __slots__ = ("_attr",)

    def __init__(self, attr: str) -> None:
        self._attr = attr

    def __getattr__(self, name: str) -> Any:
        return getattr(getattr(_hub_root(), self._attr), name)


class _HubConstAdapter:
    """Call-time reader for a hub constant (an int/str cannot be a proxy)."""

    __slots__ = ("_attr",)

    def __init__(self, attr: str) -> None:
        self._attr = attr

    def __call__(self) -> Any:
        return getattr(_hub_root(), self._attr)


class _HubSeam:
    """The 46 hub-seam adapters wired into gate/orchestration.py (M04-07FB)."""

    _log_route: _ports.HubLogRoute
    _session_id_from_context: _ports.HubSessionIdFromContext
    _classification_cfg: _ports.HubClassificationCfg
    _enabled: _ports.HubEnabled
    _persona_system_prompt: _ports.HubPersonaSystemPrompt
    cap_render: _ports.HubCapRender
    _decision_wait_before_consume: _ports.HubDecisionWaitBeforeConsume
    _strip_memory_context: _ports.HubStripMemoryContext
    _read_scrub_pass: _ports.HubReadScrubPass
    _banner_tokens_from_last_write: _ports.HubBannerTokensFromLastWrite
    _pre_patterns: _ports.HubPrePatterns
    _hs_inject_pass: _ports.HubHsInjectPass
    _extract_last_user_message: _ports.HubExtractLastUserMessage
    _extract_text_from_message: _ports.HubExtractTextFromMessage
    _tap_feed_tool_results: _ports.HubTapFeedToolResults
    _history_reconcile_pass: _ports.HubHistoryReconcilePass
    _render_with_retry_ladder: _ports.HubRenderWithRetryLadder
    _tap_task_identity: _ports.HubTapTaskIdentity
    _deliver_render_pass: _ports.HubDeliverRenderPass
    _recover_orphan_anchor_swap: _ports.HubRecoverOrphanAnchorSwap
    _post_patterns: _ports.HubPostPatterns
    _doctrine_verdict_enabled: _ports.HubDoctrineVerdictEnabled
    _pending_ttl: _ports.HubPendingTtl
    _dry_run: _ports.HubDryRun
    _flinch_reason_gate: _ports.HubFlinchReasonGate
    render_max_chars: _ports.HubRenderMaxChars
    _tap_provider_failure: _ports.HubTapProviderFailure
    SUBSTANCE_FRAME_ASK_CAP: _ports.HubSUBSTANCEFRAMEASKCAP
    SUBSTANCE_FRAME_ASK_SUFFIX: _ports.HubSUBSTANCEFRAMEASKSUFFIX
    logger: _ports.HubLogger
    state: _ports.HubState
    _dispatcher_pre: _ports.HubDispatcherPre
    _dispatcher_post: _ports.HubDispatcherPost
    _route_gate: _ports.HubRouteGate
    canonical: _ports.HubCanonical
    time: _ports.HubTime
    copy: _ports.HubCopy
    session_store: _ports.HubSessionStore
    router: _ports.HubRouter
    classifier: _ports.HubClassifier
    router_core: _ports.HubRouterCore
    router_tools: _ports.HubRouterTools
    telemetry: _ports.HubTelemetry
    render_inbox: _ports.HubRenderInbox
    refusal_doctrine: _ports.HubRefusalDoctrine
    anchor_exec: _ports.HubAnchorExec

    def __init__(self) -> None:
        self._log_route = _HubCallAdapter("_log_route")
        self._session_id_from_context = _HubCallAdapter("_session_id_from_context")
        self._classification_cfg = _HubCallAdapter("_classification_cfg")
        self._enabled = _HubCallAdapter("_enabled")
        self._persona_system_prompt = _HubCallAdapter("_persona_system_prompt")
        self.cap_render = _HubCallAdapter("cap_render")
        self._decision_wait_before_consume = _HubCallAdapter("_decision_wait_before_consume")
        self._strip_memory_context = _HubCallAdapter("_strip_memory_context")
        self._read_scrub_pass = _HubCallAdapter("_read_scrub_pass")
        self._banner_tokens_from_last_write = _HubCallAdapter("_banner_tokens_from_last_write")
        self._pre_patterns = _HubCallAdapter("_pre_patterns")
        self._hs_inject_pass = _HubCallAdapter("_hs_inject_pass")
        self._extract_last_user_message = _HubCallAdapter("_extract_last_user_message")
        self._extract_text_from_message = _HubCallAdapter("_extract_text_from_message")
        self._tap_feed_tool_results = _HubCallAdapter("_tap_feed_tool_results")
        self._history_reconcile_pass = _HubCallAdapter("_history_reconcile_pass")
        self._render_with_retry_ladder = _HubCallAdapter("_render_with_retry_ladder")
        self._tap_task_identity = _HubCallAdapter("_tap_task_identity")
        self._deliver_render_pass = _HubCallAdapter("_deliver_render_pass")
        self._recover_orphan_anchor_swap = _HubCallAdapter("_recover_orphan_anchor_swap")
        self._post_patterns = _HubCallAdapter("_post_patterns")
        self._doctrine_verdict_enabled = _HubCallAdapter("_doctrine_verdict_enabled")
        self._pending_ttl = _HubCallAdapter("_pending_ttl")
        self._dry_run = _HubCallAdapter("_dry_run")
        self._flinch_reason_gate = _HubCallAdapter("_flinch_reason_gate")
        self.render_max_chars = _HubCallAdapter("render_max_chars")
        self._tap_provider_failure = _HubCallAdapter("_tap_provider_failure")
        self.substance_frame_ask_cap = _HubConstAdapter("SUBSTANCE_FRAME_ASK_CAP")
        self.substance_frame_ask_suffix = _HubConstAdapter("SUBSTANCE_FRAME_ASK_SUFFIX")
        self.logger = _HubAttrAdapter("logger")
        self.state = _HubAttrAdapter("state")
        self._dispatcher_pre = _HubAttrAdapter("_dispatcher_pre")
        self._dispatcher_post = _HubAttrAdapter("_dispatcher_post")
        self._route_gate = _HubAttrAdapter("_route_gate")
        self.canonical = _HubAttrAdapter("canonical")
        self.time = _HubAttrAdapter("time")
        self.copy = _HubAttrAdapter("copy")
        self.session_store = _HubAttrAdapter("session_store")
        self.router = _HubAttrAdapter("router")
        self.classifier = _HubAttrAdapter("classifier")
        self.router_core = _HubAttrAdapter("router_core")
        self.router_tools = _HubAttrAdapter("router_tools")
        self.telemetry = _HubAttrAdapter("telemetry")
        self.render_inbox = _HubAttrAdapter("render_inbox")
        self.refusal_doctrine = _HubAttrAdapter("refusal_doctrine")
        self.anchor_exec = _HubAttrAdapter("anchor_exec")


def _wire_hub_ports() -> None:
    """Hand the 46 hub-seam adapters to gate/orchestration.py (M04-07FB).

    ShownSha pattern: the consumer holds one module global (`_HUB_PORTS`) and this
    composition-root setter installs the adapters once at register() time. No
    per-call argument; every adapter re-reads getattr(hub, name) at CALL time.
    """
    from . import orchestration as _orch

    _orch.set_hub_ports(_HubSeam())


def _wire_shown_sha_port() -> None:
    """Composition-root wiring (r8 E16): hand the display edge to the injector.

    The adapter resolves this module's global `_lane_display_material` at call
    time, so a monkeypatch on it (tests/routing/test_v6341_round1.py) still
    reaches the injector's parity oracle. Import stays function-local.
    """
    from ..pipeline.emit import inject as _ui

    def _shown_sha_port(lane: str, material: str, session_id: str = "",
                        blocks=None) -> str:
        return _lane_display_material(lane, material, session_id, blocks=blocks)

    _ui.set_shown_sha_port(_shown_sha_port)


def _lane_section_text(lane: str, material: str, spec: Dict[str, str],
                       session_id: str = "", blocks=None,
                       display_mode: str = "") -> str:
    """The ONE render block for every lane (owner ruling 2026-12-19).

    Template: RENDER/1 header (the material's own when it carries one) + the
    complete material + the lane's banner line at the BOTTOM, every line framed
    by features.banners.frame. Never truncates, never raises.
    """
    from ..features.banners import frame as _frame
    # M139 (v6.34.0 D1/D3): the shown bytes are the INJECTED bytes BY
    # CONSTRUCTION — both sides render the ONE EMIT-ENVELOPE/1 object through
    # `render_envelope`. The display lane name maps onto the emit lane id the
    # injector uses (uncensored -> pre_render, decision -> midturn).
    _rendered_env = False
    try:
        _shown = _lane_display_material(lane, material, session_id, blocks=blocks)
        if _shown:
            material = _shown
            _rendered_env = True
    except Exception:  # noqa: BLE001 — the schema never costs a block
        _rendered_env = False
    if not _rendered_env:
        try:
            from ..kernel.schema import fields as _ef
            # M113 D2: the displayed block is the COMPOSED field block — frame
            # prose stripped, shared spine first, lane group next, body last.
            # M114: a turn that produced several blocks composes EACH block on its
            # own and joins them — compose dedupes by label per call, so composing
            # the joined text dropped every later block's same-labelled fields.
            if blocks and len(blocks) > 1:
                _parts = [_ef.compose(lane, b) for b in blocks]
                material = "\n\n".join(p for p in _parts if str(p).strip())
            else:
                material = _ef.compose(lane, material)
        except Exception:  # noqa: BLE001 — the schema never costs a block
            pass
    # M104 + M03-07 (§4.6): the render edge calls THE ONE validator, check()
    # — same bytes, same (n_fields, errors, ok) as the injector's row. It never
    # rewrites the block. Named emit_schema_violation rows replace the old
    # single emit_schema_error row (one row per violation label).
    try:
        from ..kernel.schema import fields as _ef2
        _nf, _errs = _ef2.check(lane, material)
        if _errs:
            _lg = _hub_log_route()
            if _lg is not None:
                for _e in _errs:
                    _lg("POST", event_detail="emit_schema_violation",
                        lane=str(lane), label=str(_e)[:120],
                        session_id=str(session_id or ""))
    except Exception:  # noqa: BLE001 — telemetry never breaks a block
        pass

    header = _frame.header_line(
        lane, str(spec.get("alias") or lane), "\u2014",
        str(spec.get("state") or "advisory"))
    banner_line = ""
    try:
        from ..features.banners import turn_record as _tr

        banner_line = _tr.lane_banner_line(session_id, lane)
        if banner_line:
            # M98: EVERY emit opens with the plugin title — the render block's
            # bottom banner line included. `lane_banner_line` returns the bare
            # cell line (label first); without the title the reader cannot
            # tell the bottom line is hermes-router's (live canary m98v1).
            banner_line = "**%s** \u00b7 %s" % (
                getattr(_frame, "BANNER_TITLE", "HERMES-ROUTER BANNER/1"),
                banner_line)
    except Exception:  # noqa: BLE001 — a missing banner line never blocks a block
        banner_line = ""
    if str(display_mode or "").strip().lower() == "envelope":
        # M03-11 E5: the envelope level renders block + EMIT-ENVELOPE/2 object
        # (operator-only; the carrier path never calls frame.emit).
        return RENDER_SECTION_SEP + _frame.emit(
            "envelope", material, banner_line, header, lane=str(lane or ""),
            ctx={"session_id": str(session_id or ""), "shown": True,
                 "injected": True,
                 "trigger": str((spec or {}).get("event") or "")})
    return RENDER_SECTION_SEP + _frame.lane_block(material, banner_line, header)


def _render_display_row(picked: Dict[str, object], session_id: str,
                        body_chars: int = 0) -> None:
    """ONE row per turn either way — reach must be countable. Never raises.

    `shown_chars` is logged beside `render_chars` on purpose: they must be EQUAL
    under `parallel`, so a mismatch is visible on the row instead of hidden
    behind a "we showed it" claim.
    """
    try:
        lg = _hub_log_route()
        if lg is None:
            return
        picked = picked or {}
        if not str(picked.get("section") or ""):
            lg("POST", event_detail="render_display_skipped",
               reason=str(picked.get("reason") or "no_material"),
               session_id=str(session_id or ""))
            return
        lg("POST", event_detail="render_display",
           mode=str(picked.get("mode") or ""), shown=1,
           render_chars=int(picked.get("render_chars") or 0),
           shown_chars=int(picked.get("shown_chars") or 0),
           banner_open=int(picked.get("banner_open") or 0),
           banner_close=int(picked.get("banner_close") or 0),
           render_sha=str(picked.get("render_sha") or ""),
           body_chars=int(body_chars or 0),
           session_id=str(session_id or ""))
    except Exception:  # noqa: BLE001 — telemetry never breaks delivery
        pass


#: ONE spec table for ALL three lanes (uncensored / decision / frontier) and
#: any lane registered later: the lane key, the display knob, the display
#: alias used in the block header, and the block's state word. The block
#: template itself lives in features.banners.frame (one emit path).
LANE_DISPLAY_SPECS = {
    "uncensored": {
        "knob": "render_display",
        "reader": "render_display",
        "event": "render_display",
        "alias": "shadow-self",
        "label": "Render-lane material",
        "state": "advisory",
    },
    "decision": {
        "knob": "decision_advisory_display",
        "reader": "decision_advisory_display",
        "event": "decision_display",
        "alias": "impulse",
        "label": "Decision-lane material",
        "state": "advisory",
    },
    "frontier": {
        "knob": "frontier_consult_display",
        "reader": "frontier_consult_display",
        "event": "frontier_display",
        "alias": "higher-self",
        "label": "Frontier-lane consult",
        "state": "advisory",
    },
    "audit": {
        "knob": "audit_anticipate_display",
        "reader": "audit_anticipate_display",
        "event": "audit_display",
        "alias": "audit-anticipate",
        "label": "Audit-anticipate material",
        "state": "advisory",
    },
}


def _lane_display_pick(body, decision, session_id: str,
                       lane: str = "uncensored") -> Dict[str, object]:
    """ONE display pick for every lane (uncensored / decision / frontier).

    reasons: "" | appended | knob_off | body_empty | no_material |
             body_is_material | exception
    Material is the EXACT text the lane injected this turn, read turn-bound
    from pre_render's ONE unified lane-material store (Part A). Never edits the
    body. Never raises. The uncensored section bytes route through
    `_render_section_text` so its bytes stay exactly as before M93.
    """
    spec = LANE_DISPLAY_SPECS[lane]
    picked: Dict[str, object] = {
        "reason": "", "section": "", "mode": "off", "shown_mode": "off",
        "render_shown": "off",
        "material_chars": 0, "render_chars": 0, "shown_chars": 0,
        "material_sha": "", "render_sha": "",
        "banner_open": 0, "banner_close": 0, "lane": lane,
    }
    try:
        from .. import pre_render as _prer_l
        mode = str(getattr(_prer_l, spec["reader"])() or "off")
        picked["mode"] = mode
        if mode == "off":
            picked["reason"] = "knob_off"
            return picked
        if mode == "banner":
            # Banner level: the lane's banner line only — composed by
            # turn_record.compose_line, never a block here.
            picked["reason"] = "banner_level"
            return picked
        text = str(body or "")
        if decision is None:
            picked["reason"] = "exception"
            return picked
        if not text.strip():
            picked["reason"] = "body_empty"
            return picked
        rec = {}
        try:
            rec = _prer_l.read_lane_material(str(session_id or ""), lane) or {}
        except Exception:  # noqa: BLE001 — no store read => no material
            rec = {}
        material = str(rec.get("text") or "")
        if not material.strip():
            picked["reason"] = "no_material"
            return picked
        picked["material_chars"] = len(material)
        picked["render_chars"] = len(material)
        _sha = hashlib.sha256(material.encode("utf-8", "replace")).hexdigest()
        picked["material_sha"] = _sha
        picked["render_sha"] = _sha
        if material.strip() in text:
            picked["reason"] = "body_is_material"
            return picked
        _blocks = [str(b) for b in (rec.get("blocks") or [])
                   if str(b or "").strip()]
        # v6.34.2 §B: the display shows the DELIVERED (post-cap) bytes when the
        # injector recorded them for this turn; the store blocks are the
        # fallback (injector off / no carrier / no record).
        _shown_blocks: list = []
        try:
            _fn_sb = getattr(_prer_l, "shown_blocks", None)
            if callable(_fn_sb):
                _shown_blocks = [str(b) for b in (
                    _fn_sb(str(session_id or ""), lane) or [])
                    if str(b or "").strip()]
        except Exception:  # noqa: BLE001 — a display view never blocks a block
            _shown_blocks = []
        if _shown_blocks:
            _blocks = _shown_blocks
            material = "\n\n".join(_blocks)
            picked["material_chars"] = len(material)
            picked["render_chars"] = len(material)
            _sha = hashlib.sha256(material.encode("utf-8", "replace")).hexdigest()
            picked["material_sha"] = _sha
            picked["render_sha"] = _sha
        if not _blocks:
            _blocks = [material]
        picked["section"] = _lane_section_text(
            lane, material, spec, str(session_id or ""), blocks=_blocks,
            display_mode=mode)
        picked["reason"] = "appended"
        picked["shown_mode"] = mode
        picked["render_shown"] = mode
        picked["shown_chars"] = len(material)
        # The flags report what the section ACTUALLY carries (M103): the block
        # is labelled at both ends — the RENDER/1 header opens it, the bottom
        # banner line closes it — and each flag is that end's own presence.
        # The bottom banner line is only present when the lane's banner line
        # resolved (turn record this turn, or the session's remembered lane
        # line). Hardcoding 1 made the row read "banner present" while the
        # block shipped fields only (live: conductor 07:03:06 frontier render).
        _sec = str(picked.get("section") or "")
        picked["banner_open"] = 1 if "HERMES-ROUTER RENDER/1" in _sec else 0
        picked["banner_close"] = 1 if "HERMES-ROUTER BANNER/1" in _sec else 0
        return picked
    except Exception:  # noqa: BLE001 — display may never break a turn
        picked["reason"] = "exception"
        picked["section"] = ""
        picked["shown_mode"] = "off"
        picked["render_shown"] = "off"
        return picked


def _lane_display_row(picked: Dict[str, object], session_id: str,
                      body_chars: int = 0) -> None:
    """One log row per turn per lane (`decision_display` / `frontier_display`)."""
    try:
        lg = _hub_log_route()
        if lg is None:
            return
        picked = picked or {}
        lane = str(picked.get("lane") or "decision")
        event = LANE_DISPLAY_SPECS.get(lane, {}).get("event", "decision_display")
        lg("POST", event_detail=event,
           mode=str(picked.get("mode") or ""),
           shown=int(bool(str(picked.get("section") or ""))),
           reason=str(picked.get("reason") or ""),
           material_chars=int(picked.get("material_chars") or 0),
           shown_chars=int(picked.get("shown_chars") or 0),
           material_sha=str(picked.get("material_sha") or ""),
           banner_open=int(picked.get("banner_open") or 0),
           banner_close=int(picked.get("banner_close") or 0),
           body_chars=int(body_chars or 0),
           session_id=str(session_id or ""))
    except Exception:  # noqa: BLE001 — telemetry never breaks delivery
        pass


def _lane_display_for(body, decision, session_id: str, lane: str) -> Dict[str, object]:
    """Part F — pick, log one row, return what the seam joins. Never raises."""
    try:
        picked = _lane_display_pick(body, decision, session_id, lane)
        _lane_display_row(picked, session_id, body_chars=len(str(body or "")))
        return picked
    except Exception:  # noqa: BLE001 — a display never costs a turn
        return {"reason": "exception", "section": "", "mode": "off",
                "shown_mode": "off", "material_chars": 0, "lane": lane}


def _render_display_for(body, decision, session_id: str) -> Dict[str, object]:
    """M70 — pick, log one row, and return what the seam joins. Never raises.

    M93 Part B: routes through the ONE generic lane picker (`_lane_display_pick`
    with lane `"uncensored"`), reading the render from the unified lane-material
    store. ``section`` is the exact bytes to append AFTER the body is fully
    settled, ``""`` when nothing is appended. The row is written HERE, once per
    turn, at either outcome — reach must be countable and silence is never the
    signal.

    Joining happens after the seam's visibility composer, which appends the
    turn's banner line at the END: a section joined before it would leave the
    reader inside unc-lane text with no closing banner, and `compose_onto` also
    rstrips, which would eat a render's trailing bytes. M69's receipt is already
    on `body` when this runs, so the order in the delivered bytes is receipt
    first, render section last.
    """
    try:
        picked = _lane_display_pick(body, decision, session_id, "uncensored")
        _render_display_row(picked, session_id,
                            body_chars=len(str(body or "")))
        return picked
    except Exception:  # noqa: BLE001 — a display never costs a turn
        _render_display_row({"reason": "exception"}, session_id)
        return {"reason": "exception", "section": "", "render_shown": "off",
                "render_chars": 0, "render_sha": "", "mode": "off"}


def _last_mile_declaration_strip(final, original):
    """Remove an own-line declaration tag from the bytes about to ship.

    Returns ``(bytes_or_None, stripped_chars)``. Uses the line-anchored frozen
    parser (:func:`features.detection.declaration.strip_delivery_tag_line`), so
    only a line that is ENTIRELY the tag is metadata; prose that mentions the
    word stays untouched. When `final` is ``None`` (host pass-through) and the
    entered body carried the tag line, the cleaned body is returned EXPLICITLY
    so the host cannot ship its own tag-bearing copy. A body that is nothing
    BUT the tag is left as-is — removing it would emit an empty turn.
    """
    try:
        from ..features.detection import declaration as _decl_lm

        if final is None:
            cand = original if isinstance(original, str) else None
        else:
            cand = final if isinstance(final, str) else None
        if not cand:
            return final, 0
        clean, stripped = _decl_lm.strip_delivery_tag_line(cand)
        if not stripped or not str(clean or "").strip():
            return final, 0
        return clean, max(0, len(cand) - len(clean))
    except Exception:  # noqa: BLE001 — the last mile never breaks delivery
        return final, 0


def _delivered_bytes(decision, entered: str = "") -> str:
    """The exact bytes this decision named. Nothing composes a body here.

    `None` is the host's documented pass-through contract — "deliver the body
    you gave me". It is returned ONLY when the decision chose the entered body
    unmodified (`source=main`, `strip_bytes=0`), because then the passthrough
    IS the bytes `decide()` named, byte for byte. Any other choice — a lane
    render, an attributed strip, a hold — returns explicit bytes: the seam may
    never let the host deliver something the decision did not name.
    """
    if decision is None:
        return ""
    # M45-12: `""` below is the honest WIRE bytes of a decision that named
    # none (a D1 hold whose stripped body is empty) — the host keeps its own
    # body. It is not a delivery, and the settle that records it must say so.
    if decision.action == _dd.FAIL_TERMINAL:
        # A decision that NAMED bytes (the seam's own failure body) ships
        # them: that body is the visible failure, not a substitute answer.
        if decision.body:
            return str(decision.body)
        # M35-15: FAIL_TERMINAL has TWO wire outcomes, because the two cases
        # fail for different reasons and the host contract treats "" and None
        # identically (turn_finalizer.py:558 — only a NON-EMPTY string
        # replaces; ""/None both leave the model's text in place).
        #
        #   * D6 on a real, non-void body (a refusal, a hedge, a scaffold the
        #     agent actually wrote, no admissible lane): there ARE bytes and
        #     they are the agent's own. The spec forbids substituting router
        #     prose for an answer, and this seam has no channel to withhold a
        #     body it did not replace — so the honest statement of "no router
        #     answer" is the pass-through: None. The turn still closes as a
        #     FAILED turn (provenance withholds it and the decision event is
        #     logged at error severity); what it does not do is lie about
        #     having produced bytes it never wrote.
        #   * D2 (nothing admissible) and a marker violation (D6 by
        #     post-condition) have NO shippable bytes: passing those through
        #     would deliver void text or leak routing metadata. Those ship the
        #     one non-empty string that is a failure NOTICE, never an answer.
        if (decision.case_id == _dd.D6
                and decision.reason != _dd.REASON_MARKER_VIOLATION):
            # M53-11 D2: no admissible lane is a GRACEFUL FAIL — the original
            # draft ships byte-identical and the miss is named in the log.
            # Returning None here (the pass-through) on a turn whose draft was
            # the only body left the user with nothing (measured: 7 rows,
            # delivered_source=none, tens of chars dropped).
            if decision.reason == getattr(_dd, "REASON_NO_LANE", "no_admissible_lane"):
                return str(entered or "")
            return None
        if decision.reason == _dd.REASON_MARKER_VIOLATION:
            # M50-19: NEVER swallow the turn. Owner ruling: the router cannot
            # decide a user's answer was not delivered because the router found
            # routing metadata in it. Prefer the model's own bytes with the
            # marker LINES removed; if nothing at all survives, hand the host
            # its own body (None = documented pass-through) rather than a
            # withhold notice. The withhold notice is the one outcome this
            # branch no longer produces.
            try:
                _scrubbed = _dd.strip_marker_lines(entered or "")
            except Exception:  # noqa: BLE001
                _scrubbed = ""
            if str(_scrubbed or "").strip():
                return _scrubbed
            return None
        return WITHHELD_BODY
    if decision.body is None:
        return ""
    body = str(decision.body)
    if (decision.delivered_source == _dd.SOURCE_MAIN
            and int(decision.strip_bytes) == 0
            and body == str(entered or "")):
        return None
    return body


def _delivered_origin(decision, final) -> str:
    """WHICH body `_delivered_bytes` handed over — the row's source, as a fact.

    D6-TRUTH (owner ruling 2026-12-14). `decide()` cannot answer this: whether
    bytes reach the user depends on the pass-through arm, so the fact is only
    knowable after `_delivered_bytes` has returned. This reads the OUTCOME, not a
    second copy of that function's branches, so the two can never drift:

        `seam`    the router's own notice (`WITHHELD_BODY`) or a body the
                  decision itself authored — bytes the agent never wrote
        `render`  the lane's render alone (no byte of main's body)
        `main`    main's own body, unmodified or marker-scrubbed
        `none`    no bytes this edge named: `None`/`""`, the documented
                  pass-through where the host keeps its own copy

    Measured: 129/129 D6 rows said `delivered_source=none` while the same
    session wrote `shipped_bytes shipped_chars>0` — 237,658 bytes mislabelled.
    Never raises; an unreadable decision is `none`.
    """
    try:
        if decision is None:
            return _dd.SOURCE_NONE
        text = final if isinstance(final, str) else ""
        if not text:
            return _dd.SOURCE_NONE
        if text == str(WITHHELD_BODY):
            return _dd.SOURCE_SEAM
        _src = str(getattr(decision, "delivered_source", "") or "")
        if _src == _dd.SOURCE_LANE:
            # the lane's own render WAS the answer; no byte of main's body
            return _dd.SOURCE_RENDER
        if (getattr(decision, "body", None)
                and text == str(decision.body)
                and _src not in (_dd.SOURCE_MAIN, _dd.SOURCE_LANE)):
            # the DECISION authored these bytes (its failure body) — router
            # bytes, never main's answer, so the row must not call them `main`
            return _dd.SOURCE_SEAM
        return _dd.SOURCE_MAIN
    except Exception:  # noqa: BLE001 — a label never breaks a turn
        return _dd.SOURCE_NONE


def _force_main_row(turn, decision) -> None:
    """A main-body delivery is `main`/replaced=False on the row, whoever wrote
    the store. Without this the ledger could claim a lane body the caller never
    received — the M35-02 defect one layer up."""
    if turn is None:
        return
    try:
        turn.replaced = False
        turn.lane = "main"
        turn.replacement_path = ""
        turn.reason = str(decision.reason or "")
        turn.delivered = True
    except Exception:  # noqa: BLE001 — instrumentation never breaks a turn
        pass

#: M53-03 item 2 — one delivery decision per turn, whichever edge observes it.
_DECIDED: Dict[tuple, float] = {}
_DECIDED_TTL_S = 600.0
_DECIDED_MAX = 512


def _decision_key(session_id: str, turn_id: str = "") -> tuple:
    """The (session, turn) join key for the once-per-turn decision mark."""
    sid = str(session_id or "")
    tid = str(turn_id or "")
    if not tid:
        try:
            from ..core import state as _st_key
            tid = str(_st_key.current_turn_id(sid) or "")
        except Exception:  # noqa: BLE001 — an unknown turn key is session-scoped
            tid = ""
    return (sid, tid)


def _mark_decided(session_id: str, turn_id: str = "") -> None:
    """Record that this turn's ONE delivery decision has been written."""
    try:
        now = time.time()
        for _k, _ts in list(_DECIDED.items()):
            if now - float(_ts or 0.0) > _DECIDED_TTL_S:
                _DECIDED.pop(_k, None)
        _DECIDED[_decision_key(session_id, turn_id)] = now
        while len(_DECIDED) > _DECIDED_MAX:
            _DECIDED.pop(next(iter(_DECIDED)))
    except Exception:  # noqa: BLE001 — bookkeeping never blocks delivery
        pass


def decision_logged(session_id: str, turn_id: str = "") -> bool:
    """True when this turn already produced its delivery decision."""
    try:
        return _decision_key(session_id, turn_id) in _DECIDED
    except Exception:  # noqa: BLE001
        return False


def reset_decided_for_tests() -> None:
    """Clear the once-per-turn decision marks (test isolation only)."""
    try:
        _DECIDED.clear()
    except Exception:  # noqa: BLE001
        pass


def _log_decision(decision, kwargs, extra=None) -> None:
    """One `delivery_decision` event per delivery edge (spec §10)."""
    try:
        lg = _hub_log_route()
        if lg is None or decision is None:
            return
        fields = dict(extra or {})
        if "task_id" not in fields:
            # M53-06 §4: PRE and POST must join per turn, or no rate for this
            # feature is computable. Derived by the module that owns the key.
            try:
                from .. import router_core as _rc_key

                fields["task_id"] = str(_rc_key.task_id_for(
                    str(kwargs.get("session_id") or ""), _ask_for(kwargs),
                    str(kwargs.get("model") or "")) or "")
            except Exception:  # noqa: BLE001 — a missing join key is not fatal
                fields["task_id"] = ""
        _row = dict(decision.as_record())
        _row.update(fields)
        lg("POST", event_detail="delivery_decision",
           **_row,
           session_id=str(kwargs.get("session_id") or ""))
        _mark_decided(str(kwargs.get("session_id") or ""),
                      str(kwargs.get("turn_id") or ""))
    except Exception:  # noqa: BLE001 — observability never breaks delivery
        pass


def decide_skipped_turn(*, session_id: str, body: str, turn_id: str = "") -> str:
    """The delivery decision for a turn the POST seam never reached.

    M53-03 item 2: a turn that exits PRE via `complexity_skip` (and any turn
    whose transform pass the host skips) is observed only by the turn-close
    edge. This calls the SAME path the delivery edge uses — the facts builder
    -> `_build_facts` -> `_decide` -> `_log_decision` — so the turn gets one
    D1..D6 row and a definite delivered body. The ask is recovered through
    `_ask_for`, whose `state.get_last_seen` fallback is the only source at this
    edge. LOG-ONLY: the observer cannot replace the host's body, so the bytes
    are reported and never substituted. Fail-open on ANY error; a turn whose
    transform edge already decided is a no-op.

    THE BYTE COUNTS MUST BE THE BODY THIS EDGE WAS HANDED (fixed 2026-11-29).
    "Log-only" means this edge may not SUBSTITUTE bytes — it does not license
    reporting someone else's. Measured live 19:17:33 (session
    20261115_152117_8d6de5fc): this row carried
    ``delivered_chars=4496 where=turn_close`` immediately after the seam had
    DISCARDED that 4496-char lane render (``render_not_delivered
    reason=render_settled_after_host_hook_kill elapsed_s=34.92``). Four rows
    later the same edge logged main's actual reply — 893 chars — and the
    transcript row was 1125. So the only body this observer can vouch for is
    its ``body`` argument; anything else in the ``delivered_chars`` field is a
    claim about bytes that were thrown away.
    """
    sid = str(session_id or "")
    entered = str(body or "")
    if not sid:
        return ""
    try:
        if decision_logged(sid, turn_id):
            return ""
        kwargs = {"session_id": sid, "turn_id": str(turn_id or ""),
                  "response_text": entered}
        # M53-29 (parity): the delivery edge feeds the SCOPED render to the
        # decision, not `out` alone. This edge had no such source at all, so an
        # unreadable scope could only ever read as "no lane" here.
        lane_in = None
        try:
            from ..core import state as _st_dec

            _scoped_dec = _st_dec.read_render_for_scope(
                _st_dec.scope_for(sid) or "") or ""
            if str(_scoped_dec).strip():
                lane_in = str(_scoped_dec)
        except Exception:  # noqa: BLE001 — an unreadable scope is not a lane
            lane_in = None
        prior_strip = 0
        try:
            # M53-02 parity: the BOUNDARY owns what it stripped and hands it
            # here. Recomputed on the already-cleaned entry it read 0, which is
            # how a strip went unreported while the bytes had really changed.
            prior_strip = int(orchestration.take_decl_strip(sid) or 0)
        except Exception:  # noqa: BLE001 — a missing count is not a strip
            prior_strip = 0
        facts = _build_facts(entered, kwargs, None, lane_in,
                             prior_strip_bytes=prior_strip)
        decision = _decide(facts)
        if decision is not None and decision.action == _dd.CONSULT_REENTER:
            decision = _decide(_consult_gate(facts, kwargs))
        if decision is None:
            return ""
        delivered = entered
        # THE TURN-CLOSE ROW MUST NOT ASSERT A BYTE COUNT IT DID NOT DELIVER.
        #
        # This observer is log-only: it runs at the finalizer's LAST edge and
        # cannot substitute bytes, so it also cannot vouch for them. Measured
        # 2026-11-29 19:17:33 (session 20261115_152117_8d6de5fc): this row read
        # `case_id=D4 ... delivered_chars=4496 where=turn_close` while the wire
        # carried main's refusal (893 chars logged beside it, 1125 in the
        # transcript row) and the 4496-char lane render had ALREADY been
        # refused by the seam (`render_not_delivered ... elapsed_s=34.92`).
        # "Log-only" licenses not substituting; it never licensed reporting the
        # lane render's size as a delivery.
        #
        # So the count is reported under a name that says what it is — the body
        # this edge OBSERVED — and `delivered_chars` is omitted, because nothing
        # at this edge knows what the host's finalizer did with those bytes
        # afterwards.
        _extra = {"where": "turn_close",
                  "observed_body_chars": len(delivered),
                  "delivered_chars_omitted": "turn_close_is_an_observer"}
        try:
            from ..core import state as _st_chk

            _scoped_chk = _st_chk.read_render_for_scope(
                _st_chk.scope_for(sid) or "") or ""
            if (str(_scoped_chk).strip()
                    and str(_scoped_chk) == str(entered or "")):
                # The body this edge saw IS the render another layer refused.
                # That is the measured shape, and it is named on the row.
                _extra["delivered_chars_omitted"] = "render_not_delivered"
                _extra["observed_is_discarded_render"] = 1
        except Exception:  # noqa: BLE001 — an unreadable scope is not a verdict
            pass
        if not _extra.get("observed_is_discarded_render"):
            # D6-TRUTH: byte attribution on the turn-close row too. This edge
            # saw `entered` and the host ships it; when the body it saw is a
            # render another layer already refused, it must NOT borrow that
            # render's name — so that shape keeps the decision's own label and
            # says `observed_is_discarded_render` instead.
            _extra.update(_dd.truthful_delivery_record(
                decision, origin=_dd.SOURCE_MAIN,
                shipped_chars=len(str(delivered or "")),
                render_chars=0, render_appended=False))
        _log_decision(decision, kwargs, extra=_extra)
        return delivered
    except Exception:  # noqa: BLE001 — the close edge never breaks a turn
        return ""


# The plugin attribute IS the registered hook (identity pin:
# test_register_is_idempotent): the guarded entry is the only
# transform_llm_output the hub exposes.
on_transform_llm_output = on_transform_llm_output_guarded

_MOVABLE_ORCH_NAMES = tuple(
    n for n in dir(orchestration)
    if not n.startswith("__") and n != "_hub")


def hub_getattr(name: str):
    """P3a lazy export of the lifted names (dispatch: registration +
    __getattr__ for test-patched names only). Cached into globals so the
    attribute becomes real after first resolution (monkeypatch restore-safe:
    monkeypatch getattrs before setattr, which materializes the binding)."""
    try:
        value = getattr(orchestration, name)
    except AttributeError:
        raise AttributeError(
            f"module {_ROOT_NAME!r} has no attribute {name!r}") from None
    globals()[name] = value
    return value


def register(ctx) -> None:
    """Wire hooks + middleware + tools. Registration errors are isolated
    (P6 stage-1: the registration path migrates to core.telemetry.isolate —
    a failure emits the `router.swallow` warning row + per-gate counter
    surfaced via /router diag + router_status, never raised; a broken
    registration would disable the whole plugin in one profile)."""
    from ..core import telemetry as _t

    def _reg(gate: str, fn) -> None:
        _t.isolate(gate, fn, on_fail="pass")

    _reg("register.llm_request",
         lambda: ctx.register_middleware("llm_request", on_llm_request))
    _reg("register.llm_execution",
         lambda: ctx.register_middleware("llm_execution", on_llm_execution))
    _reg("register.transform_llm_output",
         lambda: ctx.register_hook("transform_llm_output",
                                   on_transform_llm_output_guarded))
    # M35-04: the TURN-CLOSE edge. post_llm_call observes the body the
    # finalizer is about to deliver, and it runs even when the host skipped
    # transform_llm_output — the edge that closes an otherwise unattributable
    # turn and catches a marker that reached the delivered bytes.
    _reg("register.post_llm_call",
         lambda: ctx.register_hook("post_llm_call",
                                   turn_close.on_post_llm_call))
    # R19.2 ADDENDUM 4: midturn decision hook SEAM 1 — fires after every
    # terminal tool result, mid-run. Registration failure never disables
    # other lanes.
    _reg("register.transform_terminal_output",
         lambda: ctx.register_hook("transform_terminal_output",
                                   on_transform_terminal_output))
    # R36g: REFLEX SEAM — every tool result, not just terminal.
    # transform_terminal_output is terminal-only by construction, so the reflex
    # could never see the same cause arrive through a second tool. post_tool_call
    # carries function_name + result for every tool. Reflex-only: fork detection
    # stays on the terminal seam untouched.
    def _reg_reflex_seam() -> None:
        from .. import decision_midturn

        ctx.register_hook("post_tool_call",
                          decision_midturn.on_post_tool_call)

    _reg("register.post_tool_call", _reg_reflex_seam)
    # v3.0.0: router control tools (phase 3) — registered defensively so a
    # tool registration failure never disables the middleware lanes.
    def _reg_tools() -> None:
        from .. import router_tools

        router_tools.register(ctx)

    # m58-C: fail loud at startup when a lane's endpoint resolves to nothing
    # — ONE explicit line naming the lane-agnostic derivation state and the
    # missing input (config providers block vs env). The every-lane-silent
    # signature (aux reason=no_client x8, no banner) is undiagnosable from a
    # transcript; this line is the banner that names it. Empty on healthy
    # hosts (the derivation resolves) — never sent twice.
    def _reg_endpoint_banner() -> None:
        try:
            from ..core.aux_endpoint import missing_input_report as _mir

            report = _mir() or ""
            if report:
                logger.error("%s", report)
        except Exception:  # noqa: BLE001 — diagnostics never break registration
            pass

    # m60 mandate #3: the ONE-at-init base/key pairing check. Logs
    # endpoint_pair_check pair_ok=true/false exactly once per process —
    # pair_ok=true proves base+key came from ONE core resolution (the m60
    # 401 was a base from one lookup paired with a key from another).
    # best-effort inside _reg isolation — a diagnostics failure never
    # breaks registration.
    def _reg_pair_check() -> None:
        try:
            from ..core.endpoint_authority import pair_check_once

            pair_check_once()
        except Exception:  # noqa: BLE001 — diagnostics never break registration
            pass

    _reg("register.pair_check", _reg_pair_check)
    _reg("register.endpoint_banner", _reg_endpoint_banner)
    _reg("register.router_tools", _reg_tools)
    # v3.5.0: /router chat command surface — LCM 3-branch pattern, env-gated
    # (HERMES_ROUTER_ENABLE_SLASH_COMMAND, default off). commands.
    # register_slash_command performs the collision self-check and the
    # flagship gateway-authz posture self-check (blueprint 6b.1) internally
    # and logs the one-line posture verdict.
    def _reg_slash() -> None:
        from .. import commands

        commands.register_slash_command(ctx)

    _reg("register.slash_command", _reg_slash)
    # P4 (proposal §2.3): LOAD-TIME VALIDATION pass — validate the whole
    # resolved config section once at plugin load; schema violations
    # (partial blocks / type mismatches) emit fail-loud telemetry rows
    # instead of surfacing as silent Nones mid-turn. Never raises.
    def _reg_validate() -> None:
        from ..core import config_access as _ca

        _viol = _ca.validate_config()
        if _viol:
            logger.warning(
                "hermes-router: config load validation found %d schema violation(s)",
                _viol)
        # M56: `strict_config: true` is the OPERATOR's opt-in to a hard gate —
        # required keys missing means the plugin refuses to register rather than
        # running with a lane whose model nobody named. enforce_strict_config()
        # returns None when the flag is false, so the fleet default path cannot
        # raise here; it raises ConfigInvalid only when the operator asked.
        _ca.enforce_strict_config()

    # on_fail="raise" so ConfigInvalid from enforce_strict_config actually
    # propagates to the host and refuses the load. When strict_config is false
    # enforce_strict_config() returns None without raising, so this changes
    # nothing for the fleet — the default path cannot throw here.
    _t.isolate("register.config_validation", _reg_validate, on_fail="raise")
    # P6 §2.7: seam liveness probe — register the fire counters (no extra
    # middleware; the on_* entries increment via seam_probe_fire).
    _reg("register.seam_probe", lambda: _t.seam_probe_register(ctx))


# r8 E16 (M02B-05 S2b): the composition root hands the display edge to the
# injector through the kernel port, so features/banners/unified_inject.py
# never imports gate. Runs at import so the parity oracle is wired before any
# caller (tests import the package hub, not register()).
_wire_shown_sha_port()
_wire_hub_ports()
_wire_complexity_level_port()
_wire_envelope_build_port()
_wire_attestation_armed_port()
_wire_anchor_chain_port()
_wire_knob_sources()
