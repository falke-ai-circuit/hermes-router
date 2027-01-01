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
