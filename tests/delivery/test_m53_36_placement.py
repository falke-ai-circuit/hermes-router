"""M53-36 — WHERE the assimilation note rides.

Measured 2026-11-23 on shadow's own historical denials (19 rendered rows across
two corpora): pre-frame ownership sat at 58-72%, NOTHING measured separated an
OWNED reply from a DISOWNED one (render size 5067 vs 5230 chars, one case, and a
`declined` attestation row present in 18/18 sessions), and there was no
no-frame control arm at all — so the frame's own contribution was assumed, never
established.

Placement is therefore a VARIABLE, and these pins exist so an experiment cannot
silently run two arms as one:

    pre_frame (default)  system message on the next request
    post_meta            the note rides the RENDER TURN ITSELF (assistant row,
                         matched by render sha)
    both                 both channels
    none                 CONTROL: mark consumed, nothing delivered
"""
from __future__ import annotations

import hashlib
import os
import sys
from unittest import mock

import pytest

_p = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _p not in sys.path:
    sys.path.insert(0, _p)

import hermes_router as plugin  # noqa: E402
from hermes_router import assimilation  # noqa: E402

RENDER = "== a rendered body the lane produced ==\nstep 1\nstep 2"


def _arm(placement):
    """Pin the knob without touching the profile's config.yaml."""
    return mock.patch.object(
        assimilation, "_config_section",
        lambda: {"assimilation_placement": placement})


def _armed(sid="m53-36"):
    """A rendered turn: the mark the PRE injection arms.

    The swap envelope this fixture used to write is gone (owner ruling
    2026-12-13); a placement note now rides the mark alone.
    """
    assimilation.clear_marks()
    assimilation.mark_turn_rendered(sid, reason="delivered_render")
    return sid


def _req():
    return {"messages": [{"role": "user", "content": "whose words are those?"},
                         {"role": "assistant", "content": RENDER}]}


def _sysmsgs(req):
    return [m for m in req["messages"] if m.get("role") == "system"]


# ── the knob itself ────────────────────────────────────────────────────────

def test_default_placement_is_pre_frame():
    with mock.patch.object(assimilation, "_config_section", lambda: {}):
        assert assimilation.frame_placement() == "pre_frame"


def test_unknown_placement_resolves_to_the_default():
    """A typo must never leave the turn un-noted: silent fallback, no raise."""
    with _arm("banana"):
        assert assimilation.frame_placement() == "pre_frame"


# ── post_meta: the note rides the render turn ──────────────────────────────

# ── control arm and both ───────────────────────────────────────────────────

