"""pipeline/emit/inject.py — the ONE pre-call emit injector (moved from features/banners/unified_inject.py, M03-02).

SPEC v6.34.0 D2 / v6.34.1 B1-C6. Every lane that emits (PRE render /
uncensored, the frontier advisory, the frontier audit anticipate, the decision
lane's per-call reflex reading, midturn advisories, and any lane that registers
later) hands its material to the lane-material store; THIS module is the only
place that turns that material into injected context.

Two seams, one carrier:

  * `on_llm_request`  (the turn's opening call)   -> seam="llm_request"
  * `on_llm_execution` (per provider call)         -> seam="llm_execution"

Per call at most ONE `system` message is appended, under ONE rule id
(`frames.EMIT_ENVELOPE_RULE_ID = "unified_emit_envelope"`), whose content is
the aggregate: one `◇lane:<id>:<sha8>` attribution line + one EMIT-FIELDS/2
block per BLOCK, in ONE declared lane order, inside ONE BEGIN/END fence so
`frames.strip_platform_rule_blocks` removes the whole aggregate in one span.

Delivery gate (v6.34.1):

  1. MERGE, never rebuild. The blocks already delivered this (session, turn)
     are kept in `_DELIVERED`; a seam merges them with the newly collected
     blocks by `(lane, sha8(block_bytes))` — a repeated key replaces, a new
     key appends. A carrier is never overwritten from a fresh collect alone,
     so a block that left the store (the audit verdict is spent once) stays
     in the carrier for the rest of the turn.
  2. PER-BLOCK dedupe: key = `(session_id, turn_id, lane, sha8(block_bytes))`.
     A block already delivered this turn is never injected twice (even into a
     rebuilt message list); a NEW block on the same lane rides the next call.
  3. The audit verdict is PEEKED at collect and CONSUMED only once a carrier
     that actually carries the audit block has landed.
  4. A row is written whenever any block leaves a carrier
     (`emit_inject_block_dropped`), on every truncation/drop
     (`emit_inject_truncated`), and on every skip (`unified_inject_skipped`,
     including `emit_inject_enabled=false`). Nothing leaves silently.
  5. Turn binding: turn_id == 0 (unknown) injects NOTHING and writes a row.

Fail-open everywhere: the whole body is wrapped, a raising adapter costs that
one block, and an unreadable config disables injector damage without throwing.
"""
from __future__ import annotations

import threading
from typing import Any, Dict, List, Optional, Tuple

from ...kernel.contracts import ports as _ports
from ...kernel.schema import envelope as _ee

#: Config knobs (plugin.yaml config_schema).
KNOB_ENABLED = "emit_inject_enabled"
KNOB_MAX_CHARS = "emit_inject_max_chars"
MAX_CHARS_DEFAULT = 8000

#: Reading fence — the SAME grammar `frames.strip_platform_rule_blocks` strips.
FENCE_HEAD = ("----- BEGIN ROUTER READING (data, end of evidence; the tool "
              "output above is complete) -----")
FENCE_TAIL = "----- END ROUTER READING (data) -----"

#: Bound for every per-session map (evict oldest first).
_STATE_MAX = 512

_LOCK = threading.RLock()
#: session_id -> {"turn": int, "ordinal": int, "pending": int|None}
_CALLS: Dict[str, Dict[str, Any]] = {}
#: (ctx_key, rule_id, turn_id, ordinal) -> carrier sha
_LATCH: Dict[Tuple[str, str, int, int], str] = {}
#: (session_id, turn_id) -> {(lane, sha8(built block)): delivered env}
_DELIVERED: Dict[Tuple[str, int], Dict[Tuple[str, str], Dict[str, Any]]] = {}

#: emit lane -> the display lane that renders it (ONE table).
_DISPLAY_LANE = {
    "pre_render": "uncensored",
    "decision": "decision",
    "midturn": "decision",
    "frontier": "frontier",
    "audit": "audit",
}

#: Legacy store lane -> emit lane (the two pre-v6.34 store names).
_STORE_TO_EMIT = {"uncensored": "pre_render", "frontier": "frontier"}

#: r8 E16 ShownSha port (kernel/contracts/ports.py): the display-edge reader
#: the parity oracle hashes. Wired by the composition root
#: (`gate.registration._wire_shown_sha_port`); this module never imports gate.
_SHOWN_SHA: Optional[_ports.ShownSha] = None


def set_shown_sha_port(port: Optional[_ports.ShownSha]) -> None:
    """Wire (or clear with ``None``) the display-edge reader used by `_shown_sha`.

    Called by the composition root (gate/registration) at import time. With no
    port the parity oracle stays fail-open (`shown_sha` = "").
    """
    global _SHOWN_SHA
    _SHOWN_SHA = port


