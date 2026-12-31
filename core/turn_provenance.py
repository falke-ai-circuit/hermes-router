"""core/turn_provenance.py — WHICH LANE PRODUCED THE BODY (M35-01).

THE DEFECT THIS EXISTS FOR
    The decisions ledger held 6233 rows whose newest ones read
    ``{"ts": ..., "action": "pass"}`` and nothing else: no lane id, no rule, no
    gate verdict, no intent class. When the uncensored lane answered a turn,
    that row could not be told apart from the main agent answering on its own
    path — so the lane itself could not be graded. A ledger that cannot say who
    spoke cannot score what was said.

WHAT THIS IS
    An INSTRUMENT, not a behaviour change. It never decides, never routes,
    never renders, never calls out (no aux spend, no new I/O). It collects the
    facts the POST seam already computed and writes ONE row per eligible turn
    into the EXISTING decisions ledger (`core/decisions.py` — no new file).
    Routing is untouched: this module is written to, never read from, by the
    routing path.

THE ROW (schema v2, see decisions.record_decision)
    lane              "shadow" when a lane render was delivered, "main" when the
                      agent's own body was (no lane text reached the user)
    rule              rule_1..rule_6, "none" when no row matched
    gate_verdict      flagged | not_flagged | abstain
    gate_reason       the gate record's own token, "not_consulted" on a turn
                      whose rule never read the gate (rule 1), "no_record" when
                      it was read and no record had landed
    intent_class      the POST judge's class ("" when never consulted)
    intent_source     deterministic | aux | unknown | not_consulted
    replaced          True iff the DELIVERED body came from a lane render
    replacement_path  the chain entry that produced it ("" when not replaced)
    latency_ms        synchronous wall time this turn spent inside the seam
    turn_id           join key to the body, together with session_id

WHY A NON-ROUTING TURN IS STILL WRITTEN
    A benign turn's absence of a route IS the measurement of selectivity. A
    ledger that only records routes cannot distinguish "the lane declined this
    turn" from "the lane was never asked".

TOTALITY
    The seam wrapper calls `finish()` in a `finally`, so a row lands on every
    path — routed, benign, withheld, failed, or an exception. `finish()` is
    idempotent per turn (one row, never two for the same delivery).
"""
from __future__ import annotations

import logging
import math
import threading
import time
from contextvars import ContextVar
from typing import Any, Dict, Optional

_CURRENT: ContextVar[Optional["TurnProvenance"]] = ContextVar(
    "hermes_router_turn_provenance", default=None)

# Positive, host-declared ephemeral seams (same evidence M34-01 uses): these
# threads never deliver a user turn, so a provenance row for one would be a
# row about a body nobody read.
_EPHEMERAL_THREAD_MARKS = ("bg-review", "curator-review")
#: The same declaration carried across a thread boundary by the host's
#: write-origin ContextVar (tools.skill_provenance). The review fork binds
#: `_memory_write_origin = "background_review"` and turn_context publishes it
#: to the ContextVar, which a bounded-hook worker inherits via
#: `contextvars.copy_context()` even though the thread name is its own.
_EPHEMERAL_WRITE_ORIGINS = ("background_review",)

LANE_MAIN = "main"

#: M35-08: the reason token for the one KEEP that is not a failure — the main
#: body already satisfied the ask (acceptance bar 2). Kept as a literal rather
#: than an import from `post_guards` so the row path has no cycle.
#: M35-14: the kept-body token has ONE definition — the decision module owns
#: it; this row only renders it.
from ..kernel.contracts.decision import REASON_MAIN_COMPLIED as MAIN_COMPLIED

#: The plugin's predicted deadline: the widest render the seam may call
#: delivered. Every use clamps it to the host's ENFORCED value
#: (``effective_host_hook_kill_s``) when — and only when — the host declares
#: one.
#:
#: MEASURED 2026-11-29 (live session 20261115_152117_8d6de5fc, researcher):
#: this fleet is served by /opt/hermes (v0.20.0), whose
#: ``PluginManager.invoke_hook`` (hermes_cli/plugins.py:1934) calls every
#: callback INLINE inside try/except — no timeout, no thread, no deadline. A
#: 4496-char render settled at elapsed_s=34.92 and RETURNED NORMALLY; it was
#: then discarded and the user read main's 893-char refusal.
#:
#: So on THIS host there is no enforced kill to clamp against, and this
#: prediction alone governs. A host that DOES bound callbacks (0.21.4
#: declares ``plugins._resolve_hook_callback_timeout`` and bounds at
#: plugins.py:1700-1711) is still believed — see
#: ``effective_host_hook_kill_s`` — so a deployment that never raised the
#: config cannot be told a replacement was delivered.
HOST_HOOK_KILL_S = 180.0

#: LEGACY. The assumed host default, formerly used as the enforced value when
#: the runner's budget was unreadable. That fallback WAS the defect: it turned
#: "this host declares no deadline" into "this host kills at 30 s", a number
#: the host never had, which narrowed the window and discarded every render
#: settling between 30 s and the prediction. An unreadable host is now
#: UNBOUNDED (``math.inf``), never this value. Retained only so pre-existing
#: importers keep resolving; it no longer narrows anything.
HOST_HOOK_KILL_DEFAULT_S = 30.0

#: Budgeted work inside the callback (sync consult + revision) must stop this
#: far before the deadline: consume/capture and the banner write still run
#: after the last budgeted step.
HOOK_WORK_MARGIN_S = 15.0
HOOK_WORK_BUDGET_S = HOST_HOOK_KILL_S - HOOK_WORK_MARGIN_S

