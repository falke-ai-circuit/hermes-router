"""uncensored-router plugin — wiring for pre-router middleware + post-router hook.

Spec §5 (pre-router, llm_request middleware) + §6 (post-router,
transform_llm_output hook) + §6.1/§6.2 (shared state) + §9 (logging).

Register(ctx) wires:
  ctx.register_middleware("llm_request", on_llm_request)
  ctx.register_hook("transform_llm_output", on_transform_llm_output)

All errors are swallowed into no-op pass-through ({}/None) — a router failure
must never crash the agent turn (spec §5/§6 constraints).
"""
from __future__ import annotations

import copy
import json
import logging
import os
import threading
import time
from typing import Any, Dict, List, Optional

from . import classifier
from . import method_card
from . import persona_card
from . import router
from . import semantic_classifier
from . import refusal_doctrine
from .core import canonical
from .core import config_access  # noqa: F401 — re-export (single config accessor)
from .core import decisions  # noqa: F401 — re-export
from .core import session_store
from .core import state
from .core import telemetry
from .core import usage_ledger  # noqa: F401 — re-export
from .core.telemetry import _impl as _log_route  # moved impl (P1)


from . import anchor_chain
from . import anchor_exec
from . import complexity
from . import router_core
from .api import config_writer  # noqa: F401 — P3a: api/ move
from .api import commands  # noqa: F401
from .api import commands_config  # noqa: F401
from .api import commands_diag  # noqa: F401
from .api import commands_runtime  # noqa: F401
from .api import router_tools  # noqa: F401

# M04-07G (S5 step 6, E8): the registration body split into
# harness/wiring.py (load-time composition: register, hub_getattr, the seven
# port wirings) and harness/hooks.py (the hook-time delivery chain).
# M04-07H (S5 step 7): gate/registration.py is RETIRED. Its import path stays
# a sys.modules alias to harness/hooks.py (registered here, the M04-02H
# pattern) and the P1 legacy-path alias install moved HERE: the six api
# modules it aliases are the six api surfaces this composition root already
# imports (E8) — the six `gate.registration -> api.*` gate-no-api ignores are
# burned with the shim.
import sys  # noqa: E402

from .gate import orchestration as _orchestration  # noqa: E402,F401
from .gate import turn_close as _turn_close  # noqa: E402
from .harness import hooks as _hooks  # noqa: E402
from .harness import wiring as _wiring  # noqa: E402

#: the retired gate/registration.py import path — one shared module object
#: (`hermes_router.gate.registration.<name>` lands on harness/hooks.py), so
#: importlib consumers and `from ..gate.registration import X` keep working.
sys.modules.setdefault(__name__ + ".gate.registration", _hooks)


def install_legacy_aliases(root_name: str) -> None:
    """P1 legacy-path module aliases in sys.modules so EVERY import spelling
    of the moved modules keeps working (package attrs, `import
    hermes_router.X`, `from .X import Y`, monkeypatch string targets) — one
    shared module object per module (conftest Trap 5: single-namespace
    discipline). Registered at hub import, not lazily, so even attribute
    access before first use resolves identically. M04-07H (S5 step 7): moved
    from the retired gate/registration.py; the six api modules are the binds
    this composition root already holds.
    """
    for _m in (canonical, config_access, decisions,
               session_store, state, telemetry, usage_ledger, config_writer,
               commands, commands_config, commands_diag, commands_runtime,
               router_tools):
        sys.modules.setdefault(f"{root_name}.{_m.__name__.rsplit('.', 1)[-1]}", _m)


install_legacy_aliases(__name__)

# E8 composition root: the api surfaces and the gate turn-close hook are handed
# to the wiring from HERE — harness may not import api/gate (harness-no-upward).
_wiring.set_surfaces(commands=commands, router_tools=router_tools,
                     turn_close=_turn_close)

logger = logging.getLogger(__name__)

# Config (H4/P1): log-path ownership moved to core.telemetry; the hub keeps
# the names as aliases for back-compat patch targets.
DEFAULT_LOG_PATH = telemetry.DEFAULT_LOG_PATH
DEFAULT_LOG_MAX_BYTES = telemetry.DEFAULT_LOG_MAX_BYTES
DEFAULT_PENDING_TTL = 300

