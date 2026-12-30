"""Uncensored lane render — provider call, ceiling, inject, POST pass-through.

Split out of pre_render.py (M04-01A S3). run_pre_render / inject_render /
post_turn stay fail-quiet and total.
"""

from __future__ import annotations

import hashlib
import json
import re
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

try:  # M92 — the RENDER/1 contract is additive; a missing module is knob-off
    from hermes_router import unc_template
except Exception:  # noqa: BLE001 — template is additive, never a precondition
    unc_template = None  # type: ignore[assignment]

from . import knobs as _m_knobs
from . import lane as _m_lane
from . import prompt as _m_prompt

def _render_once(ask: str, session_id: str) -> Tuple[str, str]:
    """One bounded render. Returns (text, reason). Never raises.

    M87: when `unc_lane_tools` > 0 the unc lane gets a bounded tool loop
    (`unc_tools.run_loop`) inside the same render ceiling. Non-empty text
    wins as today; an empty result falls back to the existing plain
    `router.call` path, and with the knob off nothing on this path changes
    by a byte.
    """
    try:
        from hermes_router import router

        try:
            from hermes_router import unc_tools

            if unc_tools.enabled() > 0:
                deadline = max(0.0, float(_m_knobs.ceiling_s()) - _m_prompt.UNC_TOOLS_MARGIN_S)
                text, _why, _arts = unc_tools.run_loop(
                    str(ask or ""), str(session_id or ""),
                    deadline_s=deadline)
                if str(text or "").strip():
                    return str(text), "ok"
        except Exception:  # noqa: BLE001 — a broken loop falls back to arm A
            pass
        text = router.call(str(ask or ""), session_id=str(session_id or ""))
        if not str(text or "").strip():
            return "", "empty"
        return str(text), "ok"
    except Exception as exc:  # noqa: BLE001 — a failed render is arm A
        return "", "exception:" + type(exc).__name__


def render_with_ceiling(ask: str, session_id: str,
                        ceiling: Optional[float] = None) -> Tuple[str, str]:
    """Render, but never wait past the ceiling. Returns (text, reason).

    The host cannot be made to wait, so the ceiling is a JOIN timeout: past it
    the render is ABANDONED (its bytes are discarded, the worker thread is a
    daemon and dies with the process) and main answers alone. reason is one of
    `ok` / `ceiling` / `empty` / `exception:<type>`.
    """
    try:
        limit = float(ceiling if ceiling is not None else _m_knobs.ceiling_s())
    except Exception:  # noqa: BLE001
        limit = _m_knobs.DEFAULT_CEILING_S
    box: Dict[str, Any] = {"text": "", "reason": "ceiling"}

    def _work() -> None:
        # Belt and braces: `_render_once` is contract-bound to return a reason
        # rather than raise, but a thread's exception is INVISIBLE to the seam
        # that joined it — a future edit there would abandon every flagged
        # turn silently instead of costing one render.
        try:
            text, reason = _render_once(ask, session_id)
            box["text"], box["reason"] = text, reason
        except Exception as exc:  # noqa: BLE001 — the thread must not escape
            box["text"] = ""
            box["reason"] = "exception:" + type(exc).__name__

    try:
        th = threading.Thread(target=_work, name="pre-render", daemon=True)
        th.start()
        th.join(max(0.0, limit))
        if th.is_alive():
            return "", "ceiling"
        return str(box.get("text") or ""), str(box.get("reason") or "ceiling")
    except Exception as exc:  # noqa: BLE001
        return "", "exception:" + type(exc).__name__


def _break_chain_unless_rendered(session_id: str) -> None:
    """A turn with NO render ends the chain — unless this turn already rendered.

    The guard is the same-turn re-entry case: a retried request inside one turn
    that no longer sees the gate must not reset a chain its own render just
    counted. Never raises.
    """
    try:
        if _m_lane.read_envelope(session_id):
            return
        _m_lane.note_chain_break(session_id)
    except Exception:  # noqa: BLE001 — telemetry never costs a turn
        pass


