VERDICT FIX-FIRST /opt/data/tmp/probe123/P31/P31-130_128_CLEARANCE.md 5f0fc25 suite: no suite applies (spec-only unit, zero product bytes) — targeted cells re-run by me at 56c0bc5: TestP3132_(5) TestP3135_(3) TestP3171_(2) TestP31122S_(3) TestP3125_(5) TestP3126_(3) TestP3180_(4) TestP31122_(5) TestP2805_(3) = 33 RUN / 33 PASS / 0 FAIL at head; under the spec's own §1.2+§2.1+§2.4 applied to a 56c0bc5 mutant the same set is 59 RUN / 51 PASS / 8 FAIL / 0 SKIP — the 8 are named in B1

# P31-130 — clearance ruling on P31-128 (the verdict its author withheld)

**Commit:** 5f0fc25
reviewed_by: reviewer
verdict: FIX-FIRST
verdict_sha_of_head: 5f0fc25

| field | value |
|---|---|
| unit | P31-130 (clearance of the P31-128 spec; parent authored the P31-128 brief, so the parent cannot rule on it — H1) |
| reviewed material | `/opt/data/plugins/hermes_router` commit `5f0fc25`, file `P31-128_AGENTWARD_WRITER.md` 33,855 B, sha256 `0bd7c173088b2b9fc71ff553f6d69d1783bbf57af923e6985052b6aa9a442fe6` |
| product tree | `/opt/data/tmp/probe123/wt-p3001` · branch `p30-01/topology-identity` · HEAD `56c0bc5` · porcelain EMPTY before and after · `0 0` vs origin |
| probe trees | `/opt/data/tmp/p3130mut/wt`, `/opt/data/tmp/p3130mut/wt2` (detached off 56c0bc5, mutants + probes, never in the shipped tree); both removed, wt-p3001 porcelain EMPTY at close |
| toolchain | `GOROOT=/opt/data/sdk/go1.23.12` · `GOFLAGS=-mod=vendor` · `GOTOOLCHAIN=local` · `go version go1.23.12 linux/amd64` |

SHAPE parallel `internal/server/forward_policy.go:728` `writeForwardRefusal` ↔ `internal/server/l3_terminus.go:536` `sealAgentFrameFor` — two functions that each decide which key an agent-ward frame carries; re-measured at 56c0bc5, both still decide (`forward_policy.go:744` fleet-unconditional under `peerSeals`, `l3_terminus.go:538` fleet arm). The spec deletes the first as a decider — that collapse is the unit's premise and it is real. The unit itself adds no code: **SHAPE none** for P31-128 as shipped.

RECIPIENT EXPERIENCE: ran the spec, not read it. Applied its decision table and its call-site rewrites to a throwaway worktree off 56c0bc5 and drove them with the shipped cells and with a probe rig of my own. The probe is the ruling in B1: at 56c0bc5 a shipped-default (`--agent-sec=off`, `--e2e` default true) direct agent has **no L3 record**, `sendAgentFrame` delivers `messageType=1 bytes=31`; with §1.2's B2 row applied the writer prints `row B2 (no record under "p3130-probe") — authoring nothing` and the peer reads nothing. Under the same mutation 8 shipped cells go RED that are GREEN at head (`mut_broad.log` 51 PASS / 8 FAIL; `head_green.log` 8/8 PASS). The cells the spec proposes to ship are not the only net over this change — the existing suite already bites, and it bites the design.

## A1 — four cells, each naming a mutant — PASS with one defect carried to N2

All four names are free in the tree (`grep -rn 'TestP3128' internal/ --include=*_test.go` → empty), each names a mutant (M1–M4), each names the cell that must go RED, and three of four assert a recipient observable rather than "it refused":

