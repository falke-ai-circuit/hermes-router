# P31-11A — MULTI-HOP REVOCATION PROPAGATION: origin, loop suppression, and why removal is the hard half

Unit: P31-11A · DESIGN ONLY, no code, no commits · branch `p30-01/topology-identity`
Worktree: `/opt/data/tmp/probe123/wt-p3001` (read-only for this unit)

    reviewed_by        : pending-parent-review
    verdict            : DESIGN COMPLETE — adds may go multi-hop; PROPAGATED REMOVAL IS BLOCKED on precondition U0
    verdict_sha_of_head: 60ff8681e9dc615fed0c6055098c8560727bc8b3

---

## 0. The ground I am designing from, and what I re-checked

The brief named HEAD `360a079`. The worktree is at `60ff8681e9dc615fed0c6055098c8560727bc8b3`, one
commit further, and `360a079` **is** an ancestor:

    $ git merge-base --is-ancestor 360a079 HEAD   →  YES-ancestor
    $ git diff --stat 360a079..HEAD
      internal/server/p2314_e2e_test.go | 141 +++++++++++++++++++--
      1 file changed, 134 insertions(+), 7 deletions(-)

The only delta is a test file. **No source file this design touches changed between the brief's HEAD
and mine**, so every line citation below was read at `60ff868` and none of them shifted.

The brief's four measured facts were given as parent-verified. I re-read all four rather than
inheriting them, and I re-derived two numbers the brief did not state. What I re-checked, and what
came back:

| # | Given | Re-checked at `60ff868` | Verdict |
|---|---|---|---|
| 1 | One hop by design, `revoke_propagation.go:54` | `sed -n '54,58p'` — the LOOPS paragraph is at `:54-58`, verbatim, ending "a loop here would be a write storm on a security-critical file" | **confirmed, line-exact** |
| 2 | No ack, no retry, sync at link establishment only | `sendDenyListSync` at `:315`, sole call site `relay_ws.go:497`, immediately after `sendPeerHello` (`:483`). Uplink twin `sendDenyListUpstream` (`forward_uplink.go:261`), called `:444` inside `connect()`. No ack frame, no timer, no `retry` anywhere in either path | **confirmed** |
| 3 | No un-revocation anywhere | `grep -rn "unrevoke\|Unrevoke\|readmit"` over `internal/` non-test: **0 handlers** (3 hits, all test names/comments). Routes at `api_v1.go:442-443` are the only two. `DELETE /api/v1/agents/{id}` exists (`api_v1.go:334`) but `handleV1DeleteAgent` (`:641-700`) never touches the deny set | **confirmed, and the DELETE decoy is real** |
| 4 | Cross-namespace write path, `:61-70` | `:61-70` verbatim, plus the sibling fact: `relayAllowlistPolicy` returns `RelayAllowlistAllowAll` when no allowlist is installed (`relay_identity.go:575-577`), and `RelayAllowlistAllowAll = "allow-all"` (`:67`) | **confirmed — and §4 shows the pair is worse than it reads** |

Two numbers I re-derived because the design depends on them and the brief did not carry them:

- **`revocationsInForce` is `len(List()) > 0`** (`revoke_enforcement.go:408-416`). This single line is
  what makes un-revocation dangerous, and it is the hinge of §7.
- **The deny-list document has no provenance column**: `revokedAgentsDoc{Version, UpdatedAt, Revoked
  []string}` with `revokedAgentsDocVersion = 1` (`revoke_persist.go:48-59`). Entries are bare strings.
  A version bump is not cosmetic: `:136-139` marks the set **compromised** when `doc.Version >
  revokedAgentsDocVersion`, and a compromised set answers `IsRevoked → true` for every id and makes
  `Start/StartTLS` refuse to listen. Version discipline here is a one-way door, and §2 prices it.

---

## 1. THE DECISION, UP FRONT

A coder should be able to read this section and know what to build, then read the rest only to
understand why.

**D1 — Origin is durable, per entry.** The deny set gains `(origin, seq, asserted_by)` per name.
Not a frame-only field. Cost: schema v2, and the v1↔v2 asymmetry is a one-way door (a v2 document on
a v1 build reads as *compromised*, which is the correct fail-closed direction but forbids downgrade).

**D2 — Loop suppression is CHANGE-TRIGGERED FORWARDING, not a counter.** A node re-originates a
received revocation **only if applying it changed its own deny set**. Because the set is add-only and
`applyPeerRevocation` already returns `false` for an id already in force (`:449-453`), each
`(node, name)` pair can transition absent→present exactly once, so each node forwards each name at
most once. The storm is not named away, it is structurally impossible: message count is bounded by
`|N|·|E|` per revocation and the process quiesces. No epoch, no seen-set, no hop budget needed for
adds. This is the whole answer to acceptance 2 and it is deliberately the simplest thing that works.

**D3 — Per-origin monotonic `seq` is required, but ONLY as the removal tie-break.** Additions do not
need ordering (they commute). Removals do, because a stale peer holding the add would otherwise
re-add what was just removed, and that flaps forever. So `seq` earns its place in the schema for the
removal rule, not for loop suppression.

**D4 — Multi-hop propagation of ADDS: acceptable, with the blast radius stated.** Propagation of
REMOVALS: **not acceptable at any hop count until U0 lands.** §4 argues this split from the failure
directions: a forged add denies more (fail-closed), a forged removal denies less (fail-open), and no
capability that exists today gives a peer the ability to un-deny anything.

**D5 — No ack. Partial apply is safe because full-state push is re-stated at every link
establishment and the set is monotone.** §5 proves the partial-apply case specifically, because that
is the property the current design gets for free.

**D6 — Convergence is bounded in EVENTS, not in wall-clock.** ≤ diameter hops, each at that link's
next establishment. Nothing re-dials a dead link on a timer today, so the wall-clock bound does not
exist as shipped. §6 states this as a bound rather than hiding "eventually" behind it.

**D7 — The F3 question's location does not move.** `denyDecision` (`revoke_enforcement.go:113`) and
`revocationsInForce` (`:408`) keep their call sites, their order, and their fail-closed branches.
Only the *membership* of `s.revokedAgents` changes. §8 gives the coder a mechanically checkable form.

