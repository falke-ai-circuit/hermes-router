"""M03-08 — the 9-slot context builder (E7, E8) + D1/D2 wiring + request rows."""
from __future__ import annotations

import pytest

from hermes_router.pipeline.emit import context as C
from hermes_router.kernel.schema import context as T


def test_empty_context_has_seven_keys_and_nine_empty_leaves():
    ctx = C.empty_context()
    assert tuple(ctx) == tuple(T.CONTEXT_TOP_KEYS)
    assert len(ctx) == 7
    leaves = C.flatten(ctx)
    assert tuple(leaves) == tuple(T.CONTEXT_SLOTS)
    assert len(leaves) == 9
    assert all(v == "" for v in leaves.values())
    assert "null" not in repr(ctx)


def test_absent_values_are_empty_strings_never_none():
    out = C.build_context()
    ctx = out["context"]
    assert out["trimmed"] == []
    assert tuple(ctx) == tuple(T.CONTEXT_TOP_KEYS)
    assert all(v == "" for v in C.flatten(ctx).values())


@pytest.mark.parametrize("slot,kw,cap", [
    ("objective", "objective", T.CONTEXT_CAPS["objective"]),
    ("task", "task", T.CONTEXT_CAPS["task"]),
    ("ask", "ask", T.CONTEXT_CAPS["ask"]),
    ("history", "history", T.CONTEXT_CAPS["history"]),
    ("card.persona", "persona", T.CONTEXT_CAPS["card.persona"]),
    ("last_action.result", "last_action_result", T.CONTEXT_CAPS["last_action.result"]),
])
def test_char_caps_exact_and_recorded(slot, kw, cap):
    out = C.build_context(**{kw: "x" * (cap + 50)})
    got = C.flatten(out["context"])[slot]
    assert len(got) == cap
    assert len(out["context"].get("objective", "") if slot == "objective" else got) <= cap
    assert any(e["slot"] == slot and e["cap"] == cap for e in out["trimmed"])


def test_last_action_tool_cap_80():
    out = C.build_context(last_action_tool="t" * 100)
    assert len(out["context"]["last_action"]["tool"]) == 80
    assert out["trimmed"][0]["slot"] == "last_action.tool"


def test_procedures_name_cap_40_binds_first():
    names = "\n".join("skill%03d" % i for i in range(55))
    out = C.build_context(procedures=names)
    kept = out["context"]["card"]["procedures"].splitlines()
    assert len(kept) == 40
    assert kept == ["skill%03d" % i for i in range(40)]
    e = [x for x in out["trimmed"] if x["slot"] == "card.procedures"][0]
    assert e["names_before"] == 55 and e["names_after"] == 40


def test_procedures_char_cap_1200_binds_first():
    names = "\n".join("s" * 45 for _ in range(40))  # 40*45+39 = 1839 > 1200
    out = C.build_context(procedures=names)
    got = out["context"]["card"]["procedures"]
    assert len(got) <= 1200
    assert len(got.splitlines()) < 40
    e = [x for x in out["trimmed"] if x["slot"] == "card.procedures"][0]
    assert e["reason"] == "chars" and e["names_after"] < 40


def test_tools_chars_and_names_caps():
    many = [{"function": {"name": "tool%03d" % i}} for i in range(80)]
    out = C.build_context(tools=many)
    assert len(out["context"]["tools"].splitlines()) == 60
    assert len(out["context"]["tools"]) <= T.CONTEXT_CAPS["tools"]
    assert any(e["slot"] == "tools" for e in out["trimmed"])
    big = [{"name": "x" * 30} for _ in range(60)]
    out2 = C.build_context(tools=big)
    assert len(out2["context"]["tools"]) <= 1200
    assert len(out2["context"]["tools"].splitlines()) < 60


