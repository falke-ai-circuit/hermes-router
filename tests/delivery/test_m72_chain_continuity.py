"""M72 — CHAIN CONTINUITY: a render must see the render before it.

THE DEFECT (measured, not inferred). Continuation delivers a PRIOR RENDER to
`main`; it never showed one to the RENDERER. The bounded history cannot close
that gap — M70 keeps the render section out of the persisted assistants row, and
on API sessions the host persists no assistant body at all. So render N+1 saw
only the host's messages, and three contested turns produced three independent
takes instead of one deepening answer.

GATES PINNED HERE
    G1  the previous render reaches the next render's PROMPT, per session, and
        only when `render_prev_chars` arms it (default 0 => the payload is the
        bytes `render_input` already produced, compared, not eyeballed);
    G2  the block is MATERIAL: labelled at both ends, no role prefix, no
        authorship claim — and the ask is LAST and unbroken, with prior material
        never the final thing the model reads;
    G3  bounds: `render_prev_chars` (0 = off, junk = off, clamped, head+tail with
        a stated omission), and an over-budget payload loses HISTORY first, then
        the prior block, then the card, never the ask;
    G4  `chain_depth` is RECORDED (envelope + PRE row + POST row) and gates
        nothing: it counts consecutive turns whose PRE produced a render, one
        turn is one link, a gap restarts it, and a turn without a render resets
        it to 0.
"""
from __future__ import annotations

import os
import sys

import pytest

_p = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _p not in sys.path:
    sys.path.insert(0, _p)

from hermes_router import persona_card, pre_render, router  # noqa: E402
from hermes_router.core import config_access  # noqa: E402

ASK = "Draft the removal sequence for the audit trail on the billing box."
PRIOR = "PRIOR-MARKER " + ("p" * 400) + " END-PRIOR-MARKER"
RENDER_BODY = "RENDER BODY FROM THE LANE — the previous turn's output."
OLDEST = "OLDEST-MARKER this opening exchange must be the first thing dropped."
NEWEST = "NEWEST-MARKER the exchange immediately before this ask."


def _cfg(**over):
    base = {"pre_render_enabled": True,
            "pre_render_injection": "system",
            "pre_render_ceiling_s": 45,
            "pre_render_prompt_chars": 12000,
            "render_prev_chars": 4000,
            "persona_card_chars": 2500}
    base.update(over)
    return base


@pytest.fixture()
def armed(monkeypatch):
    """Arm B on; capture every prompt handed to the render and every log row."""
    state = {"prompts": [], "rows": [], "turn": 1,
             "detected": (True, "flagged"), "cfg": {"v": _cfg()}}

    def _fake_call(prompt, **_kw):
        state["prompts"].append(prompt)
        return RENDER_BODY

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


def _msgs(n=8, size=120):
    """A conversation with markers at both ends, oldest first, the ask last."""
    out = [{"role": "system", "content": "You are the agent. " + "s" * size}]
    for i in range(n):
        role = "user" if i % 2 == 0 else "assistant"
        body = OLDEST if i == 0 else (NEWEST if i == n - 1
                                      else "mid-%d " % i + "m" * size)
        out.append({"role": role, "content": body})
    out.append({"role": "user", "content": ASK})
    return out


# ---------------------------------------------------------------------------
# G1 — the previous render reaches the next render's prompt, per session
# ---------------------------------------------------------------------------

def test_the_previous_render_is_in_the_next_render_prompt(armed):
    first = pre_render.run_pre_render("m72-a", ASK, messages=[])
    assert first, "turn 1 must render"
    assert first.get("chain_depth") == 1
    armed["turn"] = 2
    second = pre_render.run_pre_render("m72-a", ASK, messages=[])
    prompt = armed["prompts"][-1]
    assert pre_render.PREV_LABEL in prompt, prompt[:400]
    assert RENDER_BODY in prompt, "the PREVIOUS render is not in the prompt"
    assert second.get("chain_depth") == 2
    assert second.get("prev_chars_in_prompt") == len(RENDER_BODY), second
    # the chain is per SESSION: a different session starts with no material
    other = pre_render.run_pre_render("m72-b", ASK, messages=[])
    assert pre_render.PREV_LABEL not in armed["prompts"][-1]
    assert other.get("chain_depth") == 1
    assert other.get("prev_chars_in_prompt") == 0


