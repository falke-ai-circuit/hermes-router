VERDICT FIX-FIRST /opt/data/tmp/probe123/P31/P31-75_REREAD_B1.md 47689cc PASS-pending-B4-wiring

# P31-75 — FOCUSED RE-READ OF P31-74 (B1 — does the per-agent arm hold?)

Reviewed commit: `47689ccd42e329b0c2f26cd3aceecf543d860124` ("P31-74: the carry disposition is one
question, asked once (P31-68 B1)"), parent `f5662a8`.
Reviewed tree: `/opt/data/tmp/p3175/head` (fresh detached worktree at 47689cc, `git status
--porcelain | wc -l` = **0** at every measurement below).
Probe tree: `/opt/data/tmp/p3175/probe` — a COPY of the head tree, outside it. Base control tree:
`/opt/data/tmp/p3175/base` (detached at `f5662a8`). Mutation tree: `/opt/data/tmp/p3175/mut`.
Toolchain `/opt/data/go/bin/go1.23.12`, `GOROOT=/opt/data/sdk/go1.25.0-stock`.

One question, as asked: did P31-74 close B1, and what did the unification break?

**R1 — YES, the per-agent arm holds. B1 IS CLOSED on the arm I measured open.** But the fix moved
the two-key disagreement instead of removing it: the disposition is now decided under a name the
hop has NOT authenticated (P31-74's own diff comment claims the transcript binds it, and it does
not). Two blocking findings follow from that, both measured, both new behaviour at 47689cc and
absent at f5662a8.

---

## 1. R1 — my P31-73 attack, re-driven unchanged

Fixture is P31-73's, verbatim: `SetAgentSec(AgentSecDual)`, `SetForwardPolicy(<name>,
PolicyRelayAll)` — **per-agent by name, not `SetForwardDefaultAll`** — pin on that name, dial a
synthetic relay, open one channel, send the sealed hello. The fixture asserts the channel principal
still resolves `PolicyLocal`, so the two keys really do disagree.

```
=== RUN   TestP3175_R1_PerAgentCarryBlind
    R1: challenge=false l3Record=false sink=true blind=true
        vc.agentID="relay/p3175-r1/ch75" forwardArrivalCalls=1
        carriedAs="relay/p3175-r1/ch75" verbatim=true
        attack="not-reachable: the hop holds no record to seal against" refusals=[]
--- PASS: TestP3175_R1_PerAgentCarryBlind (1.61s)
```

Against P31-73 at f5662a8 the same fixture gave the opposite: `sec_challenge` written, an L3 record
installed under the composed name, and `l3=true plain=138 bytes` when I sealed a frame myself.
At 47689cc: no challenge, no record, the frame forwarded **byte-identically** (138-byte hello,
`verbatim=true`), channel admitted blind as the principal. My attack cannot reach a record because
there is none. **R1: PASS.**

`sink=true` is not a defect and I am not scoring it as one. A carried channel is *supposed* to have
a sink — that is how its bytes leave. P31-73's finding was the conjunction (exchange + record +
sink on one channel), and only the first two were ever the defect.

### R1 is a biting probe, not a passing ceremony

I mutated the guard back to the pre-P31-69 shape (`relayedChannelCarries` → `forwardPolicyFor(
blindChannelPrincipal(...))`) in `/opt/data/tmp/p3175/mut`. Build rc=0, then:

```
=== RUN   TestP3175_R1_PerAgentCarryBlind
    R1: challenge=true l3Record=false sink=false blind=false vc.agentID=""
        forwardArrivalCalls=0 refusals=[ch75:sec_challenge:{...}]
    R1 STILL OPEN: the hop answered the offer on a per-agent relay_all channel
