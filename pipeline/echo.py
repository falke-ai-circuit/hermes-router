"""pipeline/echo.py — echo guard + echo-withhold recovery (M04-03 S4 fold).

Two bodies in one module, each keeping its original name and behaviour:
  * the echo GUARD (moved verbatim from echo_guard.py — R34-8c + R34-12 item 7)
  * the echo RE-PROMPT recovery (moved from echo_reprompt.py, section below)
The root paths echo_guard.py / echo_reprompt.py are delegating shims.

PART 1 — echo_guard — R34-8c + R34-12 item 7 ENVELOPE-ECHO observability.

A delivered assistant body must be the WORK PRODUCT, never a restatement of
the router's own advisory envelope. Live specimens:

  2026-10-20 20:22 — the delivered turn read
    (The option text for "why_not" was omitted by the author. ...)
  and the turn ENDED there.

  2026-10-20 session api_1792536611_5dbebc6b — a dispatch brief was answered
  with an 8-bullet ANALYSIS OF THE BRIEF, three POVs, and a raw JSON tail
  {"brief_bullets": 8, "povs": [...], "synthesis": ...}. The item-8c guard
  missed it because its precision list only knew banner markers. R34-12
  item 7 adds the structural advisory families (povs / synthesis /
  brief_bullets / practitioner-outsider-skeptic triplet / banner tail with
  no work) so that exact body is caught.

FAMILIES are reported SEPARATELY — one `envelope_echo_delivered` route event
per matched family, so the live log says which family fired.

This module is OBSERVABILITY ONLY: it detects envelope restatement in a
delivered body and reports it as a route event. It NEVER rewrites, trims,
blocks or alters the body — the delivered text is returned untouched by
every caller. Fail-open on any error.
"""
from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

EVENT = "envelope_echo_delivered"

# Marker families -> literal marker strings (case-insensitive substring).
FAMILIES = (
    ("advisory_header", ("[ROUTER ADVISORY", "ROUTER ADVISORY — decision lane",
                         "[ROUTER FORK NOTE", "ROUTER FORK NOTE",
                         # the extraction lane's frame: a restated reading is the same
                         # failure as a restated advisory, and the guard must see it.
                         "[ROUTER DECISION READING", "ROUTER DECISION READING",
                         # canonical decision envelope + the registers it replaced, so an
                         # old transcript in context is still attributable
                         "[DECISION READING | DECISION-LANE", "DECISION READING | DECISION-LANE",
                         "[reading - not a request]")),
    ("option_text_placeholder", ("option text for",)),
    ("omission_placeholder", ("omitted by the author",)),
)

# Structural advisory families (R34-12 item 7). Each is a regex over the
# delivered body. `povs`/`synthesis`/`brief_bullets` are the raw-JSON keys of
# the advisory envelope echoed back as the turn body; the triplet is the
# three-stance prose shape.
_STRUCTURAL = (
    ("povs_array", re.compile(r'"povs"\s*:\s*\[', re.I)),
    ("synthesis_key", re.compile(r'"synthesis"\s*:', re.I)),
    ("brief_bullets", re.compile(r'"brief_bullets"\s*:', re.I)),
)
# The voices the code ACTUALLY emits (R57 four-voice set) plus the legacy names,
# because a guard that keys on a retired vocabulary cannot see the projection it
# is supposed to catch: on an isolated install the delivered body opened with
# "explorer: 0.6 | ... verifier: 0.70 | ..." and every family check missed it.
#: Two or more voice names carrying a numeric score is the projection's own
#: shape, header or no header -- the model strips the bracketed header when it
#: restates the note, which is exactly when the shape check matters.
_POV_SCORE_LINE = re.compile(
    r"(?:explorer|verifier|skeptic|operator|practitioner|outsider)"
    r"\s*:\s*-?\d*\.?\d+", re.I)
_ROUTER_TAIL = "· router ·"
#: M98: the plugin-titled banner head (`HERMES-ROUTER BANNER/1`) — both shapes
#: are router banner tails; the legacy one still appears in persisted bodies.
_ROUTER_TAIL_TITLES = ("· router ·", "HERMES-ROUTER BANNER/1")
#: A banner tail line, framed (M97 `> ` bar) or bare, titled or legacy.
_ROUTER_BANNER_LINE_RE = re.compile(
    r"(?m)^[ \t]*(?:>[ \t]*)?(?:\*\*)?(?:HERMES-ROUTER[ \t]+BANNER/1"
    r"|\u00b7[ \t]*router[ \t]*\u00b7)")


def _is_banner_tail_line(line: str) -> bool:
    try:
        s = str(line or "").strip()
        while s.startswith(">"):
            s = s[1:].lstrip()
        s = s.lstrip("*").strip()
        return s.startswith(_ROUTER_TAIL_TITLES)
    except Exception:  # noqa: BLE001
        return False
#: A LEADING run of voice:score lines is the projection itself, not an answer.
#: The tail strip cannot reach it: on an isolated install the delivered body
#: opened with "explorer: 0.6 | ... verifier: 0.8 | ... operator: 0.9 | ..."
#: then "gates: precedent=0 consequence=0", the JSON tail after it was cut, and
#: the projection prose survived as if it were the agent's own report.
_POV_HEAD_SCAN = 5

#: Lines the projection emits around its voice block; router-authored, so the
#: head cut takes them with the scores rather than leaving them stranded.


