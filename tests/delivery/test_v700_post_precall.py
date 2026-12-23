"""SPEC v6.34.0 D4 — POST-anticipate pin (P10).

P10 post_verdict_before_same_turn_call — a stashed completion-audit verdict is
    consumed ONCE by the pre-call collect() as an `audit` (kind anticipate)
    block inside the ONE carrier, before the next call. It is NEVER labelled a
    verdict and never delivered a second time.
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

from hermes_router import completion_audit as ca  # noqa: E402
from hermes_router import frames  # noqa: E402
from hermes_router import pre_render as pr  # noqa: E402
from hermes_router.features.banners import unified_inject as ui  # noqa: E402

SID = "v700-post-precall"


def _carriers(req):
    marker = frames.platform_rule_marker(frames.EMIT_ENVELOPE_RULE_ID)
    return [m for m in req["messages"]
            if marker in str(m.get("content") or "")]


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    ui.reset_state()
    pr.clear_state()
    ca._PENDING.pop(SID, None)
    monkeypatch.setattr(ui, "_section",
                        lambda: {"emit_inject_enabled": True,
                                 "emit_inject_max_chars": 8000})
    monkeypatch.setattr(pr, "_turn_id", lambda sid: 7)
    monkeypatch.setattr(ui, "_work_mass", lambda req, sid: (False, ""))
    yield
    ui.reset_state()


def test_post_verdict_before_same_turn_call():
    ca.stash_verdict(SID, "audit finding: the diff never touched the parser")
    req = {"messages": [{"role": "user", "content": "hi"}]}
    assert ui.inject_turn_emit(req, SID, turn_id=7, seam="llm_request") == 1
    cs = _carriers(req)
    assert len(cs) == 1
    body = cs[0]["content"]
    assert "\u25c7lane:audit:" in body
    assert "audit anticipate" in body
    assert "parser" in body
    # it is NEVER labelled a verdict
    assert "**TAKE** audit anticipate" in body
    assert "verdict" not in body.lower().replace("no verdict on this answer", "")
    # consumed once: the next call carries no audit block
    req2 = {"messages": [{"role": "user", "content": "hi"}]}
    ui.inject_turn_emit(req2, SID, turn_id=7, seam="llm_execution")
    assert not _carriers(req2) or "audit anticipate" not in _carriers(req2)[0]["content"]
