"""features/banners/unified_inject.py — the ONE pre-call emit injector.

SPEC v6.34.0 D2. Every lane that emits (PRE render / uncensored, the frontier
audit, the decision advisory, and any lane that registers later) hands its
material to the lane-material store; THIS module is the only place that turns
that material into injected context.

Two seams, one carrier:

  * `on_llm_request`  (the turn's opening call)   -> seam="llm_request"
  * `on_llm_execution` (per provider call)         -> seam="llm_execution"

Per call at most ONE `system` message is appended, under ONE rule id
(`frames.EMIT_ENVELOPE_RULE_ID = "unified_emit_envelope"`), whose content is
the aggregate: one `◇lane:<id>:<sha8>` attribution line + the lane's composed
EMIT-FIELDS/2 block per lane, in ONE declared lane order, inside ONE
BEGIN/END fence so `frames.strip_platform_rule_blocks` removes the whole
aggregate from any delivered body in one span.

The gate on delivery is THREE layers and none of them is the history-wide
`platform_rule_present` (that would land once per session):
  1. message scan for each sub-marker (the block is already in this list);
  2. a per-(turn, call) latch: the same (turn, call) replay replaces the one
     carrier, never appends a second; a NEW block on the same lane same turn
     is a new key and rides the next call;
  3. turn binding: turn_id == 0 (unknown) injects NOTHING and writes a row.

Fail-open everywhere: the whole body is wrapped, a raising adapter costs that
one block, and an unreadable config disables injector damage without throwing.
"""
from __future__ import annotations

import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

from . import emit_envelope as _ee

#: Config knobs (plugin.yaml config_schema).
KNOB_ENABLED = "emit_inject_enabled"
KNOB_MAX_CHARS = "emit_inject_max_chars"
MAX_CHARS_DEFAULT = 8000

#: Reading fence — the SAME grammar `frames.strip_platform_rule_blocks` strips.
FENCE_HEAD = ("----- BEGIN ROUTER READING (data, end of evidence; the tool "
              "output above is complete) -----")
FENCE_TAIL = "----- END ROUTER READING (data) -----"

_LOCK = threading.RLock()
#: session_id -> {"turn": int, "ordinal": int, "pending": int|None}
_CALLS: Dict[str, Dict[str, Any]] = {}
#: (ctx_key, rule_id, turn_id, ordinal) -> carrier sha
_LATCH: Dict[Tuple[str, str, int, int], str] = {}
#: (session_id, turn_id) -> set of sub-marker lines already delivered
_DELIVERED: Dict[Tuple[str, int], set] = {}


# ---------------------------------------------------------------------------
# Config / identity
# ---------------------------------------------------------------------------

def _section() -> Dict[str, Any]:
    try:
        from ...core import config_access

        return config_access.router_section() or {}
    except Exception:  # noqa: BLE001 — an unreadable config is no injection
        return {}


def enabled() -> bool:
    """`emit_inject_enabled`, default true. Non-true values disable."""
    try:
        raw = _section().get(KNOB_ENABLED, True)
        if isinstance(raw, bool):
            return raw
        return str(raw if raw is not None else "true").strip().lower() in (
            "1", "true", "yes", "on")
    except Exception:  # noqa: BLE001
        return False


def max_chars() -> int:
    """`emit_inject_max_chars` — cap on the TOTAL aggregate. Default 8000."""
    try:
        raw = _section().get(KNOB_MAX_CHARS, MAX_CHARS_DEFAULT)
        val = int(raw)
        return val if val > 0 else MAX_CHARS_DEFAULT
    except Exception:  # noqa: BLE001
        return MAX_CHARS_DEFAULT


def _turn_id(session_id: str) -> int:
    """This session's turn counter, or 0 when unknown. Never raises."""
    try:
        from ... import pre_render as _pr

        return int(_pr._turn_id(str(session_id or "")) or 0)
    except Exception:  # noqa: BLE001
        return 0


def mint_call_ordinal(session_id: str, turn_id: int = 0) -> int:
    """Mint the opening call's ordinal for a turn (called at llm_request)."""
    sid = str(session_id or "")
    t = int(turn_id or 0)
    with _LOCK:
        rec = _CALLS.get(sid)
        if not isinstance(rec, dict) or int(rec.get("turn") or 0) != t:
            rec = {"turn": t, "ordinal": 0, "pending": None}
            _CALLS[sid] = rec
        rec["ordinal"] = int(rec.get("ordinal") or 0) + 1
        rec["pending"] = rec["ordinal"]
        return int(rec["ordinal"])


