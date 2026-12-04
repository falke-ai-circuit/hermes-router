# P31-73 — INDEPENDENT RE-REVIEW OF THE B1–B4 FIX CHAIN

UNIT P31-73 | reviewed_by: reviewer (C1-rereview; independent — first reader of P31-69..72)
branch p30-01/topology-identity | head f5662a854517697a96098c2e4f2a77d3aabf76ab
verdict_sha_of_head: f5662a854517697a96098c2e4f2a77d3aabf76ab
range 07353e4..f5662a8 | 4 commits, 14 files, +1534/-35
verdict: FIX-FIRST — B1 is NOT CLOSED on the per-agent policy arm; B4a is CLOSED at
`channel_close` and NOT CLOSED at the two other teardown sites the chain left alone;
B2 and B3 are closed on their named arms and B3's refusal text asserts a fact its
predicate never checked. Suite: 11 baseline, no new name on this run.

Authorship note. `reviewed_by` / `verdict` were empty on P31-69, 70, 71, 72 — they were each
closed on their author's own cells plus the parent's verification. This is the first reading
of that range by anyone but its author. Every number below was produced by me at f5662a8;
the probe sources live outside the reviewed tree (§9) and the reviewed worktree is clean.

---

## 1. Verdicts (acceptance A)

| # | Finding | Verdict | The production line that CLOSES it | The line that would REOPEN it |
|---|---------|---------|--------------------------------------|-------------------------------|
| B1 | carrying hop holds no channel keys | **NOT CLOSED** (per-agent policy arm) | `relay_blind.go:143` — `relayedChannelIsCarried` returns true only for `forwardPolicyFor(blindChannelPrincipal(relayID, chanID)) == PolicyRelayAll`, and `relay_ws.go:666-676` consults it BEFORE `dispatchRelayedHandshake` | `relay_ws.go:1018` — `if s.forwardPolicyFor(agentID) == PolicyRelayAll` re-asks the SAME operator declaration under the COMPOSED AGENT id, after the exchange has installed keys. Two keys, two answers |
| B2 | `require` binds a RELAYED peer | **CLOSED** | `relay_ws.go:965` — `s.payloadSealFloorRefusal(agentID, vc)` called before `admitInbound`/registration; predicate `l3_terminus.go:250-260` | deleting that call site, or widening `l3SessionLiveFor` to accept a nil/foreign transport |
| B3 | stale record must not satisfy the floor | **CLOSED-BUT-FRAGILE** | `l3_terminus.go:250-260` — presence AND `rec.transport == transport`, nil fails closed | `payload_seal_posture.go:131-141` — the refusal message asserts "no live transport backs it (the record's negotiating connection is gone)" for a `!=` comparison that does not test liveness. Measured FALSE below |
| B4a | relayed teardown drops the record | **CLOSED at `channel_close`, NOT CLOSED at link death or pre-registration close** | `relay_ws.go:1273` `s.dropL3Session(vc.agentID)` under `owned` | `relay_ws.go:1233` `if vc != nil && vc.agentID != ""` — the whole drop sits inside this, so an unregistered channel drops nothing; `relay_ws.go:1411-1434` `cleanupRelaySession` sweeps route/row/session/token and never `dropL3Session`; `relay_ws.go:1327-1369` `releaseRefusedRelayChannel` likewise |
| B4b | direct failed-ack leaves no record | **CLOSED** | `agent_sec.go:384-388` `dropL3: func(){ ... s.dropL3Session(recorded) }`, invoked at `:588/:594/:612` | reverting `dropL3` to nil — the pre-fix shape the shipped cell reproduces |

B1 is the finding the chain was named for and it is the one that is not closed. The proof is
not structural argument, it is a run: §2.

---

## 2. B1 is NOT closed — the two keys disagree (acceptance A, adversarially)

`relayedChannelIsCarried` asks the policy for `relay/<link>/ch<n>`. The operator's documented
per-agent declaration (`POST /api/v1/agents/{id}/forward-policy`, `forward_toggle.go:241`,
`server.go:531`) is keyed by the name they can see — `forwardPolicyFor`'s own doc says so
("an operator sets the policy against the name they see on that agent", `forward_policy.go:848`).
For an un-nameable sealed channel those are different keys with different answers.

