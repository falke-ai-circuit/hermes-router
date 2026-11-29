# P30-05 — independent review of P30-01 (topology identity)

owner: reviewer=p30-05-review-topology
unit under review: **P30-01**, topology identity — one node per upstream server, advertised clients hanging off it
reviewed_by: reviewer
verdict: FIX-FIRST
verdict_sha_of_head: badd68f2e879ffa28a585c7fb60ccf7dd3338d57

**Commit:** `badd68f` — this unit made NO commit to the product tree. Every mutation the review
needed was made on copies under `/opt/data/tmp/p3005/` (`m1`-`m13`, `e164`, `c95`, `d41`, `d41p`,
`racechk`, `base`, `live_*`); the product worktree `wt-p3001` was read-only to me and its porcelain is
still 0. I did not patch the artefact of record, the close, or any product file.

**Head moved during the review.** At start `origin == HEAD == badd68f`. Mid-review the child landed
`d41efc1` ("dedupe children across merged sessions") in the worktree — **committed locally, NOT
pushed** (`origin` is still `badd68f`). I reviewed **`badd68f` as briefed**, then measured `d41efc1`
separately (§7). The blocking findings hold at BOTH heads; `d41efc1` closes one of them.

---

## 0. Scope of what I ran vs what I inherited

Everything load-bearing below is MEASURED-BY-ME. The parent's gate numbers are re-derived, not quoted.

| Claim | Status | How |
|---|---|---|
| `go build ./...` exit 0 | MEASURED-BY-ME | pinned toolchain `/opt/data/go/bin/go1.23.12`, clean archive of `badd68f` |
| `go vet ./internal/server/ ./internal/relay/` exit 0 | MEASURED-BY-ME | same |
| `TestP3001` 9/9 PASS | MEASURED-BY-ME | 9 `^func TestP3001` in the tree; 9 `--- PASS`; `ok 0.596s` |
| full `internal/server` 11 FAIL | MEASURED-BY-ME | `340.554s`, 11 FAIL — name set below |
| `internal/relay` ok | MEASURED-BY-ME | `27.934s` ok |
| base `22c0a01` failure set | MEASURED-BY-ME | own clean archive, `340.441s`, 11 FAIL |
| live before/after 3→2 nodes | MEASURED-BY-ME | own binaries, own ports, own rig (§3) |
| `-race` on the focused unit | MEASURED-BY-ME | `ok 1.242s`, 0 DATA RACE |
| `gofmt` clean on the touched files | **CORRECTED — INHERITED DIRT, NOT CLEAN** | see §0.1 |

**§0.1 — my own measurement error, corrected.** My first pass ran `go fmt ./internal/server/
./internal/relay/` on the scratch copy and then reported `gofmt -l` clean on the touched files. It
printed nothing because my own `go fmt` had just reformatted the tree, and the scratch copy I was
measuring had diverged from `badd68f` in **71 files** as a result. Re-measured on a fresh
`git archive badd68f` (`/opt/data/tmp/p3005/verify_clean`), touched files:

```
internal/server/server.go   DIRTY
internal/relay/relay.go     DIRTY
```

Both are **pre-existing**, not this unit's: base `22c0a01` also has **71** unformatted files in these
two packages and flags the same two files. `gofmt -d` on both shows only struct-field alignment and a
missing trailing newline, and contains **zero** lines mentioning `hostID`, `P30`, `Advertised` — the
unit added no formatting debt. So the artefact's "gofmt clean" is imprecise in the same way the parent's
was: the *unit's additions* are formatted, the *files* are not, and the tree was not clean before it.
The parent's gate table says "gofmt on the touched test file | clean", which is the narrower and
correct claim; my §0 row overstated it and is hereby corrected. Graded into F8.

