# P31-101 — the citation index completed, the record set around it repaired (no product code)

owner: coder=index-completeness
artefact: /opt/data/tmp/probe123/P31/P31-101_RECORDS.md (shipped as P31-101_RECORDS.md in the docs repo)
docs home: /opt/data/plugins/hermes_router
product head under discussion: a0e2d803e2a3665caeec44775e6e0fc456aff1a7 (wt-p3001, porcelain 0)
base == head; no product byte in this chain since dbaaa20
unit_cap: 45min

Everything below is measured against `git show <sha>:<path>` in the docs repo, or against a product
blob at a0e2d80. No copy under /opt/data/tmp was graded, except where a copy IS the subject (P31-99's
three untracked files, which had no shipped blob to grade until this unit shipped them).

---

## A1 — COMPLETE or NARROW: the decision, and the row count

**Decision: COMPLETE.** P31-100 offered narrowing as the cheaper honest move and completing as the
right one, because the shipped comment still needs an authority. I took the right one, for a reason
that is measurable rather than rhetorical: narrowing would have made the index true by shrinking it
while leaving the layer that ships — internal/server/relay_sec.go at a0e2d80, the file a maintenance
engineer actually reads — governed by nothing. The index's own title sentence is the claim the gate
falsified; deleting the claim would have left the defect (no authority over the shipped figures) in
place and made it unfalsifiable.

Counts, before and after, same instrument:

    $ git show a1c63fc:P31-91_PROSE.md | grep '^| ' | grep -v -e '^| figure' -e '^|---' | wc -l
    14                                              # data rows in the P31-91 figure table
    P31-91 rows carried by the index at a1c63fc      3 of 14   (rows 1, 2, 3 — L1 and L3 only)
    P31-91 rows carried by the index at d5d7ffc     14 of 14   (rows 1-14)
    shipped-comment figure groups carried at a1c63fc 2 of 7    (the two the index was written for)
    shipped-comment figure groups carried now        7 of 7    (L6, L7, L8, L9, L10, L11, L12)

What was added, each with its own measured receipts and its own content anchors:

    L6   :528-:530  38 of 38 focused / 7 of 8 quiet / same-arm control 8 of 8, zero invariant breaks
    L7   :535       1 of 8 and 2 of 8 PASS under load (mutation arm)
    L8   :539-:545  7, 7, 6, 7 control; 0 of 32 vs 28 of 32 invariant breaks; parent 5-of-8 all NOROW
    L9   :559       0031a1f base triplet: control 7 of 8, mutant 0, 1, 1
    L10  :562-:563  37 of 37 vs 36+1 on the same pin — the base-pin instability couplet
    L11  :568-:570  M-A 38 of 38, M-E 17 FAIL of 38
    L12  :573-:580  the superseded 16-of-21 figure, denied in place; 37 = set size, 21 = M_F/M_G only

The index no longer asserts its completeness in prose only. It carries 41 machine-checkable `ANCHOR`
rows at its foot, and they were verified:

    $ python3 _p31101_anchor_check.py /opt/data/plugins/hermes_router/P31_CITATION_INDEX.md
    ...
    rows=41 failing=0

Two of the index's L1 receipts are 0, and they are receipts, not anchors — the distinction that matters
and that this paragraph previously miscounted. Measured over the shipped index: all 41 `ANCHOR` rows
expect exactly 1; 0 rows expect 0 and 0 carry a `-` in the count field.

    $ git show e6aa4f8:P31_CITATION_INDEX.md | grep '^ANCHOR' | wc -l                        -> 41
    $ git show e6aa4f8:P31_CITATION_INDEX.md | grep '^ANCHOR' | awk -F'\t' '$4==0'  | wc -l   -> 0
    $ git show e6aa4f8:P31_CITATION_INDEX.md | grep '^ANCHOR' | awk -F'\t' '$4=="-"' | wc -l  -> 0

The two zeros are L1's `grep -c '^--- PASS'` over p3190_MD_load_c8_r1/r2 — printed as receipt RESULTS
outside the anchor set, because 0 PASS in the cited logs IS the defect being recorded. That is the
adjudication in §A2 below, and the index's "How to use an anchor" now states it in these terms at
P31-104's correction.

