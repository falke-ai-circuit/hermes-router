"""MX1 — block-text capture store for lane_block_schema rows (v6.34.7).

Pins:
  1  capture() persists (session, turn, lane, sha8, len, cap, capped, seam,
     call_ordinal, text) in its OWN store; sha8 is over the FULL block.
  2  a block longer than CAP is truncated in `text`, `len` keeps full length,
     `capped == 1`, and sha8 still matches the FULL block.
  3  the unified injector writes one capture row per delivered block, and the
     existing log rows still carry no block text (never inlined).
"""
from __future__ import annotations

import hashlib

from hermes_router import block_capture as bc
from hermes_router import pre_render as pr
from hermes_router.features.banners import unified_inject as ui

SID = "mx1-capture-test"
ASK = "what is blocking the parser fix?"
PROSE = ("Practitioner: check the config path.\n"
         "Skeptic: the shared writer is the risk.\n"
         "synthesis: write a copy before swapping.")


def test_1_capture_row_roundtrip(tmp_path):
    db = str(tmp_path / "cap.db")
    block = "▌**TAKE** do the thing\n▌**BODY**\n  some body"
    assert bc.capture(SID, 4, "frontier", block, seam="llm_request",
                      call_ordinal=2, path=db) is True
    row = bc.get(SID, 4, "frontier", bc.sha8(block), path=db)
    assert row is not None
    assert row["session"] == SID
    assert row["turn"] == 4
    assert row["lane"] == "frontier"
    assert row["sha8"] == hashlib.sha256(block.encode()).hexdigest()[:8]
    assert row["len"] == len(block)
    assert row["cap"] == bc.CAP
    assert row["capped"] == 0
    assert row["seam"] == "llm_request"
    assert row["call_ordinal"] == 2
    assert row["text"] == block
    assert bc.rows(SID, turn_id=4, lane="frontier", path=db) == [row]


def test_2_cap_truncates_text_but_sha8_is_full_block(tmp_path):
    db = str(tmp_path / "cap.db")
    block = "x" * (bc.CAP + 250)
    assert bc.capture(SID, 5, "decision", block, path=db) is True
    row = bc.get(SID, 5, "decision", bc.sha8(block), path=db)
    assert row["len"] == len(block)
    assert row["capped"] == 1
    assert len(row["text"]) == bc.CAP
    assert row["sha8"] == bc.sha8(block)
    # sha8 of the stored (truncated) bytes differs — hidden by `capped`
    assert bc.sha8(row["text"]) != row["sha8"]


def test_3_injector_captures_every_delivered_block(monkeypatch, tmp_path):
    db = str(tmp_path / "cap.db")
    monkeypatch.setenv(bc.ENV_PATH, db)
    rows = []
    monkeypatch.setattr(pr, "_turn_id", lambda sid: 11)
    pr.note_lane_material(SID + "-inj", "frontier", PROSE, trigger="orientation")
    req = {"messages": [{"role": "user", "content": ASK}]}
    n = ui.inject_turn_emit(req, SID + "-inj", turn_id=11,
                            seam="llm_request",
                            log=lambda phase, event_detail="", **kw: rows.append(
                                (phase, event_detail, dict(kw))))
    assert n == 1
    schema_rows = [r for r in rows if r[1] == "lane_block_schema"]
    assert len(schema_rows) == 1
    assert schema_rows[0][2]["lane"] == "frontier"
    cap_rows = bc.rows(SID + "-inj", path=db)
    assert len(cap_rows) == 1
    row = cap_rows[0]
    assert row["lane"] == schema_rows[0][2]["lane"]
    assert row["turn"] == schema_rows[0][2]["turn_id"]
    assert row["seam"] == "llm_request"
    assert row["capped"] == 0
    # sha8 recomputed from the stored bytes matches the row
    assert bc.sha8(row["text"]) == row["sha8"]
    # the block text was never inlined into any log row
    for _phase, _ev, fields in rows:
        assert "text" not in fields
        assert "block" not in fields
