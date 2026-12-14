unit: P31-153 review
owner: reviewer
sha: 49dcd0e
suite: head 13 fails / 959 tests / 521.954s | base 751e859 12 fails / 957 tests / 499.630s — sequential, -timeout 20m, same pinned toolchain (go test default 10m timeout truncates this package and is not a suite result)
mutation: guard-present pass | guard-deleted fail
reviewed_by: reviewer
verdict: FIX-FIRST
verdict_sha_of_head: 49dcd0e955bb9cc2261b38eb81c87a6e6aa16863
open: delivered behaviour (alias publish + direct-agent fold) is proven; the shipped comment claims relay-CHILD coverage the code does not implement (probe: agent twice, two relayed parents), and the suite narrative does not reproduce as written (the named 13th never failed; the base method claimed cannot yield a 12-item list). Live OVH unmeasured (P31-156).

# P31-153 review — local relay hop publishes the forwarder id as an alias

Reviewed at `49dcd0e955bb9cc2261b38eb81c87a6e6aa16863` (= origin/main; local
checkout still sits at `8028699`, the worktree is detached at the push sha).
Independent worktrees only: `rv153` (head), `rv153base` (751e859), `rv153mut`
(mutation + probes). Nothing edited, committed or pushed in the reviewed repo.

Toolchain for every run below:
`GOROOT=/opt/data/sdk/go1.23.12 PATH=/opt/data/sdk/go1.23.12/bin:$PATH GOPATH=/opt/data/gopath GOFLAGS=-mod=vendor`.

## C1 SCOPE — PASS

`git show 49dcd0e --stat` is exactly the claimed 4 files / +296/-11:

```
 internal/server/api_v1_phase4.go                  |  88 ++++++++++--
 internal/server/forward_uplink.go                 |   8 ++
 internal/server/p3153_topology_alias_fold_test.go | 166 ++++++++++++++++++++++
 internal/server/uplink_self.go                    |  45 ++++++
 4 files changed, 296 insertions(+), 11 deletions(-)
```

No path outside `internal/server`. The test file asserts the measured shapes,
not something weaker: `p3153ForwardingLocalRelay` builds one local hop
(`relay = "srv-5d0d34e2"`, `fwd = "fwd-srv-073dd2f8"`, `agent = "balrog-win"`),
cell 1 asserts the relay node publishes `fwd-…` as an alias, cell 2 asserts the
mirrored agent appears once, has exactly one parent edge, that parent is
`relayID`, and calls `assertEdgesResolve` (no edge names an id absent from
`nodes`). E1 (read the diff) + E2 (ran both cells).

## C2 MUTATION PAIR — PASS (both directions)

`rv153mut` at 49dcd0e, test kept, only the three source files reverted
(`git checkout 8028699 -- internal/server/api_v1_phase4.go
internal/server/uplink_self.go internal/server/forward_uplink.go`):

```
--- FAIL: TestP3153_MirrorEdgeFoldsOntoTheRelayNode (0.00s)
    A2 FAILED: mirror edge parent = "fwd-srv-073dd2f8", want the relay node "srv-5d0d34e2" (the id "fwd-srv-073dd2f8" must fold onto the hop that owns it)
```

with the reverted graph carrying the pre-fix shape (`aliases=<nil>` on the relay
node, `fwd-srv-073dd2f8->balrog-win` as a relayed edge, `balrog-win` twice).
Source applied: both cells PASS. The guard bites on exactly the assertion the
coder quotes; nothing was weakened to reach green. E1/E2.

## C3 THE LOAD-BEARING EXCUSE — 12 pre-existing CONFIRMED, the 13th attribution FALSIFIED

Sequential runs, head first, base second, identical environment, `-timeout 20m`:

```
head: 13 fails / 959 === RUN / FAIL github.com/falke-ai-circuit/probe/internal/server 521.954s
base: 12 fails / 957 === RUN / FAIL github.com/falke-ai-circuit/probe/internal/server 499.630s
```

Set comparison, by name:

```
common (12): TestBuildMatrixMissingTargetFailsLoud, TestCredentialExec_Negatives,
  TestCredentialExec_RedactsAllSinks, TestP1904_CredentialsGetBodiesNeverCarryToken,
  TestP1904_RotateAgentEndToEnd, TestP19R26_PostRestartIdempotentRerotate,
  TestP19R26_RestartKeepsRotatedToken, TestP19R26_RotationsPersistIncrementally,
  TestP2107_RotationReformsOneNodeOnly, TestP2108_DeadHopStaysNamed, TestP2108_TwoHopChain,
  TestP818ExecRefusesMismatchedJobClaim
head-only (1): TestP3182_SeqFaultUnregisteredDropsRecord
base-only (0):
```

