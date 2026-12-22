"""M119 — short-label check adjudicates instead of measuring length.

PINS (P14 bite verified at BASE 2971a4a: the four PASS fixtures return
``fragment_short`` there; mismatch/delta measured on the base tree)
  P1  complete short labels ("redis cache" / "memcached cache") pass.
  P2  short file-edit labels (API.md / child_close_verify.py) pass.
  P3  sibling .md edits (FIX.md / FIX_02.md) pass.
  P4  short natural labels (today's spend + estimate / daily cap) pass.
  P5  M117 pin: ["unarmed", "armed"] -> fragment_short (unchanged).
  P6  M117 pin: ["rows", "requesting content"] -> fragment_short (unchanged).
  P7  anaphoric stopword labels ("so I ran it" / "re-writing it") -> fragment_short.
  P8  stopword-only fragments ("the patch" / "the diff") -> fragment_short.
  P9  comment-markup label ("// gates") -> fragment_markup.
  P10 tuple fragment ("P2202)") -> fragment_markup.
  P11 non-alphanumeric first char ("= false") -> fragment_markup.
  P12 a 12+ char label carrying a stopword still reaches its old outcome.
  P13 old M117 BAD_CASES still return their exact old reasons.
"""
from __future__ import annotations

import importlib.util
import os
import sys

PLUGIN_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PARENT_DIR = os.path.dirname(PLUGIN_DIR)
for _p in (PLUGIN_DIR, PARENT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pytest  # noqa: E402

from hermes_router import decision as dec  # noqa: E402


def _opts(labels):
    return [{"id": "opt-%d" % (i + 1), "label": lab}
            for i, lab in enumerate(labels)]


def _oq(labels):
    """Ground with the label words themselves so cases reach the short check."""
    return dec.option_quality(_opts(labels), " ".join(labels))


def _load_m117_bad_cases():
    path = os.path.join(os.path.dirname(__file__),
                        "test_m117_option_quality.py")
    spec = importlib.util.spec_from_file_location(
        "_m117_option_quality_m119", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return list(mod.BAD_CASES)


PASS_CASES = [
    ["redis cache", "memcached cache",
     "sqlite store — weigh the tradeoffs"],
    ["edit API.md", "edit child_close_verify.py"],
    ["edit FIX.md", "edit FIX_02.md"],
    ["today's spend + estimate", "daily cap"],
]


@pytest.mark.parametrize("labels", PASS_CASES)
def test_p1_p4_short_complete_labels_pass(labels):
    assert _oq(labels) == (True, "")


def test_p5_unarmed_armed_still_fragment_short():
    assert _oq(["unarmed", "armed"]) == (False, "fragment_short")


def test_p6_rows_requesting_content_still_fragment_short():
    assert _oq(["rows", "requesting content"]) == (False, "fragment_short")


def test_p7_anaphoric_stopword_labels_fragment_short():
    assert _oq(["so I ran it", "re-writing it"]) == (False, "fragment_short")


def test_p8_stopword_fragments_fragment_short():
    assert _oq(["the patch", "the diff"]) == (False, "fragment_short")


def test_p9_comment_markup_is_fragment_markup():
    labels = ["// gates",
              "each arrival signals its own arrival and then blocks"]
    assert _oq(labels) == (False, "fragment_markup")


def test_p10_tuple_fragment_is_fragment_markup():
    labels = ["P2202)", "the claimed 967/0/3 and no failing package"]
    assert _oq(labels) == (False, "fragment_markup")


def test_p11_non_alnum_first_char_is_fragment_markup():
    assert _oq(["= false", "= true"]) == (False, "fragment_markup")


def test_p12_adjudication_scoped_to_short_labels_only():
    # 12+ chars carrying the stopword "the": keeps the old pass outcome.
    labels = ["the router decision banner", "the router decision footer"]
    assert _oq(labels) == (True, "")


M117_BAD_CASES = _load_m117_bad_cases()


@pytest.mark.parametrize("labels,objective,expected", M117_BAD_CASES)
def test_p13_old_m117_bad_cases_keep_exact_reasons(labels, objective,
                                                   expected):
    ok, reason = dec.option_quality(_opts(labels), objective)
    assert ok is False
    assert reason == expected


def test_p13_three_fragment_short_fixtures_verbatim():
    for labels, objective in (
        (["rows", "requesting content"], "rows and requesting content"),
        (["unarmed", "armed"], "armed or unarmed"),
        (["build on what it establishes", "re-deriving"],
         "build on what it establishes, re-deriving"),
    ):
        ok, reason = dec.option_quality(_opts(labels), objective)
        assert (ok, reason) == (False, "fragment_short")
