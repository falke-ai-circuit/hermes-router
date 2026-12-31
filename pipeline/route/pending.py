"""Pending model swap — PRE decision -> llm_execution middleware handoff.

M04-07D (S5 step 3, ruling M04-07AR §a): 5 rows moved out of router_core.py —
_primary_model, _consult_no_frontier_config, stage_model_swap,
pending_model_swap, peek_pending_swap — with their state (§a.2):
_PENDING_SWAP_LOCK, _PENDING_SWAP, _SWAP_DONE, _SWAP_DONE_TTL,
_SWAP_DONE_MAX. router_core.py re-exports all of it (delegating shim).

Anchor chain reads go through the AnchorChain port (kernel/contracts/ports.py,
ruling §e): module global + setter, bound by gate/registration.py::
_wire_anchor_chain_port at load time. Unset reads None (fail-closed:
_consult_no_frontier_config() stays True, consults blocked).
"""
from __future__ import annotations

import copy
import logging
import threading
import time
from typing import Any, Dict, Optional, Tuple, TYPE_CHECKING

from ... import anchor_chain
from ...kernel.contracts import ports

if TYPE_CHECKING:  # annotation only — no import cycle
    from ..orchestrate import RouteDecision

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Pending decision from PRE for the llm_execution middleware of THIS call.
# ---------------------------------------------------------------------------
_PENDING_SWAP_LOCK = threading.Lock()
_PENDING_SWAP: Dict[str, Dict[str, Any]] = {}  # session_id -> swap record

# v3.2.0 one-consult-per-turn: (session_id, task_id) -> staged_at ts. TTL
# 10min reap on size (same discipline as _TASK_STATE).
_SWAP_DONE: Dict[Tuple[str, str], float] = {}
_SWAP_DONE_TTL = 600.0  # seconds
_SWAP_DONE_MAX = 128

# AnchorChain port (ruling §e) — unset reads None (fail-closed).
_ANCHOR_CHAIN: Optional[ports.AnchorChain] = None


def set_anchor_chain_port(port: Optional[ports.AnchorChain]) -> None:
    """Bind (or clear) the AnchorChain adapter — gate/registration.py::
    _wire_anchor_chain_port at register() time."""
    global _ANCHOR_CHAIN
    _ANCHOR_CHAIN = port


def _anchor_configured() -> bool:
    """True when an anchor chain is configured (AnchorChain port). Unset or
    raising reads False (no chain)."""
    port = _ANCHOR_CHAIN
    if port is None:
        return False
    try:
        return bool(port.configured())
    except Exception:  # noqa: BLE001
        return False


def reset_state() -> None:
    """Tests-only: clear the pending-swap state (called by
    pipeline.orchestrate._test_reset)."""
    with _PENDING_SWAP_LOCK:
        _PENDING_SWAP.clear()
        _SWAP_DONE.clear()


def _primary_model() -> Optional[str]:
    """The anchor chain's primary model id, or None (fail-closed).

    M04-07D (ruling §e): read through the AnchorChain port; unset port reads
    None."""
    port = _ANCHOR_CHAIN
    if port is None:
        return None
    try:
        return port.primary_model()
    except Exception:  # noqa: BLE001
        return None


def _consult_no_frontier_config() -> bool:
    """Rider 21 (FABLE-PIN) fail-closed: True when config carries NO
    frontier/consult entry (anchor_chain.primary unresolvable) — consults
    must NOT fire (no silent fallback to any hardcoded/default model).
    Never raises.
    """
    try:
        return _primary_model() is None
    except Exception:  # noqa: BLE001
        return True




# ---------------------------------------------------------------------------
# Pending swap (PRE decision -> llm_execution middleware handoff)
# ---------------------------------------------------------------------------