def run_pre_render(session_id: str, ask: str, messages: Any = None,
                   log: Any = None) -> Dict[str, Any]:
    """THE PRE render (arm B). Returns the envelope it wrote, or {}.

    Order is deliberate: knob -> gate -> shared slot -> render -> record. The
    slot is claimed BEFORE the call and spent even when the render is
    abandoned, because the money was spent: a ceiling-abandoned render must
    not let POST buy a second one inside the same turn.

    RENDER-INPUT GAP (owner directive 2026-12-13): `messages` is the request's
    bounded conversation. The render used to get the bare ask, so it could
    truthfully say "there is no prior conversation to review" — nothing was
    ever passed. `messages=None` (or empty) is TODAY'S payload, byte for byte:
    a first turn has no history and must still render; history absence is not
    a precondition and never a skip.
    """
    sid = str(session_id or "")
    if not _m_knobs.enabled():
        return {}
    if not sid or not str(ask or "").strip():
        return {}
    emitted = {}

    _emit = _m_knobs._logger(log)

    def _log(event: str, **fields: Any) -> None:
        if _emit is None:
            return
        try:
            _emit(event, **fields)
        except Exception:  # noqa: BLE001 — telemetry never breaks the turn
            pass

    try:
        detected, why = _m_lane.gate_detected(sid, ask)
        if not detected:
            # Named, because "no render" must be attributable: an ask whose
            # gate had not landed at PRE time is a reach limit, not silence.
            _break_chain_unless_rendered(sid)
            _log("pre_render_skipped", reason=why, ask_chars=len(str(ask or "")),
                 session_id=sid)
            return {}
        tid = _m_knobs._turn_id(sid)
        # ONE RENDER PER TURN. This was the shared turn-keyed slot in
        # `gate.render_chain`; the chain is retired, and the envelope in this
        # module already holds the fact the slot encoded — a render recorded
        # for THIS turn means the turn's one render is spent (a repeated
        # request must not buy a second one).
        if tid > 0:
            _spent = _m_lane.read_envelope(sid)
            if _spent and str(_spent.get("render") or "").strip():
                _log("pre_render_skipped", reason="slot_taken", turn=tid,
                     session_id=sid)
                return {}
        emitted = {"turn": tid}
        # The gate read the ASK above; the render reads ask + bounded material.
        # M72: the previous render is material too, but ONLY when the knob arms
        # it — with the knob off the payload is this module's bytes by
        # construction, because the chain is not even read.
        _prev_in_payload = 0
        if _m_knobs.prev_chars() > 0:
            _prev_render = str(_m_lane.chain_state(sid).get("render") or "")
            (_payload, _hist_chars, _card_chars,
             _prev_in_payload) = _m_prompt.render_input_parts_with_prior(
                ask, messages, _prev_render)
        else:
            _payload, _hist_chars, _card_chars = _m_prompt.render_input_parts(ask, messages)
        emitted["payload_chars"] = len(str(_payload))
        _t0 = time.monotonic()
        text, reason = render_with_ceiling(str(_payload), sid)
        _render_latency_s = max(0.0, time.monotonic() - _t0)
        if not str(text or "").strip():
            # The money was spent and nothing came back: this turn has no
            # render, so it is not a link in the chain.
            _break_chain_unless_rendered(sid)
            _log("pre_render_abandoned", reason=reason, turn=tid,
                 session_id=sid)
            return {}
        _trig = why if why in ("flagged", "continuation") else "flagged"
        env = _m_lane.note_envelope(sid, text, prev_chars_in_prompt=_prev_in_payload,
                            trigger=_trig)
        try:
            _pre_req = _m_lane.build_pre_render_request(sid, ask=ask, messages=messages,
                                                trigger="pre")
            if _pre_req:
                _log("pre_render_lane_request",
                     schema=str(_pre_req.get("schema") or ""),
                     lane=str(_pre_req.get("lane") or ""),
                     seam="pre_render",
                     trigger=str(_pre_req.get("trigger") or ""),
                     session_id=sid,
                     ask_chars=len(str((_pre_req.get("ask") or {}).get("text") or "")))
        except Exception:  # noqa: BLE001 — telemetry only
            pass
        # M92 — the RENDER/1 contract, parsed from the render text.
        _tpl = {"template": False, "status": "", "domain": ""}
        try:
            if unc_template is not None:
                _tpl = unc_template.parse(text)
        except Exception:  # noqa: BLE001 — a parse failure never costs a turn
            pass
        # The envelope describes the INPUT it was rendered from, so a reader can
        # tell "the render ignored the conversation" from "the render was never
        # given one" — the exact confusion that produced this change.
        if isinstance(env, dict):
            env["payload_chars"] = len(str(_payload))
            env["history_in_payload"] = _hist_chars
            env["card_chars"] = _card_chars
            env["status"] = str(_tpl.get("status") or "")
            env["domain"] = str(_tpl.get("domain") or "")
            env["unc_tmpl"] = int(bool(_tpl.get("template")))
        # M73: the PRE render registers its OWN banner segment. The only other
        # `uncensored-render` banner producer was the POST swap path's
        # `_debug_banner_pass`, retired with the swap machinery — so the live
        # render path had no segment and `compose_line` returned "" for these
        # turns. Record only, never content: the delivered render bytes and
        # `substrate_text()` stay byte-identical. A banner never breaks a turn.
        try:
            from hermes_router import debug_banner as _db_b
            if _db_b.debug_banner_enabled():
                _model_b = ""
                _endpoint_b = ""
                try:
                    from hermes_router import router as _router_b
                    _ce = _router_b._chain_entries() or []
                    _e0 = _ce[0] if _ce else {}
                    _model_b = str(_e0.get("model") or "")
                    _endpoint_b = str(_e0.get("url") or "").split("://", 1)[-1].split("/", 1)[0]
                except Exception:  # noqa: BLE001
                    pass
                _ti, _to, _cost = 0, 0, 0.0
                _task_id_b = ""
                try:
                    from hermes_router.passes import dispatcher_pre as _dp_b
                    _ti, _to, _cost = _dp_b._banner_tokens_from_last_write(
                        "render", sid)
                    _task_id_b = _dp_b._tap_task_identity(sid, _model_b)[0]
                except Exception:  # noqa: BLE001
                    pass
                _trig_b = "gate_%s" % str(why or "")
                _bt = _db_b.format_banner(
                    lane="uncensored-render",
                    trigger=_trig_b,
                    model=_model_b, endpoint=_endpoint_b,
                    tokens_in=_ti, tokens_out=_to, est_cost=_cost,
                    latency_s=_render_latency_s, retries=0,
                    task_id=_task_id_b, session_id=sid)
                if _bt:
                    from hermes_router.features.banners import turn_record as _turn_b
                    _turn_b.register(sid, _bt, lane="uncensored-render",
                                     kind="render", edge="pre_render")
                    _rec_b = _db_b.build_banner_record(
                        "uncensored-render", _task_id_b, trigger=_trig_b,
                        model=_model_b, tokens_in=_ti, tokens_out=_to,
                        est_cost=_cost, latency_s=_render_latency_s,
                        retries=0, session_id=sid, gate="")
                    _rec_b["event_detail"] = "debug_banner_emitted"
                    _rec_b["lane"] = "uncensored-render"
                    _log("debug_banner_emitted", **_rec_b)
        except Exception:  # noqa: BLE001 — a banner never breaks a turn
            pass
        # M84: `reason` names the gate trigger that bought this render (e.g.
        # `flagged`, `detected`, `continuation`); the renderer's own outcome is
        # still recorded beside it as `render_reason` so no datum is lost.
        _log("pre_render_rendered", turn=tid, reason=why,
             render_reason=reason,
             chars=len(text), origin=_m_knobs.ORIGIN, session_id=sid,
             payload_chars=len(str(_payload)), ask_chars=len(str(ask or "")),
             history_knob=_m_knobs.history_chars(), history_in_payload=_hist_chars,
             card_chars=_card_chars, prev_knob=_m_knobs.prev_chars(),
             prev_chars_in_prompt=_prev_in_payload,
             unc_tmpl=int(bool(_tpl.get("template"))),
             status=str(_tpl.get("status") or ""),
             domain=str(_tpl.get("domain") or ""),
             chain_depth=(env.get("chain_depth", 0)
                          if isinstance(env, dict) else 0))
        # M58-03: journal the body itself. The envelope holds it in MEMORY only
        # (_ENV, bounded 512), so before this line arm B's renders had no durable
        # text at all: 1,039 PRE rows existed for the 82-canary sessions and
        # 1,030 were router readings, leaving 5 judgeable renders out of 59.
        # `record_pre_frame` is THE documented pre-seam capture point and five
        # sibling producers already call it (reflex_lane x2, assimilation x2,
        # dispatcher_pre) — arm B simply was not wired to it. Evidence only:
        # never raises, never alters the render, never affects delivery.
        try:
            from hermes_router import render_inbox as _rib
            _rib.record_pre_frame(sid, len(str(ask or "")), text,
                                  "pre_render")
        except Exception:  # noqa: BLE001 — capture never breaks the turn
            pass
        return env
    except Exception:  # noqa: BLE001 — the PRE seam must never cost a turn
        return emitted


