"""harness/wiring.py — the composition side of the plugin hub (M04-07G).

What the hub asks for at LOAD time, lifted out of gate/registration.py:
`register`, `hub_getattr`, the `_wire_*_port` composition-root adapters (and
their `_HubSeam` port object), the four `on_*` seam entries and the upward
module registry. None of it runs per delivery.

harness may not IMPORT api/gate/passes/features/lanes (contract
harness-no-upward, M04-07FE):

  * the six api modules and the gate `turn_close` hook arrive through
    `set_surfaces` — the composition root (`hermes_router/__init__.py`, E8)
    imports them and hands them in;
  * the nine upward modules the port adapters wire (`features.detection.*`,
    `features.banners.*`, `features.envelope.unified`, `lanes.frontier.consult`,
    `lanes.builtins`, `passes.dispatcher_pre`) arrive through `set_upward_ports`
    and are read with `upward(name)`;
  * the two legacy gate namespaces this module still has to touch
    (`gate.orchestration`'s `set_hub_ports` and the `__getattr__` export
    surface) are read out of sys.modules at CALL time — the `_hub()` seam
    pattern — and retire with the gate shims in M04-07H.

`hermes_router/__init__.py` drives the load: `set_surfaces`, `set_upward_ports`,
then `install_ports()` (idempotent; runs the seven port wirings once).
"""
from __future__ import annotations

import logging
import sys as _sys
from typing import Any, Dict

from ..kernel.contracts import ports as _ports
from ..pipeline import orchestrate as _orchestrate
from . import seam_llm_execution, seam_llm_request, seam_llm_output
from . import seam_terminal_output

# The hub logger is the PLUGIN ROOT module's logger — the registration warning
# rows keep the exact logger name they had pre-move.
_ROOT_NAME = __package__.rsplit(".", 1)[0]
logger = logging.getLogger(
    _sys.modules[_ROOT_NAME].__name__ if _ROOT_NAME in _sys.modules
    else _ROOT_NAME)

#: The four hook/middleware entries the hub registers (the seam modules' own
#: names — `on_transform_llm_output_guarded`, the guarded POST entry, lives in
#: harness/hooks.py).
on_llm_request = seam_llm_request.on_llm_request
on_llm_execution = seam_llm_execution.on_llm_execution
on_transform_terminal_output = seam_terminal_output.on_transform_terminal_output

#: E8 composition-root surfaces -- the six api modules are imported by
#: `hermes_router/__init__.py` (not by harness); the root hands the two that
#: `register()` calls plus the gate turn-close hook in through `set_surfaces`.
_SURFACES: Dict[str, Any] = {}

#: Upward module objects the port adapters and the delivery chain read. Filled
#: once by the composition root (`set_upward_ports`); `upward(name)` is the
#: only reader — harness never imports these modules.
_UPWARD: Dict[str, Any] = {}


def set_surfaces(**surfaces: Any) -> None:
    """Composition-root injection (E8): hand the wiring the api surfaces and
    the gate hooks it must NOT import itself.

    Called once from `hermes_router/__init__.py` with
    `commands=api.commands`, `router_tools=api.router_tools`,
    `turn_close=gate.turn_close`. The module objects are held here and read
    at CALL time by `register()`, so a monkeypatch on any of them still bites.
    """
    _SURFACES.update(surfaces)


def set_upward_ports(modules: Dict[str, Any]) -> None:
    """Composition-root injection: hand the wiring the upward module objects
    (features/lanes/passes) the port adapters and the delivery chain read.

    `modules` is keyed by the short name `upward()` is asked for
    (`declaration`, `attestation`, `domain_gate`, `turn_record`, `frame`,
    `unified`, `consult`, `builtins`, `dispatcher_pre`).
    """
    _UPWARD.update(modules)


def upward(name: str) -> Any:
    """The module object registered under `name` (see `set_upward_ports`).

    Raises KeyError when the composition root never ran — a missing injection,
    never a silent fallback import: harness may not import these modules.
    """
    try:
        return _UPWARD[name]
    except KeyError:
        raise KeyError(
            f"harness/wiring.py: upward module {name!r} was never injected — "
            "hermes_router/__init__.py::set_upward_ports is the composition "
            "root for it") from None


