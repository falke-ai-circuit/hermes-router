"""kernel/schema/envelope.py — EMIT-ENVELOPE/1, the ONE emit object (moved from features/banners/emit_envelope.py, M02B-03 S2a).

SPEC v6.34.0 D1. A single envelope carries BOTH deliveries of a lane's emit:

  * what the reader is SHOWN (the delivery edge renders it), and
  * what main is INJECTED with before its next call (the unified injector).

`render_envelope(env)["block"]` is the one string both sides use. The
envelope wraps EMIT-FIELDS/2 — it never replaces the field grammar: it adds
delivery/provenance metadata only, and a new user-visible text key still
belongs in EMIT-FIELDS/2 or is not added at all.

Adapter contract (the ONLY thing a new lane writes):
    register_lane_adapter(lane, fn)   # fail-loud on duplicate
    fn(material, ctx) -> EmitEnvelope (a dict, validated at build)

Validation (at registration and at build): shared fields present, every
`fields` key is in the closed EMIT-FIELDS/2 vocabulary for the lane's compose
lane, and `block == emit_fields.compose(lane, material)` bytes. An unknown
lane raises — never a silent pass.
"""
from __future__ import annotations

import hashlib
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

from . import fields as _ef
#: M03-02 §4.7: the frozen literals live in declarations.py and are imported
#: here (one declaration, no second copy).
from .declarations import (
    EMIT_LANE_COMPOSE, EMIT_LANE_ORDER, KINDS, LANE_VERSION,
    SCHEMA_ENVELOPE_LEGACY as SCHEMA)

#: Fields every envelope carries (required).
SHARED_ENVELOPE_FIELDS: Tuple[str, ...] = (
    "schema", "lane", "lane_version", "session_id", "turn_id", "trigger",
    "kind", "fields", "body", "block", "banner_cells", "provenance",
    "shown", "injected", "late", "ts")

#: The sub-marker line that attributes one sub-block inside the aggregate
#: carrier (and inside the shown block). Attribution only — never a rule id.
SUB_MARKER_FMT = "\u25c7lane:%s:%s"

_LOCK = threading.RLock()
_ADAPTERS: Dict[str, Callable] = {}
_LANE_COMPOSE: Dict[str, str] = {}
_EXTRA_ORDER: List[str] = []


def sha8(text: Any) -> str:
    """First 8 hex of sha256(text) — the provenance shorthand. Never raises."""
    try:
        return hashlib.sha256(
            str(text or "").encode("utf-8", "replace")).hexdigest()[:8]
    except Exception:  # noqa: BLE001
        return ""


def rule_id() -> str:
    """The ONE carrier rule id (defined in frames.py with the others)."""
    try:
        from ... import frames as _fr

        return str(getattr(_fr, "EMIT_ENVELOPE_RULE_ID", "")
                   or "unified_emit_envelope")
    except Exception:  # noqa: BLE001
        return "unified_emit_envelope"


def sub_marker(lane: str, block: Any) -> str:
    """`◇lane:<id>:<sha8>` — the attribution line for one sub-block."""
    return SUB_MARKER_FMT % (str(lane or "").strip().lower(), sha8(block))


def lane_order() -> Tuple[str, ...]:
    """The declared lane order plus any lane registered later."""
    with _LOCK:
        return tuple(EMIT_LANE_ORDER) + tuple(_EXTRA_ORDER)


def compose_lane(lane: str) -> str:
    """The EMIT-FIELDS/2 lane whose vocabulary an emit lane speaks."""
    ln = str(lane or "").strip().lower()
    with _LOCK:
        return str(_LANE_COMPOSE.get(ln) or EMIT_LANE_COMPOSE.get(ln) or ln)


def blocks_of(material: Any) -> List[str]:
    """Normalise a material argument to a list of block strings.

    Accepts a bare string, a list/tuple of blocks, or the lane-material record
    dict (its `blocks` list). Never raises.
    """
    try:
        if isinstance(material, dict):
            bl = material.get("blocks")
            if isinstance(bl, (list, tuple)):
                return [str(b) for b in bl if str(b or "").strip()]
            t = material.get("text")
            return [str(t)] if str(t or "").strip() else []
        if isinstance(material, (list, tuple)):
            return [str(b) for b in material if str(b or "").strip()]
        s = str(material or "")
        return [s] if s.strip() else []
    except Exception:  # noqa: BLE001
        return []


