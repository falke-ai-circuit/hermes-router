"""M71 — the lane banner is parked in one turn and looked for in another.

Owner symptom (2026-12-14): "lane banner like frontier and decision lane and
i dont see those lately." Generation was never the problem — every profile has
`debug_banner: 1` and emits `debug_banner_emitted` plentifully. The banners are
FORMATTED and PARKED; they die between the park and the delivery edge.

The defect (Part A) — two consumers of one turn key disagree:

  * `advisory_consumption.note_turn_open` incremented the turn number on a
    SAME-ASK re-entry while the turn was still open. Every tool-loop
    continuation and every duplicate transform pass re-presents the same ask,
    so a busy turn counted 2, 3, ... N (live shadow: `turn_no=30`).
  * the parked-banner slot keys its park record on that number
    (`_banner_turn_snapshot`, the R34-15 park-turn ownership guard, the
    R34-19f4 capture-fallback guard). A banner parked at turn 3 and looked for
    at turn 18 reads `park_turn < current_turn`, is dropped at the chokepoint
    as `turn_closed_undelivered`, and the delivery edge then logs
    `anchor_banner_consume parked=False delivered=False reason=no_park_this_turn`
    — the measured dominant end state (conductor 17 / shadow 22 / coder 24).

  The counter's own docstring already said a duplicate transform pass "keeps
  the number"; the code contradicted it. One user ask = ONE turn, open or
  closed. `turn_closed` is the discriminator for "this turn closed", never
  the counter.

The defect (Part B) — the capture fallback's precondition is unsatisfiable on
an API turn. It repairs only a persisted row NEWER than the park; the API host
persists the turn's assistant row BEFORE the POST seam runs, so the row is
older BY CONSTRUCTION (measured ~8.8s older on shadow, 140 occurrences). The
watcher spun its full 45s budget and deferred as `no_row_after_park`, which
does not distinguish "no row at all" from "a row that predates the park". It
now names the surface and the failing precondition and does not spin.

BASE vs HEAD, stated here and not only in the report:

    pin 1  same-ask re-entry holds the turn key                  FAILS at base
    pin 2  the R34-15 decision RETAINS the turn's own banner     FAILS at base
    pin 3  delivery edge after a re-entry delivers ONCE           GUARD (both green)
    pin 4  a NEW ask still drops the previous turn's banner       GUARD (both green)
    pin 5  API-turn park names row_predates_park_api_turn        FAILS at base
    pin 6  no row at all keeps no_row_match                       GUARD (both green)

Pins 3, 4 and 6 prove nothing about the defect and are labelled guards: they
exist so the fix cannot buy pins 1/2/5 by breaking the delivery path, by
widening the drop rule, or by swallowing the old reason. Pin 3 is a guard for a
measured reason — the R34-18 delivery-truth branch (`same_ask and body_chars >
0`) already retained the banner whenever the guard call held this turn's body,
so the base defect bit the passes that had no body in hand yet, not this one.
Synthetic only — no network, no gateway, no live session.
"""
from __future__ import annotations

import pytest

import hermes_router.debug_banner as db
from hermes_router import advisory_consumption as ac
from hermes_router import config_access
from hermes_router.features.banners import kinds
from hermes_router.features.banners import lifecycle as lc

BANNER = "· router · decision (decision) | pre-check · 3s · [M71-BANNER]"
ASK_ONE = "map the frontier for the second half"
ASK_TWO = "now give me the decision lane reading instead"