def _hooks():
    """harness/hooks.py, imported at CALL time (it imports this module at the
    end of its body, so a module-level import here would be a cycle)."""
    from . import hooks as _h
    return _h

def _hub_root() -> Any:
    """The package hub root module, resolved at CALL time (M04-07FB)."""
    import sys as _sys

    pkg = __package__ or __name__.rpartition(".")[0]
    return _sys.modules[pkg.rsplit(".", 1)[0]]

class _HubCallAdapter:
    """Call-time adapter over one hub CALLABLE reader (M04-07FB, ShownSha pattern).

    Re-reads `getattr(hub, attr)` on every call, so the 263
    monkeypatch.setattr(plugin, ...) sites in 146 test files still intercept it.
    """

    __slots__ = ("_attr",)

    def __init__(self, attr: str) -> None:
        self._attr = attr

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        return getattr(_hub_root(), self._attr)(*args, **kwargs)

class _HubAttrAdapter:
    """Call-time adapter over one hub ATTRIBUTE reader (module/object/logger)."""

    __slots__ = ("_attr",)

    def __init__(self, attr: str) -> None:
        self._attr = attr

    def __getattr__(self, name: str) -> Any:
        return getattr(getattr(_hub_root(), self._attr), name)

class _HubConstAdapter:
    """Call-time reader for a hub constant (an int/str cannot be a proxy)."""

    __slots__ = ("_attr",)

    def __init__(self, attr: str) -> None:
        self._attr = attr

    def __call__(self) -> Any:
        return getattr(_hub_root(), self._attr)

