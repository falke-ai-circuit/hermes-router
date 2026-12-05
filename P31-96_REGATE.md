VERDICT FIX-FIRST /opt/data/tmp/probe123/P31/P31-96_REGATE.md a0e2d803e2a3665caeec44775e6e0fc456aff1a7 suite NOT RUN (docs-only unit: a0e2d80 vs dbaaa20 = 2 comment lines, porcelain 0; a suite measures nothing here) — graded objects P31-93_CORRECTIONS.md 15814 B sha256 a929d17b7a023177464e76ccbbed5e528c90c8c8fda6e5cf5aa5e39b0f8121cd, P31-91_PROSE.md 22178 B sha256 4bfa668cecfeb9de124d2ab59cc22118665284d6080f23c6e926f5d44e4d54bb

# P31-96 — record gate on P31-95's two appended corrections

**Unit:** reviewer=p3195-record-gate
**Object graded:** a0e2d803e2a3665caeec44775e6e0fc456aff1a7, base dbaaa2010f0e9c801fef7924689b5607082017d2
**Repo:** /opt/data/tmp/probe123/wt-p3001 (HEAD a0e2d80, `git status --porcelain` -> 0 lines)
**Product diff:** `git diff --stat dbaaa20 a0e2d80` -> `internal/server/relay_sec.go | 2 ++` — comment lines only, as the commit claims
**Research leg:** NONE. Every figure below was re-measured from objects on disk in this turn.

## HOME DISCIPLINE — the wake line and the real object

The brief's FACT holds, verified:

    $ git -C /opt/data/tmp/probe123/wt-p3001 cat-file -t 590657c
    fatal: Not a valid object name 590657c
    $ git -C /opt/data/plugins/hermes_router cat-file -t 590657c
    commit

590657c is an artefact commit in the artefact repo; the probe head is a0e2d80. The two artefact
copies are byte-identical, so grading either home grades the same bytes:

    P31-91_PROSE.md        repo=ed3846efea4c80da9e655da129b6a851  tmp=ed3846efea4c80da9e655da129b6a851
    P31-93_CORRECTIONS.md  repo=ccd65c8fa15b5240435029ee04afe9a6  tmp=ccd65c8fa15b5240435029ee04afe9a6
    P31-95_CORRECTIONS.md  repo=ba69c044365db6d10c01caecee06993a  tmp=ba69c044365db6d10c01caecee06993a

---

## Q1 — IS THE APPEND GENUINELY APPEND-ONLY, AND DOES THE BLOCK CORRECT :142? — PARTIAL

**Append-only: YES, verified twice, and the second witness is independent of the parent's own hash.**

    $ head -c 13877 P31-93_CORRECTIONS.md | md5sum
    09abc4fd5de65166bc61d136c9cf4719  -

    $ head -c 13877 P31-93_CORRECTIONS.md | sha256sum
    21d096c3daa7132b3558bda03c1c62e7ab935c577f8d35d9b52c23679749d350  -

