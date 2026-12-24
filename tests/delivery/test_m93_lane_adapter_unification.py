"""M93 — lane adapter unification (behaviour-neutral) + plugin schema + dead fields.

Pins the structural unification of the three lane adapters:
  A  one material record (lane/trigger/kind) + TRIGGERS vocabulary; unc render
     recorded in the same store at the envelope point.
  B  one display picker over one LANE_DISPLAY_SPECS table (incl. uncensored),
     one reason vocabulary (knob_off|banner_level|body_empty|no_material|
     body_is_material|appended|exception), one framed block (M97).
  C  strip_render_section cuts the earliest of all three framed RENDER blocks.
  D  dead LaneSpec fields deleted.
  E  plugin.yaml config_schema declares the M58+ knobs.
"""
from __future__ import annotations

import dataclasses
import os
import sys

import yaml

PLUGIN_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PARENT_DIR = os.path.dirname(PLUGIN_DIR)
for _p in (PLUGIN_DIR, PARENT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pytest  # noqa: E402

from hermes_router import pre_render  # noqa: E402
from hermes_router.core import delivery_integrity as di  # noqa: E402
from hermes_router.features.banners import frame  # noqa: E402
from hermes_router.gate import registration as reg  # noqa: E402
from hermes_router.lanes import registry as lane_registry  # noqa: E402

SID = "m93-lane-adapter"


@pytest.fixture(autouse=True)
def _isolated():
    pre_render.clear_state()
    yield
    pre_render.clear_state()


def _knob(monkeypatch, cfg):
    monkeypatch.setattr(pre_render, "_section", lambda: cfg)
    monkeypatch.setattr(pre_render, "_turn_id", lambda _sid: 7)


# ── Part A: one material record + trigger vocabulary ────────────────────────
def test_a1_trigger_vocabulary_is_closed():
    assert pre_render.TRIGGERS == (
        "flagged", "continuation", "declared", "risk", "complexity",
        "orientation", "midturn", "post")


def test_a2_material_record_carries_lane_trigger_kind(monkeypatch):
    _knob(monkeypatch, {})
    pre_render.note_lane_material(SID, "decision", "ADVICE",
                                  trigger="midturn", kind="advisory")
    rec = pre_render.read_lane_material(SID, "decision")
    assert rec["lane"] == "decision"
    assert rec["trigger"] == "midturn"
    assert rec["kind"] == "advisory"
    # existing fields preserved
    for key in ("turn", "text", "chars", "sha", "ts"):
        assert key in rec


def test_a3_three_arg_callers_still_work(monkeypatch):
    _knob(monkeypatch, {})
    pre_render.note_lane_material(SID, "frontier", "CONSULT")
    rec = pre_render.read_lane_material(SID, "frontier")
    assert rec["text"] == "CONSULT"
    assert rec["trigger"] == "" and rec["kind"] == ""
    assert rec["lane"] == "frontier"


def test_a4_unc_render_recorded_at_envelope_point(monkeypatch):
    _knob(monkeypatch, {})
    pre_render.note_envelope(SID, "RENDER BODY", trigger="continuation")
    rec = pre_render.read_lane_material(SID, "uncensored")
    assert rec["text"] == "RENDER BODY"
    assert rec["lane"] == "uncensored"
    assert rec["trigger"] == "continuation"
    assert rec["kind"] == "render"


def test_a5_orchestration_call_sites_name_triggers():
    src = open(os.path.join(PLUGIN_DIR, "gate", "orchestration.py"),
               encoding="utf-8").read()
    assert src.count('trigger="midturn"') >= 2
    assert 'trigger=_trig_f' in src
    for token in ('"risk"', '"complexity"', '"orientation"'):
        assert token in src


# ── Part B: one display picker over one spec table ──────────────────────────
def test_b1_specs_cover_all_three_lanes_with_display_alias():
    """M97: the per-lane spec names the lane, its knob and its block alias.

    The old per-lane `open`/`close` banner strings are gone — every lane now
    emits ONE framed block (features.banners.frame), so the spec carries the
    alias/state words that header line is built from.
    """
    specs = reg.LANE_DISPLAY_SPECS
    assert {"uncensored", "decision", "frontier"} <= set(specs)
    unc = specs["uncensored"]
    assert unc["knob"] == "render_display"
    assert unc["reader"] == "render_display"
    assert unc["event"] == "render_display"
    assert unc["alias"] == "shadow-self"
    assert unc["state"] == "advisory"
    assert unc["label"] == "Render-lane material"
    assert "open" not in unc and "close" not in unc
    for lane in ("decision", "frontier"):
        assert specs[lane]["alias"], lane
        assert specs[lane]["state"] == "advisory", lane


def test_b2_unc_pick_render_is_the_framed_block(monkeypatch):
    _knob(monkeypatch, {"render_display": "render"})
    pre_render.note_envelope(SID, "THE RENDER\n")
    picked = reg._render_display_for("MAIN BODY", {"decision": "pass"}, SID)
    header = frame.header_line("uncensored", "shadow-self", "\u2014", "advisory")
    # M105: the banner line is ALWAYS present; no segment was recorded for this
    # session, so the lane-label fallback closes the block.
    fallback = ("**HERMES-ROUTER BANNER/1** · **shadow-self (uncensored)**"
                " · tok 0/0 · $0.0000*")
    expected = reg.RENDER_SECTION_SEP + frame.lane_block(
        "THE RENDER\n", fallback, header)
    assert picked["reason"] == "appended"
    assert picked["section"] == expected
    assert picked["shown_mode"] == picked["render_shown"] == "render"
    assert picked["render_chars"] == picked["shown_chars"] == len("THE RENDER\n")
    # M103/M105: the flags are truthful, one per end of the block — the
    # RENDER/1 header opens it (1), the banner line closes it (1: the fallback
    # line is always present).
    assert picked["banner_open"] == 1
    assert picked["banner_close"] == 1
    body = expected[len(reg.RENDER_SECTION_SEP):]
    assert body.split("\n")[0] == frame.FRAME_BAR + header
    assert all(ln.startswith(frame.FRAME_BAR) for ln in body.split("\n"))


def test_b3_unc_pick_banner_level_is_the_line_only(monkeypatch):
    _knob(monkeypatch, {"render_display": "banner"})
    pre_render.note_envelope(SID, "R" * 42)
    picked = reg._render_display_for("MAIN BODY", {"decision": "pass"}, SID)
    assert picked["reason"] == "banner_level"
    assert picked["section"] == ""
    assert picked["render_shown"] == "off"


def test_b4_one_reason_vocabulary():
    src = open(os.path.join(PLUGIN_DIR, "gate", "registration.py"),
               encoding="utf-8").read()
    assert "def _render_display_pick(" not in src
    assert src.count("def _lane_display_pick(") == 1
    for old, new in (('"no_render"', '"no_material"'),
                     ('"body_is_render"', '"body_is_material"')):
        assert old not in src, old
        assert new in src, new


def test_b5_generic_picker_serves_all_three_lanes(monkeypatch):
    _knob(monkeypatch, {
        "decision_advisory_display": "render",
        "frontier_consult_display": "render",
        "render_display": "render",
    })
    pre_render.note_lane_material(SID, "decision", "D MAT", trigger="midturn")
    pre_render.note_lane_material(SID, "frontier", "F MAT", trigger="risk")
    pre_render.note_envelope(SID, "U MAT", trigger="flagged")
    for lane, needle in (("decision", "D MAT"),
                         ("frontier", "F MAT"),
                         ("uncensored", "U MAT")):
        picked = reg._lane_display_pick("MAIN", {"decision": "pass"},
                                        SID, lane)
        assert picked["reason"] == "appended", lane
        assert needle in picked["section"], lane


def test_b6_generic_picker_new_reason_tokens(monkeypatch):
    _knob(monkeypatch, {"render_display": "render"})
    p = reg._lane_display_pick("MAIN", {"decision": "pass"}, SID, "uncensored")
    assert p["reason"] == "no_material"
    pre_render.note_envelope(SID, "RENDER")
    p = reg._lane_display_pick("BODY WITH RENDER", {"decision": "pass"},
                               SID, "uncensored")
    assert p["reason"] == "body_is_material"


# ── Part C: strip covers all three banners ──────────────────────────────────
def _section(lane, text):
    """The M97 section for one lane: separator + its framed RENDER/1 block."""
    spec = reg.LANE_DISPLAY_SPECS[lane]
    header = frame.header_line(lane, spec["alias"], "\u2014", spec["state"])
    body = text if text.endswith("\n") else text + "\n"
    return "\n\n" + frame.lane_block(body, "", header)


def test_c1_strip_unc_only():
    body = "MAIN BODY"
    assert di.strip_render_section(body + _section("uncensored", "R")) == body


def test_c2_strip_decision_only():
    body = "MAIN BODY"
    assert di.strip_render_section(body + _section("decision", "D")) == body


def test_c3_strip_frontier_only():
    body = "MAIN BODY"
    assert di.strip_render_section(body + _section("frontier", "F")) == body


def test_c4_strip_all_three_appended():
    body = "MAIN BODY"
    all3 = (body + _section("uncensored", "R")
            + _section("decision", "D") + _section("frontier", "F"))
    assert di.strip_render_section(all3) == body


def test_c5_strip_unchanged_when_no_banner():
    assert di.strip_render_section("plain body") == "plain body"
    assert di.strip_render_section("") == ""


# ── Part D: dead LaneSpec fields deleted ────────────────────────────────────
def test_d1_dead_lanespec_fields_deleted():
    names = {f.name for f in dataclasses.fields(lane_registry.LaneSpec)}
    for dead in ("banner_kind", "budget_profile", "provenance_tag",
                 "delivery_edges", "consult_role"):
        assert dead not in names, dead
    for kept in ("id", "phrases", "pre_patterns", "marker_strings",
                 "commands_switch", "valid", "contract", "seams"):
        assert kept in names, kept
    src = open(os.path.join(PLUGIN_DIR, "lanes", "registry.py"),
               encoding="utf-8").read()
    for dead in ("banner_kind", "budget_profile", "provenance_tag",
                 "delivery_edges", "consult_role"):
        assert dead not in src, dead


# ── Part E: plugin.yaml config_schema ───────────────────────────────────────
REQUIRED_KNOBS = (
    "pre_render_enabled", "pre_render_injection",
    "pre_render_ceiling_s", "pre_render_prompt_chars",
    "pre_render_frame_style", "render_prev_chars", "render_history_chars",
    "unc_template", "render_display", "decision_advisory_display",
    "frontier_consult_display", "reask_main",
    "resupply_max", "pre_render_gate_wait_s", "work_receipt",
)


def test_e1_plugin_yaml_declares_m58_knobs():
    with open(os.path.join(PLUGIN_DIR, "plugin.yaml"), encoding="utf-8") as fh:
        manifest = yaml.safe_load(fh)
    schema = manifest["config_schema"]
    missing = [k for k in REQUIRED_KNOBS if k not in schema]
    assert not missing, missing
    for k in REQUIRED_KNOBS:
        entry = schema[k]
        assert isinstance(entry, dict)
        assert "type" in entry and "default" in entry and "description" in entry
    # no key made required
    assert not any(e.get("required") for e in schema.values()
                   if isinstance(e, dict))
    for extra in ("element_citation", "element_citation_max_chars",
                  "unc_lane_tools", "unc_lane_tools_workdir",
                  "unc_lane_tools_output_chars"):
        assert extra in schema, extra
    # M105: the legacy unread knobs are gone from the schema as well.
    for dead in ("pre_render", "element_cited", "decision_mode",
                 "unknown_route"):
        assert dead not in schema, dead
