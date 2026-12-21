"""M114 — a turn with two decision verdicts renders BOTH blocks.

The defect: `_lane_display_pick` handed the JOINED material (`rec["text"]`) to
`_lane_section_text`, which composed it once; `compose` dedupes by label per
call, so the second block's DECISION.OPTIONS / WEIGHTS / CHOICE / CONFIDENCE
were silently dropped. The fix composes PER BLOCK and joins the composed
blocks with "\n\n".

Pins:
  P1  two decision blocks in one turn: the section carries BOTH option sets and
      BOTH confidences, in block order.
  P2  single-block turn: byte-identical to the pre-M114 call path.
  P3  no `blocks` kwarg (old callers): behaviour unchanged.
  P4  the joined composed block still passes validate("decision", ...) clean.
"""
from __future__ import annotations

import os
import sys

PLUGIN_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PARENT_DIR = os.path.dirname(PLUGIN_DIR)
for _p in (PLUGIN_DIR, PARENT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pytest  # noqa: E402

from hermes_router import pre_render  # noqa: E402
from hermes_router.features.banners import emit_fields as ef  # noqa: E402
from hermes_router.features.banners import frame  # noqa: E402
from hermes_router.gate import registration as reg  # noqa: E402

SID = "m114-lane-block-aggregation"

BLOCK_1 = "\n".join([
    "### HERMES-ROUTER DECISION/1 \u00b7 decision \u00b7 impulse \u00b7 midturn",
    ef.field_line("DECISION.OPTIONS",
                  "1) retry three times 2) skip the step 3) escalate"),
    ef.field_line("DECISION.WEIGHTS", "retry 0.50 | skip 0.30 | escalate 0.20"),
    ef.field_line("DECISION.CHOICE", "retry"),
    ef.field_line("DECISION.CONFIDENCE", "0.72"),
    ef.field_line("DECISION.FORK", "retry_seam"),
    ef.field_line("DECISION.FRAME", "execution"),
])

BLOCK_2 = "\n".join([
    "### HERMES-ROUTER DECISION/1 \u00b7 decision \u00b7 impulse \u00b7 midturn",
    ef.field_line("DECISION.OPTIONS",
                  "1) ship now 2) hold the commit 3) split the diff"),
    ef.field_line("DECISION.WEIGHTS", "ship 0.60 | hold 0.25 | split 0.15"),
    ef.field_line("DECISION.CHOICE", "hold the commit"),
    ef.field_line("DECISION.CONFIDENCE", "0.82"),
    ef.field_line("DECISION.FORK", "terminal_seam"),
    ef.field_line("DECISION.FRAME", "execution"),
])

SPEC = reg.LANE_DISPLAY_SPECS["decision"]


def _unframe(sec: str) -> str:
    """Strip the frame's per-line `> ` quote prefix so the inner bytes compare."""
    out = []
    for ln in str(sec).split("\n"):
        if ln.startswith("> "):
            ln = ln[2:]
        elif ln.startswith(">"):
            ln = ln[1:]
        out.append(ln)
    return "\n".join(out)


@pytest.fixture()
def _turn(monkeypatch):
    monkeypatch.setattr(pre_render, "_section", lambda: {
        "decision_advisory_display": "render",
    })
    monkeypatch.setattr(pre_render, "_turn_id", lambda _sid: 11)
    pre_render.clear_state()
    yield
    pre_render.clear_state()


# ---------------------------------------------------------------------------
# P1 — two blocks in one turn: BOTH rendered, in block order
# ---------------------------------------------------------------------------

def test_p1_two_decision_blocks_both_render_in_order(_turn):
    pre_render.note_lane_material(SID, "decision", BLOCK_1, trigger="midturn")
    pre_render.note_lane_material(SID, "decision", BLOCK_2, trigger="midturn")
    rec = pre_render.read_lane_material(SID, "decision")
    assert rec["blocks"] == [BLOCK_1, BLOCK_2]
    joined = BLOCK_1 + "\n\n" + BLOCK_2
    assert rec["text"] == joined

    picked = reg._lane_display_pick("MAIN BODY", {"decision": "pass"},
                                    SID, "decision")
    assert picked["reason"] == "appended"
    sec = str(picked["section"])

    # BOTH option sets present, in block order
    assert "retry three times" in sec
    assert "ship now" in sec
    assert sec.count("**DECISION.OPTIONS**") == 2
    assert sec.index("retry three times") < sec.index("ship now")
    # BOTH confidence values, in block order
    assert sec.count("**DECISION.CONFIDENCE**") == 2
    assert "0.72" in sec and "0.82" in sec
    assert sec.index("0.72") < sec.index("0.82")
    # material record still describes the JOINED raw injected text
    assert picked["material_chars"] == len(joined)


def test_p1_section_text_direct_two_blocks():
    sec = reg._lane_section_text("decision", BLOCK_1 + "\n\n" + BLOCK_2,
                                 SPEC, SID, blocks=[BLOCK_1, BLOCK_2])
    assert sec.count("**DECISION.OPTIONS**") == 2
    assert sec.count("**DECISION.CONFIDENCE**") == 2
    assert sec.index("retry three times") < sec.index("ship now")


# ---------------------------------------------------------------------------
# P2 / P3 — single-block and old-caller paths are byte-identical
# ---------------------------------------------------------------------------

def test_p2_single_block_is_byte_identical_to_old_path(_turn):
    old = reg._lane_section_text("decision", BLOCK_1, SPEC, SID)
    new = reg._lane_section_text("decision", BLOCK_1, SPEC, SID,
                                 blocks=[BLOCK_1])
    assert new == old
    # and the inner material is exactly compose(lane, block) (frame drops the
    # field glyph, so check the composed fields are all there)
    bare = _unframe(new)
    for val in ("retry three times", "0.72", "retry_seam"):
        assert val in bare
    assert bare.count("**DECISION.OPTIONS**") == 1

    # same through the picker: one stored block -> same section bytes
    pre_render.clear_state()
    pre_render.note_lane_material(SID + "-p2", "decision", BLOCK_1,
                                  trigger="midturn")
    picked = reg._lane_display_pick("MAIN BODY", {"decision": "pass"},
                                    SID + "-p2", "decision")
    assert picked["reason"] == "appended"
    assert picked["section"] == reg._lane_section_text(
        "decision", BLOCK_1, SPEC, SID + "-p2")


# ---------------------------------------------------------------------------
# P3 — no `blocks` kwarg (old callers): behaviour unchanged
# ---------------------------------------------------------------------------

def test_p3_no_blocks_kwarg_keeps_old_single_compose_path():
    joined = BLOCK_1 + "\n\n" + BLOCK_2
    no_kw = reg._lane_section_text("decision", joined, SPEC, SID)
    none_kw = reg._lane_section_text("decision", joined, SPEC, SID,
                                     blocks=None)
    single = reg._lane_section_text("decision", joined, SPEC, SID,
                                    blocks=[joined])
    assert no_kw == none_kw == single
    # the old call path composes the joined text once (compose's per-call
    # label dedupe applies) — unchanged behaviour: only block 1's fields show
    bare = _unframe(no_kw)
    assert "retry three times" in bare
    assert "ship now" not in bare
    assert bare.count("**DECISION.OPTIONS**") == 1


# ---------------------------------------------------------------------------
# P4 — the joined composed blocks still pass validate("decision", ...) clean
# ---------------------------------------------------------------------------

def test_p4_joined_composed_blocks_validate_clean():
    composed = "\n\n".join([
        ef.compose("decision", BLOCK_1),
        ef.compose("decision", BLOCK_2),
    ])
    assert ef.validate("decision", composed) == []
    sec = reg._lane_section_text("decision", BLOCK_1 + "\n\n" + BLOCK_2,
                                 SPEC, SID, blocks=[BLOCK_1, BLOCK_2])
    assert ef.validate("decision", composed) == []
    bare = _unframe(sec)
    assert bare.count("**DECISION.OPTIONS**") == 2
    assert bare.count("**DECISION.CONFIDENCE**") == 2
    for val in ("retry three times", "ship now", "0.72", "0.82"):
        assert val in bare, val
    assert frame.header_line(
        "decision", "impulse", "\u2014", "advisory") in bare