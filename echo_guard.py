"""Thin re-export shim (M04-03 S4) — the echo guard's body moved to
pipeline/echo.py (PART 1, folded with the re-prompt recovery). This path stays for importers
and monkeypatch sites not yet migrated: reads delegate to the owner module,
writes delegate to it and record the owner's prior value per name so teardown
restores exactly what a patch overwrote (never a delete of an unshadowed owner
attribute).
"""
import sys as _sys
import types as _types

from .pipeline import echo as _impl  # noqa: F401 — the implementation

_LOCAL = frozenset({"_MISSING", "_PATCHED", "_push", "_pop", "_impl"})
_MISSING = object()
_PATCHED = {}


def _push(name):
    _PATCHED.setdefault(name, []).append(_impl.__dict__.get(name, _MISSING))


def _pop(name):
    stack = _PATCHED.get(name)
    if not stack:
        return False
    old = stack.pop()
    if not stack:
        del _PATCHED[name]
    if old is _MISSING:
        _impl.__dict__.pop(name, None)
    else:
        setattr(_impl, name, old)
    return True


class _ShimModule(_types.ModuleType):
    def __getattr__(self, name):
        return getattr(_impl, name)

    def __setattr__(self, name, value):
        if name.startswith("__") and name.endswith("__") or name in _LOCAL:
            self.__dict__[name] = value
            return
        _push(name)
        setattr(_impl, name, value)

    def __delattr__(self, name):
        if name in self.__dict__:
            del self.__dict__[name]
        _pop(name)

    def __dir__(self):
        return sorted(set(self.__dict__) | set(_impl.__dict__))


_sys.modules[__name__].__class__ = _ShimModule
