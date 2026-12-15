# P31-173M — Land p31-173 48233e8 on main (fast-forward, pushed) and verify at merge head

```
unit: P31-173M
owner: coder
sha: 48233e8b5096bf01c19bf522f4e839fe8165b0e5 (main, origin/main)
suite: focused 4/4 exit 0; ./... 1462 pass / 0 fail / 12 skip exit 0; arithmetic 1462+0+12=1474 cells, 12 ok + 5 no-test = 17 pkgs; vet exit 0; go1.23.12 (GOROOT=/opt/data/sdk/go1.23.12, GOFLAGS=-mod=vendor)
reviewed_by: reviewer
verdict: NEEDS-REVIEW
verdict_sha_of_head: 48233e8b5096bf01c19bf522f4e839fe8165b0e5
open: no new code; deploy of 48233e8 is a separate unit, not done here
```

## M1 — fetch, ancestor check, fast-forward merge, push

Repo `/opt/data/workspace-operative/probe`.

- `git fetch origin` (exit 0): `origin/main = 592f953f27cd290468148a9d02b9bf5c56699da3`.
- `git rev-parse 48233e8` = `48233e8b5096bf01c19bf522f4e839fe8165b0e5`.
- `git merge-base --is-ancestor origin/main 48233e8` exit 0; `git rev-list --count origin/main..48233e8` = 1
  — 48233e8 is a single commit descending from 592f953.
- `git status --porcelain` empty on `main` at 592f953; `git rev-parse HEAD` == `git rev-parse origin/main` checked before the merge.
- `git merge --ff-only 48233e8` → "Fast-forward", exit 0, 3 files changed, 52 insertions(+), 42 deletions(-):
  internal/agent/agent.go, internal/server/p31122_seal_refusal_test.go, internal/server/p31122s_l3_refusal_test.go.
  No merge commit created. No rebase, no force.
- `git push origin main` exit 0: `592f953..48233e8  main -> main`.
- `git fetch origin` re-read: `origin/main = 48233e8b5096bf01c19bf522f4e839fe8165b0e5`.

## M2 — verification at the merge head

Clean worktree `/opt/data/tmp/probe123/wt/p31-173main`, `git checkout --detach origin/main` →
HEAD `48233e8b5096bf01c19bf522f4e839fe8165b0e5`, `git status --porcelain` empty before and after.

Environment: `GOROOT=/opt/data/sdk/go1.23.12`, `PATH=$GOROOT/bin:$PATH`, `GOFLAGS=-mod=vendor`.
`go version` = `go version go1.23.12 linux/amd64`. go1.25-stock not used.

Focused 4/4 (exit 0, `go test ./internal/server -run '<4 names>' -count=1 -v`):
- PASS TestP31122_DirectRevokedAgentToldUnderE2E (0.34s)
- PASS TestP31122_RelayedRevokedAgentToldUnderE2E (2.47s)
- PASS TestP31122S_RelayedL3LiveRefusalReadableAndLinkSurvives (0.79s)
- PASS TestP31122S_KeylessRelayedPeerGetsPlaintextRefusal (0.40s)
- `ok github.com/falke-ai-circuit/probe/internal/server 4.046s`, exit 0.

`go vet ./...` exit 0 (no output).

`go test ./... -count=1 -timeout 900s` exit 0 — log `/opt/data/tmp/probe123/p31_173m_suite.log`
(12 `ok` package lines, internal/server 353.628s, 5 `[no test files]`).

Counts from `go test -json ./... -count=1 -timeout 900s` exit 0, raw
`/opt/data/tmp/probe123/p31_173m_suite.json`:

| shape | exit | pass | fail | skip | cells |
|---|---|---|---|---|---|
| tests (./...) | 0 | 1462 | 0 | 12 | 1474 |
| packages | 0 | 12 ok | 0 | 5 no-test | 17 |

Arithmetic: tests 1462 + 0 + 12 = 1474; packages 12 + 5 = 17.

## M3 — fast-forward cleanliness

The merge was a clean fast-forward: `--ff-only` returned "Fast-forward" with no merge commit, no
conflict, no force and no rebase. Nothing was modified in the probe repo by this unit beyond the
fast-forward (tree byte-identical to the reviewed head 48233e8).

No deploy performed (separate unit). No host touched (balrog-win down).
