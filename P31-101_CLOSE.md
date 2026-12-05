# P31-101 — CLOSE

unit: P31-101 (coder=index-completeness)
docs home: /opt/data/plugins/hermes_router
product head: a0e2d803e2a3665caeec44775e6e0fc456aff1a7 (wt-p3001, porcelain 0, base == head)
subject: fix the citation index and the record set around it; no product code
artefact: P31-101_RECORDS.md (this repo) / /opt/data/tmp/probe123/P31/P31-101_RECORDS.md (working copy)

## Delivered

1. **COMPLETE, not narrow.** P31_CITATION_INDEX.md now carries 14 of 14 of P31-91_PROSE.md's figure
   rows (was 3) and all 7 figure groups of the shipped comment at a0e2d80 (L6-L12), plus 41
   machine-checked `ANCHOR` rows, verified 41/41 with 0 failing.
2. **L5 anchor fixed.** `"head_sha_resolved_in_this_repo": false` -> grep -c = 1 in each of
   P31-95/96/97_UNIT.json; the previous literal returned 0. Both readings measured and adjudicated in
   A2 of the artefact: the parent is right that the p3190 PASS-0 line is a receipt result, the gate is
   right that an anchor was broken, and the broken one is L5.
3. **Record keys renamed** to the two-anchor shape across P31-95/96/97/99: repo, head_sha_resolved,
   files_touched, lines_* name the docs commit where those files resolve; product_repo, product_head,
   product_head_resolved, product_diff name the product anchor.
4. **Two underived line figures corrected**: P31-95 726/0 (whole-file import, because 590657c's parent
   lacks the files) -> 38/0 measured from the blobs; P31-96 28/9 (second commit only) -> 311/0 over
   the unit's two commits.
5. **record_correction distinct** per unit, three md5s, none crediting unit_record.py for fields it
   does not emit.
6. **P31-99's three files tracked** (ls-files count 3) and its record regenerated in the two-anchor
   shape with both ranges stated.
7. **Demotion enumeration extended** (P31-90/92/94_REGATE.md + the records added since) and the
   one-clause `:242` occupant note restored in the demoted-address list; marker unchanged at
   **739 chars / 748 bytes**, with the byte-vs-char history stated at five commits.

## Suite

NOT RUN, none owed, no green line. No executable byte differs: wt-p3001 at a0e2d80, porcelain 0,
`git diff --numstat dbaaa20..a0e2d80` = `2 0 internal/server/relay_sec.go`, two comment lines that
predate every unit in this chain.

## Edges respected

No product code. No push. No arm/close of another unit. P31-17 untouched. No historical gate or close
edited in place (P31-93:68's "fourteen" and P31-99's 748-"chars" are recorded, not rewritten). Neither
policy question decided: blind carry-under-`require`; A3 cleartext identity-selection under agent-sec
OFF — unruled for twenty-three units. The instrument was not widened; `--repo/--docs-repo` is the
parent's booking.

## Open item

A product-authorised unit should add the one-clause pointer from relay_sec.go's comment to this index
(L6-L12). It cannot be added from a docs-only unit without a product byte; the index states that, with
the measurement showing the two repos share no file, rather than leaving the hole.

---

reviewed_by: null (awaiting the next gate)
verdict: NEEDS-REVIEW
verdict_sha_of_head: a0e2d803e2a3665caeec44775e6e0fc456aff1a7
