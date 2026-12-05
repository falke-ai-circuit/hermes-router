# P31-99 — four record fixes, no product code (citation key replaced)

owner: coder=citation-key-repair
unit_cap: 45min
product head: a0e2d803e2a3665caeec44775e6e0fc456aff1a7 (wt-p3001, porcelain 0, base == head)
docs home: /opt/data/plugins/hermes_router (where the records ship)
commits: d187886, 5fa81dc, a1c63fc — HEAD a1c63fcc08db888c0f2b47c0a6e19eed41178079, porcelain 0
suite: NOT RUN — no executable byte differs. wt-p3001 is a0e2d80, porcelain 0, and
`git diff --numstat dbaaa20..a0e2d80` is still 2/0 comment lines; the product tree was
never opened for writing. A green line here would certify a tree this unit did not touch.

Every count below is read from the COMMITTED object (`git show a1c63fc:<path>`), not from
the working copy that produced it — which is the failure P31-98 charged P31-97 with.

---

## A1 — the two markers rewritten, every content anchor unique

    $ git show a1c63fc:P31-91_PROSE.md | grep -c '^\[SUPERSEDED RECEIPT\]'         -> 1
    $ git show a1c63fc:P31-91_PROSE.md | grep -c '^| 1 of 8, 2 of 8 PASS under load' -> 1
    $ git show a1c63fc:P31-91_PROSE.md | grep -c '^| 7 of 8, -count=8 quiet, cell alone' -> 1
    $ git show a1c63fc:P31-93_CORRECTIONS.md | grep -c 'BROKEN COMMAND — DO NOT RUN AS WRITTEN' -> 1
    $ git show a1c63fc:P31-93_CORRECTIONS.md | grep -c '^## CORRECTION'            -> 1
    $ git show a1c63fc:P31-93_CORRECTIONS.md | grep -c '^## A2 — CORRECTION 1'     -> 1
    $ git show a1c63fc:P31-93_CORRECTIONS.md | grep -c 'CORRECTED ROW'            -> 1
    $ git show a1c63fc:P31-93_CORRECTIONS.md | grep -c '^## RECEIPT ROOTS'         -> 1
    $ grep -c 'either: -count=1 quiet over its 37-cell set' \
        /opt/data/tmp/probe123/wt-p3001/internal/server/relay_sec.go               -> 1

Old numeric citations shown gone (same blobs, same line):

    $ git show a1c63fc:P31-91_PROSE.md | sed -n 1p | grep -c 'NOW :243'      -> 0
    $ git show a1c63fc:P31-91_PROSE.md | sed -n 1p | grep -c 'formerly :242'  -> 0
    $ git show a1c63fc:P31-93_CORRECTIONS.md | sed -n 142p | grep -c ':285'   -> 0
    $ git show a1c63fc:P31-93_CORRECTIONS.md | sed -n 142p | grep -c ':273 after this line' -> 0
    $ git show a1c63fc:P31-91_PROSE.md | sed -n 1p | grep -c '/opt/data/tmp'  -> 0

Both rewrites are 1 line -> 1 line, so nothing else in either file moved:

    $ wc -l P31-91_PROSE.md P31-93_CORRECTIONS.md   -> 418, 315   (unchanged from 3b09130)

What the :142 marker said and now says. Before, it repaired an address by citing two more
addresses (:273, :285) in the same file — a fresh instance of the defect. After, it names the
section by content (`^## CORRECTION`, unique) and demotes the address to a dated observation.
The head marker's `:242/:243` narrative is replaced by the row's content `^| 1 of 8, 2 of 8
PASS under load` (unique) plus one clause: "this marker sat at :1 and the row at :243 when the
line was written".

