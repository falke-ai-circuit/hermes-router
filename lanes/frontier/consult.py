"""lanes/frontier/consult.py — frontier consult tool-result envelopes.

M04-07E (S5 step 4, ruling M04-07AR §a): the 5 consult rows moved out of
router_core.py — build_frontier_request, _frontier_pov_claims,
build_frontier_envelope, store_consult_result, take_consult_result — with their
state (_CONSULT_RESULTS, _CONSULT_RESULTS_MAX = 32, own _CONSULT_LOCK).
router_core.py re-exports all five (delegating shim; 127 test modules import
router_core).

Envelope construction goes through the EnvelopeBuild port (kernel/contracts/
ports.py, ruling §e / spec §4 E13): lanes may NOT import features.envelope.unified
(lanes-no-upward, no ignore exists for lanes -> features). The adapter is built
by gate/registration.py::_wire_envelope_build_port at register() time; unset
reads {} (fail-closed: "no envelope" upstream, the same answer a refusal gives).
"""
from __future__ import annotations

import threading
import time
from typing import Any, Dict, List, Optional, Tuple

from ... import povs as _povs
from ...kernel.contracts import ports

# tool-result envelopes consumed by the consult tool (route_id -> envelope)
_CONSULT_RESULTS: Dict[str, Dict[str, Any]] = {}
_CONSULT_RESULTS_MAX = 32
_CONSULT_LOCK = threading.Lock()

# M04-08B: the frontier RENDER PAIR — what the lane was sent and the ACTUAL
# answer it returned — for the operator display at level `envelope`, where the
# EMIT-RENDER/1 section shows it beside the lane's EMIT-ENVELOPE/2 object.
# One record per session (overwrite); the display edge reads the last one.
_RENDER_PAIRS: Dict[str, Dict[str, Any]] = {}
_RENDER_PAIRS_MAX = 32
_RENDER_LOCK = threading.Lock()

# E13: EnvelopeBuild port — module global + setter (ShownSha pattern).
_ENVELOPE_BUILD: Optional[ports.EnvelopeBuild] = None


def set_envelope_build_port(port: Optional[ports.EnvelopeBuild]) -> None:
    """Bind (or clear) the EnvelopeBuild adapter — constructed by the
    composition root (gate/registration.py::_wire_envelope_build_port) at
    register() time."""
    global _ENVELOPE_BUILD
    _ENVELOPE_BUILD = port


def reset_state() -> None:
    """Tests-only: clear the stored consult envelopes + render pairs."""
    try:
        with _CONSULT_LOCK:
            _CONSULT_RESULTS.clear()
    except Exception:  # noqa: BLE001
        pass
    try:
        with _RENDER_LOCK:
            _RENDER_PAIRS.clear()
    except Exception:  # noqa: BLE001
        pass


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
        _uenv = _ENVELOPE_BUILD
        if _uenv is None:
            return {}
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


def build_frontier_envelope(kind: str, producer: str, decision: Any,
                            answer: str, evidence_refs: Optional[List[str]] = None,
                            limitations: Optional[str] = None,
                            claims: Optional[Dict[str, Any]] = None,
                            notes: Optional[Dict[str, Any]] = None,
                            consult_kind: str = "") -> Dict[str, Any]:
    """Provenance envelope for frontier outputs entering as TOOL RESULTS
    (never rewrites the user message). kind: consultation|
    verification. Never raises.

    Thin adapter (plan §3.4): ONE call to the EnvelopeBuild port (features/
    envelope/unified.py at its r8 home pipeline/emit/request.py, row 112 —
    injected, never imported from lanes). Every key this lane already published
    — kind, producer, route_id, task_id, answer, evidence_refs, limitations, ts
    — maps 1:1 onto the assimilation template, so consumers keep reading the
    same fields; schema/lane/verdict/revised are additive. The lane extras
    carry what the four voices said (pov_claims + the dials the winner emerged
    from), populated by the shared povs parsers. There is NO fallback dict: an
    envelope that cannot be built is {} — visible as "no envelope" upstream —
    rather than a hand-rolled second shape that hides the failure.
    """
    try:
        _uenv = _ENVELOPE_BUILD
        if _uenv is None:
            return {}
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
        with _CONSULT_LOCK:
            _CONSULT_RESULTS[route_id or ""] = envelope
            while len(_CONSULT_RESULTS) > _CONSULT_RESULTS_MAX:
                oldest = min(_CONSULT_RESULTS, key=lambda k: _CONSULT_RESULTS[k].get("ts", 0))
                _CONSULT_RESULTS.pop(oldest, None)
    except Exception:  # noqa: BLE001
        pass


def take_consult_result(route_id: str) -> Optional[Dict[str, Any]]:
    try:
        with _CONSULT_LOCK:
            return _CONSULT_RESULTS.pop(route_id or "", None)
    except Exception:  # noqa: BLE001
        return None


# --------------------------------------------------------------------------- #
# M04-08B — the RENDER PAIR (what the lane was sent + what it ANSWERED)
# --------------------------------------------------------------------------- #

def note_render_pair(session_id: str, *, route_id: str = "", turn_id: int = 0,
                     answer: str = "", ask: str = "", kind: str = "",
                     model: str = "", trigger: str = "") -> None:
    """Record ONE frontier render pair for the operator display at level
    `envelope`: the request the lane was sent (`ask`) and the ACTUAL answer it
    returned (`answer`), under the common id (`route_id` + `turn_id`).

    Called by `anchor_exec.maybe_execute_anchored` the moment the consult
    returns — the ONE site where the raw answer exists (the material the
    display edge renders is the composed advisory, capped on exec turns, so
    the answer text never rides it). Keyed by session; one record per turn.
    Never raises.
    """
    try:
        sid = str(session_id or "")
        if not sid:
            return
        rec = {
            "schema": "EMIT-RENDER/1",
            "lane": "frontier",
            "session_id": sid,
            "route_id": str(route_id or ""),
            "turn_id": int(turn_id or 0),
            "answer": str(answer or ""),
            "ask": str(ask or ""),
            "kind": str(kind or ""),
            "model": str(model or ""),
            "trigger": str(trigger or ""),
            "ts": time.time(),
        }
        with _RENDER_LOCK:
            _RENDER_PAIRS[sid] = rec
            while len(_RENDER_PAIRS) > _RENDER_PAIRS_MAX:
                oldest = min(_RENDER_PAIRS,
                             key=lambda k: _RENDER_PAIRS[k].get("ts", 0))
                _RENDER_PAIRS.pop(oldest, None)
    except Exception:  # noqa: BLE001 — a display note never breaks the consult
        pass


def read_render_pair(session_id: str) -> Dict[str, Any]:
    """The LAST frontier render pair noted for the session ({} when none).

    A copy, so the caller cannot mutate the store. Read by the display edge
    (harness/hooks.py::_lane_section_text) through the upward `consult` module.
    """
    try:
        with _RENDER_LOCK:
            return dict(_RENDER_PAIRS.get(str(session_id or "")) or {})
    except Exception:  # noqa: BLE001
        return {}
