# P31-95 — two one-token corrections, append-only

owner: coder=append-only-token-repair
artefact: /opt/data/tmp/probe123/P31/P31-95_CORRECTIONS.md
repo: /opt/data/tmp/probe123/wt-p3001
branch: p30-01/topology-identity
base: a0e2d803e2a3665caeec44775e6e0fc456aff1a7 (P31-94 gated it FIX-FIRST on one token)
HEAD: a0e2d803e2a3665caeec44775e6e0fc456aff1a7 (unchanged — this unit changes no executable byte)
research_leg: NONE — two shell tokens and one header line
unit_cap: 45min

Scope echo (4 lines): deliverable = append-only CORRECTION block in P31-93_CORRECTIONS.md plus a
supersession marker at the head of P31-91_PROSE.md. Done-probe = both greps run from the worktree
with RC shown, and a byte-identity check that nothing else moved. Out of scope = product code, the
relay_sec.go comment, P31-94_REGATE.md, the suite, any figure/pin/protocol label. Env pin =
a0e2d80, wt-p3001, branch p30-01/topology-identity.

---

## A1 — the correction block, and both greps run from the worktree

Appended to /opt/data/tmp/probe123/P31/P31-93_CORRECTIONS.md at :272 (file is 307 lines after the
append). The OLD form as printed at :142, run at a0e2d803e2a3665caeec44775e6e0fc456aff1a7:

    $ cd /opt/data/tmp/probe123/wt-p3001
    $ git rev-parse HEAD
    a0e2d803e2a3665caeec44775e6e0fc456aff1a7
    $ grep 'of 37|16 of 21|37 of 37' internal/server/relay_sec.go
    (no output)
    RC=1
    $ grep 'of 37|16 of 21|37 of 37' internal/server/relay_sec.go | wc -c
    0

The NEW form (the one this artefact already prints correctly at :126):

    $ grep -nE 'of 37|16 of 21|37 of 37' internal/server/relay_sec.go
    562:	// either: -count=1 quiet over its 37-cell set gave 37 of 37 PASS in one run
    RC=0

