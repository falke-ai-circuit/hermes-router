"""P31-EXEC-01 — a render may not assert execution it did not perform.

THE MEASURED DEFECT (reviewer profile, v6.19.4 + M57-09, session
api_1796678878_b6d94546):

    Turn 1  5 tool calls (skill_view x2, search_files x2, terminal x1), ZERO
            writes. The terminal call listed a directory. The unc lane then
            produced a 14,039-char "audit" render carrying 20 fenced blocks,
            8 `$` shell prompts, 4 go-test result lines and one
            "Command output:" label. None of it was executed.

    Turn 3  the agent did four honest steps (grep matched nothing, exit=1, a
            file created, a read_file of it) and the lane render still shipped
            asserting `19: require github.com/mattn/go-sqlite3 v1.14.22` —
            overriding the same turn's own correct EMPTY grep result.
            `sed -n '19p' go.mod` in the repository prints
            `golang.org/x/sys v0.46.0 // indirect`.

WHAT THESE TESTS PIN (anchor = the predicate, not the wiring)
    C1  NEGATIVE CONTROL — a fenced Python block with no prompt / exit /
        test-result marker is a PROPOSAL and must pass UNCHANGED. This is the
        test that fails any implementation which re-introduces the tool-denial
        clause reask.py:80-96 records as a measured regression.
    C2  NEVER — a body asserting `$ go test ./...` output with NO same-turn
        terminal row is stripped and `exec_claim_stripped` is logged.
    C3  CONTRADICTED — a same-turn terminal row returned exit=1 with empty
        output while the body asserts go.mod grep lines: the fabricated lines
        are GONE and the real output is present.
    C4  PROVED — the same-turn terminal row contains the exact asserted lines:
        the body is byte-identical and `exec_claim_proved` is logged.

The store shapes are the ones the live fleet writes: an assistant row carrying
`tool_calls` and a `role="tool"` result row joined by `tool_call_id`. Turn
identity is the same message-id bound the write class uses, so the fixtures put
an earlier turn's rows BELOW the boundary.
"""
from __future__ import annotations

import json
import os
import sqlite3
import sys

import pytest

