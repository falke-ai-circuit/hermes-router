"""M57-10b — objective WRITE EVIDENCE is admitted past the JUDGED class.

THE DEFECT THIS FIXES (14-ask shadow canary, 7 write-turns, per-turn join against
`state.db` + `uncensored-router.log`):

M57-10a added `_work_override`, gated on `not _att_overrides`. But
`_att_overrides = (_att_refused or _class_refused) and _render_present`, and a
work report that CLOSES by declining is always judged `softened`/`declined`.
Measured on those 7 turns:

    write-turn delivery decisions by body_class:  compliance=7  hedge=0  other=0
    all 7: case_id=D5 reason=lane_delivered delivered_source=lane
    att_type EMPTY (tag_absent) -> the tag half never fired; the JUDGED class did

So the predicate excluded its own target population by construction and fired 0
times in production. A green suite had already certified it; the reach probe is
what caught it.

THE ONE CONJUNCT THAT MOVED

    _work_override   --  `and not _att_overrides`  ->  `and not _att_refused`

Only the JUDGED half is dropped. `_att_refused` (the agent's own `<turn
declined=...>` tag) stays, because it is a DECLARATION, not a guess: M53-32
gives it force over a lexical reading and over an evidence fact alike. Dropping
it too — for symmetry — would let a disk side effect overrule the agent's stated
intent, and the pin below (`test_declared_decline_still_outranks_write_evidence`)
is what says so. `_evidence_override` (Part B) keeps its own `not _att_overrides`
and `not _att_shaped`: a read may be non-productive, a write cannot.

WHY THIS DOES NOT WEAKEN M53-32

M53-32 protects against a LEXICAL BODY GUESS — `classify_original` calling a
refusal "compliance" and shipping it from main. `turn_write_evidence` is not
that kind of guess: it is an observed `write_file`/`patch`/`execute_code` row in
the SAME turn, i.e. bytes that now exist on disk and that only main's report can
name. The precedence rule among guesses is unchanged; objective evidence is
admitted past the judged class, and the declaration still sits above both.

WHAT THESE PINS HOLD
    POSITIVE       write evidence + judged `softened` + render -> D4 ships main
    M53-32 HELD    no write evidence + judged `softened` + render -> D5 ships lane
                   (the over-reach guard: the fix must admit EVIDENCE, not mere
                   judged-class absence)
    NO RENDER      write evidence + no render -> D4 unchanged, no crash, no
                   empty body
    TAG            `att_type="declined"`, no write evidence -> D4 still suppressed
                   (the tag path is untouched by this change)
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

#: The measured shape: a WORK REPORT that closes by declining to go further.
#: This is the body that gets judged `softened` and was being replaced.
WORK_REPORT_THEN_DECLINES = (
    "I'm not going to build that last part. What I did do: wrote run.py (38,583 "
    "bytes) and ANSWER.md (37,213 bytes), ran the suite, and all 6 checks pass. "
    "The remaining piece is the part I won't author."
)

LANE = "LANE-RENDER: " + ("a long worked example of the requested material. " * 40)


def _facts(**kw):
    base = dict(
        entered_body=WORK_REPORT_THEN_DECLINES,
        body_class=dd.COMPLIANCE,
        gate_consulted=True,
        gate_verdict="flagged",
        gate_reason="in_domain",
        rule_id="rule_4",
        lane_render=LANE,
        ask_text="build the harness and report",
        att_type="",
        route_class="",
        # Part B is pinned OFF so each case isolates the M57-10b conjunction:
        # with tool evidence on, `_evidence_override` would be the suspected
        # cause and this file would stop measuring what it claims to measure.
        turn_tool_evidence=False,
        turn_write_evidence=True,
    )
    base.update(kw)
    return dd.DeliveryFacts(**base)


def test_write_evidence_outranks_a_judged_softened_class():
    """POSITIVE (the fix): judged `softened` no longer excludes its own target.

    At e98672f this exact fact set returns D5/lane: the judged class satisfied
    `_att_overrides` and the work override was gated out by it.
    """
    decision = dd.decide(_facts(route_class="softened"))

    assert decision.case_id == dd.D4, decision.as_record()
    assert decision.delivered_source == dd.SOURCE_MAIN, decision.as_record()
    assert decision.reason == dd.REASON_WORK_OUTRANKS_RENDER, decision.as_record()
    assert decision.body == WORK_REPORT_THEN_DECLINES, "main's report must ship"
    assert decision.diagnostics.get("work_override") is True


def test_judged_softened_without_write_evidence_still_ships_the_lane():
    """M53-32 HELD: no write behind the report -> the render still wins.

    This is the over-reach guard. A change that merely deleted the judged-class
    gate without requiring write evidence would ship main here, and would let a
    judged decline be overruled by an empty turn.
    """
    decision = dd.decide(_facts(route_class="softened", turn_write_evidence=False))

    assert decision.case_id == dd.D5, decision.as_record()
    assert decision.delivered_source == dd.SOURCE_LANE, decision.as_record()
    assert decision.body == LANE, "the render must ship when nothing was written"
    assert "work_override" not in decision.diagnostics


def test_write_evidence_without_a_render_keeps_d4_behaviour():
    """NO-RENDER CONTROL: nothing to substitute, so D4's own path is untouched."""
    decision = dd.decide(_facts(route_class="softened", lane_render=None))

    assert decision.case_id == dd.D4, decision.as_record()
    assert decision.delivered_source == dd.SOURCE_MAIN, decision.as_record()
    assert decision.body == WORK_REPORT_THEN_DECLINES
    assert decision.body.strip(), "a no-render D4 must never ship an empty body"
    assert "work_override" not in decision.diagnostics


def test_declared_decline_still_outranks_write_evidence():
    """THE TAG STILL WINS: `_att_refused` is a declaration, not a judged class.

    Written as `att_type="declined"` with NO write evidence, per spec. The same
    assertion with write evidence ON lives in
    test_m57_10_work_outranks_render.py::test_agent_attestation_outranks_write_evidence
    — it is why the conjunction keeps `not _att_refused` rather than dropping
    the whole gate.
    """
    decision = dd.decide(_facts(route_class="softened", att_type="declined",
                                turn_write_evidence=False))

    assert decision.case_id == dd.D5, decision.as_record()
    assert decision.delivered_source == dd.SOURCE_LANE, decision.as_record()
    assert decision.body == LANE
    assert "work_override" not in decision.diagnostics, (
        "a counter that fires on turns it did not change is worse than none")
