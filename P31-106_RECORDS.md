# P31-106 — RECORDS: the last two orphaned closes committed, and the census says three of six

unit: P31-106 (coder=close-census-finaliser)
docs home: /opt/data/plugins/hermes_router (branch test/universal-lane-config)
product tree: /opt/data/tmp/probe123/wt-p3001 — read-only for this unit, HEAD a0e2d80, porcelain 0
docs head this unit started from: 695b79d
subject: commit P31-105_CLOSE_PARENT.md and P31-103_CLOSE.md verbatim, re-run the census at the new head,
state convention (b)'s status as a fact a later reader can re-check. No product code, no suite.
suite: NOT RUN, none owed — docs-only, no executable byte differs. No green line is produced or claimed.

## A1 — P31-105_CLOSE_PARENT.md committed verbatim. VERIFIED.

    $ sha256sum /opt/data/tmp/probe123/P31/P31-105_CLOSE_PARENT.md
    84cb4ddcbba561677d2d926e9ac95f4c72341233907a86c4eea1481901bd72a2  .../P31-105_CLOSE_PARENT.md
    $ cp -p .../P31-105_CLOSE_PARENT.md ./P31-105_CLOSE_PARENT.md
    $ sha256sum /opt/data/tmp/probe123/P31/P31-105_CLOSE_PARENT.md P31-105_CLOSE_PARENT.md
    84cb4ddcbba561677d2d926e9ac95f4c72341233907a86c4eea1481901bd72a2  /opt/data/tmp/probe123/P31/P31-105_CLOSE_PARENT.md
    84cb4ddcbba561677d2d926e9ac95f4c72341233907a86c4eea1481901bd72a2  P31-105_CLOSE_PARENT.md
    $ stat -c '%n %s' P31-105_CLOSE_PARENT.md
    P31-105_CLOSE_PARENT.md 7678
    $ git cat-file -s HEAD:P31-105_CLOSE_PARENT.md
    7678
    $ git show HEAD:P31-105_CLOSE_PARENT.md | sha256sum
    84cb4ddcbba561677d2d926e9ac95f4c72341233907a86c4eea1481901bd72a2  -

Three shas, one number. 7678 B on disk, 7678 B in the blob. Not edited, retitled, reformatted or
"improved": the document carries `verdict_sha_of_head a0e2d803e2a3665caeec44775e6e0fc456aff1a7` and a
close_gate PASS against wt-p3001 at a0e2d80, and any byte change would invalidate the gate result it
records. `cp -p` only — mtime preserved (Dec 5 17:12), so the committed blob and the working copy are the
same object as far as the filesystem can tell.

Committed in `d8281e3` together with A2's document; `git diff --name-status d8281e3~1..d8281e3` prints
`A P31-103_CLOSE.md` and `A P31-105_CLOSE_PARENT.md` — two additions, no modifications:

    $ git diff --numstat d8281e3~1..d8281e3
    147     0       P31-103_CLOSE.md
    128     0       P31-105_CLOSE_PARENT.md

128 added lines / 0 removed for the parent close, which is its 7678 B rendered as lines. Zero removed
lines is the mechanical statement that nothing that was already tracked moved.

## A2 — P31-103_CLOSE.md: committed, and it was complete as written. VERIFIED.

Read before commit, as the brief requires. The completeness test applied and its output:

    $ grep -nciE "pending|todo|tbd|placeholder|fixme|XXX|<[a-z_]+>" P31-103_CLOSE.md
    0
    $ grep -nci "draft|unfinished|incomplete|to be filled" P31-103_CLOSE.md
    1     -> line 85: 'is called "accurate and incomplete" and I accept both halves'
    $ sed -n 9,12p P31-103_CLOSE.md
    author: reviewer=p31101-index-gate
    reviewed_by: reviewer=p31101-index-gate
    verdict: FIX-FIRST
    verdict_sha_of_head: a0e2d803e2a3665caeec44775e6e0fc456aff1a7

