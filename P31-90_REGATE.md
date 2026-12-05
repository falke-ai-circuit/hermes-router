VERDICT FIX-FIRST /opt/data/tmp/probe123/P31/P31-90_REGATE.md b566d08708b7e3dbc3ef5cf65e4aedb857f2c107 884 RUN / 748 PASS / 14 FAIL / 3 SKIP (head) vs 883 / 750 / 11 / 3 (base)

# P31-90 — independent gate of b566d08 (P31-89)
# Two of the three figures reproduce. The replacement provenance does not, and the
# sentence the control was built to license is falsified by a control I built myself.

owner: reviewer=p3189-prose-gate
unit: P31-90 — independent re-derivation of the three mutation citations rewritten at
      b566d08708b7e3dbc3ef5cf65e4aedb857f2c107 (base 8f60907, branch p30-01/topology-identity).
      P31-89 authored the repair against runs that already existed and said so in its own
      reviewed_by; its verdict word FIX-READY-FOR-GATE is outside the legal set; the parent
      closed NEEDS-REVIEW. Hence this unit. Nothing below is inherited: every figure is my
      own run, my own mutant, or my own control.
reviewed: b566d08708b7e3dbc3ef5cf65e4aedb857f2c107
base:     8f609070f536f8171714adc0bf5496a7146a11d7 (graded object) / 0031a1f6f437907f4df8f2666ab89a21886a579e (A4 leg)
worktrees (mine): /opt/data/tmp/probe123/p3190_wt (b566d08, created for this unit),
                  /opt/data/tmp/probe123/wt-p3188base (0031a1f)
untouched:        /opt/data/tmp/probe123/wt-p3001 — never entered, never mutated (porcelain 0, HEAD b566d08, checked at start and end)
toolchain: /opt/data/go/bin/go1.23.12, GOROOT=/opt/data/sdk/go1.25.0-stock, GOTOOLCHAIN=local,
           GOFLAGS=-mod=mod, GOCACHE=/opt/data/tmp/probe123/p3190_gocache,
           GOFMT=/opt/data/sdk/go1.23.12/bin/gofmt (2859671 B, present)
research_leg: NONE
unit_cap: 45min (exceeded — the loaded control needed four reps to be a number at all; see F2)

SHAPE none — review only. This unit adds no product code. Every mutant is mine, marker grepped
FROM DISK before the run and 0 FROM DISK after `git checkout b566d08 -- internal/server/relay_sec.go`;
BUILD_RC=0 recorded before every mutant run; both trees porcelain 0 at start and at end.

Binding, checked first:

    $ git -C p3190_wt rev-parse HEAD         b566d08708b7e3dbc3ef5cf65e4aedb857f2c107
    $ git -C p3190_wt status --porcelain | wc -l      0
    $ git -C wt-p3188base rev-parse HEAD     0031a1f6f437907f4df8f2666ab89a21886a579e
    $ git -C wt-p3188base status --porcelain | wc -l  0
    $ GOROOT=... /opt/data/go/bin/go1.23.12 build ./...          BUILD_RC=0
    $ /opt/data/go/bin/go1.23.12 vet ./internal/server            VET_RC=0
    $ /opt/data/sdk/go1.23.12/bin/gofmt -l internal/server/relay_sec.go   (no output) GOFMT_LIST_RC=0

relay_ws.go NOT reformatted and NOT touched — it is not gofmt-clean at b566d08 nor at 8f60907,
inherited, out of scope, left exactly as it was.

---

## S0 — COMMENTS-ONLY: CONFIRMED CHEAPLY, THEN DROPPED

    $ git diff --name-only 8f60907 b566d08
      internal/server/relay_sec.go
    $ git diff --stat 8f60907 b566d08
      1 file changed, 42 insertions(+), 14 deletions(-)
    $ git diff 8f60907 b566d08 -U0 | grep '^[+-]' | grep -v '^[+-][+-]' \
        | grep -vE '^[+-][[:space:]]*//' | wc -l
      NONCOMMENT_COUNT=0

One file, no test file, no logic line. M1 satisfied: a comment edit cannot move a test.

---

## S1 — THE DELETIONS: CONFIRMED, ALL FOUR

