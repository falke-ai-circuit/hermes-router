"""M04B-03 (owner ask 2026-12-31): one carrier never carries the SAME reading
block twice.

Measured (orchestrator profile, 2026-12-29T22:35Z -> 2026-12-31T20:30Z):
67 of 1268 `unified_inject_assembled` rows carried a repeated block sha
(e.g. block_shas=['c2a590a2','89ee85c7','c2a590a2','81d02dc8']) under
lane=decision and lane=midturn. `_build_envs` dedupes on (lane, sha8) only,
so the same block bytes collected under two emit lanes reached the carrier
twice. The fix: after the lane-order sort in `_inject`, dedupe by block sha8
across lanes, keeping the first lane label (declared lane order), and row the
drop as `emit_inject_duplicate_block_dropped`.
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

from hermes_router import frames  # noqa: E402
from hermes_router import pre_render as pr  # noqa: E402
from hermes_router.pipeline.emit import inject as ui  # noqa: E402

CARRIER_RULE = getattr(frames, "EMIT_ENVELOPE_RULE_ID",
                       "unified_emit_envelope")
SID = "m04b03"
B = "\u258c**DECISION.CHOICE** read declarations.py first"


def _req(text="fix the renderer"):
    return {"messages": [{"role": "user", "content": text}]}


def _carriers(req):
    marker = frames.platform_rule_marker(CARRIER_RULE)
    return [m for m in req["messages"]
            if isinstance(m, dict) and marker in str(m.get("content") or "")]


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    ui.reset_state()
    pr.clear_state()
    monkeypatch.setattr(
        ui, "_section",
        lambda: {"emit_inject_enabled": True, "emit_inject_max_chars": 8000})
    monkeypatch.setattr(pr, "_turn_id", lambda sid: 7)
    yield
    ui.reset_state()


def test_same_block_on_two_lanes_lands_once_in_the_carrier(monkeypatch):
    rows = []
    monkeypatch.setattr(ui, "_emit", lambda log, event, **kw: rows.append(
        dict(kw, event_detail=event)))
    req = _req()
    n = ui._inject(req, SID, turn_id=7, seam="llm_request", log=None,
                   blocks=[("decision", B), ("midturn", B)])
    assert n == 1
    carrier = str(_carriers(req)[0]["content"])
    assert carrier.count(B) == 1, carrier
    asm = [r for r in rows if r["event_detail"] == "unified_inject_assembled"]
    assert len(asm) == 1
    shas = [s for s in asm[0]["block_shas"] if s]
    assert len(shas) == len(set(shas)) == 1, shas
    assert any(r["event_detail"] == "emit_inject_duplicate_block_dropped"
               for r in rows), rows


def test_two_different_blocks_still_both_land(monkeypatch):
    rows = []
    monkeypatch.setattr(ui, "_emit", lambda log, event, **kw: rows.append(
        dict(kw, event_detail=event)))
    req = _req()
    b2 = "\u258c**DECISION.TASK** fix the renderer"
    n = ui._inject(req, SID, turn_id=7, seam="llm_request", log=None,
                   blocks=[("decision", B), ("midturn", b2)])
    assert n == 1
    carrier = str(_carriers(req)[0]["content"])
    assert B in carrier and b2 in carrier
    assert not any(r["event_detail"] == "emit_inject_duplicate_block_dropped"
                   for r in rows)


def test_carried_midturn_then_new_decision_block_is_not_duplicated(monkeypatch):
    """The live shape: status midturn then status decision emits same block."""
    rows = []
    monkeypatch.setattr(ui, "_emit", lambda log, event, **kw: rows.append(
        dict(kw, event_detail=event)))
    monkeypatch.setattr(ui, "_turn_id", lambda sid: 7)
    req = _req()
    # 1. the block is noted as midturn material and delivered under `midturn`
    pr.note_lane_material(SID, "decision", B, trigger="midturn")
    assert ui.inject_turn_emit(req, SID, turn_id=7, seam="llm_request") == 1
    assert str(_carriers(req)[0]["content"]).count(B) == 1
    # 2. the same bytes are noted again as decision material, same turn, and
    #    the carrier is REBUILT (the host copy keeps the carrier): the merge
    #    must not put the block in the carrier a second time
    pr.note_lane_material(SID, "decision", B, trigger="decision")
    assert ui.inject_turn_emit(req, SID, turn_id=7, seam="llm_request") == 1
    carrier = str(_carriers(req)[0]["content"])
    assert carrier.count(B) == 1, carrier
