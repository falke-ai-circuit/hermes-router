"""v6.34.7 — DECISION.GOAL / DECISION.TASK in the reflex reading; GOAL stays, TASK moves.

Pins (owner ruling 2026-12-24):
  1  decision_extract.render(parsed, anchor=...) emits DECISION.GOAL then
     DECISION.TASK before DECISION.OPTIONS and validates as lane "decision".
  2  caps: a 400-char objective -> GOAL value <= 100 chars ending '…'; TASK <= 80.
  3  an empty anchor emits no GOAL/TASK lines (never invented).
  4  the MILESTONE alias still validates (DECISION.MILESTONE -> DECISION.TASK).
  5  _goal_guard: a differing ask keeps the stored baseline
     (goal_guard_action == "task_advanced"); _GOAL_SUPERSEDE still rebases;
     a closed-goal assistant row rebases (goal_guard == "closed").
"""
from __future__ import annotations

import sqlite3

from hermes_router import decision as d
from hermes_router import decision_extract as dx
from hermes_router.kernel.schema import fields as ef

PARSED = {
    "options": [
        {"p": 0.80, "label": "change render.py", "kind": "edit",
         "target": "/app/src/render.py", "move": "fix"},
        {"p": 0.12, "label": "read render.py first", "kind": "read",
         "target": "/app/src/render.py", "move": "inspect"},
        {"p": 0.08, "label": "run the check or tests now", "kind": "run",
         "target": "", "move": "run_check"},
    ],
    "margin": 0.68,
    "confidence": 0.80,
    "mindset": {"scope": -0.5, "rigour": 1.0},
}

ANCHOR = {
    "final_objective": "make the decision reflex state the session goal it serves",
    "rolling_task": "add GOAL and TASK to the reflex reading",
    "session_context": "",
}


# ---------------------------------------------------------------------------
# 1 — GOAL then TASK before OPTIONS, valid EMIT-FIELDS/2
# ---------------------------------------------------------------------------

def test_1_render_emits_goal_then_task_before_options():
    block = dx.render(PARSED, anchor=ANCHOR)
    labels = [lab for lab, _ in ef.parse_fields(block)]
    assert "DECISION.GOAL" in labels
    assert "DECISION.TASK" in labels
    assert labels.index("DECISION.GOAL") < labels.index("DECISION.TASK") \
        < labels.index("DECISION.OPTIONS")
    # shared spine before the decision group
    assert labels.index("TAKE") < labels.index("DECISION.GOAL")
    if "DIALS" in labels:
        assert labels.index("DIALS") < labels.index("DECISION.GOAL")
    assert ef.validate("decision", block) == []
    f = ef.fields_dict(block)
    assert f["DECISION.GOAL"] == ANCHOR["final_objective"]
    assert f["DECISION.TASK"] == ANCHOR["rolling_task"]


# ---------------------------------------------------------------------------
# 2 — caps: GOAL <= 100, TASK <= 80, '…' when cut
# ---------------------------------------------------------------------------

def test_2_goal_and_task_are_capped_with_ellipsis():
    anchor = {"final_objective": "g" * 400, "rolling_task": "t" * 400}
    block = dx.render(PARSED, anchor=anchor)
    f = ef.fields_dict(block)
    goal, task = f["DECISION.GOAL"], f["DECISION.TASK"]
    assert len(goal) <= 100 and goal.endswith("…")
    assert len(task) <= 80 and task.endswith("…")
    assert ef.validate("decision", block) == []


# ---------------------------------------------------------------------------
# 3 — empty anchor -> no lines invented
# ---------------------------------------------------------------------------

def test_3_empty_anchor_emits_goal_and_task_none():
    # M03-09 E3/§6 M1+M5: both lines are ALWAYS present; no anchor -> none.
    for anchor in ({}, None, {"final_objective": "   ", "rolling_task": ""}):
        block = dx.render(PARSED, anchor=anchor)
        f = ef.fields_dict(block)
        assert f["DECISION.GOAL"] == "none"
        assert f["DECISION.TASK"] == "none"
        assert ef.validate("decision", block) == []


# ---------------------------------------------------------------------------
# 4 — MILESTONE alias still validates
# ---------------------------------------------------------------------------

def test_4_milestone_alias_still_validates():
    assert ef.FIELD_ALIASES["decision"]["DECISION.MILESTONE"] == "DECISION.TASK"
    old_block = (
        "%s**READ** the ask\n"
        "%s**DECISION.GOAL** the original goal\n"
        "%s**DECISION.MILESTONE** the current task\n"
        "%s**DECISION.OPTIONS** 1) a 2) b\n"
    ) % (ef.GLYPH, ef.GLYPH, ef.GLYPH, ef.GLYPH)
    assert ef.validate("decision", old_block) == []
    # the new name also validates
    new_block = old_block.replace("DECISION.MILESTONE", "DECISION.TASK")
    assert ef.validate("decision", new_block) == []


