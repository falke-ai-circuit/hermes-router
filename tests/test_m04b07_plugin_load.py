"""M04B-07 pin — the plugin dir imports as hermes_plugins.hermes_router with
`hermes_router` NOT on sys.path.

The hermes directory-plugin loader (hermes_cli/plugins_loader.py::
_load_directory_module) imports a plugin dir as hermes_plugins.<slug> via
spec_from_file_location and does NOT put the plugin dir's parent on sys.path.
v6.35.4 died at load with "No module named 'hermes_router'" because S5 landed
module-scope absolute imports. This test loads the real plugin dir the same way
in a clean subprocess; the second test is the negative control: the same probe
over a package with one module-scope `from hermes_router...` import must fail.

When NOT to use: this pins the import shape only, not the plugin's behaviour.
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
    pass
pkg = types.ModuleType("hermes_plugins")
pkg.__path__ = []
sys.modules.setdefault("hermes_plugins", pkg)
spec = importlib.util.spec_from_file_location(
    "hermes_plugins.hermes_router", plugin + "/__init__.py",
    submodule_search_locations=[plugin])
mod = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = mod
spec.loader.exec_module(mod)
print("LOAD_OK", mod.__file__)
"""


def _run_probe(plugin_dir: str, cwd: str):
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    return subprocess.run([sys.executable, "-c", _PROBE, plugin_dir],
                          cwd=cwd, env=env, capture_output=True, text=True,
                          timeout=180)


@pytest.mark.local_exec
def test_plugin_loads_as_hermes_plugins_package_without_hermes_router_on_path(tmp_path):
    r = _run_probe(PLUGIN_DIR, str(tmp_path))
    assert r.returncode == 0, r.stderr[-2000:]
    assert "LOAD_OK" in r.stdout, r.stdout


@pytest.mark.local_exec
def test_negative_control_broken_shape_fails(tmp_path):
    """Same probe, a package with one module-scope absolute import: must die."""
    broken = tmp_path / "pkgdir" / "hermes_router"
    broken.mkdir(parents=True)
    (broken / "__init__.py").write_text(
        "from hermes_router.persona_card import profile_home\n")
    (broken / "persona_card.py").write_text("profile_home = ''\n")
    cwd = tmp_path / "cwd"
    cwd.mkdir()  # empty cwd: the plugin dir is NOT on sys.path
    r = _run_probe(str(broken), str(cwd))
    assert r.returncode != 0
    assert "No module named 'hermes_router'" in r.stderr, r.stderr[-2000:]
