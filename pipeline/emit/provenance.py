"""pipeline/emit/provenance.py — banner RECORD/PARK/OWNERSHIP state (M04-05 S4b move from debug_banner.py).

Part 2 of the debug_banner.py retirement: the route-log record builder, the
park/consume/ownership semaphore (state dicts stay here — they are the live
test surface) and the frontier PRE-leg hold helpers. The text/format side is
pipeline/emit/banner.py; the root path debug_banner.py is a delegating shim
over both modules.
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Any, Dict

from .banner import MAX_BANNER_CHARS  # noqa: F401 — used by park_anchor_banner

logger = logging.getLogger(__name__)

def build_banner_record(lane: str, task_id: str, **fields: Any) -> Dict[str, Any]:
    """Route-log record for a banner append: task_id + monotonic event seq
    (§10.4-E) + the same bounded fields the banner rendered. Never raises."""
    try:
        from ... import suggestions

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
        from ... import suggestions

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
            from ... import advisory_consumption as _ac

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
    from ...features.banners.lifecycle import LIFECYCLE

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
        from ...features.banners import kinds as _bk

        _lifecycle().park(_bk.get("anchor"), session_id, task_id, banner_text)
        try:
            # ONE banner per turn (Goran 2026-10-30): the fire-time hook every
            # lane already shares also REGISTERS its segment into the turn
            # record. Emission happens once, at the delivery boundary.
            from ...features.banners import turn_record as _turn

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
        from ...features.banners import kinds as _bk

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
            from ...features.banners import kinds as _bk

            _lifecycle().consume(_bk.get("anchor"), sid, "", "claim_release")
        _PARK_RECORDS.pop(sid, None)
        if had:
            # The claimed banner is released WITHOUT attaching — it must not
            # resurface through the turn record at a later delivery edge.
            try:
                from ...features.banners import turn_record as _turn_claim

                _turn_claim.reset(sid)
            except Exception:  # noqa: BLE001 — claim never breaks delivery
                pass
            try:
                from ...core import telemetry as _tlm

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
        from ... import advisory_consumption as _ac

        return not _ac.turn_closed(session_id)
    except Exception:  # noqa: BLE001
        return False


from ...features.banners.lifecycle import LIFECYCLE as _LIFECYCLE  # noqa: E402

_CAPTURE_FB_LOCK = _LIFECYCLE._CAPTURE_FB_LOCK          # shared module lock
_CAPTURE_FB_INFLIGHT = _LIFECYCLE._CAPTURE_FB_INFLIGHT  # shared semaphore

