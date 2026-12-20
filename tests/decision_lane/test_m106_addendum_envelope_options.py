"""M106 addendum — options can also come from the envelope context.

When the scanned delta yields no admitted option set, extraction falls back to
the envelope's own context in order: the user ask (final_objective / current
user turn), surrounding_context, then session_context. The delta still wins
when it carries options; the compass (final_objective + prompt order) stays.
"""
from __future__ import annotations

import os
import sys

import pytest

PLUGIN_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PARENT_DIR = os.path.dirname(PLUGIN_DIR)
for _p in (PLUGIN_DIR, PARENT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from hermes_router import decision  # noqa: E402
from hermes_router import decision_midturn as dm  # noqa: E402

ASK_INLINE = (
    "I have to choose the router's decision-lane seam. "
    "Option A: keep the midturn advisory at the turn boundary only. "
    "Option B: run the advisory at every tool call instead. "
    "Which option should I take, and why?"
)


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    dm.reset_midturn()
    monkeypatch.setattr(dm, "_cfg", lambda: {})
    monkeypatch.setattr(dm, "_mode", lambda cfg: "on")
    monkeypatch.setattr(dm, "_instinct_fire", lambda *a, **k: None)
    yield
    dm.reset_midturn()


def _capture(monkeypatch):
    events = []
    hits = []

    def fake_log(session_id, name, **fields):
        events.append((name, fields))

    def fake_hit(session_id, tool_name, text, opts, cfg, mode, seam=None):
        hits.append((session_id, tool_name, text, list(opts), seam))
    monkeypatch.setattr(dm, "_log", fake_log)
    monkeypatch.setattr(dm, "_handle_hit", fake_hit)
    return events, hits


def _patch_anchor(monkeypatch, anchor):
    monkeypatch.setattr(decision, "session_anchor",
                        lambda sid, db_path="": dict(anchor))


def test_fallback_reads_original_ask_on_non_ask_turn(monkeypatch):
    _patch_anchor(monkeypatch, {
        "final_objective": ASK_INLINE,
        "rolling_task": "continue the task",
        "session_context": "user: continue\nassistant: ok",
    })
    monkeypatch.setattr(decision, "session_last_user",
                        lambda *a, **k: "continue the task")
    events, hits = _capture(monkeypatch)

    dm.on_terminal_output("m106-fb", "terminal", "build ok, 3 files changed")

    assert len(hits) == 1, hits
    opts = hits[0][3]
    assert len(opts) >= 2, opts
    assert opts[0].startswith("keep the midturn advisory")
    assert opts[1].startswith("run the advisory")
    src = [f for n, f in events
           if n == "midturn_fork_source" and f.get("source") == "ask"]
    assert src and src[0]["options"] >= 2, events


def test_delta_wins_when_both_present(monkeypatch):
    _patch_anchor(monkeypatch, {
        "final_objective": ASK_INLINE,
        "rolling_task": "continue the task",
        "session_context": "user: continue\nassistant: ok",
    })
    monkeypatch.setattr(decision, "session_last_user",
                        lambda *a, **k: "continue the task")
    events, hits = _capture(monkeypatch)
    delta = "Quick fork. Option A: alpha path. Option B: beta path."

    dm.on_terminal_output("m106-delta", "terminal", delta)

    assert len(hits) == 1, hits
    opts = hits[0][3]
    assert opts[0].startswith("alpha path"), opts
    assert opts[1].startswith("beta path"), opts
    assert "keep the midturn advisory" not in " ".join(opts)
    assert hits[0][2] == delta
    assert not any(n == "midturn_fork_source" and f.get("source") == "ask"
                    for n, f in events)


def test_fallback_source_order_ask_then_sctx_then_history(monkeypatch):
    sctx_fork = "Option A: sctx zero. Option B: sctx one."
    hist_fork = "user: I have a fork. Option A: hist zero. Option B: hist one."
    monkeypatch.setattr(decision, "session_context_before",
                        lambda *a, **k: sctx_fork)

    _patch_anchor(monkeypatch, {
        "final_objective": ASK_INLINE,
        "rolling_task": "",
        "session_context": hist_fork,
    })
    monkeypatch.setattr(decision, "session_last_user", lambda *a, **k: "")
    opts, src, _txt = dm._envelope_option_fallback(
        "m106-order", {"frame_context_chars": 500})
    assert src == "ask" and opts[0].startswith("keep the midturn advisory")

    _patch_anchor(monkeypatch, {
        "final_objective": "",
        "rolling_task": "",
        "session_context": hist_fork,
    })
    opts, src, _txt = dm._envelope_option_fallback(
        "m106-order", {"frame_context_chars": 500})
    assert src == "sctx" and opts[0].startswith("sctx zero")

    monkeypatch.setattr(decision, "session_context_before",
                        lambda *a, **k: "")
    opts, src, _txt = dm._envelope_option_fallback(
        "m106-order", {"frame_context_chars": 500})
    assert src == "history" and opts[0].startswith("hist zero")


def test_compass_final_objective_present_and_anchor_before_options(monkeypatch):
    _patch_anchor(monkeypatch, {
        "final_objective": ASK_INLINE,
        "rolling_task": "choose the seam",
        "session_context": "user: choose the seam",
    })
    env = decision.build_envelope(
        "m106-compass", ASK_INLINE, [], "pre", cfg=dict(decision.DEFAULTS))
    assert env["final_objective"] == ASK_INLINE
    assert len(env.get("options") or []) == 2, env.get("options")
    prompt = decision.render_prompt(env)
    assert "FINAL OBJECTIVE" in prompt
    assert prompt.index("FINAL OBJECTIVE") < prompt.index("OPTIONS START")
