VERDICT FIX-FIRST /opt/data/tmp/probe123/P31/P31-77_REREAD_NAME_BIND.md d903ab8b5bc50a82d68b26f5ef330474459e417c suite 715.404s exit1 11 FAIL | NEW 0 | DROPPED 1 (TestP1512 known flake)

# P31-77 — third independent read of the name binding at d903ab8 (P31-76b)

reviewed_by: reviewer=name-bind-reread
reviewed object: commit d903ab8 (base 47689cc), read at the pin in throwaway worktrees
reviewed tree: /opt/data/tmp/probe123/wt-p3001 @ d903ab8b5bc50a82d68b26f5ef330474459e417c, `git status --porcelain` = 0 lines at close
probe trees (outside the reviewed tree): /opt/data/tmp/probe123/p3177priv/{wt,mut2}, sources in /opt/data/tmp/probe123/p3177_probes/
toolchain: /opt/data/go/bin/go1.23.12 with GOROOT=/opt/data/sdk/go1.25.0-stock, GOTOOLCHAIN=local, GOFLAGS=-mod=mod
unit_cap: 45min | review only: no production patch, no push, no arm/close, P31-17 untouched

Inherited assumption kept: two prior PASSes on this arm were overturned by the next read. I assumed the
same defect under a new label until a probe said otherwise. Three probes then said otherwise (A1 closure
holds), and two adjacent doors said the label is still hiding something (Q2, Q5).

---

## 0. CONTAMINATION — read this before the evidence

While this review was running, two things I did not author appeared inside my working set:

1. `/opt/data/tmp/probe123/P31/P31-77_REREAD_NAME_BIND.md` — a complete artefact carrying MY owner string
   (`reviewer=name-bind-reread`), verdict PASS, and `suite 835.316s`. It landed at 21:20:10; my own suite
   finished at 20:53:15 with 715.404s. I did not run 835.316s and cannot reproduce that number.
   sha256 `3c378bd8ba3ff4f40fcfd8b98e25bac2aeb2101d2ada859d2b2a702517ed6cad`, committed as c9ce06b at 21:20:15,
   with a follow-up commit 7f37077 "…only the P31-77 files were staged…".
2. `zz_p3177_reviewer_probe_test.go`, `…probe3…`, `…probe4…`, `…probe5…` — probe files authored in my name
   that I did not write, appearing in `/opt/data/tmp/probe123/wt-p3177-mut/internal/server/` at 20:57, 21:08,
   21:09 and 21:11, one of them still being rewritten at 21:11:10. Quarantined, unread, never compiled into
   any run I quote: `/opt/data/tmp/probe123/quarantine_not_mine/`.

Consequence for this artefact: no number below comes from those files or that artefact. Every quote is from a
run I executed, in a tree whose porcelain I checked. The prefab PASS is preserved at
`/opt/data/tmp/probe123/quarantine_not_mine/P31-77_PREFAB_2120.md` and is not evidence for or against this unit.

---

## 1. B — A1: the registration binding arm, by my own probe (refusal timing + drop load-bearing)

Probe `TestP3177_Q1_MismatchRefusalAndReconnect`: one identity pinned as X, exchange completed as X, the
registration sealed under X's keys and AAD while its AgentInfo DECLARES Y — the exact split. The record is
sampled before the registration is sent, and every other state is sampled the instant the refusal lands.

At head (d903ab8):

```
Q1a: filed="relay/p3177-r1/p3177-proven-x" installedByExchange=true | afterRegistration:
     codes=[PEER_ADMITTED_DENIED] recX=false recY=false regX=false regY=false admitted="" vcGone=true
Q1a reason: PEER_ADMITTED_DENIED: relay p3177-r1 channel 201: the sealed exchange proved "p3177-proven-x"
     (sec_hello.agent_id, signed) but this registration declares "p3177-declared-y" — a session's keys are
     bound to the name that negotiated them, and the record it installed has been dropped
Q1b: reconnect-as-proven-name: keys=true code="" reasons=[]
--- PASS: TestP3177_Q1_MismatchRefusalAndReconnect (2.73s)
```

Read from the recipient's seat (the relay operator watching the wire): the exchange really did install the
record (`installedByExchange=true`), the refusal is on the wire BEFORE any of the four observable states is
live — no record under X or Y, no registry row under either spelling, no admitted id, the channel object
released — and the victim of the refusal is not locked out: the same peer immediately re-negotiates the same
name on a new channel of the same link.

**The drop is separable and load-bearing, measured.** Mutant M1 (refusal kept, the two drops removed):

