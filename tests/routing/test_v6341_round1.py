"""v6.34.1 round-1 fixes — behavioural pins for B1/B3/C1/C2/C3/C5/C6.

B1  two seams on the SAME request dict: seam 1 (llm_request) lands ONE carrier
    with the audit anticipate block; seam 2 (llm_execution) MERGES (audit kept,
    new lane block joins), never rebuilds from a fresh collect.
B3  a lane registered with register_lane_adapter + note_lane_material is
    collected with NO edit to unified_inject.py.
C1  emit_parity derives shown_sha from the display edge and the negative
    control (one byte flipped on the display side) makes equal=0.
C2  trim is whole-BODY-line only, <= target, never above **BODY**, and an
    over-cap field-only block is NOT mangled (kept/dropped whole).
C3  per-block dedupe: b1 delivered then b2 noted -> rebuilt list carries ONLY
    b2 (b1 never re-injected); no new block -> rebuilt list suppressed + row.
C5  frontier_advisory_injected is an ACTUAL-DELIVERY row (no row on a 0 inject).
C6  one carrier_sha convention (16 hex) on assembled+delivered; lane_block_count
    counts blocks per lane; disabled injector writes a row.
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

import hermes_router as plugin  # noqa: E402
from hermes_router import completion_audit as ca  # noqa: E402
from hermes_router import frames  # noqa: E402
from hermes_router import pre_render as pr  # noqa: E402
from hermes_router import router_core  # noqa: E402
from hermes_router import debug_banner as DB  # noqa: E402
from hermes_router import route_gate  # noqa: E402
from hermes_router.features.banners import emit_envelope as ee  # noqa: E402
from hermes_router.features.banners import turn_record as TR  # noqa: E402
from hermes_router.features.banners import unified_inject as ui  # noqa: E402
from hermes_router.gate import registration as reg  # noqa: E402

SID = "v6341-r1"


def _req(text="fix the renderer"):
    return {"messages": [{"role": "user", "content": text}],
            "model": "z-ai/glm-5.3-flash"}


def _carriers(req):
    marker = frames.platform_rule_marker(frames.EMIT_ENVELOPE_RULE_ID)
    return [m for m in req["messages"]
            if isinstance(m, dict) and marker in str(m.get("content") or "")]


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    ui.reset_state()
    pr.clear_state()
    router_core._test_reset()
    plugin.state.clear()
    for fn in (lambda: None,):
        pass
    DB._ANCHOR_BANNERS.clear()
    DB._ANCHOR_TASKS.clear()
    DB._ANCHOR_SEGS.clear()
    TR.reset()
    route_gate.clear_turn_claims()
    monkeypatch.setattr(
        ui, "_section",
        lambda: {"emit_inject_enabled": True, "emit_inject_max_chars": 8000})
    monkeypatch.setattr(pr, "_turn_id", lambda sid: 7)
    yield
    ui.reset_state()


# ---------------------------------------------------------------------------
# B1 / D1 — real seams, SAME request dict, audit must survive seam 2
# ---------------------------------------------------------------------------

def test_b1_audit_survives_second_seam_on_the_real_seams(monkeypatch):
    rows = []
    monkeypatch.setattr(plugin, "_log_route",
                        lambda event, event_detail="", **kw:
                        rows.append((event, event_detail, kw)))
    sid = "v6341-b1-seams"
    ca.stash_verdict(sid, "prior-turn verdict: half the ask was skipped")
    req = _req()
    ctx = {"session_id": sid}
    monkeypatch.setattr(pr, "_turn_id", lambda s: 1)
    plugin.on_llm_request(request=req, original_request=req, **ctx)
    c1 = _carriers(req)
    assert len(c1) == 1, "seam 1: exactly ONE carrier"
    assert c1[0].get("role") == "system"
    body1 = str(c1[0].get("content") or "")
    assert "unified_emit_envelope" in body1
    assert "\u25c7lane:audit:" in body1 and "half the ask was skipped" in body1
    # a lane block noted mid-turn, then the execution seam on the SAME dict
    pr.note_lane_material(sid, "frontier",
                          "\u258c**TAKE** frontier consult\n\u258c**LIMITS** none",
                          trigger="risk")
    seen = {}

    def _next(r):
        seen["msgs"] = r.get("messages")
        return "EXEC"

    out = plugin.on_llm_execution(request=req, next_call=_next, **ctx)
    assert out == "EXEC"
    msgs2 = seen.get("msgs") or []
    c2 = [m for m in msgs2 if isinstance(m, dict)
          and frames.platform_rule_marker(frames.EMIT_ENVELOPE_RULE_ID)
          in str(m.get("content") or "")]
    assert len(c2) == 1, "seam 2: still exactly ONE carrier (merged, not rebuilt)"
    assert c2[0].get("role") == "system"
    body2 = str(c2[0].get("content") or "")
    assert "half the ask was skipped" in body2, "B1: audit block erased at seam 2"
    assert "\u25c7lane:audit:" in body2
    assert "\u25c7lane:frontier:" in body2
    assert len(body2) > len(body1) - 50
    delivered = [kw for _, d, kw in rows if d == "unified_inject_delivered"]
    assert delivered, "delivery rows must exist"
    assert all(len(str(kw.get("carrier_sha") or "")) == 16
               for kw in delivered)


# ---------------------------------------------------------------------------
# B3 / D3 — a new lane is adapter-only
# ---------------------------------------------------------------------------

def test_b3_new_lane_needs_only_its_adapter(monkeypatch):
    monkeypatch.setattr(ee, "_ADAPTERS", dict(ee._ADAPTERS))
    monkeypatch.setattr(ee, "_LANE_COMPOSE", dict(ee._LANE_COMPOSE))
    monkeypatch.setattr(ee, "_EXTRA_ORDER", list(ee._EXTRA_ORDER))

    def _adapter(material, ctx):
        return ee.build_envelope("newlane", material, ctx, kind="advisory")

    ee.register_lane_adapter("newlane", _adapter, compose_lane="frontier")
    block = "\u258c**TAKE** a new lane block\n\u258c**LIMITS** none"
    pr.note_lane_material(SID, "newlane", block, trigger="risk",
                          kind="advisory")
    req = _req()
    n = ui.inject_turn_emit(req, SID, turn_id=7, seam="llm_request")
    assert n == 1
    body = _carriers(req)[0]["content"]
    assert ("\u25c7lane:newlane:%s" % ee.sha8(ee.compose_blocks("newlane", [block]))
            ) in body


# ---------------------------------------------------------------------------
# C1 — emit_parity measured against the display edge + negative control
# ---------------------------------------------------------------------------

def test_c1_emit_parity_negative_control(monkeypatch):
    sid_a = "v6341-c1-a"
    block = "\u258c**TAKE** frontier consult\n\u258c**LIMITS** none"
    pr.note_lane_material(sid_a, "frontier", block, trigger="risk")
    rows = []
    ui.inject_turn_emit(_req(), sid_a, turn_id=7, seam="llm_request",
                         log=lambda *a, **kw: rows.append(kw))
    par = [r for r in rows if r.get("event_detail") == "emit_parity"
           and r.get("lane") == "frontier"]
    assert par and par[-1]["equal"] == 1, par
    assert par[-1]["shown_sha"] == par[-1]["inject_sha"]

    # negative control: flip ONE byte on the display side -> equal must go 0
    real = reg._lane_display_material
    monkeypatch.setattr(
        reg, "_lane_display_material",
        lambda lane, material, session_id="", blocks=None:
        real(lane, material, session_id, blocks=blocks) + "X")
    sid_b = "v6341-c1-b"
    pr.note_lane_material(sid_b, "frontier", block, trigger="risk")
    rows2 = []
    ui.inject_turn_emit(_req(), sid_b, turn_id=7, seam="llm_request",
                        log=lambda *a, **kw: rows2.append(kw))
    par2 = [r for r in rows2 if r.get("event_detail") == "emit_parity"
            and r.get("lane") == "frontier"]
    assert par2 and par2[-1]["equal"] == 0, par2
    assert par2[-1]["shown_sha"] != par2[-1]["inject_sha"]


# ---------------------------------------------------------------------------
# C2 — trim: whole BODY lines only, <= target, field-only dropped/kept whole
# ---------------------------------------------------------------------------

def test_c2_trim_never_mangles_fields_and_is_within_target():
    field_only = "\u258c**TAKE** ship it\n\u258c**LIMITS** none"
    assert ui._trim_block(field_only, 25) == "", (
        "a field-only block over share must not be trimmed mid-field")

    block = ("\u258c**TAKE** ship it\n\u258c**LIMITS** none\n"
             "\u258c**BODY**\n" + "\n".join("body line %02d %s" % (i, "x" * 20)
                                           for i in range(10)))
    for target in (90, 140, 250):
        out = ui._trim_block(block, target)
        assert out, target
        assert len(out) <= target, (target, len(out))
        assert out.endswith("[emit trimmed at cap]")
        assert "\u258c**TAKE** ship it" in out
        assert "\u258c**LIMITS** none" in out
        assert "\u258c**BODY**" in out
        # every kept BODY line is a WHOLE original line
        body = out.split("\u258c**BODY**\n", 1)[1]
        kept = [ln for ln in body.split("\n") if ln.startswith("body line")]
        for ln in kept:
            assert ("\n" + ln + "\n") in (block + "\n"), ln


def test_c2_carrier_keeps_field_only_block_whole_over_cap(monkeypatch):
    monkeypatch.setattr(ui, "_section",
                        lambda: {"emit_inject_enabled": True,
                                 "emit_inject_max_chars": 25})
    block = "\u258c**TAKE** ship it\n\u258c**LIMITS** none"
    pr.note_lane_material(SID, "frontier", block, trigger="risk")
    row = []
    req = _req()
    ui.inject_turn_emit(req, SID, turn_id=7, seam="llm_request",
                        log=lambda *a, **kw: row.append(kw))
    body = _carriers(req)[0]["content"]
    assert "\u258c**TAKE** ship it" in body
    assert "\u258c**LIMITS** none" in body
    assert "[emit trimmed at cap]" not in body


# ---------------------------------------------------------------------------
# C3 — per-block dedupe key, rebuilt list, decision row
# ---------------------------------------------------------------------------

def test_c3_per_block_dedupe_rebuilt_list_never_reinjects_b1():
    b1 = "\u258c**DECISION.CHOICE** alpha"
    b2 = "\u258c**DECISION.CONFIDENCE** 0.9"
    pr.note_lane_material(SID, "decision", b1, trigger="midturn")
    req = _req()
    assert ui.inject_turn_emit(req, SID, turn_id=7, seam="llm_request") == 1
    body1 = _carriers(req)[0]["content"]
    assert "alpha" in body1
    # note b2 on the same lane; inject into a REBUILT message list
    pr.note_lane_material(SID, "decision", b2, trigger="midturn")
    req2 = _req()
    n = ui.inject_turn_emit(req2, SID, turn_id=7, seam="llm_execution")
    assert n == 1
    body2 = _carriers(req2)[0]["content"]
    assert "0.9" in body2
    assert "alpha" not in body2, "b1 must not be re-injected (per-block dedupe)"
    # and on the ORIGINAL list the carrier is MERGED in place — from the blocks
    # the carrier ALREADY holds, never from the turn-wide delivered map
    # (v6.34.2 §A). b2 was delivered to the rebuilt list, so it is NOT
    # re-delivered here; b1 stays exactly once.
    n3 = ui.inject_turn_emit(req, SID, turn_id=7, seam="llm_execution")
    assert n3 == 1
    body3 = _carriers(req)[0]["content"]
    assert body3.count("alpha") == 1
    assert "0.9" not in body3, "b2 is already delivered this turn (§A: no second copy)"
    assert len(_carriers(req)) == 1
    # a genuinely NEW block still merges into the original carrier beside b1
    b3 = "\u258c**DECISION.OPTIONS** gamma"
    pr.note_lane_material(SID, "decision", b3, trigger="midturn")
    assert ui.inject_turn_emit(req, SID, turn_id=7, seam="llm_execution") == 1
    body4 = _carriers(req)[0]["content"]
    assert body4.count("alpha") == 1 and "gamma" in body4
    assert "0.9" not in body4


def test_c3_no_new_block_rebuilt_list_suppressed_and_rowed():
    b1 = "\u258c**TAKE** once"
    pr.note_lane_material(SID, "frontier", b1, trigger="risk")
    assert ui.inject_turn_emit(_req(), SID, turn_id=7, seam="llm_request") == 1
    rows = []
    req2 = _req()
    n = ui.inject_turn_emit(req2, SID, turn_id=7, seam="llm_request",
                            log=lambda *a, **kw: rows.append(kw))
    assert n == 0
    assert len(_carriers(req2)) == 0
    assert any(r.get("event_detail") == "unified_inject_skipped"
               and r.get("reason") == "already_delivered" for r in rows)


# ---------------------------------------------------------------------------
# C5 / C6 — delivery rows and telemetry consistency
# ---------------------------------------------------------------------------

def test_c5_frontier_row_only_on_actual_delivery():
    pr.note_lane_material(SID, "frontier", "\u258c**TAKE** f", trigger="risk")
    rows = []
    # unknown turn (0) injects NOTHING -> no frontier_advisory_injected row
    n = ui.inject_turn_emit(_req(), SID, turn_id=0, seam="llm_request",
                            log=lambda *a, **kw: rows.append(kw))
    assert n == 0
    assert not any(r.get("event_detail") == "frontier_advisory_injected"
                   for r in rows)
    rows2 = []
    n2 = ui.inject_turn_emit(_req(), SID, turn_id=7, seam="llm_request",
                             log=lambda *a, **kw: rows2.append(kw))
    assert n2 == 1
    assert any(r.get("event_detail") == "frontier_advisory_injected"
               for r in rows2)


def test_c6_telemetry_one_sha_convention_and_per_lane_counts(monkeypatch):
    pr.note_lane_material(SID, "decision",
                          "\u258c**DECISION.CHOICE** alpha", trigger="midturn")
    pr.note_lane_material(SID, "decision",
                          "\u258c**DECISION.CONFIDENCE** 0.9",
                          trigger="midturn")
    rows = []
    n = ui.inject_turn_emit(_req(), SID, turn_id=7, seam="llm_request",
                            log=lambda *a, **kw: rows.append(kw))
    assert n == 1
    asm = [r for r in rows if r.get("event_detail") == "unified_inject_assembled"]
    dlv = [r for r in rows if r.get("event_detail") == "unified_inject_delivered"]
    assert asm and dlv
    assert asm[-1]["carrier_sha"] == dlv[-1]["carrier_sha"]
    assert len(asm[-1]["carrier_sha"]) == 16
    cnt = [r for r in rows if r.get("event_detail") == "lane_block_count"]
    assert cnt and cnt[-1]["lane"] == "midturn"
    assert cnt[-1]["blocks"] == 2


def test_c6_disabled_injector_writes_a_row(monkeypatch):
    monkeypatch.setattr(ui, "_section",
                        lambda: {"emit_inject_enabled": False})
    pr.note_lane_material(SID, "frontier", "\u258c**TAKE** f", trigger="risk")
    rows = []
    n = ui.inject_turn_emit(_req(), SID, turn_id=7, seam="llm_request",
                            log=lambda *a, **kw: rows.append(kw))
    assert n == 0
    assert any(r.get("event_detail") == "unified_inject_skipped"
               and r.get("reason") == "disabled" for r in rows)
