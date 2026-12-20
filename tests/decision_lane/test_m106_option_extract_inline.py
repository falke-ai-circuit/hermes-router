"""M106 — inline named-ordinal forks must split into separate option labels.

Defect: on a single-line fork ('Option A: … Option B: …') decision.extract_options
returned ONE merged label that swallowed the later marker to end-of-text, so
len(opts) < 2 -> midturn_suppressed reason=no_options.

Pins cover the inline shape (the one that failed), the inline Path N form, and
the four shapes that already worked and must not regress: line_list,
paren_fork, or_prose, and strict line markers.
"""
from __future__ import annotations

import os
import sys

PLUGIN_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PARENT_DIR = os.path.dirname(PLUGIN_DIR)
for _p in (PLUGIN_DIR, PARENT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from hermes_router import decision  # noqa: E402
from hermes_router import decision_midturn  # noqa: E402

ASK_INLINE = (
    "I have to choose the router's decision-lane seam. "
    "Option A: keep the midturn advisory at the turn boundary only. "
    "Option B: run the advisory at every tool call instead. "
    "Which option should I take, and why?"
)


def test_inline_named_ordinal_fork_splits_labels():
    opts = decision.extract_options(ASK_INLINE)
    assert len(opts) >= 2, opts
    assert opts[0].startswith("keep the midturn advisory")
    assert "Option B" not in opts[0]
    assert "run the advisory" not in opts[0]
    assert opts[1].startswith("run the advisory")
    assert "Option A" not in opts[1]


def test_inline_path_numbered_fork_splits_labels():
    ask = "Path 1: canary only first. Path 2: full fleet now."
    opts = decision.extract_options(ask)
    assert len(opts) >= 2, opts
    assert opts[0].startswith("canary only first")
    assert "Path 2" not in opts[0]
    assert opts[1].startswith("full fleet now")


def test_line_list_named_ordinals():
    ask = ("\nOption A: keep the midturn advisory at the turn boundary only.\n"
           "Option B: run the advisory at every tool call instead.")
    opts = decision.extract_options(ask)
    assert len(opts) == 2, opts
    assert opts[0].startswith("keep the midturn advisory")
    assert opts[1].startswith("run the advisory")


def test_paren_fork_unchanged():
    ask = ("Quick fork: (A) keep the midturn advisory at the turn boundary only "
           "(B) run the advisory at every tool call instead.")
    opts = decision.extract_options(ask)
    assert len(opts) == 2, opts
    assert opts[0].startswith("keep the midturn advisory")
    assert opts[1].startswith("run the advisory")


def test_or_prose_unchanged():
    ask = ("should I keep the advisory at the turn boundary or run it at "
           "every tool call?")
    opts = decision.extract_options(ask)
    assert len(opts) == 2, opts


def test_strict_line_markers_unchanged():
    ask = "which one?\n- a) postgres\n- b) sqlite\n2) duckdb"
    opts = decision.extract_options(ask)
    assert len(opts) == 3, opts
    assert opts[0] == "postgres"


def test_midturn_path_uses_shared_extract_options():
    """The path that logged no_options calls the same extract_options."""
    assert decision_midturn._dec is decision
    assert len(decision_midturn._dec.extract_options(ASK_INLINE)) >= 2
    assert decision.has_declared_fork_structure(ASK_INLINE) is True