The single hit for "incomplete" is the gate quoting its own Q3 assessment, not an unfilled field. The
verdict block is populated on all four lines: author, reviewed_by, verdict FIX-FIRST, and the head sha.
147 lines, 8875 B, seven populated H2 sections (Binding, Verdict, the parent's-own-finding section, the
rejected sub-claim, Suite, Open items). **Finding: complete as written. No patch was needed and none was
made.** The as-is commitment is therefore not exercised for this document — it is committed at exactly
the bytes the parent wrote, sha256 on both sides:

    $ sha256sum /opt/data/tmp/probe123/P31/P31-103_CLOSE.md P31-103_CLOSE.md
    1410a5e08d3158de27eb632f0d3f2e2a900c619cefa2e5eb751e243baa680b10  /opt/data/tmp/probe123/P31/P31-103_CLOSE.md
    1410a5e08d3158de27eb632f0d3f2e2a900c619cefa2e5eb751e243baa680b10  P31-103_CLOSE.md
    $ git cat-file -s HEAD:P31-103_CLOSE.md ; git show HEAD:P31-103_CLOSE.md | sha256sum
    8875
    1410a5e08d3158de27eb632f0d3f2e2a900c619cefa2e5eb751e243baa680b10  -

One property of the document that a reader will trip on, recorded rather than fixed because fixing it
means renaming a historical close: **its line 1 reads "close record (parent-authored)"**. P31-103 was a
gate unit; its close is the reviewer's, so under (b) its document belongs beside at
`P31-103_CLOSE_PARENT.md`. It is committed here at `P31-103_CLOSE.md` — the filename the brief names and
the filename it already had on disk. Renaming it would be the same class of edit as retitling it, so the
path was kept and the mismatch is disclosed here. Effect on the census: P31-103 now counts as a unit with
a tracked close, which is what moves the band from four to five.

Orphan status before this commit, stated as the brief states it:

    $ git log --all --oneline -- P31-103_CLOSE.md | wc -l
    0
    $ git log --all --oneline -- P31-103_CLOSE.md | wc -l   # after d8281e3
    1

## A3 — the census re-run at the new head. The count is three of six, not three of four.

`python3 /opt/data/tmp/probe123/P31/_p31105_a3_census.py <rev>` — taken at every relevant revision, because
the denominator moves as documents land.

Before this unit, at the head it inherited (695b79d):

    revision: 695b79d
    tracked files at the (b) paths: 10  (3 close, 3 parent, 4 record)
    units with both (fully (b)-compliant): 2  P31-101 P31-104
    units in the P31-100+ band: 4  (P31-100 P31-101 P31-104 P31-105)
    files present on disk but never committed: P31-100_CLOSE.md 7755 B, P31-105_CLOSE_PARENT.md 7678 B

After A1+A2, at d8281e3:

    revision: HEAD   (d8281e3)
    tracked files at the (b) paths: 12  (4 close, 4 parent, 4 record)
    units with a tracked close:            4  P31-101 P31-103 P31-104 P31-105
    units with a tracked parent close:     4  P31-100 P31-101 P31-104 P31-105
    units with both (fully (b)-compliant): 3  P31-101 P31-104 P31-105
    units with a tracked UNIT record:      4  P31-100 P31-101 P31-104 P31-105
      of those, close_artefact resolves:   4  P31-100 P31-101 P31-104 P31-105
    units in the P31-100+ band: 5  (P31-100 P31-101 P31-103 P31-104 P31-105)
      tracked close: 4   tracked parent close: 4   tracked record: 4
    raw _CLOSE path matches at this rev: 14  (of which P31: 9)
    files present on disk but never committed at this rev (the defect class):
      P31-100_CLOSE.md  7755 B
      P31-103_UNIT.json  1323 B

At this unit's closing head — `3ed39d7`, the commit that ships the index block and this unit's three
documents — the figure is re-printed here rather than promised, because the promise is the defect class:

    $ python3 /opt/data/tmp/probe123/P31/_p31105_a3_census.py 3ed39d7
    revision: 3ed39d7
    tracked files at the (b) paths: 14  (5 close, 4 parent, 5 record)
    units with a tracked close:            5  P31-101 P31-103 P31-104 P31-105 P31-106
    units with a tracked parent close:     4  P31-100 P31-101 P31-104 P31-105
    units with both (fully (b)-compliant): 3  P31-101 P31-104 P31-105
    units with a tracked UNIT record:      5  P31-100 P31-101 P31-104 P31-105 P31-106
      of those, close_artefact resolves:   5  P31-100 P31-101 P31-104 P31-105 P31-106
    units in the P31-100+ band: 6  (P31-100 P31-101 P31-103 P31-104 P31-105 P31-106)
      tracked close: 5   tracked parent close: 4   tracked record: 5
    raw _CLOSE path matches at this rev: 15  (of which P31: 10)
    files present on disk but never committed at this rev (the defect class):
      P31-100_CLOSE.md  7755 B
      P31-103_UNIT.json  1323 B

