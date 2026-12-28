"""kernel/state/skills_index.py — profile skills index reader (EMIT-SCHEMA-2 §3.1, D1).

The reader behind ``context.card.procedures``: the profile's skill names as an
index — names only, one per line, sorted, deduped, capped at 40 names or 1200
chars (whichever binds first; O3 default, spec §14). No descriptions, no
bodies, no paths in the returned text.

Source: ``<skills_dir>/**/SKILL.md``. A skill's name is the frontmatter
``name:`` when present, else the enclosing directory name. Measured against
/opt/data/profiles/*/skills (11 profiles, 671 SKILL.md): 671/671 carry a
frontmatter ``name:``; 7 dirs (shadow, ``*.disabled``) have a name that differs
from the directory name — frontmatter wins there. A candidate containing a
path separator is rejected in favour of the directory name, so the returned
text cannot carry a path.

Missing or unreadable skills dir -> empty result, never raises (spec §3 C4:
the context builder never raises): ``skill_names()`` returns ``[]`` and
``skill_index()`` returns ``""`` — the same empty string the contract caller
puts in ``card.procedures``.

Caller contract (M03-02, ``pipeline/emit/context.py``): pass the profile's
skills directory and take ``skill_index(prof)`` for the slot text. Nothing
here reads config or the router — kernel is L0.
"""
from __future__ import annotations

import os
from typing import List

#: O3 default (§14): 40 names ...
SKILL_NAME_CAP = 40
#: ... or 1200 chars, whichever binds first.
SKILL_CHAR_CAP = 1200

#: Frontmatter is scanned only in this many leading lines; a SKILL.md whose
#: fence never closes still yields whatever name it declared before the cap.
_FRONTMATTER_MAX_LINES = 200


def _frontmatter_name(path: str) -> str:
    """The ``name:`` value of a SKILL.md frontmatter block, else ``""``.

    Reads only the leading ``---``-fenced block; a ``name:`` line in the body
    is never read. Any read error returns ``""`` (C4).
    """
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            if fh.readline().strip() != "---":
                return ""
            for _ in range(_FRONTMATTER_MAX_LINES):
                line = fh.readline()
                if not line:
                    break
                if line.strip() == "---":
                    break
                if line.startswith("name:"):
                    val = line[len("name:"):].strip()
                    if len(val) >= 2 and val[0] == val[-1] and val[0] in "\"'":
                        val = val[1:-1].strip()
                    return val
    except OSError:
        return ""
    return ""


def _clean_name(candidate: str) -> str:
    """A usable skill name, or ``""`` — never a path, never multi-line."""
    name = (candidate or "").strip()
    if not name or name in (".", ".."):
        return ""
    if "/" in name or "\\" in name or os.sep in name:
        return ""
    if any(ch in name for ch in "\r\n"):
        return ""
    return name


def skill_names(skills_dir: object, *, max_names: int = SKILL_NAME_CAP,
                max_chars: int = SKILL_CHAR_CAP) -> List[str]:
    """Sorted, deduped skill names for ``skills_dir``, capped on both axes.

    Args:
        skills_dir: the profile's skills directory (missing/unreadable -> ``[]``).
        max_names: name-count cap (first axis).
        max_chars: character cap measured on the ``"\\n".join`` text (second
            axis). A name whose addition would cross it ends the list.

    Returns:
        Names only (no paths, descriptions or bodies), sorted ascending.
    """
    try:
        base = os.fspath(skills_dir)
    except TypeError:
        return []
    if not isinstance(base, str) or not base or not os.path.isdir(base):
        return []

    found = set()
    try:
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames.sort()
            if "SKILL.md" not in filenames:
                continue
            name = _clean_name(
                _frontmatter_name(os.path.join(dirpath, "SKILL.md")))
            if not name:
                name = _clean_name(os.path.basename(dirpath))
            if name:
                found.add(name)
    except OSError:
        pass  # C4: never raises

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


def skill_index(skills_dir: object, *, max_names: int = SKILL_NAME_CAP,
                max_chars: int = SKILL_CHAR_CAP) -> str:
    """The ``context.card.procedures`` text: names, one per line, sorted.

    Missing dir -> ``""`` (spec §3 C4). Total length never exceeds
    ``max_chars`` and the line count never exceeds ``max_names``.
    """
    return "\n".join(
        skill_names(skills_dir, max_names=max_names, max_chars=max_chars))
