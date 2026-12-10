"""M57-11 — a LATE render is still evidence.

WHY THIS PIN EXISTS
    `record_render("POST", ...)` lives in `on_transform_llm_output` at ~line
    4398. The late-render bailout returns at ~line 4072, 326 lines ABOVE it.
    So a render that settled after the host hook gave up (measured: 197 s
    against `HOST_HOOK_KILL_S = 180`) was never persisted — 0 rows at every
    stage for session api_1796911049_b530d529, which the router log proves
    rendered 13,654 chars.

    That made `uncensored-router-renders.jsonl` survivorship-biased: it held
    only the renders that WON. Every harvest built on it was structurally
    blind to the late population — the one the re-ask exists for.

    The fix records the late render at a distinct `POST_LATE` stage before the
    return. Evidence, never delivery: this row is not a claim that anything
    reached the wire.

PINS (dual-criterion — structure AND behaviour, never just grep):
    1. the late branch calls record_render with POST_LATE
    2. the call sits ABOVE `return _decl_passthrough()` on the late path
       (the whole defect was ordering, so a source-order pin is mandatory)
    3. the call is wrapped so a failure cannot break the turn
    4. POST_LATE is a distinct stage from POST — a reader must not mistake
       evidence for delivery
    5. behavioural: record_render with stage POST_LATE actually appends a row
       to the corpus file and preserves the render bytes
"""
from __future__ import annotations

import pathlib
import re

import pytest

from hermes_router import render_inbox as ri

ROOT = pathlib.Path(__file__).resolve().parents[2]


def _src(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def _late_branch() -> str:
    """The late-bailout region, INCLUDING its `return _decl_passthrough()`.

    Defect caught by this file's own ordering pin: the first version sliced
    `src[start:end]` where end was the index OF the return, so the slice
    excluded the very token the ordering test then searched for, and
    `.index()` raised. An extractor that ends just before its target makes a
    correct assertion fail — pin the slice, not only the code.
    """
    src = _src("gate/orchestration.py")
    start = src.index("render_settled_after_host_hook_kill")
    end = src.index("return _decl_passthrough()", start)
    return src[start:end + len("return _decl_passthrough()")]


# ---------------------------------------------------------------- structure ---
def test_late_branch_records_a_post_late_row():
    branch = _late_branch()
    assert "record_render" in branch, (
        "the late branch must persist the render it just refused to deliver")
    assert "POST_LATE" in branch, (
        "POST_LATE must be named so evidence is distinguishable from delivery")


def test_post_late_call_precedes_the_bailout_return():
    """Ordering is the entire defect — pin it, not just the presence."""
    branch = _late_branch()
    call = branch.index("record_render")
    ret = branch.index("return _decl_passthrough()")
    assert call < ret, "the record must happen BEFORE the function returns"


def test_record_is_wrapped_so_it_cannot_break_delivery():
    branch = _late_branch()
    call = branch.index("record_render")
    window = branch[max(0, call - 400):call]
    assert "try:" in window, "an unguarded corpus write can kill a live turn"
    tail = branch[call:call + 300]
    assert "except Exception" in tail, "the guard must swallow, never raise"


def test_post_late_is_not_the_delivery_stage():
    src = _src("gate/orchestration.py")
    assert 'record_render("POST"' in src, "the delivering path keeps POST"
    assert '"POST_LATE"' in src
    assert '"POST_LATE"' != '"POST"'


# -------------------------------------------------------------- behaviour ---
def test_post_late_stage_actually_appends_and_keeps_bytes(tmp_path, monkeypatch):
    """Behavioural control: the stage name must not be inert."""
    inbox = tmp_path / "uncensored-router-renders.jsonl"
    monkeypatch.setattr(ri, "_inbox_path", lambda: str(inbox), raising=True)
    monkeypatch.setattr(ri, "_maybe_rotate", lambda *a, **k: None, raising=False)

    body = "LATE RENDER BODY " + ("x" * 500)
    ok = ri.record_render("POST_LATE", "sid-late", 123, body)
    assert ok is True, "record_render must report the row reached the file"

    import json
    rows = [json.loads(ln) for ln in inbox.read_text().splitlines() if ln.strip()]
    assert len(rows) == 1
    assert rows[0]["stage"] == "POST_LATE"
    assert rows[0]["session_id"] == "sid-late"
    assert rows[0]["render_chars"] == len(body)
    assert rows[0]["render"] == body, "evidence must keep the body, not a stub"


def test_post_late_and_post_rows_are_distinguishable(tmp_path, monkeypatch):
    inbox = tmp_path / "uncensored-router-renders.jsonl"
    monkeypatch.setattr(ri, "_inbox_path", lambda: str(inbox), raising=True)
    monkeypatch.setattr(ri, "_maybe_rotate", lambda *a, **k: None, raising=False)

    ri.record_render("POST", "sid-a", 10, "delivered-body")
    ri.record_render("POST_LATE", "sid-b", 10, "late-body")

    import json
    rows = [json.loads(ln) for ln in inbox.read_text().splitlines() if ln.strip()]
    stages = [r["stage"] for r in rows]
    assert stages == ["POST", "POST_LATE"], stages
