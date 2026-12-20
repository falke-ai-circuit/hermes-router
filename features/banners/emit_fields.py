"""EMIT-FIELDS/2 — the one field schema every lane's render block speaks.

Layer 1 is the envelope (header line + banner line, see `frame.py`).
Layer 2 is this: the shared spine plus declared lane groups.

    ▌**READ** ...            shared spine, all lanes, one meaning each
    ▌**TAKE** ...            the lane's one-line answer
    ▌**SHADOW** ...
    ▌**LIMITS** ...
    ▌**DIALS** scope=+0.22; rigour=+0.71
    ▌**FRONTIER.POV.PRACTITIONER** ...   lane group (dotted leaf)
    ▌**FRONTIER.ADVERSARIAL.p_failure** 0.72
    ▌**DECISION.CHOICE** opt-2
    ▌**BODY**
    <the rest, verbatim>

Only the lines the lane actually produced are emitted: a lane never invents a
field it did not fill. The glyph is dropped by `frame.frame_lines` (the frame
bar takes its place), same as the uncensored template.
"""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Tuple

SCHEMA = "EMIT-FIELDS/2"

#: Shared fields, in render order. Each has ONE meaning on every lane (a
#: label whose meaning is lane-dependent is not shared — it is a lane word
#: wearing a shared name, which is the SNR leak this set exists to stop).
#:   READ   — the ask as this lane read it
#:   TAKE   — the lane's one-line answer (its verdict, not its reasoning)
#:   SHADOW — the worst-case reading / the biggest risk it sees
#:   LIMITS — what it could not verify
#:   DIALS  — scope/rigour adjustments, when it moved them
SHARED_FIELDS: Tuple[str, ...] = (
    "READ", "TAKE", "SHADOW", "LIMITS", "DIALS")

#: Canonical name for a lane-local alias. Render keeps the lane's word.
FIELD_ALIASES: Dict[str, str] = {"EXPLOIT": "LEVERAGE"}

#: Declared lane groups (dotted labels). Anything not here is not a field.
LANE_FIELDS: Dict[str, Tuple[str, ...]] = {
    "frontier": (
        "FRONTIER.POV.PRACTITIONER",
        "FRONTIER.POV.OUTSIDER",
        "FRONTIER.POV.SKEPTIC",
        "FRONTIER.POV.WORLD-KNOWLEDGE",
        "FRONTIER.POV.PERSON",
        "FRONTIER.ADVERSARIAL.STRONGEST_OBJECTION",
        "FRONTIER.ADVERSARIAL.FAILURE_MODE",
        "FRONTIER.ADVERSARIAL.P_FAILURE",
        "FRONTIER.SENSE_CHECK.RESULT_PLAUSIBLE",
        "FRONTIER.SENSE_CHECK.ABSURDITIES",
        "FRONTIER.SENSE_CHECK.CONFIDENCE",
        "FRONTIER.CLAIM.EXPLORER",
        "FRONTIER.CLAIM.VERIFIER",
        "FRONTIER.CLAIM.SKEPTIC",
        "FRONTIER.CLAIM.OPERATOR",
        "FRONTIER.GATES",
        "FRONTIER.WINNING",
    ),
    "decision": ("DECISION.CHOICE", "DECISION.CONFIDENCE",
                 "DECISION.WEIGHTS", "DECISION.FRAME"),
    "uncensored": ("EXPLOIT", "LEVERAGE", "ASSIMILATION", "BODY"),
}

GLYPH = "\u258c"

#: `▌**LABEL** value` / `> **LABEL** value` — one grammar for every lane.
FIELD_RE = re.compile(
    r"^\s*(?:>\s*)?(?:\u258c\s*)?\*\*([A-Z][A-Za-z0-9_.\-]*)\*\*\s*(.*)$")

# A POV line comes in two shapes: plain `practitioner: note` and the
# orientation-advisory bullet `- **Practitioner:** note` (bold label, colon
# inside the bold). One regex takes both, and the same for the synthesis.
_POV_RE = re.compile(
    r"^\s*(?:[-*\u2022]\s*)?\*{0,2}(practitioner|outsider|skeptic|"
    r"world-knowledge|person)\s*:?\*{0,2}\s*:?\s*\*{0,2}\s*(.+)$",
    re.IGNORECASE)
