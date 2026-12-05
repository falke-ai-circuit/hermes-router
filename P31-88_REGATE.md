VERDICT FIX-FIRST /opt/data/tmp/probe123/P31/P31-88_REGATE.md 8f609070f536f8171714adc0bf5496a7146a11d7 884 RUN / 750 PASS / 12 FAIL / 3 SKIP (head) vs 883 / 749 / 12 / 3 (base)

# P31-88 — independent gate of 8f60907 (P31-87)
# The code change holds. The sentence this unit exists to write still does not match its own pin.

owner: reviewer=p3187-independent
unit: P31-88 — independent gate of 8f609070f536f8171714adc0bf5496a7146a11d7, base 0031a1f, branch
      p30-01/topology-identity. P31-87 authored AND measured its own unit and said so
      (`reviewed_by: (pending — authored and measured by coder...)`); its verdict word
      `FIX-LANDED` is outside the legal set. Hence this unit.
reviewed: 8f609070f536f8171714adc0bf5496a7146a11d7
base:     0031a1f6f437907f4df8f2666ab89a21886a579e
worktrees (mine): /opt/data/tmp/probe123/wt-p3188 (8f60907), /opt/data/tmp/probe123/wt-p3188base (0031a1f)
untouched:        /opt/data/tmp/probe123/wt-p3001 (never entered for source or for a run)
toolchain: /opt/data/go/bin/go1.23.12, GOROOT=/opt/data/sdk/go1.25.0-stock, GOTOOLCHAIN=local,
           GOFLAGS=-mod=mod, GOFMT=/opt/data/sdk/go1.23.12/bin/gofmt (2859671 B, confirmed present)
research_leg: NONE
unit_cap: 45min

SHAPE none — review only. This unit adds no product code. Every mutant is mine, built before
being run, marker grepped FROM DISK before the run and 0 FROM DISK after
`git checkout <sha> -- <path>`; both trees porcelain 0 at start and end.

Binding, re-derived rather than inherited:

    $ git -C wt-p3188 rev-parse HEAD                     8f609070f536f8171714adc0bf5496a7146a11d7
    $ git -C wt-p3188base rev-parse HEAD                 0031a1f6f437907f4df8f2666ab89a21886a579e
    $ git -C wt-p3188 merge-base --is-ancestor 0031a1f HEAD ; echo rc=$?     rc=0
    $ git -C wt-p3188 status --porcelain | wc -l                             0
    $ git -C wt-p3188 diff --stat 0031a1f 8f60907
      internal/server/p3187_abort_drop_token_test.go | 105 +++++
      internal/server/relay_sec.go                   | 103 +++++-----
      internal/server/relay_ws.go                    |  54 +++----
      3 files changed, 179 insertions(+), 83 deletions(-)

Build and vet at the graded head, in my tree:

    $ /opt/data/go/bin/go1.23.12 build ./...        BUILD_RC=0
    $ /opt/data/go/bin/go1.23.12 vet ./internal/server   VET_RC=0
    $ /opt/data/sdk/go1.23.12/bin/gofmt -l relay_sec.go p3187_abort_drop_token_test.go   (no output)
    $ /opt/data/sdk/go1.23.12/bin/gofmt -l internal/server/relay_ws.go   internal/server/relay_ws.go

relay_ws.go is not gofmt-clean at 8f60907 and was not at 0031a1f either: inherited, not scored
(P31-86 finding 5 already recorded it).

---

## Q1 — IS THE DELETION SAFE? WHICH DELETED PATH RESCUED THE PARENT'S 2 OF 8?
### Answer: neither. The 2 does not replicate, and the control cannot support the question.

