VERDICT FIX-FIRST /opt/data/tmp/probe123/P31/P31-94_REGATE.md a0e2d803e2a3665caeec44775e6e0fc456aff1a7 884/750/12/3 (head a0e2d80) vs 883/750/11/3 (base 0031a1f) — inherited, not re-run; graded artefact 13877 B sha256 21d096c3daa7

# P31-94 — independent gate of a0e2d80 (P31-93)
# The corrected text is true. One printed command in it returns the opposite answer.

owner: reviewer=p3193-text-gate
unit: P31-94 — grade the CORRECTED TEXT of P31-93 (a0e2d80, base dbaaa20, branch
      p30-01/topology-identity). Code not in scope: P31-92 gated it sound, the diff is two
      comment lines.
object graded: /opt/data/tmp/probe123/P31/P31-93_CORRECTIONS.md, 13877 B,
      sha256 21d096c3daa7132b3558bda03c1c62e7ab935c577f8d35d9b52c23679749d350
reviewed: a0e2d803e2a3665caeec44775e6e0fc456aff1a7
base:     dbaaa2010f0e9c801fef7924689b5607082017d2
worktree (mine): /opt/data/tmp/probe123/p3193v_head (HEAD a0e2d80, porcelain 0 at start and end)
untouched:       /opt/data/tmp/probe123/wt-p3001 — read-only `rev-parse`/`status` only, never entered
                 for a run; P31-17 untouched
research_leg: NONE
unit_cap: 45min
shape: none — comments only, no product code added by the graded unit (verified below)

---

## SHAPE

    SHAPE none — the graded unit adds two comment lines to internal/server/relay_sec.go and no
    symbol, branch, file or helper. My own unit adds no code.

    $ cd /opt/data/tmp/probe123/p3193v_head
    $ git diff dbaaa20 HEAD -U0 | grep '^[+-]' | grep -v '^[+-][+-]' \
        | grep -vE '^[+-][[:space:]]*//' | wc -l
    0
    $ git diff --stat dbaaa20 HEAD
     internal/server/relay_sec.go | 2 ++
     1 file changed, 2 insertions(+)
    $ /opt/data/sdk/go1.23.12/bin/gofmt -l internal/server/relay_sec.go    -> 0 lines, GOFMT_RC=0
    $ GOROOT=/opt/data/sdk/go1.25.0-stock GOTOOLCHAIN=local GOFLAGS=-mod=mod \
        /opt/data/go/bin/go1.23.12 build ./internal/server                -> BUILD_RC=0, 0 lines
    $ GOROOT=... /opt/data/go/bin/go1.23.12 vet ./internal/server         -> VET_RC=0, 0 lines
    $ /opt/data/go/bin/go1.23.12 version -> go version go1.23.12 linux/amd64

Non-comment count 0 at every hop of the chain, so "at 8f60907" and "at b566d08" and "at dbaaa20"
are the same executable code wherever this artefact's comments name them:

    $ for pair in 8f60907..b566d08 b566d08..dbaaa20 dbaaa20..a0e2d80; do filtered non-comment; done
    8f60907..b566d08 filtered_non_comment=0
    b566d08..dbaaa20 filtered_non_comment=0
    dbaaa20..a0e2d80 filtered_non_comment=0

---

## C1 — THE RE-POINTED RECEIPT ......... PASS

Both cited files contain the number they are cited for. The numbers are read from the files, not
from the artefact's word:

    $ grep -c '^--- PASS' /opt/data/tmp/probe123/p3188_logs/p3188_MD_head_load_c8.log  -> 1
    $ grep -c '^=== RUN'  .../p3188_MD_head_load_c8.log                                 -> 8
    $ grep -c '^--- PASS' /opt/data/tmp/probe123/p3188_logs/q_HEAD_MD_load_c8_rep2.log -> 2
    $ grep -c '^=== RUN'  .../q_HEAD_MD_load_c8_rep2.log                                -> 8

