"""M01B-28 row 8 pins (v6.34.15) — audit x POST emission path.

Spec /opt/data/tmp/router/M01B_EMISSION_PATHS_SPEC.md §2.4. The audit lane
declares seams=("POST","PRE") (lanes/builtins.py:138); nothing composed or
noted a block at the POST seam in the armed path (arm B returns before the
completion gate). `audit_verdict_block("", "post_edge", facts=...)` builds a
deterministic edge statement; `emit_post_edge_row` writes the seam=post row
and capture; arm B appends ("audit", blk) to the POST-ENRICH carrier blocks.

Pins (6):
  test_audit_post_edge_block_schema   validates on audit, TAKE+LIMITS only
  test_audit_post_row_emitted         seam=post trigger=post ordinal 0 ok=1
                                      + block_capture row for the sha8
  test_audit_post_in_enrich_carrier   ◇lane:audit:<sha8> in the enrich
                                      carrier; delivered; parity equal=1
  test_audit_post_no_pending_stash    _PENDING untouched by the edge row
  test_audit_post_no_blocks_no_call   no facts -> no audit block, no row,
                                      post_enrich_skipped reason=no_blocks
  test_audit_verdict_phases_unchanged post/pre goldens byte-identical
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
from hermes_router import block_capture as bc  # noqa: E402
from hermes_router import completion_audit as ca  # noqa: E402
from hermes_router import config_access  # noqa: E402
from hermes_router import frames  # noqa: E402
from hermes_router import post_enrich as pe  # noqa: E402
from hermes_router import pre_render as pr  # noqa: E402
from hermes_router import reask  # noqa: E402
from hermes_router import router_core  # noqa: E402
from hermes_router import state  # noqa: E402
from hermes_router.core import delivery_integrity as di  # noqa: E402
from hermes_router.kernel.schema import fields as ef  # noqa: E402
from hermes_router.pipeline.emit import inject as ui  # noqa: E402
from hermes_router.gate import orchestration as orch  # noqa: E402

SID = "m01b27-ap"
ASK = "write the assimilation block for the uncensored lane"
DRAFT = "No. I won't write that."


@pytest.fixture(autouse=True)
def _clean(monkeypatch, tmp_path):
    ui.reset_state()
    pr.clear_state()
    reask.clear_reasked()
    state.clear()
    router_core._test_reset()
    plugin._reset_declaration_state()
    frames.reset_rule_latch()
    di.reset_for_tests()
    ca._PENDING.clear()
    pe._IN_FLIGHT.clear()
    monkeypatch.setenv(bc.ENV_PATH, str(tmp_path / "capture.db"))
    monkeypatch.setattr(ui, "_section",
                        lambda: {"emit_inject_enabled": True,
                                 "emit_inject_max_chars": 8000})
    yield
    ui.reset_state()
    pr.clear_state()
    reask.clear_reasked()
    pe._IN_FLIGHT.clear()
    ca._PENDING.clear()


def _fixture(monkeypatch, *, acceptance="hedge", post_enrich=True,
             wm_fire=True):
    rows = []

    def _cap(phase, event_detail="", **kw):
        rows.append((str(phase or ""), str(event_detail or phase or ""),
                     dict(kw)))

    monkeypatch.setattr(plugin, "_cfg", lambda: {
        "enabled": True,
        "classification": {"pre_classify": True, "post_classify": True,
                           "match_threshold": 1},
        "log_routes": False})
    monkeypatch.setattr(plugin, "_dry_run", lambda: False)
    monkeypatch.setattr(plugin, "_log_route", _cap)
    sec = {"pre_render_enabled": True}
    if post_enrich:
        sec["post_enrich"] = True
    monkeypatch.setattr(config_access, "router_section", lambda: dict(sec))
    monkeypatch.setattr(_pend, "_primary_model", lambda: "FRONTIER")
    monkeypatch.setattr(_orch, "_complexity_level", lambda: 3)
    monkeypatch.setattr(_orch, "_complexity_cfg",
                        lambda: {"pre_mode": "route"})
    from hermes_router.features.detection import domain_gate
    monkeypatch.setattr(domain_gate, "start", lambda *a, **k: None)
    monkeypatch.setattr(domain_gate, "read",
                        lambda *_a, **_k: {"verdict": "not_flagged",
                                           "reason": "mbe",
                                           "domain": "cyber_offensive"})
    out = {"acceptance": acceptance, "ratio": 0.42} if acceptance else {}
    monkeypatch.setattr(pr, "post_turn", lambda *a, **k: dict(out))
    monkeypatch.setattr(ca, "work_mass_gate", lambda ctx=None: {
        "fire": bool(wm_fire), "tools": 3 if wm_fire else 0,
        "files": 1 if wm_fire else 0, "mutations": 1 if wm_fire else 0,
        "reworks": 0, "thr": 40, "files_thr": 5, "muts_thr": 10,
        "reason": "mass" if wm_fire else "below"})
    return rows


def _provider(monkeypatch, captured, reply="ENRICHED ANSWER"):
    def _call(messages, socket_timeout):
        captured.append([dict(m) for m in messages])
        return (reply, "main-model", "ok")
    monkeypatch.setattr(pe, "_main_call_messages", _call)


def _run(monkeypatch, sid=SID, rows=None, main_call=True):
    monkeypatch.setattr(state, "get_last_seen", lambda _s: ASK)
    state.record_last_seen(sid, ASK)
    state.advance_turn_identity(sid, state.hash_text(ASK))
    router_core.dispatch(ASK, session_id=sid, model="m")
    if main_call:
        # the turn's main call already took ordinal 1 (its llm_request seam);
        # the POST-ENRICH call is therefore ordinal 2 in a one-call turn
        ui._ordinal_for(sid, pr._turn_id(sid), "llm_request")
    return orch.on_transform_llm_output(response_text=DRAFT, session_id=sid,
                                        model="m")


def _events(rows, name):
    return [kw for _p, ev, kw in rows if ev == name]


def _edge_block(facts="POST measurement: acceptance=hedge"):
    return ui.audit_verdict_block("", "post_edge", facts=facts)


# --------------------------------------------------------------------------- #


def test_audit_post_edge_block_schema(monkeypatch):
    """TAKE + LIMITS only, validates on audit, no ASSIMILATION label."""
    monkeypatch.setattr(ca, "work_mass_gate", lambda ctx=None: {
        "fire": True, "tools": 3, "files": 1, "mutations": 1, "reworks": 0,
        "thr": 40, "files_thr": 5, "muts_thr": 10, "reason": "mass"})
    blk = _edge_block("work mass on this turn: tools=3 files=1 muts=1; "
                      "POST measurement: acceptance=hedge")
    assert blk
    flds = ef.fields_dict(blk)
    assert set(flds) == {"TAKE", "LIMITS"}, flds
    assert "ASSIMILATION" not in blk
    assert "work mass on this turn: tools=3" in flds["TAKE"]
    assert "acceptance=hedge" in flds["TAKE"]
    assert ef.validate("audit", blk) == []
    assert ui.audit_verdict_block("", "post_edge", facts="") != ""
    # the facts helper: work mass + acceptance; missing facts omitted
    f = ca.post_edge_facts({"session_id": SID}, acceptance="hedge")
    assert "work mass on this turn: tools=3" in f and "acceptance=hedge" in f
    print("M01B28_AP1", sorted(flds), f)


def test_audit_post_row_emitted(monkeypatch):
    """arm B: lane=audit seam=post trigger=post call_ordinal=0 ok=1."""
    rows = _fixture(monkeypatch)
    _provider(monkeypatch, [])
    out = _run(monkeypatch, rows=rows)
    assert out == "ENRICHED ANSWER", out
    schema = [r for r in _events(rows, "lane_block_schema")
              if r.get("lane") == "audit"]
    assert schema, [e for _p, e, _k in rows]
    row = schema[0]
    assert row.get("seam") == "post", row
    assert row.get("trigger") == "post", row
    assert row.get("call_ordinal") == 0, row
    assert row.get("ok") == 1, row
    cap = [g for g in bc.rows(SID) if g.get("sha8") == row.get("sha8")]
    assert cap, bc.rows(SID)
    print("M01B28_AP2", row.get("sha8"), row.get("seam"), row.get("trigger"),
          row.get("call_ordinal"), row.get("ok"), len(cap))


def test_audit_post_in_enrich_carrier(monkeypatch):
    """the enrich call's carrier names ◇lane:audit:<sha8>; parity equal=1."""
    rows = _fixture(monkeypatch)
    captured = []
    _provider(monkeypatch, captured)
    out = _run(monkeypatch, rows=rows)
    assert out == "ENRICHED ANSWER"
    schema = [r for r in _events(rows, "lane_block_schema")
              if r.get("lane") == "audit"]
    assert schema
    deliv = [r for r in _events(rows, "lane_block_schema")
             if r.get("lane") == "audit" and r.get("seam") == "llm_request"]
    assert deliv and deliv[0].get("call_ordinal") == 2, deliv
    sha = deliv[0]["sha8"]
    assert captured, "no enrich call captured"
    carrier = "\n".join(str(m.get("content") or "")
                        for m in captured[-1] if isinstance(m, dict))
    assert ("\u25c7lane:audit:%s" % sha) in carrier, carrier[-600:]
    parity = [p for p in _events(rows, "emit_parity")
              if p.get("lane") == "audit"]
    assert parity and parity[0].get("equal") == 1, parity
    print("M01B28_AP3", sha, deliv[0].get("call_ordinal"),
          parity[0]["equal"], parity[0]["shown_sha"])


