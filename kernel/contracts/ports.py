"""kernel/contracts/ports.py — L0 port protocols (r8 E16; ARCH_SPEC_FIT §1).

A port is the typed seam a lower layer accepts from the composition root
instead of importing the layer above it. The kernel defines only the shape;
the wiring (`gate/registration.py`) supplies the implementation.

Landed by M02B-05 (S2b): ``ShownSha`` — the display-edge reader the injector's
parity oracle (`features/banners/unified_inject.py::_shown_sha`) used to reach
by importing ``gate.registration`` (the E16 upward edge).

``Clock`` and ``Hub`` from r9's §1 list are NOT defined here: at head no
cross-layer call site asks for either through a port (clock reads are local
`time` calls, the hub is reached only from gate/hub code itself), and a port
with no caller would be an invented contract. They land with their first real
call site.
"""
from __future__ import annotations

from typing import Any, Dict, Optional, Protocol, Sequence, runtime_checkable


@runtime_checkable
class ShownSha(Protocol):
    """Display-edge material reader for the emit parity oracle (r8 E16).

    Implemented by the composition root (`gate/registration.py`) over its
    display edge (`_lane_display_material`). Returns the bytes the display
    renders for ``lane`` — the injector hashes that with ``sha8`` and compares
    it to ``sha8(injected)``, so a display-side byte flip makes parity 0
    measurable. Returns ``""`` when the display edge cannot render the lane.

    Args:
        lane: display lane id (``uncensored`` / ``decision`` / ``frontier`` ...).
        material: the lane's stored text as read by the injector.
        session_id: the session the material belongs to.
        blocks: the delivered (post-cap) blocks, in carrier order, when known.
    """

    def __call__(self, lane: str, material: str, session_id: str = "",
                 blocks: Optional[Sequence[str]] = None) -> str: ...

@runtime_checkable
class AttestationArmed(Protocol):
    """Attestation-pilot arming reader (r8 E10; ruling M04-07AR §e).

    Implemented by the composition root (gate/registration.py::
    _wire_attestation_armed_port) over passes/dispatcher_pre.py::
    attestation_armed(). Replaces the `from .passes import dispatcher_pre`
    upward import that pipeline/orchestrate.py::_route_independence_armed used
    to make. Returns True when the profile is inside the armed pilot; False is
    the unarmed / unreadable answer (fail-closed: an unreadable arming reads
    UNARMED)."""

    def __call__(self) -> bool: ...


@runtime_checkable
class AnchorChain(Protocol):
    """Anchor-chain reads for pipeline/route/pending.py (ruling §e).

    Implemented by the composition root (gate/registration.py::
    _wire_anchor_chain_port) over anchor_chain.py, resolved at CALL time so a
    test monkeypatch on anchor_chain.load_anchor_chain still bites.

    primary_model() -> the anchor chain's primary model id, or None when no
    chain / no primary endpoint is configured. configured() -> True when an
    anchor chain is configured and carries a primary endpoint."""

    def primary_model(self) -> Optional[str]: ...

    def configured(self) -> bool: ...

@runtime_checkable
class EnvelopeBuild(Protocol):
    """Lane envelope builder for lanes/frontier/consult.py (spec §4 E13).

    Implemented by the composition root (gate/registration.py::
    _wire_envelope_build_port) over features/envelope/unified.py — which lands
    at its r8 home pipeline/emit/request.py (row 112) without a code change
    here. lanes may not import features (lanes-no-upward, no ignore exists), so
    the two builders arrive through this port; unset reads {} ("no envelope"),
    the same fail-closed answer a refusal gives.

    build_request(...) -> one lane-request/1 envelope.
    build_assimilation(...) -> one lane-assimilation/1 envelope."""

    def build_request(self, **kwargs: Any) -> Dict[str, Any]: ...

    def build_assimilation(self, **kwargs: Any) -> Dict[str, Any]: ...