The pair the old row named contains neither:

    $ grep -c '^--- PASS' p3190_logs/p3190_MD_load_c8_r1.log  -> 0
    $ grep -c '^--- PASS' p3190_logs/p3190_MD_load_c8_r2.log  -> 0
    $ grep -c '^--- PASS' p3190_logs/p3190v2_MD_load_c8_r3.log -> 0
    $ grep -c '^--- PASS' p3190_logs/p3190v2_MD_load_c8_r4.log -> 1

Corrected row, verbatim (:73), and it is written so its own contents stand alone — pin, protocol,
both file names, both PASS counts, and an explicit "not P31-90's r1/r2":

    | 1 of 8, 2 of 8 PASS under load | 8f60907 | M-D, 6 loops, cell alone, c8 — PARENT draws,
    not P31-90's r1/r2 | p3188_logs/p3188_MD_head_load_c8.log (PASS=1),
    p3188_logs/q_HEAD_MD_load_c8_rep2.log (PASS=2) |

The row no longer cites the r1/r2 pair, and the file says so in the same line rather than by
omission — the failure mode this chain keeps hitting (a silent substitution) is not re-committed.

**Is "PARENT draws" accurate rather than convenient? Yes.** The word is the chain's own, and it is
applied consistently. P31-88 gates P31-87 and calls the graded object's author "the parent"
(P31-88_REGATE.md:51,53), and declares the two cited logs as its own receipts:

    P31-88_REGATE.md:273  ### Receipts (mine, all under /opt/data/tmp/probe123/p3188_logs/)
    P31-88_REGATE.md:280      p3188_MD_head_load_c8.log            1/8 PASS
    P31-88_REGATE.md:281      q_HEAD_MD_load_c8_rep2.log           2/8 PASS

P31-91's own table already labels that unit "--- parent (P31-88) ---" (P31-91_PROSE.md:96-99) and
carries the same three counts. The draws ran in the parent's tree at the parent's pin:

    $ git -C /opt/data/tmp/probe123/wt-p3188 rev-parse HEAD
    8f609070f536f8171714adc0bf5496a7146a11d7

So the label is the true one, not a euphemism for "some other unit's log".

**Two recorded non-blocking precision notes, neither of which makes the row false:**

1. "PARENT" is defined nowhere inside P31-93_CORRECTIONS.md. A reader with none of our context must
   reach P31-91_PROSE.md:96 to learn that parent = P31-88. The row is unambiguous about pin,
   protocol and receipts; it is ambiguous about one noun.
2. The superseded row is still on disk at P31-91_PROSE.md:242 and that file carries no pointer to
   its correction:

       $ grep -c 'P31-93\|supersed\|CORRECTION' P31-91_PROSE.md -> 0

   Append-only is this chain's rule and P31-92 registered the same shape, so this is not a violation
   — but the false receipt is still the first thing a reader of P31-91_PROSE.md meets, with nothing
   beside it saying it moved. One pointer line at that file's head would close it; see OPEN ITEMS.

---

## C2 — THE QUIET ARM'S CONTROL IN THE COMMENT ......... PASS

The control sits where the claim is made, not elsewhere in the document. In the shipped blob the
order is figure → control → derived sentence, and the three are contiguous:

    528  //   -count=1, quiet, the focused 38-cell set   -> 38 of 38 PASS
    529  //   -count=8, quiet, the racing cell alone     -> 7 of 8 runs PASS
    530  //     same-arm control, unmutated, same protocol -> 8 of 8 PASS, and zero
    531  //     ORPHANED RECORD / LOCKOUT / VIABLE-STATE INVARIANT BROKEN
    532  //
    533  // So the mutation is invisible when the machine is idle: it costs about one
    534  // run in eight of the single cell that races, and nothing at all in one pass

