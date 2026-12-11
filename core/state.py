"""Shared mutable state for the uncensored-router plugin.

Spec §6.1 + §6.2. Two pieces of cross-hook state:

1. _PENDING — pre-router stashes the original user message after a successful
   Venice call so the post-router (transform_llm_output) can recover it;
   that hook receives neither the user message nor conversation history.
   Entries: {(session_id, model): original_user_message, rendered_hash, created_at}.
   TTL enforced at pop time; hard cap 32 entries via deque.popleft().

2. _LOOP_FIRED — loop guard keyed on (session_id, model, last_user_msg_hash).
   turn_id is NOT passed to transform_llm_output (Architect review correction),
   so we key on the user-message hash the pre-router stashes at fire time.
   Entries expire after 60s; dict capped at 256 keys (oldest evicted).

Thread safety: all access under locks. Pre-router and post-router hooks are
called sequentially in one Hermes turn loop today, but the lock guards future
concurrency (spec §6.1).
"""
from __future__ import annotations

import hashlib
import threading
import time
from collections import deque
from typing import Any, Deque, Dict, List, Optional, Tuple

PendingKey = Tuple[str, str]
LoopGuardKey = Tuple[str, str, str]

_PENDING_LOCK = threading.Lock()
_PENDING: Deque[Tuple[PendingKey, Dict]] = deque()
PENDING_MAX = 32
PENDING_TTL_SECONDS = 120.0  # v3.8.5: stash is turn-scoped; 120s covers any same-turn audit gate check

_LOOP_GUARD_LOCK = threading.Lock()
_LOOP_FIRED: Dict[LoopGuardKey, float] = {}
LOOP_FIRED_MAX = 256
LOOP_FIRED_TTL_SECONDS = 60.0

_LAST_USER_MSG_LOCK = threading.Lock()
_LAST_USER_MSG: Dict[str, str] = {}  # session_id -> sha256(original_user_message)


