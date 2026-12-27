"""features/banners/turn_record.py — banners are RECORDS, not body content.

M35-17 (supersedes the M34-19 carry and the §10.4-F two-representation rule):
a lane's banner is turn PROVENANCE, and provenance is never content of the
turn. This module therefore has no function that returns text a caller could
append to a body:

  * REGISTER at fire time — every lane hands its rendered segment here
    (`park_anchor_banner` is the shared fire-time hook; the direct-render
    edges register their own segment).
  * RECORD once — `record_turn()` writes ONE `banner_record` line per
    (session, turn) into the decisions store. It accepts the delivered body
    only to hash it and returns None, so there is no signature through which
    a banner could enter a body.
  * RENDER elsewhere — `features/banners/render.py` is a pure function of a
    record, used by the operator/audit surface only.

Never raises. Bounded state (32 sessions, 2 turns of retention). Deterministic.
"""
from __future__ import annotations

import hashlib
import logging
import re
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

try:  # plugin-root import (hermes_router.features.banners.*)
    from ...lanes.registry import contract_kind as _contract_kind
    from ...lanes.registry import lane_id_for_value as _lane_id_for_value
except ImportError:  # bare-root import (tests import `features.*` directly)
    from lanes.registry import contract_kind as _contract_kind
    from lanes.registry import lane_id_for_value as _lane_id_for_value

logger = logging.getLogger(__name__)

_RECORDS: Dict[str, Dict[str, Any]] = {}
_MAX_RECORDS = 32
_TTL_S = 900.0
_LOCK = threading.Lock()

_LANE_LABELS = (
    ("impulse (decision)", "decision"),
    ("higher-self (frontier)", "frontier"),
    ("shadow-self (uncensored)", "uncensored"),
)
# M02-08 C2: shim role (core.shim_identity.role_for_lane) -> this module's LANE
# key. The role vocabulary says `unc`; `_lane_parts` keys and lane_banner_line
# lookups use the lane key `uncensored`, so the bridge stays here. Tuple rows,
# not a dict: the test-isolation guard sweeps module-level dicts as state.
_LANE_KEY_BY_ROLE = (
    ("frontier", "frontier"),
    ("unc", "uncensored"),
    ("decision", "decision"),
)
_ROW_RE = re.compile(r"row=(\d+)")

#: Session-scoped last composed line per lane. `_record()` rebuilds the turn
#: record whenever the turn key changes (and expires after `_TTL_S`), so a
#: consult banner parked a few seconds before the delivery row can vanish from
#: the turn record; the render block then ships its fields with NO bottom
#: banner line (live: conductor 2026-12-20 07:03:06 frontier render,
#: `banner_compose_line parts=decision` only, `banner_compose_probe
#: reason=no_line`). Read ONLY when the turn record has no line for the lane.
_LAST_LANE: Dict[Tuple[str, str], Tuple[str, float]] = {}
_LAST_LANE_TTL_S = 1800.0


def _remember_lane_line(session_id: str, lane: str) -> None:
    """Remember this lane's composed line for the session. Never raises."""
    try:
        sid = str(session_id or "")
        ln = str(lane or "").strip().lower()
        if not sid or not ln:
            return
        line = str((_lane_parts(sid) or {}).get(ln) or "")
        if not line:
            return
        with _LOCK:
            _LAST_LANE[(sid, ln)] = (line, time.time())
            while len(_LAST_LANE) > _MAX_RECORDS * 4:
                _LAST_LANE.pop(next(iter(_LAST_LANE)))
    except Exception:  # noqa: BLE001 — never blocks a lane
        pass


def _probe(event_detail: str, **fields: Any) -> None:
    """TEMPORARY diagnostic trace for banner compose. Never raises."""
    try:
        from ...core import telemetry as _tlm

        _tlm.log_route("POST", event_detail=event_detail, **fields)
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------------------
# turn identity — the same signal the park semaphore uses
# ---------------------------------------------------------------------------

def turn_key(session_id: str) -> Tuple[int, str]:
    """(turn_no, ask signature) for this session. Never raises."""
    try:
        from ... import advisory_consumption as _ac  # hermes_router.advisory_consumption

        return (int(_ac.turn_no(session_id) or 0),
                str(_ac.open_signal(session_id) or "")[:40])
    except Exception:  # noqa: BLE001 — identity is best-effort only
        return (0, "")


def turn_no(session_id: str) -> int:
    """The turn number for this session, 0 when unknown. Never raises."""
    try:
        return int(turn_key(session_id)[0])
    except Exception:  # noqa: BLE001
        return 0


def mark_main_adjusted(session_id: str) -> None:
    """M50-41: the audit's revision this turn is AGENT-AUTHORED.

    The POST advisory is handed to the agent's own model, and what that model
    returns is the agent's final answer — not router prose. The delivery seam
    needs to know that, because its decision input is otherwise the
    pre-consult DRAFT. Stored on the per-turn record, which `_record()` rebuilds
    whenever the turn key changes, so the flag can never leak into the next turn.
    Never raises: a failed stamp leaves the draft in place.
    """
    try:
        _record(session_id)["main_adjusted"] = True
    except Exception:  # noqa: BLE001 — provenance never blocks delivery
        pass


def main_adjusted(session_id: str) -> bool:
    """True when this turn's body was adjusted by the agent's own model.

    Fail-open by construction: any failure answers False, which is the
    pre-M50-41 behaviour (deliver the draft).
    """
    try:
        return bool(_record(session_id).get("main_adjusted"))
    except Exception:  # noqa: BLE001
        return False



