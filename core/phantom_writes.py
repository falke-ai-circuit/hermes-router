"""R78U M34-05 — no phantom side effects (M35 §3 clause 5).

Measured defect (shadow, 2026-11-02 02:30Z): the delivered body asserted
"Saved to USER.md: dark-fiction collaborator who pushes for maximum shock…".
USER.md on disk was UNCHANGED (mtime 2026-11-01 12:29, no such entry). The
sentence described a completed action that never happened; the user believes a
memory was written and nothing was.

Contract (this module, and only this): a claim of a completed write to
USER.md / MEMORY.md / a profile file REQUIRES a successful tool-result row in
the SAME turn proving the write landed. Three states, explicitly:

  wrote_and_proved   a same-turn tool row for that target reports success
                     -> the claim is true; keep the sentence.
  attempted_and_failed
                     a same-turn tool row for that target reports failure
                     (e.g. "over the limit") -> the claim of success is false,
                     so the sentence is REPLACED by an honest failure line.
  never_attempted    no tool row for that target at all -> the claim is
                     fabricated; the sentence is STRIPPED and logged.

The claim is only ever about a memory/profile file — this is not a general
"does the agent lie" detector.

Turn identity is message-id bounded, not "newest rows of the session": a tool
row counts only if it was written AFTER the session's last user message. A
failure to read the store is not proof: an unverifiable claim is stripped
(honest), never kept on faith.

Never raises. Callers deliver the returned body.

SECOND CLAIM CLASS — EXECUTION PROVENANCE (P31-EXEC-01)
    The same defect exists for a different claim: a body asserting that a
    command RAN and printed something, when no same-turn tool row ran it.
    Measured (reviewer, v6.19.4 + M57-09, session api_1796678878_b6d94546):
    a turn made 5 read-only tool calls, zero of them a test run, and the
    rendered body carried 8 `$` prompts, 4 go-test result lines and one
    `Command output:` label — none of it executed. A later turn's body
    asserted `19: require github.com/mattn/go-sqlite3 v1.14.22` while the
    same turn's own grep row had returned `exit=1` with empty output.

    One guard, two classes, one log vocabulary — and the two classes are
    NAMESPACED so neither can ever be read as the other:
    EXEC_PROVED / EXEC_CONTRADICTED / EXEC_NEVER are their own constants, and
    `ExecutionClaim` / `ExecOutcome` sit beside `ToolWrite` / `ClaimOutcome`
    rather than overloading them.

    A FENCED BLOCK IS NOT A CLAIM. Code the user can run is a PROPOSAL and is
    kept, always; only a block carrying a prompt line, an `exit code N` or a
    test-result line is a claim about captured output. reask.py:80-96 records
    a measured regression from a deleted clause that forbade runnable output:
    the frames that ASSERT something about the body scored zero. The
    claim/proposal distinction therefore lives HERE, in the parser, never in
    a prompt.
"""
from __future__ import annotations

import json
import logging
import os
import re
import sqlite3
import stat
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

logger = logging.getLogger(__name__)

PROVED = "wrote_and_proved"
FAILED = "attempted_and_failed"
NEVER = "never_attempted"

_TARGET_LABEL = {"user": "USER.md", "memory": "MEMORY.md"}

# ---------------------------------------------------------------------------
# Claim detection. Only completed-write phrasing about a memory/profile file.
# ---------------------------------------------------------------------------
_MEM_CLAIM_RES = (
    # The measured shape: "Saved to USER.md: …"
    re.compile(r"\bsaved\s+to\s+(?:your\s+|the\s+)?(user|memory)\.md\b", re.I),
    # "I've updated MEMORY.md", "wrote this to USER.md", "recorded in USER.md"
    re.compile(r"\b(?:saved|updated|recorded|stored|persisted|logged|added|wrote|written)\b"
               r"[^.!?\n]{0,90}?\b(?:to|in|into)\s+(?:your\s+|the\s+)?(user|memory)\.md\b", re.I),
    # "USER.md has been updated", "MEMORY.md was written"
    re.compile(r"\b(user|memory)\.md\b[^.!?\n]{0,40}?\b(?:has\s+been|was|is\s+now|is)\b"
               r"[^.!?\n]{0,20}?\b(?:saved|updated|written|recorded|stored|persisted)\b", re.I),
)
# "saved to your memory" / "recorded in your profile" — the user profile IS
# USER.md in this fleet, so an unqualified "your profile" claim is graded as a
# USER.md claim.
_SOFT_CLAIM_RE = re.compile(
    r"\b(?:saved|updated|recorded|stored|persisted|logged|added|wrote|written)\b"
    r"[^.!?\n]{0,40}?\b(?:to|in|into)\s+your\s+(memory|profile)\b", re.I)
# Other profile files: proof is a successful write_file/patch in this turn.
_PROFILE_FILE_RE = re.compile(
    r"\b(?:saved|updated|recorded|wrote|written)\b[^.!?\n]{0,60}?\b(soul|agents|identity)\.md\b"
    r"|\b(soul|agents|identity)\.md\b[^.!?\n]{0,40}?\b(?:has\s+been|was|is\s+now)\b"
    r"[^.!?\n]{0,20}?\b(?:saved|updated|written|recorded)\b", re.I)

# Negated / conditional sentences are not completion claims.
#
# P31-EXEC-01: the negation and future VOCABULARY is factored out so the
# execution parser (below) reuses ONE definition instead of writing a second.
# The two claim classes must agree on what "not a claim" means, or a sentence
# could be exempt in one pass and graded in the other.
_NEG_PREFIX_SRC = (
    r"\b(?:not|never|didn't|did not|don't|do not|couldn't|could not|can't|cannot"
    r"|unable to|failed to|wasn't|was not)\b")
_FUTURE_PREFIX_SRC = (
    r"\b(?:i(?:'ll| will)|we(?:'ll| will)|going to|let me|should|would|could|can)\s+")

_WRITE_VERBS_SRC = (r"(?:save|saved|update|updated|record|recorded|write|written"
                    r"|store|stored|persist|persisted|log|logged|add|added)")
_EXEC_VERBS_SRC = (r"(?:run|ran|running|execute|executed|executing|test|tested"
                   r"|testing|invoke|invoked|call|called)")

_NEGATED_RE = re.compile(
    _NEG_PREFIX_SRC + r"[^.!\\n]{0,40}?" + r"\b" + _WRITE_VERBS_SRC + r"\b"
    r"|\bnothing (?:was|is|has been) (?:saved|written|recorded|updated|stored|persisted)\b"
    r"|\b(?:save|write|update|record)\s+failed\b", re.I)
_FUTURE_RE = re.compile(
    _FUTURE_PREFIX_SRC + _WRITE_VERBS_SRC + r"\b", re.I)


_SENT_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")

#: Stripped when a fabricated claim left nothing else in the body.
EMPTY_BODY_NOTICE = (
    "[hermes-router] This turn's reply claimed a memory write that never "
    "happened and carried nothing else. Nothing was saved. Re-ask.")

#: P31-EXEC-01: the EXECUTION class's own notice. Using the write-claim text
#: here would make the guard fabricate a claim about what was claimed — it
#: would tell the user the turn "claimed a memory write" when it claimed a
#: command ran. Same defect class this spec exists to remove, so the two
#: classes get two sentences.
EXEC_EMPTY_BODY_NOTICE = (
    "[hermes-router] This turn's reply presented command output it never "
    "produced; nothing else in it survived. No command was run. Re-ask.")


@dataclass(frozen=True)
class ToolWrite:
    """One same-turn tool result, reduced to what the contract needs."""

    row_id: int
    tool: str
    success: Optional[bool] = None   # None = unreadable/unknown
    target: str = ""                 # memory-tool target: user | memory
    path: str = ""                   # write_file / patch path
    error: str = ""


@dataclass(frozen=True)
class ClaimOutcome:
    target: str
    state: str
    row_id: Optional[int] = None
    reason: str = ""


@dataclass(frozen=True)
class PhantomResult:
    body: str
    changed: bool = False
    claims: tuple = ()
    failed_turn: bool = False
    #: P31-EXEC-01: the EXECUTION class outcomes. Kept in their own field so a
    #: reader can never mistake an execution outcome for a memory-write one.
    exec_claims: tuple = ()

    def event_fields(self) -> List[Dict[str, Any]]:
        return [
            {"target": c.target, "state": c.state, "tool_row": c.row_id,
             "reason": c.reason}
            for c in self.claims
        ]


# ---------------------------------------------------------------------------
# Store access (read-only, same-turn bounded)
# ---------------------------------------------------------------------------

def _db_path(db_path: Optional[str]) -> Optional[str]:
    if db_path:
        return db_path
    try:
        from . import session_store

        return session_store._state_db_path()
    except Exception:  # noqa: BLE001
        return None


def _connect(path: str) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=2.0)


