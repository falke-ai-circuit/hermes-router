"""Thin re-export shim (M04-01C S3) — decision.py was split into
lanes/decision/{lane,extract,quality}.py + kernel/state/decision_store.py
(structure-map rows 29/30). This path stays for importers and monkeypatch sites
not yet migrated: reads look the name up in the four owner modules (lazily, so
the render_payload <-> decision cycle still resolves), writes go to the owner
that defines it, deletes restore the import-time snapshot.
"""
import sys as _sys
import types as _types

_MODNAMES = (
    "hermes_router.kernel.state.decision_store",
    "hermes_router.lanes.decision.extract",
    "hermes_router.lanes.decision.lane",
    "hermes_router.lanes.decision.quality",
)
# the name whose old spelling collided with a reflex_lane name folded into
# lanes/decision/lane.py (M04-01B): decision._cfg() -> lane._decision_cfg()
_ALIASES = {"_cfg": ("hermes_router.lanes.decision.lane", "_decision_cfg")}


# shim-internal bookkeeping that must stay on the shim even if an owner module
# happens to define a name of its own (the owners carry their own `_m_*` module
# aliases from the M04-01C fold — see lanes/decision/lane.py).
_LOCAL = frozenset({
    "_MODNAMES", "_ALIASES", "_ORIG",
    "_m_store", "_m_extract", "_m_lane", "_m_quality", "_mn", "_m",
})


class _ShimModule(_types.ModuleType):
    def __getattr__(self, name):
        if name in _ALIASES:
            modname, real = _ALIASES[name]
            m = _sys.modules.get(modname)
            if m is not None and hasattr(m, real):
                return getattr(m, real)
        for modname in _MODNAMES:
            m = _sys.modules.get(modname)
            if m is not None and name in m.__dict__:
                return m.__dict__[name]
        raise AttributeError(name)

    def __setattr__(self, name, value):
        # M04-02F: ANY owner-defined name (private included) delegates to the
        # owner — monkeypatch.setattr(decision, "_db_path", …) must reach the
        # implementation that reads its own module-global. Only the shim's own
        # bookkeeping, dunders and unknown names stay on the shim.
        if name.startswith("__") and name.endswith("__") or name in _LOCAL:
            self.__dict__[name] = value
            return
        if name in _ALIASES:
            modname, real = _ALIASES[name]
            setattr(_sys.modules[modname], real, value)
            return
        for modname in _MODNAMES:
            m = _sys.modules.get(modname)
            if m is not None and name in m.__dict__:
                setattr(m, name, value)
                return
        self.__dict__[name] = value

    def __delattr__(self, name):
        # teardown: clear any shadow copy, then restore the owner's import-time
        # value (or delete the name the patch created there).
        if name in self.__dict__:
            del self.__dict__[name]
        if name in _ALIASES:
            modname, real = _ALIASES[name]
            m = _sys.modules.get(modname)
            if m is not None:
                orig = _ORIG.get(modname, {})
                if real in orig:
                    setattr(m, real, orig[real])
                elif real in m.__dict__:
                    delattr(m, real)
            return
        for modname in _MODNAMES:
            m = _sys.modules.get(modname)
            if m is not None and name in m.__dict__:
                if name in _ORIG.get(modname, {}):
                    setattr(m, name, _ORIG[modname][name])
                else:
                    delattr(m, name)
                return

    def __dir__(self):
        out = set(self.__dict__)
        for modname in _MODNAMES:
            m = _sys.modules.get(modname)
            if m is not None:
                out |= set(m.__dict__)
        return sorted(out)


_sys.modules[__name__].__class__ = _ShimModule

import hermes_router.kernel.state.decision_store as _m_store  # noqa: E402,F401
import hermes_router.lanes.decision.extract as _m_extract  # noqa: E402,F401
import hermes_router.lanes.decision.lane as _m_lane  # noqa: E402,F401
import hermes_router.lanes.decision.quality as _m_quality  # noqa: E402,F401

_ORIG = {}
for _mn in _MODNAMES:
    _m = _sys.modules.get(_mn)
    if _m is not None:
        _ORIG[_mn] = dict(_m.__dict__)
