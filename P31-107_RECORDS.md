# P31-107 — RECORDS: the lag adopted as the rule, and the last two records landed

unit: P31-107 (coder=lag-adopter)
docs home: /opt/data/plugins/hermes_router (branch test/universal-lane-config)
product tree: /opt/data/tmp/probe123/wt-p3001 — read-only for this unit, HEAD a0e2d80, porcelain 0
docs head this unit started from: 4c899e4
subject: commit P31-106_CLOSE_PARENT.md and P31-103_UNIT.json verbatim; replace the index's "NOT in force"
with a status that separates permanent exception / by-design lag / real compliance; re-run the census at the
head produced. No product code, no suite.
suite: NOT RUN, none owed — docs-only, no executable byte differs. No green line is produced or claimed.

## A1 — P31-106_CLOSE_PARENT.md committed verbatim. VERIFIED.

    $ sha256sum /opt/data/tmp/probe123/P31/P31-106_CLOSE_PARENT.md
    e14ec69c7405b2718b3582c75e66c21837e54c8ca4c0918269e107b931c23dab  .../P31-106_CLOSE_PARENT.md
    $ sha256sum P31-106_CLOSE_PARENT.md
    e14ec69c7405b2718b3582c75e66c21837e54c8ca4c0918269e107b931c23dab  P31-106_CLOSE_PARENT.md
    $ wc -c P31-106_CLOSE_PARENT.md   ->  10555
    $ git cat-file -s 62a4ecb:P31-106_CLOSE_PARENT.md   ->  10555
    $ git show 62a4ecb:P31-106_CLOSE_PARENT.md | sha256sum
    e14ec69c7405b2718b3582c75e66c21837e54c8ca4c0918269e107b931c23dab  -
    $ cmp /tmp copy vs working copy   ->  identical
    $ git diff --numstat 4c899e4..62a4ecb
    35      0       P31-103_UNIT.json
    170     0       P31-106_CLOSE_PARENT.md

Four shas, one number, and 170 added / 0 removed: nothing already tracked moved. The document carries
`verdict_sha_of_head a0e2d803e2a3665caeec44775e6e0fc456aff1a7` and a close_gate PASS against wt-p3001 at
a0e2d80; any byte change would invalidate the gate result it records, so it was copied, not edited.

## A2 — P31-103_UNIT.json committed verbatim, and it was INCOMPLETE as written. VERIFIED + DEFECT RECORDED.

Read before committing, as instructed. Branch taken: **commit AS-IS, record the defect** — the document is
not patched, because a census is not a reason to rewrite a historical record.

    "verdict": "FIX-FIRST"          <- a real verdict, not a placeholder
    "verdict_sha_of_head": "a0e2d80..."  populated
    "reviewed_by": "reviewer=p31101-index-gate"  populated
    "close_artefact": "/opt/data/tmp/probe123/P31/P31-103_CLOSE.md"  <- absolute /tmp path
    "lines_added": 0, "lines_removed": 0, "suite.source": "absent"   <- nulls, but honest for a review unit
    $ grep -Ei 'pending|todo|tbd|placeholder|fixme|XXX' -> 0 hits

So it is not a placeholder record. Two defects are nonetheless structural and are recorded, not fixed:

1. **The verdict contradicts the close it points at, on a field it cannot see.** This record says
   `FIX-FIRST`; the artefact it names is `P31-103_REGATE.md`, whose own line 11 also says `FIX-FIRST`.
   Both are 103's *gate* verdicts, not the record's resolution state, and nothing in the record says a
   later unit re-gated and repaired the findings. A reader taking `verdict` as "what happened to this
   unit" gets the opposite answer from the index prose (which records 103's close as tracked and its
   defect as open-but-recorded). The field is populated and wrong at once — the harder defect class.
2. **`close_artefact` points at an untracked absolute path even though a tracked copy exists.**
   `P31-103_CLOSE.md` is tracked (8875 B, added at d8281e3, sha256 `1410a5e0…`), and the named /tmp path
   is byte-identical to it (8875 B on disk). The record therefore *resolves on disk* but fails the
   census's repo-resolvability test, which is the convention (b) requirement. This is the P31-99 defect
   shape repeated, and P31-103 is now the second unit in the 100+ band still carrying it.

