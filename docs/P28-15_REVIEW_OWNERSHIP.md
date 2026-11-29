VERDICT FIX-FIRST /opt/data/tmp/probe123/P28-15_REVIEW_OWNERSHIP.md 8175dde1738b7ba2575a7b671f1303915bc13481 P2814@HEAD 3/3 PASS, 3/3 FAIL@c6d52be; P2813 PASS@HEAD, FAIL@d7d0741; P2815 cell FAIL@HEAD; stability 24/24 rc=0, 0 panics

# P28-15 — independent review, ownership family at 8175dde

Reviewed by: reviewer (independent; did not write this code)
Branch: p28-09/sealed-frame
HEAD: 8175dde1738b7ba2575a7b671f1303915bc13481 (P28-14)
Parent heads used: c6d52be (P28-13), d7d0741 (P28-11)
Worktree: /opt/data/tmp/probe123/wt-p2809 (clean at dispatch; clean at close, 0 porcelain entries)
Line numbers were read from this tree, not from the artefacts.

## Item verdicts

| # | Surface | Verdict |
|---|---------|---------|
| 1 | DIRECT refusal delete, server_ws.go:338-344 | PASS |
| 2 | DIRECT adoption at both registration sites, server_ws.go:365-372 / :388-399 | FAIL — F1 (blocking) |
| 3 | RELAY deletes, relay_ws.go:588-595 / :645-652 | PASS for live registered owners |
| 3b | RELAY admission, relay_ws.go:487-497 | FAIL — F1 (same root, reproduced) |
| 4 | Collision claim (`relay/<relay_id>/<name>`, client relay_id, displacement) | VERIFIED, one characterisation correction (N1) |
| 5 | Discrimination, both directions | AS EXPECTED (quoted below) |
| 6 | Stability | CLEAN (quoted below) |

SHAPE parallel relay_ws.go:588-595 = relay_ws.go:645-652 (byte-identical guard block duplicated at two call sites; the third variant is server_ws.go:338-344, which keys on `conns == nil && entry == writeMu`). A `dropOwnedConn(vc)` helper would collapse the two relay copies; not blocking.

## 1. DIRECT guard — PASS

`server_ws.go:338-344` deletes only when `muCreated` AND `s.conns[agentID] == nil` AND `s.connWriteMu[agentID] == writeMu`, all under `s.mu`.

- Both conditions are necessary. `conns == nil` alone is not ownership of the map entry: after this arrival's own legitimate delete, a later arrival can call `connWriteLock` (server_ws.go:79-86) and mint a NEW instance M2 while `conns` is still nil (its registration is later). Without the `entry == writeMu` condition, this refusal would delete M2 before that arrival registers. With it, only the entry this call created can be removed.
- No live *registered* socket can depend on the entry while both conditions hold: a live socket that answers to `connWriteMu[id]` is in `s.conns[id]` (both registration sites set the two under the same `s.mu`), so condition 1 is false for it. The delete therefore closes the specific P28-12 window — `muCreated` licensing a delete over a registered peer — and no neighbouring one is opened by this branch.
- Discrimination confirms it: `TestP2813_RefusedArrivalKeepsLaterArrivalsMutex` PASS at HEAD (2.06s), FAIL at d7d0741 (0.05s, `INVARIANT BROKEN: live conn, no mutex` at p2813_ownership_delete_test.go:133). Logs: /opt/data/tmp/probe123/p2815_head_p2813.log, p2815_d7d0741_p2813.log.

Evidence: E1 (source read at :321, :338-344, :365-372, :388-399, :449-458), E2 (test re-run at both heads).

## 2. DIRECT adoption — FAIL (F1)

F1 (blocking): the publish rule at both registration sites is `if s.connWriteMu[agentID] == nil { s.connWriteMu[agentID] = writeMu }` (server_ws.go:367-371 and :390-398). That is correct only while no other arrival has minted a replacement instance in the window between this arrival's `connWriteLock` (server_ws.go:321) and its registration. A legitimate delete by a third arrival opens exactly that window:

1. A: `connWriteLock` creates M (`muCreated=true`), parks in `forwardArrival`.
2. B: `connWriteLock` returns M (`created=false`), parks too.
3. A refuses: `conns==nil`, `entry==M` → deletes M (legitimate under the P28-13 rule).
4. C: `connWriteLock` finds the entry nil, mints M2, registers, publishes M2.
5. B registers: `conns[id]=connB`, entry is M2 (non-nil) → B does NOT publish M. B's deliver closure (armed at step 2) holds M; its pong path and `writeToAgentLocked` read M2. Two mutexes, one socket — the concurrent-writer panic class this family removes.

