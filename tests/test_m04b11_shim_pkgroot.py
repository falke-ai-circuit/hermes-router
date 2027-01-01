"""M04B-11 pin — the decision lane imports under the gateway package name.

The gateway loads the plugin as hermes_plugins.hermes_router (spec_from_file_location,
hermes_router NOT on sys.path). Two S4b/S3 re-export shims looked their owner
modules up by ABSOLUTE name ("hermes_router.pipeline.emit.banner",
"hermes_router.lanes.decision.lane", …), so under that package name every
__getattr__ raised AttributeError — debug_banner.BANNER_HEAD at
lanes/decision/lane.py import killed the whole decision lane.

Probe = the M04B-07 shape (subprocess, spec_from_file_location, negative control).
When NOT to use: this pins the shim module-name resolution only.
"""
from __future__ import annotations

import os
import subprocess
import sys

import pytest

PLUGIN_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

_PROBE = r"""
import importlib.util, sys, types
plugin = sys.argv[1]
try:
    import hermes_router  # noqa: F401
    raise SystemExit("NEGCTRL_FAILED: hermes_router importable from sys.path")
except ModuleNotFoundError:
    print("negative control ok: hermes_router not importable from sys.path")
pkg = types.ModuleType("hermes_plugins")
pkg.__path__ = []
sys.modules.setdefault("hermes_plugins", pkg)
spec = importlib.util.spec_from_file_location(
    "hermes_plugins.hermes_router", plugin + "/__init__.py",
    submodule_search_locations=[plugin])
mod = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = mod
spec.loader.exec_module(mod)
from hermes_plugins.hermes_router import debug_banner as db
print("BANNER_HEAD", getattr(db, "BANNER_HEAD", None))
from hermes_plugins.hermes_router import decision as d
print("DELIVERED_MARK", getattr(d, "DELIVERED_MARK", None))
print("MODNAMES", list(d._MODNAMES))
print("ABS_ENTRIES", len([k for k in sys.modules if k.startswith("hermes_router")]))
"""

_BROKEN_PROBE = r"""
import importlib.util, sys, types
plugin = sys.argv[1]
pkg = types.ModuleType("hermes_plugins")
pkg.__path__ = []
sys.modules.setdefault("hermes_plugins", pkg)
spec = importlib.util.spec_from_file_location(
    "hermes_plugins.hermes_router", plugin + "/__init__.py",
    submodule_search_locations=[plugin])
mod = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = mod
spec.loader.exec_module(mod)
from hermes_plugins.hermes_router import shim as s
print(repr(s.BANNER_HEAD))
"""


def _run(code: str, plugin_dir: str, cwd: str):
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    return subprocess.run([sys.executable, "-c", code, plugin_dir],
                          cwd=cwd, env=env, capture_output=True, text=True,
                          timeout=180)


@pytest.mark.local_exec
def test_decision_and_shim_import_under_hermes_plugins_package(tmp_path):
    r = _run(_PROBE, PLUGIN_DIR, str(tmp_path))
    assert r.returncode == 0, r.stderr[-2000:]
    assert "BANNER_HEAD HERMES-ROUTER BANNER/1" in r.stdout, r.stdout
    assert "DELIVERED_MARK HERMES-ROUTER BANNER/1 impulse (decision)" in r.stdout
    assert "ABS_ENTRIES 0" in r.stdout, r.stdout
    assert "hermes_plugins.hermes_router.lanes.decision.lane" in r.stdout


@pytest.mark.local_exec
def test_negative_control_absolute_modnames_shim_raises(tmp_path):
    """Same probe, a shim whose owner names are absolute 'hermes_router.*': dies."""
    pkg = tmp_path / "broken" / "hermes_router"
    pkg.mkdir(parents=True)
    (pkg / "__init__.py").write_text("from . import shim\n")
    (pkg / "shim.py").write_text(
        "import sys as _sys\n"
        "class _S(type(_sys)):\n"
        "    def __getattr__(self, name):\n"
        "        for mn in ('hermes_router.owner',):\n"
        "            m = _sys.modules.get(mn)\n"
        "            if m is not None and name in m.__dict__:\n"
        "                return m.__dict__[name]\n"
        "        raise AttributeError(name)\n"
        "_sys.modules[__name__].__class__ = _S\n")
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    r = _run(_BROKEN_PROBE, str(pkg), str(cwd))
    assert r.returncode != 0
    assert "AttributeError: BANNER_HEAD" in r.stderr, r.stderr[-2000:]


def test_shim_modnames_are_package_relative():
    from hermes_router import debug_banner, decision

    root = "hermes_router"
    assert list(debug_banner._MODNAMES) == [
        root + ".pipeline.emit.provenance",
        root + ".pipeline.emit.banner",
    ]
    assert all(n.startswith(root + ".") for n in decision._MODNAMES)
    assert decision._ALIASES["_cfg"][0].startswith(root + ".")
