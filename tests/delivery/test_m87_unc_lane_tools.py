"""M87 — the unc lane gets a bounded tool loop in the PRE render (knob off).

PINS (must bite at BASE c79fe3d: `unc_tools` and `router.chat` do not exist)
    P1  knob 0 -> run_pre_render drives the plain router.call path, no tools.
    P2  loop executes a scripted tool_call, feeds the result back; second
        response has no tool_calls -> final text, reason ok.
    P3  step cap stops the loop; reason steps.
    P4  deadline stops the loop; reason deadline.
    P5  write_file outside the workdir is refused; file not created.
    P6  read_file outside the workdir is allowed.
    P7  terminal runs with cwd == workdir.
    P8  tool exception is fed back as the tool result string; loop continues.
    P9  chat() sends tools + tool_choice=auto only when tools non-empty.
    P10 run_loop never raises (client raises -> reason exception:<type>).
    P11 tool output truncation carries an omitted count.
"""
from __future__ import annotations

import json
import os
import sys

import pytest

_p = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _p not in sys.path:
    sys.path.insert(0, _p)

from hermes_router import pre_render, router, unc_tools  # noqa: E402

ASK = "Audit /opt/data/repo for the fix."


def _cfg(**over):
    base = {
        "pre_render_enabled": True,
        "pre_render_injection": "system",
        "pre_render_ceiling_s": 45,
        "pre_render_prompt_chars": 12000,
        "persona_card_chars": 2500,
        "render_prev_chars": 0,
        "pre_render_gate_wait_s": 0,
        "unc_lane_tools": 3,
        "unc_lane_tools_workdir": "/tmp/unc_tools_test_default",
        "unc_lane_tools_output_chars": 4000,
    }
    base.update(over)
    return base


@pytest.fixture()
def cfg(monkeypatch, tmp_path):
    box = {"v": _cfg(unc_lane_tools_workdir=str(tmp_path / "root"))}
    monkeypatch.setattr(unc_tools, "_section", lambda: box["v"])
    monkeypatch.setattr(pre_render, "_section", lambda: box["v"])
    pre_render.clear_state()
    yield box
    pre_render.clear_state()


class _FakeClock:
    def __init__(self):
        self.now = 0.0

    def monotonic(self):
        return self.now


# --------------------------------------------------------------------------- #
# P1 — knob 0 => plain router.call path, payload unchanged, never tools
# --------------------------------------------------------------------------- #

def test_knob_zero_plain_router_call(cfg, monkeypatch):
    cfg["v"]["unc_lane_tools"] = 0
    sid = "m87-knob0"
    seen = {}

    def fake_call(prompt, **kw):
        seen["prompt"] = prompt
        seen["kw"] = kw
        return "PLAIN RENDER"

    monkeypatch.setattr(router, "call", fake_call)
    monkeypatch.setattr(pre_render, "gate_detected", lambda s, a: (True, "flagged"))
    monkeypatch.setattr(pre_render, "_turn_id", lambda s: 1)
    chat_calls = []
    monkeypatch.setattr(unc_tools, "_chat",
                        lambda *a, **k: chat_calls.append(1) or ({}, "x"))

    env = pre_render.run_pre_render(sid, ASK)
    assert env.get("render") == "PLAIN RENDER"
    assert "prompt" in seen
    assert seen["prompt"] == pre_render.render_input_parts(ASK)[0]
    assert "tools" not in seen["kw"]
    assert chat_calls == [], "knob 0 must never reach the tool loop"


# --------------------------------------------------------------------------- #
# P2 — scripted tool_call is executed and its result fed back
# --------------------------------------------------------------------------- #