def compose_blocks(lane: str, material: Any) -> str:
    """Compose EACH block on its own, then join (M114: never compose the join).

    `emit_fields.compose` dedupes by label per call, so composing joined text
    would drop every later block's same-labelled fields.
    """
    cl = compose_lane(lane)
    parts: List[str] = []
    for b in blocks_of(material):
        try:
            parts.append(str(_ef.compose(cl, b) or ""))
        except Exception:  # noqa: BLE001 — the schema never costs a block
            parts.append(str(b))
    return "\n\n".join(p for p in parts if p.strip())


def raw_undeclared(lane: Any, material: Any) -> List[str]:
    """Undeclared field labels found in the RAW material BEFORE compose.

    `fields.compose` already carries an undeclared `▌**LABEL**` line into the
    body as `LABEL: value` (M01B-25); that means the label is gone from the
    composed block by the time project_block sees it. Demotion is recorded on
    the ANSWER read (this scan) — violations=["undeclared:<LABEL>"].
    """
    out: List[str] = []
    try:
        cl = compose_lane(lane)
        allowed = _ef.declared_labels(cl)
        for b in blocks_of(material):
            for line in str(b or "").replace("\r\n", "\n").split("\n"):
                m = _ef.FIELD_RE.match(line)
                if not m:
                    continue
                lab = str(m.group(1) or "")
                if lab and lab not in allowed and ("undeclared:%s" % lab) not in out:
                    out.append("undeclared:%s" % lab)
    except Exception:  # noqa: BLE001 — the scan never raises
        return out
    return out


def project_block(lane: Any, block: Any) -> Tuple[str, List[str]]:
    """EMIT-SCHEMA-2 §8 P1 / §7 V2 projection: demote undeclared labels into BODY.

    Returns `(block_post_demotion, violations)` where each violation is
    `"undeclared:<LABEL>"`. A line whose label is not declared for the lane's
    compose group becomes plain body text `LABEL: value` (no glyph, no bold),
    appended after the `▌**BODY**` line in encounter order; all other text is
    unchanged. The grammars can never re-read a demoted line as a field.
    """
    violations: List[str] = []
    try:
        s = str(block or "")
        cl = compose_lane(lane)
        allowed = _ef.declared_labels(cl)
        lines = s.split("\n")
        kept: List[str] = []
        demoted: List[str] = []
        for line in lines:
            m = _ef.FIELD_RE.match(line)
            if m:
                lab = str(m.group(1) or "")
                if lab not in allowed:
                    val = str(m.group(2) or "").strip()
                    demoted.append(("%s: %s" % (lab, val)).rstrip())
                    violations.append("undeclared:%s" % lab)
                    continue
            kept.append(line)
        if demoted:
            bi = None
            for i, ln in enumerate(kept):
                if ln.strip().endswith("**BODY**"):
                    bi = i
                    break
            if bi is None:
                kept.append("\u258c**BODY**")
                bi = len(kept) - 1
            kept = kept[:bi + 1] + demoted + kept[bi + 1:]
        return "\n".join(kept), violations
    except Exception:  # noqa: BLE001 — projection never raises
        return str(block or ""), violations


def render_envelope(env: Any) -> str:
    """The ONE rendered form of an envelope — called by display and injector."""
    try:
        if not isinstance(env, dict):
            return ""
        return str(env.get("block") or "")
    except Exception:  # noqa: BLE001
        return ""


