"""M01B-20 FRONTIER-SHOWN pins (v6.34.13) — the `blocks=` lane-material record.

Gate M01B-18 §2 (row frontier 8-10) + §3: the blocks= injection path added the
frontier POST block to the carrier but wrote NO lane-material record for lane
`frontier` (only audit noted material), so the display edge answered
`reason=no_material`, `_shown_sha` returned '' and `emit_parity` stayed 0.

Pins:
  F1 frontier POST block: material noted, shown_sha == inject_sha, equal=1
  F2 uncensored with existing PRE-render material: blocks unchanged
  F3 the banner line names the frontier lane
  F4 audit n+1 path unchanged (one note, no duplicate)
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

from hermes_router import block_capture as bc  # noqa: E402
from hermes_router import completion_audit as ca  # noqa: E402
from hermes_router import pre_render as pr  # noqa: E402
from hermes_router import state  # noqa: E402
from hermes_router.features.banners import emit_fields as ef  # noqa: E402
from hermes_router.features.banners import turn_record as tr  # noqa: E402
from hermes_router.features.banners import unified_inject as ui  # noqa: E402

SID = "m01b20-pin"
RENDER = "\u258c**TAKE** prefetch the row then verify"


@pytest.fixture(autouse=True)
def _clean(monkeypatch, tmp_path):
    ui.reset_state()
    pr.clear_state()
    state.clear()
    ca._PENDING.clear()
    monkeypatch.setenv(bc.ENV_PATH, str(tmp_path / "capture.db"))
    monkeypatch.setattr(ui, "_section",
                        lambda: {"emit_inject_enabled": True,
                                 "emit_inject_max_chars": 8000})
    state.record_last_seen(SID, "ask")
    state.advance_turn_identity(SID, state.hash_text("ask"))
    yield
    ui.reset_state()
    pr.clear_state()
    state.clear()


def _rec(rows):
    def _log(phase, event_detail="", **kw):
        det = event_detail or str(phase or "")
        kw.pop("event_detail", None)
        rows.append((str(phase or ""), str(det), dict(kw)))
    return _log


def _events(rows, name):
    return [kw for _p, ev, kw in rows if ev == name]


def _frontier_block():
    return "\n".join((
        "[ROUTER POST FRONTIER \u2014 higher-self statement]",
        ef.field_line("TAKE", "stage the seam row then verify"),
        ef.field_line("LIMITS", "post statement only"),
    ))


def _uncensored_block():
    return "\n".join((
        "[ROUTER POST ASSIMILATION \u2014 uncensored lane; "
        "measurement, not a reply]",
        ef.field_line("ASSIMILATION", "acceptance=hedge; render_used=0.42"),
        ef.field_line("LIMITS", "measurement only"),
    ))


def test_f1_frontier_shown(tmp_path):
    """frontier POST block: noted, shown_sha == inject_sha, equal=1."""
    t = pr._turn_id(SID)
    rows = []
    req = {"messages": [{"role": "user", "content": "go"}]}
    n = ui._inject(req, SID, turn_id=t, seam="llm_request",
                   log=_rec(rows),
                   blocks=[("frontier", _frontier_block())],
                   source="post_enrich")
    assert n == 1
    parity = _events(rows, "emit_parity")
    fr = [p for p in parity if p["lane"] == "frontier"]
    assert len(fr) == 1, parity
    assert fr[0]["shown_sha"] == fr[0]["inject_sha"] != ""
    assert fr[0]["equal"] == 1, fr
    # the material record is the block the carrier carried
    rec = pr.read_lane_material(SID, "frontier")
    assert rec and rec["blocks"], rec
    assert pr.shown_blocks(SID, "frontier"), "shown view missing"
    row = [r for r in _events(rows, "lane_block_schema")
           if r["lane"] == "frontier"][0]
    assert row["sha8"] == fr[0]["inject_sha"]
    print("M01B20_F1", fr[0]["inject_sha"], fr[0]["shown_sha"],
          fr[0]["equal"], rec.get("trigger"), rec.get("kind"))


def test_f2_uncensored_unchanged():
    """a lane that already noted material keeps its own blocks."""
    t = pr._turn_id(SID)
    pr.note_lane_material(SID, "uncensored", RENDER, trigger="flagged",
                          kind="render")
    rows = []
    req = {"messages": [{"role": "user", "content": "go"}]}
    n = ui._inject(req, SID, turn_id=t, seam="llm_request",
                   log=_rec(rows),
                   blocks=[("uncensored", _uncensored_block())],
                   source="post_enrich")
    assert n == 1
    rec = pr.read_lane_material(SID, "uncensored")
    assert len(rec["blocks"]) == 1, rec["blocks"]
    assert rec["blocks"][0] == RENDER
    un = [p for p in _events(rows, "emit_parity")
          if p["lane"] == "uncensored"][0]
    assert un["equal"] == 1, un
    assert un["shown_sha"] == un["inject_sha"]
    print("M01B20_F2", un["inject_sha"], un["shown_sha"], un["equal"],
          len(rec["blocks"]))


def test_f3_banner_line_names_frontier():
    """the display banner cell carries the frontier lane."""
    t = pr._turn_id(SID)
    ui._inject({"messages": [{"role": "user", "content": "go"}]}, SID,
               turn_id=t, seam="llm_request", log=_rec([]),
               blocks=[("frontier", _frontier_block())],
               source="post_enrich")
    line = tr.lane_banner_line(SID, "frontier")
    assert line and "frontier" in line, line
    from hermes_router.gate import registration as reg
    shown = reg._lane_display_material(
        "frontier", "\n".join(pr.shown_blocks(SID, "frontier")),
        SID, blocks=pr.shown_blocks(SID, "frontier"))
    assert shown and "TAKE" in shown, shown
    print("M01B20_F3", repr(line), "SHOWN_CHARS", len(shown))


def test_f4_audit_unchanged():
    """the audit stash path still notes once; the new note never duplicates."""
    t = pr._turn_id(SID)
    verdict = "EMIT-ENVELOPE/1 ok"
    ca.stash_verdict(SID, verdict, lane="audit", block="")
    blk = "\n".join((
        "[ROUTER AUDIT \u2014 anticipate]",
        ef.field_line("TAKE", "answer directly"),
        ef.field_line("LIMITS", "audit only"),
    ))
    rows = []
    ui._inject({"messages": [{"role": "user", "content": "go"}]}, SID,
               turn_id=t, seam="llm_request", log=_rec(rows),
               blocks=[("audit", blk)], source="post_enrich")
    rec = pr.read_lane_material(SID, "audit")
    assert rec and len(rec["blocks"]) == 1, rec
    au = [p for p in _events(rows, "emit_parity") if p["lane"] == "audit"]
    assert au and au[0]["equal"] == 1, au
    print("M01B20_F4", au[0]["inject_sha"], au[0]["shown_sha"],
          au[0]["equal"], len(rec["blocks"]))
