# P31-89 — the three inverted/pin-shifted mutation citations, corrected

unit: P31-89 (owner coder)
commit: b566d08708b7e3dbc3ef5cf65e4aedb857f2c107
base graded by P31-88: 8f609070f536f8171714adc0bf5496a7146a11d7
base pin for the A4 comparison: 0031a1f6f437907f4df8f2666ab89a21886a579e
repo: /opt/data/tmp/probe123/wt-p3001 (branch p30-01/topology-identity)
files changed: internal/server/relay_sec.go — comments only. `git diff --stat 8f60907 b566d08`
reports 1 file changed, 42 insertions(+), 14 deletions(-); no test file, no logic line.

This unit is prose. It re-derives three citations, writes the true ones with pin and
protocol attached, and deletes the numbers that could not be supported.

---

## A1 — build, vet, gofmt

    $ GOROOT=/opt/data/sdk/go1.25.0-stock GOTOOLCHAIN=local GOFLAGS=-mod=mod \
      /opt/data/go/bin/go1.23.12 build ./...
    BUILD_RC=0
    $ /opt/data/go/bin/go1.23.12 vet ./internal/server
    VET_RC=0
    $ /opt/data/sdk/go1.23.12/bin/gofmt -l internal/server/relay_sec.go
    (no output)   GOFMT_LIST_RC=0

`relay_ws.go` was NOT reformatted and NOT touched: `git diff --name-only 8f60907 b566d08`
prints `internal/server/relay_sec.go` and nothing else. The inherited indentation in
relay_ws.go is out of scope and left exactly as it was.

---

## A3 — what was deleted, and what replaced it

### Deleted (each with the reason it cannot be kept)

| deleted text | where | why it is gone |
|---|---|---|
| `M-D  drop replaced by 'if false'  -> 36 of 37 cells RED.` | :522 | POLARITY INVERSION. 36 is the PASS count of `p3188_MD_base_quiet_focus37.log` (PASS=36 FAIL=1); the run's red count is ONE cell, `TestP3184_DowngradeRaceDropsRecord`. As written it claims the suite goes red when the drop is removed; at the pin the comment lives at, removing the drop turns nothing red in a quiet pass. |
| `M-A  'live := true' ... -> 37 of 37 GREEN.` | :525 | 37 is the cell-set size at 0031a1f. At 8f60907 the set is 38 and M-A measures 38/38. Right answer, wrong denominator — a base-pin number carried into a head comment. |
| `M-E ... fails 16 of 21` | :548 | Right numerator, wrong denominator: at 8f60907 it is 17 FAIL of 38. 21 is the 0031a1f set size. |
| `M-E ... fails 16 of 21` (second occurrence) | :576 | same citation, same defect, repeated inside the liveness block. |
| `That is why M-D (drop disabled) is the mutation that fires and why nothing distinguishes the two paths by behaviour.` | :543 | "the mutation that fires" is the claim the inverted number existed to support. M-D does not fire reliably at all; the sentence now says the opposite of what was true and is replaced by the unobservable-difference statement. |

### Written (every number carries its pin and its protocol; every loaded number carries its control)

    M-D — this drop replaced by `if false` — at 8f60907:
      -count=1, quiet, the focused 38-cell set   -> 38 of 38 PASS
      -count=8, quiet, the racing cell alone     -> 7 of 8 runs PASS
    under load (6 busy loops, that cell alone, -count=8): 1 of 8 and 2 of 8 PASS
      control, same protocol, NO mutation at this head:    5 of 8 PASS
      -> not attributable to the mutation
    at 0031a1f: control 7 of 8; mutant 0, 1, 1 of 8      -> separates only here
    base quiet -count=1, 37-cell set: 37/37 once, then 36 PASS + 1 FAIL (same command)
    M-A at 8f60907, -count=1 quiet, 38-cell set: 38 of 38 PASS (== unmutated control)
    M-E at 8f60907, same protocol:              17 FAIL of 38

No bare cell count survives anywhere in the comment. `grep -n 'of 37\|16 of 21\|37 of 37'`
over the committed file returns nothing.

Every figure above was read off runs that already existed at 8f60907 / 0031a1f. Nothing was
re-measured for this unit and no protocol was invented: the receipts are listed in A4b.