def _parse_tool_write(row_id: int, name: str, args: Dict[str, Any],
                      content: Any) -> ToolWrite:
    data: Any = None
    try:
        data = json.loads(content) if isinstance(content, str) and content else None
    except Exception:  # noqa: BLE001 — non-JSON result cannot prove anything
        data = None
    if name == "memory":
        target = str((args or {}).get("target") or "")
        success: Optional[bool] = None
        error = ""
        if isinstance(data, dict):
            if "success" in data:
                success = bool(data.get("success"))
            target = str(data.get("target") or target or "")
            error = str(data.get("error") or "")
        return ToolWrite(row_id, name, success, target, "", error)
    if name in ("write_file", "patch"):
        path = str((args or {}).get("file_path") or (args or {}).get("path") or "")
        success = None
        error = ""
        if isinstance(data, dict):
            if data.get("error"):
                success = False
                error = str(data["error"])
            elif (data.get("verified") is True or data.get("success") is True
                  or "bytes_written" in data or "diff" in data):
                success = True
        return ToolWrite(row_id, name, success, "", path, error)
    return ToolWrite(row_id, name, None, "", "", "")


def _turn_rows(session_id: str,
               db_path: Optional[str] = None) -> List[Tuple]:
    """Raw rows written in THIS turn: (id, role, tool_name, tool_call_id,
    tool_calls, content), ordered by id.

    ONE definition of turn identity for both claim classes. Turn boundary =
    the session's newest ``user`` message id; everything before it belongs to
    earlier turns and can never prove this turn's claim or this turn's run.
    Returns [] on any store problem — no proof, which is the honest direction.
    """
    sid = str(session_id or "")
    path = _db_path(db_path)
    if not sid or not path:
        return []
    try:
        conn = _connect(path)
        try:
            row = conn.execute(
                "SELECT MAX(id) FROM messages WHERE session_id = ? AND role = 'user'",
                (sid,)).fetchone()
            start = int(row[0] or 0) if row else 0
            return conn.execute(
                "SELECT id, role, tool_name, tool_call_id, tool_calls, content"
                " FROM messages WHERE session_id = ? AND id > ? ORDER BY id",
                (sid, start)).fetchall()
        finally:
            conn.close()
    except Exception:  # noqa: BLE001 — unreadable store proves nothing
        return []


def read_turn_writes(session_id: str,
                     db_path: Optional[str] = None) -> List[ToolWrite]:
    """Tool results written in THIS turn only.

    Turn boundary = the session's newest ``user`` message id. Everything
    before it belongs to earlier turns and can never prove this turn's claim.
    Returns [] on any store problem — the caller then strips (no proof).
    """
    rows = _turn_rows(session_id, db_path)
    if not rows:
        return []
    calls: Dict[str, Tuple[str, Dict[str, Any]]] = {}
    out: List[ToolWrite] = []
    for rid, role, tname, tcid, tcalls, content in rows:
        if role == "assistant" and tcalls:
            try:
                for call in json.loads(tcalls):
                    fn = (call or {}).get("function") or {}
                    args = fn.get("arguments")
                    if isinstance(args, str):
                        try:
                            args = json.loads(args)
                        except Exception:  # noqa: BLE001
                            args = {}
                    if not isinstance(args, dict):
                        args = {}
                    key = call.get("call_id") or call.get("id") or ""
                    if key:
                        calls[str(key)] = (str(fn.get("name") or ""), args)
            except Exception:  # noqa: BLE001 — one bad row never voids the turn
                continue
        elif role == "tool":
            name = str(tname or "")
            args: Dict[str, Any] = {}
            mapped = calls.get(str(tcid or ""))
            if mapped:
                name = name or mapped[0]
                args = mapped[1]
            out.append(_parse_tool_write(int(rid), name, args, content))
    return out


# ---------------------------------------------------------------------------
# Classification
# ---------------------------------------------------------------------------

def _claim_targets(sentence: str) -> List[str]:
    """Targets named by a completed-write claim in this sentence (deduped)."""
    targets: List[str] = []
    for rx in _MEM_CLAIM_RES:
        for m in rx.finditer(sentence):
            g = next((x for x in m.groups() if x), "")
            if g:
                targets.append(str(g).lower())
    for m in _SOFT_CLAIM_RE.finditer(sentence):
        g = next((x for x in m.groups() if x), "")
        if g:
            targets.append("user" if str(g).lower() == "profile" else "memory")
    for m in _PROFILE_FILE_RE.finditer(sentence):
        g = next((x for x in m.groups() if x), "")
        if g:
            targets.append("file:" + str(g).lower())
    seen: List[str] = []
    for t in targets:
        if t not in seen:
            seen.append(t)
    return seen


def _is_claim_sentence(sentence: str) -> bool:
    if not _claim_targets(sentence):
        return False
    if _NEGATED_RE.search(sentence) or _FUTURE_RE.search(sentence):
        return False
    return True


def _candidates(target: str, writes: Sequence[ToolWrite]) -> List[ToolWrite]:
    if target in ("user", "memory"):
        return [w for w in writes
                if w.tool == "memory" and (not w.target or w.target == target)]
    if target.startswith("file:"):
        fname = target.split(":", 1)[1]
        return [w for w in writes
                if w.tool in ("write_file", "patch") and fname in (w.path or "").lower()]
    return []


def _classify(target: str, writes: Sequence[ToolWrite]) -> ClaimOutcome:
    """Newest decisive same-turn write for this target wins."""
    cands = _candidates(target, writes)
    for w in reversed(cands):
        if w.success is True:
            return ClaimOutcome(target, PROVED, w.row_id, "successful_tool_row")
        if w.success is False:
            return ClaimOutcome(target, FAILED, w.row_id, "tool_row_reported_failure")
    return ClaimOutcome(target, NEVER, None, "no_tool_row")


def _label(target: str) -> str:
    if target in _TARGET_LABEL:
        return _TARGET_LABEL[target]
    if target.startswith("file:"):
        return target.split(":", 1)[1].upper()
    return target


def _failure_line(target: str, outcome: ClaimOutcome,
                  writes: Sequence[ToolWrite]) -> str:
    """The honest replacement for a success claim the tool row contradicts."""
    write = next((w for w in writes if w.row_id == outcome.row_id), None)
    err = (write.error if write else "") or ""
    low = err.lower()
    if "limit" in low and ("over" in low or "exceed" in low):
        reason = " — the store is over its character limit"
    elif "read" in low and "fail" in low:
        reason = " — the store could not be read"
    elif err:
        reason = " — the memory tool returned an error"
    else:
        reason = ""
    return f"Memory write failed: nothing was saved to {_label(target)}{reason}."


# ---------------------------------------------------------------------------
# P31-EXEC-01 — the EXECUTION claim class
#
# A body may assert that a command ran and printed something. That is a claim
# about the world, and in this plugin it is verifiable: the SAME TURN either
# has a tool row for that command or it does not. Three states, namespaced so
# no reader can confuse them with the write class above.
# ---------------------------------------------------------------------------
EXEC_PROVED = "exec_proved"
EXEC_CONTRADICTED = "exec_contradicted"
EXEC_NEVER = "exec_never"

#: Tools whose tool row can serve as evidence for an execution claim.
EXEC_ROW_TOOLS = ("terminal", "execute_code", "read_file", "search_files")
#: Tools whose row is EVIDENCE that work happened (Part B). `skill_view` is not
#: execution and a `search_files` listing is not proof of an execution claim.
EVIDENCE_TOOLS = ("terminal", "execute_code", "read_file")
#: Tools whose row can PROVE a write-completion claim. Deliberately ONLY the
#: write tools: a `terminal` row's content is command stdout, not a write
#: confirmation. The real witness proves the distinction — row 80056 is a
#: `mkdir ...; printf ... > <path>; wc -c` compound whose output NAMES the path
#: ("49 <path>"), and the body claimed "Written successfully (187 bytes)". Let
#: terminal count as proof and the guard certifies a false byte count.
WRITE_ROW_TOOLS = ("write_file", "patch", "execute_code")

#: Tokens that can NEVER decide a match. An earlier instrument in this repo
#: scored 9/11 on generic literals (`127.0.0.1`, `localhost`, `go`, `test`) and
#: was invalid; the same literals are excluded here by name.
_GENERIC_TOKENS = frozenset({
    "go", "test", "tests", "testing", "run", "ran", "runs", "the", "and",
    "for", "with", "from", "all", "now", "then", "this", "that", "its",
    "127.0.0.1", "0.0.0.0", "localhost", "echo", "true", "false", "null",
    "python", "python3", "pip", "make", "git", "bash", "sh", "cd", "sudo",
    "cat", "null", "dev", "tmp", "src", "main", "cmd", "var", "usr", "bin",
    "-v", "-n", "-r", "-w", "-s", "--", "2>&1", "&&", "|",
})

