unit: P31-169M
owner: coder
sha: e70cacbc2cb87e61aaf62617ee078d1f77603b0d (branch main, merged to main: yes, pushed: yes)
suite: focused TestP31169 3 PASS / 0 fail exit 0; ./... 1450 pass / 0 fail exit 0 (12 pkg pass, 5 skip); arithmetic 1449 + 1 added test = 1450; vet exit 0
reviewed_by: reviewer
verdict: NEEDS-REVIEW
verdict_sha_of_head: e70cacbc2cb87e61aaf62617ee078d1f77603b0d
open: deploy of P31-169 named as a later unit (not done here)

# P31-169M — land p31-169 on main

Repo: /opt/data/workspace-operative/probe (origin github.com/falke-ai-circuit/probe.git)

## M1 MERGE — fast-forward, no conflict

`git fetch origin`: origin/main = 7eb4cb6 (= merge base, equals p31-169's base).
`git merge-base --is-ancestor origin/main p31-169` → exit 0 (origin/main is an ancestor of
p31-169), so per the cell the merge was a fast-forward of main onto p31-169:

    git merge --ff-only e70cacb
    Updating 7eb4cb6..e70cacb
    Fast-forward
    ...
    9 files changed, 984 insertions(+), 480 deletions(-)

No conflict; no reviewed diff changed. `git push origin main` → 7eb4cb6..e70cacb main -> main.

## M2 VERIFY at merge head — PASS

Toolchain: go1.23.12 (GOROOT=/opt/data/sdk/go1.23.12, GOFLAGS=-mod=vendor). No go1.25-stock run.

- focused `go test ./internal/server -run TestP31169 -count=1 -v` → 3 PASS (LiveButFramelessIsACandidate,
  StoppedStreamLateFrameDropsOut, LegacyFallbackTombstoneGuard) / 0 fail, exit 0.
- `go vet ./...` → exit 0.
- `go test -json -count=1 -timeout 900s ./...` → exit 0; 1450 test-level passes, 0 fail,
  12 packages pass, 5 package skip, 0 package fail. Arithmetic: 1449 (prior reviewed suite) +
  1 added test (P31-169F tombstone guard) = 1450.

## M3 RECORD

- merge head sha: e70cacbc2cb87e61aaf62617ee078d1f77603b0d
- parent sha: b293602ddfcd7eb87ff5385efa2732c3c1d0f0e4 (single parent; fast-forward of p31-169)
- `git log --oneline -3 origin/main`:
  - e70cacb P31-169F: test latestStreamFrame legacy-fallback tombstone guard (F1)
  - b293602 P31-169: stream-frame 409 predicate is liveness (not stored-frame) and the UI answers it once without capturing
  - 7eb4cb6 P31-171: non-X11 capture reaches platform CaptureDisplay; stream gate matches frame backend

No deploy, no host change, no other branch touched.
