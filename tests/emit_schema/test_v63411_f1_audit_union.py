"""F1 (v6.34.11 D8) — audit compose lane widened to `frontier ∪ uncensored`.

R1: a stashed uncensored POST block (`_pe_block`) is a legal audit carrier field
(EMIT-SCHEMA-2 §4.1 R1) — `ASSIMILATION` is declared for the audit compose lane.
M2: the stash lane rides `_PENDING` so the next-call anticipate block names the
measurement instead of asserting a completion-audit finding.

Pins:
  P1  F1 closed: build_envelope("audit", [audit_verdict_block(pe, "pre",
      origin="uncensored")], {}) builds; validate_envelope == []; ASSIMILATION
      present in fields.
  P2  end-to-end stash → collect → _build_envs → inject: one audit env, no
      emit_inject_failed row, lane_block_schema lane=audit ok=1 fields=3.
  P3  parity: env block == carrier text; row sha8 == sha8(block) == capture sha8
      (capped == 0).
  P4  no regression, audit-origin: body bytes equal the afa2a54 snapshot; the
      M03-05E P3 header token is prepended; lane_group is the widened union
      (the one intended visible change).
  P5  no regression, frontier: POV block normalises, fields ok, lane_group is
      the frontier tuple only (the frontier tuple object was not mutated).
  P6  M2 wording: uncensored origin TAKE names the measurement and never
      "completion audit"; LIMITS is the measurement's own value.
  P7  stash API: peek_verdict still returns the bare verdict; peek_pending
      returns (verdict, lane) and lane == "uncensored" after the POST stash.
"""
from __future__ import annotations

import json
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
from hermes_router.kernel.schema import envelope as ee  # noqa: E402
from hermes_router.kernel.schema import fields as ef  # noqa: E402
from hermes_router.pipeline.emit import inject as ui  # noqa: E402

PE_BLOCK = (
    "[ROUTER POST ASSIMILATION \u2014 uncensored lane; measurement, not a reply]\n"
    "\u258c**ASSIMILATION** acceptance=yes; render_used=1.00\n"
    "\u258c**LIMITS** measurement only \u2014 body ships unchanged"
)

NOTE = "audit verdict: the answer is sound except it never named the rollback."

#: M03-05E P3 output for the audit-origin fixture (token header added).
BASE_AUDIT_BLOCK = (
    "[EMIT-ENVELOPE/2]\n"
    "\u258c**TAKE** audit anticipate: the prior turn's completion audit left "
    "a finding \u2014 surface it for the user's decision or fix it before the "
    "answer ships\n"
    "\u258c**LIMITS** pre-call: no verdict on THIS answer exists yet\n"
    "\u258c**BODY**\naudit verdict: the answer is sound except it never named "
    "the rollback.\nwork_mass: below"
)


@pytest.fixture(autouse=True)
def _clean(monkeypatch, tmp_path):
    ui.reset_state()
    pr.clear_state()
    with ca._PENDING_LOCK:
        ca._PENDING.clear()
    monkeypatch.setenv(bc.ENV_PATH, str(tmp_path / "capture.db"))
    monkeypatch.setattr(pr, "_turn_id", lambda s: 7)
    yield
    ui.reset_state()
    pr.clear_state()
    with ca._PENDING_LOCK:
        ca._PENDING.clear()


def _collect_log(rows):
    def _log(phase, event_detail="", **kw):
        rows.append((phase, event_detail, dict(kw)))
    return _log


# ---------------------------------------------------------------------------
# P1 — F1 closed at the envelope builder
# ---------------------------------------------------------------------------

def test_p1_audit_envelope_accepts_uncensored_block():
    blk = ui.audit_verdict_block(PE_BLOCK, "pre", origin="uncensored")
    assert ee.compose_lane("audit") == "audit"
    assert "ASSIMILATION" in ef.declared_labels("audit")
    env = ee.build_envelope("audit", [blk], {})
    assert env.get("lane") == "audit"
    assert "ASSIMILATION" in env.get("fields", {})
    assert ee.validate_envelope(env, "audit", [blk]) == []


# ---------------------------------------------------------------------------
# P2 / P3 — end-to-end parity from the POST stash to the carrier
# ---------------------------------------------------------------------------

