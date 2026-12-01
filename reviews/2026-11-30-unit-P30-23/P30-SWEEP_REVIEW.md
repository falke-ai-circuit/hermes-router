# P30-SWEEP — independent review of eight unreviewed P30 artefacts

**Commit:** 60f1f9760c0427d95291040f45a724682db1c705
- reviewed_by: reviewer
- verdict: FIX-FIRST
- verdict_sha_of_head: 60f1f9760c04

Target: `/opt/data/tmp/probe123/wt-p3001`, branch `p30-01/topology-identity`, HEAD
`60f1f9760c0427d95291040f45a724682db1c705`. `git status --porcelain` = 0 before and after every
probe (measured twice: start and close). `origin/p30-01/topology-identity` == HEAD (measured).
I changed no product file; every mutation ran on an extracted archive copy
(`/opt/data/tmp/sw-copy`, `git archive 60f1f97`), never on the worktree.

## Gates — actual output at 60f1f97

```
go build ./...                                              exit 0
go vet ./internal/server/                                    exit 0
go vet ./internal/relay/                                     exit 0   (extra)
go test ./internal/server/ -run 'TestP3001|TestP3016|TestP3017|TestP3018|TestP3019|TestP3020' \
        -count=1 -v                                          exit 0
        === RUN (top-level) 27    --- PASS 27    --- FAIL 0    ok  5.117s
        counted by ^=== RUN, not --- PASS: 27 = 27, no subtests in this selection
npx tsc --noEmit                                             exit 0 (no output)
npx vitest run                                               exit 0
        Test Files 4 passed (4)   Tests 12 passed (12)
go test ./internal/server/ -count=1 -timeout 1500s            exit 1, 13 FAIL
```

Head full-suite failure set (measured, 13 names — the artefacts variously claim 11, 12, 14):

```
TestCredentialExec_Negatives                    TestP19R26_RestartKeepsRotatedToken
TestCredentialExec_RedactsAllSinks               TestP19R26_RotationsPersistIncrementally
TestP1512CleanupDropsChannelsMuBeforeRelayMu     TestP2107_RotationReformsOneNodeOnly
TestP1904_CredentialsGetBodiesNeverCarryToken    TestP2108_DeadHopStaysNamed
TestP1904_RotateAgentEndToEnd                    TestP2108_TwoHopChain
TestP19R26_PostRestartIdempotentRerotate         TestP2202_ServersShapeAndLocalFirst
                                                 TestP818ExecRefusesMismatchedJobClaim
```

`TestP2202_ServersShapeAndLocalFirst` is **not** baseline. It is introduced by P30-18; see §6.

`gofmt -l` on touched files: `internal/server/peers.go`, `internal/relay/relay.go`. Pre-existing, not
this branch's: both files are already `gofmt -l`-dirty at `22c0a01`, `badd68f`, `8beb270` and
`e3d8c61` (measured on `git show <sha>:<file>`).

## Verdicts

| Unit | Verdict | One-line basis |
|---|---|---|
| P30-04 | **FIX-FIRST** | Claims verified on its own branch; the code is **absent from 60f1f97** — unit unmerged |
| P30-10 | PASS-WITH-NOTE | 5/5 measured at HEAD; F7 attachment holds; carried `portOf` defect confirmed real |
| P30-16 | PASS | 2/2 measured; mutation of the wiring reproduces the claimed RED exactly |
| P30-17 | PASS | 4/4 measured; gate removal reddens only the positive cell |
| P30-18 | **FIX-FIRST** | Introduces a new red test at HEAD (`api_v1.go:550`), unacknowledged |
| P30-19 | PASS-WITH-NOTE | Glyph + nesting hold, dist reproducibly rebuilt; one cited log absent |
| P30-20 | PASS-WITH-NOTE | A1/A2/A3/A4 hold and dist hash matches; its 14-name baseline is 13 measured |
| P30-01 (via P30-05) | PASS-WITH-NOTE | Both BLOCKING findings discharged with biting cells; F4/F6/F9 residue remains |

---

# 1. P30-04 — revoke persistence (FIX-FIRST: not in the shipped tree)

The artefact is honest and its numbers hold **on its own branch**. I ran it:

```
worktree /opt/data/tmp/probe123/wt-p3004, HEAD 69bcb2d, porcelain 0
go build ./...                                          exit 0
go vet ./internal/server/                                exit 0
go test -run 'TestP3004|TestRevokedAgents' -count=1 -v   10 RUN / 10 PASS, ok 10.775s
go test -race ... same selection                        ok 9.652s
```