ROWS: list = []


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    """Fresh park stores, fresh turn ledger, captured event rows."""
    db._ANCHOR_BANNERS.clear()
    db._ANCHOR_TASKS.clear()
    db._ANCHOR_SEGS.clear()
    db._PARK_RECORDS.clear()
    ac._TURN_NO.clear()
    ac._OPEN_SIG.clear()
    ac._CLOSED.clear()
    ac._SWEEPS.clear()
    ac._ORPHANS.clear()
    ac._BODY_LANDED.clear()
    ROWS.clear()
    # M97: the banner line is emitted only for a lane whose showing level is
    # `banner` (the knob reads off|banner|render; unset is `off` = nothing).
    monkeypatch.setattr(config_access, "router_section",
                        lambda: {"debug_banner": 1, "banner_in_body": True,
                                 "render_display": "banner",
                                 "decision_advisory_display": "banner",
                                 "frontier_consult_display": "banner"})
    monkeypatch.setattr(lc, "_log_route",
                        lambda stage, **f: ROWS.append((f.get("event_detail"), f)))
    yield
    db._ANCHOR_BANNERS.clear()
    db._ANCHOR_TASKS.clear()
    db._ANCHOR_SEGS.clear()
    db._PARK_RECORDS.clear()


def _park(sid: str, text: str = BANNER) -> str:
    """Park through the real fire-point delegate (registers the semaphore)."""
    db.park_anchor_banner(sid, text, task_id="frontier")
    return text


def _mark(text: str) -> bool:
    """Casefolded marker: the record renders the line from its cells."""
    return "[m71-banner]" in str(text or "").lower()


def _rows(event: str):
    return [f for e, f in ROWS if e == event]


# ---------------------------------------------------------------------------
# 1 — the turn key: one user ask = ONE turn, open or closed
# ---------------------------------------------------------------------------

def test_same_ask_reentry_holds_the_turn_key():
    """A tool-loop continuation re-presents the SAME ask; the key must hold.

    At base the second call returns 2 (the increment was guarded on the turn
    being CLOSED, so an open turn re-entered mid-writing counted as a new
    turn). That drift is what the banner slot keys on.
    """
    sid = "sid-m71-key"
    assert ac.note_turn_open(sid, ASK_ONE) == 1
    assert ac.note_turn_open(sid, ASK_ONE) == 1, "a re-entry is the same turn"
    assert ac.note_turn_open(sid, ASK_ONE) == 1

    # The control: a DIFFERENT ask is a new turn — the hold above is the ask
    # identity, not a stuck counter.
    assert ac.note_turn_open(sid, ASK_TWO) == 2

    # And a re-fire after the turn CLOSED still holds (the pre-existing rule,
    # untouched): the close marker stays, so a late consult stays post-close.
    ac.note_turn_closed(sid)
    assert ac.note_turn_open(sid, ASK_TWO) == 2
    assert ac.turn_closed(sid) is True


# ---------------------------------------------------------------------------
# 2 — the symptom: the R34-15 retention decision on the REAL turn numbers
# ---------------------------------------------------------------------------

class _Hub:
    """Stand-in for the orchestration hub: only the event sink is read."""

    class _Logger:
        def debug(self, *a, **k):
            return None

        def exception(self, *a, **k):
            return None

    logger = _Logger()

    def _log_route(self, stage, **f):
        ROWS.append((f.get("event_detail"), f))


def test_midturn_capture_failure_retains_the_turns_own_banner(monkeypatch):
    """`park_turn == cur_turn` must hold for the WHOLE turn, not just pass 1.

    `_resolve_midturn_capture_failure` is R34-15's decision point: same turn ->
    the banner is RETAINED under a fresh one-delivery record and the turn's last
    banner-eligible pass delivers it; later turn -> DROPPED, because a turn-N
    banner may not reach turn N+1. The numbers it reads come from
    `_banner_turn_snapshot`, i.e. from the turn ledger this file pins.

    At base: the park is stamped turn 1, the re-entries move the live counter to
    4, the snapshot answers (1, 4) and the banner is DROPPED mid-turn as
    `turn_closed_undelivered` — after which the turn's own delivery edge logs
    `anchor_banner_consume parked=False reason=no_park_this_turn`. That is the
    measured end state on the fleet.
    """
    from hermes_router.gate import orchestration as orc

    sid = "sid-m71-resolve"
    assert ac.note_turn_open(sid, ASK_ONE) == 1
    parked = _park(sid)

    # three re-entries of the same turn (tool-loop continuations / duplicate
    # transform passes) happen before the banner is looked for again
    assert [ac.note_turn_open(sid, ASK_ONE) for _ in range(3)] == [1, 1, 1]

    monkeypatch.setattr(orc, "_hub", lambda: _Hub(), raising=True)
    park_turn, cur_turn = orc._banner_turn_snapshot(sid)
    assert (park_turn, cur_turn) == (1, 1), (
        "the park and the live turn must agree for the whole turn: at base the "
        "snapshot answers (1, 4) because every re-entry incremented the ledger")

    verdict = orc._resolve_midturn_capture_failure(
        sid, parked, park_turn, cur_turn, "mid_turn_capture_exception",
        body_chars=0, row_present=False)
    assert verdict == "retained", verdict
    assert db._ANCHOR_BANNERS.get(sid) == parked, \
        "the turn's own banner stays parked for its delivery edge"
    assert not _rows(db.BANNER_PARK_DROPPED_EVENT)