The added lines are 530-531; they are indented under the 7-of-8 line they qualify, and the sentence
that needs them ("it costs about one run in eight", :533-534) follows two lines later. That is the
proximity the defect was about — a control in the right document but the wrong paragraph is exactly
what this does not do.

The control log is what the comment says it is:

    $ grep -c '^=== RUN'   p3190_logs/p3190v2_CONTROL_quiet_c8.log -> 8
    $ grep -c '^--- PASS'  p3190_logs/p3190v2_CONTROL_quiet_c8.log -> 8
    $ grep -c '^--- FAIL'  p3190_logs/p3190v2_CONTROL_quiet_c8.log -> 0
    $ grep -c 'ORPHANED RECORD'                 ... -> 0
    $ grep -c 'LOCKOUT'                         ... -> 0
    $ grep -c 'VIABLE-STATE INVARIANT BROKEN'   ... -> 0
    $ grep -c 'NO REGISTERED ROW'               ... -> 0
    $ grep -m1 'RUN   Test' p3190v2_CONTROL_quiet_c8.log
    === RUN   TestP3184_DowngradeRaceDropsRecord

RUN 8 / PASS 8 / FAIL 0, zero invariant breaks, zero NOROW, same cell as the 7-of-8 it sits beside.

**The added control is load-bearing, not decoration — I checked the mechanism it licenses.** The
mutant's single quiet red CARRIES the invariant break (all four assertion strings fire in that one
failing run, at p3184_f1_race_test.go:215-216), so "about one run in eight" is the break rate and the
control's 8-of-8 with zero breaks makes it attributable. Without :530-531 a reader could not tell
that red from window noise; with it, the sentence is the mutant's cost.

    $ grep -o 'NO REGISTERED ROW\|ORPHANED RECORD\|LOCKOUT\|VIABLE-STATE INVARIANT BROKEN' \
        p3190_logs/p3190_MD_quiet_c8.log | sort | uniq -c
          1 LOCKOUT
          1 NO REGISTERED ROW
          1 ORPHANED RECORD
          1 VIABLE-STATE INVARIANT BROKEN

One red, and this cell asserts the four strings together as one break (they co-occur once, in the
single failing run), against zero in the control's eight.

**One recorded precision note, not a defect:** the added lines carry no pin of their own and inherit
the paragraph's "at 8f60907" (:526), while p3190v2_CONTROL_quiet_c8.log was drawn in P31-90's tree
at b566d08 (P31-90_REGATE.md:16,31). The two trees are code-identical — the S0 check above puts the
filtered non-comment count at 0 across 8f60907..b566d08 — so the figure is true of the pin the
paragraph names. A reader cannot derive that from the comment alone.

---

## C3 — THE META-CLAIM ......... FIX-FIRST

**Half one — the statement is TRUE.** Verified against the blob, both pins:

    $ cd /opt/data/tmp/probe123/p3193v_head
    $ grep -nE 'of 37|16 of 21|37 of 37' internal/server/relay_sec.go
    562:	// either: -count=1 quiet over its 37-cell set gave 37 of 37 PASS in one run
    $ git show dbaaa20:internal/server/relay_sec.go > /tmp/relay_sec_base.go
    $ grep -nE 'of 37|16 of 21|37 of 37' /tmp/relay_sec_base.go
    560:	// either: -count=1 quiet over its 37-cell set gave 37 of 37 PASS in one run

One hit, at :562, :560 at base — exactly the line and the shift the artefact states. P31-89 did claim
"returns nothing" at P31-89_PROSE.md:57-58, so "that claim is FALSE" is accurate. The hit is
documentation of base-pin instability, and both runs behind the couplet exist on disk:

    q4_BASE_MD_quiet_focus37.log      RUN=37 PASS=37 FAIL=0
    p3188_MD_base_quiet_focus37.log   RUN=37 PASS=36 FAIL=1
        --- FAIL: TestP3184_DowngradeRaceDropsRecord (9.35s)

Same pin, same command, two answers — the couplet at :561-565 reads as the artefact summarises it.

