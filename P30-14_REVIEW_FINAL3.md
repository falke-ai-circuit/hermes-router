VERDICT FIX-FIRST /opt/data/tmp/probe123/P30-14_REVIEW_FINAL3.md 63ad108 P30 focused 29 PASS 0 FAIL (server) / 33 PASS 0 FAIL (with relay); internal/server FAIL 307.964s then 301.741s, FAIL set 11 names identical; internal/relay ok 27.950s

# P30-14 — FINAL REVIEW, ROUND 3 (whole P30 leg at `63ad108`)

reviewed_by: reviewer
verdict: FIX-FIRST
verdict_sha_of_head: 63ad108f74467a63f5383e3cf12116f1bfe8253f

**Commit:** 63ad108f74467a63f5383e3cf12116f1bfe8253f
**Branch:** p30-01/topology-identity · worktree /opt/data/tmp/probe123/wt-p3001 · `origin == HEAD` · `porcelain 0`
(sampled before review, after each probe batch, at close)
**Evidence classes:** E1 = I ran it and read the output · E2 = re-derived myself · E3 = a tool's output I executed · E4 = inherited.
**All damage under /opt/data/tmp/p3014/.** `wt-p3001` was never written to; probes ran in a copy at
`/opt/data/tmp/p3014/probe` (head 63ad108, porcelain 0).

Lane: reviewer/verifier. This session produced verdicts and probe cells only — no product code.
Recipient experience logged before any source file was opened: the upstream's own `/api/v1/topology` and
`/api/v1/servers` documents, read after driving the production rename path (POST/DELETE /api/v1/peers).

---

## 0. The one-line answer

The retirement mechanism is **correct on axes 1 and 3**, **wrong on axis 2**, and **the third fix closes
the half it names while the other half of the same teardown is still unguarded**. Axis 4's gap is
acceptable *as a transient* and becomes permanent through axis 2 — which is why axis 2 is blocking.

Four blocking findings, none of them in the field. All in lifetime:

| # | Finding | Class |
|---|---------|-------|
| **B1** | Retirement strands every client already forwarded on the link, permanently, and `ToggleRelayPolicy(relay)` — the obvious repair — refuses with `(false, nil)` = "already forwarded" | **BROKEN** |
| **B2** | `peerLost` is not ownership-checked: a displaced predecessor writes `socket_closed` / `down_since` onto the **live** replacement's record after the map delete was guarded | **BROKEN** |
| **B3** | The sweep's other half (`dropRelayRoute`, `registry.Unregister`, `sessions.RemoveSession`, `ClearTokenExpiry`) runs unconditionally, so a displaced session severs the replacement's route and marks its agent inactive | **BROKEN** |
| **B4** | The token half of the declaration guard is `curTok != ""`, not equality — a peer record recreated under the same id with a rotated token never reaches the forwarder | **BROKEN** (narrow) |

Carried, verified as still true and still out of scope: P21-04 nil-conn panic is now **reachable through
retirement** — measured, shape below.

---

## 1. What I ran (re-runnable, every file on disk)

Probe cells (all against `/opt/data/tmp/p3014/probe`, head 63ad108):

| File | Cells | Purpose |
|---|---|---|
| `internal/server/p3014_probe_test.go` | `Axis1_TwoConsecutiveRenames`, `Axis2_RenameSeversALiveForwardedClient`, `Axis3_RenameToSameID`, `Axis4_GapBetweenRenameAndNextForward`, `P21_04_ReachableThroughRetirement` | the four axes |
| `internal/server/p3014_probe2_test.go` | `Axis3b_SameIDRecreateWithNewToken`, `Axis2b_StrandedClient`, `CleanupSweep_SeveredNewerSession`, `CleanupSweep_RecordOrder` | token guard + third-fix sweep |
| `internal/server/p3014_probe3_test.go` | `Axis2c_LiveClientTrafficIsDropped`, `RecordWrite_LandsAfterTheNewerUp` | recipient view + record write on a **copy** |
| `internal/server/p3014_probe4_test.go` | `CleanupDelete_KeepsNewerSession` | **INCONCLUSIVE — recorded as such** (see §6a) |
| `internal/server/p3014_probe5_test.go` | `CleanupRecheck_WindowIsClosed` | the deterministic window (the cell that bites) |
| `internal/server/p3014_probe7_test.go` | `Axis2f_StrandedClientRecipientView` | upstream channel + row status + repair path |