- C1 asserts the bytes open under `rec.keys.ServerKey()` at `L3FrameSeq == rec.outSeq+1` into `env.Error.Code`, **and** the peer ledger shows no gap — that is the P31-122T E1 observable (`runs/…: seq 8872770094665179682`, `message type 1`, 241 B), not an admission verdict.
- C2 asserts `payload_b64` opens under the record's `k_s2c` **and** the record is gone afterwards **and** no `refusal NOT sealed` line — the post-condition half is what keeps P31-80's orphan prevention from being traded away.
- C3 asserts the agent's own read path yields `NewPong(env.ID)`, its ledger advances by exactly 1, and the link survives two heartbeat intervals (`agent.go:28` `pingInterval = 15s`).
- C4 states in terms that it guards the class, not a behaviour, and that it is the only one without a recipient observable — D8 is explicit about it, so it is not dressed as evidence.

Where a defect cannot be witnessed at writer level, the lowest witness is named: C2 → "the order of two call sites, so the lowest witness is the relayed-channel rig"; C3 → "a call site that does not call the writer at all, so no writer-level mutation can red it". That is the right answer to the question the brief asked.

Defect (N2, below): C1's mutant and C4's post-condition are both stated against the unchanged tree, and one of them cannot be satisfied — see N2.

## A2 — the nine drop→refuse pairs resolve at the head — PASS (9/9)

Re-read by me at `56c0bc5`, not inherited. Each pair is a drop block whose `continue`-terminated branch ends before the refusal, with no intervening refuse or release:

```
715->720  929->933  955->959  1090->1095  1261->1266
1287->1291  1339->1342  1390->1393  1437->1442
```

`refuseRelayChannel(` → **18** production sites at 56c0bc5 (`720 933 959 1070 1095 1119 1124 1266 1291 1342 1393 1442 1456 1494 1561 1668 1682 2297`) — the spec's 18 is exact. `1056`→`1070` is textually adjacent but **not** a pair: `1056` sits in `relayedOpenL3Drop` which `releaseRefusedRelayChannel`s and `continue`s at `:1060-1062`; `1070` is `relayedOpenNoKey`. So the 9 is right and my wider 14-line window's tenth hit is a false positive by construction, not a missed pair.

Count defects, both real but non-material to the routing list (N1): the spec quotes its own drop grep as **15** sites; that command at 56c0bc5 prints **18** rows (comments at `:1788`, `:1865`) and there are **16** code drops, because `:1897` `s.dropL3Session(vc.agentID)` — the second half of the split-name teardown — is in neither the listed 15 nor any partition class. The routing list is correct where it matters and incomplete where the count is stated.

## A3 — spec-only is true — PASS

```
git -C /opt/data/tmp/probe123/wt-p3001 status --porcelain        -> (empty)
git rev-parse --short HEAD                                       -> 56c0bc5
git tag --points-at HEAD | wc -l                                 -> 0
git rev-list --left-right --count HEAD...origin/…                -> 0  0
git -C hermes_router show --name-only --format="" 5f0fc25        -> P31-128_AGENTWARD_WRITER.md
                                                                    P31-128_AGENTWARD_WRITER.md.sha256
git show --stat 5f0fc25                                          -> 2 files changed, 528 insertions(+)
sha256(md) vs sidecar                                            -> 0bd7c173088b… SIDECAR_MATCH
```

No product bytes, no tag on the product tree, no code in the commit. The sibling defect that P31-126F shipped (a header stamped PASS by its own author) is not repeated: lines 5-7 are still `PENDING`, which is what makes this unit possible.

## A4 — the U2 ordering argument is sound, and it does what the spec says — PASS

Verified by measurement, both directions, on one door (`relay_ws.go:1442`, route-verify), because the claim is about ordering and the door is the same shape at all nine.

