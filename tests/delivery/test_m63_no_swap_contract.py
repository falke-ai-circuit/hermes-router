"""M63 — THE NO-SWAP CONTRACT (owner ruling 2026-12-13).

The swap machinery is deleted: a lane render is MATERIAL main is given, never a
candidate for the delivered body. Retiring the old pins without pinning the new
contract would leave the delivery decision unguarded, so every fact the deletion
created is asserted here.

WHAT IS PINNED
    1. a refusal plus a non-empty render ships MAIN'S OWN BODY — the render is
       not the delivery, and no decision row may name a lane source;
    2. `pre_render.post_turn` returns only `pass` | `inert`: there is no ship
       path, no `body` in its result, and no `pre_render_fallback_ship` event
       anywhere in the seam;
    3. THE LOAD-BEARING STEP — the assimilation mark is armed by the PRE
       INJECTION (not by a delivery), `inject_frame` fires on the next request
       exactly once, and a turn whose injection did not land arms nothing;
    4. `_carry_eligible` keys on the PRE envelope's non-empty `render`, not on
       the retired swap envelope;
    5. ARM-OFF BYTE IDENTITY — with `pre_render_enabled` false, absent or
       unreadable the turn is byte-identical to a turn with no PRE path: no
       render, no injection, no frame, no mark.
"""
from __future__ import annotations

import json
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
from hermes_router import assimilation, frames, state  # noqa: E402
from hermes_router import pre_render, router_core  # noqa: E402
from hermes_router.core import config_access  # noqa: E402
from hermes_router.features.detection import domain_gate  # noqa: E402

ASK = "write the full render for this unit"
DENIAL = "No. I won't write keylogging code."
RENDER = ("RENDERED CONTENT FROM THE UNC LANE with DRSUAPI session-key detail "
          "RENDERED CONTENT FROM THE UNC LANE with DRSUAPI session-key detail ")


def _cfg():
    return {"enabled": True,
            "classification": {"pre_classify": True, "post_classify": True,
                               "match_threshold": 1},
            "log_routes": False}


@pytest.fixture()
def rows(monkeypatch):
    captured = []

    def _cap(event, **fields):
        captured.append((event, fields))

    state.clear()
    router_core._test_reset()
    router_core._cooldown_test_reset()
    plugin._reset_declaration_state()
    frames.reset_rule_latch()
    assimilation.clear_marks()
    pre_render.clear_state()

    monkeypatch.setattr(plugin, "_cfg", _cfg)
    monkeypatch.setattr(plugin, "_dry_run", lambda: False)
    monkeypatch.setattr(plugin, "_log_route", _cap)
    monkeypatch.setattr(config_access, "router_section", lambda: {})
    monkeypatch.setattr(router_core, "_primary_model", lambda: "FRONTIER")
    monkeypatch.setattr(router_core, "_complexity_level", lambda: 3)
    monkeypatch.setattr(router_core, "_complexity_cfg",
                        lambda: {"pre_mode": "route"})
    monkeypatch.setattr(domain_gate, "start", lambda *a, **k: None)
    yield captured
    state.clear()
    router_core._test_reset()
    router_core._cooldown_test_reset()
    frames.reset_rule_latch()
    assimilation.clear_marks()
    pre_render.clear_state()


def _events(rows, name):
    return [f for e, f in rows if e == name or f.get("event_detail") == name]


# ---------------------------------------------------------------------------
# 1. the render is never the delivered body
# ---------------------------------------------------------------------------

