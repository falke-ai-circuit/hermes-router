"""Owner ruling 2026-12-31 (M04B-01): a GENUINE TOPIC CHANGE rebases the goal.

Before this ruling the guard kept the founding ask as `DECISION.GOAL` forever
and only advanced `rolling_task`. Live evidence (conductor DM session
20261229_094627_df483844, v6.35.3): `DECISION.GOAL` was still the 2026-12-29
ask while `DECISION.TASK` tracked the 2026-12-31 ask.

Now:
  * a genuinely different ask B rebases the baseline: `final_objective` == B,
    the ledger row takes the new fingerprint, `goal_guard_action` == "rebased";
  * a REWORDED restatement of the same objective does NOT rebase (topic
    similarity over content tokens, `_goal_topic_same`);
  * an ACKNOWLEDGEMENT ("ok") still retains the session's goal, never drift;
  * a short continuation ("and do the docs too") never rebases;
  * an empty derivation never wipes the goal.
"""
from __future__ import annotations

import pytest

from hermes_router import decision as d

SID = "goal-rebase-session"
GOAL_A = "Design the retry and backoff strategy for the outbound webhook system"
GOAL_B = "Now size the Q3 capacity plan from last quarter's demand curve"
REWORD_A = ("Please design a retry-and-backoff strategy for the outbound "
            "webhook system")


def _first_turn(db: str, objective: str = GOAL_A) -> dict:
    """Turn 1: the session's baseline is written from the first real ask."""
    out = {"final_objective": objective}
    d._goal_guard(out, SID, db, objective, objective, objective)
    assert out["goal_guard"] == "persisted"
    return out


def test_genuine_topic_change_rebases_the_goal(tmp_path):
    db = str(tmp_path / "ledger.db")
    _first_turn(db)

    second = {"final_objective": GOAL_B}
    d._goal_guard(second, SID, db, GOAL_B, GOAL_B, GOAL_B)

    # the CURRENT ask is now the goal served to the lane
    assert second["final_objective"] == GOAL_B
    assert second["rolling_task"] == GOAL_B[:d.SESSION_TASK_CHARS]
    assert second["goal_guard"] == "drift"
    assert second["goal_guard_action"] == "rebased"


def test_topic_change_moves_the_stored_baseline(tmp_path):
    db = str(tmp_path / "ledger.db")
    _first_turn(db)
    d._goal_guard({"final_objective": GOAL_B}, SID, db, GOAL_B, GOAL_B, GOAL_B)

    stored = d._goal_read(SID, db)
    assert stored is not None
    assert stored["objective_sha"] == d._goal_sha(GOAL_B)
    assert stored["rolling_text"] == GOAL_B[:d.SESSION_TASK_CHARS]


def test_reworded_restatement_does_not_rebase(tmp_path):
    db = str(tmp_path / "ledger.db")
    _first_turn(db)

    second = {"final_objective": REWORD_A}
    d._goal_guard(second, SID, db, REWORD_A, REWORD_A, REWORD_A)

    # same topic: the baseline is KEPT, the task moves
    assert second["final_objective"] == GOAL_A
    assert second["rolling_task"] == REWORD_A[:d.SESSION_TASK_CHARS]
    assert second["goal_guard"] == "drift"
    assert second["goal_guard_action"] == "task_advanced"
    assert d._goal_read(SID, db)["objective_sha"] == d._goal_sha(GOAL_A)


def test_short_continuation_does_not_rebase(tmp_path):
    db = str(tmp_path / "ledger.db")
    _first_turn(db)

    second = {"final_objective": "and do the docs too"}
    d._goal_guard(second, SID, db, "and do the docs too",
                  "and do the docs too", "and do the docs too")

    assert second["final_objective"] == GOAL_A
    assert second["goal_guard_action"] == "task_advanced"


def test_ack_retains_the_goal_instead_of_becoming_it(tmp_path):
    db = str(tmp_path / "ledger.db")
    _first_turn(db)

    second = {"final_objective": "ok"}
    d._goal_guard(second, SID, db, "ok", "ok", "ok")

    # "ok" is not a new objective; the session keeps what it is FOR
    assert second["final_objective"] == GOAL_A
    assert "webhook" in second["rolling_task"]
    assert second["goal_guard"] == "persisted"


def test_live_shape_topic_change_rebases(tmp_path):
    """The conductor's live pair (2026-12-29 ask -> 2026-12-31 ask)."""
    db = str(tmp_path / "ledger.db")
    ask_a = ("please check what orch built she deployed new router plugin to "
             "fleet saying its tested and built bu")
    ask_b = ("Can you check if router is properly remdering emits and "
             "envelopes into session")
    _first_turn(db, ask_a)

    out = {"final_objective": ask_b}
    d._goal_guard(out, SID, db, ask_b, ask_b, ask_b)

    assert out["final_objective"] == ask_b
    assert out["goal_guard_action"] == "rebased"
    assert d._goal_read(SID, db)["objective_sha"] == d._goal_sha(ask_b)


def test_empty_derivation_never_wipes_the_goal(tmp_path):
    db = str(tmp_path / "ledger.db")
    _first_turn(db)

    second = {"final_objective": ""}
    d._goal_guard(second, SID, db, "", "", "")

    assert second["final_objective"] == GOAL_A
    assert second["goal_guard"] == "persisted"
