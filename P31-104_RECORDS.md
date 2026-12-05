# P31-104 — the index's receipts re-run, the two false sentences replaced, the convention chosen (no product code)

owner: coder=index-receipt-repair
artefact: /opt/data/tmp/probe123/P31/P31-104_RECORDS.md (shipped as P31-104_RECORDS.md in the docs repo)
docs home: /opt/data/plugins/hermes_router
graded at: e6aa4f8 (docs head when this unit started)
product head under discussion: a0e2d803e2a3665caeec44775e6e0fc456aff1a7 (wt-p3001, porcelain 0, base == head)
base == head; no product byte in this chain since dbaaa20
unit_cap: 45min

Everything below was measured against `git show <sha>:<path>` in the docs repo or a product blob at
a0e2d80, then the edits were re-measured in the working tree before the commit. The blob edited was
checked against the blob that ships both before and after: at e6aa4f8 the three files this unit touches
were identical to their shipped blobs, and §Blob identity prints that check.

---

## A1 — L7's receipts, re-run in the printed form, and corrected

The block P31-101 added to the index printed two counts no command over the named files returns. Re-run
first, before any edit, exactly as printed (`grep -c '^--- PASS'` from /opt/data/tmp/probe123):

    $ grep -c '^--- PASS' p3190_logs/p3190_MD_load_c8_r1.log   -> 0     (index printed 1)
    $ grep -c '^--- PASS' p3190_logs/p3190_MD_load_c8_r2.log   -> 0     (index printed 2)
    $ grep -c '^--- PASS' p3190_logs/p3190v2_MD_load_c8_r3.log -> 0
    $ grep -c '^--- PASS' p3190_logs/p3190v2_MD_load_c8_r4.log -> 1

The files that DO carry 1 and 2 are the two L1 already names:

    $ grep -c '^--- PASS' p3188_logs/p3188_MD_head_load_c8.log -> 1    RUN=8
    $ grep -c '^--- PASS' p3188_logs/q_HEAD_MD_load_c8_rep2.log -> 2    RUN=8

Independent confirmation that these are the right pair for the comment's figure, not merely files that
happen to contain the right numbers — `p3190_logs/kinds.py` labels the arms, and its rows are the ones
the comment's sentence describes:

    $ python3 p3190_logs/kinds.py | grep 'parent M-D load'
    parent M-D load head           8    1              7          0     0
    parent M-D load head rep2      8    2              6          0     0

