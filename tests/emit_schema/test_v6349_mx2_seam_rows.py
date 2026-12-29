"""MX2 (v6.34.9 D8) — seam rows for the open SCHEMA-GATE matrix rows.

Pins the row each dormant seam leaves via its REAL seam function (canary turn,
transport mocked):

  M1  decision midturn MID: on_llm_execution with a flushed advisory writes
      `lane_block_schema lane=midturn seam=llm_execution trigger=midturn`.
  M2  decision reflex READING MID (parked): the parked reading injected at
      on_llm_request writes `lane=decision seam=llm_request trigger=parked`
      — the token that distinguishes it from the every-call leg
      (`trigger=decision`).
  M3  frontier MID: on_llm_execution with an orientation consult writes
      `lane=frontier seam=llm_execution`.
  M4  the rows carry sha8 (full-block hash, same convention as emit_envelope)
      and len (delivered bytes), matching the capture row (MX1 store).
  M5  a completion-audit verdict stashed at POST rides the NEXT call's
      `lane=audit` anticipate row — the POST seam itself writes no
      lane_block_schema row (seam vocabulary is llm_request/llm_execution).
"""
from __future__ import annotations

import json
import os
import sqlite3
import sys

PLUGIN_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PARENT_DIR = os.path.dirname(PLUGIN_DIR)
for _p in (PLUGIN_DIR, PARENT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pytest  # noqa: E402

import hermes_router as plugin  # noqa: E402
from hermes_router import anchor_exec, decision, decision_midturn as dmt  # noqa: E402
from hermes_router import debug_banner as DB  # noqa: E402
from hermes_router import pre_render as pr  # noqa: E402
from hermes_router import reflex_lane as rl  # noqa: E402
from hermes_router import router_core  # noqa: E402
from hermes_router import block_capture as bc  # noqa: E402
from hermes_router import completion_audit as ca  # noqa: E402
from hermes_router.pipeline.emit import inject as ui  # noqa: E402

TOOL_FORK = ("harness verdict — which one should we pick?\n"
             "a) redis\nb) memcached\nc) sqlite — weigh the tradeoffs")


def _collect(rows):
    def _log(phase, event_detail="", **kw):
        rows.append((phase, event_detail, dict(kw)))
    return _log


def _schema_rows(rows):
    return [r[2] for r in rows if r[1] == "lane_block_schema"]


@pytest.fixture(autouse=True)
def _clean(monkeypatch, tmp_path):
    ui.reset_state()
    pr.clear_state()
    monkeypatch.setenv(bc.ENV_PATH, str(tmp_path / "capture.db"))
    monkeypatch.setattr(ui, "_section",
                        lambda: {"emit_inject_enabled": True,
                                 "emit_inject_max_chars": 8000})
    yield
    ui.reset_state()
    pr.clear_state()


# ---------------------------------------------------------------------------
# M1 — decision midturn MID (on_llm_execution flush)
# ---------------------------------------------------------------------------

def test_m1_decision_midturn_mid_row(monkeypatch):
    """The on_llm_execution flush path notes the advisory as lane material and
    the unified injector writes the midturn seam row with seam=llm_execution."""
    from hermes_router.kernel.schema import fields as ef

    sid = "mx2-midturn"
    dmt.reset_midturn()
    advisory = "\n".join([
        ef.field_line("READ", "ship the seam row"),
        ef.field_line("TAKE", "write the seam row"),
        ef.field_line("DECISION.GOAL", "green the SCHEMA-GATE matrix"),
        ef.field_line("DECISION.TASK", "write the seam row"),
        ef.field_line("DECISION.OPTIONS", "1) write the row (0.8) 2) park (0.2)"),
        ef.field_line("DECISION.WEIGHTS", "80% | 20%"),
        ef.field_line("DECISION.CHOICE", "write the row"),
        ef.field_line("DECISION.CONFIDENCE", "0.80"),
    ])
    monkeypatch.setattr(dmt, "flush_and_scan",
                        lambda s, req: [advisory], raising=True)
    monkeypatch.setattr(router_core, "peek_pending_swap", lambda s: None)
    monkeypatch.setattr(pr, "_turn_id", lambda s: 5)
    rows = []
    monkeypatch.setattr(plugin, "_log_route", _collect(rows), raising=False)
    seen = {}

    def _next(req):
        seen["msgs"] = [dict(m) for m in req.get("messages") or []]
        return "RESULT"

    out = plugin.on_llm_execution(
        request={"messages": [{"role": "user", "content": "go"}]},
        next_call=_next, session_id=sid)
    assert out == "RESULT"
    got = [r for r in _schema_rows(rows) if r.get("lane") == "midturn"]
    assert got, [(r[1], r[2]) for r in rows]
    row = got[0]
    print("M1_ROW", json.dumps(row, sort_keys=True))
    assert row["seam"] == "llm_execution"
    assert row["trigger"] == "midturn"
    assert row["session"] == sid and row["turn_id"] == 5
    assert row["fields"] >= 1 and row["ok"] == 1
    assert row["len"] > 0 and len(row["sha8"]) == 8
    cap = bc.rows(sid)
    assert cap and cap[0]["sha8"] == row["sha8"]
    assert cap[0]["len"] == row["len"]
    dmt.reset_midturn()


# ---------------------------------------------------------------------------
# M2 — decision reflex READING MID (parked leg token)
# ---------------------------------------------------------------------------

def _dist():
    return {"answers": {"action": {"probabilities":
                                   {"a1": 0.8, "a2": 0.12, "a3": 0.05,
                                    "a4": 0.03}}},
            "scope": {"score": 1}, "rigour": {"score": 4}}


def test_m2_parked_reading_row_carries_parked_token(monkeypatch):
    sid = "mx2-parked"
    rl.clear(sid)
    on = {"hermes_router": {"reflex_weights": {"enabled": True}}}
    monkeypatch.setattr(rl, "_transport", lambda *a, **k: _dist())
    monkeypatch.setattr(rl, "_jev_model", lambda c: "jev-test")
    monkeypatch.setattr(pr, "_turn_id", lambda s: 6)
    block = rl.fire(sid, "terminal",
                    "Traceback (most recent call last):\n"
                    "  File \"/opt/data/app/src/render.py\", line 12\n"
                    "ImportError: cannot import name 'cache' from "
                    "/opt/data/app/src/cache.py while building the template "
                    "cache for the report page",
                    on, ask="fix the renderer")
    assert block and "DECISION.OPTIONS" in block
    # the reading is parked by fire(); inject_pass takes it at the next call
    rl._park(sid, block)
    rows = []
    monkeypatch.setattr(plugin, "_log_route", _collect(rows), raising=False)
    req = {"messages": [{"role": "user", "content": "fix the renderer"}],
           "model": "z-ai/glm-5.3-flash"}
    plugin.on_llm_request(request=req, original_request=req, session_id=sid)
    got = [r for r in _schema_rows(rows) if r.get("lane") == "decision"]
    assert got, [(r[1], r[2]) for r in rows]
    row = got[0]
    print("M2_ROW", json.dumps(row, sort_keys=True))
    assert row["seam"] == "llm_request"
    assert row["trigger"] == "parked"
    assert row["session"] == sid and row["turn_id"] == 6
    assert row["len"] == len(block)
    assert row["sha8"] == ui._ee.sha8(block)
    cap = [c for c in bc.rows(sid) if c["lane"] == "decision"]
    assert cap and cap[0]["sha8"] == row["sha8"]


# ---------------------------------------------------------------------------
# M2b — the every-call leg keeps its own token (trigger=decision)
# ---------------------------------------------------------------------------

def test_m2b_every_call_reading_row_carries_decision_token(monkeypatch):
    sid = "mx2-everycall"
    rl.clear(sid)
    monkeypatch.setattr(rl, "_transport",
                        lambda *a, **k: _dist())
    monkeypatch.setattr(rl, "_jev_model", lambda c: "jev-test")
    monkeypatch.setattr(pr, "_turn_id", lambda s: 7)
    req = {"messages": [{"role": "user", "content": "fix the renderer"},
                        {"role": "tool", "content":
                         "Traceback (most recent call last):\n"
                         '  File "/opt/data/app/src/render.py", line 12\n'
                         "ImportError: cannot import name 'cache' from "
                         "/opt/data/app/src/cache.py"}]}
    cfg = {"hermes_router": {"reflex_weights": {"enabled": True,
                                                "shape": "evidence"}}}
    assert rl.run_on_request(req, session_id=sid, cfg=cfg) is True
    rows = []
    n = ui.inject_turn_emit(req, sid, turn_id=7, seam="llm_request",
                            log=_collect(rows))
    assert n == 1
    got = [r for r in _schema_rows(rows) if r.get("lane") == "decision"]
    assert got, [(r[1], r[2]) for r in rows]
    row = got[0]
    print("M2B_ROW", json.dumps(row, sort_keys=True))
    assert row["trigger"] == "decision"
    assert row["seam"] == "llm_request"
    rl.clear(sid)


# ---------------------------------------------------------------------------
# M3 — frontier MID advisory
# ---------------------------------------------------------------------------

def test_m3_frontier_mid_row(monkeypatch):
    sid = "mx2-frontier-mid"
    rows = []
    monkeypatch.setattr(plugin, "_log_route", _collect(rows), raising=False)
    monkeypatch.setattr(DB, "_banner_section", lambda: {"debug_banner": 1},
                        raising=True)
    monkeypatch.setattr(DB, "park_anchor_banner", lambda *a, **k: None,
                        raising=True)
    monkeypatch.setattr(
        router_core, "peek_pending_swap",
        lambda s: {"task_id": "t-1", "route_id": "r-1", "mode": "consult",
                   "endpoint": None}, raising=True)
    monkeypatch.setattr(dmt, "flush_and_scan", lambda s, req: [], raising=True)
    monkeypatch.setattr(anchor_exec, "advisory_char_budget", lambda: 8000,
                        raising=True)
    monkeypatch.setattr(pr, "_turn_id", lambda s: 8)
    env = {"kind": "orientation",
           "answer": "Practitioner: write a copy first.\n"
                     "Skeptic: the shared writer is the risk.",
           "producer": "p", "route_id": "r-1", "limitations": "",
           "model": "m", "cost": 0.0}
    monkeypatch.setattr(anchor_exec, "maybe_execute_anchored",
                        lambda s, req: ("done", dict(env)), raising=True)

    def _next(req):
        return "RESULT"

    out = plugin.on_llm_execution(
        request={"messages": [{"role": "user", "content": "go"}]},
        next_call=_next, session_id=sid)
    assert out == "RESULT"
    got = [r for r in _schema_rows(rows) if r.get("lane") == "frontier"]
    assert got, [(r[1], r[2]) for r in rows]
    row = got[0]
    print("M3_ROW", json.dumps(row, sort_keys=True))
    assert row["seam"] == "llm_execution"
    assert row["session"] == sid and row["turn_id"] == 8
    # M03-07 (§4.6): the injector row now runs THE ONE validator (check()).
    # This prose fixture carries POV fields and no required TAKE/LIMITS, so
    # the block ships (V5) with ok=0 and named required_missing rows.
    assert row["fields"] >= 1 and row["ok"] == 0
    # M03-05E P3: every shipped block carries the header schema token.
    assert row.get("schema") == "EMIT-ENVELOPE/2"
    _v = [r[2] for r in rows
          if r[1] == "emit_schema_violation"]
    assert any("required_missing:TAKE" in str(kw.get("label")) for kw in _v)
    assert any("required_missing:LIMITS" in str(kw.get("label")) for kw in _v)
    assert len(row["sha8"]) == 8 and row["len"] > 0


# ---------------------------------------------------------------------------
# M5 — POST-stashed completion verdict rides the next call's audit row
# ---------------------------------------------------------------------------

def test_m5_completion_verdict_rides_next_call_audit_row(monkeypatch):
    sid = "mx2-audit-post"
    monkeypatch.setattr(pr, "_turn_id", lambda s: 9)
    ca.stash_verdict(sid, "the answer skipped the rollback step")
    rows = []
    req = {"messages": [{"role": "user", "content": "continue"}]}
    n = ui.inject_turn_emit(req, sid, turn_id=9, seam="llm_request",
                            log=_collect(rows))
    assert n == 1
    got = [r for r in _schema_rows(rows) if r.get("lane") == "audit"]
    assert got, [(r[1], r[2]) for r in rows]
    row = got[0]
    print("M5_ROW", json.dumps(row, sort_keys=True))
    assert row["seam"] == "llm_request"
    assert row["fields"] >= 1
    # delivery rows carry a delivery-edge seam only (llm_request/llm_execution);
    # MX-E (v6.34.10 D8) adds `seam=post` for POST-edge emissions, never here
    assert all(r["seam"] in ("llm_request", "llm_execution")
               for r in _schema_rows(rows))
    cap = [c for c in bc.rows(sid)
           if c["lane"] == "audit" and c["turn"] == 9]
    assert cap and cap[0]["sha8"] == row["sha8"]
    ca.consume_verdict(sid)
