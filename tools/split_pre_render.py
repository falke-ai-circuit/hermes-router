"""M04-01A one-shot: split pre_render.py into lanes/uncensored/{knobs,lane,prompt,render}.py.

Run once from the repo root. Preserves every source line byte-for-byte except
cross-module Name references, which become `_m_<group>.<name>` so that a
monkeypatch through the root pre_render shim is still seen by every caller.
"""
from __future__ import annotations

import ast
import os

SRC = "pre_render.py"
OUT = {
    "knobs": "lanes/uncensored/knobs.py",
    "lane": "lanes/uncensored/lane.py",
    "prompt": "lanes/uncensored/prompt.py",
    "render": "lanes/uncensored/render.py",
}
DOCS = {
    "knobs": '"""Uncensored lane knobs — config keys, defaults, frame styles, display modes.\n\nSplit out of pre_render.py (M04-01A S3). One reader for the lane\'s config\nsection: every default below governs only when the key is absent.\n"""',
    "lane": '"""Uncensored lane state — lane material store, envelope, chain continuity, gate.\n\nSplit out of pre_render.py (M04-01A S3). Fail-open per-session records; no\nfunction here raises into a seam.\n"""',
    "prompt": '"""Uncensored lane prompt — history bounding, prior-render carry, prompt parts.\n\nSplit out of pre_render.py (M04-01A S3). Builds the render request text; never\ncalls the provider.\n"""',
    "render": '"""Uncensored lane render — provider call, ceiling, inject, POST pass-through.\n\nSplit out of pre_render.py (M04-01A S3). run_pre_render / inject_render /\npost_turn stay fail-quiet and total.\n"""',
}
IMPORTS = """from __future__ import annotations

import hashlib
import json
import re
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

try:  # M92 — the RENDER/1 contract is additive; a missing module is knob-off
    from . import template as unc_template
except Exception:  # noqa: BLE001 — template is additive, never a precondition
    unc_template = None  # type: ignore[assignment]
"""
# sibling aliases each group needs (acyclic: knobs <- lane, prompt <- render)
ALIASES = {
    "knobs": [],
    "lane": ["knobs"],
    "prompt": ["knobs"],
    "render": ["knobs", "lane", "prompt"],
}


def main() -> None:
    lines = open(SRC, encoding="utf-8").read().splitlines()
    tree = ast.parse("\n".join(lines))
    owner: list[str | None] = [None] * (len(lines) + 1)
    names: dict[str, str] = {}
    body = tree.body

    def group_of(node: ast.stmt) -> str | None:
        if isinstance(node, (ast.Import, ast.ImportFrom, ast.Expr)) and node.lineno < 60:
            return None  # header: rebuilt per module
        if isinstance(node, ast.FunctionDef):
            if node.name in ("_sha", "_turn_id"):
                return "knobs"
            ln = node.lineno
            if ln < 660:
                return "knobs"
            if ln < 1227:
                return "lane"
            if ln < 1497:
                return "prompt"
            return "render"
        ln = node.lineno
        if ln < 647:
            return "knobs"
        if ln <= 658:
            return "lane"
        if ln < 1497:
            return "prompt"
        return "render"

    first_owned = None
    for node in body:
        g = group_of(node)
        if g is None:
            continue
        if first_owned is None:
            first_owned = node.lineno
        for ln in range(node.lineno, (node.end_lineno or node.lineno) + 1):
            owner[ln] = g
        for tgt in ast.walk(node):
            if isinstance(tgt, ast.FunctionDef) and tgt in body:
                names[tgt.name] = g
            elif isinstance(tgt, ast.Name) and isinstance(tgt.ctx, ast.Store):
                pass
        # module-level assignments define names too
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name):
                    names[t.id] = g
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names[node.target.id] = g

    # fill gaps (comments / blanks): attach to the next owned line, else previous
    nxt = None
    for ln in range(len(lines), 0, -1):
        if owner[ln] is not None:
            nxt = owner[ln]
        elif nxt is not None and ln >= (first_owned or 1):
            owner[ln] = nxt
    prev = None
    for ln in range(1, len(lines) + 1):
        if owner[ln] is not None:
            prev = owner[ln]
        elif prev is not None:
            owner[ln] = prev

    # cross-group name rewrites: (line, start_col, end_col) -> replacement
    edits: dict[int, list[tuple[int, int, str]]] = {}
    for node in body:
        g = owner[node.lineno] if node.lineno <= len(lines) else None
        if g is None:
            continue
        for sub in ast.walk(node):
            if isinstance(sub, ast.Name) and sub.id in names and names[sub.id] != g:
                # `template` colours etc — only real module-level symbols are in names
                repl = "_m_%s.%s" % (names[sub.id], sub.id)
                edits.setdefault(sub.lineno, []).append((sub.col_offset, sub.end_col_offset, repl))

    os.makedirs("lanes/uncensored", exist_ok=True)
    for g, path in OUT.items():
        buf = [DOCS[g], "", IMPORTS]
        for sib in ALIASES[g]:
            buf.append("from . import %s as _m_%s" % (sib, sib))
        buf.append("")
        run: list[str] = []
        for ln in range(1, len(lines) + 1):
            if owner[ln] != g:
                continue
            text = lines[ln - 1]
            for start, end, repl in sorted(edits.get(ln, []), reverse=True):
                text = text[:start] + repl + text[end:]
            run.append(text)
        # trim leading/trailing blank runs
        while run and not run[0].strip():
            run.pop(0)
        while run and not run[-1].strip():
            run.pop()
        buf.extend(run)
        open(path, "w", encoding="utf-8").write("\n".join(buf) + "\n")
        print("wrote", path, len(run), "lines")


if __name__ == "__main__":
    main()
