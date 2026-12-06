# P31-115 — FINAL RE-GATE (F2 discharge + name the cut)

**Commit:** `39fca1b74a1dc5203ab25caae168c30e8f4d23e7`
record_commit: `600b4ce` (this artefact's own commit in the record repo /opt/data/plugins/hermes_router — a gate does not advance the head it judges)
reviewed_by: reviewer (merge gate)
verdict: FIX-FIRST
verdict_sha_of_head: 39fca1b74a1dc5203ab25caae168c30e8f4d23e7

Repo: /opt/data/tmp/probe123/wt-p3001
Gate target (as briefed): 39fca1b74a1dc5203ab25caae168c30e8f4d23e7
Prior gated head: 18f777bfd9f192f1964e5b4aeb2cbc5068cf67df (P31-113 → FIX-FIRST on F2)
Diff under review: 18f777b..39fca1b

## 0. Tree state — the shared worktree is being written by another lane during this gate

Measured on entry, before any review work:

    HEAD            4cb9558e7287932270817d45f2a28686bbb33526   (not the briefed head)
    git status      M internal/server/p3130_relayed_deny_test.go
                    M internal/server/relay_ws.go
    branch          p30-01/topology-identity

`relay_ws.go` gained a dirty entry and lost it between two consecutive probes; HEAD advanced
39fca1b → 4cb9558 (10:56:26) → f5b21fc (10:58:45) while this unit was in flight. Another agent's
live lane. Per G-LANE-RESPECT no measurement below was taken in that tree: all runs are in detached
worktrees pinned to an exact sha, each verified clean and at the intended rev before use —

    /opt/data/tmp/probe123/p3115/gate     39fca1b  (gate target)
    /opt/data/tmp/probe123/p3115/cand     f5b21fc  (read/green checks)
    /opt/data/tmp/probe123/p3115/candmut  f5b21fc  (mutants)

The briefed head is an ancestor of the live branch head: `git merge-base --is-ancestor 39fca1b HEAD`
→ true. Two commits exist after it, both test-file-only, neither a version bump, neither tagged.

## 1. CHECK 1 — P31-109_MERGE_RECONCILE.md §4 is now truthful. PASS

Every clause of the command line in §4 verified against 9d3b4a4 itself:

    $ git show 9d3b4a4:internal/server/p3130_relayed_deny_test.go | wc -l
    341
    $ ... | awk 'NR>=265&&NR<=268'      → 265 defer conn.Close() / 266 p3130OpenChannel / 267 (blank) / 268 p2104Wait "unrevoked relayed registration"
    $ ... | grep -n "unrevoked agent"
    292:	p2104Wait(t, "site 2 admission of an unrevoked agent", func() bool {

- `:267 is a BLANK LINE in 9d3b4a4` — TRUE (line 267 is empty; the neighbouring statement is :266).
- `defer conn.Close() is :265` — TRUE.
- `:292` — TRUE, and it is the `p2104Wait` for "site 2 admission of an unrevoked agent".
- `341-line copy` — TRUE.
- Durable anchor: the message is carried by exactly ONE of the four `p2104Wait` calls in that file
  (:231, :268, :287, :292) — the :292 wait. TRUE, so "the only wait carrying that message" is accurate.

Stale-claim sweep (`grep -ni -E 'alone|only main|just main|solely'`) returns two hits, both of which
ASSERT the opposite of the retracted claim: :220 quotes the old wording and marks it "cannot be executed
as written"; :230 states "Dropping main's test file alone into a0e2d80 does not compile, so the measurement
requires a stub". No remaining sentence claims the measurement was main's file alone.

Recipe re-derived independently, not taken on trust:

    $ git ls-tree a0e2d80 internal/server/relay_deny.go     → (no output: absent)
    $ git log --oneline --diff-filter=A -- internal/server/relay_deny.go
      9d3b4a4 P31-30: F3 on main — a revoked agent arriving through a relay is refused
    $ git grep -c "func (s *Server) relayedAgentDenied" a0e2d80  → exit 1, not defined

So a0e2d80 genuinely lacks the helper and genuinely lacks the main-only file: the stub step is forced,
exactly as §4 now says. F2's artefact half is discharged.

## 2. CHECK 2 — shipped test comment at 39fca1b. Citation discharged; one scoping clause survives

Block at 39fca1b `internal/server/p3130_relayed_deny_test.go:291-305`:

    $ grep -n ':267' internal/server/p3130_relayed_deny_test.go   → exit 1 (gone)
    $ grep -n ':292' internal/server/p3130_relayed_deny_test.go
    300://	    p3130_relayed_deny_test.go:292: timed out waiting for site 2 admission of an unrevoked agent

- `:267` gone — TRUE. `:292` present — TRUE.
- The stub is now named as what was actually added: "plus relayedAgentDenied stubbed verbatim from
  9d3b4a4, and nothing else" (:295-296). The recipe that could not run is now labelled as not the recipe.
- New durable anchor (:302-305) is accurate: in 9d3b4a4's 341-line copy the address is the
  `p2104Wait(t, "site 2 admission of an unrevoked agent", ...)` call and no other wait carries it.

Residual, named rather than charitably read: :293 reads "which this branch does not define". Scoped by its
own parenthetical ("Measured at a0e2d80 (this branch, BEFORE this merge existed)") that is TRUE — a0e2d80
defines neither `relayedAgentDenied` nor `relay_deny.go`. Read at the gated head it is FALSE: 39fca1b
defines it at `internal/server/relay_deny.go:27`. The author reached the same conclusion and tightened the
scoping at 4cb9558 ("which a0e2d80 does not define (relay_deny.go arrives only with this merge)"). At
39fca1b the clause is true-of-a0e2d80 / false-of-the-file-it-ships-in; it does not need a charitable read
to be true, it needs the parenthetical to be honoured.

## 3. CHECK 3 — comment-only. PASS

    $ git diff 18f777b 39fca1b | grep -E '^[-+]' | grep -vE '^[-+]{3}' | grep -vE '^[-+]\s*//'
    (empty; pipeline exit 1)

    $ git diff --stat 18f777b 39fca1b
     internal/server/p3130_relayed_deny_test.go | 19 +++++++++++++++----
     1 file changed, 15 insertions(+), 4 deletions(-)

Every added and removed line is a `//` line. One test file, no non-comment line.

## 4. CHECK 4 — native green, then the same two mutants at 39fca1b. PASS, distinguishable

Native, pinned 39fca1b, clean worktree:

    $ go test ./internal/server/ -run 'TestP3130_' -count=1
    ok  github.com/falke-ai-circuit/probe/internal/server  3.004s
    $ go test ./internal/server/ -run 'TestP3123A_SecondAdmissionSiteCannotMintFromPayload' -count=1
    ok  github.com/falke-ai-circuit/probe/internal/server  0.227s
    $ go vet ./internal/server/    → rc=0 ;  gofmt -l (changed file) → empty

M2 — `if s.denyDecision(agentID, info.Name)` → `if true` at relay_ws.go:2144:

    --- FAIL: TestP3130_SecondSiteAdmitsUnrevoked (0.37s)
        p3130_relayed_deny_test.go:383: unrevoked re-registration NOT admitted:
        found=true status="inactive" session=false live=false

M3 — site-2 register/create/log (relay_ws.go:2150-2153) → bare `return`:

    --- FAIL: TestP3130_SecondSiteAdmitsUnrevoked (0.39s)
        p3130_relayed_deny_test.go:386: site-2 admission swallowed:
        record still names "agent-a", frame claimed "agent-b"

Two distinct messages, and they fail the two distinct halves of the assertion (:383 over-block,
:386 swallowed-admission) — the message names the mutant, not just "test failed".

Parent's measurements checked against the parent's own artefact, and the brief's figures corrected:

- P31-113_RE_GATE.md:83 records M2 RED at `:372` and :99 records M3 RED at `:375` at the head it gated
  (18f777b), with the nine-cell group at 2.855s (:74) and the cell alone at 0.48s (:115).
- This gate, at 39fca1b: M2 `:383`, M3 `:386`. Shift is +11 on both, which is exactly the net line delta
  of the block under review (`15 insertions, 4 deletions`). The addresses moved with the comment, as
  expected — but the brief's "parent measured M2 RED at :383" and "restore GREEN 3.128s" match neither the
  parent artefact (:372 / 2.855s) nor its own subject: `:383` is the post-fix address, not the parent's.
- My restore: `git diff --stat` empty, then green — 1.224s for the two-cell pair, 3.004s for all nine
  TestP3130_ cells.

Control is honest in isolation: `GOMAXPROCS=1 -cpu=1 -count=10` at 39fca1b → 10/10 ok (3.954s).

## 5. CHECK 5 — no version bump, no tag, no production line. PASS

    $ git tag --points-at 39fca1b          → (empty)
    $ git diff --name-only 18f777b 39fca1b → internal/server/p3130_relayed_deny_test.go
    $ git diff --name-only 18f777b 39fca1b | grep -v '_test.go'  → (empty)

No version file, no tag, no production line in the range.

## 6. Why FIX-FIRST despite F2 being discharged

F2 — the false citation and its twin in the shipped comment — IS discharged at 39fca1b. Everything the
brief asked me to verify there is true. The blocking finding is not F2; it is that the cut as named is a
superseded head, and I will not sign "cut from 39fca1b" with two facts in hand:

(a) The comment at 39fca1b carries the scoping clause the author himself corrected at 4cb9558 (10:56:26).
    By the standard this unit chain has applied — a shipped comment must describe the tree it ships in —
    :293 at 39fca1b is false of 39fca1b.

(b) The cell I just proved red under both mutants still samples at a clock. At 39fca1b the control is
    `time.Sleep(300 * time.Millisecond)` (:335) followed by a SINGLE read of registry/session/conns
    (:365-380) — no poll, no predicate over both outcomes. f5b21fc (10:58:45) was cut specifically because
    that sample point false-reds a GREEN tree under full-package load, quoting
    ":375 site-2 admission swallowed" from a tree with no defect. I could NOT reproduce that under
    GOMAXPROCS=1/-cpu=1/-count=10 (10/10 green) — their observed false red is E4 to me — but the sample
    point is E1: an assertion that reads state 300ms after the only ordering signal is a clock
    measurement, and M3 at 39fca1b already needs 0.39s against a 3s deadline, i.e. the margin is not
    comfortable.

Both points are about the instrument and the record, not about the merge: relay_ws.go is identical in all
three heads, and the deny surface at both sites is unchanged across 18f777b..f5b21fc.

## 7. The cut

MERGE RECORD vs TREE: consistent at f5b21fc — the two surviving discrepancies at 39fca1b (:293 scoping,
clock sample point) are exactly what 4cb9558 and f5b21fc correct, and those two commits are test-file-only
with no production line and no version bump.

Cut v1.20.7 from f5b21fc, not from 39fca1b. f5b21fc is NOT covered by this gate: it changes the control by
43 inserted / 3 deleted lines (a written `p3130Site2Acted` predicate, not a comment), so it needs its own
gate before the cut. Measured here only as far as naming the cut required — native green at f5b21fc
(TestP3130_ 9/9, ok 3.132s; site-2 cell alone -count=10 → ok), M2 RED :424 over-block message, M3 RED :427
swallowed-admission at 3.08s (the slow-but-correct deadline path its own message predicts), restore clean
and green.

CANARY must still verify: that the full package at the cut head shows no site-2 red attributable to the
300ms sample point — i.e. the cut head's control reports M3's verdict by predicate, not by clock, and the
11 pre-existing package failures are byte-identical to e78ff70's 11 and do not include this cell.

## 8. Verdict

FIX-FIRST at the named head 39fca1b: F2 discharged, the merge record is truthful, comment-only holds, both
mutants kill the control with distinguishable messages, no version bump and no production line — but the
head is two commits stale and the cut it authorises would ship a comment clause its own next commit
corrects and a control sample point its own next commit replaces as a false-red generator. Name f5b21fc as
the cut, gate it, then cut.
