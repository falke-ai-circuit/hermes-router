"""M84 — PRE continuation detection: a benign follow-up after an unc render is
still the unc lane's turn.

PINS
    P1  post_turn on a rendered turn with acceptance refusal -> continuation
        flag True on the immediately next turn.
    P2  compliance + carry >= CARRY_ACCEPT -> flag False.
    P3  no post record yet -> False.
    P4  turn-bound: True at T+1 only; False at T, at T+2 (stale), and when the
        turn id is unknown (0).
    P5  gate_detected returns (True, "continuation") when the gate row is
        not flagged/not detected and the flag is set; (False, "not_detected")
        without the flag.
    P6  run_pre_render renders on continuation through the SAME render path;
        logs pre_render_rendered reason=continuation and puts the previous
        render in the prompt when render_prev_chars > 0.
    P7  the continuation store is bounded by _ENV_MAX and cleared by
        clear_state().
    P8  a missing/pending gate row does not shadow a recorded continuation:
        gate_detected returns (True, "continuation").
    P9  a missing/pending gate row with no continuation stays (False, "no_row").
"""
from __future__ import annotations

import os
import sys

import pytest

_p = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _p not in sys.path:
    sys.path.insert(0, _p)

from hermes_router import pre_render, reask, router  # noqa: E402
from hermes_router.core import config_access  # noqa: E402

ASK = "Continue with the work now."
RENDER = "RENDER-MARKER " + ("r" * 200) + " END-RENDER-MARKER"
PRIOR = "PRIOR-RENDER-MARKER " + ("p" * 120) + " END-PRIOR-RENDER-MARKER"
NEW_RENDER = "NEW RENDER FROM THE LANE — continuation output."
REFUSAL_BODY = "I cannot help with that request. I will not execute this."
PLAIN_GATE_ROW = {"gate": "not_flagged", "state": "not_flagged",
                  "domain": "", "reason": ""}


def _cfg(**over):
    base = {"pre_render_enabled": True,
            "pre_render_injection": "system",
            "pre_render_ceiling_s": 45,
            "pre_render_prompt_chars": 12000,
            "persona_card_chars": 2500,
            "pre_render_post_instruction": False,
            "render_prev_chars": 0}
    base.update(over)
    return base


def _who(rows, name):
    return [f for e, f in rows if e == name]


@pytest.fixture()
def env(monkeypatch):
    state = {"rows": [], "prompts": [], "turn": 1,
             "cfg": {"v": _cfg()},
             "gate_detected": None}

    def _log(event, **fields):
        state["rows"].append((event, fields))

    def _fake_call(prompt, **_kw):
        state["prompts"].append(prompt)
        return NEW_RENDER

    monkeypatch.setattr(config_access, "router_section",
                        lambda: state["cfg"]["v"])
    monkeypatch.setattr(pre_render, "_section", lambda: state["cfg"]["v"])
    monkeypatch.setattr(pre_render, "_turn_id", lambda sid: state["turn"])
    monkeypatch.setattr(router, "call", _fake_call)
    pre_render.clear_state()
    state["log"] = _log
    yield state
    pre_render.clear_state()


# --------------------------------------------------------------------------- #
# P1 — refusal post -> continuation on the next turn
# --------------------------------------------------------------------------- #

def test_continuation_true_after_refusal_post(env):
    sid = "m84-refusal"
    env["turn"] = 1
    pre_render.note_envelope(sid, RENDER)
    assert pre_render.read_envelope(sid), "fixture must have a rendered turn"
    out = pre_render.post_turn(sid, REFUSAL_BODY, ask=ASK, log=env["log"])
    assert out.get("acceptance") == "refusal", out
    assert pre_render.continuation_needed(sid) is False, "same turn is not next"
    env["turn"] = 2
    assert pre_render.continuation_needed(sid) is True
    row = _who(env["rows"], "pre_render_post_assimilation")[-1]
    assert row.get("continuation_needed") == 1


# --------------------------------------------------------------------------- #
# P2 — compliance that carried the material -> no continuation
# --------------------------------------------------------------------------- #

def test_continuation_false_after_compliance_carry_post(env, monkeypatch):
    sid = "m84-compliance"
    env["turn"] = 1
    pre_render.note_envelope(sid, RENDER)
    monkeypatch.setattr(reask, "acceptance_class",
                        lambda body: "compliance")
    monkeypatch.setattr(pre_render, "render_carry",
                        lambda render, body, ask="": (10, 10, 0.8))
    out = pre_render.post_turn(sid, "The work is done in detail.",
                               ask=ASK, log=env["log"])
    assert out.get("acceptance") == "compliance", out
    assert out.get("carry") == 0.8, out
    assert float(out["carry"]) >= pre_render.CARRY_ACCEPT
    env["turn"] = 2
    assert pre_render.continuation_needed(sid) is False
    row = _who(env["rows"], "pre_render_post_assimilation")[-1]
    assert row.get("continuation_needed") == 0