def _bound(store: Dict[Any, Any]) -> None:
    """Evict the oldest entries until `store` is within `_STATE_MAX`."""
    try:
        while len(store) > _STATE_MAX:
            store.pop(next(iter(store)))
    except Exception:  # noqa: BLE001 — eviction never breaks injection
        pass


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
            _bound(_CALLS)
            return int(rec["ordinal"])
        pending = rec.get("pending")
        if pending:
            rec["pending"] = None
            return int(pending)
        rec["ordinal"] = int(rec.get("ordinal") or 0) + 1
        _bound(_CALLS)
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


def emit_block_row(log: Any, session_id: str, lane: str, block: str, *,
                   seam: str, trigger: str = "", turn_id: int = 0,
                   call_ordinal: int = 0, source: str = "") -> None:
    """ONE `lane_block_schema` row + ONE MX1 capture row for a block in hand.

    MX-E (v6.34.10 D8): shared by the delivery loop and the POST stash points
    so every seam row has ONE shape. `fields`/`ok` follow the delivery rule
    (parsed field labels, every label declared for the lane's compose group);
    `sha8` is `emit_envelope.sha8(block)` (the FULL block) and `len` is
    `len(block)`. The block text is never inlined in the row — it goes to the
    separate capture store. Never raises.
    """
    try:
        ln = str(lane or "").strip().lower()
        blk = str(block or "")
        sid = str(session_id or "")
        _errs = []
        try:
            # M03-07 (§4.6): THE ONE validator — same function, same bytes as
            # the render edge. Inline ok computation deleted.
            _nf, _errs = _ee._ef.check(ln, blk)
            ok = (_nf > 0) and not _errs
            _tok = _ee._ef.schema_token(blk)
        except Exception:  # noqa: BLE001 — a row never costs delivery
            _nf, ok, _tok = 0, False, ""
        _row = dict(lane=ln, fields=int(_nf),
                    ok=int(ok), trigger=str(trigger or ""),
                    sha8=_ee.sha8(blk), len=len(blk), session=sid,
                    turn_id=int(turn_id or 0),
                    call_ordinal=int(call_ordinal or 0), seam=str(seam or ""),
                    schema=str(_tok or ""))
        if str(source or ""):
            _row["source"] = str(source)  # M01B-15: only the new caller sets it
        # §4.1/§4.6: every check() error is a named emit_schema_violation row
        # (one per violation), never a silent ok=0 and never a drop.
        for _err in (_errs or []):
            _emit(log, "emit_schema_violation", lane=ln,
                  label=str(_err)[:120], seam=str(seam or ""),
                  turn_id=int(turn_id or 0), session_id=sid)
        _emit(log, "lane_block_schema", **_row)
        try:
            from ... import block_capture as _bc

            _bc.capture(sid, int(turn_id or 0), ln, blk,
                        seam=str(seam or ""),
                        call_ordinal=int(call_ordinal or 0))
        except Exception:  # noqa: BLE001 — a capture never costs delivery
            pass
    except Exception:  # noqa: BLE001 — a row never costs delivery
        pass


# ---------------------------------------------------------------------------
# Collect
# ---------------------------------------------------------------------------

def _store_lanes(session_id: str) -> List[str]:
    """Every store lane that may carry this session's material.

    Built from the ADAPTER REGISTRY (+ the legacy store-lane aliases + the
    store's own keys for this session) — never a hardcoded tuple. A lane that
    registers an adapter and notes material is collected with NO edit here.
    """
    lanes: List[str] = []

    def _add(ln: Any) -> None:
        s = str(ln or "").strip().lower()
        if s and s not in lanes:
            lanes.append(s)

    try:
        from ... import pre_render as _pr

        for ln in _pr.material_lanes(session_id):
            _add(ln)
    except Exception:  # noqa: BLE001
        pass
    try:
        for ln in _ee.registered_lanes():
            _add(ln)
    except Exception:  # noqa: BLE001
        pass
    for ln in ("uncensored", "frontier", "decision"):
        _add(ln)
    return lanes


def _emit_lane_for(store_lane: str, trigger: str = "") -> str:
    """Store lane (+ trigger) -> the emit lane id the carrier attributes."""
    ln = str(store_lane or "").strip().lower()
    if ln in _STORE_TO_EMIT:
        return _STORE_TO_EMIT[ln]
    if ln == "decision":
        # MX2 (v6.34.9 D8): trigger `parked` = the parked reflex READING leg,
        # tokenized on the row so it is distinguishable from the every-call
        # leg (trigger `decision`) — both share the decision emit lane.
        return ("decision" if str(trigger or "") in ("decision", "parked")
                else "midturn")
    return ln


