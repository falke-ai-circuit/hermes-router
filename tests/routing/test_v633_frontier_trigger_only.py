"""v6.33.0 — the frontier lane's emit is governed ONLY by its triggers.

Owner directive: no daily spend cap, no minimum time between emits; PRE on
complexity + impact area, POST on work volume. These ten pins are the
guard against the removed gates coming back, and against the kept triggers
being broken by the removal:

  (a) PRE fires twice in a row on the same session/task/identical ask
      (no cooldown, no per-task cap; the TTL dedupe is the only per-task
      guard and it expires with time, not with money).
  (b) PRE fires with the spend ledger far over the old $2/day cap and
      `maybe_execute_anchored` never returns a cap_blocked outcome.
  (c) POST fires on the first model turn after the ask (no min-turn floor)
      when the work-mass gate passes.
  (d) the complexity/impact gate still suppresses a low-impact ask.
  (e) work_mass still suppresses a low-volume POST.
  (f) config load tolerates a profile config.yaml that still carries the
      removed knobs (fleet configs do) — no break, no fatal warn.
  (g) the anchor failure backoff surface is gone.
  (h) the session pre-cooldown is gone — a second task fires immediately.
  (i) v6.33.0 cadence removal: a low-volume turn on the 3rd / 6th substantive
      turn with no work mass must NOT fire a POST (deferred as `no_trigger`).
  (j) a work-mass turn fires regardless of the substantive-turn number.
"""
import time

import pytest

from hermes_router import anchor_chain
from hermes_router import anchor_exec
from hermes_router import completion_audit as ca
from hermes_router import router_core
from hermes_router import state

PLAN_ASK = ("Design a multi-stage migration plan for splitting the monolith "
            "into services, including architecture trade-offs between "
            "approaches.")
RESP = "Done. " + "The change is in place and the build is green. " * 20
SID = "s-v633"


def _chain():
    return anchor_chain.AnchorChainCfg(
        primary=anchor_chain.parse_anchor_uri(
            "openrouter://test/anchor-primary", "primary"),
        judge=None, overflow="pass_through", pricing={})


@pytest.fixture()
def _pre_env(monkeypatch):
    state.clear()
    router_core._test_reset()
    monkeypatch.setattr(_orch, "_complexity_level", lambda: 3)
    monkeypatch.setattr(_orch, "_complexity_cfg",
                        lambda: {"pre_mode": "route", "mid_mode": "route"})
    monkeypatch.setattr(router_core.anchor_chain, "load_anchor_chain",
                        lambda: _chain())
    yield
    router_core._test_reset()
    state.clear()


# --------------------------------------------------------------------------
# (a) PRE fires twice in a row — no cooldown, no per-task cap
# --------------------------------------------------------------------------

def test_a_pre_fires_twice_in_a_row_same_task(_pre_env):
    d1 = router_core.dispatch(PLAN_ASK, session_id=SID, model="m")
    assert d1.reason == "complexity_orientation"
    d2 = router_core.dispatch(PLAN_ASK, session_id=SID, model="m")
    assert d2.reason == "complexity_orientation", \
        "a second identical PRE decision must still fire"

    first = router_core.stage_model_swap(SID, d1)
    assert first is not None
    router_core.pending_model_swap(SID)  # consume

    # Inside the TTL the retained per-turn dedupe is the ONLY guard; the
    # refusal names it (no cap_/budget_/cooldown reason exists any more).
    assert router_core.stage_model_swap(SID, d1) is None
    assert router_core.last_stage_refusal(SID, d1.task_id) == \
        "swap_already_staged"

    # Past the TTL the same task stages again — no per-task budget.
    key = (SID, d1.task_id)
    with router_core._PENDING_SWAP_LOCK:
        router_core._SWAP_DONE[key] = time.time() - (
            router_core._SWAP_DONE_TTL + 1.0)
    assert router_core.stage_model_swap(SID, d1) is not None


# --------------------------------------------------------------------------
# (b) PRE fires with spend far over the old $2/day cap
# --------------------------------------------------------------------------

def test_b_pre_fires_over_old_cap_and_no_cap_blocked_outcome(monkeypatch,
                                                            _pre_env):
    anchor_chain.record_spend(50.0)  # 25x the retired $2/day cap
    assert anchor_chain.today_spend() >= 50.0
    assert not hasattr(anchor_chain, "cap_check")
    assert not hasattr(anchor_chain.AnchorChainCfg, "daily_cap_usd")

    d = router_core.dispatch(PLAN_ASK, session_id=SID, model="m")
    rec = router_core.stage_model_swap(SID, d)
    assert rec is not None, "no cap may block staging"

    seen = []
    monkeypatch.setattr(_pend, "pending_model_swap", lambda sid: rec)
    monkeypatch.setattr(anchor_exec, "_retry_anchored_async",
                        lambda *a, **k: None)
    monkeypatch.setattr(anchor_exec, "anchored_call",
                        lambda ep, kw, timeout=0: (
                            seen.append(kw) or
                            ("ORIENTATION BRIEF\n- shape: done", 0.01, 10, 5)))
    out = anchor_exec.maybe_execute_anchored(
        SID, {"messages": [{"role": "user", "content": "x"}]})
    assert seen, "the anchored call must run regardless of spend"
    assert not (isinstance(out, tuple) and out and out[0] == "cap_blocked")


