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
import re
import sqlite3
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


# ---------------------------------------------------------------------------
# Parsing — claim vs proposal
# ---------------------------------------------------------------------------

def _norm(text: Any) -> str:
    return " ".join(str(text or "").split()).lower()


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
            if not s or not _PROSE_EXEC_RE.search(s):
                continue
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
    claims.sort(key=lambda c: c.span[0])
    return claims


# ---------------------------------------------------------------------------
# Verification — same turn, distinctive tokens only
# ---------------------------------------------------------------------------

def _verify_exec_claim(claim: ExecutionClaim, rows: Sequence[ExecRow]) -> ExecOutcome:
    """PROVED / CONTRADICTED / NEVER for one claim against this turn's rows."""
    toks = _distinct_tokens(claim.command)
    wanted = [_norm(line) for line in claim.out_lines if _distinctive_line(line)]
    comparable: List[ExecRow] = []
    for row in rows:
        cmd_norm = _norm(row.command)
        cont_norm = _norm(row.content)
        is_comp = bool(toks) and any(t in cmd_norm for t in toks)
        if is_comp:
            comparable.append(row)
            if wanted and any(line in cont_norm for line in wanted):
                return ExecOutcome(EXEC_PROVED, claim.command, row.row_id,
                                   "output_line_in_same_turn_row", claim.span)
    if comparable:
        newest = comparable[-1]
        return ExecOutcome(EXEC_CONTRADICTED, claim.command, newest.row_id,
                           "claimed_lines_absent_from_tool_row", claim.span)
    # No comparable command: a row may still PROVE the claim by its CONTENT
    # (the same output was produced by a row whose command text differs).
    if wanted:
        for row in rows:
            cont_norm = _norm(row.content)
            if any(line in cont_norm for line in wanted):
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
            if not any(tok in low for tok in subject_tokens):
                continue
            if not _CONCLUSION_MARKER_RE.search(s):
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