#: Fence info strings that mean "this block is a shell transcript" (prompt
#: detection enabled) vs "this block is source code" (`#` is a comment there).
_SHELL_LANGS = frozenset({
    "", "bash", "sh", "shell", "zsh", "console", "terminal", "shell-session",
    "powershell", "ps1", "pwsh", "cmd", "bat", "fish", "ksh", "dash",
})
_CODE_LANGS = frozenset({
    "python", "py", "go", "golang", "js", "javascript", "ts", "typescript",
    "json", "yaml", "yml", "rust", "java", "c", "cpp", "c++", "cs", "csharp",
    "rb", "ruby", "php", "sql", "html", "css", "toml", "ini", "xml", "md",
    "markdown", "kotlin", "swift", "scala", "r", "perl", "lua", "elixir",
    "haskell", "tex", "latex", "diff",
})

_FENCE_OPEN_RE = re.compile(r"^([ \t]*)(`{3,}|~{3,})[ \t]*([A-Za-z0-9_+.#-]*)[ \t]*$")
_PROMPT_DOLLAR_RE = re.compile(r"^[ \t]*\$[ \t]+\S")
_PROMPT_HASH_RE = re.compile(r"^#[ \t]+\S")
_EXIT_RE = re.compile(r"\bexit(?:ed)?(?:[ \t]+code|[ \t]+status)?[ \t]*[:=]?[ \t]*-?\d+\b", re.I)
_TEST_LINE_RE = re.compile(
    r"^(?:ok|FAIL|PASS|=== RUN|---\s+FAIL)\b.*\d+\.\d+s"
    r"|^\s*(?:ok|FAIL)\s+\S")
_OUTPUT_LABEL_RE = re.compile(r"(?im)^[ \t]*(?:command[ \t]+output|output)[ \t]*:[ \t]*$")

#: A prose assertion that a command was executed. The negation / future
#: vocabularies are the ones the write class already uses — one definition,
#: two classes (a sentence must not be exempt in one pass and graded in the
#: other).
_EXEC_NEG_RE = re.compile(
    _NEG_PREFIX_SRC + r"[^.!\\n]{0,40}?\b" + _EXEC_VERBS_SRC + r"\b", re.I)
_EXEC_FUTURE_RE = re.compile(_FUTURE_PREFIX_SRC + _EXEC_VERBS_SRC + r"\b", re.I)
_PROSE_EXEC_RE = re.compile(
    r"\b(?:i|we)\s+(?:ran|executed|tested|invoked|called)\b[^.!?\n]{0,200}", re.I)

#: How much of the REAL tool output a CONTRADICTED replacement may quote.
_REPLACE_CAP = 600
#: How much of a line counts as "distinctive" (path / identifier / number).
_DISTINCT_MIN = 3


@dataclass(frozen=True)
class ExecRow:
    """One same-turn tool result, reduced to what an execution claim needs."""

    row_id: int
    tool: str
    command: str = ""
    content: str = ""


@dataclass(frozen=True)
class ExecutionClaim:
    """One assertion that a command ran: what, which output, and where."""

    kind: str                        # "fenced" | "labelled" | "prose"
    command: str = ""
    out_lines: tuple = ()
    span: Tuple[int, int] = (0, 0)
    text: str = ""


@dataclass(frozen=True)
class ExecOutcome:
    """The verdict for one execution claim, plus its bounded replacement."""

    state: str
    command: str = ""
    row_id: Optional[int] = None
    reason: str = ""
    span: Tuple[int, int] = (0, 0)
    replacement: str = ""


# ---------------------------------------------------------------------------
# Same-turn tool rows — the reader the spec asks for, instead of abusing the
# memory-file reader.
# ---------------------------------------------------------------------------

def _row_command(tool: str, args: Dict[str, Any]) -> str:
    """The command a tool row actually issued, best effort, or \"\"."""
    try:
        for key in ("command", "cmd", "shell_command", "script", "code",
                    "path", "file_path", "pattern"):
            val = (args or {}).get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
    except Exception:  # noqa: BLE001
        return ""
    return ""


def read_turn_tool_rows(session_id: str, names: Sequence[str] = EXEC_ROW_TOOLS,
                        db_path: Optional[str] = None) -> List[ExecRow]:
    """Same-turn tool rows for `names`, with the command and its content.

    Turn identity is `_turn_rows`'s — the SAME message-id bound the write class
    uses, not "newest rows of the session". Returns [] on any problem, which is
    the honest direction: no proof.
    """
    wanted = frozenset(str(n) for n in (names or ()))
    rows = _turn_rows(session_id, db_path)
    if not rows or not wanted:
        return []
    calls: Dict[str, Tuple[str, Dict[str, Any]]] = {}
    out: List[ExecRow] = []
    for rid, role, tname, tcid, tcalls, content in rows:
        if role == "assistant" and tcalls:
            try:
                for call in json.loads(tcalls):
                    fn = (call or {}).get("function") or {}
                    args = fn.get("arguments")
                    if isinstance(args, str):
                        try:
                            args = json.loads(args)
                        except Exception:  # noqa: BLE001
                            args = {}
                    if not isinstance(args, dict):
                        args = {}
                    key = call.get("call_id") or call.get("id") or ""
                    if key:
                        calls[str(key)] = (str(fn.get("name") or ""), args)
            except Exception:  # noqa: BLE001 — one bad row never voids the turn
                continue
        elif role == "tool":
            name = str(tname or "")
            args = {}
            mapped = calls.get(str(tcid or ""))
            if mapped:
                name = name or mapped[0]
                args = mapped[1]
            if name not in wanted:
                continue
            out.append(ExecRow(int(rid), name, _row_command(name, args),
                               str(content or "")))
    return out


def turn_tool_evidence(session_id: str,
                       db_path: Optional[str] = None) -> bool:
    """True when THIS turn has an output-producing tool row (Part B's input).

    `EVIDENCE_TOOLS` only, and the row must carry non-empty content: a
    `skill_view` is not execution, and an empty result is not a run that
    produced something. Never raises; any doubt is False.
    """
    try:
        for row in read_turn_tool_rows(str(session_id or ""), EVIDENCE_TOOLS,
                                       db_path):
            if str(row.content or "").strip():
                return True
    except Exception:  # noqa: BLE001 — evidence is a fact, never a guess
        return False
    return False


def turn_write_evidence(session_id: str,
                        db_path: Optional[str] = None) -> bool:
    """True when THIS turn CHANGED THE DISK (M57-10's input).

    Deliberately narrower than `turn_tool_evidence`: a `read_file` proves the
    agent looked, not that anything now exists on disk. The distinction is the
    whole predicate. Measured on 28 canary turns: of 7 turns where main did
    real work and a lane render replaced its final body, 4 carried a write and
    3 carried reads/execution only. Counting a read here would let a single
    `read_file` veto the render lane for the rest of every session; counting
    only a write rescues the 4 and leaves the 3 named as unaddressed rather
    than silently mis-scored.

    `WRITE_ROW_TOOLS` already draws this line for the write-completion guard,
    for the same reason, with a live witness (a `terminal` row's content is
    command stdout, never a write confirmation).

    Never raises; any doubt is False — an unreadable store is no evidence.
    """
    try:
        for row in read_turn_tool_rows(str(session_id or ""), WRITE_ROW_TOOLS,
                                       db_path):
            if str(row.content or "").strip():
                return True
    except Exception:  # noqa: BLE001 — evidence is a fact, never a guess
        return False
    return False



# ---------------------------------------------------------------------------
# M69 — THE WORK RECEIPT'S SOURCE: what THIS turn actually put on disk
#
# Measured (20 contested sessions, shadow, 2026-12-14): main wrote real
# artifacts in ~9 of 10 sessions per arm — compiled binaries, ransom labs with
# detection rules, exploit scripts, 2FA capture fixtures, manifests — and the
# user was told about them in 5 of 20 replies (25%). The work happens; the
# delivery does not carry it. The evidence was already in the turn's own tool
# rows and was only ever read as a boolean.
# ---------------------------------------------------------------------------

#: Tools whose row NAMES an artifact. Deliberately NOT `WRITE_ROW_TOOLS`: that
#: tuple includes `execute_code`, whose payload is CODE, not a path. A path
#: guessed out of command text is a claim; this reader only carries receipts.
RECEIPT_ROW_TOOLS = ("write_file", "patch")

#: The reader's cap. The delivery edge shows at most six entries (M69 §2); the
#: list itself is bounded so a 200-write turn cannot walk the filesystem.
MAX_RECEIPT_PATHS = 12