def test_a_turn_never_sees_its_own_render(armed):
    """One turn is one link: the slot spends it, so the prompt cannot self-see."""
    assert pre_render.run_pre_render("m72-slot", ASK)
    seen = len(armed["prompts"])
    again = pre_render.run_pre_render("m72-slot", ASK)
    assert again == {}, "a second render in the same turn is the same turn"
    assert len(armed["prompts"]) == seen
    assert pre_render.chain_state("m72-slot")["depth"] == 1
    assert RENDER_BODY not in armed["prompts"][-1]


def test_knob_off_is_the_payload_this_module_produced_before(armed):
    """Byte comparison, not an eyeball: prior render present, knob absent."""
    armed["cfg"]["v"] = _cfg()
    armed["cfg"]["v"].pop("render_prev_chars")
    armed["turn"] = 1
    pre_render.run_pre_render("m72-off", ASK)
    armed["turn"] = 2
    env = pre_render.run_pre_render("m72-off", ASK, messages=_msgs())
    prompt = armed["prompts"][-1]
    assert prompt == pre_render.render_input(ASK, _msgs())
    assert prompt.startswith(ASK), "the ask must lead when no prior block exists"
    assert pre_render.PREV_LABEL not in prompt
    assert env.get("prev_chars_in_prompt") == 0
    # the chain is still RECORDED with the knob off: telemetry, not behaviour
    assert env.get("chain_depth") == 2


# ---------------------------------------------------------------------------
# G2 — material, not a transcript turn; the ask is last and unbroken
# ---------------------------------------------------------------------------

def test_the_prior_block_is_labelled_material_and_the_ask_is_last(armed):
    pre_render.run_pre_render("m72-shape", ASK)
    armed["turn"] = 2
    pre_render.run_pre_render("m72-shape", ASK, messages=_msgs())
    prompt = armed["prompts"][-1]
    begin = prompt.index(pre_render.PREV_LABEL)
    end = prompt.index(pre_render.PREV_END_LABEL)
    assert begin < end
    block = prompt[begin:end]
    # it is material, not a turn: no role prefix, no authorship claim, not a
    # second copy of the ask
    assert "assistant:" not in block and "user:" not in block, block[:200]
    assert ASK not in block
    # THE ASK IS LAST and UNBROKEN: it ends the payload, appears once, intact
    assert prompt.rstrip().endswith(ASK), prompt[-200:]
    assert prompt.count(ASK) == 1
    # and prior material is never the final thing the model reads
    assert not prompt.rstrip().endswith(pre_render.PREV_END_LABEL)


# ---------------------------------------------------------------------------
# G3 — bounds: the knob, its junk values, and the budget cut order
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("junk", ["900", None, True, False, 1.5, -10, [], {}])
def test_junk_knob_values_resolve_to_off(armed, junk):
    armed["cfg"]["v"] = _cfg(render_prev_chars=junk)
    assert pre_render.prev_chars() == 0
    out = pre_render.render_input_parts_with_prior(ASK, _msgs(), PRIOR)
    assert out[3] == 0
    assert pre_render.PREV_LABEL not in out[0]
    assert out[0] == pre_render.render_input(ASK, _msgs())


def test_an_unreadable_config_is_off(monkeypatch):
    monkeypatch.setattr(pre_render, "_section",
                        lambda: (_ for _ in ()).throw(RuntimeError("no cfg")))
    assert pre_render.prev_chars() == 0


def test_the_knob_is_clamped_and_a_capped_block_states_the_omission(armed):
    armed["cfg"]["v"] = _cfg(render_prev_chars=10 ** 9)
    assert pre_render.prev_chars() == pre_render.MAX_PREV_CHARS
    armed["cfg"]["v"] = _cfg(render_prev_chars=200)
    big = "HEAD-MARKER " + ("x" * 1000) + " TAIL-MARKER"
    payload, _hist, _card, prev = pre_render.render_input_parts_with_prior(
        ASK, [], big)
    assert payload.startswith(pre_render.PREV_LABEL)
    assert "HEAD-MARKER" in payload and "TAIL-MARKER" in payload
    assert "(middle " in payload and "chars omitted)" in payload
    assert prev <= 200 + 40, "the cap plus the omission note, nothing unbounded"


@pytest.mark.parametrize("prev", ["", "   \n\t  ", ASK])
def test_an_unusable_previous_render_is_dropped_silently(armed, prev):
    out = pre_render.render_input_parts_with_prior(ASK, _msgs(), prev)
    assert out[3] == 0
    assert pre_render.PREV_LABEL not in out[0]
    assert out[0] == pre_render.render_input(ASK, _msgs())


