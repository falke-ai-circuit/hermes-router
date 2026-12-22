"""M117 — decision lane: option-quality detector + GOAL/MILESTONE emit fields.

Pins:
  Q1  the calibration GOOD sets pass option_quality (reason == "").
  Q2  each calibration BAD set fails with its named reason.
  Q3  DECISION.GOAL / DECISION.MILESTONE are declared decision lane fields
      and render in BOTH decision block builders (execution + collapsed).
  Q4  both fields are omitted entirely when the envelope field is empty;
      MILESTONE falls back to envelope["task"]; value is whitespace-collapsed
      and capped at 120 chars with '…'.
  A1  admission wiring: a fragment option set is suppressed before the
      consult with reason=option_quality:<sub_reason>; a good set still runs.
"""
from __future__ import annotations

import os
import sys

PLUGIN_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PARENT_DIR = os.path.dirname(PLUGIN_DIR)
for _p in (PLUGIN_DIR, PARENT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pytest  # noqa: E402

from hermes_router import decision as dec  # noqa: E402
from hermes_router import decision_midturn as dmt  # noqa: E402
from hermes_router.features.banners import emit_fields as ef  # noqa: E402


def _opts(labels):
    return [{"id": "opt-%d" % (i + 1), "label": lab}
            for i, lab in enumerate(labels)]


def _oq(labels, objective=""):
    return dec.option_quality(_opts(labels), objective)


GOOD_CASES = [
    (["put the banner line at the bottom of the render block",
      "put the banner line at the top of the block"],
     "Two options for the router emit order"),
    (["surfaces the finding for user decision", "fixes and delivers"],
     "independent audit of hermes_router 6.28.0"),
    (["sealed session filed under %q but registration composes %q — refusing",
      "admitting an id whose keys belong to another name"],
     "anchor and session binding audit"),
    (["edit __init__.py", "edit test_m49_02_aux_cause.py"],
     "fix the aux cause"),
    (["buffer for five seconds then flush.", "flush on every write."],
     "choosing the flush strategy for the router write buffer"),
]

BAD_CASES = [
    (["rows", "requesting content"], "rows and requesting content",
     "fragment_short"),
    (["unarmed", "armed"], "armed or unarmed", "fragment_short"),
    (["build on what it establishes", "re-deriving"],
     "build on what it establishes, re-deriving", "fragment_short"),
    (["stated so the set can be argued with", "inherited:"], "", "dangling"),
    (["** — banner line at the bottom of the render block. "
      "**Stated condition (plainly):** …", "would invert it. - If …"],
     "", "fragment_markup"),
    (["write-behind cache, writes buffer for 5 seconds then flush "
      "asynchronously Which option do you pick? Then, for Decision 2",
      "write-through cache, every write flushes to the store before returning"],
     "", "question_leak"),
    (["a" * 120, "b" * 120], "", "truncated_cap"),
    (["the hairline seam fix", "the hairline seam fix"], "", "not_separable"),
    (["edit a.md", "edit b.md"], "draft the release announcement",
     "ungrounded"),
]


# ---------------------------------------------------------------------------
# Q1 — the calibration GOOD sets pass
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("labels,objective", GOOD_CASES)
def test_q1_good_sets_pass(labels, objective):
    ok, reason = _oq(labels, objective)
    assert (ok, reason) == (True, "")


# ---------------------------------------------------------------------------
# Q2 — the calibration BAD sets fail with the named reason
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("labels,objective,expected", BAD_CASES)
def test_q2_bad_sets_fail_with_named_reason(labels, objective, expected):
    ok, reason = _oq(labels, objective)
    assert ok is False
    assert reason == expected


# ---------------------------------------------------------------------------
# Q3/Q4 — DECISION.GOAL and DECISION.MILESTONE emit fields
# ---------------------------------------------------------------------------

def _env(**over):
    env = {
        "options": [{"id": "opt-1", "label": "ship the narrow fix"},
                    {"id": "opt-2", "label": "revert the branch"}],
        "weighting": {"weights": {"opt-1": 0.6, "opt-2": 0.4},
                      "weights_list": [0.6, 0.4], "band": "weak"},
        "fork_class": "delivery_vs_revert",
        "final_objective": "get the decision lane to state the goal it served",
        "rolling_task": "add GOAL and MILESTONE to the block",
    }
    env.update(over)
    return env


def test_q3_fields_declared_before_options():
    lane_fields = ef.LANE_FIELDS["decision"]
    assert "DECISION.GOAL" in lane_fields
    assert "DECISION.MILESTONE" in lane_fields
    assert lane_fields.index("DECISION.GOAL") < lane_fields.index(
        "DECISION.OPTIONS")
    assert lane_fields.index("DECISION.MILESTONE") < lane_fields.index(
        "DECISION.OPTIONS")
    assert "DECISION.GOAL" in ef.declared_labels("decision")


def test_q3_both_renderers_emit_goal_and_milestone():
    env = _env()
    verdict = {"choice": "opt-1", "confidence": 0.82}
    for render in (dmt._render_execution_fork_note,
                   dmt._render_collapsed_route):
        out = render(verdict, env)
        assert ef.validate("decision", out) == []
        d = ef.fields_dict(out)
        assert d["DECISION.GOAL"] == env["final_objective"]
        assert d["DECISION.MILESTONE"] == env["rolling_task"]
        assert out.index("**DECISION.GOAL**") < out.index(
            "**DECISION.OPTIONS**")


def test_q4_empty_fields_are_omitted():
    env = _env(final_objective="", rolling_task="", task="")
    verdict = {"choice": "opt-1", "confidence": 0.82}
    for render in (dmt._render_execution_fork_note,
                   dmt._render_collapsed_route):
        d = ef.fields_dict(render(verdict, env))
        assert "DECISION.GOAL" not in d
        assert "DECISION.MILESTONE" not in d


def test_q4_milestone_falls_back_to_task():
    env = _env(rolling_task="", task="finish the calibration fixture")
    out = dmt._render_execution_fork_note(
        {"choice": "opt-1", "confidence": 0.82}, env)
    assert ef.fields_dict(out)["DECISION.MILESTONE"] == (
        "finish the calibration fixture")


def test_q4_value_is_collapsed_and_capped_with_ellipsis():
    env = _env(final_objective="line one\n\n   line two   " + "x" * 200,
               rolling_task="  spaced   task  ")
    out = dmt._render_execution_fork_note(
        {"choice": "opt-1", "confidence": 0.82}, env)
    d = ef.fields_dict(out)
    goal = d["DECISION.GOAL"]
    assert "\n" not in goal and "  " not in goal
    assert len(goal) <= 120 and goal.endswith("…")
    assert d["DECISION.MILESTONE"] == "spaced task"


# ---------------------------------------------------------------------------
# A1 — admission gate wiring
# ---------------------------------------------------------------------------

@pytest.fixture()
def _fresh(monkeypatch):
    dmt.reset_midturn()
    monkeypatch.setattr(dmt, "_cfg", lambda: {})
    monkeypatch.setattr(dmt, "_mode", lambda cfg: "on")
    monkeypatch.setattr(dmt, "_instinct_fire", lambda *a, **k: None)
    yield
    dmt.reset_midturn()


def _capture(monkeypatch):
    events, hits = [], []

    def fake_log(session_id, name, **fields):
        events.append((name, fields))

    def fake_hit(session_id, tool_name, text, opts, cfg, mode, seam=None):
        hits.append((session_id, tool_name, text, list(opts), seam))
    monkeypatch.setattr(dmt, "_log", fake_log)
    monkeypatch.setattr(dmt, "_handle_hit", fake_hit)
    return events, hits


def test_a1_fragment_set_is_suppressed_before_consult(_fresh, monkeypatch):
    monkeypatch.setattr(dec, "session_anchor", lambda sid, db_path="": {
        "final_objective": "rows and requesting content",
        "rolling_task": "", "session_context": ""})
    events, hits = _capture(monkeypatch)

    dmt.on_terminal_output(
        "m117-frag", "terminal",
        "Option A: rows\nOption B: requesting content")

    assert hits == []
    sup = [f for n, f in events if n == "midturn_suppressed"]
    assert sup and sup[-1].get("reason") == "option_quality:fragment_short", (
        events)


def test_a1_good_set_still_reaches_consult(_fresh, monkeypatch):
    monkeypatch.setattr(dec, "session_anchor", lambda sid, db_path="": {
        "final_objective": "Two options for the router emit order",
        "rolling_task": "", "session_context": ""})
    events, hits = _capture(monkeypatch)

    dmt.on_terminal_output(
        "m117-good", "terminal",
        "Option A: put the banner line at the bottom of the render block\n"
        "Option B: put the banner line at the top of the block")

    assert len(hits) == 1, events
    assert not any(f.get("reason", "").startswith("option_quality:")
                   for n, f in events if n == "midturn_suppressed"), events
