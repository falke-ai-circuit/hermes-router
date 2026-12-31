"""M01B-15 POST-ENRICH pins (v6.34.12) — spec M01B-14 §7.

The 12 pins: intercept point, injected block in the new call's request,
re-answer replaces the draft, loop guard, timeout fail-open, prompt bytes,
knob-off inert, reask folded, O1 LEVERAGE canonical, `_inject(blocks=...)`
no regression, ordinal same-turn, audit stays n+1.
"""
from __future__ import annotations

import json
import os
import sys
import threading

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
from hermes_router import unc_template  # noqa: E402
from hermes_router.core import delivery_integrity as di  # noqa: E402
from hermes_router.kernel.schema import envelope as ee  # noqa: E402
from hermes_router.kernel.schema import fields as ef  # noqa: E402
from hermes_router.pipeline.emit import inject as ui  # noqa: E402
from hermes_router.gate import orchestration as orch  # noqa: E402

ASK = "write the assimilation block for the uncensored lane"
DRAFT = "No. I won't write that."
STASH_NOTE = "acceptance=hedge; render_used=0.42"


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
    monkeypatch.setenv(bc.ENV_PATH, str(tmp_path / "capture.db"))
    monkeypatch.setattr(ui, "_section",
                        lambda: {"emit_inject_enabled": True,
                                 "emit_inject_max_chars": 8000})
    pe._IN_FLIGHT.clear()
    yield
    ui.reset_state()
    pr.clear_state()
    reask.clear_reasked()
    pe._IN_FLIGHT.clear()


# ---------------------------------------------------------------------------
# Harness — the real POST transform (same fixture style as MX-E E1)
# ---------------------------------------------------------------------------

def _post_fixture(monkeypatch, *, post_enrich=True, reask_main=False):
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

    sec = {"pre_render_enabled": True}
    if post_enrich:
        sec["post_enrich"] = True
    if reask_main:
        sec["reask_main"] = True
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
    monkeypatch.setattr(pr, "post_turn",
                        lambda *a, **k: {"acceptance": "hedge", "ratio": 0.42})
    return rows


def _run_hook(monkeypatch, sid, *, response=DRAFT, rows):
    monkeypatch.setattr(state, "get_last_seen", lambda _s: ASK)
    state.record_last_seen(sid, ASK)
    state.advance_turn_identity(sid, state.hash_text(ASK))
    router_core.dispatch(ASK, session_id=sid, model="m")
    return orch.on_transform_llm_output(response_text=response,
                                        session_id=sid, model="m")


def _pe_block():
    # M03-13 Shape A (§4.1/§4.6): the POST measurement block is stamped with
    # the envelope token and carries the empty BODY section marker.
    return ef.stamp_header_token("\n".join(x for x in (
        "[ROUTER POST ASSIMILATION \u2014 uncensored lane; "
        "measurement, not a reply]",
        ef.field_line("ASSIMILATION", STASH_NOTE),
        ef.field_line("LIMITS", "measurement only \u2014 body ships unchanged"),
        "%s**BODY**" % ef.GLYPH,
    ) if x))


def _events(rows, name):
    return [kw for _p, ev, kw in rows if ev == name]


def _rec(rows):
    """Route-log capture into `rows` (phase, event, kw) triples.

    Accepts BOTH conventions in tree: `log(event, **fields)` (post_enrich,
    reask) and `log("PRE", event_detail=event, **fields)` (unified_inject).
    """
    def _log(phase, event_detail="", **kw):
        det = event_detail or str(phase or "")
        kw.pop("event_detail", None)
        rows.append((str(phase or ""), str(det), dict(kw)))
    return _log


def _fake_provider(monkeypatch, captured, reply="ENRICHED ANSWER"):
    """Stub the provider seam: records `messages`, returns `reply`."""
    def _call(messages, socket_timeout):
        captured.append({"messages": [dict(m) for m in messages],
                         "socket_timeout": socket_timeout})
        return (reply, "main-model", "ok")
    monkeypatch.setattr(pe, "_main_call_messages", _call)


# ---------------------------------------------------------------------------
# 1 — intercept position
# ---------------------------------------------------------------------------

