"""M03-09 — GOAL/TASK always present on decision blocks (E3, §6 M1–M5)."""
from __future__ import annotations

from hermes_router import decision_extract as dx
from hermes_router.kernel.schema import declarations as decl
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
CANDS = [{"label": "a", "move": "fix", "kind": "edit", "target": "/x.py"},
         {"label": "b", "move": "inspect", "kind": "read", "target": ""},
         {"label": "c", "move": "run_check", "kind": "run", "target": ""}]


def test_goal_and_task_always_present():
    for anchor in ({}, None, ANCHOR):
        block = dx.render(PARSED, anchor=anchor)
        f = ef.fields_dict(block)
        assert "DECISION.GOAL" in f and "DECISION.TASK" in f
        assert ef.validate("decision", block) == []
        labels = [l for l, _ in ef.parse_fields(block)]
        assert "DECISION.GOAL" in labels and "DECISION.TASK" in labels


def test_basis_none_on_both_when_no_anchor():
    got = dx.parse({"answers": {"action": {"probabilities": {"a1": 0.7, "a2": 0.2, "a3": 0.1}}}},
                   CANDS, anchor={})
    assert got["goal"] == {"value": "none", "basis": "none"}
    assert got["task"] == {"value": "none", "basis": "none"}
    block = dx.render(got, anchor={})
    f = ef.fields_dict(block)
    assert f["DECISION.GOAL"] == "none" and f["DECISION.TASK"] == "none"


def test_payload_carries_two_more_choice_questions_no_aux():
    p = dx.payload("state", CANDS, anchor=ANCHOR)
    qs = p["questions"]
    assert qs["goal"]["type"] == "choice"
    assert qs["task"]["type"] == "choice"
    assert [q["type"] for q in qs.values()].count("choice") == 3
    assert "none_of_these" in qs["goal"]["criteria"].values()
    assert "none_of_these" in qs["task"]["criteria"].values()
    assert len(qs["goal"]["criteria"]) <= 4
    # no anchor -> no goal/task questions (ladder degrades to none)
    p0 = dx.payload("state", CANDS)
    assert "goal" not in p0["questions"] and "task" not in p0["questions"]
    assert [q["type"] for q in p0["questions"].values()].count("choice") == 1


def test_model_pick_at_or_above_threshold_is_model():
    data = {"answers": {
        "action": {"probabilities": {"a1": 0.7, "a2": 0.2, "a3": 0.1}},
        "goal": {"choice": "g1", "confidence": 0.5},
        "task": {"choice": "t1", "confidence": 0.9},
    }}
    got = dx.parse(data, CANDS, anchor=ANCHOR)
    assert got["goal"]["basis"] == "model"
    assert got["goal"]["value"] == ANCHOR["final_objective"]
    assert got["task"]["basis"] == "model"
    assert got["task"]["value"] == ANCHOR["rolling_task"]


def test_below_threshold_none_of_these_unparseable_fall_back_to_anchor():
    data = {"answers": {
        "action": {"probabilities": {"a1": 0.7, "a2": 0.2, "a3": 0.1}},
        "goal": {"choice": "g1", "confidence": 0.49},
        "task": {"choice": "t_none", "confidence": 0.99},
    }}
    got = dx.parse(data, CANDS, anchor=ANCHOR)
    assert got["goal"] == {"value": ANCHOR["final_objective"], "basis": "anchor"}
    assert got["task"] == {"value": ANCHOR["rolling_task"], "basis": "anchor"}
    got2 = dx.parse({"answers": {"action": {"probabilities": {"a1": 0.7, "a2": 0.2, "a3": 0.1}}}},
                    CANDS, anchor=ANCHOR)
    assert got2["goal"]["basis"] == "anchor" and got2["task"]["basis"] == "anchor"


def test_render_uses_parsed_goal_task_and_caps():
    got = dx.parse({"answers": {
        "action": {"probabilities": {"a1": 0.7, "a2": 0.2, "a3": 0.1}},
        "goal": {"choice": "g1", "confidence": 0.8},
        "task": {"choice": "t1", "confidence": 0.8},
    }}, CANDS, anchor={"final_objective": "g" * 400, "rolling_task": "t" * 400})
    block = dx.render(got, anchor={"final_objective": "g" * 400, "rolling_task": "t" * 400})
    f = ef.fields_dict(block)
    assert f["DECISION.GOAL"].endswith("…") and len(f["DECISION.GOAL"]) <= 100
    assert f["DECISION.TASK"].endswith("…") and len(f["DECISION.TASK"]) <= 80
    assert ef.validate("decision", block) == []


def test_labels_come_from_declarations():
    labels = decl.LANE_FIELDS["decision"]
    assert labels[0] == "DECISION.GOAL" and labels[1] == "DECISION.TASK"
    block = dx.render(PARSED, anchor={})
    f = ef.fields_dict(block)
    assert labels[0] in f and labels[1] in f


def test_capture_row_emits_fields_and_basis(monkeypatch):
    from hermes_router import reflex_lane
    seen = []
    monkeypatch.setattr(reflex_lane, "_log", lambda sid, event, **kw: seen.append((event, kw)))
    got = dx.parse({"answers": {
        "action": {"probabilities": {"a1": 0.7, "a2": 0.2, "a3": 0.1}},
        "goal": {"choice": "g1", "confidence": 0.9},
        "task": {"choice": "t_none", "confidence": 0.9},
    }}, CANDS, anchor=ANCHOR)
    block = dx.render(got, anchor=ANCHOR)
    reflex_lane._emit_goal_task_row("s-e3", got, block, "every_call")
    assert seen and seen[-1][0] == "decision_goal_task"
    kw = seen[-1][1]
    assert kw["fields"] == len(ef.parse_fields(block))
    assert kw["goal_basis"] == "model" and kw["task_basis"] == "anchor"
    assert kw["seam"] == "every_call"