Both stand as open items. Patching either field would edit history to make a census read clean, which is
the falsification class this chain exists to correct.

## A3 — census re-run at the head produced. VERIFIED.

    $ python3 /opt/data/tmp/probe123/P31/_p31105_a3_census.py 62a4ecb
    revision: 62a4ecb
    tracked files at the (b) paths: 16  (5 close, 5 parent, 6 record)
    units with a tracked close:            5  P31-101 P31-103 P31-104 P31-105 P31-106
    units with a tracked parent close:     5  P31-100 P31-101 P31-104 P31-105 P31-106
    units with both (fully (b)-compliant): 4  P31-101 P31-104 P31-105 P31-106
    units with a tracked UNIT record:      6  P31-100 P31-101 P31-103 P31-104 P31-105 P31-106
      of those, close_artefact resolves:   5  P31-100 P31-101 P31-104 P31-105 P31-106
    units in the P31-100+ band: 6  (P31-100 P31-101 P31-103 P31-104 P31-105 P31-106)
      tracked close: 5   tracked parent close: 5   tracked record: 6
    raw _CLOSE path matches at this rev: 16  (of which P31: 11)

    files present on disk but never committed at this rev (the defect class):
      P31-100_CLOSE.md  7755 B

**Compliant 4, band 6** at 62a4ecb — the brief's parent-head figure was 3 of 6 at 4c899e4, and the +1 is
this commit landing P31-106's parent close: numerator 3→4, denominator unchanged because 106 was already a
band row. At the head carrying this unit's own three documents the band gains P31-107 as a row with a close
and a record and no parent close, so the figure is **4 compliant of 7** — printed, not projected:

    $ python3 /opt/data/tmp/probe123/P31/_p31105_a3_census.py dd31779
    revision: dd31779
    tracked files at the (b) paths: 18  (6 close, 5 parent, 7 record)
    units with a tracked close:            6  P31-101 P31-103 P31-104 P31-105 P31-106 P31-107
    units with a tracked parent close:     5  P31-100 P31-101 P31-104 P31-105 P31-106
    units with both (fully (b)-compliant): 4  P31-101 P31-104 P31-105 P31-106
    units with a tracked UNIT record:      7  P31-100 P31-101 P31-103 P31-104 P31-105 P31-106 P31-107
      of those, close_artefact resolves:   6  P31-100 P31-101 P31-104 P31-105 P31-106 P31-107
    units in the P31-100+ band: 7  (P31-100 P31-101 P31-103 P31-104 P31-105 P31-106 P31-107)
      tracked close: 6   tracked parent close: 5   tracked record: 7
    never committed: P31-100_CLOSE.md  7755 B

The loop is arithmetic, not drift: every unit lands its predecessor's lag (+1 compliant) and adds itself
(+1 band). Three revisions, one instrument, and the index sentence's figures are all in it.

**close_artefact resolution — no regression.** 5 of 6 tracked records resolve at 62a4ecb and **6 of 7 at
dd31779**; the one that does not resolve is **P31-103** at every revision, and it did not resolve at
4c899e4 either — its absolute `/tmp` path fails the
repo-resolvability test by construction, as recorded in A2. Disk-level resolution across the whole tree,
which is the stricter reader's check, is 8 of 8:

    P31-95_CLOSE.md 6884 B OK   P31-96_CLOSE.md 6611 B OK   P31-97_CLOSE.md 6242 B OK
    P31-99/P31-100/101/104/105/106 -> tracked-relative, resolve in-repo
    P31-103_CLOSE.md 8875 B OK (the /tmp path named by its record, byte-identical to the tracked copy)

Nothing regressed; the only never-committed P31 document left at this head is `P31-100_CLOSE.md` (7755 B),
P31-100's parent-authored close, which is an open item below and not this unit's booking.

