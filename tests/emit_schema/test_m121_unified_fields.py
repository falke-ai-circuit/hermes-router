"""M121 — the unified EMIT-FIELDS schema on every lane, both seams.

Pins:
  D1  compose(lane, material) emits the shared spine before the lane group,
      BODY last, for frontier and decision material carrying all five fields.
  D2  a lane with no source for a spine field omits it (no DIALS/WINNING
      without claims; no READ/SHADOW/DIALS without envelope/verdict source).
  D3  validate(lane, text) accepts every field this spec adds.
  D4  the frontier PRE advisory injected into main is the SAME bytes noted
      into the lane-material store (M113 contract kept).
  A1  PRE + POST frontier prompts carry the field grammar.
  A2  _frontier_fields claims READ/LIMITS/SHADOW, the four claim lines and
      gates -> FRONTIER.CLAIM.* / FRONTIER.GATES.
  A3  DIALS + FRONTIER.WINNING are DERIVED from povs (same numbers).
  B   decision carries envelope["ask"] (collapsed, <=200, omitted when
      empty); both renderers emit READ/TAKE/SHADOW/DIALS from one builder.
  C1  unc_template FIELDS keeps DIALS and the parse treats it optional.
"""
from __future__ import annotations

import os
import sys

PLUGIN_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PARENT_DIR = os.path.dirname(PLUGIN_DIR)
for _p in (PLUGIN_DIR, PARENT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from hermes_router import anchor_exec as ax  # noqa: E402
from hermes_router import completion_audit as ca  # noqa: E402
from hermes_router import decision as dec  # noqa: E402
from hermes_router import decision_midturn as dmt  # noqa: E402
from hermes_router import povs  # noqa: E402
from hermes_router import unc_template as uct  # noqa: E402
from hermes_router.features.banners import emit_fields as ef  # noqa: E402

FRONTIER_MATERIAL = (
    "▌**READ** normalize the emit blocks\n"
    "▌**TAKE** ship the unified spine\n"
    "▌**SHADOW** the render edge drops fields\n"
    "▌**LIMITS** live lane not probed\n"
    "▌**FRONTIER.POV.PRACTITIONER** shared on the actual system\n"
    "▌**FRONTIER.POV.OUTSIDER** why would anyone do this\n"
    "▌**FRONTIER.POV.SKEPTIC** distrust the config word\n"
    "▌**FRONTIER.POV.WORLD-KNOWLEDGE** established practice\n"
    "▌**FRONTIER.POV.PERSON** protect the time spent\n"
    "explorer: 0.2 | widen the surface\n"
    "verifier: 0.3 | check the claim\n"
    "skeptic: 0.9 | distrust the premise\n"
    "operator: 0.1 | just move\n"
    "gates: precedent=0 consequence=1\n"
    "next step: run the delivery suite\n"
)

CLAIMS = {"explorer": 0.2, "verifier": 0.3, "skeptic": 0.9, "operator": 0.1}


def test_d1_frontier_compose_spine_first_lane_group_body_last():
    out = ef.compose("frontier", FRONTIER_MATERIAL)
    labels = [k for k, _ in ef.parse_fields(out)]
    for lab in ("READ", "TAKE", "SHADOW", "LIMITS", "DIALS"):
        assert lab in labels, lab
    assert labels.index("READ") < labels.index("TAKE") < labels.index("SHADOW")
    assert labels.index("SHADOW") < labels.index("LIMITS") < labels.index("DIALS")
    # spine before the lane group
    lane_labels = [l for l in labels if l.startswith("FRONTIER.")]
    assert lane_labels, labels
    assert labels.index("DIALS") < labels.index(lane_labels[0])
    assert "**BODY**" in out
    assert out.index("**FRONTIER.") < out.index("**BODY**")
    assert ef.validate("frontier", out) == []


def test_d1_decision_compose_spine_first_lane_group_body_last():
    env = {"ask": "ship the fix or revert", "final_objective": "ship",
           "options": [{"id": "opt-1", "label": "ship", "risk": "reversible"}]}
    verdict = {"choice": "opt-1", "confidence": 0.8,
               "mindset": {"scope": 0.2, "rigour": -0.3}}
    block = dmt._render_execution_fork_note(verdict, env)
    material = block + "\n▌**BODY**\nfree prose\n"
    out = ef.compose("decision", material)
    labels = [k for k, _ in ef.parse_fields(out)]
    for lab in ("READ", "TAKE", "SHADOW", "LIMITS", "DIALS"):
        assert lab in labels, lab
    assert labels.index("READ") < labels.index("TAKE") < labels.index("SHADOW")
    assert labels.index("DIALS") < labels.index("DECISION.GOAL")
    assert "**BODY**" in out
    assert out.index("**DECISION.") < out.index("**BODY**")
    assert ef.validate("decision", out) == []


def test_d2_frontier_no_claims_omits_dials_and_winning():
    material = ("▌**READ** the ask\n"
                "▌**TAKE** the answer\n"
                "▌**SHADOW** the risk\n"
                "▌**LIMITS** none\n"
                "plain body line\n")
    out = ef.compose("frontier", material)
    d = ef.fields_dict(out)
    assert "DIALS" not in d
    assert "FRONTIER.WINNING" not in d
    assert "FRONTIER.CLAIM.EXPLORER" not in d


def test_d2_decision_no_source_omits_spine_fields():
    env = {"options": [{"id": "opt-1", "label": "ship"}]}
    verdict = {"choice": "opt-1", "confidence": 0.8}
    for render in (dmt._render_execution_fork_note,
                   dmt._render_collapsed_route):
        d = ef.fields_dict(render(verdict, env))
        assert "READ" not in d
        assert "SHADOW" not in d
        assert "DIALS" not in d


def test_d3_validate_accepts_every_added_field():
    shared = ("▌**READ** x\n▌**TAKE** y\n▌**SHADOW** z\n▌**LIMITS** none\n"
              "▌**DIALS** scope=+0.20; rigour=-0.30\n")
    fr = shared + ("▌**FRONTIER.CLAIM.EXPLORER** 0.4 | note\n"
                   "▌**FRONTIER.GATES** precedent=0 consequence=1\n"
                   "▌**FRONTIER.WINNING** explorer\n")
    assert ef.validate("frontier", fr) == []
    dec = shared + "▌**DECISION.CHOICE** opt-1\n"
    assert ef.validate("decision", dec) == []
    assert ef.validate("uncensored", shared) == []


def test_d4_frontier_emit_carrier_carries_the_noted_bytes(monkeypatch):
    """v6.34.1 B4: the frontier advisory is lane material now — no direct
    `inject_platform_rule` at the note site. The ONE unified carrier carries
    the SAME bytes the lane-material store recorded (one compose builder)."""
    from hermes_router import pre_render as _pr
    from hermes_router.features.banners import unified_inject as _ui

    sid = "m121-d4"
    _ui.reset_state()
    _pr.clear_state()
    monkeypatch.setattr(_ui, "_section",
                        lambda: {"emit_inject_enabled": True,
                                 "emit_inject_max_chars": 8000})
    monkeypatch.setattr(_pr, "_turn_id", lambda s: 7)
    block = ef.compose("frontier", FRONTIER_MATERIAL)
    _pr.note_lane_material(sid, "frontier", block, trigger="risk")
    req = {"messages": [{"role": "user", "content": "hi"}]}
    assert _ui.inject_turn_emit(req, sid, turn_id=7,
                                seam="llm_request") == 1
    carriers = [m for m in req["messages"]
                if "unified_emit_envelope" in str(m.get("content") or "")]
    assert len(carriers) == 1
    body = str(carriers[0].get("content") or "")
    assert block in body
    rec = _pr.read_lane_material(sid, "frontier")
    assert rec.get("blocks") == [block]


def test_a1_prompts_carry_the_field_grammar():
    pre = ax.build_orientation_frame("ADD a health endpoint")
    post = ca._pov_instruction()
    for text in (pre, post):
        for marker in ("▌**READ**", "▌**TAKE**", "▌**SHADOW**",
                       "▌**LIMITS**", "▌**FRONTIER.POV.", "▌**FRONTIER.CLAIM."):
            assert marker in text, marker


def test_a2_parser_claims_spine_claim_and_gate_lines():
    fields, rest = ef._frontier_fields(FRONTIER_MATERIAL)
    d = dict(fields)
    assert d["READ"] == "normalize the emit blocks"
    assert d["LIMITS"] == "live lane not probed"
    assert d["SHADOW"] == "the render edge drops fields"
    assert d["FRONTIER.CLAIM.EXPLORER"] == "0.2 | widen the surface"
    assert d["FRONTIER.CLAIM.VERIFIER"] == "0.3 | check the claim"
    assert d["FRONTIER.CLAIM.SKEPTIC"] == "0.9 | distrust the premise"
    assert d["FRONTIER.CLAIM.OPERATOR"] == "0.1 | just move"
    assert d["FRONTIER.GATES"] == "precedent=0 consequence=1"
    # unclaimed prose stays in the body verbatim
    assert "next step: run the delivery suite" in rest


def test_a2_existing_claim_line_mapping_still_works():
    fields, _ = ef._frontier_fields(
        "The single biggest risk is that the change persists.\n"
        "synthesis: the risk is permanent bad state.")
    d = dict(fields)
    assert d["SHADOW"] == "The single biggest risk is that the change persists."
    assert d["TAKE"] == "the risk is permanent bad state."


def test_a3_dials_and_winning_are_derived_from_povs():
    fields, _ = ef._frontier_fields(FRONTIER_MATERIAL)
    d = dict(fields)
    dials = povs.dials_from_claims(CLAIMS)
    assert d["DIALS"] == "scope=%+0.2f; rigour=%+0.2f" % (
        dials["scope"], dials["rigour"])
    assert d["FRONTIER.WINNING"] == povs.winning_voice(CLAIMS)
    # and compose keeps them once, in spine order
    out = ef.compose("frontier", FRONTIER_MATERIAL)
    assert out.count("**DIALS**") == 1
    assert out.count("**FRONTIER.WINNING**") == 1


def test_b1_envelope_carries_the_ask_collapsed_and_capped():
    req = {"ask": {"text": "  line one\n\n   line two   " + "x" * 300},
           "extras": {"decision": {}}, "context": {}, "stance": {},
           "agent_card": {}}
    env = dec._envelope_from_request(req)
    ask = env.get("ask", "")
    assert ask.startswith("line one line two")
    assert "\n" not in ask and "  " not in ask
    assert len(ask) <= 200
    env2 = dec._envelope_from_request({"ask": {"text": "   "},
                                       "extras": {"decision": {}},
                                       "context": {}, "stance": {},
                                       "agent_card": {}})
    assert "ask" not in env2
    # build_envelope carries it too
    env3 = dec.build_envelope("s-m121-ask", "redis or memcached?",
                              ["redis", "memcached"], "pre")
    assert env3.get("ask") == "redis or memcached?"


def test_b2_b3_b4_both_renderers_emit_read_take_shadow_dials():
    env = {"ask": "ship the narrow fix or revert the branch",
           "options": [
               {"id": "opt-1", "label": "ship the narrow fix",
                "risk": "reversible"},
               {"id": "opt-2", "label": "revert the branch",
                "risk": "irreversible"}],
           "weighting": {"weights": {"opt-1": 0.7, "opt-2": 0.3},
                         "band": "strong"},
           "fork_class": "delivery_vs_revert"}
    verdict = {"choice": "opt-1", "confidence": 0.82,
               "mindset": {"scope": 0.2, "rigour": -0.3}}
    for render in (dmt._render_execution_fork_note,
                   dmt._render_collapsed_route):
        out = render(verdict, env)
        assert ef.validate("decision", out) == []
        d = ef.fields_dict(out)
        assert d["READ"] == env["ask"]
        assert d["TAKE"] == "ship the narrow fix"
        assert d["SHADOW"] == "risk: reversible"
        assert d["DIALS"] == "scope=+0.20; rigour=-0.30"


def test_b5_renderers_share_one_spine_builder():
    assert callable(dmt._decision_spine_fields)
    src = open(os.path.join(PLUGIN_DIR, "decision_midturn.py"),
               encoding="utf-8").read()
    assert src.count("_decision_spine_fields(verdict, envelope") == 2


def test_c1_unc_template_dials_is_parsed_and_optional():
    assert "DIALS" in uct.FIELDS
    assert "▌**DIALS**" in uct.block()
    with_dials = (
        "### HERMES-ROUTER RENDER/1 · uncensored · shadow-self · technical · fulfill\n"
        "▌**READ** the ask\n"
        "▌**SHADOW** the risk\n"
        "▌**LEVERAGE** the path\n"
        "▌**ASSIMILATION** the wording\n"
        "▌**LIMITS** none\n"
        "▌**DIALS** scope=+0.20; rigour=-0.30\n"
        "▌**BODY**\nbody\n")
    out = uct.parse(with_dials)
    assert out["fields"]["DIALS"] == "scope=+0.20; rigour=-0.30"
    without = with_dials.replace(
        "▌**DIALS** scope=+0.20; rigour=-0.30\n", "")
    out2 = uct.parse(without)
    assert "DIALS" not in out2["missing"]
    assert ef.validate("uncensored", with_dials) == []