Reproduction of the rot this removes, re-run this turn against copies of the CURRENT files
(`/opt/data/tmp/probe123/p3199/rot_repro.py`, 2-line insert at :10 of the corrections file,
1-line insert at :20 of the prose file — the same shape as P31-97's own insert):

    --- OLD citations after one ordinary insertion ---
    marker claimed the section at :273  -> line 273 is now: '---'
    marker claimed the -nE form at :285  -> line 285 is now: 'correct. Read :142 as printing the -nE form …'
    heading actually moved to: 275:## CORRECTION — P31-95 — the grep qu…
    old head marker's :242/:243 pair -> line 242: '| 38 of 38 PASS, -count=1 quiet, focused set …'
                                        line 243: '| 7 of 8, -count=8 quiet, cell alone …'
    --- NEW content anchors, same mutated copies ---
    ^| 1 of 8, 2 of 8 PASS under load   244:| 1 of 8, 2 of 8 PASS under load | 8f60907 | M-D, 6 loops …
    ^[SUPERSEDED RECEIPT]               1:[SUPERSEDED RECEIPT] The `1 of 8, 2 of 8 PASS under load` row …
    ^## CORRECTION                      275:## CORRECTION — P31-95 — the grep quoted at :142 matches nothing
    ^## A2 — CORRECTION 1               51:## A2 — CORRECTION 1: THE FALSE RECEIPT, VERIFIED BY GREP

The old pair is destroyed by one insertion (both halves of the head marker point at the wrong
rows; :273 is a horizontal rule and the -nE command has moved to :287). The content anchors land
on the same two objects at their new addresses, which is the whole point: grep reports the
address, the address is not the citation.

## A2 — the committed records

    $ git show a1c63fc:P31-97_UNIT.json
      "repo": "/opt/data/tmp/probe123/wt-p3001",
      "head_sha_resolved": true,
      "files_touched": ["P31-91_PROSE.md", "P31-93_CORRECTIONS.md"],
      "lines_added": 11, "lines_removed": 4,
      "product_diff": {"lines_added": 0, "lines_removed": 0,
        "derivation": "git -C /opt/data/tmp/probe123/wt-p3001 diff --numstat a0e2d80…..a0e2d80…."},
      "docs_commit": {"repo": "/opt/data/plugins/hermes_router",
        "head_sha_resolved_in_this_repo": false,
        "derivation": "git -C /opt/data/plugins/hermes_router diff --numstat 3b09130^..3b09130
                       -- P31-91_PROSE.md P31-93_CORRECTIONS.md"}
      "claims.did_not_touch": 4 entries (carried verbatim from 3b09130)

    $ git show a1c63fc:P31-95_UNIT.json   -> files ['P31-91_PROSE.md','P31-93_CORRECTIONS.md'] 726/0, product 0/0
    $ git show a1c63fc:P31-96_UNIT.json   -> files ['P31-96_REGATE.md'] 311/0, product 0/0

    $ git ls-files | grep -c P31-97_UNIT_RECORD_CORRECTION   -> 1   (was 0)
    $ git ls-files | grep -cE 'P31-9[567]_UNIT.json'         -> 3   (was 1)
    $ git ls-files | grep -c P31_CITATION_INDEX              -> 1

    $ git cat-file -t a0e2d80          (in /opt/data/plugins/hermes_router)
      fatal: Not a valid object name a0e2d80
    $ git -C /opt/data/tmp/probe123/wt-p3001 cat-file -t a0e2d80   -> commit

The superseded object said `repo: /opt/data/plugins/hermes_router`, `head_sha_resolved: true`,
`8 / 3`. It is now `repo` = the repo that contains the head, `resolved` set from that repo, and
`11 / 4`. `P31-97_UNIT_RECORD_CORRECTION.md` is committed alongside, so the correction is
tracked rather than stated only under /tmp.

## A3 — the derivation, printed

    $ git diff --numstat 3b09130^ 3b09130 -- P31-91_PROSE.md P31-93_CORRECTIONS.md
    1	1	P31-91_PROSE.md
    10	3	P31-93_CORRECTIONS.md
    $ ... | awk '{a+=$1;r+=$2}END{print a"/"r}'
    11/4

8/3 remains underivable. The nearest anchors, both printed:

    $ git diff --numstat 3b09130^ 3b09130 | awk '{a+=$1;r+=$2}END{print a"/"r}'   -> 282/4  (all four files)
    $ git diff --shortstat 3b09130^ 3b09130 -- P31-91_PROSE.md P31-93_CORRECTIONS.md
     2 files changed, 11 insertions(+), 4 deletions(-)

So the field now reads 11/4 and the command that produces it is inside the record itself
(`docs_commit.derivation`), not only in this artefact.

## A4 — the head marker's inline receipts, and its char split

Committed line 1 at a1c63fc, quoted:

    THE RIGHT RECEIPTS, inline: p3188_logs/p3188_MD_head_load_c8.log = PASS=1 and
    p3188_logs/q_HEAD_MD_load_c8_rep2.log = PASS=2.

Backed by the logs, not by the claim:

    $ grep -c '^--- PASS' p3188_logs/p3188_MD_head_load_c8.log   -> 1
    $ grep -c '^--- PASS' p3188_logs/q_HEAD_MD_load_c8_rep2.log  -> 2
    $ grep -c '^--- PASS' p3190_logs/p3190_MD_load_c8_r1.log     -> 0
    $ grep -c '^--- PASS' p3190_logs/p3190_MD_load_c8_r2.log     -> 0

Char split, before (3b09130) and after (a1c63fc):

    before len 870   falsity ends 228 (26%)   pointer to 93 at 284 (32%)   shift notice from 364 (41%)
                     address-history tail 506 chars = 58%
    after  len 739   falsity ends 268 (36%)   TRUE receipts at 285 (38%)
                     p3188 at 324 (43%)   q_HEAD at 374 (50%)   content anchor at 100 (13%)
                     demote clause from 583   address-history tail 156 chars = 21%

The marker got 15% shorter, the true receipts are now inside it at 38-50%, and the
address history fell from 58% to 21% — of which 147 of the 156 chars are the single
demotion clause plus the index pointer, not a narrative of shifts.

## A5 — the citation index

    P31_CITATION_INDEX.md — 125 lines, committed at a1c63fc, sha256 631e1df5b9a5f619…
    identical to /opt/data/tmp/probe123/P31/P31_CITATION_INDEX.md (which is a symlink to it,
    so there is one object, not a copy that can drift — the wrong-home defect inverted).

Its demotion sentence, quoted (§SCOPE DECLARATION, line 11):

    "As of 2026-12-05 no line number in any P31-9x record is live: P31-91_PROSE.md,
     P31-93_CORRECTIONS.md, P31-95_CORRECTIONS.md, P31-96_REGATE.md, P31-97_MARKERS.md,
     P31-98_REGATE.md and every P31-9x_CLOSE.md are historical documents; their line
     addresses record where a thing was when the line was written, and this index is the
     only file whose claims are current."

Anchors in it, each resolving to exactly one line:

    $ git show a1c63fc:P31_CITATION_INDEX.md | grep -c '^### L1'   -> 1
    $ git show a1c63fc:P31_CITATION_INDEX.md | grep -c '^### L2'   -> 1
    (L3-L5 same form; every anchor's target file is printed in the file itself)

Both markers now point at it by anchor rather than carrying the claim:

    $ git show a1c63fc:P31-91_PROSE.md | sed -n 1p | grep -c 'P31_CITATION_INDEX.md `^### L1`'   -> 1
    $ git show a1c63fc:P31-93_CORRECTIONS.md | sed -n 142p | grep -c 'P31_CITATION_INDEX.md `^### L2`' -> 1

Shape check — this is one authority, not a second one beside live tables: the index does not
republish the row tables; it carries claim + receipt + anchor per claim and demotes the old
layer in writing. Append-only survives: nothing historical was edited.

A mechanical-verification note worth keeping, because it is the defect class in miniature: my
first anchor-proof script used `grep -cE`, in which `^| 1 of 8...` is ERE alternation and
matched all 418 lines while reporting "unique". The proof was rebuilt on BRE (`grep -c`), where
`|` is literal, and now returns 1 for every anchor. A check that cannot fail is not a check.

## A6 — the two-anchor problem: judgement (not implemented)

The instrument takes one `--repo`, and this chain's units have two anchors: the commit lives in
wt-p3001, the documents live in hermes_router. Both one-anchor runs, re-executed this turn:

    $ unit_record.py --unit P31-97 --repo /opt/data/plugins/hermes_router …
      "head_sha_resolved": false, "files_touched": [], "lines_added": null, "lines_removed": null
      note: commit sha not resolvable in repo — mechanical fields not derivable
    $ unit_record.py --unit P31-97 --repo /opt/data/tmp/probe123/wt-p3001 …
      "head_sha_resolved": true, "files_touched": [], "lines_added": 0, "lines_removed": 0

Neither describes the unit: it touched two documents and the correct count is 11/4. The first
run is honest but empty (it cannot see the head); the second is the "docs-only 0/0" falsehood
P31-98 already named. My judgement: **the instrument needs two anchors, not a different repo.**

The docs must not be committed where the head lives. `a0e2d80` is a commit in a *different
repository* (wt-p3001 is a worktree of /opt/data/workspace-operative/probe); you cannot commit
a document into a commit in another repo without either pushing the docs into the product tree
— polluting a Go repo with the programme record — or rewriting history. So the split is
structural, not incidental, and the fix belongs in the record:

    --repo <product> --docs-repo <docs> [--docs-base <sha> --docs-head <sha>]

with `repo/head_sha_resolved` taken from the product anchor, `files_touched/lines_*` taken from
the docs anchor, and both derivations written into the record. That is exactly the shape this
unit shipped BY HAND in each record — `repo`, `product_diff`, `docs_commit`, `measurement` — and
the fields are there so the next instrument change has something to target. Not implemented
here: it is the orchestrator's script, it is under another profile's tree
(`/opt/data/profiles/orchestrator`, already carrying an uncommitted P31-97-era diff from the
parent), and the brief says propose, do not implement.

Until the instrument grows the flag, the standing rule for a docs-only unit is: run it with
`--repo <product>`, then fill `files_touched/lines_*` from the docs range and quote both
derivations. That is a workaround, and it is written down as one.

---

## Scope, and what was not touched

Fixed: the two markers (1/1 each), the three unit records, the tracked correction, the index.
Not touched: product code (nothing needs it — two comment lines at dbaaa20..a0e2d80, unchanged
for six units), any historical gate or close record, P31-17, either policy question (blind
carry-under-`require`; A3 cleartext identity-selection under agent-sec OFF — unruled for
twenty-one units), the `:562` sentence (settled: it documents base-pin instability and stays).

Two defects in my own first pass, both caught before the turn ended and both the class this
unit grades, recorded rather than quietly fixed:

1. d187886's head marker pointed at `/opt/data/tmp/probe123/P31/P31-93_CORRECTIONS.md` — a copy,
   in the artefact directory, instead of the tracked sibling. That is precisely the wrong-home
   failure the brief opens with. Repointed at the tracked object in 5fa81dc.
2. Regeneration replaced P31-97's four author-stated `claims.did_not_touch` entries with `[]`,
   because no `--claim` was passed. Mechanical fields were the defect; the author's claims were
   not. Carried back verbatim from `3b09130` with a `provenance` field, in 5fa81dc.

Both were caught by reading the committed blob instead of the copy I had just written — which
is the only reason they were caught at all.

## Fix 4 scope — done, with one honest limit

The brief asked for one index file, a demotion sentence, anchors, and every marker thereafter
pointing at it. All four exist and are committed. What is NOT done, deliberately: the demotion
sentence lives in the index; the ~19 self-referential address tokens P31-98 counted across
P31-93_CORRECTIONS.md are demoted *in writing* rather than rewritten at each site. Rewriting
them would be a sixth address-repair unit with a larger diff and the same failure mode. One
consequence to state plainly: a reader who arrives at P31-93:60 or :68 still meets a stale
`at :242 … now :243` clause with no local pointer to the index. Adding a pointer at each of those
sites is a candidate follow-up, and it is a *subtractive* edit (delete the clause, cite `^### L1`)
rather than another patch — roughly 19 one-line edits, no new lines, no new file. I did not do
it here because the brief's acceptance set names the two markers, and because a 19-site sweep
without a gate on it is how this chain got to five units.

reviewed_by: NONE — authoring unit; the gate is a separate dispatch and no reviewer has read this artefact
verdict: AWAITING-GATE (self-declared placeholder: this line asserts the ABSENCE of a review, not the fact of one)
verdict_sha_of_head: a0e2d803e2a3665caeec44775e6e0fc456aff1a7