# --------------------------------------------------------------------------
# (c) POST fires on the first model turn when work mass passes
# --------------------------------------------------------------------------

def test_c_post_fires_on_first_model_turn_when_work_mass_passes(monkeypatch):
    """The retired POST floor is gone: on a FRESH session (0 substantive
    turns) with no PRE pairing, work mass alone reaches the real consult
    (anchored_call), not a floor refusal."""
    from hermes_router import anchor_exec
    events = []
    monkeypatch.setattr(ca, "_log", lambda ev, **kw: events.append((ev, kw)))
    monkeypatch.setattr(ca, "_log_pair", lambda stage, ok, **kw: None)
    monkeypatch.setattr(ca, "audit_topology", lambda: "sync")
    monkeypatch.setattr(ca, "audit_sync_seconds", lambda: 24)
    monkeypatch.setattr(ca, "audit_enabled", lambda: True)
    monkeypatch.setattr(ca, "eligible", lambda *a, **k: (True, "test"))
    monkeypatch.setattr(ca, "is_closure_response", lambda a, r: False,
                        raising=False)
    monkeypatch.setattr(ca, "stash_verdict", lambda *a, **k: None)
    monkeypatch.setattr(anchor_chain, "load_anchor_chain", lambda: _chain())
    calls = []
    monkeypatch.setattr(
        anchor_exec, "anchored_call",
        lambda ep, kw, timeout=0: (
            calls.append(ep.model) or
            ("VERDICT: holds.\nNOTE: none.", 0.01, 10, 5)))
    from hermes_router import closure_pass
    monkeypatch.setattr(closure_pass, "revise", lambda *a, **k: None)
    ca._set_gate_cause("")
    sid = "s-v633-c"
    state.clear()
    router_core._test_reset()
    assert state.substantive_turn_count(sid) == 0
    ca.audit_gate(sid, RESP, ask_override=PLAN_ASK,
                  context={"request": {"messages": [
                      {"role": "tool", "content": "ok"}] * 60}})
    assert calls, "work mass passed but the POST consult never reached the endpoint"
    fired = [kw for ev, kw in events if ev == "post_reflection_fired"]
    assert fired, events


# --------------------------------------------------------------------------
# (d) the complexity/impact gate still suppresses a low-impact ask
# --------------------------------------------------------------------------

def test_d_complexity_gate_still_suppresses_low_impact_ask(_pre_env):
    d = router_core.dispatch("what is 2+2", session_id=SID, model="m")
    assert d.reason != "complexity_orientation"
    assert d.mode != router_core.MODE_CONSULT


# --------------------------------------------------------------------------
# (e) work_mass still suppresses a low-volume POST
# --------------------------------------------------------------------------

def test_e_work_mass_still_suppresses_low_volume_post(monkeypatch):
    low = {"request": {"messages": [{"role": "tool", "content": "ok"}]}}
    gate = ca.work_mass_gate(low)
    assert gate["fire"] is False and gate["reason"] == "below", gate

    monkeypatch.setattr(ca, "_log", lambda ev, **kw: None)
    monkeypatch.setattr(ca, "_log_pair", lambda *a, **k: None)
    monkeypatch.setattr(ca, "audit_topology", lambda: "sync")
    monkeypatch.setattr(ca, "audit_sync_seconds", lambda: 24)
    monkeypatch.setattr(ca, "audit_enabled", lambda: True)
    monkeypatch.setattr(ca, "eligible", lambda *a, **k: (True, "test"))
    monkeypatch.setattr(ca, "is_closure_response", lambda a, r: False,
                        raising=False)
    monkeypatch.setattr(ca, "stash_verdict", lambda *a, **k: None)
    calls = []
    monkeypatch.setattr(ca, "run_completion_audit_sync",
                        lambda *a, **k: calls.append(k))
    ca._set_gate_cause("")
    ca.audit_gate("s-v633-e", RESP, ask_override=PLAN_ASK, context=low)
    assert not calls, "a low-volume POST must stay suppressed"


# --------------------------------------------------------------------------
# (f) config load tolerates a profile config that still carries old knobs
# --------------------------------------------------------------------------