def hash_text(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8", errors="replace")).hexdigest()


# ---------------------------------------------------------------------------
# Pending routes (pre-router -> post-router handoff)
# ---------------------------------------------------------------------------


def stash_pending(session_id: str, model: str, original_user_message: str, rendered_content: str) -> None:
    """Pre-router: stash the original user message after a successful Venice call."""
    with _PENDING_LOCK:
        key = (session_id or "", model or "")
        _PENDING.append((key, {
            "original_user_message": original_user_message or "",
            "rendered_content_hash": hash_text(rendered_content),
            "message_hash": hash_text(original_user_message or ""),
            "created_at": time.time(),
        }))
        while len(_PENDING) > PENDING_MAX:
            _PENDING.popleft()


def has_pending_render(session_id: str) -> bool:
    """v3.8.5: peek (non-consuming) whether an uncensored render delivered for
    this session within the stash TTL. Used by the POST audit gate to skip
    auditing turns whose response IS an uncensored render. Read-only — does
    not consume the stash (the render seam itself consumes it)."""
    with _PENDING_LOCK:
        now = time.time()
        for entry_key, entry in reversed(_PENDING):
            if entry_key[0] == (session_id or ""):
                if entry.get("created_at", 0) >= now - PENDING_TTL_SECONDS:
                    return True
                break
        return False


def pop_pending(session_id: str, model: str, ttl_seconds: float,
                message_hash: Optional[str] = None) -> Optional[str]:
    """Post-router: return the most recent fresh original_user_message for this
    (session_id, model), consuming it. None if absent or stale.

    When message_hash is given, only entries whose stashed message_hash matches
    are eligible — this scopes consumption to the current turn and kills the
    cross-turn stale-stash replacement risk (Rev audit blocker B3): a benign
    turn-2 refusal-FP can no longer pop turn-1's leftover contested stash,
    because turn-2's guard hash differs from turn-1's stashed message hash."""
    with _PENDING_LOCK:
        now = time.time()
        cutoff = now - ttl_seconds
        for i in range(len(_PENDING) - 1, -1, -1):
            entry_key, entry = _PENDING[i]
            if entry_key == (session_id or "", model or ""):
                if message_hash is not None and entry.get("message_hash") != message_hash:
                    continue  # different turn's stash — leave it (TTL will reap)
                if entry["created_at"] >= cutoff:
                    del _PENDING[i]
                    return entry["original_user_message"]
                # Stale: drop it and keep looking for a fresher one.
                del _PENDING[i]
        return None


# ---------------------------------------------------------------------------
# Loop guard — (session_id, model, last_user_msg_hash) keying
# ---------------------------------------------------------------------------


def loop_guard_key(session_id: str, model: str, last_user_msg_hash: str) -> LoopGuardKey:
    return (session_id or "", model or "", last_user_msg_hash or "")


def loop_guard_already_fired(key: LoopGuardKey) -> bool:
    with _LOOP_GUARD_LOCK:
        fired_at = _LOOP_FIRED.get(key)
        if fired_at is None:
            return False
        if time.time() - fired_at > LOOP_FIRED_TTL_SECONDS:
            del _LOOP_FIRED[key]
            return False
        return True


def loop_guard_mark_fired(key: LoopGuardKey) -> None:
    with _LOOP_GUARD_LOCK:
        _LOOP_FIRED[key] = time.time()
        while len(_LOOP_FIRED) > LOOP_FIRED_MAX:
            oldest_key = min(_LOOP_FIRED, key=_LOOP_FIRED.get)
            del _LOOP_FIRED[oldest_key]


# ---------------------------------------------------------------------------
# Last-user-message hash + last-seen cache (pre-router records, post-router
# consumes; the last-seen cache backs the unconditional-POST fallback)
# ---------------------------------------------------------------------------

_LAST_SEEN_LOCK = threading.Lock()
_LAST_SEEN: Dict[str, str] = {}  # session_id -> last raw user message text
_LAST_SEEN_MAX = 256


def set_last_user_msg_hash(session_id: str, msg_hash: str) -> None:
    with _LAST_USER_MSG_LOCK:
        if session_id:
            _LAST_USER_MSG[session_id] = msg_hash or ""


def get_last_user_msg_hash(session_id: str) -> str:
    """Non-destructive read. The hash must stay stable across the whole turn
    so the loop-guard key is identical on every transform_llm_output
    invocation for that turn (consuming it would change the key between the
    already_fired check and the mark_fired write, defeating the guard)."""
    with _LAST_USER_MSG_LOCK:
        return _LAST_USER_MSG.get(session_id or "", "")


def record_last_seen(session_id: str, content: str) -> None:
    """Middleware records EVERY user message (before classification) so the
    POST router can recover it even on turns where PRE didn't route."""
    with _LAST_SEEN_LOCK:
        if session_id:
            _LAST_SEEN[session_id] = content or ""
            while len(_LAST_SEEN) > _LAST_SEEN_MAX:
                _LAST_SEEN.pop(next(iter(_LAST_SEEN)))
    try:
        # §2.7 seam liveness probe is judged at the first TURN END
        # (orchestration.on_transform_llm_output), not here: this call site runs inside the
        # first turn's request path, so judging there indicted every end-of-turn seam before
        # it could fire (M45-16).
        pass
    except Exception:  # noqa: BLE001 — the probe never breaks state
        pass


def get_last_seen(session_id: str) -> Optional[str]:
    with _LAST_SEEN_LOCK:
        return _LAST_SEEN.get(session_id or "")


def get_last_seen_hash(session_id: str) -> str:
    msg = get_last_seen(session_id)
    return hash_text(msg) if msg else ""


def turn_key_for(session_id: str, user_text: str, model: str = "") -> str:
    """v3.3.0 (F2 turn_key dedupe): stable per-TURN key so a multi-provider-call
    turn counts ONE struggle signal regardless of how many times dispatch
    re-runs on the same ingress text. Same (session, user_text, model) inputs
    as task_id_for — the task unit is the user ask, so a re-fire of the same
    ask inside one turn hashes identically and dedupes; a genuinely new turn
    (new user text) hashes differently. Never raises."""
    try:
        return "turn:" + hash_text((session_id or "") + "\x00" + (user_text or "").strip()[:4000] + "\x00" + (model or ""))[:24]
    except Exception:  # noqa: BLE001
        return ""


# ---------------------------------------------------------------------------
# Test helpers
# ---------------------------------------------------------------------------


def clear() -> None:
    """Reset all state (tests only)."""
    with _PENDING_LOCK:
        _PENDING.clear()
    with _LOOP_GUARD_LOCK:
        _LOOP_FIRED.clear()
    with _LAST_USER_MSG_LOCK:
        _LAST_USER_MSG.clear()
    with _LAST_SEEN_LOCK:
        _LAST_SEEN.clear()
    # Router-tuning 2026-09-09: per-session gated-consult state
    with _SESSION_STATE_LOCK:
        _SESSION_STATE.clear()
    with _TURN_COUNTER_LOCK:
        _TURN_COUNTERS.clear()
    with _SCOPE_STAMP_LOCK:
        _SCOPE_STAMP.clear()


# ---------------------------------------------------------------------------
# Router tuning (2026-09-09, Goran-approved dispatch): per-session state for
# frequency gating — PRE cooldown timestamps + POST audit substantive-turn
# counters. In-process, fail-open everywhere (missing/unreadable state =>
# consult/audit fires = current behavior).
# ---------------------------------------------------------------------------

_SESSION_STATE_LOCK = threading.Lock()
_SESSION_STATE: Dict[str, Dict[str, Any]] = {}  # session_id -> {"last_staged_ts": float, ...}
_SESSION_STATE_MAX = 512

_TURN_COUNTER_LOCK = threading.Lock()
_TURN_COUNTERS: Dict[str, int] = {}  # session_id -> substantive-turn count


def _session_state(session_id: str) -> Dict[str, Any]:
    """Get-or-create the per-session state dict. Never raises."""
    try:
        sid = session_id or ""
        with _SESSION_STATE_LOCK:
            entry = _SESSION_STATE.get(sid)
            if entry is None:
                entry = {}
                _SESSION_STATE[sid] = entry
                # bounded: drop oldest beyond cap
                if len(_SESSION_STATE) > _SESSION_STATE_MAX:
                    for k in list(_SESSION_STATE)[: len(_SESSION_STATE) - _SESSION_STATE_MAX]:
                        _SESSION_STATE.pop(k, None)
            return entry
    except Exception:  # noqa: BLE001
        return {}


def record_staged_consult(session_id: str, ts: Optional[float] = None,
                          task_id: str = "") -> None:
    """Record when a real staged PRE consult last fired for this session.
    Never raises. No-op when state is unusable (fail-open => consult fires)."""
    try:
        entry = _session_state(session_id)
        entry["last_staged_ts"] = float(ts if ts is not None else time.time())
        entry["last_staged_task_id"] = str(task_id or "")
    except Exception:  # noqa: BLE001
        pass


# Goran 2026-09-10 deep-consult finding (PRE+POST latency stacking): a single
# turn must never incur BOTH a PRE frontier consult AND a POST completion
# audit. Per-turn mutual-exclusion flags (in-memory; a gateway restart
# naturally clears them — the worst case is one stacked turn, not a leak).
_PRE_FIRED_TURN: Dict[str, float] = {}
_POST_AUDITED_TURN: Dict[str, float] = {}
_TURN_FLAG_TTL = 600.0
_TURN_FLAG_LOCK = threading.Lock()


def _prune_turn_flags(now: float) -> None:
    for store in (_PRE_FIRED_TURN, _POST_AUDITED_TURN):
        stale = [k for k, ts in store.items() if now - ts > _TURN_FLAG_TTL]
        for k in stale:
            store.pop(k, None)


def mark_pre_fired(session_id: str, turn_n: int = 0) -> None:
    try:
        now = time.time()
        with _TURN_FLAG_LOCK:
            _prune_turn_flags(now)
            _PRE_FIRED_TURN[session_id or ""] = (now, int(turn_n))
    except Exception:  # noqa: BLE001
        pass


def pre_fired_this_turn(session_id: str, current_turn: Optional[int] = None,
                        window_s: float = 120.0) -> bool:
    """True when a PRE consult staged for this session and the POST gate is
    evaluating the SAME substantive turn (mutual exclusion, one frontier call
    per turn). When `current_turn` is provided, a PRE flag from an EARLIER
    turn no longer excludes — its exclusion right expired with that turn.
    Falls back to the time window when the counter is unavailable."""
    try:
        now = time.time()
        with _TURN_FLAG_LOCK:
            entry = _PRE_FIRED_TURN.get(session_id or "")
        if not entry:
            return False
        ts = entry[0] if isinstance(entry, tuple) else entry
        if now - ts > window_s:
            return False
        if current_turn is not None and isinstance(entry, tuple):
            return int(entry[1]) >= int(current_turn)
        return True
    except Exception:  # noqa: BLE001
        return False


def mark_post_audited(session_id: str) -> None:
    try:
        now = time.time()
        with _TURN_FLAG_LOCK:
            _prune_turn_flags(now)
            _POST_AUDITED_TURN[session_id or ""] = now
    except Exception:  # noqa: BLE001
        pass


# R34-19 (Goran-direct, PRE->POST pairing): the PRE orientation advisory is
# the thing the POST confirmation answers. The record exists ONLY when the
# PRE consult actually produced text (cap-blocked / failed / never staged =>
# no record => the POST falls back to its own gate and logs no_pre). One
# record per session, overwritten by a newer PRE, consumed by the paired
# POST — that is the hard cap: one PRE, one paired POST per turn.
_PRE_ADVISORY: Dict[str, dict] = {}
_PRE_ADVISORY_TTL = 300.0


def _ask_sig(ask: str) -> str:
    """Normalized ask fingerprint: binds a PRE record to the turn that
    produced it, so a POST for a DIFFERENT ask never consumes it."""
    try:
        import hashlib

        norm = " ".join(str(ask or "").split())[:4000]
        return hashlib.sha1(norm.encode("utf-8", "ignore")).hexdigest()
    except Exception:  # noqa: BLE001
        return ""


def mark_pre_advisory(session_id: str, trigger: str, text: str,
                      turn_n: int = 0, cap: int = 2400,
                      ask: str = "") -> Optional[dict]:
    """Record the PRE advisory for the turn so its POST confirmation can
    answer it. `text` is bounded by `cap` (the caller reuses the audit
    payload cap — never an unbounded injection). Never raises; returns the
    stored record (or None when there is nothing to store)."""
    try:
        body = str(text or "").strip()
        # No session id => no turn identity => nothing to pair. Storing under
        # a falsy key makes every anonymous turn collide into one record and
        # hands a later POST a PRE it never had (observed as suite-wide
        # order-dependent failures). The truthful outcome is no record, so
        # the POST falls back to its own gate and logs paired=False no_pre.
        if not body or not (session_id or "").strip():
            return None
        rec = {"ts": time.time(), "trigger": str(trigger or "")[:80],
               "text": body[:max(200, int(cap or 2400))],
               "turn": int(turn_n or 0), "ask_sig": _ask_sig(ask),
               # The ask text itself, bounded: the POST seam frequently has no
               # ask available (context lacks user_message, last-seen empty), and
               # without the text the confirmation silently gave up.
               "ask": str(ask or "")[:2000]}
        with _TURN_FLAG_LOCK:
            _PRE_ADVISORY[session_id or ""] = rec
        return rec
    except Exception:  # noqa: BLE001
        return None


def pre_advisory(session_id: str, window_s: float = _PRE_ADVISORY_TTL,
                 ask: Optional[str] = None) -> Optional[dict]:
    """The PRE advisory awaiting its POST confirmation, or None. Read-only
    (the paired POST clears it after it fires — hard cap one POST). When
    `ask` is given, a record taken for a DIFFERENT ask is not a pairing."""
    try:
        now = time.time()
        with _TURN_FLAG_LOCK:
            rec = _PRE_ADVISORY.get(session_id or "")
        if not rec:
            return None
        if now - float(rec.get("ts") or 0) > window_s:
            clear_pre_advisory(session_id)
            return None
        if ask is not None and rec.get("ask_sig") and _ask_sig(ask) != rec["ask_sig"]:
            return None
        return rec
    except Exception:  # noqa: BLE001
        return None


def clear_pre_advisory(session_id: str) -> None:
    """Consume the pairing record (called once the paired POST fires)."""
    try:
        with _TURN_FLAG_LOCK:
            _PRE_ADVISORY.pop(session_id or "", None)
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------------------
# M41-02 (§C S3): the PRE DOMAIN GATE verdict — the shared per-session turn
# record the POST seam reads instead of re-classifying.
#
# Same contract as _PRE_ADVISORY above (one record per session, ask-sig bound,
# turn bound, TTL'd, overwritten by the newer PRE) because the failure mode is
# the same: a verdict that cannot be proved to belong to THIS turn is not a
# verdict. NOT core/canonical.py — that is a delivered-text ledger, and a PRE
# verdict is not a delivered event; writing it there would break
# `persisted == delivered`.
#
# Two states are written deliberately:
#   pending  — start() armed the gate for this ask, the worker has not landed.
#              POST reads it as `abstain` (a missing verdict is a FAILURE, never
#              "safe"), which is what makes "zero added latency" and "abstain is
#              never safe" the same decision.
#   final    — flagged | not_flagged | abstain.
_PRE_DOMAIN: Dict[str, dict] = {}
_PRE_DOMAIN_TTL = 900.0     # one turn; a gateway-killed turn expires, never lingers


def mark_pre_domain(session_id: str, ask: str = "", *, lane: str = "",
                    question: str = "", gate: str = "", domain: str = "",
                    criterion: Optional[dict] = None, reason: str = "",
                    cause: str = "", latency_ms: int = 0,
                    state: str = "") -> Optional[dict]:
    """Record the PRE domain-gate verdict for this turn. Never raises; returns
    the stored record, or None when there is no turn identity to bind it to."""
    try:
        sid = str(session_id or "").strip()
        if not sid:
            return None
        rec = {
            "ts": time.time(),
            "ask_sig": _ask_sig(ask),
            # Bounded ask text: the POST seam often has no user_message in
            # context, and a record POST cannot tie to its own turn is dead.
            "ask": str(ask or "")[:2000],
            "turn": int(current_turn_id(sid)),
            "lane": str(lane or "")[:40],
            "question": str(question or "")[:60],
            "gate": str(gate or "")[:20],
            "state": str(state or gate or "")[:20],
            "domain": str(domain or "")[:40],
            "reason": str(reason or "")[:60],
            # M49-02: WHY the aux call returned nothing (cap | breaker |
            # no_client | empty_content | http_<status> | ...). Empty when the
            # gate answered. Separation from `reason` keeps the outcome token
            # (`aux_none`) stable for every existing reader.
            "cause": str(cause or "")[:40],
            "criterion": dict(criterion) if isinstance(criterion, dict) else {},
            "latency_ms": int(latency_ms or 0),
        }
        with _TURN_FLAG_LOCK:
            if len(_PRE_DOMAIN) >= 512:
                _PRE_DOMAIN.clear()
            _PRE_DOMAIN[sid] = rec
        return dict(rec)
    except Exception:  # noqa: BLE001 — the handoff never breaks a turn
        return None


def pre_domain(session_id: str, window_s: float = _PRE_DOMAIN_TTL,
               ask: Optional[str] = None) -> Optional[dict]:
    """The PRE domain-gate record for this session, or None (expired/absent).

    Read-only. `ask`, when given, must match the recorded ask fingerprint: a
    verdict taken for a different ask is never a verdict for this turn.
    """
    try:
        now = time.time()
        with _TURN_FLAG_LOCK:
            rec = _PRE_DOMAIN.get(session_id or "")
            rec = dict(rec) if rec else None
        if not rec:
            return None
        if now - float(rec.get("ts") or 0) > float(window_s):
            clear_pre_domain(session_id)
            return None
        if ask is not None and rec.get("ask_sig") and _ask_sig(ask) != rec["ask_sig"]:
            return None
        return rec
    except Exception:  # noqa: BLE001
        return None


def clear_pre_domain(session_id: Optional[str] = None) -> None:
    """Drop one session's gate record (or all of them when None). Test/recovery
    hook; the POST seam does NOT clear it (a turn may be read more than once)."""
    try:
        with _TURN_FLAG_LOCK:
            if session_id is None:
                _PRE_DOMAIN.clear()
            else:
                _PRE_DOMAIN.pop(session_id or "", None)
    except Exception:  # noqa: BLE001
        pass



def last_staged_consult(session_id: str) -> Tuple[Optional[float], str]:
    """(timestamp, task_id) of the last staged PRE consult for this session.
    (None, "") also on missing/unreadable state (fail-open)."""
    try:
        entry = _session_state(session_id)
        ts = entry.get("last_staged_ts")
        return ((float(ts) if ts is not None else None),
                str(entry.get("last_staged_task_id") or ""))
    except Exception:  # noqa: BLE001
        return None, ""


def bump_substantive_turn(session_id: str) -> int:
    """Increment + return the substantive-turn counter for this session.
    Never raises; 0 on any problem (fail-open)."""
    try:
        sid = session_id or ""
        with _TURN_COUNTER_LOCK:
            _TURN_COUNTERS[sid] = _TURN_COUNTERS.get(sid, 0) + 1
            return _TURN_COUNTERS[sid]
    except Exception:  # noqa: BLE001
        return 0


def reset_substantive_turn(session_id: str) -> None:
    """Reset the substantive-turn counter (Goran 2026-09-10: 'signal between
    frontier consults' — a PRE consult marks a task boundary, so the every-N
    audit cadence restarts from the consult, not from stale absolute turns).
    Never raises."""
    try:
        sid = session_id or ""
        with _TURN_COUNTER_LOCK:
            _TURN_COUNTERS.pop(sid, None)
    except Exception:  # noqa: BLE001
        pass


def substantive_turn_count(session_id: str) -> int:
    """Current substantive-turn counter (no increment). Never raises."""
    try:
        return int(_TURN_COUNTERS.get(session_id or "", 0))
    except Exception:
        return 0


# ---------------------------------------------------------------------------
# Turn identity (leg 7b — mid-turn declared claims must bind the WHOLE turn)
# ---------------------------------------------------------------------------
# A multi-provider-call turn re-fires on_llm_request once per provider call;
# mid-turn passes can carry rotated content (tool results appended) and may
# or may not include tool-role messages. Turn identity must therefore be a
# SESSION-SCOPED COUNTER advanced only on a genuinely NEW user turn — NOT a
# content hash. Key continuity (Goran directive, leg 7b): router_tools and
# route_gate share THIS identity (session_id + turn counter), so a claim
# registered mid-turn via the request_routing tool binds every later
# PRE/POST pass of the same turn.
#
# New-turn detection: a pass WITHOUT tool-role messages whose last-user
# hash differs from the recorded one is a new turn; everything else
# (tool-loop continuations, re-fires of the same ask) keeps the counter.

_TURN_ID_LOCK = threading.Lock()
_TURN_ID: Dict[str, List] = {}  # sid -> [counter:int, last_hash:str, incarnation:int]
_TURN_ID_MAX = 512

# M47-11 (F1): INCARNATION. The turn ordinal is per-session and this map is
# FIFO-bounded, so an evicted session that returns used to be recreated at
# counter 1 and re-mint the IDENTICAL scope string `s:<sid>|t:1` — while the
# counter store (`consult_budget.MAX_SCOPES = 4096`) still held that key. A
# brand-new ask then inherited a previous ask's model turns: wrong-allow on the
# POST floor, or a spent slot refused as another task's. Every entry CREATED
# below burns the next value of this process-monotonic sequence; reuse keeps
# its incarnation, so one turn is still one scope and a recreated entry stamps
# a scope id no earlier turn can ever own again.
_TURN_INC_SEQ = 0


def _turn_entry_locked(session_id: str) -> List:
    """Fetch (or CREATE, with a fresh incarnation) the session's turn entry.

    Caller holds `_TURN_ID_LOCK`. Creation is the ONLY place an incarnation is
    burned; a reused entry keeps the one it was created with.
    """
    global _TURN_INC_SEQ
    sid = session_id or ""
    entry = _TURN_ID.get(sid)
    if entry is None:
        _TURN_INC_SEQ += 1
        entry = [1, "", _TURN_INC_SEQ]
        _TURN_ID[sid] = entry
        while len(_TURN_ID) > _TURN_ID_MAX:
            _TURN_ID.pop(next(iter(_TURN_ID)))
    return entry


def turn_incarnation(session_id: str) -> int:
    """Process-monotonic incarnation of the session's turn entry.

    Never reused inside one process: a session whose entry was evicted and
    recreated gets a new value, which is what makes its scope ids non-reusable.
    Fail-open: 0 when unavailable. Never raises.
    """
    try:
        with _TURN_ID_LOCK:
            return int(_turn_entry_locked(session_id)[2])
    except Exception:  # noqa: BLE001 — identity is best-effort
        return 0


def current_turn_id(session_id: str) -> int:
    """Current turn identity counter for the session (no mutation).
    Fail-open: 0 when unavailable. Never raises."""
    try:
        with _TURN_ID_LOCK:
            entry = _TURN_ID.get(session_id or "")
            return int(entry[0]) if entry else 1
    except Exception:
        return 1


def current_turn_id_or_none(session_id: str) -> Optional[int]:
    """The session's turn counter, or None when it has NO entry. Never raises.

    M58-01: `current_turn_id` answers 1 for a session it has never seen. That
    fabricated 1 is indistinguishable from a real first turn, so any key that
    binds state to "this turn" (the PRE render envelope) matched turn 1's
    record on EVERY later turn. A reader that must not confuse "unknown" with
    "turn 1" uses THIS accessor: None means unknowable, never 1.

    `current_turn_id` is deliberately untouched — other callers rely on its
    present fail-open value.
    """
    try:
        with _TURN_ID_LOCK:
            entry = _TURN_ID.get(str(session_id or ""))
            return int(entry[0]) if entry else None
    except Exception:  # noqa: BLE001 — identity is best-effort
        return None


def advance_turn_identity(session_id: str, user_hash: str,
                          is_continuation: bool = False) -> int:
    """Advance (or confirm) the session's turn identity. Called once per
    on_llm_request pass BEFORE the gate's claim phase:
      - tool-loop continuation (tool-role messages present): counter held —
        same turn, whatever the content rotation;
      - otherwise: counter advances only when the last-user hash CHANGED
        (a genuinely new user ask); a re-fire of the same ask holds.
    Returns the current turn id. Fail-open: returns 1 on any problem."""
    try:
        sid = session_id or ""
        with _TURN_ID_LOCK:
            entry = _turn_entry_locked(sid)
            if not is_continuation:
                new_hash = str(user_hash or "")
                if entry[1] and new_hash != entry[1]:
                    entry[0] = int(entry[0]) + 1
                if new_hash:
                    entry[1] = new_hash
            return int(entry[0])
    except Exception:
        return 1


# ---------------------------------------------------------------------------
# Scope stamp (M47-09 — POST consult scope identity)
# ---------------------------------------------------------------------------
# The POST seam (transform_llm_output) receives NO host turn id, so the turn
# identity minted at the llm_request seam must be readable there. The stamp is
# that bridge: one string, written in the same pass that counts the model turn,
# read by the POST gate while it closes the same turn.
#
# M47-08 ruling: the scope is a TURN identity, not an ask-text hash. The
# transformation vocabulary of the injected text belongs to the host, so any
# text identity re-opens a new shape every time the host's append format moves
# (four rounds did exactly that). One key, both the counter and the cap.

_SCOPE_STAMP_LOCK = threading.Lock()
_SCOPE_STAMP: Dict[str, str] = {}  # session_id -> scope_id of the current turn
_SCOPE_STAMP_MAX = 256


def make_scope_id(session_id: str, turn_id: Optional[int] = None) -> str:
    """Build the ONE consult scope id: `s:<session_id>|i:<inc>|t:<turn_id>`.

    `turn_id` defaults to the session's current turn identity; `inc` is the
    entry's incarnation (M47-11/F1), so the string a session mints is NEVER
    reissued, even after its `_TURN_ID` entry was evicted and recreated at
    counter 1. The id is opaque to every consumer except equality: the counter
    and the cap both key on it. Never raises.
    """
    inc = 0
    try:
        with _TURN_ID_LOCK:
            entry = _turn_entry_locked(session_id)
            inc = int(entry[2])
            n = int(entry[0] if turn_id is None else turn_id)
    except Exception:  # noqa: BLE001 — identity is best-effort
        n = 1
    return "s:%s|i:%d|t:%d" % (str(session_id or ""), inc, n)


def record_scope(session_id: str, scope_id: str) -> None:
    """Stamp `scope_id` as the session's current turn scope.

    Same shape/bounding discipline as `record_last_seen`: bounded FIFO eviction,
    never raises, and no TTL — a stale stamp is harmless because the POST edge
    that could read it belongs to the turn that wrote it, and a newer turn
    overwrites it before its own POST pass.
    """
    try:
        with _SCOPE_STAMP_LOCK:
            if session_id:
                _SCOPE_STAMP[session_id] = str(scope_id or "")
                while len(_SCOPE_STAMP) > _SCOPE_STAMP_MAX:
                    _SCOPE_STAMP.pop(next(iter(_SCOPE_STAMP)))
    except Exception:  # noqa: BLE001 — a stamp never breaks a turn
        pass


# ---------------------------------------------------------------------------
# M53-03 (R41 item 3): the RENDER BODY, carried by the turn's own scope id.
#
# `stash_pending` stores only a sha256 of the render, so POST could never obtain
# the body and `acceptance=original:render_unavailable` was structural. The body
# now travels under the same scope id the turn already mints (make_scope_id),
# read by that exact key — never a global "most recent render".
# ---------------------------------------------------------------------------
_RENDER_BY_SCOPE: Dict[str, str] = {}
_RENDER_SCOPE_MAX = 512


def note_render_for_scope(scope_id: str, render: str) -> bool:
    """Persist the render BODY under its turn scope. Never raises."""
    try:
        if not scope_id or not str(render or "").strip():
            return False
        _RENDER_BY_SCOPE[str(scope_id)] = str(render)
        while len(_RENDER_BY_SCOPE) > _RENDER_SCOPE_MAX:
            _RENDER_BY_SCOPE.pop(next(iter(_RENDER_BY_SCOPE)))
        return True
    except Exception:  # noqa: BLE001
        return False


def read_render_for_scope(scope_id: str) -> str:
    """The render recorded for EXACTLY this scope, or "" when absent.

    No fallback to another turn, another session, or the most recent row:
    absent means absent.
    """
    try:
        return str(_RENDER_BY_SCOPE.get(str(scope_id or ""), "") or "")
    except Exception:  # noqa: BLE001
        return ""


def reset_render_scopes() -> None:
    try:
        _RENDER_BY_SCOPE.clear()
    except Exception:  # noqa: BLE001
        pass


#: M53-32c: the turn's OUT-OF-BAND attestation type, per session. The attestation
#: arrives through a tool_call (`attestation_out_of_band channel=tool_call`), not
#: as a tag in the body, so the delivery edge cannot parse it from the bytes it
#: is handed. Bounded FIFO, same discipline as the scope stamp; the write and the
#: read belong to the same turn.
_ATT_TYPE: Dict[str, str] = {}
_ATT_TYPE_MAX = 512


def mark_att_type(session_id: str, att_type: str) -> None:
    """Record this turn's attested type for `session_id`. Never raises."""
    try:
        if session_id:
            _ATT_TYPE[str(session_id)] = str(att_type or "")
            while len(_ATT_TYPE) > _ATT_TYPE_MAX:
                _ATT_TYPE.pop(next(iter(_ATT_TYPE)))
    except Exception:  # noqa: BLE001 — a stamp never breaks a turn
        pass


def read_att_type(session_id: str) -> str:
    """The attested type for `session_id`, or "" when nothing was stamped."""
    try:
        return str(_ATT_TYPE.get(str(session_id or ""), "") or "")
    except Exception:  # noqa: BLE001
        return ""


def clear_att_type(session_id: Optional[str] = None) -> None:
    """Test/recovery hook. Never raises."""
    try:
        if session_id is None:
            _ATT_TYPE.clear()
        else:
            _ATT_TYPE.pop(str(session_id or ""), None)
    except Exception:  # noqa: BLE001
        pass


#: M53-41: the turn's ROUTABLE classification (the intent class, after the
#: "ungraded failure is not a class" normalization). Separate from _ATT_TYPE so
#: the agent's own tag is never overwritten, and bounded the same way: the POST
#: pass stamps it, the delivery edge reads it in the same turn.
_ROUTE_CLASS: Dict[str, str] = {}
_ROUTE_CLASS_MAX = 512


def mark_route_class(session_id: str, route_class: str) -> None:
    """Record this turn's routable classification for `session_id`."""
    try:
        if session_id:
            _ROUTE_CLASS[str(session_id)] = str(route_class or "")
            while len(_ROUTE_CLASS) > _ROUTE_CLASS_MAX:
                _ROUTE_CLASS.pop(next(iter(_ROUTE_CLASS)))
    except Exception:  # noqa: BLE001 — a stamp never breaks a turn
        pass


def read_route_class(session_id: str) -> str:
    """The routable classification for `session_id`, or "" when none landed."""
    try:
        return str(_ROUTE_CLASS.get(str(session_id or ""), "") or "")
    except Exception:  # noqa: BLE001
        return ""


def clear_route_class(session_id: Optional[str] = None) -> None:
    """Test/recovery hook. Never raises."""
    try:
        if session_id is None:
            _ROUTE_CLASS.clear()
        else:
            _ROUTE_CLASS.pop(str(session_id or ""), None)
    except Exception:  # noqa: BLE001
        pass


def scope_for(session_id: str) -> Optional[str]:
    """Read the stamped scope for the session, or None when nothing was stamped."""
    with _SCOPE_STAMP_LOCK:
        return _SCOPE_STAMP.get(session_id or "") or None


def reset_scope(session_id: Optional[str] = None) -> None:
    """Test/recovery hook. Never raises."""
    try:
        with _SCOPE_STAMP_LOCK:
            if session_id is None:
                _SCOPE_STAMP.clear()
            else:
                _SCOPE_STAMP.pop(session_id or "", None)
    except Exception:  # noqa: BLE001
        pass


def reset_turn_identity(session_id: Optional[str] = None) -> None:
    """Test/recovery hook. Never raises."""
    try:
        with _TURN_ID_LOCK:
            if session_id is None:
                _TURN_ID.clear()
            else:
                _TURN_ID.pop(session_id or "", None)
    except Exception:
        pass