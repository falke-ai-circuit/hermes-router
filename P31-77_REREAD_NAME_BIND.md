VERDICT PASS /opt/data/tmp/probe123/P31/P31-77_REREAD_NAME_BIND.md d903ab8b5bc50a82d68b26f5ef330474459e417c suite 835.316s exit1 11 FAIL | NEW 0 | DROPPED 1 (TestP1512)

# P31-77 — independent re-read of the name binding at d903ab8 (P31-76b)

Reviewer: reviewer=name-bind-reread. Review object: commit d903ab8 (base 47689cc), read in a
throwaway worktree at that pin. Probes live OUTSIDE the reviewed tree. No production patch, no push,
no arm/close, P31-17 untouched. Reviewed worktree `wt-p3177` porcelain=0 at d903ab8 at close.

Inherited assumption, kept: two prior PASSes on this arm were overturned by the next read, so the
default is "same defect, new label" until measured otherwise. What follows is measurement.

---

## A1 — the registration binding arm (B in the acceptance list)

Probe: `zz_p3177_reviewer_probe_test.go` (mine, in `wt-p3177-mut`, not shipped).
It drives its own attack on the shipped rig: complete the sealed exchange as X (pinned K2), then
send the registration sealed under X's keys but DECLARING Y, and sample the server AT THE INSTANT
the refusal frame lands, then again after a settle, then reconnect as X on a fresh channel.

```
$ go test ./internal/server -run 'TestP3177_A1_RefusalTimingAndNoOrphan' -count=1 -v
zz_p3177_reviewer_probe_test.go:84: A1 fixture: exchange completed, record installed under "relay/p3177-r1/p3177-offer-x"
zz_p3177_reviewer_probe_test.go:118: A1 at-refusal: sawRefusal=true code="PEER_ADMITTED_DENIED"
zz_p3177_reviewer_probe_test.go:119: A1 at-refusal state: admitted="" reg(X)=n reg(Y)=n rec(X)=n rec(Y)=n
zz_p3177_reviewer_probe_test.go:120: A1 at-refusal reason: PEER_ADMITTED_DENIED: relay p3177-r1 channel 97: the sealed exchange proved "p3177-offer-x" (sec_hello.agent_id, signed) but this registration declares "p3177-reg-y" — a session's keys are bound to the name that negotiated them, and the record it installed has been dropped
zz_p3177_reviewer_probe_test.go:137: A1 settled state: admitted="" reg(X)=n reg(Y)=n rec(X)=n rec(Y)=n
zz_p3177_reviewer_probe_test.go:146: A1 reconnect after refusal: refusal="" payload=true reason=""
--- PASS: TestP3177_A1_RefusalTimingAndNoOrphan (3.34s)
```

Reading, each element a separate measurement:
- REFUSAL EXISTS and names the proven id: code `PEER_ADMITTED_DENIED`, reason quotes both names.
- REFUSAL PRECEDES ANY RECORD/ROW: at the instant the refusal frame is read off the wire,
  `reg(X)=n reg(Y)=n` — no registry row minted under either spelling — and `admitted=""`, so the
  channel was never admitted as Y. This is the exact defect P31-75 found, absent.
- THE DROP IS ALREADY DONE at that same instant (`rec(X)=n`), and stays done after a settle. The
  drop call sits on the same goroutine, before `refuseRelayChannel` writes the frame
  (`relay_ws.go:990-992` ahead of the refusal at `:993`), which is why a wire-ordered sample can
  assert it.
- THE NAME IS NOT LOCKED OUT: the same peer reconnects on channel 98 as X and is answered with
  `sec_challenge` (payload=true, no refusal). A refusal that left keys behind would have been
  refused `RELAY_CHANNEL_ALREADY_SEALED` for the life of the process.

### A1.1 The drop is load-bearing (mutant M1, my own, not the author's)

Refusal kept, the two drop calls removed:

```
$ sed mutation at relay_ws.go:991-992 (// REVIEWER MUTANT M1: refusal kept, DROP REMOVED.)
$ go build ./...   → BUILD_EXIT=0     (a build break is a build error, never a red cell)
$ go vet ./internal/server → VET_EXIT=0
$ go test ./internal/server -run 'TestP3177_A1_RefusalTimingAndNoOrphan' -count=1 -v
zz_p3177_reviewer_probe_test.go:173: A1 at-refusal state: admitted="" reg(X)=n reg(Y)=n rec(X)=Y rec(Y)=n bound(X)=n bound(Y)=n
zz_p3177_reviewer_probe_test.go:183: ORPHAN AT REFUSAL: the proven record "relay/p3177-r1/p3177-offer-x" is still installed when the refusal lands — the drop did not precede the refusal
zz_p3177_reviewer_probe_test.go:200: STATE APPEARED AFTER THE REFUSAL: ... rec(X)=Y ...
--- FAIL: TestP3177_A1_RefusalTimingAndNoOrphan (1.62s)
$ git checkout d903ab8 -- internal/server/relay_ws.go
$ grep -c 'REVIEWER MUTANT M1' internal/server/relay_ws.go → 0
$ git diff d903ab8 -- internal/server/relay_ws.go | wc -l → 0
```

The two claims the author says are separable ARE separable and both measured: refusal without drop
leaves the orphan (M1 red); head leaves none (A1 green). The author's mutant (`false && proven != ""`)
did not cover this arm; M1 does.

### A1.2 Anomaly in my own probe — recorded, not folded

The FIRST run of the A1 probe (20:57) printed an orphan at refusal on unmodified head.
It did not reproduce: 20 consecutive reruns and a further 40 (60 total) printed `rec(X)=n`, and an
independent ledger dump (`zz_p3177_reviewer_probe2_test.go`) printed every key at the refusal:

```
$ go test ./internal/server -run 'TestP3177_A1b_LedgerDump' -count=1 -v
zz_p3177_reviewer_probe2_test.go:49: LEDGER[after-exchange] l3=[relay/p3177-r1/p3177-offer-x] sealed=[relay/p3177-r1/p3177-offer-x]
zz_p3177_reviewer_probe2_test.go:79: sawRefusal=true
zz_p3177_reviewer_probe2_test.go:80: LEDGER[at-refusal] l3=[] sealed=[]
zz_p3177_reviewer_probe2_test.go:83: LEDGER[settled] l3=[] sealed=[]
zz_p3177_reviewer_probe2_test.go:86: dropL3Session("relay/p3177-r1/p3177-offer-x") returned false at settled time
--- PASS: TestP3177_A1b_LedgerDump (1.23s)
```

So: 60/61 clean, one unexplained sample, mechanism (same-goroutine order drop→refuse) says clean is
the correct answer. I report the one-off rather than dropping it; it is not a basis for a verdict in
either direction, and anyone re-running this should know it exists.

---

## A2 — what decides "proven": every writer of secBound (C in the acceptance list)

```
$ grep -rn "secBound" --include=*.go . | grep -v "_test.go"
./internal/server/relay_ws.go:233:	// secBound is the BARE name the completed exchange bound on this channel:
./internal/server/relay_ws.go:243:	secBound string
./internal/server/relay_sec.go:345:	return vc.secBound
./internal/server/relay_sec.go:522:		vc.secBound = hello.AgentID
```

One declaration, one reader (`boundName()`), ONE writer: `relay_sec.go:522`, immediately beside
`vc.secComposed = composed` (`:521`), inside `runRelayedHandshake` after
`negotiateSealedHandshakeOver` returned successfully. Verified in source: `""` is the zero value and
nothing else assigns the field; there is no path that sets it before or without the exchange.

Answer to the question asked: **NO — an unverified path cannot set secBound.** A name written by an
unauthenticated path would have to be written by a second writer, and there is none. `hello.AgentID`
is the value the transcript T is built from and K2 (`agent_pub`) signs, so "proven" means signed,
not merely "present".

Consumer (`relay_blind.go:203-231`): PROVEN wins outright and the answer is recorded under
`relayedL3ID(relayID, proven)`; CLAIMED only applies when `boundName()==""`; WEAK records nothing.
`recordCarryDecision` stores both the answer and the key it came from, so `carryKey` cannot drift
from `boundName()` later.

---

## A3 — cleartext (E2E-off) exposure, for the requester (D in the acceptance list)

Probe: `zz_p3177_reviewer_probe6_test.go`, E2E off, two operator rows that genuinely disagree
(X=local, Y=relay_all; fixture asserts both resolve as expected).

```
$ go test ./internal/server -run 'TestP3177_A3_CleartextSplitExposure' -count=1 -v
A3 arm A: claim="p3177e-clear-x" bound="" admitted="relay/p3177e-r1/p3177e-clear-x" carryKey="relay/p3177e-r1/p3177e-clear-x" forwardArrivalCalls=0
A3 arm B: claim="p3177e-clear-y" bound="" admitted="relay/p3177e-r1/p3177e-clear-y" carryKey="relay/p3177e-r1/p3177e-clear-y" forwardArrivalCalls(delta)=1 carriedAs="relay/p3177e-r1/p3177e-clear-y"
A3 RESULT: armB admitted=true forwardArrival=true → carrier-and-endpoint=true (boundName empty ⇒ no PROVEN tier, no refusal arm)
--- PASS: TestP3177_A3_CleartextSplitExposure
```