---

## A2 — the rewritten comment, quoted in full from the committed blob

Verified mechanically, not by eye: the fenced block below compares equal to
`git show b566d08:internal/server/relay_sec.go` lines 517-588, 72 of 72 lines.

`git show b566d08:internal/server/relay_sec.go | sed -n '517,588p'`:

```
	// P31-87, citations corrected by P31-89 — WHAT IS MEASURED HERE, NOT WHAT
	// WAS ASSUMED.
	//
	// The property rests on the un-gated, token-guarded drop below. That is the
	// MECHANISM, read from the code. What the mutants measure is how far its
	// removal is OBSERVABLE, and that turns out to depend entirely on the
	// protocol, so every figure below carries its pin and its protocol and every
	// loaded figure carries its control beside it.
	//
	// M-D — this drop replaced by `if false` — at 8f60907:
	//
	//   -count=1, quiet, the focused 38-cell set   -> 38 of 38 PASS
	//   -count=8, quiet, the racing cell alone     -> 7 of 8 runs PASS
	//
	// So the mutation is invisible when the machine is idle: it costs about one
	// run in eight of the single cell that races, and nothing at all in one pass
	// of the set. Under load (6 busy loops, that cell alone, -count=8) it gave 1
	// of 8 and 2 of 8 PASS — which is only readable against the control: the
	// UNMUTATED code passes 5 of 8 on that protocol at this head, so the head
	// figure is not attributable to the mutation. The mutant separates from its
	// control only at 0031a1f, where the control passes 7 of 8 and three runs of
	// the mutant gave 0, 1 and 1 of 8.
	//
	// The base pin also shows why no count is quoted from the quiet protocol
	// either: -count=1 quiet over its 37-cell set gave 37 of 37 PASS in one run
	// and 36 PASS with 1 FAIL (TestP3184_DowngradeRaceDropsRecord) in the next.
	// Same pin, same command, two answers. A count that moves with nothing
	// changed is not a property of the code.
	//
	// M-A — `live := true`, the liveness reach removed — at 8f60907, -count=1,
	// quiet, over that same 38-cell set: 38 of 38 PASS, identical to the
	// unmutated control run of the set. M-E — `live := false` — same pin and
	// protocol: 17 FAIL of 38. (37 and 21 are the cell sets at 0031a1f; the set
	// HERE is 38, which is how those two numbers used to be wrong.)
	//
	// M-A is the correction this comment exists for. The earlier text said the
	// residual race was "closed by BRACKETING the funnel" and narrated two
	// orders. Read the teardown sites: the ones that can meet a mid-exchange
	// channel all reach vc.abort() — channel_close, link loss, the refusal
	// funnel — and the revoke sweep skips a channel with no name, which is
	// exactly a channel mid-exchange. Two of those sites delete the map entry
	// FIRST and abort after (channel_close at relay_ws.go:1610 then :1618; the
	// funnel deletes, then aborts under the same channelsMu hold), so the order
	// is not "abort always wins the sample". What that means is stated exactly:
	//
	//   in the ordinary order the abort lands before this sample, `aborted` is
	//   true, the block below is skipped, and the drop runs on the abort path;
	//   in the delete-before-abort window the sample can still read pending,
	//   `live` can then be false — and the same token-guarded drop runs anyway,
	//   by the same guard on the same id and the same owner.
	//
	// So the drop is reached on both orders and the outcome is identical, and
	// nothing distinguishes the two paths by behaviour. M-D does not contradict
	// that — an unobservable difference between two paths is exactly a mutation
	// that costs a fraction of one racing run and nothing in a quiet pass.
	//
	// `if live { return }` is therefore NOT the closure; it is the opposite
	// guard, and it is load-bearing in its own direction: M-E (`live := false`)
	// reds 17 of the 38-cell set at 8f60907 under -count=1 quiet, because a
	// completed exchange must not drop the record it has just installed. Its
	// false branch — clearing secComposed, secBound and
	// secPhase, then logging "channel released mid-exchange" — was deleted here
	// rather than restated. In its only reachable window the entry has ALREADY
	// left the map, so clearing fields on a channel nothing can name changes no
	// observable state, and the fall-through drop that followed is the same
	// token-guarded drop either way. A branch with no failure mode, promoted by
	// a comment as the closure mechanism, is the same defect as the guard.
	//
	// What this does NOT claim: the window between recordL3's install and the
	// drop below is still observable (p3184OrphanRecords samples it) and the
	// drop is asynchronous with respect to the refusal that caused it. The
	// invariant is terminal, not instantaneous.
```

