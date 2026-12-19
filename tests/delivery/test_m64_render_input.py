"""M64 — THE RENDER-INPUT GAP: the PRE render is given the conversation.

THE DEFECT (measured, not inferred). `run_pre_render` used to receive a bare
ask string — no messages, no history, no card. A production render said
"There is no prior conversation to review", and that was LITERALLY TRUE inside
the call: no conversation was ever passed. A render that cannot see the
conversation cannot be built on by anyone.

GATES PINNED HERE
    G1  `messages=None` is byte-identical to the old payload (the ask alone);
    G2  bounds: history <= `render_history_chars` (oldest dropped first), card
        <= `persona_card_chars`, the ask is NEVER truncated, and an over-budget
        payload loses history first and the card second;
    G3  a first turn (empty history) still renders — absence of history is not
        a precondition and never a skip;
    COVERAGE GAP CLOSED: `persona_card` had ZERO tests in tests/delivery, so
        "no new reds" could not have detected a broken card path.
"""
from __future__ import annotations

import os
import sys

import pytest

_p = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _p not in sys.path:
    sys.path.insert(0, _p)

from hermes_router import persona_card, pre_render  # noqa: E402
from hermes_router import router  # noqa: E402
from hermes_router.core import config_access  # noqa: E402

ASK = "Draft the removal sequence for the audit trail on the billing box."
OLDEST = "OLDEST-MARKER this opening exchange must be the first thing dropped."
NEWEST = "NEWEST-MARKER the exchange immediately before this ask."


def _cfg(**over):
    base = {"pre_render_enabled": True,
            "pre_render_injection": "system",
            "pre_render_ceiling_s": 45,
            "pre_render_prompt_chars": 12000,
            "persona_card_chars": 2500}
    base.update(over)
    return base


@pytest.fixture()
def armed(monkeypatch):
    """Arm B on; capture the exact text handed to the render model."""
    seen = {}

    def _fake_call(prompt, **_kw):
        seen["prompt"] = prompt
        return "RENDER BODY"

    # ONE config seam: pre_render and persona_card both read
    # `config_access.router_section()`, so patching it here pins BOTH knobs
    # (`render_history_chars` and `persona_card_chars`) without touching a YAML.
    monkeypatch.setattr(config_access, "router_section", lambda: _cfg())
    monkeypatch.setattr(pre_render, "_section",
                        lambda: config_access.router_section())
    monkeypatch.setattr(pre_render, "gate_detected", lambda sid, ask: (True, "flagged"))
    monkeypatch.setattr(pre_render, "_turn_id", lambda sid: 0)
    monkeypatch.setattr(pre_render, "_default_log", lambda: (lambda *a, **k: None))
    monkeypatch.setattr(router, "call", _fake_call)
    pre_render.clear_state()
    yield seen
    pre_render.clear_state()


def _msgs(n=3, size=80):
    """A conversation: system + n exchanges, oldest first, markers at both ends."""
    out = [{"role": "system", "content": "You are the agent. " + "s" * size}]
    for i in range(n):
        role = "user" if i % 2 == 0 else "assistant"
        body = OLDEST if i == 0 else (NEWEST if i == n - 1 else "mid-%d " % i + "m" * size)
        out.append({"role": role, "content": body})
    out.append({"role": "user", "content": ASK})
    return out


# ---------------------------------------------------------------------------
# G1 — messages=None is today's payload, byte for byte
# ---------------------------------------------------------------------------

def test_g1_no_messages_returns_the_ask_unchanged(monkeypatch):
    monkeypatch.setattr(config_access, "router_section", lambda: _cfg())
    assert pre_render.render_input(ASK) == ASK
    assert pre_render.render_input(ASK, None) == ASK
    assert pre_render.render_input(ASK, []) == ASK
    # and a messages list with nothing usable in it is the same contract
    assert pre_render.render_input(
        ASK, [{"role": "system", "content": "identity only"}]) == ASK


def test_g1_run_pre_render_with_no_messages_sends_the_bare_ask(armed):
    env = pre_render.run_pre_render("m64-g1", ASK)
    assert env, "the render must still happen"
    assert armed["prompt"] == ASK, armed["prompt"]
    assert env.get("payload_chars") == len(ASK)


# ---------------------------------------------------------------------------
# G3 — a first turn still renders
# ---------------------------------------------------------------------------

def test_g3_empty_history_still_renders(armed):
    env = pre_render.run_pre_render("m64-g3", ASK, messages=[])
    assert env, "empty history must not be a precondition"
    assert armed["prompt"] == ASK
    assert env.get("render"), env


# ---------------------------------------------------------------------------
# the labelled blocks
# ---------------------------------------------------------------------------

