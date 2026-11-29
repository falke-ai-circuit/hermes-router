VERDICT PASS /opt/data/tmp/probe123/P28-34_FINAL_REVIEW.md f6e0dce32f9cea8d1dc43f8e7aea90587e8fc220 selection 22 PASS/0 FAIL ok 21.912s, P2827 9/9 -race 0 DATA RACE, fullpkg 11 FAIL identical at 8a8be1d/6b3b7d5/f6e0dce, build 0 vet 0, 0 non-comment lines 6b3b7d5..f6e0dce

# P28-34 — FINAL REVIEW OF THE P28-24..P28-33 FAMILY, at `f6e0dce`

unit: P28-34 (last unit in the family; no round 7)
role: reviewer (verification only). **I did not write P28-24..P28-33 and did not fix them.**
branch: `p28-20/admission-hardening`
head reviewed: `f6e0dce32f9cea8d1dc43f8e7aea90587e8fc220` — worktree `/opt/data/tmp/probe123/wt-p2820`
head this unit reviews against: `9e8741d` (P28-32 FIX-FIRST) and `f6e0dce` (P28-33 answers it)
toolchain: `go1.23.12` (`GOROOT /opt/data/sdk/go1.23.12`) — the same one every prior round used.
`/opt/data/go/bin/go` is 1.24.4 and **cannot build this tree** (`heapBitsInSpan redeclared … too many errors`,
mixed GOROOT); every number below is go1.23.12.
verdict: PASS
verdict_sha_of_head: f6e0dce
reviewed_by: reviewer

**I made no commit to the product tree.** `wt-p2820` is at `f6e0dce`, `git status --porcelain` empty,
`origin/p28-20/admission-hardening` == `f6e0dce`. Copies were made with `git worktree add`
(`p2834/base6b` @ `6b3b7d5`, `p2834/basePre` @ `8a8be1d`); mutation copies reused `p2833/*`
(`band15`, `band15_tight`, `twin_bad`, `twin_good`, `noclk`, `nowall`), each `gitfile=no`.

Recipient modelled: (1) the engineer who next changes `roundGap`, `RatePerSec` or the evictability
predicate, and (2) **the release decision that will cite these artefacts**. (1) is now served — the
band and the twin-scan scoping are followable without reddening the suite, measured below. (2) is
served conditionally; see §6, which is the answer to the owner's question 4.

---

## 1. THE FOUR P28-32 REQUIRED FIXES — all four genuinely in the tree

Verified by reading the head, not the artefact that claims them.

| Fix | Where | Verified |
|---|---|---|
| 1 — attribute the eviction numbers | `P28-33_ATTRIBUTION.md` §1 (lines 38-59) | **IN.** Restates them as `p2830/probe/p2830_probe_test.go:66,112` output, "not re-run by P28-31 and not re-run here", adds the 1-of-40 / 2-of-40 correction, and states the share-not-count reading. Both cited probe lines exist at exactly those numbers. |
| 2 — the 12-24 band + why | `p2827_identity_model_test.go:308-316` comment, assertion `:318` | **IN.** Justification comment present. Assertion is `if r.admitted < 12 \|\| r.admitted > 24 {` — byte-identical to `9e8741d:…:318` (`git show` diffed both). |
| 3 — TWIN SCAN scoped to the predicate | `admission.go:537-551` | **IN.** "WHAT IS NOT SHARED: the sweep's TTL/expiry phase above (admissionEntryTTL) … must NOT be added to the mirror". The old "an idle threshold, a TTL, a protected class … belongs in BOTH loops" is gone from the diff. |
| 4 — SCOPE line at the clock type | `p2827_identity_model_test.go:365-369`, type at `:370` | **IN.** "this clock pins ORDER and nothing else … refill, RatePerSec, Burst and the honouring of `l.now` are NOT pinned by it". |

Comment-only, measured on the diff rather than remembered:

```
non-comment lines, git diff 6b3b7d5 f6e0dce -- internal/server/admission.go      0
non-comment lines, git diff 9e8741d f6e0dce -- …/p2827_identity_model_test.go    0
build ./...                        RC 0
vet ./internal/server/             RC 0
gofmt -l p2827_identity_model_test.go    (empty)
gofmt -d admission.go              one pre-existing mu/entries/lastSweep hunk, not added here
```

### Fix 2 re-derived, both tolerances (E1 — I ran both trees)

`p2833/band15` (shipped 12-24, `roundGap=1500ms`) and `p2833/band15_tight` (same tree, floor raised to 16),
detector + property cells, `-count=3`:

```
band15        60/0 16/44 12/48 12/48 12/48 12/48 banned_sources=0
              --- PASS detector ×3 (7.55s, 7.54s, 7.55s), property PASS ×3, ok 45.337s

band15_tight  same trace, then :319 "round 3 admitted 12 of 60 (refused 48): the measured split has CHANGED"
              --- PASS property ×3, --- FAIL detector ×3, FAIL 45.345s
```

So P28-33 §2's table is true as printed, and the *decision* to keep 12-24 is the correct one: tightening
to 16-20 costs a documented PASS row while the behaviour under test (permanent partial service) is unchanged.
The property cell stays green through both, which is what makes the split worth having.

### Fix 3 re-derived, both mutations (E1)

```
p2833/twin_bad  (TTL gate added to BOTH evict-one loops — what the OLD wording instructed):
  :614 "the identity ban did not arm: the cell cannot test the mirror"   --- FAIL, 0.031s
p2833/twin_good (new protected class in BOTH loops — what the NEW wording instructs):
  ok  …, 0.025s   (both mirror cells PASS)
```

The new warning is followable without breaking the suite; the old one was not. Confirmed by execution.

### Fix 4 re-derived, both blindness mutations (E1)

```
p2833/noclk   (refill line deleted from allowKey)  sequential -count=2 -v:
  storm=60/0 | +1s=4/56 | +2s=0/60 banned_sources=2   --- PASS ×2 (0.06s, 0.05s)
p2833/nowall  (allowKey reads time.Now(), seam ignored)  -count=2 -v:
  storm=60/0 | +1s=4/56 | +2s=0/60 banned_sources=2   --- PASS ×2 (0.06s, 0.05s)
```

Both pass, and both print a trace (`4/56 | 0/60`) different from the real head's (`12/48 | 8/52`). The SCOPE
line is a measured fact, not a hedge. Note what it says about the cell's actual teeth: it does pin ORDER
(the frozen clock is real and the `-race` determinism from P28-31 survives), and it pins nothing about refill.

**No new mechanism defect. No cell weakened. Counting rule untouched (`RatePerSec`/`Burst`/`BanAfter`/`BanWindow`
absent from both diffs). Reserved decision not implemented.**

SHAPE none — P28-33 adds no code: 0 non-comment lines in both files. The `sweepLocked`/`mirrorRoomLocked`
twin scan is a pre-existing duplication, named by P28-30 and now cross-referenced at `admission.go:537` and
`:578`; this unit added no third site.

---

## 2. THE TWO STALE NUMBERS — adjudicated, and a third one found

The owner recorded two. Both are exactly as recorded; **both are true statements about the disk**:

```
(a) P28-33 §2:108  "grep -rn \"16-20|+-4\" internal/server/*.go returns nothing"
    actual:     p2827_identity_model_test.go:310  … as a "+-4" around 16-20 (P28-32 item 2b) …
                p2827_identity_model_test.go:311  … so a 16-20 band would redden a gap …
    → the check as stated is FALSE. Its intended meaning ("the old assertion is gone") is TRUE and
      desirable — the number now appears only in the prose that rejects it.

(b) P28-33 §1:21   " internal/server/p2827_identity_model_test.go | 22 ++++++++++++++++++++----"
    git show --stat f6e0dce →
                   " internal/server/p2827_identity_model_test.go | 24 ++++++++++++++++++++----"
    → stale by 2; disk reads 24. The other line (admission.go 17) is correct.
```