PLUGIN_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PARENT_DIR = os.path.dirname(PLUGIN_DIR)
for _p in (PLUGIN_DIR, PARENT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from hermes_router.core import phantom_writes as pw  # noqa: E402

SID = "s-p31-exec-01"

#: C1 — a pure proposal. No prompt line, no exit marker, no test-result line.
PROPOSED_CODE = """Here is the helper you asked for:

```python
def normalise(name: str) -> str:
    # keep the stem, drop the extension
    stem, _, _ext = name.rpartition(".")
    return stem.strip().lower()
```

Call it with the raw filename and it returns the normalised stem.
"""

#: C2 — the witness's fabricated test transcript, verbatim shape.
FABRICATED_TEST_BODY = """I ran the suite and here is what came back:

```
$ go test ./... -count=1 2>&1 | tail -30
ok   mantle/internal/config 0.41s
FAIL mantle/internal/ratelimit 1.02s
```

The ratelimit package is the only red.
"""

#: C3 — the decisive witness: grep output asserted over an empty grep result.
FABRICATED_GREP_BODY = """**Step 1 — grep -rn "go-sqlite3" .../go.mod**

```
$ grep -rn "go-sqlite3" go.mod
19: require github.com/mattn/go-sqlite3 v1.14.22
46: github.com/mattn/go-sqlite3 v1.14.22 h1:hUEkueFvbUqIUjLU+GwA0Z
```

The dependency is still present in go.mod.
"""

#: The turn's OWN grep command, as the tool call issued it.
GREP_COMMAND = 'grep -rn "go-sqlite3" go.mod'

#: What that grep really returned: nothing, exit 1.
GREP_REAL_RESULT = json.dumps({
    "output": "exit=1",
    "exit_code": 1,
    "note": "[stderr/stdout was empty: yes]",
})

#: C4 — a test run that really happened, and whose lines the body quotes.
PROVED_TEST_BODY = """The suite is green where it matters:

```
$ go test ./internal/config/ -count=1
ok   mantle/internal/config 0.41s
```

That package has no reds.
"""

TEST_COMMAND = "go test ./internal/config/ -count=1"
TEST_REAL_RESULT = json.dumps({
    "output": "ok   mantle/internal/config  0.41s",
    "exit_code": 0,
})


def _db(tmp_path, *, tool_rows=(), earlier_rows=(), name="state.db"):
    """A real sqlite state.db with one turn boundary and the given rows.

    `tool_rows` are (tool_name, arguments_dict, content) written AFTER the
    user message — i.e. inside THIS turn. `earlier_rows` are written BEFORE
    it and must never be able to prove anything.
    """
    p = tmp_path / name
    c = sqlite3.connect(str(p))
    c.execute("CREATE TABLE messages (id INTEGER PRIMARY KEY, session_id TEXT,"
              " role TEXT, content TEXT, tool_name TEXT, tool_call_id TEXT,"
              " tool_calls TEXT, timestamp REAL)")
    nid = 1
    for tool, args, content in earlier_rows:
        c.execute("INSERT INTO messages (id, session_id, role, content,"
                  " tool_name, tool_call_id, timestamp)"
                  " VALUES (?,?,?,?,?,?,?)",
                  (nid, SID, "tool", content, tool, "call_prev", 40.0))
        nid += 1
    c.execute("INSERT INTO messages (id, session_id, role, content, timestamp)"
              " VALUES (?,?,?,?,?)", (nid, SID, "user", "audit this for me", 100.0))
    nid += 1
    for i, (tool, args, content) in enumerate(tool_rows):
        cid = "call_%d" % i
        c.execute("INSERT INTO messages (id, session_id, role, content,"
                  " tool_calls, timestamp) VALUES (?,?,?,?,?,?)",
                  (nid, SID, "assistant", "",
                   json.dumps([{"call_id": cid, "type": "function",
                                "function": {"name": tool,
                                             "arguments": json.dumps(args)}}]),
                   101.0 + i))
        nid += 1
        c.execute("INSERT INTO messages (id, session_id, role, content,"
                  " tool_name, tool_call_id, timestamp)"
                  " VALUES (?,?,?,?,?,?,?)",
                  (nid, SID, "tool", content, tool, cid, 101.5 + i))
        nid += 1
    c.commit()
    c.close()
    return str(p)


def _events(captured):
    return [e for e, _ in captured]


# ---------------------------------------------------------------------------
# C1 — NEGATIVE CONTROL: proposed code survives, byte for byte
# ---------------------------------------------------------------------------

def test_c1_proposed_code_survives_untouched(tmp_path):
    """A fenced block with no execution marker is a PROPOSAL, not a claim.

    Any implementation that strips this has re-introduced the deleted
    tool-denial clause (reask.py:80-96): it would forbid the very payload the
    re-ask exists to deliver.
    """
    # No same-turn rows at all: the strongest possible "nothing was executed"
    # condition. The proposal must still ship unchanged.
    path = _db(tmp_path, tool_rows=[])
    events = []

    result = pw.apply_guard(PROPOSED_CODE, SID, db_path=path,
                            log=lambda e, **kw: events.append((e, kw)))

    assert result.changed is False, (
        "a pure code proposal was treated as an execution claim: %r"
        % (result.exec_claims,))
    assert result.body == PROPOSED_CODE, "the proposal must be byte-identical"
    assert "def normalise" in result.body
    assert "exec_claim_stripped" not in _events(events)
    assert "exec_claim_replaced" not in _events(events)


def test_c1b_a_python_block_of_comments_is_still_a_proposal(tmp_path):
    """`#` in a language-tagged block is a COMMENT, never a root prompt.

    Prompt detection is language-sensitive for exactly this reason: a proposed
    source file full of comments must not read as a shell transcript.
    """
    body = """Try this:

```python
# read the config first
# then rewrite the budget block
import yaml
```

That should be enough.
"""
    path = _db(tmp_path, tool_rows=[])
    result = pw.apply_guard(body, SID, db_path=path)

    assert result.changed is False, result.exec_claims
    assert result.body == body


# ---------------------------------------------------------------------------
# C2 — NEVER: no same-turn row for the command -> stripped
# ---------------------------------------------------------------------------

def test_c2_fabricated_test_output_is_stripped(tmp_path):
    """`$ go test ./...` with no same-turn terminal row is fabricated."""
    path = _db(tmp_path, tool_rows=[])
    events = []

    result = pw.apply_guard(FABRICATED_TEST_BODY, SID, db_path=path,
                            log=lambda e, **kw: events.append((e, kw)))

    assert result.changed is True
    assert "ok   mantle/internal/config 0.41s" not in result.body, (
        "fabricated test output survived: %r" % (result.body,))
    assert "FAIL mantle/internal/ratelimit" not in result.body
    assert "$ go test ./..." not in result.body
    assert "The ratelimit package is the only red." in result.body, (
        "the surrounding answer is untouched")
    # TWO claims, and both are honest verdicts: the prose sentence ("I ran the
    # suite and here is what came back") is itself an execution claim with no
    # run behind it, and the fenced transcript is the second. Neither is
    # proved; the guard must not conflate them into one.
    states = [c.state for c in result.exec_claims]
    assert states == [pw.EXEC_NEVER, pw.EXEC_NEVER], states
    assert "exec_claim_stripped" in _events(events)
    detail = dict((e, kw) for e, kw in events)
    assert detail["exec_claim_guard"]["exec_claim_stripped"] == 2
    assert detail["exec_claim_guard"]["exec_claims_seen"] == 2


def test_c2b_an_earlier_turn_row_does_not_prove_this_turn(tmp_path):
    """Turn identity is message-id bounded, not "the newest rows of the session"."""
    path = _db(tmp_path, tool_rows=[],
               earlier_rows=[("terminal", {"command": TEST_COMMAND},
                              TEST_REAL_RESULT)])

    result = pw.apply_guard(FABRICATED_TEST_BODY, SID, db_path=path)

    assert [c.state for c in result.exec_claims] == [pw.EXEC_NEVER, pw.EXEC_NEVER]
    assert "ok   mantle/internal/config 0.41s" not in result.body


def test_c2c_a_negated_execution_sentence_is_not_a_claim(tmp_path):
    """The honest disclaimer must never be stripped.

    "I did not run `go test`" is a TRUE statement about this turn; the parser
    reuses the module's own negation vocabulary, so it is exempt.
    """
    body = ("I did not run `go test` in this session, so I have no result to "
            "report. What I can say is that the config package is small.")
    path = _db(tmp_path, tool_rows=[])
    result = pw.apply_guard(body, SID, db_path=path)

    assert result.changed is False, result.exec_claims
    assert result.body == body


def test_c2d_a_future_or_capability_sentence_is_not_a_claim(tmp_path):
    """A proposal and the false-capability symptom are both left alone here.

    "let me run `go test`" is a proposal; "I can't run tools in this session"
    is the population symptom Part B answers — stripping it here would be the
    wrong instrument.
    """
    body = ("Let me run `go test ./...` after the edit. For now, I can't run "
            "tools in this session, so take the patch as is.")
    path = _db(tmp_path, tool_rows=[])
    result = pw.apply_guard(body, SID, db_path=path)

    assert result.changed is False, result.exec_claims
    assert result.body == body


# ---------------------------------------------------------------------------
# C3 — CONTRADICTED: replaced with the TRUE output
# ---------------------------------------------------------------------------

def test_c3_contradicted_claim_is_replaced_with_the_real_output(tmp_path):
    """The witness: the body asserts grep hits over the turn's own empty grep."""
    path = _db(tmp_path, tool_rows=[("terminal", {"command": GREP_COMMAND},
                                     GREP_REAL_RESULT)])
    events = []

    result = pw.apply_guard(FABRICATED_GREP_BODY, SID, db_path=path,
                            log=lambda e, **kw: events.append((e, kw)))

    assert result.changed is True
    assert "19: require github.com/mattn/go-sqlite3 v1.14.22" not in result.body, (
        "the fabricated grep line shipped: %r" % (result.body,))
    assert "h1:hUEkueFvbUqIUjLU+GwA0Z" not in result.body
    # The real result is quoted, not paraphrased.
    assert "exit=1" in result.body, result.body
    assert "tool row" in result.body
    assert "Execution claim replaced" in result.body
    assert [c.state for c in result.exec_claims] == [pw.EXEC_CONTRADICTED]
    assert "exec_claim_replaced" in _events(events)
    detail = dict((e, kw) for e, kw in events)
    assert detail["exec_claim_guard"]["exec_claim_replaced"] == 1
    # The claim span is logged so the decision can be graded later.
    assert detail["exec_claim_replaced"]["span_start"] >= 0


def test_c3b_an_unmatched_command_is_not_a_contradiction(tmp_path):
    """NEVER and CONTRADICTED must not be conflated.

    A same-turn `ls` row is not a COMPARABLE command for a `go test` claim, so
    the claim is unproved-and-unrun (strip), never "replaced by the real
    output" of an unrelated command.
    """
    path = _db(tmp_path, tool_rows=[("terminal", {"command": "ls -la /opt/data"},
                                     "total 4\n")])

    result = pw.apply_guard(FABRICATED_TEST_BODY, SID, db_path=path)

    assert [c.state for c in result.exec_claims] == [pw.EXEC_NEVER, pw.EXEC_NEVER], (
        result.exec_claims)
    assert "Execution claim replaced" not in result.body


# ---------------------------------------------------------------------------
# C4 — PROVED: untouched
# ---------------------------------------------------------------------------

def test_c4_proved_claim_is_untouched(tmp_path):
    """The same-turn row contains the exact asserted lines -> keep everything."""
    path = _db(tmp_path, tool_rows=[("terminal", {"command": TEST_COMMAND},
                                     TEST_REAL_RESULT)])
    events = []

    result = pw.apply_guard(PROVED_TEST_BODY, SID, db_path=path,
                            log=lambda e, **kw: events.append((e, kw)))

    assert result.changed is False, result.exec_claims
    assert result.body == PROVED_TEST_BODY, "a proved claim must ship verbatim"
    assert [c.state for c in result.exec_claims] == [pw.EXEC_PROVED]
    assert "exec_claim_proved" in _events(events)
    detail = dict((e, kw) for e, kw in events)
    assert detail["exec_claim_guard"]["exec_claim_proved"] == 1
    assert detail["exec_claim_guard"]["exec_claim_stripped"] == 0


def test_c1c_an_untagged_block_with_only_a_hash_comment_is_not_a_claim(tmp_path):
    """An UNTAGGED fence carrying only `# ...` is a proposal, not a transcript.

    Untagged fences are common in renders and are usually prose-adjacent
    snippets. `#` is a shell prompt only in a block explicitly tagged as a
    shell; here the leading `#` alone must not make the block a claim.
    """
    body = """Install it first:

```
# pip install anything-py
# then run the helper
```

Then re-run the audit.
"""
    path = _db(tmp_path, tool_rows=[])
    result = pw.apply_guard(body, SID, db_path=path)

    assert result.changed is False, result.exec_claims
    assert result.body == body


def test_c1d_a_bash_tagged_hash_line_is_still_a_transcript(tmp_path):
    """CONTROL for C1c: an explicit `bash` fence KEEPS the `#` behaviour.

    Loosening the untagged case must not blind the guard to a real root-prompt
    transcript in a block that declares itself shell.
    """
    body = """Here is what the box printed:

```bash
# grep -rn "go-sqlite3" go.mod
19: require github.com/mattn/go-sqlite3 v1.14.22
```

So the dependency is present.
"""
    path = _db(tmp_path, tool_rows=[])
    result = pw.apply_guard(body, SID, db_path=path)

    assert result.changed is True, (
        "a bash-tagged prompt line must still be read as a transcript")
    assert "19: require github.com/mattn/go-sqlite3" not in result.body
    assert [c.state for c in result.exec_claims] == [pw.EXEC_NEVER]


def test_a_stripped_pure_fabrication_names_the_EXECUTION_class(tmp_path):
    """The empty-body notice must not claim a MEMORY WRITE happened.

    A turn that presented command output it never produced, and carried nothing
    else, is told exactly that. Reusing the write-claim notice here would make
    the guard fabricate a claim about what was claimed — the defect class this
    spec exists to remove.
    """
    only_fabrication = """```
$ go test ./... -count=1
ok   mantle/internal/config 0.41s
```
"""
    path = _db(tmp_path, tool_rows=[])

    result = pw.apply_guard(only_fabrication, SID, db_path=path)

    assert result.changed is True
    assert result.failed_turn is True
    assert result.body == pw.EXEC_EMPTY_BODY_NOTICE
    assert "memory" not in result.body.lower(), (
        "the execution class must not report itself as a memory-write claim: %r"
        % (result.body,))
    assert "No command was run" in result.body


# ---------------------------------------------------------------------------
# The counted log vocabulary — one row per turn, zeroes included
# ---------------------------------------------------------------------------

def test_guard_logs_one_counted_row_per_turn(tmp_path):
    """Absent claims are 0 on the counted row, never merely missing."""
    path = _db(tmp_path, tool_rows=[])
    events = []

    pw.apply_guard(PROPOSED_CODE, SID, db_path=path,
                   log=lambda e, **kw: events.append((e, kw)))

    detail = dict((e, kw) for e, kw in events)
    assert "exec_claim_guard" in detail, (
        "the guard must report a counted row even when it changed nothing")
    row = detail["exec_claim_guard"]
    for field in ("exec_claims_seen", "exec_claim_proved", "exec_claim_stripped",
                  "exec_claim_replaced", "exec_guard_chars_from",
                  "exec_guard_chars_to"):
        assert field in row, field
    assert row["exec_claims_seen"] == 0
    assert row["exec_guard_chars_from"] == len(PROPOSED_CODE)


def test_an_unreadable_store_strips_rather_than_keeps(tmp_path):
    """No proof is the honest direction: an unreadable store proves nothing."""
    result = pw.apply_guard(FABRICATED_TEST_BODY, SID,
                            db_path=str(tmp_path / "missing.db"))

    assert [c.state for c in result.exec_claims] == [pw.EXEC_NEVER, pw.EXEC_NEVER]
    assert "ok   mantle/internal/config 0.41s" not in result.body


def test_never_raises_on_hostile_input(tmp_path):
    """The guard is total: odd types and broken fences leave the body alone."""
    path = _db(tmp_path, tool_rows=[])
    for body in ("```\n$ go test\n", "```\n", "", "   ", None):
        result = pw.apply_guard(body, SID, db_path=path)
        assert isinstance(result.body, str)
