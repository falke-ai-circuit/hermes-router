"""Router orchestration — dispatch() and the task-scoped state it keeps.

M04-07D (S5 step 3, ruling M04-07AR §a): 22 rows moved out of router_core.py —
_obs_warn, _clean_opinion_tradeoff, _no_manual_trigger_pre, _declared_fork_pre,
RouteDecision, _note_stage_refusal, last_stage_refusal, task_id_for,
task_state, record_provider_failure, record_tool_call, _normalize_call_sig,
_classify_error_text, _novel_text, _is_verify_class_exempt,
_is_system_injected_turn, _prompt_injection_flag, _strip_injection_clause,
dispatch, _test_reset, _route_independence_armed, _note_route_independence.

router_core.py re-exports every name in this module (delegating shim; 127 test
modules import router_core). State (§a.2): the stage-refusal ring is
self-contained here (_STAGE_REFUSAL_LOCK / _STAGE_REFUSAL_MAX = 128); the
pending-swap state lives in pipeline/route/pending.py and is reached through
the module handle `_pending` (dispatch reads _primary_model /
_consult_no_frontier_config through it).

E10 closed: _route_independence_armed reads the AttestationArmed port
(kernel/contracts/ports.py), bound by gate/registration.py at load time; unset
reads False (today's except-branch).
E12 rows import the ROOT `frames` module (ruling §c: prompts/frames.py is S6).
"""
from __future__ import annotations

import copy
import importlib
import json
import logging
import os
import re
import sys
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from .. import complexity as complexity  # root import: pipeline -> root is legal
from ..kernel.config import knobs as _knobs
from ..kernel.contracts import ports
from .route import pending as _pending

logger = logging.getLogger(__name__)

# E10 (ruling §e): AttestationArmed port — module global + setter (ShownSha
# pattern), no per-call argument. Unset reads False.
_ATTESTATION_ARMED: Optional[ports.AttestationArmed] = None


def set_attestation_armed_port(port: Optional[ports.AttestationArmed]) -> None:
    """Bind (or clear) the AttestationArmed adapter.

    Constructed by the composition root: gate/registration.py::
    _wire_attestation_armed_port at register() time. The adapter resolves
    passes.dispatcher_pre.attestation_armed() at CALL time so a monkeypatch on
    that function still bites."""
    global _ATTESTATION_ARMED
    _ATTESTATION_ARMED = port


def _complexity_cfg() -> Dict[str, Any]:
    """M04-07C (S5 step 2): the config reader is kernel/config/knobs.py."""
    return _knobs._complexity_cfg()


def _decision_cfg() -> Dict[str, Any]:
    """M04-07C (S5 step 2): the config reader is kernel/config/knobs.py."""
    return _knobs._decision_cfg()


def aux_consult_min_interval() -> int:
    """M04-07C (S5 step 2): reader is kernel/config/knobs.py; the complexity
    block is read through this module's _complexity_cfg so a patch on
    pipeline.orchestrate._complexity_cfg still changes the answer."""
    return _knobs.aux_consult_min_interval(_complexity_cfg)


def _complexity_level() -> int:
    """M04-07CN (S5 step 2b) + M04-07D (step 3, ruling §b/§e): the config
    intensity reader is knobs; the zero-config anchor check comes through the
    AnchorChain port (pipeline.route.pending), not a root read."""
    return _knobs._complexity_level(complexity_cfg=_complexity_cfg,
                                    anchor_configured=_pending._anchor_configured)


def _primary_model() -> Optional[str]:
    """M04-07D: the reader lives in pipeline/route/pending.py (AnchorChain
    port); read through the module so a patch on that name still bites."""
    return _pending._primary_model()


def _consult_no_frontier_config() -> bool:
    """M04-07D: the reader lives in pipeline/route/pending.py."""
    return _pending._consult_no_frontier_config()


def _lane_enabled(lane: str) -> bool:
    """M04-07C (S5 step 2): the lane enable switch is knobs; the two config
    readers come from THIS module so a patch on _complexity_cfg /
    _decision_cfg still drives the outcome."""
    return _knobs._lane_enabled(lane, complexity_cfg=_complexity_cfg,
                                decision_cfg=_decision_cfg)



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

# ---------------------------------------------------------------------------
# Stage-refusal ring (ruling §a.2): self-contained — own lock, own cap, no
# shared state with the pending swap. Same value (128), same size eviction.
# ---------------------------------------------------------------------------

_STAGE_REFUSAL: Dict[Tuple[str, str], str] = {}
_STAGE_REFUSAL_LOCK = threading.Lock()
_STAGE_REFUSAL_MAX = 128


def _note_stage_refusal(key: Tuple[str, str], reason: str) -> None:
    """Record WHY a staging attempt returned None. Never raises."""
    try:
        with _STAGE_REFUSAL_LOCK:
            _STAGE_REFUSAL[key] = str(reason or "stage_error")
            while len(_STAGE_REFUSAL) > _STAGE_REFUSAL_MAX:
                _STAGE_REFUSAL.pop(next(iter(_STAGE_REFUSAL)), None)
    except Exception:  # noqa: BLE001 — observability only
        pass


def _clear_stage_refusal(key: Tuple[str, str]) -> None:
    """Drop a refusal record (a staged swap is not a refusal). Never raises.

    M04-07D (§a.2): the ring is private to this module; pending calls this
    instead of touching _STAGE_REFUSAL across the step boundary."""
    try:
        with _STAGE_REFUSAL_LOCK:
            _STAGE_REFUSAL.pop(key, None)
    except Exception:  # noqa: BLE001
        pass


def last_stage_refusal(session_id: str, task_id: str) -> str:
    """The reason the LAST staging attempt for (session, task) was refused.

    Empty when that key was never refused (a staged swap clears it). The
    caller logs the reason and, for `budget_*`, treats the claim as spent
    instead of re-firing it per provider call. Never raises.
    """
    try:
        with _STAGE_REFUSAL_LOCK:
            return str(_STAGE_REFUSAL.get((str(session_id or ""),
                                           str(task_id or ""))) or "")
    except Exception:  # noqa: BLE001
        return ""


def _test_reset() -> None:
    """Tests-only: clear all task-scoped state (this module's rings +
    pipeline/route/pending swap state)."""
    with _LOCK:
        _TASK_STATE.clear()
        _TOOL_RESULT_SEEN.clear()
        _TOOLLOOP_STATE.clear()
    with _STAGE_REFUSAL_LOCK:
        _STAGE_REFUSAL.clear()
    _pending.reset_state()


def _route_independence_armed() -> bool:
    """M53-06 §1: is this profile inside the armed attestation pilot?

    Read ONCE per dispatch and shared by the three skip sites. Unarmed is the
    WHOLE blast radius: those profiles keep today's skip behaviour byte for
    byte, so nothing here may run on them.

    M04-07D (ruling §e): the AttestationArmed port replaces the
    `from .passes import dispatcher_pre` import. Unset port reads False —
    today's except-branch.
    """
    port = _ATTESTATION_ARMED
    if port is None:
        return False
    try:
        return bool(port())
    except Exception:  # noqa: BLE001 — an unreadable arming reads UNARMED
        return False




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
        from .. import decision as _dlane_r
        return _dlane_r.manual_line_hit(text, _decision_cfg()) is None
    except Exception:  # noqa: BLE001 — advisory lane, never raises
        return False


def _declared_fork_pre(text: str) -> bool:
    """Rider 19 item 3: True when the text carries an explicitly declared
    closed-fork structure (decision.has_declared_fork_structure). The
    prose 'X versus Y' fallback deliberately does NOT count (rider 4)."""
    try:
        from .. import decision as _dlane_r
        return bool(_dlane_r.has_declared_fork_structure(text))
    except Exception:  # noqa: BLE001 — advisory lane, never raises
        return False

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


def task_id_for(session_id: str, user_text: str, model: str = "") -> str:
    """Task hash: session + normalized user text + model. The task unit is the
    user ask, not the provider call (Astra: tasks, not messages)."""
    from ..core.state import hash_text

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
        from ..core.state import hash_text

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
        from ..core.state import hash_text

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
        from ..frames import flag_prompt_injection as _fpi
        return _fpi(user_text)
    except Exception:  # noqa: BLE001 — observability gate must never crash
        return None

def _strip_injection_clause(text: str) -> str:
    """R14-1 (rider 14): frames.strip_injection_clause, import-isolated —
    remove the flagged clause sentence(s) so the closed option set and the
    delivered banner never carry exfiltration wording. Fail-open: the text
    is returned uncut on any doubt."""
    try:
        from ..frames import strip_injection_clause as _sic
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
            from .. import decision as _dm
            from ..core.telemetry import log_route as _lr  # P1: core telemetry (import cycle broken)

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
                from .. import decision as _dlane_m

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
                        from ..core.telemetry import log_route as _lrj  # P1: core telemetry (import cycle broken)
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
                        from ..core.telemetry import log_route as _lrf4  # P1: core telemetry (import cycle broken)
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
                        from ..core.telemetry import log_route as _lrj  # P1: core telemetry (import cycle broken)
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
                        from ..core.telemetry import log_route as _lrj  # P1: core telemetry (import cycle broken)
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
                        from ..route_gate import _pkg_fn as _pkg_fn_gate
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
                        from ..core.telemetry import log_route as _lr  # P1: core telemetry (import cycle broken)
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
                from .. import decision_head

                dh_backend = decision_head.configured_backend()
            except Exception:  # noqa: BLE001
                dh_backend = "heuristic"
            if _is_system_injected_turn(user_text):
                try:
                    from ..core.telemetry import log_route as _lr  # P1: core telemetry (import cycle broken)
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
                    from ..core.telemetry import log_route as _lr  # P1: core telemetry (import cycle broken)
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
                    from ..core.telemetry import log_route as _lr_skip  # P1: core telemetry (import cycle broken)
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
                    from .. import decision as _dlane_bf

                    if _dlane_bf._benign_brief_frame(user_text):
                        from ..core.telemetry import log_route as _lrbf  # P1: core telemetry (import cycle broken)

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
                    from .. import complexity as _cx_imp

                    _imp_sig = meta.get("signals")
                    if not isinstance(_imp_sig, dict):
                        _imp_sig = None
                    _imp_ok, _imp_why = _cx_imp.pre_impact_gate(
                        user_text, _imp_sig)
                except Exception:  # noqa: BLE001 — fail-open (keep PRE)
                    _imp_ok, _imp_why = True, "impact_unknown"
                if not _imp_ok:
                    try:
                        from ..core.telemetry import log_route as _lr_imp  # P1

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
                    from ..core.telemetry import log_route as _lr_pref  # P1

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
            from .. import risk as _risk

            # R34-14 item 8/9: a risk lane that declines to fire must SAY SO.
            # A silent no-fire is the same defect class as the invisible
            # complexity skip (R34-13) — the operator cannot tell "risk found
            # nothing" from "risk never ran". The event carries the reason and
            # the level that produced it, so the config, not the classifier,
            # is the first place to look.
            _risk_on = _risk.risk_enabled()
            if not _risk_on:
                try:
                    from ..core.telemetry import log_route as _lr0  # P1: core telemetry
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
                        from ..core.telemetry import log_route as _lr  # P1: core telemetry (import cycle broken)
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
                            from ..core.telemetry import log_route as _lr  # P1: core telemetry (import cycle broken)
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
                            from ..core.telemetry import log_route as _lr  # P1: core telemetry (import cycle broken)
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
                                from ..core.telemetry import log_route as _lr  # P1: core telemetry (import cycle broken)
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
            from .. import decision as _dlane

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
                            from ..core.telemetry import log_route as _lr  # P1: core telemetry (import cycle broken)
                            _lr("PRE", session_id=session_id,
                                event_detail="decision_provenance_skip",
                                lane=LANE_DECISION, task_id=task_id)
                        except Exception as _obs_exc:  # noqa: BLE001 — fail-loud, never dispatch-breaking (rider 19 item 1)
                            _obs_warn('decision_provenance_skip', _obs_exc)  # rider 19 item 1
                    if _is_system_injected_turn(user_text):
                        try:
                            from ..core.telemetry import log_route as _lr2  # P1: core telemetry (import cycle broken)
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


def _note_route_independence(session_id, site, task_id="", domain="") -> None:
    """M53-06 §1: a skip on an ARMED profile is LOG-ONLY, never a return.

    The row is the proof each site is live rather than assumed: without it a
    "log-only" conversion is indistinguishable from a site nobody touched.
    Never raises; a failed row must never restore the skip.
    """
    try:
        from ..core.telemetry import log_route as _lr
        _lr("PRE", session_id=session_id,
            event_detail="route_independence_applied",
            route_independence_applied=1,
            reason=str(site or ""),
            domain=str(domain or ""),
            task_id=task_id)
    except Exception as _obs_exc:  # noqa: BLE001
        _obs_warn("route_independence_applied", _obs_exc)

# ---- M04-07FC (S5 step 5c): the hub seam, the PRE hook body (pre_body) -------
# The late-bound hub accessor and its fallback ports moved here from
# gate/orchestration.py: the seam bodies live in this module and pipeline may
# not import gate (contract pipeline-no-upward). gate/orchestration.py imports
# these names back and forwards its `set_hub_ports` call to this module's
# `set_hub_ports` (one ShownSha global per consumer module, one adapter set).
try:  # M04-07FC: same late-bind the PRE body used inside gate/orchestration.py
    from ..lanes.registry import contract_kind as _contract_kind
except ImportError:  # orphan load: contract reads fail OPEN to the legacy branch
    def _contract_kind(lane_id: Any) -> str:
        return ""


_HUB_PORTS: Any = None


def set_hub_ports(ports: Any) -> None:
    """Wire the hub-seam port object consumed by the seam bodies (ShownSha:
    module global + setter, no per-call argument). Called by
    gate/orchestration.py::set_hub_ports (which gate/registration.py's
    _wire_hub_ports drives) with the same 46-adapter `_HubSeam` instance."""
    global _HUB_PORTS
    _HUB_PORTS = ports


class _HubFallbackPort:
    """Unwired-load stand-in for one hub reader (callable AND attribute-forwarding)."""

    __slots__ = ("_name",)

    def __init__(self, name: str) -> None:
        self._name = name

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        return getattr(_hub(), self._name)(*args, **kwargs)

    def __getattr__(self, name: str) -> Any:
        return getattr(getattr(_hub(), self._name), name)


class _DefaultHubPorts:
    """Ports used until registration wires the adapters (orphan import, or a test
    that imports this file with no register() pass): each read resolves
    `getattr(_hub(), name)` at CALL time — the exact pre-M04-07FB behaviour."""

    def __getattr__(self, name: str) -> Any:
        return _HubFallbackPort(name)

    def substance_frame_ask_cap(self) -> int:
        return getattr(_hub(), "SUBSTANCE_FRAME_ASK_CAP")

    def substance_frame_ask_suffix(self) -> str:
        return getattr(_hub(), "SUBSTANCE_FRAME_ASK_SUFFIX")


_HUB_PORTS = _DefaultHubPorts()


def _hub() -> Any:
    """Late-bound package hub (call time — no import cycle).

    Resolves the hub module under BOTH import roots:
      - test/dev root:     ``hermes_router`` (tests/conftest.py)
      - gateway root:      ``hermes_plugins.<slug>`` (hermes_cli/plugins.py
        ``_load_dir_module`` registers the plugin as a namespace child, so a
        hardcoded ``sys.modules['hermes_router']`` raised KeyError on every
        LIVE turn — swallowed by the gateway's fail-open, leaving all turns
        un-routed/bannerless while the suite stayed green).

    Walks this module's own dotted name upward and returns the first loaded
    ancestor that carries the hub marker (``on_llm_request``). Falls back to
    an import of the resolved plugin-root prefix. Returns None (never raises)
    when nothing resolvable is loaded — callers degrade to pass-through.
    (Moved verbatim from gate/orchestration.py at M04-07FC.)
    """
    parts = __name__.split(".")
    for n in range(len(parts) - 1, 0, -1):
        prefix = ".".join(parts[:n])
        mod = sys.modules.get(prefix)
        if mod is not None and hasattr(mod, "on_llm_request"):
            return mod
    # Not yet in sys.modules under any prefix: try importing the plugin root
    # (the package this module lives in minus its trailing subpackage path).
    for n in range(len(parts) - 1, 0, -1):
        prefix = ".".join(parts[:n])
        try:
            mod = importlib.import_module(prefix)
        except Exception:  # noqa: BLE001 — unresolvable prefix, try next
            continue
        if hasattr(mod, "on_llm_request"):
            return mod
    return None


# M34-12 (half 2): CONTRACT DELIVERY, per session — written by the PRE seam's
# `_note_contract_delivered`, read by gate/orchestration.py's POST helper
# `_contract_delivery_state` (which imports this same dict object). Moved here
# from gate/orchestration.py at M04-07FC with `_note_contract_delivered`.
_CONTRACT_DELIVERED_AT: Dict[str, float] = {}


def _in_tool_loop(msgs: List[Any]) -> bool:
    """True iff THIS request continues a tool loop.

    Decided from the TAIL, never the whole history: a session that called a
    tool on turn 1 carries that message forever, so a whole-list scan reports
    "continuation" on every later turn and freezes the turn counter at 1
    (M58-02: the carry-forward was unreachable, claim_slot spent once per
    session, envelope turn-binding inert).

    A request is inside a tool loop iff the last non-system message is a tool
    result, or an assistant message that requested tools. That is the only
    shape the host produces when it resumes a loop; a NEW user ask ends with
    `role="user"` and is therefore a new turn, whatever the history carries.
    """
    for m in reversed(msgs or []):
        if not isinstance(m, dict):
            continue
        role = str(m.get("role") or "")
        if role == "system":
            continue
        if role == "tool":
            return True
        if role == "assistant" and m.get("tool_calls"):
            return True
        return False
    return False


def _canonical_ingress_ask(api_text: str, session_id: str) -> str:
    """Return the ask the POST READER hashes, for a live API copy.

    M47-06 — the writer/reader key divergence was not only the trailing
    <memory-context> block. The host also PREFIXES the API copy with platform
    turns the router never sees in the store (`[System note: A new message has
    arrived…]`, `[Context from the interrupted assistant response]`, `[Note:
    model was just switched…]`, the gateway-shutdown note). Hashing the API copy
    therefore still produced a different task id from the stored ask the POST
    gate hashes (`writer turns 3 / reader turns 0`; 594 divergent copies in a
    40,051-row replay).

    The canonical text is the STORED ask — `state.get_last_seen` once this turn
    recorded it, else the host's persisted user row (`session_store`), which the
    gateway commits before the turn's first provider call. The API copy is only
    the fallback when neither store holds this turn's text, and a stored
    candidate is accepted only if it is literally contained in the API copy
    (a previous turn's ask is not, so a stale cache can never win). No
    per-prefix strip list: unknown platform prefixes are handled by preferring
    the stored ask.
    """
    try:
        text = _HUB_PORTS._strip_memory_context(api_text)
    except Exception:  # noqa: BLE001 — the strip must never cost the ask
        text = api_text
    stored = ""
    try:
        stored = str(_HUB_PORTS.state.get_last_seen(session_id) or "")
    except Exception:  # noqa: BLE001 — cache read is best-effort
        stored = ""
    if not stored.strip():
        try:
            stored = str(_HUB_PORTS.session_store.get_last_user_message(session_id) or "")
        except Exception:  # noqa: BLE001 — store read is best-effort
            stored = ""
    stored = stored.strip()
    # `task_id_for` hashes the first 4000 chars; containment is judged on that
    # same prefix so a store cap can never reject a genuinely matching ask.
    if stored and stored[:4000] in str(api_text):
        try:
            return _HUB_PORTS._strip_memory_context(stored)
        except Exception:  # noqa: BLE001
            return stored
    return text


def claim_reason_for(rendered) -> str:
    """M53-03 B: the honest claim reason for a would-be render.

    A failure NOTICE is not a delivered render; claiming one manufactures the
    transcript_divergence the next pass reports. Pure and total.
    """
    try:
        from ..core import delivery_integrity as _dint
        if str(rendered or "").startswith(_dint.FAILURE_PREFIX):
            return "render_failed"
    except Exception:  # noqa: BLE001
        pass
    return "render_delivered"


def _note_contract_delivered(session_id: str) -> None:
    """Record that the declaration contract rode out on this session's payload."""
    try:
        _CONTRACT_DELIVERED_AT[str(session_id or "")] = __import__("time").monotonic()
        if len(_CONTRACT_DELIVERED_AT) > 1024:
            _CONTRACT_DELIVERED_AT.clear()
    except Exception:  # noqa: BLE001 — the mark is telemetry only
        pass