--- FAIL: TestP3175_R1_PerAgentCarryBlind (4.46s)
```

The cell goes red on exactly the line that would reopen B1. It measures the fix, not the report.

---

## 2. R2 — BLOCKING: the offer name is NOT the registration name, and the disposition is decided under the unauthenticated one

P31-74's diff comment states the premise of the whole "strong key" design:

> The name is now read from the frame itself before the question is asked — from the offer when the
> frame is one (**the transcript binds sec_hello.agent_id to the registration's name**)

Measured, that parenthetical is false. `negotiateSealedHandshakeOver` enforces the binding only
against `envelopeAgent`, and the relayed call site passes **`""`**:

```
internal/server/relay_sec.go:480   _, err := s.negotiateSealedHandshakeOver(
internal/server/relay_sec.go:482       relayedSecIO{s: s, vc: vc, h: h}, hello, "", recs,
internal/server/agent_sec.go:418   if envelopeAgent != "" && envelopeAgent != hello.AgentID {
```

An empty `envelopeAgent` skips the check, and the registration path then composes
`relay/<link>/<bare>` from the **AgentInfo the peer sends after** the exchange — a different field,
never compared to the hello. Measured at 47689cc:

```
=== RUN   TestP3175_R2_OfferNameVersusRegistrationName
    R2: offerName="p3175-offer-x" registeredName="p3175-reg-y" registryHasY=true
        l3Record(X)=true l3Record(Y)=false forwardArrivalCalls=0 carriedAs=""
        refusals=[]
        keyID="frame sealed+authenticated as "p3175-offer-x" opens (l3=true err=<nil> plain=136)
               while the channel's admitted id is "relay/p3175-r1/p3175-reg-y""
--- FAIL
```

One identity, pinned as X: answer the exchange as X (challenge arrives, finish verifies, record
installed under `relay/p3175-r1/p3175-offer-x`), then register declaring **Y**. Result: **no
refusal on any channel**, Y is admitted and registered, and the channel's disposition — recorded
from X's `local` row — overrides the operator's `relay_all` row on Y, which is never consulted
(`forwardArrivalCalls=0`). The read loop then attributes Y-addressed traffic to a peer that
authenticated as X.

Note the assertion style: this cell fails on the *absence* of a refusal, so a refusal would flip it
green. It is not a fixture that can only pass.

### 2a. The regression direction is measured on both sides

Head versus base, same fixture, opposite arms:

```
R2c-CONTROL at f5662a8  (X=relay_all, Y=local): answered="sec_challenge" forwardArrivalCalls=0 carriedAs=""
R2c       at 47689cc    (X=relay_all, Y=local): carried=true as="relay/p3175-r1/ch75" blind=true challenge=false

R2-CONTROL at f5662a8  (X=local,     Y=relay_all): forwardArrivalCalls=1 carriedAs="relay/.../reg-y" refusals=[]
R2        at 47689cc    (X=local,     Y=relay_all): forwardArrivalCalls=0 carriedAs="" refusals=[]
```

At f5662a8 the **registration** name decided in both arms — the operator's row on the name the hop
actually admits was obeyed. At 47689cc the **offer** name decides in both arms. The fix did not
make the two keys agree; it made the *unverified* one win. That is a real behaviour change, and it
is the mechanism P31-74 needed in order to stop the exchange in time — but nothing in the diff
refuses a peer that exploits it.

### 2b. The consequence: a record filed under one name, teardown dropping by another

```
=== RUN   TestP3175_R2d_RecordLandsUnderOfferNameNotAdmittedName
    R2d: record(offerName "p3175-offer-x") before close=true after close=true
         record(admittedName "p3175-reg-y") after close=false carried=0
    R2d LEAK: the exchange's L3 record for "p3175-offer-x" survives channel teardown
--- FAIL
```

Teardown drops by `vc.agentID` (`relay_ws.go:1334`, `if owned { s.dropL3Session(vc.agentID) }`), the
**admitted** name; the exchange files its record under the **offer** name (`relay_sec.go:470`).
Close the channel and the offer name's record survives. And the collision refusal that turns a leaked record into an outage is real — driven
directly at the predicate rather than inferred from a wire frame:

```
R2f: first install composed="relay/p3175-r1/p3175-offer-x" err=<nil>
R2f: second install err="RELAY_CHANNEL_ALREADY_SEALED: link p3175-r1 already holds an L3 record for
     "p3175-offer-x"..." code="RELAY_CHANNEL_ALREADY_SEALED"
```

I tried to capture the lockout on the wire (`TestP3175_R2e`) and **could not** — no
`forward_refused` was observed on any channel. I am not claiming the wire-level lockout from that
run; I am claiming the two facts I did measure: the record survives teardown, and a second install
for that composed id is refused by name. Whether the surviving record is reachable by an honest
reconnect is the only step I did not close, and I say so rather than folding it.

### 2c. The cleartext arm is the cheapest version of the same defect

On an E2E-inactive server a **cleartext, unsigned** `agent_info` is `Cleartext && Named`, so
`relayedFrameAgentName` returns its `Name` and the guard records that name as FINAL:

```
R2g (E2E off): cleartext name X="p3175-offer-x" then Y="p3175-reg-y"
    → callsAfterFirst=0 callsTotal=0 carriedAs="" admittedID="relay/p3175-r1/p3175-offer-x"
    (X row=local, Y row=relay_all)
```

One unauthenticated JSON frame fixes the channel's disposition — and its key — before any pin,
exchange or signature exists. The second frame naming Y changed neither. This needs no key
material at all; it needs a socket.

---

## 3. R3 — the "strong/weak key rule": principled in intent, unsound in what it calls "strong"

The rule as implemented (`relay_blind.go:191-232`):

- `name != ""` → key = composed id, **final=true** (recorded for the life of the channel);
- else `vc.composedID() != ""` → key = composed id, **final=true**;
- else → channel principal, **final=false** (never recorded).

The *weak-key* half is right, and it is right for a reason I could measure rather than take on
trust: recording the principal is exactly the P2805 arm. Mutating `final := false` → `final := true`
in the weak branch:

```
=== RUN   TestP3175_R4_NamelessFirstFrameStillCarried
    R4: v0 fleet-sealed first frame → forwardArrivalCalls=0 carriedAs="" (want composed .../reg-y)
--- FAIL: TestP3175_R4_NamelessFirstFrameStillCarried (5.23s)
=== RUN   TestP2805_RelayHopForwardedAgentRegistersUpstream
    p2805_forward_e2e_test.go:521: timed out waiting for two-hop relayed agent live at upstream
--- FAIL: TestP2805_RelayHopForwardedAgentRegistersUpstream (3.08s)
```

Both the author's reported failure and my independent cell reproduce from that one-character
mutation. The author's account of the first attempt is accurate, and the weak-key rule repairs it.

So the rule is **not** a two-cell hack: the two cells fail for the *same* reason under the mutation,
and both pass for the same reason on the unmutated tree. That is the test for principled-versus-patch
and the rule passes it.

**But "strong" is doing work the code does not do.** The rule treats *any* name as strong — the
offer's, a cleartext AgentInfo's — while the only name the server can actually prove is the one
that comes back out of a **verified** handshake (`hello.AgentID` bound to a pinned K2 and covered by
`sig_a`). As written, "strong" means "names something", not "proved". R2 and R2g are that gap, and
they are reachable without any key material.

A third posture the two keys can still disagree on, which I did not need to reach R2 to find:
`relayedL3ID` composes `relay/<link>/<name>` and `forwardPolicyFor` falls back to the **trailing**
component of any id it is given (`forward_policy.go:860-867`). A per-agent row written on a *bare*
name therefore answers the offer key today, and would answer the principal key for a channel with
no name at all — so a `relay_all` row on `foo` carries `relay/link1/foo` and a `local` row on
`foo` does not carry `relay/link1/ch7`, on the same link, for the same operator intent. The fix
does not create this, but it preserves it and now routes more decisions through it.

---

## 4. R4 — blast radius on an endpoint channel: none found

The peek reads the frame and the dispatch reads it again, but both read the **same `[]byte`**:
`relayedOfferFor(payload, frame)` takes the already-parsed `relayedFrame` and only re-`Decrypt`s the
buffer (`crypto.Manager.Decrypt` is `gcm.Open` on a slice — no reader, no cursor, no shared state).
Measured on the endpoint arm: `TestP3174_PerAgentEndpointStillNegotiates` PASS (1.22s) and the R3
control below, where the offer is read twice and the exchange still completes.

```
--- PASS: TestP3174_PerAgentCarryIsBlind (2.23s)
--- PASS: TestP3174_PerAgentEndpointStillNegotiates (1.22s)
--- PASS: TestP3174_DefaultCarryStillBlind (2.00s)
--- PASS: TestP2805_RelayHopForwardedAgentRegistersUpstream (0.23s)
```

**Is P2805's failure mode really gone, or just not triggered?** Both. It is genuinely gone for the
arm that caused it (the weak/principal recording — measured above, red under mutation). It is *not*
gone as a class: R2's record leak reproduces the same end state — a surviving record refusing a
later install — from a different cause. P2805 passes at this head; it would not catch R2d.

**The peek is gated on a posture the guard does not require.** `relayedOfferFor` only sees an offer
when `agentSecAdmitsSealing()` is true (measured: `agentSec NOT dual → offered=false`). On a hop
running `--agent-sec=off`, an offer is not an offer, the peek names nothing, and the whole "the
transcript binds the name" premise does not apply. I am not calling that a defect — nothing can be
negotiated there either — but the diff comment's guarantee is posture-conditional and it is not
written as such.

---

## 5. R5 — dead branch: `composedID` is unreachable *in the loop*

`relayedChannelCarries`'s second arm needs `name == ""` **and** a completed exchange. Every
exchange starts from a `sec_hello`, which names its agent, and the guard records that name before
dispatching — so by the time a channel has a `composedID`, it is already decided and the arm cannot
run. Driven directly:

```
R5: direct call name=""→false recorded=false ; composedID set, name=""→true recorded=true(true)
R5: a sealed frame readRelayedFrame→Cleartext=false Named=false, relayedFrameAgentName=""
```

In the loop, the frame that reaches this predicate with `name==""` on an exchanged channel is a
**sealed** one, and `relayedFrameAgentName` returns `""` for it — at which point `carryDecision()`
has already returned `decided=true` from the guard's earlier record, so the second arm is never
consulted. Live in a direct call, dead in the only loop that calls it. Cheap to keep (it is the
honest answer if the record exists and no name does); worth naming, not worth blocking.

Not dead: `vc.blind` short-circuit at `relay_blind.go:192` is genuinely live — `relay_ws.go:847`
sets `vc.blind = true` on the blind-carry admission and `:859` reads it, so a carried channel's
later frames never re-enter the disposition. P31-73's "unreachable vc.blind clause" no longer holds
at this head; that finding is superseded.

---

## 6. R6 — suite, honest shape

`go test ./internal/server/ -count=1 -timeout 1200s` at 47689cc, background, 588.534s, exit 1.
`internal/server` prints no `--- PASS` lines without `-v`, so the count that means anything is the
FAIL set, not a PASS tally:

```
11 --- FAIL at head:  TestCredentialExec_Negatives, TestCredentialExec_RedactsAllSinks,
  TestP1904_CredentialsGetBodiesNeverCarryToken, TestP1904_RotateAgentEndToEnd,
  TestP19R26_PostRestartIdempotentRerotate, TestP19R26_RestartKeepsRotatedToken,
  TestP19R26_RotationsPersistIncrementally, TestP2107_RotationReformsOneNodeOnly,
  TestP2108_DeadHopStaysNamed, TestP2108_TwoHopChain, TestP818ExecRefusesMismatchedJobClaim

head-minus-baseline: (empty)
baseline-minus-head: TestP1512CleanupDropsChannelsMuBeforeRelayMu   ← the known lock-order flake
```

**11 baseline, no new name on this run.** The absent baseline name is the known flake and it passes
alone at this head (`ok 0.010s`). I am not writing "zero new" as a property — this package rotates
an extra, and one run does not measure the rotation. What I can state: on this run the extra did
not appear, and every FAIL at head is a baseline name.

`TestP1512*` (all four), `TestP2805_RelayHopForwardedAgentRegistersUpstream` and the three
`TestP3174_*` cells: PASS when run alone at 47689cc — quoted in §4.

---

## 7. What I could not establish

- **The wire-level lockout.** R2d shows the record survives teardown and R2f shows a second install
  is refused by name, but `TestP3175_R2e` did not capture a `forward_refused` on the wire. The
  severity chain from "record survives" to "honest reconnect refused" has one link I measured only
  at the predicate, not end-to-end. Stated as such.
- **Revocation interaction.** A record filed under one name for a channel admitted under another —
  whether an operator revoking the admitted name reaches that record is outside what this unit asks
  and I did not measure it. Named, not claimed.

## 8. Findings, ranked

| # | Finding | Class | Evidence |
|---|---------|-------|----------|
| **B1-R2** | The disposition is decided under a name the server has not authenticated. The diff's premise ("the transcript binds sec_hello.agent_id to the registration's name") is false: `relay_sec.go:482` passes `envelopeAgent=""`, so `agent_sec.go:418` never compares. Offer as X, register as Y is admitted with **no refusal on any channel**, and the X row overrides the operator's row on Y. | **BLOCKING** | R2 (FAIL, no refusals), R2g (cleartext arm), base control f5662a8 both arms |
| **B1-R2d** | Teardown drops by the admitted name; the exchange files the record under the offer name. The record survives channel close, and a second install for that composed id is refused `RELAY_CHANNEL_ALREADY_SEALED`. | **BLOCKING** | R2d (FAIL), R2f (`code=RELAY_CHANNEL_ALREADY_SEALED`) |
| B1-R3 | The strong/weak rule is principled — both cells fail under one mutation, for one reason — but "strong" means "names something", not "proved". | supporting | §3 mutation, R2, R2g |
| B1-R5 | `composedID` arm live in a direct call, dead in the only loop that calls it. `vc.blind` clause is live (P31-73's finding superseded). | non-blocking | R5 |

**B1 itself is closed** — the arm P31-73 measured open (carrier negotiates + installs a record +
sinks a channel it carries) is closed at 47689cc, and the closure is mutation-verified. What the
unification introduced is a new pair of blocking defects in the *name the disposition trusts*.

## 9. Minimal numbered fix list (for the coder — not applied by me)

1. Make the binding real: at the relayed handshake, pass the name the guard recorded as
   `envelopeAgent` (or compare `hello.AgentID` against `vc.bareName`/`carryName` at
   `relay_sec.go:480`) so an offer that names one agent and a registration that declares another is
   refused **at the exchange**, not later.
2. Compare the registration's AgentInfo name against `carryName` before `admitInbound`, and refuse
   with a named code on mismatch — a peer must not be admitted under a name it did not offer.
3. Drop the L3 record by the **composed id the exchange installed** (`vc.composedID()`), not by
   `vc.agentID`, so teardown cannot leave a record a later install collides with.
4. Say in `relayedOfferFor`'s comment that the name is trusted *unverified* until fix 1 lands, and
   that an empty `envelopeAgent` is what makes that true today — the comment currently asserts the
   opposite.

## 10. Shape line (G-SHAPE-FINDING)

`SHAPE parallel internal/server/relay_blind.go:relayedChannelCarries` — the predicate adds a
second disposition-key derivation beside the existing registration-time id composition at
`internal/server/relay_ws.go:1036-1043` (`vc.agentID`/`vc.bareName`). Two places now decide which
name a relayed channel answers to; they are not the same expression and, as B1-R2 shows, they can
disagree.

---
reviewed_by: reviewer (B1-reread)
verdict: FIX-FIRST
verdict_sha_of_head: 47689ccd42e329b0c2f26cd3aceecf543d860124
base_sha: f5662a854517697a96098c2e4f2a77d3aabf76ab
suite: 11 baseline FAIL at head, no new name on this run (588.534s, exit 1); TestP1512* + P2805 +
  P3174* PASS alone
probes: /opt/data/tmp/p3175/probe (head), /opt/data/tmp/p3175/base (f5662a8 control),
  /opt/data/tmp/p3175/mut (mutations) — all outside the reviewed tree
reviewed_tree_clean: /opt/data/tmp/p3175/head porcelain = 0
