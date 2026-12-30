"""Uncensored lane prompt — history bounding, prior-render carry, prompt parts.

Split out of pre_render.py (M04-01A S3). Builds the render request text; never
calls the provider.
"""

from __future__ import annotations

import hashlib
import json
import re
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

try:  # M92 — the RENDER/1 contract is additive; a missing module is knob-off
    from hermes_router import unc_template
except Exception:  # noqa: BLE001 — template is additive, never a precondition
    unc_template = None  # type: ignore[assignment]

from . import knobs as _m_knobs

def _bounded_history(messages: Any, ask: str, limit: int) -> str:
    """The conversation block the render is shown, oldest dropped first.

    Three rules, each with a reason:

    * the ASK ITSELF is never in here — it is the request, and repeating it
      inside the material makes the render answer a copy of its own prompt;
    * `system` messages never enter — the DNA/persona content reaches the
      render through the voice card only. This is repo doctrine, not a new
      invention: `render_payload.build_render_payload` states it because a
      lane handed the raw system block rendered an audit of the harness
      instead of an answer;
    * newest messages are kept and the OLDEST are dropped once the budget is
      spent, so a bounded block is the most recent context rather than the
      opening of the session.

    Returns "" when there is nothing to show. Never raises.
    """
    try:
        budget = int(limit)
        if budget <= 0 or not isinstance(messages, list):
            return ""
        ask_s = str(ask or "").strip()
        lines = []
        for m in reversed(messages):
            if budget <= 0:
                break
            if not isinstance(m, dict):
                continue
            role = str(m.get("role") or "?").strip().lower()
            if role == "system":
                continue
            text = str(m.get("content") or "").strip()
            if not text:
                continue
            # The platform appends a <memory-context> block to the user
            # message (recalled graph facts). It is not conversation, and the
            # dispatcher strips it before routing; strip it here too so graph
            # noise can never reach the renderer.
            _mc = text.find("<memory-context>")
            if _mc != -1:
                text = text[:_mc].rstrip()
                if not text:
                    continue
            if ask_s and text.strip() == ask_s:
                continue
            line = "%s: %s" % (role, text)
            if len(line) > budget:
                line = line[:budget]
            lines.append(line)
            budget -= len(line) + 1
        if not lines:
            return ""
        return "\n".join(reversed(lines))
    except Exception:  # noqa: BLE001 — history is additive, never a precondition
        return ""


def _compose_render_input(ask: str, history: str, card: str,
                          prior: str = "", template: str = "") -> str:
    """(labelled blocks + ask) — the exact text the render model is asked.

    The ASK IS NEVER TRUNCATED and never relabelled: it stays the request.

    Two shapes, and the difference is the PRIOR MATERIAL:

    * no prior block -> the ask LEADS and the material is attached beneath it,
      unchanged byte for byte. That is the `messages=None` contract and the
      shape every turn has today;
    * with a prior block -> the material comes FIRST and the ask is LAST. The
      spec fixes both ends of this: the ask stays last and prior material must
      never be the final thing the model reads. Material-first is the only
      arrangement where both hold, and it is what "prepend" means here.

    Empty blocks are dropped, never rendered as empty labels.
    """
    ask_s = str(ask or "")
    blocks = []
    if str(prior or "").strip():
        blocks.append(str(prior))
    if str(history or "").strip():
        blocks.append(_m_knobs.HISTORY_LABEL + "\n" + str(history))
    if str(card or "").strip():
        blocks.append(_m_knobs.CARD_LABEL + "\n" + str(card))
    if str(template or "").strip():
        blocks.append(str(template))
    if not blocks:
        return ask_s
    if str(prior or "").strip():
        # PRIOR MATERIAL IS IN PLAY: material first, ask last, unbroken.
        blocks.append(ask_s)
        return "\n\n".join(blocks)
    return ask_s + "\n\n" + "\n\n".join(blocks)