Head, drop-before-author (`a4_head.log`):
```
[server] …: route-verify refusal — dropped the composed record "relay/p3180-r1/p3180-proven-x" it can never admit
[server] …: refusal NOT sealed — the channel completed a sealed handshake (…) but this hop holds no record for it
[server] …: refusal sealed for the agent under the l3-no-record key
```
Drop moved after the author, as §3's sequence would leave it (`a4_after.log`):
```
[server] …: refusal sealed for the agent under the l3 key
[server] …: A4PROBE route-verify refusal — dropped the composed record "relay/p3180-r1/p3180-proven-x" after authoring
```
`TestP3182_RouteVerifyDropsRecord` PASS in both trees (0.38s / PASS at head). So: yes, moving the drop after the author leaves the record present at the instant `agentRefusalBytesForChannel` runs, and the refusal is then sealed under the peer's own `k_s2c` instead of falling to `l3-no-record`. The "cannot be re-derived" premise is also true on the code: the keys are `*session.L3RoleKeys` on the record (`l3_terminus.go:84 keys`) produced by the ECDH at `agent_sec.go:531`, and the record is the only holder. D4 stands.

## A5 — no call site can name a key … and the table cannot express a peer with no keys — **FAIL (blocking, B1)**

The literal question passes: `writeForwardRefusal` loses `peerSeals` and takes `agentWardPeer`; no arm, default or bool in the new signature names FLEET or L3; M1 is exactly the mutant that would re-introduce one. `grep -n 'peerSeals' internal/server/forward_policy.go internal/server/server_ws.go` → 3 hits, all the old function and its comment.

The leak is the other way round. The table has no row for **"this peer holds no keys and never will"**, and the one peer construction used at four of five §2.1 sites plus all of §2.4 cannot reach such a row:

- `directPeer.l3RecordKey()` returns `agentID` unconditionally (§1.1). For a direct arrival `agentID` is `info.Name` or the minted `a0-<hostname>` (`server_ws.go:376-380`) — **never ""**. So `l3RecordKey() != ""` for every direct peer, always.
- With the shipped default `--agent-sec` unset → `off` (`cmd/probe-server/main.go:60`, `agent_sec.go:78 DefaultAgentSec = AgentSecOff`), **no L3 record is ever created on a direct leg**. Every such peer therefore lands on row **B2 → "author nothing"**.

Measured at 56c0bc5 with a probe rig (`internal/server/p3130probe_test.go`, throwaway tree):
```
PROBE posture="off" agentSecState="plaintext" l3Record=false e2eActive=false
PROBE DELIVERED messageType=1 bytes=31 first="{\"id\":\"p3130-1\",\"type\":\"ping\"}\n"
```
with §1.2's B2 applied to `sendAgentFrame` (§2.4):
```
[server] sealAgentWard: row B2 (no record under "p3130-probe") — authoring nothing
NO FRAME REACHED THE PEER: read tcp …: i/o timeout
```

This is not an edge case. `agent_sec=off` is the shipped default, so §2.4 makes **every** command, pong and refusal to **every** direct agent a no-op. Eight shipped cells that are GREEN at 56c0bc5 (`head_green.log`) go RED under §2.1+§2.4+§1.2 applied literally (`mut_broad.log`, 59 run / 51 PASS / 8 FAIL):

| cell | message under the mutation |
|---|---|
| `TestP2805_ForwardedSealedAgentRegistersUpstream` | `pong id …: got 1, want 2 within 3s` |
| `TestP2805_ThreeSealedDialsThreeUpstreamRows` | same |
| `TestP2805_ExecReplyCrossesHopConcurrentlyWithPings` | same, repeated |
| `TestP31122_RefusalSealsUnderActivePosture` | `refusal message type = 1, want BinaryMessage (2) under an active posture` |
| `TestP31122_DirectRevokedAgentToldUnderE2E` | "the code reached the log but not through policyRefusalLine" |
| `TestP3132_DirectNameCarryingRelayShapeRefused` | `closed without a named refusal` |
| `TestP3132_NestedRelayNameStillRefused` | same |
| `TestP3135_NamelessDirectAgentIsRefused` | same |