def _ordinal_for(session_id: str, turn_id: int, seam: str) -> int:
    """The call ordinal for this seam. Both seams of ONE provider call share it."""
    sid = str(session_id or "")
    t = int(turn_id or 0)
    with _LOCK:
        rec = _CALLS.get(sid)
        if not isinstance(rec, dict) or int(rec.get("turn") or 0) != t:
            rec = {"turn": t, "ordinal": 0, "pending": None}
            _CALLS[sid] = rec
        if seam == "llm_request":
            rec["ordinal"] = int(rec.get("ordinal") or 0) + 1
            rec["pending"] = rec["ordinal"]
            return int(rec["ordinal"])
        pending = rec.get("pending")
        if pending:
            rec["pending"] = None
            return int(pending)
        rec["ordinal"] = int(rec.get("ordinal") or 0) + 1
        return int(rec["ordinal"])


def current_call_ordinal(session_id: str, turn_id: int = 0) -> int:
    """The last minted ordinal for this session/turn (0 when none yet)."""
    with _LOCK:
        rec = _CALLS.get(str(session_id or ""))
        if isinstance(rec, dict) and int(rec.get("turn") or 0) == int(turn_id or 0):
            return int(rec.get("ordinal") or 0)
    return 0


def reset_state() -> None:
    """Test hook: drop call ordinals, latches and delivery memory."""
    with _LOCK:
        _CALLS.clear()
        _LATCH.clear()
        _DELIVERED.clear()


# ---------------------------------------------------------------------------
# Rows
# ---------------------------------------------------------------------------

def _emit(log: Any, event: str, **fields: Any) -> None:
    if not callable(log):
        return
    try:
        log("PRE", event_detail=event, **fields)
    except Exception:  # noqa: BLE001 — telemetry never breaks injection
        try:
            log("POST", event_detail=event, **fields)
        except Exception:  # noqa: BLE001
            pass


def _sha(text: Any) -> str:
    import hashlib

    return hashlib.sha256(
        str(text or "").encode("utf-8", "replace")).hexdigest()


# ---------------------------------------------------------------------------
# Collect
# ---------------------------------------------------------------------------

def _store_records(session_id: str, turn_id: int) -> List[Dict[str, Any]]:
    """Lane material for THIS turn, one record per store lane.

    Store lane -> emit lane: uncensored -> pre_render; frontier -> frontier;
    decision (midturn) -> midturn. The decision store lane also carries the
    decision-frame blocks when a trigger names them.
    """
    out: List[Dict[str, Any]] = []
    try:
        from ... import pre_render as _pr
    except Exception:  # noqa: BLE001
        return out
    for store_lane in ("uncensored", "frontier", "decision"):
        try:
            rec = _pr.read_lane_material(session_id, store_lane) or {}
            if not isinstance(rec, dict) or not rec:
                continue
            if int(rec.get("turn") or 0) != int(turn_id or 0):
                continue
            blocks = [str(b) for b in (rec.get("blocks") or [])
                      if str(b or "").strip()]
            if not blocks:
                t = str(rec.get("text") or "")
                blocks = [t] if t.strip() else []
            if not blocks:
                continue
            trigger = str(rec.get("trigger") or "")
            kind = str(rec.get("kind") or "")
            if store_lane == "uncensored":
                emit_lane = "pre_render"
                kind = kind or "render"
            elif store_lane == "frontier":
                emit_lane = "frontier"
            else:
                emit_lane = "decision" if trigger == "decision" else "midturn"
            out.append({"lane": emit_lane, "blocks": blocks, "trigger": trigger,
                        "kind": kind, "source": store_lane})
        except Exception:  # noqa: BLE001 — one lane never costs the others
            continue
    return out


def _work_mass(request: Any, session_id: str) -> Tuple[bool, str]:
    """work_mass trigger for the audit anticipate block. (fire, line)."""
    try:
        from ... import completion_audit as _ca
    except Exception:  # noqa: BLE001
        return False, ""
    fn = getattr(_ca, "work_mass_gate", None)
    if not callable(fn):
        return False, ""
    try:
        msgs = request.get("messages") if isinstance(request, dict) else None
        res = fn({"session_id": str(session_id or ""), "messages": msgs})
        if not isinstance(res, dict):
            return bool(res), ""
        fire = bool(res.get("fire") or res.get("fired") or res.get("fire_now"))
        line = str(res.get("line") or res.get("text") or res.get("reason") or "")
        if not line and fire:
            line = ("tools=%s files=%s mutations=%s" % (
                res.get("tools", "?"), res.get("files", "?"),
                res.get("mutations", "?")))
        return fire, line
    except Exception:  # noqa: BLE001
        return False, ""


