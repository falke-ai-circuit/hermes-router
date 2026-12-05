# P31-97 — UNIT RECORD CORRECTION (parent-authored, append-only)

**Issued:** 2026-12-05, after P31-97_CLOSE.md was written and the banner pushed.
**Reason:** three unit records written by this chain (`P31-95_UNIT.json`, `P31-96_UNIT.json`,
`P31-97_UNIT.json`) each claimed a product file they did not touch. The cause was in the
record-writing instrument, not in any unit's work.

## What the records claimed, and what the units did

All three read identically:

    files_touched  ["internal/server/relay_sec.go"]      lines +2/-0
    parent_sha     dbaaa2010f0e9c801fef7924689b5607082017d2

All three units changed **zero product bytes**. Each close declares `base: a0e2d80` — the same commit
as the head, because a docs-only unit's head *is* the previous product commit. Measured:

    $ git -C wt-p3001 diff --name-only a0e2d80..a0e2d80 | wc -l     -> 0

So the record said "this unit touched relay_sec.go, +2/−0" about units whose own closes say, in
P31-97's words, "no product byte at issue".

## The cause: `unit_record.py` diffed `head^..head`, not the close's base

    def mechanical(repo, head_full, branch=None):
        parent = git(repo, "rev-parse", f"{head_full}^")   # <-- always head^

`head^` is the previous *commit*, so for a docs-only unit it is the commit that last touched a product
file — P31-93's two comment lines. Every docs-only unit since inherited that diff as its own. The
`parent_sha` field recorded `dbaaa20` (P31-93's commit) while the closes declared `a0e2d80`.

This is the fourth variant of one class in this chain: **a derived field is only as true as the anchor
it is derived from**, and a plausible default (`head^`) silently substituted for the declared truth.

## Fix, and proof it discriminates in both directions

`mechanical()` now takes the close's parsed base as its anchor, falls back to `head^` only when a close
names no base, and records `base == head` as a genuinely empty diff instead of inheriting one. A
`BASE_RE` pair populates `base_sha_short` from the close.

Docs-only case (must be empty):

    P31-97 -> parent a0e2d80, files_touched [], +0/-0

Real-diff regression (must still charge the file):

    P31-93 -> parent dbaaa20, files_touched ["internal/server/relay_sec.go"], +2/-0

Both re-derived after the fix. A fix that only zeroed the field would have passed the first test and
broken the second; that is why both were run.

All three records were then re-derived and rewritten:

    P31-95  parent a0e2d80  files []  +0 -0
    P31-96  parent a0e2d80  files []  +0 -0
    P31-97  parent a0e2d80  files []  +0 -0

## One thing I got wrong while diagnosing, recorded so it is not inherited

I first reported that `author` was null in these records. It is not: the field lives at
`agents.author` by design (`agents{planner,author,reviewer}`) and is correctly populated —
`{"author": "coder=site-marker-repair", ...}`. There is no top-level `author` key and never was. My
check read the wrong path and called a correct field absent. That is the same error as reading a
script's ABSENT as a fact about someone else's file, and it is the fifth instance in this chain of the
instrument being the defect.

## What was not affected

The verdicts, the closes, the artefacts and the product tree. `wt-p3001` is still `a0e2d80`,
porcelain 0. The three units' work stands as their closes describe it; only the mechanical
`files_touched`/`lines_*`/`parent_sha` fields were wrong, and they are now measured from the base the
closes declare.
