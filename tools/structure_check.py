#!/usr/bin/env python3
"""structure_check.py — G3 (M02-10): the anti-rot ratchet for the restructure map.

docs/structure-map.tsv is the r8 restructure map (ARCH_STRUCTURE_r8.md
Appendix A, class from PHASE2_PLAN.md §A.3) as data. This gate keeps the tree
and the map from drifting apart. It fails (exit 1) when

  (a) a production module in the tree has NO map row (the rule: a new file
      without a map row is a red),
  (b) a row's src is gone from the tree and the row is not marked
      class=deleted (or a row marked deleted is still on disk), or
  (c) the at_target count drops below AT_TARGET_FLOOR — rows whose target path
      equals their src. The ratchet only goes up: a restructure step that moves
      a module off its map row without updating the row is a red.

Every run prints `at_target N/M (x%)` — the alignment number is a printed
number, not a diff a reviewer has to reconstruct.

Production modules are the non-`__init__` `.py` files under the repo root and
the AREAS directories — r8's census (tests/ excluded) plus `kernel/` (the
L0 schema pack seeded by M02B-03 S2a) and `harness/` (the S5 seam area, seeded
by M04-07FC 5c; a new area must be mapped like the rest).
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAP_FILE = os.path.join("docs", "structure-map.tsv")

# The r8 census areas (tests/ is not a production area).
AREAS = ("core", "features", "gate", "api", "scripts", "passes", "tools",
         "benchmarks", "lanes", "kernel", "pipeline", "harness")

# Rows whose target path == src, measured at M02-10 (25/139 = 18.0%): the 25
# that r8's Appendix A already puts at their destination, of which ten are the
# scripts/* -> tools/* moves that landed in M02-04 D2. The floor may only rise.
AT_TARGET_FLOOR = 25


def production_modules(root=None):
    """Sorted relative paths of every production module in the tree."""
    root = root or ROOT
    found = []
    for name in sorted(os.listdir(root)):
        if name.endswith(".py") and name != "__init__.py":
            found.append(name)
    for area in AREAS:
        base = os.path.join(root, area)
        if not os.path.isdir(base):
            continue
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = sorted(d for d in dirnames if d != "__pycache__")
            for name in sorted(filenames):
                if name.endswith(".py") and name != "__init__.py":
                    found.append(os.path.relpath(os.path.join(dirpath, name), root)
                                 .replace(os.sep, "/"))
    return sorted(found)


def target_path(target):
    """The destination path of a map row: the first whitespace token, with the
    r8 annotations ('(stays)', '(fold …)') dropped."""
    token = target.strip().split(" + ")[0].strip().split()[0]
    return token.strip(",;")


def load_map(root=None):
    """Rows of docs/structure-map.tsv as dicts; raises on a malformed row."""
    root = root or ROOT
    path = os.path.join(root, MAP_FILE)
    rows = []
    with open(path, encoding="utf-8") as fh:
        for lineno, raw in enumerate(fh, 1):
            line = raw.rstrip("\n")
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            parts = line.split("\t")
            if len(parts) < 3:
                raise ValueError("%s:%d: expected at least 3 tab-separated "
                                 "columns, got %d" % (MAP_FILE, lineno, len(parts)))
            if parts[0] == "src" and parts[1] == "target":
                continue                      # the column header row
            rows.append({"src": parts[0], "target": parts[1], "class": parts[2],
                         "note": parts[3] if len(parts) > 3 else "",
                         "line": lineno})
    return rows


def check(root=None):
    """Return (problems, stats). Empty problems == the tree is aligned."""
    root = root or ROOT
    rows = load_map(root)
    modules = production_modules(root)
    mapped = {row["src"] for row in rows}
    problems = []

    for module in modules:
        if module not in mapped:
            problems.append("unmapped production module (no docs/structure-map.tsv "
                            "row): %s" % module)

    for row in rows:
        exists = os.path.exists(os.path.join(root, row["src"]))
        deleted = row["class"].strip().lower() == "deleted"
        if not exists and not deleted:
            problems.append("map row %s:%d names a file that is gone and is not "
                            "marked class=deleted: %s"
                            % (MAP_FILE, row["line"], row["src"]))
        if exists and deleted:
            problems.append("map row %s:%d is marked class=deleted but the file "
                            "is on disk: %s" % (MAP_FILE, row["line"], row["src"]))

    at_target = [row for row in rows if target_path(row["target"]) == row["src"]]
    # The r8 rows are the comparable population for the restructure metric
    # (exit criterion: 25/136 = 18.4%); NEW rows landed after the census.
    r8_rows = [row for row in rows if row["class"].strip() != "NEW"]
    at_target_r8 = [row for row in r8_rows if target_path(row["target"]) == row["src"]]
    if len(at_target_r8) < AT_TARGET_FLOOR:
        problems.append("at_target count dropped: %d r8 rows are at their r8 target, "
                        "the floor is %d" % (len(at_target_r8), AT_TARGET_FLOOR))

    stats = {
        "modules": len(modules),
        "rows": len(rows),
        "at_target": len(at_target),
        "at_target_r8": len(at_target_r8),
        "r8_rows": len(r8_rows),
        "unmapped": sum(1 for p in problems if p.startswith("unmapped")),
        "deleted_rows": sum(1 for r in rows if r["class"].strip().lower() == "deleted"),
    }
    return problems, stats


def main():
    problems, stats = check(ROOT)
    pct = 100.0 * stats["at_target"] / stats["rows"] if stats["rows"] else 0.0
    r8_pct = 100.0 * stats["at_target_r8"] / stats["r8_rows"] if stats["r8_rows"] else 0.0
    print("structure_check: %d production modules, %d map rows, %d deleted, "
          "%d unmapped" % (stats["modules"], stats["rows"], stats["deleted_rows"],
                           stats["unmapped"]))
    print("at_target %d/%d (%.1f%%)" % (stats["at_target"], stats["rows"], pct))
    print("at_target r8 rows %d/%d (%.1f%%) — floor %d"
          % (stats["at_target_r8"], stats["r8_rows"], r8_pct, AT_TARGET_FLOOR))
    if problems:
        print("structure_check: RED (%d problem(s))" % len(problems))
        for problem in problems:
            print("  -", problem)
        return 1
    print("structure_check: OK — every production module is mapped and on its "
          "declared path")
    return 0


if __name__ == "__main__":
    sys.exit(main())