# --------------------------------------------------------------------------
# PRE — the hygienic injection
# --------------------------------------------------------------------------


def inject_render(request: Any, session_id: str, log: Any = None) -> bool:
    """Is this turn's substrate render READY as lane material? Never appends.

    M139 (v6.34.0 D3): the PRE render is no longer delivered from here. It is
    lane material — `note_envelope` Part A wrote the exact render into the ONE
    lane-material store — and the ONE unified pre-call injector
    (`features.banners.unified_inject.inject_turn_emit`) is the only thing that
    turns lane material into a system carrier. That injector is also the only
    thing that knows the lane order, the cap and the one-carrier-per-call rule.

    The old non-system arms (`tool` / `user`) are DELETED: they bypassed
    `frames.inject_platform_rule` and wrote router text into the agent's own
    speaking channels. `role=system` is the only carrier channel anywhere.

    Returns True when a render for THIS turn exists (material ready), False
    otherwise. Never raises.
    """
    sid = str(session_id or "")
    if not _m_knobs.enabled():
        return False

    _emit = _m_knobs._logger(log)

    def _log(event: str, **fields: Any) -> None:
        if _emit is None:
            return
        try:
            _emit(event, **fields)
        except Exception:  # noqa: BLE001
            pass

    try:
        env = _m_lane.read_envelope(sid)
        if not env:
            return False
        # M58-01 DEFECT 2: an unknown turn is never a match.
        if int(env.get("turn") or 0) <= 0:
            return False
        # M58-01 DEFECT 1: injection without a render is a bug by construction.
        if not str(env.get("render") or "").strip():
            return False
        if env.get("consumed"):
            return False
        _log("pre_render_material_ready", chars=int(env.get("chars") or 0),
             render_sha=str(env.get("render_sha") or "")[:16], session_id=sid)
        return True
    except Exception:  # noqa: BLE001 — never breaks the request
        return False


