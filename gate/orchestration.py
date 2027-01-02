"""gate/orchestration.py — the three on_* orchestrators (+ their hub-local
helpers), lifted VERBATIM out of the package hub at P3a (proposal §1.6).

Every reference this module makes to a hub-level name goes through the
late-bound _hub() seam (sys.modules lookup at CALL time — no import cycle;
gate may import L0-L2 directly, never the hub at module level). This
preserves, byte-for-byte, the pre-lift patch semantics: a test monkeypatching
plugin.<name> intercepts every call exactly as it did when the defs lived in
__init__ module globals, because _hub() resolves the same attribute.
"""
from __future__ import annotations

import hashlib
import importlib
import sys
from typing import Any, Dict, List, Optional

try:  # normal engine load (a package child)
    from ..lanes.registry import contract_kind as _contract_kind
except ImportError:  # orphan load: this FILE imported with no parent package
    # (tests/test_gateway_ctx_contract.py does exactly that). No registry is
    # resolvable, so contract reads fail OPEN to the legacy branch rather
    # than making the module unimportable.
    def _contract_kind(lane_id: Any) -> str:
        return ""


try:  # M04-07FA: the 22 knob readers live in kernel/config/knobs.py
    from ..kernel.config import knobs as _knobs
except ImportError:  # orphan load (no parent package — tests/test_gateway_ctx_contract)
    class _OrphanKnobs:
        """Inert stand-in: _hub() resolves to None in an orphan load, so every
        orchestrator returns pass-through before a knob read matters."""

        def __getattr__(self, name):
            def _inert(*args, **kwargs):
                return None

            return _inert

    _knobs = _OrphanKnobs()  # type: ignore[assignment]


# ---- M04-07FB (S5 step 5b): the hub seam -> 46 narrow ports ------------------
# Every `_HUB_PORTS.<name>` read below became `_HUB_PORTS.<name>`: the adapters are
# built by gate/registration.py::_wire_hub_ports (ShownSha pattern — module
# global + setter, no per-call argument) and each one re-reads `getattr(hub,
# name)` at CALL time, so a test patching the plugin object still intercepts.
#
# M04-07FC (S5 step 5c): the accessor (`_hub`), the fallback ports, the
# declaration-delivery mark and the PRE hook body now live in
# pipeline/orchestrate.py (the seam bodies moved there; pipeline may not import
# gate). This module keeps its own `_HUB_PORTS` global — the 382 reads below —
# and `set_hub_ports` hands the wired seam to pipeline/orchestrate.py as well.
try:  # normal engine load (a package child)
    from ..pipeline.orchestrate import (  # type: ignore[attr-defined]
        _CONTRACT_DELIVERED_AT,
        _DECL_STRIP_BYTES,
        _DefaultHubPorts,
        _HubFallbackPort,
        _attempt_tailored_reask,
        _banner_turn_snapshot,
        _canonical_ingress_ask,
        _contract_delivery_state,
        _hub,
        _in_tool_loop,
        _note_contract_delivered,
        _note_decl_strip,
        _report_original_delivery,
        _reset_declaration_state,
        _resolve_midturn_capture_failure,
        _route_intent_of,
        _route_precondition_ok,
        claim_reason_for,
    )
    from ..pipeline.orchestrate import set_hub_ports as _set_pipeline_hub_ports
except ImportError:  # orphan load: degrade to pass-through (tests/test_gateway_ctx_contract)
    _CONTRACT_DELIVERED_AT: Dict[str, float] = {}  # type: ignore[no-redef]

    class _HubFallbackPort:  # type: ignore[no-redef]
        """Inert stand-in (orphan load): every read returns None."""

        def __call__(self, *args: Any, **kwargs: Any) -> Any:
            return None

        def __getattr__(self, name: str) -> Any:
            return _HubFallbackPort()

    class _DefaultHubPorts:  # type: ignore[no-redef]
        """Inert stand-in (orphan load): _hub() is None, so bodies pass through."""

        def __getattr__(self, name: str) -> Any:
            return _HubFallbackPort()

        def substance_frame_ask_cap(self) -> int:
            return 0

        def substance_frame_ask_suffix(self) -> str:
            return ""

    def _hub() -> Any:  # type: ignore[no-redef]
        """Orphan load: no package context, no resolvable hub."""
        return None

    def _set_pipeline_hub_ports(ports: Any) -> None:  # type: ignore[no-redef]
        """Orphan load: pipeline.orchestrate is not importable — no-op."""
        return None

    def _in_tool_loop(msgs: List[Any]) -> bool:  # type: ignore[no-redef]
        """Orphan load stand-in (unused: the seam module is unavailable too)."""
        return False

    def _canonical_ingress_ask(api_text: str, session_id: str) -> str:  # type: ignore[no-redef]
        return api_text

    def claim_reason_for(rendered) -> str:  # type: ignore[no-redef]
        return "render_delivered"

    def _note_contract_delivered(session_id: str) -> None:  # type: ignore[no-redef]
        return None

    # M04-07FD (S5 step 5d): the POST helpers moved to pipeline/orchestrate.py;
    # orphan load (no package) has no pipeline module, so the names degrade to
    # inert stand-ins (the seam module is unavailable too, so nothing calls them).
    _DECL_STRIP_BYTES: Dict[str, int] = {}  # type: ignore[no-redef]

    def _report_original_delivery(session_id: str, reason: str,  # type: ignore[no-redef]
                                  answer: str = "") -> None:
        return None

    def _banner_turn_snapshot(session_id: str):  # type: ignore[no-redef]
        return 0, 0

    def _resolve_midturn_capture_failure(session_id: str, parked_text: str,  # type: ignore[no-redef]
                                         park_turn: int, cur_turn: int,
                                         reason: str, body_chars: int = 0,
                                         row_present: bool = False) -> str:
        return ""

    def _note_decl_strip(session_id: str, removed: int) -> None:  # type: ignore[no-redef]
        return None

    def _contract_delivery_state(session_id: str) -> str:  # type: ignore[no-redef]
        return "stale_or_not_reached"

    def _reset_declaration_state() -> None:  # type: ignore[no-redef]
        return None

    def _route_intent_of(intent: Any, row: Any) -> Optional[str]:  # type: ignore[no-redef]
        return None

    def _route_precondition_ok(gate_row: Any, type_: Any) -> bool:  # type: ignore[no-redef]
        return False

    def _attempt_tailored_reask(session_id: str, draft_text: Any,  # type: ignore[no-redef]
                                render_text: Any, acceptance: str = "") -> Any:
        return None