```
$ go test ./internal/server/ -run 'TestP3173_PerAgentPolicyCarriesAfterNegotiating' -count=1 -v
    p3173_rereview_probe_test.go:232: B1 REOPENED VIA THE PER-AGENT POLICY: the carrier
    installed the exchange's record for "relay/p3173-r1/p3169-carried" AND installed a sink
    that forwards the channel (forwardArrivalCalls=1). Carrier opens a peer frame:
    l3=true err=<nil> plain=138 bytes
--- FAIL: TestP3173_PerAgentPolicyCarriesAfterNegotiating (0.62s)
```

The cell's fixture asserts the disagreement first, so the run cannot be green for the wrong
reason: `forwardPolicyFor("relay/p3173-r1/ch37")` is asserted to be `PolicyLocal` while
`SetForwardPolicy("<bare name>", PolicyRelayAll)` is in force.

Attack impact, stated plainly: a hop that holds the payload keys of a channel whose bytes it
also forwards. The blind-hop invariant is "this server consults NO key for a channel it
carries" (`relay_blind.go:137-142`). Under a per-agent `relay_all` row it does both. This is
the same defect class as P31-68 B1, entered through a different door — and it is reached by
the *documented operator action*, not a contrived one.

Why the shipped cell does not catch it: `TestP3169_DualCarrierHoldsNoChannelKeys` sets its
posture with `SetForwardDefaultAll(true)` (`p3169_carry_blind_test.go:226`), which resolves
`relay_all` for EVERY id including the channel principal. The cell therefore exercises only
the arm where the two keys agree. That is a green cell measuring half the question.

Which of the two policies is authoritative for a channel is a design question, not mine to
settle. What is measured: they answer differently for the same agent, and the second read
happens after keys exist.

---

## 3. Q2 / Q3 — the E2E-active carry property (acceptance B)

**Arm B, re-derived.** P31-68's arm B built a real X25519 derivation (salt `cnonce||snonce`)
and offered a peer-sealed frame to the carrier's record. Re-run at f5662a8 under the DEFAULT
carry posture:

```
$ go test ./internal/server/ -run 'TestP3173_ArmBReRun_DefaultCarry' -count=1 -v
    p3173_rereview_probe_test.go:83: ARM B at f5662a8 under relay_all: challenge=false
    l3Record=false forwardArrivalCalls=1 (a carrier that never answers has no ephemeral
    to derive against)
--- PASS: TestP3173_ArmBReRun_DefaultCarry (2.46s)
```

It does not open. The carrier writes no `sec_challenge` at all, so there is no server ephemeral
to derive against and no record to open a frame with. The property holds — **for the arm where
the policy is `SetForwardDefaultAll`.** Under a per-agent row it does not (§2).

**Q3 / C1 — is the coverage hole still open?** Partly, and I will not call it closed:

- CLOSED for the posture P31-68's C1 named: a shipped cell now drives the carry property under
  E2E-active (`TestP3169_DualCarrierHoldsNoChannelKeys`), and RED under mutation (§5 M1).
- STILL OPEN for the per-agent policy arm: no shipped cell exercises carry-by-name. My probe
  found the reopen on the first attempt. C1 is therefore narrowed, not closed. What would close
  it: a shipped cell of exactly the §2 shape — `SetForwardPolicy(name, relay_all)`, an offer on
  the channel, asserting no `sec_challenge` and no record.

---

## 4. Q4 — the `require` floor, and the escape it names (acceptance B)

**The named escape is real.** `relay_ws.go:762-810` is the blind carry branch (`:765` is its first admission call): it holds no agent
name, no record and no key, so `payloadSealFloorRefusal(agentID, transport)` is never called
there — there is no argument to call it with. Measured under the strongest posture:

```
$ go test ./internal/server/ -run 'TestP3173_RequireDoesNotStopCarrying' -count=1 -v
    p3173_rereview_probe_test.go:128: Q4 CONFIRMED: under --payload-seal=require a CARRYING
    hop admitted a v0 sealed channel blind as "relay/p3173-r1/ch37" (forwarded upstream, no
    record, floor never asked — no key/name/record exists to ask about)
--- PASS: TestP3173_RequireDoesNotStopCarrying (0.82s)
```

A v0 peer — the exact peer `require` exists to refuse — reaches an endpoint through a carrying
hop that is set to `require`. The floor is not bypassed by a bug; it is inapplicable by
construction at a hop that cannot name what it carries.

**This is an operator policy question, framed as one, not decided here.** Should
`--payload-seal=require` forbid carrying altogether? The two readings:

- *Forbidding carrying*: an operator who set `require` declared that no payload crosses this
  fleet at v0. A carried channel is un-inspectable by definition, so a hop that pretends to
  enforce `require` while carrying is asserting a posture over bytes it cannot see. A blind
  carry under `require` is the only path where the flag is decorative.
- *Allowing carrying*: `require` is an ENDPOINT admission floor ("refuse before registration",
  `payload_seal_posture.go:104-107`); a blind hop registers nobody, so the floor's own
  definition does not reach it. Forbidding carry would make `require` a topology constraint
  and would break legitimate split-trust deployments where the whole point of carrying is that
  the hop cannot read.

Recommendation for the requester's decision, not a verdict: whatever is chosen, the operator
surface should say which of the two `require` means, because today the flag reads as "no v0
payloads" and behaves as "no v0 payloads I can see".

---

## 5. Q5 — do the fixes interact badly? (acceptance D)

**Lock order, site by site — no cycle introduced.**

| Site | Holds | Calls into the chain with | Verdict |
|------|-------|---------------------------|---------|
| `relay_ws.go:1220-1290` `channel_close` | `session.channelsMu` released at `:1226`; `s.mu` at `:1247` released at `:1255` | `vc.abort()` (`:1231`) before any server lock; `dropRelayRoute`/`agentGone`/`Unregister`/`RemoveSession`/`ClearTokenExpiry`/`dropL3Session` all AFTER `s.mu.Unlock` (`:1358-1363`, `:1273`) | OK — `dropL3Session` takes only `s.sec.mu`, never under `s.mu` |
| `relay_ws.go:1327-1369` `releaseRefusedRelayChannel` | `session.channelsMu` released at `:1336`; `s.mu` released at `:1356` | same shape | OK |
| `relay_ws.go:1378-1476` `cleanupRelaySession` | `channelsMu` released at `:1397` | `s.mu` re-taken per swept vc (`:1412`) and released before the six teardown calls; `vc.abort()` at `:1390` INSIDE `channelsMu` | OK by lock order (abort takes `vc.secMu` only), but note `abort()` under `channelsMu` is new pressure |
| `server_ws.go:457` floor | none | `l3SessionLiveFor` → `s.sec.mu.RLock` | OK |
| `relay_ws.go:965` floor | none | same | OK |
| `l3_terminus.go:250-260` `l3SessionLiveFor` | `s.sec.mu` taken and RELEASED by `l3Session`, then `rec.transport` read outside | — | benign: the record pointer is stable (never mutated after install), and every writer replaces the map entry rather than the struct |

**Does P31-72's drop race P31-71's liveness check?** Yes, and the race is benign in the
direction that matters but real in the other. Both `channel_close` and the floor sites run
outside `s.mu`, so `dropL3Session` (from a close in flight) and `l3SessionLiveFor` (from a
registration in flight) can interleave. The two orders:

- floor reads record → close drops it → floor admits: the peer registers with a record that no
  longer exists. `AgentPayloadSeal` then reports `""` and the peer's first sealed frame is
  refused at the dispatch — fail-closed, one wasted round trip.
- close drops → floor reads nil → peer refused STALE/never-negotiated: correct answer, no
  record to be confused by.

No torn read, no double-free, no use-after-drop: `l3Session` returns a pointer that the ledger
never mutates, and `dropL3Session` deletes the map entry under the same `s.sec.mu`. `-race` on
the four shipped cells plus the four finding cells: **0 race warnings in production code**
(§8). So: no data race, but the ordering is unconstrained, and the fail-closed direction is
the accidental one rather than the designed one. Worth a comment, not a block.

**Does P31-69's carry path leave a record B2/B3/B4 then fail to handle?** No — under the
default posture the carry path installs nothing (§3: `l3Record=false`), so B2/B3/B4 have
nothing to mishandle on a carried channel. The opposite is true and is the finding: where the
carry path DOES install a record (§2, per-agent policy), the record is created by an exchange
on a channel that will also be forwarded — and every teardown arm in this chain keys on
`vc.agentID`, which is set by the same registration that sets the sink.

---

## 6. Q6 — dead code and the teardown sites the chain did not reach (acceptance D)

**Dead / unreachable:**

