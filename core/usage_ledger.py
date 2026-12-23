"""Plugin-side token-usage ledger for hermes-router (v3.5.0, blueprint 5.2).

The router drives three plugin-side model lanes whose token usage Hermes core
never sees (core accounting covers only the flash/main model in state.db):

  - render lane  (router.py curl chain)  - body is JSON-parsed, usage never read
  - anchor lane  (anchor_exec.py OpenAI) - tokens extracted for pricing, then
               discarded; only cost enters the spend ledger
  - aux lane     (semantic_classifier.py) - plugin-side HTTP, bypasses core

This ledger records (lane, model, session_id, input/output tokens, est cost)
per successful call as append-only JSONL so /router stats can render honest
per-lane token truth. It is DESCRIPTIVE ONLY: the spend ledger
(hermes-router-spend.json) stays the authoritative number the cap guard
enforces against - one authority per purpose, never two.

Honesty rule (blueprint D9): when the provider response carries no usage
block, record NOTHING - never estimate. An estimate column that looks like
measurement is worse than a gap. /router stats marks lanes partial instead.

Write discipline (canonical.py / render_inbox.py family): append-only, single
open, rotate past 10MB, chmod 0600, every failure silently swallowed - a
ledger write failure NEVER breaks a route (same contract as record_spend,
anchor_chain.py).
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

TOKENS_FILENAME = "hermes-router-tokens.jsonl"
MAX_FILE_BYTES = 10 * 1024 * 1024  # rotate past 10 MB (blueprint 5.2)
_ROTATE_KEEP_LINES = 500
# Aggregation scans read at most this many trailing lines (bounded reads).
_SCAN_LINES = 20000

_lock = threading.Lock()

VALID_LANES = ("render", "anchor", "aux", "decision")


def _store_path() -> str:
    """Profile-scoped ledger path via hermes_constants.get_hermes_home().
    Falls back to /tmp with a shadow-qualified name (mirrors canonical.py)."""
    try:
        import hermes_constants

        return str(hermes_constants.get_hermes_home() / TOKENS_FILENAME)
    except Exception:  # noqa: BLE001
        return os.path.join("/tmp", "shadow-" + TOKENS_FILENAME)


def _maybe_rotate_locked(path: str) -> None:
    try:
        if os.path.getsize(path) <= MAX_FILE_BYTES:
            return
        with open(path, "r", encoding="utf-8") as fh:
            lines = fh.readlines()
        keep = lines[-_ROTATE_KEEP_LINES:]
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.writelines(keep)
        os.replace(tmp, path)
    except Exception as exc:  # noqa: BLE001 - rotation must never break the lane
        logger.debug("tokens ledger rotate failed: %s", exc)


def record_tokens(lane: str, model: str, session_id: str,
                  input_tokens: Optional[int], output_tokens: Optional[int],
                  est_cost: Optional[float], detail: str = "",
                  task_id: str = "", event_seq: Optional[int] = None,
                  initiator: Optional[str] = None) -> bool:
    """Append one token-usage record. Returns True when written.

    Usage-absent calls (input/output None) record NOTHING - honest-absent
    beats plausible-fake (blueprint D9). v3.6 §10.4-E: records carry
    correlation task_id + monotonic event seq (suggestions.next_event_seq)
    so concurrent tool-cycle events never misattribute. Never raises; any
    failure is a silent no-op (ledger writes must never break routing).

    Phase 1 (request-routing blueprint, leg 2): additive `initiator` tag
    ("user"|"agent") — consult records carry who initiated the consult.
    None (default) omits the field entirely: legacy call sites write
    byte-identical records."""
    try:
        if lane not in VALID_LANES:
            return False
        it = int(input_tokens) if isinstance(input_tokens, (int, float)) else None
        ot = int(output_tokens) if isinstance(output_tokens, (int, float)) else None
        if it is None and ot is None:
            return False  # provider omitted usage: record nothing, never estimate
        rec = {
            "ts": round(time.time(), 3),
            "lane": str(lane),
            "model": str(model or "")[:120],
            "session_id": str(session_id or ""),
            "input_tokens": max(0, it or 0),
            "output_tokens": max(0, ot or 0),
            "est_cost_usd": round(max(0.0, float(est_cost or 0.0)), 6),
            "detail": str(detail or "")[:60],
        }
        if task_id:
            rec["task_id"] = str(task_id)[:40]
        if initiator:
            rec["initiator"] = str(initiator)[:20]
        if event_seq is not None:
            try:
                rec["event_seq"] = int(event_seq)
            except (TypeError, ValueError):
                pass
        path = _store_path()
        d = os.path.dirname(path)
        if d:
            os.makedirs(d, exist_ok=True)
        with _lock:
            _maybe_rotate_locked(path)
            with open(path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            try:
                os.chmod(path, 0o600)
            except OSError:
                pass
        return True
    except Exception as exc:  # noqa: BLE001 - persistence must never break a route
        logger.debug("tokens ledger write failed: %s", exc)
        return False


# R19.14 FIX 3 (P3): PUBLISHED pricing fallback for models whose provider does
# not expose a machine-readable /models price. These are NOT invented rates:
# every row below cites a provider-published number.
#
# JEV (typesafe) — M50-32, verified 2026-11-16 against the provider itself:
#   * https://typesafe.ai/pricing — "Price (per Btok / per Mtok): $42 / $0.042"
#     for jev-1.14.0 and jev-1.13.0, and "You pay per input token. Output tokens
#     are free." ($42 per billion = $0.042 per million.)
#   * GET https://api.typesafe.ai/openapi.json — Usage.output_tokens is
#     documented "Output tokens are currently free of charge"; input_tokens are
#     "billable input tokens".
#   The typesafe API publishes NO price field and NO billing endpoint (the spec
#   has exactly two paths: GET /v1/models, POST /v1/systemone), which is why this
#   row cannot come from the catalog the way nous/venice/abliteration rates do.
# FIX (v4.13.6 rider 3): jev_native consults pass model='jev-latest' —
# jev-latest/jev-preview are the same typesafe jev model (aliases across the
# openrouter-hosted and native-direct paths); price them identically.
_SOURCE_PUBLISHED = "provider-published"
_MEASURED_PRICING: Dict[str, Dict[str, Any]] = {
    "typesafe/jev-router": {"input_per_1m": 0.042, "output_per_1m": 0.0,
                            "source": _SOURCE_PUBLISHED},
    "typesafe/jev-latest": {"input_per_1m": 0.042, "output_per_1m": 0.0,
                            "source": _SOURCE_PUBLISHED},
    "jev-latest": {"input_per_1m": 0.042, "output_per_1m": 0.0,
                   "source": _SOURCE_PUBLISHED},
    "jev-preview": {"input_per_1m": 0.042, "output_per_1m": 0.0,
                    "source": _SOURCE_PUBLISHED},
    "typesafe/jev-preview": {"input_per_1m": 0.042, "output_per_1m": 0.0,
                             "source": _SOURCE_PUBLISHED},
    # Uncensored render lane: the provider's own published listing (3.0 in /
    # 5.0 out per 1M). The abliteration catalog now answers this directly, so
    # these rows only matter when that fetch fails.
    "abliteration/abliterated-model-large-v2": {
        "input_per_1m": 3.0, "output_per_1m": 5.0, "source": _SOURCE_PUBLISHED},
    "abliterated-model-large-v2": {
        "input_per_1m": 3.0, "output_per_1m": 5.0, "source": _SOURCE_PUBLISHED},
    "abliterated-large-v2": {
        "input_per_1m": 3.0, "output_per_1m": 5.0, "source": _SOURCE_PUBLISHED},
}


def _price_row(model: str) -> Tuple[Optional[Dict[str, Any]], str, str]:
    """(prices, key, source) for a model id — the ONE price lookup. Never raises.

    R76-P1-U2: estimate_cost and describe_price must agree on the key they used,
    or a banner cannot honestly say WHICH model and WHICH table row produced its
    number. `key` is the row actually matched (alias-normalised when the measured
    table answered), so an unpriced model is reportable by id and key instead of
    being papered over with a rate for a model nobody dispatched.
    """
    m = str(model or "")
    try:
        # OWNER RULING 2026-11-07: the PROVIDER is the price authority and config
        # is the FALLBACK. Config-first meant a hardcoded literal
        # (anchor_chain.pricing, e.g. sonnet 2.0/10.0) silently outranked live
        # data, so a real price change never reached a banner or the ledger. The
        # provider row is cached (PRICING_TTL_S = 12h) and fail-open, so this is
        # still a bounded, non-blocking lookup.
        from .. import provider_prices as _pp

        row = _pp.provider_price_for(m)
        if isinstance(row, dict):
            return row, m, "provider"
        from .. import anchor_chain

        pricing = anchor_chain.load_anchor_chain().pricing
        row = pricing.get(m) if isinstance(pricing, dict) else None
        if isinstance(row, dict):
            return row, m, "config"
        # R19.14 FIX 3 (P3): provider lookup misses for models whose rate the
        # provider publishes only as prose (typesafe jev — see _MEASURED_PRICING).
        # M50-32: the SOURCE label comes from the row, never a literal here — a
        # hardcoded "measured" re-badged a provider-published rate as a guess.
        row = _MEASURED_PRICING.get(m)
        if isinstance(row, dict):
            return row, m, str(row.get("source") or "measured")
        # v4.13.6 rider 3: alias normalization — try the model name with/without
        # the provider prefix so 'jev-latest' and 'typesafe/jev-latest' resolve to
        # the same row either way.
        low = m.strip().lower()
        alias = low.split("/", 1)[1] if low.startswith("typesafe/") else "typesafe/" + low
        row = _MEASURED_PRICING.get(alias)
        if isinstance(row, dict):
            return row, alias, str(row.get("source") or "measured")
        return None, m, ""
    except Exception:  # noqa: BLE001 — a price lookup must never break a lane
        return None, m, ""


def describe_price(model: str) -> Dict[str, Any]:
    """What the price lookup actually resolved: model, matched key, source, priced.

    R76-P1-U2: cost surfaces log this so an unpriced model is reported by id AND
    table key (the asterisk is honest); it never becomes a reason to invent a rate.
    """
    prices, key, source = _price_row(model)
    return {"model": str(model or ""), "key": key, "source": source,
            "priced": isinstance(prices, dict)}


def price_key(meta: Optional[Dict[str, Any]],
              fallback_model: str = "") -> str:
    """THE billing-id resolver — the one place a plugin lane decides which model
    id a price lookup may use. Never raises.

    R76-P1-U2e (class-closing): a lane that dispatches without naming a model
    (the `nous` branch lets the aux client pick) records the id the transport
    REPORTED in ``meta["price_model"]`` — '' when it reported none. That empty
    key is the honest answer: `estimate_cost('')` yields 0.0 and the banner
    renders the unpriced marker. Substituting ``cfg.get("model")`` /
    ``DEFAULTS["model"]`` here is what billed a model nobody dispatched.

    Lanes that dispatch an explicit model have no ``price_model`` key; their
    ``meta["model"]`` IS the dispatched id, so it is the key. ``fallback_model``
    exists only for render call sites that hold the id as a separate argument —
    it must be that same dispatched id, never a cfg default.
    """
    try:
        if not isinstance(meta, dict):
            return str(fallback_model or "")
        if "price_model" in meta:
            return str(meta.get("price_model") or "")
        return str(meta.get("model") or fallback_model or "")
    except Exception:  # noqa: BLE001 — a resolver fault must price as unknown
        return ""


def estimate_cost(model: str, input_tokens: Optional[int],
                  output_tokens: Optional[int]) -> float:
    """Estimate cost from the anchor_chain pricing table (the plugin's only
    price source). Unknown/unpriced model -> 0.0 — no fabricated pricing.
    R19.14 FIX 3: the MEASURED fallback table covers OpenRouter-hosted
    reflex models the catalog misses. Never raises."""
    try:
        prices, _key, _src = _price_row(str(model or ""))
        if not isinstance(prices, dict):
            return 0.0
        it = max(0, int(input_tokens or 0))
        ot = max(0, int(output_tokens or 0))
        cost = (it / 1_000_000.0) * float(prices.get("input_per_1m", 0.0) or 0.0)
        cost += (ot / 1_000_000.0) * float(prices.get("output_per_1m", 0.0) or 0.0)
        return round(max(0.0, cost), 6)
    except Exception:  # noqa: BLE001
        return 0.0


def read_records(max_lines: int = _SCAN_LINES) -> List[Dict[str, Any]]:
    """Bounded read of the ledger (last max_lines records), newest last.
    Corrupt/torn lines are skipped. Never raises."""
    out: List[Dict[str, Any]] = []
    try:
        path = _store_path()
        if not os.path.exists(path):
            return out
        with open(path, "r", encoding="utf-8") as fh:
            lines = fh.readlines()[-max(1, int(max_lines)):]
        for line in lines:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(rec, dict):
                out.append(rec)
        return out
    except Exception as exc:  # noqa: BLE001
        logger.debug("tokens ledger read failed: %s", exc)
        return out


def aggregate(records: Optional[List[Dict[str, Any]]] = None, *,
              since_ts: float = 0.0, session_id: str = "") -> Dict[str, Any]:
    """Aggregate ledger records into per-lane totals. Windows: since_ts>0
    filters by record ts; session_id filters per-session (empty = all).
    Returns {lane: {calls, input_tokens, output_tokens, est_cost_usd,
    calls_missing_usage}}. Never raises."""
    try:
        recs = records if records is not None else read_records()
        lanes: Dict[str, Dict[str, Any]] = {}
        for rec in recs:
            lane = str(rec.get("lane") or "")
            if lane not in VALID_LANES:
                continue
            ts = rec.get("ts")
            if since_ts and isinstance(ts, (int, float)) and ts < since_ts:
                continue
            sid = str(rec.get("session_id") or "")
            if session_id and sid != session_id:
                continue
            bucket = lanes.setdefault(lane, {
                "calls": 0, "input_tokens": 0, "output_tokens": 0,
                "est_cost_usd": 0.0, "calls_missing_usage": 0,
            })
            bucket["calls"] = int(bucket["calls"]) + 1
            bucket["input_tokens"] = int(bucket["input_tokens"]) + int(rec.get("input_tokens") or 0)
            bucket["output_tokens"] = int(bucket["output_tokens"]) + int(rec.get("output_tokens") or 0)
            bucket["est_cost_usd"] = round(float(bucket["est_cost_usd"]) + float(rec.get("est_cost_usd") or 0.0), 6)
        return lanes
    except Exception as exc:  # noqa: BLE001
        logger.debug("tokens ledger aggregate failed: %s", exc)
        return {}


def tag_last_render_initiator(session_id: str, initiator: str) -> bool:
    """Leg 8: thread the declared-claim initiator onto the LAST render-lane
    tokens record for this session (written by router._record_usage during
    the just-completed uncensored render — router.py has no session→initiator
    context at that seam). Rewrites the ledger tail record in place; a
    record already carrying an initiator keeps it (fresh tags overwrite only
    when the record is untagged — same preservation rule as
    the retired per-agent spend counter). Returns True when tagged. Never
    raises; observability must never break delivery."""
    try:
        tag = str(initiator or "").strip()
        if not tag:
            return False
        path = _store_path()
        if not os.path.exists(path):
            return False
        with _lock:
            with open(path, "r", encoding="utf-8") as fh:
                lines = fh.readlines()
            tagged = False
            for idx in range(len(lines) - 1, -1, -1):
                try:
                    rec = json.loads(lines[idx])
                except (ValueError, TypeError):
                    continue
                if not isinstance(rec, dict) or rec.get("lane") != "render":
                    continue
                if str(rec.get("session_id") or "") != str(session_id or ""):
                    continue
                if not rec.get("initiator"):
                    rec["initiator"] = tag[:20]
                    lines[idx] = json.dumps(rec, ensure_ascii=False) + "\n"
                    tagged = True
                break
            if tagged:
                with open(path, "w", encoding="utf-8") as fh:
                    fh.writelines(lines)
                try:
                    os.chmod(path, 0o600)
                except OSError:
                    pass
            return tagged
    except Exception as exc:  # noqa: BLE001 - observability never breaks delivery
        logger.debug("render initiator tag failed: %s", exc)
        return False


def _test_reset() -> None:
    """Tests-only hook: the ledger path is monkeypatched via _store_path in
    tests; nothing in-process to reset (no caches)."""
    return None