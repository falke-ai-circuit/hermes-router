# P31-75 — RE-REVIEW OF P31-74 (B1 / NEMESIS class)

unit: P31-75 | reviewed_by: reviewer (B1-reread; independent — I wrote P31-73, the review that found this arm)
artefact: /opt/data/tmp/probe123/P31/P31-75_REREAD_B1_FIX.md
branch p30-01/topology-identity | head 47689ccc d42e329b0c2f26cd3aceecf543d860124 (P31-74)
base f5662a854517697a96098c2e4f2a77d3aabf76ab (the head P31-73 measured)
reviewed worktree: /opt/data/tmp/probe123/wt-p3001 @ 47689cc, clean (`git status --porcelain` empty at close)
probe tree: /opt/data/tmp/probe123/wt-p3175 @ 47689cc (probes moved OUT of the package for the suite run:
/opt/data/tmp/probe123/p3175_probes/)
toolchain: /opt/data/go/bin/go1.23.12, GOROOT=/opt/data/sdk/go1.25.0-stock (the sanctioned stock SDK;
an earlier pass of this unit ran with GOROOT=/opt/data/go — the duplicated-runtime tree the brief
forbids — so the two decisive cells (§2, §4) were RE-RUN under the stock GOROOT and reproduce
identically: Q1 PASS 2.75s, Q3 carried=1 0.84s)
unit_cap: 45min

**Prior artefact disclosure.** `/opt/data/plugins/hermes_router/P31-75_REREAD_B1.md` (commit
38fb225) covers this same unit and reports B1-R2/R2g BLOCKING — the same class I measure in §4.
My review is an independent reproduction, not first sight; §4 states the difference in evidence.

**research_leg: NONE — I wrote P31-73. This is the same question, after the fix, driven by me.**

SHAPE: reuse internal/server/relay_blind.go:relayedChannelCarries — one predicate, three call sites
(guard :705, carry/endpoint branch :751, registration forward :1079); no parallel helper added.

---

## 1. VERDICT (acceptance A, F)

**B1 IS CLOSED on the arm I measured open in P31-73 — and the fix leaves the disposition decided
from a name the hop has not authenticated, which is the same finding the in-repo P31-75 artefact
(38fb225) records as B1-R2/R2g BLOCKING. I reproduce it independently: measured carried=0 at base
f5662a8, carried=1 at head 47689cc, same cell, same toolchain.**

That is FIX-FIRST: the requested defect is genuinely closed and I verify it below, but the
mechanism that closed it (read the name out of the frame before any pin is checked) hands a
disposition decision to bytes no peer has proved. A reviewer who stopped at Q1 would pass this.

| # | Question | Answer | Evidence |
|---|---|---|---|
| Q1 | Is B1 closed on my per-agent attack? | **YES — CLOSED** | §2, E1 |
| Q2 | Strong/weak key table; sealed-offer bypass? | table below; **no key-holding bypass**, but see Q3 | §3, E1/E2 |
| Q3 | Does the offer peek widen the attack surface? | **YES** — reproduces B1-R2/R2g from 38fb225 (not first sight) | §4, E1+E2 vs base |
| Q4 | Unification under E2E-ACTIVE? | **proven both postures** | §5, E1 |
| Q5 | Is the strong/weak rule correct (P2805)? | **YES** — 6/6 cells green, and the rule's stated cost is real but not paid | §6, E1 |
| Q6 | Dead code / unreachable branch? | named, 2 items | §7, E1 |
| Q7 | Interaction with P31-72 drop / P31-71 floor? | one pre-existing split, NOT introduced here | §8, E1 vs base |

---

## 2. Q1 — MY OWN P31-73 ATTACK, RE-RUN AT 47689cc (acceptance A)

The P31-73 cell that produced `l3=true plain=138B` was: per-agent `SetForwardPolicy(bare,
relay_all)`, sealed offer on the channel, carrier answers `sec_challenge`, record installed, sink
forwarding. Re-run at 47689cc, fixture asserting the two keys still disagree
(`principal=local`, `composed=relay_all`):

