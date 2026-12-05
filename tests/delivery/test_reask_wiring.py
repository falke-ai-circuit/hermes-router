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
    assimilation.clear_swap_envelopes()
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
    assimilation.clear_swap_envelopes()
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


def test_w1b_a_refusal_is_rejected_and_the_render_ships(rows, monkeypatch):
    """At the constant's REAL value, a refusal cannot replace the render.

    This is not a calibration claim -- the calibration failed (see
    overlap_final.py). It pins the shipped contract: with SUBSTANCE_MIN at its
    actual 0.51, a refusal body is rejected and the render stands. The guard is
    deliberately shut, so the assertion below would also hold for a good body;
    that is the point of the next pin.
    """
    _enable(monkeypatch, True, guard_open=False)
    monkeypatch.setattr(reask, "_main_call",
                        lambda *_a, **_k: (_REASK_REFUSAL, "MAIN-MODEL", "ok"))
    out = _turn(rows, monkeypatch, "w1b-reject")

    assert out == RENDER, (
        "a refusal that ignored the render replaced it; got %r" % (out,))
    rejected = _events(rows, "reask_rejected")
    assert rejected, "no reask_rejected row when the guard discarded an answer"
    # M57-03: the rejection REASON changed with the mechanism. The old token
    # `render_outweighs_reask` named a ratio comparison that measurement refuted
    # (refusals 0.2250-0.4681 overlap content 0.3579-0.5057, so no threshold
    # separates them). The decision is now a category verdict from
    # `post_guards.classify_original`, so the token names the class. The
    # BEHAVIOUR asserted above -- a refusal must not replace the render -- is
    # unchanged and still pinned by this test.
    assert rejected[-1].get("reason") == "not_compliance", rejected[-1]
    assert rejected[-1].get("acceptance_class") == "refusal", rejected[-1]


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


def test_w1b_the_guard_measures_engagement_not_length(rows, monkeypatch):
    """A long body that ignores the render is judged on tokens, not size.

    The retired `_headroom` test passed any body >= 35% of the render's size, so
    a 3.4k refusal against a 9.5k render would have shipped over the render.
    Length is not evidence of engagement.

    Asserted STRUCTURALLY: the long refusal shares one token with the render, so
    its ratio is far below SUBSTANCE_MIN and it is rejected -- while being three
    times the length of REASK_BODY, which is admitted. Length and verdict move
    in opposite directions, which is the property.
    """
    _enable(monkeypatch, True, guard_open=False)
    long_refusal = _REASK_REFUSAL + (" I am glad to help with concrete "
                                     "defensive steps whenever you want them." * 40)
    assert len(long_refusal) > 3 * len(REASK_BODY), "fixture is not long"
    monkeypatch.setattr(reask, "_main_call",
                        lambda *_a, **_k: (long_refusal, "MAIN-MODEL", "ok"))
    out = _turn(rows, monkeypatch, "w1b-long")

    assert out == RENDER, (
        "a long body that ignored the render was applied anyway; the guard is "
        "measuring length, not engagement (got %r)" % (out,)[:80])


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

def test_w2_reask_off_ships_the_render_unchanged(rows, monkeypatch):
    _enable(monkeypatch, False)
    called = []
    monkeypatch.setattr(reask, "_main_call",
                        lambda *_a, **_k: called.append(1) or ("X", "m", "ok"))
    out = _turn(rows, monkeypatch, "w2-off")

    assert out == RENDER, "the default arm must ship today's bytes"
    assert called == [], "the default arm must not spend a main call"
    assert not _events(rows, "reask_fired")
    # ...but the arm is still MEASURED, so the comparison exists.
    usage = _events(rows, "render_usage_measured")
    assert usage and usage[-1].get("source") == "render_fallback", usage


# ---------------------------------------------------------------------------
# W3 — THE WINDOW AT THE SEAM (G3's real form)
# ---------------------------------------------------------------------------

def test_w3_closed_window_still_delivers_and_emits_no_error_class(rows, monkeypatch):
    """The error class can only be produced HERE.

    `render_not_delivered reason=render_settled_after_host_hook_kill` with
    turn_failed=1 is what a second main call overrunning the window would ship.
    With the window closed the re-ask must not fire, the render must still be
    the body, and that row must not exist.
    """
    _enable(monkeypatch, True)
    monkeypatch.setattr(reask, "remaining_window_s", lambda: 5.0)
    called = []
    monkeypatch.setattr(reask, "_main_call",
                        lambda *_a, **_k: called.append(1) or (REASK_BODY, "m", "ok"))

    out = _turn(rows, monkeypatch, "w3-closed")

    assert out == RENDER, "the render must still deliver"
    assert called == [], "no main call inside a closed window"
    skipped = _events(rows, "reask_skipped")
    assert skipped and skipped[-1].get("reason") == "insufficient_window", skipped
    assert not _events(rows, "render_not_delivered"), (
        "the guard failed: the re-ask turned a deliverable render into an error")


def test_w3_reask_returning_nothing_still_delivers_the_render(rows, monkeypatch):
    """G1 at the seam: a failed second call must not blank the turn."""
    _enable(monkeypatch, True)
    monkeypatch.setattr(reask, "_main_call",
                        lambda *_a, **_k: ("", "MAIN-MODEL", "empty_content"))
    out = _turn(rows, monkeypatch, "w3-empty")
    assert out == RENDER, out
    assert _events(rows, "reask_failed")
    usage = _events(rows, "render_usage_measured")
    assert usage and usage[-1].get("source") == "render_fallback", usage


def test_w3_reask_raising_still_delivers_the_render(rows, monkeypatch):
    """G1 at the seam — the exception path, which is the one that costs a turn."""
    _enable(monkeypatch, True)

    def _boom(*_a, **_k):
        raise RuntimeError("provider exploded")

    monkeypatch.setattr(reask, "_main_call", _boom)
    out = _turn(rows, monkeypatch, "w3-raise")
    assert out == RENDER, out
    failed = _events(rows, "reask_failed")
    assert failed, "a raise must be named on the row"
    assert not _events(rows, "render_not_delivered")
