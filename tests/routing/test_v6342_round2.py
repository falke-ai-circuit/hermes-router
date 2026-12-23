"""v6.34.2 — round-2 pins: seam-2 per-block dedupe (§A) + shown == injected (§B).

§A  the seam-2 merge is keyed on the blocks the carrier BEING REPLACED holds
    (its `◇lane:` markers) plus the newly collected ones — never on the
    turn-wide delivered map. Pins:
      P1  seam1+seam2 of a REBUILT list where an earlier block was already
          delivered: the earlier block is ABSENT from the seam-2 carrier.
      P2  the live sequence (session api_1798046184_4cdd625d, turn 1) replayed
          as a unit: ordinal 3 delivers A, ordinal 4 rebuilds with B only and
          its seam 2 does NOT bring A back.
§B  shown == injected: the carrier renders in the DECLARED lane order with the
    blocks in store order, and the display edge renders the delivered (post-cap)
    bytes. Pins:
      P3  merged two-block carrier == display section bytes, same order.
      P4  a cap-trimmed block is shown trimmed (parity equal=1).
§D3 `emit_inject_block_dropped` has a pin: nothing leaves a carrier silently.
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

from hermes_router import frames  # noqa: E402
from hermes_router import pre_render as pr  # noqa: E402
from hermes_router.gate import registration as reg  # noqa: E402

try:  # 1de48ea (pre-6.34.0) has no unified injector: the pins below then FAIL
    from hermes_router.features.banners import unified_inject as ui  # noqa: E402
except Exception:  # noqa: BLE001 — parent-bite: fail by assertion, not ImportError
    ui = None  # type: ignore[assignment]

CARRIER_RULE = getattr(frames, "EMIT_ENVELOPE_RULE_ID",
                       "unified_emit_envelope")


def _ui():
    assert ui is not None, (
        "unified emit injector absent (pre-6.34.0 tree): no ONE carrier exists")
    return ui


SID = "v6342"
B1 = "\u258c**DECISION.CHOICE** alpha"
B2 = "\u258c**DECISION.CONFIDENCE** 0.9"


def _req(text="fix the renderer"):
    return {"messages": [{"role": "user", "content": text}]}


def _carriers(req):
    marker = frames.platform_rule_marker(CARRIER_RULE)
    return [m for m in req["messages"]
            if isinstance(m, dict) and marker in str(m.get("content") or "")]


def _markers(req):
    u = _ui()
    c = _carriers(req)
    return u._carrier_markers(str(c[0].get("content") or "")) if c else []


def _sub_block(carrier, lane):
    """The bytes one `◇lane:` sub-block occupies inside the carrier."""
    lines = carrier.splitlines()
    out, on = [], False
    for ln in lines:
        if ln.startswith("\u25c7lane:"):
            on = ln.split(":")[1] == lane
            continue
        if ln.startswith("----- END ROUTER READING"):
            break
        if on:
            out.append(ln)
    return "\n".join(out).strip()


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    if ui is None:  # 1de48ea: no injector to reset — the test body asserts
        yield
        return
    u = ui
    u.reset_state()
    pr.clear_state()
    monkeypatch.setattr(
        u, "_section",
        lambda: {"emit_inject_enabled": True, "emit_inject_max_chars": 8000})
    monkeypatch.setattr(pr, "_turn_id", lambda sid: 7)
    yield
    u.reset_state()


# ---------------------------------------------------------------------------
# §A P1 — seam1 + seam2 of a REBUILT list never re-deliver an earlier block
# ---------------------------------------------------------------------------

def test_a_p1_rebuilt_list_seam2_does_not_redeliver_an_earlier_block():
    u = _ui()
    pr.note_lane_material(SID, "decision", B1, trigger="midturn")
    req1 = _req()
    assert u.inject_turn_emit(req1, SID, turn_id=7, seam="llm_request") == 1
    assert "alpha" in str(_carriers(req1)[0]["content"]), "b1 delivered first"

    # the next call re-collects the store into a REBUILT message list with
    # b2 noted as the new block; the list carries no carrier yet
    pr.note_lane_material(SID, "decision", B2, trigger="midturn")
    req2 = _req()
    assert u.inject_turn_emit(req2, SID, turn_id=7, seam="llm_request") == 1
    first = str(_carriers(req2)[0]["content"])
    assert "0.9" in first and "alpha" not in first, (
        "seam 1 of a rebuilt list carries only the undelivered block")
    # seam 2 on the SAME list: the carrier being replaced holds only b2, so the
    # merge is b2 + (nothing new) — b1 is NOT brought back from the turn map
    n2 = u.inject_turn_emit(req2, SID, turn_id=7, seam="llm_execution")
    body = str(_carriers(req2)[0]["content"])
    assert "alpha" not in body, (
        "§A: a block delivered earlier in the turn must not be re-delivered "
        "into a rebuilt list's seam-2 carrier")
    assert "0.9" in body
    assert len(_carriers(req2)) == 1
    assert n2 == 0, "the seam-2 replay changes no byte (latch), so no delivery"


# ---------------------------------------------------------------------------
# §A P2 — the live sequence replayed as a unit pin
# ---------------------------------------------------------------------------

def test_a_p2_live_sequence_ordinal3_then_ordinal4_rebuilt_list(monkeypatch):
    """session api_1798046184_4cdd625d turn 1:

      17:16:45 call_ordinal=3 assembled ['34bed559'] msg_index=7
      17:16:49 call_ordinal=4 assembled ['5a22e9d3'] replaced=0 msg_index=8
      17:16:49 call_ordinal=4 assembled ['5a22e9d3','34bed559'] replaced=1 msg 8

    The third row was the defect: 34bed559 delivered a SECOND time. Replayed
    here: the ordinals are minted by the seams, so the sequence is two calls
    (llm_request then llm_execution = ordinal 1), then two calls with a
    rebuilt list between (ordinal 2's seam 1 replaced=0, its seam 2 must not
    re-add the first block).
    """
    u = _ui()
    rows = []
    monkeypatch.setattr(u, "_emit", lambda log, event, **kw: rows.append(
        dict(kw, event_detail=event)))
    pr.note_lane_material(SID, "decision", B1, trigger="decision")

    # call 3: A delivered on the live list
    live = _req()
    assert u.inject_turn_emit(live, SID, turn_id=7, seam="llm_request") == 1
    # seam 2 of the same call changes nothing (no new block) -> the latch
    # suppresses it, so one delivery row per call
    assert u.inject_turn_emit(live, SID, turn_id=7, seam="llm_execution") == 0
    a_marker = _markers(live)[0]
    assert len(_markers(live)) == 1
    assert [r["event_detail"] for r in rows].count(
        "unified_inject_delivered") == 1, "one delivery row for call 3"
    asm3 = [r for r in rows if r["event_detail"] == "unified_inject_assembled"]
    assert asm3[-1]["call_ordinal"] == 1 and asm3[-1]["replaced"] == 0

    # call 4: the host rebuilt the list (no carrier in it) and B was noted
    pr.note_lane_material(SID, "decision", B2, trigger="decision")
    rebuilt = _req()
    n1 = u.inject_turn_emit(rebuilt, SID, turn_id=7, seam="llm_request")
    body1 = str(_carriers(rebuilt)[0]["content"])
    assert n1 == 1 and "0.9" in body1 and "alpha" not in body1
    assert a_marker not in body1
    asm4 = [r for r in rows if r["event_detail"] == "unified_inject_assembled"]
    assert asm4[-1]["call_ordinal"] == 2 and asm4[-1]["replaced"] == 0
    assert body1.count("\u25c7lane:") == 1, "one block: the NEW one only"

    # call 4 seam 2 on the same rebuilt list: the defect's seam
    n2 = u.inject_turn_emit(rebuilt, SID, turn_id=7, seam="llm_execution")
    body2 = str(_carriers(rebuilt)[0]["content"])
    assert len(_carriers(rebuilt)) == 1
    assert a_marker not in body2, (
        "the earlier block must be ABSENT from the seam-2 carrier (live: it "
        "came back as block_shas ['5a22e9d3','34bed559'])")
    assert body2.count("\u25c7lane:") == 1
    assert n2 == 0
    assert len([r for r in rows if r["event_detail"] == "unified_inject_delivered"
                and r.get("call_ordinal") == 2]) == 1, (
        "one delivery row per call, never a second delivery at seam 2")


# ---------------------------------------------------------------------------
# §B P3 — merged two-block carrier == display section bytes, in store order
# ---------------------------------------------------------------------------

def test_b_p3_merged_two_block_carrier_matches_the_display_section():
    u = _ui()
    pr.note_lane_material(SID, "decision", B1, trigger="midturn")
    req = _req()
    assert u.inject_turn_emit(req, SID, turn_id=7, seam="llm_request") == 1
    pr.note_lane_material(SID, "decision", B2, trigger="midturn")
    assert u.inject_turn_emit(req, SID, turn_id=7, seam="llm_execution") == 1
    carrier = str(_carriers(req)[0]["content"])
    marks = u._carrier_markers(carrier)
    assert len(marks) == 2
    # store order [b1, b2] — the display edge reads the same order
    assert marks[0].split(":")[1] == "midturn"
    assert carrier.index("alpha") < carrier.index("0.9"), (
        "the carrier must render blocks in STORE order, not [new, old]")

    rec = pr.read_lane_material(SID, "decision")
    blocks = [str(b) for b in (rec.get("blocks") or [])]
    assert len(blocks) == 2
    spec = reg.LANE_DISPLAY_SPECS.get("decision", {})
    section = reg._lane_section_text("decision", rec.get("text") or "",
                                     spec, SID, blocks=blocks)
    # every carrier sub-block line is in the shown section, and in the same
    # order (the display rewrites only the field glyph + adds its header)
    injected = _sub_block(carrier, "midturn")
    assert injected
    last_at = -1
    for ln in injected.splitlines():
        if not ln.strip():
            continue
        want = "> " + ln.replace("\u258c", "").strip()
        at = section.find(want)
        assert at > last_at, (want, section)
        last_at = at
    assert section.index("alpha") < section.index("0.9")


# ---------------------------------------------------------------------------
# §B P4 — a cap-trimmed block is shown trimmed (parity equal=1)
# ---------------------------------------------------------------------------

def test_b_p4_capped_block_parity_is_equal_and_shown_trimmed(monkeypatch):
    u = _ui()
    monkeypatch.setattr(
        u, "_section",
        lambda: {"emit_inject_enabled": True, "emit_inject_max_chars": 200})
    block = ("\u258c**TAKE** ship it\n\u258c**LIMITS** none\n"
             "\u258c**BODY**\n" + "\n".join(
                 "body line %02d %s" % (i, "x" * 40) for i in range(8)))
    pr.note_lane_material(SID, "frontier", block, trigger="risk")
    rows = []
    req = _req()
    u.inject_turn_emit(req, SID, turn_id=7, seam="llm_request",
                       log=lambda *a, **kw: rows.append(kw))
    carrier = str(_carriers(req)[0]["content"])
    assert "[emit trimmed at cap]" in carrier, "the carrier's block is trimmed"
    par = [r for r in rows if r.get("event_detail") == "emit_parity"]
    assert par and par[-1]["equal"] == 1, par
    assert par[-1]["inject_sha"] == par[-1]["shown_sha"]

    # the display edge renders the DELIVERED bytes: trimmed, not the store's
    monkeypatch.setattr(pr, "frontier_consult_display", lambda: "render")
    picked = reg._lane_display_pick("a body with no material", object(),
                                    SID, "frontier")
    section = str(picked.get("section") or "")
    assert picked.get("reason") == "appended", picked
    assert "[emit trimmed at cap]" in section, (
        "a cap-trimmed block must be shown trimmed, never untrimmed")
    assert "body line 07" not in section, "the dropped tail cannot be shown"


# ---------------------------------------------------------------------------
# §D3 — emit_inject_block_dropped: nothing leaves a carrier silently
# ---------------------------------------------------------------------------

def test_d3_a_block_that_leaves_a_carrier_writes_a_row(monkeypatch):
    u = _ui()
    rows = []
    big1 = "\u258c**DECISION.CHOICE** " + ("alpha " * 14)
    big2 = "\u258c**DECISION.CONFIDENCE** " + ("0.9 " * 20)
    pr.note_lane_material(SID, "decision", big1, trigger="midturn")
    req = _req()
    assert u.inject_turn_emit(req, SID, turn_id=7, seam="llm_request") == 1
    first = _markers(req)[0]
    # the cap shrinks and a second field-only block joins: both are untrimmable
    # (no BODY), the total is over cap, so the OLDEST drops WHOLE -> the block
    # leaves the carrier and a row must say so (B1: nothing leaves silently)
    monkeypatch.setattr(
        u, "_section",
        lambda: {"emit_inject_enabled": True, "emit_inject_max_chars": 120})
    pr.note_lane_material(SID, "decision", big2, trigger="midturn")
    u.inject_turn_emit(req, SID, turn_id=7, seam="llm_execution",
                       log=lambda *a, **kw: rows.append(kw))
    body = str(_carriers(req)[0]["content"])
    assert first not in u._carrier_markers(body), "the oldest block left whole"
    drop = [r for r in rows
            if r.get("event_detail") == "emit_inject_block_dropped"]
    assert drop, [r.get("event_detail") for r in rows]
    assert drop[0].get("marker") == first
