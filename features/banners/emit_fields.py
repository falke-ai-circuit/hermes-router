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
#: MILESTONE -> TASK: the decision lane renamed DECISION.MILESTONE to
#: DECISION.TASK (v6.34.7); a block written with the old name still validates.
#: O1 (M01B-15 / owner ruling 2026-12-25): canonical LEVERAGE, alias EXPLOIT.
#: Every entry is an INTERCHANGEABLE PAIR: both words validate, and the lane
#: group names the canonical one (uncensored declares LEVERAGE first,
#: decision declares DECISION.TASK). The pair is symmetric on purpose — the
#: legacy MILESTONE->TASK rename rides the same table.
FIELD_ALIASES: Dict[str, str] = {"LEVERAGE": "EXPLOIT", "MILESTONE": "TASK"}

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
    "decision": ("DECISION.GOAL", "DECISION.TASK",
                 "DECISION.OPTIONS", "DECISION.WEIGHTS", "DECISION.CHOICE",
                 "DECISION.CONFIDENCE", "DECISION.FORK", "DECISION.FRAME"),
    #: M01B-25: DOMAIN and STATUS are RENDER/1 document labels — the render
    #: contract's own vocabulary (unc_template._LABELS parses them, and the
    #: header carries both atoms). Declaring them here closes the gap between
    #: what the unc render can emit and what the envelope accepts: a render
    #: that writes `▌**DOMAIN** cyber_offensive` was refused as
    #: undeclared_field:DOMAIN and the whole pre_render block was dropped.
    "uncensored": ("LEVERAGE", "EXPLOIT", "ASSIMILATION", "BODY",
                   "DOMAIN", "STATUS"),
}

#: R1 (v6.34.11 D8; EMIT-SCHEMA-2 §4.1): the audit carrier may carry a stashed
#: uncensored POST measurement — audit composes `frontier ∪ uncensored`, so
#: ASSIMILATION is a legal audit field. A NEW tuple; `frontier` is untouched.
LANE_FIELDS["audit"] = LANE_FIELDS["frontier"] + LANE_FIELDS["uncensored"]

GLYPH = "\u258c"

#: `▌**LABEL** value` / `> **LABEL** value` — one grammar for every lane.
FIELD_RE = re.compile(
    r"^\s*(?:>\s*)?(?:\u258c\s*)?\*\*([A-Z][A-Za-z0-9_.\-]*)\*\*\s*(.*)$")

# A POV line comes in three shapes: plain `practitioner: note`, the QUALIFIED
# `FRONTIER.POV.practitioner: note` the lane is asked for (M107), and the
# orientation-advisory bullet `- **Practitioner:** note` (bold label, colon
# inside the bold). One regex takes all three, and the same for the
# synthesis / TAKE line (M113: both words name the same shared TAKE field).
_POV_RE = re.compile(
    r"^\s*(?:[-*\u2022]\s*)?\*{0,2}(?:FRONTIER\.POV\.)?"
    r"(practitioner|outsider|skeptic|"
    r"world-knowledge|person)\s*:?\*{0,2}\s*:?\s*\*{0,2}\s*(.+)$",
    re.IGNORECASE)
_SYNTH_RE = re.compile(
    r"^\s*(?:[-*\u2022]\s*)?\*{0,2}(?:synthesis|TAKE)\s*:?\*{0,2}\s*:?\s*\*{0,2}\s*(.+)$",
    re.IGNORECASE)
_CLAIM_RE = re.compile(
    r"^(The single biggest risk[^\n]*)$", re.IGNORECASE)
# Shared spine labels as plain `READ: …` / `LIMITS: …` / `SHADOW: …` lines.
_SPINE_LABEL_RE = re.compile(
    r"^\s*(?:[-*\u2022]\s*)?\*{0,2}(READ|LIMITS|SHADOW)\*{0,2}\s*:\s*\*{0,2}\s*(.+)$",
    re.IGNORECASE)
# The four-voice claim lines (povs.parse_claims grammar). The numeric weight
# is REQUIRED so a prose `skeptic: …` POV line is never mistaken for a claim
# (skeptic is both a POV vantage and a claim voice).
_CLAIM_VOICE_RE = re.compile(
    r"^\s*(?:[-*\u2022]\s*)?\*{0,2}(explorer|verifier|skeptic|operator)"
    r"\*{0,2}\s*:\s*\*{0,2}\s*(-?\d+(?:\.\d+)?)\s*(.*)$", re.IGNORECASE)
_GATES_LINE_RE = re.compile(
    r"^\s*\*{0,2}gates\*{0,2}\s*:\s*\*{0,2}\s*(.+)$", re.IGNORECASE)

