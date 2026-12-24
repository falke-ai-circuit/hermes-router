"""Owner ruling 2026-12-24: the GOAL stays, the TASK moves.

A differing newest ask is the derived CURRENT task — not a new goal — so the
stored baseline is NOT rebased; only `rolling_task` advances
(`goal_guard="drift"`, `goal_guard_action="task_advanced"`). The baseline moves
only on a user supersede (`_GOAL_SUPERSEDE`) or a goal the AGENT closed.

Pins kept from the earlier behaviour:
  * an ACKNOWLEDGEMENT ("ok") still retains the session's goal and is not drift;
  * an empty derivation never wipes the goal.
"""
from __future__ import annotations

import pytest

from hermes_router import decision as d

SID = "goal-rebase-session"
GOAL_A = "Design the retry and backoff strategy for the outbound webhook system"
GOAL_B = "Now size the Q3 capacity plan from last quarter's demand curve"


def _first_turn(db: str, objective: str = GOAL_A) -> dict:
    """Turn 1: the session's baseline is written from the first real ask."""
    out = {"final_objective": objective}
    d._goal_guard(out, SID, db, objective, objective, objective)
    assert out["goal_guard"] == "persisted"
    return out


def test_changed_ask_keeps_the_goal_and_advances_the_task(tmp_path):
    db = str(tmp_path / "ledger.db")
    _first_turn(db)

    second = {"final_objective": GOAL_B}
    d._goal_guard(second, SID, db, GOAL_B, GOAL_B, GOAL_B)

    # the ORIGINAL goal is what the lane is told the goal is
    assert second["final_objective"] == GOAL_A
    # the CURRENT ask is the task
    assert second["rolling_task"] == GOAL_B[:d.SESSION_TASK_CHARS]
    # and the audit still reports the mismatch
    assert second["goal_guard"] == "drift"
    assert second["goal_guard_action"] == "task_advanced"


def test_changed_ask_does_not_move_the_stored_baseline(tmp_path):
    db = str(tmp_path / "ledger.db")
    _first_turn(db)
    d._goal_guard({"final_objective": GOAL_B}, SID, db, GOAL_B, GOAL_B, GOAL_B)

    stored = d._goal_read(SID, db)
    assert stored is not None
    assert stored["objective_sha"] == d._goal_sha(GOAL_A)
    assert stored["rolling_text"] == GOAL_B[:d.SESSION_TASK_CHARS]


def test_ack_retains_the_goal_instead_of_becoming_it(tmp_path):
    db = str(tmp_path / "ledger.db")
    _first_turn(db)

    second = {"final_objective": "ok"}
    d._goal_guard(second, SID, db, "ok", "ok", "ok")

    # "ok" is not a new objective; the session keeps what it is FOR
    assert second["final_objective"] == GOAL_A
    assert "webhook" in second["rolling_task"]
    assert second["goal_guard"] == "persisted"


def test_empty_derivation_never_wipes_the_goal(tmp_path):
    db = str(tmp_path / "ledger.db")
    _first_turn(db)

    second = {"final_objective": ""}
    d._goal_guard(second, SID, db, "", "", "")

    assert second["final_objective"] == GOAL_A
    assert second["goal_guard"] == "persisted"