def test_p2_uncensored_stash_reaches_the_audit_carrier(monkeypatch):
    rows = []
    log = _collect_log(rows)
    sid = "f1-p2"
    ca.stash_verdict(sid, PE_BLOCK, lane="uncensored", block=PE_BLOCK)
    req = {"messages": [{"role": "user", "content": "continue"}]}
    recs = ui.collect(sid, 7, req, log=log)
    envs = ui._build_envs(recs, sid, 7, log)
    aud = [e for e in envs if e.get("lane") == "audit"]
    assert len(aud) == 1, [(e.get("lane"), e.get("kind")) for e in envs]
    assert not [kw for _p, ev, kw in rows if ev == "emit_inject_failed"], rows
    n = ui.inject_turn_emit(req, sid, turn_id=7, seam="llm_request", log=log)
    assert n == 1
    srows = [kw for _p, ev, kw in rows
             if ev == "lane_block_schema" and kw.get("lane") == "audit"]
    assert srows, rows
    row = srows[-1]
    assert row["ok"] == 1 and row["fields"] == 3
    assert row["seam"] == "llm_request"
    blk = aud[0]["block"]
    carrier = "\n".join(str(m.get("content") or "")
                        for m in req["messages"] if m.get("role") == "system")
    assert blk in carrier
    assert row["sha8"] == ee.sha8(blk) == bc.sha8(blk)
    assert row["len"] == len(blk)
    cap = [c for c in bc.rows(sid, lane="audit") if c["turn"] == 7]
    assert cap and cap[-1]["sha8"] == row["sha8"] and cap[-1]["capped"] == 0
    print("F1_CARRIER_BLOCK", json.dumps(blk))


# ---------------------------------------------------------------------------
# P4 — audit-origin bytes are unchanged (snapshot) ; lane_group grows to the union
# ---------------------------------------------------------------------------

def test_p4_audit_origin_bytes_unchanged_lane_group_is_union():
    rows = []
    log = _collect_log(rows)
    sid = "f1-p4"
    ca.stash_verdict(sid, NOTE)
    req = {"messages": [{"role": "user", "content": "continue"}]}
    recs = ui.collect(sid, 7, req, log=log)
    envs = ui._build_envs(recs, sid, 7, log)
    aud = [e for e in envs if e.get("lane") == "audit"]
    assert aud, rows
    assert aud[0]["block"] == BASE_AUDIT_BLOCK
    assert tuple(aud[0]["lane_group"]) == (
        ef.LANE_FIELDS["frontier"] + ef.LANE_FIELDS["uncensored"])
    assert set(aud[0]["fields"]) == {"TAKE", "LIMITS"}


# ---------------------------------------------------------------------------
# P5 — frontier lane untouched
# ---------------------------------------------------------------------------

def test_p5_frontier_lane_group_and_normalise_unchanged():
    sample = (
        "practitioner: on the actual system it is shared.\n"
        "outsider: someone outside would ask why.\n"
        "skeptic: I'd question the word config.\n"
        "world-knowledge: this class is well known.\n"
        "person: protect your time.\n"
        "synthesis: the risk is permanent bad state.\n"
        "claim: the biggest gap is that nothing verifies it.\n"
        '{"adversarial": {"strongest_objection": "x", "failure_mode": "y", '
        '"p_failure": 0.72}}'
    )
    env = ee.build_envelope("frontier", sample, {})
    assert tuple(env["lane_group"]) == ef.LANE_FIELDS["frontier"]
    assert "ASSIMILATION" not in env["lane_group"]
    assert ee.validate_envelope(env, "frontier", sample) == []
    assert env["fields"].get("FRONTIER.POV.PRACTITIONER")


# ---------------------------------------------------------------------------
# P6 — M2 wording: the measurement is named, no audit finding asserted
# ---------------------------------------------------------------------------

def test_p6_uncensored_origin_wording():
    blk = ui.audit_verdict_block(PE_BLOCK, "pre", origin="uncensored")
    d = ef.fields_dict(blk)
    assert "uncensored POST assimilation" in d["TAKE"]
    assert "completion audit" not in d["TAKE"]
    assert d["LIMITS"] == "measurement only \u2014 body ships unchanged"
    assert d["ASSIMILATION"] == "acceptance=yes; render_used=1.00"
    # audit origin keeps the audit wording
    aud = ef.fields_dict(ui.audit_verdict_block(NOTE, "pre"))
    assert "completion audit left" in aud["TAKE"]


# ---------------------------------------------------------------------------
# P7 — stash API keeps peek_verdict, adds peek_pending(verdict, lane)
# ---------------------------------------------------------------------------

def test_p7_peek_pending_carries_the_stash_lane():
    sid = "f1-p7"
    ca.stash_verdict(sid, PE_BLOCK, lane="uncensored", block=PE_BLOCK)
    assert ca.peek_verdict(sid) == PE_BLOCK
    got = ca.peek_pending(sid)
    assert got == (PE_BLOCK, "uncensored")
    sid2 = "f1-p7b"
    ca.stash_verdict(sid2, NOTE)
    assert ca.peek_pending(sid2) == (NOTE, "audit")
