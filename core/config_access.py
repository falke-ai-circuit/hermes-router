# config_access.py — SINGLE config accessor for hermes_router (v3.8 step 2).
#
# Replaces the 6+ independent config readers that had drifted:
#   __init__._cfg (no co-located fallback, no cache)
#   debug_banner._banner_section (fallback + cache, but a dead code path bug:
#       the `global`/cache-update block was unreachable)
#   provenance_footer._config_section (fallback + .update() cache that MERGES
#       stale keys across profiles)
#   decision_head._decision_head_cfg (load_config only — blind to profile
#       co-located config; the 2026-09-07 L0-pinning bug class)
#   anchor_chain (load_config only for section + providers)
#   persona_card (load_config only, no fallback)
#
# Canonical read order (2026-09-09 consolidation):
#   1. hermes_cli.config.load_config() → section "hermes_router"
#   2. profile-co-located <plugin_root>/../config.yaml (same keys) — rescues
#      profile gateways whose process-level load_config resolves the global
#      home (the 2026-09-07 live-caught failure)
#   3. last-good in-process cache (thread executors may lose the profile
#      context mid-turn)
#
# Legacy-section note (P0.5, 2026-10-07): the legacy config section and the
# R10-6 key-merge fallback are DELETED. The legacy sections were purged from
# every profile config fleet-wide (parity-proven merge into the canonical
# section; pre-purge backups at /opt/data/tmp/backup_*_config_pre_purge.yaml),
# so the fallback had no reachable input. The canonical-first read order and
# the 3-tier resolution + cache semantics are unchanged.
#
# Caching: mtime-keyed on the co-located yaml (edits land on next read with
# no bounce). load_config() is called fresh each time (Hermes core already
# mtime-caches internally).
#
# Never raises. Returns {} on total miss — every caller already handles {}.
import os
from typing import Any, Dict, Optional

_SECTION_KEYS = ("hermes_router",)

_cache: Dict[str, Any] = {"mtime": None, "path": None, "section": None}


def config_path() -> str:
    """Path of the ACTIVE profile config.yaml.

    Order: the profile this plugin instance physically lives inside first (by
    construction that IS the active profile), then hermes_cli's resolved path,
    then hermes_constants/HERMES_HOME. Never raises.

    Co-located first is a portability requirement, not a preference: on a
    standard multi-profile install HERMES_HOME sits at the ROOT and hermes_cli
    resolves the root config, so a plugin that trusts it reads a file that says
    nothing about the profile it is running inside. Every lane key then reads as
    missing and the lanes stay silently off.
    """
    co = _coLocatedPath()
    if co:
        return co
    try:
        from hermes_cli.config import CONFIG_PATH  # preferred: resolved path

        return str(CONFIG_PATH)
    except Exception:  # noqa: BLE001
        pass
    try:
        from hermes_cli import config as hc

        for attr in ("config_path", "_config_path", "get_config_path"):
            val = getattr(hc, attr, None)
            if callable(val):
                return str(val())
            if isinstance(val, (str, os.PathLike)):
                return str(val)
    except Exception:  # noqa: BLE001
        pass
    co = _coLocatedPath()
    if co:
        return co
    try:
        import hermes_constants

        return os.path.join(str(hermes_constants.get_hermes_home()), "config.yaml")
    except Exception:  # noqa: BLE001
        return os.path.join(os.environ.get("HERMES_HOME") or os.path.expanduser("~/.hermes"),
                            "config.yaml")


def load_full_config() -> Optional[Dict[str, Any]]:
    """Whole-config read via hermes_cli.config.load_config (R23 leg 2 — the
    writer surface's single sanctioned seam). Returns None ONLY when
    hermes_cli.config is unavailable (ImportError) — any resolution error
    propagates to the caller, matching the pre-move try/except shape.
    Returns the dict when load_config() yields a dict, else None (caller
    falls back to reading the resolved path directly)."""
    try:
        from hermes_cli.config import load_config
    except ImportError:
        return None
    cfg = load_config()
    return cfg if isinstance(cfg, dict) else None


def _coLocatedPath() -> Optional[str]:
    """config.yaml co-located with this plugin instance, or None. Never raises."""
    try:
        import os

        # Walk up to the directory NAMED "plugins" -- its parent is the profile
        # root. Counting dirname() calls was wrong: this module lives in
        # <profile>/plugins/hermes_router/core/, so two dirnames landed on
        # <profile>/plugins and the co-located rescue resolved a path that never
        # exists. It was dead code on every install, unnoticed while load_config
        # happened to answer the right profile -- and on a standard
        # multi-profile install load_config answers the ROOT config, so every
        # lane key read as missing and the lanes stayed silently off.
        here = os.path.abspath(__file__)
        profile_root = None
        while True:
            parent = os.path.dirname(here)
            if parent == here:
                break
            here = parent
            if os.path.basename(here) == "plugins":
                profile_root = os.path.dirname(here)
                break
        if profile_root is None:
            return None
        cand = os.path.join(profile_root, "config.yaml")
        # Only accept it when it EXISTS. A plugin checked out into a shared
        # plugins/ directory otherwise resolves the config to that shared parent
        # -- a path that is not a profile at all. Returning a path that cannot be
        # read made every read silently empty and looked, from the outside, like a
        # profile with no configuration.
        return cand if os.path.isfile(cand) else None
    except Exception:  # noqa: BLE001
        return None