Logs: `probe_all.log`, `probe2_all.log`, `probe3_all.log`, `probe_vet.log`/`probe2_vet.log`/`probe3_vet.log`
(all `VET_EXIT=0`), `mutations.jsonl` + `mutate.out`, `mut_rounds.log`, `full_server_run1.log`,
`full_server_run2.log`, `suite_seq.log`, `mut_cleanup_full.log`.

---

## 2. Axis 1 — two consecutive renames: PASS (MEASURED-BY-ME)

`TestP3014_Axis1_TwoConsecutiveRenames` drives DELETE+POST twice, forwarding a fresh client after each:

```
STEP1 adopt peer-old : session_present=false declared=""  all_sessions=[peer-old]
STEP1 forward        : session_present=true  declared="peer-old" all_sessions=[peer-old p3014-a1]
STEP2 adopt peer-a   : session_present=true  declared="peer-old" all_sessions=[peer-a p3014-a1]
STEP2 forward        : session_present=true  declared="peer-a"   all_sessions=[peer-a p3014-a1]
STEP3 adopt peer-b   : session_present=false declared=""         all_sessions=[peer-b]
STEP3 forward        : session_present=true  declared="peer-b"   all_sessions=[peer-b p3014-a1]
AXIS1 final upstream nodes=[server peer-b]
```

No retirement was skipped because the second rename arrived while the first retired link was closing:
`RetireForwarder` clears `s.forwarder` under `forwardMu` before `go f.Close()`, so a later
`uplinkForward()` cannot observe a half-closed link, and the second `applyPeerUplink` sees `curName`
already updated by its own `SetForwardServerID`. The name is re-declared at each hop of the chain and
the link ends as an **alias** of `peer-b`, not as its own node.

One observation, not a defect: the upstream holds no session for the link between adopt and forward at
every generation (`session_present=false` on the `adopt` rows) — that is axis 4, seen from inside axis 1.

## 3. Axis 2 — rename racing a live forward: BLOCKING

`TestP3014_Axis2f_StrandedClientRecipientView`, one client forwarded before the rename:

```
BEFORE:            channels=[relay/p3014-a2f/a2f-live] (present) row="active"
GAP:               channels=[]  (no-session)                      row="inactive"
AFTER next forward: channels=[relay/p3014-a2f/a2f-later] (present) live_row="inactive" later_row="active"
LOCAL:             forward_link_owned=true mirrored=true upstream_live=false
LOCAL:             Send on the stranded link -> FORWARD_MIRROR_HAS_NO_LIVE_UPSTREAM:
                   "mirror is read-only: agent a2f-live relayed via p3014-a2f has no live upstream"
REPAIR step1 relay: applied=false err=<nil>
REPAIR step2 local: applied=true  err=<nil>
REPAIR step3 relay: applied=true  err=<nil>
AFTER repair:      channels=[.../a2f-live .../a2f-later] (present) live_row="active" send=<nil>
```

What this says, in the recipients' terms:

* the client's socket stays open, its local row still says relayed, and every frame it sends is
  **dropped with a log line** — `handleMessages` calls `link.Send`, gets `MirrorStale`, logs
  `[forward] mirror to upstream … failed`, and continues serving locally. The client gets no answer and
  no error; upstream sees the row go `inactive`.
* the retired `ForwardedLink` is never removed from `s.forwardLinks`, so `openForwardPolicy`'s own guard
  (`if _, live := s.forwardLinkedAgent(agentID); live { return false, nil }`) reports the agent as
  **already forwarded**. An operator following the UI's own affordance ("apply relay again") is told the
  policy is applied when nothing happened — the P28-35 failure shape, in a new costume.
* recovery exists but needs `local` **then** `relay` (two steps, measured). A one-step repair does not.

