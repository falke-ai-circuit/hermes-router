# P31-105 — RECORDS: commit the parent close, audit the /tmp records, state the convention's status

unit: P31-105 (coder=close-convention-enforcer)
owner: coder=close-convention-enforcer
docs home: /opt/data/plugins/hermes_router
product head: a0e2d803e2a3665caeec44775e6e0fc456aff1a7 (wt-p3001, porcelain 0, base == head)
graded at: 6655816 (docs head when the unit started)
suite: NOT RUN, none owed — no executable byte differs. The product tree is at a0e2d80 with porcelain 0
  and `git diff --numstat dbaaa20..a0e2d80` is `2 0 internal/server/relay_sec.go` — two comment lines that
  predate every unit in this chain. No Go byte was built, so no green line is produced or claimed.

This unit's subject is records that were never committed. Its own artefact, close and UNIT record are
committed in the same unit, in the commits named at §A5 — otherwise it is the counter-example it exists
to correct.

---

## A1 — the parent close, committed verbatim

TASK 1 asked for a byte-for-byte copy of the parent document to the docs path, with sha256 printed before
and after. Measured, not assumed:

    $ sha256sum /opt/data/tmp/probe123/P31/P31-104_CLOSE_PARENT.md
    99d1cc75dc1bbd5518e26f64a3ec402e4bf124940c862a93ac97ce872f19e786   (8070 B)
    $ git show HEAD:P31-104_CLOSE_PARENT.md | sha256sum
    99d1cc75dc1bbd5518e26f64a3ec402e4bf124940c862a93ac97ce872f19e786   (8070 B)
    $ git ls-files --error-unmatch P31-104_CLOSE_PARENT.md
    P31-104_CLOSE_PARENT.md
    A1=IDENTICAL

