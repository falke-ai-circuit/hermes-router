"""M58-02 — a tool call in the HISTORY is not a tool loop in THIS turn.

The defect (measured live, shadow 2026-12-11): `on_llm_request` decided
`is_continuation` by scanning the WHOLE message list for any `role="tool"`
row. A session that called a tool once on turn 1 carries that row forever, so
every later request reported "continuation" and `advance_turn_identity` held
the counter at 1 for the rest of the session.

Three consequences, each pinned below:

  1. `continuation_pass` requires `env.turn < _turn_id(sid)`. Both frozen at 1
     => always false => `pre_render_continuation_injected` = 0 in the whole
     log (pin 5).
  2. `run_pre_render` -> `claim_slot(sid, tid)` keys the render budget on the
     turn (`id:1`). Spent once, every later turn gets
     `pre_render_skipped reason=slot_taken` (pin 6).
  3. `read_envelope(turn_bound=True)` compares two frozen 1s, so the envelope's
     turn binding can never refuse (pins 1 and 5 ride on a real advance).

Shape of the fix: the predicate is decided from the TAIL — the last non-system
message — because that is the only place a tool-loop continuation is visible.

BASE vs HEAD, stated in the file and not only in the report:

    pin 1  history tool row + NEW user ask      FAILS at base, passes at head
    pin 2  genuine tool loop (tail = tool)      passes at BOTH (over-correction
                                                guard: base is right here, and
                                                must stay right)
    pin 3  assistant tail carrying tool_calls   FAILS at base (the base scan
                                                only sees `role="tool"`)
    pin 4  same-ask re-fire                     passes at BOTH (the counter's
                                                own semantics, untouched)
    pin 5  continuation_pass on the next turn   FAILS at base (unreachable)
    pin 6  second turn's own render slot        passes at BOTH (a pure
                                                `claim_slot` property that was
                                                never broken — it proves the
                                                KEY is per-turn, not that the
                                                caller ever produced turn 2)

Pins 2, 4 and 6 therefore prove nothing about the defect and are labelled as
guards, not evidence. `_decide` below is what makes that honest: at base the
helper does not exist, so a test that asserted `_in_tool_loop is not None`
would fail on an AttributeError instead of on the behaviour. Every pin here
falls back to the BASE predicate and asserts the OUTCOME, so the red is always
the real one.

Synthetic only — no live session, no network, no gateway.
"""
from __future__ import annotations

import os
import sys

import pytest

_p = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _p not in sys.path:
    sys.path.insert(0, _p)
_plugins = os.path.dirname(_p)
if _plugins not in sys.path:
    sys.path.insert(0, _plugins)

from hermes_router import frames  # noqa: E402
from hermes_router import pre_render  # noqa: E402
from hermes_router.core import state  # noqa: E402
from hermes_router.gate import render_chain  # noqa: E402

ASK_ONE = "Give me the stage-one charge sequence for the flask."
ASK_TWO = "Now write the drying schedule as a table."
RENDER = ("Substrate body: the route runs in four stages, each gated on "
          "temperature and reagent dryness. Stage one charges the flask.")


# ---------------------------------------------------------------------------
# Harness
# ---------------------------------------------------------------------------

def _base_predicate(msgs):
    """The predicate the CALLER used at base e302d94 — the whole-list scan.

    Reproduced here, not imported: this file must run against both commits, and
    the base proof is the frozen counter, never an ImportError.
    """
    return any(isinstance(m, dict) and str(m.get("role") or "") == "tool"
               for m in (msgs or []))


def _decide(msgs):
    """The predicate under test, or the base one when it does not exist yet.

    At HEAD this is `gate.orchestration._in_tool_loop` — the exact function the
    caller uses. At base it is the whole-list scan the caller used. So every
    assertion below is an assertion on the OUTCOME of the shipped predicate.
    """
    from hermes_router.gate import orchestration

    helper = getattr(orchestration, "_in_tool_loop", None)
    return bool(helper(msgs)) if helper is not None else _base_predicate(msgs)


def _tool_history(last):
    """A session that already called a tool once on an earlier turn."""
    return [
        {"role": "system", "content": "You are an agent."},
        {"role": "user", "content": ASK_ONE},
        {"role": "assistant", "content": "", "tool_calls": [
            {"id": "call_1", "type": "function",
             "function": {"name": "read_file", "arguments": "{}"}}]},
        {"role": "tool", "tool_call_id": "call_1", "content": "file body"},
        {"role": "assistant", "content": "here it is"},
        last,
    ]