**FIX 1's second half — the citation from the product layer.** The brief allowed either a citation
from relay_sec.go's comment to the index, or a statement in the index of why the product layer cannot
reference a docs-repo file. I cannot add the citation: it is a product byte, and this chain's hard
edge is "no product code" — relay_sec.go is at a0e2d80 with porcelain 0 and has been since dbaaa20.
So the index states the reason, with the measurement that makes it structural rather than procedural:

    $ cd /opt/data/plugins/hermes_router && git ls-files | grep -c 'relay_sec'   -> 0
    $ cd /opt/data/plugins/hermes_router && git ls-files | grep -c '\.go$'       -> 0
    $ cd /opt/data/tmp/probe123/wt-p3001 && git ls-files | grep -c 'P31'         -> 0

The two repos share no file, so a pointer from the comment would be a dangling reference — the same
defect class this chain exists to remove — and the reachability is stated inverted instead: figure ->
its row in P31-91_PROSE.md -> that file's head marker -> `^### L1` in the index. The index also states
the one-clause fix a future product-authorised unit would apply, and says it must be its own unit with
its own product commit and gate. Nothing is proposed for the instrument here.

---

## A2 — the L5 anchor, fixed, and the gate-vs-parent disagreement adjudicated

**The fix.** The index's L5 block printed `"head_sha_resolved": false` as its anchor for the
docs_commit blocks. That literal returns **0** in every record it names. The field that exists is
`"head_sha_resolved_in_this_repo": false`, which returns exactly **1**. One token, same class as the
:142 pipes.

    $ for f in P31-95 P31-96 P31-97; do git show d710051:${f}_UNIT.json | grep -c '"head_sha_resolved": false'; done
    0
    0
    0
    $ for f in P31-95 P31-96 P31-97; do git show d710051:${f}_UNIT.json | grep -c '"head_sha_resolved_in_this_repo": false'; done
    1
    1
    1

    (after this unit's reshape, the same counts hold in the working tree)
    $ for f in P31-95 P31-96 P31-97; do grep -c '"head_sha_resolved_in_this_repo": false' ${f}_UNIT.json; done
    1
    1
    1

The index now prints the string that exists, prints its count, and no longer prints the word
"present" for an anchor it has not counted.

**The adjudication.** The gate and the parent disagreed about *which* anchor is broken. Both readings,
measured:

    Reading A — the gate's headline: "one printed anchor that returns 0", pointing at
      $ grep -c '^--- PASS' p3190_logs/p3190_MD_load_c8_r1.log   ->  0

    Reading B — the parent's: that line is not an anchor, it is the RECEIPT RESULT; the real anchor
      defect is L5, measured above as 0 against 1.

**The parent is right, and the gate is right about the defect while its headline named the wrong
line.** The evidence is internal to the index: the 0 it prints at L1 is inside the block headed
`receipts:`, for a claim whose content is *"the cited support does not contain the figure"*. If that 0
were an anchor defect, the claim L1 exists to make would be unciteable — the zero IS the finding. The
index's method sentence governs anchors ("each anchor below is a literal string that `grep -c` returns
exactly 1 for"); a receipt is the measurement an anchor's claim rests on, and a receipt may be 0, 2 or
a byte count. P31-100's own Q1(c) text in fact identifies the L5 anchor correctly and measures 0/0/0
against 1/1/1 — it is the summary sentence, one paragraph earlier, that points at the receipt line.
So the disagreement is a summarisation error in the gate, not a disagreement about the file: the L5
anchor was broken, it is now fixed, and both readings are reproduced above so the next reader does
not have to take either party's word.

This distinction is now written into the index's "How to use an anchor" section, which is the durable
fix: a gate that cannot tell receipts from anchors will keep producing this same false positive one
level down.

---

## A3 — the record keys renamed, proven by `git show <sha>:P31-97_UNIT.json`

The top-level trio used to read repo=/opt/data/tmp/probe123/wt-p3001 with
files_touched=['P31-91_PROSE.md','P31-93_CORRECTIONS.md'] and lines 11/4 — and neither file exists in
that repo, while the same object's product_diff said 0/0. The first reading a generic consumer takes
was false. Renamed so the bare names attach to the docs anchor and the product anchor names itself:

    repo / head_sha_resolved / files_touched / lines_*   ->  the DOCS commit
    product_repo / product_head / product_head_resolved / product_diff   ->  the PRODUCT anchor

Proof against the shipped blob, which is the only thing that counts:

    $ git show d5d7ffc:P31-97_UNIT.json | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d["repo"], d["files_touched"], d["lines_added"], d["lines_removed"])'
    /opt/data/plugins/hermes_router ['P31-91_PROSE.md', 'P31-93_CORRECTIONS.md'] 11 4

    $ for f in P31-91_PROSE.md P31-93_CORRECTIONS.md; do
        echo -n "$f in repo= -> "; git -C /opt/data/plugins/hermes_router ls-files "$f"; done
    P31-91_PROSE.md in repo= -> P31-91_PROSE.md
    P31-93_CORRECTIONS.md in repo= -> P31-93_CORRECTIONS.md

    $ git -C /opt/data/tmp/probe123/wt-p3001 ls-files P31-91_PROSE.md P31-93_CORRECTIONS.md | wc -l
    0                                                    # and still 0 in the other repo

    $ git show d5d7ffc:P31-97_UNIT.json | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d["product_repo"], d["product_head"], d["product_head_resolved"], d["product_diff"]["lines_added"], d["product_diff"]["lines_removed"])'
    /opt/data/tmp/probe123/wt-p3001 a0e2d803e2a3665caeec44775e6e0fc456aff1a7 True 0 0

