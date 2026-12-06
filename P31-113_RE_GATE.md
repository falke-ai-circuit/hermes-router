# P31-113 — RE-GATE of 18f777b against the two P31-111 blocking findings

**Commit:** `18f777bfd9f192f1964e5b4aeb2cbc5068cf67df`
record_commit: `cdff7a5` (this artefact's own commit, record repo /opt/data/plugins/hermes_router — a gate does not advance the head it judges)
reviewed_by: reviewer (merge gate)
verdict: FIX-FIRST
verdict_sha_of_head: 18f777bfd9f192f1964e5b4aeb2cbc5068cf67df

Gate lane: P31-113 · repo `/opt/data/tmp/probe123/wt-p3001` · branch `p30-01/topology-identity`
Head under gate: `18f777bfd9f192f1964e5b4aeb2cbc5068cf67df` ("P31-112: the site-2 negative control is
replaced by one that fails"). Prior gate: P31-111 at `e78ff70` (FIX-FIRST, two blocking findings).

**All numbers and quoteds below are from my own runs in this turn.** Where a claim is the parent's, it
says so and is marked E4.

SHAPE parallel `internal/server/p3130_relayed_deny_test.go:356` vs
`internal/server/p3120_relayed_deny_test.go:44` (`p3120AgentActive`) — the new arm hand-rolls a
`for _, rec := range srv.registry.ListAgents()` + `rec.Status == "active"` probe that already exists as
a helper one file over, with the exact semantics the new arm needs (its own comment says "absence is the
wrong probe for a teardown: the question is whether the record still claims a live connection"). Two
further inline copies exist at `p2206_relayall_test.go:62` (`p2206UpstreamHas`) and
`p2805_forward_e2e_test.go:178` (`p2809Rows`). `p2104_forwardpolicy_test.go:53` `p2104RegistryHas`
answers row EXISTENCE only and is correctly not reused. So the new block is the fourth inline copy of a
pattern that has a named helper; `p3120AgentActive(srv, composed)` would have carried the status leg
without new code. Test-only, no production symbol added, and reuse across two test files in the same
package is free — named under G-SHAPE, not raised as a blocker for a one-line-cleanup merge gate.

---

## 0. Preconditions (measured)

```
$ git log --oneline -1
18f777b P31-112: the site-2 negative control is replaced by one that fails
$ git rev-parse HEAD ; git rev-parse origin/p30-01/topology-identity
18f777bfd9f192f1964e5b4aeb2cbc5068cf67df
18f777bfd9f192f1964e5b4aeb2cbc5068cf67df
$ git status --porcelain
(empty)
$ git diff --stat e78ff70 18f777b
 internal/server/p3130_relayed_deny_test.go | 52 ++++++++++++++++++++++++++++--
 1 file changed, 50 insertions(+), 2 deletions(-)
$ git diff --name-only e78ff70 18f777b | grep -v '_test\.go$'
(empty — no production line changed)
$ git show e78ff70:internal/version/version.go | grep 'var Semver'
21:var Semver = "1.20.6"
$ git show 18f777b:internal/version/version.go | grep 'var Semver'
21:var Semver = "1.20.6"
$ git tag --points-at 18f777b | wc -l
0
```

Parent claims (pushed, clean, one test file, +50/-2, no bump, no tag) all reproduce. E1.

---

## FINDING 1 — DISCHARGED. The control bites, verified by my own mutants.

### (a) native GREEN — E1

```
$ go1.23.12 test ./internal/server/ -run 'TestP3130_SecondSiteAdmitsUnrevoked' -count=1 -v
--- PASS: TestP3130_SecondSiteAdmitsUnrevoked (0.43s)
ok   github.com/falke-ai-circuit/probe/internal/server  0.439s
$ go1.23.12 test ./internal/server/ -run 'TestP3130_' -count=1 -v
--- PASS: TestP3130_Acceptance_RelayedRevokedAgentNeverLive (2.04s)
--- PASS: TestP3130_CanonicalAgentID (0.00s)
--- PASS: TestP3130_DeniedFailsClosed (0.00s)
--- PASS: TestP3130_RelayedRevokedAgentRefused (0.05s)
--- PASS: TestP3130_NestedRelayIDDenied (0.06s)
--- PASS: TestP3130_SecondAdmissionPointDenied (0.09s)
--- PASS: TestP3130_UnrevokedRelayedAgentAdmitted (0.08s)
--- PASS: TestP3130_SecondSiteAdmitsUnrevoked (0.40s)
--- PASS: TestP3130_RefusalArrivesBeforeAnyFrame (0.05s)
PASS
ok   github.com/falke-ai-circuit/probe/internal/server  2.855s
```

### (b) M2 — `if true` at relay_ws.go:2144 -> RED, over-block message — E1

```
$ patch: 2144  if s.denyDecision(agentID, info.Name) {   ->   if true {
$ go1.23.12 test ./internal/server/ -run 'TestP3130_SecondSiteAdmitsUnrevoked' -count=1 -v
=== RUN   TestP3130_SecondSiteAdmitsUnrevoked
    p3130_relayed_deny_test.go:372: unrevoked re-registration NOT admitted: found=true status="inactive" session=false live=false
--- FAIL: TestP3130_SecondSiteAdmitsUnrevoked (0.44s)
FAIL	github.com/falke-ai-circuit/probe/internal/server	0.443s
```

`found=true` with `status="inactive"` is exactly the state the old arm certified. The message names the
over-block.

### (c) M3 — site-2 admission reduced to a bare `return` -> RED, SWALLOWED-ADMISSION message — E1

Removed `s.registry.Register(agentID, ...)`, `s.sessions.CreateSession(agentID)` and the log line at
`:2150-2152`, leaving the `return`:

```
$ go1.23.12 test ./internal/server/ -run 'TestP3130_SecondSiteAdmitsUnrevoked' -count=1 -v
=== RUN   TestP3130_SecondSiteAdmitsUnrevoked
    p3130_relayed_deny_test.go:375: site-2 admission swallowed: record still names "agent-a", frame claimed "agent-b"
--- FAIL: TestP3130_SecondSiteAdmitsUnrevoked (0.48s)
```

(b) and (c) differ in line (372 vs 375) and in text, so the two defect classes are distinguishable from
output alone. **Verified, not taken from the transcript.**

### (d) restore -> tree clean, cell GREEN — E1

```
$ cp /tmp/relay_ws.go.orig internal/server/relay_ws.go
$ git diff --stat internal/server/relay_ws.go
(empty)
$ sha256sum internal/server/relay_ws.go
9e0fae60735926ba8a9a68ab16c0fc47b605c3db44ae24dc2a4bc8fe0e1eb091
$ go1.23.12 test ./internal/server/ -run 'TestP3130_SecondSiteAdmitsUnrevoked' -count=1 -v
--- PASS: TestP3130_SecondSiteAdmitsUnrevoked (0.48s)
```

Same sha256 before the first mutation and after the last restore; `git status --porcelain` empty at
close (re-checked after every worktree I added was removed — §4).

### (e) the P31-23A arm is present and byte-identical to e78ff70 — E1

```
$ git show e78ff70:.../p3130_relayed_deny_test.go | sed -n '/if p2104RegistryHas(srv, second) {/,+3p'
$ sed -n '/if p2104RegistryHas(srv, second) {/,+3p' internal/server/p3130_relayed_deny_test.go
$ diff <both>
(no output)
42b3d7971f6c3dbdd54b6d1ee90610fc08794f643556cfc1a8a47ffb13ed41ac  e78ff70 extract
42b3d7971f6c3dbdd54b6d1ee90610fc08794f643556cfc1a8a47ffb13ed41ac  18f777b extract
```

Not weakened, not deleted. The 2 deleted lines are the old `p2104RegistryHas(srv, composed)` arm only.

### (f) my own mutant against the new arm — E1

I chose **mint-from-payload at site 2**: `Register(agentID, ...)` / `CreateSession(agentID)` /
`log(agentID)` rewritten to `info.Name` — i.e. re-introducing the P31-23A defect at the exact site.

```
$ go1.23.12 test ./internal/server/ -run 'TestP3130_SecondSiteAdmitsUnrevoked' -count=1 -v
    p3130_relayed_deny_test.go:375: site-2 admission swallowed: record still names "agent-a", frame claimed "agent-b"
--- FAIL: TestP3130_SecondSiteAdmitsUnrevoked (0.87s)
$ go1.23.12 test ./internal/server/ -run 'TestP3123A_SecondAdmissionSiteCannotMintFromPayload' -count=1 -v
    p3123a_blind_hop_test.go:337: a later envelope minted the id "imposter-name" — identity still comes from the payload
--- FAIL
```

Caught by both cells. **And one more attack — `if false` at :2144 (deny bypass at site 2):**

```
$ go1.23.12 test ./internal/server/ -run 'TestP3130_' -count=1 -v
--- PASS: TestP3130_SecondSiteAdmitsUnrevoked (0.43s)      <- this cell does NOT bite it
--- FAIL: TestP3130_SecondAdmissionPointDenied (2.07s)     <- sibling cell does
FAIL
```

Stated precisely: the cell under gate covers over-block, swallowed admission and mint-from-payload. It
does **not** cover the deny QUESTION at site 2 — that is `TestP3130_SecondAdmissionPointDenied`'s job
and that cell bites. Two cells, two jobs; no gap in the pair.

**Residual hole I can construct, and it is not this merge's — measured, not reasoned:** the arm reads
status/name/session/live but not the P21-05 routing truth. `setRelayRoute` is called at
`relay_ws.go:1459` (site-1 block) and **not at site 2** (:2150-2152 has Register + CreateSession + log
only). I wrote a probe cell in a throwaway worktree at 18f777b that opens a channel as `agent-a`,
re-registers as `agent-b`, then prints the four arm reads plus both route lookups:

```
$ go1.23.12 test ./internal/server/ -run 'TestP3113_RouteKeyAfterSite2Reregistration' -count=1 -v
p3113_routeprobe_test.go:42: PROBE name="agent-b" live=true routeById=true routeByClaimedName=false
```

So the state after a site-2 re-registration is: row renamed to `agent-b`, still live, session present,
conns present — **all four arm reads TRUE, cell GREEN** — while the published-name route key
(`routeByClaimedName`) does not resolve. An agent is addressable by its id and not by the name the
registry now shows for it. The only cell in the tree that reads a route under a published name is
`p3123a_blind_hop_test.go:298` and it is on the *site-1* cleartext path (`p3120OpenChannel`), not this
one; of the 16 `relayRouteFor` reads across 7 test files, none samples the route after a site-2
re-register. This is the rename-semantics item P31-111 open-item 1 already named; what is new is the
mechanism — it is a stale route key, not only a stale id. Belongs to P31-23A / canary, **does not block
this merge**, and is restated in §5 only because I now have the measurement.

---

## FINDING 2 — NOT DISCHARGED. Three of four claims hold; the fourth claim's parenthetical is false,
## and the same false line number is still shipped in the test file.

### Claim 1 — "main's file is 341 lines" — TRUE

```
$ git show 9d3b4a4:internal/server/p3130_relayed_deny_test.go | wc -l
341
```

### Claim 2 — "the wait is at :292 (:267 is `defer conn.Close()`)" — HALF FALSE

`:292` is TRUE. The parenthetical is FALSE, in both frames:

```
$ git show 9d3b4a4:...p3130_relayed_deny_test.go | awk 'NR>=265&&NR<=268{printf "%d|%s\n",NR,$0}'
265|	defer conn.Close()
266|	p3130OpenChannel(t, conn, 0x54, 6, relayID, bare)
267|                                  <- blank line
268|	p2104Wait(t, "unrevoked relayed registration", func() bool {
$ git show 9d3b4a4:...p3130_relayed_deny_test.go | sed -n '267p' | od -c
0000000  \n
$ git show e78ff70:...p3130_relayed_deny_test.go | awk 'NR==267{print}'
	conn := p3130RelayRegistration(t, ts, 0x54, relayID)
$ git show 9d3b4a4:...p3130_relayed_deny_test.go | awk 'NR==292{print}'
	p2104Wait(t, "site 2 admission of an unrevoked agent", func() bool {
```

`:267` is a **blank line** in main's file (`defer conn.Close()` is `:265`), and a
`p3130RelayRegistration` call in the merged file. It is never `defer conn.Close()`.

This is my error before it is the parent's: **P31-111 itself wrote ":267 is a `p3130OpenChannel` line in
the preceding cell"** — also wrong (`:266` is the `p3130OpenChannel`; `:267` is blank). The P31-109
correction kept the sentence shape and substituted a second wrong gloss. Named because the parent
inherited a bad example from this lane, not because the mistake is harmless.

### Claim 3 — "main's test file alone does NOT compile at a0e2d80 (`relayedAgentDenied undefined` at :121)" — TRUE

```
$ git worktree add <tmp> a0e2d80
$ git show 9d3b4a4:internal/server/p3130_relayed_deny_test.go > internal/server/p3130_relayed_deny_test.go
$ go1.23.12 vet ./internal/server/
vet: internal/server/p3130_relayed_deny_test.go:121:25: srv.relayedAgentDenied undefined
     (type *Server has no field or method relayedAgentDenied)
```

`:121` is the call: `if bare, denied := srv.relayedAgentDenied("relay/link-1/a1", "link-1"); ...`.

### Claim 4 — "main's `relay_deny.go` collides (`RefusalAgentRevoked redeclared`)" — TRUE

```
$ git show 9d3b4a4:internal/server/relay_deny.go > internal/server/relay_deny.go
$ go1.23.12 vet ./internal/server/
vet: internal/server/relay_deny.go:33:7: RefusalAgentRevoked redeclared in this block
```

Branch declares the same constant at `internal/server/forward_policy.go:74`.

### The substantive claim — "with `relayedAgentDenied` stubbed verbatim from 9d3b4a4 plus main's test
### file in place, the cell is red [at a0e2d80], and red at e78ff70 too" — TRUE, reproduced by me

```
# a0e2d80 + verbatim stub + main's file
$ go1.23.12 test ./internal/server/ -run 'TestP3130_SecondSiteAdmitsUnrevoked' -count=1 -v
    p3130_relayed_deny_test.go:292: timed out waiting for site 2 admission of an unrevoked agent
--- FAIL: TestP3130_SecondSiteAdmitsUnrevoked (3.25s)

# e78ff70 + main's file (sha256 e05321e1… of that file), tree otherwise untouched
$ go1.23.12 test ./internal/server/ -run 'TestP3130_SecondSiteAdmitsUnrevoked' -count=1 -v
    p3130_relayed_deny_test.go:292: timed out waiting for site 2 admission of an unrevoked agent
--- FAIL: TestP3130_SecondSiteAdmitsUnrevoked (3.20s)
```

So the correction is honest where it matters — the measurement is now runnable and its conclusion
reproduces at both revs — and false in one verifiable aside. That is exactly the shape the brief warns
about: it now looks audited.

### The same false number is still shipped, one generation on

`internal/server/p3130_relayed_deny_test.go:294` at **18f777b**, inside the comment block immediately
above the cell:

```
294|//	p3130_relayed_deny_test.go:267: timed out waiting for site 2 admission of an unrevoked agent
```

Inherited from `e78ff70` (blame: all `e78ff70a`), untouched by 18f777b (the diff has exactly one hunk,
`@@ -323,8 +323,56 @@`), and unmentioned in P31-112 (§6: "Open items: none"), which corrected the same number
in the artefact and left the copy in the source. The observation that the wait is at `:292` is true;
the citation inside the tree is not.

---

## Also confirmed (cheap)

```
$ go1.23.12 test ./internal/server/ -run 'TestP3120_|TestP3132_|TestP3133_|TestP3123A_' -count=1
ok   github.com/falke-ai-circuit/probe/internal/server  3.754s
```

No production line changed, no version bump (`1.20.6` at both revs), no tag at 18f777b (0 tags), tree
clean at close. Full-suite and the a0e2d80-failure baseline are P31-111's and are not re-run here — this
unit is narrow; the diff between the two heads is one test file.

---

## Nemesis gate — five attacks, four dispatched to evidence, one scoped

1. M2 total over-block at site 2 -> cell RED, :372 over-block text. Addressed.
2. M3 swallowed admission -> cell RED, :375 swallowed text, different line from (1). Addressed.
3. M2-fresh mint-from-payload at site 2 -> cell RED :375 AND `TestP3123A_…CannotMintFromPayload` RED. Addressed.
4. `if false` deny bypass at site 2 -> this cell green, `TestP3130_SecondAdmissionPointDenied` RED. Addressed by the pair, not by this cell; stated rather than glossed.
5. Admit-but-do-not-re-route (`setRelayRoute` absent at site 2) -> all four reads true, cell green, no cell covers it. **Unaddressed by design** — P31-23A rename semantics, canary item, not a merge regression. Named, not absorbed.

Recipient POV: the recipient is P31-108 cutting v1.20.7, and behind it a fleet operator reading a red
run. A red run now says which defect class fired. A red run on the record now, however, still quotes a
line that does not exist.

---

## Verdict

**FIX-FIRST.** One blocking finding remains of the two.

- **F1 (P31-111 #1) — DISCHARGED.** `TestP3130_SecondSiteAdmitsUnrevoked` now bites: green native,
  RED under M2 with the over-block message, RED under M3 with the swallowed-admission message on a
  different line, restored clean, P31-23A arm byte-identical to e78ff70 (sha256 `42b3d79…`), and my
  own mint-from-payload mutant also caught.
- **F2 (P31-111 #2) — NOT DISCHARGED.** `P31-109_MERGE_RECONCILE.md:227` asserts ":267 is `defer
  conn.Close()`". `:267` is a blank line in `9d3b4a4` (`defer conn.Close()` is `:265`) and a
  `p3130RelayRegistration` call in the merged file. The line number in the sentence's headline
  ("the wait is at :292") is correct and its measurement now runs and reproduces at both revs; the
  gloss is a third generation of the same wrong citation, and the identical wrong number is still in
  the shipped test comment at `p3130_relayed_deny_test.go:294`.

Two-line fix, then cut:

1. `P31-109_MERGE_RECONCILE.md:227` — replace the parenthetical with what `:267` actually is (blank
   line in `9d3b4a4`; `conn := p3130RelayRegistration(t, ts, 0x54, relayID)` at the merged rev). No
   other line of §4 changes; claims 1, 3, 4 and the stub measurement are verified as written.
2. `internal/server/p3130_relayed_deny_test.go:294` — `:267` -> `:292` in the in-file measurement
   comment. Test-only, one character class; it will move HEAD, so it needs one more (cheap) re-gate of
   the same two mutants, which I will run on request.

**Is the merge cuttable?** Mechanically yes — production is untouched between `e78ff70` and `18f777b`,
the deny surface at both admission points is guarded and now measured by a control that fails, no bump,
no tag, neighbours green. It is not cuttable as a *record*: the artefact that certified the fix cites a
line that is not there, and the same number ships in the tree. I am not signing a gate whose own
evidence block contains a citation that fails on one command.

**Canary must still verify (§5 of P31-109, restated only because I now have the measurement):** an
agent that re-registers on an already-open channel under a new name keeps its original id, has its
registry row's `Name` rewritten to the new name, and leaves the P21-05 route keyed on the original name
— measured: `routeById=true routeByClaimedName=false`. It is therefore addressable by the old id and
**not** resolvable by the name the registry now displays for it. `setRelayRoute` is absent from the
site-2 block (`relay_ws.go:1459` is the only relay call). P31-23A's contract; the merge is where the two
lines meet for the first time.
