VERDICT FIX-FIRST /opt/data/tmp/probe123/P30-10_REVIEW_FINAL.md e3d8c6159788f7982841823f1365f11bf404ff8f server 11 FAIL 273.130s | relay ok 27.943s | P30 cells 19 PASS

# P30-10 — FINAL REVIEW, P30 repair leg

reviewed_by: reviewer
verdict: FIX-FIRST
verdict_sha_of_head: e3d8c6159788f7982841823f1365f11bf404ff8f
**Commit:** e3d8c6159788f7982841823f1365f11bf404ff8f

REVIEWER. I wrote none of this code. Branch `p30-01/topology-identity`, worktree
`/opt/data/tmp/probe123/wt-p3001`, HEAD `e3d8c61`, `origin/p30-01/topology-identity` = `e3d8c61`,
`git status --porcelain` empty at start and at close (0 lines, MEASURED). Tree did not move under
me. All damage on copies: head archived with `git archive` into `/opt/data/tmp/p3010/`
(151 MB), mutants under `/opt/data/tmp/p3010_mut/`, originals preserved in `/opt/data/tmp/p3010_orig/`.

RECIPIENT EXPERIENCE: ran the P30 cell set, a full `internal/server` package twice, `internal/relay`,
and five purpose-built probes that drive the production endpoint (`p3001Topology` → real mux) —
before opening any source file for the mechanisms I grade below.

## The one blocking finding — F7 is narrowed, not sound

The repair asks: does an equal `HostID` ever fold a registration into a node it does not belong to?
It still does, on the exact measured OVH shape, one layer below the cell that certifies F7.

Shape (probe `TestZZ_Q2b_TwoServersTwoLinksOneBox`, /opt/data/tmp/p3010/internal/server/zz_q2b_probe_test.go,
MEASURED):

    radxa-relay       listener 0.0.0.0:7701   host_id radxa-host-01
    radxa-relay-443   listener 0.0.0.0:443    host_id radxa-host-01
    fwd-server-aaaa1111  link, NO listener, host_id radxa-host-01, carries relay/fwd-server-aaaa1111/via-7701
    fwd-server-bbbb2222  link, NO listener, host_id radxa-host-01, carries relay/fwd-server-bbbb2222/via-443

Observed:

    NODES=[server radxa-relay radxa-relay-443]
    node radxa-relay     children=[relay/fwd-server-aaaa1111/via-7701 relay/fwd-server-bbbb2222/via-443]
                         aliases=[fwd-server-aaaa1111 fwd-server-bbbb2222]
    node radxa-relay-443 children=[]   aliases=<nil>

The `:443` server's forwarded client is rendered under the `:7701` server. `TestP3007_TwoRelaysOnOneBoxStayTwoNodes`
is green through this: it asserts both NODES survive and each keeps its own channel child. It never
asserts whose *forwarded* children are whose, so the F7 cell certifies the half of the ruling that
holds and is blind to the half that does not.

Mechanism, from source: `mergeProof` returns the FIRST same-host relay node for which
`hostIDMayProve` passes (topology_identity.go:277-291); both links pass because neither reports a
listener, so the fallback at :231 fires on `fwd-`; `srvA` sorts first (both own listeners → lexical
`radxa-relay` < `radxa-relay-443`, api_v1_phase4.go:123-132) and takes both links.

Why the information needed to attribute correctly is not on the wire (MEASURED by struct read):

- `ForwardMetadata` (forward_uplink.go:42-53) has fields ListenAddr, MaxAgents, Upstream, Chain, HostID.
- The emit site (forward_uplink.go:175) sets `Upstream`, `Chain`, `HostID` only — **no ListenAddr**.
- Neither producer type has a `ServerID` field at all (`grep ServerID internal/relay/mux.go
  internal/server/forward_uplink.go` → no match); `relayMetadata.ServerID` (relay_ws.go:37) is
  decoded and never emitted by any non-test code.

So a forwarder link cannot name its own server, and with two servers on one box the host-id guess is
wrong half the time. This is the F7 defect with the port signal removed — reached through the
fallback the brief asked me to test, not through the prefix.

Answers to the parent's question 2 directly: **yes, reachable, and it produces a wrong fold.** Also
reachable as two bare links on one box with no server nodes at all — probe
`TestZZ_Q2_TwoDistinctForwarderLinksOnOneBox`, NODES=[server fwd-server-aaaa1111],
`fwd-server-bbbb2222` demoted to an alias with its child carried across. The predicate is not sound,
only narrowed.

