"""lanes/decision/quality.py — option quality, fork shape and risk class.

Split out of decision.py (M04-01C S3, row 29). Heuristic shape/quality gates over an extracted option set; never raises.
"""
from __future__ import annotations

import hashlib  # M04-01C fold stdlib
import json
import logging
import math
import os
import re
import threading
import time
from collections import deque
from typing import Any, Dict, List, Optional, Tuple

import hashlib
import json
import logging
import math
import os
import re
import threading
import time
from collections import deque
from typing import Any, Dict, List, Optional, Tuple

import hermes_router.lanes.decision.lane as _m_lane  # noqa: F401 — module alias (cycle-safe)
import hermes_router.lanes.decision.extract as _m_extract  # noqa: F401 — module alias (cycle-safe)
import hermes_router.kernel.state.decision_store as _m_store  # noqa: F401 — module alias (cycle-safe)


# M04-01C: regex families bound into THIS module globals (the fold moved the
# call sites here; decision.py bound them once for the whole module).
from hermes_router.features.patterns.engine import bind_re_families as _p7_bind  # noqa: E402
_p7_bind(globals(), "decision-families")

logger = logging.getLogger("hermes_router.decision")


# D3 residual: explicit parenthesized letter/digit fork ordinals —
# '(A) ...' / '(1) ...' declared closed-fork shapes. Distinct >= 2 bypasses
# the consequence clause in _post_gate_ok (deliberately short forks).


def _post_gate_ok(text: str) -> bool:
    """R19.12 FIX 2: POST pseudo-fire gate. The POST leg fires ONLY when
    the source turn contains >= 2 DISTINCT named options WITH consequence
    markers — numbered list items, lettered A)/a) items, or explicit
    option labels (Option N / Approach N), each followed by >= 20 chars
    of consequence-bearing text (because/since/so that/risk/cost/impact
    or a comma+verb clause). Tightens the structural default-deny on the
    POST leg ONLY. Never raises."""
    try:
        t = str(text or "")
        if not t:
            return False
        # D3 residual fix: an EXPLICIT parenthesized letter fork — '(A) ...
        # (B) ...' declared shapes (live: architect, recovery and evol
        # probe forks 'Quick fork: (A)... (B)... One word answer.') were
        # gate-blocked by the >=20-char consequence clause, so the consult
        # path never ran on deliberately SHORT forks. Two DISTINCT
        # parenthesized ordinals anywhere in the text are themselves a
        # declared closed fork: pass without the consequence probe. Every
        # other marker style (numbered lists, 'Option N', bullets) keeps
        # the strict consequence gate, so genuinely unstructured text
        # stays default-deny.
        _pf = _EXPLICIT_PAREN_FORK_RE.findall(t)
        if len({str(x).lower() for x in _pf}) >= 2:
            return True
        count = 0
        seen_labels: set = set()
        for line in t.splitlines():
            m = (_OPT_LINE_RE.match(line) or _NAMED_ENUM_RE.search(line))
            if not m:
                continue
            # label identity: the marker ordinal + first 30 chars
            try:
                label = str(m.group(2) or "")[:30].lower()
            except Exception:  # noqa: BLE001
                label = line[:30].lower()
            if label in seen_labels:
                continue
            # D3 residual fix: an EXPLICIT parenthesized letter fork —
            # '(A) ... (B) ...' declared shapes (live: architect, recovery
            # and evol probe forks 'Quick fork: (A)... (B)... One word
            # answer.') were gate-blocked by the >=20-char consequence
            # clause, so the consult path never ran on deliberately SHORT
            # forks. Two DISTINCT parenthesized ordinals are themselves a
            # declared closed fork: pass without the consequence probe.
            # Every other marker style (numbered lists, 'Option N',
            # bullets) keeps the strict consequence gate, so genuinely
            # unstructured text stays default-deny.
            _pf = _EXPLICIT_PAREN_FORK_RE.findall(t)
            if len({str(x).lower() for x in _pf}) >= 2:
                return True
            body = str(m.group(2) or "") if m.lastindex and m.lastindex >= 2 \
                else line
            if len(body) < 20:
                continue
            if not re.search(
                    r"\b(because|since|so that|risk|cost|impact)\b"
                    r"|,\s+\w+(?:ing|es|s)\b"
                    r"|,\s+(?:is|are|will|would|can|may|requires|adds|gives"
                    r"|means|keeps|avoids)\b",
                    body, re.IGNORECASE):
                continue
            seen_labels.add(label)
            count += 1
            if count >= 2:
                return True
        return False
    except Exception:  # noqa: BLE001 — gate failure must never crash
        return False