**Parity, settled by name rather than count** (the brief's warning was correct to give — the counts do
move, but not in the way the artefact's parity paragraph implies):

```
base 22c0a01  11 FAIL    head badd68f 11 FAIL
sorted-name diff: IDENTICAL SETS (exit 0)
  TestCredentialExec_Negatives
  TestCredentialExec_RedactsAllSinks
  TestP1904_CredentialsGetBodiesNeverCarryToken
  TestP1904_RotateAgentEndToEnd
  TestP19R26_PostRestartIdempotentRerotate
  TestP19R26_RestartKeepsRotatedToken
  TestP19R26_RotationsPersistIncrementally
  TestP2107_RotationReformsOneNodeOnly
  TestP2108_DeadHopStaysNamed
  TestP2108_TwoHopChain
  TestP818ExecRefusesMismatchedJobClaim
```

Zero P3001 names on either side. **Nothing new is attributable to this unit** — that part of the
artefact holds. Note the artefact's "base 12, this head 11, the delta is `TestP2103` fixed by this
unit" is not reproducible from a clean base: my base run has `TestP2103` **passing** and 11 failures,
i.e. the same set as head. `TestP2107` is present in both my runs. The artefact's parity story is
consistent with a real flake (`P2107` green in suite3 per the close) — but the 12-vs-11 framing
presents a flake as a fix. Cosmetic, not load-bearing, and the parent already flagged the movement.

---

## 1. THE MECHANISM — three named causes

**(a) The discarded proof — VERIFIED, and the discard branch still throws it away.**

I called `relayNodeFor` directly with the state the OLD sort produced (forwarder already canonical,
peer session carrying the same `HostID`):

```
canonical="radxa-e54c" confidence="unknown" mergeInto=-1 children=0
PROOF DISCARDED: mergeProof returned a proof, but relayNodeFor returned mergeInto=-1 for a
same-HostID pair (canonical is forwarder-style, session is not).
```

So the `break` at `topology_identity.go:438-444` is **not** removed — it is **bypassed by the
caller's sort**. The fix works because `api_v1_phase4.go` now orders non-forwarder ids first, so the
peer wins canonicality and the discard branch is unreachable in the handler. That is a real fix, but
it is a fix at the call site, and the resolver invariant reads "a proof is never discarded" while
the code at `:438` still discards one. Anyone who calls `relayNodeFor` with an unsorted list, or
who changes the sort, re-opens the original defect with no test going red.

I proved the ordering does NOT need to be relied on: with the **forwarder registering first**
(opposite of what the sort produces), the merge still lands correctly —

```
nodes=[server radxa-e54c]
  radxa-e54c conf=host-id children=[relay/fwd-server-…/eas1-via-radxa] aliases=[fwd-server-…]
```

That is the reverse-order cell the unit does not have and should: the merge is order-independent at
the handler, and only the resolver-level call is order-sensitive. **Proof is taken on the live path;
the branch that throws one away survives.** Graded F2, not a blocker on its own.

**(b) `HostID` absent on the forwarder link — VERIFIED end to end, and the wiring is untested.**

`ForwardMetadata.HostID` exists (`forward_uplink.go:47-51`), is stamped at construction
(`forward_policy.go:381-383`, `nf.SetHostID(s.ownHostID())` — added in `23be638`), and travels in the
registration (`forward_uplink.go:175`). The in-process cells that hand-inject `HostID` into both
sessions are exactly the shape the artefact says they are (`p3001_topology_identity_test.go:126-129`).

**The wiring line itself is not covered by any cell.** I deleted `nf.SetHostID(s.ownHostID())` on a
copy and the whole `TestP3001` selection stayed **green**: `ok 0.207s`. The only cell that touches
`SetHostID` (`p3001_realproducer_test.go:24-26`) constructs an `UplinkForwarder` literal by hand and
then reads back the field it just set — it never crosses `NewUplinkForwarder`'s caller, so it cannot
see the wiring disappear. A green cell that cannot fail when the producer stops declaring its host is
a decoration, and the artefact cites it as the "real-producer" proof. Graded F3.

**(c) The advertisement dropped at the boundary — PARTLY. The receiver works; the PRODUCER sends
nothing.**

The receiver half is real and it bites: `relay_ws.go:313-317` adopts `meta.Advertised`, and removing
that adoption turns `TestP3001_RegistrationAdvertisementReachesTopology` red (measured). Nil-vs-empty
is distinguished correctly at the session level (`advSeen`) and surfaces as `advertises` absent vs
`advertises: true` + `advertised_children: 0` — that pair is genuinely implemented and its cells pass.

`advertisedChildrenFrame` still has **zero non-test call sites** at both heads (`grep` returns only its
own definition). The artefact says it is "never called" as the pre-fix state and implies the fix
changes that; it does not — the frame function is dead code that the unit left behind, and the same
path was re-implemented as `case "advertised_children"` in `handleRelayControl`. Two producers, one of
them dead, is the drift the file header warns about. Graded F5.

**What the producer actually sends: nothing.** This is the blocking finding. See §2.

---

## 2. BLOCKING — the advertised-clients half is empty for every real client

`internal/relay.advertisedSnapshot()` parses the channel's `FirstFrame` for `agent_id`,
`agent.id`, or a top-level `name`:

```go
var env struct {
    AgentID string `json:"agent_id"`
    Agent   struct{ ID string `json:"id"`; Name string `json:"name"` } `json:"agent"`
    Name    string `json:"name"`
}
```

What an agent actually sends as its first message (`internal/agent/agent.go:592-600`) is a
`protocol.Envelope` whose payload is `protocol.AgentInfo{Name, Version, OS, Arch, Mode,
ProtocolVersion, Capabilities}` — i.e. the name lives at **`.result.name`**, and there is no
`agent_id` and no nested `.agent` object anywhere in it.

Measured on a copy with the real envelope as `FirstFrame`:

```
real client first frame -> advertisedSnapshot = [] (0 entries)
frame={"id":"agent-info","type":"agent_info","result":{"name":"local-only-sensor",…}}
```

And confirmed live — the relay re-registered **with a client already attached and a live channel**
and still advertised nothing:

```
[relay] agent connected on channel 2 from 127.0.0.1
[relay] connected to upstream ws://…:18121/ws (id=radxa-e54c …)
[relay] re-registered 1 channels after reconnect
→ radxa-e54c children=3 distinct=3 advertises=None advertised_children=None
```

Every topology snapshot I took from my own rig shows `advertises=None` — before clients attached,
after clients attached, and after an upstream restart with clients still attached (three separate
runs). The producer's snapshot skips every channel because the id parse fails, so `Advertised` is
always the empty slice; combined with `omitempty` (§F1) it never even reaches the wire.

So **acceptance B is resolver-only in production.** `TestP3001_RegistrationAdvertisementReachesTopology`
passes because it hand-builds `metadata.advertised_children` in exactly the shape the receiver wants.
That is the same defect class the artefact itself names for cause (b): a green cell that injects the
claim its producer was supposed to emit. The artefact's §4B sentence "drives the real `/ws`
registration path with `metadata.advertised_children` exactly as `internal/relay` emits it" is true of
the wire *shape* and false of the *contents* — `internal/relay` emits an empty list.

**Verdict-bearing:** the unit's headline acceptance B ("a local-only client is visible") does not work
for any real client. F1.

---

## 3. The live before/after (re-derived, not quoted)

Own binaries built from clean archives, own ports (`18091-18093`), same topological shape as the
unit's rig (two relay ids on one host, two clients behind the forwarder link, one behind the peer
link):