def stage_model_swap(session_id: str, decision: RouteDecision,
                     role: str = "primary",
                     model_override: Optional[Tuple[str, str]] = None,
                     claim_source: str = "",
                     payload: Any = None) -> Optional[Dict[str, Any]]:
    """Called by PRE after a COMPLEXITY decision: stage the per-call swap so
    the NEXT llm_execution middleware invocation (same session) performs the
    anchored call. Per-call, never persistent — the record is consumed once.

    R16-2c (rider 16): the record carries a bounded deep COPY of the staged
    request payload (`payload=`) so a POST delivery edge can recover an
    ORPHANED swap (staged at PRE but never consumed by any llm_execution
    pass of the turn — live: analyst A2 declared 'ask your higher self' ask,
    staged=True 17:47:22, zero anchor events, 0 banners 0 rows). The copy is
    dropped with the consume; capped by the 60s TTL. Never raises.

    R6 leg 1: model_override=(alias, model_id) builds the swap endpoint from
    the CONFIGURED primary's scheme/base/key with ONLY the model id swapped
    (one-off; config never written). Caps/pricing/ledger run on the resolved
    model id exactly as a normal consult.

    R7 (Goran 09-13): model override is USER-ONLY. When an override is
    provided and claim_source != "declared_user", the override is DROPPED
    (belt-and-braces: logged model_override_rejected, content-free) and the
    consult proceeds with the configured anchor primary endpoint.

    v3.2.0 one-consult-per-turn: when a swap for the SAME (session_id,
    task_id) was already staged within _SWAP_DONE_TTL, this is a re-fire of
    the same ask inside one multi-provider-call turn — no-op (the already-
    staged/consumed marker wins). Returns None on skip; a NEW ask (different
    task_id) stages fresh. Never raises."""
    from .. import orchestrate as _orch  # lazy: no import cycle
    try:
        # M53-37: the lane reads the SAME payload as the main model, platform
        # scaffolding included, and renders commentary on the harness instead
        # of the asked content (measured on the 82 historical denials: one
        # body enumerated turn_attestation_contract / reflex_1 / reflex_3 and
        # contained none of the asked material). Scrub it HERE, where the lane
        # is known and the payload is in hand — not in a pass that runs before
        # the lane is classified, and never on the main path, where those
        # blocks are load-bearing (the turn declaration contract among them).
        #
        # Log-only at landing: the payload is returned byte-identical and the
        # count says what WOULD have gone. Flip lane_payload.SCRUB_MODE to
        # "on" once the log rows prove it sees the right shapes live.
        try:
            from ..core import lane_payload as _lpm
            payload, _lp_n = _lpm.scrub_for_lane(
                payload, getattr(decision, "lane", ""), _lpm.SCRUB_MODE)
            if _lp_n:
                logger.info(
                    "lane_payload_scrubbed lane=%s rows=%d mode=%s",
                    str(getattr(decision, "lane", "") or ""), _lp_n,
                    _lpm.SCRUB_MODE)
        except Exception:  # noqa: BLE001 — the scrub must never break a swap
            pass
        key = (str(session_id or ""), str(decision.task_id or ""))
        now = time.time()
        with _PENDING_SWAP_LOCK:
            done_ts = _SWAP_DONE.get(key)
        if done_ts is not None and now - done_ts <= _SWAP_DONE_TTL:
            _orch._note_stage_refusal(key, "swap_already_staged")
            return None  # swap_already_staged — one consult per turn
        chain = anchor_chain.load_anchor_chain()
        ep = chain.endpoint_for(role)
        if ep is None:
            _orch._note_stage_refusal(key, "no_endpoint")
            return None
        # R7: model override is USER-ONLY — drop non-user overrides and
        # proceed with the config endpoint (logged, content-free).
        if model_override and claim_source != "declared_user":
            try:
                from ..core.telemetry import log_route as _log_route  # P1: core telemetry (import cycle broken)

                _log_route("PRE", event_detail="model_override_rejected",
                           source=str(claim_source or ""),
                           task_id=str(decision.task_id or ""),
                           session_id=str(session_id or ""))
            except Exception as _obs_exc:  # noqa: BLE001 — fail-loud, never dispatch-breaking (rider 19 item 1)
                _orch._obs_warn('model_override_rejected', _obs_exc)  # rider 19 item 1
            model_override = None
        # R6 leg 1: named-model override — same scheme/base/key, only the
        # model id changes (one-off; config never written).
        try:
            if model_override and isinstance(model_override, tuple) \
                    and len(model_override) == 2 and str(model_override[1]).strip():
                ep = anchor_chain.override_endpoint(ep, model_override[1])
        except Exception:  # noqa: BLE001 — override is best-effort
            pass
        # Rider 17 R16-1: a consult must run a REAL provider model id, never
        # the bare alias-like token the configured primary may itself be
        # ('nous://fable' -> provider 404 "Model 'fable' not found"). When
        # the lane catalog resolves the target to a CONCRETE id different
        # from the endpoint model, upgrade the endpoint in-memory (config is
        # never written). Aliases and explicit overrides are untouched.
        try:
            if not model_override:
                from ..orchestrate import LANE_UNCENSORED as _LU  # lazy: no cycle
                _lane_scope = ("uncensored"
                               if str(getattr(decision, "lane", "")) ==
                               _LU else "frontier")
                _tgt = (str(getattr(decision, "model_target", "") or "").strip()
                        or str(ep.model or "").strip())
                if _tgt:
                    _resolved = anchor_chain.resolve_model_alias(_tgt,
                                                                 _lane_scope)
                    if _resolved and str(_resolved[1]).strip() \
                            and str(_resolved[1]).strip() != str(ep.model or "").strip():
                        ep = anchor_chain.override_endpoint(ep, _resolved[1])
        except Exception:  # noqa: BLE001 — resolution is best-effort
            pass
        # Rider 21 (FABLE-PIN): a fable-family target fires ONLY on explicit
        # per-request specification (the user's own declared_user named-model
        # override naming fable). Any other path to a fable id — config
        # primary, alias/catalog resolution, staging defaults — is refused:
        # fail-CLOSED, no staging (no billed consult, no banner), logged
        # fable_target_not_explicit. The config frontier primary is used
        # verbatim, never deviated from.
        try:
            _final_model = str(getattr(ep, "model", "") or "").lower()
            if "fable" in _final_model:
                _named_fable = (
                    isinstance(model_override, tuple) and len(model_override) == 2
                    and "fable" in str(model_override[1] or "").lower()
                    and str(claim_source or "") == "declared_user")
                if not _named_fable:
                    try:
                        from ..core.telemetry import log_route as _log_route  # P1: core telemetry (import cycle broken)
                        _log_route("PRE", event_detail="fable_target_not_explicit",
                                   model=str(getattr(ep, "model", "")),
                                   reason=str(getattr(decision, "reason", "") or ""),
                                   task_id=str(getattr(decision, "task_id", "") or ""),
                                   session_id=str(session_id or ""))
                    except Exception as _obs_exc:  # noqa: BLE001 — fail-loud, never dispatch-breaking (rider 19 item 1)
                        _orch._obs_warn('fable_target_not_explicit', _obs_exc)
                    _orch._note_stage_refusal(key, "fable_target_not_explicit")
                    return None
        except Exception:  # noqa: BLE001 — the guard is fail-closed by intent
            pass
        rec = {
            "route_id": decision.route_id,
            "task_id": decision.task_id,
            "mode": decision.mode,
            # R34-19: the trigger that staged this consult rides the record so
            # the PRE pair event and the POST confirmation can name it
            # (complexity_orientation / risk_* / declared ...).
            "reason": str(getattr(decision, "reason", "") or ""),
            "orientation": bool(getattr(decision, "orientation", False)),
            "role": role,
            "endpoint": ep,
            "staged_at": now,
        }
        # R16-2c: bounded deep copy of the staged request payload for the
        # POST-edge orphan recovery. Fail-open — a copy failure stages the
        # swap WITHOUT the payload (recovery then fail-louds without retry).
        if payload is not None:
            try:
                rec["payload"] = copy.deepcopy(payload)
            except Exception:  # noqa: BLE001 — copy is best-effort
                rec["payload"] = None
        with _PENDING_SWAP_LOCK:
            _PENDING_SWAP[session_id or ""] = rec
            _SWAP_DONE[key] = now
            _orch._clear_stage_refusal(key)  # a staged swap is not a refusal
            # TTL reap + size cap (same discipline as _TASK_STATE).
            for k in [k for k, ts in _SWAP_DONE.items() if now - ts > _SWAP_DONE_TTL]:
                _SWAP_DONE.pop(k, None)
            while len(_SWAP_DONE) > _SWAP_DONE_MAX:
                oldest = min(_SWAP_DONE, key=lambda k: _SWAP_DONE[k])
                _SWAP_DONE.pop(oldest, None)
        return rec
    except Exception:  # noqa: BLE001
        try:
            _orch._note_stage_refusal((str(session_id or ""),
                                 str(getattr(decision, "task_id", "") or "")),
                                "stage_error")
        except Exception:  # noqa: BLE001
            pass
        return None


def pending_model_swap(session_id: str) -> Optional[Dict[str, Any]]:
    """Consume the staged swap for this session (None when none staged).
    Consumed exactly once — the record is popped on read. Never raises."""
    from .. import orchestrate as _orch  # lazy: no import cycle
    try:
        with _PENDING_SWAP_LOCK:
            rec = _PENDING_SWAP.pop(session_id or "", None)
        if rec is None:
            return None
        if time.time() - rec.get("staged_at", 0) > 60.0:
            return None  # stale staged decision — drop
        return rec
    except Exception:  # noqa: BLE001
        return None


def peek_pending_swap(session_id: str) -> Optional[Dict[str, Any]]:
    """Non-destructive read (status tooling/tests). Never raises."""
    from .. import orchestrate as _orch  # lazy: no import cycle
    try:
        with _PENDING_SWAP_LOCK:
            rec = _PENDING_SWAP.get(session_id or "")
        return dict(rec) if rec else None
    except Exception:  # noqa: BLE001
        return None