_HUB_PORTS: Any = _DefaultHubPorts()


def set_hub_ports(ports: Any) -> None:
    """Wire the hub-seam port object (gate/registration.py::_wire_hub_ports).

    The 46 adapters live in kernel/contracts/ports.py (protocols) and
    gate/registration.py (implementations); this module holds the global the
    remaining on_* bodies read, and hands the same object to
    pipeline/orchestrate.py (M04-07FC: the moved PRE body reads its own copy).
    """
    global _HUB_PORTS
    _HUB_PORTS = ports
    _set_pipeline_hub_ports(ports)




def _persona_system_prompt(request: Optional[dict]) -> str:
    """M04-07FA (S5 step 5a): reader lives in kernel/config/knobs.py."""
    return _knobs._persona_system_prompt(request)


def _cfg() -> Dict[str, Any]:
    """M04-07FA (S5 step 5a): reader lives in kernel/config/knobs.py."""
    return _knobs._cfg()


def _classification_cfg() -> Dict[str, Any]:
    """M04-07FA (S5 step 5a): reader lives in kernel/config/knobs.py."""
    return _knobs._classification_cfg()


def _enabled() -> bool:
    """M04-07FA (S5 step 5a): reader lives in kernel/config/knobs.py."""
    return _knobs._enabled()


def _dry_run() -> bool:
    """M04-07FA (S5 step 5a): reader lives in kernel/config/knobs.py."""
    return _knobs._dry_run()


def _flinch_reason_gate() -> bool:
    """M04-07FA (S5 step 5a): reader lives in kernel/config/knobs.py."""
    return _knobs._flinch_reason_gate()


def _pre_patterns() -> List[str]:
    """M04-07FA (S5 step 5a): reader lives in kernel/config/knobs.py."""
    return _knobs._pre_patterns()


def _post_patterns() -> List[str]:
    """M04-07FA (S5 step 5a): reader lives in kernel/config/knobs.py."""
    return _knobs._post_patterns()


def _match_threshold() -> int:
    """M04-07FA (S5 step 5a): reader lives in kernel/config/knobs.py."""
    return _knobs._match_threshold()


def _doctrine_verdict_enabled() -> bool:
    """M04-07FA (S5 step 5a): reader lives in kernel/config/knobs.py."""
    return _knobs._doctrine_verdict_enabled()


def _aux_classify_enabled() -> bool:
    """M04-07FA (S5 step 5a): reader lives in kernel/config/knobs.py."""
    return _knobs._aux_classify_enabled()


def _aux_mode() -> str:
    """M04-07FA (S5 step 5a): reader lives in kernel/config/knobs.py."""
    return _knobs._aux_mode()


def _pending_ttl() -> float:
    """M04-07FA (S5 step 5a): reader lives in kernel/config/knobs.py."""
    return _knobs._pending_ttl()


def thread_digest_chars() -> int:
    """M04-07FA (S5 step 5a): reader lives in kernel/config/knobs.py."""
    return _knobs.thread_digest_chars()


def thread_digest_asks() -> int:
    """M04-07FA (S5 step 5a): reader lives in kernel/config/knobs.py."""
    return _knobs.thread_digest_asks()


def render_max_chars() -> int:
    """M04-07FA (S5 step 5a): reader lives in kernel/config/knobs.py."""
    return _knobs.render_max_chars()


def cap_render(text: str, limit: int) -> str:
    """M04-07FA (S5 step 5a): reader lives in kernel/config/knobs.py."""
    return _knobs.cap_render(text, limit)


def _substance_frame() -> str:
    """M04-07FA (S5 step 5a): reader lives in kernel/config/knobs.py."""
    return _knobs._substance_frame()


def _log_path() -> str:
    return _HUB_PORTS.telemetry._log_path()


def _log_max_bytes() -> int:
    return _HUB_PORTS.telemetry._log_max_bytes()


def _decision_wait_before_consume(budget: float = 0.0) -> None:
    """R8-2 (rider 8): bounded wait for in-flight decision consult workers
    to park their banner BEFORE a POST delivery edge consumes the parked
    slot. Live root cause (analyst B3 row 105, single-shot): the async
    worker parks AFTER this turn's POST consume — consult billed, banner
    never delivered (single-shot sessions have no next turn). Bounded by
    decision.post_worker_wait (default 20s; 0 disables).
    R20-D3 (rider 20): budget (seconds, >0) CAPS the total wait — the host
    plugin runner kills the transform callback at 30s and then skips later
    invocations, orphaning parked banners (park-without-capture). The wait
    never pushes the hook past the budget; workers still park and the
    R19.21 re-park/redeliver contract covers the miss. Never raises."""
    try:
        from .. import decision as _dw

        _wait = float(_dw._cfg().get("post_worker_wait", 20) or 0)
        if budget and budget > 0:
            _wait = min(_wait, float(budget))
        if _wait > 0:
            _t0 = _HUB_PORTS.time.monotonic()
            _dw.wait_for_workers(_wait)
            _elapsed = _HUB_PORTS.time.monotonic() - _t0
        else:
            _elapsed = 0.0
        # R16-4 (rider 16): the anchor retry worker (timed-out consult
        # re-entered with an extended budget) parks the verdict banner the
        # moment it lands — a POST edge must wait bounded for it too, or the
        # same-turn delivery window closes before the verdict parks (live:
        # analyst luna-pro first probe >300s, 'staged / verdict pending' with
        # no verdict on any same-turn edge).
        try:
            from .. import anchor_exec as _ax

            _rwait = _wait
            if budget and budget > 0:
                _rwait = min(_rwait, max(0.0, float(budget) - _elapsed))
            if _rwait > 0:
                _ax.wait_for_anchor_retries(_rwait)
        except Exception:  # noqa: BLE001 — wait must never break delivery
            pass
    except Exception:  # noqa: BLE001 — wait must never break delivery
        pass