The same rename is applied to P31-95, P31-96 and P31-99, so the set is uniform and no record asserts
a diff in a repo that lacks the files.

**Two line figures the rename exposed, corrected.** Renaming the keys is not enough if the numbers
under them are underived, and two were:

    P31-95   shipped 726/0. That is 590657c^..590657c, and 590657c's parent does not contain either
             document at all:
               $ git -C /opt/data/plugins/hermes_router cat-file -t 4f5de34:P31-91_PROSE.md
               fatal: path 'P31-91_PROSE.md' exists on disk, but not in '4f5de34'
             so the range reports the whole-file IMPORT, not the unit's edit — P31-100's fix-list
             item 6 named this from the instrument side and nobody had corrected the number.
             Measured from the shipped blobs: P31-91_PROSE.md gains exactly 1 line (line 2 at
             590657c is the original '# P31-91' heading) and P31-93_CORRECTIONS.md gains 37 appended
             lines (heading '## CORRECTION — P31-95' at :272 of 308). → **38/0**.
    P31-96   derived as 28/9, which is 07cb368^..07cb368 — the SECOND of the unit's two commits.
             The unit's work is 7d48482^..07cb368 = **311/0** for P31-96_REGATE.md, re-measured:
               $ git diff --numstat 7d48482^..07cb368 -- P31-96_REGATE.md
               311  0  P31-96_REGATE.md

Both are stated in the records with their derivation, and P31-95's record says in its own words that
lines_* are not a git diff for this unit and why.

---

## A4 — record_correction distinct across P31-95 / P31-96 / P31-97

Before: one 433-character string in all three, describing P31-97's figures and crediting
`unit_record.py` for fields that instrument does not emit. Both blocks below use the SAME instrument —
`print(json.load(sys.stdin)["record_correction"]) | md5sum`, i.e. the value plus the newline `print()`
appends — and differ only in the revision read:

    $ for u in P31-95 P31-96 P31-97; do git show d710051:${u}_UNIT.json | python3 -c 'import json,sys;print(json.load(sys.stdin)["record_correction"])' | md5sum; done
    f93eddd1dfdfd9fb6529dc738c059f0d  -
    f93eddd1dfdfd9fb6529dc738c059f0d  -
    f93eddd1dfdfd9fb6529dc738c059f0d  -

After — each unit's own text, distinct, and none of them claims an emitter that does not exist:

    $ for u in P31-95 P31-96 P31-97; do git show e6aa4f8:${u}_UNIT.json | python3 -c 'import json,sys;print(json.load(sys.stdin)["record_correction"])' | md5sum; done
    1f29858119a705ab2eb0eabb7fc3a909  -     P31-95   (38/0, the import-vs-edit correction above)
    dd08c6755f388da5927c22c8b5bd9f02  -     P31-96   (311/0 over its two commits; gate, no figure of its own)
    b4ce722f1451459fcbec987299d175d3  -     P31-97   (11/4 over its two documents; the 8/3 supersession)

**Correction to the paragraph that stood here until P31-104.** It called the brief's quoted value
f93eddd1dfdfd9fb6529dc738c059f0d unreproducible. It reproduces in one command, in the form above: it is
the before-value under `print()`. The paragraph's own "after" values (5877fcc3…, 644531dd…, 49622f08…)
were taken with `end=""` — the value with no newline — so it printed two different instruments side by
side and then doubted the one it had not used. Same values, same text, one instrument each:

    $ ... print(json.load(sys.stdin)["record_correction"],end="") ... | md5sum     (end="": no newline)
    1d141c0ea1a0b20b1564b68c64f8a602  -     (before, at d710051)
    5877fcc35c27a0cf…  644531ddc6c14492…  49622f08a55312c9…     (after, at e6aa4f8)

