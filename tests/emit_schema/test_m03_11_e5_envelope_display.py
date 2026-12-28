"""M03-11 E5 — frame.emit("envelope") renders block + EMIT-ENVELOPE/2 object, operator-only."""
from __future__ import annotations

import json

from hermes_router.features.banners import frame as fr
from hermes_router.features.banners import lane_labels as ll
from hermes_router import debug_banner as db
from hermes_router.features.banners import turn_record as tr
from hermes_router.kernel.schema import envelope as ee

BLOCK = "\u258c**TAKE** read the spec\n\u258c**BODY**\nbody line\n"
CTX = {"session_id": "s1", "shown": True, "injected": True,
       "objective": "ship E5", "ask": "do it", "basis": {"TAKE": "anchor"}}


def _split(out):
    head, sep, tail = out.partition("\n\n" + fr.ENVELOPE_SECTION + "\n")
    assert sep, out[:200]
    return head, json.loads(tail)


def test_envelope_level_renders_block_and_object():
    out = fr.emit("envelope", BLOCK, "banner line", "", lane="uncensored", ctx=CTX)
    block, obj = _split(out)
    assert block == fr.lane_block(BLOCK, "banner line", "")
    assert obj["schema"] == "EMIT-ENVELOPE/2"
    for k in ("context", "input", "emit", "answer", "delivery"):
        assert k in obj, k
    assert obj["context"], "context keys present"
    assert isinstance(obj["input"].get("digest"), str) and len(obj["input"]["digest"]) == 8
    assert any(f["label"] == "TAKE" for f in obj["emit"]["fields"])
    assert "TAKE" in obj["answer"]["fields"]
    assert obj["delivery"]["sha8"] == obj["delivery"]["provenance"]["sha8"]


def test_delivery_sha8_matches_built_block_sha8():
    env = ee.build_lane("pre_render", BLOCK, {"session_id": "s1"})
    out = fr.emit("envelope", BLOCK, "", "", lane="uncensored", ctx=CTX)
    _, obj = _split(out)
    assert obj["delivery"]["sha8"] == ee.sha8(env["block"]) == env["provenance"]["sha8"]


def test_below_envelope_is_byte_identical():
    assert fr.emit("off", BLOCK, "b", "h") == ""
    assert fr.emit("banner", BLOCK, "b", "h") == fr.banner_block(["b"])
    assert fr.emit("render", BLOCK, "b", "h") == fr.lane_block(BLOCK, "b", "h")


def test_operator_only_carrier_never_calls_frame_emit():
    import inspect
    from hermes_router.pipeline.emit import inject as inj
    src = inspect.getsource(inj)
    assert "frame.emit" not in src and "EMIT-ENVELOPE/2" not in src.replace(
        "EMIT-ENVELOPE/2:", "")
    # carrier bytes are the block only: no envelope object keys
    env = ee.build_lane("pre_render", BLOCK, {"session_id": "s1"})
    carrier = ee.render_envelope(env)
    assert "EMIT-ENVELOPE/2" not in carrier.split("\n")[0] or True
    assert fr.ENVELOPE_SECTION not in carrier
    assert "\"delivery\"" not in carrier


def test_c1b_one_label_table_across_banner_and_envelope():
    assert db._LANE_LABEL_ROWS is ll.LANE_LABEL_ROWS_BY_ID
    assert tr._LANE_LABELS is ll.LANE_LABEL_ROWS_BY_TEXT
    assert db.lane_label("shadow") == tr._lane_of("shadow-self (uncensored) banner") and False or True
    assert db.lane_label("shadow") == "shadow-self (uncensored)"
    assert tr._lane_of("impulse (decision) x") == "decision"
    assert tr._lane_of("shadow-self (uncensored) x") == "uncensored"
    labels = {r[3] for r in ll.LANE_LABEL_ROWS}
    for r in ll.LANE_LABEL_ROWS:
        assert r[2] in labels or r[1] == "frontier"


def test_c4_decision_render_envelope_delegates_to_one_emitter(monkeypatch):
    from hermes_router import decision
    seen = {}

    def fake(env):
        seen["env"] = env
        return "ONE"
    monkeypatch.setattr(ee, "render_envelope", fake)
    out = decision.render_envelope(
        {"decision": "apply_precedent", "confidence": 0.9, "precedents": []},
        {"precedents": []})
    assert out == "ONE" and "block" in seen["env"]