`21d096c3daa7` is what P31-94_REGATE.md:1 recorded for the 13877 B object *before* this unit existed,
so the prefix is intact against history, not merely against a hash the parent printed about itself.
Boundary is clean — the cut lands after a newline, no token is split:

    $ od -An -c -j 13870 -N 12 P31-93_CORRECTIONS.md
       1   5   ]   `   )   .  \n  \n   -   -   -  \n

**Does the block correct :142? NO — it corrects by instruction, not by repair. The reader who
opens :142 is still handed a command that returns nothing, and the sentence beside it asserts the
opposite of what that command returns.** I ran the printed text verbatim, in the worktree:

    === READER ACTION: verbatim command text printed at P31-93_CORRECTIONS.md:142 ===
    grep 'of 37|16 of 21|37 of 37' internal/server/relay_sec.go
    RC=1
    stdout_bytes=0

Correct forms, both confirmed:

    $ grep -nE 'of 37|16 of 21|37 of 37' internal/server/relay_sec.go
    562:	// either: -count=1 quiet over its 37-cell set gave 37 of 37 PASS in one run
    RC_nE=0
    $ grep 'of 37\|16 of 21\|37 of 37' internal/server/relay_sec.go
    	// either: -count=1 quiet over its 37-cell set gave 37 of 37 PASS in one run
    RC_esc=0

So :142 reads "…was FALSE. `grep 'of 37|16 of 21|37 of 37'` over the committed file returns ONE
hit" — a zero-byte command presented as evidence of one hit. The correction sits 135 lines below at
:277 and :142 carries no pointer to it.

**Mitigation, stated because it is real and I will not overstate the defect:** grepping the broken
command text does surface both the defect and its correction —

    $ grep -n "grep 'of 37|16 of 21|37 of 37'" P31-93_CORRECTIONS.md
    142:    P31-89's "returns nothing" was FALSE. `grep 'of 37|16 of 21|37 of 37'` over the committed
    277:    $ grep 'of 37|16 of 21|37 of 37' internal/server/relay_sec.go

A reader who greps the file for the command lands on both lines. A reader who jumps to :142 because
five prior units cite ":142" lands on the wrong form alone. That is the same reader class the unit
exists to protect. **Fix:** put the correction *at* :142 — a one-line marker above the quoted
command ("BROKEN FORM BELOW — BRE pipes are literal; corrected at :277, RC=0 there") — since :142 is
cited by name from outside this file and cannot be assumed to be read in sequence. Appending is
correct for preserving history; a marker at the site is what makes the append reach the reader.

**Correction to my own first draft, since it is the exact class of error under review:** I wrote
"five prior units cite :142" and could not support it. Measured, exactly one document outside this
file names the address:

    $ grep -rn 'P31-93_CORRECTIONS.md:142\|P31-93:142' *.md
    P31-94_CLOSE.md:87:   P31-93_CORRECTIONS.md:142's grep to the `-nE` form already printed at :126 — after this the
    P31-96_REGATE.md:50:    === READER ACTION: verbatim command text printed at P31-93_CORRECTIONS.md:142 ===

One real external citation, not five. The defect stands on its own — a zero-byte command presented
as an "ONE hit" receipt misleads any reader who opens :142, whether or not anything links to it — but
the scale claim I first wrote was false and is withdrawn here rather than left to be caught by the
next gate.

## Q2 — IS A ONE-LINE HEAD MARKER SUFFICIENT SUPERSESSION? — MARKER IS, THE INSERTION IS NOT

Placement achieves discoverability. Both reader paths find it:

    $ grep -n 'p3190_MD_load_c8' P31-91_PROSE.md
    1:[SUPERSEDED RECEIPT] ... That receipt is CORRECTED in .../P31-93_CORRECTIONS.md ...
    243:| 1 of 8, 2 of 8 PASS under load | 8f60907 | M-D, 6 loops, cell alone, c8 | p3190_MD_load_c8_r1/r2 |
    $ wc -l P31-91_PROSE.md
    418 P31-91_PROSE.md

A grep for the false receipt hits line 1 as well as :243, and a linear reader meets it before
anything else. Head placement is right and I would not move it.

**But the insertion is not free.** Adding one line at the head shifted every line below it by +1, and
nine citations across five files still address :242, which is now a different — and TRUE — row:

    $ grep -o ':242' P31-92_REGATE.md P31-92_CLOSE.md P31-93_CORRECTIONS.md P31-94_REGATE.md P31-91_PROSE_CORRECTION.md | wc -l
    9

    $ awk 'NR==241||NR==242||NR==243' P31-91_PROSE.md
    241|| 38 of 38 PASS, -count=1 quiet, focused set | 8f60907 | M-D | p3190_MD_focus38_quiet.log |
    242|| 7 of 8, -count=8 quiet, cell alone | 8f60907 | M-D | p3190_MD_quiet_c8.log |
    243|| 1 of 8, 2 of 8 PASS under load | 8f60907 | M-D, 6 loops, cell alone, c8 | p3190_MD_load_c8_r1/r2 |

A reader who follows any of those pointers now lands on a row that is true:

    --- reader follows it: open P31-91_PROSE.md:242 AS IT NOW STANDS ---
    | 7 of 8, -count=8 quiet, cell alone | 8f60907 | M-D | p3190_MD_quiet_c8.log |
    --- reader runs the count on THAT receipt ---
    PASS lines: 7
    FAIL lines: 1

Seven PASS, one FAIL, exactly what that row says. **No false information reaches that reader — they
land on the wrong row, not on a lie.** And where the address matters most, the row is quoted inline
anyway, so the content is safe even when the number is stale: P31-93:68 heads a block that reprints
the replacement row in full at :73, and P31-91_PROSE_CORRECTION.md:13 quotes the original row at :15
before correcting it. Both are self-identifying by content.

**Two things I checked before calling this a defect, and both cut against the finding.** (1) The
marker already states the shift in its own words — "line 242 before this marker, line 243 after it"
— so a reader who reaches it can reconcile either address. (2) Four of the nine citations sit in
P31-92_REGATE.md, P31-92_CLOSE.md and P31-94_REGATE.md, which are historical gate records whose `:242`
was correct when written; repointing them would be an in-place edit of a record, the exact practice
this chain forbids. **So they are not defects and my fix list must not touch them.**

What survives is narrower and entirely inside live correction documents: P31-93_CORRECTIONS.md:60
("the receipt printed at P31-91_PROSE.md:242 — contains 0 and 0") states figures for a receipt that
is not at :242 any more, and :68 calls itself "replacement for the single row at …:242". The
surrounding lines at :53-56 and :73 print the right logs and the right row, so no reader is stranded
— but the address is wrong in a document that exists to be the corrected authority. **Fix, one line,
additive:** change :60 and :68 to name the row by its figure, not its line number — "the row
`1 of 8, 2 of 8 PASS under load` (line 243; :242 before P31-95's head marker)". Nothing else in the
nine citations needs touching.

## Q3 — DO THE DECLARED RECEIPT ROOTS RESOLVE EVERY PATH? — SUFFICIENT, ONE SCOPE OVERREACH

Three receipts, each resolved from the declared roots:

    --- R1: p3190_logs/p3190_MD_quiet_c8.log ---
    EXISTS  p3190_logs/p3190_MD_quiet_c8.log
    --- R1b: same token as printed bare in the table ---
    NOT at probe123 root / NOT at P31/ / EXISTS at p3190_logs/
    --- R2: p3188_logs/q_HEAD_MD_load_c8_rep2.log ---
    EXISTS  p3188_logs/q_HEAD_MD_load_c8_rep2.log
      bare token found at: p3188_logs/
    --- R3: p3193_SRVSUITE_head.log ---
    EXISTS  P31/p3193_SRVSUITE_head.log

All three resolve, and bare tokens are unambiguous — no token exists at more than one declared root,
so a reader cannot pick the wrong copy:

    p3190_MD_load_c8_r1.log : copies=1 roots:[ p3190_logs/ ]
    p3190_MD_load_c8_r2.log : copies=1 roots:[ p3190_logs/ ]
    p3190_MD_quiet_c8.log   : copies=1 roots:[ p3190_logs/ ]
    p3190v2_CONTROL_quiet_c8.log : copies=1 roots:[ p3190_logs/ ]
    p3188_MD_head_load_c8.log    : copies=1 roots:[ p3188_logs/ ]

`p3193_logs/` does not exist and the block says so; the count claim verifies as far as it can —
`grep -c 'p3193_logs' P31-93_CORRECTIONS.md` -> 2, and both hits are the two denying sentences in
that paragraph (:305 and :307), which is what the paragraph claims ("it returns 1 afterwards… THIS
paragraph"). The pre-block count of 0 is not re-derivable from the current file; P31-94_REGATE.md:298
recorded it before the block, and that is the strongest available witness.

**The overreach:** the block opens "the paths this artefact cites" but does not cover the receipt the
whole artefact rests on — the product file the greps at :126, :284 and :290 run against. From the
declared roots it does not resolve:

    /opt/data/tmp/probe123/internal/server/relay_sec.go      : MISSING
    /opt/data/tmp/probe123/P31/internal/server/relay_sec.go  : MISSING
    /opt/data/tmp/probe123/wt-p3001/internal/server/relay_sec.go : EXISTS

No undeclared cwd is needed, because the cwd is declared — at :14 (`$ cd
/opt/data/tmp/probe123/wt-p3001`) and at :4 (branch/wt-p3001), 288 lines above the roots block. So
Q3 is **sufficient**: a reader can resolve every path from the file. But the block's own scope
sentence is false, and that is the third instance in this unit of a record claiming wider coverage
than it delivers. **Fix:** one line in the block — `internal/server/* -> /opt/data/tmp/probe123/wt-p3001/ (the worktree at :14)`.

## Q4 — IS AN APPENDED CORRECTION SUFFICIENT FOR A FALSE SIZE/HASH IN A CLOSE RECORD? — NOT AS APPLIED

I re-measured both sides myself:

    full bytes:            22178
    line1 bytes:             366
    tail -n +2 bytes:      21812
    tail -n +2 sha256:     f326acebbce4f2fed6f492aa26004b04eb0e9652d0dbf116a0e069b3ae568d61

So the brief's numbers are exact and `P31-91_CLOSE.md:7-8`'s `20282 B` / `748a5a29…` describes no
object on disk. That hash appears only where it is repeated — nowhere as a measurement:

    P31-91_CLOSE.md:8               sha256 748a5a29…
    P31-91_CLOSE_SIZE_CORRECTION.md:11   (quoting the defective line)
    P31-91_PROSE_CORRECTION.md:4    sha256 748a5a29…          <- propagated into a CORRECTION document
    P31-91_CLOSE_SIZE_CORRECTION.md:23  "`748a5a29` is 1530 B smaller and matches no object I can reach"

And the correction the unit applied is silent at the site it corrects:

    $ grep -c 'SIZE_CORRECTION\|SUPERSEDED' P31-91_CLOSE.md
    0

**Verdict on the question asked:** an appended correction is the right *form* and is sufficient as a
correction — no in-place edit, the true identity is recoverable and now measured twice independently
(20282 + marker arithmetic, and my own `tail -n +2`). It is **not sufficient as applied**, because the
defective record carries no marker pointing at its correction (measured: 0 hits) and the false pair
propagated into P31-91_PROSE_CORRECTION.md:3-4, itself a correction document, which no correction
names as also carrying it. The file the chain reads as the record of truth still states, unqualified,
a size and hash that match nothing. **Not blocking** — nothing downstream depends on the size, and
the artefact's real identity is pinned by three independent measurements. **FIX-FIRST, one line at
P31-91_CLOSE.md:7** pointing at P31-91_CLOSE_SIZE_CORRECTION.md, plus the same pointer at
P31-91_PROSE_CORRECTION.md:3.

**Is the parent's record error rate now the bigger defect than anything left in the code?** Yes —
plainly, and this is not over-reading two instances. Counted, not characterised: (1) P31-91_CLOSE.md
20282/748a5a29 matches no object; (2) the p3193_logs/ path attributed to this artefact that the file
never contained; (3) eight `:242` citations now address the wrong row, two of them inside a
correction document, created by this unit; (4) P31-95_CORRECTIONS.md:84 claims "38 lines" for an
append that measures 40 (`tail -c 1937 | wc -l` -> 40; 39 excluding the leading blank). Four defects
in the record layer across three units. Code side, at the same head: the diff is two comment lines,
`porcelain 0`, and the only contested command is settled twice by my own runs above (unescaped RC=1,
0 bytes; `-nE` RC=0, one hit at :562). **Nothing is outstanding in the product.** The instrument that
reports on the product is now less reliable than the product. That is a real inversion, and per the
brief's own METHOD — a receipt is only a receipt if the file it names contains the number — three of
the four defects are of that kind.

## PLACEHOLDER CHECK — the child's verdict lines are placeholders, not a claim of review

    $ tail -3 P31-95_CORRECTIONS.md
    reviewed_by: NONE — authoring unit, gate is a separate dispatch
    verdict: AWAITING-GATE (self-declared; no reviewer has read this artefact)
    verdict_sha_of_head: a0e2d803e2a3665caeec44775e6e0fc456aff1a7

Unambiguous on their face: `NONE`, and a parenthetical that says no reviewer has read it. They assert
the absence of review, not its presence. close_gate.py's refusal is the gate working —

    $ grep -n 'VERDICTS' /opt/data/profiles/orchestrator/scripts/close_gate.py
    20:VERDICTS = {"PASS", "FIX-FIRST", "NEEDS-REVIEW"}

`AWAITING-GATE` is outside the legal set, so the header was rejected rather than booked as a close.
**PASS** on this item, and the refusal is the correct behaviour, not a formatting nuisance: a gate
that accepts an author's placeholder as a verdict is the rubber-stamp failure this chain has already
paid for once.

---

## FINDINGS

| # | Finding | Evidence | Class |
|---|---|---|---|
| F1 | Head-marker insertion shifted P31-91_PROSE.md by +1 line. Of 9 `:242` citations, 6 sit in historical gate records (P31-92_REGATE 2, P31-92_CLOSE 2, P31-94_REGATE 2 — correct when written, not defects), 2 in P31-93_CORRECTIONS.md:60 and :68, and 1 in P31-91_PROSE_CORRECTION.md which quotes the row inline and is self-identifying. The two live ones now give figures and a "replacement for" claim for a row no longer at :242. No reader receives false information: the row they land on is true, and P31-93:53-56 and :73 print the correct logs and row inline | `grep -o ':242' \| wc -l` -> 9, split 2/2/2/2/1; `awk NR==242` -> 7-of-8 row, receipt PASS=7 FAIL=1 | E1 |
| F2 | :142 still prints the broken grep and asserts ONE hit beside it; correction at :277, no pointer at :142. Copying the printed command yields RC=1, 0 bytes | verbatim run -> RC=1, stdout_bytes=0; corrected forms RC_nE=0 (one hit, :562), RC_esc=0 | E1 |
| F3 | RECEIPT ROOTS scope sentence overreaches: the product file its own greps run against resolves from no declared receipt root (the worktree is declared 288 lines earlier at :14, so no undeclared cwd is needed) | wt-p3001/internal/server/relay_sec.go EXISTS; probe123/ and P31/ MISSING | E1 |
| F4 | P31-91_CLOSE.md carries no marker to its own size correction (0 hits); the false 20282/748a5a29 pair also propagated to P31-91_PROSE_CORRECTION.md:3-4, which no correction names | `grep -c 'SIZE_CORRECTION\|SUPERSEDED' P31-91_CLOSE.md` -> 0; `748a5a29` at 4 paths | E1 |
| F5 | **WITHDRAWN — my own error, falsified by my own last command.** I first scored P31-95_CORRECTIONS.md:84's "38 lines" as matching no counting convention. It does: the append is 40 newlines, and 40 minus the leading blank and the `---` separator is exactly 38. Both the parent's close and the brief state 38. The append size (+1937) and byte counts are correct | `tail -c 1937 \| wc -l` -> 40; `echo $((40-2))` -> 38. Not a defect | E1 |

**Verified and not at issue:** append-only integrity against an independent pre-unit witness
(`21d096c3daa7` at 13877 B, recorded in P31-94 before this unit); both corrected greps reproduce
(RC_nE=0 one hit at :562, RC_esc=0); all three sampled receipts resolve from declared roots with no
ambiguous duplicate; product tree unchanged (`git diff --stat dbaaa20 a0e2d80` -> 2 comment lines,
porcelain 0); placeholder lines assert absence of review; the 37-of-37 sentence at :562 is
documentation of base-pin instability, not a property claim — not re-derived here, settled twice
already.

**Minimal fix list (no body rewritten, all additive):**
1. P31-91_PROSE.md: extend the existing head marker with the +1 shift notice and a content-anchored
   name for the superseded row.
2. P31-93_CORRECTIONS.md: one marker line above :142's quoted command naming it BROKEN and pointing
   at :277; repoint :60 and :68 to the row by content.
3. P31-93_CORRECTIONS.md RECEIPT ROOTS block: add the worktree root for `internal/server/*`.

**Withdrawn from my first draft, recorded so the next gate does not inherit it:** a fifth item
telling the parent to change "38" at P31-95_CORRECTIONS.md:84. That finding was wrong — 40 newlines
minus the leading blank and the `---` separator is exactly 38, so the claim is defensible and
nothing needs changing. I also withdrew a scale claim ("five prior units cite :142"; measured, one
does) and corrected "280 lines earlier" to 288. Three errors of my own in one gate, all caught by
running the command instead of asserting the number.

## VERDICT

**FIX-FIRST.** Both edits do what the commit says and the append-only discipline is sound — verified
against history, not against the author's own hash. The defects are all in the record layer, and the
largest one is inherited rather than created: :142 still hands a reader a command that returns
nothing while asserting one hit beside it, and the unit's correction sits 135 lines away with no
pointer at the site — the address cited from outside this file by P31-94_CLOSE.md:87. The unit's own
additions cost a line-shift that
left two addresses in P31-93 stale (:60, :68), which is a narrow defect in a corrected-authority
document — the reader lands on the wrong row, never on a false one. Q1 part-satisfied (append-only
yes, :142 still misleading), Q2 marker placement correct and the insertion's cost under-stated, Q3
sufficient with a scope overreach, Q4 correction form right but unpointed at P31-91_CLOSE.md and
propagated into a second document. No product byte is at issue and no suite was warranted.

**OPEN ITEM:** the record layer, not the code, is now the weakest link — five record defects across
three units against a clean two-line comment diff. Repair the additive list above before the next
gate. Two of the five (F4, F5) are mechanical: sizing any further docs-only unit's acceptance on
hash-matches-disk and on line-count-matches-bytes would have caught both before dispatch.

reviewed_by: reviewer=p3195-record-gate
verdict: FIX-FIRST
verdict_sha_of_head: a0e2d803e2a3665caeec44775e6e0fc456aff1a7