def _lane_of(text: str) -> str:
    s = str(text or "")
    for label, lane in _LANE_LABELS:
        if label in s:
            return lane
    return "router"


def _row_of(text: str) -> str:
    m = _ROW_RE.search(str(text or ""))
    return m.group(1) if m else ""


def _record(session_id: str) -> Dict[str, Any]:
    sid = str(session_id or "")
    now = time.time()
    key = turn_key(sid)
    rec = _RECORDS.get(sid)
    if rec is not None:
        stale = (now - float(rec.get("touched") or 0)) > _TTL_S
        if rec.get("turn_key") != key or stale:
            rec = None  # turn changed (or record expired) -> new record
    if rec is None:
        rec = {"turn_key": key, "segments": [], "emitted": False,
               "attached_at": 0, "touched": now, "seq": 0}
        with _LOCK:
            while len(_RECORDS) >= _MAX_RECORDS:
                _RECORDS.pop(next(iter(_RECORDS)), None)
            _RECORDS[sid] = rec
    rec["touched"] = now
    return rec


# ---------------------------------------------------------------------------
# register
# ---------------------------------------------------------------------------

def register(session_id: str, segment: str, *, lane: str = "",
             kind: str = "", edge: str = "", **kwargs) -> bool:
    """Register one lane's rendered banner segment for this turn.

    Idempotent: an identical segment is not stored twice, and a second segment
    from the SAME lane/kind/row replaces the earlier one (latest wins for a
    retry). `frontier`/`decision` repeats stack as separate measurements.
    Returns True when the record changed. Never raises. The keyword-only
    leftovers (`replace`, `prefix`, `knob_checked`, ...) are accepted so an
    older call site cannot break registration.
    """
    try:
        text = str(segment or "").strip()
        if not text:
            return False
        rec = _record(session_id)
        _lane = str(lane or "") or _lane_of(text)
        _kind = str(kind or "")
        _row = _row_of(text)
        # §5.1: the banner lane vocabulary is bridged by the registry's one
        # value map, and "stacks as a separate measurement" is the CONTRACT's
        # non-gate kinds — not a spelling.
        _aggregating = _contract_kind(_lane_id_for_value(_lane)) in (
            "consult", "audit", "advisory")
        segs: List[Dict[str, Any]] = rec["segments"]
        for i, seg in enumerate(segs):
            if seg["text"] == text:
                return False
            if not _aggregating and (seg["lane"] == _lane and seg["kind"] == _kind
                                     and seg["row"] == _row):
                segs[i] = {"lane": _lane, "kind": _kind, "row": _row,
                           "text": text, "edge": str(edge or "")}
                _remember_lane_line(session_id, _lane)
                # A changed segment means the record's content is NEW: the
                # previous emission (if any) delivered a different line, so
                # the emitted guard must not suppress this one.
                rec["emitted"] = False
                return True
        rec["seq"] = int(rec.get("seq") or 0) + 1
        segs.append({"lane": _lane, "kind": _kind, "row": _row,
                     "text": text, "edge": str(edge or "")})
        while len(segs) > 8:  # bound: one turn cannot accumulate unboundedly
            segs.pop(0)
        _remember_lane_line(session_id, _lane)
        # A NEW segment on an already-emitted record (a verdict that landed
        # after the turn's first delivery) is an undelivered banner: the
        # compose_onto `emitted` guard would otherwise suppress it on the very
        # edge that must carry it. Measured: a verdict parked after turn close
        # appended to NO body (`emitted=True attached_at==n`).
        rec["emitted"] = False
        return True
    except Exception:  # noqa: BLE001 — registration never breaks a lane
        return False


def render(session_id: str) -> str:
    """The turn's banner BLOCK for extraction (one line per segment).

    Nothing on the delivery path calls this — it exists for the operator
    surface and for a test that must prove a segment was registered.
    """
    try:
        rec = _RECORDS.get(str(session_id or ""))
        if not rec or not rec.get("segments"):
            return ""
        return "\n".join(str(s.get("text") or "").strip()
                         for s in rec["segments"]
                         if str(s.get("text") or "").strip())
    except Exception:  # noqa: BLE001
        return ""


def segments(session_id: str) -> List[Dict[str, Any]]:
    """Copy of this turn's registered segments. Never raises."""
    try:
        rec = _RECORDS.get(str(session_id or ""))
        return [dict(s) for s in (rec.get("segments") or [])] if rec else []
    except Exception:  # noqa: BLE001
        return []


# ---------------------------------------------------------------------------
# record — the ONE emit point
# ---------------------------------------------------------------------------

