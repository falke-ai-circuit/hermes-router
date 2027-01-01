"""Thin re-export shim (M04-05 S4b) — debug_banner.py retired: the banner TEXT
and formatter live in pipeline/emit/banner.py, the record/park/ownership state
lives in pipeline/emit/provenance.py. This path stays for the 42 importers not
yet migrated: reads look the name up in the two owner modules, writes go to the
owner that defines it and record the owner's prior value per name, deletes
restore exactly the recorded value (never a delete of an unshadowed owner
attribute).
"""
import sys as _sys
import types as _types

# M04B-11: owner module names are package-relative — the gateway loads the
# plugin as hermes_plugins.hermes_router (M04B-07), so absolute
# "hermes_router.*" names resolved to nothing there and __getattr__ raised
# AttributeError (BANNER_HEAD) at lanes/decision/lane.py import.
_PKG = __package__ or __name__.rpartition(".")[0]
_MODNAMES = (
    _PKG + ".pipeline.emit.provenance",
    _PKG + ".pipeline.emit.banner",
)

_LOCAL = frozenset({"_MODNAMES", "_PATCHED", "_MISSING", "_push", "_pop"})
_MISSING = object()
_PATCHED = {}


def _push(modname, name):
    m = _sys.modules.get(modname)
    old = m.__dict__.get(name, _MISSING) if m is not None else _MISSING
    _PATCHED.setdefault((modname, name), []).append(old)


def _pop_restore(modname, name):
    stack = _PATCHED.get((modname, name))
    if not stack:
        return False
    old = stack.pop()
    if not stack:
        del _PATCHED[(modname, name)]
    m = _sys.modules.get(modname)
    if m is None:
        return True
    if old is _MISSING:
        if name in m.__dict__:
            delattr(m, name)
    else:
        setattr(m, name, old)
    return True


class _ShimModule(_types.ModuleType):
    def __getattr__(self, name):
        for modname in _MODNAMES:
            m = _sys.modules.get(modname)
            if m is not None and name in m.__dict__:
                return m.__dict__[name]
        raise AttributeError(name)

    def __setattr__(self, name, value):
        if name.startswith("__") and name.endswith("__") or name in _LOCAL:
            self.__dict__[name] = value
            return
        for modname in _MODNAMES:
            m = _sys.modules.get(modname)
            if m is not None and name in m.__dict__:
                _push(modname, name)
                setattr(m, name, value)
                return
        self.__dict__[name] = value

    def __delattr__(self, name):
        if name in self.__dict__:
            del self.__dict__[name]
        for modname in _MODNAMES:
            m = _sys.modules.get(modname)
            if m is not None and name in m.__dict__ and _pop_restore(modname, name):
                return

    def __dir__(self):
        out = set(self.__dict__)
        for modname in _MODNAMES:
            m = _sys.modules.get(modname)
            if m is not None:
                out |= set(m.__dict__)
        return sorted(out)


_sys.modules[__name__].__class__ = _ShimModule

from .pipeline.emit import banner as _banner_mod  # noqa: E402,F401
from .pipeline.emit import provenance as _prov_mod  # noqa: E402,F401