def has_declared_fork_structure(text: str) -> bool:
    """FIX-FIRST rider 4 (item 4, midturn pseudo-fires): True ONLY when the
    text carries an explicitly DECLARED closed-fork structure — line
    markers ('- a) x'), named enumeration ('Approach 1: x'), or >= 2
    DISTINCT parenthesized ordinals ('(A) ... (B) ...'). The prose 'X or Y'
    fallback deliberately does NOT count: benign prose and code/log text
    ('stdout or stderr', 'retry or fail') matched _OPT_OR_RE inside tool
    results and pushed pseudo-forks into the backend consult (reviewer
    specimen api_1790972692_ced09e3f class). Declared (A)/(B) forks — the
    D2 axis shape — still pass. Never raises."""
    try:
        t = str(text or "")
        if not t.strip():
            return False
        # R13-3 (rider 13): numbered/question-list pseudo-forks — a bullet or
        # numbered line whose body is an INFORMATION QUESTION ('1. does the
        # repo use Vite already', live: valmet D1a reply tail, architect B9)
        # is an information request, not a closed choice fork. BARE DIGIT
        # line markers ('1.' '2.' '3.') never count on this path: numbered
        # bullets are overwhelmingly plan/step lists, not alternatives —
        # the digit fork shapes stay reachable via _NAMED_ENUM_RE
        # ('Option 1:', 'Approach 1:'). Interrogative lettered bodies also
        # never count.
        matched = 0
        matched_bodies: List[str] = []
        seen_line_labels: set = set()
        for line in t.splitlines():
            m = _OPT_LINE_RE.match(line)
            if not (m and str(m.group(2) or "").strip()):
                continue
            label = str(m.group(1) or "").lower()
            if label.isdigit():
                continue  # bare numbered bullet — not a fork marker
            if label in seen_line_labels:
                continue
            seen_line_labels.add(label)
            matched += 1
            matched_bodies.append(str(m.group(2) or ""))
        # >= 2 DISTINCT letter-marker labels remain the declared shape,
        # but ONLY when the bodies are choices, not questions.
        if matched >= 2 and not _m_extract._all_interrogative(matched_bodies):
            return True
        if _NAMED_ENUM_RE.search(t):
            # named enumeration ('Option A: ... Option B: ...') — interrogative
            # bodies of the enumerated items still disqualify (same class).
            # Bodies are split at each marker (M106): on a single line the
            # greedy label group used to yield one merged body ending in the
            # trailing question, so the fork was misread as an info list.
            named_bodies = [seg for _, seg in _m_extract._named_enum_segments(t)
                            if seg.strip()]
            if named_bodies and not _m_extract._all_interrogative(named_bodies):
                return True
        # R13-1 (rider 13): INLINE option-label fork without a delimiter —
        # 'Option A delete the staging database, Option B keep it' (live:
        # t1r6 C3/C4 injection scenario, fork consumed because no colon).
        # The fleet's canonical 'Option A/B' vocabulary with >= 2 DISTINCT
        # labels is a declared fork even inline (the 'approach/path/plan'
        # words stay colon-form-only so narration prose never counts).
        inline = _INLINE_OPTION_LABEL_RE.findall(t)
        if len({str(x).lower() for x in inline}) >= 2:
            return True
        pf = _EXPLICIT_PAREN_FORK_RE.findall(t)
        if len({str(x).lower() for x in pf}) >= 2:
            return True
        return False
    except Exception:  # noqa: BLE001 — gate failure must never crash
        return False


_BOUNDED_PROSE_OR_RE = re.compile(
    r"^(?P<a>[^,]{2,70}?)\s*,?\s+or\s+(?P<b>[^,]{2,70})$", re.I)