Why this is blocking rather than cosmetic: the retirement exists **to** repair a renamed peer, and it
repairs the peer while killing every client the peer was carrying. A deployment that renames a peer
mid-operation loses those clients until someone performs a non-obvious two-step toggle or the clients
reconnect. That is the product-shaped consequence of the mechanism this round was asked to attack.

No doubled forward, and no lost registry row were observed: the channel is deleted with the socket
(`ForwardedLink.Close` → `channel_close`), so nothing double-registers.

### P21-04 — now reachable, stated with its shape

`TestP3014_P21_04_ReachableThroughRetirement` holds the pointer a concurrent arrival would hold, renames,
then calls `ForwardAgent` on it: **`PANIC runtime error: invalid memory address or nil pointer dereference`**,
reproducible, from the retired forwarder.

SHAPE `parallel` — `forward_uplink.go:ForwardAgent` (takes `c := f.conn` at :398, uses it bare at :405
`c.WriteMessage(...)`) vs `forward_uplink.go:Send` (same field, but guards `if c == nil { return
&ForwardRefusalError{Code: RefusalMirrorStale} }`). One of the two writers to `f.conn` guards the nil;
the other does not. `connect()` returns early on `closed` and on `conn != nil`, and a retired forwarder
has `closed=true, conn=nil`, so `ForwardAgent` proceeds straight to the unguarded write.

Reachability is new: before P30-13 the only path to a cleared pointer was a target change, which the
brief already carried as out of scope. `RetireForwarder` widens it to **any peer rename**, i.e. an
operator action on the peers API, concurrent with an inbound client arrival on the same server. P21-04
remains out of scope to fix; **its reachability through P30-13 must be stated in the close**, which this
artefact does.

## 4. Axis 3 — rename to the same id: PASS on the name, DEFECT on the token

`TestP3014_Axis3_RenameToSameID`:

```
BEFORE:                     declared="peer-same" all_sessions=[peer-same p3014-a3]
AFTER delete, before recreate: declared="peer-same" all_sessions=[peer-same p3014-a3]
AFTER recreate:             declared="peer-same" all_sessions=[peer-same p3014-a3]
AFTER second forward:       declared="peer-same" all_sessions=[p3014-a3 peer-same]
```

The early return is **correct for the name**: the declaration is the id, the id did not change, and the
upstream already has the link under that name. Re-declaring would retire a working link to assert the
same bytes. The peer *record* being new is irrelevant to the upstream's attribution — the record is
local intent; the link's declaration is what the upstream stores. Answer to the brief's question: nothing
to re-declare.

**B4 — the guard's token half is a presence test, not an equality test.** `TestP3014_Axis3b`:

```
BEFORE:            forwarder token="test-token"
AFTER recreate:    forwarder is_same_object=true token="test-token"   (record recreated with "rotated-token")
AFTER 2nd forward: declared="peer-rot"
```

`if cur == peerURL && curTok != "" && curName == id { return }` treats "a token exists" as "the token is
right". A record deleted and recreated under the same id and upstream URL with a **rotated** token is a
no-op: the live link keeps the retired credential, and `connect()`'s re-dial (after any drop) presents
the dead token. The new token reaches `s.forwardToken` never. Narrow — it needs rotation to coincide with
a same-id recreate — but it is the same guard this unit rewrote, so it is this unit's to close.

## 5. Axis 4 — the gap: verdict

Verdict: **acceptable as a transient, NOT acceptable as written, because axis 2 makes it permanent.**

Measured (`TestP3014_Axis4_GapBetweenRenameAndNextForward`, `Axis2f`):

```
BEFORE: nodes=[server peer-old]  session_present=true  declared="peer-old"
GAP:    nodes=[server peer-new]  session_present=false declared=""
GAP:    durable peer RECORD for the link: present=true (state down)
AFTER:  forward → session back, declared="peer-new", link folds as peer-new's alias
```

* Nothing is rendered wrongly during the gap. The link node is simply absent from `/api/v1/topology`,
  and `/api/v1/servers` keeps it as a **down peer record**, which is the honest shape P22-02 exists for.
  That is why this is not, by itself, a blocker: a node that reads *down* is not a node that lies.