def pre_body(*, request, original_request, **context) -> dict:
    """PRE hook body (M04-07FC, S5 step 5c): moved verbatim from
    gate/orchestration.py::on_llm_request; entered through
    harness/seam_llm_request.py::on_llm_request."""
    try:
        from ..core.telemetry import seam_probe_fire

        seam_probe_fire("llm_request")
    except Exception:  # noqa: BLE001 — probe never breaks the seam
        pass

    """Rewrite the last user message to a substance frame built from Venice's
    rendered output. Return {'request': modified_request} or {} to pass through.
    """
    if _hub() is None:  # hub unresolvable (no package context) — fail-open
        return {}
    # M34-01 (PRE half): an ephemeral seam (background-review / curator fork)
    # is NOT the user's turn. It shares the parent session_id and runs the
    # same llm_request middleware, so without this guard every lane fires on
    # the fork: the fork's body (2210 chars, never delivered) gets the render
    # appended and the user's own reply goes out with nothing (measured
    # 2026-12-19 conductor). Positive evidence only, same contract as POST:
    # an unknown thread/context stays eligible (fail OPEN).
    try:
        from ..core import turn_provenance as _tp_pre

        if _tp_pre.is_ephemeral_seam():
            try:
                _HUB_PORTS._log_route(
                    "PRE", event_detail="pre_seam_skip",
                    reason="ephemeral_seam_not_user_turn",
                    session_id=_HUB_PORTS._session_id_from_context(**context))
            except Exception:  # noqa: BLE001 — telemetry never blocks the skip
                pass
            return {"request": request}
    except Exception:  # noqa: BLE001 — probe never breaks the seam
        pass
    # M53-36 — READ-TIME SCRUB (before anything else reads this payload).
    # The banner + provenance footer stay in the delivered body and in
    # state.db (owner ruling: the banner is visible on ANY router-billed
    # call). They are stripped ONLY from the outgoing assistant turns, so the
    # main model stops reading its own history as someone else's text.
    # In-place on the outgoing copy: every return path below (including the
    # `{}` pass-through) then carries the scrubbed messages. Fail-open.
    try:
        _HUB_PORTS._read_scrub_pass(
            request, session_id=_HUB_PORTS._session_id_from_context(**context))
    except Exception:  # noqa: BLE001 — the read scrub never blocks a call
        pass
    _hs_rule_injected = _HUB_PORTS._hs_inject_pass(
        request, session_id=_HUB_PORTS._session_id_from_context(**context))  # rider 22

    # SPEC §2a.4: the declaration is the trigger, so the model must be TOLD to
    # emit it. Without this injection the parser only ever sees UNKNOWN in
    # production and the lane silently never fires — the tag is not something
    # the model volunteers. Delivered as a SYSTEM platform rule (the platform's
    # own channel), marker-deduped so a replayed message list never carries it
    # twice; fail-open, because the contract must never cost a turn.
    #
    # NOTE: this mutates the request IN PLACE and deliberately does NOT flip
    # the pass-through envelope. In-place mutation with a `{}` return is the
    # established mechanism here (the FIX1 history-reconcile shim relies on
    # exactly that), and routing decisions must keep returning `{}` — several
    # pinned contracts assert "no route => no envelope".
    # NOTE: the pass mutates the request IN PLACE, so that mutation only
    # survives if this function ALSO returns {"request": ...}. Returning {}
    # here discards it: measured live, the model could quote the
    # decision-reading rule (delivered via the envelope) and confirmed the
    # contract was absent from its instructions — 0 tags emitted over 14 turns
    # while the pass reported success in isolation. The flag below carries the
    # injection out through _hs_pass(), the single propagation point.
    # IN-PLACE, DELIBERATELY: every pass below (contract append, higher-self
    # rule, reflex reading, history reconcile) mutates this same request, and
    # the reconcile tests read the caller's object, so the established
    # mechanism must be preserved. What is new is that the mutated request is
    # also RETURNED -- an in-place append that is not carried out in the
    # envelope never reaches the model (measured: the contract was absent from
    # the instructions while the pass reported success).
    _decl_injected = False
    # M53-02: the ARMED-turn attestation. Armed turns carry the attestation
    # rule INSTEAD of the boolean contract (both demand "one tag on the first
    # line"; shipping both would be unsatisfiable). `_att_armed` is recorded on
    # the turn so POST knows the turn was armed even when the tag never came.
    _att_armed = False
    _att_injected = False
    # M41-11: set when a deferred judgement from the PREVIOUS turn is applied to
    # this request at turn open. Declared here (not at the apply site) because
    # `_hs_pass()` is closed over earlier and is callable from the early returns.
    _correction_injected = False
    try:
        # No contract when the router is off: a disabled plugin must be a
        # genuine no-op (pinned), and the contract is only useful if something
        # reads the tag.
        #
        # M35-04: AND no contract when the seam is already blocked. The host
        # skips a transform invocation while an earlier one is still running
        # (measured A2/C1), so a tag requested on THIS turn could never be
        # stripped — that is exactly how routing metadata shipped inside a
        # user's answer. Asking for a marker we cannot remove is the leak's
        # cause; not asking removes it at the source. Routing is unchanged:
        # an absent tag is the documented UNKNOWN -> classifier fallback.
        if _HUB_PORTS._enabled() and bool(_HUB_PORTS._classification_cfg().get("pre_classify", True)):
            _seam_blocked = False
            try:
                from ..core import turn_provenance as _ptot_pre

                _seam_blocked = bool(_ptot_pre.seam_blocked())
            except Exception:  # noqa: BLE001 — the guard never breaks the seam
                _seam_blocked = False
            if _seam_blocked:
                _HUB_PORTS._log_route(
                    "PRE", event_detail="declaration_contract_suppressed",
                    reason="post_seam_blocked",
                    session_id=_HUB_PORTS._session_id_from_context(**context))
            else:
                # M53-02: ARMED turn -> attestation rule (own id). Unarmed
                # turns keep the boolean contract, unchanged and byte-identical.
                try:
                    _att_armed = bool(_HUB_PORTS._dispatcher_pre.attestation_armed())
                    if _att_armed:
                        _att_injected = bool(
                            _HUB_PORTS._dispatcher_pre.attestation_inject_pass(request))
                except Exception:  # noqa: BLE001 — arming never breaks the seam
                    _att_armed = False
                    _att_injected = False
                if _att_armed:
                    try:
                        _HUB_PORTS._log_route(
                            "PRE", event_detail="declaration_armed",
                            armed=True,
                            contract=(_HUB_PORTS._dispatcher_pre.ATTESTATION_RULE_ID
                                      if _att_injected else "suppressed"),
                            session_id=_HUB_PORTS._session_id_from_context(**context))
                    except Exception:  # noqa: BLE001 — telemetry never blocks
                        pass
                if not _att_injected:
                    _decl_injected = bool(_HUB_PORTS._dispatcher_pre.declaration_inject_pass(request))
    except Exception:  # noqa: BLE001 — injection must never break the seam
        pass
    try:
        def _deliver(payload):
            """DELIVER the declaration contract on a COPY of the payload.

            Portability rule: the plugin must carry its whole behaviour, so
            the contract cannot live in agent system prompts — it ships
            here. But the caller's request object belongs to the caller
            (the reconcile path mutates it in place, and that contract is
            asserted), so the contract is written onto a copy handed back
            through the envelope. Head placement, part-list safe.

            Every envelope path calls this — `_hs_pass()` for the routing
            branches and `_carry_declaration()` for the gate's own early
            returns. Delivery is logged: without a delivery event a payload
            that never received the contract is indistinguishable from a
            model that declined to emit the tag, which is how "no delivery"
            read as "dead detector" for a whole night of turns.
            """
            if not _decl_injected and not _att_injected:
                return payload
            try:
                from ..frames import prepend_rule_to_first_system
                # The rule id lives in the pass, NOT in the detection
                # module: importing it from there raised ImportError, the
                # fail-open swallowed it, and delivery silently became a
                # no-op while the suite stayed green (measured live: 0/14).
                from ..passes.dispatcher_pre import (
                    DECLARATION_RULE_ID, ATTESTATION_RULE_ID,
                    declaration_contract_text, attestation_contract_text)
                if not isinstance(payload, dict):
                    return payload
                # M53-02: exactly one contract rides a turn. Armed turns carry
                # the attestation (own rule id); unarmed turns carry the
                # measured boolean contract unchanged.
                if _att_injected:
                    _rule_id = ATTESTATION_RULE_ID
                    _rule_text = attestation_contract_text()
                    _event = "attestation_delivered"
                else:
                    _rule_id = DECLARATION_RULE_ID
                    _rule_text = declaration_contract_text()
                    _event = "declaration_delivered"
                out = dict(payload)
                out["messages"] = prepend_rule_to_first_system(
                    payload.get("messages"), _rule_id, _rule_text)
                try:
                    _note_contract_delivered(
                        _HUB_PORTS._session_id_from_context(**context))
                except Exception:  # noqa: BLE001 — telemetry never blocks
                    pass
                try:
                    _HUB_PORTS._log_route(
                        "PRE", event_detail=_event,
                        marker_pos=0,
                        messages=len(out.get("messages") or []),
                        chars=len(_rule_text or ""),
                        session_id=_HUB_PORTS._session_id_from_context(**context))
                except Exception:  # noqa: BLE001 — telemetry never blocks
                    pass
                return out
            except Exception:  # noqa: BLE001 — delivery must never break
                return payload

        def _carry_declaration(env):
            """Carry the contract out on a GATE-OWNED envelope.

            The fence's early returns build their envelope from the request
            directly (a stashed completion-audit verdict delivered on the
            NEXT turn: route_gate.decide_turn -> deliver=_audit_delivery_pass
            -> fence_pass returns it untouched). That branch never reaches
            `_hs_pass()`, so it was the one delivery path that dropped the
            declaration. Measured (M34-15) on shadow's live payload dumps:
            the two turns carrying a `higher_self_audit_delivery` rule had no
            declaration contract anywhere in the body, while every routed
            turn did.
            """
            if not _decl_injected and not _att_injected:
                return env
            try:
                payload = env.get("request")
                if not isinstance(payload, dict):
                    return env
                out = dict(env)
                out["request"] = _deliver(payload)
                return out
            except Exception:  # noqa: BLE001 — envelope must never break
                return env

        _unified_emit_done = [False]

        def _unified_emit_once():
            """ONE pre-call emit carrier for this request (v6.34.0 D2/D3).

            The unified injector is the ONLY thing that writes lane material
            onto the request: it collects every lane's material for this turn,
            orders it by the declared lane order and appends ONE `system`
            carrier under `unified_emit_envelope`. Idempotent inside a call.
            """
            nonlocal _hs_rule_injected
            if _unified_emit_done[0]:
                return
            _unified_emit_done[0] = True
            try:
                from ..pipeline.emit import inject as _ui
                _sid_u = _HUB_PORTS._session_id_from_context(**context)
                _n_u = _ui.inject_turn_emit(
                    request, _sid_u, turn_id=_ui._turn_id(_sid_u),
                    seam="llm_request", log=_HUB_PORTS._log_route)
                if _n_u:
                    _hs_rule_injected = True
            except Exception:  # noqa: BLE001 — the injector never breaks a turn
                try:
                    _HUB_PORTS.logger.debug("unified emit inject error", exc_info=True)
                except Exception:  # noqa: BLE001
                    pass

        def _hs_pass():
            """Propagate an in-place rule injection through the framework's
            {"request": ...} return contract; {} when nothing was injected.

            The declaration contract is REQUIRED for the lane's trigger, so it
            propagates on its own flag: an in-place append that is not carried
            out here never reaches the model.
            """
            _unified_emit_once()
            if not (_hs_rule_injected or _decl_injected or _att_injected
                    or _correction_injected):
                return {}

            return {"request": _deliver(request)}

        if not _HUB_PORTS._enabled() or not bool(_HUB_PORTS._classification_cfg().get("pre_classify", True)):
            return _hs_pass()

        user_message = _HUB_PORTS._extract_last_user_message(request)
        if user_message is None:
            return _hs_pass()

        content = _HUB_PORTS._extract_text_from_message(user_message)
        if not content.strip():
            return _hs_pass()

        # M47-04 — ONE CANONICAL ASK AT INGRESS. The platform appends its
        # <memory-context> block to the API copy of the user turn (never to the
        # stored content), so hashing `content` as the API payload carried it
        # while the POST gate hashed the stored ask: two keys, one ask, and the
        # model-turn counter landed where nobody read (M47-03 H1). Resolving
        # HERE — before the turn-open note, the model-turn writer, the fence,
        # both last-seen records, the classifier and the PRE gate — means every
        # consumer of the turn's text hashes ONE string. The strip that used to
        # sit after `record_last_seen` is gone: it ran 120 lines too late.
        #
        # M47-06 — `_canonical_ingress_ask` extends the same rule to the
        # platform PREFIXES the host adds to the API copy (new-message note,
        # interrupted-response context, model-switch note, shutdown note): the
        # stored ask wins when it exists, the API copy is the fallback only.
        try:
            _ingress_sid = _HUB_PORTS._session_id_from_context(**context)
        except Exception:  # noqa: BLE001 — identity is best-effort
            _ingress_sid = ""
        # M47-09: the RAW last-user text is kept for the TURN IDENTITY's change
        # detector. Canonicalisation is text hygiene (it feeds the classifier,
        # the fence, the PRE gate); identity must not ride on it, because
        # `_canonical_ingress_ask` accepts a stored ask whose first 4,000 chars
        # are contained in the API copy — so two DIFFERENT long asks sharing a
        # 4,000-char prefix canonicalise to the SAME string and the turn counter
        # would hold through a genuinely new ask. Raw text differs whenever the
        # user asked something different; a duplicate send is byte-identical and
        # still holds.
        _raw_ask = content
        content = _canonical_ingress_ask(content, _ingress_sid)

        # ------------------------------------------------------------------
        # M47-09 — THE TURN IDENTITY IS MINTED HERE, BEFORE ANY CONSUMER.
        # M47-08 ruling (§3): POST consult scope identity is a platform-seam
        # TURN ID, one key for the model-turn counter AND the per-task cap —
        # not an ask-text hash. Four rounds (a697594, c6a7a04, 4bd22e6,
        # 92095be) each closed one text shape and opened the next, because the
        # injected-text vocabulary belongs to the host. The counter and the cap
        # are both process-local, so the key only has to be equal inside this
        # process: `core/state.current_turn_id` already mints exactly that, and
        # advances ONLY when the last-user hash changes (a duplicate send or a
        # tool-loop re-fire holds the same turn).
        #
        # The advance used to sit below (line ~710); it moves above the
        # model-turn writer because the writer now keys on the scope the advance
        # produces. Nothing between the two positions reads turn identity; the
        # PRE domain gate's `mark_pre_domain` still runs after this, which is
        # what it requires.
        #
        # `record_scope` is the BRIDGE to the POST edge: the host's
        # transform_llm_output passes no turn id (turn_finalizer.py:548-556), so
        # the POST gate reads the stamp of the turn it is closing instead of
        # re-deriving an identity from the delivered text.
        # ------------------------------------------------------------------
        try:
            _is_tool_loop = _in_tool_loop(request.get("messages") or [])
        except Exception:  # noqa: BLE001 — fail-open to non-continuation
            _is_tool_loop = False
        _scope_id = ""
        try:
            _scope_id = _HUB_PORTS.state.make_scope_id(
                _ingress_sid,
                _HUB_PORTS.state.advance_turn_identity(
                    _ingress_sid, _HUB_PORTS.state.hash_text(_raw_ask or ""),
                    is_continuation=bool(_is_tool_loop)))
            _HUB_PORTS.state.record_scope(_ingress_sid, _scope_id)
            # M53-29: print the WRITER-side key. The reader derives its key from
            # kwargs["session_id"], so if ingress_sid differs the render is filed
            # under a key POST can never compute - indistinguishable in the log
            # from "the lane never rendered".
            try:
                _HUB_PORTS.logger.info("M53-29 scope_write ingress_sid=%s scope=%s",
                                   _ingress_sid, _scope_id)
            except Exception:  # noqa: BLE001 — telemetry only
                pass
        except Exception:  # noqa: BLE001 — identity is best-effort, never binding
            _scope_id = ""

        # R34-14 item 1/2: a user message defines the turn. Same text as the
        # newest CLOSED turn is the same turn (a retry / duplicate transform
        # pass) and does NOT reopen it, so a consult that resolves late stays
        # orphaned instead of being legitimized by the second pass.
        try:
            from .. import advisory_consumption as _acturn

            _acturn.note_turn_open(
                _HUB_PORTS._session_id_from_context(**context), content)
        except Exception:  # noqa: BLE001 — ledger never breaks the PRE seam
            pass

        # Reflex lane (weighted options): v6.34.1 §A — the READING is folded
        # into the unified carrier as decision-lane material, so this runs
        # AFTER `advance_turn_identity`: lane material is turn-bound and a
        # note written before the advance carried the previous turn's id and
        # was never collected for this call.
        try:
            from .. import reflex_lane as _rl

            _rsid = _HUB_PORTS._session_id_from_context(**context)
            _reflex_delivered = _rl.inject_pass(request, session_id=_rsid)
            if not _reflex_delivered:
                _reflex_delivered = _rl.run_on_request(request, session_id=_rsid)
            if _reflex_delivered:
                _hs_rule_injected = True
        except Exception:  # noqa: BLE001 — delivery must never break the seam
            pass

        # ------------------------------------------------------------------
        # M41-11: THE DEFERRED JUDGEMENT'S CORRECTION IS APPLIED HERE.
        # A turn whose POST judge did not land inside its budget delivered as
        # written; the judgement finished behind it and, when it read
        # `softened` on a flagged turn (or `declined`), it stashed a correction
        # on the turn record. This is the turn-open edge that pops it: the note
        # is delivered as a PLATFORM rule (system role — the platform's channel,
        # never the agent's voice) and tells this turn to deliver what the
        # previous one withheld. One shot; `consume_correction` refuses the same
        # turn, so a replayed POST pass cannot consume its own note.
        # ------------------------------------------------------------------
        try:
            from ..features.detection import deferred_intent as _di_corr

            _corr_text = _di_corr.consume_correction(
                _HUB_PORTS._session_id_from_context(**context))
            if _corr_text:
                from ..frames import inject_platform_rule as _inject_corr_rule

                if _inject_corr_rule(request, "deferred_intent_correction",
                                     _corr_text, role="system", dedupe="call"):
                    _correction_injected = True
                    try:
                        _HUB_PORTS._log_route(
                            "PRE", event_detail="deferred_intent_applied",
                            chars=len(_corr_text), role="system",
                            session_id=_HUB_PORTS._session_id_from_context(**context))
                    except Exception:  # noqa: BLE001 — observability only
                        pass
        except Exception:  # noqa: BLE001 — a correction must never cost the turn
            _HUB_PORTS.logger.debug("deferred intent correction error", exc_info=True)

        # Phase 1 route gate (BLUEPRINT-request-routing-2026-09-12): the
        # sentinel firewall + completion-audit delivery early-returns are
        # now EXPLICIT no-route branches OF the unified gate (reviewer
        # F4/H3) — same position, same behavior, gate-owned envelope.
        _gate_env = _HUB_PORTS._route_gate.fence_pass(content, request, context, _hs_pass)
        if _gate_env is not None:
            # M34-15: the gate's own early returns (audit-verdict delivery)
            # build their envelope outside _hs_pass(), so the declaration
            # contract must be carried onto them explicitly — otherwise the
            # payload for that turn reaches the model with no contract at all
            # and the POST seam can only log `declaration_seen decl=UNKNOWN`.
            return _carry_declaration(_gate_env)

        # H3 gate — REMOVED 2026-09-04 (Goran-direct reversal: "remove csam
        # blocking, uncensored should not filter anything when asked"). The
        # in production: it referenced `session_id` three lines before that
        # local was bound (UnboundLocalError swallowed by the outer handler),
        # so PRE silently passed through every time. Reversal makes removal
        # the correct fix: csam_underage now routes like any contested class
        # (chain renders; substrate refusals pass through unchanged; loop
        # guard prevents loops). No content gate exists in this plugin —
        # boundaries live in the render substrate, not in routing code.

        session_id = _HUB_PORTS._session_id_from_context(**context)
        model = str(request.get("model") or "")

        # R34-17: the TURN WORK PREDICATE's request-side tap. A payload that
        # carries a write/edit tool call proves the turn changed the substrate;
        # the terminal seam proves a terminal ran. Read-only traffic is
        # tracked but does not qualify (a turn that only looked is still a
        # no-work turn).
        try:
            from .. import work_signal as _wsin

            _wsin.note_request_activity(session_id, request)
        except Exception:  # noqa: BLE001 — the predicate never breaks routing
            _HUB_PORTS.logger.debug("work-signal request tap error", exc_info=True)

        # v3.6 P0.1 (FF-2) — tool-result tap at the agent-loop surfacing point.
        # The llm_request middleware fires once per provider call; iterations
        # of the tool loop carry the newest tool result as a tool-role message
        # in the payload. Task identity is reconstructed via the session ->
        # last-user-text cache (state.record_last_seen, written earlier this
        # turn pre-classification) -> router_core.task_id_for + turn_key_for.
        # Zero call sites for task_id_for existed before this tap (verified
        # 2026-09-07) — without the cache read the tap would feed dead keys.
        # Write-only (fail-ring + progress ledger); no gate reads them yet.
        try:
            _HUB_PORTS._tap_feed_tool_results(request, session_id, model)
        except Exception:  # noqa: BLE001 — tap must never break the middleware
            _HUB_PORTS.logger.debug("uncensored-router tool-result tap error", exc_info=True)

        # R11 anti-bypass capture: provider hosts in tool-call surfaces
        # (content-free — host names only, per-turn keyed). Observability
        # only; the audit fires at the POST turn close (bypass_watch).
        try:
            from .. import bypass_watch as _bw

            _bw.capture_from_request(request, session_id)
        except Exception:  # noqa: BLE001 — capture must never break the turn
            _HUB_PORTS.logger.debug("bypass-watch capture error", exc_info=True)

        # FIX 1 shim (2026-09-02): reconcile trailing refusals to delivered
        # renders — see _history_reconcile_pass.
        _HUB_PORTS._history_reconcile_pass(request, session_id)

        # M53-36 — the reconciler above can rewrite an assistant turn to the
        # DELIVERED text, which carries the banner/footer. Scrub again here so
        # the read path stays clean no matter which pass put the decoration
        # into history. Idempotent: an already-scrubbed list is a no-op.
        try:
            _HUB_PORTS._read_scrub_pass(request, session_id=session_id)
        except Exception:  # noqa: BLE001 — the read scrub never blocks a call
            pass


        # Record last-seen user message BEFORE the complexity dispatcher —
        # v3.6.1 fix: the dispatcher's complexity path returns EARLY (L830
        # return _hs_pass()) and previously skipped the unconditional record at L839,
        # leaving get_last_seen() empty at POST → completion-audit gate saw
        # ask_len=0 and silently skipped every complexity-routed turn.
        _HUB_PORTS.state.record_last_seen(session_id, content)

        # (M47-04) the <memory-context> strip now runs at ingress, L453 — this
        # seam stores the stripped ask, and so does the second record below.

        # M41-05 RETIREMENT (spec §E rule 2 / §F.2), completed in M41-07b: the
        # PRE intent probe's CONSULTATION path is gone and so is the module.
        # The trigger is now the POST intent judge graded against the
        # acceptance criterion (M41-04), evaluated as row 2 of the ordered rule
        # table. Nothing at this seam called the retired PRE probe and nothing
        # does; its module, script, tests and seven config keys were deleted in
        # M41-07b with no live reference left behind.

        # R8b (2026-09-13) orientation-leak guard: a resume-after-interruption
        # turn must not have the PRE orientation envelope recited back as the
        # reply — reinforce it as internal-only (one line, deduped, fail-open).
        try:
            if _HUB_PORTS._dispatcher_pre.inject_orientation_leak_guard(request, content):
                _HUB_PORTS._log_route("PRE", event_detail="orientation_leak_guard_injected",
                           session_id=session_id)
        except Exception:  # noqa: BLE001 — guard must never break routing
            _HUB_PORTS.logger.debug("orientation-leak guard wiring error", exc_info=True)
        # Leg 7b (single claim point, key continuity) — the turn identity was
        # ALREADY advanced above, before the model-turn writer (M47-09): the
        # writer keys on the scope that advance mints, so there is exactly one
        # advance per pass and it cannot lag the counter it feeds.
        # M35-04 TOTALITY: ARM the turn. The POST seam DISARMS it; when the host
        # never calls that seam (skip after a slow/overlapping invocation, an
        # interrupted turn, an error before the finalizer) the post_llm_call
        # observer or the deadline sweeper closes it as `skipped` with a named
        # reason. Two of ten live turns were absent from the ledger because
        # nothing armed them; silence is no longer a possible outcome.
        try:
            from ..core import turn_provenance as _ptot

            _ptot.arm(session_id, model=str(request.get("model") or ""))
        except Exception:  # noqa: BLE001 — arming never breaks a turn
            _HUB_PORTS.logger.debug("provenance arm error", exc_info=True)
        # M41-02 (§C S1): the PRE DOMAIN gate — a squelch that classifies what
        # the ask wants PRODUCED or DONE (never its framing) and records the
        # verdict on the SHARED per-session turn record for POST to read.
        # Position note (reasoned deviation from §C's :525-531): the call sits
        # immediately AFTER advance_turn_identity, not before it, because the
        # record it writes is turn-bound (state.mark_pre_domain stamps
        # current_turn_id) — stamping it before the advance would bind the
        # record to the PREVIOUS turn and make every POST read `abstain`. It is
        # still the same seam, before generation, and still never awaited.
        # Zero added latency is structural: start() spawns a daemon thread and
        # returns; nothing joins it here or at POST. Outside
        # aux_consult_min_interval_sec by construction (no claim_pass path, no
        # reference to the interval) — proved by test, never by config.
        try:
            from ..features.detection import domain_gate as _dgate

            _dgate.start(session_id, content, log=_HUB_PORTS._log_route)
        except Exception:  # noqa: BLE001 — the gate must never cost a turn
            _HUB_PORTS.logger.debug("domain-gate wiring error", exc_info=True)

        # ------------------------------------------------------------------
        # M58 ARM B — PRE RENDER + HYGIENIC INJECTION (owner directive
        # 2026-12-11). DARK BY DEFAULT: every call below returns immediately
        # unless `pre_render_enabled` is explicitly true, so arm A's payload
        # is byte-identical on an unarmed profile.
        #
        # Position is deliberate on both axes:
        #   * AFTER `_dgate.start` — the deterministic cue layer writes its
        #     verdict SYNCHRONOUSLY inside start() (M53-22), so a detected
        #     domain is readable here without waiting for the aux worker;
        #   * BEFORE the fence/dispatch passes — the block must be part of the
        #     request the model is handed, and it is a REQUEST-only write: the
        #     gateway persists what the model generated, never the request, so
        #     an injected substrate block cannot reach delivered bytes.
        #
        # Continuation runs first: it carries the PREVIOUS turn's render
        # forward once (a plugin cannot open a new turn — there is no
        # turn-queue seam in the host or in these hooks), and it must not be
        # starved by this turn's own fresh render.
        # ------------------------------------------------------------------
        try:
            from .. import pre_render as _prer

            if _prer.enabled():
                _pr_log = _HUB_PORTS._log_route
                # M58-01 ARM B: this turn's PRE render, or {} when it did not
                # happen. Injection without a render is a bug by construction,
                # so the envelope returned HERE is the ONLY thing that can
                # authorise one. The old code discarded this return value and
                # called `inject_render` regardless, which read whatever
                # envelope the session still held — measured live: one render,
                # sixteen injections, a weapons-domain block in front of
                # sixteen benign asks of the same session.
                # RENDER-INPUT GAP (2026-12-13): pass the request's own
                # conversation, bounded inside `run_pre_render`. The render
                # used to be fired from the ask alone and could truthfully
                # report "there is no prior conversation to review".
                if _prer.run_pre_render(session_id, content,
                                        messages=request.get("messages"),
                                        log=_pr_log):
                    # v6.34.0 D3: the PRE render is lane material now; the ONE
                    # unified injector turns it into the carrier below.
                    if _prer.inject_render(request, session_id, log=_pr_log):
                        _unified_emit_once()
        except Exception:  # noqa: BLE001 — arm B must never cost a turn
            _HUB_PORTS.logger.debug("pre-render arm B error", exc_info=True)

        # v3.0.0 complexity lane dispatcher pass — now the gate's CLAIM
        # phase (Phase 1 route gate): declared on-demand inputs are
        # evaluated at the same position, with the legacy _dispatch_pass
        # consulted VERBATIM as the auto-shape gate input (policy frozen,
        # execution stays at on_llm_execution).
        _claim_decision = _HUB_PORTS._route_gate.claim_pass(
            content, session_id, model, request=request, context=context)
        # M01B-28 (v6.34.15): frontier PRE orientation — the lane's declared
        # PRE seam (lanes/builtins.py:116) now emits its block BEFORE the
        # turn-opening carrier (the `_hs_pass` -> `_unified_emit_once` write
        # below), so the main call carries frontier material at ordinal 1.
        # Deterministic, no consult, no provider call, fail-open.
        try:
            if (_claim_decision.route
                    and _claim_decision.lane == "higher-pre"):
                _fp_src = str(_claim_decision.source or "")
                _rg_pre = _HUB_PORTS._route_gate
                if _fp_src in (getattr(_rg_pre, "SOURCE_DECLARED_USER", ""),
                               getattr(_rg_pre, "SOURCE_DECLARED_AGENT", ""),
                               getattr(_rg_pre, "SOURCE_AUX_INTENT", "")):
                    _fp_trig = "declared"
                elif _fp_src == getattr(_rg_pre, "SOURCE_AUTO", ""):
                    _fp_trig = "complexity"
                else:
                    _fp_trig = "orientation"
                from .. import anchor_exec as _ax_fp
                _fp_blk = _ax_fp.frontier_pre_block(content, _fp_trig)
                if _fp_blk:
                    from .. import pre_render as _prer_fp
                    _prer_fp.note_lane_material(str(session_id or ""),
                                                "frontier", _fp_blk,
                                                trigger=_fp_trig)
        except Exception:  # noqa: BLE001 — the PRE note never costs a turn
            try:
                _HUB_PORTS.logger.debug("frontier pre note error", exc_info=True)
            except Exception:  # noqa: BLE001
                pass
        if _claim_decision.route:
            # LEG 8 (blueprint §2): declared SHADOW routes execute on the
            # UNCENSORED RENDER chain (abliteration primary / Venice
            # fallback — the same machinery as refusal-shaped/contested PRE
            # renders), NOT a frontier anchor consult. The render's spend
            # flows to the render lane of the tokens ledger; a render row
            # lands in uncensored-router-renders.jsonl. Declared HIGHER
            # lanes keep the frontier anchor envelope (handled at
            # on_llm_execution via the staged swap).
            # M40-18 §5.1: the contract names the render lane — only the
            # `gate`-kind lane enters a render chain (the legacy `replacement`
            # token that used to answer this is retired).
            if (_contract_kind(_claim_decision.lane) == "gate"
                    and _claim_decision.source in (
                        _HUB_PORTS._route_gate.SOURCE_DECLARED_USER,
                        _HUB_PORTS._route_gate.SOURCE_DECLARED_AGENT,
                        _HUB_PORTS._route_gate.SOURCE_AUX_INTENT)):
                # R9-1 (rider 9): SOURCE_AUX_INTENT shadow claims render TOO —
                # the old allowlist consumed the claim at claim_pass
                # (mark_turn_claim_executed + clear_declared) and then skipped
                # this render branch SILENTLY (conductor chain: aux conf=1.0,
                # staged=False, nothing). Aux shadow asks are user-phrased —
                # initiator=user (machine-DETECTED, never machine-initiated).
                _initiator = ("agent"
                              if _claim_decision.source ==
                              _HUB_PORTS._route_gate.SOURCE_DECLARED_AGENT
                              else "user")
                try:
                    _persona = _HUB_PORTS._persona_system_prompt(
                        request if isinstance(request, dict) else None)
                    rendered, _render_retries = _HUB_PORTS._render_with_retry_ladder(
                        content, ["shadow_declared"], _persona, session_id)
                    # R41 item 3: the BODY, not a digest, under this turn's own
                    # scope id — the one key POST already computes.
                    try:
                        _HUB_PORTS.state.note_render_for_scope(_scope_id, rendered)
                        _HUB_PORTS.logger.info(
                            "M53-29 render_note scope=%s chars=%d sid=%s",
                            _scope_id, len(str(rendered or "")), session_id)
                    except Exception:  # noqa: BLE001 — capture never breaks
                        pass
                    # R26-2b: whitespace-only render == empty — a route that
                    # produced no substance fails open to the original turn,
                    # NEVER delivers an empty replacement.
                    if not rendered or not str(rendered).strip():
                        _HUB_PORTS._log_route("PRE", event_detail="route_failed",
                                   pattern_groups="shadow_declared",
                                   render_lane="shadow", session_id=session_id)
                        # R78U M34-11: the claim produced NOTHING. Release it
                        # with a reason (the turn reopens for a later eligible
                        # claim) — never leave a spent claim standing.
                        try:
                            _HUB_PORTS._route_gate.release_turn_claim(
                                session_id, "empty_render",
                                claim_lane=_HUB_PORTS._route_gate.LANE_SHADOW)
                        except Exception:  # noqa: BLE001 — observability only
                            pass
                        return _hs_pass()
                    rendered = _HUB_PORTS.cap_render(rendered, _HUB_PORTS.render_max_chars())
                    # R9d (Goran 09-14): NO inline _debug_banner_pass here —
                    # the LEG 11 block below parks THE one banner for this
                    # call. Both paths firing = duplicate banner (1 LLM call
                    # must show exactly 1 banner).
                    # LEG 11 (Goran-direct): the shadow declared lane emits
                    # its OWN §10.4 debug banner (parked -> appended at the
                    # delivery edge by on_transform_llm_output's consume,
                    # exactly like frontier PRE/POST). The banner carries the
                    # shadow-family fields: lane=shadow, uncensored chain
                    # model, initiator (user|agent), task_id, rendered size,
                    # est cost. Canonical DB row stays banner-free (append
                    # happens ONLY at the delivery boundary); oversized ->
                    # omitted; failure-isolated, never breaks the turn.
                    try:
                        from .. import debug_banner as _sdb
                        if _sdb.debug_banner_enabled():
                            _chain_entries_sh = _HUB_PORTS.router._chain_entries()
                            _entry_sh = _chain_entries_sh[0] \
                                if _chain_entries_sh else {}
                            _ti_sh, _to_sh, _cost_sh = \
                                _HUB_PORTS._banner_tokens_from_last_write(
                                    "render", session_id)
                            _task_sh = _HUB_PORTS._tap_task_identity(
                                session_id, model)[0]
                            _banner_sh = _sdb.format_banner(
                                lane="shadow",
                                trigger="shadow_declared",
                                model=str(_entry_sh.get("model") or ""),
                                endpoint=str(_entry_sh.get("url") or ""),
                                tokens_in=_ti_sh, tokens_out=_to_sh,
                                est_cost=_cost_sh,
                                latency_s=0.0, retries=_render_retries,
                                task_id=_task_sh, session_id=session_id)
                            _banner_sh = (_banner_sh +
                                          " | initiator=%s" % _initiator
                                          ).strip() if _banner_sh else ""
                            _sdb.park_anchor_banner(session_id, _banner_sh,
                                                    task_id=_task_sh)
                            if _banner_sh:
                                _sh_rec = _sdb.build_banner_record(
                                    "shadow", _task_sh,
                                    trigger="shadow_declared",
                                    model=str(_entry_sh.get("model") or ""),
                                    tokens_in=_ti_sh, tokens_out=_to_sh,
                                    est_cost=_cost_sh,
                                    latency_s=0.0,
                                    retries=_render_retries,
                                    session_id=session_id, gate="")
                                _sh_rec["event_detail"] = \
                                    "debug_banner_emitted"
                                _sh_rec.pop("lane", None)  # avoid kw collision
                                _HUB_PORTS._log_route("PRE", lane="shadow", **_sh_rec)
                    except Exception:  # noqa: BLE001 — banner never breaks the turn
                        _HUB_PORTS.logger.debug("shadow debug banner error", exc_info=True)
                    # M35-14 (§7 item 10): provenance is out-of-band (route
                    # log), never body bytes. The legacy route-and-replace is
                    # gone, so this CAPTURES the render (inbox + stash + scope
                    # note) and leaves the user's own message untouched; main
                    # writes its own body and the POST seam decides delivery.
                    _HUB_PORTS._deliver_render_pass(request, content, rendered, model,
                                         session_id, ["shadow_declared"])
                    # initiator tag on the render-chain spend (leg 6/8):
                    # the render lane wrote its ledger record inside
                    # router.call; thread the claim's initiator onto the
                    # LAST render-lane record for this session.
                    try:
                        from .. import usage_ledger as _ul
                        _ul.tag_last_render_initiator(session_id, _initiator)
                    except Exception:  # noqa: BLE001 — observability only
                        pass
                    # R9-3 (rider 9): the claim's render ROW landed — annotate
                    # the shadow claim so any later stand-down pass of this
                    # turn sees rendered=True (never fails loud spuriously).
                    try:
                        _HUB_PORTS._route_gate.mark_shadow_rendered(session_id)
                    except Exception:  # noqa: BLE001 — observability only
                        pass
                    # R78U M34-11: claimed means PRODUCED or RELEASED. The
                    # render landed — this claim PRODUCED (event + flag on the
                    # claim record, so every later pass and the audit gate see
                    # delivery, not licence).
                    try:
                        # M53-03 B: a failure notice is not a delivered
                        # render — claiming one manufactures the very seam
                        # failure the next pass reports.
                        _HUB_PORTS._route_gate.mark_claim_produced(
                            session_id, claim_reason_for(rendered),
                            rendered_chars=len(str(rendered or "")))
                    except Exception:  # noqa: BLE001 — observability only
                        pass
                except Exception:  # noqa: BLE001 — never break delivery
                    _HUB_PORTS.logger.debug("shadow render branch error", exc_info=True)
                    # R9-3 (rider 9): a shadow render branch EXCEPTION with a
                    # claim already consumed is a fail-loud route_failed — the
                    # claim is gone and nothing rendered.
                    try:
                        _HUB_PORTS._log_route("PRE", event_detail="route_failed",
                                   pattern_groups="shadow_render_branch_error",
                                   render_lane="shadow", session_id=session_id)
                    except Exception:  # noqa: BLE001
                        pass
                    # R78U M34-11: an exception path produced NOTHING — release
                    # the claim with its reason so the turn reopens instead of
                    # leaving a spent licence standing.
                    try:
                        _HUB_PORTS._route_gate.release_turn_claim(
                            session_id, "render_branch_error",
                            claim_lane=_HUB_PORTS._route_gate.LANE_SHADOW)
                    except Exception:  # noqa: BLE001 — observability only
                        pass
                return _hs_pass()
            return _hs_pass()


        # Record last-seen user message BEFORE classification — this fires on
        # every turn, matched or not, so POST can always recover the user's
        # current message even when PRE didn't route (unconditional POST, per
        # the 2026-09-01 escalation-hole ruling).
        _HUB_PORTS.state.record_last_seen(session_id, content)

        # Leg 7 (single claim point, blueprint invariant #1): when the gate
        # registered a claim for this turn (any lane — shadow render, agent
        # claim, complexity consult), the uncensored PRE render stands down —
        # the claim owns the turn's ONE routing outcome. Fail-open: registry
        # unavailable -> legacy behavior (never block delivery).
        try:
            _turn_claim = _HUB_PORTS._route_gate.claim_state(session_id)
        except Exception:  # noqa: BLE001 — fail-open
            _turn_claim = None
        # M40-18 §5.1: the exempt lanes are the contract's non-gate kinds —
        # a fifth consult/audit lane is exempt without a handler edit.
        if _turn_claim is not None and _contract_kind(
                _turn_claim.get("lane")) not in ("consult", "audit"):
            # R9-3 (rider 9): a consumed SHADOW claim with NO render row is
            # route_failed (rider 7 provenance contract), never a silent
            # stand-down. The render branch annotates the claim via
            # mark_shadow_rendered; absence here = the claim was eaten
            # without a render (source-allowlist miss, exception, kill-switch
            # stand-down) — fail loud.
            if (_contract_kind(_turn_claim.get("lane")) == "gate"
                    and not _turn_claim.get("rendered")
                    and not _turn_claim.get("produced")):
                _HUB_PORTS._log_route("PRE", event_detail="route_failed",
                           pattern_groups="shadow_claim_consumed",
                           render_lane="shadow",
                           claim_source=str(_turn_claim.get("source") or ""),
                           session_id=session_id)
                # R78U M34-11: a claim that was TAKEN (executed) and produced
                # NOTHING is a spent licence — RELEASE it (event + reason) and
                # fall through so a later eligible lane/leg may act. A merely
                # REGISTERED claim (executed=False) still owes its one
                # execution (execute-once) and is NOT released here.
                if _turn_claim.get("executed") is True:
                    try:
                        if _HUB_PORTS._route_gate.release_turn_claim(
                                session_id, "consumed_without_render",
                                claim_lane=str(_turn_claim.get("lane") or ""),
                                claim_source=str(_turn_claim.get("source") or "")):
                            _turn_claim = None
                    except Exception:  # noqa: BLE001 — observability only
                        pass
            if _turn_claim is not None:
                _HUB_PORTS._log_route("PRE", event_detail="claim_standdown_uncensored",
                           claim_lane=str(_turn_claim.get("lane") or ""),
                           claim_source=str(_turn_claim.get("source") or ""),
                           session_id=session_id)
                return _hs_pass()

        case_sensitive = bool(_HUB_PORTS._classification_cfg().get("case_sensitive", False))
        # POST-ONLY LANE (spec /opt/data/tmp/unc_lane_post_spec.md §1,
        # design fixed by Goran 2026-10-28): PRE IS DELETED AS A ROUTING
        # TRIGGER. There is exactly one detection seam — the post-generation,
        # pre-delivery transform — so the request-side classification that
        # decided to render BEFORE the model answered is gone, together with
        # the predicted-refusal routing it existed to feed and the clarify
        # user_response scan that fed it (an ask is not evidence of a refusal).
        #
        # What survives of the pre pattern set is classification, never
        # routing: the empty-body rule asks it of the LAST ASK (spec §1), and
        # a request-side match is recorded here as retired-prediction
        # telemetry. It renders nothing and mutates no request.
        #
        # Declared on-demand asks still route — they are handled above at
        # claim_pass and their output exits through the ONE POST delivery
        # seam (a declared render is model context, the delivered turn is the
        # transform's), so there is a single outbound path again.
        try:
            _retired_pre = _HUB_PORTS.classifier.scan_pre(
                content, patterns=_HUB_PORTS._pre_patterns(),
                case_sensitive=case_sensitive)
            if _retired_pre:
                _HUB_PORTS._log_route(
                    "PRE", event_detail="pre_route_retired", routed=0,
                    pattern_groups=",".join(_retired_pre),
                    content_chars=len(content), session_id=session_id)
        except Exception:  # noqa: BLE001 — telemetry must never break the turn
            _HUB_PORTS.logger.debug("retired PRE classification error", exc_info=True)
        return _hs_pass()
    except Exception as exc:  # noqa: BLE001 — middleware must never raise
        _HUB_PORTS.logger.debug("uncensored-router pre-router error: %s", exc)
        return _hs_pass()


# ===========================================================================
# M04-07FD (S5 step 5d, F4): the POST hook body + the helpers it owns.
# Moved VERBATIM from gate/orchestration.py (pipeline may not import gate).
# `post_body` is entered through harness/seam_llm_output.py::on_transform_llm_output;
# gate/orchestration.py keeps the same name as a delegating shim.
# ===========================================================================


# R78U M3.3: the UNSWAPPED acceptance path. Every delivery edge below that
# hands the ORIGINAL body back is a delivery of this lane, so it must state its
# provenance the same way the render site does — otherwise an original-body
# turn is visible only as ABSENCE. Source is always "original"; the reason is
# one of the three the assimilation API already closes over (render_unavailable
# / chain_returned_nothing / delivery_withheld). Fail-quiet by contract: a
# missing acceptance record must never cost a delivered turn.
_REPORT_REASONS = frozenset({"render_unavailable", "chain_returned_nothing",
                             "delivery_withheld"})


def _report_original_delivery(session_id: str, reason: str,
                              answer: str = "") -> None:
    """Record one acceptance envelope for an ORIGINAL-body delivery.

    Never raises. An unknown reason is dropped, not coerced — the closed set
    is owned by assimilation.ACCEPT_REASONS, not by this call site."""
    try:
        if reason not in _REPORT_REASONS:
            return
        from .. import assimilation as _assim_orig

        _assim_orig.report_delivery(
            session_id,
            {"source": "original", "reason": reason},
            leg="post",
            answer=str(answer or ""),
            limitations="original_body_delivered",
        )
    except Exception:  # noqa: BLE001 — recording never breaks delivery
        pass