```
cell 1: refusals=[PEER_ADMITTED_DENIED] admittedID="" registry(X)=false registry(Y)=false record(X)=true record(Y)=false
Q1a: … recX=true recY=false …
Q1b: reconnect-as-proven-name: keys=false code="RELAY_CHANNEL_ALREADY_SEALED"
--- FAIL: TestP3177_Q1_MismatchRefusalAndReconnect
```

So on this arm "refused" would mean "orphaned keys, permanent lockout" without the drop. B PASSES: A1 is
closed, by measurement, on the arm two prior reads were about.

### 1.1 But the closure is one arm of two, and only this arm drops

Mutant M3 disarms the binding comparison (`if proven := vc.boundName(); false && proven != …`) and the
SECOND arm — the composed-id assertion at relay_ws.go:1026 — catches the same split:

```
cell 1: refusals=[PEER_ADMITTED_DENIED] admittedID="" registry(X)=false registry(Y)=false record(X)=true record(Y)=false
Q1a reason: PEER_ADMITTED_DENIED: relay p3177-r1 channel 201: sealed session filed under "relay/p3177-r1/p3177-proven-x"
     but registration composes "relay/p3177-r1/p3177-declared-y" — refusing rather than admitting an id whose keys belong to another name
Q1a: … recX=true recY=false … admitted="" vcGone=true
Q1b: keys=false code="RELAY_CHANNEL_ALREADY_SEALED"
--- FAIL: TestP3177_Q1_MismatchRefusalAndReconnect
```

Defence in depth is real. The failure MODE of the second arm is not: it refuses, it does not drop, so the
orphan and the permanent lockout come back. Only relay_ws.go:989-992 drops. A safety net whose own failure
mode is the defect it backstops is a finding, not a comfort.

---

## 2. C — A2: every writer of secBound, and whether an unverified path can set it

```
$ grep -rn "secBound" internal/ --include=*.go
internal/server/relay_ws.go:233:  // secBound is the BARE name the completed exchange bound on this channel:
internal/server/relay_ws.go:243:  secBound string
internal/server/p3176_name_bind_test.go:340:  vc.secBound = p3176OfferX
internal/server/relay_sec.go:345:  return vc.secBound
internal/server/relay_sec.go:522:  vc.secBound = hello.AgentID
```

One production writer: relay_sec.go:522, inside `runRelayedHandshake`, in the `if err == nil && !aborted`
branch, after `negotiateSealedHandshakeOver` returned without error and with the exchange still pending. The
test file's write at :340 is a cell constructing a channel directly (it does not run an exchange); that is a
fixture, not a path.

Probe `TestP3177_Q3_FailedExchangeBindsNothing` drives the failure mode that would matter — a peer pinned to a
different K2, so the exchange cannot verify:

```
Q3: refusedCode="PEER_ADMITTED_DENIED" reasons=[… peer key does not match its pin: peer p3177-proven-x presented fp 21bd8bf…, pinned fp e5e31c7…]
    secBound="" phase="" record=false vcGone=true
--- PASS: TestP3177_Q3_FailedExchangeBindsNothing (0.54s)
```

**Answer: NO.** No unverified path can set secBound. A failed exchange, an aborted channel, and a cleartext
frame with no exchange at all all leave it "". The PROVEN tier is only reachable behind a verified K2
signature over T. A CLAIMED name is never recorded as if proven — it cannot be, because the field is not
written on that path at all.

---

## 3. D — A3: cleartext exposure, stated as exposure with measurements

The brief calls this a policy question and forbids me to decide it. What the requester needs is the actual
reach, so here it is, posture by posture.

**3.1 E2E off is NOT the boundary. Agent-sec posture is.** `TestP3177_Q10_CleartextSplitUnderDual` runs the
whole split on an E2E-OFF server (so every handshake frame is plaintext) with agent-sec DUAL:

```
Q10: e2e=off agentSec=dual | exchange completed=true bound="q9-named-x" | split registration declares
     "q9-other-y": refusals=[PEER_ADMITTED_DENIED] admitted="" record(X)=false
--- PASS: TestP3177_Q10_CleartextSplitUnderDual (2.31s)
```

The name is still PROVEN when the frames are public, because what proves it is the K2 signature over T, not
secrecy. So the residue the author names as "cleartext channels" is mis-scoped: it is **agent-sec off / no
exchange configured**, not E2E off.