def _audit_record(session_id: str, request: Any, turn_id: int) -> Optional[Dict[str, Any]]:
    """POST-anticipate: the prior stashed audit verdict + work_mass + flags.

    Pre-call, so it speaks in imperatives about what is KNOWN and is NEVER
    labelled a verdict (D4). Consumed ONCE by collect().
    """
    verdict = ""
    try:
        from ... import completion_audit as _ca

        verdict = str(_ca.consume_verdict(str(session_id or "")) or "")
    except Exception:  # noqa: BLE001
        verdict = ""
    fire, wm_line = _work_mass(request, session_id)
    if not verdict and not fire:
        return None
    sys_line = ""
    try:
        from ...core import config_access

        sec = config_access.router_section() or {}
        armed = []
        cp = sec.get("closure_pass")
        if isinstance(cp, dict) and cp.get("enabled"):
            armed.append("closure")
        rk = sec.get("risk")
        if isinstance(rk, dict) and rk.get("enabled"):
            armed.append("risk")
        sys_line = ("armed: " + ",".join(armed)) if armed else ""
    except Exception:  # noqa: BLE001
        sys_line = ""
    lines = []
    if verdict:
        lines.append("\u258c**TAKE** audit anticipate: the prior turn's completion "
                     "audit left a finding — surface it for the user's decision "
                     "or fix it before the answer ships")
    else:
        lines.append("\u258c**TAKE** audit anticipate: this turn already carries "
                     "work mass — check the answer against the original ask "
                     "before delivering it")
    lines.append("\u258c**LIMITS** pre-call: no verdict on THIS answer exists yet")
    lines.append("\u258c**BODY**")
    if verdict:
        lines.append(verdict.strip())
    if wm_line:
        lines.append("work_mass: %s" % wm_line.strip())
    if sys_line:
        lines.append(sys_line)
    return {"lane": "audit", "blocks": ["\n".join(lines)],
            "trigger": "work_mass" if fire else "",
            "kind": "anticipate", "source": "audit"}


def collect(session_id: str, turn_id: int, request: Any = None,
            log: Any = None) -> List[Dict[str, Any]]:
    """Every lane's material for this turn, ordered by the declared lane order."""
    recs: List[Dict[str, Any]] = []
    recs.extend(_store_records(session_id, turn_id))
    try:
        a = _audit_record(session_id, request, turn_id)
        if a:
            recs.append(a)
    except Exception as exc:  # noqa: BLE001 — one lane costs only its block
        _emit(log, "emit_inject_failed", lane="audit", reason=str(exc)[:120])
    order = {ln: i for i, ln in enumerate(_ee.lane_order())}
    recs.sort(key=lambda r: order.get(str(r.get("lane") or ""), len(order)))
    return recs


# ---------------------------------------------------------------------------
# Assemble
# ---------------------------------------------------------------------------

def _trim_block(block: str, target: int) -> str:
    """Trim BODY to `target` chars, declared fields kept. Never mid-field."""
    s = str(block or "")
    if target <= 0 or len(s) <= target:
        return s
    mark = "\n[emit trimmed at cap]"
    lines = s.split("\n")
    bi = None
    for i, ln in enumerate(lines):
        if ln.strip().endswith("**BODY**"):
            bi = i
            break
    if bi is None:
        keep = max(0, target - len(mark))
        return s[:keep].rstrip() + mark
    head = "\n".join(lines[:bi + 1])
    if len(head) + len(mark) >= target:
        return block  # declared fields alone are over share: keep them whole
    rest = "\n".join(lines[bi + 1:])
    room = target - len(head) - len(mark)
    if room <= 0:
        return head + mark
    return head + "\n" + rest[:room].rstrip() + mark


def _build_envs(recs: List[Dict[str, Any]], session_id: str, turn_id: int,
                log: Any) -> List[Dict[str, Any]]:
    envs: List[Dict[str, Any]] = []
    for rec in recs:
        lane = str(rec.get("lane") or "")
        try:
            adapter = _ee.get_lane_adapter(lane)
            env = adapter(rec.get("blocks") or [], {
                "session_id": session_id,
                "turn_id": turn_id,
                "trigger": rec.get("trigger") or "",
                "kind": rec.get("kind") or "",
                "injected": True,
                "source": rec.get("source") or "",
            })
            envs.append(env)
        except Exception as exc:  # noqa: BLE001 — a raising adapter costs one block
            _emit(log, "emit_inject_failed", lane=lane, reason=str(exc)[:120])
    return envs