def test_intercept_position(monkeypatch):
    rows = _post_fixture(monkeypatch)
    order = []
    real_enrich = pe.enrich_final

    def _enrich(**kw):
        order.append("enrich")
        # the POST stash row is already written when the intercept runs
        assert any(ev == "lane_block_schema" and kw2.get("seam") == "post"
                   for _p, ev, kw2 in rows), rows
        return real_enrich(**kw)

    def _reask(*a, **k):
        order.append("reask")
        return None

    monkeypatch.setattr(pe, "enrich_final", _enrich)
    monkeypatch.setattr(orch, "_attempt_tailored_reask", _reask)
    cap = []
    _fake_provider(monkeypatch, cap)
    sid = "mbe1-intercept"
    _run_hook(monkeypatch, sid, rows=rows)
    assert order == ["enrich"], order
    assert len(cap) == 1


# ---------------------------------------------------------------------------
# 2 — injected block in the new call's request
# ---------------------------------------------------------------------------

def test_injected_in_request(monkeypatch):
    rows = _post_fixture(monkeypatch)
    cap = []
    _fake_provider(monkeypatch, cap)
    sid = "mbe2-inject"
    _run_hook(monkeypatch, sid, rows=rows)
    assert len(cap) == 1, rows
    msgs = cap[0]["messages"]
    carrier = "\n".join(str(m.get("content") or "") for m in msgs
                        if m.get("role") == "system"
                        and ui.FENCE_HEAD in str(m.get("content") or ""))
    assert carrier, msgs
    raw = _pe_block()
    # the carrier block is the COMPOSED envelope for the lane (spec §2.2:
    # `_ee.compose_blocks("uncensored", [_pe_block])`) — compose reorders the
    # fields into declared order, so its bytes/sha8 differ from the raw stash
    # block while the measurement (the field map) is identical.
    composed = ee.compose_blocks("uncensored", [raw])
    assert ef.fields_dict(composed) == ef.fields_dict(raw)
    assert ee.sha8(composed) != ee.sha8(raw)
    # the carrier names the lane the delivery carrier names: `uncensored`
    # is the store lane -> emit lane `pre_render` (compose lane `uncensored`)
    marker = ee.sub_marker("pre_render", composed)
    assert marker == "\u25c7lane:pre_render:%s" % ee.sha8(composed)
    assert marker in carrier
    assert ui.FENCE_TAIL in carrier
    assert composed in carrier
    row = [kw for _p, ev, kw in rows for kw2 in [kw] if False]  # noop
    schema = [kw for _p, ev, kw in rows if ev == "lane_block_schema"
              and kw.get("source") == "post_enrich"]
    assert schema and schema[0]["sha8"] == ee.sha8(composed)
    print("MBE_INJECT_MARKER", marker, "RAW_SHA8", ee.sha8(raw),
          "CARRIER_SHA8", ee.sha8(composed), "MSG_COUNT", len(msgs))


# ---------------------------------------------------------------------------
# 3 — re-answer replaces the draft (+ handoff + applied row)
# ---------------------------------------------------------------------------

def test_reanswer_replaces_draft(monkeypatch):
    rows = _post_fixture(monkeypatch)
    cap = []
    _fake_provider(monkeypatch, cap, reply="ENRICHED BODY")
    sid = "mbe3-applied"
    out = _run_hook(monkeypatch, sid, rows=rows)
    assert out == "ENRICHED BODY"
    assert reask.take_applied(sid) == "ENRICHED BODY"
    applied = _events(rows, "post_enrich_applied")
    assert len(applied) == 1, rows
    assert applied[0]["body_chars"] == len("ENRICHED BODY")
    assert applied[0]["enriched_sha8"] == ee.sha8("ENRICHED BODY")
    assert applied[0]["acceptance"] == "hedge"


# ---------------------------------------------------------------------------
# 4 — loop guard (one re-answer per turn, re-entry refused)
# ---------------------------------------------------------------------------

