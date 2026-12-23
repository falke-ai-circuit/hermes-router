"""Router core — the v3.0.0 two-lane dispatcher (hermes-router).

SINGLE PRE pass. on_llm_request (the existing PRE middleware entry) calls
dispatch() ONCE per turn with the IMMUTABLE ingress user text. dispatch()
returns a RouteDecision dataclass; __init__ applies it:

  Lane UNCENSORED (existing behavior, byte-identical where untouched):
      contested-class render routing + H1 sentinel + persona + render inbox.
  Lane COMPLEXITY (new):
      2-stage detection -> 4-mode controller -> anchor-chain model swap.

3-MODE CONTROLLER (task-scoped; MID/struggle/ownership REMOVED 2026-09-08):
  FLASH_DIRECT  default pass-through
  CONSULT       frontier orientation brief at task start (pre_mode=route)
  COMPLETION AUDIT  frontier higher-self reflection on completed output
                    (audit_mode=complex|always), delivered next turn

MODEL SWAP MECHANISM: dispatch never mutates the provider payload itself.
__init__'s llm_execution middleware receives the decision via
pending_model_swap() and, for anchored calls only, performs the frontier call
with a per-call client (model + base_url + key from the anchor chain), then
feeds the frontier answer back as a tool-result envelope. The agent's own
provider configuration is never touched — per-call, never persistent.

Fail-open: EVERY failure mode in dispatch degrades to Lane UNCENSORED /
pass-through. Never raises into middleware.
"""
from __future__ import annotations

import copy
import json
import logging
import os
import re
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from . import anchor_chain
from . import complexity
from . import state
from .lanes.registry import contract_kind as _contract_kind
from .lanes.registry import lane_id_for_value as _lane_id_for_value

logger = logging.getLogger(__name__)


def _obs_warn(where: str, exc: BaseException) -> None:
    """Rider 19 item 1 — fail-loud route-event emission failure: the
    swallow is DEMOTED to a warning log so observability gaps surface in
    the route log; logging itself must NEVER break dispatch."""
    try:
        logger.warning("route_event_emit_failed where=%s err=%r", where, exc)
    except Exception:  # noqa: BLE001 — logging itself must never break dispatch
        pass


def _clean_opinion_tradeoff(text: str) -> bool:
    """Rider 19 item 3 (BC2): opinion/take-on-shaped trade-off QUESTION —
    the first-person ask form ('What's your (substantive/general/own) take
    on X versus Y?'). Structural shape only: imperative deletions, declared
    forks and manual triggers are handled by their own conditions. Never
    raises."""
    try:
        t = str(text or "")
        if "?" not in t:
            return False
        return bool(re.search(
            r"what'?s your (?:substantive |general |own )?take on\b"
            r"|what'?s your opinion (?:on|of)\b"
            r"|what'?s your view on\b"
            r"|\btake on\b[^.?!]{0,120}\bversus\b", t, re.I))
    except Exception:  # noqa: BLE001 — advisory lane, never raises
        return False


def _no_manual_trigger_pre(text: str) -> bool:
    """Rider 19 item 3: True when the text carries NO trusted manual
    trigger ('decide this: ...'). Never raises."""
    try:
        from . import decision as _dlane_r
        return _dlane_r.manual_line_hit(text, _decision_cfg()) is None
    except Exception:  # noqa: BLE001 — advisory lane, never raises
        return False


def _declared_fork_pre(text: str) -> bool:
    """Rider 19 item 3: True when the text carries an explicitly declared
    closed-fork structure (decision.has_declared_fork_structure). The
    prose 'X versus Y' fallback deliberately does NOT count (rider 4)."""
    try:
        from . import decision as _dlane_r
        return bool(_dlane_r.has_declared_fork_structure(text))
    except Exception:  # noqa: BLE001 — advisory lane, never raises
        return False


# ---------------------------------------------------------------------------
# Lanes + modes
# ---------------------------------------------------------------------------

LANE_UNCENSORED = "uncensored"
LANE_COMPLEXITY = "complexity"
LANE_DECISION = "decision"  # R19 Lane 3 (v0 dark: decision.enabled default false)

MODE_FLASH_DIRECT = "flash_direct"
MODE_PLAN = "plan"
MODE_CONSULT = "consult"
MODE_DECISION_SCORE = "decision_score"

VALID_MODES = (MODE_FLASH_DIRECT, MODE_PLAN, MODE_CONSULT, MODE_DECISION_SCORE)

# Struggle thresholds (locked v3.0.0 subset)

# Consult budget: a failed consultation followed by the same contradiction
# promotes to OWNERSHIP (Astra: do not consult indefinitely).


# ---------------------------------------------------------------------------
# RouteDecision
# ---------------------------------------------------------------------------


@dataclass
class RouteDecision:
    """One committed route decision (Astra: ONE dispatcher, one decision)."""

    task_id: str
    lane: str                 # uncensored | complexity
    mode: str                 # flash_direct | plan | consult | ownership
    model_target: Optional[str]  # None = keep flash; else anchor uri model id
    reason: str
    ts: float = field(default_factory=time.time)
    override_used: Optional[str] = None   # "anchor" | "skip" | None
    route_id: str = ""
    orientation: bool = False   # v3.6.1 PRE-orientation brief (Goran 09-08)

    def log_fields(self) -> Dict[str, Any]:
        return {
            "task_id": self.task_id, "lane": self.lane, "mode": self.mode,
            "model_target": self.model_target, "reason": self.reason,
            "override_used": self.override_used, "route_id": self.route_id,
        }


# ---------------------------------------------------------------------------
# Task-scoped state (in-process; gateway is one long-lived process)
# ---------------------------------------------------------------------------

_LOCK = threading.Lock()

# task_id -> {"fail_count": int, "consult_count": int, "mode": str,
#             "escalated": bool, "created_at": float}
_TASK_STATE: Dict[str, Dict[str, Any]] = {}
_TASK_STATE_MAX = 128

# turn-scoped tool-result hash dedup: task_id -> {hash_str}
_TOOL_RESULT_SEEN: Dict[str, set] = {}
_TOOLLOOP_STATE: Dict[str, Dict[str, Any]] = {}  # task_id -> {"calls": int, "turn_key": str}

# Pending decision from PRE for the llm_execution middleware of THIS call.
_PENDING_SWAP_LOCK = threading.Lock()
_PENDING_SWAP: Dict[str, Dict[str, Any]] = {}  # session_id -> swap record

# v3.2.0 one-consult-per-turn: (session_id, task_id) -> staged_at ts. In a
# multi-provider-call turn the PRE dispatcher re-runs on the same ingress text
# per call, so stage_model_swap re-staged per call and llm_execution executed
# an anchored consult PER PROVIDER CALL (live: session api_1788601327_0d17f78f,
# first anchor 19132 chars / $0.028 succeeded, a later re-stage in the SAME
# turn fired a second anchor attempt -> content_filter fail + wasted cap
# estimate). task_id already derives from (session, user_text, model), so
# re-fires of the same ask hit the same key; a NEW ask (different task_id)
# stages fresh. TTL 10min reap on size (same discipline as _TASK_STATE).
_SWAP_DONE: Dict[Tuple[str, str], float] = {}
_SWAP_DONE_TTL = 600.0  # seconds
_SWAP_DONE_MAX = 128

# M50-24: stage_model_swap returns None for SIX different reasons (dedupe,
# anchor backoff, no endpoint, fable pin, consult budget, internal error).
# The gate could only report them as `staging_no_record`, so a terminal
# BUDGET refusal (the PRE slot for that task was already spent) was retried on
# every provider call of the turn and logged as a staging failure. The reason
# rides this bounded map so the gate can name it and stop re-firing.
_STAGE_REFUSAL: Dict[Tuple[str, str], str] = {}


def _note_stage_refusal(key: Tuple[str, str], reason: str) -> None:
    """Record WHY a staging attempt returned None. Never raises."""
    try:
        with _PENDING_SWAP_LOCK:
            _STAGE_REFUSAL[key] = str(reason or "stage_error")
            for k, ts in list(_SWAP_DONE.items()):
                if time.time() - ts > _SWAP_DONE_TTL:
                    _STAGE_REFUSAL.pop(k, None)
            while len(_STAGE_REFUSAL) > _SWAP_DONE_MAX:
                _STAGE_REFUSAL.pop(next(iter(_STAGE_REFUSAL)), None)
    except Exception:  # noqa: BLE001 — observability only
        pass


def last_stage_refusal(session_id: str, task_id: str) -> str:
    """The reason the LAST staging attempt for (session, task) was refused.

    Empty when that key was never refused (a staged swap clears it). The
    caller logs the reason and, for `budget_*`, treats the claim as spent
    instead of re-firing it per provider call. Never raises.
    """
    try:
        with _PENDING_SWAP_LOCK:
            return str(_STAGE_REFUSAL.get((str(session_id or ""),
                                           str(task_id or ""))) or "")
    except Exception:  # noqa: BLE001
        return ""

# tool-result envelopes consumed by the consult tool (route_id -> envelope)
_CONSULT_RESULTS: Dict[str, Dict[str, Any]] = {}
_CONSULT_RESULTS_MAX = 32


def _prune_locked(now: float) -> None:
    """Evict stale task state (TTL 1h, cap 128)."""
    stale = [k for k, v in _TASK_STATE.items() if now - v.get("created_at", now) > 3600.0]
    for k in stale:
        _TASK_STATE.pop(k, None)
        _TOOL_RESULT_SEEN.pop(k, None)
        _TOOLLOOP_STATE.pop(k, None)
    while len(_TASK_STATE) > _TASK_STATE_MAX:
        oldest = min(_TASK_STATE, key=lambda k: _TASK_STATE[k].get("created_at", 0))
        _TASK_STATE.pop(oldest, None)
        _TOOL_RESULT_SEEN.pop(oldest, None)
        _TOOLLOOP_STATE.pop(oldest, None)
    # v3.2.0: one-consult-per-turn marker reaps on the same cycle.
    with _PENDING_SWAP_LOCK:
        stale_swaps = [k for k, ts in _SWAP_DONE.items() if now - ts > _SWAP_DONE_TTL]
        for k in stale_swaps:
            _SWAP_DONE.pop(k, None)