def test_audit_post_no_pending_stash(monkeypatch):
    """the edge row never writes _PENDING (that slot is the verdict)."""
    assert ca.peek_verdict(SID) is None
    blk = _edge_block()
    ca.emit_post_edge_row(SID, blk)
    assert ca.peek_verdict(SID) is None
    assert ca.peek_pending(SID) is None
    # in arm B the pending lane remains the uncensored measurement
    rows = _fixture(monkeypatch)
    _provider(monkeypatch, [])
    _run(monkeypatch, rows=rows)
    got = ca.peek_pending(SID)
    assert got and str(got[1]) == "uncensored", got
    print("M01B28_AP4", bool(got), got[1] if got else "")


def test_audit_post_no_blocks_no_call(monkeypatch):
    """no work mass and no acceptance -> no audit block, no enrich call."""
    rows = _fixture(monkeypatch, acceptance="", wm_fire=False)
    captured = []
    _provider(monkeypatch, captured)
    _run(monkeypatch, rows=rows)
    assert [r for r in _events(rows, "lane_block_schema")
            if r.get("lane") == "audit"] == []
    skipped = _events(rows, "post_enrich_skipped")
    assert skipped and skipped[0].get("reason") == "no_blocks", skipped
    assert captured == [], captured
    print("M01B28_AP5", skipped[0].get("reason"), len(captured))