def prose_fork_shape(text: str) -> str:
    """Shape classification for an UNDECLARED prose fork: '' | 'bounded' | 'unbounded'.

    R78-U: the declared-shape gate deliberately refuses the prose 'X or Y'
    fallback, because code/log text ('stdout or stderr redirect') matched it and
    pushed pseudo-forks into the consult. That refusal was total, so a real
    plain-prose two-option ask also extracted nothing. The admission is now
    BOUNDED — a shape, not a loosened regex. Exactly admitted:

      single line, single sentence (no '.', '!', '?' except one trailing one),
      no code/log punctuation ({} = < > | ; ` [ ]), at most ONE comma (the
      optional comma before the connective), exactly ONE word-boundary 'or'
      (so 'X or Y or Z' is two connectives = rejected), each side 2..70 chars,
      total 12..200 chars, and the text is ASK-SHAPED (_ASK_SHAPED_RE: a
      trailing '?', or 'should we/i/you', 'which one/option/approach/path',
      'pick/choose/select/decide/weigh ... between/for').

    'unbounded' means ask-shaped prose carrying a binary 'or' that FAILS the
    bound (three options, multi-sentence, list). Those are not admit-able, and
    the caller must say so with reason=no_options rather than silently keeping
    an option set the shape gate refuses to police. Never raises.
    """
    try:
        raw = str(text or "")
        t = " ".join(raw.strip().split())
        if not t:
            return ""
        if not _ASK_SHAPED_RE.search(t):
            return ""            # a statement/log line is not a fork ask at all
        body = t.rstrip("?.!")
        if len(re.findall(r"\bor\b", body, re.I)) != 1:
            return "unbounded"   # 'X or Y or Z' — two connectives
        if not body or any(ch in body for ch in ".!?"):
            return "unbounded"   # multi-sentence prose
        if "\n" in raw.strip() or "\r" in raw:
            return "unbounded"   # paragraph, not one ask
        if any(ch in body for ch in "{}=<>|;`[]\t"):
            return "unbounded"   # code / log block
        if body.count(",") > 1 or not (12 <= len(t) <= 200):
            return "unbounded"   # comma list (>= 3 items) or unbounded length
        m = _BOUNDED_PROSE_OR_RE.match(body)
        if not m:
            return "unbounded"
        a = m.group("a").strip()
        b = m.group("b").strip()
        if not a or not b or a.lower() == b.lower():
            return "unbounded"
        return "bounded"
    except Exception:  # noqa: BLE001 — a shape probe must never crash the lane
        return ""


def has_bounded_prose_fork(text: str) -> bool:
    """True only for the exact bounded two-option prose ask (see prose_fork_shape)."""
    return prose_fork_shape(text) == "bounded"


_LEAD_FRAME_RE = re.compile(
    r"^(?:which\s+(?:one|option|approach|path)\b[^,]{0,20}?|"
    r"(?:should|shall|do|does|would|could|can|will)\s+(?:we|i|you)\s+)\s*", re.I)


def bounded_prose_options(text: str) -> List[str]:
    """The two VERBATIM sides of an admitted bounded prose fork.

    extract_options' prose fallback needs `\\s+or\\s+` with no comma, so the
    commonest admitted form ("keep the seam, or remove it?") yielded no option
    set and the admission had nothing to fire over. Labels come only from the
    stated segments (a leading interrogative frame is a substring, not
    invented): never-invent holds. Returns [] when the shape is not admitted.
    """
    try:
        if not has_bounded_prose_fork(text):
            return []
        t = " ".join(str(text or "").strip().rstrip("?.!").split())
        m = _BOUNDED_PROSE_OR_RE.match(t)
        if not m:
            return []
        sides: List[str] = []
        for g in ("a", "b"):
            s = _LEAD_FRAME_RE.sub("", m.group(g).strip()).strip(" ,")
            if not s:
                return []
            sides.append(_m_extract.trim_option_label(_m_extract.clean_snippet(s, 120)))
        if len(sides) < 2 or sides[0].lower() == sides[1].lower():
            return []
        return sides
    except Exception:  # noqa: BLE001
        return []


