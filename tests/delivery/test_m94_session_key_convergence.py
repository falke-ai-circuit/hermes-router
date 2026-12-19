"""M94 — decision-lane session key convergence across seams.

Measured defect (shadow router log, 2026-12-19 canary): the tool seam
stages the pending advisory under the prefixed conversation key
`agent:main:api_server:dm:api_...` while flush_and_scan / close_turn key
on the bare platform sid `api_...`. `_sanitize_session_key` stripped only
`session:`/`sessions:`, so the advisory queue staged by SEAM 1 was
invisible to `flush_and_scan` on every API session (decision_display read
`reason=no_material`; midturn_advisory_injected never fired on api_*).

Pins: prefixed conversation key converges onto the bare platform sid, a
pending advisory staged under the prefixed key flushes on the bare sid,
bare and CLI sids are unchanged, and a colon-bearing key with no sid-shaped
tail is never rewritten into a wrong key.
"""
from __future__ import annotations

import os
import sys

PLUGIN_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PARENT_DIR = os.path.dirname(PLUGIN_DIR)
for _p in (PLUGIN_DIR, PARENT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pytest  # noqa: E402

from hermes_router import decision, decision_midturn as dmt  # noqa: E402

PREFIXED_KEY = "agent:main:api_server:dm:api_1797638928_7ea5ad35"
BARE_SID = "api_1797638928_7ea5ad35"
CLI_SID = "20261006_190903_c82cbbcc"


@pytest.fixture()
def _env(monkeypatch):
    dmt.reset_midturn()
    cfg = dict(decision.DEFAULTS)
    cfg["enabled"] = True
    monkeypatch.setattr(dmt, "_cfg", lambda: cfg)
    monkeypatch.setattr(dmt, "_mode", lambda _cfg: "on")
    yield
    dmt.reset_midturn()


# ── a) prefixed conversation key converges on the bare platform sid ─────────
def test_a_prefixed_conversation_key_converges():
    assert dmt._sanitize_session_key(PREFIXED_KEY) == BARE_SID


# ── b) advisory staged under the prefixed key flushes on the bare sid ───────
def test_b_pending_staged_under_prefixed_key_flushes_on_bare_sid(_env):
    with dmt._LOCK:
        dmt._state(PREFIXED_KEY)["pending"] = ["ADV-M94"]
    assert PREFIXED_KEY not in dmt._RUNS, \
        "prefixed key must not fork session state"
    assert (dmt._RUNS.get(BARE_SID) or {}).get("pending") == ["ADV-M94"]
    out = dmt.flush_and_scan(BARE_SID, {"messages": []})
    assert out == ["ADV-M94"]
    # one-shot: the queue is drained under the same converged key
    assert dmt.flush(BARE_SID) == []
    assert dmt.flush(PREFIXED_KEY) == []


def test_b2_close_turn_sees_prefixed_staged_consumed(_env):
    with dmt._LOCK:
        st = dmt._state(PREFIXED_KEY)
        st["count"] = 1
        st["consumed"] = [{"choice": "opt-1", "confidence": 0.7,
                           "tokens_in": 1, "tokens_out": 1, "cost": 0.0,
                           "label": "opt-1", "trigger": "midturn"}]
    banner = dmt.close_turn(BARE_SID)
    assert banner, "aggregate banner must render for the bare-sid close"


# ── c) bare sid and CLI sid are unchanged ───────────────────────────────────
def test_c_bare_and_cli_sids_unchanged():
    assert dmt._sanitize_session_key(BARE_SID) == BARE_SID
    assert dmt._sanitize_session_key(CLI_SID) == CLI_SID


# ── d) junk-with-colon is never rewritten to a wrong key ────────────────────
def test_d_colon_key_without_sid_tail_not_rewritten():
    assert dmt._sanitize_session_key("sess:abc") == "sess:abc"
    assert dmt._sanitize_session_key("agent:main:foo") == "agent:main:foo"
    assert dmt._sanitize_session_key(
        "agent:main:api_server:dm:not-a-sid") == \
        "agent:main:api_server:dm:not-a-sid"
    assert dmt._sanitize_session_key("agent:main:") == "agent:main:"