```
$ /opt/data/go/bin/go1.23.12 test ./internal/server -run 'TestP3175_Q1_' -count=1 -v
    Q1 at 47689cc: answered="" record=false sink=true
       vc.agentID="relay/p3175-r1/ch74" forwardArrivalCalls=1
       forwardedVerbatim=true (329/329 bytes) principalPolicy="local" composedPolicy="relay_all"
    B1 CLOSED on the per-agent arm: no answer on the wire, no record for
       "relay/p3175-r1/p3175-carried", hello forwarded verbatim
--- PASS: TestP3175_Q1_PerAgentCarryOwnAttack (2.54s)
```

`--count=3`: `ok ... 9.146s`, 3/3 PASS.

**The three facts that made P31-73 an attack, at this head:** no `sec_challenge` (the exchange
never ran), `record=false` (no payload keys held), bytes forwarded verbatim (329/329). `sink=true`
with `vc.agentID="relay/p3175-r1/ch74"` is the BLIND-carry path — agentID is the channel
principal, not a registered agent. My first pass of this cell called that a reopen; it is not,
and I corrected the cell rather than the verdict (§9, self-check 1).

Under the default posture the answer stays closed too (`SetForwardDefaultAll`, P31-73's arm B).

---

## 3. Q2 — THE STRONG/WEAK KEY RULE, AS A TABLE (acceptance B)

Driven through the production predicate, one fresh `virtualConn` per row, `name` passed exactly
as the guard passes it:

```
TABLE posture="default-local"
  frame="cleartext agent_info, named"                 key="relay/p3175-r1/p3175-carried" answer=false recorded=true
  frame="fleet-sealed sec_hello offer, named"         key="relay/p3175-r1/p3175-carried" answer=false recorded=true
  frame="sealed non-offer / unreadable (no name)"     key="relay/p3175-r1/ch74"          answer=false recorded=false
TABLE posture="default-relay_all"
  named (both kinds)                                  key="relay/p3175-r1/p3175-carried" answer=true  recorded=true
  no name                                             key="relay/p3175-r1/ch74"          answer=true  recorded=false
TABLE posture="per-agent row on NAME=relay_all"
  named (both kinds)                                  key="relay/p3175-r1/p3175-carried" answer=true  recorded=true
  no name                                             key="relay/p3175-r1/ch74"          answer=false recorded=false
TABLE posture="NAME=local + principal=relay_all"
  named (both kinds)                                  key="relay/p3175-r1/p3175-carried" answer=false recorded=true
  no name                                             key="relay/p3175-r1/ch74"          answer=true  recorded=false
```

**The rule as code, stated exactly:** a name ⇒ composed id, answer FINAL and recorded. No name ⇒
channel principal, answer NOT recorded. An exchange that already completed ⇒ composed id from
`vc.composedID()`, FINAL and recorded.

**Sealed-offer bypass of an operator row on the NAME — NO, and here is the measurement behind the
no.** A sealed frame the hop cannot open yields `""`, so the disposition falls to the weak key and
nothing is recorded — which means it cannot freeze a `local` answer that later blocks a legitimate
`relay_all` registration (the P2805 failure mode), and it also cannot grant a carry. Driving an
un-openable sealed frame:

```
Q2 sealed-unreadable: refusal="E2E_KEY_REQUIRED" reason="... carries a sealed payload and this
   endpoint holds no key for it (decrypt: cipher: message authentication failed): a channel that
   can be neither read nor carried is refused, never served blind"
   record=false (name at guard="" → weak key "relay/p3175-r1/ch74")
```

So: "offer sealed, get carried" does NOT work; "offer sealed, get the exchange" does NOT work. The
weak-key arm degrades to the endpoint/refuse path, which is the correct conservative answer.

**But the table's last row is the real story, and it is Q3's finding:** `principal=relay_all`
answers TRUE for a nameless frame and is NOT recorded, while `NAME=local` answers FALSE for a
named frame and IS recorded. The two keys are still two keys — the unification is one PREDICATE,
not one KEY. That is only safe while every frame that can start an exchange carries a name, which
is true, and every frame that can carry is named-or-refused, also true. It is not safe against a
frame that can choose a name without proving it. That frame exists: §4.

---

## 4. Q3 — THE OFFER PEEK WIDENS THE ATTACK SURFACE (acceptance C)

**Novelty, checked not asserted.** A prior artefact for this same unit exists in-repo —
`/opt/data/plugins/hermes_router/P31-75_REREAD_B1.md` at commit 38fb225 — and it reports this same
class as **B1-R2 / R2g (BLOCKING)**. So this is **NOT a new discovery by me**: my Q3 measurement
independently reproduces it, and the two artefacts agree on mechanism and on the base-vs-head
attribution. What I add is the base-side counter-measurement in a single cell pair and the
unsigned-cleartext arm with `carried=0 → carried=1`. I am not claiming first sight; an
independent reproduction of a blocking finding is worth more than a novelty claim.

`relayedOfferFor` reads the name from the offer before any pin, signature, or key possession is
checked, and the disposition is then RECORDED for the channel's life. Measured, E2E-off so the
channel is cleartext — an UNSIGNED, UNAUTHENTICATED `sec_hello` asserting a name:

```
$ /opt/data/go/bin/go1.23.12 test ./internal/server -run 'TestP3175_Q3_UnauthenticatedOfferChoosesDisposition'
    Q3 unauthenticated offer: forwardArrivalCalls=1 carriedAs="relay/p3175-r1/relay-p3175-r1-ch74"
       (principal policy="local", victim policy="relay_all")
    Q3 SURFACE WIDENED: an UNSIGNED cleartext sec_hello naming "p3175-victim" made this hop CARRY
       a channel the principal's policy says is local
--- FAIL: TestP3175_Q3_UnauthenticatedOfferChoosesDisposition (1.47s)
```

**Same cell, base f5662a8 (`relayedChannelIsCarried`, no name parameter at all):**

```
    BASE Q3 unsigned cleartext offer: forwardArrivalCalls=0 carriedAs=""
       principal="local" victim="relay_all"
--- PASS: TestP3175BASE_Q3_UnauthenticatedOfferChoosesDisposition (3.17s)
```

**carried=0 before, carried=1 after.** This is not a pre-existing hole re-described; it is a
capability the operator's own diagram did not have. Its shape: an operator writes
`relay_all` for ONE agent by name (the documented per-agent act). Any peer on that link that wants
a channel carried — or wants a channel it is about to seal to be treated as carried — sends an
unsigned cleartext hello naming that agent, and this hop's disposition for that channel is decided
and recorded from a name nobody authenticated. The pin gate runs afterwards, inside the exchange,
which a carried channel never enters.

**Does a non-offer frame reach the identical old path byte-for-byte?** Yes for state (this is the
honest half): a fleet-sealed `sec_finish` with no exchange in progress leaves `phase=""`, `sink=false`,
`record=false` — the peek parsed it, found no offer, and installed nothing:

```
Q3 sealed non-offer: phase="" sink=false record=false refusal=""
```

**What the peek DOES cost, precisely:** one fleet-key AEAD open per frame on a relayed channel
before the deny-list check at `relay_ws.go:723` — work an unauthenticated relay client can now
force on every frame with a ciphertext it chooses. It is bounded and it does not change an answer,
but it is new work ahead of a refusal, and it should be named as such rather than as "no cost".

---

## 5. Q4 — E2E-ACTIVE AND E2E-OFF, BOTH POSTURES (acceptance C)

- E2E-ACTIVE, per-agent `relay_all`, sealed offer: covered by §2 (the `p2312StartWSServer` rig is
  E2E-active; `SetE2E(..., true)` inside the starter). No challenge, no record, verbatim forward.
- E2E-ACTIVE, default `relay_all`: `TestP3174_DefaultCarryStillBlind` PASS, `TestP3169_…` PASS.
- E2E-OFF, per-agent `relay_all`, CLEARTEXT agent_info — the arm where the name comes from
  `relayedFrameAgentName` instead of the offer peek, i.e. the OTHER half of the strong-key rule:

```
Q4 E2E-OFF per-agent: forwardArrivalCalls=1 record=false
   (cleartext name reached the guard via relayedFrameAgentName)
--- PASS: TestP3175_Q4_PerAgentCarryE2EOff (0.88s)
```

**Both postures proven on the per-agent arm, by different name sources.** P31-73 found C1 open for
carry-by-name; P31-74's claim is confirmed for both postures. **Posture still unproven, and it is
the one P31-74 itself names:** blind-carry-under-`require`. Not decided here — requester's call,
as the brief requires.

---

## 6. Q5 — P2805 AND THE NEIGHBOURING FORWARD CELLS (acceptance C)

The strong/weak rule's stated cost is that the principal's answer is not recorded. That is exactly
what P2805's v0 fleet-key arm exercises (a channel that registers under a name with no prior
offer). Six cells:

```
--- PASS: TestP2805_ForwardedSealedAgentRegistersUpstream (1.11s)
--- PASS: TestP2805_ToggledSealedAgentRegistersUpstream (0.21s)
--- PASS: TestP2805_ThreeSealedDialsThreeUpstreamRows (0.16s)
--- PASS: TestP2805_ExecReplyCrossesHopConcurrentlyWithPings (0.11s)
--- PASS: TestP2805_FirstFrameDecryptFailureIsRefused (0.10s)
--- PASS: TestP2805_RelayHopForwardedAgentRegistersUpstream (0.28s)
ok  github.com/falke-ai-circuit/probe/internal/server 1.975s
```

Also green: `TestP3169_*`, `TestP3170_*`, `TestP3171_*`, `TestP3172_*`, `TestP3174_*` — 12 PASS, 0 FAIL.

**Is the rule correct, or was the first attempt's failure merely moved?** Correct, by measurement
of the failure mode itself: the deferred weak answer cannot freeze a `local` that later contradicts
registration, because it is not recorded — so P2805's arm cannot fail the way P31-74's first
attempt did. The converse cost is real and is now pinned by §3's table (a nameless frame gets the
principal's answer, and the principal's row is the operator's, not the peer's).

---

## 7. Q6 — DEAD CODE / NOW-UNREACHABLE BRANCH (acceptance C)

