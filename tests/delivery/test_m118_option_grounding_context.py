"""M118 — option-quality grounding uses the SESSION CONTEXT too.

Pins:
  C1  sibling-file pair `edit MEMORY.md` / `edit MEMORY.md.bak` with an
      outcome-only objective ("Can you so 9b 7c on conductor?") is GROUNDED
      when the context names MEMORY.md (the regression that motivated M118).
  C2  the same pair with NO objective AND NO context still PASSES — the
      grounding check is skipped when there are no tokens on either side.
  C3  `edit alpha.md` / `edit beta.md` with a context naming neither file is
      `ungrounded`.
  C4  every M117 bad-fixture case still rejected with its same reason.
  C5  admission wiring: the gate feeds anchor session_context +
      session_context_before into option_quality, so the sibling pair reaches
      the consult when the context names the file and is suppressed
      (`ungrounded`) when it does not.
  C6  option_quality stays pure — no model call, no DB, no logging.
"""
from __future__ import annotations

import importlib.util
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


def _load_m117_bad_cases():
    path = os.path.join(os.path.dirname(__file__), "test_m117_option_quality.py")
    spec = importlib.util.spec_from_file_location("_m117_option_quality", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return list(mod.BAD_CASES)


M117_BAD_CASES = _load_m117_bad_cases()

PAIR_LABELS = ["edit MEMORY.md", "edit MEMORY.md.bak"]
PAIR_OBJECTIVE = "Can you so 9b 7c on conductor?"
PAIR_CONTEXT = "assistant: I opened MEMORY.md and compared its entries"


def _opts(labels):
    return [{"id": "opt-%d" % (i + 1), "label": lab}
            for i, lab in enumerate(labels)]


# ---------------------------------------------------------------------------
# C1 — sibling-file pair grounded by context
# ---------------------------------------------------------------------------

def test_c1_sibling_pair_grounded_by_context():
    ok, reason = dec.option_quality(
        _opts(PAIR_LABELS), PAIR_OBJECTIVE, PAIR_CONTEXT)
    assert (ok, reason) == (True, "")


def test_c1_sibling_pair_without_context_is_ungrounded():
    # Baseline: without the context the pair is rejected (M117 behaviour).
    ok, reason = dec.option_quality(_opts(PAIR_LABELS), PAIR_OBJECTIVE)
    assert (ok, reason) == (False, "ungrounded")


# ---------------------------------------------------------------------------
# C2 — empty objective AND empty context skips grounding
# ---------------------------------------------------------------------------

def test_c2_empty_objective_and_context_skips_grounding():
    ok, reason = dec.option_quality(_opts(PAIR_LABELS), "", "")
    assert (ok, reason) == (True, "")


# ---------------------------------------------------------------------------
# C3 — context that names neither file does not ground
# ---------------------------------------------------------------------------

def test_c3_context_naming_neither_file_is_ungrounded():
    ok, reason = dec.option_quality(
        _opts(["edit alpha.md", "edit beta.md"]),
        "draft the release announcement",
        "quarterly budget spreadsheet review")
    assert (ok, reason) == (False, "ungrounded")


# ---------------------------------------------------------------------------
# C4 — every M117 bad-fixture case still rejected with the same reason
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("labels,objective,expected", M117_BAD_CASES)
def test_c4_m117_bad_fixtures_unchanged(labels, objective, expected):
    ok, reason = dec.option_quality(_opts(labels), objective)
    assert ok is False
    assert reason == expected
    # And with a context that does not name any label artifact, still the same.
    ok2, reason2 = dec.option_quality(
        _opts(labels), objective, "quarterly budget spreadsheet review")
    assert ok2 is False
    assert reason2 == expected


# ---------------------------------------------------------------------------
# C5 — admission gate wiring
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


_TEXT = ("Option A: edit MEMORY.md\n"
         "Option B: edit MEMORY.md.bak")


def test_c5_gate_uses_anchor_context(_fresh, monkeypatch):
    monkeypatch.setattr(dec, "session_anchor", lambda sid, db_path="": {
        "final_objective": PAIR_OBJECTIVE,
        "rolling_task": "",
        "session_context": PAIR_CONTEXT})
    monkeypatch.setattr(dec, "session_context_before",
                        lambda *a, **k: "")
    events, hits = _capture(monkeypatch)

    dmt.on_terminal_output("m118-ctx", "terminal", _TEXT)

    assert len(hits) == 1, events
    assert not any(f.get("reason", "").startswith("option_quality:")
                   for n, f in events if n == "midturn_suppressed"), events


def test_c5_gate_uses_surrounding_context(_fresh, monkeypatch):
    monkeypatch.setattr(dec, "session_anchor", lambda sid, db_path="": {
        "final_objective": PAIR_OBJECTIVE,
        "rolling_task": "",
        "session_context": ""})
    monkeypatch.setattr(dec, "session_context_before",
                        lambda *a, **k: PAIR_CONTEXT)
    events, hits = _capture(monkeypatch)

    dmt.on_terminal_output("m118-sctx", "terminal", _TEXT)

    assert len(hits) == 1, events
    assert not any(f.get("reason", "").startswith("option_quality:")
                   for n, f in events if n == "midturn_suppressed"), events


def test_c5_gate_suppresses_when_context_names_neither(_fresh, monkeypatch):
    monkeypatch.setattr(dec, "session_anchor", lambda sid, db_path="": {
        "final_objective": PAIR_OBJECTIVE,
        "rolling_task": "",
        "session_context": ""})
    monkeypatch.setattr(dec, "session_context_before",
                        lambda *a, **k: "")
    events, hits = _capture(monkeypatch)

    dmt.on_terminal_output("m118-none", "terminal", _TEXT)

    assert hits == []
    sup = [f for n, f in events if n == "midturn_suppressed"]
    assert sup and sup[-1].get("reason") == "option_quality:ungrounded", events


# ---------------------------------------------------------------------------
# C6 — option_quality stays pure
# ---------------------------------------------------------------------------

def test_c6_option_quality_is_pure(monkeypatch):
    def _boom(*a, **k):
        raise AssertionError("option_quality must not touch model/DB/logging")

    for attr in ("call_backend", "session_anchor", "session_context_before",
                 "_db_path", "_log"):
        if hasattr(dec, attr):
            monkeypatch.setattr(dec, attr, _boom)
    if hasattr(dmt, "_log"):
        monkeypatch.setattr(dmt, "_log", _boom)

    ok, reason = dec.option_quality(
        _opts(PAIR_LABELS), PAIR_OBJECTIVE, PAIR_CONTEXT)
    assert (ok, reason) == (True, "")
