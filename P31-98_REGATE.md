VERDICT FIX-FIRST /opt/data/tmp/probe123/P31/P31-98_REGATE.md a0e2d803e2a3665caeec44775e6e0fc456aff1a7 suite NOT RUN (no executable byte differs: wt-p3001 HEAD a0e2d80, porcelain 0, dbaaa20..a0e2d80 = 2/0 comment lines; a green line here would certify nothing)

# P31-98 — gate of the three site markers (a0e2d80, base a0e2d80; docs-only)

owner: reviewer=p3197-marker-gate
graded commit: 3b09130 (artefact home /opt/data/plugins/hermes_router), product head a0e2d80
graded objects: P31-91_PROSE.md 22687 B sha256 5ed7bc2cea5c…, P31-93_CORRECTIONS.md 17244 B sha256 9925879529ed…,
                P31-97_MARKERS.md 14458 B, P31-97_UNIT.json 2212 B (committed at 3b09130)
reviewed_by: reviewer=p3197-marker-gate
verdict: FIX-FIRST
verdict_sha_of_head: a0e2d803e2a3665caeec44775e6e0fc456aff1a7

## What is confirmed true at its site (E1, re-run this turn)

Every one of the three fixes was opened at the address a reader lands on, not read from the artefact:

    $ sed -n 1p P31-91_PROSE.md            -> the [SUPERSEDED RECEIPT] marker, 870 chars, row named by content then :242/:243
    $ sed -n 142p P31-93_CORRECTIONS.md    -> [BROKEN COMMAND — DO NOT RUN AS WRITTEN] above the grep
    $ sed -n 143p P31-93_CORRECTIONS.md    -> "P31-89's \"returns nothing\" was FALSE … ONE hit — relay_sec.go:562"
    $ sed -n 60p P31-93_CORRECTIONS.md     -> row by content, "at :242 when this line was written, now :243"
    $ sed -n 68p P31-93_CORRECTIONS.md     -> same form on the CORRECTED ROW line
    $ sed -n 305p P31-93_CORRECTIONS.md    -> "internal/server/* … -> /opt/data/tmp/probe123/wt-p3001/"
    $ sed -n 308p P31-93_CORRECTIONS.md    -> "EXISTS under …/wt-p3001 and MISSES under both roots above"

    $ cd wt-p3001 && grep 'of 37|16 of 21|37 of 37' internal/server/relay_sec.go >/tmp/o1; echo RC=$?; wc -c </tmp/o1
    RC=1
    0
    $ grep -nE 'of 37|16 of 21|37 of 37' internal/server/relay_sec.go; echo RC=$?
    562:	// either: -count=1 quiet over its 37-cell set gave 37 of 37 PASS in one run
    RC=0

The marker's own two new addresses resolve today, as the brief pre-checked and as I re-ran:

    $ grep -n "^## CORRECTION — P31-95" P31-93_CORRECTIONS.md   -> 273
    $ grep -n '\$ grep -nE .of 37' P31-93_CORRECTIONS.md          -> 126, 285

Root resolution, three ways:

    $ ls /opt/data/tmp/probe123/wt-p3001/internal/server/relay_sec.go   -> present (29114 B)
    $ ls /opt/data/tmp/probe123/internal/server/relay_sec.go            -> No such file or directory
    $ ls /opt/data/tmp/probe123/P31/internal/server/relay_sec.go         -> No such file or directory

Row values still true after the repoint (the corrected row states the parent's receipts, not P31-90's):

    $ grep -c '^--- PASS' p3190_logs/p3190_MD_load_c8_r1.log p3190_logs/p3190_MD_load_c8_r2.log  -> 0, 0
    $ grep -c '^--- PASS' p3188_logs/p3188_MD_head_load_c8.log p3188_logs/q_HEAD_MD_load_c8_rep2.log -> 1, 2

Product tree and scope, unchanged:

    $ git -C wt-p3001 rev-parse --short HEAD -> a0e2d80 ; status --porcelain | wc -l -> 0
    $ git show --numstat --format= 3b09130
    1 1 P31-91_PROSE.md / 10 3 P31-93_CORRECTIONS.md / 230 0 P31-97_MARKERS.md / 41 0 P31-97_UNIT.json
    (no relay_sec.go, no P31-17, no policy question decided)

Historical records, sizes and mtimes exactly as the brief states, all predating 12:55:

    19780 10:44:09 P31-92_REGATE / 7309 10:52:04 P31-92_CLOSE / 25219 11:56:12 P31-94_REGATE
    5663 12:03:23 P31-94_CLOSE / 20504 12:38:05 P31-96_REGATE
    worktree blob == HEAD blob for the three tracked ones (fecf323c / 71eeb426 / b8b57ecb): CLEAN

