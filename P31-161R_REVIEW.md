unit: P31-161R
owner: reviewer
sha: 592f953f27cd290468148a9d02b9bf5c56699da3 (branch main)
suite: focused 3/0 exit 0; ./... 12 ok/0 fail exit 0; arithmetic 12 ok + 0 fail + 5 no-test-files = 17 packages
reviewed_by: reviewer
verdict: PASS
verdict_sha_of_head: 592f953f27cd290468148a9d02b9bf5c56699da3
open: live rollout re-measure not run here (deploy is a separate unit); pre-review merge is a process defect (artefact truthfully says merged to main: yes, non-blocking); one known TempDir-cleanup flake hit the first server run, assertions all green, clean on rerun

# P31-161R — re-gate of 592f953: re-parent a locally-landed agent on uplink-up

Subject: origin/main 592f953f27cd290468148a9d02b9bf5c56699da3 (parent 61004dd, one commit
61004dd..592f953). Reviewed in detached worktree /opt/data/tmp/probe123/wt/p31-161r (mutation
sibling /opt/data/tmp/probe123/wt/p31-161rmut). Producer artefact read: P31-161_REPARENT.md.
Toolchain: GOROOT=/opt/data/sdk/go1.23.12, GOFLAGS=-mod=vendor; go1.25-stock not run.
`git ls-remote origin main` = 592f953…; local HEAD == origin/main == 592f953.

## V1 CODE PATH — PASS

Quoted from the committed blob (`git show 592f953:...`):

- Pending-landing record on arrival, only when no uplink configured — server_ws.go:618-626:

      if s.uplinkForward() == nil {
          s.notePendingLocalLanding(agentID)
      }

  This is the same `f := s.uplinkForward()` that forwardArrival uses for DecideForward
  (forward_policy.go:671-673), so the record is made exactly when DecideForward rule 1
  (`!uplinkConfigured`) landed the direct client locally. Clear paths exist for a forwarded
  arrival (server_ws.go:578) and disconnect (server_ws.go:729).
- Two uplink-up reconcile hooks — forward_policy.go:435 (ReDeclareUpstream, after
  reforwardCarriedLinks) and forward_policy.go:556 (SetUplinkForwardTarget, after the target is
  stored):

      if moved := s.reconcilePendingLandings(); moved > 0 { ... }

- Periodic loop + interval — forward_reparent.go:35 `const uplinkReconcileInterval = 2 * time.Second`;
  pendingReconcileLoop at forward_reparent.go:132 calls reconcilePendingLandings() (line 135),
  wakes on armPendingReconcile, exits when reconcileStillNeeded sees no pending ids; Close calls
  stopPendingReconcile (server.go Close, diff hunk) which closes the stop channel and reparentWG.Wait().
- Re-parent via openForwardPolicy — forward_reparent.go:203 reconcilePendingLandings:
  reparentReconcileMu serialises passes; skips when `forwardLinkedAgent` is live or `mirroredAgent`
  has UpstreamLive (forward_reparent.go, guard block); only `*directConn` clients are handled;
  re-runs DecideForward; keeps waiting if still no uplink; on Forward calls openForwardPolicy
  (internal/server/forward_toggle.go:195), which calls reRegisterAgentRow(agentID, deliver) using
  the existing registry row and marks the mirror — it does not touch s.conns[agentID]'s socket or
  the local registry row, so the client stays connected with no reconnect.

## V2 TESTS + REVERT-RED — PASS

At 592f953, go1.23.12, GOFLAGS=-mod=vendor:
`go test ./internal/server -run TestP31161 -count=1 -v` -> exit 0:
  --- PASS: TestP31161_UplinkUpReparentsLocalLanding (0.17s)
  --- PASS: TestP31161_PeriodicReconcileReparentsLocalLanding (0.18s)
  --- PASS: TestP31161_PeerAdoptionReparentsLocalLanding (0.08s)
  PASS / ok github.com/falke-ai-circuit/probe/internal/server 0.434s

Revert-red in detached worktree /opt/data/tmp/probe123/wt/p31-161rmut (HEAD 592f953), removed
the reconcile call in SetUplinkForwardTarget:
  pre-mutation  internal/server/forward_policy.go sha256 abfc20a0a5aa9610e07cd06122cd4fc522e9559121d837e74fef019b190e5df5
  post-mutation e91ccac16f2f57de32acb9b014a2c2fa5de108260716d1c8dc064bf0fb4adc46
`go test ./internal/server -run TestP31161_UplinkUpReparentsLocalLanding -count=1 -v` -> exit 1:
    p31161_reparent_test.go:189: timed out waiting for upstream registration of balrog-win
    --- FAIL: TestP31161_UplinkUpReparentsLocalLanding (3.03s)
    FAIL github.com/falke-ai-circuit/probe/internal/server 3.036s