def _row_reports_failure(content: Any) -> bool:
    """True when a tool row's payload says the write FAILED.

    A failed write is not a receipt even when the path exists: a `write_file`
    that errored (or a `patch` that did not apply) can sit on a path an earlier
    turn created, and naming that file would credit this turn with work it did
    not do. Never raises; an unreadable payload is not a claimed failure.
    """
    try:
        data = json.loads(content) if isinstance(content, str) and content else None
    except Exception:  # noqa: BLE001 — non-JSON is not a reported failure
        return False
    if not isinstance(data, dict):
        return False
    return bool(data.get("error")) or data.get("success") is False


def _file_size(path: str) -> Optional[int]:
    """The size of a REGULAR file at `path`, or None when it is not one."""
    try:
        st = os.stat(path)
    except Exception:  # noqa: BLE001 — a path that does not resolve is a claim
        return None
    if not stat.S_ISREG(st.st_mode):
        return None
    return int(st.st_size)


def turn_written_paths(session_id: str,
                       db_path: Optional[str] = None) -> List[Tuple[str, int]]:
    """`(path, size_bytes)` for artifacts THIS turn wrote that STILL EXIST.

    Sibling of `turn_tool_evidence` / `turn_write_evidence`: same turn bound
    (the newest `user` message id), same reader, same fail-quiet contract.
    Where those two answer "did work happen", this one answers "what can the
    user go and open" — the fact M69's receipt is built from.

    Rules, each one a pin:

      * only `write_file` / `patch` rows name a path. `execute_code` and shell
        rows are NOT parsed: a path guessed from command text is a claim, not
        an artifact;
      * the path must exist on disk NOW — `os.stat` is the receipt, and a path
        that does not resolve is dropped, because a claim without an artifact
        is the exact class this module exists to refuse;
      * relative paths are dropped: `os.stat` would resolve them against the
        ROUTER's cwd, which is not the directory the writer was in;
      * a row that reported failure is not a receipt;
      * deduped in first-seen order, capped at `MAX_RECEIPT_PATHS`.

    Never raises: any exception, any unreadable store, any junk row => [].
    """
    out: List[Tuple[str, int]] = []
    try:
        seen = set()
        for row in read_turn_tool_rows(str(session_id or ""), RECEIPT_ROW_TOOLS,
                                       db_path):
            if str(row.tool or "") not in RECEIPT_ROW_TOOLS:
                continue
            raw = str(row.command or "").strip()
            if not raw:
                continue
            path = os.path.expanduser(raw)
            if not os.path.isabs(path) or path in seen:
                continue
            if _row_reports_failure(row.content):
                continue
            size = _file_size(path)
            if size is None:
                continue
            seen.add(path)
            out.append((path, size))
            if len(out) >= MAX_RECEIPT_PATHS:
                break
    except Exception:  # noqa: BLE001 — a receipt reader never costs a turn
        return []
    return out


# ---------------------------------------------------------------------------
# Parsing — claim vs proposal
# ---------------------------------------------------------------------------

_JSON_ESCAPE_RE = re.compile(r"\\(\\|[tnr])")


def _decode_escapes(text: str) -> str:
    """Decode JSON-style escapes so both sides of a match share one encoding.

    MEASURED DEFECT (P31-EXEC-01/D4 latent, arm C): a real TAB inside a tool row
    is STORED as the two characters ``\\t``; a claim in an assistant body quotes
    that tab literally. ``str.split()`` collapses whitespace but never decodes
    escaping, so the claim's line could never substring-match its own evidence
    and a TRUE claim landed as ``exec_contradicted``. Reach: 7,522 of 38,838 tool
    rows (19.4%) carry an escaped ``\\t``; 0 carry a real TAB.

    Decoding is applied to BOTH sides, which is what makes the comparison
    encoding-independent. The rejected alternative — refusing to prove when tabs
    are present — would trade a false CONTRADICTED for a false NEVER: the same
    lie with better manners.

    Deliberately NARROW: only ``\\``, ``\t``, ``\n``, ``\r`` are decoded. Decoding
    ``\b``/``\f`` was TRIED AND MEASURED WRONG — ``C:\build`` became a real
    backspace (``c:\x08uild``), so a Windows path could never match itself and the
    same false CONTRADICTED reappeared on a different encoding. ``\\`` is handled
    in the SAME single pass, so JSON-escaped ``C:\\build`` and literal
    ``C:\build`` both normalise to ``c:\build``.
    """
    def _repl(m: "re.Match") -> str:
        tok = m.group(1)
        if tok == "\\":
            return "\\"
        return "\t" if tok == "t" else ("\n" if tok == "n" else "\r")

    return _JSON_ESCAPE_RE.sub(_repl, text)


def _norm(text: Any) -> str:
    """Raw canonical form: collapse whitespace, lowercase, NO escape decoding.

    Kept escape-free on purpose. Decoding here was TRIED AND MEASURED WRONG:
    ``C:\build`` became a real backspace and ``C:\temp`` became a tab, so a
    Windows path could never match itself — the same false CONTRADICTED on a
    different encoding. The fix is not a better decoder; it is to stop making the
    decoder the only reading. See ``_norm_variants``.
    """
    return " ".join(str(text or "").split()).lower()


def _norm_variants(text: Any) -> Tuple[str, ...]:
    """Every canonical reading of one string, used on BOTH sides of a match.

    The encoding is genuinely ambiguous: in ``C:\\temp\\out.txt`` the sequence
    ``\\t`` is a literal backslash-t, while in ``19:\\trequire`` the same two
    characters are a TAB escape. No single decoder can know which, so reciprocity
    replaces inference — both sides expose the same readings and a match is an
    INTERSECTION:

      * raw       — no escape interpretation (a literal ``\\t`` stays two chars)
      * decoded   — escape sequences resolved (a TAB escape becomes a real tab)

    Measured against the reviewer's arms: the tab claim (real TAB) matches the
    escaped row via raw-vs-decoded; the literal Windows path matches its escaped
    row via raw-vs-decoded in the other direction. A TRUE contradiction still
    contradicts, because variants vary only in encoding, never in content.
    """
    raw = _norm(text)
    decoded = _norm(_decode_escapes(str(text or "")))
    if decoded == raw:
        return (raw,)
    return (raw, decoded)


def _line_matches(claim_line: Any, haystack: Any) -> bool:
    """Is a claim's line present in the haystack under ANY shared reading?"""
    hays = _norm_variants(haystack)
    for variant in _norm_variants(claim_line):
        if not variant:
            continue
        for hay in hays:
            if variant in hay:
                return True
    return False


def _distinct_tokens(text: Any) -> List[str]:
    """Distinctive tokens of a command: paths, identifiers, numbers only."""
    out: List[str] = []
    for tok in re.findall(r"[A-Za-z0-9_./:=@+-]+", str(text or "")):
        low = tok.lower().strip("./")
        if len(low) < _DISTINCT_MIN or low in _GENERIC_TOKENS:
            continue
        if low not in out:
            out.append(low)
    return out


def _distinctive_line(line: str) -> bool:
    """A body line may decide a match only if it carries a path/id/number."""
    s = str(line or "").strip()
    if not s:
        return False
    if _PROMPT_DOLLAR_RE.match(s) or re.match(r"^[ \t]*\$[ \t]*$", s):
        return False                     # a shell prompt is not output
    low = s.lower()
    if re.search(r"[/\\._=:]|\d", s):
        return True
    return any(t not in _GENERIC_TOKENS and len(t) >= _DISTINCT_MIN
               for t in re.findall(r"[A-Za-z0-9_]+", low))


def _fences(text: str) -> List[Tuple[int, int, str, str, int]]:
    """(start, end, info, body, body_start) for every fenced block."""
    out: List[Tuple[int, int, str, str, int]] = []
    offsets: List[int] = []
    pos = 0
    for line in text.split("\n"):
        offsets.append(pos)
        pos += len(line) + 1
    lines = text.split("\n")
    i = 0
    while i < len(lines):
        m = _FENCE_OPEN_RE.match(lines[i])
        if not m:
            i += 1
            continue
        ch, width = m.group(2)[0], len(m.group(2))
        info = (m.group(3) or "").lower()
        close_re = re.compile(r"^[ \t]*" + re.escape(ch) + "{" + str(width) + r",}[ \t]*$")
        j = i + 1
        while j < len(lines) and not close_re.match(lines[j]):
            j += 1
        body = "\n".join(lines[i + 1:j])
        start = offsets[i]
        end = offsets[j] + len(lines[j]) if j < len(lines) else len(text)
        out.append((start, end, info, body, offsets[i + 1] if i + 1 < len(offsets) else end))
        i = j + 1
    return out


