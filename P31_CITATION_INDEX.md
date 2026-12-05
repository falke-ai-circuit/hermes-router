# P31_CITATION_INDEX — the live authority for every figure in the shipped mutation comment and the P31-9x record chain

owner: coder=index-completeness
created: 2026-12-05 (P31-99)
scope completed: 2026-12-05 (P31-101) — decision COMPLETE, not NARROW; see §SCOPE DECLARATION
canonical: /opt/data/tmp/probe123/P31/P31_CITATION_INDEX.md (a symlink to the tracked file)
committed as: P31_CITATION_INDEX.md in /opt/data/plugins/hermes_router (where the records it governs ship)
product head under discussion: a0e2d803e2a3665caeec44775e6e0fc456aff1a7 (wt-p3001, porcelain 0)

## SCOPE DECLARATION — read this before any older record

**As of 2026-12-05 no line number in any P31-9x record is live: P31-89_PROSE.md, P31-90_REGATE.md,
P31-91_PROSE.md, P31-92_REGATE.md, P31-93_CORRECTIONS.md, P31-94_REGATE.md, P31-95_CORRECTIONS.md,
P31-96_REGATE.md, P31-97_MARKERS.md, P31-98_REGATE.md, P31-99_RECORDS.md, P31-100_REGATE.md and every
P31-9x_CLOSE.md are historical documents; their line addresses record where a thing was when the line was
written, and this index is the only file whose claims are current. Read them for provenance, cite this
index for truth.**

A line number is not a citation. A citation is (claim, receipt, content anchor) and this file is where
those live. Every marker written from here on points at an anchor in this file, not at a number in
another document.

### What this index covers, stated as a count (P31-101)

P31-91_PROSE.md's figure table has 14 data rows. At a1c63fc this index carried **3 of 14**. It now
carries **14 of 14**, plus the shipped product comment's figure groups at a0e2d80 that the table only
partly reaches (L6 — L12), plus the receipt roots (L4) and the unit records (L5).

    $ git show a1c63fc:P31-91_PROSE.md | grep '^| ' | grep -v -e '^| figure' -e '^|---' | wc -l   -> 14
    $ grep '^| ' P31-91_PROSE.md | grep -v -e '^| figure' -e '^|---' | wc -l                          -> 14

The second command replaces the elided `grep -c '^| ' P31-91_PROSE.md | grep -v ...` that stood here
until P31-104: it could not be run as printed, and the elision hid an off-by-one — `grep -c '^| '` on
that file returns **15**, because the header row `| figure |` also begins with a pipe. The 14 is the
data-row count after the same two exclusions the first command applies, and both forms now run and
print it.

The title claims the shipped comment and the record chain, and it now carries both. It does NOT claim
any figure outside the two arms this chain measured at 8f60907 / 0031a1f, and it does not claim a suite
result: no executable byte differs anywhere in this chain, so there is no suite figure to be authority
for.

### Why the product layer cannot cite this file, stated rather than left as a hole

P31-100's Q1(b) asked for a citation *from* relay_sec.go's comment *to* this index, or a statement of
why that is impossible. It is impossible inside this chain's edges, and the reason is structural:

    $ cd /opt/data/plugins/hermes_router && git ls-files | grep -c 'relay_sec'   -> 0
    $ cd /opt/data/plugins/hermes_router && git ls-files | grep -c '\.go$'       -> 0
    $ cd /opt/data/tmp/probe123/wt-p3001 && git ls-files | grep -c 'P31'         -> 0

The two repos share no file. A pointer from the comment to `P31_CITATION_INDEX.md` would name a path
that does not exist in the tree the comment compiles in, so the comment would gain a dangling
reference — the exact defect class (a citation whose target a reader cannot resolve) this chain has
spent eight units removing. The pointer would also be a product byte: `grep -c 'CITATION_INDEX'
internal/server/relay_sec.go` -> 0 today, and adding one is a product commit, outside this unit's hard
edge ("no product code") and outside every docs-only unit's scope since dbaaa20.

So the reachability is inverted, and is stated here instead: **the comment is the governed layer; this
index is reachable from it by name only through the records, and the records cite it by anchor.** A
maintenance engineer reading the comment reads figures that are all adjudicated in L6 — L12 below; the
route from any one of them to this file is: figure -> its row in P31-91_PROSE.md (anchored) -> the
marker at that file's head -> `^### L1` here. What the comment cannot do is carry the last hop itself.
If a future unit is authorised to touch the product tree, the one-clause fix is a single comment line
naming this file and its L6-L12 range — one comment byte, and it must be its own unit with its own
product commit and its own gate.

## How to use an anchor

Each anchor below is a literal string that `grep -c` returns exactly 1 for, in the named file, **at the
revision named**, and the proof column prints the command and the count that was measured. That is the
whole of what an anchor asserts, and it is worth stating what it does not assert: **the set verifies that
each anchored sentence exists at the named revision; it does not verify that a receipt's number is true.**
Receipts are the half a reader must check by hand — every `grep -c '^--- PASS'` line below is a count over
a log, and no anchor row covers it. P31-104 re-ran all of them and found the reason this sentence is
needed: L7 carried two counts that no command over the named files returned (see L7).

Corrected census, measured over the shipped index at e6aa4f8 — the sentences that stood here until
P31-104 said *"some rows print a count of 0 on purpose"*, and P31-101_RECORDS.md §A1 said *"two of those
41 are '-'"*. Both are miscounts of a real distinction, and the distinction is the one below, not a row
count:

    $ git show e6aa4f8:P31_CITATION_INDEX.md | grep '^ANCHOR' | wc -l                          -> 41
    $ git show e6aa4f8:P31_CITATION_INDEX.md | grep '^ANCHOR' | awk -F'\t' '$4==0'  | wc -l     -> 0
    $ git show e6aa4f8:P31_CITATION_INDEX.md | grep '^ANCHOR' | awk -F'\t' '$4=="-"' | wc -l    -> 0
    $ git show e6aa4f8:P31_CITATION_INDEX.md | grep '^ANCHOR' | awk -F'\t' '{print $4}' \
        | sort | uniq -c                                                                        -> 41 1
    $ git show e6aa4f8:P31_CITATION_INDEX.md | grep -c 'ANCHOR'                                 -> 44