1. `relay_blind.go:143` `vc.blind` — the second clause of a 3-clause predicate. `vc.blind` is
   written at `relay_ws.go:798` (blind admission) and read at `:810`; by the time a channel is
   `blind` its `agentID` is set by the same admission, so `vc.agentID != ""` already returns
   false. The clause is unreachable in the `false` sense: it can never be the deciding
   condition. Harmless, but it is a fourth state the predicate implies and nothing exercises.
2. `relay_ws.go:1398` `swept := len(session.channels)` — measured AFTER the range deletes
   every key (`:1396`), so it is always 0. Every "cleaned up N channels" log line this fleet
   has ever written says 0. `P31-72`'s own cell reads `channels`, not this, so nothing caught
   it. Cosmetic-to-diagnostic: an operator reading a link death cannot tell whether the sweep
   had work to do.
3. `relay_ws.go:1241` — with the drop now gated on `owned`, the `else` arm
   (`"channel N closed (no agent registered)"`, `:1280`) is now the ONLY path for a channel
   that negotiated but never registered — and that path drops nothing. Not dead code, but a
   silent refusal to do the one thing the branch exists for (§ below).

**The un-reached teardown sites — three measured leaks, one finding class.** P31-62's design
left two teardown paths leaking and this chain changed both; it did not add the third, and the
guard it added excludes the pre-registration window. All three measured at f5662a8:

```
$ go test ./internal/server/ -run 'TestP3173_ChannelCloseBeforeRegistrationLeavesRecord' -v
    B4a NOT CLOSED FOR THE PRE-REGISTRATION WINDOW: channel_close left the L3 record for
    "relay/p3173-r1/p3169-carried" installed (aad="p3169-carried" chan=0) because the drop
    is gated on vc.agentID != "" and this channel never registered
    B4a CONSEQUENCE MEASURED: the reconnect on the same link+name is REFUSED
    RELAY_CHANNEL_ALREADY_SEALED
--- FAIL

$ go test ./internal/server/ -run 'TestP3173_RelayLinkDeathLeavesRecord' -v
    B4a AT THE THIRD TEARDOWN SITE: a relay LINK DEATH left the L3 record for
    "relay/p3173-r1/p3169-carried" installed ... cleanupRelaySession drops the route, the
    row, the session context and the token expiry and never the payload keys
    CONSEQUENCE: the post-blip reconnect is REFUSED RELAY_CHANNEL_ALREADY_SEALED — the
    ordinary recovery path after a network blip is a permanent lockout of that link+name
    until the process restarts
--- FAIL

$ go test ./internal/server/ -run 'TestP3173_RefusalAfterHandshakeLeavesRecord' -v
    Q6 THIRD LEAK ARM: a refused registration left the L3 record for
    "relay/p3173-r1/p3169-carried" installed ... releaseRefusedRelayChannel is the release
    half of EVERY relayed refusal and it does not drop the payload keys
--- FAIL
```

The mechanism is one line, `relay_ws.go:1233`: `if vc != nil && vc.agentID != ""`. The record
is installed by the EXCHANGE, which completes before registration; `agentID` is set by
REGISTRATION. Everything the exchange installs in that window is outside the guard. P31-71 then
makes the leak load-bearing: a record that survives is now refused rather than ignored, so each
leak converts into a **permanent refusal of that link+name** because the relayed install path
is `recordL3SessionIfAbsent` (`l3_terminus.go:184-211`, `if _, exists := led.l3[agentID]; exists
{ return false }`) — a collision is refused by design (P31-62 §2.5), so the ghost blocks its own
successor forever.

**Scope of the availability finding, measured both ways** — the direct transport self-heals,
the relayed one does not:

```
$ go test ./internal/server/ -run 'TestP3173_DirectStaleRecordSelfHeals' -v
    direct stale record: v0Answers=[PEER_ADMITTED_DENIED PEER_ADMITTED_DENIED]
    refusedTwiceAndPersisted=true healedByV1=true record=true
--- PASS
```

Direct: `recordL3Session` OVERWRITES, so a legitimate v1 reconnect replaces the stale record and
the id heals; only a v0 arrival is refused, which is the floor working. Relayed: overwrite is
forbidden, so the ghost wins permanently. That asymmetry is the severity statement — this is a
relayed-transport availability defect, not a security hole.

---

## 7. B3's refusal asserts a fact the predicate never checked

`l3SessionLiveFor` compares IDENTITY (`rec.transport != transport`). The refusal it enables says
"a session exists for this id but no live transport backs it (the record's negotiating
connection is **gone**...)" (`payload_seal_posture.go:135-141`). Those are different claims, and
the message is the false one when the record's socket is alive:

```
$ go test ./internal/server/ -run 'TestP3173_StaleReasonNamesAnUncheckedFact' -v
    B3 REASON IS FALSE IN THE MEASURED CASE: the refusal says "no live transport backs it
    (the record's negotiating connection is gone)", but the record's transport is set
    (*websocket.Conn), its conns entry is live, and the socket that installed it accepts a
    write. l3SessionLiveFor compares IDENTITY, not liveness, so the message asserts a fact
    the predicate never checked.
--- FAIL
```

Case: two simultaneous sockets under one id. Socket A negotiated and is registered and open;
socket B arrives at v0. B is refused — correctly — but the operator is told A is gone. An
operator triaging "why is this peer refused" is given a false cause, and the natural next action
(restart the peer that is supposedly dead) is wrong. The predicate is right for its job; the
message should say "another connection holds this id", which is what was measured.

---

## 8. Mutations (acceptance C) — one per fix, quoted red, restored, disk-verified

Harness: `/opt/data/tmp/probe123/P31/scratch/p3173/mutate_p3173.sh`, run in a THROWAWAY copy of
the worktree (`P31/scratch/p3173`, `git checkout <sha> -- <path>` for every restore). Build
errors are reported separately, never as a red cell.

| Mut | Fix | Mutation | Build | Cell | Result |
|-----|-----|----------|-------|------|--------|
| M1 | B1 / P31-69 | `relayedChannelIsCarried` forced false (ordering removed) | OK | `TestP3169_DualCarrierHoldsNoChannelKeys` | **RED** 4.51s, 4 messages incl. "the CARRIER OPENED a peer-sealed frame" |
| M1b | B1 | same mutant | OK | `TestP3173_PerAgentPolicyCarriesAfterNegotiating` | **RED** — the mutant's superset arm still fails |
| M2 | B2 / P31-70 | `payloadSealFloorRefusal` call removed at `relay_ws.go:965` | OK | `TestP3170_RequireRefusesUnnegotiatedRelayedPeer` | **RED** 6.55s "a relayed peer that never negotiated v1 was ADMITTED" |
| M3 | B3 / P31-71 | liveness conjunct removed (presence-only) | OK | `TestP3171_StaleRecordDoesNotSatisfyRequire` | **RED** 3.08s "was ADMITTED — the floor asks PRESENCE only" |
| M4 | B4a / P31-72 | relayed `dropL3Session` removed | OK | `TestP3172_ChannelCloseDropsL3Record` | **RED** (record survived under the composed id) |
| M5 | B4b / P31-72 | direct `dropL3` set to `func(){}` | OK | `TestP3172_DirectFailedAckLeavesNoRecord` | **RED** 0.07s "the L3 record ... SURVIVED a failed sec_sealed write" |

Every mutation built (`build=OK` for all five — no mutation was reported as red on a build
failure). Restores verified: `git diff --stat` empty and
`grep -rn "MUTANT M" internal/server/` = **0** from disk, per mutation and again at the end.

**Control, unmutated tree, same cells** (`-count=1` each):
```
TestP3169_DualCarrierHoldsNoChannelKeys          -> ok  3.227s
TestP3170_RequireRefusesUnnegotiatedRelayedPeer  -> ok  0.430s
TestP3171_StaleRecordDoesNotSatisfyRequire       -> ok  0.059s
TestP3172_ChannelCloseDropsL3Record              -> ok  0.668s
TestP3172_DirectFailedAckLeavesNoRecord          -> ok  0.052s
```

So each fix's cell does bite its own fix. The cells are honest instruments. What they do not
do is cover the arm in §2 or the sites in §6 — and a biting cell over half a question is how
four self-graded PASSes happened.

---

## 9. Suite (acceptance E) — honest shape

```
$ /opt/data/go/bin/go1.23.12 test ./internal/server/ -count=1 -timeout 1200s
FAIL  github.com/falke-ai-circuit/probe/internal/server  684.111s
$ grep -cE "^--- FAIL" -> 11
```

**11 baseline + no rotating extra on THIS run.** Compared against
`BASELINE_NAMES_487ca5e.txt` (12 names): the 11 observed are a strict subset, the name absent
being `TestP1512CleanupDropsChannelsMuBeforeRelayMu` — the known lock-order flake that passes
alone, exactly as the brief predicted. So: no new name, and I am not writing "zero new" as a
general property — this package rotates an extra under its own parallel load, and one clean run
does not measure the rotation. The rotation is what the brief documents; what I can state is
that on this run (684s, exit failure, 11 `--- FAIL`) the extra name did not appear.