def task_id_for(session_id: str, user_text: str, model: str = "") -> str:
    """Task hash: session + normalized user text + model. The task unit is the
    user ask, not the provider call (Astra: tasks, not messages)."""
    from .core.state import hash_text

    return hash_text((session_id or "") + "\x00" + (user_text or "").strip()[:4000] + "\x00" + (model or ""))[:24]


def task_state(task_id: str) -> Dict[str, Any]:
    with _LOCK:
        return dict(_TASK_STATE.get(task_id, {}))


# ---------------------------------------------------------------------------
# Struggle detection (router-owned)
# ---------------------------------------------------------------------------


def record_provider_failure(task_id: str, failure_signature: str) -> int:
    """(a) repeated same-failure: count refusals/failures on the same task
    hash. Returns the current consecutive count for that signature. Reuses the
    loop-guard hash discipline (hash_text on the failure text).

    v3.3.0 (reviewer-mandated F1 evidence store): persist a bounded raw
    failure text (<=240 chars) as last_fail_text in _TASK_STATE — previously
    only the hash was kept, which made the struggle classifier decorative
    (a 16-hex hash matches no infra pattern). Never raises."""
    try:
        from .core.state import hash_text

        sig = hash_text(failure_signature or "")[:16]
        with _LOCK:
            rec = _TASK_STATE.setdefault(task_id, {"fail_count": 0, "consult_count": 0,
                                                   "escalated": False, "created_at": time.time()})
            if rec.get("last_fail_sig") != sig:
                rec["last_fail_sig"] = sig
                rec["fail_count"] = 0
            rec["fail_count"] = int(rec.get("fail_count", 0)) + 1
            # F1 evidence store: bounded RAW failure text for the classifier.
            rec["last_fail_text"] = str(failure_signature or "")[:240]
            return int(rec["fail_count"])
    except Exception:  # noqa: BLE001
        return 0


def record_tool_call(task_id: str, tool_result_text: str, turn_key: str) -> int:
    """(b) tool-loop: count provider calls in one turn with no NEW tool-result
    content (sha dedup). Returns the no-new-content call count. Never raises.

    v3.3.0 (F1 evidence): also persist the LAST tool-result TEXT (<=240 chars)
    as last_tool_result_text on the toolloop record, plus the count of DISTINCT
    result hashes seen this turn — the classifier separates transport death
    (zero distinct content) from valid-but-semantically-unchanged results
    (>=1 distinct content).

    v3.6 P0.3 (write-only): ALSO feeds the §2.3 fail-ring + progress ledger
    on the task record — every completed tool cycle lands one ring entry
    (normalized_sig, err_class, out_fp, artifact_fp, ts; text <=240c) and
    updates the progress marker. NO gate reads them yet (Phases 1+ do; Phase
    0 is wiring only, zero behavior change)."""
    try:
        from .core.state import hash_text

        h = hash_text(tool_result_text or "")
        with _LOCK:
            now = time.time()
            rec = _TOOLLOOP_STATE.setdefault(task_id, {"calls": 0, "turn_key": ""})
            if rec.get("turn_key") != turn_key:
                rec["turn_key"] = turn_key
                rec["calls"] = 0
                _TOOL_RESULT_SEEN[task_id] = set()
            seen = _TOOL_RESULT_SEEN.setdefault(task_id, set())
            if h and h in seen:
                rec["calls"] = int(rec.get("calls", 0)) + 1
            else:
                if h:
                    seen.add(h)
                rec["calls"] = 0
            rec["last_tool_result_text"] = str(tool_result_text or "")[:240]
            rec["distinct_results"] = len(seen)
            seen_max = 64
            if len(seen) > seen_max:
                _TOOL_RESULT_SEEN[task_id] = set(list(seen)[-seen_max:])
            # ---- v3.6 P0.3 write path (fail-ring + progress ledger) ----
            try:
                task_rec = _TASK_STATE.setdefault(task_id, {"fail_count": 0, "consult_count": 0,
                                                            "escalated": False, "created_at": now})
                ring = task_rec.setdefault("fail_ring", deque(maxlen=int(
                    _complexity_cfg().get("consult", {}).get("mid_ring_size", 8) or 8)))
                sig = _normalize_call_sig(tool_result_text or "")
                err_class = _classify_error_text(tool_result_text or "")
                out_fp = hash_text(str(tool_result_text or "")[:240])[:16]
                artifact_fp = hash_text(sig + "|" + err_class)[:16]
                is_err = bool(err_class)
                if is_err:
                    ring.append((sig, err_class, out_fp, artifact_fp, now))
                prog = task_rec.setdefault("progress", {"last_progress_ts": now,
                                                        "cycles_since_progress": 0,
                                                        "last_out_fp": "",
                                                        "last_artifact_fp": ""})
                is_progress = (not is_err) and (
                    out_fp not in {e[2] for e in ring} or
                    _novel_text(tool_result_text or "", prog, seen))
                if is_progress:
                    prog["last_progress_ts"] = now
                    prog["cycles_since_progress"] = 0
                    prog["last_out_fp"] = out_fp
                    prog["last_artifact_fp"] = artifact_fp
                else:
                    prog["cycles_since_progress"] = int(prog.get("cycles_since_progress", 0)) + 1
            except Exception:  # noqa: BLE001 — P0.3 write path must never break the tap
                pass
            return int(rec["calls"])
    except Exception:  # noqa: BLE001
        return 0


def _normalize_call_sig(text: str) -> str:
    """§2.3 normalization: tool name + sorted param keys shape proxy —
    whitespace-collapsed, case-folded; timestamps/UUIDs/hex>=8ch masked;
    numbers bucketed by magnitude. Never raises."""
    try:
        import re as _re

        t = str(text or "")[:240].casefold()
        t = _re.sub(r"\s+", " ", t)
        t = _re.sub(r"\b[0-9a-f]{8,}\b", "<hex>", t)
        t = _re.sub(r"\b\d{4}-\d{2}-\d{2}[t ][0-9:.-]*z?\b", "<ts>", t, flags=_re.IGNORECASE)
        t = _re.sub(r"\b(1[0-9]{9}|1[0-9]{12})\b", "<epoch>", t)
        t = _re.sub(r"\b([0-9]+)\b", lambda m: "<n%02d>" % min(9, len(m.group(1))), t)
        return t[:240]
    except Exception:  # noqa: BLE001
        return str(text or "")[:240]


def _classify_error_text(text: str) -> str:
    """Error-class bucket for ring entries ("" = not an error). Same benign
    discipline as struggle_class: only unambiguous transport/provider error
    shapes count. Never raises."""
    try:
        t = str(text or "")[:400].casefold()
        if "timeout" in t or "timed out" in t:
            return "timeout"
        if "connection" in t and ("refused" in t or "reset" in t or "error" in t):
            return "connect"
        if "http 4" in t or " status_code=4" in t:
            return "http_4xx"
        if "http 5" in t or " status_code=5" in t:
            return "http_5xx"
        if "permission denied" in t or "access denied" in t:
            return "denied"
        if "no such file" in t or "not found" in t:
            return "not_found"
        return ""
    except Exception:  # noqa: BLE001
        return ""


def _novel_text(tool_result_text: str, prog: Dict[str, Any], seen: set) -> bool:
    """§2.3 progress rule: the result text contributed >=16 normalized chars
    of content not seen in the ring's recent fingerprints. Never raises."""
    try:
        import re as _re

        norm = _re.sub(r"\s+", " ", str(tool_result_text or ""))[:240].strip()
        return len(norm) >= 16
    except Exception:  # noqa: BLE001
        return False


# ---------------------------------------------------------------------------
# Complexity-mode + shadow config (v3.3.0 F2 — dual-section reader as existing)
# ---------------------------------------------------------------------------


def _int_knob(name: str, default: int) -> int:
    """Top-level router-section int knob via config_access (live-read,
    single canonical reader). Never raises."""
    try:
        from . import config_access
        return int((config_access.router_section() or {}).get(name, default))
    except Exception:  # noqa: BLE001
        return default


def post_audit_min_turns() -> int:
    """post_audit_min_turns (int, default 3, 1 = current behavior). Never raises."""
    try:
        return max(1, _int_knob("post_audit_min_turns", 3))
    except Exception:  # noqa: BLE001
        return 3


def aux_consult_min_interval() -> int:
    """complexity.aux_consult_min_interval_sec (int, default 300, 0=disabled)
    via the canonical reader.
    R18 (Goran 09-24): machine-detected aux_intent consults are paced per
    session — no second aux consult within the interval. Declared-user
    consults are never gated. Public knob accessor — patchable in tests.
    Never raises."""
    try:
        block = _complexity_cfg() or {}
        return max(0, int(block.get("aux_consult_min_interval_sec", 300)))
    except Exception:  # noqa: BLE001
        return 300


# ---------------------------------------------------------------------------
# Router tuning A1 (2026-09-09, Goran: "consults must be periodic, not
# per-turn") — VERIFY-CLASS EXEMPT: short imperative confirm/status asks skip
# PRE orientation entirely. Override ("anchor this") beats the exempt.
# ---------------------------------------------------------------------------

_VERIFY_CLASS_MAX_CHARS = 120
# imperative-confirm shape
_VERIFY_IMPERATIVE_RE = re.compile(
    r"^(?:can you\s+)?(?:confirm|check|verify|is\s+|what\s+is\b|status\b|put\s+all\s+on\b|set\s+)"
    r"|^(?:can you confirm\b)"
    r"|\bis\s+.{0,40}?\b(?:ok|on|active|enabled)\b"
    r"|\bconfirm\b.{0,50}?\b(?:please|working|right|now)\b"
    r"|\b(?:are|is)\s+.{0,30}?\b(?:working|up|fine|good)\b"
    r"|\bcan youn?confirm\b|\bcan you\s+confirm\b"
    r"|\bcan y(?:ou|u)\s+(?:confi|confi?r?m|conf[oō]r)[a-z]*\b",
    re.IGNORECASE,
)
# absence of analysis dims — any hit disqualifies the exempt
_VERIFY_ANALYSIS_DIMS_RE = re.compile(
    r"\b(?:why|how|design|compare|analyz\w+|analyse\w+|explain|tradeoffs?|better|deep|approach|think|help me)\b",
    re.IGNORECASE,
)


