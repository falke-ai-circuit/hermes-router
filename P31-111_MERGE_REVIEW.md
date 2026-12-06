reviewed_by: reviewer (merge gate)
verdict: FIX-FIRST
verdict_sha_of_head: e78ff70ae26d1b969495c6cfb186ce6e635d3978

# P31-111 — INDEPENDENT merge gate on e78ff70 (P31-109)

unit: P31-111 [GATE]
repo: /opt/data/tmp/probe123/wt-p3001
**Commit:** `e78ff70ae26d1b969495c6cfb186ce6e635d3978`
record_commit: `2afd6f3` (this review's own artefact commit, in the record repo /opt/data/plugins/hermes_router — a review does not advance the product head it judges)
merge commit: `e78ff70ae26d1b969495c6cfb186ce6e635d3978` — "P31-109: merge origin/main (9d3b4a4)"
parents: a0e2d80 (branch) × 9d3b4a4 (origin/main, tagged v1.20.6)
artefact under review: /opt/data/tmp/probe123/P31/P31-109_MERGE_RECONCILE.md (12136 B)
review worktrees (scratch, product tree untouched):
  /opt/data/tmp/probe123/p3111/native  e78ff70
  /opt/data/tmp/probe123/p3111/ctl     e78ff70
  /opt/data/tmp/probe123/p3111/ctl2    e78ff70
  /opt/data/tmp/probe123/p3111/base    a0e2d80

RECIPIENT EXPERIENCE: ran 9 merged-tree cells, the full server suite (774 top-level cells = 759 PASS / 12 FAIL / 3 SKIP, 551s), 4 seeded mutants of `relay_ws.go`, main's reconstructed test file against the merged tree, and 7 purpose-built probe cells. Every number below is a command I executed.

Parent facts re-measured, all confirmed:
```
$ git rev-parse HEAD                          e78ff70ae26d1b969495c6cfb186ce6e635d3978
$ git status --porcelain | wc -l              0
$ git rev-parse origin/main                   9d3b4a49474aeeb62c49dbd745dcb5f3ab610839
$ git merge-base --is-ancestor 9d3b4a4 HEAD ; echo $?    0
$ go build ./...                              rc=0
$ go vet ./internal/server/                   rc=0
$ git diff --name-only e78ff70^1 e78ff70
internal/server/p3130_acceptance_test.go
internal/server/p3130_relayed_deny_test.go
internal/server/relay_deny.go
internal/server/relay_ws.go
internal/version/version.go
```
`relay_ws.go` +39/-4, `relay_deny.go` +34, version.go 1 line. Diffstat matches the brief.

SHAPE parallel internal/server/relay_deny.go:relayedAgentDenied — parallel to the branch's internal/server/revoke_enforcement.go:denyDecision, kept only so main's `TestP3130_DeniedFailsClosed` stays honest; no production caller (verified below). Both sites named.

---

## Q1 (BLOCKING) — the polarity amendment

### (a) Does the ORIGINAL cell fail at the merged tree? YES — not green-by-editing.

Main's file reconstructed byte-for-byte and dropped onto a pristine e78ff70 worktree:
```
$ cd /opt/data/tmp/probe123/p3111/native
$ git show 9d3b4a4:internal/server/p3130_relayed_deny_test.go > internal/server/p3130_relayed_deny_test.go
$ go test ./internal/server/ -run 'TestP3130_SecondSiteAdmitsUnrevoked' -count=1 -v
--- FAIL: TestP3130_SecondSiteAdmitsUnrevoked (3.12s)
    p3130_relayed_deny_test.go:292: timed out waiting for site 2 admission of an unrevoked agent
FAIL
```
Run log, same run: `relayed agent registered: relay/fwd-server-clean2/agent-a` twice, no row for `agent-b`. The cell is genuinely red on the merged tree before the amendment. **The edit was not unnecessary.**

Cross-check at the branch base, with the one declaration main's file needs that a0e2d80 lacks (`relayedAgentDenied`, stubbed verbatim from 9d3b4a4):
```
$ cd /opt/data/tmp/probe123/p3111/base   # a0e2d80
$ go test ./internal/server/ -run 'TestP3130_SecondSiteAdmitsUnrevoked' -count=1 -v
--- FAIL: TestP3130_SecondSiteAdmitsUnrevoked (3.20s)
    p3130_relayed_deny_test.go:292: timed out waiting for site 2 admission of an unrevoked agent
```
Red at the base too. The artefact's conclusion is correct.

### (b) Cause: the branch's P31-23A semantics, not a merge casualty. Branch lines named.

Main (`9d3b4a4:relay_ws.go:923`) sets the id from the payload — `agentID = info.Name` — so a second `agent_info` registers a NEW row under the claimed bare name. That is the model the cell encodes.

The branch never lets the payload name an identity. The call site passes the channel principal:
```
relay_ws.go:1479   s.processAgentMessage(session, chanID, vc.agentID, env)
relay_ws.go:1367   vc.agentID = agentID        // server-assigned at admission
relay_ws.go:989    vc.agentID = principal
```
and the merged registration writes that principal, not `info.Name`:
```
relay_ws.go:2150   s.registry.Register(agentID, info.Name, ...)
```
`agentID` there is the principal; `info.Name` is only a display value. Measured directly (probe at e78ff70, no mutation):
```
PROBE4 row id="relay/p3111-rename/orig-name" name="new-claimed-name" version="v-claimed" status="active"
PROBE4 row under claimed name present: false
```
The channel keeps its id and the claimed name becomes a field. Main's "register under the new name" cannot happen, and `TestP3123A_SecondAdmissionSiteCannotMintFromPayload` (`p3123a_blind_hop_test.go:335-338`, present at a0e2d80) forbids it. The two cells cannot both hold. Cause confirmed legitimate; no merge casualty.

### (c) Does the amended cell still prove the negative control? NO. FIX-FIRST.

The amended "no over-block" arm is:
```
if !p2104RegistryHas(srv, composed) { t.Fatalf("...over-blocked the channel principal") }
```
`p2104RegistryHas` tests row EXISTENCE only — no status filter:
```
p2104_forwardpolicy_test.go:53-60
	func p2104RegistryHas(srv *Server, id string) bool {
		for _, rec := range srv.registry.ListAgents() {
			if rec.AgentID == id { return true }
```
and `Unregister` never deletes the row, it flips status:
```
registry.go:306-315
	func (r *Registry) Unregister(agentID string) {
		if rec, ok := r.agents[agentID]; ok {
			rec.Status = "inactive"
```
So a refused channel leaves the row behind and the assertion cannot see the refusal. I built M2 — site 2 refuses EVERY `agent_info` (total over-block, `if s.denyDecision(...)` replaced by `if true`, mutation verified in-file at :2144 before running):
```
=== orig ===  DUMP id="relay/p3111-dump/dump-a" name="dump-b"  status="active"
              DUMP RegistryHas(composed)=true RegistryHas(second)=false
--- PASS: TestP3130_SecondSiteAdmitsUnrevoked
=== M2   ===  DUMP id="relay/p3111-dump/dump-a" name="dump-a"  status="inactive"
              DUMP RegistryHas(composed)=true RegistryHas(second)=false
--- PASS: TestP3130_SecondSiteAdmitsUnrevoked     <-- passes under total over-block
```
Under M2 the channel is released, the session is gone, the conns entry is gone, the row is `inactive` — and the amended cell is GREEN. It also passes under M3 (site-2 admission reduced to a silent no-op), which the artefact's own §1 row 2 says is the defect class the site exists to catch:
```
=== M3 ===  DUMP id="relay/p3111-dump/dump-a" name="dump-a" status="active"
--- PASS: TestP3130_SecondSiteAdmitsUnrevoked     <-- admission swallowed, still green
```
The amendment did not preserve the negative control; it replaced a control with a tautology (site 1 registers the row before site 2 is ever asked, so the row is present no matter what site 2 does). **FIX-FIRST**, per the brief's (c) clause: "An amendment that removes the control entirely is FIX-FIRST even if the cause is legitimate."

A control that bites, validated against all three states (native / M2 / M3):
```go
var status, name string
found := false
for _, rec := range srv.registry.ListAgents() {
    if rec.AgentID == composed { found, status, name = true, rec.Status, rec.Name }
}
sess := srv.sessions.GetSession(composed)
live := false
if vc, ok := srv.conns[composed].(*virtualConn); ok { live = vc.agentID != "" }

if !found || status != "active" || sess == nil || !live {
    t.Fatalf("unrevoked re-registration NOT admitted: found=%v status=%q session=%v live=%v", ...)
}
if name != second {
    t.Fatalf("site-2 admission swallowed: record still names %q, frame claimed %q", name, second)
}
if p2104RegistryHas(srv, second) {
    t.Fatalf("a later envelope minted the id %q — P31-23A regressed", second)
}
```
Measured:
```
=== orig ===  CTL2 found=true status="active" name="ctl2-b" session=true live=true   --- PASS
=== M2   ===  CTL2 found=true status="inactive" name="ctl2-a" session=false live=false
              --- FAIL: unrevoked re-registration NOT admitted (over-block)          <-- bites
=== M3   ===  CTL2 found=true status="active" name="ctl2-a" session=true live=true
              --- FAIL: site-2 admission swallowed: record still names "ctl2-a"       <-- bites
```
Green native, red on both failure modes. That is the shape the cell needs.

### Secondary defect in the artefact's §4 evidence block (non-blocking for the merge, blocking for the artefact)

The quoted measurement is not reproducible as written. §4 states "with ONLY main's test file dropped in" at a0e2d80 and quotes `p3130_relayed_deny_test.go:267`. Both are wrong:
```
$ cd base (a0e2d80) && git show 9d3b4a4:...p3130_relayed_deny_test.go > internal/server/p3130_relayed_deny_test.go
$ go vet ./internal/server/
vet: internal/server/p3130_relayed_deny_test.go:121:25: srv.relayedAgentDenied undefined (type *Server has no field or method relayedAgentDenied)
```
It does not compile — main's `relay_deny.go` is also required, and that file collides with the branch (`RefusalAgentRevoked`, `canonicalAgentID`, `revokeRefusal` all redeclared) so it cannot simply be dropped in either. And main's file has 341 lines; the wait at `:292`, not `:267` (`:267` is a `p3130OpenChannel` line in the preceding cell). The conclusion is right — I reproduced it — but the artefact cites a command that fails and a line that does not contain the quoted text.

---

## Q2 (BLOCKING) — is any production admission path unguarded? Coverage claim survives. 2 of 2.

Both relay admission points on the merged tree, traced and then falsified by removing the guard.

**Site 1** — a channel's first frame, before admission:
```
relay_ws.go:1303   if bare, revoked := s.agentDenyForChannel(agentID, bare, session.relayID); revoked {
relay_ws.go:1349   if !s.admitInbound(agentID, true) {
```
`agentDenyForChannel` (revoke_enforcement.go:350) takes the recorded `vc.bareName` (`:1368`) and delegates to `denyDecision` (`:359`), which asks bare, composed, and the mint-registry union, and fails closed on an empty name or a compromised identity map. Deny check at :1303 precedes `admitInbound` at :1349 — a refused channel never takes a slot. M4 (site-1 deny neutered):
```
--- FAIL: TestP3120_RelayedRevokedAgentRefused
--- FAIL: TestP3130_Acceptance_RelayedRevokedAgentNeverLive
      RED: revoked agent "acceptance-victim" arrived through relay "fwd-acceptance" and REGISTERED
--- FAIL: TestP3130_RelayedRevokedAgentRefused
```
Guard present and load-bearing. Revoked agent refused; unrevoked agent still registers (`TestP3130_UnrevokedRelayedAgentAdmitted` PASS under M4 too, so that cell is not what catches site 1 — the acceptance cell is).

**Site 2** — an already-open channel re-registering:
```
relay_ws.go:2144   if s.denyDecision(agentID, info.Name) {
relay_ws.go:2150   s.registry.Register(agentID, info.Name, ...)
```
Deny check precedes registration; the refusal uses main's vehicle — `refuseRelayChannel` (`forward_policy.go:812`) → `notifyRelayChannelRefused` + `releaseRefusedRelayChannel` (`relay_ws.go:1802`), naming both ids. M2 (site 2 refuses everything) leaves `TestP3130_SecondAdmissionPointDenied` and `TestP3130_RefusalArrivesBeforeAnyFrame` green but is caught by the acceptance cell — and, crucially, by nothing in `SecondSiteAdmitsUnrevoked` (Q1c). Revoked agent refused at site 2, confirmed by probe:
```
PROBE registry rows after site-2 revocation refusal: [relay/p3111-probe/probe-agent-a]
PROBE composed row still present: true (status inactive), conns=false, session=false, live=false
```
Unrevoked agent still registers at site 2 — measured as a genuine refresh of the principal's row, not a silent drop:
```
PROBE3 version before="v-test" after="v-refreshed-2"     <-- site 2 did re-register
```
(That is what M3 destroys, and no shipped cell notices — see Q1c.)

**`relayedAgentDenied` has no production caller — confirmed:**
```
$ grep -rn 'relayedAgentDenied' --include=*.go .
./internal/server/relay_deny.go:27                        (definition)
./internal/server/p3130_relayed_deny_test.go:124,127,130,137   (cells only)
./internal/server/p3130_acceptance_test.go:7              (comment)
```
`denyDecision` production callers are exactly two: `relay_ws.go:2144` and `server_ws.go:445` (direct path). The artefact's coverage table is accurate on this point.

---

## Q3 — version line: main's own 1.20.6 arriving with the merge. NOT a smuggled bump.

The merged blob is byte-identical to main's:
```
$ git rev-parse HEAD:internal/version/version.go       eedc2560a1f6130bfa2fef15944097119e5f45bc
$ git rev-parse 9d3b4a4:internal/version/version.go    eedc2560a1f6130bfa2fef15944097119e5f45bc
$ git show a0e2d80:internal/version/version.go | grep 'Semver ='   var Semver = "1.20.5"
$ git show 9d3b4a4:internal/version/version.go | grep 'Semver ='   var Semver = "1.20.6"
$ git log --oneline -1 9d3b4a4 -- internal/version/version.go
9d3b4a4 P31-30: F3 on main — a revoked agent arriving through a relay is refused
$ git tag --points-at e78ff70        (empty — no tag at the merge)
$ git rev-list -n1 v1.20.6           9d3b4a49474aeeb62c49dbd745dcb5f3ab610839
```
The 1.20.5→1.20.6 delta is entirely main's; the merge resolved to main's side. No tag points at e78ff70, so no tag was cut. 1.20.6 is the correct base for P31-108's 1.20.6→1.20.7. **No smuggle.**

---

## Non-blocking items

**gofmt — pre-existing, zero drift introduced. Confirmed by identical output at both commits:**
```
$ gofmt -l internal/server/relay_ws.go            internal/server/relay_ws.go    (both commits)
$ gofmt -d <blob a0e2d80> | wc -l                 863
$ gofmt -d <blob e78ff70> | wc -l                 863
$ grep -c '^[+-]'                                  848 / 848
$ grep '^@@'                                        @@ -825,12 +825,12 @@    @@ -1054,423 +1054,423 @@
```
Same two hunks, same 863 lines, at base and at head. The artefact's claim is correct.

**Open-item 1 — yes, a canary must verify it, and the artefact understates the case.** A re-registration on an already-open channel under a different name keeps the original id (measured, PROBE4 above). But it does more than "keep the id": it REWRITES the row's `Name`, `Version`, `OS`, `Arch`, `Mode`, `Capabilities` to the new envelope's values while the id stays `relay/<link>/<orig-name>`. So a fleet agent that reconnects under a new name ends up addressable by its old id with a new display name — main would have given it a row under the new name. Cell that would catch it: assert the principal id is unchanged AND `rec.Name == claimed` AND no row exists under the claimed bare name (the CTL2 assertion above does exactly this and fails on both M2 and M3). Worth flagging to P31-108 as a canary check on route/attribution, since `setRelayRoute` is keyed by both id and published name.

**Full-suite caveat (not a merge regression).** Merged tree, `go test ./internal/server/` all cells: 774 top-level cells, 759 PASS / 12 FAIL / 3 SKIP (551s). I baselined the failures at a0e2d80:
```
pre-existing at a0e2d80 (FAIL there too):
  TestCredentialExec_RedactsAllSinks (60.99s, DEADLINE_EXCEEDED 504)
  TestCredentialExec_Negatives
  TestP1904_RotateAgentEndToEnd, TestP1904_CredentialsGetBodiesNeverCarryToken
  TestP19R26_RestartKeepsRotatedToken, TestP19R26_RotationsPersistIncrementally
  TestP19R26_PostRestartIdempotentRerotate, TestP2107_RotationReformsOneNodeOnly
  TestP2108_TwoHopChain, TestP2108_DeadHopStaysNamed
  TestP818ExecRefusesMismatchedJobClaim (60.56s)
flaky under full-suite load (PASS alone at base; PASS on merged -count=3):
  TestP3151_RelayCannotDecryptPayloadItForwards
```
None of the touched files are in that set; the merge's diff is 5 files, none of them credential/rotation/chain/exec tests. Reported for P31-108's benefit, not as a gate finding on this merge.

**One omission in the artefact's acceptance list:** §3 lists 8 `TestP3130_` cells as "All PASS"; the merged tree runs 9 (it omits `TestP3130_UnrevokedRelayedAgentAdmitted`). All 9 pass — the list is just short one cell.

---

## Verdict

FIX-FIRST. The merge itself is mechanically sound — history correct, main fully contained, build/vet clean, both admission points guarded, no smuggled bump, no formatting drift, no test-count inflation. Q1(a) is answered NO: the original cell genuinely fails and the author did measure before editing.

It fails on Q1(c). The polarity amendment replaced the site-2 negative control with an assertion that cannot fail: `p2104RegistryHas` sees the row site 1 wrote and does not read status, so the cell stays green under a total over-block at site 2 (M2) and under a swallowed admission (M3). Shipping a merge gate on a control that passes when the guarded site refuses everything is precisely the defect class this gate exists for.

Blocking findings:

1. **`TestP3130_SecondSiteAdmitsUnrevoked` (merged, `p3130_relayed_deny_test.go:304-332`)** — the positive arm does not bite. It passes with the channel principal released, `status="inactive"`, session gone, conns gone (M2), and with site-2 admission reduced to a no-op (M3). Replace the `p2104RegistryHas(srv, composed)` assertion with one that reads status + session + live channel + the refreshed `Name` (validated control above: green native, red M2, red M3). Do not delete the `p2104RegistryHas(srv, second)` arm — it is the P31-23A half and it is sound.
2. **`P31-109_MERGE_RECONCILE.md` §4 evidence block** — the quoted reproduction is not runnable as written (main's test file alone does not compile at a0e2d80; `relayedAgentDenied` undefined, and main's `relay_deny.go` collides three declarations) and the cited line is `:292`, not `:267`. Restate the measurement as actually performed, or re-run it with the stub recorded.

After (1) and (2): re-run `-run 'TestP3130_'` and the Q1c mutant (site-2 `if true`) and show the cell red under the mutant. Then this merge is cuttable and P31-108 can take 1.20.6 → 1.20.7.

A PASS is not available on the current tree.