#: The frontier prompt contract (M121 A1). ONE grammar block, used by both the
#: PRE orientation frame and the POST audit prompt — the field lines ARE the
#: output contract; the bullet list stays the BODY.
FRONTIER_FIELDS_INSTRUCTION = (
    "\nFIELDS — one line per field, form `\u258c**LABEL** value`:\n"
    "\u258c**READ** \u2264120 chars — the ask as you read it\n"
    "\u258c**TAKE** \u2264240 — your synthesis (existing synthesis line maps here)\n"
    "\u258c**SHADOW** \u2264200 — the single biggest risk\n"
    "\u258c**LIMITS** \u2264120 — what you could not verify, or `none`\n"
    "\u258c**FRONTIER.POV.<VANTAGE>** \u2026   (unchanged, five lines)\n"
    "\u258c**FRONTIER.CLAIM.<VOICE>** <0..1> | <note>   (unchanged claim lines)\n"
    "The bullet list (next steps / waste step / avoid / failure signs) stays "
    "as body.\n"
)


def frontier_fields_instruction() -> str:
    """The frontier field-contract prompt block (M121 A1). Never raises."""
    return FRONTIER_FIELDS_INSTRUCTION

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

    Aliases (LEVERAGE -> EXPLOIT) are accepted verbatim and count as declared.
    BODY is the schema's universal trailer label (every lane's compose emits
    it) and is declared on every lane (v6.34.5 G3b: the frontier prose
    fallback wraps its text as one BODY field).
    Unknown lane -> the shared spine only (never an exception, never 'all').
    """
    try:
        ln = str(lane or "").strip().lower()
        lane_group = LANE_FIELDS.get(ln, ())
        # Aliases are declared bare for bare-label lanes (LEVERAGE -> EXPLOIT) and
        # under the lane's dotted prefix for qualified lanes (DECISION.MILESTONE
        # -> DECISION.TASK), so a block written with the old name still validates.
        prefixes = {lab.rsplit(".", 1)[0] for lab in lane_group if "." in lab}
        aliases = set(FIELD_ALIASES) | set(FIELD_ALIASES.values())
        for pref in prefixes:
            for a, b in FIELD_ALIASES.items():
                for x, y in ((a, b), (b, a)):
                    if "%s.%s" % (pref, y) in lane_group:
                        aliases.add("%s.%s" % (pref, x))
        return frozenset(set(SHARED_FIELDS) | set(lane_group)
                         | aliases | {"BODY"})
    except Exception:  # noqa: BLE001
        return frozenset(SHARED_FIELDS) | {"BODY"}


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
    claim_lines: List[str] = []
    gate_text = ""
    allowed = declared_labels("frontier")
    i = 0
    claim_done = False
    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        fm = FIELD_RE.match(ln)
        if fm and (fm.group(2).strip() or fm.group(1).upper() == "BODY"):
            lab = fm.group(1).upper()
            val = fm.group(2).strip()
            if lab == "BODY":
                i += 1
                continue
            if lab in allowed:
                fields.append((lab, val))
                if lab.startswith("FRONTIER.CLAIM."):
                    claim_lines.append(
                        "%s: %s" % (lab.rsplit(".", 1)[1].lower(), val))
                elif lab == "FRONTIER.GATES":
                    gate_text = val
                i += 1
                continue
        m = _CLAIM_VOICE_RE.match(s)
        if m:
            claim_lines.append(s)
            i += 1
            continue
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
        m = _GATES_LINE_RE.match(s)
        if m:
            gate_text = " ".join(m.group(1).split())
            claim_lines.append(s)
            i += 1
            continue
        m = _SPINE_LABEL_RE.match(s)
        if m:
            fields.append((m.group(1).upper(), m.group(2).strip()))
            if m.group(1).upper() == "SHADOW":
                claim_done = True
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
    # M121 A2/A3 — claims via povs.parse_claims (never a hand re-parse).
    if claim_lines:
        try:
            try:
                from ... import povs as _povs
            except Exception:  # noqa: BLE001 — import shape differs by harness
                from hermes_router import povs as _povs

            parsed = _povs.parse_claims("\n".join(claim_lines))
            claims = parsed.get("claims") or {}
            notes = parsed.get("notes") or {}
            for v in _povs.VOICES:
                if v not in claims or claims.get(v) is None:
                    continue
                w = claims.get(v)
                note = str(notes.get(v) or "").strip()
                try:
                    wtxt = "%g" % float(w)  # type: ignore[arg-type]
                except Exception:  # noqa: BLE001
                    wtxt = str(w)
                val = ("%s | %s" % (wtxt, note)) if note else wtxt
                fields.append(("FRONTIER.CLAIM." + v.upper(), val))
            if claims:
                dials = _povs.dials_from_claims(claims)
                sc, rg = dials.get("scope"), dials.get("rigour")
                if sc is not None and rg is not None:
                    fields.append(("DIALS", "scope=%+0.2f; rigour=%+0.2f"
                                   % (float(sc), float(rg))))
                win = _povs.winning_voice(claims)
                if win:
                    fields.append(("FRONTIER.WINNING", str(win)))
        except Exception:  # noqa: BLE001 — claims are evidence, never a dep
            pass
    if gate_text:
        fields.append(("FRONTIER.GATES", gate_text))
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


# ---------------------------------------------------------------------------
# M113 — the higher-self frame prose is envelope, not signal
# ---------------------------------------------------------------------------
#: The marker line: `[HIGHER-SELF ORIENTATION TURN | ... ]` (the reflection and
#: completion-audit turns are the same shape).
_HS_MARKER_LINE_RE = re.compile(
    r"^[ \t]*\[HIGHER-SELF[^\n]*?TURN[^\n]*?\][ \t]*(?:\n|$)", re.MULTILINE)
#: The bracketed `[MESSAGE FROM YOUR HIGHER SELF — ...]` paragraph. It ends at
#: the `]` that closes the provenance tail `(producer=..., route_id=...)`.
_HS_MESSAGE_RE = re.compile(
    r"^[ \t]*\[MESSAGE FROM YOUR HIGHER SELF\b[^\n]*?\][ \t]*(?:\n|$)",
    re.MULTILINE)
#: The `This is you - ...` paragraph, through the end of the INTEGRATION
#: CONTRACT sentence (PRE) / the POST body's own closing sentence. Exact known
#: tails only — a fuzzy cut could take deliverable text with it.
_HS_THIS_IS_YOU_RE = re.compile(
    r"^[ \t]*This is you\s*-.*?"
    r"(?:brief is silent guidance only\.|not an accusation to answer\.)"
    r"[ \t]*(?:\n|$)",
    re.DOTALL | re.MULTILINE)
#: A trailing split marker the transport adds to a long advisory part.
_SPLIT_MARK_RE = re.compile(r"[ \t]*\(\d+/\d+\)[ \t]*$")
#: The block's ENVELOPE line — never body: the unc render's own RENDER/1
#: header, or a bracketed router header (`[ROUTER ADVISORY — ...]`). Kept at
#: the top so `frame.lane_block` takes it as the block header instead of
#: prepending a second one.
_ENVELOPE_HEAD_RE = re.compile(
    r"^\s*(?:#{1,6}\s*)?\*{0,2}\s*(?:HERMES-ROUTER\s+)?RENDER/1\b"
    r"|^\s*\[[A-Z][^\n]*\]\s*$")


def _unc_status(text: Any) -> str:
    """The RENDER/1 header's status segment (fulfill|partial|decline) — "".

    That one word IS the uncensored lane's one-line answer: the render
    contract has no TAKE line, the status segment is where it lives (M113 D5).
    """
    try:
        from ... import unc_template as _uct

        return str(_uct.parse(text).get("status") or "").strip()
    except Exception:  # noqa: BLE001
        return ""


def strip_envelope(lane: Any, text: Any) -> str:
    """Drop the higher-self frame prose from lane material (M113 A3).

    The frame is the lane's ENVELOPE, not its findings: the marker line, the
    `[MESSAGE FROM YOUR HIGHER SELF ...]` paragraph and the `This is you - ...`
    / `INTEGRATION CONTRACT: ...` paragraph are the same bytes on every turn
    and carry no per-turn answer. They stay in the model's request (the
    standing integration rule still frames it) — this is what the READER is
    shown.

    Only the exact known sentences are removed — never a fuzzy cut — and a
    line that is not one of them is returned untouched. Nothing matched ->
    the text as it came in. Never raises.
    """
    try:
        raw = str(text or "")
        if not raw.strip():
            return raw
        out = _HS_MARKER_LINE_RE.sub("", raw)
        out = _HS_MESSAGE_RE.sub("", out)
        out = _HS_THIS_IS_YOU_RE.sub("", out)
        out = _SPLIT_MARK_RE.sub("", out)
        if out == raw:
            return raw
        return out.strip("\n")
    except Exception:  # noqa: BLE001 — a schema never costs a block
        return str(text or "")


def compose(lane: Any, material: Any) -> str:
    """THE one field-block builder (M113 A4) — display and re-render share it.

    - the higher-self frame prose is dropped first (`strip_envelope`);
    - frontier material is normalised into declared fields (`normalise`);
    - every lane's `▌**LABEL** value` lines are read back (`parse_fields`);
    - order: SHARED_FIELDS as declared, then the lane group in
      LANE_FIELDS[lane] order, then any other label in first-seen order, and
      BODY last;
    - a line already emitted as a field is not repeated in the BODY;
    - no field is invented: only labels parse_fields actually found.

    With no field lines at all the (envelope-stripped) text is returned as it
    came in. Never raises; on any error returns the input.
    """
    try:
        ln = str(lane or "").strip().lower()
        raw = str(material or "")
        if not raw.strip():
            return raw
        text = strip_envelope(ln, raw)
        if ln in ("frontier", "audit"):
            text = normalise("frontier", text)
        fields = parse_fields(text)
        # M01B-25: the lane's field vocabulary is CLOSED (declared_labels). A
        # `▌**LABEL**` line whose label this lane does not declare is NOT a
        # field — the lane contract puts unclaimed material in BODY. Left as a
        # field it reached build_envelope as an undeclared key and the WHOLE
        # block was refused (observed: DOMAIN on coder, SUBJECT/DATE/
        # CLASSIFICATION on valmet, 2026-12-25). The line is carried into the
        # body as plain `LABEL: value` text: the reader still sees it, the
        # validator still rejects a crafted block (a block holding ONLY an
        # undeclared label is returned unchanged and still raises).
        allowed = declared_labels(ln)
        declared_fields = [(lab, val) for lab, val in fields
                           if lab in allowed]
        if not declared_fields:
            # v6.34.5 G3b: a frontier answer that matched none of the declared
            # shapes was shipped as unlabelled prose (0 fields, no row). Wrap
            # the frame-stripped text as ONE declared field so the block is
            # schema-shaped whatever the frontier model wrote.
            if ln == "frontier" and text.strip():
                text = field_line("BODY", text)
                fields = parse_fields(text)
                declared_fields = [(lab, val) for lab, val in fields
                                   if lab in allowed]
            if not declared_fields:
                return text
        fields = declared_fields
        # The RENDER/1 header is the block's ENVELOPE: keep it at the top and
        # out of the body (lane_block reuses it as the block's own header).
        lines = text.replace("\r\n", "\n").split("\n")
        head_lines: List[str] = []
        for n, line in enumerate(lines):
            if not line.strip():
                continue
            if _ENVELOPE_HEAD_RE.match(line):
                head_lines.append(line)
                lines.pop(n)
            break
        shared_order = {lab: n for n, lab in enumerate(SHARED_FIELDS)}
        lane_order = {lab: n for n, lab in enumerate(LANE_FIELDS.get(ln, ()))}

        def _rank(item: Tuple[str, str]) -> Tuple[int, int]:
            lab = item[0]
            if lab in shared_order:
                return (0, shared_order[lab])
            if lab in lane_order:
                return (1, lane_order[lab])
            return (2, 0)

        kept: List[Tuple[str, str]] = []
        seen = set()
        for lab, val in fields:
            if lab in seen or not str(val).strip():
                continue
            seen.add(lab)
            kept.append((lab, val))
        # M113 D5: the unc render contract has no TAKE line — the header's
        # status segment is the lane's one-line answer. Fill it from there
        # (never invented: the value is read off the material's own header).
        if ln == "uncensored" and "TAKE" not in seen:
            take = _unc_status(text)
            if take:
                kept.append(("TAKE", take))
        kept.sort(key=_rank)
        body_lines: List[str] = []
        for line in lines:
            m = FIELD_RE.match(line)
            if m:
                _lab = m.group(1)
                _val = m.group(2).strip()
                if _lab not in allowed:
                    # undeclared label -> BODY prose, markup dropped
                    if _val:
                        body_lines.append("%s: %s" % (_lab, _val))
                    continue
                if not _val and _lab == "BODY":
                    continue  # the marker is re-added once, below
                if _val:
                    continue  # already emitted as a field line
            body_lines.append(line)
        while body_lines and not body_lines[0].strip():
            body_lines.pop(0)
        while body_lines and not body_lines[-1].strip():
            body_lines.pop()
        out = list(head_lines)
        out.extend(x for x in (field_line(k, v) for k, v in kept) if x)
        if body_lines:
            # v6.34.5 G3b: a frontier BODY field already carries the text — no
            # second bare marker in front of its continuation lines.
            if not (ln == "frontier" and "BODY" in seen):
                out.append("%s**BODY**" % GLYPH)
            out.extend(body_lines)
        return "\n".join(out) if out else text
    except Exception:  # noqa: BLE001 — a schema never costs a block
        return str(material or "")
