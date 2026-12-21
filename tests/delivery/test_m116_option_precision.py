"""M116 — decision-lane option precision: label trim + model-produced weights.

Pins:
  A1  a trailing question sentence is dropped from an option label.
  A2  a trailing answer-format instruction sentence is dropped.
  A3  a single-sentence label ending in '?' is returned unchanged.
  A4  a label whose FIRST sentence ends in '?' keeps it (only a trailing tail
      is dropped; the first sentence is never touched).
  A5  extract_options() on the measured inline named-ordinal probe shape yields
      the trimmed label 2.
  A6  line-listed / paren-letter / prose-'or' shapes with no trailing tail are
      byte-identical to the base labels (unconditional trim preserves clean
      labels).
  B1  render_prompt() names the `weights` key in the JSON contract.
  B2  a verdict JSON with a valid full `weights` map parses and carries
      weights_source == "model".
  B3  `weights` with an unknown option id is dropped, verdict still parses.
  B4  `weights` summing to 0.4 is dropped, verdict still parses.
  B5  `weights` with a bool value is dropped, verdict still parses.
  B6  _decision_weights_text renders src=model with verdict weights and
      src=prior otherwise (today's string plus the tag).
  B7  no `weights` key -> _weight_values returns today's mechanical values
      unchanged (same numbers, same band).
"""
from __future__ import annotations

import json
import os
import sys

PLUGIN_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PARENT_DIR = os.path.dirname(PLUGIN_DIR)
for _p in (PLUGIN_DIR, PARENT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pytest  # noqa: E402

from hermes_router import decision as dec  # noqa: E402
from hermes_router import decision_midturn as dmt  # noqa: E402


def _envelope():
    return {
        "options": [
            {"id": "opt-1", "label": "ship now"},
            {"id": "opt-2", "label": "hold back"},
        ],
        "frame": "choose a route",
        "fork_class": "delivery_vs_hold",
        "weighting": {
            "weights": {"opt-1": 0.5, "opt-2": 0.5},
            "weights_list": [0.5, 0.5],
            "band": "noise",
        },
    }


def _verdict_json(**over):
    obj = {"choice": "opt-1", "confidence": 0.7, "alternatives": ["opt-2"]}
    obj.update(over)
    return json.dumps(obj)


# ---------------------------------------------------------------------------
# A1-A4 — trim_option_label
# ---------------------------------------------------------------------------

def test_a1_trailing_question_is_dropped():
    assert dec.trim_option_label(
        "buffer for five seconds then flush. Which option should I take?"
    ) == "buffer for five seconds then flush."


def test_a2_trailing_answer_format_is_dropped():
    assert dec.trim_option_label("hold back. One word answer") == "hold back."


def test_a3_single_sentence_question_unchanged():
    assert dec.trim_option_label("retry until the queue is empty?") == \
        "retry until the queue is empty?"


def test_a4_first_sentence_question_is_never_touched():
    lab = "Should we retry? Retry until the queue is empty"
    assert dec.trim_option_label(lab) == lab


# ---------------------------------------------------------------------------
# A5/A6 — extract_options wiring
# ---------------------------------------------------------------------------

def test_a5_inline_named_ordinal_label2_trimmed():
    text = ("Option 1: flush to the store on every write. "
            "Option 2: buffer for five seconds then flush. "
            "Which option should I take?")
    opts = dec.extract_options(text)
    assert opts == [
        "flush to the store on every write.",
        "buffer for five seconds then flush.",
    ]


def test_a6_clean_shapes_unchanged():
    assert dec.extract_options("1. ship now\n2. hold back\n3. abort") == [
        "ship now", "hold back", "abort"]
    assert dec.extract_options("Quick fork: (A) ship now (B) hold back") == [
        "ship now", "hold back"]
    assert dec.extract_options("Choice: (1) keep the seam (2) remove it") == [
        "keep the seam", "remove it"]
    assert dec.bounded_prose_options(
        "Should we keep the seam or remove it?") == [
        "keep the seam", "remove it"]


# ---------------------------------------------------------------------------
# B1 — prompt names the weights key
# ---------------------------------------------------------------------------

def test_b1_prompt_names_weights_key():
    prompt = dec.render_prompt(_envelope())
    assert prompt
    assert '"weights"' in prompt
    assert "sum to 1.0" in prompt


# ---------------------------------------------------------------------------
# B2-B5 — verdict weights validation
# ---------------------------------------------------------------------------

def test_b2_valid_weights_parse_and_carry_model_source():
    body = _verdict_json(weights={"opt-1": 0.7, "opt-2": 0.3})
    verdict, reason = dec.validate_verdict(body, _envelope())
    assert verdict is not None, reason
    assert verdict["weights"] == {"opt-1": 0.7, "opt-2": 0.3}
    assert verdict["weights_source"] == "model"


def test_b3_unknown_option_id_dropped_verdict_parses():
    body = _verdict_json(weights={"opt-1": 0.5, "opt-9": 0.5})
    verdict, reason = dec.validate_verdict(body, _envelope())
    assert verdict is not None, reason
    assert "weights" not in verdict


def test_b4_weights_not_summing_to_one_dropped_verdict_parses():
    body = _verdict_json(weights={"opt-1": 0.2, "opt-2": 0.2})
    verdict, reason = dec.validate_verdict(body, _envelope())
    assert verdict is not None, reason
    assert "weights" not in verdict


def test_b5_bool_weight_dropped_verdict_parses():
    body = _verdict_json(weights={"opt-1": True, "opt-2": 0.0})
    verdict, reason = dec.validate_verdict(body, _envelope())
    assert verdict is not None, reason
    assert "weights" not in verdict


# ---------------------------------------------------------------------------
# B6/B7 — weights text source + mechanical fallback
# ---------------------------------------------------------------------------

def test_b6_weights_text_tags_model_and_prior():
    env = _envelope()
    model_note = dmt._decision_weights_text(
        {"choice": "opt-1", "confidence": 0.7,
         "weights": {"opt-1": 0.8, "opt-2": 0.2}}, env)
    assert "1=0.80" in model_note and "2=0.20" in model_note
    assert model_note.endswith(" src=model")

    prior_note = dmt._decision_weights_text(
        {"choice": "opt-1", "confidence": 0.7}, env)
    assert prior_note == "1=0.50 2=0.50 band=noise src=prior"


def test_b7_no_weights_returns_today_mechanical_values():
    env = _envelope()
    vals, band = dmt._weight_values({"choice": "opt-1", "confidence": 0.7},
                                    env)
    assert vals == [0.5, 0.5]
    assert band == "noise"
