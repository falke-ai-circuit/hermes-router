unit: P31-165R
owner: reviewer
sha: 61004ddc34c119e6264f529529e7b6bbef30e88e (branch main)
suite: focused 9/0 exit 0; ./... 12 ok / 0 fail exit 0; arithmetic 12 ok + 5 no-test-files = 17 packages
reviewed_by: reviewer
verdict: PASS
verdict_sha_of_head: 61004ddc34c119e6264f529529e7b6bbef30e88e
open: merged before review was a process defect (artefact truthful, non-blocking); no live/host-level relayed proof (deploy out of scope)

# P31-165R — review of 61004dd: relayed envelope parity, five arms

Subject: origin/main 61004ddc34c119e6264f529529e7b6bbef30e88e (parent e70cacb), worktree
/opt/data/tmp/probe123/wt/p31-165.
Producer artefact read: /opt/data/tmp/probe123/P31/P31-165_ENVELOPE_PARITY.md (coder, NEEDS-REVIEW).
Toolchain: GOROOT=/opt/data/sdk/go1.23.12, GOFLAGS=-mod=vendor; go1.25-stock not run.

## V1 ARMS — PASS

Quoted from the committed blob `git show 61004dd:internal/server/relay_ws.go`; all five
agent->server arms exist in `processAgentMessage` (func at line 2289) and match the direct
dispatcher `server_ws.go:handleMessages` (arms at 847 / 863 / 880 / 894 / 907):

| Relayed arm (relay_ws.go) | Type(s) | Direct counterpart (server_ws.go) | Body match |
|---|---|---|---|
| 2397 | TypeHealthResult | 847 | identical UpdateHealth(CPU/Mem/Disk) + UpdateCapabilities |
| 2414 | TypeError | 863 | pendingReqs-first -> ch<-env, else RecordError; direct `continue` == relayed `return` (switch is last stmt of func; default's msg_<millis> store skipped in both) |
| 2430 | TypeAuthRefreshResult, TypeTokenRotateResult | 880 | identical TokenRotateResult unmarshal, token_rotated_at memory, SetTokenExpiry if tokenTTL>0; log wording "relayed agent" only |
| 2444 | TypeAuthRequest, TypeTokenRefresh | 894 | identical generateToken -> InitiateTokenRotation -> SetTokenExpiry if tokenTTL>0; log wording "relayed agent" only |
| 2457 | TypeAgentUpdateResult | 907 | identical handler s.handleAgentUpdateResult(agentID, env) |

## V2 PARITY + REVERT-RED per arm — PASS

Focused run, HEAD 61004dd, go1.23.12, GOFLAGS=-mod=vendor:
`go test ./internal/server -run TestP31165 -count=1 -v` -> exit 0, 5 top-level PASS + 4 subtests
PASS = 9 PASS, 0 FAIL.

Mutation in detached worktree at 61004dd (file sha256 8ce959d8bbd0ac893243e96dd088f3448af35ec0f33e39798ec9c7f06b7ed916);
each arm removed alone, its test run, file restored byte-exact after each:

| Arm removed | Test run | Exit | RED (failing test names) |
|---|---|---|---|
| health_result | TestP31165_RelayedHealthResult | 1 | TestP31165_RelayedHealthResult (3.54s) |
| error | TestP31165_RelayedErrorRecorded | 1 | TestP31165_RelayedErrorRecorded (3.32s) |
| auth_refresh_result/token_rotate_result | TestP31165_RelayedTokenRotateResult | 1 | TestP31165_RelayedTokenRotateResult + subtests auth_refresh_result, token_rotate_result (6.32s) |
| auth_request/token_refresh | TestP31165_RelayedAuthRequestIssuesNewToken | 1 | TestP31165_RelayedAuthRequestIssuesNewToken + subtests auth_request, token_refresh (7.51s) |
| agent_update_result | TestP31165_RelayedAgentUpdateResult | 1 | TestP31165_RelayedAgentUpdateResult (3.43s) |

Restored file sha256 == original 8ce959d8…7ed916; `git status --porcelain` empty; focused re-run
after restore -> 9 PASS (5 top-level + 4 subtests), 0 FAIL, exit 0.

## V3 TOKEN — PASS

TestP31165_RelayedAuthRequestIssuesNewToken sends TypeAuthRequest then TypeTokenRefresh on the
relayed channel, reads the TypeAuthRefresh envelope, and asserts NewToken non-empty twice,
`Changed: a != b` (token A != token B) and `rotatedTokens[composed] == issued token` after each
(`SlotA`, `SlotB`); the final assert fails unless NonEmptyA, NonEmptyB, Changed, SlotA, SlotB are
all true. Direct leg produces the identical effect struct.

## V4 SCOPE — PASS

`git diff e70cacb..61004dd --name-only` =
internal/server/p31165_relayed_envelope_parity_test.go
internal/server/relay_ws.go
`git diff e70cacb..61004dd -- internal/relay/` is empty (0 bytes).

## V5 SUITE — PASS

- `go test ./internal/server/ -count=1` -> exit 0, ok internal/server 243.220s.
- `go test ./... -count=1` -> exit 0; 12 ok packages, 0 FAIL, 5 packages `[no test files]`;
  arithmetic 12 + 5 = 17 packages (cmd/probe, cmd/probe-client, internal/agent, crypto, lifecycle,
  platform, protocol, relay, server, session, upgrade, version).
- `go vet ./...` -> exit 0, no output.
Worktree `git status --porcelain` empty before and after.

## SHAPE

SHAPE parallel internal/server/relay_ws.go:processAgentMessage ↔ internal/server/server_ws.go:handleMessages
— the five arms duplicate the direct dispatcher's case bodies (this file's existing switch already
mirrors the direct one; no shared helper exists, so the mirror shape is the intended form).

## V6 VERDICT — PASS

Code is correct and verified in source and by live test runs; every arm is load-bearing (removing
it reds its test). Process note: 61004dd was merged to main before this review; the producer
artefact stated it truthfully (sha line: "branch p31-165, merged to main: yes"). That is a process
defect — review-before-merge was bypassed — but non-blocking because the code is right. Deploy is
a separate unit; not deployed here.

## Evidence classes

V1 E1 (committed blob read), V2 E1/E2 (own mutated runs + restore sha), V3 E1 (test body read +
focused run), V4 E1, V5 E1/E2 (own runs), process note E1.
Hostile attacks addressed: (1) each arm removed -> red (all 5); (2) error `return` vs `continue`
equivalence checked structurally (switch ends processAgentMessage; default msg store skipped in
both); (3) token test could pass on a constant token? No — Changed: a != b is asserted and run
green; (4) scope creep into internal/relay checked empty; (5) stray uncommitted state checked empty
in both worktrees.