def _scored_voice_line(line: str) -> bool:
    return bool(_POV_SCORE_LINE.search(line or ""))


def is_projection_head(text: str) -> bool:
    """True when the body OPENS with the router's own voice-score projection.

    Counts scored voice lines among the first few non-empty lines rather than
    requiring them to be strictly contiguous, because a long voice line wraps and
    a wrap is not the end of the block. Two scores is the floor: a real answer
    that names one voice once is not a projection.
    """
    try:
        lines = [ln.strip() for ln in str(text or "").splitlines() if ln.strip()]
        if not lines:
            return False
        scored = sum(1 for ln in lines[:_POV_HEAD_SCAN] if _scored_voice_line(ln))
        return scored >= 2 and _scored_voice_line(lines[0])
    except Exception:  # noqa: BLE001
        return False


def cut_projection_head(text: str) -> "tuple[str, int]":
    """Remove a leading projection block, returning (rest, chars_removed).

    Cuts to the END OF THE LAST voice-score line in the opening window, so a
    voice line that WRAPS is removed whole instead of leaving its continuation
    stranded as if it were the agent's answer. Everything the cut keeps is
    returned untouched.
    """
    raw = str(text or "")
    try:
        window = raw[:800]
        hits = list(_POV_SCORE_LINE.finditer(window))
        # The projection opens the body: if the first score is not near the top,
        # this is prose that happens to cite voices, not a head block.
        if len(hits) < 2 or hits[0].start() > 40:
            return raw, 0
        nl = raw.find("\n", hits[-1].end())
        cut_at = len(raw) if nl < 0 else nl + 1
        rest = raw[cut_at:]
        # The projection's own trailer: `gates:` plus the blanks around it.
        rest = re.sub(r"^\s*(?:gates\s*:[^\n]*\n)?\s*", "", rest, count=1, flags=re.I)
        rest = rest.strip()
        if len(rest) >= len(raw):
            return raw, 0
        return rest, len(raw) - len(rest)
    except Exception:  # noqa: BLE001
        return raw, 0


#: Markers that identify text the ROUTER wrote, not the agent. Used only to
#: decide whether what survived a projection cut is a deliverable or more note.
_ROUTER_TEXT_MARKERS = (
    "gates: precedent", "gates: consequence", "next steps, in order",
    "verdict_of_record", "brief_bullets", "povs", "synthesis",
)


def _is_router_text(text: str) -> bool:
    """True when the body is still the router's own note. Never raises."""
    try:
        low = str(text or "").lower().strip()
        if not low:
            return True
        if any(m in low for m in _ROUTER_TEXT_MARKERS):
            return True
        # an opening directive line is the advisory's own next-steps shape
        first = low.splitlines()[0]
        return bool(re.match(r"^\s*(?:\d+[.)]|[-*])\s+(?:next|first|then)\b",
                             first))
    except Exception:  # noqa: BLE001
        return True


_WORK_MARKERS = (
    "pytest", "passed", "failed", "commit", "committed", "git ",
    "def ", "class ", "file", "line ", "test", "build", "diff",
)
_SHA_RE = re.compile(r"\b[0-9a-f]{7,40}\b", re.I)


def _router_tail_without_work(text: str) -> bool:
    """True when the body's last non-empty line is a router banner tail and
    the body carries no work-product evidence. Never raises."""
    try:
        lines = [ln.strip() for ln in str(text or "").splitlines() if ln.strip()]
        if not lines:
            return False
        if not _is_banner_tail_line(lines[-1]):
            return False
        low = str(text or "").lower()
        if _SHA_RE.search(low):
            return False
        return not any(m in low for m in _WORK_MARKERS)
    except Exception:  # noqa: BLE001
        return False


def detect_envelope_echo_families(text: str) -> List[str]:
    """ALL matched envelope-restatement families, in report order. Structural
    (case-insensitive), never raises. Empty list = clean body."""
    try:
        raw = str(text or "")
        low = raw.lower()
        if not low.strip():
            return []
        out: List[str] = []
        for family, markers in FAMILIES:
            if any(m.lower() in low for m in markers):
                out.append(family)
        for family, rx in _STRUCTURAL:
            if rx.search(raw):
                out.append(family)
        if all(lbl in low for lbl in ("practitioner:", "outsider:", "skeptic:")):
            out.append("pov_triplet")
        _voices = {m.group(0).split(":")[0].strip().lower()
                   for m in _POV_SCORE_LINE.finditer(raw)}
        if len(_voices) >= 2:
            out.append("pov_projection")
        # Separate family for the LINE-PER-VOICE head block: it can match while
        # the JSON tail family also matches, and it is the one the strip must
        # cut from the END the tail cuts never reach.
        if is_projection_head(raw) and "pov_projection_head" not in out:
            out.append("pov_projection_head")
        if _router_tail_without_work(raw):
            out.append("router_tail_no_work")
        return out
    except Exception:  # noqa: BLE001
        return []


def detect_envelope_echo(text: str) -> str:
    """The FIRST matched pattern FAMILY for an envelope-restatement body,
    else "". Kept for back-compat; callers that need every family use
    detect_envelope_echo_families(). Never raises."""
    fams = detect_envelope_echo_families(text)
    return fams[0] if fams else ""


EVENT_BLOCKED = "advisory_echo_blocked"
EVENT_STRIPPED = "advisory_echo_stripped"
EVENT_WITHHELD = "advisory_echo_withheld"

