# P31-104 — parent close record: the six items verify, and the convention now has to survive its own unit

**Commit:** a0e2d803e2a3665caeec44775e6e0fc456aff1a7
base: a0e2d80 (docs-only; product base == head, porcelain 0)
repo: /opt/data/tmp/probe123/wt-p3001 (HEAD a0e2d80, porcelain 0)
docs head at close: 6655816 in /opt/data/plugins/hermes_router (porcelain 0)
artefact: P31-104_RECORDS.md — 20269 B, 338 lines,
sha256 b0c32f52820183e7a286313cef485370ae0f3806d37c50c2cd44fb1de1836c42
author: coder=index-receipt-repair
reviewed_by: none-yet
verdict: NEEDS-REVIEW
verdict_sha_of_head: a0e2d803e2a3665caeec44775e6e0fc456aff1a7


## Binding — checked before I read anything, because that is what I got wrong last unit

    artefact stable 3× over 28 s        20269 B, mtime 16:46:00
    tracked 6655816:P31-104_RECORDS.md  20269 B  sha b0c32f52820183e7   -> identical: YES
    3ecf16f and 6655816 both carry    20269 B  sha b0c32f52820183e7   (commit 2 changed only the record)
    child idle before binding           167.6 s
    verdict block                       reviewed_by: null (awaiting the next gate) / NEEDS-REVIEW
    placeholders or PENDING             0

The child committed twice; the artefact blob is identical in both, so the shipped sha and the one I
graded are the same object. My P31-101 close bound a stale artefact two commits behind — this one is
verified against the shipped blob, not the working copy.

## A1 — L7's receipts. VERIFIED, and this was the unit's reason to exist.

Re-ran all six in the printed form from /opt/data/tmp/probe123:

    p3188_MD_head_load_c8.log       PASS=1  RUN=8    <- the figure the comment quotes
    q_HEAD_MD_load_c8_rep2.log      PASS=2  RUN=8    <- the figure the comment quotes
    p3190_MD_load_c8_r1.log         PASS=0  RUN=8    <- was printed as -> 1
    p3190_MD_load_c8_r2.log         PASS=0  RUN=8    <- was printed as -> 2
    p3190v2_MD_load_c8_r3.log       PASS=0  RUN=8
    p3190v2_MD_load_c8_r4.log       PASS=1  RUN=8

As shipped, L7 now says the two quoted figures are receipted by the P31-88 pair named in L1, prints the
four later reps separately and labels them "the comment does NOT quote", and reconciles with L1 in the
same block. The block that pointed a reader at the falsehood now points at the measurement. This is the
defect the whole chain spent six units circling, fixed at the site instead of in a correction note.

## A2 — the dash/zero sentences. VERIFIED.

    41 anchor rows, all expecting 1; 0 rows expect 0; 0 carry a '-'
    "two of those 41 are '-'"  -> 0 occurrences (deleted)