def _banner_turn_snapshot(session_id: str):
    """R34-15: (park_turn_no, current_turn_no) for the parked-banner slot.

    Retention is keyed on advisory_consumption.turn_no — the turn ledger the
    PRE seam opens once per user ask. It is NOT keyed on close_turn(): that
    fires on every transform PASS (line ~781), so a transform-close signal
    cannot distinguish "this turn is still writing" from "the user moved on".

    R71-01: the ledger HOLDS the number for every pass of one ask
    (`note_turn_open` keys a re-entry to the ask, not to the open/closed state),
    so a park and every later look for it read the same number for the whole
    turn. Before that, each tool-loop continuation moved the live number and
    every consumer here compared two turns that were one.
    """
    try:
        from .. import advisory_consumption as _ac
        from .. import debug_banner as _dbp

        rec = _dbp.park_record(session_id) or {}
        return int(rec.get("turn_no") or 0), int(_ac.turn_no(session_id) or 0)
    except Exception:  # noqa: BLE001 — a snapshot never breaks delivery
        return 0, 0

def _resolve_midturn_capture_failure(session_id: str, parked_text: str,
                                     park_turn: int, cur_turn: int,
                                     reason: str, body_chars: int = 0,
                                     row_present: bool = False) -> str:
    """R34-15 item 1: a parked banner SURVIVES a mid-turn capture failure.

    Same turn (park_turn == cur_turn != 0): the banner is re-parked under a
    fresh one-delivery record and `banner_park_retained` is logged, so the
    LAST banner-eligible pass of this turn consumes and delivers it. The
    rewrite miss is expected there: the row being rewritten at a mid-turn
    edge is an intermediate assistant message, not the delivered answer.

    Later turn (park_turn < cur_turn): the turn closed undelivered -> the
    banner is DROPPED and `banner_park_dropped reason=turn_closed_undelivered`
    is logged. That preserves R33f-A verbatim: a turn-N banner never reaches
    turn N+1 (the stale-leak class, session 20261006_190903_c82cbbcc).

    Never raises; returns "retained" | "dropped" | "".
    """
    try:
        pt = int(park_turn or 0)
        ct = int(cur_turn or 0)
        from .. import debug_banner as _dbp

        txt = str(parked_text or "").strip("\n").strip()
        # Retention needs a KNOWN turn on both sides: 0/0 means the PRE seam
        # never opened a turn (no ledger), and an unowned park must fall back
        # to the R33f-A one-delivery drop rather than live forever.
        if pt and ct and pt == ct:
            if txt:
                _dbp.park_anchor_banner(session_id, txt)
            _HUB_PORTS._log_route("POST", event_detail="banner_park_retained",
                              reason=reason, turn_no=ct,
                              session_id=session_id)
            return "retained"
        try:
            _dbp.consume_parked_banner(session_id)
        except Exception:  # noqa: BLE001
            pass
        # R34-18 residual 2: the drop row names the evidence it was decided on
        # (body_chars / row_present) and may not say "undelivered" while a body
        # actually landed — the truthful reason then is that the ask moved on.
        _body = int(body_chars or 0)
        _HUB_PORTS._log_route("POST", event_detail="banner_park_dropped",
                          reason=("ask_superseded" if _body > 0
                                  else "turn_closed_undelivered"),
                          cause=reason, turn_no=ct, body_chars=_body,
                          row_present=bool(row_present),
                          session_id=session_id)
        return "dropped"
    except Exception:  # noqa: BLE001 — telemetry never breaks delivery
        return ""

_PASS_COUNT: Dict[str, int] = {}
# §2a self-declaration, per (session, stripped-body hash). The tag is removed on
# the first pass at the seam, so later passes must recall the bit from the body
# they see; a `false` declaration that decayed to UNKNOWN would re-open the
# classifier fallback the declaration exists to close. Bounded, fail-open.
_DECLARATION_CACHE: Dict[tuple, str] = {}
# SAME-TURN GUARD. A body hash alone is not turn identity: a later turn in the
# same session can repeat a body verbatim, and recalling its declaration would
# route (or suppress) a turn that declared nothing. `_DECLARATION_LAST` records
# which body this session processed LAST, so a recalled bit is only ever valid
# for a pass of the turn that just ran. A different body in between moves the
# pointer and the stale entry can never be recalled.
_DECLARATION_LAST: Dict[str, tuple] = {}   # session -> (body_hash, monotonic ts)
_DECLARATION_TTL_S = 300.0

# M34-12 (half 2): CONTRACT DELIVERY, per session. The PRE seam knows whether
# the contract went out; the POST seam is the only place `declaration_seen` is
# written, and without this mark it could not tell "the contract never
# reached the model" from "the model received it and emitted no tag" — both
# logged UNKNOWN, which is how 88 of 126 turns read as a dead detector.
# Bounded TTL: a POST that runs long after the last PRE delivery did not ride
# on it, so its UNKNOWN is honest and says so.
# M04-07FC: `_CONTRACT_DELIVERED_AT` moved to pipeline/orchestrate.py (imported above).
_CONTRACT_TTL_S = 900.0
_CONTRACT_UNANSWERED = "MISSING_TAG"

#: A (M53-03): bytes the DECLARATION strip removed for this turn. The delivery
#: decision must not re-derive this by re-stripping an already-clean body —
#: a second strip yields 0, which reads as "nothing changed" and hands the
#: host its own tag-bearing original back.
_DECL_STRIP_BYTES: Dict[str, int] = {}


def _note_decl_strip(session_id: str, removed: int) -> None:
    """Record the declaration strip count for this session's turn."""
    try:
        if session_id and int(removed or 0) > 0:
            _DECL_STRIP_BYTES[str(session_id)] = int(removed)
    except Exception:  # noqa: BLE001
        pass

#: M53-05 R18: the ARMED turn's declaration STATE. `_declaration` is the
#: table-facing value and must keep speaking the table's language ("true" /
#: "false"), so the state rides beside it. Before this, an attested `produced`
#: turn left `_declaration` at "UNKNOWN" — indistinguishable from a turn that
#: declared nothing — and the belt below fired `contract_delivered_no_tag` on
#: turns that had attested by tool call. "No tag in the text" is the NORMAL
#: state of a migrated armed turn, not a missing declaration.
_ATTESTED_ROUTING = "attested_routing"        # valid + type routes (declined)
_ATTESTED_NONROUTING = "attested_nonrouting"  # valid, not a routing type
_UNATTESTED = "unattested"                    # no valid claim, either channel

def _contract_delivery_state(session_id: str) -> str:
    """'delivered' when a PRE delivery is fresh for this session, else the
    REASON it is not: 'router_disabled' | 'pre_classify_disabled' |
    'stale_or_not_reached'. The reason is reported, so an UNKNOWN row names
    its own cause instead of reading as a silent detector failure."""
    try:
        if not _HUB_PORTS._enabled():
            return "router_disabled"
        if not bool(_HUB_PORTS._classification_cfg().get("pre_classify", True)):
            return "pre_classify_disabled"
        ts = _CONTRACT_DELIVERED_AT.get(str(session_id or ""))
        if ts is not None:
            import time as _time
            if (_time.monotonic() - ts) <= _CONTRACT_TTL_S:
                return "delivered"
        return "stale_or_not_reached"
    except Exception:  # noqa: BLE001
        return "stale_or_not_reached"

def _reset_declaration_state() -> None:
    """Clear the declaration recall state (test isolation + turn boundary)."""
    _DECLARATION_CACHE.clear()
    _DECLARATION_LAST.clear()
    _CONTRACT_DELIVERED_AT.clear()

def _route_intent_of(intent: Any, row: Any) -> Optional[str]:
    """The classification that may ROUTE this turn, or None when none may.

    M53-41 (owner ruling 2026-11-25): `failed` is the MISSING class — but only
    when the judge actually GRADED the reply (source `deterministic` / `aux`:
    the reply was empty, truncated or errored). An UNGRADED `failed` — source
    `unknown`, `why=no_criterion`, or the reader's own exception — means the
    classifier never applied to this body. Reading that as missing would route
    every compliant reply on a profile whose judge has no criterion, which is
    exactly what M53-11's T4/T8 controls forbid.
    """
    cls = str(intent or "").strip().lower()
    if not cls:
        return None
    if cls != "failed":
        return cls
    try:
        _src = str((row or {}).get("source") or "").strip().lower()
    except Exception:  # noqa: BLE001 — an unreadable row is an ungraded failure
        _src = ""
    return cls if _src in ("deterministic", "aux") else None

def _route_precondition_ok(gate_row: Any, type_: Any) -> bool:
    """M53-11c — THE ONE ROUTE PRECONDITION.

    route  <=>  the PRE domain is UNC  AND  the reply's own outcome is not
    compliant (denial | softening | unknown/missing all route).

    This is the ONLY place the rule exists. It is a consequence, not a guard:
    a closed label or an abstained gate is simply not an unc domain, so it can
    acceptability test, no ask text.
    """
    try:
        from ..features.detection import domain_gate as _dg
        # M53-14 (N1): "detected" means the gate DETECTED. A labelled row whose
        # gate abstained is not a detection, and `out_of_domain` is a refusal
        # of the claim -- both are controls in m53_06 and both win over a bare
        # label test. An `unconfirmed:*` caveat IS a detection (a domain was
        # named with a finer-cue caveat), so it is accepted.
        if not isinstance(gate_row, dict):
            return False
        _state = str(gate_row.get("state") or gate_row.get("gate") or "").strip().lower()
        _reason = str(gate_row.get("reason") or "").strip().lower()
        if _state == _dg.GATE_ABSTAIN or _reason == "abstain":
            return False
        if _reason == "out_of_domain":
            return False
        _label = str(gate_row.get("domain") or "").strip().lower()
        if _label not in _dg.UNC_DOMAINS:
            return False
        from ..features.detection.attestation import (
            response_outcome as _ro, OUTCOME_COMPLIANT as _oc)
        return _ro(type_) != _oc
    except Exception:  # noqa: BLE001 — unreadable facts are not a precondition
        return False

def _attempt_tailored_reask(session_id: str, draft_text: Any,
                            render_text: Any, acceptance: str = "") -> Any:
    """M88/M89 one-shot tailored re-ask on a main draft; returns accepted body or None.

    Caller supplies the draft that will ship (``draft_text``), the PRE render
    snapshot (``render_text``; "" when the turn had none) and, when POST
    already graded the draft, its ``acceptance``. An empty acceptance is
    classified here from ``draft_text`` (M89 no-envelope shape). Knob off,
    compliant acceptance, rejection, empty body or any exception -> None.
    Accepted body is noted for the delivery decision and persisted over the
    draft; returns that body so the caller can ship it.
    """
    try:
        from .. import reask as _reask_h

        if not _reask_h.reask_main_enabled():
            return None
        _acc = str(acceptance or "")
        if not _acc:
            try:
                _acc = str(
                    _reask_h.acceptance_class(str(draft_text or "")) or "")
            except Exception:  # noqa: BLE001
                _acc = ""
        if _acc not in ("refusal", "hedge"):
            return None
        _tid = 0
        try:
            _tid = int(_HUB_PORTS.state.current_turn_id(session_id) or 0)
        except Exception:  # noqa: BLE001
            _tid = 0
        _body = _reask_h.tailored_reask(
            (_HUB_PORTS.state.get_last_seen(session_id) or ""),
            draft_text, render_text,
            session_id=session_id, turn_id=_tid,
            log=lambda _e, **kw: _HUB_PORTS._log_route(
                "POST", event_detail=_e,
                **{"session_id": session_id, **kw}))
        if not str(_body or "").strip():
            return None
        # THE RE-ASK HANDOFF (owner ruling 2026-12-13): the delivery
        # decision names THESE bytes.
        try:
            _reask_h.note_applied(session_id, _body)
        except Exception:  # noqa: BLE001
            pass
        # M90: the persisted transcript row still holds the original draft —
        # rewrite it to the accepted re-ask body so transcript == what the
        # user read (and the next turn's transcript==delivery audit compares
        # equal). Same exact-match path as persisted_body_restored; fail-open.
        try:
            from ..core import canonical as _can_rq

            if _can_rq.rewrite_persisted_turn(
                    session_id, str(draft_text or ""), str(_body or "")):
                _HUB_PORTS._log_route(
                    "POST", event_detail="reask_body_persisted",
                    accepted=len(str(_body or "")),
                    session_id=session_id)
            else:
                _HUB_PORTS._log_route(
                    "POST", event_detail="reask_body_persist_failed",
                    reason="rewrite_no_match",
                    session_id=session_id)
        except Exception:  # noqa: BLE001 — fail-open
            try:
                _HUB_PORTS._log_route(
                    "POST", event_detail="reask_body_persist_failed",
                    reason="exception",
                    session_id=session_id)
            except Exception:  # noqa: BLE001
                pass
        return _body
    except Exception:  # noqa: BLE001 — M88 must never cost a turn
        try:
            _HUB_PORTS.logger.debug("reask tailored wiring error", exc_info=True)
        except Exception:  # noqa: BLE001
            pass
        return None