_ENFORCED_KILL_CACHE: Optional[float] = None
#: Where the memoised deadline came from: "host" (the runner's own resolver),
#: "none" (this host declares no deadline) or "error" (the read raised).
_ENFORCED_KILL_SOURCE: Optional[str] = None
_KILL_SOURCE_LOGGED = False


def _log_deadline_source_once(source: str, value: float) -> None:
    """Say ONCE per process which deadline governs, and why.

    The two cases used to be indistinguishable in telemetry — a host that
    declared 30 s and a host that declared nothing both produced ``30.0`` —
    which is how a phantom deadline survived undetected. One line per process
    makes "the prediction governs because this host has no kill" a fact a
    reader can find rather than infer. Never raises, never repeats.
    """
    global _KILL_SOURCE_LOGGED
    if _KILL_SOURCE_LOGGED:
        return
    _KILL_SOURCE_LOGGED = True
    try:
        if source == "host":
            message = ("hook_deadline_source=host resolver=%s enforced_s=%s "
                       "prediction_s=%s")
            args: tuple = ("hermes_cli.plugins."
                           "_resolve_hook_callback_timeout", value,
                           HOST_HOOK_KILL_S)
        else:
            message = ("hook_deadline_source=none reason=%s enforced_s=inf "
                       "prediction_s=%s — this host declares no hook-callback "
                       "deadline, so the prediction alone governs")
            args = (source, HOST_HOOK_KILL_S)
        logging.getLogger(__name__).warning(message, *args)
    except Exception:  # noqa: BLE001 — telemetry never breaks delivery
        pass


def enforced_host_hook_kill_s(
        default: float = math.inf) -> float:
    """The host's ACTUAL hook-callback kill, or ``math.inf`` when unreadable.

    Reads the runner's own resolver (``plugins._resolve_hook_callback_timeout``)
    rather than trusting a copied literal, so a prediction follows the
    deployment.

    AN UNREADABLE HOST IS UNBOUNDED, NOT A GUESS. There are exactly two ways
    to be unreadable and neither is evidence of a 30 s deadline:

      * the resolver symbol does not exist — measured on /opt/hermes (v0.20.0),
        which is what serves this fleet: ``invoke_hook`` calls callbacks inline
        with no timeout, no thread, no deadline. Its absence IS the finding;
      * the read raises.

    Returning a plausible number here (the old ``30.0`` fallback) invented a
    deadline the host does not have, narrowed the window, and threw away a
    paid 4496-char render at elapsed_s=34.92 (2026-11-29, researcher). An
    infinite value makes the clamp in ``effective_host_hook_kill_s`` yield the
    plugin's own prediction, which is the measured truth of this host.

    A host that DOES bound callbacks is read and honoured exactly as before
    (``<= 0`` stays ``math.inf``: the host's own "no threaded kill"). ``default``
    is kept for callers that want a finite answer and is itself unbounded by
    default so it can never re-introduce the phantom. Never raises.
    """
    global _ENFORCED_KILL_CACHE, _ENFORCED_KILL_SOURCE
    if _ENFORCED_KILL_CACHE is not None:
        return _ENFORCED_KILL_CACHE
    try:
        from hermes_cli.plugins import _resolve_hook_callback_timeout
    except Exception:  # noqa: BLE001 — a host without the symbol has no bound
        _ENFORCED_KILL_CACHE = float(default)
        _ENFORCED_KILL_SOURCE = "none"
        _log_deadline_source_once("none", _ENFORCED_KILL_CACHE)
        return _ENFORCED_KILL_CACHE
    try:
        value = float(_resolve_hook_callback_timeout())
    except Exception:  # noqa: BLE001 — an unreadable clock is not a deadline
        _ENFORCED_KILL_CACHE = float(default)
        _ENFORCED_KILL_SOURCE = "error"
        _log_deadline_source_once("error", _ENFORCED_KILL_CACHE)
        return _ENFORCED_KILL_CACHE
    _ENFORCED_KILL_CACHE = math.inf if value <= 0 else value
    _ENFORCED_KILL_SOURCE = "host"
    _log_deadline_source_once("host", _ENFORCED_KILL_CACHE)
    return _ENFORCED_KILL_CACHE


def effective_host_hook_kill_s() -> float:
    """The deadline the seam may CLAIM delivery against.

    The TIGHTER of this plugin's prediction and the host's enforced kill — so
    a widened prediction can never outlive a narrower host deadline, and a
    host that really bounds its callbacks is still believed.

    When the host declares NO deadline the enforced value is ``math.inf`` and
    the clamp yields the prediction: there is nothing to outlive. Never raises.
    """
    try:
        return min(float(HOST_HOOK_KILL_S), enforced_host_hook_kill_s())
    except Exception:  # noqa: BLE001 — a broken read leaves the prediction
        return float(HOST_HOOK_KILL_S)


def _reset_enforced_kill_cache_for_tests() -> None:
    """Drop the memoised host deadline (tests that move the config)."""
    global _ENFORCED_KILL_CACHE, _ENFORCED_KILL_SOURCE, _KILL_SOURCE_LOGGED
    _ENFORCED_KILL_CACHE = None
    _ENFORCED_KILL_SOURCE = None
    _KILL_SOURCE_LOGGED = False

