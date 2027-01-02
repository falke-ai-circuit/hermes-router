"""G4 (M02-10) — the import-linter ignored_imports ratchet.

`.importlinter` is the ladder's only enforcement, and its `ignored_imports`
list is where exemptions accumulate silently: an added line weakens the guard
with no diff a reviewer can price. This gate makes every exemption carry a
ledger id and keeps the ledger from growing without an owner.

Rules:
  * every `ignored_imports` entry in `.importlinter` carries `# edge: <ID>` on
    the comment line directly above it, and that id exists in
    docs/edge-ledger.tsv;
  * every ledger row names an owner (an id with no owner is refused);
  * an entry with no id, an id with no ledger row, and an ownerless row are
    all RED — each is a planted-litter case below, because a gate that cannot
    fail on litter is theatre;
  * the number of direct upward edges (ignore entries on the five ladder
    contracts) is PRINTED and PINNED, so a regression shows up as a number
    rather than as a diff nobody reads. Measured at 03b0a36: 7 (6
    gate.registration -> api.*, 1 passes.dispatcher_pre -> api.router_tools).

Why the id rides a comment line and not the entry itself: import-linter 2.15
reads this file with `configparser.ConfigParser()` (inline_comment_prefixes is
None) and answers "hermes_router.core.canonical -> hermes_router.persona_card
  # C1 is not a valid import expression." — measured on this tree, not assumed.
"""
from __future__ import annotations

import os
import re

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTRACTS_FILE = os.path.join(REPO_ROOT, ".importlinter")
LEDGER_FILE = os.path.join(REPO_ROOT, "docs", "edge-ledger.tsv")

# The five ladder contracts whose ignored_imports ARE the direct upward edges.
# features-lanes-no-root is excluded on purpose: its five entries are the root
# facility imports (C7-C11), not the api-ward ladder edges the count pins.
LADDER_CONTRACTS = ("gate-no-api", "passes-no-api", "features-no-upward",
                    "lanes-no-upward", "core-no-layers")
# M02-14: 7 -> 11. The config could not parse before this unit, so the 7 was an
# inventory of the exemptions the file happened to carry, not a measurement of
# the tree. Once it parsed (45916c5) four more entries became necessary:
#   +1 features.banners.unified_inject -> gate.registration (E16, on
#      features-no-upward, the contract's FIRST exemption);
#   +3 RESTATED on core-no-layers (E1, E2, E3) because ignored_imports is PER
#      CONTRACT and those three edges are forbidden by core-purity AND by
#      core-no-layers.
# 11 entries over 9 distinct edges. Measured, not asserted:
#   PYTHONPATH=<pkg dir> lint-imports      -> "Contracts: 8 kept, 0 broken."
# M02B-05 (S2b): 11 -> 10. The E16 exemption (features.banners.unified_inject
# -> gate.registration, the features-no-upward contract's first entry) is
# BURNED — the injector takes the display-edge reader through the kernel port
# kernel/contracts/ports.py::ShownSha, wired by gate/registration.
# M04-03 S4: 10 -> 8. core/delivery_decision.py moved to pipeline/deliver.py;
# its two function-local detection late-binds (E1 attestation, E2 denial_class)
# left core-no-layers (a counted ladder contract) and are restated under
# pipeline-no-upward (not a ladder contract) — same two edges, same ids.
# M04-07H S5 step 7: 8 -> 2. The SIX `gate.registration -> api.*` E8 entries
# on gate-no-api are BURNED with the retired gate/registration.py shim
# (install_legacy_aliases moved to hermes_router/__init__.py; the six api
# modules are the composition root's own binds). Remaining ladder entries:
# the one passes.dispatcher_pre -> api.router_tools late-bind (E8) and the one
# core.delivery_integrity -> gate.registration late-bind (E3, restated on
# core-no-layers). A removed exemption means the pin must shrink.
DIRECT_UPWARD_EDGE_PIN = 2

EDGE_COMMENT_RE = re.compile(r"^#\s*edge:\s*(?P<id>[A-Za-z]+[0-9]+)\s*$")