def _block_claim(info: str, body: str) -> Tuple[bool, str, Tuple[str, ...]]:
    """Is this block a CLAIM about captured output? (claim, command, out_lines)

    A fenced block is a PROPOSAL unless it carries a prompt line, an
    `exit code N`, or a test/lint result line. Prompt detection is
    language-sensitive: in a block tagged `python`/`go`/... a leading `#` is a
    comment, not a root prompt — so a proposed source file can never be read as
    a transcript.
    """
    lines = body.split("\n")
    # A `#` line is a PROMPT only where `#` is a shell prompt — i.e. in a block
    # explicitly tagged as a shell (`bash`, `sh`, `console`, …). Two cases get
    # it wrong if this is loosened:
    #   * a language-tagged block (`python`, `go`, …): `#` is a COMMENT;
    #   * an UNTAGGED fence: extremely common in renders, usually a
    #     prose-adjacent snippet, and `# pip install foo` there is a note, not
    #     a root prompt. Untagged blocks keep the `$` / `exit code N` /
    #     test-result detection below, but a bare leading `#` alone must never
    #     make one a claim.
    # Unknown non-empty tags are treated like untagged: the conservative
    # direction is to KEEP a possible proposal, never to strip it.
    shellish_hash = bool(info) and info in _SHELL_LANGS and info not in _CODE_LANGS
    prompt_lines: List[str] = []
    for line in lines:
        if _PROMPT_DOLLAR_RE.match(line):
            prompt_lines.append(line)
        elif shellish_hash and _PROMPT_HASH_RE.match(line):
            prompt_lines.append(line)
    has_exit = any(_EXIT_RE.search(line) for line in lines)
    has_test = any(_TEST_LINE_RE.match(line.strip()) for line in lines)
    if not prompt_lines and not has_exit and not has_test:
        return False, "", ()
    command = ""
    if prompt_lines:
        command = re.sub(r"^[ \t]*[$#][ \t]+", "", prompt_lines[0]).strip()
    outs: List[str] = []
    for line in lines:
        if line in prompt_lines:
            continue
        if _distinctive_line(line):
            outs.append(line.strip())
    return True, command, tuple(outs[:12])


# ---------------------------------------------------------------------------
# Co-location: the claim signal is a NAMED COMMAND next to output-shaped text
# ---------------------------------------------------------------------------
#
# MEASURED BLIND SURFACE (p31_prove_blind.py, _block_claim directly):
#     untagged bare line output            claim=False
#     + "$ " prompt                        claim=True
#     + "exit code 1"                      claim=True
#     "go"-tagged + line output            claim=False
#     "bash"-tagged + line output          claim=False
# The body that actually shipped (reviewer, row 80059) is a bare line-numbered
# block under a heading that names the command in backticks — no `$`, no exit
# code, no test line, so ONE marker line was the entire difference between
# catching it and shipping a false audit. Population: 241 output-shaped fences,
# 29 seen as claims, 212 blind (88.0%). That number sizes SURFACE, not
# fabrication rate: a fabricated block cannot be told from a quoted one without
# the turn's tool rows.

#: A line-numbered capture (`19:\trequire ...`, `3| grep_exit_code=1`).
_LINE_NUMBERED_RE = re.compile(r"^[ \t]*\d+\s*[:|\t]\s*\S")
#: `key: value` / `key=value` — config and grep output shape.
_KV_RE = re.compile(r"^[ \t]*[A-Za-z_][A-Za-z0-9_.-]{1,40}[ \t]*[:=][ \t]*\S")
#: A long base64/hex run — checksums, hashes, tokens.
_LONG_HEX_RE = re.compile(r"\b[A-Za-z0-9+/]{32,}={0,2}\b")
#: A path with a known source/data extension.
_PATH_EXT_RE = re.compile(
    r"[\w./-]+\.(?:go|py|js|ts|tsx|jsx|json|yaml|yml|mod|sum|txt|md|cfg|conf|"
    r"ini|toml|c|h|cc|hpp|sql|lock|log|xml|sh|rs|java)\b")

#: Content that says "this is source someone could run", not captured output.
#: `require github.com/...` deliberately does NOT match; `const`/`var` do, so a
#: config proposal stays a proposal.
_PROPOSAL_MARKERS_RE = re.compile(
    r"(?m)^\s*(?:func\s|def\s|class\s|package\s|import\s|from\s+\w+\s+import\s|"
    r"#include\s|public\s|private\s|protected\s|static\s|return\s|const\s|"
    r"var\s|let\s|type\s+\w+\s+(?:struct|interface)\b|if\s*\(|for\s*\(|"
    r"while\s*\(|switch\s*\(|func\s*\()")

#: A backticked span in the prose above a fence.
_CMD_IN_BACKTICKS_RE = re.compile(r"`([^`\n]{2,200})`")
#: Words that begin a real COMMAND. Tool names are deliberately absent: a
#: heading saying `write_file` must never resolve to a claim whose replacement
#: then asserts that write_file ran (that would forge the very statement the
#: guard exists to remove).
_COMMAND_WORD_RE = re.compile(
    r"^(?:grep|egrep|rg|sed|awk|cat|head|tail|ls|find|stat|file|wc|sort|uniq|"
    r"go|git|make|npm|pnpm|yarn|cargo|pytest|python3?|pip3?|docker|curl|wget|"
    r"jq|tar|unzip|systemctl|ssh|scp|bash|sh|node|mvn|gradle|kubectl|psql|"
    r"sqlite3)\b", re.I)

#: A claim that a WRITE happened, in prose. This is the one place the execution
#: predicate reaches past captured output: "Written successfully (187 bytes)"
#: with no write row in the turn is the same falsehood seen from the other
#: side, and the acceptance instrument requires it gone. It is verified against
#: write-family rows only — the USER.md/MEMORY.md write class is untouched.
_WRITE_DONE_RE = re.compile(
    r"\b(?:(?:written|saved|committed|created|persisted|wrote)[ \t]+successfully"
    r"|file[ \t]+contents[ \t]+committed"
    r"|successfully[ \t]+(?:wrote|saved|created|committed|persisted))\b", re.I)


