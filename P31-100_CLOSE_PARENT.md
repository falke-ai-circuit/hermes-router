# P31-100 — close record (parent-authored): the index is a fifth partial marker, one level up

**Commit:** a0e2d803e2a3665caeec44775e6e0fc456aff1a7  (product tree — unchanged, no product byte)
**Docs head (where this unit's work lives):** d710051 in /opt/data/plugins/hermes_router
base: a0e2d80 (docs-only; probe porcelain 0)
repo for the gate: /opt/data/tmp/probe123/wt-p3001 (HEAD a0e2d80, porcelain 0)
artefact: /opt/data/tmp/probe123/P31/P31-100_REGATE.md — 31734 B,
sha256 850855ebe25710801e2fb716e7e4121e07b9205530c0d21c819c10fd8ca8d9a4
author: reviewer=p3199-index-gate
reviewed_by: reviewer=p3199-index-gate
verdict: FIX-FIRST
verdict_sha_of_head: a0e2d803e2a3665caeec44775e6e0fc456aff1a7

Two objects bound, as for P31-99: product `a0e2d80` (nothing changed) and docs `d710051`.

## Binding

    $ git -C wt-p3001 rev-parse --short HEAD                 -> a0e2d80   porcelain 0
    $ git -C hermes_router rev-parse --short HEAD            -> d710051   porcelain 0
    artefact sampled 3x over 60 s                            -> 31734 B, mtime 14:48:34 stable

## Verdict FIX-FIRST, and I re-derived both findings myself

### Q1 — the citation index is partial. CONFIRMED.

The index declares itself "the sole live authority for every live claim in the P31-9x chain" and promises
that "each anchor below is a literal string that `grep -c` returns exactly 1 for". Measured:

    table data rows in P31-91_PROSE.md                     -> 14
    claim text present in the index                        -> 3 of 14
    claims in the SHIPPED comment:
      'same-arm control'  relay_sec.go 1  | index 1
      '28 of the'         relay_sec.go 1  | index 0
      '17 FAIL of 38'     relay_sec.go 1  | index 0
    'CITATION_INDEX' referenced from relay_sec.go          -> 0   (the authority is not cited
                                                                   from the layer it governs)

A "sole live authority" carrying 3 of 14 rows and none of the three figure groups in the shipped comment
is a new false claim one level above the ones it replaces. **That is the finding and it decides the unit.**

**One sub-claim I do NOT accept as stated.** The gate reports "one printed anchor that returns 0 — in
the file whose method section promises every anchor returns exactly 1", pointing at
`grep -c '^--- PASS' p3190_logs/p3190_MD_load_c8_r1.log -> 0`. That is not an anchor; it is the
**receipt result** — the index asserting that r1 and r2 contain zero PASS lines, which is the very claim
being corrected. The actual content anchor for that row is at :41 (`^| 1 of 8, 2 of 8 PASS under load`
→ grep -c = 1) and it is correct. The real anchor defect is elsewhere and smaller: L5 prints
`"head_sha_resolved": false` as an anchor, and that literal string returns **0** in P31-97_UNIT.json —
the field that exists is `"head_sha_resolved_in_this_repo": false` (returns 1). One token, same class as
the :142 pipes. Fix list item 1 stands; the anchor the gate named is the wrong one.

### Q2 — the two-anchor record contradicts itself at the keys a reader reaches first. CONFIRMED, strongly.

    git show a1c63fc:P31-97_UNIT.json
      repo          : /opt/data/tmp/probe123/wt-p3001
      files_touched : ['P31-91_PROSE.md', 'P31-93_CORRECTIONS.md']
      lines_added   : 11  removed 4
      product_diff  : 0 / 0   (its own field)
      head_sha_resolved: true
    ls /opt/data/tmp/probe123/wt-p3001/P31-91_PROSE.md   -> No such file or directory

So the object's first reading is "wt-p3001 changed these two markdown files by +11/-4" — in a repo where
neither file exists and where its own `product_diff` says zero. The disambiguating keys are nested under
`docs_commit` and in a free-text `measurement.note`; the bare `head_sha_resolved: true` sits at top level.
Two contradictory booleans describe one object and the unqualified one carries the confident name. This is
the chain's recurring shape exactly: the truth is stated somewhere, the falsehood is in the field used.

Also confirmed, and it is the same defect one layer down:

    md5 of record_correction across P31-95/96/97     -> f93eddd1dfdfd9fb6529dc738c059f0d  (identical x3)

A sentence describing P31-97's 8/3-vs-11/4 is pasted into P31-95's and P31-96's records. A provenance
field naming another unit's figures has no provenance.

### Q3 — sufficient. Confirmed.

The marker states both the wrong value ("PASS=0 and PASS=0") and the right one (PASS=1, PASS=2, with log
names), its printed anchor returns exactly one line at :243, and `^### L1` in the index returns 1.
The gate's named loss is real: the `:242` occupant clause was dropped in the shortening.
Its char correction (870 → 739 chars / 747 B, against my "870 → 748") I record as the gate's measurement
**without adjudicating it** — `sed -n 1p | wc -c` gives 748 B including the newline it adds, and whether
the char count is 739 or 747 does not change the finding, but my close stated a number I had not
separated from its byte count and the gate is right that it should be stated precisely.

### My two instrument failures — the gate reproduced both and confirmed the account

    grep -c '1 of 8, 2 of 8 PASS under load'    -> 2   (mine)
    grep -c '^| 1 of 8, 2 of 8 PASS under load' -> 1   (the child's, and correct)
    git diff d187886^..d187886  -> 2/2  |  3b09130^..3b09130 -> 11/4 (the record's stated range)

Both accounts accurate, and it added the sharper reading I did not: the bare string is ambiguous
**because the marker quotes the row's text in order to supersede it**, so any unanchored search for a
superseded claim will always hit the marker first. That is structural to the marker idiom, not a one-off
slip. Its remark that "checks that fail open" under-counts itself by one is also correct — I now have
three in two units, not two.

## The finding I have to own: the provenance unit shipped none of its own record

Gate fix-list item 8, verified:

    git ls-files | grep -c 'P31-99'                                    -> 0
    git log --all -- P31-99_RECORDS.md P31-99_CLOSE.md P31-99_UNIT.json -> empty
    P31-99_UNIT.json (disk, 1173 B): files_touched [], 0/0, no docs_commit block

Every other unit's artefact and UNIT.json since P31-95 is tracked. P31-99 — the unit whose entire subject
was record provenance, whose acceptance was "commit the corrected records into the repo that ships them" —
committed none of its own three files, and its own record is the one in the set that does not use the
two-anchor shape that unit introduced. **I wrote that record and I did not commit it.** Eighth consecutive
record-layer defect in this chain and the sixth that is mine; it is the exact defect P31-99 existed to fix,
committed by the closer of P31-99, in the act of closing it.

## Suite

NOT RUN, none owed. No executable byte differs; `dbaaa20..a0e2d80` remains two comment lines.

## Open items

1. **P31-101 (coder)** — complete or honestly narrow the index, fix the L5 anchor, give P31-95/96 their own
   `record_correction`, commit P31-99's three missing artefacts, no product byte.
2. **P31-102 (orchestrator)** — the instrument is mine and the child was right to refuse it: the record's
   provenance sentence claims `unit_record.py` emits `docs_commit`/`product_diff`/`measurement` and it does
   not, and the base fallback silently reports `head^`'s whole-file import when the declared base does not
   resolve (P31-95 claims 726/0 for a 39-line edit). Two anchors, or the claim stops.
3. F2 / measurement instrument — seventeen units. Settle signal still open.
4. Policy with the requester after twenty-three units: A3 cleartext identity-selection under agent-sec
   OFF; blind carry-under-`require`.
5. No push, either repo. P31-17 untouched.
