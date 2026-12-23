"""SPEC v6.34.0 D1/D2 — emit parity pins (P8, P9).

P8  injected_equals_display_section — the bytes inside the injected carrier's
    lane sub-block ARE the bytes the display edge renders for that lane.
P9  truncation_atomic_and_rowed — over-cap trims BODY with declared fields
    kept; whole blocks drop oldest first (never the newest); one truncation row
    per trimmed/dropped block.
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

from hermes_router import frames  # noqa: E402
from hermes_router import pre_render as pr  # noqa: E402
from hermes_router.features.banners import emit_envelope as ee  # noqa: E402
from hermes_router.features.banners import emit_fields as ef  # noqa: E402
from hermes_router.features.banners import unified_inject as ui  # noqa: E402
from hermes_router.gate import registration as reg  # noqa: E402

SID = "v700-emit-parity"


def _carrier_text(req):
    marker = frames.platform_rule_marker(frames.EMIT_ENVELOPE_RULE_ID)
    for m in req["messages"]:
        if marker in str(m.get("content") or ""):
            return str(m.get("content") or "")
    return ""


def _sub_block(carrier, lane):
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
    ui.reset_state()
    pr.clear_state()
    monkeypatch.setattr(ui, "_section",
                        lambda: {"emit_inject_enabled": True,
                                 "emit_inject_max_chars": 8000})
    monkeypatch.setattr(pr, "_turn_id", lambda sid: 7)
    yield
    ui.reset_state()


def test_injected_equals_display_section():
    unc = "RENDER/1 body line\n\u258c**TAKE** unc take"
    fro = "\u258c**TAKE** frontier take\n\u258c**LIMITS** nothing checked"
    dec = ef.field_line("DECISION.CHOICE", "hold") + "\n" + \
        ef.field_line("DECISION.CONFIDENCE", "0.7")
    pr.note_lane_material(SID, "uncensored", unc, trigger="flagged", kind="render")
    pr.note_lane_material(SID, "frontier", fro, trigger="risk")
    pr.note_lane_material(SID, "decision", dec, trigger="midturn")
    req = {"messages": [{"role": "user", "content": "hi"}]}
    ui.inject_turn_emit(req, SID, turn_id=7, seam="llm_request")
    carrier = _carrier_text(req)
    assert carrier
    pairs = (
        ("pre_render", "uncensored", "_lane_section_text"),
        ("frontier", "frontier", "SPEC"),
        ("midturn", "decision", "SPEC"),
    )
    for emit_lane, disp_lane, _ in pairs:
        injected = _sub_block(carrier, emit_lane)
        assert injected, emit_lane
        rec = pr.read_lane_material(SID, disp_lane)
        blocks = rec.get("blocks") or []
        spec = reg.LANE_DISPLAY_SPECS.get(disp_lane, {})
        section = reg._lane_section_text(disp_lane, rec.get("text") or "",
                                         spec, SID, blocks=blocks)
        # the shown section carries the SAME envelope block: the display frame
        # rewrites only the field glyph (\u258c -> `> `) and prepends its own
        # RENDER/1 header — the block bytes themselves are the same string
        for ln in injected.splitlines():
            if not ln.strip():
                continue
            want = "> " + ln.replace("\u258c", "").strip()
            assert want in section, (emit_lane, want, section)


def test_truncation_atomic_and_rowed(monkeypatch):
    monkeypatch.setattr(ui, "_section",
                        lambda: {"emit_inject_enabled": True,
                                 "emit_inject_max_chars": 180})
    big_old = "\u258c**TAKE** " + ("old " * 80)
    big_new = "\u258c**TAKE** " + ("new " * 80)
    pr.note_lane_material(SID, "uncensored", big_old, trigger="flagged", kind="render")
    pr.note_lane_material(SID, "frontier", big_new, trigger="risk")
    rows = []
    req = {"messages": [{"role": "user", "content": "hi"}]}
    ui.inject_turn_emit(req, SID, turn_id=7, seam="llm_request",
                        log=lambda seam, **kw: rows.append(kw))
    carrier = _carrier_text(req)
    assert carrier
    # declared-field-only blocks cannot be trimmed: the oldest drops WHOLE and
    # the newest survives intact (never mid-block)
    assert "new" in carrier
    assert "old " * 5 not in carrier
    assert any(r.get("event_detail") == "emit_inject_truncated" for r in rows)
    assert any(r.get("event_detail") == "unified_inject_assembled" for r in rows)