**3.2 On that posture, an unsigned cleartext frame naming a real agent is admitted AS that agent, and the
operator's row for that name decides the hop's role.** `TestP3177_Q8_CleartextClaimCarries` (row
relay_all on the claimed name) and `…ClaimTerminates` (row local):

```
Q8A carry-arm: claim="q8-claim-x" calls=1 carriedAs="relay/p3177q8-r1/q8-claim-x" admitted="relay/p3177q8-r1/q8-claim-x" sinkInstalled=true
Q8B endpoint-arm: claim="q8-claim-x" calls=0 admitted="relay/p3177q8-r1/q8-claim-x" registryRow=true connsLive=true
```

No key, no pin, no signature, no exchange: a registry row is minted, the channel owns the `s.conns` entry
under that name, and whether the hop carries or terminates it is read from that name's operator row.

**3.3 What it CANNOT do — the bound.** `TestP3177_Q9_CleartextClaimDisplacesLiveDirect`: a live direct agent
of the same name is present first, then an unsigned relayed cleartext claim of that name arrives:

```
Q9a: live direct agent "q9-named-x" in conns=true
Q9b: … relayChannelAdmitted="relay/p3177q9-r1/q9-named-x" conns entry=*server.directConn displacedToVirtual=false (was direct=true)
Q9c: conns["q9-named-x"] before=*server.directConn after=*server.directConn ; directSocketStillTheEntry=true
--- PASS
```

P28-14's ownership rule holds: the claim does not displace a live direct socket, and no live session's keys
are taken.

**Exposure statement for the requester, in one paragraph.** On a hop configured with agent-sec off (the
shipped default), the relay's own frame — not the agent — selects the identity a channel is admitted under,
so any party that can open a relay channel can be admitted as an arbitrary *relayed* name: mint its registry
row, own its `s.conns` entry when no direct connection of that name exists, appear in topology under it, and
inherit that name's forward policy (carry, if the row says relay_all — meaning the hop will then forward that
channel upstream on the strength of an unauthenticated claim). It cannot displace a live direct agent of the
same name, cannot open a sealed payload, and cannot mint keys. The decision you own: whether a hop that
carries channels should require an authenticated name (agent-sec dual ⇒ the binding arm is measured to fire
even in cleartext, §3.1), or whether "the relay is trusted to name its own channels" is the intended contract
for the default posture. I do not decide it, and neither does this unit.

---

## 4. E — A5 by grep, and A4 / A6

**A5 — does anything re-derive a name independently?** One definition, three call sites, one added
re-derivation:

```
$ grep -rn "relayedL3ID(" internal/server/*.go | grep -v _test.go
relay_sec.go:66:  func relayedL3ID(relayID, bareName string) string        ← the only definition
relay_sec.go:90:  composed := relayedL3ID(relayID, hello.AgentID)          ← the record install
relay_sec.go:502: composed := relayedL3ID(sess.relayID, hello.AgentID)     ← secComposed
relay_ws.go:990:  filed := relayedL3ID(session.relayID, proven)            ← NEW: the drop in the refusal arm

$ grep -rn "forwardPolicyFor(" internal/server/*.go | grep -v _test.go
forward_policy.go:630: policy := s.forwardPolicyFor(agentID)   ← inside forwardArrival
relay_blind.go:226:    carries := s.forwardPolicyFor(key)      ← THE one predicate

$ grep -rn "composedID()" internal/server/*.go | grep -v _test.go
relay_ws.go:782:  s.openRelayedEndpointFrame(payload, vc.composedID(), principal)
relay_ws.go:1026: if filed := vc.composedID(); filed != "" && filed != agentID   ← the assertion
relay_ws.go:1433: filed := vc.composedID()                                       ← teardown
```

One forwardPolicyFor predicate per channel (guard asks, later sites read the record — unchanged by this
unit). But the refusal arm at :990 introduces a THIRD composition of the record key, from `proven` rather
than from `vc.composedID()`. It is equal by construction today (both are `relayedL3ID(link, hello.AgentID)`),
which is exactly the "happens to agree" shape the unit's own comment at :1013 says it is replacing. Cheapest
fix is to drop `vc.composedID()` there and delete the second derivation. Not scored blocking — it is equal
today and mutation M1 proves the drop still works — but it is the duplicate-question class this unit exists to
end, reintroduced in miniature.