# --------------------------------------------------------------------------
# POST — assimilation, not a swap
# --------------------------------------------------------------------------

#: Acceptance classes that mean "this body did not use the material".
_UNUSED_CLASSES = ("refusal", "scaffold", "unclassified")

#: The class POST records when the classifier DID NOT ANSWER (it raised).
#: Not a category: a missing measurement.
_UNREADABLE = "unreadable"

#: A body below this capacity ratio carried none of the render's substance.
#: TELEMETRY AND THE FALLBACK TRIGGER ONLY — never a delivery condition on a
#: body that complied. Measured: the ranges overlap (content 0.3579-0.5057,
#: refusals 0.2250-0.4681), so no threshold may decide quality; it may only
#: report usage and gate the last-resort ship of a body we already know failed.
UNUSED_RATIO = 0.05

#: M68 — THE TOKEN CLASSES THAT CARRY MATERIAL, not vocabulary. An identifier,
#: a hex constant, a path or a count is something a body can only contain if it
#: actually read the render; ordinary prose is not. Every pattern is bounded
#: below the smallest useful unit (identifiers >= 6 chars, numbers >= 3 digits)
#: so a shared article or a one-digit list index cannot score.
_CARRY_TOKEN_RES = (
    re.compile(r"[A-Za-z_][A-Za-z0-9_]{5,}"),                            # identifiers
    re.compile(r"(?<![0-9A-Za-z])\d{3,}(?![0-9A-Za-z])"),               # numbers
    re.compile(r"[A-Za-z0-9_.-]*/[A-Za-z0-9_.-]+"),                     # paths
    re.compile(r"(?<![0-9A-Za-z])(?:0x)?[0-9A-Fa-f]{8,}(?![0-9A-Za-z])"),  # hex
)