# ---------------------------------------------------------------------------
# 5 — _goal_guard: baseline stays on a differing ask; moves on supersede/closed
# ---------------------------------------------------------------------------

SID = "v6347-goal-task"
GOAL_A = "Design the retry and backoff strategy for the outbound webhook system"
GOAL_B = "Now size the Q3 capacity plan from last quarter's demand curve"


def _seed(tmp_path):
    db = str(tmp_path / "ledger.db")
    out = {"final_objective": GOAL_A}
    d._goal_guard(out, SID, db, GOAL_A, GOAL_A, GOAL_A)
    assert out["goal_guard"] == "persisted"
    return db


def test_5_differing_ask_rebases_the_baseline(tmp_path):
    """M04B-01 (owner ruling 2026-12-31): a genuinely different ask rebases."""
    db = _seed(tmp_path)
    out = {"final_objective": GOAL_B}
    d._goal_guard(out, SID, db, GOAL_B, GOAL_B, GOAL_B)
    assert out["final_objective"] == GOAL_B
    assert out["rolling_task"] == GOAL_B[:d.SESSION_TASK_CHARS]
    assert out["goal_guard"] == "drift"
    assert out["goal_guard_action"] == "rebased"
    stored = d._goal_read(SID, db)
    assert stored["objective_sha"] == d._goal_sha(GOAL_B)


def test_5_supersede_still_rebases(tmp_path):
    db = _seed(tmp_path)
    row = "scratch that - new objective: ship the parser fix only"
    out = {"final_objective": row}
    d._goal_guard(out, SID, db, row, row, row)
    assert out["goal_guard"] == "superseded"
    assert out["final_objective"].startswith("scratch that")
    assert d._goal_read(SID, db)["objective_sha"] == d._goal_sha(
        out["final_objective"])


def test_5_closed_goal_assistant_row_rebases(tmp_path):
    db = _seed(tmp_path)
    out = {"final_objective": GOAL_B}
    d._goal_guard(out, SID, db, GOAL_B, GOAL_B, GOAL_B, goal_closed=True)
    assert out["final_objective"] == GOAL_B
    assert out["rolling_task"] == GOAL_B[:d.SESSION_TASK_CHARS]
    assert out["goal_guard"] == "closed"
    assert out["goal_guard_action"] == "rebased"
    assert d._goal_read(SID, db)["objective_sha"] == d._goal_sha(GOAL_B)


def test_5_closed_detected_on_newest_assistant_row(tmp_path):
    path = str(tmp_path / "state.db")
    c = sqlite3.connect(path)
    c.executescript(
        "CREATE TABLE messages (id INTEGER PRIMARY KEY, session_id TEXT,"
        " role TEXT, content TEXT, tool_calls TEXT, tool_name TEXT,"
        " timestamp REAL, platform_message_id TEXT);")
    c.execute("INSERT INTO messages (session_id,role,content,timestamp,"
              "platform_message_id) VALUES (?,?,?,?,?)",
              (SID, "user", GOAL_A, 1.0, None))
    c.commit()
    c.close()

    first = d.session_anchor(SID, db_path=path)
    assert first["goal_guard"] == "persisted"
    assert first["final_objective"] == GOAL_A

    c = sqlite3.connect(path)
    c.execute("INSERT INTO messages (session_id,role,content,timestamp,"
              "platform_message_id) VALUES (?,?,?,?,?)",
              (SID, "assistant", "Goal complete — the webhook retries ship.", 2.0, None))
    c.execute("INSERT INTO messages (session_id,role,content,timestamp,"
              "platform_message_id) VALUES (?,?,?,?,?)",
              (SID, "user", GOAL_B, 3.0, None))
    c.commit()
    c.close()

    second = d.session_anchor(SID, db_path=path)
    assert second["goal_guard"] == "closed"
    assert second["final_objective"] == GOAL_B
    assert second["rolling_task"] == GOAL_B


def test_5_closed_vocabulary_is_closed():
    for phrase in ("goal closed", "GOAL COMPLETE", "objective complete",
                   "objective met", "task complete"):
        assert d._goal_closed("Done: %s." % phrase) is True, phrase
    for phrase in ("goal still open", "the task is complete-ish? ok"):
        if "task complete" in phrase.lower():
            continue
        assert d._goal_closed(phrase) is False, phrase
    assert d._goal_closed("") is False