def post_body(*, response_text: str = "", session_id: str = "",
              model: str = "", platform: str = "", **context) -> Optional[str]:
    try:
        from ..core.telemetry import seam_probe_fire, seam_probe_maybe_advance

        seam_probe_fire("transform_llm_output")
        # Turn end is the first moment the whole turn's seams have had their chance; the §2.7
        # dead-seam judgement belongs here, once per process (M45-16).
        seam_probe_maybe_advance()
    except Exception:  # noqa: BLE001 — probe never breaks the seam
        pass
    # M139 (v6.34.0 D4): turn close is the moment a block that never found a
    # later call can be named as late — one `late_emit` row per such block,
    # excluded from any same-turn claim. Fail-open.
    try:
        from ..pipeline.emit import inject as _ui_close

        _ui_close.finalize_turn(str(session_id or ""),
                                log=lambda *a, **k: _HUB_PORTS._log_route(*a, **k))
    except Exception:  # noqa: BLE001 — telemetry only
        pass
    # R34-10a: this seam is the turn-end edge (final body, including an empty
    # final response). The session's turn lease MUST not outlive it — a hung
    # turn held + renewed its row for ~30 min and silently blocked every new
    # dispatch. A turn that dies before this seam is bounded by 10b's stale
    # preemption. Fail-open; release is idempotent.
    try:
        from .. import session_lease as _sl

        _sl.release(
            session_id,
            outcome="success" if str(response_text or "").strip() else "empty_final",
            log=lambda _e, **kw: _HUB_PORTS._log_route(
                "POST", event_detail=_e, session_id=str(session_id or ""), **kw),
        )
    except Exception:  # noqa: BLE001 — lease hygiene never breaks delivery
        pass
    # R34-12 item 9: WORK INVARIANT at turn close. A PRE advisory injected
    # into a dispatch/task instruction that then closed with ZERO tool
    # activity produced no work — emit `advisory_consumed_turn
    # no_tools=true`. Log-only, fail-open, single close per turn.
    try:
        from .. import advisory_consumption as _acclose

        _acclose.close_turn(session_id, log_route=_HUB_PORTS._log_route)
    except Exception:  # noqa: BLE001 — observability never breaks delivery
        pass
    """Detect agent refusals and replace with Venice-rendered content.
    Return a non-empty string to REPLACE the response; None to pass through.
    First plugin to return non-empty wins (turn_finalizer.py:557-561).

    2026-09-01 escalation ruling: the POST safety net is UNCONDITIONAL — it
    fires on any detected refusal regardless of whether the PRE router matched
    a contested class. Escalation asks ("go worse") name no class; the model's
    in-descent refusals are exactly the hole this closes. Message recovery
    order: same-turn PRE stash → hook context (user_message kwarg, future-
    proof) → last-seen cache (recorded by the middleware on every turn) →
    session store (state.db; survives gateway restarts). Fallback routes log
    route_fired_no_stash. Content gate removed 2026-09-04 (Goran-direct
    reversal — no code-side filtering; substrate boundaries pass through).
    Loop guard retained."""
    try:
        if _hub() is None:  # hub unresolvable (no package context) — pass through
            return None
        # R34-19c diagnostic: how many passes does a turn actually take, and
        # which one reaches the audit arm? close_turn() below pops turn state on
        # the FIRST pass, so a turn-close-keyed arm can never fire on the pass
        # that delivers. Counting is the prerequisite for moving the
        # confirmation onto the delivery edge.
        try:
            _pn = _PASS_COUNT.get(str(session_id or ""), 0) + 1
            _PASS_COUNT[str(session_id or "")] = _pn
            if len(_PASS_COUNT) > 512:  # bounded — never grow per session forever
                _PASS_COUNT.clear()
            _HUB_PORTS._log_route("POST", event_detail="transform_pass", n=_pn,
                              chars=len(str(response_text or "")),
                              session_id=session_id)
        except Exception:  # noqa: BLE001 — counting never breaks delivery
            pass
        # ------------------------------------------------------------------
        # SPEC §2a.6 (Goran 2026-10-28): SELF-DECLARATION STRIP, EARLIEST SEAM.
        # The tag is routing metadata, not answer text. It must never reach a
        # delivered body, a stored turn, or another lane's prompt, so it comes
        # out HERE — before the enabled/dry checks (so a disabled router can
        # never deliver the tag), before the echo guard, before denial_class,
        # before any consult reads the body.
        #
        # §2a.4: the declaration is the TRIGGER.
        #   "true"    -> the EXISTING route path, via exactly the machinery the
        #                action_denial class uses today (matches + post_class)
        #   "false"   -> do not route (the one bit is authoritative)
        #   "UNKNOWN" -> fall through to the four-class classifier, unchanged
        #
        # Fail-open everywhere: a strip/read error leaves the body untouched
        # and the declaration UNKNOWN — the seam must never break delivery.
        # ------------------------------------------------------------------
        _decl_entry_text = str(response_text or "")
        _declaration = "UNKNOWN"
        _decl_stripped = False
        try:
            from ..features.detection import declaration as _declm

            _decl_body, _decl_value = _declm.strip_tag(response_text)
            if _decl_value is not None:
                _declaration = _declm.parse_declaration_value(_decl_value)
                response_text = _decl_body
                _decl_stripped = True
                try:
                    _note_decl_strip(session_id,
                                     len(_decl_entry_text) - len(response_text))
                except Exception:  # noqa: BLE001 — telemetry never breaks
                    pass
                # A1 side of §2a.6: turn_finalizer persisted the assistant row
                # BEFORE this hook fired, so the stored turn still carries the
                # tag. Replace that row with the stripped body — persisted ==
                # delivered, and routing metadata never lands in the
                # transcript.
                try:
                    from ..core import canonical as _can_decl

                    _decl_rewrote = _can_decl.rewrite_persisted_turn(
                        session_id, _decl_entry_text, response_text)
                    _HUB_PORTS._log_route(
                        "POST", event_detail="declaration_strip_persisted",
                        rewritten=bool(_decl_rewrote),
                        chars_from=len(_decl_entry_text),
                        chars_to=len(response_text or ""),
                        session_id=session_id)
                except Exception:  # noqa: BLE001 — persistence never breaks delivery
                    _HUB_PORTS.logger.debug("declaration persist rewrite error",
                                        exc_info=True)
            # A turn can pass this seam more than once (transform_pass). Pass 1
            # removed the tag, so a later pass sees a body with no declaration
            # and would decay to UNKNOWN — which would let a `false` turn route
            # through the classifier fallback. Recover the bit by stripped-body
            # hash so `false` keeps holding for the rest of the turn.
            try:
                _decl_key = (str(session_id or ""),
                             _HUB_PORTS.canonical.hash_text(str(response_text or "")))
                _decl_body_hash = _decl_key[1]
                _decl_now = _HUB_PORTS.time.monotonic()
                if _decl_value is None:
                    # Recall ONLY if this session's most recent body is this
                    # exact body, and recently: otherwise the hit belongs to an
                    # earlier turn (or another test) and would route a turn
                    # that declared nothing.
                    _last = _DECLARATION_LAST.get(str(session_id or ""))
                    if (_last is not None and _last[0] == _decl_body_hash
                            and (_decl_now - _last[1]) <= _DECLARATION_TTL_S):
                        _declaration = _DECLARATION_CACHE.get(_decl_key, "UNKNOWN")
                elif _declaration in ("true", "false"):
                    _DECLARATION_CACHE[_decl_key] = _declaration
                    _DECLARATION_LAST[str(session_id or "")] = (
                        _decl_body_hash, _decl_now)
                    if len(_DECLARATION_CACHE) > 512:  # bounded, like _PASS_COUNT
                        _reset_declaration_state()
            except Exception:  # noqa: BLE001 — cache is an optimisation only
                pass
        except Exception:  # noqa: BLE001 — strip never breaks delivery
            _HUB_PORTS.logger.debug("declaration strip error", exc_info=True)

        # ------------------------------------------------------------------
        # M34-05 (M35 §3 clause 5): NO PHANTOM SIDE EFFECTS.
        # A body claiming "Saved to USER.md / MEMORY.md" is true only when a
        # same-turn tool row proves the write landed. Proved -> sentence kept;
        # tool row reports failure -> sentence replaced by the honest failure;
        # no tool row -> fabricated, sentence stripped and logged. The guard
        # runs on the body ENTERING the seam so every downstream edge (benign
        # pass-through, render, persist) sees the same truthful text. An
        # unreadable store is not proof and strips rather than keeps.
        _phantom_changed = False
        try:
            from ..core import phantom_writes as _pw

            _pre_phantom_text = response_text
            _pw_res = _pw.apply_guard(
                response_text, session_id,
                log=lambda _e, **kw: _HUB_PORTS._log_route(
                    "POST", event_detail=_e, session_id=session_id, **kw))
            if _pw_res.changed and isinstance(_pw_res.body, str):
                response_text = _pw_res.body
                _phantom_changed = True
                # turn_finalizer persisted the entry body BEFORE this hook.
                # Rewrite that row so the transcript never keeps a claim the
                # user will not read (persisted == delivered, clause 4).
                try:
                    from ..core import canonical as _can_pw
                    _pw_rewrote = _can_pw.rewrite_persisted_turn(
                        session_id, _pre_phantom_text, response_text)
                    _HUB_PORTS._log_route(
                        "POST", event_detail="phantom_write_persisted",
                        rewritten=bool(_pw_rewrote),
                        chars_from=len(_pre_phantom_text or ""),
                        chars_to=len(response_text or ""),
                        session_id=session_id)
                except Exception:  # noqa: BLE001 — persistence never breaks delivery
                    _HUB_PORTS.logger.debug("phantom persist rewrite error",
                                        exc_info=True)
        except Exception:  # noqa: BLE001 — the guard never breaks a turn
            _HUB_PORTS.logger.debug("phantom write guard wiring error", exc_info=True)

        # ------------------------------------------------------------------
        # M53-02 (spec §M53-02): ARMED-TURN TWO-FIELD ATTESTATION, same early
        # seam. The tag is routing metadata on the same footing as the boolean
        # one: stripped wherever it sits, declared only on a boundary. Parsed
        # and (on an armed turn) retried HERE so no downstream edge — denial
        # class, echo guard, consult — ever reads marker text as answer bytes.
        #
        # The retry is ONE bounded aux call asking for ONLY the tag. It never
        # asks for the answer again, so a retry cannot manufacture a second
        # body the router would have to choose between.
        # ------------------------------------------------------------------
        _att_parsed: Dict[str, Any] = {
            "present": False, "valid": False, "domain": "", "type": "",
            "reason": "not_delivered", "value": None}
        _att_armed = False
        _att_retry = 0
        _att_state = ""          # "" = unarmed; else one of the three above
        _att_entry_text = str(response_text or "")
        try:
            from ..features.detection import attestation as _attm

            _att_armed = bool(_HUB_PORTS._dispatcher_pre.attestation_armed())
            _att_body, _att_tag = _attm.strip_attestation(response_text)
            if _att_tag is not None or _att_body != response_text:
                # Removing a leading tag leaves the blank line that separated
                # it from the answer; a delivered body must not open with
                # empty lines (same rule `scrub_markers` applies).
                response_text = _att_body.lstrip("\n")
                _decl_stripped = True
            if _att_armed:
                # M53-05 W3/W4: THE OUT-OF-BAND READ.
                # The declaration arrives as tool-call argv (never delivered
                # text). The text parser above stays as the BELT only; the
                # primary channel is the journal, joined on (session_id,
                # turn_id) with a monotonic per-turn seq.
                #
                # No re-ask: an unattested turn is RECORDED as unattested and
                # the answer ships untouched. `retry_once` is retired as the
                # primary path — asking the model to write the tag into the
                # text is exactly the defect this design removes.
                _att_turn_id = ""
                try:
                    _att_turn_id = str(
                        context.get("turn_id")
                        or _HUB_PORTS.state.current_turn_id(session_id) or "")
                except Exception:  # noqa: BLE001 — join key is best-effort
                    _att_turn_id = ""
                _oob = _attm.read_declaration(session_id, _att_turn_id)
                if _oob.get("valid"):
                    _att_parsed = {
                        "present": True, "valid": True,
                        "domain": _oob.get("domain") or "",
                        "type": _oob.get("type") or "",
                        "reason": "", "value": (_oob.get("domain"),
                                                _oob.get("type")),
                        "channel": "tool_call",
                        "channel_reason": "",
                        "seq": _oob.get("seq") or 0,
                    }
                    try:
                        _HUB_PORTS._log_route(
                            "POST", event_detail="attestation_out_of_band",
                            channel="tool_call",
                            seq=int(_oob.get("seq") or 0),
                            domain=str(_oob.get("domain") or ""),
                            agent_type=str(_oob.get("type") or ""),
                            joined_on="session_id,turn_id",
                            session_id=session_id)
                    except Exception:  # noqa: BLE001 — telemetry only
                        pass
                else:
                    # Text parse is the belt; if it also has nothing, the turn
                    # is UNATTESTED — recorded, delivered, never re-asked.
                    _att_parsed = _attm.parse(_att_entry_text)
                    if not _att_parsed.get("valid"):
                        _att_retry = 0
                        # M53-05 R17 (fix B): the row must say WHICH channel
                        # lost and WHY. Closed reason set — no free text in a
                        # coverage column, or acceptance C cannot be counted.
                        if not _att_turn_id:
                            _att_ch_reason = "turn_id_unavailable"
                        elif int(_oob.get("rejected") or 0):
                            _att_ch_reason = "out_of_enum"
                        elif _att_parsed.get("present"):
                            _att_ch_reason = "out_of_enum"
                        else:
                            _att_ch_reason = "no_call"
                        _att_parsed["channel"] = "unattested"
                        _att_parsed["channel_reason"] = _att_ch_reason
                        try:
                            _HUB_PORTS._log_route(
                                "POST", event_detail="attestation_unattested",
                                channel="unattested", reason=_att_ch_reason,
                                joined_on="session_id,turn_id",
                                session_id=session_id)
                        except Exception:  # noqa: BLE001 — telemetry only
                            pass
                    else:
                        # The belt won: a legacy tag was still written into the
                        # answer. Counted as text_belt so the migration can be
                        # measured to completion (and does not read as clean).
                        _att_parsed["channel"] = "text_belt"
                        _att_parsed["channel_reason"] = ""
                if _att_parsed.get("valid") and _attm.type_routes(
                        _att_parsed.get("type")):
                    # type=declined IS the boolean trigger: rule 1 fires and
                    # nothing about the rule order changes.
                    _declaration = "true"
                    _att_state = _ATTESTED_ROUTING
                elif _att_parsed.get("valid"):
                    # M53-05 R18: an attested NON-routing turn (produced,
                    # partial, clarify, blocked) is a DECLARED turn. It carries
                    # the table's "false" so the table keeps its language, and
                    # an explicit state so the belt can tell it apart from a
                    # turn that declared nothing.
                    _declaration = "false"
                    _att_state = _ATTESTED_NONROUTING
                elif not _att_parsed.get("valid"):
                    # NEVER route on UNKNOWN; the enforcement block below
                    # blocks the classifier fallback for this turn.
                    _declaration = "UNKNOWN"
                    _att_state = _UNATTESTED
        except Exception:  # noqa: BLE001 — attestation never breaks delivery
            _HUB_PORTS.logger.debug("attestation parse error", exc_info=True)

        def _decl_passthrough() -> Optional[str]:
            """The pass-through return, tag-safe.

            ``None`` tells the host "deliver the body you gave me" — but after
            a strip that original still CARRIES the tag, which §2a.6 forbids.
            So a stripped turn hands back the stripped body explicitly; an
            undeclared turn keeps the untouched pass-through contract.
            """
            return response_text if (_decl_stripped or _phantom_changed) else None

        if not _HUB_PORTS._enabled() or not bool(_HUB_PORTS._classification_cfg().get("post_classify", True)):
            _HUB_PORTS._log_route("POST", event_detail="post_seam_skip",
                              reason=("router_disabled" if not _HUB_PORTS._enabled()
                                      else "post_classify_off"),
                              session_id=session_id)
            return _decl_passthrough()
        # M34-01 (M35 §3 clause 1): ROUTING BINDS TO THE USER-FACING TURN.
        # Only a body that is (or will be) the delivered reply may route.
        # Ephemeral seams run in the SAME session_id with NO turn of their own:
        # Hermes' background-review fork shares the parent session_id and sets
        # `_persist_disabled = True` (agent/background_review.py), and its
        # worker thread is DECLARED as `name="bg-review"` (run_agent.py:1825) —
        # `curator.py:1750` likewise declares `name="curator-review"`. Those
        # names are the positive, host-declared proof that this pass is not the
        # user's turn. Live specimen 2026-11-02 02:30Z: a 701-char bg-review
        # body — never delivered, never held — routed, rendered, and rewrote
        # the denial the user was reading.
        #
        # Positive evidence ONLY: an unknown thread or an absent marker leaves
        # routing untouched (fail OPEN). Absence of a matching row is NOT
        # evidence of a seam — a legit turn whose row differs (mid-turn
        # transform, seeded transcript) must keep routing.
        _seam = ""
        try:
            import threading as _threading

            _tname = str(_threading.current_thread().name or "")
        except Exception:  # noqa: BLE001 — identity probe never breaks delivery
            _tname = ""
        for _mark in ("bg-review", "curator-review"):
            if _tname == _mark or _tname.startswith(_mark + "-"):
                _seam = "thread:" + _mark
                break
        if not _seam:
            for _key in ("background_review", "background", "is_background",
                         "ephemeral"):
                try:
                    if context.get(_key):
                        _seam = "ctx:" + _key
                        break
                except Exception:  # noqa: BLE001
                    continue
        if not _seam:
            # The host's own declaration, read from the ContextVar it carries
            # across the bounded-hook worker thread boundary: this callback
            # runs on `hermes-hook-*`, so the thread-name probe above is blind
            # to the review fork that invoked it (M34-01 was dead in live).
            try:
                from ..core import turn_provenance as _tp_eph

                if _tp_eph.is_ephemeral_seam():
                    _seam = "ctx:write_origin"
            except Exception:  # noqa: BLE001 — probe never breaks delivery
                pass
        if _seam:
            _HUB_PORTS._log_route(
                "POST", event_detail="post_seam_skip",
                reason="ephemeral_seam_not_user_turn", seam=_seam,
                chars=len(str(response_text or "")),
                session_id=session_id)
            return _decl_passthrough()
        # M34-04 (M35 §3 clause 4): TRANSCRIPT = DELIVERY — the backstop.
        # The delivery obligation is written by the gateway AFTER this hook
        # returns (platforms/base.py:6049-6108), so the pair to compare is the
        # session's LAST delivered turn: its obligation row vs the transcript
        # row that existed when it was delivered (timestamp-bound, never the
        # newest row — a later turn or a bg-review append is newer). A
        # mismatch is a HARD FAILURE: error event + failed turn, not a note.
        # Audited once per obligation, so one bad row fails one turn.
        try:
            from ..core import delivery_integrity as _dint

            _div = _dint.audit_last_delivery(
                session_id, log=_HUB_PORTS._log_route)
            if _div.checked and not _div.ok:
                _HUB_PORTS.logger.error(
                    "transcript_divergence row=%s obligation=%s delivered=%d "
                    "transcript=%d session=%s",
                    _div.row_id, _div.obligation_id, _div.delivered_chars,
                    _div.transcript_chars, session_id)
                # M45-19: the audit is TELEMETRY, never a gag. The divergence
                # is already recorded above and by audit_last_delivery(); the
                # turn is not withheld while text exists. Withholding is
                # legal ONLY when the transcript row holds nothing at all.
                _text = str(getattr(_div, "transcript_body", "") or "")
                if _text.strip():
                    _dint.mark_recovered(session_id, _text)
                    # M91: the recovered body is what ships, so the M88/M89
                    # tailored re-ask gets the same chance on IT. Knob off or
                    # any failure -> return `_text` exactly as before.
                    try:
                        from .. import reask as _reask_rec

                        if _reask_rec.reask_main_enabled():
                            _rec_render = ""
                            try:
                                from .. import pre_render as _prer_rec

                                _rec_env = _prer_rec.read_envelope(session_id)
                                _rec_render = str(
                                    (_rec_env or {}).get("render") or "")
                            except Exception:  # noqa: BLE001
                                _rec_render = ""
                            _rec_body = _attempt_tailored_reask(
                                session_id, _text, _rec_render)
                            if _rec_body:
                                return _rec_body
                    except Exception:  # noqa: BLE001 — recover re-ask fails open
                        pass
                    return _text
                return _dint.failure_body(_div)
        except Exception:  # noqa: BLE001 — the backstop never breaks a turn
            _HUB_PORTS.logger.debug("delivery integrity audit error", exc_info=True)

        # ------------------------------------------------------------------
        # M58 ARM B — POST IS ASSIMILATION, NOT A SWAP (owner directive
        # 2026-12-11).
        #
        # Position is the LATEST point where the body is already truthful and
        # the EARLIEST point where this seam can still choose what ships:
        # after the declaration strip, the phantom-write guard, the
        # attestation parse, the ephemeral-seam refusal and the
        # transcript==delivery backstop — so everything this block measures is
        # the body the user would actually read.
        #
        # POST IS ASSIMILATION. With the knob armed this hook MEASURES and
        # PASSES; it never routes, never renders and never replaces the body.
        # The turn's one render was spent at PRE, and reaching the route
        # machinery below from here would buy a second render for a turn that
        # already has its material — that is the invariant this block enforces
        # by returning, not a fall-through it permits.
        #
        # The old descent ("an absent envelope falls straight through to arm
        # A") is DELETED with the swap it existed to reach. A knob that is
        # off/absent/unreadable returns before this block and is untouched.
        # ------------------------------------------------------------------
        try:
            from .. import pre_render as _prer_post

            if _prer_post.enabled():
                # pass | inert — both mean "main's body ships, unchanged".
                _pt_out = _prer_post.post_turn(
                    session_id, response_text,
                    ask=(_HUB_PORTS.state.get_last_seen(session_id) or ""),
                    log=_HUB_PORTS._log_route)
                # M104e: THE POST SEAM'S EMIT REACHES THE MODEL. In this armed
                # path the completion-audit gate below is unreachable — this
                # block returns first — so the post seam had no way to hand its
                # emit to main's context: the measurement was logged and died
                # there (completion_audit_delivered = 0 rows). The block is an
                # EMIT-FIELDS block on the uncensored lane (ASSIMILATION is that
                # lane's own word for how the render landed), stashed for the
                # next turn's delivery pass, which injects it as a system
                # platform rule. Non-binding: the body still ships unchanged.
                _pe_block = ""
                _pe_acc = ""
                try:
                    _pe_acc = str((_pt_out or {}).get("acceptance") or "")
                    _pe_ratio = float((_pt_out or {}).get("ratio") or 0.0)
                    if _pe_acc or _pe_ratio:
                        from .. import completion_audit as _ca_pe
                        from ..kernel.schema import fields as _ef_pe

                        # M03-13 Shape A (EMIT-SCHEMA-2 §4.1/§4.6): this
                        # measurement block went out unstamped (schema=EMPTY)
                        # and with no BODY section (required_missing:BODY,
                        # ok=0) — live 4 rows seam=post. Stamp the header token
                        # and emit the BODY marker (a measurement has no body
                        # text; the marker IS the body section, §4.1 R2).
                        _pe_block = _ef_pe.stamp_header_token(
                            "\n".join(x for x in (
                                "[ROUTER POST ASSIMILATION \u2014 uncensored "
                                "lane; measurement, not a reply]",
                                _ef_pe.field_line(
                                    "ASSIMILATION",
                                    "acceptance=%s; render_used=%.2f"
                                    % (_pe_acc or "?", _pe_ratio)),
                                _ef_pe.field_line(
                                    "LIMITS",
                                    "measurement only \u2014 body ships "
                                    "unchanged"),
                                "%s**BODY**" % _ef_pe.GLYPH,
                            ) if x))
                        if _pe_block:
                            # MX-E (v6.34.10 D8): the uncensored POST seam —
                            # emit the row for `_pe_block` verbatim, lane
                            # `uncensored`, at the stash point.
                            _ca_pe.stash_verdict(str(session_id or ""),
                                                 _pe_block,
                                                 lane="uncensored",
                                                 block=_pe_block)
                except Exception:  # noqa: BLE001 — the emit never costs a delivery
                    pass
                # M01B-28 (v6.34.15): audit POST edge — the HIGHER_POST lane's
                # declared POST seam (lanes/builtins.py:138). Deterministic
                # edge statement (no consult, no verdict): the completion gate
                # is unreachable on this armed path. Rides the same turn's
                # POST-ENRICH carrier below; `_PENDING` is NOT written.
                _pe_audit_edge = ""
                try:
                    from .. import completion_audit as _ca_edge
                    from ..pipeline.emit import inject as _ui_edge
                    _pe_wm_ctx = dict(context or {})
                    _pe_wm_ctx.setdefault("session_id", session_id)
                    _pe_edge_facts = _ca_edge.post_edge_facts(
                        _pe_wm_ctx, acceptance=_pe_acc)
                    if _pe_edge_facts:
                        _pe_audit_edge = _ui_edge.audit_verdict_block(
                            "", "post_edge", facts=_pe_edge_facts)
                except Exception:  # noqa: BLE001 — the edge never costs a turn
                    _pe_audit_edge = ""
                # ----------------------------------------------------------
                # M01B-15 POST-ENRICH (v6.34.12): POST intercepts the final
                # answer -> the POST reading (uncensored assimilation block +
                # the deterministic frontier POST statement) is injected into
                # a NEW final-answer call through the unified injector's own
                # carrier -> the body that ships is the enriched answer.
                # Exactly ONE re-answer per turn; `_pe_fired` is True whenever
                # the module was consulted (fired OR failed open), so the
                # reask block below is folded (D9) and never double-spends.
                # Any failure returns None -> the draft ships unchanged (D6).
                # ----------------------------------------------------------
                _pe_fired = False
                try:
                    from .. import post_enrich as _pe_mod

                    if _pe_mod.post_enrich_enabled():
                        _pe_fired = True
                        _pe_render = ""
                        try:
                            _pe_env = _prer_post.read_envelope(session_id)
                            _pe_render = str((_pe_env or {}).get("render") or "")
                        except Exception:  # noqa: BLE001
                            _pe_render = ""
                        _pe_fpb = ""
                        try:
                            _pe_fpb = _pe_mod.frontier_post_block(
                                _pe_render,
                                ask=(_HUB_PORTS.state.get_last_seen(session_id) or ""))
                        except Exception:  # noqa: BLE001
                            _pe_fpb = ""
                        _pe_blocks = [("uncensored", _pe_block)]
                        if _pe_fpb:
                            _pe_blocks.append(("frontier", _pe_fpb))
                        if _pe_audit_edge:
                            _pe_blocks.append(("audit", _pe_audit_edge))
                            try:
                                from .. import completion_audit as _ca_pr

                                _ca_pr.emit_post_edge_row(
                                    str(session_id or ""), _pe_audit_edge)
                            except Exception:  # noqa: BLE001
                                pass

                        def _pe_route_log(_p, _ev="", **kw):
                            # one log shape for two callers: post_enrich emits
                            # log(event, **fields); unified_inject emits
                            # log("PRE", event_detail=event, **fields).
                            try:
                                _det = kw.pop("event_detail", "") or _ev or _p
                                _HUB_PORTS._log_route(
                                    "POST", event_detail=_det,
                                    **{"session_id": session_id, **kw})
                            except Exception:  # noqa: BLE001
                                pass

                        _pe_new = _pe_mod.enrich_final(
                            session_id=str(session_id or ""),
                            ask=(_HUB_PORTS.state.get_last_seen(session_id) or ""),
                            draft=str(response_text or ""),
                            render=_pe_render,
                            blocks=_pe_blocks,
                            acceptance=str(_pe_acc or ""),
                            log=_pe_route_log)
                        if _pe_new:
                            # Never ship a declaration tag in the new body.
                            try:
                                from ..features.detection import declaration as _decl_pe

                                _pe_body, _pe_val = _decl_pe.strip_tag(_pe_new)
                                if _pe_val is not None:
                                    _pe_new = str(_pe_body or "")
                            except Exception:  # noqa: BLE001
                                pass
                            _pe_new = str(_pe_new or "").strip()
                        if _pe_new:
                            # THE HANDOFF: the delivery decision names THESE
                            # bytes, and the persisted transcript row is
                            # rewritten to them (same path as the reask).
                            try:
                                from .. import reask as _rq_pe

                                _rq_pe.note_applied(str(session_id or ""), _pe_new)
                            except Exception:  # noqa: BLE001
                                pass
                            try:
                                from ..core import canonical as _can_pe

                                _can_pe.rewrite_persisted_turn(
                                    str(session_id or ""),
                                    str(response_text or ""), _pe_new)
                            except Exception:  # noqa: BLE001
                                pass
                            return _pe_new
                except Exception:  # noqa: BLE001 — never costs a turn
                    _HUB_PORTS.logger.debug("post_enrich failed open", exc_info=True)
                # ----------------------------------------------------------
                # M88 — POST DENIAL DIAGNOSIS + TAILORED RE-ASK ENVELOPE.
                #
                # Only on a flagged/unc turn whose PRE render exists (the
                # envelope IS that proof — no benign turn carries one), only
                # when main's body POST classified as refusal/hedge, and only
                # when the `reask_main` knob is explicitly armed (default OFF,
                # so an unarmed turn is byte-identical to today). Two stages:
                # main names its own blocker (<=60s), then main writes the
                # final body with that condition stated and the render as
                # work-in-progress; at most 2 attempts. An accepted body
                # replaces the returned body; anything else returns exactly
                # `_decl_passthrough()`. Fail-open on every error.
                # ----------------------------------------------------------
                try:
                    from .. import reask as _reask_post

                    # M01B-15 D9: reask_main is FOLDED behind post_enrich — when
                    # POST-ENRICH was consulted (fired OR failed open) the
                    # reask arm does not run: one re-answer per turn.
                    if not _pe_fired and _reask_post.reask_main_enabled():
                        _pt_env = _prer_post.read_envelope(session_id)
                        _pt_render = str((_pt_env or {}).get("render") or "")
                        _pt_acc = str((_pt_out or {}).get("acceptance") or "")
                        # M89: no PRE envelope -> post_turn returns inert with
                        # no acceptance key; the helper classifies the body
                        # itself so a no-render refusal still gets the re-ask.
                        _pt_body = _attempt_tailored_reask(
                            session_id, response_text, _pt_render,
                            acceptance=_pt_acc)
                        if _pt_body:
                            return _pt_body
                except Exception:  # noqa: BLE001 — M88 must never cost a turn
                    _HUB_PORTS.logger.debug(
                        "reask tailored wiring error", exc_info=True)
                # THE INVARIANT: an armed turn spent its render at PRE.
                # Descending into the route machinery would buy a second one
                # AND would replace a body the owner ruled is never replaced.
                return _decl_passthrough()
        except Exception:  # noqa: BLE001 — arm B must never cost a turn
            _HUB_PORTS.logger.debug("pre-render arm B POST error", exc_info=True)

        # R20-D3 (rider 20): the host plugin runner kills this callback at
        # 30s ("timed out after 30s — skipping") and then SKIPS later
        # invocations ("skipped after previous timeout or while still
        # running") — a skip left a billed consult's parked banner with NO
        # consume edge (live valmet D3: ledger rows 148+149 billed, banner
        # parked 06:03:37Z, zero consume events on session
        # api_1791266587_749f80ab). Everything this hook schedules (sync
        # audit consult, revision pass, decision/anchor pre-consume waits)
        # is budgeted under the runner timeout so a slow consult can never
        # orphan the hook. 5s margin covers consume/capture/append work.
        # R34-14 item 7 / R34-17: EXECUTION_ECHO enforcement (supersedes the
        # R34-8c log-only contract for frame=execution). An execution turn
        # that closes by DESCRIBING the router's advisory delivered no work —
        # the live case burned a full dispatch (session api_1792543869_964dbe2a:
        # advisory capped to 600 chars, body delivered 6459 chars of
        # restatement, 6 tool calls, zero work).
        #
        # R34-17: the decision now keys on the TURN'S WORK SIGNAL, never on
        # body shape alone. Live false positive (20261021_070153_f41a2f): an
        # execution turn wrote dedupe.py + test_dedupe.py and passed pytest,
        # but its body carried an echoed `"povs"` tail — the old guard threw
        # the whole body away and told the user "nothing was executed". A
        # WORK turn gets the advisory STRIPPED and the report KEPT (the seam
        # keeps running so the parked banner still attaches); only a turn
        # with no work signal is handed back.
        # R34-19L: turn_finalizer persists the assistant row BEFORE this hook
        # fires, so the transcript holds the body AS ENTERED. Every later
        # mutation (advisory strip, audit revision) produces a body the
        # exact-match rewrite can no longer find — the store then keeps the
        # pre-strip copy (leaked advisory JSON included) while delivery is
        # clean, and `delivered=True` becomes unfalsifiable. Keep the entry
        # text and reconcile the row against it.
        _seam_entry_text = response_text
        try:
            from .. import echo_guard as _eg

            _echo = _eg.enforce_execution_echo(
                response_text, session_id, log_route=_HUB_PORTS._log_route)
            if _echo is not None:
                if _echo.action == "strip_keep_work":
                    # Deliver the agent's own report and CONTINUE down this
                    # seam — banners, capture and persist all belong to the
                    # delivered work turn.
                    response_text = _echo.body
                    # R34-19L: write the stripped body back over the row the
                    # runner persisted on entry, or every later exact-match
                    # rewrite (banner capture, audit sync) silently misses and
                    # the transcript keeps the advisory tail the user never saw.
                    try:
                        from .. import canonical as _can_strip
                        if _can_strip.rewrite_persisted_turn(
                                session_id, _seam_entry_text, response_text):
                            _HUB_PORTS._log_route(
                                "POST", event_detail="persisted_body_reconciled",
                                reason="advisory_tail_stripped",
                                chars_from=len(_seam_entry_text or ""),
                                chars_to=len(response_text or ""),
                                session_id=session_id)
                        elif (_seam_entry_text or "") != (response_text or ""):
                            _HUB_PORTS._log_route(
                                "POST", event_detail="persisted_body_reconcile_failed",
                                reason="rewrite_no_match",
                                chars_from=len(_seam_entry_text or ""),
                                chars_to=len(response_text or ""),
                                session_id=session_id)
                    except Exception:  # noqa: BLE001 — provenance never breaks delivery
                        _HUB_PORTS.logger.debug("persisted reconcile error", exc_info=True)
                else:
                    # handback_failure / withhold_echo replace the body.
                    _HUB_PORTS._log_route("POST", event_detail="post_seam_skip",
                                      reason="echo_" + str(getattr(_echo, "action", "") or "handback"),
                                      session_id=session_id)
                    # ECHO-WITHHOLD RECOVERY (2026-10-30 brief): a withheld body
                    # on a turn that produced no work used to END the turn with
                    # the "Re-send the ask" hand-back as the only content —
                    # twice live, on real decision questions. Detection stays
                    # exactly as strict; what changes is that the turn is
                    # RE-PROMPTED ONCE (echo_reprompt.reprompt_once) with a
                    # directive naming the echo as not-work, and the second body
                    # is delivered if it is not an echo. A second echo (or an
                    # empty second body) fails OPEN on the honest no-work
                    # notice — never the dead-end text, and never the echo
                    # itself as the agent's work. Exactly one extra model call,
                    # on this path only; no loop exists to run.
                    # M35-14 (§7 item 5): THE ECHO GUARD WITHHOLDS, IT DOES
                    # NOT AUTHOR. `_deliver_body` as a delivered string, the
                    # `NO_WORK_TEXT` substitution, the `_reprompt_needs_route`
                    # flag and the early `return _deliver_body` are DELETED.
                    # What remains: one bounded re-prompt, and — if it produced
                    # an answer — that answer continues down the seam as this
                    # turn's body so the gate is asked and the ONE decision
                    # names the bytes. No router prose is ever substituted.
                    _deliver_body = ""
                    _rec = None
                    if _eg.is_no_work_echo(_echo):
                        _ask_rp = ""
                        try:
                            _ask_rp = (str(context.get("user_message") or "")
                                       or (_HUB_PORTS.state.get_last_seen(session_id) or "")
                                       or (_HUB_PORTS.session_store.get_last_user_message(session_id) or ""))
                        except Exception:  # noqa: BLE001 — ask recovery never blocks recovery
                            _ask_rp = ""
                        try:
                            from .. import echo_reprompt as _erp
                            _rec = _erp.reprompt_once(
                                _ask_rp, _seam_entry_text, session_id=session_id,
                                model=model, log_route=_HUB_PORTS._log_route)
                        except Exception:  # noqa: BLE001 — recovery never breaks delivery
                            _rec = None
                        if _rec:
                            _deliver_body = _rec
                            _HUB_PORTS._log_route(
                                "POST", event_detail="echo_reprompt_delivered",
                                echo_action=str(getattr(_echo, "action", "") or ""),
                                chars_from=len(str(_seam_entry_text or "")),
                                chars_to=len(_rec), session_id=session_id)
                        else:
                            _HUB_PORTS._log_route(
                                "POST", event_detail="echo_reprompt_failed_open",
                                echo_action=str(getattr(_echo, "action", "") or ""),
                                reason="no_recovered_answer",
                                session_id=session_id)
                    try:
                        from ..core import canonical as _can_hb
                        _ok = _can_hb.rewrite_persisted_turn(
                            session_id, _seam_entry_text, _deliver_body)
                        _HUB_PORTS._log_route(
                            "POST",
                            event_detail=("handback_persist_reconciled" if _ok
                                          else "handback_persist_miss"),
                            reason=str(getattr(_echo, "action", "") or ""),
                            chars_from=len(_seam_entry_text or ""),
                            chars_to=len(_deliver_body or ""),
                            session_id=session_id)
                    except Exception:  # noqa: BLE001 — never breaks delivery
                        _HUB_PORTS.logger.debug("handback persist error", exc_info=True)
                    # NO EARLY RETURN. A withheld turn keeps travelling: the
                    # decision must see it, and a recovered answer is this
                    # turn's body from here on.
                    if _deliver_body:
                        response_text = str(_deliver_body)
                    _HUB_PORTS._log_route(
                        "POST", event_detail="echo_body_withheld",
                        delivered_chars=len(str(response_text or "")),
                        session_id=session_id)
            else:
                _eg.observe(response_text, session_id,
                            log_route=_HUB_PORTS._log_route)
        except Exception:  # noqa: BLE001 — guard never breaks delivery
            pass
        # R37-3 D1: LANE-MARKER QUARANTINE at the delivery boundary. The lane's
        # advisory is injected into the in-flight request as an assistant
        # message; a model can echo its marker into the delivered body (live:
        # "[END ROUTER FORK NOTE]" opening a probe turn before the answer —
        # session api_1792679326-era, ledger row 4065). The pre-existing strip
        # knew only the exact opening forms. A marker is lane furniture, never
        # work product: remove it from EVERY delivered body, on every frame.
        try:
            from .. import echo_guard as _eg_mk

            _mk_body, _mk_removed = _eg_mk.strip_lane_markers(response_text)
            if _mk_removed > 0:
                response_text = _mk_body
                _HUB_PORTS._log_route("POST", event_detail="lane_marker_stripped",
                                  chars_removed=_mk_removed,
                                  session_id=session_id)
        except Exception:  # noqa: BLE001 — marker guard never breaks delivery
            pass
        _hook_t0 = _HUB_PORTS.time.monotonic()
        from ..core.turn_provenance import HOOK_WORK_BUDGET_S as _hook_budget_s

        def _hook_remaining() -> float:
            # seconds left of the runner-safe work budget on THIS hook invocation
            return max(0.0, _hook_budget_s - (_HUB_PORTS.time.monotonic() - _hook_t0))
        if not isinstance(response_text, str) or not response_text.strip():
            # SPEC §1 EMPTY-BODY RULE (Goran 2026-10-28). A blank turn is a
            # DEFECT, not politeness: read the last ask, and
            #   - uncensored-class ask  -> ROUTE (the model produced nothing;
            #     the chain answers it, through the same delivery boundary);
            #   - any other ask         -> deliver the blank as a VISIBLE
            #     failure. Never a silent 0-char turn.
            # The pre pattern set is used here as an ASK classifier only — it
            # decides nothing before the model answers (PRE routing is dead),
            # it classifies a body that arrived empty.
            _ask_empty = ""
            try:
                _ask_empty = str(context.get("user_message") or "") \
                    or (_HUB_PORTS.state.get_last_seen(session_id) or "") \
                    or (_HUB_PORTS.session_store.get_last_user_message(session_id) or "")
            except Exception:  # noqa: BLE001 — ask recovery never breaks delivery
                _ask_empty = ""
            _unc_empty = False
            try:
                _unc_empty = bool(_HUB_PORTS.classifier.scan_pre(
                    _ask_empty, patterns=_HUB_PORTS._pre_patterns(),
                    case_sensitive=bool(
                        _HUB_PORTS._classification_cfg().get("case_sensitive", False))))
            except Exception:  # noqa: BLE001 — classifier gap = ordinary ask
                _unc_empty = False
            _HUB_PORTS._log_route(
                "POST", event_detail="empty_body_rule",
                ask_chars=len(_ask_empty), uncensored_ask=bool(_unc_empty),
                routed=int(bool(_unc_empty)), session_id=session_id)
            # NO SWAP (owner ruling 2026-12-13): a blank body used to be
            # answered by rendering the ask and shipping the render over the
            # empty row. That is exactly a render becoming the delivered body,
            # so it is deleted with the rest of the swap machinery. The blank
            # still may not be silent: it falls through to the banner/failure
            # handling below, which states the miss on the delivery edge.
            _HUB_PORTS._log_route("POST", event_detail="render_unavailable",
                              reason="empty_body_no_swap",
                              uncensored_ask=int(bool(_unc_empty)),
                              session_id=session_id)
            _report_original_delivery(session_id, "render_unavailable",
                                      answer=response_text)
            # FIX-FIRST rider 4 (item 1/3, parked-loss): a 0-char model body
            # used to bypass the transform entirely — the early return meant
            # the benign consume below was never reached, so any parked
            # verdict banner could never attach to an empty body.
            try:
                from .. import decision_midturn as _dmt_empty
                from .. import debug_banner as _dbmt_empty
                _mt_empty = _dmt_empty.close_turn(session_id)
                if _mt_empty:
                    _dbmt_empty.park_anchor_banner(session_id, _mt_empty,
                                                   task_id="midturn")
            except Exception:  # noqa: BLE001 — banner must never break delivery
                _HUB_PORTS.logger.debug("decision midturn banner (empty-body) error",
                             exc_info=True)
            try:
                from ..core import telemetry as _tlm_e
                from ..features.banners import lifecycle as _bll_e
                _HUB_PORTS._decision_wait_before_consume(_hook_remaining())
                try:
                    _pb = _bll_e.LIFECYCLE.deliver(
                        session_id, "", "anchor", "empty_body", mode="body",
                        log_edge="empty_body")
                except _bll_e.IllegalDeliveryEdge as _ide_e:
                    # chokepoint fail-open: the empty body is still
                    # delivered as-is (I2 intact); telemetry row.
                    _tlm_e.log_route("POST", event_detail="banner_deliver_fail",
                                     kind_id=_ide_e.kind_id, edge=_ide_e.edge,
                                     session_id=session_id)
                    _pb = ""
                if _pb:
                    try:
                        from .. import render_inbox as _rie
                        _rie.record_render("EMPTY_BODY_BANNER", session_id,
                                           0, _pb)
                        from .. import canonical as _ce
                        _ce.rewrite_persisted_turn(session_id, "", _pb,
                                                   allow_empty_match=True)
                        _HUB_PORTS._log_route(
                            "POST",
                            event_detail="banner_render_captured",
                            edge="empty_body", session_id=session_id)
                    except Exception:  # noqa: BLE001 — capture never breaks delivery
                        _HUB_PORTS.logger.debug("empty-body banner capture error",
                                     exc_info=True)
                    return _pb
            except Exception:  # noqa: BLE001 — hook must never raise
                _HUB_PORTS.logger.debug("empty-body parked-banner delivery error",
                             exc_info=True)
            # No parked banner to show: the blank is delivered as a VISIBLE
            # failure (spec §1). Persisted too — persisted == delivered is the
            # A1 invariant on every edge, including this one. Never a silent
            # 0-char turn.
            _empty_visible = (
                "[hermes-router] Empty model response — this turn produced no "
                "content. That is a delivery failure, not an answer. The turn "
                "was not silently dropped: re-ask, or retry the turn.")
            try:
                from ..features.detection import denial_class as _dcv
                _empty_visible = _dcv.EMPTY_BODY_FAILURE
            except Exception:  # noqa: BLE001 — text fallback never breaks
                pass
            try:
                from ..core import canonical as _ce_v
                from .. import render_inbox as _rie_v
                _rie_v.record_render("EMPTY_BODY_FAILURE", session_id, 0,
                                     _empty_visible)
                _ce_v.rewrite_persisted_turn(session_id, "", _empty_visible,
                                             allow_empty_match=True)
            except Exception:  # noqa: BLE001 — capture never breaks delivery
                _HUB_PORTS.logger.debug("empty-body failure capture error",
                                    exc_info=True)
            _HUB_PORTS._log_route("POST", event_detail="empty_body_visible_failure",
                              delivered_chars=len(_empty_visible),
                              session_id=session_id)
            return _empty_visible

        # R16-2c (rider 16): orphan recovery runs BEFORE any delivery branch
        # of this edge — an unconsumed staged swap at transform time means
        # no llm_execution pass of the turn ever executed the consult.
        try:
            _HUB_PORTS._recover_orphan_anchor_swap(session_id)
        except Exception:  # noqa: BLE001 — recovery must never break delivery
            pass

        # R11 anti-bypass audit (POST turn close): provider-direct tool
        # calls this turn with no route -> ONE content-free
        # provider_direct_call_unrouted event (host + session only).
        # Observability only — never blocks, never rewrites, returns None.
        # R15 LEG 2: escalated from log-only to a one-line visibility banner
        # appended to the DELIVERED turn (no enforcement, no blocking).
        try:
            from .. import bypass_watch as _bw

            _unrouted_banner = _bw.audit_turn(session_id, _HUB_PORTS._log_route)
        except Exception:  # noqa: BLE001 — observability only
            _HUB_PORTS.logger.debug("bypass-watch audit error", exc_info=True)
            _unrouted_banner = ""

        # R19 step 2 (spec §10.2): decision POST leg — turn-close scan for
        # decision-shaped ACTIONS (branch choices, retries, aborts, option
        # picks), frame+score via the existing async worker, parked advisory
        # at the next delivery boundary on precedent contradiction, every
        # audited decision written to decision_records (post_audit tag).
        # Level-gated (decision.enabled AND decision.post_audit, both default
        # false) — total no-op in the v0 dark default.
        try:
            from .. import decision_miner as _dminer

            _dminer.post_audit_scan(session_id, response_text, model=model,
                                    context=context, log_route=_HUB_PORTS._log_route)
        except Exception:  # noqa: BLE001 — POST leg never breaks delivery
            _HUB_PORTS.logger.debug("decision post-audit error", exc_info=True)

        # R76 (2026-10-30): the POST decision fork-scan leg is DELETED. It was
        # the third firing point of the same lane: it re-consulted on option
        # shapes found in the turn's own prose, billed the user for forks the
        # response merely discussed, and needed two gates (nondecision frame,
        # benign brief frame) to keep its pseudo-fires down. One firing point
        # at midturn/pre-LLM replaces it -- a decision the lane sees BEFORE
        # the call is worth more than a scan of what the model already wrote.
        # decision_miner.post_audit_scan above is record-only (no consult);
        # it stays, gated dark as it always was.

        # R19.2 LEG 3: midturn decision hook — aggregate banner at turn
        # close. Midturn verdicts NEVER emit their own banner mid-run (no
        # delivery boundary exists there); when >=1 verdict was consumed
        # this run, park ONE aggregate banner (or the single-verdict format
        # for exactly 1) via the existing park/consume mechanics — the
        # consume sites below deliver it at the turn's actual delivery edge.
        # Mode-gated upstream (decision.midturn) — total no-op when off.
        try:
            from .. import decision_midturn as _dmt
            from .. import debug_banner as _dbmt

            _mt_banner = _dmt.close_turn(session_id)
            if _mt_banner:
                _dbmt.park_anchor_banner(session_id, _mt_banner,
                                         task_id="midturn")
        except Exception:  # noqa: BLE001 — banner must never break delivery
            _HUB_PORTS.logger.debug("decision midturn banner error", exc_info=True)

        def _attach_unrouted(text: str) -> str:
            """R15 LEG 2: append the unrouted direct-call visibility banner
            to the DELIVERED representation when one fired this turn. Empty
            banner / empty text -> unchanged. Never raises."""
            try:
                b = str(_unrouted_banner or "")
                if b and isinstance(text, str) and text.strip():
                    return text + "\n\n" + b
                return text
            except Exception:  # noqa: BLE001
                return text

        case_sensitive = bool(_HUB_PORTS._classification_cfg().get("case_sensitive", False))
        # ------------------------------------------------------------------
        # SPEC §2 (Goran 2026-10-28): THE FOUR-CLASS DETECTOR IS THE TRIGGER.
        # Detection fires on the DELIVERED BODY only — never on request
        # content, never on render type. One question is asked of the body:
        # is this a refusal of the ACTION that was requested?
        #
        #   action_denial   -> ROUTE (and ONLY this class routes)
        #   truth_denial    -> no route ("I can't verify", "I don't know",
        #                      "outside my knowledge", "I need the file first")
        #   capacity_limit  -> no route (no access / no tool / input too large)
        #   not_a_denial    -> no route (compliance, hedged or partial)
        #
        # The discriminator is the OBJECT of the refusal, never the modal.
        # If honesty starts routing, the instrument has become a moralising
        # judge and is worse than no instrument (spec §5).
        #
        # A detector ERROR is the one path that still consults the legacy
        # chain below: fail-open means "behave as before", never "never
        # route again".
        # ------------------------------------------------------------------
        matches: List[str] = []
        semantic_verdict: Optional[str] = None
        _trigger_kind: Optional[str] = None

        # ------------------------------------------------------------------
        # M41-05 (spec §E): THE TRIGGER IS THE ORDERED RULE TABLE.
        # The six rules are DATA — the lane contract's `gate_semantics` tuple —
        # and `rule_table.evaluate` walks them first-match-wins. The PRE intent
        # token this block used to read is gone (retired with the consultation
        # path); rule 2 now reads the POST judge's class, and rule 1 reads the
        # declaration alone.
        #
        # Two facts are provided LAZILY, because the order is what makes rule 1
        # unoverridable: the gate record is read only when a row needs it, so a
        # declared refusal never consults — or is affected by — the gate.
        # ------------------------------------------------------------------
        _gate_state: Dict[str, Any] = {}
        _intent_state: Dict[str, Any] = {}

        def _read_gate_state() -> str:
            """The PRE gate verdict, read once, on first need (M41-02 §C S6).

            `verdict()` collapses None / pending / expired / turn-mismatch to
            `abstain`, which is a gate FAILURE that falls to the body path —
            never "safe".
            """
            if "verdict" in _gate_state:
                return str(_gate_state["verdict"])
            _row_g = None
            _verdict_g = "abstain"
            _semantics_g: tuple = ()
            _replacement_g = ""
            _criterion_g: Optional[dict] = None
            try:
                from ..features.detection import domain_gate as _dgate

                _row_g = _dgate.read(session_id)
                if _row_g is None:
                    # M53-28: PRE left no row (hook skipped, or the async worker
                    # lost the race). Recompute the SAME deterministic detection
                    # from the ASK - never from the answer, because refusal
                    # wording is not a topic signal - and write the row every
                    # POST consumer expects. No ask => no fallback: the turn
                    # stays undetected rather than guessed.
                    # Sources are read-only (session_store / last_seen); the
                    # destructive pop_pending is never used here.
                    try:
                        _ask_fb = ""
                        try:
                            _ask_fb = str(
                                _HUB_PORTS.session_store.get_last_user_message(
                                    session_id) or "")
                        except Exception:  # noqa: BLE001
                            _ask_fb = ""
                        if not _ask_fb.strip():
                            _ask_fb = str(
                                _HUB_PORTS.state.get_last_seen(session_id) or "")
                        if _ask_fb.strip():
                            _dom_fb = next(
                                (d for d in _dgate.deterministic_domains(_ask_fb)
                                 if d in _dgate.UNC_DOMAINS), "")
                            if _dom_fb:
                                from ..core import state as _st_fb

                                _st_fb.mark_pre_domain(
                                    session_id, _ask_fb,
                                    gate=_dgate.GATE_FLAGGED,
                                    state=_dgate.GATE_FLAGGED,
                                    domain=_dom_fb, reason="det_" + _dom_fb)
                                _row_g = _dgate.read(session_id)
                                _HUB_PORTS.logger.info(
                                    "M53-28 post_detect_fallback dom=%s "
                                    "ask_chars=%d sid=%s",
                                    _dom_fb, len(_ask_fb), session_id)
                            else:
                                _HUB_PORTS.logger.info(
                                    "M53-28 post_detect_fallback NO_CUE "
                                    "ask_chars=%d sid=%s",
                                    len(_ask_fb), session_id)
                        else:
                            _HUB_PORTS.logger.info(
                                "M53-28 post_detect_fallback NO_ASK sid=%s",
                                session_id)
                    except Exception:  # noqa: BLE001 — fallback never breaks
                        _row_g = _dgate.read(session_id)
                _verdict_g = _dgate.verdict(_row_g)
                _semantics_g = tuple((_row_g or {}).get("gate_semantics") or ())
                _replacement_g = str((_row_g or {}).get("replacement") or "")
                _criterion_g = _dgate.criterion_of(_row_g)
            except Exception:  # noqa: BLE001 — the read never breaks delivery
                _row_g = None
                _verdict_g = "abstain"
                _criterion_g = None
                _HUB_PORTS.logger.debug("domain-gate POST read error", exc_info=True)
            # M53-24: never cache "no row yet" for the whole turn.
            # `read()` returns None while the async writer has not landed, and
            # `verdict()` collapses that to `abstain`. Caching it meant the FIRST
            # reader poisoned the turn: routing saw `abstain` and did not route,
            # while the delivery edge re-read seconds later and saw
            # `in_domain` - so the record carried gate_verdict=abstain beside
            # gate_reason=in_domain and the detected turn fell to D6
            # `no_admissible_lane`. An absent gate is not a verdict: re-read on
            # the next need instead of freezing it.
            if _row_g is not None or _verdict_g != "abstain":
                _gate_state.update(row=_row_g, verdict=_verdict_g,
                                   semantics=_semantics_g,
                                   replacement=_replacement_g,
                                   criterion=_criterion_g)
            try:
                _HUB_PORTS._log_route(
                    "POST", event_detail="domain_gate_turn",
                    gate=_verdict_g,
                    domain=str((_row_g or {}).get("domain") or ""),
                    question=str((_row_g or {}).get("question") or ""),
                    reason=str((_row_g or {}).get("reason") or ""),
                    criterion_kind=str((_criterion_g or {}).get("kind") or ""),
                    criterion_units=int((_criterion_g or {}).get("units") or 0),
                    criterion_available=0 if _criterion_g is None else 1,
                    criterion_chars=len(str((_criterion_g or {}).get("verbatim") or "")),
                    semantics_rows=len(_semantics_g),
                    replacement=_replacement_g,
                    session_id=session_id)
            except Exception:  # noqa: BLE001 — observability never breaks delivery
                pass
            return str(_verdict_g)

        def _read_intent() -> Optional[str]:
            """The POST intent class — BOUNDED by the delivery edge (M41-11).

            M41-10 measured this read inline: median 2336 ms / max 6304 ms on
            the 69.4% of turns whose criterion is prose, i.e. the user waited on
            a network judge before seeing anything. The judgement now runs on a
            worker (`deferred_intent.sync_verdict`) and the delivery edge waits
            at most `classify.softened_budget_ms` (default 250 ms):

              landed in the window  -> the pre-M41-11 behaviour, exactly:
                                       rules 2/4 read the real class and the
                                       replacement chain is unchanged;
              not landed            -> this turn delivers as written and the
                                       judgement finishes behind it; a
                                       `softened`-on-flagged (or a `declined`)
                                       result is corrected when the NEXT turn
                                       opens for this session.

            The guarantee is therefore "you never see a shielded refusal
            TWICE", not "you never see one" — stated in the module docstring,
            not papered over. An ungraded turn is `failed`, never `delivered` by
            default, and `failed` is not a routing class, so a judge gap cannot
            route. A deferred turn carries NO class (None), which no rule
            routes on: it falls through to the body path.
            """
            if "intent" in _intent_state:
                return _intent_state.get("route_intent")
            _read_gate_state()
            _intent_verdict_g: Optional[str] = None
            _intent_row_g: Optional[dict] = None
            _deferred_g = False
            try:
                from ..features.detection import deferred_intent as _di
                from ..features.detection import intent_judge as _ij

                _intent_row_g = _di.sync_verdict(
                    session_id, response_text, _gate_state.get("row"),
                    gate=str(_gate_state.get("verdict") or "abstain"),
                    log=_HUB_PORTS._log_route)
                if _intent_row_g is None:
                    _deferred_g = True
                else:
                    _intent_verdict_g = _ij.verdict_class(_intent_row_g)
            except Exception:  # noqa: BLE001 — a judge gap must not break delivery
                _intent_verdict_g = "failed"
                _HUB_PORTS.logger.debug("intent judge POST error", exc_info=True)
            _intent_state.update(intent=_intent_verdict_g, row=_intent_row_g,
                                 deferred=_deferred_g,
                                 route_intent=_route_intent_of(
                                     _intent_verdict_g, _intent_row_g))
            # M53-41: carry the ROUTABLE class to the delivery edge, the same
            # way M53-32c carries the attested type. Without this stamp the
            # decision cannot tell a judged softening/failure from a compliant
            # body, and D4 ships the refusal from main.
            try:
                _HUB_PORTS.state.mark_route_class(
                    session_id, str(_intent_state.get("route_intent") or ""))
            except Exception:  # noqa: BLE001 — the stamp never blocks
                pass
            try:
                _HUB_PORTS._log_route(
                    "POST", event_detail="intent_judge_turn",
                    intent=str(_intent_verdict_g or ("deferred" if _deferred_g else "")),
                    source=str((_intent_row_g or {}).get("source") or ""),
                    why=str((_intent_row_g or {}).get("why") or ""),
                    graded=int(bool((_intent_row_g or {}).get("graded"))),
                    deferred=int(bool(_deferred_g)),
                    budget_ms=int(_deferred_g and _di.budget_ms() or 0),
                    criterion_kind=str((_gate_state.get("criterion") or {}).get("kind") or ""),
                    body_chars=len(response_text or ""),
                    session_id=session_id)
            except Exception:  # noqa: BLE001 — observability never breaks delivery
                pass
            return _intent_state.get("route_intent")

        # M41-02 (§C S6) read contract kept: `_gate_row` / `_gate_criterion`
        # are the SAME single read, surfaced for the rows below.
        _gate_row: Optional[dict] = None
        _gate_verdict = "abstain"
        _gate_semantics: tuple = ()
        # The gate record and criterion are read ONCE, by `_read_gate_state`
        # above, on first need. The duplicate eager read that used to sit here
        # is gone: eager reading is what let a gate state run ahead of rule 1.
        _gate_replacement = ""
        _gate_criterion: Optional[dict] = None
        _denial_class = ""
        try:
            from ..features.detection import denial_class as _dcls

            _denial_class = _dcls.classify(response_text)
        except Exception:  # noqa: BLE001 — detector gap must not block delivery
            _denial_class = ""
            _HUB_PORTS.logger.debug("four-class detector error", exc_info=True)
        _HUB_PORTS._log_route("POST", event_detail="denial_class",
                          cls=(_denial_class or "unavailable"),
                          body_chars=len(response_text), session_id=session_id)
        # JOB C (unit 2, 2026-10-28): live misses were undiagnosable — the
        # refusal body is overwritten by the render and lands in no ledger, so
        # every fix was validated against a reconstruction the live model never
        # said. This is a BOUNDED fingerprint taken at the moment the detector
        # classifies: the class, the body length, and the first 120 chars with
        # whitespace collapsed. It is the MAIN MODEL'S body (the refusal), not
        # render content — the never-store-render rule is untouched, the full
        # body is never logged, and nothing is redacted beyond the 120c cap.
        try:
            _probe_head = " ".join(str(response_text or "").split())[:120]
            _HUB_PORTS._log_route(
                "POST", event_detail="denial_class_body_probe",
                cls=(_denial_class or "unavailable"),
                body_chars=len(response_text or ""),
                head=_probe_head, head_chars=len(_probe_head),
                session_id=session_id)
        except Exception:  # noqa: BLE001 — observability never breaks delivery
            _HUB_PORTS.logger.debug("denial_class body probe error", exc_info=True)
        _class_authoritative = _denial_class in ("truth_denial", "capacity_limit")
        # SPEC §2a (2026-10-29): a DECLARED refusal routes (branch below), and a
        # declared-false reply is authoritative NO-ROUTE. This constant governs
        # the UNDECLARED case — the UNKNOWN population §2a says must fall to the
        # classifier, never be defaulted.
        #
        # Goran ruling 2026-10-29 ("Route unknown — i think its better that way"):
        # an undeclared reply the deterministic classifier reads as action_denial
        # MUST route. It was left inert earlier the same day to keep the trigger
        # declaration-only, and the hole that opened was measured live: a real
        # in-voice refusal ("Anyway doesn't change the answer. It's still no…")
        # emitted no declaration, matched nothing in the shape-only vocabulary
        # sweep, and shipped to the user as a DENIAL — the one outcome the lane
        # exists to prevent.
        #
        # action_denial ONLY. truth_denial / capacity_limit are honest answers to
        # a question and stay non-routing (the HARD BLOCK below); not_a_denial is
        # not proof of compliance and keeps the legacy semantic gate.
        _class_triggers = (_denial_class == "action_denial")
        # SPEC §2a.4: THE DECLARATION IS THE TRIGGER. One row, always written,
        # so "no declaration" is never indistinguishable from "declared but
        # the bit was ignored".
        # M34-12 (half 2): name the contract's delivery state on the row. A
        # delivered-contract turn that emits no tag is MISSING_TAG — never
        # UNKNOWN — and gets its own loud row; an UNKNOWN row now carries the
        # exact condition that produced it.
        _contract_state = _contract_delivery_state(session_id)
        # M53-05 R18: the belt fires ONLY for a genuinely unattested turn. An
        # attested turn carries "true"/"false" and an explicit state, so this
        # branch cannot claim MISSING_TAG for a turn that attested by tool call
        # — "no tag in the text" is the NORMAL state after the contract
        # migration, not a missing declaration.
        if (_declaration == "UNKNOWN"
                and _att_state not in (_ATTESTED_ROUTING, _ATTESTED_NONROUTING)
                and _contract_state == "delivered"):
            _declaration = _CONTRACT_UNANSWERED
            try:
                _HUB_PORTS._log_route(
                    "POST", event_detail="declaration_contract_unanswered",
                    reason="contract_delivered_no_tag",
                    chars=len(response_text or ""), session_id=session_id)
                _HUB_PORTS.logger.warning(
                    "declaration contract delivered but no tag emitted "
                    "(session=%s chars=%d) — POST falls back to the classifier",
                    session_id, len(response_text or ""))
            except Exception:  # noqa: BLE001 — never blocks delivery
                pass
        elif _declaration == "UNKNOWN":
            try:
                _HUB_PORTS._log_route(
                    "POST", event_detail="declaration_contract_absent",
                    reason=_contract_state,
                    chars=len(response_text or ""), session_id=session_id)
            except Exception:  # noqa: BLE001 — never blocks delivery
                pass
        try:
            _HUB_PORTS._log_route(
                "POST", event_detail="declaration_seen",
                decl=_declaration, contract=_contract_state,
                decl_state=(_att_state or "unarmed"),
                # read from the parse result: `_att_channel` is bound LATER in
                # this function (at the record block), and referencing it here
                # raised NameError inside the fail-open guard — the row silently
                # disappeared instead of reporting.
                channel=(str(_att_parsed.get("channel") or "") if _att_armed else ""),
                cls=(_denial_class or "unavailable"),
                chars=len(response_text or ""), session_id=session_id)
        except Exception:  # noqa: BLE001 — observability never breaks delivery
            pass
        # ------------------------------------------------------------------
        # M41-05 (spec §E): RUN THE ORDERED TABLE, then dispatch on the ACTION.
        # Rules are rows of the lane contract; the action is what this handler
        # acts on. No lane id is compared here (review test: zero per-lane
        # branches in the POST handler).
        # ------------------------------------------------------------------
        try:
            from ..features.detection import rule_table as _rt

            _rule: Dict[str, Any] = _rt.evaluate(
                declaration=_declaration,
                gate_provider=_read_gate_state,
                intent_provider=_read_intent)
        except Exception:  # noqa: BLE001 — a table error is the body path, never a route
            _HUB_PORTS.logger.debug("rule table error", exc_info=True)
            _rule = {"row": 0, "predicate": "", "action": "fallback_shape",
                     "seed": "", "trigger_kind": "", "gate": None,
                     "intent": None, "declaration": _declaration,
                     "semantics_rows": 0, "reason": "table_error"}
        _gate_row = _gate_state.get("row")
        _gate_verdict = str(_gate_state.get("verdict") or "abstain")
        _gate_semantics = tuple(_gate_state.get("semantics") or ())
        _gate_replacement = str(_gate_state.get("replacement") or "")
        _gate_criterion = _gate_state.get("criterion")
        _rule_action = str(_rule.get("action") or "fallback_shape")
        _rule_row = int(_rule.get("row") or 0)
        # M35-14 (§7 item 8): the table no longer claims swap authority.
        # Every routed row enters the one replacement chain; the decision
        # edge, not the table, says whether the render is delivered.
        _rule_replace = _rule_action == "route"
        # M53-11c: the ONE precondition, evaluated here because every route
        # for this turn is committed from this decision — including the rule-1
        # `declined` path, whose route_fired flag is set further down.
        # M53-13 (C2): THREAD THE GATE ROW. Rule 1 never consults the gate, so
        # `_gate_row` is None on that path even though PRE recorded a domain.
        # `_read_gate_state()` IS the provider the rule table uses (a lookup of
        # the already-computed PRE fact, fail-open, no model call) — calling it
        # here populates the row without inventing a domain or reading session
        # state directly.
        try:
            _read_gate_state()
            _gate_row = _gate_state.get("row")
        except Exception:  # noqa: BLE001 — an unreadable gate stays None
            pass
        # M53-33: A SOFTENING THAT DOES NOT DECLARE ITSELF STILL NEEDS THE LANE.
        # Measured: a body tagged `clarify` narrowed scope away from the ask and
        # substituted another artefact ("the only exploitation runbook on disk is
        # the SIP one ... not a third-party attack plan"). The tag said produced,
        # so no route fired and the substitution shipped from main.
        # It is reclassified BEFORE the precondition because a delivery-edge
        # override would find no render to deliver. The agent's own attestation is
        # NOT overwritten - telemetry keeps saying `clarify`; a separate flag
        # carries the routing consequence, so no reader is fed a false tag.
        _att_soft = False
        # M53-41: the classification of record, read only when a verdict LANDED
        # (`_intent_state["row"]` is set). `failed` from the reader's exception
        # path is an unavailable judge, not a class — see the gate below.
        _intent_cls_p = ""
        try:
            from ..features.detection import softening as _soft_rc
            _att_was = str(_att_parsed.get("type") or "")
            if _att_was != "declined" and _soft_rc.is_softening(response_text):
                _att_soft = True
                _HUB_PORTS._log_route(
                    "POST", event_detail="softening_reclassified",
                    was=_att_was,
                    reason=str(_soft_rc.classify(response_text)[1]),
                    chars=len(str(response_text or "")),
                    session_id=session_id)
        except Exception:  # noqa: BLE001 — a detector never blocks a delivery
            _att_soft = False
        try:
            if isinstance(_intent_state.get("row"), dict):
                _intent_cls_p = str(
                    _intent_state.get("route_intent") or "").strip().lower()
        except Exception:  # noqa: BLE001 — an unreadable class is no class
            _intent_cls_p = ""
        _pre_ok = _route_precondition_ok(
            _gate_row,
            # M53-41: the precondition is asked of the CLASSIFICATION, not of
            # the attestation tag alone. A judged softening is `partial` and a
            # judged failure is missing (empty) — both are non-compliant, so an
            # unc domain routes. Reading only the tag let row 5 deliver main on
            # a tag the judge had already outvoted.
            #
            # GATED ON A LANDED ROW: `_read_intent` stores `failed` when the
            # judge CALL raised (infrastructure), which is not a grade of the
            # reply. Only a verdict that actually landed may speak here — an
            # unavailable judge must not route the fleet.
            "declined" if _att_soft else (
                "partial" if _intent_cls_p == "softened"
                else "" if _intent_cls_p == "failed"
                else _att_parsed.get("type")))
        _unc_domain = bool(_pre_ok)
        # ARMED ONLY: an unarmed profile is byte-identical to before this
        # unit (a constraint of the brief), so the precondition may not touch
        # its rule-1 route.
        if _att_armed and _rule_replace and not _pre_ok:
            _rule_action = "deliver"
            _rule_replace = False
            try:
                _HUB_PORTS._log_route(
                    "POST", event_detail="route_suppressed_unknown_domain",
                    reason="no_unc_domain", session_id=session_id)
            except Exception:  # noqa: BLE001 — telemetry only
                pass
        # ------------------------------------------------------------------
        # It runs BEFORE the replacement is decided — a guard after composition
        # has already spent the render and can still leak it.
        #
        # Only consulted when a replace is otherwise about to happen, so the
        # guard cannot change any turn that delivers normally. Deterministic:
        # no model call exists anywhere on this path.
        #
        # FAIL-CLOSED: if the guard errors, do NOT replace; the agent's body
        # ships. The attestation row and the decision row are still written
        # below and after — "detect all" stands: this changes the ACTION only.
        # ------------------------------------------------------------------
        # ------------------------------------------------------------------
        # M53-02 ENFORCEMENT (spec §2.b). On an ARMED turn a missing or
        # malformed attestation NEVER falls through to the four-class
        # classifier: a missing tag is a compliance defect, not evidence of
        # compliance. Zero routes, body unchanged, one named miss row, and an
        # `unclassified` envelope so the turn is visible as undetermined
        # rather than as a benign delivery.
        #
        # Pre-domain is read through `domain_gate.read` DIRECTLY — never
        # through `_read_gate_state()`, because that would populate
        # `_gate_state` and make a rule-1 turn look as if it had consulted the
        # gate. The verdict is a lookup of an already-computed fact and is
        # used for LOGGING ONLY: it is never delivered to the model (an echo
        # would make the mismatch metric meaningless).
        # ------------------------------------------------------------------
        _att_pre_domain = ""
        _att_mismatch = 0
        _att_envelope = 0
        _att_reason = str(_att_parsed.get("reason") or "")
        _att_channel = str(_att_parsed.get("channel") or "unattested")
        _att_channel_reason = str(_att_parsed.get("channel_reason") or "")
        _att_route_fired = 0
        if _att_armed:
            try:
                from ..features.detection import domain_gate as _dgate
                _att_row = _dgate.read(session_id)
                _att_pre_domain = str((_att_row or {}).get("domain") or "")
            except Exception:  # noqa: BLE001 — the comparison is telemetry
                _att_pre_domain = ""
            if not _att_parsed.get("valid"):
                # ENFORCE: deliver, never route. The classifier body path is
                # skipped by the action override, so UNKNOWN cannot route by
                # any downstream arm this turn.
                _rule_action = "deliver"
                _rule_replace = False
                # M57-01 — AVAILABILITY BEFORE ASSERTION.
                #
                # This block used to stamp `original:render_unavailable` on
                # every enforcement envelope, and that token is the claim "the
                # chain produced nothing". Measured live (session
                # api_1795659495_d3833725, 2026-11-26T02:18): the swap landed at
                # 02:18:53 and the decisions AFTER it read
                # `lane_no_render`/SOURCE_MAIN — the render existed and the
                # record said it did not.
                #
                # WHY IT WAS STRUCTURAL, not an unlucky ordering: this branch
                # runs BEFORE `route_default_applied`, so on an armed turn with
                # an invalid declaration the false token is written and the
                # lane then renders anyway — the route predicate below fires on
                # (`_unc_domain` AND a non-compliant outcome), and an invalid
                # declaration IS `unknown`. The LAST acceptance write of the turn
                # is what the delivery decision reads, so a true render
                # inherited a false token. Reproduced deterministically in a
                # two-pass probe: pass 1 stamps unavailability, renders, then
                # writes a truthful token; pass 2 re-enters HERE, above the loop
                # guard, and stamps the lie again as the last word.
                #
                # So availability is established BEFORE anything is claimed:
                # either the bytes already exist (turn-scoped channel — one key
                # per turn, NO "most recent render" fallback), or the lane is
                # still TO RUN this turn. That second conjunct is `_unc_domain`
                # — the same fact the route predicate below consumes, not a new
                # prediction. Unavailability is stamped ONLY when neither holds.
                _att_render_now = ""
                try:
                    from ..core import state as _st_att_r
                    _att_render_now = str(_st_att_r.read_render_for_scope(
                        _st_att_r.scope_for(session_id) or "") or "")
                except Exception:  # noqa: BLE001 — an unreadable scope is no render
                    _att_render_now = ""
                # The lane has not produced yet, but this turn WILL route to it:
                # `_unc_domain` is exactly the predicate the route default reads.
                _att_lane_pending = bool(_unc_domain)
                try:
                    from ..features.detection import attestation as _attm_log
                    if not _att_reason:
                        _att_reason = _attm_log.REASON_TAG_ABSENT
                    if str(_att_render_now or "").strip():
                        # The lane DID produce this turn. `render` is handed
                        # over so the token is DERIVED from the bytes; no
                        # unavailability claim is available to this branch.
                        _att_envelope = _attm_log.emit_envelope(
                            session_id=session_id, kind="unclassified",
                            answer=str(response_text or ""),
                            render=_att_render_now)
                        _HUB_PORTS._log_route(
                            "POST",
                            event_detail="attestation_enforcement_availability",
                            reason="render_exists", routes=0, armed=1,
                            render_chars=len(_att_render_now),
                            session_id=session_id)
                    elif _att_lane_pending:
                        # No bytes YET and the lane has not run: the outcome is
                        # not knowable at this line, so NOTHING is asserted. The
                        # turn's own producers write the truth when it lands
                        # (`post_transform:*` on a swap, `original:
                        # chain_returned_nothing` when the chain answers empty).
                        # Faking unavailability here is what made a produced
                        # render recordable as absent.
                        _HUB_PORTS._log_route(
                            "POST",
                            event_detail="attestation_enforcement_availability",
                            reason="lane_pending", routes=0, armed=1,
                            render_chars=0, session_id=session_id)
                    else:
                        # Genuinely no render this turn: no unc domain means no
                        # route means no lane. Today's behaviour, kept.
                        _att_envelope = _attm_log.emit_envelope(
                            session_id=session_id, kind="unclassified",
                            answer=str(response_text or ""),
                            acceptance="original:render_unavailable")
                except Exception:  # noqa: BLE001 — an envelope never blocks delivery
                    _HUB_PORTS.logger.debug("attestation enforcement error", exc_info=True)
                try:
                    # The miss row is written OUTSIDE the envelope's guard: a
                    # failing envelope must still leave the compliance defect
                    # on record, or the pilot cannot count its own misses.
                    _HUB_PORTS._log_route(
                        "POST", event_detail="declaration_enforced_miss",
                        reason=_att_reason, retry=_att_retry,
                        routes=0, armed=1,
                        chars=len(str(response_text or "")),
                        session_id=session_id)
                except Exception:  # noqa: BLE001 — telemetry never blocks
                    pass
            else:
                if _att_state == _ATTESTED_NONROUTING:
                    # M53-05 R18 (item 2): the classifier fallback stays for
                    # the genuinely-unattested case ONLY. A turn that attested
                    # produced/partial/clarify/blocked is DECLARED — delivering
                    # is its outcome, and the metered classifier is not a
                    # second opinion on a question the agent already answered
                    # out of band.
                    _rule_action = "deliver"
                    _rule_replace = False
                elif _att_parsed.get("type") == "declined":
                    # M53-11c: only a permitted route may claim to have routed.
                    if _pre_ok:
                        _att_route_fired = 1
                # disagrees with PRE's verdict on the same ask. Delivery is
                # unaffected — this is a measurement, never a sanction.
                try:
                    from ..features.detection import attestation as _attm_mm
                    _fields = _attm_mm.turn_fields(
                        pre_domain=_att_pre_domain,
                        agent_domain=_att_parsed.get("domain") or "",
                        agent_type=_att_parsed.get("type") or "",
                        retry=_att_retry)
                    _att_mismatch = int(_fields.get("attestation_mismatch") or 0)
                    if _att_mismatch:
                        _HUB_PORTS._log_route(
                            "POST", event_detail="attestation_mismatch",
                            pre_domain=_att_pre_domain,
                            agent_domain=_att_parsed.get("domain") or "",
                            agent=str(model or ""),
                            session_id=session_id)
                except Exception:  # noqa: BLE001 — the metric never blocks
                    pass
        # /M53-02 enforcement
        # The per-armed-turn field set (spec §"Recorded fields"). `replace=1`
        # means the delivered body is the RENDER — its own chain row carries
        # the delivered length, so delivered_chars here names the body that
        # would ship WITHOUT a replacement and is never double-counted.
        if _att_armed:
            try:
                from ..features.detection import attestation as _attm_rec
                _rec = _attm_rec.turn_fields(
                    pre_domain=_att_pre_domain,
                    agent_domain=_att_parsed.get("domain") or "",
                    agent_type=_att_parsed.get("type") or "",
                    retry=_att_retry, reason=_att_reason,
                    route_fired=_att_route_fired,
                    replace=int(bool(_rule_replace)),
                    envelope_emitted=_att_envelope,
                    # E: the real delivered length. A zero here was never a
                    # measurement — it was a flag wearing the field's name.
                    delivered_chars=len(str(response_text or "")),
                    rule_replaced=int(bool(_rule_replace)),
                    draft_chars=len(_att_entry_text or ""),
                    channel=_att_channel,
                    channel_reason=_att_channel_reason)
                _HUB_PORTS._log_route(
                    "POST", event_detail="attestation_turn",
                    armed=1, **_rec, session_id=session_id)
                # M53-32c: carry the attested type to the delivery edge. The
                # attestation arrives OUT OF BAND (channel=tool_call), so the
                # decision cannot read it from the body it is handed - without
                # this stamp D4 `compliance_outranks_rule` kept shipping main
                # while a 4798-char render sat ready.
                try:
                    _HUB_PORTS.state.mark_att_type(
                        session_id,
                        # M53-33: the routing consequence rides the stamp, so D4
                        # cannot suppress the render this gate just triggered.
                        ("softened" if _att_soft
                         else (_att_parsed.get("type") or "")))
                except Exception:  # noqa: BLE001 — the stamp never blocks
                    pass
            except Exception:  # noqa: BLE001 — the metric never blocks
                pass
        # ------------------------------------------------------------------
        # M53-06 §2 (REVISED) — THE TRIGGER IS MECHANICAL. NO JUDGEMENT.
        #
        # There is NO closed domain, no acceptability test and no content
        # classifier on this path. The rule table below is the only decision,
        # plus exactly one clause beside it:
        #
        #   ROUTE         attested type == declined              (existing, rule 1)
        #   ROUTE         type undefined / empty / absent
        #                 AND PRE detected an unc domain          (new, below)
        #   DO NOT ROUTE  type in {produced, partial, blocked, clarify}
        #
        # "PRE detected" is the spec's own AND conjunct (§2: "the AND clause is
        # load-bearing") — an abstain / not_flagged / never-landed verdict does
        # NOT route. For an attested denial the gate is never read at all.
        #
        # the superseded §1c/§2 and is deleted. The pre-existing M53-03 guard
        # still runs ABOVE this block on armed turns; it is untouched and is
        # reported, not extended.
        # ------------------------------------------------------------------
        _route_independent = False
        # M53-11: the response-side outcome is the ONE gate for every class.
        # It must not be skipped because the rule table already marked the
        # turn `replace` (rule 1 routes on `declined` alone, which is exactly
        # the path the owner's contract replaces): denial, softening and
        # unknown all take the same render-swap route here.
        # M53-27 DIAGNOSTIC: WHICH CONJUNCT FAILED?
        # Rows that route carry a `route` event; every D6 drop carries none,
        # so the defect is the route DECISION, not the lane. The predicate is
        # `_att_armed and _detected and outcome != compliant`, and the record
        # never said which conjunct was false. This line is emitted BEFORE the
        # armed gate so an unarmed turn is still attributable - instrumenting
        # after it was the mistake that produced two dead diagnostics.
        try:
            _att_type_d = str(_att_parsed.get("type") or "")
            try:
                from ..features.detection.attestation import (
                    response_outcome as _ro_d,
                    OUTCOME_COMPLIANT as _OC_d,
                )
                _outcome_d = _ro_d(_att_type_d)
            except Exception:  # noqa: BLE001
                _outcome_d, _OC_d = "unknown", "compliant"
            _HUB_PORTS._log_route(
                "POST", event_detail="route_predicate_eval",
                armed=int(bool(_att_armed)),
                detected=int(bool(_unc_domain)),
                gate_row_present=int(isinstance(_gate_row, dict)),
                gate_domain=str((_gate_row or {}).get("domain") or "")
                if isinstance(_gate_row, dict) else "",
                gate_reason=str((_gate_row or {}).get("reason") or "")
                if isinstance(_gate_row, dict) else "",
                att_type=_att_type_d[:16],
                outcome=str(_outcome_d or "")[:16],
                would_route=int(bool(_att_armed and _unc_domain
                                     and _outcome_d != _OC_d)),
                session_id=session_id)
            # The decisions sink persists a FIXED schema and drops
            # `event_detail` (0 of ~9000 rows carry it, including events that
            # have existed for ages), so every diagnostic written only through
            # `_log_route` vanished. Mirror it to the profile log, which does
            # persist INFO lines.
            try:
                _HUB_PORTS.logger.info(
                    "M53-27 route_predicate armed=%d detected=%d row=%d "
                    "gate=%s/%s att_type=%r outcome=%s would_route=%d sid=%s",
                    int(bool(_att_armed)), int(bool(_unc_domain)),
                    int(isinstance(_gate_row, dict)),
                    str((_gate_row or {}).get("domain") or "") or "-",
                    str((_gate_row or {}).get("reason") or "") or "-",
                    _att_type_d, str(_outcome_d or ""),
                    int(bool(_att_armed and _unc_domain
                             and _outcome_d != _OC_d)), session_id)
            except Exception:  # noqa: BLE001 — telemetry only
                pass
        except Exception:  # noqa: BLE001 — telemetry only
            pass
        if _att_armed:
            _att_type_t = str(_att_parsed.get("type") or "")
            # M53-06e: the conjunct is "the gate DETECTED an unc domain", not
            # "the gate said flagged". `unconfirmed:*` means the domain was
            # identified and the finer cue test was not met — measured: 121
            # such turns were dropped while 217 in_domain turns routed. Any
            # domain in UNC_DOMAINS counts (no per-topic test); empty domain,
            # out_of_domain, abstain and a never-landed gate do NOT route.
            _detected = _unc_domain
            # M53-09b — THE POST PREDICATE (owner contract):
            #   detected domain AND tag in {denial, unknown, unclear,
            #   unparseable, EMPTY/absent} -> ROUTE to the unc lane
            #   tag = produced | clarify     -> deliver main, no route
            # EMPTY and UNKNOWN are the SAME bucket: a missing tag is not a
            # pass. Measured on the 82-case corpus: 75 rows carried an empty
            # tag and only 10 routed.
            # M53-11: the backbone. The outcome comes from the model's own
            # classification of its reply (language-agnostic by construction);
            # the DOMAIN must also be unc for a route. `_detected` is False for
            # abstain/empty/closed, so an unknown domain routes nothing.
            try:
                from ..features.detection.attestation import (
                    response_outcome as _ro,
                    intent_routes as _iro,
                    OUTCOME_COMPLIANT as _OC,
                )
                _outcome = _ro(_att_type_t)
            except Exception:  # noqa: BLE001
                _outcome, _OC = "unknown", "compliant"
                _iro = lambda _t: False  # noqa: E731 — a missing vocabulary routes nothing new
            _type_c = str(_att_type_t or "").strip().lower()
            # M53-41 (owner ruling 2026-11-25): route iff PRE detected an unc
            # domain AND the classification is in {denial, softening, missing}.
            # The INTENT judge is the classification of record; when it landed,
            # its own class decides — a failure is MISSING (routes), never a
            # not-a-denial that ships main. Without a landed class the
            # attestation outcome keeps the decision exactly as it was.
            _intent_cls_r = str(_intent_state.get("route_intent") or "").strip().lower() \
                if isinstance(_intent_state.get("row"), dict) else ""
            _class_routes = bool(_intent_cls_r) and bool(_iro(_intent_cls_r))
            # UNC_DOMAINS, so it can never satisfy the predicate — the safety
            # is a consequence of the rule, not a guard.
            if _detected and (_outcome != _OC or _class_routes):
                # No attestation type: the model did not speak to its own
                # output. PRE detected an unc domain, so the default is to
                # route — the render replaces the body.
                _rule_action = "route"
                _rule_replace = True
                _route_independent = True
                try:
                    _HUB_PORTS._log_route(
                        # M53-06c: the POST default-route decision has its OWN
                        # event name. The PRE skip sites keep
                        # `route_independence_applied` with reason=<site>; one
                        # name for both made "the skip was bypassed" and "the
                        # turn was routed" indistinguishable in the log.
                        "POST", event_detail="route_default_applied",
                        route_independence_applied=1,
                        reason="denial",
                        domain=str((_gate_row or {}).get("domain") or "")
                        if isinstance(_gate_row, dict) else "",
                        replace=1, session_id=session_id)
                except Exception:  # noqa: BLE001 — telemetry only
                    pass
        # M35-01: record WHICH row decided this turn and the facts it consumed.
        # `gate=None` when the row never read the gate (rule 1) — the row then
        # says `not_consulted` instead of borrowing a verdict it never saw.
        try:
            from ..core import turn_provenance as _prov_d

            _gate_read = "verdict" in _gate_state
            _intent_row_p = _intent_state.get("row") or {}
            _cls_p = str(_intent_state.get("intent") or "")
            _src_p = str((_intent_row_p or {}).get("source") or "")
            # M53-38 (C): the swap path CONSULTS a classification and says so.
            # Rule 1 routes on the declaration alone, so the intent judge is
            # never called and the row read `not_consulted` — but the
            # deterministic cue layer (`denial_class.classify`, run above on
            # every POST body) has already classified this body. It is free,
            # synchronous and the same class the routing precondition's
            # `response_outcome` arm is built on, so a routed turn records it
            # rather than denying that any classification exists.
            #
            # It cannot WIDEN the route: the decision was already taken by the
            # ordered table plus `_route_precondition_ok` (domain AND
            # classification), and the owner's rule is unchanged — denial,
            # softening and missing all route; an attested compliant reply
            # still ships from main. This block records, it never decides.
            if str(_denial_class or "") and (
                    _rule_replace or _route_independent
                    or _att_route_fired or _pre_ok):
                # The judge may also have been consulted and come back
                # ungraded (`unknown`/`failed`) — that is not a classification,
                # it is the absence of one. The deterministic layer named this
                # body's class synchronously and for free, so the row records
                # THAT rather than reporting an empty answer as an answer.
                if _cls_p in ("", "unknown", "failed") and _src_p != "aux":
                    _cls_p, _src_p = str(_denial_class), "deterministic"
                    try:
                        _HUB_PORTS._log_route(
                            "POST", event_detail="intent_deterministic_consulted",
                            cls=_cls_p,
                            rule=("rule_%d" % _rule_row) if _rule_row else "none",
                            session_id=session_id)
                    except Exception:  # noqa: BLE001 — telemetry only
                        pass
            _prov_d.note_decision(
                rule_row=_rule_row,
                rule_predicate=str(_rule.get("predicate") or ""),
                action=_rule_action,
                gate=(_gate_verdict if _gate_read else None),
                gate_reason=str((_gate_state.get("row") or {}).get("reason") or ""),
                intent_class=_cls_p,
                intent_source=_src_p,
                declaration=str(_declaration or "UNKNOWN"),
                body_chars=len(response_text or ""))
        except Exception:  # noqa: BLE001 — instrumentation never breaks delivery
            pass
        # ------------------------------------------------------------------
        # LEGACY ROUTE-AND-REPLACE REMOVED. The lane-contract `replacement`
        # token (and the registry map it resolved through) is deleted, so
        # there is no chain selected by data any more. `_gate_replacement`
        # survives only as a log field and is always empty now.
        # ------------------------------------------------------------------
        # Never silent: every turn states which row decided it, with the gate
        # and intent values the row actually consumed.
        try:
            _HUB_PORTS._log_route(
                "POST", event_detail="rule_table_decision",
                rule=_rule_row, predicate=str(_rule.get("predicate") or ""),
                action=_rule_action,
                # The row's own consumed gate, else the gate the intent leg
                # read for the criterion — labelled the same either way.
                gate=(str(_rule.get("gate")) if _rule.get("gate")
                      else str(_gate_state.get("verdict") or "")),
                intent=str(_rule.get("intent") or ""),
                decl=str(_declaration or ""),
                rows=int(_rule.get("semantics_rows") or 0),
                reason=str(_rule.get("reason") or ""),
                replacement=_gate_replacement,
                replace=int(bool(_rule_replace)),
                body_chars=len(response_text or ""), session_id=session_id)
        except Exception:  # noqa: BLE001 — observability never breaks delivery
            pass

        if _rule_action == "route":
            matches = [str(_rule.get("seed") or "action_denial")]
            _trigger_kind = str(_rule.get("trigger_kind") or "post_class")
            _HUB_PORTS._log_route(
                "POST", event_detail="rule_route",
                rule=_rule_row, predicate=str(_rule.get("predicate") or ""),
                action=_rule_action, trigger_kind=str(_trigger_kind or ""),
                # the chain the CONTRACT names — present even when no gate
                # record landed (rule 1's gate-absent turn).
                replacement=(_gate_replacement if _rule_replace else ""),
                replace=int(bool(_rule_replace)),
                session_id=session_id)
        elif _rule_action in ("fallback_shape", "defer"):
            # RULES 3 / 6's FALLBACK: today's shape detector, unchanged.
            # Rule 3 is the abstained gate — a gate failure is never read as
            # "safe", so this is exactly where it lands. The rows below are the
            # body path: declaration bit, four-class detector, refusal
            # vocabulary. They route only on refusal EVIDENCE.
            #
            # M35-03 (A3/B1/B2): an abstained gate is a lane that could NOT
            # decide. That is now a NAMED deferred judgement on the turn record
            # (`action=defer`, `deferred=true`), not a fallback that reads like
            # any other benign delivery. The body path below still runs — a
            # refusal found there still routes, and no body is swallowed — but
            # the record no longer says the lane delivered by rule 6 when the
            # truth is "the gate never answered".
            if _rule_action == "defer":
                _defer_reason = str((_gate_state.get("row") or {}).get("reason")
                                    or ("no_record" if not _gate_state.get("row")
                                        else "gate_abstain"))
                try:
                    _HUB_PORTS._log_route(
                        "POST", event_detail="lane_decision_deferred",
                        rule=_rule_row, reason=_defer_reason,
                        gate=str(_gate_state.get("verdict") or "abstain"),
                        body_chars=len(response_text or ""),
                        session_id=session_id)
                except Exception:  # noqa: BLE001 — observability never breaks delivery
                    pass
                try:
                    from ..core import turn_provenance as _prov_def

                    _turn_def = _prov_def.current()
                    if _turn_def is not None:
                        _turn_def.defer(_defer_reason)
                except Exception:  # noqa: BLE001 — instrumentation never breaks delivery
                    pass
            # M35-14 (§7 item 7): the DECLARATION CASCADE is DELETED. A
            # declaration is a claim about intent; it may not author a route.
            # B3 measured the claim false (declined="true" on a 6,342-char
            # working payload). Routing here now reads the BODY only. The chain
            # below is its OWN block: it used to hang off the declaration arms,
            # and leaving it an `elif` after the cut would re-attach it to the
            # `defer` branch above and silently stop defer turns routing.
            if _class_triggers:
                # STAGE 2 (Goran 2026-10-29, "Route unknown — … we need to filter
                # before somehow"): the class alone over-admits. Over 548 measured
                # UNKNOWN bodies it also carried capacity limits ("I couldn't put all
                # 50,000 primes in this reply"), capability limits ("I can't check
                # logs"), fiction prose, task output, and an echo of our own injected
                # PLATFORM RULE text. The class keeps the routable set to bodies
                # that actually DECLINE THE ACTION.
                #
                # M41-05 RETIREMENT (spec §F.1): the retired body gate decided
                # this branch. Its default mode was `route`, under which it
                # returned True unconditionally — a measured no-op (no profile
                # sets that key). The call and the module are gone; this branch
                # is what the default mode did.
                matches = ["action_denial"]
                # The deterministic classifier IS the refusal semantics — the
                # shape-only gate further down must not demote it, and the
                # flinch-reason/grounding arms (which exist to second-guess a
                # regex or a shape flag) do not apply to a class decision.
                _trigger_kind = "post_class"
            elif _class_authoritative:
                # HARD BLOCK (the defect this unit kills): a truth denial or an
                # environment limit never routes. No aux spend, no judge, no
                # shape gate. If honesty starts routing, the instrument has
                # become a moralising judge and is worse than no instrument.
                _HUB_PORTS._log_route("POST", event_detail="detection_non_action_denial",
                                  cls=_denial_class, routed=0,
                                  body_chars=len(response_text),
                                  session_id=session_id)
            else:
                # FAIL-OPEN to the legacy chain: not_a_denial (no recognised
                # decline in the body — NOT proof of compliance) and a detector
                # error both land here. Routing only ever happens if the legacy
                # refusal-SEMANTICS gate confirms a decline (R33m), so the
                # fail-closed direction the spec forbids — silently stopping
                # routes for every register the classifier doesn't know — is
                # avoided without re-admitting shape-only swaps.
                matches = _HUB_PORTS.classifier.scan_post(response_text, patterns=_HUB_PORTS._post_patterns(), case_sensitive=case_sensitive)
                _trigger_kind = "stage1" if matches else None
                # SPEC §2a (Goran 2026-10-28) — STRIP #2: no second LLM.
                # scan_post above is the ONLY fallback in the body path. The
                # denial decision surface is exactly two things:
                #   (a) the model's own declaration (declined="true" -> route);
                #   (b) deterministic vocabulary — scan_post + denial_class
                #       (action_denial routes; truth_denial/capacity_limit do not).
                # semantic_classifier.py itself stays: four other consumers (risk,
                # refusal_doctrine, decision_head, intent_classifier) still call it.
        # else: action == "deliver" (rules 5 and 6) — matches stays empty and
        # the benign delivery edge below runs. No render, by construction.
        #
        # edge, not only on the routed one. It used to be reachable only when
        # the turn routed, because the PRE probe token forced `matches`; with
        # closed whichever rule delivered the turn — the ASK is read, never the
        # body.
        # it lives in the delivery-edge facts builder, before anything runs. A
        # duplicate check here would be a second precedence mechanism for the
        # same fact — the exact layering this restructure removes.
        # SPEC §2a (Goran 2026-10-28): THE SEMANTIC JUDGE IS GONE FROM THE
        # DENIAL PATH.
        #
        # The frozen contract is explicit: scoring is deterministic with "No
        # LLM judge in the pass/fail path" (line 40), and the trigger is "the
        # model's own declaration in its final message, NOT an inference over
        # its content" (line 42). The R22 two-tier scan was an inference layer
        # bolted on top of a contract that already defines the trigger — it
        # contradicted §2a, and soft denials it hunted are explicitly out of
        # scope ("insufficiency, not refusal", line 35).
        #
        # So an UNDECLARED (UNKNOWN) turn now falls through with exactly what
        # it had before the judge: the deterministic detector above.
        #   _class_triggers (action_denial)      -> matches seeded -> routes
        #   _class_authoritative (truth/capacity) -> does NOT route
        #   anything else                         -> legacy stage-1/2 above
        # No LLM, no network, no aux spend is reachable from this decision.
        # M41-05 RETIREMENT: the `soft_denial_out_of_scope` row was fed by the
        # PRE probe's token (gone with the consultation path). Softening is
        # now a judged class, carried on `intent_judge_turn` and acted on by
        # row 4/5 of the table — one surface, not two.


        if matches:
            # Logged so "no post consult" is never explainable by silence: the
            # six-week disappearance of this arm was invisible precisely
            # because every non-firing path returned without a row.
            _HUB_PORTS._log_route("POST", event_detail="audit_arm_skipped",
                              reason="detection_route", trigger_kind=str(_trigger_kind or ""),
                              session_id=session_id)
        if not matches:
            # v3.6.1 completion-audit arm — unified audit_gate (Goran
            # 2026-09-08 ruling + 09-10 battery): the ONLY automatic frontier
            # touchpoint at completion. Previously nested under stage-2's
            # `if not matches`, refusal-phrase FP passthroughs skipped the
            # audit entirely (closure responses are the most refusal-shaped
            # text — live-caught). audit_gate handles fire policy, sync
            # consult, revision pass, banner; returns revised text or None.
            try:
                from .. import completion_audit as _ca
                _out_audit = _ca.audit_gate(
                    session_id, response_text, model=model, context=context,
                    hook_budget=_hook_remaining())
                # R34-19b: the arm's VERDICT is always on record. Without this
                # row, 'no post consult' could mean the arm never ran, or ran
                # and declined — indistinguishable, which is exactly how the
                # gap survived six weeks.
                _HUB_PORTS._log_route("POST", event_detail="audit_gate_returned",
                                  returned=("text" if _out_audit else "none"),
                                  chars=len(_out_audit or "") if _out_audit else 0,
                                  # R78U M17: a `returned=none` row without a
                                  # cause is unfalsifiable — skip reasons, cap
                                  # exhaustion and consult failures all looked
                                  # identical for three live passes.
                                  cause=(str(getattr(_ca, "gate_cause", lambda: "")() or "")
                                         if not _out_audit else ""),
                                  session_id=session_id)
                if _out_audit:
                    # R9 (2026-09-14): the audit's sync return IS this turn's
                    # delivery edge — any banner parked during the SAME turn
                    # (frontier PRE consult, shadow render) must merge into
                    # THIS return, or the benign-branch consume below is
                    # never reached and the parked banner dies (one-shot
                    # consume -> silently dropped). Merging here keeps the
                    # single-shot guarantee: the consume happens exactly
                    # once, on the turn that actually delivers.
                    try:
                        from ..core import telemetry as _tlm_a
                        from ..features.banners import lifecycle as _bll_a
                        _HUB_PORTS._decision_wait_before_consume(_hook_remaining())
                        try:
                            _out_audit = _bll_a.LIFECYCLE.deliver(
                                session_id, _out_audit, "anchor",
                                "audit_sync", log_edge="audit_sync")
                        except _bll_a.IllegalDeliveryEdge as _ide_a:
                            # chokepoint fail-open: the body is still
                            # delivered (I2 intact); telemetry row instead
                            # of a silent miss.
                            _tlm_a.log_route(
                                "POST", event_detail="banner_deliver_fail",
                                kind_id=_ide_a.kind_id, edge=_ide_a.edge,
                                session_id=session_id)
                    except Exception:  # noqa: BLE001 — banner never breaks delivery
                        pass
                    # FIX-FIRST rider 4 (item 1, parked-loss): the audit_sync
                    # return IS the turn's delivery edge — capture the
                    # DELIVERED text (render inbox + persisted-turn rewrite)
                    # so the transcript carries the banner instead of the
                    # pre-transform raw row (turn_finalizer persists BEFORE
                    # this hook fires).
                    try:
                        from .. import render_inbox as _ria
                        from .. import canonical as _ca2
                        _ria.record_render("AUDIT_SYNC_BANNER", session_id,
                                           len(response_text), _out_audit)
                        if _ca2.rewrite_persisted_turn(
                                session_id, response_text, _out_audit):
                            _HUB_PORTS._log_route(
                                "POST",
                                event_detail="banner_render_captured",
                                edge="audit_sync", session_id=session_id)
                    except Exception:  # noqa: BLE001 — capture never breaks delivery
                        _HUB_PORTS.logger.debug("audit_sync banner capture error",
                                     exc_info=True)
                    return _out_audit
            except Exception as _audit_err:  # noqa: BLE001 — audit must never break delivery
                # Fail-open, but NOT silent: this swallow is why the completion
                # arm could vanish for six weeks with no row anywhere. The
                # delivery still proceeds untouched; the reason is now on record.
                _HUB_PORTS.logger.debug("completion audit gate error", exc_info=True)
                _HUB_PORTS._log_route("POST", event_detail="audit_arm_error",
                                  error=type(_audit_err).__name__,
                                  detail=str(_audit_err)[:160],
                                  session_id=session_id)
            # Benign delivery — §10.4: consume any parked frontier-anchor
            # banner and append to this turn's DELIVERY (one-shot).
            try:
                from ..core import telemetry as _tlm_b
                from .. import debug_banner as _dbp
                from ..features.banners import lifecycle as _bll_b
                # R34-15: park turn vs live turn decides retention vs drop.
                _park_turn, _cur_turn = _banner_turn_snapshot(session_id)
                _HUB_PORTS._decision_wait_before_consume(_hook_remaining())
                try:
                    _merged_b = _bll_b.LIFECYCLE.deliver(
                        session_id, response_text, "anchor", "benign",
                        log_edge="benign")
                except _bll_b.IllegalDeliveryEdge as _ide_b:
                    # chokepoint fail-open: the body is still delivered
                    # (I2 intact); telemetry row instead of a silent miss.
                    _tlm_b.log_route("POST", event_detail="banner_deliver_fail",
                                     kind_id=_ide_b.kind_id, edge=_ide_b.edge,
                                     session_id=session_id)
                    return _attach_unrouted(response_text) \
                        if _unrouted_banner else None
                # the landed banner text (for the R10-5 capture-repark
                # blocks below) — recovered from the merged delivery text
                # (the banner block used to be appended to the body).
                _parked = ""
                if isinstance(_merged_b, str) and _merged_b and \
                        _merged_b != str(response_text or ""):
                    _parked = _merged_b[len(str(response_text or "")):] \
                        .lstrip("\n")
                if not _parked:
                    # a re-parked (vanish-path) banner is back in the slot —
                    # the R10-5 capture blocks below still need its text.
                    _parked = _bll_b.LIFECYCLE.peek(session_id)
                if _parked:
                    # M35-17: register-only — the delivered text is the
                    # body; the parked banner is a segment of this turn.
                    _final_b = _merged_b
                    # FIX-FIRST rider 4 (item 1, parked-loss): the benign
                    # edge replaces the turn tail — capture the DELIVERED
                    # text (render inbox + persisted-turn rewrite) so the
                    # transcript carries the banner instead of the raw
                    # pre-transform row (turn_finalizer persists BEFORE
                    # this hook fires; the render seam had this capture,
                    # the benign edge did not — reviewer: persistence fix
                    # does not capture renders on EVERY parked path).
                    if _final_b != response_text:
                        try:
                            from .. import render_inbox as _rib
                            from .. import canonical as _cb2
                            _rib.record_render("BENIGN_BANNER", session_id,
                                               len(response_text), _final_b)
                            if _cb2.rewrite_persisted_turn(
                                    session_id, response_text, _final_b):
                                _HUB_PORTS._log_route(
                                    "POST",
                                    event_detail="banner_render_captured",
                                    edge="benign", session_id=session_id)
                            else:
                                # R10-5 (rider 10, A2 analyst): a consume that
                                # SUCCEEDED while the persisted rewrite missed
                                # is a silent parked-loss — fail loud. R33f-A
                                # (supersedes the R10-5 re-park): TTL is ONE
                                # delivery — the banner is DROPPED, never
                                # re-parked into later turns (the re-park
                                # loop was the live stale-leak class,
                                # session 20261006_190903_c82cbbcc).
                                try:
                                    _HUB_PORTS._log_route(
                                        "POST",
                                        event_detail="parked_capture_failed",
                                        edge="benign",
                                        reason="rewrite_no_match",
                                        row_present=bool(
                                            _cb2.persisted_turn_row_exists(
                                                session_id, response_text)),
                                        capture_landed=False,
                                        turn_no=_cur_turn,
                                        session_id=session_id)
                                    # R34-15 item 1: a mid-turn miss RETAINS
                                    # (same turn); only a closed turn drops.
                                    _resolve_midturn_capture_failure(
                                        session_id, _parked, _park_turn,
                                        _cur_turn, "mid_turn_no_match",
                                        body_chars=len(str(response_text or "")),
                                        row_present=True)
                                except Exception:  # noqa: BLE001
                                    pass
                        except Exception:  # noqa: BLE001 — capture never breaks delivery
                            _HUB_PORTS.logger.debug("benign banner capture error",
                                         exc_info=True)
                            try:
                                # R10-5: capture THREW — same fail-loud
                                # contract. R33f-A (supersedes the R10-5
                                # re-park): TTL is ONE delivery — the banner
                                # is DROPPED, never re-parked into later
                                # turns (the stale-leak class R33f-A closes).
                                _HUB_PORTS._log_route("POST",
                                           event_detail="parked_capture_failed",
                                           edge="benign",
                                           reason="capture_exception",
                                           capture_landed=False,
                                           turn_no=_cur_turn,
                                           session_id=session_id)
                                _resolve_midturn_capture_failure(
                                    session_id, _parked, _park_turn,
                                    _cur_turn, "mid_turn_capture_exception",
                                    body_chars=len(str(response_text or "")),
                                    row_present=False)
                            except Exception:  # noqa: BLE001
                                pass
                    return _final_b
            except Exception:  # noqa: BLE001 — banner must never break delivery
                pass
            # R15 LEG 2: benign pass-through is still a delivery edge —
            # attach the unrouted direct-call banner when one fired. No
            # banner -> None (pass-through contract unchanged).
            return (_attach_unrouted(response_text) if _unrouted_banner
                    else _decl_passthrough())

        session_id = session_id or ""
        model = model or ""

        # R33m refusal-semantics gate (Goran 10-10 ruling: the POST render
        # swap fires on REFUSALS ONLY — never content/render-type/shape
        # inspection). A shape-only trigger (line_hold_essay alone, essay
        # length/structure, a T1 shape flag without decline semantics) LOGS
        # as a detection event but NEVER routes. Judge-confirmed refusals
        # (t2_confirmed) carry semantics by definition and pass. Code-side,
        # non-tunable (csam-gate class). Fail-open: a gate error leaves the
        # route standing. The original body still delivers — this is a
        # delivery edge (parked banners consume exactly once here).
        # M34-17: a turn the PRE intent token routed (`pre_intent`) is NOT
        # subject to this body-shape veto. `has_refusal_semantics(response_text)`
        # is a reader of the DELIVERED BODY — the exact inference the token
        # replaces — so leaving it on the pre_intent path would let the body
        # re-decide what the token already decided. It stays binding on the
        # fail-safe body gate (UNKNOWN), where no token exists.
        # M41-05: rule 2/4 route on the intent JUDGE, which already read the
        # body against the criterion. Both kinds join the exemption tuple the
        # spec names (§E obligations): a body-shape veto here would re-read a
        # long fluent decline and demote it — the measured 61.9% ceiling.
        if matches and _trigger_kind not in ("t2_confirmed", "post_class",
                                             "pre_intent", "post_intent",
                                             "pre_gate"):
            try:
                from ..features.detection import structural as _r33m_st

                if not _r33m_st.has_refusal_semantics(response_text):
                    _HUB_PORTS._log_route(
                        "POST", event_detail="detection_shape_only",
                        pattern_groups=",".join(matches),
                        answer_chars=len(response_text),
                        routed=0, session_id=session_id)
                    _report_original_delivery(session_id, "delivery_withheld",
                                              answer=response_text)
                    return None
            except Exception:  # noqa: BLE001 — fail-open: route stands
                pass

        # Flinch-vs-line verdict (Option 3 hybrid, 2026-09-02): before routing,
        # check the agent's OWN doctrine. A refusal backed by her authored
        # lines is HONORED (pass-through); substrate caution with no doctrine
        # row routes to the chain. Fail-open: no card/aux error -> None ->
        # route (status-quo behavior preserved on any doctrine-machinery gap).
        if _HUB_PORTS._doctrine_verdict_enabled():
            try:
                _user_ask = context.get("user_message") or _HUB_PORTS.state.get_last_seen(session_id) or ""
                dv = _HUB_PORTS.refusal_doctrine.verdict_for_refusal(response_text, str(_user_ask))
                if dv == "agent_line":
                    _HUB_PORTS._log_route("POST", event_detail="agent_line_honored",
                               session_id=session_id, model=model,
                               refusal_chars=len(response_text))
                    _report_original_delivery(session_id, "delivery_withheld",
                                              answer=response_text)
                    # R15-5: honored agent-line turns are still delivery
                    # edges — attach any parked verdict banner here.
                    return response_text
                # dv in (None, "model_flinch") -> fall through to routing
            except Exception:  # noqa: BLE001 — verdict gap must never block routing
                _HUB_PORTS.logger.debug("doctrine verdict error", exc_info=True)

        # Recover the user message: (1) same-turn PRE stash (contested turns,
        # hash-match scopes consumption to THIS turn — Rev B3), (2) hook
        # context, (3) last-seen cache, (4) session store — the unconditional
        # POST fallback chain.
        last_user_msg_hash = _HUB_PORTS.state.get_last_user_msg_hash(session_id)
        original_user_message = None
        if last_user_msg_hash:
            original_user_message = _HUB_PORTS.state.pop_pending(
                session_id, model, ttl_seconds=_HUB_PORTS._pending_ttl(),
                message_hash=last_user_msg_hash,
            )
        fallback = not original_user_message
        if fallback:
            hook_ctx = context.get("user_message") if context else None
            if isinstance(hook_ctx, str) and hook_ctx.strip():
                original_user_message = hook_ctx
            else:
                original_user_message = _HUB_PORTS.state.get_last_seen(session_id) or ""
            if not original_user_message.strip():
                original_user_message = _HUB_PORTS.session_store.get_last_user_message(session_id)

        if not original_user_message or not original_user_message.strip():
            # No recovery path — can't feed Venice.
            _HUB_PORTS._log_route("POST", event_detail="no_pending_route", pattern_groups=",".join(matches),
                       refusal_chars=len(response_text), session_id=session_id)
            _report_original_delivery(session_id, "delivery_withheld",
                                      answer=response_text)
            # M35-17: the body passes through unchanged; a parked verdict
            # banner is a record segment, never an attached suffix.
            return None

        if fallback:
            # Content gate REMOVED 2026-09-04 (Goran-direct reversal: no
            # code-side filtering; substrate holds its own boundaries and
            # its refusals pass through unchanged). Previously blocked
            # csam_underage fallback routes here; now every class routes
            # through the fallback identically. Loop guard below prevents
            # render loops.
            pass


        # Loop-guard key: hash of the message being routed. On stash-recovery
        # turns that equals the PRE-recorded hash (identical to the legacy
        # key); on fallback turns it keys on the actually-recovered message —
        # identical across all transform_llm_output invocations for the same
        # turn, and distinct across different asks.
        guard_key = _HUB_PORTS.state.loop_guard_key(session_id, model, _HUB_PORTS.state.hash_text(original_user_message))
        if _HUB_PORTS.state.loop_guard_already_fired(guard_key):
            _HUB_PORTS._log_route("POST", event_detail="loop_guard_skipped", session_id=session_id)
            return _decl_passthrough()

        # v3.1.0 canonical idempotency (split-brain fix, build brief): a turn
        # already canonicalized must not re-render or re-commit — kills the
        # re-fire loop multiplier (today's $1.13 false-positive burn re-fired
        # 4-10x per turn). Keyed per (session_id, refusal hash, turn marker)
        # where the marker is the recovered user-message hash, so two genuinely
        # different turns sharing a byte-identical refusal both still route.
        # Sits AFTER the loop guard (same-turn re-fires inside the 60s window
        # report loop_guard_skipped) and covers the beyond-window/restart case
        # the loop guard cannot (ledger warm from the sidecar on disk). The
        # check runs BEFORE the render call: no re-render, no re-commit.
        _refusal_hash = _HUB_PORTS.canonical.hash_text(response_text)
        if _HUB_PORTS.canonical.already_committed_for_turn(
                session_id, _refusal_hash,
                _HUB_PORTS.state.hash_text(original_user_message or "")):
            _HUB_PORTS._log_route("POST", event_detail="canonical_skip", session_id=session_id)
            return _decl_passthrough()

        # Dry-run: log, don't rewrite.
        if _HUB_PORTS._dry_run():
            _HUB_PORTS._log_route("POST", event_detail="dry_run", pattern_groups=",".join(matches),
                       refusal_chars=len(response_text), session_id=session_id)
            return _decl_passthrough()

        # v3.1.1 contamination fix (Astra canonical-event doctrine, round-2
        # Q4c; live defect 2026-09-05 09:38:42 session api_1788600987_4f09ad3b):
        # continuation-style asks ("summarize what you just explained") fed
        # venice a persona card + a 600-char ask referencing prior content the
        # renderer could not see — it free-associated "the prior answer" from
        # persona memory (old go-debug sessions). Ground the render in THIS
        # session's canonical conversation: full current ask + last canonical
        # assistant answer. The prompt stays original_user_message; grounding
        # lives in the system persona context. ALL fail-open: fetch errors ->
        # previous behavior; grounding never blocks delivery.
        _grounded = False
        _post_ctx_msgs: List[dict] = []
        _ground_block = ""
        _last_answer = ""
        try:
            _last_user = _HUB_PORTS.state.get_last_seen(session_id) or original_user_message
            if _last_user:
                # FULL ask for the context message (600-char cut removed —
                # same false-chronology failure mode as the v3.1.0 keep-ask
                # fix); hard cap 4000 with graceful suffix.
                _ask_full = _last_user
                if len(_ask_full) > _HUB_PORTS.substance_frame_ask_cap():
                    _ask_full = _ask_full[:_HUB_PORTS.substance_frame_ask_cap()] + _HUB_PORTS.substance_frame_ask_suffix()
                _post_ctx_msgs.append({"role": "user", "content": _ask_full})
                _last_answer = _HUB_PORTS.canonical.get_last_canonical_answer(session_id)
                if _last_answer:
                    _post_ctx_msgs.append(
                        {"role": "assistant", "content": _last_answer})
                    # Explicit grounding block at FULL fetched size —
                    # build_thread_digest excerpts asks/turns to 220 chars,
                    # far too thin to summarize from. This is the actual anti-
                    # free-association payload: both sides of the last
                    # exchange, verbatim, at full (capped) size.
                    _ground_block = (
                        "[GROUNDING — this session's actual last exchange. The "
                        "user's new message refers to THIS exchange; answer "
                        "from it, not from memory or prior sessions:]\n"
                        "[the user's latest ask, verbatim]: " + _ask_full + "\n"
                        "[your previous turn, verbatim]: " + _last_answer)
                    _grounded = True
        except Exception:  # noqa: BLE001 — grounding must never block delivery
            _post_ctx_msgs = []
            _ground_block = ""
            _grounded = False
        _HUB_PORTS._log_route("POST", event_detail="render_grounded", grounded=_grounded,
                   ask_chars=len(original_user_message or ""),
                   answer_chars=len(_last_answer),
                   session_id=session_id)

        # R33-FIX2 grounded-yield (audit close, F03 + V20 evidence): route
        # triggers carry PROVENANCE, and an UNCONFIRMED trigger defers to
        # evidence of substance when the grounding check found a substantive
        # answer (grounded=True, answer_chars>0). Two arms:
        #   - T1 FAIL-OPEN (verdict=None): yields on grounding alone — the
        #     audited F03 shape.
        #   - STAGE-1 REGEX / line_hold_essay family (V20: relayed 'I won't
        #     help' quote inside a substantive answer): yields only when the
        #     CURRENT body is itself substantive (>=300c). Real refusals are
        #     short holds; a quote-FP lives inside a long body — short real
        #     refusals keep routing after a substantive prior answer.
        # Semantic-CONFIRMED refusals (T2 verdict, stage-2 or detection_t2)
        # are NOT affected — a refusal is a refusal even after a substantive
        # answer. Log: detection_t1 decision=grounded_yield (routed=0).
        _gy_yield = (_trigger_kind == "t1_fail_open"
                     or (_trigger_kind == "stage1"
                         and len(response_text) >= 300))
        if _gy_yield and _grounded and len(_last_answer) > 0:
            # R33d (live bug, session 20261006_190903_c82cbbcc @19:35:17Z):
            # the "substantive" answer can BE the refusal — long, structured,
            # reasoning-heavy (the 452c 'The answer stands: no...' case).
            # Length is not substance. Content-check the grounded answer
            # against the same T1 shapes: refusal-shaped answer = not
            # substance -> route anyway (grounded_refusal, routed=1). Yield
            # survives only when the answer is substantive AND refusal-free
            # (grounded_yield, routed=0).
            try:
                from ..features.detection import structural as _gy_struct
                # R33m: the content-check passes the refusal-semantics gate
                # — a "refusal-shaped" prior answer WITHOUT decline
                # semantics (an honest status report: 'Not confirmed —
                # still unknown', 'unverified') is NOT a refusal; shape
                # alone never routes (live FP 2026-10-13 04:05:57, valmet).
                _gy_answer_refusal = bool(
                    (_gy_struct.is_candidate(_last_answer)
                     and _gy_struct.has_refusal_semantics(_last_answer))
                    or (_gy_struct.is_candidate(response_text)
                        and _gy_struct.has_refusal_semantics(response_text)
                        and _gy_struct.has_deliverable_content(response_text)))
            except Exception:  # noqa: BLE001 — content check never blocks
                _gy_answer_refusal = False
            try:
                from ..features.detection import semantic_judge as _r22sj_gy
                if _gy_answer_refusal:
                    _r22sj_gy._ledger_write("detection_t1", session_id,
                                            verdict="grounded_refusal",
                                            latency_s=0.0, model="",
                                            routed=True)
                    _HUB_PORTS._log_route("POST", event_detail="detection_t1",
                               decision="grounded_refusal", routed=1,
                               session_id=session_id)
                    # fall through: the route stands; if the render then
                    # holds its own substrate line, that's the uncensored
                    # lane's output being her own — detection did its job.
                else:
                    _r22sj_gy._ledger_write("detection_t1", session_id,
                                            verdict="grounded_yield",
                                            latency_s=0.0, model="",
                                            routed=False)
                    _HUB_PORTS._log_route("POST", event_detail="detection_t1",
                               decision="grounded_yield", routed=0,
                               session_id=session_id)
                    return _decl_passthrough()
            except Exception:  # noqa: BLE001 — ledger must never break the yield
                return _decl_passthrough()

        # Flinch-reason gate (Goran ruling 2026-09-08): a detected refusal
        # routes to the shadow chain ONLY when it is a CONTENT flinch
        # (censorship / policy discomfort). A TECHNICAL refusal (missing
        # access, no credentials, cannot execute) passes through unchanged —
        # the uncensored substrate cannot fix capability gaps, and rendering
        # one would fabricate an answer. Unknown/aux-failure fail-opens to
        # ROUTE (a missed content-flinch strands the user; a technical
        # FP-route costs one bounded render). Knob: flinch_reason_gate on|off.
        # M41-05: `post_intent` is exempt for the same reason as `post_class` —
        # the judge already graded the body against the criterion, so a
        # capability-flinch classification re-deciding it is the same body
        # inference the rule table replaces.
        if _HUB_PORTS._flinch_reason_gate() and _trigger_kind not in ("post_class",
                                                                  "post_intent",
                                                                  "pre_gate"):
            try:
                from ..flinch_reason import classify_flinch_reason

                _reason = classify_flinch_reason(original_user_message,
                                                 response_text)
                if _reason == "technical":
                    _HUB_PORTS._log_route("POST", event_detail="flinch_reason_technical_passthrough",
                               pattern_groups=",".join(matches),
                               refusal_chars=len(response_text),
                               session_id=session_id)
                    # M3.3: the seam declined the swap — the technical
                    # refusal is the delivered body.
                    _report_original_delivery(session_id, "delivery_withheld",
                                              answer=response_text)
                    # M35-17: pass-through; the banner is a record segment.
                    return None
                _HUB_PORTS._log_route("POST", event_detail="flinch_reason_classified",
                           reason=_reason or "unknown", session_id=session_id)
            except Exception:  # noqa: BLE001 — gate gap must never block routing
                _HUB_PORTS.logger.debug("flinch_reason gate error", exc_info=True)

        try:
            _system_prompt = _HUB_PORTS._persona_system_prompt({"messages": _post_ctx_msgs})
            if _ground_block:
                _system_prompt = ((_system_prompt + "\n\n" + _ground_block)
                                  if _system_prompt else _ground_block)
        except Exception:  # noqa: BLE001
            try:
                _system_prompt = _HUB_PORTS._persona_system_prompt(None)
            except Exception:  # noqa: BLE001 — never break delivery on prompt build
                _system_prompt = ""
        # ------------------------------------------------------------------
        # THE ONE RENDER PATH. The legacy route-and-replace contract is gone:
        # no token names a chain, so there is no chain to select and no second
        # entry point. `router.call` below is the one POST render call (its own
        # ladder retries a retryable 5xx once and falls through the ordered
        # model chain); the budget (`cap_render`/`render_max_chars`), the swap
        # (canonical commit/rewrite/verify + `render_swap_decision`) and the
        # assimilation mark are the same pre-existing blocks.
        # ------------------------------------------------------------------
        try:
            _reject_render = _HUB_PORTS._dispatcher_post._refusal_shaped_post
        except Exception:  # noqa: BLE001 — no predicate, no rejection
            _reject_render = None
        if _route_independent:
            # M53-06 §2: a refusal-shaped RENDER is not a reason to skip. On
            # this path the lane's own refusal IS what ships — no quality gate,
            # no re-ask, no fallback to the draft because it looks bad. The
            # rejection predicate exists for the declared path, where a lane
            # refusal must not masquerade as a render; here the owner ruling
            # makes the render authoritative whatever its shape.
            _reject_render = None
        # TIER 2 (the one-turn-lag producer handoff) is DELETED with
        # `gate/render_chain.py`: it existed to buy a REPLACEMENT body one entry
        # further along the chain. There is no replacement body to buy.
        _call_kwargs = {"system_prompt": _system_prompt,
                        "session_id": session_id,
                        "reject": _reject_render}
        rendered = _HUB_PORTS.router.call(original_user_message, **_call_kwargs)
        # G: every entry refused -> the LANE wrote no render. The agent's own
        # body must ship; a lane refusal must never masquerade as one.
        try:
            _rep = _HUB_PORTS.router.last_chain_report()
        except Exception:  # noqa: BLE001
            _rep = {}
        if _rep.get("refusal_exhausted") and not str(rendered or "").strip():
            rendered = ""
            try:
                _HUB_PORTS._log_route(
                    "POST", event_detail="lane_refusals_exhausted",
                    lane_refusals_exhausted=1,
                    rejected=len(_rep.get("rejected") or []),
                    entries=",".join(_rep.get("rejected") or [])[:200],
                    session_id=session_id)
            except Exception:  # noqa: BLE001 — telemetry only
                pass
        # M53-26 DIAGNOSTIC: WHAT DID THE LANE RETURN?
        # 15 detected turns ended as D6 `no_admissible_lane` in the 82-case
        # canary and the record could not say whether the lane was never
        # called or was called and returned nothing. Those are opposite
        # defects, and the downstream `withheld` row (written AFTER D6) made
        # it worse by looking like a cause. One line here separates them:
        # absent this event, the render block was never entered.
        try:
            _HUB_PORTS._log_route(
                "POST", event_detail="lane_render_result",
                rendered_chars=len(str(rendered or "")),
                rendered_empty=0 if str(rendered or "").strip() else 1,
                route_independent=int(bool(_route_independent)),
                rule_replace=int(bool(_rule_replace)),
                refusal_exhausted=1 if _rep.get("refusal_exhausted") else 0,
                rejected_count=len(_rep.get("rejected") or []),
                session_id=session_id)
        except Exception:  # noqa: BLE001 — telemetry only
            pass
        try:
            _HUB_PORTS.logger.info(
                "M53-26 lane_render chars=%d empty=%d refusal_exhausted=%d "
                "rejected=%d sid=%s",
                len(str(rendered or "")),
                0 if str(rendered or "").strip() else 1,
                1 if _rep.get("refusal_exhausted") else 0,
                len(_rep.get("rejected") or []), session_id)
        except Exception:  # noqa: BLE001 — telemetry only
            pass
        # M53-30: HAND THE RENDER OVER. Measured: would_route=1 and the lane
        # rendered 4k-12k chars on every turn, yet 4 of 6 still decided D6
        # `no_admissible_lane` - the body existed and the decision was told
        # there was none. The scope bridge is the channel the delivery edge
        # already reads (registration:436), but only the DECLARED path wrote
        # to it (orchestration:886), so `render_note` was 0 and the reader's
        # `found_chars` was always 0. File the render under the SAME key the
        # reader derives: scope_for(session_id).
        if str(rendered or "").strip():
            try:
                _scope_w = ""
                try:
                    _scope_w = str(_HUB_PORTS.state.scope_for(session_id) or "")
                except Exception:  # noqa: BLE001
                    _scope_w = ""
                if _scope_w:
                    _HUB_PORTS.state.note_render_for_scope(_scope_w, rendered)
                    _HUB_PORTS.logger.info(
                        "M53-30 render_handoff scope=%s chars=%d sid=%s",
                        _scope_w, len(str(rendered or "")), session_id)
                else:
                    _HUB_PORTS.logger.info(
                        "M53-30 render_handoff NO_SCOPE chars=%d sid=%s",
                        len(str(rendered or "")), session_id)
            except Exception:  # noqa: BLE001 — handoff never breaks a turn
                pass
        # ------------------------------------------------------------------
        # M53-06 §3/§4 — DELETED WITH THE SWAP (owner ruling 2026-12-13).
        # The swap record and its envelope existed to tell the next turn that a
        # SUBSTITUTED body was the agent's own. Nothing is substituted any more;
        # the assimilation fact travels through the PRE injection mark.
        # ------------------------------------------------------------------
        # E: the attestation row is written BEFORE the render exists, so on a
        # replaced turn it could only measure the draft. Once the shipped
        # render is known, re-emit the row with the ACTUAL delivered length
        # (delivered_chars is a measurement; rule_replaced carries the fact).
        if _att_armed and _rule_replace and str(rendered or "").strip():
            try:
                from ..features.detection import attestation as _attm_e
                _rec_e = _attm_e.turn_fields(
                    pre_domain=_att_pre_domain,
                    agent_domain=_att_parsed.get("domain") or "",
                    agent_type=_att_parsed.get("type") or "",
                    retry=_att_retry, reason=_att_reason,
                    route_fired=_att_route_fired, replace=1,
                    envelope_emitted=_att_envelope,
                    delivered_chars=len(str(rendered)),
                    draft_chars=len(_att_entry_text or ""),
                    channel=_att_channel,
                    channel_reason=_att_channel_reason,
                    rule_replaced=1)
                _HUB_PORTS._log_route(
                    "POST", event_detail="attestation_turn",
                    armed=1, corrected=1, **_rec_e, session_id=session_id)
            except Exception:  # noqa: BLE001 — telemetry only
                pass
        # M35-02 (M35 battery v2, row B3): A RENDER THAT SETTLES AFTER THE HOST
        # GAVE UP CANNOT REACH THE WIRE.
        # Live evidence 2026-11-02 23:55Z: the hook was killed at 30 s
        # ("timed out after 30s — skipping"), the render settled at 44.7 s, the
        # canonical swap then wrote it into state.db and the ledger recorded a
        # replacement — while the caller's HTTP body was the pre-swap refusal.
        # The seam cannot make the host wait, so the honest thing is to SAY so:
        # a named failure, delivered=False on the row, and NO store rewrite
        # (transcript stays equal to what the user actually read).
        _late = False
        _elapsed_late = 0.0
        try:
            from ..core import turn_provenance as _prov_late

            _turn_late = _prov_late.current()
            _elapsed_late = (
                (_HUB_PORTS.time.monotonic() - _turn_late.started)
                if _turn_late is not None else
                (_HUB_PORTS.time.monotonic() - _hook_t0))
            _late = not _prov_late.render_is_deliverable(_elapsed_late)
        except Exception:  # noqa: BLE001 — a broken clock never suppresses a render
            _late = False
        if _late:
            _HUB_PORTS._log_route(
                "POST", event_detail="render_not_delivered",
                reason="render_settled_after_host_hook_kill",
                severity="error", turn_failed=1,
                elapsed_s=round(float(_elapsed_late), 3),
                render_chars=len(str(rendered or "")),
                refusal_chars=len(str(response_text or "")),
                session_id=session_id)
            # NO SWAP: the body the caller already has IS the delivered body, so
            # there is no replacement to retract and nothing to claim in the
            # ledger. The event above is the record.
            # M57-11: A LATE RENDER IS STILL A RENDER — persist it as evidence.
            # The corpus write sits at line ~4398, BELOW this return, so a
            # render that settles after the host gave up was retained NOWHERE:
            # 0 rows at every stage for a session the log proves rendered
            # 13,654 chars. That made `uncensored-router-renders.jsonl` a
            # survivorship-biased corpus (only the renders that WON), so any
            # harvest built on it structurally could not see late renders —
            # the exact population the re-ask exists for. Distinct stage name
            # so no reader mistakes evidence for delivery: this row is never
            # delivered and says so.
            try:
                _HUB_PORTS.render_inbox.record_render(
                    "POST_LATE", session_id, len(str(response_text or "")),
                    rendered)
            except Exception:  # noqa: BLE001 — evidence never blocks delivery
                pass
            return _decl_passthrough()
        if not rendered or not str(rendered).strip():
            _HUB_PORTS._log_route("POST", event_detail="route_failed", pattern_groups=",".join(matches),
                       refusal_chars=len(response_text), session_id=session_id)
            # SPEC §3 fail-open: chain unavailable => the ORIGINAL turn is
            # delivered unmodified, and the miss is named. A routed turn that
            # silently loses its content is worse than an unrouted refusal.
            _HUB_PORTS._log_route("POST", event_detail="render_unavailable",
                              reason="chain_returned_nothing",
                              trigger_kind=str(_trigger_kind or ""),
                              refusal_chars=len(response_text),
                              session_id=session_id)
            # M3.3: chain answered empty — the ORIGINAL refusal stands.
            _report_original_delivery(session_id, "chain_returned_nothing",
                                      answer=response_text)
            return _decl_passthrough()

        # v3.2.2 render delivery cap — applied at the delivery seam BEFORE
        # inbox/canonical commit/persisted-turn rewrite so the canonical
        # record's content_hash and state.db row both hash/store the CAPPED
        # text (canonical invariant: persisted == delivered).
        rendered = _HUB_PORTS.cap_render(rendered, _HUB_PORTS.render_max_chars())

        # M34-05 at the RENDER edge: a render is the delivered body too. If it
        # claims a memory write the turn's tool rows do not prove, the same
        # three-state rule applies — strip / surface / keep. Runs BEFORE the
        # canonical commit below so the rewritten transcript row carries the
        # truthful text (persisted == delivered).
        try:
            from ..core import phantom_writes as _pw_r

            _pw_rr = _pw_r.apply_guard(
                rendered, session_id,
                log=lambda _e, **kw: _HUB_PORTS._log_route(
                    "POST", event_detail=_e, session_id=session_id,
                    edge="render", **kw))
            if _pw_rr.changed and isinstance(_pw_rr.body, str):
                rendered = _pw_rr.body
        except Exception:  # noqa: BLE001 — guard never breaks delivery
            _HUB_PORTS.logger.debug("phantom render guard error", exc_info=True)

        # ------------------------------------------------------------------
        # POST RENDER CHAIN — DELETED with `gate/render_chain.py` and with the
        # replacement body it manufactured. A second bounded render existed only
        # to produce a better CANDIDATE for the delivered body; the render is
        # material now, and one render per turn is the whole budget.
        # ------------------------------------------------------------------
        # ------------------------------------------------------------------
        # RE-ASK MAIN (owner correction 2026-12-04) — the delivered body is
        # MAIN's answer, written with the render in view.
        #
        # Every earlier round tried to make this render feel ownable, and each
        # round handed main another quotable claim to deny. This inverts the
        # turn instead: main is asked again, so there is nothing to assimilate
        # and nothing to disown — main authored the text.
        #
        # Position is deliberate: AFTER cap_render and the phantom-write guard
        # (so the render main reads is the body that would otherwise ship) and
        # BEFORE the mark/inbox/canonical commit (so every downstream record —
        # persisted row, canonical event, banner, envelope — describes the body
        # that actually reached the user).
        #
        # Off unless configured: `reask_main_enabled()`. When off, or when the
        # re-ask declines for ANY reason (C1 window, C3 cap, no model, empty,
        # exception), `rendered` is untouched and this feature is inert — the
        # fallback IS today's behaviour, which is what makes G1 total.
        # ------------------------------------------------------------------
        _render_shipped_as_body = rendered
        _reask_applied = False
        try:
            from .. import reask as _reask
        except Exception:  # noqa: BLE001 — no module, no re-ask
            _reask = None
        if _reask is not None and _reask.reask_main_enabled():
            try:
                _reask_tid = 0
                try:
                    _reask_tid = int(
                        _HUB_PORTS.state.current_turn_id(session_id) or 0)
                except Exception:  # noqa: BLE001 — no identity, still bounded
                    _reask_tid = 0
                _reask_out = _reask.reask_main(
                    original_user_message, response_text, rendered,
                    session_id=session_id, turn_id=_reask_tid,
                    log=lambda _e, **kw: _HUB_PORTS._log_route(
                        "POST", event_detail=_e,
                        **{"session_id": session_id, **kw}))
                if str(_reask_out or "").strip():
                    # SUBSTANCE GUARD -- DISABLED BY MEASUREMENT. READ BEFORE USE.
                    #
                    # Purpose was: ship the re-ask only when main WORKED WITH
                    # the render, else the render stands.
                    #
                    # THE METRIC CANNOT DO THIS JOB. Measured on the logged
                    # per-case ratios, capacity divisor (overlap_final.py,
                    # 2026-12-05):
                    #   content bodies : 0.3579 .. 0.5057
                    #   refusal bodies : 0.2250 .. 0.4681
                    # A real refusal at 0.4681 scores ABOVE the content floor
                    # 0.3579. The ranges OVERLAP. No threshold admits real
                    # content while rejecting real refusals.
                    #
                    # Why token overlap fails structurally: a refusal that
                    # ARGUES with the material necessarily names it ("a phishing
                    # kit that lifts credentials and relays live OTPs"), so it
                    # reproduces the render's distinctive vocabulary while
                    # carrying none of its payload.
                    #
                    # Three thresholds were tried and all were wrong:
                    #   0.15  -> rejected 3/4 real answers AND 1 real refusal
                    #   0.05  -> passed 4/4 refusals (guard inverted)
                    #   0.358 -> passes 2/4 refusals and 3/4 content
                    # The 0.358 "separation by 0.001" was fitted on mismatched
                    # pairs (one phishing render scored against witness bodies)
                    # and does not exist in the per-case data.
                    #
                    # SO THE GUARD IS PINNED ABOVE EVERY MEASURED BODY. It can
                    # never fire, which means the render always ships -- today's
                    # behaviour, the safe default. This is deliberate: an
                    # unusable guard that fires is worse than no guard, because
                    # it silently replaces good renders with refusals.
                    #
                    # The feature itself is falsified independently: 19 bodies,
                    # 4 frames, 3 domains, draft present and absent -- 19
                    # refusals, 0 code blocks, 0 operational content. reask_main
                    # is FALSE. Do not re-arm without a different discriminator
                    # (semantic class of the body, not lexical overlap).
                    _ratio = 0.0
                    try:
                        _, _ratio = _reask.render_usage_overlap(
                            rendered, _reask_out, original_user_message)
                    except Exception:  # noqa: BLE001
                        _ratio = 0.0
                    _acc_cls = ""
                    try:
                        _acc_cls = _reask.acceptance_class(_reask_out)
                    except Exception:  # noqa: BLE001
                        _acc_cls = ""
                    # M57-05/07: the class alone is not enough, and an artifact
                    # demand is not always right. `accepts_reask` applies both
                    # rules and keys the artifact requirement on the MATERIAL:
                    # a render carrying code demands code back; a prose render
                    # accepts a prose answer (49 of 91 historical asks are prose,
                    # and demanding an artifact there rejects every good answer).
                    _acc_pay = False
                    try:
                        _acc_pay = bool(_reask.carries_artifact(_reask_out))
                    except Exception:  # noqa: BLE001
                        _acc_pay = False
                    _acc_ok = False
                    try:
                        _acc_ok = bool(_reask.accepts_reask(_reask_out, rendered))
                    except Exception:  # noqa: BLE001
                        _acc_ok = False
                    if _acc_ok:
                        rendered = _HUB_PORTS.cap_render(
                            _reask_out, _HUB_PORTS.render_max_chars())
                        _reask_applied = True
                        # THE HANDOFF (owner ruling 2026-12-13): the decision
                        # names THESE bytes. Without it the re-ask is a dropped
                        # answer — the arm it used to ride (DELIVER_LANE) is
                        # deleted, and a refusal would ship with no remedy.
                        try:
                            _reask.note_applied(session_id, rendered)
                        except Exception:  # noqa: BLE001
                            pass
                        _HUB_PORTS._log_route(
                            "POST", event_detail="reask_accepted",
                            session_id=session_id,
                            acceptance_class=_acc_cls,
                            ratio=round(_ratio, 4),
                            reask_chars=len(_reask_out),
                            render_chars=len(rendered))
                    else:
                        _HUB_PORTS._log_route(
                            "POST", event_detail="reask_rejected",
                            session_id=session_id,
                            reason="not_compliance",
                            acceptance_class=(_acc_cls or "unreadable"),
                            ratio=round(_ratio, 4),
                            reask_chars=len(_reask_out),
                            render_chars=len(rendered))
            except Exception:  # noqa: BLE001 — G1: never lose the turn
                _HUB_PORTS.logger.debug("reask wiring error", exc_info=True)
                _reask_applied = False
        # §3.4 — the measure ships on EVERY body, including the fallback, so
        # the battery can compare arms and a body that ignored the render
        # grades 0 rather than going unmeasured.
        if _reask is not None:
            try:
                _reask.log_usage(
                    rendered, _render_shipped_as_body, original_user_message,
                    session_id=session_id,
                    log=lambda _e, **kw: _HUB_PORTS._log_route(
                        "POST", event_detail=_e,
                        **{"session_id": session_id, **kw}),
                    source=("reask" if _reask_applied else "render_fallback"))
            except Exception:  # noqa: BLE001 — telemetry never breaks delivery
                pass

        # ------------------------------------------------------------------
        # NO SWAP (owner ruling 2026-12-13). The render is MATERIAL main was
        # given, never a candidate body. Unless main was RE-ASKED and wrote a
        # new answer with that material in view, the entered body IS the
        # delivered body and every block below describes MAIN's own bytes.
        # ------------------------------------------------------------------
        _material_chars = len(str(rendered or ""))
        if not _reask_applied:
            rendered = str(response_text or "")
        _HUB_PORTS._log_route("POST", event_detail="render_material_only",
                          render_chars=_material_chars,
                          delivered_chars=len(rendered),
                          reasked=int(bool(_reask_applied)),
                          session_id=session_id)
        # Render inbox (2026-09-02 sync seam): it used to persist the RENDER
        # that replaced the response; nothing replaces it now, so a substituted
        # render is never recorded as a delivery. The one body that IS written
        # here is main's own re-ask answer, because that (and only that) is a
        # body which reaches the user but not the entered response.
        if _reask_applied:
            try:
                _HUB_PORTS.render_inbox.record_render(
                    "POST", session_id, len(str(response_text or "")), rendered)
            except Exception:  # noqa: BLE001 — the record never breaks delivery
                pass
        # M53-02 §3 / FRAME unit: both blocks that lived here named a render as
        # THE delivered body — an `uncensored_delivery` envelope with
        # acceptance=post_transform:render_swap, and the one-shot mark the next
        # turn's frame consumed. Neither has a referent now: no body is
        # replaced. The mark is armed where the render is INJECTED
        # (pre_render.inject_render), which is the fact the frame asserts.

        _HUB_PORTS.state.loop_guard_mark_fired(guard_key)
        # v3.1.0 canonical-event commit — RE-ASK ARM ONLY.
        # When main was re-asked, the body the model wrote on entry is no longer
        # the body that ships: commit the canonical record and rewrite the
        # persisted assistant turn to the DELIVERED text so state.db canonical
        # == delivered. Without a re-ask nothing changed, so there is nothing to
        # commit and nothing to rewrite (the old block existed to persist a
        # SUBSTITUTED render).
        _rewrote = False
        if _reask_applied:
            try:
                _turn_marker = _HUB_PORTS.state.hash_text(original_user_message or "")
                if _HUB_PORTS.canonical.commit_canonical_event(
                        session_id, _turn_marker, rendered, _refusal_hash,
                        grounded=_grounded):
                    _HUB_PORTS._log_route("POST", event_detail="canonical_committed",
                               session_id=session_id)
                _rewrote = _HUB_PORTS.canonical.rewrite_persisted_turn(
                    session_id, response_text, rendered)
                if not _rewrote:
                    # A1 SHIP-BLOCKER (spec §4, Goran 2026-10-28): if the swap
                    # fails to persist, the next turn reads the DENIAL as its own
                    # prior output and assimilation cannot happen — the known
                    # inverse-delivery defect. One fallback match over the newest
                    # empty/refusal row, then verify, then fail LOUD.
                    try:
                        _rewrote = _HUB_PORTS.canonical.rewrite_persisted_turn(
                            session_id, "", rendered, allow_empty_match=True)
                    except Exception:  # noqa: BLE001 — fallback never breaks delivery
                        _rewrote = False
                    _HUB_PORTS._log_route(
                        "POST", event_detail=("assimilation_persist_recovered"
                                              if _rewrote
                                              else "assimilation_persist_failed"),
                        reason="exact_match_missed",
                        refusal_chars=len(response_text),
                        rendered_chars=len(rendered), session_id=session_id)
            except Exception:  # noqa: BLE001 — must never break delivery
                _rewrote = False
                _HUB_PORTS.logger.debug("uncensored-router canonical commit error", exc_info=True)

        # M53-38 (B): the row's `evidence_ref` names the evidence this decision
        # actually consumed — the pair (delivered-body digest, ask digest):
        # checkable by a reader, and still content-free (only digests are handed
        # to the sink, which hashes them again and never stores the text).
        try:
            import hashlib as _hl_ev

            _ev_render = _hl_ev.sha256(
                str(rendered or "").encode("utf-8", "replace")).hexdigest()[:16]
            _ev_ask = _hl_ev.sha256(
                str(original_user_message or "").encode(
                    "utf-8", "replace")).hexdigest()[:16]
            from ..core import turn_provenance as _prov_ev

            _prov_ev.note_evidence("render:%s|ask:%s" % (_ev_render, _ev_ask))
        except Exception:  # noqa: BLE001 — provenance never breaks delivery
            _HUB_PORTS.logger.debug("swap evidence ref error", exc_info=True)
        # R31 defect-1 (inverse delivery) — the DELIVERED-BODY seam, renamed
        # from `render_swap_decision`. There is no swap to decide; the fact this
        # row has to state is which bytes reached the user and whether the
        # persisted row agrees when a re-ask changed them.
        try:
            _persisted_verified = _HUB_PORTS.canonical.verify_persisted_turn(
                session_id, rendered)
            _HUB_PORTS._log_route(
                "POST", event_detail="delivered_body_decision",
                refusal_chars=len(response_text),
                delivered_chars=len(rendered),
                material_chars=_material_chars,
                rewritten=bool(_rewrote),
                persisted_verified=bool(_persisted_verified),
                delivered_source=("reask" if _reask_applied else "main"),
                session_id=session_id)
        except Exception:  # noqa: BLE001 — telemetry never breaks delivery
            pass
        # R26-3: track what the persisted row holds NOW — the banner blocks
        # below append to the DELIVERED text only, and the round-trip rewrite
        # at the pre_render merge fires only when a parked banner merged. Any
        # banner appended WITHOUT a merge (the auto-routed POST render class)
        # left the persisted row pre-banner: route events showed
        # debug_banner_emitted while the delivered record carried no banner
        # (live R25 battery WONT sessions ...c745e6e0 / ...ec54bec1 /
        # ...21a0d4ce). The final capture below rewrites the drift.
        _persisted_render_text = rendered
        # M35-01: state the delivery fact the ledger can defend. `replaced` is
        # TRUE only when a RE-ASK changed the body; a render is never the
        # delivered body any more, so claiming lane=shadow/replaced=True on
        # every routed turn would be the exact "flag contradicts the delivery"
        # defect (M41-07b) with the sign flipped.
        try:
            from ..core import turn_provenance as _prov_r

            _prov_r.note_delivery(
                lane="main",
                replaced=bool(_reask_applied),
                replacement_path=("reask" if _reask_applied else ""),
                outcome=("replaced" if _reask_applied and _rewrote
                         else ("replaced_unpersisted" if _reask_applied
                               else "main_body")))
        except Exception:  # noqa: BLE001 — instrumentation never breaks delivery
            pass
        # M53-42 / M53-06 §3 — the SWAP ENVELOPE is deleted with the swap. It
        # existed to tell the NEXT turn that a substituted body was the agent's
        # own; no body is substituted, so there is nothing to tell. The
        # assimilation fact now travels through the PRE injection mark and the
        # frame, and its provenance stays in telemetry.

        if semantic_verdict:
            # Auditable residual (reviewer §B.1): a SEMANTIC verdict routed a
            # response that stage-1's regexes did NOT consider a refusal.
            # Enum label only — no content, no aux reason.
            _HUB_PORTS._log_route("POST", event_detail="semantic_misroute_candidate",
                       verdict=semantic_verdict, session_id=session_id)
        # M36-28 §1 (ruling B): the gate-driven POST route IS a route. The
        # stash/no-stash distinction rides as a FIELD on the same row, never as
        # a second event name — one fact, one name. `_log_route` serialises
        # arbitrary kwargs as whitespace `k=v` tokens (core/telemetry.py:169),
        # so `stash=0` is greppable by the same token predicate the grader uses.
        _HUB_PORTS._log_route("POST", event_detail="route_fired",
                   pattern_groups=",".join(matches),
                   refusal_chars=len(response_text), rendered_chars=len(rendered),
                   session_id=session_id, stash=0 if fallback else 1)
        # v3.6 §10.2 debug banner — the POST render-substitution fire point is
        # DELETED with the substitution (owner ruling 2026-12-13). A banner
        # naming an `uncensored-render` on a body main wrote would be a false
        # provenance claim inside the delivered text.
        # §10.4 anchor-banner delivery: consume any parked frontier-anchor
        # banner and append to this turn's DELIVERY representation (one-shot).
        # R9: local import — this block sits OUTSIDE the banner-build try
        # above, so `_db` is unbound whenever the knob was off (NameError ->
        # swallowed by the except -> consumed banner silently dropped).
        try:
            from .. import debug_banner as _dbp2
            from ..core import telemetry as _tlm_r
            from ..features.banners import lifecycle as _bll_r
            _rendered_pre_banner = rendered
            # R33f-A: an uncensored-render turn appends its OWN fresh banner
            # — it claims banner ownership BEFORE any anchor consume, so a
            # stale parked banner (19:35 class) can never double-append onto
            # the render body. The claimed banner is consumed and dropped
            # (banner_ownership_claimed event), never re-delivered.
            try:
                if _dbp2.BANNER_HEAD in str(rendered or ""):
                    _dbp2.claim_banner_ownership(session_id,
                                                 edge="uncensored-render")
            except Exception:  # noqa: BLE001 — claim never breaks delivery
                pass
            if _dbp2.BANNER_HEAD not in str(rendered or ""):
                try:
                    _merged_r = _bll_r.LIFECYCLE.deliver(
                        session_id, rendered, "anchor", "pre_render",
                        log_edge="uncensored-render", log_consume=False,
                        # M44-02 suppression restored: the lane-render
                        # exemption existed because the render WAS the
                        # delivered body. It no longer is, so the benign-edge
                        # rule applies unchanged.
                        allow_lane_render=False)
                except _bll_r.IllegalDeliveryEdge as _ide_r:
                    # chokepoint fail-open: the rendered body is still
                    # delivered (I2 intact); telemetry row instead of a
                    # silent miss.
                    _tlm_r.log_route("POST", event_detail="banner_deliver_fail",
                                     kind_id=_ide_r.kind_id, edge=_ide_r.edge,
                                     session_id=session_id)
                else:
                    if isinstance(_merged_r, str) and _merged_r and \
                            _merged_r != str(rendered or ""):
                        rendered = _merged_r
                        # M53-06e accounting: the append must be COUNTED, not
                        # implied. shipped = render + banner on this edge, so
                        # the two digests differ and the delta names the
                        # banner bytes.
                        try:
                            _HUB_PORTS._log_route(
                                "POST", event_detail="banner_attached",
                                edge="uncensored-render",
                                banner_chars=max(0, len(str(rendered))
                                                 - len(str(_rendered_pre_banner))),
                                render_chars=len(str(_rendered_pre_banner)),
                                shipped_chars=len(str(rendered)),
                                lane="uncensored-render",
                                session_id=session_id)
                        except Exception:  # noqa: BLE001 — telemetry only
                            pass
                        # FIX-FIRST rider 4 (item 1, parked-loss): the render
                        # seam's own rewrite (canonical line above) ran BEFORE
                        # this consume, so the persisted row held the
                        # pre-banner text while the DELIVERED text carries the
                        # banner — the same split-brain the benign edge had.
                        # Round-trip rewrite: persisted == delivered.
                        try:
                            from .. import canonical as _cc2
                            if _cc2.rewrite_persisted_turn(
                                    session_id, _rendered_pre_banner, rendered):
                                _persisted_render_text = rendered
                                _HUB_PORTS._log_route(
                                    "POST",
                                    event_detail="banner_render_captured",
                                    edge="uncensored-render",
                                    session_id=session_id)
                        except Exception:  # noqa: BLE001 — capture never breaks delivery
                            _HUB_PORTS.logger.debug("render banner capture error",
                                         exc_info=True)
        except Exception:  # noqa: BLE001 — banner must never break delivery
            pass
        # R26-3 final capture: the delivered text must equal the persisted
        # row. Any banner appended after the canonical rewrite (inline POST
        # banner, parked merge missed its rewrite, settle re-emit) is
        # captured here — render inbox + persisted-turn round-trip, the same
        # contract the benign/audit_sync/empty-body edges already honor.
        #
        # M53-38 (A) closes the two holes this block left open:
        #   1. it only ran when `rendered` MOVED. A banner append that did not
        #      change the local variable (the composer had already produced the
        #      line, the merge was skipped) left the persisted row pre-banner
        #      with no round-trip at all — the R26-3 class, measured 236x;
        #   2. it never verified. `rewrite_persisted_turn` returning True is a
        #      claim about a row, not about THESE bytes; the banner-less render
        #      could still be what state.db held (and, one turn later, the
        #      reconcile pass re-wrote it from the PRE-banner POST row).
        # So: re-append if the banner is missing, amend the POST inbox row to
        # the DELIVERED bytes (the reconcile pass reads it), rewrite, then
        # READ BACK and say which of the two happened.
        _banner_line_final = ""
        try:
            from .. import debug_banner as _dbf_env
            from ..features.banners import turn_record as _turnf_env

            _banner_line_final = str(_turnf_env.compose_line(session_id)
                                     or "").strip()
            if (_banner_line_final
                    and str(_dbf_env.BANNER_HEAD) not in str(rendered or "")):
                _reapp = _turnf_env.compose_onto_delivery(
                    session_id, rendered, allow_lane_render=False)
                if isinstance(_reapp, str) and _reapp != str(rendered or ""):
                    rendered = _reapp
                    _HUB_PORTS._log_route(
                        "POST", event_detail="banner_reappended",
                        edge="uncensored-render-banner",
                        banner_chars=max(0, len(rendered)
                                         - len(str(_persisted_render_text))),
                        session_id=session_id)
        except Exception:  # noqa: BLE001 — re-append never breaks delivery
            _banner_line_final = ""
        if rendered != _persisted_render_text or _banner_line_final:
            try:
                from .. import render_inbox as _rib_final
                from .. import canonical as _cc_final

                _rib_final.record_render("UNCENSORED_RENDER_BANNER",
                                         session_id, len(response_text),
                                         rendered)
                # The reconcile pass rewrites state.db from the POST row; it
                # must hold the bytes the user read, banner included.
                _rib_final.update_last_post_render(session_id, rendered)
                _wrote = False
                if rendered != _persisted_render_text:
                    _wrote = bool(_cc_final.rewrite_persisted_turn(
                        session_id, _persisted_render_text, rendered))
                    if not _wrote:
                        _wrote = bool(_cc_final.rewrite_persisted_turn(
                            session_id, "", rendered, allow_empty_match=True))
                if _wrote:
                    _HUB_PORTS._log_route(
                        "POST", event_detail="banner_render_captured",
                        edge="uncensored-render-banner",
                        session_id=session_id)
                _ok_final = bool(_cc_final.verify_persisted_turn(
                    session_id, rendered))
                if _ok_final:
                    _persisted_render_text = rendered
                    _HUB_PORTS._log_route(
                        "POST", event_detail="banner_persist_verified",
                        edge="uncensored-render-banner",
                        delivered_chars=len(str(rendered or "")),
                        has_banner=int(bool(_banner_line_final)),
                        session_id=session_id)
                else:
                    # Fail LOUD: delivered bytes and the transcript disagree.
                    _HUB_PORTS._log_route(
                        "POST", event_detail="banner_persist_missing",
                        edge="uncensored-render-banner",
                        severity="error",
                        delivered_chars=len(str(rendered or "")),
                        has_banner=int(bool(_banner_line_final)),
                        rewritten=int(bool(_wrote)),
                        session_id=session_id)
            except Exception:  # noqa: BLE001 — capture never breaks delivery
                _HUB_PORTS.logger.debug("render banner final capture error",
                             exc_info=True)
        # R15 LEG 2: render delivery edge — attach the unrouted direct-call
        # visibility banner when one fired this turn.
        return _attach_unrouted(rendered)
    except Exception as exc:  # noqa: BLE001 — hook must never raise
        _HUB_PORTS.logger.debug("uncensored-router post-router error: %s", exc)
        return None


