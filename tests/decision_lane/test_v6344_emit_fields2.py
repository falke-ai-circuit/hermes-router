"""v6.34.4 — the decision reflex reading speaks EMIT-FIELDS/2 and rides ONE fence.

G1: `decision_extract.render` emits the shared spine + decision group fields, so
    `emit_fields.compose("decision", ...)`/`validate` treat it like every other
    lane. Negative control: the legacy prose shape has ZERO field lines and fails
    the same pin.
G2: the lane material stored for the reflex reading is UNFENCED; the unified
    carrier owns the ONE BEGIN/END fence (no nested pair, and the aggregate strips
    whole).
"""
from __future__ import annotations

from hermes_router import decision_extract as dx
from hermes_router import frames
from hermes_router import pre_render as pr
from hermes_router import reflex_lane as rl
from hermes_router.features.banners import emit_fields as ef
from hermes_router.features.banners import unified_inject as ui

SID = "v6344-emit-fields2"

ON = {"hermes_router": {"reflex_weights": {"enabled": True}}}

BODY = ("Traceback (most recent call last):\n  File \"/opt/data/app/src/render.py\", line 12\n"
        "ImportError: cannot import name 'cache' from /opt/data/app/src/cache.py\n"
        "while building the template cache for the report page")

PARSED = {
    "options": [
        {"p": 0.80, "label": "change render.py", "kind": "edit",
         "target": "/app/src/render.py", "move": "fix"},
        {"p": 0.12, "label": "read render.py first", "kind": "read",
         "target": "/app/src/render.py", "move": "inspect"},
        {"p": 0.08, "label": "run the check or tests now", "kind": "run",
         "target": "", "move": "run_check"},
    ],
    "margin": 0.68,
    "confidence": 0.80,
    "mindset": {"scope": -0.5, "rigour": 1.0},
}

LEGACY_PROSE = (
    "[DECISION READING | DECISION-LANE | PROVENANCE-LOGGED]\n"
    "  58%  run the check or tests now and read the result\n"
    "  20%  search the tree for the other sites this affects\n"
    "  dials: scope widen (+0.41) | rigour verify (+0.61)\n"
    "  reading, not an instruction: it does not override the user's ask\n"
)


def _dist():
    return {"answers": {"action": {"probabilities":
                                   {"a1": 0.8, "a2": 0.12, "a3": 0.05}}},
            "scope": {"score": 1}, "rigour": {"score": 4}}


def _field_pin(block):
    """The G1 pin predicate: decision group + >=1 shared spine field."""
    got = {lab for lab, _ in ef.parse_fields(block)}
    assert "DECISION.OPTIONS" in got, got
    assert "DECISION.WEIGHTS" in got, got
    assert got & set(ef.SHARED_FIELDS), "at least one shared spine field: %s" % sorted(got)
    return got


def test_decision_render_speaks_emit_fields2():
    block = dx.render(PARSED)
    _field_pin(block)
    f = ef.fields_dict(block)
    assert f["TAKE"] == "change render.py"
    assert f["DECISION.OPTIONS"].startswith("1) change render.py")
    assert "80%" in f["DECISION.WEIGHTS"]
    assert ef.validate("decision", block) == []
    # the contract stays the last line(s) of the block, verbatim
    assert dx.USE_CONTRACT in block
    assert block.endswith(dx.USE_CONTRACT)


def test_negative_control_legacy_prose_block_fails_the_field_pin():
    """Without the fix the block was prose: zero fields, so the pin must fail."""
    got = {lab for lab, _ in ef.parse_fields(LEGACY_PROSE)}
    assert "DECISION.OPTIONS" not in got and "DECISION.WEIGHTS" not in got
    assert not (got & set(ef.SHARED_FIELDS))
    try:
        _field_pin(LEGACY_PROSE)
    except AssertionError:
        pass
    else:
        raise AssertionError("prose block unexpectedly passed the EMIT-FIELDS/2 pin")


def test_decision_render_survives_compose_unchanged_semantics():
    block = dx.render(PARSED)
    composed = ef.compose("decision", block)
    assert ef.validate("decision", composed) == []
    f = ef.fields_dict(composed)
    assert f["DECISION.OPTIONS"] == ef.fields_dict(block)["DECISION.OPTIONS"]
    assert f["DECISION.WEIGHTS"] == ef.fields_dict(block)["DECISION.WEIGHTS"]
    assert f["DIALS"] == ef.fields_dict(block)["DIALS"]


def test_carrier_holding_a_decision_reading_has_one_fence(monkeypatch):
    monkeypatch.setattr(rl, "_transport", lambda *a, **k: _dist())
    monkeypatch.setattr(rl, "_jev_model", lambda c: "jev-test")
    monkeypatch.setattr(ui, "_section",
                        lambda: {"emit_inject_enabled": True,
                                 "emit_inject_max_chars": 8000})
    monkeypatch.setattr(pr, "_turn_id", lambda sid: 7)
    ui.reset_state()
    pr.clear_state()
    rl.clear(SID)
    try:
        block = rl.fire(SID, "terminal", BODY, ON, ask="fix the renderer")
        assert block and "DECISION.OPTIONS" in block
        req = {"messages": [{"role": "user", "content": "fix the renderer"}]}
        assert rl.inject_pass(req, SID) is True
        # lane material is stored UNFENCED; the carrier owns the one fence
        mat = pr.read_lane_material(SID, "decision", turn_bound=False).get("text") or ""
        assert rl._FENCE_HEAD not in mat and rl._FENCE_TAIL not in mat
        assert ui.inject_turn_emit(req, SID, turn_id=7, seam="llm_request") == 1
        marker = frames.platform_rule_marker(frames.EMIT_ENVELOPE_RULE_ID)
        carriers = [m for m in req["messages"]
                    if marker in str(m.get("content") or "")]
        assert len(carriers) == 1
        carrier = str(carriers[0]["content"])
        assert carrier.count("BEGIN ROUTER READING") == 1, carrier
        assert carrier.count("END ROUTER READING") == 1, carrier
        assert frames.strip_platform_rule_blocks(carrier) == ""
        assert "DECISION.OPTIONS" in carrier and "DECISION.WEIGHTS" in carrier
    finally:
        ui.reset_state()
        pr.clear_state()
        rl.clear(SID)