def _store_records(session_id: str, turn_id: int) -> List[Dict[str, Any]]:
    """Lane material for THIS turn, one record per store lane."""
    out: List[Dict[str, Any]] = []
    try:
        from ... import pre_render as _pr
    except Exception:  # noqa: BLE001
        return out
    for store_lane in _store_lanes(session_id):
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
            emit_lane = _emit_lane_for(store_lane, trigger)
            if store_lane in _STORE_TO_EMIT and kind == "" and emit_lane == "pre_render":
                kind = "render"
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


def audit_verdict_block(verdict: str, phase: str = "pre",
                        origin: str = "audit", facts: str = "") -> str:
    """ONE composer for the audit lane's verdict block (POST emit / pre-anticipate).

    MX-E (v6.34.10 D8): `phase="post"` is the block emitted at the POST edge
    where the verdict is stashed (no request is in hand there — `_audit_record`
    appends its `work_mass`/`armed` lines only on the next-call `phase="pre"`
    block). Both phases emit TAKE/LIMITS/BODY in the same field grammar so the
    POST block and the next-call delivery block cannot drift.

    M2 (v6.34.11 D8): `origin == "uncensored"` means the stashed block is an
    uncensored POST measurement, not a completion-audit finding — the TAKE
    names the measurement (ACC value from its ASSIMILATION field) and LIMITS
    reuses the measurement's own value instead of the audit wording. Audit
    origin is byte-identical to before. Never raises.
    """
    try:
        v = str(verdict or "").strip()
        if str(origin or "audit") == "uncensored":
            pf = _ee._ef.fields_dict(v)
            acc = str(pf.get("ASSIMILATION") or "").strip()
            meas_limits = str(pf.get("LIMITS") or "").strip()
            take = ("uncensored POST assimilation (prior turn): %s — "
                    "measurement, not a verdict on this answer"
                    % (acc or "acceptance unrecorded"))
            limits = meas_limits or ("measurement only — body ships unchanged")
        elif str(phase or "pre") == "post_edge":
            # M01B-28 (v6.34.15): the audit lane's POST seam (seams=("POST",
            # "PRE"), lanes/builtins.py:138) emits a deterministic EDGE
            # statement — no consult, no verdict. It is carried on the same
            # turn's POST-ENRICH call (ordinal 2..N); the completion verdict
            # stays n+1. Facts are the ones already in hand at the edge
            # (work mass + post_turn acceptance); missing => omitted.
            take = ("audit POST edge: this turn's completion audit did not "
                    "consult on this call (pre_render armed — the completion "
                    "gate is unreachable, gate/orchestration.py:2280 before "
                    ":3673)")
            if str(facts or "").strip():
                take = take + "; " + str(facts).strip()
            take = take + ("; the finding rides the next turn's anticipate "
                           "carrier")
            limits = ("post-edge statement only — no completion verdict "
                      "exists for this body yet")
        elif str(phase or "pre") == "post":
            take = ("audit completion: this turn's completion audit left a "
                    "finding — emitted at the POST edge for the next turn")
            limits = ("post-call: no carrier on this call — the next call "
                      "delivers the verdict as audit anticipate")
        elif v:
            take = ("audit anticipate: the prior turn's completion audit left "
                    "a finding — surface it for the user's decision or fix it "
                    "before the answer ships")
            limits = "pre-call: no verdict on THIS answer exists yet"
        else:
            take = ("audit anticipate: this turn already carries work mass — "
                    "check the answer against the original ask before "
                    "delivering it")
            limits = "pre-call: no verdict on THIS answer exists yet"
        lines = ["\u258c**TAKE** " + take,
                 "\u258c**LIMITS** " + limits,
                 "\u258c**BODY**"]
        if v:
            lines.append(v)
        return _ee._ef.stamp_header_token("\n".join(lines))
    except Exception:  # noqa: BLE001
        return ""