# --------------------------------------------------------------------------- #
# parsers
# --------------------------------------------------------------------------- #
def parse_ledger(text):
    """{id: row} for docs/edge-ledger.tsv; comment/blank lines skipped."""
    header = ("id", "edge", "disposition", "step", "owner", "source")
    rows = {}
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip("\n")
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        parts = line.split("\t")
        if tuple(parts[:6]) == header:
            continue
        while len(parts) < 6:
            parts.append("")
        rows[parts[0]] = {"id": parts[0], "edge": parts[1],
                          "disposition": parts[2], "step": parts[3],
                          "owner": parts[4], "source": parts[5], "line": lineno}
    return rows


def parse_ignore_entries(text):
    """(entries, problems) for the ignored_imports blocks of a contracts file.

    An entry is a line carrying `->` inside an `ignored_imports` block. The id
    it carries is taken from the comment line immediately above it.
    """
    entries = []
    problems = []
    contract = None
    in_ignores = False
    pending = None
    pending_line = None
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip("\n")
        stripped = line.strip()
        if stripped.startswith("["):
            match = re.match(r"\[importlinter:contract:(?P<id>[^\]]+)\]", stripped)
            contract = match.group("id") if match else None
            in_ignores = False
            pending = None
            continue
        if stripped.startswith(("ignored_imports", "ignored_imports")):
            in_ignores = True
            pending = None
            continue
        if not in_ignores:
            continue
        if not stripped:
            continue
        if stripped.startswith("#"):
            edge = EDGE_COMMENT_RE.match(stripped)
            if edge:
                pending = edge.group("id")
                pending_line = lineno
            continue
        if "->" in stripped:
            if " #" in line:
                problems.append(
                    "%s:%d: inline comment on an ignore entry — import-linter "
                    "2.15 reads it as part of the module name: %r"
                    % (os.path.basename(CONTRACTS_FILE), lineno, stripped))
            if pending is None:
                problems.append(
                    "%s:%d: ignore entry carries no `# edge: <ID>` line above it: %s"
                    % (os.path.basename(CONTRACTS_FILE), lineno, stripped))
            entries.append({"contract": contract, "entry": stripped,
                            "edge": pending, "line": lineno,
                            "edge_line": pending_line})
            pending = None
            pending_line = None
            continue
        # any other key ends the block
        if "=" in stripped or stripped.startswith(("source_modules",
                                                    "forbidden_modules",
                                                    "allow_indirect_imports",
                                                    "as_packages", "name", "type")):
            in_ignores = False
    return entries, problems


def check(contracts_text, ledger_text):
    """(problems, counts) for one contracts file against one ledger."""
    entries, problems = parse_ignore_entries(contracts_text)
    ledger = parse_ledger(ledger_text)

    for row in ledger.values():
        if not row["owner"].strip():
            problems.append("docs/edge-ledger.tsv:%d: row %s has no owner — the "
                            "ledger may not grow without one" % (row["line"], row["id"]))

    for entry in entries:
        edge = entry["edge"]
        if edge is None:
            continue                      # already reported by the parser
        if edge not in ledger:
            problems.append(
                "%s:%d: edge id %s (for %s) is not in docs/edge-ledger.tsv"
                % (os.path.basename(CONTRACTS_FILE), entry["line"], edge,
                   entry["entry"]))

    ladder_edges = [e for e in entries if e["contract"] in LADDER_CONTRACTS]
    counts = {
        "entries": len(entries),
        "blocks": sum(1 for name in ("ignored_imports",)
                      if name in contracts_text),
        "contracts_with_ignores": len({e["contract"] for e in entries}),
        "ladder_edges": len(ladder_edges),
        "ledger_rows": len(ledger),
        "ids_used": sorted({e["edge"] for e in entries if e["edge"]}),
    }
    return problems, counts


def _real():
    with open(CONTRACTS_FILE, encoding="utf-8") as fh:
        contracts_text = fh.read()
    with open(LEDGER_FILE, encoding="utf-8") as fh:
        ledger_text = fh.read()
    return contracts_text, ledger_text