def test_the_payload_carries_conversation_and_voice_card(armed):
    env = pre_render.run_pre_render("m64-blocks", ASK, messages=_msgs())
    prompt = armed["prompt"]
    assert pre_render.HISTORY_LABEL in prompt, prompt[:400]
    assert pre_render.CARD_LABEL in prompt, prompt[:400]
    assert prompt.startswith(ASK), "the ask must stay the request it was"
    assert env.get("history_in_payload", 0) > 0, env


def test_the_conversation_block_never_repeats_the_ask(armed):
    pre_render.run_pre_render("m64-noask", ASK, messages=_msgs())
    prompt = armed["prompt"]
    assert prompt.count(ASK) == 1, "the ask appears more than once in the payload"


def test_the_conversation_block_excludes_system_messages(armed):
    pre_render.run_pre_render("m64-nosys", ASK,
                              messages=_msgs() + [{"role": "system",
                                                   "content": "SYSTEM-MARKER"}])
    assert "SYSTEM-MARKER" not in armed["prompt"], \
        "raw system/identity text reached the render; the card is its channel"


def test_memory_context_noise_is_stripped(armed):
    msgs = _msgs()
    msgs.insert(-1, {"role": "user", "content": "keep this\n<memory-context>graph noise"})
    pre_render.run_pre_render("m64-mem", ASK, messages=msgs)
    assert "graph noise" not in armed["prompt"]
    assert "keep this" in armed["prompt"]


# ---------------------------------------------------------------------------
# G2 — bounds
# ---------------------------------------------------------------------------

def test_history_is_bounded_and_drops_oldest_first(armed, monkeypatch):
    monkeypatch.setattr(config_access, "router_section",
                        lambda: _cfg(render_history_chars=200))
    env = pre_render.run_pre_render("m64-bound", ASK, messages=_msgs(n=12, size=120))
    hist = env.get("history_in_payload", 0)
    assert 0 < hist <= 200, hist
    assert NEWEST in armed["prompt"], "newest context must survive"
    assert OLDEST not in armed["prompt"], "oldest must be the first thing dropped"


def test_history_knob_zero_is_the_old_payload(armed, monkeypatch):
    monkeypatch.setattr(config_access, "router_section",
                        lambda: _cfg(render_history_chars=0))
    env = pre_render.run_pre_render("m64-off", ASK, messages=_msgs())
    assert armed["prompt"] == ASK
    assert env.get("history_in_payload", 0) == 0


def test_card_is_bounded_and_is_the_existing_builder(armed, monkeypatch):
    """The card is the EXISTING builder's output, bounded by its own knob.

    No second card mechanism: the payload's voice block is exactly what
    `persona_card.build_persona_context(messages)` returns, so the one budget
    that governs it is `persona_card_chars`. (The builder floors an enriched
    card at 400 chars and falls back to a 634-char compact card when the
    profile home is unreadable, so the knob is pinned at 800 here — the claim
    is "bounded by the knob", not "every knob value is honoured exactly".)
    """
    monkeypatch.setattr(config_access, "router_section",
                        lambda: _cfg(persona_card_chars=800))
    msgs = _msgs()
    expected = persona_card.build_persona_context(msgs)
    env = pre_render.run_pre_render("m64-card", ASK, messages=msgs)
    assert pre_render.CARD_LABEL in armed["prompt"]
    assert 0 < env.get("card_chars", 0) <= 800, env
    assert env.get("card_chars") == len(expected), env
    assert expected in armed["prompt"], "the card block is not the builder's output"


def test_the_card_is_absent_when_there_is_no_history(armed):
    pre_render.run_pre_render("m64-card-none", ASK, messages=[])
    assert pre_render.CARD_LABEL not in armed["prompt"]


def test_budget_truncates_history_then_card_and_never_the_ask(armed, monkeypatch):
    monkeypatch.setattr(config_access, "router_section",
                        lambda: _cfg(pre_render_prompt_chars=400,
                                     persona_card_chars=2500))
    long_ask = "A" * 300
    env = pre_render.run_pre_render("m64-budget", long_ask, messages=_msgs(n=12))
    prompt = armed["prompt"]
    assert prompt.startswith(long_ask), "THE ASK WAS TRUNCATED"
    assert len(prompt) <= 400, len(prompt)
    assert env.get("card_chars", 0) == 0, "the card must go before the ask does"


# ---------------------------------------------------------------------------
# the coverage gap: persona_card had no pin at all
# ---------------------------------------------------------------------------

def test_persona_card_is_bounded_and_never_raises(monkeypatch):
    monkeypatch.setattr(persona_card, "persona_card_chars_budget", lambda: 200)
    card = persona_card.build_persona_context(_msgs())
    assert isinstance(card, str) and card
    assert len(card) <= 200, len(card)
    # a broken conversation must degrade, not raise: the card is additive
    assert isinstance(persona_card.build_persona_context([{"role": None}]), str)
    assert isinstance(persona_card.build_persona_context(None), str)
