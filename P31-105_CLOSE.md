# P31-105 — CLOSE

unit: P31-105 (coder=close-convention-enforcer)
docs home: /opt/data/plugins/hermes_router
graded at: 6655816 (docs head when the unit started)
product head: a0e2d803e2a3665caeec44775e6e0fc456aff1a7 (wt-p3001, porcelain 0, base == head)
subject: commit the parent close verbatim, correct the records whose close_artefact pointed at /tmp,
  state whether convention (b) is now in force. No product code.
artefact: P31-105_RECORDS.md (this repo) / /opt/data/tmp/probe123/P31/P31-105_RECORDS.md (working copy)
suite: NOT RUN, none owed — docs-only, no executable byte differs

## Delivered

1. **P31-104_CLOSE_PARENT.md committed verbatim.** 8070 B, sha256
   99d1cc75dc1bbd5518e26f64a3ec402e4bf124940c862a93ac97ce872f19e786 at both the /tmp source and
   `HEAD:P31-104_CLOSE_PARENT.md`. Not edited, reformatted or retitled: the document carries
   verdict_sha_of_head a0e2d80 and a close_gate PASS, and an edit would invalidate the gate it records.
   The brief's "8046 B" matches no document (`grep -rn 8046` over the docs tree and the /tmp artefact set
   returns nothing); disk says 8070 B at every checkpoint, and 8070 is what is certified.
2. **Three records repointed, /tmp kept as provenance.** P31-99, P31-101 and P31-104 now name docs paths
   that resolve (`git cat-file -e HEAD:<path>`), each proved to be the same object by sha256 against the
   /tmp path it used to name; the working path survives in `close_artefact_working_copy` plus a
   `close_artefact_resolution` note. No historical close document was rewritten.
3. **P31-101's repoint target is the PARENT path, not the bare one.** Its /tmp `P31-101_CLOSE.md`
   (10269 B) is byte-identical to tracked `P31-101_CLOSE_PARENT.md`; tracked `P31-101_CLOSE.md` is a
   different, 3155 B document. Repointing at the bare name would have attached the record to the wrong
   object — the (b) naming collision, visible inside a record.
4. **P31-100 committed, not reported absent.** `git log --all --diff-filter=A -- P31-100_UNIT.json` is 0
   and `git ls-files | grep -c P31-100_UNIT` is 0, exactly as the brief states — but the record was NOT
   absent from disk: 1204 B, valid JSON, sha256 d213b7b5..., with its close (7755 B) named parent-authored
   on its own title line. Committed both verbatim at the (b) parent path. Reconstruction is corroborated
   twice from tracked bytes: P31-104_CLOSE.md:57 independently states the 7755 B figure, and the artefact
   the close cites (P31-100_REGATE.md, sha256 850855eb...) is tracked with matching bytes. Zero bytes
   inferred.
5. **Convention (b): stated at P31-104, first enforced at P31-105 — NOT YET IN FORCE.** Census at both
   revisions: at the commit inherited, 1 of 2 units fully (b)-compliant and 0 of 2 records resolving; at
   the commit this unit leaves, 2 of 4 units in the band fully compliant and 4 of 4 records resolving. The
   gap is named per unit and per cause, not counted.
6. **The census's zeros now read unambiguously.** The parent's loose `grep ANCHOR | grep '\-> *0'`
   returning 2 is reproducible from the file — both hits are the census receipts, not rows printing 0.
   One clause added to the index saying so, with per-revision `ANCHOR`-line counts (44 at e6aa4f8, 50 at
   HEAD, 52 after the clause). Anchors re-verified after the edit: rows=41 failing=0.
7. **This unit's own records committed in this unit**, in the two commits below — the unit's subject is
   records that were never committed, so a unit that left itself untracked would be the counter-example.

## Commits

    3c91afd  commit the parent close verbatim; repoint close_artefact at docs paths; census clause
    7456545  P31-100's close and UNIT record, absent from every commit, committed verbatim

    $ git diff --numstat 6655816..HEAD
    126  0  P31-100_CLOSE_PARENT.md
     37  0  P31-100_UNIT.json
      3  1  P31-101_UNIT.json
    131  0  P31-104_CLOSE_PARENT.md
      3  1  P31-104_UNIT.json
      3  1  P31-99_UNIT.json
     10  0  P31_CITATION_INDEX.md
    totals: 313 added, 3 removed

## Self-correction, recorded

Four figures in my own drafts were wrong and every one was replaced from measurement, not arithmetic:

1. The index's `grep -c ANCHOR` was written as 45; measured 52 (44 at e6aa4f8, 50 at HEAD before the
   clause, 52 after).
2. The raw `_CLOSE` match count was written as "9 matches, of which 4 are P31 closes" as if it were a
   single fact; it is revision-dependent — 9/4 at 6655816, 11/6 at 7456545, 12/7 at the commit that ships
   this unit, because this unit's own three documents land inside the range.
3. The A3 census was first printed at one revision only (3 close, 3 parent, 3 record); re-measured it is
   5 files / 2 close / 1 parent / 2 record / 0 resolving at 6655816 and 10 files / 3 / 3 / 4 / 4 resolving
   at HEAD. Both ends are now printed, because a census that moves with the unit that took it is a census
   a reader cannot reproduce.
4. The A5 numstat and commit list said two commits, 313/3; with this unit's own documents committed it is
   three commits, 795/3.

All four are corrected in the committed artefact. They are stated here rather than silently applied
because a miscount inside a census clause is the defect class this whole chain exists to correct, and the
one thing this unit must not do is ship one of its own.

## Not done, by the brief's edges

No product code (the `:1617` citation at relay_sec.go:588 is a separate product-authorised unit); no
historical gate record edited in place; no suite run and none owed (no executable byte differs —
`dbaaa20..a0e2d80` is two comment lines); neither policy question decided (blind carry-under-`require`;
A3 cleartext identity-selection under agent-sec OFF); `unit_record.py` (P31-102, parent-owned) not
widened into; no push; P31-17 untouched.

## Open item

**Nineteen closes and three UNIT records remain uncommitted or unresolvable**, reported not repaired
because a repoint cannot fix a pointer whose target exists in no commit:

    P31-95/96/97_UNIT.json  -> /tmp closes, 0 commits each — need the closes committed first
    P31-77..P31-94, P31-98  -> nineteen closes on disk, `git ls-files` count 0
    P31-103_CLOSE.md        -> 8875 B on disk only
    P31-102                 -> no documents at all (parent-owned instrument)

That is a record-husbanding unit, not this one. Under (b) the honest status line after this unit is:
**two compliant instances, one of which paid the convention's blocker; the rest of the band is a gap
with a named cause per unit.**

---

reviewed_by: null (awaiting the next gate)
verdict: NEEDS-REVIEW
verdict_sha_of_head: a0e2d803e2a3665caeec44775e6e0fc456aff1a7
