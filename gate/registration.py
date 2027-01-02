"""gate/registration.py — thin shim; the body is harness/hooks.py + harness/wiring.py.

M04-07G (S5 step 6): the registration module split in two —
`harness/wiring.py` (what the hub asks for at load: register, hub_getattr and
the seven port wirings) and `harness/hooks.py` (the hook-time delivery
decision chain). This path stays a `sys.modules` alias to harness/hooks.py
(the M04-02H pattern, lanes/registry.py's shape): every attribute read, every
monkeypatch and every source-reading test that names
`hermes_router.gate.registration.<name>` lands on ONE module object, so the
two namespaces cannot fork.

The ONE thing that stays here is the legacy-path alias install, because its
six api imports ARE the E8 edges the gate-no-api contract pins (ignore entries
E8 x6, G4 DIRECT_UPWARD_EDGE_PIN 8): harness may not import api
(harness-no-upward), and moving the import into the hub would burn those six
entries. It retires in M04-07H with the shim.
"""
from __future__ import annotations

import sys as _sys

from ..api import commands, commands_config, commands_diag  # noqa: F401
from ..api import commands_runtime, config_writer, router_tools  # noqa: F401
from ..core import canonical, config_access, decisions  # noqa: F401
from ..core import session_store, state, telemetry, usage_ledger  # noqa: F401

from ..harness import hooks as _impl  # noqa: F401 — aliased at the end

_ROOT_NAME = __package__.rsplit(".", 1)[0]


def install_legacy_aliases(root_name: str) -> None:
    """P1 legacy-path module aliases in sys.modules so EVERY import spelling
    of the moved modules keeps working (package attrs, `import
    hermes_router.X`, `from .X import Y`, monkeypatch string targets) — one
    shared module object per module (conftest Trap 5: single-namespace
    discipline). Registered at hub import, not lazily, so even attribute
    access before first use resolves identically. This is the back-compat
    shim; direct `hermes_router.core.X` imports are the new canonical
    spelling (see tools/rewrite_imports.py).
    """
    for _m in (canonical, config_access, decisions,
               session_store, state, telemetry, usage_ledger, config_writer,
               commands, commands_config, commands_diag, commands_runtime,
               router_tools):
        _sys.modules.setdefault(f"{root_name}.{_m.__name__.rsplit('.', 1)[-1]}", _m)


install_legacy_aliases(_ROOT_NAME)

_sys.modules[__name__] = _impl