Restored via `git checkout --`, sha256 == abfc20a0…e5df5, `git status --porcelain` empty, focused
re-run -> 3 PASS, 0 FAIL, exit 0.

## V3 NO DUPLICATE FORWARD — PASS

TestP31161_UplinkUpReparentsLocalLanding asserts after re-parent: opens==1, regs["balrog-win"]==1,
MirroredAgents() length 1 (Relayed), len(down.forwardLinks)==1, PendingLocalLandings() empty; then
three explicit reconcilePendingLandings() passes each return moved=0 and after 120ms counts are
still opens=1 / agent_info=1. TestP31161_PeriodicReconcile... sleeps out several 20ms periods and
asserts 1/1; TestP31161_PeerAdoption... asserts exactly 1 upstream registry row for balrog-adopt.
Guards are real code, not test-only: reconcilePendingLandings checks forwardLinkedAgent and
mirroredAgent(...).UpstreamLive before deciding, and openForwardPolicy itself re-checks both
(internal/server/forward_toggle.go:196-204) and returns applied=false when already forwarded;
reparentReconcileMu serialises reconcile passes (statements quoted in V1). All three reconcile
entry points (SetUplinkForwardTarget, ReDeclareUpstream, loop) call the same serialised function.

## V4 SCOPE — PASS

`git diff 61004dd..592f953 --name-only` =
internal/server/forward_policy.go
internal/server/forward_reparent.go
internal/server/p31161_reparent_test.go
internal/server/server.go
internal/server/server_ws.go
(`--name-status`: M forward_policy.go, A forward_reparent.go, A p31161_reparent_test.go,
M server.go, M server_ws.go). `git diff 61004dd..592f953 -- internal/relay/ | wc -c` = 0.

## V5 SUITE — PASS

- `go vet ./...` -> exit 0, no output.
- `go test ./internal/server/ -count=1` -> first run exit 1: 0 assertion failures; one teardown
  failure `--- FAIL: TestP2835_LoadedPolicyIsTheOneForwardedUpstream (0.14s)
  testing.go:1232: TempDir RemoveAll cleanup: unlinkat ... directory not empty` — the known
  TempDir-cleanup flake class documented since P31-170 (p2835Server close/peer-down write race),
  not product code and not this unit's path. Test passes 10/10 in isolation at this sha
  (`-run TestP2835_LoadedPolicyIsTheOneForwardedUpstream -count=10` -> ok 2.479s, exit 0). Rerun
  `go test ./internal/server/ -count=1` -> exit 0, ok internal/server 217.372s.
- `go test ./... -count=1` -> exit 0; 12 ok packages (cmd/probe, cmd/probe-client, internal/agent,
  crypto, lifecycle, platform, protocol, relay, server, session, upgrade, version), 0 FAIL, 5
  `[no test files]` (probe, cmd/probe-server, internal/modes, internal/obfs, internal/testutil);
  arithmetic 12 + 0 + 5 = 17 packages; ok internal/server 221.371s inside this run.
- Worktree `git status --porcelain` empty.

## SHAPE

SHAPE parallel internal/server/forward_reparent.go:pendingReconcileLoop ↔
internal/server/forward_reconnect.go:uplinkReconnectLoop — the reconcile goroutine copies the
reconnect loop's stop/arm/retire/WG plumbing instead of sharing a helper; the re-parent itself
reuses internal/server/forward_toggle.go:openForwardPolicy. Non-blocking: the duplication is loop
plumbing (~50 lines), the load-bearing forward logic is reused.

## V6 VERDICT — PASS

All five cells verified from the committed blob and by own runs; the revert-red reproduces the
producer's quoted failing line at p31161_reparent_test.go:189. Hostile attacks addressed:
(1) hook removed -> red (done, quoted); (2) could the test pass with double-forward? counts 1/1
asserted after repeated passes and after 120ms (assertion read + green run); (3) could the
pending record be made when an uplink was already configured (policy-local landing)? recording is
gated on `s.uplinkForward() == nil`, the same f used by DecideForward; (4) guards test-only? No —
forwardLinkedAgent/UpstreamLive checks are in openForwardPolicy and reconcilePendingLandings, and
passes are serialised by reparentReconcileMu; (5) loop leak on Close? stopPendingReconcile closes
stop and reparentWG.Wait()s; Close hook present in server.go diff; (6) scope creep into
internal/relay checked empty (0 bytes).

Process defect (non-blocking): 592f953 was merged to main before this review leg; the producer
artefact declared "merged to main: yes" truthfully. Deploy is a separate unit; not deployed here.

## Evidence classes

V1 E1 (committed blob read), V2 E1/E2 (own focused runs, own mutation run, sha256 restore),
V3 E1/E2 (test body + assertions observed in green runs), V4 E1, V5 E1/E2 (own runs + logs),
V6 E1. Non-blocking note: openForwardPolicy logs "policy toggle" on the reconcile path (log
wording only, no behavioural effect).