def _yaml_mod():
    """m58 canary portability: the yaml module under EITHER import name.
    Hermes containers ship `hermes_yaml` (the ruamel 1.1-policy shim) and no
    pyyaml, so `import yaml` fails there and every yaml-reading accessor
    silently returned {} — the canary's `agent_model()` read '' while the
    config carried model.default. stdlib pyyaml first (dev machines), the
    hermes shim second (containers has the same safe_load contract).
    None when neither exists. Never raises."""
    try:
        import yaml  # type: ignore[import-untyped]

        return yaml
    except Exception:  # noqa: BLE001
        pass
    try:
        import hermes_yaml  # type: ignore[import-untyped]

        return hermes_yaml
    except Exception:  # noqa: BLE001
        return None


def _read_yaml(path: str) -> Dict[str, Any]:
    """Parse a yaml config file, return the router section or {}. Never raises.
    mtime-keyed cache: edits land on the next read with no bounce."""
    try:
        import os

        yaml = _yaml_mod()
        if yaml is None:
            return {}
        st = os.stat(path)
        if (_cache["path"] == path and _cache["mtime"] == st.st_mtime
                and isinstance(_cache["section"], dict) and _cache["section"]):
            return dict(_cache["section"])
        with open(path, "r", encoding="utf-8") as fh:
            cfg = yaml.safe_load(fh) or {}
        section: Dict[str, Any] = {}
        for key in _SECTION_KEYS:
            sec = cfg.get(key)
            if isinstance(sec, dict) and sec and not section:
                section = sec
        _cache["path"] = path
        _cache["mtime"] = st.st_mtime
        _cache["section"] = dict(section)
        return dict(section)
    except Exception:  # noqa: BLE001
        return {}



def router_section() -> Dict[str, Any]:
    """The plugin's config section ("hermes_router").
    Single canonical reader for the whole plugin. Never raises."""
    # 1. process-level config (Hermes core, mtime-cached internally)
    section: Optional[Dict[str, Any]] = None
    try:
        from hermes_cli.config import load_config

        cfg = load_config()
        if isinstance(cfg, dict):
            for key in _SECTION_KEYS:
                sec = cfg.get(key)
                if isinstance(sec, dict) and sec:
                    section = sec
                    break
    except Exception:  # noqa: BLE001
        section = None
    if isinstance(section, dict) and section:
        _cache["section"] = dict(section)
        _cache["path"] = None  # process-level read wins; drop stale yaml key
        return dict(section)
    # 2. profile-co-located yaml (mtime-keyed cache; fresh read on edit)
    p = _coLocatedPath()
    if p:
        sec2 = _read_yaml(p)
        if sec2:
            return sec2
    # 3. last-good cache (thread executors, transient read failures)
    if isinstance(_cache["section"], dict) and _cache["section"]:
        return dict(_cache["section"])
    return {}