Two readings are therefore true of *different* files: p3190 r1/r2 = 0 PASS (L1's finding, which stands),
p3188 pair = 1 and 2 (the comment's figure). The fix prints both sets with their paths, so neither claim
is left without the file it belongs to, and reconciles them against L1 in the same block.

What the index's L7 now says, and why the four later reps are kept: they draw 0/0/0/1 at the same mutant
arm, which is the comment's own argument that the PASS count on this protocol is a flaky meter. Printing
them keeps that visible instead of hiding a contradicting set behind a corrected one.

**Receipts re-run after the edit** (the printed lines are now these):

    $ grep -c '^--- PASS' p3188_logs/p3188_MD_head_load_c8.log  -> 1     (RUN=8)
    $ grep -c '^--- PASS' p3188_logs/q_HEAD_MD_load_c8_rep2.log  -> 2     (RUN=8)
    $ grep -c '^--- PASS' p3190_logs/p3190_MD_load_c8_r1.log     -> 0     (RUN=8)
    $ grep -c '^--- PASS' p3190_logs/p3190_MD_load_c8_r2.log     -> 0     (RUN=8)
    $ grep -c '^--- PASS' p3190_logs/p3190v2_MD_load_c8_r3.log   -> 0     (RUN=8)
    $ grep -c '^--- PASS' p3190_logs/p3190v2_MD_load_c8_r4.log   -> 1     (RUN=8)

Every other receipt in L1-L12 was also re-executed, in the printed form, from the same root. Full output
in §Receipt run; all match the index except the L7 pair fixed above.

---

## A2 — the dash/zero sentences, replaced with the measured description

Both sentences were false about the table, and both were miscounts of a distinction the same documents
state correctly in prose. Measured over the shipped index at e6aa4f8:

    $ git show e6aa4f8:P31_CITATION_INDEX.md | grep '^ANCHOR' | wc -l                        -> 41
    $ git show e6aa4f8:P31_CITATION_INDEX.md | grep '^ANCHOR' | awk -F'\t' '$4==0'  | wc -l   -> 0
    $ git show e6aa4f8:P31_CITATION_INDEX.md | grep '^ANCHOR' | awk -F'\t' '$4=="-"' | wc -l  -> 0
    $ git show e6aa4f8:P31_CITATION_INDEX.md | grep '^ANCHOR' | awk -F'\t' '{print $4}' | sort | uniq -c
         41 1
    $ git show e6aa4f8:P31_CITATION_INDEX.md | grep -c 'ANCHOR'                               -> 44

So: 44 lines contain ANCHOR (41 rows + 3 prose/format lines), 41 rows exist, **0 print a count of 0 and 0
carry a '-'** — all 41 expect exactly 1. Both sentences are now replaced:

- the index's *"Some rows print a count of 0 on purpose"* → states the measured census, names the 41/0/0
  numbers with the commands that produce them, and describes the two L1 zeros as **receipts outside the
  anchor set** — which is what they are: `grep -c '^--- PASS'` over the cited logs returning 0 IS the
  finding, and a receipt may be 0, 2 or a byte count while an anchor row may only be 1.
- the artefact's *"two of those 41 are '-'"* (§A1, above) → the same measured census, with the same
  commands, and the same "receipts outside the anchor set" description.

Neither sentence survives; `grep -c 'count of 0 on purpose'` and `grep -c "Two of those 41 are"` both
return 0 in the working tree (they return 1 each at e6aa4f8).

The 44-vs-41 gap is stated rather than left for a reader to trip over, because it is the same class of
near-miss that produced the original miscount: a count of *lines mentioning* a thing is not a count of
rows.

---

## A3 — what the 41 do NOT cover, and where the pin comes from

One sentence added to "How to use an anchor", in the index, at the point where the anchor method is
defined:

> the set verifies that each anchored sentence exists at the named revision; it does not verify that a
> receipt's number is true. Receipts are the half a reader must check by hand.

It is not a hedge. It is the sentence that would have caught L7: the anchor row for L7's claim
(`\(6 busy loops, that cell alone, -count=8\) it gave 1` -> 1) returned 1 the whole time the two receipt
counts under it were false, because an anchor checks text existence and nothing else. A machine-checked
anchor set can be complete and still govern a claim whose numbers are wrong, and 41/41 was true while L7
was false — that is exactly the gap this sentence closes.

**The pin is not in the receipts.** Measured across the six logs L1 and L7 name:

    $ cd /opt/data/tmp/probe123
    $ grep -cE '8f60907|0031a1f' p3188_logs/p3188_MD_head_load_c8.log    -> 0
    $ grep -cE '8f60907|0031a1f' p3188_logs/q_HEAD_MD_load_c8_rep2.log   -> 0
    $ grep -cE '8f60907|0031a1f' p3190_logs/p3190_MD_load_c8_r1.log      -> 0
    $ grep -cE '8f60907|0031a1f' p3190_logs/p3190_MD_load_c8_r2.log      -> 0
    $ grep -cE '8f60907|0031a1f' p3190_logs/p3190v2_MD_load_c8_r3.log    -> 0
    $ grep -cE '8f60907|0031a1f' p3190_logs/p3190v2_MD_load_c8_r4.log    -> 0

Widened to every log path the index names:

    $ grep -oE '[A-Za-z0-9_]+_logs/[A-Za-z0-9_.-]+\.log' P31_CITATION_INDEX.md | sort -u | wc -l -> 26
    $ (same grep -cE per path)                                                         -> 26 of 26 return 0

And the shipped comment does not carry a pin into a receipt either — it names no log at all:

    $ git -C /opt/data/tmp/probe123/wt-p3001 show a0e2d80:internal/server/relay_sec.go \
        | grep -cE 'p3190|p3188|_load_c8'   -> 0

The index now says all of this: every "at 8f60907" / "at 0031a1f" in it is taken from the records, not
from the receipts; a log identifies its arm by content (test name, timestamps, assertion kinds), not by a
pin string. This is the strongest honest statement available — no cited log can be made to carry the pin,
which is P31-103's own escalated design question, and it is left as a design question, not decided here.

---

## A4 — the census dated, and the authorship corrected

**Census.** The sentence said 5 and was true only of d710051, the revision it had been printed at, while
being read at a head where it was false. Three instruments, now dated:

    $ git ls-tree -r --name-only d710051 | grep -c '_CLOSE'   -> 5
    $ git ls-tree -r --name-only e6aa4f8 | grep -c '_CLOSE'   -> 7
    $ git ls-files | grep -c '_CLOSE'                         -> 7

The index states **5 at d710051, 7 at e6aa4f8** with the two additions named (P31-99_CLOSE.md,
P31-101_CLOSE.md), so the number is a dated observation instead of a present-tense claim that decays.

**The untracked-close sentence, corrected.** The phrase asserting the tracked sibling and the parent
close were the same bytes is deleted; the two documents are measured instead:

    $ git show e6aa4f8:P31-101_CLOSE.md | wc -c ; git show e6aa4f8:P31-101_CLOSE.md | wc -l
    3155
    56
    $ git show e6aa4f8:P31-101_CLOSE.md | grep -c '^## A[1-6]'   -> 0
    $ wc -c < /opt/data/tmp/probe123/P31/P31-101_CLOSE.md ; wc -l < /opt/data/tmp/probe123/P31/P31-101_CLOSE.md
    10269
    169
    $ grep -c '^## A[1-6]' /opt/data/tmp/probe123/P31/P31-101_CLOSE.md   -> 6
    $ git show e6aa4f8:P31-101_CLOSE.md | md5sum ; md5sum < /opt/data/tmp/probe123/P31/P31-101_CLOSE.md
    e3ca442a48da0dd1333190fef7debee9  -
    6e1a18b5f7dc8cf148510567965d5d10  -

3155 B / 56 lines / no A-sections (the unit's own close) against 10269 B / 169 lines / six A-sections
(the parent-authored document): 7114 B apart, and apart by content. The parent-authored document appears
in no commit:

    $ for c in 7af87c5 671c2b7 f385f9d 470ad63 e6aa4f8; do git show $c:P31-101_CLOSE.md | md5sum; done
    e3ca442a48da0dd1333190fef7debee9  -   (identical at all five)

**Authorship, corrected against the gate's inference.** P31-103 read 7af87c5 as the parent committing its
own close. The commit is 15:24:26; the parent-authored document's mtime is 15:39:11; the unit's last
commit is 470ad63 at 15:26:10. So the bytes in the commit predate the document by thirteen minutes and
carry the unit's own summary format, and the parent-authored document was written after the whole range.
The unit committed its own close to that path; the parent-authored close is a later untracked document.

One caveat stated rather than buried: `%an` is `user.email` on all seven commits in the range, i.e. one
committer identity for both roles, so authorship is argued from timestamp order and content shape — the
two instruments that do differ — not from the committer field. That is the honest reading of the evidence
available, and it does not require asserting who typed what.

---

## A5 — the convention, as (b), and this unit complying

**Stated: (b) — closes ship at a distinct parent path.** The unit's own close ships at
`P31-1NN_CLOSE.md`; a parent-authored close ships beside it at `P31-1NN_CLOSE_PARENT.md`. Neither path can
overwrite the other, both documents ship, and each is named for what it is.

Why (b) and not (a): (a) declares "from P31-102 onward" and records 100 and 101 as non-complying, which
leaves two units' parent-authored closes naming documents a reader cannot open — the defect the
convention exists to remove. (b) ships the same two files and removes the naming collision that caused
the error, because the child's summary occupying `P31-1NN_CLOSE.md` stops being a collision once the
parent's document has its own name.

**This unit complies in the same commit that declares it:**

    P31-104_RECORDS.md                      this artefact
    P31-104_CLOSE.md                        this unit's own close (the P31-1NN_CLOSE.md shape)
    P31-104_UNIT.json                       this unit's record
    P31-101_CLOSE_PARENT.md                 P31-101's parent-authored close, shipped now (10269 B)

`P31-104_CLOSE_PARENT.md` is deliberately NOT created by this unit: it is the parent-authored document,
and writing it here would be the same defect as a unit closing another unit — an invented document
asserting a reviewer's view the reviewer never took. The path is reserved and named by the convention;
the parent fills it. What this unit owes under (b) is that its own close ships at the unit path and can
never be overwritten by the parent's document, which the distinct paths guarantee.

The last line is the repair the convention owes the previous unit: P31-101's parent document has been
untracked since it was written, and under (b) it has a path that does not collide with the tracked
3155 B file. It is shipped byte-for-byte as authored — not rewritten, not merged with the tracked close —
so both documents survive and each is named for what it is.

Two instances are recorded as still non-compliant rather than quietly fixed, because re-tracking
another unit's documents is that unit's booking:

- P31-99: `close_artefact` points at `/opt/data/tmp/probe123/P31/P31-99_CLOSE.md` while the tracked
  close carries the same bytes and md5 (d9dd4cbb, 7409 B both) — the file ships, the field still points
  out of the repo.
- P31-100: parent-authored close, 7755 B, tracked nowhere.

---

## A6 — the arithmetic: commit_total sums, line 30 runs, A4 md5s in one form

**commit_total.** The record listed 9 files and omitted P31-101_UNIT.json (92/0), so a consumer summing
the enumeration got 1367/176 against the stated 1459/176. The total was always right; the enumeration was
not. Fixed by adding the missing row, with a note recording the defect rather than leaving the JSON
silently different:

    $ git diff --numstat d710051..671c2b7 | awk '{a+=$1;r+=$2;n++} END {print "files="n" "a"/"r}'
    files=10 1459/176
    $ git diff --numstat d710051..671c2b7 -- P31-101_UNIT.json
    92	0	P31-101_UNIT.json
    $ (sum over the record's own files list, same diff)
    enumeration sums to: 1459 / 176

**Index line 30.** The elided `grep -v ...` is replaced with a command that runs. The elision also hid an
off-by-one, measured:

    $ git show a1c63fc:P31-91_PROSE.md | grep '^| ' | grep -v -e '^| figure' -e '^|---' | wc -l  -> 14
    $ grep '^| ' P31-91_PROSE.md | grep -v -e '^| figure' -e '^|---' | wc -l                    -> 14
    $ grep -c '^| ' P31-91_PROSE.md                                                             -> 15

`grep -c '^| '` alone returns 15, because the header row `| figure |` also begins with a pipe; the 14 is
the data-row count after the two exclusions. A version of the elided line that kept `grep -c` would have
printed 15 where the line claimed 14 — the elision concealed the reason the two numbers differ.

**A4 md5s, one instrument.** Before and after, same command, differing only in the revision:

    $ for u in P31-95 P31-96 P31-97; do git show d710051:${u}_UNIT.json | python3 -c 'import json,sys;print(json.load(sys.stdin)["record_correction"])' | md5sum; done
    f93eddd1dfdfd9fb6529dc738c059f0d  -
    f93eddd1dfdfd9fb6529dc738c059f0d  -
    f93eddd1dfdfd9fb6529dc738c059f0d  -
    $ for u in P31-95 P31-96 P31-97; do git show e6aa4f8:${u}_UNIT.json | python3 -c 'import json,sys;print(json.load(sys.stdin)["record_correction"])' | md5sum; done
    1f29858119a705ab2eb0eabb7fc3a909  -
    dd08c6755f388da5927c22c8b5bd9f02  -
    b4ce722f1451459fcbec987299d175d3  -

The brief's f93eddd1 does reproduce — with `print()`, the newline included — and it is the before-value.
The artefact's old "before" (1d141c0e) and the index's old after-values (5877fcc3 / 644531dd / 49622f08)
were the `end=""` form. Both forms reproduce; the old text mixed them and then called the one it had not
used unreproducible. Corrected in §A4 of the artefact, which now prints one form per role and names it.

---

## Blob identity — the object edited is the object that ships

Before any edit, the three files this unit changes were compared to their shipped blobs at e6aa4f8:

    $ md5sum P31_CITATION_INDEX.md P31-101_RECORDS.md P31-101_UNIT.json
    48c22ef4185ddba525574a8559137479  P31_CITATION_INDEX.md
    e0e55059b7bda4a566c10a58d0b8a37d  P31-101_RECORDS.md
    3bbe6580a0aaf9d428c63d489b342925  P31-101_UNIT.json
    $ git show e6aa4f8:P31_CITATION_INDEX.md | md5sum   -> 48c22ef4185ddba525574a8559137479
    $ git show e6aa4f8:P31-101_RECORDS.md  | md5sum    -> e0e55059b7bda4a566c10a58d0b8a37d
    $ git show e6aa4f8:P31-101_UNIT.json   | md5sum    -> 3bbe6580a0aaf9d428c63d489b342925

Working tree == shipped blob for all three, so the files edited are the files that ship. After the edits,
`git status --porcelain` names exactly the files this unit intends and no others; the commit at the head
of this unit is the shipped blob (see the end block's head sha). The product tree was never opened for
write: every product read in this unit is `git show a0e2d80:...` from wt-p3001, which stays at a0e2d80.

---

## Receipt run — every receipt in L1-L12, in the printed form

Executed from /opt/data/tmp/probe123 (receipt root), and in the docs repo for the `git show` receipts.
Counts in parentheses are what the index printed at e6aa4f8; a mismatch is called out inline.

    L1   p3190 r1 0 | p3190 r2 0 | p3188_MD_head_load_c8 1 | q_HEAD_MD_load_c8_rep2 2      (all match)
    L2   unescaped pipes RC=1 / 0 bytes; -nE RC=0, one hit at :562                           (match)
    L3   quiet_c8 7 | focus38_quiet 38 | v2_CONTROL_quiet_c8 8 | kinds.py: CTRL quiet 8/8, ORPHAN 0   (match)
    L4   wt-p3001 relay_sec.go present; the other two roots absent                            (match)
    L5   '"head_sha_resolved": false' 0,0,0 | '"head_sha_resolved_in_this_repo": false' 1,1,1 | 0 product diff
         | 1/1 + 10/3 = 11/4 | cat-file in docs repo fatal, in wt-p3001 commit | ls-files 0     (match)
    L6   focus38 38 | quiet_c8 7 | CONTROL quiet 8                                            (match)
    L7   p3190 r1 0 (printed 1) | r2 0 (printed 2) | r3 0 | r4 1 | p3188 pair 1 and 2   MISMATCH, fixed
    L8   CTRL load 7,7,6,7 | parent 5, NOROW 3 | kinds.py ORPHAN 0 of 32 vs 28 of 32           (match)
    L9   BASE_CONTROL 7 | BASE_MD 0 | rep2 1 | rep3 1                                         (match)
    L10  q4 37 | p3188 36 + FAIL TestP3184_DowngradeRaceDropsRecord (9.35s)                    (match)
    L11  MA 38 | ME PASS 21 / FAIL 17 | CONTROL 38                                             (match)
    L12  RUN 37 | PASS 21 | FAIL 16 | distinct names 37 | six-pattern 1, five-pattern 1
         | MF 21 | MG 21 | MD focus 38                                                         (match)

Prose receipts also re-run: P31-91 rows at a1c63fc 14 (the pipe-line count is 15 — the header row, which
is why line 30's form had to change); `git ls-files | grep -c 'relay_sec'` 0; `\.go$` 0; `P31` in
wt-p3001 0; `CITATION_INDEX` in relay_sec.go 0; the two worked anchor greps 1 and 1; "the other fourteen
rows" 1; P31-91 data rows at d710051 14.

Nothing above is a suite result and no suite was run: no executable byte differs anywhere in this unit's
diff (docs-only, wt-p3001 at a0e2d80, porcelain 0), so there is no green line to produce and none is
claimed. `git -C wt-p3001 diff --numstat dbaaa20..a0e2d80` = `2 0 internal/server/relay_sec.go`, two
comment lines predating every unit in this chain.

Anchor checker re-run after the edits: `rows=41 failing=0` — the index's own machine-checkable set still
passes, which is the point made in A3: it passed while L7 was false, and it passes now that L7 is fixed.
It was never going to catch this class of defect.

## Suite

NOT RUN, none owed, no green line. Docs-only diff; no executable byte differs.

## Open items

1. **Product-authorised unit, booked already**: the `:1617` abort citation in relay_sec.go's comment
   (P31-103 fix-list item 4), beside the existing relay_sec.go -> index pointer item. Not attempted here.
2. P31-99's `close_artefact` field still names a /tmp path (tracked file carries the same bytes).
3. P31-100's parent-authored close (7755 B) remains tracked nowhere; under convention (b) its path is
   `P31-100_CLOSE_PARENT.md` when that unit's chain amends it.
4. P31-93_CORRECTIONS.md:68 "fourteen" should read "thirteen" — recorded, not edited in place.
5. Policy, with the requester: blind carry-under-`require`; A3 cleartext identity-selection under
   agent-sec OFF. Still undecided and not decided here.
6. P31-102 (unit_record.py) is parent-owned; not touched.

---

reviewed_by: null (awaiting the next gate)
verdict: NEEDS-REVIEW
verdict_sha_of_head: a0e2d803e2a3665caeec44775e6e0fc456aff1a7
