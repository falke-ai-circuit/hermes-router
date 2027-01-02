"""Router core — import-path shim (retired M04-07H, S5 step 7).

M04-07D (S5 step 3): the 22 orchestration rows live in pipeline/orchestrate.py
and the 5 pending-swap rows in pipeline/route/pending.py. M04-07E (step 4): the
5 consult rows live in lanes/frontier/consult.py. M04-07C/07CN/07FA: the knob
readers live in kernel/config/knobs.py. M04-07H (step 7) retires the
delegating shim: this module keeps NO behaviour of its own — it is the
import-path shim for the 127+ test modules that spell
`hermes_router.router_core.<name>`.

Retirement shape:
  * every remaining name is a static re-export from its canonical owner
    (imported once, same object: `router_core.dispatch is
    pipeline.orchestrate.dispatch`);
  * the names the suite monkeypatches ON THIS MODULE keep one-line
    call-through wrappers, because a patch on router_core.<name> must still
    drive the sibling reader in the same namespace:
      - `_complexity_cfg`, `_decision_cfg` (tests/conftest.py pins
        `router_core._complexity_cfg`), read by `aux_consult_min_interval`,
        `_complexity_level`, `_lane_enabled`;
      - the pending-swap readers/writers (`_primary_model`,
        `_consult_no_frontier_config`, `stage_model_swap`,
        `pending_model_swap`, `peek_pending_swap`);
      - the five consult rows;
      - `_test_reset` (orchestrate + pending + consult envelopes);
      - `_int_knob`.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from . import anchor_chain  # noqa: F401 — router_core.anchor_chain patch surface
from . import complexity  # noqa: F401 — router_core.complexity patch surface
from .kernel.config import knobs as _knobs
from .lanes.frontier import consult as _consult
from .pipeline import orchestrate as _orchestrate
from .pipeline.route import pending as _pending

from .pipeline.orchestrate import (  # noqa: F401 — re-export (definition in pipeline/orchestrate.py)
    LANE_UNCENSORED, LANE_COMPLEXITY, LANE_DECISION, MODE_FLASH_DIRECT,
    MODE_PLAN, MODE_CONSULT, MODE_DECISION_SCORE, VALID_MODES, _LOCK,
    _TASK_STATE, _TASK_STATE_MAX, _TOOL_RESULT_SEEN, _TOOLLOOP_STATE,
    _SYSTEM_INJECTED_PREFIXES, _VERIFY_CLASS_MAX_CHARS, _VERIFY_IMPERATIVE_RE,
    _VERIFY_ANALYSIS_DIMS_RE, _obs_warn, _clean_opinion_tradeoff,
    _no_manual_trigger_pre, _declared_fork_pre, RouteDecision,
    _note_stage_refusal, last_stage_refusal, task_id_for, task_state,
    record_provider_failure, record_tool_call, _normalize_call_sig,
    _classify_error_text, _novel_text, _is_verify_class_exempt,
    _is_system_injected_turn, _prompt_injection_flag, _strip_injection_clause,
    dispatch, _route_independence_armed, _note_route_independence,
)
from .pipeline.route.pending import (  # noqa: F401 — re-export (definition in pipeline/route/pending.py)
    _PENDING_SWAP_LOCK, _PENDING_SWAP, _SWAP_DONE, _SWAP_DONE_TTL,
    _SWAP_DONE_MAX,
)
from .lanes.frontier.consult import (  # noqa: F401 — re-export (definition in lanes/frontier/consult.py)
    _CONSULT_RESULTS, _CONSULT_RESULTS_MAX,
)
from .kernel.config.knobs import (  # noqa: F401 — re-export (definition in kernel/config/knobs.py)
    _persona_system_prompt, _cfg, _classification_cfg, _enabled, _dry_run,
    _flinch_reason_gate, _pre_patterns, _post_patterns, _match_threshold,
    _doctrine_verdict_enabled, _aux_classify_enabled, _aux_mode, _pending_ttl,
    thread_digest_chars, thread_digest_asks, render_max_chars, cap_render,
    _substance_frame, _extract_last_user_message, _extract_text_from_message,
    _replace_last_user_message, _session_id_from_context,
)


# ---------------------------------------------------------------------------
# Call-through wrappers (the patch surface — see the module docstring)
# ---------------------------------------------------------------------------

def _primary_model() -> Optional[str]:
    """M04-07D: the reader lives in pipeline/route/pending.py."""
    return _pending._primary_model()


def _consult_no_frontier_config() -> bool:
    """M04-07D: the reader lives in pipeline/route/pending.py."""
    return _pending._consult_no_frontier_config()


def stage_model_swap(*args, **kwargs):
    """M04-07D: stage_model_swap lives in pipeline/route/pending.py."""
    return _pending.stage_model_swap(*args, **kwargs)


def pending_model_swap(session_id: str):
    """M04-07D: pending_model_swap lives in pipeline/route/pending.py."""
    return _pending.pending_model_swap(session_id)


def peek_pending_swap(session_id: str):
    """M04-07D: peek_pending_swap lives in pipeline/route/pending.py."""
    return _pending.peek_pending_swap(session_id)


def _int_knob(name: str, default: int) -> int:
    """M04-07C (S5 step 2): reader lives in kernel/config/knobs.py."""
    return _knobs._int_knob(name, default)


def aux_consult_min_interval() -> int:
    """M04-07C (S5 step 2): reader is kernel/config/knobs.py; the complexity
    block is read through this module's _complexity_cfg so a patch on
    router_core._complexity_cfg still changes the answer."""
    return _knobs.aux_consult_min_interval(_complexity_cfg)


def _complexity_cfg() -> Dict[str, Any]:
    """M04-07C (S5 step 2): the `complexity` block reader lives in
    kernel/config/knobs.py (single canonical reader)."""
    return _knobs._complexity_cfg()


def _decision_cfg() -> Dict[str, Any]:
    """M04-07C (S5 step 2): the decision/reflex block reader lives in
    kernel/config/knobs.py."""
    return _knobs._decision_cfg()


def _complexity_level() -> int:
    """M04-07CN (S5 step 2b, ruling M04-07AR §b): the config intensity
    reader lives in kernel/config/knobs.py; its two root-module callables
    (complexity.normalize_level, anchor_chain.load_anchor_chain) are
    injected there by harness/wiring.py at load time."""
    return _knobs._complexity_level(complexity_cfg=_complexity_cfg)


def _lane_enabled(lane: str) -> bool:
    """M04-07C (S5 step 2): the lane enable switch lives in
    kernel/config/knobs.py. The two config readers are passed in from THIS
    module so a monkeypatch on router_core._complexity_cfg / _decision_cfg
    still drives the outcome."""
    return _knobs._lane_enabled(lane, complexity_cfg=_complexity_cfg,
                                decision_cfg=_decision_cfg)


def build_frontier_request(*args, **kwargs):
    """M04-07E: lives in lanes/frontier/consult.py."""
    return _consult.build_frontier_request(*args, **kwargs)


def _frontier_pov_claims(*args, **kwargs):
    """M04-07E: lives in lanes/frontier/consult.py."""
    return _consult._frontier_pov_claims(*args, **kwargs)


def build_frontier_envelope(*args, **kwargs):
    """M04-07E: lives in lanes/frontier/consult.py."""
    return _consult.build_frontier_envelope(*args, **kwargs)


def store_consult_result(route_id: str, envelope: Dict[str, Any]) -> None:
    """M04-07E: lives in lanes/frontier/consult.py."""
    return _consult.store_consult_result(route_id, envelope)


def take_consult_result(route_id: str):
    """M04-07E: lives in lanes/frontier/consult.py."""
    return _consult.take_consult_result(route_id)


def _test_reset() -> None:
    """Tests-only: clear all task-scoped state (orchestrate + pending, and the
    consult-result envelopes in lanes/frontier/consult.py)."""
    _orchestrate._test_reset()
    _consult.reset_state()