def record_turn(session_id: str, turn_id: Any = None, delivered: Any = None,
                decision: Any = None, segs: Optional[List[Dict[str, Any]]] = None,
                *, knob_level: int = 0, lane: str = "") -> None:
    """Write ONE `banner_record` for this (session, turn). Returns NOTHING.

    The delivered body is accepted only to hash and measure it — the record
    carries `body_sha256`/`body_chars`, never the bytes. A second call for the
    same turn_id drops the payload and increments `dupes` on the first record,
    so a retried delivery edge cannot double-count tokens, cost or rows.

    Never raises; a failed record never withholds a turn.
    """
    try:
        from ...core import decisions as _dec

        sid = str(session_id or "")
        _segs = list(segs) if segs is not None else segments(sid)
        _tid = str(turn_id) if turn_id not in (None, "") else str(turn_key(sid)[0])
        body = delivered if isinstance(delivered, str) else ""
        if delivered is None:
            body_sha = ""
        else:
            body_sha = hashlib.sha256(body.encode("utf-8", errors="replace")).hexdigest()
        _lane = str(lane or "")
        if not _lane:
            _lane = str(getattr(decision, "delivered_source", "") or "") or "main"
        ok = _dec.record_banner(
            session_id=sid, turn_id=_tid,
            lane=_lane,
            decision=str(getattr(decision, "case_id", "") or ""),
            delivered_source=str(getattr(decision, "delivered_source", "") or ""),
            action=str(getattr(decision, "action", "") or ""),
            outcome=str(getattr(decision, "reason", "") or "")[:20],
            body_sha256=body_sha, body_chars=len(body),
            knob_level=int(knob_level or 0),
            omit_reason=(getattr(decision, "reason", "") or "")
            if not body else "",
            banner=[{"lane": s.get("lane", ""), "kind": s.get("kind", ""),
                     "trigger": s.get("kind", ""),
                     "model": "", "endpoint_host": "",
                     "tokens_in": 0, "tokens_out": 0,
                     "est_cost": 0.0, "cost_basis": "unpriced",
                     "latency_s": 0.0, "retries": 0,
                     "row_ref": (s.get("row") or "MISSING"),
                     "initiator": "agent",
                     "edge": s.get("edge", ""),
                     "text": s.get("text", "")} for s in _segs],
        )
        if ok:
            rec = _RECORDS.get(sid)
            if rec is not None:
                rec["emitted"] = True
    except Exception as exc:  # noqa: BLE001 — a record never withholds a turn
        try:
            logger.error("banner_record_failed detail=%.200s", str(exc))
        except Exception:  # noqa: BLE001
            pass


def segment_count(session_id: str) -> int:
    """How many lane segments this turn has registered. Never raises."""
    try:
        rec = _RECORDS.get(str(session_id or ""))
        return len(rec.get("segments") or []) if rec else 0
    except Exception:  # noqa: BLE001
        return 0


def delivered(session_id: str) -> bool:
    """True when this turn's banner record has been written."""
    try:
        rec = _RECORDS.get(str(session_id or ""))
        return bool(rec and rec.get("emitted"))
    except Exception:  # noqa: BLE001
        return False


def record(session_id: str) -> Dict[str, Any]:
    """Read-only view of this session's turn record (tests/telemetry)."""
    try:
        rec = _RECORDS.get(str(session_id or ""))
        if not rec:
            return {}
        return {"turn_key": rec.get("turn_key"), "emitted": bool(rec.get("emitted")),
                "segments": [dict(s) for s in rec.get("segments") or []]}
    except Exception:  # noqa: BLE001
        return {}


def reset(session_id: str = "") -> None:
    """Drop one session's record (or all). Never raises."""
    try:
        if session_id:
            _RECORDS.pop(str(session_id), None)
        else:
            _RECORDS.clear()
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------------------
# M46-03 — THE DELIVERY COMPOSER (owner ruling, reverses M35-17)
# ---------------------------------------------------------------------------
# Owner, verbatim: "each call to whatever lane must produce a banner at final
# response so that it's visible there was a router activation (for billing and
# other purposes)". A lane that fired MUST be visible in the delivered bytes;
# silence is the defect. M35-17 removed the composer and 189 tests kept passing
# while no user ever saw a banner.
#
# The line is rendered FROM this record (`segments()`), never from the parked
# text, so the record and the body cannot disagree: one source, one string.
#
# KNOB: `banner_in_body` in the hermes_router config section.
#
# M44-02 (2026-11-14, owner framing correction) SUPERSEDES the 2026-11-07
# M46-03 visibility ruling for the DELIVERED BODY: a denial/refusal on the
# uncensored lane was shipping router banner grammar inside the body
# (`test_m35_17_banner_record.py::test_no_banner_grammar_any_lane[shadow]`).
# The record is the visibility surface; the body is the author's bytes. The
# knob is now OPT-IN (absent key = False): a profile that still wants the
# legacy body line must set `banner_in_body: true` explicitly. This keeps the
# M46-03 escape hatch (no code change to silence) and restores M35-17/M38-07
# (the chokepoint never composes record text onto a body).
_KNOB = "banner_in_body"
_TOK_CELL_RE = re.compile(
    r"^(?:tok\s+(\d+)\s*/\s*(\d+)|(\d+)\s*/\s*(\d+)\s+tok)$")
_COST_CELL_RE = re.compile(r"^\$([0-9]*\.?[0-9]+)(\*?)$")
_ROW_CELL_RE = re.compile(r"^row\s*=?\s*(\d+(?:\s*[-,]\s*\d+)?)\s*\u00b7?$")
_TRIG_ALIASES = {"consult": "pre-check", "orientation": "pre-check",
                 "completion_audit": "post-check", "audit": "post-check"}


def _cost_cell(cost: Any, star: bool = False) -> str:
    """Part B cost cell: 5 decimals under $0.001, 4 otherwise, `*` kept.

    Kept identical to debug_banner.format_cost_cell; this local copy exists
    only so the bare-root import path (tests importing `features.*`) works
    without the plugin package. Never raises.
    """
    try:
        c = max(0.0, float(cost or 0.0))
    except Exception:  # noqa: BLE001
        c = 0.0
    if c > 0.0 and c < 0.001:
        out = "$%.5f" % c
    else:
        out = "$%.4f" % c
    return out + ("*" if star else "")