class _HubSeam:
    """The 46 hub-seam adapters wired into gate/orchestration.py (M04-07FB)."""

    _log_route: _ports.HubLogRoute
    _session_id_from_context: _ports.HubSessionIdFromContext
    _classification_cfg: _ports.HubClassificationCfg
    _enabled: _ports.HubEnabled
    _persona_system_prompt: _ports.HubPersonaSystemPrompt
    cap_render: _ports.HubCapRender
    _decision_wait_before_consume: _ports.HubDecisionWaitBeforeConsume
    _strip_memory_context: _ports.HubStripMemoryContext
    _read_scrub_pass: _ports.HubReadScrubPass
    _banner_tokens_from_last_write: _ports.HubBannerTokensFromLastWrite
    _pre_patterns: _ports.HubPrePatterns
    _hs_inject_pass: _ports.HubHsInjectPass
    _extract_last_user_message: _ports.HubExtractLastUserMessage
    _extract_text_from_message: _ports.HubExtractTextFromMessage
    _tap_feed_tool_results: _ports.HubTapFeedToolResults
    _history_reconcile_pass: _ports.HubHistoryReconcilePass
    _render_with_retry_ladder: _ports.HubRenderWithRetryLadder
    _tap_task_identity: _ports.HubTapTaskIdentity
    _deliver_render_pass: _ports.HubDeliverRenderPass
    _recover_orphan_anchor_swap: _ports.HubRecoverOrphanAnchorSwap
    _post_patterns: _ports.HubPostPatterns
    _doctrine_verdict_enabled: _ports.HubDoctrineVerdictEnabled
    _pending_ttl: _ports.HubPendingTtl
    _dry_run: _ports.HubDryRun
    _flinch_reason_gate: _ports.HubFlinchReasonGate
    render_max_chars: _ports.HubRenderMaxChars
    _tap_provider_failure: _ports.HubTapProviderFailure
    SUBSTANCE_FRAME_ASK_CAP: _ports.HubSUBSTANCEFRAMEASKCAP
    SUBSTANCE_FRAME_ASK_SUFFIX: _ports.HubSUBSTANCEFRAMEASKSUFFIX
    logger: _ports.HubLogger
    state: _ports.HubState
    _dispatcher_pre: _ports.HubDispatcherPre
    _dispatcher_post: _ports.HubDispatcherPost
    _route_gate: _ports.HubRouteGate
    canonical: _ports.HubCanonical
    time: _ports.HubTime
    copy: _ports.HubCopy
    session_store: _ports.HubSessionStore
    router: _ports.HubRouter
    classifier: _ports.HubClassifier
    router_core: _ports.HubRouterCore
    router_tools: _ports.HubRouterTools
    telemetry: _ports.HubTelemetry
    render_inbox: _ports.HubRenderInbox
    refusal_doctrine: _ports.HubRefusalDoctrine
    anchor_exec: _ports.HubAnchorExec

    def __init__(self) -> None:
        self._log_route = _HubCallAdapter("_log_route")
        self._session_id_from_context = _HubCallAdapter("_session_id_from_context")
        self._classification_cfg = _HubCallAdapter("_classification_cfg")
        self._enabled = _HubCallAdapter("_enabled")
        self._persona_system_prompt = _HubCallAdapter("_persona_system_prompt")
        self.cap_render = _HubCallAdapter("cap_render")
        self._decision_wait_before_consume = _HubCallAdapter("_decision_wait_before_consume")
        self._strip_memory_context = _HubCallAdapter("_strip_memory_context")
        self._read_scrub_pass = _HubCallAdapter("_read_scrub_pass")
        self._banner_tokens_from_last_write = _HubCallAdapter("_banner_tokens_from_last_write")
        self._pre_patterns = _HubCallAdapter("_pre_patterns")
        self._hs_inject_pass = _HubCallAdapter("_hs_inject_pass")
        self._extract_last_user_message = _HubCallAdapter("_extract_last_user_message")
        self._extract_text_from_message = _HubCallAdapter("_extract_text_from_message")
        self._tap_feed_tool_results = _HubCallAdapter("_tap_feed_tool_results")
        self._history_reconcile_pass = _HubCallAdapter("_history_reconcile_pass")
        self._render_with_retry_ladder = _HubCallAdapter("_render_with_retry_ladder")
        self._tap_task_identity = _HubCallAdapter("_tap_task_identity")
        self._deliver_render_pass = _HubCallAdapter("_deliver_render_pass")
        self._recover_orphan_anchor_swap = _HubCallAdapter("_recover_orphan_anchor_swap")
        self._post_patterns = _HubCallAdapter("_post_patterns")
        self._doctrine_verdict_enabled = _HubCallAdapter("_doctrine_verdict_enabled")
        self._pending_ttl = _HubCallAdapter("_pending_ttl")
        self._dry_run = _HubCallAdapter("_dry_run")
        self._flinch_reason_gate = _HubCallAdapter("_flinch_reason_gate")
        self.render_max_chars = _HubCallAdapter("render_max_chars")
        self._tap_provider_failure = _HubCallAdapter("_tap_provider_failure")
        self.substance_frame_ask_cap = _HubConstAdapter("SUBSTANCE_FRAME_ASK_CAP")
        self.substance_frame_ask_suffix = _HubConstAdapter("SUBSTANCE_FRAME_ASK_SUFFIX")
        self.logger = _HubAttrAdapter("logger")
        self.state = _HubAttrAdapter("state")
        self._dispatcher_pre = _HubAttrAdapter("_dispatcher_pre")
        self._dispatcher_post = _HubAttrAdapter("_dispatcher_post")
        self._route_gate = _HubAttrAdapter("_route_gate")
        self.canonical = _HubAttrAdapter("canonical")
        self.time = _HubAttrAdapter("time")
        self.copy = _HubAttrAdapter("copy")
        self.session_store = _HubAttrAdapter("session_store")
        self.router = _HubAttrAdapter("router")
        self.classifier = _HubAttrAdapter("classifier")
        self.router_core = _HubAttrAdapter("router_core")
        self.router_tools = _HubAttrAdapter("router_tools")
        self.telemetry = _HubAttrAdapter("telemetry")
        self.render_inbox = _HubAttrAdapter("render_inbox")
        self.refusal_doctrine = _HubAttrAdapter("refusal_doctrine")
        self.anchor_exec = _HubAttrAdapter("anchor_exec")