All six numbers reproduce. "Under any derivation I ran" was true and the conclusion drawn from it was
false — the same class as the census this same unit miscounted elsewhere.

**The emitter claim is gone.** Measured: `unit_record.py` emits repo, head_sha, head_sha_resolved,
files_touched, lines_added, lines_removed, parent_sha, branch, pushed, pushed_refs, suite, rounds,
agents, claims, reviewed_by, verdict, verdict_sha_of_head — and not docs_commit, product_diff,
measurement or record_correction. No record now claims it does. The instrument's `--repo/--docs-repo`
gap is the parent's job and is not proposed here.

---

## A5 — P31-99's three files tracked, and its record regenerated

The unit whose entire subject was "commit the corrected records into the repo that ships them"
committed none of its own three. Closed here:

    $ git ls-files | grep -c 'P31-99'
    3
    $ git ls-files | grep 'P31-99'
    P31-99_CLOSE.md
    P31-99_RECORDS.md
    P31-99_UNIT.json
    $ git log --oneline --all -- P31-99_RECORDS.md P31-99_CLOSE.md P31-99_UNIT.json
    d5d7ffc P31-101: the citation index completed … (and the follow-up commit that adds P31-99_UNIT.json)

The on-disk object it shipped (1173 B) carried files_touched [], 0/0 and no docs_commit block — the
one record in the set that did not use the shape the unit itself introduced. Regenerated in the
two-anchor shape:

    $ git show <head>:P31-99_UNIT.json
      repo = /opt/data/plugins/hermes_router
      files_touched = ['P31-99_RECORDS.md','P31-99_CLOSE.md']   (both ls-files-resolvable there)
      lines_added/removed = 369/0        (d5d7ffc^..d5d7ffc on those two files)
      docs_commit.commit_total = 403/9 over 7 files   (the unit's own work range 8d08120..a1c63fc)
      product_repo = wt-p3001, product_head = a0e2d80, product_head_resolved = true,
        product_diff = 0/0

Two ranges are stated rather than one because they measure different things, and the record says so:
commit_total is what the unit did; docs_commit is the commit that ships its records — which is this
unit's commit, because P31-99 shipped none. That is the defect written into the record instead of
hidden by it.

**Closes policy, stated.** `git ls-files | grep -c '_CLOSE'` -> 5 at d710051, all P23/P25 reviews; no
P31-9x close had ever been tracked. That was an accident, not a policy, and a `close_artefact` path
pointing outside the repo is the same defect class as a marker pointing at a /tmp copy. **Stated
convention from this unit: closes ship with their unit.** P31-99's three files are tracked; this
unit's close ships the same way. The statement is in the index as well, so the next unit inherits a
rule rather than a precedent it has to infer.

---

## A6 — the demotion enumeration extended, the :242 clause restored, marker count stated

    Demotion enumeration, extended: P31-90_REGATE.md, P31-92_REGATE.md, P31-94_REGATE.md added, plus
    P31-99_RECORDS.md, P31-100_REGATE.md, P31-101_RECORDS.md. The SCOPE DECLARATION now enumerates the
    set it asserts over, so "no line number in any P31-9x record is live" is a claim about a named set
    rather than a universal with four unmapped exceptions.
    Reasoning for the three the gate named: P31-90_REGATE.md 0 `:242`, P31-92_REGATE.md 2,
    P31-94_REGATE.md 2 — measured, and the last two are the live-looking citations the sentence missed.

    :242 occupant note, restored, ONE clause: ":242 is the `7 of 8, -count=8 quiet, cell alone` row —
    an uncontested figure, one row ABOVE the superseded row, which is why a citation keyed to the bare
    number 242 lands one row too high and now resolves to a true claim about the wrong row."

    Marker char count, stated: P31-91_PROSE.md line 1 = **739 chars / 748 bytes**, unchanged by this
    unit. Measured at five commits in one place:
      3b09130 chars=870 bytes=875 | d187886 696/703 | 5fa81dc 690/699 | a1c63fc 739/748 | d710051 739/748

The note is one clause, not one sentence, and it went into the demoted-address list rather than into
the 739-char marker: the marker already points at `^### L1`, so lengthening it would duplicate a claim
the index now carries. The gate's other Q3 observation — that P31-99's close calls 748 "chars" when
748 is bytes — is corrected the same way, by stating both numbers in the index rather than editing
another unit's close in place.

Also recorded in the index without adopting it: P31-93_CORRECTIONS.md:68 says "the other fourteen rows
are unchanged" where the table has 14 data rows including the superseded one, so the count is thirteen.
Left in place as a dated observation, per the no-in-place-edit rule.

---

## What was not done, and why

- **No suite was run and no green line is produced.** No executable byte differs: wt-p3001 at a0e2d80,
  porcelain 0, `git diff --numstat dbaaa20..a0e2d80` = `2 0 internal/server/relay_sec.go` (two comment
  lines predating every unit here). A suite would re-measure an unmodified tree.
- **No product code touched.** relay_sec.go is read-only in this unit; every product anchor is a
  `git show a0e2d80:…` read.
- **No historical gate or close edited in place.** P31-93:68 and P31-99's byte/char mislabel are
  recorded, not rewritten.
- **Neither policy question decided**: blind carry-under-`require`; A3 cleartext identity-selection
  under agent-sec OFF — unruled for twenty-three units.
- **The instrument was not widened.** `--repo/--docs-repo` is the parent's booking. This unit only
  stops asserting that `unit_record.py` emits fields it does not.
- **No push. P31-17 untouched.**

## Open items

1. A product-authorised unit should add the one-clause pointer from relay_sec.go's comment to this
   index (L6-L12). It cannot be done from a docs-only unit without a product byte, and the index now
   states that rather than leaving the hole.
2. The instrument still emits one anchor. Every record in this set is assembled by hand, correctly
   this time and not durably.
3. P31-93_CORRECTIONS.md:68's "fourteen" should read "thirteen" the next time that file is amended by
   its own chain of custody.
4. F2 / measurement instrument — sixteen units. Settle signal still the open design item.
5. Policy, still with the requester after twenty-three units: A3 cleartext identity-selection under
   agent-sec OFF; blind carry-under-`require`.

## Verification — what was run, and what it printed

No suite applies and none is owed (no executable byte differs). What a docs-only unit CAN verify is
what it changed, and that is what ran, against the shipped blobs after commit:

    $ python3 _p31101_verify.py
    == 1. anchor checker compiles ==
       py_compile rc=0
    == 2. every shipped ANCHOR row returns its expected count ==
       rows=41 failing=0 (exit 0)
    == 3. every shipped UNIT record is valid JSON ==
       P31-95   parse OK  keys=25  lines=38/0
       P31-96   parse OK  keys=25  lines=311/0
       P31-97   parse OK  keys=25  lines=11/4
       P31-99   parse OK  keys=26  lines=369/0
       P31-101  parse OK  keys=25  lines=766/33
    == 4. every record's bare keys name a repo where its files EXIST ==
       OK    P31-95  files_resolve=yes product_head=commit
       OK    P31-96  files_resolve=yes product_head=commit
       OK    P31-97  files_resolve=yes product_head=commit
       OK    P31-99  files_resolve=yes product_head=commit
       OK    P31-101 files_resolve=yes product_head=commit
    == 5. files_touched reconcile with lines_* (docs commit) ==
       P31-101 docs_commit.range=d5d7ffc^..671c2b7  documents=3  lines=766/33
       P31-99  docs_commit.range=d5d7ffc^..d5d7ffc  documents=2  lines=369/0
    == 6. working tree == shipped HEAD (nothing left uncommitted) ==
       dirty=0  HEAD=f385f9d P31-101: record the extended docs range after the verification…
    == 7. product tree untouched ==
       porcelain=0  wt-p3001 HEAD=a0e2d80

    RESULT: PASS — anchors 41/41, 5 records valid and consistent, tree clean, product untouched
    EXIT=0

The verifier is a scratch instrument at /opt/data/tmp/probe123/P31/_p31101_verify.py and is NOT
shipped, deliberately: its subjects are the shipped files, and the index's `ANCHOR` rows are
self-describing so any reader can re-derive a count without it. The defect this avoids is the one the
chain keeps producing in reverse — a shipped record citing an instrument a reader cannot open — so the
index names no unshipped path; it prints the row format and two worked `grep -c` proofs instead.

## Suite

NOT RUN, none owed, no green line. No executable byte differs anywhere in this unit's diff.

---

reviewed_by: null (awaiting the next gate)
verdict: NEEDS-REVIEW
verdict_sha_of_head: a0e2d803e2a3665caeec44775e6e0fc456aff1a7
