"""M87c — a short `last_text` at the cap must not block the closing call.

PINS (the short-text pins bite at BASE 05e8cef: the gate on `not last_text.strip()`
meant a 132/205-char progress stub was returned as the whole turn)
    C1  cap hit with a short (205-char) last_text -> closing call made, its
        text replaces the stub and reason is ok.
    C2  a substantive (>= SHORT_TEXT_MIN) last_text at the cap skips the
        closing call (no extra _chat call).
    C3  threshold boundary: exactly SHORT_TEXT_MIN chars -> no closing call;
        one char fewer -> closing call.
    C4  short stub + empty closing reply -> stub text and reason unchanged.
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


def _cfg(**over):
    base = {
        "unc_lane_tools": 1,
        "unc_lane_tools_workdir": "/tmp/unc_tools_test_m87c",
        "unc_lane_tools_output_chars": 4000,
    }
    base.update(over)
    return base


@pytest.fixture()
def cfg(monkeypatch, tmp_path):
    box = {"v": _cfg(unc_lane_tools_workdir=str(tmp_path / "root"))}
    monkeypatch.setattr(unc_tools, "_section", lambda: box["v"])
    yield box


def _tool_call_msg(idx, content):
    return {"content": content, "tool_calls": [{
        "id": "c%d" % idx, "type": "function",
        "function": {"name": "terminal",
                     "arguments": json.dumps({"command": "true"})}}]}


# --------------------------------------------------------------------------- #
# C1 — short last_text at cap still makes the closing call
# --------------------------------------------------------------------------- #

@pytest.mark.local_exec
def test_short_last_text_still_makes_the_closing_call(cfg, monkeypatch):
    cfg["v"]["unc_lane_tools"] = 1
    stub = ("I am still reading the files. " * 10)[:205]
    closing_text = "FULL CLOSING ANSWER " * 80
    calls = []

    def fake_chat(messages, *, tools=None, session_id=""):
        calls.append({"tools": tools})
        if tools is None:
            return {"content": closing_text, "tool_calls": None}, "ok"
        return _tool_call_msg(len(calls), stub), "ok"

    monkeypatch.setattr(unc_tools, "_chat", fake_chat)
    text, reason, _arts = unc_tools.run_loop("audit", "m87c-c1", deadline_s=30)
    assert len(stub) == 205
    assert reason == "ok"
    assert text == closing_text
    assert len(calls) == 2
    assert calls[-1]["tools"] is None


# --------------------------------------------------------------------------- #
# C2 — long last_text at cap skips the closing call
# --------------------------------------------------------------------------- #

@pytest.mark.local_exec
def test_long_last_text_at_cap_skips_closing_call(cfg, monkeypatch):
    cfg["v"]["unc_lane_tools"] = 1
    long_text = "y" * 600
    calls = {"n": 0}

    def fake_chat(messages, *, tools=None, session_id=""):
        calls["n"] += 1
        return _tool_call_msg(calls["n"], long_text), "ok"

    monkeypatch.setattr(unc_tools, "_chat", fake_chat)
    text, reason, _arts = unc_tools.run_loop("audit", "m87c-c2", deadline_s=30)
    assert (text, reason) == (long_text, "steps")
    assert calls["n"] == 1


# --------------------------------------------------------------------------- #
# C3 — threshold boundary
# --------------------------------------------------------------------------- #

@pytest.mark.local_exec
@pytest.mark.parametrize("length,expect_closing", [
    (600, False),  # == SHORT_TEXT_MIN
    (599, True),   # one char under the threshold
])
def test_threshold_boundary(cfg, monkeypatch, length, expect_closing):
    cfg["v"]["unc_lane_tools"] = 1
    body = "z" * length
    calls = []

    def fake_chat(messages, *, tools=None, session_id=""):
        calls.append("closing" if tools is None else "open")
        if tools is None:
            return {"content": "CLOSED", "tool_calls": None}, "ok"
        return _tool_call_msg(len(calls), body), "ok"

    monkeypatch.setattr(unc_tools, "_chat", fake_chat)
    text, reason, _arts = unc_tools.run_loop(
        "audit", "m87c-c3-%d" % length, deadline_s=30)
    if expect_closing:
        assert calls == ["open", "closing"]
        assert (text, reason) == ("CLOSED", "ok")
    else:
        assert calls == ["open"]
        assert (text, reason) == (body, "steps")


# --------------------------------------------------------------------------- #
# C4 — short stub + empty closing reply keeps the stub
# --------------------------------------------------------------------------- #

@pytest.mark.local_exec
def test_short_text_and_empty_closing_keeps_the_stub(cfg, monkeypatch):
    cfg["v"]["unc_lane_tools"] = 1
    stub = "s" * 132
    calls = {"n": 0}

    def fake_chat(messages, *, tools=None, session_id=""):
        calls["n"] += 1
        if tools is None:
            return {"content": "", "tool_calls": None}, "ok"
        return _tool_call_msg(calls["n"], stub), "ok"

    monkeypatch.setattr(unc_tools, "_chat", fake_chat)
    text, reason, _arts = unc_tools.run_loop("audit", "m87c-c4", deadline_s=30)
    assert calls["n"] == 2, "closing call was made"
    assert text == stub
    assert reason == "steps"
