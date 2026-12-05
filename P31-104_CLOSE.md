# P31-104 — CLOSE

unit: P31-104 (coder=index-receipt-repair)
docs home: /opt/data/plugins/hermes_router
graded at: e6aa4f8 (docs head when the unit started)
product head: a0e2d803e2a3665caeec44775e6e0fc456aff1a7 (wt-p3001, porcelain 0, base == head)
subject: the index's L7 receipts re-run and corrected; the dash/zero sentences replaced with the measured
  census; what the 41 do not cover; census dated, authorship corrected, convention chosen; arithmetic.
artefact: P31-104_RECORDS.md (this repo) / /opt/data/tmp/probe123/P31/P31-104_RECORDS.md (working copy)
suite: NOT RUN, none owed — docs-only, no executable byte differs

## What changed, by the seven brief items

    A1  L7's receipts re-run in the printed form -> r1 0, r2 0 (index printed 1 and 2); the 1 and 2
        belong to p3188_MD_head_load_c8.log and q_HEAD_MD_load_c8_rep2.log, now printed from those
        files, reconciled with L1 in the same block, four later reps kept and labelled.
    A2  "Some rows print a count of 0 on purpose" and "two of those 41 are '-'" -> replaced with the
        measured census: 41 rows, all expecting 1; 0 rows expect 0; 0 carry a dash; the two L1 zeros
        described as receipts outside the anchor set.
    A3  One sentence added to "How to use an anchor": the set verifies each anchored sentence exists at
        the named revision, not that a receipt's number is true. Plus the pin statement: 0 hits for
        8f60907|0031a1f across all six named logs, 26 of 26 on a wider sweep, and the comment names no
        log at all.
    A4  Census dated: 5 at d710051, 7 at e6aa4f8. The sameness claim vs P31-101_CLOSE.md deleted; two
        documents measured (3155 B / 56 lines / 0 A-sections vs 10269 B / 169 lines / 6). Authorship
        corrected: 7af87c5 at 15:24:26 predates the parent document's 15:39:11 mtime by thirteen
        minutes; the unit committed its own close; the parent document is in no commit.
    A5  Convention stated as (b): unit close at P31-1NN_CLOSE.md, parent-authored close at
        P31-1NN_CLOSE_PARENT.md. This unit complies; P31-101_CLOSE_PARENT.md ships now.
    A6  commit_total enumerates 10 files and sums to 1459/176; index line 30 replaced with a command
        that runs and prints 14 (and the elision had hidden that grep -c alone prints 15); A4 md5s
        printed before/after with one instrument, and f93eddd1 is recorded as reproducing.
    Not done, by the brief's edges: no product code (the :1617 citation is a separate booked unit), no
    historical gate or close edited in place, no suite run, no policy question decided, no push.

## Verification

    $ python3 /opt/data/tmp/probe123/P31/_p31101_anchor_check.py P31_CITATION_INDEX.md
    rows=41 failing=0
    $ git diff --numstat d710051..671c2b7 | awk '{a+=$1;r+=$2;n++}END{print "files="n" "a"/"r}'
    files=10 1459/176
    $ git show a1c63fc:P31-91_PROSE.md | grep '^| ' | grep -v -e '^| figure' -e '^|---' | wc -l
    14
    $ git -C /opt/data/tmp/probe123/wt-p3001 rev-parse --short HEAD ; git -C ... status --porcelain | wc -l
    a0e2d80
    0

The artefact's §Receipt run is the full transcript of every receipt in L1-L12 re-executed; one mismatch
found (L7) and fixed, everything else matching what the index prints. The anchor set passing is not
evidence the receipts are true — that is A3's point, and it passed at 41/41 while L7 was false.

## Open items

1. Product-authorised unit (booked): the :1617 abort citation in relay_sec.go's comment, beside the
   existing relay_sec.go -> index pointer item. Not attempted.
2. P31-99's close_artefact still names a /tmp path (tracked file carries the same bytes).
3. P31-100's parent-authored close (7755 B) tracked nowhere; path reserved under (b).
4. P31-93_CORRECTIONS.md:68 "fourteen" -> "thirteen", recorded not edited.
5. Policy with the requester: blind carry-under-`require`; A3 cleartext identity-selection under
   agent-sec OFF. Undecided, not decided here.
6. P31-102 (unit_record.py) parent-owned, untouched.

## Convention compliance

Under (b), declared in this commit: this close ships at P31-104_CLOSE.md (the unit path). The
parent-authored close for this unit belongs at P31-104_CLOSE_PARENT.md and is not written here — writing
it would be a unit closing in a reviewer's voice.

---

reviewed_by: null (awaiting the next gate)
verdict: NEEDS-REVIEW
verdict_sha_of_head: a0e2d803e2a3665caeec44775e6e0fc456aff1a7