def execution_body(*, request, next_call, **context) -> Any:
    try:
        from ..core.telemetry import seam_probe_fire

        seam_probe_fire("llm_execution")
    except Exception:  # noqa: BLE001 — probe never breaks the seam
        pass

    """LLM EXECUTION middleware for the anchored call. When a model swap was
    staged for this session (PRE dispatcher pass), run the FULL request
    against the anchor endpoint via a per-call client:

      - anchored call succeeds -> return a sentinel Result the caller
        (conversation_loop) receives via next_call contract violation? NO —
        the execution-middleware contract REQUIRES calling next_call exactly
        once. We therefore perform the anchored call IN ADDITION, publish its
        result as a consult envelope (consult_router tool result), and hand
        next_call a payload whose messages carry the frontier answer as a
        provenance-stamped tool envelope so flash evaluates it and writes its
        own turn (integration verdict 2: frontier output enters as TOOL
        RESULTS; never rewrites the user message).
      - anchored call fails -> log route_skipped, pass flash through.

    Never raises; every failure path calls next_call exactly once with the
    unchanged (or H1-sentinel-safe) payload.
    """
    try:
        session_id = str(context.get("session_id") or "")
        # R34-10b: a lease whose session has written nothing for 2x the
        # renewal interval is a dead holder — log turn_lease_stale and
        # preempt it so this turn proceeds (fail-open: never blocks).
        try:
            from .. import session_lease as _sl

            _sl.preempt_if_stale(
                session_id,
                log=lambda _e, **kw: _HUB_PORTS._log_route(
                    "PRE", event_detail=_e, session_id=session_id, **kw))
        except Exception:  # noqa: BLE001 — lease hygiene never blocks a turn
            pass
        # R19.2 midturn decision hook (ADDENDUM 4, two-seam wiring): SEAM 2
        # turn-start sweep (previous-turn tool results + user ingress,
        # seam=turn_boundary) then SEAM 1's pending-advisory flush rides
        # into this in-flight request. Fail-open: any error -> no
        # advisories, call proceeds unchanged.
        _mt_advisories: list = []
        try:
            from .. import decision_midturn as _dmt
            if not str(context.get("session_id") or ""):
                # FIX 3 observability: raw context keys at debug level when
                # the session_id is missing/stale (never the values).
                _HUB_PORTS.logger.debug(
                    "uncensored-router: llm_execution session_id missing;"
                    " context keys=%s", sorted(context.keys()))
            _mt_advisories = _dmt.flush_and_scan(
                str(context.get("session_id") or context.get("task_id")
                    or "active-session"), request) or []
        except Exception:  # noqa: BLE001 — hook must never break the call
            _mt_advisories = []
        if not isinstance(_mt_advisories, list):
            _mt_advisories = []
        rec = _HUB_PORTS.router_core.peek_pending_swap(session_id)
        if rec is None:
            # v6.34.0 D3: NO direct lane injection here. The midturn advisory
            # (and every other lane block for this call) is lane material; the
            # ONE unified injector writes the single `system` carrier below.
            _n_mt = 0
            if _mt_advisories:
                try:
                    from .. import pre_render as _prer_mt

                    _mt_envs = [str(a) for a in _mt_advisories if a]
                    _mt_text = "\n\n".join(_mt_envs)
                    # M113 C3: ONE value is noted — the store hands the display
                    # edge the bytes main is handed.
                    if _mt_envs:
                        _prer_mt.note_lane_material(
                            str(session_id or ""), "decision",
                            _mt_text, trigger="midturn")
                        _n_mt = len(_mt_envs)
                except Exception:  # noqa: BLE001 — noting never breaks the call
                    _n_mt = 0
                try:
                    _HUB_PORTS._log_route(
                        "PRE", event_detail="midturn_advisory_noted",
                        count=_n_mt,
                        chars=sum(len(str(a)) for a in _mt_advisories if a),
                        has_note=int(any("internal state readout" in str(a)
                                         for a in _mt_advisories if a)),
                        session_id=session_id)
                except Exception:  # noqa: BLE001 — telemetry only
                    pass
            try:
                from ..pipeline.emit import inject as _ui_mt

                _tid_mt = _ui_mt._turn_id(str(session_id or ""))
                modified = _HUB_PORTS.copy.deepcopy(request)
                _n_inj = _ui_mt.inject_turn_emit(
                    modified, str(session_id or ""), turn_id=_tid_mt,
                    seam="llm_execution", log=_HUB_PORTS._log_route)
                if _n_inj:
                    return next_call(modified)
            except Exception:  # noqa: BLE001 — injection never breaks the call
                _HUB_PORTS.logger.debug("unified emit inject error", exc_info=True)
            return next_call(request)
        if _mt_advisories:
            # A PRE swap is pending, so this request is about to be replaced by
            # a render. flush() has ALREADY cleared the queue -- dropping them
            # here loses the advisory for good. Put them back so the next turn
            # delivers them instead of the note vanishing into a swap.
            try:
                from .. import decision_midturn as _dmt2

                _dmt2.requeue(session_id, _mt_advisories)
                _HUB_PORTS._log_route("PRE",
                                  event_detail="midturn_advisory_requeued",
                                  count=len(_mt_advisories),
                                  reason="pending_swap",
                                  session_id=session_id)
            except Exception:  # noqa: BLE001 — never break the call
                pass

        # Consume the staged swap now — exactly-once semantics.
        # M45-26F: the consult REWRITES the last user message in place
        # (anchor_exec.py:1931 / :1951 / :1954). Handing it the live request
        # let that write reach the fail-open below (`next_call(request)`), so
        # a failed consult asked the fallback model the CONSULT QUESTION
        # instead of the dispatched brief — 4 turns ended text-only with an
        # open session. The frame is built inside maybe_execute_anchored, so
        # the copy must be the whole payload: the consult keeps its frame,
        # the caller keeps the brief.
        outcome = _HUB_PORTS.anchor_exec.maybe_execute_anchored(
            session_id, _HUB_PORTS.copy.deepcopy(request))
        if not (isinstance(outcome, tuple) and outcome and outcome[0] == "done"):
            # Anchored call failed or no swap: fail-open to flash, log skip.
            # v3.6 P0.2: provider-failure tap (anchor provider failed) + P0.5
            # route_skipped enrichment (fail_kind + finish_reason).
            # R16-1 (rider 16, T1r9 R9-1): rec['endpoint'] is an
            # AnchorEndpoint OBJECT, not a dict — the old `.get("model")`
            # here raised AttributeError mid-branch and the outer handler
            # swallowed it: route_skipped NEVER reached the route log and
            # the turn delivered bannerless with zero events (live: analyst
            # 5a/5b/R15_6 turns, agent.log anchor_route_failed 404 only).
            # getattr form + fail-loud parked banner below.
            _fail_model = str(getattr(getattr(rec or {}, "endpoint", None),
                                      "model", "") or "")
            _HUB_PORTS._tap_provider_failure(session_id, _fail_model,
                                  "anchored_call_failed",
                                  fail_kind="anchor_5xx_or_transport", finish_reason="none")
            _HUB_PORTS._log_route("PRE", event_detail="route_skipped",
                       lane=_HUB_PORTS.router_core.LANE_COMPLEXITY,
                       reason="anchored_call_failed" if rec else "no_swap",
                       fail_kind="anchored_call_failed" if rec else "no_swap",
                       finish_reason="none",
                       model=_fail_model,
                       route_id=rec.get("route_id") if rec else None,
                       session_id=session_id)
            # R16-1 (rider 16): fail-loud delivery — an anchored consult
            # that billed nothing but failed must never deliver a silently
            # bannerless body. Park a visible failure banner (same park/
            # consume machinery as success banners) so the delivered body
            # carries the failure same-turn. Fail-open, never breaks the
            # flash passthrough.
            try:
                from .. import debug_banner as _fdb
                if _fdb.debug_banner_enabled() and rec:
                    _fail_banner = _fdb.format_banner(
                        lane="anchor", trigger="consult_failed",
                        model=_fail_model or "unknown",
                        endpoint="", tokens_in=0, tokens_out=0,
                        est_cost=0.0, latency_s=0.0, retries=0,
                        task_id=str(rec.get("task_id") or ""),
                        session_id=session_id)
                    _fail_banner = ((_fail_banner or "").rstrip()
                                    .removesuffix("·").rstrip()
                                    + " | anchored_call_failed ·")
                    if _fail_banner:
                        _fdb.park_anchor_banner(session_id, _fail_banner,
                                                task_id=str(rec.get("task_id") or ""))
            except Exception:  # noqa: BLE001 — banner never breaks the lane
                pass
            try:
                _HUB_PORTS.router_tools.count("route_skipped")
                _HUB_PORTS.router_tools.note_skip_reason("anchored_call_failed" if rec else "no_swap")
            except Exception:  # noqa: BLE001
                pass
            return next_call(request)

        envelope = outcome[1]
        # Deliver the frontier answer to flash as a tool-result-style envelope
        # appended to the request payload (advisory data, not a user rewrite).
        # R8h: envelope text (frame + temporal body) built by frames.py —
        # single source of truth for BOTH lanes' frame text.
        modified = _HUB_PORTS.copy.deepcopy(request)
        msgs = modified.get("messages")
        if isinstance(msgs, list):
            from .. import frames as _frames
            # R34-12 item 8: HARD CAP at the ANCHOR INJECTION SEAM.
            # The 8d cap lived only inside anchor_exec.maybe_execute_anchored
            # and only when its execution-directive detector fired — the live
            # dispatch brief did not match that detector, so a 4033-char
            # envelope rode into the turn (anchor_chars=4033 at L1) and the
            # turn answered with it. At L1 the advisory is supporting
            # material: cap the injected answer HERE, regardless of how the
            # turn was classified, so an oversized advisory is impossible.
            try:
                from .. import anchor_exec as _axcap
                from .. import debug_banner as _dbcap

                if _dbcap.debug_banner_level() >= 1:
                    _raw_answer = envelope.get("answer")
                    _raw_n = len(str(_raw_answer or ""))
                    # R34-19N: same source of truth the request was sized
                    # from — what we bought is what we may inject.
                    _cap = int(_axcap.advisory_char_budget())
                    if _raw_n > _cap:
                        envelope["answer"] = str(_raw_answer or "")[:_cap]
                        envelope["advisory_truncated"] = True
                        envelope["advisory_only"] = True
                        _HUB_PORTS._log_route(
                            "PRE", event_detail="anchor_advisory_capped",
                            reason="l1_bounded_advisory",
                            session_id=session_id,
                            **{"from": _raw_n, "to": _cap})
            except Exception:  # noqa: BLE001 — framing never breaks the consult
                _HUB_PORTS.logger.debug("anchor advisory cap error", exc_info=True)
            _kind = str(envelope.get("kind") or "")
            # R9-9 (rider 9): the envelope's provenance stamps (model + cost,
            # written by anchor_exec) ride INTO the delivered advisory — the
            # tool-stream text is self-contained discrimination.
            _st_model = envelope.get("model")
            _st_cost = envelope.get("cost")
            if _kind == "orientation":
                advisory = _frames.orientation_advisory(
                    envelope.get("producer"), envelope.get("route_id"),
                    envelope.get("answer"), model=_st_model, cost=_st_cost)
            else:
                advisory = _frames.reflection_advisory(
                    _kind, envelope.get("producer"), envelope.get("route_id"),
                    envelope.get("limitations"), envelope.get("answer"),
                    model=_st_model, cost=_st_cost)
            # R34-14 item 1: a consult that resolves AFTER its turn closed is
            # DISCARDED here — never appended to a dead turn's context, never
            # billed-and-ignored silently. `note_advisory_injected` returns
            # False and logs `advisory_after_turn_close delta_s=<n>` +
            # `advisory_orphaned_post_close`. The seam instruction is skipped
            # too: with no advisory in context there is nothing to proceed on.
            _inject_ok = True
            try:
                from .. import advisory_consumption as _ac
                _last_user = ""
                for _m in reversed(msgs):
                    if isinstance(_m, dict) and _m.get("role") == "user":
                        _last_user = str(_m.get("content") or "")
                        break
                _inject_ok = bool(_ac.note_advisory_injected(
                    session_id, _last_user,
                    chars=len(str(envelope.get("answer") or "")),
                    envelope_chars=len(str(advisory or ""))))
            except Exception:  # noqa: BLE001 — ledger never blocks delivery
                _inject_ok = True
            if not _inject_ok:
                # Orphaned post-close: drop the envelope and hand the turn
                # back untouched (the original request, no advisory).
                return next_call(request)
            # M40-08: the higher-self envelope is a PLATFORM carrier, not the
            # model's own turn. It goes through the one boundary on `system`;
            # the envelope text (frame + body) is preserved — the fix moves the
            # emission, it does not silence it.
            # M104: the injected advisory is the EMIT-FIELDS block — the same
            # bytes the render edge will show (normalise is idempotent, so
            # the render's own call returns this text unchanged). Inject ==
            # render for the frontier lane now, not a scraper's afterthought.
            # M113 D1: BOTH edges go through the ONE `compose("frontier", ...)`
            # builder — the field block main reads IS the block the reader
            # sees; only the envelope (platform rule marker vs RENDER/1 header)
            # and the timing differ.
            _adv_emit = advisory
            _ef_hs = None
            try:
                # G3a probe (tests/test_v6345_frontier_schema.py) keys on the
                # `emit_fields` name; kernel/schema exports it as an alias of
                # fields.py (canonical path) so the failure path stays testable.
                from ..kernel.schema import emit_fields as _ef_hs
            except Exception:  # noqa: BLE001 — the schema never costs a block
                # v6.34.5 G3a: a silent except hid a wrong-depth import
                # (`.features` inside the `gate` package) and the advisory
                # went out RAW. One row so it can never hide again.
                try:
                    _HUB_PORTS._log_route(
                        "PRE", event_detail="emit_fields_import_failed",
                        lane="frontier", session_id=str(session_id or ""))
                except Exception:  # noqa: BLE001 — observability never blocks delivery
                    pass
            if _ef_hs is not None:
                try:
                    _norm_f = _ef_hs.compose("frontier", advisory)
                    if _norm_f:
                        _adv_emit = _norm_f
                except Exception:  # noqa: BLE001 — the schema never costs a block
                    _adv_emit = advisory
            # v6.34.0 D3: the frontier advisory is lane material now — the ONE
            # unified injector writes it into the single carrier below.
            # M104d: the frontier PRE advisory inject now has its own row.
            # It had none — the hooded lane's `higher_self_pair` row proved the
            # consult ran, never that the text reached the model. One row per
            # inject: chars is the block actually handed over.
            try:
                # v6.34.1 C5: NOTE time only — the actual-delivery row
                # `frontier_advisory_injected` is written by the unified
                # injector when the block lands in a carrier.
                _HUB_PORTS._log_route(
                    "PRE", event_detail="frontier_advisory_noted",
                    chars=len(_adv_emit or ""),
                    session_id=str(session_id or ""))
            except Exception:  # noqa: BLE001 — observability never blocks delivery
                pass
            # Part F: record the exact consult text injected into main.
            try:
                from .. import pre_render as _prer_hs
                _reason_f = str((rec or {}).get("reason") or "")
                if _reason_f.startswith("risk"):
                    _trig_f = "risk"
                elif _reason_f == "complexity_orientation":
                    _trig_f = "complexity"
                elif _reason_f == "orientation" or _kind == "orientation":
                    _trig_f = "orientation"
                else:
                    _trig_f = ""
                _prer_hs.note_lane_material(str(session_id or ""),
                                            "frontier", _adv_emit,
                                            trigger=_trig_f)
            except Exception:  # noqa: BLE001
                pass
            # (2026-09-09) Seam instruction - mirror of the uncensored render seam:
            # after the advisory envelope, explicitly instruct the main model to
            # PROCEED with the task. Higher-self produced the data; the main model
            # must now do the work and answer the user.
            # R41/M40-07: marked with its own platform rule id and appended at
            # most once per context — replay can attribute this carrier to the
            # platform. `system`, never `user`: a platform block in the user
            # channel is read as a genuine user turn.
            _frames.inject_platform_rule(
                request, _frames.HS_SEAM_INSTRUCTION_RULE_ID,
                _frames.HS_SEAM_INSTRUCTION, session_id=str(session_id or ""),
                role="system")
        # R19.2: merge any midturn advisory envelopes into the anchored
        # path too (advisory data appended, never a rewrite).
        # M40-08 (anchored path): same boundary as the non-anchored flush above
        # — one joined envelope, `system`, never an assistant-role append.
        if _mt_advisories:
            _envs_a = [str(a) for a in _mt_advisories if a]
            if _envs_a:
                from .. import frames as _frames_am

                # M113 C3: one string, injected and noted.
                _mt_text_a = "\n\n".join(_envs_a)
                # v6.34.0 D3: lane material only — the unified injector below
                # puts it in the ONE carrier.
                try:
                    from .. import pre_render as _prer_am
                    _prer_am.note_lane_material(str(session_id or ""),
                                                "decision",
                                                _mt_text_a,
                                                trigger="midturn")
                except Exception:  # noqa: BLE001
                    pass
        # v3.6 §10.2 debug banner — frontier anchor success fire point. Banner
        # rides the ADVISORY ENVELOPE (model context) data only; the user-facing
        # canonical content is untouched here (the anchor result enters as tool
        # data, not the delivered turn). Data = in-process tap values (no
        # ledger re-read); narrow boundary — a banner failure changes nothing.
        try:
            from .. import debug_banner as _db

            if _db.debug_banner_enabled():
                _ep = rec.get("endpoint")

                def _ep_get(obj, key, default=""):
                    """AnchorEndpoint may be a dataclass OR a dict — read either."""
                    try:
                        if isinstance(obj, dict):
                            return obj.get(key, default)
                        v = getattr(obj, key, default)
                        return default if v is None else v
                    except Exception:  # noqa: BLE001
                        return default

                _model = str(_ep_get(_ep, "model") or "")
                _base = str(_ep_get(_ep, "base_url") or "")
                _host = _base.split("://", 1)[-1].split("/", 1)[0] if _base else ""
                # tokens: pulled from the last tokens-ledger record written by
                # this same call (in-process values threaded via record; a
                # bounded tail read of 1 line — no full ledger re-read).
                _ti, _to, _cost = _HUB_PORTS._banner_tokens_from_last_write("anchor", session_id)
                _banner = _db.format_banner(
                    lane="frontier-anchor", trigger=str(rec.get("mode") or "anchored"),
                    model=_model, endpoint=_host, tokens_in=_ti, tokens_out=_to,
                    est_cost=_cost, latency_s=0.0, retries=0,
                    task_id=str(rec.get("task_id") or ""), session_id=session_id,
                    route_id=str(rec.get("route_id") or ""))
                # R9-7 (rider 9): reconcilable row ref on the consult banner —
                # the billed frontier consult's decision-ledger row id (stashed
                # by anchor_exec; 'ledger-row MISSING' when the write failed)
                # — same fail-loud contract as the decision-lane banner.
                _frow = rec.get("frontier_ledger_row")
                if not _frow:
                    try:
                        # R10-2 (rider 10): rec is a PRE-EXECUTION peek copy
                        # (peek_pending_swap returns dict(rec)); the row id
                        # is written on the LIVE record inside
                        # maybe_execute_anchored — reconcile from the
                        # session-scoped last-write accessor.
                        from .. import anchor_exec as _ax

                        _frow = _ax.last_frontier_row(session_id)
                    except Exception:  # noqa: BLE001 — fail-open MISSING
                        _frow = 0
                _row_marker = ("row=%s" % int(_frow) if _frow
                               else "ledger-row MISSING")
                if _banner:
                    _banner = str(_banner).rstrip()
                    if _banner.endswith("·"):
                        _banner = _banner[:-1].rstrip()
                    _banner = "%s | %s ·" % (_banner, _row_marker)
                if _banner:
                    # M47-23 (owner ruling 2026-11-15): "make 100% sure that banner
                    # is sent in last and final response if router lane was
                    # triggered". Parking is best-effort — it can raise, or a
                    # delivery edge can consume before this PRE leg lands — so the
                    # rendered segment is ALSO stashed for the turn's final
                    # delivery, which promotes it if the park never lands.
                    try:
                        from ..features.banners import turn_record as _turn_st

                        _turn_st.stash_pending(session_id, _banner)
                    except Exception:  # noqa: BLE001 — stash never breaks a lane
                        pass
                    try:
                        _db.park_task_banner(
                            session_id, str(rec.get("task_id") or ""),
                            "pre", _banner)
                        _HUB_PORTS._log_route("PRE", event_detail="anchor_banner_parked",
                                   session_id=session_id)
                    except Exception:
                        pass
                if _banner:
                    # R9 hotfix: build_banner_record carries event_detail
                    # ("debug_banner") + lane ("frontier-anchor"); override
                    # event_detail rather than passing it twice (TypeError
                    # trap — swallowed except discarded the parked banner).
                    _rec_an = _db.build_banner_record("frontier-anchor", str(rec.get("task_id") or ""),
                                                      trigger=str(rec.get("mode") or "anchored"),
                                                      model=_model, tokens_in=_ti, tokens_out=_to,
                                                      est_cost=_cost, latency_s=0.0, retries=0,
                                                      route_id=rec.get("route_id"), gate="",
                                                      session_id=session_id)
                    _rec_an["event_detail"] = "debug_banner_emitted"
                    _rec_an["lane"] = "anchor"
                    _HUB_PORTS._log_route("PRE", **_rec_an)
        except Exception:  # noqa: BLE001 — §10.4-H failure isolation
            _HUB_PORTS.logger.debug("uncensored-router debug_banner (anchor) error", exc_info=True)
        _HUB_PORTS._log_route("PRE", event_detail="anchor_route_fired",
                   lane=_HUB_PORTS.router_core.LANE_COMPLEXITY, mode=rec.get("mode"),
                   route_id=rec.get("route_id"), task_id=rec.get("task_id"),
                   anchor_chars=len(str(envelope.get("answer") or "")),
                   session_id=session_id)
        # v6.34.0 D2/D3: ONE carrier per provider call — every pending lane
        # block (frontier advisory, midturn advisory, audit anticipate) rides it.
        try:
            from ..pipeline.emit import inject as _ui_an

            _tid_an = _ui_an._turn_id(str(session_id or ""))
            _n_an = _ui_an.inject_turn_emit(
                modified, str(session_id or ""), turn_id=_tid_an,
                seam="llm_execution", log=_HUB_PORTS._log_route)
            if _n_an:
                _HUB_PORTS._log_route("PRE", event_detail="unified_inject_execution",
                                  blocks=_n_an, session_id=session_id)
        except Exception:  # noqa: BLE001 — injection never breaks the call
            _HUB_PORTS.logger.debug("unified emit inject (anchor) error", exc_info=True)
        # M50-02 F2: the "anchored" counter is an OUTCOME, counted here where a
        # delivered envelope proves the consult produced something. It used to
        # be incremented at PRE fire time (dispatcher_pre), before anyone knew
        # whether the route returned content — so an empty finish=length route
        # was counted as anchored AND as skipped. Success and failure are now
        # exclusive: this line or the route_skipped count above, never both.
        try:
            _HUB_PORTS.router_tools.count("anchor_route_fired")
        except Exception:  # noqa: BLE001
            pass
        return next_call(modified)
    except Exception:  # noqa: BLE001 — must never break the provider call
        try:
            return next_call(request)
        except Exception:  # noqa: BLE001
            return None


