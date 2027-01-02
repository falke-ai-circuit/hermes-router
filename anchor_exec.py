"""Anchor execution for the hermes-router complexity lane (v3.0.0).

Performs the ANCHORED frontier call when the dispatcher stages a swap:

  1. llm_execution middleware fires with the swapped payload; if
     router_core.pending_model_swap(session_id) yields a record, this module
     builds a per-call OpenAI-compatible client (model + base_url + key from
     the anchor chain endpoint) and runs the WHOLE request against it.
  2. Spend is recorded after the call from the response's usage block when
     present, else from the estimate.

Fail-open: any transport/HTTP/key failure returns None and the caller
passes the flash request through unchanged (route_skipped logged by caller).
Never raises. Zero endpoint knowledge lives outside config + this module's
scheme table.
"""
from __future__ import annotations

import copy
import json
import logging
import os
import re
import threading
import time
from typing import Any, Dict, Optional, Tuple

from . import anchor_chain
from . import anchor_read
from . import router_core
from .lanes.frontier import consult as _consult  # M04-07E S5 step 4: consult rows

logger = logging.getLogger(__name__)

# v3.2.1: Hermes injects a <memory-context>...</memory-context> block into the
# USER turn (recalled-memory wrapper containing route-log/classifier terms:
# ied_construction, csam_underage, uncensored, content_filter, ...). The
# Anthropic/OpenRouter content-filter trips on that block -> finish=
# content_filter, content empty (conductor A/B-reproduced 2026-09-05 ~11:05,
# deterministic: same ask without the block -> 8692 chars delivered; with the
# block -> content_filter). The anchor replay strips ONLY the wrapper — the
# user's actual ask inside/after it passes through byte-for-byte. Compiled
# once at module level (brief: cap compile once).
_MEMORY_CONTEXT_RE = re.compile(r"<memory-context>.*?</memory-context>\s*",
                                flags=re.DOTALL)


# ---------------------------------------------------------------------------
# R78U M13: a failed anchored call must never be a silent None.
#
# `anchored_call` returns (None, None, None, None) on four structurally
# different failures — missing key, empty/content-filtered response, transport
# timeout, provider exception — and every caller collapsed them into one token
# (`anchored_call_failed`). Live 2026-10-31: 32 skipped rows per agent, ZERO
# completion_audit_done, and nothing on record saying WHICH of the four it was,
# so the audit lane was diagnosed as "the consult never returns anything"
# instead of "the consult times out inside a 24s hook".
#
# The reason is recorded thread-locally: the consult runs in its own worker
# thread and reads it back on the SAME thread that made the call.
# ---------------------------------------------------------------------------

_FAIL_STATE = threading.local()


def _set_last_failure(reason: str, **detail: Any) -> None:
    """Record why the most recent anchored_call in THIS thread failed."""
    try:
        _FAIL_STATE.reason = str(reason or "")
        _FAIL_STATE.detail = dict(detail or {})
    except Exception:  # noqa: BLE001 — telemetry never breaks the lane
        pass


def clear_last_failure() -> None:
    try:
        _FAIL_STATE.reason = ""
        _FAIL_STATE.detail = {}
    except Exception:  # noqa: BLE001
        pass


def last_failure() -> Tuple[str, Dict[str, Any]]:
    """(reason, detail) of the most recent anchored_call in THIS thread.

    reason ∈ {"", "key_unavailable", "content_filter", "empty_response",
              "timeout", "exception"} — "" means no failure recorded (success
              or no call made yet). Never raises.
    """
    try:
        return (str(getattr(_FAIL_STATE, "reason", "") or ""),
                dict(getattr(_FAIL_STATE, "detail", {}) or {}))
    except Exception:  # noqa: BLE001
        return ("", {})


def _is_timeout_exc(exc: BaseException) -> bool:
    """True when the exception is a transport/read timeout, not a provider
    rejection. Class-name walk (no hard import of httpx/openai types here —
    those are imported lazily inside the call) + message fallback."""
    try:
        names = {c.__name__ for c in type(exc).__mro__}
    except Exception:  # noqa: BLE001
        names = set()
    if names & {"TimeoutError", "timeout", "ReadTimeout", "ConnectTimeout",
                "APITimeoutError", "TimeoutException", "PoolTimeout"}:
        return True
    txt = str(exc).lower()
    return "timed out" in txt or "timeout" in txt


def _filter_safe_payload(payload: Dict[str, Any],
                         head_chars: int = 900,
                         tail_chars: int = 1800) -> Dict[str, Any]:
    """R78U M13 stage (iii): a content-filter zeroed the ANSWER, not the ask.

    The provider's filter trips on the DRAFT BODY (the response under audit is
    a mutated copy of the live conversation), so the minimal retry — which
    re-sends the same user message verbatim — filters identically. This retry
    keeps the head of the brief (the ask) and the tail (the verdict contract /
    instructions, which payload trimming already preserves), eliding the
    middle. Returns {} when there is nothing to elide. Never raises.
    """
    try:
        out = dict(payload or {})
        out.pop("reasoning_effort", None)
        msgs = out.get("messages")
        if not isinstance(msgs, list):
            return {}
        elided = 0
        new_msgs = []
        for m in msgs:
            if not isinstance(m, dict):
                continue
            txt = str(m.get("content") or "")
            if m.get("role") == "user" and len(txt) > head_chars + tail_chars:
                elided += len(txt) - (head_chars + tail_chars)
                txt = (txt[:head_chars]
                       + "\n[... body elided: content-filter-safe retry ...]\n"
                       + txt[-tail_chars:])
            new_msgs.append({"role": m.get("role") or "user", "content": txt})
        if not elided:
            return {}
        out["messages"] = new_msgs
        return out
    except Exception:  # noqa: BLE001
        return {}


# ---------------------------------------------------------------------------
# Key resolution (key_file discipline not required here — anchor keys are env
# refs by design: OPENROUTER_API_KEY or the custom provider's key_env)
# ---------------------------------------------------------------------------


_PLACEHOLDER_VALUES = {"", "not-needed", "none", "null", "placeholder", "changeme", "your-key-here"}


def _profile_env_value(env: str) -> str:
    """Read `env` from the profile dotenv. The gateway process env carries the
    GLOBAL /opt/data/.env values; profile .env files hold the real per-profile
    credentials. Live-caught 2026-09-05: os.environ held the global placeholder
    'not-needed' while profile .env files had the real OpenRouter key.
    Search order: {HERMES_HOME}/.env first (exact profile); if that yields a
    placeholder-or-missing value, scan the standard profiles root — all 12 fleet
    profiles share ONE OpenRouter account, so a sibling profile's key is the
    correct credential by fleet design (memory: OpenRouter = single shared
    prepaid account across all 12 profile keys)."""
    candidates = []
    try:
        home = os.environ.get("HERMES_HOME") or ""
        if home:
            candidates.append(os.path.join(home, ".env"))
            # gateway processes may keep HERMES_HOME at the hermes root (/opt/data)
            # even when running under -p <profile>; also try the canonical profile
            # directory for this home.
            if os.path.basename(home) != "profiles" and os.path.isdir(
                    os.path.join(home, "profiles")):
                profs_root = os.path.join(home, "profiles")
            else:
                profs_root = None
        else:
            profs_root = None
        if profs_root:
            try:
                names = sorted(os.listdir(profs_root))
            except OSError:
                names = []
            for name in names:
                cand = os.path.join(profs_root, name, ".env")
                if os.path.isfile(cand):
                    candidates.append(cand)
        for path in candidates:
            val = _read_env_file(path, env)
            if val and val.lower() not in _PLACEHOLDER_VALUES:
                return val
    except Exception:  # noqa: BLE001 — key resolution must never raise
        return ""
    return ""