Factual exposure, stated as measured and no wider:
1. `boundName` is empty in both arms — with no transcript there is no PROVEN tier at all, so the
   disposition runs entirely on a name the peer WROTE (CLAIMED) and `carryDecision` freezes that
   answer for the channel's life.
2. The peer therefore selects WHICH operator row governs it, by declaring a name. Claiming a
   `local` row keeps the channel here (forwardArrival=0); claiming a `relay_all` row sends it
   upstream (delta=1) and the operator's row on the claimed name is the one consulted.
3. The registration refusal arm cannot fire on this transport: it compares the proven name against
   the declared name, and on cleartext there is no proven name.
4. Scope, honestly bounded: `admitted=true` alongside `forwardArrival=true` in arm B is the SHIPPED
   `relay_all` semantics (register locally and recurse upstream), not a new defect introduced here
   — the carry path sets `vc.sink` and the registration still runs (`relay_ws.go:1161-1178`).
   What is new is not the shape; it is that the NAME choosing that shape is unauthenticated.

This is the requester's call, not mine: the question is whether an E2E-off hop may carry at all,
and if so whether a cleartext name may select a per-agent policy row. I do not decide it.

---

## A4 — teardown, the filed name, and a gap this unit did NOT create

Teardown at `relay_ws.go:1432-1444`: drops `filed := vc.composedID()`; if `filed != agentID` it logs
`CLOSING WITH A SPLIT NAME` and drops BOTH spellings; then drops `vc.agentID`. Can the two still
differ after this unit? Only for a channel that never registered (the refusal arm refuses mismatches),
so the split branch is a belt-and-braces net, correct and unreachable on the admitted path. Two drops
for two spellings cannot take a live session's record: the whole block is inside the `owned` check
(`s.conns[vc.agentID] == vc`, P28-14/P30-15), so a displaced session's names are untouched.

The real gap is adjacent and pre-existing — measured, both at head and by inspection at the parent:

```
$ python3 - (print cleanupRelaySession at 47689cc and at d903ab8)
  both: `if vc.agentID != "" { sweep = append(sweep, vc) }` ... and no dropL3Session in the sweep
$ go test ... -run 'TestP3177_A4_LinkDeathBeforeRegistration'
A4 after link death: record("relay/p3177b-r1/p3177b-peer") present=true
A4 SURVIVOR: ... cleanupRelaySession sweeps only channels with agentID != ""
$ go test ... -run 'TestP3177_A4c_SurvivorBlocksFinish'
A4c: survivor after pre-registration link death = true
[server] relay p3177d-r1 channel 69] sealed handshake REFUSED: RELAY_CHANNEL_ALREADY_SEALED (... link p3177d-r1 already holds an L3 record for "p3177d-peer" ...)
A4c: restart terminal frame="" refusal="RELAY_CHANNEL_ALREADY_SEALED" payload=false
A4c LOCKOUT CONFIRMED: a pre-registration link death leaves "relay/p3177d-r1/p3177d-peer" installed, and the restart's own handshake is refused ...
```

A relay that dies after the exchange but before the registration frame leaves the L3 record behind,
and because the relayed install is `recordL3SessionIfAbsent`, the same principal's next handshake
on that link is refused `RELAY_CHANNEL_ALREADY_SEALED` for the life of the process. Same class as
P31-73's B4a residue (`cleanupRelaySession ... never calls dropL3Session`), which is already on the
record; `channel_close` has the same `vc.agentID != ""` gate (`:1376`) and the same consequence.

Attribution, because it decides whether this kills this unit: the code is identical at 47689cc
(parent), so it is INHERITED, not introduced by d903ab8, and the unit's claim ("teardown drops the
FILED name") is true of the arm it changed. It is an open item for the P31-72/P31-68 B4a family, not
a delta defect — but it is the one path where a name the exchange proved stays owned by a dead link.

---

## A5 — does anything re-derive a name independently? (grep, call sites named)

