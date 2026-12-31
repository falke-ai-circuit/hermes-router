"""M01B-33 pins (v6.34.17) — decision advisory (midturn) emission path.

Canary row 5 (M01B_CANARY_SINGLE_AGENT.md) failed: 6 turns, no decision
advisory block emitted — `midturn_suppressed reason=no_options
shape=unbounded_prose prose_options_discarded=2` (decision-3) and
`reason=no_declared_structure` (higher-3/flagged-3/risk-3), while a
`midturn_verdict ... seam=terminal` + `decision_assimilation` fired with no
lane block.

Root cause: the M106 addendum supplies an option set from the ENVELOPE (the
user ask / surrounding context / history, read with the same extract_options)
when the tool-result delta carries none — but the option-admission gates of
the two legs judged that set by the DELTA prose-shape rule: the envelope text
scored `prose_fork_shape == "unbounded"` (a real two-option ask with one more
sentence) or was not "ask-shaped" (`no_declared_structure`), so the authored
set was discarded. Fix: an envelope-sourced set is authored (_env_src), same
as a declared / bounded-prose fork. The delta path is unchanged (pin P2) and
the option-quality gate still runs.

Pins (4):
  P1 test_envelope_ask_fork_now_fires          unbounded prose ask, envelope
                                               source -> verdict + advisory
  P2 test_delta_unbounded_prose_still_suppressed the delta path stays closed
  P3 test_envelope_sourced_set_bypasses_declared_gate  history-sourced (not
                                               ask-shaped) -> no no_declared_structure
  P4 test_midturn_seam_injects_decision_block  on_llm_execution flush -> row
                                               seam=llm_execution trigger=midturn
                                               parity equal=1, same turn/ordinal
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
from hermes_router import block_capture as bc  # noqa: E402
from hermes_router import decision  # noqa: E402
from hermes_router import decision_midturn as dmt  # noqa: E402
from hermes_router import pre_render as pr  # noqa: E402
from hermes_router import router_core  # noqa: E402
from hermes_router.pipeline.emit import inject as ui  # noqa: E402

SID = "m01b33-dm"
ASK = ("Should we ship the router fix now or revert the merge? "
       "The canary shows 0 rows on 6 turns.")
HISTORY = ("the agent weighed: ship the router fix now or revert the merge "
           "(older turn)")


@pytest.fixture(autouse=True)
def _clean(monkeypatch, tmp_path):
    dmt.reset_midturn()
    decision.reset_limits()
    decision.reset_v3_limits()
    path = str(tmp_path / "plugin.db")
    conn = sqlite3.connect(path, timeout=5.0)
    conn.executescript(decision._LEDGER_SCHEMA)
    conn.commit()
    conn.close()
    monkeypatch.setattr(decision, "_ledger_connect",
                        lambda db_path="": sqlite3.connect(path))
    monkeypatch.setattr("hermes_router.core.usage_ledger.estimate_cost",
                        lambda *a, **k: 0.0)
    cfg = dict(decision.DEFAULTS)
    cfg.update({"enabled": True, "midturn": "on", "backend": "jev",
                "model": "m"})
    monkeypatch.setattr(dmt, "_cfg", lambda: cfg)
    monkeypatch.setattr(decision, "_cfg", lambda: cfg)
    monkeypatch.setattr(dmt, "_arm_log", lambda *a, **k: None)
    monkeypatch.setattr(decision, "option_quality", lambda *a, **k: (True, ""))
    monkeypatch.setattr(decision, "session_context_before",
                        lambda *a, **k: "")
    monkeypatch.setattr(_pend, "peek_pending_swap", lambda s: None)
    monkeypatch.setattr(ui, "_section",
                        lambda: {"emit_inject_enabled": True,
                                 "emit_inject_max_chars": 8000})
    monkeypatch.setenv(bc.ENV_PATH, str(tmp_path / "capture.db"))
    events = []
    monkeypatch.setattr(dmt, "_log",
                        lambda sid, ev, **kw: events.append((ev, dict(kw))))
    yield events
    dmt.reset_midturn()
    decision.reset_limits()
    decision.reset_v3_limits()


def _backend(monkeypatch):
    calls = []

    def _call(envelope, cfg):
        calls.append(envelope)
        meta = {"model": "m", "endpoint": "e", "tokens_in": 10,
                "tokens_out": 5, "latency_s": 0.1}
        return (json.dumps({"choice": "opt-1", "confidence": 0.78,
                            "alternatives": []}), meta, "ok")

    monkeypatch.setattr(decision, "call_backend", _call)
    return calls


def _anchor(monkeypatch, *, ask=ASK, history=""):
    monkeypatch.setattr(decision, "session_anchor", lambda sid, **k: {
        "final_objective": ask, "rolling_task": "",
        "session_context": history})
    monkeypatch.setattr(decision, "session_last_user", lambda sid: ask)


def _ev(events, name):
    return [kw for ev, kw in events if ev == name]


# --------------------------------------------------------------------------- #


def test_envelope_ask_fork_now_fires(monkeypatch, _clean):
    """P1: the ask carries an unbounded-prose binary fork -> verdict + adv."""
    events = _clean
    _anchor(monkeypatch)
    calls = _backend(monkeypatch)
    assert decision.prose_fork_shape(ASK) == "unbounded"
    assert len(decision.extract_options(ASK)) == 2
    dmt.on_terminal_output(SID, "terminal", "build ok, 3 files changed")
    assert _ev(events, "midturn_fork_source"), events
    assert not [e for e in _ev(events, "midturn_suppressed")
                if e.get("reason") in ("no_options", "no_declared_structure")]
    assert len(calls) == 1, calls
    assert _ev(events, "midturn_verdict"), events
    pend = dmt.flush(SID)
    assert pend and "DECISION.GOAL" in pend[0], pend
    print("M01B33_P1", len(calls), len(pend), len(pend[0]))


def test_delta_unbounded_prose_still_suppressed(monkeypatch, _clean):
    """P2: the DELTA prose path stays closed (no widening of the bound)."""
    events = _clean
    _anchor(monkeypatch, ask="rename the helper and run the tests", history="")
    calls = _backend(monkeypatch)
    tool_text = ("Is it better to patch gateway.py or restart the container? "
                 "The log says the reload dropped.")
    assert decision.prose_fork_shape(tool_text) == "unbounded"
    dmt.on_terminal_output(SID, "terminal", tool_text)
    sup = _ev(events, "midturn_suppressed")
    assert [s for s in sup if s.get("shape") == "unbounded_prose"], sup
    assert calls == [], calls
    print("M01B33_P2", [s.get("reason") for s in sup])


def test_envelope_sourced_set_bypasses_declared_gate(monkeypatch, _clean):
    """P3: a history-sourced set (not ask-shaped) no longer dies as
    no_declared_structure."""
    events = _clean
    _anchor(monkeypatch, ask="", history=HISTORY)
    calls = _backend(monkeypatch)
    assert len(decision.extract_options(HISTORY)) >= 2
    assert decision.has_declared_fork_structure(HISTORY) is False
    dmt.on_terminal_output(SID, "terminal", "3 files changed")
    srcs = _ev(events, "midturn_fork_source")
    assert srcs and srcs[0].get("source") in ("sctx", "history"), srcs
    assert not [e for e in _ev(events, "midturn_suppressed")
                if e.get("reason") == "no_declared_structure"]
    assert len(calls) == 1, calls
    print("M01B33_P3", srcs[0].get("source"), len(calls))


def test_midturn_seam_injects_decision_block(monkeypatch, _clean):
    """P4: the staged midturn advisory is injected on the next llm_execution:
    lane block row (seam=llm_execution, trigger=midturn) with emit_parity
    equal=1 in the same turn_id + call_ordinal."""
    events = _clean
    _anchor(monkeypatch)
    _backend(monkeypatch)
    rows = []
    monkeypatch.setattr(plugin, "_log_route",
                        lambda phase, event_detail="", **kw: rows.append(
                            (phase, event_detail, dict(kw))), raising=False)
    monkeypatch.setattr(pr, "_turn_id", lambda s: 3)
    monkeypatch.setattr(pr, "note_lane_material",
                        pr.note_lane_material)
    dmt.on_terminal_output(SID, "terminal", "build ok, 3 files changed")
    assert _ev(events, "midturn_verdict")

    seen = {}

    def _next(req):
        seen["msgs"] = [dict(m) for m in req.get("messages") or []]
        return "RESULT"

    out = plugin.on_llm_execution(
        request={"messages": [{"role": "user", "content": ASK}]},
        next_call=_next, session_id=SID)
    assert out == "RESULT"
    schema = [kw for _p, ev, kw in rows if ev == "lane_block_schema"]
    got = [r for r in schema if r.get("trigger") == "midturn"]
    assert got, [(ev, kw) for _p, ev, kw in rows]
    row = got[0]
    assert row.get("seam") == "llm_execution", row
    assert row.get("ok") == 1, row
    assert row.get("turn_id") == 3, row
    assert int(row.get("call_ordinal") or 0) >= 1, row
    parity = [kw for _p, ev, kw in rows if ev == "emit_parity"
              and kw.get("lane") in ("decision", "midturn")]
    assert parity and parity[0].get("equal") == 1, parity
    assert parity[0]["inject_sha"] == row["sha8"]
    assert parity[0]["turn_id"] == row["turn_id"]
    carrier = "\n".join(str(m.get("content") or "")
                        for m in seen.get("msgs") or [])
    assert ("\u25c7lane:decision:%s" % row["sha8"]) in carrier or \
           ("\u25c7lane:midturn:%s" % row["sha8"]) in carrier, carrier[-400:]
    assert "DECISION.GOAL" in carrier and "DECISION.CHOICE" in carrier
    cap = [g for g in bc.rows(SID) if g.get("sha8") == row["sha8"]]
    assert cap, bc.rows(SID)
    print("M01B33_P4", row.get("lane"), row.get("seam"), row.get("trigger"),
          row.get("turn_id"), row.get("call_ordinal"), row["sha8"],
          parity[0]["equal"])

from hermes_router.pipeline.route import pending as _pend  # noqa: E402,F401  M04-07D patch redirect