Race arm, shipped cells only, in the same tree:
```
$ go test ./internal/server/ -run 'TestP3169_|TestP3170_|TestP3171_|TestP3172_' -race
ok  github.com/falke-ai-circuit/probe/internal/server  6.828s   (0 race warnings)
```
With my probes in the tree, `-race` reports 2 warnings — both pairing my own unsynchronised
read of `vc.sink` (probe line 209/233) against production's write at `relay_ws.go:1028`. That
is a harness artefact and I say so explicitly because a `-race` hit in a review is exactly the
kind of thing that should not be waved off: the read is mine, the write is production's, and
the shipped-tree run above is the one that measures production.

---

## 10. Method, and where it deviated

- Re-derived P31-68 arm B myself (§3) rather than reading the shipped cell's claim.
- One mutation per fix, built separately from run (§8), because a build break reported as
  "stayed GREEN" is the failure mode the brief names.
- Restores used `git checkout <sha> -- <path>` in a throwaway copy, never `git stash`.
- I did NOT patch production code, did NOT push, did NOT arm/close anything, did NOT touch
  P31-17. Reviewed worktree: `git status --porcelain` = 0 at f5662a8.

Probe sources (outside the reviewed repo, deliberately):
`/opt/data/tmp/probe123/P31/scratch/p3173/internal/server/p3173_rereview_probe_test.go`
Logs: `/opt/data/tmp/probe123/P31/logs/{p3173_suite_f5662a8,mutations_p3173,p3173_race_shipped,p3173_probes_final}.log`

Deviations I hit and corrected, listed because they were nearly errors in the artefact:
1. My first pre-registration cell asserted a `PEER_ADMITTED_DENIED` reconnect — that refusal was
   my own malformed second hello (a truncated `sec_hello`), not the finding. Re-driven to the
   real path, which answers `RELAY_CHANNEL_ALREADY_SEALED` after `sec_finish`.
2. My first stale-record cell claimed a permanent direct lockout. Measurement showed the direct
   path heals; the lockout is relayed-only. The claim is now the narrower, true one (§6).
3. Two `-race` hits were my probe's reads, not production (§9).

---

## 11. What would close this

1. **B1** — one policy key for one channel. Either `relayedChannelIsCarried` also consults the
   composed agent id, or the registration-time re-forward (`relay_ws.go:1018`) also consults
   the channel principal. Add the §2 cell as a shipped test; the current cell cannot see this.
2. **B4a** — move the drop out of `if vc.agentID != ""`. It needs the record's key, which is
   `vc.composedID()` (already on the channel, `relay_sec.go:327-331`) and is set by the
   EXCHANGE, not by registration — so it is available exactly when the record is. Then add the
   same drop to `cleanupRelaySession` (:1430) and `releaseRefusedRelayChannel` (:1358).
3. **B3** — reword the refusal to the fact measured ("another connection holds this id"), or
   make the predicate actually test liveness. The current text is false in the two-socket case.
4. **Q4** — decide, as an operator-policy question, whether `require` forbids carrying; then
   make the flag's documentation match.
5. **Q6** — `swept` at `relay_ws.go:1398` is always 0; the diagnostic line is blind.

---

## 12. Shape (G-SHAPE-FINDING)

`SHAPE parallel relay_blind.go:relayedChannelIsCarried` — a second disposition predicate beside
the existing registration-time policy read at `relay_ws.go:1018` `forwardPolicyFor(agentID)`.
Both sites ask `forwardPolicyFor` for the same channel's fate under different keys; neither
knows about the other. That parallelism is §2's root cause: the fix added a predicate rather
than unifying the one question. Everything else in the chain reuses (`l3SessionLiveFor` is one
predicate behind both floor call sites; `dropL3Session` is one writer behind five sites) — the
carry decision is the one place the chain shipped two answers to one question.

---

VERDICT FIX-FIRST f5662a854517697a96098c2e4f2a77d3aabf76ab (14 files, +1534/-35; suite 11
baseline, no new name this run)
reviewed_by: reviewer (C1-rereview)
verdict_sha_of_head: f5662a854517697a96098c2e4f2a77d3aabf76ab
