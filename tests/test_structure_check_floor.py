"""Pin tools/structure_check.py::AT_TARGET_FLOOR (M02-10 review F1).

The at_target ratchet only goes up: `AT_TARGET_FLOOR` is the number that makes
a restructure step RED when it moves a module off its declared target. It is a
module-level integer, so lowering it is a one-character diff that no test
would notice — the gate would silently pass on a tree that lost alignment.

This test pins the constant to its measured value (M02-16, head 28c0353) and
proves the comparison it feeds is live: raising the floor one above the
measured at_target count must produce the `at_target count dropped` problem.
Offline/local: the gate is pure file reads, no subprocess, no sockets.
"""
from __future__ import annotations

import importlib.util
import os

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STRUCTURE_CHECK = os.path.join(REPO_ROOT, "tools", "structure_check.py")

# The measured floor at M02-16 (28c0353): 25 r8 rows at their declared target.
# Pinned here so that lowering the constant cannot pass silently.
AT_TARGET_FLOOR_PIN = 25


def _load_gate():
    spec = importlib.util.spec_from_file_location(
        "structure_check_gate", STRUCTURE_CHECK)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_at_target_floor_is_pinned_to_25():
    gate = _load_gate()
    assert gate.AT_TARGET_FLOOR == AT_TARGET_FLOOR_PIN, (
        "tools/structure_check.py:34 AT_TARGET_FLOOR changed: %r != pinned %r "
        "(M02-10 review F1 — the ratchet may only rise, and a rise is reviewed "
        "with its measured at_target count)"
        % (gate.AT_TARGET_FLOOR, AT_TARGET_FLOOR_PIN))


def test_tree_is_aligned_and_above_the_floor():
    gate = _load_gate()
    problems, stats = gate.check(REPO_ROOT)
    assert problems == [], problems
    assert stats["at_target_r8"] >= AT_TARGET_FLOOR_PIN, stats


def test_floor_comparison_is_live(monkeypatch):
    """One above the measured count must be RED — the comparison is not dead."""
    gate = _load_gate()
    _, stats = gate.check(REPO_ROOT)
    monkeypatch.setattr(gate, "AT_TARGET_FLOOR", stats["at_target_r8"] + 1)
    problems, _ = gate.check(REPO_ROOT)
    assert any(p.startswith("at_target count dropped") for p in problems), problems


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(pytest.main([__file__, "-q"]))