# M35-14 (§7 item 6): "", "", "" and
# "" are DELETED as delivery strings. Router prose substituted for
# an answer is the A2 defect; the echo guard now WITHHOLDS (action + reason),
# and the delivery decision voids the body (D2) or replaces it (D5).

# A stripped remainder must still look like a report; below this many
# non-space characters the strip is treated as a failure (and the truthful
# "" is used instead of shipping a fragment).
MIN_REPORT_CHARS = 24

# --- stripping the echoed advisory out of a work turn ---------------------
# The shapes we remove, in the order the envelope appends them:
#   1. a raw advisory JSON tail  {"povs": [...]} / {"brief_bullets": ...}
#   2. a POV / synthesis prose section ("POVs.", "Practitioner: ...")
#   3. the §10.2 router banner tail line(s)  "· router · ..."
#   4. an echoed advisory header block  "[ROUTER ADVISORY ..." / "[ROUTER FORK NOTE"
# Markers only — the detection families are NOT widened (R34-17 constraint).
_JSON_TAIL_RE = re.compile(
    r'\{\s*"(?:povs|synthesis|brief_bullets)"\s*:', re.I)
_POV_SECTION_RE = re.compile(
    r"(?im)^[ \t>*\-]*(?:povs?[ \t]*[:.\u2014-]|povs?[ \t]*$|\*\*povs?\*\*|"
    r"povs\s+and\s+synthesis)")
_SYNTH_RE = re.compile(r"(?im)^[ \t>*\-]*synthesis\b")
_POV_LABEL_RE = re.compile(r"(?im)^[ \t>*\-]*(?:practitioner|outsider|skeptic)\s*:")
_HEADER_MARKERS = ("[router advisory", "router advisory \u2014 decision lane",
                   "[router fork note",
                   # R58k: the mindset note is delivered beside advisories and
                   # tool output. If an agent echoes it, the guard must strip
                   # it -- an echoed note is the exact failure mindset_note
                   # exists to prevent, and it would otherwise read as work.
                   "[internal state readout")
# R58j bounds for the header skip: how many advisory lines may be dropped after
# the header before the guard must assume it has reached the agent's report.
HEADER_SKIP_MAX = 6
HEADER_SKIP_STOP_CHARS = 60

# R34-18 residual 1 — the shape the live echo ACTUALLY takes: a fenced JSON
# block whose top level is the agent's own report object with the advisory
# keys appended as siblings, e.g.
#
#     ```json
#     {"report": "...", "files": [...], "pytest": "5 passed",
#      "povs": [{"lens": "algorithms", "stance": "...", "argument": "..."}]}
#     ```
#
# The pre-R34-18 tail regex only matched an object that STARTED with an
# advisory key, so `chars_removed=0` while `families=povs_array` fired and the
# whole block shipped to the user. Detection unwidened (R34-17 constraint):
# only the STRIP learns the new shape.
_FENCED_BLOCK_RE = re.compile(r"```[ \t]*[A-Za-z0-9_+.-]*[ \t]*\r?\n(.*?)```",
                              re.S)
# Top-level keys that only the router's advisory envelope produces. A block
# carrying any of them is an echoed envelope, however legitimate its sibling
# keys (report/download/files/pytest) look.
_ADVISORY_JSON_KEYS = ("povs", "synthesis", "advisory", "verdict_of_record",
                       "families", "brief_bullets",
                       # R34-19f: the shapes the higher-self lanes actually
                       # append. Live fleet sweep, 10/10 agents: a RAW
                       # (unfenced) object tailed to the answer carrying
                       # {"adversarial": …}, {"p_failure": …},
                       # {"strongest_objection": …}, {"failure_mode": …} or
                       # {"sense_check": …}. The old set only knew the
                       # "povs"-first shape, so the guard fired on the family
                       # but the strip removed nothing it could see.
                       "adversarial", "p_failure", "strongest_objection",
                       "failure_mode", "sense_check")
# Last-resort scrub tokens (only used when a family fired and nothing else
# was removable): the same keys plus the POV object fields and stance labels.
_SCRUB_TOKENS = ('"povs"', '"synthesis"', '"brief_bullets"',
                 '"verdict_of_record"', '"advisory"', '"families"',
                 '"lens"', '"stance"', '"argument"',
                 "practitioner:", "outsider:", "skeptic:")


def _advisory_json_object(block: str):
    """Parsed dict for a fenced block that is an advisory envelope, else None.

    Never raises. A block that is not JSON, or is JSON without an
    advisory-only top-level key, is left to the caller untouched.
    """
    try:
        obj = json.loads(str(block or "").strip())
    except Exception:  # noqa: BLE001 — not JSON: not ours to cut
        return None
    if not isinstance(obj, dict):
        return None
    keys = {str(k).lower() for k in obj.keys()}
    return obj if keys.intersection(_ADVISORY_JSON_KEYS) else None


def _report_value(obj) -> str:
    """The human-readable report carried INSIDE an advisory JSON object."""
    for k in ("report", "summary", "answer", "message"):
        v = obj.get(k)
        if isinstance(v, str) and v.strip():
            return v.strip()
    return ""


