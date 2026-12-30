"""M04-01C one-shot: split decision.py into kernel/state/decision_store.py
and lanes/decision/{lane,extract,quality}.py (rows 29/30 folds).

Run once from the repo root. Every source line is preserved byte-for-byte
except cross-group Name references, which become `_m_<group>.<name>` so a
monkeypatch through the root decision shim is still seen by every caller.

lane/extract fold INTO the existing files (row 30 "(fold)"): the group body is
appended, collision names renamed (decision `_cfg` -> `_decision_cfg`), and the
imports the moved code needs are merged into the file header.
"""
from __future__ import annotations

import ast
import os

SRC = "decision.py"
DEST = {
    "store": "kernel/state/decision_store.py",
    "extract": "lanes/decision/extract.py",
    "quality": "lanes/decision/quality.py",
    "lane": "lanes/decision/lane.py",
}
STDLIB = ("from __future__ import annotations\n\nimport hashlib\nimport json\nimport logging\n"
          "import math\nimport os\nimport re\nimport threading\nimport time\n"
          "from collections import deque\nfrom typing import Any, Dict, List, Optional, Tuple\n")
DOCS = {
    "store": '"""kernel/state/decision_store.py — the decision ledger store (L0).\n\nSplit out of decision.py (M04-01C S3, row 29). Pure persistence: schema,'
             ' connect, counters, ledger write/read and the JSON sidecar helpers.\nNo hermes_router import: kernel is L0 (core-purity).\n"""',
    "quality": '"""lanes/decision/quality.py — option quality, fork shape and risk class.\n\nSplit out of decision.py (M04-01C S3, row 29). Heuristic shape/quality gates'
               ' over an extracted option set; never raises.\n"""',
}
ALIASES = {
    "store": [],
    "extract": ["lane", "quality", "store"],
    "quality": ["lane", "extract", "store"],
    "lane": ["extract", "quality", "store"],
}
IMPORT_LINE = {
    "extract": "import hermes_router.lanes.decision.extract as _m_extract  # noqa: F401",
    "quality": "import hermes_router.lanes.decision.extract as _m_extract  # noqa: F401",
    "lane": "import hermes_router.lanes.decision.extract as _m_extract  # noqa: F401\n"
            "import hermes_router.lanes.decision.quality as _m_quality  # noqa: F401\n"
            "import hermes_router.kernel.state.decision_store as _m_store  # noqa: F401",
}
MODIMPORT = {
    "extract": ["extract", "quality", "store"],
    "quality": ["lane", "extract", "store"],
    "lane": ["extract", "quality", "store"],
}
MODPATH = {
    "lane": "hermes_router.lanes.decision.lane",
    "extract": "hermes_router.lanes.decision.extract",
    "quality": "hermes_router.lanes.decision.quality",
    "store": "hermes_router.kernel.state.decision_store",
}
# names that move with their group although defined outside the line window
STORE_EXTRA = ("_NON_FORK_TRIGGERS", "FORK_TRIGGERS", "TRIGGER_KINDS", "is_decision_fork",
               "trigger_kind")
EXTRACT_EXTRA = ("clean_snippet",)
RENAME = {"_cfg": "_decision_cfg"}


