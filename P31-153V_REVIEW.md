unit: P31-153V review
owner: reviewer
sha: 0327ea0
suite: R1 -run 'TestP3153_' 6/6 PASS ok 12.589s (runs/r2_head_p3153.log) + own probe 1/1 PASS ok 0.009s | R2 children-half mutation 1/1 FAIL, restored 1/1 PASS | R3 base log re-derived 957 RUN / 12 FAIL vs head 959 / 13 (runs/*_suite2.log) + isolation sweep P3172_ x3, P3176_MatchingName x3, P3184 x3 at head AND base, all PASS (P3182 3/3 both trees from the parent review) | R4 topology family 30 cells 0 FAIL ok 2.714s (runs/r2_family.log), go vet ./... exit 0; full internal/server suite NOT re-run (49dcd0e numbers cited from my own logs)
mutation: children-half-removed fail (A3 FAILED: represented 2 times, top-level=1 child=1) | restored pass
reviewed_by: reviewer
verdict: PASS
verdict_sha_of_head: 0327ea0472a0a40cab60431627cddd5267ccf60e
open: all three fix items closed on measured shapes — the shipped comment's relay-child parenthetical is now implemented by the code, the child shape renders once with one parent edge, the children-half mutation reds the committed cell, and A3's two corrections are present with its numbers re-derived from the same logs; live OVH unmeasured (P31-156); three non-blocking residuals named at the end (mirror `from` can now resolve to a child id, the child entry owns `active`, stale 49dcd0e offsets in A1/A4).

# P31-153V — re-gate of the FIX-FIRST on 49dcd0e

Reviewed at `0327ea0472a0a40cab60431627cddd5267ccf60e`, parent `49dcd0e`,
`git rev-list --left-right --count origin/main...0327ea04` = `0	0`. Worktrees,
detached; nothing edited, committed or pushed in the reviewed repo, no host
touched: `rv153r2` (head), `rv153r2mut` (mutation, restored), `rv153r2probe`
(reviewer probe, untracked), `rv153base` (751e859). Toolchain every run:
`GOROOT=/opt/data/sdk/go1.23.12 PATH=/opt/data/sdk/go1.23.12/bin:$PATH
GOPATH=/opt/data/gopath GOFLAGS=-mod=vendor`.

| Cell | Question | Verdict | Evidence |
|---|---|---|---|
| R1 | comment true of the code, child shape renders once | PASS | E1 read + E2 committed cells + E2 own probe |
| R2 | children-half mutation reds the child cell | PASS | E1 mutant diff, E2 run both directions |
| R3 | A3's two corrections present and actually measured | PASS | E1 quoted lines + E2 log re-derivation + E2 isolation sweep |
| R4 | no collateral damage | PASS | E1 stat / diff symbols, E2 vet + topology family |

SHAPE parallel internal/server/api_v1_phase4.go:375 (new child-id index in
`handleV1Topology`) vs internal/server/api_v1_phase4.go:209 (existing relay-child
walk that emits the relayed edges): both traverse `nodes[i].Children`, and no
"every id on the graph" helper exists to share (`aliasParents` at :484 maps
alias→node, not child ids). Five lines inside one function — named as parallel,
not counted as a defect.

## R1 — the comment now matches the code, and the child shape renders once

`api_v1_phase4.go:372-380`, the map the mirror loop reads — E1:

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

The parenthetical is at `:425-426` ("a direct registration, or a child of a relay
node") and the map it tests at `:439` is now the tree. Ordering is sound: the only
two sites that WRITE `Children` are `:191` and `:195`, both above the build
(`grep -n "\.Children"` → `191`, `195` write; `209`, `375` read). Nothing appends
children after the map is built.

Committed cells — `go test ./internal/server -run 'TestP3153_' -count=1 -v`,
6/6 PASS, `ok … 12.589s` (the three unit cells plus the three pre-existing
per-peer cells the same prefix matches). Child cell's own log — E1/E2:

```
--- PASS: TestP3153_RelayChildIsNotMirroredTwice (0.00s)
    p3153_topology_alias_fold_test.go:211: node id=radxa-e54c type=relay children=[balrog-win]
    p3153_topology_alias_fold_test.go:211: node id=srv-5d0d34e2 type=relay children=[]
    p3153_topology_alias_fold_test.go:214: edge radxa-e54c->balrog-win type=relayed
    p3153_topology_alias_fold_test.go:214: edge server->srv-5d0d34e2 type=uplink
```

No top-level `balrog-win`; one child entry; one parent edge, from the relay.

My own probe — the exact shape I failed 49dcd0e with (relay session `radxa-e54c`
carrying child `balrog-win`, plus forward link `fwd-srv-073dd2f8` and a
`markMirrored` record for that agent), built on the raw session/forwarder path
rather than the committed helper (`rv153r2probe`, untracked) — E1:

```
    rv153b_probe_test.go:44: node id=radxa-e54c … children=[map[… id:balrog-win … via:radxa-e54c]]
    rv153b_probe_test.go:44: node id=srv-5d0d34e2 aliases=[fwd-srv-073dd2f8] type=relay children=<nil>
    rv153b_probe_test.go:47: edge radxa-e54c->balrog-win type=relayed
    rv153b_probe_test.go:64: balrog-win: top-level nodes=0 child entries=1
--- PASS: TestRV153_RelayChildPlusMirrorStaysOneNode (0.00s)
```

At 49dcd0e the same probe printed `top-level nodes=1 child entries=1` with two
relayed parents; now once, under the relay that carries it, mirror edge gone.

## R2 — falsification on the children half only

`rv153r2mut` at 0327ea0, test kept, only the inner loop removed:
`git diff --stat` → `1 file changed, 1 insertion(+), 5 deletions(-)` (the insertion
is the marker comment). RED on the child assertion itself — E1/E2:

```
    p3153_topology_alias_fold_test.go:211: node id=balrog-win type=agent children=[]
    p3153_topology_alias_fold_test.go:214: edge srv-5d0d34e2->balrog-win type=relayed
    p3153_topology_alias_fold_test.go:234: A3 FAILED: agent "balrog-win" is represented 2 times (top-level=1 child=1), want 1 — the mirror record must not add a second box for an agent the graph already shows; nodes=[server radxa-e54c srv-5d0d34e2 balrog-win]
--- FAIL: TestP3153_RelayChildIsNotMirroredTwice (0.00s)
FAIL	github.com/falke-ai-circuit/probe/internal/server	0.006s
```

That is the comment's failure mode verbatim: the agent re-emitted as a top-level
node with a second relayed parent. Restored (`git checkout --`, porcelain empty),
same cell GREEN (`ok … 0.007s`).

Method note, because it nearly cost this cell: an earlier mutation attempt in this
worktree was reverted by something outside my command between the edit and the
test, so that run tested clean code and passed — it is discarded, not evidence.
The recorded run mutates, greps the marker, tests and restores inside one command,
so the observed RED cannot be a green tree.

## R3 — A3's corrections are present, and the evidence is what was measured

Base method, quoted from `P31-153_TOPO_ALIAS_FOLD.md` lines 168-174 — E1:

```
That base run was taken at 751e859 **without** this unit's test file (the test
file and the three source files are all part of the unit, so a base tree means
none of them). The earlier sentence in this artefact claiming the base run kept
the test file and stashed only the sources is deleted: with the test file
present and the sources reverted both P3153 cells go red (A2 mutation,
guard-deleted direction), so that method could only have produced a 14-item
list. The 12-item list above is the no-test-file run and nothing else.
```

Identity, quoted from lines 182-189 — E1:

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

Both corrections hold. The base method is the no-test-file tree; the word "13th"
appears nowhere in the artefact; each name is attached to the run that produced
it; the class is load; the identity is explicitly not a fact. The only occurrence
of "stashed" is inside the retraction sentence that deletes the old claim.

The numbers A3 quotes are mine, re-derived here from my own logs — E2:

```
head_suite2.log: RUN=959  --- FAIL=13  FAIL github.com/…/internal/server 521.954s
base_suite2.log: RUN=957  --- FAIL=12  FAIL github.com/…/internal/server 499.630s
FAIL-name diff: HEAD_ONLY=TestP3182_SeqFaultUnregisteredDropsRecord  BASE_ONLY=(none)  COMMON=12
base log occurrences of LocalRelayPublishesForwarderAlias / MirrorEdgeFoldsOntoTheRelayNode /
  RelayChildIsNotMirroredTwice = 0   (so 957 is the no-test-file tree)
```

The 12-name list printed in A3 is my 12 — set comparison equal, ordered
comparison equal. E2.

The "3/3 in isolation at head and at base" sentence was wider than my parent
runs, so I closed it by measurement rather than by charity: one test per process,
three separate invocations, both trees — E2:

```
HEAD 0327ea0: P3172_ChannelClose 1.61/0.65/1.61s   P3172_Reconnect 0.94/1.60/1.40s
              P3172_DirectFailedAck 0.05/0.08/0.05s
              P3176_MatchingNameStillNegotiates 2.33/1.32/2.18s
              P3184_DowngradeRaceDropsRecord 2.07/1.05/2.29s
BASE 751e859: P3172_ChannelClose 1.45/0.92/0.72s   P3172_Reconnect 1.39/0.96/0.69s
              P3172_DirectFailedAck 0.08/0.08/0.02s
              P3176_MatchingNameStillNegotiates 1.88/1.00/1.04s
P3182_SeqFaultUnregisteredDropsRecord: 3/3 head and 3/3 base — the parent review's
  isolation runs (1.544s / 2.281s), not re-run here.
```

Every roaming instance A3 names does pass 3/3 in isolation at head and at base on
this box. The class claim — load, not topology — still rests on my parent
measurement: the loaded failing run took `--- FAIL: … (15.60s)` against 0.85s in
isolation (~30x) while leaked forwarders re-dialled in the same process. That is
why the sentence is a quiet-box sample and not a guarantee; A3 states it as a
class, which is the correct strength.

## R4 — no collateral

`git show 0327ea0 --stat` — E1:

```
 internal/server/api_v1_phase4.go                  | 13 ++++
 internal/server/p3153_topology_alias_fold_test.go | 95 +++++++++++++++++++++++
 2 files changed, 108 insertions(+)
```

2 files, +108, zero deletions. The api side is one hunk (`@@ -361,9 +361,22 @@`):
8 comment lines plus the 5-line children loop. `relayNodeFor`,
`appendUniqueChildren` and the relay-child edge loop appear nowhere in the diff
(`git show 0327ea0 -- internal/server/api_v1_phase4.go`, added/removed lines
filtered on those symbols → no match), so my C5(c) conclusion — OVH nesting
`server → radxa-e54c → relay/…/balrog-win` unchanged — holds and was not
re-measured. Live OVH stays P31-156's.

Collateral checks I ran — E2:

```
topology family (TestP2103_Topology|TestP2104_…|TestP2309…|TestP3001_|TestP3009_|
 TestP3010_|TestP3019_|TestP3153_LocalRelay|TestP3153_MirrorEdgeFolds|TestP3153_RelayChild)
 30 cells, 0 FAIL, ok github.com/falke-ai-circuit/probe/internal/server 2.714s
go vet ./...  → exit 0
```

The full `internal/server` suite was NOT re-run (unit cap); the 49dcd0e numbers in
R3 are cited from my own logs, not re-derived by a new run.

## Hostile audit (five attacks, none survived)

1. "The cell is green for an adjacent reason — something else already skips the
   mirror." Answered by R2: removing only the children half reds exactly that
   cell, with the duplicate node and the second relayed parent.
2. "The green shape is an artifact of the committed harness." Answered by R1's
   independent probe on the raw session/forwarder path: top-level=0, child=1.
3. "The comment is true only for children attached before the map is built."
   Answered by reading the handler: `Children` is written at `:191`/`:195`, never
   after `:372`.
4. "The guard changes direct-agent rendering." The map gains only ids that already
   exist as children; the direct loop is unchanged for every top-level id, and the
   topology family (30 cells) is green.
5. "A3's corrected sentences were edited into place without the numbers behind
   them." Both logs and the FAIL-name sets were re-derived in R3; the 12 names
   match name for name and order for order, and the base log contains none of the
   unit's topology cells.

Drift check — request: fix items 1/2/3 map one-to-one onto R1/R2/R3; nothing else
was asked. Implementation: the diff is the comment's guard plus its cell; no
behaviour outside `handleV1Topology` moved. Verification: every number in this
artefact comes from a run I made in this unit or from my own parent logs, labelled
as such.

## Carried, non-blocking (no action in this unit)

- N1: `knownNode` is asked twice — `:439` (mirror agent) and `:446` (mirror
  `from`). Children now satisfy the second check too, and `assertEdgesResolve`
  admits child ids (`p3001_topology_identity_test.go:183-185`), so a mirror whose
  `Via` equalled a relay-child id would draw an edge from a child entry instead of
  folding to `server`. No measured shape produces it (link ids are `fwd-<hash>`,
  child ids are agent names) — named, not a fix item.
- N2: in the child shape the survivor is the child entry, so its `active` comes
  from the relay session, not the mirror's `UpstreamLive`. Hidden today: no live
  path creates a mirror record for a relay-session child (`markMirrored` at
  `forward_policy.go:685`, `forward_toggle.go:176`, both forward-own-agent).
- N3: cosmetics — A1/A2/A4 still cite 49dcd0e offsets while describing the head
  guard, and the revision shifted them: `:376` → `:389` (direct-agent skip),
  `:364-367` → `:372-380` (the map build), `:396` → `:409`
  (`knownNode[agentInfo.AgentID] = true`), `:426/:433` → `:439/:446` (mirror
  skip, mirror `from`). Claims right, offsets not re-based.

## Evidence index

| Claim | Class | Where |
|---|---|---|
| `knownNode` indexes children; parenthetical now true | E1 | `api_v1_phase4.go:372-380`, `:425-426`, `:439` |
| children attached before the map (`:191`/`:195` < `:372`) | E1 | read + `grep -n "\.Children"` |
| committed cells 6/6 green; child renders once | E1/E2 | `runs/r2_head_p3153.log`, ok 12.589s |
| reviewer probe shape now single representation | E1 | `TestRV153_RelayChildPlusMirrorStaysOneNode`, ok 0.009s |
| children-half mutation RED on the child assertion | E1/E2 | `rv153r2mut`, 1 file / +1/−5 |
| restored GREEN, worktree clean | E2 | `git checkout --`, porcelain 0, ok 0.007s |
| A3 states base 751e859 without the test file | E1 | artefact lines 168-174 |
| A3 names no specific 13th; class load, identity not fact | E1 | artefact lines 182-189; "13th" absent |
| head 959/13/521.954s, base 957/12/499.630s as quoted | E2 | `runs/head_suite2.log`, `runs/base_suite2.log` |
| base log carries none of the unit's topology cells | E2 | grep count 0 |
| isolation sweep 3/3 at head and base | E2 | runs quoted in R3; P3182 from parent review |
| topology family 30 cells green | E2 | `runs/r2_family.log`, ok 2.714s |
| diff 2 files / +108 (13 + 95), 0 deletions | E1 | `git show 0327ea0 --stat` |
| `relayNodeFor` / `appendUniqueChildren` / edge loop untouched | E1 | filtered diff → no match |
| `go vet ./...` exit 0 | E2 | ran on `rv153r2` |
| live OVH topology | — | not measured; P31-156 |