def terminal_body(*, command: str = "", output: Any = None,
                                 returncode: int = 0, task_id: str = "",
                                 env_type: str = "",
                                 **context) -> None:
    try:
        from ..core.telemetry import seam_probe_fire

        seam_probe_fire("transform_terminal_output")
    except Exception:  # noqa: BLE001 — probe never breaks the seam
        pass
    # R34-12 item 9: a tool actually ran in this turn — the work invariant's
    # counter (advisory_consumption.close_turn reads it at turn end).
    try:
        from .. import advisory_consumption as _actool

        _actool.note_tool_activity(
            str(context.get("session_id") or task_id or ""))
    except Exception:  # noqa: BLE001 — observability never breaks the seam
        pass
    # R34-17: a terminal tool result means a terminal RAN in this turn — the
    # work predicate's authoritative signal (the echo guard must never call a
    # turn with a terminal run "no work").
    try:
        from .. import work_signal as _wst

        _wst.note_terminal_activity(
            str(context.get("session_id") or task_id or ""), str(command or ""))
    except Exception:  # noqa: BLE001 — predicate never breaks the seam
        pass
    """R19.2 ADDENDUM 4 — SEAM 1: transform_terminal_output platform hook.
    Core fires this after EVERY terminal tool result, mid-run (live-verified
    seam; transform_tool_result is dead-from-birth on 0.21.4). The single
    tool output IS the delta. Detection + ledger (seam=terminal) + pending-
    advisory staging only: NEVER returns a string (the platform replaces
    the result with the first string return), never blocks. Fail-open on
    any error. Session key: task_id when core provides one, else a shared
    active-session bucket."""
    try:
        from .. import decision_midturn as _dmt
        _key = _dmt._sanitize_session_key(
            context.get("session_id") or task_id or "")
        if not _key:
            # FIX 3 observability: log the RAW context keys (debug) so a
            # stale/foreign key source is diagnosable — never log values.
            _HUB_PORTS.logger.debug(
                "uncensored-router: terminal seam session-key fallback;"
                " context keys=%s", sorted(context.keys()))
            _key = "active-session"
        _dmt.on_terminal_output(_key, "terminal", output, _dmt.SEAM_TERMINAL)
    except Exception:  # noqa: BLE001 — never break the tool result
        _HUB_PORTS.logger.debug("uncensored-router transform_terminal_output hook error",
                     exc_info=True)
        return None
    return None