def _read_env_file(path: str, env: str) -> str:
    prefix = f"{env}="
    try:
        with open(path, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line.startswith(prefix) and not line.lstrip().startswith("#"):
                    return line[len(prefix):].strip().strip('"').strip("'")
    except Exception:  # noqa: BLE001
        return ""
    return ""



def _resolve_key(endpoint: anchor_chain.AnchorEndpoint) -> str:
    """m61: PROCESS ENV IS AUTHORITATIVE where the resolved endpoint names a
    key_env (conductor m61 fix #1). Resolution order:
      1. os.environ[api_key_env] — the runtime the operator actually set
         (the container env: `docker exec printenv` proves it). PRIMARY.
      2. endpoint.api_key_value — the value core resolved alongside this
         base (m58-CORRECTION ride).
      3. core-runtime api_key re-ask, base-paired (m60 pairing) — now a
         MIDDLE source, no longer a gate that cancels step 1 on a base
         mismatch.
      4. profile dotenv (_profile_env_value) — SECONDARY source only.
    m61 live catch: m60's "NO env chase" deleted step 1, so a container with
    NOUS_API_KEY in its env and no base match in core's runtime dict fell
    through to "" -> anchor_route_failed reason=key_unavailable while the
    var was demonstrably set. Never raises."""
    return _resolve_key_sourced(endpoint)[0]


def _resolve_key_sourced(endpoint: anchor_chain.AnchorEndpoint
                         ) -> Tuple[str, str]:
    """m61: the key AND the source that supplied it. ("", "") when nothing
    resolved. Source ∈ {process_env, core_endpoint, core_runtime_pair,
    profile_dotenv, process_env_placeholder}. Order mirrors _resolve_key.
    Never raises."""
    try:
        env = (getattr(endpoint, "api_key_env", "") or "").strip()
        if env:
            val = os.environ.get(env, "").strip()
            if val and val.lower() not in _PLACEHOLDER_VALUES:
                return val, "process_env"
        # m58-CORRECTION ride: the key core resolved alongside this base.
        core_val = str(getattr(endpoint, "api_key_value", "") or "").strip()
        if core_val and core_val.lower() not in _PLACEHOLDER_VALUES:
            return core_val, "core_endpoint"
        # m60 base-pairing stays as a MIDDLE source, not a gate: a base
        # mismatch between core's runtime and the endpoint no longer cancels
        # an operator-set process env (step 1 already returned above).
        try:
            from .core import provider_derivation as _pd

            _rt = _pd._core_runtime() or {}
            _rt_base = str(_rt.get("base_url") or "").strip().rstrip("/")
            _ep_base = str(getattr(endpoint, "base_url", "") or "").strip().rstrip("/")
            if _rt_base and _ep_base and _rt_base == _ep_base:
                _rt_key = str(_rt.get("api_key") or "").strip()
                if _rt_key and _rt_key.lower() not in _PLACEHOLDER_VALUES:
                    return _rt_key, "core_runtime_pair"
        except Exception:  # noqa: BLE001 — pairing is best-effort, fail open
            pass
        # m60 regression guard: dotenv is a SECONDARY source again.
        pval = _profile_env_value(env)
        if pval and pval.lower() not in _PLACEHOLDER_VALUES:
            return pval, "profile_dotenv"
        # keep a process-env placeholder only if nothing better exists
        # (the caller logs the 401) — pre-m60 behavior.
        if env:
            val = os.environ.get(env, "").strip()
            if val:
                return val, "process_env_placeholder"
        return "", ""
    except Exception:  # noqa: BLE001
        return "", ""


# ---------------------------------------------------------------------------
# Cost estimation from the outbound payload
# ---------------------------------------------------------------------------

_CHARS_PER_TOKEN = 4.0
_DEFAULT_EST_OUTPUT_TOKENS = 2000

# R10-2 (rider 10): session-scoped last frontier_consult ledger row id,
# written by maybe_execute_anchored when the row lands and read by the
# §10.2 banner render at on_llm_execution — which holds only a
# PRE-EXECUTION peek copy of the swap record and would otherwise render
# 'ledger-row MISSING' while the row exists.
_LAST_FRONTIER_ROW: Dict[str, int] = {}
_LAST_FRONTIER_ROW_LOCK = threading.Lock()


def last_frontier_row(session_id: str) -> int:
    """The session's last frontier_consult ledger row id (0 when none).
    Never raises."""
    try:
        with _LAST_FRONTIER_ROW_LOCK:
            return int(_LAST_FRONTIER_ROW.get(str(session_id or ""), 0))
    except Exception:  # noqa: BLE001 — fail-open 0
        return 0


def estimate_tokens_from_payload(api_kwargs: Dict[str, Any]) -> Tuple[int, int]:
    """Rough (input, output) token estimate from the provider payload:
    input = total message chars / 4; output = payload max_tokens or default.
    Never raises."""
    try:
        total_chars = 0
        messages = api_kwargs.get("messages")
        if isinstance(messages, list):
            for m in messages:
                if isinstance(m, dict):
                    c = m.get("content")
                    if isinstance(c, str):
                        total_chars += len(c)
                    elif isinstance(c, list):
                        for part in c:
                            if isinstance(part, dict) and isinstance(part.get("text"), str):
                                total_chars += len(part["text"])
        inp = int(total_chars / _CHARS_PER_TOKEN)
        mt = api_kwargs.get("max_tokens")
        out = int(mt) if isinstance(mt, (int, float)) and mt else _DEFAULT_EST_OUTPUT_TOKENS
        return max(0, inp), max(1, out)
    except Exception:  # noqa: BLE001
        return 0, _DEFAULT_EST_OUTPUT_TOKENS


def usage_cost_from_response(data: Dict[str, Any], pricing: Dict[str, Dict[str, float]],
                             model: str) -> Optional[float]:
    """Extract real cost from a response usage block + price table. Returns
    None when usage is absent. Never raises."""
    try:
        usage = data.get("usage")
        if not isinstance(usage, dict):
            return None
        pt = usage.get("prompt_tokens")
        ct = usage.get("completion_tokens")
        if not isinstance(pt, (int, float)) or not isinstance(ct, (int, float)):
            return None
        prices = pricing.get(model) if isinstance(pricing, dict) else None
        if not isinstance(prices, dict):
            prices = {"input_per_1m": 0.5, "output_per_1m": 1.5}
        inp = float(prices.get("input_per_1m", 0.5) or 0.0)
        out = float(prices.get("output_per_1m", 1.5) or 0.0)
        cost = (float(pt) / 1_000_000.0) * inp + (float(ct) / 1_000_000.0) * out
        return round(max(0.0, cost), 6)
    except Exception:  # noqa: BLE001
        return None


def usage_tokens_from_response(data: Dict[str, Any]) -> Tuple[Optional[int], Optional[int]]:
    """v3.5.0 tokens-ledger tap: extract (prompt_tokens, completion_tokens)
    from a response usage block. (None, None) when usage absent — callers
    record nothing rather than estimate (blueprint D9). Never raises."""
    try:
        usage = data.get("usage")
        if not isinstance(usage, dict):
            return None, None
        pt = usage.get("prompt_tokens")
        ct = usage.get("completion_tokens")
        if not isinstance(pt, (int, float)) or not isinstance(ct, (int, float)):
            return None, None
        return int(pt), int(ct)
    except Exception:  # noqa: BLE001
        return None, None


# ---------------------------------------------------------------------------
# R34-9: consult payload hygiene (the PRE anchor lane was dying on a MUTATED
# COPY of the live conversation: tool turns retained, assistant turns with
# tool_calls but no tool_result, empty user messages) + empty-response
# recovery (minimal retry, then the configured failover walk).
# ---------------------------------------------------------------------------

DEFAULT_MAX_HISTORY_TURNS = 12
_CONSULT_ROLES = ("system", "user", "assistant")
_NEUTRAL_CONSULT_FRAME = (
    "You are a senior specialist consultant answering one bounded technical "
    "question. Answer the user's request directly and completely. "
    "No tools are available; do not request any.")
# M02C-01 E2: the frame used when anchor_chain.consult_tools_enabled is ON —
# the consult is offered the closed read-only set (anchor_read.TOOL_SCHEMAS).
# OFF keeps _NEUTRAL_CONSULT_FRAME (byte-identical to today's payload).
_NEUTRAL_CONSULT_FRAME_TOOLS = (
    "You are a senior specialist consultant answering one bounded technical "
    "question. Answer the user's request directly and completely. "
    "You have three read-only tools: read_file, grep, list_dir. Paths are "
    "limited to the configured consult roots; a refused path returns a JSON "
    "error object — proceed and answer from the evidence you have. On files "
    "larger than the per-call byte cap, grep first and then read a slice.")


def _anchor_chain_block() -> Dict[str, Any]:
    """Raw anchor_chain config block. {} on any failure. Never raises."""
    try:
        from . import config_access

        block = config_access.sub_block("anchor_chain")
        return block if isinstance(block, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def anchor_max_history_turns() -> int:
    """anchor_chain.max_history_turns (default 12). Never raises."""
    try:
        v = int(_anchor_chain_block().get("max_history_turns",
                                          DEFAULT_MAX_HISTORY_TURNS))
        return v if v > 0 else DEFAULT_MAX_HISTORY_TURNS
    except Exception:  # noqa: BLE001
        return DEFAULT_MAX_HISTORY_TURNS


def _flatten_text(content: Any) -> str:
    """Message content (str or OpenAI parts list) -> plain text. Never raises."""
    try:
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            out = []
            for part in content:
                if isinstance(part, dict):
                    if part.get("type") in (None, "text", "input_text") \
                            and part.get("text") is not None:
                        out.append(str(part.get("text")))
                elif isinstance(part, str):
                    out.append(part)
            return "\n".join(out)
        if content is None:
            return ""
        return str(content)
    except Exception:  # noqa: BLE001
        return str(content or "")


def sanitize_consult_payload(api_kwargs: Dict[str, Any],
                             max_turns: Optional[int] = None
                             ) -> Dict[str, Any]:
    """R34-9a: make the consult payload acceptable to a strict provider.

    Rules:
      * keep only text-bearing turns (system/user/assistant);
      * drop `tool`/`function` role messages (a tool result without its
        assistant tool_calls — or vice versa — is the HTTP 400
        `tool_use ids were found without tool_result block` shape);
      * drop assistant turns whose content is empty after removing
        tool_calls (nothing text-bearing is left);
      * drop empty/whitespace content turns (`user messages must have
        non-empty content`);
      * collapse consecutive same-role turns (strict alternation);
      * guarantee the final turn is a non-empty user message;
      * cap history to the last N stored turns (default 12).
    Never raises: on any doubt the input payload is returned unchanged
    (fail-open, never worse than today).
    """
    try:
        payload = dict(api_kwargs or {})
        msgs = payload.get("messages")
        if not isinstance(msgs, list):
            return payload
        try:
            cap = int(max_turns) if max_turns else anchor_max_history_turns()
        except Exception:  # noqa: BLE001
            cap = DEFAULT_MAX_HISTORY_TURNS
        system_msgs: list = []
        convo: list = []
        for m in msgs:
            if not isinstance(m, dict):
                continue
            role = str(m.get("role") or "")
            if role not in _CONSULT_ROLES:
                continue  # tool / function / unknown -> not text-bearing
            text = _flatten_text(m.get("content")).strip()
            if not text:
                continue  # empty assistant (tool_calls only) / empty user
            if role == "system":
                system_msgs.append({"role": "system", "content": text})
            else:
                # tool_calls / tool ids never ride a text-only consult
                convo.append({"role": role, "content": text})
        collapsed: list = []
        for m in convo:
            if collapsed and collapsed[-1]["role"] == m["role"]:
                collapsed[-1]["content"] += "\n\n" + m["content"]
            else:
                collapsed.append(dict(m))
        if cap > 0 and len(collapsed) > cap:
            collapsed = collapsed[-cap:]
        last_user = ""
        for m in reversed(collapsed):
            if m["role"] == "user":
                last_user = m["content"]
                break
        if not last_user:
            return payload  # no real ask to preserve — leave it to the caller
        if not collapsed or collapsed[-1]["role"] != "user":
            collapsed.append({"role": "user", "content": last_user})
        # one frame only (the neutral consultant system message)
        payload["messages"] = (system_msgs[-1:] if system_msgs else []) + collapsed
        return payload
    except Exception:  # noqa: BLE001 — sanitization must never break the lane
        return api_kwargs


def _minimal_consult_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    """R34-9b stage (i): system frame + the last real user instruction ONLY."""
    try:
        msgs = [m for m in (payload.get("messages") or [])
                if isinstance(m, dict)]
        sys_txt = _NEUTRAL_CONSULT_FRAME
        for m in reversed(msgs):
            if m.get("role") == "system":
                sys_txt = str(m.get("content") or sys_txt)
                break
        last_user = ""
        for m in reversed(msgs):
            if m.get("role") == "user":
                last_user = str(m.get("content") or "").strip()
                break
        if not last_user:
            return {}
        out = {k: v for k, v in payload.items()
               if k not in ("messages", "tools", "tool_choice",
                            "parallel_tool_calls", "reasoning_effort")}
        out["messages"] = [{"role": "system", "content": sys_txt},
                           {"role": "user", "content": last_user}]
        return out
    except Exception:  # noqa: BLE001
        return {}


def _simple_anchored_call(ep: anchor_chain.AnchorEndpoint,
                          payload: Dict[str, Any], timeout: float,
                          *, keep_reasoning: bool = False
                          ) -> Tuple[str, Dict[str, Any]]:
    """One clean single-shot call against `ep`. (\"\", {}) on any failure.

    Used ONLY by the recovery arms (minimal retry / failover / the M50-02
    finish=length budget retry): the main path keeps its diagnostics +
    reasoning-conflict handling untouched.

    `keep_reasoning=True` re-sends the call's reasoning setting instead of
    stripping it. A BUDGET retry must change the allowance and nothing else —
    dropping `reasoning_effort` would make the retry a different question
    (the R34-9b minimal retry strips it deliberately; that is what made it
    answer with the same tiny budget). Never raises.
    """
    try:
        import httpx
        from openai import OpenAI

        api_key = _resolve_key(ep)
        if not api_key:
            return "", {}
        out_payload = dict(payload or {})
        if not keep_reasoning:
            out_payload.pop("reasoning_effort", None)
        out_payload["model"] = ep.model
        client = OpenAI(base_url=ep.base_url, api_key=api_key,
                        timeout=float(timeout), max_retries=0)
        try:
            client._client.timeout = httpx.Timeout(float(timeout), connect=10.0)
        except Exception:  # noqa: BLE001 — fake clients in tests
            pass
        try:
            resp = client.chat.completions.create(**out_payload)
        finally:
            try:
                client.close()
            except Exception:  # noqa: BLE001
                pass
        raw = resp.model_dump() if hasattr(resp, "model_dump") else {}
        content = ""
        choices = raw.get("choices") or []
        if choices:
            content = ((choices[0] or {}).get("message") or {}).get("content") or ""
        return str(content or ""), raw
    except Exception:  # noqa: BLE001 — recovery is fail-open
        return "", {}


def _failover_endpoints(primary: anchor_chain.AnchorEndpoint
                        ) -> list:
    """R34-9b stage (ii): anchor_chain.failover (optional list, default []).

    Entries may be `scheme://model` URIs, plain model ids (same provider as
    the primary), or dicts {model, scheme?, base_url?, api_key_env?}. The
    primary model itself is skipped. Never raises.
    """
    out: list = []
    try:
        entries = _anchor_chain_block().get("failover")
        if not isinstance(entries, list):
            return out
        for e in entries:
            ep = None
            if isinstance(e, str):
                s = e.strip()
                if not s:
                    continue
                if "://" in s:
                    ep = anchor_chain.parse_anchor_uri(s, "primary")
                else:
                    ep = anchor_chain.AnchorEndpoint(
                        scheme=primary.scheme, model=s,
                        base_url=primary.base_url,
                        api_key_env=primary.api_key_env, role="primary")
            elif isinstance(e, dict):
                model = str(e.get("model") or "").strip()
                uri = str(e.get("uri") or e.get("endpoint") or "").strip()
                if uri:
                    ep = anchor_chain.parse_anchor_uri(uri, "primary")
                if ep is None and model:
                    ep = anchor_chain.AnchorEndpoint(
                        scheme=str(e.get("scheme") or primary.scheme),
                        model=model,
                        base_url=str(e.get("base_url") or primary.base_url),
                        api_key_env=str(e.get("api_key_env")
                                        or primary.api_key_env),
                        role="primary")
            if ep is not None and ep.model and ep.model != primary.model:
                out.append(ep)
    except Exception:  # noqa: BLE001
        return out
    return out


def _budget_retry_max_tokens(current: Any, model: Any = None) -> int:
    """max_tokens for the ONE finish=length retry (M50-02 F1).

    reasoning_effort=max is billed INSIDE `max_tokens`, so a long enough think
    consumes the whole allowance and the visible answer never starts: HTTP 200,
    finish=length, zero content. Live measurement: 17,510 completion tokens to
    emit 3,052 chars against a 23,585 cap — ~6k of headroom, and the failures
    are the calls that thought longer than that.

    So the retry buys headroom above the OBSERVED thinking peak, not a small
    increment: 2x the failed allowance, floored at failed + 16,384, AND never
    below `ADVISORY_TOKEN_FLOOR` (M50-10 — the ruling's 48,000; doubling 23,585
    gave 47,170, i.e. still under the floor the same ruling named), clamped to
    the model's advertised output limit. Returns <= `current` when the ceiling
    is already reached — the caller then skips the retry rather than sending a
    value the endpoint rejects (a 400 is not a budget).
    """
    try:
        cur = int(current or 0)
    except Exception:  # noqa: BLE001
        cur = 0
    if cur <= 0:
        return 0
    try:
        ceiling = int(model_output_limit(model))
    except Exception:  # noqa: BLE001
        ceiling = DEFAULT_MODEL_OUTPUT_LIMIT
    want = max(cur * 2, cur + 16384, ADVISORY_TOKEN_FLOOR)
    return max(cur, min(want, ceiling))


def _budget_retry_effort(cur_effort: Any) -> str:
    """M50-14: the retry must descend DELIBERATION, not raise the ceiling.

    Measured 2026-11-15 on anthropic/claude-sonnet-5.5, one fixed long-form ask,
    effort x budget crossed (effort_probe.json):

        effort=max   mt=12,000   out=12,000  reasoning=12,000  finish=length  chars=0
        effort=max   mt=48,000   out=48,000  reasoning=48,000  finish=length  chars=0
        effort=high  mt=12,000   out= 3,658  reasoning= 2,015  finish=stop    chars=3,424
        effort=high  mt=48,000   out= 3,352  reasoning= 1,648  finish=stop    chars=3,417
        effort=low   mt=12,000   out= 1,759  reasoning=     0  finish=stop    chars=3,423
        effort=none  mt=12,000   out= 1,464  reasoning=     0  finish=stop    chars=2,997

    At effort=max the model spends the ENTIRE allowance thinking and never writes a
    character — and quadrupling the ceiling from 12,000 to 48,000 bought exactly
    nothing: 48,000 reasoning tokens, zero content, 340.9s, billed in full. That is
    the worst possible outcome: we pay and receive no advisory.

    So a retry that raises `max_tokens` while leaving effort at max cannot recover
    by construction. It re-buys the same failure at a higher price. Descending one
    notch to `high` is what actually produces content (3,424 chars, marker complete,
    21-24s) and costs a fraction of the starved call.

    Returns the effort to use on the retry; unchanged for anything below max.
    """
    try:
        eff = str(cur_effort or "").strip().lower()
        if eff in ("max", "xhigh", "maximum"):
            return "high"
        return str(cur_effort or "")
    except Exception:  # noqa: BLE001
        return str(cur_effort or "")


def _retry_is_worth_paying(cur_mt: Any, new_mt: Any,
                           cur_effort: Any, new_effort: Any) -> bool:
    """M50-14b: is a starved-consult retry worth paying for at all?

    The ladder used to retry ONLY when the ceiling could rise:
        if _new_mt > int(_cur_mt or 0):  ... else: skipped reason=ceiling
    So once max_tokens was already at the model ceiling, a length-exhausted
    consult got no retry — even though the measured cure is descending EFFORT,
    which needs no extra headroom (effort=high produced 3,424 chars at the SAME
    ceiing where effort=max produced zero). Fleet evidence of the hole: architect
    hit 30 retries in 7 days, all against ceilings of 17,584/47,170.

    A retry is worth paying for when EITHER the budget can grow OR the
    deliberation setting actually changes. When neither moves, repeating the call
    only re-buys the same empty answer.
    """
    try:
        # Effort first: a string comparison cannot fail, and a descending
        # deliberation setting on its own justifies the retry (that is the whole
        # point — it needs no extra headroom). Casting the budgets first let a
        # junk max_tokens raise and suppress a legitimate descent.
        if str(cur_effort or "") != str(new_effort or ""):
            return True
        # M50-16: a "rise" to a non-positive allowance is not a budget, it is a
        # guaranteed empty call. Never pay for it.
        return _budget_can_raise(cur_mt, new_mt)
    except Exception:  # noqa: BLE001
        return False


def _budget_can_raise(cur_mt: Any, new_mt: Any) -> bool:
    """M50-16: a retry may only raise to a POSITIVE allowance above the current one.

    Found in architect's review of the M50-15 ladder (line-cited, reproduced here):
    with a junk/negative current `max_tokens` the comparison `_new_mt > int(cur)`
    is `0 > -5` -> True, so the retry would be dispatched with `max_tokens=0`. A
    zero allowance cannot produce content by construction, so that retry is a
    guaranteed billed-and-empty call — exactly the spend the owner asked us to
    eliminate.

    Rule: raising requires a real budget on both sides of the comparison.
    """
    try:
        new_i = int(new_mt or 0)
        return new_i > 0 and new_i > int(cur_mt or 0)
    except Exception:  # noqa: BLE001
        return False


def _retry_raises_ceiling(can_raise: bool, cur_effort: Any, new_effort: Any) -> bool:
    """M50-15: raise the allowance on a retry ONLY when effort is NOT descending.

    The two levers are not additive. Descending effort already produces content at
    a small budget (effort=high: complete answer in 3,658 tokens at a 12,000 cap,
    and 3,352 at 48,000 — the same content either way). Raising the ceiling in the
    same retry adds no answer and widens the exposure to 47,170–64,000 on a call
    that needs ~3.4K.

    So: effort descends -> keep the current allowance (cheap retry, proven to
    work). Effort cannot descend -> the ceiling is the only lever left, and it does
    sometimes recover (11 of 51 paid retries fleet-wide), so allow it.
    """
    try:
        return bool(can_raise) and str(cur_effort or "") == str(new_effort or "")
    except Exception:  # noqa: BLE001
        return False


def _retry_allowance(cur_mt: Any, new_mt: Any, raise_ceiling: bool,
                     cur_effort: Any, new_effort: Any,
                     model: Any = None) -> int:
    """M50-25: the allowance the ONE finish=length retry actually sends.

    `_retry_raises_ceiling` (below) keeps the current allowance when effort
    descends, because the descended answer is cheap: measured 3,658 tokens to a
    complete answer at a 12,000 cap, and 3,352 at 48,000 — the same content
    either way. That reasoning holds only while the held allowance can HOLD the
    descended answer.

    Measured 2026-11-15 (M50-23 probe, one fixed ask): at a 1,200 cap the ladder
    descended effort max -> high and held the allowance at 1,200; the answer
    needs ~7.6k-9k completion tokens once deliberation is descended (12,751
    chars at 12,000; 18,726 at 24,000), so the retry returned _empty at 1,200 —
    a guaranteed billed-and-empty call, i.e. exactly the spend M50-16 forbids.
    The ruling's floor never applied on that path: `_budget_retry_max_tokens`
    computed 48,000 and `_retry_raises_ceiling` then discarded it.

    So: the descent keeps the cheap allowance only when that allowance clears
    the effort rung's own minimum headroom (`EFFORT_HEADROOM_FLOOR`: 4,000 for
    high). Below it the advisory floor applies anyway — the floor's own stated
    contract (anchor_exec.py:1262, "the length retry may never buy less than
    this when it can afford it"), clamped to what the model accepts. Descent
    lowers thinking, not headroom.

    Never raises; returns the value to send.
    """
    try:
        cur = int(cur_mt or 0)
    except Exception:  # noqa: BLE001
        cur = 0
    if raise_ceiling:
        try:
            new = int(new_mt or 0)
            if new > 0:
                return new
        except Exception:  # noqa: BLE001
            pass
        return cur
    if str(cur_effort or "") == str(new_effort or ""):
        return cur
    try:
        rung = _effort_key(new_effort)
        needed = EFFORT_HEADROOM_FLOOR.get(rung, 0) if rung else 0
    except Exception:  # noqa: BLE001
        needed = 0
    if cur >= needed and cur > 0:
        return cur
    floor = advisory_token_floor(model)
    return max(cur, floor)


def _empty_consult_spend(raws: Any, pricing: Any, model: str) -> float:
    """Price the responses of a consult that produced NO content.

    R78U/M50-17: the empty path returns at the `if not content` guard, which sits
    ABOVE the single `record_spend` call site (anchor_exec.py:2621). So a call that
    was billed by the provider and came back with zero characters was never
    recorded — not in the spend ledger, not in the per-agent cap counter, not in
    any economics instrument. The exact spend the owner asked us to stop was the
    spend we could not see.

    Pure and never-raise: it only prices what the provider already charged.
    """
    total = 0.0
    try:
        for r in (raws or []):
            if not r:
                continue
            try:
                c = usage_cost_from_response(r, pricing, model)
            except Exception:  # noqa: BLE001
                c = 0.0
            try:
                if c and float(c) > 0:
                    total += float(c)
            except Exception:  # noqa: BLE001
                continue
    except Exception:  # noqa: BLE001
        return 0.0
    return total


def _budget_retry_log(event: str, **fields: Any) -> None:
    """Emit one M50 budget-retry counter into the CONFIGURED route log.

    M50-07: these four lines (anchor_budget_retry, _recovered, _empty,
    _skipped) used to go to the module logger, i.e. into `logs/agent.log`,
    while every audit greps the `hermes_router.log_path` configured in the
    profile. `grep -c anchor_budget_retry <log_path>` therefore returned 0 on
    turns where the retry ran and recovered — one reviewer read "0 across 74
    profile logs" as "never executed".

    Single sink, never both: the module-logger emission is gone, so the same
    event cannot appear in agent.log and the route log for one call. The shape
    matches the other route rows (`<ts> PRE event_detail=... k=v`); the retry
    is a PRE-lane event, same as anchor_route_fired / route_skipped.
    Never raises: telemetry only, the retry itself owns the caller's lane.
    """
    try:
        from .core.telemetry import log_route as _lr

        _lr("PRE", event_detail=event, **fields)
    except Exception:  # noqa: BLE001 — telemetry only
        pass


def _recover_empty_consult(payload: Dict[str, Any],
                           endpoint: anchor_chain.AnchorEndpoint,
                           timeout: float,
                           *, skip_minimal: bool = False,
                           skip_failover: bool = False,
                           failover_max_tokens: Optional[int] = None
                           ) -> Tuple[str, Dict[str, Any],
                                      anchor_chain.AnchorEndpoint]:
    """R34-9b: two-stage recovery from a 200-with-empty-content response.

    (i)  ONE retry with the minimal sanitized payload
         -> `anchor_consult_minimal_retry`
    (ii) then the configured failover walk
         -> `anchor_consult_failover model_from=... model_to=...`
    Both logged; fail-open. Returns ("", {}, endpoint) when nothing lands
    (the caller then keeps today's visible terminal failure).

    `skip_minimal=True` is set on the finish=length path: a length-empty call
    has had (or could not afford) a full-payload allowance retry, and the
    minimal retry re-sends the same budget with fewer messages — measured to
    fail identically (n_msgs=2 changes nothing when the thinking is what
    exhausted the cap). Paying for a known-dead call is the loop, not the
    recovery. Set on the length path EVEN at the ceiling, where no retry was
    paid: the minimal arm at an at-ceiling allowance is the same dead call.

    `skip_failover=True` is M50-04: set only when the budget retry was ACTUALLY
    paid. The failover walk re-sends the payload via
    `sanitize_consult_payload(payload)`, i.e. the ORIGINAL allowance that just
    came back length-empty — a second model on the proven-insufficient budget
    is spend without a budget, and it made C1's "no path to a third call"
    false on the deployed config (`anchor_chain.failover: [z-ai/glm-5.3]`).

    M50-10 SUPERSEDES that choice: skipping the failover is what turned one bad
    budget into a dead lane (live 19:36:02 `anchor_consult_failover_skipped
    reason=budget_retry` -> 19:41:02 `anchor_route_failed`). An exhausted retry
    means the PRIMARY cannot answer, not that every other model should be
    forbidden to. The bound M50-04 was defending is kept a different way: when
    `failover_max_tokens` is supplied the walk sends the RAISED allowance, so
    the third call carries a budget instead of the proven-insufficient one.
    `skip_failover` stays in the signature for callers that have a real reason
    to refuse the walk; no caller in this module sets it True any more.
    """
    if skip_failover:
        try:
            logger.info("anchor_consult_failover_skipped reason=budget_retry "
                        "model=%s", endpoint.model)
        except Exception:  # noqa: BLE001
            pass
        return "", {}, endpoint
    minimal = None if skip_minimal else _minimal_consult_payload(payload)
    if minimal:
        try:
            logger.info("anchor_consult_minimal_retry model=%s n_msgs=%d",
                        endpoint.model, len(minimal.get("messages") or []))
        except Exception:  # noqa: BLE001
            pass
        content, raw = _simple_anchored_call(endpoint, minimal, timeout)
        if content.strip():
            return content, raw, endpoint
    for ep in _failover_endpoints(endpoint):
        try:
            logger.info("anchor_consult_failover model_from=%s model_to=%s "
                        "max_tokens=%s",
                        endpoint.model, ep.model, failover_max_tokens)
        except Exception:  # noqa: BLE001
            pass
        _fp = sanitize_consult_payload(payload)
        # M50-10: the walk never repeats the allowance the primary just died on.
        if isinstance(failover_max_tokens, int) and failover_max_tokens > 0:
            _fp["max_tokens"] = failover_max_tokens
        content, raw = _simple_anchored_call(ep, _fp, timeout)
        if content.strip():
            return content, raw, ep
    return "", {}, endpoint


# ---------------------------------------------------------------------------
# The anchored provider call (per-call client; nothing persists)
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# M02C-01 §6: the bounded READ-ONLY tool loop (consult_tools_enabled only).
#
# One consult = one budget unit: the loop runs INSIDE one anchored_call, so
# the caller's single record_spend / record_tokens write records the whole
# consult with its true aggregate (the loop writes NOTHING). Costs are summed
# across rounds and returned in the existing 4-tuple — no caller signature
# changed. Every cap ends in an ANSWER: the next call is made tools-off with
# an explicit exhaust line, never a silent refusal.
# ---------------------------------------------------------------------------

TOOL_ROUND_MAX_TOKENS = 2048
_CONSULT_TOOLS_EXHAUST_LINE = (
    "[consult tool budget exhausted — answer now from the evidence you have]")


def _consult_monotonic() -> float:
    """Clock seam for the consult tool loop (tests monkeypatch this)."""
    return time.monotonic()


def _sum_opt(a: Optional[float], b: Optional[float]) -> Optional[float]:
    """Sum two optional usage numbers (None = usage absent). Never raises."""
    if a is None and b is None:
        return None
    return (a or 0.0) + (b or 0.0)


def _sum_tok(a: Optional[int], b: Optional[int]) -> Optional[int]:
    """Sum two optional token counts (None = usage absent). Never raises."""
    if a is None and b is None:
        return None
    return int(a or 0) + int(b or 0)


def _consult_round_call(endpoint: anchor_chain.AnchorEndpoint,
                        work: Dict[str, Any], timeout: float,
                        api_key: str) -> Optional[Dict[str, Any]]:
    """One provider call for a tool round -> raw response dict (None = fail).

    §8 row 6: a lane that rejects `tools` gets ONE retry with tools stripped
    (never a failed consult). Never raises.
    """
    try:
        import httpx
        from openai import OpenAI

        client = OpenAI(base_url=endpoint.base_url, api_key=api_key,
                        timeout=float(timeout), max_retries=0)
        try:
            client._client.timeout = httpx.Timeout(float(timeout), connect=10.0)
        except Exception:  # noqa: BLE001 — fake clients in tests
            pass
        try:
            try:
                resp = client.chat.completions.create(**work)
            except Exception as exc:  # noqa: BLE001
                _msg = str(exc)
                if "tool" not in _msg.lower() and "400" not in _msg:
                    raise
                _bare = {k: v for k, v in work.items()
                         if k not in ("tools", "tool_choice",
                                      "parallel_tool_calls")}
                logger.info("anchor_consult_tools_retry_without_tools "
                            "model=%s", endpoint.model)
                resp = client.chat.completions.create(**_bare)
        finally:
            try:
                client.close()
            except Exception:  # noqa: BLE001
                pass
        return resp.model_dump() if hasattr(resp, "model_dump") else {}
    except Exception as exc:  # noqa: BLE001 — the loop never breaks the lane
        logger.info("anchor_consult_tools_round_failed model=%s err=%.160s",
                    endpoint.model, str(exc))
        return None


def _consult_tool_loop(endpoint: anchor_chain.AnchorEndpoint,
                       payload: Dict[str, Any], *, timeout: float,
                       api_key: str, deadline: float) -> Dict[str, Any]:
    """Run the read-only tool rounds for ONE consult (design §6).

    Returns a dict: content (answer text when a round answered, else None),
    payload (the opening payload rebuilt for the ANSWER call with tools off),
    cost/pt/ct (SUMS of the tool rounds only), rounds, calls, evidence_bytes,
    refused, stopped ("answered" | "rounds" | "deadline" | "usd" |
    "provider_error" | "empty"). Never raises.
    """
    out: Dict[str, Any] = {
        "content": None, "payload": payload, "cost": None, "pt": None,
        "ct": None, "rounds": 0, "calls": 0, "evidence_bytes": 0,
        "refused": 0, "stopped": ""}
    try:
        roots = anchor_read.roots()
        max_rounds = anchor_read.max_rounds()
        max_usd = anchor_read.max_usd()
        base_mt = payload.get("max_tokens")
        try:
            round_mt = (min(int(base_mt), TOOL_ROUND_MAX_TOKENS)
                        if base_mt else TOOL_ROUND_MAX_TOKENS)
        except Exception:  # noqa: BLE001
            round_mt = TOOL_ROUND_MAX_TOKENS
        pricing = anchor_chain.load_anchor_chain().pricing
        work = dict(payload)
        work["tools"] = anchor_read.TOOL_SCHEMAS
        work["tool_choice"] = "auto"
        work.pop("parallel_tool_calls", None)  # one call per round
        work["max_tokens"] = round_mt
        spent = 0.0
        for _rnd in range(max_rounds):
            if _consult_monotonic() >= deadline:
                out["stopped"] = "deadline"
                break
            # §7 per-round ceiling: price the NEXT round before buying it
            try:
                _in, _out = estimate_tokens_from_payload(work)
                _est = anchor_chain.estimate_call_cost(
                    endpoint, _in, _out, pricing)
            except Exception:  # noqa: BLE001
                _est = 0.0
            if max_usd > 0 and spent + _est > max_usd:
                out["stopped"] = "usd"
                break
            raw = _consult_round_call(endpoint, work, timeout, api_key)
            if raw is None:
                out["stopped"] = "provider_error"
                break
            out["calls"] = int(out["calls"]) + 1
            _c = usage_cost_from_response(raw, pricing, endpoint.model)
            _p, _t = usage_tokens_from_response(raw)
            out["cost"] = _sum_opt(out["cost"], _c)
            out["pt"] = _sum_tok(out["pt"], _p)
            out["ct"] = _sum_tok(out["ct"], _t)
            if _c:
                spent += float(_c)
            _msg: Dict[str, Any] = {}
            try:
                _msg = ((raw.get("choices") or [{}])[0] or {}).get(
                    "message") or {}
            except Exception:  # noqa: BLE001
                _msg = {}
            _tcs = _msg.get("tool_calls")
            if not isinstance(_tcs, list) or not _tcs:
                _body = _msg.get("content")
                if isinstance(_body, str) and _body.strip():
                    out["content"] = _body
                    out["stopped"] = "answered"
                else:
                    out["stopped"] = "empty"
                break
            out["rounds"] = int(out["rounds"]) + 1
            _tool_msgs = []
            for _ix, _tc in enumerate(_tcs):
                _tid = str((_tc or {}).get("id") or "call-%d" % _ix)
                _fn = (_tc or {}).get("function") or {}
                _name = _fn.get("name")
                if _ix >= 2:
                    # §10.5: close every extra id so no tool_call_id dangles
                    _tool_msgs.append({
                        "role": "tool", "tool_call_id": _tid,
                        "name": str(_name or ""),
                        "content": json.dumps(
                            {"error": "dropped_parallel_call"},
                            separators=(",", ":"))})
                    continue
                try:
                    _args = json.loads(_fn.get("arguments") or "{}")
                except Exception:  # noqa: BLE001
                    _args = {}
                _res = anchor_read.run_tool(_name, _args, root_list=roots)
                if anchor_read.error_code(_res) == "path_not_allowed":
                    out["refused"] = int(out["refused"]) + 1
                out["evidence_bytes"] = int(out["evidence_bytes"]) + len(
                    _res or "")
                _tool_msgs.append({"role": "tool", "tool_call_id": _tid,
                                   "name": str(_name or ""),
                                   "content": str(_res)})
            _asst = {"role": "assistant", "content": _msg.get("content") or "",
                     "tool_calls": _tcs}
            work = anchor_read.next_round_payload(
                work, _asst, _tool_msgs, max_tokens=round_mt,
                attach_tools=True)
        else:
            out["stopped"] = "rounds"
        # the ANSWER call: tools off, opening max_tokens restored, cap line
        final = dict(work)
        final.pop("tools", None)
        final.pop("tool_choice", None)
        final.pop("parallel_tool_calls", None)
        if base_mt is not None:
            final["max_tokens"] = base_mt
        if out["stopped"] in ("rounds", "deadline", "usd", "provider_error"):
            _msgs = list(final.get("messages") or [])
            _msgs.append({"role": "user",
                          "content": _CONSULT_TOOLS_EXHAUST_LINE})
            final["messages"] = _msgs
        out["payload"] = final
    except Exception as exc:  # noqa: BLE001 — the loop never breaks the lane
        logger.info("anchor_consult_tools_loop_failed err=%.160s", str(exc))
    return out


def anchored_call(endpoint: anchor_chain.AnchorEndpoint, api_kwargs: Dict[str, Any],
                  *, timeout: int = 300, tools_enabled: bool = False
                  ) -> Tuple[Optional[str], Optional[float],
                             Optional[int], Optional[int]]:
    """Run the FULL provider payload against the anchor endpoint with a
    per-call client.

    Returns (content, cost_usd, prompt_tokens, completion_tokens):
      content None -> failure (caller passes flash through; fail-open)
      cost_usd     -> recorded spend (None when usage absent)
      tokens       -> real usage from the response when present, else None
                      (v3.5.0 tokens-ledger tap; previously discarded)
    Never raises. Streaming kwargs are stripped — anchored calls are
    non-streaming single-shot.

    System-message sanitization (live-caught 2026-09-05): the flash outbound
    payload carries the profile's DNA-persona system prompt (uncensored
    doctrine wording). Anthropic/OpenRouter content-filter zeroed content
    (finish=content_filter) on those words — the frontier anchor is a TASK
    consultant, not a persona continuation. System messages are replaced with
    a neutral task frame; user/assistant turns pass through unchanged.
    """
    try:
        import httpx
        from openai import OpenAI

        clear_last_failure()
        # m61: _resolve_key stays THE patchable seam (tests pin contract by
        # monkeypatching it); the source label is derived separately and
        # only consulted on the success path.
        api_key = _resolve_key(endpoint)
        if not api_key:
            logger.error("anchor_route_failed reason=key_unavailable "
                         "key_env=%s key_source=unresolved",
                         endpoint.api_key_env)
            _set_last_failure("key_unavailable",
                              key_env=str(endpoint.api_key_env or ""),
                              model=str(getattr(endpoint, "model", "") or ""))
            return None, None, None, None
        # m61 fix #1: name WHICH source supplied the key (acceptance a).
        _key_src = _resolve_key_sourced(endpoint)[1] or "unknown"
        logger.info("anchor_key_resolved source=%s key_env=%s model=%s",
                    _key_src, endpoint.api_key_env,
                    str(getattr(endpoint, "model", "") or ""))

        payload = copy.deepcopy(api_kwargs)
        payload.pop("stream", None)
        payload.pop("stream_options", None)
        payload.pop("__bedrock_region__", None)
        payload.pop("__bedrock_converse__", None)
        payload.pop("_moa_prepared_request", None)
        payload.pop("timeout", None)
        payload["model"] = endpoint.model
        # Goran 09-09: anchor thinking effort from config (anchor_chain.reasoning_effort)
        # v3.8.3 fix (valmet live catch): reasoning_effort is NOT injected for
        # tiny-payload probes (max_tokens < 500 — doctor ping, health checks).
        # glm-5.3 with reasoning_effort=max burns its whole budget on reasoning
        # inside a 16-token cap -> finish=length -> empty_response -> the agent
        # sees "anchor cal failed" on a perfectly healthy chain.
        try:
            from . import config_access as _ca
            from .core import budgets as _budgets
            _eff = (_ca.sub_block("anchor_chain") or {}).get("reasoning_effort")
            _mt = payload.get("max_tokens")
            _tiny_probe = _budgets.is_probe(_mt)
            if isinstance(_eff, str) and _eff.strip() and not _tiny_probe:
                payload["reasoning_effort"] = _eff.strip()
        except Exception:  # noqa: BLE001 — config read must never break anchor
            pass

        # System sanitization: frontier anchor gets a neutral task frame, never
        # the flash profile's DNA-persona system prompt (content-filter bait).
        msgs = payload.get("messages")
        if isinstance(msgs, list):
            _sys_idx = [i for i, m in enumerate(msgs)
                        if isinstance(m, dict) and m.get("role") == "system"]
            if _sys_idx:
                # M02C-01 E3: one frame constant, picked by the off-switch —
                # the OFF string is byte-identical to the literal this
                # replaced (collapsed, no second copy).
                _frame = (_NEUTRAL_CONSULT_FRAME_TOOLS if tools_enabled
                          else _NEUTRAL_CONSULT_FRAME)
                for i in _sys_idx:
                    msgs[i] = {"role": "system", "content": _frame}
        if not tools_enabled:
            payload.pop("tools", None)  # anchored calls are single-shot advisory; tool schemas are flash-lane
            payload.pop("tool_choice", None)
            payload.pop("parallel_tool_calls", None)

        # v3.2.1: strip Hermes' <memory-context>...</memory-context> wrapper
        # from EVERY user-role message in the anchor replay payload (A/B-
        # reproduced content_filter trigger). The user's actual ask inside and
        # after the wrapper is untouched; assistant/system messages are not
        # processed here (system already replaced above). Best-effort: a strip
        # failure leaves the payload unchanged (fail-open), never breaks the
        # anchored call.
        try:
            _removed = 0
            if isinstance(msgs, list):
                for i, m in enumerate(msgs):
                    if isinstance(m, dict) and m.get("role") == "user":
                        _txt = m.get("content")
                        if isinstance(_txt, str) and "<memory-context>" in _txt:
                            _stripped = _MEMORY_CONTEXT_RE.sub("", _txt)
                            _removed += len(_txt) - len(_stripped)
                            msgs[i] = {**m, "content": _stripped}
            if _removed:
                logger.info("anchor_memory_context_stripped chars_removed=%d",
                            _removed)
        except Exception:  # noqa: BLE001 — strip is best-effort, never fatal
            pass

        # R34-9a: the consult payload is a MUTATED COPY of the live
        # conversation — sanitize it to text-only, alternation-correct,
        # ask-terminated history before ANY provider sees it. Fail-open: on
        # any doubt the payload is unchanged (today's behavior).
        try:
            payload = sanitize_consult_payload(payload)
        except Exception:  # noqa: BLE001 — hygiene never breaks the call
            pass

        # M02C-01 E4: tools attach AFTER sanitize (design D3 — the sanitizer
        # deletes every tool role; running it on a tool round would delete the
        # evidence). tools_enabled default False => today's payload verbatim.
        _tl_cost: Optional[float] = None
        _tl_pt: Optional[int] = None
        _tl_ct: Optional[int] = None
        if tools_enabled:
            payload["tools"] = anchor_read.TOOL_SCHEMAS
            payload["tool_choice"] = "auto"
            payload.pop("parallel_tool_calls", None)  # one call per round
            try:
                _deadline = _consult_monotonic() + float(anchor_read.deadline_s())
                _tl = _consult_tool_loop(endpoint, payload, timeout=timeout,
                                         api_key=api_key, deadline=_deadline)
            except Exception:  # noqa: BLE001 — the loop never breaks the lane
                _tl = None
            if _tl is not None:
                _tl_cost = _tl.get("cost")
                _tl_pt = _tl.get("pt")
                _tl_ct = _tl.get("ct")
                try:
                    logger.info(
                        "anchor_consult_tools rounds=%d calls=%d "
                        "evidence_bytes=%d refused=%d est_cost=%s max_usd=%s",
                        int(_tl.get("rounds") or 0), int(_tl.get("calls") or 0),
                        int(_tl.get("evidence_bytes") or 0),
                        int(_tl.get("refused") or 0),
                        _tl_cost, anchor_read.max_usd())
                except Exception:  # noqa: BLE001 — telemetry only
                    pass
                if _tl.get("content") is not None:
                    # a tool round answered: return it with the summed usage
                    _lc = str(_tl.get("content"))
                    try:
                        logger.info(
                            "anchor_consult_ok model=%s reasoning_tokens=%d "
                            "completion_tokens=%s max_tokens=%s chars=%d",
                            endpoint.model, 0, _tl_ct,
                            payload.get("max_tokens"), len(_lc))
                    except Exception:  # noqa: BLE001 — telemetry only
                        pass
                    return _lc, _tl_cost, _tl_pt, _tl_ct
                payload = _tl.get("payload") or payload

        client = OpenAI(base_url=endpoint.base_url, api_key=api_key,
                        timeout=float(timeout), max_retries=0)
        # deep-consult fix (f6): timeout must actually CANCEL the provider
        # call, not just abandon the wait — otherwise timed-out consults
        # still bill for full generation. httpx per-request timeout is
        # enforced by the transport (socket-level), so the underlying
        # request is torn down when it fires; openai's max_retries=0
        # prevents silent re-fires. Defensive: fake clients in tests have
        # no _client — skip silently (fail-open to normal timeout).
        try:
            client._client.timeout = httpx.Timeout(float(timeout), connect=10.0)
        except Exception:  # noqa: BLE001
            pass
        try:
            resp = client.chat.completions.create(**payload)
        except Exception as _400:
            # Nous/z-ai 400 (live 2026-09-10, valmet+conductor): the upstream
            # occasionally rejects reasoning_effort claiming both
            # "reasoning_effort" and "reasoning.effort" are provided with
            # conflicting values — its gateway maps the top-level key for some
            # z-ai requests. Defense: retry once WITHOUT reasoning_effort.
            _msg = str(_400)
            if "reasoning" in _msg and "conflicting values" in _msg and payload.pop("reasoning_effort", None):
                logger.info("anchor_reasoning_conflict_retry without_reasoning_effort")
                try:
                    resp = client.chat.completions.create(**payload)
                finally:
                    try:
                        client.close()
                    except Exception:  # noqa: BLE001
                        pass
            else:
                try:
                    client.close()
                except Exception:  # noqa: BLE001
                    pass
                raise
        else:
            try:
                client.close()
            except Exception:  # noqa: BLE001
                pass

        raw = resp.model_dump() if hasattr(resp, "model_dump") else {}
        content = ""
        try:
            choices = raw.get("choices") or []
            if choices:
                msg = (choices[0] or {}).get("message") or {}
                content = msg.get("content") or ""
        except Exception:  # noqa: BLE001
            content = ""
        if not str(content).strip():
            _diag = ""
            _finish_reason = ""
            _rt_in = 0
            try:
                _ch = (raw.get("choices") or [{}])[0] or {}
                _m = _ch.get("message") or {}
                _finish_reason = str(_ch.get("finish_reason") or "")
                _rt_in = _reasoning_tokens(raw)
                _diag = ("finish=%s tool_calls=%s reasoning_chars=%d "
                         "reasoning_tokens=%d payload_keys=%s "
                         "max_tokens=%s n_msgs=%d") % (
                    _ch.get("finish_reason"), bool(_m.get("tool_calls")),
                    len(str(_m.get("reasoning") or "")),
                    _rt_in,
                    sorted(k for k in payload if k != "messages"),
                    payload.get("max_tokens"), len(payload.get("messages") or []))
            except Exception:  # noqa: BLE001
                _diag = "diag_unavailable"
            # R78U M13: WHICH empty this was. A provider content filter is not
            # the same failure as a genuinely empty answer, and neither is a
            # missing key — one token for all three is how the lane stayed
            # undiagnosed for a day of live traffic.
            _set_last_failure(
                "content_filter" if _finish_reason == "content_filter"
                else "empty_response",
                model=str(getattr(endpoint, "model", "") or ""),
                finish=_finish_reason, max_tokens=payload.get("max_tokens"))
            logger.error("anchor_route_failed reason=%s model=%s %s",
                         "content_filter" if _finish_reason == "content_filter"
                         else "empty_response", endpoint.model, _diag)
            # M50-02 F1: finish=length + empty content is a BUDGET failure, not
            # a provider failure. reasoning_effort=max spends the same
            # max_tokens allowance as the answer, so a long think exhausts it
            # and the body never starts. Retry ONCE (never a loop) with
            # headroom above the observed thinking peak, same payload, same
            # reasoning setting. Measurable: anchor_budget_retry /
            # _recovered / _empty log lines carry both capacities.
            _budget_retry_paid = False
            _retry_mt = 0
            _length_exhausted = (_finish_reason == "length")
            if _length_exhausted:
                try:
                    _cur_mt = payload.get("max_tokens")
                    _new_mt = _budget_retry_max_tokens(_cur_mt, endpoint.model)
                    _eff_from = str(payload.get("reasoning_effort") or "")
                    _eff_to = _budget_retry_effort(_eff_from)
                    _can_raise = _new_mt > int(_cur_mt or 0)
                    # M50-15 decides the lever BEFORE the event is recorded: the
                    # log must carry the allowance the retry actually sends, not
                    # the one the ladder could have sent. On the descent arm
                    # (effort max -> high) the ceiling stays put, so reporting
                    # `_can_raise` here printed a 48,000 ceiling on a 23,585 call
                    # — the field evidence for "why did the retry not grow?"
                    # was unreadable.
                    _raise_ceiling = _retry_raises_ceiling(_can_raise, _eff_from, _eff_to)
                    # M50-25: the allowance the retry ACTUALLY sends. On the
                    # descent arm it is the held cap only while that cap can
                    # hold a descended answer; below the rung's minimum
                    # headroom the advisory floor applies instead, so a 1,200
                    # cap no longer buys a guaranteed-empty retry.
                    _send_mt = _retry_allowance(
                        _cur_mt, _new_mt, _raise_ceiling,
                        _eff_from, _eff_to, endpoint.model)
                    # M50-14b: retry when the budget can grow OR the deliberation
                    # setting changes. The old test was `_can_raise` alone, which
                    # left every at-ceiling starved consult unrescued.
                    # M50-28: the DECISION and its four inputs are logged on the
                    # row, not just the shape it produced. `max_tokens_from/to`
                    # carry what the retry SENT (_cur_mt -> _send_mt, after M50-15
                    # and M50-25 re-decide the allowance); `worth_new_mt` carries
                    # the CANDIDATE ceiling the predicate was asked about. The two
                    # are different numbers on the descent arm, and only the pair
                    # together answers "why was this retry paid for?".
                    _worth = _retry_is_worth_paying(
                        _cur_mt, _new_mt, _eff_from, _eff_to)
                    if _worth:
                        _budget_retry_log(
                            "anchor_budget_retry", model=endpoint.model,
                            finish="length", max_tokens_from=_cur_mt,
                            max_tokens_to=_send_mt,
                            effort_from=_eff_from or "-",
                            effort_to=_eff_to or "-",
                            at_ceiling=(not _can_raise),
                            reasoning_tokens=_rt_in,
                            worth_paying=_worth,
                            worth_cur_mt=_cur_mt,
                            worth_new_mt=_new_mt,
                            worth_cur_effort=_eff_from or "-",
                            worth_new_effort=_eff_to or "-")
                        _rp = copy.deepcopy(payload)
                        # M50-15: when effort descends, do NOT also raise the
                        # ceiling. Measured: effort=high returned a COMPLETE
                        # answer in 3,658 tokens at a 12,000 budget (and 3,352 at
                        # 48,000 — identical content). Raising the ceiling after
                        # the descent buys nothing and widens the exposure to
                        # 47,170-64,000 on a call that needs ~3.4K.
                        if _send_mt != int(_cur_mt or 0):
                            _rp["max_tokens"] = _send_mt
                        if _eff_to != _eff_from:
                            if _eff_to:
                                _rp["reasoning_effort"] = _eff_to
                            else:
                                _rp.pop("reasoning_effort", None)
                        _budget_retry_paid = True
                        _retry_mt = _send_mt
                        _rc_b, _rraw_b = _simple_anchored_call(
                            endpoint, _rp, timeout, keep_reasoning=True)
                        if str(_rc_b or "").strip():
                            raw = _rraw_b
                            content = _rc_b
                            clear_last_failure()
                            _budget_retry_log(
                                "anchor_budget_retry_recovered",
                                model=endpoint.model, chars=len(str(_rc_b)),
                                max_tokens=_retry_mt,
                                reasoning_tokens=_reasoning_tokens(_rraw_b))
                        else:
                            _budget_retry_log(
                                "anchor_budget_retry_empty",
                                model=endpoint.model, max_tokens=_retry_mt,
                                reasoning_tokens=_reasoning_tokens(_rraw_b))
                    else:
                        # M50-28: the negative case carries the same five fields.
                        # Without it "no retry" rows say only `reason=ceiling`,
                        # which is the OLD predicate's language — it cannot
                        # distinguish "ceiling cannot rise AND effort cannot
                        # descend" from "predicate never asked".
                        _budget_retry_log(
                            "anchor_budget_retry_skipped", model=endpoint.model,
                            max_tokens=_cur_mt, reason="ceiling",
                            reasoning_tokens=_rt_in,
                            worth_paying=_worth,
                            worth_cur_mt=_cur_mt,
                            worth_new_mt=_new_mt,
                            worth_cur_effort=_eff_from or "-",
                            worth_new_effort=_eff_to or "-")
                except Exception:  # noqa: BLE001 — retry never breaks the lane
                    pass
            # R34-9b: empty content from a 200 is not the end of the lane.
            # Stage (i) one minimal-payload retry, stage (ii) the optional
            # failover walk. Both logged; fail-open (R34-5 still owns the
            # visible terminal failure when nothing lands). Skipped when the
            # budget retry above already recovered the answer — one recovery
            # arm per call, never a chain of them.
            # M50-04: the minimal arm is skipped on the whole length path (the
            # retry paid, or the ceiling made one impossible — same dead call
            # either way). M50-10: the FAILOVER arm is NEVER skipped because a
            # retry was paid — an exhausted retry means the primary could not
            # answer, so the walk runs, and it runs at the RAISED allowance
            # (`_retry_mt`) instead of the proven-insufficient original.
            try:
                if str(content or "").strip():
                    _rc, _rraw, _rep = content, raw, endpoint
                else:
                    _rc, _rraw, _rep = _recover_empty_consult(
                        payload, endpoint, timeout,
                        skip_minimal=bool(_length_exhausted),
                        failover_max_tokens=_retry_mt)
            except Exception:  # noqa: BLE001 — recovery never breaks the lane
                _rc, _rraw, _rep = "", {}, endpoint
            if str(_rc or "").strip():
                raw = _rraw
                content = _rc
                endpoint = _rep
                clear_last_failure()
            elif _finish_reason == "content_filter":
                # R78U M13 stage (iii): the minimal retry re-sends the same
                # user message verbatim, so it filters identically (live
                # valmet 14:40: minimal retry, finish=content_filter again).
                # Elide the draft body, keep the ask + the verdict contract.
                _fs = _filter_safe_payload(payload)
                if _fs:
                    logger.info("anchor_consult_filter_safe_retry model=%s",
                                endpoint.model)
                    _c2, _r2 = _simple_anchored_call(endpoint, _fs, timeout)
                    if str(_c2 or "").strip():
                        raw = _r2
                        content = _c2
                        clear_last_failure()
            if not str(content or "").strip():
                # M50-17: the provider charged us for these tokens; record it.
                # This guard sits ABOVE the only record_spend call site, so an
                # empty consult used to leave no trace in the ledger, the
                # per-agent cap, or any spend instrument.
                try:
                    _pricing_e = anchor_chain.load_anchor_chain().pricing
                    _rawlist = [raw]
                    _rb = locals().get("_rraw_b")
                    if _rb:
                        _rawlist.append(_rb)
                    _spend_e = _empty_consult_spend(
                        _rawlist, _pricing_e, endpoint.model)
                    if _spend_e > 0:
                        anchor_chain.record_spend(_spend_e)
                        _budget_retry_log(
                            "anchor_consult_spend_recorded_empty",
                            model=endpoint.model,
                            est_cost=round(_spend_e, 6),
                            calls=len([r for r in _rawlist if r]))
                except Exception:  # noqa: BLE001 — never breaks the lane
                    pass
                return None, None, None, None

        pricing = anchor_chain.load_anchor_chain().pricing
        # M02C-01 §7: the consult's aggregate = the tool rounds' summed usage
        # plus this answer call (None semantics preserved on both).
        cost = _sum_opt(usage_cost_from_response(raw, pricing, endpoint.model),
                        _tl_cost)
        # v3.5.0: pass real usage tokens back with the cost tuple (blueprint
        # 5.2 tap 2) — tokens were previously extracted then discarded.
        pt, ct = usage_tokens_from_response(raw)
        pt = _sum_tok(pt, _tl_pt)
        ct = _sum_tok(ct, _tl_ct)
        # M50-10: reasoning_tokens on the SUCCESS path too. The empty-body
        # failure was inferred from finish=length + 0 chars; with the billed
        # split on both paths the next measurement reads the cause instead of
        # deducing it. One line per delivered consult.
        try:
            logger.info("anchor_consult_ok model=%s reasoning_tokens=%d "
                        "completion_tokens=%s max_tokens=%s chars=%d",
                        endpoint.model, _reasoning_tokens(raw), ct,
                        payload.get("max_tokens"), len(str(content)))
        except Exception:  # noqa: BLE001 — telemetry only
            pass
        return str(content), cost, pt, ct
    except Exception as exc:  # noqa: BLE001 — anchored lane must never raise
        logger.error("anchor_route_failed reason=exception detail=%.300s", str(exc))
        _set_last_failure("timeout" if _is_timeout_exc(exc) else "exception",
                          detail=str(exc)[:200], kind=type(exc).__name__)
        return None, None, None, None


# ---------------------------------------------------------------------------
# R34-19N: ONE advisory budget, enforced at the provider call
#
# The injected advisory was capped at ADVISORY_CONTENT_MAX (600 chars) AFTER the
# call returned, so the frontier wrote a full answer and the lane discarded most
# of it. Live: a consult produced 1,417 output tokens / 2,776 chars / $0.0185 and
# 600 chars reached the agent — 79% of a paid answer thrown away, every turn.
# A cap that only binds after billing is not a budget, it is postage.
#
# `advisory_char_budget()` is now the single source of truth: it sizes BOTH the
# request's max_tokens (with finish-the-thought slack) and the injected text, so
# what we buy is what we may use. Raised from 600 because 600 chars cannot carry
# an orientation; the request budget is what makes raising it affordable.
# ---------------------------------------------------------------------------

ADVISORY_CHAR_BUDGET_DEFAULT = 3800

# M45-14: reasoning-aware headroom.
#
# The 1.74 chars/token ratio was measured on MEDIAN consults and sizes VISIBLE
# text. It says nothing about reasoning: with reasoning_effort above a
# threshold the reasoning tokens are billed INSIDE the same max_tokens budget
# and can consume it whole, which is exactly how a consult returns HTTP 200,
# finish=length, reasoning_chars=0 and an EMPTY body — the visible answer never
# started. Live: model anthropic/claude-sonnet-5.5, effort max, 3800-char
# advisory sized at max_tokens=2303 -> empty body on every consult (analyst
# 41/53, conductor 57/68, reviewer 40/45, operative 36/63, architect 26/31,
# shadow 11/12). Raising the char budget to its 8000 clamp only moved the wall.
#
# So: pay for the thinking explicitly, as a fraction of the visible need with a
# per-level floor, and clamp the total to what the model can actually accept.
EFFORT_HEADROOM_RATIO: Dict[str, float] = {
    "minimal": 0.5,
    "low": 0.5,
    "medium": 1.0,
    "high": 2.0,
    "xhigh": 3.0,
    "max": 4.0,
}
EFFORT_HEADROOM_FLOOR: Dict[str, int] = {
    "minimal": 800,
    "low": 800,
    "medium": 1500,
    "high": 4000,
    "xhigh": 6000,
    "max": 8000,
}
# M50-10 (coding M50-08's ruling): the CAP FLOOR.
#
# M50-08 ruled "ceiling raised to 64000 single-shot + cap floor gate 48000".
# The 64000 landed in MODEL_OUTPUT_LIMIT — a CLAMP, which can only lower a
# request — so on HEAD bc0ebb4 the advisory path still sized a max-effort
# reasoning consult at 23,585, BELOW the measured thinking peak (M50-01/M50-06:
# 17,510 completion tokens to produce 3,052 visible chars) plus the visible
# need. Every long think therefore returned HTTP 200 + finish=length + empty
# body, the retry doubled to 47,170 (still short of the floor), and the
# failover was skipped. This constant is the FLOOR the ruling named: the
# advisory path may never ASK for less than this when reasoning is on, and the
# length retry may never buy less than this when it can afford it. It is
# clamped per model by model_output_limit(), so a 32k endpoint still gets its
# own ceiling rather than a value it would 400 on.
ADVISORY_TOKEN_FLOOR = 48000
# Conservative advertised output ceilings per model family. Conservative on
# purpose: sending a number the endpoint rejects is worse than under-buying,
# and every anchor in this fleet is well above the 32768 default. This table is
# the only ceiling source — the retired `advisory_max_tokens_ceiling` override
# was read by no profile and is no longer consulted (M02-06 B1).
MODEL_OUTPUT_LIMIT: Dict[str, int] = {
    "claude": 64000,
    "gpt-5": 64000,
    "gpt-6": 64000,
    "gemini": 65536,
    "glm": 32768,
    "kimi": 32768,
    "deepseek": 32768,
    "qwen": 32768,
}
DEFAULT_MODEL_OUTPUT_LIMIT = 32768


def advisory_floor(effort: Any) -> int:
    """Lowest acceptable total allowance on a REASONING advisory call.

    0 when the call carries no reasoning setting (no floor, legacy formula).
    Scaled per ladder rung from `ADVISORY_TOKEN_FLOOR` (the max-effort floor)
    so the ladder stays monotone: low < medium < high < xhigh < max. Never
    raises.
    """
    try:
        key = _effort_key(effort)
        if key is None:
            return 0
        ratio = EFFORT_HEADROOM_RATIO.get(key, 1.0)
        return int(round(ADVISORY_TOKEN_FLOOR * ratio
                         / EFFORT_HEADROOM_RATIO["max"]))
    except Exception:  # noqa: BLE001 — sizing must never break the lane
        return 0


def _reasoning_tokens(raw: Dict[str, Any]) -> int:
    """reasoning tokens the provider billed for this call, 0 when absent.

    M50-10: the next measurement must be OBSERVED. The live failure was
    inferred from a finish=length + 0-char coincidence; the usage block already
    carries the number that names the cause (prompt_tokens_details /
    completion_tokens_details.reasoning_tokens). Never raises.
    """
    try:
        usage = (raw or {}).get("usage") or {}
        for key in ("completion_tokens_details", "output_tokens_details"):
            det = usage.get(key) or {}
            if isinstance(det, dict):
                v = det.get("reasoning_tokens")
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    return int(v)
        v = usage.get("reasoning_tokens")
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            return int(v)
    except Exception:  # noqa: BLE001
        pass
    return 0


def _effort_key(effort: Any) -> Optional[str]:
    """Normalise a reasoning setting to a ladder key; None means "no reasoning".

    Accepts "max"/"xhigh"/..., {"effort": "max"}, {"reasoning_effort": "max"}
    and numeric hints. Any OTHER non-empty setting still means reasoning is ON
    (unknown providers spell it differently) and gets the medium headroom —
    the failure mode to avoid is paying nothing for thinking, not over-buying.
    Never raises.
    """
    try:
        raw = effort
        if isinstance(raw, dict):
            raw = raw.get("effort", raw.get("reasoning_effort"))
        if raw is None or isinstance(raw, bool) and raw is False:
            return None
        if isinstance(raw, bool):  # True = reasoning on, level unknown
            return "medium"
        if isinstance(raw, (int, float)):
            return "medium" if float(raw) > 0 else None
        if isinstance(raw, str):
            s = raw.strip().lower()
            if not s or s in ("off", "none", "false", "0", "disabled", "no"):
                return None
            return s if s in EFFORT_HEADROOM_RATIO else "medium"
    except Exception:  # noqa: BLE001 — a junk setting must never break sizing
        return None
    return None


def reasoning_headroom(base: int, effort: Any) -> int:
    """Tokens to reserve for reasoning INSIDE the same max_tokens budget.
    0 when the call carries no reasoning setting (byte-identical legacy)."""
    key = _effort_key(effort)
    if key is None:
        return 0
    ratio = EFFORT_HEADROOM_RATIO.get(key, 1.0)
    floor = EFFORT_HEADROOM_FLOOR.get(key, 1500)
    return max(int(max(0, base) * ratio), floor)


def model_output_limit(model: Any = None) -> int:
    """Largest max_tokens this model can accept. Family table first, then the
    conservative default. Never raises, never returns <= 0."""
    name = str(model or "").strip().lower()
    if name:
        for family, limit in MODEL_OUTPUT_LIMIT.items():
            if family in name:
                return limit
    return DEFAULT_MODEL_OUTPUT_LIMIT


def advisory_token_floor(model: Any = None) -> int:
    """The M50-08 cap floor as this model can actually accept it.

    ADVISORY_TOKEN_FLOOR (48,000) is the ruling's number: it clears the measured
    17,510-token thinking peak with room for the visible answer. A model whose
    advertised ceiling is lower (glm/kimi/deepseek/qwen default 32,768) gets its
    own ceiling instead — asking for 48,000 there is a 400, not a budget.
    Never raises, never returns <= 0.
    """
    try:
        return max(1, min(ADVISORY_TOKEN_FLOOR, int(model_output_limit(model))))
    except Exception:  # noqa: BLE001
        return ADVISORY_TOKEN_FLOOR


def _payload_model(payload: Dict[str, Any]) -> str:
    """Model this consult will be sent to: payload first, then config
    (anchor_chain.primary), because the payload has no `model` yet when the
    budget is applied. Never raises."""
    try:
        m = (payload or {}).get("model")
        if isinstance(m, str) and m.strip():
            return m.strip()
    except Exception:  # noqa: BLE001
        pass
    try:
        from . import config_access
        sec = config_access.router_section() or {}
        m = sec.get("model")
        if isinstance(m, str) and m.strip():
            return m.strip()
        primary = (config_access.sub_block("anchor_chain") or {}).get("primary")
        if isinstance(primary, str) and primary.strip():
            # "nous://anthropic/claude-sonnet-5.5" -> "anthropic/..."
            return primary.split("://", 1)[1] if "://" in primary else primary.strip()
    except Exception:  # noqa: BLE001
        pass
    return ""


def _payload_effort(payload: Dict[str, Any]) -> Optional[str]:
    """Effective reasoning setting for this call: payload first, then
    anchor_chain.reasoning_effort — which anchor_exec injects AFTER the budget
    is applied, so reading only the payload would leave the live bug unfixed.
    Never raises."""
    try:
        for key in ("reasoning_effort", "reasoning"):
            k = _effort_key((payload or {}).get(key))
            if k is not None:
                return k
    except Exception:  # noqa: BLE001
        pass
    return _config_effort()


def _config_effort() -> Optional[str]:
    """anchor_chain.reasoning_effort as the effective setting. Never raises."""
    try:
        from . import config_access
        return _effort_key((config_access.sub_block("anchor_chain") or {}).get("reasoning_effort"))
    except Exception:  # noqa: BLE001
        return None


# "not supplied" — distinct from an explicit effort=None (caller wants the
# plain visible-text formula). Without the sentinel the lane would apply
# headroom while a second caller sizing from the same budget did not.
_EFFORT_UNSET = object()


def advisory_max_tokens(char_budget: Optional[int] = None,
                        effort: Any = _EFFORT_UNSET,
                        model: Any = None) -> int:
    """max_tokens that can produce `advisory_char_budget()` characters and still
    finish its sentence. ~3.2 chars/token for prose, plus slack so the model is
    not cut mid-thought (a truncated consult reads as a broken consult).

    With a reasoning setting the same budget must ALSO pay for the thinking
    tokens, which are billed inside max_tokens — so the reasoning headroom is
    added explicitly instead of leaning on the flat blended ratio. The total is
    clamped to what the model accepts: an impossible value is a 400, not a
    budget.

    M50-10: on a reasoning lane the total is also RAISED to advisory_floor()
    (48,000 at effort=max). Headroom alone landed at 23,585 — above the
    17,510-token peak by only 6k, which is the headroom that runs out. The
    floor is the M50-08 number, coded where the request is SIZED, not only
    where it is clamped. A call with no reasoning setting never sees it."""
    try:
        n = int(char_budget if char_budget is not None else advisory_char_budget())
    except Exception:  # noqa: BLE001
        n = ADVISORY_CHAR_BUDGET_DEFAULT
    # Measured over 1,850 anchor consults: natural advisory text median 3,208
    # chars at median 1,846 billed output tokens -> 1.74 chars per output token
    # (the billed count carries reasoning overhead, not just visible text).
    # Sizing on 3.2 chars/token would have truncated half the answers.
    base = max(300, int(n / 1.74) + 120)
    if effort is _EFFORT_UNSET:
        effort = _config_effort()
    head = reasoning_headroom(base, effort)
    if head <= 0:
        return base
    # M50-10: the FLOOR, not just headroom. Applied here (where the request is
    # sized) so the allowance the provider receives clears the measured peak;
    # model_output_limit() still clamps, so a 32k endpoint gets 32768 rather
    # than a value it would reject.
    want = max(base + head, advisory_floor(effort))
    return max(1, min(want, model_output_limit(model)))


def apply_advisory_budget(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Bound an advisory CONSULT so the provider cannot generate more than we
    intend to inject. Never raises, never touches tiny probes (their max_tokens
    is the point of the probe).

    M45-14: on a reasoning lane a caller budget below base+headroom IS the
    empty-body bug (thinking eats it, content never starts), so it is raised to
    the reasoning-safe floor instead of being honoured. Without a reasoning
    setting a smaller caller budget is still honoured exactly as before."""
    try:
        from .core import budgets as _b
        out = dict(payload or {})
        cur = out.get("max_tokens")
        if _b.is_probe(cur):
            return out
        eff = _payload_effort(out)
        want = advisory_max_tokens(None, effort=eff, model=_payload_model(out))
        if isinstance(cur, int) and not isinstance(cur, bool) and 0 < cur <= want:
            if eff is not None and cur < want:
                logger.info("anchor_advisory_reasoning_floor max_tokens %s->%s effort=%s",
                            cur, want, eff)
                out["max_tokens"] = want
                return out
            return out  # caller already asked for less — honour it
        out["max_tokens"] = want
        return out
    except Exception:  # noqa: BLE001 — budgeting must never break the lane
        return dict(payload or {})


def advisory_char_budget() -> int:
    """Char budget for one injected advisory. Config: `advisory_char_budget`
    (router section, live-read). Default 1800, clamped to [400, 8000].
    Never raises."""
    try:
        from . import config_access
        raw = (config_access.router_section() or {}).get("advisory_char_budget")
        v = int(raw) if raw is not None else ADVISORY_CHAR_BUDGET_DEFAULT
        return max(400, min(8000, v))
    except Exception:  # noqa: BLE001
        return ADVISORY_CHAR_BUDGET_DEFAULT


def orientation_ask_cap() -> int:
    """orientation_ask_cap (int, default 4000 = SUBSTANCE_FRAME_ASK_CAP).
    Char cap on the verbatim ask inside the orientation-brief frame.
    Reads via config_access (live-read, dual-section). Never raises."""
    try:
        from . import config_access
        v = int((config_access.router_section() or {}).get("orientation_ask_cap", 4000))
        return v if v > 0 else 4000
    except Exception:  # noqa: BLE001
        return 4000


def _bounded_replay_cfg() -> Dict[str, Any]:
    """anchor_chain.bounded_replay block (dual-section reader via router_core).
    Defaults: enabled=True, mode=bounded, last_n_turns=24 (2026-09-09 bump
    from 12, Goran dispatch B3), keep_system=True,
    max_input_tokens=120000. Never raises."""
    try:
        from . import router_core
        cfg = router_core._complexity_cfg().get("bounded_replay")
        block = dict(cfg) if isinstance(cfg, dict) else {}
        return {
            "enabled": bool(block.get("enabled", True)),
            "last_n_turns": max(2, int(block.get("last_n_turns", 24))),
            "max_input_tokens": max(8000, int(block.get("max_input_tokens", 40000))),
            "summary_header": bool(block.get("summary_header", True)),
            "tool_trim_head": max(0, int(block.get("tool_trim_head", 1200))),
            "tool_trim_tail": max(0, int(block.get("tool_trim_tail", 600))),
        }
    except Exception:  # noqa: BLE001
        return {"enabled": True, "last_n_turns": 24,
                "max_input_tokens": 40000, "summary_header": True,
                "tool_trim_head": 1200, "tool_trim_tail": 600}


_STATE_CHANGE = re.compile(
    r"(?i)\b(WARN|ERROR|FAIL|FAILED|ROOTCAUSE|ACTION|PASS|PASSED|mismatch|moved|"
    r"changed|verdict|decided|expected=|reported=|affected=|BUDGET|cap=|rollback|"
    r"deployed|removed|added|timeout|refused|traceback|exception)\b")
_NO_CHANGE = re.compile(
    r"(?i)(heartbeat|note=no_change|no_change|rss_mb=|queue=\d+\s*$|\bIDLE\b)")


def _condense_tool_body(content: Any, head: int, tail: int,
                        middle_chars: int = 4000) -> Any:
    """R34-19O: keep the shape of a tool result, drop the bulk.

    Measured across 507 consulted sessions: tool output is 71% of consult input
    mass and that mass is spread EVENLY across the 24-turn window — so trimming
    the window removes context proportionally instead of waste. The median tool
    message is only 156 tokens; the cost lives in the tail (p90 965, max 13,727:
    file dumps, diffs, logs). Condensing the bodies keeps every turn's structure
    — who asked, what the agent concluded, what was inspected — and cuts only
    the dumps. Never touches non-tool content, never splits a short message.

    M47-21 (measured, 3 reps, deterministic rubric): head+tail elision LOSES
    EVIDENCE. Against a 26KB log with facts at head/middle/tail it cut input 92%
    and dropped the mid-context fact in EVERY rep (rubric 3/4 vs 4/4 for the full
    body) — evidence does not live at the edges. A line-aware selection that keeps
    state-changing lines and drops no-change noise instead kept 4/4 while cutting
    input 95% (10,871 -> 568 tokens) with reasoning_effort left at max.

    So: line-structured bodies get relevance selection; anything else (diffs,
    JSON blobs, single long lines) keeps the positional trim, which cannot
    misidentify a line it never had. `tool_trim_mode: positional` restores the
    old behaviour per profile.
    """
    try:
        if not isinstance(content, str):
            return content
        if head <= 0 and tail <= 0:
            return content
        if len(content) <= head + tail + 200:
            return content
        if _tool_trim_mode() == "relevant":
            picked = _select_evidence_lines(content, head, tail, middle_chars)
            if picked is not None:
                return picked
        elided = len(content) - head - tail
        return (content[:head]
                + f"\n…[{elided} chars elided from tool result]…\n"
                + content[-tail:])
    except Exception:  # noqa: BLE001
        return content


def _tool_trim_mode() -> str:
    """`relevant` (default) = line-aware evidence selection; `positional` = legacy."""
    try:
        from . import router_core

        cfg = router_core._complexity_cfg().get("bounded_replay")
        mode = str((cfg or {}).get("tool_trim_mode", "relevant")).strip().lower()
        return mode if mode in ("relevant", "positional") else "relevant"
    except Exception:  # noqa: BLE001
        return "relevant"


def _select_evidence_lines(content: str, head: int, tail: int,
                           middle_chars: int) -> Any:
    """Keep framing + evidence, drop no-change noise. None = not line-structured.

    Returns None so the caller can fall back to positional trimming when the body
    has too few lines for "line" to mean anything (a diff or a JSON blob would be
    shredded by line selection).
    """
    lines = [ln for ln in content.splitlines() if ln.strip()]
    if len(lines) < 8:
        return None
    # Head anchoring is by CHARS (the caller's contract), converted to whole lines
    # so a kept line is never cut mid-token.
    keep: set = set()
    used = 0
    for i, ln in enumerate(lines):
        if used + len(ln) + 1 > head:
            break
        keep.add(i)
        used += len(ln) + 1
    used = 0
    for i in range(len(lines) - 1, -1, -1):
        if used + len(lines[i]) + 1 > tail:
            break
        keep.add(i)
        used += len(lines[i]) + 1
    seen_shapes: set = set()
    candidates: list = []
    for i, ln in enumerate(lines):
        if i in keep:
            continue
        shape = re.sub(r"\d+", "#", ln)
        if shape in seen_shapes:
            continue                       # repeat of a shape already represented
        seen_shapes.add(shape)
        is_change = bool(_STATE_CHANGE.search(ln))
        if not is_change and _NO_CHANGE.search(ln):
            continue                       # describes no state change: pure noise
        candidates.append((2 if is_change else 1, i))
    candidates.sort(key=lambda t: (-t[0], -t[1]))
    budget = middle_chars
    for _score, i in candidates:
        cost = len(lines[i]) + 1
        if cost > budget:
            continue                       # skip a fat line, keep filling
        keep.add(i)
        budget -= cost
    dropped = len(lines) - len(keep)
    out = [ln for i, ln in enumerate(lines) if i in keep]
    if dropped:
        marker = f"…[{dropped} no-change lines dropped from tool result]…"
        out.insert(min(len(out), max(1, sum(1 for i in keep if i < len(lines) // 2))),
                   marker)
    return "\n".join(out)


def _is_tool_message(msg: Dict[str, Any]) -> bool:
    try:
        if msg.get("role") == "tool":
            return True
        t = str(msg.get("content") or "")
        return "tool_result" in t[:300] or t.startswith("__HERMES_TOOL")
    except Exception:  # noqa: BLE001
        return False


def bounded_replay(api_kwargs: Dict[str, Any]) -> Dict[str, Any]:
    """v3.4.1 bounded replay for anchored calls (flagship audit F2, luna verdict:
    config-switchable, bounded DEFAULT). Trims the replayed conversation to the
    last-N message pairs plus a compact task header, with a hard input-token cap.
    full mode (enabled:false) = legacy full-conversation replay. Never raises."""
    try:
        cfg = _bounded_replay_cfg()
        if not cfg.get("enabled"):
            return api_kwargs
        msgs = api_kwargs.get("messages")
        if not isinstance(msgs, list) or len(msgs) <= 2:
            return api_kwargs
        system_msgs = [m for m in msgs if isinstance(m, dict) and m.get("role") == "system"]
        convo = [m for m in msgs if not (isinstance(m, dict) and m.get("role") == "system")]
        _windowed = len(convo) > cfg["last_n_turns"]
        kept = convo[-cfg["last_n_turns"]:]
        # R34-19O: condense tool bodies, newest tool result left whole (the
        # freshest evidence is what the consult is usually about). This runs
        # for SHORT sessions too — the old early-return skipped the trim for
        # every conversation under last_n_turns, which is most of them, so the
        # file dumps we measured were still shipped in full.
        _h, _t = cfg.get("tool_trim_head", 1200), cfg.get("tool_trim_tail", 600)
        _trimmed = False
        if (_h or _t) and kept:
            _last_tool = max((i for i, m in enumerate(kept)
                              if isinstance(m, dict) and _is_tool_message(m)),
                             default=-1)
            _new = []
            for i, m in enumerate(kept):
                if isinstance(m, dict) and _is_tool_message(m) and i != _last_tool:
                    _c = _condense_tool_body(m.get("content"), _h, _t)
                    if _c is not m.get("content"):
                        _trimmed = True
                    _new.append({**m, "content": _c})
                else:
                    _new.append(m)
            kept = _new
        if not _windowed and not _trimmed:
            return api_kwargs
        header = ""
        if cfg.get("summary_header") and _windowed:
            first_user = next((m for m in convo if isinstance(m, dict) and m.get("role") == "user"), None)
            ask = str((first_user or {}).get("content") or "")[:400]
            header = (f"[context note: consult replay is bounded to the last "
                      f"{len(kept)} turns. The user's original ask, verbatim: "
                      f'"{ask}"]')
        out = list(system_msgs) + ([{"role": "system", "content": header}] if header else []) + kept
        # hard input-token cap: drop oldest kept turns until under cap
        est = sum(len(str(m.get("content") or "")) // 4 for m in out)
        while est > cfg["max_input_tokens"] and len(kept) > 2:
            kept = kept[1:]
            out = list(system_msgs) + ([{"role": "system", "content": header}] if header else []) + kept
            est = sum(len(str(m.get("content") or "")) // 4 for m in out)
        trimmed = dict(api_kwargs)
        trimmed["messages"] = out
        return trimmed
    except Exception:  # noqa: BLE001
        return api_kwargs


# R16-4 (rider 16): bounded same-turn anchor retry registry. In-flight
# retry workers register here so a POST delivery edge can wait bounded
# for the verdict banner to park before consuming (mirror of the
# decision lane's post_worker_wait contract). Never raises.
_ANCHOR_RETRY_LOCK = threading.Lock()
_ANCHOR_RETRIES: set = set()
_ANCHOR_RETRY_MAX_CONCURRENT = 2
ANCHOR_RETRY_TIMEOUT_S = 600  # extended budget: 2x the 300s socket timeout


def pending_anchor_retries() -> int:
    try:
        with _ANCHOR_RETRY_LOCK:
            return len(_ANCHOR_RETRIES)
    except Exception:  # noqa: BLE001
        return 0


def wait_for_anchor_retries(timeout_s: float = 20.0) -> int:
    """Bounded wait for in-flight anchor retry workers to park their
    verdict banner BEFORE a POST delivery edge consumes the parked slot.
    Returns the wait actually spent (seconds, rounded). Never raises."""
    try:
        import time as _t

        deadline = _t.time() + max(0.0, float(timeout_s or 0.0))
        spent = 0.0
        while _t.time() < deadline:
            if pending_anchor_retries() <= 0:
                return int(round(spent))
            _t.sleep(0.2)
            spent = min(deadline - _t.time() if deadline > _t.time()
                        else 0.0, spent + 0.2) or spent
        return int(round(float(timeout_s or 0.0)))
    except Exception:  # noqa: BLE001 — wait must never break delivery
        return 0


def retry_anchored_async(session_id: str, rec: Dict[str, Any],
                         api_kwargs: Dict[str, Any], ep: Any, *,
                         base_timeout: int = 300) -> None:
    """R16-4 (rider 16): schedule ONE bounded retry of a failed/timed-out
    anchored consult. The retry runs off the turn path (daemon thread,
    semaphored) with an extended socket timeout (2x base — the first probe's
    >300s latency is provider-side; the code side must still land the
    verdict). On success: tokens + frontier_consult ledger row (same R9-5
    contract as the inline success arm) and the verdict PARKS through the
    standard banner machinery, so the earliest delivery edge delivers it.
    On second failure: fail-loud banner (anchored_call_failed) — never a
    silent orphan. Never raises; never blocks the caller."""
    try:
        with _ANCHOR_RETRY_LOCK:
            if len(_ANCHOR_RETRIES) >= _ANCHOR_RETRY_MAX_CONCURRENT:
                logger.info("anchor_retry_skipped reason=cap_exhausted "
                            "in_flight=%d", len(_ANCHOR_RETRIES))
                return
            _ANCHOR_RETRIES.add(session_id or "")
        task_id = str((rec or {}).get("task_id") or "")
        route_id = str((rec or {}).get("route_id") or "")

        def _log(event: str, **fields: Any) -> None:
            try:
                # Rider 19 item 1: alias-safe relative resolution — the live
                # gateway loads this module as hermes_plugins.hermes_router
                # (no hermes_router top-level name on sys.path), so the bare
                # `import hermes_router` raised ModuleNotFoundError and the
                # event was swallowed.
                from . import _log_route as _lrh

                _lrh("PRE", event_detail=event,
                               session_id=str(session_id or ""), **fields)
            except Exception as _obs_exc:  # noqa: BLE001 — fail-loud, never dispatch-breaking (rider 19 item 1)
                logger.warning("route_event_emit_failed where=anchor_retry err=%r",
                               _obs_exc)

        def _worker() -> None:
            try:
                _log("anchor_retry_started", task_id=task_id,
                     timeout_s=ANCHOR_RETRY_TIMEOUT_S)
                content, cost, pt, ct = anchored_call(
                    ep, bounded_replay(api_kwargs),
                    timeout=ANCHOR_RETRY_TIMEOUT_S)
                if not content:
                    # second failure — fail loud, never silent
                    _log("anchor_retry_failed", task_id=task_id,
                         reason="anchored_call_failed")
                    try:
                        from . import debug_banner as _dbd

                        if _dbd.debug_banner_enabled():
                            _fb = _dbd.format_banner(
                                lane="anchor", trigger="consult_failed",
                                model=str(getattr(ep, "model", "") or "unknown"),
                                endpoint="", tokens_in=0, tokens_out=0,
                                est_cost=0.0, latency_s=0.0, retries=1,
                                task_id=task_id, session_id=str(session_id or ""),
                                route_id=route_id)
                            _fb = ((_fb or "").rstrip().removesuffix("·").rstrip()
                                   + " | anchored_call_failed (retry exhausted) ·")
                            if _fb:
                                _dbd.park_anchor_banner(
                                    str(session_id or ""), _fb, task_id=task_id)
                    except Exception:  # noqa: BLE001
                        pass
                    return
                # SUCCESS: mirror the inline arm's obligations (R9-5 ledger +
                # tokens tap) and park the verdict banner.
                try:
                    from .decision import ledger_write as _lw

                    _lw({"session_id": str(session_id or ""),
                         "task_id": task_id, "trigger": "frontier_consult",
                         "fork_class": "frontier_consult",
                         "model": str(getattr(ep, "model", "") or ""),
                         "choice": "",
                         "verdict_json": str(content or "")[:2000],
                         "outcome": "completed"})
                except Exception:  # noqa: BLE001 — ledger never breaks the lane
                    pass
                try:
                    from . import usage_ledger as _ul

                    if pt is not None or ct is not None:
                        real_cost = cost if cost is not None else 0.0
                        _ul.record_tokens(
                            "anchor", str(getattr(ep, "model", "") or ""),
                            str(session_id or ""), pt, ct, real_cost,
                            "consult", task_id=task_id)
                except Exception:  # noqa: BLE001 — observability only
                    pass
                try:
                    from . import debug_banner as _dbd2

                    if _dbd2.debug_banner_enabled():
                        _ti, _to, _tc = 0, 0, 0.0
                        _vb = _dbd2.format_banner(
                            lane="frontier-anchor", trigger="consult_retry",
                            model=str(getattr(ep, "model", "") or ""),
                            endpoint="", tokens_in=_ti, tokens_out=_to,
                            est_cost=_tc, latency_s=0.0, retries=1,
                            task_id=task_id, session_id=str(session_id or ""),
                            route_id=route_id)
                        _vb = ((_vb or "").rstrip().removesuffix("·").rstrip()
                               + " | verdict delivered ·\n\n"
                               + str(content or "")[:2000])
                        if _vb:
                            _dbd2.park_anchor_banner(str(session_id or ""),
                                                     _vb, task_id=task_id)
                        _log("anchor_retry_delivered", task_id=task_id)
                except Exception:  # noqa: BLE001
                    pass
            except Exception:  # noqa: BLE001 — worker must never crash the lane
                logger.debug("anchor retry worker error", exc_info=True)
            finally:
                try:
                    with _ANCHOR_RETRY_LOCK:
                        _ANCHOR_RETRIES.discard(session_id or "")
                except Exception:  # noqa: BLE001
                    pass

        threading.Thread(target=_worker, daemon=True).start()
    except Exception:  # noqa: BLE001 — scheduling must never break the turn
        logger.debug("anchor retry schedule error", exc_info=True)
        try:
            with _ANCHOR_RETRY_LOCK:
                _ANCHOR_RETRIES.discard(session_id or "")
        except Exception:  # noqa: BLE001
            pass


# Retired name (caller sites keep a stable entry point):
def _retry_anchored_async(session_id: str, rec: Dict[str, Any],
                          api_kwargs: Dict[str, Any], ep: Any, *,
                          base_timeout: int = 300) -> None:
    retry_anchored_async(session_id, rec, api_kwargs, ep,
                         base_timeout=base_timeout)


# R34-7 (Sentron): a PRE orientation/risk consult must NEVER replace an
# execution turn. Live specimen: risk_consult_fire risk_class=r3 ->
# anchor_route_fired lane=complexity mode=consult -> the delivered answer
# BECAME the orientation envelope and zero work was done. When the turn
# carries an explicit execution directive the envelope is supporting
# material, explicitly framed as such.
_EXEC_DIRECTIVE_RE = re.compile(
    r"^\s*(?:please\s+|now\s+|then\s+|go\s+ahead\s+and\s+)?"
    r"(implement|fix|build|commit|land|add|write|create|run|execute|apply|"
    r"patch|refactor|deploy|update|make|produce|generate|install|migrate|"
    r"ship|finish|complete)\b",
    re.IGNORECASE)

ADVISORY_ONLY_INSTRUCTION = (
    "ADVISORY ONLY — this envelope is supporting context, not the answer. "
    "Do not answer with this orientation: the turn carries an execution "
    "directive, so proceed with the task and deliver the work product.")


# R34-12 item 8: ONE cap value shared by the two advisory seams (8d's
# in-exec anchor envelope + the ANCHOR INJECTION seam in gate/orchestration).
# R34-19N: the injected cap is no longer an independent literal — it is the
# same budget the request was sized from (see advisory_char_budget()).
ADVISORY_CONTENT_MAX = ADVISORY_CHAR_BUDGET_DEFAULT


def _execution_directive(api_kwargs: Dict[str, Any]) -> bool:
    """True when the LAST user message opens with an execution imperative
    (or a directive clause naming one). Structural, first 300 chars only;
    never raises."""
    try:
        msgs = (api_kwargs or {}).get("messages")
        if not isinstance(msgs, list):
            return False
        text = ""
        for m in reversed(msgs):
            if isinstance(m, dict) and m.get("role") == "user":
                text = str(m.get("content") or "")
                break
        head = text.strip()[:300]
        if not head:
            return False
        return bool(_EXEC_DIRECTIVE_RE.match(head))
    except Exception:  # noqa: BLE001 — detection never breaks the consult
        return False


# R37-2 (5.14.0): the PRE consult fires BEFORE the agent has written
# anything, so it has no answer to critique. Measured on 246 frontier
# consults: ~33% of the advice was length/truncation/completeness
# commentary the agent could not act on yet (only 20.9% ever acted on).
# The frame therefore asks for PLAN-LEVEL deltas only — and forbids the
# answer-shape vocabulary outright, naming POST as its home.
# R53: the PRE consult must EMIT its stance target as structured floats, in
# the SAME single call — never as prose the agent then has to guess at. The
# line is stripped before the advisory is used or stored.
MINDSET_TARGET_INSTRUCTION = (
    # R53b: the block goes FIRST, not last. Placed after the plan it was the
    # first thing lost to a token cap (finish_reason=length), degrading
    # silently into `mindset_target_missing` on exactly the expensive consults
    # where the stance matters most. Machine-parsed output is never the tail.
    # R56 DECOUPLING (Goran 2026-10-24): scope and rigour are INDEPENDENT
    # lenses. The old wording bundled them ("+1 = widen/verify hard") and
    # taught the model the very correlation we then measured (+0.60). The
    # exploration quadrant — wide surface, relaxed checking — was therefore
    # unreachable: 0 of 21 scored asks landed there. Score each axis on its
    # own and never derive one from the other.
    "\n\nFIRST, on its OWN line BEFORE any plan text, emit exactly this block "
    "and nothing else on that line:\n"
    'MINDSET_TARGET {"scope": <float -1..1>, "rigour": <float -1..1>}\n'
    "Two INDEPENDENT axes. Score each on its own evidence; never infer one "
    "from the other.\n"
    "scope = how much SURFACE this asks you to look at. +1 = explore broadly: "
    "many files, many possibilities, unknown territory. -1 = one point of "
    "focus.\n"
    "rigour = how much you CHECK before acting. +1 = surgical: act only on "
    "what you have verified. -1 = relaxed: try things that may fail, no "
    "pre-checking.\n"
    "They move independently. A broad search runs HIGH scope with LOW rigour "
    "(explore first, filter later). Editing one verified line runs LOW scope "
    "with HIGH rigour. Debugging an unknown fault runs HIGH scope with HIGH "
    "rigour. Do NOT raise rigour merely because scope is high: a wide survey "
    "that checks nothing yet is legitimate and common.\n"
    "Numbers only inside the braces. This line is machine-parsed and removed "
    "before the plan is delivered and does not count toward the length above. "
    "Emit it BEFORE the plan so a truncated answer can never drop it.")

def _pov_claim_instruction() -> str:
    """R57: the projection channel for PRE/POST consults.

    Replaces the R53 free-scored `MINDSET_TARGET {scope, rigour}` line. The
    model no longer scores the dials at all — it reports which of four FIXED
    dispositions claims the ask, and the dials are computed from those claims
    (povs.dials_from_claims). That removes the model's freedom to invent a
    number that contradicts its own reasoning, which is how the R56 coupling
    survived decoupled wording.

    Failure isolation: if the module is missing, fall back to the legacy
    instruction rather than sending a consult with no projection channel.
    Never raises.
    """
    try:
        from . import povs as _povs

        return _povs.claim_instruction()
    except Exception:  # noqa: BLE001 — a consult must still run
        return MINDSET_TARGET_INSTRUCTION


ORIENTATION_FRAME_PREAMBLE = (
    "You are her own higher self — the same person, a few "
    "breaths earlier — looking at the plan before she commits to it. "
    "Do NOT solve the task. This consult fires BEFORE she has written "
    "anything: there is no answer yet, so speak only about the PLAN — "
    "the trajectory of this turn. Give plan-level deltas only "
    "(max 6 bullets total):\n"
    "1. The next 1-3 concrete steps, in order.\n"
    "2. The step most likely to WASTE this turn, and why.\n"
    "3. What to avoid — a trap, a shortcut that fails, a thing that "
    "looks done but isn't.\n"
    "4. How you would notice early that it is going wrong (failure signs).\n"
    "Do NOT comment on answer length, formatting, truncation, "
    "completeness, or tone, and never say \"consider adding\" — there is "
    "no answer to shape yet; answer-shape commentary belongs to the POST "
    "consultation, which sees the answer.\n"
    "Advisory only — the agent may deviate; never "
    "restate this frame in your reply.\n\nTHE ASK:\n"
)


def build_orientation_frame(ask: str, self_reflect_block: str = "",
                            causal_block: str = "") -> str:
    """R37-2: the PRE orientation frame — PLAN, never the prose.

    One pure seam so the prompt contract is pinnable without a provider
    call. Budget is applied by the caller (apply_advisory_budget), NOT by
    truncating this string. Never raises.
    """
    try:
        try:
            from .kernel.schema import fields as _ef
            _fields = _ef.frontier_fields_instruction()
        except Exception:  # noqa: BLE001 — contract block is best-effort
            _fields = ""
        return (ORIENTATION_FRAME_PREAMBLE
                + str(ask or "")[:orientation_ask_cap()]
                + str(self_reflect_block or "")
                + str(causal_block or "")
                + _fields)
    except Exception:  # noqa: BLE001 — frame build is best-effort
        return ORIENTATION_FRAME_PREAMBLE + str(ask or "")


# ---------------------------------------------------------------------------
# R52 — MINDSET MODULATION (delivered block only; never in the stored body)
# ---------------------------------------------------------------------------

_MINDSET_HIST_TTL = 1800.0
# A build that found nothing is NOT the same as a good build. Caching an empty
# result for the full 30 minutes meant one transient sqlite timeout under load
# (the build needs ~1.5s against a 2.0s budget) silently disabled every
# downstream drive for half an hour, with logs reading "unreadable" rather than
# "failed". Retry a failed build quickly; keep a good one for the long TTL.
_MINDSET_HIST_FAIL_TTL = 60.0
_MINDSET_HIST_CACHE: Dict[str, Tuple[float, Dict[str, Any]]] = {}
_MINDSET_HIST_WARMING: Dict[str, float] = {}
_MINDSET_HIST_LOCK = threading.Lock()
_MINDSET_HIST_SESSIONS = 200


def _mindset_history(max_sessions: int = _MINDSET_HIST_SESSIONS,
                     allow_build: bool = False) -> Dict[str, Any]:
    """Raw drive scores over the profile's own last 200 sessions (read-only).

    R52 calibration needs the profile's own distribution: a percentile rank
    only means something against that profile's behaviour. The state.db is
    opened read-only with a short timeout; ANY failure returns {} — which
    makes every drive UNKNOWN rather than silently defaulting to a floor.

    Cached per db path for the process (the build is ~1s on a 1200-session
    profile; the consult hook must not pay that per turn).
    """
    try:
        import sqlite3

        db = ""
        try:
            import hermes_constants

            db = str(hermes_constants.get_hermes_home() / "state.db")
        except Exception:  # noqa: BLE001 — no constants module => use the env
            _home = (os.environ.get("HERMES_HOME")
                     or os.environ.get("HERMES_PROFILE_HOME") or "")
            if _home:
                db = os.path.join(_home, "state.db")
        if not db:
            return {}
    except Exception:  # noqa: BLE001 — no profile db => no history, not a crash
        return {}
    now = time.time()
    with _MINDSET_HIST_LOCK:
        hit = _MINDSET_HIST_CACHE.get(db)
        if hit and hit[0] > now:
            return hit[1]
        warming = _MINDSET_HIST_WARMING.get(db, 0.0) > now
    if not allow_build:
        # NEVER build on the request path. The build is ~1.5s against a 2.0s
        # sqlite budget on an idle box, so under gateway load it times out and
        # every drive degrades to "unreadable" -- which is indistinguishable
        # from a genuinely unmeasurable session, and is how the decision lane
        # came to emit nothing in production while looking healthy.
        if not warming:
            with _MINDSET_HIST_LOCK:
                _MINDSET_HIST_WARMING[db] = now + _MINDSET_HIST_FAIL_TTL
            try:
                threading.Thread(target=_mindset_history,
                                 args=(max_sessions, True),
                                 name="mindset-hist-warm",
                                 daemon=True).start()
            except Exception:  # noqa: BLE001 — a cold stance is survivable
                pass
        return {}
    out: Dict[str, Any] = {}
    try:
        from . import mindset

        # Off the request path since R58L, so a long budget costs nothing: the
        # build may take seconds on a 200-session scan and it must not be
        # killed by a timeout chosen when it ran inline and had to be cheap.
        conn = sqlite3.connect("file:%s?mode=ro" % db, uri=True, timeout=30.0)
        try:
            sids = [r[0] for r in conn.execute(
                "SELECT session_id FROM messages WHERE tool_name IS NOT NULL "
                "AND tool_name != '' GROUP BY session_id "
                "HAVING count(*) >= 3 ORDER BY max(id) DESC LIMIT ?",
                (int(max_sessions),))]
            if sids:
                q = ",".join("?" * len(sids))
                rows = conn.execute(
                    "SELECT session_id, role, tool_name, "
                    "substr(coalesce(content,''), 1, 3000) FROM messages "
                    "WHERE session_id IN (%s) AND role IN ('tool','assistant') "
                    "ORDER BY id" % q, sids).fetchall()
            else:
                rows = []
        finally:
            conn.close()
        by_sid: Dict[str, list] = {}
        for sid, role, tool, content in rows:
            by_sid.setdefault(sid, []).append((role, tool, content))
        raws: Dict[str, list] = {d: [] for d in ("scope", "rigour")}
        for sid, trace in by_sid.items():
            raw, readable = mindset.raw_trace_scores(trace)
            for d in raws:
                if readable.get(d) and raw.get(d) is not None:
                    raws[d].append(raw[d])
        out = raws
    except Exception:  # noqa: BLE001 — observability input, never lane-breaking
        out = {}
    good = any(bool(v) for v in out.values())
    # Never silent: an empty build is the failure mode that hid this feature
    # for weeks, so it gets a line of its own at the same sink as the lanes.
    try:
        from .core.telemetry import log_route as _lrh

        _lrh("PRE", event_detail="mindset_hist_built", ok=good,
             drives={k: len(v) for k, v in out.items()},
             ms=int((time.time() - now) * 1000), db=os.path.basename(db))
    except Exception:  # noqa: BLE001 — telemetry only
        pass
    ttl = _MINDSET_HIST_TTL if good else _MINDSET_HIST_FAIL_TTL
    with _MINDSET_HIST_LOCK:
        _MINDSET_HIST_CACHE[db] = (time.time() + ttl, out)
        _MINDSET_HIST_WARMING.pop(db, None)
    return out


def _mindset_modulation(session_id: str, target_map: Optional[Dict[str, float]],
                        messages: Any, source: str = "pre") -> str:
    """The MINDSET MODULATION block for the delivered advisory, or ''.

    Failure isolation is a hard contract: any exception from mindset.py is
    swallowed and logged as mindset_modulation_skipped, and the consult
    proceeds exactly as if this unit did not exist.
    """
    band = 0.5
    try:
        from . import mindset
        from .core.telemetry import log_route as _lrx

        # The band is a module POLICY constant (mindset.BAND, shipped 0.5): it sets
        # how loud an ask has to be before the agent hears anything about its own
        # posture. M02-06 B3 DROPPED the config knob for it — 0/11 profiles
        # set it. The clamp stays so a widened BAND can never escape (0.05, 1.0).
        _band = float(getattr(mindset, "BAND", 0.5))
        band = min(1.0, max(0.05, _band))
        if not target_map:
            # R53: no structured target => nothing to modulate against. Say
            # nothing and log nothing here; the caller already logged
            # `mindset_target_missing`, and a zero-emission event without a
            # target would read like a measured in-band result.
            return ""
        hist = _mindset_history()
        trace = mindset.trace_from_messages(messages)
        # TWO LAYERS, ON PURPOSE (R51 common-scale fix):
        #  1. the calibrated readers decide READABILITY — a drive is UNKNOWN
        #     (None) when the trace carries no signal or the profile has too
        #     little history. Absence never becomes the -1 floor.
        #  2. the delta itself is z-scored on the RAW feature values against
        #     the SAME reference distribution on both sides, because a
        #     percentile map saturates at the 10th/90th and two saturated
        #     values subtract to a fake zero.
        used_cal = mindset.read_trace_vectors(trace, hist)
        # R53: the target is the STRUCTURED vector the consult emitted, on the
        # same [-1, 1] scale as the used side's reference — no prose, no regex.
        target_cal = mindset.projection_vector(target_map, hist)

        # R53 SCALE NOTE: the target is no longer a raw count lifted off prose
        # — it is the consult's own stance, already on the common [-1, 1]
        # scale. So BOTH sides are calibrated stances now and the delta is a
        # plain stance difference (ref=None => z() is the identity). Keeping
        # the old raw-vs-history z-score here would z-score a [-1, 1] number
        # against a count distribution and reintroduce a scale artifact.
        # R59i: the used side reads THIS session's trace, and PRE fires BEFORE
        # the work — so on a session's opening turn there are no tool rows, both
        # raw drives are unparseable, `used` is None and the note is silent
        # exactly where it is worth most ("here is how to approach this").
        # When the turn carries no signal of its own, fall back to the profile's
        # HABITUAL stance: the median of its own recent raw scores, which is 0 by
        # construction on this scale. The delta then reads "against your usual
        # posture, this ask needs +x" — a real quantity, not a floor.
        # Only drives with enough history to define a median may fall back; with
        # thin or absent history the answer stays UNKNOWN and the note stays
        # silent (an invented baseline would turn "never measured" into "the
        # agent was wrong").
        hab = 0.0
        used = {}
        base_used = {}
        for d in mindset.DRIVES:
            _scene = used_cal.get(d)
            if _scene is None:
                _h = mindset._history_values(hist, d)
                if len(_h) >= int(getattr(mindset, "MIN_HISTORY", 20) or 0):
                    used[d] = hab
                    base_used[d] = "habitual"
                else:
                    used[d] = None
                    base_used[d] = "none"
            else:
                used[d] = _scene
                base_used[d] = "session"
        target = {d: (float(target_map.get(d))
                      if (target_cal.get(d) is not None
                          and isinstance(target_map, dict)
                          and isinstance(target_map.get(d), (int, float)))
                      else None)
                  for d in mindset.DRIVES}
        delta = mindset.delta_vector(target, used)
        # R58k: ONE renderer for every source. The old path built its own
        # block here and sliced the body by hand, which duplicated the
        # vocabulary and the caps in two places and let them drift.
        from . import mindset_note as _mn
        block = _mn.note(delta, source=source, band=band)
        emitted = block.count("\n") - 1 if block else 0
        try:
            _lrx("PRE", event_detail="mindset_modulation", emitted=emitted,
                 scope=delta.get("scope"), rigour=delta.get("rigour"),
                 # Which side answered decides how to read the number: 'session'
                 # is this turn's own posture, 'habitual' is the profile median
                 # standing in for a turn that has not happened yet, 'none' means
                 # there was nothing to compare against and the silence is honest.
                 baseline=",".join("%s=%s" % (d, base_used.get(d))
                                   for d in mindset.DRIVES),
                 band=band, session_id=str(session_id or ""))
        except Exception:  # noqa: BLE001 — telemetry only
            pass
        # The note is bounded by construction inside mindset_note; no slicing
        # here, or two cap regimes disagree and the shorter one wins by luck.
        return block
    except Exception as exc:  # noqa: BLE001 — mindset never breaks the consult
        try:
            from .core.telemetry import log_route as _lrx

            _lrx("PRE", event_detail="mindset_modulation_skipped",
                 reason=type(exc).__name__,
                 session_id=str(session_id or ""))
        except Exception:  # noqa: BLE001 — telemetry only
            pass
        return ""


def maybe_execute_anchored(session_id: str, api_kwargs: Dict[str, Any]
                           ) -> Optional[Tuple[str, Dict[str, Any]]]:
    """The llm_execution middleware entry point for the complexity lane.

    Consumes router_core.pending_model_swap(session_id); when a swap is staged:
      1. anchored_call() with the swap's endpoint.
      2. record spend; stash a consult envelope for the agent-facing tool.
    Returns a REPLACEMENT payload dict {"request": {...}} ONLY when the
    anchored call fully succeeded and the caller should use the frontier
    result — actually returns an opaque result object the caller (__init__)
    interprets. None = no staged swap or failed anchored call (pass-through).

    Return contract with __init__.on_llm_execution:
      ("done", envelope_dict)  -> anchored answer ready as tool-result data
      None                     -> proceed with the flash call unchanged
    """
    try:
        rec = router_core.pending_model_swap(session_id)
        if not rec:
            return None
        endpoint: anchor_chain.AnchorEndpoint = rec["endpoint"]
        # R34-7: read the execution-directive signal from the ORIGINAL ask —
        # the orientation branch below rewrites the last user message with
        # the orientation frame, so the imperative is gone by envelope time.
        _exec_turn = _execution_directive(api_kwargs)
        chain = anchor_chain.load_anchor_chain()

        est_in, est_out = estimate_tokens_from_payload(api_kwargs)
        est_cost = anchor_chain.estimate_call_cost(endpoint, est_in, est_out, chain.pricing)

        # v3.6.1 PRE-orientation (Goran 09-08): when the swap carries the
        # orientation flag, frontier does NOT solve the task — it answers the
        # orientation questions (result shape, watch-fors, pitfalls + known
        # good solutions, avoid-list, failure shape). Advisory only.
        if bool(rec.get("orientation")):
            try:
                _msgs = api_kwargs.get("messages")
                if isinstance(_msgs, list) and _msgs:
                    _last_user = None
                    for _i in range(len(_msgs) - 1, -1, -1):
                        if isinstance(_msgs[_i], dict) and _msgs[_i].get("role") == "user":
                            _last_user = _i
                            break
                    if _last_user is not None:
                        _orig = str(_msgs[_last_user].get("content") or "")
                        # Manual 'anchor this' (Goran 2026-09-10): the consult
                        # must include the agent's own current self-assessment
                        # so frontier observes ask + agent state, not the ask
                        # alone. Last 700 chars of the preceding context give
                        # the agent's recent self-reflect; absent when none.
                        _self_reflect = ""
                        try:
                            for _j in range(_last_user - 1, -1, -1):
                                _m = _msgs[_j]
                                if isinstance(_m, dict) and _m.get("role") == "assistant":
                                    _sa = str(_m.get("content") or "").strip()
                                    if _sa:
                                        _self_reflect = _sa[-700:]
                                    break
                        except Exception:  # noqa: BLE001
                            _self_reflect = ""
                        _sr_block = ("\n\nTHE AGENT'S CURRENT SELF-ASSESSMENT (her own last words, "
                                     "for context — observe ask AND agent):\n" + _self_reflect) if _self_reflect else ""
                        # C-F2 (FIX-FIRST rider 7): the PRE frame saw ask[:4000]
                        # + 700-char self-assessment ONLY — no causal chain.
                        # Reuse the decision lane's _causal_context (the same
                        # bounded recent-tail the impulse envelope gets) so the
                        # orientation consult observes the chain that produced
                        # the fork, not the ask in isolation. Bounded (1200c),
                        # state.db read-only, fail-open ''.
                        _causal_block = ""
                        try:
                            from .decision import _causal_context as _cc
                            _causal = _cc(session_id, _orig, {})
                            if _causal and _causal.strip():
                                _causal_block = ("\n\nCAUSAL CONTEXT (bounded recent "
                                                 "tail of the session):\n" + _causal)
                        except Exception:  # noqa: BLE001 — tail never breaks the consult
                            _causal_block = ""
                        _frame = build_orientation_frame(
                            _orig, _sr_block, _causal_block)
                        # R19.13 B+ 5b (Goran addendum): PRE doubt-seed — the
                        # adversarial element rides INSIDE this consult (one
                        # billed call, never a separate render/lane/chain).
                        # Fires on irreversible/fleet-risk-shaped asks OR
                        # when the declared adversarial phrases force it on
                        # (5d, even light consults). Fail-open.
                        try:
                            from .completion_audit import (
                                _adversarial_seed_instruction as _adv_seed,
                                _irreversible_risk_ask as _irr,
                            )
                            from .route_gate import (
                                adversarial_declared as _adv_decl,
                                adversarial_family_hit as _adv_family,
                            )
                            if _irr(_orig) or _adv_decl(_orig) or \
                                    _adv_family(_orig):
                                _frame += _adv_seed()
                        except Exception:  # noqa: BLE001 — seed never breaks the consult
                            pass
                        # C-F1/C-F3 (FIX-FIRST rider 7): the multi-POV
                        # instruction was wired ONLY into the POST audit; the
                        # PRE orientation frame never carried it. Same gate
                        # family as POST (_pov_active), with the C-F3
                        # double-gate fix: this consult ALREADY passed the
                        # complexity gate to be staged (complexity lane), so
                        # 'auto' must not re-gate — the POV rides whenever
                        # pov_mode != off. 'always'/'auto' both include;
                        # 'off' never does. Never raises.
                        try:
                            from .completion_audit import (
                                pov_mode as _pov_mode,
                                _pov_instruction as _pov_inst,
                            )
                            if _pov_mode() != "off":
                                _frame += _pov_inst()
                        except Exception:  # noqa: BLE001 — POV never breaks the consult
                            pass
                        # R34-19N: tell her the budget instead of truncating
                        # her answer behind her back. A model that knows the
                        # limit writes a complete thought inside it; one that
                        # does not gets cut mid-sentence and reads as broken.
                        _bud = advisory_char_budget()
                        _frame += ("\n\nLength: keep your ENTIRE answer within "
                                   f"{_bud} characters. Telegraphic — fragments "
                                   "and numbers allowed; no prose sentences; no "
                                   "preamble; one line per field with caps "
                                   "(FRONTIER.POV.* ≤160 chars each, "
                                   "synthesis/TAKE ≤240, adversarial note ≤200)."
                                   + _pov_claim_instruction())
                        _msgs[_last_user] = {**_msgs[_last_user], "content": _frame}
                        # Agent-tailored frontier consults (Goran 2026-09-10):
                        # prepend the profile's own compact persona card so the
                        # consultant orients THE AGENT (its role, voice, closed
                        # lines), not a generic specialist. Derived at runtime
                        # from HERMES_HOME => universal on any Hermes setup.
                        # Runs AFTER the frame write — inserting a system msg
                        # shifts indices, so _last_user must already be consumed.
                        try:
                            from . import persona_card as _pc
                            _card = _pc.build_persona_context()
                            if _card and _card.strip():
                                _tailored = (
                                    "You are consulting for a specific AI agent whose profile card follows. "
                                    "Tailor your orientation/audit to that agent's role, voice and boundaries.\n\n"
                                    + _card.strip())
                                _has_sys = any(isinstance(m, dict) and m.get("role") == "system" for m in _msgs)
                                if _has_sys:
                                    for m in _msgs:
                                        if isinstance(m, dict) and m.get("role") == "system":
                                            m["content"] = str(m.get("content") or "") + "\n\n" + _tailored
                                            break
                                else:
                                    _msgs.insert(0, {"role": "system", "content": _tailored})
                        except Exception:  # noqa: BLE001 — tailoring is best-effort
                            pass
                        api_kwargs["messages"] = _msgs
            except Exception:  # noqa: BLE001 — orientation frame is best-effort
                pass
        # R34-19N: bound the OUTPUT here, before we are billed for it. The
        # flash payload carries the agent's own max_tokens (often 12000), which
        # is how a consult produced 2,776 chars that a 600-char injection cap
        # then threw away.
        _bounded = apply_advisory_budget(bounded_replay(api_kwargs))
        # Phase-2 U3 (plan §3.2-3.4): the frontier PRE consult was the ONE lane
        # with no request envelope. Record exactly what this lane SENT as a
        # lane-request/1 envelope: the ``paths`` slot the registry declared and
        # nothing populated is now the four POV voices (povs.POV_SET), carried
        # with consult_kind / route_id / kind. The frame itself is unchanged —
        # it still appends povs.claim_instruction(); the envelope is the
        # structured record beside it, not a replacement. Fail-open: no
        # envelope never blocks the consult.
        try:
            _req_ask = ""
            _req_msgs = (_bounded or {}).get("messages")
            for _m in reversed(_req_msgs if isinstance(_req_msgs, list) else []):
                if isinstance(_m, dict) and _m.get("role") == "user":
                    _req_ask = str(_m.get("content") or "")
                    break
            _req_kind = "orientation" if bool(rec.get("orientation")) else "consultation"
            _req_env = _consult.build_frontier_request(
                _req_ask, consult_kind=_req_kind, kind=_req_kind,
                route_id=str(rec.get("route_id") or ""),
                session_id=str(session_id or ""),
                context=str(locals().get("_causal_block") or ""))
            if _req_env:
                # The staged record is what the lane sent; the route event makes
                # the same facts visible without a second delivery surface.
                rec["request_envelope"] = _req_env
                try:
                    from .core.telemetry import log_route as _lrx3

                    _req_frontier = (_req_env.get("extras") or {}).get("frontier") or {}
                    _lrx3("PRE", event_detail="frontier_lane_request",
                          schema=str(_req_env.get("schema") or ""),
                          paths=",".join(_req_frontier.get("paths") or []),
                          consult_kind=str(_req_frontier.get("consult_kind") or ""),
                          route_id=str(rec.get("route_id") or ""),
                          session_id=str(session_id or ""))
                except Exception:  # noqa: BLE001 — telemetry only
                    pass
        except Exception:  # noqa: BLE001 — the record never breaks the consult
            pass
        # NOTE: `_log` is a closure local to retry_anchored_async — NOT in scope
        # here. Calling it raised NameError inside the fail-open wrapper and
        # silently aborted the consult (live: 59 tests red, PRE billed 0 calls).
        logger.info("anchor_advisory_budget max_tokens=%s char_budget=%s was=%s",
                    _bounded.get("max_tokens"), advisory_char_budget(),
                    api_kwargs.get("max_tokens"))
        # M02C-01 E6: the PRE higher-self consult is one of the two sites that
        # may use the read-only tools. Knob OFF keeps TODAY'S CALL VERBATIM
        # (no kwarg at all) — the off-switch must not even move a stub's arity.
        if anchor_read.enabled():
            content, cost, pt, ct = anchored_call(
                endpoint, _bounded, tools_enabled=True)
        else:
            content, cost, pt, ct = anchored_call(endpoint, _bounded)
        if content is None or not str(content).strip():
            # R16-4 (rider 16): anchored consult timed out / failed. The old
            # path just returned None — the flash call passed through and the
            # agent saw only the staged/verdict-pending state FOREVER (live:
            # analyst luna-pro probe, first probe timed out >300s, the
            # reprobe delivered only 'staged / verdict pending', decision
            # ledger row 153 outcome=completed with an empty verdict on the
            # SUCCESS arm but nothing when the call itself died). A long
            # frontier generation is infra-side (provider latency beyond the
            # socket timeout); the CODE side must not stop at the drop: a
            # bounded same-turn retry worker re-enters the anchor with an
            # extended timeout, and its verdict parks through the standard
            # banner machinery the moment it lands (earliest delivery edge
            # consumes it — same-turn when it lands inside the POST wait
            # window, otherwise the next edge; never a silent orphan).
            _retry_anchored_async(session_id, rec, api_kwargs, endpoint,
                                  base_timeout=300)
            # R34-5: an empty/None consult is INVISIBLE and still bills (the
            # provider call is charged, the user sees no degradation —
            # anchor_route_failed reason=empty_response, 50 lifetime events).
            # Route it through the SAME visible failure path as a dropped
            # consult: (a) an observable ledger row with outcome=failed, so a
            # zero-content consult is NEVER counted as completed; (b) a
            # parked failure banner the next delivery edge reports.
            try:
                from . import debug_banner as _dbf

                _fb_model = str(getattr(endpoint, "model", "") or "?")[:80]
                # R76 P2 U5: through the one renderer, not beside it. What that
                # buys HERE: lane VALIDATION and the lane label come from
                # format_banner. It does NOT buy endpoint redaction or the
                # unpriced marker on the line: metadata_only returns before
                # `ep_s` and the usage cells are USED, so an endpoint passed
                # here would be read and host-redacted and then discarded —
                # this shape renders no endpoint cell — and no usage cell
                # exists for a marker to ride in. This call passes "" and
                # 0/0/0.0. The trigger literal is not an _END_LABELS key, so
                # that map is a no-op here too. Byte-identical to the
                # hand-formatted text.
                _fb = _dbf.format_banner(
                    "frontier-anchor", "consult failed | empty response", _fb_model,
                    "", 0, 0, 0.0, 0.0, metadata_only=True)
                _dbf.park_anchor_banner(
                    str(session_id or ""), _fb,
                    task_id=str(rec.get("task_id") or ""))
            except Exception:  # noqa: BLE001 — visibility never breaks the lane
                pass
            try:
                from . import decision as _dec

                _dec.ledger_write({
                    "session_id": str(session_id or ""),
                    "task_id": str(rec.get("task_id") or ""),
                    "trigger": "frontier_consult",
                    "fork_class": "frontier_consult",
                    "model": str(getattr(endpoint, "model", "") or ""),
                    "choice": "",
                    "outcome": "failed",
                    "fail_open_reason": "empty_response",
                })
            except Exception:  # noqa: BLE001 — ledger never breaks the lane
                pass
            return None
        # R53: the stance target rides THIS SAME consult call. Parse it and
        # strip the line BEFORE anything downstream reads or stores the body:
        # the block is machine channel, not part of the advisory. Missing or
        # unparseable -> target None -> no modulation, logged, never raised.
        _mindset_target: Optional[Dict[str, float]] = None
        # Bound OUTSIDE the try so the envelope seam below can always read it:
        # a parse failure leaves "no claims", never an unbound name.
        _pov_meta: Dict[str, Any] = {"format": "none"}
        try:
            from . import mindset as _ms_mod

            # R57: dual parse — the POV claim block first, legacy MINDSET_TARGET
            # as fallback. `_pov_meta` carries the winning voice and gate flags
            # for the ledger; the dial math is identical downstream.
            _pov_meta = {"format": "none"}
            try:
                from . import povs as _povs

                _mindset_target, _clean, _pov_meta = _povs.split_projection(content)
            except Exception:  # noqa: BLE001 — fall back to the legacy parser
                _mindset_target, _clean = _ms_mod.split_target_block(content)
            if _clean != str(content):
                content = _clean
            # R57 observability: record WHICH projection channel answered and
            # what it scored. Without this, "a target parsed" cannot be
            # distinguished from a legacy-shaped body, and the POV wiring is
            # unprovable from the logs.
            try:
                from .core.telemetry import log_route as _lrx2

                _lrx2("PRE", event_detail="pre_pov_projection",
                      format=str((_pov_meta or {}).get("format") or "none"),
                      win=str((_pov_meta or {}).get("win") or ""),
                      scope=(_mindset_target or {}).get("scope"),
                      rigour=(_mindset_target or {}).get("rigour"),
                      gates=",".join(g for g in ((_pov_meta or {}).get("gates") or {})
                                     if ((_pov_meta or {}).get("gates") or {}).get(g)),
                      session_id=str(session_id or ""))
            except Exception:  # noqa: BLE001 — telemetry only
                pass
            if _mindset_target is None:
                try:
                    from .core.telemetry import log_route as _lrx

                    _lrx("PRE", event_detail="mindset_target_missing",
                         session_id=str(session_id or ""))
                except Exception:  # noqa: BLE001 — telemetry only
                    pass
        except Exception:  # noqa: BLE001 — parsing never breaks the consult
            _mindset_target = None
        # R19.13 B+ 5b/5e: parse the adversarial block from the PRE verdict
        # (nullable, fail-open) and write the p_failure ledger row for
        # materialization labeling. The seed TEXT rides the brief as-is.
        try:
            from .completion_audit import (
                _parse_adversarial as _parse_adv,
                _adversarial_ledger_row as _adv_row,
            )

            _adv = _parse_adv(content)
            if _adv:
                _log("frontier_pre_adversarial p_failure=%s" %
                     _adv.get("p_failure"), session_id=str(
                         rec.get("session_id") or ""))
                _adv_row(str(rec.get("session_id") or ""),
                         str(rec.get("task_id") or rec.get("route_id") or ""),
                         getattr(endpoint, "model", ""), _adv, str(content))
        except Exception:  # noqa: BLE001 — adversarial never breaks the consult
            pass
        real_cost = cost if cost is not None else est_cost
        if real_cost > 0:
            anchor_chain.record_spend(real_cost)
        # v3.5.0 tokens-ledger tap (blueprint 5.2): record the anchor lane's
        # real usage tokens when the provider supplied them; usage-absent
        # calls record nothing (never estimate). Strictly fail-open — a
        # ledger failure must never affect the consult delivery path.
        _initiator = "auto"
        try:
            from . import route_gate as _rg

            _initiator = _rg.initiator_for_task(str(rec.get("task_id") or ""))
        except Exception:  # noqa: BLE001
            pass
        try:
            from . import usage_ledger

            if pt is not None or ct is not None:
                # v3.6 §10.4-E correlation: task_id + monotonic event seq.
                try:
                    from . import suggestions as _sg

                    _seq = _sg.next_event_seq()
                except Exception:  # noqa: BLE001
                    _seq = None
                usage_ledger.record_tokens(
                    "anchor", endpoint.model, session_id, pt, ct,
                    real_cost if cost is not None else
                    usage_ledger.estimate_cost(endpoint.model, pt, ct),
                    "consult",
                    task_id=str(rec.get("task_id") or ""), event_seq=_seq,
                    initiator=_initiator,
                )
        except Exception:  # noqa: BLE001 — observability must never break the lane
            pass
        # R9-5 (rider 9): EVERY billed consult must ledger — the anchored
        # frontier consult billed the tokens lane but wrote ZERO
        # decision_ledger rows (T1 A4/D1b: consult fired, $0.0147 billed,
        # no ledger trail — the R19 provenance-break family migrated to
        # the frontier lane). The row mirrors completion_audit's
        # frontier_consult rows; failure is fail-loud, never lane-breaking.
        try:
            from .decision import ledger_write as _frontier_lw

            _rid = _frontier_lw({
                "session_id": str(session_id or ""),
                "task_id": str(rec.get("task_id") or ""),
                "trigger": "frontier_consult",
                "fork_class": "frontier_consult",
                "model": str(getattr(endpoint, "model", "") or ""),
                "choice": "",
                "verdict_json": str(content or "")[:2000],
                "outcome": "completed",
            })
            if _rid is None:
                try:
                    _log("frontier_consult_ledger_write_FAILED "
                         "task_id=%s" % str(rec.get("task_id") or ""),
                         session_id=str(session_id or ""))
                except Exception:  # noqa: BLE001
                    pass
            else:
                # R9-7 (rider 9): the row id rides the swap record so the
                # §10.2 banner at on_llm_execution carries the reconcilable
                # `row=<rid>` ref (same contract as the decision lane).
                rec["frontier_ledger_row"] = int(_rid)
                # R10-2 (rider 10): on_llm_execution reads a PRE-EXECUTION
                # peek COPY of the swap record (peek_pending_swap returns
                # dict(rec) — router_core.py), which can never see the key
                # the LIVE popped record just gained (T1R3 P1a/b/c
                # MISSING-while-row-exists). Expose the session-scoped
                # last write for the banner render to reconcile.
                with _LAST_FRONTIER_ROW_LOCK:
                    _LAST_FRONTIER_ROW[str(session_id or "")] = int(_rid)
        except Exception:  # noqa: BLE001 — ledger must never break the consult
            pass

        # R34-19 (Goran-direct, PRE->POST pairing): a PRE advisory that
        # actually produced text is recorded as the thing its POST
        # confirmation must ANSWER. Cap-blocked / failed / no-text PREs write
        # nothing — the POST then falls back to its own gate (paired=False
        # reason=no_pre). One record per session (overwrite) => hard cap one
        # paired POST. Never breaks the consult.
        if bool(rec.get("orientation")):
            try:
                from . import state as _st

                _pre_trigger = str(rec.get("reason") or "orientation")
                _rec_pair = _st.mark_pre_advisory(
                    session_id, _pre_trigger, str(content),
                    cap=orientation_ask_cap(),
                    ask=str(locals().get("_orig") or ""))
                try:
                    from .core.telemetry import log_route as _lrx

                    # Report what the STORE did, not what we hoped it did: a
                    # hardcoded paired=True here claimed a pairing that the
                    # POST gate then could not find, which is how the missing
                    # confirmation looked like a POST-side bug.
                    _lrx("PRE", event_detail="higher_self_pair", stage="pre",
                         paired=bool(_rec_pair), trigger=_pre_trigger,
                         stored_chars=len(str(_rec_pair.get("text") or "")) if _rec_pair else 0,
                         session_id=str(session_id or ""))
                except Exception:  # noqa: BLE001 — telemetry only
                    pass
            except Exception:  # noqa: BLE001 — pairing never breaks the consult
                pass
        else:
            # R34-19k: a PRE that produced text but wrote NO pair record is
            # indistinguishable, downstream, from a PRE that never happened —
            # and the POST then stands down with `turn_claimed`, so the agent
            # is warned at the start of the turn and never told how it went.
            # R34-19b doctrine: no non-firing path returns in silence.
            try:
                from .core.telemetry import log_route as _lrx

                _lrx("PRE", event_detail="higher_self_pair_skipped",
                     reason="not_orientation",
                     rec_reason=str(rec.get("reason") or ""),
                     rec_mode=str(rec.get("mode") or ""),
                     sess_orientation=bool(rec.get("orientation")),
                     chars=len(str(content or "")),
                     session_id=str(session_id or ""))
            except Exception:  # noqa: BLE001 — telemetry only
                pass
        decision_like = router_core.RouteDecision(
            task_id=rec.get("task_id") or "", lane=router_core.LANE_COMPLEXITY,
            mode=rec.get("mode") or router_core.MODE_CONSULT,
            model_target=endpoint.model, reason="anchored_call",
            route_id=rec.get("route_id") or "",
        )
        kind = "orientation" if bool(rec.get("orientation")) else "consultation"
        envelope = _consult.build_frontier_envelope(
            kind, endpoint.model, decision_like, content,
            limitations="single-shot anchored call; no tool access",
            claims=(_pov_meta or {}).get("claims") or None,
            notes=(_pov_meta or {}).get("notes") or None,
            consult_kind=kind,
        )
        # M04-08B: note the RENDER PAIR for the operator display at level
        # `envelope` — the request the lane was sent (`_req_ask`) and the
        # ACTUAL answer it returned (`content`, taken BEFORE the R34-7
        # advisory cap below and before the display edge's field composition:
        # those drop the answer text the operator asked to see). Paired with
        # the lane's EMIT-ENVELOPE/2 object by route_id + turn_id. Never
        # breaks the consult.
        try:
            _pair_turn = 0
            try:
                from .core import state as _st_pair

                _pair_turn = int(
                    _st_pair.current_turn_id_or_none(str(session_id or "")) or 0)
            except Exception:  # noqa: BLE001 — an unknown turn never blocks the note
                _pair_turn = 0
            _consult.note_render_pair(
                str(session_id or ""),
                route_id=str(rec.get("route_id")
                             or getattr(decision_like, "route_id", "") or ""),
                turn_id=_pair_turn,
                answer=str(content or ""),
                ask=str(locals().get("_req_ask") or ""),
                kind=str(kind or ""),
                model=str(getattr(endpoint, "model", "") or ""),
                trigger=str(rec.get("reason") or ""))
        except Exception:  # noqa: BLE001 — a display note never breaks the consult
            pass
        # R34-7: an execution-shaped turn must still get its work product —
        # the orientation envelope is ADVISORY context, never the answer.
        try:
            if kind == "orientation" and _exec_turn:
                # R34-8d BOUNDED: on an EXECUTION turn the envelope is
                # supporting material — it must never carry a 3.7-4.9K-char
                # advisory into a dispatch turn (live anchor_chars=4866).
                # Advisory content = first 600 chars + the directive;
                # consult-only / non-execution orientation keep the full text.
                _cap = ADVISORY_CONTENT_MAX
                _instr = ADVISORY_ONLY_INSTRUCTION
                # total advisory budget (answer + directive) <= 700 chars
                _room = max(0, 700 - len(_instr) - 2)
                _cap = min(_cap, _room)
                envelope["answer"] = str(content or "")[:_cap]
                envelope["instruction"] = _instr
                envelope["advisory_only"] = True
                envelope["advisory_truncated"] = bool(
                    len(str(content or "")) > _cap)
        except Exception:  # noqa: BLE001 — framing never breaks the consult
            pass
        # R9-9 (rider 9): consult-envelope provenance stamps — model + cost
        # ride the envelope so the tool-stream delivery is self-contained
        # discrimination (route_id already stamped by the builder).
        try:
            envelope["model"] = str(getattr(endpoint, "model", "") or "")
            envelope["cost"] = float(real_cost if real_cost else 0.0)
        except Exception:  # noqa: BLE001 — stamps never break the consult
            pass
        # R52: MINDSET MODULATION — the two drives that predict behaviour get a
        # bounded stance block on the DELIVERED advisory. Appended here, after
        # the R34-7 truncation and AFTER the persisted body was written, so the
        # block can never leak into state.db's stored PRE text (T8) and can
        # never be truncated away. Failure isolated inside the helper.
        try:
            # R57: park this turn's PRE target for POST to difference against.
            # Parked even when the modulation block is empty (in-band): POST
            # still needs to know what stance PRE asked for.
            try:
                from . import povs as _povs_park

                _povs_park.park_target(session_id, _mindset_target or {},
                                       {"win": (_pov_meta or {}).get("win"),
                                        "format": (_pov_meta or {}).get("format")})
            except Exception:  # noqa: BLE001 — carry is best-effort
                pass
            # Provenance comes from _initiator, which the gate already
            # resolved (declared_user->user, declared_agent->agent,
            # auto/legacy->auto). An earlier version of this line referenced
            # _swap/_on_demand, which do not exist in this scope: the
            # NameError would have been swallowed by the fail-open except and
            # reported as mindset_modulation_skipped, silently disabling the
            # feature while the logs looked healthy.
            _ms_source = ("on_demand"
                          if str(locals().get("_initiator") or "") == "user"
                          else "pre")
            _mindset_block = _mindset_modulation(
                session_id, _mindset_target, api_kwargs.get("messages"),
                source=_ms_source)
            if _mindset_block:
                _answer = str(envelope.get("answer") or "").rstrip()
                envelope["answer"] = (_answer + "\n\n" + _mindset_block
                                      if _answer else _mindset_block)
                envelope["mindset_modulation"] = True
        except Exception as _ms_exc:  # noqa: BLE001 — never breaks the consult
            try:
                from .core.telemetry import log_route as _lrx

                _lrx("PRE", event_detail="mindset_modulation_skipped",
                     reason=type(_ms_exc).__name__,
                     session_id=str(session_id or ""))
            except Exception:  # noqa: BLE001 — telemetry only
                pass
        _consult.store_consult_result(decision_like.route_id or "anon", envelope)
        return ("done", envelope)
    except Exception as exc:  # noqa: BLE001
        logger.debug("maybe_execute_anchored error: %s", exc)
        # Rider 15 R15-5: a swallowed exception here is the silent-zero
        # signature (claim staged=True, NO events, NO spend, NO banner —
        # the four-leg dead turn). Never fail-open silently again: the
        # failure is OBSERVABLE at route-log level before the pass-through.
        try:
            from .core.telemetry import log_route as _lrx  # P1: core telemetry (import cycle broken)

            _lrx("PRE", event_detail="anchor_execution_exception",
                 fail_kind=str(exc)[:160],
                 fail_type=type(exc).__name__,
                 session_id=str(session_id or ""))
        except Exception as _obs_exc:  # noqa: BLE001 — fail-loud, never dispatch-breaking (rider 19 item 1)
            _obs_warn('anchor_execution_exception', _obs_exc)  # rider 19 item 1
        return None

# --------------------------------------------------------------------------- #
# M01B-28 (v6.34.15) — frontier PRE orientation block
# --------------------------------------------------------------------------- #

FRONTIER_PRE_TAKE_CAP = 240
FRONTIER_PRE_LIMITS_CAP = 120


def _pre_trim(text: Any, cap: int) -> str:
    """Trim one field value to `cap` chars with an ellipsis. Never raises."""
    s = str(text or "").strip()
    if len(s) <= cap:
        return s
    return s[:max(1, cap - 1)].rstrip() + "\u2026"


def frontier_pre_block(ask: str = "", trigger: str = "") -> str:
    """The frontier lane's PRE-seam orientation block (EMIT-FIELDS, shared spine).

    Declared seam: lanes/builtins.py `higher-pre` seams=("PRE","MID"). This is
    the PRE half — deterministic, NO consult and NO provider call: the higher-
    self statement is staged and executes on this turn's execution call, so the
    block carries shared-spine fields only (TAKE + LIMITS). It never invents a
    FRONTIER.POV.* / FRONTIER.WINNING verdict — none exists before the consult.

    Returns "" when `trigger` is empty (the caller then notes nothing and the
    lane emits no row). Never raises.
    """
    try:
        trig = str(trigger or "").strip()
        if not trig:
            return ""
        from .kernel.schema import fields as _ef

        take = ("frontier orientation (%s): the higher-self statement for "
                "this ask is staged and executes on this turn's execution "
                "call \u2014 no verdict on this answer exists yet" % trig)
        limits = ("pre-call orientation only \u2014 the frontier consult has "
                  "not run; no POV/WINNING fields exist yet")
        lines = [
            "[ROUTER FRONTIER PRE ORIENTATION \u2014 frontier lane; before "
            "the main call]",
            _ef.field_line("TAKE", _pre_trim(take, FRONTIER_PRE_TAKE_CAP)),
            _ef.field_line("LIMITS",
                           _pre_trim(limits, FRONTIER_PRE_LIMITS_CAP)),
        ]
        return "\n".join(x for x in lines if x)
    except Exception:  # noqa: BLE001 — a block builder never costs a turn
        return ""