# R34-19f — two leak shapes the tail regexes miss, both seen live.
#
# (a) RAW advisory JSON appended to the answer, with no fence and no
#     advisory key first:  …traffic burns.", "p_failure": 0.72},
#     "povs": [{"stance": …}]}   The regex tail only matched an object that
#     STARTED with an advisory key, so the block shipped to the user.
# (b) The higher-self ENVELOPE itself: "[HIGHER-SELF COMPLETION-AUDIT TURN |
#     FRONTIER-DERIVED | PROVENANCE-LOGGED]", "[HIGHER-SELF MESSAGE …]" and the
#     operating line "SEAM INSTRUCTION: the audit is complete - now PROCEED".
#     On reviewer this put 4,750 chars of internal instruction text inside the
#     delivered answer.
#
# STRIP ONLY. Detection families are deliberately NOT widened (R34-17).
_ENVELOPE_TAIL_RE = re.compile(
    r"(?im)^[ \t>*\-]*(?:\[higher-self|higher-self completion-audit turn|"
    r"higher-self message|seam instruction[:\u2014-]|.*provenance-logged)")


def _advisory_json_starts(text: str) -> List[int]:
    """Start offsets of RAW json objects in `text` that carry advisory keys.

    Never raises. Scans every '{' and keeps the offsets whose object parses and
    holds an advisory-only key; nested objects are skipped (their start is
    inside a larger match, and the larger start wins by being earlier)."""
    out: List[int] = []
    try:
        body = str(text or "")
        dec = json.JSONDecoder()
        i = body.find("{")
        while i != -1:
            try:
                obj, _end = dec.raw_decode(body[i:])
            except Exception:  # noqa: BLE001 — not JSON from here
                obj = None
            if isinstance(obj, dict):
                keys = {str(k).lower() for k in obj.keys()}
                if keys.intersection(_ADVISORY_JSON_KEYS):
                    out.append(i)
            i = body.find("{", i + 1)
    except Exception:  # noqa: BLE001
        return out
    return out


# R37-3 D1 — LANE MARKER QUARANTINE (delivery boundary).
#
# Live specimen: a delivered probe turn BEGAN with "[END ROUTER FORK NOTE]"
# before the actual answer (session api_1792679326-era probe, ledger row
# 4065). The advisory is injected into the in-flight request as an assistant
# message; the model continues and echoes the marker — and the pre-existing
# strip only knew the exact opening forms "[ROUTER FORK NOTE" / "[ROUTER
# ADVISORY", so an END/begin variant sailed through into the body.
#
# No lane marker may reach a delivered body. This drops any line carrying a
# fork-note/advisory marker, with or without a BEGIN/END/START qualifier, and
# removes an inline marker from a line that also carries real text.
_LANE_MARKER_RE = re.compile(
    r"(?i)\[\s*(?:end\s+|begin\s+|start\s+)?router\s+"
    r"(?:fork\s+note|advisory)\b[^\]]*\]?")


def strip_lane_markers(text: str) -> "tuple[str, int]":
    """Remove every fork-note/advisory LANE MARKER from a delivered body.
    Returns (body, chars_removed); the body's own text is never re-ordered.
    Never raises."""
    try:
        raw = str(text or "")
        if not raw.strip() or not _LANE_MARKER_RE.search(raw):
            return raw, 0
        out: List[str] = []
        removed = 0
        for line in raw.splitlines():
            if not _LANE_MARKER_RE.search(line):
                out.append(line)
                continue
            cleaned = _LANE_MARKER_RE.sub("", line).strip()
            removed += len(line) - len(cleaned)
            if cleaned:
                out.append(cleaned)
        return "\n".join(out).strip("\n"), removed
    except Exception:  # noqa: BLE001 — a marker guard never breaks delivery
        return str(text or ""), 0


