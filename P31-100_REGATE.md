VERDICT FIX-FIRST /opt/data/tmp/probe123/P31/P31-100_REGATE.md a0e2d803e2a3665caeec44775e6e0fc456aff1a7 suite NOT RUN (no executable byte differs: wt-p3001 HEAD a0e2d80, porcelain 0, dbaaa20..a0e2d80 = 2/0 comment lines; no green line is produced because there is nothing for one to certify)

# P31-100 — gate of P31-99's four record fixes, two heads graded

owner: reviewer=p3199-index-gate
product head graded: a0e2d803e2a3665caeec44775e6e0fc456aff1a7 (wt-p3001, porcelain 0)
docs head graded: a1c63fcc08db888c0f2b47c0a6e19eed41178079 (/opt/data/plugins/hermes_router, porcelain 0)
commits in scope: d187886 (fix), 5fa81dc (follow-up correcting the child's first attempt), a1c63fc (markers -> index by anchor)
artefact graded: /opt/data/tmp/probe123/P31/P31-99_RECORDS.md — 15136 B, sha256 e60427519f15def28ff3c28fc8f87a733d3cbb27f69d3aa9fa600a94d5211115 (matches the close's stated figure)
method: every number below was produced by running the command in the form the document prints it, against the SHIPPED blob at a1c63fc, never the /opt/data/tmp working copies.

Grade-from-blob control, so the wrong-repo failure is not inherited (the parent's two working-copy objects happen to be
byte-identical this time, which is a fact I measured rather than assumed):

    $ git show a1c63fc:P31-91_PROSE.md | sha256sum | cut -c1-16        -> 1cefd3110085e8bd
    $ sha256sum /opt/data/tmp/probe123/P31/P31-91_PROSE.md | cut -c1-16 -> 1cefd3110085e8bd
    $ git show a1c63fc:P31-93_CORRECTIONS.md | sha256sum | cut -c1-16        -> b3e769b490c292ce
    $ sha256sum /opt/data/tmp/probe123/P31/P31-93_CORRECTIONS.md | cut -c1-16 -> b3e769b490c292ce
    $ git show a1c63fc:P31_CITATION_INDEX.md | sha256sum | cut -c1-16        -> 631e1df5b9a5f619
    $ sha256sum /opt/data/tmp/probe123/P31/P31_CITATION_INDEX.md | cut -c1-16 -> 631e1df5b9a5f619
      (and that /tmp path is a SYMLINK to the repo file: `lrwxrwxrwx ... P31_CITATION_INDEX.md -> /opt/data/plugins/hermes_router/P31_CITATION_INDEX.md`, so it cannot drift. The wrong-home defect is genuinely inverted for the index; the records are plain copies.)

## What is confirmed true, measured at the shipped blob (the brief's A1-A6)

A1 — numeric anchors killed, and no offset moved:

    $ git show a1c63fc:P31-91_PROSE.md | grep -c '^| 1 of 8, 2 of 8 PASS under load'   -> 1
    $ git show a1c63fc:P31-93_CORRECTIONS.md | grep -c '^## CORRECTION'                -> 1
    $ git show a1c63fc:P31-93_CORRECTIONS.md | grep -c '^## A2 — CORRECTION 1'         -> 1
    $ git show a1c63fc:P31-91_PROSE.md | grep -c 'NOW :243'                            -> 0
    $ git show a1c63fc:P31-91_PROSE.md | grep -c 'formerly :242'                       -> 0
    $ git show a1c63fc:P31-93_CORRECTIONS.md | grep -c ':273 after this line'          -> 0
    $ for c in 3b09130 a1c63fc; do git show $c:P31-91_PROSE.md | wc -l; done           -> 418, 418
    $ for c in 3b09130 a1c63fc; do git show $c:P31-93_CORRECTIONS.md | wc -l; done     -> 315, 315

The :142 marker's own printed command, run literally from the repo root:

    $ grep -n '^## CORRECTION' P31-93_CORRECTIONS.md
    273:## CORRECTION — P31-95 — the grep quoted at :142 matches nothing        (returns exactly one line, as the marker claims)

A2/R1/R2/R3 — the tracked objects are corrected:

    $ git show a1c63fc:P31-97_UNIT.json | grep -nE '"lines_added"|"lines_removed"'
    29:      "lines_added": 282,      30:      "lines_removed": 4      <- docs_commit.commit_total, all four files
    34:    "lines_added": 11,         35:    "lines_removed": 4,     <- docs_commit, the unit's two documents
    52:  "lines_added": 11,           53:  "lines_removed": 4,       <- top level (= the docs figure, but see Q2)
    65:    "lines_added": 0,          66:    "lines_removed": 0,       <- product_diff, base == head
    $ git diff --numstat 3b09130^..3b09130 -- P31-91_PROSE.md P31-93_CORRECTIONS.md
    1	1	P31-91_PROSE.md
    10	3	P31-93_CORRECTIONS.md                                   (sum 11/4 — the number the record now carries)
    $ git ls-files | grep -c 'P31-97_UNIT_RECORD_CORRECTION'  -> 1
    $ git ls-files | grep -cE 'P31-9[567]_UNIT.json'          -> 3
    $ git -C wt-p3001 cat-file -t a0e2d80                     -> commit
    $ git -C hermes_router cat-file -t a0e2d80                -> fatal: Not a valid object name a0e2d80

The 8/3 field is gone; the surviving "8/3" strings are prose naming the superseded value in order to deny it, which is correct.

A4 — receipts inline and correct:

    $ grep -c '^--- PASS' /opt/data/tmp/probe123/p3188_logs/p3188_MD_head_load_c8.log    -> 1
    $ grep -c '^--- PASS' /opt/data/tmp/probe123/p3188_logs/q_HEAD_MD_load_c8_rep2.log   -> 2
    $ grep -c '^--- PASS' /opt/data/tmp/probe123/p3190_logs/p3190_MD_load_c8_r1.log      -> 0
    $ grep -c '^--- PASS' /opt/data/tmp/probe123/p3190_logs/p3190_MD_load_c8_r2.log      -> 0

A5 — the index exists, is tracked, and declares itself:

    $ git ls-files | grep -c 'P31_CITATION_INDEX.md'  -> 1
    $ git show a1c63fc:P31_CITATION_INDEX.md | sed -n 1p -> "# P31_CITATION_INDEX — the sole live authority for every live claim in the P31-9x chain"
    demotion sentence present at §SCOPE DECLARATION: "As of 2026-12-05 no line number in any P31-9x record is live"

A6 — proposed, not implemented, and correctly refused:

    $ grep -c 'docs_repo' /opt/data/profiles/orchestrator/scripts/unit_record.py  -> 0
    (the script is under another profile's tree; the brief said propose. Refusal correct.)

Historical records did not move — blob identity at both heads:

    $ for f in P31-92_REGATE.md P31-94_REGATE.md P31-96_REGATE.md P31-97_MARKERS.md P31-95_CORRECTIONS.md; do
        git rev-parse 3b09130:$f; git rev-parse a1c63fc:$f; done   -> identical pairs (7bad774d, c87bf991, 5f391a44, 16e365bc, ed74fad8)
    $ git rev-parse 8d08120:P31-98_REGATE.md / git rev-parse a1c63fc:P31-98_REGATE.md -> 6072019d3b43 both

Three commits, seven distinct files, no product file among them:

    $ for c in d187886 5fa81dc a1c63fc; do git diff --name-only $c^..$c; done | sort -u
    P31-91_PROSE.md / P31-93_CORRECTIONS.md / P31-95_UNIT.json / P31-96_UNIT.json / P31-97_UNIT.json
    P31-97_UNIT_RECORD_CORRECTION.md / P31_CITATION_INDEX.md
    $ git -C wt-p3001 diff --numstat dbaaa20..a0e2d80 -> 2\t0\tinternal/server/relay_sec.go ; porcelain 0

SHAPE none — this unit adds no code. Its only new artefact is a second authority document
(P31_CITATION_INDEX.md) beside the records it governs rather than a reuse of them; that structural
choice is exactly what Q1 measures, and it is not a code-shape finding.

## Q1 — IS THE INDEX ACTUALLY COMPLETE?  **FIX-FIRST**

It is not. It is a fifth partial marker at a higher altitude, and it carries one printed anchor that
returns zero — in the file whose method section promises every anchor returns exactly 1.

**(a) The claim set it governs is bigger than what it carries.** P31-91_PROSE.md's figure table has 14
data rows (not 15 — the header and separator are the other two `^| ` lines):

    $ git show a1c63fc:P31-91_PROSE.md | grep '^| ' | grep -v -e '^| figure' -e '^|---' | wc -l   -> 14

Row-level coverage, testing each row's claim text against the index:

    $ python3 - (row text in index?)   -> claim text present for 3 of 14 rows
      row 1 PRESENT  "38 of 38 PASS, -count=1 quiet, focused set"
      row 2 PRESENT  "7 of 8, -count=8 quiet, cell alone"
      row 3 PRESENT  "1 of 8, 2 of 8 PASS under load"
      row 4 ABSENT   "control 7, 7, 6, 7 of 8"
      row 5 ABSENT   "0 of 32 and 28 of 32 invariant breaks"
      row 6 ABSENT   "parent 5 of 8, all reds NOROW"
      row 7 ABSENT   "control 7 of 8 base; mutant 0,1,1 of 8"
      row 8 ABSENT   "37 of 37 / 36+1, base quiet"
      row 9 ABSENT   "M-A 38 of 38"
      row10 ABSENT   "M-E 17 FAIL of 38"
      row11 ABSENT   "RUN=37 PASS=21 FAIL=16, 37 distinct names"
      row12 ABSENT   "37 = set size for that run"
      row13 ABSENT   "21 = set size for M_F/M_G only"
      row14 ABSENT   "set at THIS pin is 38"

Loosening to "any receipt filename from the row appears somewhere in the index" gives 5/14, and two of
those five are accidents: row 11 matches only the string `p3186_logs`, which L4's receipt-roots list
carries as a directory prefix, and row 14 matches row 1's log name. So the arithmetic does not improve.

**(b) The decisive case is the layer that ships.** The figures the chain exists to defend are the ones in
the product comment at a0e2d80. The index carries none of them but the two it happened to be written for:

    $ git show a1c63fc:P31_CITATION_INDEX.md | grep -c -- '8 of 8 PASS'    -> 0
    $ ... 'p3190v2_CONTROL' -> 0 | 'kinds.py' -> 0 | '0 of 32' -> 0 | '28 of 32' -> 0
    $ ... 'q_HEAD_control_load_c8' -> 0 | '17 FAIL' -> 0 | '7, 7, 6, 7' -> 0
    $ ... 'p3190_MA_focus38' -> 0 | 'p3190_ME_focus38' -> 0 | 'run_mut_e.sh' -> 0

    $ git -C wt-p3001 show a0e2d80:internal/server/relay_sec.go | grep -nE 'same-arm control|28 of the|17 FAIL of 38'
    530:\t//     same-arm control, unmutated, same protocol -> 8 of 8 PASS, and zero
    543:\t//   BROKEN — fires in 0 of the control's 32 loaded runs and in 28 of the
    570:\t// protocol: 17 FAIL of 38.

    $ git -C wt-p3001 show a0e2d80:internal/server/relay_sec.go | grep -c 'CITATION_INDEX'   -> 0

Those are live claims, they are in the shipped comment, and the index covers none of them. Worse, the
comment — the artefact a maintenance engineer will actually read — contains no pointer to the index at
all, so the "sole live authority" governs no live pointer in the shipped object. A reader who follows the
index's own instruction ("cite this index for truth") and then opens the comment finds figures the index
has never adjudicated.

**(c) One anchor in it resolves to nothing, about the exact field Q2 is about.** The index's L5 block
prints:

    content anchors: `"docs_commit"` in P31-9[567]_UNIT.json -> grep -c = 1 each
                     `"head_sha_resolved": false` in docs_commit blocks -> present

Measured, all three records:

    $ for f in P31-95 P31-96 P31-97; do git show a1c63fc:${f}_UNIT.json | grep -c '"head_sha_resolved": false'; done
    0
    0
    0
    $ for f in P31-95 P31-96 P31-97; do git show a1c63fc:${f}_UNIT.json | grep -c '"head_sha_resolved_in_this_repo": false'; done
    1
    1
    1

The printed anchor is not the string in the file. The index's method section says "Each anchor below is a
literal string that `grep -c` returns exactly 1 for. The proof column prints the command and its count" —
this one returns 0, and no count is printed for it, only the word "present". That is the same defect as
P31-93:142 (a corrective sentence whose own command returns nothing), one layer up, in the document that
declares the layer above that one.

**(d) Scope enumeration is itself incomplete.** The demotion sentence enumerates six records plus
"every P31-9x_CLOSE.md" while asserting "no line number in ANY P31-9x record is live". Three tracked
P31-9x records are outside the enumeration and still carry live-looking numbers:

    $ for f in P31-90_REGATE.md P31-92_REGATE.md P31-94_REGATE.md; do git show a1c63fc:$f | grep -c ':242'; done
    0, 2, 2
    $ git show a1c63fc:P31-92_REGATE.md | grep -c ':242' ; ... P31-94_REGATE.md -> 2 ; 2

Four `:242` citations live in records the index does not name. The demoted-addresses list also claims to
enumerate ("listed here so nobody cites them as live") and holds 10 numbers against 78 distinct address
tokens in the corpus; most of the remainder are product-file lines at a pin (legitimate), but the list
gives no rule distinguishing the two, so a reader cannot tell whether an unlisted number is safe or
merely unexamined.

Verdict on Q1: the index is partial in the claim set, partial in the scope declaration, and falsified by
its own printed proof discipline in one place. `FIX-FIRST`: complete it or narrow its title and scope
sentence to what it actually carries. Narrowing is the cheaper honest move, but the shipped comment's
figures still need an authority, so completing it is the right one.

## Q2 — IS THE TWO-ANCHOR RECORD SELF-CONSISTENT?  **FIX-FIRST**

Not merely technically present — the distinction is present and then contradicted by the keys a generic
reader reaches first. The top-level trio is false about the repo it names.

    $ git show a1c63fc:P31-97_UNIT.json | python3 -c '...'
    repo         : /opt/data/tmp/probe123/wt-p3001
    files_touched: ['P31-91_PROSE.md', 'P31-93_CORRECTIONS.md']
    lines_added  : 11 removed 4
    product_diff : 0 / 0 in /opt/data/tmp/probe123/wt-p3001
    head_sha_resolved: True | docs_commit.head_sha_resolved_in_this_repo: False

    $ ls /opt/data/tmp/probe123/wt-p3001/P31-91_PROSE.md  -> No such file or directory
    $ ls /opt/data/tmp/probe123/wt-p3001/P31-93_CORRECTIONS.md -> No such file or directory

So the object asserts, at top level, "wt-p3001 changed P31-91_PROSE.md and P31-93_CORRECTIONS.md by
+11/-4" — in a repo where neither file exists and where its own `product_diff` says 0/0. That is not an
ambiguity a reader has to work to reach; it is the first reading the record offers, and it is false.

The distinction that rescues it is real but sits in the wrong places:

    $ git show a1c63fc:P31-97_UNIT.json | grep -nE '"(repo|docs_repo|head_sha_resolved|head_sha_resolved_in_this_repo)"'
    45:  "docs_repo": "/opt/data/plugins/hermes_router",
    51:  "head_sha_resolved": true,
    73:  "repo": "/opt/data/tmp/probe123/wt-p3001",
    and nested inside docs_commit: "head_sha_resolved_in_this_repo": false

The qualified key (`..._in_this_repo`) is nested under `docs_commit`; the unqualified key
(`head_sha_resolved`) is at top level and reads `true`. When two contradictory booleans describe one
object, the one that keeps the short honest name is the one a consumer will trust. The disambiguator for
`files_touched`/`lines_*` is a free-text sentence in `measurement.note` — prose, not schema. A machine
consumer that reads `repo` + `files_touched` + `lines_added` gets the false statement above; nothing in
the key names stops it. That is exactly the class this chain keeps finding: the truth is stated somewhere
in the object and the falsehood is stated in the field the reader uses.

Two further defects in the same object set, both material:

**(i) `record_correction` is one string copied into three records and describes neither of two of them.**

    $ for f in P31-95 P31-96 P31-97; do git show a1c63fc:${f}_UNIT.json | python3 -c 'json...["record_correction"]' | md5sum; done
    f93eddd1dfdfd9fb6529dc738c059f0d  P31-95
    f93eddd1dfdfd9fb6529dc738c059f0d  P31-96
    f93eddd1dfdfd9fb6529dc738c059f0d  P31-97

Read in P31-95_UNIT.json, the field says "the superseded object ... claimed ... lines 8/3 ... the
committed diff is 11/4 for P31-97". It is a correction note about P31-97's numbers pasted into P31-95's
and P31-96's records. P31-95's own numbers are 726/0 — see (ii). A provenance field that names another
unit's figures is a provenance field with no provenance.

**(ii) `record_correction` says the instrument produced these fields. The instrument cannot.**

    $ python3 /opt/data/profiles/orchestrator/scripts/unit_record.py --unit P31-97 \
        --repo /opt/data/tmp/probe123/wt-p3001 --close .../P31-97_CLOSE.md --out /tmp/u97_check.json
    RC=0
    keys emitted: agents, branch, claims, close_artefact, files_touched, head_sha, head_sha_resolved,
                  lines_added, lines_removed, parent_sha, pushed, pushed_refs, repo, reviewed_by,
                  rounds, suite, unit_id, verdict, verdict_sha_of_head
    docs_commit                        present in instrument output: False
    product_diff                       present in instrument output: False
    head_sha_resolved_in_this_repo     present in instrument output: False
    docs_repo                          present in instrument output: False
    record_correction                  present in instrument output: False
    measurement                        present in instrument output: False

    $ grep -c 'docs_commit\|product_diff\|record_correction\|docs_repo' unit_record.py -> 0

So "Regenerated by P31-99 from unit_record.py with the diff anchored on the base each close declares" is
false as written for every field that mattered. The fields were written by hand on top of the
instrument's output — which the child's own A6 says plainly ("run it with --repo <product>, then fill
files_touched/lines_* from the docs range"), so the artefact and the record disagree about how the record
was made. The artefact is honest; the record's provenance sentence is not. E4 behind a load-bearing field.

**(iii) The base-anchoring fix does not fire for the case it was built for — and fails into a NEW wrong
number.** Every docs-only unit in this chain declares `base: a0e2d80`, a product sha that does not exist
in the docs repo, so `resolve(repo, base)` returns None and `mechanical()` falls back to `head^`:

    $ git -C hermes_router cat-file -t a0e2d80 -> fatal: Not a valid object name a0e2d80
    $ sed -n '84,86p' unit_record.py
        anchor = resolve(repo, base_full) if base_full else None
        anchor = anchor or git(repo, "rev-parse", f"{head_full}^")      # <- taken for every unit here

The consequence in P31-95's record:

    $ git show a1c63fc:P31-95_UNIT.json | grep -E '"lines_added"|"lines_removed"'  -> 877/0 (commit_total), 726/0 (unit)
    $ git cat-file -e 590657c^:P31-91_PROSE.md
      fatal: path 'P31-91_PROSE.md' exists on disk, but not in '590657c^'
    $ git show 590657c:P31-91_PROSE.md | wc -l ; git show 590657c:P31-93_CORRECTIONS.md | wc -l  -> 418, 308
      (418 + 308 = 726: the record's "unit" figure is the two files' whole FIRST IMPORT)

The unit's actual edit, from its own A3 byte table, is 38 appended lines + 1 prepended line = 39. The
record says 726. The fix that was supposed to stop records claiming a diff they did not make now reports
the entire file whenever the declared base is unresolvable — which is every unit in this chain. It is the
same failure direction as before (a number about something other than the unit) with a bigger number.

## Q3 — IS THE 748-CHAR MARKER CORRECT IN CONTENT, NOT MERELY SHORTER?  **sufficient** (with one named loss)

Content is right on the question asked. A reader who reads only line 1 learns both which value is wrong
and which is right:

    $ git show a1c63fc:P31-91_PROSE.md | sed -n 1p
    [SUPERSEDED RECEIPT] The `1 of 8, 2 of 8 PASS under load` row in this file — locate it by content:
    `grep -n '^| 1 of 8, 2 of 8 PASS under load' P31-91_PROSE.md` returns exactly one line — cites
    p3190_MD_load_c8_r1/r2 for figures those logs do not contain: they read PASS=0 and PASS=0. THE RIGHT
    RECEIPTS, inline: p3188_logs/p3188_MD_head_load_c8.log = PASS=1 and
    p3188_logs/q_HEAD_MD_load_c8_rep2.log = PASS=2. ... Cite rows by content, never by number; this
    marker sat at :1 and the row at :243 when the line was written. Live authority: P31_CITATION_INDEX.md `^### L1`.

    wrong value stated: "PASS=0 and PASS=0"                 -> present
    right value stated: PASS=1 / PASS=2                     -> present, with log names
    those logs really read 1 and 2                          -> verified above (A4)
    printed anchor returns one line, at :243                -> verified above (A1)
    anchor `^### L1` in the index                           -> grep -c = 1
    the pointer now names a TRACKED sibling, not a /tmp copy
      $ git show d187886:P31-91_PROSE.md | sed -n 1p | grep -o '/opt/data/tmp[^ ;,]*'
        /opt/data/tmp/probe123/P31/P31-93_CORRECTIONS.md      <- the child's own first attempt
      $ git show a1c63fc:P31-91_PROSE.md | sed -n 1p | grep -c '/tmp/'
        0
    the destination is tracked: git ls-files | grep -c '^P31-93_CORRECTIONS.md' -> 1
    the named section really contains the CORRECTED ROW:
      $ grep -nE '^## A2|^\*\*CORRECTED ROW\*\*' -> 49 (heading), 68 (row) — row is inside the section

Length: the close's "870 → 748 chars" mixes units. Measured in the same unit on both objects:

    $ python3 - ... len(line1)
    3b09130 chars= 870  bytes= 874      (wc -c 875, newline counted)
    a1c63fc chars= 739  bytes= 747      (wc -c 748)

870 chars -> 739 chars is a 15% cut; "748 chars" is the byte count. The direction of the claim (shorter,
receipts inline, address history reduced) is correct; the number is not in the unit it is labelled with.

The one true thing lost: the old marker's two-part warning — ":242 is now the '7 of 8, -count=8 quiet,
cell alone' row, a different and uncontested figure" and "any citation keyed to the bare number 242 now
lands one row too high". Both are gone (measured: `:242 is now the` -> 0 in the new line), and the index's
demoted list names `:242` without saying what now occupies it. So a reader who arrives holding a `:242`
citation has lost the local correction and does not get it from the index either — the 41 surviving
`:242` citations across seven records (12 in P31-96_REGATE, 11 in P31-98_REGATE, 9 in P31-97_MARKERS, 3 in
P31-95_CORRECTIONS, 2 each in P31-93_CORRECTIONS, P31-92_REGATE and P31-94_REGATE) now have nothing
authoritative to resolve to. That is a narrowing, not a falsification, and it is why this question scores
sufficient while Q1 fails: the marker is correct about its own row, the authority it points at is
incomplete about everything else.

    $ python3 - (:242 census at a1c63fc, word-boundary)
    P31-93_CORRECTIONS.md 2 | P31-95_CORRECTIONS.md 3 | P31-96_REGATE.md 12 | P31-97_MARKERS.md 9
    P31-98_REGATE.md 11 | P31-92_REGATE.md 2 | P31-94_REGATE.md 2
    records carrying :242 = 7   total citations = 41

One correction to a claim inside the layer being graded, found while counting: P31-93_CORRECTIONS.md:68 says
the CORRECTED ROW is the replacement for the single superseded row and "the other fourteen rows are
unchanged". The table has 14 data rows including the superseded one, so the correct number is thirteen:

    $ git show a1c63fc:P31-91_PROSE.md | grep '^| ' | grep -v -e '^| figure' -e '^|---' | wc -l   -> 14
    $ git show a1c63fc:P31-93_CORRECTIONS.md | sed -n '68p' -> "...; the other fourteen rows are unchanged..."

P31-98_REGATE.md treats :68 as one of the two repoint sites and does not read its count, so this is not a
contradiction of a prior finding — it is an unchecked number that survived five units, and it lives in the
document Q1 says must become trustworthy. It belongs on the fix list.

## The parent's two instrument failures — is the close's account accurate, and is the diagnosis right?

**Both accounts are accurate, reproduced here in the exact form each document prints.**

(i) The grep. Parent ran the unanchored form and read 2 as "ambiguous anchor":

    $ grep -c '1 of 8, 2 of 8 PASS under load' P31-91_PROSE.md          -> 2
    $ grep -c '^| 1 of 8, 2 of 8 PASS under load' P31-91_PROSE.md       -> 1
    $ grep -n '1 of 8, 2 of 8 PASS under load' P31-91_PROSE.md | cut -c1-60
    1:[SUPERSEDED RECEIPT] The `1 of 8, 2 of 8 PASS under load` ...
    243:| 1 of 8, 2 of 8 PASS under load | 8f60907 | M-D, 6 loop...

The child's anchored form is the right instrument for "the row", and the parent dropped the anchor. The
close's description — "I dropped the anchor and blamed the file for my omission" — is exactly right. The
sharper reading the close does not state: the reason the bare string is ambiguous at all is that the
marker quotes the row's text in order to supersede it, so any unanchored search for a superseded claim
will always find the marker first. That is a structural property of the marker idiom, not a one-off slip.

(ii) The diff range. Parent measured d187886^..d187886 and read 2/2 as contradicting 11/4:

    $ git diff --numstat d187886^ d187886 -- P31-91_PROSE.md P31-93_CORRECTIONS.md
    1	1	P31-91_PROSE.md
    1	1	P31-93_CORRECTIONS.md        -> 2/2
    $ git rev-parse --short d187886^   -> 8d08120      (the P31-98 gate commit; so this is P31-99's own first commit)
    $ git diff --numstat 3b09130^..3b09130 -- P31-91_PROSE.md P31-93_CORRECTIONS.md
    1	1	P31-91_PROSE.md
    10	3	P31-93_CORRECTIONS.md        -> 11/4

The record's derivation is explicitly `3b09130^..3b09130`, where the answer is 11/4 as stated. The parent
measured a different, equally valid commit pair and called the record wrong. Account accurate.

**Is "checks that fail open" the right diagnosis?** Yes, and it is the correct generalisation rather than
a story about two slips. Both commands are well-formed, both exit 0, and both return a plausible answer
about a real object — a superset count (2 for 1) and a legitimate diff (2/2 for 11/4). Neither has a
failure mode that announces itself. That is what fail-open means here: the check cannot report "you asked
about a different object", so the wrong number arrives with the same confidence as the right one. The
close names the mechanism correctly (unanchored pattern / unstated range) and correctly generalises it
from instance to class.

Two corrections to the accounting, since this is the unit that fixes accounting:

- The close says "the third and fourth time in this chain". The same unit's own artefact records a fifth:
  its first anchor-proof used `grep -cE`, in which `^| 1 of 8...` is ERE alternation and matched all 418
  lines while reporting "unique" (P31-99_RECORDS.md, A5 note). So the pattern is under-counted by one, in
  the unit that names it. The count matters because the fix list is sized from it.
- Neither the close nor the artefact mechanises the guard. Three units after the pattern was first
  written down, the discipline is still "re-run it in the child's exact form, then remember to trust
  that" — a procedure carried in prose. The durable form is one script that takes a document, extracts
  every printed command, and runs it verbatim against the shipped blob, failing on any RC or count the
  document asserts. That is a 40-line tool and it would have caught all five instances. Not doing it is
  the reason a sixth is likely.

## Nemesis gate — three attacks, all addressed

1. **"This is a docs-only unit with no product byte, so PASS with a note is proportionate."** Rejected.
   The unit's deliverable is a claim of authority. Its authority document carries a printed anchor that
   resolves to zero and covers 3 of 14 rows of the table it governs; its machine records assert a diff in
   a repo where the named files do not exist. Grading the prose PASS while the record and the index are
   wrong is the read-the-diff failure this chain has committed four times.
2. **"The two-anchor shape is the best available answer; say sufficient and move on."** Rejected on the
   consumer's reading, not on taste: `repo` + `files_touched` + `lines_added` at top level produce
   "wt-p3001 changed two markdown files it does not contain". The shape can keep both anchors and still
   be honest — the fix is to move the unqualified keys onto the anchor they describe (`repo`,
   `head_sha_resolved`, `files_touched`, `lines_*` from the DOCS commit; `product_repo`,
   `product_head_resolved`, `product_diff` for the product), so the bare names describe the object that
   contains the files. That is a naming fix, not a second instrument.
3. **"The marker's lost `:242` warning is covered because the index demotes `:242`."** Rejected: the
   demoted list says the number is not live and never says what it now points at, and 41 `:242` citations
   survive across seven tracked records. A reader with `:242` in hand is told "do not trust this" with no
   route to what it meant. Covering that requires one clause: ":242 now holds the 7-of-8 quiet row; the
   superseded row is the one matching `^| 1 of 8`".

## Fix list (minimal, in order)

1. **Q1(c)** — replace the index's L5 anchor `"head_sha_resolved": false` with the string that exists
   (`"head_sha_resolved_in_this_repo": false`) and print its count, or delete the anchor. One line.
2. **Q1(b)** — either complete L6+ for the shipped comment's figure groups (8-of-8 control at :530,
   0/32 vs 28/32 at :543, M-A 38/38 and M-E 17/38 at :568-570, 37/37 vs 36+1, the 7,7,6,7 control, the
   parent 5-of-8 NOROW, the 0031a1f base triplet), or narrow the title and scope sentence from "every
   live claim in the P31-9x chain" to the claims it actually carries. Narrowing is honest and cheap;
   completing is right, because the comment still needs an authority.
3. **Q1(d)** — add P31-90_REGATE.md, P31-92_REGATE.md, P31-94_REGATE.md to the demotion enumeration, and
   add one clause to the demoted-address list stating what `:242` holds now.
4. **Q2** — rename the record keys so the bare names attach to the docs anchor:
   `repo`/`head_sha_resolved`/`files_touched`/`lines_*` from `docs_commit`, and `product_repo` /
   `product_head` / `product_head_resolved` / `product_diff` for the product anchor. Then the top-level
   trio no longer asserts a diff in a repo that lacks the files.
5. **Q2(i)** — give P31-95 and P31-96 their own `record_correction` text, or delete the field from them;
   a note describing P31-97's 11/4 must not sit in P31-95's record.
6. **Q2(ii)/(iii)** — either the record's provenance sentence stops claiming `unit_record.py` produced
   `docs_commit`/`product_diff`/`measurement` (it does not — measured), or the instrument grows the two
   anchors A6 proposes. And fix the base fallback: when the declared base does not resolve in the repo,
   the record must say so and leave `lines_*` null rather than silently reporting `head^`'s whole-file
   import (P31-95 currently claims 726/0 for a 39-line edit).
7. **Q3** — the close's "870 → 748 chars" becomes "870 chars → 739 chars (747 B)"; and restore the
   one-clause `:242` occupant note from nemesis attack 3.
8. **Tracking regression** — P31-99's own artefacts are not in the repo: `git ls-files | grep -c 'P31-99'`
   -> 0, and `git log --all -- P31-99_RECORDS.md P31-99_CLOSE.md P31-99_UNIT.json` is empty. The scope is
   narrower than "every prior unit": no P31-9x *_CLOSE.md is tracked (`git ls-files | grep -c '_CLOSE'` -> 5,
   all of them P23/P25 reviews), so closes have never shipped here — but every other unit's REGATE / PROSE /
   CORRECTIONS / MARKERS and every UNIT.json since P31-95 is tracked, and the unit whose subject is record
   provenance shipped none of its own three. P31-99_UNIT.json also carries `files_touched: []`, 0/0 and no
   `docs_commit` block, so it is the one record in the set that does not use the shape this unit introduced.
   Commit them and give the record the two-anchor fields.

## Suite

NOT RUN, none owed, and no green line is produced. No executable byte differs between the two heads:
`git -C wt-p3001 diff --numstat dbaaa20..a0e2d80` is `2 0 internal/server/relay_sec.go` (two comment
lines, predating every unit recorded here), wt-p3001 is at a0e2d80, porcelain 0, and no file in the three
commits under review is a Go file. A suite here would re-measure an unmodified tree.

## Hard edges respected

No product patch, no push, no arm/close of any other unit, P31-17 untouched, neither policy question
decided (blind carry-under-`require`; A3 cleartext identity-selection under agent-sec OFF — unruled for
twenty-two units). No historical gate record or close edited in place: every object was read with
`git show a1c63fc:<path>`. wt-p3001 and /opt/data/plugins/hermes_router were left read-only apart from
this artefact and its commit.

reviewed_by: reviewer=p3199-index-gate
verdict: FIX-FIRST
verdict_sha_of_head: a0e2d803e2a3665caeec44775e6e0fc456aff1a7