* The gap is operator-triggered (only a rename retires a link), and it ends at the next client forward.
  On a chain carrying steady traffic that is milliseconds; on a quiet chain it is indefinite.
* Indefinite is exactly what axis 2 produces: if the only client was **already** forwarded, its frames
  are dropped forever and no further forward is generated by it, so nothing rebuilds the link. The node
  vanished, and it does not come back — the "node that vanishes and reappears" the brief asks about
  becomes "vanishes". The record stays down, so a careful operator can see it; the client cannot work.
* Fix direction (not prescribing implementation): the retirement is only half of a rename. The other half
  is re-declaring the clients the retired link carried — either by re-forwarding each `s.forwardLinks`
  entry whose `f` is the retired forwarder, or by refusing the retirement while links are live and
  reporting that to the caller. Either closes B1 and collapses the gap to the same instant.

## 6. The third fix — ownership re-check: window CLOSED for the map, OPEN beside it

### 6a. The window it names is genuinely closed (MEASURED-BY-ME)

`TestP3014_CleanupRecheck_WindowIsClosed` parks the predecessor inside `peerLost`'s store write using
the tree's own fault-injection point (`atomicWriteStageHook`, `atomic_write.go:24`), registers a
replacement **inside** that window, then releases:

```
window open: replacement session is in s.relays, predecessor still mid-write
after the predecessor's teardown: s.relays[relay-win3014] present=true is_the_replacement=true
--- PASS (0.41s), 5/5 rounds
```

Mutant `cleanup_recheck` (revert to the unconditional delete) — `build=0 vet=0` — on the same cell:

```
window open: replacement session is in s.relays, predecessor still mid-write
after the predecessor's teardown: s.relays[relay-win3014] present=false
--- FAIL, 3/3 rounds
```

So: the delete is not "narrowed", it is gated on identity, and the gate bites. `session.stop()` runs
outside the lock in both branches, so the displaced branch cannot deadlock the replacement's
`register`-side map write.

`TestP3014_CleanupDelete_KeepsNewerSession` (`probe4`) **passed on the reverted mutant** and is recorded
as **inconclusive, not as coverage**: it registered the replacement without guaranteeing the predecessor
was already past its first ownership read, so the predecessor took the `displaced` branch and never
reached the guarded delete. The honest reading is "probe4 does not cover the window", which is the
mutation that sent me to the hook-based cell. A cell that cannot fail is not a cell.

**But the tree has no cell for it.** Reverted cleanup, full server package (`mut_cleanup_full.log`):
**FAIL 311.869s, 12 names** = the known eleven **plus `TestP3013_RenameUnderLiveUplinkRedeclares`**
(`diff f1.txt f3.txt` → one added line). Same revert on the leg's own selection
(`./internal/server -run TestP30`) → **28 PASS 1 FAIL**, the single failure being `TestP3013` at
**9/10 rounds** (`mut_rounds.log`: round1 exit=0, rounds 2–10 exit=1; base 10/10 exit=0). So the fix is
covered only probabilistically, by a cell written for a different defect, whose own docstring does not
mention the window — and that cell is flaky-shaped against the mutant (1 in 10 it does not bite). Thin,
not absent: P30-13's close reports the re-check as verified by exactly this "4/10 fail, restored 10/10
pass" arithmetic for that reason. No cell in the tree states the invariant.

### 6b. P22-02 ordering holds for the map, and NOT for the record (B2)

Ordering claim to test: "record written before the session leaves the map". In
`cleanupRelaySession` that is literally true — `peerLost` (:755) precedes the guarded `delete` (:757).

`TestP3014_RecordWrite_LandsAfterTheNewerUp` executes the interleaving with a **copy** of the record
(probe2 compared a pointer, which is why its version passed; recorded as an errata of my own):

```
after the older session's registration:      reason="socket_open"
after the replacement's peerRegistered:      reason="socket_open" max_agents=8
after the predecessor's peerLost:            reason="socket_closed" down_since=true max_agents=-1
                                             live_session_in_map=true
```