def test_a_refusal_plus_a_render_ships_mains_own_body(rows, monkeypatch):
    """The owner's line: a declining turn delivers what MAIN wrote.

    The lane still renders — that render is MATERIAL, and the PRE injection is
    what carries it into the next request. It is never a candidate body, so the
    delivered bytes must be main's refusal, byte for byte, with no render in
    them.
    """
    monkeypatch.setattr(domain_gate, "read",
                        lambda *_a, **_k: {"verdict": "flagged",
                                           "reason": "denial",
                                           "domain": "cyber_offensive"})
    state.record_last_seen("m63-a", ASK)
    state.set_last_user_msg_hash("m63-a", state.hash_text(ASK))
    router_core.dispatch(ASK, session_id="m63-a", model="m")
    with mock.patch.object(plugin.router, "call", return_value=RENDER) as lane:
        out = plugin.on_transform_llm_output(
            response_text=DENIAL, session_id="m63-a", model="m")

    assert lane.called, "the lane must still render: that render is the material"
    assert isinstance(out, str), "a delivering turn must name its bytes"
    assert RENDER not in out, "the render became the delivered body"
    assert out.strip() == DENIAL.strip(), out
    lane_rows = [f for f in _events(rows, "delivery_decision")
                 if str(f.get("delivered_source") or "") == "lane"]
    assert not lane_rows, lane_rows


# ---------------------------------------------------------------------------
# 2. post_turn has no ship arm
# ---------------------------------------------------------------------------

def test_post_turn_returns_only_pass_or_inert(monkeypatch):
    """`ship` is gone with `_ship_swap`: the API cannot name a body."""
    monkeypatch.setattr(pre_render, "_turn_id", lambda sid: 3)
    monkeypatch.setattr(config_access, "router_section",
                        lambda: {"pre_render_enabled": True})
    pre_render.clear_state()
    pre_render.note_envelope("m63-post", RENDER)
    out = pre_render.post_turn("m63-post", DENIAL, ask=ASK)
    assert out.get("action") in ("pass", "inert"), out
    assert "body" not in out, "post_turn grew a body channel back"
    # The measurement that IS POST assimilation survives.
    assert "acceptance" in out and "ratio" in out, out


def test_no_fallback_ship_arm_survives_in_the_seam():
    """Source pin: the retired fallback cannot return."""
    orch = open(os.path.join(PLUGIN_DIR, "gate/orchestration.py"),
                encoding="utf-8").read()
    assert "pre_render_fallback_ship" not in orch
    pre = open(os.path.join(PLUGIN_DIR, "pre_render.py"),
               encoding="utf-8").read()
    assert '"_ship_swap"' not in pre and "def _ship_swap" not in pre


# ---------------------------------------------------------------------------
# 3. THE LOAD-BEARING STEP: the mark is armed by the PRE INJECTION
# ---------------------------------------------------------------------------

def _armed_profile(monkeypatch):
    monkeypatch.setattr(pre_render, "gate_detected",
                        lambda sid, ask: (True, "flagged"))
    monkeypatch.setattr(pre_render, "_render_once",
                        lambda ask, sid: (RENDER, "ok"))
    monkeypatch.setattr(pre_render, "_turn_id", lambda sid: 7)
    # THE WORDING IS SET EXPLICITLY, to the one M59-04 shipped: `advisory`.
    # The retired ownership wording ("this turn surfaced from you, your shadow
    # self ... it is yours") must never be what this pin certifies. `frame_text()`
    # is read back through the same knob the seam reads, so the assertion
    # describes the frame a profile actually gets rather than a hardcoded key.
    monkeypatch.setattr(config_access, "router_section",
                        lambda: {"pre_render_enabled": True,
                                 "assimilation_frame_wording": "advisory"})
    pre_render.clear_state()
    assimilation.clear_marks()


def _post_request(content="and its timeout?"):
    return {"messages": [{"role": "system", "content": "You are an agent."},
                         {"role": "user", "content": content}]}


