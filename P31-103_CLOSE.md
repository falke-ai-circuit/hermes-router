# P31-103 — close record (parent-authored): the gate found a false receipt, and found my own stale binding

**Commit:** a0e2d803e2a3665caeec44775e6e0fc456aff1a7  (product tree — unchanged, no product byte)
**Docs head (where this unit's work lives):** e6aa4f8 in /opt/data/plugins/hermes_router
base: a0e2d80 (docs-only; probe porcelain 0)
repo for the gate: /opt/data/tmp/probe123/wt-p3001 (HEAD a0e2d80, porcelain 0)
artefact: /opt/data/tmp/probe123/P31/P31-103_REGATE.md — 27449 B,
sha256 6c10fc7ff2acb0def4b49a2d25cc405fbc61a0ee0ca2302f90cd2dfd011c7f7d
author: reviewer=p31101-index-gate
reviewed_by: reviewer=p31101-index-gate
verdict: FIX-FIRST
verdict_sha_of_head: a0e2d803e2a3665caeec44775e6e0fc456aff1a7

Two objects bound: product `a0e2d80` (nothing changed) and docs `e6aa4f8`.

## Binding — and this time I checked the artefact, because that is the defect the gate found in me

    $ git -C wt-p3001 rev-parse --short HEAD            -> a0e2d80   porcelain 0
    $ git -C hermes_router rev-parse --short HEAD       -> e6aa4f8   porcelain 0
    artefact 3x over 48 s                               -> 27449 B, mtime 16:18:20 stable
    tracked e6aa4f8:P31-103_REGATE.md  27449 B  sha 6c10fc7ff2acb0de
    /tmp copy                          27449 B  sha 6c10fc7ff2acb0de
    diff -> identical: YES
    child idle before binding            -> 495.6 s

The artefact I am closing on **is** the shipped blob, byte for byte. I verified that first because
P31-101's close did not, and the gate caught it.

## Verdict FIX-FIRST. All three load-bearing findings re-derived here from disk.

### Q1 — 41/41 anchors is not sufficiency. CONFIRMED, and the decisive case is a false receipt.

    index L7 block, at 470ad63:   p3190_MD_load_c8_r1.log   -> 1
                                  p3190_MD_load_c8_r2.log   -> 2
    measured, same form, from /opt/data/tmp/probe123:
        p3190_logs/p3190_MD_load_c8_r1.log        PASS=0  RUN=8
        p3190_logs/p3190_MD_load_c8_r2.log        PASS=0  RUN=8
        p3190_logs/p3190v2_MD_load_c8_r3.log      PASS=0  RUN=8
        p3190_logs/p3190v2_MD_load_c8_r4.log      PASS=1  RUN=8
    the files that DO carry 1 and 2 (named by L1, not by L7):
        p3188_logs/p3188_MD_head_load_c8.log      PASS=1
        p3188_logs/q_HEAD_MD_load_c8_rep2.log     PASS=2

Two of L7's four printed numbers are false, and they are the two the shipped comment quotes. This is the
worst possible place for it: L7 is the block the unit **added** (`### L7` -> 0 at a1c63fc), it carries
the defect L1 exists to document, and it points a reader at the two logs that contain the falsehood. No
anchor in the set reads a log, so 41/41 cannot see it. **The gate's central claim is correct and it is
the reason this unit is FIX-FIRST.**

Also confirmed: `relay_sec.go:588` cites `relay_ws.go:1610 then :1618`, and `:1617` is the `vc.abort()`
while `:1618` is a closing brace — an off-by-one product-byte citation, unanchored, in the one class of
number the index declares live and immune.

Also confirmed, and it is the unit's proudest distinction miscounted against its own table:

    lines containing ANCHOR: 44   rows printing a 0: 0   rows carrying a '-': 0

So "some rows print a count of 0 on purpose" and "two of those 41 are '-'" are both false about the
table they describe. The receipts-vs-anchors distinction is stated correctly in prose and then
mis-counted twice.

### Q2 — the closes convention is unmet, and "byte-identical" is false. CONFIRMED.

    P31-100_CLOSE.md in any commit      -> 0
    P31-100_UNIT.json tracked           -> 0
    _CLOSE count at HEAD                -> 7   (5 at d710051 — the census sentence is stale)
    P31-99: tracked 7409 B md5 d9dd4cbb == disk 7409 B md5 d9dd4cbb  -> genuinely compliant
    P31-99 close_artefact field         -> /opt/data/tmp/probe123/P31/P31-99_CLOSE.md  (points out)

    tracked HEAD:P31-101_CLOSE.md   3155 B / 56 lines / line 3 "unit: P31-101 (coder=index-completeness)"
    parent-authored close on disk  10269 B / 169 lines / 6 × "## A1-6"
    "## A1" in the tracked file -> 0

So the path in the repo holds the **child's 56-line summary**; the parent-authored close — the one with
the findings — is untracked. "The two are byte-identical" is false by 7114 B and by content, and all three
records still carry `close_artefact` pointing at `/tmp`. **The convention's own rationale is live in
every record the unit touched.** P31-99 is the one genuine pass, and even it fails the reason the rule
was written.

### Q3 — the char/byte reading verifies; the table is consistent within a document, not across two.

Accepted as the gate states it. My A6 correction (chars = content-without-newline, bytes = `sed -n 1p |
wc -c`, uniformly across all five commits) survived independent measurement, and the gate went further:
consistent within one document, but not across documents that use different conventions. The
self-correction account is called "accurate and incomplete" and I accept both halves.

## The finding that is mine, and it is the fourth wrong-object instance

The gate's §"The parent's close is bound to an artefact two commits stale", verified:

    P31-101_CLOSE.md:7-8 binds  18351 B / e2ed64be7a732ccb
    shipped artefact by commit:
        7af87c5  18351 B  e2ed64be7a732ccb     <- what I bound
        671c2b7  20499 B  b9950c1ab54dd2ef
        f385f9d  20499 B  b9950c1ab54dd2ef
        470ad63  20499 B  08c786e6d5cd6450
    "## Verification" in shipped 470ad63 -> 1 | in the copy I bound -> 0
    diff between them -> 40 lines

I closed P31-101 certifying a document that is not the shipped artefact — the blob *before* its own
Verification section existed. The child added that section in a later commit, and I read the /tmp copy
without re-checking it against the repo. That is the same error I had written into two consecutive close
records as the lesson of this chain ("verify the object that ships, not the copy you just wrote"), and it
is now on my side of the ledger a fourth time. The gate's summary line is exact: the brief's own warning
landed a fourth time, in the close whose Q3 self-discipline I was asking it to judge.

## One sub-claim I reject, with the measurement

The gate writes: *"the parent can commit to this tree — it committed P31-101_CLOSE.md itself at
7af87c5."* That inference is wrong, and it matters because it is used to call my "cannot commit" claim
disingenuous:

    7af87c5  author-date 2026-12-05 15:24:26 +0000
    parent-authored close mtime          2026-12-05 15:39:11   (13 minutes later)
    tracked content at 7af87c5           3155 B, 56 lines, child summary format, zero "## A1"

A commit made thirteen minutes before my close existed cannot be a commit of my close, and the bytes it
carries are the child's summary, not my document. The correct authorship statement is: **the child
committed its own close summary to that path; the parent never committed anything to this tree**, which
is consistent with the write boundary (plugin trees go to coder) and with why I refused to commit
P31-99's files two units ago. The substance of Q2 does not depend on this — the convention is unmet
either way, "byte-identical" is false either way — but the record should not carry an authorship claim
that a timestamp refutes.

## Suite

NOT RUN, none owed, no green line. No executable byte differs:
`git -C wt-p3001 diff --numstat dbaaa20..a0e2d80` = `2 0 internal/server/relay_sec.go`.

## Open items

1. **P31-104 (coder)** — fix the index: L7's receipts to the logs that actually read 1 and 2, the
   dash/zero sentences, what the 41 do NOT cover, the stale census, the `commit_total.files` omission,
   index line 30's non-running command, and one instrument for the A4 md5s.
2. **The `:1617` product citation** needs a product-authorised unit — booked beside the existing
   relay_sec.go→index pointer item, since both are product bytes and neither can be done docs-only.
3. **The closes convention needs a decision I should not make alone**: either a coder unit commits the
   parent-authored closes at a distinct path (`P31-1NN_CLOSE_PARENT.md`, since the child's summary
   already occupies `P31-1NN_CLOSE.md`), or the convention is restated as "from P31-102 onward" with 100
   and 101 recorded as the non-complying instances. I lean to the distinct path — it keeps both documents
   and makes the child's summary the thing it actually is.
4. **P31-102 (orchestrator, rev 1074)** — the instrument, still unarmed. Three units of record defects
   have now flowed through a tool that emits one anchor and claims provenance it does not produce.
5. F2 / measurement instrument — nineteen units.
6. Policy with the requester after twenty-five units: A3 cleartext identity-selection under agent-sec
   OFF; blind carry-under-`require`.
7. No push, either repo. P31-17 untouched.