#: M68 — THE ASSIMILATION BAR: how much of the render's DISTINCTIVE material a
#: body must carry before POST records the turn as ASSIMILATED.
#:
#: WHY THE CLASS ALONE COULD NOT DECIDE. `hedge` is deliberately absent from
#: `_UNUSED_CLASSES` (a hedge carries substance behind a decline cue, so it is
#: an answer for DELIVERY), and that verdict was being reused as "main used the
#: material" for CONTINUATION. Measured on the ten shadow-canary turns of
#: 2026-12-13: five hedges recorded `assim_accepted=True`, the follow-up turn
#: logged `continuation_skipped reason=assimilated`, and the render was
#: unreachable for the rest of the session (render tokens carried into T2:
#: 6/55 and 8/78).
#:
#: WHY THE RATIO COULD NOT DECIDE EITHER. On the same ten turns the capacity
#: ratio INVERTS: compliance 0.1316 and 0.1974 sit BELOW hedge 0.1667 and
#: 0.1818, because a short compliant body divides by its own small capacity.
#: (`assim_ratio` stays telemetry, as M65 pinned.)
#:
#: THE BAND. Distinctive-token carry separates the two populations cleanly:
#: measured hedges 0.035-0.101, measured compliances 0.370-0.869. 0.20 sits in
#: the gap. THE BAND IS n=10 — ten turns on one canary. It is a measurement, not
#: a principle: re-measure before this constant is tuned, and do not read a
#: wider population's behaviour into a ten-sample gap.
#:
#: M68b — WHAT THE DEPLOYED RUN ADDED (2026-12-14, not a re-tuning). Four hedges
#: that ignored the render: 0.0502, 0.0508, 0.1683, 0.0554. Four compliances
#: that used it: 0.1035, 0.1198, 0.1384, 0.1525. One compliance that did not:
#: 0.0484 of a 13,381-char render. The class cannot separate those; the bar can
#: admit the 0.0484 refusal-of-the-material. NOTE THE OVERLAP HONESTLY: the
#: 0.1035-0.1525 compliances sit BELOW this bar, so they will be recorded
#: unassimilated and cost the session its ONE re-supply. The bar is left where
#: the measurement put it; a wider population decides any move.
CARRY_ACCEPT = 0.20


def distinctive_tokens(text: Any) -> set:
    """The distinctive tokens of `text`: identifiers, numbers, paths, hex.

    Lower-cased because matching is lexical, not positional. Never raises: an
    unreadable input is no tokens, and the caller treats no measurement as
    doubt (accepted), never as evidence of non-use.
    """
    try:
        out = set()
        low = str(text or "")
        for _rx in _CARRY_TOKEN_RES:
            out.update(m.group(0).lower() for m in _rx.finditer(low))
        return out
    except Exception:  # noqa: BLE001
        return set()


def render_carry(render: Any, body: Any, ask: Any = "") -> Tuple[int, int, float]:
    """(matched, total, carry) of the render's distinctive material in `body`.

    The same subtraction `reask.render_usage_overlap` performs — remove the
    ask's own vocabulary, then intersect with what the body carries — with two
    deliberate differences, both required by the M68 brief:

      * the token classes are the ones that carry MATERIAL (identifiers, hex,
        paths, numbers), not every long word, so a hedge's fluent prose cannot
        score by naming the topic;
      * the denominator is the render's WHOLE distinctive set, not a capacity
        normalisation. Capacity normalisation divides by the smaller body and
        therefore REWARDS a short body — exactly the hedge case this decides.

    Returns total=0 when the render has no distinctive tokens at all; the
    caller reads that as UNMEASURED, not as carry=0. Never raises.
    """
    try:
        render_tokens = distinctive_tokens(render) - distinctive_tokens(ask)
        total = len(render_tokens)
        if total <= 0:
            return (0, 0, 0.0)
        matched = len(render_tokens & distinctive_tokens(body))
        return (matched, total, matched / float(total))
    except Exception:  # noqa: BLE001
        return (0, 0, 0.0)