```
$ grep -rn "forwardPolicyFor" --include=*.go . | grep -v "_test.go"
relay_blind.go:226:	carries := s.forwardPolicyFor(key)        ← the ONE disposition
forward_policy.go:630:	policy := s.forwardPolicyFor(agentID)     ← forwardArrival, downstream of the decision
(+ definitions/comments at forward_policy.go:847, relay_delete.go:54, forward_persist.go:166/195, relay_ws.go:754)

$ grep -rn "relayedL3ID(" --include=*.go . | grep -v "_test.go"
relay_sec.go:66:  func relayedL3ID(relayID, bareName string) string     ← ONE composer
relay_sec.go:90:  composed := relayedL3ID(relayID, hello.AgentID)    ← install
relay_sec.go:502: composed := relayedL3ID(sess.relayID, hello.AgentID) ← exchange
relay_blind.go:216: key = relayedL3ID(session.relayID, proven)       ← PROVEN tier
relay_blind.go:222: key = relayedL3ID(session.relayID, name)         ← CLAIMED tier
relay_ws.go:990:  filed := relayedL3ID(session.relayID, proven)      ← refusal arm

$ grep -rn "composedID()" --include=*.go . | grep -v "_test.go"
relay_ws.go:782:  s.openRelayedEndpointFrame(payload, vc.composedID(), principal)  ← endpoint dispatch
relay_ws.go:1026: if filed := vc.composedID(); filed != "" && filed != agentID    ← teardown split check
relay_ws.go:1433: filed := vc.composedID()                                        ← teardown
```

No parallel composer and no second question: there is exactly one spelling function (`relayedL3ID`)
and one disposition (`relayedChannelCarries`), and the registration site does not re-ask
`forwardPolicyFor` — it reads the recorded decision (`relay_ws.go:1161`, short-circuited by
`carryDecision()` when decided). The advertised split-name assertion is live at `:1026`. One residual
re-ask exists by design: an UNDECIDED channel reaching registration is asked with `bare`, which
composes the same id the old line resolved; it records the answer then, so the channel is still asked
once.

---

## A6 — regression of the earlier closures

Shipped chain re-run at d903ab8 without any probe staged:

```
$ go test ./internal/server -run 'TestP2813|TestP3169|TestP3170|TestP3171|TestP3172|TestP3174|TestP3176|TestP2805' -count=1 -v
ok  ... 26.768s   — 24 cells, 0 FAIL:
  TestP2813_RefusedArrivalKeepsLaterArrivalsMutex
  TestP3169_EndpointStillNegotiates / DualCarrierHoldsNoChannelKeys
  TestP3170_RequireRefusesUnnegotiatedRelayedPeer / RequireAdmitsNegotiatedRelayedPeer
  TestP3171_StaleRecordDoesNotSatisfyRequire / LiveRecordStillAdmitted
  TestP3172_ChannelCloseDropsL3Record / ReconnectAfterCloseStillWorks / DirectFailedAckLeavesNoRecord
  TestP3174_PerAgentCarryIsBlind / DefaultCarryStillBlind / PerAgentEndpointStillNegotiates
  TestP3176_MismatchedNameRefusedBeforeRecord / DispositionUsesProvenName / ProvenNameOutranksClaim
             / ReconnectAfterCloseWorks / MatchingNameStillNegotiates
  TestP2805_* (6)
```

P31-69 (carry-blind), P31-70 (require floors relayed), P31-71 (liveness), P31-72 (teardown drop),
P31-74 (per-agent blind), P2805: none weakened. P31-72's drop is additionally proven load-bearing by
M2 below, which is stronger evidence than the cells passing.

---

## F — second mutation, beyond the author's (M2)

The author's only mutant disabled the PROVEN tier. M2 attacks the teardown drop instead — refusal
arm untouched, the admitted-path L3 drop at `relay_ws.go:1440` removed:

```
$ go build ./...  → BUILD_EXIT=0 ;  go vet ./internal/server → VET_EXIT=0
$ go test ./internal/server -run 'TestP3172_ChannelCloseDropsL3Record|TestP3172_ReconnectAfterCloseStillWorks|TestP3176_ReconnectAfterCloseWorks' -count=1 -v
--- FAIL: TestP3172_ChannelCloseDropsL3Record (3.12s)
    P31-68 B4a: the L3 record for "relay/p3172-r1/p3172-peer" SURVIVED channel_close ...
--- FAIL: TestP3172_ReconnectAfterCloseStillWorks (2.31s)
    the reconnect's finish was answered by the refusal RELAY_CHANNEL_ALREADY_SEALED ... instead of sec_sealed
$ git checkout d903ab8 -- internal/server/relay_ws.go
$ grep -c 'REVIEWER MUTANT M2' internal/server/relay_ws.go → 0 ; grep -c 'REVIEWER MUTANT M1' → 0
$ git diff d903ab8 -- internal/server/relay_ws.go | wc -l → 0
```