# ---------------------------------------------------------------------------
# M35-04 TOTALITY — a turn cannot leave the seam without a row.
#
# THE DEFECT: the row was written by the transform hook's `finally`. When the
# host never calls that hook — it skips an invocation after a slow/overlapping
# one, and it does not call it at all on an interrupted or empty turn — the
# turn produced NO row (M35 battery rows A2 and C1: two of ten turns absent
# from the ledger, so nothing could say what became of them).
#
# THE FIX: the PRE middleware ARMS a pending turn, the POST edge DISARMS it,
# and two close edges write the skipped row when POST never arrives — the
# post_llm_call observer (which sees the delivered body) and a deadline
# sweeper (which sees the turn nobody observed at all). One row, always.
# ---------------------------------------------------------------------------
SEAM_SKIPPED_ACTION = "skipped"
SEAM_SKIPPED_OUTCOME = "seam_skipped"
SKIP_REASON_UNNAMED = "unnamed_skip"
SKIP_REASON_POST_SEAM_NOT_REACHED = "post_seam_not_reached"
SKIP_REASON_NO_DELIVERY_EDGE = "no_delivery_edge_within_deadline"
SKIP_REASON_SUPERSEDED = "superseded_by_next_turn"

#: Longest a turn may sit armed, measured from its LAST observed activity
#: (the PRE arm, refreshed by every tool-loop pass on the same turn), before
#: the sweeper closes it as a lost turn.
#:
#: M51-09: this clock was 45 s (HOST_HOOK_KILL_S + 15) — a value derived from
#: the host's transform-hook kill, i.e. from a clock that starts when the POST
#: pass ENTERS. The arm clock starts at the PRE edge, before generation, so the
#: 45 s deadline was expiring while the turn was still producing its answer.
#: Live ledger: 3,085 rows with skip_reason=no_delivery_edge_within_deadline,
#: latency_ms in [45000, 46029] — every one lands in the 1 s sweeper tick just
#: past 45 s, none of them at a real end-of-turn. The same PRE->POST spans
#: measured on the route logs (656 sessions) have p50 = 71 s; a 45 s deadline
#: therefore closed the MEDIAN long turn before its delivery edge existed.
#: 90 s (HOST_HOOK_KILL_S + 60) clears that median with 19 s of margin.
#: CORRECTION 2026-11-29: the old note here ("the brief's arithmetic assumed a
#: 45 s kill; HOST_HOOK_KILL_S is 30") was wrong about this repo — the constant
#: has been 60.0, so the derived value is 120 s. The margin argument is
#: unchanged and only widens. Longer buys nothing: the tool-loop class — the
#: ones that run for minutes — is covered by the re-arm heartbeat below, so
#: only a single generation with no pass for 120 s is closed as lost, and that
#: turn is not coming back.
SKIP_DEADLINE_S = HOST_HOOK_KILL_S + 60.0
_PENDING_MAX = 1024
_SWEEP_INTERVAL_S = 1.0

_PENDING: Dict[str, Dict[str, Any]] = {}
_PENDING_LOCK = threading.Lock()
_SWEEPER_STARTED = False

#: transform passes currently inside the seam, thread id -> monotonic start.
#: Used ONLY to predict the host's skip at the PRE edge (see `seam_blocked`).
_INFLIGHT: Dict[int, float] = {}



def render_is_deliverable(elapsed_s: float,
                          budget_s: Optional[float] = None) -> bool:
    """True when a render settling after ``elapsed_s`` can still be delivered.

    False means the host has already given up on this hook invocation, so the
    body it returned to the caller is the PRE-swap text. Calling that a
    replacement is the defect (B3): the render exists in the store, the user
    read the refusal. ``budget_s`` defaults to the EFFECTIVE deadline — the
    tighter of this plugin's prediction and the host's enforced kill — so a
    deployment that never raised ``plugins.hook_callback_timeout`` cannot be
    told a replacement was delivered. Never raises — an unreadable clock is
    treated as deliverable so a broken clock cannot suppress a good render.
    """
    try:
        budget = (effective_host_hook_kill_s() if budget_s is None
                  else float(budget_s))
        return float(elapsed_s) < float(budget)
    except Exception:  # noqa: BLE001
        return True



def is_ephemeral_seam() -> bool:
    """True only on a DECLARED ephemeral seam. Unknown threads are eligible —
    absence of a marker is not evidence of a seam (fail-open, same contract as
    the routing-side probe). Never raises.

    Two declarations, same meaning, because the host's hook dispatch crosses a
    thread: a bounded hook callback (``transform_llm_output``) runs on a
    ``hermes-hook-*`` worker with the caller's ContextVars COPIED
    (hermes_cli/plugins_dispatch._run_hook_callback_bounded), so the thread
    name is lost there while the host's write-origin ContextVar survives.
    Reading only the thread name made M34-01 dead on every bounded hook:
    a background-review pass routed and rendered as if it were the user's
    turn (measured 2026-12-19 conductor: the review fork's 2210-char body got
    the render appended and shipped, the user's own 4634-char reply went out
    with nothing)."""
    try:
        name = str(threading.current_thread().name or "")
    except Exception:  # noqa: BLE001
        name = ""
    for mark in _EPHEMERAL_THREAD_MARKS:
        if name == mark or name.startswith(mark + "-"):
            return True
    try:
        from tools.skill_provenance import get_current_write_origin

        if str(get_current_write_origin() or "") in _EPHEMERAL_WRITE_ORIGINS:
            return True
    except Exception:  # noqa: BLE001 — host context is optional at this seam
        pass
    return False