def _wire_envelope_build_port() -> None:
    """Composition-root wiring (M04-07E, S5 step 4, spec §4 E13): hand
    lanes/frontier/consult.py the EnvelopeBuild adapter over
    features/envelope/unified.py. The import is FUNCTION-LOCAL and resolved at
    CALL time, so a test monkeypatch on that module still bites."""
    _consult = upward("consult")

    class _EnvelopeBuildAdapter:
        @staticmethod
        def build_request(**kwargs):
            _uenv = upward("unified")
            return _uenv.build_request(**kwargs)

        @staticmethod
        def build_assimilation(**kwargs):
            _uenv = upward("unified")
            return _uenv.build_assimilation(**kwargs)

    _consult.set_envelope_build_port(_EnvelopeBuildAdapter())

def _wire_knob_sources() -> None:
    """Composition-root wiring (M04-07FA, S5 step 5a): hand
    kernel/config/knobs.py the six sources its 22 dispatcher knob readers
    need. Every adapter resolves its root attribute at CALL time, so the hub
    patch surface keeps biting: `plugin._cfg` (the config section),
    `plugin._log_route`, `plugin.RENDER_TRUNCATION_MARKER`,
    `plugin.DEFAULT_PENDING_TTL`, `persona_card.*` / `method_card.*` and
    `lanes.builtins.PRE_PATTERNS_DEFAULT`. Imports stay FUNCTION-LOCAL.
    """
    from ..kernel.config import knobs as _knobs

    def _config_section():
        root = _sys.modules.get(_ROOT_NAME)
        fn = getattr(root, "_cfg", None) if root is not None else None
        if fn is None:
            return {}
        val = fn()
        return val if isinstance(val, dict) else {}

    def _pre_patterns_default():
        return list(upward("builtins").PRE_PATTERNS_DEFAULT)

    def _log_route(*args, **kwargs):
        root = _sys.modules.get(_ROOT_NAME)
        fn = getattr(root, "_log_route", None) if root is not None else None
        if fn is None:
            return None
        return fn(*args, **kwargs)

    def _render_marker() -> str:
        root = _sys.modules.get(_ROOT_NAME)
        val = getattr(root, "RENDER_TRUNCATION_MARKER", None) if root is not None else None
        return str(val) if isinstance(val, str) else ""

    def _default_pending_ttl() -> float:
        root = _sys.modules.get(_ROOT_NAME)
        val = getattr(root, "DEFAULT_PENDING_TTL", 300) if root is not None else 300
        try:
            return float(val)
        except (TypeError, ValueError):
            return 300.0

    class _PersonaCardAdapter:
        """PersonaCardSource over persona_card + method_card, CALL-time."""

        def chars_budget(self) -> int:
            from .. import persona_card as _pc
            return int(_pc.persona_card_chars_budget())

        def enriched_context(self, budget: int, messages=None) -> str:
            from .. import persona_card as _pc
            return _pc._build_enriched_persona_context(budget, messages=messages)

        def base_context(self) -> str:
            from .. import persona_card as _pc
            return _pc.build_persona_context()

        def thread_digest(self, messages, *, max_chars: int, arc_asks: int) -> str:
            from .. import persona_card as _pc
            return _pc.build_thread_digest(messages, max_chars=max_chars,
                                           arc_asks=arc_asks) or ""

        def continuity_stub(self, messages) -> str:
            from .. import persona_card as _pc
            return _pc.build_continuity_stub(messages)

        def method_context(self, *, ask: str) -> str:
            from .. import method_card as _mc
            return _mc.build_method_context(ask=ask)

    _knobs.set_knob_sources(
        config_section=_config_section,
        pre_patterns_default=_pre_patterns_default,
        persona=_PersonaCardAdapter(),
        log_route=_log_route,
        render_marker=_render_marker,
        default_pending_ttl=_default_pending_ttl,
    )