---

## 2. ACCEPTANCE 1 — ORIGIN ID

### The decision

Per entry, durable, in the document:

```go
// revoked_agents.json, version 2
{
  "version": 2,
  "updated_at": "...",
  "revoked": [
    {"agent_id": "offender", "origin": "server-a", "seq": 41,
     "asserted_by": "relay-b", "at": "2026-12-03T02:10:00Z"}
  ],
  "tombstones": [
    {"agent_id": "readmitted", "origin": "server-a", "seq": 42, "at": "..."}
  ]
}
```

Three fields, three distinct jobs, and they must not be collapsed:

- **`origin`** — the server that *decided*. This is the identity that owns the entry: it is the only
  party allowed to remove it, and its `seq` orders its own decisions.
- **`seq`** — monotonic per `origin`, incremented on every local write by that origin. The ordering
  key for removal (§6). Allocated at `handleV1RevokeAgent` after the local write succeeds.
- **`asserted_by`** — the *link principal* that delivered the frame, taken from the session, **never
  from the frame body**. This is the field that makes a forgery *visible* rather than invisible. It
  is not authority; it is evidence. §4 is where it becomes authority.

### Why durable rather than frame-only

The frame-only alternative is superficially attractive because it costs nothing on disk. It fails on
a concrete, reproducible sequence — **origin laundering**:

1. A revokes `x`. Frame `{agent_id:x, origin:A}` reaches B. B applies.
2. **B restarts mid-propagation.** Frame-only means B's disk holds `["x"]` — the provenance died.
   Under the current `revokedAgentsDoc` (`revoke_persist.go:56`), a restart is exactly the mutation
   that erases non-list columns, and P30-04 made the list durable precisely so restarts would not
   erase state.
3. B re-establishes to C and sends `revocation_sync` of its **full list**. With no stored origin, B
   stamps the frame with `Origin: s.ownServerID()` (`:327` assignment, `:341` field) — B claims
   authorship of A's decision.
4. C now holds `x` with `origin=B`.
5. An operator on B readmits `x` (B is a legitimate deployment; the operator has every right). C
   accepts the removal, because B *is* the origin of the entry C holds. **A still denies `x`.**
6. A and C now permanently disagree, and the disagreement is invisible: both have plausible
   provenance for `x`, and neither is lying about what it stored.

Step 6 is the failure that decides it. Frame-only origin is not merely lossy — it **manufactures
false attribution**, and the false attribution is durable. A security control that can rewrite who
authorised it, across a restart, while every log line reads correctly, is worse than no provenance.

Durability also costs the restart case nothing: a peer that restarts mid-propagation reloads the
full provenance map from disk and re-states it completely. That is the property the "the deny list
IS the queue" design already rests on (§5), extended to the provenance rather than to the names
alone.

### The costs, stated plainly

| Cost | Detail |
|---|---|
| Schema v2, one-way | `revokedAgentsDocVersion 1 → 2` (`revoke_persist.go:48`). A v2 document read by a v1 build hits `doc.Version > revokedAgentsDocVersion` (`:136`) → `compromiseLocked` → every registration refused, `Start` refuses to listen. **Downgrade after first write is not possible without an operator hand-edit.** That is the correct direction (a v1 reader cannot honestly interpret v2 provenance) and it must be in the release note, not discovered in a rollback. |
| v1 → v2 migration | A v1 document must load: bare strings become `{agent_id, origin: <unknown>, seq: 0}`. `origin: <unknown>` must be a **sentinel that can never equal a real server id and can never be removed** — see §6. Silently adopting the local id as origin would be the laundering bug performed by the loader. |
| Every write is a full rewrite | `revokeLocked` (`revoke_persist.go:169`) rebuilds the entire candidate slice and `writeFileAtomic`s it. Per-entry provenance makes each entry ~5× larger. At the fleet's scale (tens of names) this is irrelevant; it must be re-priced if the list ever reaches the 256-entry chunk boundary (`:98`) as a *normal* state rather than an outlier. |
| One more field to get wrong | `asserted_by` must be plumbed from the session into `applyPeerRevocation`, which today takes only `(name, origin)` (`:428`). That signature change is the entire mechanical content of unit U0. |

### What I explicitly did NOT choose

A **per-peer** origin (origin = the link the frame arrived on). It is cheaper — the value is already
on the session as `relayID`/`tokenFP`. It is wrong: the link that delivered a fact is not the server
that decided it, and after two hops they differ. Collapsing them reproduces the same laundering
failure with extra steps, and it makes the removal rule unsatisfiable, because the party that may
remove would be whichever peer happens to be adjacent.

---

## 3. ACCEPTANCE 2 — EPOCH / LOOP SUPPRESSION

The requirement is exact: demonstrate the write storm is prevented, not merely named. So I take the
four candidates the brief names, state each one's failure mode, and then give the terminating
argument for the one I pick.

### The four candidates and how each one fails

**(a) Per-origin epoch** (a counter of "how many decisions this origin has made"; accept a frame
whose epoch exceeds the stored one). Failure mode: it is a *staleness* rule, not a *loop* rule. It
does nothing about the cycle, because a frame that is re-circulated still carries an epoch that is
new-for-this-node the first time it arrives. It only prevents re-applying an **older** frame. Against
a cycle it is inert — every arrival is newer than what that node held — and it does not stop
forwarding. Also: it needs its own durable counter, and a lost counter after restart silently
*resets* the epoch, which re-opens every stale frame ever sent. **Fails as a loop rule.**

**(b) Monotonic sequence** (per `(origin, name)` last-seq, drop older). Failure mode: same class as
(a) — it is ordering, not termination. It dedupes, it does not bound forwarding. Worse, per-`(origin,
name)` storage grows without bound as origins churn, and a **gap-free** sequence is impossible under
concurrent local writes without a lock on the whole document, which serialises every revocation
behind a full-file `writeFileAtomic` already (`revoke_persist.go:169-200`). It is *necessary* — I
keep it for removal (§6) — but it is **not sufficient and not the loop rule.**

