"""M120 — midturn signature cooldown removed; run cap only.

Pins:
  P1  two `_handle_hit` calls with the same text/signature back-to-back
      both reach the backend (no `midturn_suppressed reason=midturn_cooldown`
      row on the second).
  P2  `midturn_cooldown` is no longer a reason the module can emit: the
      symbols `REASON_COOLDOWN` / `COOLDOWN_SECONDS` / `_COOLDOWN` /
      `_COOLDOWN_MAX_KEYS` are gone from the module.
  P3  the run cap still bites: the 51st verdict in one run is suppressed
      with `reason=midturn_run_cap`.
  P4  `_is_off_task_fork` suppression still fires.
  P5  distinct signatures were never affected — one call each still reaches
      the backend.
  P6  bite (verified at BASE d64e7f6): P1 fails there — the second
      same-signature call is suppressed.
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

from hermes_router import decision as dec  # noqa: E402
from hermes_router import decision_midturn as dmt  # noqa: E402

OPTS = ["edit alpha.py with the new guard", "edit beta.py with the new guard"]
TEXT = "Option A: edit alpha.py with the new guard\nOption B: edit beta.py with the new guard"
SID = "m120-sess"


@pytest.fixture()
def _rig(monkeypatch):
    """Minimal mock rig: full _handle_hit flow reaches a fake backend."""
    dmt.reset_midturn()
    backend_calls = []
    events = []

    def fake_log(session_id, name, **fields):
        events.append((name, fields))

    def fake_backend(envelope, cfg):
        backend_calls.append(envelope)
        return ("{}", {"model": "jev"}, "")

    def fake_build_envelope(session_id, text, opts, trigger, cfg,
                            surrounding_context=""):
        return {"options": [{"id": "opt-1", "label": OPTS[0]},
                            {"id": "opt-2", "label": OPTS[1]}],
                "final_objective": "", "rolling_task": ""}

    def fake_validate(body, envelope):
        return ({"choice": "opt-1", "confidence": 0.9}, "")

    monkeypatch.setattr(dmt, "_log", fake_log)
    monkeypatch.setattr(dmt, "_render_midturn_advisory",
                        lambda *a, **k: "")
    monkeypatch.setattr(dmt, "_midturn_mindset_block", lambda *a, **k: "")
    monkeypatch.setattr(dmt, "_is_off_task_fork", lambda sid, opts: False)
    monkeypatch.setattr(dec, "fork_class", lambda text, opts: "type")
    monkeypatch.setattr(dec, "_breaker_open", lambda cfg: False)
    monkeypatch.setattr(dec, "build_envelope", fake_build_envelope)
    monkeypatch.setattr(dec, "call_backend", fake_backend)
    monkeypatch.setattr(dec, "validate_verdict", fake_validate)
    monkeypatch.setattr(dec, "ledger_write", lambda row, db_path="": 1)
    monkeypatch.setattr(dec, "ledger_options_json",
                        lambda *a, **k: "")
    monkeypatch.setattr(dec, "verdict_row_json", lambda *a, **k: "{}")
    monkeypatch.setattr(dec, "envelope_hash", lambda env: "h")
    monkeypatch.setattr(dec, "_log_mindset_scores", lambda *a, **k: None)
    monkeypatch.setattr(dec, "_record_success", lambda: None)
    monkeypatch.setattr(dec, "choice_label_with_source",
                        lambda *a, **k: ("edit alpha.py", "opt"))
    monkeypatch.setattr(dec, "choice_label", lambda *a, **k: "edit alpha.py")
    monkeypatch.setattr(dec, "emission_gate",
                        lambda verdict, envelope: (None, "", 0.9))
    monkeypatch.setattr(dec, "_emit_decision_assimilation",
                        lambda *a, **k: None)
    monkeypatch.setattr(dec, "_park_suppressed_banner",
                        lambda *a, **k: None)
    yield backend_calls, events
    dmt.reset_midturn()


def _hit(text=TEXT, sid=SID):
    dmt._handle_hit(sid, "terminal", text, OPTS, {}, "on")


# ---------------------------------------------------------------------------
# P1 — same signature back-to-back reaches the backend twice
# ---------------------------------------------------------------------------

def test_p1_same_signature_twice_reaches_backend(_rig):
    backend_calls, events = _rig
    _hit()
    _hit()
    assert len(backend_calls) == 2, events
    cold = [f for n, f in events
            if n == "midturn_suppressed" and f.get("reason") == "midturn_cooldown"]
    assert cold == [], events


# ---------------------------------------------------------------------------
# P2 — cooldown symbols are gone from the module
# ---------------------------------------------------------------------------

def test_p2_cooldown_symbols_removed():
    for attr in ("REASON_COOLDOWN", "COOLDOWN_SECONDS",
                 "_COOLDOWN", "_COOLDOWN_MAX_KEYS"):
        assert not hasattr(dmt, attr), attr
    assert "midturn_cooldown" not in open(
        dmt.__file__, encoding="utf-8").read()


# ---------------------------------------------------------------------------
# P3 — run cap still bites at the 51st verdict
# ---------------------------------------------------------------------------

def _seeded(i):
    # distinct WITHOUT digits (_norm_hash maps digits to '#'): two-letter tag
    return TEXT + "\nseed " + chr(ord("a") + i // 26) + chr(ord("a") + i % 26)


def test_p3_run_cap_still_bites(_rig):
    backend_calls, events = _rig
    # 50 distinct calls succeed and increment run count via _record_consumed
    for i in range(50):
        _hit(text=_seeded(i))
    assert len(backend_calls) == 50, len(backend_calls)
    _hit(text=_seeded(50))
    assert len(backend_calls) == 50, "51st call reached the backend"
    caps = [f for n, f in events
            if n == "midturn_suppressed"
            and f.get("reason") == "midturn_run_cap"]
    assert len(caps) == 1, events


# ---------------------------------------------------------------------------
# P4 — off-task fork suppression unchanged
# ---------------------------------------------------------------------------

def test_p4_off_task_fork_suppression_still_fires(_rig, monkeypatch):
    backend_calls, events = _rig
    monkeypatch.setattr(dmt, "_is_off_task_fork", lambda sid, opts: True)
    _hit()
    assert backend_calls == []
    off = [f for n, f in events
           if n == "midturn_suppressed" and f.get("reason") == "off_task_fork"]
    assert len(off) == 1, events


# ---------------------------------------------------------------------------
# P5 — distinct signatures reach the backend
# ---------------------------------------------------------------------------

def test_p5_distinct_signatures_reach_backend(_rig):
    backend_calls, events = _rig
    _hit(text=TEXT + "\ncase one")
    _hit(text=TEXT + "\ncase two")
    _hit(text=TEXT + "\ncase three")
    assert len(backend_calls) == 3, events
