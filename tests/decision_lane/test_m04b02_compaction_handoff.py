"""M04B-02 (owner ask 2026-12-31): a CONTEXT COMPACTION handoff is not an ask.

The handoff arrives WITH role='user' (the host wraps the summary in a user-role
message), so a role check alone cannot catch it: the decision lane read the
handoff prose as the user ask and derived options from it (orchestrator
v6.35.3, block_capture sha8 3dc0e560/44bfc9c5/16e74758/6f5f7422/81d02dc8/2e0afb08).

The fix matches the handoff SHAPE (`_compaction_handoff`) and skips it at every
ask-reading site: session_last_user, session_anchor, the consult entry
(handle_decision_v3), the turn sweep and the request-surface reader
(_extract_last_user_message).
"""
from __future__ import annotations

import sqlite3

import pytest

from hermes_router import decision as d
from hermes_router import decision_midturn as dmt

ask = "Fix the retry ladder in route_gate.py and run the suite"
HANDOFF = (
    "[CONTEXT COMPACTION — REFERENCE ONLY] Earlier turns were compacted into "
    "this summary. [System note: A new message has arrived. IGNORE those "
    "pending results. Address the user's NEW message below FIRST.]\n"
    "## Historical Task Snapshot\n"
    "owner: coder=build\nunit: M04B-02 — decision-lane FORK NOTE reads a "
    "CONTEXT COMPACTION handoff as the user ask\n"
)

SCHEMA = ("CREATE TABLE messages (id INTEGER PRIMARY KEY, session_id TEXT,"
          " role TEXT, content TEXT, tool_calls TEXT, tool_name TEXT,"
          " timestamp REAL, platform_message_id TEXT);")


def _db(tmp_path, rows):
    p = str(tmp_path / "state.db")
    c = sqlite3.connect(p)
    c.executescript(SCHEMA)
    for i, (role, content, ts) in enumerate(rows, start=1):
        c.execute("INSERT INTO messages (session_id,role,content,timestamp"
                  " ,platform_message_id) VALUES (?,?,?,?,?)",
                  ("s1", role, content, ts, None))
    c.commit()
    c.close()
    return p


def test_session_last_user_skips_compaction_handoff(tmp_path):
    p = _db(tmp_path, [("user", ask, 1.0), ("user", HANDOFF, 2.0)])
    assert d.session_last_user("s1", db_path=p) == ask


def test_session_last_user_still_reads_a_real_ask(tmp_path):
    p = _db(tmp_path, [("user", ask, 1.0)])
    assert d.session_last_user("s1", db_path=p) == ask


def test_session_anchor_never_takes_the_handoff_as_goal_or_task(tmp_path):
    p = _db(tmp_path, [("user", ask, 1.0), ("user", HANDOFF, 2.0)])
    anchor = d.session_anchor("s1", db_path=p)
    assert anchor["final_objective"] == ask
    assert anchor["rolling_task"] == ask
    assert "CONTEXT COMPACTION" not in anchor["session_context"]


def test_handle_decision_v3_suppresses_compaction_handoff():
    events = []

    def _log_route(event, **kw):
        events.append((event, kw))

    cfg = {"level": 2, "enabled": True, "mode": "shadow"}
    d.handle_decision_v3(session_id="s1", task_id="t1", task_text=HANDOFF,
                         cfg=cfg, log_route=_log_route)
    assert any(ev == "decision_suppressed"
               and kw.get("reason") == "compaction_handoff"
               for ev, kw in events), events


def test_sweep_turn_start_skips_compaction_handoff(monkeypatch):
    events = []

    def _log(session_id, event, **fields):
        events.append((event, fields))

    monkeypatch.setattr(dmt, "_log", _log)
    monkeypatch.setattr(dmt, "_mode", lambda cfg=None: "on")
    dmt.reset_midturn()
    dmt.sweep_turn_start("s1", {"messages": [{"role": "user",
                                              "content": HANDOFF}]})
    assert any(ev == "midturn_suppressed"
               and f.get("reason") == "compaction_handoff"
               for ev, f in events), events


def test_extract_last_user_message_skips_compaction_handoff():
    from hermes_router.kernel.config import knobs

    req = {"messages": [{"role": "user", "content": ask},
                        {"role": "user", "content": HANDOFF}]}
    msg = knobs._extract_last_user_message(req)
    assert msg is not None and msg.get("content") == ask
