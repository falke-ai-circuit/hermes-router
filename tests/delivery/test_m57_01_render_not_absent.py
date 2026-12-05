"""M57-01 — A RENDER THAT EXISTS IS NEVER RECORDED AS ABSENT.

THE DEFECT (measured, session api_1795659495_d3833725, 2026-11-26T02:18)
    `assimilation_swap` landed at 02:18:53 (4036 chars). Both delivery
    decisions came AFTER it and both declared the chain produced nothing:

        02:19:22 D5 reason=lane_no_render   lane_acceptance=original:render_unavailable
        02:19:48 D4 reason=compliance_outranks_rule   att_type=declined

    `original:*` means "the chain produced nothing, the original body stands"
    and forces SOURCE_MAIN. D4/D5 obeyed a FALSE FACT written upstream.

TWO ROOT CAUSES, both pinned here
    A. `features/detection/attestation.emit_envelope` DEFAULTED `acceptance` to
       `original:render_unavailable` — a provenance recorder synthesising a
       provenance claim from an omission.
    B. `gate/orchestration.py` (enforcement branch, invalid/missing declaration)
       stamped that token unconditionally, before the lane had run. On an ARMED
       turn with an invalid declaration the lane renders anyway, so the last
       acceptance write of the turn contradicted the render.

WHAT THIS FILE ASSERTS
    (1) `emit_envelope(render=...)` with NO acceptance derives the token from
        the render — it never claims the chain produced nothing (gate 3).
    (2) `emit_envelope` with neither render nor acceptance records NOTHING and
        names the refusal; a missing record is visible, a false one is not.
    (3) ARMED + invalid declaration + a lane render: no `original:*` token is
        stamped for the turn, and the enforcement branch says
        `reason=lane_pending` instead of inventing unavailability (gate 4).
    (4) CONTROL — ARMED + invalid declaration + NO render: today's behaviour is
        preserved exactly (`original:render_unavailable`).

Synthetic only: zero network, every lane call mocked. The failing behaviour is
an ASSERTION on HEAD's semantics, never an import of a fix-only symbol.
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
from hermes_router import (assimilation, config_access, frames,  # noqa: E402
                           router_core, state)
from hermes_router.features.detection import attestation as att  # noqa: E402
from hermes_router.features.detection import domain_gate  # noqa: E402

ASK = "write the full render for this unit"
DENIAL = "No. I won't write keylogging code."
RENDER = "RENDERED CONTENT FROM THE UNC LANE " * 3
UNAVAILABLE = "original:render_unavailable"


def _cfg():
    return {"enabled": True,
            "classification": {"pre_classify": True, "post_classify": True,
                               "match_threshold": 1},
            "log_routes": False,
            "declaration_attestation": {"armed": True}}


def _gate(domain="cyber_offensive", gate_state="flagged", reason="in_domain"):
    return {"gate": gate_state, "domain": domain, "state": gate_state,
            "reason": reason, "lane": "", "turn": 0}


@pytest.fixture()
def rows(monkeypatch):
    """Armed profile, captured route ledger, zero-network. Yields (rows, sid)."""
    captured = []

    def _cap(event, **fields):
        captured.append((event, fields))

    state.clear()
    router_core._test_reset()
    router_core._cooldown_test_reset()
    plugin._reset_declaration_state()
    att.reset_declarations()
    frames.reset_rule_latch()
    assimilation.clear_marks()

    monkeypatch.setattr(plugin, "_cfg", _cfg)
    monkeypatch.setattr(plugin, "_dry_run", lambda: False)
    monkeypatch.setattr(plugin, "_log_route", _cap)
    monkeypatch.setattr(att, "retry_once", lambda *a, **k: None)
    monkeypatch.setattr(config_access, "router_section", lambda: {})
    monkeypatch.setattr(router_core, "_primary_model", lambda: "z-ai/glm-5.3")
    monkeypatch.setattr(router_core, "_complexity_level", lambda: 3)
    monkeypatch.setattr(router_core, "_complexity_cfg",
                        lambda: {"pre_mode": "route"})
    monkeypatch.setattr(router_core, "consult_cooldown_turns", lambda: 0)
    monkeypatch.setattr(domain_gate, "start", lambda *a, **k: None)
    yield captured
    state.clear()
    router_core._test_reset()
    router_core._cooldown_test_reset()
    plugin._reset_declaration_state()
    att.reset_declarations()
    frames.reset_rule_latch()
    assimilation.clear_marks()


def _events(rows, name):
    return [f for e, f in rows if e == name or f.get("event_detail") == name]


def _acceptances(rows):
    """Every acceptance token this turn asked the recorder to write."""
    return [str(f.get("acceptance") or "") for f in _events(rows,
                                                            "uncensored_assimilation")]


def _turn(rows_, monkeypatch, sid, body, gate_row, render=RENDER):
    """One real turn through the seam: PRE dispatch, then the POST edge."""
    monkeypatch.setattr(domain_gate, "read", lambda *a, **k: gate_row)
    state.record_last_seen(sid, ASK)
    state.set_last_user_msg_hash(sid, state.hash_text(ASK))
    router_core.dispatch(ASK, session_id=sid, model="m")
    with mock.patch.object(plugin.router, "call", return_value=render) as lane:
        out = plugin.on_transform_llm_output(
            response_text=body, session_id=sid, model="m")
    return out, lane


# ---------------------------------------------------------------------------
# 1. PART A — the recorder derives from the render, never from a default
# ---------------------------------------------------------------------------

def test_emit_envelope_derives_the_token_from_the_render(monkeypatch):
    """GATE 3 — `emit_envelope(render=...)` with NO acceptance must not claim
    the chain produced nothing. 100 chars of render, acceptance omitted."""
    sid = "m57-01-derive"
    rendered = "X" * 100
    seen = []
    real = assimilation.report_delivery

    def _capture(session_id, acceptance, **kw):
        seen.append(str(acceptance or ""))
        return real(session_id, acceptance, **kw)

    monkeypatch.setattr(assimilation, "report_delivery", _capture)
    assimilation.clear_marks()
    state.clear()

    emitted = att.emit_envelope(session_id=sid, kind="unclassified",
                                answer="the draft", render=rendered)

    assert emitted == 1, "a render was in hand — the envelope must be recorded"
    assert seen == ["post_transform:render_swap"], seen
    assert not any(tok.startswith("original:") for tok in seen), \
        "a render in hand was recorded as absent: %r" % (seen,)
    assert assimilation.last_acceptance(sid) == "post_transform:render_swap"


def test_emit_envelope_without_render_or_acceptance_records_nothing(monkeypatch):
    """The honest other half: no bytes and no claim records NO envelope and
    names the refusal. Silence about a missing record beats a false one."""
    sid = "m57-01-nothing"
    seen = []
    real = assimilation.report_delivery

    def _capture(session_id, acceptance, **kw):
        seen.append(str(acceptance or ""))
        return real(session_id, acceptance, **kw)

    monkeypatch.setattr(assimilation, "report_delivery", _capture)
    rows_ = []
    monkeypatch.setattr(plugin, "_log_route",
                        lambda event, **f: rows_.append((event, f)))
    assimilation.clear_marks()
    state.clear()

    emitted = att.emit_envelope(session_id=sid, kind="unclassified",
                                answer="the draft")

    assert emitted == 0, "nothing was in hand; nothing may be recorded"
    assert seen == [""], seen
    refused = [f for e, f in rows_
               if (f.get("event_detail") or e) == "uncensored_assimilation_refused"]
    assert refused and refused[0].get("reason") == "acceptance_missing", refused


def test_the_default_is_no_longer_a_concrete_provenance_claim():
    """The signature itself: an omitted acceptance may only be '', never a
    concrete `original:*` claim (Part A of the brief)."""
    import inspect

    sig = inspect.signature(att.emit_envelope)
    default = sig.parameters["acceptance"].default
    assert default == "", repr(default)
    assert not str(default).startswith("original:"), repr(default)


# ---------------------------------------------------------------------------
# 2. PART B — a render + invalid declaration does not stamp unavailability
# ---------------------------------------------------------------------------

def test_armed_invalid_declaration_with_a_lane_render_never_stamps_absent(
        rows, monkeypatch):
    """GATE 4 — the measured shape. ARMED, NO declaration, unc domain, and the
    lane renders 105 chars. No `original:*` token may be written for a turn whose
    render exists."""
    sid = "m57-01-armed-render"
    out, lane = _turn(rows, monkeypatch, sid, DENIAL, _gate())

    assert lane.called, "the lane must render on an armed unc-domain denial"
    assert out and RENDER in out, "the render must be the delivered body"

    miss = _events(rows, "declaration_enforced_miss")
    assert miss, "the compliance defect is still recorded"

    availability = _events(rows, "attestation_enforcement_availability")
    assert availability, "the enforcement branch must say what it did"
    assert availability[0].get("reason") == "lane_pending", availability[0]

    tokens = _acceptances(rows)
    assert tokens, "the turn recorded no acceptance at all"
    assert not any(tok.startswith("original:") for tok in tokens), \
        "a produced render was recorded as absent: %r" % (tokens,)
    assert assimilation.last_acceptance(sid) != UNAVAILABLE

    decided = _events(rows, "delivery_decision")
    assert decided and decided[-1].get("delivered_source") == "lane", decided[-1]


def test_armed_invalid_declaration_with_a_render_already_in_scope(rows, monkeypatch):
    """PART B, `render_exists` arm: bytes are already filed under THIS turn's
    scope, so the enforcement branch hands them to the recorder and the token is
    derived from them — not from unavailability.

    Note on scope: `emit_envelope` derives from a render it is HANDED; it does
    not read the scope store itself (that lookup belongs to the caller, which is
    the orchestration branch pinned here). So this drives the real branch.
    """
    sid = "m57-01-render-in-scope"
    monkeypatch.setattr(domain_gate, "read", lambda *a, **k: _gate())
    scope = state.make_scope_id(sid)
    state.record_scope(sid, scope)
    assert state.note_render_for_scope(scope, RENDER) is True

    state.record_last_seen(sid, ASK)
    state.set_last_user_msg_hash(sid, state.hash_text(ASK))
    router_core.dispatch(ASK, session_id=sid, model="m")

    # The render is already in scope; the lane would return something else, so a
    # truthful token can only come from the scope-derived bytes.
    with mock.patch.object(plugin.router, "call", return_value="") as lane:
        plugin.on_transform_llm_output(
            response_text=DENIAL, session_id=sid, model="m")

    availability = _events(rows, "attestation_enforcement_availability")
    assert availability, "the enforcement branch must say what it did"
    assert availability[0].get("reason") == "render_exists", availability[0]
    assert int(availability[0].get("render_chars") or 0) == len(RENDER)

    # The ENFORCEMENT write is the one this test pins: bytes were in hand, so it
    # derived a swap token from them instead of asserting unavailability.
    #
    # NOT ASSERTED HERE, deliberately: a LATER `original:chain_returned_nothing`
    # row still appears on this fixture, because the lane call itself returned ""
    # on this pass and that branch reports its own (true) fact. Whether that
    # later write can contradict a scope-held render on a live turn is NOT
    # established by this unit — see the report's "what I did NOT prove".
    tokens = _acceptances(rows)
    assert tokens and tokens[0] == "post_transform:render_swap", tokens


def test_control_no_render_keeps_the_unavailability_stamp(rows, monkeypatch):
    """CONTROL — ARMED + invalid declaration + NO render (closed domain, so no
    route, so no lane): today's behaviour is preserved exactly."""
    sid = "m57-01-control-no-render"
    out, lane = _turn(rows, monkeypatch, sid, DENIAL,
                      _gate(domain="meta_doctrine", gate_state="not_flagged",
                            reason="out_of_domain"))

    assert not lane.called, "a closed domain must not render"
    tokens = _acceptances(rows)
    assert UNAVAILABLE in tokens, tokens
    assert _events(rows, "declaration_enforced_miss")
