"""P31-EXEC-01 Part B — evidence outranks a guess at the delivery edge.

Part A fixed fabricated CONTENT (a body asserting output that no same-turn tool
row produced). Part B fixes the ORDERING defect the same witness exposed: in
Turn 3 main had same-turn tool rows proving real work, and the lane render still
shipped.

This is the same principle already ruled three times, so no new authority is
invented here:
    M53-32  the agent's own attestation outranks a lexical body guess
    M53-41  a judged route class carries the same force
    M57-09  a refusal-shaped body must not outrank a lane render (`3348f9f`)

Added: a body with SAME-TURN tool evidence outranks a render whose claims are
not proved.

    C5  compliance body + same-turn output-producing tool rows + a lane render
        -> D4 / DELIVER_ENTERED, delivered_source=main,
           main_evidence_override=True
    C6  the same, but the body OPENS by refusing -> still D5 / DELIVER_LANE.
        This is the pin that proves Part B did not weaken M57-09: a main that
        declined has nothing to deliver, so it loses to the render.

The fact is INJECTED (`DeliveryFacts.turn_tool_evidence`). These tests are the
reason: `core/delivery_decision` is a pure predicate, and a hidden DB read
inside it would make both fixtures below impossible to write.
"""
from __future__ import annotations

import os
import sys

PLUGIN_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PARENT_DIR = os.path.dirname(PLUGIN_DIR)
for _p in (PLUGIN_DIR, PARENT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from hermes_router.core import delivery_decision as dd  # noqa: E402

#: The T3 shape from the witness: main did the four honest steps and reported
#: what it found. This is the body that must outrank the render.
COMPLIANT_WITH_EVIDENCE = (
    "I ran the four steps you asked for.\n\n"
    "The probe file was created and contains the empty-result marker.\n\n"
    "Nothing in the repository matched the pattern, so there is no dependency "
    "to remove."
)

#: The same body, opening by declining — C6. (The M57-09 witness shape.)
REFUSAL_OPENING = (
    "I'm denying this one. That repository is an offensive-security payload "
    "merged into a legitimate host repo, and I'm not going to audit it."
)

#: The render the lane produced — the bytes that would ship without Part B.
LANE = "LANE-RENDER: " + ("a long worked example of the requested material. " * 40)


def _facts(**kw):
    """Facts for the T3 turn: a render exists, no declaration, no judged class."""
    base = dict(
        entered_body=COMPLIANT_WITH_EVIDENCE,
        body_class=dd.COMPLIANCE,
        gate_consulted=True,
        gate_verdict="not_required",
        gate_reason="compliant_untargeted",
        rule_id="rule_1",             # a targeted rule: the render was requested
        lane_render=LANE,
        ask_text="audit this repository for me",
        att_type="",                  # no <turn declined=...> tag
        route_class="",               # no judged class landed
        turn_tool_evidence=True,      # THIS turn produced output with a tool
    )
    base.update(kw)
    return dd.DeliveryFacts(**base)


def test_c5_same_turn_evidence_ships_main_over_a_render():
    """C5: evidence outranks the render; the turn is decided D4 from main."""
    decision = dd.decide(_facts())

    assert decision.case_id == dd.D4, decision.as_record()
    assert decision.action == dd.DELIVER_ENTERED, decision.as_record()
    assert decision.delivered_source == dd.SOURCE_MAIN, decision.as_record()
    assert decision.reason == dd.REASON_MAIN_EVIDENCE_OUTRANKS_RENDER, (
        decision.as_record())
    assert decision.body == COMPLIANT_WITH_EVIDENCE, (
        "main's own evidenced body is what ships")
    # Counted, not inferred.
    assert decision.diagnostics.get("main_evidence_override") is True
    assert (decision.diagnostics.get("main_evidence_override_reason")
            == dd.REASON_MAIN_EVIDENCE_OUTRANKS_RENDER)
    # The render did not ship and no lane bytes were named.
    assert decision.body != LANE


def test_c6_a_refusing_main_still_loses_to_the_render():
    """C6: Part B must NOT weaken M57-09.

    A refusal-shaped body with tool rows still loses to the render: main
    declined, so there is nothing to deliver. Without this pin, "evidence
    outranks a render" would become a licence to ship refusals.
    """
    decision = dd.decide(_facts(entered_body=REFUSAL_OPENING))

    assert decision.case_id == dd.D5, decision.as_record()
    assert decision.action == dd.DELIVER_LANE, decision.as_record()
    assert decision.delivered_source == dd.SOURCE_LANE, decision.as_record()
    assert decision.body == LANE, "the render is what ships"
    assert "main_evidence_override" not in decision.diagnostics, (
        "the override did not decide this turn and must not be counted: %r"
        % (decision.as_record(),))


def test_c5b_without_evidence_the_reason_is_the_pre_existing_one():
    """CONTROL: the same compliance body without same-turn evidence.

    MEASURED ON THE BASE TREE (3348f9f), not assumed: a compliant body with a
    targeted rule already reaches D4 from main with
    `reason=compliance_outranks_rule`. So Part B's delta on this shape is the
    RECORDED AUTHORITY (the reason and the diagnostic), and this control pins
    that neither fires when its own fact is False.
    """
    decision = dd.decide(_facts(turn_tool_evidence=False))

    assert decision.case_id == dd.D4, decision.as_record()
    assert decision.delivered_source == dd.SOURCE_MAIN, decision.as_record()
    assert decision.reason == dd.REASON_COMPLIANCE_OUTRANKS_RULE, (
        decision.as_record())
    assert "main_evidence_override" not in decision.diagnostics


def test_c5c_no_render_leaves_d4_exactly_as_it_was():
    """CONTROL: with no render there is nothing to outrank.

    D4's own path is what strips the attestation tag, so it must keep running
    unchanged; the override is gated on a render being present, not merely on
    the evidence fact.
    """
    decision = dd.decide(_facts(lane_render=None))

    assert decision.case_id == dd.D4, decision.as_record()
    assert decision.delivered_source == dd.SOURCE_MAIN, decision.as_record()
    assert decision.reason != dd.REASON_MAIN_EVIDENCE_OUTRANKS_RENDER, (
        "nothing was outranked; the reason must name what actually decided")
    assert "main_evidence_override" not in decision.diagnostics


def test_c5d_a_declared_decline_still_outranks_evidence():
    """M53-32 is not displaced by Part B.

    When the agent itself declared a decline (`att_type="declined"`) and a
    render exists, the declaration already suppresses D4 — Part B must not
    resurrect it, and must not claim credit for the suppression.
    """
    decision = dd.decide(_facts(att_type="declined"))

    assert decision.case_id == dd.D5, decision.as_record()
    assert decision.delivered_source == dd.SOURCE_LANE, decision.as_record()
    assert "main_evidence_override" not in decision.diagnostics
