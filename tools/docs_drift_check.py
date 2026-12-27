#!/usr/bin/env python3
"""docs-drift check — two mechanical checks of the docs against the tree.

Default (no flags): every module path named in the architecture.md module
table must exist in the tree. Fails (exit 1) on drift.

``--anchors`` (G2, M02-10): every ``module[.symbol]:LINE`` anchor in
docs/mechanisms.md must still point at its code. For each anchor the check
fails when

  (a) the line is past EOF of the module it names,
  (b) the named symbol is not DEFINED within ±3 lines of the anchor, or
  (c) the named symbol is not defined in the module at all.

A bare ``symbol:LINE`` anchor resolves against the module most recently named
in the doc (the stateful "current module"), and a bare ``:LINE`` continuation
is skipped. Symbol definitions come from the AST (def / class / assignment
targets), never from grep: a name that merely appears in a docstring or a
comment is not a definition.

Scope is docs/mechanisms.md on purpose — it is the living mechanism map. The
review/spec artefacts beside it (M41-01_SPEC.md, r76-p4-refactor-plan.md, …)
are point-in-time records of a commit that no longer exists; re-anchoring them
would be archaeology, not alignment.
"""
import argparse
import ast
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOC = os.path.join(ROOT, "docs", "architecture.md")

# ``module.py`` backticked rows in the module tables
PATH_RE = re.compile(r"`((?:core|features|passes|gate|api|lanes)/[A-Za-z0-9_./-]+\.py)`")
# bare top-level names in the table (e.g. `classifier.py`)
BARE_RE = re.compile(r"\| \| `([A-Za-z0-9_./-]+\.py)`")

# Module resolution prefixes — the same list the module-existence check uses.
PREFIXES = ["", "core/", "features/", "passes/", "gate/", "api/", "lanes/",
            "hermes_router/", "features/banners/", "features/envelope/",
            "features/detection/", "features/patterns/", "scripts/", "tools/"]

# --------------------------------------------------------------------------- #
# G2 — anchor check (docs/mechanisms.md)
# --------------------------------------------------------------------------- #
ANCHOR_DOCS = ("docs/mechanisms.md",)
ANCHOR_TOLERANCE = 3          # a symbol may be defined ±3 lines around the anchor

TOKEN_RE = re.compile(r"`([^`\n]+)`")
# `mod.py:LINE [symbol]` | `mod.py::symbol:LINE` | `mod.symbol:LINE`
ANCHOR_RE = re.compile(
    r"^(?:(?P<mod>[A-Za-z0-9_./-]+?\.py)"
    r"(?:::(?P<symA>[A-Za-z_][A-Za-z0-9_]*))?"
    r"|(?P<mod2>[A-Za-z0-9_./-]+)\.(?P<symB>[A-Za-z_][A-Za-z0-9_]*))?"
    r":(?P<line>\d+)(?:\s+(?P<trail>[A-Za-z_][A-Za-z0-9_]*))?$"
)
# `symbol:LINE` or `symbol():LINE` (module from the doc's current context)
SYMBOL_ONLY_RE = re.compile(
    r"^(?P<sym>[A-Za-z_][A-Za-z0-9_]*)(?:\(\))?:(?P<line>\d+)$")


def resolve_module(module, root=None):
    """Path of ``module`` (``core/x`` or ``core/x.py``) under root, else None."""
    if not module:
        return None
    root = root or ROOT
    stem = module[:-3] if module.endswith(".py") else module
    for prefix in PREFIXES:
        rel = prefix + stem + ".py"
        if os.path.exists(os.path.join(root, rel)):
            return rel
    return None


def symbol_table(rel_path, root=None):
    """{name: [definition line numbers]} for a module, from its AST.

    def / async def / class / assignment targets / annotated assignments. A
    name only mentioned in a docstring or a comment is not a definition.
    """
    root = root or ROOT
    with open(os.path.join(root, rel_path), encoding="utf-8", errors="replace") as fh:
        src = fh.read()
    table = {}
    for node in ast.walk(ast.parse(src, filename=rel_path)):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            table.setdefault(node.name, []).append(node.lineno)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    table.setdefault(target.id, []).append(node.lineno)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            table.setdefault(node.target.id, []).append(node.lineno)
    return table