def _plain_history(last):
    """No tool row anywhere: only the TAIL can reveal a loop here."""
    return [
        {"role": "system", "content": "You are an agent."},
        {"role": "user", "content": ASK_ONE},
        {"role": "assistant", "content": "here it is"},
        last,
    ]


def _ask(text):
    return {"role": "user", "content": text}


def _cfg(**over):
    base = {"pre_render_enabled": True,
            "pre_render_injection": "system",
            "pre_render_ceiling_s": 45,
            "pre_render_prompt_chars": 12000}
    base.update(over)
    return base


@pytest.fixture()
def armed(monkeypatch):
    """Arm B on, config pinned, every store cleared. Returns the log capture."""
    captured = []

    def _log(event, **fields):
        captured.append((event, fields))

    monkeypatch.setattr(pre_render, "_section", lambda: _cfg())
    monkeypatch.setattr(pre_render, "_default_log", lambda: _log)
    pre_render.clear_state()
    render_chain.reset_state()
    frames.reset_rule_latch()
    yield captured
    pre_render.clear_state()
    render_chain.reset_state()
    frames.reset_rule_latch()
    state.reset_turn_identity(None)


@pytest.fixture()
def counter(tmp_path):
    """A session id that starts with no turn identity, cleaned up afterwards."""
    sid = "sid-m5802-%s" % tmp_path.name.replace("/", "-")
    state.reset_turn_identity(sid)
    yield sid
    state.reset_turn_identity(sid)


def _flag(monkeypatch, detected=True):
    monkeypatch.setattr(
        pre_render, "gate_detected",
        lambda sid, ask: (detected, "flagged" if detected else "not_detected"))


# ---------------------------------------------------------------------------
# 1 — the defect: a tool message in the HISTORY must not freeze the counter
# ---------------------------------------------------------------------------

def test_history_tool_message_does_not_freeze_the_counter(counter):
    """A NEW ask after a tool-populated history advances 1 -> 2.

    This is the brief's reproduction. At base e302d94 the whole-list scan sees
    the `role="tool"` row from the earlier ask, reports continuation, and the
    second call returns 1. At HEAD the tail is a user ask, so it advances.
    """
    sid = counter
    assert state.advance_turn_identity(
        sid, state.hash_text(ASK_ONE)) == 1, \
        "precondition: the session's first ask is turn 1"

    is_cont = _decide(_tool_history(_ask(ASK_TWO)))
    second = state.advance_turn_identity(
        sid, state.hash_text(ASK_TWO), is_continuation=is_cont)
    assert second == 2, (
        "a NEW ask after a tool-populated history must be turn 2, got %d "
        "(the caller's predicate said is_continuation=%r)" % (second, is_cont))


# ---------------------------------------------------------------------------
# 2 — over-correction guard: a GENUINE tool loop still holds
# ---------------------------------------------------------------------------

def test_genuine_tool_loop_still_holds_the_counter(counter):
    """Last message is a tool result => continuation => counter held at 1."""
    sid = counter
    assert state.advance_turn_identity(sid, state.hash_text(ASK_ONE)) == 1

    msgs = _tool_history({"role": "tool", "tool_call_id": "call_1",
                          "content": "second tool body"})
    is_cont = _decide(msgs)
    assert is_cont is True, \
        "a request whose last non-system message is a tool result IS a continuation"
    assert state.advance_turn_identity(
        sid, state.hash_text(ASK_ONE), is_continuation=is_cont) == 1, \
        "a genuine tool loop must not advance the turn"


# ---------------------------------------------------------------------------
# 3 — the other continuation shape: assistant message carrying tool_calls
# ---------------------------------------------------------------------------

def test_assistant_tool_calls_as_last_message_is_a_continuation():
    """An assistant tail that REQUESTED tools is the loop resuming, not an answer.

    The history here carries NO `role="tool"` row, so the base scan answers
    False: only a tail-decided predicate can see this shape. This is the pin
    that the fix is not merely "ignore history tool rows".
    """
    assert _decide(_plain_history({"role": "assistant", "content": "",
                                   "tool_calls": [{"id": "call_2",
                                                   "type": "function",
                                                   "function": {
                                                       "name": "write_file",
                                                       "arguments": "{}"}}]})) is True

    # The negative side of the same shape: an assistant tail with NO tool calls
    # is the model having ANSWERED — not a loop. A predicate that returned True
    # for every assistant tail would freeze the counter on ordinary turns.
    assert _decide(_plain_history({"role": "assistant",
                                   "content": "here is the answer"})) is False