# --------------------------------------------------------------------------- #
# the tree
# --------------------------------------------------------------------------- #
def test_every_ignore_line_carries_an_id_present_in_the_ledger():
    problems, counts = check(*_real())
    assert not problems, "G4 ratchet RED:\n" + "\n".join("  " + p for p in problems)
    assert counts["entries"] > 0, "no ignored_imports entries parsed — the parser is blind"


def test_every_carry_set_row_is_attached_to_an_ignore_line():
    """E-rows document the whole r8 ledger (most are ladder-caught edges with no
    exemption), but a C-row IS an exemption: one with no ignore line is stale."""
    _, counts = check(*_real())
    ledger = parse_ledger(_real()[1])
    carry = {i for i, row in ledger.items() if row["source"].strip() == "carry-set"}
    unused = sorted(carry - set(counts["ids_used"]))
    assert not unused, (
        "carry-set ledger rows with no ignored_imports line (shrink the ledger "
        "or re-attach the id): %r" % unused)


def test_every_ledger_row_names_an_owner():
    ledger = parse_ledger(_real()[1])
    ownerless = sorted(i for i, row in ledger.items() if not row["owner"].strip())
    assert not ownerless, "ledger rows without an owner: %r" % ownerless


def test_direct_upward_edge_count_is_pinned(capsys):
    _, counts = check(*_real())
    with capsys.disabled():
        print("G4 direct upward edges (ignore entries on the five ladder "
              "contracts): %d — pin %d; ignore entries %d across %d contracts; "
              "ledger rows %d"
              % (counts["ladder_edges"], DIRECT_UPWARD_EDGE_PIN, counts["entries"],
                 counts["contracts_with_ignores"], counts["ledger_rows"]))
    assert counts["ladder_edges"] == DIRECT_UPWARD_EDGE_PIN, (
        "direct upward edge count moved: %d (pin %d) — a new exemption needs a "
        "ledger row and an owner, and a removed one means the pin must shrink"
        % (counts["ladder_edges"], DIRECT_UPWARD_EDGE_PIN))


# --------------------------------------------------------------------------- #
# self-check — planted litter must turn the gate red
# --------------------------------------------------------------------------- #
@pytest.fixture()
def litter():
    contracts_text, ledger_text = _real()
    return contracts_text, ledger_text


def test_selfcheck_ignore_line_without_an_id_is_red(litter):
    contracts_text, ledger_text = litter
    broken = contracts_text.replace(
        "ignored_imports =\n    # edge: E8\n"
        "    hermes_router.passes.dispatcher_pre -> hermes_router.api.router_tools",
        "ignored_imports =\n"
        "    hermes_router.passes.dispatcher_pre -> hermes_router.api.router_tools")
    assert broken != contracts_text, "fixture did not land — the anchor text moved"
    problems, _ = check(broken, ledger_text)
    assert any("carries no `# edge:" in p for p in problems), problems


def test_selfcheck_unknown_edge_id_is_red(litter):
    contracts_text, ledger_text = litter
    broken = contracts_text.replace("# edge: C1", "# edge: E99")
    assert broken != contracts_text, "fixture did not land"
    problems, _ = check(broken, ledger_text)
    assert any("E99" in p and "not in docs/edge-ledger.tsv" in p for p in problems), problems


def test_selfcheck_ownerless_ledger_row_is_red(litter):
    contracts_text, ledger_text = litter
    lines = ledger_text.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("C1\t"):
            parts = line.split("\t")
            parts[4] = ""
            lines[i] = "\t".join(parts)
            break
    else:
        pytest.fail("no C1 row in the ledger fixture")
    problems, _ = check(contracts_text, "\n".join(lines))
    assert any("has no owner" in p for p in problems), problems


def test_selfcheck_inline_comment_on_an_ignore_entry_is_red(litter):
    """The spelling import-linter refuses — a planted one must be reported."""
    contracts_text, ledger_text = litter
    broken = contracts_text.replace(
        "    # edge: C1\n    hermes_router.core.canonical -> hermes_router.persona_card",
        "    # edge: C1\n    hermes_router.core.canonical -> hermes_router.persona_card  # C1")
    assert broken != contracts_text, "fixture did not land"
    problems, _ = check(broken, ledger_text)
    assert any("inline comment" in p for p in problems), problems
