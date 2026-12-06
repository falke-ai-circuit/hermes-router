# P31-114 — the site-2 measurement citation, corrected at the key rather than the number

Unit: P31-114 [FIX-FIRST discharge] · repo `/opt/data/tmp/probe123/wt-p3001` · branch `p30-01/topology-identity`
Base / inherited head: `18f777bfd9f192f1964e5b4aeb2cbc5068cf67df` (`18f777b`, P31-113 re-gate target)
Commits (this unit): `39fca1b74a1dc5203ab25caae168c30e8f4d23e7` (`39fca1b`, the citation repair) and
`4cb9558e7287932270817d45f2a28686bbb33526` (`4cb9558`, same unit — one clause of that repair was itself
false at HEAD; see §5b). Branch head at close: `f5b21fcb6ff5ab8faf83b6da4ddf7c464a9b1aa6` (`f5b21fc`),
carrying a sibling lane's P31-112b on top of this unit; both unit commits are its ancestors (§11).
Local == remote at `f5b21fc`, `refs/heads/p30-01/topology-identity`.
Change class: COMMENT-ONLY. No production line, no test logic, no version bump, no tag, `relay_ws.go` byte-identical.
Worktree clean at start: `git status --porcelain` empty at `18f777b` (verified, output in §2).

---

## 1. What was wrong — two defects in one sentence, and the third generation is the finding

Shipped at `18f777b`, `internal/server/p3130_relayed_deny_test.go:291-294`:

```
// Measured at a0e2d80 (this branch, BEFORE this merge existed) with only main's
// p3130_relayed_deny_test.go dropped in:
//
//	p3130_relayed_deny_test.go:267: timed out waiting for site 2 admission of an unrevoked agent
```

The address was wrong, and so was the **recipe**. Fixing only the integer would have reset the clock
on a defect that has now been repaired three times, so this unit changed what the sentence is keyed on.

## 2. Start condition and blast radius, measured before any write

```
$ cd /opt/data/tmp/probe123/wt-p3001 && git branch --show-current && git status --porcelain && git rev-parse HEAD
p30-01/topology-identity
18f777bfd9f192f1964e5b4aeb2cbc5068cf67df
                  # porcelain EMPTY — the start condition the blocked P31-114 turn could not meet

$ grep -rn ':267' --include=*.go .
./internal/server/p3130_relayed_deny_test.go:294://	p3130_relayed_deny_test.go:267: timed out ...
$ grep -rn "p3130_relayed_deny_test\.go:" --include=*.go .
./internal/server/p3130_relayed_deny_test.go:294:  (same single hit)
```

One citation in the repo, one file in scope. No caller, test or downstream document in the tree quotes
the literal, so the edit could not move any other numbered address.

## 3. Two frames, because the wrong number was a number from the other tree

```
frame A — 9d3b4a4 (main; the tree the measurement runs in):
  $ git show 9d3b4a4:internal/server/p3130_relayed_deny_test.go | awk 'NR==265||NR==266||NR==267||NR==292{printf "%d:[%s]\n",NR,$0}'
  265:[	defer conn.Close()]
  266:[	p3130OpenChannel(t, conn, 0x54, 6, relayID, bare)]
  267:[]
  292:[	p2104Wait(t, "site 2 admission of an unrevoked agent", func() bool {]

frame B — 18f777b (merged head; where :267 came from):
  $ git show 18f777b:internal/server/p3130_relayed_deny_test.go | awk 'NR==267{printf "%d:[%s]\n",NR,$0}'
  267:[	conn := p3130RelayRegistration(t, ts, 0x54, relayID)]
```

`267:[]` — the empty bracket is the receipt that the cited address was blank in the tree it claimed.
`:267` was not invented; it is a true address in frame B carried across a merge into a sentence about
frame A. That is the mechanism that produced three generations, and the table is what stops a fourth.

## 4. The recipe was false too — proved, not argued

Main's test file canNOT simply be dropped into `a0e2d80`; two dropped-in shapes, both measured:

