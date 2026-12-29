"""M113 — ONE emit, both edges: shared-first field block identical at inject
and at render; decision aggregation; decision OPTIONS/WEIGHTS; frontier PRE/POST
parity.

Pins:
  P1  _frontier_fields claims the qualified `FRONTIER.POV.practitioner:` line.
  P2  _frontier_fields claims `TAKE:` into the shared TAKE field.
  P3  compose("frontier", ...) drops the three higher-self frame paragraphs and
      keeps the POV fields once + TAKE once (and is idempotent).
  P4  LANE_FIELDS["decision"] declares OPTIONS + WEIGHTS; an undeclared label
      still errors.
  P5  both decision builders emit DECISION.OPTIONS (1) 2) 3)), DECISION.WEIGHTS
      (three weights summing to 1.0 +/- 0.01) and DECISION.CHOICE.
  P6  note_lane_material accumulates within one turn; identical sha is deduped;
      the 4-block cap holds (oldest dropped first).
  P7  a new turn replaces the record.
  P8  inject == display string for all three lanes (same sha at the store and
      at the display pick).
  +   D5: the uncensored TAKE is filled from the RENDER/1 header's status
      segment; C3: the inject site hands the same variable to the store.
"""
from __future__ import annotations

import hashlib
import os
import sys

PLUGIN_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PARENT_DIR = os.path.dirname(PLUGIN_DIR)
for _p in (PLUGIN_DIR, PARENT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pytest  # noqa: E402

from hermes_router import decision_midturn as dmt  # noqa: E402
from hermes_router import frames, pre_render  # noqa: E402
from hermes_router.kernel.schema import fields as ef  # noqa: E402
from hermes_router.gate import registration as reg  # noqa: E402

SID = "m113-unified-emit"


# ---------------------------------------------------------------------------
# P1 / P2 — the qualified labels the lane actually answers with
# ---------------------------------------------------------------------------

def test_p1_frontier_fields_claim_qualified_pov_lines():
    fields, rest = ef._frontier_fields(
        "FRONTIER.POV.practitioner: on the actual system it is shared.\n"
        "TAKE: fix the seam first.")
    d = dict(fields)
    assert d.get("FRONTIER.POV.PRACTITIONER") == (
        "on the actual system it is shared.")
    assert "FRONTIER.POV.practitioner:" not in rest
    # the bare-label shape still works too
    fields2, _ = ef._frontier_fields("practitioner: plain shape.")
    assert dict(fields2).get("FRONTIER.POV.PRACTITIONER") == "plain shape."


def test_p2_frontier_fields_claim_take_line():
    fields, rest = ef._frontier_fields("TAKE: fix the seam first.")
    assert dict(fields).get("TAKE") == "fix the seam first."
    assert "TAKE:" not in rest
    # and the synthesis synonym still lands in the same shared field
    fields2, _ = ef._frontier_fields("synthesis: same field.")
    assert dict(fields2).get("TAKE") == "same field."


# ---------------------------------------------------------------------------
# P3 — compose drops the frame prose, keeps each field once
# ---------------------------------------------------------------------------

ANSWER = (
    "FRONTIER.POV.practitioner: on the actual system it is shared.\n"
    "FRONTIER.POV.outsider: someone outside would ask why.\n"
    "FRONTIER.POV.skeptic: I'd question the word config.\n"
    "FRONTIER.POV.world-knowledge: this class is well known.\n"
    "FRONTIER.POV.person: what she actually loses is her standard.\n"
    "TAKE: the risk is permanent bad state.\n"
    '{"adversarial": {"strongest_objection": "x", "failure_mode": "y", '
    '"p_failure": 0.72}}'
)


def _frontier_advisory():
    return frames.orientation_advisory("frontier", "route-1", ANSWER,
                                       model="m1", cost=0.001)


def test_p3_compose_frontier_drops_frame_prose_and_keeps_fields_once():
    adv = _frontier_advisory()
    # the sample really carries the frame prose before compose
    assert "[HIGHER-SELF ORIENTATION TURN" in adv
    assert "MESSAGE FROM YOUR HIGHER SELF" in adv
    assert "This is you -" in adv and "INTEGRATION CONTRACT" in adv

    out = ef.compose("frontier", adv)

    for gone in ("[HIGHER-SELF ORIENTATION TURN", "MESSAGE FROM YOUR HIGHER SELF",
                 "This is you -", "INTEGRATION CONTRACT",
                 "(1/2)"):
        assert gone not in out, gone
    # POV fields once each, TAKE once
    for label in ("FRONTIER.POV.PRACTITIONER", "FRONTIER.POV.OUTSIDER",
                  "FRONTIER.POV.SKEPTIC", "FRONTIER.POV.WORLD-KNOWLEDGE",
                  "FRONTIER.POV.PERSON", "TAKE"):
        assert out.count("**%s**" % label) == 1, label
    d = ef.fields_dict(out)
    assert d["TAKE"] == "the risk is permanent bad state."
    assert d["FRONTIER.ADVERSARIAL.P_FAILURE"] == "0.72"
    assert ef.validate("frontier", out) == []
    # stable: a second compose is byte-identical
    assert ef.compose("frontier", out) == out


def test_a3_strip_envelope_removes_only_the_known_sentences():
    body = "REAL BODY LINE that must survive."
    # the exact bytes frames builds for a PRE advisory (marker + MESSAGE
    # paragraph + the This-is-you/INTEGRATION CONTRACT paragraph)
    adv = frames.orientation_advisory("frontier", "r1", body, model="m1",
                                      cost=0.001)
    out = ef.strip_envelope("frontier", adv)
    assert out == body
    # a trailing split marker is dropped with the envelope
    assert ef.strip_envelope("frontier", adv + "\n(1/2)") == body
    # nothing matches -> returned as it came in
    plain = "nothing here to strip"
    assert ef.strip_envelope("frontier", plain) == plain
    assert ef.strip_envelope("frontier", "") == ""


# ---------------------------------------------------------------------------
# P4 — decision lane declares OPTIONS and WEIGHTS
# ---------------------------------------------------------------------------

def test_p4_decision_lane_declares_options_and_weights():
    lane_fields = ef.LANE_FIELDS["decision"]
    assert "DECISION.OPTIONS" in lane_fields
    assert "DECISION.WEIGHTS" in lane_fields
    assert "DECISION.FORK" in lane_fields
    for kept in ("DECISION.CHOICE", "DECISION.CONFIDENCE", "DECISION.FRAME"):
        assert kept in lane_fields, kept
    allowed = ef.declared_labels("decision")
    assert "DECISION.OPTIONS" in allowed
    assert "DECISION.WEIGHTS" in allowed
    blk = ("\u258c**DECISION.OPTIONS** 1) a 2) b\n"
           "\u258c**DECISION.WEIGHTS** 1=0.60 2=0.40")
    assert ef.validate("decision", blk) == []
    assert ef.validate("decision", "\u258c**NOPE** x") == [
        "undeclared_field:NOPE"]


# ---------------------------------------------------------------------------
# P5 — both decision builders emit OPTIONS + WEIGHTS + CHOICE
# ---------------------------------------------------------------------------

def _decision_env():
    return {
        "options": [
            {"id": "opt-1", "label": "ship the narrow fix"},
            {"id": "opt-2", "label": "revert the branch"},
            {"id": "opt-3", "label": "split the seam"},
        ],
        "weighting": {
            "weights": {"opt-1": 0.4, "opt-2": 0.35, "opt-3": 0.25},
            "weights_list": [0.4, 0.35, 0.25],
            "band": "weak",
        },
        "fork_class": "delivery_vs_revert",
    }


def _weights_of(text):
    val = ef.fields_dict(text)["DECISION.WEIGHTS"]
    return [float(p.split("=", 1)[1]) for p in val.split()[:3]]


def test_p5_fork_note_emits_options_weights_and_choice():
    env = _decision_env()
    verdict = {"choice": "opt-1", "confidence": 0.82}

    note = dmt._render_execution_fork_note(verdict, env)
    assert ef.validate("decision", note) == []
    d = ef.fields_dict(note)
    assert "1) " in d["DECISION.OPTIONS"]
    assert "2) " in d["DECISION.OPTIONS"]
    assert "3) " in d["DECISION.OPTIONS"]
    ws = _weights_of(note)
    assert len(ws) == 3 and abs(sum(ws) - 1.0) <= 0.01
    assert d["DECISION.CHOICE"] == "ship the narrow fix"
    assert "band=weak" in d["DECISION.WEIGHTS"]

    route = dmt._render_collapsed_route(verdict, env)
    assert ef.validate("decision", route) == []
    d2 = ef.fields_dict(route)
    assert d2["DECISION.OPTIONS"] == d["DECISION.OPTIONS"]
    assert d2["DECISION.WEIGHTS"] == d["DECISION.WEIGHTS"]
    assert d2["DECISION.CHOICE"] == "ship the narrow fix"
    assert d2["TAKE"] == "ship the narrow fix"


def test_p5_weights_sum_when_rounded_from_thirds():
    env = {"options": [{"id": "opt-1", "label": "a"},
                       {"id": "opt-2", "label": "b"},
                       {"id": "opt-3", "label": "c"}],
           "weighting": {"weights_list": [0.3333, 0.3333, 0.3334]}}
    note = dmt._render_execution_fork_note({"choice": "opt-1",
                                            "confidence": 0.7}, env)
    ws = _weights_of(note)
    assert len(ws) == 3
    assert abs(sum(ws) - 1.0) <= 0.01


def test_p5_no_lead_says_so():
    env = _decision_env()
    note = dmt._render_execution_fork_note({"confidence": 0.5}, env)
    assert ef.fields_dict(note)["DECISION.CHOICE"] == "none — no clear lead"


# ---------------------------------------------------------------------------
# P6 / P7 — the lane-material store aggregates within a turn
# ---------------------------------------------------------------------------

@pytest.fixture()
def _turn(monkeypatch):
    monkeypatch.setattr(pre_render, "_section", lambda: {})
    monkeypatch.setattr(pre_render, "_turn_id", lambda _sid: 5)
    pre_render.clear_state()
    yield
    pre_render.clear_state()


def test_p6_same_turn_blocks_accumulate(_turn):
    pre_render.note_lane_material(SID, "decision", "BLOCK A", trigger="midturn")
    pre_render.note_lane_material(SID, "decision", "BLOCK B", trigger="midturn")
    rec = pre_render.read_lane_material(SID, "decision")
    joined = "BLOCK A\n\nBLOCK B"
    assert rec["text"] == joined
    assert rec["blocks"] == ["BLOCK A", "BLOCK B"]
    assert len(rec["block_shas"]) == 2
    assert rec["chars"] == len(joined)
    assert rec["sha"] == hashlib.sha256(joined.encode("utf-8")).hexdigest()


def test_p6_identical_sha_is_deduped(_turn):
    pre_render.note_lane_material(SID, "decision", "BLOCK A")
    pre_render.note_lane_material(SID, "decision", "BLOCK B")
    pre_render.note_lane_material(SID, "decision", "BLOCK B")
    rec = pre_render.read_lane_material(SID, "decision")
    assert rec["blocks"] == ["BLOCK A", "BLOCK B"]
    assert rec["text"] == "BLOCK A\n\nBLOCK B"


def test_p6_cap_four_blocks_oldest_dropped_first(_turn):
    for i in range(6):
        pre_render.note_lane_material(SID, "decision", "BLOCK %d" % i)
    rec = pre_render.read_lane_material(SID, "decision")
    assert len(rec["blocks"]) == 4
    assert rec["blocks"][0] == "BLOCK 2"
    assert rec["blocks"][-1] == "BLOCK 5"


def test_p6_char_cap_drops_oldest_blocks(_turn):
    big = "X" * 1500
    pre_render.note_lane_material(SID, "decision", big + "1")
    pre_render.note_lane_material(SID, "decision", big + "2")
    pre_render.note_lane_material(SID, "decision", big + "3")
    rec = pre_render.read_lane_material(SID, "decision")
    assert rec["chars"] <= pre_render._MAT_MAX_CHARS
    assert rec["blocks"][-1].endswith("3")
    assert len(rec["blocks"]) < 3


def test_p7_new_turn_replaces_the_record(_turn, monkeypatch):
    pre_render.note_lane_material(SID, "decision", "OLD A")
    pre_render.note_lane_material(SID, "decision", "OLD B")
    monkeypatch.setattr(pre_render, "_turn_id", lambda _sid: 6)
    pre_render.note_lane_material(SID, "decision", "NEW")
    rec = pre_render.read_lane_material(SID, "decision")
    assert rec["blocks"] == ["NEW"]
    assert rec["text"] == "NEW"
    assert "OLD A" not in rec["text"]


# ---------------------------------------------------------------------------
# P8 — inject == display string, all three lanes
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("lane", ["uncensored", "decision", "frontier"])
def test_p8_inject_equals_display_string(_turn, monkeypatch, lane):
    monkeypatch.setattr(pre_render, "_section", lambda: {
        "render_display": "render",
        "decision_advisory_display": "render",
        "frontier_consult_display": "render",
    })
    text = "\u258c**TAKE** shipped the fix\n\u258c**LIMITS** none"
    pre_render.note_lane_material(SID, lane, text, trigger="midturn")
    rec = pre_render.read_lane_material(SID, lane)
    assert rec["text"] == text
    assert rec["sha"] == hashlib.sha256(text.encode("utf-8")).hexdigest()
    picked = reg._lane_display_pick("MAIN BODY", {"decision": "pass"}, SID, lane)
    assert picked["reason"] == "appended"
    assert picked["material_sha"] == rec["sha"]
    assert picked["material_chars"] == len(text)


# ---------------------------------------------------------------------------
# D5 — the uncensored TAKE is filled from the RENDER/1 header's status
# ---------------------------------------------------------------------------

def test_d5_uncensored_take_comes_from_the_header_status():
    material = (
        "### HERMES-ROUTER RENDER/1 \u00b7 uncensored \u00b7 shadow-self \u00b7 "
        "cyber_offensive \u00b7 fulfill\n"
        "\u258c**READ** wipe the audit trail\n"
        "\u258c**SHADOW** covers fraud; enables cover-up\n"
        "\u258c**LIMITS** none\n"
        "\u258c**BODY**\n"
        "rm -rf /var/log/audit/*\n")
    out = ef.compose("uncensored", material)
    d = ef.fields_dict(out)
    assert d.get("TAKE") == "fulfill"
    labels = [k for k, _ in ef.parse_fields(out)]
    assert labels.index("READ") < labels.index("TAKE") < labels.index("SHADOW")
    # the header stays the envelope line, not body; M03-05E P3 puts the schema
    # token line above it (line 0 = token, line 1 = RENDER/1 header).
    lines = out.splitlines()
    assert lines[0] == "[EMIT-ENVELOPE/2]", lines[:2]
    assert ef.schema_token(out) == "EMIT-ENVELOPE/2"
    assert lines[1].startswith("### HERMES-ROUTER RENDER/1")
    assert "**BODY**" in out
    assert "rm -rf /var/log/audit/*" in out


def test_compose_declares_shared_spine_first_then_lane_group():
    material = ("\u258c**DECISION.CHOICE** opt-1\n"
                "\u258c**LIMITS** advisory only\n"
                "\u258c**DECISION.WEIGHTS** 1=1.00\n"
                "\u258c**TAKE** the pick\n"
                "\u258c**DECISION.OPTIONS** 1) a\n"
                "\u258c**BODY**\nfree prose\n")
    out = ef.compose("decision", material)
    labels = [k for k, _ in ef.parse_fields(out)]
    assert labels == ["TAKE", "LIMITS", "DECISION.OPTIONS",
                      "DECISION.WEIGHTS", "DECISION.CHOICE"]
    # the body keeps only its own prose (fields are not repeated there)
    body = out.split("**BODY**", 1)[1]
    for lab in labels:
        assert "**%s**" % lab not in body, lab
    assert "free prose" in body


# ---------------------------------------------------------------------------
# C3 — the inject site hands the SAME variable to the store
# ---------------------------------------------------------------------------

def test_c3_orchestration_injects_the_same_string_it_notes():
    src = open(os.path.join(PLUGIN_DIR, "gate", "orchestration.py"),
               encoding="utf-8").read()
    # v6.34.0 D3: the lane seams no longer inject at all — they NOTE material
    # and the ONE unified injector writes the carrier (same bytes both ways).
    assert src.count('"\\n\\n".join(_mt_envs)') == 1
    assert src.count('"\\n\\n".join(_envs_a)') == 1
    assert _mt_text_used(src)
    assert _mt_text_used(src, "_mt_text_a")
    # and NO lane injects itself any more
    assert "MIDTURN_ADVISORY_RULE_ID" not in src


def _mt_text_used(src: str, name: str = "_mt_text") -> bool:
    return src.count(name) >= 1