and the second corrected citation, inside the liveness block (`:601-605`; the three
unquoted lines that follow are unchanged from 8f60907 and assert nothing numeric):

```
	if err == nil && !aborted {
		// The read is kept, and only for THIS direction. M-E (`live := false`)
		// reds 17 of the 38 cells at 8f60907, -count=1 quiet: a completed
		// exchange on the channel that is still the session's entry must return
		// without dropping the record it installed.
```

### What was deliberately left alone

The brief named these as HOLDING and they are unchanged verbatim: the teardown-order
paragraphs, `if live { return }` as the opposite guard, the `abandoned`/false-branch
deletion paragraph, the "terminal, not instantaneous" caveat, and the one-drop block at
`:618-622` naming `TestP3187_AbortDropLeavesReplacementRecord`. No rescue narrative was
introduced: the comment states the deleted constructs were unobservable, never that they
rescued anything.

### The funnel deletion, stated because the comment implied a cell was needed

The comment does not claim a cell for the deleted funnel drop, and this is correct:
`secComposed` is written only on `!aborted` (relay_sec.go:592-594) while
`releaseRefusedRelayChannel` has already aborted (relay_ws.go:1843), so the capture could
only ever read `""` and the drop it keyed never fired. Nothing to assert, no cell to write.

---

## A4 — suite, both directions, alone, background, `-count=1 -timeout 1200s`

### A4a — the two legs

Zero foreign test processes before each leg (`ps -eo args | grep '[.]test' | wc -l` = 0).
Legs sequential, never overlapping. Each `-count=1 -timeout 1200s -v`, run in background.

    HEAD b566d08  /opt/data/tmp/probe123/p3189_logs/p3189_SUITE_head.log
                  RUN 884  PASS 751  FAIL 11  SKIP 3   391.321s  rc=1
    BASE 0031a1f  /opt/data/tmp/probe123/p3189_logs/p3189_SUITE_base.log
                  RUN 883  PASS 750  FAIL 11  SKIP 3   389.394s  rc=1

Expected in the brief: HEAD ~884/750/12/3, BASE 883/749/12/3. RUN and SKIP are exact; PASS
and FAIL are one better than expected at BOTH pins, and the difference is named and
attributable rather than waved at. `diff` of the sorted FAIL name sets:

    head:  P31-88 12 fails  vs  mine 11   ->  11d10  < TestP3182_SeqFaultUnregisteredDropsRecord
    base:  P31-88 12 fails  vs  mine 11   ->  11d10  < TestP3144_CycleQuiescesWithOneApplyPerNode

Those are exactly the two cells P31-88 recorded as NEW, and its own re-runs already had them
green at both pins:

    --- PASS: TestP3144_CycleQuiescesWithOneApplyPerNode   head + base   (this run)
    --- PASS: TestP3182_SeqFaultUnregisteredDropsRecord    head + base   (this run)

So the movement is those two load flakes landing green, one per leg, and NOT a behavioural
change from this commit. The commit contains no executable line: `git diff 8f60907 b566d08
-U0 | grep '^[+-]' | grep -v '^[+-][+-]' | grep -vE '^[+-]\s*//' | wc -l` = 0, and
`git diff --name-only` prints one file. A comment edit cannot redden or green a test.

NEW as a claim: EMPTY. Every one of the 12 baseline names still executes and passes/fails as
it did; both named flake cells were green at both pins in this run. `DROPPED` (baseline names
absent from a leg) = none, at both pins.

Note the honest reading of the "expected" column: the brief's 750/12 and 749/12 were P31-88's
draws, and F2 is precisely that these drawn counts move with nothing changed. What has to
hold for a comment-only change is RUN/SKIP and the identity of the failing set, and both do.