Over the committed blob (`git show b566d08:internal/server/relay_sec.go`), count of hits:

    'cells RED'            0
    '37 of 37 GREEN'       0
    '16 of 21'             0
    'mutation that fires'  0

The inverted citation, the base-pin GREEN, both 'fails 16 of 21' occurrences, and the
"That is why M-D ... is the mutation that fires" sentence are all gone. This item HOLDS.

---

## S2 — THE GREP META-CLAIM: WRONG, AND THE LINE IT HITS IS RIGHT

The artefact states that `grep -n 'of 37\|16 of 21\|37 of 37'` over the committed file
"returns nothing". It returns one hit:

    $ git show b566d08:internal/server/relay_sec.go | grep -n 'of 37\|16 of 21\|37 of 37'
      541:	// either: -count=1 quiet over its 37-cell set gave 37 of 37 PASS in one run

I read :541 in its own context rather than reporting the hit:

    540: // The base pin also shows why no count is quoted from the quiet protocol
    541: // either: -count=1 quiet over its 37-cell set gave 37 of 37 PASS in one run
    542: // and 36 PASS with 1 FAIL (TestP3184_DowngradeRaceDropsRecord) in the next.
    543: // Same pin, same command, two answers. A count that moves with nothing
    544: // changed is not a property of the code.

This is not a property claim. It documents the base-pin INSTABILITY, and the two receipts it
names are both on disk and both mine to check:

    q4_BASE_MD_quiet_focus37.log        RUN=37 PASS=37 FAIL=0
    p3188_MD_base_quiet_focus37.log     RUN=37 PASS=36 FAIL=1  --- FAIL: TestP3184_DowngradeRaceDropsRecord
    $ diff <(run-names q4_BASE...) <(run-names p3188_MD_base...)     IDENTICAL_37
    $ diff <(run-names q4_BASE...) <(run-names q4_HEAD...)           37a38 > TestP3187_AbortDropLeavesReplacementRecord

Same pin, same command, same 37 names, two answers, one cell differing. The comment is CORRECT
and the artefact's meta-claim about its own grep is WRONG. Recorded as F3; deliberately NOT
reported as a false positive against the comment.

---

## S3 — M-D QUIET: 38/38 AND 7/8 REPRODUCE (one draw each)