§1.4's justification for B2 — "any plaintext frame is read by `L3FrameSeq` as a seq and faults the link" — is true only of a peer that negotiated L3. For the v0 population there is no reader to be wrong about, and the arm the spec deletes (`refusalArmNone` → relay plaintext / `encryptAgentFrame` plaintext) is the arm that speaks to them. The spec collapses "this peer has no record" into "this peer's record is gone"; they are one row in the table and two different peers on the wire.

**Fix required before implementation:** `directPeer` must carry the fact that separates them — a peer with no record *and* no negotiation gets the plaintext/fleet arm (`unreadPeer`-shaped, `l3RecordKey() == ""`), and only a peer that completed a handshake and whose record is gone reaches B2. Naming that field is the implementation's job; the table needs the row first, because that row is the whole v0 population.

## B2 (blocking) — row B1 on presence alone re-creates the wrong-key seal the parent chain already fixed

§1.2 B1 marks posture and `fleetProven` **"any (irrelevant)"** for a record-holding peer, and §1.2 "Presence, not liveness" defends it: `l3Session`, not `l3SessionLiveFor`, "the right question for every CRYPTO reader". D3 accepts the trade-off as "a stale record seals to a peer that cannot open it — same as today, owned by P31-72's teardown".

**"Same as today" is false, and I measured it.** At 56c0bc5 the stale-record floor refusal goes through `writeForwardRefusal(…, true)` → `encryptAgentFrame` → the **fleet** key, which a v0 arrival holds (it is the shared operator token). Under B1 it is sealed under a record the arrival has never seen a key for, and the arrival cannot open it:

```
TestP3171_StaleRecordDoesNotSatisfyRequire  PASS at head
  -> FAIL under B1: "a v0 peer … was ADMITTED — no refusal reached it"
     [server] PROBE row B1: refusal PEER_ADMITTED_DENIED sealed under the record "p3171-abandoned"
TestP31122_RefusalSealsUnderActivePosture    PASS at head -> FAIL under B1
```

That is the P31-122S defect class (a refusal sealed under a key the addressed peer does not hold) reintroduced by the row that exists to prevent it. The F2a conjunct the spec claims survives ("A3 is the only fleet-seal row and it requires `fleetProven`") does not cover this peer: B1 fires first and marks the conjunct irrelevant. Presence is the right question for a peer that *proved* it was in the handshake; it is the wrong question at a pre-registration floor, which is exactly the distinction `l3SessionLiveFor` was built for (`l3_terminus.go:214-220`, `payload_seal_posture.go:120-133`).

**Fix required:** B1 splits — record present **and** backed by this peer's transport → L3; record present but not backed → the same arm as "no keys" (fleet, because a fleet-capable v0 arrival is who is standing there), with the stale fact logged. Otherwise this row ships the F1 class back onto the floor.

## A6 — nothing already settled is re-litigated — PASS

`git log --oneline 176a871..HEAD -- server_ws.go forward_policy.go l3_terminus.go` → empty, so nothing the spec measures has moved since P31-122T. §5.6 preserves P31-126's drop-inside-the-arm placement; §5.9/§5.10 leave the 12-name baseline and P31-126/126F alone and route their verdict to P31-129; C2 keeps P31-80's orphan prevention as an asserted post-condition rather than trading it for the ordering fix. No drift into the closed units.

One unstated change, non-blocking but it must be stated in phase 2 (N3): moving the drop into `refuseRelayChannel` gives a drop to the **9 refuse sites that have none today** (`1070 1119 1124 1456 1494 1561 1668 1682 2297`). That is probably the right outcome — those are the P31-80 orphan shape — but the spec's partition ("9 refuse-feeding / 3 release-only / 3 pure teardown", "they divide exactly") partitions the 15 *drop* sites, not the 18 *refuse* sites, and the ninth refuse-without-drop door is not named or analysed. A central primitive that changes behaviour at nine doors must say so.

