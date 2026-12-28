"""pipeline/emit/context.py — the 9-slot context builder (EMIT-SCHEMA-2 §3).

The TABLE lives in ``kernel/schema/context.py`` (CONTEXT_SLOTS,
CONTEXT_TOP_KEYS, CONTEXT_CAPS, CONTEXT_NAME_CAPS, CONTEXT_SOURCES); this
module is the BUILDER: it fills the table from the live sources, enforces the
character caps and the name caps (whichever binds first for
``card.procedures`` and ``tools``), and records every cut in ``trimmed[]``.

Contract (spec §3 C1–C4, E7, E8):
  * 7 top-level keys, 9 leaves; an ABSENT value is ``""`` — never ``None``,
    never a missing key.
  * ``build_context(...) -> {"context": {...}, "trimmed": [...]}``.
  * ``trimmed[]`` holds one entry per slot that was cut:
    ``{"slot", "cap", "reason", "before", "after"}`` (+ ``names_before`` /
    ``names_after`` when the name cap bound).
  * D1/D2 are wired here: ``card.procedures`` is read through
    ``kernel.state.skills_index.skill_index`` and ``tools`` through
    ``kernel.state.tools_index.tool_index`` (both names-only).
  * NEVER RAISES: any bad input or source failure yields the empty context.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Mapping, Optional, Tuple

from ...kernel.schema import context as _table
from ...kernel.state import skills_index as _skills
from ...kernel.state import tools_index as _tools


def empty_context() -> Dict[str, Any]:
    """The all-absent context: 7 keys, every leaf ``""`` (spec §3 C1)."""
    return {
        "objective": "",
        "task": "",
        "ask": "",
        "history": "",
        "card": {"persona": "", "procedures": ""},
        "tools": "",
        "last_action": {"tool": "", "result": ""},
    }


def flatten(context: Any) -> Dict[str, str]:
    """The 9 leaves of a context as ``leaf_path -> text``. Tolerant."""
    out: Dict[str, str] = {}
    if not isinstance(context, Mapping):
        context = {}
    for path in _table.CONTEXT_SLOTS:
        cur: Any = context
        for part in path.split("."):
            cur = cur.get(part) if isinstance(cur, Mapping) else None
        out[path] = cur if isinstance(cur, str) else ""
    return out


def _clip(slot: str, text: Any, cap: int,
          trimmed: List[Dict[str, Any]]) -> str:
    s = text if isinstance(text, str) else ("" if text is None else str(text))
    if len(s) <= cap:
        return s
    trimmed.append({"slot": slot, "cap": int(cap), "reason": "chars",
                    "before": len(s), "after": int(cap)})
    return s[:int(cap)]


def _clip_index(slot: str, text: str, name_cap: int, char_cap: int,
                trimmed: List[Dict[str, Any]]) -> str:
    """Enforce the name cap AND the char cap on a one-name-per-line index."""
    names = [ln for ln in str(text or "").splitlines() if ln.strip()]
    kept: List[str] = []
    used = 0
    reason = ""
    for name in names:
        if len(kept) >= name_cap:
            reason = "names"
            break
        add = len(name) + (1 if kept else 0)
        if used + add > char_cap:
            reason = (reason + "+chars") if reason else "chars"
            break
        kept.append(name)
        used += add
    if reason:
        trimmed.append({"slot": slot, "cap": int(char_cap), "reason": reason,
                        "names_cap": int(name_cap),
                        "names_before": len(names), "names_after": len(kept),
                        "before": len(str(text or "")),
                        "after": len("\n".join(kept))})
    return "\n".join(kept)


def _text_of(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, Mapping):
                if item.get("type") == "text" and isinstance(item.get("text"), str):
                    parts.append(item["text"])
            elif isinstance(item, str):
                parts.append(item)
        return "\n".join(parts)
    return "" if content is None else str(content)


def ask_from_messages(messages: Iterable[Any]) -> str:
    """Text of the last user row in a messages array ("" when absent)."""
    last = ""
    for msg in messages or []:
        if isinstance(msg, Mapping) and msg.get("role") == "user":
            t = _text_of(msg.get("content"))
            if t.strip():
                last = t
    return last


def last_action_from_messages(messages: Iterable[Any]) -> Tuple[str, str]:
    """(tool, result) for the last tool call / tool result in messages."""
    tool = ""
    result = ""
    for msg in messages or []:
        if not isinstance(msg, Mapping):
            continue
        role = msg.get("role")
        if role == "assistant":
            calls = msg.get("tool_calls") or []
            for call in calls if isinstance(calls, list) else []:
                fn = call.get("function") if isinstance(call, Mapping) else None
                name = (fn or {}).get("name") if isinstance(fn, Mapping) else ""
                if name:
                    tool = str(name)
        elif role == "tool":
            t = _text_of(msg.get("content"))
            if t:
                result = t
    return tool, result


def build_context(*,
                  objective: Any = "",
                  task: Any = "",
                  ask: Any = "",
                  history: Any = "",
                  persona: Any = "",
                  procedures: Any = None,
                  skills_dir: Any = "",
                  tools: Any = None,
                  tools_text: Any = None,
                  messages: Optional[Iterable[Any]] = None,
                  last_action_tool: Any = None,
                  last_action_result: Any = None) -> Dict[str, Any]:
    """Build the 9-slot context + trimmed[] (see module docstring). Never raises."""
    trimmed: List[Dict[str, Any]] = []
    try:
        caps = _table.CONTEXT_CAPS
        ncaps = _table.CONTEXT_NAME_CAPS
        if ask in (None, "") and messages:
            ask = ask_from_messages(messages)
        if last_action_tool is None or last_action_result is None:
            mtool, mres = last_action_from_messages(messages or [])
            if last_action_tool is None:
                last_action_tool = mtool
            if last_action_result is None:
                last_action_result = mres
        # D1: card.procedures from the skills index (names-only reader).
        # The reader's own caps are lifted here so THIS builder sees the full
        # list and is the one place that cuts + records trimmed[] (whichever
        # binds first: name cap or char cap).
        if procedures is None:
            procedures = "\n".join(_skills.skill_names(
                skills_dir, max_names=10 ** 6, max_chars=10 ** 9)) if skills_dir else ""
        # D2: tools from the tools index (names-only reader).
        if tools_text is None:
            tools_text = "\n".join(_tools.tool_names(
                tools, max_names=10 ** 6, max_chars=10 ** 9)) if tools is not None else ""

        ctx = empty_context()
        ctx["objective"] = _clip("objective", objective, caps["objective"], trimmed)
        ctx["task"] = _clip("task", task, caps["task"], trimmed)
        ctx["ask"] = _clip("ask", ask, caps["ask"], trimmed)
        ctx["history"] = _clip("history", history, caps["history"], trimmed)
        ctx["card"]["persona"] = _clip("card.persona", persona,
                                       caps["card.persona"], trimmed)
        ctx["card"]["procedures"] = _clip_index(
            "card.procedures", str(procedures or ""),
            ncaps["card.procedures"], caps["card.procedures"], trimmed)
        ctx["tools"] = _clip_index(
            "tools", str(tools_text or ""),
            ncaps["tools"], caps["tools"], trimmed)
        ctx["last_action"]["tool"] = _clip(
            "last_action.tool", last_action_tool or "",
            caps["last_action.tool"], trimmed)
        ctx["last_action"]["result"] = _clip(
            "last_action.result", last_action_result or "",
            caps["last_action.result"], trimmed)
        return {"context": ctx, "trimmed": trimmed}
    except Exception:  # noqa: BLE001 — the builder never raises (spec §3)
        return {"context": empty_context(), "trimmed": []}