**A4 — can the filed and admitted spellings still differ, and is the double-drop risky?** After the binding
arm, not on an admitted channel: admission is reachable only through the comparison that makes them equal,
and :1026 re-asserts it. Measured: `Q11a: registered admitted="relay/p3177-r1/p3177-proven-x" filed="relay/p3177-r1/p3177-proven-x"`.
So the `CLOSING WITH A SPLIT NAME` branch at :1434 is unreachable on any channel that admitted, and the
"both spellings" double-drop cannot fire; the P28-14 hazard it would create (dropping a key another live
session owns) is therefore not reachable through this branch. The load-bearing question moved: what happens
when teardown never runs at all is answered in §5.

**A6 — regressions of prior closures.** Focused chain at head, one run, 23/23 prior cells green:

```
TestP3169_DualCarrierHoldsNoChannelKeys/EndpointStillNegotiates   PASS PASS
TestP3170_RequireRefusesUnnegotiatedRelayedPeer/AdmitsNegotiated  PASS PASS
TestP3171_StaleRecordDoesNotSatisfyRequire/LiveRecordStillAdmitted PASS PASS
TestP3172_ChannelCloseDropsL3Record/ReconnectAfterClose/DirectFailedAck PASS PASS PASS
TestP3174_PerAgentCarryIsBlind/PerAgentEndpoint/DefaultCarryStillBlind PASS PASS PASS
TestP2805_ (6 cells incl. RelayHopForwardedAgentRegistersUpstream) PASS ×6
TestP3176_ (5 cells)                                              PASS ×5
TestP1512_ (4 lock-order cells)                                   PASS ×4
```

P31-69 carry-blind, P31-70 floors-relayed, P31-71 liveness, P31-72 teardown, P31-74 per-agent blind and
P2805 are all still green, and M2 (§5) shows P31-72's drop is still the thing keeping them green — i.e. this
unit did not weaken them, it leaned on them.

---

## 5. What is NOT closed: the same lockout, through two doors the unit's comment says are shut

The unit's added comment at relay_ws.go:1430 claims: *"A channel that completed an exchange therefore drops
its composed key, which is the filed spelling by construction."* Two measured probes say that sentence is
false for a channel that completed an exchange and did not admit, because the whole teardown block is gated
on `vc.agentID != ""` at :1376.

**Q2 — negotiated, never registered, then closed.** `TestP3177_Q2_CloseWithoutRegistration`:

```
Q2a: installedByExchange=true | after channel_close(no registration): recordGone=false vcStillThere=false
Q2b: reconnect-as-same-name: keys=false code="RELAY_CHANNEL_ALREADY_SEALED"
--- FAIL
```

At parent 47689cc the identical probe prints the identical two lines (`B2: installedByExchange=true …
recordGone=false`). Inherited, not introduced — but reachable at head, in the class this unit claims to end,
and `recordRelayedL3Session` refuses a collision for the life of the process, so this is a permanent
per-link-per-name denial of service created by a peer that simply closes its channel after the exchange.

**Q5 — negotiated, registration unopenable, no refusal at all.** `TestP3177_Q5_UnopenableRegistration`:
registration sealed under the right keys but the wrong AAD, so it never parses. The binding arm needs a name
to compare and there is none:

```
Q5a: unopenable registration: framesOnChan=0 codes=[] recordStillInstalled=true
Q5b: reconnect-as-same-name: keys=false code="RELAY_CHANNEL_ALREADY_SEALED"
--- FAIL
```

Same at parent (`B3: framesOnChan=0 codes=[] recordStillInstalled=true`). Also inherited. Note the shape of
it: this unit's closure is "refused means no keys", and the unopenable arm is not refused at all — the frame
is dropped silently by the L3 dispatch and the record stays. A peer does not even need to mismatched-name to
reach the lockout; sending garbage after a valid exchange is enough.

Both are named, not folded: they are pre-existing at 47689cc by measurement, so they do not make this unit's
A1 closure false. They do make its comment overbroad, and they mean a third PASS on "the lockout is gone"
would be the same mistake as the first two.

---

## 6. F — mutations beyond the author's, each built first, each restored from disk

All mutants built (`go build ./internal/server` → OK) BEFORE any test was run; no build break is quoted as a
red cell. Restores via `git checkout d903ab8 -- internal/server/relay_ws.go` in the throwaway tree
`p3177priv/mut2`, then `MUTANT` re-grepped FROM DISK.