def main() -> None:
    lines = open(SRC, encoding="utf-8").read().splitlines()
    tree = ast.parse("\n".join(lines))
    body = tree.body

    def nm(n):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            return n.name
        if isinstance(n, ast.Assign):
            for t in n.targets:
                if isinstance(t, ast.Name):
                    return t.id
        if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name):
            return n.target.id
        return None

    names: dict[str, str] = {}
    owner: list[str | None] = [None] * (len(lines) + 1)
    first_owned = None
    for node in body:
        name = nm(node)
        if name is None:
            continue
        ln = node.lineno
        if name in STORE_EXTRA:
            g = "store"
        elif name in EXTRACT_EXTRA:
            g = "extract"
        elif 1246 <= ln < 1580:
            g = "extract"
        elif 1580 <= ln < 2030:
            g = "quality"
        elif 5222 <= ln <= 5820:
            g = "store"
        else:
            g = "lane"
        names[name] = g
        if first_owned is None:
            first_owned = ln
        for i in range(ln, (node.end_lineno or ln) + 1):
            owner[i] = g
    # header (docstring + imports + early comments) belongs to nobody: rebuilt
    # fill gaps forward then backward
    nxt = None
    for i in range(len(lines), 0, -1):
        if owner[i] is not None:
            nxt = owner[i]
        elif nxt is not None:
            owner[i] = nxt
    prev = None
    for i in range(1, len(lines) + 1):
        if owner[i] is not None:
            prev = owner[i]
        elif prev is not None:
            owner[i] = prev
    # anything before the first owned line (module docstring/imports) is dropped:
    # each destination gets its own header.
    for i in range(1, first_owned or 1):
        owner[i] = None

    edits: dict[int, list[tuple[int, int, str]]] = {}
    for node in body:
        name = nm(node)
        if name is None:
            continue
        g = names[name]
        for sub in ast.walk(node):
            if isinstance(sub, ast.Name) and sub.id in names and sub.ctx is not ast.Store:
                tgt = names[sub.id]
                base = RENAME.get(sub.id, sub.id)
                if tgt != g:
                    repl = "_m_%s.%s" % (tgt, base)
                elif sub.id in RENAME:
                    repl = base
                else:
                    continue
                edits.setdefault(sub.lineno, []).append((sub.col_offset, sub.end_col_offset, repl))
            elif isinstance(sub, ast.Name) and sub.id in RENAME:
                edits.setdefault(sub.lineno, []).append(
                    (sub.col_offset, sub.end_col_offset, RENAME[sub.id]))
    # rename definitions of collided names too
    for node in body:
        name = nm(node)
        if name in RENAME and isinstance(node, ast.FunctionDef):
            edits.setdefault(node.lineno, []).append(
                (node.col_offset + 4, node.col_offset + 4 + len(name), RENAME[name]))

    # store purity: decision_miner.plugin_db_path() -> kernel-local helper
    store_body: list[str] = []
    for ln in range(1, len(lines) + 1):
        if owner[ln] != "store":
            continue
        text = lines[ln - 1]
        for start, end, repl in sorted(edits.get(ln, []), reverse=True):
            text = text[:start] + repl + text[end:]
        text = text.replace("from . import decision_miner", "")
        text = text.replace("decision_miner.plugin_db_path()", "_plugin_db_path()")
        store_body.append(text)
    while store_body and not store_body[0].strip():
        store_body.pop(0)
    while store_body and not store_body[-1].strip():
        store_body.pop()
    store_hdr = DOCS["store"] + "\n" + STDLIB + "\nlogger = logging.getLogger(\"hermes_router.decision\")\n\n\n" \
        "def _plugin_db_path() -> str:\n" \
        "    \"\"\"Plugin state DB path: hermes_home/hermes_router_state.db. '' on miss.\n\n" \
        "    Kernel-local copy of decision_miner.plugin_db_path (kept pure L0 so\n" \
        "    kernel/state imports no router module); decision_miner delegates here.\n" \
        "    \"\"\"\n" \
        "    try:\n        import hermes_constants\n" \
        "        return str(hermes_constants.get_hermes_home() / \"hermes_router_state.db\")\n" \
        "    except Exception:  # noqa: BLE001\n        return \"\"\n\n\n"
    os.makedirs("kernel/state", exist_ok=True)
    open(DEST["store"], "w", encoding="utf-8").write(store_hdr + "\n".join(store_body) + "\n")
    print("wrote", DEST["store"], len(store_body), "body lines")

    # quality: new file
    q_body = []
    for ln in range(1, len(lines) + 1):
        if owner[ln] != "quality":
            continue
        text = lines[ln - 1]
        for start, end, repl in sorted(edits.get(ln, []), reverse=True):
            text = text[:start] + repl + text[end:]
        q_body.append(text)
    while q_body and not q_body[0].strip():
        q_body.pop(0)
    while q_body and not q_body[-1].strip():
        q_body.pop()
    q_hdr = DOCS["quality"] + "\n" + STDLIB + "\n"
    for sib in ("lane", "extract", "store"):
        q_hdr += "import %s as _m_%s  # noqa: F401 — module alias (cycle-safe)\n" % (MODPATH[sib], sib)
    q_hdr += "\nlogger = logging.getLogger(\"hermes_router.decision\")\n\n\n"
    open(DEST["quality"], "w", encoding="utf-8").write(q_hdr + "\n".join(q_body) + "\n")
    print("wrote", DEST["quality"], len(q_body), "body lines")

    # extract + lane: fold INTO existing files (append body, merge imports)
    for g in ("extract", "lane"):
        path = DEST[g]
        existing = open(path, encoding="utf-8").read().splitlines()
        have = set()
        for ln in existing:
            s = ln.strip()
            if s.startswith("import ") or s.startswith("from "):
                have.add(s)
        body_out = []
        for ln in range(1, len(lines) + 1):
            if owner[ln] != g:
                continue
            text = lines[ln - 1]
            for start, end, repl in sorted(edits.get(ln, []), reverse=True):
                text = text[:start] + repl + text[end:]
            body_out.append(text)
        while body_out and not body_out[0].strip():
            body_out.pop(0)
        while body_out and not body_out[-1].strip():
            body_out.pop()
        add_imports = []
        for sib in MODIMPORT[g]:
            line = "import %s as _m_%s  # noqa: F401 — M04-01C fold" % (MODPATH[sib], sib)
            if line not in have:
                add_imports.append(line)
        merged = existing + ["", "", "# ---------------------------------------------------------------------------",
                             "# M04-01C S3: decision.py %s half folded in (structure-map row 29/30)" % g,
                             "# ---------------------------------------------------------------------------",
                             ""] + add_imports + ["", ""] + body_out
        open(path, "w", encoding="utf-8").write("\n".join(merged) + "\n")
        print("folded", g, len(body_out), "body lines ->", path)


if __name__ == "__main__":
    main()
