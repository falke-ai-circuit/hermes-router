"""Router core — self-contained kernel for logic that has not moved yet.

M04-07D (S5 step 3, ruling M04-07AR §a): the 22 orchestration rows live in
pipeline/orchestrate.py and the 5 pending-swap rows in
pipeline/route/pending.py; this module is a delegating shim that re-exports
them so every existing import path (`hermes_router.router_core`) keeps
working — 127 test modules reference it.

STILL DEFINED HERE (and why):
  * `_int_knob`, `aux_consult_min_interval`, `_complexity_cfg`,
    `_decision_cfg`, `_complexity_level`, `_lane_enabled` — M04-07C wrappers
    over kernel/config/knobs.py (the 22 orchestration knob wrappers are
    step 5).
  * `_test_reset` — orchestrates the reset of orchestrate + pending state and
    the consult envelopes (lanes/frontier/consult.py).

M04-07E (S5 step 4): the five consult rows (build_frontier_request,
_frontier_pov_claims, build_frontier_envelope, store_consult_result,
take_consult_result) + `_CONSULT_RESULTS` live in lanes/frontier/consult.py and
are re-exported here.
"""
from __future__ import annotations

import time
from typing import Any, Dict, List, Optional, Tuple

from . import anchor_chain  # noqa: F401 — router_core.anchor_chain patch surface
from . import complexity  # noqa: F401 — router_core.complexity patch surface
from .kernel.config import knobs as _knobs
from .pipeline import orchestrate as _orchestrate
from .pipeline.route import pending as _pending

from .pipeline.orchestrate import (  # noqa: F401 — delegating shim (definition in pipeline/orchestrate.py)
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
from .pipeline.route.pending import (  # noqa: F401 — delegating shim (definition in pipeline/route/pending.py)
    _PENDING_SWAP_LOCK, _PENDING_SWAP, _SWAP_DONE, _SWAP_DONE_TTL,
    _SWAP_DONE_MAX,
)


# M04-07E: the pending-swap READERS are delegating wrappers (not re-exported
# function objects) so a patch on EITHER module still bites the other side:
# root consumers call router_core.<name>, while pipeline reads _pending.<name>.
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


# ---------------------------------------------------------------------------
# Complexity-mode + shadow config (v3.3.0 F2 — dual-section reader as existing)
# ---------------------------------------------------------------------------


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


# ---------------------------------------------------------------------------
# Dispatcher
# ---------------------------------------------------------------------------


def _complexity_level() -> int:
    """M04-07CN (S5 step 2b, ruling M04-07AR §b): the config intensity
    reader lives in kernel/config/knobs.py; its two root-module callables
    (complexity.normalize_level, anchor_chain.load_anchor_chain) are
    injected there by gate/registration.py at load time."""
    return _knobs._complexity_level(complexity_cfg=_complexity_cfg)


def _lane_enabled(lane: str) -> bool:
    """M04-07C (S5 step 2): the lane enable switch lives in
    kernel/config/knobs.py. The two config readers are passed in from THIS
    module so a monkeypatch on router_core._complexity_cfg / _decision_cfg
    still drives the outcome."""
    return _knobs._lane_enabled(lane, complexity_cfg=_complexity_cfg,
                                decision_cfg=_decision_cfg)



from .lanes.frontier import consult as _consult  # M04-07E S5 step 4: consult rows
from .lanes.frontier.consult import (  # noqa: F401 — delegating shim (definition in lanes/frontier/consult.py)
    _CONSULT_RESULTS, _CONSULT_RESULTS_MAX,
)


# M04-07E: the five consult rows are delegating wrappers so a monkeypatch on
# router_core.<name> and one on lanes.frontier.consult.<name> both bite.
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


# ---------------------------------------------------------------------------
# M04-07FA (S5 step 5a): the 22 dispatcher knob readers now live in
# kernel/config/knobs.py; these one-line delegating wrappers keep the
# `hermes_router.router_core.<name>` spelling alive for one milestone. They
# read `_knobs.<name>` at CALL time, so a patch on either module bites.
# ---------------------------------------------------------------------------

def _persona_system_prompt(request: Optional[dict] = None) -> str:
    return _knobs._persona_system_prompt(request)


def _cfg() -> Dict[str, Any]:
    return _knobs._cfg()


def _classification_cfg() -> Dict[str, Any]:
    return _knobs._classification_cfg()


def _enabled() -> bool:
    return _knobs._enabled()


def _dry_run() -> bool:
    return _knobs._dry_run()


def _flinch_reason_gate() -> bool:
    return _knobs._flinch_reason_gate()


def _pre_patterns() -> List[str]:
    return _knobs._pre_patterns()


def _post_patterns() -> List[str]:
    return _knobs._post_patterns()


def _match_threshold() -> int:
    return _knobs._match_threshold()


def _doctrine_verdict_enabled() -> bool:
    return _knobs._doctrine_verdict_enabled()


def _aux_classify_enabled() -> bool:
    return _knobs._aux_classify_enabled()


def _aux_mode() -> str:
    return _knobs._aux_mode()


def _pending_ttl() -> float:
    return _knobs._pending_ttl()


def thread_digest_chars() -> int:
    return _knobs.thread_digest_chars()


def thread_digest_asks() -> int:
    return _knobs.thread_digest_asks()


def render_max_chars() -> int:
    return _knobs.render_max_chars()


def cap_render(text: str, limit: int) -> str:
    return _knobs.cap_render(text, limit)


def _substance_frame() -> str:
    return _knobs._substance_frame()


def _extract_last_user_message(request: Dict[str, Any]):
    return _knobs._extract_last_user_message(request)


def _extract_text_from_message(msg: Dict[str, Any]) -> str:
    return _knobs._extract_text_from_message(msg)


def _replace_last_user_message(request: Dict[str, Any], new_text: str) -> Dict[str, Any]:
    return _knobs._replace_last_user_message(request, new_text)


def _session_id_from_context(**context: Any) -> str:
    return _knobs._session_id_from_context(**context)
