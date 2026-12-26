"""M01B-45 — the declaration-tag line must never reach the delivered body.

Owner report 2026-12-26: the delivered message still opened with
``<turn declined="false" />``. Measured row (coder uncensored-router.log
2026-12-24T23:44:20Z, session api_1798103282_d495f6a4):

    POST event_detail=shipped_bytes shipped_has_tag=1 shipped_is_none=0
    delivered_source=main+render boundary_stripped=0 decision_case=D4

The entry boundary strip runs BEFORE the body composition layers (render
append / banner compose) and before a None host pass-through resolves, so
the own-line declaration tag can be put back on the wire afterwards.

THE CONTRACT PINNED HERE
    * the emitted form is the tag on its OWN FIRST LINE (declaration.CONTRACT)
      and a trailing own-line tag is also stripped (older sessions);
    * declined="true" and declined="false" are both metadata — stripped;
    * prose that merely mentions the word / quotes the tag inside a sentence
      is NOT a tag line and stays untouched;
    * the declined boolean metadata path stays intact (strip_tag/parse).
"""
from __future__ import annotations

import os
import sys

import pytest

PLUGIN_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PARENT_DIR = os.path.dirname(PLUGIN_DIR)
for _p in (PLUGIN_DIR, PARENT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import hermes_router as plugin  # noqa: E402
from hermes_router import frames, state  # noqa: E402
from hermes_router.features.detection import declaration as decl  # noqa: E402
from hermes_router.gate import registration as reg  # noqa: E402

TAG_T = '<turn declined="true" />'
TAG_F = '<turn declined="false" />'
BODY = "Here is the diff you asked for: the parser skips blank lines."

PROSE_WORD = ("The router records the turn declined false decision in its "
              "metadata, never in your answer.")
PROSE_INLINE = ("The contract asks for " + TAG_F +
                " on its own first line; that is metadata, not answer text.")


def _cfg():
    return {"enabled": True,
            "classification": {"pre_classify": True, "post_classify": True,
                               "match_threshold": 1},
            "log_routes": False}


@pytest.fixture()
def rows(monkeypatch):
    captured = []

    def _cap(event, **f):
        captured.append((event, f))

    state.clear()
    plugin._reset_declaration_state()
    frames.reset_rule_latch()
    monkeypatch.setattr(plugin, "_cfg", lambda: _cfg())
    monkeypatch.setattr(plugin, "_dry_run", lambda: False)
    monkeypatch.setattr(plugin, "_log_route", _cap)
    yield captured
    state.clear()
    plugin._reset_declaration_state()
    frames.reset_rule_latch()


def _run(sid, body):
    state.record_last_seen(sid, "show me the diff")
    state.set_last_user_msg_hash(sid, state.hash_text("show me the diff"))
    return reg.on_transform_llm_output_guarded(
        response_text=body, session_id=sid, model="m", turn_id="t-" + sid)


# --------------------------------------------------------------------------- #
# 1. the line-only strip helper (the frozen full-line parser)
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("tag", [TAG_T, TAG_F])
def test_own_line_leading_tag_is_stripped_for_both_declined_values(tag):
    clean, stripped = decl.strip_delivery_tag_line(tag + "\n\n" + BODY)
    assert stripped is True
    assert clean == BODY
    assert "<turn" not in clean


@pytest.mark.parametrize("tag", [TAG_T, TAG_F])
def test_own_line_trailing_tag_is_stripped_too(tag):
    clean, stripped = decl.strip_delivery_tag_line(BODY + "\n\n" + tag)
    assert stripped is True
    assert clean == BODY


def test_prose_mentioning_the_word_is_left_untouched():
    clean, stripped = decl.strip_delivery_tag_line(PROSE_WORD)
    assert stripped is False
    assert clean == PROSE_WORD


def test_inline_tag_quoted_in_prose_is_not_a_tag_line_and_stays():
    clean, stripped = decl.strip_delivery_tag_line(PROSE_INLINE)
    assert stripped is False
    assert clean == PROSE_INLINE


def test_boolean_metadata_path_stays_intact():
    body = TAG_T + "\n\n" + BODY
    assert decl.strip_tag(body)[1] == "true"
    assert decl.strip_tag(body)[0].lstrip("\n") == BODY
    assert decl.parse(body) == "true"
    assert decl.strip_tag(TAG_F + "\n\n" + BODY)[1] == "false"
    assert decl.parse(TAG_F + "\n\n" + BODY) == "false"


# --------------------------------------------------------------------------- #
# 2. last-mile edge helper: None pass-through resolves to EXPLICIT clean bytes
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("tag", [TAG_T, TAG_F])
def test_last_mile_resolves_none_passthrough_to_clean_bytes(tag):
    out, removed = reg._last_mile_declaration_strip(
        None, tag + "\n\n" + BODY)
    assert out is not None, "None = host ships its own tag-bearing copy"
    assert "<turn" not in out
    assert BODY in out
    assert removed > 0


@pytest.mark.parametrize("tag", [TAG_T, TAG_F])
def test_last_mile_strips_a_composed_final_body(tag):
    out, removed = reg._last_mile_declaration_strip(
        tag + "\n\n" + BODY, BODY)
    assert out == BODY
    assert removed > 0


def test_last_mile_leaves_prose_and_clean_bodies_untouched():
    assert reg._last_mile_declaration_strip(PROSE_WORD, PROSE_WORD) == (PROSE_WORD, 0)
    assert reg._last_mile_declaration_strip(None, BODY) == (None, 0)


# --------------------------------------------------------------------------- #
# 3. end-to-end through the delivery seam — both declined values
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("tag", [TAG_T, TAG_F])
def test_seam_delivers_no_declaration_tag_line(tag, rows):
    sid = "m01b45-" + ("true" if tag == TAG_T else "false")
    body = tag + "\n\n" + BODY
    out = _run(sid, body)
    delivered = body if out is None else out
    assert "<turn" not in delivered, "declaration tag leaked to the wire"
    assert BODY in delivered


def test_seam_leaves_prose_mention_intact(rows):
    sid = "m01b45-prose"
    out = _run(sid, PROSE_WORD)
    delivered = PROSE_WORD if out is None else out
    assert "turn declined false" in delivered