```
NODES=2 EDGES=4
radxa-e54c  children=3  alias=['fwd-server-7b2fadc8c3ca']
   relay/radxa-e54c/peer-local-01
   relay/fwd-server-7b2fadc8c3ca/eas1-via-radxa
   relay/fwd-server-7b2fadc8c3ca/fresh-rt
DUPLICATES: none    DUPLICATE EDGES: none
```

Acceptance A and C hold live at `badd68f`: one node per machine, alias carried, children attached,
no dangling edge, no duplicate. The artefact's after-state (3 nodes/2 ids → 2 nodes/1 id) reproduces.
That is the unit's core promise and it is real.

---

## 4. THE COMMIT-LOG COLLISION — read as one change, and it is fit to merge

`95d5f9f` (parent, "drop the dead nodeIndex and the duplicate ownServerID") carries, by name-stat:

```
internal/server/p3001_realproducer_test.go      | 73 ++++
internal/server/p3001_registration_adv_test.go  | 153 ++++
internal/server/relay_ws.go                     | 18 ++
3 files changed, 244 insertions(+), 0 deletions(-)
```

**Zero deletions.** The message's entire subject — dropping two dead symbols — is absent from its own
diff. The deletions it claims are in `eaa55c5` (child): `ownServerID` removed from
`topology_identity.go`, `nodeIndex` removed from `api_v1_phase4.go`, 7 deletions.

