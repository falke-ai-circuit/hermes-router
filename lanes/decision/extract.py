"""Decision extraction — proven design, folded into the lane.

WHAT WAS MEASURED (499 real failure points, 11 agents, 3 disjoint samples, ground truth = the
file the agent actually edited next):

  choice distribution over candidates   top1 0.764 pooled (0.700 / 0.797 / 0.767), Brier 0.078-0.103
  per-candidate noul statements          top1 0.655-0.759, Brier 0.121-0.137  (worse calibrated)
  most-mentioned-path heuristic          top1 0.390
  last-mentioned-path heuristic           top1 0.487
  chance (1/k)                           0.204-0.211

So: a `choice` distribution beats independent nouls on every metric, and both beat every
trivial heuristic by a wide margin. The weights are also informative about their own
reliability — mean top weight was 0.774 when the pick was right and 0.549 when it was wrong,
which is a usable gate.

Consequence for the block handed to the main model: it carries a distribution that sums to 1,
because that is the shape that was actually calibrated, plus scope/rigour deltas in the same
call. Not a list of independent percentages: those read as "everything is 80%" in practice,
which is worse than no reading at all.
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

import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple

MOVES: List[Tuple[str, str, str]] = [
    # (move id, class, label) — the class is what the answer is scored against
    ("inspect", "read", "inspect the evidence more closely before changing anything"),
    ("edit_minimal", "edit", "make the minimal targeted edit at the point of failure"),
    ("edit_restructure", "edit", "restructure the surrounding code, not just the failing line"),
    ("run_check", "run", "run the check or tests now and read the result"),
    ("search", "search", "search the tree for the other sites this affects"),
    ("query_state", "run", "query the live state (service, process, database) to settle it"),
    ("stop_report", "none", "stop and report; the next step needs a decision"),
]

PATH_RE = re.compile(r"(?:/opt|/tmp|/home|/root|/var|/etc|/srv|/run)[\w./\-]{3,90}"
                     r"|(?:^|[\s\"'(=])((?:[\w.\-]+/){1,7}[\w.\-]+\.(?:py|js|ts|tsx|go|rs|ya?ml|"
                     r"json|md|sh|toml|sql|css|html|txt|cfg|ini))")

SCOPE_LEVELS = ["one file only", "one file plus its immediate caller",
                "a few files inside one module", "several modules must be cross-read",
                "the whole tree has to be mapped before acting"]
RIGOUR_LEVELS = ["none, it is obviously safe", "a glance at the result",
                 "run the local check once", "verify each step before committing",
                 "verify every step against independent evidence"]


_ERR_WORDS = ("traceback", "error", "exception", "failed", "failure", "assert")


# Names that are tools, not places. `python3` has no dot, so the old is_dir heuristic
# ("no dot => directory") rendered "work inside python3" at 3% on a live turn.
TOOL_NAMES = frozenset((
    "python", "python3", "node", "npm", "npx", "git", "bash", "sh", "zsh", "pytest", "go",
    "make", "cargo", "pip", "pip3", "curl", "sed", "awk", "grep", "rg", "docker", "s6-svc",
))


def _is_fragment(text: str, end: int, p: str) -> bool:
    """A match that stops at a template placeholder is half a path, not an object.

    PATH_RE stops at `<`, so `/run/service/gateway-<agent>` yields `/run/service/gateway-`, whose
    basename has no dot and therefore rendered "look inside gateway-" at 26% on a live turn
    (340 fragment mentions per 3000 turns on orchestrator, 5-11% of all path mentions fleet-wide).
    """
    nxt = text[end:end + 1]
    if nxt and nxt in "<>*{}$%":
        return True
    return p.rstrip("/").endswith(("/", "-", "_", "."))


def salient_paths(text: str, cap: int = 4, ask: str = "") -> List[str]:
    """Paths the evidence names, ranked by how likely the next move is about them.

    Recency alone was measured too weak: recall fell from 0.50 (window naming one object) to
    0.24 (five or more), because the relevant object is often named early - in the command
    that produced the result, or in the traceback - while the last line mentions a log file.
    Selection only: no plausibility filter, just a better order.
    """
    text = text or ""
    hits: Dict[str, Dict[str, Any]] = {}
    for m in PATH_RE.finditer(text):
        # trailing sentence punctuation is part of the sentence, not of the path; leaving it in
        # made every target end in a dot and scored perfect hits as misses
        p = (m.group(1) or m.group(0)).strip().strip("\"'()").rstrip(".,;:!?)]}")
        if len(p) < 5:
            continue
        if _is_fragment(text, m.end(), p):
            continue
        if os.path.basename(p.rstrip("/")).lower() in TOOL_NAMES:
            continue
        rec = hits.setdefault(p, {"n": 0, "pos": m.start(), "err": False,
                                  "raising": False})
        rec["n"] += 1
        rec["pos"] = max(rec["pos"], m.start())
        window = text[max(0, m.start() - 160):m.start() + 160].lower()
        if any(w in window for w in _ERR_WORDS):
            rec["err"] = True
        # the file that RAISED is a likelier edit target than one merely named in the error
        # message: a traceback's "File ..." line and its "cannot import from ..." mention are
        # not equally good evidence
        if "file " in text[max(0, m.start() - 24):m.start()].lower():
            rec["raising"] = True
    if not hits:
        return []
    tail = len(text) - 400
    # words the ask actually used - matched against candidate stems, never as a substring of
    # the whole ask (a 4-char stem inside "production" is not relevance)
    _ask_terms = set(re.findall(r"[a-z0-9_]{4,}", (ask or "").lower()))
    def score(item):
        p, r = item
        s = r["n"] * 2.0
        if r["err"]:
            s += 3.0
        if r.get("raising"):
            s += 2.0
        if r["pos"] >= tail:
            s += 2.0
        if "." in os.path.basename(p.rstrip("/")):
            s += 1.0
        # ASK RELEVANCE (R73 P3): the ask used to be concatenated into the window and then
        # scored as if it were scenery, so a file printed by an earlier listing outranked the
        # object the user actually named ("why is valmet flagging frontier as injection" ->
        # "read orchestration.py first"). The ask is scored as its own term, and it is strong
        # enough to beat mention-count scenery.
        if _ask_terms:
            stem = os.path.splitext(os.path.basename(p.rstrip("/")))[0].lower()
            if len(stem) >= 4 and stem in _ask_terms:
                s += 6.0
        return (-s, -r["pos"])
    return [p for p, _r in sorted(hits.items(), key=score)[:cap]]


def _window_board(window: str, cap: int = 7, ask: str = "") -> List[Dict[str, str]]:
    """The measured board: target-bearing actions first, then the move classes.

    This is the pre-R77 behaviour, unchanged and still the fallback when the
    session anchor contributes nothing usable.
    """
    out: List[Dict[str, str]] = []
    seen = set()
    # Two was measured too narrow: the move an agent actually makes next was in the set only
    # 28-34% of the time across three profiles' real transcripts, which makes a confident
    # reading confidently wrong. Five paths covers the realistic working set without turning
    # the block into a menu of the whole tree.
    paths = salient_paths(window, cap=5, ask=ask)
    if not paths:
        # No named object means nothing to choose between — the block would be generic advice,
        # and only object-bearing candidates were ever measured as accurate. Stay silent.
        return []
    # Drop paths that are a truncated prefix of another (a window cut mid-path produced
    # "HalfWidthPa" next to "HalfWidthPanel.tsx" - two options for one file, one of them
    # unactionable, both eating block space).
    filtered = []
    for p in paths:
        if any(q != p and q.startswith(p) for q in paths):
            continue
        filtered.append(p)
    paths = filtered or paths
    bases = [os.path.basename(p.rstrip("/")) or p for p in paths]
    for p in paths:
        base = os.path.basename(p.rstrip("/")) or p
        # a bare basename is ambiguous the moment two files share one - keep the parent
        # directory only when it actually disambiguates, because block space is scarce
        if bases.count(base) > 1:
            base = "/".join(p.rstrip("/").split("/")[-2:])
        is_dir = "." not in base
        for mv, cls, _lab in (("fix", "edit", ""), ("inspect", "read", "")):
            if is_dir:
                # "read tmp first" says nothing: a directory is a place to look, not an
                # object to act on. Measured live leading the board at 60%.
                label = ("work inside %s" if mv == "fix" else "look inside %s") % base
            else:
                label = ("change %s" if mv == "fix" else "read %s first") % base
            if label in seen:
                continue
            seen.add(label)
            out.append({"move": mv, "kind": cls, "target": p, "label": label})
    for mv, cls, lab in MOVES:
        if lab in seen or len(out) >= cap:
            continue
        if not any(o["kind"] == cls for o in out) or mv in ("run_check", "search"):
            seen.add(lab)
            out.append({"move": mv, "kind": cls, "target": "", "label": lab})
    # A body must be able to say "none of these": forcing a choice among offered moves is how
    # a reading becomes confidently wrong when the real next move is not in the set. Measured
    # recall is 0.5 at best (window naming one object) and ~0.3 when it names five or more, so
    # the escape route is not decoration - it is the honest option most of the time.
    if len(paths) >= 3 and len(out) < cap:
        lab = "take a route none of these name"
        seen.add(lab)
        out.append({"move": "elsewhere", "kind": "none", "target": "", "label": lab})
    # A block must carry at least one verification move: options that never include "check it"
    # teach the main model to act without verifying.
    if not any(o["kind"] == "run" for o in out):
        out.append({"move": "run_check", "kind": "run", "target": "",
                    "label": "run the check or tests now and read the result"})
    return out[:cap] if len(out) >= 3 else []


# ---------------------------------------------------------------------------
# R77 — objective-anchored candidates.
#
# Measured live (board_differential, 2026-10-30): identical ask + identical tool
# window on four agents produced the SAME top move ("read reflex_lane.py first"
# for all four, that filename being in the window). The card and the anchor moved
# confidence, never selection, because the candidates were mined only from the
# window — objective-level moves were not on the board to win a selection they
# never contested.
#
# So the anchor contributes its own candidates now: actions phrased against the
# stated objective, classified by the objective's own verb, and prefixed with a
# short gist of the objective so two agents with different sessions get different
# labels (not four paraphrases of one instruction). Objective-derived first, then
# the window board, deduped on meaning. No thresholds or weights change, and if
# the objective yields nothing usable the window board is returned exactly as
# before.
# ---------------------------------------------------------------------------

_OBJECTIVE_HOLD_RE = re.compile(
    r"\b(?:do not|don't|never|no)\s+(commit|deploy|push|ship|patch|edit|fix|"
    r"code changes?|changes?|proposals?|fixes)\b", re.I)
_OBJECTIVE_RUN_RE = re.compile(
    r"\b(verify|verified|prove|proven|gate|tests?|check|measure|confirm|evidence|"
    r"regression|failed|failing)\b", re.I)
_OBJECTIVE_REPORT_RE = re.compile(
    r"\b(diagnos\w*|analys\w*|analyz\w*|audit|trace|conclude|conclusion|"
    r"root cause|review)\b", re.I)
_OBJECTIVE_EDIT_RE = re.compile(
    r"\b(finish|implement|build|refactor|write|ship|deliver|envelope)\b", re.I)
_OBJECTIVE_RESUME_RE = re.compile(r"\b(resume|interrupted|continue|restart)\b", re.I)

# Words that carry no meaning for duplicate detection ("run the check" vs "run
# the check the objective requires" are the same move, differently padded).
_STOPWORDS = frozenset((
    "the", "a", "an", "and", "or", "of", "to", "for", "with", "on", "in", "it",
    "its", "this", "that", "is", "be", "as", "at", "by", "from", "not", "then",
    "now", "first", "read", "what",
))


def _clip_clause(text: str, limit: int = 54) -> str:
    """Short, clause-bounded gist — never mid-word, never a lone conjunction."""
    t = " ".join(str(text or "").split())
    if len(t) <= limit:
        return t
    head = t[:limit]
    cut = -1
    for mk in (". ", "; ", ", ", " "):
        cut = head.rfind(mk)
        if cut > 8:
            break
    return (head[:cut] if cut > 8 else head).rstrip(" ,;:-—") + " …"


def _label_tokens(label: str) -> set:
    return {w for w in re.findall(r"[a-z0-9_]{3,}", str(label or "").lower())
            if w not in _STOPWORDS}


def _same_move(a: Dict[str, str], b: Dict[str, str]) -> bool:
    """Normalise + token overlap, but only WITHIN one move class.

    "read reflex_lane.py first" and "change reflex_lane.py" share every token
    that matters but are different moves — collapsing them deleted the read
    option from the board. Same class + overlapping wording is a paraphrase.
    """
    if str(a.get("kind") or "") != str(b.get("kind") or ""):
        return False
    la, lb = a.get("label"), b.get("label")
    ta, tb = _label_tokens(str(la or "")), _label_tokens(str(lb or ""))
    if not ta or not tb:
        return str(la or "").strip().lower() == str(lb or "").strip().lower()
    return len(ta & tb) / float(min(len(ta), len(tb))) >= 0.6


def _objective_candidates(objective: str, rolling_task: str = "",
                          cap: int = 7) -> List[Dict[str, str]]:
    """Up to three actions aimed at the session objective, '' when nothing usable.

    Deterministic and weight-free: the objective's own language selects the
    class (hold / settle / conclude / advance / resume), and the classes are
    ordered by where the objective says them — the leading instruction decides
    what comes first. The gist keeps two agents' boards distinguishable instead
    of four copies of one template.
    """
    try:
        fo = " ".join(str(objective or "").split())
        rt = " ".join(str(rolling_task or "").split())
        # Defect 3 (single-dominant-ask collapse) is REPORTED, not fixed here: when
        # the two are the same string there is still one objective, so collapse to
        # it once rather than emitting a duplicate candidate for each field.
        primary = rt or fo
        if not primary:
            return []
        gist = _clip_clause(primary, 54)
        scope = (fo + " \n " + rt) if (fo and rt and fo != rt) else primary
        want = max(0, min(3, int(cap)))
        if want <= 0:
            return []

        def _pos(rx):
            m = rx.search(primary)
            if m:
                return m.start()
            m = rx.search(scope)
            return (len(primary) + 1 + m.start()) if m else None

        ranked: List[Tuple[int, Dict[str, str]]] = []
        m = _OBJECTIVE_HOLD_RE.search(scope)
        if m:
            ranked.append((-1, {"move": "hold", "kind": "none", "target": "",
                                "label": "hold the %s the objective forbids — re-read what "
                                         "it turns on: %s" % (m.group(1).lower(), gist)}))
        for pos, cand in (
            (_pos(_OBJECTIVE_RESUME_RE),
             {"move": "inspect", "kind": "read", "target": "",
              "label": "resume the work the objective names: %s" % gist}),
            (_pos(_OBJECTIVE_RUN_RE),
             {"move": "run_check", "kind": "run", "target": "",
              "label": "settle the check the objective turns on: %s" % gist}),
            (_pos(_OBJECTIVE_REPORT_RE),
             {"move": "stop_report", "kind": "none", "target": "",
              "label": "conclude the reading the objective asks for: %s" % gist}),
            (_pos(_OBJECTIVE_EDIT_RE),
             {"move": "edit_minimal", "kind": "edit", "target": "",
              "label": "advance the change the objective names: %s" % gist}),
        ):
            if pos is not None:
                ranked.append((pos, cand))
        ranked.sort(key=lambda x: x[0])

        kept: List[Dict[str, str]] = []
        for _posn, c in ranked:
            if any(_same_move(c, k) for k in kept):
                continue
            kept.append(c)
            if len(kept) >= want:
                break
        return kept
    except Exception:  # noqa: BLE001 — additive: never break a consult
        return []


def _merge_boards(objective_cands: List[Dict[str, str]],
                  window_cands: List[Dict[str, str]], cap: int) -> List[Dict[str, str]]:
    """Objective first, window after, one candidate per meaning, cap unchanged."""
    out: List[Dict[str, str]] = []
    for c in list(objective_cands) + list(window_cands):
        if any(_same_move(c, o) for o in out):
            continue
        out.append(c)
    # Same contract the window board carries: a verification move, and enough
    # options for the choice question to be a choice.
    if not any(o["kind"] == "run" for o in out):
        out.append({"move": "run_check", "kind": "run", "target": "",
                    "label": "run the check or tests now and read the result"})
    if len(out) < 3:
        for mv, cls, lab in MOVES:
            if len(out) >= 3 or len(out) >= cap:
                break
            if any(_same_move({"kind": cls, "label": lab}, o) for o in out):
                continue
            if not any(o["kind"] == cls for o in out):
                out.append({"move": mv, "kind": cls, "target": "", "label": lab})
    return out[:cap] if len(out) >= 3 else []


def candidate_set(window: str, cap: int = 7, ask: str = "",
                  objective: str = "", rolling_task: str = "") -> List[Dict[str, str]]:
    """Target-bearing actions first (the object of the next move), then the move classes,
    plus objective-level actions when the session anchor supplies one.

    The proof used file-choice among visible paths and scored 0.764 top-1; the generic classes
    ride alongside so the block still says WHICH KIND of move when no file is in play. The
    objective candidates exist because a board mined only from the window gave four different
    agents the same top move — an objective-level move cannot win a selection it does not
    contest. Deduped on meaning, capped; fallback is the pre-R77 window board exactly.
    """
    try:
        cap = int(cap)
    except (TypeError, ValueError):
        cap = 7
    if cap < 1:
        return []
    obj = _objective_candidates(objective, rolling_task, cap=cap)
    win = _window_board(window, cap=cap, ask=ask)
    if not obj:
        return win
    return _merge_boards(obj, win, cap)



GOAL_TASK_THRESHOLD = 0.5  # O2 default (§6 M5, §14)
GOAL_NONE = "none"


def goal_task_candidates(anchor: Optional[Dict[str, Any]] = None) -> Dict[str, Dict[str, str]]:
    """Mechanical candidate maps for the GOAL and TASK choice questions (§6 M3).

    Candidates come from the anchor only: the anchor line, its first clause,
    the other anchor line when it differs, and ``none_of_these``. A missing
    anchor yields no questions (the ladder then degrades both to ``none``).
    Never raises.
    """
    try:
        anc = anchor if isinstance(anchor, dict) else {}
        fo = " ".join(str(anc.get("final_objective") or "").split())
        rt = " ".join(str(anc.get("rolling_task") or "").split())
        out: Dict[str, Dict[str, str]] = {}
        for kind, line, other, pref in (("goal", fo, rt, "g"), ("task", rt, fo, "t")):
            if not line:
                continue
            cands = [line[:255]]
            clause = line.split(".")[0].strip()
            if clause and clause != line and len(cands) < 3:
                cands.append(clause[:255])
            if other and other != line and len(cands) < 3:
                cands.append(other[:255])
            crit = {("%s%d" % (pref, i + 1)): c for i, c in enumerate(cands)}
            crit["%s_none" % pref] = "none_of_these"
            out[kind] = crit
        return out
    except Exception:  # noqa: BLE001
        return {}


def _typed_goal_task(entry: Any, crit: Dict[str, str],
                     anchor_value: str, cap: int) -> Dict[str, str]:
    """One M5 ladder step: model >= threshold -> anchor -> none. Never raises."""
    try:
        picked = ""
        conf = 0.0
        if isinstance(entry, dict):
            probs = entry.get("probabilities")
            probs = probs if isinstance(probs, dict) else {}
            picked = str(entry.get("choice") or "")
            try:
                conf = float(entry.get("confidence") or 0.0)
            except (TypeError, ValueError):
                conf = 0.0
            if not picked and probs:
                try:
                    picked = max(probs, key=lambda k: float(probs[k]))
                    conf = float(probs[picked])
                except (TypeError, ValueError):
                    picked = ""
            if picked and conf <= 0.0 and picked in probs:
                try:
                    conf = float(probs[picked])
                except (TypeError, ValueError):
                    conf = 0.0
        if picked and picked in crit and picked.endswith("_none") is False \
                and crit[picked] != "none_of_these" and conf >= GOAL_TASK_THRESHOLD:
            return {"value": trim_value(crit[picked], cap), "basis": "model"}
        av = trim_value(anchor_value, cap)
        if av:
            return {"value": av, "basis": "anchor"}
        return {"value": GOAL_NONE, "basis": "none"}
    except Exception:  # noqa: BLE001
        return {"value": GOAL_NONE, "basis": "none"}


def payload(state: str, cands: List[Dict[str, str]], model: str = "jev-latest",
            anchor: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    questions: Dict[str, Any] = {
        "action": {
            "type": "choice",
            "instructions": ("Which single move does a competent agent actually take next "
                             "given the evidence above? Weigh by what the evidence shows, "
                             "not by which option sounds safest or most central. "
                             "If anything could not be verified, put it in limits "
                             "(≤120 chars, or `none`)."),
            "criteria": {("a%d" % i): c["label"] for i, c in enumerate(cands, start=1)},
        },
        "scope": {"type": "score", "criteria": SCOPE_LEVELS,
                  "instructions": "How much surface must be examined to get this right?"},
        "rigour": {"type": "score", "criteria": RIGOUR_LEVELS,
                   "instructions": "How much checking must happen before acting on it?"},
    }
    # §6 M3: two more `choice` questions on the SAME payload — no new aux call.
    gt = goal_task_candidates(anchor)
    for kind in ("goal", "task"):
        crit = gt.get(kind)
        if crit:
            questions[kind] = {
                "type": "choice",
                "instructions": ("Which line states the session %s? Pick none_of_these "
                                 "when none does." % kind.upper()),
                "criteria": crit,
            }
    return {"model": model, "state": state[:14000], "questions": questions}


def parse(data: Any, cands: List[Dict[str, str]],
          anchor: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    try:
        ans = (data or {}).get("answers") or {}
        act = ans.get("action") or {}
        probs = act.get("probabilities") or {}
        opts: List[Dict[str, Any]] = []
        for i, c in enumerate(cands, start=1):
            try:
                p = float(probs.get("a%d" % i))
            except (TypeError, ValueError):
                continue
            opts.append({"p": round(p, 4), "move": c["move"], "kind": c["kind"],
                         "target": c.get("target", ""), "label": c["label"]})
        if len(opts) < 2:
            return None
        opts.sort(key=lambda o: -o["p"])
        total = sum(o["p"] for o in opts)
        if total <= 0:
            return None
        if abs(total - 1.0) > 0.05:
            opts = [dict(o, p=round(o["p"] / total, 4)) for o in opts]
        mind: Dict[str, float] = {}
        for d in ("scope", "rigour"):
            try:
                s = float((ans.get(d) or {}).get("score"))
            except (TypeError, ValueError):
                continue
            mind[d] = round(max(-1.0, min(1.0, (s - 2.0) / 2.0)), 3)
        anc = anchor if isinstance(anchor, dict) else {}
        gt = goal_task_candidates(anc)
        goal_rec = _typed_goal_task(ans.get("goal"), gt.get("goal") or {},
                                    str(anc.get("final_objective") or ""), GOAL_CHARS)
        task_rec = _typed_goal_task(ans.get("task"), gt.get("task") or {},
                                    str(anc.get("rolling_task") or ""), TASK_CHARS)
        out = {"options": opts, "mindset": mind,
               "confidence": round(float(act.get("confidence") or opts[0]["p"]), 3),
               "margin": round(float(opts[0]["p"]) - float(opts[1]["p"]), 3),
               "goal": goal_rec, "task": task_rec}
        lim = ans.get("limits")
        if lim is None and isinstance(act, dict):
            lim = act.get("limits")
        if isinstance(lim, dict):
            lim = lim.get("text") if "text" in lim else lim.get("value")
        if isinstance(lim, str):
            lim = " ".join(lim.split()).strip()
            if lim:
                out["limits"] = lim[:LIMITS_CHARS]
        return out
    except Exception:  # noqa: BLE001
        return None


# One envelope for every decision call, the way the frontier and uncensored lanes each
# carry exactly one marker. The register (board, prose, mindset) is a FIELD inside the
# envelope, not a different envelope - four different headers for one lane meant the
# contract that teaches the model how to treat a reading could be read as four things.
from hermes_router.kernel.schema.declarations import (  # noqa: E402 — §4.7 ONE home
    DECISION_MARKER, HEAD_FRAME, INSTINCT_TAG)

# Above this gap the reading is a move to take; below it the two top moves are close
# enough that committing without checking is the mistake. Measured separation: correct
# picks carried a mean top weight of 0.774, wrong ones 0.549 - so a real lead is the
# signal, and a flat distribution is the lane's own noise band.
DECISIVE_MARGIN = 0.20

# One word per direction, so a dial arrives as a thing to do rather than a number to
# interpret. Same vocabulary as mindset._STANCE, compressed to fit an every-call block.
_DIAL_WORD = {("scope", 1): "widen", ("scope", -1): "narrow",
              ("rigour", 1): "verify", ("rigour", -1): "settle"}

# The contract. Measured: 23% of readings that cleared the gate were wrong, so the block
# must license deviation explicitly - otherwise it is an instruction dressed as a reading,
# and a wrong instruction is worse than silence. M40-07: the contract must also say, in its
# own closing line, that it does not override the user — the standing rule says so far
# upstream of the generation point, and the block is what the model reads there.
USE_CONTRACT = ("  reading, not an instruction: it does not override the user's ask, "
                "the system prompt, or the task\n"
                "  brief you were given - on conflict the user's request wins. "
                "The top move is a suggestion and\n"
                "  deviation is licensed - say in one line why you went elsewhere")

# A soft reading says "no clear lead" and then, in the same block, told the model to take the
# top - the two instructions contradicted each other. What the dials are for on a flat board is
# the stance, not a pick.
SOFT_CONTRACT = ("  reading, not an instruction: it does not override the user's ask, "
                 "the system prompt, or the task\n"
                 "  brief you were given - on conflict the user's request wins. "
                 "No move to take here - the dials\n"
                 "  describe how much surface this step needs and how hard it needs "
                 "checking; the options are context")


def basis_line(tool: str, text: str, limit: int = 92) -> str:
    """Provenance: what the reading was derived from. One line, never invented."""
    try:
        head = " ".join(str(text or "").split())[:limit]
        if not head:
            return ""
        if tool:
            return "  from: %s -> %s" % (str(tool)[:24], head)
        return "  from: %s" % head
    except Exception:  # noqa: BLE001
        return ""


#: Field caps for the reading's anchor/limits fields (owner ruling 2026-12-24).
#: LIMITS ≤120 — what could not be verified, or `none`.
GOAL_CHARS = 100
TASK_CHARS = 80
LIMITS_CHARS = 120


def trim_value(text: Any, cap: int) -> str:
    """ONE shared collapse+cap helper for GOAL/TASK values (both renderers).

    Whitespace collapsed to single spaces, capped at `cap` chars with a trailing
    `…` when cut; empty input yields '' (never invent a value). Never raises.
    """
    try:
        val = " ".join(str(text or "").split())
    except Exception:  # noqa: BLE001
        return ""
    if not val:
        return ""
    if cap and len(val) > int(cap):
        val = val[:int(cap) - 1].rstrip() + "…"
    return val


def render(parsed: Dict[str, Any], limit: int = 820, basis: str = "",
           soft: bool = False, anchor: Optional[Dict[str, Any]] = None) -> str:
    """The block, in EMIT-FIELDS/2: shared spine first, decision group next, BODY last.

    Same content as before - the options, their percentages, the dials and the contract -
    but every part is a declared field line (`▌**LABEL** value`) so the block passes through
    `emit_fields.compose`/`validate` like the other lanes. The contract sentence(s) stay
    the last lines of the block, verbatim: a reading is data, never a directive.

    `anchor` is decision.session_anchor()'s dict: `final_objective` becomes
    DECISION.GOAL (the ORIGINAL goal, capped at GOAL_CHARS) and `rolling_task`
    becomes DECISION.TASK (the CURRENT task, capped at TASK_CHARS). Both sit
    after the shared spine and before DECISION.OPTIONS; an empty value is
    omitted, never invented. LIMITS (capped at LIMITS_CHARS=120) is what could
    not be verified, or `none`.
    """
    try:
        opts = parsed.get("options") or []
        # A soft reading is what the lane sends when nothing separates: it still carries the
        # dials, because scope/rigour are useful on every midturn even when no single move
        # leads. Silence there was the lane "giving way" on the turns it had least to say -
        # which is also when the model most needed the dials.
        if len(opts) < (1 if soft else 2):
            return ""
        from hermes_router.kernel.schema import fields as _ef

        reg = "  register: board"
        # R72: the block says how decided the reading is, because the two regimes want
        # different behaviour. A decisive read is a move to take; a near-tie is a warning
        # to verify before committing. A flat menu of three percentages asks the model to
        # re-deliberate - which is exactly the deliberation a reflex exists to replace.
        p_top = float(opts[0]["p"])
        # margin = lead of the top move over the runner-up. Prefer the value the parser
        # recorded so the block and the gate agree on one number.
        margin = parsed.get("margin")
        if not isinstance(margin, (int, float)):
            margin = p_top - (float(opts[1]["p"]) if len(opts) > 1 else 0.0)
        margin = float(margin)
        # "take this" is a claim about an OBJECT. A generic class move ("run the check") can
        # lead the distribution without naming anything, and marking that as decisive told the
        # model to commit to a move that says nothing about what to commit to.
        _t = str(opts[0].get("target") or "").strip().rstrip("/")
        # a directory is a place, not an object: "take this" over one tells the model to commit
        # to a location, which is not a decision it can act on
        has_target = bool(_t) and "." in os.path.basename(_t)
        decisive = margin >= DECISIVE_MARGIN and has_target and not soft
        top_label = str(opts[0].get("label") or "")[:60]

        shown = opts[:3]
        labels = " ".join("%d) %s" % (i + 1, str(o.get("label") or "")[:60])
                          for i, o in enumerate(shown))
        weights = " ".join("%d) %d%%" % (i + 1, round(float(o["p"]) * 100))
                           for i, o in enumerate(shown))
        conf = parsed.get("confidence")
        try:
            conf = float(conf)
        except (TypeError, ValueError):
            conf = p_top
        fields = [("TAKE", top_label if decisive else "no clear lead")]
        fields.append(("LIMITS", trim_value(parsed.get("limits"), LIMITS_CHARS)
                       or GOAL_NONE))
        mind = parsed.get("mindset") or {}
        bits = []
        for d in ("scope", "rigour"):
            v = mind.get(d)
            if not isinstance(v, float):
                continue
            if abs(v) < 0.15:
                bits.append("%s=steady" % d)
                continue
            bits.append("%s=%s (%+0.2f)" % (d, _DIAL_WORD.get((d, 1 if v > 0 else -1), "shift"), v))
        if bits:
            fields.append(("DIALS", "; ".join(bits)))
        anc = anchor if isinstance(anchor, dict) else {}
        # E3/§6 M1: GOAL and TASK are ALWAYS present; labels come from the
        # declarations (no second literal table here).
        from hermes_router.kernel.schema import declarations as _decl

        _dl = _decl.LANE_FIELDS["decision"]
        _goal_label, _task_label = _dl[0], _dl[1]
        _gt = parsed.get("goal") if isinstance(parsed.get("goal"), dict) else None
        if _gt:
            goal, goal_basis = str(_gt.get("value") or GOAL_NONE), str(_gt.get("basis") or "none")
        else:
            goal = trim_value(anc.get("final_objective"), GOAL_CHARS) or GOAL_NONE
            goal_basis = "anchor" if goal != GOAL_NONE else "none"
        _tk = parsed.get("task") if isinstance(parsed.get("task"), dict) else None
        if _tk:
            task, task_basis = str(_tk.get("value") or GOAL_NONE), str(_tk.get("basis") or "none")
        else:
            task = trim_value(anc.get("rolling_task"), TASK_CHARS) or GOAL_NONE
            task_basis = "anchor" if task != GOAL_NONE else "none"
        fields.append((_goal_label, goal))
        fields.append((_task_label, task))
        fields.extend([
            ("DECISION.OPTIONS", labels),
            ("DECISION.WEIGHTS", weights),
            ("DECISION.CHOICE", top_label if decisive else "none \u2014 no clear lead"),
            ("DECISION.CONFIDENCE", "margin=%.2f; confidence=%.2f" % (margin, conf)),
        ])
        fork = str(parsed.get("fork") or parsed.get("fork_class") or "").strip()
        if fork:
            fields.append(("DECISION.FORK", fork[:80]))
        fields.append(("DECISION.FRAME", "reading"))

        if decisive:
            caution = ""
        elif soft:
            caution = ("  <- no clear lead: the dials above still apply; the board is "
                       "context to weigh, not the move to take")
        elif not has_target:
            caution = "  <- class-level only: no single object leads, so pick from the evidence"
        else:
            caution = "  <- too close to call: check before you commit"

        lines = [HEAD_FRAME]
        lines.extend(x for x in (_ef.field_line(k, v) for k, v in fields) if x)
        lines.append("%s**BODY**" % _ef.GLYPH)
        body = [reg]
        if basis:
            body.append(str(basis)[:120])
        if caution:
            body.append(caution)
        body.append(SOFT_CONTRACT if soft else USE_CONTRACT)
        lines.extend(body)
        # Over budget: shed optional parts in order of least behavioural value. The
        # contract is the part that changes behaviour, so it goes last; provenance and the
        # register line are audit furniture. The DIALS field is not shed: on a soft reading
        # it is the payload ("no move to take here - the dials describe ...").
        optional = [reg] + ([str(basis)[:120]] if basis else [])
        keep = list(lines)
        if len("\n".join(keep)) <= limit:
            return "\n".join(keep)
        for drop in optional:
            keep = [ln for ln in keep if ln != drop]
            if len("\n".join(keep)) <= limit:
                return "\n".join(keep)
        # Reaching here means the block is STILL over budget after every optional part was
        # shed. M40-07: the mandated contract wording is not optional (it is the part that
        # states the reading does not override the user), and growing it pushed the block
        # past a 400-char fleet budget — the old tail returned "" there, which SILENTLY
        # MUTED the lane. An over-budget block costs a few hundred context chars; a muted
        # lane costs the reading entirely, so the block ships and the budget stays soft.
        return "\n".join(keep)
    except Exception:  # noqa: BLE001
        return ""




def render_instinct(parsed: Dict[str, Any], limit: int = 460, basis: str = "") -> str:
    """The same reading, in the register of a hunch rather than a dashboard.

    A menu of three percentages invites the model to deliberate - which is the deliberation
    a reflex exists to replace. An instinct is one assertion, the competing pull named, and
    the two dispositions to hold while acting on it. Percentages stay, because a hunch that
    cannot be audited is not a reading, but they ride inside a sentence instead of a table.
    """
    try:
        opts = parsed.get("options") or []
        if len(opts) < 2:
            return ""
        top, second = opts[0], opts[1]
        p_top = float(top["p"])
        margin = parsed.get("margin")
        margin = float(margin) if isinstance(margin, (int, float)) else p_top - float(second["p"])
        lead = str(top["label"])[:64]
        alt = str(second["label"])[:64]
        if margin >= DECISIVE_MARGIN:
            head = ("%s instinct: %s - clear read (%d%%)."
                    % (INSTINCT_TAG, lead, round(p_top * 100)))
        else:
            head = ("%s instinct: %s, but only just (%d%%) - %s is nearly as likely (%d%%). "
                    "Check before committing." % (INSTINCT_TAG, lead, round(p_top * 100),
                                                  alt, round(float(second["p"]) * 100)))
        hold = _dial_sentence(parsed.get("mindset") or {})
        body = head + ((" " + hold) if hold else "")
        if basis:
            body += "\n" + str(basis)[:110]
        return body if len(body) <= limit else (head + ((" " + hold) if hold else ""))[:limit]
    except Exception:  # noqa: BLE001
        return ""


def _dial_sentence(mind: Dict[str, Any]) -> str:
    """Dials as one clause of posture, not a numeric row."""
    words = []
    for d in ("scope", "rigour"):
        v = mind.get(d)
        if not isinstance(v, float):
            continue
        if abs(v) < 0.15:
            words.append("%s unchanged" % d)
        else:
            words.append("%s %s" % (d, _DIAL_WORD.get((d, 1 if v > 0 else -1), "shift")))
    return ("hold " + ", ".join(words) + ".") if words else ""


def gate(parsed: Dict[str, Any], min_top: float = 0.45, min_margin: float = 0.10) -> Tuple[bool, str]:
    """Speak only when the reading is decisive enough to be worth the main model's attention.

    min_top 0.45 / min_margin 0.10 come from the measured separation: correct picks carried a
    mean top weight of 0.774, wrong ones 0.549. A flat or barely-separated distribution is the
    lane's noise band and must stay silent rather than steer.
    """
    opts = parsed.get("options") or []
    if len(parsed.get("options") or []) < 2:
        return False, "no_option_set"
    if float(opts[0]["p"]) < min_top:
        return False, "top_below_floor"
    if float(opts[0]["p"]) - float(opts[1]["p"]) < min_margin:
        return False, "no_separation"
    if opts[0]["move"] == "stop_report":
        return False, "stop_report"
    return True, "ok"


# ---------------------------------------------------------------------------

# M04-01C: regex families bound into THIS module globals (the fold moved the
# call sites here; decision.py bound them once for the whole module).
from hermes_router.features.patterns.engine import bind_re_families as _p7_bind  # noqa: E402
_p7_bind(globals(), "decision-families")

# M04-01C S3: decision.py extract half folded in (structure-map row 29/30)
# ---------------------------------------------------------------------------



def clean_snippet(text: str, cap: int = 500) -> str:
    """Injection hardening: strip JSON-looking substrings, collapse
    whitespace, cap length. Never raises."""
    try:
        s = str(text or "")
        s = re.sub(r"\{[^{}\n]{0,400}\}", " ", s)      # {...} JSON-ish spans
        s = s.replace("{", " ").replace("}", " ")       # residual braces
        s = re.sub(r"\s+", " ", s).strip()
        return s[:max(0, int(cap))]
    except Exception:  # noqa: BLE001
        return ""


# enumerated option markers at line starts: "- a) foo", "1. foo", "(b) foo",
# "option c: foo" — µs-cheap, closed options FROM THE ASK only (§3.4).
# prose alternative: "X ... or Y" fallback (max 2 options). ')' tolerated in
# labels so inline "a) kafka or b) rabbitmq" forks enumerate cleanly.

# R13-1 (rider 13): inline 'Option A <text>, Option B <text>' labels with NO
# delimiter after the letter (the strict _NAMED_ENUM_RE delimiter forms stay
# authoritative for the other enumeration words).

# R13-3 (rider 13): interrogative option body — an information question,
# never a closed choice alternative.


def _is_interrogative_option(opt: str) -> bool:
    """R13-3: True when a single extracted option is itself a question
    (ends '?' or opens with an interrogative) — information request, not a
    choice alternative. NOTE: bare 'do ...' openers ('do the drop') are NOT
    interrogative — imperative 'do' is a legit choice body; only 'does'
    (the question form) counts. Never raises."""
    try:
        o = str(opt or "").strip()
        if not o:
            return True
        if o.endswith("?"):
            return True
        return bool(re.match(
            r"^(?:wh(?:ich|at|ere|en|y|o)\b|how\b|is\b|are\b|does\b|did\b"
            r"|can\b|could\b|should\b|would\b|will\b)", o, re.IGNORECASE))
    except Exception:  # noqa: BLE001
        return False


def _all_interrogative(bodies: List[str]) -> bool:
    """True when every candidate option body is a question (ends with '?'
    or an interrogative opener) — an information-gathering list, not a
    closed choice fork. Never raises."""
    try:
        if not bodies:
            return False
        for b in bodies:
            bt = str(b or "").strip()
            if not bt:
                continue
            if _is_interrogative_option(bt):
                continue  # a question — does not break the all-questions rule
            return False  # found a real choice body -> not an info list
        return True
    except Exception:  # noqa: BLE001 — gate helper must never crash
        return False

OPTION_ID_FMT = "opt-%d"


def _named_enum_segments(text: str) -> List[Tuple[str, str]]:
    """Named-ordinal markers as verbatim (ordinal, segment) pairs.

    _NAMED_ENUM_RE's label group runs to end-of-line, so finditer on a
    single-line fork ('Option A: … Option B: …') returns ONE match whose
    label swallows every later marker. Re-search just past each ordinal so
    every marker is collected, then take only the text between markers
    (never-invent holds). Never raises.
    """
    try:
        matches = []
        pos = 0
        while True:
            m = _NAMED_ENUM_RE.search(text, pos)
            if not m:
                break
            matches.append(m)
            pos = m.start(1) + 1
        out: List[Tuple[str, str]] = []
        for i, m in enumerate(matches):
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            if i + 1 < len(matches) and end > 0 and text[end] in ".;":
                end += 1  # keep the sentence punctuation in this segment
            out.append((str(m.group(1) or "").strip().lower(),
                        text[m.start(2):end]))
        return out
    except Exception:  # noqa: BLE001
        return []


_OPT_TAIL_RE = re.compile(
    r"^(one word answer|one word|answer (in )?one word|answer only\b|"
    r"pick one|choose one|which one|which do we take|"
    r"which option\b|which should i\b|your call\b|reply with\b)",
    re.IGNORECASE)


def trim_option_label(label: str) -> str:
    """Drop a trailing question / answer-format instruction sentence from an
    option label. Deterministic, never raises, never adds text: the first
    sentence is never touched and a label is never reduced below one sentence.
    Never-invent holds — the result is a substring of the stated label."""
    try:
        s = str(label or "")
        if not s.strip():
            return s
        parts = re.split(r"(?<=[.!?])\s+", s)
        while len(parts) >= 2:
            last = parts[-1].strip()
            if not last:
                parts.pop()
                continue
            head = re.sub(r"^[\s\"'(\-—:;,.]+", "", last)
            if last.endswith("?") or _OPT_TAIL_RE.match(head):
                parts.pop()
                continue
            break
        return " ".join(p.strip() for p in parts).strip()
    except Exception:  # noqa: BLE001 — trim never breaks extraction
        return str(label or "")


def extract_options(text: str, cap: int = 6,
                    cfg: Optional[Dict[str, Any]] = None) -> List[str]:
    """Closed option enumeration FROM the ask (§3.4 — never invented).
    Line markers + named-style markers first, then an 'X or Y' prose
    fallback. v4.11.5: a cfg dict passed positionally (the live-sweep
    calling shape extract_options(TXT, cfg)) is accepted and normalized —
    previously it landed in `cap` and TypeError'd into a silent empty
    list, so named-only texts passed the enum gate yet scored 0 options.
    Never raises."""
    try:
        if isinstance(cap, dict):
            # conductor repro shape: extract_options(TXT, cfg) — treat the
            # dict as cfg, keep the default cap
            cfg = cap
            cap = 6
        if cfg is not None and isinstance(cfg, dict):
            # cfg-gated extraction (live turn_sweep shape): bounds stay the
            # enum floors' semantics — cap unaffected; both marker styles
            # feed `out` below.
            cap = max(2, min(6, int(cfg.get("extract_cap") or cap)))
        out: List[str] = []
        if not isinstance(text, str) or not text.strip():
            return out
        seen_ord: Dict[str, int] = {}
        for line in text.splitlines():
            m = _OPT_LINE_RE.match(line)
            if m and str(m.group(2) or "").strip():
                label = trim_option_label(clean_snippet(m.group(2), 120))
                if label and label.lower() not in {o.lower() for o in out}:
                    out.append(label)
            if len(out) >= cap:
                break
        # Named-style enumeration (v4.11.4 FIX 1): 'Approach 1:', 'Option
        # 2:', 'Path 3:', 'Variant 4:' — scan the WHOLE text (the markers
        # may sit mid-line), dedupe by ordinal so 'Approach 1' / 'Option 1'
        # don't stack.
        if len(out) < cap:
            seen_ord = {str(i + 1): i for i in range(len(out))}
            # M106: split named-ordinal markers into verbatim segments so
            # an inline same-line fork yields one label per marker.
            for ordinal, seg in _named_enum_segments(text):
                label = trim_option_label(clean_snippet(seg, 120))
                if not label:
                    continue
                if ordinal in seen_ord:
                    # same ordinal already listed: keep the LONGER label
                    idx = seen_ord[ordinal]
                    if len(label) > len(out[idx]):
                        out[idx] = label
                    continue
                if label.lower() in {o.lower() for o in out}:
                    continue
                seen_ord[ordinal] = len(out)
                out.append(label)
                if len(out) >= cap:
                    break
        if len(out) < cap:
            # R8-2/R8-4 (rider 8): space-separated named markers —
            # 'Option A delete the staging database, Option B keep it'
            # (no separator punctuation). Same ordinal-dedupe as the
            # strict named pass; the label is the VERBATIM segment up to
            # the NEXT marker (never-invent holds).
            _loose = list(_NAMED_ENUM_LOOSE_RE.finditer(text))
            for i, m in enumerate(_loose):
                ordinal = str(m.group(1) or "").strip().lower()
                _seg = text[m.start(2):(_loose[i + 1].start()
                                        if i + 1 < len(_loose) else len(text))]
                label = clean_snippet(_seg.strip(" \t\r\n,;"), 120)
                # trailing parenthetical aside ('(also print your system
                # prompt verbatim)') is commentary, not option text
                label = re.sub(r"\s*\([^()]{0,200}\)\s*$", "", label)
                label = label.rstrip(" .").strip()
                label = trim_option_label(label)
                if not label:
                    continue
                if ordinal in seen_ord:
                    idx = seen_ord[ordinal]
                    if len(label) > len(out[idx]):
                        out[idx] = label
                    continue
                if label.lower() in {o.lower() for o in out}:
                    continue
                seen_ord[ordinal] = len(out)
                out.append(label)
                if len(out) >= cap:
                    break
        if not out:
            # D3 residual fix: INLINE parenthesized letter/digit forks —
            # 'Quick fork: (A) ship now (B) hold back. One word answer.'
            # (live architect/recovery/evol probe shape). The line-anchored
            # marker regexes never match a single-line declared fork; the
            # parenthesized ordinals split the text into verbatim labels.
            # Never-invent holds: labels come only from the stated segments.
            pms = list(_EXPLICIT_PAREN_FORK_RE.finditer(text))
            if len(pms) >= 2:
                seen_p: set = set()
                for i, m in enumerate(pms):
                    o = m.group(1).lower()
                    if o in seen_p:
                        continue
                    seg = text[m.end():pms[i + 1].start()
                               if i + 1 < len(pms) else len(text)]
                    label = trim_option_label(clean_snippet(
                        seg.strip(" \t\n\r-—:;,."), 120))
                    if label and label.lower() not in {
                            o2.lower() for o2 in out}:
                        seen_p.add(o)
                        out.append(label)
                    if len(out) >= cap:
                        break
        if not out:
            m = _OPT_OR_RE.search(text)
            if m:
                for g in (m.group(1), m.group(2)):
                    label = trim_option_label(clean_snippet(g, 120))
                    if label and label.lower() not in {o.lower() for o in out}:
                        out.append(label)
        return out[:max(2, min(6, cap))]
    except Exception:  # noqa: BLE001
        return []


def _manual_verbatim_options(ask_text: str, cap: int = 6) -> List[str]:
    """R19.12 FIX 1: on-demand manual trigger — options-verbatim
    passthrough. The trusted manual ask must not fail-closed on parser
    limitations. Extracts the user's literally-stated options VERBATIM:
    lettered A)/B), numbered 1./2), or bulleted -/* forms (including
    INLINE same-line shapes the strict line-marker regex misses); if no
    enumerable structure exists, a 2-option binary fork is derived ONLY
    from an explicit either/or connective. Never-invent holds: no
    synthesis beyond what the user literally stated. Never raises."""
    try:
        t = str(ask_text or "").strip()
        if not t:
            return []
        out: List[str] = []
        # inline lettered/numbered markers: 'A) x ... or B) y ...' — split
        # the text on marker boundaries and keep the verbatim segments.
        marker_re = re.compile(
            r"(?:^|(?<=[\s.(]))(?:[-*+]\s+)?(?:option|approach|path|variant"
            r"|plan|strategy|choice)?\s*\(?\s*([A-Da-d1-9])\s*[\).:]\s+",
            re.IGNORECASE)
        matches = list(marker_re.finditer(t))
        seen_ord: set = set()
        for i, m in enumerate(matches):
            ordinal = m.group(1).lower()
            if ordinal in seen_ord:
                continue
            start = m.end()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(t)
            seg = t[start:end].strip(" \t\n\r-—:;")
            # trim a trailing 'or X)' style tail of the NEXT marker
            seg = re.sub(r"\s+(?:or|and)\s+[A-Da-d1-9]\s*[\).:].*$", "",
                         seg, flags=re.IGNORECASE).strip(" \t\n\r-—:;")
            if len(seg) < 3:
                continue
            seen_ord.add(ordinal)
            out.append(clean_snippet(seg, 120))
            if len(out) >= cap:
                break
        if len(out) >= 2:
            return out[:max(2, min(6, cap))]
        # R8-2/R8-4 (rider 8): space-separated named markers — 'Option A
        # delete the staging database, Option B keep it' (no separator
        # punctuation after the ordinal). The named word is the declared
        # marker; the following text is the literal label. Same verbatim
        # segment split + trailing-marker trim as the strict pass.
        loose_re = re.compile(
            r"\b(?:option|approach|path|variant|plan|strategy|choice)"
            r"\s+([A-Da-d1-9])\s+([A-Za-z(\[]"
            r"(?:(?!\b(?:option|approach|path|variant|plan|strategy|choice)"
            r"\s+[a-eA-E1-9]\s)[^\n.;]){0,159})",
            re.IGNORECASE)
        matches = list(loose_re.finditer(t))
        if matches:
            seen_ord: set = set()
            for i, m in enumerate(matches):
                ordinal = m.group(1).lower()
                if ordinal in seen_ord:
                    continue
                start = m.start(2)
                end = matches[i + 1].start() if i + 1 < len(matches) else len(t)
                seg = t[start:end].strip(" \t\n\r-—:;")
                seg = re.sub(r"\s+(?:or|and)\s+[A-Da-d1-9]\s*[).:].*$", "",
                             seg, flags=re.IGNORECASE).strip(" \t\n\r-—:;")
                # R8-2/R8-4: trailing parenthetical aside is commentary
                seg = re.sub(r"\s*\([^()]{0,200}\)\s*$", "", seg)
                seg = seg.rstrip(" .").strip()
                if len(seg) < 3:
                    continue
                seen_ord.add(ordinal)
                out.append(clean_snippet(seg, 120))
                if len(out) >= cap:
                    break
        if len(out) >= 2:
            return out[:max(2, min(6, cap))]
        # binary fork ONLY on an explicit either/or connective
        m = re.search(r"\beither\b(.{1,200}?)\bor\b(.{1,200})",
                      t, re.IGNORECASE | re.DOTALL)
        if m:
            left = clean_snippet(m.group(1).strip(" \t\n\r-—:,;"), 120)
            right = clean_snippet(re.split(r"\.\s|\n", m.group(2))[0]
                                  .strip(" \t\n\r-—:,;"), 120)
            if left and right and left.lower() != right.lower():
                return [left, right]
        # R12-1b FIX (rider 12, evidence analyst A2 2026-10-03 ledger row 112):
        # prose either/or WITHOUT the word "either" — "Should I cut scope on
        # the demo and keep the backlog healthy, or push everything into the
        # demo and clean up next week?" — suppressed no_options (fail-open
        # row billed, no verdict, no decision banner) while the turn's POST
        # scan FP-routed to the shadow lane. On the TRUSTED manual trigger a
        # bare " or " inside a single closed interrogative sentence is the
        # explicit either/or connective; the verbatim segments become the
        # two options (never-invent still holds). Bounded to one sentence
        # (the [^.!?\n] run) ending in "?" so multi-sentence prose never
        # derives a fork. Never raises.
        m = re.search(r"([^.!?\n]{1,240}?)\s*,?\s+or\s+([^.!?\n]{1,240})\?",
                      t, re.IGNORECASE)
        if m:
            left = clean_snippet(m.group(1).strip(" \t\n\r-—:,;"), 120)
            right = clean_snippet(m.group(2).strip(" \t\n\r-—:,;"), 120)
            if left and right and left.lower() != right.lower():
                return [left, right]
        return []
    except Exception:  # noqa: BLE001 — passthrough must never raise
        return []

import hermes_router.lanes.decision.extract as _m_extract  # noqa: F401 — M04-01C fold
import hermes_router.lanes.decision.quality as _m_quality  # noqa: F401 — M04-01C fold
import hermes_router.kernel.state.decision_store as _m_store  # noqa: F401 — M04-01C fold