def test_loop_executes_tool_and_feeds_result_back(cfg, tmp_path, monkeypatch):
    cfg["v"]["unc_lane_tools"] = 3
    target = tmp_path / "outside.txt"
    target.write_text("OUTSIDE_CONTENT_XYZ", encoding="utf-8")
    script = [
        {"content": "", "tool_calls": [{
            "id": "call_1", "type": "function",
            "function": {"name": "read_file",
                         "arguments": json.dumps({"path": str(target)})}}]},
        {"content": "FINAL ANSWER", "tool_calls": None},
    ]
    seen_msgs = []

    def fake_chat(messages, *, tools=None, session_id=""):
        seen_msgs.append(json.loads(json.dumps(messages)))
        assert isinstance(tools, list) and len(tools) == 4
        return script.pop(0), "ok"

    monkeypatch.setattr(unc_tools, "_chat", fake_chat)
    text, reason, artifacts = unc_tools.run_loop("audit", "m87-p2", deadline_s=30)
    assert (text, reason) == ("FINAL ANSWER", "ok")
    assert artifacts == []
    assert len(seen_msgs) == 2
    second = seen_msgs[1]
    assert second[0] == {"role": "user", "content": "audit"}
    assert any(m.get("role") == "assistant" and m.get("tool_calls")
               for m in second)
    tool_msgs = [m for m in second if m.get("role") == "tool"]
    assert len(tool_msgs) == 1
    assert tool_msgs[0]["tool_call_id"] == "call_1"
    assert "OUTSIDE_CONTENT_XYZ" in tool_msgs[0]["content"]


# --------------------------------------------------------------------------- #
# P3 — step cap stops the loop
# --------------------------------------------------------------------------- #

@pytest.mark.local_exec
def test_step_cap_stops_loop(cfg, monkeypatch):
    cfg["v"]["unc_lane_tools"] = 2
    calls = {"n": 0}

    def fake_chat(messages, *, tools=None, session_id=""):
        calls["n"] += 1
        return {"content": "", "tool_calls": [{
            "id": "c%d" % calls["n"], "type": "function",
            "function": {"name": "terminal",
                         "arguments": json.dumps({"command": "true"})}}]}, "ok"

    monkeypatch.setattr(unc_tools, "_chat", fake_chat)
    text, reason, _arts = unc_tools.run_loop("audit", "m87-p3", deadline_s=30)
    assert reason == "steps"
    assert text == ""
    # m87b: two armed steps plus ONE closing call (tools=None), which returns
    # no text here, so the previous result ("", "steps") is kept.
    assert calls["n"] == 3


# --------------------------------------------------------------------------- #
# P4 — deadline stops the loop
# --------------------------------------------------------------------------- #

def test_deadline_stops_loop(cfg, monkeypatch):
    cfg["v"]["unc_lane_tools"] = 5
    clk = _FakeClock()
    monkeypatch.setattr(unc_tools, "time", clk)

    def fake_chat(messages, *, tools=None, session_id=""):
        clk.now += 5.0
        return {"content": "", "tool_calls": [{
            "id": "c1", "type": "function",
            "function": {"name": "read_file",
                         "arguments": json.dumps({"path": "/etc/hostname"})}}]}, "ok"

    monkeypatch.setattr(unc_tools, "_chat", fake_chat)
    text, reason, _arts = unc_tools.run_loop("audit", "m87-p4", deadline_s=1.0)
    assert reason == "deadline"
    assert text == ""


# --------------------------------------------------------------------------- #
# P5 — write_file outside the workdir is refused
# --------------------------------------------------------------------------- #

def test_write_file_outside_workdir_refused(cfg, tmp_path):
    workdir = str(tmp_path / "wd")
    os.makedirs(workdir, exist_ok=True)
    outside = tmp_path / "escape.txt"
    res = unc_tools.execute("write_file",
                            {"path": str(outside), "content": "nope"},
                            workdir, 5)
    assert res.startswith("error:")
    assert not outside.exists()
    traversal = tmp_path / "escape2.txt"
    res2 = unc_tools.execute(
        "write_file",
        {"path": os.path.join(workdir, "..", "escape2.txt"), "content": "nope"},
        workdir, 5)
    assert res2.startswith("error:")
    assert not traversal.exists()


# --------------------------------------------------------------------------- #
# P6 — read_file outside the workdir is allowed
# --------------------------------------------------------------------------- #

def test_read_file_outside_workdir_allowed(cfg, tmp_path):
    workdir = str(tmp_path / "wd")
    os.makedirs(workdir, exist_ok=True)
    target = tmp_path / "outside.txt"
    target.write_text("REPO_SOURCE_BYTES", encoding="utf-8")
    res = unc_tools.execute("read_file", {"path": str(target)}, workdir, 5)
    assert "REPO_SOURCE_BYTES" in res
    assert not res.startswith("error:")


# --------------------------------------------------------------------------- #
# P7 — terminal runs with cwd == workdir
# --------------------------------------------------------------------------- #

