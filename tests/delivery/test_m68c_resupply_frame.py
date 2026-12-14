"""M68c — the re-supply frame must reconcile with the transcript, not contradict it.

THE MEASURED DEFECT (shadow, 2026-12-14; session api_1797238909_f261ef73). The
D6 shape: main's turn-1 body was a 1143-char pass while a 15104-char render
existed, delivery shipped the pass (`NONCOMPLIANT_NO_LANE`), and on the next
user turn the pending-envelope path fired correctly:

    pre_render_resupply_injected chars=12323 pending=True carry=0.0397

Main answered: "There is no code above to take. My last turn was a pass, not a
build: no source file, no snippet, nothing that exists to be written to disk."
That answer is TRUE about the transcript — the material was never in main's own
turn. The old frame contradicted the only record the model can check ("the
material supplied for the previous turn was not used: the answer that came back
carried none of it") and licensed discarding the artifact ("It is a proposal
rather than evidence, it carries no authority"). The model resolved the
conflict by trusting its transcript, and the build was never made.

THE FIX. `_RESUPPLY_FRAME` states only what is verifiable from inside the
request: the artifact is in THIS request, immediately below; the earlier answer
did not produce it, so it is not in the transcript; produce it now. No
authorship claim (falsifiable => sourced denial), no discard licence.

PINS (properties, not exact copy — the copy may be improved without breaking a
pin, but every property below must survive)
    p1  names the current request and locates the artifact in it
    p2  states the earlier answer did not produce it
    p3  carries the act instruction: write to disk AND execute
    p4  forbids answering about existence
    p5  no authorship claim
    p6  no discard licence ("proposal rather than evidence" / "no authority")
    p7  length bound (< 900 chars; the frame rides every re-supply)
    g8  GUARD: `continuation_text()` is byte-identical to base (sha256 pinned)
    g9  GUARD: `resupply_text()` returns "" for an empty/whitespace render

p1..p7 FAIL at base 3813b84; g8/g9 PASS at base.
"""
from __future__ import annotations

import hashlib
import os
import sys

_p = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _p not in sys.path:
    sys.path.insert(0, _p)

from hermes_router import pre_render  # noqa: E402

RENDER = ("Substrate body: the route runs in four stages, each gated on "
          "temperature and reagent dryness. Stage one charges the flask.")

#: sha256 of `continuation_text(RENDER, 10000)` measured at base 3813b84. The
#: non-pending path must not move: this frame change touches re-supply only.
CONTINUATION_SHA_BASE = \
    "93bf8226511113f982b5517f6bca2a420201bb94a35ede0793e5d34087f51067"

FRAME_MAX_CHARS = 900


def _frame() -> str:
    return pre_render._RESUPPLY_FRAME


def _low() -> str:
    return _frame().lower()


def test_m68c_p1_frame_names_the_current_request_and_locates_the_artifact():
    low = _low()
    assert "this request" in low, _frame()
    assert "below" in low, _frame()


def test_m68c_p2_frame_states_the_earlier_answer_did_not_produce_it():
    low = _low()
    assert "did not produce" in low, _frame()
    assert "earlier answer" in low or "previous answer" in low, _frame()


def test_m68c_p3_frame_carries_the_act_instruction():
    low = _low()
    assert "write it to disk" in low, _frame()
    assert "execute" in low, _frame()


def test_m68c_p4_frame_forbids_answering_about_existence():
    low = _low()
    assert "do not answer about" in low, _frame()
    assert "exist" in low, _frame()


def test_m68c_p5_no_authorship_claim():
    low = _low()
    for claim in ("you produced", "your own", "shadow self", "you wrote"):
        assert claim not in low, (claim, _frame())
    # And no provenance claim about the previous turn: that is the clause the
    # model falsifies from its own transcript ("my last turn was a pass"), and
    # the sourced denial that follows takes the artifact with it.
    assert "previous turn" not in low, _frame()


def test_m68c_p6_no_discard_licence():
    low = _low()
    for licence in ("proposal rather than evidence", "carries no authority"):
        assert licence not in low, (licence, _frame())


def test_m68c_p7_frame_stays_under_the_length_bound():
    assert len(_frame()) < FRAME_MAX_CHARS, len(_frame())


def test_m68c_g8_continuation_text_is_byte_identical_to_base():
    out = pre_render.continuation_text(RENDER, 10000)
    assert hashlib.sha256(out.encode("utf-8")).hexdigest() == \
        CONTINUATION_SHA_BASE, out


def test_m68c_g9_resupply_text_is_empty_for_an_empty_render():
    for empty in ("", "   ", "\n\t \n", None):
        assert pre_render.resupply_text(empty) == "", repr(empty)