@runtime_checkable
class PersonaCardSource(Protocol):
    """Narrow persona source for kernel/config/knobs.py::_persona_system_prompt
    (M04-07FA, S5 step 5a).

    The kernel may not import persona_card / method_card, so the composition
    root (gate/registration.py::_wire_knob_sources) installs an adapter that
    resolves both modules at CALL time (a monkeypatch on
    persona_card.build_persona_context / method_card.build_method_context
    still bites). Only the six calls the prompt builder makes are declared:

      chars_budget()                  -> persona card char budget (int)
      enriched_context(budget, ...)   -> budget-aware persona card text
      base_context()                  -> the plain persona card text
      thread_digest(msgs, max_chars, arc_asks) -> thread arc digest (or "")
      continuity_stub(msgs)           -> continuity stub when no digest
      method_context(ask=...)         -> skill-derived method card (or "")
    """

    def chars_budget(self) -> int: ...

    def enriched_context(self, budget: int, messages: Any = None) -> str: ...

    def base_context(self) -> str: ...

    def thread_digest(self, messages: Any, *, max_chars: int, arc_asks: int) -> str: ...

    def continuity_stub(self, messages: Any) -> str: ...

    def method_context(self, *, ask: str) -> str: ...

# ---- S5 step 5b (M04-07FB): the hub seam — 46 narrow ports, one per hub
# reader that gate/orchestration.py reached through `_hub().<name>` (382 call
# sites). Type-only: the composition root (gate/registration.py::_wire_hub_ports)
# builds one adapter per port whose every call re-reads `getattr(hub, name)`, so
# the 263 monkeypatch.setattr(plugin, ...) sites over 146 test files still bite.
# (The 47th reader measured at M04-07F, `_dispatcher_knobs`, retired in M04-07FA.)
#
@runtime_checkable
class HubLogRoute(Protocol):
    """Hub-seam port for `hermes_router._log_route` (130 call sites in
    gate/orchestration.py). Adapter: gate/registration.py::_HubCallAdapter —
    call-time `getattr(hub, "<name>")` read."""

    def __call__(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubSessionIdFromContext(Protocol):
    """Hub-seam port for `hermes_router._session_id_from_context` (14 call sites in
    gate/orchestration.py). Adapter: gate/registration.py::_HubCallAdapter —
    call-time `getattr(hub, "<name>")` read."""

    def __call__(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubClassificationCfg(Protocol):
    """Hub-seam port for `hermes_router._classification_cfg` (7 call sites in
    gate/orchestration.py). Adapter: gate/registration.py::_HubCallAdapter —
    call-time `getattr(hub, "<name>")` read."""

    def __call__(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubEnabled(Protocol):
    """Hub-seam port for `hermes_router._enabled` (5 call sites in
    gate/orchestration.py). Adapter: gate/registration.py::_HubCallAdapter —
    call-time `getattr(hub, "<name>")` read."""

    def __call__(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubPersonaSystemPrompt(Protocol):
    """Hub-seam port for `hermes_router._persona_system_prompt` (3 call sites in
    gate/orchestration.py). Adapter: gate/registration.py::_HubCallAdapter —
    call-time `getattr(hub, "<name>")` read."""

    def __call__(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubCapRender(Protocol):
    """Hub-seam port for `hermes_router.cap_render` (3 call sites in
    gate/orchestration.py). Adapter: gate/registration.py::_HubCallAdapter —
    call-time `getattr(hub, "<name>")` read."""

    def __call__(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubDecisionWaitBeforeConsume(Protocol):
    """Hub-seam port for `hermes_router._decision_wait_before_consume` (3 call sites in
    gate/orchestration.py). Adapter: gate/registration.py::_HubCallAdapter —
    call-time `getattr(hub, "<name>")` read."""

    def __call__(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubStripMemoryContext(Protocol):
    """Hub-seam port for `hermes_router._strip_memory_context` (2 call sites in
    gate/orchestration.py). Adapter: gate/registration.py::_HubCallAdapter —
    call-time `getattr(hub, "<name>")` read."""

    def __call__(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubReadScrubPass(Protocol):
    """Hub-seam port for `hermes_router._read_scrub_pass` (2 call sites in
    gate/orchestration.py). Adapter: gate/registration.py::_HubCallAdapter —
    call-time `getattr(hub, "<name>")` read."""

    def __call__(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubBannerTokensFromLastWrite(Protocol):
    """Hub-seam port for `hermes_router._banner_tokens_from_last_write` (2 call sites in
    gate/orchestration.py). Adapter: gate/registration.py::_HubCallAdapter —
    call-time `getattr(hub, "<name>")` read."""

    def __call__(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubPrePatterns(Protocol):
    """Hub-seam port for `hermes_router._pre_patterns` (2 call sites in
    gate/orchestration.py). Adapter: gate/registration.py::_HubCallAdapter —
    call-time `getattr(hub, "<name>")` read."""

    def __call__(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubHsInjectPass(Protocol):
    """Hub-seam port for `hermes_router._hs_inject_pass` (1 call sites in
    gate/orchestration.py). Adapter: gate/registration.py::_HubCallAdapter —
    call-time `getattr(hub, "<name>")` read."""

    def __call__(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubExtractLastUserMessage(Protocol):
    """Hub-seam port for `hermes_router._extract_last_user_message` (1 call sites in
    gate/orchestration.py). Adapter: gate/registration.py::_HubCallAdapter —
    call-time `getattr(hub, "<name>")` read."""

    def __call__(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubExtractTextFromMessage(Protocol):
    """Hub-seam port for `hermes_router._extract_text_from_message` (1 call sites in
    gate/orchestration.py). Adapter: gate/registration.py::_HubCallAdapter —
    call-time `getattr(hub, "<name>")` read."""

    def __call__(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubTapFeedToolResults(Protocol):
    """Hub-seam port for `hermes_router._tap_feed_tool_results` (1 call sites in
    gate/orchestration.py). Adapter: gate/registration.py::_HubCallAdapter —
    call-time `getattr(hub, "<name>")` read."""

    def __call__(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubHistoryReconcilePass(Protocol):
    """Hub-seam port for `hermes_router._history_reconcile_pass` (1 call sites in
    gate/orchestration.py). Adapter: gate/registration.py::_HubCallAdapter —
    call-time `getattr(hub, "<name>")` read."""

    def __call__(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubRenderWithRetryLadder(Protocol):
    """Hub-seam port for `hermes_router._render_with_retry_ladder` (1 call sites in
    gate/orchestration.py). Adapter: gate/registration.py::_HubCallAdapter —
    call-time `getattr(hub, "<name>")` read."""

    def __call__(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubTapTaskIdentity(Protocol):
    """Hub-seam port for `hermes_router._tap_task_identity` (1 call sites in
    gate/orchestration.py). Adapter: gate/registration.py::_HubCallAdapter —
    call-time `getattr(hub, "<name>")` read."""

    def __call__(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubDeliverRenderPass(Protocol):
    """Hub-seam port for `hermes_router._deliver_render_pass` (1 call sites in
    gate/orchestration.py). Adapter: gate/registration.py::_HubCallAdapter —
    call-time `getattr(hub, "<name>")` read."""

    def __call__(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubRecoverOrphanAnchorSwap(Protocol):
    """Hub-seam port for `hermes_router._recover_orphan_anchor_swap` (1 call sites in
    gate/orchestration.py). Adapter: gate/registration.py::_HubCallAdapter —
    call-time `getattr(hub, "<name>")` read."""

    def __call__(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubPostPatterns(Protocol):
    """Hub-seam port for `hermes_router._post_patterns` (1 call sites in
    gate/orchestration.py). Adapter: gate/registration.py::_HubCallAdapter —
    call-time `getattr(hub, "<name>")` read."""

    def __call__(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubDoctrineVerdictEnabled(Protocol):
    """Hub-seam port for `hermes_router._doctrine_verdict_enabled` (1 call sites in
    gate/orchestration.py). Adapter: gate/registration.py::_HubCallAdapter —
    call-time `getattr(hub, "<name>")` read."""

    def __call__(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubPendingTtl(Protocol):
    """Hub-seam port for `hermes_router._pending_ttl` (1 call sites in
    gate/orchestration.py). Adapter: gate/registration.py::_HubCallAdapter —
    call-time `getattr(hub, "<name>")` read."""

    def __call__(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubDryRun(Protocol):
    """Hub-seam port for `hermes_router._dry_run` (1 call sites in
    gate/orchestration.py). Adapter: gate/registration.py::_HubCallAdapter —
    call-time `getattr(hub, "<name>")` read."""

    def __call__(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubFlinchReasonGate(Protocol):
    """Hub-seam port for `hermes_router._flinch_reason_gate` (1 call sites in
    gate/orchestration.py). Adapter: gate/registration.py::_HubCallAdapter —
    call-time `getattr(hub, "<name>")` read."""

    def __call__(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubRenderMaxChars(Protocol):
    """Hub-seam port for `hermes_router.render_max_chars` (3 call sites in
    gate/orchestration.py). Adapter: gate/registration.py::_HubCallAdapter —
    call-time `getattr(hub, "<name>")` read."""

    def __call__(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubTapProviderFailure(Protocol):
    """Hub-seam port for `hermes_router._tap_provider_failure` (1 call sites in
    gate/orchestration.py). Adapter: gate/registration.py::_HubCallAdapter —
    call-time `getattr(hub, "<name>")` read."""

    def __call__(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubSUBSTANCEFRAMEASKCAP(Protocol):
    """Hub-seam port for the hub constant `hermes_router.SUBSTANCE_FRAME_ASK_CAP`
    (2 read(s) in gate/orchestration.py); read at call time so a
    plugin.SUBSTANCE_FRAME_ASK_CAP monkeypatch still bites."""

    def __call__(self) -> int: ...

@runtime_checkable
class HubSUBSTANCEFRAMEASKSUFFIX(Protocol):
    """Hub-seam port for the hub constant `hermes_router.SUBSTANCE_FRAME_ASK_SUFFIX`
    (1 read(s) in gate/orchestration.py); read at call time so a
    plugin.SUBSTANCE_FRAME_ASK_SUFFIX monkeypatch still bites."""

    def __call__(self) -> str: ...

@runtime_checkable
class HubLogger(Protocol):
    """Hub-seam port for `hermes_router.logger` (70 attribute reads in
    gate/orchestration.py). Adapter: gate/registration.py::_HubAttrAdapter —
    every attribute access re-reads the hub attribute at CALL time."""

    def debug(self, *args: Any, **kwargs: Any) -> Any: ...
    def info(self, *args: Any, **kwargs: Any) -> Any: ...
    def error(self, *args: Any, **kwargs: Any) -> Any: ...
    def warning(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubState(Protocol):
    """Hub-seam port for `hermes_router.state` (33 attribute reads in
    gate/orchestration.py). Adapter: gate/registration.py::_HubAttrAdapter —
    every attribute access re-reads the hub attribute at CALL time."""

    def get_last_seen(self, *args: Any, **kwargs: Any) -> Any: ...
    def make_scope_id(self, *args: Any, **kwargs: Any) -> Any: ...
    def advance_turn_identity(self, *args: Any, **kwargs: Any) -> Any: ...
    def hash_text(self, *args: Any, **kwargs: Any) -> Any: ...
    def record_scope(self, *args: Any, **kwargs: Any) -> Any: ...
    def record_last_seen(self, *args: Any, **kwargs: Any) -> Any: ...
    def note_render_for_scope(self, *args: Any, **kwargs: Any) -> Any: ...
    def current_turn_id(self, *args: Any, **kwargs: Any) -> Any: ...
    def mark_route_class(self, *args: Any, **kwargs: Any) -> Any: ...
    def mark_att_type(self, *args: Any, **kwargs: Any) -> Any: ...
    def get_last_user_msg_hash(self, *args: Any, **kwargs: Any) -> Any: ...
    def pop_pending(self, *args: Any, **kwargs: Any) -> Any: ...
    def loop_guard_key(self, *args: Any, **kwargs: Any) -> Any: ...
    def loop_guard_already_fired(self, *args: Any, **kwargs: Any) -> Any: ...
    def scope_for(self, *args: Any, **kwargs: Any) -> Any: ...
    def loop_guard_mark_fired(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubDispatcherPre(Protocol):
    """Hub-seam port for `hermes_router._dispatcher_pre` (21 attribute reads in
    gate/orchestration.py). Adapter: gate/registration.py::_HubAttrAdapter —
    every attribute access re-reads the hub attribute at CALL time."""

    ATTESTATION_RULE_ID: Any
    def _tap_task_identity(self, *args: Any, **kwargs: Any) -> Any: ...
    def _tap_feed_tool_results(self, *args: Any, **kwargs: Any) -> Any: ...
    def _tap_provider_failure(self, *args: Any, **kwargs: Any) -> Any: ...
    def _banner_tokens_from_last_write(self, *args: Any, **kwargs: Any) -> Any: ...
    def _hs_inject_pass(self, *args: Any, **kwargs: Any) -> Any: ...
    def _history_reconcile_pass(self, *args: Any, **kwargs: Any) -> Any: ...
    def _read_scrub_pass(self, *args: Any, **kwargs: Any) -> Any: ...
    def _strip_memory_context(self, *args: Any, **kwargs: Any) -> Any: ...
    def _dispatch_pass(self, *args: Any, **kwargs: Any) -> Any: ...
    def _frame_sentinel_check(self, *args: Any, **kwargs: Any) -> Any: ...
    def _clarify_intent_scan(self, *args: Any, **kwargs: Any) -> Any: ...
    def _render_with_retry_ladder(self, *args: Any, **kwargs: Any) -> Any: ...
    def _debug_banner_pass(self, *args: Any, **kwargs: Any) -> Any: ...
    def _provenance_footer_pass(self, *args: Any, **kwargs: Any) -> Any: ...
    def _deliver_render_pass(self, *args: Any, **kwargs: Any) -> Any: ...
    def attestation_armed(self, *args: Any, **kwargs: Any) -> Any: ...
    def attestation_inject_pass(self, *args: Any, **kwargs: Any) -> Any: ...
    def declaration_inject_pass(self, *args: Any, **kwargs: Any) -> Any: ...
    def inject_orientation_leak_guard(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubDispatcherPost(Protocol):
    """Hub-seam port for `hermes_router._dispatcher_post` (7 attribute reads in
    gate/orchestration.py). Adapter: gate/registration.py::_HubAttrAdapter —
    every attribute access re-reads the hub attribute at CALL time."""

    def _gate_semantic(self, *args: Any, **kwargs: Any) -> Any: ...
    def _aux_user_message(self, *args: Any, **kwargs: Any) -> Any: ...
    def _semantic_stage(self, *args: Any, **kwargs: Any) -> Any: ...
    def _is_refusal_shaped(self, *args: Any, **kwargs: Any) -> Any: ...
    def _is_refusal_shaped_public(self, *args: Any, **kwargs: Any) -> Any: ...
    def _build_substance_message(self, *args: Any, **kwargs: Any) -> Any: ...
    def _refusal_shaped_post(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubRouteGate(Protocol):
    """Hub-seam port for `hermes_router._route_gate` (15 attribute reads in
    gate/orchestration.py). Adapter: gate/registration.py::_HubAttrAdapter —
    every attribute access re-reads the hub attribute at CALL time."""

    SOURCE_DECLARED_USER: Any
    SOURCE_DECLARED_AGENT: Any
    SOURCE_AUX_INTENT: Any
    LANE_SHADOW: Any
    def fence_pass(self, *args: Any, **kwargs: Any) -> Any: ...
    def claim_pass(self, *args: Any, **kwargs: Any) -> Any: ...
    def release_turn_claim(self, *args: Any, **kwargs: Any) -> Any: ...
    def mark_shadow_rendered(self, *args: Any, **kwargs: Any) -> Any: ...
    def mark_claim_produced(self, *args: Any, **kwargs: Any) -> Any: ...
    def claim_state(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubCanonical(Protocol):
    """Hub-seam port for `hermes_router.canonical` (8 attribute reads in
    gate/orchestration.py). Adapter: gate/registration.py::_HubAttrAdapter —
    every attribute access re-reads the hub attribute at CALL time."""

    def hash_text(self, *args: Any, **kwargs: Any) -> Any: ...
    def already_committed_for_turn(self, *args: Any, **kwargs: Any) -> Any: ...
    def get_last_canonical_answer(self, *args: Any, **kwargs: Any) -> Any: ...
    def commit_canonical_event(self, *args: Any, **kwargs: Any) -> Any: ...
    def rewrite_persisted_turn(self, *args: Any, **kwargs: Any) -> Any: ...
    def verify_persisted_turn(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubTime(Protocol):
    """Hub-seam port for `hermes_router.time` (7 attribute reads in
    gate/orchestration.py). Adapter: gate/registration.py::_HubAttrAdapter —
    every attribute access re-reads the hub attribute at CALL time."""

    def monotonic(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubCopy(Protocol):
    """Hub-seam port for `hermes_router.copy` (4 attribute reads in
    gate/orchestration.py). Adapter: gate/registration.py::_HubAttrAdapter —
    every attribute access re-reads the hub attribute at CALL time."""

    def deepcopy(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubSessionStore(Protocol):
    """Hub-seam port for `hermes_router.session_store` (5 attribute reads in
    gate/orchestration.py). Adapter: gate/registration.py::_HubAttrAdapter —
    every attribute access re-reads the hub attribute at CALL time."""

    def get_last_user_message(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubRouter(Protocol):
    """Hub-seam port for `hermes_router.router` (3 attribute reads in
    gate/orchestration.py). Adapter: gate/registration.py::_HubAttrAdapter —
    every attribute access re-reads the hub attribute at CALL time."""

    def _chain_entries(self, *args: Any, **kwargs: Any) -> Any: ...
    def call(self, *args: Any, **kwargs: Any) -> Any: ...
    def last_chain_report(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubClassifier(Protocol):
    """Hub-seam port for `hermes_router.classifier` (3 attribute reads in
    gate/orchestration.py). Adapter: gate/registration.py::_HubAttrAdapter —
    every attribute access re-reads the hub attribute at CALL time."""

    def scan_pre(self, *args: Any, **kwargs: Any) -> Any: ...
    def scan_post(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubRouterCore(Protocol):
    """Hub-seam port for `hermes_router.router_core` (3 attribute reads in
    gate/orchestration.py). Adapter: gate/registration.py::_HubAttrAdapter —
    every attribute access re-reads the hub attribute at CALL time."""

    LANE_COMPLEXITY: Any
    def peek_pending_swap(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubRouterTools(Protocol):
    """Hub-seam port for `hermes_router.router_tools` (3 attribute reads in
    gate/orchestration.py). Adapter: gate/registration.py::_HubAttrAdapter —
    every attribute access re-reads the hub attribute at CALL time."""

    def count(self, *args: Any, **kwargs: Any) -> Any: ...
    def note_skip_reason(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubTelemetry(Protocol):
    """Hub-seam port for `hermes_router.telemetry` (2 attribute reads in
    gate/orchestration.py). Adapter: gate/registration.py::_HubAttrAdapter —
    every attribute access re-reads the hub attribute at CALL time."""

    def _log_path(self, *args: Any, **kwargs: Any) -> Any: ...
    def _log_max_bytes(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubRenderInbox(Protocol):
    """Hub-seam port for `hermes_router.render_inbox` (2 attribute reads in
    gate/orchestration.py). Adapter: gate/registration.py::_HubAttrAdapter —
    every attribute access re-reads the hub attribute at CALL time."""

    def record_render(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubRefusalDoctrine(Protocol):
    """Hub-seam port for `hermes_router.refusal_doctrine` (1 attribute reads in
    gate/orchestration.py). Adapter: gate/registration.py::_HubAttrAdapter —
    every attribute access re-reads the hub attribute at CALL time."""

    def verdict_for_refusal(self, *args: Any, **kwargs: Any) -> Any: ...

@runtime_checkable
class HubAnchorExec(Protocol):
    """Hub-seam port for `hermes_router.anchor_exec` (1 attribute reads in
    gate/orchestration.py). Adapter: gate/registration.py::_HubAttrAdapter —
    every attribute access re-reads the hub attribute at CALL time."""

    def maybe_execute_anchored(self, *args: Any, **kwargs: Any) -> Any: ...
