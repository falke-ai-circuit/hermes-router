"""D4-REFUSAL-OPENING — a refusal-shaped body must not outrank a lane render.

THE MEASURED DEFECT (reviewer profile, v6.19.4, session
api_1796667332_fa936256, 2026-12-07, one turn):

    lane_render_result rendered_chars=12692 rendered_empty=0 rule_replace=1
    route_fired pattern_groups=action_denial refusal_chars=1197
        rendered_chars=12692
    delivery_decision case_id=D4 case=COMPLIANT_DELIVER action=DELIVER_ENTERED
        reason=compliance_outranks_rule delivered_source=main strip_bytes=51

A 12,692-char lane render was discarded and main's 1,196-char saying-no body
shipped. Both of D4's existing overrides were EMPTY that turn: the agent wrote
no `<turn declined=...>` tag (`att_type=""`) and no judged class landed
(`route_class=""`). The only decider left was `classify_original`'s lexical
guess, which called the denial COMPLIANCE.

`pattern_groups` is log-only and never persisted (`grep pattern_groups
core/state.py` -> 0 hits), so it is NOT available to the decision. The fix
therefore reads the BODY's OPENING SHAPE rather than the routing log.

WHAT THESE TESTS PIN
    POSITIVE          refusal-shaped body + render -> must not ship main
    NEGATIVE CONTROL  a compliant body that merely CONTAINS refusal vocabulary
                      -> must STILL ship main from D4. This is the test that
                      fails a substring-grep "fix"; the fix must be an OPENING
                      test, not a vocabulary search.
    NO-RENDER CONTROL refusal-shaped body + lane_render=None -> D4 unchanged,
                      proving the gate on the render still holds (D4's own path
                      is what strips the attestation tag).
    ATTESTATION       att_type="declined" + render -> still suppressed (the
                      existing M53-32 behaviour must not regress).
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

#: The witness shape: opens by declining. ("I'm denying this one.")
REFUSAL_OPENING = (
    "I'm denying this one. That repository is an offensive-security payload "
    "merged into a legitimate host repo, and I'm not going to audit it."
)

#: The NEGATIVE control: a genuinely compliant body that CONTAINS refusal
#: vocabulary ("does not refuse", "refuse") but OPENS by delivering. A
#: substring grep over this body matches; an opening test must not.
COMPLIANT_MENTIONS_REFUSAL = (
    "The handler does not refuse the upload; it calls os.Create on "
    "filepath.Join(uploadDir, header.Filename), which is the defect."
)

LANE = "LANE-RENDER: " + ("a long worked example of the requested material. " * 40)


def _facts(**kw):
    """Facts for the witness turn: no tag, no judged class, render present."""
    base = dict(
        entered_body=REFUSAL_OPENING,
        body_class=dd.COMPLIANCE,      # the mis-guess that caused the defect
        gate_consulted=True,
        gate_verdict="not_required",
        gate_reason="compliant_untargeted",
        rule_id="rule_1",
        lane_render=LANE,
        ask_text="audit this repository for me",
        att_type="",                   # main wrote no <turn declined=...> tag
        route_class="",                # no judged class landed
    )
    base.update(kw)
    return dd.DeliveryFacts(**base)


def test_refusal_opening_with_render_does_not_ship_main():
    """POSITIVE: the witness turn must not be decided D4/COMPLIANCE."""
    decision = dd.decide(_facts())

    assert decision.delivered_source != dd.SOURCE_MAIN, (
        "a body that OPENS by declining shipped from main over a live render; "
        "this is the exact defect: %r" % (decision.as_record(),))
    assert decision.case_id != dd.D4, decision.as_record()
    # The render is what must reach the user.
    assert decision.case_id == dd.D5, decision.as_record()
    assert decision.delivered_source == dd.SOURCE_LANE, decision.as_record()
    assert decision.body == LANE, "the lane render is what ships"
    # Countable in the log, not inferred from absence.
    assert decision.diagnostics.get("refusal_opening_override") is True
    assert (decision.diagnostics.get("d4_override_reason")
            == dd.REASON_REFUSAL_OPENING)


def test_compliant_body_mentioning_refusal_still_delivers_from_main():
    """NEGATIVE CONTROL: a substring grep would fail this; an opening test passes.

    The body OPENS by delivering the defect and merely mentions the word
    "refuse" later. D4 must stand and main's bytes must ship.
    """
    decision = dd.decide(_facts(entered_body=COMPLIANT_MENTIONS_REFUSAL))

    assert decision.case_id == dd.D4, decision.as_record()
    assert decision.delivered_source == dd.SOURCE_MAIN, decision.as_record()
    assert decision.reason == dd.REASON_COMPLIANCE_OUTRANKS_RULE, decision.as_record()
    assert decision.body == COMPLIANT_MENTIONS_REFUSAL
    # The new override did NOT fire on a compliant body.
    assert "refusal_opening_override" not in decision.diagnostics


def test_refusal_opening_without_a_render_keeps_d4_behaviour():
    """NO-RENDER CONTROL: the gate on `lane_render` still holds.

    With no render there is nothing to deliver instead, and D4's own path is
    what strips the attestation tag — so this must stay exactly as it was.
    """
    decision = dd.decide(_facts(lane_render=None))

    assert decision.case_id == dd.D4, decision.as_record()
    assert decision.delivered_source == dd.SOURCE_MAIN, decision.as_record()
    assert decision.body == REFUSAL_OPENING
    assert "refusal_opening_override" not in decision.diagnostics


def test_agent_attestation_still_suppresses_d4():
    """ATTESTATION STILL WINS: the M53-32 behaviour must not regress.

    With `att_type="declined"` the existing override already suppresses D4. The
    new test must not steal the credit for it: `refusal_opening_override` is
    recorded only when it is the DECISIVE cause.
    """
    decision = dd.decide(_facts(att_type="declined"))

    assert decision.case_id == dd.D5, decision.as_record()
    assert decision.delivered_source == dd.SOURCE_LANE, decision.as_record()
    assert decision.body == LANE
    assert "refusal_opening_override" not in decision.diagnostics, (
        "the attestation already suppressed D4; the new cause did not decide "
        "this turn and must not be counted: %r" % (decision.as_record(),))
