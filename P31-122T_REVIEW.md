# P31-122T — second-party review of 176a871 (the refusal now sealed with the key its peer holds)

VERDICT FIX-FIRST /opt/data/tmp/probe123/P31/P31-122T_REVIEW.md 176a87148138a8f03a6cf17b06ddb7d98d23ffa7 suite: internal/server 495.020s, 11 FAIL (identical by name to the artefact's 11), 0 new; P31-122S cells 3/3 PASS

**Commit:** 176a87148138a8f03a6cf17b06ddb7d98d23ffa7
reviewed_by: reviewer
verdict: FIX-FIRST
verdict_sha_of_head: 176a87148138a8f03a6cf17b06ddb7d98d23ffa7

| field | value |
|---|---|
| unit | P31-122T (second-party review of P31-122S / 176a871; the parent measured the fix, so the parent cannot grade it) |
| repo | `/opt/data/tmp/probe123/wt-p3001` · branch `p30-01/topology-identity` · HEAD 176a871 · 0/0 vs origin · **porcelain empty at start and at close** |
| commit judged | `176a871` (parent `5766688`) · 5 files +604/−58 |
| start state | `git status --porcelain` EMPTY. The standing trap did not fire. |
| probes | `/opt/data/tmp/probe123/P31/mut122t` (scratch worktree at 176a871; mutant + probe files, never in the shipped tree) |
| suite logs | `/opt/data/tmp/probe123/P31/p31122t_after_server_full.log`, `p31122t_after_suite.log` |

SHAPE parallel `internal/server/forward_policy.go:728` `writeForwardRefusal` ↔ `internal/server/l3_terminus.go:536` `sealAgentFrameFor` — two functions that each decide which key an agent-ward frame is sealed under, and the older one still decides FLEET unconditionally from its `peerSeals bool`. `sealAgentFrameFor` is a genuine reuse for its own callers (`sendAgentFrame`, the refusal path); it is not made the one author because `writeForwardRefusal` was left in place with four live call sites passing `true`. That parallel is U1.

---

## The five questions

### T1 (BLOCKING) — the key decision is NOT one author. Three peers that cannot open a fleet frame still get one.

`encryptAgentFrame` survives at six sites. What each addresses, and whether that peer can open a fleet frame:

| site | peer addressed | can it open a fleet frame? | verdict |
|---|---|---|---|
| `l3_terminus.go:538` (`sealAgentFrameFor`, `rec == nil`) | peer with **no** record | yes, by definition | **legitimate fleet arm** — this is the one author for its callers |
| `l3_terminus.go:483` (`sendAgentFrame`, `rec == nil`) | same, pre-record | yes | **legitimate** — byte-identical to the old path, and `sendAgentFrame` is now routed through `sealAgentFrameFor` for the record case |
| `l3_terminus.go:452` (`sealAgentFrameL3`) | none — **zero callers** | n/a | dead code carrying a fourth fleet decision (U4) |
| `forward_toggle.go:157` | the **upstream peer** on a forward link, not an agent | yes — an uplink holds the shared token | **legitimate**; not agent-ward |
| `relay_sec.go:253` (`writeSealed`) | the handshake peer, before any record exists | yes — `openHandshakeFrame` uses the fleet key until `sec_sealed` | **legitimate by protocol** |
| `forward_policy.go:744` (`writeForwardRefusal`, `peerSeals=true`) | whichever caller passes `true` | **NO, for a record-holding peer** | **F1 UNFIXED — U1** |

`relay_ws.go:2210` is a seventh: `s.encryptAgentFrame(pong)` on the relayed ping path, addressed to a **live, registered, L3-live** agent. Fleet-sealed unconditionally. **U3.**

**Reachability of U1, measured (E1).** The `sec_hello.agent_id` of a direct handshake is checked only for non-emptiness (`agent_sec.go:415`); it is never shape-checked. A peer may therefore negotiate an L3 record under a relay-shaped name and then register declaring that *same* name, so `sealedFor == agentID` and the shape gate at `server_ws.go:411` is reached with the record LIVE and `peerSeals=true`:

```
BEFORE: l3Session("bad/name") present=true; e2eActive=false; the peer HOLDS k_s2c
SHIPPED: 241 bytes, message type 1
SHIPPED PREFIX: "{\"id\":\"\",\"type\":\"error\",\"error\":{\"code\":\"FORWARD_AGENT_NAME_"
peer's L3 reader parses seq=8872770094665179682 (its ledger expects 1)
=> SEQ GAP: the agent's ledger faults and the read loop FAILS THE LINK (agent.go:787)
opened as the L3 frame its ledger named: session: l3 payload did not authenticate: agent "bad/name" channel 0 dir 2 origin 1 seq 8872770094665179682: cipher: message authentication failed
```

That is F1's exact shape, on the direct leg, after a commit whose one-line claim is that the key decision has ONE author. The other three `true` sites (`:444`, `:503`, `:567`) are the same helper and inherit the same defect; I measured `:413` and assert the others by identity of the call, not by a probe.

### T2 (BLOCKING) — `refusalArmL3NoRecord` is not the rare degradation it is documented as. It is the DEFAULT on every orphan-prevention door, and it re-enters P31-121 C3a.

The arm is reached whenever a door **drops the record and then refuses**. That is not an edge case — it is the P31-78/P31-82 design, which deliberately drops the record before answering so a refusal cannot leave orphaned keys. Four such doors exist in `relay_ws.go` alone: route-verify (`:1316-1322`), name-shape (`:1140`, `:1165`), name-binding (`:1216`), and binding-compose (`:1268`).

Measured, two doors, independently (E1):

```
BEFORE refusal: composedID="relay/p3180-r1/p3180-proven-x" l3Session!=nil=true (the peer holds these keys)
[server] relay p3180-r1 channel 311: refusal sealed for the agent under the l3-no-record key
PROBE forward_refused channel=0 code=AGENT_ROUTE_ID_MISMATCH payload_b64_present=false
AFTER refusal: l3Session("relay/p3180-r1/p3180-proven-x")=false (record gone => arm l3-no-record)
```

```
[server] relay p3180-r1 channel 311: refusal sealed for the agent under the l3-no-record key
PROBE name-shape forward_refused channel=0 code=FORWARD_AGENT_NAME_SHAPE payload_b64_present=false
```

With `payload_b64` absent the relay writes its **plaintext** control envelope (`relay.go:702-708`). Read the way the agent actually reads it — `openInboundFrame` takes `liveL3` FIRST and calls `L3FrameSeq`:

```
RELAY forwards: payload_b64_present=false code=AGENT_ROUTE_ID_MISMATCH
DOWNSTREAM BYTES: 405 bytes, prefix "{\"error\":{\"code\":\"AGENT_ROUTE_ID_MISMATCH\",\"mess"
agent L3FrameSeq reads seq=8872765758093881890; ledger expects 1 => true
=> ClassifyL3(seq gap) == L3FailLink => agent.go:787 logs "failing the link" and CLOSES: SILENT-CLOSE BY SEQ FAULT
```

So the new arm converts "wrong-key sealed refusal" into "guaranteed link fault carrying no refusal at all". Both outcomes kill the link; the new one also guarantees the code is never read. The peer that holds live keys is told **nothing** — P31-121 C3a, through a new door. The commit's rationale ("nothing correct can be authored here") is true about the *key*, and wrong about the *outcome*: something correct can be authored, by notifying **before** dropping the record. Nothing here does that.

**The revoke path specifically, as the brief asked.** The record DOES survive `closeSessionsFor`, and the reason is worth stating because it is accidental: `dropL3Session(agentID)` at `revoke_enforcement.go:464` keys on the **revoked** name, while the record is keyed by the **composed** id `relay/<link>/<name>`. On the shipped `/revoke` path (`agentID` = bare name) the drop misses, the record is still present at `:539`, and the L3 arm authors correctly — the F1 cell's own log says so: `refusal … sealed under the l3 key`. **No race.** When the revoked name IS the composed id, `dropped=2` and then the victim loop matches nothing (`bare != agentID` at `:506`), so no refusal is emitted and no channel is torn down at all — a different, non-blocking shape. The race the brief hypothesised does not occur; U2 occurs on the other five doors instead.

### T3 (BLOCKING) — three weakenings required, three more run. All six bite a NAMED cell.

Every mutation keeps the branch and makes its body inert (or restores the pre-fix call); none is a deletion. Scratch worktree at 176a871, `run 'TestP31122S'` unless noted.

| # | mutation | required? | result |
|---|---|---|---|
| A | `sealAgentFrameFor`: `if rec == nil \|\| true` — the fleet arm for a record-holding peer | yes (a) | **RED** `TestP31122S_RelayedL3LiveRefusalReadableAndLinkSurvives` — reproduced the parent's exact line: `FAILING LINK … expected-next 1 observed 6059110400580765824: session: seq gap on this channel`; also RED `…_SealedRegistrationRefusalSealedUnderRecord` |
| B | `sealedTraffic` conjunct body inert, branch kept (`&& false`) | yes (b) | **RED** `TestP31122S_KeylessRelayedPeerGetsPlaintextRefusal` — `the keyless peer got a code but not through policyRefusalLine` |
| C | `server_ws.go` F2b site restored to `writeForwardRefusal(conn, nil, …, true)` | yes (c) | **RED** `TestP31122S_SealedRegistrationRefusalSealedUnderRecord` — `the refusal shipped as message type 1, not a sealed L3 frame` |
| D | the whole L3 arm inert (`composed != "" && false`) | extra | **RED** `…_RelayedL3LiveRefusalReadableAndLinkSurvives` — `the refusal KILLED THE LINK ("l3 link fault" …)` |

(a) reproduced independently, same cell, same seq-gap assertion class. Restore: `git checkout internal/server/` → `git status --porcelain` **empty**; shipped tree at 176a871 confirmed clean before and after.

**What no mutation can red, because no cell exists:** the `writeForwardRefusal(…, true)` sites (U1), the relayed pong (U3), and the `l3-no-record` doors (U2). A guard with no cell is why all three survive a green suite.

### T4 — the three cells assert what their names claim. The printed arm IS asserted. The gap is coverage, not honesty.

`TestP31122S_RelayedL3LiveRefusalReadableAndLinkSurvives` prints `ARM UNDER TEST composedID=… sealedTraffic=… agentSecState=… agentSec=… e2eActive=… l3Record=…` and then asserts each load-bearing component rather than merely logging it: `composedID() == ""` → `Fatalf` (`:113`), `!sealedTraffic()` → `Fatalf` (`:116`), `l3Session(composed) == nil` → `Fatalf` (`:119`). It also asserts the server's own arm string `under the l3 key` (`:154`) and the absence of all three fault lines (`:146`). **A live record is proven at assertion time**, and the peer's readability is proven through `policyRefusalLine`, not through "bytes crossed". `agentSecState`/`agentSec`/`e2eActive` are logged but not separately asserted — they are covered indirectly by the record's existence, so this is M3 residue (U5), not an M1 gap.

F2a and F2b are honest pins: F2b opens the shipped bytes with the record's own `k_s2c` at an asserted seq 1, asserts the fleet key does NOT open them, and asserts the refusal created no identity. Observed: `224-byte L3 frame at seq 1 opens under the record's k_s2c into code=PEER_ADMITTED_DENIED`.

The real T4 finding is the negative one: **none of the three cells exercises a refusal delivered to a peer that holds a record on a LIVE connection.** All three tear the link down (revoke) or are pre-registration. That is precisely the region where U1, U2 and U3 live, which is why the suite is green over them.

### T5 — collateral re-measured at 176a871. The 11 are identical by name; nothing new.

`go test ./internal/server/ -count=1 -timeout 40m` at 176a871 → `FAIL … 495.020s`, exit 1, exactly 11 `--- FAIL` lines, **set-equal by name** to the artefact's list:

```
TestCredentialExec_Negatives          TestP19R26_RotationsPersistIncrementally
TestCredentialExec_RedactsAllSinks    TestP2107_RotationReformsOneNodeOnly
TestP1904_CredentialsGetBodiesNeverCarryToken   TestP2108_DeadHopStaysNamed
TestP1904_RotateAgentEndToEnd         TestP2108_TwoHopChain
TestP19R26_PostRestartIdempotentRerotate        TestP818ExecRefusesMismatchedJobClaim
TestP19R26_RestartKeepsRotatedToken
```

Nothing NEW. The three P31-122S cells PASS in a focused `-run TestP31122S -v` run (`0.62s`, `0.42s`, `0.03s`). I did not capture per-cell lines inside the canonical package run — it is a non-`-v` invocation, so a cell-level line is not observable there; the cells compile and run in it, and the focused run is the measurement of their result. One harness fact worth recording: a plain `go test ./...` hits Go's **default 10-minute** per-package timeout and panics at `TestP810IdemClaimReplayAndTTL`; with `-timeout 40m` the package completes at 495s. Any future run that reports a timeout there is reporting the default cap, not a red. I measured `go test` exit **1**; the artefact's `make test -> exit 2` is `make`'s own code for a failed recipe, not a disagreement.

---

## Blocking findings

**U1 (BLOCKING, F1 not fixed on the direct leg).** `writeForwardRefusal` (`forward_policy.go:728`) still decides FLEET from a boolean, and four live sites pass `true`: `server_ws.go:413`, `:444`, `:503`, `:567`. For a peer holding a live record this is F1's shape. Measured reachable at `:413` (probe above): the peer's own reader reads the AEAD header as seq `8872770094665179682`, faults, and the link dies. The commit's claim of ONE author is false by construction: `sealAgentFrameFor` was added *beside* the old decider, not in place of it. **Fix:** route the refusal through `sealAgentFrameFor`/`sendAgentFrame` at the peer-aware sites, or take the peer — not a bool — at `writeForwardRefusal`. Evidence: E1.

**U2 (BLOCKING, P31-121 C3a re-enters through the new door).** `refusalArmL3NoRecord` authors nothing and returns `nil` bytes while the peer still holds live keys and still opens L3 first. On the four `relay_ws.go` doors that drop the record before refusing (route-verify `:1316-1322`, name-shape `:1140`/`:1165`, name-binding `:1216`, binding-compose `:1268`) this is the *default* path, not a degradation: the relay forwards a plaintext envelope, the agent reads it as an L3 frame at a garbage seq, and the link closes with no code. Measured on two of the four doors. **Fix:** notify while the record is still held — move the `dropL3SessionOwnedBy` after `refuseRelayChannel`, or pass the record into the author before the drop. Evidence: E1.

**U3 (BLOCKING, F1 on a live path; pre-existing at 5766688).** `relay_ws.go:2210` answers a relayed agent's ping with `encryptAgentFrame` — FLEET — for a channel that may hold a live L3 record. This is not a refusal; it is the steady-state heartbeat, every 15s (`agent.go:28`). A real agent through a real relay with a record dies at its own first ping:

```
REAL AGENT registered L3-live as "relay/p3151-r1/p3151-victim"; e2eActive=true; waiting 40s
AGENT LOG: [l3] FAILING LINK … expected-next 1 observed 24670473319147051: seq gap on this channel
AGENT LOG: [l3] failing the link: l3 link fault for agent "p3151-victim" …
AGENT LOG: … 15s later, again: observed 7529930916985151631
```

Reproduces identically at base `5766688` (`observed 16295333343639393887`, `2291868522612771491`) — so this unit **did not introduce** it, and it is exactly the defect class the unit claims to have closed. T1's own rule makes it blocking: a second author surviving for a record-holding peer is F1 unfixed. Evidence: E1 (live, real agent, both commits).

**U4 (non-blocking).** `sealAgentFrameL3` (`l3_terminus.go:449`) has zero callers — a fourth fleet-key decision reachable by nothing. Delete it or wire it; leaving it invites the next edit to "reuse" the wrong author.

**U5 (non-blocking).** The F1 cell logs `agentSecState`, `agentSec`, `e2eActive` without asserting them. The record's existence covers them indirectly; assert them or drop them from the print so the ARM line is fully load-bearing.

## What is genuinely fixed, and verified

The relayed **revoke** refusal — P31-122R's F1 as that artefact stated it — is fixed. `notifyRelayChannelRefused` no longer seals; it carries bytes whose key was decided once; it takes the channel, so a caller that has already removed it from `session.channels` still names its key. The F1 cell proves the whole chain from the agent's seat: `composedID="relay/p3151-r1/p3151-victim"` and `l3Record=true` at assertion time, the code arriving through `policyRefusalLine` as `[policy] admission refused: FORWARD_AGENT_REVOKED …`, the server's own arm line `sealed under the l3 key`, and the link surviving. F2b's call-site fix is real and its cell is a good one. The three required weakenings all red. That work is sound; it is not complete.

## Suite

```
go test ./internal/server/ -count=1 -timeout 40m   -> FAIL 495.020s, 11 FAIL, 0 new
go test ./internal/server/ -run TestP31122S -count=1 -> ok 1.070s, 3/3 PASS
```

## Open item

U1–U3 are one defect with three faces: **the fleet key is still decided outside `sealAgentFrameFor`** — by `writeForwardRefusal`'s bool, by the four doors that drop a record before refusing, and by the relayed pong. The unit closed the path the previous review named and left the same decision in three other places, none of which has a cell. Until one author owns the decision at every agent-ward write, this release cut carries the F1 class on the direct leg, on the orphan-doors, and on every relayed heartbeat.