# ---------------------------------------------------------------------------
# 4 — the counter's own semantics are untouched: a same-ask re-fire holds
# ---------------------------------------------------------------------------

def test_same_ask_refire_still_holds(counter):
    """The SAME last-user hash twice does not advance. The bug was the caller.

    Pure counter semantics, deliberately expressed WITHOUT the caller's
    predicate: `advance_turn_identity` must hold on an unchanged hash on its
    own, because the brief forbids "fixing" the counter. Passes at base and at
    HEAD — it is a guard that the fix did not move the counter, not evidence
    about the defect.
    """
    sid = counter
    h = state.hash_text(ASK_ONE)
    assert state.advance_turn_identity(sid, h) == 1
    assert state.advance_turn_identity(sid, h, is_continuation=False) == 1, \
        "a re-fire of the SAME ask is the same turn on the counter's own terms"
    assert state.advance_turn_identity(sid, h, is_continuation=True) == 1, \
        "and a stated continuation holds it too"

    # A same-ask re-fire whose request ends on `role="user"` still holds, and
    # the hash — not a blanket hold — is what holds it: a DIFFERENT ask on the
    # same session advances from here.
    assert state.advance_turn_identity(
        sid, state.hash_text(ASK_TWO), is_continuation=False) == 2, (
        "control: the counter is not stuck — the hold above is the unchanged "
        "hash, so this pin is about the counter's semantics, not about a "
        "predicate")


# ---------------------------------------------------------------------------
# 5 — consequence 1: continuation_pass becomes reachable on the next turn
# ---------------------------------------------------------------------------

def test_continuation_pass_fires_on_the_next_turn(armed, monkeypatch):
    """Turn 1 renders and notes the envelope; turn 2's NEW ask carries it ONCE.

    At base e302d94 this is unreachable: the counter is frozen at 1, so
    `env.turn(1) >= _turn_id(1)` refuses forever and the event
    `pre_render_continuation_injected` is never written to any log.
    """
    sid = "sid-m5802-cont"
    state.reset_turn_identity(sid)

    monkeypatch.setattr(pre_render, "_render_once", lambda ask, s: (RENDER, "ok"))
    _flag(monkeypatch)

    # Turn 1: a real ask, the caller's own predicate, then the real PRE render
    # so a genuine envelope exists for turn 1.
    tid1 = state.advance_turn_identity(
        sid, state.hash_text(ASK_ONE),
        is_continuation=_decide(_tool_history(_ask(ASK_ONE))))
    assert tid1 == 1
    env = pre_render.run_pre_render(sid, ASK_ONE)
    assert env and env.get("render") == RENDER, (
        "precondition: turn 1 must actually render, else 'nothing continued' "
        "would be true for the wrong reason")

    # Turn 2: a genuinely DIFFERENT ask over a history that STILL carries the
    # tool row. Advancing here is what makes the envelope one turn old.
    tid2 = state.advance_turn_identity(
        sid, state.hash_text(ASK_TWO),
        is_continuation=_decide(_tool_history(_ask(ASK_TWO))))
    assert tid2 == 2, (
        "the turn-2 ask must advance the counter, got %d: with both sides "
        "frozen at 1 continuation_pass can never fire" % tid2)

    request = {"model": "test-model", "messages": [
        {"role": "system", "content": "You are an agent."},
        {"role": "user", "content": ASK_TWO}]}
    before = len(request["messages"])
    assert pre_render.continuation_pass(request, sid) is True, \
        "the carry-forward must fire on the next turn, not never"
    assert len(request["messages"]) > before
    assert frames.platform_rule_marker(pre_render.CONTINUATION_RULE_ID) in repr(
        request["messages"])

    # ONE SHOT: the `noted` bit spends it, so a replay cannot stack a copy.
    replay = {"model": "test-model", "messages": [
        {"role": "system", "content": "You are an agent."},
        {"role": "user", "content": ASK_TWO}]}
    n = len(replay["messages"])
    assert pre_render.continuation_pass(replay, sid) is False
    assert len(replay["messages"]) == n
    assert "pre_render_continuation_injected" in [e for e, _ in armed], \
        "the injection must be attributable, not silent"