def validate_envelope(env: Any, lane: str = "",
                      material: Any = None) -> List[str]:
    """Errors for one envelope. NEVER rewrites it. Empty list == valid."""
    errs: List[str] = []
    try:
        if not isinstance(env, dict):
            return ["envelope_not_a_dict"]
        for k in SHARED_ENVELOPE_FIELDS:
            if k not in env:
                errs.append("missing_field:%s" % k)
        if env.get("schema") != SCHEMA:
            errs.append("bad_schema:%s" % str(env.get("schema") or "")[:40])
        ln = str(lane or env.get("lane") or "").strip().lower()
        if not ln:
            errs.append("missing_lane")
        elif ln not in _ADAPTERS:
            errs.append("unknown_lane:%s" % ln)
        if str(env.get("kind") or "") not in KINDS:
            errs.append("bad_kind:%s" % str(env.get("kind") or "")[:20])
        cl = compose_lane(ln)
        allowed = _ef.declared_labels(cl)
        flds = env.get("fields")
        if not isinstance(flds, dict):
            errs.append("fields_not_a_dict")
        else:
            for k in flds:
                if k not in allowed:
                    errs.append("undeclared_field:%s" % k)
        er = str(env.get("block") or "")
        if er != str(render_envelope(env)):
            errs.append("render_envelope_mismatch")
        if material is not None:
            want = compose_blocks(ln, material)
            want, _v = project_block(cl, want)
            if want != er:
                errs.append("block_not_compose_bytes")
        prov = env.get("provenance")
        if not isinstance(prov, dict) or not str(prov.get("sha8") or ""):
            errs.append("missing_provenance")
    except Exception:  # noqa: BLE001 — validation never raises
        errs.append("validation_exception")
    return errs


def build_envelope(lane: str, material: Any, ctx: Optional[Dict[str, Any]] = None,
                   *, kind: str = "") -> Dict[str, Any]:
    """Build + validate one envelope. Raises ValueError on an invalid build."""
    ctx = dict(ctx or {})
    ln = str(lane or "").strip().lower()
    if not ln:
        raise ValueError("EMIT-ENVELOPE/1: empty lane")
    cl = compose_lane(ln)
    block = compose_blocks(ln, material)
    # §8 P1: demotion is INSIDE the projection — before sha8 and the dedupe key.
    violations = raw_undeclared(cl, material)
    block, post_v = project_block(cl, block)
    for _v in post_v:
        if _v not in violations:
            violations.append(_v)
    # M04B-04 carve-out (owner ask 2026-12-31): the pre_render lane (compose
    # group "uncensored") carries the renderer's FREE-FORM prose. A
    # `▌**LABEL**` line whose label is not in the uncensored vocabulary is a
    # renderer heading, not a schema field: project_block demotes it into BODY
    # as `LABEL: value` (M01B-25) and that demotion is the whole handling — it
    # is NOT an emit_schema_violation. Measured on the orchestrator profile
    # since v6.35.3: 228 violation rows, all lane=pre_render (Artefact 80,
    # Board 65, Repo 65, Cleanup 18) while lane_block_schema was ok=1
    # 2076/2076 — the delivered block was never malformed. The decision,
    # frontier and audit lanes keep the violation record.
    if cl == "uncensored":
        violations = [v for v in violations
                      if not str(v).startswith("undeclared:")]
    fields = _ef.fields_dict(block)
    schema_ok = 1 if not violations else 0
    prov_sha = sha8(block)
    rid = rule_id()
    body_text = "\n\n".join(blocks_of(material))
    env = {
        "schema": SCHEMA,
        "lane": ln,
        "lane_version": str(ctx.get("lane_version") or LANE_VERSION),
        "session_id": str(ctx.get("session_id") or ""),
        "turn_id": int(ctx.get("turn_id") or 0),
        "trigger": str(ctx.get("trigger") or ""),
        "kind": str(kind or ctx.get("kind") or ""),
        "fields": fields,
        "body": body_text,
        "block": block,
        "banner_cells": ctx.get("banner_cells") or {},
        "provenance": {"rule_id": rid,
                       "marker": sub_marker(ln, block),
                       "sha8": prov_sha,
                       "seam": str(ctx.get("seam") or "")},
        "delivery": {"schema_ok": schema_ok, "violations": list(violations)},
        "shown": bool(ctx.get("shown", False)),
        "injected": bool(ctx.get("injected", False)),
        "late": bool(ctx.get("late", False)),
        "ts": float(ctx.get("ts") or time.time()),
    }
    if not env["kind"]:
        env["kind"] = "render" if ln == "pre_render" else "advisory"
    if env["kind"] not in KINDS:
        # V5: validation never raises and never drops a block.
        env["kind"] = "render" if ln == "pre_render" else "advisory"
    # auto-filled lane_group: the lane's declared LANE_FIELDS names
    env["lane_group"] = tuple(_ef.LANE_FIELDS.get(cl, ()))
    env["adapter_payload"] = ctx.get("adapter_payload")
    errs = validate_envelope(env, ln, material)
    if errs:
        # V5: the defect was raising here; record the read, still ship.
        env["had_errors"] = list(errs)
    return env