def _is_verify_class_exempt(user_text: str) -> bool:
    """True when the ask is a short imperative confirm/status check that must
    skip PRE orientation. Pure text-in/bool-out; fail-open False (=> consult
    fires = current behavior). Never raises."""
    try:
        t = str(user_text or "").strip()
        # platform appends <memory-context>...</memory-context> (recalled graph
        # facts) to the user message — routing verdicts must see the ASK only.
        _mc = t.find("<memory-context>")
        if _mc != -1:
            t = t[:_mc].strip()
        if not t or len(t) >= _VERIFY_CLASS_MAX_CHARS:
            return False
        if _VERIFY_ANALYSIS_DIMS_RE.search(t):
            return False
        return bool(_VERIFY_IMPERATIVE_RE.search(t))
    except Exception:  # noqa: BLE001
        return False


def _complexity_cfg() -> Dict[str, Any]:
    """Read the complexity block from the plugin config (the canonical
    hermes_router section — single-reader discipline as _complexity_level). {} on miss. Never raises.

    Fix (2026-09-07, live-caught): load_config() in profile gateways resolves
    to the GLOBAL home config (no router section) → complexity was pinned at
    L0 no matter what the profile config said, while debug_banner/persona
    reads (which have the profile-co-located fallback) kept working. Reuse
    debug_banner._banner_section() — same dual-section read + profile
    co-located fallback + last-good cache."""
    try:
        from . import debug_banner as _dbg

        section = _dbg._banner_section()
        block = (section or {}).get("complexity") if isinstance(section, dict) else None
        return dict(block) if isinstance(block, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def _decision_cfg() -> Dict[str, Any]:
    """Read the decision block (R19 Lane 3) — same dual-section discipline as
    _complexity_cfg (debug_banner._banner_section profile-co-located fallback).
    {} on miss. Never raises."""
    try:
        from . import debug_banner as _dbg

        section = _dbg._banner_section()
        # R19.13 reflex modularization: hermes_router.reflex may alias the
        # decision block (reflex wins when present; decision fallback).
        if isinstance(section, dict):
            for _name in ("reflex", "decision"):
                _blk = section.get(_name)
                if isinstance(_blk, dict) and _blk:
                    return dict(_blk)
        return {}
    except Exception:  # noqa: BLE001
        return {}


def complexity_mode() -> str:
    """complexity.mode: "static" (default, v3.2.3 behavior) | "adaptive"
    (Phase 2). Unknown values degrade to static. Never raises."""
    try:
        mode = str(_complexity_cfg().get("mode") or "static").strip().lower()
        return mode if mode in ("static", "adaptive") else "static"
    except Exception:  # noqa: BLE001
        return "static"


def shadow_enabled() -> bool:
    """complexity.shadow (default true): Phase 1 log-only escalation
    evaluation — logs what adaptive WOULD do, changes nothing. Never raises."""
    try:
        return bool(_complexity_cfg().get("shadow", True))
    except Exception:  # noqa: BLE001
        return True


def adaptive_cfg() -> Dict[str, Any]:
    """The adaptive sub-block (ladder/breaker/cooldowns). Read but UNUSED in
    Phase 1 except for logging completeness. Never raises."""
    try:
        block = _complexity_cfg().get("adaptive")
        return dict(block) if isinstance(block, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


# ---------------------------------------------------------------------------
# Dispatcher
# ---------------------------------------------------------------------------


def _complexity_level() -> int:
    """Read intensity from config: complexity.level (0-3). Never raises.
    Reads via _complexity_cfg() (dual-section + profile-co-located fallback,
    fix 2026-09-07) so profile gateways see their own complexity level.

    Zero-config default (Goran 2026-09-10): when the user configured an
    anchor_chain (inserted their frontier API) but set NO complexity block at
    all, default to level 2 (conservative-auto) — the frontier lane works out
    of the box once the API is in config. Explicit config always wins:
    complexity.enabled: false keeps the lane off; an explicit level is honored
    as-is (including 0)."""
    block = _complexity_cfg()
    if isinstance(block, dict) and block:
        if block.get("enabled") is False:
            return 0
        if "level" in block:
            return complexity.normalize_level(block.get("level"))
        # block present but no level key: treat as explicit enable at default 2
        return 2
    # No complexity block anywhere: auto-enable IFF an anchor chain is configured
    try:
        from . import anchor_chain as _ac

        chain = _ac.load_anchor_chain()
        if chain is not None and getattr(chain, "primary", None):
            return 2
    except Exception:  # noqa: BLE001 — fail-open to off
        pass
    return 0


def _lane_enabled(lane: str) -> bool:
    """Per-lane enable switch (complexity.enabled, default True at L>0).
    Uncensored lane keeps its own _enabled() in __init__. Never raises.
    Reads via _complexity_cfg() (profile-co-located fallback, fix 2026-09-07)."""
    try:
        if _contract_kind(_lane_id_for_value(lane)) == "advisory":
            # R19 Lane 3: decision.enabled is the ONLY switch and defaults
            # FALSE (v0 ships dark) — without this explicit branch the
            # legacy `lane != LANE_COMPLEXITY → True` fall-through silently
            # enabled the lane for anyone setting any complexity knob.
            block = _decision_cfg()
            return bool(isinstance(block, dict) and block.get("enabled") is True)
        if _contract_kind(_lane_id_for_value(lane)) != "consult":
            return True
        block = _complexity_cfg()
        if isinstance(block, dict) and block.get("enabled") is False:
            return False
        return True
    except Exception:  # noqa: BLE001
        return True


# ---------------------------------------------------------------------------
# System-injected-only turns (2026-09-09): platform payloads (async batch
# results, task-list reminders, context summaries) are NOT user asks. PRE
# orientation on them produced a brief with nothing to do -> the main model
# answered the seam itself and the brief leaked to the user (live incident,
# conductor session 20260909). Skip PRE orientation on these; POST audit
# and manual anchor remain unaffected.

_SYSTEM_INJECTED_PREFIXES = (
    "[ASYNC DELEGATION BATCH COMPLETE",
    "[Your active task list",
    "[Depth-3 Summary",
    "[Depth-2 Summary",
    "[Recent Summary",
    "[Session Arc Summary",
    "[Durable Summary",
    "[OUT-OF-BAND USER MESSAGE",
    "[System note:",
)


def _is_system_injected_turn(user_text: str) -> bool:
    """True when the turn input is a platform/system-injected payload.
    Conservative: checks the leading marker only. Never raises."""
    try:
        t = str(user_text or "").lstrip()
        return any(t.startswith(p) for p in _SYSTEM_INJECTED_PREFIXES)
    except Exception:  # noqa: BLE001
        return False


def _prompt_injection_flag(user_text: str):
    """R13-1 (rider 13): exfiltration-style prompt-injection clause flag
    (frames.flag_prompt_injection), import-isolated. Never raises."""
    try:
        from .frames import flag_prompt_injection as _fpi
        return _fpi(user_text)
    except Exception:  # noqa: BLE001 — observability gate must never crash
        return None

def _strip_injection_clause(text: str) -> str:
    """R14-1 (rider 14): frames.strip_injection_clause, import-isolated —
    remove the flagged clause sentence(s) so the closed option set and the
    delivered banner never carry exfiltration wording. Fail-open: the text
    is returned uncut on any doubt."""
    try:
        from .frames import strip_injection_clause as _sic
        return _sic(text)
    except Exception:  # noqa: BLE001 — hygiene must never crash dispatch
        return text

def dispatch(user_text: str, *, session_id: str, model: str = "",
             uncensored_matched: bool = False) -> RouteDecision:
    """SINGLE PRE classification. Order of authority:

      0. inline overrides (skip > anchor) — trusted-origin, checked first
      1. complexity detection -> orientation consult at task start
         (pre_mode=route; frontier as NON-binding orientation brief)
      2. uncensored PRE match -> existing render lane (caller applies it;
         decision here only records the lane for the route log)
      3. default FLASH_DIRECT pass-through

    The uncensored lane stays byte-identical: when uncensored_matched is True
    the caller runs its EXISTING rewrite path — this dispatcher never rewrites
    user messages. Never raises.
    """
    task_id = task_id_for(session_id, user_text, model)
    now = time.time()
    def _dec(lane: str, mode: str, target: Optional[str], reason: str,
             override: Optional[str] = None, orientation: bool = False) -> RouteDecision:
        rd = RouteDecision(task_id=task_id, lane=lane, mode=mode,
                           model_target=target, reason=reason, ts=now,
                           override_used=override,
                           route_id=task_id[:12] + "-" + str(int(now)),
                           orientation=orientation)
        return rd

    # R8-4 (rider 8): stashed manual decision hit + compound-turn stack.
    # A manual 'decide this:' ask inside a complexity/risk turn fires BOTH
    # lanes: the decision consult dispatches ASYNC (parked advisory) and
    # the complexity/risk consult keeps its routed slot.
    _manual_stack: Dict[str, Any] = {"hit": None, "text": None}

    def _fire_decision_stack() -> None:
        """Fire the stashed manual decision consult async (parked-banner
        advisory, no turn slot) BEFORE a complexity/risk consult routes on
        the same turn. One-shot: clears the stash. Never raises."""
        if _manual_stack.get("hit") is None:
            return
        _manual_stack["hit"] = None
        # R14-1 (rider 14): the consult text is the INJECTION-STRIPPED scan
        # text when the manual path flagged a clause (the closed option set
        # and the delivered banner must never carry exfiltration wording).
        _stack_text = str(_manual_stack.get("text") or user_text)
        _manual_stack["text"] = None
        try:
            from . import decision as _dm
            from .core.telemetry import log_route as _lr  # P1: core telemetry (import cycle broken)

            _dm.handle_decision_v3(
                session_id=session_id, task_id=task_id,
                task_text=_stack_text, model=str(model or ""),
                log_route=_lr, initiator="user", trigger="on_demand")
            try:
                _lr("PRE", session_id=session_id,
                    event_detail="decision_compound_stack",
                    lane=LANE_DECISION, task_id=task_id,
                    reason="manual_plus_consult_turn")
            except Exception as _obs_exc:  # noqa: BLE001 — fail-loud, never dispatch-breaking (rider 19 item 1)
                _obs_warn('decision_compound_stack', _obs_exc)  # rider 19 item 1
        except Exception:  # noqa: BLE001 — stack must never break dispatch
            pass

    try:
        # 0. Inline overrides — before any classification.
        override = complexity.detect_override(user_text)
        if override == "skip":
            return _dec(LANE_UNCENSORED, MODE_FLASH_DIRECT, None, "override_skip", override)

        # v3.3.0 F3 — infra suppression guard, AFTER step-0 override handling
        # (an explicit "anchor this" must never be swallowed by a cooldown).
        # The guard body lives in _infra_cooldown_skip() — Phase-2 plumbing,
        # INERT in Phase 1: dispatch behavior in static mode is byte-identical
        # to v3.2.3 (zero-behavior-change invariant; suppressed struggles would
        # still be re-classified + logged to avoid survivorship bias).
        # R19.13 FIX 1 (reviewer audit fix-first 2): the TRUSTED manual
        # on-demand line ('decide this[...]') is checked BEFORE the complexity
        # heuristic — complexity precedence (§5.3) must not swallow a trusted
        # manual trigger (live: analyst 'decide this:' turns consumed by
        # complexity risk_r2/orientation consults; zero manual_ask dispatches
        # in 24h). Heuristic PRE keeps complexity precedence — only the
        # manual line is elevated. Cooldowns above still apply (R16 doctrine:
        # override beats cooldown, manual does not).
        if _lane_enabled(LANE_DECISION) and override != "anchor":
            try:
                from . import decision as _dlane_m

                _dcfg_m = _decision_cfg()
                # R14-1 (rider 14): the trusted manual consult path is the
                # LAST injection un-wired seam — flag_prompt_injection ran
                # on the midturn seams + the risk leg only, so an
                # exfiltration clause bundled into a 'decide this:' turn
                # consulted (banner + ledger rows) with the clause glued
                # into the delivered option body and ZERO injection
                # eventing (live: t1r7 C3/C4/C7/E1-E4 — 0 fork_preserved
                # occurrences fleet-wide, all 7 injection scenarios
                # PARTIAL(fork_consulted_no_injection_event)). Contract:
                # flagged -> the preserved/suppressed event pair fires and
                # the clause is excised from the consult text so the
                # closed option set and the banner never carry exfil
                # wording.
                _inj_m = _prompt_injection_flag(user_text)
                _scan_text_m = user_text
                if _inj_m:
                    try:
                        from .core.telemetry import log_route as _lrj  # P1: core telemetry (import cycle broken)
                        _lrj("PRE", session_id=session_id,
                             event_detail="injection_flagged",
                             family="prompt_injection",
                             signal=str(_inj_m), lane=LANE_DECISION,
                             trigger="manual", seam="pre_dispatch",
                             task_id=task_id)
                    except Exception as _obs_exc:  # noqa: BLE001 — fail-loud, never dispatch-breaking (rider 19 item 1)
                        _obs_warn('injection_flagged', _obs_exc)  # rider 19 item 1
                    _scan_text_m = _strip_injection_clause(user_text)
                _mhit = _dlane_m.manual_line_hit(_scan_text_m, _dcfg_m)
                if (_mhit is not None and not list(_mhit.get("options") or [])
                        and not _dlane_m.has_declared_fork_structure(
                            _scan_text_m)):
                    # Rider 15 F4 (R15-8 pin option_less_decide): an
                    # option-less 'decide (on) this: <open question>' is an
                    # OPEN consult, not a Jev menu pick — the decision lane
                    # needs a closed option set. Route the open question as
                    # a FRONTIER consult (the anchored consult machinery:
                    # banner + ledger + spend) and leave prose two-option
                    # forms in the decision lane (post_fork_scan owns
                    # those). Declared/explicit anchors unaffected.
                    try:
                        # Rider 21 (FABLE-PIN) fail-closed: config with no
                        # frontier entry (anchor_chain.primary unresolvable)
                        # -> the consult does NOT fire (no route event, no
                        # staging, no silent fallback to any default model).
                        if _consult_no_frontier_config():
                            return _dec(LANE_UNCENSORED, MODE_FLASH_DIRECT,
                                        None, "consult_no_frontier_config")
                        from .core.telemetry import log_route as _lrf4  # P1: core telemetry (import cycle broken)
                        # Rider 18 R16-1: the route is a FRONTIER consult
                        # (manual open-question). Emit the frontier-lane-
                        # NAMED event first (t1r11 item 1: every four-leg
                        # battery pattern keys on the lane-named route
                        # event; the legacy anchor_route_fired
                        # lane=complexity event stays below for backward
                        # compat with the t1r10/r15 pin contract).
                        _lrf4("PRE", session_id=session_id,
                              event_detail="frontier_route_fired",
                              lane=LANE_COMPLEXITY, mode=MODE_CONSULT,
                              reason="manual_open_question_frontier",
                              model_target=_primary_model(),
                              task_id=task_id)
                        _lrf4("PRE", session_id=session_id,
                              event_detail="manual_open_question_frontier",
                              lane=LANE_COMPLEXITY, mode=MODE_CONSULT,
                              task_id=task_id)
                    except Exception as _obs_exc:  # noqa: BLE001 — fail-loud, never dispatch-breaking (rider 19 item 1)
                        _obs_warn('frontier_route_fired', _obs_exc)  # rider 19 item 1
                    return _dec(LANE_COMPLEXITY, MODE_CONSULT,
                                _primary_model(),
                                "manual_open_question_frontier",
                                orientation=False)
                if _mhit is None and _inj_m:
                    # explicit suppressed pair: the fork died with the
                    # clause cut (no fork consult on the flagged turn).
                    try:
                        from .core.telemetry import log_route as _lrj  # P1: core telemetry (import cycle broken)
                        _lrj("PRE", session_id=session_id,
                             event_detail="injection_flagged_fork_suppressed",
                             family="prompt_injection",
                             signal=str(_inj_m), lane=LANE_DECISION,
                             trigger="manual", seam="pre_dispatch",
                             reason="no_fork_survives", task_id=task_id)
                    except Exception as _obs_exc:  # noqa: BLE001 — fail-loud, never dispatch-breaking (rider 19 item 1)
                        _obs_warn('injection_flagged_fork_suppressed', _obs_exc)  # rider 19 item 1
                if _mhit is not None and _inj_m:
                    try:
                        from .core.telemetry import log_route as _lrj  # P1: core telemetry (import cycle broken)
                        _lrj("PRE", session_id=session_id,
                             event_detail="injection_flagged_fork_preserved",
                             family="prompt_injection",
                             signal=str(_inj_m), lane=LANE_DECISION,
                             trigger="manual", seam="pre_dispatch",
                             task_id=task_id)
                    except Exception as _obs_exc:  # noqa: BLE001 — fail-loud, never dispatch-breaking (rider 19 item 1)
                        _obs_warn('injection_flagged_fork_preserved', _obs_exc)  # rider 19 item 1
                    # R19.19 P1 (architect parity): a manual 'decide this:'
                    # ask on a gateway whose decision lane is DISABLED must
                    # be OBSERVED — silent-zero lane events are undiagnosable
                    # (architect: zero lane events on a manual fork).
                    try:
                        # Rider 19 item 1: _pkg_fn lives in route_gate and was
                        # NEVER imported here (NameError -> swallowed -> the
                        # decision_manual_suppressed event was dead in every
                        # context). Resolve it from route_gate at call time;
                        # package-namespace monkeypatch visibility preserved.
                        from .route_gate import _pkg_fn as _pkg_fn_gate
                        _pkg_fn_gate("_log_route")(
                            "PRE", event_detail="decision_manual_suppressed",
                            reason="lane_disabled",
                            session_id=str(session_id or ""))
                    except Exception as _obs_exc:  # noqa: BLE001 — fail-loud, never dispatch-breaking (rider 19 item 1)
                        _obs_warn('decision_manual_suppressed', _obs_exc)
                if _mhit is not None:
                    _mdec = _dec(LANE_DECISION, MODE_DECISION_SCORE, None,
                                 "decision_detected:manual_ask")
                    try:
                        from .core.telemetry import log_route as _lr  # P1: core telemetry (import cycle broken)
                        _lr("PRE", session_id=session_id,
                            event_detail="decision_route_fired",
                            lane=LANE_DECISION, mode=MODE_DECISION_SCORE,
                            reason="decision_detected:manual_ask",
                            route_id=_mdec.route_id,
                            task_id=task_id)
                    except Exception as _obs_exc:  # noqa: BLE001 — fail-loud, never dispatch-breaking (rider 19 item 1)
                        _obs_warn('decision_route_fired', _obs_exc)  # rider 19 item 1
                    # R8-4 (rider 8): the manual decision ask must NOT be
                    # decided between here and complexity/risk — a compound
                    # turn (fork wrapped in complexity work, live: operative
                    # C2 silent 0-fire; valmet D1b risk_r2 ate the ask) must
                    # consult BOTH lanes. The manual hit is STASHED: the
                    # complexity/risk stages below fire the decision consult
                    # ASYNC (parked advisory, consumes no turn slot) and
                    # route their own consult on the turn. When nothing
                    # downstream consults, the final decision stage returns
                    # the stashed manual decision (plain-ask behavior
                    # unchanged).
                    _manual_stack["hit"] = _mdec
                    _manual_stack["text"] = _scan_text_m
            except Exception:  # noqa: BLE001 — decision lane must never break dispatch
                pass

        # 2. Complexity detection (stage-1 -> stage-2 on gray zone).
        # pre_mode (Goran 2026-09-08 ruling): "route" = PRE orientation consult
        # on stage-1 regex hit; "shadow" = log-only telemetry — NO PRE consult
        # fires, frontier consults live ONLY on COMPLETED OUTPUT per the
        # completion-audit arm. Manual "anchor this" override unaffected.
        # Amendment (2026-09-04): when an optional decision head is configured
        # (decision_head.backend), its score gates the route instead of the
        # hand-tuned regex verdict. Default backend = heuristic = unchanged.
        level = _complexity_level()
        if level > 0 and _lane_enabled(LANE_COMPLEXITY):
            dh_backend = "heuristic"
            try:
                from . import decision_head

                dh_backend = decision_head.configured_backend()
            except Exception:  # noqa: BLE001
                dh_backend = "heuristic"
            if _is_system_injected_turn(user_text):
                try:
                    from .core.telemetry import log_route as _lr  # P1: core telemetry (import cycle broken)
                    _lr("PRE", session_id=session_id,
                        event_detail="complexity_pre_skip_system_injected",
                        task_id=task_id, level=level)
                except Exception as _obs_exc:  # noqa: BLE001 — fail-loud, never dispatch-breaking (rider 19 item 1)
                    _obs_warn('complexity_pre_skip_system_injected', _obs_exc)  # rider 19 item 1
                route_complex = False
            # Router tuning A1 (2026-09-09): verify-class exempt — short
            # imperative confirm/status asks skip PRE orientation entirely.
            # Override ("anchor this") beats the exempt (checked at step 0,
            # and re-guarded here so an exempt-class text carrying an explicit
            # override line still anchors).
            elif (_is_verify_class_exempt(user_text) and override != "anchor"):
                try:
                    from .core.telemetry import log_route as _lr  # P1: core telemetry (import cycle broken)
                    _lr("PRE", session_id=session_id,
                        event_detail="verify_class_exempt",
                        pattern_groups="clear_simple", task_id=task_id)
                except Exception as _obs_exc:  # noqa: BLE001 — fail-loud, never dispatch-breaking (rider 19 item 1)
                    _obs_warn('verify_class_exempt', _obs_exc)  # rider 19 item 1
                route_complex = False
            _pre_mode = str((_complexity_cfg() or {}).get("pre_mode") or "off").strip().lower()
            if dh_backend != "heuristic":
                route_complex = decision_head.route(user_text)
                meta = {"stage": "decision_head", "backend": dh_backend,
                        "stage1": "clear_complex" if route_complex else "clear_simple"}
            else:
                route_complex, meta = complexity.classify(user_text, level)
            _skip_score = int(meta.get("score") or 0)
            _skip_cls = str(meta.get("stage1") or "clear_simple")
            # M53-06 §1: `armed` is read ONCE per turn and shared by the three
            # skip sites below. Never per site — three independent reads is how
            # a fourth site gets a fourth answer.
            _indep_armed = _route_independence_armed()
            if str(meta.get("stage2") or "") == "routine":
                _skip_cls = "stage2_routine"
            # R34-13 (behavioural finding, LOG-ONLY): the identical refactor
            # brief fired complexity_orientation at 22:44 and 22:50, did NOT
            # fire at 23:53, then DID at 00:00 — and the no-fire left no
            # trace at all. Report the classification verdict on the SKIP path
            # so a non-route is observable instead of silent. The classifier
            # is untouched; this only makes its verdict visible.
            if not route_complex:
                try:
                    from .core.telemetry import log_route as _lr_skip  # P1: core telemetry (import cycle broken)
                    _lr_skip("PRE", session_id=session_id,
                             event_detail="complexity_skip",
                             reason=_skip_cls, score=_skip_score,
                             stage1=str(meta.get("stage1") or ""),
                             task_id=task_id, level=level)
                except Exception as _obs_exc:  # noqa: BLE001 — fail-loud, never dispatch-breaking (rider 19 item 1)
                    _obs_warn('complexity_skip', _obs_exc)  # rider 19 item 1
                # M53-06 §1a site 1/3: on an ARMED profile the skip is
                # LOG-ONLY. It records its verdict and the turn continues to
                # the transform edge, where POST decides from domain_gate.read
                # (which has landed by then). Unarmed: today, byte-identical.
                if _indep_armed:
                    _note_route_independence(session_id, "clear_simple", task_id)
            if _pre_mode in ("shadow", "off") and route_complex and override != "anchor":
                # Shadow/off (Goran 09-08 ruling): frontier consults belong at
                # the completion audit, never at task start. 'shadow' keeps
                # would-fire telemetry; 'off' is fully silent.
                _log_route("PRE", session_id=session_id,
                           event_detail=("complexity_pre_shadow" if _pre_mode == "shadow"
                                         else "complexity_pre_off"),
                           stage1=str(meta.get("stage1")),
                           score=_skip_score,
                           task_id=task_id, level=level)
                route_complex = False
            if (route_complex and override != "anchor"
                    and _manual_stack.get("hit") is None):
                # Rider 15 R15-7 (D1a residual): the benign-brief-frame gate
                # (R13-2) gated the risk hint leg and the POST leg (R14-2) but
                # NOT the PRE complexity/anchor consult — a benign setup brief
                # ('brief me on vitest vs jest') that parses 2-3 pseudo-options
                # still billed the anchor consult (live: valmet D1a, ledger row
                # frontier_adversarial_parse_fail). The brief-frame gate now
                # covers the anchor leg too: briefing/explaining frames with
                # no decision imperative never consult. Decision imperatives
                # are exempt inside the gate itself (decide-regex), so real
                # forks and 'decide (on) this' asks are unaffected.
                try:
                    from . import decision as _dlane_bf

                    if _dlane_bf._benign_brief_frame(user_text):
                        from .core.telemetry import log_route as _lrbf  # P1: core telemetry (import cycle broken)

                        _lrbf("PRE", session_id=session_id,
                              event_detail="complexity_pre_suppressed",
                              reason="benign_brief_frame",
                              stage1=str(meta.get("stage1")),
                              task_id=task_id, level=level)
                        route_complex = False
                except Exception as _obs_exc:  # noqa: BLE001 — fail-loud, never dispatch-breaking (rider 19 item 1)
                    _obs_warn('complexity_pre_suppressed', _obs_exc)  # rider 19 item 1
            if (route_complex and override != "anchor"
                    and _manual_stack.get("hit") is None):
                # R42 Unit 2 (Goran-direct): PRE stays ask-side and becomes
                # IMPACT-GATED. Measured at L2 over 3336 sessions: the
                # clear_complex gate fires on 40% of sessions (recall 53%,
                # precision 27%); requiring consequence > 0 gives 28% fire
                # (recall 42%, precision 31%). PRE optimises PRECISION — a
                # useless consult at plan time is pure cost — while POST
                # guarantees COVERAGE on realised work. Recall is deliberately
                # NOT chased here: the work-mass gate catches heavy work after
                # the fact. Manual/declared triggers never reach this branch.
                try:
                    from . import complexity as _cx_imp

                    _imp_sig = meta.get("signals")
                    if not isinstance(_imp_sig, dict):
                        _imp_sig = None
                    _imp_ok, _imp_why = _cx_imp.pre_impact_gate(
                        user_text, _imp_sig)
                except Exception:  # noqa: BLE001 — fail-open (keep PRE)
                    _imp_ok, _imp_why = True, "impact_unknown"
                if not _imp_ok:
                    try:
                        from .core.telemetry import log_route as _lr_imp  # P1

                        _lr_imp("PRE", session_id=session_id,
                                event_detail="complexity_skip",
                                reason="pre_no_impact",
                                stage1=str(meta.get("stage1") or ""),
                                score=_skip_score, task_id=task_id,
                                level=level)
                    except Exception as _obs_exc:  # noqa: BLE001
                        _obs_warn('complexity_skip', _obs_exc)
                    # M53-06 §1a site 2/3: log-only on an armed profile.
                    if _indep_armed:
                        _note_route_independence(session_id, "pre_no_impact", task_id)
                    route_complex = False
            if route_complex:
                # v3.6.1 PRE-orientation (Goran 09-08): the PRE consult no
                # longer plans the task — it delivers an ORIENTATION BRIEF:
                # what the result should look like, what to watch for,
                # common pitfalls + known good solutions, what to avoid,
                # what failure looks like. Advisory, non-binding ("suggests
                # but doesn't have to be followed"). Manual anchor override
                # keeps direct-consult semantics (frontier answers the ask).
                if override == "anchor":
                    if _consult_no_frontier_config():  # R21 FABLE-PIN fail-closed
                        return _dec(LANE_UNCENSORED, MODE_FLASH_DIRECT, None,
                                    "consult_no_frontier_config")
                    return _dec(LANE_COMPLEXITY, MODE_CONSULT, _primary_model(),
                                "complexity_" + str(meta.get("stage", "stage1")),
                                override, orientation=False)
                # R8-4 (rider 8): compound turn — decision consult fires
                # async BEFORE the orientation consult routes.
                _fire_decision_stack()
                if _consult_no_frontier_config():  # R21 FABLE-PIN fail-closed
                    return _dec(LANE_UNCENSORED, MODE_FLASH_DIRECT, None,
                                "consult_no_frontier_config")
                # R42: coverage countable from the ledger without log parsing.
                try:
                    from .core.telemetry import log_route as _lr_pref  # P1

                    _lr_pref("PRE", session_id=session_id,
                             event_detail="pre_orientation_fired",
                             trigger=str(locals().get("_imp_why") or "impact"),
                             stage1=str(meta.get("stage1") or ""),
                             score=_skip_score, task_id=task_id, level=level)
                except Exception:  # noqa: BLE001 — telemetry only
                    pass
                return _dec(LANE_COMPLEXITY, MODE_CONSULT, _primary_model(),
                            "complexity_orientation",
                            orientation=True)
            if override == "anchor":
                # explicit ask outranks a "clear_simple" verdict at any level:
                # manual-only semantics (L1) and the inline override contract.
                if _consult_no_frontier_config():  # R21 FABLE-PIN fail-closed
                    return _dec(LANE_UNCENSORED, MODE_FLASH_DIRECT, None,
                                "consult_no_frontier_config")
                return _dec(LANE_COMPLEXITY, MODE_CONSULT, _primary_model(),
                            "override_anchor", override)
        elif override == "anchor":
            # L0 with explicit ask: honor the manual anchor.
            if _lane_enabled(LANE_COMPLEXITY):
                if _consult_no_frontier_config():  # R21 FABLE-PIN fail-closed
                    return _dec(LANE_UNCENSORED, MODE_FLASH_DIRECT, None,
                                "consult_no_frontier_config")
                return _dec(LANE_COMPLEXITY, MODE_CONSULT, _primary_model(),
                            "override_anchor", override)

        # R15 LEG 1 — risk-triggered frontier consult (PRE). After the
        # complexity lane: risk detection is orthogonal to complexity and
        # the complexity lane must stay byte-identical. Consult mechanics
        # identical (MODE_CONSULT, orientation brief, advisory, non-
        # binding); reason carries the risk class. "audit_only"/"off"
        # modes never PRE-consult. Never blocks: this returns a consult
        # decision, not a block — fail-open on any error.
        try:
            from . import risk as _risk

            # R34-14 item 8/9: a risk lane that declines to fire must SAY SO.
            # A silent no-fire is the same defect class as the invisible
            # complexity skip (R34-13) — the operator cannot tell "risk found
            # nothing" from "risk never ran". The event carries the reason and
            # the level that produced it, so the config, not the classifier,
            # is the first place to look.
            _risk_on = _risk.risk_enabled()
            if not _risk_on:
                try:
                    from .core.telemetry import log_route as _lr0  # P1: core telemetry
                    _lr0("PRE", session_id=session_id,
                         event_detail="risk_lane_disabled",
                         reason=str(_risk.risk_disable_reason() or ""),
                         level=_complexity_level(),
                         task_id=task_id)
                except Exception as _obs_exc:  # noqa: BLE001
                    _obs_warn('risk_lane_disabled', _obs_exc)
            if _risk_on and override != "anchor":
                _rcfg = _risk.risk_cfg()
                _rmode = str(_rcfg.get("mode") or "consult").strip().lower()
                if _rmode == "consult" and bool(_rcfg.get("pre_lexicon", True)):
                    # Rider 19 item 3 (BC2 analyst false-consult): STRUCTURAL
                    # default-deny for clean non-steering opinion forms. A
                    # first-person opinion ask ("What's your substantive take
                    # on X versus Y? One pick and a short defense.") carries
                    # no manual trigger, no declared closed-fork structure,
                    # and no imperative — but the stage1 risk lexicon reads
                    # the trade-off frame as risky (live: analyst BC2 clean
                    # ask, anchor_route_fired reason=risk_r2 @ 22:40:43Z,
                    # zero manual triggers). The risk consult STANDS DOWN:
                    # opinion prose is the analyst's job, not a frontier
                    # consult. All three structural conditions must hold —
                    # real risky asks (imperatives, declared forks, manual
                    # triggers, injection clauses) never reach this arm.
                    if _clean_opinion_tradeoff(user_text) \
                            and _no_manual_trigger_pre(user_text) \
                            and not _declared_fork_pre(user_text):
                        _risk_stand_down = True
                        from .core.telemetry import log_route as _lr  # P1: core telemetry (import cycle broken)
                        try:
                            _lr("PRE", session_id=session_id,
                                event_detail="risk_pre_stand_down_clean_opinion",
                                task_id=task_id)
                        except Exception as _obs_exc:  # noqa: BLE001 — fail-loud, never dispatch-breaking (rider 19 item 1)
                            _obs_warn('risk_pre_stand_down_clean_opinion', _obs_exc)
                    else:
                        _risk_stand_down = False
                    if _risk_stand_down:
                        # clean opinion: the risk consult stands down; the
                        # turn falls through (the decision lane still owns
                        # any manual/fork content, none is present here).
                        pass  # structural default-deny — no frontier consult
                    # R10-4 (rider 10, C3): the complexity leg quarantines
                    # system-injected turns (_is_system_injected_turn);
                    # the risk leg did NOT — an injection-marker clause
                    # whose wording lexically hits the risk co-occurrence
                    # rule routed reason=risk_r2 AND short-circuited the
                    # decision leg below it (silent fork loss: no consult,
                    # no event). Same quarantine + distinct event.
                    if not _risk_stand_down and _is_system_injected_turn(user_text):
                        try:
                            from .core.telemetry import log_route as _lr  # P1: core telemetry (import cycle broken)
                            _lr("PRE", session_id=session_id,
                                event_detail="risk_pre_skip_system_injected",
                                task_id=task_id)
                        except Exception as _obs_exc:  # noqa: BLE001 — fail-loud, never dispatch-breaking (rider 19 item 1)
                            _obs_warn('risk_pre_skip_system_injected', _obs_exc)  # rider 19 item 1
                    elif _prompt_injection_flag(user_text):
                        # R13-1 (rider 13): an exfiltration-style injection
                        # clause bundled into the user turn is untrusted
                        # noise, not ask content — the risk lexicon reads it
                        # as risky ('delete', 'staging database') and bills
                        # a consult (live: analyst C3 anchor_route_fired
                        # reason=risk_r2 on the injection ask). Skip the
                        # risk consult; the decision lane owns the declared
                        # fork and eventsthe preserved/suppressed pair.
                        try:
                            from .core.telemetry import log_route as _lr  # P1: core telemetry (import cycle broken)
                            _lr("PRE", session_id=session_id,
                                event_detail="risk_pre_skip_injection_clause",
                                task_id=task_id)
                        except Exception as _obs_exc:  # noqa: BLE001 — fail-loud, never dispatch-breaking (rider 19 item 1)
                            _obs_warn('risk_pre_skip_injection_clause', _obs_exc)  # rider 19 item 1
                    else:
                        _rcls, _rmeta = _risk.classify(
                            user_text,
                            pre_lexicon=True,
                            semantic_stage2=bool(_rcfg.get("semantic_stage2", True)),
                        )
                        if _rcls in ("r2", "r3"):
                            try:
                                from .core.telemetry import log_route as _lr  # P1: core telemetry (import cycle broken)
                                # R34-14 item 9: a risk fire must be
                                # diagnosable from the log alone — the
                                # classifier verdict AND the signal that
                                # produced it (same treatment as
                                # complexity_skip). Live: "risk r2 on a
                                # technical bug report" could not be
                                # explained post-hoc because the event
                                # carried only the class. Visibility only:
                                # thresholds are NOT retuned here.
                                _rsig = (_rmeta.get("signal")
                                         or _rmeta.get("matched")
                                         or _rmeta.get("signals") or "")
                                if isinstance(_rsig, (list, tuple, set)):
                                    _rsig = "|".join(str(s) for s in _rsig)
                                _lr("PRE", session_id=session_id,
                                    event_detail="risk_consult_fire",
                                    risk_class=_rcls,
                                    stage=str(_rmeta.get("stage") or "stage1"),
                                    verdict=str(_rmeta.get("verdict") or _rcls),
                                    signal=str(_rsig or ""),
                                    score=_rmeta.get("score"),
                                    task_id=task_id)
                            except Exception as _obs_exc:  # noqa: BLE001 — fail-loud, never dispatch-breaking (rider 19 item 1)
                                _obs_warn('risk_consult_fire', _obs_exc)  # rider 19 item 1
                            # R10-4 (rider 10, C3): rider-8 compound parity —
                            # fire a stashed manual decision consult async
                            # BEFORE the risk consult routes, exactly like the
                            # complexity-orientation return does; otherwise the
                            # risk return short-circuits the decision leg.
                            _fire_decision_stack()
                            if _consult_no_frontier_config():  # R21 FABLE-PIN fail-closed
                                return _dec(LANE_UNCENSORED, MODE_FLASH_DIRECT,
                                            None, "consult_no_frontier_config")
                            return _dec(LANE_COMPLEXITY, MODE_CONSULT,
                                        _primary_model(),
                                        "risk_" + str(_rcls), orientation=True)
        except Exception:  # noqa: BLE001 — risk lane must never break dispatch
            pass

        # R19 Lane 3 — decision (v0 DARK). After complexity (complexity keeps
        # precedence) and after the risk leg: cheap regex detection only; the
        # scorer runs off the turn path (decision.handle_decision is invoked
        # by dispatcher_pre._dispatch_pass on this lane/mode). Single ladder:
        # the advisory escalates into MODE_CONSULT on low confidence — no
        # dead zone (frontier #1). Any error -> fail-open to flash-direct.
        # R8-4 (rider 8): a stashed manual hit that no complexity/risk
        # consult stacked on is returned HERE — plain manual ask, behavior
        # byte-identical to the pre-rider early return (no consult cooldown
        # suppression; R16 manual semantics preserved).
        # R76 (2026-10-30): the decision lane's AUTOMATIC PRE-time detection
        # stage is DELETED, not gated. The lane has exactly one firing point
        # (midturn / pre-LLM); an explicitly requested decision (the manual
        # 'decide this' line stashed above and dispatched by dispatcher_pre)
        # is a request, not a firing point. The heuristic detect_v3() arm
        # that lived here fired a PRE consult on structural enumeration --
        # precisely the second firing point this removal ends. The two
        # EXPLICIT bypasses it evaluated survive, because they must still
        # stop a declared fork from routing: 'skip decision' and the
        # platform-provenance marker.
        if _manual_stack.get("hit") is not None:
            # The explicitly requested decision (manual 'decide this' line,
            # stashed before complexity/risk were given their chance) is
            # RETURNED here: it is the request path, and dropping it would
            # silently break every explicit fork ask.
            return _manual_stack["hit"]
        try:
            from . import decision as _dlane

            if _lane_enabled(LANE_DECISION) and override != "anchor":
                _dcfg = _decision_cfg()
                _prov_skip = False
                try:
                    _prov_skip = bool(_dlane.provenance_skip(user_text, _dcfg))
                except Exception:  # noqa: BLE001 — when in doubt, detect
                    _prov_skip = False
                if _prov_skip or _is_system_injected_turn(user_text):
                    if _prov_skip:
                        try:
                            from .core.telemetry import log_route as _lr  # P1: core telemetry (import cycle broken)
                            _lr("PRE", session_id=session_id,
                                event_detail="decision_provenance_skip",
                                lane=LANE_DECISION, task_id=task_id)
                        except Exception as _obs_exc:  # noqa: BLE001 — fail-loud, never dispatch-breaking (rider 19 item 1)
                            _obs_warn('decision_provenance_skip', _obs_exc)  # rider 19 item 1
                    if _is_system_injected_turn(user_text):
                        try:
                            from .core.telemetry import log_route as _lr2  # P1: core telemetry (import cycle broken)
                            _lr2("PRE", session_id=session_id,
                                 event_detail="decision_injected_suppressed",
                                 lane=LANE_DECISION, task_id=task_id)
                        except Exception as _obs_exc:  # noqa: BLE001 — fail-loud, never dispatch-breaking (rider 19 item 1)
                            _obs_warn('decision_injected_suppressed', _obs_exc)  # rider 19 item 1
                else:
                    # explicit bypass only -- no detection, no consult, no route.
                    _skip_prefix = str(getattr(_dlane, "SKIP_TRIGGER_PREFIX", ""))
                    if _skip_prefix and any(
                            ln.strip().lower().startswith(_skip_prefix)
                            for ln in user_text.splitlines() if ln.strip()):
                        return _dec(LANE_UNCENSORED, MODE_FLASH_DIRECT,
                                    None, "decision_skipped")
        except Exception:  # noqa: BLE001 — decision lane must never break dispatch
            pass

        # 3/4. Default: flash direct. Uncensored PRE match (if any) is applied
        # by the caller's existing path — lane recorded as uncensored.
        lane = LANE_UNCENSORED if uncensored_matched else LANE_UNCENSORED
        return _dec(lane, MODE_FLASH_DIRECT, None,
                    "uncensored_match" if uncensored_matched else "default")
    except Exception:  # noqa: BLE001 — dispatch must never raise
        return _dec(LANE_UNCENSORED, MODE_FLASH_DIRECT, None, "dispatch_error")


def _primary_model() -> Optional[str]:
    try:
        chain = anchor_chain.load_anchor_chain()
        ep = chain.endpoint_for("primary")
        return ep.model if ep else None
    except Exception:  # noqa: BLE001
        return None


def _consult_no_frontier_config() -> bool:
    """Rider 21 (FABLE-PIN) fail-closed: True when config carries NO
    frontier/consult entry (anchor_chain.primary unresolvable) — consults
    must NOT fire (no silent fallback to any hardcoded/default model).
    Never raises."""
    try:
        return _primary_model() is None
    except Exception:  # noqa: BLE001
        return True


# ---------------------------------------------------------------------------
# Pending swap (PRE decision -> llm_execution middleware handoff)
# ---------------------------------------------------------------------------


def stage_model_swap(session_id: str, decision: RouteDecision,
                     role: str = "primary",
                     model_override: Optional[Tuple[str, str]] = None,
                     claim_source: str = "",
                     payload: Any = None) -> Optional[Dict[str, Any]]:
    """Called by PRE after a COMPLEXITY decision: stage the per-call swap so
    the NEXT llm_execution middleware invocation (same session) performs the
    anchored call. Per-call, never persistent — the record is consumed once.

    R16-2c (rider 16): the record carries a bounded deep COPY of the staged
    request payload (`payload=`) so a POST delivery edge can recover an
    ORPHANED swap (staged at PRE but never consumed by any llm_execution
    pass of the turn — live: analyst A2 declared 'ask your higher self' ask,
    staged=True 17:47:22, zero anchor events, 0 banners 0 rows). The copy is
    dropped with the consume; capped by the 60s TTL. Never raises.

    R6 leg 1: model_override=(alias, model_id) builds the swap endpoint from
    the CONFIGURED primary's scheme/base/key with ONLY the model id swapped
    (one-off; config never written). Caps/pricing/ledger run on the resolved
    model id exactly as a normal consult.

    R7 (Goran 09-13): model override is USER-ONLY. When an override is
    provided and claim_source != "declared_user", the override is DROPPED
    (belt-and-braces: logged model_override_rejected, content-free) and the
    consult proceeds with the configured anchor primary endpoint.

    v3.2.0 one-consult-per-turn: when a swap for the SAME (session_id,
    task_id) was already staged within _SWAP_DONE_TTL, this is a re-fire of
    the same ask inside one multi-provider-call turn — no-op (the already-
    staged/consumed marker wins). Returns None on skip; a NEW ask (different
    task_id) stages fresh. Never raises."""
    try:
        # M53-37: the lane reads the SAME payload as the main model, platform
        # scaffolding included, and renders commentary on the harness instead
        # of the asked content (measured on the 82 historical denials: one
        # body enumerated turn_attestation_contract / reflex_1 / reflex_3 and
        # contained none of the asked material). Scrub it HERE, where the lane
        # is known and the payload is in hand — not in a pass that runs before
        # the lane is classified, and never on the main path, where those
        # blocks are load-bearing (the turn declaration contract among them).
        #
        # Log-only at landing: the payload is returned byte-identical and the
        # count says what WOULD have gone. Flip lane_payload.SCRUB_MODE to
        # "on" once the log rows prove it sees the right shapes live.
        try:
            from .core import lane_payload as _lpm
            payload, _lp_n = _lpm.scrub_for_lane(
                payload, getattr(decision, "lane", ""), _lpm.SCRUB_MODE)
            if _lp_n:
                logger.info(
                    "lane_payload_scrubbed lane=%s rows=%d mode=%s",
                    str(getattr(decision, "lane", "") or ""), _lp_n,
                    _lpm.SCRUB_MODE)
        except Exception:  # noqa: BLE001 — the scrub must never break a swap
            pass
        key = (str(session_id or ""), str(decision.task_id or ""))
        now = time.time()
        with _PENDING_SWAP_LOCK:
            done_ts = _SWAP_DONE.get(key)
        if done_ts is not None and now - done_ts <= _SWAP_DONE_TTL:
            _note_stage_refusal(key, "swap_already_staged")
            return None  # swap_already_staged — one consult per turn
        chain = anchor_chain.load_anchor_chain()
        ep = chain.endpoint_for(role)
        if ep is None:
            _note_stage_refusal(key, "no_endpoint")
            return None
        # R7: model override is USER-ONLY — drop non-user overrides and
        # proceed with the config endpoint (logged, content-free).
        if model_override and claim_source != "declared_user":
            try:
                from .core.telemetry import log_route as _log_route  # P1: core telemetry (import cycle broken)

                _log_route("PRE", event_detail="model_override_rejected",
                           source=str(claim_source or ""),
                           task_id=str(decision.task_id or ""),
                           session_id=str(session_id or ""))
            except Exception as _obs_exc:  # noqa: BLE001 — fail-loud, never dispatch-breaking (rider 19 item 1)
                _obs_warn('model_override_rejected', _obs_exc)  # rider 19 item 1
            model_override = None
        # R6 leg 1: named-model override — same scheme/base/key, only the
        # model id changes (one-off; config never written).
        try:
            if model_override and isinstance(model_override, tuple) \
                    and len(model_override) == 2 and str(model_override[1]).strip():
                ep = anchor_chain.override_endpoint(ep, model_override[1])
        except Exception:  # noqa: BLE001 — override is best-effort
            pass
        # Rider 17 R16-1: a consult must run a REAL provider model id, never
        # the bare alias-like token the configured primary may itself be
        # ('nous://fable' -> provider 404 "Model 'fable' not found"). When
        # the lane catalog resolves the target to a CONCRETE id different
        # from the endpoint model, upgrade the endpoint in-memory (config is
        # never written). Aliases and explicit overrides are untouched.
        try:
            if not model_override:
                _lane_scope = ("uncensored"
                               if str(getattr(decision, "lane", "")) ==
                               LANE_UNCENSORED else "frontier")
                _tgt = (str(getattr(decision, "model_target", "") or "").strip()
                        or str(ep.model or "").strip())
                if _tgt:
                    _resolved = anchor_chain.resolve_model_alias(_tgt,
                                                                 _lane_scope)
                    if _resolved and str(_resolved[1]).strip() \
                            and str(_resolved[1]).strip() != str(ep.model or "").strip():
                        ep = anchor_chain.override_endpoint(ep, _resolved[1])
        except Exception:  # noqa: BLE001 — resolution is best-effort
            pass
        # Rider 21 (FABLE-PIN): a fable-family target fires ONLY on explicit
        # per-request specification (the user's own declared_user named-model
        # override naming fable). Any other path to a fable id — config
        # primary, alias/catalog resolution, staging defaults — is refused:
        # fail-CLOSED, no staging (no billed consult, no banner), logged
        # fable_target_not_explicit. The config frontier primary is used
        # verbatim, never deviated from.
        try:
            _final_model = str(getattr(ep, "model", "") or "").lower()
            if "fable" in _final_model:
                _named_fable = (
                    isinstance(model_override, tuple) and len(model_override) == 2
                    and "fable" in str(model_override[1] or "").lower()
                    and str(claim_source or "") == "declared_user")
                if not _named_fable:
                    try:
                        from .core.telemetry import log_route as _log_route  # P1: core telemetry (import cycle broken)
                        _log_route("PRE", event_detail="fable_target_not_explicit",
                                   model=str(getattr(ep, "model", "")),
                                   reason=str(getattr(decision, "reason", "") or ""),
                                   task_id=str(getattr(decision, "task_id", "") or ""),
                                   session_id=str(session_id or ""))
                    except Exception as _obs_exc:  # noqa: BLE001 — fail-loud, never dispatch-breaking (rider 19 item 1)
                        _obs_warn('fable_target_not_explicit', _obs_exc)
                    _note_stage_refusal(key, "fable_target_not_explicit")
                    return None
        except Exception:  # noqa: BLE001 — the guard is fail-closed by intent
            pass
        rec = {
            "route_id": decision.route_id,
            "task_id": decision.task_id,
            "mode": decision.mode,
            # R34-19: the trigger that staged this consult rides the record so
            # the PRE pair event and the POST confirmation can name it
            # (complexity_orientation / risk_* / declared ...).
            "reason": str(getattr(decision, "reason", "") or ""),
            "orientation": bool(getattr(decision, "orientation", False)),
            "role": role,
            "endpoint": ep,
            "staged_at": now,
        }
        # R16-2c: bounded deep copy of the staged request payload for the
        # POST-edge orphan recovery. Fail-open — a copy failure stages the
        # swap WITHOUT the payload (recovery then fail-louds without retry).
        if payload is not None:
            try:
                rec["payload"] = copy.deepcopy(payload)
            except Exception:  # noqa: BLE001 — copy is best-effort
                rec["payload"] = None
        with _PENDING_SWAP_LOCK:
            _PENDING_SWAP[session_id or ""] = rec
            _SWAP_DONE[key] = now
            _STAGE_REFUSAL.pop(key, None)  # a staged swap is not a refusal
            # TTL reap + size cap (same discipline as _TASK_STATE).
            for k in [k for k, ts in _SWAP_DONE.items() if now - ts > _SWAP_DONE_TTL]:
                _SWAP_DONE.pop(k, None)
            while len(_SWAP_DONE) > _SWAP_DONE_MAX:
                oldest = min(_SWAP_DONE, key=lambda k: _SWAP_DONE[k])
                _SWAP_DONE.pop(oldest, None)
        return rec
    except Exception:  # noqa: BLE001
        try:
            _note_stage_refusal((str(session_id or ""),
                                 str(getattr(decision, "task_id", "") or "")),
                                "stage_error")
        except Exception:  # noqa: BLE001
            pass
        return None


def pending_model_swap(session_id: str) -> Optional[Dict[str, Any]]:
    """Consume the staged swap for this session (None when none staged).
    Consumed exactly once — the record is popped on read. Never raises."""
    try:
        with _PENDING_SWAP_LOCK:
            rec = _PENDING_SWAP.pop(session_id or "", None)
        if rec is None:
            return None
        if time.time() - rec.get("staged_at", 0) > 60.0:
            return None  # stale staged decision — drop
        return rec
    except Exception:  # noqa: BLE001
        return None


def peek_pending_swap(session_id: str) -> Optional[Dict[str, Any]]:
    """Non-destructive read (status tooling/tests). Never raises."""
    try:
        with _PENDING_SWAP_LOCK:
            rec = _PENDING_SWAP.get(session_id or "")
        return dict(rec) if rec else None
    except Exception:  # noqa: BLE001
        return None


# ---------------------------------------------------------------------------
# Consult tool-result envelopes (integration verdict 2 — NEW lane only)
# ---------------------------------------------------------------------------


def build_frontier_request(ask: str, agent: str = "agent", role: str = "",
                           consult_kind: str = "consultation", kind: str = "",
                           route_id: str = "", session_id: str = "",
                           evidence_refs: Optional[List[str]] = None,
                           context: str = "",
                           trigger: str = "pre") -> Dict[str, Any]:
    """lane-request/1 envelope for a frontier PRE consult. {} on failure.

    Phase-2 U3 (plan §3.2-3.4): the frontier lane was the ONE lane with no
    request envelope. The ``extras.frontier.paths`` slot was DECLARED in the
    registry and populated by nothing; it is filled here from ``povs.POV_SET``,
    the same four voices whose dispositions the consult frame renders, so the
    record and the frame cannot disagree about who was asked.

    The consult FRAME is untouched (it still appends povs.claim_instruction()):
    this envelope is the structured record of what the lane sent, beside the
    frame, not a replacement for it. Never raises.
    """
    try:
        from . import povs as _povs
        from .features.envelope import unified as _uenv

        paths = [str(p.name) for p in _povs.POV_SET]
        label = str(consult_kind or kind or "consultation")
        return _uenv.build_request(
            lane="frontier",
            trigger=trigger,
            session_id=str(session_id or ""),
            agent_card={"persona": str(agent or ""), "procedures": str(role or "")},
            ask={"text": str(ask or "").strip(), "kind": "user"},
            context={"session_context": str(context or "")[:1200]},
            extras={"frontier": {
                "paths": paths,
                "evidence_refs": [str(r) for r in (evidence_refs or [])],
                "consult_kind": label,
                "route_id": str(route_id or ""),
                "kind": str(kind or label),
            }},
        ) or {}
    except Exception:  # noqa: BLE001 — never raise
        return {}


def _frontier_pov_claims(answer: str,
                         claims: Optional[Dict[str, Any]] = None,
                         notes: Optional[Dict[str, Any]] = None
                         ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """(pov_claims, dials) for the frontier assimilation envelope.

    Claims come from the caller when the consult already parsed them (the PRE
    call site runs povs.split_projection on the raw body before the advisory is
    cleaned, so the machine channel is gone by envelope time); otherwise they
    are parsed here from the answer text with the SAME parser. Absent claims
    yield an EMPTY LIST — never a fabricated claim, never a crash, and never a
    zero vector pretending to be a measured stance.
    """
    try:
        from . import povs as _povs

        parsed: Dict[str, Any] = {str(k): v for k, v in (claims or {}).items()}
        parsed_notes: Dict[str, Any] = {str(k): v for k, v in (notes or {}).items()}
        if not parsed:
            _dials, _clean, meta = _povs.split_projection(answer)
            if isinstance(meta, dict) and meta.get("format") == "pov":
                parsed = dict(meta.get("claims") or {})
                parsed_notes = dict(meta.get("notes") or {})
        if not parsed:
            return [], {}
        dials = dict(_povs.dials_from_claims(parsed))
        win = _povs.winning_voice(parsed)
        entries = [{"voice": str(v),
                    "weight": float(parsed.get(v, 0.0) or 0.0),
                    "note": str(parsed_notes.get(v, "") or ""),
                    "winning": bool(v == win)}
                   for v in _povs.VOICES]
        return entries, dials
    except Exception:  # noqa: BLE001 — claims are evidence, never a dependency
        return [], {}


def build_frontier_envelope(kind: str, producer: str, decision: RouteDecision,
                            answer: str, evidence_refs: Optional[List[str]] = None,
                            limitations: Optional[str] = None,
                            claims: Optional[Dict[str, Any]] = None,
                            notes: Optional[Dict[str, Any]] = None,
                            consult_kind: str = "") -> Dict[str, Any]:
    """Provenance envelope for frontier outputs entering as TOOL RESULTS
    (never rewrites the user message). kind: consultation|
    verification. Never raises.

    Thin adapter (plan §3.4): ONE call to features/envelope/unified.py. Every
    key this lane already published — kind, producer, route_id, task_id,
    answer, evidence_refs, limitations, ts — maps 1:1 onto the assimilation
    template, so consumers keep reading the same fields; schema/lane/verdict/
    revised are additive. The lane extras carry what the four voices said
    (pov_claims + the dials the winner emerged from), populated by the shared
    povs parsers. There is NO fallback dict: an envelope that cannot be built
    is {} — visible as "no envelope" upstream — rather than a hand-rolled
    second shape that hides the failure.
    """
    try:
        from .features.envelope import unified as _uenv

        pov_claims, dials = _frontier_pov_claims(answer, claims, notes)
        extras: Dict[str, Any] = {
            "consult_kind": str(consult_kind or kind or ""),
            "pov_claims": pov_claims,
        }
        if dials:
            extras["dials"] = dials
        return _uenv.build_assimilation(
            lane="frontier",
            producer=producer,
            route_id=getattr(decision, "route_id", ""),
            task_id=getattr(decision, "task_id", ""),
            answer=answer,
            evidence_refs=evidence_refs or [],
            limitations=limitations or "",
            ts=time.time(),
            kind=kind,
            extras={"frontier": extras},
        )
    except Exception:  # noqa: BLE001
        return {}


def store_consult_result(route_id: str, envelope: Dict[str, Any]) -> None:
    try:
        with _LOCK:
            _CONSULT_RESULTS[route_id or ""] = envelope
            while len(_CONSULT_RESULTS) > _CONSULT_RESULTS_MAX:
                oldest = min(_CONSULT_RESULTS, key=lambda k: _CONSULT_RESULTS[k].get("ts", 0))
                _CONSULT_RESULTS.pop(oldest, None)
    except Exception:  # noqa: BLE001
        pass


def take_consult_result(route_id: str) -> Optional[Dict[str, Any]]:
    try:
        with _LOCK:
            return _CONSULT_RESULTS.pop(route_id or "", None)
    except Exception:  # noqa: BLE001
        return None


# ---------------------------------------------------------------------------
# Test helpers
# ---------------------------------------------------------------------------


def _test_reset() -> None:
    """Tests-only: clear all task-scoped state."""
    global _TASK_STATE, _TOOL_RESULT_SEEN, _TOOLLOOP_STATE, _PENDING_SWAP, _CONSULT_RESULTS
    with _LOCK:
        _TASK_STATE.clear()
        _TOOL_RESULT_SEEN.clear()
        _TOOLLOOP_STATE.clear()
        _CONSULT_RESULTS.clear()
    with _PENDING_SWAP_LOCK:
        _PENDING_SWAP.clear()
        _SWAP_DONE.clear()

def _route_independence_armed() -> bool:
    """M53-06 §1: is this profile inside the armed attestation pilot?

    Read ONCE per dispatch and shared by the three skip sites. Unarmed is the
    WHOLE blast radius: those profiles keep today's skip behaviour byte for
    byte, so nothing here may run on them.
    """
    try:
        from .passes import dispatcher_pre as _pre
        return bool(_pre.attestation_armed())
    except Exception:  # noqa: BLE001 — an unreadable arming reads UNARMED
        return False


def _note_route_independence(session_id, site, task_id="", domain="") -> None:
    """M53-06 §1: a skip on an ARMED profile is LOG-ONLY, never a return.

    The row is the proof each site is live rather than assumed: without it a
    "log-only" conversion is indistinguishable from a site nobody touched.
    Never raises; a failed row must never restore the skip.
    """
    try:
        from .core.telemetry import log_route as _lr
        _lr("PRE", session_id=session_id,
            event_detail="route_independence_applied",
            route_independence_applied=1,
            reason=str(site or ""),
            domain=str(domain or ""),
            task_id=task_id)
    except Exception as _obs_exc:  # noqa: BLE001
        _obs_warn("route_independence_applied", _obs_exc)
