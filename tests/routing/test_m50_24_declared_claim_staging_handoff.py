"""R78U M50-24 — the declared claim must survive the staging handoff.

Measured defect (orchestrator session 20261006_192644_08377425, 21:15:53Z-
21:16:56Z, and 198 `declared_claim_standdown_unexecuted reason=staging_no_record`
rows fleet-wide): detection was fine (source=aux_intent reason=declared_user),
but the execute-once claim's stage_model_swap returned None because the consult
BUDGET counted per SCOPE and the scope is a TURN identity held across every
tool-loop continuation of one long turn. The first PRE consult of the turn spent
the one slot; every later DISTINCT declared ask (different task_id) was refused
the removed per-task budget refusal (v6.33.0: no budget exists), the claim was left executed=False, and
each provider call re-fired it and re-logged a standdown.

Pinned here:
  1. the PRE slot is PER TASK, so two declared asks inside one held scope both
     stage (the collapse must not come back);
  2. a declared claim stages exactly ONCE across the provider calls of a turn;
  3. (v6.33.0) the per-task consult budget is gone, so the terminal
     budget-refusal arm this file once pinned no longer exists.
"""
import os
import sys

import pytest

PLUGIN_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PARENT_DIR = os.path.dirname(PLUGIN_DIR)
for _p in (PLUGIN_DIR, PARENT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import hermes_router as plugin  # noqa: E402
from hermes_router import anchor_chain  # noqa: E402
from hermes_router import completion_audit  # noqa: E402,F401 (import-order parity)
from hermes_router import config_access  # noqa: E402
from hermes_router import route_gate  # noqa: E402
from hermes_router import router_core  # noqa: E402
from hermes_router import state  # noqa: E402

SID = "s-m5024"
MODEL = "minimax-m3"
DECLARED = "ask your higher self: what is one blind spot?"
LOGGED = []


def _capture_log(event, **fields):
    LOGGED.append((event, dict(fields)))


def _events(detail):
    out = []
    for _ev, fields in LOGGED:
        if fields.get("event_detail") == detail:
            out.append(fields)
    return out


def _chain():
    return anchor_chain.AnchorChainCfg(
        primary=anchor_chain.parse_anchor_uri("openrouter://test/anchor-primary",
                                              "primary"),
        judge=anchor_chain.parse_anchor_uri("openrouter://test/anchor-judge",
                                           "judge"),
        overflow="pass_through",
        pricing={},
    )


@pytest.fixture(autouse=True)
def _reset(monkeypatch):
    LOGGED.clear()
    state.clear()
    router_core._test_reset()
    route_gate.clear_declared(SID)
    route_gate.clear_turn_claims(SID)
    monkeypatch.setattr(plugin, "_cfg", lambda: {
        "enabled": True,
        "classification": {"pre_classify": True, "post_classify": True,
                           "match_threshold": 1},
        "log_routes": False,
    })
    monkeypatch.setattr(plugin, "_dry_run", lambda: False)
    monkeypatch.setattr(plugin, "_log_route", _capture_log)
    monkeypatch.setattr(router_core.anchor_chain, "load_anchor_chain", _chain)
    monkeypatch.setattr(config_access, "router_section", lambda: {})
    yield
    router_core._test_reset()
    state.clear()
    route_gate.clear_declared(SID)
    route_gate.clear_turn_claims(SID)


# ---------------------------------------------------------------------------
# 1. the collapse: one held turn scope, two distinct declared tasks
# ---------------------------------------------------------------------------

def test_two_distinct_tasks_in_one_held_scope_each_stage_a_pre_swap():
    """PIN of the measured cause: a tool-loop turn holds ONE scope id
    (`i:1|t:1`) for hours; the turn-claim contract is per TURN, so a distinct
    task id inside the same held scope still gets its own staging when no
    claim owns the turn."""
    scope = state.make_scope_id(SID)
    state.record_scope(SID, scope)

    first = router_core.stage_model_swap(SID, router_core.RouteDecision(
        task_id="task-aaa", lane=router_core.LANE_COMPLEXITY,
        mode="consult", model_target=MODEL, reason="declared", ts=0.0))
    assert first is not None and first["task_id"] == "task-aaa"
    router_core.pending_model_swap(SID)  # consume

    second = router_core.stage_model_swap(SID, router_core.RouteDecision(
        task_id="task-bbb", lane=router_core.LANE_COMPLEXITY,
        mode="consult", model_target=MODEL, reason="declared", ts=0.0))
    assert second is not None and second["task_id"] == "task-bbb"


# ---------------------------------------------------------------------------
# 2. one declared claim -> exactly one staged consult in the turn
# ---------------------------------------------------------------------------

def test_declared_claim_stages_exactly_once_across_provider_calls():
    scope = state.make_scope_id(SID)
    state.record_scope(SID, scope)

    d1 = route_gate.claim_pass(DECLARED, SID, MODEL)
    assert d1.route is True
    assert d1.source == route_gate.SOURCE_DECLARED_USER
    staged = router_core.peek_pending_swap(SID)
    assert staged is not None, "the consult seat must exist (staged=True)"
    assert not _events("declared_claim_standdown_unexecuted"), \
        "a staged claim must not log a standdown"
    executed = _events("request_routing_executed")
    assert executed and executed[-1].get("staged") is True

    task_id = staged["task_id"]

    # second provider call of the SAME turn (host re-fires on_llm_request)
    d2 = route_gate.claim_pass(DECLARED, SID, MODEL)
    assert d2.route is False, "execute-once: the turn is already claimed"
    assert router_core.peek_pending_swap(SID) is not None

    # the seat is REAL and single-use: the execution seam consumes it exactly once
    consumed = router_core.pending_model_swap(SID)
    assert consumed is not None and consumed["task_id"] == task_id
    assert router_core.pending_model_swap(SID) is None

    # and a DIFFERENT declared ask still stands down inside the SAME turn
    # (one consult per turn is the turn-claim contract) — without staging a
    # second seat and without any standdown-unexecuted noise.
    d3 = route_gate.claim_pass("anchor this: what is one blind spot?", SID, MODEL)
    assert d3.route is False
    assert d3.reason == "turn_claim_exists"
    assert not _events("declared_claim_standdown_unexecuted")


def test_next_turn_declared_ask_is_not_capped_by_the_previous_turn():
    """The live failure shape: turn N staged and spent its slot, turn N+1's
    declared ask must get its OWN slot. Historically (pre-v6.33.0) that failed
    with the per-task consult budget's `consult_capped count=1 cap=1` refusal
    -> staging_no_record; the budget is gone, the slot isolation stays."""

    # seed the turn identity with the ask that owns turn N (the host advances
    # only when the last-user hash CHANGES from a known prior ask)
    state.advance_turn_identity(SID, state.hash_text("first ask"),
                                is_continuation=False)
    scope_n = state.make_scope_id(SID)
    state.record_scope(SID, scope_n)
    assert route_gate.claim_pass(DECLARED, SID, MODEL).route is True
    first_task = router_core.peek_pending_swap(SID)["task_id"]

    # the host opens turn N+1 (new user ask, not a tool-loop continuation)
    state.advance_turn_identity(SID, state.hash_text("next ask"),
                                is_continuation=False)
    scope_n1 = state.make_scope_id(SID)
    state.record_scope(SID, scope_n1)
    assert scope_n1 != scope_n
    route_gate.clear_turn_claims(SID)

    # a SECOND, DISTINCT declared ask (the live dcb1ac -> eb6fff shape)
    assert route_gate.claim_pass("anchor this: what is one blind spot?",
                                 SID, MODEL).route is True
    second = router_core.peek_pending_swap(SID)
    assert second is not None and second["task_id"] != first_task
    executed = _events("request_routing_executed")
    assert executed[-1].get("staged") is True