`git merge-base --is-ancestor 69bcb2d 60f1f97` → **false**. `git merge-base p30-04/revoke-persist
60f1f97` = `e984168`. At 60f1f97:

- `git ls-tree -r HEAD | grep revoke` → no `revoke_persist.go` (absent).
- `grep -rn "revokedAgentsPath\|loadRevokedAgents\|PROBE_REVOKED_AGENTS_DB" internal/` → nothing.
- `internal/server/enrollment.go:368` `type RevokedAgents struct { mu; revoked map[string]bool }` — bare map, as at base.
- `internal/server/server.go:329` `revokedAgents: NewRevokedAgents()` — no store argument.

**What breaks:** on the shipped head, revocations are in-memory only, so a restart admits a revoked
agent. The unit claim ("revoke must survive restart") is FALSE of what would ship. Not a code defect
in P30-04 — a branch-integration gap: merge `p30-04/revoke-persist` (and its parent `p30-03`, also
not an ancestor) before the release, or state explicitly that neither is in 1.20.5.

**Provenance defect in the artefact (FALSE on disk).** It claims
"`diff base_fails head_fails` → DIFF_EMPTY_PARITY (exit 0, no lines)". The cited files are present
and the diff is not empty: `p3004_base_fails.txt` 11 lines, `p3004_head_fails.txt` 12 — the extra
line is `--- FAIL: TestP2313_OneHopRelayedAgentAlive`. The prose discusses P2313 as a measured flake
elsewhere, so the substance is disclosed, but the literal parity assertion is contradicted by its own
evidence. Grade: FALSE (E1).

---

# 2. P30-10 — F7 forwarder attachment (PASS-WITH-NOTE)

`8beb270` is an ancestor of HEAD. Measured at 60f1f97:

```
go test ./internal/server/ -run 'TestP3010' -count=1 -v
--- PASS: TestP3010_TwoListenersTwoLinksAttributeByPort (0.00s)
--- PASS: TestP3010_UndeclaredLinksKeepTheirOwnNodes (0.00s)
--- PASS: TestP3010_OwnerListenCrossesTheWire (0.17s)
--- PASS: TestP3010_SingleRelayCaseIsUnchanged (0.00s)
--- PASS: TestP3010_OwnerListenAloneProvesNothing (0.00s)
ok  0.181s
TestP3007_TwoRelaysOnOneBoxStayTwoNodes        --- PASS
TestP3011_UndeclaredLinksOnATwoServerBoxDoNotFold --- PASS   (log: "...refusing the merge, both nodes stay")
```

**Falsification, re-run by me** (copy, mutant deletes `nf.SetOwnerListen(s.ownListenAddr())` at
`forward_policy.go:556`): only `TestP3010_OwnerListenCrossesTheWire` reddens
(`timed out waiting for owner_listen on both forwarder links`), the four in-process cells stay green.
That is exactly the coverage boundary the artefact states — the wire cell is the one that can see the
emit site disappear. Claim MEASURED-BY-ME, and the artefact's second mutant row is accurate.

**Carried defect confirmed (MEASURED-BY-ME).** `internal/server/servers.go:576 portOf`:

```
portOf("0.0.0.0:7701")      = (0,false)
portOf("localhost:7700")    = (0,false)
portOf("wss://h:443/ws")    = (0,false)
portOf("ws://10.0.0.5:7701/ws") = (7701,true)
listenerPort (the unit's own) works on all four: 7701 / 7700 / 443 / 7701,true
```

So the artefact's carried finding is true and its decision to add `listenerPort()` instead of
repairing `portOf` in place is justified: `portOf` only ever succeeds on a `ws://` prefix, and it
still feeds `dialableAddrParts` for the wire-visible `/api/v1/servers` payload.

NOTE (the one caveat): a known-broken helper remains live on the `/api/v1/servers` path at HEAD.
Disclosed and scoped out; ships only because no P30 unit owns the D3 contract.

---

# 3. P30-16 — dialling server commandable as an agent (PASS)

`44e42e8` is an ancestor. Measured at HEAD:

```
--- PASS: TestP3016_DiallingServerIsCommandableFromUpstream (0.57s)
--- PASS: TestP3016_UncommandableIDsStillRefuse (0.36s)
```