Read as one logical change the diff is **coherent and complete**: both symbols are gone at `badd68f`
(`grep` for `ownServerID`/`nodeIndex` returns nothing), their removal has no behavioural content, and
`95d5f9f`'s real cargo (the registration adoption in `relay_ws.go` + the two test files) is exactly
what the artefact needs at that point in history. Nothing was lost — the artefact's list of touched
files matches `git diff --stat 22c0a01 badd68f` (11 files, 1319+/64-).

Two costs, both real: (i) `95d5f9f`'s message is false about its own content; (ii) `95d5f9f` claims
"TestP3001 5/5 PASS at this tree" while carrying the two test files that take the count to 9 — a
cleanliness commit asserting a suite state it itself invalidates.

**Fit to merge: yes, by content.** The branch history is not misleading in a way that changes what
merges; both commits are on the same branch, in order, and the combined tree is what was reviewed.
Given the tree is also **unpushed past `badd68f`** (§7) and `d41efc1` is local-only, the branch needs
a push before it can carry anything regardless. A squash is not required for correctness; a reword of
`95d5f9f` is the honest fix if the history is going to be read by anyone, and I would not block a
release on it. Graded F7 (non-blocking, record-level).

---

## 5. THE SELF-ASSERTING ARTEFACT — true now, and it was false when written

Judged on the tree, not the prose:

- 9 `^func TestP3001` in the delivered tree at `badd68f`; 9 `--- PASS` from my own run. §5's cell list
  matches the tree **exactly, by name**, including the two files that arrived via `95d5f9f`.
- The hash the artefacts cite (`b8bb2959b40f`, 296 lines) is the file on disk; I re-derived it.
- The header's `worktree:` field names `wt-p3001b`, which is a detached HEAD at `badd68f` — the
  commits are in `wt-p3001` on the branch. The brief is right; following the header leads to a tree
  with no branch, and today that tree also holds an **uncommitted** `p3001_dupchild_test.go` plus two
  modified product files (§7). That is now a stronger defect than "wrong path": it points a reader at
  uncommitted work and calls it the unit.

So: **the artefact now matches the tree, and its own §5 claim was false when written** — the parent's
close says so plainly and my check confirms the only reason it is true is the push. The correct charge
is not "overstates today" but "asserted evidence it had not yet delivered", which is the P28-35 class
the brief names. Graded F6 (record-level; the artefact needs the worktree line corrected and a sentence
that the 9-cell run post-dates the write).

---

## 6. `token_fp` AS A NON-SIGNAL — right conclusion, wrong reason, and the code does not do what the
## header says

The decision is correct and I could not break it: `mergeProof` never reads `TokenFP`/`TokenFPScope`
at all (`grep`: no reference inside the function), and a per-node-scope claim against an existing
relay does **not** merge:

```
per-node token_fp claim: canonical="" conf="" proven=false
```

So merging cannot happen on the shared fingerprint that would hide four listeners. Good.

But the file header at `topology_identity.go:26-32` says the opposite is implemented:

> "A per-node scope fingerprint IS a node identity, so that case merges — see claimFromSession."

There is no `claimFromSession` in the tree (the function is `claimForSession`), and `claimForSession`
does not populate `TokenFPScope` at all — it sets only `TokenFP`, which `mergeProof` ignores. The
`identityClaim` struct carries both fields as write-only residue. A reader trusting the header believes
per-node fingerprints merge; nothing merges on any fingerprint. The header's *reasoning* (shared fp =
fleet credential, not a node) survives the sort and the forwarder branch intact — the OVH ids all
present `scope=shared` in my live run (`token_fp=4c5dc9b7 scope=shared` for both relays) — but the
sentence describing the per-node case is a claim about code that does not exist. Graded F4.

There IS a sibling hazard the artefact does not discuss and its own numbers point at: `HostID` is
sourced from `os.Hostname()`, so **two listeners on one box merge into one node** — which is the same
over-merge the `token_fp` argument rejects, arrived at by a different key. Measured:

```
p3001AddSession("radxa-relay",      HostID="radxa")
p3001AddSession("radxa-relay-443",  HostID="radxa")
→ nodes=[server radxa-relay]  modes=listen=:8080  aliases=[radxa-relay-443]
```

The OVH reading the artefact cites is four ids over **two distinct ports** on one machine; under this
rule those become one node and the `:443` listener loses its own row. That is the exact failure mode
the `token_fp` paragraph says must not happen, reintroduced through `HostID`, and no cell covers it.