**0 of the 41 anchor rows print a count of 0, and 0 carry a `-` in the count field: every one of the 41
expects exactly 1.** (44 is the count of lines containing the word ANCHOR — the 41 rows plus three
prose/format lines that name them.) The two zeros are therefore not "rows that print 0 on purpose" and
not dashes: they are **receipts outside the anchor set** — L1's `grep -c '^--- PASS'` over
p3190_MD_load_c8_r1/r2 returns 0 and 0, and that 0 is the finding L1 exists to record (the P31-91 row
cited support that did not contain its figure). A receipt may be 0, 2, or a byte count; an anchor row
may only be 1. That is the adjudication in P31-101_RECORDS.md §A2, restated here in the form the table
actually takes.

**Read the census block's own zeros correctly:** a loose `grep ANCHOR | grep '\-> *0'` over this block
returns exactly **2**, and both hits are the census receipts themselves — the `awk $4==0` and
`awk $4=="-"` lines above, whose *result* is 0 because no row prints 0 — not two anchor rows that print
0. 0 is the census's answer quoted back as the receipt; a row printing 0 is the thing the census proves
does not exist. P31-104's gate ran that loose grep, got 2, and read it as "the false sentence survives";
P31-105 reproduced the grep and the two hits before adding this sentence. The `ANCHOR`-line count is
reproducible per revision: **44 at e6aa4f8, 50 at the commit this paragraph was written into, 52 in the
file P31-105 commits** (this clause itself contains the word twice). The 41 anchor rows, the 0 that print
0 and the 0 that carry a `-` are the same in all three — only prose changed.

**And the pin is not in any log.** Every "at 8f60907" / "at 0031a1f" in this index is taken from the
records, not from the receipts: no cited log contains either pin string.

    $ cd /opt/data/tmp/probe123 && grep -cE '8f60907|0031a1f' p3188_logs/p3188_MD_head_load_c8.log \
        p3188_logs/q_HEAD_MD_load_c8_rep2.log p3190_logs/p3190_MD_load_c8_r1.log \
        p3190_logs/p3190_MD_load_c8_r2.log p3190_logs/p3190v2_MD_load_c8_r3.log \
        p3190_logs/p3190v2_MD_load_c8_r4.log
    0
    0
    0
    0
    0
    0
    (swept wider, over all 26 distinct log paths this index names: 26 of 26 return 0)

The shipped comment does not carry the pin into the receipts either — it names no log at all:
`git -C /opt/data/tmp/probe123/wt-p3001 show a0e2d80:internal/server/relay_sec.go | grep -cE
'p3190|p3188|_load_c8'` -> 0. So the pin is a claim about the run, sourced from the records that
accompanied it, and a log identifies its arm by content (test name, timestamps, assertion kinds) rather
than by a pin string. This index says so rather than implying the receipts carry what they do not.

A reader resolves a claim by grepping the anchor; the line number it lands on is an output of grep,
never an input to a citation. The `ANCHOR` rows at the foot of this file are machine-checkable and
were checked row by row before this file was committed: 41 rows, 41 returned their expected count, 0
failing. The check is reproducible without any script this repo does not ship — every row is
tab-separated and ends in the literal, so the count a row asserts can be re-derived directly:

    $ git show d710051:P31-91_PROSE.md | grep -c -- '^| 1 of 8, 2 of 8 PASS under load'   -> 1
    $ git -C /opt/data/tmp/probe123/wt-p3001 show a0e2d80:internal/server/relay_sec.go \
        | grep -c -- 'same-arm control, unmutated, same protocol -> 8 of 8 PASS'          -> 1

The full run (41/41) is recorded verbatim in P31-101_RECORDS.md §Verification. A checker that lived
only in a scratch directory would be the same defect as a marker pointing at a /tmp copy, so the rows
are the artefact and the run is the receipt.

## Live claims

### L1 — the superseded load receipt (P31-91_PROSE.md row 3, corrected by P31-93)

claim: The P31-91 table row `1 of 8, 2 of 8 PASS under load` cites p3190_MD_load_c8_r1/r2, and those
logs contain PASS=0 and PASS=0 — the cited support does not contain the figure. The true receipts are
p3188_MD_head_load_c8.log (PASS=1) and q_HEAD_MD_load_c8_rep2.log (PASS=2).

receipts:
    $ grep -c '^--- PASS' p3190_logs/p3190_MD_load_c8_r1.log   -> 0     (receipt RESULT: the defect)
    $ grep -c '^--- PASS' p3190_logs/p3190_MD_load_c8_r2.log   -> 0     (receipt RESULT: the defect)
    $ grep -c '^--- PASS' p3188_logs/p3188_MD_head_load_c8.log -> 1
    $ grep -c '^--- PASS' p3188_logs/q_HEAD_MD_load_c8_rep2.log -> 2
    (receipt root: /opt/data/tmp/probe123/)

content anchor (row):     `^| 1 of 8, 2 of 8 PASS under load`      in P31-91_PROSE.md   -> grep -c = 1
content anchor (marker):  `^\[SUPERSEDED RECEIPT\]`                in P31-91_PROSE.md   -> grep -c = 1
replacement row:          `CORRECTED ROW`                          in P31-93_CORRECTIONS.md -> grep -c = 1

### L2 — the BRE/-nE grep (the claim P31-95/P31-97 repaired)

claim: The grep printed with UNESCAPED pipes over the shipped comment returns RC=1 and 0 bytes; the
`-nE` form returns RC=0 and exactly one hit, at internal/server/relay_sec.go:562, and that hit is
legitimate documentation of base-pin instability (37 of 37 in one run, 36 PASS + 1 FAIL in the next,
same pin, same command). The `:562` here is a line number inside a commit-pinned product file, which is
the one kind of address in this chain that has never needed repair.

