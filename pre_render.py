"""Thin re-export shim (M04-01A S3) — the uncensored lane module is split across
lanes/uncensored/{knobs,lane,prompt,render}.py; this path remains for importers
and monkeypatch sites not yet migrated.

Reads delegate to whichever moved module defines the name; writes and deletes
delegate to that same owning module, so a patch installed through this path is
seen by every caller (the moved modules call each other through module
attributes, never through copied function references).
"""
import sys as _sys
import types as _types

from .lanes.uncensored import knobs as _knobs  # noqa: F401
from .lanes.uncensored import lane as _lane  # noqa: F401
from .lanes.uncensored import prompt as _prompt  # noqa: F401
from .lanes.uncensored import render as _render  # noqa: F401

_MODS = (_knobs, _lane, _prompt, _render)
_ORIG = {id(m): dict(m.__dict__) for m in _MODS}


def _owner(name):
    for _m in _MODS:
        if name in _m.__dict__:
            return _m
    return _lane


class _ShimModule(_types.ModuleType):
    def __getattr__(self, name):
        for _m in _MODS:
            if name in _m.__dict__:
                return _m.__dict__[name]
        raise AttributeError(name)

    def __setattr__(self, name, value):
        setattr(_owner(name), name, value)

    def __delattr__(self, name):
        # undo a patch by RESTORING the moved module's own value; deleting it
        # would erase the real attribute for every later test.
        m = _owner(name)
        if name in _ORIG[id(m)]:
            setattr(m, name, _ORIG[id(m)][name])
        else:
            m.__dict__.pop(name, None)


_sys.modules[__name__].__class__ = _ShimModule