1. **`relayedChannelIsCarried` is gone**, not orphaned: `git grep relayedChannelIsCarried` → 0 in
   the tree. No second predicate left behind. (`SHAPE reuse` satisfied.)
2. **`vc.blind` clause is LIVE, not unreachable — and I measure that instead of arguing it.** I
   removed the clause (mutant `if session == nil || vc == nil {`) and ran the three cells that
   drive a carried channel (`TestP3169_*`, `TestP3174_*`, `TestP3123A*`): **all green, 0 FAIL** —
   `ok … 12.045s`. So NO shipped cell distinguishes the clause's presence, which is a coverage
   fact, while `relay_ws.go:847` writes `vc.blind=true` and `:859` reads it (both LIVE). Correct
   statement: the clause is live in the sense that the state is written and read elsewhere, and it
   is unexercised as a DECIDING condition in the predicate — a surviving mutant, not dead code.
   This supersedes P31-73 §6.1, which called it unreachable on a structural argument I did not
   mutate. The mutant was restored (`git checkout 47689cc -- internal/server/relay_blind.go`,
   `grep -c "MUTANT: vc.blind"` → 0).
3. **`vc.composedID()` is now load-bearing in the predicate** (`relay_blind.go:218`) and still read
   in the endpoint open (`relay_ws.go:765`) — two readers, one writer (`relay_sec.go:489`). Not dead.
4. `principal := blindChannelPrincipal(...)` at `relay_ws.go:732` is still used (`:765`, `:852`) —
   not orphaned by the rename.

No new dead branch introduced by the unit; the old channel-principal path survives as the weak-key
arm by design, not by leftover.

---

## 8. Q7 — INTERACTION WITH P31-72's DROP AND P31-71's FLOOR (acceptance C)

**P31-72's drop keys on `vc.agentID`.** This unit is the first to make `vc.agentID` and the L3
record key able to differ: the record is filed under the OFFER name (`relayedL3ID(hello.AgentID)`)
while `vc.agentID` is composed from the REGISTRATION's `info.Name`. Measured, two names:

```
Q2 name-split: offer="p3175-local" registeredAs="relay/p3175-r1/p3175-carried" sink=false
   recordUnderOfferName=true afterCloseRecordGone=false
Q7 DROP KEY CHANGED: channel_close dropped under vc.agentID="relay/p3175-r1/p3175-carried"
   but the record was filed under "relay/p3175-r1/p3175-local" — the record survives teardown
```

**Base f5662a8, same cell:** `recordUnderOfferName=true afterCloseRecordGone=false` — identical.
So the SPLIT is pre-existing (nothing ever compared `sec_hello.agent_id` to `info.Name`; §3's
grep for a disagreement check returns only the direct-path transcript check at `agent_sec.go:419`).
**What this unit changes is which name the DISPOSITION follows** — base carried the channel
(`sink=true`), head serves it as an endpoint (`sink=false`) while the record sits under the other
name. Same leak, new decision path. Named as a finding against the chain, not as this unit's
regression, and it is exactly the two-string problem the unit's own comments claim to have ended.

