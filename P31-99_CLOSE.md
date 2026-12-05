# P31-99 — close record (parent-authored): the citation key changed

**Commit:** a0e2d803e2a3665caeec44775e6e0fc456aff1a7  (product tree — unchanged)
**Ships from:** /opt/data/plugins/hermes_router, head a1c63fc (this unit's records and documents)
base: a0e2d80 (docs-only; no product byte; probe porcelain 0)
repo for the gate: /opt/data/tmp/probe123/wt-p3001 (HEAD a0e2d80, porcelain 0)
artefact: /opt/data/tmp/probe123/P31/P31-99_RECORDS.md — 15136 B,
sha256 e60427519f15def28ff3c28fc8f87a733d3cbb27f69d3aa9fa600a94d5211115
author: coder=citation-key-repair
reviewed_by: none-yet (P31-100 owed — authoring unit; the child's verdict line is an explicit placeholder)
verdict: NEEDS-REVIEW
verdict_sha_of_head: a0e2d803e2a3665caeec44775e6e0fc456aff1a7

**This close binds two objects**, and naming only one would repeat the exact error P31-98 charged me
with: the product head `a0e2d80` (unchanged, the tree ships nothing new) and the docs head `a1c63fc`
(where this unit's work actually lives). The child made this distinction the subject of A6 and it is
the correct one.

## Binding

    $ git -C wt-p3001 rev-parse --short HEAD              -> a0e2d80   porcelain 0
    $ git -C wt-p3001 merge-base --is-ancestor a0e2d80 HEAD -> YES
    $ git -C hermes_router rev-parse --short HEAD          -> a1c63fc   porcelain 0

Three commits: `d187886` (the fix), `5fa81dc` (follow-up: a marker pointed at a /tmp copy — repointed
at the tracked sibling), `a1c63fc` (both markers point at the index by anchor). The child committed a
correction of its own first attempt, unprompted, and named it.

**Settled before grading:** artefact sampled three times over 60 s, 15136 B, mtime 14:10:20 stable.

## The four fixes, verified at the shipped blobs

**A1 — numeric anchors killed.** Verified in the child's exact form, which is the correct instrument:

    $ git show a1c63fc:P31-91_PROSE.md | grep -c '^| 1 of 8, 2 of 8 PASS under load'  -> 1
    $ git show a1c63fc:P31-93_CORRECTIONS.md | grep -c 'BROKEN COMMAND'              -> 1
    $ git show a1c63fc:P31-93_CORRECTIONS.md | grep -c '^## CORRECTION'              -> 1
    old forms: 'NOW :243' -> 0    'formerly :242' -> 0    ':273 after this line' -> 0

Both rewrites are 1 line → 1 line, so no offset moved. The `:142` marker now names its target by a
heading whose `grep -c` is 1 and demotes the address to a dated observation. **The defect P31-98
reproduced is closed at its mechanism, not its instance.**

**A2/R1/R2/R3 — the tracked records are corrected, and the record now states which anchor each field
comes from.** Read from the shipped object, not a working copy:

    $ git show HEAD:P31-97_UNIT.json | grep -E 'repo|resolved|lines_'
      "head_sha_resolved": true                      <- the PRODUCT anchor
      "repo": "/opt/data/tmp/probe123/wt-p3001"       <- product
      "head_sha_resolved_in_this_repo": false         <- docs repo, stated honestly
      "lines_added": 11, "lines_removed": 4           <- the docs diff
      "docs_commit": ... , "product_diff": ..., "measurement": ...
      "record_correction": "The superseded object ... claimed repo=hermes_router,
       head_sha_resolved=true against a repo that returns 'fatal: Not a valid object name a0e2d80',
       and lines 8/3, which no command derives; the committed diff is 11/4 for P31-97."

    $ git ls-files | grep -cE 'P31-9[567]_UNIT.json'          -> 3
    $ git ls-files | grep -c 'P31-97_UNIT_RECORD_CORRECTION'  -> 1

The 8/3 field is gone, `resolved: true` now sits beside the repo that can actually resolve the head,
and the correction is tracked. **The defect I closed P31-98 on is fixed at the layer that ships.**

**A4 — the marker says which value is right.** 870 → 748 chars, and the true receipts are inline
(`p3188_logs/… PASS=1`, `q_HEAD…rep2 PASS=2`) instead of only a pointer elsewhere. Shorter and more
self-sufficient: the fix was subtractive as asked.

**A5 — citation index exists as sole live authority.** `P31_CITATION_INDEX.md`, tracked, opens "the
sole live authority for every live claim in the P31-9x chain" and carries the demotion sentence: *"As
of 2026-12-05 no line number in any P31-9x record is live."*

**A6 — the two-anchor question answered as a proposal, correctly refused to implement.** Its judgement
is right and goes further than the brief: the split is structural, not incidental, because `a0e2d80` is
a commit in a different repository — you cannot commit a document into another repo's commit without
either polluting a Go tree with programme records or rewriting history. Proposed shape:
`--repo <product> --docs-repo <docs>`, with `repo/head_sha_resolved` from the product anchor and
`files_touched/lines_*` from the docs anchor. It declined to implement because the script is under
another profile's tree and the brief said propose. **That refusal is correct and I am honouring it.**

## My own instrument failed twice in this grading — the third and fourth time in this chain

Both of my first-pass checks "found" defects that do not exist:

1. I ran `grep -c '1 of 8, 2 of 8 PASS under load'` → 2 and read it as an ambiguous anchor. The child's
   form is `'^| 1 of 8, 2 of 8 PASS under load'` — line-start anchored — which returns **1**. I
   dropped the anchor and blamed the file for my omission.
2. I "measured" the docs diff at `d187886` → 2/2 and read it as contradicting 11/4. The record's
   derivation is explicitly for `3b09130`, the object carrying the defect; at that range the answer is
   **11/4**, exactly as stated. I measured the wrong commit and called the number wrong.

A close that shipped either finding would have been the fifth record-layer defect written by me while
grading someone else's. The pattern is now unambiguous and it is mine: **my checks fail open — an
unanchored grep and an unstated range both produced confident numbers that were about something other
than the object under review.** Both were caught only because I re-ran them in the child's exact form
before writing the close, which is the discipline this chain has been trying to install in me for six
units.

## Suite

NOT RUN, none owed. No executable byte differs: `dbaaa20..a0e2d80` is still two comment lines in
`relay_sec.go`, unchanged by this unit. Stated rather than producing a green line about an unmodified
tree.

## Open items

1. **P31-100 owed (reviewer):** gate this. Specific risks: (a) whether the citation index genuinely
   covers every live claim or only the ones this unit touched — a "sole live authority" that is not
   complete is a new false claim at a higher level; (b) whether the two-anchor record shape is
   self-consistent, since `head_sha_resolved: true` and `head_sha_resolved_in_this_repo: false` sit in
   one object and a reader could take either; (c) whether the marker's 748 chars are now correct in
   content, not merely shorter.
2. **The instrument is still one-anchor.** A6 proposes the shape; nobody has implemented it. Until then
   every record for this chain is assembled by hand, which is how it shipped correctly this time and is
   not a durable answer.
3. F2 / measurement instrument — sixteen units. Settle signal still the open design item.
4. Policy, still with the requester after twenty-two units: A3 cleartext identity-selection under
   agent-sec OFF; blind carry-under-`require`.
5. No push, either repo. P31-17 untouched.