def sub_block(name: str) -> Dict[str, Any]:
    """A named sub-block of the router section (complexity, decision_head,
    anchor_chain, ...). {} on miss. Never raises.

    M23-01: a GROUPED block name (classify) resolves first and falls back to
    the legacy block name (classification) while profiles still carry it, so
    a caller can ask for the schema name and still see a pre-M23 config."""
    try:
        section = router_section()
        block = section.get(name)
        if isinstance(block, dict) and block:
            return dict(block)
        try:
            from . import schema

            legacy_name = schema.BLOCK_ALIASES.get(str(name))
        except Exception:  # noqa: BLE001
            legacy_name = None
        if legacy_name:
            fallback = section.get(legacy_name)
            if isinstance(fallback, dict) and fallback:
                return dict(fallback)
        return dict(block) if isinstance(block, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def legacy_router_section() -> Dict[str, Any]:
    """R22 (spec r22_two_tier_detection_spec.md): the LEGACY
    uncensored_router section read path — some configs still carry the
    detection block nested under the legacy section name. Owned HERE (single
    accessor doctrine; test_a/test_d carve-out). {} on miss. Never raises."""
    try:
        from hermes_cli.config import load_config

        cfg = load_config()
        if isinstance(cfg, dict):
            sec = cfg.get("uncensored_router")
            if isinstance(sec, dict) and sec:
                return dict(sec)
    except Exception:  # noqa: BLE001
        pass
    try:
        _y = _yaml_mod()
        if _y is None:
            return {}
        p = _coLocatedPath()
        if not p:
            return {}
        with open(p, "r", encoding="utf-8") as fh:
            cfg = _y.safe_load(fh) or {}
        sec = cfg.get("uncensored_router") if isinstance(cfg, dict) else None
        return dict(sec) if isinstance(sec, dict) and sec else {}
    except Exception:  # noqa: BLE001
        return {}


def legacy_sub_block(name: str) -> Dict[str, Any]:
    """A named sub-block of the LEGACY section (detection, ...). {} on miss."""
    try:
        block = legacy_router_section().get(name)
        return dict(block) if isinstance(block, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def agent_model() -> str:
    """R19.17 ADDENDUM: the AGENT's current model, resolved at call time
    from the profile's top-level Hermes config (model.default / model) —
    the same model the agent itself runs on. NEVER a cached constant: each
    call re-reads the config (mtime-cheap) so future model changes
    propagate automatically with no stale-literal rot (the exact bug this
    kills: 12 configs carried dead meituan/longcat-2.0:free for weeks).
    Never raises; "" on any miss (callers fail-open)."""
    try:
        import os

        _y = _yaml_mod()
        if _y is None:
            return ""
        path = _coLocatedPath()
        if not path or not os.path.exists(path):
            return ""
        with open(path, "r", encoding="utf-8") as fh:
            cfg = _y.safe_load(fh) or {}
        m = cfg.get("model")
        if isinstance(m, dict):
            return str(m.get("default") or m.get("model") or "").strip()
        if isinstance(m, str):
            return m.strip()
        return ""
    except Exception:  # noqa: BLE001 — fail-open empty
        return ""


def agent_provider() -> str:
    """m57: the host's OWN active main-model provider — model.provider from
    the profile's top-level Hermes config, resolved at call time (same
    freshness contract as agent_model()). '' on any miss (callers fail-open
    to their own default). Never raises."""
    try:
        import os

        _y = _yaml_mod()
        if _y is None:
            return ""
        path = _coLocatedPath()
        if not path or not os.path.exists(path):
            # process-level config (hermes_cli) as the fresh-host fallback
            try:
                from hermes_cli.config import load_config

                cfg = load_config()
                if isinstance(cfg, dict):
                    m = cfg.get("model")
                    if isinstance(m, dict):
                        return str(m.get("provider") or "").strip()
                    if isinstance(m, str):
                        return ""
            except Exception:  # noqa: BLE001
                pass
            return ""
        with open(path, "r", encoding="utf-8") as fh:
            cfg = _y.safe_load(fh) or {}
        m = cfg.get("model")
        if isinstance(m, dict):
            return str(m.get("provider") or "").strip()
        return ""
    except Exception:  # noqa: BLE001 — fail-open empty
        return ""


def provider_overlay_base_url(name: str) -> str:
    """m57: the host's own provider OVERLAY base for `name` — the SAME
    resolution Hermes core itself applies (hermes_cli.providers overlays are
    the one sanctioned hermes_cli import surface in this tree; this module
    owns it, callers never import hermes_cli directly — P4 gate A2).
    '' when the overlay table is unavailable or the provider has no
    base_url_override. Never raises."""
    try:
        from hermes_cli.providers import HERMES_OVERLAYS

        overlay = HERMES_OVERLAYS.get(str(name or "").strip().lower())
        if overlay is None:
            return ""
        return str(getattr(overlay, "base_url_override", "") or "").strip()
    except Exception:  # noqa: BLE001 — resolution must never raise
        return ""


def core_runtime_provider() -> Dict[str, Any]:
    """m58-CORRECTION: the host's resolved MAIN runtime from Hermes core —
    hermes_cli.runtime_provider.resolve_runtime_provider, the exact seam the
    agent itself uses to dial. Owned HERE (config_access is the one
    sanctioned hermes_cli import surface, P4 gate A2); callers
    (core/provider_derivation, aux_endpoint, anchor_chain) never import
    hermes_cli directly. {} when core resolves nothing or core is absent.
    Never raises."""
    try:
        from hermes_cli.runtime_provider import resolve_runtime_provider

        rt = resolve_runtime_provider()
        return rt if isinstance(rt, dict) else {}
    except Exception:  # noqa: BLE001 — core absent/failed -> fail open
        return {}


def sub_block_alias(*names: str) -> Dict[str, Any]:
    """R19.13 reflex modularization: FIRST non-empty named sub-block wins —
    used so hermes_router.reflex may alias the legacy decision block
    (reflex first, decision fallback; no config migration required of
    existing profiles). {} on miss. Never raises."""
    try:
        for name in names:
            block = sub_block(name)
            if isinstance(block, dict) and block:
                return block
        return {}
    except Exception:  # noqa: BLE001
        return {}


def providers_custom() -> Dict[str, Any]:
    """Top-level providers.custom block (NOT under hermes_router — Hermes
    core providers, read from process config only; no co-located fallback
    because provider credentials are fleet-level). Never raises."""
    try:
        from hermes_cli.config import load_config

        cfg = load_config()
        providers = (cfg or {}).get("providers") if isinstance(cfg, dict) else None
        custom = (providers or {}).get("custom") if isinstance(providers, dict) else None
        return custom if isinstance(custom, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


# -----------------------------------------------------------------------
# Typed get() + load-time validation (P4, proposal §2.3)
# -----------------------------------------------------------------------

_MISSING = object()

# M24-02: provider URL TAILS. These literals are DEFAULTS only — a profile that
# sets providers.<name>.chat_path / providers.<name>.models_path wins. Same
# rule as M24-01's base URLs: silent config keeps the exact previous bytes.
PROVIDER_CHAT_PATH_DEFAULT = "/chat/completions"
PROVIDER_MODELS_PATH_DEFAULT = "/models"


def provider_path(name: str, kind: str,
                  default: str = PROVIDER_CHAT_PATH_DEFAULT) -> str:
    """providers.<name>.<kind> — a provider URL TAIL (chat_path / models_path)
    — or the literal default when config is silent.

    M24-02, same shape as M24-01's base URLs: the literal is the DEFAULT, never
    the authority. A profile that names a tail wins; every profile that does not
    gets exactly the URL bytes it got before this change. A tail is normalized
    to one leading slash and no trailing one (so "chat/completions/" reads
    correctly), and an empty value falls back to the default. Fails to the
    default on any read error. Never raises.
    """
    try:
        value = str(get(f"providers.{name}.{kind}", default) or "").strip()
    except Exception:  # noqa: BLE001 — config read must never break a call
        return default
    if not value:
        return default
    value = "/" + value.lstrip("/")
    return value.rstrip("/") or default


# M24-03: provider KEY-ENV NAMES — the literal that names the environment
# variable holding a provider key ("NOUS_API_KEY"). These are DEFAULTS only, the
# same rule as M24-01 base URLs and M24-02 URL tails: a profile that sets
# providers.<name>.key_env wins, a silent profile resolves the exact name the
# code literal held. Declared here so the whole provider surface is one table.
PROVIDER_KEY_ENV_DEFAULTS: Dict[str, str] = {
    "nous": "NOUS_API_KEY",
    "openrouter": "OPENROUTER_API_KEY",
    "typesafe": "TYPESAFE_API_KEY",
    "venice": "VENICE_API_KEY",
    "minimax": "MINIMAX_API_KEY",
}


def provider_key_env(name: str, default: str = "") -> str:
    """providers.<name>.key_env — the NAME of the env var holding this
    provider's key — or the code literal default when config is silent.

    M24-03: the literal is the DEFAULT, never the authority. `default` is the
    caller's own literal (so the call site stays readable); when it is empty the
    shared table above supplies it. An empty/blank configured value falls back to
    the default — a profile must never end up looking for a key in an env var
    with no name. Fails to the default on any read error. Never raises.
    """
    fallback = (str(default or "").strip()
                or PROVIDER_KEY_ENV_DEFAULTS.get(str(name or "").strip().lower(), ""))
    try:
        value = str(get(f"providers.{name}.key_env", fallback) or "").strip()
    except Exception:  # noqa: BLE001 — config read must never break a call
        return fallback
    return value or fallback


# M24-04: provider HOST TABLES — the hostnames used to RECOGNISE a provider in
# free text (bypass detection) or in an endpoint URL (banner provider cells).
# Same rule as M24-01 base URLs, M24-02 URL tails and M24-03 key-env names: a
# profile that sets providers.<name>.hosts WINS; a silent profile matches the
# exact hostnames the code literals held. Matching is substring, so a bare
# parent form also covers its subdomains.
PROVIDER_HOST_DEFAULTS: Dict[str, tuple] = {
    "nous": ("inference-api.nousresearch.com",),
    "openrouter": ("openrouter.ai",),
    "venice": ("api.venice.ai",),
    "typesafe": ("api.typesafe.ai",),
    "abliteration": ("api.abliteration.ai", "abliteration.ai"),
}

# The recognition ORDER the banner lanes ship: a host is claimed by the FIRST
# provider in this list that lists it, so the order is part of the contract.
PROVIDER_HOST_ORDER: tuple = ("openrouter", "nous", "venice", "typesafe")


def provider_hosts(name: str, default: tuple = ()) -> tuple:
    """providers.<name>.hosts — the hostnames that RECOGNISE this provider — or
    the code literal default when config is silent.

    M24-04, same shape as M24-01/02/03: the literal is the DEFAULT, never the
    authority. `default` is the caller's own literal list (so a call site that
    needs a narrower or wider recognition set keeps it); when it is empty the
    shared table above supplies the shipped list. A profile value may be a list
    of hostnames or a single hostname string; blanks are dropped and an
    empty/absent/wrong-typed value falls back to the default, so a provider can
    never silently lose every host that identifies it. Never raises.
    """
    try:
        fallback = tuple(str(h).strip() for h in (default or ())
                         if str(h).strip())
        if not fallback:
            fallback = tuple(PROVIDER_HOST_DEFAULTS.get(
                str(name or "").strip().lower(), ()))
        value = get(f"providers.{name}.hosts", None)
        if isinstance(value, str):
            value = [value]
        if not isinstance(value, (list, tuple)):
            return fallback
        hosts = tuple(str(h).strip() for h in value
                      if isinstance(h, str) and str(h).strip())
        return hosts or fallback
    except Exception:  # noqa: BLE001 — config read must never break a call
        return tuple(default or ())


def provider_host_pairs(order: tuple = (), defaults: Any = None) -> tuple:
    """(hostname, provider_name) pairs, config-resolved, in recognition order.

    M24-04: the ONE builder behind every host table, so the banner lanes and the
    bypass detector read the same providers.<name>.hosts values instead of three
    drifting copies of the same literals. `order` defaults to the shipped banner
    order; `defaults` is a {provider: literal hosts} map of DEFAULTS (the shared
    table when omitted). Never raises — an unreadable config yields the literals.
    """
    try:
        names = tuple(order or PROVIDER_HOST_ORDER)
        table = defaults if isinstance(defaults, dict) else None
        pairs = []
        for name in names:
            key = str(name).strip()
            literal = tuple((table or {}).get(key, ()))
            for host in provider_hosts(key, literal):
                pairs.append((host, key))
        return tuple(pairs)
    except Exception:  # noqa: BLE001 — config read must never break a call
        return ()


def _walk(section: Dict[str, Any], path: str) -> Any:
    """Walk a dotted path through the router section. Returns _MISSING when
    any segment is absent/non-dict (leaf values may legitimately be None)."""
    parts = str(path).split(".")
    node: Any = section
    for part in parts:
        if not isinstance(node, dict):
            return _MISSING
        node = node.get(part, _MISSING)
        if node is _MISSING:
            return _MISSING
    return node


def _type_ok(value: Any, expected: Any) -> bool:
    # A tuple means "either of these". Used where the code genuinely supports
    # both shapes -- debug_banner takes a legacy bool OR a 0-3 int level, and the
    # validator was calling the int form a type mismatch while the reader handled
    # it happily. A foreign install setting the documented int got a warning
    # telling it the value was wrong.
    if isinstance(expected, tuple):
        return any(_type_ok(value, e) for e in expected)
    if expected is bool:
        return isinstance(value, bool)
    if expected is int:
        return isinstance(value, int) and not isinstance(value, bool)
    if expected is float:
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return isinstance(value, expected)


_MISSING_KEY_SEEN: set = set()


def _note_missing_key_once(path: str, telemetry) -> None:
    """Emit `config_key_missing` at most once per path per process. Never
    raises; the typed default is returned by the caller either way."""
    try:
        key = str(path or "")
        if not key or key in _MISSING_KEY_SEEN:
            return
        _MISSING_KEY_SEEN.add(key)
        telemetry.log_route("config_key_missing", path=key, once=True)
    except Exception:  # noqa: BLE001 — telemetry never breaks a config read
        pass


def get(path: str, default: Any = None) -> Any:
    """Typed config read — THE read primitive (proposal §2.3).

    Validates `path` against core/schema.SCHEMA. On missing key: emits a
    `config_key_missing` telemetry row and returns the SCHEMA typed default
    (never silently None). On type mismatch: emits a `config_key_type_mismatch`
    row and returns the typed default. On explicit None with nullable=True:
    returns None (no row). Never raises.

    M23-01 ALIAS STEP (compatibility is the hard part): an OLD name resolves to
    its grouped path first (enabled -> operator.enabled). The grouped path is
    read first, then the deployed old spelling, so a profile can be on either
    schema — or half-migrated — and the read still lands. The old names stay
    declared, so nothing is removed in v1.
    """
    try:
        from . import telemetry

        try:
            from . import schema as _schema
        except Exception:  # noqa: BLE001
            _schema = None

        requested = str(path)
        target = requested
        if _schema is not None:
            try:
                target = _schema.canonical_path(requested)
            except Exception:  # noqa: BLE001
                target = requested
        k = telemetry_key(target)
        if k is None:
            # an old key that is declared but not aliased (or a legacy leaf)
            k = telemetry_key(requested)
            target = requested
        if k is None:
            telemetry.log_route("config_key_unknown", path=path)
            return default
        section = router_section()
        value = _walk(section, target)
        vk = k  # the key whose type/default/nullable applies to the value read
        if value is _MISSING and target != requested:
            # caller used the old name; the profile may still be on it. The OLD
            # key's declared type governs here — a v1 key whose shape is not a
            # pure rename (anchor_chain.primary is a dict, anchor.primary is a
            # str) must keep reading exactly as it did before M23.
            value = _walk(section, requested)
            if value is not _MISSING:
                vk = telemetry_key(requested) or k
        if value is _MISSING and _schema is not None:
            try:
                for legacy in _schema.legacy_paths(target):
                    if legacy == requested:
                        continue
                    value = _walk(section, legacy)
                    if value is not _MISSING:
                        # grouped caller, deployed old spelling: the GROUPED
                        # key's type governs, so a shape mismatch surfaces as a
                        # type row instead of leaking into a str consumer.
                        break
            except Exception:  # noqa: BLE001
                pass
        if value is _MISSING:
            # A missing key is a property of the profile's config, not an
            # event of this read. Logging it on EVERY read let one absent key
            # (`budgets.completion_audit.max_tokens`, absent from all 11
            # profiles) flood the route log at one row per turn — which is what
            # buried the disappearance of the completion-audit gate itself for
            # six weeks. Once per key per process is signal; every read is fog.
            _note_missing_key_once(path, telemetry)
            return default if default is not None else vk.default
        if value is None and vk.nullable:
            return None
        if not _type_ok(value, vk.type):
            _exp = (vk.type if isinstance(vk.type, tuple)
                    else (vk.type,))
            telemetry.log_route("config_key_type_mismatch", path=path,
                                type=_type_name(value),
                                expected="/".join(t.__name__ for t in _exp))
            return default if default is not None else vk.default
        return value
    except Exception:  # noqa: BLE001 — config read must never raise
        return default


def telemetry_key(path: str) -> Any:
    """SCHEMA key lookup — split out so callers/tests can probe the
    inventory without triggering a read. Never raises."""
    try:
        from . import schema

        return schema.key(path)
    except Exception:  # noqa: BLE001
        return None


# ---------------------------------------------------------------------------
# M56 — config-authoritative resolution (require)
# ---------------------------------------------------------------------------
class ConfigRequiredMissing(Exception):
    """A model/endpoint/key-name was REQUIRED and config did not supply one.

    Carries the dotted `path` and a short operator `hint`, so a lane can name
    exactly what to add instead of surfacing a bare None or an invented
    literal. Callers convert this into their own lane-level reason
    (`model_config_missing` / `endpoint_config_missing` /
    `key_config_missing`) — see §4 of the M56 spec for the vocabulary.
    """

    def __init__(self, path: str, hint: str = "") -> None:
        self.path = str(path)
        self.hint = str(hint)
        super().__init__("required config key missing: %s" % self.path)


class ConfigInvalid(Exception):
    """Load-time refusal: required keys are missing under strict_config.

    Raised as ONE exception naming EVERY missing key (not the first), so an
    operator fixes the config in one pass. The plugin refuses to register.
    """

    def __init__(self, missing, violations=None) -> None:
        self.missing = tuple(missing or ())
        # M56: `violations` is the COUNT from validate_config() (an int), not a
        # list. `tuple(violations or ())` raised TypeError on every strict
        # refusal, which the blanket `except Exception` in validate_config then
        # swallowed — so `strict_config: true` was silently inert. Accept both
        # shapes; never let constructing the refusal be what fails.
        if isinstance(violations, int):
            self.violations = violations
        else:
            try:
                self.violations = tuple(violations or ())
            except TypeError:
                self.violations = 0
        super().__init__(
            "config invalid (strict_config): %d required key(s) missing: %s"
            % (len(self.missing), ", ".join(self.missing) or "-"))


def _hint_for(k: Any) -> str:
    """Operator-facing hint for a required key. Never raises."""
    try:
        hint = "set %s in the hermes_router config section" % getattr(k, "path", "")
        _sent = getattr(k, "allow_sentinel", frozenset())
        if _sent:
            hint += " (or the sentinel: %s)" % ", ".join(sorted(_sent))
        return hint
    except Exception:  # noqa: BLE001
        return ""


def _resolve_derived(k: Any) -> Any:
    """Resolve a `derive`-carrying key through its EXISTING derivation.

    Returns _MISSING when the derivation is unknown or yields nothing. The
    derivation is the same function the pre-M56 code called, so a silent
    profile keeps byte-identical behaviour; nothing is cached back into config.
    Never raises.
    """
    try:
        name = str(getattr(k, "derive", "") or "")
        if not name:
            return _MISSING
        if name == "host_provider_endpoint":
            from . import provider_derivation

            base = str(provider_derivation.host_provider_endpoint()[0] or "").strip()
            return base if base else _MISSING
        return _MISSING
    except Exception:  # noqa: BLE001
        return _MISSING


def require(path: str) -> Any:
    """The value at `path`, or ConfigRequiredMissing(path, hint).

    Uses the SAME resolution path as get() — aliases, grouped spellings,
    sentinels and derivations behave identically — but a value that is
    absent/blank is an ERROR rather than a typed default. This is the seam
    that makes config authoritative: no caller can silently substitute a
    literal for a value the operator was supposed to supply.

    A sentinel is a legitimately-present answer (`auto` names a procedure, not
    a model) and is returned verbatim. Never returns None; never caches.
    """
    k = telemetry_key(path)
    if k is None:
        # Unknown path: get() would log config_key_unknown and hand back a
        # default. A required read of an undeclared key is a bug, so it fails
        # the same way — loudly, with the path named.
        raise ConfigRequiredMissing(path, "key is not declared in core/schema.py")

    value = get(path)
    # A sentinel is simply one of the acceptable present values: `auto` names a
    # procedure, so it is an ANSWER (returned verbatim), never absence. The
    # check below is therefore "is it present", and sentinels get no special
    # coercion on the way out.
    if value is not None and str(value).strip():
        return value
    derived = _resolve_derived(k)
    if derived is not _MISSING:
        return derived
    raise ConfigRequiredMissing(path, _hint_for(k))


def required_paths() -> tuple:
    """Every SCHEMA path declared required=True, in declaration order."""
    try:
        from . import schema

        return tuple(k.path for k in schema.SCHEMA if getattr(k, "required", False))
    except Exception:  # noqa: BLE001
        return ()


def missing_required() -> tuple:
    """Every required path whose value is absent/blank. Never raises.

    Used by load validation: `strict_config: true` turns a non-empty tuple
    into one ConfigInvalid naming them all; `false` emits one
    `config_key_missing` row per key with severity=error and load proceeds.
    """
    out = []
    for p in required_paths():
        try:
            require(p)
        except ConfigRequiredMissing:
            out.append(p)
        except Exception:  # noqa: BLE001 — an unexpected read failure is not silent
            out.append(p)
    return tuple(out)


def enforce_strict_config() -> None:
    """Raise ConfigInvalid when `strict_config: true` and required keys are gone.

    Deliberately separate from validate_config() so the REGISTRATION decision
    can call it OUTSIDE the isolate(..., on_fail="pass") wrapper: isolate is
    there so a diagnostics pass never breaks registration, but this check IS
    the registration decision — swallowing it would make strict_config a
    logging preference instead of a refusal.

    Never raises when strict_config is false. Returns None otherwise.
    """
    try:
        strict = bool(get("strict_config", False))
    except Exception:  # noqa: BLE001 — unreadable config is not "strict"
        strict = False
    if not strict:
        return
    missing = missing_required()
    if missing:
        raise ConfigInvalid(missing)


def _type_name(value: Any) -> str:
    try:
        return type(value).__name__
    except Exception:  # noqa: BLE001
        return "?"


# R34-6: the nested anchor_chain keys that make up the LIVE shape. When any
# of them is present the block is on the nested schema and the legacy flat
# leaves are simply not part of it.
_ANCHOR_CHAIN_NESTED_KEYS = ("primary", "models", "pricing", "judge",
                             "daily_cap_usd")


def _nested_anchor_chain(section: Dict[str, Any]) -> bool:
    """True when the anchor_chain block uses the nested shape. Never raises."""
    try:
        block = section.get("anchor_chain")
        if not isinstance(block, dict):
            return False
        return any(k in block for k in _ANCHOR_CHAIN_NESTED_KEYS)
    except Exception:  # noqa: BLE001
        return False


def validate_config() -> int:
    """LOAD-TIME VALIDATION pass (proposal §2.3 best-practice adjustment):
    validate the whole resolved section once at plugin load — one telemetry
    row per schema violation (missing key / type mismatch), so a drifted
    config surfaces as a log row at boot instead of a silent None mid-turn.
    Returns the violation count. Never raises.

    M56 §3: this pass now HONOURS `strict_config`.
      * true  -> collect every missing REQUIRED key and raise one ConfigInvalid
                 naming them all (the plugin refuses to register). This is the
                 SEV-1 path: a config that cannot name a model must not boot.
      * false -> emit one `config_key_missing` row per required key with
                 severity=error, count it as a violation, and LET LOAD PROCEED
                 (legacy behaviour; required-ness ships dark).
    """
    violations = 0
    try:
        from . import schema
        from . import telemetry

        section = router_section()
        if not isinstance(section, dict):
            return 0
        _nested_anchor = _nested_anchor_chain(section)
        for k in schema.SCHEMA:
            try:
                # R34-6: a legacy flat leaf superseded by the live nested
                # block is NOT a violation — the profile simply uses the
                # nested shape. Real drift inside the nested keys still warns.
                # M23-01: the marker moved from legacy_of (which now records
                # what a NEW grouped key replaces) to superseded_by; the
                # legacy_of form is still honoured for Keys built elsewhere.
                _superseded = (getattr(k, "superseded_by", "")
                               or getattr(k, "legacy_of", ""))
                if _superseded == "anchor_chain" and _nested_anchor:
                    continue
                value = _walk(section, k.path)
                if value is _MISSING:
                    # A wholly-absent parent block is a profile that simply
                    # hasn't tuned that section — NOT a violation (every
                    # missing key still gets its typed default via get()).
                    # A PARTIAL block (parent present, leaf missing) IS a
                    # violation — the operator set the block and dropped a
                    # key it expects.
                    parent = _walk(section, k.path.rsplit(".", 1)[0]) \
                        if "." in k.path else _MISSING
                    if "." not in k.path or parent is not _MISSING:
                        telemetry.log_route("config_key_missing", path=k.path,
                                            at="load_validation")
                        violations += 1
                    continue
                if value is None and k.nullable:
                    continue
                if not _type_ok(value, k.type):
                    telemetry.log_route("config_key_type_mismatch", path=k.path,
                                        type=_type_name(value),
                                        expected=k.type.__name__,
                                        at="load_validation")
                    violations += 1
            except Exception:  # noqa: BLE001 — per-key isolation
                violations += 1
        # M56 §3 — required keys, gated by `strict_config`.
        #   true  -> ONE ConfigInvalid naming every missing key (refuse to load)
        #   false -> one severity=error row per key, counted, load proceeds
        _missing = missing_required()
        if _missing:
            _strict = False
            try:
                _strict = bool(get("strict_config", False))
            except Exception:  # noqa: BLE001 — a failed read is not "strict"
                _strict = False
            if _strict:
                raise ConfigInvalid(_missing, violations=violations)
            for _mp in _missing:
                try:
                    telemetry.log_route("config_key_missing", path=_mp,
                                        severity="error",
                                        at="load_validation_required")
                except Exception:  # noqa: BLE001
                    pass
                violations += 1
        return violations
    except ConfigInvalid:
        # SEV-1: strict_config means the caller MUST see this. It is not a
        # diagnostics row and must never be swallowed by the isolation below.
        raise
    except Exception:  # noqa: BLE001
        return violations


def reset_cache() -> None:
    """Test hook — clear the co-located yaml cache."""
    _cache["mtime"] = None
    _cache["path"] = None
    _cache["section"] = None


def section_at(path: str) -> Dict[str, Any]:
    """Router section read from an EXPLICIT config file, else {}.

    Same reader the writer uses for a profile-co-located yaml (``_read_yaml``,
    mtime-keyed), but pointed at a file the caller names. Graders run in their
    own process and must resolve ANOTHER profile's config; ``router_section()``
    answers for THIS process, which is the wrong profile for a battery run.
    Never raises.
    """
    if not path or not os.path.isfile(path):
        return {}
    return _read_yaml(path)


ROUTE_LOG_BASENAME = "uncensored-router.log"


def profile_config_dir() -> Optional[str]:
    """Directory of this process's active profile config, or None. Never raises."""
    try:
        cfg = config_path()
    except Exception:  # noqa: BLE001
        return None
    return os.path.dirname(cfg) if cfg else None


def abs_route_log_path(value: str, profile_dir: Optional[str] = None) -> str:
    """Make a route-log value absolute against its profile directory.

    M36-13 item 2: the absolutisation lives HERE, not only in the battery, so a
    RELATIVE ``log_path`` cannot mean one file to the grader and another (cwd-
    relative) file to the writer. ``profile_dir`` is the directory of the config
    the value came from; it defaults to this process's own profile config
    directory. An absolute value is returned expanded and unchanged. Never
    raises.
    """
    path = os.path.expanduser(str(value))
    if os.path.isabs(path):
        return path
    base = profile_dir or profile_config_dir()
    return os.path.join(base, path) if base else path


def route_log_path(section: Optional[Dict[str, Any]] = None,
                   default: Optional[str] = None,
                   profile_dir: Optional[str] = None) -> Optional[str]:
    """Absolute route-log path for a router section — the ONE resolution rule.

    M36-13 item 2: the writer, the battery grader and conductor's audit scripts
    must not each answer an UNSET ``log_path`` differently. The rule applied
    here, and delegated to by all of them:

      1. grouped ``paths.log_path`` first, then the deployed legacy
         ``log_path`` — the writer's key order;
      2. the value is expanded and, when relative, made absolute against
         ``profile_dir`` via :func:`abs_route_log_path`;
      3. when the section names no path, the fleet convention
         ``<profile_dir>/uncensored-router.log`` is returned.

    Chosen over "all four raise loudly" because ``core.telemetry._log_path`` is
    the WRITER: a router whose profile lost the key must still have a
    destination, and the convention is the path it already wrote. Raising there
    would turn a missing key into lost telemetry; one shared convention turns
    it into a documented file the grader and the audit scripts also read, so
    the four consumers can only disagree about whether the file exists, never
    about which file it is.

    ``default`` still short-circuits for callers that want their own literal.
    ``profile_dir`` defaults to this process's own config directory. Never
    raises; returns None only when no section value, no default and no profile
    directory are available.
    """
    sec: Any = router_section() if section is None else section
    value = None
    if isinstance(sec, dict):
        paths = sec.get("paths")
        if isinstance(paths, dict):
            value = paths.get("log_path")
        if not value:
            value = sec.get("log_path")
    if value:
        return abs_route_log_path(value, profile_dir)
    if default is not None:
        return default
    base = profile_dir or profile_config_dir()
    return os.path.join(base, ROUTE_LOG_BASENAME) if base else None