**P31-71's floor** asks `payloadSealFloorRefusal(agentID, vc)` under the REGISTRATION-composed id
with `vc` as transport. The record is under the offer name on the split above, so the floor finds
no live record → refuses. Fail-closed, correct by accident of ordering, and it means the split
cannot be used to smuggle a v1 admission — but the refusal text ("did not negotiate payload_seal
v1") would be FALSE for a peer that did negotiate under the other name. Not decided here; named.

---

## 9. MUTATION (acceptance D)

Mutation of my own choosing, on the claim I most doubted — that the name is what carries the
decision: force the guard back to the principal (`if false && name != ""`), i.e. re-create the
divergence P31-74 removes.

```
$ /opt/data/go/bin/go1.23.12 test ./internal/server -run 'TestP3175_Q1_|TestP3174_' -count=1 -v
    p3174_carry_disposition_test.go:163: the carrier answered the hello with sec_challenge — a
       per-agent relay_all row on the NAME did not reach the disposition
    --- FAIL: TestP3174_PerAgentCarryIsBlind (4.59s)
    --- PASS: TestP3174_PerAgentEndpointStillNegotiates (0.82s)
    --- PASS: TestP3174_DefaultCarryStillBlind (1.95s)
    B1 STILL OPEN: answered="sec_challenge" record=false sink=false carried=0 vc.agentID=""
    --- FAIL: TestP3175_Q1_PerAgentCarryOwnAttack (3.56s)
FAIL  github.com/falke-ai-circuit/probe/internal/server 10.935s
```

Mutant flips BOTH my cell and the shipped cell; both controls stay green. Restored and verified:

```
$ git checkout 47689cc -- internal/server/relay_blind.go
$ grep -rn "MUTANT" --include=*.go internal/ | grep -v vendor | grep -v "THE MUTANT" | wc -l
0
$ git status --porcelain
(empty)
```

(The 2 `MUTANT` hits in the tree are pre-existing prose in `p3162_*` and `p3167_*` test comments.)

**Self-checks I had to make to avoid a false verdict — recorded because they nearly produced one:**

1. **My Q1 cell first reported "B1 STILL OPEN: sink=true"** because I scored `sink != nil` as a
   reopen. `sink` with `vc.agentID == ` the channel principal IS the blind-carry fix. Corrected the
   cell to B1's actual harm (keys held / exchange run / carried under a REGISTERED id) before
   quoting any verdict. A green-but-wrong cell and a red-but-wrong cell are the same failure.
2. **My first base-comparison run reported the name-split as unchanged** while the head run said
   `sink=false` vs base `sink=true` — because I had not stubbed `forwardArrivalFn` in the base
   package, so base could not carry for a reason unrelated to the question. Re-ran both with the
   stub; the difference in §4/§8 is the real one.
3. **Suite run2 was contaminated by my own probe cells** (`TestP3175_Q2_OfferNameVsRegistrationName`
   and `TestP3170_RequireAdmitsNegotiatedRelayedPeer` appeared as failures in the package). Probes
   moved out of the tree; run3 is the honest shape.

---

## 10. SUITE (acceptance E)

`./internal/server -count=1 -timeout 1200s`, background, four runs. Run 2 is discarded as
contaminated (probe cells in the package, §9.3). Run 4 is the one that matters: it is the only run
under the SANCTIONED `GOROOT=/opt/data/sdk/go1.25.0-stock` (runs 1/3 used `/opt/data/go`, the tree
the brief forbids).

```
run 1  wt-p3001 (reviewed worktree, no probes)  rc=1  pass=729  fail=12
       extra vs baseline: TestP2313_OneHopRelayedAgentAlive
       absent vs baseline: TestP1512CleanupDropsChannelsMuBeforeRelayMu
run 3  wt-p3175 (same head, probes removed)     rc=1  pass=730  fail=11
       extra vs baseline: (none)
       absent vs baseline: TestP1512CleanupDropsChannelsMuBeforeRelayMu
run 4  wt-p3175, GOROOT=go1.25.0-stock           rc=1  pass=730  fail=11
       extra vs baseline: (none)
       absent vs baseline: TestP1512CleanupDropsChannelsMuBeforeRelayMu
```

Runs 3 and 4 agree name-for-name, so the toolchain difference changes nothing about the shape.
**11 baseline, no extra on the clean runs.** Neither extra nor "zero new" is claimed as a property —
run 1 rolled `TestP2313`, runs 3/4 rolled nothing, which is the rotation the brief describes.

**`TestP2313_OneHopRelayedAgentAlive` — proven, and NOT this unit's.** It is not one of the four
rotating extras the brief lists, so I did not wave it through:

```
head 47689cc  -count=10 → 1 FAIL of 10   (fails alone: "agent … conn is not a virtualConn (<nil>)")
base f5662a8  -count=8  → 2 FAIL of 8    (identical failure, identical line p2313_onehop_alive_test.go:122)
```

It fails alone at BOTH heads, more often at base, and P31-74's own three suite logs
(`p3174_suite*.log`) contain zero occurrences of it — so it is a pre-existing flake in a cell that
races registration against the `conns` assertion, not a regression from 47689cc.

The absent baseline member is the known lock-order flake the brief names; it did not fire, it
passes alone, and the baseline file was not edited.

---

## 11. RESIDUE — WHAT I AM NOT DECIDING

- **§4's new hole is reported, not fixed.** Fix shape is the requester's: either the disposition
  must not be decided from an unauthenticated name (defer to the exchange, which the unit's own
  P2805 finding says costs the v0 arm), or a carried channel must not be reachable by a name the
  hop has not pinned. Both are policy calls with the same trade-off the unit already documented.
- **§8's name split** (offer name vs registration name) is pre-existing and now load-bearing on a
  second decision; nothing in this chain compares the two.
- **blind-carry-under-`require`** — requester's, still open, no cell claims it.
- `TestP1512CleanupDropsChannelsMuBeforeRelayMu` — known lock-order flake, untouched.
- P31-17 not touched (canary authorisation is a human decision). No production patch, no push, no
  arm/close.

---

## 12. FILES / WORKTREES

```
reviewed (untouched):  /opt/data/tmp/probe123/wt-p3001 @ 47689cc, porcelain empty
probes (not shipped):  /opt/data/tmp/probe123/wt-p3175 @ 47689cc + p3175 probes
                       /opt/data/tmp/probe123/wt-p3175base @ f5662a8 + base cell
probe sources saved:   /opt/data/tmp/probe123/p3175_probes/{p3175_rereview_probe_test.go,p3175_table_test.go}
logs:                  /opt/data/tmp/probe123/P31/logs/p3175_suite_run{1,2,3}.log
```

---

reviewed_by: reviewer (B1-reread — independent re-review; I authored P31-73, the review that found this arm, and this is the same question re-measured at the fix)
verdict: FIX-FIRST — B1 IS CLOSED on the per-agent arm P31-73 measured open (Q1: no sec_challenge, record=false, hello forwarded verbatim 329/329 at 47689cc, 3/3 runs; mutation forcing the guard back to the principal flips my cell AND the shipped cell RED while both controls stay green, mutant restored to MUTANT=0 and porcelain empty). The unification is real: one predicate, three call sites, name-aware, both postures proven (E2E-active sealed offer; E2E-off cleartext name), P2805 6/6 green plus 12 chain cells green — the strong/weak rule is correct and the first attempt's failure is not merely moved. But the mechanism that closed it hands a DISPOSITION DECISION to an unauthenticated name: an UNSIGNED cleartext sec_hello naming a relay_all agent makes this hop CARRY a channel whose principal policy is local — measured carried=0 at base f5662a8, carried=1 at head 47689cc (§4), so this is a capability the hop did not have before, not a re-description. `relayedOfferFor` parses before the pin/deny check and the answer is recorded for the channel's life. Also named, not fixed: the offer-name/registration-name split means P31-72's drop keys on vc.agentID while the record is filed under the offer name, so the record survives channel_close (pre-existing at base, but this unit makes the disposition follow the offer name); P31-71's floor then refuses fail-closed under the other id with a reason string that would be false for a peer that did negotiate. Sealed-offer bypass of a NAME row: NO — an un-openable sealed frame yields no name, falls to the weak key, records nothing, and is refused E2E_KEY_REQUIRED (§3). Suite: run4 (clean, probes out of the package, GOROOT=go1.25.0-stock) 730 PASS / 11 FAIL, all 11 baseline, extra vs baseline EMPTY; run1 rolled one extra, TestP2313_OneHopRelayedAgentAlive, proven at BOTH heads (1/10 head, 2/8 base, fails alone at :122) so pre-existing and not this unit's; the extra rotates, so neither "one extra" nor "zero new" is claimed as a property. Residue: the §4 fix shape is a policy call (requester's), as is blind-carry-under-require — neither decided here.
verdict_sha_of_head: 47689ccd42e329b0c2f26cd3aceecf543d860124

