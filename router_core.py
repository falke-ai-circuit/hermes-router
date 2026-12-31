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
  * `build_frontier_request`, `_frontier_pov_claims`, `build_frontier_envelope`,
    `store_consult_result`, `take_consult_result` + `_CONSULT_RESULTS` — the
    five consult rows, step 4 (lanes/frontier/consult.py).
  * `_test_reset` — orchestrates the reset of orchestrate + pending state and
    clears the consult envelopes that still live here.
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
    _primary_model, _consult_no_frontier_config, stage_model_swap,
    pending_model_swap, peek_pending_swap, _PENDING_SWAP_LOCK, _PENDING_SWAP,
    _SWAP_DONE, _SWAP_DONE_TTL, _SWAP_DONE_MAX, _SWAP_DONE_MAX,
)


# tool-result envelopes consumed by the consult tool (route_id -> envelope)
_CONSULT_RESULTS: Dict[str, Dict[str, Any]] = {}
_CONSULT_RESULTS_MAX = 32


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


# ---------------------------------------------------------------------------
# Consult tool-result envelopes (integration verdict 2 — NEW lane only)
# ---------------------------------------------------------------------------


def build_frontier_request(ask: str, agent: str = "agent", role: str = "",
                           consult_kind: str = "consultation", kind: str = "",
                           route_id: str = "", session_id: str = "",
                           evidence_refs: Optional[List[str]] = None,
                           context: str = "",
                           trigger: str = "pre") -> Dict[str, Any]:
    """lane-request/1 envelope for a frontier PRE consult. {} on failure.

    Phase-2 U3 (plan §3.2-3.4): the frontier lane was the ONE lane with no
    request envelope. The ``extras.frontier.paths`` slot was DECLARED in the
    registry and populated by nothing; it is filled here from ``povs.POV_SET``,
    the same four voices whose dispositions the consult frame renders, so the
    record and the frame cannot disagree about who was asked.

    The consult FRAME is untouched (it still appends povs.claim_instruction()):
    this envelope is the structured record of what the lane sent, beside the
    frame, not a replacement for it. Never raises.
    """
    try:
        from . import povs as _povs
        from .features.envelope import unified as _uenv

        paths = [str(p.name) for p in _povs.POV_SET]
        label = str(consult_kind or kind or "consultation")
        return _uenv.build_request(
            lane="frontier",
            trigger=trigger,
            session_id=str(session_id or ""),
            agent_card={"persona": str(agent or ""), "procedures": str(role or "")},
            ask={"text": str(ask or "").strip(), "kind": "user"},
            context={"session_context": str(context or "")[:1200]},
            extras={"frontier": {
                "paths": paths,
                "evidence_refs": [str(r) for r in (evidence_refs or [])],
                "consult_kind": label,
                "route_id": str(route_id or ""),
                "kind": str(kind or label),
            }},
        ) or {}
    except Exception:  # noqa: BLE001 — never raise
        return {}


def _frontier_pov_claims(answer: str,
                         claims: Optional[Dict[str, Any]] = None,
                         notes: Optional[Dict[str, Any]] = None
                         ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """(pov_claims, dials) for the frontier assimilation envelope.

    Claims come from the caller when the consult already parsed them (the PRE
    call site runs povs.split_projection on the raw body before the advisory is
    cleaned, so the machine channel is gone by envelope time); otherwise they
    are parsed here from the answer text with the SAME parser. Absent claims
    yield an EMPTY LIST — never a fabricated claim, never a crash, and never a
    zero vector pretending to be a measured stance.
    """
    try:
        from . import povs as _povs

        parsed: Dict[str, Any] = {str(k): v for k, v in (claims or {}).items()}
        parsed_notes: Dict[str, Any] = {str(k): v for k, v in (notes or {}).items()}
        if not parsed:
            _dials, _clean, meta = _povs.split_projection(answer)
            if isinstance(meta, dict) and meta.get("format") == "pov":
                parsed = dict(meta.get("claims") or {})
                parsed_notes = dict(meta.get("notes") or {})
        if not parsed:
            return [], {}
        dials = dict(_povs.dials_from_claims(parsed))
        win = _povs.winning_voice(parsed)
        entries = [{"voice": str(v),
                    "weight": float(parsed.get(v, 0.0) or 0.0),
                    "note": str(parsed_notes.get(v, "") or ""),
                    "winning": bool(v == win)}
                   for v in _povs.VOICES]
        return entries, dials
    except Exception:  # noqa: BLE001 — claims are evidence, never a dependency
        return [], {}


def build_frontier_envelope(kind: str, producer: str, decision: RouteDecision,
                            answer: str, evidence_refs: Optional[List[str]] = None,
                            limitations: Optional[str] = None,
                            claims: Optional[Dict[str, Any]] = None,
                            notes: Optional[Dict[str, Any]] = None,
                            consult_kind: str = "") -> Dict[str, Any]:
    """Provenance envelope for frontier outputs entering as TOOL RESULTS
    (never rewrites the user message). kind: consultation|
    verification. Never raises.

    Thin adapter (plan §3.4): ONE call to features/envelope/unified.py. Every
    key this lane already published — kind, producer, route_id, task_id,
    answer, evidence_refs, limitations, ts — maps 1:1 onto the assimilation
    template, so consumers keep reading the same fields; schema/lane/verdict/
    revised are additive. The lane extras carry what the four voices said
    (pov_claims + the dials the winner emerged from), populated by the shared
    povs parsers. There is NO fallback dict: an envelope that cannot be built
    is {} — visible as "no envelope" upstream — rather than a hand-rolled
    second shape that hides the failure.
    """
    try:
        from .features.envelope import unified as _uenv

        pov_claims, dials = _frontier_pov_claims(answer, claims, notes)
        extras: Dict[str, Any] = {
            "consult_kind": str(consult_kind or kind or ""),
            "pov_claims": pov_claims,
        }
        if dials:
            extras["dials"] = dials
        return _uenv.build_assimilation(
            lane="frontier",
            producer=producer,
            route_id=getattr(decision, "route_id", ""),
            task_id=getattr(decision, "task_id", ""),
            answer=answer,
            evidence_refs=evidence_refs or [],
            limitations=limitations or "",
            ts=time.time(),
            kind=kind,
            extras={"frontier": extras},
        )
    except Exception:  # noqa: BLE001
        return {}


def store_consult_result(route_id: str, envelope: Dict[str, Any]) -> None:
    try:
        with _LOCK:
            _CONSULT_RESULTS[route_id or ""] = envelope
            while len(_CONSULT_RESULTS) > _CONSULT_RESULTS_MAX:
                oldest = min(_CONSULT_RESULTS, key=lambda k: _CONSULT_RESULTS[k].get("ts", 0))
                _CONSULT_RESULTS.pop(oldest, None)
    except Exception:  # noqa: BLE001
        pass


def take_consult_result(route_id: str) -> Optional[Dict[str, Any]]:
    try:
        with _LOCK:
            return _CONSULT_RESULTS.pop(route_id or "", None)
    except Exception:  # noqa: BLE001
        return None


def _test_reset() -> None:
    """Tests-only: clear all task-scoped state (orchestrate + pending, and the
    consult-result envelopes that still live here until step 4)."""
    _orchestrate._test_reset()
    with _orchestrate._LOCK:
        _CONSULT_RESULTS.clear()