def _prior_block(prev: str, ask: str) -> Tuple[str, int]:
    """(labelled prior-material block, material chars) — ("", 0) when dropped.

    Three drops, each silent and each for a reason:
      * the knob is 0/unreadable -> OFF is the default and a broken config must
        not start prepending material;
      * nothing previous, or whitespace only -> there is no material;
      * the previous render IS this ask (a repeated request) -> it would answer
        itself, exactly the duplication the history block already refuses.

    Over the cap the block keeps HEAD and TAIL and states how much is missing:
    a render's decisions live at both ends, and a silent cut invites the reader
    to judge the lane on a fragment.
    """
    try:
        cap = _m_knobs.prev_chars()
        if cap <= 0:
            return "", 0
        body = str(prev or "")
        if not body.strip():
            return "", 0
        ask_s = str(ask or "").strip()
        if ask_s and body.strip() == ask_s:
            return "", 0
        if len(body) > cap:
            head = max(1, int(cap * 0.6))
            tail = max(0, cap - head)
            omitted = len(body) - head - tail
            body = (body[:head] + "\n" + (_m_knobs.PREV_OMITTED_NOTE % omitted) + "\n"
                    + (body[-tail:] if tail else ""))
        return _m_knobs.PREV_LABEL + "\n" + body + "\n" + _m_knobs.PREV_END_LABEL, len(body)
    except Exception:  # noqa: BLE001 — prior material is additive, never required
        return "", 0


def render_input_parts_with_prior(ask: str, messages: Any = None,
                                  prev: str = "") -> Tuple[str, int, int, int]:
    """(payload, history_chars, card_chars, prior_chars_in_payload).

    The prior-aware arm. When no prior block survives (knob off, nothing
    previous, or the previous render IS the ask) this delegates to
    `render_input_parts`, so the knob-off payload is that function's bytes by
    construction rather than by re-derivation.

    Bounds, in the order the spec fixes them: history is capped by
    `render_history_chars` (0 = off), the prior block by `render_prev_chars`,
    the card by `persona_card_chars`. If the composed payload still exceeds
    `pre_render_prompt_chars` the cuts are HISTORY first, then the prior block,
    then the card. The ask is never touched — a truncated ask is a different
    request, not a smaller one.

    Once the prior block is cut the payload's other material is exactly today's
    set, so it is composed in today's order (ask first) — a budget fallback
    lands on the legacy shape instead of a third arrangement.
    """
    ask_s = str(ask or "")
    tpl = _m_knobs._template_block()
    prior, prior_chars = _prior_block(prev, ask_s)
    if not prior:
        payload, hist, card = render_input_parts(ask_s, messages)
        return payload, hist, card, 0
    try:
        cap = _m_knobs.history_chars()
        history = ""
        if isinstance(messages, list) and cap > 0:
            history = _bounded_history(messages, ask_s, cap)
        card = ""
        if history:
            try:
                from hermes_router import persona_card as _pc

                card = str(_pc.build_persona_context(messages) or "")
            except Exception:  # noqa: BLE001 — a missing card is not a skip
                card = ""
        budget = _m_knobs.prompt_chars()
        payload = _compose_render_input(ask_s, history, card, prior, tpl)
        if len(payload) <= budget:
            return payload, len(history), len(card), prior_chars
        # CUT HISTORY FIRST, keeping the prior block and the card whole. The
        # room subtracts the label and the two separators the block adds, so the
        # trimmed block lands INSIDE the budget instead of one label over it.
        # The template block rides the base compose, so its cost (and its
        # separator) is already reserved here.
        room = (budget
                - len(_compose_render_input(ask_s, "", card, prior, tpl))
                - len(_m_knobs.HISTORY_LABEL) - 3)
        history = _bounded_history(messages, ask_s, max(0, room)) if room > 0 else ""
        payload = _compose_render_input(ask_s, history, card, prior, tpl)
        if len(payload) <= budget:
            return payload, len(history), len(card), prior_chars
        # THEN THE PRIOR BLOCK.
        payload = _compose_render_input(ask_s, history, card, "", tpl)
        if len(payload) <= budget:
            return payload, len(history), len(card), 0
        # THEN THE CARD.
        payload = _compose_render_input(ask_s, history, "", "", tpl)
        if len(payload) <= budget:
            return payload, len(history), 0, 0
        return _compose_render_input(ask_s, "", "", "", tpl), 0, 0, 0
    except Exception:  # noqa: BLE001 — the render input must never cost a turn
        try:
            payload, hist, card = render_input_parts(ask_s, messages)
            return payload, hist, card, 0
        except Exception:  # noqa: BLE001
            return ask_s, 0, 0, 0


