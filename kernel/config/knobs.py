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
except the sibling config accessor. That is why `_complexity_level` — which
reads `complexity.normalize_level` and `anchor_chain.load_anchor_chain` — did
NOT move: those are root modules and a kernel import of them is forbidden.
It stays in router_core.py until a port exists.

The two router_core readers are injected (`complexity_cfg=` / `decision_cfg=`)
so a caller that monkeypatches `router_core._complexity_cfg` or
`router_core._decision_cfg` (live test surface) still changes the outcome:
the patched reader is passed in, never re-resolved here.
"""
from __future__ import annotations

from typing import Any, Callable, Dict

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