---

## 13. VERIFICATION RECORD (post-commit re-run of the probe cells)

The probe cells are NOT part of the shipped suite (§10 runs clean without them). They are retained
at `/opt/data/tmp/probe123/p3175_probes/` and were re-run as a unit under the sanctioned toolchain
after the suite evidence was taken:

```
$ GOROOT=/opt/data/sdk/go1.25.0-stock go1.23.12 build ./...          → rc=0
$ GOROOT=/opt/data/sdk/go1.25.0-stock go1.23.12 test ./internal/server -run 'TestP3175_' -count=1 -v
--- PASS: TestP3175_Q1_PerAgentCarryOwnAttack (2.48s)
--- PASS: TestP3175_Q2_SealedUnreadableGetsNoExchange (0.57s)
--- FAIL: TestP3175_Q2_OfferNameVsRegistrationName (5.25s)      <- finding (§8)
--- PASS: TestP3175_Q3_PeekInstallsNothing (2.25s)
--- PASS: TestP3175_Q2_PostureKeyTable (1.22s)
--- PASS: TestP3175_Q4_PerAgentCarryE2EOff (1.40s)
--- FAIL: TestP3175_Q3_UnauthenticatedOfferChoosesDisposition (0.61s)  <- finding (§4)
FAIL  github.com/falke-ai-circuit/probe/internal/server  13.778s
```

