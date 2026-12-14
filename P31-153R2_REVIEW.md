unit: P31-153R2 review
owner: reviewer
sha: 0327ea0
suite: -run 'TestP3153_' 6/6 PASS (3 P31-153 cells + 3 P3153 per-peer cells) ok 11.526s | mutation cell RED then GREEN | topology family ok 3.763s | go vet ./... exit 0 | 7 roaming candidates x3 in isolation at head AND base, 21/21 PASS each tree | full-package 13/959 (49dcd0e) and 12/957 (751e859) are the PARENT review's runs, cited not re-run
mutation: children-half-removed FAIL (A3: represented 2 times, top-level=1 child=1) | restored PASS
reviewed_by: reviewer
verdict: PASS
verdict_sha_of_head: 0327ea0472a0a40cab60431627cddd5267ccf60e
open: live OVH topology still unmeasured (P31-156, unchanged); the child shape is latent — no live path creates a mirror record for a relay-session child; the head-only suite cell roams and reds on co-residency of ~6 sibling fault tests (16s signature), class load, nothing this diff does

# P31-153R2 — re-gate of FIX-FIRST on 49dcd0e

Reviewed at `0327ea0472a0a40cab60431627cddd5267ccf60e`; parent 49dcd0e;
`git rev-list --left-right --count origin/main...0327ea04` = `0 0` before the
work. Worktrees only: `rv153r2` (head), `rv153r2mut` (children-half mutation),
`rv153r2probe` (my own probe, reviewer-local, uncommitted), `rv153base`
(751e859). `rv153r2` porcelain empty at the end; nothing edited, committed or
pushed in the reviewed repo, no host touched.

Toolchain every run below: `GOROOT=/opt/data/sdk/go1.23.12
PATH=/opt/data/sdk/go1.23.12/bin:$PATH GOPATH=/opt/data/gopath
GOFLAGS=-mod=vendor`.

| Cell | Question | Verdict | Evidence |
|---|---|---|---|
| R1 | comment true of the code, child shape renders once | PASS | E1 read + E2 cells + E2 own probe |
| R2 | children-half mutation reds the cell | PASS | E1 mutant diff, E3 run logs |
| R3 | artefact's A3 corrected, and measured | PASS | E1 quoted lines + E2 42 isolation runs |
| R4 | no collateral damage | PASS | E1 stat/symbol diff, E3 vet + family |
| Shape | one line, both sites | named | E1 |

SHAPE parallel internal/server/api_v1_phase4.go:375 (new child-id index in
handleV1Topology) vs internal/server/api_v1_phase4.go:209 (existing relay-child
walk that emits the relayed edges): both traverse `nodes[i].Children`; no shared
"every id on the graph" helper exists to reuse (`aliasParents` at :484 maps
alias→node, not child ids). Five lines inside one function — named as parallel,
not counted as a defect.

## R1 — the guard the comment claims now exists (PASS)

`api_v1_phase4.go:372-380`, the map the mirror loop reads:

```go
	knownNode := make(map[string]bool, len(nodes))
	for _, n := range nodes {
		knownNode[n.ID] = true
		for _, c := range n.Children {
			if c.ID != "" {
				knownNode[c.ID] = true
			}
		}
	}
```

The parenthetical is at `:425-426`: "An agent that is ALREADY on the graph (a
direct registration, or a child of a relay node) is visible with its true
parent." It is now true of that map, and the map is complete when the mirror
loop asks it: the only two sites that populate `Children` are `:191` and `:195`,
both above the build; the appends after it (`:404` direct agents, `:449` mirror
nodes) carry no children.

Committed cell at 0327ea0, `TestP3153_RelayChildIsNotMirroredTwice`:

```
node id=server type=server children=[]
node id=radxa-e54c type=relay children=[balrog-win]
node id=srv-5d0d34e2 type=relay children=[]
edge server->radxa-e54c type=relay
edge radxa-e54c->balrog-win type=relayed
edge server->srv-5d0d34e2 type=uplink
```

My own probe, `TestRV153_RelayChildPlusMirrorStaysOneNode` (the shape I failed
49dcd0e with, uncommitted, `rv153r2probe`), same shape at head:

```
node id=radxa-e54c … children=[map[… id:balrog-win … via:radxa-e54c]]
node id=srv-5d0d34e2 aliases=[fwd-srv-073dd2f8] type=relay children=<nil>
balrog-win: top-level nodes=0 child entries=1
--- PASS: TestRV153_RelayChildPlusMirrorStaysOneNode (0.00s)
```

One representation, the child entry, one parent edge from `radxa-e54c`, edges
resolve. The shape I measured red at 49dcd0e (`top-level nodes=1 child entries=1`,
two relayed parents) is green here, independently of the committed cell.

