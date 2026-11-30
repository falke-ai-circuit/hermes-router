VERDICT FIX-FIRST /opt/data/tmp/probe123/P30-12_REVIEW_FINAL2.md 1a46503 P30 focused 27 PASS 0 FAIL; internal/server FAIL 281.002s; internal/relay ok 27.945s; FAIL set 11 names

# P30-12 — FINAL REVIEW, ROUND 2 (whole P30 leg at `1a46503`)

reviewed_by: reviewer
verdict: FIX-FIRST
verdict_sha_of_head: 1a46503d96483157454877aa80a41fcfd846f0fa

**Commit:** 1a46503d96483157454877aa80a41fcfd846f0fa
**Branch:** p30-01/topology-identity, worktree /opt/data/tmp/probe123/wt-p3001, origin == HEAD, porcelain 0
(at every sample: before the review, after every probe, at close)
**Base for the falsification worktrees:** e3d8c61
**Evidence classes:** E1 = I ran it and read the output · E2 = re-derived myself · E3 = tool output I executed · E4 = inherited claim.
**Evidence, re-runnable:** every probe named below is a file on disk, run against a copy
(`go test -count=1 -v -run TestP3012 ./internal/server/` in `/opt/data/tmp/p3012/wt-copy`):
`p3012_rename_probe_test.go` (stale declaration after rename), `p3012_rename2_probe_test.go`
(the same, asserting the upstream's own node list), `p3012_probe_test.go`
(`ReconnectAfterDrop` PASS, `TargetChangeRebuildsLink` FAIL), `p3012_order_probe_test.go` (axis 3, 3 orders).
Mutant logs: `/opt/data/tmp/p3012/mut-f*.log`; summary `/opt/data/tmp/p3012/mutations.txt`.
All damage under /opt/data/tmp/p3012/. `wt-p3001` never written to (porcelain 0 re-checked after every probe).

---

## 0. Lane + frame

My lane: verdicts, not implementation. No product code was touched. The only files I created are review
probes, and they live in copies (`/opt/data/tmp/p3012/wt-copy`, `wt-guard`, `wt-e3d8c61`, `wt-f*`), never in the
graded worktree.

Request framed: the brief asks whether the whole P30 leg, at one head, still carries the seven findings, with
P30-11 (the new +683/−19 in the registration and peer-adoption path) attacked on four named axes. Recipient
modeled: the operator reading GET /api/v1/topology, and the second operator whose box has two listener servers
— the box P30-11 says it repaired. Method: run it, don't read it — real sockets, real registration path, real
peer-adoption API, real suite. Reading alone is not reviewing, and the reverse of reading is not a proof either:
every claim below is a command I ran, quoted.

---

## SHAPE (G-G-SHAPE-FINDING)

`SHAPE parallel internal/server/forward_uplink.go:ForwardMetadata.ServerID` — P30-11 introduces a **second**
wire field naming the same fact that `internal/server/relay_ws.go:37 RelayMetadata.ServerID` already names,
with two different JSON tags (`server_id` on both — same tag, two structs) and two readers
(`topology_identity.go:442 claimForSession` reads `rs.metadata.ServerID`; `topology_identity.go:274 mergeProof`
compares it). No reuse: `ForwardMetadata` is a separate type from `RelayMetadata` even though both carry
`HostID`/`ListenAddr`/`Chain` and now `ServerID`. That is the parallel-helper shape. It is defensible for a
forwarder hop (a forwarder is not a relay and does not carry `relay.RelayMetadata`), but it is the shape, and
it is why the two sides can drift: **the producer side of one of them is unset** (finding B2).

---

## 1. The suite, re-derived name for name (MEASURED-BY-ME)

Four executions. I do not present any inherited number as mine; where the parent's number reproduces I say so.

| Run | Command | Result |
|---|---|---|
| focused P30, r1 | `go test -count=1 -run 'P30' -v ./internal/server/` | **27 PASS, 0 FAIL**, `ok 0.731s` (E1) |
| full `internal/server`, r1 | `go test -count=1 ./internal/server/` | FAIL, **292.461s**, 11 names (E1) |
| full `internal/server`, r2 | same | FAIL, **281.002s**, 11 names (E1) |
| `internal/relay` | `go test -count=1 ./internal/relay/` | **ok 27.945s** (E1) |

FAIL set, re-derived name for name, **identical in both runs** (11/11, no drift this round):

```
TestCredentialExec_Negatives            TestP1904_CredentialsGetBodiesNeverCarryToken
TestCredentialExec_RedactsAllSinks       TestP19R26_RestartKeepsRotatedToken
TestP1904_RotateAgentEndToEnd            TestP19R26_RotationsPersistIncrementally
TestP818ExecRefusesMismatchedJobClaim    TestP19R26_PostRestartIdempotentRerotate
TestP2107_RotationReformsOneNodeOnly     TestP2108_TwoHopChain
                                         TestP2108_DeadHopStaysNamed
```

Parent claimed "focused 27 PASS 0 FAIL, server FAIL 283.071s, relay ok 27.948s, FAIL set exactly the known
eleven". **Reproduced in every part** — 283.071s vs my 292.461/281.002s is the same population with rotation
variance, not the same number, so I report mine. The known flake moved the way the brief predicted it could:
previous rounds measured 10 names then 11, differing only by `TestP2107`. Both of my runs took the 11-name
branch; the 10-name branch is **not** re-derived by me and I do not claim it.

---

## 2. Blocking finding B1 — the declared name is stale after the first re-adoption (axis 1, axis 4)

**This is the P30-01 defect with a longer fuse, and it is the finding that fails the leg.**

Mechanism, from source: `peers.go applyPeerUplink` sets the name *after* an early return on the forward target —

```go
cur, curTok := pm.srv.uplinkForwardTarget()
if cur == peerURL && curTok != "" {
    return                      // <-- the ONLY guard, keyed on TARGET, not on NAME
}
...
pm.srv.SetForwardServerID(id)   // P30-11, line 523 — unreachable when the target is unchanged
pm.srv.SetUplinkForwardTarget(peerURL, raw)
```

A peer record that keeps the same `upstream` but changes its **id** (a rename, a delete+recreate, a re-adoption
of the same box under its real name) never reaches line 523. The live link keeps the previous declaration.

Measured (E1), `TestP3012_Probe_RenameKeepsStaleDeclaration` and `TestP3012_Probe_RenameWhatUpstreamLists`, both
through the production path (POST/DELETE `/api/v1/peers` with `uplink:true` → `applyPeerUplink` → live link):

```
STEP1 adopted "peer-old-name" declares server_id="peer-old-name"
STEP2 delete=204 create=201
STEP3 upstream relay nodes = [peer-new-name] ; live link declares "peer-old-name"
AXIS-1/4 FAILED: upstream lists this box under "peer-new-name", the live link declares "peer-old-name"
                 (absent from the upstream's node list: true)
```

The second line is the killing detail: the upstream's topology contains **only** `peer-new-name`. The link
declares an id that exists on no node. `mergeProof`'s own P30-11 branch then does exactly what it was written to
do with an absent name — keeps the link as its own node, forever:

```go
if claim.ServerID != "" { ... log "declares server_id %q and no relay node carries that name — keeping its own node" ; return "", "", false }
```

So on the operator's screen: a permanent, silent second node for a box that has one server. That is the
duplication P30-01 removed, returning **through P30-11's refusal path**. The brief named this failure mode for
axis 1 ("a declaration that is correct only until the first reconnect is the P30-01 defect with a longer fuse");
it is correct until the first **re-adoption with an unchanged target**, which is a rename — i.e. until the
operator next corrects a peer id.

Second, independent mechanism on the same axis — the target *does* change (`SetUplinkForwardTarget` closes the
forwarder, `forward_policy.go:374-378`), but nothing ever builds a new one. Measured (E1),
`TestP3012_Probe_TargetChangeRebuildsLink`:

```
STEP1 ok: link up
STEP2 FAILED: after a target change no second agent reached the upstream
forwarder state: map[closed:true conn_nil:true declared_server_id:radxa-relay
                      forwardServerID:radxa-relay-renamed forwardURL:http://127.0.0.1:42495 forwarder_nil:false]
```

`forwardServerID` **did** pick up the new name; the link is `closed:true`, `conn_nil:true`, and
`uplinkForward()` returns the dead forwarder because `s.forwarder != nil`. The next arrival then dereferences a
nil conn:

```
panic: runtime error: invalid memory address or nil pointer dereference
  gorilla/websocket.(*Conn).WriteMessage(0xacb280?, ...)
  internal/server.(*UplinkForwarder).ForwardAgent(...) forward_uplink.go:405
  internal/server.(*Server).forwardArrival(...) forward_policy.go:448
  internal/server.(*Server).handleWebSocket(...) server_ws.go:300
```

**Scope note, stated honestly:** the `closed=true` latch and the nil-conn deref are **pre-existing** (P21-04,
`6126516`; `git blame` on `forward_uplink.go:130-140` and `:258-272` — not introduced by P30-11). They are
observations, not P30-11 damage. But they are reachable *because* P30-11's own comment asserts the ordering
requirement "a target change tears the live link down, and the next link must be built with the name that is
current at that point" — and no next link is ever built. So the P30-11 statement is true about the *intent* and
false about the *code*, and B1 stands on the rename path regardless, where no panic is involved.

**Minimal fix (numbered, for the coder):**
1. In `applyPeerUplink`, move `SetForwardServerID(id)` **before** the same-target early return, and make the
   early return also compare the declared name: `if cur == peerURL && curTok != "" && name == id { return }`.
   The name is not the target; keying the no-op on the target alone is the whole bug.
2. Add a cell that renames a peer record under a live uplink and asserts the *upstream's* recorded `server_id`
   equals the new id — through `POST/DELETE /api/v1/peers`, not by calling the setter. Both probes above are
   that cell; the second one additionally asserts the upstream's node list, which is what makes it bite.

---

## 3. Blocking finding B2 — the relay producer never sets `ServerID` (axis 4)

The brief asks whether the chosen id is genuinely what the upstream lists the box under **on a real peer
record, not merely on the test fixture**. Partly yes, partly no, and the split matters.

- The *forwarder* path is real: `applyPeerUplink` → `SetForwardServerID(id)` → `ForwardMetadata.ServerID` →
  `rs.metadata.ServerID`. `TestP3011_AdoptionNamesTheLink` and my rename probes drive the real API (E1).
- The *relay registration* path is **dead**: `grep -rn "ServerID" internal/relay/` returns **nothing** (E1).
  `relay.RelayMetadata` **declares** `ServerID` (`internal/relay/mux.go` — `ServerID string
  json:"server_id,omitempty"`), the server **reads** it (`relay_ws.go:37`), and the producer in
  `internal/relay/relay.go:388-401` builds:

  ```go
  Metadata: &RelayMetadata{ListenAddr: …, MaxAgents: …, Upstream: …, Version: version.Wire(), HostID: hostID,
                           Advertised: r.advertisedSnapshot()},
  ```

  `ServerID` is **absent from the composite literal**. A registering relay can therefore never declare which
  server it is; `claim.ServerID` is `""` for every real relay session, and the whole explicit-merge branch
  (`topology_identity.go:267-287`) is reachable only by a forwarder link or by a test that injects
  `relayMetadata` in-process.

Why this is blocking rather than cosmetic: the leg's own doctrine is that a claim must come from the producer
(`P30-06` rewrote F1 for exactly this reason — "read the advertised set from the real producer"). Here the
field is on the struct, on the wire type, and read on the far side, and no producer sets it. Every cell that
covers the explicit branch uses either `p3001AddSession(..., &relayMetadata{ServerID: ...})` (a hand-built
struct: it *constructs its subject's input*) or the forwarder path. This is precisely the second warning the
brief earned this round — "do not accept a cell that constructs its subject's input" — and it applies to the
leg's own newest claim.

Honest scope: P30-11's brief only promised the *forwarder* link names its server, and it does. So B2 is not a
P30-11 regression; it is an **unfinished declaration**, and it is what makes axis 4's answer "no" for the relay
half. Either the producer sets it (`ServerID: r.cfg.RelayID`, which is the id the upstream lists the relay
under — the exact reasoning P30-11 applies to the forwarder) or the field is removed from `RelayMetadata` so the
tree stops advertising a capability no producer has. Leaving it declared-but-never-set is the
indistinguishability class F2 exists to remove.

**Minimal fix:** set `ServerID: r.cfg.RelayID` in `relay.go`'s registration literal, plus a cell that reads the
`server_id` the **upstream recorded for a relay session** after a real `/ws` registration (`p3011DialRegister`
already builds from the producer's own type — it is the right harness and nothing currently asserts on it for
this field).

---

## 4. Axis 2 — the refusal's UX: visible, and it degrades silently

The brief asks whether an undeclared link on a two-server box "looks like a real peer that never resolves".
Two measurements:

1. **The refusal is logged, not published.** `mergeProof`'s absent-name branch logs
   `"declares server_id %q and no relay node carries that name — keeping its own node"` (E1, read at
   `topology_identity.go:283`; the message appears in the probe runs' stderr). Nothing on the wire distinguishes
   the refused link from a genuine second peer: `TopologyNode` publishes `aliases`, `identity_confidence`,
   `host_id`, `advertises`, `advertised_children` — and the refused link gets `identity_confidence:"unknown"`,
   the same label an unproven but *legitimately* separate node gets (`TestP3001_UnprovenPairStaysTwoNodes`
   asserts exactly that label for two truly-distinct registrations, E1).
2. **No consumer reads any of it.** `grep -rl "identity_confidence\|aliases" web/src/` → **0 files** (E1).
   `Network.tsx`'s `TopoRaw` type does not carry `aliases`, `identity_confidence`, `host_id`, `advertises` or
   `advertised_children`; `transformTopology` reads `id/name/version/type/active/via/children` only. So the
   entire P30 identity vocabulary — the thing that makes "we refused to merge" legible — is published to nobody.

Combined with B1: a renamed peer leaves a permanent duplicate whose only trace is a server-side log line the
operator never sees, on a UI that renders it as a normal relay node. That is the "silent permanent duplicate"
the brief warned axis 2 about, and it is worse than the pre-P30 state only in that it is now *deliberate*.

Not blocking on its own (the brief puts the UI out of scope as an observation), but recorded as **F1-obs:
`identity_confidence` has no consumer — the operator cannot distinguish a refused merge from a real second
host.** Given B1 produces exactly that state, the fix for B1 should not ship without at least one consumer, or
the same defect recurs invisibly.

---

## 5. Axis 3 — fold order: the guard is order-independent (PASS)

`mergeProof`'s host-id branch counts **every** candidate before answering. The brief asks whether counting
against `existing` while earlier links in the same pass are already folded makes an ambiguity look like a
single candidate depending on order. Measured (E1), `TestP3012_Probe_UndeclaredTwoLinksBothOrders`, three
insertion orders including links-before-servers and reversed listeners:

```
order=servers-first    nodes=[server radxa-relay radxa-relay-443 uplink-one uplink-two] folded=0 aliases=0
order=servers-reversed nodes=[server radxa-relay radxa-relay-443 uplink-one uplink-two] folded=0 aliases=0
order=listen-reversed  nodes=[server radxa-relay radxa-relay-443 uplink-one uplink-two] folded=0 aliases=0
```

No fold, in any order. The reason is structural and worth stating: a fold **removes** the link's node and
appends its id to the canonical node's `Aliases`, but `mergeProof` compares `n.HostID` and `n.Type` on the
surviving node — the folded link no longer appears as a relay node, so it cannot become a second candidate and
the count never drifts down. The guard is sound here. Two nodes is correct-and-ugly, as P30-11 states.

---

## 6. Mutation falsification — all five reverts COMPILED and reached the live path

Method: `cp -a` the graded worktree per mutant, apply the revert textually, then **`go build ./internal/server/`
and `go vet ./internal/server/` before any test**, and record both exits. A revert that does not compile proves
nothing (the warning this round: "the child's stated base-revert method did not compile at all"). Every mutant
below reports `build_exit=0 vet_exit=0` — the code compiled and the test binary linked, so the revert genuinely
reached the path the cells exercise. Raw per-mutant logs: `/opt/data/tmp/p3012/mut-f*.log`, summary
`/opt/data/tmp/p3012/mutations.txt`.

| # | Revert | build | vet | Cells that went RED |
|---|---|---|---|---|
| F1 | `clientNameFromFirstFrame` back to `agent_id`/`agent.name`/`name` | 0 | 0 | `TestP3006_RealClientFirstFrameIsAdvertised` |
| F2 | `json:"advertised_children,omitempty"` restored | 0 | 0 | `TestP3006_EmptyAdvertisementIsOnTheWire` |
| F5 | `capAdvertisement(...)` removed from `relay_ws.go` registration | 0 | 0 | `TestP3006_RegistrationCapIsEnforced` |
| F7b | `hostIDMayProve` back to the `fwd-` spelling test | 0 | 0 | `TestP3009_NamedForwarderThatOwnsAListenerIsNotAFold`, `TestP3009_ListenerlessForwarderWithPlainNameStillFolds` |
| F7c | `ServerID` dropped from the emitted `ForwardMetadata` | 0 | 0 | `TestP3011_ForwarderWiringDeclaresServerID`, `TestP3011_DeclaredNameIsThePeerRecordID`, `TestP3011_TwoServersTwoLinksAttributeByName` |

All five are honest: each revert is caught, and each is caught by a cell that reads the **upstream's** recorded
value rather than the test's own struct (F1's cell drives `relay.advertisedSnapshot`; F5's registers over a real
`/ws` socket; F7c's cells read `up.relays[linkID].metadata`).

**One gap in that table, and it is the important one.** F7b's revert reddens only the two P3009 cells —
`TestP3011_TwoServersTwoLinksAttributeByName` and `..._UndeclaredLinksOnATwoServerBoxDoNotFold` **stay green**
under it. I verified the converse too, because a mutation matrix that only runs one direction is a claim about
my own patch rather than about the tree: reverting **P30-11's candidate-count guard** alone (back to
`return` on first match) compiles (`build_exit=0`) and reddens **exactly one** cell,
`TestP3011_UndeclaredLinksOnATwoServerBoxDoNotFold` — the other seven P3011/P3009 cells stay green, and the
P3009 property cells stay green as well. So F7b and the guard are covered by **disjoint** cells, which is
correct but means no single cell exercises "the property (behavioural listener) and the ambiguity count
together". Not a defect; recorded because the leg's coverage story should not overclaim.

Also verified and rejected as evidence: copying `p3011_forward_attribution_test.go` to `e3d8c61` to prove the
cells were RED at the base. It **does not compile** there — `downA.SetForwardServerID undefined (type *Server
has no field or method SetForwardServerID)` (E1). The cells cannot demonstrate their own RED-by-construction;
the mutation table above is the evidence, and I state that explicitly rather than presenting a green-on-revert
as a base-revert.

---

## 7. Nemesis gate — three hostile attacks, all answered

1. **"The declaration is correct until the first reconnect."** Run: rename under a live uplink. Fails — the link
   declares an id no node carries (B1). Confirmed against the upstream's own node list, not against the test's
   expectation.
2. **"The tests construct their subject's input."** Run: `grep` for the producer of `ServerID`. The relay half
   has no producer at all (B2); the forwarder half does, and its cells are honest. Split stated rather than
   averaged.
3. **"The guard is order-dependent."** Run: three insertion orders. Does not reproduce; PASS, with the
   structural reason (folded links stop being relay nodes) stated.

Recipient POV check: the operator's screen shows a duplicate relay node with `identity_confidence:"unknown"`
and no UI field that would say why — and `web/src` reads none of the identity vocabulary. Drift check: request
framing (attack P30-11 on four axes) held; implementation drift found in **B1** (the ordering comment is not the
code) and **B2** (a declared field with no producer); verification drift avoided by refusing to present the
parent's numbers as mine and by reporting the 10-name branch as unre-derived.

---

## 8. What survives, and what does not

Survives at `1a46503` (E1 unless noted): F1, F2, F5 (cells red on revert, all compiled); F7's `hostIDMayProve`
property (F7b); F7c's forwarder wire path and its absent-name refusal; the listener-first sort and the
`listen_addr` handoff (both covered by cells now, per `TestP3011_ListenerFirstSortCarriesTheCanonicalID` /
`..._ListenAddrCrossesTheWire`, green, and the sort's clause was independently exercised by the F7b revert run);
the ambiguity guard (F7b's guard half, red on its own revert).

Does not survive: the declaration's **durability** (B1) — and because the refusal path is silent, B1 presents as
the original duplication; the relay-side declaration (**B2**) — declared, read, never produced.

The single sentence that fails this leg: a name set once, behind a guard keyed on a different variable, is not a
declaration — it is a fact about the first adoption.

---

## 9. Open items (named, not delegated)

- **B1** — `applyPeerUplink` early-return ordering; needs the name in the no-op comparison. Blocking.
- **B2** — `relay.RelayMetadata.ServerID` has no producer; set it from `r.cfg.RelayID` or remove the field. Blocking.
- **F1-obs** — `identity_confidence` / `aliases` have no UI consumer (`0` files in `web/src`). Observation, but it
  is what makes B1 invisible.
- Pre-existing, out of P30-11's diff, recorded so the next round does not attribute it: `UplinkForwarder.Close()`
  latches `closed=true` and is never replaced, so any target change leaves a dead forwarder that
  `uplinkForward()` keeps returning and `ForwardAgent` dereferences a nil conn (`forward_uplink.go:405`).
- Not re-derived by me: the 10-name flake branch of the suite, and any claim about `e3d8c61` RED-ness of the
  P3011 cells (they do not compile there).