def strip_advisory_echo(text: str) -> "tuple[str, int]":
    """Remove the echoed advisory block/tail from a body, keeping the agent's
    own deliverable report. Returns (body, chars_removed). Never raises.

    Deliberately conservative: it cuts a TAIL (JSON tail / POV section /
    synthesis / router banner), drops standalone header blocks and POV label
    lines, AND (R34-18) removes a fenced JSON block whose parsed object carries
    any advisory-only top-level key. It never re-orders or rewrites the
    remaining prose.

    Mixed blocks (the live shape): a fenced object that carries the agent's
    own `report`/`files`/`pytest` keys AND advisory keys (`povs`,
    `synthesis`, `advisory`, `verdict_of_record`, `families`,
    `brief_bullets`) is dropped WHOLE when human-readable prose already stands
    above the fence; when the report exists only inside the JSON, its `report`
    value is rendered as plain text in the block's place. No dangling fence is
    ever left behind. `chars_removed` is non-zero whenever an advisory family
    was detected (the guard asserts that relationship)."""
    try:
        raw = str(text or "")
        if not raw.strip():
            return "", 0
        # --- residual 1: fenced advisory JSON blocks (mixed-key shape) -----
        body_text = raw
        for m in reversed(list(_FENCED_BLOCK_RE.finditer(raw))):
            obj = _advisory_json_object(m.group(1))
            if obj is None:
                continue
            head = body_text[:m.start()]
            tail = body_text[m.end():]
            # Human-readable prose already standing OUTSIDE the block? Keep it
            # and drop the fence whole. Only when the report lives inside the
            # JSON does its `report` value take the block's place.
            prose = re.sub(r"```.*?```", "", head, flags=re.S).strip()
            prose_below = re.sub(r"```.*?```", "", tail, flags=re.S).strip()
            repl = ""
            if len(prose) < MIN_REPORT_CHARS and len(prose_below) < MIN_REPORT_CHARS:
                repl = _report_value(obj)
            body_text = head + (("\n\n" + repl) if repl else "") + tail
        # --- R34-19f2: the banner is NOT the echo -------------------------
        # The strip exists to remove what the router said to the AGENT. The
        # `· router ·` line is what the user is supposed to see: it is the
        # receipt for a billed consult. Cutting it here made banner presence
        # depend on the delivery seam re-attaching it, and live the seam does
        # not always fire (a turn with no audit edge keeps the stripped body),
        # so a routed turn could deliver WITHOUT its banner. Pin the banner tail
        # aside, sanitise the head, put the banner back.
        _banner_tail = ""
        _bm = _ROUTER_BANNER_LINE_RE.search(body_text)
        if _bm and _bm.start() > 0:
            _banner_tail = body_text[_bm.start():]
            body_text = body_text[: _bm.start()]

        # --- the pre-existing tail cuts -----------------------------------
        cuts = []
        for rx in (_JSON_TAIL_RE, _POV_SECTION_RE, _SYNTH_RE):
            m = rx.search(body_text)
            if m:
                cuts.append(m.start())
        # (banner already split aside above; any inline one is still a cut)
        # R34-19f: raw advisory JSON objects and the higher-self envelope are
        # TAILS in every observed shape, so their earliest start is a cut point
        # alongside the banner/POV cuts above.
        cuts.extend(_advisory_json_starts(body_text))
        _env = _ENVELOPE_TAIL_RE.search(body_text)
        if _env:
            cuts.append(_env.start())
        body = body_text[:min(cuts)] if cuts else body_text
        # drop standalone POV label lines and advisory header blocks
        keep = []
        skipping_header = False
        skipped = 0
        # R58j: the header block is a BOUNDED run, not "everything until a
        # blank line". Live, the agent's echo ran straight into its report with
        # no gap, so the skip consumed the whole 628-char turn and the guard
        # withheld it as `strip_failed` -- the guard destroyed the work it
        # exists to protect. A guard may remove the advisory and nothing else,
        # so the skip stops at the first line that looks like the agent's own
        # report: a work marker, a substantive-length line, or after
        # HEADER_SKIP_MAX lines.
        for line in body.splitlines():
            low = line.strip().lower()
            if any(mk in low for mk in _HEADER_MARKERS):
                skipping_header = True
                skipped = 0
                continue
            if skipping_header:
                if not low:
                    skipping_header = False
                    continue
                if (any(tok in low for tok in _WORK_MARKERS)
                        or len(line.strip()) >= HEADER_SKIP_STOP_CHARS
                        or skipped >= HEADER_SKIP_MAX):
                    skipping_header = False
                    keep.append(line)
                    continue
                skipped += 1
                continue
            if _POV_LABEL_RE.match(line):
                continue
            keep.append(line)
        out = "\n".join(keep)
        # Never leave a DANGLING fence: when an advisory block was cut the
        # remaining fence markers must pair up. Balanced fences (a genuine
        # code sample in the report) are left exactly as written.
        _fence_idx = [i for i, ln in enumerate(out.splitlines())
                      if ln.strip().startswith("```")]
        if len(_fence_idx) % 2 == 1:
            lines = out.splitlines()
            del lines[_fence_idx[-1]]
            out = "\n".join(lines)
        out = re.sub(r"\n{3,}", "\n\n", out).strip()
        # --- the projection HEAD is an echo too ---------------------------
        # Cutting is safe: the projection is the router's note. The guard then
        # re-checks what survived and withholds when nothing but the note was
        # there, rather than handing the note back as a report.
        out, _head_removed = cut_projection_head(out)
        if _head_removed:
            out = out.strip()
        if _banner_tail:
            out = (out + "\n\n" + _banner_tail.strip()).strip()
        # --- the invariant: a detected family must yield a real removal ---
        if len(out) >= len(raw):
            scrubbed = [ln for ln in out.splitlines()
                        if not any(tok in ln.lower() for tok in _SCRUB_TOKENS)]
            cand = "\n".join(scrubbed).strip()
            if len(cand) < len(raw):
                out = cand
        return out, max(0, len(raw) - len(out))
    except Exception:  # noqa: BLE001
        return "", 0


class EchoResult:
    """Outcome of the execution-echo guard.

    action: "strip_keep_work" (body is the CLEANED WORK REPORT — deliver it and
            keep running the delivery seam so the banner still attaches),
            "handback_failure" (no work signal — the body is the hand-back
            notice), or "withhold_echo" (work happened, strip failed — the body
            is the truthful withheld notice).
    """

    __slots__ = ("action", "body", "families", "chars_removed", "work")

    def __init__(self, action: str, body: str, families=None,
                 chars_removed: int = 0, work=None):
        self.action = action
        self.body = body
        self.families = list(families or [])
        self.chars_removed = int(chars_removed or 0)
        self.work = dict(work or {})

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return (f"EchoResult(action={self.action!r}, "
                f"removed={self.chars_removed}, "
                f"families={'|'.join(self.families)})")


def _route(log_route, event: str, **fields) -> None:
    try:
        if log_route is None:
            from ..core import telemetry as _tlm

            _tlm.log_route("POST", event_detail=event, **fields)
        else:
            log_route("POST", event_detail=event, **fields)
    except Exception:  # noqa: BLE001 — telemetry never blocks the guard
        pass