_LOG_LOCK = telemetry._LOG_LOCK


# Stage-2 (semantic) knobs — all reads go through _classification_cfg() so
# tests patch _cfg exactly like stage-1.

SEMANTIC_MIN_LEN_NO_OPENER = 400  # gate arm (b): short responses are cheap aux probes


# v3.2.2 render delivery cap — platform-seam cap on DELIVERED text only;
# generation budget untouched. Default 0 = no truncation (back-compat).

RENDER_TRUNCATION_MARKER = "\n\n[render truncated at platform limit]"


# R5 leg 1: PRE-lane taps/passes live in dispatcher_pre.py (thin re-exports;
# late-bound through it so plugin.* monkeypatches reach the moved code).

from . import dispatcher_knobs as _dispatcher_knobs
from . import dispatcher_pre as _dispatcher_pre  # noqa: E402
from . import route_gate as _route_gate  # noqa: E402


# R5 leg 2: POST-lane semantic family lives in dispatcher_post.py.

from . import dispatcher_post as _dispatcher_post  # noqa: E402

SEMANTIC_MIN_LEN_NO_OPENER = _dispatcher_post.SEMANTIC_MIN_LEN_NO_OPENER
_DECLINE_OPENERS = _dispatcher_post._DECLINE_OPENERS  # noqa: F401 — compat alias
_DECLINE_RE = None  # compiled lazily (kept for _gate_semantic compat)


SUBSTANCE_FRAME_ASK_CAP = _dispatcher_post.SUBSTANCE_FRAME_ASK_CAP
SUBSTANCE_FRAME_ASK_SUFFIX = _dispatcher_post.SUBSTANCE_FRAME_ASK_SUFFIX


# P3a: orchestrators + hub helpers live in harness/wiring.py (seam entries),
# harness/hooks.py (the guarded delivery chain) and gate/orchestration.py (the
# legacy lazy-export namespace, retires in M04-07H); re-bound here so the patch
# surface (plugin.<name>) is unchanged; every other moved name resolves through
# __getattr__ (lazy).
on_llm_request = _wiring.on_llm_request
on_llm_execution = _wiring.on_llm_execution
on_transform_llm_output = _hooks.on_transform_llm_output
on_transform_terminal_output = _wiring.on_transform_terminal_output


def __getattr__(name: str):
    """P3a lazy export — see harness/wiring.hub_getattr."""
    return _wiring.hub_getattr(name)


def register(ctx) -> None:
    """Wire hooks + middleware + tools — see harness/wiring.register."""
    return _wiring.register(ctx)


# ---- M04-07G (S5 step 6, E8): upward-module injection + port wiring ---------
# harness may not IMPORT features/lanes/passes (harness-no-upward, M04-07FE):
# the composition root imports the nine upward modules the port adapters and
# the delivery chain read and hands them to harness/wiring.py. Does not run
# until the hub is populated, so a feature/lane module that reads the hub at
# its own import time resolves every name it expects.
from .features.detection import declaration as _f_declaration  # noqa: E402
from .features.detection import attestation as _f_attestation  # noqa: E402
from .features.detection import domain_gate as _f_domain_gate  # noqa: E402
from .features.banners import frame as _f_frame  # noqa: E402
from .features.banners import turn_record as _f_turn_record  # noqa: E402
from .features.envelope import unified as _f_unified  # noqa: E402
from .lanes import builtins as _l_builtins  # noqa: E402
from .lanes.frontier import consult as _l_consult  # noqa: E402
from .passes import dispatcher_pre as _p_dispatcher_pre  # noqa: E402

_wiring.set_upward_ports({
    "declaration": _f_declaration,
    "attestation": _f_attestation,
    "domain_gate": _f_domain_gate,
    "frame": _f_frame,
    "turn_record": _f_turn_record,
    "unified": _f_unified,
    "builtins": _l_builtins,
    "consult": _l_consult,
    "dispatcher_pre": _p_dispatcher_pre,
    "dispatcher_post": _dispatcher_post,
})

# the seven composition-root port wirings, once per load
_wiring.install_ports()