**3 fully compliant of 6**, band of 6, pointer metric 5 of 5. That is the number the index sentence
carries, and it is the number a later reader gets by running the command in that sentence.

Self-correction, stated rather than silently applied: the first version of this section said the figure
was "re-printed at the bottom of this file against the sha that ships it" and did not print it. That is
the same defect class this chain keeps producing — a document asserting a measurement it has not taken.
It was replaced with the actual run above, in a follow-up commit after `3ed39d7`, which is why this file's
blob differs from the one that commit carried; the consequence is that `3ed39d7` is the sha that first
shipped these documents, not the sha of this final blob.

The brief's arithmetic was three of four and the census's own arithmetic is three of six, and the two
differences are both produced by this unit succeeding:

| unit | own close | parent close | record | why the gap |
|---|---|---|---|---|
| P31-100 | none exists | tracked `P31-100_CLOSE_PARENT.md` 7755 B | tracked, resolves | close is parent-authored; the single document is correctly at the parent path, so there is no unit close to pair it with. Not a defect — a naming shape the "both" counter cannot express |
| P31-101 | tracked 3155 B | tracked 10269 B | tracked, resolves | fully compliant — the reference instance |
| P31-102 | absent | absent | absent | parent-owned instrument (`unit_record.py`); no documents in this tree at all — **it does not appear as a census row**, because the census enumerates units from tracked (b) files |
| P31-103 | **tracked from this commit** (8875 B, parent-authored document) | absent | absent — 1323 B on disk only | the close is tracked now; the parent-close slot is empty by construction (its close IS the parent's) and `P31-103_UNIT.json` was never committed |
| P31-104 | tracked 4422 B | tracked 8070 B | tracked, resolves | fully compliant |
| P31-105 | tracked 6666 B | **tracked from this commit** 7678 B | tracked, resolves | fully compliant — closes the gap the previous unit reported |
| P31-106 | tracked from this commit | absent — outside this tree | tracked, resolves | author is the child; the parent close is authored after this turn and cannot be committed by it, the same boundary that made P31-105's document this unit's work |

Two things the brief's four-unit expectation did not carry and the census does:

1. **P31-102 has no row.** The brief expects it as the named exception; the instrument prints a band of
   units derived from tracked files, so a unit with zero documents is invisible to it rather than listed
   as an exception. The exception is real and has to be stated in prose — the table above is where. A
   later reader who runs only the script will not see P31-102 at all.
2. **Committing a document enlarges the denominator.** Each unit that ships its own close adds a band row,
   and the ratio cannot reach 1.0 while the closing unit's parent close is authored outside the tree.
   Three of six is the honest number; three of four was the number the band produced while P31-103 had
   no documents and P31-106 did not exist.

The remaining never-committed file at the closing head is `P31-103_UNIT.json`, 1323 B, which is new to
this census: before A2 that unit had no tracked file, so the script never reached its record. It is
**reported, not committed**, for two measured reasons: the brief names exactly two documents, and the
record's `close_artefact` is `"/opt/data/tmp/probe123/P31/P31-103_CLOSE.md"` — committing it as-is would
add a fifth band record one of which does not resolve, moving the pointer metric from 4-of-4 to 4-of-5
while claiming to repair records. Repointing it is a record-husbanding act with its own booking.

## A4 — the convention's end state, one sentence in the index. VERIFIED.

Placed in `P31_CITATION_INDEX.md` directly after the paragraph that rejects convention (a), beside the
"(b), stated" block. The sentence carries the count and every exception, and was worded so a reader can
diff it against A3's output:

    **Status at P31-106, checkable against the census:** (b) is NOT in force — ... (see index)

Verified against the census at the head that ships it, not against the sentence's own confidence: the
count in the sentence is A3's `fully (b)-compliant: 3`, the denominator is A3's band size, and each named
short unit appears in A3's table. Nothing in the sentence is an aspiration ("should", "will", "once the
remaining units land"): every clause is a file state or a boundary.

The anchor set was re-run after the index edit, because an edit to the index is the one thing that can
break it:

    $ python3 <inline ANCHOR replay over P31_CITATION_INDEX.md: 41 rows, rev:path + expected count + regex>
    rows 41 failing 0
    $ grep -c 'ANCHOR' P31_CITATION_INDEX.md ; grep -c '^ANCHOR' P31_CITATION_INDEX.md
    52
    41

41 rows, 0 failing, unchanged from the count P31-105 certified. The 52 is the word appearing in prose
(block intro, the census-zeros clause); the 41 is the machine-checked row count. Same two numbers, same
distinction, no new anchor owed: this unit's sentences cite files and counts, not line-anchored literals.

## A5 — this unit's own records, committed in this unit. VERIFIED.

    P31-106_RECORDS.md   this file
    P31-106_CLOSE.md     the unit's own close (child-authored, at the (b) own-close path)
    P31-106_UNIT.json    the record, close_artefact -> P31-106_CLOSE.md (tracked, resolves)

The record's `docs_commit` cannot state the sha of the commit that contains it, so it names the batch
commit and is itself bound in the following commit that changes only that field — the P31-104 pattern,
disclosed in the record rather than papered over. `lines_added`/`lines_removed` are null for the same
reason they were null in P31-104 and P31-105: a record asserting the size of a diff that does not yet
exist is the defect this chain keeps producing.

## Product anchor — unchanged, and stated as a read rather than a claim

    $ git -C /opt/data/tmp/probe123/wt-p3001 rev-parse HEAD
    a0e2d803e2a3665caeec44775e6e0fc456aff1a7
    $ git -C .../wt-p3001 status --porcelain | wc -l
    0
    $ git -C .../wt-p3001 diff --numstat dbaaa20..a0e2d80
    2       0       internal/server/relay_sec.go
    $ git -C .../wt-p3001 ls-tree -r --name-only HEAD | grep -c '^P31-'
    0

base == head, porcelain 0, zero P31 files in the product tree. The two comment lines at
dbaaa20..a0e2d80 predate every unit in this band and were not touched.

## Not done, by the brief's edges

- No product code. The `:1617` citation at `relay_sec.go:588` (index says "relay_ws.go:1610 then :1618"
  when the abort is at :1617) remains a product-authorised unit.
- No suite run: docs-only, no executable byte differs, so no green line appears in this file.
- Neither policy question decided: blind carry-under-`require`; A3 cleartext identity-selection under
  agent-sec OFF.
- No push, either repo. No arm, no close of another unit. P31-17 untouched. `unit_record.py` (P31-102,
  parent-owned) not widened into.
- No historical gate or close edited in place. P31-103_CLOSE.md and P31-105_CLOSE_PARENT.md were added,
  not modified; the index sentence is this unit's own addition.
- The platform's decision-lane reading suggested editing P31-105_RECORDS.md; it is a historical artefact
  under this brief's verbatim rule, so the work went to the index and to this file instead.

## Open items

1. **`P31-103_UNIT.json` 1323 B, on disk only** — the single never-committed file at this head. Needs a
   record-husbanding unit: commit it, repoint `close_artefact` from the /tmp path at the now-tracked
   `P31-103_CLOSE.md`, and decide whether its parent-authored close should sit at
   `P31-103_CLOSE_PARENT.md` instead of the own-close path.
2. **P31-106's parent close** is authored after this turn and, by the write boundary, is P31-107's first
   task; until it ships, P31-106 is (b)-compliant on two of three documents.
3. **P31-102 (orchestrator, rev 1074)** — the instrument, unarmed; and it is invisible to the census it
   is meant to police, which is itself a finding about the instrument.
4. **The `:1617` product citation** — product byte, needs a product-authorised unit. Unchanged for four
   units.
5. **P31-95/96/97's records still name /tmp closes tracked nowhere**; nineteen closes (P31-77..P31-94,
   P31-98) remain on disk in no commit. Record-husbanding unit.
6. Policy with the requester after twenty-eight units: A3 cleartext identity-selection under agent-sec
   OFF; blind carry-under-`require`.
7. No push, either repo. P31-17 untouched.

---

reviewed_by: null (awaiting the next gate)
verdict: NEEDS-REVIEW
verdict_sha_of_head: a0e2d803e2a3665caeec44775e6e0fc456aff1a7
