"""Thin re-export shim (M04-01 S3) — implementation moved to lanes/uncensored/refusal_doctrine.py; this
path remains for importers not yet migrated. ALL attribute reads AND writes
delegate to the real module so late-binding consumers and tests that patch
attributes through the old path keep working."""
import sys as _sys
import types as _types

from .lanes.uncensored import refusal_doctrine as _impl  # noqa: F401 — the implementation


class _ShimModule(_types.ModuleType):
    def __getattr__(self, name):
        return getattr(_impl, name)

    def __setattr__(self, name, value):
        setattr(_impl, name, value)

    def __delattr__(self, name):
        try:
            delattr(_impl, name)
        except AttributeError:
            pass


_sys.modules[__name__].__class__ = _ShimModule
