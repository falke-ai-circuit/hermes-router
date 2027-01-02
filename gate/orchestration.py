"""gate/orchestration.py — RETIRED import-path shim (M04-07H, S5 step 7).

`M04-07H S5 step 7: retire the 3 shims + dead ignores + regenerate module-map + edge-ledger cleanup`

The module no longer defines behaviour. Every name it ever exported resolves
at CALL time from its canonical owner; the four hook bodies live in the seam
modules (`harness/seam_llm_request.py`, `seam_llm_output.py`,
`seam_llm_execution.py`, `seam_terminal_output.py`) over
`pipeline/orchestrate.py::{pre_body,post_body,execution_body,terminal_body}`,
the knob readers in `kernel/config/knobs.py`, the swap readers in
`pipeline/route/pending.py`, the consult rows in `lanes/frontier/consult.py`,
the dispatcher taps in `passes/dispatcher_{pre,post}.py` and the log paths in
`core/telemetry.py`.

Why the path is kept: `hermes_router/gate/orchestration.py` is imported by
name in the test suite (`from hermes_router.gate import orchestration`) and the
hub's `_hub()` marker reads `hasattr(mod, "on_llm_request")` through it. The
retirement shape is an IMPORT-PATH SHIM: `__getattr__` resolves every legacy
name from the canonical modules, so no delegating body remains here and a
monkeypatch on this module still shadows the lookup (module dict wins).

Orphan load (`spec_from_file_location` with no parent package —
tests/test_gateway_ctx_contract.py) has no resolvable package root, so
`_hub()` degrades to None and the four hook names to the pass-through
stand-ins (`{}` / None).
"""
from __future__ import annotations

import sys as _sys
from typing import Any, Callable, Optional

_PKG = (__package__ or "").rsplit(".", 1)[0]

#: Canonical owners searched IN ORDER by `__getattr__` (relative to the
#: package root). Order matters where two modules expose a name: the
#: orchestrators first (they carry the body helpers), then the four seams, the
#: swap/consult/knob readers, the dispatcher taps and the log paths.
_SOURCE_SUFFIXES = (
    "pipeline.orchestrate",
    "harness.seam_llm_request",
    "harness.seam_llm_output",
    "harness.seam_llm_execution",
    "harness.seam_terminal_output",
    "pipeline.route.pending",
    "lanes.frontier.consult",
    "kernel.config.knobs",
    "passes.dispatcher_pre",
    "passes.dispatcher_post",
    "core.telemetry",
)

#: Orphan-load stand-ins (no package context): the hook names answer the
#: pass-through contract, nothing else is served.
_ORPHAN_NAMES = ("on_llm_request", "on_transform_llm_output",
                 "on_llm_execution", "on_transform_terminal_output")


def _sources() -> list:
    """The canonical modules currently loaded under this package root."""
    if not _PKG:
        return []
    mods = []
    for suffix in _SOURCE_SUFFIXES:
        mod = _sys.modules.get(_PKG + "." + suffix)
        if mod is not None:
            mods.append(mod)
    return mods


def _resolve(name: str) -> Any:
    """First canonical owner of `name`, else None."""
    for mod in _sources():
        try:
            return getattr(mod, name)
        except AttributeError:
            continue
    return None


def _hub() -> Any:
    """The plugin hub module, resolved at CALL time (pipeline.orchestrate._hub).

    Never raises: an orphan load (no package root) returns None — the
    pass-through degrade tests/test_gateway_ctx_contract.py pins.
    """
    for mod in _sources():
        fn = getattr(mod, "_hub", None)
        if callable(fn):
            return fn()
    return None


def _orphan_on_llm_request(*, request: Any = None, original_request: Any = None,
                           **context: Any) -> dict:
    """Orphan-load stand-in: pass-through PRE result."""
    return {}


def _orphan_on_transform_llm_output(**context: Any) -> Optional[str]:
    """Orphan-load stand-in: pass-through POST result."""
    return None


def _orphan_on_llm_execution(*, request: Any = None, next_call: Any = None,
                             **context: Any) -> Any:
    """Orphan-load stand-in: call through to next_call(request)."""
    if next_call is None:
        return None
    try:
        return next_call(request)
    except Exception:  # noqa: BLE001 — never break the middleware chain
        return None


def _orphan_on_transform_terminal_output(**context: Any) -> None:
    """Orphan-load stand-in: terminal hook returns nothing."""
    return None


_ORPHAN_STANDINS: dict = {
    "on_llm_request": _orphan_on_llm_request,
    "on_transform_llm_output": _orphan_on_transform_llm_output,
    "on_llm_execution": _orphan_on_llm_execution,
    "on_transform_terminal_output": _orphan_on_transform_terminal_output,
}


def __getattr__(name: str) -> Any:
    """PEP 562 alias: resolve a retired name from its canonical owner.

    A monkeypatch sets the attribute on this module's dict, which shadows this
    hook for every reader that goes through the module — the patch surface the
    suite relies on.
    """
    value = _resolve(name)
    if value is not None:
        return value
    if name in _ORPHAN_STANDINS:
        return _ORPHAN_STANDINS[name]
    if name == "_hub":
        return _hub
    raise AttributeError(
        f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list:
    names = set(globals())
    for mod in _sources():
        names.update(dir(mod))
    names.update(_ORPHAN_NAMES)
    return sorted(names)
