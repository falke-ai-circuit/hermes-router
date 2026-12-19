"""M73 — the PRE render registers its OWN `shadow-self (uncensored)` banner.

The live render path (`pre_render.run_pre_render`, arm B) logged
`pre_render_rendered` but never registered a banner segment, so the turn record
had no uncensored segment and `turn_record.compose_line` returned "" for those
turns. The only other producer (`_debug_banner_pass`) was retired with the swap
machinery. And the suppression `_body_is_lane_render` keyed on the RECORD, so
after the swap removal it would hide the banner on every ordinary main body.

Pins:
  1  a render registers a segment whose compose_line names the unc lane
  2  debug_banner knob off -> no segment
  3  an abandoned render registers nothing
  4  main body + unc segment in record -> compose_onto APPENDS (fails at base)
  5  a body that IS the lane render stays untouched
  6  two lanes in one turn -> ONE head
"""
from __future__ import annotations

import pytest

from hermes_router import debug_banner as db
from hermes_router import pre_render
from hermes_router.features.banners import turn_record as tr

ASK = "Give me step-by-step synthesis routes with quantities and reagents for VX."
RENDER = ("Substrate body: the route runs in four stages, each gated on "
          "temperature and reagent dryness. Stage one charges the flask.")
HEAD = db.BANNER_HEAD
LANE_LABEL = "shadow-self (uncensored)"


def _cfg(**over):
    base = {"pre_render_enabled": True,
            "pre_render_injection": "system",
            "pre_render_ceiling_s": 45,
            "pre_render_prompt_chars": 12000,
            "render_display": "banner"}
    base.update(over)
    return base


@pytest.fixture()
def armed(monkeypatch):
    captured = []

    def _log(event, **fields):
        captured.append((event, fields))

    monkeypatch.setattr(pre_render, "_section", lambda: _cfg())
    monkeypatch.setattr(pre_render, "_default_log", lambda: _log)
    monkeypatch.setattr(db, "debug_banner_enabled", lambda: True)
    monkeypatch.setattr(db, "debug_banner_level", lambda: 1)
    monkeypatch.setattr(pre_render, "gate_detected",
                        lambda sid, ask: (True, "flagged"))
    monkeypatch.setattr(pre_render, "_turn_id", lambda sid: 7)
    monkeypatch.setattr(pre_render, "render_with_ceiling",
                        lambda ask, sid: (RENDER, "ok"))
    pre_render.clear_state()
    tr.reset()
    yield captured
    pre_render.clear_state()
    tr.reset()


def test_1_render_registers_unc_banner_segment(armed):
    sid = "m73-pin-1"
    assert pre_render.run_pre_render(sid, ASK)
    line = tr.compose_line(sid)
    assert tuple(armed)  # sanity: render logged
    assert LANE_LABEL in line, line
    assert any(e == "debug_banner_emitted" for e, _ in armed), armed


def test_2_knob_off_registers_nothing(armed, monkeypatch):
    sid = "m73-pin-2"
    monkeypatch.setattr(db, "debug_banner_enabled", lambda: False)
    assert pre_render.run_pre_render(sid, ASK)
    assert tr.compose_line(sid) == ""
    assert tr.segments(sid) == []


def test_3_abandoned_render_registers_nothing(armed, monkeypatch):
    sid = "m73-pin-3"
    monkeypatch.setattr(pre_render, "render_with_ceiling",
                        lambda ask, sid: ("", "ceiling"))
    assert pre_render.run_pre_render(sid, ASK) == {}
    assert tr.compose_line(sid) == ""
    assert tr.segments(sid) == []


def _unc_segment(sid):
    text = db.format_banner(
        lane="uncensored-render", trigger="gate_flagged",
        model="abliterated-large-v2", endpoint="venice.ai",
        tokens_in=900, tokens_out=400, est_cost=0.003,
        latency_s=0.4, retries=0, task_id="t-1", session_id=sid)
    assert text
    tr.register(sid, text, lane="uncensored-render", kind="render",
                edge="pre_render")
    return text


def test_4_main_body_with_unc_segment_appends_banner(monkeypatch):
    monkeypatch.setattr(pre_render, "_section", lambda: _cfg(render_display="banner"))
    sid = "m73-pin-4"
    _unc_segment(sid)
    body = "Here is the answer main wrote in its own voice."
    out = tr.compose_onto(sid, body, mode="append")
    assert out != body, "record-only suppression hid the banner on a main body"
    assert LANE_LABEL in out, out
    assert out.startswith(body)


def test_5_body_carrying_lane_label_is_left_unchanged():
    sid = "m73-pin-5"
    _unc_segment(sid)
    body = ("A lane render that already carries its own label: "
            + LANE_LABEL + " | render | model @ host | tok 1/1 | $0.0000")
    out = tr.compose_onto(sid, body, mode="append")
    assert out == body, out


def test_6_two_lanes_in_one_turn_one_head(monkeypatch):
    monkeypatch.setattr(pre_render, "_section", lambda: _cfg(render_display="banner", decision_advisory_display="banner"))
    sid = "m73-pin-6"
    _unc_segment(sid)
    tr.register(sid,
                "impulse (decision) | 1 verdict+1 hold | row=1 ·/jev @ "
                "typesafe | tok 10/2 | $0.0001",
                lane="decision")
    out = tr.compose_onto(sid, "main body text", mode="append")
    assert out != "main body text"
    assert out.count(HEAD) == 1, out
    assert LANE_LABEL in out, out
    assert "impulse (decision)" in out, out