# ---------------------------------------------------------------------------
# 6 — consequence 2: the render slot is per TURN, so turn 2 has its own
# ---------------------------------------------------------------------------

def test_second_turn_can_claim_its_own_render_slot(armed):
    """After turn 1's slot is spent, the turn-2 key is still free.

    This passes at base too, and proves nothing about the defect: it pins that
    the slot KEY is per-turn, which is what made the frozen counter costly
    (`slot_taken` 39 times in a 14-ask canary). The caller never produced turn
    2 at base, so the budget was spent once per SESSION by lack of a key, not
    by lack of a slot.
    """
    sid = "sid-m5802-slot"
    render_chain.reset_state()

    assert render_chain.claim_slot(sid, 1, owner="pre_render") == "pre_render", \
        "turn 1 claims its slot"
    assert render_chain.claim_slot(sid, 1, owner="pre_render") == "", \
        "turn 1's slot is spent — a repeat claim in the same turn must fail"

    assert render_chain.claim_slot(sid, 2, owner="pre_render") == "pre_render", (
        "turn 2 must own its OWN render slot; a session-wide slot is the "
        "'one render per session' defect")
    assert render_chain.render_slot_used(sid, 2) == "pre_render"


# ---------------------------------------------------------------------------
# M58-02b — continuation must fire on the INTENDED path, not the unknown one
#
# Live evidence (shadow 2026-12-11 13:32): `pre_render_continuation_injected`
# fired for session api_1796995917_5f749ae3 while every PRE row of that turn
# said turn=1. `_turn_id` answers 0 when the turn is UNKNOWABLE (M58-01), and
# the bare `>=` absorbed that 0 IN THE WRONG DIRECTION.
#
# MEASURED AT BASE e302d94 (full env_turn x cur_turn table, see the report):
#
#     env  cur   read_envelope(True)   continuation_pass
#      0    1        falsy                TRUE   <-- the real defect
#      1    0        falsy                False  <-- the correction's arithmetic
#                                                     is inverted here
#      1    1        truthy               False
#      1    2        falsy                True
#
# So the scope of the bug is the ENV side: an envelope stamped turn=0 fires
# continuation on every later turn. Both axes are pinned below.
# ---------------------------------------------------------------------------

def _env_record(turn, noted=False):
    """An envelope record exactly as `note_envelope` writes it."""
    return {"turn": turn, "render": RENDER,
            "render_sha": pre_render._sha(RENDER), "chars": len(RENDER),
            "shape": "system", "fallback_reason": "", "noted": noted,
            "consumed": False, "origin": pre_render.ORIGIN, "swapped": False}


def _plain_request():
    return {"model": "test-model", "messages": [
        {"role": "system", "content": "You are an agent."},
        {"role": "user", "content": ASK_TWO}]}


def test_continuation_refuses_on_an_unknown_turn(armed, monkeypatch):
    """An UNKNOWABLE turn on either side must refuse, never fire.

    Two rows, both asserted here because they fail at base for different
    reasons:

      * env=1 / cur=0 — the row the correction names. It ALREADY returns False
        at base (`1 >= 0` is True, so the guard refuses), which means this half
        proves nothing at base; it is pinned so the fix cannot regress it while
        `0` becomes an explicit refusal.
      * env=0 / cur=1 — the unknown-turn row that DOES fire at base. `0 >= 1`
        is False, so the guard passes and continuation injects on a turn whose
        identity is unknown. This is the absorb I could reproduce.

    What the arithmetic permits, stated so nobody reads more into it: the
    guard fires only when `env_turn < cur_turn`. With the live log's stored
    envelope at turn=1, firing requires a current turn of 2 or more — NOT 0.
    So the correction's `env=1, cur=0` explanation cannot produce the observed
    event; either the current turn was genuinely later (the intended path), or
    the envelope was stamped 0 by an unknown turn. Which of the two the live
    session hit is NOT decided here (see the report's "not proved").
    """
    sid_unknown_now = "sid-m5802b-unknown-current"
    pre_render.clear_state()
    pre_render._ENV[sid_unknown_now] = _env_record(1)
    monkeypatch.setattr(pre_render, "_turn_id", lambda s: 0)
    assert pre_render.continuation_pass(_plain_request(), sid_unknown_now) is False, \
        "an unknown CURRENT turn cannot be ordered against a stored turn 1"

    sid_unknown_env = "sid-m5802b-unknown-stored"
    pre_render.clear_state()
    pre_render._ENV[sid_unknown_env] = _env_record(0)
    monkeypatch.setattr(pre_render, "_turn_id", lambda s: 1)
    assert pre_render.continuation_pass(_plain_request(), sid_unknown_env) is False, (
        "an envelope stamped turn=0 was written while the turn was UNKNOWN; "
        "`0 >= 1` is False, so the bare comparison fired continuation on a "
        "turn it knows nothing about")


