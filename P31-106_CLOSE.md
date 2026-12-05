# P31-106 — CLOSE

unit: P31-106 (coder=close-census-finaliser)
docs home: /opt/data/plugins/hermes_router (branch test/universal-lane-config)
graded at: 695b79d (docs head when the unit started)
product head: a0e2d803e2a3665caeec44775e6e0fc456aff1a7 (wt-p3001, porcelain 0, base == head)
subject: commit P31-105_CLOSE_PARENT.md and P31-103_CLOSE.md verbatim; re-run the census and state
  convention (b)'s end state. No product code.
artefact: P31-106_RECORDS.md (this repo) / /opt/data/tmp/probe123/P31/P31-106_RECORDS.md (working copy)
suite: NOT RUN, none owed — docs-only, no executable byte differs

## Delivered

1. **P31-105_CLOSE_PARENT.md committed verbatim.** 7678 B, sha256
   `84cb4ddcbba561677d2d926e9ac95f4c72341233907a86c4eea1481901bd72a2` at the /tmp source, at the working
   copy and at `HEAD:P31-105_CLOSE_PARENT.md` — three shas, one number. Not edited, retitled, reformatted
   or "improved": it carries `verdict_sha_of_head a0e2d80` and a close_gate PASS, and any byte change would
   invalidate the gate result it records. `cp -p` (mtime preserved, Dec 5 17:12) then `git add`.
2. **P31-103_CLOSE.md was complete as written, and is committed at its own bytes.** 8875 B, 147 lines,
   sha256 `1410a5e08d3158de27eb632f0d3f2e2a900c619cefa2e5eb751e243baa680b10` on both sides.
   Completeness probe returned 0 for `pending|todo|tbd|placeholder|fixme|XXX|<placeholder>`; the verdict
   block is populated on all four lines (author, reviewed_by, `verdict: FIX-FIRST`,
   `verdict_sha_of_head: a0e2d80`); the single "incomplete" hit is the gate quoting its own Q3 ruling. No
   patch was needed and none was made. Disclosed not fixed: line 1 calls it "close record
   (parent-authored)" while it sits at the own-close path — renaming it would be the same class of edit as
   retitling, so the brief's filename was kept and the mismatch is recorded.
3. **The census is run, not estimated, and it does not reach the brief's three of four.** At this unit's
   head the script prints **3 fully compliant of 6** in the P31-100+ band (P31-101, P31-104, P31-105).
   The brief's denominator was four because it counted a band in which P31-103 held no documents and
   P31-106 did not exist; committing P31-103's close adds a band row and this unit adds another. Both
   numbers are printed in the artefact against the revisions that produce them.
4. **The end state is written into the index, one block beside the convention paragraph**, carrying the
   count, all four short units with their named causes, and the one exception the count cannot show:
   P31-102 has no row in the census at all, because the instrument enumerates units from tracked files.
   The block names the command that reproduces every figure in it.
5. **The anchor set survives the index edit.** 41 rows, 0 failing; `grep -c 'ANCHOR'` = 52 in prose,
   `grep -c '^ANCHOR'` = 41 rows. Same two numbers P31-105 certified.

## What moved in the census, by revision

    at 695b79d (inherited):  10 (b) files, both=2  P31-101 P31-104,  band 4, never-committed: 105_PARENT 7678 B
    at d8281e3 (+A1+A2):     12 (b) files, both=3  P31-101 P31-104 P31-105, band 5, never-committed: 103_UNIT 1323 B
    at this head (+A3/A4/A5): band 6 — P31-106's own close and record land, and its parent close is
                              authored after this turn, so the count stays 3 of 6

## The gap, named rather than rounded

- **P31-100** — one close, parent-authored, correctly at the parent path. The "both" counter cannot
  express "this unit has exactly one close and it is the parent's"; not a defect, a counter shape.
- **P31-103** — close now tracked; parent-close slot empty because its close IS the parent's; its
  `P31-103_UNIT.json` (1323 B) is still disk-only, reported and not committed: the brief names two
  documents, and committing that record as-is would list a fifth band record whose `close_artefact` is a
  /tmp path, moving the pointer metric from 4-of-4 to 4-of-5 while claiming to repair it.
- **P31-102** — the parent-owned instrument, no documents here, no census row. The stated exception.
- **P31-106** — this unit's parent close, authored after this turn by the write boundary, so two of three.

So the sentence in the index says **NOT in force**, and says which units make that true. An honest
three-of-six with four named causes beats a rounded-up "in force".

## Not done, by the brief's edges

No product code (the `:1617` citation at `relay_sec.go:588` is a separate product-authorised unit); no
suite run and no green line; neither policy question decided (blind carry-under-`require`; A3 cleartext
identity-selection under agent-sec OFF); no push, no arm, no close of another unit, P31-17 untouched,
`unit_record.py` not widened into; no historical gate or close edited in place — the two documents were
added, the index block is this unit's own addition. The platform's decision-lane reading suggested editing
P31-105_RECORDS.md; that file is a historical artefact under this brief's verbatim rule, so the work went
to the index and to this unit's records instead.
