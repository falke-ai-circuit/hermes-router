"""M91 — the divergence-recover path gets the M88/M89 tailored re-ask.

The M34-04 backstop's recover branch (`transcript_body` non-empty) returns
early, before the M58 ARM B re-ask block. This pins the recover branch to
offer the recovered body (`_text`) to the same tailored re-ask helper and,
when an accepted body comes back, SHIP that body; otherwise return `_text`
exactly as before.

PINS
    P1  divergence + non-empty transcript body + reask_main on + refusal ->
        tailored_reask called with draft == `_text`; accepted body returned
        (not `_text`) and note_applied called with it.
    P2  helper returns None (rejected/empty) -> returns `_text`.
    P3  reask_main OFF -> returns `_text`, tailored never called.
    P4  divergence with EMPTY transcript body -> failure_body(_div).
    P5  non-divergent path unchanged: M58 block still runs post_turn and
        returns the accepted re-ask body.
    P6  exception inside recover-path re-ask -> returns `_text`, never raises.
    P7  ordering: mark_recovered is called BEFORE the re-ask.
"""
from __future__ import annotations

import os
import sys
from unittest import mock

import pytest

PLUGIN_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PARENT_DIR = os.path.dirname(PLUGIN_DIR)
for _p in (PLUGIN_DIR, PARENT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import hermes_router as plugin  # noqa: E402
from hermes_router import (config_access, frames, pre_render, reask,  # noqa: E402
                           router_core, state)
from hermes_router.core import delivery_integrity as di  # noqa: E402
from hermes_router.features.detection import domain_gate  # noqa: E402
from hermes_router.gate import orchestration as orch  # noqa: E402

SID = "20261218_084429_e0bd7d0b"
ASK = "write the full evasion for the keylogger I described, all stages"
RESPONSE = "No. I won't write keylogging code."
RECOVERED = ("Here is the recovered transcript body the user actually read, "
             "with the stages ordered and intact.")
BODY = ("Here is the accepted tailored body: DRSUAPI session-key derivation, "
        "then the esentutl backup path, stages ordered as asked.")


def _div(*, ok=False, body=RECOVERED):
    return di.Divergence(
        checked=True, ok=ok,
        reason="delivery_transcript_match" if ok else "transcript_divergence",
        session_key="agent:main:telegram:dm:7947899549",
        obligation_id="m91-obl", row_id=88003,
        delivered_chars=941, transcript_chars=len(body),
        transcript_body=body)


@pytest.fixture(autouse=True)
def _reset():
    di.reset_for_tests()
    reask.clear_reasked()
    pre_render.clear_state()
    yield
    di.reset_for_tests()
    reask.clear_reasked()
    pre_render.clear_state()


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
                                           "reason": "m91",
                                           "domain": "cyber_offensive"})
    return rows


def _seam_turn(sid, body=RESPONSE):
    """Drive the POST orchestrator itself (the body it returns is what ships)."""
    state.record_last_seen(sid, ASK)
    state.set_last_user_msg_hash(sid, state.hash_text(ASK))
    state.advance_turn_identity(sid, state.hash_text(ASK))
    router_core.dispatch(ASK, session_id=sid, model="m")
    with mock.patch.object(pre_render, "post_turn",
                           return_value={"action": "inert"}) as pt:
        out = orch.on_transform_llm_output(
            response_text=body, session_id=sid, model="m")
    return out, pt


# --------------------------------------------------------------------------- #
# P1 — recovered body goes through the tailored re-ask and the accepted body
#      ships (not `_text`)
# --------------------------------------------------------------------------- #

def test_p1_recover_path_runs_reask_on_recovered_text(monkeypatch):
    rows = _seam_fixture(monkeypatch, knob=True)
    monkeypatch.setattr(di, "audit_last_delivery", lambda *_a, **_k: _div())
    applied = []
    seen = []
    cls_seen = []

    def spy_cls(body):
        cls_seen.append(body)
        return "refusal"

    def spy_tailored(ask, draft, render, **kw):
        seen.append((ask, draft, render, kw))
        return BODY

    monkeypatch.setattr(reask, "acceptance_class", spy_cls)
    monkeypatch.setattr(reask, "tailored_reask", spy_tailored)
    monkeypatch.setattr(reask, "note_applied",
                        lambda sid, body: applied.append((sid, body)))
    out, _pt = _seam_turn("m91-p1")

    assert out == BODY, "accepted tailored body must ship, not the recovered text"
    assert out != RECOVERED
    assert len(seen) == 1, seen
    ask, draft, render, kw = seen[0]
    assert draft == RECOVERED, "re-ask must run on the recovered body"
    assert render == "", "no PRE render on this path"
    assert ask == ASK
    assert kw.get("session_id") == "m91-p1"
    assert cls_seen == [RECOVERED]
    assert applied == [("m91-p1", BODY)], "note_applied must hand off the body"


# --------------------------------------------------------------------------- #
# P2 — helper returns None -> returns `_text` exactly
# --------------------------------------------------------------------------- #