The 12 common cells are the coder's 12, name for name — the pre-existing set
holds. The single head-only cell is a load artifact, shown two ways:

- isolation, 3 runs, at HEAD: `PASS` ×3, `0.45s / 0.58s / 0.51s`, `ok 1.544s`;
  at BASE: `PASS` ×3, `1.05s / 0.72s / 0.50s`, `ok 2.281s`.
- in the loaded suite it burned `--- FAIL: TestP3182_SeqFaultUnregisteredDropsRecord (15.60s)`
  — 30x its isolation cost — while leaked forwarders re-dialled in the same
  process (`[forward] uplink re-dial attempt 586 in 120ms`, `877 …`, `880 …`).

Two corrections to the artefact's own account, both decisive for the honesty cell:

1. The named 13th (`TestP3184_DowngradeRaceDropsRecord`) did not fail in my head
   run at all. Across three full runs the head-only cell roamed: P3184 (coder),
   P3172 + P3176_MatchingName (my first, contaminated parallel run), P3182 (my
   clean sequential run). "The 13th is P3184" is a property of one run, not of
   the tree. The classification (load) is right; the identity is not a fact.
2. A3 says the base run kept the test file and stashed only the three source
   files, yet reports 12 failures containing no `TestP3153_*` cell. That is
   arithmetically impossible: with the test file present and the sources
   reverted, the two P3153 cells are red (C2 above), so the base list would be
   14. My base run at 751e859 (no test file) produced exactly the 12. The
   artefact describes one method and reports the other's numbers.

Environment artifact confirmed for the largest of the 12: `builder.go:144` pins
`goBinPath: "/opt/data/go/bin/go1.23.12"`, and `ls -l /opt/data/go/bin/go1.23.12`
→ `No such file or directory`; the real SDK is `/opt/data/sdk/go1.23.12`. That
failure is structural and unrelated to this diff (builder.go is not in the stat).

## C4 THE 13TH — load-induced, not reproduced

```
--- PASS: TestP3184_DowngradeRaceDropsRecord (1.65s)
--- PASS: TestP3184_DowngradeRaceDropsRecord (1.33s)
--- PASS: TestP3184_DowngradeRaceDropsRecord (0.65s)
PASS
ok  github.com/falke-ai-circuit/probe/internal/server 3.633s
```

3/3 in isolation at head, with the same log line the coder's loaded failure
broke (`recordGone=true | honest fresh-socket peer: keys=true code="" registered=true`).
Load-only. E1.

## C5 INVARIANTS — (a) holds on measured shapes, (b) holds at head and is violated at base, (c) untouched by this diff

(a) No two nodes carry the same alias id. Probe `TestRV153_MergeCarriesForwarderAlias`
/ `TestRV153_MergedShapeTopology` (reviewer-local, `rv153mut`, uncommitted):

```
readings=1
  up="ws://127.0.0.1:7701/ws" state=down to="srv-5d0d34e2" aliases=[fwd-srv-073dd2f8]
node id=srv-5d0d34e2 aliases=[fwd-srv-073dd2f8] type=relay
```

One node answers to `fwd-…`, no alias collides with another node's canonical id,
and the two readings for one upstream URL really do collapse to one. Held
empirically, not structurally: `api_v1_phase4.go:240-246` matches `u.To` against
canonical ids only (a `u.To` that is already another node's alias would append a
second node answering to that id), and `:257-262` appends aliases without
checking they are not already some node's id. Neither path is exercised by any
measured shape; both are unguarded.

(b) Every edge endpoint names a node that exists. At head `assertEdgesResolve`
passes on both P3153 cells and on the reviewer probe; the same probe at BASE
prints `edge from "fwd-srv-073dd2f8" names a node that is not in the graph
([server radxa-e54c srv-5d0d34e2 balrog-win])` — the dangling parent this unit
exists to stop, reproduced at base and gone at head.

