"""kernel/config/knobs.py — config-only knob readers (M04-07C, S5 step 2).

First landing of the knob layer (proposal §2.4; plan §5 step 2). It holds the
config READERS that used to sit in router_core.py:

    _int_knob, aux_consult_min_interval, _complexity_cfg, _decision_cfg,
    _lane_enabled

The read path is this package's own config accessor (kernel/config/access.py,
the canonical router_section() — dual-section + profile-co-located fallback +
mtime cache). Before the move, _complexity_cfg / _decision_cfg reached the
same data through debug_banner._banner_section(), which itself delegates to
router_section(); the indirection is dropped, the read order is unchanged.

L0 contract (core-purity): this module imports nothing from hermes_router
except the sibling config accessor.

M04-07CN (S5 step 2b, ruling M04-07AR §b): `_complexity_level` moved here too.
It reads two root modules — `complexity.normalize_level` and
`anchor_chain.load_anchor_chain` — which the kernel may not import. Those two
are INJECTED as callables (module-global + setter, the ShownSha pattern; see
kernel/contracts/ports.py): the composition root (gate/registration.py,
`_wire_complexity_level_port`) installs adapters at import time, and each
adapter resolves its root module attribute at CALL time, so a monkeypatch on
`complexity.normalize_level` / `anchor_chain.load_anchor_chain` still lands.

The two router_core readers are injected (`complexity_cfg=` / `decision_cfg=`)
so a caller that monkeypatches `router_core._complexity_cfg` or
`router_core._decision_cfg` (live test surface) still changes the outcome:
the patched reader is passed in, never re-resolved here.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, Optional

from . import access as _access


def _router_section() -> Dict[str, Any]:
    """The canonical hermes_router config section; {} on any failure."""
    try:
        section = _access.router_section()
        return section if isinstance(section, dict) else {}
    except Exception:  # noqa: BLE001 — every caller degrades on {}
        return {}


def _int_knob(name: str, default: int) -> int:
    """Top-level router-section int knob via the canonical reader. Never raises."""
    try:
        return int((_router_section() or {}).get(name, default))
    except Exception:  # noqa: BLE001
        return default


def _complexity_cfg() -> Dict[str, Any]:
    """The `complexity` block of the router section ({} on miss). Never raises."""
    try:
        block = _router_section().get("complexity")
        return dict(block) if isinstance(block, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def _decision_cfg() -> Dict[str, Any]:
    """The decision block (R19 Lane 3): `reflex` wins when present, `decision`
    falls back — same precedence the router_core reader had. {} on miss."""
    try:
        section = _router_section()
        for _name in ("reflex", "decision"):
            _blk = section.get(_name)
            if isinstance(_blk, dict) and _blk:
                return dict(_blk)
        return {}
    except Exception:  # noqa: BLE001
        return {}


def aux_consult_min_interval(
    complexity_cfg: Callable[[], Dict[str, Any]] = _complexity_cfg,
) -> int:
    """complexity.aux_consult_min_interval_sec (int, default 300, 0=disabled).
    R18 pacing knob for machine-detected aux consults. Never raises."""
    try:
        block = complexity_cfg() or {}
        return max(0, int(block.get("aux_consult_min_interval_sec", 300)))
    except Exception:  # noqa: BLE001
        return 300


def _lane_enabled(
    lane: str,
    *,
    complexity_cfg: Callable[[], Dict[str, Any]] = _complexity_cfg,
    decision_cfg: Callable[[], Dict[str, Any]] = _decision_cfg,
) -> bool:
    """Per-lane enable switch, driven by the lane's CONTRACT kind (E9):
    `advisory` (decision) reads its own block and defaults FALSE (ships dark);
    `consult` (complexity/frontier) reads `complexity.enabled`, default TRUE;
    every other kind is enabled. Never raises (fail-open True)."""
    try:
        from ..contracts.lane import contract_kind, lane_id_for_value

        kind = contract_kind(lane_id_for_value(lane))
        if kind == "advisory":
            block = decision_cfg()
            return bool(isinstance(block, dict) and block.get("enabled") is True)
        if kind != "consult":
            return True
        block = complexity_cfg()
        if isinstance(block, dict) and block.get("enabled") is False:
            return False
        return True
    except Exception:  # noqa: BLE001
        return True


# ---------------------------------------------------------------------------
# M04-07CN (S5 step 2b, ruling M04-07AR §b): injected root-module callables.
# ---------------------------------------------------------------------------
#: `complexity.normalize_level` adapter (config level -> int 0-3), wired by the
#: composition root; None = unwired (the kernel falls back to its own clamp).
_NORMALIZE_LEVEL: Optional[Callable[[Any], int]] = None
#: `anchor_chain.load_anchor_chain` adapter; None = unwired (treated as "no
#: chain configured", i.e. the zero-config branch answers 0).
_LOAD_ANCHOR_CHAIN: Optional[Callable[[], Any]] = None


def set_complexity_level_sources(
    normalize_level: Optional[Callable[[Any], int]] = None,
    load_anchor_chain: Optional[Callable[[], Any]] = None,
) -> None:
    """Install (or clear with None) the two root-module callables that
    `_complexity_level` needs. Called by gate/registration.py at load time —
    the kernel never imports `complexity` or `anchor_chain` itself."""
    global _NORMALIZE_LEVEL, _LOAD_ANCHOR_CHAIN
    _NORMALIZE_LEVEL = normalize_level
    _LOAD_ANCHOR_CHAIN = load_anchor_chain


def _clamp_level(value: Any) -> int:
    """Unwired fallback: the same coercion `complexity.normalize_level` does
    (int, 0 on failure, clamped to 0-3)."""
    try:
        lvl = int(value)
    except (TypeError, ValueError):
        return 0
    return max(0, min(3, lvl))


def _complexity_level(complexity_cfg: Optional[Callable[[], Dict[str, Any]]] = None,
                      anchor_configured: Optional[Callable[[], bool]] = None) -> int:
    """Read intensity from config: complexity.level (0-3). Never raises.

    M04-07D (S5 step 3, ruling §b): `complexity_cfg` and `anchor_configured`
    are optional per-call sources for the callers that own a patch surface
    (pipeline/orchestrate.py passes its own `_complexity_cfg` and the
    AnchorChain-port-backed `anchor_configured`; router_core's wrapper passes
    its own `_complexity_cfg`). Both default to the module-level sources.

    Moved verbatim from router_core.py (M04-07CN). Two root-module calls are
    injected (`set_complexity_level_sources`): `normalize_level` when a level
    key is present, `load_anchor_chain` for the zero-config default.

    Zero-config default (Goran 2026-09-10): when the user configured an
    anchor_chain (inserted their frontier API) but set NO complexity block at
    all, default to level 2 (conservative-auto). Explicit config always wins:
    complexity.enabled: false keeps the lane off; an explicit level is honored
    as-is (including 0)."""
    block = (complexity_cfg or _complexity_cfg)()
    if isinstance(block, dict) and block:
        if block.get("enabled") is False:
            return 0
        if "level" in block:
            _norm = _NORMALIZE_LEVEL
            if _norm is None:
                return _clamp_level(block.get("level"))
            return _norm(block.get("level"))
        # block present but no level key: treat as explicit enable at default 2
        return 2
    # No complexity block anywhere: auto-enable IFF an anchor chain is configured
    try:
        if anchor_configured is not None:
            return 2 if anchor_configured() else 0
        _load = _LOAD_ANCHOR_CHAIN
        if _load is None:
            return 0
        chain = _load()
        if chain is not None and getattr(chain, "primary", None):
            return 2
    except Exception:  # noqa: BLE001 — fail-open to off
        pass
    return 0
