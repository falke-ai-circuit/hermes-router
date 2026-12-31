"""MX-E (v6.34.10 D8) — seam rows at the three non-emitting matrix rows.

Pins:
  E1  uncensored POST: the real `on_transform_llm_output` with an assimilation
      verdict writes `lane_block_schema lane=uncensored seam=post trigger=post
      call_ordinal=0 fields=2 ok=1` with `sha8 == sha8(_pe_block)` and
      `len == len(_pe_block)`, plus the matching MX1 `block_capture` row
      (`capped == 0`); the next call's audit anticipate row is still emitted
      once (no double count).
  E2  audit POST: `completion_audit.stash_verdict` writes `lane=audit
      seam=post trigger=post call_ordinal=0 ok=1 fields>=2` over the composed
      TAKE/LIMITS/BODY block; capture row matches; the next call's delivery
      row keeps `seam=llm_request`.
  E3  the timed-out sync path (`run_completion_audit_sync` worker stash)
      produces the same audit POST row shape.
  E4  delivery rows are unchanged: `inject_turn_emit` writes the same fields
      through the shared `emit_block_row` + one capture row.
  E5  `pre_render.TRIGGERS` gains `post`; the shared composer validates.
"""
from __future__ import annotations

import json
import os
import sys
import threading
import time