def test_f_config_load_tolerates_removed_knobs(monkeypatch):
    from hermes_router.core import config_access, telemetry

    rows = []
    monkeypatch.setattr(telemetry, "log_route",
                        lambda event, **f: rows.append((event, dict(f))))
    stale_section = {
        "enabled": True,
        "anchor": {"daily_cap_usd": 2.0},
        "anchor_chain": {"primary": {"scheme": "nous", "model": "m"},
                         "daily_cap_usd": 2.0},
        "routing_daily_cap_usd": 0.0,
        "complexity": {
            "level": 3,
            "pre_cooldown_seconds": 600,
            "consult_cooldown_turns": 5,
            "consult_min_turns": 2,
            "consult_post_min_turns": 4,
            "consult_max_per_task": 1,
            "anchor_backoff": {"enabled": True, "base_s": 30.0,
                               "max_s": 1800.0, "ttl_s": 3600.0},
        },
        "consult_max_per_task": 1,
        "consult_min_turns": 1,
        "consult_post_min_turns": 4,
    }
    monkeypatch.setattr(config_access, "router_section",
                        lambda: dict(stale_section))
    # Load-time validation must not raise nor emit a row naming a stale key.
    config_access.validate_config()
    stale_names = ("daily_cap_usd", "pre_cooldown_seconds",
                   "consult_cooldown_turns", "anchor_backoff",
                   "consult_max_per_task", "consult_min_turns",
                   "consult_post_min_turns", "routing_daily_cap_usd")
    named = [f.get("path", "") for _, f in rows
             if any(s in str(f.get("path", "")) for s in stale_names)]
    assert not named, named
    # And the chain still loads from the stale block.
    monkeypatch.setattr(config_access, "sub_block", lambda name: {
        "primary": "openrouter://test/model", "daily_cap_usd": 2.0})
    cfg = anchor_chain.load_anchor_chain()
    assert cfg is not None and cfg.primary is not None

# --------------------------------------------------------------------------
# (g) the anchor failure backoff is gone — a failed stage never blocks the next
# --------------------------------------------------------------------------

def test_g_no_anchor_failure_backoff_surface(_pre_env):
    for name in ("_ANCHOR_FAIL_BACKOFF", "anchor_backoff_cfg",
                 "anchor_backoff_window", "record_anchor_backoff_failure",
                 "clear_anchor_backoff", "anchor_backoff_active",
                 "anchor_backoff_active_count"):
        assert not hasattr(router_core, name), name


# --------------------------------------------------------------------------
# (h) the session pre-cooldown is gone — a DIFFERENT task fires immediately
# --------------------------------------------------------------------------

def test_h_pre_cooldown_gone_second_task_fires_immediately(monkeypatch):
    """v6.33.0: the session pre-cooldown is gone — a second task fires NOW.

    Task A's PRE runs through the REAL dispatcher_pre pass: that is the seam
    where the parent (5fae1c8) writes the cooldown substrate
    (state.record_staged_consult / last_staged_consult), so this pin FAILS at
    the parent (task B is pre_cooldown-suppressed there) while router_core
    .dispatch alone never reached that write.
    """
    from unittest import mock

    from hermes_router import config_access, decision, dispatcher_pre, route_gate

    sid = SID + "-h"
    router_core._test_reset()
    state.clear()
    state.reset_turn_identity(sid)
    route_gate.clear_declared(sid)
    route_gate.clear_turn_claims(sid)
    monkeypatch.setattr(_orch, "_complexity_level", lambda: 3)
    monkeypatch.setattr(_orch, "_complexity_cfg",
                        lambda: {"pre_mode": "route", "mid_mode": "route"})
    monkeypatch.setattr(_pend, "_primary_model", lambda: "m")
    chain = mock.Mock()
    chain.endpoint_for.return_value = mock.Mock(model="frontier-x")
    monkeypatch.setattr(router_core.anchor_chain, "load_anchor_chain",
                        lambda: chain)
    monkeypatch.setattr(config_access, "router_section", lambda: {})
    monkeypatch.setattr(_orch, "_decision_cfg",
                        lambda: {"enabled": True, "level": 3})
    monkeypatch.setattr(decision, "_cfg",
                        lambda: {"enabled": True, "level": 3})
    monkeypatch.setattr(_pend, "pending_model_swap", lambda s: None)
    if hasattr(router_core, "pre_cooldown_seconds"):
        # Parent tree only: the suite conftest pins the knob to 0, which would
        # short-circuit the very gate this pin exists to catch. Re-arm it so
        # the removed 600s window is actually exercised.
        monkeypatch.setattr(router_core, "pre_cooldown_seconds", lambda: 600)

    # Task A — the real PRE seam (stages task A and, at the parent, records
    # the last staged consult that armed the session cooldown).
    assert dispatcher_pre._dispatch_pass(PLAN_ASK, sid, "m") is True

    # Task B — a DIFFERENT ask in the SAME session fires immediately.
    other = ("Plan the rollout order for the billing service split, "
             "including the trade-offs of each sequencing option.")
    second = router_core.dispatch(other, session_id=sid, model="m")
    assert second.reason == "complexity_orientation", \
        "a different task in the same session must not be pre_cooldown-suppressed"
    assert router_core.stage_model_swap(sid, second) is not None
    assert not hasattr(state, "last_staged_consult"), \
        "the pre-cooldown substrate must not exist"


