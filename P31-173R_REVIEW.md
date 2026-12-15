```
unit: P31-173R
owner: reviewer
sha: 48233e8b5096bf01c19bf522f4e839fe8165b0e5 (branch p31-173, not merged; origin/main 592f953)
suite: focused 4/4 tests exit 0 each (-count=1) + combined 4 pass / 0 fail exit 0; ./internal/server/ exit 0 (287.471s); ./... 1263 pass / 0 fail / 12 skip = 1275 top-level exit 0, 12 ok + 5 no-test = 17 pkgs (= go list 17); vet exit 0
reviewed_by: reviewer
verdict: PASS
verdict_sha_of_head: 48233e8b5096bf01c19bf522f4e839fe8165b0e5
open: none blocking — merge 48233e8 to main; pre-existing gofmt drift in agent.go is not from this commit
```

# P31-173R — re-gate: four log-line waits replaced by the in-memory PolicyRefusal latch

Reviewed artefact: `/opt/data/tmp/probe123/P31/P31-173_LOGWAIT.md` (sha256 722d81d2b5dd…).
Subject: `48233e8b5096bf01c19bf522f4e839fe8165b0e5` on branch `p31-173` (parent / origin/main
`592f953f27cd290468148a9d02b9bf5c56699da3`). Worktree `/opt/data/tmp/probe123/wt/p31-173`
detached at 48233e8, clean before and after my runs.

RECIPIENT EXPERIENCE: I ran the four focused cells, the server package and the full suite at
48233e8 in the pinned worktree, then reproduced the forced-false mutant in a separate detached
sibling worktree (`/opt/data/tmp/probe123/wt-p31-173-mut`, removed after use), and re-ran the
direct cell green after reverting. Environment for every run: `GOROOT=/opt/data/sdk/go1.23.12`,
`PATH=/opt/data/sdk/go1.23.12/bin:$PATH`, `GOFLAGS=-mod=vendor` (`go version go1.23.12
linux/amd64`). Raw logs: `/tmp/focus_*.log`, `/tmp/mut_direct.log`, `/tmp/restored_direct.log`,
`/tmp/p31-173_server.log`, `/tmp/p31-173_all.log`, `/tmp/p31-173_vet.log`.

SHAPE reuse internal/agent/agent.go:policyRefusalLine — the latch is written in the existing
refusal branch of `handleCommand` (agent.go:1011-1019) from the same `env.Error.Code` the
existing flags use; no second classifier and no new call path. The two new fields
(`policyRefusalCode`, `policyRefusalCodeTerminal`, agent.go:299,304) are a deliberate parallel
of the transient pair `policyRefused`/`policyRefusalTerminal` (agent.go:288,293) with a
different lifetime: the transient pair is cleared by `takePolicyRefused` (agent.go:991-992),
the latch is never cleared. Both are written together under `a.mu` at one site, so they cannot
diverge today; noted non-blocking.

## V1 — CODE — PASS

Committed blob at 48233e8, `internal/agent/agent.go`:

- fields (lines 294-304): `policyRefusalCode string` and `policyRefusalCodeTerminal bool`.
- accessor (lines 995-1006):

      func (a *Agent) PolicyRefusal() (code string, terminal bool) {
          a.mu.Lock()
          defer a.mu.Unlock()
          return a.policyRefusalCode, a.policyRefusalCodeTerminal
      }

- write site, `handleCommand` (lines 1011-1019):

      if line, ok := policyRefusalLine(env); ok {
          log.Printf("%s", line)
          a.mu.Lock()
          a.policyRefused = true
          a.policyRefusalTerminal = protocol.IsTerminalRefusalCode(env.Error.Code)
          a.policyRefusalCode = env.Error.Code
          a.policyRefusalCodeTerminal = a.policyRefusalTerminal
          a.mu.Unlock()
          return
      }

