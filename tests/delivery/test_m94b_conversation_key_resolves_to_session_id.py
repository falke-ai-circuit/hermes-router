"""M94b — the gateway conversation key must resolve to the Hermes session id.

Measured defect (conductor router log, 2026-12-20): the decision lane fires on
the Telegram DM (`midturn_verdict` x7, session_id
`agent:main:telegram:dm:7947899549`) but `midturn_advisory_injected` is 0 for
that session — while three `api_*` sessions have injections. The reason is a
key split: `transform_terminal_output` is invoked with `task_id` = the gateway
conversation key (no `session_id`), while `llm_execution` keys on
`agent.session_id` (`20261115_145839_d70852e8`). `_bare_session_id` only
converged keys whose tail is a sid shape; the telegram key's tail is a chat
id, so the verdict was staged under a key `flush_and_scan` never reads.

M94b: `_sanitize_session_key` resolves a colon-bearing conversation key to its
session id through the profile's `gateway_routing` table.

Pins: a conversation key resolves to the session id and flushes; the cache is
bounded; an unknown key is left unchanged (fail-open); a sid-shaped tail still
wins without a DB lookup.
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

from hermes_router import decision, decision_midturn as dmt  # noqa: E402
from hermes_router.core import session_store  # noqa: E402

CONV_KEY = "agent:main:telegram:dm:7947899549"
SESSION_ID = "20261115_145839_d70852e8"
PREFIXED_API = "agent:main:api_server:dm:api_1797638928_7ea5ad35"
BARE_API = "api_1797638928_7ea5ad35"


@pytest.fixture()
def _routing_db(tmp_path, monkeypatch):
    db = tmp_path / "state.db"
    conn = sqlite3.connect(str(db))
    conn.execute("CREATE TABLE gateway_routing (scope TEXT NOT NULL DEFAULT '', "
                 "session_key TEXT NOT NULL, entry_json TEXT NOT NULL, "
                 "updated_at REAL NOT NULL, PRIMARY KEY (scope, session_key))")
    conn.execute("INSERT INTO gateway_routing VALUES (?, ?, ?, ?)",
                 ("/x/sessions", CONV_KEY,
                  json.dumps({"session_key": CONV_KEY,
                              "session_id": SESSION_ID}), 1.0))
    conn.commit()
    conn.close()
    monkeypatch.setattr(session_store, "_state_db_path", lambda: str(db))
    dmt._CONV_SID_CACHE.clear()
    yield
    dmt._CONV_SID_CACHE.clear()


def test_a_conversation_key_resolves_to_its_session_id(_routing_db):
    assert dmt._sanitize_session_key(CONV_KEY) == SESSION_ID


def test_b_unknown_conversation_key_is_left_unchanged(_routing_db):
    assert dmt._sanitize_session_key("agent:main:telegram:dm:000") == \
        "agent:main:telegram:dm:000"


def test_c_no_db_leaves_the_key_unchanged(monkeypatch):
    monkeypatch.setattr(session_store, "_state_db_path", lambda: "")
    dmt._CONV_SID_CACHE.clear()
    assert dmt._sanitize_session_key(CONV_KEY) == CONV_KEY


def test_d_verdict_staged_under_conv_key_flushes_on_the_session_id(
        _routing_db, monkeypatch):
    dmt.reset_midturn()
    cfg = dict(decision.DEFAULTS)
    cfg["enabled"] = True
    monkeypatch.setattr(dmt, "_cfg", lambda: cfg)
    monkeypatch.setattr(dmt, "_mode", lambda _cfg: "on")
    try:
        with dmt._LOCK:
            dmt._state(CONV_KEY)["pending"] = ["ADV-M94B"]
        assert CONV_KEY not in dmt._RUNS
        out = dmt.flush_and_scan(SESSION_ID, {"messages": []})
        assert out == ["ADV-M94B"]
    finally:
        dmt.reset_midturn()


def test_e_sid_shaped_tail_still_converges_without_the_db(monkeypatch):
    monkeypatch.setattr(session_store, "_state_db_path", lambda: "")
    dmt._CONV_SID_CACHE.clear()
    assert dmt._sanitize_session_key(PREFIXED_API) == BARE_API
    assert dmt._sanitize_session_key(SESSION_ID) == SESSION_ID


def test_f_cache_is_bounded(_routing_db):
    dmt._CONV_SID_CACHE.clear()
    for i in range(dmt._CONV_SID_CACHE_MAX + 5):
        dmt._CONV_SID_CACHE["agent:x:%d" % i] = "s%d" % i
    assert dmt._sanitize_session_key(CONV_KEY) == SESSION_ID
    assert len(dmt._CONV_SID_CACHE) <= dmt._CONV_SID_CACHE_MAX