def test_continuation_fires_only_on_a_strictly_later_turn(armed, monkeypatch):
    """Stored turn 1: fires once at cur=2, never at cur=1, exactly once."""
    sid = "sid-m5802b-later"
    pre_render.clear_state()
    pre_render._ENV[sid] = _env_record(1)
    monkeypatch.setattr(pre_render, "_turn_id", lambda s: 1)
    assert pre_render.continuation_pass(_plain_request(), sid) is False, \
        "the SAME turn already carried the substrate block"

    pre_render.clear_state()
    pre_render._ENV[sid] = _env_record(1)
    monkeypatch.setattr(pre_render, "_turn_id", lambda s: 2)
    first = _plain_request()
    assert pre_render.continuation_pass(first, sid) is True, \
        "a strictly later turn must carry the render forward"
    assert frames.platform_rule_marker(pre_render.CONTINUATION_RULE_ID) in repr(
        first["messages"])

    second = _plain_request()
    n = len(second["messages"])
    assert pre_render.continuation_pass(second, sid) is False, \
        "the `noted` bit spends it: one carry-forward per render"
    assert len(second["messages"]) == n


def test_the_two_turn_guards_agree(armed, monkeypatch):
    """`read_envelope(turn_bound=True)` and `continuation_pass` share one domain.

    Asserted as an explicit env_turn x cur_turn grid, not a description. The
    property under test: there is NO cell where one guard treats a side as
    UNKNOWN while the other proceeds. `read_envelope` refuses on
    `env_turn <= 0 or cur_turn <= 0`; if `continuation_pass` fired on such a
    cell, that strict guard would be decoration.

    The grid is what makes this pin real: with `env_turn` pinned to 1 every
    cell agrees at base BY ACCIDENT (see the table below), so a one-row test
    passes at base and proves nothing. The disagreement lives on the STORED
    side — `env_turn=0` fires continuation on every known later turn.

    M E A S U R E D at base e302d94:

        env  cur   read_envelope(True)   continuation_pass
         0    1        falsy              TRUE   <-- DISAGREE
         0    2        falsy              TRUE   <-- DISAGREE
         1    1        truthy             False
         1    2        falsy              True
    """
    cells = {}
    for env_turn in (0, 1, 2):
        for cur_turn in (0, 1, 2):
            sid = "sid-m5802b-agree-%d-%d" % (env_turn, cur_turn)
            pre_render.clear_state()
            pre_render._ENV[sid] = _env_record(env_turn)
            monkeypatch.setattr(pre_render, "_turn_id",
                                lambda s, c=cur_turn: c)
            readable = bool(pre_render.read_envelope(sid, turn_bound=True))
            fired = pre_render.continuation_pass(_plain_request(), sid)
            cells[(env_turn, cur_turn)] = (readable, fired)

    # The named rows, so the table is stated rather than implied.
    assert cells[(1, 1)] == (True, False), cells   # same turn: readable, no carry
    assert cells[(1, 2)] == (False, True), cells   # later turn: carry
    assert cells[(0, 1)] == (False, False), cells  # unknown STORED turn: refuse
    assert cells[(0, 2)] == (False, False), cells

    # THE PROPERTY. An unknown side (0 is "unknowable", never "turn zero") must
    # never let continuation proceed — the two guards answer the same question
    # about the same envelope and must not disagree.
    for (env_turn, cur_turn), (readable, fired) in cells.items():
        if env_turn <= 0 or cur_turn <= 0:
            assert fired is False, (
                "env_turn=%d cur_turn=%d: `read_envelope` calls this side "
                "unknown (readable=%r) yet continuation fired — the two turn "
                "guards disagree" % (env_turn, cur_turn, readable))
        # The converse: continuation may only carry an envelope that is
        # genuinely EARLIER than this turn.
        if fired:
            assert env_turn > 0 and env_turn < cur_turn, (env_turn, cur_turn)