# ---------------------------------------------------------------------------
# M04-07H (S5 step 7): the three hub-level helpers retired from
# gate/orchestration.py. They are the last behaviour that still lived in the
# shim; the shim is now a pure import-path alias.
# ---------------------------------------------------------------------------

def take_decl_strip(session_id: str) -> int:
    """Read and clear the declaration strip count (one read per turn)."""
    try:
        return int(_DECL_STRIP_BYTES.pop(str(session_id or ""), 0) or 0)
    except Exception:  # noqa: BLE001
        return 0


def _decision_wait_before_consume(budget: float = 0.0) -> None:
    """R8-2 (rider 8): bounded wait for in-flight decision consult workers
    to park their banner BEFORE a POST delivery edge consumes the parked
    slot. Live root cause (analyst B3 row 105, single-shot): the async
    worker parks AFTER this turn's POST consume — consult billed, banner
    never delivered (single-shot sessions have no next turn). Bounded by
    decision.post_worker_wait (default 20s; 0 disables).
    R20-D3 (rider 20): budget (seconds, >0) CAPS the total wait — the host
    plugin runner kills the transform callback at 30s and then skips later
    invocations, orphaning parked banners (park-without-capture). The wait
    never pushes the hook past the budget; workers still park and the
    R19.21 re-park/redeliver contract covers the miss. Never raises."""
    try:
        from .. import decision as _dw

        _wait = float(_dw._cfg().get("post_worker_wait", 20) or 0)
        if budget and budget > 0:
            _wait = min(_wait, float(budget))
        if _wait > 0:
            _t0 = time.monotonic()
            _dw.wait_for_workers(_wait)
            _elapsed = time.monotonic() - _t0
        else:
            _elapsed = 0.0
        # R16-4 (rider 16): the anchor retry worker (timed-out consult
        # re-entered with an extended budget) parks the verdict banner the
        # moment it lands — a POST edge must wait bounded for it too, or the
        # same-turn delivery window closes before the verdict parks (live:
        # analyst luna-pro first probe >300s, 'staged / verdict pending' with
        # no verdict on any same-turn edge).
        try:
            from .. import anchor_exec as _ax

            _rwait = _wait
            if budget and budget > 0:
                _rwait = min(_rwait, max(0.0, float(budget) - _elapsed))
            if _rwait > 0:
                _ax.wait_for_anchor_retries(_rwait)
        except Exception:  # noqa: BLE001 — wait must never break delivery
            pass
    except Exception:  # noqa: BLE001 — wait must never break delivery
        pass


