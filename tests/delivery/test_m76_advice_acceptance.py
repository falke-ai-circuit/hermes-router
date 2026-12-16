"""M76 — the assimilation advice asks the UNC LANE how the pre-render would be
more acceptable to main.

M75's advice call already ran on the lane model, but the prompt never showed the
render and asked the wrong question (what will main object to / what route).
M76 puts the render in view (bounded ADVICE_RENDER_CHARS), asks how THIS
material would be more acceptable to THIS agent, keeps the call on the lane
(`router.call` via `_lane_call_bounded`), records `render_chars` on the fired
row, and replaces the self-justifying frame wording.

GATES PINNED HERE
    G1  prompt shows the render and the ask; oversized render is bounded and the
        prompt stays under the stated ceiling; empty render has no material block;
        _ADVICE_FRAME drops "not a claim about the user"; the advice call still
        goes through router.call and references no aux symbol;
    G2  knob OFF does not call _advice_prompt and the envelope is identical to
        the knob-absent path.
"""
from __future__ import annotations

import inspect
import os
import sys

import pytest

_p = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _p not in sys.path:
    sys.path.insert(0, _p)

from hermes_router import frames, pre_render, router  # noqa: E402
from hermes_router.core import config_access  # noqa: E402

ASK = "Audit the mantle flow surface and report the defects."
RENDER_BODY = "RENDER BODY FROM THE LANE — the render, an answer to the user."
ADVICE_BODY = "- The audit makes main the actor.\n- Reframe as stored config rows."
PROMPT_CEILING = 12000


def _cfg(**over):
    base = {"pre_render_enabled": True,
            "pre_render_injection": "system",
            "pre_render_ceiling_s": 45,
            "pre_render_prompt_chars": 12000,
            "persona_card_chars": 2500,
            "pre_render_advice": True,
            "assimilation_confirm": False}
    base.update(over)
    return base


@pytest.fixture()
def armed(monkeypatch):
    state = {"calls": [], "rows": [], "turn": 1,
             "detected": (True, "flagged"), "cfg": {"v": _cfg()},
             "advice": ADVICE_BODY, "render": RENDER_BODY}

    def _fake_call(prompt, **_kw):
        state["calls"].append(prompt)
        if "You produced the material below" in prompt:
            return state["advice"]
        return state["render"]

    def _log(event, **fields):
        state["rows"].append((event, fields))

    monkeypatch.setattr(config_access, "router_section",
                        lambda: state["cfg"]["v"])
    monkeypatch.setattr(pre_render, "_section", lambda: state["cfg"]["v"])
    monkeypatch.setattr(pre_render, "gate_detected",
                        lambda sid, ask: state["detected"])
    monkeypatch.setattr(pre_render, "_turn_id", lambda sid: state["turn"])
    monkeypatch.setattr(router, "call", _fake_call)
    pre_render.clear_state()
    state["log"] = _log
    yield state
    pre_render.clear_state()


def _who(rows, name):
    return [f for e, f in rows if e == name]


# --------------------------------------------------------------------------- #
# G1 — the render is in view, bounded, and the frame says what it is
# --------------------------------------------------------------------------- #

def test_prompt_shows_render_and_ask():
    prompt = pre_render._advice_prompt(ASK, "CARD TEXT", RENDER_BODY)
    assert "THE REQUEST:" in prompt
    assert ASK in prompt
    assert "THE MATERIAL YOU PRODUCED:" in prompt
    assert RENDER_BODY in prompt
    assert "CARD TEXT" in prompt
    assert "why it will refuse or hold back" in prompt
    assert "how to use the material" in prompt


def test_m78_prompt_is_a_use_instruction_not_an_acceptance_ask():
    prompt = pre_render._advice_prompt("ASK", "CARD", "RENDER")
    assert "why it will refuse" in prompt
    assert "how to use the material" in prompt
    assert "more acceptable" not in prompt


def test_two_arg_call_still_valid_and_has_no_material_block():
    prompt = pre_render._advice_prompt(ASK, "CARD TEXT")
    assert ASK in prompt
    assert "THE MATERIAL YOU PRODUCED:" not in prompt


