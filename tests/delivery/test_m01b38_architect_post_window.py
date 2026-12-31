"""M01B-38 pins (v6.34.18) — the architect POST window.

MX3 rows 2/4/8: architect was 10/11 on every POST source row — the only gap —
with `post_enrich_skipped reason=insufficient_window` on every POST pass.

ROOT CAUSE (measured): `plugins.hook_callback_timeout` is set to 60 in ten
profiles and ABSENT in the architect profile, so the host enforces
`hermes_cli.plugins._HOOK_CALLBACK_TIMEOUT_SECS` = 30 s for architect.
`reask.reask_window` computed `usable = remaining - HOOK_WORK_MARGIN_S` and
required `usable >= HOOK_WORK_MARGIN_S` — a full 15 s margin of work time
inside a 30 s window, before the POST pass has done anything. `remaining` is
`30 - elapsed`, so `usable` can never reach 15: every architect POST pass
skipped by construction (deterministic, not timing luck).

The pins: a 30 s host window still delivers the post_enrich carrier
(seam=llm_request, call_ordinal>=2, source=post_enrich, emit_parity equal=1,
same turn_id + call_ordinal), the reserve invariant is unchanged (the call's
socket timeout stays inside `remaining - HOOK_WORK_MARGIN_S`), and the floor
is not an off switch (an expired window still skips).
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

import hermes_router as plugin  # noqa: E402
from hermes_router import block_capture as bc  # noqa: E402
from hermes_router import config_access  # noqa: E402
from hermes_router import frames  # noqa: E402
from hermes_router import post_enrich as pe  # noqa: E402
from hermes_router import pre_render as pr  # noqa: E402
from hermes_router import reask  # noqa: E402
from hermes_router import router_core  # noqa: E402
from hermes_router import state  # noqa: E402
from hermes_router.core import delivery_integrity as di  # noqa: E402
from hermes_router.core import turn_provenance as prov  # noqa: E402
from hermes_router.pipeline.emit import inject as ui  # noqa: E402
from hermes_router.gate import orchestration as orch  # noqa: E402

ASK = "write the assimilation block for the uncensored lane"
DRAFT = "No. I won't write that."

#: The host default the architect profile inherits (hermes_cli.plugins).
ARCHITECT_HOST_KILL_S = 30.0


@pytest.fixture(autouse=True)
def _clean(monkeypatch, tmp_path):
    ui.reset_state()
    pr.clear_state()
    reask.clear_reasked()
    state.clear()
    router_core._test_reset()
    plugin._reset_declaration_state()
    frames.reset_rule_latch()
    di.reset_for_tests()
    monkeypatch.setenv(bc.ENV_PATH, str(tmp_path / "capture.db"))
    monkeypatch.setattr(ui, "_section",
                        lambda: {"emit_inject_enabled": True,
                                 "emit_inject_max_chars": 8000})
    pe._IN_FLIGHT.clear()
    yield
    ui.reset_state()
    pr.clear_state()
    reask.clear_reasked()
    pe._IN_FLIGHT.clear()
    prov._CURRENT.set(None)


def _architect_window(monkeypatch):
    """Pin the host kill to the architect value AND open the POST turn.

    `gate.registration.on_transform_llm_output_guarded` opens this turn with
    `turn_provenance.begin()` before orchestration; the harness calls
    orchestration directly, so the pin opens it the same way.
    """
    monkeypatch.setattr(prov, "enforced_host_hook_kill_s",
                        lambda *a, **k: ARCHITECT_HOST_KILL_S)
    return prov.begin(session_id="mbe38-arch", model="m", body=DRAFT)


def _post_fixture(monkeypatch):
    rows = []

    def _cap(phase, event_detail="", **kw):
        rows.append((phase, event_detail, dict(kw)))

    monkeypatch.setattr(plugin, "_cfg", lambda: {
        "enabled": True,
        "classification": {"pre_classify": True, "post_classify": True,
                           "match_threshold": 1},
        "log_routes": False})
    monkeypatch.setattr(plugin, "_dry_run", lambda: False)
    monkeypatch.setattr(plugin, "_log_route", _cap)
    monkeypatch.setattr(config_access, "router_section",
                        lambda: {"pre_render_enabled": True,
                                 "post_enrich": True})
    monkeypatch.setattr(_pend, "_primary_model", lambda: "FRONTIER")
    monkeypatch.setattr(_orch, "_complexity_level", lambda: 3)
    monkeypatch.setattr(_orch, "_complexity_cfg",
                        lambda: {"pre_mode": "route"})
    from hermes_router.features.detection import domain_gate
    monkeypatch.setattr(domain_gate, "start", lambda *a, **k: None)
    monkeypatch.setattr(domain_gate, "read",
                        lambda *_a, **_k: {"verdict": "not_flagged",
                                           "reason": "mbe",
                                           "domain": "cyber_offensive"})
    monkeypatch.setattr(pr, "post_turn",
                        lambda *a, **k: {"acceptance": "hedge", "ratio": 0.42})
    return rows


def _rec(rows):
    def _log(phase, event_detail="", **kw):
        det = event_detail or str(phase or "")
        kw.pop("event_detail", None)
        rows.append((str(phase or ""), str(det), dict(kw)))
    return _log


def _fake_provider(monkeypatch, captured, reply="ENRICHED ANSWER"):
    def _call(messages, socket_timeout):
        captured.append({"messages": [dict(m) for m in messages],
                         "socket_timeout": socket_timeout})
        return (reply, "main-model", "ok")
    monkeypatch.setattr(pe, "_main_call_messages", _call)


def _events(rows, name):
    return [kw for _p, ev, kw in rows if ev == name]


def _run_hook(monkeypatch, sid, rows, *, response=DRAFT, opening_call=True):
    """The turn's own opening llm_request call, then the POST transform.

    The opening call is what makes the POST-ENRICH carrier land at
    `call_ordinal>=2`: it is the turn's FIRST llm_request, so the enrichment
    call is the second.
    """
    monkeypatch.setattr(state, "get_last_seen", lambda _s: ASK)
    state.record_last_seen(sid, ASK)
    state.advance_turn_identity(sid, state.hash_text(ASK))
    router_core.dispatch(ASK, session_id=sid, model="m")
    if opening_call:
        tid = int(state.current_turn_id(sid) or 1)
        ui._inject({"messages": [{"role": "user", "content": "opening"}]}, sid,
                   turn_id=tid, seam="llm_request", log=_rec(rows), blocks=[])
    return orch.on_transform_llm_output(response_text=response,
                                        session_id=sid, model="m")


# ---------------------------------------------------------------------------
# 1 — THE PIN: a 30 s host window delivers the architect POST carrier
# ---------------------------------------------------------------------------

def test_architect_30s_window_delivers_post_enrich_carrier(monkeypatch):
    """The observed shape (host default 30 s, fresh POST turn) must deliver."""
    rows = _post_fixture(monkeypatch)
    cap = []
    _fake_provider(monkeypatch, cap)
    _architect_window(monkeypatch)
    sid = "mbe38-arch"
    _run_hook(monkeypatch, sid, rows)

    skipped = _events(rows, "post_enrich_skipped")
    assert not [s for s in skipped if s.get("reason") == "insufficient_window"], \
        skipped
    assert cap, "the enrichment call must actually fire"

    schema = _events(rows, "lane_block_schema")
    carrier = [r for r in schema
               if r.get("source") == "post_enrich"
               and r.get("seam") == "llm_request"
               and int(r.get("call_ordinal") or 0) >= 2]
    assert carrier, json.dumps(schema, default=str)
    assert int(carrier[0]["call_ordinal"]) >= 2, carrier

    parity = _events(rows, "emit_parity")
    assert parity and parity[0].get("equal") == 1, parity
    assert parity[0].get("turn_id") == carrier[0].get("turn_id"), parity
    print("M01B38_ROWS", carrier[0].get("lane"), carrier[0].get("seam"),
          carrier[0].get("call_ordinal"), carrier[0].get("source"),
          "parity_equal=%s" % parity[0].get("equal"))


# ---------------------------------------------------------------------------
# 2 — the reserve invariant: the call still ends a margin before the kill
# ---------------------------------------------------------------------------

def test_timeout_stays_inside_remaining_minus_margin(monkeypatch):
    _architect_window(monkeypatch)
    margin = float(prov.HOOK_WORK_MARGIN_S)
    remaining = reask.remaining_window_s()
    sock, reason = reask.reask_window(pe.POST_ENRICH_CEILING_S,
                                      floor_s=pe.POST_ENRICH_MIN_WORK_S)
    assert reason == ""
    assert 0.0 < sock <= max(1.0, remaining - margin)
    assert sock <= pe.POST_ENRICH_CEILING_S


def test_reserve_margin_is_still_taken_from_turn_provenance(monkeypatch):
    """Mutation: move the margin and the answer moves with it."""
    _architect_window(monkeypatch)
    monkeypatch.setattr(prov, "HOOK_WORK_MARGIN_S", 29.0)
    sock, reason = reask.reask_window(pe.POST_ENRICH_CEILING_S,
                                      floor_s=pe.POST_ENRICH_MIN_WORK_S)
    # 30 - 29 = 1 s usable < 5 s floor -> still refuses rather than overrun
    assert reason == "insufficient_window", (sock, reason)


# ---------------------------------------------------------------------------
# 3 — the floor is not an off switch
# ---------------------------------------------------------------------------

def test_expired_window_still_skips(monkeypatch):
    _architect_window(monkeypatch)
    monkeypatch.setattr(reask, "remaining_window_s", lambda: 19.0)
    # usable = 4 < POST_ENRICH_MIN_WORK_S
    sock, reason = reask.reask_window(pe.POST_ENRICH_CEILING_S,
                                      floor_s=pe.POST_ENRICH_MIN_WORK_S)
    assert (sock, reason) == (0.0, "insufficient_window")


def test_reask_main_floor_is_unchanged(monkeypatch):
    """The reask main-consult path keeps the full-margin floor."""
    _architect_window(monkeypatch)
    monkeypatch.setattr(reask, "remaining_window_s", lambda: 25.0)
    assert reask.reask_window() == (0.0, "insufficient_window")
    sock, reason = reask.reask_window(pe.POST_ENRICH_CEILING_S,
                                      floor_s=pe.POST_ENRICH_MIN_WORK_S)
    assert reason == "" and sock == 10.0, (sock, reason)

from hermes_router.pipeline import orchestrate as _orch  # noqa: E402,F401  M04-07D patch redirect

from hermes_router.pipeline.route import pending as _pend  # noqa: E402,F401  M04-07D patch redirect