**(c) Hop count / TTL** (carry `hops`, drop past `MaxForwardHops`). Failure mode: it *bounds* the
storm instead of preventing it, and bounds it too high to be safe on a security-critical file. A
cycle of length `L` with fan-out `d` and TTL `T` writes `O(L·d^T)` times before the TTL saves you.
`MaxForwardHops = 8` already exists in this tree (`forward_policy.go:58`) — reusing it would license
up to `d^8` writes on a file whose every write is an fsync'd full rewrite. Second failure: it
**under-reaches**. If the real diameter exceeds the TTL, nodes silently never converge, and the
symptom is an agent that is revoked on one side of the fleet and not the other — a security surprise
with no error attached. **Fails as a storm rule and as a reachability rule.**

**(d) Seen-set** (remember applied frame ids). Failure mode: three of them. Unbounded growth per
node, so it needs eviction — and every eviction re-opens a frame that may still be in flight. A
bounded probabilistic variant (bloom) produces **false positives, which drop a legitimate
revocation** — a fail-open error in a security control, the one direction that must never be
traded away. And the set is per-node, so a restarted node forgets it and re-forwards its whole list —
which is only harmless if forwarding is already safe, i.e. if you did not need the seen-set. **Fails
on correctness (false positives) and on restart.**

### The rule I pick, and why it terminates

**Change-triggered forwarding (CTR).** State it as three lines:

1. On receipt, `applyPeerRevocation` is the only write path. It writes **only if the name is not
   already in force** — this guard exists at `:449-453` and returns `false` when it is.
2. The frame is re-originated to every other link **only if `applyPeerRevocation` returned `true`.**
3. No other condition causes a forward. Not link establishment, not a timer, not a counter.

`sendDenyListSync` already has the corresponding hygiene and needs no change: an empty list sends
nothing at all (`:312-324`), so a converged node is silent.

**Termination argument.** Let `D_i` be node `i`'s deny set and `F` the set of `(name, origin, seq)`
facts. Under add-only operation `D_i` is monotone: facts are added, never removed — that is the
existing behaviour, since the only mutator is `Revoke` and there is no removal path (fact 3).

- *Lemma 1 (at most one transition).* For a fixed `(i, name)`, the transition "absent → present"
  happens at most once. Proof: `D_i` only grows, and the write is guarded by `IsAgentRevoked(name)`
  (`:449`), so the second attempt on the same name cannot write.
- *Lemma 2 (at most one forward per node per name).* Forwarding fires only on that transition
  (rule 2). By Lemma 1 there is at most one such transition per `(i, name)`. Therefore node `i`
  forwards name `n` at most once, ever.
- *Lemma 3 (finite total work).* Total forward events for one revocation ≤
  `Σ_{i∈N} outdeg(i) = |E|·2` (each edge counted from each end), and total applies ≤ `|N|`. Both
  finite and independent of time.
- *Theorem (quiescence).* After every reachable node has transitioned each name (or failed to), no
  further forward is emitted, because Lemma 2 has exhausted the forward budget for every
  `(node, name)`. The system is silent. **A write storm is not merely unlikely; there is a finite
  upper bound on writes and the process provably stops emitting.**

**Contrast, to show the bound is the rule and not luck.** Remove rule 2 and keep rule 1 only — the
"forward everything you receive" scheme the source's `:54-58` comment warns about. In a cycle
`A→B→C→A`, A revokes `n`: B receives (no-op write, but forwards), C receives (no-op, forwards), A
receives and forwards, and nothing ever decrements a budget because **the no-op write leaves the set
unchanged, so the set cannot act as a terminator.** Messages grow by a factor of `(L-1)` per round:
`L(L-1)^t`. That is the write storm, exactly as the comment describes it, and CTR removes it at its
root: the write result *is* the terminator. The set stops the recursion precisely because the write
did not happen.

### Two cases CTR does not cover, named

- **Already-present-for-an-unrelated-reason.** If B already denies `n` because of a *local* decision,
  A's frame causes no transition and B does not forward it. Convergence still holds because B's own
  local decision was already propagated to B's peers. But **B's provenance for `n` stays B's, not
  A's.** For adds this is invisible (denied either way). For removals it is load-bearing: only the
  origin may remove, so A's decision would be unremovable via B. This is the second independent
  reason removal needs its own rule, and §6 handles it by keeping per-origin entries as a *set of
  claims* rather than collapsing them into one row per name. **This is the sharpest constraint in the
  design and the reason `revoked` must not be keyed by `agent_id` alone.**
- **Simultaneous establishment in a full mesh.** All `N` nodes come up and each syncs full state to
  every peer: `N(N-1)` messages, after which the first apply at each node causes at most one forward
  wave which finds nothing to change and dies. Bounded and self-extinguishing — the same Lemma 2.

---

## 4. ACCEPTANCE 3 — THE CROSS-NAMESPACE WRITE PATH

### What the two measured facts mean when read together

Fact 4 says a peer that completes registration can deny any bare name on this server, including a
name belonging to an agent that lives elsewhere, because the deny list is a flat bare-name set with
no namespace column. P31-27 says production reports `allowlist_policy="allow-all"`.

The pair means something stronger than either alone, and it is not "there is a trust assumption":

> **In production, at the measured configuration, the only barrier between an arbitrary reachable
> peer and an arbitrary name in this server's deny list is possession of the shared fleet token.**
> The allowlist — the one mechanism in the tree that could have constrained *which* peer may do
> this — is measured absent, not merely permissive: `relayAllowlistPolicy` returns
> `RelayAllowlistAllowAll` when `s.relayAllowlist == nil` (`relay_identity.go:575-577`), which is the
> "flag omitted" state (`:21`). There is no per-peer authorisation of *which names* a peer may
> revoke at any layer: `bindRelayIdentity` (`:202`) records a **fingerprint of the fleet token**, and
> when the presented value equals `s.token` it is stored with `scope="shared"` and
> `scope=CredentialScopeShared`, `verified=false` (`:224-225`). So the credential does not distinguish peers at all.

The consequence that matters for a *multi-hop* design is this: **`origin` cannot be authenticated
today.** Every peer presents the same secret, so a receiver has no way to tell "server-A decided
this" from "some admitted peer typed server-A". The `origin` field in the frame is a
**self-declared string**, and so is `asserted_by`'s usefulness — the link principal is a `relayID`
the peer chose and registered under.

