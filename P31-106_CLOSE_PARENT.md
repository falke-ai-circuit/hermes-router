# P31-106 — parent close record: both orphaned closes land, and the convention's lag turns out to be structural

**Commit:** a0e2d803e2a3665caeec44775e6e0fc456aff1a7
base: a0e2d80 (docs-only; product base == head, porcelain 0, zero P31 files in that tree)
repo: /opt/data/tmp/probe123/wt-p3001 (HEAD a0e2d80, porcelain 0)
docs head at close: 4c899e4 in /opt/data/plugins/hermes_router (porcelain 0)
artefact: P31-106_RECORDS.md — 16507 B, 261 lines,
sha256 d911f020f896daea071a71652c2fd6b5d2d2bb6e04c47d3bc3a1d18ba851050f
author: coder=close-census-finaliser
reviewed_by: none-yet
verdict: NEEDS-REVIEW
verdict_sha_of_head: a0e2d803e2a3665caeec44775e6e0fc456aff1a7

## Binding — per-commit table first, because the last three units all moved their artefact

    artefact stable 3× over 24 s      16507 B
    d8281e3      0 B  (predates the artefact)
    695b79d      0 B
    0adf0e8      0 B
    3ed39d7  14802 B  cf11fb24cb0bc657
    a4a2c9a  16507 B  d911f020f896daea
    4c899e4  16507 B  d911f020f896daea   <- HEAD, == the /tmp copy (identical YES)
    child idle 665.0 s · verdict NEEDS-REVIEW, reviewed_by null · 0 placeholders

`14802 B / cf11fb24` is the artefact **before the child corrected its own census figure** — commit
`a4a2c9a`, subject "the census figure printed at the closing head rather than promised; self-correction
disclosed". Third consecutive unit whose author revised itself in a later commit. The per-commit loop is
the only reason I can say I graded the final blob.

## A1 — the parent close, committed verbatim. VERIFIED.

    /tmp    P31-105_CLOSE_PARENT.md  7678 B  sha256 84cb4ddcbba561677d2d926e9ac95f4c
    tracked                          7678 B  sha256 84cb4ddcbba561677d2d926e9ac95f4c

Byte-identical. Committed at `d8281e3` together with A2, 137 lines added across both documents and
nothing else touched.

## A2 — P31-103's orphaned close. VERIFIED, and it was complete as written.

    tracked P31-103_CLOSE.md  8875 B  md5 6ebc326d05a97d0eb6fc75488dde422a
    /tmp                      8875 B  md5 6ebc326d05a97d0eb6fc75488dde422a
    placeholders / PENDING    0

`git log --all -- P31-103_CLOSE.md` was empty at the previous head; the document now exists in the repo
with the verdict block filled and no unfilled field. So the brief's escape clause — commit as-is and
record the defect if incomplete — was not needed. Worth stating which branch was taken, because a unit
that reports "committed" without saying that is indistinguishable from one that patched it to look
complete, and patching a historical close to satisfy a census is precisely the falsification class.

## A3 — the census at the closing head. VERIFIED, and cross-checked at both revisions.

    $ python3 _p31105_a3_census.py HEAD
      tracked files at the (b) paths:      14  (5 close, 4 parent, 5 record)
      units with both (fully compliant):    3  P31-101 P31-104 P31-105
      of those, close_artefact resolves:    5  (all five records)
      units in the P31-100+ band:           6

    $ python3 _p31105_a3_census.py d8281e3     # the claim the index makes
      units with both (fully compliant):    3 of 5

The index's sentence claims "3 of 5 at `d8281e3`" and the census prints exactly that at that revision.
The claim is checkable in one command, which is the standard this chain has been trying to reach: a
status a later reader can re-derive instead of trusting.

## A4 — the convention's end state. VERIFIED, and it does not say "in force".

Line 535 of the shipped index: **(b) is NOT in force — 3 fully compliant units of the band**, with the
count at both revisions and each short unit named for its own reason. Two details I checked rather than
accepted:

- **P31-102 is the exception the count cannot show.** The census enumerates units from tracked files, so
  a unit with no document in the tree prints no row — it is invisible to the very instrument that would
  report it. The index says that explicitly. An absence that a census structurally cannot see is a
  different claim from an absence it measured at zero, and conflating them is how "0 failures" becomes
  "everything is fine".
- **The standing contradiction is dated, not silent.** An older paragraph in the same index says in the
  present tense that P31-99's `close_artefact` points at `/tmp` and P31-100's close is tracked nowhere.
  Both are now false. It is retained under an explicit frame — "the record of what stood then rather
  than edited to read as though it always said otherwise" — which is the append-only idiom done
  correctly. A reader who stops at that paragraph is misled; a reader who reads the frame above it is
  not. That is the cheapest honest handling available without editing another unit's measurement.

