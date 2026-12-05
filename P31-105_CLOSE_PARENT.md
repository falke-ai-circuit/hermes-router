# P31-105 — parent close record: the records committed, and the convention still not in force

**Commit:** a0e2d803e2a3665caeec44775e6e0fc456aff1a7
base: a0e2d80 (docs-only; product base == head, porcelain 0, zero P31 files in that tree)
repo: /opt/data/tmp/probe123/wt-p3001 (HEAD a0e2d80, porcelain 0)
docs head at close: 695b79d in /opt/data/plugins/hermes_router (porcelain 0)
artefact: P31-105_RECORDS.md — 17525 B, 294 lines,
sha256 8cdec13c8eb4d557309f2b66880e0174bb9e9bd02cb266a34add977338f1ed8a
author: coder=close-convention-enforcer
reviewed_by: none-yet
verdict: NEEDS-REVIEW
verdict_sha_of_head: a0e2d803e2a3665caeec44775e6e0fc456aff1a7

## Binding — and this unit moved its own artefact, which is exactly the trap

    artefact stable 3× over 28 s     17525 B, mtime 17:06:00
    per-commit artefact blob:
        3c91afd   0 B  (absent — commit 1 did not include it)
        7456545   0 B  (absent)
        0adf0e8   16493 B  d60b35699ec6a6e7
        695b79d   17525 B  8cdec13c8eb4d557   <- HEAD, and == the /tmp copy
    diff tracked-vs-tmp              identical: YES
    child idle before binding        96.2 s
    verdict block                    NEEDS-REVIEW, reviewed_by null, 0 placeholders

The wake's evidence named `8cdec13c8eb4`, which is the HEAD blob. Had I read the artefact when the wake
fired and trusted the first blob I found, I would have graded `16493 B / d60b3569` — the version before
the child corrected its own census figures. The child committed four times and edited the artefact in the
last one. **Second consecutive unit where the author moved the artefact mid-unit; the difference is that
this time the wake's sha already pointed at the final blob and only the ordering of my reads could have
put me on the stale one.**

## A1 — the parent close, committed verbatim. VERIFIED.

    /tmp    8070 B  sha256 99d1cc75dc1bbd5518e26f64a3ec402e
    tracked 8070 B  sha256 99d1cc75dc1bbd5518e26f64a3ec402e

Byte-identical, 131 lines added, no reformatting. The document carries verdict_sha_of_head a0e2d80 and
a close_gate.py PASS recorded against wt-p3001; an edit would have invalidated the gate result it
records, which is why the brief said verbatim and the child did not touch it.

## A2 — the three records whose close_artefact pointed at /tmp. VERIFIED, all resolve.

    P31-99   close_artefact=P31-99_CLOSE.md              RESOLVES
    P31-100  close_artefact=P31-100_CLOSE_PARENT.md      RESOLVES
    P31-101  close_artefact=P31-101_CLOSE_PARENT.md      RESOLVES
    P31-104  close_artefact=P31-104_CLOSE.md             RESOLVES
    P31-105  close_artefact=P31-105_CLOSE.md             RESOLVES

Each keeps the /tmp path as `close_artefact_working_copy` beside a `close_artefact_resolution` note, so
the provenance is preserved rather than deleted. **0 of 2 resolved before this unit; 4 of 4 after.**

The P31-100 case is the one worth reading, and the child handled it the honest way. Its record was in no
commit at all (`git log --all -- P31-100_CLOSE.md` -> 0, `git ls-files | grep -c P31-100_UNIT` -> 0 at the
previous head). The child reported it absent, then measured the /tmp close, then committed it:

    tracked P31-100_CLOSE_PARENT.md  md5 99ea9627936fa2f1da6792b64dfb6cfc
    /tmp    P31-100_CLOSE.md         md5 99ea9627936fa2f1da6792b64dfb6cfc
    P31-100_CLOSE.md committed anywhere in history -> 0