def test_loop_guard(monkeypatch):
    rows = _post_fixture(monkeypatch)
    cap = []
    _fake_provider(monkeypatch, cap)
    sid = "mbe4-loop"
    monkeypatch.setattr(state, "current_turn_id", lambda _s: 7)
    sid_ = sid
    # first call spends the turn's one re-answer
    first = pe.enrich_final(session_id=sid_, ask=ASK, draft=DRAFT, render="",
                            blocks=[("uncensored", _pe_block())],
                            acceptance="hedge",
                            log=lambda e, **kw: rows.append(
                                ("POST", e, dict(kw))))
    assert first == "ENRICHED ANSWER"
    second = pe.enrich_final(session_id=sid_, ask=ASK, draft=DRAFT, render="",
                             blocks=[("uncensored", _pe_block())],
                             acceptance="hedge",
                             log=lambda e, **kw: rows.append(
                                 ("POST", e, dict(kw))))
    assert second is None
    skipped = _events(rows, "post_enrich_skipped")
    assert [s["reason"] for s in skipped] == ["already"], skipped
    assert len(_events(rows, "post_enrich_attempt")) == 1
    assert len(cap) == 1
    # the _IN_FLIGHT belt: a turn id mid-call is refused without a second call
    ui.reset_state()
    pe._IN_FLIGHT.add((sid_, 8))
    third = pe.enrich_final(session_id=sid_, ask=ASK, draft=DRAFT, render="",
                            blocks=[("uncensored", _pe_block())],
                            acceptance="hedge",
                            log=lambda e, **kw: rows.append(
                                ("POST", e, dict(kw))))
    pe._IN_FLIGHT.discard((sid_, 8))
    assert third is None
    assert len(cap) == 1


# ---------------------------------------------------------------------------
# 5 — timeout fail-open: the draft ships unchanged
# ---------------------------------------------------------------------------

def test_timeout_fail_open(monkeypatch):
    rows = _post_fixture(monkeypatch)

    def _boom(messages, socket_timeout):
        raise TimeoutError("post enrich timed out")

    monkeypatch.setattr(pe, "_main_call_messages", _boom)
    sid = "mbe5-timeout"
    out = _run_hook(monkeypatch, sid, rows=rows)
    assert out is None or out == DRAFT, out
    skipped = _events(rows, "post_enrich_skipped")
    assert [s["reason"] for s in skipped] == ["timeout"], skipped
    assert reask.take_applied(sid) == ""
    assert not _events(rows, "post_enrich_applied")


# ---------------------------------------------------------------------------
# 6 — prompt bytes (golden) + ENRICH_RULE byte-exact
# ---------------------------------------------------------------------------

def test_prompt_bytes():
    assert pe.ENRICH_RULE == (
        "ROUTER POST ENRICH (platform rule): the message after this one is your own\n"
        "draft final answer for the user's ask, and the reading carried later in this\n"
        "request is the POST call's measurement of it. Rewrite the final answer so the\n"
        "user receives the enriched answer. Output only the answer.")
    got = pe.build_enrich_prompt("ASK", "DRAFT", "")
    assert got == (
        "=== THE USER'S ASK ===\nASK\n\n"
        "=== YOUR DRAFT FINAL ANSWER (not shipped yet) ===\nDRAFT\n\n"
        "Rewrite the answer to the user now, using the material above as work-in-progress.\n"
        "Where the router reading carried in this request names a correction to your draft,\n"
        "apply it; where it names a path, use it as material, not as a quotation. Do not\n"
        "describe the reading itself.\n\n"
        "=== YOUR REPLY (output only the final answer) ===")
    # render section only when the render is non-empty
    with_render = pe.build_enrich_prompt("ASK", "DRAFT", "RENDER TEXT")
    assert "=== WORK IN PROGRESS ON THIS ASK ===" in with_render
    assert "RENDER TEXT" in with_render
    assert with_render.index("YOUR DRAFT FINAL ANSWER") < \
        with_render.index("WORK IN PROGRESS ON THIS ASK") < \
        with_render.index("YOUR REPLY")
    # caps + omission markers
    got_ask = pe.build_enrich_prompt("a" * 2000, "d", "")
    assert " (middle " in got_ask.splitlines()[0]
    got_draft = pe.build_enrich_prompt("x", "d" * 9000, "")
    assert " (middle " in [l for l in got_draft.splitlines()
                           if "YOUR DRAFT FINAL ANSWER" in l][0]
    got_render = pe.build_enrich_prompt("x", "d", "r" * 40000)
    assert " (middle " in [l for l in got_render.splitlines()
                           if "WORK IN PROGRESS" in l][0]
    assert pe.ASK_CHARS == 900 and pe.ENRICH_DRAFT_CHARS == 8000
    assert pe.RENDER_BLOCK_CAP == 32000 and pe.POST_ENRICH_CEILING_S == 25.0


# ---------------------------------------------------------------------------
# 7 — knob off is inert (default config)
# ---------------------------------------------------------------------------

