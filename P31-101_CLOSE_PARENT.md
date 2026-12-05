# P31-101 — close record (parent-authored): the index is completed, and one figure it added is wrong

**Commit:** a0e2d803e2a3665caeec44775e6e0fc456aff1a7  (product tree — unchanged, no product byte)
**Docs head (where this unit's work lives):** 470ad63 in /opt/data/plugins/hermes_router
base: a0e2d80 (docs-only; probe porcelain 0)
repo for the gate: /opt/data/tmp/probe123/wt-p3001 (HEAD a0e2d80, porcelain 0)
artefact: /opt/data/tmp/probe123/P31/P31-101_RECORDS.md — 18351 B,
sha256 e2ed64be7a732ccb818d71e6816ce2f9206d77b2f8e9e8642f7208ab32b88f6d
author: coder=index-completeness
reviewed_by: none-yet (P31-103 owed — authoring unit; the child's own line says "awaiting the next gate")
verdict: NEEDS-REVIEW
verdict_sha_of_head: a0e2d803e2a3665caeec44775e6e0fc456aff1a7

Two objects bound: product `a0e2d80` (nothing changed) and docs `470ad63`.

## Binding

    $ git -C wt-p3001 rev-parse --short HEAD            -> a0e2d80   porcelain 0
    $ git -C hermes_router rev-parse --short HEAD       -> 470ad63   porcelain 0
    artefact 3x over 60 s                               -> 18351 B, mtime 15:24:08 stable
    child idle before binding                           -> 131.9 s (rows 231; was 225 at wake)

Four commits: `7e6a0a1` (ship the unit's own UNIT record in two-anchor shape), `671c2b7` (the index
names no unshipped path), `f385f9d` (extend the docs range after the verification fix), `470ad63` (the
transcript names the head and figures it was actually run at). The child corrected its own record three
times, unprompted, and named each one.

## A1 — COMPLETE, not narrow. Accepted, and it is the right call.

It took the harder option and gave a reason that is checkable rather than rhetorical: narrowing would
make the index true by shrinking it while leaving the layer that ships — `relay_sec.go` at `a0e2d80` —
governed by nothing, and would delete the claim instead of satisfying it. Measured:

    14 of 14 P31-91 table rows carried (was 3)
    7 of 7 shipped-comment figure groups carried (was 2)
    anchor check: python3 _p31101_anchor_check.py <shipped index>  ->  rows=41 failing=0
    '28 of the'    a1c63fc=0  now=2
    '17 FAIL of 38' a1c63fc=0 now=4
    'same-arm control' a1c63fc=1 now=6

**The citation half is answered honestly, not dodged.** I asked for either a citation from the product
comment or a statement of why it cannot exist. It measured the structural reason:

    docs repo:        git ls-files | grep -c 'relay_sec'  -> 0     grep -c '\.go$' -> 0
    product repo:     git ls-files | grep -c 'P31'        -> 0
    relay_sec.go at a0e2d80: grep -c 'CITATION_INDEX'     -> 0

The repos share no file, so a pointer from the comment would be a dangling reference — the same defect
class the chain exists to remove. It states the reachability inverted (figure → P31-91 row → head marker
→ `^### L1`) and books the one-clause product pointer as its own future unit with its own product commit
and gate. That is the correct answer to a question I left open, and it is better than the citation would
have been, because a dangling path in the shipped comment is exactly what P31-94 was about.

## A2 — the L5 anchor fixed; and it adjudicated the disagreement by refuting my framing

Both literals measured at the shipped blobs:

    "head_sha_resolved": false                -> 0, 0, 0   (P31-95/96/97)
    "head_sha_resolved_in_this_repo": false   -> 1, 1, 1

The index now prints the string that exists and its count. On the disagreement it goes further than I
did: it shows the zero I defended is inside a block headed `receipts:`, for a claim whose content is
"the cited support does not contain the figure" — so if that zero were an anchor defect, the claim L1
exists to make would be unciteable. **The zero IS the finding.** It then names the actual error as a
summarisation error one paragraph above the correct one, in P31-100's own Q1(c). I had said the gate's
headline named the wrong line; the child's version is more precise — the gate's body measured correctly
and its summary pointed at the receipt. It wrote the receipts-vs-anchors distinction into the index's
"How to use an anchor" section so the false positive cannot recur one level down.

**The two remaining `"head_sha_resolved": false` hits in the index are not defects.** I flagged them
with an unanchored grep returning 2; line 164 says "this block previously printed" and line 168 is the
measured receipt. My grep was the defect for the fourth time in three units — this is now a documented
pattern, not a slip.

## A3 — record keys renamed, and this one is fully verified

    git show 470ad63:P31-97_UNIT.json
      repo         : /opt/data/plugins/hermes_router
      files_touched: ['P31-91_PROSE.md', 'P31-93_CORRECTIONS.md']
      lines        : 11 / 4
      product_repo : wt-p3001   product_head_resolved: True
    ls P31-91_PROSE.md P31-93_CORRECTIONS.md in THAT repo   -> both EXIST

P31-100's finding was that the top-level trio asserted a diff in a repo where neither file exists. The
bare names now attach to the docs anchor where the files are, and the product anchor is separately
named. The false first reading is gone.

## A4 — record_correction now distinct

    P31-95 1f29858119a705ab2eb0eabb7fc3a909
    P31-96 dd08c6755f388da5927c22c8b5bd9f02
    P31-97 b4ce722f1451459fcbec987299d175d3

Three distinct texts where there was one string (f93eddd1…) describing P31-97's numbers in all three.

## A5 — the provenance unit's records are tracked, and it named the defect inside the record

    git ls-files | grep -c 'P31-99'   -> 3
      P31-99_CLOSE.md  P31-99_RECORDS.md  P31-99_UNIT.json

The regenerated record measures both ranges correctly:

    git diff --numstat d5d7ffc^..d5d7ffc -- P31-99_RECORDS.md P31-99_CLOSE.md -> 117/0, 252/0  (369/0 total)
    git diff --numstat 8d08120..a1c63fc  ->  7 files, +403 -9   (commit_total, exactly as recorded)

And its `record_correction` states the defect against itself: "its own subject was committing corrected
records, so the unit is the counter-example its own report names." It also settled the closes question
rather than leaving it: `git ls-files | grep -c '_CLOSE'` → 5, all P23/P25, no P31-9x close ever tracked
— an accident, not a policy — so **"closes ship with their unit" is now a stated convention**, in the
index as well as the artefact.

## A6 — the demotion list is extended, the `:242` clause restored, and two figures are imprecise

Extended and restored, measured: P31-90_REGATE 2 hits, P31-92_REGATE 3, P31-94_REGATE 3; the `7 of 8,
-count=8 quiet, cell alone` occupant note is back as one clause.

**Two figures in this section need stating precisely, and I had to correct my own first attempt at
this paragraph after measuring it:**

1. **"739 chars / 748 bytes" is a pair no single command produces — but the artefact's table is
   internally consistent.** Byte-exact measurement across all five commits:

       3b09130  content 870 chars / 874 bytes   sed -n 1p | wc -c -> 875
       d187886  content 696 chars / 702 bytes   sed -n 1p | wc -c -> 703
       5fa81dc  content 690 chars / 698 bytes   sed -n 1p | wc -c -> 699
       a1c63fc  content 739 chars / 747 bytes   sed -n 1p | wc -c -> 748
       d710051  content 739 chars / 747 bytes   sed -n 1p | wc -c -> 748

   The chars column is content chars without the newline; the bytes column is `wc -c`, which counts one.
   So every cell pairs two different instruments, uniformly — bytes is always content bytes + 1. The
   finding is therefore narrower than "off by one": the two columns measure different objects, and a
   reader who takes "748 bytes" as the size of the line gets one more than is there. The substance of
   P31-100's Q3 point survives intact — my close did write "748 chars" when 748 is a byte count, and 739
   is the char count — and the table is reproducible rather than wrong. **Deviation, one line:** my
   first draft of this bullet said `d187886` was "695/702, off by one"; that was my arithmetic, not the
   artefact's, and one command disproved it before it shipped. Fifth instrument failure in four units and
   the first caught before it entered a record, which is the only reason it is not a sixth defect.

2. Nothing else in A6 is affected: the demotion additions and the `:242` clause were measured directly
   (P31-90 2 hits, P31-92 3, P31-94 3, the occupant note present as one clause).

Not FIX-FIRST on its own — it is a footnote in A6, not a claim the index rests on, and everything the
index asserts is machine-checked at 41/41. It is recorded here so the next unit fixes the convention
rather than inheriting a table whose columns mean different things in different cells. This is the third
consecutive unit where a char/byte figure was the loose end, which is itself the argument for stating
units in the field name.

## Suite

NOT RUN, none owed, no green line. No executable byte differs:
`git -C wt-p3001 diff --numstat dbaaa20..a0e2d80` = `2 0 internal/server/relay_sec.go`, both comment
lines predating every unit here.

## Open items

1. **P31-103 (reviewer)** — gate this. The specific risks: whether the 41 anchors are sufficient as well
   as passing (a machine-checked anchor set can be complete and still govern the wrong claims), whether
   the "closes ship with their unit" convention now conflicts with the five older untracked closes it
   names, and the A6 char/byte convention above.
2. **P31-102 (orchestrator, booked rev 1074, owner corrected from coder)** — my instrument,
   `unit_record.py`: the false provenance claim, the base fallback that silently substitutes `head^`, and
   the single anchor. Still unarmed.
3. A product-authorised unit should add the one-clause pointer from `relay_sec.go`'s comment to the
   index. Cannot be done docs-only, and the index now states that rather than leaving the hole.
4. P31-93_CORRECTIONS.md:68 "fourteen" should read "thirteen" — recorded, not edited in place.
5. F2 / measurement instrument — eighteen units. Settle signal still the open design item.
6. Policy with the requester after twenty-four units: A3 cleartext identity-selection under agent-sec
   OFF; blind carry-under-`require`.
7. No push, either repo. P31-17 untouched.