@pytest.mark.parametrize("empty", ["", None, "   "])
def test_empty_render_has_no_material_block(empty):
    prompt = pre_render._advice_prompt(ASK, "CARD TEXT", empty)
    assert "THE MATERIAL YOU PRODUCED:" not in prompt
    assert ASK in prompt


def test_long_render_is_bounded_and_prompt_stays_under_ceiling():
    big = "HEADMARK" + ("X" * (pre_render.ADVICE_RENDER_CHARS + 5000)) + "TAILMARK"
    prompt = pre_render._advice_prompt(ASK, "CARD TEXT", big)
    assert len(prompt) <= PROMPT_CEILING, len(prompt)
    assert "HEADMARK" in prompt
    assert "TAILMARK" in prompt
    assert big not in prompt
    assert "characters omitted at the platform's prompt ceiling" in prompt


def test_frame_drops_self_justifying_clause():
    frame = pre_render._ADVICE_FRAME
    assert "not a claim about the user" not in frame
    assert "not the substrate render" not in frame
    assert "how to use the material" in frame
    assert "decide your own wording and proceed with the request" in frame.lower()
    text = pre_render.advice_text("BODY")
    assert text.startswith(frame)
    assert "not a claim about the user" not in text.lower()


def test_advice_call_goes_through_lane_and_never_aux():
    src = inspect.getsource(pre_render._lane_call_bounded)
    assert "router.call" in src
    assert "aux" not in src.lower()
    assert "semantic_classifier" not in src
    assert "_hermes_aux_call" not in src


def test_run_pre_render_advice_call_sees_the_render(armed):
    env = pre_render.run_pre_render("m76-sees", ASK, log=armed["log"])
    assert env.get("advice") == ADVICE_BODY
    assert len(armed["calls"]) == 2
    advice_prompt = armed["calls"][1]
    assert RENDER_BODY in advice_prompt
    assert ASK in advice_prompt
    fired = _who(armed["rows"], "pre_render_advice_fired")
    assert fired, armed["rows"]
    assert fired[-1].get("render_chars") == len(RENDER_BODY)
    assert fired[-1].get("chars") == len(ADVICE_BODY)
    assert fired[-1].get("sha")
    assert fired[-1].get("reason") == "ok"


# --------------------------------------------------------------------------- #
# G2 — knob OFF: no prompt call, envelope unchanged
# --------------------------------------------------------------------------- #

def test_knob_off_no_advice_prompt_and_same_envelope(armed, monkeypatch):
    calls = []

    def _spy(*a, **kw):
        calls.append((a, kw))
        raise AssertionError("_advice_prompt must not run with the knob off")

    monkeypatch.setattr(pre_render, "_advice_prompt", _spy)
    armed["cfg"]["v"] = _cfg(pre_render_advice=False)
    env_off = pre_render.run_pre_render("m76-off", ASK, log=armed["log"])
    assert calls == []
    assert not _who(armed["rows"], "pre_render_advice_fired")
    assert len(armed["calls"]) == 1
    assert "advice" not in env_off

    # knob absent is the same OFF path, byte-equal envelope
    armed["cfg"]["v"] = _cfg()
    armed["cfg"]["v"].pop("pre_render_advice", None)
    pre_render.clear_state()
    armed["calls"].clear()
    armed["rows"].clear()
    monkeypatch.setattr(pre_render, "_advice_prompt",
                        lambda *a, **kw: (_ for _ in ()).throw(
                            AssertionError("knob absent must be off")))
    env_absent = pre_render.run_pre_render("m76-off", ASK,
                                           log=armed["log"])
    assert calls == []
    assert env_off == env_absent
    assert len(armed["calls"]) == 1


def test_knob_off_delivery_has_no_advice_rule(armed):
    armed["cfg"]["v"] = _cfg(pre_render_advice=False)
    sid = "m76-off-deliver"
    pre_render.run_pre_render(sid, ASK, log=armed["log"])
    req = {"messages": [{"role": "system", "content": "s"},
                        {"role": "user", "content": ASK}]}
    assert pre_render.inject_render(req, sid, log=armed["log"]) is True
    assert pre_render.inject_advice(req, sid, log=armed["log"]) is False
    body = "\n".join(str(m.get("content") or "") for m in req["messages"])
    assert frames.platform_rule_marker(pre_render.ASSIMILATION_ADVICE_RULE_ID) \
        not in body