The two justification clauses the new comment adds are true, checked rather than
assumed: `web/src/pages/Network.tsx:59-60` pushes `n.children` into `agents`
(operator sees one agent box, `via` = the relay), and "acceptance C counts them"
holds of the acceptance helper itself — `assertEdgesResolve`
(`p3001_topology_identity_test.go:176-185`) builds its known-id set from
`p3001ChildIDs`, so a child id *is* a node for the edge check.

## R2 — children-half mutation (PASS, both directions)

`rv153r2mut` at 0327ea0, test kept, only the inner loop removed:

```
 internal/server/api_v1_phase4.go | 5 -----
 1 file changed, 5 deletions(-)
```

RED:

```
node id=radxa-e54c type=relay children=[balrog-win]
node id=balrog-win type=agent children=[]
edge radxa-e54c->balrog-win type=relayed
edge srv-5d0d34e2->balrog-win type=relayed
p3153_topology_alias_fold_test.go:234: A3 FAILED: agent "balrog-win" is represented 2 times (top-level=1 child=1), want 1
--- FAIL: TestP3153_RelayChildIsNotMirroredTwice (0.00s)
FAIL	github.com/falke-ai-circuit/probe/internal/server	0.010s
```

Restored (`git checkout --`, porcelain empty), GREEN: same cell, `--- PASS`,
`ok … 0.024s`, node list back to the three-node shape above. The guard bites on
the children half and on nothing else; the red shape is the defect verbatim
(two boxes, two relayed parents).

## R3 — the artefact's own account (PASS)

`P31-153_TOPO_ALIAS_FOLD.md` A3, base method — corrected, quoted:

> That base run was taken at 751e859 **without** this unit's test file … The
> earlier sentence in this artefact claiming the base run kept the test file and
> stashed only the sources is deleted: with the test file present and the sources
> reverted both P3153 cells go red (A2 mutation, guard-deleted direction), so
> that method could only have produced a 14-item list. The 12-item list above is
> the no-test-file run and nothing else.

The 12 names above that paragraph are my 12, name for name (line-for-line
identical to C3 of `P31-153_REVIEW.md`). The identity correction, quoted:

> The single head-only cell is a load artifact, and its IDENTITY IS NOT A FACT.
> It roams between runs: `TestP3184_DowngradeRaceDropsRecord` (one coder run),
> `TestP3172_*` + `TestP3176_MatchingName` (reviewer's first, contaminated
> parallel run), `TestP3182_SeqFaultUnregisteredDropsRecord` (reviewer's clean
> sequential run). Every instance passes 3/3 in isolation at head and at base.
> Stated as a class: one head-only cell fails under full-suite load and roams
> between runs (P3184, P3172, P3176, P3182 observed); each passes 3/3 in
> isolation at head and at base; attribution to a specific test is not a fact.

No sentence names a specific test as *the* 13th; the named tests are attached to
runs and the class is load.

The sentence "every instance passes 3/3 in isolation at head and at base" was
wider than my parent measurements (I had P3182 both trees, P3184 head only;
P3172/P3176 never isolated). I closed that gap rather than argue it — 7
candidates, `-count=3` each, one test per process, both trees:

```
HEAD  P3184_DowngradeRaceDropsRecord  ok 5.618s | P3182_SeqFault… ok 6.269s | P3182_NotEnvelope… ok 4.605s
HEAD  P3172_ChannelClose… ok 5.162s | P3172_Reconnect… ok 4.916s | P3172_DirectFailedAck… ok 0.474s | P3176_MatchingName… ok 5.687s
BASE  P3184 3.515s | P3182_SeqFault 3.662s | P3182_NotEnvelope 3.126s | P3172_ChannelClose 2.895s
BASE  P3172_Reconnect 2.889s | P3172_DirectFailedAck 0.221s | P3176_MatchingName 3.816s   (all rc=0, 21/21 PASS per tree)
```

A3's claim is now a measured one, in my own runs, not only cited.

Sharper trigger found while closing it, and it does not contradict A3: the same
7 tests in ONE process, `-count=3`, red without the rest of the suite —

```
--- FAIL: TestP3182_NotEnvelopeDropsRecord (16.13s)
--- FAIL: TestP3184_DowngradeRaceDropsRecord (16.22s)
--- FAIL: TestP3184_DowngradeRaceDropsRecord (16.23s)
FAIL	github.com/falke-ai-circuit/probe/internal/server	107.256s
```

~16s each, versus ~1.5-2s isolated — the same hang signature as the loaded
failure. So the class is co-residency of the fault family, not machine load
alone, and the identity roams inside that family too (P3182_NotEnvelope joined
it). A3's "under full-suite load … identity is not a fact" stays right; the
mechanism is just narrower than "the suite".