# ---------------------------------------------------------------------------
# 3 — GUARD: the turn's delivery edge still ships the banner exactly once
# ---------------------------------------------------------------------------

def test_delivery_edge_after_reentry_delivers_once():
    """End-to-end over the parked slot: one consume, one banner in the body.

    GUARD, not evidence: at base the R34-18 delivery-truth branch
    (`same_ask and body_chars > 0`) retains the banner when the guard call
    already holds this turn's body, so this path was never the one that lost
    banners. It is pinned because the key fix must not break it — and because
    the body LINE is rendered from the turn RECORD, a later edge in the same
    turn re-renders it (pre-existing; M71 owns the parked SLOT, consumed once).
    """
    sid = "sid-m71-reentry"
    assert ac.note_turn_open(sid, ASK_ONE) == 1
    _park(sid)
    # re-entries, whatever number the ledger answers: this pin is about the
    # DELIVERY path, not about the key (pin 1 owns the key).
    [ac.note_turn_open(sid, ASK_ONE) for _ in range(3)]

    out = lc.LIFECYCLE.deliver(sid, "the answer body", "anchor", "benign")
    assert _mark(out), "the turn's own banner must reach the delivered body"
    assert "the answer body" in out

    consumed = _rows("anchor_banner_consume")
    assert [(f.get("parked"), f.get("delivered"), f.get("reason"))
            for f in consumed] == [(True, True, "delivered")], consumed
    assert not _rows(db.BANNER_PARK_DROPPED_EVENT), \
        "a banner for the turn still writing is not a stale turn's banner"

    lc.LIFECYCLE.deliver(sid, "second body", "anchor", "benign")
    consumed = _rows("anchor_banner_consume")
    assert [(f.get("parked"), f.get("delivered"), f.get("reason"))
            for f in consumed] == [(True, True, "delivered"),
                                   (False, False, "no_park_this_turn")], consumed


# ---------------------------------------------------------------------------
# 4 — GUARD: a genuinely NEW ask still drops the previous turn's banner
# ---------------------------------------------------------------------------

def test_new_ask_still_drops_the_previous_turns_banner():
    """R33f-A, unchanged: a turn-N banner never reaches turn N+1.

    Passes at base AND head. It is the over-correction guard: the key fix must
    not be bought by letting a parked banner ride arbitrarily far forward.
    """
    sid = "sid-m71-next-turn"
    assert ac.note_turn_open(sid, ASK_ONE) == 1
    parked = _park(sid)
    assert ac.note_turn_open(sid, ASK_TWO) == 2

    out = lc.LIFECYCLE.deliver(sid, "the next turn's body", "anchor", "benign")
    assert not _mark(out), "the previous turn's banner must not ride forward"
    dropped = _rows(db.BANNER_PARK_DROPPED_EVENT)
    assert dropped and dropped[0].get("reason") == "ask_superseded", dropped
    assert sid not in db._ANCHOR_BANNERS