Read-only: the accessor has no clear and no writer other than 1016/1017 — `grep -rn
"policyRefusalCode" internal/ --include=*.go` returns only lines 299, 300 (comment), 304,
1005 (read), 1016, 1017 (write). Cleared: never; `takePolicyRefused` (agent.go:986-994) still
clears only `policyRefused`/`policyRefusalTerminal`. Races: none found — `a.mu` is a
`sync.Mutex` (agent.go:279); all four writes and the read hold it; the latch is written on the
same locked branch as the existing flags. `go vet ./...` exit 0.

Minimum exported surface: one method, returning the (code, terminal) pair the cross-package
server tests need. `internal/server` is a different package, so an exported accessor is
unavoidable, and no existing accessor answers "which code, which class" without consuming
it (`takePolicyRefused` clears and drops the code). No second method added.

## V2 — FOUR WAITS — PASS

All four waits gate on `p31122PolicyRefusal(...)` (helper at
`internal/server/p31122_seal_refusal_test.go:93`, reads `a.PolicyRefusal()`), and the
operator-log assertions directly after each wait are unchanged from 592f953. Committed-blob
line numbers (the brief's 202/279/140/252 are the pre-change base-blob offsets; the waits
moved a few lines when the old loops were replaced):

| cell | wait line | predicate | log assertion kept |
|---|---|---|---|
| `TestP31122_DirectRevokedAgentToldUnderE2E` | p31122_seal_refusal_test.go:211-213 | `p31122PolicyRefusal(a, RefusalAgentRevoked, false)` | :214 `sink.contains("[policy] admission refused")` |
| `TestP31122_RelayedRevokedAgentToldUnderE2E` | p31122_seal_refusal_test.go:283-285 | `p31122PolicyRefusal(a, RefusalAgentRevoked, false)` | :286 `sink.contains("[policy] admission refused")` |
| `TestP31122S_RelayedL3LiveRefusalReadableAndLinkSurvives` | p31122s_l3_refusal_test.go:137-139 | `p31122PolicyRefusal(rig.a, RefusalAgentRevoked, false)` | :141 `strings.Contains(logs.String(), "[policy] admission refused")` |
| `TestP31122S_KeylessRelayedPeerGetsPlaintextRefusal` | p31122s_l3_refusal_test.go:243-245 | `p31122PolicyRefusal(a, "E2E_KEY_REQUIRED", true)` | :247 `strings.Contains(s, "[policy] terminal refusal")` |

The waits are no longer string-coupled: they read the in-memory latch the refusal branch sets,
and the following assertions still measure the operator output. `log.Printf` at agent.go:1010
precedes the latch write, so the latch being set implies the line was emitted.

## V3 — FORCED-FALSE — PASS

Detached sibling worktree at 48233e8, `PolicyRefusal()` body changed to `return "", false`
(one-line edit in `internal/agent/agent.go`), then:

    go test ./internal/server -run '^TestP31122_DirectRevokedAgentToldUnderE2E$' -count=1
    --- FAIL: TestP31122_DirectRevokedAgentToldUnderE2E (10.29s)
        p31122_seal_refusal_test.go:211: timed out after 10s waiting for the agent's read path to classify FORWARD_AGENT_REVOKED as an admission refusal on the direct leg
    FAIL github.com/falke-ai-circuit/probe/internal/server 10.290s
    exit=1

Restored (`git checkout -- internal/agent/agent.go`, `git status --porcelain` empty) and
re-ran the same cell: `ok github.com/falke-ai-circuit/probe/internal/server 0.317s`, exit 0.
The mutation worktree was then removed (`git worktree remove`); the reviewed worktree shows
only `48233e8` in `git worktree list` and is clean.

## V4 — SUITE — PASS

Under go1.23.12 / `GOFLAGS=-mod=vendor` at 48233e8:

- focused, each `-count=1`:
  - `TestP31122_DirectRevokedAgentToldUnderE2E` exit 0 (0.296s)
  - `TestP31122_RelayedRevokedAgentToldUnderE2E` exit 0 (0.345s)
  - `TestP31122S_RelayedL3LiveRefusalReadableAndLinkSurvives` exit 0 (0.442s)
  - `TestP31122S_KeylessRelayedPeerGetsPlaintextRefusal` exit 0 (0.320s)