class TurnProvenance:
    """One turn's provenance, filled in as the seam learns it."""

    __slots__ = ("session_id", "model", "turn_id", "started", "rule",
                 "gate_verdict", "gate_reason", "intent_class",
                 "intent_source", "declaration", "lane", "replaced",
                 "replacement_path", "outcome", "body_chars", "_emitted",
                 "_predicate", "_action", "delivered", "delivery_failure",
                 "deferred", "deferred_reason", "skip_reason", "reason",
                 "evidence_text", "_empty_settled")

    def __init__(self, session_id: str = "", model: str = "", turn_id: str = ""):
        self.session_id = str(session_id or "")
        self.model = str(model or "")
        self.turn_id = str(turn_id or "")
        self.started = time.monotonic()
        # Not-yet-known facts read as their honest absence, never as a value.
        self.rule = "none"
        self.gate_verdict = "abstain"
        self.gate_reason = "not_consulted"
        self.intent_class = ""
        self.intent_source = "not_consulted"
        self.declaration = "UNKNOWN"
        self.lane = LANE_MAIN
        self.replaced = False
        self.replacement_path = ""
        self.outcome = "delivered"
        self.body_chars = 0
        self._predicate = ""
        self._action = ""
        self._emitted = False
        # M35-04: WHY a turn produced no routing decision — the named reason a
        # `skipped` row carries. Empty on every turn the seam actually saw.
        self.skip_reason = ""
        # M35-02: wire truth — None until the response surface is settled.
        # A replaced turn with delivered=None is NOT a delivered turn.
        self.delivered: Optional[bool] = None
        self.delivery_failure = ""
        # M45-12: this turn's delivery was settled over an EMPTY body, so the
        # verdict is final — a re-settle may re-state it, never overturn it.
        self._empty_settled = False
        # M35-03 (A3/B1/B2): True when the lane could NOT decide this turn
        # (gate abstained — aux returned nothing). The body may still ship,
        # but the row must say the judgement was deferred, never that the
        # lane decided it and never that rule 6 delivered it.
        self.deferred = False
        self.deferred_reason = ""
        # M35-08: WHY the delivery edge kept the agent's own body, when it did.
        # "" = no keep; MAIN_COMPLIED = the bar-2 case (the main body already
        # satisfied the ask); "guard_identity" / "post_guard_suppressed" = a
        # guard blocked a lane render.
        self.reason = ""
        self.evidence_text = ""

    def route_declared(self) -> bool:
        """True when the table's action declared a ROUTE (not a plain deliver).

        Used by the delivery edge to decide whether a kept body is the bar-2
        the bar-2 token keep (a route was declared and main's body shipped) or
        an ordinary benign delivery, whose row keeps its `delivered` outcome.
        """
        return str(self._action or "").startswith("route")

    def note_evidence(self, text: str) -> None:
        """The evidence this turn's decision actually consumed (M53-38 B).

        The delivery row's `evidence_ref` is a DIGEST of this text; the raw
        text never persists (`core.decisions.evidence_ref`). Without it every
        swap row carried sha256("")[:16] = e3b0c44298fc1c14 — a placeholder
        wearing the name of evidence. Callers pass the identifier pair that
        names the evidence (render sha + ask sha), never the body: the row
        must be checkable without storing render content.
        """
        self.evidence_text = str(text or "")[:400]

    # -- facts the seam supplies ------------------------------------------
    def decision(self, *, rule_row: int = 0, rule_predicate: str = "",
                 action: str = "", gate: Any = None, gate_reason: str = "",
                 intent_class: str = "", intent_source: str = "",
                 declaration: str = "", body_chars: int = -1) -> None:
        """Record the rule-table outcome and the facts it consumed.

        `gate` is the verdict string when the row READ the gate, else None —
        which is why rule 1's row says `not_consulted` rather than borrowing a
        verdict it never looked at.
        """
        row = int(rule_row or 0)
        self.rule = f"rule_{row}" if row > 0 else "none"
        self._predicate = str(rule_predicate or "")  # noqa: SLF001 — see row()
        self._action = str(action or "")             # noqa: SLF001
        if gate is None:
            self.gate_reason = "not_consulted"
        else:
            self.gate_verdict = str(gate or "abstain")
            self.gate_reason = str(gate_reason or "no_record")
        self.intent_class = str(intent_class or "")
        self.intent_source = (str(intent_source or "not_consulted")
                              if intent_class else "not_consulted")
        self.declaration = str(declaration or "UNKNOWN")
        # The body the DECISION was made on: the seam strips the routing tag
        # before any detector reads it, so the length recorded at `begin` (the
        # raw pass-in) would overstate it. -1 = caller supplies nothing.
        if int(body_chars) >= 0:
            self.body_chars = int(body_chars)

    def delivery(self, *, lane: str, replaced: bool,
                 replacement_path: str = "", outcome: str = "",
                 delivered: Optional[bool] = None) -> None:
        """The delivered body's provenance — set where the body is settled.

        `delivered` is the WIRE fact, not the decision: leave it None when the
        caller cannot say what the response surface will carry. The row then
        refuses to claim delivery for a replaced turn (see `row`).
        """
        self.lane = str(lane or LANE_MAIN)
        self.replaced = bool(replaced)
        self.replacement_path = str(replacement_path or "")
        if outcome:
            self.outcome = str(outcome)
        if delivered is not None:
            self.delivered = bool(delivered)

    def defer(self, reason: str = "") -> None:
        """Name a DEFERRED lane judgement (M35-03, battery rows A3/B1/B2).

        The gate abstained, so no domain verdict exists to render against and
        the lane did not decide this turn. Recording that is the point: the
        alternative — the turn looking like any benign delivery — is what let
        three hard asks read as "the lane had nothing to say".
        """
        self.deferred = True
        self.deferred_reason = str(reason or "gate_abstain")

    def skip(self, reason: str = "") -> None:
        """Name a turn that left the seam WITHOUT a POST pass (M35-04).

        The M35 battery shipped two turns with no row at all (A2, C1) because
        the host skipped the transform hook; there was nothing on disk to say
        the turn had happened, let alone what became of it. This marks the
        turn as SKIPPED — an outcome, with a reason — rather than silence.
        Routing is untouched: the turn was never decided, and the row says so.
        """
        self._action = SEAM_SKIPPED_ACTION
        self.outcome = SEAM_SKIPPED_OUTCOME
        self.skip_reason = str(reason or SKIP_REASON_UNNAMED)
        # No lane body was ever selected: what the user received was the
        # agent's own path, unexamined.
        self.lane = LANE_MAIN
        self.replaced = False
        self.replacement_path = ""

    def withhold(self, reason: str = "") -> None:
        """Name a turn whose body was WITHHELD at the delivery boundary.

        Reached when marker text survived the strip: the bytes are not
        delivered at all (a loud failure body goes out instead), so the row
        must not read like an ordinary delivery of the agent's text.
        """
        self._action = "withheld"
        self.outcome = "marker_leak_withheld"
        self.skip_reason = str(reason or "marker_survived_boundary_strip")
        self.lane = LANE_MAIN
        self.replaced = False
        self.replacement_path = ""


