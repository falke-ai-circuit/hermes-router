"""M108 — the unc tool loop's closing call keeps the RENDER/1 contract.

PINS (bite at BASE cae59e9: `close_prompt` does not exist)
    P1  knob off -> close_prompt() == CLOSE_PROMPT (byte-identical).
    P2  knob on -> prompt names VERSION, every FIELDS label, and BODY.
    P3  knob on -> prompt does NOT contain "plain text".
    P4  run_loop's closing call is still tools=None and emits unc_tools_closed.
    P5  close_prompt() never raises: armed check raising -> CLOSE_PROMPT.
"""
from __future__ import annotations

import json
import os
import sys

import pytest

_p = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _p not in sys.path:
    sys.path.insert(0, _p)

from hermes_router import pre_render, unc_template, unc_tools  # noqa: E402


@pytest.fixture()
def knob(monkeypatch):
    state = {"v": {}}
    monkeypatch.setattr(pre_render, "_section", lambda: state["v"])
    return state


def test_p1_knob_off_returns_close_prompt_byte_identical(knob):
    assert unc_tools.close_prompt() == unc_tools.CLOSE_PROMPT


def test_p2_knob_on_names_version_fields_and_body(knob):
    knob["v"]["unc_template"] = True
    prompt = unc_tools.close_prompt()
    assert unc_template.VERSION in prompt
    for label in unc_template.FIELDS:
        assert label in prompt
    assert unc_template.BODY_FIELD in prompt


def test_p3_knob_on_does_not_say_plain_text(knob):
    knob["v"]["unc_template"] = True
    assert "plain text" not in unc_tools.close_prompt()


@pytest.fixture()
def loop_cfg(monkeypatch, tmp_path):
    box = {"v": {
        "unc_lane_tools": 1,
        "unc_lane_tools_workdir": str(tmp_path / "root"),
        "unc_lane_tools_output_chars": 4000,
    }}
    monkeypatch.setattr(unc_tools, "_section", lambda: box["v"])
    return box


@pytest.mark.local_exec
def test_p4_closing_call_tools_none_and_emits_closed(loop_cfg, monkeypatch):
    calls = []
    events = []

    def fake_chat(messages, *, tools=None, session_id=""):
        calls.append({"tools": tools, "messages": json.loads(json.dumps(messages))})
        if tools is None:
            return {"content": "RENDER/1 CLOSED ANSWER", "tool_calls": None}, "ok"
        return {"content": "", "tool_calls": [{
            "id": "c1", "type": "function",
            "function": {"name": "terminal",
                         "arguments": json.dumps({"command": "true"})}}]}, "ok"

    monkeypatch.setattr(unc_tools, "_chat", fake_chat)
    text, reason, artifacts = unc_tools.run_loop(
        "audit", "m108-p4", deadline_s=30,
        log=lambda event, **f: events.append((event, f)))
    assert (text, reason) == ("RENDER/1 CLOSED ANSWER", "ok")
    assert artifacts == []
    assert len(calls) == 2
    assert calls[-1]["tools"] is None
    assert any(m.get("role") == "user"
               and m.get("content") == unc_tools.close_prompt()
               and m.get("content") == unc_tools.CLOSE_PROMPT
               for m in calls[-1]["messages"])
    closed = [f for e, f in events if e == "unc_tools_closed"]
    assert closed == [{"chars": len("RENDER/1 CLOSED ANSWER"),
                       "session_id": "m108-p4"}]


def test_p5_armed_check_raising_returns_close_prompt(monkeypatch):
    def boom():
        raise RuntimeError("armed check exploded")

    monkeypatch.setattr(pre_render, "unc_template_enabled", boom)
    assert unc_tools.close_prompt() == unc_tools.CLOSE_PROMPT