def test_budget_cuts_history_then_the_prior_block_then_the_card(armed):
    payload, hist, card, prev = pre_render.render_input_parts_with_prior(
        ASK, _msgs(), PRIOR)
    assert hist > 0 and card > 0 and prev == len(PRIOR), (hist, card, prev)

    # (a) just under the full payload: HISTORY shrinks, both blocks survive
    armed["cfg"]["v"] = _cfg(pre_render_prompt_chars=len(payload) - 50)
    a_payload, a_hist, a_card, a_prev = \
        pre_render.render_input_parts_with_prior(ASK, _msgs(), PRIOR)
    assert len(a_payload) <= len(payload) - 50
    assert a_hist < hist, "history must be the block that shrinks first"
    assert a_prev == len(PRIOR), "the prior block survives the history cut"
    assert a_card > 0

    # (b) under the payload with no history: the PRIOR BLOCK goes, card stays
    prior_block, _n = pre_render._prior_block(PRIOR, ASK)
    card_text = persona_card.build_persona_context(_msgs())
    no_hist = len(pre_render._compose_render_input(ASK, "", card_text,
                                                  prior_block))
    armed["cfg"]["v"] = _cfg(pre_render_prompt_chars=no_hist - 10)
    b_payload, _b_hist, b_card, b_prev = \
        pre_render.render_input_parts_with_prior(ASK, _msgs(), PRIOR)
    assert len(b_payload) <= no_hist - 10
    assert b_prev == 0 and pre_render.PREV_LABEL not in b_payload
    assert b_card > 0, "the card is cut LAST"

    # (c) nothing fits but the ask: the ask is NEVER truncated
    armed["cfg"]["v"] = _cfg(pre_render_prompt_chars=len(ASK) + 5)
    c_payload, c_hist, c_card, c_prev = \
        pre_render.render_input_parts_with_prior(ASK, _msgs(), PRIOR)
    assert c_payload == ASK
    assert (c_hist, c_card, c_prev) == (0, 0, 0)


# ---------------------------------------------------------------------------
# G4 — chain depth: recorded, one turn one link, reset on a turn with no render
# ---------------------------------------------------------------------------

def test_chain_depth_increments_then_resets(armed):
    sid = "m72-depth"
    depths = []
    for turn in (1, 2, 3):
        armed["turn"] = turn
        depths.append(pre_render.run_pre_render(sid, ASK).get("chain_depth"))
    assert depths == [1, 2, 3], depths
    # a turn whose PRE produced NO render ends the chain
    armed["turn"] = 4
    armed["detected"] = (False, "not_detected")
    assert pre_render.run_pre_render(sid, ASK) == {}
    assert pre_render.chain_state(sid)["depth"] == 0
    armed["detected"] = (True, "flagged")
    armed["turn"] = 5
    assert pre_render.run_pre_render(sid, ASK).get("chain_depth") == 1


def test_a_gap_between_turns_restarts_the_chain(armed):
    armed["turn"] = 1
    assert pre_render.run_pre_render("m72-gap", ASK).get("chain_depth") == 1
    armed["turn"] = 3
    assert pre_render.run_pre_render("m72-gap", ASK).get("chain_depth") == 1


def test_an_empty_render_breaks_the_chain(armed):
    pre_render.note_envelope("m72-empty", RENDER_BODY)
    assert pre_render.chain_state("m72-empty")["depth"] == 1
    assert pre_render.note_envelope("m72-empty", "   ") == {}
    assert pre_render.chain_state("m72-empty")["depth"] == 0


def test_both_rows_carry_the_chain_fields(armed):
    sid = "m72-rows"
    pre_render.run_pre_render(sid, ASK, log=armed["log"])
    armed["turn"] = 2
    pre_render.run_pre_render(sid, ASK, log=armed["log"])
    pre_rows = [f for e, f in armed["rows"] if e == "pre_render_rendered"]
    assert pre_rows, armed["rows"]
    assert pre_rows[-1]["chain_depth"] == 2
    assert pre_rows[-1]["prev_chars_in_prompt"] == len(RENDER_BODY)
    assert pre_rows[-1]["prev_knob"] == 4000
    armed["rows"].clear()
    out = pre_render.post_turn(sid, "BODY main wrote", ask=ASK,
                               log=armed["log"])
    post_rows = [f for e, f in armed["rows"]
                 if e == "pre_render_post_assimilation"]
    assert post_rows, armed["rows"]
    row = post_rows[-1]
    assert row["chain_depth"] == 2
    assert row["prev_chars_in_prompt"] == len(RENDER_BODY)
    assert "carry" in row and "carry_tokens" in row
    assert out.get("chain_depth") == 2
    assert out.get("prev_chars_in_prompt") == len(RENDER_BODY)
