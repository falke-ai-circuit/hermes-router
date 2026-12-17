"""M87b — the tool loop closes with an answer instead of returning empty.

PINS (bite at BASE 5869124: no closing call, cap returns "")
    B1  cap with no text -> ONE closing call with tools=None asks for the
        answer; reply text returned with reason ok.
    B2  a text answer already returned -> no closing call (1 _chat call).
    B3  a substantive (>= SHORT_TEXT_MIN) last_text at cap is returned
        instead of "" (no extra call).
    B4  the closing call raising returns the previous result, never raises.
    B5  deadline spent (remaining <= CLOSE_MIN_S) skips the closing call.
    B6  knob 0 -> unchanged ("", "empty", []) and _chat never called.
"""
from __future__ import annotations

import json
import os
import sys

import pytest

_p = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _p not in sys.path:
    sys.path.insert(0, _p)

from hermes_router import unc_tools  # noqa: E402


ASK = "Audit /opt/data/repo for the fix."


def _cfg(**over):
    base = {
        "unc_lane_tools": 2,
        "unc_lane_tools_workdir": "/tmp/unc_tools_test_m87b",
        "unc_lane_tools_output_chars": 4000,
    }
    base.update(over)
    return base


@pytest.fixture()
def cfg(monkeypatch, tmp_path):
    box = {"v": _cfg(unc_lane_tools_workdir=str(tmp_path / "root"))}
    monkeypatch.setattr(unc_tools, "_section", lambda: box["v"])
    yield box


class _FakeClock:
    def __init__(self):
        self.now = 0.0

    def monotonic(self):
        return self.now


def _tool_call_msg(idx):
    return {"content": "", "tool_calls": [{
        "id": "c%d" % idx, "type": "function",
        "function": {"name": "terminal",
                     "arguments": json.dumps({"command": "true"})}}]}


# --------------------------------------------------------------------------- #
# B1 — cap with no text makes ONE closing call without tools
# --------------------------------------------------------------------------- #

@pytest.mark.local_exec
def test_cap_with_no_text_makes_one_closing_call_without_tools(cfg, monkeypatch):
    cfg["v"]["unc_lane_tools"] = 2
    calls = []
    events = []

    def fake_chat(messages, *, tools=None, session_id=""):
        calls.append({"tools": tools, "messages": json.loads(json.dumps(messages))})
        if tools is None:
            return {"content": "CLOSING ANSWER", "tool_calls": None}, "ok"
        return _tool_call_msg(len(calls)), "ok"

    monkeypatch.setattr(unc_tools, "_chat", fake_chat)
    text, reason, artifacts = unc_tools.run_loop(
        "audit", "m87b-b1", deadline_s=30,
        log=lambda event, **f: events.append((event, f)))
    assert (text, reason) == ("CLOSING ANSWER", "ok")
    assert artifacts == []
    assert len(calls) == 3  # 2 armed steps + 1 closing call
    assert calls[-1]["tools"] is None
    assert any(m.get("role") == "user" and m.get("content") == unc_tools.CLOSE_PROMPT
               for m in calls[-1]["messages"])
    closed = [f for e, f in events if e == "unc_tools_closed"]
    assert closed == [{"chars": len("CLOSING ANSWER"), "session_id": "m87b-b1"}]


# --------------------------------------------------------------------------- #
# B2 — no closing call when a text answer already returned
# --------------------------------------------------------------------------- #

def test_no_closing_call_when_a_text_answer_already_returned(cfg, monkeypatch):
    cfg["v"]["unc_lane_tools"] = 3
    calls = {"n": 0}

    def fake_chat(messages, *, tools=None, session_id=""):
        calls["n"] += 1
        return {"content": "FINAL ANSWER", "tool_calls": None}, "ok"

    monkeypatch.setattr(unc_tools, "_chat", fake_chat)
    text, reason, _arts = unc_tools.run_loop("audit", "m87b-b2", deadline_s=30)
    assert (text, reason) == ("FINAL ANSWER", "ok")
    assert calls["n"] == 1


# --------------------------------------------------------------------------- #
# B3 — non-empty last_text at cap is returned instead of ""
# --------------------------------------------------------------------------- #

@pytest.mark.local_exec
def test_last_text_is_returned_at_cap_instead_of_empty(cfg, monkeypatch):
    cfg["v"]["unc_lane_tools"] = 1
    calls = {"n": 0}
    long_text = "PARTIAL FINDINGS " * 40  # >= SHORT_TEXT_MIN

    def fake_chat(messages, *, tools=None, session_id=""):
        calls["n"] += 1
        return {"content": long_text, "tool_calls": [{
            "id": "c1", "type": "function",
            "function": {"name": "terminal",
                         "arguments": json.dumps({"command": "true"})}}]}, "ok"

    monkeypatch.setattr(unc_tools, "_chat", fake_chat)
    text, reason, _arts = unc_tools.run_loop("audit", "m87b-b3", deadline_s=30)
    assert (text, reason) == (long_text, "steps")
    assert calls["n"] == 1, "substantive last_text preferred over an extra closing call"


# --------------------------------------------------------------------------- #
# B4 — closing call exception returns previous result, no raise
# --------------------------------------------------------------------------- #

@pytest.mark.local_exec
def test_closing_call_exception_returns_empty_no_raise(cfg, monkeypatch):
    cfg["v"]["unc_lane_tools"] = 1
    calls = []
    events = []

    def fake_chat(messages, *, tools=None, session_id=""):
        calls.append(tools)
        if tools is None:
            raise RuntimeError("closing client exploded")
        return _tool_call_msg(len(calls)), "ok"

    monkeypatch.setattr(unc_tools, "_chat", fake_chat)
    text, reason, artifacts = unc_tools.run_loop(
        "audit", "m87b-b4", deadline_s=30,
        log=lambda event, **f: events.append((event, f)))
    assert text == ""
    assert reason == "steps"
    assert artifacts == []
    assert len(calls) == 2
    assert calls[-1] is None
    closed = [f for e, f in events if e == "unc_tools_closed"]
    assert closed == [{"chars": 0, "session_id": "m87b-b4"}]


# --------------------------------------------------------------------------- #
# B5 — deadline spent skips the closing call
# --------------------------------------------------------------------------- #

def test_deadline_spent_skips_closing_call(cfg, monkeypatch):
    cfg["v"]["unc_lane_tools"] = 5
    clk = _FakeClock()
    monkeypatch.setattr(unc_tools, "time", clk)
    calls = {"n": 0}

    def fake_chat(messages, *, tools=None, session_id=""):
        calls["n"] += 1
        clk.now += 5.0
        return _tool_call_msg(calls["n"]), "ok"

    monkeypatch.setattr(unc_tools, "_chat", fake_chat)
    text, reason, _arts = unc_tools.run_loop("audit", "m87b-b5", deadline_s=1.0)
    assert reason == "deadline"
    assert text == ""
    assert calls["n"] == 1, "no closing call once the deadline is spent"


# --------------------------------------------------------------------------- #
# B6 — knob 0 unchanged
# --------------------------------------------------------------------------- #

def test_knob_zero_unchanged(cfg, monkeypatch):
    cfg["v"]["unc_lane_tools"] = 0
    calls = []

    def fake_chat(*a, **k):
        calls.append(1)
        return {"content": "SHOULD NOT RUN"}, "ok"

    monkeypatch.setattr(unc_tools, "_chat", fake_chat)
    text, reason, artifacts = unc_tools.run_loop("audit", "m87b-b6", deadline_s=30)
    assert (text, reason, artifacts) == ("", "empty", [])
    assert calls == []