def register_lane_adapter(lane: str, fn: Callable,
                          *, compose_lane: str = "") -> Callable:
    """Register ONE lane's adapter. Fail-loud on duplicate or bad lane."""
    ln = str(lane or "").strip().lower()
    if not ln:
        raise ValueError("register_lane_adapter: empty lane")
    if not callable(fn):
        raise ValueError("register_lane_adapter: adapter not callable: %r" % fn)
    cl = str(compose_lane or EMIT_LANE_COMPOSE.get(ln) or ln).strip().lower()
    if cl not in _ef.LANE_FIELDS:
        raise ValueError(
            "register_lane_adapter: unknown compose lane %r for %r" % (cl, ln))
    with _LOCK:
        if ln in _ADAPTERS:
            raise ValueError("register_lane_adapter: duplicate adapter: %s" % ln)
        _ADAPTERS[ln] = fn
        _LANE_COMPOSE[ln] = cl
        if ln not in EMIT_LANE_ORDER and ln not in _EXTRA_ORDER:
            _EXTRA_ORDER.append(ln)
    return fn


def registered_lanes() -> Tuple[str, ...]:
    """Every lane that has an adapter registered, in registration order.

    The injector builds its store-lane set from THIS (+ the store's own keys),
    never a literal tuple: a new lane that registers an adapter is collected
    with no edit to unified_inject.py.
    """
    with _LOCK:
        return tuple(_ADAPTERS.keys())


def get_lane_adapter(lane: str) -> Callable:
    """The adapter for one lane. Unknown lane raises — never passes."""
    ln = str(lane or "").strip().lower()
    with _LOCK:
        fn = _ADAPTERS.get(ln)
    if fn is None:
        raise KeyError("unknown lane adapter: %s" % (ln or "<empty>"))
    return fn


def build_lane(lane: str, material: Any, ctx: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Build through the registered adapter (unknown lane -> KeyError)."""
    return get_lane_adapter(lane)(material, ctx or {})


# ---------------------------------------------------------------------------
# The three adapters shipped with v6.34.0
# ---------------------------------------------------------------------------

def _uncensored_adapter(lane: str, material: Any, ctx: Dict[str, Any]) -> Dict[str, Any]:
    """PRE render lane (uncensored vocabulary) -> kind "render"."""
    return build_envelope(lane, material, ctx,
                          kind=str((ctx or {}).get("kind") or "render"))


def _frontier_adapter(lane: str, material: Any, ctx: Dict[str, Any]) -> Dict[str, Any]:
    """Frontier lane: anchor advisory ("frontier") and audit/anticipate ("audit")."""
    default = "anticipate" if lane == "audit" else "advisory"
    return build_envelope(lane, material, ctx,
                          kind=str((ctx or {}).get("kind") or default))


def _decision_adapter(lane: str, material: Any, ctx: Dict[str, Any]) -> Dict[str, Any]:
    """Decision lane: midturn advisories and decision-frame blocks."""
    return build_envelope(lane, material, ctx,
                          kind=str((ctx or {}).get("kind") or "advisory"))


def _bind(adapter: Callable, lane: str) -> Callable:
    def fn(material: Any, ctx: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        return adapter(lane, material, ctx or {})
    fn.__name__ = "%s_adapter" % lane
    return fn


for _lane, _ad, _cl in (
        ("pre_render", _uncensored_adapter, "uncensored"),
        ("frontier", _frontier_adapter, "frontier"),
        ("audit", _frontier_adapter, "audit"),
        ("decision", _decision_adapter, "decision"),
        ("midturn", _decision_adapter, "decision")):
    register_lane_adapter(_lane, _bind(_ad, _lane), compose_lane=_cl)