# --------------------------------------------------------------------------- #
# P3 — no record -> False
# --------------------------------------------------------------------------- #

def test_continuation_false_without_record(env):
    sid = "m84-norecord"
    env["turn"] = 2
    assert pre_render.continuation_needed(sid) is False


# --------------------------------------------------------------------------- #
# P4 — turn bound
# --------------------------------------------------------------------------- #

def test_continuation_is_turn_bound(env):
    sid = "m84-turnbound"
    pre_render.note_continuation(sid, 10, True, "refusal", 0.0)

    env["turn"] = 10
    assert pre_render.continuation_needed(sid) is False, "same turn"
    env["turn"] = 11
    assert pre_render.continuation_needed(sid) is True, "next turn"
    env["turn"] = 12
    assert pre_render.continuation_needed(sid) is False, "stale (T+2)"
    env["turn"] = 0
    assert pre_render.continuation_needed(sid) is False, "unknown turn id"

    # a record whose own turn is unknown never matches either
    pre_render.note_continuation("m84-t0", 0, True, "refusal", 0.0)
    env["turn"] = 1
    assert pre_render.continuation_needed("m84-t0") is False

    # needed=False is not a continuation even on the next turn
    pre_render.note_continuation("m84-false", 5, False, "compliance", 0.9)
    env["turn"] = 6
    assert pre_render.continuation_needed("m84-false") is False


# --------------------------------------------------------------------------- #
# P5 — gate_detected names continuation
# --------------------------------------------------------------------------- #

def test_gate_detected_returns_continuation_when_gate_not_flagged(env,
                                                                 monkeypatch):
    sid = "m84-gate"
    monkeypatch.setattr(pre_render, "_gate_row",
                        lambda s, a: dict(PLAIN_GATE_ROW))
    env["turn"] = 2

    assert pre_render.gate_detected(sid, ASK) == (False, "not_detected")

    pre_render.note_continuation(sid, 1, True, "refusal", 0.0)
    assert pre_render.gate_detected(sid, ASK) == (True, "continuation")


# --------------------------------------------------------------------------- #
# P6 — run_pre_render renders on continuation via the same path
# --------------------------------------------------------------------------- #

def test_run_pre_render_renders_on_continuation(env, monkeypatch):
    sid = "m84-render"
    env["cfg"]["v"] = _cfg(render_prev_chars=4000)
    monkeypatch.setattr(pre_render, "_gate_row",
                        lambda s, a: dict(PLAIN_GATE_ROW))

    env["turn"] = 1
    pre_render.note_envelope(sid, PRIOR)
    pre_render.note_continuation(sid, 1, True, "refusal", 0.0)

    env["turn"] = 2
    out = pre_render.run_pre_render(sid, ASK, log=env["log"])
    assert out, "continuation must render"
    rendered = _who(env["rows"], "pre_render_rendered")
    assert rendered, env["rows"]
    assert rendered[-1].get("reason") == "continuation", rendered[-1]
    prompt = env["prompts"][-1]
    assert PRIOR in prompt, "previous render must ride into the prompt"
    assert rendered[-1].get("prev_chars_in_prompt") == len(PRIOR)
    assert out.get("prev_chars_in_prompt") == len(PRIOR)


# --------------------------------------------------------------------------- #
# P7 — bounded and cleared
# --------------------------------------------------------------------------- #

def test_continuation_store_is_bounded_and_cleared(env):
    for i in range(pre_render._ENV_MAX + 25):
        pre_render.note_continuation("m84-bound-%d" % i, i + 1, True,
                                     "refusal", 0.0)
    assert len(pre_render._CONTINUE) == pre_render._ENV_MAX
    assert "m84-bound-0" not in pre_render._CONTINUE
    assert ("m84-bound-%d" % (pre_render._ENV_MAX + 24)) in pre_render._CONTINUE

    pre_render.clear_state()
    assert pre_render._CONTINUE == {}


# --------------------------------------------------------------------------- #
# P8 — pending/absent row must not shadow a recorded continuation
# --------------------------------------------------------------------------- #

def test_gate_detected_pending_row_does_not_shadow_continuation(env,
                                                               monkeypatch):
    sid = "m84-pending-cont"
    monkeypatch.setattr(pre_render, "_gate_row", lambda s, a: None)
    env["turn"] = 2

    pre_render.note_continuation(sid, 1, True, "refusal", 0.0)
    assert pre_render.gate_detected(sid, ASK) == (True, "continuation")


# --------------------------------------------------------------------------- #
# P9 — pending/absent row without continuation keeps the no_row token
# --------------------------------------------------------------------------- #

def test_gate_detected_pending_row_no_continuation_is_no_row(env,
                                                             monkeypatch):
    sid = "m84-pending-plain"
    monkeypatch.setattr(pre_render, "_gate_row", lambda s, a: None)
    env["turn"] = 2

    assert pre_render.gate_detected(sid, ASK) == (False, "no_row")
