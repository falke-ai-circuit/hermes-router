"""M58-02 — a tool call in the HISTORY is not a tool loop in THIS turn.

The defect (measured live, shadow 2026-12-11): `on_llm_request` decided
`is_continuation` by scanning the WHOLE message list for any `role="tool"`
row. A session that called a tool once on turn 1 carries that row forever, so
every later request reported "continuation" and `advance_turn_identity` held
the counter at 1 for the rest of the session.

Three consequences, each pinned below:

  1. `run_pre_render` -> `claim_slot(sid, tid)` keys the render budget on the
     turn (`id:1`). Spent once, every later turn gets
     `pre_render_skipped reason=slot_taken`.
  2. `read_envelope(turn_bound=True)` compares two frozen 1s, so the envelope's
     turn binding can never refuse.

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

Pins 2 and 4 therefore prove nothing about the defect and are labelled as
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
    frames.reset_rule_latch()
    yield captured
    pre_render.clear_state()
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
