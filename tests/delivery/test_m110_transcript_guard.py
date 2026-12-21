"""M110 — an empty transcript row must not fail a turn or withhold delivery.

THE DEFECT (measured live, conductor session 2026-12-21)
    `_turn_row()` selected the newest assistant row at/before the obligation's
    created_at. In the live session that row was an EMPTY tool-call assistant
    row (`content=''`) — the model's answer row was not in `messages` yet.
    `check_transcript_delivery` compared the delivered body against "",
    reported `transcript_divergence` (turn_failed=1), and the gate withheld
    the delivery.

CONTRACT
    A. An empty (whitespace/decoration-only after strip_decoration) transcript
       row is NOT a divergence: checked=False, ok=True,
       reason="empty_transcript_row"; no transcript_divergence log row; never
       turn_failed; never the withhold path.
    B. `_turn_row` prefers the newest NON-EMPTY assistant row in the turn
       window (timestamp <= created_at and newer than the previous obligation
       for the session_key). A previous turn's answer is never a comparison
       target; with no row in the window -> None -> no_row_for_turn.
    C. A non-empty transcript that differs from the delivered body still
       reports transcript_divergence exactly as before (M34-04/M45-19).

PINS
    1. empty assistant row at/before created_at -> checked=False,
       reason="empty_transcript_row"; no transcript_divergence log row.
    2. `_turn_row` skips a zero-length newer row and picks the non-empty row
       for the turn (same timestamp window).
    3. no non-empty assistant row <= created_at -> checked=False, reason in
       ("no_row_for_turn", "empty_transcript_row"); never turn_failed.
    4. real divergence (non-empty transcript != delivered) still checked=True,
       ok=False, reason="transcript_divergence".
    5. match case still ok=True, reason="delivery_transcript_match".
"""
from __future__ import annotations

import os
import sqlite3
import sys

import pytest