# ---------------------------------------------------------------------------
# 5 — Part B: the capture fallback names the API-turn precondition
# ---------------------------------------------------------------------------

def _watch(monkeypatch, sid, captured, *, parked_at, row_ts, closed,
           budget=45.0):
    """Drive the watcher with a fake clock that COUNTS sleeps and advances 1s."""
    clock = {"t": 0.0, "sleeps": 0}

    def _mono():
        clock["t"] += 1.0
        return clock["t"]

    def _sleep(_s):
        clock["sleeps"] += 1

    monkeypatch.setattr(lc, "_time_sleep", _sleep)
    monkeypatch.setattr(lc, "_time_monotonic", _mono)
    monkeypatch.setattr(lc.BannerLifecycle, "banner_capture_fallback_wait",
                        lambda self: budget)
    monkeypatch.setattr(lc.BannerLifecycle, "_newest_persisted_assistant_row_ts",
                        lambda self, s: row_ts)
    monkeypatch.setattr(lc.BannerLifecycle, "_newest_persisted_assistant_row",
                        lambda self, s: "previous answer")
    monkeypatch.setattr(ac, "turn_closed", lambda s: closed, raising=False)
    monkeypatch.setattr(ac, "turn_no", lambda s: 5, raising=False)
    monkeypatch.setattr(ac, "open_signal", lambda s: "ask-later", raising=False)
    db._PARK_RECORDS[sid] = {"event_seq": 7, "parked_at": parked_at,
                             "task_id": "frontier", "turn_no": 4,
                             "ask_sig": "ask-abc"}
    db._ANCHOR_BANNERS[sid] = captured
    lc.LIFECYCLE._capture_fallback_watch(sid, captured)
    return clock


def test_api_turn_row_predating_the_park_is_named_and_does_not_spin(monkeypatch):
    """The row is OLDER than the park because this surface writes it first.

    At base: 45 sleeps, then `outcome=no_row_after_park` — the same reason a
    station with NO row at all produces, so the surface that cannot ever
    satisfy the precondition disappeared into a number nobody could act on.
    """
    sid = "sid-m71-api-turn"
    clock = _watch(monkeypatch, sid, BANNER, parked_at=1000.0,
                   row_ts=991.2, closed=True)

    deferred = _rows("banner_capture_fallback_deferred")
    assert len(deferred) == 1, deferred
    row = deferred[0]
    assert row.get("outcome") == "row_predates_park_api_turn", row
    assert row.get("surface") == "api_turn", row
    assert row.get("precondition") == "row_newer_than_park", row
    assert row.get("parked_at") == 1000.0 and row.get("row_ts") == 991.2, row
    assert clock["sleeps"] == 0, (
        "the precondition is unsatisfiable by construction: waiting the budget "
        "buys nothing and hides the reason")
    assert not _rows("banner_render_captured")
    # the banner is not lost: it is still parked for the turn's delivery edge
    assert db._ANCHOR_BANNERS.get(sid) == BANNER


# ---------------------------------------------------------------------------
# 6 — GUARD: no row at all keeps the existing reason
# ---------------------------------------------------------------------------

def test_no_row_at_all_still_defers_as_no_row_match(monkeypatch):
    """The pre-existing reason is still the truth for the shape it names.

    `no_row_match` is "there is no persisted assistant row for this session at
    all" — the branch where nothing can be repaired yet, and the banner stays
    parked for the next legal edge. Passes at base AND head: the new branch may
    not swallow "there is no row" into the API-turn name, which is the shape
    where a row EXISTS and predates the park.
    """
    sid = "sid-m71-no-row"
    clock = _watch(monkeypatch, sid, BANNER, parked_at=1000.0,
                   row_ts=0.0, closed=True)

    deferred = _rows("banner_capture_fallback_deferred")
    assert [f.get("outcome") for f in deferred] == ["no_row_match"], deferred
    assert clock["sleeps"] > 0, "no row may still appear: the budget is real"
    assert db._ANCHOR_BANNERS.get(sid) == BANNER