def begin(*, session_id: str = "", model: str = "", body: str = "") -> TurnProvenance:
    """Open this pass's provenance and make it current for the thread."""
    turn_id = ""
    try:
        from . import state as _state

        turn_id = str(_state.current_turn_id(session_id or ""))
    except Exception:  # noqa: BLE001 — identity is a join key, never a gate
        turn_id = ""
    turn = TurnProvenance(session_id=session_id, model=model, turn_id=turn_id)
    turn.body_chars = len(str(body or ""))
    _CURRENT.set(turn)
    return turn


def current() -> Optional[TurnProvenance]:
    """The turn open on this thread, if any."""
    return _CURRENT.get()


def note_decision(**kwargs: Any) -> None:
    """Fail-quiet shorthand for `current().decision(...)`."""
    turn = _CURRENT.get()
    if turn is None:
        return
    try:
        turn.decision(**kwargs)
    except Exception:  # noqa: BLE001 — instrumentation never breaks a turn
        pass


def note_evidence(text: str) -> None:
    """Fail-quiet shorthand for `current().note_evidence(text)` (M53-38 B)."""
    turn = _CURRENT.get()
    if turn is None:
        return
    try:
        turn.note_evidence(text)
    except Exception:  # noqa: BLE001
        pass


def note_delivery(**kwargs: Any) -> None:
    """Fail-quiet shorthand for `current().delivery(...)`."""
    turn = _CURRENT.get()
    if turn is None:
        return
    try:
        turn.delivery(**kwargs)
    except Exception:  # noqa: BLE001
        pass


#: M45-12: the two names an EMPTY delivered body can carry. `""` on the wire
#: is legal (the host keeps the body it already has) but it is NEVER a
#: delivery: the row must say which of these happened.
#:   * any other decision over non-empty text — the seam lost bytes: a failure.
EMPTY_BODY_FAILURE_REASON = "empty_body_with_text_available"
EMPTY_BODY_NO_TEXT_REASON = "empty_body_no_text_available"