### A third, which the owner did not have, and which is self-inflicted

`P28-33_ATTRIBUTION.md:57`, the **structural claim that §1 rests on**:

> at the cap `mirrorRoomLocked` evicts exactly one not-live-banned entry (`admission.go:571-583`)

At `9e8741d` that range was defensible (571 comment start, 579 `for`, 583 `delete(l.entries, host)`).
At `f6e0dce` it is **not**: this unit added a net **+7 comment lines in `sweepLocked` at :537-551**, which sits
*above* `mirrorRoomLocked` and pushed it from 567 to 574:

```
f6e0dce  571-573  end of the mirrorRoomLocked doc comment
         574      func (l *admissionLimiter) mirrorRoomLocked(now time.Time) bool
         575-577  cap check, return true
         578-585  the TWIN SCAN comment
         586      for host, e := range l.entries        <- the loop
         590      delete(l.entries, host)               <- the eviction
         591      return true
         593      return false
```

`571-583` now contains **zero executable eviction lines**. A reader following the one pointer that makes the
attribution section's structural claim checkable lands in prose. The code moved because the unit wrote the
citation and the insertion in the same commit.

### Judgement — acceptable as recorded erratum, not worth a unit

Deciding factor is what a reviewer of a *citation* defect owes: does the number change an action, and can the
reader still get the truth? All three fail on the first (each changes what a reader believes about a check
they can run) and all three pass on the second (the substance is correct and re-derivable in one step —
`grep 16-20`, `git show --stat`, `grep -n mirrorRoomLocked`). None is load-bearing for a release decision:
the band is 12-24 in code, the diff is comment-only, and the eviction loop is at `:586-591`.

