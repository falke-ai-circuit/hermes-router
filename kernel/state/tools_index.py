"""kernel/state/tools_index.py — request tools index reader (EMIT-SCHEMA-2 §3.2, D2).

The reader behind ``context.tools``: the tool names the live request payload
advertises, as an index — names only, one per line, sorted, deduped, capped at
60 names or 1200 chars (whichever binds first; O4 default, spec §14). No
descriptions, no parameter schemas, no paths in the returned text.

Source: the request dict's ``tools`` array (Declared: the request dict the
middleware receives IS ``api_kwargs``, which carries ``tools``; measured on a
request dump: body keys = ``model, messages, tools``). Each entry is an OpenAI
function-tool ``{"type":"function","function":{"name": ...}}``; a flat
``{"name": ...}`` entry is tolerated too. Only the name is ever read.

Missing key, ``None``, non-list, empty list, or a malformed entry -> empty /
skipped, never raises (spec §3 C4: the context builder never raises):
``tool_names()`` returns ``[]`` and ``tool_index()`` returns ``""`` — the same
empty string the contract caller puts in the ``tools`` slot.

Caller contract (M03-02, ``pipeline/emit/context.py``): pass the request dict's
``tools`` value (``api_kwargs.get("tools")``) and take ``tool_index(tools)``
for the slot text. Nothing here reads config or the router — kernel is L0.
"""
from __future__ import annotations

from typing import List

#: O4 default (§14): 60 names ...
TOOL_NAME_CAP = 60
#: ... or 1200 chars, whichever binds first (same char axis as the skills reader).
TOOL_CHAR_CAP = 1200


def _entry_name(entry: object) -> str:
    """The tool name carried by one ``tools`` entry, or ``""``.

    Reads ``function.name`` when ``function`` is a dict, else a flat ``name``.
    Never reads any other key (no descriptions, no parameters). A name that is
    not a non-empty string, or that carries a newline or a path separator, is
    rejected so the returned text cannot leak a path or forge a line.
    """
    if not isinstance(entry, dict):
        return ""
    raw = None
    fn = entry.get("function")
    if isinstance(fn, dict):
        raw = fn.get("name")
    if raw is None:
        raw = entry.get("name")
    if not isinstance(raw, str):
        return ""
    name = raw.strip()
    if not name or name in (".", ".."):
        return ""
    if any(ch in name for ch in "\r\n"):
        return ""
    if "/" in name or "\\" in name:
        return ""
    return name


def tool_names(tools: object, *, max_names: int = TOOL_NAME_CAP,
               max_chars: int = TOOL_CHAR_CAP) -> List[str]:
    """Sorted, deduped tool names from a request's ``tools`` array, capped.

    Args:
        tools: the request dict's ``tools`` value (missing / ``None`` /
            non-list / empty -> ``[]``).
        max_names: name-count cap (first axis).
        max_chars: character cap measured on the ``"\\n".join`` text (second
            axis). A name whose addition would cross it ends the list.

    Returns:
        Names only (no descriptions, parameters or schemas), sorted ascending.
    """
    if not isinstance(tools, (list, tuple)):
        return []

    found = set()
    for entry in tools:
        name = _entry_name(entry)
        if name:
            found.add(name)

    out: List[str] = []
    used = 0
    for name in sorted(found):
        if len(out) >= max_names:
            break
        add = len(name) + (1 if out else 0)
        if used + add > max_chars:
            break
        out.append(name)
        used += add
    return out


def tool_index(tools: object, *, max_names: int = TOOL_NAME_CAP,
               max_chars: int = TOOL_CHAR_CAP) -> str:
    """The ``context.tools`` text: names, one per line, sorted.

    Absent / malformed ``tools`` -> ``""`` (spec §3 C4). Total length never
    exceeds ``max_chars`` and the line count never exceeds ``max_names``.
    """
    return "\n".join(
        tool_names(tools, max_names=max_names, max_chars=max_chars))
