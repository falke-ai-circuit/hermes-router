VERDICT FIX-FIRST /opt/data/tmp/probe123/P31/P31-92_REGATE.md dbaaa2010f0e9c801fef7924689b5607082017d2 884 RUN / 751 PASS / 11 FAIL / 3 SKIP (head dbaaa20) vs 883 / 750 / 11 / 3 (base 0031a1f), ./internal/server, mine both directions alone

# P31-92 — independent gate of P31-91 (dbaaa20, base b566d08)

owner: reviewer=p3191-assertion-gate
artefact: /opt/data/tmp/probe123/P31/P31-92_REGATE.md  (new file; P31-91_PROSE.md NOT edited)
repo graded: /opt/data/tmp/probe123/wt-p3001 (left at dbaaa20, porcelain 0 — never mutated)
my worktrees: /opt/data/tmp/probe123/p3192_wt (detached dbaaa20), /opt/data/tmp/probe123/p3192_base (detached 0031a1f)
research_leg: NONE — re-measurement of existing figures
shape: none — the unit under review adds no code (comments only)

Toolchain for every leg: /opt/data/go/bin/go1.23.12, GOROOT=/opt/data/sdk/go1.25.0-stock,
GOTOOLCHAIN=local, GOFLAGS=-mod=mod, GOCACHE=/opt/data/tmp/probe123/p3192_gocache,
GOFMT=/opt/data/sdk/go1.23.12/bin/gofmt. Bare `go` and bare `gofmt` never used.

Scope statement, because it changes what "both directions" means here: my first suite leg ran
`./...` and drew RUN=1362 (head) / 1361 (base) — a different instrument from the 884/883 the brief
expects. I discarded it as a count (kept on disk as p3192_SUITE_head/base.log) and re-ran at
`./internal/server`, which is the set P31-90 and P31-91 both used. Every suite number below is the
./internal/server leg. That is a deviation from my own first plan, stated rather than hidden.

---

## A1 — COMMENTS-ONLY, CONFIRMED CHEAPLY (parent verified; re-checked, not re-derived)

    $ git -C wt-p3001 diff --name-only b566d08 dbaaa20
      internal/server/relay_sec.go
    $ git diff b566d08 dbaaa20 -U0 | grep '^[+-]' | grep -v '^[+-][+-]' \
        | grep -vE '^[+-][[:space:]]*//' | wc -l
      0
    $ git diff --stat b566d08 dbaaa20
      1 file changed, 35 insertions(+), 7 deletions(-)
    $ git show --stat 6877288   -> 1 file, +35/-7
    $ git show --stat dbaaa20   -> 1 file, +2/-2

Code identity across all three pins, so every mutation figure transfers unchanged:

    $ for p in "8f60907 b566d08" "8f60907 dbaaa20" "b566d08 dbaaa20"; do non-comment diff lines; done
      0 / 0 / 0

A1 PASS.

## A2 — LOAD-BEARING NUMBER 1: THE UNMUTATED CONTROL, LOADED, DECOMPOSED BY ASSERTION

Built by me, on dbaaa20, from the unmutated tree. Protocol: `TestP3184_DowngradeRaceDropsRecord`
alone, `-count=8`, six busy-loop shell processes spawned and their pids printed, load presence
asserted before each rep and absence asserted after, `foreign_test=0` before every rep.

    $ /opt/data/tmp/probe123/p3192_probe/kinds92.py
    === MY control, loaded, cell alone, -count=8, x4 (pin dbaaa20) ===
    ctrl_head_r1   RUN= 8 PASS= 8 INVARIANT_BROKEN= 0 NOROW_only= 0 other= 0
    ctrl_head_r2   RUN= 8 PASS= 8 INVARIANT_BROKEN= 0 NOROW_only= 0 other= 0
    ctrl_head_r3   RUN= 8 PASS= 7 INVARIANT_BROKEN= 0 NOROW_only= 1 other= 0
    ctrl_head_r4   RUN= 8 PASS= 8 INVARIANT_BROKEN= 0 NOROW_only= 0 other= 0
    CONTROL TOTAL over 32 loaded runs: RUN=32 PASS=31 INVARIANT_BROKEN=0 NOROW_only=1 other=0