**Half two — it FAILS, and this is the blocking finding.** The artefact prints two command forms for
the same grep. The one at :126 is correct and shows the hit:

    :126  $ grep -nE 'of 37|16 of 21|37 of 37' internal/server/relay_sec.go
    :127    562:	// either: -count=1 quiet over its 37-cell set gave 37 of 37 PASS in one run

The one inside the normative sentence that exists to close the risk (:142-145) has the alternation
pipes UNESCAPED, so in BRE they are literal '|' and it matches nothing:

    :142  P31-89's "returns nothing" was FALSE. `grep 'of 37|16 of 21|37 of 37'` over the committed
    :143  file returns ONE hit — internal/server/relay_sec.go:562 (line 560 at dbaaa20 ...

Run exactly as printed, from the same worktree:

    $ grep 'of 37|16 of 21|37 of 37' internal/server/relay_sec.go
    BRE_UNESCAPED_RC=1 bytes=0
    $ grep 'of 37\|16 of 21\|37 of 37' internal/server/relay_sec.go
    BRE_ESCAPED_RC=0 bytes=78
    	// either: -count=1 quiet over its 37-cell set gave 37 of 37 PASS in one run

So a reader who follows the artefact's own closing sentence gets nothing back, and the sentence
immediately before it asserts one hit. The artefact's own claim is not reproducible from the artefact.

This is not a new mistake with an old number — it is the line the escapes were stripped from. The
original claim it is quoting had them:

    $ sed -n '57p' P31-89_PROSE.md | od -c | tail -3
    o   f       3   7   \   |   1   6       o    f       2   1   \   |   3   7       o   f   3   7   '

and P31-89's command, run with its own escapes, does return the hit (BRE_ESCAPED_RC=0 above) — which
is why P31-89's "returns nothing" was false rather than vacuous. P31-93's restatement dropped the
backslashes while keeping the quotation marks, so the corrective sentence is now the one that
returns nothing: the same class as C1, inside the passage written to end that class.

**FIX (one token):** print the form already correct at :126 — `grep -nE 'of 37|16 of 21|37 of 37'`
— or escape the pipes. Nothing else in C3 needs changing.

**Is the false-positive risk closed?** Substantively yes, and it should stop being carried as a text
risk: both halves are stated, the line is named, the couplet is quoted, and I re-verified the two
logs behind it. P31-89's claim is recorded false, the hit is recorded legitimate, and a reader who
reaches :126 sees the hit with its line number. The remaining exposure is exactly the unescaped form
in :142 — mechanical, one line, not a matter of judgement. Once that line is fixed, this item is
closed and should not appear in a fourth unit.

---

## C4 — THE PROCESS BLOCK ......... PASS (placement and disclosure sufficient)

Both premature writes are named, in the unit artefact rather than only in a parent close:

    A5 — CORRECTION 4: THE PREMATURE-WRITE RECORD, PER UNIT   (P31-93_CORRECTIONS.md:152)
      :156  P31-89  artefact P31-89_PROSE.md — wrote "FILLED BELOW BY THE RUN SECTION" in the
      :157          suite row before the run that filled it had finished. [P31-89_CLOSE.md:76]
      :158  P31-91  artefact P31-91_PROSE.md, first write 15865 B (sha df341bb, head 6877288) —
      :159          wrote BASE_SECS as a literal, four unfilled placeholders (HEAD_FAILS,
      :160          BASE_FAILS, BASELINE_DIFF, DELETION_GREP) and `verdict: PENDING`, before
      :161          either suite leg ended.

Both citations resolve, and resolve to what is claimed:

    P31-89_CLOSE.md:76  the artefact carried an unfilled `(FILLED BELOW BY THE RUN SECTION)`
    P31-91_CLOSE.md:98  BASE row claimed:  RUN 883  PASS 750  FAIL 11  SKIP 3   BASE_SECS
    P31-91_CLOSE.md:101 plus four unfilled placeholders (`HEAD_FAILS`, `BASE_FAILS`,
                        `BASELINE_DIFF`, `DELETION_GREP`)

**Does the placement achieve what it must?** Yes, by the only test that matters: I am the next unit,
and I found it without being told where to look — the brief pointed me at this artefact, and the
block is a named `## A5` section in it, not a paragraph in someone else's close. The rule is also
stated as binding ("no result section is written before its run has finished") and then shown applied
to this unit's own three legs with their timings. Both prior occurrences and a standing rule in one
greppable place is the correction P31-92 asked for.

**The author's own third instance — disclosure SUFFICIENT; re-run the right remedy, not discard.**

    $ git log --format='%h %ci %s' -3
    a0e2d80 2026-12-05 11:08:41 +0000 P31-93: the quiet arm carries its same-arm control ...
    dbaaa20 2026-12-05 09:45:00 +0000 P31-91: the provenance paragraph must not reintroduce ...
    $ head -1 p3193_SRVSUITE_head.log internal timestamps -> 10:54:27 .. 11:01:13
    $ git reflog (per P31-93_CLOSE.md:19) -> a0e2d80 committed 11:08:41

The commit that the label claimed landed at 11:08:41; the leg it labelled finished at 11:01:13. The
label could not have been true of that log, and the artefact says so in its own words (:178-185),
withdraws it, reclassifies draw 1 as a dbaaa20-tree draw, and produces draw 2 on the clean committed
tree (`:196  tree a0e2d80, clean, porcelain 0  RUN=884 PASS=750 FAIL=12 SKIP=3 410.972s`). A number
whose stated provenance the run does not support — C1's exact class — disclosed by the unit that was
written to remove it, and disclosed in the block about premature writes rather than buried.

Sufficient, and the right shape. Three reasons the re-run was better than discarding:

1. The label error was in the attribution, not the counts. Discarding a real 405.644s draw to punish
   a mislabel throws away the only draw that reproduces P31-92's dbaaa20 leg exactly
   (884/751/11/3), which is corroboration rather than noise.
2. Draw 2 is what the brief's acceptance actually needs — a leg on the shipped commit — and it exists
   with a clean tree at both ends.
3. The artefact stops claiming the flattering draw: it records that draw 1 matches base and draw 2
   does not, and claims nothing from the split (`:207-210`).

**One recorded precision note:** the disclosure says the leg "ran on a tree mid-edit" (`:181`), which
leaves the reader unable to say which code the binary contained. The stronger and, I think, true
statement is that `go test` compiles at start, so the binary was built from dbaaa20 before the patch
landed — making draw 1 a dbaaa20 draw rather than a half-and-half one. That is an inference I am not
scoring as proved; the artefact's weaker claim is honest and does not overclaim a pin, which is the
direction that matters.

---

## THE PATH DEFECT ......... CLOSED IN THE SHIPPED ARTEFACT — the stated defect is not there

The brief's known defect — "the artefact cites its suite logs under `p3193_logs/`, a directory that
does not exist" — is **not present in the object I graded**:

    $ grep -c 'p3193_logs' /opt/data/tmp/probe123/P31/P31-93_CORRECTIONS.md
    0
    rc=1  (1 = absent)

    $ grep -n 'p3193' P31-93_CORRECTIONS.md
    167:    head leg   p3193_SRVSUITE_head.log   result block written AFTER exit:
    169:    base leg   p3193_SRVSUITE_base.log   started after the head leg exited ...
    172:    head leg 2 p3193_SRVSUITE_head2.log  run on the clean committed tree ...
    192:Tally is top-level result lines only (`^--- PASS` etc.), via p3193_tally.sh — the same instrument
    214:    $ diff p3193_head_fails.txt p3193_base_fails.txt   -> IDENTICAL (11 names)
    215:    $ diff p3193_head2_fails.txt p3193_base_fails.txt  -> 1 head-only name

The `p3193_logs/` form belonged to the 11018 B first write (sha 0a535f11...) that P31-93_CLOSE.md:8
records as superseded. **Blocker? No — and it is not a correction for the next unit either: it is
already corrected.** What survives is the parent close still asserting it
(`P31-93_CLOSE.md:84,102`), which should be read as a stale claim about a superseded draft, and to be
plain: the P31-93_CLOSE open item 2 ("correct in P31-94's artefact or an append-only note") is
discharged by this section.

The real receipt-root issue is different and I record it here rather than let it become the next
unit's surprise: **the artefact cites three log families under two different roots and declares
neither.** The bare `p3193_*` names resolve only from the artefact's own directory; the two log
families the corrections are actually about resolve only from its parent:

    from /opt/data/tmp/probe123/P31 :  OK p3193_SRVSUITE_head.log, p3193_tally.sh
                                       MISS p3190_logs/..., MISS p3188_logs/...
    from /opt/data/tmp/probe123     :  OK p3190_logs/..., OK p3188_logs/..., OK P31/p3193_...

    $ grep -nE 'receipts|root|under /opt|directory' P31-93_CORRECTIONS.md -> (no output)

So every receipt in the file is reachable from *some* obvious cwd and none is unreachable, but a
reader must guess the cwd twice. Non-blocking (no cited number is unsupported); fix by declaring one
root line in A6 when A5's text is next touched.

---

## SUITE — INHERITED, NOT RE-RUN

Settled by the brief and by P31-93; I re-derived nothing and ran no leg. What I did do is confirm the
receipts behind the quoted tallies are the files claimed, and that the artefact's own instrument
reproduces its own numbers:

    $ bash p3193_tally.sh p3193_SRVSUITE_head.log   -> RUN=884 PASS=751 FAIL=11 SKIP=3
    $ bash p3193_tally.sh p3193_SRVSUITE_head2.log  -> RUN=884 PASS=750 FAIL=12 SKIP=3
    $ bash p3193_tally.sh p3193_SRVSUITE_base.log   -> RUN=883 PASS=750 FAIL=11 SKIP=3

which matches `:195-197` exactly, with the tail rc markers the artefact quotes
(`HEAD_SUITE_RC=1`, `HEAD2_SUITE_RC=1`, `BASE_SUITE_RC=1`, 405.644s / 410.972s / 389.311s), and the
fail-name diffs reproduce as stated:

    $ diff p3193_head_fails.txt p3193_base_fails.txt   -> (identical)  11 names
    $ diff p3193_head2_fails.txt p3193_base_fails.txt  -> TestP3182_SeqFaultUnregisteredDropsRecord

The unanchored count is 870/869/869 because 119 subtest lines are indented; the artefact states its
anchored convention at `:192` and the instrument applies it. No finding — recorded only because a
reviewer who quotes 870 would be quoting a different instrument.

`TestP3182_SeqFaultUnregisteredDropsRecord` remains a load flake per the brief's four independent
settles. I did not run a fifth.

---

## NEMESIS GATE — hostile attacks, none unaddressed

1. **The receipt is real but the label is a euphemism.** Attacked "PARENT draws" as chain-speak for
   "whoever's log was handy". Refuted from the chain's own text: P31-88 declares those two files as
   its own receipts (P31-88_REGATE.md:273,280,281), P31-91's table names P31-88 "parent", and the
   draws ran in the parent's tree at 8f60907 (rev-parse). Addressed under C1.
2. **The control is in the right file, the wrong paragraph.** Attacked placement by reading 520-600
   as a reader rather than grepping for 8 of 8. The control is at :530-531, indented under the
   7-of-8 line, two lines above the derived sentence — not in a later paragraph. Addressed under C2.
3. **The corrective sentence is itself an unreproducible receipt.** Attacked by running the grep the
   artefact prints, in both forms. The :142 form returns nothing while the sentence above it claims
   one hit. **Not addressed — this is the blocking finding.** C3.
4. **The path defect is the real block and the author hid it.** Attacked by grepping the shipped
   artefact for `p3193_logs` before accepting the brief's premise. It is absent; the defect is in the
   superseded draft and in the parent close. Addressed under THE PATH DEFECT.
5. **The unit grades itself kind.** Attacked by checking that the artefact's own PASS column (`:247`
   etc.) is not what I graded. Every item above was scored from disk, not from `## VERDICT, ITEM BY
   ITEM`; two items (C3, the path) came back different from the author's own score.