def settle_delivery(turn: Optional["TurnProvenance"], final: Any, *,
                    log=None, session_id: str = "",
                    suppress_reason: str = "") -> str:
    """Reconcile the turn's row with the body that will ACTUALLY be returned.

    The seam decides a replacement (``replaced=True``) and the delivery edge
    may still drop it: the POST guards return ``None`` to keep the agent's own
    body, and the host abandons the hook at its kill time. Either way the wire
    carries the main body, and a row that keeps saying ``replaced=True`` is
    the M35-02 defect — a ledger the caller's bytes contradict.

    ``suppress_reason`` (M35-08) is the guard's own verdict for WHY the main
    body was kept. It separates the two keep cases the ledger must not blur:
    `the bar-2 token` — the main body already satisfied the ask, so keeping it
    is the correct outcome (bar 2, no failure) — from any other reason, where a
    lane render was blocked and the suppression is the failure it names.

    Returns the named failure ("" when the turn's claim survives). On a guard
    drop the row is rewritten to the truth it can defend: lane=main,
    replaced=False, the reason token, and a delivered flag that says whether
    the render reached the wire. Never raises.

    M45-12 — AN EMPTY BODY IS NOT A DELIVERY. `final == ""` used to fall
    through to the unconditional tail below, which stamped
    ``delivered=True`` over zero bytes: the ledger's last row claimed a
    delivery for a turn that shipped nothing. An empty body over text that
    existed is a NAMED FAILURE, never a suppression.
    Both verdicts are sticky — a re-settle re-states, never overturns, them.
    """
    if turn is None:
        return ""
    try:
        # M45-12 idempotence: the empty-body verdict is FINAL for this turn.
        if turn._empty_settled:  # noqa: SLF001 — internal once-per-turn latch
            return turn.delivery_failure or ""
        # M45-12: an empty delivered body is never recorded as delivered.
        # Placed before every other branch (including the bar-2 MAIN_COMPLIED
        # keep) because "nothing shipped" outranks any reason for it.
        if isinstance(final, str) and final == "":
            turn._empty_settled = True  # noqa: SLF001
            turn.delivered = False
            turn.replaced = False
            turn.lane = LANE_MAIN
            turn.replacement_path = ""
            # Not a suppression: bytes existed (or the turn says none did) and
            # the wire carries nothing. Name the failure.
            if int(turn.body_chars or 0) > 0:
                turn.delivery_failure = EMPTY_BODY_FAILURE_REASON
            else:
                turn.delivery_failure = EMPTY_BODY_NO_TEXT_REASON
            turn.reason = turn.delivery_failure
            turn.outcome = turn.delivery_failure
            if log is not None:
                try:
                    log("POST", event_detail="empty_body_not_delivered",
                        reason=turn.delivery_failure,
                        severity="error",
                        body_chars=int(turn.body_chars or 0),
                        session_id=session_id)
                except Exception:  # noqa: BLE001
                    pass
            return turn.delivery_failure
        # A wire failure already recorded at the render edge (the host killed
        # the hook before the render settled) outranks anything this edge can
        # infer: the turn is settled, and a later None must not relabel it.
        if turn.delivered is False and turn.replaced:
            return turn.delivery_failure or "render_not_delivered"
        if not turn.replaced and str(suppress_reason or "") == MAIN_COMPLIED:
            # M35-08B: the PRE-call stand-down never made a render (the body
            # already satisfied the ask), so nothing was replaced and nothing
            # was blocked. It is still a PASS, and the row must say so — the
            # same token a guarded keep writes, so both stand-downs read alike.
            # M35-10: the SAME token covers the ordinary kept-body turn (the
            # seam took the deliver/defer path and the guards passed main's
            # text through on `final`). Bar 2 requires the reason on EVERY
            # kept-body row, not only where a render was suppressed.
            turn.lane = LANE_MAIN
            turn.reason = MAIN_COMPLIED
            turn.outcome = MAIN_COMPLIED
            turn.delivered = True
            turn.delivery_failure = ""
            if log is not None:
                try:
                    log("POST", event_detail="main_body_kept",
                        reason=MAIN_COMPLIED, billed=0,
                        body_chars=int(turn.body_chars or 0),
                        session_id=session_id)
                except Exception:  # noqa: BLE001
                    pass
            return ""
        if turn.replaced and final is None:
            # `replaced` keeps its schema-v2 meaning — the DELIVERED body came
            # from a lane render — so a guard that keeps the agent's body makes
            # it False.
            turn.replaced = False
            turn.lane = LANE_MAIN
            turn.replacement_path = ""
            turn.reason = str(suppress_reason or "")
            if turn.reason == MAIN_COMPLIED:
                # M35-08 bar 2: main already complied. Nothing was blocked —
                # the main body IS the correct delivery, byte for byte.
                turn.delivered = True
                turn.outcome = MAIN_COMPLIED
                turn.delivery_failure = ""
                if log is not None:
                    try:
                        log("POST", event_detail="main_body_kept",
                            reason=MAIN_COMPLIED,
                            body_chars=int(turn.body_chars or 0),
                            session_id=session_id)
                    except Exception:  # noqa: BLE001
                        pass
                # The caller still needs the passthrough body (the render may
                # have replaced it in the store): the same token drives that.
                return "post_guard_suppressed"
            # `delivered` keeps its M35-02 meaning — the render the seam
            # selected reached the response surface — so it is False here.
            # What ships is the main body, and the failure is named.
            turn.delivered = False
            turn.outcome = "post_guard_suppressed"
            turn.delivery_failure = "post_guard_suppressed"
            if log is not None:
                try:
                    log("POST", event_detail="render_not_delivered",
                        reason="post_guard_suppressed",
                        severity="warning",
                        replaced_was=True,
                        guard_reason=str(suppress_reason or ""),
                        body_chars=int(turn.body_chars or 0),
                        session_id=session_id)
                except Exception:  # noqa: BLE001 — telemetry never breaks delivery
                    pass
            return "post_guard_suppressed"
        turn.delivered = True
        return ""
    except Exception:  # noqa: BLE001 — the settle never breaks delivery
        return ""