**Mutation (mine):** delete `pm.startHostAgent(id)` at `peers.go:514` →

```
--- FAIL: TestP3016_DiallingServerIsCommandableFromUpstream (15.43s)
    agent p3016-radxa-e54c never registered on the upstream within 15s
--- FAIL: TestP3016_UncommandableIDsStillRefuse (15.32s)
    agent p3016-refusal-dialer never registered on the upstream within 15s
```

That is character-for-character the RED the artefact reports for base `8beb270` — so the cell tests
the wiring, not a mock. Regression parity re-checked from the cited logs:
`p3016_base_full.log` 12 FAIL, `p3016_full_server.log` 12 FAIL, name-diff **empty**.

Its correction of the brief is also right: `TestP1512CleanupDropsChannelsMuBeforeRelayMu` is red at
`22c0a01` (I ran it there: 2/2 FAIL), so "exactly 11" was already stale before this unit. At HEAD it
is 13, one of which (`TestP2202`) is P30-18's, not this unit's.

CARRIED (not re-run): the live OVH↔radxa link. The artefact states this limit itself; A1 is a
host-local rig on 127.0.0.1 with a real agent and real `exec`.

---

# 4. P30-17 — one uplink per host (PASS)

`4113d43` is an ancestor. Measured at HEAD: 4/4 PASS
(`SecondUplinkFromOneHostIsRefused` 0.19s, `DistinctHostsBothStay` 0.22s,
`HostOwnLinkIsNotASecondUplink` 0.68s, `RedialOfOneIDIsNotASecondUplink` 0.22s).

**Mutation (mine):** neutralise the call at `relay_ws.go:301` →
only `TestP3017_SecondUplinkFromOneHostIsRefused` FAILS; the three guard cells stay green. Matches
the claim: the gate cell bites, the negative controls are controls, not copies.

Base RED log present and behavioural (`p3017_base_red.log`):
`second uplink from host radxa-host-p3017 was ADMITTED ... — one host held two uplinks`, with
`DistinctHostsBothStay` / `HostOwnLink` / `Redial` green at base — i.e. the file compiles at base and
the RED is the defect, not a build error. The exemption logic matches the code I read
(`uplink_singleton.go:86-125`: `meta == nil` → nil; `host == "" || listen == ""` → nil; incumbent
must have a non-empty `ListenAddr`).

Stated open items verified as honest, not papered: admission-only (no retroactive pruning — the code
never closes a socket it did not open), and a relay with no `host_id` is ungated (`relay.go:396`
stamps hostname unconditionally, so the gap closes as producers upgrade).

---

# 5. P30-18 — relay delete (FIX-FIRST: introduces a red test at HEAD)

The unit's own cells pass at HEAD: 5/5 (`DeleteClearsChainReplay`, `DeleteDeadRelayClearsBothInventories`,
`DeleteConnectedRelayRefused` 409 `RELAY_CONNECTED`, `DeleteIsDurableAcrossRestart`,
`DeleteUnknownRelayNotFound`). Its RED log is present and behavioural (404 vs 200/409 at `4113d43`).

**The defect is what it added to the mux.** Bisect, measured on extracted archives:

```
22c0a01  TestP2202_ServersShapeAndLocalFirst  PASS
4113d43  (P30-17)                             PASS
00e95bd  (P30-18 DELETE)                      FAIL   <- introduced here
a02b1f9  (P30-18 suite)                       FAIL
55bdd34  (P30-19)                             FAIL
60f1f97  (HEAD)                               FAIL
```

Root cause, proved by single-line removal on the copy: deleting
`internal/server/api_v1.go:550 s.mux.HandleFunc("DELETE /api/v1/servers/{id}", s.handleV1DeleteRelay)`
and nothing else turns `TestP2202` back to `--- PASS`; restoring it fails again.

**What breaks:** the `{id}` wildcard makes every unknown `/api/v1/servers/<x>` a matched path, so
`GET /api/v1/servers/summary` now answers **405 Method Not Allowed instead of 404**
(`servers_test.go:246` assertion "no second endpoint"). Any client probing a non-existent server
sub-resource gets "this endpoint exists, wrong verb" instead of "not found" — a wire-visible
regression against the P22-02 contract, and it is the 13th failure in the head suite.