## R4 — no collateral (PASS)

```
13  0  internal/server/api_v1_phase4.go
95  0  internal/server/p3153_topology_alias_fold_test.go
```

2 files, +108/-0, matches the claim. `relayNodeFor`, `appendUniqueChildren` and
the relay-child edge loop do not appear in the diff (the only "relayed" string
added is in a comment), so C5(c) — OVH nesting `server → radxa-e54c →
relay/…/balrog-win` — holds unchanged. I did not re-measure live OVH; P31-156
owns it. The in-process nesting cells did run, inside the family: `go test
./internal/server -run 'TestP2103_Topology|TestP2104_…|TestP2309…|TestP3001_|TestP3009_|TestP3010_|TestP3019_|TestP3153_LocalRelay|TestP3153_MirrorEdgeFolds|TestP3153_RelayChild' -count=1` → `ok … 3.763s` (includes
`TestP3019_ClientsNestUnderThePeerNode`). `go vet ./...` → no output, exit 0.

## Nemesis gate — five attacks, none survived

1. *"The new cell was weakened until green."* It asserts total reps == 1,
   top-level == 0, child == 1, child parent == `radxa-e54c`, exactly one parent
   edge, and edges resolve. Removing the guard reds it with the defect verbatim
   (R2). Not decorative.
2. *"The comment's justification clauses are decorative prose."* `Network.tsx`
   really does flatten children into `agents`; `assertEdgesResolve` really does
   admit child ids as nodes. Both read at file:line above.
3. *"The mutation touched more than the children half."* `git diff --stat` in
   the mutant: 1 file, 5 deletions, all inside the map build; restore returns
   porcelain to empty. Direction two is the same tree that passed R1.
4. *"The guard changes direct-agent rendering."* The only ids the map gains are
   ids that already exist as children; the direct-agent loop's behaviour is
   unchanged for every top-level id, and the topology family (P3001 merges,
   P3019 nesting, P2103/2104/2309) is green at head.
5. *"A2's mutation quote was carried over from the parent, not run."* It
   reproduces today, to the line number: `p3153_topology_alias_fold_test.go:234:
   A3 FAILED: agent "balrog-win" is represented 2 times (top-level=1 child=1)`.

Drift check — request: fix items 1/2/3 map one-to-one onto R1/R2/R3, nothing
else was asked and nothing else was done. Implementation: the diff is the
comment's guard plus its cell; no behaviour outside `handleV1Topology` moved.
Verification: the shape is the one I failed plus my own probe, the artefact's
inherited numbers are labelled as mine, and the one number in the artefact that
was ahead of its evidence I measured rather than accepted.

Carried, non-blocking, no action in this unit: (N1) the roaming cell reds on
co-residency of ~6 sibling fault tests, not only on the full suite — A3 is right
in class, under-specified in mechanism; (N2) in the child shape the survivor is
the relay-child entry, so its `active` comes from the relay session and not from
the mirror's `UpstreamLive` — hidden today because no live path creates that
mirror record (`markMirrored` at `forward_policy.go:685`, `forward_toggle.go:176`,
both forward-own-agent), and one host/one node is still the right rule; (N3)
A1's line refs (`:364-367`, `:396`) are 49dcd0e's numbering — at 0327ea0 they are
`:372-380` and `:409`/`:439` — artefact cosmesis only.

## Evidence index

| Claim | Class | Where |
|---|---|---|
| map indexes top-level + children, built before its readers | E1 | `api_v1_phase4.go:372-380` read; child-populating sites :191/:195 |
| child shape renders once, one parent edge | E1/E2 | `TestP3153_RelayChildIsNotMirroredTwice` PASS; `TestRV153_…` top-level=0 child=1 |
| children-half mutation reds, restore greens | E1/E3 | `rv153r2mut` diff 5 deletions, quoted FAIL, then PASS |
| A3 base method + 12 names + no 13th identity | E1 | artefact lines 160-174, 182-189 quoted |
| "every instance 3/3 isolated at head and base" | E2 | 7 tests × `-count=3` × 2 trees, 42 runs, all rc=0 |
| roaming trigger is co-residency, ~16s signature | E2 | 7-test single-process `-count=3` → 3 FAILs, 107.256s |
| stat 2 files +108 (13/95), symbols untouched | E1 | `git diff 49dcd0e..0327ea0 --numstat`; grep of the diff |
| vet clean, topology family green | E3 | `go vet ./...` exit 0; family `ok … 3.763s` |
| live OVH topology | — | not measured; P31-156 |
