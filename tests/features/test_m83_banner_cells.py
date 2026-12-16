"""M83 — banner cells tell the truth (turn-record parse + shim identity).

Pins the measured defects and the display-only fixes:
  A  token cell parses both `tok IN/OUT` and the legacy reflex `IN/OUT tok`
  B  cost cell renders 5 decimals under $0.001, 4 otherwise, `*` kept
  C/D shim identity: resolved model/provider from response headers/body,
      shim host named `shim/<role>`, header override honoured, non-shim
      unchanged, alias never priced as a served model id
  E  one banner grammar for all three lanes
  F  decision/frontier material display knobs (off|pointer|parallel), same
     contract and skip reasons as M70 render_display, knob unset = today bytes
"""
from __future__ import annotations

import os
import sys

import pytest

PLUGIN_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PARENT_DIR = os.path.dirname(PLUGIN_DIR)
for _p in (PLUGIN_DIR, PARENT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from hermes_router import debug_banner, pre_render  # noqa: E402
from hermes_router.core import shim_identity as si  # noqa: E402
from hermes_router.features.banners import turn_record as tr  # noqa: E402
from hermes_router.gate import registration as reg  # noqa: E402

REFLEX_LINE = (
    "· router · impulse (decision) | 1 hold | jev @ typesafe | "
    "1197/70 tok | $0.00005 | row 2")
FRONTIER_LINE = (
    "· router · higher-self (frontier) | pre-check | "
    "anthropic/claude-sonnet-5.5 @ 127.0.0.1:8680 | "
    "tok 1102/745 | $0.003067 | row=3064 ·")
UNC_LINE = (
    "· router · shadow-self (uncensored) | gate_flagged | "
    "glm-5-3-flash-uncensored @ 127.0.0.1:8680 | "
    "tok 1975/2494 | $0.0000* | 43s")


def _render(line: str, sid: str = "m83") -> str:
    tr.reset(sid)
    tr.register(sid, line)
    return tr.compose_line(sid)


# ── Part A: token cell ───────────────────────────────────────────────────────
def test_a1_reflex_summary_tokens_parse():
    cell = tr._parse(REFLEX_LINE)[0]
    assert cell["ti"] == 1197
    assert cell["to"] == 70


def test_a2_tok_order_still_parses():
    cell = tr._parse(FRONTIER_LINE)[0]
    assert cell["ti"] == 1102
    assert cell["to"] == 745


def test_a3_rendered_reflex_line_keeps_tokens():
    out = _render(REFLEX_LINE)
    assert "tok 1197/70" in out
    assert "1197/70 tok" not in out


# ── Part B: cost cell ────────────────────────────────────────────────────────
def test_b1_sub_mill_cost_keeps_five_decimals():
    assert tr._cost_cell(5e-05) == "$0.00005"
    assert debug_banner.format_cost_cell(5e-05) == "$0.00005"


def test_b2_regular_cost_four_decimals():
    assert tr._cost_cell(0.013106) == "$0.0131"


def test_b3_zero_shape_kept():
    assert tr._cost_cell(0.0) == "$0.0000"
    assert tr._cost_cell(0.0, star=True) == "$0.0000*"


def test_b4_rendered_reflex_cost_is_not_doubled():
    out = _render(REFLEX_LINE)
    assert "$0.00005" in out
    assert "$0.0001" not in out


# ── Part C/D: shim identity ─────────────────────────────────────────────────
def test_c1_shim_host_named_by_role():
    out = _render(UNC_LINE)
    assert "@ shim/unc" in out
    assert "127.0.0.1:8680" not in out


def test_c2_non_shim_host_unchanged():
    out = _render(REFLEX_LINE)
    assert "jev @ typesafe" in out


def test_c3_header_override_honoured():
    line = UNC_LINE.replace(
        "$0.0000*",
        "$0.0000* | shim_model=glm-real | shim_provider=shim/unc-hdr")
    out = _render(line)
    assert "glm-real @ shim/unc-hdr" in out


def test_c4_missing_header_unchanged_model():
    out = _render(FRONTIER_LINE)
    assert "anthropic/claude-sonnet-5.5 @ shim/frontier" in out


def test_c5_resolve_identity_from_response_and_headers():
    ident = si.resolve_identity(
        "frontier", "http://127.0.0.1:8680/v1/chat/completions",
        response_model="anthropic/claude-sonnet-5.5",
        headers={"X-Shim-Provider": "shim/frontier"}, lane="frontier")
    assert ident["model"] == "anthropic/claude-sonnet-5.5"
    assert ident["provider"] == "shim/frontier"
    assert ident["pricing_key"] == "anthropic/claude-sonnet-5.5"


def test_c6_alias_without_response_keeps_alias_and_unpriced():
    ident = si.resolve_identity("frontier", "http://127.0.0.1:8680",
                                lane="frontier")
    assert ident["model"] == "frontier"
    assert ident["provider"] == "shim/frontier"
    cell = tr._parse(FRONTIER_LINE.replace(
        "anthropic/claude-sonnet-5.5", "frontier").replace(
        "$0.003067", "$0.0000"))[0]
    cost, est = tr._priced_cost(cell)
    assert cost == 0.0 and est is True


# ── Part E: one banner grammar for all three lanes ─────────────────────────
def test_e1_three_lanes_one_grammar():
    outs = [_render(UNC_LINE, "e1"), _render(REFLEX_LINE, "e2"),
            _render(FRONTIER_LINE, "e3")]
    for out in outs:
        assert out.startswith("· router · ")
        cells = [c.strip() for c in out[len("· router · "):].split(" | ")]
        assert len(cells) >= 5
        assert cells[0] in ("shadow-self (uncensored)", "impulse (decision)",
                            "higher-self (frontier)")
        assert any(c.startswith("tok ") for c in cells)
        assert any(c.startswith("$") for c in cells)
    assert "@ shim/unc" in outs[0]
    assert "@ shim/frontier" in outs[2]
    assert "row=3064" not in outs[2]
    assert "row 3064" in outs[2]


# ── Part F: parallel material display knobs ─────────────────────────────────
def test_f1_knobs_default_off(monkeypatch):
    monkeypatch.setattr(pre_render, "_section", lambda: {})
    assert pre_render.decision_advisory_display() == "off"
    assert pre_render.frontier_consult_display() == "off"
    assert pre_render.render_display() == "off"


def test_f2_pick_off_is_knob_off(monkeypatch):
    monkeypatch.setattr(pre_render, "_section", lambda: {})
    p = reg._lane_display_pick("body", {"decision": "pass"}, "s1", "decision")
    assert p["reason"] == "knob_off" and p["section"] == ""


def test_f3_pick_parallel_appends_after_body(monkeypatch):
    monkeypatch.setattr(pre_render, "_section",
                        lambda: {"decision_advisory_display": "parallel"})
    monkeypatch.setattr(pre_render, "_turn_id", lambda sid: 7)
    pre_render.note_lane_material("s1", "decision", "ADVISORY BYTES")
    p = reg._lane_display_pick("MAIN BODY", {"decision": "pass"}, "s1",
                               "decision")
    assert p["reason"] == "appended"
    assert p["section"].startswith("\n\n")
    assert "─── DECISION MATERIAL · impulse (decision) · advisory, not main's words ───" in p["section"]
    assert "─── END DECISION MATERIAL ───" in p["section"]
    assert p["shown_chars"] == len("ADVISORY BYTES")
    assert p["banner_open"] == 1 and p["banner_close"] == 1


def test_f4_frontier_parallel_labels(monkeypatch):
    monkeypatch.setattr(pre_render, "_section",
                        lambda: {"frontier_consult_display": "parallel"})
    monkeypatch.setattr(pre_render, "_turn_id", lambda sid: 9)
    pre_render.note_lane_material("s2", "frontier", "CONSULT BYTES")
    p = reg._lane_display_pick("MAIN BODY", {"decision": "pass"}, "s2",
                               "frontier")
    assert p["reason"] == "appended"
    assert "─── FRONTIER MATERIAL · higher-self (frontier) · consult, not main's words ───" in p["section"]
    assert "─── END FRONTIER MATERIAL ───" in p["section"]


def test_f5_pick_pointer_names_chars(monkeypatch):
    monkeypatch.setattr(pre_render, "_section",
                        lambda: {"decision_advisory_display": "pointer"})
    monkeypatch.setattr(pre_render, "_turn_id", lambda sid: 7)
    pre_render.note_lane_material("s3", "decision", "X" * 42)
    p = reg._lane_display_pick("MAIN BODY", {"decision": "pass"}, "s3",
                               "decision")
    assert p["reason"] == "appended"
    assert "42 chars" in p["section"]
    assert "X" * 42 not in p["section"]
    assert p["shown_chars"] == 0


def test_f6_skip_reasons(monkeypatch):
    monkeypatch.setattr(pre_render, "_turn_id", lambda sid: 7)
    monkeypatch.setattr(pre_render, "_section",
                        lambda: {"decision_advisory_display": "parallel"})
    assert reg._lane_display_pick("", {"decision": "pass"}, "s4",
                                  "decision")["reason"] == "body_empty"
    assert reg._lane_display_pick("BODY", {"decision": "pass"}, "s5",
                                  "decision")["reason"] == "no_material"
    pre_render.note_lane_material("s6", "decision", "MATERIAL")
    assert reg._lane_display_pick("BODY has MATERIAL", {"decision": "pass"},
                                  "s6", "decision")["reason"] == "body_is_material"
    assert reg._lane_display_pick("BODY", None, "s6",
                                  "decision")["reason"] == "exception"


def test_f7_store_is_turn_bound(monkeypatch):
    monkeypatch.setattr(pre_render, "_turn_id", lambda sid: 11)
    pre_render.note_lane_material("s7", "decision", "MATERIAL")
    assert pre_render.read_lane_material("s7", "decision")["text"] == "MATERIAL"
    monkeypatch.setattr(pre_render, "_turn_id", lambda sid: 12)
    assert pre_render.read_lane_material("s7", "decision") == {}