# --------------------------------------------------------------------------
# (i) no cadence: a volume-less 3rd / 6th substantive turn never fires POST
# --------------------------------------------------------------------------

def test_i_low_volume_turn_never_fires_post_on_any_turn(monkeypatch):
    sid = "s-v633-i"
    state.clear()
    router_core._test_reset()
    events = []
    monkeypatch.setattr(ca, "_log", lambda ev, **kw: events.append((ev, kw)))
    monkeypatch.setattr(ca, "work_mass_gate", lambda ctx=None: {
        "fire": False, "tools": 0, "files": 0, "mutations": 0,
        "thr": 40, "files_thr": 5, "muts_thr": 10, "reason": "thin",
        "reworks": 0})
    monkeypatch.setattr(ca, "_already_reflected", lambda s: False,
                        raising=False)
    monkeypatch.setattr(ca, "audit_enabled", lambda: True)
    monkeypatch.setattr(ca, "is_closure_response", lambda a, r: False,
                        raising=False)
    for turn in range(1, 8):
        out = ca.audit_gate(sid, RESP,
                            ask_override="status update %d on the plan" % turn)
        assert out is None, "turn %d: volume-less POST fired" % turn
        skips = [kw for ev, kw in events if ev == "audit_gate_skip"]
        assert any(kw.get("reason") == "no_trigger" for kw in skips), (turn, skips)
        assert not any(kw.get("reason") == "cadence" for kw in skips), skips
        assert not any(ev == "post_reflection_fired" for ev, _ in events)
    assert state.substantive_turn_count(sid) == 7


# --------------------------------------------------------------------------
# (j) work mass fires POST regardless of the turn number
# --------------------------------------------------------------------------

def test_j_work_mass_fires_on_any_turn_number(monkeypatch):
    from hermes_router import closure_pass
    state.clear()
    router_core._test_reset()
    saw = []
    monkeypatch.setattr(ca, "_log", lambda ev, **kw: saw.append((ev, kw)))
    monkeypatch.setattr(ca, "_log_pair", lambda stage, ok, **kw: None)
    monkeypatch.setattr(ca, "audit_topology", lambda: "sync")
    monkeypatch.setattr(ca, "audit_sync_seconds", lambda: 24)
    monkeypatch.setattr(ca, "audit_enabled", lambda: True)
    monkeypatch.setattr(ca, "eligible", lambda *a, **k: (True, "test"))
    monkeypatch.setattr(ca, "is_closure_response", lambda a, r: False,
                        raising=False)
    monkeypatch.setattr(ca, "stash_verdict", lambda *a, **k: None)
    monkeypatch.setattr(closure_pass, "revise", lambda *a, **k: None)
    monkeypatch.setattr(anchor_chain, "load_anchor_chain", lambda: _chain())
    monkeypatch.setattr(
        anchor_exec, "anchored_call",
        lambda ep, kw, timeout=0: ("VERDICT: holds.\nNOTE: none.", 0.01, 10, 5))
    for turn in (1, 3, 7):
        sid = "s-v633-j-%d" % turn
        while state.substantive_turn_count(sid) < turn - 1:
            state.bump_substantive_turn(sid)
        assert state.substantive_turn_count(sid) == turn - 1
        saw.clear()
        ca._set_gate_cause("")
        ca.audit_gate(sid, RESP, ask_override=PLAN_ASK + " step %d" % turn,
                      context={"request": {"messages": [
                          {"role": "tool", "content": "ok"}] * 60}})
        assert state.substantive_turn_count(sid) == turn, \
            "the gate still bumps the turn-identity counter (turn %d)" % turn
        fired = [kw for ev, kw in saw if ev == "post_reflection_fired"]
        assert fired, (turn, saw)
        assert str(fired[0].get("trigger", "")).startswith("work_mass_"), fired

from hermes_router.pipeline import orchestrate as _orch  # noqa: E402,F401  M04-07D patch redirect

from hermes_router.pipeline.route import pending as _pend  # noqa: E402,F401  M04-07D patch redirect