Both flake cells re-run alone at this head, `-count=3`:

    $ go test ./internal/server -count=3 -run 'TestP3182_SeqFaultUnregisteredDropsRecord|TestP3144_CycleQuiescesWithOneApplyPerNode' -v
    6 PASS / 0 FAIL        rc=0        (p3189_flake_c3_head.log)

### A4b — receipts for every number in the new comment

All pre-existing, at /opt/data/tmp/probe123/p3188_logs/ unless noted:

    q4_HEAD_MD_quiet_focus38.log        RUN=38 PASS=38 FAIL=0   M-D @8f60907 -count=1 quiet
    p3188_MD_head_quiet_c8.log          RUN=8  PASS=7  FAIL=1   M-D @8f60907 -count=8 quiet, cell alone
    p3188_MD_head_load_c8.log           RUN=8  PASS=1  FAIL=7   M-D loaded
    q_HEAD_MD_load_c8_rep2.log          RUN=8  PASS=2  FAIL=6   M-D loaded rep2
    q_HEAD_control_load_c8.log          RUN=8  PASS=5  FAIL=3   CONTROL @8f60907 loaded
    q_BASE_control_load_c8.log          RUN=8  PASS=7  FAIL=1   CONTROL @0031a1f loaded
    p3188_MD_base_load_c8.log           RUN=8  PASS=0  FAIL=8   M-D @0031a1f loaded
    q_BASE_MD_load_c8_rep2.log          RUN=8  PASS=1  FAIL=7
    q_BASE_MD_load_c8_rep3.log          RUN=8  PASS=1  FAIL=7
    q4_BASE_MD_quiet_focus37.log        RUN=37 PASS=37 FAIL=0   base quiet, one answer
    p3188_MD_base_quiet_focus37.log     RUN=37 PASS=36 FAIL=1   base quiet, the other answer
    p3188_MA_head_focus.log             RUN=38 PASS=38 FAIL=0   M-A @8f60907
    p3188_ME_head_focus.log             RUN=38 PASS=21 FAIL=17  M-E @8f60907
    p3188_control_head_focus.log        RUN=38 PASS=38 FAIL=0   unmutated control @8f60907
    q_X4_head_focus_quiet.log           RUN=38 PASS=38 FAIL=0   X4 predicate restored
    p3188_MC_head_focus.log             RUN=38 PASS=37 FAIL=1   M-C token removed, only P3187 red
    q_HEAD_MD_X2_load_c8_rep2.log       RUN=8  PASS=0  FAIL=8   X2 under M-D
    q_HEAD_MD_X3_load_c8_rep2.log       RUN=8  PASS=1  FAIL=7   X3 under M-D

Set identity checked, not assumed: the 37-cell base log and the 38-cell head log differ by
exactly one name, and it is the P31-87 cell —

    $ diff <(run-names q4_BASE...) <(run-names q4_HEAD...)
    37a38
    > TestP3187_AbortDropLeavesReplacementRecord

which is why 37 and 21 are labelled 0031a1f numbers in the comment and 38 is the pin here.

---

## Open items

1. F2 (settle signal / load-dependent measurement instrument) — now six units. The M-D
   control at head that fails 3 of 8 with no mutation is the strongest form of it and is
   now stated in the comment rather than implied.
2. Policy, untouched: blind carry-under-`require`; A3 cleartext identity-selection under
   agent-sec OFF.
3. No push (branch 12 commits ahead of origin). P31-17 untouched.

---

## Unit state — not pushed, not closed

    HEAD b566d08708b7e3dbc3ef5cf65e4aedb857f2c107   commit mentions P31-89
    porcelain 0                                      (verified after the commit)
    pushed: no      armed/closed: no      policy questions decided: no

reviewed_by: (pending — prose repaired by coder, authored against runs that already
             existed at 8f60907 / 0031a1f; an independent gate must re-derive the figures)
verdict: FIX-READY-FOR-GATE — the three citations now carry pin and protocol, the inverted
         36 is deleted rather than restated, no bare cell count survives, and every loaded
         figure is quoted beside its control. Code untouched, suite unmoved.
verdict_sha_of_head: b566d08708b7e3dbc3ef5cf65e4aedb857f2c107