PLUGIN_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PARENT_DIR = os.path.dirname(PLUGIN_DIR)
for _p in (PLUGIN_DIR, PARENT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import hermes_router as plugin  # noqa: E402
from hermes_router.core import delivery_integrity as di  # noqa: E402

SID = "20261115_145839_d70852e8"
SESSION_KEY = "agent:main:telegram:dm:7947899549"

PREV_OBL_TS = 1000.0
ROW_TS = 1060.0
OBL_TS = 1100.0

ANSWER = "The answer row for this turn, with the real body text."
OTHER = "A different body the ledger says was delivered for this turn."
EMPTY = ""


def _db(tmp_path, rows, obligations, session_key=SESSION_KEY):
    p = tmp_path / "state.db"
    c = sqlite3.connect(str(p))
    c.execute("CREATE TABLE sessions (id TEXT PRIMARY KEY, session_key TEXT)")
    c.execute("CREATE TABLE messages (id INTEGER PRIMARY KEY, session_id TEXT,"
              " role TEXT, content TEXT, api_content TEXT, timestamp REAL)")
    c.execute("CREATE TABLE delivery_obligations (obligation_id TEXT PRIMARY KEY,"
              " session_key TEXT, content TEXT, state TEXT, created_at REAL)")
    c.execute("INSERT INTO sessions (id, session_key) VALUES (?, ?)",
              (SID, session_key))
    for rid, content, ts in rows:
        c.execute("INSERT INTO messages (id, session_id, role, content,"
                  " api_content, timestamp) VALUES (?,?,?,?,?,?)",
                  (rid, SID, "assistant", content, None, ts))
    for oid, content, created in obligations:
        c.execute("INSERT INTO delivery_obligations"
                  " (obligation_id, session_key, content, state, created_at)"
                  " VALUES (?,?,?,?,?)",
                  (oid, session_key, content, "delivered", created))
    c.commit()
    c.close()
    return str(p)


@pytest.fixture(autouse=True)
def _reset():
    di.reset_for_tests()
    yield
    di.reset_for_tests()


# --------------------------------------------------------------------------- #
# Pin 1 — an empty transcript row is NOT a divergence and logs nothing
# --------------------------------------------------------------------------- #

def test_pin1_empty_assistant_row_is_not_a_divergence(tmp_path, monkeypatch):
    db = _db(tmp_path, [(559851, EMPTY, ROW_TS)],
             [("c2582dd1", ANSWER, OBL_TS)])
    monkeypatch.setattr(di, "_db_path", lambda db_path=None: db)

    logged = []
    div = di.audit_last_delivery(
        SID, log=lambda seam, event_detail="", **kw:
        logged.append((seam, event_detail, kw)))

    assert div.checked is False
    assert div.ok is True
    assert div.reason == "empty_transcript_row"
    assert logged == [], "empty transcript row must not log transcript_divergence"
    assert div.transcript_chars == 0


def test_pin1_whitespace_only_row_is_not_a_divergence(tmp_path, monkeypatch):
    db = _db(tmp_path, [(559852, "   \n\t  ", ROW_TS)],
             [("c2582dd2", ANSWER, OBL_TS)])
    monkeypatch.setattr(di, "_db_path", lambda db_path=None: db)

    div = di.check_transcript_delivery(SID)

    assert div.checked is False
    assert div.ok is True
    assert div.reason == "empty_transcript_row"


# --------------------------------------------------------------------------- #
# Pin 2 — _turn_row skips a zero-length newer row and picks the answer row
# --------------------------------------------------------------------------- #

def test_pin2_turn_row_skips_empty_newer_row(tmp_path):
    # Older answer row still belongs to THIS turn (after the previous
    # obligation), then a newer empty tool-call row, then the obligation.
    db = _db(tmp_path,
             [(559850, ANSWER, ROW_TS),
              (559851, EMPTY, ROW_TS + 10.0)],
             [("prev-obl", "previous turn body", PREV_OBL_TS),
              ("c2582dd1", ANSWER, OBL_TS)])

    conn = sqlite3.connect(db)
    try:
        row = di._turn_row(conn, SID, OBL_TS,
                           session_key=SESSION_KEY, obligation_id="c2582dd1")
    finally:
        conn.close()

    assert row is not None
    assert row[0] == 559850, "must skip the newer zero-length row"
    assert row[1] == ANSWER


def test_pin2_turn_row_never_walks_back_to_previous_turn(tmp_path):
    # The only non-empty answer predates the previous obligation: previous
    # turn's answer is NOT a comparison target.
    db = _db(tmp_path,
             [(559700, "previous turn answer", PREV_OBL_TS - 100.0),
              (559851, EMPTY, ROW_TS)],
             [("prev-obl", "previous turn body", PREV_OBL_TS),
              ("c2582dd1", ANSWER, OBL_TS)])

    conn = sqlite3.connect(db)
    try:
        row = di._turn_row(conn, SID, OBL_TS,
                           session_key=SESSION_KEY, obligation_id="c2582dd1")
    finally:
        conn.close()

    assert row is not None
    assert row[0] == 559851, "previous turn's answer must not be selected"
    assert row[1] == EMPTY


# --------------------------------------------------------------------------- #
# Pin 3 — no non-empty row for the turn -> unchecked, never turn_failed
# --------------------------------------------------------------------------- #

def test_pin3_no_row_at_all_is_unchecked(tmp_path, monkeypatch):
    db = _db(tmp_path, [],
             [("prev-obl", "previous turn body", PREV_OBL_TS),
              ("c2582dd1", ANSWER, OBL_TS)])
    monkeypatch.setattr(di, "_db_path", lambda db_path=None: db)

    logged = []
    div = di.audit_last_delivery(
        SID, log=lambda seam, event_detail="", **kw:
        logged.append((seam, event_detail, kw)))

    assert div.checked is False
    assert div.ok is True
    assert div.reason == "no_row_for_turn"
    assert logged == []


def test_pin3_previous_turn_answer_only_is_unchecked_not_divergent(
        tmp_path, monkeypatch):
    # Live shape: previous turn's answer exists, this turn has only an empty
    # row. Must be unchecked — never a divergence, never turn_failed.
    db = _db(tmp_path,
             [(559700, "previous turn answer", PREV_OBL_TS - 100.0),
              (559851, EMPTY, ROW_TS)],
             [("prev-obl", "previous turn body", PREV_OBL_TS),
              ("c2582dd1", ANSWER, OBL_TS)])
    monkeypatch.setattr(di, "_db_path", lambda db_path=None: db)

    logged = []
    div = di.audit_last_delivery(
        SID, log=lambda seam, event_detail="", **kw:
        logged.append((seam, event_detail, kw)))

    assert div.checked is False
    assert div.ok is True
    assert div.reason in ("no_row_for_turn", "empty_transcript_row")
    assert logged == []


# --------------------------------------------------------------------------- #
# Pin 4 — the real check is not weakened
# --------------------------------------------------------------------------- #

def test_pin4_real_divergence_still_divergent(tmp_path, monkeypatch):
    db = _db(tmp_path, [(559850, ANSWER, ROW_TS)],
             [("prev-obl", "previous turn body", PREV_OBL_TS),
              ("c2582dd1", OTHER, OBL_TS)])
    monkeypatch.setattr(di, "_db_path", lambda db_path=None: db)

    logged = []
    div = di.audit_last_delivery(
        SID, log=lambda seam, event_detail="", **kw:
        logged.append((seam, event_detail, kw)))

    assert div.checked is True
    assert div.ok is False
    assert div.reason == "transcript_divergence"
    assert div.transcript_chars == len(di.strip_decoration(ANSWER))
    assert "transcript_divergence" in [e for _, e, _ in logged]
    _, _, fields = [r for r in logged if r[1] == "transcript_divergence"][0]
    assert fields.get("turn_failed") == 1


# --------------------------------------------------------------------------- #
# Pin 5 — match case unchanged
# --------------------------------------------------------------------------- #

def test_pin5_match_case_ok(tmp_path, monkeypatch):
    db = _db(tmp_path, [(559850, ANSWER, ROW_TS)],
             [("prev-obl", "previous turn body", PREV_OBL_TS),
              ("c2582dd1", ANSWER, OBL_TS)])
    monkeypatch.setattr(di, "_db_path", lambda db_path=None: db)

    div = di.check_transcript_delivery(SID)

    assert div.checked is True
    assert div.ok is True
    assert div.reason == "delivery_transcript_match"
    assert div.row_id == 559850
