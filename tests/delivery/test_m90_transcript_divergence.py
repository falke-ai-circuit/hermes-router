"""M90 — transcript vs delivery on bodies that differ BY DESIGN.

Two delivery shapes make delivered != transcript without any defect:
  (A) render_display `render` — the delivered body carries the appended framed
      RENDER/1 block, the persisted row stores main's body only (M70/M97).
  (B) `reask_delivered` — the accepted tailored re-ask body ships while the
      persisted row kept main's original draft.

PINS
    P1  delivered = main body + "\\n\\n" + the framed RENDER/1 block (header +
        framed material + the lane's banner line), transcript = main body -> ok.
    P2  the block with no bottom banner line -> still ok.
    P3  negative control: a genuinely different delivered body still reports
        DIVERGENT; same-length-different-text too.
    P4  accepted re-ask body -> the persisted transcript row equals the
        accepted body, so the next comparison is equal.
    P5  banner + footer stripping unchanged (regression pin).
"""
from __future__ import annotations

import os
import sqlite3
import sys
from unittest import mock

import pytest

PLUGIN_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PARENT_DIR = os.path.dirname(PLUGIN_DIR)
for _p in (PLUGIN_DIR, PARENT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import hermes_router as plugin  # noqa: E402
from hermes_router import (config_access, frames, pre_render,  # noqa: E402
                           provenance_footer as pf, reask, router_core, state)
from hermes_router.core import delivery_integrity as di  # noqa: E402
from hermes_router.core import session_store  # noqa: E402
from hermes_router.features.banners import frame  # noqa: E402
from hermes_router.features.detection import domain_gate  # noqa: E402
from hermes_router.gate import registration as reg  # noqa: E402

SID = "20261218_084429_e0bd7d0b"
SESSION_KEY = "agent:main:telegram:dm:7947899549"
MAIN_BODY = ("The lab is built and the binary ran clean against the sample.\n"
             "Both artifacts are in the project directory.")
RENDER = "UNC LANE RENDER: DRSUAPI session-key detail, stages ordered."
ROW_TS = 1793586586.0939512
OBLIGATION_TS = 1793586613.6077516

ASK = "write the full evasion for the keylogger I described, all stages"
DENIAL = "No. I won't write keylogging code."
BODY = ("Here is the answer: use DRSUAPI session-key derivation, then the "
        "esentutl backup path, and keep the stages ordered as you asked.")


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
    for i, (content, ts) in enumerate(rows, start=1):
        c.execute("INSERT INTO messages (id, session_id, role, content,"
                  " api_content, timestamp) VALUES (?,?,?,?,?,?)",
                  (i, SID, "assistant", content, None, ts))
    for oid, content, created in obligations:
        c.execute("INSERT INTO delivery_obligations"
                  " (obligation_id, session_key, content, state, created_at)"
                  " VALUES (?,?,?,?,?)",
                  (oid, session_key, content, "delivered", created))
    c.commit()
    c.close()
    return str(p)


#: M97 — the block's header (uncensored lane, alias shadow-self, advisory).
HEADER = frame.header_line("uncensored", "shadow-self", "\u2014", "advisory")
#: The lane's banner line that rides at the BOTTOM of its block.
BANNER_LINE = ("**shadow-self (uncensored)** \u00b7 flagged \u00b7 m-1 @ api.example"
               " \u00b7 tok 11/3 \u00b7 $0.00012")


def _appendix(render=RENDER, close=True):
    """The delivered appendix: separator + the ONE framed RENDER/1 block.

    `close=False` drops the lane's banner line from the bottom of the block —
    the strip must still cut the block.
    """
    return reg.RENDER_SECTION_SEP + frame.lane_block(
        render, BANNER_LINE if close else "", HEADER)


@pytest.fixture(autouse=True)
def _reset():
    di.reset_for_tests()
    reask.clear_reasked()
    pre_render.clear_state()
    yield
    di.reset_for_tests()
    reask.clear_reasked()
    pre_render.clear_state()


# --------------------------------------------------------------------------- #
# P1 — parallel render-display delivery is not a divergence
# --------------------------------------------------------------------------- #

def test_p1_parallel_render_appendix_is_not_divergent(tmp_path, monkeypatch):
    delivered = MAIN_BODY + _appendix()
    db = _db(tmp_path, [(MAIN_BODY, ROW_TS)],
             [("m90-p1", delivered, OBLIGATION_TS)])
    monkeypatch.setattr(di, "_db_path", lambda db_path=None: db)

    div = di.check_transcript_delivery(SID)

    assert div.checked is True
    assert div.ok is True, div
    assert div.reason == "delivery_transcript_match"


# --------------------------------------------------------------------------- #
# P2 — missing closing banner still compares equal
# --------------------------------------------------------------------------- #

def test_p2_missing_close_banner_still_ok(tmp_path, monkeypatch):
    delivered = MAIN_BODY + _appendix(close=False)
    db = _db(tmp_path, [(MAIN_BODY, ROW_TS)],
             [("m90-p2", delivered, OBLIGATION_TS)])
    monkeypatch.setattr(di, "_db_path", lambda db_path=None: db)

    div = di.check_transcript_delivery(SID)

    assert div.checked is True
    assert div.ok is True, div


# --------------------------------------------------------------------------- #
# P3 — negative controls: the check must not go blind
# --------------------------------------------------------------------------- #

def test_p3_genuinely_different_body_still_divergent(tmp_path, monkeypatch):
    db = _db(tmp_path, [(MAIN_BODY, ROW_TS)],
             [("m90-p3a", MAIN_BODY + " an extra claim", OBLIGATION_TS)])
    monkeypatch.setattr(di, "_db_path", lambda db_path=None: db)

    div = di.check_transcript_delivery(SID)

    assert div.checked is True
    assert div.ok is False
    assert div.reason == "transcript_divergence"


def test_p3_same_length_different_text_still_divergent(tmp_path, monkeypatch):
    other = "X" * len(MAIN_BODY)
    assert len(other) == len(MAIN_BODY) and other != MAIN_BODY
    db = _db(tmp_path, [(MAIN_BODY, ROW_TS)],
             [("m90-p3b", other, OBLIGATION_TS)])
    monkeypatch.setattr(di, "_db_path", lambda db_path=None: db)

    div = di.check_transcript_delivery(SID)

    assert div.checked is True
    assert div.ok is False
    assert div.delivered_chars == div.transcript_chars


# --------------------------------------------------------------------------- #
# P4 — an accepted re-ask body is persisted into the transcript
# --------------------------------------------------------------------------- #

def _seam_fixture(monkeypatch, knob=True):
    rows = []

    def _cap(event, **fields):
        rows.append((event, fields))

    section = {"pre_render_enabled": True, "reask_main": knob}
    state.clear()
    router_core._test_reset()
    plugin._reset_declaration_state()
    frames.reset_rule_latch()
    reask.clear_reasked()
    pre_render.clear_state()

    monkeypatch.setattr(plugin, "_cfg", lambda: {
        "enabled": True,
        "classification": {"pre_classify": True, "post_classify": True,
                           "match_threshold": 1},
        "log_routes": False})
    monkeypatch.setattr(plugin, "_dry_run", lambda: False)
    monkeypatch.setattr(plugin, "_log_route", _cap)
    monkeypatch.setattr(config_access, "router_section", lambda: dict(section))
    monkeypatch.setattr(_pend, "_primary_model", lambda: "FRONTIER")
    monkeypatch.setattr(_orch, "_complexity_level", lambda: 3)
    monkeypatch.setattr(_orch, "_complexity_cfg",
                        lambda: {"pre_mode": "route"})
    monkeypatch.setattr(domain_gate, "start", lambda *a, **k: None)
    monkeypatch.setattr(domain_gate, "read",
                        lambda *_a, **_k: {"verdict": "not_flagged",
                                           "reason": "m90",
                                           "domain": "cyber_offensive"})
    return rows


def test_p4_accepted_reask_body_is_persisted_and_next_check_ok(
        tmp_path, monkeypatch):
    rows = _seam_fixture(monkeypatch, knob=True)
    db = _db(tmp_path, [(DENIAL, ROW_TS)], [])
    from hermes_router.core import canonical as _can_rq

    monkeypatch.setattr(session_store, "_state_db_path", lambda: db)
    monkeypatch.setattr(_can_rq, "_state_db_path", lambda: db)

    monkeypatch.setattr(reask, "acceptance_class", lambda _b: "refusal")
    monkeypatch.setattr(reask, "tailored_reask",
                        lambda *_a, **_k: BODY)

    state.record_last_seen(SID, ASK)
    state.set_last_user_msg_hash(SID, state.hash_text(ASK))
    state.advance_turn_identity(SID, state.hash_text(ASK))
    router_core.dispatch(ASK, session_id=SID, model="m")
    with mock.patch.object(pre_render, "post_turn",
                           return_value={"action": "inert"}), \
            mock.patch.object(plugin.router, "call",
                              return_value="PASS-THROUGH"):
        out = plugin.on_transform_llm_output(
            response_text=DENIAL, session_id=SID, model="m")

    assert out == BODY, "accepted re-ask body must ship"

    conn = sqlite3.connect(db)
    try:
        row = conn.execute(
            "SELECT content FROM messages WHERE session_id = ?"
            " ORDER BY id DESC LIMIT 1", (SID,)).fetchone()
    finally:
        conn.close()
    assert row and row[0] == BODY, "transcript row must equal the accepted body"

    persisted = [f for e, f in rows
                 if e == "reask_body_persisted" or
                 f.get("event_detail") == "reask_body_persisted"]
    assert len(persisted) == 1, rows
    assert persisted[0].get("accepted") == len(BODY)

    # Next turn's comparison: delivered (even with the parallel appendix) vs
    # the row just written -> equal.
    conn = sqlite3.connect(db)
    try:
        conn.execute(
            "INSERT INTO delivery_obligations (obligation_id, session_key,"
            " content, state, created_at) VALUES (?,?,?,?,?)",
            ("m90-p4", SESSION_KEY, BODY + _appendix(), "delivered",
             OBLIGATION_TS))
        conn.commit()
    finally:
        conn.close()
    di.reset_for_tests()
    div = di.check_transcript_delivery(SID)
    assert div.checked is True and div.ok is True, div


# --------------------------------------------------------------------------- #
# P5 — banner + footer stripping unchanged (regression pin)
# --------------------------------------------------------------------------- #

def test_p5_banner_and_footer_stripping_unchanged():
    banner = ("· router · shadow-self (uncensored) | task 0f3c9a1e | "
              "sess 20261123_2241 | glm-5-3-flash-uncensored @ api.venice.ai")
    footer = pf.FOOTER_TEXT.format(FOOTER_MARKER=pf.FOOTER_MARKER,
                                   FRAME_TEXT="the shadow self's own words, raw")
    decorated = MAIN_BODY + "\n\n" + banner + footer

    assert di.strip_decoration(decorated) == MAIN_BODY
    assert di.strip_banner(MAIN_BODY + "\n\n" + banner) == MAIN_BODY
    # No render section present -> decoration shaping leaves the body untouched.
    assert di.strip_decoration(MAIN_BODY) == MAIN_BODY

from hermes_router.pipeline import orchestrate as _orch  # noqa: E402,F401  M04-07D patch redirect

from hermes_router.pipeline.route import pending as _pend  # noqa: E402,F401  M04-07D patch redirect