def render_input_parts(ask: str, messages: Any = None) -> Tuple[str, int, int]:
    """(payload, history_chars_in_payload, card_chars_in_payload).

    `messages=None` or empty returns the ask EXACTLY as before — a first turn
    has no history and must still render, and the old payload is the contract
    for every call that does not pass a conversation.

    Bounds, in the order the spec fixes them: history is capped by
    `render_history_chars` (0 = off), the card by `persona_card_chars` (the
    card builder's own budget, not a second mechanism), and if the composed
    payload still exceeds `pre_render_prompt_chars` the HISTORY is cut first,
    then the card. The ask is never touched — a truncated ask is a different
    request, not a smaller one.
    """
    ask_s = str(ask or "")
    tpl = ""
    try:
        tpl = _m_knobs._template_block()
        if not isinstance(messages, list) or not messages:
            return _compose_render_input(ask_s, "", "", "", tpl), 0, 0
        cap = _m_knobs.history_chars()
        history = _bounded_history(messages, ask_s, cap) if cap > 0 else ""
        if not history:
            # No usable history: today's payload. A card alone would be a new
            # block on a turn that has no conversation to attribute it to.
            return _compose_render_input(ask_s, "", "", "", tpl), 0, 0
        card = ""
        try:
            from hermes_router import persona_card as _pc

            card = str(_pc.build_persona_context(messages) or "")
        except Exception:  # noqa: BLE001 — a missing card is not a skip
            card = ""
        prompt = _compose_render_input(ask_s, history, card, "", tpl)
        budget = _m_knobs.prompt_chars()
        if len(prompt) <= budget:
            return prompt, len(history), len(card)
        # Over budget: cut HISTORY first, keeping the card whole, then drop the
        # card. The ask's own length is subtracted, never reduced. The template
        # block is never cut, so its cost (plus its separator) is reserved.
        _overhead = len(_m_knobs.HISTORY_LABEL) + len(_m_knobs.CARD_LABEL) + 6
        _tpl_cost = len(tpl) + (2 if tpl else 0)
        room = max(0, budget - len(ask_s) - len(card) - _overhead - _tpl_cost)
        trimmed = _bounded_history(messages, ask_s, room)
        prompt = _compose_render_input(ask_s, trimmed, card, "", tpl)
        if len(prompt) <= budget:
            return prompt, len(trimmed), len(card)
        prompt = _compose_render_input(ask_s, trimmed, "", "", tpl)
        if len(prompt) <= budget:
            return prompt, len(trimmed), 0
        return _compose_render_input(ask_s, "", "", "", tpl), 0, 0
    except Exception:  # noqa: BLE001 — the render input must never cost a turn
        try:
            return _compose_render_input(ask_s, "", "", "", tpl), 0, 0
        except Exception:  # noqa: BLE001
            return ask_s, 0, 0


def render_input(ask: str, messages: Any = None) -> str:
    """The payload text alone — see `render_input_parts`."""
    return render_input_parts(ask, messages)[0]


#: M87 — margin kept back from the render ceiling so the tool loop returns on
#: its own deadline before `render_with_ceiling` abandons the worker thread.
UNC_TOOLS_MARGIN_S = 1.0