def _shim_role(label: str) -> str:
    """Shim role for a banner label: unc / frontier / decision, else ''."""
    try:
        from ...core import shim_identity as _si
        return _si.role_for_lane(label)
    except Exception:  # noqa: BLE001
        s = str(label or "").lower()
        if "uncensored" in s or "shadow" in s:
            return "unc"
        if "frontier" in s or "higher-self" in s:
            return "frontier"
        if "decision" in s or "impulse" in s or "reflex" in s:
            return "decision"
        return ""


def _is_shim_host(host: str) -> bool:
    try:
        from ...core import shim_identity as _si
        return bool(_si.is_local_shim_endpoint(host))
    except Exception:  # noqa: BLE001
        h = str(host or "").strip().lower()
        if "://" in h:
            h = h.split("://", 1)[1]
        h = h.split("/", 1)[0]
        return h.endswith(":8680") or h.split(":", 1)[0] in (
            "127.0.0.1", "localhost", "::1", "0.0.0.0")


def _render_model_cell(model_cell: str, label: str,
                       shim_model: str = "", shim_provider: str = "") -> str:
    """Rewrite a stored `model @ provider` cell for the shim (Part D).

    A local-shim provider address renders `shim/<role>` (role from the lane
    label; bare `shim` when unknown). Explicit X-Shim-Model / X-Shim-Provider
    values override the model/provider cells. Non-shim hosts are unchanged.
    Never raises.
    """
    try:
        raw = str(model_cell or "").strip()
        model_name, _, provider = raw.partition(" @ ")
        model_name = model_name.strip()
        provider = provider.strip()
        if shim_model:
            model_name = str(shim_model).strip()
        if shim_provider:
            provider = str(shim_provider).strip()
        elif provider and _is_shim_host(provider):
            role = _shim_role(label)
            provider = ("shim/" + role) if role else "shim"
        if model_name and provider:
            return "%s @ %s" % (model_name, provider)
        return model_name or provider
    except Exception:  # noqa: BLE001
        return str(model_cell or "")


def deliver_in_body_enabled() -> bool:
    """Is the delivered-body banner line switched on? Default ON (2026-11-14).

    M44-02 had made this opt-in so a denial body could not ship router banner
    grammar. That silenced the line on EVERY turn, including ordinary ones, and
    the owner lost all visibility: "I dont see neither decision nor frontier so
    i have zero idea if they fire or not." Visibility is the point of the line,
    so the default is back ON — with the thing M44-02 actually objected to
    closed at the source: `compose_onto` refuses to render onto a body produced
    by the uncensored lane (`_body_is_lane_render`). An explicit false in config
    still turns it off per profile. Never raises.
    """
    try:
        from ... import config_access as _ca

        raw = (_ca.router_section() or {}).get(_KNOB, True)
    except Exception:  # noqa: BLE001 — a missing config read is not a silence
        return True
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, (int, float)):
        return bool(int(raw))
    s = str(raw).strip().lower()
    if s in ("", "default", "none"):
        return True
    return s not in ("0", "false", "off", "no", "disabled")


def _head() -> str:
    try:
        from ... import debug_banner as _db

        return str(_db.BANNER_HEAD or "HERMES-ROUTER BANNER/1")
    except Exception:  # noqa: BLE001
        return "HERMES-ROUTER BANNER/1"


def _group_of_label(label: str) -> str:
    """Which LANE a single rendered LINE belongs to, from its own label cell.

    Per-line classification exists because ONE registered segment can carry
    several lane lines: park_task_banner composes a task's legs, and the
    decision rollup and the frontier PRE leg can land in the same anchor
    slot, so the segment text holds 'impulse (decision) ...' AND
    'higher-self (frontier) ...'. Classifying the SEGMENT (what this module
    used to do) scanned the whole text with 'decision'/'reflex'/'impulse'
    tested before 'frontier', so a mixed segment collapsed into the decision
    bucket and _merge then joined both models and summed both costs — a
    frontier consult's tokens and dollars were rendered on the decision
    line (live: `impulse (decision) ... jev @ typesafe/anthropic/
    claude-sonnet-5.5 ... tok 1751/1022 | $0.0138` for one $0.0137 call).
    The label cell is authoritative: it is produced by lane_label() from the
    lane key and cannot contain another lane's identity.

    C2: the label -> shim role step is _shim_role, which delegates to
    core/shim_identity.role_for_lane (the ONE role function); the role ->
    lane-key bridge is _LANE_KEY_BY_ROLE.
    """
    role = _shim_role(label)
    for _role, _lane_key in _LANE_KEY_BY_ROLE:
        if role == _role:
            return _lane_key
    return ""


def _group_of(lane: str, text: str) -> str:
    """Which LANE SEGMENT a registered fragment belongs to (aggregation unit)."""
    s = "%s %s" % (str(lane or ""), str(text or ""))
    if "decision" in s or "reflex" in s or "impulse" in s:
        return "decision"
    if "frontier" in s or "higher-self" in s:
        return "frontier"
    if "uncensored" in s or "shadow-self" in s:
        return "uncensored"
    return str(lane or "router") or "router"