**One figure in the brief does not match disk.** The brief states the parent document is 8046 B. Every
command above says 8070 B, and `grep -rn 8046` over the tracked docs tree and over
/opt/data/tmp/probe123/P31/*.md returns nothing — the number appears in the dispatch and in no document.
The file was not edited to suit the brief: the copy is whatever /tmp held, and 8070 is what it held at
16:53 and at commit time. 8070 is the figure this unit certifies.

The document carries `verdict_sha_of_head a0e2d80` and its close_gate PASS. Nothing in it was edited,
reformatted, retitled or appended to; the only operation applied to it was `cp`.

## A2 — the three records whose close_artefact pointed at /tmp

Measured before and after, same instrument, from the commit this unit started at:

    === BEFORE (6655816) ===
    P31-99_UNIT.json     /opt/data/tmp/probe123/P31/P31-99_CLOSE.md
    P31-101_UNIT.json    /opt/data/tmp/probe123/P31/P31-101_CLOSE.md
    P31-104_UNIT.json    /opt/data/tmp/probe123/P31/P31-104_CLOSE.md

    === AFTER (HEAD) ===
    P31-99_UNIT.json     P31-99_CLOSE.md              RESOLVES 7409 B
    P31-101_UNIT.json    P31-101_CLOSE_PARENT.md      RESOLVES 10269 B
    P31-104_UNIT.json    P31-104_CLOSE.md             RESOLVES 4422 B

Each repoint is proved to be the SAME OBJECT rather than a lookalike, by comparing the tracked blob
against the /tmp path the record used to name:

    P31-99_CLOSE.md          blob=68dcba605edc51a574b25c00c098651db320781f7f13ab160f4abc25e9575130
                             tmp =68dcba605edc51a574b25c00c098651db320781f7f13ab160f4abc25e9575130
    P31-101_CLOSE_PARENT.md  blob=72e126196a5f2f455ba3875bd04afeaf49e342779d422f09d7c8827a0d61fed3
                             tmp =72e126196a5f2f455ba3875bd04afeaf49e342779d422f09d7c8827a0d61fed3
    P31-104_CLOSE.md         blob=0edacd88ea1bfa33d0b784e6a6cbdc5d97d5287ce07d0ad9d2b44ab76b84d6b9
                             tmp =0edacd88ea1bfa33d0b784e6a6cbdc5d97d5287ce07d0ad9d2b44ab76b84d6b9

The /tmp path is kept in a second field rather than deleted — `close_artefact_working_copy` beside each
repointed `close_artefact`, plus `close_artefact_resolution` stating what was resolved and against which
sha. Provenance is preserved; the field a consumer reads now opens.

**P31-99's case, stated as the brief states it and as disk shows it.** The brief calls P31-99's tracked
close "the same document (7409 B, md5 d9dd4cbb)". Confirmed exactly:

    $ git show HEAD:P31-99_CLOSE.md | md5sum          -> d9dd4cbb335da2a32a0da162ecc203da
    $ md5sum /opt/data/tmp/probe123/P31/P31-99_CLOSE.md -> d9dd4cbb335da2a32a0da162ecc203da
    both 7409 B

So the record named a /tmp path to a document the repo already held, byte for byte. That is the
compliance failure the rule was written for: the close was tracked, and the pointer still sent the reader
outside the repo.

### P31-101 — why the target is the PARENT path, and the collision that causes it

This is the finding that does not fit the brief's framing, and it is why the repoint is not a one-line
substitution. P31-101 has TWO close documents in the working set and TWO at tracked paths:

    /opt/data/tmp/probe123/P31/P31-101_CLOSE.md          10269 B  -> tracked as P31-101_CLOSE_PARENT.md
    (no separate tmp parent file)
    tracked P31-101_CLOSE.md                               3155 B  -> the unit's own close

`diff -q` between tracked `P31-101_CLOSE_PARENT.md` and the /tmp `P31-101_CLOSE.md` prints IDENTICAL. The
working copy IS the parent-authored document — its first tracked line was formerly
"# P31-101 — close record (parent-authored): the index is completed…". The record's `close_artefact`
named the /tmp path of the parent document, so the honest repoint is `P31-101_CLOSE_PARENT.md`, not
`P31-101_CLOSE.md`: repointing at the bare name would have attached this record to a 3155-byte document
that is a different object. This is exactly the naming collision convention (b) was chosen to remove —
the working filename of the parent's document was `P31-1NN_CLOSE.md` before the convention gave it its
own name. Under (b) the collision is resolved; under the record, the old path still encoded it.

### P31-100 — reported, then measured, then committed, because the evidence changed

The brief anticipated two outcomes: reconstruct the record from /tmp, or report it absent. Both premises
are reproduced exactly as stated:

    $ git log --all --diff-filter=A --oneline -- P31-100_UNIT.json | wc -l   -> 0
    $ git ls-files | grep -c P31-100_UNIT                                  -> 0
    $ git log --all --oneline -- P31-100_CLOSE.md P31-100_UNIT.json | wc -l  -> 0

But "absent from every commit" is not "absent from disk", and the difference is the whole point of this
unit. Measured:

    $ ls -la /opt/data/tmp/probe123/P31/P31-100_UNIT.json   -> 1204 B, mtime Dec 5 15:00
    sha256 d213b7b570c07a4a1850053760482c32d19269133fbe71df987dc187a0b2d743, valid JSON
    close   P31-100_CLOSE.md  7755 B  sha256 540b2f1dd816c5116955dae5fec318bc2bd017b56b75d6a82c3bb51410d8d383

Two things make this a reconstruction from bytes rather than a guess:

1. **The 7755 B figure is independently corroborated inside a tracked document.** `P31-104_CLOSE.md:57`
   — written by the previous unit, before this unit ran — reads "P31-100's parent-authored close
   (7755 B) tracked nowhere; path reserved under (b)." The disk object is 7755 B.
2. **The artefact the close cites is tracked and its bytes match.** P31-100_CLOSE.md:7-8 cites
   P31-100_REGATE.md at sha256 850855ebe25710801e2fb716e7e4121e07b9205530c0d21c819c10fd8ca8d9a4;
   `git show HEAD:P31-100_REGATE.md | sha256sum` prints the same, and its tracked `.sha256` sidecar
   agrees.

So both objects were copied byte for byte to `P31-100_CLOSE_PARENT.md` (parent-authored on its own title
line) and `P31-100_UNIT.json`, sha256 preserved, 0 bytes inferred. Nothing was invented: had the disk
record been missing, incomplete, or contradicting those two corroborations, this section would read
"absent" and stop. It did not.

**Residual, stated rather than smoothed:** the record was written at 15:00 against docs head d710051 and
declares `close_artefact` correctly now, but its `branch` field reads `p30-01/topology-identity` and its
`repo` field is the product tree — both are what the author wrote, and neither is rewritten here. The
only edits are the pointer fields named above.

## A3 — the convention's status after this unit

Reproducible in one command at any revision — `python3 /opt/data/tmp/probe123/P31/_p31105_a3_census.py <rev>`
— which counts distinct P31-1NN units at tracked paths rather than raw `git ls-files | grep _CLOSE` hits,
because the raw grep also matches `reviews/` documents belonging to other programmes. This unit's own
documents land in the range, so both ends are printed: the state it inherited, and the state it leaves.

    $ python3 _p31105_a3_census.py 6655816          # the state inherited
    tracked files at the (b) paths: 5  (2 close, 1 parent, 2 record)
    units with a tracked close:            2  P31-101 P31-104
    units with a tracked parent close:     1  P31-101
    units with both (fully (b)-compliant): 1  P31-101
    units with a tracked UNIT record:      2  P31-101 P31-104
      of those, close_artefact resolves:   0
    raw _CLOSE path matches: 9  (of which P31: 4)
      never committed: P31-104_CLOSE_PARENT.md  8070 B

    $ python3 _p31105_a3_census.py HEAD             # the state this unit leaves
    tracked files at the (b) paths: 10  (3 close, 3 parent, 4 record)
    units with a tracked close:            3  P31-101 P31-104 P31-105
    units with a tracked parent close:     3  P31-100 P31-101 P31-104
    units with both (fully (b)-compliant): 2  P31-101 P31-104
    units with a tracked UNIT record:      4  P31-100 P31-101 P31-104 P31-105
      of those, close_artefact resolves:   4  P31-100 P31-101 P31-104 P31-105
    raw _CLOSE path matches: 12  (of which P31: 7)
      never committed: P31-100_CLOSE.md  7755 B

**Status: (b) is NOT YET IN FORCE.** Stated at P31-104, first enforced at P31-105; two of the six units in
the band that declared it are fully compliant (P31-101, P31-104), and the count of records whose
`close_artefact` resolves went from 0 of 2 to 4 of 4 — the pointer defect is cleared, the convention is
not yet the norm.

The gap, with its cause for each unit rather than a count alone:

| unit | own close | parent close | record | why the gap |
|---|---|---|---|---|
| P31-100 | none exists | tracked (this unit) | tracked (this unit) | close is parent-authored — there is no unit-authored close, so this is the correct (b) shape, not a gap |
| P31-101 | tracked 3155 B | tracked 10269 B | tracked, resolves | fully compliant — the reference instance |
| P31-102 | absent | absent | absent | parent-owned instrument; no documents in this tree |
| P31-103 | not tracked | not tracked | not tracked | 8875 B close exists on disk only (`P31-103_CLOSE.md`), never committed |
| P31-104 | tracked 4422 B | tracked 8070 B | tracked, resolves | fully compliant — this unit closed its blocker |
| P31-105 | tracked (this unit) | n/a — author is the child | tracked, resolves | ships in the commits below |

**And the census is worse than the three records the brief named.** Four tracked UNIT records still carry
a /tmp `close_artefact` after the three named ones are repaired, and three of them cannot be fixed by
repointing because no tracked sibling exists (the fourth is P23-04, another programme, out of scope):

    P31-95_UNIT.json  -> /opt/data/tmp/probe123/P31/P31-95_CLOSE.md   close tracked? NO (0 commits)
    P31-96_UNIT.json  -> /opt/data/tmp/probe123/P31/P31-96_CLOSE.md   close tracked? NO (0 commits)
    P31-97_UNIT.json  -> /opt/data/tmp/probe123/P31/P31-97_CLOSE.md   close tracked? NO (0 commits)
    P31-55_UNIT.json  -> P31-55_SUBSTRATE_LOSS.md                     record itself untracked
    P31-77..P31-94, P31-98 -> closes on disk only, no records in any commit

Those closes (P31-77 through P31-94 at 5545-9147 B, plus P31-98 at 7351 B — nineteen files, each
`git ls-files` count 0) are visible on disk and in no commit. Fixing them means committing the closes,
which is a record-husbanding unit, not this one: this unit's brief fixes pointers, and a pointer to a
document that exists nowhere in the repo is not a pointer defect but a missing artefact. Reported, not
silently widened into.

## A4 — the seventh finding: the census's own zeros read ambiguously, and now say so

The parent checked P31-104's A2 census with `grep ANCHOR | grep '\-> *0'` and got 2, which reads as "the
false sentence survives". The ambiguity is real and I reproduced both halves of it before touching
anything:

    $ grep ANCHOR P31-104_RECORDS.md | grep -c '\-> *0'      -> 2
    $ grep ANCHOR P31_CITATION_INDEX.md | grep -c '\-> *0'   -> 2
    both hits, verbatim:
      $ ... grep '^ANCHOR' | awk -F'\t' '$4==0'  | wc -l     -> 0
      $ ... grep '^ANCHOR' | awk -F'\t' '$4=="-"' | wc -l    -> 0

Both are the census RECEIPTS: commands whose text contains ANCHOR and whose printed RESULT is 0. Neither
is an anchor row printing 0. A loose grep cannot tell the two apart, so the parent's misread is
reproducible from the file — which is the bar the brief set for adding the clause.

One clause added to the index census (`P31_CITATION_INDEX.md`, +10 lines, 38049 -> 38954 B), stating that
the loose grep returns 2, that both hits are the census receipts themselves, and quoting the per-revision
`ANCHOR`-line counts so the next reader can tell prose growth from row growth:

    $ bash /opt/data/tmp/probe123/P31/_p31105_revs.sh
    == e6aa4f8   ANCHOR_lines=44  anchor_rows=41  loose_arrow0=0
    == HEAD      ANCHOR_lines=50  anchor_rows=41  loose_arrow0=2
    == worktree  ANCHOR_lines=52  anchor_rows=41  loose_arrow0=2

**Correction to my own first draft of that clause.** It first read "grep -c ANCHOR returns 45". Measured,
the committed file returns 52 (44 at e6aa4f8, 50 at HEAD before this clause, 52 after — the clause names
the word twice). The wrong number was replaced before commit, from the measurement, not from arithmetic.
It is recorded here because a census clause containing a miscount would be the eighth instance of the
defect class rather than its correction.

Anchors re-verified after the edit — the clause is prose and must not have moved a row:

    $ python3 /opt/data/tmp/probe123/P31/_p31101_anchor_check.py P31_CITATION_INDEX.md
    rows=41 failing=0
    committed HEAD census: rows=41, rows printing 0 = 0, loose grep = 2

The two zero-printing lines remain, deliberately: they are the receipts, and deleting them to make the
loose grep return 0 would destroy the evidence the census exists to carry.

## A5 — this unit's own records, committed in this unit

Three commits, each mentioning the unit, docs repo only:

    3c91afd  P31-105: commit the parent close verbatim; repoint close_artefact at docs paths; census clause
    7456545  P31-105: P31-100's close and UNIT record, absent from every commit, committed verbatim
    0adf0e8  P31-105: the unit's own artefact, close and UNIT record

    $ git diff --numstat 6655816..0adf0e8
    126  0  P31-100_CLOSE_PARENT.md
     37  0  P31-100_UNIT.json
      3  1  P31-101_UNIT.json
    131  0  P31-104_CLOSE_PARENT.md
      3  1  P31-104_UNIT.json
     95  0  P31-105_CLOSE.md
    283  0  P31-105_RECORDS.md
    104  0  P31-105_UNIT.json
      3  1  P31-99_UNIT.json
     10  0  P31_CITATION_INDEX.md
    totals: 795 added, 3 removed

The three `3 1` rows are the three pointer corrections (one line replaced by three: repointed path,
working-copy field, resolution field). P31-104_UNIT.json is a fourth record repointed beyond the three the
brief names — its /tmp path already resolved, so this is uniformity, not repair, and it is disclosed here
rather than passed off as one of the three. The 283/0 row is this artefact, which grew while its own
figures were being corrected against measurement; the correction log is in its close, not hidden by
rewriting the range.

    $ cd /opt/data/tmp/probe123/wt-p3001 && git rev-parse --short HEAD && git status --porcelain | wc -l
    a0e2d80
    0

No historical close or gate document was edited: `git diff --stat 6655816..HEAD -- P31-99_CLOSE.md
P31-101_CLOSE.md P31-101_CLOSE_PARENT.md P31-104_CLOSE.md` is empty.

## Not done, by the brief's edges

- No product code. The `:1617` citation at `relay_sec.go:588` is a separate product-authorised unit.
- No gate record edited in place: P31-99_CLOSE.md, P31-100's close, P31-101's two closes, P31-104's two
  closes and every REGATE are unmodified.
- No suite run and none owed: no executable byte differs (`dbaaa20..a0e2d80` is two comment lines).
- Neither policy question decided: blind carry-under-`require`; A3 cleartext identity-selection under
  agent-sec OFF. Twenty-six units, still unruled.
- `unit_record.py` (P31-102, parent-owned) not widened into. No push. P31-17 untouched.

## Open items

1. **P31-95/96/97's UNIT records still name /tmp closes that are tracked nowhere** (0 commits each). A
   repoint would point at a path that does not exist; these need their closes committed first.
2. **Nineteen closes on disk in no commit:** P31-77 through P31-94, and P31-98. Record-husbanding unit.
3. **P31-103_CLOSE.md, 8875 B, on disk only** — same class, one unit out from this one's band.
4. **P31-102 has no documents at all** (parent-owned instrument).
5. **The `:1617` product citation** — `relay_sec.go:588` says "relay_ws.go:1610 then :1618" when the
   abort is at :1617. Product-authorised unit, not attempted here.
6. Policy with the requester after twenty-six units: A3 cleartext identity-selection under agent-sec OFF;
   blind carry-under-`require`.
7. No push, either repo. P31-17 untouched.

---

reviewed_by: null (awaiting the next gate)
verdict: NEEDS-REVIEW
verdict_sha_of_head: a0e2d803e2a3665caeec44775e6e0fc456aff1a7