## Non-blocking findings

**N1 — quoted-grep counts do not reproduce.** §1 says "20 lines" and prints 19 (the row for `server_ws.go:329`, a comment, is in the grep's output but not the list; the count is right, the list is one short). §2.5 says 15 drop sites for a command that prints 18 and covers 16 code drops (`:1897` unclassified). Same class as the P31-126R B1 that cost a re-dispatch: a number a command printed must match the number the prose claims.

**N2 — C4's stated post-condition can never be 0.** §2.1's greppable post-condition is `grep -n 'writeForwardRefusal(' internal/server/server_ws.go | grep -cE ',\s*(true|false)\)' == 0`. After the fix, `server_ws.go:329` still carries the comment `// NOT writeForwardRefusal(…, true). …`, which the regex matches. I ran the regex on a post-fix simulation of all five sites: **count = 1, at :329**. C4 would therefore red on correct code. Either the cell excludes comment lines or the post-condition is tightened to the call shape.

**N3 — see A6**, the nine refuse-without-drop doors.

## Materiality tiers spent

M1 (verdict-changing, fully verified live): A5/B1 (probe + 59-cell mutation run + head baseline), B2 (two cells, both directions), A4 (two trees, one door, both log signatures), A3 (porcelain/HEAD/tag/commit contents/sidecar). M2 (spot-checked): A2 (9/9 read at head + both counts), A6 (diff + §5 read). M3 (not spent): prose style, phase ordering, future-projections §7.

## Verdict

**FIX-FIRST.** The premise holds — one writer owning the key decision really is the right shape, A2/A3/A4/A6 are sound and measured, and the ordering fix at `refuseRelayChannel` is verified to do what the spec says it does. But the decision table, applied literally to the shipped default, silences every agent-ward frame on the direct leg (B1), and its "presence, not liveness" row re-ships the wrong-key refusal on the floor (B2). Two blocking findings, both in the table and both cheap to fix before implementation; no product byte should be written until they are.

Blocks the cut (P31-127) at its premise, not the code: P31-131 must not start from this table as written.

## Header verification (run at close)

`ART` below is this artefact's own commit in `hermes_router` — the one sha that necessarily differs between the run and the reader, because committing the file is what moves the head. Every other byte of the output is verbatim, and the run is invariant under amending this file.

```
$ python3 …/close_gate.py P31-130_128_CLEARANCE.md --repo /opt/data/plugins/hermes_router
FAIL P31-130_128_CLEARANCE.md (repo HEAD <ART>)
  - branch has moved: close names 5f0fc25, repo HEAD is <ART> — the verdict is not bound to what ships
rc=1
$ … --no-head-check
PASS P31-130_128_CLEARANCE.md (repo HEAD <ART>)
rc=0
```

`reviewed_by`/`verdict`/`verdict_sha_of_head` all parse; no placeholder; the only failure is the head-check, and it is the gate's own semantics rather than the header: `verdict_sha_of_head` must name the reviewed head `5f0fc25` (as this brief requires), and the commit that carries this artefact necessarily moves `hermes_router` HEAD past it.

Both escapes were run rather than argued — the same file with `**Commit:**` rewritten to its own commit:

```
$ python3 …/close_gate.py /tmp/vartest.md --repo /opt/data/plugins/hermes_router
FAIL /tmp/vartest.md (repo HEAD <ART>)
  - verdict_sha_of_head=5f0fc25 is not the unit head <ART>
rc=1
```

So writing the artefact's own sha into `**Commit:**` fails *harder* — it loses the sha binding entirely — while leaving `5f0fc25` fails only the head-check, which no header can satisfy while the verdict stays bound to the reviewed head. Reported with that single named failure; not worked around, not waived by me.

`child_close_verify.py --unit P31-130 --artefact …` → `verdict : CLOSABLE` (17,914 B at the first commit; larger at this one), no uncommitted files, commit names the unit.
