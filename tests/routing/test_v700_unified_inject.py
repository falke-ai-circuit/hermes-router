"""SPEC v6.34.0 D2 — the unified pre-call emit injector pins (P1..P7, P12).

P1  one_carrier_per_call_both_seams — both seams of ONE provider call land
    exactly ONE `system` carrier under `unified_emit_envelope`.
P2  same_call_replay_and_replace — a replay replaces the one carrier; a NEW
    block on the same lane same turn rides the same call (no second carrier).
P3  next_turn_not_suppressed — a new turn is not suppressed by the previous
    turn's delivery.
P4  no_carrier_on_speaking_channel — the carrier is `system` only, even with
    the retired pre_render_injection=user knob set.
P5  lane_order_matches_display — the carrier's sub-block order is the ONE
    declared lane order, and each block equals its display envelope block.
P6  bad_lane_marker_isolated — a raising adapter costs that one block.
P7  two_blocks_same_lane_both_in_carrier — compose per block, never the join.
P12 aggregate_stripped_from_delivered_body — the aggregate is stripped whole
    by frames.strip_platform_rule_blocks (header + ONE fence, ONE END line).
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
from hermes_router.features.banners import emit_envelope as ee  # noqa: E402
from hermes_router.features.banners import emit_fields as ef  # noqa: E402
from hermes_router.features.banners import unified_inject as ui  # noqa: E402

SID = "v700-unified-inject"


def _req(text="please answer the brief"):
    return {"messages": [{"role": "user", "content": text}]}


def _carriers(req):
    marker = frames.platform_rule_marker(frames.EMIT_ENVELOPE_RULE_ID)
    return [m for m in req["messages"]
            if isinstance(m, dict) and marker in str(m.get("content") or "")]


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    ui.reset_state()
    pr.clear_state()
    monkeypatch.setattr(ui, "_section",
                        lambda: {"emit_inject_enabled": True,
                                 "emit_inject_max_chars": 8000})
    monkeypatch.setattr(pr, "_turn_id", lambda sid: 7)
    yield
    ui.reset_state()


def _note(lane="uncensored", text="\u258c**TAKE** answer\u258c-free prose",
          trigger="flagged", kind="render"):
    pr.note_lane_material(SID, lane, text, trigger=trigger, kind=kind)


def test_one_carrier_per_call_both_seams(monkeypatch):
    _note()
    req = _req()
    n1 = ui.inject_turn_emit(req, SID, turn_id=7, seam="llm_request")
    assert n1 == 1
    assert len(_carriers(req)) == 1
    # the SAME provider call's execution seam sees the same ordinal and must
    # not produce a second carrier on this list
    n2 = ui.inject_turn_emit(req, SID, turn_id=7, seam="llm_execution")
    assert n2 == 0
    assert len(_carriers(req)) == 1
    # …and a rebuilt list for the same (turn, lane, sha) is not re-delivered:
    # the dedupe key is (session, turn, lane, sha8), never the history scan
    req2 = _req()
    ui.inject_turn_emit(req2, SID, turn_id=7, seam="llm_execution")
    assert len(_carriers(req2)) == 0


def test_same_call_replay_and_replace():
    _note("decision", ef.field_line("DECISION.CHOICE", "retry"))
    req = _req()
    assert ui.inject_turn_emit(req, SID, turn_id=7, seam="llm_request") == 1
    assert len(_carriers(req)) == 1
    # a NEW block on the same lane same turn is a new key: it rides the call
    pr.note_lane_material(SID, "decision", ef.field_line("DECISION.CHOICE", "ship"))
    n = ui.inject_turn_emit(req, SID, turn_id=7, seam="llm_execution")
    assert n in (0, 1)
    assert len(_carriers(req)) == 1  # replaced, never a second
    body = _carriers(req)[0]["content"]
    assert "retry" in body and "ship" in body


def test_next_turn_not_suppressed(monkeypatch):
    _note()
    req = _req()
    assert ui.inject_turn_emit(req, SID, turn_id=7, seam="llm_request") == 1
    monkeypatch.setattr(pr, "_turn_id", lambda sid: 8)
    pr.note_lane_material(SID, "uncensored",
                          "\u258c**TAKE** another turn's block", kind="render")
    req2 = _req()
    assert ui.inject_turn_emit(req2, SID, turn_id=8, seam="llm_request") == 1
    assert len(_carriers(req2)) == 1


def test_no_carrier_on_speaking_channel(monkeypatch):
    # the retired non-system arm: even with the knob pointing at `user`, the
    # injector writes `system` only
    monkeypatch.setattr(pr, "_section",
                        lambda: {"pre_render_enabled": True,
                                 "pre_render_injection": "user"})
    _note()
    req = _req()
    ui.inject_turn_emit(req, SID, turn_id=7, seam="llm_request")
    cs = _carriers(req)
    assert cs and all(m.get("role") == "system" for m in cs)
    # pre_render.inject_render itself no longer appends anything anywhere
    pr.note_envelope(SID, "RENDER/1 body")
    before = len(req["messages"])
    pr.inject_render(req, SID)
    assert len(req["messages"]) == before


def test_lane_order_matches_display():
    _note("uncensored", "\u258c**TAKE** unc take", kind="render")
    _note("frontier", "\u258c**TAKE** frontier take", trigger="risk")
    _note("decision", ef.field_line("DECISION.CHOICE", "hold"), trigger="midturn")
    req = _req()
    ui.inject_turn_emit(req, SID, turn_id=7, seam="llm_request")
    body = _carriers(req)[0]["content"]
    seen = []
    for line in body.splitlines():
        if line.startswith("\u25c7lane:"):
            seen.append(line.split(":")[1])
    order = [ln for ln in ee.lane_order() if ln in seen]
    assert seen == order
    # each carrier sub-block is the display envelope block for that lane
    for ln in seen:
        rec = pr.read_lane_material(SID,
                                    {"pre_render": "uncensored",
                                     "frontier": "frontier"}.get(ln, "decision"))
        env = ee.build_lane(ln, rec.get("blocks") or [], {"session_id": SID,
                                                          "turn_id": 7})
        assert ee.render_envelope(env) in body


def test_bad_lane_marker_isolated(monkeypatch):
    _note("uncensored", "\u258c**TAKE** good block", kind="render")
    _note("decision", ef.field_line("DECISION.CHOICE", "bad"), trigger="midturn")
    real = ee.get_lane_adapter

    def _boom(lane):
        if lane == "midturn":
            raise RuntimeError("bad adapter")
        return real(lane)

    monkeypatch.setattr(ee, "get_lane_adapter", _boom)
    rows = []
    req = _req()
    ui.inject_turn_emit(req, SID, turn_id=7, seam="llm_request",
                        log=lambda seam, **kw: rows.append(kw))
    body = _carriers(req)[0]["content"]
    assert "\u25c7lane:pre_render:" in body
    assert "\u25c7lane:midturn:" not in body
    assert any(r.get("event_detail") == "emit_inject_failed"
               and r.get("lane") == "midturn" for r in rows)


def test_two_blocks_same_lane_both_in_carrier():
    pr.note_lane_material(SID, "decision",
                          ef.field_line("DECISION.CHOICE", "alpha"),
                          trigger="midturn")
    pr.note_lane_material(SID, "decision",
                          ef.field_line("DECISION.CHOICE", "beta"),
                          trigger="midturn")
    req = _req()
    ui.inject_turn_emit(req, SID, turn_id=7, seam="llm_request")
    body = _carriers(req)[0]["content"]
    assert "alpha" in body and "beta" in body


def test_aggregate_stripped_from_delivered_body():
    _note("uncensored", "\u258c**TAKE** unc take", kind="render")
    _note("frontier", "\u258c**TAKE** frontier take", trigger="risk")
    req = _req()
    ui.inject_turn_emit(req, SID, turn_id=7, seam="llm_request")
    carrier = _carriers(req)[0]["content"]
    # header line + ONE BEGIN/END fence: the whole aggregate strips in one span
    assert carrier.count("BEGIN ROUTER READING") == 1
    assert carrier.count("END ROUTER READING") == 1
    assert frames.strip_platform_rule_blocks(carrier) == ""
    assert frames.strip_platform_rule_blocks("before\n" + carrier).strip() == "before"
    assert "\u25c7lane" not in frames.strip_platform_rule_blocks(carrier)
