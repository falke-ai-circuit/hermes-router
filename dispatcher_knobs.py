"""Thin re-export shim (R23 leg 1 → M04-07FA) — the 22 knob readers now live in
kernel/config/knobs.py (passes/dispatcher_knobs.py deleted, structure-map row
140 DEDUPE). This path remains for the importers that still spell
`hermes_router.dispatcher_knobs` (features/detection/semantic_judge.py, the
C10 contract ignore). ALL attribute reads AND writes delegate to the real
module so late-binding consumers and tests that patch attributes through the
old path keep working. Deleted in a later rider once zero importers remain."""
import sys as _sys
import types as _types

from .kernel.config import knobs as _impl  # noqa: F401 — the implementation


class _ShimModule(_types.ModuleType):
    def __getattr__(self, name):
        return getattr(_impl, name)

    def __setattr__(self, name, value):
        setattr(_impl, name, value)

    def __delattr__(self, name):
        # A delete must delegate too, or monkeypatch undo raises AttributeError
        # on the shim and leaks every patch this module's tests installed.
        try:
            delattr(_impl, name)
        except AttributeError:
            pass


_sys.modules[__name__].__class__ = _ShimModule