**My own instrument flagged this wrongly and I am recording it rather than the clean version.** Grepping
lines containing `ANCHOR` for a printed zero returned **2**, which would have read as "the false sentence
is still true". Both hits are the census commands themselves — `grep '^ANCHOR' | awk -F'\t' '$4==0' |
wc -l -> 0` and the `$4=="-"` twin — lines whose *command text* contains the word ANCHOR and whose
*result* is 0. They are receipts about the anchor set, not anchor rows. Fifth instance in this chain of a
measurement answering a question adjacent to the one asked, and the second this turn where a loose grep
produced an alarming number about the wrong object.

## A3 — what the 41 do not cover, and where the pin comes from. VERIFIED.

Shipped sentence: "each anchored sentence exists at the named revision; it does not verify that a
receipt's number is true." Plus the pin statement. Measured: `grep -cE '8f60907|0031a1f'` returns 0
across all three logs I re-checked (0 0 0), so "at 8f60907" is taken from the record, not the receipts —
which is what the index now says instead of implying. Honest and cheap: the index's authority now stops
where its receipts stop.

## A4 — census dated, authorship corrected. VERIFIED, and the correction is mine to own.

    'byte-identical' occurrences            -> 0   (deleted)
    census                                  -> 5 at d710051, 7 at e6aa4f8
    two documents measured                  -> 3155 B / 56 lines / 0 A-sections
                                               vs 10269 B / 169 lines / 6 A-sections
    authorship                              -> 7af87c5 at 15:24:26 predates the parent document's
                                               15:39:11 mtime by thirteen minutes

That is the rejection I made last unit, now written into the durable artefact rather than only into a
close note a reader has to find. The gate's inference was wrong and the index no longer carries it.

## A5 — convention (b), and whether this unit complies. THIS IS THE ONE THAT IS NOT FINISHED.

Shipped, as convention (b): the unit's own close at `P31-1NN_CLOSE.md`, the parent-authored close at
`P31-1NN_CLOSE_PARENT.md`. Neither path can overwrite the other; both documents ship.

    git ls-files | grep _CLOSE           -> includes P31-101_CLOSE.md, P31-101_CLOSE_PARENT.md, P31-104_CLOSE.md
    P31-101_CLOSE_PARENT.md tracked      10269 B / 169 lines  == the /tmp parent close, byte for byte
    P31-104_CLOSE.md tracked             4422 B, the child's own summary, md5 == /tmp copy

So P31-101's retrofit genuinely landed and the convention has one compliant instance.

**P31-104 is not yet one of them, and I will not write that it is.** This document —
`P31-104_CLOSE_PARENT.md` — is authored now, in /opt/data/tmp/probe123/P31/, and **cannot be committed
by me**: the write boundary puts the plugin tree with coder, which is the same rule that made P31-100 and
P31-101 non-complying. Under convention (b) the parent close ships at a distinct path; the mechanism for
getting it there has to be a coder leg, not a parent write. So P31-105 is booked to commit this exact
file and verify the three older closes, and until it runs the convention has one compliant instance and
one pending one.

I am naming this instead of quietly leaving it out, because a convention whose declarer is the
counter-example is precisely the shape P31-101 was about — an index calling itself sole authority while
carrying three of fourteen rows. If P31-105 does not run, the honest reading of convention (b) is
"stated at P31-104, first enforced at P31-105", not "in force".

## A6 — arithmetic. VERIFIED, with one deviation in the record's favour.

    index line 30, executed                     -> 14
    record's commit_total range d710051..671c2b7 -> files=10 1459/176  (matches its stated total)
    unit_documents (7 files) over e6aa4f8..HEAD  -> files=7  871/51
    anchor check on the SHIPPED index            -> rows=41 failing=0

The record's `docs_commit` uses the two-anchor shape and names its own limitation: the sha it names
lands one commit later, because a record cannot contain the sha of the commit that writes it. That
disclosure is the right answer to an unresolvable field — better than the P31-97 shape, which asserted a
false boolean with a short honest name.

## Suite

NOT RUN, none owed, no green line. No executable byte differs anywhere in the unit's diff:
docs-only, `git -C wt-p3001 diff --numstat a0e2d80..HEAD` empty, porcelain 0, zero P31 files in the
product tree.

## Open items

1. **P31-105 (coder)** — commit `P31-104_CLOSE_PARENT.md` at the docs path, audit `P31-100_CLOSE.md` /
   `P31-100_UNIT.json` (still absent from every commit), and correct `close_artefact` in the three
   records that still point at `/tmp`. This is what makes convention (b) in force rather than stated.
2. **The `:1617` product citation** — `relay_sec.go:588` says "relay_ws.go:1610 then :1618" when the
   abort is at :1617. A product byte, so it needs a product-authorised unit; not attempted here.
3. **P31-102 (orchestrator, rev 1074)** — the instrument, still unarmed, now with three units of record
   defects behind it. This is mine and I have not done it.
4. F2 / measurement instrument — twenty units.
5. Policy with the requester after twenty-six units: A3 cleartext identity-selection under agent-sec OFF;
   blind carry-under-`require`.
6. No push, either repo. P31-17 untouched.