The same divergence is reachable through the relay lane with two actors instead of three, and that is reproduced (see 3b). E1 static trace for the three-arrival direct shape (no cell built for it: it needs three concurrent arrivals plus one refusal); the root cause and the fix are the same at both sites. If the fix in FIX-1 is not applied to both direct sites, this half remains open.

N2 (non-blocking, same surface): the `if nil` guard also means the winning registration does not own the map entry when a *relay* admission has installed `&session.writeMu` in the window — the case reproduced in 3b.

## 3. RELAY deletes — PASS for live registered owners

`relay_ws.go:588-595` (channel_close) and `:645-652` (link-death sweep) both require `s.conns[id] == Conn(vc)` before deleting `conns`, and additionally `s.connWriteMu[id] == &vc.session.writeMu` before deleting the mutex. Both tests are read under `s.mu`, the same lock the admission writes under, so they are atomic with respect to registration.

- A live DIRECT owner cannot lose either entry at these sites: its `conns[id]` is the direct `*websocket.Conn`, never `vc`, so the outer identity test fails and the mutex is untouched. A newer relay session displaced into the same id likewise fails `conns[id] == vc`.
- Routing cleanup is unchanged and still unconditional: `dropRelayRoute`, `session.link.agentGone`, `registry.Unregister`, `sessions.RemoveSession`, `ClearTokenExpiry`, `vc.onClose` at :598-605, and the same minus `onClose` at :655-659. The guard changed WHICH map entries are dropped and nothing else. Confirmed by the P28-14 diff (only the three map-entry blocks differ from c6d52be).
- `relayOwned` (nil or another `*virtualConn`) does not open a hole of its own at the *delete* sites; it opens one at the admission site (3b). A `*virtualConn` that is itself the displaced owner is handled correctly: the newer admission replaces both entries, the older vc's teardown then fails `conns[id] == vc` and drops nothing. Its internal writers use `vc.session.writeMu` directly (relay_ws.go:143), so losing the map entry cannot desynchronise a virtualConn's writes.

## 3b. RELAY admission — FAIL, F1 reproduced

`relay_ws.go:487-497` computes `relayOwned := prev == nil || prev is *virtualConn` and installs `&session.writeMu` when `relayOwned || entry == nil`. `prev == nil` is a fact about the conns map, not about the write-mutex entry: a direct arrival arms its mutex before `forwardArrival` (server_ws.go:321) and only enters `conns` after it returns (:366, :389). While that arrival is parked, `conns[id]` is nil and `connWriteMu[id]` is populated and owned by that arrival's deliver closure. The admission overwrites it; the arrival then registers and the publish-if-nil rule keeps the foreign mutex.

Reproduced, deterministically (no timing race: the upstream websocket handshake is delayed by a front proxy, so the arrival is parked for a fixed window):

- Cell: `TestP2815_RelayAdmissionDoesNotClobberParkedDirectMutex`, source kept at /opt/data/tmp/probe123/p2815_admission_split_test.go, run by copying it into `internal/server/` and removing it afterwards (worktree clean at close).
- HEAD 8175dde: FAIL 0.95s — live direct conn in `s.conns` while `connWriteMu` is `0xc0000003a0`, not the `0xc00012e050` its deliver closure was armed with. Log: p2815_cell_head.log.
- Parent c6d52be: FAIL 0.95s on the same assertion. Log: p2815_cell_c6d52be.log.
- The cell fails at the parent head and at the fix head, so the fix does not close the window it claims to close.

Consequence is the same as the defect P28-14 was written for: the live direct socket has one mutex for its uplink deliver closure and another for its pong/command path. Public entry points for that path: `writeAgentFrameLocked` (server_ws.go:46-59), `writeToAgentLocked` (:22-35), `resolveAgentTransport` (relay_routes.go:263-280).

E1 (cell executed at both heads), E1 (source read at relay_ws.go:487-497, server_ws.go:321/390).

## 4. Collision claim — VERIFIED, one correction

- Id formation is real: `agentID = fmt.Sprintf("relay/%s/%s", session.relayID, agentID)` at relay_ws.go:423-429.
- `relay_id` is client-supplied: relay_ws.go:227-231 generates `relay-<unixms>` only when `reg.RelayID == ""`.
- Duplicate displacement is real: relay_ws.go:284-295 replaces `s.relays[relayID]`, marks `stateReasonDuplicateID`, and both sessions keep their own `channels` map, so two sessions can each admit an agent under the same minted id.
- Therefore the duplicate-relay_id shape needs no hostile input and reaches both sessions' agents. Not blocking.
- Correction N1: the P28-14 comment ("a name the product already treats as reserved (api_v1_phase4.go:283 skips ids with the `relay/` prefix)") overstates it. api_v1_phase4.go:282-283 is a topology-display filter (`TopologyNode` skip); registration does not reject a direct agent named `relay/<link>/<name>`. The collision is real; the "reserved" characterisation is not enforced anywhere. Non-blocking, but the artefact should not rest on it.