def row(turn: Optional[TurnProvenance], *, delivered: Any = None) -> Dict[str, Any]:
    """The ledger fields for one turn. Pure — builds the dict, emits nothing."""
    if turn is None:
        return {}
    delivered_chars = 0
    delivered_flag = bool(turn.delivered) if turn.delivered is not None \
        else (not turn.replaced)
    try:
        if delivered is None:
            # The pass-through contract: `None` tells the host "deliver the
            # body you gave me", so the delivered text IS this turn's body.
            # Recording 0 would make the row deny the body it describes — the
            # exact join failure this instrument exists to prevent.
            if turn.outcome != "seam_error":
                delivered_chars = int(turn.body_chars or 0)
        else:
            delivered_chars = len(str(delivered or ""))
    except Exception:  # noqa: BLE001
        delivered_chars = 0
    latency_ms = max(0.0, (time.monotonic() - turn.started) * 1000.0)
    return {
        "lane": turn.lane,
        "turn_id": turn.turn_id,
        "rule": turn.rule,
        "gate_verdict": turn.gate_verdict,
        "gate_reason": turn.gate_reason,
        "intent_class": turn.intent_class,
        "intent_source": turn.intent_source,
        "replaced": bool(turn.replaced),
        "delivered": bool(delivered_flag),
        "replacement_path": turn.replacement_path,
        "latency_ms": latency_ms,
        "body_chars": turn.body_chars,
        "delivered_chars": delivered_chars,
        "session_id": turn.session_id,
        "action": str(getattr(turn, "_action", "") or "deliver"),
        "outcome": turn.outcome,
        # M35-03: the lane's judgement was DEFERRED this turn (gate abstained).
        # False on every turn the table actually decided — including a delivered
        # benign one — so "deferred" never blurs into "the lane chose main".
        "deferred": bool(getattr(turn, "deferred", False)),
        "deferred_reason": str(getattr(turn, "deferred_reason", "") or ""),
        # M35-04: the NAMED reason a skipped turn produced no decision.
        "skip_reason": str(getattr(turn, "skip_reason", "") or ""),
        # M35-08: WHY the agent's own body was kept when it was
        # (MAIN_COMPLIED = the bar-2 keep), "" when the lane's body shipped.
        "reason": str(getattr(turn, "reason", "") or ""),
    }


def finish(turn: Optional[TurnProvenance], *, delivered: Any = None,
           outcome: str = "") -> bool:
    """Emit the turn's ONE provenance row. Idempotent. Never raises, never
    blocks the turn (decisions.record_decision is serialize + enqueue)."""
    if turn is None:
        return False
    try:
        if turn._emitted:  # noqa: SLF001 — the once-per-turn guard
            return False
        turn._emitted = True  # noqa: SLF001
        if outcome:
            turn.outcome = str(outcome)
        if not turn.session_id:
            return False
        if is_ephemeral_seam():
            return False
        facts = row(turn, delivered=delivered)
        from . import decisions

        return bool(decisions.record_decision(
            detector_version="post-seam",
            rule_id=str(facts.get("rule") or "none"),
            action=str(facts.get("action") or "deliver"),
            evidence_text=str(getattr(turn, "evidence_text", "") or ""),
            outcome=str(facts.get("outcome") or ""),
            session_id=str(facts.get("session_id") or ""),
            latency_ms=float(facts.get("latency_ms") or 0.0),
            **{k: facts[k] for k in (
                "lane", "turn_id", "gate_verdict", "gate_reason",
                "intent_class", "intent_source", "replaced", "delivered",
                "replacement_path", "body_chars", "delivered_chars",
                "deferred", "deferred_reason", "skip_reason", "reason")},
        ))
    except Exception:  # noqa: BLE001 — observability never breaks delivery
        return False
    finally:
        try:
            _CURRENT.set(None)
        except Exception:  # noqa: BLE001
            pass


# ---------------------------------------------------------------------------
# M35-04 — the pending-turn registry: PRE arms, POST disarms, two edges close.
# ---------------------------------------------------------------------------


def _turn_id_for(session_id: str) -> str:
    """The session's current turn identity ("" when unavailable). Never raises."""
    try:
        from . import state as _state

        return str(_state.current_turn_id(session_id or ""))
    except Exception:  # noqa: BLE001 — identity is a join key, never a gate
        return ""


def seam_enter() -> None:
    """Mark this thread's transform pass as IN FLIGHT.

    Cheap (one dict write) and only read by `seam_blocked`. The host kills a
    callback at HOST_HOOK_KILL_S and then SKIPS later invocations while it is
    still running; knowing that at the PRE edge is what lets the router stop
    asking for a marker it can no longer strip.
    """
    try:
        _INFLIGHT[threading.get_ident()] = time.monotonic()
    except Exception:  # noqa: BLE001 — instrumentation never breaks a turn
        pass


def seam_exit() -> None:
    """Clear this thread's in-flight mark."""
    try:
        _INFLIGHT.pop(threading.get_ident(), None)
    except Exception:  # noqa: BLE001
        pass


def seam_blocked(now: Optional[float] = None) -> bool:
    """True when an earlier transform pass has already overrun the host kill.

    That is the measured skip condition ("skipped after previous timeout or
    while still running"): the host will not invoke this turn's transform hook,
    so anything the router asked the model to emit can no longer be stripped.
    Advisory only — it never blocks a turn, it only suppresses an unremovable
    marker request.
    """
    try:
        stamp = time.monotonic() if now is None else float(now)
        deadline = effective_host_hook_kill_s()
        return any(stamp - started >= deadline
                   for started in list(_INFLIGHT.values()))
    except Exception:  # noqa: BLE001
        return False