def _recover_orphan_anchor_swap(session_id: str) -> None:
    """R16-2c (rider 16): POST-edge orphan recovery. A staged anchor swap
    that is STILL pending when a delivery edge runs means no llm_execution
    pass of the turn ever consumed it (hook seam miss — live: analyst A2
    declared 'ask your higher self' ask staged at 17:47:22, zero anchor
    events, 0 banners 0 rows). Consume the orphan and re-enter the anchor
    with the staged payload copy through the R16-4 bounded retry worker:
    the consult bills, ledgers, and its verdict parks for the earliest
    delivery edge — never silently orphaned again. Never raises."""
    try:
        if not session_id:
            return
        from .. import anchor_exec as _ax

        rec = _pending.pending_model_swap(session_id)
        if not rec:
            return
        _payload = rec.get("payload")
        _ep = rec.get("endpoint")
        if not _payload or _ep is None:
            _HUB_PORTS._log_route("POST", event_detail="anchor_orphan_unrecoverable",
                       reason="no_payload" if not _payload else "no_endpoint",
                       task_id=str(rec.get("task_id") or ""),
                       session_id=session_id)
            return
        _HUB_PORTS._log_route("POST", event_detail="anchor_orphan_recovered",
                   task_id=str(rec.get("task_id") or ""),
                   route_id=str(rec.get("route_id") or ""),
                   session_id=session_id)
        _ax.retry_anchored_async(session_id, rec, copy.deepcopy(_payload),
                                 _ep, base_timeout=300)
    except Exception:  # noqa: BLE001 — recovery must never break delivery
        logger.debug("orphan anchor swap recovery error", exc_info=True)