6 PASS / 2 FAIL, and both FAILs are the two findings in this artefact — a probe cell going red on a
defect is the deliverable, not a broken test. The same re-run reproduced both base controls:
`TestP3175BASE_Q3_…` PASS with `carried=0` (base), and the name-split base arm `sink=true`
(§4, §8 attributions hold under the sanctioned GOROOT).

Shipped chain re-run without the probes, same toolchain: 12 cells
(`TestP3169_|P3170_|P3171_|P3172_|P3174_|P2805_`) → `ok … 13.110s`, 0 FAIL.
All three worktrees porcelain=0 (wt-p3175, wt-p3175base, wt-p3001).

### 13.1 The verifier itself (because a red finding makes `go test` exit code meaningless)

Two of the seven cells are REQUIRED to be red — they are the §4/§8 findings, so a plain `go test`
exit code can never be green and "tests pass" would be the wrong assertion. The probes therefore
carry an expected-outcome manifest, `p3175_probes/verify_p3175.sh`: it stages the cells into the
tree, runs them, asserts each cell landed on its DOCUMENTED side (5 PASS / 2 FAIL), flags any
undocumented cell, and always removes the staged files.

```
$ bash /opt/data/tmp/probe123/p3175_probes/verify_p3175.sh
== build ==                build rc=0
  OK    TestP3175_Q1_PerAgentCarryOwnAttack                  PASS
  OK    TestP3175_Q2_OfferNameVsRegistrationName             FAIL
  OK    TestP3175_Q2_PostureKeyTable                         PASS
  OK    TestP3175_Q2_SealedUnreadableGetsNoExchange          PASS
  OK    TestP3175_Q3_PeekInstallsNothing                     PASS
  OK    TestP3175_Q3_UnauthenticatedOfferChoosesDisposition  FAIL
  OK    TestP3175_Q4_PerAgentCarryE2EOff                     PASS
PASS: 7 cells landed on their documented side (5 green, 2 red-by-design = the §4/§8 findings)
VERIFY_RC=0     (worktree porcelain after the run: 0)
```

First draft of that script read the tree WITHOUT staging (so it depended on leftovers and reported
7 MISSING when the tree was clean) and left staged copies behind. Both are fixed; it is idempotent
from a clean tree now, which is the only state worth verifying from.
