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


try:  # M04-07FE (S5 step 5e): the EXECUTION hook body lives in harness/seam_llm_execution.py
    from ..harness import seam_llm_execution as _seam_llm_execution
except ImportError:  # orphan load (tests/test_gateway_ctx_contract)
    _seam_llm_execution = None


def on_llm_execution(*, request, next_call, **context) -> Any:
    """Delegating shim (M04-07FE S5 step 5e).

    The EXECUTION middleware body moved to pipeline/orchestrate.py::execution_body,
    entered through harness/seam_llm_execution.py::on_llm_execution. This name
    stays here because the plugin object attribute (`gate/registration.py:54
    on_llm_execution = orchestration.on_llm_execution`, registered on the
    `llm_execution` middleware) and the `_hub()` marker must still resolve.
    Orphan load (no package) degrades to the pass-through next_call(request).
    """
    if _seam_llm_execution is None:
        try:
            return next_call(request)
        except Exception:  # noqa: BLE001
            return None
    return _seam_llm_execution.on_llm_execution(
        request=request, next_call=next_call, **context)


try:  # M04-07FE (S5 step 5e): the TERMINAL hook body lives in harness/seam_terminal_output.py
    from ..harness import seam_terminal_output as _seam_terminal_output
except ImportError:  # orphan load (tests/test_gateway_ctx_contract)
    _seam_terminal_output = None


def on_transform_terminal_output(*, command: str = "", output: Any = None,
                                 returncode: int = 0, task_id: str = "",
                                 env_type: str = "",
                                 **context) -> None:
    """Delegating shim (M04-07FE S5 step 5e).

    The TERMINAL hook body moved to pipeline/orchestrate.py::terminal_body,
    entered through harness/seam_terminal_output.py::on_transform_terminal_output.
    This name stays here because the plugin object attribute
    (`gate/registration.py:55 on_transform_terminal_output =
    orchestration.on_transform_terminal_output`, registered on the
    `transform_terminal_output` hook) must still resolve. Orphan load degrades
    to `None`.
    """
    if _seam_terminal_output is None:
        return None
    return _seam_terminal_output.on_transform_terminal_output(
        command=command, output=output, returncode=returncode,
        task_id=task_id, env_type=env_type, **context)