Recipient POV: the reader is the next unit on a chain whose last four units died on text. That reader
opens the newest artefact, needs pin + protocol + a file that contains the number, and needs a
command that returns what the sentence says it returns. Three of the four items now give them that.
C3 does not.

---

## FINDINGS

| # | Item | Verdict | Evidence class | Basis |
|---|---|---|---|---|
| C1 | re-pointed receipt | PASS | E1 + E2 | files contain 1 and 2; r1/r2 read 0,0; label is the chain's own term and the tree pin matches |
| C2 | quiet arm's control in the comment | PASS | E1 | :530-531 sit between the 7-of-8 figure and the sentence it licenses; control 8/8/0 with zero breaks; mutant's one red IS the break |
| C3 | meta-claim corrected | **FIX-FIRST** | E1 | statement true and hit re-verified at :562/:560 — but the command printed in the closing sentence (:142) uses unescaped `|` and returns nothing while asserting one hit |
| C4 | process block | PASS | E1 | both premature writes named with resolving citations in the artefact's own A5; author's third instance disclosed, label withdrawn, clean re-run produced |
| — | `p3193_logs/` path | PASS (closed) | E1 | string absent from the shipped artefact; defect belongs to the superseded 11018 B write; parent close's claim is stale |
| — | receipt root declared | non-blocking note | E1 | three families, two roots, no declaration; every receipt reachable from some obvious cwd |
| — | pin on the added control | non-blocking note | E1 | added lines inherit "at 8f60907" while the log is b566d08; trees code-identical (filtered non-comment 0) |