def iter_anchors(text, root=None):
    """Yield (doc_lineno, token, module, symbol, line) for every anchor.

    ``module`` is the token's own module, or the doc's current module for a
    bare ``symbol:LINE`` / ``:LINE`` continuation (the ``current`` module is
    updated by ANY backticked token that names a resolvable module, with or
    without a line number).
    """
    root = root or ROOT
    current = None
    for doc_line, line in enumerate(text.splitlines(), 1):
        for token in TOKEN_RE.findall(line):
            match = ANCHOR_RE.match(token)
            if match:
                module = match.group("mod") or match.group("mod2")
                symbol = match.group("symA") or match.group("symB") or match.group("trail")
                if resolve_module(module, root):
                    current = module
                if module is None and symbol is None:
                    yield doc_line, token, current, None, int(match.group("line"))
                    continue
                yield doc_line, token, module, symbol, int(match.group("line"))
                continue
            match = SYMBOL_ONLY_RE.match(token)
            if match:
                yield (doc_line, token, current, match.group("sym"),
                       int(match.group("line")))
                continue
            if resolve_module(token, root):
                current = token


def anchor_failures(root=None, doc_rel="docs/mechanisms.md"):
    """List of drift rows for one doc; an empty list means the anchors hold."""
    root = root or ROOT
    with open(os.path.join(root, doc_rel), encoding="utf-8") as fh:
        text = fh.read()
    failures = []
    for doc_line, token, module, symbol, line in iter_anchors(text, root):
        rel = resolve_module(module, root) if module else None
        if not rel:
            failures.append(
                f"{doc_rel}:{doc_line}: `{token}` — module {module!r} does not resolve")
            continue
        with open(os.path.join(root, rel), encoding="utf-8", errors="replace") as fh:
            n_lines = len(fh.read().splitlines())
        if line > n_lines:
            failures.append(
                f"{doc_rel}:{doc_line}: `{token}` — line {line} is past EOF ({rel} has {n_lines})")
            continue
        if not symbol:
            continue
        hits = symbol_table(rel, root).get(symbol)
        if not hits:
            failures.append(
                f"{doc_rel}:{doc_line}: `{token}` — symbol {symbol!r} is not defined in {rel}")
            continue
        nearest = min(hits, key=lambda h: abs(h - line))
        if abs(nearest - line) > ANCHOR_TOLERANCE:
            failures.append(
                f"{doc_rel}:{doc_line}: `{token}` — {symbol!r} is defined at {rel}:{nearest},"
                f" {abs(nearest - line)} lines from the anchor (tolerance ±{ANCHOR_TOLERANCE})")
    return failures


def check_anchors():
    """Print the anchor report for ANCHOR_DOCS; returns the exit code."""
    total = 0
    failures = []
    for doc_rel in ANCHOR_DOCS:
        with open(os.path.join(ROOT, doc_rel), encoding="utf-8") as fh:
            total += len(list(iter_anchors(fh.read(), ROOT)))
        failures.extend(anchor_failures(ROOT, doc_rel))
    if failures:
        print("docs-drift --anchors: DRIFT (%d of %d anchors)" % (len(failures), total))
        for row in failures:
            print("  -", row)
        return 1
    print("docs-drift --anchors: OK — %d anchors resolve (module, line and symbol)" % total)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="docs drift check")
    parser.add_argument("--anchors", action="store_true",
                        help="check the docs/mechanisms.md line anchors (G2)")
    args = parser.parse_args(argv)
    if args.anchors:
        return check_anchors()
    with open(DOC, encoding="utf-8") as fh:
        text = fh.read()
    missing = []
    for m in PATH_RE.finditer(text):
        rel = m.group(1)
        if not any(os.path.exists(os.path.join(ROOT, p + rel)) for p in PREFIXES):
            missing.append(rel)
    for m in BARE_RE.finditer(text):
        rel = m.group(1)
        if not any(os.path.exists(os.path.join(ROOT, p + rel)) for p in PREFIXES):
            missing.append(rel)
    if missing:
        print("docs-drift: MISSING referenced modules:")
        for p in sorted(set(missing)):
            print("  -", p)
        return 1
    print("docs-drift: OK — every referenced module exists")
    return 0


if __name__ == "__main__":
    sys.exit(main())