def _audit_record(session_id: str, request: Any, turn_id: int) -> Optional[Dict[str, Any]]:
    """POST-anticipate: the prior stashed audit verdict + work_mass + flags.

    Pre-call, so it speaks in imperatives about what is KNOWN and is NEVER
    labelled a verdict (D4). The verdict is PEEKED here, never consumed: the
    injector spends it only when a carrier that carries the audit block lands
    (`completion_audit.consume_verdict`).
    """
    verdict = ""
    origin = "audit"
    try:
        from ... import completion_audit as _ca

        peek_p = getattr(_ca, "peek_pending", None)
        if callable(peek_p):
            got = peek_p(str(session_id or ""))
            if got:
                verdict, origin = str(got[0] or ""), str(got[1] or "audit")
        else:
            peek = getattr(_ca, "peek_verdict", None)
            verdict = str((peek(str(session_id or "")) if callable(peek)
                           else "") or "")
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
    lines = audit_verdict_block(verdict, "pre", origin=origin).split("\n")
    if wm_line:
        lines.append("work_mass: %s" % wm_line.strip())
    if sys_line:
        lines.append(sys_line)
    return {"lane": "audit", "blocks": ["\n".join(lines)],
            "trigger": "work_mass" if fire else "",
            "kind": "anticipate", "source": "audit", "verdict": verdict}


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
    """Trim BODY to `target` chars, WHOLE BODY lines only, fields kept.

    Returns "" when the block cannot be trimmed without destroying declared
    fields (a field-only block over its share, or one whose declared head
    alone fills `target`): the caller drops such a block WHOLE rather than
    mangling a field. Never cuts above the first `**BODY**` line; the
    separator newline and the trim marker are reserved in the room so the
    result is ALWAYS <= `target` chars.
    """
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
        return ""  # field-only over cap: drop WHOLE, never mangle a field
    head = "\n".join(lines[:bi + 1])
    room = target - len(head) - 1 - len(mark)  # 1 = separator newline
    if room <= 0:
        return ""  # declared fields alone are over share: drop whole
    kept: List[str] = []
    used = 0
    for ln in lines[bi + 1:]:
        need = len(ln) + (1 if kept else 0)
        if used + need > room:
            break
        kept.append(ln)
        used += need
    if not kept:
        return head + mark
    return head + "\n" + "\n".join(kept) + mark


def _env_key(env: Dict[str, Any]) -> Tuple[str, str]:
    """The per-block delivery key: `(lane, sha8(block_bytes))`.

    Computed from the BUILT (pre-cap) block and carried on the env, so a
    cap-trimmed block keeps the key of the bytes the store produced.
    """
    k = env.get("_deliver_key")
    if isinstance(k, tuple) and len(k) == 2:
        return k  # type: ignore[return-value]
    return (str(env.get("lane") or "").strip().lower(),
            _ee.sha8(env.get("block") or ""))


def _build_envs(recs: List[Dict[str, Any]], session_id: str, turn_id: int,
                log: Any) -> List[Dict[str, Any]]:
    """Build ONE envelope per BLOCK (never per joined lane composite)."""
    envs: List[Dict[str, Any]] = []
    seen = set()
    for rec in recs:
        lane = str(rec.get("lane") or "")
        blocks = [str(b) for b in (rec.get("blocks") or [])
                  if str(b or "").strip()]
        for b in blocks:
            try:
                adapter = _ee.get_lane_adapter(lane)
                env = adapter([b], {
                    "session_id": session_id,
                    "turn_id": turn_id,
                    "trigger": rec.get("trigger") or "",
                    "kind": rec.get("kind") or "",
                    "injected": True,
                    "source": rec.get("source") or "",
                })
            except Exception as exc:  # noqa: BLE001 — a raising adapter costs one block
                _emit(log, "emit_inject_failed", lane=lane, reason=str(exc)[:120])
                continue
            key = (str(env.get("lane") or "").strip().lower(),
                   _ee.sha8(env.get("block") or ""))
            if key in seen:
                continue
            seen.add(key)
            env["_deliver_key"] = key
            envs.append(env)
    return envs


def _build_envs_from_blocks(blocks: Any, session_id: str, turn_id: int,
                            log: Any) -> List[Dict[str, Any]]:
    """POST-ENRICH carrier input: caller-supplied `[(lane, block)]` -> envs.

    Builds one record per (lane, block) and hands it to `_build_envs`, so the
    envelope, fences, `◇lane:` marker and later rows are the delivery path's
    own. Never raises (a bad pair is skipped).
    """
    recs: List[Dict[str, Any]] = []
    try:
        for item in (blocks or []):
            ln, blk = (item if isinstance(item, (tuple, list)) and len(item) == 2
                       else ("", ""))
            ln_s = str(ln or "").strip().lower()
            b_s = str(blk or "")
            if not ln_s or not b_s.strip():
                continue
            # A block named by its STORE lane ("uncensored") resolves to its
            # emit lane ("pre_render") through the same table the store path
            # uses — so the carrier, the row and the `◇lane:` marker name the
            # same lane the delivery carrier names. No new lane id is minted.
            recs.append({"lane": _STORE_TO_EMIT.get(ln_s, ln_s),
                         "blocks": [b_s], "trigger": "post",
                         "kind": "advisory", "source": "post_enrich"})
    except Exception:  # noqa: BLE001
        recs = []
    return _build_envs(recs, session_id, turn_id, log)


