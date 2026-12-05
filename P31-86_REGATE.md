VERDICT FIX-FIRST /opt/data/tmp/probe123/P31/P31-86_REGATE.md 0031a1f6f437907f4df8f2666ab89a21886a579e 883 RUN / 750 PASS / 11 FAIL / 3 SKIP (head) vs 881 / 748 / 11 / 3 (base)

# P31-86 — re-gate of the SHIPPED object (P31-84 amend 2)

owner: reviewer=shipped-object-regate
unit: P31-86 — grade 0031a1f, the commit that actually ships, because P31-84's object was
amended eleven minutes after its unit closed and P31-85 graded the discarded sibling.
reviewed: 0031a1f6f437907f4df8f2666ab89a21886a579e, base 7fad2d90b484f9d93e3357a6ca0c7b560d77d37f
worktrees: /opt/data/tmp/probe123/wt-p3186 (head, detached 0031a1f, porcelain 0 at start and end),
           /opt/data/tmp/probe123/wt-p3186base (base 7fad2d9), /opt/data/tmp/probe123/wt-p3186mut (mutants)
untouched: wt-p3001, wt-p3185, wt-p3185b (never entered for source; every claim below is read from my own tree)
toolchain: /opt/data/go/bin/go1.23.12, GOROOT=/opt/data/sdk/go1.25.0-stock, GOTOOLCHAIN=local, GOFLAGS=-mod=mod
gofmt: /opt/data/sdk/go1.23.12/bin/gofmt (2859671 bytes, confirmed present), never bare `gofmt`
research_leg: NONE

SHAPE none — this unit adds no code to the product. It mutates, runs and restores; every mutant
marker greps 0 FROM DISK after restore and every reviewed tree is porcelain 0 at close.

---

## 0. THE OBJECT IS WHAT THE BRIEF SAYS IT IS, VERIFIED RATHER THAN INHERITED

    $ git merge-base --is-ancestor e75254c 0031a1f ; echo rc=$?
    rc=1                      # NOT a chain: siblings on 7fad2d9, as stated
    $ git merge-base --is-ancestor 7fad2d9 0031a1f ; echo rc=$?
    rc=0
    $ git diff --stat 7fad2d9 0031a1f
     internal/server/p3184_f1_race_test.go | 260 ++++++++++++++++++++++++++++++++++
     internal/server/relay_sec.go          |  73 +++++++++-
     internal/server/relay_ws.go           |  52 ++++++-
     3 files changed, 373 insertions(+), 12 deletions(-)
    $ git diff --quiet e75254c 0031a1f -- internal/server/relay_ws.go && echo IDENTICAL
    IDENTICAL

So the delta between the graded object and the shipped object is relay_sec.go ONLY, +67/-42 —
exactly the file whose mechanism changed. Everything in P31-85 that is a claim about
`relay_sec.go` is about code that no longer exists. I did not carry any of it forward; every
number below is from my own runs at 0031a1f.

Build and vet at the reviewed head, in my tree:

    $ go build ./...        BUILD_RC=0
    $ go vet ./internal/server   VET_RC=0

---

## (1) THE BRACKET DOES NOT CLOSE THE RACE. THE UN-GATED ABORT DROP DOES — AND I CAN NAME WHICH MUTANT PROVES EACH HALF.

**The verdict on the mechanism, stated before the evidence: the property F1 holds at this head,
and it holds for a reason the shipped commit message and its 36-line comment do not name.**
The comment says "the residual interleaving ... is closed by BRACKETING the funnel". Measured,
the bracket's `live` re-check contributes nothing on any reachable order; the closure is the
un-gated drop at relay_sec.go:594, which is the other half of the same commit.

### (1a) The reasoning, then the measurement that discriminates it

The shipped tail of `runRelayedHandshake` is three states, not two:

    aborted := !h.pending()                      # :558
    secMu: write secComposed/secBound/secPhase   # :559-568  (only when err==nil && !aborted)
    if err == nil && !aborted {                  # :570
        channelsMu.RLock; live := channels[ch]==vc; RUnlock   # :571-573
        if live { return }                       # :574-578  NO DROP
        secMu: clear the three fields            # :582-586
    }
    if s.dropL3SessionOwnedBy(composed, vc) { dropSealedSession }   # :594  THE ONLY DROP
    if aborted { return }                        # :597