P31-97_MARKERS.md's own verdict lines are the correct form — confirmed, not assumed:

    228: reviewed_by: NONE — authoring unit; the gate is a separate dispatch and no reviewer has read this artefact
    229: verdict: AWAITING-GATE (self-declared placeholder: this line asserts the ABSENCE of a review, not the fact of one)

## Q1 — SECOND-GENERATION STALENESS

**Scored: FIX-FIRST. Yes, and it must be fixed. The :142 marker is a fresh instance of the exact defect it
repairs.**

The marker repairs a line address by citing two line addresses — :273 and :285 — that live in the same file
as itself. Any later insertion above either one destroys both, and the marker becomes the next :142.

Reproduced in scratch copies (`/opt/data/tmp/v2.sh`, run this turn; a 2-line insert at :10 of the corrections
file, a 1-line insert at :20 of the prose file — the same shape as P31-97's own insert above the grep):

    --- T1 heading today ---
    273:## CORRECTION — P31-95 — the grep quoted at :142 matches nothing
    --- T2 -nE form today ---
    126:    $ grep -nE 'of 37|16 of 21|37 of 37' internal/server/relay_sec.go
    285:    $ grep -nE 'of 37|16 of 21|37 of 37' internal/server/relay_sec.go
    --- T3 after inserting 2 lines at :10 ---
    line 273 is: ---
    275:## CORRECTION — P31-95 — the grep quoted at :142 matches nothing
    128:    $ grep -nE 'of 37|16 of 21|37 of 37' internal/server/relay_sec.go
    287:    $ grep -nE 'of 37|16 of 21|37 of 37' internal/server/relay_sec.go
    --- T4 after inserting 1 line at :20 of the prose file ---
    244:| 1 of 8, 2 of 8 PASS under load | 8f60907 | M-D, 6 loops, cell alone, c8 | p3190_MD_load_c8_r1/r2 |
    line 242 is: | 38 of 38 PASS, -count=1 quiet, focused set | 8f60907 | M-D | p3190_MD_focus38_quiet.log |
    line 243 is: | 7 of 8, -count=8 quiet, cell alone | 8f60907 | M-D | p3190_MD_quiet_c8.log |

The marker still reads "(:273 after this line was inserted; the `-nE` command itself at :285)". After two
ordinary insertions, :273 is a horizontal rule and the -nE command is at :287. Same failure mode, one
generation later, and this time the rot is inside the marker whose job is to prevent rot.

The head marker decays the whole two-address narrative at once, not just one number:

The marker says "formerly :242, NOW :243 — :242 is now the '7 of 8, -count=8 quiet' row". After a single
one-line insertion above it, all three statements are wrong: the superseded row is at :244, :243 is the 7-of-8
row, and :242 is the 38-of-38 row. Both halves of the marker point at the wrong rows, in the file a reader
opens first.

**Is citing the heading TEXT alone strictly better: yes, and it is cheap.** The deciding test is uniqueness,
and the two anchors are not equal on it:

    $ grep -c "^## CORRECTION — P31-95" P31-93_CORRECTIONS.md
    1                       <- unique: safe as an anchor
    $ grep -c "grep -nE 'of 37|16 of 21|37 of 37' internal" P31-93_CORRECTIONS.md
    2                       <- 126 and 285: the command text is NOT unique; say "the second" or quote its section

So the rule the next unit should adopt is mechanical, not editorial: **anchor on a string that `grep -c`
returns 1 for; never on a number.** For this marker that means "the section headed CORRECTION — P31-95"
(unique) plus "the -nE form printed in that section" (the command text itself occurs twice, so say *the one
under that heading*, not "at :285"), with both addresses demoted to the same dated-observation form P31-97
correctly used at :60 and :68. Note the heading itself embeds a stale `:142`; that is disclosed in the
artefact's open item 2 and is tolerable **only** because the heading is findable by "grep quoted at" — one
more reason to key on text.

Scale of the exposure, counted rather than asserted (`/opt/data/tmp/P31-98_classify2.py`, every address token
in P31-93_CORRECTIONS.md classified by what it points at):

    $ python3 /opt/data/tmp/P31-98_classify2.py
    TOTAL tokens: 25
    product :562     5
    P31-91 row       4
    self            15
    other-file       1
    document line-addresses (self + P31-91): 19 of 25
    stable content-anchored (product :562): 5

19 of the 25 address tokens point at a line number of a document whose length any edit changes; the five that
are safe are the ones aimed at `relay_sec.go:562`, i.e. at commit-anchored content rather than at a moving
file. That contrast is the answer to Q3 in one line: the only citations in this document that have never
needed repair are the ones keyed to content in a pinned object. The document is otherwise address-keyed, so
one insertion anywhere invalidates most of it at once — the structural reason Q1 is not a local typo.

## Q2 — LEGIBILITY OF THE HEAD MARKER

**Scored: FIX-FIRST.** Legibility is confirmed — the correction is still first and survives the addition. The
marker is not self-sufficient: it never states which value is correct, and the shift notice is now the
majority of the line.

    $ sed -n 1p P31-91_PROSE.md | wc -c          -> 875 B (870 chars, first line of 418)
    sentence 1 ends at                           -> char 228   ("… they read PASS=0 and PASS=0.")
    pointer to P31-93_CORRECTIONS.md at          -> char 284   (33% through the line)
    shift notice begins at                       -> char 364   (42%); it occupies the remaining 506 chars (58%)
    "p3188" anywhere in the marker               -> False
    "PASS=1" / the true 1-and-2 receipts         -> absent

The order is right: falsity (first 228 chars), then where the true row lives (char 284), then the address
history (char 364 onward). A reader who stops at the P31-93 pointer — one third of the way in — has what the
marker exists to give. So the notice has not buried the correction; it is appended after it, and the A1 claim
that the shift is stated by content and demonstrated by `sed -n 242p/243p` holds.

Measured against the brief's actual question — "does it say plainly WHICH value is correct" — the answer is
no, and the marker never did. It says plainly which value is WRONG (PASS=0, PASS=0) and where the replacement
lives; the true receipts (p3188 PASS=1, q_HEAD…rep2 PASS=2) are in the other file. A marker that answers
"which is right" only by sending you elsewhere is a pointer, not a correction — and 58% of an 870-char marker
spent on its own line-number history is the wrong proportion for the one job it has. The fix is subtractive,
not additive: carry the true receipts inline, reduce the :242/:243 narrative to one clause once Q1's
text-anchoring lands. A marker whose length is dominated by its own address history has become the artefact
it was written to criticise.

## Q3 — IS PATCHING ADDRESSES THE RIGHT SHAPE AT ALL?

**Scored: FIX-FIRST (design).** No — stop patching addresses. But do not reissue a consolidated correction
file as "another document": reissue it as the SOLE live authority and freeze the numbers in everything it
supersedes.

The cost, measured from the chain's own history rather than from memory:

    $ git log --format='%s' -12 | grep -iE 'marker|address|repoint|line range|citation' | cut -c1-72
    P31-97: three record fixes, each marker placed at the site a reader land
    P31-96: record gate on P31-95's two appended corrections — FIX-FIRST,
    P31-96: record gate on P31-95's two appended corrections — FIX-FIRST.
    P31-95: append-only repair of two tokens — the BRE grep at P31-93:142
    P31-89: artefact — A2 quote verified mechanically, line range correcte
    P31-89: the three mutation citations corrected against their own pins

Six subject lines, covering four units (P31-96 and P31-89 each committed twice), all of the same class. The
lock-step run since the row was introduced is: P31-94 gate → P31-95 repair → P31-96 gate → P31-97 repair →
P31-98 gate.

Five consecutive units, two of them gates that returned FIX-FIRST on the record layer only, all spent on
where a line is rather than what it says — against a product diff of two comment lines that has not changed
since a0e2d80. P31-96's own gate names the pattern (P31-96_REGATE.md:304): "the record layer, not the code,
is now the weakest link — five record defects across three units." P31-98 adds a sixth (Q1) plus three
defects in this unit's own machine-readable record (R1/R2/R3 below). Additive
markers are the mechanism generating the work: each one is a new line in a document whose other citations
are line numbers, so each one moves the problem to its neighbours. That is why every repair has been
followed by a gate naming the next address.

The append-only objection is real but is not the constraint it looks like. Append-only protects *the record
of what was claimed*; it does not require that every later reader keep resolving stale integers. The shape
that satisfies both:

  1. One new file — call it the citation index — that states, for each live claim, the claim, the true
     receipt, and a CONTENT anchor. It is the single live authority.
  2. Declare in it, in one sentence, that no line number in any P31-9x record is live from that date, and
     that the older documents are historical. Not a rewrite: a scope declaration. This is exactly the move
     P31-97 already used one level down when it repointed :60 and :68 to the row by content.
  3. Every marker from then on points at the index by anchor. No new markers that cite numbers.

That is not a second authority — it is the same authority, moved to the layer where it cannot rot, with the
old layer demoted in writing. The alternative in the brief (a consolidated file that "supersedes the row
tables wholesale" while the row tables stay live) *would* create a second authority, and is the one shape to
avoid. The successor to five address-repair units is not a sixth; it is a change of citation key.

## Record layer — three defects in this unit's own record (in scope: this is what P31-98 grades)

**R1. The shipped P31-97_UNIT.json asserts a resolution that is false.** Committed at 3b09130:

    $ git show 3b09130:P31-97_UNIT.json | grep -E '"repo"|resolved|"lines_added"|"lines_removed"'
      "head_sha_resolved": true,
      "lines_added": 8,
      "lines_removed": 3,
      "repo": "/opt/data/plugins/hermes_router",

    $ git -C /opt/data/plugins/hermes_router cat-file -t a0e2d80
    fatal: Not a valid object name a0e2d80

    $ python3 /opt/data/profiles/orchestrator/scripts/unit_record.py --unit P31-97 \
        --repo /opt/data/plugins/hermes_router --close /opt/data/tmp/probe123/P31/P31-97_CLOSE.md --out /tmp/u97b.json
    -> resolved False   files_touched []   lines None / None

The record names a repo that cannot resolve the sha it records, and sets `head_sha_resolved: true` for it.
The brief's own fact — "REPO HEAD 3b09130 is an artefact commit in /opt/data/plugins/hermes_router, the
SEVENTH wrong-home" — is the cause: the record instrument defaulted its repo to the artefact home, which
holds the docs but not the product commit. This is the same class the parent says it just fixed (a derived
field is only as true as its anchor), one field over.

**R2. `8 / 3` is not reproducible from any anchor I could find, and the artefact's own arithmetic says 11/4.**

    $ git diff --numstat 3b09130^ 3b09130 -- P31-91_PROSE.md P31-93_CORRECTIONS.md
    1	1	P31-91_PROSE.md
    10	3	P31-93_CORRECTIONS.md
    $ git diff --numstat 3b09130^ 3b09130 -- P31-91_PROSE.md P31-93_CORRECTIONS.md | awk '{a+=$1;r+=$2}END{print a"/"r}'
    11/4
    $ git diff --shortstat 3b09130^ 3b09130 -- P31-91_PROSE.md P31-93_CORRECTIONS.md
     2 files changed, 11 insertions(+), 4 deletions(-)
    $ git diff --numstat 3b09130^ 3b09130 | awk '{a+=$1;r+=$2}END{print a"/"r}'    # all four files
    282/4
    $ sed -n '153,154p' P31-97_MARKERS.md
        P31-91: deletions=1 insertions=1     (the existing head marker, extended)
        P31-93: deletions=3 insertions=10    (the :60 repoint, the :68 repoint, the roots-intro sentence

The artefact's own decomposition — 1/1 and 10/3 — sums to 11/4, exactly what `git` reports. The record
ships 8/3. I tried the obvious alternative anchors and none yields it: two docs 11/4, all four files 282/4,
and adding `-w` or `--ignore-blank-lines` changes nothing (11/4 on all four variants). I therefore do not
call 8/3 false; I call it unmeasured — a number in a field the record presents as mechanical, that the same
commit's diff contradicts and no command in the artefact derives. That is E4 behind a load-bearing record
field, which is the defect class this chain keeps producing. Either print the derivation or print 11/4.

**R3. The correction landed outside version control, so the tracked record still carries R1 and R2.**

    $ git ls-files | grep -cE "P31-9[56]_UNIT.json"                  -> 0
    $ git ls-files | grep -c P31-97_UNIT_RECORD_CORRECTION            -> 0
    $ git status --porcelain                                          -> clean (nothing pending to fix it)
    /opt/data/tmp/probe123/P31/P31-97_UNIT.json (13:23) : repo wt-p3001, files [], 0 / 0

The re-derived copies live in /opt/data/tmp and were written at 13:18–13:23, after the 12:56 commit. The
repo's tracked P31-97_UNIT.json is therefore still the pre-correction object, and a reader of the record
layer — the layer this whole chain is about — sees 8/3 and `resolved: true`.

**On the instrument fix itself: mechanism right, repo argument still unanchored.** Anchoring on the declared
base instead of `head^` is correct and I reproduced both directions:

    P31-93 -> parent dbaaa20  files [internal/server/relay_sec.go]  2 / 0     (real diff still charged)
    P31-97 -> parent a0e2d80  files []                              0 / 0     (docs-only empty)

But `--repo` is the remaining plausible default: pointed at the artefact home (the only repo holding these
docs) the instrument reports `resolved False, files [], None/None`; pointed at wt-p3001 it reports `0/0,
files []` — which is a *different* falsehood, because this unit did touch two documents. Neither run
describes the unit. The record needs two anchors — the commit's repo and the docs' repo — or the docs must be
committed where the head lives. That is R1/R2 restated as a design defect, not a data-entry slip.

## Doc-only item — withdrawn before commit (my own draft error, recorded not deleted)

My draft carried a finding that the artefact's "7 historical `:242` citations … in gate/close records" was
really 11. Measured properly, the artefact is exactly right and my number was the sum of the gate/close
subset plus two files it names separately in the same paragraph:

    $ grep -c ':242' P31-92_REGATE 2 / P31-92_CLOSE 2 / P31-94_REGATE 2 / P31-94_CLOSE 1   -> 7  (the artefact's claim)
    $ grep -c ':242' P31-91_PROSE_CORRECTION 1 / P31-95_CORRECTIONS 3                       -> 4  (named separately)

Seven gate/close citations, plus four in the two documents the artefact goes on to discuss by name
("P31-91_PROSE_CORRECTION quotes the row inline… P31-95_CORRECTIONS already says :242 then, :243 now"). Its
sentence is accurate. I withdrew the finding rather than shipping it; P31-96 was FIX-FIRST partly on a scale
claim that one command contradicted ("five prior units cite :142", measured: one), and I will not add another
instance of that class in the act of grading it.

## Nemesis gate — three attacks, all addressed

1. **"The marker could be right about :273/:285 and wrong about what a reader does there."** Ran the
   reader's move: `grep -n` for the heading and the -nE form, then `sed -n` those lines. Both land as stated
   today. The finding is not that the marker is wrong now; it is that it is wrong after any insertion — which
   is what Q1 demonstrates with the scratch copy rather than with argument.
2. **"A docs-only unit has nothing to gate, so PASS with a note is the proportionate verdict."** Rejected:
   the artefact ships a durable record, and that record's own fields are false today (R1) and unreproducible
   today (R2). Grading the prose PASS while the machine-readable record is wrong is the read-the-diff
   failure this chain keeps committing.
3. **"Fix Q1 by adding a note to the marker — cheap, no design change."** Rejected on the chain's own
   evidence: that is precisely the move that produced P31-95 → P31-96 → P31-97 → P31-98. A sixth additive
   marker would be the sixth unit on the same defect. Q1's answer is a change of citation key, and it is
   cheap only if done once.

## Fix list (minimal, in order)

1. **Q1** — replace the :273/:285 citations in the :142 marker (and the :242/:243 pair in the head marker)
   with content anchors that `grep -c` returns 1 for; demote every number to "at :N when this line was
   written". No new marker file.
2. **R1/R2/R3** — commit the re-derived unit records into the artefact repo so the tracked record matches the
   corrected copy, set `head_sha_resolved` from the repo that actually contains the head, and either produce
   the 8/3 derivation as a command or replace it with the measured 11/4.
3. **Q2** — state the correct receipt inline in the head marker (p3188 PASS=1, q_HEAD…rep2 PASS=2) so a
   reader need not open a second file; that also shrinks the 58% bookkeeping tail.
4. **Q3** — one citation-index file, declared the sole live authority, with an explicit sentence that no line
   number in any P31-9x record is live from that date. Not a wholesale reissue beside live tables.

## Suite

NOT RUN, and none is owed. `wt-p3001` is at a0e2d80, porcelain 0; `dbaaa20..a0e2d80` is 2 insertions in one
comment block, which predates this unit and was gated. This unit changed no executable byte, so a suite would
re-measure an unmodified tree and produce a line that certifies nothing about the work graded here.

## Hard edges respected

No product patch, no push, no arm/close, P31-17 untouched, neither policy question decided (blind
carry-under-`require`; A3 cleartext identity-selection under agent-sec OFF — still unruled). Reviewed in my
own scratch worktrees under /tmp; wt-p3001 read-only.

reviewed_by: reviewer=p3197-marker-gate
verdict: FIX-FIRST
verdict_sha_of_head: a0e2d803e2a3665caeec44775e6e0fc456aff1a7