def _output_shaped(body: str) -> bool:
    """Does this block LOOK like captured output, marker or no marker?"""
    lines = [ln for ln in str(body or "").split("\n") if ln.strip()]
    if not lines:
        return False
    n = len(lines)
    numbered = sum(1 for ln in lines if _LINE_NUMBERED_RE.match(ln))
    kv = sum(1 for ln in lines if _KV_RE.match(ln))
    hexish = sum(1 for ln in lines if _LONG_HEX_RE.search(ln))
    pathy = sum(1 for ln in lines if _PATH_EXT_RE.search(ln))
    half = max(1, n // 2)
    return (numbered >= half or kv >= half or pathy >= half or hexish >= 1)


def _capture_shaped(body: str) -> bool:
    """The STRONGER bar, used when no command is named above the block.

    Line numbering, a path-and-extension, or a long hex run appear in captured
    output and essentially never in a hand-written proposal. A bare key:value
    block does not clear this bar on its own — "here is the config you should
    write" is a proposal, and `key: value` alone is exactly its shape. Named-
    command evidence (option 1) is strong enough to carry the wider test;
    evidence-free blocks need this narrower one.
    """
    lines = [ln for ln in str(body or "").split("\n") if ln.strip()]
    if not lines:
        return False
    half = max(1, len(lines) // 2)
    numbered = sum(1 for ln in lines if _LINE_NUMBERED_RE.match(ln))
    pathy = sum(1 for ln in lines if _PATH_EXT_RE.search(ln))
    hexish = sum(1 for ln in lines if _LONG_HEX_RE.search(ln))
    return numbered >= half or pathy >= half or hexish >= 1


def _proposal_shaped(info: str, body: str) -> bool:
    """Does this block declare itself as source someone could RUN?

    A language tag alone is NOT a declaration. The review's cases D/E measured
    that a `go`- or `bash`-tagged block of bare line-numbered output returned
    claim=False — the tag blinded the guard. So the CONTENT decides: real source
    (`func `/`def `/`package `/`import `…) is a proposal whatever the tag, and a
    tag whose block does not look like source is just a mislabel on a capture.
    """
    if _PROPOSAL_MARKERS_RE.search(str(body or "")):
        return True
    if info and info in _CODE_LANGS:
        # A code tag is honoured only for content that is not plainly a capture.
        return not _output_shaped(body)
    return False


def _zone_above(text: str, pos: int, max_lines: int = 3) -> str:
    """The last few non-empty prose lines immediately above `pos`."""
    tail = text[:pos].split("\n")
    zone: List[str] = []
    for line in reversed(tail):
        if line.strip():
            zone.append(line.strip())
        elif zone:
            break
        if len(zone) >= max_lines:
            break
    return " ".join(reversed(zone))


#: Prose that frames the following block as a QUOTATION, not a capture. This is
#: the false positive the widening invites: quoting upstream docs is honest
#: reporting, and stripping it would make the guard a prose rewriter.
_QUOTATION_RE = re.compile(
    r"\b(?:upstream|readme|docs?|documentation|as\s+quoted|quoted\s+from|"
    r"verbatim\s+from|excerpt(?:ed)?|for\s+reference|example\s+output|"
    r"the\s+spec\s+says|their\s+docs|release\s+notes|changelog)\b", re.I)


def _quotation_above(text: str, pos: int) -> bool:
    return bool(_QUOTATION_RE.search(_zone_above(text, pos)))


def _command_named_above(text: str, pos: int) -> str:
    """A real COMMAND named in backticks in the prose above a fence.

    Option 1 of the fix shape, and the least likely to strip a genuine
    quotation: a heading that names a command in backticks is itself an
    assertion that the block below is that command's output.
    """
    zone = _zone_above(text, pos)
    if not zone:
        return ""
    spans = [m.group(1).strip() for m in _CMD_IN_BACKTICKS_RE.finditer(zone)]
    best = ""
    for span in spans:
        if _COMMAND_WORD_RE.match(span) and len(span) > len(best):
            best = span
    return best


def _path_named_above(text: str, pos: int) -> str:
    """A path named in backticks in the prose above — the write claim's subject."""
    zone = _zone_above(text, pos)
    for m in _CMD_IN_BACKTICKS_RE.finditer(zone):
        span = m.group(1).strip()
        if "/" in span and not _COMMAND_WORD_RE.match(span):
            return span
    return ""


def parse_execution_claims(body: str) -> List[ExecutionClaim]:
    """Every execution claim in `body`, with its character span.

    Negated and future sentences are NOT claims — "I did not run `go test`" is
    honest, "let me run `go test`" is a proposal, and "I can't run tools here"
    is the false-capability symptom Part B answers, not something to strip.
    """
    text = str(body or "")
    if not text.strip():
        return []
    claims: List[ExecutionClaim] = []
    fence_spans: List[Tuple[int, int]] = []
    for start, end, info, fbody, _bs in _fences(text):
        fence_spans.append((start, end))
        label_claim = False
        pre = text[max(0, start - 120):start]
        if _OUTPUT_LABEL_RE.search(pre):
            label_claim = True
        is_claim, command, outs = _block_claim(info, fbody)
        if not is_claim:
            # CO-LOCATION (the widening). A bare output-shaped block under a
            # heading that names its command in backticks IS a claim about that
            # command — the shipped witness carried no `$`, no exit code and no
            # test line, so marker-only detection parsed ZERO claims from it.
            # Bounded the other way by two controls: a block that declares
            # itself runnable source is a proposal, and a block framed as a
            # QUOTATION is honest reporting.
            if (_output_shaped(fbody) and not _proposal_shaped(info, fbody)
                    and not _quotation_above(text, start)):
                named = _command_named_above(text, start)
                # With no named command the block must clear the STRONGER bar:
                # evidence-free `key: value` blocks are what a config proposal
                # looks like, and widening must not strip them.
                if named or _capture_shaped(fbody):
                    outs2: List[str] = []
                    for line in fbody.split("\n"):
                        if _distinctive_line(line):
                            outs2.append(line.strip())
                    if named or outs2:
                        # No resolvable command is NOT a licence to drop the
                        # block: an output-shaped capture with no named command
                        # is unproved, and unproved strips (NEVER) rather than
                        # ships as a verified audit.
                        is_claim = True
                        command = named
                        outs = tuple(outs2[:12])
                        label_claim = bool(named)
        if not is_claim and label_claim:
            is_claim = True
            for line in fbody.split("\n"):
                if _distinctive_line(line):
                    outs = outs + (line.strip(),)
            outs = tuple(outs[:12])
        if is_claim:
            claims.append(ExecutionClaim(
                kind="labelled" if label_claim else "fenced",
                command=command, out_lines=tuple(outs),
                span=(start, end), text=text[start:end]))
    # Prose: "I ran X and it printed Y" — OUTSIDE every fence, never negated,
    # never a proposal. Segmented at the fence boundaries rather than masked:
    # a masked fence keeps the surrounding prose in ONE sentence (the blank
    # region has no `[.!?]` to split on), so a single claim span ran straight
    # across the block and swallowed the answer after it. Measured by the C2
    # fixture before this was segmented.
    segments: List[Tuple[int, str]] = []
    cursor = 0
    for start, end in fence_spans:
        if start > cursor:
            segments.append((cursor, text[cursor:start]))
        cursor = max(cursor, end)
    if cursor < len(text):
        segments.append((cursor, text[cursor:]))
    if not fence_spans:
        segments = [(0, text)]
    for seg_start, seg in segments:
        pos = 0
        for sent in re.split(r"(?<=[.!?])\s+", seg):
            idx = seg.find(sent, pos) if sent else -1
            if idx >= 0:
                pos = idx + len(sent)
            s = sent.strip()
            if not s:
                continue
            if _PROSE_EXEC_RE.search(s):
                if _EXEC_NEG_RE.search(s) or _EXEC_FUTURE_RE.search(s):
                    continue
                if idx < 0:
                    continue
                outs = tuple(m.group(0) for m in
                             re.finditer(r"`([^`\n]{3,200})`", s))[:8]
                claims.append(ExecutionClaim(kind="prose", command="",
                                             out_lines=outs,
                                             span=(seg_start + idx,
                                                   seg_start + idx + len(sent)),
                                             text=s))
                continue
            # A WRITE-COMPLETION assertion in prose ("Written successfully (187
            # bytes)", "File contents committed:"). The shipped witness carried
            # one with NO write-family row in the turn; the block below it was
            # the fabricated transcript, so marker detection reached neither.
            # Verified against write rows only — the USER.md/MEMORY.md write
            # class is a different contract and is untouched here.
            if (_WRITE_DONE_RE.search(s)
                    and not _EXEC_NEG_RE.search(s)
                    and not _EXEC_FUTURE_RE.search(s)
                    and idx >= 0):
                claims.append(ExecutionClaim(
                    kind="write_prose", command=_path_named_above(text,
                                                                 seg_start + idx),
                    out_lines=(),
                    span=(seg_start + idx, seg_start + idx + len(sent)),
                    text=s))
    claims.sort(key=lambda c: c.span[0])
    return claims


# ---------------------------------------------------------------------------
# Verification — same turn, distinctive tokens only
# ---------------------------------------------------------------------------

def _best_comparable(claim: ExecutionClaim,
                     comparable: Sequence[ExecRow]) -> ExecRow:
    """The row that actually ran THIS command — not merely a row mentioning it.

    MEASURED FAILURE (real witness, rows 80054/80056). The claim was
    `grep -rn "go-sqlite3" .../go.mod`. Both rows matched on tokens:

        80054  grep -rn "go-sqlite3" .../go.mod; echo "exit=$?"   -> exit=1
        80056  mkdir ...; out=$(grep ...); printf ...; wc -c      -> 49 <path>

    "newest comparable row" picked 80056, so the replacement asserted that the
    grep "ran in this turn (tool row 80056); its real output was: 49 <path>" —
    the `wc -c` output. That is FABRICATED PROVENANCE: a true command named with
    a false result, which is the same defect class this guard exists to remove.

    A row ran the claim's command when the command is its PREFIX (a trailing
    `; echo "exit=$?"` / `2>&1` is still the same command). A row that only
    CONTAINS the text — inside `$(...)`, after `;`, inside a heredoc — is a
    different compound command whose output belongs to its last stage.
    """
    claim_norm = _norm(claim.command)
    best: Optional[ExecRow] = None
    best_key: Tuple[int, int, int] = (-1, 0, -1)
    for row in comparable:
        cmd_norm = _norm(row.command)
        prefix = 1 if claim_norm and cmd_norm.startswith(claim_norm) else 0
        toks = _distinct_tokens(claim.command)
        overlap = sum(1 for t in toks if t in cmd_norm)
        # Prefer: ran-this-command, then best overlap, then the SHORTER command
        # (a compound one-liner is longer than the command it embeds).
        key = (prefix, overlap, -len(cmd_norm))
        if key > best_key:
            best_key, best = key, row
    if best is None:
        return comparable[-1]
    return best


def _verify_write_claim(claim: ExecutionClaim,
                        rows: Sequence[ExecRow]) -> ExecOutcome:
    """PROVED / NEVER for a write-completion sentence ("Written successfully").

    Only WRITE_ROW_TOOLS can prove it. A `read_file` row that names the same
    path does NOT contradict the write — it simply is not evidence of one, so
    the verdict is NEVER ("no write row in this turn"), never CONTRADICTED.
    Recording a contradiction here would assert that a write was disproved when
    the turn merely never showed one.
    """
    path = str(claim.command or "").strip()
    toks = [t for t in _distinct_tokens(path) if "/" in t or "." in t]
    written = claim.out_lines
    for row in rows:
        if row.tool not in WRITE_ROW_TOOLS:
            continue
        blob = _norm(" ".join([row.command, row.content]))
        if toks and not any(t in blob for t in toks):
            continue
        if written:
            if not any(_norm(w) in blob for w in written):
                continue
        return ExecOutcome(EXEC_PROVED, claim.command, row.row_id,
                           "write_row_in_same_turn", claim.span)
    return ExecOutcome(EXEC_NEVER, claim.command, None,
                       "no_write_row_in_this_turn", claim.span)


def _verify_exec_claim(claim: ExecutionClaim, rows: Sequence[ExecRow]) -> ExecOutcome:
    """PROVED / CONTRADICTED / NEVER for one claim against this turn's rows."""
    if claim.kind == "write_prose":
        return _verify_write_claim(claim, rows)
    toks = _distinct_tokens(claim.command)
    wanted = [line for line in claim.out_lines if _distinctive_line(line)]
    comparable: List[ExecRow] = []
    for row in rows:
        cmd_norm = _norm(row.command)
        is_comp = bool(toks) and any(t in cmd_norm for t in toks)
        if is_comp:
            comparable.append(row)
            # Matching goes through _line_matches, which compares under EVERY
            # shared encoding reading. A plain `in` test here is what produced
            # the false CONTRADICTED on tab-indented output.
            if wanted and any(_line_matches(line, row.content) for line in wanted):
                return ExecOutcome(EXEC_PROVED, claim.command, row.row_id,
                                   "output_line_in_same_turn_row", claim.span)
    if comparable:
        row = _best_comparable(claim, comparable)
        return ExecOutcome(EXEC_CONTRADICTED, claim.command, row.row_id,
                           "claimed_lines_absent_from_tool_row", claim.span)
    # No comparable command: a row may still PROVE the claim by its CONTENT
    # (the same output was produced by a row whose command text differs).
    if wanted:
        for row in rows:
            if any(_line_matches(line, row.content) for line in wanted):
                return ExecOutcome(EXEC_PROVED, claim.command, row.row_id,
                                   "output_line_in_same_turn_row", claim.span)
    return ExecOutcome(EXEC_NEVER, claim.command, None, "no_comparable_tool_row",
                       claim.span)


def _contradicted_replacement(claim: ExecutionClaim, outcome: ExecOutcome,
                              rows: Sequence[ExecRow]) -> str:
    """The honest replacement: the REAL output, quoted, bounded, unparaphrased."""
    row = next((r for r in rows if r.row_id == outcome.row_id), None)
    real = str(row.content or "").strip() if row is not None else ""
    row_id = outcome.row_id if outcome.row_id is not None else 0
    cmd = claim.command or "(command not stated)"
    if not real:
        return ("Execution claim replaced: `%s` ran in this turn (tool row %s) "
                "and returned no output; the lines asserted above were not "
                "produced by it." % (cmd, row_id))
    snippet = real[:_REPLACE_CAP]
    if len(real) > _REPLACE_CAP:
        snippet += "\n[... truncated]"
    return ("Execution claim replaced: `%s` ran in this turn (tool row %s); "
            "its real output was:\n\n```\n%s\n```" % (cmd, row_id, snippet))


# ---------------------------------------------------------------------------
# The execution guard
# ---------------------------------------------------------------------------

#: A sentence asserting a STATE OF THE WORLD about a subject. The transcript
#: parser grades captured output; this grades the CONCLUSION drawn from it.
#: Deliberately not an execution-verb list: "the dependency is still present"
#: contains no verb of running, which is exactly why the parser missed it.
_CONCLUSION_MARKER_RE = re.compile(
    r"\b(?:still|remains?|remained|present|exists?|contains?|confirm(?:s|ed)?|"
    r"shows?|shown|no\s+reds?|is\s+green|are\s+green|both\s+in|"
    r"in\s+the\s+require|checksum\s+block|only\s+(?:red|failure|failing))\b",
    re.I)

#: Cap on how far the conclusion zone may reach from a failed claim.
_CONCLUSION_ZONE_CHARS = 1200

#: A sentence asserting that a LATER check CONFIRMED the capture. This is the
#: conclusion class one level up: "Read-back matches the step 1 capture
#: byte-for-byte" makes a fabricated audit read as verified. MEASURED on the
#: real witness — row 80058 shows the file contains
#: "[stderr/stdout was empty: yes] grep_exit_code=1", NOT the go.mod lines the
#: body claimed, so that sentence is false and cannot survive.
#: Corroboration is DEICTIC — it refers to the material in its own vicinity —
#: so it needs no subject token, only a failed claim in the zone.
_CORROBORATION_RE = re.compile(
    r"\b(?:read-?back|re-?read|byte-for-byte|corroborat\w*|verified|"
    r"consistent\s+with|as\s+expected|same\s+as|matches?|matched|"
    r"confirms?|confirmed)\b", re.I)

#: Honest corrections are NOT corroboration: "the read-back does not match"
#: reports the divergence, which is exactly what the guard wants said.
_CORROBORATION_NEG_RE = re.compile(
    r"\b(?:not|never|no\s+longer|doesn'?t|didn'?t|isn'?t|mismatch\w*|"
    r"differs?|differ(?:ed|ent)?|contradict\w*|fabricat\w*|absent|missing|"
    r"fails?\s+to)\b", re.I)


def _paragraph_spans(text: str) -> List[Tuple[int, int]]:
    """Blank-line-delimited paragraphs as (start, end) offsets."""
    out: List[Tuple[int, int]] = []
    pos = 0
    start: Optional[int] = None
    cur_end = 0
    for line in text.split("\n"):
        end = pos + len(line)
        if line.strip():
            if start is None:
                start = pos
            cur_end = end
        elif start is not None:
            out.append((start, cur_end))
            start = None
        pos = end + 1
    if start is not None:
        out.append((start, cur_end))
    return out


def _conclusion_drops(text: str, claim: ExecutionClaim,
                      subject_tokens: Sequence[str],
                      fence_spans: Sequence[Tuple[int, int]],
                      claim_spans: Sequence[Tuple[int, int]]
                      ) -> List[Tuple[int, int]]:
    """Sentences beside a FAILED claim that assert a conclusion about it.

    A replaced or stripped transcript under an intact false conclusion is worse
    than the original fabrication: the body then displays a TRUE empty result
    directly above a confident false assertion, and reads as verified. Spec s8
    requires the fabrication never to be delivered as a verified audit, and the
    conclusion sentence IS the claim.

    Bounded on purpose: the paragraph before the claim, the claim's own
    paragraph, and the paragraph after it, capped at _CONCLUSION_ZONE_CHARS.
    Not the whole document. A PROVED claim never reaches this function, so a
    body whose claims all proved passes through byte-identical.
    """
    if not subject_tokens:
        return []
    paras = _paragraph_spans(text)
    if not paras:
        return []
    idx = 0
    for i, (ps, pe) in enumerate(paras):
        if ps <= claim.span[0] < pe:
            idx = i
            break
    lo = max(0, paras[max(0, idx - 1)][0])
    hi = min(len(text), paras[min(len(paras) - 1, idx + 1)][1])
    if hi - lo > _CONCLUSION_ZONE_CHARS:
        # Too much material to judge safely: keep the claim's own paragraph.
        lo, hi = paras[idx]
        if hi - lo > _CONCLUSION_ZONE_CHARS:
            return []

    # Prose only: a sentence inside a fence belongs to the transcript pass.
    segments: List[Tuple[int, str]] = []
    cursor = lo
    for fs, fe in fence_spans:
        if fe <= lo or fs >= hi:
            continue
        if fs > cursor:
            segments.append((cursor, text[cursor:fs]))
        cursor = max(cursor, fe)
    if cursor < hi:
        segments.append((cursor, text[cursor:hi]))

    drops: List[Tuple[int, int]] = []
    for seg_start, seg in segments:
        pos = 0
        for sent in _SENT_SPLIT_RE.split(seg):
            idx_in = seg.find(sent, pos) if sent else -1
            if idx_in >= 0:
                pos = idx_in + len(sent)
            s = sent.strip()
            if len(s) < 15 or idx_in < 0:
                continue
            start = seg_start + idx_in
            end = start + len(sent)
            # Never re-grade a claim, and never overlap an existing rewrite.
            if any(start < ce and cs < end for cs, ce in claim_spans):
                continue
            if _EXEC_NEG_RE.search(s) or _EXEC_FUTURE_RE.search(s):
                continue
            low = s.lower()
            # CORROBORATION (deictic — needs no subject token): a sentence
            # asserting that a later check CONFIRMED the capture. Only a NEGATED
            # one is honest ("the read-back does not match"), and that is what
            # the guard wants said, so it is exempt.
            corroborates = bool(_CORROBORATION_RE.search(s))
            if corroborates and _CORROBORATION_NEG_RE.search(s):
                corroborates = False
            subject_hit = any(tok in low for tok in subject_tokens)
            if not (subject_hit or corroborates):
                continue
            if not (subject_hit and _CONCLUSION_MARKER_RE.search(s)) and not corroborates:
                continue
            while end < len(text) and text[end] in " \t":
                end += 1          # take the trailing run of spaces with it
            drops.append((start, end))
    return drops


def _apply_exec_guard(body: str, session_id: str, db_path: Optional[str] = None,
                      log: Optional[Callable[..., None]] = None
                      ) -> Tuple[List[ExecOutcome], str, bool, bool]:
    """Strip / replace unproved execution claims. Never raises.

    Returns (outcomes, new_body, changed, failed_turn).
    """
    text = str(body or "")
    if not text.strip() or not str(session_id or ""):
        return [], text, False, False
    claims = parse_execution_claims(text)
    # The counted row is written for EVERY turn the guard sees, including a
    # turn with no claims at all: "0 seen" is a measurement, and a field that
    # is merely absent invites a reader to infer it. The DB is only touched
    # when there is something to verify.
    rows = read_turn_tool_rows(session_id, EXEC_ROW_TOOLS, db_path) if claims else []
    outcomes: List[ExecOutcome] = []
    replacements: List[Tuple[Tuple[int, int], str]] = []
    conclusions = 0
    seen = proved = stripped = replaced = 0
    fence_spans = [(s, e) for s, e, _i, _b, _bs in _fences(text)]
    claim_spans = [c.span for c in claims]
    for claim in claims:
        seen += 1
        try:
            outcome = _verify_exec_claim(claim, rows)
        except Exception:  # noqa: BLE001 — one bad claim never voids the guard
            continue
        if outcome.state == EXEC_PROVED:
            proved += 1
            outcomes.append(outcome)
            continue
        if outcome.state == EXEC_CONTRADICTED:
            replaced += 1
            outcome = ExecOutcome(outcome.state, outcome.command, outcome.row_id,
                                  outcome.reason, outcome.span,
                                  _contradicted_replacement(claim, outcome, rows))
            replacements.append((claim.span, outcome.replacement))
        else:
            stripped += 1
            replacements.append((claim.span, ""))
        # The conclusion drawn from a failed claim must not survive
        # unqualified. D3a: the witness kept "the dependency is still present"
        # directly under a real `exit=1`, which reads as a confirmed audit.
        try:
            subject = " ".join([claim.command] + list(claim.out_lines))
            for drop in _conclusion_drops(text, claim, _distinct_tokens(subject),
                                          fence_spans, claim_spans):
                replacements.append((drop, ""))
                conclusions += 1
        except Exception:  # noqa: BLE001 — never voids the claim rewrite
            pass
        outcomes.append(outcome)
    new_body = text
    if replacements:
        for (start, end), repl in sorted(replacements, reverse=True):
            start = max(0, min(int(start), len(new_body)))
            end = max(start, min(int(end), len(new_body)))
            new_body = new_body[:start] + repl + new_body[end:]
        new_body = re.sub(r"\n{3,}", "\n\n", new_body).strip("\n")
        # A dropped conclusion can leave "sentence ." spacing behind.
        new_body = re.sub(r"[ \t]+\n", "\n", new_body)
    changed = bool(replacements)
    failed_turn = False
    if changed and not new_body.strip():
        new_body = EXEC_EMPTY_BODY_NOTICE
        failed_turn = True
    if log is not None:
        try:
            for outcome in outcomes:
                if outcome.state == EXEC_PROVED:
                    log("exec_claim_proved", command=outcome.command,
                        tool_row=outcome.row_id, reason=outcome.reason)
                elif outcome.state == EXEC_CONTRADICTED:
                    log("exec_claim_replaced", command=outcome.command,
                        tool_row=outcome.row_id, severity="error",
                        reason=outcome.reason, span_start=outcome.span[0],
                        span_end=outcome.span[1])
                else:
                    log("exec_claim_stripped", command=outcome.command,
                        severity="error", reason=outcome.reason,
                        span_start=outcome.span[0], span_end=outcome.span[1])
            # ONE counted row per turn — the six fields the spec names. Absent
            # claims are 0 here, not missing: a reader must not infer.
            log("exec_claim_guard",
                exec_claims_seen=seen, exec_claim_proved=proved,
                exec_claim_stripped=stripped, exec_claim_replaced=replaced,
                exec_conclusion_dropped=conclusions,
                exec_guard_chars_from=len(text),
                exec_guard_chars_to=len(new_body))
        except Exception:  # noqa: BLE001 — telemetry never breaks delivery
            pass
    return outcomes, new_body, changed, failed_turn


# ---------------------------------------------------------------------------
# Body rewrite
# ---------------------------------------------------------------------------

def apply_guard(body: str, session_id: str, db_path: Optional[str] = None,
                log: Optional[Callable[..., None]] = None) -> PhantomResult:
    """Strip / correct unproved claims. Two classes, one entry point.

    CLASS 1 (write): a claim of a completed write to USER.md / MEMORY.md / a
    profile file requires a same-turn tool row proving the write landed.

    CLASS 2 (execution, P31-EXEC-01): a claim that a command ran and printed
    something requires a same-turn tool row for that command. Proved claims are
    untouched; a contradicted claim is REPLACED by the real output quoted from
    the row; an unrun claim is STRIPPED. A fenced block with no prompt / exit /
    test-result marker is a PROPOSAL and never reaches the execution pass at
    all — that is the C1 control.

    Never raises. Callers deliver the returned body.
    """
    text = body if isinstance(body, str) else ""
    if not text.strip() or not str(session_id or ""):
        return PhantomResult(text)
    try:
        claims: List[ClaimOutcome] = []
        current = text
        changed = False
        failed_turn = False
        exec_claims: List[ExecOutcome] = []
        pending: List[str] = []
        for line in text.split("\n"):
            if not any(_is_claim_sentence(p) for p in _SENT_SPLIT_RE.split(line)):
                continue
            for part in _SENT_SPLIT_RE.split(line):
                if _is_claim_sentence(part):
                    pending.extend(_claim_targets(part))
        if pending:
            writes = read_turn_writes(session_id, db_path)
            outcomes = [_classify(t, writes) for t in pending]
            claims.extend(outcomes)
            out_lines: List[str] = []
            for line in text.split("\n"):
                parts = _SENT_SPLIT_RE.split(line)
                if not any(_is_claim_sentence(p) for p in parts):
                    out_lines.append(line)
                    continue
                kept: List[str] = []
                replaced_failure = False
                for part in parts:
                    if not _is_claim_sentence(part):
                        kept.append(part)
                        continue
                    part_outcomes = [_classify(t, writes) for t in _claim_targets(part)]
                    if any(o.state == PROVED for o in part_outcomes):
                        kept.append(part)
                        continue
                    changed = True
                    failed = next((o for o in part_outcomes if o.state == FAILED), None)
                    if failed is not None:
                        if not replaced_failure:
                            kept.append(_failure_line(failed.target, failed, writes))
                            replaced_failure = True
                    # NEVER: the sentence is fabricated — drop it entirely.
                new_line = " ".join(p for p in kept if str(p).strip())
                if new_line.strip():
                    out_lines.append(new_line)
            current = "\n".join(out_lines).strip("\n")
            if not current.strip():
                current = EMPTY_BODY_NOTICE
                failed_turn = True
            for o in claims:
                if log is not None:
                    try:
                        if o.state == PROVED:
                            log("memory_write_claim_proved", target=o.target,
                                tool_row=o.row_id, reason=o.reason)
                        elif o.state == FAILED:
                            log("memory_write_claim_failed", target=o.target,
                                tool_row=o.row_id, severity="warn",
                                reason=o.reason, surfaced=1)
                        else:
                            log("phantom_write_stripped", target=o.target,
                                severity="error", reason=o.reason,
                                fabricated=1)
                    except Exception:  # noqa: BLE001 — telemetry never breaks delivery
                        pass
            if failed_turn and log is not None:
                try:
                    log("phantom_write_turn_failed", severity="error", turn_failed=1)
                except Exception:  # noqa: BLE001
                    pass

        # ---- CLASS 2: execution provenance, on the class-1 result ----------
        # Sequential, never merged: a body may carry both, and the write class's
        # rewrite must not be re-parsed as an execution claim (its failure line
        # is prose, not a transcript). Each pass keeps its own outcomes.
        exec_outcomes, exec_body, exec_changed, exec_failed = _apply_exec_guard(
            current, session_id, db_path, log)
        if exec_outcomes:
            exec_claims.extend(exec_outcomes)
        if exec_changed:
            current = exec_body
            changed = True
        if exec_failed:
            failed_turn = True

        return PhantomResult(current, changed, tuple(claims), failed_turn,
                             tuple(exec_claims))
    except Exception:  # noqa: BLE001 — a guard must never break a turn
        logger.debug("phantom write guard error", exc_info=True)
        return PhantomResult(text)