_SYNTH_RE = re.compile(
    r"^\s*(?:[-*\u2022]\s*)?\*{0,2}synthesis\s*:?\*{0,2}\s*:?\s*\*{0,2}\s*(.+)$",
    re.IGNORECASE)
_CLAIM_RE = re.compile(
    r"^(The single biggest risk[^\n]*)$", re.IGNORECASE)

#: Guard rails for the JSON tail scan.
_JSON_MAX_LINES = 40
_JSON_MAX_CHARS = 60000


def field_line(label: Any, value: Any) -> str:
    """One field line. Empty value -> ''. Never raises."""
    try:
        lab = str(label or "").strip().upper()
        val = str(value if value is not None else "").strip()
        if not lab or not val:
            return ""
        return "%s**%s** %s" % (GLYPH, lab, val)
    except Exception:  # noqa: BLE001 — a field never costs a block
        return ""


def parse_fields(text: Any) -> List[Tuple[str, str]]:
    """[(label, value)] for every `▌**LABEL** value` line, in order."""
    out: List[Tuple[str, str]] = []
    try:
        for line in str(text or "").replace("\r\n", "\n").split("\n"):
            m = FIELD_RE.match(line)
            if m and m.group(2).strip():
                out.append((m.group(1), m.group(2).strip()))
    except Exception:  # noqa: BLE001
        return out
    return out


def fields_dict(text: Any) -> Dict[str, str]:
    """The parsed field map (first wins)."""
    out: Dict[str, str] = {}
    for lab, val in parse_fields(text):
        out.setdefault(lab, val)
    return out


def declared_labels(lane: Any) -> frozenset:
    """Every label this lane may emit: the shared spine + its lane group.

    Aliases (EXPLOIT -> LEVERAGE) are accepted verbatim and count as declared.
    Unknown lane -> the shared spine only (never an exception, never 'all').
    """
    try:
        ln = str(lane or "").strip().lower()
        lane_group = LANE_FIELDS.get(ln, ())
        return frozenset(set(SHARED_FIELDS) | set(lane_group)
                         | set(FIELD_ALIASES))
    except Exception:  # noqa: BLE001
        return frozenset(SHARED_FIELDS)


def validate(lane: Any, text: Any) -> List[str]:
    """Errors for a lane's field block. NEVER rewrites the text.

    The render edge validates; it does not transform — the bytes the model
    was handed and the bytes the reader sees are the same bytes.  A label
    that is not declared for this lane is an error the display row records,
    not a rewrite.
    """
    errors: List[str] = []
    try:
        allowed = declared_labels(lane)
        for lab, val in parse_fields(text):
            if lab not in allowed:
                errors.append("undeclared_field:%s" % lab)
            if len(val) > 2000:
                errors.append("field_too_long:%s:%d" % (lab, len(val)))
    except Exception:  # noqa: BLE001 — a schema never costs a block
        return errors
    return errors


def _exhaust_json(lines: List[str], i: int) -> Tuple[Any, int]:
    """Try to read one JSON object starting at lines[i]. (obj, next_i).

    Returns (None, i) when the lines do not hold a complete object.
    """
    buf = ""
    seen = 0
    j = i
    depth = 0
    started = False
    while j < len(lines) and seen < _JSON_MAX_LINES:
        ln = lines[j]
        buf += ("\n" if seen else "") + ln
        seen += 1
        if len(buf) > _JSON_MAX_CHARS:
            return None, i
        for ch in ln:
            if ch == "{":
                depth += 1
                started = True
            elif ch == "}":
                depth -= 1
        if started and depth <= 0:
            try:
                return json.loads(buf), j + 1
            except Exception:  # noqa: BLE001
                return None, i
        j += 1
    return None, i