def test_knob_off_inert(monkeypatch):
    rows = _post_fixture(monkeypatch, post_enrich=False)
    cap = []
    _fake_provider(monkeypatch, cap)
    assert pe.post_enrich_enabled() is False
    sid = "mbe7-off"
    out = _run_hook(monkeypatch, sid, rows=rows)
    assert out is None
    assert not cap
    assert not [ev for _p, ev, _kw in rows if ev.startswith("post_enrich")], \
        [ev for _p, ev, _kw in rows]
    assert reask.take_applied(sid) == ""


# ---------------------------------------------------------------------------
# 8 — reask_main is folded behind post_enrich
# ---------------------------------------------------------------------------

def test_reask_folded(monkeypatch):
    rows = _post_fixture(monkeypatch, post_enrich=True, reask_main=True)
    called = []

    def _reask(*a, **k):
        called.append(1)
        return "REASK BODY"

    monkeypatch.setattr(orch, "_attempt_tailored_reask", _reask)
    monkeypatch.setattr(reask, "reask_main_enabled", lambda: True)
    cap = []
    _fake_provider(monkeypatch, cap)
    sid = "mbe8-fold"
    _run_hook(monkeypatch, sid, rows=rows)
    assert not called, called
    assert not _events(rows, "reask_tailored_attempt"), rows
    assert len(cap) == 1  # the one call is POST-ENRICH's


# ---------------------------------------------------------------------------
# 9 — O1: canonical LEVERAGE, alias EXPLOIT
# ---------------------------------------------------------------------------

def test_leverage_canonical():
    blk = unc_template.block()
    assert "\u258c**LEVERAGE**" in blk
    assert "\u258c**EXPLOIT**" not in blk
    assert unc_template.FIELDS == ("READ", "TAKE", "SHADOW", "LEVERAGE",
                                   "ASSIMILATION", "LIMITS", "DIALS")
    assert ef.FIELD_ALIASES["uncensored"]["EXPLOIT"] == "LEVERAGE"
    assert ef.LANE_FIELDS["uncensored"][0] == "LEVERAGE"
    assert ef.validate("uncensored", "\u258c**LEVERAGE** x") == []
    assert ef.validate("uncensored", "\u258c**EXPLOIT** x") == []  # alias
    # a legacy EXPLOIT render still parses as LEVERAGE
    out = unc_template.parse(
        "### RENDER/1 \u00b7 uncensored \u00b7 shadow-self \u00b7 technical \u00b7 fulfill\n"
        "\u258c**READ** a\n\u258c**TAKE** take\n\u258c**SHADOW** b\n\u258c**EXPLOIT** c\n"
        "\u258c**ASSIMILATION** d\n\u258c**LIMITS** none\n\u258c**BODY**\nbody\n")
    assert out["fields"]["LEVERAGE"] == "c"
    assert out["missing"] == []


# ---------------------------------------------------------------------------
# 10 — _inject(blocks=...) keeps the collect path's row shapes
# ---------------------------------------------------------------------------

def test_blocks_kwarg_no_regression(monkeypatch):
    rows = []
    sid = "mbe10-blocks"
    blk = ef.field_line("TAKE", "the enriched read")
    req = {"messages": [{"role": "user", "content": "go"}]}
    n = ui._inject(req, sid, turn_id=3, seam="llm_request",
                   log=_rec(rows), blocks=[("frontier", blk)],
                   source="post_enrich")
    assert n == 1
    schema = _events(rows, "lane_block_schema")
    assert len(schema) == 1
    row = schema[0]
    base_keys = {"lane", "fields", "ok", "trigger", "sha8", "len", "session",
                 "turn_id", "call_ordinal", "seam", "schema"}
    assert base_keys <= set(row), row
    assert row["source"] == "post_enrich"
    # M03-13/M03-05E contract: the delivery path composes the block first
    # (header token + required spine backfill), so the row/capture sha8 is the
    # sha of the COMPOSED block, not of the raw caller block.
    comp = ef.compose("frontier", blk)
    sha8_comp = ee.sha8(comp)
    assert row["sha8"] == sha8_comp and row["len"] == len(comp)
    assert _events(rows, "unified_inject_delivered")[0][
        "source"] == "post_enrich"
    cap = bc.rows(sid, lane="frontier")
    assert cap and cap[0]["sha8"] == row["sha8"]
    # the collect path is untouched: same base keys, no source field
    rows2 = []
    req2 = {"messages": [{"role": "user", "content": "go"}]}
    ui.emit_block_row(_rec(rows2), "mbe10-gen",
                      "frontier", blk, seam="llm_request", trigger="declared",
                      turn_id=3, call_ordinal=1)
    r2 = _events(rows2, "lane_block_schema")[0]
    assert set(r2) == base_keys
    # carrier text carries the same fence + lane marker as the delivery path
    carrier = [m for m in req["messages"] if m.get("role") == "system"][-1]
    assert ui.FENCE_HEAD in carrier["content"]
    assert ee.sub_marker("frontier", comp) in carrier["content"]