MUTANT absent from disk, both mutants, diff empty. The teardown drop is load-bearing on the
registered path, and removing it reproduces the lockout shape on the reconnect cell.

---

## G — suite, honest shape

```
$ go test ./internal/server -count=1 -timeout 1200s   (background, sanitised toolchain)
FAIL	github.com/falke-ai-circuit/probe/internal/server	835.316s
$ grep -c '^--- FAIL' suite.out → 11
TestCredentialExec_Negatives
TestCredentialExec_RedactsAllSinks
TestP1904_CredentialsGetBodiesNeverCarryToken
TestP1904_RotateAgentEndToEnd
TestP19R26_PostRestartIdempotentRerotate
TestP19R26_RestartKeepsRotatedToken
TestP19R26_RotationsPersistIncrementally
TestP2107_RotationReformsOneNodeOnly
TestP2108_DeadHopStaysNamed
TestP2108_TwoHopChain
TestP818ExecRefusesMismatchedJobClaim
```

Against `/opt/data/tmp/probe123/P31/BASELINE_NAMES_487ca5e.txt`, both directions:

```
$ comm -13 base.txt fails_head.txt   →   (empty)      # NEW: none
$ comm -23 base.txt fails_head.txt   →   TestP1512CleanupDropsChannelsMuBeforeRelayMu
```

11 FAIL, no new name on THIS run, one baseline name absent — `TestP1512`, the known lock-order
flake. I do not claim "zero new" as a property: five distinct cells have rotated through the extra
slot across this chain, and this is one run.

Toolchain: `GOROOT=/opt/data/sdk/go1.23.12 ... /opt/data/go/bin/go1.23.12`. Build `BUILD_EXIT=0`,
`VET_EXIT=0` at d903ab8 before any mutation.

---

## Shape finding (G-SHAPE-FINDING)

SHAPE reuse internal/server/relay_sec.go:relayedL3ID — the unit adds no second name composer and no
second disposition; it adds one field (`secBound`), one reader (`boundName`) and ranks the existing
composer's output PROVEN > CLAIMED > WEAK at `relay_blind.go:203-231`. The only new call site of the
composer is the refusal arm at `relay_ws.go:990`, which uses the same function.

## Hostile attacks run (3 named, 0 unaddressed)

1. Register as Y while authenticated as X, and sample before the refusal can be observed to hide an
   install → refused, no row, no admission, record already dropped (A1, 60/61 runs; the one outlier
   is reported above, not suppressed).
2. Refusal present, drop removed — the "admissible but harmless" story → M1 RED, orphan present, so
   the drop is load-bearing, not decorative.
3. Kill the relay link after the exchange but before registration — the arm the unit did not touch →
   record survives and the next handshake is refused for the life of the process (A4). Inherited
   from 47689cc, named as an open item, not scored against this unit's claim.

## Drift check

Request-drift: the request is "does the registration bind the ONE name the exchange proved" — that
is what was measured, not a broader audit. Implementation-drift: the diff's prose claims (drop
precedes refusal; registration refuses a mismatch; teardown drops the filed name; disposition
decided once from THE name) each have a measurement above; the one claim the diff does NOT make and
I decline to extend is that link death is safe. Verification-drift: my own first probe sample
disagreed with 60 later ones and with an independent ledger dump — recorded in A1.2 rather than
resolved by preferring the convenient reading.

## Open items carried forward (not this unit's fix list, and not mine to close)

- A4: `cleanupRelaySession` (and `channel_close`'s `vc.agentID != ""` gate) leave an L3 record when
  the link dies between exchange and registration → permanent `RELAY_CHANNEL_ALREADY_SEALED` on that
  link+name. Pre-existing at 47689cc; belongs to the P31-72/P31-68 B4a family.
- A3: cleartext (E2E-off) name selection — the requester's policy call.

## Verdict

PASS. B1 as stated for this unit — one name, chosen by the verified handshake, refused before any
record installs, with the orphaned record dropped and the proven name still usable — is measured
true by my own probe, and the drop is proven load-bearing by a mutant the author did not run. The
suite is 11 FAIL with no new name on this run and one known flake absent. The two live issues I
found are named above: one inherited (A4), one policy (A3).

---
reviewed_by: reviewer=name-bind-reread
verdict: PASS
verdict_sha_of_head: d903ab8b5bc50a82d68b26f5ef330474459e417c