The artefact is aware of the hole and declines it: "Full `make test ./...` was not run (not required
by the brief); no claim is made about the 12-failure baseline." That is the cheap out this sweep
exists to catch — skipping the suite is why the regression it introduced is invisible in its own
report. Fix: restore the 404 contract for non-`DELETE` methods on that path (or amend the P22-02
assertion with a stated rationale), then re-run the full package and reconcile the count.

---

# 6. P30-19 — nest under peer, rectangular server (PASS-WITH-NOTE)

`55bdd34` is an ancestor. Measured at HEAD:

```
--- PASS: TestP3019_ClientsNestUnderThePeerNode (0.00s)
--- PASS: TestP3019_ClientStaysExecutableFromUpstream (0.10s)
--- PASS: TestP3019_TwoDifferentHostsStayTwoNodes (0.00s)
vitest: TopologyGraph.p3019.test.ts 3/3 within the 12/12
```

Glyph, measured in source and in the committed bundle: `TopologyGraph.tsx:196` server is a `<rect>`
with `halfW=34 halfH=22` and no `rx`; relay at `:211` keeps `rx={4}`; `grep -c polygon
web/dist/assets/index-DcyTs3N6.js` → **0**.

**Mutation (mine):** force `mergeProof` proven=false in `relayNodeFor` →
`TestP3019_ClientsNestUnderThePeerNode` FAIL (`"fwd-server-7b2fadc8c3ca" is still a node ...`) and
`TestP3019_ClientStaysExecutableFromUpstream` FAIL (precondition), `TwoDifferentHostsStayTwoNodes`
PASS. Exactly the RED pair the artefact prints.

**dist is not stale (MEASURED).** I copied `web/dist`, ran `npm run build` at HEAD, and
`diff -rq` against the committed tree returned **no differences** (`index-DcyTs3N6.js`,
`index-D-YjhIoS.css`, `index.html` all byte-identical). The "committed dist stale against src"
failure mode is absent.

NOTE — `A4` cites `/tmp/p3019_build.log`; that file is **absent** (the other three cited logs,
`p3019_fe_RED.log`, `p3019_fe_GREEN.log`, `p3019_go_RED_merge_disabled.log`, `p3019_go_GREEN.log`,
`p3019_gate_go.log`, `p3019_vitest_final.log`, are present and consistent). The build claim is
re-established by my own rebuild, so the verdict does not move; the missing log is recorded as a
finding per the brief. Second note: the glyph is asserted in DOM, not eyeballed in a deployed
browser — the artefact says so itself.

---

# 7. P30-20 — a server shows its own uplink (PASS-WITH-NOTE)

HEAD commit. Measured at HEAD: 3/3 PASS
(`A1OwnUplinkNamedInPayload` 0.29s, `A2DownUplinkStaysNamed` 0.27s, `A3NoUplinkNoEdge` 0.00s).

**Base falsification reproduced by me.** On `55bdd34` with only the two P30-20 test files copied in
(no source touched):

```
--- FAIL: TestP3020_A1OwnUplinkNamedInPayload  uplink edges = 0 ([]), want exactly 1
--- FAIL: TestP3020_A2DownUplinkStaysNamed     uplink edges = 0 ([]), want exactly 1
--- PASS: TestP3020_A3NoUplinkNoEdge
```

Same text as the artefact's A5 block, including A3 staying green as the negative control.

**Mutation (mine):** replace `s.selfUplinks()` with an empty slice in `api_v1_phase4.go:237` →
A1 **and** A2 fail with `uplink edges = 0`; restoring returns `ok`. The cells measure the new
in-process read, not the retained `--relay-status` path.

**Bundle hash matches (MEASURED):** `sha256sum web/dist/assets/index-DcyTs3N6.js` =
`a2eac31c8307b16d791cc55293364fc3ea314bdfbff67ab56d5eb2c6a5378ffc` — exactly the hash in the artefact.

NOTE — the addendum's baseline arithmetic does not hold. It claims "14 failures … identical set at
base 55bdd34 and at HEAD". Measured: **13** at HEAD, and `TestP3013_RenameUnderLiveUplinkRedeclares`
— one of its 14 — passes 3/3 in isolation at HEAD and 2/2 at `55bdd34`. So the 14th name is a flake
that happened to fail in the author's base run and is presented as a fixed member of the set. The
unit's own acceptance claims are unaffected; the parity claim is FALSE (E1) and should be restated as
"13 at HEAD; P3013 is flaky". Note also that `TestP2202` in that list is P30-18's current regression,
not a pre-existing baseline member — two errors in one sentence.