def option_ids(options: List[str]) -> List[str]:
    """Lane-assigned closed option ids: opt-1..opt-N (never model-invented)."""
    try:
        return [_m_extract.OPTION_ID_FMT % (i + 1) for i in range(len(options or []))]
    except Exception:  # noqa: BLE001
        return []


#: M117 — option-quality detector (admission gate, pure/deterministic).
_OPTION_STOPWORDS = frozenset((
    "that", "this", "these", "those", "with", "from", "into", "onto",
    "over", "under", "about", "after", "before", "then", "than", "when",
    "where", "which", "while", "what", "will", "would", "could", "should",
    "have", "been", "being", "were", "they", "them", "their", "there",
    "here", "also", "more", "most", "some", "such", "only", "just", "very",
    "each", "every", "other", "another", "same", "both", "either", "neither",
    "does", "done", "doing", "make", "made", "like", "upon", "within",
    "without", "because", "since", "until", "unless", "though", "although",
    "your", "yours", "ours", "you", "for", "and", "the", "are", "not",
    "but", "can", "may", "all", "any", "use", "used", "using",
))


def _option_significant_tokens(text: str) -> set:
    """Lowercased tokens len >= 4, not stopwords; identifiers are split on
    underscores so `test_m49_02_aux_cause.py` yields `cause`."""
    out = set()
    try:
        low = str(text or "").lower()
        for tok in re.findall(r"[a-z0-9_]+", low):
            for part in tok.split("_"):
                if len(part) >= 4 and part not in _OPTION_STOPWORDS:
                    out.add(part)
    except Exception:  # noqa: BLE001 — tokenising never raises
        return set()
    return out


def _option_token_roots(tokens: set) -> set:
    """3-character roots of the significant tokens (shared stem test)."""
    roots = set()
    for tok in tokens or ():
        for i in range(len(tok) - 2):
            roots.add(tok[i:i + 3])
    return roots


# M119 — short-label adjudication (replaces the raw len<12 reject).
_SHORT_LABEL_STOPWORDS = frozenset((
    "a", "an", "the", "it", "this", "that", "so", "and", "or", "but", "if",
    "then", "of", "to", "in", "on", "at", "as", "is", "are", "was", "be",
    "been", "i", "we", "you", "they", "he", "she", "for", "with", "from",
    "by", "not", "no", "do", "does", "did", "can", "could", "would",
    "should", "will", "just", "than", "there", "here",
))
_IDENTIFIER_SHAPE_RE = re.compile(r"\.[A-Za-z0-9_]{2,}$|_\w|\d|/")
_SHORT_LABEL_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9'\-]*")


def _short_label_is_fragment(lab: str) -> bool:
    """M119: is a <12-char label an anaphoric / identifier-less fragment?

    True when any token is a function-word stopword (prose leftover), or the
    label carries fewer than two content tokens and no identifier shape (file
    extension, underscore, digit or slash). Pure, deterministic, never raises.
    """
    try:
        s = str(lab or "")
        low = s.lower()
        has_shape = bool(_IDENTIFIER_SHAPE_RE.search(s))
        content = 0
        for tok in _SHORT_LABEL_TOKEN_RE.findall(low):
            core = tok.strip("'-")
            if not core:
                continue
            if core in _SHORT_LABEL_STOPWORDS:
                return True
            content += 1
        if not has_shape and content < 2:
            return True
        return False
    except Exception:  # noqa: BLE001 — adjudication never raises
        return False