## A5 — this unit's own records. VERIFIED.

    P31-106_RECORDS.md  16507 B tracked
    P31-106_CLOSE.md     5095 B tracked  (child's own)
    P31-106_UNIT.json    6284 B tracked

## The post-close appendix, and the suite I would otherwise have had no line for

Commit `4c899e4` adds `P31-105_SUITE_VERIFICATION.md` (96 lines) with the subject "suite run and
attribution recorded; the NOT-RUN label corrected; aborted A/B withdrawn". I read it in full because a
child running a 15-minute suite inside a docs chain is either diligence or a discipline breach, and the
answer is the former. It does **not** edit P31-105's certified artefact — the blob I closed on is
identical at HEAD (`8cdec13c8eb4`, 17525 B) — it ships the evidence as a separate file and says why.

    $ python3 -m pytest -q
    129 failed, 3901 passed, 4 skipped, 4 deselected, 1 xfailed, 2 warnings, 3 errors in 939.69s

That is the tree's pre-existing state, not this chain's result, and the appendix makes the argument by
measurement rather than assertion: 0 `.py` files in the unit diff, 0 of 70 failing test files reference
any changed path, 150 failing node ids against a 61-row `pre_existing_reds.txt`. It also states plainly
that `scripts/baseline_check.py` gates on failure-set equality against a stale pin and would report drift
on this tree regardless — a pre-existing repo condition, recorded and not fixed, correctly, because
re-pinning a fleet baseline is not a docs unit's call.

**The part that earns trust: it withdrew its own green.** An earlier A/B of its own reported "IDENTICAL
failure sets" from a run with 802 errors and zero collected tests — identical empty sets — and it wrote
that down as a false green rather than leaving it standing, then abandoned the comparison as invalid
when the base worktree would not collect. A child that retracts its own favourable result unprompted is
the behaviour six units of close records have been asking for.

## One number I got wrong, and it was mine, not the child's

The appendix says `tests/baseline_failures.txt` has 47 rows. My first measure returned **56** and I went
to check it as a suspected defect. 47 is correct: the file has nine blank lines and `grep -vc '^#'`
counts them.

    grep -v '^#' tests/baseline_failures.txt | grep -vc '^[[:space:]]*$'   -> 47

Fifth instance in this chain of a loose count producing a confident wrong number about the right object,
and the third time it was my measurement rather than a child's. The instrument lesson has not fully
taken: I still reach for the shortest grep and then read its output as an answer.

## The finding this unit produced that was not asked for

**Convention (b) has a structural one-unit lag, and no unit can close it.** Every unit in this band
commits its predecessor's parent close, because the parent authors a close it cannot commit across the
write boundary. So the last parent close is always uncommitted, and this unit's own
`P31-106_CLOSE_PARENT.md` is now the outstanding document — exactly as P31-105's was before it, and
P31-104's before that. Chasing it with one more unit produces the same lag with a different name.

This is not a defect of any unit. It is a property of the rule as stated, and it belongs in the rule:

- **Option (i), recommended:** accept the lag and state it in the convention — "each unit commits its
  predecessor's parent close; the final parent close in a band is committed by the next unit or by a
  standing sweep, and an uncommitted last parent close is the convention working, not failing."
- **Option (ii):** let the parent write into the plugin tree for this one document class — rejected; the
  boundary is the boundary, and it is what has kept this chain's records out of the hands of their own
  auditors.
- **Option (iii):** a standing coder sweep on a schedule — more machinery than a lag needs.

I am booking (i) as P31-107 rather than starting a chain of one-document units. If (i) is adopted, the
census's "not in force" language should distinguish permanent named exceptions (P31-102) from the
by-design lag, because a status that can never read "in force" is one nobody will check.

## Suite

Run at `4c899e4` by the child in the appendix above and **red for pre-existing repo-wide reasons**: 129
failed / 3901 passed, 0 `.py` bytes in this unit's diff, 0 failing test files referencing any changed
path. I did not re-run it; I verified the cheap claims that carry the attribution (0 changed `.py` files,
150 lastfailed ids, 61-row reds list, 47-row baseline) and read the withdrawal of its own false green.
No green line is claimed, because there is none.

## Open items

1. **P31-107 (coder, booked this turn)** — commit `P31-106_CLOSE_PARENT.md` verbatim and
   `P31-103_UNIT.json` (1323 B, disk only), then adopt the lag as convention (i) in the index with the
   P31-102 exception separated from the by-design lag, and re-run the census. This is the last
   one-document unit; if the lag is adopted, no further unit of this shape is needed.
2. **The `:1617` product citation** — `relay_sec.go:588` cites "relay_ws.go:1610 then :1618" when the
   abort is at :1617. A product byte; needs a product-authorised unit. Unchanged for four units.
3. **P31-102 (orchestrator, rev 1074)** — the instrument, unarmed, five units of record defects behind
   it. Mine, and still not done.
4. **`scripts/baseline_check.py`'s stale pin** — 47 pinned rows against 150 current failing node ids.
   Recorded by the appendix, not fixed; a fleet baseline re-pin is not a docs unit's call.
5. F2 / measurement instrument — twenty-two units.
6. Policy with the requester after twenty-eight units: A3 cleartext identity-selection under agent-sec
   OFF; blind carry-under-`require`.
7. No push, either repo. P31-17 untouched.