---

## 7. THE CARRIED LIMIT — honest as stated, but it understates the real bound

Stated: the advertisement is read at registration only, so a client attaching after the peer registered
appears on the peer's next registration. My rigs show something worse and it is the blocking finding's
second face:

- The relay DOES re-register on reconnect (`upstreamWatcher` → `connectUpstream`, verified live:
  `re-registered 1 channels after reconnect`), so "next registration" is not never.
- But at that re-registration the advertisement is still empty (§2), so the "next registration" the
  bound promises never carries anything either. The bound is read as a *delay*; in practice there is
  no event that ever delivers the claim.

Bound is honestly scoped as a delay and correctly kept out of this unit — but it cannot be the whole
story while the producer emits nothing. Fix §2 first, then the delay is the real residual.

---

## 8. Findings

| # | Finding | Grade | Evidence |
|---|---|---|---|
| **F1** | `advertisedSnapshot` parses `agent_id`/`agent.id`/top-level `name`; a real client sends `result.name`. Advertised set is empty for every real client, so acceptance B is resolver-only in production. Live: `advertises=None` in 3/3 rig snapshots including one re-registration with clients attached. | **BLOCKING** | E1/E2 |
| **F2** | `RelayMetadata.Advertised` is `json:"advertised_children,omitempty"`, so a relay with zero clients omits the field — "advertises nothing" and "too old to advertise" stay indistinguishable on the wire for the real producer. The `TestP3001_EmptyAdvertisementIsAClaim` cell injects the empty slice past the JSON boundary. | **BLOCKING** | E2 |
| **F3** | The `SetHostID` **wiring** has no covering cell: deleting `nf.SetHostID(s.ownHostID())` leaves `TestP3001` 9/9 green. The "real-producer" cell reads back a field it set on a struct literal. | FIX | E2 |
| **F4** | The sort is load-bearing for the resolver: `relayNodeFor` still discards a proven merge when the canonical id is forwarder-style (`mergeInto=-1` measured). Handler is order-independent (verified both orders), the resolver is not. | FIX | E2 |
| **F5** | The capped claim is unenforced on the only live path: registration adopts `meta.Advertised` with no `maxAdvertisedChildren` check. 5000 advertised children rendered as 5000. The cap exists only on the dead `advertised_children` frame. | FIX | E2 |
| **F6** | File header cites `claimFromSession` (does not exist) and claims a per-node fingerprint merges (nothing merges on any fingerprint). `TokenFPScope`/`advHostID` are write-only residue. | FIX | E2 |
| **F7** | `HostID` from `os.Hostname()` over-merges distinct listeners on one box — measured `radxa-relay` + `radxa-relay-443` → one node, `:443` demoted to alias. Same over-merge the `token_fp` paragraph forbids. | FIX | E2 |
| **F8** | Artefact header names `wt-p3001b` (detached HEAD, now holding uncommitted work). §5's 9-cell run post-dates the write. §1's "base 12 → head 11, P2103 fixed" is not reproducible from clean base (my base = same 11, P2103 green). | FIX | E1/E2 |
| **F9** | `advertisedChildrenFrame` has zero non-test call sites at both heads — dead producer duplicating `case "advertised_children"`. `firstNonEmpty` defined twice (relay + server). | FIX | E2 |
| **F10** | Branch is **not pushed** past `badd68f`: local `d41efc1` only, `origin == badd68f`. The brief's "pushed, origin == HEAD" is no longer true. | FIX | E1 |
| **F11** | Gate hygiene on the touched files: `gofmt -l` flags `internal/server/server.go` and `internal/relay/relay.go` at head — **pre-existing** (base flags the same two, 71 dirty files in these packages at both heads), and the `gofmt -d` output contains no P30-01 line. The unit's additions are formatted; the files are not, and were not at base. Recorded because the parent's gate row can be read as "the files are clean". | RECORD | E2 |

`d41efc1` (unpushed, not in the reviewed head) closes the duplicate-child defect I reproduced at
`badd68f` — one agent rendered twice, one duplicate edge per repeat — and it holds under my own
`TestP3001_MergedSessionsDoNotDuplicateChildren` (3/3 red at `badd68f`, green at `d41efc1`). F1, F2,
F3, F5, F6, F7 all still fail at `d41efc1`. It does not rescue the verdict.