So: my control drew 8, 8, 7, 8 of 8 — the comment states 7, 7, 6, 7. Those differ, and I record the
difference rather than reconciling it: this is the load-drawn instrument the comment itself now
names, and my six loops on this box are milder than the draw that produced 7,7,6,7. What
reproduces EXACTLY, and what the argument now rests on, is the second half:

    control INVARIANT_BROKEN = 0 of 32    (mine)
    control's only red is NO REGISTERED ROW (r3, NOROW_only=1)

The claim "every red it draws is NO REGISTERED ROW" holds in my draw, and "0 of the control's 32
loaded runs" holds in my 32. The pass-count half of that sentence is a draw, not a constant — a
fact the shipped comment already states in its own DURABLE LESSON paragraph, so the sentence is not
false, it is simply narrower than what I measured. Recorded, not scored.

Receipts for the comment's own draw, re-decomposed from P31-90's logs (they are on disk and mine to
check; I did not take the parent's word):

    p3190_CONTROL_load_c8_r1       RUN= 8 PASS= 7 INVARIANT_BROKEN= 0 NOROW_only= 1
    p3190_CONTROL_load_c8_r2       RUN= 8 PASS= 7 INVARIANT_BROKEN= 0 NOROW_only= 1
    p3190v2_CONTROL_load_c8_r3     RUN= 8 PASS= 6 INVARIANT_BROKEN= 0 NOROW_only= 2
    p3190v2_CONTROL_load_c8_r4     RUN= 8 PASS= 7 INVARIANT_BROKEN= 0 NOROW_only= 1
    --- the parent's own 5-of-8 draw:
    q_HEAD_control_load_c8         RUN= 8 PASS= 5 INVARIANT_BROKEN= 0 NOROW_only= 3

7,7,6,7 and "the parent's three reds are all NO REGISTERED ROW, 0 invariant breaks" both VERIFY.
A2 PASS.

## A3 — LOAD-BEARING NUMBER 2: THE INVARIANT SPLIT, BOTH HALVES

    === MY M-D mutant, same protocol, x4 (drop replaced by `if false`, marker on disk 1,
        BUILD_RC=0 before each run, restored with `git checkout dbaaa20 -- ...` then re-grepped) ===
    md_head_r1   RUN= 8 PASS= 1 INVARIANT_BROKEN= 7 NOROW_only= 0
    md_head_r2   RUN= 8 PASS= 1 INVARIANT_BROKEN= 7 NOROW_only= 0
    md_head_r3   RUN= 8 PASS= 0 INVARIANT_BROKEN= 8 NOROW_only= 0
    md_head_r4   RUN= 8 PASS= 1 INVARIANT_BROKEN= 7 NOROW_only= 0
    MUTANT TOTAL over 32 loaded runs: RUN=32 PASS=3 INVARIANT_BROKEN=29 NOROW_only=0 other=0

Both halves of the split reproduce on an independent operator's machine:

    mutant  ORPHANED RECORD / LOCKOUT / VIABLE-STATE INVARIANT BROKEN   29 of 32  (comment: 28)
    control ORPHANED RECORD / LOCKOUT / VIABLE-STATE INVARIANT BROKEN    0 of 32  (comment: 0)

28 vs 29 is a one-run draw difference out of 32, in the same direction and of the same magnitude;
the control half is exact. The per-assertion decomposition is the check, and I did not accept a
bare N of 32: the invariant arm was counted from the assertion lines inside each run block
(`kinds92.py`), not from PASS/FAIL totals. The base pin also reproduces:

    p3190_BASE_CONTROL_load_c8     RUN=8 PASS=7 INVARIANT_BROKEN=0 NOROW_only=1
    p3188_MD_base_load_c8          RUN=8 PASS=0 INVARIANT_BROKEN=7 NOROW_only=1
    q_BASE_MD_load_c8_rep2         RUN=8 PASS=1 INVARIANT_BROKEN=7 NOROW_only=0
    q_BASE_MD_load_c8_rep3         RUN=8 PASS=1 INVARIANT_BROKEN=7 NOROW_only=0

"control passes 7 of 8 and three runs of the mutant gave 0, 1 and 1 of 8" VERIFIES at 0031a1f.
The attribution sentence in the shipped comment is therefore TRUE as measured: the invariant break
is the mutation's, the pass count is the wrong instrument.

A3 PASS.

## A4 — MY OWN MUTATION, AND MY OWN CONTROL (both required, both mine)

First attempt, recorded because it was a DUD and a dud mutant is the defect this chain keeps
finding: I replaced the ownership-tested call with `if true {` — i.e. bypassed the token test but
still called only `dropSealedSession`. The cell stayed GREEN (PASS=1 FAIL=0). That is correct
behaviour, not a green mutant: `dropSealedSession` deletes the sealed-KEY map, while the cell
asserts the L3 RECORD survives. The guard I removed was not on the path the cell measures.

Corrected mutation — the token-less drop, which is P31-86's M-C in one line:

    $ python3: '\tif s.dropL3SessionOwnedBy(composed, vc) {' -> '\tif s.dropL3Session(composed) { // P3192 M-TOKENLESS'
    MARKER_TOKENLESS=1
    MUTATED_AT=651:	if s.dropL3Session(composed) { // P3192 M-TOKENLESS
    TOKENLESS_BUILD_RC=0
    OWN2_MUT RC=1 PASS=0 FAIL=1
      p3187_abort_drop_token_test.go:93: OVER-DROP at the abort drop: the aborted channel's
      un-gated drop took the replacement channel's live record "relay/p3180-r1/p3180-proven-x"
      — its exchange never installed anything, so it owned nothing here (the ownership token
      did not stop it)
    --- FAIL: TestP3187_AbortDropLeavesReplacementRecord (0.43s)
    MUT_ON_DISK_AFTER=1
    RESTORE marker=0 porcelain=0 head=dbaaa20

Its control, same cell, same tree, immediately before:

    OWN2_CTRL RC=0 PASS=1 FAIL=0

So the token is load-bearing in the direction the comment claims, proved by a mutation of my own
with a control of my own, marker verified ON DISK before the run and re-grepped after restore.

A4 PASS.

## A5 — THE PROSE, READ AS A READER (the part this unit exists for)

Every figure in relay_sec.go:517-616 checked for PIN + PROTOCOL + CONTROL. Result:

| figure | pin stated | protocol stated | control beside it | verdict |
|---|---|---|---|---|
| 38 of 38, quiet 38-cell set | yes (8f60907) | yes (-count=1, quiet, set) | yes — "identical to the unmutated control run of the set" | HOLDS |
| 7 of 8, quiet cell alone | yes (8f60907) | yes (-count=8, quiet, cell) | **NO** | FINDING 2 |
| 1 of 8 / 2 of 8, loaded | yes (8f60907) | yes (6 loops, cell alone, -count=8) | yes (7,7,6,7 beside it) | HOLDS as a figure; receipt wrong — FINDING 1 |
| 7, 7, 6, 7 of 8 control | yes ("at this head") | yes (same load protocol) | n/a (is the control) | VERIFIED A2 |
| 0 of 32 / 28 of 32 invariant | yes (8f60907) | yes (per-run assertion kind, 32 runs/arm) | yes (0 vs 28 stated side by side) | VERIFIED A3 (mine: 0 / 29) |
| parent 5 of 8, 3 reds NOROW | yes | yes (parent harness) | n/a | VERIFIED A2 |
| base control 7 of 8; mutant 0,1,1 | yes (0031a1f) | yes (same load protocol) | yes (both arms) | VERIFIED A3 |
| 37 of 37 / 36+1 FAIL, base quiet | yes (0031a1f) | yes (37-cell set, -count=1 quiet) | n/a (this IS the instability evidence) | VERIFIED on disk |
| M-A 38 of 38 | yes (8f60907) | yes | yes ("identical to the unmutated control") | VERIFIED |
| M-E 17 FAIL of 38 | yes (8f60907) | yes | yes (M-A/control in same paragraph) | VERIFIED (my log read 21 PASS / 17 FAIL / 38 RUN) |
| 16 FAIL of 21 / RUN=37 PASS=21 FAIL=16 / 37 distinct | yes (0031a1f) | yes (six-pattern set named) | n/a (provenance paragraph) | VERIFIED: RUN=37 PASS=21 FAIL=16, distinct=37, subtests=0 |
| 21 is M_F/M_G's set size | yes (0031a1f) | yes (five-pattern) | n/a | VERIFIED: run_mut_f.sh:11 and run_mut_g.sh:13 both five-pattern, 21 RUN / 21 PASS each |

No bare figure survives. Every pin is written, not implied. The one arm-quoted / arm-silent case is
FINDING 2 below.

### FINDING 1 — a FALSE RECEIPT in P31-91's own audit table (blocking, artefact only)

The table is headed "Every number -> its pin -> its protocol -> its receipt". One row is wrong:

    P31-91_PROSE.md:242
    | 1 of 8, 2 of 8 PASS under load | 8f60907 | M-D, 6 loops, cell alone, c8 | p3190_MD_load_c8_r1/r2 |

Those two logs do not contain 1 and 2:

    $ grep -cE '^--- PASS' p3190_logs/p3190_MD_load_c8_r1.log   -> 0
    $ grep -cE '^--- PASS' p3190_logs/p3190_MD_load_c8_r2.log   -> 0
    $ grep -cE '^--- PASS' p3190_logs/p3190v2_MD_load_c8_r3.log -> 0
    $ grep -cE '^--- PASS' p3190_logs/p3190v2_MD_load_c8_r4.log -> 1

The figures 1 and 2 are real and they are at 8f60907 — they are the PARENT's draws:

    p3188_MD_head_load_c8.log       PASS=1
    q_HEAD_MD_load_c8_rep2.log      PASS=2

So the shipped comment is TRUE and the artefact's receipt for it points at the wrong logs. This is
precisely the class the chain keeps losing to — a number whose cited support does not contain it —
and it survived into the artefact that was written to kill that class. Not inherited from P31-90
either: P31-90's own S8 receipts list r1..r4 correctly as 0,0,0,1 and its prose cites its own
draws; the mislabel is new in P31-91's table.

### FINDING 2 — the quiet arm carries no control, and the control exists

The comment's rule for itself is "every loaded figure carries its control beside it". 7 of 8 quiet
is not a loaded figure, so the rule as written is not broken. But the sentence drawn from it IS an
attribution — "it costs about one run in eight of the single cell that races" — and the same-arm
control for it is on disk and absent from the text:

    p3190v2_CONTROL_quiet_c8.log    RUN= 8 PASS= 8 INVARIANT_BROKEN=0 NOROW_only=0

Without it, "costs about one run in eight" is indistinguishable to a reader from window noise — the
exact indeterminacy the paragraph exists to remove, quoted for the loaded arm and silent for the
quiet one. The figure is not false; the sentence is unsupported in the place it is asserted.

### FINDING 3 — the false meta-claim did NOT survive, but was never corrected either

The parent's open item was P31-89's claim that `grep 'of 37|16 of 21|37 of 37'` "returns nothing".
On the shipped blob it returns one hit, and that hit is legitimate:

    $ grep -nE 'of 37|16 of 21|37 of 37' /tmp/rs_blob.go   (git show dbaaa20:...)
      560:	// either: -count=1 quiet over its 37-cell set gave 37 of 37 PASS in one run

    $ grep -c 'returns nothing' P31-91_PROSE.md   -> 0

So: the false claim is GONE from the final artefact — it did not survive the rewrite. It was also
never corrected: nothing in P31-91_PROSE.md says that P31-89's meta-grep was false, or that :560 is
a true hit documenting base-pin instability. P31-91's A3 section substitutes a DIFFERENT grep (the
four deleted strings, all 0) which is true but does not address the claim. Silently dropping a false
statement is better than shipping it; it is not the correction the unit was chartered to make, and
the next reader of :560 has no record telling them it was adjudicated.

## A6 — THE PROCESS DEFECT: IS THE PREMATURE WRITE ADEQUATELY RECORDED?

The first artefact write (15865 B, sha df341bb, head 6877288) carried `BASE_SECS` as a literal, four
unfilled placeholders and `verdict: PENDING`. Recorded? Yes — but only in the parent's close record,
not in the unit's own:

    $ grep -nE 'BASE_SECS|df341bb|15865|placeholder|premature' P31-91_PROSE.md   -> NONE
    $ grep -nE 'BASE_SECS|placeholder|premature' P31-91_CLOSE.md
      (the close record states the literal BASE_SECS row, the four placeholders, the PENDING block,
       and that the child then re-ran and filled everything)

Adequacy: ADEQUATE FOR THE CHAIN, INADEQUATE AS A UNIT RECORD. The numbers, the sha and the
sequence are on disk in P31-91_CLOSE.md, so nothing is hidden. But the same grep returns NONE
against the artefact itself, and P31-89_CLOSE.md:76 shows this is the SECOND consecutive unit to
write a result section before the result existed — so this is a harness-shaped recurrence, not one
child's slip, and it is currently captured only in a parent-authored file that the next unit does
not read. Not scored against the code; scored as a process item with a fix (1) below.

## A7 — SUITE, BOTH DIRECTIONS, ALONE, ./internal/server

`foreign_test=0` and `load=0` before every leg (busy loops and the mutant were both down between
legs). Never two legs at once. Background, `-count=1 -timeout 1200s -v`.

    HEAD dbaaa20    RUN 884  PASS 751  FAIL 11  SKIP 3   393s   rc=1  p3192_SRVSUITE_head.log
    BASE 0031a1f    RUN 883  PASS 750  FAIL 11  SKIP 3   393s   rc=1  p3192_SRVSUITE_base.log

RUN and SKIP are EXACT in both directions: 884/883 and 3/3, as the brief expects. My draw:
head 751/11, base 750/11. The artefact reports head 751/11 (identical to my draw) and base 749/12
(one name apart from mine). I state the draw I got and claim nothing from the split.

Stronger than expected, and worth recording because it removes the artefact's one open NEW:

    $ diff SRV_head_fails.txt SRV_base_fails.txt   -> FAIL_SETS_IDENTICAL (11 names, both pins)
    $ diff SRV_head_fails.txt <(baseline minus TestP1512)  -> FAILS_EQUAL_BASELINE_11

All 11 FAILs are baseline names, present and failing at BOTH pins. The artefact's base-only NEW
name `TestP3182_SeqFaultUnregisteredDropsRecord` did not draw red for me; nor did
`TestP3182_CleartextDowngradeDropsRecord`. Novel-red settlement, both pins, `-count=3`, alone:

    R3_HEAD rc=0 RUN=9 PASS=9 FAIL=0     p3192_r3_head_novel.log
    R3_BASE rc=0 RUN=9 PASS=9 FAIL=0     p3192_r3_base_novel.log

NEW / DROPPED against BASELINE_NAMES_487ca5e.txt (12 names): all 12 present at both pins; 11 FAIL,
TestP1512CleanupDropsChannelsMuBeforeRelayMu PASS at both pins. NEW: none at either pin. DROPPED:
none. My only pin-to-pin difference is the head-only presence of
TestP3187_AbortDropLeavesReplacementRecord, which is the P31-87 cell that does not exist at base —
a file difference between pins, not a red.

## A8 — BUILD, VET, GOFMT

    HEAD_BUILD_RC=0   (go build ./... at dbaaa20, before any measurement)
    VET_RC=0          (go vet ./internal/server)
    GOFMT relay_sec.go -> 0 files listed
    GOFMT relay_ws.go  -> 1 file listed   (inherited; not gofmt-clean at either pin; untouched, out of scope)

## A9 — WORKTREE AND EDGE DISCIPLINE

    wt-p3001: HEAD dbaaa20, porcelain 0 at start and end — never mutated, per the hard edge
    p3192_wt (mine): restored after every mutant; final porcelain 0, HEAD dbaaa20
    no production patch, no push, no arm/close, P31-17 untouched
    policy questions (blind carry-under-`require`; A3 cleartext identity-selection under agent-sec
    OFF) NOT decided — they remain unruled by the requester, as briefed

## VERDICT, ITEM BY ITEM

    A1 comments-only, one file, non-comment diff 0 .................... PASS
    A2 control loaded, per-assertion decomposed, 0/32 invariant ....... PASS (my draw 8,8,7,8 of 8)
    A3 invariant split, both halves, mine independent ................. PASS (0/32 vs 29/32)
    A4 my own mutation + my own control .............................. PASS (token-less drop reds P3187)
    A5 prose: every figure pinned, protocoled, control-paired ......... FIX-FIRST (F2)
    A5 FINDING 1 — false receipt in the artefact's audit table ........ FAIL of that item
    A5 FINDING 3 — false meta-claim dropped, not corrected ............ FIX-FIRST (record only)
    A6 premature write recorded, but only in the parent's close ....... FIX-FIRST (process)
    A7 suite both directions, RUN/SKIP exact .......................... PASS (884/751/11/3 vs 883/750/11/3)
    A8 build / vet / gofmt(relay_sec) ................................. PASS

**The shipped comment and the shipped code are SOUND and need no change.** Both false sentences named
by the brief are gone from the blob, both replacements are true as measured by an independent
operator, and the central claim — the invariant break is attributable to the mutation, the pass
count is not — reproduces with the control half exact. What is not sound is the artefact's own
audit table, on a chain whose entire subject is citations.

Minimal numbered fix list (artefact only; no code change, so no re-verify of the comment is needed):

1. P31-91_PROSE.md:242 — correct the receipt for "1 of 8, 2 of 8" to the logs that contain it:
   `p3188_logs/p3188_MD_head_load_c8.log` (1 of 8) and `p3188_logs/q_HEAD_MD_load_c8_rep2.log`
   (2 of 8), and note they are the parent's draws, not P31-90's r1/r2 (which read 0 and 0).
2. Add the quiet arm's control beside the 7-of-8 quiet figure, or drop the derived sentence:
   `p3190v2_CONTROL_quiet_c8.log` = 8 of 8, 0 invariant breaks, which makes "about one run in eight"
   attributable rather than bare.
3. State the meta-claim correction explicitly: P31-89's "grep returns nothing" was FALSE, and
   relay_sec.go:560 is a legitimate hit documenting base-pin instability. Do not restore the claim
   and do not leave it merely absent.
4. Move the premature-write record into the unit's own artefact (or a per-unit process block), so the
   second consecutive occurrence is visible where the next unit looks, not only in P31-91_CLOSE.md.

Nothing here requires touching dbaaa20. If the caller prefers the code-only question, the code answer
is PASS; the FIX-FIRST is the artefact, and shipping it unfixed leaves a false receipt standing on
the chain that spent seven units learning not to.

---
reviewed_by: reviewer=p3191-assertion-gate
verdict: FIX-FIRST
verdict_sha_of_head: dbaaa2010f0e9c801fef7924689b5607082017d2