(c) OVH nesting (server -> radxa-e54c -> relay/.../balrog-win) is unchanged: the
merge this diff touches is `selfUplinks` (this server's own dialled links), and
the alias publish appends to `Aliases` on the uplink node without touching
`relayNodeFor` / `appendUniqueChildren` / the relay-child edge loop. Probe at
head keeps `radxa-e54c children=[…balrog-win…]` with `edge radxa-e54c->balrog-win
type=relayed` intact. Live OVH is NOT measured here — P31-156 owns it.

## C6 HONESTY — FAIL (this is the failing cell)

The shipped comment in the new code, `api_v1_phase4.go:412-417`, states the rule
as: "An agent that is ALREADY on the graph (a direct registration, or a child of
a relay node) is visible with its true parent." The implementation checks
`knownNode[m.AgentID]`, where `knownNode` is built only from TOP-LEVEL node ids
(`:364-367`, `:396`). A child of a relay node lives in `nodes[i].Children` and is
in no such map, so the parenthetical is not implemented. Probe
(`rv153mut/internal/server/rv153b_probe_test.go`, reviewer-local, uncommitted),
relay session `radxa-e54c` carrying child `balrog-win` + a mirror record for the
same agent:

```
node id=radxa-e54c … children=[map[… id:balrog-win … via:radxa-e54c]]
node id=srv-5d0d34e2 aliases=[fwd-srv-073dd2f8] type=relay children=<nil>
node id=balrog-win aliases=<nil> type=agent children=<nil>
edge radxa-e54c->balrog-win type=relayed
edge srv-5d0d34e2->balrog-win type=relayed
balrog-win: top-level nodes=1 child entries=1
one agent is represented 2 times (top-level=1 child=1), want 1
```

So in the child shape the agent is still rendered twice, now with two relayed
parent edges (base had the same duplicate with one dangling parent). I found no
live path that creates a mirror record for a relay-session child
(`markMirrored` has two call sites, both on the forward-own-agent paths,
`forward_policy.go:685` and `forward_toggle.go:176`), so this is a latent gap
rather than a demonstrated production duplicate — but the comment asserts it as
delivered behaviour, the artefact repeats it ("a mirror whose agent is already on
the graph is skipped (:426)"), and a future change that mirrors a relay child
silently restores the defect the unit was opened to remove. The claim, not the
test, is what fails here.

The rest of the artefact's open line is honest: "live topology not re-measured"
is true and correctly assigned to P31-156; "12 pre-existing" is confirmed above;
the P3184 sentence is load classification and is right in kind, wrong in identity.

## Fix list (FIX-FIRST)

1. `api_v1_phase4.go:412-417` — either implement the parenthetical (build
   `knownNode` from top-level ids AND `nodes[i].Children[*].ID`) or delete
   "or a child of a relay node" from the rule. A shipped comment may not claim a
   guard the code does not have.
2. Artefact A3 — restate the base evidence as actually run: base tree 751e859
   without the new test file, 12 failures, name for name; drop the claim that the
   base run kept the test file, or produce that run and its 14-item list.
3. Artefact A3 line 4 — stop naming `TestP3184_DowngradeRaceDropsRecord` as "the
   13th". The head-only cell is load-dependent and roams between runs (P3184,
   P3172/P3176, P3182 observed); state the class, and that each instance passes
   3/3 in isolation at head and base.

Re-verify after 1-3: no code behaviour changes are required by this verdict
beyond the comment (or the optional children guard), so the mutation pair and the
two P3153 cells are the re-gate.

## Evidence index

| Claim | Class | Where |
|---|---|---|
| stat 4 files / +296/-11, no path outside internal/server | E1 | `git show 49dcd0e --stat` |
| guard-present pass / guard-deleted fail on the quoted assertion | E1/E2 | `rv153mut`, reverted + applied runs |
| head 13 / base 12, 12 common name for name | E1 | `runs/head_suite2.log`, `runs/base_suite2.log` |
| head-only P3182 load artifact | E2 | isolation ×3 head 1.544s, ×3 base 2.281s |
| P3184 load-only | E2 | isolation ×3 head 3.633s |
| missing toolchain path is environmental | E1 | `builder.go:144` + `ls /opt/data/go/bin/go1.23.12` |
| alias uniqueness + fold on the merged shape | E2 | `TestRV153_*` probes (uncommitted) |
| dangling `fwd-…` at base, resolved at head | E2 | probe at 751e859 vs 49dcd0e |
| relay-child + mirror duplicate | E1 | `rv153b_probe_test.go` at head |
| live OVH topology | — | not measured; P31-156 |
