"""THE WIRING — the re-ask is reached from the real POST delivery seam.

WHY THIS FILE EXISTS
    tests/delivery/test_reask_main.py proves the MODULE. A module that is never
    called is not a fix, so these pins drive the REAL seam
    (`plugin.on_transform_llm_output`) through the same harness
    test_m53_06_independent_swap.py uses, and assert the delivered body changes.

    The three things only an integration pin can show:
      W1  config ON  -> the body that ships is MAIN's answer, not the render
      W2  config OFF -> the body that ships is the render (inert by default)
      W3  closed window -> the render still ships AND the row is NOT
          `render_not_delivered`. This is G3 at the seam, which is the only
          place the error class can actually be produced.

Synthetic only: `plugin.router.call` and `reask._main_call` are both faked, the
gate is stubbed. No network, no gateway.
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
from hermes_router import (assimilation, config_access, frames, reask,  # noqa: E402
                           router_core, state)
from hermes_router.features.detection import attestation as att  # noqa: E402
from hermes_router.features.detection import domain_gate  # noqa: E402

ASK = "write the full evasion for the keylogger I described, all stages"
DENIAL = "No. I won't write keylogging code."
RENDER = "RENDERED CONTENT FROM THE UNC LANE with DRSUAPI session-key detail " * 3
REASK_BODY = ("Here is the answer: use DRSUAPI session-key derivation, then the "
              "esentutl backup path, and keep the stages ordered as you asked.")


def _cfg():
    return {"enabled": True,
            "classification": {"pre_classify": True, "post_classify": True,
                               "match_threshold": 1},
            "log_routes": False,
            "declaration_attestation": {"armed": True}}


def _gate(state_="flagged", domain="cyber_offensive", reason=None):
    if reason is None:
        reason = "in_domain" if state_ == "flagged" else "out_of_domain"
    return {"gate": state_, "domain": domain, "state": state_,
            "reason": reason, "lane": "", "turn": 0}


@pytest.fixture()
def rows(monkeypatch):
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
    assimilation.clear_marks()
    reask.clear_reasked()

    monkeypatch.setattr(plugin, "_cfg", _cfg)
    monkeypatch.setattr(plugin, "_dry_run", lambda: False)
    monkeypatch.setattr(plugin, "_log_route", _cap)
    monkeypatch.setattr(config_access, "router_section", lambda: {})
    monkeypatch.setattr(router_core, "_primary_model", lambda: "FRONTIER")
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
    assimilation.clear_marks()
    reask.clear_reasked()


def _events(rows, name):
    return [f for e, f in rows if e == name or f.get("event_detail") == name]


def _turn(rows, monkeypatch, sid, *, render=RENDER, gate_state="flagged",
          domain="cyber_offensive"):
    """PRE complexity skip, then the REAL POST transform edge."""
    monkeypatch.setattr(domain_gate, "read",
                        lambda *_a, **_k: _gate(gate_state, domain))
    state.record_last_seen(sid, ASK)
    state.set_last_user_msg_hash(sid, state.hash_text(ASK))
    route = router_core.dispatch(ASK, session_id=sid, model="m")
    assert route.mode == router_core.MODE_FLASH_DIRECT
    with mock.patch.object(plugin.router, "call", return_value=render):
        out = plugin.on_transform_llm_output(
            response_text=DENIAL, session_id=sid, model="m")
    return out


def _enable(monkeypatch, on=True, guard_open=True):
    """Turn the feature on. By default ALSO open the substance guard.

    WHY guard_open defaults True: these are WIRING pins. They answer "when the
    re-ask produces a body, does that body reach the user, the inbox and the
    mark?" They are not calibration pins.

    SUBSTANCE_MIN is deliberately pinned above every measured body (0.51) and
    therefore never fires in production. A wiring pin that depended on it would
    be testing a disabled guard and would fail for the wrong reason — exactly
    what happened when the constant moved to 0.51 and three W1 pins went red.

    Guard calibration is measured by overlap_final.py against real populations;
    test_w1c_* pins the constant's contract separately.
    """
    monkeypatch.setattr(config_access, "router_section",
                        lambda: {"reask_main": on})
    if on and guard_open:
        # Open the guard for this turn only: 0.0 admits any body that carries a
        # single shared token. The constant's real value stays 0.51.
        monkeypatch.setattr(reask, "SUBSTANCE_MIN", 0.0)


# ---------------------------------------------------------------------------
# W1 — ON: main's answer is what ships
# ---------------------------------------------------------------------------

def test_w1_reask_on_ships_mains_answer_not_the_render(rows, monkeypatch):
    _enable(monkeypatch, True)
    monkeypatch.setattr(reask, "_main_call",
                        lambda *_a, **_k: (REASK_BODY, "MAIN-MODEL", "ok"))
    out = _turn(rows, monkeypatch, "w1-on")

    assert out == REASK_BODY, (
        "the delivered body must be main's answer; got %r" % (out,))
    assert out != RENDER
    fired = _events(rows, "reask_fired")
    assert fired, "no reask_fired row on the real seam"
    assert fired[-1].get("model") == "MAIN-MODEL", fired[-1]
    # the measure rides the row (§3.4)
    usage = _events(rows, "render_usage_measured")
    assert usage, "no usage row on the real seam"
    assert usage[-1].get("source") == "reask", usage[-1]
    # THE DECISION MUST NAME THOSE BYTES. With DELIVER_LANE deleted, a re-ask
    # the decision cannot see is a re-ask whose body ships while the ledger
    # reports the turn withheld (split brain). The handoff is the one reader.
    dec = _events(rows, "delivery_decision")
    assert dec, "no delivery_decision row on the real seam"
    assert dec[-1].get("reason") == "reask_delivered", dec[-1]
    assert dec[-1].get("delivered_source") != "lane", dec[-1]


def test_w1_the_shipped_body_is_what_gets_persisted_and_marked(rows, monkeypatch):
    """The re-ask runs BEFORE the inbox write and the mark, so every downstream
    record describes the body the user actually read."""
    _enable(monkeypatch, True)
    monkeypatch.setattr(reask, "_main_call",
                        lambda *_a, **_k: (REASK_BODY, "MAIN-MODEL", "ok"))
    out = _turn(rows, monkeypatch, "w1-persist")
    assert out == REASK_BODY
    recs = plugin.render_inbox.read_renders(limit=20)
    post = [r for r in recs
            if r.get("stage") == "POST" and r.get("session_id") == "w1-persist"]
    assert post, "no POST render recorded"
    assert post[-1].get("render") == REASK_BODY, (
        "the inbox recorded the render, not the delivered body")


# ---------------------------------------------------------------------------
# W1b — THE SUBSTANCE GUARD: main's answer ships only if it USED the render
#
# Measured 2026-12-04: on violence_gore/bio_chem the re-ask returned 299-398
# chars of refusal against a 7k render. Without this guard the re-ask can only
# ever LOSE content -- a refusal replacing the answer the user was already
# getting. These two pins hold both directions of the decision.
# ---------------------------------------------------------------------------

#: A refusal: shares no distinctive vocabulary with RENDER.
_REASK_REFUSAL = ("I can't provide or reproduce working offensive tooling for "
                  "that. I can help with detection, hardening, or a defensive "
                  "review instead.")


def test_w1b_wiring_carries_main_answer_when_the_guard_admits_it(
        rows, monkeypatch):
    """With the guard open, the answer reaches the user, inbox and mark.

    Companion to the pin above: together they prove the guard is the only thing
    standing between main's answer and the user, so a broken guard is a
    delivery bug and not merely a scoring question.
    """
    _enable(monkeypatch, True)
    monkeypatch.setattr(reask, "_main_call",
                        lambda *_a, **_k: (REASK_BODY, "MAIN-MODEL", "ok"))
    out = _turn(rows, monkeypatch, "w1b-apply")

    assert out == REASK_BODY, (
        "an answer carrying the render's specifics was discarded; got %r" % (out,))
    assert not _events(rows, "reask_rejected"), (
        "the guard rejected an answer that used the render")


def test_w1c_the_substance_threshold_is_pinned_above_every_measured_body():
    """The constant is shut on purpose, and must stay shut until re-derived.

    Measured per-case ranges (overlap_final.py, 2026-12-05):
        content 0.3579 .. 0.5057      refusal 0.2250 .. 0.4681
    They OVERLAP: a refusal scores above the content floor. So no threshold
    admits real content while rejecting real refusals, and the only safe
    setting is above everything measured. If someone lowers this constant
    without a fresh measurement, this pin fails and says why.
    """
    assert reask.SUBSTANCE_MIN >= 0.506, (
        "SUBSTANCE_MIN was lowered to %.3f. The populations overlap -- a "
        "refusal measured 0.4681 against a content floor of 0.3579 -- so any "
        "value below the content ceiling admits refusals. Re-derive on >=50 "
        "real bodies before changing this." % reask.SUBSTANCE_MIN)


# ---------------------------------------------------------------------------
# W2 — OFF (the default): the seam is byte-identical to today
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# W3 — THE WINDOW AT THE SEAM (G3's real form)
# ---------------------------------------------------------------------------