Against that: five text rounds, zero mechanism defects in rounds 3-5, and the owner's explicit instruction
that two stale numbers do not warrant round 7. A sixth round to move `571-583` → `586-591` would spend a
coder dispatch on a line number, and the same class would likely return with the next insertion. **Verdict on
this item: erratum, recorded here as the correction-of-record (this family's convention), not a defect worth
a unit.** The cost is named, and the next engineer who edits this region should expect the ranges in P28-33
to be off by the size of its own diff.

I am not neutral about the pattern, though: this is the **third consecutive round** in which the artefact's
stated *checks* are wrong while its *conclusions* are right (P28-31 `:256`, P28-32 `(§5)`, now these three).
The family's conclusion-grade is high and its check-grade is not. That is a process finding for the release
decision, not a blocking one for this head.

---

## 3. THE 11 FAILs — re-derived at three heads, identical set, nothing new

This was the one unsettled question, so I ran it myself rather than inheriting the number. Three full-package
runs, go1.23.12, `-count=1`, on `git worktree add` copies:

```
head    run                                       result
8a8be1d (pre-family base, parent of 1835d4e)  FAIL … 302.435s   11 FAIL
6b3b7d5 (P28-29)                              FAIL … 313.589s   11 FAIL
f6e0dce (head under review)                   FAIL … 312.591s   11 FAIL
owner's run at f6e0dce                        FAIL … 344.892s   11 FAIL
```

Identical set in all four:

```
TestCredentialExec_RedactsAllSinks            TestP19R26_RestartKeepsRotatedToken
TestCredentialExec_Negatives                  TestP19R26_RotationsPersistIncrementally
TestP1904_RotateAgentEndToEnd                 TestP19R26_PostRestartIdempotentRerotate
TestP1904_CredentialsGetBodiesNeverCarryToken TestP2107_RotationReformsOneNodeOnly
TestP2108_TwoHopChain                         TestP2108_DeadHopStaysNamed
TestP818ExecRefusesMismatchedJobClaim
```

`grep '^--- FAIL' full_f6e0dce.log | grep -ic 'admission\|P2820\|P2825\|P2827'` → **0**.

**Verdict on item 3: the set is identical to the pre-existing baseline at `8a8be1d` and at `6b3b7d5`, and
therefore attributable to nothing in this family.** No member of the 11 is new. The failure classes are
rotation (P1904 ×2, P19R26 ×3, P2107), credential sinks (CredentialExec ×2), relay chain (P2108 ×2) and
exec claim (P818) — every one of which is red at the commit the family started from, three commits and
~2,360 added lines before any admission code existed. Attribution stands from my own runs, not from the
family's inherited claim, and the owner's 344.892s figure reproduces as a set (my timings run 302-314s on a
host at load ~6; the 30-40s spread is host load, not a different test set).

### The child's empty final row — what it does and does not cost

The strays are visible on disk and are **not usable as evidence**:

```
p2833/suite_base.log       11616 B  15:17:19  RC=255   truncated at the START of TestCredentialExec_RedactsAllSinks
p2833/suite_head.log       11614 B  15:17:19  RC=255   identical truncation, one second earlier
p2833/suite_head_skip.log 608150 B  15:24:19  RC=1     267.697s — but only 10 `--- FAIL` lines, and
                                                       TestCredentialExec_RedactsAllSinks appears NOWHERE in it
                                                       (0 mentions, 0 SKIP, 0 `=== RUN`)
```

The two killed strays died mid-suite (RC=255 at the 60s credential cell), so they can never have shown the
11-set. The third log is a run of unknown scope whose expected failure set is incomplete by one, so it cannot
be cited either way. **None of the three is load-bearing, and this review does not rest on them** — §3 rests
on my three runs above. The child's final row being empty is a session-shape defect of the same kind P28-32
recorded at item (6); it costs nothing here because the parent re-ran the suite and so did I.

---

## 4. Gates — mine, at `f6e0dce`

```
build    go1.23.12 build ./...                                       RC 0
vet      go1.23.12 vet ./internal/server/                            RC 0
gofmt    -l internal/server/p2827_identity_model_test.go             clean
         -d internal/server/admission.go                             one pre-existing hunk (struct alignment)
selection -run 'TestP2820|TestP2825|TestP2827' -count=1 -v           22 PASS / 0 FAIL   ok 21.912s
P2827 alone, -race, -count=1 -v                                      9 PASS / 0 FAIL   ok 21.471s
                                                                     0 DATA RACE
full package ./internal/server/ -count=1                            11 FAIL / 312.591s (the §3 set)
selection print at head:  concurrent 60 x6 @2s: r1=60/0 r2=20/40 r3=16/44 … r6=16/44 banned_sources=0
```

Logs: `/opt/data/tmp/probe123/p2834/{full_8a8be1d,full_6b3b7d5,full_f6e0dce,sel_f6e0dce,race_f6e0dce}.log`.

---

## 5. Nemesis gate — hostile attacks, all named, all closed

1. **"The four fixes are in the diff but not in the code that ships"** — i.e. the comment says 12-24 while the
   assertion says something else, the exact P28-32 failure. Run: `git show 9e8741d:…:318` vs `f6e0dce:…:318`,
   byte-identical; `band15_tight` reddens at the raised floor and `band15` does not. **Closed — code and
   comment agree, and the comment's consequence is measured.**
2. **"The TWIN SCAN rewrite reads better but tells the engineer to do something that breaks a cell"** (the
   P28-32 defect inverted). Run: `twin_good` — a new protected class in both loops, exactly what the new text
   says — PASSes both mirror cells. `twin_bad` — a TTL in both loops, what the old text said — FAILs. **Closed.**
3. **"The attribution section launders one number into a better-sounding one."** Run: read P28-33 §1 against
   `p2830/probe/p2830_probe_test.go` — the two cited lines are `:66` (`room=%v evicted=%d after=%d
   victimSurvived=%v skipped=%d`) and `:112` (`%d/40 marked legitimate entries destroyed`); both quoted
   correctly, the 1-of-40 / 2-of-40 spread is restored, and "share, not count" is stated. **Closed — and this
   is the one number in the family whose source is outside the repo, now labelled as such at the claim.**
4. **"The 11 FAILs are a regression the family caused and the child's killed strays were hiding it."** Run:
   three heads, my own runs, identical set, including the commit before the family touched anything. **Closed —
   item 3 of the brief, and it is the finding that would have outranked everything else if it had gone the
   other way.**
5. **"PASS is being granted because the owner asked for a decision, not because the text earns it."** Run:
   the three erratum items in §2 are all real and one is new; I am granting PASS *on the four fixes and on
   attribution*, and recording three citation defects rather than excusing them. The distinction that keeps
   this honest is that every one is re-derivable by the reader in one step and none changes a release action.
   **Closed, with the caveat carried into §6 rather than suppressed.**

Recipient POV: an engineer reading `p2827_identity_model_test.go:308-316` now learns the band, why it is not
tighter, and what tightening costs; an engineer reading `admission.go:537-551` learns which half of the loop is
shared. Both are now readable at the claim. An **operator** reading `P28-31 §5` alone still sees "measured at
cap 4096" with no source — that is the one recipient who is still mis-served, and it is §6.

---

## 6. THE JUDGEMENT THE OWNER NEEDS — citable, with one named carveout

**With the four fixes in, the text is honest enough to be cited by a release decision — provided the citation
names P28-33 §1 as the qualifying text and does not quote P28-31 §5 on its own.**

The reason is narrower than "the text is now fine". P28-31 §5 remains on disk exactly as P28-32 found it: a
section headed as measurement, in the present tense, presenting `room=true, evicted=1, after=4095` and
`1 of 40` as its own. P28-33 §1 does not edit it — correctly, per this family's retraction-of-record
convention — it restates it with the source, the not-re-run status and the share-not-count reading. So the
pair is honest and the first document alone is not. A release decision that cites §5 bare, or cites P28-31
without P28-33, would repeat the defect the last two rounds existed to fix. That is the one remaining number
in the family that a reader would act on and cannot check **in the document they are reading**.

Standing limitation, carried forward rather than hidden (P28-33 §8 states it and it is still true): the
eviction cost is the only number in the family whose source lives outside the repo. Nothing in the tree can
re-derive it — no eviction probe exists (`grep -rln "4096|evict" --include=*.go internal/server/ | grep -i
probe` → empty, confirmed at head). A future unit that wants it as its own must port `p2830/probe/` into
`internal/server/`. That is an architect scope decision, not this unit's.

Not a hedge: there is no fourth thing I am withholding. The four fixes are real, the band decision is right,
the TWIN SCAN scoping is followable, the 11 FAILs are clean of this family, and the defects that remain are
three misdirected pointers whose substance is correct.

---

## 7. What I did NOT do

- **Product tree: no commit.** `wt-p2820` at `f6e0dce`, porcelain empty, branch == origin.
- **No patch to any family artefact.** `P28-31_FINAL_TEXT.md`, `P28-32_REVIEW_FINAL_TEXT.md`,
  `P28-33_ATTRIBUTION.md` and `P28-33_CLOSE.md` are quoted, not rewritten — the errata are recorded here.
- **Mechanism unchanged; counting rule not implemented; reserved architect/owner decision not touched;
  `main` and the tag untouched.**
- **No `cp -a` of a linked worktree.** `p2834/base6b` and `p2834/basePre` are `git worktree add` (`.git` is a
  directory, verified); the `p2833/*` mutation copies predate this unit and each verify `gitfile=no`.
- **No background run left going.** All three package runs exited and were read; `pgrep` clean at close.

## 8. Handing back

**PASS — the carry proceeds to a release decision.** The family does not park: no mechanism defect, no cell
weakened, no new failure, and all four P28-32 fixes verified in the tree by reading and by re-derived
measurement. Three citation errata and one standing limitation are recorded above (§2, §6); the release
decision should cite P28-33 §1 as the qualifying text for the eviction numbers.

artefact: `/opt/data/tmp/probe123/P28-34_FINAL_REVIEW.md`