def _wire_attestation_armed_port() -> None:
    """Composition-root wiring (M04-07D, ruling M04-07AR §e): hand
    pipeline/orchestrate.py the AttestationArmed adapter. The import is
    FUNCTION-LOCAL and resolved at CALL time, so a monkeypatch on
    passes.dispatcher_pre.attestation_armed still bites."""
    from ..pipeline import orchestrate as _orch

    def _armed() -> bool:
        return bool(upward("dispatcher_pre").attestation_armed())

    _orch.set_attestation_armed_port(_armed)

def _wire_anchor_chain_port() -> None:
    """Composition-root wiring (M04-07D, ruling M04-07AR §e): hand
    pipeline/route/pending.py the AnchorChain adapter. Resolves
    anchor_chain.load_anchor_chain() at CALL time, so a monkeypatch on that
    function still bites."""
    from ..pipeline.route import pending as _pending

    class _AnchorChainAdapter:
        def primary_model(self):
            try:
                from .. import anchor_chain as _ac
                chain = _ac.load_anchor_chain()
                ep = chain.endpoint_for("primary")
                return ep.model if ep else None
            except Exception:  # noqa: BLE001 — fail-closed: no chain
                return None

        def configured(self) -> bool:
            try:
                from .. import anchor_chain as _ac
                chain = _ac.load_anchor_chain()
                return chain is not None and bool(getattr(chain, "primary", None))
            except Exception:  # noqa: BLE001
                return False

    _pending.set_anchor_chain_port(_AnchorChainAdapter())

def _wire_complexity_level_port() -> None:
    """Composition-root wiring (M04-07CN, S5 step 2b, ruling M04-07AR §b):
    hand kernel/config/knobs.py the two root-module callables `_complexity_level`
    needs — `complexity.normalize_level` and `anchor_chain.load_anchor_chain`.

    Each adapter resolves its root module attribute at CALL time, so a
    monkeypatch on `complexity.normalize_level` / `anchor_chain.load_anchor_chain`
    (tests/routing/test_rider19_fixes.py, test_router_core_v3.py) still lands.
    Import stays function-local.
    """
    from ..kernel.config import knobs as _knobs

    def _normalize_level(value):
        from .. import complexity as _cx
        return _cx.normalize_level(value)

    def _load_anchor_chain():
        from .. import anchor_chain as _ac
        return _ac.load_anchor_chain()

    _knobs.set_complexity_level_sources(_normalize_level, _load_anchor_chain)

def _wire_hub_ports() -> None:
    """Hand the 46 hub-seam adapters to gate/orchestration.py and to the seam
    bodies (M04-07FB; M04-07G: harness may not IMPORT gate, so the module is
    read out of sys.modules at CALL time — the `_hub()` pattern).

    ShownSha pattern: the consumers hold one module global (`_HUB_PORTS`) and
    this composition-root setter installs the adapters once at load time. No
    per-call argument; every adapter re-reads getattr(hub, name) at CALL time.
    Orphan load (no gate/orchestration.py) wires the pipeline body only.
    """
    seam = _HubSeam()
    mod = _sys.modules.get(_ROOT_NAME + ".gate.orchestration")
    if mod is not None:
        mod.set_hub_ports(seam)
    else:
        from ..pipeline import orchestrate as _po
        _po.set_hub_ports(seam)

def _wire_shown_sha_port() -> None:
    """Composition-root wiring (r8 E16): hand the display edge to the injector.

    The adapter resolves harness/hooks.py's `_lane_display_material` at CALL
    time (the display-edge body moved out of the gate module in M04-07G), so a
    monkeypatch on it (tests/routing/test_v6341_round1.py) still reaches the
    injector's parity oracle.
    """
    from ..pipeline.emit import inject as _ui

    def _shown_sha_port(lane: str, material: str, session_id: str = "",
                        blocks=None) -> str:
        return _hooks()._lane_display_material(lane, material, session_id,
                                              blocks=blocks)

    _ui.set_shown_sha_port(_shown_sha_port)

