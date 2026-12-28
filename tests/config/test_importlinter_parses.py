# tests/config/test_importlinter_parses.py — M02-14 guard-config gate.
#
# `.importlinter` is the ladder's ONLY enforcement, and it sat broken for the
# whole of Phase 2 without anything going red: import-linter 2.15 answers
# "No matches for ignored import …" (or "Module 'x,' does not exist.") and
# prints NO CONTRACT REPORT AT ALL, while every other gate in ci.sh stayed
# green because the step is `lint-imports || FAILED=1` and nobody read the log.
# Three independent defects were live at 45916c5:
#   (a) a stale exemption that matched no edge (`core.telemetry -> hermes_router`);
#   (b) 38 comma-terminated entries in core-purity's forbidden_modules list
#       (configparser keeps the comma, so the module name does not exist);
#   (c) 8 listed modules that no longer exist at head (commands*, reflex,
#       router_tools, config_writer, benchmarks — 7 of them live under api/).
#
# This gate runs the tool as a SUBPROCESS — the only way to grade what the tool
# actually decides — and asserts it parses, reaches a contract report and
# exits 0. It also re-checks (b)/(c) structurally, so a name that rots or a
# comma that returns is red even if the tool would merely warn.
import configparser
import os
import shutil
import subprocess
import sys

import pytest

# import-linter is a LOCAL process (grimp graph build, no sockets): the suite's
# blanket subprocess ban is lifted for this module explicitly, sockets stay
# blocked. Same marker as tests/config/test_m38_05_fleet_golden_table.py.
pytestmark = pytest.mark.local_exec

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))          # tests/config/ -> repo root
PKG_PARENT = os.path.dirname(REPO_ROOT)   # holds the `hermes_router` package
CONTRACTS_FILE = os.path.join(REPO_ROOT, ".importlinter")

# External packages the config is allowed to name (grimp resolves them at the
# top-level package, and they are not in this tree).
EXTERNAL_PACKAGES = {"hermes_cli"}
# The hub itself: `hermes_router` is a real module (__init__.py) and is listed
# in forbidden_modules on purpose.
ROOT_PACKAGE = "hermes_router"


def _lint_imports_command():
    """[argv] for import-linter, from PATH or from the running interpreter."""
    exe = shutil.which("lint-imports")
    if exe:
        return [exe]
    return [sys.executable, "-c",
            "import sys; from importlinter.cli import lint_imports_command; "
            "sys.exit(lint_imports_command())"]


def _parse_config():
    parser = configparser.ConfigParser(interpolation=None)
    with open(CONTRACTS_FILE, encoding="utf-8") as fh:
        parser.read_file(fh)
    return parser


def test_importlinter_parses_and_every_contract_is_kept():
    env = dict(os.environ)
    env["PYTHONPATH"] = PKG_PARENT + os.pathsep + env.get("PYTHONPATH", "")
    proc = subprocess.run(_lint_imports_command(), cwd=REPO_ROOT, env=env,
                          capture_output=True, text=True, timeout=300)
    out = proc.stdout + proc.stderr
    assert "No matches for ignored import" not in out, (
        "M02-14: an ignored_imports entry matches NO live edge — the tool then "
        "prints no contract report at all:\n" + out[-2000:])
    assert "does not exist" not in out, (
        "M02-14: .importlinter names a module that is not in the tree:\n"
        + out[-2000:])
    assert "Contracts:" in out, (
        "M02-14: lint-imports produced no contract report — the config did not "
        "even parse:\n" + out[-2000:])
    assert proc.returncode == 0, (
        "M02-14: lint-imports exited %d with a contract report:\n%s"
        % (proc.returncode, out[-3000:]))
    assert ", 0 broken." in out, (
        "M02-14: a contract is broken:\n" + out[-3000:])


def test_every_module_named_in_the_config_exists():
    """(b)/(c) structurally: configparser keeps a trailing comma, so a comma
    becomes part of the module name and the tool refuses it. Every name here
    must resolve to a file or a package directory in the tree."""
    parser = _parse_config()
    missing = []
    for section in parser.sections():
        if not section.startswith("importlinter:contract:"):
            continue
        for key in ("source_modules", "forbidden_modules"):
            for name in parser.get(section, key, fallback="").split():
                if name.endswith(","):
                    missing.append("%s/%s: comma-terminated entry %r" % (section, key, name))
                    continue
                if name in EXTERNAL_PACKAGES or name == ROOT_PACKAGE:
                    continue
                rel = name.replace(".", os.sep)
                if not (os.path.isfile(os.path.join(PKG_PARENT, rel + ".py"))
                        or os.path.isdir(os.path.join(PKG_PARENT, rel))):
                    missing.append("%s/%s: %r does not exist in the tree"
                                   % (section, key, name))
    assert not missing, "M02-14 .importlinter names that do not resolve:\n" + \
        "\n".join("  " + m for m in missing)


def test_core_purity_forbidden_list_is_the_real_non_core_tree():
    """The L0 enumeration is a NAMED list (import-linter skips a nested
    forbidden package, so `hermes_router` alone would be a no-op). A list that
    drifts is how defects (c) happened; this pins it to the tree."""
    parser = _parse_config()
    configured = {n for n in parser.get(
        "importlinter:contract:core-purity", "forbidden_modules").split()
        if n.endswith(",") is False}
    real = set()
    for entry in sorted(os.listdir(REPO_ROOT)):
        path = os.path.join(REPO_ROOT, entry)
        if entry.startswith(".") or entry in (
                "docs", "examples", "patches", "reviews", "scripts", "tests",
                "tools", "benchmarks"):
            continue
        if entry.endswith(".py") and entry != "__init__.py":
            real.add(ROOT_PACKAGE + "." + entry[:-3])
        elif os.path.isfile(os.path.join(path, "__init__.py")):
            real.add(ROOT_PACKAGE + "." + entry)
    real.discard(ROOT_PACKAGE + ".core")
    gap = sorted(real - configured)
    stale = sorted(configured - real - {ROOT_PACKAGE})
    assert not gap, ("M02-14: modules missing from core-purity's forbidden list "
                     "(core may import them unpunished):\n  " + "\n  ".join(gap))
    assert not stale, ("M02-14: core-purity names modules that are not in the "
                       "tree (defect (c) again):\n  " + "\n  ".join(stale))