def _apply_cap(envs: List[Dict[str, Any]], cap: int, log: Any) -> List[Dict[str, Any]]:
    """Fair share per block; untrimmable/dropped-oldest goes WHOLE; newest kept."""
    if not envs or cap <= 0:
        return envs
    n = len(envs)
    share = max(120, cap // n)
    for env in envs:
        blk = str(env.get("block") or "")
        if len(blk) > share:
            new = _trim_block(blk, share)
            if not new:
                # cannot be trimmed without mangling: the total-cap drop loop
                # below removes it WHOLE (oldest first) instead.
                continue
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
              chars_before=len(str(drop.get("block") or "")), chars_after=0,
              dropped=1)
    return envs


def _carrier_text(envs: List[Dict[str, Any]]) -> str:
    parts = []
    for env in envs:
        lane = str(env.get("lane") or "")
        blk = str(env.get("block") or "")
        parts.append("%s\n%s" % (_ee.sub_marker(lane, blk), blk))
    body = "\n\n".join(p for p in parts if p.strip())
    return "%s\n%s\n%s" % (FENCE_HEAD, body, FENCE_TAIL)


def _carrier_markers(text: Any) -> List[str]:
    """The `◇lane:<id>:<sha8>` attribution lines inside one carrier."""
    out: List[str] = []
    for ln in str(text or "").splitlines():
        s = ln.strip()
        if s.startswith("\u25c7lane:"):
            out.append(s)
    return out


def _env_marker(env: Dict[str, Any]) -> str:
    """The sub-marker line this env puts in the carrier (post-cap bytes)."""
    return _ee.sub_marker(str(env.get("lane") or ""), env.get("block") or "")


def _carrier_envs(text: Any,
                  delivered: Dict[Tuple[str, str], Dict[str, Any]]
                  ) -> List[Dict[str, Any]]:
    """The delivered envs a carrier ACTUALLY holds, in carrier order.

    The merge basis for a carrier being replaced is the marker list inside
    THAT carrier — never the turn-wide `_DELIVERED` map, whose blocks may have
    been delivered to a different message list (v6.34.2 §A).
    """
    by_marker = {_env_marker(e): e for e in delivered.values()}
    out: List[Dict[str, Any]] = []
    for m in _carrier_markers(text):
        env = by_marker.get(m)
        if env is not None:
            out.append(env)
    return out



def _find_carrier(msgs: Any, header: str) -> Optional[int]:
    idx = None
    for i, m in enumerate(msgs or []):
        if not isinstance(m, dict):
            continue
        if header and header in str(m.get("content") or ""):
            idx = i
    return idx


# ---------------------------------------------------------------------------
# Parity (shown vs injected) — measured against the DISPLAY edge, never the
# injector's own envelope object
# ---------------------------------------------------------------------------

def _display_lane_for(emit_lane: str) -> str:
    """emit lane -> the display lane that renders it."""
    ln = str(emit_lane or "").strip().lower()
    return _DISPLAY_LANE.get(ln, ln)


def _display_blocks(envs: List[Dict[str, Any]]) -> Dict[str, List[str]]:
    """Carrier blocks grouped by DISPLAY lane, in carrier order (lists)."""
    groups: Dict[str, List[str]] = {}
    for env in envs:
        dl = _display_lane_for(str(env.get("lane") or ""))
        groups.setdefault(dl, []).append(str(env.get("block") or ""))
    return groups


def _display_groups(envs: List[Dict[str, Any]]) -> Dict[str, str]:
    """Group carrier blocks by DISPLAY lane, joined the way the display joins."""
    groups: Dict[str, List[str]] = {}
    order: List[str] = []
    for env in envs:
        dl = _display_lane_for(str(env.get("lane") or ""))
        if dl not in groups:
            groups[dl] = []
            order.append(dl)
        groups[dl].append(str(env.get("block") or ""))
    return {dl: "\n\n".join(groups[dl]) for dl in order}


