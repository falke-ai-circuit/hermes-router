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

#: M03-02 (EMIT-SCHEMA-2 §4.7): the frozen declarations live in ONE module —
#: declarations.py — and are imported here. No literal is re-declared.
from .declarations import (
    ACCEPTED_SCHEMA_TOKENS, FIELD_ALIASES, GLYPH, LANE_FIELDS,
    REQUIRED_BY_LANE, SCHEMA as ENVELOPE_SCHEMA,
    SCHEMA_FIELDS_LEGACY as SCHEMA, SHARED_FIELDS, compose_lane)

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

    Aliases are accepted PER LANE, never globally (EMIT-SCHEMA-2 §7 V3):
    FIELD_ALIASES maps a compose lane to {alias full label -> canonical}, and
    an alias counts as declared only when its canonical label is declared on
    THIS lane (canonical LEVERAGE / alias EXPLOIT per §14:624).
    BODY is the schema's universal trailer label (every lane's compose emits
    it) and is declared on every lane (v6.34.5 G3b: the frontier prose
    fallback wraps its text as one BODY field).
    Unknown lane -> the shared spine only (never an exception, never 'all').
    """
    try:
        ln = compose_lane(str(lane or "").strip().lower())
        lane_group = LANE_FIELDS.get(ln, ())
        base = set(SHARED_FIELDS) | set(lane_group) | {"BODY"}
        aliases = set()
        for alias, canonical in FIELD_ALIASES.get(ln, {}).items():
            if canonical in base:
                aliases.add(alias)
        return frozenset(base | aliases)
    except Exception:  # noqa: BLE001
        return frozenset(SHARED_FIELDS) | {"BODY"}


def _grammar_errors(lane: Any, text: Any) -> List[str]:
    """The block grammar + declared-label errors (no requiredness)."""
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


def validate(lane: Any, text: Any) -> List[str]:
    """Errors for a lane's field block. NEVER rewrites the text.

    The render edge validates; it does not transform — the bytes the model
    was handed and the bytes the reader sees are the same bytes.  A label
    that is not declared for this lane is an error the display row records,
    not a rewrite.  Legacy errors-only entry point; `check()` is the ONE
    validator with requiredness + schema token (EMIT-SCHEMA-2 §4.6).
    """
    return _grammar_errors(lane, text)


_SCHEMA_TOKEN_RE = re.compile(r"EMIT-[A-Z]+/\d+")


def schema_token(text: Any) -> str:
    """Public name for the block header schema token read ('' when absent)."""
    return _schema_token(text)


def _schema_token(text: Any) -> str:
    """The schema token on the block's first non-empty header line, or ''."""
    try:
        for line in str(text or "").replace("\r\n", "\n").split("\n"):
            if not line.strip():
                continue
            m = _SCHEMA_TOKEN_RE.search(line)
            return m.group(0) if m else ""
        return ""
    except Exception:  # noqa: BLE001
        return ""


def stamp_header_token(text: Any, token: Any = None) -> str:
    """M03-05E P3: make the block's first line carry the schema token.

    Every block that ships to a seam gets the same version token — bracketed
    headers gain `| EMIT-ENVELOPE/2` before `]`; a block with no bracketed
    header gets a leading `[EMIT-ENVELOPE/2]`. Existing tokens are left
    untouched. Never raises; never rewrites the body.
    """
    try:
        s = str(text or "")
        if not s.strip() or schema_token(s):
            return s
        tok = str(token or ENVELOPE_SCHEMA or "").strip()
        if not tok:
            return s
        lines = s.replace("\r\n", "\n").split("\n")
        for i, line in enumerate(lines):
            if not line.strip():
                continue
            first = line.rstrip()
            if first.lstrip().startswith("[") and first.endswith("]"):
                lines[i] = first[:-1].rstrip() + " | " + tok + "]"
            else:
                lines.insert(i, "[%s]" % tok)
            return "\n".join(lines)
        return s
    except Exception:  # noqa: BLE001 — a schema never costs a block
        return str(text or "")


def _has_body(text: Any) -> bool:
    """Is a BODY section present? Marker `▌**BODY**` or non-field body text.

    BODY requiredness is read from the body section, never on parse_fields
    pairs (§4.1 R2: parse_fields drops empty-value marker lines).
    """
    try:
        raw = str(text or "").replace("\r\n", "\n")
        if "**BODY**" in raw:
            return True
        for line in raw.split("\n"):
            s = line.strip()
            if not s or FIELD_RE.match(s) or s.startswith(("[", "HERMES-ROUTER")):
                continue
            return True
        return False
    except Exception:  # noqa: BLE001
        return False