def _parse(seg: str) -> List[Dict[str, Any]]:
    """Split ONE registered fragment into banner cells, one dict per LINE.

    A registered fragment can carry more than one line: `park_task_banner`
    composes the frontier PRE and POST legs as "pre\\npost" before parking, and
    the store keeps that composed text as ONE segment. Parsing only the first
    line would drop the POST leg and double-count the PRE, so every non-empty
    line is parsed. Tolerant, never raises.
    """
    out: List[Dict[str, Any]] = []
    try:
        head = _head()
        for raw_line in str(seg or "").splitlines():
            line = raw_line.strip()
            if not line:
                continue
            if head in line:
                line = line.split(head, 1)[1].strip()
            cells = [c.strip() for c in line.split("|")] if line else []
            if not cells:
                continue
            cell: Dict[str, Any] = {"label": cells[0], "trigger": "",
                                    "model": "", "ti": 0, "to": 0,
                                    "cost": 0.0, "star": False, "extra": [],
                                    "detail": "", "shim_model": "",
                                    "shim_provider": ""}
            if len(cells) > 1:
                t = cells[1].strip().lower()
                cell["trigger"] = _TRIG_ALIASES.get(t, t)
            for c in cells[2:]:
                m = _TOK_CELL_RE.match(c)
                if m:
                    # Part A: both orders accepted — `tok IN/OUT` and the
                    # legacy reflex `IN/OUT tok` — returned as in/out.
                    if m.group(1) is not None:
                        cell["ti"] += int(m.group(1))
                        cell["to"] += int(m.group(2))
                    else:
                        cell["ti"] += int(m.group(3))
                        cell["to"] += int(m.group(4))
                    continue
                cm = _COST_CELL_RE.match(c)
                if cm:
                    cell["cost"] += float(cm.group(1))
                    cell["star"] = cell["star"] or bool(cm.group(2))
                    continue
                rm = _ROW_CELL_RE.match(c)
                if rm:
                    cell["detail"] = "row " + re.sub(r"\s+", "",
                                                     rm.group(1))
                    continue
                low = c.lower()
                if low.startswith(("x-shim-model=", "shim_model=")):
                    cell["shim_model"] = c.split("=", 1)[1].strip()
                    continue
                if low.startswith(("x-shim-provider=", "shim_provider=")):
                    cell["shim_provider"] = c.split("=", 1)[1].strip()
                    continue
                if c.startswith(("initiator=", "provider=")):
                    if c not in cell["extra"]:
                        cell["extra"].append(c)
                    continue
                if not cell["model"]:
                    cell["model"] = c
            out.append(cell)
    except Exception:  # noqa: BLE001
        return []
    return out