**Blocking, and it is one token.** Fix `:142` to `grep -nE 'of 37|16 of 21|37 of 37'` (or escape the
pipes), append it as a dated CORRECTION block — do not rewrite P31-93_CORRECTIONS.md in place — and
C3 closes. Everything else in this unit is true as written, and the correction of the correction is
the only outstanding item.

I did not manufacture a finding to look rigorous, and I did not re-derive the suite to look thorough:
the code and the draws were already sound, and both came back sound when I looked anyway.

---

## OPEN ITEMS

1. **C3's unescaped grep, one line.** Append-only correction to P31-93_CORRECTIONS.md :142. After it
   lands, the "false positive on the `37 of 37` hit" risk is closed for good and should not be carried
   into a fourth unit.
2. **Pointer at P31-91_PROSE.md:242.** The false receipt remains there with no marker; one line at
   that file's head naming P31-93_CORRECTIONS.md as its supersession closes C1's discoverability gap.
3. **Declare a receipt root** in A6 when that text is next touched (`p3190_logs/`, `p3188_logs/` from
   probe123; `p3193_*` from P31/).
4. **F2 / the measurement instrument** — unchanged. Four independent settles of P3182-family names now
   on disk; a settle signal is still the open design item.
5. **Policy, unruled by the requester after sixteen units** — A3 cleartext identity-selection under
   agent-sec OFF; blind carry-under-`require`. Not decided here, per the brief's hard edge.
6. No push. Branch p30-01/topology-identity remains ahead of origin; artefacts for this unit are
   committed in the review repo, not the product tree.

reviewed_by: reviewer=p3193-text-gate
verdict: FIX-FIRST
verdict_sha_of_head: a0e2d803e2a3665caeec44775e6e0fc456aff1a7