def _frontier_fields(material: str) -> Tuple[List[Tuple[str, str]], str]:
    """Pull the declared frontier fields out of the advisory material.

    Anything the pull does not claim stays in the body, verbatim — the render
    keeps what the model was handed. The second JSON (`povs`) duplicates the
    five prose lines and is dropped (machine ledger only).
    """
    raw = str(material or "").replace("\r\n", "\n")
    lines = raw.split("\n")
    fields: List[Tuple[str, str]] = []
    body: List[str] = []
    i = 0
    claim_done = False
    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        m = _POV_RE.match(s)
        if m and not s.startswith("["):
            fields.append(("FRONTIER.POV." + m.group(1).upper(), m.group(2).strip()))
            i += 1
            continue
        m = _SYNTH_RE.match(s)
        if m:
            fields.append(("TAKE", m.group(1).strip()))
            i += 1
            continue
        if not claim_done and _CLAIM_RE.match(s):
            fields.append(("SHADOW", s))
            claim_done = True
            i += 1
            continue
        if s.startswith("{"):
            obj, nxt = _exhaust_json(lines, i)
            if obj is not None:
                # The JSON arrived inside a fence in the answer — take the
                # fence with it, or the body keeps an empty ```json``` shell.
                if body and body[-1].strip().startswith("```"):
                    body.pop()
                if nxt < len(lines) and lines[nxt].strip().startswith("```"):
                    nxt += 1
            if isinstance(obj, dict) and (isinstance(obj.get("adversarial"), dict)
                                          or isinstance(obj.get("sense_check"), dict)):
                adv = obj.get("adversarial")
                if isinstance(adv, dict):
                    for key in ("strongest_objection", "failure_mode", "p_failure"):
                        if key in adv and str(adv[key]).strip():
                            fields.append(
                                ("FRONTIER.ADVERSARIAL." + key.upper(),
                                 str(adv[key]).strip()))
                # R19.13 sense_check: the post-frontier's two-question verdict
                # (plausible? absurdities? confidence) — declared fields since
                # EMIT-FIELDS/2 instead of body prose.
                sc = obj.get("sense_check")
                if isinstance(sc, dict):
                    rp = sc.get("result_plausible")
                    if isinstance(rp, bool):
                        fields.append(("FRONTIER.SENSE_CHECK.RESULT_PLAUSIBLE",
                                       "true" if rp else "false"))
                    abs_ = sc.get("absurdities")
                    if isinstance(abs_, list) and abs_:
                        fields.append(("FRONTIER.SENSE_CHECK.ABSURDITIES",
                                       "; ".join(str(a) for a in abs_)))
                    if "confidence" in sc and str(sc.get("confidence")).strip():
                        fields.append(("FRONTIER.SENSE_CHECK.CONFIDENCE",
                                       str(sc.get("confidence")).strip()))
                i = nxt
                continue
            if isinstance(obj, dict) and isinstance(obj.get("povs"), list):
                # The `povs` JSON array duplicates the prose POV lines (same
                # five stances). Drop it to the ledger; only if no prose POV
                # line was found is it the sole carrier, and then it is read.
                have = {lab for lab, _ in fields}
                if not any(lab.startswith("FRONTIER.POV.") for lab in have):
                    for ent in obj.get("povs") or []:
                        if not isinstance(ent, dict):
                            continue
                        stance = str(ent.get("stance") or "").strip().upper()
                        note = str(ent.get("note") or "").strip()
                        if stance and note:
                            fields.append(("FRONTIER.POV." + stance, note))
                i = nxt
                continue
        body.append(ln)
        i += 1
    return fields, "\n".join(body).strip("\n")


def normalise(lane: Any, material: Any) -> str:
    """Rewrite a lane's material into the EMIT-FIELDS/1 field block.

    - uncensored / decision: already field-formed or plain advisory text ->
      returned unchanged (no invented fields).
    - frontier: POV lines, synthesis, claim and the adversarial JSON become
      declared fields; the rest (frame + body) is kept under BODY.

    Never raises; on any error the material is returned as it came in.
    """
    try:
        ln = str(lane or "").strip().lower()
        text = str(material or "")
        if ln != "frontier" or not text.strip():
            return text
        fields, rest = _frontier_fields(text)
        if not fields:
            return text
        # Shared first, then the lane group — stable, declared order.
        order = {lab: n for n, lab in enumerate(SHARED_FIELDS)}
        lane_order = {lab: n for n, lab in enumerate(LANE_FIELDS.get(ln, ()))}
        rank = lambda kv: (0, order[kv[0]]) if kv[0] in order else (
            1, lane_order.get(kv[0], 99))
        kept = [kv for kv in fields if kv[1].strip()]
        kept.sort(key=rank)
        out = [field_line(k, v) for k, v in kept]
        if rest.strip():
            out.append(field_line("BODY", ""))
            out[-1] = "%s**BODY**" % GLYPH
            out.append(rest)
        return "\n".join(out)
    except Exception:  # noqa: BLE001 — a schema never costs a block
        return str(material or "")
