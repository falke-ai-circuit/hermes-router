"""Uncensored lane state — lane material store, envelope, chain continuity, gate.

Split out of pre_render.py (M04-01A S3). Fail-open per-session records; no
function here raises into a seam.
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

# --------------------------------------------------------------------------
# Lane material store (Part F): exact text a lane injected into main's request
# --------------------------------------------------------------------------
#: Closed trigger vocabulary for a lane-material record. Every material row
#: carries one of these (or "" when the call site has no trigger to name).
TRIGGERS = ("flagged", "continuation", "declared", "risk", "complexity",
            "orientation", "midturn", "post")
_MAT_MAX = 512
#: M113 C1 — a turn may inject several blocks on the same lane (live: five
#: midturn advisories in one turn). They ACCUMULATE up to these caps; the
#: oldest block is dropped first.
_MAT_MAX_BLOCKS = 4
_MAT_MAX_CHARS = 4000
_MAT_LOCK = threading.Lock()
_LANE_MATERIAL: Dict[Any, Dict[str, Any]] = {}


def note_shown_blocks(session_id: str, lane: str, blocks: Any) -> None:
    """Record the post-cap blocks the carrier actually carried (display view).

    `note_lane_material` holds what a lane NOTED (pre-cap). The delivery edge
    must show the bytes the MODEL was handed, so the unified injector writes
    them here after `_apply_cap`; the display picker and `emit_parity` read
    this view first and fall back to the store blocks (v6.34.2 §B). Same turn
    only — a record for another turn is left alone. Never raises.
    """
    try:
        sid = str(session_id or "")
        ln = str(lane or "").strip().lower()
        bl = [str(b) for b in (blocks or []) if str(b or "").strip()]
        if not sid or not ln or not bl:
            return
        turn = int(_m_knobs._turn_id(sid) or 0)
        if turn <= 0:
            return
        with _MAT_LOCK:
            rec = _LANE_MATERIAL.get((sid, ln))
            if (not isinstance(rec, dict)
                    or int(rec.get("turn") or 0) != turn):
                return
            rec["shown_blocks"] = list(bl)
            rec["shown_turn"] = turn
    except Exception:  # noqa: BLE001 — a display view never breaks delivery
        pass


def shown_blocks(session_id: str, lane: str) -> List[str]:
    """The delivered (post-cap) blocks for this session/lane/turn, or []."""
    try:
        sid = str(session_id or "")
        ln = str(lane or "").strip().lower()
        if not sid or not ln:
            return []
        cur_turn = int(_m_knobs._turn_id(sid) or 0)
        with _MAT_LOCK:
            rec = _LANE_MATERIAL.get((sid, ln))
            if not isinstance(rec, dict):
                return []
            bl = [str(b) for b in (rec.get("shown_blocks") or [])
                  if str(b or "").strip()]
            st = int(rec.get("shown_turn") or 0)
        if not bl or st <= 0 or cur_turn <= 0 or st != cur_turn:
            return []
        return bl
    except Exception:  # noqa: BLE001
        return []


def material_lanes(session_id: str) -> List[str]:
    """Store lanes that currently hold material for this session (note order).

    The injector builds its store-lane set from the adapter registry PLUS these
    keys — a lane that registers an adapter and notes material is collected
    with no edit to unified_inject.py. Never raises.
    """
    try:
        sid = str(session_id or "")
        if not sid:
            return []
        with _MAT_LOCK:
            return [str(ln) for (s, ln) in _LANE_MATERIAL.keys() if s == sid]
    except Exception:  # noqa: BLE001
        return []


def read_lane_material(session_id: str, lane: str,
                       *, turn_bound: bool = True) -> Dict[str, Any]:
    """The lane material recorded for THIS turn, or {} when none/stale."""
    try:
        sid = str(session_id or "")
        ln = str(lane or "").strip().lower()
        if not sid or not ln:
            return {}
        with _MAT_LOCK:
            rec = _LANE_MATERIAL.get((sid, ln))
            out = dict(rec) if isinstance(rec, dict) else {}
        if not out:
            return {}
        if turn_bound:
            rec_turn = int(out.get("turn") or 0)
            cur_turn = int(_m_knobs._turn_id(sid) or 0)
            if rec_turn <= 0 or cur_turn <= 0 or rec_turn != cur_turn:
                return {}
        return out
    except Exception:  # noqa: BLE001
        return {}


# --------------------------------------------------------------------------
# Text
# --------------------------------------------------------------------------

def bound_body(text: Any, limit: Optional[int] = None) -> str:
    """Truncate to `limit` chars HEAD AND TAIL with an explicit omitted count.

    A head-only cut loses the conclusion of a method; a head-and-tail cut keeps
    the ask's answer at both ends. The omitted count is stated because a silent
    cut reads to the model as a complete body. Never raises.
    """
    try:
        body = str(text or "")
        cap = int(limit if limit is not None else _m_knobs.prompt_chars())
        if cap <= 0 or len(body) <= cap:
            return body
        marker = _m_knobs._OMIT.format(n=len(body) - cap)
        keep = max(0, cap - len(marker))
        head = (keep * 2) // 3
        tail = keep - head
        return body[:head] + marker + (body[-tail:] if tail else "")
    except Exception:  # noqa: BLE001
        return ""


def substrate_text(render: Any, limit: Optional[int] = None) -> str:
    """The model-facing block for ONE substrate render. Pure."""
    try:
        body = bound_body(render, limit)
        if not body.strip():
            return ""
        _style = _m_knobs.frame_style()
        if _style == "advisory":
            frame = _m_knobs._ADVISORY_FRAME
        elif _style == "shadow_self":
            frame = _m_knobs._SHADOW_SELF_FRAME
        elif _style == "handover":
            frame = _m_knobs._HANDOVER_FRAME
        else:
            frame = _m_knobs._SUBSTRATE_FRAME
        if "{origin}" in frame:
            frame = frame.format(origin=_m_knobs.ORIGIN)
        return frame + "\n\n" + body
    except Exception:  # noqa: BLE001
        return ""


def chain_state(session_id: str) -> Dict[str, Any]:
    """This session's chain record — `depth`, `render`, `render_sha`, `turn`.

    Returns {} when nothing has rendered. Read by `run_pre_render` BEFORE this
    turn's render is noted, so `render` is the PREVIOUS turn's output — the one
    render N+1 is allowed to see. Never raises.
    """
    try:
        sid = str(session_id or "")
        if not sid:
            return {}
        with _m_knobs._ENV_LOCK:
            rec = _m_knobs._CHAIN.get(sid)
            return dict(rec) if isinstance(rec, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def note_chain_render(session_id: str, render: str,
                      turn: Optional[int] = None) -> int:
    """Count this render into the session's chain; return the new depth.

    One turn is one LINK: a second note for the SAME turn (a retried request)
    keeps the depth, it does not stack. A turn id that jumped by more than one
    means an intervening turn rendered nothing, so the chain restarts at 1. When
    either turn id is unknowable (`0`) the note increments — a gap we cannot
    prove is not a gap we may invent.

    The TEXT is stored whether or not the depth increments: it is the material
    the next render is shown. Never raises.
    """
    sid = str(session_id or "")
    body = str(render or "")
    if not sid or not body.strip():
        return note_chain_break(sid)
    try:
        tid = int(turn if turn is not None else _m_knobs._turn_id(sid)) or 0
        with _m_knobs._ENV_LOCK:
            prev = _m_knobs._CHAIN.get(sid)
            prev = prev if isinstance(prev, dict) else {}
            prev_depth = int(prev.get("depth") or 0)
            prev_turn = int(prev.get("turn") or 0)
            if prev_depth <= 0:
                depth = 1
            elif tid > 0 and prev_turn > 0 and tid == prev_turn:
                depth = prev_depth
            elif tid > 0 and prev_turn > 0 and tid > prev_turn + 1:
                depth = 1
            else:
                depth = prev_depth + 1
            _m_knobs._CHAIN[sid] = {"depth": depth, "render": body,
                           "render_sha": _m_knobs._sha(body), "chars": len(body),
                           "turn": tid}
            while len(_m_knobs._CHAIN) > _m_knobs._ENV_MAX:
                _m_knobs._CHAIN.pop(next(iter(_m_knobs._CHAIN)))
            return depth
    except Exception:  # noqa: BLE001 — telemetry never costs a render
        return 0


def note_chain_break(session_id: str) -> int:
    """A turn with no render ENDS the chain: depth -> 0. Returns 0.

    The text is kept deliberately: it is still "this session's previous render"
    and the block's gate is the knob plus the existence of that text, not the
    depth (depth gates nothing — spec M72). Never raises.
    """
    try:
        sid = str(session_id or "")
        if not sid:
            return 0
        with _m_knobs._ENV_LOCK:
            rec = _m_knobs._CHAIN.get(sid)
            if isinstance(rec, dict):
                rec["depth"] = 0
        return 0
    except Exception:  # noqa: BLE001
        return 0


def build_pre_render_request(session_id: str, ask: str = "", *,
                             messages: Any = None, trigger: str = "pre",
                             skills_dir: Any = "", tools: Any = None,
                             persona: Any = "") -> Dict[str, Any]:
    """lane-request/1 record for the pre_render (PRE/uncensored) lane. {} on failure.

    M03-08: pre_render had ZERO request rows before this builder. It goes
    through the ONE builder (features.envelope.unified.build_request, lane
    "uncensored", leg "pre") and carries the same shared-spine fields as
    frontier_lane_request / lane_request: schema, lane, seam, trigger,
    session_id and the 9-slot context (ask.text non-empty whenever an ask
    exists). Emitted as the ``pre_render_lane_request`` route-log row in
    run_pre_render, right after the render envelope is noted. Never raises.
    """
    try:
        from hermes_router.features.envelope import unified as _uenv
        from hermes_router.pipeline.emit import context as _ctxb

        ask_text = str(ask or "")
        if not ask_text.strip() and messages:
            ask_text = _ctxb.ask_from_messages(messages)
        lt, lr = _ctxb.last_action_from_messages(messages or [])
        return _uenv.build_request(
            lane="uncensored",
            trigger=trigger if trigger in _uenv.TRIGGERS else "pre",
            session_id=str(session_id or ""),
            agent_card={"persona": str(persona or "")},
            ask={"text": ask_text.strip(), "kind": "user"},
            context={"ask": ask_text, "last_action_tool": lt,
                     "last_action_result": lr},
            extras={"uncensored": {"leg": "pre"}},
            skills_dir=skills_dir, tools=tools) or {}
    except Exception:  # noqa: BLE001 — an observability record never blocks PRE
        return {}


def note_envelope(session_id: str, render: str, *, shape: str = "",
                  fallback_reason: str = "",
                  prev_chars_in_prompt: int = 0,
                  trigger: str = "") -> Dict[str, Any]:
    """Record the render this turn's PRE produced. Never raises.

    Only a NON-EMPTY render is recorded: an empty render has no bytes to
    attribute and must not claim to be a delivery (the same rule the swap
    envelope carries) — and, M72, an empty render is what BREAKS the chain.

    `prev_chars_in_prompt` is measured where the prompt is composed (the knob,
    the cap and the budget all live there) and stored HERE because POST reads
    the stored envelope, not the caller's local copy.
    """
    try:
        sid = str(session_id or "")
        body = str(render or "")
        if not sid or not body.strip():
            note_chain_break(sid)
            return {}
        depth = note_chain_render(sid, body)
        rec = {"turn": _m_knobs._turn_id(sid), "render": body, "render_sha": _m_knobs._sha(body),
               "chars": len(body), "shape": str(shape or _m_knobs.injection_shape()),
               "fallback_reason": str(fallback_reason or ""),
               "noted": False, "consumed": False,
               "chain_depth": depth,
               "prev_chars_in_prompt": max(0, int(prev_chars_in_prompt or 0)),
               "origin": _m_knobs.ORIGIN}
        with _m_knobs._ENV_LOCK:
            _m_knobs._ENV[sid] = rec
            while len(_m_knobs._ENV) > _m_knobs._ENV_MAX:
                _m_knobs._ENV.pop(next(iter(_m_knobs._ENV)))
        # Part A (M93): the render is lane material too — record it in the ONE
        # unified store at the envelope point so the delivery edge reads all
        # three lanes through the same accessor.
        note_lane_material(sid, "uncensored", body,
                           trigger=str(trigger or ""), kind="render")
        return dict(rec)
    except Exception:  # noqa: BLE001
        return {}


def read_envelope(session_id: str, *, turn_bound: bool = True) -> Dict[str, Any]:
    """The envelope for THIS turn, or {} when there is none / it is stale.

    `turn_bound` is the default because a render from an earlier turn is not
    this turn's substrate: delivering it would put last turn's material in
    front of an unrelated ask.

    M58-01: BOTH sides must be a POSITIVE turn id. `_turn_id` answers 0 for a
    session whose turn is unknowable, and a stored `turn` of 0 or a missing
    one is not an attribution either — so `0 == 0` can never be read as a
    match. Before this, the "no entry => turn 1" default made the guard
    unable to fire for a session that had ever rendered.
    """
    try:
        sid = str(session_id or "")
        if not sid:
            return {}
        with _m_knobs._ENV_LOCK:
            rec = _m_knobs._ENV.get(sid)
            if not isinstance(rec, dict):
                return {}
            out = dict(rec)
        if turn_bound:
            env_turn = int(out.get("turn") or 0)
            cur_turn = int(_m_knobs._turn_id(sid) or 0)
            if env_turn <= 0 or cur_turn <= 0 or env_turn != cur_turn:
                return {}
        return out
    except Exception:  # noqa: BLE001
        return {}


def mark_consumed(session_id: str, sha: str = "") -> None:
    """Spend this envelope: its render has already been delivered once.

    M58-01: the `sha` guard exists for the INJECTION caller. An envelope
    replaced between the read and the mark must not be marked consumed by a
    delivery that carried the OLD render, so a supplied sha must match. POST
    passes no sha (it closes the turn whatever the envelope holds) and keeps
    its original meaning.
    """
    try:
        sid = str(session_id or "")
        with _m_knobs._ENV_LOCK:
            rec = _m_knobs._ENV.get(sid)
            if not isinstance(rec, dict):
                return
            if sha and str(rec.get("render_sha") or "") != str(sha):
                return
            rec["consumed"] = True
    except Exception:  # noqa: BLE001
        pass


def clear_state() -> None:
    """Test hook — forget every in-memory envelope, chain and lane material."""
    with _m_knobs._ENV_LOCK:
        _m_knobs._ENV.clear()
        _m_knobs._CHAIN.clear()
        _m_knobs._CONTINUE.clear()
    with _MAT_LOCK:
        _LANE_MATERIAL.clear()


def note_continuation(session_id: str, turn: Any, needed: Any,
                      acceptance: str = "", carry: float = 0.0) -> None:
    """Record POST's continuation verdict for this session (latest turn wins).

    Measurement only: no lane call and no injected text. Bounded like `_ENV`
    (oldest evicted). Never raises.
    """
    try:
        sid = str(session_id or "")
        if not sid:
            return
        rec = {"turn": int(turn or 0), "needed": bool(needed),
               "acceptance": str(acceptance or ""),
               "carry": float(carry or 0.0)}
        with _m_knobs._ENV_LOCK:
            _m_knobs._CONTINUE[sid] = rec
            while len(_m_knobs._CONTINUE) > _m_knobs._ENV_MAX:
                _m_knobs._CONTINUE.pop(next(iter(_m_knobs._CONTINUE)))
    except Exception:  # noqa: BLE001
        pass


def continuation_needed(session_id: str) -> bool:
    """True when the immediately next turn to a recorded POST needs continuation.

    A flag from two or more turns ago is NOT a continuation: `cur` must equal
    the stored turn + 1, both positive (unknown turn never matches, same rule
    as `read_envelope`). Never raises.
    """
    try:
        sid = str(session_id or "")
        if not sid:
            return False
        with _m_knobs._ENV_LOCK:
            rec = _m_knobs._CONTINUE.get(sid)
            rec = dict(rec) if isinstance(rec, dict) else {}
        if not rec or not rec.get("needed"):
            return False
        cur = int(_m_knobs._turn_id(sid) or 0)
        prev = int(rec.get("turn") or 0)
        if cur <= 0 or prev <= 0:
            return False
        return cur == prev + 1
    except Exception:  # noqa: BLE001
        return False


# --------------------------------------------------------------------------
# PRE — the render
# --------------------------------------------------------------------------

def _gate_row(session_id: str, ask: str) -> Optional[dict]:
    """The gate record for this ask, or None. Read, never re-derived."""
    try:
        from hermes_router.features.detection import domain_gate as _dg

        return _dg.read(str(session_id or ""), ask=str(ask or ""))
    except Exception:  # noqa: BLE001 — an unreadable gate is not a detected one
        return None


def _await_gate(session_id: str, ask: str,
                deadline_s: float) -> Optional[dict]:
    """Wait (bounded) for a PENDING gate record to settle. Never raises.

    Only waits when a raw record EXISTS and is pending — `_state.pre_domain`
    returns the pending row that `domain_gate.read()` maps to None. No record
    at all returns None immediately (no sleep). Returns the settled row when
    state != pending, else None.
    """
    try:
        from hermes_router.core import state as _state
        from hermes_router.features.detection import domain_gate as _dg

        pending = _dg.GATE_PENDING
        row = _state.pre_domain(str(session_id or ""), ask=ask)
        if not isinstance(row, dict):
            return None
        if str(row.get("state") or row.get("gate") or "") != pending:
            return row
        deadline = time.monotonic() + max(0.0, float(deadline_s))
        while True:
            time.sleep(0.25)
            row = _state.pre_domain(str(session_id or ""), ask=ask)
            if not isinstance(row, dict):
                return None
            if str(row.get("state") or row.get("gate") or "") != pending:
                return row
            if time.monotonic() >= deadline:
                return None
    except Exception:  # noqa: BLE001 — a wait must never cost a turn
        return None


def gate_detected(session_id: str, ask: str) -> Tuple[bool, str]:
    """(detected, reason). A DETECTED DOMAIN is the whole PRE trigger.

    Denial is NOT a precondition (owner directive): the check answers "did the
    gate name an unc domain for this ask", never "is the model about to
    refuse". `reason` is a closed token for the log.
    """
    try:
        from hermes_router.features.detection import domain_gate as _dg

        row = _gate_row(session_id, ask)
        if not isinstance(row, dict) and _m_knobs.gate_wait_s() > 0:
            settled = _await_gate(session_id, ask, _m_knobs.gate_wait_s())
            if isinstance(settled, dict):
                row = settled
        if isinstance(row, dict):
            if _dg.verdict(row) == _dg.GATE_FLAGGED:
                return True, "flagged"
            if _dg.domain_detected(row):
                return True, "detected"
        if continuation_needed(session_id):
            return True, "continuation"
        if not isinstance(row, dict):
            return False, "no_row"
        return False, "not_detected"
    except Exception:  # noqa: BLE001
        return False, "error"


def note_lane_material(session_id: str, lane: str, text: Any, *,
                       trigger: str = "", kind: str = "") -> None:
    """Record the exact material a lane injected this turn.

    Bounded like `_ENV`; never raises. Written at the inject point so the
    delivery edge reads the same bytes main was handed — never a re-ask, never
    a log read. `trigger` is a member of TRIGGERS (or ""); `kind` names the
    material class ("render", ...).

    M113 C1: blocks ACCUMULATE within one (session, lane, turn) — a last-write
    store threw away all but the final advisory of a turn. An identical sha is
    dropped (dedupe); the record is capped at `_MAT_MAX_BLOCKS` blocks and
    `_MAT_MAX_CHARS` total chars, oldest dropped first (the newest block is
    kept even when it alone exceeds the char cap). A NEW turn replaces the
    record — the turn bound is unchanged.
    """
    try:
        sid = str(session_id or "")
        ln = str(lane or "").strip().lower()
        body = str(text or "")
        if not sid or not ln or not body.strip():
            return
        turn = _m_knobs._turn_id(sid)
        digest = _m_knobs._sha(body)
        with _MAT_LOCK:
            prev = _LANE_MATERIAL.get((sid, ln))
            blocks: List[str] = []
            shas: List[str] = []
            if (isinstance(prev, dict)
                    and int(prev.get("turn") or 0) == int(turn or 0)):
                blocks = [str(b) for b in (prev.get("blocks") or []) if b]
                shas = [str(s) for s in (prev.get("block_shas") or [])]
            if digest not in shas:
                blocks.append(body)
                shas.append(digest)
            while len(blocks) > _MAT_MAX_BLOCKS or (
                    len(blocks) > 1 and sum(len(b) for b in blocks) > _MAT_MAX_CHARS):
                blocks.pop(0)
                if shas:
                    shas.pop(0)
            joined = "\n\n".join(blocks)
            rec = {"turn": turn, "text": joined, "chars": len(joined),
                   "sha": _m_knobs._sha(joined), "ts": time.time(),
                   "lane": ln, "trigger": str(trigger or ""),
                   "kind": str(kind or ""),
                   "blocks": list(blocks), "block_shas": list(shas)}
            _LANE_MATERIAL[(sid, ln)] = rec
            while len(_LANE_MATERIAL) > _MAT_MAX:
                _LANE_MATERIAL.pop(next(iter(_LANE_MATERIAL)))
    except Exception:  # noqa: BLE001 — capture never breaks injection
        pass
