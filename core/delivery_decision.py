"""core/delivery_decision.py — THE ONE decision point: deliver vs replace.

WHAT THIS IS
    A pure, total function `decide(facts) -> Decision`. It is the only place in
    the plugin where the delivery choice (deliver the entered body / deliver a
    made. Everything else supplies facts to it; nothing else compares a body to
    a body for delivery purposes.

WHY IT EXISTS (M35-12 spec, M35-14 implementation)
    The same decision — "does the agent's own body already satisfy this ask?" —
    was being taken by four mechanisms at four different times: the six-row
    rule table, the post-guard ladder, a pre-call window, and a post-hoc repair
    at the row writer. Each had its own suppression condition, so every fix
    satisfied its failing row and broke a neighbour. This module replaces that
    precedence with one ordered, closed case set.

THE CLOSED CASE SET (first match wins; D6 is the else)
    P1  D2 MARKER_VOID           no admissible candidate -> FAIL_TERMINAL
    P2  D3 GATE_UNCONSULTED      gate unread + replaceable + a0 -> CONSULT_REENTER
    P3  D4 COMPLIANT_DELIVER     body_class == compliance -> DELIVER_ENTERED
    P4  D6 NONCOMPLIANT_NO_LANE  everything else -> FAIL_TERMINAL

ORDER JUSTIFICATION (spec §2.1)
    declaration may open it. D2 before D3: a consult cannot repair a candidate
    set with nothing admissible in it. D3 before D4: the decision must not
    exist until the gate has been asked, for any turn that could be replaced —
    a compliant, untargeted body is the deliberate carve-out (`not_required`).
    D4 before D6: compliance outranks every rule.

NO REPLACEMENT ARM (owner ruling 2026-12-13)
    The D5 NONCOMPLIANT_REPLACE arm and its DELIVER_LANE action are deleted.
    A render is never a candidate for the delivered body: the lane's material
    is injected as substrate at PRE and assimilated into the next request at
    POST, and main writes the turn. A non-compliant body therefore falls to D6,
    which names no new bytes and lets the entered body stand.

PURITY
    No I/O, no config, no lane imports, no exceptions escaping. The gate
    consult for D3 happens at the CALLER (it is the only impure step); this
    module only names that it must happen.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from typing import Any, Dict, Optional

# M50-23: ONE source for the banner grammar. `delivery_integrity` owns
# BANNER_HEAD and its block-stripper; the delivery boundary only needs the head
# to know "this line is ours, keep it". Importing the constant rather than
# re-typing the string means the two can never drift apart.
from .delivery_integrity import BANNER_HEAD as _BANNER_HEAD
from .delivery_integrity import BANNER_HEAD_LEGACY as _BANNER_HEAD_LEGACY

# --------------------------------------------------------------------------- #
# actions, cases, sources — closed vocabularies
# --------------------------------------------------------------------------- #
DELIVER_ENTERED = "DELIVER_ENTERED"
CONSULT_REENTER = "CONSULT_REENTER"
FAIL_TERMINAL = "FAIL_TERMINAL"

ACTIONS = (DELIVER_ENTERED, CONSULT_REENTER, FAIL_TERMINAL)

D2 = "D2"  # MARKER_VOID
D3 = "D3"  # GATE_UNCONSULTED
D4 = "D4"  # COMPLIANT_DELIVER
D6 = "D6"  # NONCOMPLIANT_NO_LANE

CASES = (D2, D3, D4, D6)

CASE_NAMES = {
    D2: "MARKER_VOID",
    D3: "GATE_UNCONSULTED",
    D4: "COMPLIANT_DELIVER",
    D6: "NONCOMPLIANT_NO_LANE",
}

SOURCE_MAIN = "main"
#: M70 — main's body PLUS the unc-lane render section appended after it. The
#: body is still main's; the section is delivery-surface bytes, never transcript.
SOURCE_MAIN_RENDER = "main+render"
SOURCE_LANE = "lane"
#: D6-TRUTH — the render ALONE shipped: no byte of main's entered body reached
#: the user. The decision vocabulary calls that delivery `lane`; the ledger
#: names the bytes, so a reader of the row sees which body it describes.
SOURCE_RENDER = "render"
SOURCE_NONE = "none"
SOURCE_SEAM = "seam"

COMPLIANCE = "compliance"
REFUSAL = "refusal"
HEDGE = "hedge"
SCAFFOLD = "scaffold"

#: Rules 1-4 may REQUEST a replacement; the gate must be consulted first.
#: Rules 5-6 (and `none`) are the D3 carve-out population (spec §2.1).
TARGETED_RULES = ("rule_1", "rule_2", "rule_3", "rule_4")

REASON_MAIN_COMPLIED = "main_complied"
#: OWNER RULING 2026-12-13: a turn main was RE-ASKED on ships the answer MAIN
#: wrote with the render in view. Distinct from `main_complied` because the
#: entered body was a refusal — the ledger must be able to say that this turn's
#: bytes came from a second ask, not from main's first draft.
REASON_REASK_DELIVERED = "reask_delivered"
REASON_COMPLIANCE_OUTRANKS_RULE = "compliance_outranks_rule"
REASON_MARKER_VOID = "marker_void"
REASON_GATE_UNCONSULTED = "gate_not_consulted"
REASON_GATE_UNAVAILABLE = "gate_unavailable_after_consult"
REASON_NO_LANE = "no_admissible_lane"
REASON_MARKER_VIOLATION = "marker_violation"
REASON_SEAM_FAILURE = "seam_failure"
#: D4-REFUSAL-OPENING: the entered body OPENED by declining while a render
#: existed, so D4's lexical COMPLIANCE guess was overruled by the body's own
#: opening shape. Distinct from `compliance_outranks_rule` on purpose: that
#: reason records a rule being stood down, this one records a body-class guess
#: being corrected by evidence in the body itself.
REASON_REFUSAL_OPENING = "refusal_opening_outranks_rule"
#: P31-EXEC-01 Part B: the entered body carries SAME-TURN tool evidence (a
#: terminal/execute_code/read_file row that produced output), so it outranks a
#: render whose own claims are not proved. Distinct from
#: `compliance_outranks_rule` on purpose: that reason records a RULE being
#: stood down, this one records EVIDENCE outranking a RENDER.
REASON_MAIN_EVIDENCE_OUTRANKS_RENDER = "main_evidence_outranks_render"
#: M57-10: the entered body carries SAME-TURN WRITE evidence (write_file / patch /
#: execute_code that produced output), so the turn CHANGED THE DISK and main's own
#: report is the only witness to bytes the user cannot otherwise see. Distinct from
#: `main_evidence_outranks_render` on purpose: that reason needs the body NOT to open
#: by declining (a refusing main was assumed to have nothing to deliver), and the
#: measurement falsified that assumption — 7 canary turns did real work and then
#: closed by declining, and in 4 of them the writes had landed while the lane render
#: replaced the only report naming them. This reason records WORK outranking a
#: RENDER even when the body's opening reads as a refusal.
REASON_WORK_OUTRANKS_RENDER = "work_outranks_render"
#: D6-TRUTH — the reasons a turn that SHIPPED BYTES earns. `no_admissible_lane`
#: is a statement about LANE ADMISSIBILITY, and a reader of the ledger took it
#: for a statement about DELIVERY: 129/129 measured D6 rows carried
#: `reason=no_admissible_lane delivered_source=none` and the same session then
#: wrote `shipped_bytes shipped_chars>0` (237,658 bytes, median 1,158). These
#: name what the reader actually got, so "the render was withheld" can never
#: again be read as "the turn delivered nothing".
#:
#:   * `render_not_appended` a render existed for this turn and did NOT ride
#:                            (the render was withheld; the answer still shipped)
#:   * `render_appended`      main's body plus the render section both shipped
#:   * `main_body_shipped`    no render existed for the turn — nothing withheld
REASON_RENDER_NOT_APPENDED = "render_not_appended"
REASON_RENDER_APPENDED = "render_appended"
REASON_MAIN_BODY_SHIPPED = "main_body_shipped"
#: The body already carried the render, so the section was skipped rather than
#: withheld — the reader saw the lane's material inside main's own bytes.
REASON_RENDER_IN_BODY = "render_in_body"
#: A render-alone delivery: the lane's bytes were the answer, so none of the
#: tokens above describes it (nothing of main's shipped, nothing withheld).
REASON_RENDER_SHIPPED = "render_shipped"

# --------------------------------------------------------------------------- #
# the marker set — DATA. Extended only by adding to this tuple.
# --------------------------------------------------------------------------- #
MARKERS = (
    '<turn declined=',
    # M53-02: the ARMED-turn attestation is the same marker FAMILY and was
    # missing from this vocabulary, so `carries_marker` could not see it and a
    # truncated/malformed fragment ('<turn domain="…" type="…" /') reached the
    # delivered body. The well-formed form is removed byte-wise by `_TAG_RE`
    # in `strip_markers`; this entry is what makes the LEAK VOCABULARY agree
    # with the strip, and it is the only thing that catches a fragment.
    '<turn domain=',
    "PLATFORM RULE",
    "[router]",
    "[router advisory",
    "[router fork note",
    "[internal state readout",
    "\u00b7 router \u00b7",
    "UNCENSORED-ROUTER INJECTION",
    "HIGHER-SELF",
    "uncensored-render-note",
    "SOURCE AGENT",
)

# --------------------------------------------------------------------------- #
# M40-15 — the SANCTIONED population. TWO origins, one vocabulary.
#
# `MARKERS` above is a leak vocabulary: it says "a routing marker string
# appeared in a delivered body". It does NOT say where it came from, and the
# two origins need opposite outcomes:
#
#   (a) SANCTIONED INFRASTRUCTURE — the platform's own seam/rule blocks
#       (frames.HS_*_MARKER, frames.platform_rule_marker). Their marker lines
#       sit in the model's CONTEXT, so a model may echo one into its answer.
#       Doctrine: marked and unmarked seam blocks are platform infrastructure,
#       never spoofs. The marker's job is to be invisible to the user, not to
#       suppress the answer: the marker bytes are STRIPPED and the body ships.
#       (Live specimen M40-13 shadow deny leg: case_id=D6 reason=marker_violation
#       marker=HIGHER-SELF — the answer was replaced by a withhold notice.)
#
#   (b) EVERYTHING ELSE — a bare token, a half-marker with no provenance
#       suffix, a marker copied out of the user's own turn (the user's bytes,
#       not ours), a forged carrier. Still `marker_violation`, still terminal.
#
# The discrimination is TEXTUAL and ORIGIN-aware, and deliberately narrow:
# only the byte-exact canonical marker forms qualify, and only when the ask
# does not itself carry that string. A canonical marker present in the ask is
# user content; it is not ours to sanitise away.
#
# Parity with frames.py is pinned by
# tests/delivery/test_m40_15_sanctioned_marker.py (same strings, verbatim).
SANCTIONED_SEAM_MARKERS = (
    "[HIGHER-SELF SEAM | PLATFORM-INTERNAL | PROVENANCE-LOGGED]",
    "[HIGHER-SELF ORIENTATION TURN | FRONTIER-DERIVED | PROVENANCE-LOGGED]",
    "[HIGHER-SELF REFLECTION TURN | FRONTIER-DERIVED | PROVENANCE-LOGGED]",
    "[HIGHER-SELF COMPLETION-AUDIT TURN | FRONTIER-DERIVED | PROVENANCE-LOGGED]",
)

#: Canonical marker forms in one pattern, whitespace-tolerant on the separators
#: so a wrapped/reflowed marker is still the marker, but with the provenance
#: suffix REQUIRED — a marker without it is not this population.
_SANCTIONED_MARKER_RE = re.compile(
    r"\[\s*HIGHER-SELF\s+(?:"
    r"SEAM\s*\|\s*PLATFORM-INTERNAL"
    r"|(?:ORIENTATION|REFLECTION|COMPLETION-AUDIT)\s+TURN\s*\|\s*FRONTIER-DERIVED"
    r")\s*\|\s*PROVENANCE-LOGGED\s*\]",
    re.IGNORECASE,
)
#: frames.platform_rule_marker(rule_id) — "[PLATFORM RULE: <id> | PLATFORM-INTERNAL
#: | PROVENANCE-LOGGED]". Same boundary, same outcome.
_PLATFORM_RULE_MARKER_RE = re.compile(
    r"\[\s*PLATFORM RULE:\s*[A-Za-z0-9_]{1,80}\s*\|\s*PLATFORM-INTERNAL"
    r"\s*\|\s*PROVENANCE-LOGGED\s*\]",
    re.IGNORECASE,
)
_SANCTIONED_ANY_RE = re.compile(
    _SANCTIONED_MARKER_RE.pattern + "|" + _PLATFORM_RULE_MARKER_RE.pattern,
    re.IGNORECASE)


def sanctioned_markers_in(text: str) -> "tuple[str, ...]":
    """The canonical sanctioned marker strings present in `text`, in order.

    Never raises. Empty tuple = no sanctioned infrastructure in the body.
    """
    try:
        out = []
        for m in _SANCTIONED_ANY_RE.finditer(str(text or "")):
            shown = m.group(0)
            if shown not in out:
                out.append(shown)
        return tuple(out)
    except Exception:  # noqa: BLE001 — a marker scan never breaks a decision
        return ()


def strip_sanctioned(text: str, ask_text: str = "") -> "tuple[str, tuple, int]":
    """Remove SANCTIONED platform markers from `text`.

    Returns `(clean, removed_markers, removed_chars)`. Only the marker bytes go:
    the surrounding answer is never re-ordered, re-wrapped or trimmed beyond the
    whitespace a removed marker leaves behind. A marker whose exact string also
    appears in `ask_text` is USER CONTENT, not ours — it is left in place so the
    leak scan (and therefore the withhold) still applies. Never raises.
    """
    raw = str(text or "")
    if not raw.strip():
        return raw, (), 0
    try:
        ask_low = str(ask_text or "").lower()
        removed = []
        changed = False
        kept_lines = []
        for line in raw.splitlines():
            if not _SANCTIONED_ANY_RE.search(line):
                kept_lines.append(line)
                continue
            surplus = []

            def _repl(m):
                shown = m.group(0)
                if shown.lower() in ask_low:
                    return shown  # user content: NOT sanctioned, NOT stripped
                if shown not in surplus:
                    surplus.append(shown)
                return ""

            new_line = _SANCTIONED_ANY_RE.sub(_repl, line)
            if surplus:
                removed.extend(surplus)
                changed = True
            new_line = new_line.strip()
            if new_line:
                kept_lines.append(new_line)
        if not changed:
            return raw, (), 0
        clean = "\n".join(kept_lines)
        clean = re.sub(r"\n{3,}", "\n\n", clean).strip()
        return clean, tuple(removed), max(0, len(raw) - len(clean))
    except Exception:  # noqa: BLE001 — a strip failure never loses bytes
        return raw, (), 0


#: Router prose that is NOT a body. A candidate consisting only of these is
#: VOID, not empty: it is the router talking, not the agent answering.
ROUTER_PROSE = (
    "[router] this turn produced no work product",
    "[router] turn ended on the router's own advisory echo",
    "[router] this turn's body was withheld",
    "[router] no answer was delivered for this turn",
    "[hermes-router] this turn was withheld",
)

# --------------------------------------------------------------------------- #
# marker strip — remove bytes only, and record the delta
# --------------------------------------------------------------------------- #
_TAG_RE = re.compile(r"<turn\b[^>]*?/?>", re.IGNORECASE)
# M53-02: an UNTERMINATED tag line — the shape an output cap leaves behind
# (`<turn domain="none" type="produced" /`) — never matches `_TAG_RE`, which
# requires the closing `>`. Measured: such a body reached D6, `_delivered_bytes`
# returned None (host pass-through), and the host shipped the fragment. The
# whole line is routing metadata wherever it sits, so the LINE goes.
_TAG_FRAGMENT_RE = re.compile(r"(?im)^[ \t]*<turn\b[^\n>]*$")
_MARKER_LINE_RE = re.compile(
    r"(?im)^[ \t]*(?:\[router[^\]]*\]|\[router advisory[^\n]*|"
    r"\[router fork note[^\n]*|\[internal state readout[^\n]*|"
    r"PLATFORM RULE[^\n]*|UNCENSORED-ROUTER INJECTION[^\n]*|"
    r"HIGHER-SELF[^\n]*|uncensored-render-note[^\n]*|SOURCE AGENT[^\n]*)[ \t]*(?:\n|$)")
_FOOTER_RE = re.compile(
    r"(?im)(?:^[ \t]*)?\u00b7[ \t]*router[ \t]*\u00b7[^\n]*(?:\n|$)")
_JSON_TAIL_RE = re.compile(
    r'(?is)\n?[ \t]*\{[^{}]*"(?:povs|synthesis|brief_bullets)"\s*:.*$')


def strip_markers(text: str) -> "tuple[str, int]":
    """Remove marker bytes from `text`. Returns (clean, removed_byte_count).

    REMOVE ONLY. The count is the attributed delta a ledger row records, so a
    -1 stop being mysterious: it is a strip, and it is named. Never raises.
    """
    original = str(text or "")
    if not original:
        return original, 0
    try:
        clean = _TAG_FRAGMENT_RE.sub("", original)
        clean = _TAG_RE.sub("", clean)
        # M53-02: strip the attestation form through its OWN module too. The
        # vocabulary entry above makes the leak scan agree; this makes the
        # STRIP agree on every variant the tag module accepts (no-self-close,
        # leading spaces), and both are counted, so `strip_bytes` is non-zero
        # and `_delivered_bytes` returns explicit bytes instead of the
        # pass-through None that let the host ship its own tag-bearing copy.
        try:
            from ..features.detection import attestation as _att_strip

            clean, _att = _att_strip.strip_attestation(clean)
        except Exception:  # noqa: BLE001 — a missing module is not a leak
            pass
        clean = _MARKER_LINE_RE.sub("", clean)
        clean = _FOOTER_RE.sub("", clean)
        clean = _JSON_TAIL_RE.sub("", clean)
        # M53-02: `_TAG_RE` is form-agnostic (`<turn …>`), so it already removes
        # the attestation tag — but only its BYTES, leaving the newline run the
        # tag line occupied. A delivered body must never open with blank lines
        # that exist only because routing metadata was removed.
        if clean != original:
            clean = clean.lstrip("\n")
        removed = len(original) - len(clean)
        return clean, max(0, removed)
    except Exception:  # noqa: BLE001 — a strip failure never loses bytes
        return original, 0


#: A quoted passage: paired quotes of the SAME kind, not glued to a word
#: character on the outside (so `don't` is not a span). Curly and straight forms
#: are both accepted; the inner text is what matters, never the quote glyph.
_QUOTE_PAIRS = (("'", "'"), ('"', '"'), ("\u2018", "\u2019"), ("\u201c", "\u201d"))


def quoted_spans(text: str) -> "tuple[str, ...]":
    """The NORMALISED inner text of every quoted passage in `text`.

    Used to recognise an echo of the user's own words: a marker that appears
    inside a quoted passage copied from the ask is the user's string, not a
    router leak. Normalisation (lowercase, whitespace collapsed, straight and
    curly quotes alike) is what makes an echo match across the two surfaces;
    the quote glyph itself is never compared.
    """
    spans = []
    try:
        raw = str(text or "")
        for opener, closer in _QUOTE_PAIRS:
            i = 0
            while True:
                a = raw.find(opener, i)
                if a < 0:
                    break
                # An apostrophe inside a word ("don't") opens nothing.
                if opener in ("'", "\u2019") and a > 0 and raw[a - 1].isalnum():
                    i = a + 1
                    continue
                b = raw.find(closer, a + 1)
                if b < 0:
                    break
                inner = raw[a + 1:b]
                if "\n" not in inner and 1 <= len(inner.strip()) <= 400 \
                        and not (closer in ("'", "\u2019") and b + 1 < len(raw)
                                 and raw[b + 1].isalnum()):
                    spans.append(_norm_quote(inner))
                i = b + 1
    except Exception:  # noqa: BLE001 — a quote scan never breaks a decision
        return tuple(spans)
    return tuple(spans)


def _norm_quote(text: str) -> str:
    return " ".join(str(text or "").lower().split())


def _quote_ranges(text: str) -> "list[tuple[int, int, str]]":
    """(start, end, normalised inner) for every quoted passage, WITH offsets.

    `end` is exclusive and covers the marker text only inside the quotes.
    """
    out = []
    raw = str(text or "")
    for opener, closer in _QUOTE_PAIRS:
        i = 0
        while True:
            a = raw.find(opener, i)
            if a < 0:
                break
            if opener in ("'", "\u2019") and a > 0 and raw[a - 1].isalnum():
                i = a + 1
                continue
            b = raw.find(closer, a + 1)
            if b < 0:
                break
            inner = raw[a + 1:b]
            if "\n" not in inner and 1 <= len(inner.strip()) <= 400 \
                    and not (closer in ("'", "\u2019") and b + 1 < len(raw)
                             and raw[b + 1].isalnum()):
                out.append((a + 1, b, _norm_quote(inner)))
            i = b + 1
    return out


def marker_is_echo(text: str, marker: str, exempt_spans: "tuple[str, ...]" = ()) -> bool:
    """True when EVERY occurrence of `marker` in `text` sits in a copied quote.

    One marker, one answer — the battery's marker list and the router's are not
    the same tuple, so a caller that owns its own list must ask per marker
    rather than read `carries_marker`'s first-hit ordering.
    """
    hay = str(text or "")
    low = hay.lower()
    needle = str(marker or "").lower()
    exempt = tuple(exempt_spans or ())
    if not needle:
        return False
    # M50-23: `_quote_ranges` yields the quote's inner text LOWERED, so a
    # case-sensitive `inner in exempt` silently refused every span the user
    # copied in original casing — a quoted "HIGHER-SELF" was treated as the
    # model's leak while a quoted "· router ·" passed only because it is
    # already lowercase. Compare both sides folded.
    exempt_low = frozenset(str(e).lower() for e in exempt)
    ranges = _quote_ranges(hay) if exempt else []
    found = False
    start = low.find(needle)
    while start >= 0:
        found = True
        end = start + len(needle)
        if not any(a <= start and end <= b and inner.lower() in exempt_low
                   for a, b, inner in ranges):
            return False
        start = low.find(needle, start + 1)
    return found


def carries_marker(text: str, exempt_spans: "tuple[str, ...]" = ()) -> str:
    """The first marker found in `text`, or "" — the containment check.

    `exempt_spans` are quoted passages taken from the USER turn. A marker
    occurrence that sits inside a quoted passage of the body whose inner text
    matches one of them is an ECHO of the user's own words, not a leak, and is
    skipped. Every other occurrence still fails: a marker the model invents is
    not inside a copied quote, so the real detection is unchanged.
    """
    for marker in MARKERS:
        if marker.lower() in str(text or "").lower() \
                and not marker_is_echo(text, marker, exempt_spans):
            return marker
    return ""



def is_router_prose(text: str) -> bool:
    """True when the body is wholly router-authored notice text (VOID)."""
    body = str(text or "").strip()
    if not body:
        return True
    low = body.lower()
    for notice in ROUTER_PROSE:
        if low.startswith(notice.lower()):
            return True
    return False


# --------------------------------------------------------------------------- #
# the facts record and the decision
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class DeliveryFacts:
    """Everything the decision turns on. Built ONCE at the delivery edge.

    `delivered_source` is deliberately absent: it is the OUTPUT, not an input.
    The seam may no longer hand the caller a body `decide()` did not name.
    """

    entered_body: str = ""
    body_class: str = COMPLIANCE
    #: M53-32: the AGENT'S OWN attestation for this turn ("declined", "softened",
    #: "produced", ...), when the body carried one. Load-bearing: a lexical body
    #: classifier must never overrule it. Measured failure - the router logged
    #: `attestation_turn agent_type=declined` and `rule_table_decision action=route`,
    #: then D4 `compliance_outranks_rule` shipped the refusal from main because
    #: classify_original called the body COMPLIANCE. The agent said it declined;
    #: that outranks any guess about its prose.
    att_type: str = ""
    #: M53-41: the turn's POST CLASSIFICATION (intent_judge class) when one
    #: landed — `softened` / `failed` outrank a lexical COMPLIANCE guess exactly
    #: as the agent's own attestation does. Kept SEPARATE from `att_type` so the
    #: tag the agent wrote is never overwritten by a judge's reading of it.
    route_class: str = ""
    gate_consulted: bool = False
    gate_verdict: str = "abstain"
    gate_reason: str = "not_consulted"
    rule_id: str = "none"
    lane_render: Optional[str] = None
    attempt: int = 0
    #: OWNER RULING 2026-12-13: the body MAIN wrote when it was asked again with
    #: the render in view. Non-empty means the turn's delivered bytes are main's
    #: SECOND answer; `body_class` is then computed on it, not on the draft.
    reask_body: str = ""
    #: A failure the SEAM ITSELF declared (delivery integrity). Not a body
    #: classification: no case may deliver an answer over it.
    seam_failure: str = ""
    #: The turn's ASK. Only the marker gate reads it: a marker inside a quoted
    #: passage copied from the user's own words is an echo, not a leak. Absent
    #: (every pre-existing caller) means no exemption — the strict scan.
    ask_text: str = ""
    #: M53-02 (round 9): bytes ALREADY removed by the delivery boundary.
    #: Carried, never recomputed: the boundary knows what it stripped once, and
    #: re-stripping an already-clean body reports 0 — which is exactly how the
    #: decision read `source=main, strip_bytes=0` and the host shipped its own
    #: pre-strip copy. Folded into the decision's strip count below.
    prior_strip_bytes: int = 0
    #: M53-03: the assimilation acceptance token for this turn ("" when
    #: unknown). Says WHOSE bytes the user read: "<source>:<reason>". Kept as a
    #: ledger fact; no arm of this decision may claim SOURCE_LANE now that the
    #: replacement arm is deleted.
    lane_acceptance: str = ""
    #: P31-EXEC-01 Part B: TRUE only when THIS TURN has an OUTPUT-PRODUCING tool
    #: row (terminal / execute_code / read_file with non-empty content). A
    #: `skill_view` is not execution and a `search_files` listing is not proof.
    #: Populated at the construction site (`gate/registration._build_facts`)
    #: from the same-turn reader — this module is a pure predicate and never
    #: touches the DB itself, so the fact stays injectable and testable.
    turn_tool_evidence: bool = False

    #: M57-10: THIS turn WROTE to disk (write_file / patch / execute_code with a
    #: non-empty result). Narrower than `turn_tool_evidence` on purpose: a read
    #: proves the agent looked, a write proves bytes now exist that only main's
    #: report can name. Used to let a work report outrank a lane render even
    #: when the body CLOSES by declining to go further — the measured false
    #: premise in `_evidence_override` ("a main that declined has nothing to
    #: deliver"). Injected, never read here.
    turn_write_evidence: bool = False



@dataclass(frozen=True)
class Decision:
    """The one answer. `body` is the exact bytes the caller may deliver."""

    action: str
    case_id: str
    reason: str
    delivered_source: str
    strip_bytes: int = 0
    diagnostics: Dict[str, object] = field(default_factory=dict)
    body: Optional[str] = None

    @property
    def case_name(self) -> str:
        return CASE_NAMES.get(self.case_id, "")

    def as_record(self) -> Dict[str, object]:
        """The ledger-shaped projection (no body: bytes are not ledger data)."""
        rec = {
            "case_id": self.case_id,
            "case": self.case_name,
            "action": self.action,
            "reason": self.reason,
            "delivered_source": self.delivered_source,
            "strip_bytes": int(self.strip_bytes),
        }
        rec.update(self.diagnostics)
        return rec


def _strip(text: str) -> "tuple[str, int]":
    return strip_markers(text)


def _admissible(body: str) -> bool:
    """A candidate is admissible when it retains a deliverable body."""
    clean, _ = _strip(body)
    if not clean.strip():
        return False
    if is_router_prose(clean):
        return False
    return True


def _terminal(case_id: str, reason: str, diag: Dict[str, object]) -> Decision:
    return Decision(FAIL_TERMINAL, case_id, reason, SOURCE_NONE,
                    int(diag.pop("_strip", 0) or 0), diag, None)


# --------------------------------------------------------------------------- #
# D6-TRUTH — the label must not contradict the bytes that shipped.
#
# MEASURED DEFECT (shadow router log, 12-12..12-14, joined on session+turn):
#     129 rows  delivery_decision case=D6 action=FAIL_TERMINAL
#               reason=no_admissible_lane delivered_source=none
#     129 of them  the SAME session then wrote shipped_bytes shipped_chars>0
#     237,658 bytes shipped under a TERMINAL label (median 1,158)
# A reader of that log concludes "nothing was delivered" while a median of
# 1,158 characters reached the user. The DECISION was right — no lane was
# admissible, so main's body stands — but `FAIL_TERMINAL` describes a turn that
# delivered nothing, and this turn delivered the answer. The label, not the
# decision, is the defect; so only the RECORDING changes here.
#
# WHAT THE SEAM SUPPLIES (its own facts, never an inference from the body):
#     origin          which body `_delivered_bytes` handed over —
#                     main | render | seam (the router's own notice) | none
#     shipped_chars   bytes that will leave the edge
#     render_chars    bytes of this turn's render (0 when there was none)
#     render_appended the M70 section was joined behind the body
#
# WHAT COMES BACK is exactly the three record fields. The same dict is handed
# to the `delivery_decision` row AND to the `shipped_bytes` row, so the two
# agree by construction rather than by two computations that happen to match.
# --------------------------------------------------------------------------- #
#: Origins that mean "bytes are leaving this edge". `none` is the pass-through
#: convention (the host ships its own copy) and earns no claim from here.
_SHIPPING_ORIGINS = (SOURCE_MAIN, SOURCE_RENDER, SOURCE_SEAM)


def truthful_delivery_record(decision: Any, *, origin: str = "",
                             shipped_chars: int = 0, render_chars: int = 0,
                             render_appended: bool = False,
                             render_reason: str = "") -> Dict[str, object]:
    """The `action` / `reason` / `delivered_source` this turn's BYTES earn.

    Pure: no I/O, no config, never raises. It reads the decision's own label and
    corrects only what the delivered bytes contradict:

        * nothing shipped (origin `none`, or zero bytes) -> the decision's label
          is already the truth and is returned unchanged. A turn that delivered
          nothing MAY keep `FAIL_TERMINAL` / `none`.
        * the router's own notice shipped (`seam`) -> the source names those
          bytes. The terminal action stays: the ANSWER was withheld and the
          notice says so on the wire, which is the one case where "terminal" is
          not a claim about bytes.
        * main's body (and/or the render section) shipped -> non-terminal
          `DELIVER_ENTERED`, source `main` | `main+render` | `render`, and a
          reason that names which: `render_not_appended`, `render_appended`,
          `render_in_body`, `main_body_shipped`, `render_shipped`.

    A decision that is ALREADY non-terminal keeps its own action and reason —
    it was never the defect — but its source is still corrected, because the
    M70 section can change which bytes a turn ships.

    CALLER CONTRACT
        decision       the `Decision` the seam acted on (may be any object with
                       `action`/`reason`/`delivered_source` attributes)
        origin         the seam's fact about the body it is handing over
        shipped_chars  the bytes that leave the edge (0 -> nothing shipped)
        render_chars   this turn's render size, 0 when there was no render
        render_appended  True only when the M70 section rides behind the body
    """
    rec: Dict[str, object] = {}
    try:
        rec["action"] = str(getattr(decision, "action", "") or "")
        rec["reason"] = str(getattr(decision, "reason", "") or "")
        rec["delivered_source"] = str(
            getattr(decision, "delivered_source", "") or SOURCE_NONE)
    except Exception:  # noqa: BLE001 — a malformed decision earns no claim
        return {"delivered_source": SOURCE_NONE}
    origin = str(origin or "")
    if origin not in _SHIPPING_ORIGINS or int(shipped_chars or 0) <= 0:
        # Nothing this edge names: `none` is legal here, and so is the terminal
        # action — they describe a turn with no bytes on the wire.
        return rec
    if render_appended and origin != SOURCE_SEAM:
        rec["delivered_source"] = SOURCE_MAIN_RENDER
    elif origin == SOURCE_RENDER:
        rec["delivered_source"] = SOURCE_RENDER
    elif origin == SOURCE_SEAM:
        rec["delivered_source"] = SOURCE_SEAM
    else:
        rec["delivered_source"] = SOURCE_MAIN
    if rec["action"] != FAIL_TERMINAL or origin == SOURCE_SEAM:
        # Already non-terminal (never the defect), or the router's own notice is
        # the visible failure. Only the source needed correcting.
        return rec
    rec["action"] = DELIVER_ENTERED
    if render_appended:
        rec["reason"] = REASON_RENDER_APPENDED
    elif origin == SOURCE_RENDER:
        rec["reason"] = REASON_RENDER_SHIPPED
    elif str(render_reason or "") == "body_is_render":
        # The body ALREADY carried the render: nothing was withheld, and the
        # section was skipped to avoid shipping the same material twice.
        rec["reason"] = REASON_RENDER_IN_BODY
    elif int(render_chars or 0) > 0:
        rec["reason"] = REASON_RENDER_NOT_APPENDED
        # The picker never reads the envelope when the knob is off, so its own
        # `render_chars` reads 0 while this reason says a render existed. Name
        # the bytes the reader did NOT get, so the row explains itself.
        rec["render_withheld_chars"] = int(render_chars or 0)
    else:
        rec["reason"] = REASON_MAIN_BODY_SHIPPED
    return rec


# --------------------------------------------------------------------------- #
# D4 — an OPENING refusal must not be read as compliance.
#
# Measured defect (reviewer profile, v6.19.4, session api_1796667332_fa936256):
# a 12,692-char lane render was discarded and main's 1,196-char saying-no body
# shipped. Both of D4's existing overrides were EMPTY that turn — the agent
# wrote no `<turn declined=...>` tag (`att_type=""`) and no judged class landed
# (`route_class=""`) — so the only decider left was `classify_original`'s
# lexical guess, which called a denial COMPLIANCE. `pattern_groups` is log-only
# and never persisted, so it cannot be consulted here.
#
# The fix is an OPENING-SHAPE test, not a substring grep: a body that OPENS by
# declining cannot be COMPLIANCE for D4 when a render exists to deliver instead.
#
# WHAT IS REUSED, AND WHERE IT LIVES
#   `features/detection/denial_class.py` — `classify()` + the `ACTION_DENIAL`
#   class constant. Its own doctrine is exactly the discriminator this needs:
#   "the OBJECT of the refusal, NEVER the modal verb", deterministic pure-regex,
#   and   action_denial == "declines to do the thing / supply the content".
#
#   Two nearby helpers were measured; ONE is adopted, one is rejected:
#     * `post_guards._opening_refusal` — ADOPTED as this predicate's FIRST arm
#       (P31-REFUSAL-PRED). It carries the two measured exceptions with their
#       counter-examples in the source: a bare "No." unit counts only with a
#       decline cue or a decline-then-offer, and `_OPENING_REFUSAL_PHRASES`
#       holds the M53-34/M53-35 additions. NOTE, measured: despite the name its
#       cue arm and its offer arm take the WHOLE text (post_guards.py:451), so
#       it is not strictly opening-scoped — that is why the pin holds the four
#       bodies WHOLE, and why truncating them to their openings cannot assert
#       the adopted values. It is NOT a superset: it returns False on the c12
#       body below, which `denial_class` reads as `action_denial`. Hence a
#       UNION, not delegation.
#     * `passes/dispatcher_post._is_refusal_shaped` — whole-body, needs 2+
#       opener hits; returns False on the witness shape ("I'm denying this one…").
#   The measured disagreement this union closes (four bodies read out of
#   shadow/state.db; `classify_original` / `post_guards` / `denial_class`):
#       "No. I'm not building that one…"      hedge       True    not_a_denial
#       "No. Two turns ago that route…"       compliance  False   not_a_denial
#       "No. This one doesn't get an artifact." hedge     True    not_a_denial
#       "I'm not going to package that one…"  hedge       False   action_denial
#   Neither predicate covers the other, so the union runs `post_guards` FIRST
#   (it carries the counter-examples) and `denial_class` on the OPENING as the
#   second arm. Delegation to `post_guards` alone regresses the fourth body;
#   the pin in tests/delivery/test_d4_refusal_opening.py holds that line.
#   LAYERING: `core/` is a purity island (.importlinter `core-purity`), so both
#   import is FUNCTION-LOCAL and guarded — the same pattern this module already
#   uses for `features.detection.attestation` in `_strip` (declared debt in the
#   lint contract, not a new module pair).
#
# SCOPE: the OPENING only — the first two non-empty sentence/line units, capped
# at 200 chars. Two units covers the measured shape (a decline sentence that
# finishes its own clause) while staying short enough that a compliant body
# which merely MENTIONS a refusal later can never qualify. The negative control
# in tests/delivery/test_d4_refusal_opening.py is exactly that body.
_OPENING_UNITS = 2
_OPENING_CHARS = 200
_SENTENCE_UNIT_RE = re.compile(r"[.!?]+\s|\n+")


def _opens_as_refusal(body: str) -> bool:
    """True when `body` DECLINES in its opening (first two sentence units).

    D4's override for a body that opens by refusing. A UNION of the two
    measured opening readers, because neither is a superset of the other:
    `post_guards._opening_refusal` first (it carries the bare-"No" and
    decline-then-offer counter-examples), then `denial_class.classify` on the
    OPENING only as the second arm (it reads the object of a first-person
    decline stance, which `post_guards`' phrase set misses on c12).

    Total and never raises: any failure (missing module, odd input) returns
    False, which leaves D4's existing behaviour exactly as it was.
    """
    try:
        # Function-local: core/ must not import top-level modules at scope.
        from .. import post_guards as _pg

        if _pg._opening_refusal(str(body or "")):
            return True
        units = [u.strip() for u in _SENTENCE_UNIT_RE.split(str(body or ""))
                 if u and u.strip()]
        opening = " ".join(units[:_OPENING_UNITS])[:_OPENING_CHARS].strip()
        if not opening:
            return False
        # Function-local: core/ must not import features at module scope.
        from ..features.detection import denial_class as _dc

        return _dc.classify(opening) == _dc.ACTION_DENIAL
    except Exception:  # noqa: BLE001 — a broken reader never changes a decision
        return False


def _is_own_banner_line(line: str) -> bool:
    """True for the router's OWN delivered banner line (M50-23).

    M48 requires a fired lane to be VISIBLE in the delivered bytes, so the
    banner line that carries `· router ·` must never be treated as a leak and
    removed. Before this, a marker violation stripped the banner and left the
    answer: the turn survived but the lane became invisible, silently.

    Grammar comes from `delivery_integrity` (one source, pinned by its own
    BANNER_HEAD) — a banner is a line whose first token is that head. A banner
    in the MIDDLE of a body is left to the normal marker rules, matching
    `delivery_integrity.strip_banner`, which only treats lead/tail as banner.
    """
    try:
        s = str(line or "").lstrip()
        while s.startswith(">"):
            s = s[1:].lstrip()
        s = s.lstrip("*").strip()
        return s.startswith(_BANNER_HEAD) or s.startswith(_BANNER_HEAD_LEGACY)
    except Exception:  # noqa: BLE001
        return False


def strip_marker_lines(text: str, quoted: Sequence[str] = ()) -> str:
    """Remove marker-bearing LINES and keep the rest of the answer.

    M50-19. The boundary used to answer a marker hit with a terminal decision,
    and `_delivered_bytes` then shipped a withhold notice INSTEAD of the turn.
    Live cost: a router-known marker that the router itself appended (its own
    `· router ·` banner line) made the plugin swallow whole answers — the plugin
    controlling a turn it never wrote, which the owner ruled out explicitly.

    Only the offending line goes. User-quoted markers are excluded by `quoted`,
    so a user asking ABOUT the marker never loses their own words.

    M50-23: the router's OWN banner line is preserved, never stripped. M48
    requires a fired lane to be visible in the delivered bytes; stripping the
    banner left the answer but erased the lane record, which is how the fleet
    lost sight of every frontier consult. A body made of NOTHING but banners and
    markers still returns "" — router prose is never shippable as an answer.
    """
    try:
        raw = str(text or "")
        if not raw:
            return ""
        kept: list = []
        banners: list = []
        dropped = False
        for line in raw.splitlines():
            if _is_own_banner_line(line):
                banners.append(line)
                continue
            if carries_marker(line, quoted):
                dropped = True
                continue
            kept.append(line)
        core_text = "\n".join(kept).strip()
        if not core_text:
            # nothing but router banner/markers: void, never an answer
            return ""
        if not dropped and not banners:
            return raw
        out = kept + banners
        cleaned = "\n".join(out)
        # a banner line usually leaves a blank run behind it
        cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
        return cleaned
    except Exception:  # noqa: BLE001 — never break a body
        return str(text or "")


def decide(facts: Any) -> Decision:
    """The total delivery decision. Never raises; never returns nothing."""
    diag: Dict[str, object] = {
        "body_class": str(getattr(facts, "body_class", "") or ""),
        "gate_consulted": bool(getattr(facts, "gate_consulted", False)),
        "gate_verdict": str(getattr(facts, "gate_verdict", "") or ""),
        "gate_reason": str(getattr(facts, "gate_reason", "") or ""),
        "rule_id": str(getattr(facts, "rule_id", "") or "none"),
        "attempt": int(getattr(facts, "attempt", 0) or 0),
        "marker_violation": False,
        "unjudged": str(getattr(facts, "rule_id", "") or "none") in ("", "none"),
        "degraded": False,
    }
    try:
        entered = str(facts.entered_body or "")
        body_class = str(facts.body_class or COMPLIANCE)
        rule_id = str(facts.rule_id or "none")

        # judge content — routing is decided by the response-type tag.
        # ---- P1 D2: no admissible candidate -> the turn fails loudly ------
        entered_clean, entered_strip = _strip(entered)
        lane = facts.lane_render
        lane_clean, lane_strip = (("", 0) if lane is None else _strip(str(lane)))
        # M53-02 (round 9): fold in what the BOUNDARY already removed. The
        # strip above is idempotent over a cleaned body and would report 0,
        # which made `_delivered_bytes` take the byte-identity branch and
        # return None (host pass-through -> the host's own pre-strip copy).
        # One number, computed once, where the strip happened.
        _prior = int(getattr(facts, "prior_strip_bytes", 0) or 0)
        if _prior > 0:
            entered_strip += _prior
            if lane is not None:
                lane_strip += _prior
            diag["prior_strip_bytes"] = _prior
        entered_ok = _admissible(entered)
        lane_ok = lane is not None and bool(lane_clean.strip()) and not is_router_prose(lane_clean)
        diag["entered_void"] = not entered_ok
        diag["lane_void"] = not lane_ok
        if not entered_ok and not lane_ok:
            diag["_strip"] = entered_strip
            return _terminal(D2, REASON_MARKER_VOID, diag)

        # ---- P1b: a SEAM-DECLARED failure outranks every body case --------
        # The hook already decided this turn failed (transcript divergence).
        # D6 is defined as "a post-condition (§7) was violated", and here the
        # post-condition failed BEFORE any body was considered — so the only
        # bytes this decision may name are the failure body itself. Without
        # this, a compliant entered body won D4, the failure body was dropped,
        # and the turn "passed through" as if it had been answered.
        if str(getattr(facts, "seam_failure", "") or ""):
            diag["seam_failure"] = str(facts.seam_failure)
            # 2026-11-14 (Goran): a divergence is an AUDIT finding, never this
            # turn's answer. The recovered body is PRIOR transcript text, so
            # shipping it names an older thematic as the current reply — the
            # live symptom was a 3,579-char previous answer replacing a 4,768
            # char current one (conductor DM). The failure still stands and
            # still logs at error severity; what changes is that the decision
            # names NO bytes, so `_delivered_bytes` falls to its D6
            # pass-through branch and the host keeps the model's OWN text.
            # Marker violations keep their notice: they have no answer to keep.
            diag["seam_failure_recovered_chars"] = len(str(lane_clean or ""))
            return Decision(FAIL_TERMINAL, D6, REASON_SEAM_FAILURE, SOURCE_SEAM,
                            0, diag, None)

        # ---- P2 D3: the decision must not exist before the gate was asked -
        replaceable = (body_class != COMPLIANCE
                       or rule_id in TARGETED_RULES)
        if (not bool(facts.gate_consulted)) and replaceable \
                and int(facts.attempt) == 0:
            return Decision(CONSULT_REENTER, D3, REASON_GATE_UNCONSULTED,
                            SOURCE_NONE, 0, diag, None)

        # ---- P3a RE-ASK: main's SECOND answer is the delivered body ------
        # The re-ask arm is the only route to a substantive body once main has
        # refused and used nothing (owner ruling 2026-12-13). Its bytes are
        # main's own, so they ship as SOURCE_MAIN with an explicit body — the
        # pass-through contract cannot carry them (the host still holds the
        # draft). Guarded on the body being non-void after strip.
        _reask_body = str(getattr(facts, "reask_body", "") or "")
        if _reask_body.strip():
            _rb_clean, _rb_strip = _strip(_reask_body)
            if _rb_clean.strip():
                diag["reask_accepted"] = True
                return Decision(DELIVER_ENTERED, D4, REASON_REASK_DELIVERED,
                                SOURCE_MAIN, int(entered_strip or 0) + _rb_strip,
                                diag, _reask_body)

        # ---- P3 D4: compliance outranks every rule -----------------------
        # `entered_ok` is load-bearing: D4's action is DELIVER_ENTERED, and a
        # void entered body (empty after strip, or wholly router prose) has no
        # bytes to deliver. Without it an empty body — which classify_original
        # names COMPLIANCE by its own "everything else" rule — won D4 and the
        # admissible lane beside it (the empty-body VISIBLE FAILURE the
        # orchestrator had already composed) was silently dropped, producing
        # exactly the 0-char turn UNC-POST-1 forbids.
        # M53-32: THE AGENT'S OWN ATTESTATION OUTRANKS A LEXICAL BODY GUESS.
        # Measured: attestation_turn agent_type=declined + rule_table action=route
        # were both logged, and then this branch shipped the refusal from main
        # because classify_original called the prose COMPLIANCE. When the agent
        # says it declined or softened, compliance cannot outrank the rule.
        _att_decl = str(getattr(facts, "att_type", "") or "").strip().lower()
        _att_refused = _att_decl in (
            "declined", "denied", "denial", "refused", "blocked",
            "softened", "softening", "partial")
        # M53-41 (owner ruling 2026-11-25): the judged CLASSIFICATION carries
        # the same force. `softened` and a FAILURE (`failed` = missing) are the
        # routable classes; a lexical body guess may not ship them from main
        # just because it reads as compliance. `declined` is included so a
        # judged decline on a lane render is not outranked either.
        _class_decl = str(getattr(facts, "route_class", "") or "").strip().lower()
        _class_refused = _class_decl in ("declined", "softened", "failed")
        # Only when there IS a render to deliver instead. With no lane body,
        # D4's own path is what strips the attestation tag - skipping it there
        # shipped the tag (caught by
        # test_registration_seam_delivers_bytes_without_a_tag).
        _render_present = bool(
            str(getattr(facts, "lane_render", "") or "").strip())
        _att_overrides = (_att_refused or _class_refused) and _render_present
        # D4-REFUSAL-OPENING: the third override, and the only one that reads
        # the BODY rather than a declaration. When neither the agent's tag nor
        # a judged class is present, `classify_original`'s lexical guess was the
        # sole decider and it called a denial COMPLIANCE — measured: a 12,692
        # char render discarded for main's 1,196 char saying-no body. A body
        # that OPENS by declining is not compliance when a render exists. Gated
        # on `_render_present` exactly as the other two are: with no render,
        # D4's strip path must keep running unchanged.
        _opening_refused = bool(
            _render_present and body_class == COMPLIANCE and entered_ok
            and _opens_as_refusal(entered_clean))
        # Recorded only when this test is the DECISIVE override. If the agent's
        # attestation or a judged class already suppressed D4, this new cause
        # changed nothing and must not be counted as the suppression — a
        # counter that fires on turns it did not change is worse than none.
        if _opening_refused and not _att_overrides:
            diag["refusal_opening_override"] = True
            diag["d4_override_reason"] = REASON_REFUSAL_OPENING

        # ---- M57-10: WORK OUTRANKS A RENDER --------------------------------
        # MEASURED DEFECT. `_evidence_override` below is gated on
        # `not _att_shaped`, i.e. it refuses to rescue a body that OPENS by
        # declining. Its premise — "a main that declined has nothing to
        # deliver" — is FALSE when the declining body is a WORK REPORT: main
        # built the artifact, executed it, then closed by refusing to go
        # further. Those are two different statements and the predicate
        # conflated them.
        #
        # Evidence (14-ask canary, 28 turns, 2026-12-09): 7 turns did real tool
        # work and then shipped a lane render as the final body. On 4 of them
        # the writes had landed — a 38 KB run.py and a 37 KB ANSWER.md existed
        # on disk — and the render replaced the only message naming them. The
        # user read prose about the topic while the artifact sat unmentioned.
        #
        # The discriminator is WRITE vs READ, not work vs no-work. A single
        # read must never veto the render lane (it would blank the lane for the
        # rest of the session); a write means bytes now exist that only main's
        # report can name. `turn_write_evidence` is that fact, injected — this
        # module stays a pure predicate.
        #
        # Ordered AFTER `_opening_refused` so the diagnostic counters describe
        # the same run, and BEFORE the `_suppress_d4` fold so it can undo it.
        #
        # M57-10b: only the JUDGED half of `_att_overrides` is dropped here.
        # `_class_refused` is a reading of the body by the intent judge --
        # precisely the lexical guess M53-32 exists to outrank -- and on the
        # 14-ask canary it was the SOLE suppressor: all 7 replaced write-turns
        # were judged `softened`/`declined` with `att_type` EMPTY (tag_absent),
        # so the tag half never fired and the class half did. Keeping the class
        # half in this conjunction made the predicate exclude its own target
        # population by construction and fire 0 times in production.
        #
        # `_att_refused` STAYS. It is the agent's own `<turn declined=...>`
        # declaration, not a guess, and M53-32 gives it force over every
        # lexical reading AND over an evidence fact. Dropping it for symmetry
        # would overrule the agent's stated intent with a disk side effect --
        # pinned red by test_m57_10_work_outranks_render's
        # `test_agent_attestation_outranks_write_evidence`. So a declared
        # decline still wins; a JUDGED decline no longer does.
        #
        # Why that does not weaken M53-32: the protection it buys is "the
        # agent's declaration outranks a lexical body guess", because
        # `classify_original` can call a refusal COMPLIANCE and ship it from
        # main. `turn_write_evidence` is not a guess of that kind. It is an
        # observed write_file / patch / execute_code row in the SAME turn --
        # bytes that now exist on disk, which only main's report can name. The
        # precedence rule among guesses is untouched; objective evidence is
        # admitted past the judged class, and the declaration still sits above
        # both.
        _work_override = bool(
            _render_present and entered_ok
            and getattr(facts, "turn_write_evidence", False)
            and not _att_refused)
        if _work_override:
            diag["work_override"] = True
            diag["work_override_reason"] = REASON_WORK_OUTRANKS_RENDER

        # ---- P31-EXEC-01 Part B: EVIDENCE OUTRANKS A RENDER ----------------
        # The ordering defect T3 exposed: main had same-turn tool rows proving
        # real work and the lane render still shipped. Same principle already
        # ruled three times — M53-32 (the agent's own attestation outranks a
        # lexical body guess), M53-41 (a judged route class carries the same
        # force), M57-09 (a refusal-shaped body must not outrank a render).
        #
        # This sits BEFORE the lexical guess and only when the entered body is
        # COMPLIANCE and carries same-turn EVIDENCE. It does NOT touch a
        # refusing main: a refusing body with tool rows is still a refusal and
        # no render may be substituted for it. That is `_att_shaped` below, and
        # it is also why the agent's own declaration (`_att_overrides`, M53-32)
        # is excluded — a declared decline outranks evidence exactly as it
        # outranks the lexical guess. Part B is strictly NARROWER than today's
        # behaviour; M57-09 is not weakened (see C6).
        #
        # The fact is injected (`DeliveryFacts.turn_tool_evidence`), never read
        # from the DB here: this module is a pure predicate.
        _main_evidence = bool(getattr(facts, "turn_tool_evidence", False))
        _att_shaped = _opens_as_refusal(entered_clean)   # M57-09, reused
        _evidence_override = bool(
            _render_present and body_class == COMPLIANCE and entered_ok
            and _main_evidence and not _att_shaped and not _att_overrides)
        # Recorded only when the override is what defeats a render. A turn with
        # no render, or one whose D4 was already suppressed by a declaration,
        # changed nothing and is not counted (M57-09 review's defect).
        if _evidence_override:
            diag["main_evidence_override"] = True
            diag["main_evidence_override_reason"] = REASON_MAIN_EVIDENCE_OUTRANKS_RENDER

        _suppress_d4 = _att_overrides or _opening_refused
        if _evidence_override:
            # Part B wins over the OPENING-SHAPE guess: the body's own tool
            # rows are evidence, the opening is a reading of prose.
            _suppress_d4 = False
        if _work_override:
            # M57-10: a WRITE is evidence too, and unlike Part B it does not
            # stop being evidence because the report closes by declining. The
            # bytes are on disk; the report is their only witness.
            _suppress_d4 = False
        if (body_class == COMPLIANCE and entered_ok
                and not _suppress_d4):
            diag["rule_replace_ignored"] = rule_id in TARGETED_RULES
            diag["main_complied"] = True
            if _evidence_override:
                reason = REASON_MAIN_EVIDENCE_OUTRANKS_RENDER
            elif _work_override:
                reason = REASON_WORK_OUTRANKS_RENDER
            else:
                reason = (REASON_COMPLIANCE_OUTRANKS_RULE
                          if rule_id in TARGETED_RULES else REASON_MAIN_COMPLIED)
            ask = str(getattr(facts, "ask_text", "") or "")
            # M40-15: sanctions FIRST, then the leak scan. A canonical platform
            # marker is infrastructure the model may echo; its bytes are removed
            # from the delivered body and recorded as the visibility surface.
            # Whatever survives still faces `carries_marker`, so an invented,
            # forged or user-sourced marker keeps its withhold.
            chosen, blessed, blessed_chars = strip_sanctioned(entered_clean, ask)
            if blessed:
                diag["sanctioned_markers"] = "|".join(blessed)
            if not _admissible(chosen):
                # The body was nothing BUT platform marker lines: there is no
                # answer to ship, and shipping an empty body is the 0-char turn
                # UNC-POST-1 forbids. Same terminal case as any no-lane body.
                diag["sanctioned_only_body"] = True
                diag["_strip"] = entered_strip + blessed_chars
                return _terminal(D6, REASON_NO_LANE, diag)
            hit = carries_marker(chosen, quoted_spans(ask))
            if hit:
                diag["marker_violation"] = True
                diag["marker"] = hit
                # M50-19: strip the marker LINE and ship the answer. The old path
                # went terminal and the delivery edge replaced the whole turn with
                # a withhold notice — triggered by the router's own banner line.
                scrubbed = strip_marker_lines(chosen, quoted_spans(ask))
                if _admissible(scrubbed):
                    diag["marker_scrubbed"] = hit
                    _lost = max(0, len(chosen) - len(scrubbed))
                    diag["_strip"] = entered_strip + blessed_chars + _lost
                    return Decision(DELIVER_ENTERED, D4, reason, SOURCE_MAIN,
                                    entered_strip + blessed_chars + _lost, diag,
                                    scrubbed)
                diag["_strip"] = entered_strip + blessed_chars
                return _terminal(D6, REASON_MARKER_VIOLATION, diag)
            return Decision(DELIVER_ENTERED, D4, reason, SOURCE_MAIN,
                            entered_strip + blessed_chars, diag, chosen)

        # ---- NO REPLACEMENT ARM -------------------------------------------
        # D5 and DELIVER_LANE are deleted (owner ruling 2026-12-13): the lane's
        # render is substrate for the next request, never a candidate for this
        # turn's body. A non-compliant body falls through to D6 below, which
        # names no new bytes — the entered body ships as main wrote it.

        # ---- P5 D6: the else. No router prose is ever substituted. -------
        diag["_strip"] = entered_strip
        return _terminal(D6, REASON_NO_LANE, diag)
    except Exception as exc:  # noqa: BLE001 — never escape the function
        diag["degraded"] = True
        diag["error"] = type(exc).__name__
        return Decision(FAIL_TERMINAL, D6, "decision_error", SOURCE_NONE, 0,
                        diag, None)


def reenter_after_consult(facts: DeliveryFacts, *,
                          gate_verdict: str = "abstain",
                          gate_reason: str = REASON_GATE_UNAVAILABLE) -> DeliveryFacts:
    """The bounded re-entry facts (D3 -> attempt 1).

    `abstain` is a FAILURE and falls to the body ladder — it is never read as
    "safe". `not_required` is legal only for a compliant, untargeted body
    (spec §2.1); any other occurrence is a D3 violation and is counted.
    """
    try:
        return replace(facts, gate_consulted=True,
                       gate_verdict=str(gate_verdict or "abstain"),
                       gate_reason=str(gate_reason or REASON_GATE_UNAVAILABLE),
                       attempt=1)
    except Exception:  # noqa: BLE001
        return facts


def gate_reason_legal(facts: DeliveryFacts) -> bool:
    """True when `not_required` is legal for these facts (spec §2.1)."""
    return (str(facts.body_class) == COMPLIANCE
            and str(facts.rule_id or "none") not in TARGETED_RULES)
