unit: P31-153R2 review
owner: reviewer
sha: 0327ea0
suite: R1 -run 'TestP3153_' 6/6 PASS (3 unit cells + 3 pre-existing per-peer cells) ok 11.126s, plus reviewer probe PASS | R2 children-half mutation 1/1 FAIL, restored 1/1 PASS | R3 base log re-derived 957 RUN / 12 FAIL, head 959 / 13 (parent-review logs, not re-run) + 7 candidates x -count=3 isolated both trees (head 20/21 green, 1 red at host load 9.25; base 21/21) | R4 topology family 1 run ok 2.301s, go vet ./... exit 0
mutation: children-half-removed fail (A3 FAILED: represented 2 times, top-level=1 child=1) | restored pass
reviewed_by: reviewer
verdict: PASS
verdict_sha_of_head: 0327ea0472a0a40cab60431627cddd5267ccf60e
open: all three fix items closed on measured shapes; live OVH unmeasured (P31-156); the "3/3 in isolation" sentence in A3 is a quiet-box sample — at host load ~9.2/6 cores one isolated run of P3182_SeqFault reds at 5.35s, same load class A3 names; two cosmetic line-cite drifts noted.

# P31-153R2 — re-gate of the FIX-FIRST on 49dcd0e

Reviewed at `0327ea0472a0a40cab60431627cddd5267ccf60e`, parent `49dcd0e`,
`git rev-list --left-right --count origin/main...0327ea04` = `0	0`. Worktrees,
detached, nothing edited/committed/pushed in the reviewed repo, no host touched:
`rv153r2` (head), `rv153r2mut` (mutation), `rv153r2probe` (reviewer probe,
untracked), `rv153base` (751e859). Toolchain every run:
`GOROOT=/opt/data/sdk/go1.23.12 PATH=/opt/data/sdk/go1.23.12/bin:$PATH
GOPATH=/opt/data/gopath GOFLAGS=-mod=vendor`.

| Cell | Question | Verdict | Evidence |
|---|---|---|---|
| R1 | comment true of the code, child shape renders once | PASS | E1 read + E2 cells + E2 own probe |
| R2 | children-half mutation reds the cell | PASS | E1 mutant diff, E2 run |
| R3 | A3's two corrections present and measured | PASS | E1 quoted lines + E2 log re-derivation + E2 isolation runs |
| R4 | no collateral damage | PASS | E1 stat/symbols, E2 vet + family |

SHAPE parallel internal/server/api_v1_phase4.go:375 (new child-id index in
`handleV1Topology`) vs internal/server/api_v1_phase4.go:209 (existing relay-child
walk that emits the relayed edges): both traverse `nodes[i].Children`, and no
"every id on the graph" helper exists to share (`aliasParents` at :484 maps
alias→node, not child ids). Five lines inside one function — named as parallel,
not counted as a defect.

## R1 — the comment now matches the code, and the child shape renders once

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