def test_d1_d2_readers_are_wired_and_names_only(tmp_path, monkeypatch):
    calls = []
    real_skill = C._skills.skill_names
    real_tool = C._tools.tool_names

    def spy_skill(d, **kw):
        calls.append(("skill", d))
        return real_skill(d, **kw)

    def spy_tool(t, **kw):
        calls.append(("tool", t))
        return real_tool(t, **kw)

    monkeypatch.setattr(C._skills, "skill_names", spy_skill)
    monkeypatch.setattr(C._tools, "tool_names", spy_tool)
    d = tmp_path / "skills"
    (d / "alpha").mkdir(parents=True)
    (d / "alpha" / "SKILL.md").write_text(
        "---\nname: alpha\ndescription: SECRET-DESC\n---\nbody SECRET\n")
    (d / "beta").mkdir()
    (d / "beta" / "SKILL.md").write_text(
        "---\nname: beta\ndescription: SECRET2\n---\n")
    tools = [{"type": "function", "function": {
        "name": "zebra_tool", "description": "SECRET-TOOL-DESC",
        "parameters": {"type": "object"}}}]
    out = C.build_context(skills_dir=str(d), tools=tools)
    assert ("skill", str(d)) in calls
    assert calls[-1][0] == "tool"
    got = C.flatten(out["context"])
    assert got["card.procedures"] == "alpha\nbeta"
    assert got["tools"] == "zebra_tool"
    assert "SECRET" not in repr(out["context"])
    assert "/" not in got["card.procedures"]


def test_builder_never_raises(monkeypatch):
    class Boom:
        def __str__(self):
            raise RuntimeError("boom")

        def __len__(self):
            raise RuntimeError("boom")

    def bad_reader(_d):
        raise RuntimeError("disk gone")

    monkeypatch.setattr(C._skills, "skill_names", bad_reader)
    monkeypatch.setattr(C._tools, "tool_names", bad_reader)
    out = C.build_context(objective=Boom(), skills_dir="/x", tools=[{}])
    assert tuple(out["context"]) == tuple(T.CONTEXT_TOP_KEYS)
    assert out["trimmed"] == []
    out2 = C.build_context(messages=[{"role": "user", "content": None}])
    assert tuple(out2["context"]) == tuple(T.CONTEXT_TOP_KEYS)
    assert out2["context"]["ask"] == ""


def test_request_rows_every_lane_carry_nine_slot_context_and_ask():
    from hermes_router import reflex_lane, router_core, pre_render
    from hermes_router.features.envelope import unified as U

    rows = {}
    rows["frontier"] = router_core.build_frontier_request(
        "WHAT SHOULD WE DO", session_id="s1", context="history text")
    rows["decision"] = reflex_lane.build_lane_request(
        "s1", "WHICH MOVE", "state text", [{"label": "a"}], trigger="midturn")
    rows["pre_render"] = pre_render.build_pre_render_request(
        "s1", ask="WHAT IS NEXT", messages=[
            {"role": "user", "content": "WHAT IS NEXT"},
            {"role": "assistant", "tool_calls": [
                {"function": {"name": "read_file"}}]},
            {"role": "tool", "content": "file body"}])
    for lane, env in rows.items():
        assert env, lane
        assert env["schema"] == U.SCHEMA_REQUEST
        assert env["ask"]["text"].strip(), lane
        ctx = env["context"]
        assert len(ctx) == 7, lane
        assert tuple(C.flatten(ctx)) == tuple(T.CONTEXT_SLOTS), lane
        assert all(v != "" for v in C.flatten(C.empty_context()).values()) is False
        assert isinstance(env["trimmed"], list)


def test_pre_render_request_row_carries_shared_spine():
    from hermes_router import pre_render
    env = pre_render.build_pre_render_request(
        "s-9", ask="ASK TEXT", messages=[
            {"role": "user", "content": "ASK TEXT"},
            {"role": "assistant", "tool_calls": [
                {"function": {"name": "search_files"}}]},
            {"role": "tool", "content": "y" * 20}])
    assert env["schema"] == "lane-request/1"
    assert env["lane"] == "uncensored"
    assert env["trigger"] == "pre"
    assert env["session_id"] == "s-9"
    assert env["extras"]["uncensored"]["leg"] == "pre"
    assert env["ask"]["text"] == "ASK TEXT"
    ctx = env["context"]
    assert ctx["ask"] == "ASK TEXT"
    assert ctx["last_action"]["tool"] == "search_files"
    assert ctx["last_action"]["result"] == "y" * 20


def test_pre_render_request_row_is_emitted():
    src = open(__import__("hermes_router.lanes.uncensored.render", fromlist=["x"]).__file__).read()
    assert 'pre_render_lane_request' in src
    assert 'build_pre_render_request(sid, ask=ask' in src