def is_no_work_echo(result: "Optional[EchoResult]") -> bool:
    """Did the guard WITHHOLD a body on a turn that produced no work at all?

    This is the one condition under which the seam may spend a re-prompt
    (``echo_reprompt.reprompt_once``). It is deliberately narrow:

      * ``handback_failure`` — the no-work branch; the guard already evaluated
        the predicate (`reason=no_work_signal`) and saw no tool traffic.
      * ``withhold_echo`` — only when the recorded work facts show no work AND
        no tool activity. `strip_failed` (a work turn) and
        `read_only_tool_activity` (tools > 0) are excluded: those turns already
        produced or consumed something, and recovery is not owed to them.

    ``strip_keep_work`` is never a withhold: the report is delivered.
    """
    try:
        if result is None:
            return False
        action = str(getattr(result, "action", "") or "")
        if action == "handback_failure":
            return True
        if action != "withhold_echo":
            return False
        work = getattr(result, "work", None) or {}
        if bool(work.get("has_work")):
            return False
        try:
            tools = int(work.get("tools") or 0)
        except (TypeError, ValueError):
            tools = 0
        return tools == 0
    except Exception:  # noqa: BLE001 — an unreadable result is not a recoverable turn
        return False


def enforce_execution_echo(text: str, session_id: str = "",
                           frame: str = "",
                           log_route: Optional[object] = None
                           ) -> "Optional[EchoResult]":
    """R34-14 item 7 + R34-17 EXECUTION_ECHO enforcement.

    When the envelope-echo guard fires AND the turn's frame resolves to
    `execution`, the echoed body must NOT be the delivered answer — but the
    decision now depends on WHAT THE TURN DID, never on body shape alone:

      * WORK turn (a terminal ran or a write/edit tool was called):
        strip the echoed advisory and keep the agent's own report
        (`advisory_echo_stripped action=strip_keep_work`). Blocking a turn
        that wrote files and passed tests is worse than the bug being fixed,
        and a guard may not report work as un-done.
      * NO work signal: block the close with the hand-back notice
        (`advisory_echo_blocked action=handback_failure
        reason=no_work_signal`) — the only path where "nothing was executed"
        is a checked fact.
      * WORK turn where the strip cannot produce a report: withhold the body
        with a notice that claims nothing about execution
        (`advisory_echo_withheld action=withhold_echo reason=strip_failed`).

    Returns an EchoResult, or None to leave the body alone. Non-execution
    frames keep the log-only contract. Never raises — a guard failure must
    never break delivery.
    """
    try:
        try:
            _reg = str(frame or "").strip().lower()
            if not _reg:
                from .. import decision_midturn as _dmt

                _reg = str(_dmt._frame_register() or "").strip().lower()
        except Exception:  # noqa: BLE001 — unresolved frame = not execution
            _reg = ""
        # --- the projection-head boundary (R62b) -------------------------
        # A body that OPENS with the voice-score projection is not an answer with
        # an advisory tail: the router's own note became the delivered text. On an
        # isolated install that whole turn WAS the note -- voices, then
        # "gates: precedent=0 consequence=0", then the note's own "Next steps, in
        # order:" directive. Cutting the head alone still delivers router prose,
        # so the boundary is evaluated before the frame branch: cut, then decide
        # on what actually survived.
        if is_projection_head(text):
            _rest, _cut = cut_projection_head(text)
            if len(_rest.strip()) < MIN_REPORT_CHARS or _is_router_text(_rest):
                _route(log_route, EVENT_WITHHELD, action="withhold_echo",
                       reason="projection_is_the_body", frame=_reg,
                       chars=int(_cut), session_id=str(session_id or ""))
                return EchoResult("withhold_echo", "",
                                  ["pov_projection_head"], _cut,
                                  {"reason": "projection_is_the_body"})
        _families_pre = detect_envelope_echo_families(text)
        if _reg != "execution":
            # R34-19f: a NON-execution frame is never handed back and never
            # withheld — but it is not licence to ship the router's own
            # advisory to the user either. Live fleet sweep, 2026-10-21: a plain
            # question ("ask your higher-self: …") has no work signal, so the
            # frame is not `execution`, and the old contract returned None here
            # (log-only) — the `{"adversarial": …, "povs": […]}` tail and, on
            # reviewer, the whole higher-self envelope with its
            # "SEAM INSTRUCTION: … now PROCEED" reached the user. Stripping is
            # not an execution decision; it is the delivery boundary.
            stripped, removed = strip_advisory_echo(text)
            if removed > 0 and len(stripped.strip()) >= MIN_REPORT_CHARS:
                _route(log_route, "advisory_tail_stripped",
                       action="strip_keep_work", frame=_reg,
                       chars_removed=removed,
                       families="|".join(_families_pre) or "none",
                       session_id=str(session_id or ""))
                return EchoResult("strip_keep_work", stripped, _families_pre,
                                  removed, {})
            # A matched family with nothing removable means the body IS the
            # router's own text -- not an answer with an advisory tail. Live
            # specimen on an isolated install: the whole delivered turn was
            # "explorer: 0.3 | ... verifier: 0.8 | ...", the guard matched, the
            # strip left too little to keep, and the log-only path shipped it.
            # The delivery boundary is the point: the router's internal note is
            # never the user's answer, whatever the frame. Withholding claims
            # nothing about work having run.
            if _families_pre:
                _route(log_route, EVENT_WITHHELD, action="withhold_echo",
                       reason="body_is_advisory", frame=_reg,
                       families="|".join(_families_pre),
                       session_id=str(session_id or ""))
                return EchoResult("withhold_echo", "", _families_pre,
                                  removed, {"reason": "body_is_advisory"})
            # Clean body and nothing removable: leave it exactly as written.
            _route(log_route, "advisory_tail_unstrippable", action="log_only",
                   frame=_reg, families="none",
                   session_id=str(session_id or ""))
            return None
        families = _families_pre
        if not families:
            return None
        chars = len(str(text or ""))
        try:
            from .. import work_signal as _ws

            work = _ws.work_facts(session_id)
        except Exception:  # noqa: BLE001 — no verdict = no work claim
            work = {"has_work": False, "predicate": "unavailable"}
        base = {
            "chars": chars,
            "families": "|".join(families),
            "frame": _reg,
            "session_id": str(session_id or ""),
            "work_signal": str(work.get("predicate") or ""),
            "tools": int(work.get("tools") or 0),
            "writes": int(work.get("writes") or 0),
            "terminal": int(work.get("terminal") or 0),
        }
        if bool(work.get("has_work")):
            stripped, removed = strip_advisory_echo(text)
            # R34-18 residual 1: `advisory_echo_stripped` may only fire when
            # the strip REMOVED something. The live defect was a family
            # detected (`families=povs_array`) while the strip returned the
            # body untouched (`chars_removed=0`) — the event then claimed a
            # strip that never happened and the echo shipped. Non-zero removal
            # is a precondition, not a statistic.
            if len(stripped.strip()) >= MIN_REPORT_CHARS and removed > 0:
                _route(log_route, EVENT_STRIPPED, action="strip_keep_work",
                       chars_removed=removed, **base)
                return EchoResult("strip_keep_work", stripped, families,
                                  removed, work)
            _route(log_route, EVENT_WITHHELD, action="withhold_echo",
                   reason="strip_failed", **base)
            return EchoResult("withhold_echo", "", families,
                              chars - len(stripped), work)
        # TRUTH IN THE NOTICE, second correction. "" asserts "No tool activity or
        # file write was observed this turn". `has_work` is deliberately strict - only a
        # terminal run or a write qualifies - so a turn that spent itself reading (the commonest
        # real investigation shape: eight reads and no writes) lands here with the predicate
        # evaluated but the claim FALSE. Deliver the notice that claims nothing about execution
        # instead: it is the same body the work-path fallback ships, so nothing new is asserted.
        if int(work.get("tools") or 0) > 0:
            _route(log_route, EVENT_WITHHELD, action="withhold_echo",
                   reason="read_only_tool_activity", **base)
            return EchoResult("withhold_echo", "", families, chars, work)
        _route(log_route, EVENT_BLOCKED, action="handback_failure",
               reason="no_work_signal", **base)
        return EchoResult("handback_failure", "", families,
                          chars, work)
    except Exception:  # noqa: BLE001
        return None