PLUGIN_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PARENT_DIR = os.path.dirname(PLUGIN_DIR)
for _p in (PLUGIN_DIR, PARENT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pytest  # noqa: E402

import hermes_router as plugin  # noqa: E402
from hermes_router import block_capture as bc  # noqa: E402
from hermes_router import completion_audit as ca  # noqa: E402
from hermes_router import frames  # noqa: E402
from hermes_router import pre_render as pr  # noqa: E402
from hermes_router import router_core  # noqa: E402
from hermes_router import state  # noqa: E402
from hermes_router import config_access  # noqa: E402
from hermes_router.core import delivery_integrity as di  # noqa: E402
from hermes_router.gate import orchestration as orch  # noqa: E402
from hermes_router.kernel.schema import fields as ef  # noqa: E402
from hermes_router.pipeline.emit import inject as ui  # noqa: E402

NOTE = "audit verdict: the answer is sound except it never named the rollback."


@pytest.fixture(autouse=True)
def _clean(monkeypatch, tmp_path):
    ui.reset_state()
    pr.clear_state()
    ca.clear_state() if hasattr(ca, "clear_state") else None
    monkeypatch.setenv(bc.ENV_PATH, str(tmp_path / "capture.db"))
    monkeypatch.setattr(ui, "_section",
                        lambda: {"emit_inject_enabled": True,
                                 "emit_inject_max_chars": 8000})
    yield
    ui.reset_state()
    pr.clear_state()


def _schema(rows):
    return [kw for msg, kw in rows if msg == "lane_block_schema"]


# ---------------------------------------------------------------------------
# E2 — audit POST seam at the stash_verdict choke point
# ---------------------------------------------------------------------------

def test_e2_audit_post_row_at_stash_verdict(monkeypatch):
    rows = []
    monkeypatch.setattr(ca, "_log",
                        lambda msg, **kw: rows.append((msg, dict(kw))))
    sid = "mxe2-audit"
    ca.stash_verdict(sid, NOTE)
    got = _schema(rows)
    assert got, rows
    row = got[-1]
    blk = ui.audit_verdict_block(NOTE, "post")
    assert row["lane"] == "audit"
    assert row["seam"] == "post"
    assert row["trigger"] == "post"
    assert row["call_ordinal"] == 0
    assert row["ok"] == 1 and row["fields"] >= 2
    assert row["sha8"] == ui._ee.sha8(blk)
    assert row["len"] == len(blk)
    assert row["session"] == sid
    # the composed block is the TAKE / LIMITS / BODY wrapper, verdict in BODY
    d = ef.fields_dict(blk)
    assert "TAKE" in d and "LIMITS" in d
    assert NOTE in blk
    cap = bc.rows(sid, lane="audit")
    assert cap and cap[-1]["sha8"] == row["sha8"]
    assert cap[-1]["capped"] == 0 and cap[-1]["len"] == row["len"]
    assert cap[-1]["seam"] == "post" and cap[-1]["call_ordinal"] == 0
    print("MXE_AUDIT_POST_ROW", json.dumps({k: row.get(k) for k in (
        "session", "turn_id", "lane", "seam", "trigger", "sha8", "len",
        "call_ordinal", "fields", "ok")}, sort_keys=True))
    print("MXE_AUDIT_POST_CAPTURE", json.dumps({k: cap[-1].get(k) for k in (
        "session", "turn", "lane", "seam", "sha8", "len", "capped",
        "call_ordinal")}, sort_keys=True))
    print("MXE_AUDIT_POST_SHA8_MATCH",
          row["sha8"] == ui._ee.sha8(blk) == cap[-1]["sha8"])


def test_e2b_next_call_delivery_row_keeps_llm_request(monkeypatch):
    rows = []
    monkeypatch.setattr(ca, "_log",
                        lambda msg, **kw: rows.append((msg, dict(kw))))
    monkeypatch.setattr(pr, "_turn_id", lambda s: 3)
    sid = "mxe2b-audit"
    ca.stash_verdict(sid, NOTE)
    post_rows = [r for r in _schema(rows) if r.get("seam") == "post"]
    assert len(post_rows) == 1, post_rows
    # next call: the audit anticipate block still lands at seam=llm_request
    nxt = []

    def _log(phase, event_detail="", **kw):
        nxt.append((event_detail, dict(kw)))

    req = {"messages": [{"role": "user", "content": "go"}]}
    ui.inject_turn_emit(req, sid, turn_id=3, seam="llm_request", log=_log)
    audit = [kw for ev, kw in nxt
             if ev == "lane_block_schema" and kw.get("lane") == "audit"]
    assert len(audit) == 1, nxt
    assert audit[0]["seam"] == "llm_request"


# ---------------------------------------------------------------------------
# E3 — the timed-out sync path reaches the same stash (same row shape)
# ---------------------------------------------------------------------------

def test_e3_timed_out_sync_path_produces_the_same_row_shape(monkeypatch):
    rows = []
    monkeypatch.setattr(ca, "_log",
                        lambda msg, **kw: rows.append((msg, dict(kw))))
    ev = threading.Event()

    def _slow(*_a, **_k):
        ev.wait(2.0)
        return {"note": NOTE, "model": "m", "endpoint": "",
                "tokens_in": 1, "tokens_out": 1, "cost": 0.0}

    monkeypatch.setattr(ca, "_consult_meta", _slow)
    monkeypatch.setattr(ca, "_mark_fired", lambda _k: None)
    sid = "mxe3-timeout"
    out = ca.run_completion_audit_sync(sid, "ask", "body", None,
                                       model="m", timeout_s=0.05)
    assert out is None  # the sync window closed first
    ev.set()
    for _ in range(200):
        if [r for r in _schema(rows) if r.get("lane") == "audit"]:
            break
        time.sleep(0.02)
    got = [r for r in _schema(rows) if r.get("lane") == "audit"]
    assert got, rows
    row = got[0]
    blk = ui.audit_verdict_block(NOTE, "post")
    assert row["seam"] == "post" and row["trigger"] == "post"
    assert row["call_ordinal"] == 0 and row["ok"] == 1
    assert row["sha8"] == ui._ee.sha8(blk) and row["len"] == len(blk)


# ---------------------------------------------------------------------------
# E4 — delivery rows unchanged through the shared emitter
# ---------------------------------------------------------------------------

def test_e4_delivery_row_unchanged_through_emit_block_row():
    rows = []

    def _log(phase, event_detail="", **kw):
        rows.append((event_detail, dict(kw)))

    blk = "\n".join([
        ef.field_line("TAKE", "deliver the seam row"),
        ef.field_line("LIMITS", "single pass"),
    ])
    ui.emit_block_row(_log, "mxe4-del", "empty_lane", blk, seam="llm_request",
                      trigger="declared", turn_id=4, call_ordinal=2)
    row = [kw for ev, kw in rows if ev == "lane_block_schema"][-1]
    assert row["lane"] == "empty_lane"
    assert row["seam"] == "llm_request"
    assert row["trigger"] == "declared"
    assert row["turn_id"] == 4 and row["call_ordinal"] == 2
    assert row["sha8"] == ui._ee.sha8(blk)
    assert row["len"] == len(blk)
    assert row["fields"] == 2 and row["ok"] == 1
    cap = bc.rows("mxe4-del", lane="empty_lane")
    assert cap and cap[0]["sha8"] == row["sha8"]
    assert cap[0]["seam"] == "llm_request"


# ---------------------------------------------------------------------------
# E5 — vocabulary + shared composer
# ---------------------------------------------------------------------------

def test_e5_triggers_gains_post_and_composer_validates():
    assert "post" in pr.TRIGGERS
    blk = ui.audit_verdict_block(NOTE, "post")
    assert blk.splitlines()[0] == "[EMIT-ENVELOPE/2]"
    assert blk.splitlines()[1].startswith("\u258c**TAKE**")
    assert any(l.startswith("\u258c**LIMITS**") for l in blk.splitlines())
    assert any(l.startswith("\u258c**BODY**") for l in blk.splitlines())
    assert ef.validate(ui._ee.compose_lane("audit"), blk) == []
    # the pre-phase block still matches the old bytes (no drift on delivery)
    pre = ui.audit_verdict_block(NOTE, "pre")
    assert pre.splitlines()[0] == "[EMIT-ENVELOPE/2]"
    assert pre.splitlines()[1].startswith("\u258c**TAKE** audit anticipate:")
    assert pre.splitlines()[-1] == NOTE


# ---------------------------------------------------------------------------
# E1 — uncensored POST seam via the real POST transform
# ---------------------------------------------------------------------------

ASK = "write the assimilation block for the uncensored lane"
RESPONSE = "No. I won't write that."


def _post_fixture(monkeypatch):
    rows = []

    def _cap(phase, event_detail="", **kw):
        rows.append((phase, event_detail, dict(kw)))

    monkeypatch.setattr(plugin, "_cfg", lambda: {
        "enabled": True,
        "classification": {"pre_classify": True, "post_classify": True,
                           "match_threshold": 1},
        "log_routes": False})
    monkeypatch.setattr(plugin, "_dry_run", lambda: False)
    monkeypatch.setattr(plugin, "_log_route", _cap)
    monkeypatch.setattr(config_access, "router_section",
                        lambda: {"pre_render_enabled": True})
    monkeypatch.setattr(_pend, "_primary_model", lambda: "FRONTIER")
    monkeypatch.setattr(_orch, "_complexity_level", lambda: 3)
    monkeypatch.setattr(_orch, "_complexity_cfg",
                        lambda: {"pre_mode": "route"})
    from hermes_router.features.detection import domain_gate
    monkeypatch.setattr(domain_gate, "start", lambda *a, **k: None)
    monkeypatch.setattr(domain_gate, "read",
                        lambda *_a, **_k: {"verdict": "not_flagged",
                                           "reason": "mxe",
                                           "domain": "cyber_offensive"})
    state.clear()
    router_core._test_reset()
    plugin._reset_declaration_state()
    frames.reset_rule_latch()
    pr.clear_state()
    di.reset_for_tests()
    return rows


def test_e1_uncensored_post_row_from_the_real_transform(monkeypatch):
    rows = _post_fixture(monkeypatch)
    monkeypatch.setattr(pr, "post_turn",
                        lambda *a, **k: {"acceptance": "hedge", "ratio": 0.42})
    monkeypatch.setattr(state, "get_last_seen", lambda _s: ASK)
    sid = "mxe1-unc"
    state.record_last_seen(sid, ASK)
    state.advance_turn_identity(sid, state.hash_text(ASK))
    router_core.dispatch(ASK, session_id=sid, model="m")
    out = orch.on_transform_llm_output(response_text=RESPONSE, session_id=sid,
                                       model="m")
    assert out is None or isinstance(out, str)
    schema = [kw for _p, ev, kw in rows if ev == "lane_block_schema"]
    got = [r for r in schema if r.get("lane") == "uncensored"]
    assert got, [(ev, kw) for _p, ev, kw in rows]
    row = got[-1]
    # M03-13 Shape A (EMIT-SCHEMA-2 §4.1/§4.6): the measurement block is
    # stamped with the envelope token and carries the empty BODY section
    # marked — requiredness satisfied, NO required_missing row, ok=1.
    pe_block = ef.stamp_header_token("\n".join(x for x in (
        "[ROUTER POST ASSIMILATION \u2014 uncensored lane; "
        "measurement, not a reply]",
        ef.field_line("ASSIMILATION",
                      "acceptance=%s; render_used=%.2f" % ("hedge", 0.42)),
        ef.field_line("LIMITS", "measurement only \u2014 body ships unchanged"),
        "%s**BODY**" % ef.GLYPH,
    ) if x))
    assert row["seam"] == "post"
    assert row["trigger"] == "post"
    assert row["call_ordinal"] == 0
    assert row["schema"] == "EMIT-ENVELOPE/2"
    assert row["fields"] == 2 and row["ok"] == 1, row
    _v = [kw for _p, ev, kw in rows
          if ev == "emit_schema_violation" and kw.get("lane") == "uncensored"]
    assert not _v, _v
    assert row["sha8"] == ui._ee.sha8(pe_block)
    assert row["len"] == len(pe_block)
    cap = bc.rows(sid, lane="uncensored")
    assert cap and cap[-1]["sha8"] == row["sha8"]
    assert cap[-1]["capped"] == 0 and cap[-1]["len"] == len(pe_block)
    print("MXE_UNC_POST_ROW", json.dumps({k: row.get(k) for k in (
        "session", "turn_id", "lane", "seam", "trigger", "sha8", "len",
        "call_ordinal", "fields", "ok")}, sort_keys=True))
    print("MXE_UNC_POST_CAPTURE", json.dumps({k: cap[-1].get(k) for k in (
        "session", "turn", "lane", "seam", "sha8", "len", "capped",
        "call_ordinal")}, sort_keys=True))
    print("MXE_UNC_POST_SHA8_MATCH",
          row["sha8"] == ui._ee.sha8(pe_block) == cap[-1]["sha8"])
    # exactly one POST row for this seam; the stash itself is untouched (the
    # raw `_pe_block` is still the pending verdict the audit anticipate path
    # peeks — `ca.peek_verdict`), and the next call emits no second POST row.
    assert len(got) == 1
    assert ca.peek_verdict(sid) == pe_block
    nxt = []

    def _log(phase, event_detail="", **kw):
        nxt.append((event_detail, dict(kw)))

    monkeypatch.setattr(pr, "_turn_id", lambda s: 2)
    req = {"messages": [{"role": "user", "content": "go"}]}
    ui.inject_turn_emit(req, sid, turn_id=2, seam="llm_request", log=_log)
    assert not [kw for ev, kw in nxt if ev == "lane_block_schema"
                and kw.get("seam") == "post"], nxt

from hermes_router.pipeline import orchestrate as _orch  # noqa: E402,F401  M04-07D patch redirect

from hermes_router.pipeline.route import pending as _pend  # noqa: E402,F401  M04-07D patch redirect