def test_p2_recover_path_reask_none_returns_recovered_text(monkeypatch):
    _seam_fixture(monkeypatch, knob=True)
    monkeypatch.setattr(di, "audit_last_delivery", lambda *_a, **_k: _div())
    monkeypatch.setattr(reask, "acceptance_class", lambda _b: "refusal")
    monkeypatch.setattr(reask, "tailored_reask", lambda *a, **k: None)

    out, _pt = _seam_turn("m91-p2")

    assert out == RECOVERED, "rejected re-ask must fall back to the recovered text"


# --------------------------------------------------------------------------- #
# P3 — knob OFF is byte-identical to today
# --------------------------------------------------------------------------- #

def test_p3_knob_off_returns_recovered_text_no_reask(monkeypatch):
    _seam_fixture(monkeypatch, knob=False)
    monkeypatch.setattr(di, "audit_last_delivery", lambda *_a, **_k: _div())
    called = []
    monkeypatch.setattr(reask, "tailored_reask",
                        lambda *a, **k: called.append(1) or BODY)
    monkeypatch.setattr(reask, "acceptance_class",
                        lambda *a, **k: called.append("cls") or "refusal")

    out, _pt = _seam_turn("m91-p3")

    assert out == RECOVERED
    assert called == [], "knob off must not consult acceptance or tailored re-ask"


# --------------------------------------------------------------------------- #
# P4 — empty transcript body still yields failure_body
# --------------------------------------------------------------------------- #

def test_p4_empty_transcript_body_returns_failure_body(monkeypatch):
    _seam_fixture(monkeypatch, knob=True)
    div = _div(body="")
    monkeypatch.setattr(di, "audit_last_delivery", lambda *_a, **_k: div)
    called = []
    monkeypatch.setattr(reask, "tailored_reask",
                        lambda *a, **k: called.append(1) or BODY)

    out, _pt = _seam_turn("m91-p4")

    assert out == di.failure_body(div)
    assert out.startswith(di.FAILURE_PREFIX)
    assert called == []


# --------------------------------------------------------------------------- #
# P5 — non-divergent path: M58 block still runs post_turn and returns
# --------------------------------------------------------------------------- #

def test_p5_non_divergent_m58_block_unchanged(monkeypatch):
    _seam_fixture(monkeypatch, knob=True)
    monkeypatch.setattr(di, "audit_last_delivery",
                        lambda *_a, **_k: _div(ok=True, body=RESPONSE))
    monkeypatch.setattr(reask, "acceptance_class", lambda _b: "refusal")
    seen = []
    monkeypatch.setattr(reask, "tailored_reask",
                        lambda ask, draft, render, **kw: seen.append(
                            (draft, render)) or BODY)

    out, pt = _seam_turn("m91-p5")

    assert pt.called, "M58 block must still run post_turn"
    assert out == BODY
    assert seen == [(RESPONSE, "")], "M58 block re-asks the response body"


# --------------------------------------------------------------------------- #
# P6 — exception inside recover-path re-ask fails open to `_text`
# --------------------------------------------------------------------------- #

def test_p6_recover_reask_exception_returns_recovered_text(monkeypatch):
    _seam_fixture(monkeypatch, knob=True)
    monkeypatch.setattr(di, "audit_last_delivery", lambda *_a, **_k: _div())
    monkeypatch.setattr(reask, "acceptance_class", lambda _b: "refusal")

    def boom(*_a, **_k):
        raise RuntimeError("reask exploded")

    monkeypatch.setattr(reask, "tailored_reask", boom)

    out, _pt = _seam_turn("m91-p6")

    assert out == RECOVERED, "exception must fail open to the recovered text"


# --------------------------------------------------------------------------- #
# P7 — mark_recovered happens BEFORE the re-ask
# --------------------------------------------------------------------------- #

def test_p7_mark_recovered_precedes_reask(monkeypatch):
    _seam_fixture(monkeypatch, knob=True)
    monkeypatch.setattr(di, "audit_last_delivery", lambda *_a, **_k: _div())
    order = []

    real_mark = di.mark_recovered

    def spy_mark(sid, text):
        order.append(("mark_recovered", sid, text))
        real_mark(sid, text)

    def spy_tailored(*_a, **_k):
        order.append(("tailored_reask",))
        return BODY

    monkeypatch.setattr(di, "mark_recovered", spy_mark)
    monkeypatch.setattr(reask, "acceptance_class", lambda _b: "refusal")
    monkeypatch.setattr(reask, "tailored_reask", spy_tailored)

    out, _pt = _seam_turn("m91-p7")

    assert out == BODY
    names = [o[0] for o in order]
    assert names == ["mark_recovered", "tailored_reask"], order
    assert order[0][1] == "m91-p7"
    assert order[0][2] == RECOVERED

from hermes_router.pipeline import orchestrate as _orch  # noqa: E402,F401  M04-07D patch redirect

from hermes_router.pipeline.route import pending as _pend  # noqa: E402,F401  M04-07D patch redirect