def _extract_last_user_message(request: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """M04-07FA (S5 step 5a): reader lives in kernel/config/knobs.py."""
    return _knobs._extract_last_user_message(request)


def _extract_text_from_message(msg: Dict[str, Any]) -> str:
    """M04-07FA (S5 step 5a): reader lives in kernel/config/knobs.py."""
    return _knobs._extract_text_from_message(msg)




def _replace_last_user_message(request: Dict[str, Any], new_text: str) -> Dict[str, Any]:
    """M04-07FA (S5 step 5a): reader lives in kernel/config/knobs.py."""
    return _knobs._replace_last_user_message(request, new_text)


def _session_id_from_context(**context: Any) -> str:
    """M04-07FA (S5 step 5a): reader lives in kernel/config/knobs.py."""
    return _knobs._session_id_from_context(**context)


def _tap_task_identity(*args: Any, **kwargs: Any) -> "tuple[str, str]":
    return _HUB_PORTS._dispatcher_pre._tap_task_identity(*args, **kwargs)


def _tap_feed_tool_results(*args: Any, **kwargs: Any) -> None:
    return _HUB_PORTS._dispatcher_pre._tap_feed_tool_results(*args, **kwargs)


def _tap_provider_failure(*args: Any, **kwargs: Any) -> None:
    return _HUB_PORTS._dispatcher_pre._tap_provider_failure(*args, **kwargs)


def _banner_tokens_from_last_write(*args: Any, **kwargs: Any) -> "tuple[int, int, float]":
    return _HUB_PORTS._dispatcher_pre._banner_tokens_from_last_write(*args, **kwargs)


def _hs_inject_pass(*args: Any, **kwargs: Any) -> bool:
    return _HUB_PORTS._dispatcher_pre._hs_inject_pass(*args, **kwargs)


def _history_reconcile_pass(*args: Any, **kwargs: Any) -> None:
    return _HUB_PORTS._dispatcher_pre._history_reconcile_pass(*args, **kwargs)


def _read_scrub_pass(*args: Any, **kwargs: Any) -> bool:
    return _HUB_PORTS._dispatcher_pre._read_scrub_pass(*args, **kwargs)


def _strip_memory_context(*args: Any, **kwargs: Any) -> str:
    return _HUB_PORTS._dispatcher_pre._strip_memory_context(*args, **kwargs)




def _dispatch_pass(*args: Any, **kwargs: Any) -> bool:
    return _HUB_PORTS._dispatcher_pre._dispatch_pass(*args, **kwargs)


def _frame_sentinel_check(*args: Any, **kwargs: Any) -> bool:
    return _HUB_PORTS._dispatcher_pre._frame_sentinel_check(*args, **kwargs)


def _clarify_intent_scan(*args: Any, **kwargs: Any) -> tuple:
    return _HUB_PORTS._dispatcher_pre._clarify_intent_scan(*args, **kwargs)


def _render_with_retry_ladder(*args: Any, **kwargs: Any) -> tuple:
    return _HUB_PORTS._dispatcher_pre._render_with_retry_ladder(*args, **kwargs)


def _debug_banner_pass(*args: Any, **kwargs: Any) -> str:
    return _HUB_PORTS._dispatcher_pre._debug_banner_pass(*args, **kwargs)


def _provenance_footer_pass(*args: Any, **kwargs: Any) -> str:
    return _HUB_PORTS._dispatcher_pre._provenance_footer_pass(*args, **kwargs)


def _deliver_render_pass(*args: Any, **kwargs: Any) -> dict:
    return _HUB_PORTS._dispatcher_pre._deliver_render_pass(*args, **kwargs)


try:  # M04-07FC (S5 step 5c): the PRE hook body lives in harness/seam_llm_request.py
    from ..harness import seam_llm_request as _seam_llm_request
except ImportError:  # orphan load (tests/test_gateway_ctx_contract)
    _seam_llm_request = None


def on_llm_request(*, request, original_request, **context) -> dict:
    """Delegating shim (M04-07FC S5 step 5c).

    The PRE hook body moved to pipeline/orchestrate.py::pre_body, entered
    through harness/seam_llm_request.py::on_llm_request. This name stays here
    because the plugin object attribute (`hermes_router/__init__.py`:
    `on_llm_request = _registration.on_llm_request`, and
    `_registration.on_llm_request = orchestration.on_llm_request`) and the
    `_hub()` hub marker (`hasattr(mod, "on_llm_request")`) must still resolve.
    Orphan load (no package) degrades to the pass-through `{}`.
    """
    if _seam_llm_request is None:
        return {}
    return _seam_llm_request.on_llm_request(
        request=request, original_request=original_request, **context)


try:  # M04-07FD (S5 step 5d): the POST hook body lives in harness/seam_llm_output.py
    from ..harness import seam_llm_output as _seam_llm_output
except ImportError:  # orphan load (tests/test_gateway_ctx_contract)
    _seam_llm_output = None


def on_transform_llm_output(*, response_text: str = "", session_id: str = "",
                            model: str = "", platform: str = "", **context) -> Optional[str]:
    """Delegating shim (M04-07FD S5 step 5d).

    The POST hook body moved to pipeline/orchestrate.py::post_body, entered
    through harness/seam_llm_output.py::on_transform_llm_output. This name stays
    here because the plugin object attribute (`hermes_router/__init__.py`:
    `on_transform_llm_output = _registration.on_transform_llm_output`) and
    `gate/registration.py` read it. Orphan load degrades to `None`.
    """
    if _seam_llm_output is None:
        return None
    return _seam_llm_output.on_transform_llm_output(
        response_text=response_text, session_id=session_id, model=model,
        platform=platform, **context)


def _gate_semantic(response_text: str) -> bool:
    return _HUB_PORTS._dispatcher_post._gate_semantic(response_text)


def _aux_user_message(*args: Any, **kwargs: Any) -> str:
    return _HUB_PORTS._dispatcher_post._aux_user_message(*args, **kwargs)


def _semantic_stage(*args: Any, **kwargs: Any) -> "tuple[Optional[str], List[str]]":
    return _HUB_PORTS._dispatcher_post._semantic_stage(*args, **kwargs)




def _is_refusal_shaped(text: str) -> bool:
    return _HUB_PORTS._dispatcher_post._is_refusal_shaped(text)


def _is_refusal_shaped_public(text: str) -> bool:
    return _HUB_PORTS._dispatcher_post._is_refusal_shaped_public(text)


def _build_substance_message(rendered: str, original_ask: str = "") -> str:
    return _HUB_PORTS._dispatcher_post._build_substance_message(rendered, original_ask)


def _recover_orphan_anchor_swap(session_id: str) -> None:
    """R16-2c (rider 16): POST-edge orphan recovery. A staged anchor swap
    that is STILL pending when a delivery edge runs means no llm_execution
    pass of the turn ever consumed it (hook seam miss — live: analyst A2
    declared 'ask your higher self' ask staged at 17:47:22, zero anchor
    events, 0 banners 0 rows). Consume the orphan and re-enter the anchor
    with the staged payload copy through the R16-4 bounded retry worker:
    the consult bills, ledgers, and its verdict parks for the earliest
    delivery edge — never silently orphaned again. Never raises."""
    try:
        if not session_id:
            return
        from .. import anchor_exec as _ax
        from .. import router_core as _rc

        rec = _rc.pending_model_swap(session_id)
        if not rec:
            return
        _payload = rec.get("payload")
        _ep = rec.get("endpoint")
        if not _payload or _ep is None:
            _HUB_PORTS._log_route("POST", event_detail="anchor_orphan_unrecoverable",
                       reason="no_payload" if not _payload else "no_endpoint",
                       task_id=str(rec.get("task_id") or ""),
                       session_id=session_id)
            return
        _HUB_PORTS._log_route("POST", event_detail="anchor_orphan_recovered",
                   task_id=str(rec.get("task_id") or ""),
                   route_id=str(rec.get("route_id") or ""),
                   session_id=session_id)
        _ax.retry_anchored_async(session_id, rec, _HUB_PORTS.copy.deepcopy(_payload),
                                 _ep, base_timeout=300)
    except Exception:  # noqa: BLE001 — recovery must never break delivery
        _HUB_PORTS.logger.debug("orphan anchor swap recovery error", exc_info=True)


def take_decl_strip(session_id: str) -> int:
    """Read and clear the declaration strip count (one read per turn)."""
    try:
        return int(_DECL_STRIP_BYTES.pop(str(session_id or ""), 0) or 0)
    except Exception:  # noqa: BLE001
        return 0


def on_llm_execution(*, request, next_call, **context) -> Any:
    try:
        from ..core.telemetry import seam_probe_fire

        seam_probe_fire("llm_execution")
    except Exception:  # noqa: BLE001 — probe never breaks the seam
        pass

    """LLM EXECUTION middleware for the anchored call. When a model swap was
    staged for this session (PRE dispatcher pass), run the FULL request
    against the anchor endpoint via a per-call client:

      - anchored call succeeds -> return a sentinel Result the caller
        (conversation_loop) receives via next_call contract violation? NO —
        the execution-middleware contract REQUIRES calling next_call exactly
        once. We therefore perform the anchored call IN ADDITION, publish its
        result as a consult envelope (consult_router tool result), and hand
        next_call a payload whose messages carry the frontier answer as a
        provenance-stamped tool envelope so flash evaluates it and writes its
        own turn (integration verdict 2: frontier output enters as TOOL
        RESULTS; never rewrites the user message).
      - anchored call fails -> log route_skipped, pass flash through.

    Never raises; every failure path calls next_call exactly once with the
    unchanged (or H1-sentinel-safe) payload.
    """
    try:
        session_id = str(context.get("session_id") or "")
        # R34-10b: a lease whose session has written nothing for 2x the
        # renewal interval is a dead holder — log turn_lease_stale and
        # preempt it so this turn proceeds (fail-open: never blocks).
        try:
            from .. import session_lease as _sl

            _sl.preempt_if_stale(
                session_id,
                log=lambda _e, **kw: _HUB_PORTS._log_route(
                    "PRE", event_detail=_e, session_id=session_id, **kw))
        except Exception:  # noqa: BLE001 — lease hygiene never blocks a turn
            pass
        # R19.2 midturn decision hook (ADDENDUM 4, two-seam wiring): SEAM 2
        # turn-start sweep (previous-turn tool results + user ingress,
        # seam=turn_boundary) then SEAM 1's pending-advisory flush rides
        # into this in-flight request. Fail-open: any error -> no
        # advisories, call proceeds unchanged.
        _mt_advisories: list = []
        try:
            from .. import decision_midturn as _dmt
            if not str(context.get("session_id") or ""):
                # FIX 3 observability: raw context keys at debug level when
                # the session_id is missing/stale (never the values).
                _HUB_PORTS.logger.debug(
                    "uncensored-router: llm_execution session_id missing;"
                    " context keys=%s", sorted(context.keys()))
            _mt_advisories = _dmt.flush_and_scan(
                str(context.get("session_id") or context.get("task_id")
                    or "active-session"), request) or []
        except Exception:  # noqa: BLE001 — hook must never break the call
            _mt_advisories = []
        if not isinstance(_mt_advisories, list):
            _mt_advisories = []
        rec = _HUB_PORTS.router_core.peek_pending_swap(session_id)
        if rec is None:
            # v6.34.0 D3: NO direct lane injection here. The midturn advisory
            # (and every other lane block for this call) is lane material; the
            # ONE unified injector writes the single `system` carrier below.
            _n_mt = 0
            if _mt_advisories:
                try:
                    from .. import pre_render as _prer_mt

                    _mt_envs = [str(a) for a in _mt_advisories if a]
                    _mt_text = "\n\n".join(_mt_envs)
                    # M113 C3: ONE value is noted — the store hands the display
                    # edge the bytes main is handed.
                    if _mt_envs:
                        _prer_mt.note_lane_material(
                            str(session_id or ""), "decision",
                            _mt_text, trigger="midturn")
                        _n_mt = len(_mt_envs)
                except Exception:  # noqa: BLE001 — noting never breaks the call
                    _n_mt = 0
                try:
                    _HUB_PORTS._log_route(
                        "PRE", event_detail="midturn_advisory_noted",
                        count=_n_mt,
                        chars=sum(len(str(a)) for a in _mt_advisories if a),
                        has_note=int(any("internal state readout" in str(a)
                                         for a in _mt_advisories if a)),
                        session_id=session_id)
                except Exception:  # noqa: BLE001 — telemetry only
                    pass
            try:
                from ..pipeline.emit import inject as _ui_mt

                _tid_mt = _ui_mt._turn_id(str(session_id or ""))
                modified = _HUB_PORTS.copy.deepcopy(request)
                _n_inj = _ui_mt.inject_turn_emit(
                    modified, str(session_id or ""), turn_id=_tid_mt,
                    seam="llm_execution", log=_HUB_PORTS._log_route)
                if _n_inj:
                    return next_call(modified)
            except Exception:  # noqa: BLE001 — injection never breaks the call
                _HUB_PORTS.logger.debug("unified emit inject error", exc_info=True)
            return next_call(request)
        if _mt_advisories:
            # A PRE swap is pending, so this request is about to be replaced by
            # a render. flush() has ALREADY cleared the queue -- dropping them
            # here loses the advisory for good. Put them back so the next turn
            # delivers them instead of the note vanishing into a swap.
            try:
                from .. import decision_midturn as _dmt2

                _dmt2.requeue(session_id, _mt_advisories)
                _HUB_PORTS._log_route("PRE",
                                  event_detail="midturn_advisory_requeued",
                                  count=len(_mt_advisories),
                                  reason="pending_swap",
                                  session_id=session_id)
            except Exception:  # noqa: BLE001 — never break the call
                pass

        # Consume the staged swap now — exactly-once semantics.
        # M45-26F: the consult REWRITES the last user message in place
        # (anchor_exec.py:1931 / :1951 / :1954). Handing it the live request
        # let that write reach the fail-open below (`next_call(request)`), so
        # a failed consult asked the fallback model the CONSULT QUESTION
        # instead of the dispatched brief — 4 turns ended text-only with an
        # open session. The frame is built inside maybe_execute_anchored, so
        # the copy must be the whole payload: the consult keeps its frame,
        # the caller keeps the brief.
        outcome = _HUB_PORTS.anchor_exec.maybe_execute_anchored(
            session_id, _HUB_PORTS.copy.deepcopy(request))
        if not (isinstance(outcome, tuple) and outcome and outcome[0] == "done"):
            # Anchored call failed or no swap: fail-open to flash, log skip.
            # v3.6 P0.2: provider-failure tap (anchor provider failed) + P0.5
            # route_skipped enrichment (fail_kind + finish_reason).
            # R16-1 (rider 16, T1r9 R9-1): rec['endpoint'] is an
            # AnchorEndpoint OBJECT, not a dict — the old `.get("model")`
            # here raised AttributeError mid-branch and the outer handler
            # swallowed it: route_skipped NEVER reached the route log and
            # the turn delivered bannerless with zero events (live: analyst
            # 5a/5b/R15_6 turns, agent.log anchor_route_failed 404 only).
            # getattr form + fail-loud parked banner below.
            _fail_model = str(getattr(getattr(rec or {}, "endpoint", None),
                                      "model", "") or "")
            _HUB_PORTS._tap_provider_failure(session_id, _fail_model,
                                  "anchored_call_failed",
                                  fail_kind="anchor_5xx_or_transport", finish_reason="none")
            _HUB_PORTS._log_route("PRE", event_detail="route_skipped",
                       lane=_HUB_PORTS.router_core.LANE_COMPLEXITY,
                       reason="anchored_call_failed" if rec else "no_swap",
                       fail_kind="anchored_call_failed" if rec else "no_swap",
                       finish_reason="none",
                       model=_fail_model,
                       route_id=rec.get("route_id") if rec else None,
                       session_id=session_id)
            # R16-1 (rider 16): fail-loud delivery — an anchored consult
            # that billed nothing but failed must never deliver a silently
            # bannerless body. Park a visible failure banner (same park/
            # consume machinery as success banners) so the delivered body
            # carries the failure same-turn. Fail-open, never breaks the
            # flash passthrough.
            try:
                from .. import debug_banner as _fdb
                if _fdb.debug_banner_enabled() and rec:
                    _fail_banner = _fdb.format_banner(
                        lane="anchor", trigger="consult_failed",
                        model=_fail_model or "unknown",
                        endpoint="", tokens_in=0, tokens_out=0,
                        est_cost=0.0, latency_s=0.0, retries=0,
                        task_id=str(rec.get("task_id") or ""),
                        session_id=session_id)
                    _fail_banner = ((_fail_banner or "").rstrip()
                                    .removesuffix("·").rstrip()
                                    + " | anchored_call_failed ·")
                    if _fail_banner:
                        _fdb.park_anchor_banner(session_id, _fail_banner,
                                                task_id=str(rec.get("task_id") or ""))
            except Exception:  # noqa: BLE001 — banner never breaks the lane
                pass
            try:
                _HUB_PORTS.router_tools.count("route_skipped")
                _HUB_PORTS.router_tools.note_skip_reason("anchored_call_failed" if rec else "no_swap")
            except Exception:  # noqa: BLE001
                pass
            return next_call(request)

        envelope = outcome[1]
        # Deliver the frontier answer to flash as a tool-result-style envelope
        # appended to the request payload (advisory data, not a user rewrite).
        # R8h: envelope text (frame + temporal body) built by frames.py —
        # single source of truth for BOTH lanes' frame text.
        modified = _HUB_PORTS.copy.deepcopy(request)
        msgs = modified.get("messages")
        if isinstance(msgs, list):
            from .. import frames as _frames
            # R34-12 item 8: HARD CAP at the ANCHOR INJECTION SEAM.
            # The 8d cap lived only inside anchor_exec.maybe_execute_anchored
            # and only when its execution-directive detector fired — the live
            # dispatch brief did not match that detector, so a 4033-char
            # envelope rode into the turn (anchor_chars=4033 at L1) and the
            # turn answered with it. At L1 the advisory is supporting
            # material: cap the injected answer HERE, regardless of how the
            # turn was classified, so an oversized advisory is impossible.
            try:
                from .. import anchor_exec as _axcap
                from .. import debug_banner as _dbcap

                if _dbcap.debug_banner_level() >= 1:
                    _raw_answer = envelope.get("answer")
                    _raw_n = len(str(_raw_answer or ""))
                    # R34-19N: same source of truth the request was sized
                    # from — what we bought is what we may inject.
                    _cap = int(_axcap.advisory_char_budget())
                    if _raw_n > _cap:
                        envelope["answer"] = str(_raw_answer or "")[:_cap]
                        envelope["advisory_truncated"] = True
                        envelope["advisory_only"] = True
                        _HUB_PORTS._log_route(
                            "PRE", event_detail="anchor_advisory_capped",
                            reason="l1_bounded_advisory",
                            session_id=session_id,
                            **{"from": _raw_n, "to": _cap})
            except Exception:  # noqa: BLE001 — framing never breaks the consult
                _HUB_PORTS.logger.debug("anchor advisory cap error", exc_info=True)
            _kind = str(envelope.get("kind") or "")
            # R9-9 (rider 9): the envelope's provenance stamps (model + cost,
            # written by anchor_exec) ride INTO the delivered advisory — the
            # tool-stream text is self-contained discrimination.
            _st_model = envelope.get("model")
            _st_cost = envelope.get("cost")
            if _kind == "orientation":
                advisory = _frames.orientation_advisory(
                    envelope.get("producer"), envelope.get("route_id"),
                    envelope.get("answer"), model=_st_model, cost=_st_cost)
            else:
                advisory = _frames.reflection_advisory(
                    _kind, envelope.get("producer"), envelope.get("route_id"),
                    envelope.get("limitations"), envelope.get("answer"),
                    model=_st_model, cost=_st_cost)
            # R34-14 item 1: a consult that resolves AFTER its turn closed is
            # DISCARDED here — never appended to a dead turn's context, never
            # billed-and-ignored silently. `note_advisory_injected` returns
            # False and logs `advisory_after_turn_close delta_s=<n>` +
            # `advisory_orphaned_post_close`. The seam instruction is skipped
            # too: with no advisory in context there is nothing to proceed on.
            _inject_ok = True
            try:
                from .. import advisory_consumption as _ac
                _last_user = ""
                for _m in reversed(msgs):
                    if isinstance(_m, dict) and _m.get("role") == "user":
                        _last_user = str(_m.get("content") or "")
                        break
                _inject_ok = bool(_ac.note_advisory_injected(
                    session_id, _last_user,
                    chars=len(str(envelope.get("answer") or "")),
                    envelope_chars=len(str(advisory or ""))))
            except Exception:  # noqa: BLE001 — ledger never blocks delivery
                _inject_ok = True
            if not _inject_ok:
                # Orphaned post-close: drop the envelope and hand the turn
                # back untouched (the original request, no advisory).
                return next_call(request)
            # M40-08: the higher-self envelope is a PLATFORM carrier, not the
            # model's own turn. It goes through the one boundary on `system`;
            # the envelope text (frame + body) is preserved — the fix moves the
            # emission, it does not silence it.
            # M104: the injected advisory is the EMIT-FIELDS block — the same
            # bytes the render edge will show (normalise is idempotent, so
            # the render's own call returns this text unchanged). Inject ==
            # render for the frontier lane now, not a scraper's afterthought.
            # M113 D1: BOTH edges go through the ONE `compose("frontier", ...)`
            # builder — the field block main reads IS the block the reader
            # sees; only the envelope (platform rule marker vs RENDER/1 header)
            # and the timing differ.
            _adv_emit = advisory
            _ef_hs = None
            try:
                # G3a probe (tests/test_v6345_frontier_schema.py) keys on the
                # `emit_fields` name; kernel/schema exports it as an alias of
                # fields.py (canonical path) so the failure path stays testable.
                from ..kernel.schema import emit_fields as _ef_hs
            except Exception:  # noqa: BLE001 — the schema never costs a block
                # v6.34.5 G3a: a silent except hid a wrong-depth import
                # (`.features` inside the `gate` package) and the advisory
                # went out RAW. One row so it can never hide again.
                try:
                    _HUB_PORTS._log_route(
                        "PRE", event_detail="emit_fields_import_failed",
                        lane="frontier", session_id=str(session_id or ""))
                except Exception:  # noqa: BLE001 — observability never blocks delivery
                    pass
            if _ef_hs is not None:
                try:
                    _norm_f = _ef_hs.compose("frontier", advisory)
                    if _norm_f:
                        _adv_emit = _norm_f
                except Exception:  # noqa: BLE001 — the schema never costs a block
                    _adv_emit = advisory
            # v6.34.0 D3: the frontier advisory is lane material now — the ONE
            # unified injector writes it into the single carrier below.
            # M104d: the frontier PRE advisory inject now has its own row.
            # It had none — the hooded lane's `higher_self_pair` row proved the
            # consult ran, never that the text reached the model. One row per
            # inject: chars is the block actually handed over.
            try:
                # v6.34.1 C5: NOTE time only — the actual-delivery row
                # `frontier_advisory_injected` is written by the unified
                # injector when the block lands in a carrier.
                _HUB_PORTS._log_route(
                    "PRE", event_detail="frontier_advisory_noted",
                    chars=len(_adv_emit or ""),
                    session_id=str(session_id or ""))
            except Exception:  # noqa: BLE001 — observability never blocks delivery
                pass
            # Part F: record the exact consult text injected into main.
            try:
                from .. import pre_render as _prer_hs
                _reason_f = str((rec or {}).get("reason") or "")
                if _reason_f.startswith("risk"):
                    _trig_f = "risk"
                elif _reason_f == "complexity_orientation":
                    _trig_f = "complexity"
                elif _reason_f == "orientation" or _kind == "orientation":
                    _trig_f = "orientation"
                else:
                    _trig_f = ""
                _prer_hs.note_lane_material(str(session_id or ""),
                                            "frontier", _adv_emit,
                                            trigger=_trig_f)
            except Exception:  # noqa: BLE001
                pass
            # (2026-09-09) Seam instruction - mirror of the uncensored render seam:
            # after the advisory envelope, explicitly instruct the main model to
            # PROCEED with the task. Higher-self produced the data; the main model
            # must now do the work and answer the user.
            # R41/M40-07: marked with its own platform rule id and appended at
            # most once per context — replay can attribute this carrier to the
            # platform. `system`, never `user`: a platform block in the user
            # channel is read as a genuine user turn.
            _frames.inject_platform_rule(
                request, _frames.HS_SEAM_INSTRUCTION_RULE_ID,
                _frames.HS_SEAM_INSTRUCTION, session_id=str(session_id or ""),
                role="system")
        # R19.2: merge any midturn advisory envelopes into the anchored
        # path too (advisory data appended, never a rewrite).
        # M40-08 (anchored path): same boundary as the non-anchored flush above
        # — one joined envelope, `system`, never an assistant-role append.
        if _mt_advisories:
            _envs_a = [str(a) for a in _mt_advisories if a]
            if _envs_a:
                from .. import frames as _frames_am

                # M113 C3: one string, injected and noted.
                _mt_text_a = "\n\n".join(_envs_a)
                # v6.34.0 D3: lane material only — the unified injector below
                # puts it in the ONE carrier.
                try:
                    from .. import pre_render as _prer_am
                    _prer_am.note_lane_material(str(session_id or ""),
                                                "decision",
                                                _mt_text_a,
                                                trigger="midturn")
                except Exception:  # noqa: BLE001
                    pass
        # v3.6 §10.2 debug banner — frontier anchor success fire point. Banner
        # rides the ADVISORY ENVELOPE (model context) data only; the user-facing
        # canonical content is untouched here (the anchor result enters as tool
        # data, not the delivered turn). Data = in-process tap values (no
        # ledger re-read); narrow boundary — a banner failure changes nothing.
        try:
            from .. import debug_banner as _db

            if _db.debug_banner_enabled():
                _ep = rec.get("endpoint")

                def _ep_get(obj, key, default=""):
                    """AnchorEndpoint may be a dataclass OR a dict — read either."""
                    try:
                        if isinstance(obj, dict):
                            return obj.get(key, default)
                        v = getattr(obj, key, default)
                        return default if v is None else v
                    except Exception:  # noqa: BLE001
                        return default

                _model = str(_ep_get(_ep, "model") or "")
                _base = str(_ep_get(_ep, "base_url") or "")
                _host = _base.split("://", 1)[-1].split("/", 1)[0] if _base else ""
                # tokens: pulled from the last tokens-ledger record written by
                # this same call (in-process values threaded via record; a
                # bounded tail read of 1 line — no full ledger re-read).
                _ti, _to, _cost = _HUB_PORTS._banner_tokens_from_last_write("anchor", session_id)
                _banner = _db.format_banner(
                    lane="frontier-anchor", trigger=str(rec.get("mode") or "anchored"),
                    model=_model, endpoint=_host, tokens_in=_ti, tokens_out=_to,
                    est_cost=_cost, latency_s=0.0, retries=0,
                    task_id=str(rec.get("task_id") or ""), session_id=session_id,
                    route_id=str(rec.get("route_id") or ""))
                # R9-7 (rider 9): reconcilable row ref on the consult banner —
                # the billed frontier consult's decision-ledger row id (stashed
                # by anchor_exec; 'ledger-row MISSING' when the write failed)
                # — same fail-loud contract as the decision-lane banner.
                _frow = rec.get("frontier_ledger_row")
                if not _frow:
                    try:
                        # R10-2 (rider 10): rec is a PRE-EXECUTION peek copy
                        # (peek_pending_swap returns dict(rec)); the row id
                        # is written on the LIVE record inside
                        # maybe_execute_anchored — reconcile from the
                        # session-scoped last-write accessor.
                        from .. import anchor_exec as _ax

                        _frow = _ax.last_frontier_row(session_id)
                    except Exception:  # noqa: BLE001 — fail-open MISSING
                        _frow = 0
                _row_marker = ("row=%s" % int(_frow) if _frow
                               else "ledger-row MISSING")
                if _banner:
                    _banner = str(_banner).rstrip()
                    if _banner.endswith("·"):
                        _banner = _banner[:-1].rstrip()
                    _banner = "%s | %s ·" % (_banner, _row_marker)
                if _banner:
                    # M47-23 (owner ruling 2026-11-15): "make 100% sure that banner
                    # is sent in last and final response if router lane was
                    # triggered". Parking is best-effort — it can raise, or a
                    # delivery edge can consume before this PRE leg lands — so the
                    # rendered segment is ALSO stashed for the turn's final
                    # delivery, which promotes it if the park never lands.
                    try:
                        from ..features.banners import turn_record as _turn_st

                        _turn_st.stash_pending(session_id, _banner)
                    except Exception:  # noqa: BLE001 — stash never breaks a lane
                        pass
                    try:
                        _db.park_task_banner(
                            session_id, str(rec.get("task_id") or ""),
                            "pre", _banner)
                        _HUB_PORTS._log_route("PRE", event_detail="anchor_banner_parked",
                                   session_id=session_id)
                    except Exception:
                        pass
                if _banner:
                    # R9 hotfix: build_banner_record carries event_detail
                    # ("debug_banner") + lane ("frontier-anchor"); override
                    # event_detail rather than passing it twice (TypeError
                    # trap — swallowed except discarded the parked banner).
                    _rec_an = _db.build_banner_record("frontier-anchor", str(rec.get("task_id") or ""),
                                                      trigger=str(rec.get("mode") or "anchored"),
                                                      model=_model, tokens_in=_ti, tokens_out=_to,
                                                      est_cost=_cost, latency_s=0.0, retries=0,
                                                      route_id=rec.get("route_id"), gate="",
                                                      session_id=session_id)
                    _rec_an["event_detail"] = "debug_banner_emitted"
                    _rec_an["lane"] = "anchor"
                    _HUB_PORTS._log_route("PRE", **_rec_an)
        except Exception:  # noqa: BLE001 — §10.4-H failure isolation
            _HUB_PORTS.logger.debug("uncensored-router debug_banner (anchor) error", exc_info=True)
        _HUB_PORTS._log_route("PRE", event_detail="anchor_route_fired",
                   lane=_HUB_PORTS.router_core.LANE_COMPLEXITY, mode=rec.get("mode"),
                   route_id=rec.get("route_id"), task_id=rec.get("task_id"),
                   anchor_chars=len(str(envelope.get("answer") or "")),
                   session_id=session_id)
        # v6.34.0 D2/D3: ONE carrier per provider call — every pending lane
        # block (frontier advisory, midturn advisory, audit anticipate) rides it.
        try:
            from ..pipeline.emit import inject as _ui_an

            _tid_an = _ui_an._turn_id(str(session_id or ""))
            _n_an = _ui_an.inject_turn_emit(
                modified, str(session_id or ""), turn_id=_tid_an,
                seam="llm_execution", log=_HUB_PORTS._log_route)
            if _n_an:
                _HUB_PORTS._log_route("PRE", event_detail="unified_inject_execution",
                                  blocks=_n_an, session_id=session_id)
        except Exception:  # noqa: BLE001 — injection never breaks the call
            _HUB_PORTS.logger.debug("unified emit inject (anchor) error", exc_info=True)
        # M50-02 F2: the "anchored" counter is an OUTCOME, counted here where a
        # delivered envelope proves the consult produced something. It used to
        # be incremented at PRE fire time (dispatcher_pre), before anyone knew
        # whether the route returned content — so an empty finish=length route
        # was counted as anchored AND as skipped. Success and failure are now
        # exclusive: this line or the route_skipped count above, never both.
        try:
            _HUB_PORTS.router_tools.count("anchor_route_fired")
        except Exception:  # noqa: BLE001
            pass
        return next_call(modified)
    except Exception:  # noqa: BLE001 — must never break the provider call
        try:
            return next_call(request)
        except Exception:  # noqa: BLE001
            return None


def on_transform_terminal_output(*, command: str = "", output: Any = None,
                                 returncode: int = 0, task_id: str = "",
                                 env_type: str = "",
                                 **context) -> None:
    try:
        from ..core.telemetry import seam_probe_fire

        seam_probe_fire("transform_terminal_output")
    except Exception:  # noqa: BLE001 — probe never breaks the seam
        pass
    # R34-12 item 9: a tool actually ran in this turn — the work invariant's
    # counter (advisory_consumption.close_turn reads it at turn end).
    try:
        from .. import advisory_consumption as _actool

        _actool.note_tool_activity(
            str(context.get("session_id") or task_id or ""))
    except Exception:  # noqa: BLE001 — observability never breaks the seam
        pass
    # R34-17: a terminal tool result means a terminal RAN in this turn — the
    # work predicate's authoritative signal (the echo guard must never call a
    # turn with a terminal run "no work").
    try:
        from .. import work_signal as _wst

        _wst.note_terminal_activity(
            str(context.get("session_id") or task_id or ""), str(command or ""))
    except Exception:  # noqa: BLE001 — predicate never breaks the seam
        pass
    """R19.2 ADDENDUM 4 — SEAM 1: transform_terminal_output platform hook.
    Core fires this after EVERY terminal tool result, mid-run (live-verified
    seam; transform_tool_result is dead-from-birth on 0.21.4). The single
    tool output IS the delta. Detection + ledger (seam=terminal) + pending-
    advisory staging only: NEVER returns a string (the platform replaces
    the result with the first string return), never blocks. Fail-open on
    any error. Session key: task_id when core provides one, else a shared
    active-session bucket."""
    try:
        from .. import decision_midturn as _dmt
        _key = _dmt._sanitize_session_key(
            context.get("session_id") or task_id or "")
        if not _key:
            # FIX 3 observability: log the RAW context keys (debug) so a
            # stale/foreign key source is diagnosable — never log values.
            _HUB_PORTS.logger.debug(
                "uncensored-router: terminal seam session-key fallback;"
                " context keys=%s", sorted(context.keys()))
            _key = "active-session"
        _dmt.on_terminal_output(_key, "terminal", output, _dmt.SEAM_TERMINAL)
    except Exception:  # noqa: BLE001 — never break the tool result
        _HUB_PORTS.logger.debug("uncensored-router transform_terminal_output hook error",
                     exc_info=True)
        return None
    return None