receipts:
    $ cd /opt/data/tmp/probe123/wt-p3001
    $ git show a0e2d80:internal/server/relay_sec.go | grep 'of 37|16 of 21|37 of 37' >/tmp/o1; echo RC=$?; wc -c </tmp/o1
    RC=1
    0
    $ git show a0e2d80:internal/server/relay_sec.go | grep -nE 'of 37|16 of 21|37 of 37'; echo RC=$?
    562:  // either: -count=1 quiet over its 37-cell set gave 37 of 37 PASS in one run
    RC=0

content anchors:
    `BROKEN COMMAND — DO NOT RUN AS WRITTEN`   in P31-93_CORRECTIONS.md -> grep -c = 1
    `^## CORRECTION — P31-95`                  in P31-93_CORRECTIONS.md -> grep -c = 1
    `either: -count=1 quiet over its 37-cell set` in relay_sec.go @ a0e2d80 -> grep -c = 1

The heading `## CORRECTION — P31-95` still embeds the string ":142" in its own title. That is disclosed
and tolerated: the heading is findable as `^## CORRECTION`, and the count for that pattern is 1 because
the only other heading in the file begins `## RECEIPT ROOTS`.

### L3 — the quiet-arm control (P31-93 CORRECTION 2)

claim: the comment's 7-of-8 quiet-cell figure carries its own same-arm control — 8 of 8, and zero
ORPHANED RECORD / LOCKOUT / VIABLE-STATE INVARIANT BROKEN in that control — and the mutation's
38-of-38 focused figure is receipted by p3190_MD_focus38_quiet.log.

receipts:
    $ grep -c '^--- PASS' p3190_logs/p3190_MD_quiet_c8.log        -> 7
    $ grep -c '^--- PASS' p3190_logs/p3190_MD_focus38_quiet.log   -> 38
    $ grep -c '^--- PASS' p3190_logs/p3190v2_CONTROL_quiet_c8.log -> 8    (the same-arm control)
    $ python3 p3190_logs/kinds.py   ->  CTRL quiet c8 head: RUN 8 PASS 8 ORPHAN/LOCKOUT 0

content anchors:
    `^| 7 of 8, -count=8 quiet, cell alone`     in P31-91_PROSE.md -> grep -c = 1
    `^| 38 of 38 PASS, -count=1 quiet, focused set` in P31-91_PROSE.md -> grep -c = 1
    `same-arm control, unmutated, same protocol -> 8 of 8 PASS` in relay_sec.go @ a0e2d80 -> grep -c = 1

### L4 — the receipt roots

claim: product paths cited by these records resolve from /opt/data/tmp/probe123/wt-p3001; the log roots
are p3188_logs/, p3190_logs/, p3186_logs/ under /opt/data/tmp/probe123.

receipts:
    $ ls /opt/data/tmp/probe123/wt-p3001/internal/server/relay_sec.go   -> present
    $ ls /opt/data/tmp/probe123/internal/server/relay_sec.go            -> No such file or directory
    $ ls /opt/data/tmp/probe123/P31/internal/server/relay_sec.go        -> No such file or directory

content anchor: `^## RECEIPT ROOTS`   in P31-93_CORRECTIONS.md -> grep -c = 1

### L5 — the unit records (corrected by P31-99, keys renamed by P31-101)

claim: P31-95, P31-96, P31-97 and P31-99 changed zero product bytes. Each close declares base = a0e2d80
= head, so the product diff is empty. The documents each unit wrote are separate commits in
/opt/data/plugins/hermes_router, and the record's `lines_*` measure those.

Anchor correction, P31-101: this block previously printed `"head_sha_resolved": false` as its anchor.
That literal returns 0 in all three records — the field that exists is
`"head_sha_resolved_in_this_repo": false`, which returns exactly 1 in each. Measured:

    $ for f in P31-95 P31-96 P31-97; do git show d710051:${f}_UNIT.json | grep -c '"head_sha_resolved": false'; done
    0
    0
    0
    $ for f in P31-95 P31-96 P31-97; do git show d710051:${f}_UNIT.json | grep -c '"head_sha_resolved_in_this_repo": false'; done
    1
    1
    1