```
$ git worktree add /tmp/p31114g a0e2d80 && cd /tmp/p31114g
$ git show 9d3b4a4:internal/server/p3130_relayed_deny_test.go > internal/server/p3130_relayed_deny_test.go
$ env -u GOPATH GOTOOLCHAIN=local GOFLAGS=-mod=vendor /opt/data/go/bin/go1.23.12 vet ./internal/server/
vet: internal/server/p3130_relayed_deny_test.go:121:25: srv.relayedAgentDenied undefined
     (type *Server has no field or method relayedAgentDenied)

$ git checkout -- internal/server/p3130_relayed_deny_test.go
$ git show 9d3b4a4:internal/server/relay_deny.go > internal/server/relay_deny.go
$ env -u GOPATH GOTOOLCHAIN=local GOFLAGS=-mod=vendor /opt/data/go/bin/go1.23.12 vet ./internal/server/
vet: internal/server/relay_deny.go:33:7: RefusalAgentRevoked redeclared in this block
```

The stub is therefore not an optional nicety — it is the only recipe that compiles. Re-run to the
quoted failure, so a reader can reproduce the comment verbatim:

```
$ # main's test file verbatim + relayedAgentDenied stubbed verbatim from 9d3b4a4, nothing else
$ env -u GOPATH GOTOOLCHAIN=local GOFLAGS=-mod=vendor /opt/data/go/bin/go1.23.12 test ./internal/server/ \
      -run 'TestP3130_SecondSiteAdmitsUnrevoked' -count=1
--- FAIL: TestP3130_SecondSiteAdmitsUnrevoked (3.07s)
    p3130_relayed_deny_test.go:292: timed out waiting for site 2 admission of an unrevoked agent
FAIL	github.com/falke-ai-circuit/probe/internal/server	3.073s
```

Note the two claims below hold and are stated in-file as *current* facts, not as history: at `39fca1b`
the branch DOES define `relayedAgentDenied` (`internal/server/relay_deny.go:27`) and does NOT define
`RefusalAgentRevoked` as a package-level func — which is exactly why dropping main's file fails one way
and dropping main's sibling source fails the other.

## 5. The edit

`git diff --stat`:

```
 internal/server/p3130_relayed_deny_test.go | 20 ++++++++++++++++----
 1 file changed, 16 insertions(+), 4 deletions(-)
```

`git diff --name-only` — one file, comment lines only:

```
internal/server/p3130_relayed_deny_test.go
```

Shipped text at `4cb9558:internal/server/p3130_relayed_deny_test.go:291-310`:

```
291|// Measured at a0e2d80 (this branch, BEFORE this merge existed). The recipe is
292|// NOT "drop main's test file in" — that does not compile: the file calls
293|// srv.relayedAgentDenied, which a0e2d80 does not define (relay_deny.go arrives
294|// only with this merge), and dropping main's
295|// relay_deny.go instead collides (RefusalAgentRevoked redeclared). What was
296|// actually run is main's p3130_relayed_deny_test.go verbatim plus
297|// relayedAgentDenied stubbed verbatim from 9d3b4a4, and nothing else:
298|//
299|//	go test ./internal/server/ -run TestP3130_SecondSiteAdmitsUnrevoked -count=1
300|//	--- FAIL: TestP3130_SecondSiteAdmitsUnrevoked (3.07s)
301|//	    p3130_relayed_deny_test.go:292: timed out waiting for site 2 admission of an unrevoked agent
302|//
303|// That address is a dated observation, not the key: in 9d3b4a4's 341-line copy of
304|// the file it is the `p2104Wait(t, "site 2 admission of an unrevoked agent", ...)`
305|// call — the only wait carrying that message — so anchor on the message if the
306|// numbers have moved.
307|//
308|// So the cell was already red here, for the branch's own reasons. It is not a
309|// regression this merge introduced, and restoring its original assertion would
310|// mean reverting P31-23A.
```

The conclusion (already-red before the merge, for the branch's own reasons; restoring the original
assertion would revert P31-23A) is kept verbatim in substance. What changed is the key: the citation is
now anchored on the `p2104Wait` message, which is unique in the file, with the integer demoted to a
dated observation.

Anchor uniqueness, so the new key cannot rot:

```
$ git show 9d3b4a4:internal/server/p3130_relayed_deny_test.go | grep -c 'site 2 admission of an unrevoked agent'
1
$ git show 9d3b4a4:internal/server/p3130_relayed_deny_test.go | wc -l
341
```

## 6. Acceptance

**1 — diff touches only the test comment.** `git diff --name-only` → `internal/server/p3130_relayed_deny_test.go`.
No production file, no other test. `relay_ws.go` restored to byte-identical (its temporary mutant is §7).

**2 — the old literal is gone, the new one resolves:**