#: The seven port wirings the composition root runs once at load
#: (`hermes_router/__init__.py::install_ports`). Idempotent: each setter
#: overwrites the same module global.
def install_ports() -> None:
    """Run the seven composition-root port wirings (M04-07G, E8).

    Called once from the plugin hub after `set_surfaces` / `set_upward_ports`.
    Same order the gate module ran them in at import (`_wire_shown_sha_port`
    first, then the hub seam, then the knob/complexity ports), plus the two
    adapters the gate module wired last.
    """
    _wire_shown_sha_port()
    _wire_hub_ports()
    _wire_complexity_level_port()
    _wire_envelope_build_port()
    _wire_attestation_armed_port()
    _wire_anchor_chain_port()
    _wire_knob_sources()

#: The names the hub's lazy export can serve (was `dir(orchestration)`): the
#: pipeline body, the four seams and the two harness modules.
_MOVABLE_ORCH_NAMES = tuple(sorted(
    n for m in (_orchestrate, seam_llm_request, seam_llm_output,
                seam_llm_execution, seam_terminal_output)
    for n in dir(m) if not n.startswith("__") and n != "_hub"))

_HUB_LOOKUP_MODULES = (_orchestrate, seam_llm_request, seam_llm_output,
                       seam_llm_execution, seam_terminal_output)


def hub_getattr(name: str):
    """P3a lazy export of the lifted names (dispatch: registration +
    __getattr__ for test-patched names only). Cached into globals so the
    attribute becomes real after first resolution (monkeypatch restore-safe:
    monkeypatch getattrs before setattr, which materializes the binding).

    M04-07G: the names are gate/orchestration.py's (its delegating shims and
    the knob/dispatcher wrappers it keeps for the patch surface) — read out of
    sys.modules at CALL time, because harness may not IMPORT gate
    (harness-no-upward). The pipeline body / seam / harness namespaces are the
    fallback when gate/orchestration.py is not loaded. Retires in M04-07H.
    """
    mod = _sys.modules.get(_ROOT_NAME + ".gate.orchestration")
    value = _MISSING
    if mod is not None:
        try:
            value = getattr(mod, name)
        except AttributeError:
            value = _MISSING
    if value is _MISSING:
        for _m in _HUB_LOOKUP_MODULES + (_hooks(), _sys.modules[__name__]):
            if hasattr(_m, name):
                value = getattr(_m, name)
                break
    if value is _MISSING:
        raise AttributeError(
            f"module {_ROOT_NAME!r} has no attribute {name!r}")
    globals()[name] = value
    return value


_MISSING = object()