A live session's durable record reads **down**, with `DownSince` set and `MaxAgents` wiped, written by a
predecessor that no longer owns the id. `peerLost` indexes `st.doc.Peers[session.relayID]` and writes
with no ownership check — the exact defect the unit fixed one line below, in the map instead of the
store. `/api/v1/servers` is the operator-facing surface for this, and it is the surface P22-02 exists for.

Ordering in the other direction is also load-bearing and unguarded: a displaced predecessor's later
`peerLost` can land **after** the replacement's `peerRegistered`, so "record before map" does not save
the fresher write. Sequencing `peerLost` behind an ownership check is what makes the ordering claim
true; as written the claim holds for the map and is defeated for the record.

### 6c. The sweep's unguarded half severs a live replacement (B3)

`cleanupRelaySession`'s channel loop guards the two `s.conns`/`s.connWriteMu` deletes by identity
(P28-14) and then runs four **unconditional** teardowns per channel: `dropRelayRoute`,
`session.link.agentGone`, `registry.Unregister`, `sessions.RemoveSession`, `ClearTokenExpiry`.
`TestP3014_CleanupSweep_SeveredNewerSession` — two sessions, same `relay_id`, same agent name; the older
one's socket dies:

```
BEFORE sweep: route present=true            registry status="active"
AFTER  sweep: conns=true connWriteMu=true    route_present=false   registry_status="inactive"
  INVARIANT (unguarded half) BROKEN: the older session's sweep deleted the route the NEWER session owns
  INVARIANT (unguarded half) BROKEN: registry status went "active" -> "inactive"
```

The guarded half held exactly as designed (that is P28-14 doing its job). The other half severs the
replacement's control path: `resolveAgentTransport` now answers `ROUTE_GONE` for a channel that is live,
and the agent renders inactive. P30-13's comment claims "a newer socket took this id; its record is the
truth now" — true of the map, false of routing and the registry.

Note the interaction with B2: after the sweep, `registry.Unregister` has marked the row inactive, and
`peerLost`/`peerRegistered` will then keep overwriting the same record with no owner. Three writers, no
ownership token.

---

## 7. HOLD-AT-ONE-HEAD — each item re-verified in source at 63ad108 (MEASURED-BY-ME)

| Item | Where | Verdict |
|---|---|---|
| **F1** parser reads `protocol.AgentInfo.Name` through `Envelope` | `internal/relay/relay.go:83-99` (`clientNameFromFirstFrame`) | present; mutant `F1_parse` reddens `TestP3006_RealClientFirstFrameIsAdvertised` |
| **F2** omitempty dropped, zero-claim crosses JSON, nil absent | `internal/relay/mux.go:85` (tag has no `omitempty`) | present; mutant `F2_omitempty` reddens `TestP3006_EmptyAdvertisementIsOnTheWire`; `nil` still omits (`TestP3006_OldRelayOmitsTheField`) |
| **F5** `capAdvertisement` on the registration path | `internal/server/relay_ws.go:322-324` — sole live path | present; mutant `F5_cap` reddens `TestP3006_RegistrationCapIsEnforced` |
| **F7** `hostIDMayProve` gate | `topology_identity.go:214-242` | present |
| **F7b** property not spelling | `:216-233` — `claim.Listens()`/`ownsListener()` first, `isForwarderStyleID` only in the no-listener fallback | present; mutant `F7b_spelling` reddens **both** `TestP3009_*` cells |
| **F7c** `ForwardMetadata.ServerID` on the wire + `mergeProof` refuses among same-host candidates | `forward_uplink.go:59` (tag), `:203` (sent), `topology_identity.go:266-330` (`matches > 1` → refuse) | present; mutant `F7c_firstmatch` reddens exactly `TestP3011_UndeclaredLinksOnATwoServerBoxDoNotFold` and nothing else |
| **F7d** declaration survives re-adoption + relay producer sets `ServerID` | `peers.go:524-546` (three-value guard + retire), `internal/relay/relay.go:409` (`ServerID: relayID`) | present; mutants `F7d_target_guard` and `F7d_relay_serverid` each redden their own cell |

No item regressed. The field is clean at this head; every blocking finding is in **lifetime**, which is
what the brief predicted.

---