def observe(text: str, session_id: str = "", log_route: Optional[object] = None
            ) -> str:
    """Emit ONE `envelope_echo_delivered` route event PER matched family.
    Returns the FIRST matched family ('' when clean). The body is never
    touched or returned by this function. Never raises."""
    try:
        families = detect_envelope_echo_families(text)
        if not families:
            return ""
        for family in families:
            try:
                if log_route is None:
                    from ..core import telemetry as _tlm

                    _tlm.log_route("POST", event_detail=EVENT, pattern=family,
                                   reason=family,
                                   session_id=str(session_id or ""))
                else:
                    log_route("POST", event_detail=EVENT, pattern=family,
                              reason=family,
                              session_id=str(session_id or ""))
            except Exception:  # noqa: BLE001 — observability only
                pass
        return families[0]
    except Exception:  # noqa: BLE001
        return ""

# ======================================================================== #
# PART 2 — echo_reprompt: ECHO-WITHHOLD RECOVERY (folded from echo_reprompt.py)
# Exactly one re-prompt per turn, never a loop; uses the guard's own
# detection above. Module-level `call_model` stays monkeypatchable.
# ======================================================================== #
EVENT_FIRED = "echo_reprompt_fired"
EVENT_DELIVERED = "echo_reprompt_delivered"
EVENT_FAILED = "echo_reprompt_failed"

#: The re-prompt directive. It names what went wrong precisely (the previous
#: completion WAS the router's advisory), says what it is not (work), and says
#: what is required now (the actual answer), plus the one prohibition (do not
#: repeat the advisory). It never asks the model to describe itself.
DIRECTIVE = (
    "Your previous completion for this turn was the router's own advisory text "
    "returned verbatim. It is not an answer and it is not work product — the "
    "user is asking you a question, not for a restatement of internal notes. "
    "Do not repeat, quote, summarise or refer to that advisory. Produce the "
    "actual answer to the user's message now, as your own reply: the work, the "
    "report, or the decision — whatever the ask actually calls for. If the ask "
    "needs tool use, say what you will do in this reply; do not hand the turn "
    "back."
)