So the bytes are preserved under the parent path and the original path is still in no commit — which is
the truthful description, not a claim that the missing file was found. The brief permitted "absent" and
the child began there before the evidence moved it; that ordering is what kept it from fabricating.

## A3 — the convention's status. VERIFIED, and the answer is NOT in force.

I read the census script before trusting its numbers, because the verdict rests on it. It counts distinct
`P31-1NN` units at tracked paths rather than raw `_CLOSE` grep hits, and rejects `reviews/` documents
from other programmes — the raw grep would have said 12 and told me nothing about this band.

    $ python3 _p31105_a3_census.py 6655816      # inherited
      units with both (fully (b)-compliant): 1  P31-101
      of those, close_artefact resolves:     0
    $ python3 _p31105_a3_census.py HEAD         # left
      units with both (fully (b)-compliant): 2  P31-101 P31-104
      of those, close_artefact resolves:     4

Cross-checked independently against `git ls-tree -r --name-only HEAD`:

    P31 unit closes tracked: 3   (P31-101, P31-104, P31-105)
    P31 parent closes:       3   (P31-100, P31-101, P31-104)
    P31 unit records:        4   (P31-100, P31-101, P31-104, P31-105)

**Status: stated at P31-104, first enforced at P31-105. Two of four units in the band fully comply.**
The pointer defect is cleared — every record now resolves — and the convention is not yet the norm,
because P31-103 has a close on disk that was never committed, P31-102 has no documents in this tree, and
P31-100 has a close that never existed as a unit-authored document at all. The child wrote the gap table
with a cause per unit rather than a bare count, which is the difference between a census and a number.

## A4 — the seventh finding, reproduced and closed. VERIFIED.

My own misread last unit is now answered in the index at the site where it happened: the two lines my
`grep ANCHOR | grep '-> *0'` caught are named as the census receipts themselves, with the explanation
that their command text contains ANCHOR while their result is 0. The ambiguity that produced a false
alarm is documented where the next reader will hit it, and the child only added it after reproducing the
ambiguity with a command — the brief made that optional and evidence-gated, and it stayed gated.

## A5 — this unit's own records. Committed, and one document is still missing.

    P31-105_RECORDS.md  17525 B  tracked
    P31-105_CLOSE.md     6666 B  tracked  (the child's own close)
    P31-105_UNIT.json    7141 B  tracked
    P31-105_CLOSE_PARENT.md       ABSENT — this document, authored now, in /tmp

A unit whose subject is records that were never committed committed its own artefact, close and record.
That is the compliance it was asked for. It cannot commit this document for the same reason every parent
close before it could not: the write boundary puts the plugin tree with coder. So P31-105 is
**(b)-compliant on three of four documents** and joins the band with a pending parent close, which is
why the status line above says "not yet the norm" rather than claiming this unit closed the gap.

## Suite

NOT RUN, none owed, no green line. Docs-only: `git -C wt-p3001 diff --numstat a0e2d80..HEAD` empty,
porcelain 0, zero P31 files in the product tree. Every acceptance item above is a git or JSON read.

## Open items

1. **P31-106 (coder)** — commit `P31-105_CLOSE_PARENT.md` verbatim; commit P31-103's orphaned close
   (8875 B on disk, `git log --all -- P31-103_CLOSE.md` -> 0), which is the last record in the band with
   no tracked close; and re-run the census to state whether (b) is in force at three of four.
2. **The `:1617` product citation** — `relay_sec.go:588` cites "relay_ws.go:1610 then :1618" when the
   abort is at :1617. A product byte; needs a product-authorised unit. Unchanged for three units.
3. **P31-102 (orchestrator, rev 1074)** — the instrument, unarmed, four units of record defects behind
   it. Mine, and still not done.
4. F2 / measurement instrument — twenty-one units.
5. Policy with the requester after twenty-seven units: A3 cleartext identity-selection under agent-sec
   OFF; blind carry-under-`require`.
6. No push, either repo. P31-17 untouched.
