"""Thin re-export shim (M04-01D S3) — implementation moved to kernel/contracts/kernel/contracts/instinct_frame.py; this
path remains for importers not yet migrated. ALL attribute reads AND writes
delegate to the real module so late-binding consumers and tests that patch
attributes through the old path keep working."""
import sys as _sys
import types as _types

from .kernel.contracts import instinct_frame as _impl  # noqa: F401 — the implementation
_ORIG = dict(_impl.__dict__)


class _ShimModule(_types.ModuleType):
    def __getattr__(self, name):
        return getattr(_impl, name)

    def __setattr__(self, name, value):
        setattr(_impl, name, value)

    def __delattr__(self, name):
        if name in _ORIG:
            setattr(_impl, name, _ORIG[name])
        elif name in _impl.__dict__:
            delattr(_impl, name)


_sys.modules[__name__].__class__ = _ShimModule