## SHAPE

- `SHAPE parallel internal/server/topology_identity.go:advertisedChildrenFrame` vs
  `internal/server/relay_ws.go:handleRelayControl case "advertised_children"` — two producers for one
  wire type; the first is dead. Delete it or make the receiver its consumer.
- `SHAPE parallel internal/relay/relay.go:firstNonEmpty` vs
  `internal/server/topology_identity.go:firstNonEmpty` — same helper defined in two packages that
  cannot import each other; acceptable, but unnamed in the artefact.
- `SHAPE reuse internal/relay/mux.go:AdvertisedChild` — the server aliases the wire type
  (`type AdvertisedChild = relay.AdvertisedChild`) instead of redefining it. Correct, and the reason
  the wire shape cannot drift. No second definition anywhere.

## Three hostile attacks (all recorded, all addressed)

1. **Force the merge backwards.** Register the forwarder first and ask whether the sort is hiding a
   broken resolver. Result: handler merges correctly both ways (pass); resolver alone still discards
   (F4). The attack changed the grade from "PASS on A" to "PASS on A, fragile underneath".
2. **Delete the wiring, keep the tests.** Remove the one line that makes the live path work. Result:
   9/9 still green (F3/F5 class). This is the attack that proves the suite is measuring the resolver,
   not the producers.
3. **Speak as the real client.** Send the envelope an agent actually sends and ask what gets
   advertised. Result: empty set (F1), then confirmed on live processes with a live channel. This is
   the attack the unit's own cells structurally could not make, because they build the metadata
   themselves.

**Recipient POV.** The recipient is the operator reading `GET /api/v1/topology` in `Network.tsx`. A:
delivered — one node per machine, children on the operator-facing id, alias shown. C: delivered — no
dangling edge, no duplicate. B: **not delivered** — the operator still sees a peer with
`advertises` absent and no local-only clients, which is the exact symptom the unit exists to remove,
and `Network.tsx` does not read any of the new keys anyway (`transformTopology` reads
id/type/name/version/active/via/relayed + children), so the whole P30-01 vocabulary is API-only
until the UI is touched — the artefact calls this "existing consumers unchanged", which is true and
also means the operator sees no change from the new fields.

## Drift check

- Request-drift: the brief's five items are all answered above; no drift found in the unit's reading
  of the ask.
- Implementation-drift: **yes, one** — cause (c) was implemented as two receivers and zero live
  producers, then documented as done. The artefact's own §4B sentence ("exactly as internal/relay
  emits it") is the drift in writing.
- Verification-drift: **yes** — "real-producer" cells that construct the producer's output in the
  test. Both files named `*realproducer*`/`*registration_adv*` still hand-build the claim.

## VERDICT

**FIX-FIRST.** Acceptance A and C are real, reproduced live and in-process, and survive every attack I
made on them. Acceptance B does not work for a real client: the relay's advertised set is empty
because the snapshot parses fields no agent sends (F1), and the empty-vs-absent distinction cannot
cross the wire because of `omitempty` (F2). Those two are blocking. F3-F9 are real but repairable
without redesign.

Minimum fix list, in order:

1. Parse the real envelope in `advertisedSnapshot` — `.result.name` (and read `agent_id` only if some
   producer still sends it), with a cell built from `protocol.AgentInfo`, not from a hand-written map.
2. Drop `omitempty` from `RelayMetadata.Advertised` (or carry an explicit `advertises` bool), so a
   zero-client claim reaches the receiver; re-run `TestP3001_EmptyAdvertisementIsAClaim` through JSON.
3. Add the reverse-order cell at resolver level and either delete the `isForwarderStyleID` discard
   branch or make it unreachable by construction rather than by caller discipline.
4. Apply `maxAdvertisedChildren` on the registration path, not only on the dead frame.
5. Delete `advertisedChildrenFrame` (or wire it), delete `TokenFPScope`/`advHostID`, fix the
   `claimFromSession` sentence, and decide explicitly whether same-host listeners may merge (F7).
6. Correct the artefact: worktree `wt-p3001`, §5 post-dates the write, and the 12-vs-11 parity framing.
7. Push the branch (`d41efc1` is local-only) before anything carries a release.

No release on this branch until F1 and F2 are fixed and re-verified by a run that does not construct
the producer's output.