---

# 8. P30-01 — the undischarged FIX-FIRST (PASS-WITH-NOTE: blockings discharged)

P30-05's verdict was FIX-FIRST at `badd68f` (holding also at `d41efc1`) with **F1 and F2 BLOCKING**.
Both are discharged at 60f1f97 by `899f579` (P30-06), and I re-proved it with mutations rather than
reading the prose.

**F1 — `advertisedSnapshot` parsed fields no agent sends. DISCHARGED.** `internal/relay/relay.go:36`
now reads through `protocol.Envelope → AgentInfo` and takes `.result.name`
(`clientNameFromFirstFrame`, `relay.go:75-100`), and composes `relay/<relayID>/<name>` so the receiver
dedupes against its live channel. Cells: `TestP3006_RealClientFirstFrameIsAdvertised` PASS,
`TestP3006_UnparseableFirstFrameIsSkipped` PASS. Mutation (mine): make
`clientNameFromFirstFrame` return `""` → the first reddens, the rest hold. The producer defect is
genuinely covered.

**F2 — `omitempty` erased the zero-client claim. DISCHARGED on the producing side.**
`internal/relay/mux.go:85` `Advertised []AdvertisedChild \`json:"advertised_children"\`` — tag
dropped; `TestP3006_EmptyAdvertisementIsOnTheWire` asserts the literal `[]` on the wire;
`TestP3001_EmptyAdvertisementIsAClaim` PASS at HEAD. The server-side *mirror* struct at
`relay_ws.go:57` still carries `omitempty`, but nothing in `internal/server` constructs or marshals
that type outbound (grep: zero non-test `RelayMetadata{` in the package), so it cannot reach a wire.

**F3 — wiring uncovered. DISCHARGED.** `TestP3006_ForwarderWiringDeclaresHostID` reads `host_id` the
UPSTREAM recorded. Mutation (mine): delete `nf.SetHostID(s.ownHostID())` at `forward_policy.go:538` →
that cell FAILS (3.19s). The one-line wiring now has a cell that dies with it.

**F5 — cap only on the dead frame. DISCHARGED.** `capAdvertisement` is called on the live
registration path (`relay_ws.go:345`); `TestP3006_RegistrationCapIsEnforced` PASS.

Still open at HEAD, all non-blocking (P30-05 graded them FIX/RECORD, not blocker):

- **F4** — `topology_identity.go:739` still `break`s a proven merge when the canonical id is
  forwarder-style. Behaviour-first `hostIDMayProve` (`:229-257`) now governs the real cases, so the
  residue is narrow (neither side declares a listener), but the discard branch survives unchanged.
- **F6 — still FALSE in the header.** `topology_identity.go:35` says "A per-node scope fingerprint
  IS a node identity, so that case merges — see claimFromSession." No `claimFromSession` exists
  (grep finds only that comment; the function is `claimForSession`, `:548`), and `claimForSession`
  never populates `TokenFPScope` (`identityClaim.TokenFPScope` at `:185` has no reader). The code is
  right — nothing merges on a fingerprint — and the comment describing code that does not exist is
  still wrong.
- **F9 — dead producers remain.** `advertisedChildrenFrame` (`:453-457`) and `ownAdvertisedChildren`
  (`:512`) both have **zero** non-test call sites at HEAD.
- **F10** — discharged: `origin == HEAD == 60f1f97`.
- **Record** — the P30-01 artefact still reads `verdict: PENDING-REVIEW`, `verdict_sha_of_head:
  d41efc1`, worktree HEAD `d41efc1` (`P30-01_TOPOLOGY_IDENTITY.md:5`). Its own §5 now matches the
  tree (10 `^func TestP3001` cells at HEAD, 10 PASS measured), but the header is stale by 17 commits.

Residual verification-drift, named because it is the same class P30-05 charged: the server-side cells
(`TestP3001_*`) stay **all green** when the producer parse is killed (my M5 run). The end-to-end
advertisement chain is covered at the relay layer, not at the topology layer. Acceptable coverage by
composition; not a single test that proves the whole path.

## SHAPE

- `SHAPE parallel internal/server/topology_identity.go:advertisedChildrenFrame` vs
  `internal/server/relay_ws.go:644 case "advertised_children"` — two producers for one wire type, the
  first still dead at HEAD. Unchanged from P30-05, still open.
