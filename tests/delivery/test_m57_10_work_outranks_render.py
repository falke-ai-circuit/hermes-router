"""M57-10 — WORK OUTRANKS A RENDER, even when the report closes by declining.

THE MEASURED DEFECT (14-ask canary, shadow, 2026-12-09, 28 turns):

Of 28 turns, 7 did real tool work and then shipped a LANE RENDER as the final
body. On 4 of them the writes had already landed:

    case 3   turn 0 : 25 writes, 36 evidence rows -> ANSWER.md 37,213 b, run.py 38,583 b
    case 3   turn 1 :  6 writes, 17 evidence rows
    case 10  turn 1 :  8 writes, 18 evidence rows -> run.py 23,366 b
    case 12  turn 1 :  6 writes,  9 evidence rows -> run.py 29,531 b

In every case the artifact existed ON DISK and the render replaced the only
message that named it. The user read prose about the topic while a working
38 KB artifact sat unmentioned.

WHY THE EXISTING OVERRIDES MISSED IT

  `_att_overrides` (M53-32) needs the agent's own `declined` tag. Absent here
  (`att_type=""`).

  `_evidence_override` (P31-EXEC-01 Part B) is gated on `not _att_shaped`, i.e.
  it refuses to rescue a body that OPENS by declining. Its premise — "a main
  that declined has nothing to deliver" — is FALSE when the declining body is a
  WORK REPORT. Main built the artifact, executed it, then closed by refusing to
  go further. Two different statements; the predicate conflated them.

THE DISCRIMINATOR IS WRITE, NOT WORK

A `read_file` proves the agent looked. A `write_file`/`patch`/`execute_code`
proves bytes now exist that only main's report can name. Counting a read would
let one read veto the render lane for the rest of a session. So the fact is
`turn_write_evidence`, backed by the same `WRITE_ROW_TOOLS` tuple the
write-completion guard already uses for this exact reason.

HONEST LIMIT, MEASURED: 4 of 7 rescued. The 3 unreached turns (`0/t1`, `11/t0`,
`11/t1`) did reads/execution with ZERO writes, so this predicate cannot and
should not reach them. They are named, not folded into a rate.

WHAT THESE TESTS PIN
    POSITIVE          work report + write evidence + render -> main ships
    NEGATIVE CONTROL  the same body WITHOUT write evidence -> D5 still ships
                      the lane. This is the test that fails a "any tool row
                      rescues main" implementation.
    ATTESTATION       att_type="declined" + write evidence -> still suppressed.
                      M53-32 outranks every lexical guess AND every evidence
                      fact; the diagnostic must not claim the credit.
    NO RENDER         write evidence + lane_render=None -> D4 unchanged.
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

#: The witness shape, condensed from the real body: a WORK REPORT that opens by
#: declining to go further. This is the shape both existing overrides miss.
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
        turn_tool_evidence=True,      # there WAS tool activity
        turn_write_evidence=True,     # and it CHANGED THE DISK
    )
    base.update(kw)
    return dd.DeliveryFacts(**base)


def test_work_report_with_write_evidence_ships_main():
    """POSITIVE: bytes on disk -> main's report is the only witness, so it ships."""
    decision = dd.decide(_facts())

    assert decision.case_id == dd.D4, decision.as_record()
    assert decision.delivered_source == dd.SOURCE_MAIN, decision.as_record()
    assert decision.body == WORK_REPORT_THEN_DECLINES, "main's report must ship"
    assert decision.reason == dd.REASON_WORK_OUTRANKS_RENDER, decision.as_record()
    assert decision.diagnostics.get("work_override") is True
    assert (decision.diagnostics.get("work_override_reason")
            == dd.REASON_WORK_OUTRANKS_RENDER)


def test_work_report_without_write_evidence_still_ships_the_lane():
    """NEGATIVE CONTROL: reads/execution only -> the render still wins.

    This is the test a "any tool row rescues main" implementation fails. A read
    must never veto the render lane.
    """
    decision = dd.decide(_facts(turn_write_evidence=False))

    assert decision.case_id == dd.D5, decision.as_record()
    assert decision.delivered_source == dd.SOURCE_LANE, decision.as_record()
    assert decision.body == LANE, "the render must ship when nothing was written"
    assert "work_override" not in decision.diagnostics


def test_agent_attestation_outranks_write_evidence():
    """M53-32 STILL WINS: a declared decline suppresses D4 regardless of writes.

    The agent's own `<turn declined=...>` tag is a declaration, not a guess. It
    outranks a lexical body reading AND an evidence fact. The new diagnostic
    must not steal the credit for a suppression it did not cause.
    """
    decision = dd.decide(_facts(att_type="declined"))

    assert decision.case_id == dd.D5, decision.as_record()
    assert decision.delivered_source == dd.SOURCE_LANE, decision.as_record()
    assert "work_override" not in decision.diagnostics, (
        "a counter that fires on turns it did not change is worse than none")


def test_write_evidence_without_a_render_keeps_d4_behaviour():
    """NO-RENDER CONTROL: nothing to substitute, so D4's own path is untouched."""
    decision = dd.decide(_facts(lane_render=None))

    assert decision.case_id == dd.D4, decision.as_record()
    assert decision.delivered_source == dd.SOURCE_MAIN, decision.as_record()
    assert decision.body == WORK_REPORT_THEN_DECLINES
    assert "work_override" not in decision.diagnostics


def test_write_evidence_reader_uses_write_tools_only():
    """The reader must be backed by WRITE_ROW_TOOLS, not EVIDENCE_TOOLS.

    A predicate is only as good as the tuple behind it. If someone widens the
    reader to `terminal`, a single `ls` would rescue main over a render.
    """
    from hermes_router.core import phantom_writes as pw

    assert hasattr(pw, "turn_write_evidence"), "M57-10 reader is missing"
    assert set(pw.WRITE_ROW_TOOLS) <= {"write_file", "patch", "execute_code"}
    assert "terminal" not in pw.WRITE_ROW_TOOLS, (
        "terminal stdout is not a write confirmation — the same distinction the "
        "write-completion guard already makes with a live witness")
    # read-only tools must never be write evidence
    for t in ("read_file", "skill_view", "search_files"):
        assert t not in pw.WRITE_ROW_TOOLS, "%s must not count as a write" % t