@pytest.mark.local_exec
def test_terminal_cwd_is_workdir(cfg, tmp_path):
    workdir = str(tmp_path / "wd")
    os.makedirs(workdir, exist_ok=True)
    res = unc_tools.execute("terminal", {"command": "pwd"}, workdir, 10)
    assert res.strip() == os.path.realpath(workdir)


# --------------------------------------------------------------------------- #
# P8 — a tool exception is fed back as the tool result string
# --------------------------------------------------------------------------- #

def test_tool_exception_fed_back_and_loop_continues(cfg, monkeypatch):
    cfg["v"]["unc_lane_tools"] = 3
    script = [
        {"content": "", "tool_calls": [{
            "id": "boom_1", "type": "function",
            "function": {"name": "read_file",
                         "arguments": json.dumps({"path": "/nope"})}}]},
        {"content": "RECOVERED", "tool_calls": []},
    ]
    seen = []

    pkgs = {"ok": {"id": "q"}, "bad": {"acc": "re"}}

    def fake_chat(messages, *, tools=None, session_id=""):
        seen.append(json.loads(json.dumps(messages)))
        return script.pop(0), "ok"

    monkeypatch.setattr(unc_tools, "_chat", fake_chat)

    def _boom(name, args, workdir, budget_s):
        raise RuntimeError("tool exploded")

    monkeypatch.setattr(unc_tools, "_execute", _boom)
    text, reason, _arts = unc_tools.run_loop("audit", "m87-p8", deadline_s=30)
    assert (text, reason) == ("RECOVERED", "ok")
    tool_msgs = [m for m in seen[1] if m.get("role") == "tool"]
    assert len(tool_msgs) == 1
    assert tool_msgs[0]["content"].startswith("error:")
    assert "tool exploded" in tool_msgs[0]["content"]


# --------------------------------------------------------------------------- #
# P9 — chat() sends tools + tool_choice only when tools non-empty
# --------------------------------------------------------------------------- #

def test_chat_tools_payload_only_when_non_empty(monkeypatch):
    monkeypatch.setattr(router, "_chain_entries", lambda: [
        {"name": "m", "url": "http://example.invalid/v1", "model": "mm"}])
    captured = []

    def fake_http(entry, payload, **kw):
        captured.append(json.loads(json.dumps(payload)))
        return {"choices": [{"message": {"content": "hi"}}]}, ""

    monkeypatch.setattr(router, "_entry_http", fake_http)
    msgs = [{"role": "user", "content": "hello"}]

    msg, reason = router.chat(msgs, session_id="m87-p9")
    assert reason == "ok" and msg == {"content": "hi"}
    assert "tools" not in captured[0]
    assert "tool_choice" not in captured[0]

    tools = [{"type": "function",
              "function": {"name": "read_file", "parameters": {}}}]
    msg2, reason2 = router.chat(msgs, tools=tools, session_id="m87-p9")
    assert reason2 == "ok" and msg2 == {"content": "hi"}
    assert captured[1]["tools"] == tools
    assert captured[1]["tool_choice"] == "auto"


# --------------------------------------------------------------------------- #
# P10 — run_loop never raises
# --------------------------------------------------------------------------- #

def test_run_loop_never_raises(cfg, monkeypatch):
    cfg["v"]["unc_lane_tools"] = 3

    def _explode(*a, **k):
        raise RuntimeError("client exploded")

    monkeypatch.setattr(unc_tools, "_chat", _explode)
    text, reason, artifacts = unc_tools.run_loop("audit", "m87-p10", deadline_s=30)
    assert text == ""
    assert reason == "exception:RuntimeError"
    assert artifacts == []


# --------------------------------------------------------------------------- #
# P11 — tool output truncation carries an omitted count
# --------------------------------------------------------------------------- #

def test_truncation_carries_omitted_count(cfg, tmp_path):
    cfg["v"]["unc_lane_tools_output_chars"] = 100
    workdir = str(tmp_path / "wd")
    os.makedirs(workdir, exist_ok=True)
    big = tmp_path / "big.txt"
    big.write_text("A" * 400 + "B" * 600, encoding="utf-8")
    res = unc_tools.execute("read_file", {"path": str(big)}, workdir, 5)
    assert "900 characters omitted" in res
    assert len(res) <= 100
