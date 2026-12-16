"""core/shim_identity.py — resolve what the local shim actually served.

The router dispatches a ROLE alias (`frontier`, `decision`, `jev`, `unc`) to
the local shim, which maps role -> real model id. The banner must name the
model that was SERVED and the shim that served it — never the alias priced as
if it were a model id, and never the raw 127.0.0.1:8680 address.

Resolution rules (Part C/D of m83):
  * local shim = loopback host (127.0.0.1 / localhost / ::1) or port 8680,
    or the configured shim base when one is set;
  * a response `model` field (or `X-Shim-Model` header) is preferred over the
    dispatched alias when the dispatched name is an alias OR the endpoint is
    the shim;
  * `X-Shim-Provider` is preferred for the provider cell;
  * otherwise the provider cell is `shim/<role>` for a shim endpoint and the
    legacy value for every non-shim endpoint;
  * nothing reported -> today's value, never an invented id.

Never raises. Pure string shaping.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

#: Role aliases the shim resolves (models.env ALIASES + the jev alias).
ROLE_ALIASES = frozenset({
    "aux", "main", "graphiti", "lightrag", "vanta", "crawl4ai",
    "decision", "unc", "uncensored", "vision", "frontier", "embed",
    "embedding", "jev", "jev-latest",
})

#: Lane key/label family -> shim role name.
_ROLE_BY_LANE = (
    ("higher-self", "frontier"),
    ("frontier", "frontier"),
    ("shadow-self", "unc"),
    ("uncensored", "unc"),
    ("unc", "unc"),
    ("impulse", "decision"),
    ("decision", "decision"),
    ("reflex", "decision"),
    ("render", "unc"),
)


def role_for_lane(lane: Any) -> str:
    """The shim role for a lane key or banner label, '' when unknown."""
    try:
        s = str(lane or "").lower()
        for needle, role in _ROLE_BY_LANE:
            if needle in s:
                return role
    except Exception:  # noqa: BLE001
        pass
    return ""


def shim_label(role: Any) -> str:
    """`shim/<role>`, or bare `shim` when the role is unknown."""
    r = str(role or "").strip().lower()
    return ("shim/" + r) if r else "shim"


def is_alias_model(name: Any) -> bool:
    """True when `name` is a shim role alias rather than a served model id."""
    try:
        s = str(name or "").strip().lower()
        if not s:
            return False
        if "/" in s:
            return False
        return s in ROLE_ALIASES
    except Exception:  # noqa: BLE001
        return False


def endpoint_host(endpoint: Any) -> str:
    """Host[:port] of an endpoint URL/string, '' when unreadable."""
    try:
        s = str(endpoint or "").strip()
        if "://" in s:
            s = s.split("://", 1)[1]
        return s.split("/", 1)[0].split("?", 1)[0].strip().lower()
    except Exception:  # noqa: BLE001
        return ""


def _configured_shim_hosts() -> tuple:
    """Shim base hosts from config/env, if any. Best-effort, never raises."""
    out = []
    try:
        import os
        for key in ("SHIM_BASE", "SHIM_URL", "SHIM_UPSTREAM", "SHIM_ENDPOINT"):
            val = str(os.environ.get(key) or "").strip()
            if val:
                out.append(val)
        try:
            if __package__:
                from . import config_access as _ca
            else:
                import config_access as _ca  # type: ignore
            sec = _ca.router_section() or {}
            for key in ("shim_base", "shim_url", "shim_endpoint"):
                val = sec.get(key)
                if isinstance(val, str) and val.strip():
                    out.append(val.strip())
        except Exception:  # noqa: BLE001
            pass
    except Exception:  # noqa: BLE001
        pass
    return tuple(h for h in (endpoint_host(v) for v in out) if h)


def is_local_shim_endpoint(endpoint: Any) -> bool:
    """True when `endpoint` names the local shim (loopback or :8680)."""
    try:
        hostport = endpoint_host(endpoint)
        if not hostport:
            return False
        host, _, port = hostport.partition(":")
        if port.split(":", 1)[0] == "8680":
            return True
        if host in ("127.0.0.1", "localhost", "::1", "0.0.0.0"):
            return True
        for configured in _configured_shim_hosts():
            if configured and (hostport == configured
                               or host == configured.partition(":")[0]):
                return True
    except Exception:  # noqa: BLE001
        pass
    return False


def _norm_headers(headers: Optional[Dict[str, Any]]) -> Dict[str, str]:
    out: Dict[str, str] = {}
    try:
        for k, v in (headers or {}).items():
            out[str(k).strip().lower()] = str(v or "").strip()
    except Exception:  # noqa: BLE001
        pass
    return out


def resolve_identity(dispatched_model: Any, endpoint: Any, *,
                     response_model: Any = "", headers: Optional[Dict[str, Any]] = None,
                     lane: Any = "") -> Dict[str, Any]:
    """Resolve banner cells + pricing key for one dispatch. Never raises.

    Returns {model, provider, pricing_key, shim, resolved}.
    `provider` is '' when nothing is reported (caller keeps its today value);
    for a shim endpoint it is `shim/<role>` (or the X-Shim-Provider header);
    for a non-shim endpoint with no header it is ''.
    """
    out = {"model": str(dispatched_model or ""), "provider": "",
           "pricing_key": str(dispatched_model or ""), "shim": False,
           "resolved": False}
    try:
        hdrs = _norm_headers(headers)
        shim = bool(is_local_shim_endpoint(endpoint))
        out["shim"] = shim
        reported = hdrs.get("x-shim-model") or str(response_model or "").strip()
        alias = is_alias_model(dispatched_model)
        if reported and (shim or alias):
            out["model"] = reported
            out["pricing_key"] = reported
            out["resolved"] = True
        provider = hdrs.get("x-shim-provider") or ""
        if not provider and shim:
            provider = shim_label(role_for_lane(lane))
        if provider:
            out["provider"] = provider
            out["resolved"] = True
    except Exception:  # noqa: BLE001
        pass
    return out


def response_identity_meta(meta: Dict[str, Any], endpoint: Any,
                           lane: Any = "") -> Dict[str, Any]:
    """Fold resolved identity into a lane `meta` dict for banner + pricing.

    Only fields a response actually reported are written; nothing is invented.
    `banner_provider` is a separate key so transport code reading `endpoint`
    keeps its meaning; render_decision_banner prefers it.
    """
    try:
        resp_model = meta.get("response_model") or meta.get("served_model") or ""
        hdrs = meta.get("response_headers") or {}
        ident = resolve_identity(meta.get("model") or "", endpoint,
                                 response_model=resp_model, headers=hdrs,
                                 lane=lane or meta.get("lane") or "")
        if ident.get("resolved"):
            meta["resolved_model"] = ident.get("model")
            meta["price_model"] = ident.get("pricing_key")
            if ident.get("provider"):
                meta["banner_provider"] = ident.get("provider")
        return meta
    except Exception:  # noqa: BLE001
        return meta