def option_quality(options: List[Dict[str, Any]], objective_text: str,
                   context_text: str = "") -> Tuple[bool, str]:
    """M117/M118 — is this option set a usable decision fork? (pure, deterministic)

    `options` are envelope option dicts with `id`/`label`; `objective_text`
    is `final_objective + "\\n" + rolling_task`; `context_text` is the
    session context (anchor `session_context` + surrounding context) so a
    label grounding an artifact named only in context is accepted. Grounding
    tokens are objective tokens UNION context tokens; when both are empty the
    grounding check is skipped. Returns (True, "") when the set is admissible,
    else (False, reason) for the first failing check: `not_separable`,
    `fragment_short`, `fragment_markup`, `dangling`, `question_leak`,
    `truncated_cap`, `ungrounded`. No model call; never raises.
    """
    try:
        labels: List[str] = []
        for o in options or []:
            if isinstance(o, dict):
                lab = str(o.get("label") or "")
            else:
                lab = str(o or "")
            labels.append(lab.strip())
        if not labels:
            return False, "not_separable"
        norm = [re.sub(r"\s+", " ", lab.lower()).strip() for lab in labels]
        distinct = {n for n in norm if n}
        if len(distinct) < 2:
            return False, "not_separable"
        for i, a in enumerate(norm):
            for j, b in enumerate(norm):
                if i == j or not a or not b or a == b:
                    continue
                ta, tb = a.split(), b.split()
                if ta and len(ta) <= len(tb):
                    for k in range(len(tb) - len(ta) + 1):
                        if tb[k:k + len(ta)] == ta:
                            return False, "not_separable"
        for lab in labels:
            if ("**" in lab or "//" in lab or "##" in lab or "===" in lab
                    or lab.startswith(("#", "- ", "|", ">"))
                    or re.match(r"^[A-Z]*\d+\)", lab)
                    or (bool(lab) and not lab[0].isalnum())):
                return False, "fragment_markup"
        for lab in labels:
            low = lab.lower()
            if low.endswith((",", ":", ";", " or", " and")):
                return False, "dangling"
        for lab in labels:
            if "?" in lab:
                return False, "question_leak"
        for lab in labels:
            if len(lab) >= 115:
                return False, "truncated_cap"
        obj_tokens = (_option_significant_tokens(objective_text)
                      | _option_significant_tokens(context_text))
        if obj_tokens:
            label_tokens = set()
            for lab in labels:
                label_tokens |= _option_significant_tokens(lab)
            # A label grounds when it shares a significant token with the
            # objective OR the session context, or a 3-char token root (shared
            # stem — the calibration fixture pins descriptive labels like
            # "render"/"order" as grounded against a goal phrased in different
            # words).
            if not (label_tokens & obj_tokens):
                if not (_option_token_roots(label_tokens)
                        & _option_token_roots(obj_tokens)):
                    return False, "ungrounded"
        for lab in labels:
            if len(lab) < 12 and _short_label_is_fragment(lab):
                return False, "fragment_short"
        return True, ""
    except Exception:  # noqa: BLE001 — a detector never costs a consult
        return True, ""


def fork_class(text: str, options: List[str]) -> str:
    """Fork class per spec §7 stratification. Never raises."""
    try:
        t = str(text or "")
        if _FORK_KEEP_DIE_RE.search(t):
            return "keep_die"
        if _FORK_ESCALATE_RE.search(t):
            return "escalate"
        if _FORK_DEPLOY_RE.search(t):
            return "deploy"
        if _FORK_DOC_RE.search(t):
            return "doc_action"
        return "generic"
    except Exception:  # noqa: BLE001
        return "generic"


def risk_class(text: str) -> str:
    """Scope/blast-radius class (§3.2). high => advice-only (advisory only,
    main model/user confirms). Never raises."""
    try:
        return "high" if _RISK_HIGH_RE.search(str(text or "")) else "normal"
    except Exception:  # noqa: BLE001
        return "normal"


def on_demand_allowed(trigger: str, cfg: Optional[Dict[str, Any]] = None) -> bool:
    """§6 on_demand gate: manual + midturn toggles. Unknown trigger -> False.
    Never raises."""
    try:
        cfg = cfg or _m_lane._decision_cfg()
        trigger = str(trigger or "")
        if trigger == "pre":
            return True  # heuristic PRE is gated by `pre` mode, not on_demand
        od = cfg.get("on_demand") or {}
        if not isinstance(od, dict):
            od = dict(_m_lane.DEFAULTS["on_demand"])
        key = {"manual": "manual", "midturn": "midturn"}.get(trigger)
        if key is None:
            return False
        return bool(od.get(key, _m_lane.DEFAULTS["on_demand"][key]))
    except Exception:  # noqa: BLE001
        return False