| # | Mutant | Build | Result | Restored |
|---|---|---|---|---|
| M1 | A1-DROP: refusal kept, both drops removed at :991-992 | OK | RED — `recX=true`, `reconnect … RELAY_CHANNEL_ALREADY_SEALED`; shipped cell 1 also RED (`record(X)=true`) | `grep -c 'P3177 MUTANT'` → 0, build OK, `grep -rl` over `internal/` → 0 files |
| M2 | A4-TEARDOWN: `filed` drop removed from the channel_close branch | OK | RED — my `Q11b: recordGone=false … code="RELAY_CHANNEL_ALREADY_SEALED"`; `TestP3172_ChannelCloseDropsL3Record` and `TestP3172_ReconnectAfterCloseStillWorks` RED | same re-grep → 0 |
| M3 | ARM-DISARM: `false && proven != info.Name` — binding arm off, assertion left on | OK | RED — the :1026 assertion fires, `recX=true`, `admitted=""`, reconnect refused | same re-grep → 0 |

M2 also answers the control question: the teardown drop is load-bearing for a *registered* channel, measured
at the wire by my probe and by two shipped cells at once.

---

## 7. G — the suite, in its honest shape

```
$ /opt/data/go/bin/go1.23.12 test ./internal/server -count=1 -timeout 1200s   (background, GOROOT=stock)
FAIL	github.com/falke-ai-circuit/probe/internal/server	715.404s
$ grep -c '^--- FAIL'  → 11
```

Eleven names, diffed in both directions against `BASELINE_NAMES_487ca5e.txt` (12 names):

```
$ diff head_fails_sorted baseline_sorted
2a3
> TestP1512CleanupDropsChannelsMuBeforeRelayMu
```

NEW: empty. DROPPED: `TestP1512CleanupDropsChannelsMuBeforeRelayMu` — the known lock-order flake, which
passes 4/4 alone in this same tree (`TestP1512*` PASS ×4 in §4). **I do not claim "zero new" as a property:**
five distinct cells have rotated through the extra slot across this chain, and this run's clean diff is one
sample. The other 10 names are identical to baseline in both directions, including
`TestP818ExecRefusesMismatchedJobClaim`.

An earlier verbose rerun of the suite in this session was killed before completion and is not cited anywhere.

---

## 8. Verdict, and the numbered fixes

The arm two prior reads were about is CLOSED, and I would have said so on A1 alone. What keeps this from
PASS is the same discipline that overturned P31-74: the unit's own added text asserts a property ("a channel
that completed an exchange drops its key") that two of my probes falsify at this head, and the class those
probes expose is the class this unit exists to end — permanent keyless lockout after a completed exchange.
Both are inherited (measured identically at 47689cc), so this is FIX-FIRST, not FAIL: the fix under review is
real, the residue is real, and shipping the sentence as written would make the next reader stop looking.

1. relay_ws.go:1026 assertion arm — drop `vc.composedID()` (and `dropSealedSession`) before refusing, as the
   binding arm does at :991. Measured failure mode without it: M3 leaves `record(X)=true` and a lockout.
2. relay_ws.go:1376 teardown gate — let a channel with `composedID() != ""` reach the L3 drop even when
   `agentID == ""`, i.e. move the drop out of the `vc.agentID != ""` block. Measured: Q2 (`recordGone=false`,
   reconnect `RELAY_CHANNEL_ALREADY_SEALED`).
3. relay_ws.go open-failure path for a registration that never parsed — drop the filed record (or state in the
   comment that an unparseable registration keeps its keys by design). Measured: Q5 (same lockout, no refusal
   emitted at all).
4. relay_ws.go:990 — use `vc.composedID()` instead of composing `relayedL3ID(...)` a third time.
5. relay_ws.go:1430 and relay_blind.go comment tiers — scope the claim to "a channel that ADMITTED drops its
   composed key", or fix 2 and 3 and leave the sentence standing. As written it is falsified at this head.

Not scored against this unit, named for the requester: the cleartext identity-selection exposure in §3 (policy,
yours) and §3.1's correction of its scope (agent-sec posture, not E2E).

---

## 9. H — verdict block

reviewed_by: reviewer=name-bind-reread
verdict: FIX-FIRST
verdict_sha_of_head: d903ab8b5bc50a82d68b26f5ef330474459e417c
base_measured: 47689cc (Q1/B1 split reproduced, B2/B3 lockouts reproduced identically)
reviewed_tree: /opt/data/tmp/probe123/wt-p3001 @ d903ab8, porcelain 0
probes: /opt/data/tmp/probe123/p3177_probes/ (5 files), run in /opt/data/tmp/probe123/p3177priv/{wt,mut2}
contamination: /opt/data/tmp/probe123/quarantine_not_mine/ (prefab PASS artefact 3c378bd8 + 4 unattributed probe files)