And the escaped-BRE form (what P31-89's original had):

    $ grep 'of 37\|16 of 21\|37 of 37' internal/server/relay_sec.go
    	// either: -count=1 quiet over its 37-cell set gave 37 of 37 PASS in one run
    RC=0

One hit in both corrected forms, at :562, which is the sentence the comment must keep: 37 of 37 in
one quiet run, 36 PASS + 1 FAIL in the next, same pin, same command. The finding at :142 is TRUE;
only its command text was wrong. Nothing at :142 itself was edited — the correction is appended.

## A2 — the supersession marker, and proof :242's text is untouched

Prepended as line 1 of /opt/data/tmp/probe123/P31/P31-91_PROSE.md:

    [SUPERSEDED RECEIPT] The `1 of 8, 2 of 8 PASS under load` table row in this file (line 242 before
    this marker, line 243 after it) cites p3190_MD_load_c8_r1/r2 for figures those logs do not
    contain — they read PASS=0 and PASS=0. That receipt is CORRECTED in
    /opt/data/tmp/probe123/P31/P31-93_CORRECTIONS.md; read that file's receipt table instead of
    line 242 here.

(written as one physical line, shown wrapped here)

The receipt row itself, before and after the marker — the same row at :242 then, :243 now:

    pre-edit  : $ sed -n '242p' P31-91_PROSE.md | md5sum
                c1c57d810a941a2123794b08ab288706  -        (101 B)
    post-edit : $ sed -n '243p' P31-91_PROSE.md | md5sum
                c1c57d810a941a2123794b08ab288706  -

Byte-identity of everything the marker did not prepend — the whole pre-edit file against the
post-edit file read from byte 367 onward (the marker is 366 B):

    pre-edit  : $ md5sum P31-91_PROSE.md
                bdef43cf430b31263f5aefd6adbb5b12  P31-91_PROSE.md
    post-edit : $ tail -c +367 P31-91_PROSE.md | md5sum
                bdef43cf430b31263f5aefd6adbb5b12  -

So :242's receipt is character-for-character what it was, and no other line of that artefact moved.
No line between the marker and EOF was edited; the only change is the insertion of one line above
the pre-existing line 1.

## A3 — nothing else moved

    file                                    before    after    delta
    P31-93_CORRECTIONS.md                    13877    15814    +1937   (appended block, 38 lines)
    P31-91_PROSE.md                          21812    22178     +366   (one header line)

The append's own first 13877 B are unchanged, checked against the pre-unit md5:

    $ head -c 13877 P31-93_CORRECTIONS.md | md5sum
    09abc4fd5de65166bc61d136c9cf4719  -
    (pre-edit whole-file md5 was the same value: 09abc4fd5de65166bc61d136c9cf4719)

Files this unit wrote, exactly two:
  1. /opt/data/tmp/probe123/P31/P31-93_CORRECTIONS.md  — append only (file's first 13877 B unchanged)
  2. /opt/data/tmp/probe123/P31/P31-91_PROSE.md        — one line prepended, remainder byte-identical

Product tree untouched:

    $ git -C /opt/data/tmp/probe123/wt-p3001 status --porcelain | wc -l
    0
    $ git -C /opt/data/tmp/probe123/wt-p3001 rev-parse HEAD
    a0e2d803e2a3665caeec44775e6e0fc456aff1a7
    $ git -C /opt/data/tmp/probe123/wt-p3001 diff --stat internal/server/relay_sec.go | wc -l
    0

Not touched: internal/server/relay_sec.go (read at :545-572 to confirm the :562 couplet is the
sentence being pointed at — read, not edited), internal/server/relay_ws.go, P31-94_REGATE.md,
P31-17, any test file, any figure, pin, or protocol label.

## A4 — receipt roots: TAKEN (A6 was touched)

Appended as the block's second section, at P31-93_CORRECTIONS.md:298:

    p3190_logs/  and  p3188_logs/  and  p3186_logs/   ->  /opt/data/tmp/probe123/
    p3193_*                                           ->  /opt/data/tmp/probe123/P31/

Measured before writing it:

    $ ls -d /opt/data/tmp/probe123/p3190_logs /opt/data/tmp/probe123/p3188_logs /opt/data/tmp/probe123/p3186_logs
    all three exist
    $ ls /opt/data/tmp/probe123/P31/p3193_*
    p3193_SRVSUITE_base.log ... p3193_tally.sh   (10 entries)

## NO SUITE — and why a green line here would mean nothing

No suite was run and none is required. This unit changes no executable byte: two Markdown artefacts,
one appended and one prepended. The product tree is at porcelain 0 on the same HEAD the parent gated,
and relay_sec.go's diff against itself is empty. P31-94 already reproduced the numbers these artefacts
quote with the artefact's own instrument; a further run would re-measure the unchanged tree and
produce a green line that certifies nothing about this unit's change.

## The one claim I did NOT fix, because it is not a defect

P31-93_CLOSE.md open item 2 says the `p3193_logs/` path in the artefact is wrong. It is not:
measured on the artefact as it stood before this unit, `grep -c` for that string returns 0 (it
returns 1 now, from the paragraph above that names it in order to deny it). The claim came from a
close-report script that hardcoded D=/opt/data/tmp/probe123/p3193_logs. Recorded in the appended
block so a reader who arrives at P31-93_CLOSE.md does not go looking for a third defect.

## OPEN ITEMS

1. This unit awaits its reviewer gate. C1/C2/C4 of P31-94 still PASS and were not re-verified here,
   per the brief; what a gate of P31-95 needs to check is only A1's two commands and A2's marker.
2. F2 / the measurement instrument — unchanged, open since P31-84.
3. Policy, unruled by the requester after seventeen units: A3 cleartext identity-selection under
   agent-sec OFF; blind carry-under-`require`. Neither decided here.
4. No push. Branch p30-01/topology-identity remains ahead of origin; this unit adds no commit to it.

reviewed_by: NONE — authoring unit, gate is a separate dispatch
verdict: AWAITING-GATE (self-declared; no reviewer has read this artefact)
verdict_sha_of_head: a0e2d803e2a3665caeec44775e6e0fc456aff1a7