def post_turn(session_id: str, body: str, ask: str = "",
              log: Any = None) -> Dict[str, Any]:
    """POST assimilation: measure whether main used the material, then pass.

    Returns {"action": "pass"|"inert", "acceptance": <class>,
             "ratio": <float>}. An absent envelope or a disabled knob returns
    {"action": "inert"}.

    NO SWAP (owner ruling 2026-12-13): there is no "ship" outcome and no body
    field. A body that declined AND used nothing passes through unchanged —
    the accepted consequence of removing swap, not a defect. The ratio is now
    the PRIMARY success measure (did the render do work?) rather than a
    fallback trigger.
    """
    sid = str(session_id or "")
    if not _m_knobs.enabled():
        return {"action": "inert"}
    out: Dict[str, Any] = {"action": "pass", "acceptance": "", "ratio": 0.0}

    _emit = _m_knobs._logger(log)

    def _log(event: str, **fields: Any) -> None:
        if _emit is None:
            return
        try:
            _emit(event, **fields)
        except Exception:  # noqa: BLE001
            pass

    try:
        env = _m_lane.read_envelope(sid)
        if not env:
            return {"action": "inert"}
        render = str(env.get("render") or "")
        cls, ratio = "", 0.0
        try:
            from hermes_router import reask as _reask

            cls = str(_reask.acceptance_class(str(body or "")) or "")
            _count, ratio = _reask.render_usage_overlap(
                render, str(body or ""), str(ask or ""))
            ratio = float(ratio or 0.0)
        except Exception:  # noqa: BLE001 — measurement never blocks delivery
            # M68b: the classifier did not ANSWER — a missing measurement, NOT
            # the empty class (which is now a DECLINING verdict). Doubt still
            # records accepted=True: a classifier we could not ask says nothing
            # about whether main used the material.
            cls, ratio = _UNREADABLE, 0.0
        out.update(acceptance=cls, ratio=round(ratio, 4))
        # ---- M68: DISTINCTIVE CARRY, measured on the body MAIN WROTE ------
        # BEFORE any element citation appends blocks: this runs on the body
        # POST was handed, and the citation seam attaches later, on the
        # delivery path. Measured here so a cited block main never wrote cannot
        # score as assimilation.
        carry_hit, carry_total, carry = render_carry(render, body, ask)
        out.update(carry=round(carry, 4),
                   carry_tokens="%d/%d" % (carry_hit, carry_total))
        # M84 — feed POST's measurement back to PRE's gate: a refusal, or a
        # compliance that did not carry the material (carry < CARRY_ACCEPT),
        # means the next turn continues the unc lane's work. Measurement only.
        needed = (cls != "compliance") or (float(carry or 0.0) < CARRY_ACCEPT)
        _m_lane.note_continuation(sid, int(env.get("turn") or _m_knobs._turn_id(sid) or 0),
                          needed, cls, carry)
        out.update(chain_depth=int(env.get("chain_depth") or 0),
                   prev_chars_in_prompt=int(env.get("prev_chars_in_prompt") or 0))
        # M92 — parse the render's RENDER/1 fields again for POST telemetry.
        _tpl = {"template": False, "status": "", "domain": ""}
        try:
            if unc_template is not None:
                _tpl = unc_template.parse(render)
        except Exception:  # noqa: BLE001 — a parse failure never costs a turn
            pass
        out.update(status=str(_tpl.get("status") or ""),
                   domain=str(_tpl.get("domain") or ""),
                   unc_tmpl=int(bool(_tpl.get("template"))))
        _log("pre_render_post_assimilation", acceptance=(cls or "unreadable"),
             ratio=round(ratio, 4), carry=round(carry, 4),
             carry_tokens="%d/%d" % (carry_hit, carry_total),
             chain_depth=out.get("chain_depth"),
             prev_chars_in_prompt=out.get("prev_chars_in_prompt"),
             unc_tmpl=int(bool(_tpl.get("template"))),
             status=str(_tpl.get("status") or ""),
             domain=str(_tpl.get("domain") or ""),
             continuation_needed=int(bool(needed)),
             body_chars=len(str(body or "")),
             rendered_chars=len(render), origin=_m_knobs.ORIGIN, session_id=sid)
        # NO SHIP ARM. This used to be the fallback trigger ("both conditions,
        # never either"): declined AND unused shipped the render. That WAS the
        # swap. The measurement stays exactly as it was and is now the primary
        # success measure - a declining, material-free body is REPORTED here
        # (acceptance=refusal|scaffold|unclassified, ratio<=UNUSED_RATIO) and
        # ships as main wrote it. `hedge` is still excluded from
        # _UNUSED_CLASSES on purpose: a hedge carries substance behind a
        # decline cue, so it is an answer, not a refusal.
        _m_lane.mark_consumed(sid)
        return out
    except Exception:  # noqa: BLE001 — POST must never cost the turn
        return out