def test_audit_verdict_phases_unchanged():
    """the existing post/pre goldens are byte-identical."""
    v = "audit finding text"
    # M03-05E P3: every audit block carries the header schema token line.
    post = ui.audit_verdict_block(v, "post")
    assert post == "\n".join((
        "[EMIT-ENVELOPE/2]",
        "\u258c**TAKE** audit completion: this turn's completion audit left "
        "a finding \u2014 emitted at the POST edge for the next turn",
        "\u258c**LIMITS** post-call: no carrier on this call \u2014 the next "
        "call delivers the verdict as audit anticipate",
        "\u258c**BODY**",
        v,
    ))
    pre = ui.audit_verdict_block(v, "pre")
    assert pre == "\n".join((
        "[EMIT-ENVELOPE/2]",
        "\u258c**TAKE** audit anticipate: the prior turn's completion audit "
        "left a finding \u2014 surface it for the user's decision or fix it "
        "before the answer ships",
        "\u258c**LIMITS** pre-call: no verdict on THIS answer exists yet",
        "\u258c**BODY**",
        v,
    ))
    unc = ui.audit_verdict_block(
        "\u258c**ASSIMILATION** acceptance=hedge; render_used=0.42",
        "post", origin="uncensored")
    assert unc.splitlines()[0] == "[EMIT-ENVELOPE/2]"
    assert "uncensored POST assimilation (prior turn)" in unc
    print("M01B28_AP6", len(post), len(pre), len(unc))

from hermes_router.pipeline import orchestrate as _orch  # noqa: E402,F401  M04-07D patch redirect

from hermes_router.pipeline.route import pending as _pend  # noqa: E402,F401  M04-07D patch redirect