The parent's premise is base M-D 2/8 PASS vs head M-D 0/8 PASS, read as "the deleted paths caught
2 cases once the drop was gone". I built the two mutants the brief asks for, at head, to the same
protocol as the parent's run (cell alone, -count=8, 6 busy loops), plus the control that run never
had:

    M-D          drop -> `if false` at relay_sec.go:595           HEAD  PASS 1/8   PASS 2/8 (rep2)
    M-D + X2     + the deleted `live==false` branch restored      HEAD  PASS 1/8   PASS 0/8 (rep2)
    M-D + X3     + the deleted funnel capture+drop restored       HEAD  PASS 0/8   PASS 1/8 (rep2)
    CONTROL      no mutation at all, same protocol                HEAD  PASS 5/8
    CONTROL      no mutation at all, same protocol                BASE  PASS 7/8
    M-D                                                           BASE  PASS 0/8, 1/8, 1/8 (3 reps)

So: X2 rescues nothing, X3 rescues nothing, and both sit inside the M-D band (0-2 of 8) while the
UNMUTATED control already fails 3 of 8 at head. Remove the drop and the cell reds ~6 of 8; remove
nothing and it reds ~3 of 8. An 8-sample draw of a cell that flips a third of the time without any
mutation cannot resolve a 2-cell difference — and the parent's "2 at base" is one draw: my three
base reps read 0, 1, 1.

What I can state, and what the chain should carry:

- The deletion removes no path that any cell can observe. The two deleted constructs were REDUNDANT
  while the drop worked (P31-87's own reading) and are not BACKSTOPS once it is gone — nothing a
  mutant can restore changes the outcome.
- The parent's "rescued 2 of 8" is not a measurement of the code. It is a draw of a noisy process,
  and the noise is present with no mutation at all. The parent said it could not pin the rescue and
  would not guess; the pin lands on "no rescue exists to pin".

That is a stricter result than the brief anticipated, and it is the one the evidence supports. It
also means the close's explanation ("redundant while the drop worked, not inert") is right by
accident: they were neither inert nor a backstop — they were unobservable, and remain unobservable
when restored.

### Q2 — THE LOAD CAVEAT: WHICH NUMBER DOES THE CHAIN CARRY?

Neither of the two on offer. Measured as a function of load, at head, cell alone:

    -count=1  QUIET   PASS 1/1     mutant indistinguishable from the code
    -count=8  QUIET   PASS 7/8     the mutation costs ~1 in 8
    -count=1  LOADED  PASS 0/1
    -count=8  LOADED  PASS 1/8, 2/8

and at base, quiet, focus set, TWO runs of the identical protocol:

    37 cells, M-D, -count=1 quiet     run A: 36 PASS / 1 FAIL      run B: 37 PASS / 0 FAIL

The same mutation, same pin, same command, two answers. That is the number that settles it: 38/38
GREEN at head with the drop removed entirely (`q4_HEAD_MD_quiet_focus38`). "36/37 RED" is not a
property of the code — it is not even stable as a property of the protocol at -count=1.

DECISION CARRIED: no "N of 8" and no cell-count appears as a claim about the code. The mutant's
behaviour is stated as: invisible at -count=1; ~1 cell at -count=8 quiet; ~6 of 8 under 6 busy
loops, against a control of ~3 of 8. F2 implicates the mutation protocol itself, as the brief
suspected: any M-D figure quoted from a loaded cell-alone run is confounded by a control that
fails a third of the time.

---

## Q2b — THE NEW CELL BITES, AND ONLY IT
### HOLD. This is the one acceptance item that is clean.

M-C (mine): `dropL3SessionOwnedBy(composed, vc)` -> `dropL3Session(composed)` at relay_sec.go:595,
marker on disk = 1, BUILD_RC=0 before the run, so a red CELL and not a build break:

    $ grep -c 'P3188' internal/server/relay_sec.go            1
    $ go build ./internal/server                               BUILD_RC=0
    $ -count=1 -run 'TestP3184|TestP3180|TestP3182|TestP3172|TestP3176|TestP3123|TestP3187' -v
      RUN=38 PASS=37 FAIL=1
      --- FAIL: TestP3187_AbortDropLeavesReplacementRecord
    restored: marker=0 FROM DISK, porcelain=0, control run 38/38 PASS

Exactly one cell moves, and it is the new one. P31-86's finding 3 — the :594 ownership token was
proven by nothing — is closed by a cell that reds when the token is removed. The M-C red quoted in
P31-87 §4 reproduces verbatim in my tree.

---

## Q3 — DOES THE COMMENT MATCH THE CODE?
### FAIL. All three cited numbers are pin-shifted, and one is falsified outright.

The shipped comment at relay_sec.go:522-525 says:

    //   M-D  drop replaced by `if false`                -> 36 of 37 cells RED.
    //   M-A  `live := true`, the liveness reach removed -> 37 of 37 GREEN.

and at :548 "M-E (`live := false`)".

Re-derived at the pin the comment LIVES at (8f60907, where the set is 38 cells, not 37 and not 21):

| citation | comment says | my measurement at 8f60907 | verdict |
|---|---|---|---|
| M-D  | 36 of 37 cells RED | **38 of 38 GREEN** (-count=1 quiet) | **falsified** |
| M-A  | 37 of 37 GREEN     | 38 of 38 GREEN             | right answer, wrong set |
| M-E  | fails 16 of 21     | 17 FAIL / 21 PASS of 38    | right numerator, wrong denominator |
| grep 'bracketed against release' / 'belt, not the brace' | nothing | no output, GREP_RC=1 | confirmed |

"36 of 37 cells RED" reads as 36 red cells; the truth at every pin is ONE red cell
(TestP3184_DowngradeRaceDropsRecord) out of 37 or 38, and at -count=1 quiet at head it is ZERO.
The sentence is false in the comment that exists because a previous sentence was false. That is
P31-86 finding 1 one level down, and it is exactly the failure mode this chain keeps paying for.

Contributing cause, stated so the fix is not cosmetic: 21 and 37 are the cell sets at 0031a1f, and
the comment was written at a head whose set is 38. The numbers travelled with the prose.

---

## Q4 — THE FUNNEL: WHAT IS `abortedOK`, IS IT REACHED, SHOULD IT HAVE BEEN DELETED?

It is a rename, not a reshape. At 8f60907:

    var abortedOK bool
    if ok && vc != nil { vc.abort(); abortedOK = true }
    session.channelsMu.Unlock()
    if !abortedOK { return }

`!abortedOK` is `!(ok && vc != nil)`, which is `!ok || vc == nil` — the exact predicate it replaced.
The DROP that used to sit inside that block is deleted; the predicate around it was only renamed.

Proved rather than argued, with a mutant of my own (X4) that restores the pre-P31-87 form:

    $ X4: `if !ok || vc == nil {` restored, marker on disk=1, BUILD_RC=0
      RUN=38 PASS=38 FAIL=0
    restored: marker=0, porcelain=0

Reached: yes — the block runs on every refusal that finds a live entry. My control run logs 21
`refused channel ... released (agent "")` lines on one focused pass, and every one of them sets
abortedOK=true. No cell can distinguish the two spellings because there is nothing to distinguish.

Was deleting the right call: yes, and it was the DROP that had to go, not the predicate. P31-86's
M-B (37/37 GREEN with the funnel drop disabled) said the drop could not lie across the brace; the
capture is written only on `!aborted` while this function has already aborted, so `abandoned` is
always "". No cell could ever have failed if it were deleted — which P31-87 verified by grep
(`abandoned` count 0 in relay_ws.go). The remaining rename is behaviour-neutral and needs no cell.

---

## Q5 — SUITE, BOTH DIRECTIONS, MY OWN RUNS, ALONE

Zero foreign test processes before each leg (`ps -eo args | grep -c '[.]test'` = 0). Legs
sequential, never overlapping.

    HEAD 8f60907  go test ./internal/server -count=1 -timeout 1200s -v
                  884 RUN / 750 PASS / 12 FAIL / 3 SKIP   rc=1   473s
    BASE 0031a1f  same command
                  883 RUN / 749 PASS / 12 FAIL / 3 SKIP   rc=1   396s

Names against /opt/data/tmp/probe123/P31/BASELINE_NAMES_487ca5e.txt (12 names):

    NEW at head    : TestP3182_SeqFaultUnregisteredDropsRecord
    NEW at base    : TestP3144_CycleQuiescesWithOneApplyPerNode
    DROPPED at head: TestP1512CleanupDropsChannelsMuBeforeRelayMu   (PASSED in this run)
    DROPPED at base: TestP1512CleanupDropsChannelsMuBeforeRelayMu   (PASSED in this run)

Neither NEW name is attributable to the commit — both re-run at BOTH pins, alone, -count=3, per the
chain's own rule that a red contradicting a green is re-run before it becomes a claim:

    TestP3182_SeqFaultUnregisteredDropsRecord  head 3/3 PASS   base 3/3 PASS
    TestP3144_CycleQuiescesWithOneApplyPerNode  head 3/3 PASS   base 2/3 PASS

Both are load flakes present at both pins; the P3144 one even at the base. NEW is therefore EMPTY
as a claim about this commit, and I do not claim zero-new as a property.

The parent's counts reconcile with mine under a differing base pin, which is worth one line because
it is the one place the two tallies disagree without either being wrong: P31-87's base leg ran
7fad2d9 (881/748/11/3), mine ran 0031a1f (883/749/12/3). The two P3184 cells exist only at 0031a1f:
+2 RUN, of which one passes and one is TestP3184_DowngradeRaceDropsRecord in the baseline failure
set — +1 PASS, +1 FAIL. 881+2=883, 748+1=749, 11+1=12. Exact.

---

## RECORD DEFECT CONFIRMED (not fixed, per instruction)

The P31-87 Receipts block cites the two M-D logs as
/opt/data/tmp/probe123/p3187_A4_head_MD.log and ..._wt-p3187base_MD.log. Checked as written:

    ABSENT  p3187_A4_head_MD.log
    ABSENT  p3187_A4_wt-p3187base_MD.log
    PRESENT /tmp/p3187_A4_head_MD.log          PASS=0 FAIL=8
    PRESENT /tmp/p3187_A4_wt-p3187base_MD.log  PASS=2 FAIL=6

The evidence exists at /tmp and carries the tallies the artefact quotes. Path error, not
fabrication. The other six receipts resolve as written (suite head final, suite base, focus head,
focus ME, MC new, focus restored — all present, byte sizes checked).

---

## GATES

- G-USE-DONT-READ: RECIPIENT EXPERIENCE: I ran the deliverable — every mutant built before it ran
  (BUILD_RC=0 recorded pre-run), 30 test invocations in my own trees across both pins, plus a
  control the author never ran.
- G-SHAPE-FINDING: SHAPE none (review only; no product code added).
- G-NEMESIS-GATE: hostile attacks recorded — (1) M-D quiet at head falsifies the comment's own
  number; (2) X2/X3 fail to restore the parent's rescue; (3) the unmutated control fails 3/8, which
  destroys any "N of 8" claim; (4) X4 shows the funnel "transform" is a rename; (5) M-C confirms
  the new cell bites. Zero unaddressed.
- G-MATERIALITY-TIER: M1 = the comment's citations, the new cell's bite, suite NEW/DROPPED, the
  rescue question — all full live checks. M2 = gofmt/porcelain/ancestry. M3 = relay_ws.go
  indentation, inherited, zero tokens spent.
- G-EVIDENCE-REQUIRED: every load-bearing claim below is E1/E2 from my own runs; log paths given.
- Policy questions NOT decided: blind carry-under-`require`; A3 cleartext identity-selection under
  agent-sec OFF.

## FINDINGS (numbered; review only, none applied)

1. **The comment's M-D citation is false at its own pin.** "36 of 37 cells RED" vs measured 38/38
   GREEN at -count=1 quiet and one red cell at -count=8 — and the same protocol at base gives 36/37
   in one run and 37/37 in the next. Fix: state the mutant as load-dependent with both protocols and
   drop the cell count, or cite the count with its protocol and pin attached.
2. **The M-A and M-E numbers are base-pin numbers in a head comment.** 37 and 21 are the 0031a1f
   sets; at 8f60907 the set is 38 (M-A 38/38 GREEN, M-E 17 FAIL of 38). Fix: re-measure at the pin
   the comment lives at, or label them as measured at 0031a1f.
3. **The "redundant backstop" story does not survive a control.** X2 and X3 restore nothing; the
   parent's base 2/8 vs head 0/8 sits inside a band where the UNMUTATED cell passes 5/8 at head.
   The deletion is still safe — that is the strong result — but the reason given for it is not a
   measurement. Fix: replace the rescue narrative with the control-relative statement.

What HOLDS, and it is most of the unit: the two dead constructs are gone and their removal is
behaviourally invisible (X4, greps, 38/38); the new token cell bites and only it (M-C); the funnel
drop's deletion was correct and its predicate rename is equivalence-preserving; the suite shows no
NEW name attributable to the commit; the code change itself is safe. What does not hold is the
prose — again — and this unit's entire deliverable was the prose.

### Receipts (mine, all under /opt/data/tmp/probe123/p3188_logs/)

    p3188_SUITE_head.log                 884/750/12/3  473s rc=1
    p3188_SUITE_base.log                 883/749/12/3  396s rc=1
    p3188_MD_head_quiet_c1.log           1/1 PASS          (M-D invisible at -count=1)
    p3188_MD_head_quiet_c8.log           7/8 PASS
    p3188_MD_head_load_c1.log            0/1 PASS
    p3188_MD_head_load_c8.log            1/8 PASS
    q_HEAD_MD_load_c8_rep2.log           2/8 PASS
    p3188_MD_head_load_c8.log / q_HEAD_control_load_c8.log    M-D 1/8  vs  CONTROL 5/8
    q_BASE_control_load_c8.log           7/8 PASS
    p3188_MD_base_load_c8.log            0/8 PASS
    q_BASE_MD_load_c8_rep2.log           1/8 PASS
    q_BASE_MD_load_c8_rep3.log           1/8 PASS
    p3188_MD_X2_head_load_c8.log         1/8 PASS   (liveness branch restored)
    q_HEAD_MD_X2_load_c8_rep2.log        0/8 PASS
    p3188_MD_X3_head_load_c8.log         0/8 PASS   (funnel drop restored)
    q_HEAD_MD_X3_load_c8_rep2.log        1/8 PASS
    p3188_MD_BF_base_load_c8.log         1/8 PASS   (base, funnel drop disabled)
    q4_HEAD_MD_quiet_focus38.log         38/38 PASS  (M-D at head, quiet: 0 red)
    q4_BASE_MD_quiet_focus37.log         37/37 PASS  (M-D at base, quiet: 0 red)
    p3188_MD_base_quiet_focus37.log      36/37 PASS  (same protocol, 1 red — the instability)
    p3188_MA_head_focus.log              38/38 GREEN
    p3188_ME_head_focus.log              21 PASS / 17 FAIL of 38
    p3188_MC_head_focus.log              37/38, only TestP3187 red
    q_X4_head_focus_quiet.log            38/38 PASS  (predicate restored: no change)
    p3188_control_head_focus.log         38/38 PASS
    q_head_new_P3182SeqFault.log, q_base_new_P3182SeqFault.log, q_base_new_P3144Cycle.log, q_head_new_P3144Cycle.log

reviewed_by: reviewer=p3187-independent
verdict: FIX-FIRST
verdict_sha_of_head: 8f609070f536f8171714adc0bf5496a7146a11d7
