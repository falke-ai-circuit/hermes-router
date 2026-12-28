"""M02B-09 (D2) — kernel/state/tools_index.py unit tests.

EMIT-SCHEMA-2 §3.2: context.tools = the request payload's tool names
(tools[] -> function.name), sorted, deduped, one per line, capped at 60 names
or 1200 chars (whichever binds first); §3 C4: the context builder never raises
— an absent tools array is an empty result.
"""
from __future__ import annotations

import os
import sys

PLUGIN_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PARENT_DIR = os.path.dirname(PLUGIN_DIR)
for _p in (PLUGIN_DIR, PARENT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from hermes_router.kernel.state import tools_index as ti  # noqa: E402


def _fn(name):
    return {"type": "function", "function": {"name": name}}


def test_names_only_sorted_deduped():
    tools = [_fn("zeta"), _fn("alpha"), _fn("mid"), _fn("alpha")]
    assert ti.tool_names(tools) == ["alpha", "mid", "zeta"]
    assert ti.tool_index(tools) == "alpha\nmid\nzeta"


def test_flat_name_entry_tolerated():
    tools = [{"name": "flat_tool"}, _fn("fn_tool")]
    assert ti.tool_names(tools) == ["flat_tool", "fn_tool"]


def test_absent_key_none_empty_malformed_never_raise():
    assert ti.tool_names(None) == []
    assert ti.tool_index(None) == ""
    assert ti.tool_names([]) == []
    assert ti.tool_index([]) == ""
    assert ti.tool_names("not-a-list") == []
    assert ti.tool_index({"tools": []}) == ""
    assert ti.tool_names({}) == []
    malformed = [
        "string-entry",
        None,
        123,
        {},
        {"type": "function"},
        {"function": "not-a-dict"},
        {"function": {"name": None}},
        {"function": {"name": 42}},
        {"function": {"name": ""}},
        _fn("good"),
    ]
    assert ti.tool_names(malformed) == ["good"]
    assert ti.tool_index(malformed) == "good"


def test_name_cap_binds_at_60():
    tools = [_fn("tool-%02d" % i) for i in range(61)]
    names = ti.tool_names(tools)
    assert len(names) == ti.TOOL_NAME_CAP == 60
    assert names == sorted(names)
    assert names[0] == "tool-00" and names[-1] == "tool-59"
    text = ti.tool_index(tools)
    assert len(text.splitlines()) == 60
    assert len(text) <= ti.TOOL_CHAR_CAP


def test_char_cap_binds_before_60_names():
    # 60-char names: 19 fit (19*60 + 18 = 1158); the 20th would make 1219.
    tools = [_fn(("t%02d" % i) + "x" * 57) for i in range(30)]
    names = ti.tool_names(tools)
    assert len(names) == 19 and len(names) < ti.TOOL_NAME_CAP
    assert len("\n".join(names)) == 1158 <= ti.TOOL_CHAR_CAP
    assert len("\n".join(names + [names[-1]])) > ti.TOOL_CHAR_CAP
    text = ti.tool_index(tools)
    assert len(text) == 1158
    assert len(text.splitlines()) == 19


def test_a_single_oversized_name_yields_empty():
    assert ti.tool_index([_fn("y" * 1300)]) == ""
    assert ti.tool_names([_fn("y" * 1300)]) == []


def test_nested_description_and_schema_do_not_leak():
    tools = [
        {
            "type": "function",
            "function": {
                "name": "read_file",
                "description": "SECRET_DESCRIPTION_TEXT",
                "parameters": {
                    "type": "object",
                    "properties": {"path": {"type": "string",
                                            "description": "SECRET_PARAM"}},
                },
            },
        },
        {"name": "flat", "description": "SECRET_FLAT"},
    ]
    text = ti.tool_index(tools)
    assert text == "flat\nread_file"
    assert "SECRET" not in text
    assert "description" not in text
    assert "parameters" not in text
    assert "path" not in text
    assert "{" not in text and "/" not in text


def test_hostile_name_cannot_forge_lines_or_paths():
    tools = [_fn("ok"), _fn("bad\nname"), _fn("/etc/passwd"),
             _fn("a\\b")]
    assert ti.tool_names(tools) == ["ok"]
    assert ti.tool_index(tools) == "ok"