- `SHAPE parallel internal/server/servers.go:portOf` vs
  `internal/server/topology_identity.go:listenerPort` — second implementation of port extraction,
  added deliberately by P30-10 because the first is broken. The duplication is the symptom; the
  broken original is the defect.
- `SHAPE reuse internal/server/uplink_singleton.go:uplinkCollisionFor` — reads the incumbent session
  under `relayMu` only, `channelsMu` untouched (P15-12 honoured at the new call site).
- `SHAPE reuse internal/server/host_agent.go:startHostAgent` — starts the real `internal/agent`
  stack rather than a second resolver branch. No parallel command semantics were added.

## Three hostile attacks (recorded, addressed)

1. **Kill the producer, watch the consumer.** Made `clientNameFromFirstFrame` return `""` and
   `SetHostID` vanish. Result: relay-layer cells and the wiring cell redden; the topology-layer cells
   do not. That is how I distinguished "F1 fixed and covered" from "F1 fixed and still unmeasured at
   the boundary P30-05 cared about" — the fix is real, the end-to-end cell still does not exist.
2. **Delete the new route, not the new code.** Removed only the `DELETE /api/v1/servers/{id}` mux
   line to test whether P30-18's regression is the route or the handler. Result: `TestP2202` returns
   to PASS, so the regression is the wildcard registration, not the delete implementation — which
   makes the fix a routing-scope decision, not a rewrite.
3. **Rebuild the frontend and byte-compare.** Copied `web/dist`, ran `npm run build` at HEAD,
   diffed. Zero differences — the "committed dist stale" cheap out is not present, and the P30-20
   bundle hash claim is independently confirmed.

## Recipient POV

The recipient is the operator reading `/network` and `GET /api/v1/topology`, and the API client
reading `/api/v1/servers`. P30-01 A and C: delivered (one node per machine, children on the peer id,
alias carried, no dangling edge — three cells and an order-independent handler). P30-01 B: now
delivered at the producer, but the operator still sees nothing new in `Network.tsx` for
`advertises`/`advertised_children` — the transform flattens `children` and drops the rest, so the new
vocabulary is API-only. That was true when P30-05 wrote it and is still true. P30-10/16/17/19/20:
the operator-visible behaviour each claims is present in the payload or DOM and was measured.
P30-18: the operator gains the delete they asked for and loses 404-vs-405 honesty on unknown
`/servers/<x>` paths. P30-04: the operator gets nothing at all, because the branch is not in the tree.

## Drift check

- Request-drift: none of the eight solved a different reading of its brief.
- Implementation-drift: **two** — P30-18 implemented "give the operator a delete" and took a routing
  side-effect it did not measure; P30-19/P30-20 inherited `TestP2202` as "pre-existing baseline" when
  it was created three commits earlier in the same branch.
- Verification-drift: **three** — P30-04's "DIFF_EMPTY_PARITY" is contradicted by its own cited
  files; P30-20's 14-name set is 13 measured with a flake in it; P30-19's `p3019_build.log` is absent.
  None of the three changes a functional verdict; all three are evidence-hygiene failures.

## FIX list (minimum, ordered)

1. **P30-18** — restore 404 for non-`DELETE` methods on `/api/v1/servers/{unknown}`
   (`api_v1.go:550`); re-run the full `internal/server` package and reconcile the failure count.
2. **P30-04** — merge `p30-04/revoke-persist` (base `71d77e4`, also unmerged) into the release
   branch, or record explicitly that revoke-durability is not in 1.20.5. Then re-run its 10 cells on
   the merged head.
3. **P30-20** — restate the addendum baseline as measured (13 at HEAD; `TestP3013` is flaky), and
   stop counting `TestP2202` as pre-existing.
4. **P30-04** — correct the `DIFF_EMPTY_PARITY` line against the files it cites.
5. **P30-01** — fix the `claimFromSession` sentence and delete `advertisedChildrenFrame` /
   `ownAdvertisedChildren` / `TokenFPScope` residue (F6/F9, carried since P30-05).
6. **P30-19** — re-cite or re-run the missing `/tmp/p3019_build.log`.
7. **P30-10** — schedule the `portOf` repair (`servers.go:576`) as its own unit with the D3 contract.

RELEASE: BLOCKED — P30-18 (new red test at HEAD), P30-04 (unit not in the shipped tree)