Fix (minimal, one direction): carry the declaring server's own id on the link — set
`ForwardMetadata.ServerID = s.serverChainID()` (or the peer's `ServerID`) and have `mergeProof`
require a link's declared server to name the node, refusing the host-id fallback when more than one
same-host relay node exists. A second, cheaper guard: in `mergeProof`, do not return the first match
when the HostID branch has >1 candidate and neither side reports a listener — keep both nodes rather
than guess.

## Q1 — does P30-09's sort close F4? Behaviourally yes; it is uncovered

F4 was "the sort is load-bearing for the resolver". Both halves MEASURED on copies.

Clean head, probe `TestZZ_F4c_SortCarriesTheMerge`: ordinary names, no `fwd-` anywhere, so the naming
fallback cannot cover for the sort —

    aaa-link  (no listener, sorts first lexically)  + zzz-relay (listener 0.0.0.0:7701), equal host_id
    NODES=[server zzz-relay]

Listener-first clause disabled (`if false` around the `li != lj` return, api_v1_phase4.go:124-129),
same probe:

    NODES=[server aaa-link zzz-relay]
    F4 RED: listener-less link "aaa-link" kept its own node — the merge was discarded

So the clause is load-bearing (the revert reached the live path — proved by the probe flipping RED,
not by reading the diff), and P30-09's change does close F4 for the ordinary-name case it was written
for. `TestZZ_F4_Probe` (fwd-named listener) is also green clean.

**But no cell in the tree covers the sort.** `grep -n "sort|rank|ListenFirst|listener first"
internal/server/p30*_test.go` → zero matches. With the listener-first clause disabled, all 19 P30
cells stay GREEN (MEASURED: 19 PASS, `ok ... 0.164s`). F4 is closed by the mechanism and exposed by
the suite: the same revert that F4 named ships silently.

## Q2 — the `fwd-` fallback: unsound, see the blocking finding

Cells that certify benign behaviour and how they hold:

- `TestP3009_FallbackSurvivesWhenNoBehaviourIsReported` — green, and correctly so: two sessions, no
  listener, one `fwd-` id, one plain id → the `fwd-` side folds. That is the intended survivor.
- `TestP3009_NamedForwarderThatOwnsAListenerIsNotAFold` — green, and it BITE: on the F7b revert it
  goes RED (below). The prefix cannot override a listener.

The unsound case is the one neither cell builds: **both sides `fwd-`-shaped, both listener-less,
equal host id** → fold, one node, children merged, no port to justify it. Measured in Q2/Q2b above.

## Q3 — is `claim.Listens()` populated on every live path? Yes on the only path; unprotected

Enumeration (MEASURED): `identityClaim` has exactly one constructor, `claimForSession`
(topology_identity.go:407), one literal in the tree (`:408`), and one call site, `relayNodeFor`
(`:573`). It reads `rs.metadata.ListenAddr`, and `rs.metadata` is set only at
`relay_ws.go:297-302` from the decoded registration. `setAdvertisement`/`advHostID` do not feed the
claim.

Live probe `TestZZ_Q3b_ListenAddrCrossesTheWire` — two registrations over a real `/ws` socket, built
from the PRODUCER's type (`relay.RelayMetadata{ListenAddr: ...}`), decoded by the server:

    session "radxa-relay":     decoded listen_addr="0.0.0.0:7701" Listens()=true
    session "radxa-relay-443": decoded listen_addr="0.0.0.0:443"  Listens()=true
    NODES=[server radxa-relay radxa-relay-443]

So the predicate is live, not zero-valued, on the path that matters.

**The residual risk is real and uncovered.** Every F7/F7b cell injects `&relayMetadata{...}` directly
in-process, and `p3001RegisterRelay` never sets `ListenAddr` (p3001_registration_adv_test.go:45:
`&relay.RelayMetadata{Version: "1.20.4", HostID: hostID}`). Renaming the decode tag
(`relayMetadata.ListenAddr` → `json:"listen_address"`, relay_ws.go:17) leaves all 19 P30 cells GREEN
(MEASURED). One word on either side of the wire reverts the repair to name-only behaviour and nothing
in the suite says so.

## Mutation falsification — F1, F2, F5, F7b (each mutant confirmed to reach the live path)

Call sites enumerated first, per the brief:

- F1 parser: `clientNameFromFirstFrame` — one caller, `advertisedSnapshot` relay.go:49.
- F2 tag: emit at relay.go:409 (`Advertised: r.advertisedSnapshot()`), consume at relay_ws.go:322.
- F5 cap: `capAdvertisement` — one caller, relay_ws.go:323 (the live registration path; the second
  `setAdvertisement` at :650 is the dead `advertised_children` frame, out of scope).
- F7b gate: `hostIDMayProve` — one caller, `mergeProof:287`, reached from `relayNodeFor:574`.

| Mutant | Cells RED | Cells that stayed green |
|---|---|---|
| **F1** old parse restored (`agent_id` / `agent.id` / top-level `name`) | `TestP3006_RealClientFirstFrameIsAdvertised` | `UnparseableFirstFrameIsSkipped`, `EmptyAdvertisementIsOnTheWire`, `OldRelayOmitsTheField` |
| **F2** `omitempty` restored on `relay.RelayMetadata.Advertised` | relay pkg: `TestP3006_EmptyAdvertisementIsOnTheWire`; server pkg: `TestP3001_EmptyAdvertisementIsAClaim` (`advertises = <nil>`, `advertised_children is absent ... the zero did not survive JSON`) | the other 18 |
| **F5** `capAdvertisement` returns uncapped | `TestP3006_RegistrationCapIsEnforced` — `rendered 2500 children from a 2500-entry claim, want the cap 2000` | the other 18 |
| **F7b** bare-prefix `hostIDMayProve` restored (the dc9aa0d body) | `TestP3009_NamedForwarderThatOwnsAListenerIsNotAFold` **and** `TestP3009_ListenerlessForwarderWithPlainNameStillFolds` | all four `TestP3007_*` and all `TestP3001_*` |
| **F3** wiring `nf.SetHostID(s.ownHostID())` deleted | `TestP3006_ForwarderWiringDeclaresHostID` — `timed out waiting for upstream host_id for the forwarder link` | `TestP3001_ForwarderDeclaresHostID`, `TestP3001_PairWithRealProducersMerges` |

F7b's two cells going red together is the file's own stated condition for a two-sided predicate, and
it holds. No cell is decorative on these four findings.

## Three uncovered mechanisms (the same defect class, one layer out)

Each of these reverts a live-path mechanism and leaves the whole P30 set GREEN (MEASURED, 19 PASS
each time). This is the finding P30-08 opened with, still present:

1. **Sort** (api_v1_phase4.go:123-132) — listener-first clause disabled → 19/19 green (see Q1).
2. **`listen_addr` wire handoff** (relay_ws.go:17 ↔ relay/mux.go:70) — decode tag renamed →
   19/19 green (see Q3). `claim.Listens()` is therefore protected by construction only.
3. **`advertisedSnapshot` → `RelayMetadata.Advertised` wiring** (relay.go:409) — set to `nil` →
   all 4 relay-package P3006 cells green AND all 19 server cells green. F1's cell reads
   `r.advertisedSnapshot()` directly; nothing asserts the value reaches the registration frame.
   The F2 tag is exercised on both sides, the F1 value is not.

## Suite parity — re-derived name-for-name, two rounds

MEASURED on `/opt/data/tmp/p3010` (the `git archive` of e3d8c61), Go
`toolchain@v0.0.1-go1.24.4.linux-amd64`.

Round 1 (`server_r1.log`), `FAIL github.com/falke-ai-circuit/probe/internal/server 283.637s`, **10 names**:

    TestCredentialExec_Negatives
    TestCredentialExec_RedactsAllSinks
    TestP1904_CredentialsGetBodiesNeverCarryToken
    TestP1904_RotateAgentEndToEnd
    TestP19R26_PostRestartIdempotentRerotate
    TestP19R26_RestartKeepsRotatedToken
    TestP19R26_RotationsPersistIncrementally
    TestP2108_DeadHopStaysNamed
    TestP2108_TwoHopChain
    TestP818ExecRefusesMismatchedJobClaim

Round 2 (`server_r2.log`), `FAIL ... 273.130s`, **11 names** — the same ten plus
**`TestP2107_RotationReformsOneNodeOnly`**. `diff r1_fails.txt r2_fails.txt` → one added line, nothing
removed.

`internal/relay`: `ok github.com/falke-ai-circuit/probe/internal/relay 27.943s` (no FAIL).

Reading: the parent's claimed set of 10 is my round 1 exactly, and the parent's claim that the
rotation family flakes is CONFIRMED by my own two rounds — `TestP2107` is present in one and absent in
the other with no code change between them. A count is not a set, so: the set across two rounds is
the known eleven, and the only name that moves is `TestP2107_RotationReformsOneNodeOnly`. Nothing new,
nothing attributable to P30.

P30 cells at clean head: **19 PASS / 0 FAIL**, `ok ... 0.170s` (10 TestP3001 + 2 TestP3006 + 4
TestP3007 + 3 TestP3009). `go build ./...` exit 0; `go vet ./internal/server/ ./internal/relay/`
exit 0.

## What holds

- F1 mechanism correct; cells bite. `clientNameFromFirstFrame` reads `.result.name` through
  `protocol.Envelope` → `protocol.AgentInfo`, matching the producer at internal/agent/agent.go:592-604
  (struct read: `Name: a.cfg.Name` inside `AgentInfo`, marshalled into `Envelope.Result`).
- F2: tag removed on the producer, pointer pair on the receiver; both sides measured red on revert.
  `nil` still absent (relay pkg `OldRelayOmitsTheField` green).
- F5: cap enforced at the only live registration path, truncation not refusal, `advertises` survives,
  excess logged with count (:74-75).
- F7b: predicate is behavioural; the prefix survives only where neither side reports a listener, and
  `TestP3009_NamedForwarderThatOwnsAListenerIsNotAFold` proves a named listener is not folded.
- F7 as far as NODES: two listeners on one box stay two nodes, each with its own channel child
  (F7 cell green, and it is the cell that would hide the Q2b defect if the child attribution were
  assumed rather than asserted).

## Minimal fix list

1. **Blocking — Q2b wrong fold.** Carry the declaring server on a forwarder link and require it:
   `ForwardMetadata.ServerID` set at forward_uplink.go:175 from the peer's own id; `mergeProof`
   refuses a link whose declared server does not name the candidate node, and refuses the host-id
   fallback when >1 same-host relay node exists. Add a cell on Q2b's shape asserting the `:443`
   server's forwarded child is NOT under the `:7701` node.
2. Cover the sort: one cell with ordinary names where the listener-less link sorts first (the F4c
   shape above), so disabling the clause reddens something.
3. Cover the `listen_addr` wire handoff: one registration over a real socket built from
   `relay.RelayMetadata` with `ListenAddr` set, asserting `claimForSession(rs).Listens()` (the Q3b
   shape). Without it the repair is one tag typo from reverting silently.
4. Cover F1's wiring: assert `advertisedSnapshot()`'s value reaches `RelayMetadata.Advertised` at
   registration (relay.go:409). Today all 23 cells stay green with that line set to `nil`.

## SHAPE

`SHAPE parallel internal/server/forward_uplink.go:ForwardMetadata vs internal/relay/mux.go:RelayMetadata`
— two structs now carry the same registration-metadata subset (ListenAddr, MaxAgents, Upstream,
Version/HostID/Advertised in one, Chain in the other) and they already diverge: the server's forwarder
type has no `Advertised` and neither has `ServerID`, so the link cannot say which server it belongs to
(item 1 above lands on this seam). Not a duplicate definition — two wire shapes for one registration —
but it is the second place a metadata field must be added, and the failure mode is a silent absence.

## Carried, not required here

F6 (`claimFromSession` doc comment name, `TokenFPScope`/`advHostID` residue), F9 (dead
`advertisedChildrenFrame` at topology_identity.go:326 with no caller — confirmed: one grep hit, the
declaration; duplicate `firstNonEmpty`), registration-time-only advertisement, the duplicated
`relay/<relayID>/<name>` convention in two packages. Named as carried; not graded.

## Evidence classes

E1: every probe and package run above, on my own copies. E2: every mutation row, re-derived after the
revert was confirmed to reach the live path (probe flipping red, or the cell's own failure text naming
the mutated value). E3: none relied on. E4: none load-bearing. INHERITED: nothing — the parent's 10-name
set and 27.945s relay time were treated as claims and re-measured (my relay 27.943s, my round 1 set
identical, my round 2 set one longer).