receipts:
    $ git -C /opt/data/tmp/probe123/wt-p3001 diff --name-only a0e2d80..a0e2d80 | wc -l   -> 0
    $ git -C /opt/data/plugins/hermes_router diff --numstat 3b09130^..3b09130 \
        -- P31-91_PROSE.md P31-93_CORRECTIONS.md
      1  1  P31-91_PROSE.md
      10 3  P31-93_CORRECTIONS.md
    sum -> 11/4     (P31-97's documents; the number the record now carries)
    $ git -C /opt/data/plugins/hermes_router cat-file -t a0e2d80
      fatal: Not a valid object name a0e2d80        (so head_sha_resolved must be false in THAT repo)
    $ git -C /opt/data/tmp/probe123/wt-p3001 cat-file -t a0e2d80   -> commit

The two-anchor shape, as shipped from P31-101 onward: `repo` / `head_sha_resolved` / `files_touched` /
`lines_*` describe the DOCS commit, where those files exist and where the diff is derivable;
`product_repo` / `product_head` / `product_head_resolved` / `product_diff` describe the PRODUCT anchor.
Before the rename the top-level trio read repo=wt-p3001 with files_touched=['P31-91_PROSE.md',
'P31-93_CORRECTIONS.md'], and neither file is tracked in that repo:

    $ git -C /opt/data/tmp/probe123/wt-p3001 ls-files P31-91_PROSE.md P31-93_CORRECTIONS.md | wc -l -> 0

content anchors: `"docs_commit"` in P31-9[567]_UNIT.json -> grep -c = 1 each
                 `"head_sha_resolved_in_this_repo": false` in P31-9[567]_UNIT.json -> grep -c = 1 each

### L6 — M-D, the focused set and the racing cell, quiet (comment :528-:530)

claim: at 8f60907, `-count=1` quiet over the focused 38-cell set, M-D PASSes 38 of 38; `-count=8` quiet
on the racing cell alone PASSes 7 of 8; and the SAME-ARM control, unmutated, same protocol, PASSes 8 of
8 with zero ORPHANED RECORD / LOCKOUT / VIABLE-STATE INVARIANT BROKEN.

receipts:
    $ grep -c '^--- PASS' p3190_logs/p3190_MD_focus38_quiet.log     -> 38   (RUN=38)
    $ grep -c '^--- PASS' p3190_logs/p3190_MD_quiet_c8.log          -> 7    (RUN=8)
    $ grep -c '^--- PASS' p3190_logs/p3190v2_CONTROL_quiet_c8.log   -> 8    (RUN=8)
    $ python3 p3190_logs/kinds.py   ->  CTRL quiet c8 head: PASS 8, ORPHAN/LOCKOUT 0

content anchors (in wt-p3001/internal/server/relay_sec.go @ a0e2d80, grep -c = 1 each):
    `the focused 38-cell set   -> 38 of 38 PASS`                      (line 528)
    `the racing cell alone     -> 7 of 8 runs PASS`                   (line 529)
    `same-arm control, unmutated, same protocol -> 8 of 8 PASS`       (line 530)

### L7 — M-D under load, mutation arm (comment :535)

claim: under load (6 busy loops, that cell alone, `-count=8`) the mutation gave 1 of 8 and 2 of 8 PASS.
The two figures the comment quotes are receipted by the P31-88 pair named in L1, not by the four later
p3190 reps — those measured 0, 0, 0, 1. Both sets are printed below, in the form they were run, because
naming the wrong one is the defect this block carried until P31-104.

receipts for the comment's 1 and 2 (the P31-88 draws; `kinds.py` labels these two rows "parent M-D load
head" and "parent M-D load head rep2"):
    $ grep -c '^--- PASS' p3188_logs/p3188_MD_head_load_c8.log  -> 1    (RUN=8)
    $ grep -c '^--- PASS' p3188_logs/q_HEAD_MD_load_c8_rep2.log  -> 2    (RUN=8)
    $ grep -c '^=== RUN' p3188_logs/p3188_MD_head_load_c8.log    -> 8
    $ grep -c '^=== RUN' p3188_logs/q_HEAD_MD_load_c8_rep2.log   -> 8

the four later reps at the same arm, which the comment does NOT quote and which do not measure 1 and 2:
    $ grep -c '^--- PASS' p3190_logs/p3190_MD_load_c8_r1.log     -> 0    (RUN=8)
    $ grep -c '^--- PASS' p3190_logs/p3190_MD_load_c8_r2.log     -> 0    (RUN=8)
    $ grep -c '^--- PASS' p3190_logs/p3190v2_MD_load_c8_r3.log   -> 0    (RUN=8)
    $ grep -c '^--- PASS' p3190_logs/p3190v2_MD_load_c8_r4.log   -> 1    (RUN=8)

Reconciliation with L1, stated rather than implied: L1 quotes the same two p3190 logs at PASS=0 and 0 as
a receipt RESULT — the evidence that the P31-91 table row cited support that did not contain its figure.
This block until P31-104 quoted those same two logs with counts of 1 and 2 attached, which no command over
those files returns. The 0/0 is L1's finding and stands; the 1 and 2 belong to the p3188 pair, and are now
printed from the files that carry them. Both readings are true of different files, which is why both file
paths are printed instead of a number without one.

What the four later reps do to the claim: they do not contradict it — the same mutant arm, run again on a
later load session, drew 0/0/0/1 where the P31-88 session drew 1 and 2. That is the comment's own point
(the PASS count on this protocol is a flaky meter), and it is stated here so a reader is not left to
conclude either set is the only one.

receipt root: /opt/data/tmp/probe123/ ; instrument for the arm labels: p3190_logs/kinds.py

content anchor: `(6 busy loops, that cell alone, -count=8) it gave 1` in relay_sec.go @ a0e2d80 -> grep -c = 1

### L8 — the 7, 7, 6, 7 control and the assertion-kind split (comment :539-:545)

claim: the UNMUTATED code also fails on the load protocol — 7, 7, 6, 7 of 8 over four independent reps at
this head — but every red it draws is NO REGISTERED ROW. The invariant assertion (ORPHANED RECORD /
LOCKOUT / VIABLE-STATE INVARIANT BROKEN) fires in **0 of the control's 32 loaded runs** and in **28 of
the mutant's 32**. The parent's own 5-of-8 draw decomposes the same way: all three of its reds are NOROW.

receipts, per-run assertion kinds (p3190_logs/kinds.py, the instrument the table row names):
    CTRL load c8 head        RUN 8 PASS 7 ORPHAN/LOCKOUT 0 NOROW-only 1
    CTRL load c8 head rep2   RUN 8 PASS 7 ORPHAN/LOCKOUT 0 NOROW-only 1
    CTRL load c8 head rep3   RUN 8 PASS 6 ORPHAN/LOCKOUT 0 NOROW-only 2
    CTRL load c8 head rep4   RUN 8 PASS 7 ORPHAN/LOCKOUT 0 NOROW-only 1
    -> PASS 7+7+6+7 = 27 of 32; ORPHAN/LOCKOUT 0 of 32; 5 reds, all NOROW
    M-D load c8 head         RUN 8 PASS 0 ORPHAN/LOCKOUT 6 NOROW-only 2
    M-D load c8 head rep2    RUN 8 PASS 0 ORPHAN/LOCKOUT 7 NOROW-only 1
    M-D load c8 head rep3    RUN 8 PASS 0 ORPHAN/LOCKOUT 8 NOROW-only 0
    M-D load c8 head rep4    RUN 8 PASS 1 ORPHAN/LOCKOUT 7 NOROW-only 0
    -> ORPHAN/LOCKOUT 6+7+8+7 = 28 of 32
    parent CTRL load head    RUN 8 PASS 5 ORPHAN/LOCKOUT 0 NOROW-only 3

    $ grep -c '^--- PASS' p3190_logs/p3190_CONTROL_load_c8_r1.log   -> 7
    $ grep -c '^--- PASS' p3190_logs/p3190_CONTROL_load_c8_r2.log   -> 7
    $ grep -c '^--- PASS' p3190_logs/p3190v2_CONTROL_load_c8_r3.log -> 6
    $ grep -c '^--- PASS' p3190_logs/p3190v2_CONTROL_load_c8_r4.log -> 7
    $ grep -c '^--- PASS' p3188_logs/q_HEAD_control_load_c8.log     -> 5
    $ grep -c 'NO REGISTERED ROW' p3188_logs/q_HEAD_control_load_c8.log -> 3

content anchors (relay_sec.go @ a0e2d80, grep -c = 1 each):
    `7, 7, 6, 7 of 8 over`                                            (line 539)
    `fires in 0 of the control's 32 loaded runs and in 28 of the`     (line 543)
    `5-of-8 draw decomposes the same way`                             (line 544)

### L9 — the 0031a1f base triplet (comment :559)

claim: at 0031a1f the mutant does separate by pass count, where the control passes 7 of 8 and three runs
of the mutant gave 0, 1 and 1 of 8.

receipts:
    $ grep -c '^--- PASS' p3190_logs/p3190_BASE_CONTROL_load_c8.log -> 7
    $ grep -c '^--- PASS' p3188_logs/p3188_MD_base_load_c8.log      -> 0
    $ grep -c '^--- PASS' p3188_logs/q_BASE_MD_load_c8_rep2.log     -> 1
    $ grep -c '^--- PASS' p3188_logs/q_BASE_MD_load_c8_rep3.log     -> 1

content anchor: `three runs of the mutant gave 0, 1 and 1 of 8` in relay_sec.go @ a0e2d80 -> grep -c = 1

### L10 — the 37-of-37 / 36+1 base-pin instability (comment :562-:563)

claim: `-count=1` quiet over the base pin's 37-cell set gave 37 of 37 PASS in one run and 36 PASS with 1
FAIL (TestP3184_DowngradeRaceDropsRecord) in the next — same pin, same command, two answers. This is the
couplet the settled list says must stay.

receipts:
    $ grep -c '^--- PASS' p3188_logs/q4_BASE_MD_quiet_focus37.log    -> 37   (RUN=37)
    $ grep -c '^--- PASS' p3188_logs/p3188_MD_base_quiet_focus37.log -> 36   (RUN=37)
    $ grep '^--- FAIL' p3188_logs/p3188_MD_base_quiet_focus37.log
      --- FAIL: TestP3184_DowngradeRaceDropsRecord (9.35s)

content anchors (relay_sec.go @ a0e2d80, grep -c = 1 each):
    `quiet over its 37-cell set gave 37 of 37 PASS in one run`         (line 562)
    `36 PASS with 1 FAIL`                                             (line 563)

### L11 — M-A and M-E at 8f60907 (comment :566-:570)

claim: M-A (`live := true`) PASSes 38 of 38 on the same 38-cell set, identical to the unmutated control
run of the set; M-E (`live := false`) gives 17 FAIL of 38.

receipts:
    $ grep -c '^--- PASS' p3190_logs/p3190_MA_focus38_quiet.log      -> 38   (RUN=38)
    $ grep -c '^--- PASS' p3190_logs/p3190_ME_focus38_quiet.log      -> 21   (RUN=38)
    $ grep -c '^--- FAIL' p3190_logs/p3190_ME_focus38_quiet.log      -> 17   (the claim's figure)
    $ grep -c '^--- PASS' p3190_logs/p3190_CONTROL_focus38_quiet.log -> 38   (the run M-A is "identical to")

content anchors (relay_sec.go @ a0e2d80, grep -c = 1 each):
    `over that same 38-cell set: 38 of 38 PASS`                        (line 568)
    `protocol: 17 FAIL of 38`                                         (line 570)

### L12 — the superseded 16-of-21 figure, denied in place (comment :573-:580)

claim: the old citation gave 16 FAIL with 21 as its denominator over a 37-CELL run whose other 21 cells
PASSED: mut_M_E_live_forced_false.log at 0031a1f reads RUN=37, PASS=21, FAIL=16 with 37 distinct run
names. So 16 FAIL was true, 21 was a PASS count, 37 is the 0031a1f set size (six-pattern `-run` pattern),
and 21 is a set size for M_F/M_G only (five-pattern runs of 21 each). The set at 8f60907 is 38.

receipts:
    $ grep -c '^=== RUN' p3186_logs/mut_M_E_live_forced_false.log -> 37
    $ grep -c '^--- PASS' p3186_logs/mut_M_E_live_forced_false.log -> 21
    $ grep -c '^--- FAIL' p3186_logs/mut_M_E_live_forced_false.log -> 16
    $ grep '^=== RUN' p3186_logs/mut_M_E_live_forced_false.log | sed 's/=== RUN *//; s|/.*||' | sort -u | wc -l -> 37
    $ grep -c "TestP3123'" p3186_logs/run_mut_e.sh -> 1   (six patterns: TestP3184|3180|3182|3172|3176|3123)
    $ grep -c "TestP3176'" p3186_logs/run_mut_f.sh -> 1   (five patterns)
    $ grep -c '^=== RUN' p3186_logs/mut_M_F_polls_tightened.log -> 21
    $ grep -c '^=== RUN' p3186_logs/mut_M_G_abort_forced_false.log -> 21
    $ grep -c '^=== RUN' p3190_logs/p3190_MD_focus38_quiet.log -> 38

content anchors (relay_sec.go @ a0e2d80, grep -c = 1 each):
    `RUN=37, PASS=21, FAIL=16`                                        (line 575)
    `21 was a PASS count`                                             (line 576)
    `The set at this pin is 38`                                       (line 580)

## Addresses demoted, not deleted

The following strings remain in the historical files and are correct only as dated observations. They
are listed here so nobody cites them as live: `:242`, `:243`, `:273`, `:285`, `:126`, `:142`, `:143`,
`:291`, `:307`, `:308`, and every `at :N when this line was written` clause. If a future marker must
refer to one of them, it must cite this sentence instead.

**What `:242` holds now, in one clause:** `:242` is the `7 of 8, -count=8 quiet, cell alone` row — an
uncontested figure, one row ABOVE the superseded row, which is why a citation keyed to the bare number
242 lands one row too high and now resolves to a true claim about the wrong row.

Rule distinguishing the two kinds of number, because Q1(d) is right that the list gave none: a number is
DEMOTED when it addresses a line in a markdown record in the docs repo — those files are not shipped,
are amended by appending, and their line numbers move. A number is LIVE when it addresses a line in a
product file at a pinned commit (`relay_sec.go:562` at a0e2d80), because a pinned blob cannot move and
`grep -n` on that blob reproduces it. Every number in the list above is of the first kind.

Scope of the demotion sentence, extended by P31-101: it previously enumerated six records plus "every
P31-9x_CLOSE.md" while asserting *no* P31-9x record's line numbers are live, and three tracked records
were outside the enumeration — P31-90_REGATE.md, P31-92_REGATE.md, P31-94_REGATE.md. Those three are now
named in the SCOPE DECLARATION above, together with P31-99_RECORDS.md, P31-100_REGATE.md and
P31-101_RECORDS.md, and that declaration is the authority for the enumeration. Census at d710051,
word-boundary, tracked records only:

    $ python3 - (re.findall(r'(?<![\d:]):242(?!\d)') per tracked P31 file at d710051)
    P31-04_REVIEW.md 1 | P31-85_REGATE.md 1 | P31-92_REGATE.md 2 | P31-93_CORRECTIONS.md 2
    P31-94_REGATE.md 2 | P31-95_CORRECTIONS.md 3 | P31-96_REGATE.md 12 | P31-97_MARKERS.md 9
    P31-98_REGATE.md 11 | P31-100_REGATE.md 18
    records carrying :242 = 10   total citations = 61

One unchecked number this index records without adopting: P31-93_CORRECTIONS.md:68 says the CORRECTED
ROW replaces the superseded row and "the other fourteen rows are unchanged". The table has 14 data rows
INCLUDING the superseded one, so the count is thirteen. It stays in place as a dated observation — no
unit may rewrite another's record in place — and is recorded here so nobody re-derives it:

    $ git show d710051:P31-91_PROSE.md | grep '^| ' | grep -v -e '^| figure' -e '^|---' | wc -l -> 14
    $ git show d710051:P31-93_CORRECTIONS.md | grep -c 'the other fourteen rows' -> 1

## Marker length, stated as a number because the chain has twice got it wrong

P31-91_PROSE.md line 1, the superseded-receipt marker, is **739 chars / 748 bytes** (`sed -n 1p | wc -c`
= 748 counts the newline; the character count is 739). History, measured in one place:

    $ for c in 3b09130 d187886 5fa81dc a1c63fc d710051; do ...
    3b09130 chars=870 bytes=875     (P31-97's marker — the "870 → 748 chars" figure mislabels bytes)
    d187886 chars=696 bytes=703
    5fa81dc chars=690 bytes=699
    a1c63fc chars=739 bytes=748
    d710051 chars=739 bytes=748     (unchanged by P31-101: this unit appends to the index, not the marker)

P31-101 restores the `:242` occupant note where it belongs — in the demoted-address list above, one
clause, not one sentence — and leaves the marker at 739 chars. The marker already points here (`^### L1`),
so lengthening it would only duplicate a claim this file now carries.

## Closes — the convention, and the two documents a close can be

Census, three instruments, because the sentence that stood here until P31-104 was stale for the head it
was printed in:

    $ git ls-tree -r --name-only d710051 | grep -c '_CLOSE'   -> 5      (all P23/P25 reviews)
    $ git ls-tree -r --name-only e6aa4f8 | grep -c '_CLOSE'   -> 7
    $ git ls-files | grep -c '_CLOSE'                         -> 7      (HEAD = e6aa4f8 before P31-104)

At d710051 no P31-9x `*_CLOSE.md` had ever been tracked here; the records that shipped were PROSE /
CORRECTIONS / MARKERS / RECORDS / REGATE plus UNIT.json, and the close stayed in
/opt/data/tmp/probe123/P31/ referenced only by `close_artefact`. P31-99 and P31-101 changed that, so the
census is now dated rather than stated in the present tense: **5 at d710051, 7 at e6aa4f8**, the two
additions being P31-99_CLOSE.md and P31-101_CLOSE.md.

**The convention, stated as (b) — closes ship at a distinct parent path.** P31-101's paragraph here
asserted that the tracked sibling and the /tmp close were the same bytes at the commit introducing them.
They are not, and the difference is not cosmetic:

    $ git show e6aa4f8:P31-101_CLOSE.md | wc -c ; git show e6aa4f8:P31-101_CLOSE.md | wc -l
    3155
    56
    $ git show e6aa4f8:P31-101_CLOSE.md | grep -c '^## A[1-6]'   -> 0
    $ wc -c < /opt/data/tmp/probe123/P31/P31-101_CLOSE.md ; wc -l < /opt/data/tmp/probe123/P31/P31-101_CLOSE.md
    10269
    169
    $ grep -c '^## A[1-6]' /opt/data/tmp/probe123/P31/P31-101_CLOSE.md   -> 6
    $ git show e6aa4f8:P31-101_CLOSE.md | md5sum
    e3ca442a48da0dd1333190fef7debee9  -
    $ md5sum < /opt/data/tmp/probe123/P31/P31-101_CLOSE.md
    6e1a18b5f7dc8cf148510567965d5d10  -

False by 7114 bytes and by content: the tracked file is the unit's own 56-line close (line 3 reads
`unit: P31-101 (coder=index-completeness)`), and it carries none of the six A-sections, none of the
self-correction account and none of the char/byte table that the 169-line parent-authored document
carries. Both documents are real closes of the same unit at different levels; the error was claiming one
was the other.

**Authorship, corrected.** P31-103 gated this and read the 7af87c5 commit as the parent committing its own
close. Measured, the commit object says otherwise:

    $ git log -1 --format='%ci %s' 7af87c5
    2026-12-05 15:24:26 +0000 P31-101: commit the unit's own records — the artefact, the close, and P31-...
    $ date -r /opt/data/tmp/probe123/P31/P31-101_CLOSE.md '+%Y-%m-%d %H:%M:%S'
    2026-12-05 15:39:11

Thirteen minutes separate them, in the direction that matters: the committed bytes existed at 15:24:26 and
carry the unit's own summary format; the parent-authored document was written at 15:39:11, after every
commit in the unit's range (the last is 470ad63 at 15:26:10). It appears in no commit:

    $ for c in 7af87c5 671c2b7 f385f9d 470ad63 e6aa4f8; do git show $c:P31-101_CLOSE.md | md5sum; done
    e3ca442a48da0dd1333190fef7debee9  -   (identical at all five — the unit's own close, never replaced)

So: the unit committed its own close to that path at 7af87c5; the parent-authored close is a later,
untracked document. The child is not a counter-example of the convention — it is one of the two documents
the convention now has to name. (Provenance of the commits themselves is `%an = user.email` on all seven in
the range, i.e. one committer identity for both roles; authorship of a *document* is not recoverable from
`%an`, which is why this is argued from timestamps and content shape, the two instruments that do differ.)

**Convention (b), stated:** the unit's own close ships at `P31-1NN_CLOSE.md`, and a parent-authored close
ships beside it at `P31-1NN_CLOSE_PARENT.md`. Neither path can overwrite the other, both documents ship,
and each is named for what it is. P31-101's parent-authored close is tracked from P31-104 at that path:

    $ ls -l P31-101_CLOSE.md P31-101_CLOSE_PARENT.md    -> 3155 B and 10269 B, distinct paths, distinct md5s

The alternative — convention (a), "from P31-102 onward", recording 100 and 101 as non-complying — was
rejected because it leaves two units' parent closes naming documents a reader cannot open, which is the
defect the convention exists to remove. Under (b) the same files ship and the naming problem disappears.

**Status at P31-107, re-checkable with `python3 /opt/data/tmp/probe123/P31/_p31105_a3_census.py <rev>`:**
(b) is **in force — with one permanent named exception and one by-design lag.** The sentence that stood
here until P31-107 read "(b) is NOT in force — 3 fully compliant units", which is a count reported as a
verdict: it puts three unlike things in one bucket. Separated, they are:

**(iii) REAL COMPLIANCE — 4 units of the 7-row band** carry both documents, tracked: P31-101, P31-104,
P31-105, P31-106. The instrument prints this as `units with both (fully (b)-compliant): 4`, and the same
figure is checkable at the revisions this unit spans: **3 of 6 at `4c899e4`**, and **4 of 6 at `62a4ecb`**,
because that commit lands P31-106's parent close. A unit collects its predecessor's lag and deposits its
own; the numerator rises by one and the denominator by one every time a unit ships both.

**(i) PERMANENT NAMED EXCEPTION — P31-102**, the parent-owned instrument (`unit_record.py` is its code).
It holds no document in this tree at all: not a close, not a parent close, not a UNIT record. The census
enumerates units *from tracked files*, so it prints no row for P31-102 and the count above can never
include it. This is not a lag and not a compliance failure — it is the one unit the instrument is
structurally unable to see, and the arithmetic below is stated so a reader can confirm it is outside the
band rather than missing from it.

**(ii) THE BY-DESIGN LAG — P31-107**, whichever unit is newest. Its own close and its UNIT record are
tracked; its parent close is not, and cannot be, because the parent authors a close it cannot commit
across the write boundary — this tree belongs to coder. The lag is the convention working: the next unit
or a standing sweep lands the document, as P31-106's did at `62a4ecb` and P31-105's at `d8281e3`. The lag
is expected, and a head showing one unit in this state is a head in good order.

The band arithmetic, so the four named figures and the two counts reconcile: 7 rows = 4 compliant
(P31-101/104/105/106) + 1 lag bearer (P31-107) + 2 single-document units (P31-100, whose one close is
parent-authored and sits at the parent path; P31-103, whose one close is parent-authored and sits at the
own-close path, tracked at `d8281e3` as 8875 B, sha256 `1410a5e0…`, with its UNIT record added at
`62a4ecb`). Neither single-document unit is lagging — no second document for either was ever authored,
which is a different defect from a document that exists and is uncommitted, and both are recorded below
as open items rather than repaired by shipping another unit's prose.

The paragraph immediately below is P31-104's measurement of the two instances non-compliant at `e6aa4f8`;
both were repaired by the two units after it (P31-99 repointed and P31-100's close committed at 7456545),
and it is left standing as the record of what stood then rather than edited to read as though it always
said otherwise.

Two instances remain non-compliant and are recorded rather than quietly fixed, because shipping another
unit's document is that unit's booking: P31-99's `close_artefact` still points at
`/opt/data/tmp/probe123/P31/P31-99_CLOSE.md` although the tracked close carries the same bytes and the
same md5 (d9dd4cbb, 7409 B both), and P31-100's parent-authored close (7755 B) is tracked nowhere. P31-104
ships its own close under this convention and adds P31-101's parent document; it does not re-track 99 or
100. Both are open items.

## ANCHOR rows — machine-checked

Format: `ANCHOR<TAB><repo-abs><TAB><rev:path><TAB><expected grep -c><TAB><literal>`; rev `-` = working
tree, otherwise `git show <rev>:<path>`; the literal is a Python regex, anchored the way the prose above
anchors them. 41 rows; every one returned its expected count (0 failing) when checked before commit,
and the run is reproduced in P31-101_RECORDS.md §Verification.

ANCHOR	/opt/data/plugins/hermes_router	d710051:P31-91_PROSE.md	1	^\| 1 of 8, 2 of 8 PASS under load
ANCHOR	/opt/data/plugins/hermes_router	d710051:P31-91_PROSE.md	1	^\[SUPERSEDED RECEIPT\]
ANCHOR	/opt/data/plugins/hermes_router	d710051:P31-91_PROSE.md	1	^\| 38 of 38 PASS, -count=1 quiet, focused set
ANCHOR	/opt/data/plugins/hermes_router	d710051:P31-91_PROSE.md	1	^\| 7 of 8, -count=8 quiet, cell alone
ANCHOR	/opt/data/plugins/hermes_router	d710051:P31-91_PROSE.md	1	^\| control 7, 7, 6, 7 of 8
ANCHOR	/opt/data/plugins/hermes_router	d710051:P31-91_PROSE.md	1	^\| 0 of 32 and 28 of 32 invariant breaks
ANCHOR	/opt/data/plugins/hermes_router	d710051:P31-91_PROSE.md	1	^\| parent 5 of 8, all reds NOROW
ANCHOR	/opt/data/plugins/hermes_router	d710051:P31-91_PROSE.md	1	^\| control 7 of 8 base; mutant 0,1,1 of 8
ANCHOR	/opt/data/plugins/hermes_router	d710051:P31-91_PROSE.md	1	^\| 37 of 37 / 36\+1, base quiet
ANCHOR	/opt/data/plugins/hermes_router	d710051:P31-91_PROSE.md	1	^\| M-A 38 of 38
ANCHOR	/opt/data/plugins/hermes_router	d710051:P31-91_PROSE.md	1	^\| M-E 17 FAIL of 38
ANCHOR	/opt/data/plugins/hermes_router	d710051:P31-91_PROSE.md	1	^\| RUN=37 PASS=21 FAIL=16, 37 distinct names
ANCHOR	/opt/data/plugins/hermes_router	d710051:P31-91_PROSE.md	1	^\| 37 = set size for that run
ANCHOR	/opt/data/plugins/hermes_router	d710051:P31-91_PROSE.md	1	^\| 21 = set size for M_F/M_G only
ANCHOR	/opt/data/plugins/hermes_router	d710051:P31-91_PROSE.md	1	^\| set at THIS pin is 38
ANCHOR	/opt/data/plugins/hermes_router	d710051:P31-93_CORRECTIONS.md	1	CORRECTED ROW
ANCHOR	/opt/data/plugins/hermes_router	d710051:P31-93_CORRECTIONS.md	1	BROKEN COMMAND — DO NOT RUN AS WRITTEN
ANCHOR	/opt/data/plugins/hermes_router	d710051:P31-93_CORRECTIONS.md	1	^## CORRECTION — P31-95
ANCHOR	/opt/data/plugins/hermes_router	d710051:P31-93_CORRECTIONS.md	1	^## RECEIPT ROOTS
ANCHOR	/opt/data/tmp/probe123/wt-p3001	a0e2d80:internal/server/relay_sec.go	1	either: -count=1 quiet over its 37-cell set
ANCHOR	/opt/data/tmp/probe123/wt-p3001	a0e2d80:internal/server/relay_sec.go	1	the focused 38-cell set   -> 38 of 38 PASS
ANCHOR	/opt/data/tmp/probe123/wt-p3001	a0e2d80:internal/server/relay_sec.go	1	the racing cell alone     -> 7 of 8 runs PASS
ANCHOR	/opt/data/tmp/probe123/wt-p3001	a0e2d80:internal/server/relay_sec.go	1	same-arm control, unmutated, same protocol -> 8 of 8 PASS
ANCHOR	/opt/data/tmp/probe123/wt-p3001	a0e2d80:internal/server/relay_sec.go	1	\(6 busy loops, that cell alone, -count=8\) it gave 1
ANCHOR	/opt/data/tmp/probe123/wt-p3001	a0e2d80:internal/server/relay_sec.go	1	7, 7, 6, 7 of 8 over
ANCHOR	/opt/data/tmp/probe123/wt-p3001	a0e2d80:internal/server/relay_sec.go	1	fires in 0 of the control's 32 loaded runs and in 28 of the
ANCHOR	/opt/data/tmp/probe123/wt-p3001	a0e2d80:internal/server/relay_sec.go	1	5-of-8 draw decomposes the same way
ANCHOR	/opt/data/tmp/probe123/wt-p3001	a0e2d80:internal/server/relay_sec.go	1	three runs of the mutant gave 0, 1 and 1 of 8
ANCHOR	/opt/data/tmp/probe123/wt-p3001	a0e2d80:internal/server/relay_sec.go	1	quiet over its 37-cell set gave 37 of 37 PASS in one run
ANCHOR	/opt/data/tmp/probe123/wt-p3001	a0e2d80:internal/server/relay_sec.go	1	36 PASS with 1 FAIL
ANCHOR	/opt/data/tmp/probe123/wt-p3001	a0e2d80:internal/server/relay_sec.go	1	over that same 38-cell set: 38 of 38 PASS
ANCHOR	/opt/data/tmp/probe123/wt-p3001	a0e2d80:internal/server/relay_sec.go	1	protocol: 17 FAIL of 38
ANCHOR	/opt/data/tmp/probe123/wt-p3001	a0e2d80:internal/server/relay_sec.go	1	RUN=37, PASS=21, FAIL=16
ANCHOR	/opt/data/tmp/probe123/wt-p3001	a0e2d80:internal/server/relay_sec.go	1	21 was a PASS count
ANCHOR	/opt/data/tmp/probe123/wt-p3001	a0e2d80:internal/server/relay_sec.go	1	The set at this pin is 38
ANCHOR	/opt/data/plugins/hermes_router	d710051:P31-95_UNIT.json	1	"docs_commit"
ANCHOR	/opt/data/plugins/hermes_router	d710051:P31-96_UNIT.json	1	"docs_commit"
ANCHOR	/opt/data/plugins/hermes_router	d710051:P31-97_UNIT.json	1	"docs_commit"
ANCHOR	/opt/data/plugins/hermes_router	d710051:P31-95_UNIT.json	1	"head_sha_resolved_in_this_repo": false
ANCHOR	/opt/data/plugins/hermes_router	d710051:P31-96_UNIT.json	1	"head_sha_resolved_in_this_repo": false
ANCHOR	/opt/data/plugins/hermes_router	d710051:P31-97_UNIT.json	1	"head_sha_resolved_in_this_repo": false