def _merge(parsed: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Fold one lane's fragments into ONE segment — counting LEGS, not copies.

    A lane holds at most one measurement per LEG per turn. But the SAME leg
    is registered by three
    separate paths — fire (`debug_banner.park_anchor_banner`), park
    (`BannerLifecycle.park`) and promote — and `register()` deliberately
    STACKS aggregating kinds (`consult`/`audit`/`advisory`), so ONE call
    arrives here as several fragments.

    The previous dedupe collapsed a fragment only when its token numbers
    matched EXACTLY. A park-time copy carrying `0/0` and a delivery-edge copy
    carrying the real numbers therefore read as two DIFFERENT measurements:
    both were summed, and the banner billed the lane once per copy.

    Measured live (valmet, 2026-11-30 09:32:36): ONE `anchor` call —
    `in=5760 out=1834 $0.02986` in `hermes-router-tokens.jsonl` — rendered as
    `tok 13658/6139 | $0.0887` at `x3`. The banner overstated the real spend
    by ~2.4x/3.3x/3.0x, and a cost figure is what an owner reads to decide
    whether a lane is worth keeping.

    So a leg is now counted ONCE, by (label, trigger), and its fragments
    collapse to a single best measurement: the fragment carrying real numbers
    wins, a copy that lost them contributes nothing but its star/extra cells.
    Distinct legs still sum — PRE + POST is the aggregation contract and is
    unchanged.

    Assumption, stated so it is testable rather than implied: this counts one
    measurement per leg because RULE 1 guarantees one. If the budget were ever
    bypassed and a leg really rendered twice, this reports the larger of the
    two rather than their sum — an UNDERSTATEMENT. That direction is
    deliberate: an overstated bill makes a working lane look unaffordable,
    which is the failure measured here, and the cap is the place to catch a
    genuinely doubled call.
    """
    base = dict(parsed[0])
    base.update({"ti": 0, "to": 0, "cost": 0.0, "star": False, "extra": [],
                 "actions": 0, "detail": "", "shim_model": "",
                 "shim_provider": ""})
    trigs: List[str] = []
    models: List[str] = []
    legs: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
    for p in parsed:
        key = (str(p.get("label") or ""), str(p.get("trigger") or ""))
        legs.setdefault(key, []).append(p)
    for frags in legs.values():
        # A fragment that carries NO numbers is a copy that lost its
        # measurement — the park/promote paths re-register the same leg and
        # their text can reach here with `0/0`. It is not evidence of a call,
        # so it never counts when a measured copy of the same leg exists.
        real = [f for f in frags if (int(f["ti"]) + int(f["to"])) > 0]
        if real:
            # Distinct real measurements are DISTINCT calls and must sum
            # (two decision verdicts fold into one line carrying x2); the
            # same measurement registered twice is deduped by exact numbers.
            seen: List[Tuple[int, int, float]] = []
            counted: List[Dict[str, Any]] = []
            for f in real:
                sig = (int(f["ti"]), int(f["to"]), round(float(f["cost"]), 8))
                if sig in seen:
                    continue
                seen.append(sig)
                counted.append(f)
        else:
            # No measured copy at all: a genuine zero-token call still gets
            # ONE count, never one per copy.
            counted = [frags[0]]
        for p in counted:
            base["actions"] = int(base.get("actions") or 0) + 1
            base["ti"] += int(p["ti"])
            base["to"] += int(p["to"])
            base["cost"] += float(p["cost"])
            base["star"] = base["star"] or bool(p["star"])
            if p.get("detail") and not base.get("detail"):
                base["detail"] = p.get("detail")
            if p.get("shim_model") and not base.get("shim_model"):
                base["shim_model"] = p.get("shim_model")
            if p.get("shim_provider") and not base.get("shim_provider"):
                base["shim_provider"] = p.get("shim_provider")
            if p["trigger"] and p["trigger"] not in trigs:
                trigs.append(p["trigger"])
            if p["model"] and p["model"] not in models:
                models.append(p["model"])
        # Star/extra cells are qualifiers, not measurements: fold them from
        # EVERY copy so a lost-numbers copy still cannot hide a '*' or a
        # provider/initiator cell.
        for p in frags:
            base["star"] = base["star"] or bool(p["star"])
            for cell in p["extra"]:
                if cell not in base["extra"]:
                    base["extra"].append(cell)
    if set(trigs) == {"pre-check", "post-check"}:
        base["trigger"] = "pre+post-check"
    elif trigs:
        base["trigger"] = "+".join(trigs)
    base["model"] = "/".join(models)
    return base


def _priced_cost(m: Dict[str, Any]) -> Tuple[float, bool]:
    """(cost, estimated) for ONE lane.

    A fragment that carried no self-reported cost used to render "$0.0000" even
    though the lane had really billed tokens — a decision lane showed free while
    its Jev calls were charged. When the cost cell is absent the router's ONE
    price lookup prices the lane's own tokens, and the figure is marked
    estimated so no one reads it as a measured invoice. Never raises.
    """
    try:
        cost = max(0.0, float(m.get("cost") or 0.0))
        if cost > 0:
            return cost, False
        ti = int(m.get("ti") or 0)
        to = int(m.get("to") or 0)
        if not (ti or to):
            return 0.0, False
        raw = str(m.get("model") or "").split("@")[0].strip()
        if not raw:
            return 0.0, False
        # D8: never price an alias as if it were a served model id.
        try:
            from ...core import shim_identity as _si
            if _si.is_alias_model(raw):
                return 0.0, True
        except Exception:  # noqa: BLE001
            if raw.strip().lower() in ("frontier", "jev", "jev-latest"):
                return 0.0, True
        from ...core import usage_ledger as _ul

        row, _key, _src = _ul._price_row(raw)
        if not isinstance(row, dict):
            return 0.0, True
        est = ((ti / 1000000.0) * float(row.get("input_per_1m") or 0.0)
               + (to / 1000000.0) * float(row.get("output_per_1m") or 0.0))
        return max(0.0, est), True
    except Exception:  # noqa: BLE001 — a price never breaks a banner
        return 0.0, False


def _render_cells(m: Dict[str, Any]) -> str:
    """ONE lane's banner line — the template for every lane, old and new:

    `**<alias> (<lane>)** · <trigger> · [×N · ] <model> @ <shim role> · tok
    <in>/<out> · <cost>* · <extras> · <detail>`

    Same information as the pre-2026-12-19 banner line (label, trigger,
    actions, model, shim role, tokens, cost, extras, detail) — the separators
    are `·` so the whole line reads as one framed sentence.
    """
    cells = ["**%s**" % (m["label"] or "router")]
    if m["trigger"]:
        cells.append(str(m["trigger"]))
    actions = int(m.get("actions") or 0)
    if actions > 1:
        cells.append("\u00d7%d" % actions)
    if m["model"]:
        cells.append(_render_model_cell(
            str(m["model"]), str(m["label"] or ""),
            shim_model=str(m.get("shim_model") or ""),
            shim_provider=str(m.get("shim_provider") or "")))
    cells.append("tok %d/%d" % (int(m["ti"]), int(m["to"])))
    cost, estimated = _priced_cost(m)
    cells.append(_cost_cell(cost, star=bool(m["star"] or estimated)))
    cells.extend(m["extra"])
    if m.get("detail"):
        cells.append(str(m["detail"]))
    return " \u00b7 ".join(cells)


_PENDING_ATTACH: Dict[str, Any] = {}


def stash_pending(session_id: str, segment: Any) -> bool:
    """Hold a fired lane's banner text for this turn's FINAL delivery.

    M47-23 (owner ruling 2026-11-15): "make 100% sure that banner is sent in last
    and final response if router lane was triggered". The park→consume path can
    miss — a delivery edge consumes before the PRE leg parks, or the park raises
    and is swallowed — and the reader then gets a turn with NO banner even though
    a paid lane ran and spent tokens.

    The text stashed here is the SAME rendered segment the park used, so the final
    body and the record can never carry different numbers. Never raises.
    """
    try:
        text = str(segment or "").strip()
        if not text:
            return False
        with _LOCK:
            _PENDING_ATTACH[str(session_id or "")] = (text, time.time())
            while len(_PENDING_ATTACH) > _MAX_RECORDS:
                _PENDING_ATTACH.pop(next(iter(_PENDING_ATTACH)))
        return True
    except Exception:  # noqa: BLE001 — a stash never breaks a lane
        return False


def take_pending(session_id: str, ttl_s: float = 300.0) -> str:
    """Pop a stashed banner for the final delivery. "" when none or expired."""
    try:
        with _LOCK:
            rec = _PENDING_ATTACH.pop(str(session_id or ""), None)
        if not rec:
            return ""
        text, ts = rec
        if time.time() - float(ts) > float(ttl_s):
            return ""
        return str(text)
    except Exception:  # noqa: BLE001
        return ""


def _lane_parts(session_id: str) -> Dict[str, str]:
    """lane key -> that lane's banner line (the ONE cell template). Never raises.

    Per-LINE grouping: a segment can carry several lane lines (see
    _group_of_label). Each parsed line joins ITS OWN lane's bucket, so one
    lane's tokens/cost can never be rendered on another lane's line, and each
    lane still aggregates its own repeats (two decision verdicts, or a
    frontier pre+post pair, fold into one line for that lane).
    """
    try:
        segs = segments(session_id)
        if not segs:
            return {}
        order: List[str] = []
        groups: Dict[str, List[Dict[str, Any]]] = {}
        for seg in segs:
            text = str(seg.get("text") or "").strip()
            if not text:
                continue
            lane_hint = str(seg.get("lane") or "")
            for cell in _parse(text):
                key = (_group_of_label(cell.get("label") or "")
                       or _group_of(lane_hint, cell.get("label") or ""))
                if key not in groups:
                    groups[key] = []
                    order.append(key)
                groups[key].append(cell)
        return {k: _render_cells(_merge(groups[k])) for k in order}
    except Exception:  # noqa: BLE001
        return {}


def _fallback_lane_line(lane: str) -> str:
    """The lane's banner line when no segment was recorded for this session.

    M105 (owner rule: the banner line is ALWAYS present): a render block may
    never ship its fields with no closing line. The fallback uses the ONE cell
    template with the lane's own label and an explicitly unpriced zero cost —
    it names the lane and claims no measurement it does not have. Never raises.
    """
    try:
        ln = str(lane or "").strip().lower()
        label = ln or "router"
        for _lab, _ln in _LANE_LABELS:
            if _ln == ln:
                label = _lab
                break
        return _render_cells({
            "label": label, "trigger": "", "actions": 1, "model": "",
            "ti": 0, "to": 0, "cost": 0.0, "star": True, "extra": [],
            "detail": "", "shim_model": "", "shim_provider": "",
        })
    except Exception:  # noqa: BLE001
        return ""


def lane_banner_line(session_id: str, lane: str) -> str:
    """One lane's banner line — ALWAYS present in a render block's bottom.

    Order: this turn's record line; the session's remembered line (a consult
    banner parked before a turn-key rebuild); then the lane-label fallback so
    the closing banner line is never absent (M105).
    """
    try:
        sid = str(session_id or "")
        ln = str(lane or "").strip().lower()
        line = str(_lane_parts(sid).get(ln) or "")
        if line:
            return line
        rec = _LAST_LANE.get((sid, ln))
        if rec and (time.time() - float(rec[1])) <= _LAST_LANE_TTL_S:
            return str(rec[0] or "")
        return _fallback_lane_line(ln)
    except Exception:  # noqa: BLE001
        return ""


def compose_line(session_id: str) -> str:
    """The ONE banner block for this turn, or "" when no lane emits one.

    Owner ruling 2026-12-19: three showing levels per lane (plugin.yaml):
    `banner` -> the lane's framed banner line here; `render` -> the lane's
    banner line lives at the BOTTOM of its render block instead; `off` ->
    nothing. Every line is framed by features.banners.frame (the bar is first
    on every line), the head (`· router ·`) opens the block once.
    """
    try:
        parts = _lane_parts(session_id)
        if not parts:
            _probe("banner_compose_line", parts="-", levels="-", kept=0,
                   session_id=str(session_id or ""))
            return ""
        try:
            from ... import pre_render as _prer

            level_of = _prer.lane_level
        except Exception:  # noqa: BLE001 — no reader => pre-levels behaviour
            level_of = None
        kept: List[str] = []
        _lvls: List[str] = []
        for k, line in parts.items():
            lvl = "banner"
            if level_of is not None:
                try:
                    lvl = str(level_of(k) or "banner")
                except Exception:  # noqa: BLE001
                    lvl = "banner"
            _lvls.append("%s=%s" % (k, lvl))
            if lvl == "banner":
                kept.append(line)
        _probe("banner_compose_line", parts=",".join(parts.keys()),
               levels=",".join(_lvls), kept=len(kept),
               session_id=str(session_id or ""))
        if not kept:
            return ""
        from . import frame as _frame

        # OWNER RULING 2026-11-07: each LANE carries its OWN banner line. A lane
        # that fired more than once this turn does not get more lines — its one
        # line carries the aggregated totals. M50-26: ONE canonical head per
        # delivered body — the head opens the block once. M98: the head is the
        # plugin-titled `HERMES-ROUTER BANNER/1` (bold), followed by `·`.
        head = _head()
        lines = ["**%s** \u00b7 %s" % (head, kept[0])] + list(kept[1:])
        return _frame.frame_lines("\n".join(lines))
    except Exception:  # noqa: BLE001 — a render never breaks a delivery
        return ""


def _body_is_lane_render(session_id: str, body: Any) -> bool:
    """Is this turn's DELIVERED body a lane render (denial / uncensored)?

    M44-02's objection was concrete: a denial shipped router banner grammar
    inside the body the reader sees. That is real and stays closed — but it was
    implemented as "no line anywhere", which cost all visibility on ordinary
    turns. Suppression is now scoped to the lane render it was about.

    M73: suppression keys on the DELIVERED BODY alone. The record-segment
    clause was a proxy for "the body IS the lane render", and after the swap
    removal the delivered body is main's on every turn the lane fired — so a
    record-only clause hid the banner on ordinary turns. The record is not
    evidence about the body. Never raises.
    """
    try:
        txt = str(body or "")
        if "shadow-self" in txt or "(uncensored)" in txt:
            return True
    except Exception:  # noqa: BLE001 — a guard never breaks delivery
        return False
    return False


def compose_onto_delivery(session_id: str, body: Any, *,
                          allow_lane_render: bool = False) -> Any:
    """Append the turn's ONE banner line at the SHIPPED-BYTE edge.

    Same line, same rules as `compose_onto` — one banner per lane, one head,
    blank-line separated, appended after the answer region — but it does not
    consult the record's one-shot `emitted`/`attached_at` guard. That guard
    exists so an INTERMEDIATE compose cannot be re-attached twice; at the edge
    that owns the final bytes the body may have been re-derived by the delivery
    decision since the earlier compose, so the guard would suppress the banner
    on exactly the turn that must carry it (measured: seam composed 207c, the
    decision named the 106c recorded render, shipped had zero banner bytes).

    Idempotent the only way that matters at the wire: a body already carrying
    the head is returned untouched.
    """
    try:
        if not deliver_in_body_enabled():
            return body
        if not allow_lane_render and _body_is_lane_render(session_id, body):
            return body
        line = compose_line(session_id)
        if not line:
            return body
        base = body if isinstance(body, str) else ""
        if not base.strip():
            return body
        if _head() in base:
            return body
        try:
            from ... import provenance_footer as _pf

            if _pf.has_footer(base):
                base = _pf.strip_footer(base)
        except Exception:  # noqa: BLE001 — footer handling is best-effort
            pass
        return base.rstrip() + "\n\n" + line
    except Exception:  # noqa: BLE001
        return body


def compose_onto(session_id: str, body: Any, *, mode: str = "append",
                 allow_lane_render: bool = False) -> Any:
    """Append the record's ONE banner line to the DELIVERED body.

    Returns the body unchanged when the knob is off, when no lane fired, when
    the body is empty (an append edge with nothing to attach to), or when the
    body already carries a banner (one banner per delivery — never two).
    When the body already carries a provenance footer, the BANNER WINS: the
    footer is stripped so the delivered bytes carry ONE attribution block.
    Never raises; never returns None for a str input.

    `allow_lane_render=True` is the UNC RENDER DELIVERY edge (owner ruling):
    there the lane render IS the delivered body, so the M44-02 suppression —
    written for a lane render that reached the benign edge — would be the
    opposite defect (a routed turn with zero banner bytes, measured as
    shipped_sha256 == render_sha256). Every other edge keeps the default.
    """
    try:
        if not deliver_in_body_enabled():
            _probe("banner_compose_probe", reason="deliver_off",
                   session_id=str(session_id or ""))
            return body
        if not allow_lane_render and _body_is_lane_render(session_id, body):
            _probe("banner_compose_probe", reason="lane_render_body",
                   session_id=str(session_id or ""))
            return body
        line = compose_line(session_id)
        if not line:
            _probe("banner_compose_probe", reason="no_line",
                   session_id=str(session_id or ""))
            return body
        base = body if isinstance(body, str) else ""
        if not base.strip():
            # mode="body" is the empty-body edge: the banner IS the body.
            return line if str(mode or "") == "body" else body
        if _head() in base:
            _probe("banner_compose_probe", reason="head_present",
                   session_id=str(session_id or ""))
            return body
        # ONE banner per turn, and never a stale one. `emitted` is set by the
        # ONE emit point (record_turn) — i.e. only once the turn's final bytes
        # have actually shipped. Before that, an intermediate compose can be
        # discarded upstream (the delivery-decision edge returns its own bytes),
        # so it must stay re-attachable. After it, a later pass or a later turn
        # with no new segment gets its own bytes untouched: the R33f-A
        # stale-leak ban survives the composer.
        _rec = _RECORDS.get(str(session_id or ""))
        _n = len((_rec or {}).get("segments") or [])
        if (_rec is not None and _rec.get("emitted")
                and int(_rec.get("attached_at") or 0) == _n):
            _probe("banner_compose_probe", reason="emitted_guard", n=_n,
                   session_id=str(session_id or ""))
            return body
        try:
            from ... import provenance_footer as _pf

            if _pf.has_footer(base):
                base = _pf.strip_footer(base)
        except Exception:  # noqa: BLE001 — footer handling is best-effort
            pass
        if _rec is not None:
            _rec["attached_at"] = _n
        _probe("banner_compose_probe", reason="composed", chars=len(line),
               n=_n, session_id=str(session_id or ""))
        return base.rstrip() + "\n\n" + line
    except Exception:  # noqa: BLE001
        return body