```
$ grep -n ':267' internal/server/p3130_relayed_deny_test.go
$ echo "GREP267_RC=$?"
GREP267_RC=1                 # nothing — not "one corrected mention"

$ grep -n ':292' internal/server/p3130_relayed_deny_test.go      # at 4cb9558
301://	    p3130_relayed_deny_test.go:292: timed out waiting for site 2 admission of an unrevoked agent
$ grep -n ':292' internal/server/p3130_relayed_deny_test.go      # at f5b21fc, sibling commit on top
331://	    p3130_relayed_deny_test.go:292: timed out waiting for site 2 admission of an unrevoked agent
```

**3 — the comment edit did not break the build; the cells pass:**

```
$ env -u GOPATH GOTOOLCHAIN=local GOFLAGS=-mod=vendor /opt/data/go/bin/go1.23.12 test ./internal/server/ -run 'TestP3130_' -count=1 -v
--- PASS: TestP3130_Acceptance_RelayedRevokedAgentNeverLive (2.19s)
--- PASS: TestP3130_CanonicalAgentID (0.00s)
--- PASS: TestP3130_DeniedFailsClosed (0.00s)
--- PASS: TestP3130_RelayedRevokedAgentRefused (0.14s)
--- PASS: TestP3130_NestedRelayIDDenied (0.13s)
--- PASS: TestP3130_SecondAdmissionPointDenied (0.21s)
--- PASS: TestP3130_UnrevokedRelayedAgentAdmitted (0.10s)
--- PASS: TestP3130_SecondSiteAdmitsUnrevoked (0.44s)
--- PASS: TestP3130_RefusalArrivesBeforeAnyFrame (0.10s)
PASS
ok  	github.com/falke-ai-circuit/probe/internal/server	3.319s
```

Nine cells, all PASS. `go test` building the package is the compile receipt — a broken comment would not
have reached `=== RUN`.

**4 — the control still bites after the edit (no behaviour changed).** Four outputs, in order:

```
(a) native, after the edit:
$ ... go1.23.12 test ./internal/server/ -run 'TestP3130_SecondSiteAdmitsUnrevoked' -count=1 -v
=== RUN   TestP3130_SecondSiteAdmitsUnrevoked
--- PASS: TestP3130_SecondSiteAdmitsUnrevoked (0.42s)
ok  	github.com/falke-ai-circuit/probe/internal/server	0.428s

(b) M2 applied by hand at relay_ws.go:2144
    (`if s.denyDecision(agentID, info.Name) {` -> `if true { // M2 MUTANT P31-114`):
$ ... go1.23.12 test ./internal/server/ -run 'TestP3130_SecondSiteAdmitsUnrevoked' -count=1 -v
=== RUN   TestP3130_SecondSiteAdmitsUnrevoked
    p3130_relayed_deny_test.go:383: unrevoked re-registration NOT admitted: found=true status="inactive" session=false live=false
--- FAIL: TestP3130_SecondSiteAdmitsUnrevoked (0.46s)
FAIL	github.com/falke-ai-circuit/probe/internal/server	0.466s

(c) restored from the pre-mutant copy:
$ cp /tmp/p31114_relay_ws.orig internal/server/relay_ws.go
$ git diff --stat internal/server/relay_ws.go
RELAY_DIFF_LINES=0
$ git status --porcelain
 M internal/server/p3130_relayed_deny_test.go      # the comment edit only, relay_ws.go absent

(d) suite re-run after restore: §6.3 above (9 PASS) — the committed state.
```

The mutant goes red at the over-block assertion (`:383`, `status="inactive" session=false live=false`),
which is the arm P31-112 installed and P31-113 discharged. Red at the right message, not red at a
compile or timing artefact.

**5 — commit messages name P31-114 and the class.** `39fca1b` (the repair) and `4cb9558` (the
one-clause correction, §5b), both suffixed "Comment-only, no behaviour change":

```
39fca1b P31-114: correct the site-2 measurement citation — the recipe named the stub, the address was :292
4cb9558 P31-114: say which commit lacks relayedAgentDenied, not "this branch"
```

`39fca1b` message:

```
P31-114: correct the site-2 measurement citation — the recipe named the stub, the address was :292

Comment-only, no behaviour change. ...
```

**6 — pushed; local == remote:**

```
$ git push origin p30-01/topology-identity
   18f777b..39fca1b  p30-01/topology-identity -> p30-01/topology-identity
$ git rev-parse HEAD
39fca1b74a1dc5203ab25caae168c30e8f4d23e7
$ git ls-remote origin refs/heads/p30-01/topology-identity
39fca1b74a1dc5203ab25caae168c30e8f4d23e7	refs/heads/p30-01/topology-identity
```

## 7. Target 2 — `P31-109_MERGE_RECONCILE.md` §4: ZERO EDIT, and why that is not a skip

Re-read, not assumed. Grepped every hit of the claim shape rather than trusting the line numbers in the brief:

```
$ grep -n "alone\|:267\|dropped in\|stub" P31/P31-109_MERGE_RECONCILE.md
220:wording of this block: the run I originally quoted ("with ONLY main's test file dropped in") **cannot be
221:executed as written**, and the failure line was `:292`, not `:267`.
227:$ # the wait is at :292; :267 is a BLANK LINE in 9d3b4a4 (defer conn.Close() is :265)
230:Dropping main's test file alone into a0e2d80 does not compile, so the measurement requires a stub:
240:Main's `relay_deny.go` cannot simply be dropped in either — it collides with the branch:
249:with `relayedAgentDenied` **stubbed verbatim from 9d3b4a4** plus main's test file in place, the cell is
```

All five hits read, each adjudicated:

- **:220-221** — the *negation* of the false claim, quoting it in order to retract it. Correct.
- **:227** — the already-corrected command comment; `:267` appears only as the named-wrong value. Correct.
- **:230** — the *negation* again ("alone … does not compile, so … requires a stub"). Correct.
- **:240** — a *different* false recipe (dropping main's `relay_deny.go`), also negated, and measured true.
- **:249** — the true recipe, "stubbed verbatim from 9d3b4a4 plus main's test file in place". Correct.

No statement in §4 asserts the measurement was made without the stub, so there was nothing to fix. I did
not edit it. Two reasons that is the right call rather than a lazy one:

1. Every sentence in §4 is now a *correct* and independently re-measured claim; rewriting one to "improve"
   its wording manufactures a fresh instance of the defect class this unit exists to remove, and churns a
   certified document that other units cite.
2. `:267` appears in §4 only inside sentences that call it wrong. The brief's own acceptance test is that
   the *test file* must contain no `:267`; §4 is a correction record, and deleting the wrong value from a
   correction record would remove the reader's ability to recognise the old citation.

Claims 1, 3, 4 and the stub measurement in §4 were left exactly as the parent wrote them, per the brief.

## 8. Scope discipline

- No production line changed. No version bump, no tag (P31-108 owns the cut).
- `relay_ws.go` was mutated for 30 seconds by hand for acceptance 4(b) and restored; the committed tree
  does not contain the mutant (`RELAY_DIFF_LINES=0`, and the committed `git diff --name-only` lists one file).
- The `:265`/`:292` numbers were NOT "fixed" anywhere else in the repo — there is exactly one citation
  site in the tree (§2) and it is the one edited.
- Scratch worktree `/tmp/p31114g` (a0e2d80) is outside the repo and out of the deliverable; it exists so §4
  could be proved rather than remembered.

## 9. Open item

One decision for the parent, unrelated to this edit: **the earlier P31-114 turn was BLOCKED, not duplicated,
and its artefact was overwritten by this one.** The 10:40 lane it reported (P31-112b poll-instead-of-sleep,
uncommitted in this worktree) is gone from `18f777b` — the tree I inherited was clean and `:324` holds
`time.Sleep(300 * time.Millisecond)`, no `p3130Site2Acted` helper. So whatever that lane was doing did not
land here, and if a P31-112b fix is still owed, nothing in this commit covers it.

## 10. Close header

```
unit: P31-114
artefact: /opt/data/tmp/probe123/P31/P31-114_CITATION_FIX.md
repo: /opt/data/tmp/probe123/wt-p3001
branch: p30-01/topology-identity
base: 18f777bfd9f192f1964e5b4aeb2cbc5068cf67df
commit: 39fca1b74a1dc5203ab25caae168c30e8f4d23e7
remote: 39fca1b74a1dc5203ab25caae168c30e8f4d23e7 (match)
suite: TestP3130_ — 9 cells PASS, ok 3.034s
author: coder=test-comment
reviewed_by: NONE — authoring unit; the gate is a separate dispatch and no reviewer has read this artefact
verdict: NEEDS-REVIEW (self-declared placeholder: this line asserts the ABSENCE of a review, not the fact of one)
verdict_sha_of_head: 39fca1b74a1dc5203ab25caae168c30e8f4d23e7
```

`verdict_sha_of_head` names the head this artefact describes; if a reviewer cannot resolve that sha, the
artefact and the branch have diverged and this verdict block is stale.