## 8. Mutation falsification — 8 mutants, real exits (MEASURED-BY-ME)

Driver `/opt/data/tmp/p3014/mutate.py`; it runs `go build ./...` and `go vet` **before** reading any test
output, captures `returncode` from the process (never a pipeline's last element), and records both exits
per mutant in `mutations.jsonl`. Every mutant: **BUILD_EXIT=0, VET_EXIT=0**, printed before its test ran.

| Mutant | Revert | Expected red | Observed |
|---|---|---|---|
| `F1_parse` | back to `agent_id`/`name` map reads | `RealClientFirstFrameIsAdvertised` | 1 FAIL, 3 PASS in pkg |
| `F2_omitempty` | re-add `,omitempty` | `EmptyAdvertisementIsOnTheWire` | 1 FAIL, 3 PASS |
| `F5_cap` | `if true { return children }` | `RegistrationCapIsEnforced` | 1 FAIL |
| `F7b_spelling` | listener test → prefix test | `NamedForwarderThatOwnsAListenerIsNotAFold` | 2 FAIL (both P3009 cells), 1 PASS |
| `F7c_firstmatch` | `if matches > 1` → `if false` | `UndeclaredLinksOnATwoServerBoxDoNotFold` | 1 FAIL, 7 PASS inside P3011 |
| `F7d_relay_serverid` | drop `ServerID: relayID` from the registration | `RealRelayDeclaresServerID` | 1 FAIL |
| `F7d_target_guard` | guard back to target+token only, no retire | `RenameUnderLiveUplinkRedeclares` | 1 FAIL |
| `cleanup_recheck` | unconditional `delete(s.relays, …)` | nearest owner `TestP3013_RenameUnderLiveUplinkRedeclares`; **no cell states the invariant** | 1 FAIL on that cell (8-mutant run reproduced), but it bites only **9/10** rounds, and `-run TestP30` as a set returned 28 PASS 1 FAIL once; full server package: 12 FAIL = known 11 + that name (311.869s); **3/3 FAIL** on `p3014_probe5` |

Two coverage notes, both stated as coverage and not as defects:
* `F7b_spelling` reddens **two** P3009 cells together — they share the predicate. Disjointness from
  `F7c_firstmatch` (which reddens exactly one P3011 cell) was checked separately: the two guards fail
  independently, so neither is a duplicate of the other.
* `cleanup_recheck` is the only mutant with **no owning cell** in the tree, which is §6a's finding.

**No base-RED claim is made for the P3011 cells.** Per the brief they do not compile at `e3d8c61`
(`SetForwardServerID` undefined) — I did not copy them there and did not attempt it.

---

## 9. Suite — re-derived, twice, sequentially (MEASURED-BY-ME)

**Cell count, from the tree, not from any artefact:**

```
internal/server:  29  (p3001_topology_identity 5, p3011_forward_attribution 8, p3007 4,
                       p3009 3, p3006_wiring 2, p3001_realproducer 2, p3001_registration_adv 2,
                       p3001_dupchild 1, p3013 2)
internal/relay:    4  (p3006_advertise_test.go)
                  ---
repo-wide:        33
```

`grep -rh '^func TestP30' --include='*_test.go' .` → 33 lines, 33 distinct names, 0 subtests.

The parent's "29 PASS" reproduces as the **server-only** selection. **P30-13's close claims
"TestP30 30/30 PASS", which the tree cannot produce under either convention** — 29 server-only, 33
repo-wide, no 30 anywhere. That is the third cell-count in this leg that fails to reproduce; reported,
not inherited.

| Run | Command | Result |
|---|---|---|
| focused, server | `go test ./internal/server -run TestP30 -count=1` | **ok 2.621s**, 29 PASS 0 FAIL |
| focused, both pkgs | `go test ./internal/server ./internal/relay -run TestP30 -count=1` | **33 PASS, 0 FAIL**, `ok 2.340s` (server) + `ok 0.003s` (relay) |
| full server #1 | `go test ./internal/server -count=1` | **FAIL 307.964s**, 11 FAIL |
| full server #2 | `go test ./internal/server -count=1` | **FAIL 301.741s**, 11 FAIL |
| relay | `go test ./internal/relay -count=1` | **ok 27.950s** |

`diff` of the two sorted FAIL name lists → **IDENTICAL**, 11 names:
`TestCredentialExec_RedactsAllSinks`, `TestCredentialExec_Negatives`, `TestP1904_RotateAgentEndToEnd`,
`TestP1904_CredentialsGetBodiesNeverCarryToken`, `TestP19R26_RestartKeepsRotatedToken`,
`TestP19R26_RotationsPersistIncrementally`, `TestP19R26_PostRestartIdempotentRerotate`,
`TestP2107_RotationReformsOneNodeOnly`, `TestP2108_TwoHopChain`, `TestP2108_DeadHopStaysNamed`,
`TestP818ExecRefusesMismatchedJobClaim`.

`TestP1702ListenSetBindsSocket` is **absent** from both runs and passed in isolation — the parent's
12th name was its own harness (parallel socket-binding); not reproduced, and my runs did not bind sockets
in parallel with the suite. Durations exceed the parent's 284.505s because my runs shared a 6-core host
with the mutant builds; the FAIL set is the load-bearing number, the duration is not.

---

## 10. Drift check (triple loop)

* **Request drift:** none. The brief's four axes + third-fix audit + mutation falsification + suite
  re-derivation are all answered with measurements, and its explicit "is the gap acceptable" question is
  answered with a verdict rather than a description.
* **Implementation drift:** the retirement repairs the declaration (the request) and breaks the carried
  clients (not requested, not reported by the unit). `RetireForwarder`'s docstring says "the next forward
  dials a fresh one" — true of the optimize-for case, silent about the clients already on the old one.
* **Verification drift:** the unit's own RED/GREEN evidence for the re-check ("4/10 fail") is real but
  probabilistic, and no cell states the invariant. Its `TestP30 30/30` does not reproduce from the tree.
  Both are recorded here rather than carried forward.

## 11. Named hostile attacks (Nemesis gate — 5, all addressed)

1. *Two renames in flight, second lands during the first retirement* → axis 1, PASS, `RetireForwarder`
   clears before closing.
2. *Rename with a client mid-flight* → axis 2, **BROKEN**, B1 (stranded client, refused repair, panic
   reachable).
3. *Same-id recreate* → axis 3, name PASS; token half broken (B4).
4. *Rename then silence* → axis 4, gap acceptable as transient, permanent via B1.
5. *Displaced session's teardown racing a redial* → map delete CLOSED (§6a, 3/3 mutant red); record write
   and sweep OPEN (B2, B3).

## 12. Fix list (minimal, in order)

1. Retire + re-declare, not retire alone: after `RetireForwarder`, re-forward every
   `s.forwardLinks` entry whose `f` is the retired forwarder (or refuse the retirement while links are
   live and return the refusal to the caller). Closes **B1** and collapses axis 4's gap.
2. Give `peerLost` the same ownership re-check the map delete got: no write unless
   `s.relays[session.relayID] == session`. Closes **B2** and makes the P22-02 claim true for the record.
3. Gate the sweep's other half on ownership: `dropRelayRoute` / `registry.Unregister` /
   `sessions.RemoveSession` / `ClearTokenExpiry` only when `s.conns[vc.agentID] == Conn(vc)` (the same
   predicate P28-14 already uses one line above). Closes **B3**.
4. Make the guard's token comparison an equality, not a presence test (`curTok == raw` after unseal, or
   compare the sealed blob's fingerprint). Closes **B4**.
5. A cell for the cleanup window, built the way `p3014_probe5` is (fault-injection hook, replacement
   registered inside `peerLost`). Without it, fix 2 cannot be reverted-and-caught on demand.
6. State P21-04's reachability through retirement in the close (shape in §3), or guard `ForwardAgent`'s
   `c == nil` the way `Send` does.

---

**Commit:** 63ad108f74467a63f5383e3cf12116f1bfe8253f
**Product tree:** `wt-p3001` at 63ad108, `porcelain 0` at every sample; no commit, no edit to the product.
**Open item:** none outstanding from this review; the six fixes above are the gate.