There is exactly ONE drop statement, and two different ways to reach it: `aborted == true`
(which **skips the liveness check entirely**), or `!live`. That asymmetry is the whole finding.

Which way is a racing teardown actually observed? Every reachable path that deletes a channel
entry out from under a mid-handshake goroutine calls `vc.abort()` first, and `abort()` closes
`h.done`, which is what `aborted := !h.pending()` reads:

    $ grep -rn "delete(session.channels\|delete(sess.channels\|delete(vc.session.channels" internal/server/*.go   (non-test)
    internal/server/relay_ws.go:317      vc.Close()                    <- NO abort
    internal/server/relay_ws.go:1610     channel_close                 -> :1617 vc.abort()
    internal/server/relay_ws.go:1809     releaseRefusedRelayChannel    -> :1846 vc.abort()
    internal/server/relay_ws.go:1926     cleanupRelaySession           -> :1915 vc.abort()
    internal/server/revoke_enforcement.go:515  revoke victim sweep      <- NO abort

    $ grep -rn "\bvc\.Close()" --include=*.go . | grep -E "\bvc\.Close\(\)"
    (no output)          # vc.Close has ZERO callers in the whole repo

    revoke_enforcement.go:495-497:
        for _, vc := range session.channels { if vc.agentID == "" { continue } ... }
                         # a channel that is mid-handshake has agentID == "", so it is SKIPPED

**Therefore: the only two delete-without-abort sites cannot be reached for a mid-handshake
channel — one is dead code, the other skips nameless channels. In every interleaving that can
actually occur, `aborted` is true, the liveness check is bypassed, and the drop at :594 is what
saves the record.** The `live` half is not "narrower but closed"; on reachable paths it is
unreachable, and on the paths where it could run (dead code) the funnel below would also cover it.

### (1b) The measurement: M-D vs M-A/M-G/M-H

Five mutants, each built first (BUILD_RC=0 for all five — no build break was scored as a red
cell), focused on the 37-cell control set, restored with `git checkout 0031a1f -- <path>` and
re-grepped FROM DISK (markers 0, porcelain 0 after each).

| # | mutant (all mine, this unit) | what it removes | result |
|---|---|---|---|
| **M-D** | `if false {` at :594 — the drop statement itself | the ONLY drop | **RED 36/37** |
| M-A | `live := true` | the bracket's `!live` reach | 37/37 GREEN |
| M-G | `aborted := false` | the abort-path reach | 21/21 GREEN |
| M-H | `aborted := false` **and** `live := true`, `-count=5` | both installer reaches at once | 105 RUN / **104 PASS / 1 FAIL**, TestP3184 5/5 GREEN |
| M-B | funnel drop disabled (`&& false`, relay_ws.go:1857) | the funnel | 37/37 GREEN |
| M-C | `dropL3Session` for `dropL3SessionOwnedBy` at :594 | the new drop's ownership token | 37/37 GREEN |
| M-E | `live := false` | the healthy-channel early return | **RED 16/21** |
| M-F | settle polls 4s→150ms, 15s→1s | the long polls | 21/21 GREEN |

M-D is the one that fires, and it fires with the invariant quoted:

    --- FAIL: TestP3184_DowngradeRaceDropsRecord (4.87s)
      p3184_f1_race_test.go:216: ORPHANED RECORD (A(door :658, racing)): the refusal answered
        "E2E_KEY_REQUIRED", released the channel and left the exchange's record
        "relay/p3180-r1/p3180-proven-x" installed — every later handshake for that name on this
        link answers RELAY_CHANNEL_ALREADY_SEALED for the process life
      p3184_f1_race_test.go:216: LOCKOUT (A(door :658, racing)): an honest peer on a fresh socket
        could not negotiate "p3180-proven-x" after the refusal (code="RELAY_CHANNEL_ALREADY_SEALED")

M-H is the closure experiment and its result is the finding: **remove both installer reaches at
once and the racing cell still passes 5/5** — because with `aborted` forced false the key IS
written, and the funnel then finds and drops it. That is a real, working second catch. But it
only exists because a mutant wrote the key on an aborted exchange; in the shipped code an aborted
exchange never writes the key (`else { vc.secPhase = "" }`), so the funnel captures `abandoned=""`
— which is precisely why **M-D, which leaves `aborted` true, goes red while M-B, which leaves the
funnel blind but the installer armed, stays green.**

**Answer to (1): sound as a property, misdescribed as a mechanism.** The lock orders are fine —
nothing nests, so there is no order to be "wrong" about (see (5)). The closure does not depend on
the bracket at all; it depends on the abort branch reaching one un-gated, token-guarded drop. The
comment's own two-case narrative ("funnel's delete runs first -> live is false here"; "this check
runs first -> the funnel reads the key") describes case 2 correctly and case 1 by a path that
cannot execute.

---

## (2) THE `live` HALF IS UNEXERCISED — AND NOW I CAN SAY WHY, NOT JUST THAT

    $ go test ./internal/server -count=1 -run 'TestP3184|TestP3180|TestP3182|TestP3172|TestP3176|TestP3123' -v
      M-A (live := true)  -> RUN=37 PASS=37 FAIL=0 SKIP=0

No cell in the set fails. A guard no control can turn red, fifth time in my own record and the
seventh in this chain — and here it is worse than a bare gap, because the mutant that removes it
is *unfalsifiable by construction*: as (1a) shows, reaching the `!live` branch requires a
delete-without-abort on a mid-handshake channel, and the only two such sites are dead code
(`vc.Close`, zero callers) and a loop that skips `agentID == ""`.

The read is not pure decoration in the other direction: **M-E (`live := false`) fails 16 of 21**,
so `if live { return }` is load-bearing — a completed exchange must NOT drop the record it just
installed. What is unexercised is only the branch that drops.

    M-E: --- FAIL: TestP3172_ChannelCloseDropsL3Record, TestP3180_ShapeDoorDropsRecord,
         TestP3180_OwnershipTokenStopsOverDrop, TestP3182_* (all five), TestP3184_DowngradeRaceDropsRecord …

---

## (3) THE FUNNEL DROP IS STILL INERT AT THIS HEAD. IT IS NOT PROTECTED BY THE BRACKET — IT IS BLIND IN THE RACY ORDER.

    M-B (funnel drop disabled) -> RUN=37 PASS=37 FAIL=0

Unchanged from P31-84's disclosure and P31-85's M1, and now explained rather than merely
reported: the funnel reads `vc.secComposed` under `channelsMu` (:1847-1849), but the key is
written only when `!aborted` (:561). In the racy order `aborted` is true, so the funnel always
captures `""` and its drop never fires in the case it exists for. It is a belt, and the commit
says so — but the commit ALSO says the bracket makes the funnel the second half of a two-case
cover, and (1b)'s M-H shows the funnel only becomes the second half if a mutant writes the key.
Still needs a cell or removal; nothing in the suite can fail if it is deleted.

---

## (4) THE UN-GATED ABORT DROP IS SAFE FROM OVER-DROP — BUT ITS TOKEN IS UNEXERCISED

Safe, by argument I checked against the code rather than accepted from the message:

- Reaching :594 requires `aborted` (channel gone or exchange torn down) or `!live` (entry deleted).
  A channel whose registration COMPLETED has `vc.clearPhase()` run at admission and the installer
  goroutine has already returned — the only path that reaches :594 with `err == nil` and a live
  peer is the carry flip at relay_ws.go:759, and there the drop is correct: the channel switched
  to carry and holds no sealed record any more.
- `dropL3SessionOwnedBy` refuses unless the record's `transport` is this exact `*virtualConn`, in
  one critical section with the delete (l3_terminus.go:293-305). A replacement's record under the
  same composed id cannot be taken.
- A second install under an existing record is refused outright
  (recordRelayedL3Session → RELAY_CHANNEL_ALREADY_SEALED), so two live channels cannot both own
  the key.

The over-drop exploit cell at this head:

    --- PASS: TestP3180_OwnershipTokenStopsOverDrop (1.17s)

**But that cell does not reach the NEW drop.** M-C — replacing `dropL3SessionOwnedBy` with the
token-less `dropL3Session` at :594 only — leaves all 37 green. So the ownership token at the new
site is load-bearing by construction and proven by nothing. The cell that exists for the token
covers channel_close's drop (:1644), not this one. That is finding 2, and it is the same defect
the shipped comment at :1838-1841 already confesses about the funnel.

---

## (5) LOCK ORDER AT THE NEW SHAPE — 21 takers, no new cycle, no nesting

    $ grep -rn "channelsMu\.\(RLock\|Lock\)()" internal/server/*.go (non-test) | wc -l
    head 0031a1f: 21
    base 7fad2d9: 20
    +1 = relay_sec.go:571 (the new RLock), sole addition

The five `channelsMu` mentions in relay_sec.go are 3 comment lines + 2 code lines (:571, :573) —
the "5 channelsMu lines" in the brief is correct as a grep count and is 2 lines of code.

**No site holds `secMu` while acquiring `channelsMu`.** The installer releases `secMu` at :568 and
only then takes `channelsMu.RLock` at :571; the clear-path is the same shape at :582-586. The one
both-lock function at this head is still `releaseRefusedRelayChannel`, taking `channelsMu` at
:1806 and `secMu` at :1847 — order `channelsMu -> secMu`, the direction `cleanupRelaySession` also
uses (`channelsMu` :1899, `vc.abort()` :1915 which takes `secMu`). The new shape — an RLock taken
strictly after a write-lock release, holding nothing — cannot deadlock against anything because it
holds no other lock while waiting and no path acquires `channelsMu` while holding `secMu`.

Read-lock-after-write-lock-release is a new *shape* but not a new *order*: it introduces no edge
into the lock graph at all. Answer: no existing path can interleave where it previously could not,
and I checked the one hazard that would matter (relay_ws.go:1366 registration arm taking
`channelsMu.Lock`) — the installer's RLock is not nested inside anything, so it cannot extend
that hold.

---

## (6) FULL SUITE, BOTH DIRECTIONS, MY OWN RUNS, NEVER TWO AT ONCE

Zero foreign test processes in the repo before each leg (`ps -eo args | grep -c '[.]test'` = 0).

    HEAD  go test ./internal/server -count=1 -timeout 1200s -v  ->  p3186_SUITE_HEAD.log
          883 RUN / 750 PASS / 11 FAIL / 3 SKIP   FAIL ... 542.603s   EXIT=1
    BASE  go test ./internal/server -count=1 -timeout 1200s -v  ->  p3186_SUITE_BASE.log
          881 RUN / 748 PASS / 11 FAIL / 3 SKIP   FAIL ... 518.922s   EXIT=1

Base has 2 fewer RUN because the two P3184 cells exist only at head (260-line test file is new).

Names against /opt/data/tmp/probe123/P31/BASELINE_NAMES_487ca5e.txt (12 names):

    NEW at head    : (none)
    DROPPED at head: TestP1512CleanupDropsChannelsMuBeforeRelayMu   (PASSED in this run)
    NEW at base    : (none)
    DROPPED at base: TestP1512CleanupDropsChannelsMuBeforeRelayMu   (PASSED in this run)

11 FAIL at head = 11 of the 12 baseline names; the twelfth is TestP1512, which passed. No name
appears at head that is absent from the baseline.

**P31-85's NEW name did not reappear:** `TestP3123_EnforceRefusesClaimedAgentItDoesNotOwn` PASSED
in my in-suite head run (`--- PASS` present, 1 occurrence). P31-85 measured it as bidirectionally
load-sensitive; my single run is consistent with "passes when the load happens to land kindly" and
is recorded as one sample, not as a refutation. I do not claim zero-new as a property of the code —
only as the result of this run.

---

## (7) F2 IS INHERITED BY THESE CELLS, AND THE POLLS ARE WHAT ABSORB IT

The shipped head's cells inherit F2 exactly as P31-83/84/85 said: the settle signal is a poll, not
an event. What I could add is whether any green *depends on a long poll*:

    M-F: p3180Deadl 4s -> 150ms, p3182HonestPeer window 15s -> 1s
         BUILD_RC=0, RUN=21 PASS=21 FAIL=0

With the windows cut by ~27x and ~15x the door cells still report `recordGone=true` and
`registered=true`, run alone. So the polls are not *manufacturing* greens; they are what lets the
same cells survive a loaded scheduler — which is the load sensitivity F2 names, not a correctness
crash. Both statements belong together: **no cell here passes only because a poll is long, and no
cell here would pass in-suite without one.** Under full-suite load the 10s/15s windows are what
turn a scheduling race into a green.

Observation, not a claim: under M-H (mutant tree, `-count=5`) `TestP3176_DispositionUsesProvenName`
failed once in five — iteration 4 read `admittedID=""` with `carryKey` set where the other four
read `PEER_ADMITTED_DENIED`. It is a mutant that removes an abort path, so it is not evidence
about the shipped object; recorded because I saw it and will not fold it.

---

## PROCESS FINDING CARRIED (and confirmed here)

`git merge-base --is-ancestor e75254c 0031a1f` returns 1 at this repo today: the two objects are
siblings. The close that binds a sha must re-check HEAD-or-ancestor **at close time**, not at
close-start, because a child still running can amend. This unit's own artefact binds 0031a1f and
records that binding, plus the fact that 0031a1f is itself not on the reviewed branch head
(`/opt/data/plugins/hermes_router` is at 435e1e1, a different repo holding the artefacts;
`/opt/data/workspace-operative/probe` holds the history). A PASS on an off-branch object is a PASS
on a proposal, not on a deployment.

---

## FINDINGS (numbered; none applied — review only)

1. **The commit message and its 36-line comment name the wrong closure.** "closed by BRACKETING
   the funnel" is falsified by M-A (37/37 green with the liveness reach removed) and explained by
   (1a): every reachable teardown calls `abort()`, so `aborted` is true, so the liveness check is
   bypassed and :594's un-gated drop does the work (M-D red). Fix: rewrite the comment to state the
   measured mechanism, and keep the bracket only if a control can reach it.
2. **The `live` re-check's false branch is unreachable in shipped code and no control can turn it
   red** (M-A green). Either delete the branch and keep the abort drop (smaller, honest), or add a
   cell that reaches it — which today requires a delete-without-abort path that does not exist
   (`vc.Close()` has zero callers; the revoke sweep skips `agentID == ""`).
3. **The ownership token at the NEW drop site (:594) is unexercised**: M-C (token → token-less
   `dropL3Session`) leaves 37/37 green. TestP3180_OwnershipTokenStopsOverDrop covers :1644 only.
4. **The funnel drop remains inert** (M-B green) and, in the racy order, is blind by construction
   (the key is written only when `!aborted`). Still needs a justifying cell or removal.
5. **Inherited, not this unit's:** `internal/server/relay_ws.go` is not gofmt-clean at 0031a1f
   (`gofmt -l` lists it) **and at 7fad2d9**, so it predates this commit — an indentation error at
   :825-837. Not scored; recorded so the next unit does not attribute it here.

What HOLDS: the F1 property itself, at the shipped head, under load and in the suite, with the
drop mutation-verified (M-D). The build and vet are clean. The lock orders are clean. The over-drop
answer is safe by construction. What does not hold is the *explanation of itself* — and in a chain
whose seven prior findings are all "a guard nothing can turn red", a 36-line comment asserting an
unreachable bracket is the same defect in prose.

### Receipts

    /opt/data/tmp/probe123/p3186_logs/p3186_SUITE_HEAD.log            883/750/11/3  542.603s
    /opt/data/tmp/probe123/p3186_logs/p3186_SUITE_BASE.log            881/748/11/3  518.922s
    /opt/data/tmp/probe123/p3186_logs/focus_head_ctrl.log             37/37
    /opt/data/tmp/probe123/p3186_logs/mut_M_A_live_forced_true.log    37/37   GREEN
    /opt/data/tmp/probe123/p3186_logs/mut_M_B_funnel_drop_disabled.log 37/37  GREEN
    /opt/data/tmp/probe123/p3186_logs/mut_M_C_new_drop_token_removed.log 37/37 GREEN
    /opt/data/tmp/probe123/p3186_logs/mut_M_D_no_drop_at_all.log      36/37   RED  <- the drop
    /opt/data/tmp/probe123/p3186_logs/mut_M_E_live_forced_false.log   21/37   RED  <- the return
    /opt/data/tmp/probe123/p3186_logs/mut_M_F_polls_tightened.log     21/21   GREEN
    /opt/data/tmp/probe123/p3186_logs/mut_M_G_abort_forced_false.log  21/21   GREEN
    /opt/data/tmp/probe123/p3186_logs/mut_M_H_both_catches_removed.log 104/105 (P3184 5/5) GREEN

Review only: no production patch, no push, no arm/close, P31-17 untouched, wt-p3001 never entered.
The two policy questions (blind carry-under-`require`; A3 cleartext identity-selection under
agent-sec OFF) are NOT decided here.

reviewed_by: reviewer=shipped-object-regate
verdict: FIX-FIRST
verdict_sha_of_head: 0031a1f6f437907f4df8f2666ab89a21886a579e