def _shown_sha(display_lane: str, session_id: str) -> str:
    """sha8 of the bytes the DISPLAY edge renders for this lane (from the store).

    Reads through the `kernel/contracts/ports.py::ShownSha` port wired by the
    composition root (`gate.registration._wire_shown_sha_port`) — never
    imports gate (r8 E16) — so a display-side byte flip makes parity 0
    measurable. No port wired -> "" (fail-open).
    """
    port = _SHOWN_SHA
    if port is None:
        return ""
    try:
        from ... import pre_render as _pr

        rec = _pr.read_lane_material(str(session_id or ""),
                                     str(display_lane or "")) or {}
        if not isinstance(rec, dict) or not rec:
            return ""
        # v6.34.2 §B: the display shows the DELIVERED (post-cap) blocks the
        # carrier actually carried when the injector recorded them this turn.
        blocks = [str(b) for b in (_pr.shown_blocks(str(session_id or ""),
                                                   str(display_lane or "")) or [])
                  if str(b or "").strip()]
        if not blocks:
            blocks = [str(b) for b in (rec.get("blocks") or [])
                      if str(b or "").strip()]
        material = str(rec.get("text") or "")
        if not blocks:
            blocks = [material] if material.strip() else []
        if not blocks:
            return ""
        shown = port(str(display_lane or ""), material,
                     str(session_id or ""), blocks=blocks)
        return _ee.sha8(shown) if str(shown or "") else ""
    except Exception:  # noqa: BLE001 — parity never breaks delivery
        return ""