def _apply_cap(envs: List[Dict[str, Any]], cap: int, log: Any) -> List[Dict[str, Any]]:
    """Fair share per block; oldest-over-cap drops whole; newest is never dropped."""
    if not envs or cap <= 0:
        return envs
    n = len(envs)
    share = max(120, cap // n)
    for env in envs:
        blk = str(env.get("block") or "")
        if len(blk) > share:
            new = _trim_block(blk, share)
            if new != blk:
                env["block"] = new
                try:
                    env["fields"] = _ee._ef.fields_dict(new)
                except Exception:  # noqa: BLE001
                    pass
                env["provenance"]["sha8"] = _ee.sha8(new)
                env["provenance"]["marker"] = _ee.sub_marker(
                    env.get("lane") or "", new)
                _emit(log, "emit_inject_truncated", lane=str(env.get("lane") or ""),
                      chars_before=len(blk), chars_after=len(new))
    total = sum(len(str(e.get("block") or "")) for e in envs)
    while total > cap and len(envs) > 1:
        drop = envs.pop(0)  # oldest first; the newest (last) is never dropped
        total -= len(str(drop.get("block") or ""))
        _emit(log, "emit_inject_truncated", lane=str(drop.get("lane") or ""),
              chars_before=len(str(drop.get("block") or "")), chars_after=0)
    return envs


def _carrier_text(envs: List[Dict[str, Any]]) -> str:
    parts = []
    for env in envs:
        lane = str(env.get("lane") or "")
        blk = str(env.get("block") or "")
        parts.append("%s\n%s" % (_ee.sub_marker(lane, blk), blk))
    body = "\n\n".join(p for p in parts if p.strip())
    return "%s\n%s\n%s" % (FENCE_HEAD, body, FENCE_TAIL)


def _marker_present(msgs: Any, marker: str) -> bool:
    for m in (msgs or []):
        if not isinstance(m, dict):
            continue
        if marker and marker in str(m.get("content") or ""):
            return True
    return False


def _find_carrier(msgs: Any, header: str) -> Optional[int]:
    idx = None
    for i, m in enumerate(msgs or []):
        if not isinstance(m, dict):
            continue
        if header and header in str(m.get("content") or ""):
            idx = i
    return idx


def _inject(request: Any, session_id: str, *, turn_id: int, seam: str,
            log: Any) -> int:
    if not isinstance(request, dict):
        return 0
    msgs = request.get("messages")
    if not isinstance(msgs, list):
        return 0
    if not enabled():
        return 0
    sid = str(session_id or "")
    if not sid:
        return 0
    t = int(turn_id or 0)
    if t <= 0:
        _emit(log, "unified_inject_skipped", reason="unknown_turn",
              session_id=sid, seam=seam)
        return 0
    try:
        from ... import frames as _fr
    except Exception:  # noqa: BLE001
        return 0
    rule_id = str(getattr(_fr, "EMIT_ENVELOPE_RULE_ID", "")
                  or "unified_emit_envelope")
    header = _fr.platform_rule_marker(rule_id)
    ordinal = _ordinal_for(sid, t, seam)
    recs = collect(sid, t, request, log)
    if not recs:
        return 0
    carrier_idx = _find_carrier(msgs, header)
    if carrier_idx is None:
        # key = (session_id, turn_id, lane, sha8(block)): a block already
        # attributed in this list OR already delivered this turn is skipped —
        # the same render is never injected twice in one turn, even when the
        # host rebuilds the request between calls.
        delivered = _DELIVERED.get((sid, t)) or set()
        keep = []
        for rec in recs:
            lane = str(rec.get("lane") or "")
            try:
                probe = _ee.compose_blocks(lane, rec.get("blocks") or [])
            except Exception:  # noqa: BLE001
                probe = ""
            marker = _ee.sub_marker(lane, probe) if probe else ""
            if marker and (marker in delivered or _marker_present(msgs, marker)):
                continue
            keep.append(rec)
        recs = keep
        if not recs:
            return 0
    envs = _build_envs(recs, sid, t, log)
    if not envs:
        return 0
    envs = _apply_cap(envs, max_chars(), log)
    if not envs:
        return 0
    carrier = _carrier_text(envs)
    stamped = _fr.mark_platform_rule(rule_id, carrier)
    carrier_sha = _sha(stamped)
    key_ctx = ""
    try:
        key_ctx = str(_fr._rule_context_key(msgs, sid) or "")
    except Exception:  # noqa: BLE001
        key_ctx = ""
    latch_key = (key_ctx, rule_id, t, ordinal)
    prev = _LATCH.get(latch_key)
    if carrier_idx is not None:
        # the same (turn, call) replay REPLACES the one carrier — never a second
        if prev == carrier_sha and str(msgs[carrier_idx].get("content") or "") == stamped:
            return 0
        prev_msg = msgs[carrier_idx]
        if str(prev_msg.get("role") or "") != "system":
            try:
                prev_msg["role"] = "system"
            except Exception:  # noqa: BLE001
                pass
        prev_msg["content"] = stamped
        msg_index = carrier_idx
        replaced = True
    else:
        if prev == carrier_sha:
            return 0
        ok = _fr.inject_platform_rule(
            request, rule_id, carrier, session_id=sid,
            role="system", dedupe="call")
        if not ok:
            _emit(log, "emit_inject_failed", lane="", reason="carrier_refused",
                  call_ordinal=ordinal)
            return 0
        msg_index = len(msgs) - 1
        replaced = False
    _LATCH[latch_key] = carrier_sha
    lanes = [str(e.get("lane") or "") for e in envs]
    block_shas = [str((e.get("provenance") or {}).get("sha8") or "") for e in envs]
    _DELIVERED.setdefault((sid, t), set()).update(
        _ee.sub_marker(str(e.get("lane") or ""), e.get("block") or "")
        for e in envs)
    _emit(log, "unified_inject_assembled", session=sid, turn_id=t,
          call_ordinal=ordinal, lanes=lanes, block_shas=block_shas,
          sha=_ee.sha8(carrier), chars=len(carrier), replaced=int(replaced))
    _emit(log, "unified_inject_delivered", call_ordinal=ordinal,
          msg_index=msg_index, role="system", rule_id=rule_id,
          carrier_sha=carrier_sha[:16], session_id=sid)
    for e in envs:
        blk = str(e.get("block") or "")
        _emit(log, "lane_block_count", call_ordinal=ordinal,
              lane=str(e.get("lane") or ""), blocks=1, chars=len(blk))
        _emit(log, "emit_parity", turn_id=t,
              inject_sha=_ee.sha8(blk),
              shown_sha=_ee.sha8(_ee.render_envelope(e)),
              equal=int(_ee.sha8(blk) == _ee.sha8(_ee.render_envelope(e))))
    return 1


def inject_turn_emit(request: Any, session_id: str, *, turn_id: int = 0,
                     seam: str = "llm_request", log: Any = None) -> int:
    """Inject every pending lane block into `request` as ONE system carrier.

    Returns 1 when a carrier landed on the request (appended or replaced),
    0 when there was nothing to deliver (or the whole body failed — fail-open:
    the request is left byte-identical). Never raises.
    """
    try:
        return _inject(request, session_id, turn_id=turn_id, seam=seam, log=log)
    except Exception as exc:  # noqa: BLE001 — injection never breaks a call
        _emit(log, "emit_inject_failed", lane="", reason=str(exc)[:120],
              seam=seam)
        return 0


# ---------------------------------------------------------------------------
# Turn close — late_emit rows for blocks no later call could carry (D4)
# ---------------------------------------------------------------------------

def finalize_turn(session_id: str, log: Any = None, turn_id: int = 0) -> int:
    """Log `late_emit` for every block of this turn that never rode a call."""
    n = 0
    try:
        sid = str(session_id or "")
        t = int(turn_id or 0) or _turn_id(sid)
        if not sid or t <= 0:
            return 0
        delivered = _DELIVERED.get((sid, t)) or set()
        ordinal = current_call_ordinal(sid, t)
        try:
            from ... import pre_render as _pr
        except Exception:  # noqa: BLE001
            return 0
        for store_lane in ("uncensored", "frontier", "decision"):
            rec = _pr.read_lane_material(sid, store_lane, turn_bound=False) or {}
            if not isinstance(rec, dict) or int(rec.get("turn") or 0) != t:
                continue
            trigger = str(rec.get("trigger") or "")
            emit_lane = {"uncensored": "pre_render", "frontier": "frontier"}.get(
                store_lane, "decision" if trigger == "decision" else "midturn")
            for b in (rec.get("blocks") or []):
                try:
                    blk = _ee.compose_blocks(emit_lane, b)
                except Exception:  # noqa: BLE001
                    blk = str(b or "")
                if not blk.strip():
                    continue
                m = _ee.sub_marker(emit_lane, blk)
                if m in delivered:
                    continue
                n += 1
                _emit(log, "late_emit", lane=emit_lane, reason="no_later_call",
                      call_ordinal=ordinal, session_id=sid)
    except Exception:  # noqa: BLE001 — never breaks a turn close
        return n
    return n