def register(ctx) -> None:
    """Wire hooks + middleware + tools. Registration errors are isolated
    (P6 stage-1: the registration path migrates to core.telemetry.isolate —
    a failure emits the `router.swallow` warning row + per-gate counter
    surfaced via /router diag + router_status, never raised; a broken
    registration would disable the whole plugin in one profile)."""
    from ..core import telemetry as _t

    def _reg(gate: str, fn) -> None:
        _t.isolate(gate, fn, on_fail="pass")

    _reg("register.llm_request",
         lambda: ctx.register_middleware("llm_request", on_llm_request))
    _reg("register.llm_execution",
         lambda: ctx.register_middleware("llm_execution", on_llm_execution))
    _reg("register.transform_llm_output",
         lambda: ctx.register_hook(
             "transform_llm_output", _hooks().on_transform_llm_output_guarded))
    # M35-04: the TURN-CLOSE edge. post_llm_call observes the body the
    # finalizer is about to deliver, and it runs even when the host skipped
    # transform_llm_output — the edge that closes an otherwise unattributable
    # turn and catches a marker that reached the delivered bytes.
    _reg("register.post_llm_call",
         lambda: ctx.register_hook(
             "post_llm_call",
             _SURFACES["turn_close"].on_post_llm_call))
    # R19.2 ADDENDUM 4: midturn decision hook SEAM 1 — fires after every
    # terminal tool result, mid-run. Registration failure never disables
    # other lanes.
    _reg("register.transform_terminal_output",
         lambda: ctx.register_hook("transform_terminal_output",
                                   on_transform_terminal_output))
    # R36g: REFLEX SEAM — every tool result, not just terminal.
    # transform_terminal_output is terminal-only by construction, so the reflex
    # could never see the same cause arrive through a second tool. post_tool_call
    # carries function_name + result for every tool. Reflex-only: fork detection
    # stays on the terminal seam untouched.
    def _reg_reflex_seam() -> None:
        from .. import decision_midturn

        ctx.register_hook("post_tool_call",
                          decision_midturn.on_post_tool_call)

    _reg("register.post_tool_call", _reg_reflex_seam)
    # v3.0.0: router control tools (phase 3) — registered defensively so a
    # tool registration failure never disables the middleware lanes.
    def _reg_tools() -> None:
        _SURFACES["router_tools"].register(ctx)

    # m58-C: fail loud at startup when a lane's endpoint resolves to nothing
    # — ONE explicit line naming the lane-agnostic derivation state and the
    # missing input (config providers block vs env). The every-lane-silent
    # signature (aux reason=no_client x8, no banner) is undiagnosable from a
    # transcript; this line is the banner that names it. Empty on healthy
    # hosts (the derivation resolves) — never sent twice.
    def _reg_endpoint_banner() -> None:
        try:
            from ..core.aux_endpoint import missing_input_report as _mir

            report = _mir() or ""
            if report:
                logger.error("%s", report)
        except Exception:  # noqa: BLE001 — diagnostics never break registration
            pass

    # m60 mandate #3: the ONE-at-init base/key pairing check. Logs
    # endpoint_pair_check pair_ok=true/false exactly once per process —
    # pair_ok=true proves base+key came from ONE core resolution (the m60
    # 401 was a base from one lookup paired with a key from another).
    # best-effort inside _reg isolation — a diagnostics failure never
    # breaks registration.
    def _reg_pair_check() -> None:
        try:
            from ..core.endpoint_authority import pair_check_once

            pair_check_once()
        except Exception:  # noqa: BLE001 — diagnostics never break registration
            pass

    _reg("register.pair_check", _reg_pair_check)
    _reg("register.endpoint_banner", _reg_endpoint_banner)
    _reg("register.router_tools", _reg_tools)
    # v3.5.0: /router chat command surface — LCM 3-branch pattern, env-gated
    # (HERMES_ROUTER_ENABLE_SLASH_COMMAND, default off). commands.
    # register_slash_command performs the collision self-check and the
    # flagship gateway-authz posture self-check (blueprint 6b.1) internally
    # and logs the one-line posture verdict.
    def _reg_slash() -> None:
        _SURFACES["commands"].register_slash_command(ctx)

    _reg("register.slash_command", _reg_slash)
    # P4 (proposal §2.3): LOAD-TIME VALIDATION pass — validate the whole
    # resolved config section once at plugin load; schema violations
    # (partial blocks / type mismatches) emit fail-loud telemetry rows
    # instead of surfacing as silent Nones mid-turn. Never raises.
    def _reg_validate() -> None:
        from ..core import config_access as _ca

        _viol = _ca.validate_config()
        if _viol:
            logger.warning(
                "hermes-router: config load validation found %d schema violation(s)",
                _viol)
        # M56: `strict_config: true` is the OPERATOR's opt-in to a hard gate —
        # required keys missing means the plugin refuses to register rather than
        # running with a lane whose model nobody named. enforce_strict_config()
        # returns None when the flag is false, so the fleet default path cannot
        # raise here; it raises ConfigInvalid only when the operator asked.
        _ca.enforce_strict_config()

    # on_fail="raise" so ConfigInvalid from enforce_strict_config actually
    # propagates to the host and refuses the load. When strict_config is false
    # enforce_strict_config() returns None without raising, so this changes
    # nothing for the fleet — the default path cannot throw here.
    _t.isolate("register.config_validation", _reg_validate, on_fail="raise")
    # P6 §2.7: seam liveness probe — register the fire counters (no extra
    # middleware; the on_* entries increment via seam_probe_fire).
    _reg("register.seam_probe", lambda: _t.seam_probe_register(ctx))