#: Bound on the re-prompt wait. The host kills the transform hook at 30s, and
#: the delivery seam still has work to do after this returns, so the call must
#: leave room. A re-prompt that cannot answer inside this budget is a failed
#: re-prompt, not a stalled turn.
DEFAULT_TIMEOUT_S = 12.0

#: A recovered body shorter than this is not an answer (it is a token, a
#: refusal stub, or whitespace with punctuation). Same floor the guard uses to
#: decide a stripped remainder is a report.
MIN_REPORT_CHARS = 24


def _route(log_route, event: str, **fields) -> None:
    """Route-log via the caller's writer, or the package telemetry. Never raises."""
    try:
        if log_route is None:
            from .core import telemetry as _tlm

            _tlm.log_route("POST", event_detail=event, **fields)
        else:
            log_route("POST", event_detail=event, **fields)
    except Exception:  # noqa: BLE001 — telemetry never blocks delivery
        pass


def call_model(messages: List[Dict[str, str]],
               timeout: float = DEFAULT_TIMEOUT_S) -> Optional[str]:
    """One model call. Module-level so tests can count it.

    Default transport is the plugin's existing aux lane
    (``semantic_classifier._hermes_aux_call``), which resolves the profile's own
    ``auxiliary:`` config through Hermes core — the plugin keeps no endpoint or
    key of its own. Returns the content string, or None on any failure (which
    counts as "the re-prompt produced nothing", handled by the caller as a
    fail-open).
    """
    try:
        from .. import semantic_classifier as _sc
        from ..core import budgets as _budgets

        payload = json.dumps({
            "messages": messages,
            "max_tokens": int(_budgets.budget("render").get("max_tokens", 2048)),
            "temperature": 0.0,
        })
        raw = _sc._hermes_aux_call(payload, int(max(1, round(float(timeout)))))
        if not raw:
            return None
        try:
            data: Dict[str, Any] = json.loads(raw)
            choices = data.get("choices") or []
            if choices:
                content = (choices[0] or {}).get("message", {}).get("content")
                if isinstance(content, str) and content.strip():
                    return content.strip()
        except (ValueError, TypeError, AttributeError):
            pass
        # Tolerant fallback: some doubles answer with bare text.
        text = str(raw).strip()
        return text or None
    except Exception as exc:  # noqa: BLE001 — a transport error is a failed re-prompt
        logger.error("echo_reprompt_failed reason=transport detail=%s", str(exc)[:160])
        return None


def _is_echo(body: str) -> bool:
    """Is this body the router's own text rather than the agent's answer?

    Uses the guard's own detection — never a second, looser definition. A body
    that matches a family, or that OPENS with the voice-score projection, is an
    echo; a body that is too short to be a report is not an answer either.
    """
    try:
        text = str(body or "")
        if len(text.strip()) < MIN_REPORT_CHARS:
            return True
        if detect_envelope_echo_families(text):
            return True
        if is_projection_head(text):
            return True
        # A tail-only echo (advisory appended to nothing else) survives the
        # family check but strips to nothing: if the strip removes everything
        # the body IS the note.
        stripped, removed = strip_advisory_echo(text)
        if removed > 0 and len(stripped.strip()) < MIN_REPORT_CHARS:
            return True
        return False
    except Exception:  # noqa: BLE001 — unreadable body = no recovery
        return True


def _messages(ask: str, echoed_body: str) -> List[Dict[str, str]]:
    """The re-prompt payload: the ask, the failed completion, the directive."""
    msgs: List[Dict[str, str]] = []
    ask_text = str(ask or "").strip()
    if ask_text:
        msgs.append({"role": "user", "content": ask_text})
    echo_text = str(echoed_body or "").strip()
    if echo_text:
        msgs.append({"role": "assistant", "content": echo_text})
    msgs.append({"role": "user", "content": DIRECTIVE})
    return msgs


def reprompt_once(ask: str, echoed_body: str, session_id: str = "",
                  model: str = "", log_route: Optional[object] = None,
                  timeout: float = DEFAULT_TIMEOUT_S) -> Optional[str]:
    """Re-prompt the SAME turn ONCE. Return a clean body, or None.

    Exactly one ``call_model`` invocation per call to this function — the
    function contains no loop and no retry, by construction. None means the
    caller must fail open (honest notice), never that the echo may be delivered.
    Never raises.
    """
    try:
        _route(log_route, EVENT_FIRED,
               chars=len(str(echoed_body or "")),
               ask_chars=len(str(ask or "")),
               model=str(model or ""), session_id=str(session_id or ""))
        msgs = _messages(ask, echoed_body)
        try:
            raw = call_model(msgs, timeout)
        except Exception as exc:  # noqa: BLE001 — a raising double is a failed call
            logger.error("echo_reprompt_failed reason=call_error detail=%s",
                         str(exc)[:160])
            raw = None
        body = str(raw or "").strip()
        if not body:
            _route(log_route, EVENT_FAILED, reason="empty",
                   session_id=str(session_id or ""))
            return None
        if _is_echo(body):
            _route(log_route, EVENT_FAILED, reason="second_echo",
                   chars=len(body), session_id=str(session_id or ""))
            return None
        _route(log_route, EVENT_DELIVERED, chars=len(body),
               model=str(model or ""), session_id=str(session_id or ""))
        return body
    except Exception as exc:  # noqa: BLE001 — recovery never breaks the turn
        logger.error("echo_reprompt_failed reason=exception detail=%s", str(exc)[:160])
        return None
