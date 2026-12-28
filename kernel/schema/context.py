"""kernel/schema/context.py — the 9-slot `context` table + caps (EMIT-SCHEMA-2 §3).

TABLE ONLY (M03-02): the context BUILDER — trim-to-cap, trimmed[], the source
readers — is M03-08's (`pipeline/emit/context.py`). Every cap is a row of this
table, never a runtime knob (§4.7 frozen constants). The slots are 9 leaves over
7 top-level JSON keys: objective, task, ask, history, card.persona,
card.procedures, tools, last_action.tool, last_action.result.
"""
from __future__ import annotations

from typing import Dict, Tuple

#: 9 leaf slot names, in table order (§3).
CONTEXT_SLOTS: Tuple[str, ...] = (
    "objective", "task", "ask", "history", "card.persona",
    "card.procedures", "tools", "last_action.tool", "last_action.result")

#: 7 top-level JSON keys (C1: one key set for every lane; absent value -> "").
CONTEXT_TOP_KEYS: Tuple[str, ...] = (
    "objective", "task", "ask", "history", "card", "tools", "last_action")

#: slot -> live cap (§3 table / §3.1 / §3.2 / O3-O4).
CONTEXT_CAPS: Dict[str, int] = {
    "objective": 400,
    "task": 400,
    "ask": 1500,
    "history": 900,
    "card.persona": 4000,
    "card.procedures": 1200,
    "tools": 1200,
    "last_action.tool": 80,
    "last_action.result": 4000,
}

#: Name-count caps (whichever binds first against the char cap).
CONTEXT_NAME_CAPS: Dict[str, int] = {
    "card.procedures": 40,
    "tools": 60,
}

#: slot -> source reading (§3 table; wiring is M03-08).
CONTEXT_SOURCES: Dict[str, str] = {
    "objective": "decision.session_anchor().final_objective",
    "task": "decision.session_anchor().rolling_task",
    "ask": "incoming user row",
    "history": "decision.session_anchor().session_context",
    "card.persona": "persona_card.role_card(purpose=read|render)",
    "card.procedures": "kernel.state.skills_index.skill_index",
    "tools": "kernel.state.tools_index.tool_index",
    "last_action.tool": "reflex_lane._last_action_tool(messages)",
    "last_action.result": "last tool result text",
}