My mutant: the token-guarded drop at relay_sec.go:595 `if s.dropL3SessionOwnedBy(composed, vc) {`
replaced by `if false { // P3190 M-D`, marker on disk 1, BUILD_RC=0 before the run.

    -count=1 QUIET, the 38-cell set (my own -run pattern, 38 names, identical set to the parent's)
      RUN=38 PASS=38 FAIL=0        p3190_MD_focus38_quiet.log        claims 38 of 38  -> REPRODUCES
    -count=8 QUIET, the racing cell alone (TestP3184_DowngradeRaceDropsRecord)
      rep1  RUN=8 PASS=7 FAIL=1    p3190_MD_quiet_c8.log            claims 7 of 8     -> REPRODUCES
      rep2  RUN=8 PASS=6 FAIL=2    p3190v2_MD_quiet_c8_r2.log                         -> 6 of 8
    control, no mutation, -count=8 QUIET, same cell
      RUN=8 PASS=8 FAIL=0          p3190v2_CONTROL_quiet_c8.log

The quiet count is one draw either way. Two of my draws (1 and 2 of 8) do not contradict
"about one run in eight" and do not establish it either; the comment gives the draw it used,
which is what the brief demanded. Not scored as a finding.

Restored: marker 0 FROM DISK, porcelain 0, before the next experiment.

---

## S4 — M-D LOADED vs MY OWN CONTROL: THE SENTENCE IS FALSIFIED

Protocol, identical for control and mutant, verified rather than assumed: cell alone,
-count=8, six busy loops (`while : ; do : ; done`) spawned as real shell processes, load
presence asserted before each run and its absence asserted after.

    LOAD_PROCS=7 (6 loops + the grep line that counts them) before every run
    LOAD_PROCS_AFTER_KILL=1                                   after every run
    foreign_test_procs=0                                      before every run

Method note, because it cost me the first wave: my v1 harness killed load with `jobs -p`, which
reused the previous phase's pid, so loops leaked between steps. Those v1 figures are kept on
disk and NOT used below. v2 spawns and kills by pattern with both counts printed, and every
number in this section is from v2 or from the alternating v1 runs whose LOAD list shows six
fresh pids.

    M-D, loaded, cell alone, -count=8
      rep1 PASS=0/8   p3190_MD_load_c8_r1.log
      rep2 PASS=0/8   p3190_MD_load_c8_r2.log
      rep3 PASS=0/8   p3190v2_MD_load_c8_r3.log
      rep4 PASS=1/8   p3190v2_MD_load_c8_r4.log

    CONTROL, no mutation, same protocol, same pin, same tree
      rep1 PASS=7/8   p3190_CONTROL_load_c8_r1.log
      rep2 PASS=7/8   p3190_CONTROL_load_c8_r2.log
      rep3 PASS=6/8   p3190v2_CONTROL_load_c8_r3.log
      rep4 PASS=7/8   p3190v2_CONTROL_load_c8_r4.log

Two results the comment does not contain.

(a) **The 5-of-8 control does not reproduce.** Four independent controls at this head on this
protocol read 7, 7, 6, 7. The parent's single 5/8 draw is not reproducible here. It is one
draw of a flaky instrument, which is the very thing F2 says — but the comment states 5 of 8 as
if it were the control's value.

(b) **The attribution sentence is false, and the pass counts were the wrong instrument to
test it with.** Decomposing every failing run by WHICH assertion fired
(kinds.py, per-run parse of the three p3182/p3184 assertions):

    assertion kind        M-D loaded (32 runs)        CONTROL loaded (32 runs)
    ORPHANED RECORD /
      LOCKOUT / INVARIANT      28                        0
    NO REGISTERED ROW only      3                        5  (the control's only red)
    PASS                        1                       27

The control's four reds are NO REGISTERED ROW — the registration timing flake. The mutant's
twenty-eight are the ORPHANED RECORD / LOCKOUT invariant, which is the assertion this cell
exists to make, and which the control breaks in ZERO of thirty-two runs. Removing the drop
leaves a record no channel names; that is the mutation's own effect, not window noise. So
"the head figure is not attributable to the mutation" is unsupported as written, and false
about the invariant: the pass count is confounded, the red is not.

What the comment should say is the narrower, true thing: on this protocol the control also
fails, but on a different assertion, so PASS counts must not be compared across the two; the
mutant's invariant break is attributable and the control's is absent.

This is F2 below, and it is the finding the brief warned about: "If the control does not fail
~3 of 8, the 'not attributable' sentence is unsupported and that is a finding." It does not,
and it is.

---

## S5 — M-A, M-E AND THE UNMUTATED CONTROL: ALL THREE REPRODUCE EXACTLY

My own mutants, -count=1 QUIET, the 38-cell set, at b566d08:

    CONTROL, no mutation   RUN=38 PASS=38 FAIL=0    p3190_CONTROL_focus38_quiet.log   claims 38/38  -> REPRODUCES
    M-A  `live := true`    RUN=38 PASS=38 FAIL=0    p3190_MA_focus38_quiet.log        claims 38/38  -> REPRODUCES
    M-E  `live := false`   RUN=38 PASS=21 FAIL=17   p3190_ME_focus38_quiet.log        claims 17 FAIL of 38 -> REPRODUCES

Markers on disk 1 before each run, BUILD_RC=0 before each run, marker 0 FROM DISK and
porcelain 0 after each. The "M-A == unmutated control" identity is confirmed by two runs of my
own, not by inheritance. This item HOLDS as stated.

---

## S6 — THE PROVENANCE OF 21: FALSE, AND IT SHIPS IN THE COMMENT

The comment states, at :549-550:

    // protocol: 17 FAIL of 38. (37 and 21 are the cell sets at 0031a1f; the set
    // HERE is 38, which is how those two numbers used to be wrong.)

The artefact states the same twice: "21 is the 0031a1f set size" (deletion table) and "which is
why 37 and 21 are labelled 0031a1f numbers in the comment".

**21 is not a cell-set size at 0031a1f. It is the PASS count of the 37-cell run the old
citation came from.** The receipt:

    $ mut_M_E_live_forced_false.log (0031a1f, run_mut_e.sh)
      RUN=37  PASS=21  FAIL=16   distinct names = 37
    $ sed -n '/^RUN=/p' run_mut_e.sh
      RUN='TestP3184|TestP3180|TestP3182|TestP3172|TestP3176|TestP3123'      -> 37 cells
    $ q4_BASE_MD_quiet_focus37.log        distinct names = 37   (the 0031a1f focus set)

So "fails 16 of 21" was 16 FAIL read as the numerator of 21 PASS, out of 37. The repair
replaced the number correctly (17 FAIL of 38 at head) and then attached a FALSE explanation to
the old one. Twenty-one does exist as a cell-set size at 0031a1f — for a DIFFERENT protocol
(the five-pattern set M_F/M_G used, 21 names) — which is why the error is plausible and why it
survived review: the false claim is adjacent to a true one.

That is the exact defect class this unit exists to remove. The number was explained rather than
measured, in the comment written to stop numbers being explained rather than measured. F1.

---

## S7 — SUITE: BOTH DIRECTIONS, MY OWN, ALONE, SEQUENTIAL

`ps -eo args | grep -c '[.]test'` = 0 before each leg; load processes 1 (the grep itself);
legs strictly sequential with a 20s gap; background; `-count=1 -timeout 1200s -v`.

    HEAD b566d08   RUN 884  PASS 748  FAIL 14  SKIP 3   507.885s  rc=1   p3190_SUITE_head.log
    BASE 0031a1f   RUN 883  PASS 750  FAIL 11  SKIP 3   390.716s  rc=1   p3190_SUITE_base.log

RUN and SKIP are exact at both pins. The FAIL count at head is 14, not the 11 the brief expects
and not the 11 P31-89 booked. Three reds appear in my head leg that are green in my base leg
and green in P31-89's head leg at the same sha:

    TestP3172_ReconnectAfterCloseStillWorks    head FAIL (timed out after 5s waiting for the first channel's registration)
    TestP3176_MatchingNameStillNegotiates      head FAIL (timed out after 10s waiting for the matched peer's registration)
    TestP3182_BystanderRecordSurvivesRefusal   head FAIL (LOCKOUT: honest peer could not take "p3180-proven-x")

Re-run at BOTH pins, alone, -count=3, same cells:

    head  RUN=9 PASS=9 FAIL=0    p3190_r3_head.log
    base  RUN=9 PASS=9 FAIL=0    p3190_r3_base.log

and in P31-89's own head leg at b566d08 all three read PASS. So these are suite-load window
flakes, not a movement of the code: the changed file's own family going red in a shared window
is exactly what the brief says is NOT an attribution, and I am not claiming one. What I am
recording is the honest form of the claim: **the head FAIL count did not reproduce — my draw is
14, and the three extra names are green at both pins when run alone.** The brief's
"if RUN/SKIP move, something else moved" test passes: RUN/SKIP are identical; only drawn
verdicts moved, which is F2 again.

NEW / DROPPED against /opt/data/tmp/probe123/P31/BASELINE_NAMES_487ca5e.txt (12 names):

    DROPPED head: none      DROPPED base: none        (all 12 execute in both legs)
    NEW (claim):  none — every failing name in my head leg also fails in my base leg
                  except the three above, which are green at both pins on re-run

One definitional note: P31-89 and its parent record "DROPPED TestP1512CleanupDropsChannelsMuBeforeRelayMu".
In my legs it is present and PASSES in both (`--- PASS: TestP1512CleanupDropsChannelsMuBeforeRelayMu`).
"DROPPED" in those artefacts therefore means "no longer failing", not "absent from the run set".
Recorded so the next unit does not read a dropped needle as a missing cell.

---

## S8 — RECEIPTS (all mine, /opt/data/tmp/probe123/p3190_logs/ unless noted)

    p3190_MD_focus38_quiet.log        RUN=38 PASS=38 FAIL=0    M-D, -count=1 quiet, 38-cell set
    p3190_MD_quiet_c8.log             RUN=8  PASS=7  FAIL=1    M-D, -count=8 quiet, cell alone
    p3190v2_MD_quiet_c8_r2.log        RUN=8  PASS=6  FAIL=2    same, rep2
    p3190v2_CONTROL_quiet_c8.log      RUN=8  PASS=8  FAIL=0    CONTROL quiet
    p3190_MD_load_c8_r1.log           RUN=8  PASS=0  FAIL=8    M-D loaded (6 invariant, 2 NOROW-only)
    p3190_MD_load_c8_r2.log           RUN=8  PASS=0  FAIL=8    M-D loaded
    p3190v2_MD_load_c8_r3.log         RUN=8  PASS=0  FAIL=8    M-D loaded
    p3190v2_MD_load_c8_r4.log         RUN=8  PASS=1  FAIL=7    M-D loaded
    p3190_CONTROL_load_c8_r1.log      RUN=8  PASS=7  FAIL=1    CONTROL loaded, red = NO REGISTERED ROW
    p3190_CONTROL_load_c8_r2.log      RUN=8  PASS=7  FAIL=1    CONTROL loaded, red = NO REGISTERED ROW
    p3190v2_CONTROL_load_c8_r3.log    RUN=8  PASS=6  FAIL=2    CONTROL loaded, both reds NO REGISTERED ROW
    p3190v2_CONTROL_load_c8_r4.log    RUN=8  PASS=7  FAIL=1    CONTROL loaded, red = NO REGISTERED ROW
    p3190_BASE_CONTROL_load_c8.log    RUN=8  PASS=7  FAIL=1    CONTROL @0031a1f loaded
    p3190_BASE_MD_load_c8.log         RUN=8  PASS=1  FAIL=7    M-D @0031a1f loaded (claims 0,1,1 of 8: inside band)
    p3190_CONTROL_focus38_quiet.log   RUN=38 PASS=38 FAIL=0    CONTROL, -count=1 quiet, 38-cell set
    p3190_MA_focus38_quiet.log        RUN=38 PASS=38 FAIL=0    M-A `live := true`
    p3190_ME_focus38_quiet.log        RUN=38 PASS=21 FAIL=17   M-E `live := false`
    p3190_SUITE_head.log              884/748/14/3  507.885s    b566d08
    p3190_SUITE_base.log              883/750/11/3  390.716s    0031a1f
    p3190_r3_head.log                 RUN=9 PASS=9 FAIL=0      three head-only reds, alone, -count=3
    p3190_r3_base.log                 RUN=9 PASS=9 FAIL=0      same, base
    kinds.py / fencecmp.py / fence2b.py / prov21.py  the decompositions quoted above

Pre-existing receipts I re-checked rather than inherited (P31-88's, /opt/data/tmp/probe123/p3188_logs/):
q4_BASE_MD_quiet_focus37 (37/37), p3188_MD_base_quiet_focus37 (36/1, same 37 names),
q4_HEAD_MD_quiet_focus38 (38/38, identical name set to my 38), p3188_ME_head_focus (21/17),
p3186_logs/mut_M_E_live_forced_false (RUN=37 PASS=21 FAIL=16 — the provenance of "21").

Artefact quotes verified mechanically, not by eye: the 72-line fenced block equals
`git show b566d08:internal/server/relay_sec.go` lines 517-588, 72 of 72; the 5-line liveness
block equals lines 601-605, 5 of 5. Both IDENTICAL. The committed quotes are not edited prose.

---

## NEMESIS GATE — hostile attacks, recorded

1. **"The 7/8 is just the parent's number you re-quoted."** Answered by running it: my own
   mutant, my own tree, my own log, PASS=7/8 (and a second draw at 6/8 that the parent does not
   have). E1.
2. **"Your control is not the parent's protocol, so the 5/8 discrepancy is your harness."**
   Partly true and stated as such: my harness is not bit-identical to theirs, which is why I ran
   four controls instead of one and why I do not claim their 5/8 is impossible — I claim it does
   not reproduce here and that the attribution sentence fails on assertion KIND, which no
   protocol difference can rescue: their own control log shows the same NOROW reds.
3. **"The 21 provenance is a nitpick; 21 does appear as a cell set."** Attacked and it survives
   as a finding: 21 is a cell set only for a DIFFERENT -run pattern (M_F/M_G, 21 names), while
   the run whose FAIL=16 produced the old citation is 37 cells. The comment states 21 is the
   0031a1f set for the same citation, which is false. E1/E2 both.
4. **"The three extra suite reds mean the comments touched something."** Falsified: NONCOMMENT_COUNT=0,
   one file, and all three are green at both pins on -count=3 alone and green in P31-89's head leg.
5. **"You softened F1/F2 to close the chain"** — the opposite risk. Both are real and both are
   enumerated below with the exact sentence and the exact line.

Drift check, triple loop: request-drift — the brief asked for re-derivation plus a control of my
own, and every scored item has one; implementation-drift — the graded object is the comment text
at b566d08 and every finding quotes that text at a line number I read from the blob, not from the
artefact; verification-drift — the parent's 5/8 and P31-89's 11-fail head count were both
re-derived rather than echoed, and where I could not reproduce them I said so.

---

## FINDINGS

**F1 — BLOCKING. The shipped provenance of "21" is false.**
relay_sec.go:549-550 states "(37 and 21 are the cell sets at 0031a1f ...)". 21 is not a cell-set
size at 0031a1f; it is the PASS count of the 37-cell M-E run the old citation came from
(RUN=37 PASS=21 FAIL=16, distinct=37). A true-but-unrelated 21-cell set exists for a different
-run pattern, which is why the claim reads plausibly. Fix: delete the parenthetical and state
what 16 and 21 actually were — "16 of 21" was 16 FAIL and 21 PASS out of 37 — or drop the
explanation entirely and keep only "17 FAIL of 38 at this pin".

**F2 — BLOCKING. "the head figure is not attributable to the mutation" is false, and the
control figure it rests on does not reproduce.**
relay_sec.go:532-536. My four controls on the stated protocol read 7, 7, 6, 7 of 8 — not 5 of 8.
Decomposed by assertion: the control's reds are NO REGISTERED ROW (4 of 32 runs) and it breaks
the orphan/lockout invariant in 0 of 32; the mutant breaks that invariant in 28 of 32. The
mutation's effect is attributable; the PASS count is what is confounded. Fix: replace the
sentence with the assertion-level statement (control fails a different assertion; counts are not
comparable across the two; the invariant red is the mutation's own), and either re-measure or
un-state 5 of 8.

**F3 — RECORD DEFECT (artefact, not code). The grep meta-claim is false.**
P31-89_PROSE.md:57-58 says the grep "returns nothing"; it returns relay_sec.go:541, which is
CORRECT in context (documents the base-pin instability, both receipts on disk, identical 37-name
sets). The comment stands; the artefact's claim about its own grep does not. Fix: append a dated
correction to the artefact; do not touch the comment.

**Not findings, explicitly:** the quiet 7/8 (one draw, protocol stated); the M-D base-pin band
0,1,1 of 8 (my 1/8 sits inside it); the head FAIL count of 14 (window noise, three names green
at both pins alone); relay_ws.go gofmt state (inherited).

---

## OPEN ITEMS

1. **F2 is the sixth unit on the same instrument.** A cell whose control reds on one assertion
   and whose mutant reds on another cannot be summarised by a PASS count at all. Any future M-D
   figure should be reported as (PASS, invariant-breaks, registration-flakes), not as n of 8.
2. P31-89's artefact carries a false claim about its own verification (F3) and has been committed
   in that state (hermes_router 7b518bf) — the parent should append the correction rather than
   let the next unit rediscover it.
3. Policy, untouched and undecided by me after thirteen units: blind carry-under-`require`;
   A3 cleartext identity-selection under agent-sec OFF. Both belong to the requester.
4. No push (branch 12 commits ahead of origin). P31-17 untouched. wt-p3001 never entered.

---

## Unit state — not pushed, not closed by me

    HEAD b566d08708b7e3dbc3ef5cf65e4aedb857f2c107   graded object, unchanged by this unit
    my tree p3190_wt porcelain 0                    wt-p3001 porcelain 0
    mutants restored FROM DISK (marker 0) before every subsequent run
    pushed: no      armed/closed: no      policy questions decided: no

reviewed_by: reviewer=p3189-prose-gate
verdict: FIX-FIRST — the deletions hold, the quiet 38/38 and 7/8 hold, M-A 38/38 and M-E 17 FAIL
         of 38 hold exactly, and the control reproduces at base. But the replacement provenance
         for "21" is false in the shipped comment (F1) and the "not attributable" sentence is
         falsified by a control of my own whose reds are a different assertion (F2). Both are
         prose defects of exactly the class this unit exists to remove; neither touches logic.
verdict_sha_of_head: b566d08708b7e3dbc3ef5cf65e4aedb857f2c107