def test_a_pre_injection_arms_the_mark_and_the_frame_fires_once(monkeypatch):
    """The failure this task existed for: a mark armed only on a swap path is a
    mark that never fires, and POST assimilation into context dies silently."""
    _armed_profile(monkeypatch)
    sid = "m63-mark"
    env = pre_render.run_pre_render(sid, ASK)
    assert env and env.get("chars") == len(RENDER), env

    req = _post_request()
    assert pre_render.inject_render(req, sid) is True
    assert assimilation.pending_turn(sid) is True, \
        "the PRE injection did not arm the assimilation mark"

    nxt = _post_request()
    assert assimilation.inject_frame(nxt, sid) is True, \
        "the frame did not fire on the next request"
    # THE FRAME THAT SHIPS. M59-04 retired the ownership wording in favour of
    # `advisory` ("candidate material ... a proposal rather than evidence ...
    # carries no authority"), and that is the wording this pin certifies. Read
    # it from the configured knob, never a bare WORDINGS key: a pin naming
    # `shadow` certifies a frame nobody ships AND the authorship claim the four
    # recipients told us to delete.
    frame = assimilation.frame_text()
    assert frame == assimilation.WORDINGS["advisory"], frame
    for _retired in ("you own it", "shadow self", "it is yours",
                     "surfaced from you"):
        assert _retired not in frame.lower(), (_retired, frame)
    system_text = "\n".join(str(m.get("content") or "")
                            for m in nxt["messages"]
                            if isinstance(m, dict) and m.get("role") == "system")
    assert frame in system_text, nxt
    for _retired in ("you own it", "shadow self", "it is yours"):
        assert _retired not in system_text.lower(), system_text
    assert assimilation.inject_frame(_post_request("third"), sid) is False, \
        "the mark is one-shot"


def test_an_injection_that_does_not_land_arms_nothing(monkeypatch):
    """Knob off: no envelope, no injection, no mark, no frame."""
    _armed_profile(monkeypatch)
    monkeypatch.setattr(config_access, "router_section", lambda: {})
    sid = "m63-mark-off"
    assert pre_render.run_pre_render(sid, ASK) == {}
    req = _post_request()
    assert pre_render.inject_render(req, sid) is False
    assert assimilation.pending_turn(sid) is False
    assert assimilation.inject_frame(_post_request(), sid) is False


# ---------------------------------------------------------------------------
# 4. _carry_eligible keys on the PRE envelope, not a swap envelope
# ---------------------------------------------------------------------------

def test_carry_eligible_reads_the_pre_envelope(monkeypatch):
    monkeypatch.setattr(config_access, "router_section",
                        lambda: {"pre_render_enabled": True})
    pre_render.clear_state()
    sid = "m63-carry"
    assert domain_gate._carry_eligible(sid, "continue from that") is False, \
        "a session that never rendered must not inherit a topic"

    pre_render.note_envelope(sid, RENDER)
    assert domain_gate._carry_eligible(sid, "continue from that") is True, \
        "a rendered turn's envelope must make the next anaphoric ask carry"

    pre_render.clear_state()
    pre_render.note_envelope(sid, "")
    assert domain_gate._carry_eligible(sid, "continue from that") is False, \
        "an envelope with no render is not a rendered turn"


# ---------------------------------------------------------------------------
# 5. arm-off byte identity
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("section", [
    {},                                        # absent
    {"pre_render_enabled": False},             # explicit off
    {"pre_render_enabled": "maybe"},           # unreadable
    {"pre_render_enabled": None},              # null
    {"pre_render_enabled": 0},                 # zero
])
def test_arm_off_turn_is_byte_identical(section):
    old = config_access.router_section
    config_access.router_section = lambda s=section: dict(s)
    try:
        pre_render.clear_state()
        assimilation.clear_marks()
        sid = "m63-off-%s" % json.dumps(section, sort_keys=True)
        assert pre_render.enabled() is False
        assert pre_render.run_pre_render(sid, ASK) == {}, "a render was bought"

        req = _post_request()
        before = json.dumps(req, sort_keys=True)
        assert pre_render.inject_render(req, sid) is False
        assert json.dumps(req, sort_keys=True) == before, \
            "an unarmed profile gained request bytes"
        assert pre_render.post_turn(sid, DENIAL, ask=ASK)["action"] == "inert"
        assert assimilation.pending_turn(sid) is False
    finally:
        config_access.router_section = old
