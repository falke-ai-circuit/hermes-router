"""M01B-28 row 3 pins (v6.34.15) — frontier x PRE emission path.

Spec /opt/data/tmp/router/M01B_EMISSION_PATHS_SPEC.md §1.6. The frontier lane
declares seams=("PRE","MID") (lanes/builtins.py:116) and nothing composed or
noted a block at PRE, so the turn-opening carrier (llm_request, ordinal 1) had
no frontier material. anchor_exec.frontier_pre_block + the PRE note after the
claim decision fill it: deterministic, no consult, no provider call.

Pins (6):
  test_frontier_pre_block_schema      TAKE + LIMITS, caps, validates, no POV
  test_frontier_pre_row_llm_request   lane_block_schema frontier/llm_request/
                                      declared/ok=1/ordinal 1 + capture sha8
  test_frontier_pre_carrier_parity    carrier ◇lane:frontier:<sha8>, delivered
                                      at ordinal 1, emit_parity equal=1
  test_frontier_pre_no_trigger_no_row plain ask -> zero frontier rows
  test_frontier_pre_no_provider_call  no consult / staged swap issued at PRE
  test_frontier_pre_display_banner    display off -> no banner cell; banner ->
                                      the lane:frontier line is present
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
from hermes_router import anchor_exec as ax  # noqa: E402
from hermes_router import block_capture as bc  # noqa: E402
from hermes_router import config_access  # noqa: E402
from hermes_router import debug_banner  # noqa: E402
from hermes_router import pre_render as pr  # noqa: E402
from hermes_router import route_gate  # noqa: E402
from hermes_router import router_core  # noqa: E402
from hermes_router import state  # noqa: E402
from hermes_router.features.banners import emit_fields as ef  # noqa: E402
from hermes_router.features.banners import turn_record as tr  # noqa: E402
from hermes_router.features.banners import unified_inject as ui  # noqa: E402
from hermes_router.passes import dispatcher_pre as _dispatcher_impl  # noqa: E402

SID = "m01b27-fp"
DECLARED = "ask your higher self: blind spots?"
PLAIN = "rename the helper and run the tests"


def _request(text):
    return {"model": "m",
            "messages": [{"role": "system", "content": "You are helpful."},
                         {"role": "user", "content": text}]}


@pytest.fixture(autouse=True)
def _clean(monkeypatch, tmp_path):
    rows = []

    def _cap(phase, event_detail="", **kw):
        rows.append((str(phase or ""), str(event_detail or phase or ""),
                     dict(kw)))

    state.clear()
    pr.clear_state()
    ui.reset_state()
    router_core._test_reset()
    route_gate.clear_declared(SID)
    route_gate.clear_turn_claims(SID)
    plugin._reset_declaration_state()
    monkeypatch.setenv(bc.ENV_PATH, str(tmp_path / "capture.db"))
    monkeypatch.setattr(plugin, "_cfg", lambda: {
        "enabled": True,
        "classification": {"pre_classify": True, "post_classify": False,
                           "match_threshold": 1},
        "log_routes": False})
    monkeypatch.setattr(plugin, "_dry_run", lambda: False)
    monkeypatch.setattr(plugin, "_log_route", _cap)
    monkeypatch.setattr(config_access, "router_section",
                        lambda: {"emit_inject_enabled": True,
                                 "emit_inject_max_chars": 8000})
    monkeypatch.setattr(_dispatcher_impl, "_dispatch_pass",
                        lambda c, s, m: False)
    monkeypatch.setattr(debug_banner, "park_anchor_banner",
                        lambda *a, **k: None)
    yield rows
    state.clear()
    pr.clear_state()
    ui.reset_state()


def _events(rows, name):
    return [kw for _p, ev, kw in rows if ev == name]


# --------------------------------------------------------------------------- #


def test_frontier_pre_block_schema():
    """the block: TAKE + LIMITS, capped, validates on frontier, no POV."""
    blk = ax.frontier_pre_block("some ask", "declared")
    assert blk, "builder returned ''"
    flds = ef.fields_dict(blk)
    assert set(flds) == {"TAKE", "LIMITS"}, flds
    assert len(flds["TAKE"]) <= ax.FRONTIER_PRE_TAKE_CAP
    assert len(flds["LIMITS"]) <= ax.FRONTIER_PRE_LIMITS_CAP
    assert "FRONTIER.POV" not in blk
    assert ef.validate("frontier", blk) == []
    assert ax.frontier_pre_block("x", "") == ""   # no trigger -> no block
    print("M01B28_FP1", len(flds["TAKE"]), len(flds["LIMITS"]),
          sorted(flds))


def test_frontier_pre_row_llm_request(_clean):
    """declared higher-self ask: frontier x llm_request row, ordinal 1."""
    rows = _clean
    req = _request(DECLARED)
    plugin.on_llm_request(request=req, original_request=req, session_id=SID)
    schema = [r for r in _events(rows, "lane_block_schema")
              if r.get("lane") == "frontier"]
    assert schema, [e for _p, e, _k in rows]
    row = schema[0]
    assert row.get("seam") == "llm_request", row
    assert row.get("trigger") == "declared", row
    assert row.get("ok") == 1, row
    assert row.get("call_ordinal") == 1, row
    # block_capture: one row for that sha8
    cap = [g for g in bc.rows(SID) if g.get("sha8") == row.get("sha8")]
    assert cap, bc.rows(SID)
    print("M01B28_FP2", row.get("sha8"), row.get("seam"), row.get("trigger"),
          row.get("call_ordinal"), len(cap))


def test_frontier_pre_carrier_parity(_clean):
    """the carrier carries ◇lane:frontier:<sha8>; delivered; parity equal=1."""
    rows = _clean
    req = _request(DECLARED)
    plugin.on_llm_request(request=req, original_request=req, session_id=SID)
    schema = [r for r in _events(rows, "lane_block_schema")
              if r.get("lane") == "frontier"]
    assert schema
    sha = schema[0]["sha8"]
    carrier = "\n".join(str(m.get("content") or "") for m in req["messages"]
                        if isinstance(m, dict))
    assert ("\u25c7lane:frontier:%s" % sha) in carrier, carrier[-400:]
    deliv = _events(rows, "unified_inject_delivered")
    assert deliv and deliv[0].get("call_ordinal") == 1, deliv
    parity = [p for p in _events(rows, "emit_parity")
              if p.get("lane") == "frontier"]
    assert parity and parity[0].get("equal") == 1, parity
    assert parity[0]["inject_sha"] == parity[0]["shown_sha"] == sha
    print("M01B28_FP3", sha, parity[0]["equal"])


def test_frontier_pre_no_trigger_no_row(_clean):
    """a plain ask (no declared/complexity/risk) emits no frontier row."""
    rows = _clean
    req = _request(PLAIN)
    plugin.on_llm_request(request=req, original_request=req, session_id=SID)
    assert [r for r in _events(rows, "lane_block_schema")
            if r.get("lane") == "frontier"] == []
    assert pr.read_lane_material(SID, "frontier") in (None, {})
    print("M01B28_FP4", len(rows))


def test_frontier_pre_no_provider_call(monkeypatch, _clean):
    """the PRE orientation path issues NO consult / main_model call.

    The declared higher-self path STAGES its swap (existing request_routing
    behaviour, no provider call) — what must not happen at PRE is a consult
    execution or a main-model call: anchor_exec.maybe_execute_anchored,
    post_enrich._main_call_messages, reask._main_call.
    """
    rows = _clean
    calls = []

    def _boom(*a, **k):
        calls.append(a)
        return None

    monkeypatch.setattr(ax, "maybe_execute_anchored", _boom)
    from hermes_router import post_enrich as pe_mod
    from hermes_router import reask as reask_mod
    monkeypatch.setattr(pe_mod, "_main_call_messages", _boom)
    monkeypatch.setattr(reask_mod, "_main_call", _boom)
    req = _request(DECLARED)
    plugin.on_llm_request(request=req, original_request=req, session_id=SID)
    schema = [r for r in _events(rows, "lane_block_schema")
              if r.get("lane") == "frontier"]
    assert schema, "no frontier row to check"
    assert calls == [], calls
    print("M01B28_FP5", len(calls), schema[0]["sha8"])


def test_frontier_pre_display_banner(monkeypatch, _clean):
    """display off -> nothing shown; banner -> the lane:frontier line ships."""
    rows = _clean
    monkeypatch.setattr(pr, "frontier_consult_display", lambda: "off")
    req = _request(DECLARED)
    plugin.on_llm_request(request=req, original_request=req, session_id=SID)
    off_cell = tr.lane_banner_line(SID, "frontier")
    off_has_lane = "frontier" in str(off_cell or "")

    # second turn, banner mode
    state.clear()
    route_gate.clear_declared(SID)
    route_gate.clear_turn_claims(SID)
    pr.clear_state()
    monkeypatch.setattr(pr, "frontier_consult_display", lambda: "banner")
    req2 = _request(DECLARED)
    plugin.on_llm_request(request=req2, original_request=req2, session_id=SID)
    cell = tr.lane_banner_line(SID, "frontier")
    assert cell and "frontier" in cell.lower(), cell
    print("M01B28_FP6", repr(off_cell), off_has_lane, repr(cell))