def check(lane: Any, text: Any) -> Tuple[int, List[str]]:
    """THE ONE validator (EMIT-SCHEMA-2 §4.6): `(n_fields, errors)`.

    - grammar + declared labels (per-lane aliases, §7 V3);
    - required-missing per lane as `required_missing:<LABEL>` (§4.1/§4.2);
      BODY is tested on the body section, never as a field pair;
    - header schema token: `EMIT-ENVELOPE/2`, absent, `EMIT-FIELDS/2`,
      `EMIT-ENVELOPE/1` pass; any other token appends
      `schema_version:<token>`.
    `ok = (n_fields > 0) and not errors` — computed by the caller (one
    definition, §4.6). Never raises, never rewrites.
    """
    errors: List[str] = []
    n_fields = 0
    try:
        pairs = parse_fields(text)
        n_fields = len(pairs)
        errors.extend(_grammar_errors(lane, text))
        ln = compose_lane(str(lane or "").strip().lower())
        present = set()
        for lab, _v in pairs:
            present.add(lab)
            present.add(FIELD_ALIASES.get(ln, {}).get(lab, lab))
        for lab in REQUIRED_BY_LANE.get(ln, ()):
            if lab == "BODY":
                if not _has_body(text):
                    errors.append("required_missing:BODY")
            elif lab not in present:
                errors.append("required_missing:%s" % lab)
        token = _schema_token(text)
        if token and token not in ACCEPTED_SCHEMA_TOKENS:
            errors.append("schema_version:%s" % token)
    except Exception:  # noqa: BLE001 — a schema never costs a block
        return n_fields, errors
    return n_fields, errors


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
        orig = text
        head_line = ""
        _ls = text.replace("\r\n", "\n").split("\n", 1)
        if _ls and _ENVELOPE_HEAD_RE.match(_ls[0].rstrip()):
            head_line = _ls[0].rstrip()
            text = _ls[1] if len(_ls) > 1 else ""
        fields, rest = _frontier_fields(text)
        if not fields:
            return orig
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
        if head_line:
            out = [head_line] + out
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
#: A line that is ONLY the schema token (`[EMIT-ENVELOPE/2]`) — stamped by
#: `stamp_header_token` on blocks that had no bracketed header. The header
#: scan sees through it so the real header below still stays at the top.
_SCHEMA_TOKEN_LINE_RE = re.compile(r"^\s*\[EMIT-[A-Z]+/\d+\]\s*$")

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
            # M03-13 Shape B: the BODY section is the marker line + the prose
            # verbatim as body lines — a field value cannot span lines, so the
            # multi-line prose stays parse-stable and recomposes byte-identical
            # (`▌**BODY** prose` on one line lost its continuation on a re-compose).
            wrapped = False
            if ln == "frontier" and text.strip():
                text = "%s**BODY**\n%s" % (GLYPH, text.strip("\n"))
                fields = parse_fields(text)
                declared_fields = [(lab, val) for lab, val in fields
                                   if lab in allowed]
                wrapped = True
            if not declared_fields and not wrapped:
                return stamp_header_token(text)
        fields = declared_fields
        # The RENDER/1 header is the block's ENVELOPE: keep it at the top and
        # out of the body (lane_block reuses it as the block's own header).
        lines = text.replace("\r\n", "\n").split("\n")
        head_lines: List[str] = []
        # M03-16: the header scan must see THROUGH a bare `[EMIT-ENVELOPE/2]`
        # token line. `_ENVELOPE_HEAD_RE` matches any bracketed line, so a
        # re-compose of an already-stamped block took the token line as the
        # block header, stopped, and left the real header (`### HERMES-ROUTER
        # RENDER/1 …`) in the body — the display edge then rendered different
        # bytes than the injector had hashed (`emit_parity equal=0`). Now the
        # token line stays at the top AND the header after it is still lifted.
        while lines:
            if not lines[0].strip():
                lines.pop(0)
                continue
            line = lines[0]
            if _SCHEMA_TOKEN_LINE_RE.match(line):
                head_lines.append(lines.pop(0))
                continue
            if _ENVELOPE_HEAD_RE.match(line):
                head_lines.append(lines.pop(0))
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
        # M03-13 Shape B (EMIT-SCHEMA-2 §4.1, R4 in field form): frontier
        # requires TAKE + LIMITS. A prose-only answer (the G3b BODY wrap) or a
        # POV-only answer carries neither, so the block sailed out ok=0
        # (`required_missing:TAKE` + `:LIMITS`, live 4 rows seam=llm_execution).
        # A required field the lane did not fill is the value `none` — never
        # an absent line, never a drop (V5).
        if ln == "frontier":
            _have = {lab for lab, _ in kept}
            if "TAKE" not in _have:
                kept.append(("TAKE", "none"))
            if "LIMITS" not in _have:
                kept.append(("LIMITS", "none"))
        kept.sort(key=_rank)
        body_lines: List[str] = []
        saw_body_marker = False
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
                    # M03-13 Shape A: remember an explicit empty BODY marker —
                    # a measurement/edge block has no body text, and the marker
                    # IS its body section (§4.1 R2). Dropping it made the
                    # composed block fail `required_missing:BODY`.
                    saw_body_marker = True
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
        elif saw_body_marker:
            # M03-13 Shape A: an explicit empty BODY section survives compose.
            out.append("%s**BODY**" % GLYPH)
        return stamp_header_token("\n".join(out)) if out else stamp_header_token(text)
    except Exception:  # noqa: BLE001 — a schema never costs a block
        return str(material or "")
