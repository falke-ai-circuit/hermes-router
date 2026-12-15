# P31-169V — re-check of F1 (legacy-fallback tombstone guard test) at e70cacb

VERDICT PASS /opt/data/tmp/probe123/P31/P31-169V_REVIEW.md e70cacbc2cb87e61aaf62617ee078d1f77603b0d 1450 test-pass / 12 pkg-ok / 0 fail (go1.23.12 ./... exit 0); focused 3/0/0 exit 0; vet exit 0

unit: P31-169V
owner: reviewer
sha: e70cacbc2cb87e61aaf62617ee078d1f77603b0d (branch p31-169; merged to main: no — merge named as next unit)
suite: focused TestP31169 3 PASS / 0 fail exit 0; ./... 1450 test-pass / 12 pkg pass / 5 skip / 0 fail exit 0; arithmetic 1449 + 1 new = 1450; vet exit 0
reviewed_by: reviewer
verdict: PASS
verdict_sha_of_head: e70cacbc2cb87e61aaf62617ee078d1f77603b0d
open: none blocking; fast-forward merge of p31-169 (b293602..e70cacb) to main named as the next unit — not done here, not deployed

**Commit:** e70cacbc2cb87e61aaf62617ee078d1f77603b0d (parent b293602, base 7eb4cb6 = main)

RECIPIENT EXPERIENCE: ran the real server tests through the mux + websocket at e70cacb
(focused 3 PASS), ran the F1 revert in a detached worktree of e70cacb (new test FAILS at
line 238, exit 1), restored and read the committed test blob, and ran the full JSON suite
+ vet under go1.23.12 (exit 0, 1450 test passes).

SHAPE reuse internal/server/p31169_liveness_predicate_test.go:p31169PollLive (new test reuses p31169PollLive/p31169Streams/p31167 helpers; no production file touched)

## §0 — tree state (two coder children, one commit)

Worktree /opt/data/tmp/probe123/wt/p31-169: `git status --porcelain` empty,
HEAD == origin/p31-169 == e70cacbc2cb87e61aaf62617ee078d1f77603b0d.
`git show --stat e70cacb`: 1 file changed, 63 insertions(+) —
internal/server/p31169_liveness_predicate_test.go. Only one commit on top of b293602.

## V1 — THE TEST COVERS THE GUARD — PASS

Revert-red at e70cacb, in a detached worktree (/opt/data/tmp/probe123/wt/p31-169/wt/p31-169v-mut,
removed after the run; the nested worktree polluted the first suite run's P31-10 allowlist
scan and that run was discarded, see V4). Removed the storedFrameStreamID +
stopped_stream: lookup block in latestStreamFrame (5 lines deleted):

      git diff --stat
       internal/server/stream_frames.go | 5 -----

      go test ./internal/server -run TestP31169 -count=1   (go1.23.12, GOFLAGS=-mod=vendor)
      --- FAIL: TestP31169_LegacyFallbackTombstoneGuard (0.06s)
          p31169_liveness_predicate_test.go:238: bare route served a stopped stream's late frame through the legacy fallback
      FAIL
      FAIL github.com/falke-ai-circuit/probe/internal/server 0.182s
      EXIT=1

Restored / at e70cacb clean:

      --- PASS: TestP31169_LiveButFramelessIsACandidate (0.07s)
      --- PASS: TestP31169_StoppedStreamLateFrameDropsOut (0.07s)
      --- PASS: TestP31169_LegacyFallbackTombstoneGuard (0.07s)
      PASS
      ok github.com/falke-ai-circuit/probe/internal/server 0.203s
      EXIT=0

F1 from P31-169R is closed: the revert that stayed green at b293602 now fails at e70cacb.

## V2 — SCOPE — PASS

`git show --stat e70cacb` and `git diff b293602..e70cacb --name-only` both list exactly
`internal/server/p31169_liveness_predicate_test.go` (+63, -0). No production file changed;
stream_frames.go (predicate and the legacy-fallback tombstone guard) is byte-identical to
the reviewed b293602 (`git diff b293602..e70cacb -- internal/server/stream_frames.go` is empty).

## V3 — SEMANTICS — PASS

Read from the committed blob (`git show e70cacb:internal/server/p31169_liveness_predicate_test.go`),
not from artefact prose. TestP31169_LegacyFallbackTombstoneGuard:
- starts A, sends frames 1 then after /stream-stop sends late frame 2, waits until
  stream_frame:A is stored and `storedFrameStreamID(legacy) == sidA`;
- asserts the bare route does not answer 200 and is exactly 404/NO_FRAME for the late frame
  after the last stop;
- starts B and C live and asserts the bare refusal is 409/AMBIGUOUS_STREAM whose candidate
  list is exactly `[sidB sidC]` — the stopped stream A is not re-listed ("the stopped stream A
  must not be named").

## V4 — SUITE at e70cacb — PASS

Shipped toolchain go1.23.12, GOFLAGS=-mod=vendor:
- focused `go test ./internal/server -run TestP31169 -count=1 -v` → 3 PASS (C1, C2, C4), exit 0.
- `go test -json -count=1 -timeout 900s ./...` → exit 0; 17 packages = 12 pass, 0 fail,
  5 skip (no-test files); 1450 test-level passes (= prior 1449 + the 1 added test).
  internal/server ok. No go1.25-stock run.
- `go vet ./...` → exit 0.
- Note: a first suite attempt ran with a nested worktree copy inside the reviewed tree;
  TestP3106SessionLibraryHasNoProductionCaller then flagged the copied package paths
  (internal/session grew callers under `wt/p31-169v-mut/...`). That was my worktree layout
  artefact, not a product failure; the nested tree was removed, the reviewed tree verified
  clean, and the suite re-run above is the result of record.

## V5 — VERDICT + MERGE — PASS, merge yes

F1 closed; the branch is test-only on top of the already-reviewed b293602 and the suite is
green under the product toolchain. Merge p31-169 (b293602..e70cacb, base 7eb4cb6 = main)
fast-forward to main: **yes**. Execution of the fast-forward merge and push is named as the
next unit here (reviewer lane is verification; not merged, not deployed in this unit).