### Does my scheme make it better or worse?

**Worse, and in a way that is not merely "a wider radius".** One hop, the blast radius of a forged
revocation is the set of nodes directly linked to the forger. Multi-hop, it is the **transitive
closure of the peer graph** — nodes that never had a link to the attacker and cannot see it. That
alone could be argued as "the same class, larger extent". Two properties make it a different class:

1. **A forged `origin` defeats the loop rule itself.** With CTR, forwarding is driven by set
   transitions, and an attacker who can invent origins can also invent a *fresh* origin for a name
   that is already denied locally — a second `(name, origin)` fact is a second transition under the
   per-origin keying of §3, which re-forwards on every hop. Origin forgery is not just a data-integrity
   problem here; it is a **lever on the loop-suppression rule**, because I made provenance part of
   the transition predicate.
2. **Removal converts it into a fail-open primitive.** Once a removal rule exists, a forged origin
   does not merely add denials — it can *erase* a genuine revocation fleet-wide. No capability that
   exists today lets a peer un-deny anything; §3 fact 3 is explicit that there is no removal path.
   Multi-hop removal would be the first fleet-wide un-deny primitive, and it would be reachable with
   one shared token.

### The ruling

**Harden the write path first. U0 is a precondition this unit depends on, and propagated removal is
blocked on it.**

The precondition, stated concretely enough to be a unit (it is U0 in §9):

> A receiving server must derive the peer's authority from the **credential the link was admitted
> under**, not from any string in the frame. Concretely: `session.tokenFP` (set at
> `relay_ws.go:417` from `ident.TokenFP`) plus the `RelayIdentity` record (`relay_identity.go:91-106`,
> which already carries `TokenFPScope` and `TokenFPVerified`) must decide whether a frame may
> *narrow* the set. While `TokenFPScope == "shared"` / `TokenFPVerified == false` — the production
> state — **no peer may narrow**. Adds may still propagate, because an add is deny-widening.

### Is forgeable cross-namespace propagation acceptable AT ALL?

Answer with a split, because the two directions genuinely differ:

- **Forgeable ADDS across namespaces: acceptable, and already the shipped state.** One hop is
  deployed and P31-11 §5 argued it as "not a new capability class, a new blast radius". I do not
  overturn that argument for adds, because a forged add only ever denies more, and the failure it
  produces (an agent wrongly refused) is loud, recoverable, and in the safe direction. What I will
  not do is let that argument stretch to cover removals by association — which is exactly the
  temptation a naive "make it multi-hop" unit walks into, because the sync frame carries the whole
  list and it is natural to assume the list's *absence* of an entry means something. It does not,
  and must never be made to (see §6, and the tombstone rule).
- **Forgeable REMOVALS across namespaces: not acceptable at any hop count, including one.** This is
  not a blast-radius question. A removal is a *narrowing of a security control* on the unsupported
  word of a party the server cannot distinguish from any other peer. That is not a trade-off with a
  cost I can live with; it is the control not working.

So the deliverable is: **adds may go multi-hop now; removals stay local-only until U0 lands.** That is
the version of this design that does not quietly assume the write path is sound. If the conductor
prefers to hold all of P31-11A until per-principal credentials land (P31-08 / P31-25B family), that
is a defensible choice and this design's U1–U4 are unaffected by the wait, because add-side
multi-hop is independent of U0 (see the sequencing in §9).

---

## 5. ACCEPTANCE 4 — ACK / RETRY

### No. Multi-hop does not need an ack.

The reason is not economy, it is that an ack would **replace a self-healing property with a
failure-prone one**. Today's convergence comes from one idea, stated in the source (`:44-50`): the
deny list **is** the queue — a full-state statement, not a delta replay. The moment a sender must
wait for an ack to consider a fact delivered, the sender holds *delivery state*, and delivery state
is a second source of truth that can drift from the list. That is the outbox the current design
deliberately does not have, reintroduced with an extra round trip.

### Why full-state push is still sufficient when the sender is a PEER, not the origin

This is the part that needs the argument, because the sender no longer owns the facts it is
asserting.

A peer's full-state sync is a valid statement of state under two conditions, and both hold:

1. **The set is monotone (add-only), so a peer's list is a sound over-approximation.** Every entry in
   B's list is an entry B applied, which are entries that were true at some origin. B cannot hold a
   fact that no origin ever asserted, because `applyPeerRevocation` is the sole write path (`:428`,
   and the header's "exactly one place a peer-supplied id can enter the deny set"). So B's list ⊆
   the union of what reached B, and stating it to C adds nothing false.
2. **The entry carries its own origin, so a peer's sync is attributable.** This is exactly what §2
   buys, and exactly what a frame-only origin would destroy. With durable per-entry provenance, B's
   sync to C of `{x, origin:A, seq:41}` is a *relay* of A's claim, not B's claim. C can distinguish
   it from a claim B made. Without that, me-peer-is-not-origin is unanswerable.

With both, "the sender is a peer" changes nothing about the convergence argument: the fact travels,
its attribution travels with it, and no delivery acknowledgement is required because the next
establishment re-states everything regardless.

### Partial apply — the property that must survive

The sync is chunked at `revocationSyncBatch = 256` (`:98`), and `sendDenyListSync` **returns early on
the first failed send** (`:346-350`, the `not sent` branch), leaving earlier chunks applied and the
tail unsent. Under CTR, a partial sync produces a partial forward: chunks `0..k` are applied and
re-originated, `k+1..` are
not. Three properties keep this safe, and I state them because the current design gets them for free
and a careless change loses them:

1. **Truncation is in the safe direction.** The applied prefix is a subset of the truth. A node that
   got a prefix denies *less* than it should — never more — and the missing entries are exactly the
   ones that will arrive on the next establishment.
2. **No half-fact is durable.** Each chunk is applied by independent `applyPeerRevocation` calls,
   each of which either writes (and fsyncs through `revokeLocked`) or returns false. There is no
   cross-chunk transaction and none is needed: an entry is a self-contained fact. A crash between
   chunks lands a valid document containing a prefix.
3. **The tail is re-stated, not retried.** The repair is not a retry of chunk `k+1` — it is the next
   `sendDenyListSync` from the origin, which sends the whole list again, including the tail. Retry
   would require knowing which chunk failed; full-state re-statement does not. This is why no ack is
   needed even under partial apply.

**The one thing that must NOT be done**, and it is a real trap: do not "fix" partial apply by
acknowledging chunks and having the sender resume from the last acked chunk. That makes chunk order
load-bearing, makes the sender stateful, and turns a lost ack into a permanent divergence that looks
converged. The correct repair is always the full list.

---

## 6. ACCEPTANCE 5 — UN-REVOCATION

### In scope, but split by authority (D4)

Un-revocation is **in scope for the origin, local-only until U0**, and **in scope for propagation
under U0**. The removal rule is below and it is the hardest thing in this document, for one reason
worth naming before the rule: **a removal is the only operation in this system that narrows a
security control, and the full-state sync has no way to express "I removed this" — absence of an
entry in a list is indistinguishable from "I never heard of it".** Any removal scheme that relies on
absence is broken, because the next sync from a peer that still holds the entry re-adds it, forever,
in a flap.

### The removal rule

Three mechanisms, and all three are required:

**(1) Tombstones, never absence.** A removal writes a tombstone `{agent_id, origin, seq, at}` and
leaves it in the document indefinitely (with the pruning rule in (3)). The sync carries live entries
**and** tombstones. A receiver that holds an add for `(agent_id, origin, seq_add)` drops it when it
sees a tombstone for the same `(agent_id, origin)` with `seq_tombstone > seq_add`. This is the whole
reason `seq` exists (D3): it is the tie-break that makes "removal beats the add it supersedes, and
only that add" decidable without clocks, which cannot be compared across nodes.

**(2) Entries are claims, not rows — keyed by `(agent_id, origin)`.** Because of the §3 case
"already-present-for-an-unrelated-reason", two origins can hold independent revocations of the same
name. `denyDecision` asks `IsAgentRevoked(bare)`, which must answer **true while ANY claim is live**.
So the in-memory shape becomes `map[agentID]map[origin]entry`, and `IsRevoked` answers true iff at
least one claim for that name is live (no tombstone newer than it). A removal by A deletes only A's
claim; if B also revoked the name, the name stays denied. **This is the correct semantic and it is
also the safety property: removal never widens beyond the remover's own decision.**

**(3) Pruning is safe only in one direction.** A tombstone may be dropped when *every* peer that could
still hold the superseded add has been observed to have applied the tombstone. That is not
observable without acks. Therefore, as shipped: **tombstones are never pruned automatically.** Cost
stated honestly: the document grows by one entry per removal, forever. At fleet scale (removals are
rare, operator-initiated, and the list is tens of entries) this is acceptable; it is a real cost and
it is the price of doing removal without an ack protocol. A bounded variant — prune a tombstone older
than `T` after it has been included in at least one full sync to every configured peer — is a
*separate* unit, not part of this design, because getting it wrong re-admits a revoked agent.

### The consequence nobody would guess: `revocationsInForce` is the hazard

`revocationsInForce()` is `len(s.revokedAgents.List()) > 0` (`revoke_enforcement.go:408-416`), and it
is load-bearing for **four** refusals:

- `relay_ws.go:609` → `blindAdmissionRefusal` (`relay_blind.go:129`) — the P31-23A sealed-channel
  refusal, which is the cell `TestP3123A_SealedChannelRefusedWhileDenyListInForce` (measured PASS at
  HEAD, §10);
- `relay_ws.go:767` — the relayed nameless refusal (P31-33);
- `server_ws.go:390` — the direct nameless refusal (P31-33);
- and the true/false flip is what those three branch on.

So a removal that **empties** the set flips `revocationsInForce` to `false`, and the next sealed or
nameless arrival is **admitted** where it was refused an instant earlier. That is correct semantics
(there is genuinely nothing to clear against) but it is a behaviour a careless implementation reaches
by accident and it would look like a security regression in review.

The rule that keeps it honest:

> `revocationsInForce()` keeps its exact definition: **true iff at least one LIVE claim exists, or
> the document is compromised.** Tombstones are excluded. `List()` keeps returning **live agent ids
> only** — it feeds `GET /api/v1/agents/revoked` (`enrollment.go:891`) and `denyDecision`'s
> `revokedComposedFor` scan (`revoke_enforcement.go:199`), and neither may start seeing tombstones.
> The sync path must **not** use `List()`; it needs a new accessor that returns live claims *and*
> tombstones with their provenance.

That split (`List()` = live ids for enforcement and API; new accessor = full document for sync) is
the single most likely place a coder will take a shortcut that passes tests and re-admits an agent.
Stated as its own acceptance item in U5.

### The four un-revocation edge cases, decided

| Case | Decision |
|---|---|
| Remove a name with 2 claims (A and B both revoked) | Only the caller's claim is removed; name stays denied. Never "remove the name". |
| Remove a name revoked by a *peer* | **Refused** for a peer-origin claim unless the requester IS that origin (or U0 has authenticated authority). A server does not get to un-decide another server's decision. |
| Remove a name with `origin: <unknown>` (migrated v1 entry) | **Refused**, with a named error. A v1 entry has no origin, so no one can prove they may remove it; the operator fixes the document. Removing it would be a silent widening based on an absence. |
| Remove, then the peer's stale sync re-adds | Tombstone wins on `seq` comparison. This is the flap that (1) exists to stop. |

### Is the removal *frame* a new frame type or the existing one?

A new frame type `revocation_remove` carrying `{agent_id, origin, seq}`, **not** a flag on
`revocation` and **not** a field on `revocation_sync`. Reason: `handleRevocationFrame` (`:378`)
dispatches on `head.Type` and refuses unknown wire versions (`:391`). A removal arriving at a build
that predates it must be **ignored loudly**, which an unknown `Type` already does. Making it a flag
on the existing `revocation` frame would mean an old build silently treats a removal as an addition —
it would *re-revoke* the name. The frame shape must be un-ignorable in the safe direction.

---

## 7. ACCEPTANCE 6 — CONVERGENCE ARGUMENT AND BOUND

### The model

- `N` nodes, `E` links. A link is up or down. Only up links carry frames.
- One fact per `(agent_id, origin, seq)`, plus tombstones.
- Events: (i) a local revocation/removal at a node; (ii) a link establishment, which triggers a
  full-state sync from the establishing side.
- Rules: CTR (§3) for forwarding; idempotent apply; full-state re-statement on every establishment.

### The proof

Take any fact `f` originated at `A`, and any node `C` reachable from `A` in the peer graph. Let
`A = v0, v1, ..., vk = C` be a path.

Assume that after some finite time every link on this path is up **and stays up** for the duration of
the argument — this is the standard "after the last failure" quantifier the acceptance asks for.
Then:

1. When link `(v0,v1)` establishes, `A` sends its full state, which contains `f` (it originated
   there). `v1` applies it. If it was not already applied, that is a transition → `v1` re-originates
   `f` to its other links, including `(v1,v2)`. By Lemma 1, one transition suffices.
2. Inductively, `vi` applies and forwards to `vi+1`. Each step needs one application plus one write.
3. After `k` steps, `C` holds `f`.

Because apply is idempotent (`:449-453`) and never blocks on anything (no ack, §5), no step can be
lost to a lock or a timeout in a way that stops the induction — a failed write returns false and is
retried by the **next full sync**, which is unconditional. So the induction holds for every path, and
since every node reachable from `A` lies on some path, every reachable node converges. Applying the
same argument to tombstones with the `seq` tie-break gives convergence for removals too.

### The bound, stated in the only units where it exists

- **Event bound: `≤ k` link-establishment events**, where `k` is the path length (diameter `≤ D`).
  Total work per fact: `≤ |E|·2` forwards and `≤ |N|` applies (Lemma 3). That is the bound and it is
  finite.
- **Wall-clock bound: DOES NOT EXIST as the code stands.** I checked this rather than assumed it: a
  full sync happens **only** in `handleRelayConnection` after `peer_hello` (`relay_ws.go:497`) and in
  `UplinkForwarder.connect()` after registration (`forward_uplink.go:444`). The uplink is created
  **on use** by `uplinkForward()` (`forward_policy.go:538`), and there is **no reconnect timer** in
  `forward_uplink.go` — the only tickers in `internal/server` are liveness/staleness/flow checks
  (`relay_ws.go:1309`, `registry.go:539`, `flows.go:533`, `tasks.go:333`, `builder.go:350`,
  `agent_visibility.go:267`, `server_token.go:50`), none of which re-dials a peer link.

Therefore: **convergence is guaranteed in establishment events, and a permanently dead link with no
operator action does not converge in time.** "Eventually" is true only under the quantifier "and then
the peer dials again". This is a pre-existing property of the one-hop design and multi-hop inherits
it; it is named here because a design that promised a time bound would be lying, and because the fix
(U6, an explicit reconnect timer with backoff) is the unit that would let someone honestly write
"converges within N seconds of the last failure".

### What cannot be bounded, and why

The **number of full syncs** is unbounded in time when links flap: each establishment sends the whole
list, so `O(|list|)` bytes per flap. That is not a convergence problem (state converges, it just
re-syncs) but it is an unbounded *write amplification* on the wire if a peer flaps, and it is the
natural DoS at this layer. It is worth stating because the honest bound is "converges in events;
cost per event is proportional to list size; a flapping peer costs that per flap, indefinitely."
Mitigation belongs with U6 (backoff), not with the propagation design.

---

## 8. ACCEPTANCE 7 — F3 NON-REGRESSION INVARIANT

Written so a reviewer can check it mechanically rather than by reading intent.

### The invariant

> **The deny question keeps every one of its call sites, in its current order, with its current
> fail-closed branches. P31-11A changes only HOW NAMES ENTER `s.revokedAgents`, never WHERE the
> question is asked or how it is answered.**

Concretely, the following are **frozen** — a diff that changes any of them is out of scope for every
unit in this design:

| Site | Role | Frozen property |
|---|---|---|
| `denyDecision` `revoke_enforcement.go:113` | the single resolver | signature `(composed, bare string) bool`; `bare == "" → true` (`:114-118`); compromised identity map `→ true` (`:119-124`); literal bare hit (`:126`) |
| `server_ws.go:413` | direct transport | still calls `denyDecision("", agentID)`; silent close preserved |
| `relay_ws.go:1405` | second admission site | still calls `denyDecision(agentID, info.Name)` on the **server-assigned** id |
| `agentDenyForChannel` `:359` / `agentRevoked` `:378` | channel resolver | still routes through `denyDecision` |
| `revocationsInForce` `:408` | the "is a deny list in force" predicate | **definition unchanged**: true iff a **live** claim exists, or compromised (§6) |
| `relay_ws.go:609` → `blindAdmissionRefusal` `relay_blind.go:129` | P31-23A sealed refusal | still fires before either disposition; a sealed channel while a deny list is in force is still `RefusalAgentRevoked` |
| `relay_ws.go:767`, `server_ws.go:390` | nameless refusals (P31-33) | still gated on `revocationsInForce()` |

### The three mechanical checks a coder runs

1. **Call-site check:** `git diff` must not touch `denyDecision`, `blindAdmissionRefusal`,
   `revocationsInForce`, or any of the seven call sites above. The whole change is confined to
   `applyPeerRevocation`, `propagateRevoke`, `handleRevocationFrame`, `revoke_persist.go`, and the
   `send*Sync` functions.
2. **Query-shape check:** `IsRevoked` must keep its signature and its "true if ANY live claim"
   semantics. It may gain an internal loop over claims; it may not gain a parameter, and it may not
   start returning false for a name with one live claim and one tombstone from a *different* origin.
3. **Cell check:** the F3/blind/nameless battery stays green, with the exact cells named in §10. In
   particular `TestP3123A_SealedChannelRefusedWhileDenyListInForce` must still **refuse** — if a
   change makes it admit, the change widened `revocationsInForce` or moved the check after a
   disposition, and it is wrong regardless of how the other cells look.

### One invariant I am adding, because a coder will otherwise break it silently

> **A name may only be `false` from `IsRevoked` when it has zero live claims. A tombstone removes a
> claim; it never removes a name.**

This is the formal statement of §6(2), and it is the difference between "A readmits its own
revocation" and "A readmits a name B also revoked". Only the first is A's to do.

---

## 9. ACCEPTANCE 8 — IMPLEMENTATION DECOMPOSITION

Each unit is one coder session, has a one-line acceptance, and does not require reading later units.

### Batch A — parallelisable (no ordering constraints among them)

**U0 — Peer principal from the credential, not the frame.** *(precondition for propagated removal)*
Derive the link principal from `session.tokenFP` / `RelayIdentity` (`relay_ws.go:417`,
`relay_identity.go:91-106`) and pass it into `applyPeerRevocation` as `asserted_by`; consult
`TokenFPScope`/`TokenFPVerified` to decide whether the frame may narrow the set.
*Acceptance:* a `revocation_remove` arriving over a link whose identity is `scope="shared"`,
`verified=false` is **refused and counted**, while a `revocation` add over the same link is applied.

**U1 — Document v2 with provenance + v1 migration.**
`revokedAgentsDoc` gains `revoked []claim` and `tombstones []tombstone`; `Version 1 → 2`; a v1
document loads with `origin: <unknown>, seq: 0`.
*Acceptance:* a v1 document round-trips to v2 and the migrated entries are marked `<unknown>`; a v2
document presented to a v1 reader yields `compromiseLocked` and every registration is refused.

**U3 — Change-triggered forwarding (the core).**
`handleRevocationFrame` re-originates a frame to all links **except the arrival link** iff
`applyPeerRevocation` returned `true`; nothing else forwards.
*Acceptance:* in a 3-node chain A—B—C a revocation on A is applied on C, and in a 3-node cycle
A—B—C—A exactly one `applied` increment occurs per node per name (`PropagationStats().Applied`,
`:153`) with the process reaching quiescence.

**U4 — The uplink sync must carry `Origin`.**
`sendDenyListUpstream` (`forward_uplink.go:261-289`) marshals `revocationSyncFrame` with **no `Origin`
field at all** — I measured 0 occurrences of `Origin` in its body, while the downstream twin sets it
(`revoke_propagation.go:327/341`). Every uplink sync therefore has an empty origin, which (a) defeats the
receiver's echo guard (`:400-404`) and (b) makes uplink-received facts unattributable.
*Acceptance:* an uplink sync frame carries a non-empty `Origin` equal to the sender's `ownServerID()`,
and a server receiving its own uplink echo ignores it with the echo log line.

### Batch B — sequential, after U1

**U2 — Per-origin monotonic `seq`.**
The local write path allocates `seq = max(seq for this origin) + 1` durably, before the frame is
marshalled.
*Acceptance:* two successive local revocations get strictly increasing `seq` for this origin, and
after a restart the next allocation is strictly greater than the last persisted one.

### Batch C — sequential, after U0 + U1 + U2

**U5 — Tombstones, the removal route, and the `List()`/sync split.**
`POST /api/v1/agents/{id}/unrevoke` (origin-only), tombstone write, `revocation_remove` frame,
`seq`-ordered apply, `IsRevoked` over live claims, `List()` unchanged (live ids only), new full-document
accessor for sync.
*Acceptance:* unrevoke on A removes on B and C; A is not re-denied by B's stale sync; and emptying
the set flips `revocationsInForce()` to false so `TestP3133_NamelessAgentAdmittedWhenNoDenyList`
still passes.

### Batch D — independent, may ship any time, not required by the above

**U6 — Reconnect timer with backoff.** A dropped uplink re-dials on a bounded schedule rather than on
next use (`uplinkForward`, `forward_policy.go:538`).
*Acceptance:* a killed uplink is re-established within `N` seconds without operator action, and the
convergence bound of §7 becomes wall-clock.

### Sequencing, stated as a claim

- **U0, U1, U3, U4 are mutually independent** — U3 does not need the schema (CTR works on live-name
  membership), U4 does not need U0, U1 does not need U3.
- **U2 requires U1** (it persists a sequence in the v2 document).
- **U5 requires U0, U1, U2** and is the only unit that can widen admission, which is why it is last
  and alone.
- **Multi-hop ADDS ship at the end of Batch A** (U3 + U4, with U1 for attribution durability). If the
  conductor wants the smallest safe increment: **U3 alone**, which closes the one-hop limit for adds
  and touches one function.

---

## 10. VERIFICATION — what I ran, and the numbers

Toolchain note, because it cost time and will cost the next unit the same: the tree needs
`GOROOT=/opt/data/sdk/go1.23.12`. `/opt/data/go` is a `GOPATH` whose `bin/go` is **go1.24.4**, and
pointing `GOROOT` at it makes the standard library fail to compile (`roundupsize redeclared`,
`runExitHooks redeclared`) — that is a wrong-`GOROOT` artefact, **not** a repo defect.

    export GOROOT=/opt/data/sdk/go1.23.12 PATH=/opt/data/sdk/go1.23.12/bin:$PATH GOTOOLCHAIN=local
    $ go version → go version go1.23.12 linux/amd64

**Targeted battery — the cells this design must not regress:**

    go test ./internal/server/ -run 'TestP3111|TestP3123|TestP3120|TestP3133|TestP3132' -count=1
    ok  github.com/falke-ai-circuit/probe/internal/server  6.451s        (0 FAIL)

**Full package at HEAD `60ff868`:** `FAIL` after 372s, **11 cells red**:

    TestCredentialExec_RedactsAllSinks            TestP19R26_RotationsPersistIncrementally
    TestCredentialExec_Negatives                  TestP19R26_PostRestartIdempotentRerotate
    TestP1904_RotateAgentEndToEnd                 TestP2107_RotationReformsOneNodeOnly
    TestP1904_CredentialsGetBodiesNeverCarryToken TestP2108_TwoHopChain
    TestP19R26_RestartKeepsRotatedToken           TestP2108_DeadHopStaysNamed
    TestP818ExecRefusesMismatchedJobClaim

These are **the same 11** recorded in `P31-11_REVOCATION_PROPAGATION.md` §8 as reproducing on the
pristine base — an open, separate defect family (agent-token rotation, credential-exec deadlines,
two-hop relay registration). **Multi-hop revocation is not among them and this unit changes no code,
so it introduces no regression.** I state the count rather than "all green" because all-green would
be false.

**Not run, and why:** no build of the design exists (no code permitted in this unit). Every
acceptance line in §9 is therefore a *specification*, not a claim of a passing test — the cells named
are the pre-existing ones the units must keep green, measured above.

---

## 11. FINDINGS BEYOND THE BRIEF

Four things I measured while verifying the brief that the brief did not ask for. They are reported,
not fixed.

**F1 — `sendDenyListUpstream` omits `Origin` entirely.** (`forward_uplink.go:261-289`; 0 occurrences
of the field in the body.) The downstream twin sets it (`revoke_propagation.go:340`). Consequence
today: an uplink-sync revocation arrives with `origin == ""`, so the echo guard at `:400-404` cannot
fire, and the applied entry has no attribution — the §2 laundering failure is **already present for
every uplink-delivered entry**. This is a live defect, not a design consequence, and U4 fixes it.

**F2 — The P31-11 header's line citations are stale by 5–230 lines.** Documentation is a design
deliverable and these will mislead the next coder. Measured against HEAD:

| Header claims | Actual at `60ff868` |
|---|---|
| `bindRelayIdentity, relay_ws.go:353` (`:62`) | call is at `relay_ws.go:392`; `:353` is `relayAllowed` |
| `relay_ws.go:412/1093 writes peer_hello` (`:17`) | `sendPeerHello` called `:483`, defined `:1335` |
| `relay_ws.go:737 handleRelayControl` (`:19`) | defined `:951` |
| `enrollment.go:747` Revoke, `:759` propagate (`:7`, `:32`, `:418`) | `:860` and `:881` |
| `forward_uplink.go:282/371/384` (`:20-21`, `:36-37`) | not re-verified line-by-line; the `:282` region holds no control write |

The `:54-58` and `:61-70` blocks — the two the brief quoted — **are** accurate.

**F3 — `DELETE /api/v1/agents/{id}` is a decoy for this feature.** It exists (`api_v1.go:334`) and
does not touch the deny set (`handleV1DeleteAgent`, `:641-700`). A coder told "there is no DELETE" and
told "add unrevoke" will find that route and reasonably think it is the hook. It is not: it refuses a
connected agent and drops registry/forward-policy rows. Un-revocation is a new route (U5) and must not
be grafted onto this one.

**F4 — `allow-all` is the *default*, not only a production accident.** `relayAllowlistPolicy`
returns `RelayAllowlistAllowAll` when no allowlist is installed (`relay_identity.go:575-577`), and
`RelayAllowlistAllowAll = "allow-all"` (`:67`). P31-27 measured it in production; the code says it is
also what you get by omission. Any hardening that assumes "someone would have installed an allowlist"
is assuming a configuration nobody set. This is why U0 keys on the **credential scope**
(`scope="shared"`, `verified=false`) rather than on the allowlist — the credential scope is a fact
about the admission, the allowlist is a fact about a flag.

---

## 12. DECISION LOG

| ID | Decision | Alternative rejected | Cost accepted |
|---|---|---|---|
| D1 | Origin durable, per entry (`origin`, `seq`, `asserted_by`) | frame-only origin | schema v2 one-way door; ~5× document size |
| D2 | Loop suppression = change-triggered forwarding | epoch / seq / TTL / seen-set | none of substance; relies on apply already returning false for a present name (`:449-453`) |
| D3 | `seq` per origin, for removal only | seq as the loop rule | a durable counter per origin, and a restart-monotonicity requirement |
| D4 | Adds may go multi-hop; removals blocked on U0 | propagate both; propagate neither | a split feature flag / two release stages |
| D5 | No ack; full-state re-statement is the repair | per-chunk ack + resume | unbounded re-sync bytes on a flapping link (§7) |
| D6 | Convergence bounded in events, not time | claim a time bound | the bound is weaker than an operator would like; U6 is the fix |
| D7 | F3 sites frozen; only `s.revokedAgents` membership changes | refactor the deny question | none — this is the constraint that keeps the change reviewable |
| D8 | Tombstones never auto-pruned | TTL pruning | document grows by one row per removal, forever |
| D9 | `List()` stays live-ids-only; sync gets a new accessor | one accessor for both | one extra accessor, and the most likely shortcut is blocked by an explicit acceptance item |
| D10 | Removal is a new frame type, not a flag | flag on `revocation` | an old build ignores it loudly instead of re-revoking |

---

## 13. CLOSE

Eight acceptance items, answered as decisions rather than as a survey:

1. **Origin** — durable per entry, with `asserted_by` from the link. Frame-only is rejected because it
   manufactures durable false attribution across a restart (§2).
2. **Loop suppression** — change-triggered forwarding; the write result is the terminator, giving a
   finite `|E|·2` forward bound and provable quiescence. All four alternatives' failure modes named (§3).
3. **Cross-namespace** — worse under multi-hop, and not merely by radius: origin forgery is a lever on
   the loop rule and, with removal, a fleet-wide un-deny primitive. **U0 is a precondition; propagated
   removal is blocked** (§4).
4. **Ack** — no. Full-state push from a peer is sound because the set is monotone and the entry carries
   its origin; partial apply is safe because truncation errs narrow and the repair is the full list (§5).
5. **Un-revocation** — in scope, origin-only, local-only until U0; tombstones + per-origin `seq` +
   claims keyed by `(agent_id, origin)`, `List()` unchanged (§6).
6. **Convergence** — proved for any finite failure/recovery sequence; bounded at `≤ diameter`
   establishment events and `≤ |E|·2` forwards; **no wall-clock bound exists** and the reason is named (§7).
7. **F3 invariant** — three mechanical checks, seven frozen sites, plus one new invariant (a tombstone
   removes a claim, never a name) (§8).
8. **Decomposition** — nine units, two parallel batches, with the smallest safe increment identified as
   U3 alone (§9).

The honest headline: **multi-hop is not the wrong next move for additions, and it is the wrong next
move for removals.** A scheme that made the list multi-hop and then let absence mean "not revoked"
would convert the fleet's deny list into a fleet-wide un-deny primitive held by a shared token. This
design does not do that, and says so where a reader will find it.