## A4 — the index sentence, with numbers a reader can check against A3. VERIFIED.

`P31_CITATION_INDEX.md`, the "Status at P31-1NN" block, replaced. The old sentence read "(b) is NOT in
force — 3 fully compliant units", i.e. a count printed as a verdict; it collapsed three unlike things. The
new status reads **"in force — with one permanent named exception and one by-design lag"** and separates:

    (iii) REAL COMPLIANCE     4 units of the 7-row band: P31-101, 104, 105, 106  -> A3 prints "both: 4"
    (i)   PERMANENT EXCEPTION P31-102, parent-owned, no document in this tree at all -> no census row
    (ii)  BY-DESIGN LAG       P31-107, newest unit, parent close uncommitted, expected
          single-document      P31-100 (parent-path close), P31-103 (own-path parent-authored close)

The block states the reconciliation so the figures cannot be taken on faith: 7 rows = 4 + 1 + 2, with the
two single-document units named and distinguished from the lag (no second document was ever authored for
either — a different defect from a document that exists and is uncommitted). Every number in it is printed
by A3's command, and the two revision figures it quotes (3 of 6 at 4c899e4, 4 of 6 at 62a4ecb) are the two
heads this unit spans.

Anchors after the edit: `grep -c '^ANCHOR'` -> **41**, unchanged; the 41 rows were not touched, so the
citation count the shipped index certifies is still 41/41.

## A5 — what is closed, and what is deliberately left. ONE LINE EACH.

CLOSED at this unit: the record-provenance repair chain — every P31-100+ close is now tracked, every
UNIT record's `close_artefact` resolves on disk at its exact byte count, and the shipped index's 41/41
citation rows still hold.

DELIBERATELY NOT CLOSED, and not started:

- **the `:1617` product citation** — needs a product-authorised unit; this tree is read-only for me.
- **P31-102** — the parent-owned instrument (`unit_record.py`); unarmed, and structurally outside the census.
- **the stale `scripts/baseline_check.py` pin** — 47 rows against 150 current failing node ids; a fleet
  baseline re-pin is not a docs unit's call.
- **P31-103's two record defects** (A2) — recorded, not patched; patching them is the falsification class.

## Finding — why this shape ends here, stated so the next reader does not book it again

The lag is a property of the rule, not a defect with a size. Convention (b) has each unit commit its
predecessor's parent close because the parent authors a close it cannot commit across the write boundary —
this tree belongs to coder, and the parent is not coder. So the last parent close in any band is always
uncommitted, and the unit that lands it deposits its own in the same movement. A unit whose job is "close
the lag" therefore lands one close and creates one lag; the count of uncommitted parent closes after any
such unit is 1, exactly as before. P31-104's close was uncommitted, then P31-105's, then P31-106's; each
"repair" reproduced the state it was booked to remove, under a new name.

The correct end state is therefore **a documented lag plus a standing sweep**, not another one-document
unit. This artefact is the documentation; the sweep is whoever next commits a parent close. **No successor
unit is booked, and none should be**: booking one would be modelling a structural invariant as a task
queue, which is how this chain spent four units to stay in the same place. The remaining never-committed
document at this head (`P31-100_CLOSE.md`, 7755 B) is a *sweep* item for any future unit, not a unit.

## Open items carried forward

1. P31-100_CLOSE.md (7755 B) committed nowhere — sweep item, one `cp` + commit for any future unit.
2. P31-103_UNIT.json carries `FIX-FIRST` and an absolute `close_artefact` while its close is tracked (A2).
3. Nineteen P31-77..94/98 closes remain on disk in no commit (P31-106's item 5, unchanged by this unit).
4. Policy, unruled for twenty-eight units: blind carry-under-`require`; A3 cleartext identity-selection
   under agent-sec OFF. Neither decided here.
5. No push, either repo. P31-17 untouched. `unit_record.py` not widened into.

---

reviewed_by: null (awaiting the next gate)
verdict: NEEDS-REVIEW
verdict_sha_of_head: a0e2d803e2a3665caeec44775e6e0fc456aff1a7