- combined four-test `-v` run: exit 0, `4` `--- PASS`, `0` `--- FAIL`, `ok … 1.343s`
- `go test ./internal/server/ -count=1` exit 0 (`ok … 287.471s`)
- `go test ./... -count=1 -v` exit 0: `1263` `--- PASS` + `0` `--- FAIL` + `12` `--- SKIP`
  = 1275 top-level results; `12` ok lines + `5` `[no test files]` = 17 packages =
  `go list ./... | wc -l` (17); zero `^FAIL` lines. Matches the producer's arithmetic
  (1263/0/12, 12+5=17).
- `go vet ./...` exit 0, no output.
- `gofmt -l` flags `internal/agent/agent.go`, but the same flag fires on the base blob
  592f953 (`git show 592f953:internal/agent/agent.go` → `gofmt -l` non-empty; the diff is
  import order / struct-comment alignment across the file). Pre-existing, not introduced by
  this commit; the added lines are gofmt-clean. Non-blocking.

## V5 — VERDICT + merge decision — PASS

- No production behaviour change beyond setting the two latch fields: `git show --stat
  48233e8` touches 3 files; the only non-test file is `internal/agent/agent.go` (+25 lines:
  comments, 2 fields, 1 accessor, 2 assignments). `grep -rn "PolicyRefusal" --include=*.go`
  finds no non-test caller of the accessor, so the new fields are written but unread in
  production; no branch, timer, retry or network behaviour is modified. This is shown from
  the diff and the grep, not asserted.
- Merge decision: PASS — merge 48233e8 to main. It closes F3 from P31-170R (log-line
  coupling) without weakening the cells: forced-false still reds the direct leg at the same
  line, the operator-log assertions remain, and the full suite is green with counts matching
  the producer.

## Hostile attacks tried

1. *A latch that is never cleared makes the wait pass on stale state.* Checked the four
   cells: each constructs its own agent per test (fresh `agent.Agent` in the direct/relayed
   and L3 cells; `rig.a` in the L3 rig), so there is no prior classification to inherit. The
   latch is only ever written on the refusal branch of `handleCommand` (agent.go:1011), so
   the observed `(code, terminal)` can only come from an actual refusal envelope classified
   through `policyRefusalLine`. The forced-false mutant reds the cell, proving the wait is
   load-bearing.
2. *The accessor races with the reconnect loop's clear.* The clear only touches
   `policyRefused`/`policyRefusalTerminal` under `a.mu` (agent.go:986-994); `PolicyRefusal`
   reads under the same `a.mu` (agent.go:1002-1006). `go vet` (copylocks included) exit 0;
   no unlocked access to the new fields exists (grep above).
3. *The log assertion was silently dropped so the wait could pass without output.* The four
   assertions are present directly after each wait (table in V2), unchanged from base;
   `log.Printf` at agent.go:1010 runs before the latch is written.
4. *The pass is only the coder's counts copied across.* Every number was re-run in my own
   pinned worktree under the brief's toolchain; the arithmetic reconciles (1263+0+12=1275
   top-level; 12 ok + 5 no-test = 17 = go list).

Drift check: request (re-gate 48233e8's four waits + forced-false + suite + merge decision)
→ implementation (3 files, latch in agent.go, waits in the two server test files) →
verification (my own focused/server/full/vet logs + mutant run). No request-drift, no
implementation-drift, no verification-drift.

## Findings

- F1 (non-blocking): the brief's wait line numbers (202/279, 140/252) are base-blob offsets;
  the committed waits sit at p31122_seal_refusal_test.go:211/283 and
  p31122s_l3_refusal_test.go:137/243.
- F2 (non-blocking): the latch pair duplicates the transient pair (see SHAPE line); both are
  written together at one locked site, so they cannot diverge today.
- F3 (non-blocking, pre-existing): `internal/agent/agent.go` is not gofmt-clean at base
  either; this commit does not add new drift.