The parenthetical is at `:425-426` ("a direct registration, or a child of a
relay node") and the map it tests at `:439` is now the tree. Ordering is sound:
the only two sites that write `Children` are `:191` and `:195`, both above the
build; the appends after it (`:404` direct agents, `:449` mirror nodes) carry
none (`grep -n Children` shows no later write).

Committed cells, `go test ./internal/server -run 'TestP3153_' -count=1 -v` —
6/6 PASS, `ok … 11.126s` (the three unit cells plus the three pre-existing
per-peer cells the same prefix matches). The child cell's own log — E1/E2:

```
--- PASS: TestP3153_RelayChildIsNotMirroredTwice (0.00s)
    p3153_topology_alias_fold_test.go:211: node id=radxa-e54c type=relay children=[balrog-win]
    p3153_topology_alias_fold_test.go:211: node id=srv-5d0d34e2 type=relay children=[]
    p3153_topology_alias_fold_test.go:214: edge radxa-e54c->balrog-win type=relayed
    p3153_topology_alias_fold_test.go:214: edge server->srv-5d0d34e2 type=uplink
```

No top-level `balrog-win`, one child entry, one parent edge, from the relay.

My own probe — the shape I failed 49dcd0e with (relay session `radxa-e54c`
carrying child `balrog-win`, plus forward link `fwd-srv-073dd2f8` and
`markMirrored` for that agent), built on the raw session/forwarder path, not the
committed helper (`rv153r2probe`, uncommitted) — E1:

```
    rv153b_probe_test.go:44: node id=radxa-e54c … children=[map[… id:balrog-win … via:radxa-e54c]]
    rv153b_probe_test.go:44: node id=srv-5d0d34e2 aliases=[fwd-srv-073dd2f8] type=relay children=<nil>
    rv153b_probe_test.go:47: edge radxa-e54c->balrog-win type=relayed
    rv153b_probe_test.go:64: balrog-win: top-level nodes=0 child entries=1
--- PASS: TestRV153_RelayChildPlusMirrorStaysOneNode (0.00s)
```

At 49dcd0e the same probe printed `top-level nodes=1 child entries=1` and two
relayed parents. Now once, under the relay that carries it, mirror edge gone.

The comment's two justification clauses are true, checked not assumed:
`web/src/pages/Network.tsx:59-61` pushes `n.children` into `agents` (the
operator sees one box, `via` = the relay), and `assertEdgesResolve`
(`p3001_topology_identity_test.go:176-185`) builds its known-id set through
`p3001ChildIDs`, so a child id is a node for the edge check. E1.

## R2 — falsification on the children half only

`rv153r2mut` at 0327ea0, test kept, only the inner loop removed —
`git diff --stat`: `1 file changed, 1 insertion(+), 5 deletions(-)` (the one
insertion is the marker comment). RED, on the child assertion itself — E1/E2:

```
    p3153_topology_alias_fold_test.go:211: node id=radxa-e54c type=relay children=[balrog-win]
    p3153_topology_alias_fold_test.go:211: node id=balrog-win type=agent children=[]
    p3153_topology_alias_fold_test.go:214: edge srv-5d0d34e2->balrog-win type=relayed
    p3153_topology_alias_fold_test.go:234: A3 FAILED: agent "balrog-win" is represented 2 times (top-level=1 child=1), want 1 …
--- FAIL: TestP3153_RelayChildIsNotMirroredTwice (0.00s)
FAIL	github.com/falke-ai-circuit/probe/internal/server	0.009s
```

That is the comment's failure mode verbatim: the agent re-emitted as a top-level
node with a second relayed parent. Restored (`git checkout --`, porcelain empty),
same cell GREEN (`ok … 0.007s`). The guard is what the cell bites; the cell does
not pass for a reason adjacent to the assertion.

## R3 — A3's corrections are present, and the evidence is what was measured

Base method, quoted (`P31-153_TOPO_ALIAS_FOLD.md`, lines 168-174):

```
That base run was taken at 751e859 **without** this unit's test file (the test
file and the three source files are all part of the unit, so a base tree means
none of them). The earlier sentence in this artefact claiming the base run kept
the test file and stashed only the sources is deleted: with the test file
present and the sources reverted both P3153 cells go red (A2 mutation,
guard-deleted direction), so that method could only have produced a 14-item
list. The 12-item list above is the no-test-file run and nothing else.
```

Identity, quoted (lines 182-189):

```
The single head-only cell is a load artifact, and its IDENTITY IS NOT A FACT. It
roams between runs: `TestP3184_DowngradeRaceDropsRecord` (one coder run),
`TestP3172_*` + `TestP3176_MatchingName` (reviewer's first, contaminated
parallel run), `TestP3182_SeqFaultUnregisteredDropsRecord` (reviewer's clean
sequential run). Every instance passes 3/3 in isolation at head and at base.
Stated as a class: one head-only cell fails under full-suite load and roams
between runs (P3184, P3172, P3176, P3182 observed); each passes 3/3 in
isolation at head and at base; attribution to a specific test is not a fact.
```

Both corrections are in place: the base method is the no-test-file tree, and no
sentence names a test as *the* 13th — each name is attached to a run, the class
is load, the identity explicitly not a fact. The 12-name list above that
paragraph is my 12, line for line.

Re-derived from my own logs, not taken from the artefact — E2:

```
head_suite2.log: RUN=959  FAIL=13  FAIL github.com/…/internal/server 521.954s
base_suite2.log: RUN=957  FAIL=12  FAIL github.com/…/internal/server 499.630s
base FAIL set = the 12 common, name for name; head = same 12 + TestP3182_SeqFaultUnregisteredDropsRecord
base log: 0 occurrences of LocalRelayPublishesForwarderAlias / MirrorEdgeFoldsOntoTheRelayNode /
          RelayChildIsNotMirroredTwice; the only TestP3153_ names there are the pre-existing per-peer cells
```

So 957 really is the no-test-file tree and the 12-item list is that run's. The
isolation sentence I closed by measurement (it had been wider than my parent
runs): 7 candidates, one test per process, `-count=3`, both trees —

```
HEAD 0327ea0: P3184 ok 1.357s | P3182_SeqFault FAIL 5.349s | P3182_NotEnvelope ok 1.172s
              P3172_ChannelClose ok 1.195s | P3172_Reconnect ok 2.060s | P3172_DirectAck ok 0.493s | P3176_MatchingName ok 4.841s
BASE 751e859: all 7 rc=0 (2.848 / 2.412 / 2.876 / 2.787 / 3.292 / 0.156 / 4.263s)
```

20/21 green at head, 21/21 at base. The one red is load, not the diff: the host
was at load average 9.25 on 6 cores during that sweep, the failing sample burned
5.349s against 0.38-0.41s for five immediate re-runs of the same cell once the
box quietened (`ok` ×5 at 0.381/0.429/0.400/0.451/0.410s). Same 15-16s signature
appears whenever the cell shares a process with its siblings: selecting four
fault families together `-count=3` at head produced
`--- FAIL: TestP3182_SeqFaultUnregisteredDropsRecord (15.47s)` in the first
iteration and passed in the next two. Class load/co-residency, as A3 states;
"passes 3/3 in isolation" is a quiet-box sample, not an unconditional property,
and I record it as such rather than restating it as a guarantee.

## R4 — no collateral

`git show 0327ea0 --stat` and `git diff 49dcd0e 0327ea0 --stat` are identical —

```
 internal/server/api_v1_phase4.go                  | 13 ++++
 internal/server/p3153_topology_alias_fold_test.go | 95 +++++++++++++++++++++++
 2 files changed, 108 insertions(+)
```

Zero deletions. The api side is one hunk (`@@ -361,9 +361,22 @@`): 8 comment lines
plus the 5-line children loop, nothing else. `relayNodeFor`,
`appendUniqueChildren` and the relay-child edge loop do not appear in the diff at
all (`grep -cE 'relayNodeFor|appendUniqueChildren'` on the diff = 0), so my
C5(c) conclusion — OVH nesting `server → radxa-e54c → relay/…/balrog-win` —
holds unchanged and was not re-measured; live OVH stays P31-156's.

Collateral checks: topology family green at head (E2) —

```
go test ./internal/server -run 'TestP2103_Topology|TestP2104_RelayPolicyRegistersUpstreamWithMirror|TestP2309TopologyNodeCarriesVia|TestP3001_|TestP3009_|TestP3010_|TestP3019_|TestP3153_LocalRelay|TestP3153_MirrorEdgeFolds|TestP3153_RelayChild' -count=1
ok  github.com/falke-ai-circuit/probe/internal/server  2.301s
```

(includes `TestP3019_ClientsNestUnderThePeerNode`), and `go vet ./...` exit 0
(9.8s cold cache; the coder's 2.5s is theirs and is not contradicted). The full
internal/server suite was NOT re-run: the 49dcd0e numbers above are cited from my
own logs, per the unit cap.

## Hostile audit (five attacks, none survived)

1. "The cell is green for an adjacent reason (something else already skips the
   mirror)." Answered by R2: removing only the children half reds exactly that
   cell with the duplicate node and the second relayed parent.
2. "The green shape is an artifact of the committed harness." Answered by R1's
   independent probe on the raw session/forwarder path: top-level=0, child=1.
3. "The comment is true only for children present before the map is built."
   Answered by reading the handler: `Children` is written at `:191`/`:195`, never
   after `:372`.
4. "The guard changes direct-agent rendering." The map gains only ids that
   already exist as children; the direct loop is unchanged for every top-level
   id, and the topology family is green.
5. "A2's mutation quote was carried over from the parent rather than run."
   Reproduced today, to the line: `p3153_topology_alias_fold_test.go:234: A3
   FAILED: agent "balrog-win" is represented 2 times (top-level=1 child=1)`.

Drift check — request: fix items 1/2/3 map one-to-one onto R1/R2/R3, nothing else
was asked or done. Implementation: the diff is the comment's guard plus its cell;
no behaviour outside `handleV1Topology` moved. Verification: the shape is the one
I failed plus my own probe, and every number in this artefact comes from a run I
made in this unit or from my parent logs, labelled as such.

## Carried, non-blocking (no action in this unit)

- N1: the artifact family is load/co-residency — the same cell reds at ~15-16s
  when it shares a process with its siblings, and once at 5.35s on a loaded box
  even alone. A3 is right in class, and its "3/3 in isolation" is a quiet-box
  sample (see R3).
- N2: in the child shape the survivor is the relay-child entry, so its `active`
  comes from the relay session, not the mirror's `UpstreamLive`. Hidden today —
  no live path creates a mirror record for a relay-session child (`markMirrored`
  at `forward_policy.go:685`, `forward_toggle.go:176`, both forward-own-agent) —
  and one-host/one-node remains the right rule.
- N3: cosmetics — A1/A4 still cite 49dcd0e offsets (`:364-367`, `:396`,
  `:376`, `:426/:433`) while describing the head guard; at 0327ea0 those anchors
  are `:372-380`, `:409`, `:389`, `:439/:446`. Claims right, offsets not
  re-based.
- N4: the producing agent's artefact header carries `reviewed_by: reviewer` and
  `verdict: NEEDS-REVIEW` before any reviewer read it. Harmless here (the verdict
  of record is this file); reviewer attribution should not be pre-filled.

## Evidence index

| Claim | Class | Where |
|---|---|---|
| `knownNode` indexes children; parenthetical now true | E1 | `api_v1_phase4.go:372-380`, `:425-426`, `:439` |
| children all attached before the map (`:191`/`:195` < `:372`) | E1 | read + `grep -n Children` |
| comment's justification clauses (Network.tsx flatten, edge check admits child ids) | E1 | `Network.tsx:59-61`, `p3001_topology_identity_test.go:176-185` |
| committed cells 6/6 green, child renders once | E1/E2 | `-run 'TestP3153_'`, ok 11.126s |
| reviewer probe shape now single representation | E1 | `TestRV153_RelayChildPlusMirrorStaysOneNode` |
| children-half mutation RED on the child assertion | E1/E2 | `rv153r2mut`, 1 file / +1/−5 |
| restored GREEN, worktree clean | E2 | `git checkout --`, ok 0.007s |
| A3 states base 751e859 without the test file | E1 | artefact lines 168-174 |
| A3 no specific 13th; class load, identity not fact | E1 | artefact lines 182-189 |
| 959/13/521.954s and 957/12/499.630s as quoted | E2 | `runs/head_suite2.log`, `runs/base_suite2.log` |
| base log carries no topology P3153 tests | E2 | grep counts 0/0/0 |
| 7 candidates × -count=3 isolated, both trees | E2 | head 20/21 (one red at load 9.25, 5 re-runs 0.38-0.45s), base 21/21 |
| co-residency red at ~15.5s | E2 | 4 families together, `-count=3`, head, first iteration |
| diff 2 files / +108 (13 + 95), 0 deletions | E1 | `git show 0327ea0 --stat` |
| `relayNodeFor` / `appendUniqueChildren` / relay-child edge loop untouched | E1 | diff has 0 occurrences |
| topology family green; vet exit 0 | E2/E3 | ok 2.301s; `go vet ./...` → 0 |
| live OVH topology | — | not measured; P31-156 |