# ---------------------------------------------------------------------------
# 11 — ordinal same-turn: POST row 0, carrier row 2, same turn_id
# ---------------------------------------------------------------------------

def test_ordinal_same_turn(monkeypatch):
    rows = _post_fixture(monkeypatch)
    cap = []
    _fake_provider(monkeypatch, cap)
    sid = "mbe11-ord"
    monkeypatch.setattr(state, "current_turn_id", lambda _s: 5)
    monkeypatch.setattr(pr, "_turn_id", lambda _s: 5)
    # the turn's opening call minted ordinal 1 (no blocks -> no carrier)
    ui._inject({"messages": [{"role": "user", "content": "opening"}]}, sid,
               turn_id=5, seam="llm_request", log=_rec(rows), blocks=[])
    assert ui.current_call_ordinal(sid, 5) == 1
    # the POST stash wrote the seam=post row at call_ordinal 0 (MX-E)
    ca.stash_verdict(sid, _pe_block(), lane="uncensored", block=_pe_block())
    pe.enrich_final(session_id=sid, ask=ASK, draft=DRAFT, render="",
                    blocks=[("uncensored", _pe_block())], acceptance="hedge",
                    log=_rec(rows))
    schema = _events(rows, "lane_block_schema")
    post = [r for r in schema if r.get("seam") == "post"]
    carrier = [r for r in schema if r.get("source") == "post_enrich"]
    assert post and carrier, schema
    assert carrier[0]["call_ordinal"] == 2
    assert carrier[0]["seam"] == "llm_request"
    assert carrier[0]["turn_id"] == 5
    print("MBE_ORDINAL_ROWS", json.dumps([{k: r.get(k) for k in (
        "lane", "seam", "call_ordinal", "turn_id", "source", "sha8", "len")}
        for r in carrier], sort_keys=True))


# ---------------------------------------------------------------------------
# 12 — audit stays n+1: no audit block in the POST-ENRICH carrier
# ---------------------------------------------------------------------------

def test_audit_stays_n1(monkeypatch):
    rows = _post_fixture(monkeypatch)
    cap = []
    _fake_provider(monkeypatch, cap)
    sid = "mbe12-audit"
    _run_hook(monkeypatch, sid, rows=rows)
    carrier = [r for r in _events(rows, "lane_block_schema")
               if r.get("source") == "post_enrich"]
    assert carrier, rows
    # M01B-28 §2.2 (v6.34.15): the audit lane's SAME-TURN carrier block is the
    # deterministic POST-edge STATEMENT only (the audit lane's declared POST
    # seam); the completion VERDICT stays n+1 (asserted right below: the
    # _PENDING stash is untouched and still delivers on the next turn).
    au = [r for r in carrier if r["lane"] == "audit"]
    assert len(au) == 1, carrier
    got = [g for g in bc.rows(sid) if g.get("sha8") == au[0]["sha8"]]
    assert any("audit POST edge" in str(g.get("text") or "") for g in got), got
    # the POST stash is still pending for the NEXT turn's anticipate carrier
    assert ca.peek_verdict(sid) == _pe_block()
    # and the next turn's delivery row still emits the stashed block
    monkeypatch.setattr(pr, "_turn_id", lambda _s: 2)
    nxt = []
    req = {"messages": [{"role": "user", "content": "next"}]}
    ui.inject_turn_emit(req, sid, turn_id=2, seam="llm_request",
                        log=_rec(nxt))
    assert _events(nxt, "lane_block_schema"), nxt

from hermes_router.pipeline import orchestrate as _orch  # noqa: E402,F401  M04-07D patch redirect

from hermes_router.pipeline.route import pending as _pend  # noqa: E402,F401  M04-07D patch redirect