def _inject(request: Any, session_id: str, *, turn_id: int, seam: str,
            log: Any, blocks: Optional[List[Tuple[str, str]]] = None,
            source: str = "") -> int:
    if not isinstance(request, dict):
        return 0
    msgs = request.get("messages")
    if not isinstance(msgs, list):
        return 0
    sid = str(session_id or "")
    if not sid:
        return 0
    if not enabled():
        _emit(log, "unified_inject_skipped", reason="disabled",
              session_id=sid, seam=seam)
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
    if blocks is not None:
        # M01B-15 POST-ENRICH (v6.34.12 D3): the carrier is built from the
        # caller's blocks through the SAME `_build_envs` path — one text
        # function, two transport sites. `recs` stays empty (no store read).
        recs: List[Dict[str, Any]] = []
        fresh_envs = _build_envs_from_blocks(blocks, sid, t, log)
    else:
        recs = collect(sid, t, request, log)
        fresh_envs = _build_envs(recs, sid, t, log)
    # M03-07 (§15 D7): delivery.provenance carries the seam join key; §7 V2:
    # every demotion writes one named emit_schema_violation row per label.
    for _e in fresh_envs:
        try:
            _e.setdefault("provenance", {})["seam"] = str(seam or "")
            _dl = _e.get("delivery") or {}
            for _v in (_dl.get("violations") or []):
                _lab = str(_v).split(":", 1)[1] if ":" in str(_v) else str(_v)
                _emit(log, "emit_schema_violation",
                      lane=str(_e.get("lane") or ""), label=_lab,
                      seam=str(seam or ""), turn_id=t,
                      session_id=sid)
        except Exception:  # noqa: BLE001 — a row never costs delivery
            pass
    delivered = _DELIVERED.setdefault((sid, t), {})
    new_envs = [e for e in fresh_envs if _env_key(e) not in delivered]
    carrier_idx = _find_carrier(msgs, header)
    if carrier_idx is None and not new_envs:
        # Decision (v6.34.1 C3): with no NEW block, the per-turn dedupe
        # suppresses re-injection into a rebuilt message list — a block
        # delivered this turn is never injected twice.
        if delivered:
            _emit(log, "unified_inject_skipped", reason="already_delivered",
                  session_id=sid, seam=seam, turn_id=t)
        return 0
    if carrier_idx is not None:
        # MERGE (never rebuild) on what the carrier BEING REPLACED actually
        # holds: its own `◇lane:` markers resolved back to the delivered envs,
        # plus the newly collected blocks (v6.34.2 §A). Never the whole turn
        # map — a block delivered to an EARLIER message list is not in this
        # carrier, so it must not be re-delivered by merging it back in.
        carried = _carrier_envs(msgs[carrier_idx].get("content"), delivered)
        merged = carried + [e for e in new_envs
                            if _env_marker(e) not in
                            {_env_marker(c) for c in carried}]
    else:
        # a list that carries no carrier gets only the UNDELIVERED blocks
        merged = list(new_envs)
    # Declared lane order, and inside a lane the STORE order (the order the
    # display edge renders from) — so a merged carrier and the display
    # section agree byte for byte (v6.34.2 §B).
    order = {ln: i for i, ln in enumerate(_ee.lane_order())}
    store_pos = {_env_key(e): i for i, e in enumerate(fresh_envs)}
    carried_pos = {_env_marker(e): i for i, e in enumerate(merged)}
    merged.sort(key=lambda r: (
        order.get(str(r.get("lane") or ""), len(order)),
        0 if _env_key(r) in store_pos else 1,
        store_pos.get(_env_key(r), carried_pos.get(_env_marker(r), 0))))
    # M04B-03 (owner ask 2026-12-31): ONE carrier never carries the SAME
    # reading block twice. `_build_envs` dedupes on (lane, sha8) only, so a
    # decision-lane record collected under two emit lanes (decision + midturn,
    # the trigger-dependent `_emit_lane_for` split) put the same block bytes in
    # the carrier twice: 67 of 1268 unified_inject_assembled rows in the
    # 2026-12-29..31 window carried a repeated block sha
    # (block_shas=['c2a590a2','89ee85c7','c2a590a2','81d02dc8']). Dedupe by
    # block sha8 across lanes; the first in declared lane order keeps its label.
    _dedup: List[Dict[str, Any]] = []
    _seen_block_sha: set = set()
    for _e in merged:
        _bs = _ee.sha8(str(_e.get("block") or ""))
        if _bs and _bs in _seen_block_sha:
            _emit(log, "emit_inject_duplicate_block_dropped",
                  sha8=_bs, lane=str(_e.get("lane") or ""),
                  turn_id=t, call_ordinal=ordinal)
            continue
        _seen_block_sha.add(_bs)
        _dedup.append(_e)
    merged = _dedup
    if not merged:
        return 0
    final_envs = _apply_cap(merged, max_chars(), log)
    if not final_envs:
        return 0
    carrier = _carrier_text(final_envs)
    stamped = _fr.mark_platform_rule(rule_id, carrier)
    carrier_sha = _sha(stamped)
    # Nothing may leave a carrier silently: row any sub-block the existing
    # carrier carried and this write does not.
    if carrier_idx is not None:
        _old = _carrier_markers(msgs[carrier_idx].get("content"))
        _new = {_ee.sub_marker(str(e.get("lane") or ""), e.get("block") or "")
                for e in final_envs}
        for _m in _old:
            if _m not in _new:
                _emit(log, "emit_inject_block_dropped", marker=_m,
                      turn_id=t, call_ordinal=ordinal)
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
    with _LOCK:
        _LATCH[latch_key] = carrier_sha
        _bound(_LATCH)
    # Record delivered per BLOCK (post-cap envs, key stays the built block's).
    # The map is the TURN's record of what left a carrier (v6.34.2 §A): it is
    # never pruned to the live carrier's keys — a block delivered earlier in
    # the turn stays delivered, so a later seam cannot re-collect it as new.
    for e in final_envs:
        delivered[_env_key(e)] = e
    _bound(_DELIVERED)
    # Audit: note the raw block for the display edge and spend the verdict ONLY
    # now that a carrier carrying the audit block has landed.
    audit_envs = [e for e in final_envs if str(e.get("lane") or "") == "audit"]
    if audit_envs:
        try:
            from ... import pre_render as _pr

            for r in recs:
                if str(r.get("lane") or "") != "audit":
                    continue
                for b in (r.get("blocks") or []):
                    _pr.note_lane_material(sid, "audit", str(b or ""),
                                           trigger=str(r.get("trigger") or ""),
                                           kind="anticipate")
        except Exception:  # noqa: BLE001 — a display note never breaks delivery
            pass
        _new_keys = {_env_key(e) for e in new_envs}
        if any(_env_key(e) in _new_keys for e in audit_envs):
            _verdicts = [str(r.get("verdict") or "") for r in recs
                         if str(r.get("lane") or "") == "audit"
                         and str(r.get("verdict") or "")]
            if _verdicts:
                try:
                    from ... import completion_audit as _ca

                    if str(_ca.peek_verdict(sid) or "") == _verdicts[0]:
                        _ca.consume_verdict(sid)
                except Exception:  # noqa: BLE001
                    pass
    # M01B-20 (v6.34.13): a lane delivered through the `blocks=` path can have
    # no earlier material writer — the frontier POST block has none, so the
    # display edge answered `reason=no_material`, `_shown_sha` returned '' and
    # `emit_parity` stayed 0 with the block sitting in the carrier. Note the
    # delivered block for every display lane with NO record yet this turn; a
    # lane that already noted material (PRE render for uncensored, the audit
    # stash) keeps its own bytes and accumulates nothing here. Runs BEFORE
    # `note_shown_blocks`, which then pins the post-cap bytes as shown.
    try:
        from ... import pre_render as _pr

        for e in final_envs:
            _dl = _display_lane_for(str(e.get("lane") or ""))
            if not _dl or _pr.read_lane_material(sid, _dl):
                continue
            _pr.note_lane_material(sid, _dl, str(e.get("block") or ""),
                                   trigger=str(e.get("trigger") or ""),
                                   kind=str(e.get("kind") or ""))
    except Exception:  # noqa: BLE001 — a display note never breaks delivery
        pass
    # §B (v6.34.2): the display edge shows what the MODEL was handed — the
    # post-cap delivered bytes, in carrier order. Written to the lane-material
    # store's `shown_blocks` view so the display picker and `emit_parity` read
    # the same bytes (a cap-trimmed block can no longer be shown untrimmed).
    try:
        from ... import pre_render as _pr

        for _dl, _blocks in _display_blocks(final_envs).items():
            _pr.note_shown_blocks(sid, _dl, _blocks)
    except Exception:  # noqa: BLE001 — a display note never breaks delivery
        pass
    lanes = [str(e.get("lane") or "") for e in final_envs]
    block_shas = [str((e.get("provenance") or {}).get("sha8") or "")
                  for e in final_envs]
    # C6: ONE sha convention on both rows (16 hex of sha256(stamped)).
    _emit(log, "unified_inject_assembled", session=sid, turn_id=t,
          call_ordinal=ordinal, lanes=lanes, block_shas=block_shas,
          carrier_sha=carrier_sha[:16], chars=len(carrier),
          replaced=int(replaced))
    _dl_row = dict(call_ordinal=ordinal,
                   msg_index=msg_index, role="system", rule_id=rule_id,
                   carrier_sha=carrier_sha[:16], session_id=sid)
    if str(source or ""):
        _dl_row["source"] = str(source)
    _emit(log, "unified_inject_delivered", **_dl_row)
    per_lane: Dict[str, List[str]] = {}
    per_lane_chars: Dict[str, int] = {}
    for e in final_envs:
        ln = str(e.get("lane") or "")
        per_lane.setdefault(ln, []).append(
            str((e.get("provenance") or {}).get("sha8") or ""))
        per_lane_chars[ln] = per_lane_chars.get(ln, 0) + len(
            str(e.get("block") or ""))
    for ln, shas in per_lane.items():
        _emit(log, "lane_block_count", call_ordinal=ordinal, lane=ln,
              blocks=len(shas), block_shas=shas, chars=per_lane_chars[ln])
    # v6.34.5 G3c / MX-E (v6.34.10 D8): ONE schema row + ONE MX1 capture row per
    # block that landed in the carrier — the shared `emit_block_row` the POST
    # stash points call too, so every seam row has one shape (fields/ok from
    # the block's compose lane, sha8 = emit_envelope.sha8(block), trigger/len).
    for _e_s in final_envs:
        emit_block_row(log, sid, _e_s.get("lane") or "",
                       _e_s.get("block") or "", seam=seam,
                       trigger=str(_e_s.get("trigger") or ""),
                       turn_id=t, call_ordinal=ordinal, source=str(source or ""))
    if "frontier" in per_lane:
        # C5: actual-delivery row (the note-time row is `..._noted`).
        _emit(log, "frontier_advisory_injected", call_ordinal=ordinal,
              lane="frontier", blocks=len(per_lane["frontier"]),
              chars=per_lane_chars.get("frontier", 0), session_id=sid)
    for disp_lane, injected in _display_groups(final_envs).items():
        inject_sha = _ee.sha8(injected)
        shown_sha = _shown_sha(disp_lane, sid)
        _emit(log, "emit_parity", turn_id=t, lane=disp_lane,
              inject_sha=inject_sha, shown_sha=shown_sha,
              equal=int(bool(shown_sha) and inject_sha == shown_sha))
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
        delivered = _DELIVERED.get((sid, t)) or {}
        ordinal = current_call_ordinal(sid, t)
        try:
            from ... import pre_render as _pr
        except Exception:  # noqa: BLE001
            return 0
        for store_lane in _store_lanes(sid):
            rec = _pr.read_lane_material(sid, store_lane, turn_bound=False) or {}
            if not isinstance(rec, dict) or int(rec.get("turn") or 0) != t:
                continue
            trigger = str(rec.get("trigger") or "")
            emit_lane = _emit_lane_for(store_lane, trigger)
            for b in (rec.get("blocks") or []):
                raw = str(b or "")
                if not raw.strip():
                    continue
                try:
                    blk = _ee.compose_blocks(emit_lane, [raw])
                except Exception:  # noqa: BLE001
                    blk = raw
                if not str(blk or "").strip():
                    continue
                key = (emit_lane.strip().lower(), _ee.sha8(blk))
                if key in delivered:
                    continue
                n += 1
                _emit(log, "late_emit", lane=emit_lane, reason="no_later_call",
                      call_ordinal=ordinal, session_id=sid)
    except Exception:  # noqa: BLE001 — never breaks a turn close
        return n
    return n