## 5. Out-of-scope characterisation

(a) A direct agent may configure `relay/<link>/<name>` and be routing-displaced by a relay admission: correctly characterised and correctly scoped. `s.conns[id] = vc` at relay_ws.go:489 is unconditional, and direct registration (:389) then overwrites it — both are the declared "newer admission wins" rule. No namespacing scheme is proposed here.
(b) `registry.Unregister` / `sessions.RemoveSession` / `ClearTokenExpiry` remain unconditional, so a displaced session's death removes a newer session's registry row: correctly characterised (relay_ws.go:598-605, :655-659) and correctly scoped. Not a blocking finding in this unit.

## 6. Discrimination — quoted

| Run | Result |
|-----|--------|
| `go test ./internal/server/ -run '^TestP2814_' -count=1` @8175dde | 3/3 PASS, ok 0.927s (p2815_head_p2814.log) |
| same, @c6d52be + only p2814 test file | 3/3 FAIL, FAIL 0.946s — admission :82, teardown :105, sweep :157, displaced sweep :216/:219 (p2815_c6d52be_p2814.log) |
| `TestP2813_` @8175dde | PASS 2.06s (p2815_head_p2813.log) |
| `TestP2813_` @d7d0741 + only p2813 test file | FAIL 0.05s — `INVARIANT BROKEN: live conn, no mutex` at :133 (p2815_d7d0741_p2813.log) |
| Own cell @8175dde | FAIL 0.95s (§3b) |
| Own cell @c6d52be | FAIL 0.95s (§3b) |

Scratch worktrees wt-p2815-parent and wt-p2815-d7d0741 removed in the same turn; `wt-p2809` porcelain count 0.

## 7. Stability — quoted

Loop of `^TestP2805_ForwardedSealedAgentRegistersUpstream$`, 24 iterations: 24/24 rc=0, 0 occurrences of `concurrent write to websocket connection` (1 panic line counter per run, all 0). Six `^TestP2805_` cells: exit 0, 6 `--- PASS`. `^TestP2811_`: exit 0. `^TestP2813_`: exit 0. Logs: p2815_stability.log, p2815_p2805_six.log, p2815_p2811.log, p2815_p2813.log.

## Minimal fix list

1. `server_ws.go:367-371` and `:390-398`: publish the armed mutex unconditionally — `s.connWriteMu[agentID] = writeMu` (drop the `if ... == nil`). `connWriteLock` already returns the existing entry when one exists (:79-86), so this is a no-op in every case except the delete/re-mint window, and it makes the winning registration own the map entry. Fixes F1 in both lanes.
2. `relay_ws.go:490-496`: remove `prev == nil` from `relayOwned`; install `&session.writeMu` only when the entry is empty or the displaced entry belongs to a `*virtualConn`. `prev == nil` with a populated `connWriteMu` entry is a parked direct arrival, not an owned entry.
3. Add the §3b cell as a regression test (p2814 or a new file) and keep the `INVARIANT BROKEN` line naming relay_ws.go:490-496 and server_ws.go:367/:390.

## Evidence inventory

- Source read: server_ws.go:22-59, :79-86, :321-399, :449-458; relay_ws.go:116-170, :200-300, :395-430, :474-519, :574-677; relay_routes.go:250-280; agent_visibility.go:305-320; forward_policy.go:346-421, :590-610; api_v1_phase4.go:278-290.
- Runs: p2815_head_p2814.log, p2815_c6d52be_p2814.log, p2815_head_p2813.log, p2815_d7d0741_p2813.log, p2815_cell_head.log, p2815_cell_c6d52be.log, p2815_stability.log, p2815_p2805_six.log, p2815_p2811.log, p2815_p2813.log.
- Artefacts read: P28-11_MUTEX_LIFECYCLE.md, P28-13_OWNERSHIP_DELETE.md, P28-14_RELAY_OWNERSHIP.md, P28-06/P28-10 review conventions (claims checked against source; line coordinates treated as drift-prone). P28-12 was read through its close commit bf7d432 (B1: delete licensed by muCreated), the statement this unit's item 1 answers.

No other blocking finding. No file in the repo was modified or committed; the cell lives outside the tree and the worktree is clean.