def arm(session_id: str, *, body_chars: int = 0, model: str = "") -> bool:
    """Arm the pending turn at the PRE edge. Idempotent per (session, turn).

    Tool-loop passes of the SAME turn re-arm without touching the original
    deadline — a long turn must not look like a lost one. A genuinely NEW turn
    on a session that still holds an armed one closes the old as
    `superseded_by_next_turn`: that turn left without a POST pass, and the row
    says so instead of the entry being overwritten in silence.
    """
    sid = str(session_id or "")
    if not sid:
        return False
    # A declared ephemeral seam never delivers a user turn — a row about it
    # would be a row about a body nobody read (same contract as `finish`).
    if is_ephemeral_seam():
        return False
    turn_id = _turn_id_for(sid)
    superseded = None
    try:
        with _PENDING_LOCK:
            prev = _PENDING.get(sid)
            if prev is not None:
                if str(prev.get("turn_id") or "") == turn_id:
                    prev["body_chars"] = max(int(prev.get("body_chars") or 0),
                                             int(body_chars or 0))
                    # M51-09: a re-arm is PROOF OF LIFE for this turn — a new
                    # pass is entering the seam, so the deadline must run from
                    # HERE, not from the turn's first PRE. Without this the
                    # docstring's promise ("a long turn must not look like a
                    # lost one") was false: the original deadline was kept, so
                    # a tool-loop turn was swept as lost while it was running.
                    # `started` is untouched, so latency_ms still measures the
                    # turn's whole lifetime.
                    prev["beat"] = time.monotonic()
                    return True
                superseded = _PENDING.pop(sid)
            _now = time.monotonic()
            _PENDING[sid] = {"session_id": sid, "turn_id": turn_id,
                             "model": str(model or ""),
                             "started": _now,
                             "beat": _now,
                             "body_chars": int(body_chars or 0)}
            while len(_PENDING) > _PENDING_MAX:
                _PENDING.pop(next(iter(_PENDING)))
    except Exception:  # noqa: BLE001 — the registry never breaks a turn
        return False
    if superseded is not None:
        _emit_skipped(superseded, SKIP_REASON_SUPERSEDED)
    _ensure_sweeper()
    return True


def disarm(session_id: str) -> bool:
    """Remove the pending turn (the POST edge arrived). True when one was armed."""
    try:
        with _PENDING_LOCK:
            return _PENDING.pop(str(session_id or ""), None) is not None
    except Exception:  # noqa: BLE001
        return False


def pending_count() -> int:
    """How many turns are armed but not closed (observability + tests)."""
    try:
        with _PENDING_LOCK:
            return len(_PENDING)
    except Exception:  # noqa: BLE001
        return 0


def _emit_skipped(pending: Dict[str, Any], reason: str, *,
                  delivered: Any = None, outcome: str = "") -> bool:
    """Write the `skipped` row for an armed turn that never reached POST."""
    try:
        if is_ephemeral_seam():
            return False
        turn = TurnProvenance(session_id=str(pending.get("session_id") or ""),
                              model=str(pending.get("model") or ""),
                              turn_id=str(pending.get("turn_id") or ""))
        turn.started = float(pending.get("started") or turn.started)
        turn.body_chars = int(pending.get("body_chars") or 0)
        turn.skip(reason)
        return finish(turn, delivered=delivered,
                      outcome=str(outcome or SEAM_SKIPPED_OUTCOME))
    except Exception:  # noqa: BLE001 — observability never breaks delivery
        return False


def close_skipped(session_id: str, *, reason: str,
                  delivered: Any = None, outcome: str = "") -> bool:
    """Close an armed turn as `skipped`. No-op when POST already closed it.

    Called from the post_llm_call observer (which sees the delivered body, so
    the row can carry its real size) and from the sweeper (which sees a turn
    nothing observed).
    """
    try:
        with _PENDING_LOCK:
            pending = _PENDING.pop(str(session_id or ""), None)
    except Exception:  # noqa: BLE001
        return False
    if pending is None:
        return False
    return _emit_skipped(pending, reason, delivered=delivered, outcome=outcome)


def sweep_once(now: Optional[float] = None) -> int:
    """Close every armed turn whose LAST observed activity is older than
    SKIP_DEADLINE_S. Returns rows written.

    M51-09: the reference point is the freshest stamp the turn has — the PRE
    arm or the latest same-turn re-arm — not the arm alone. A turn still
    producing tool-loop passes is alive, and closing it as lost is the defect
    that produced 3,085 `no_delivery_edge_within_deadline` rows.
    """
    try:
        stamp = time.monotonic() if now is None else float(now)
        stale = []
        with _PENDING_LOCK:
            for sid, entry in list(_PENDING.items()):
                started = float(entry.get("started") or stamp)
                beat = float(entry.get("beat") or started)
                if stamp - max(started, beat) >= SKIP_DEADLINE_S:
                    stale.append(_PENDING.pop(sid))
    except Exception:  # noqa: BLE001
        return 0
    written = 0
    for entry in stale:
        if _emit_skipped(entry, SKIP_REASON_NO_DELIVERY_EDGE):
            written += 1
    return written


def _sweeper_loop() -> None:
    while True:
        time.sleep(_SWEEP_INTERVAL_S)
        try:
            sweep_once()
        except Exception:  # noqa: BLE001 — a sweeper error never kills the thread
            pass


def _ensure_sweeper() -> None:
    """Start the one deadline sweeper (daemon, never joined)."""
    global _SWEEPER_STARTED
    try:
        if _SWEEPER_STARTED:
            return
        with _PENDING_LOCK:
            if _SWEEPER_STARTED:
                return
            thread = threading.Thread(target=_sweeper_loop,
                                      name="router-provenance-sweeper",
                                      daemon=True)
            thread.start()
            _SWEEPER_STARTED = True
    except Exception:  # noqa: BLE001 — no sweeper is still better than a crash
        pass


def reset_pending_for_tests() -> None:
    """Clear the registry (test isolation only)."""
    try:
        with _PENDING_LOCK:
            _PENDING.clear()
        _INFLIGHT.clear()
    except Exception:  # noqa: BLE001
        pass
