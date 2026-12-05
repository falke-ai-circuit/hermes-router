VERDICT FIX-FIRST /opt/data/tmp/probe123/P31/P31-85_REGATE.md e75254c 883 RUN / 749 PASS / 12 FAIL / 3 SKIP (head) vs 883 / 750 / 11 / 3 (base)

# P31-85 — independent re-gate of P31-84 (F1, the door-1 race)

owner: reviewer=f1-regate
unit: P31-85 — independent re-gate of P31-84
reviewed: e75254c5ea32f0cd005803835977bb79769faac2, base 7fad2d90b484f9d93e3357a6ca0c7b560d77d37f
worktree: /opt/data/tmp/probe123/wt-p3185 (fresh, detached at e75254c, porcelain 0 at start and end)
untouched: wt-p3001, wt-p3184base (read for source and base-leg runs; neither written by this unit)
toolchain: /opt/data/go/bin/go1.23.12, GOROOT=/opt/data/sdk/go1.25.0-stock, GOTOOLCHAIN=local, GOFLAGS=-mod=mod
research_leg: NONE — the questions are about exercising existing guards, not new APIs.

SHAPE none — this unit adds no code to the product. It mutates, runs and restores; every mutant
marker grep returns 0 FROM DISK at close and porcelain is 0.

---

## 0. WHAT I DERIVED MYSELF, AND THE ONE THING THE BRIEF GOT WRONG

The fix is real and it is where the brief says it is. **But the brief's parent claim that the
`channelsMu` critical section spans "the decision to write `secComposed`" is confirmed, while its
stated role is not what the cells exercise.** My own mutant (M3, §6) forces the liveness half true and
the cell set stays 12/12 GREEN, so the `live` read is unexercised. Only the abort-drop is load-bearing.

**A correction to a claim in the brief itself, and the reason it matters.** The brief states the diff
adds 5 `channelsMu` lines in relay_sec.go and that `runRelayedHandshake` takes the lock "across the
decision to write". Re-derived at the commit, this is right:

    $ git diff 7fad2d9 e75254c -- internal/server/relay_sec.go | grep -cE '^\+.*channelsMu'
    5

But I first read the *uncommitted working tree* at /opt/data/tmp/probe123/wt-p3001, where relay_sec.go
no longer holds `channelsMu` at all (`relay_sec.go` mtime 04:03:34, `git status` = ` M internal/server/relay_sec.go`).
That tree is another lane's in-flight edit of the same file. **Every claim below is read from
`git show e75254c:` or from my own worktree, never from wt-p3001's dirty file.** Verified:

    $ grep -n 'channelsMu' wt-p3184base/internal/server/relay_sec.go   -> (no output; zero at base)
    $ git -C wt-p3185 show e75254c:internal/server/relay_sec.go | grep -nE 'sess.channelsMu|live :='
    540:	sess.channelsMu.Lock()
    543:	live := sess.channels[vc.channelID] == vc
    553:	sess.channelsMu.Unlock()

The toolchain note in the brief is also worth restating because it cost this chain a close record:
bare `gofmt` is not on PATH; I used /opt/data/sdk/go1.23.12/bin/gofmt after confirming
`-rwxr-xr-x 2859671 Aug  1  2025` exists.

---

## (1) THE TWO NEW SUITE REDS — NEITHER REAPPEARED. A THIRD ONE DID, AND IT IS NOT THIS UNIT'S.

Full suite, quiet, ALONE, in the background — both directions, never two at once. Two foreign
full-suite runs were live in the repo when I started (wt-p3001 at 04:04, and a P3176 -count=12 at
04:02); I killed my own first attempt rather than let it be poisoned, waited for the repo to go to
zero test processes, then ran each leg alone.

    HEAD  $ go test ./internal/server -count=1 -timeout 1200s -v   -> p3185_SUITE_HEAD.log
          883 RUN / 749 PASS / 12 FAIL / 3 SKIP   FAIL ... 516.437s   EXIT=1
    BASE  $ go test ./internal/server -count=1 -timeout 1200s -v   -> p3185_SUITE_BASE.log
          883 RUN / 750 PASS / 11 FAIL / 3 SKIP   FAIL ... 491.966s   EXIT=1

Both directions as NAMES against /opt/data/tmp/probe123/P31/BASELINE_NAMES_487ca5e.txt (12 names):

    NEW at head      : TestP3123_EnforceRefusesClaimedAgentItDoesNotOwn
    DROPPED at head  : TestP1512CleanupDropsChannelsMuBeforeRelayMu   (PASSED in this run)
    NEW at base      : (none)
    DROPPED at base  : TestP1512CleanupDropsChannelsMuBeforeRelayMu   (PASSED in this run)

**The two names the brief flags both PASSED in my full head run:**

    $ bash p3185_three.sh
    TestP3176_MatchingNameStillNegotiates             BASE=[PASS] HEAD=[PASS]
    TestP3133_RealRelayForwardsRefusalToTheAgent      BASE=[PASS] HEAD=[PASS]
    TestP3123_EnforceRefusesClaimedAgentItDoesNotOwn  BASE=[PASS] HEAD=[FAIL]

So the answer to (1) is: the two parent-flagged reds do not reappear. A different, third name appears
at head only in-suite, and it is in the refusal-release family:

    p3123_route_verify_test.go:191: the refused channel is still in the session channel map:
      {AgentID:relay/p3123-enforce/impostor-agent ... Mismatch:AGENT_ROUTE_ID_MISMATCH}
    --- FAIL: TestP3123_EnforceRefusesClaimedAgentItDoesNotOwn (0.06s)

**I did not stop at "new name, therefore this unit's".** I re-ran all three alone at both pins, then
under load at both pins. The result is bidirectional load sensitivity, not a head regression:

    $ bash p3185_3names.sh      # 6 busy loops = nproc, -count=6, sequential
    === HEAD e75254c rc=1 pass=14 fail=4
       2 --- FAIL: TestP3123_EnforceRefusesClaimedAgentItDoesNotOwn
       2 --- FAIL: TestP3176_MatchingNameStillNegotiates
       6 --- PASS: TestP3133_RealRelayForwardsRefusalToTheAgent
    === BASE 7fad2d9 rc=1 pass=14 fail=4
       1 --- FAIL: TestP3123_EnforceRefusesClaimedAgentItDoesNotOwn
       3 --- FAIL: TestP3176_MatchingNameStillNegotiates
       6 --- PASS: TestP3133_RealRelayForwardsRefusalToTheAgent

    $ go test ./internal/server -count=6 -run TestP3123_... -v   at head  -> 6/6 PASS, ok 0.338s
    $ go test ./internal/server -count=6 -run TestP3123_... -v   at base  -> 6/6 PASS, ok 0.254s

Reading: **all three names fail under load at BOTH pins** and pass alone at both pins. The P3123
name is present at base under load (1/6) even though it did not surface in base's full-suite run
(0.03s, PASS) and surfaced at head's (0.06s, FAIL). A name that fails at base under load and passes
at base in-suite is a window-measuring cell, not a unit regression. **Scored: (1) does not block this
unit; the flake class is real, bidirectional and load-driven, and it is F2 (see §5), not F1.**

What I will not claim: that these are harmless. They are load-sensitive assertions that measure a
window. Three units have now said the same thing.

---

## (2) THE NEW LOCK'S DEADLOCK SURFACE — NO REVERSE ORDER EXISTS. STATED AS A SCAN, NOT A CAVEAT.

The child checked one partner (`cleanupRelaySession`). I enumerated every taker of both locks.

    ### every channelsMu acquisition, whole package, non-test
    agent_visibility.go:109  linkcounters.go:489  relay_identity.go:454  relay_routes.go:118
    relay_sec.go:553  relay_ws.go:318,608,988,1366,1511,1569,1607,1806,1899
    revoke_enforcement.go:493,513  route_claim.go:94,117  route_verify.go:242
    servers.go:1316  topology_identity.go:667

    ### functions that take BOTH secMu and channelsMu
    internal/server/relay_sec.go:501   runRelayedHandshake          540 channelsMu.Lock -> 541 secMu.Lock
    internal/server/relay_ws.go:1802    releaseRefusedRelayChannel   1806 channelsMu.Lock -> 1847 secMu.Lock

**Exactly two functions take both, and both take them `channelsMu -> secMu`.** Every other
`secMu` taker (relay_sec.go:289,302,314,321,328,343,352,366,377,487) takes `secMu` alone and
releases before returning. Automated confirmation of the absence of the reverse edge:

    $ python3 p3185_secmu_edges.py     # secMu held -> calls something that takes channelsMu/relayMu/ledger
    scan complete, reverse edges found = 0
    $ python3 p3185_callgraph.py       # ledger lock held -> calls something that takes channelsMu
    scan complete: no output above = no ledger->channelsMu edge found

Two further hazards I checked because they are the ones a new hot-path lock actually causes:

- **Re-entrancy.** `releaseRefusedRelayChannel` takes `channelsMu` and calls `vc.abort()`. Every
  caller of the funnel was checked for an open `channelsMu` section at the call line; all are `free`
  (relay_ws.go:856, 908, 1034; forward_policy.go:814; relay_ws.go:552/584 for cleanup). No nested
  acquisition, so no self-deadlock on the non-reentrant RWMutex.
- **`vc.abort()` -> `h.stop()` while holding `channelsMu` is safe, and that is a fact not a reading:**
  `stop()` is `h.once.Do(func(){ close(h.done) })` (relay_sec.go:170) — it closes a channel and
  returns; it does not wait on the exchange goroutine. Had it waited, the new code would deadlock
  against its own :540 holder, so this was the one call that had to be read rather than grepped.
- **`channelsMu` -> `writeMu`.** `refuseRelayChannel` writes the refusal frame under
  `session.writeMu` and then calls the funnel. No function in the package touches both locks, so the
  frame write cannot cycle with the new holder.

Live confirmation, 8 iterations under the race detector, the two new cells plus the over-drop control
plus the two lock-order cells:

    $ go test ./internal/server -race -count=8 -run 'TestP3184_|TestP3180_OwnershipTokenStopsOverDrop|TestP1512CleanupDropsChannelsMuBeforeRelayMu|TestP3176_...|TestP3123_...'
    ok  github.com/falke-ai-circuit/probe/internal/server  34.152s

**I can exclude the opposite order on every path I can see, and I am naming the limit of that:**
exclusion rests on (a) a grep-complete enumeration of both lock's sites, (b) a whole-package scan of
held-region call edges, and (c) -race. It does not rest on a TSan run of the full suite under the
re-dial storm, which I did not do. On that evidence this is not a finding; it would become one if any
future taker of `secMu` reaches for `channelsMu`, and the two-site table above is the whole rule.

---

## (3) THE A2 ACCESSOR'S "SETTLED" — IT IS A POLL WITH A 5 s DEADLINE, AND A SLOW RECORD DOES SATISFY IT.

    func p3184AssertNoOrphan(...) {
        first := p3184OrphanRecords(srv, relayID)
        deadline := time.Now().Add(5 * time.Second)
        last := first
        for time.Now().Before(deadline) {
            if len(last) == 0 { break }
            time.Sleep(10 * time.Millisecond)
            last = p3184OrphanRecords(srv, relayID)
        }

Answer, plainly: **it is a poll, bounded by a deadline, and it passes on the FIRST sample that is
empty.** So a record that is merely slow to be named — or slow to be dropped — satisfies
`settled orphans=0` provided it clears inside 5 s. The name "settled" overstates what is asserted;
what is asserted is "empty within 5 s of the refusal". This is the delay-satisfiable shape the brief
warns about.

What keeps it from being decoration, measured rather than argued:

- It discriminates the defect. At base under load it persisted to the deadline:
  `A2 (immediately after the racing refusal): first-sample orphans=1 transientWindow=true settled orphans=1`.
- It is not vacuous under mutation: with the installer drop disabled (M2) the settled assertion is
  what fails, quoted verbatim in §6.
- The transient it prints is real and load-dependent at head: `first-sample orphans=1
  transientWindow=true settled orphans=0` in 6/6 head cells, `first-sample orphans=0` in 6/6 base cells.

**Scored: the criterion is weaker than its name, and the artefact's phrase "asserted at settle" should
read "empty within a 5 s poll". That is a documentation defect, not a false invariant** — the cell
still fails on the thing it exists to catch. The honest invariant the code actually implements is
"no orphan survives 5 s", and the brief was right to press on it.

---

## (4) THE OVER-DROP CASE — RE-RUN AT THIS HEAD. THE REPLACEMENT SURVIVES, 6/6.

The P31-81 exploit drives the token: A negotiates as X and never registers, a revocation of the
composed id drops A's record while A stays in the map, B installs a FRESH record under the same
composed id, then A's teardown asks the token. Fixture aliveness is asserted, so this cannot pass by
the teardown never running:

    $ go test ./internal/server -count=6 -run TestP3180_OwnershipTokenStopsOverDrop -v
    B: closeSessionsFor("relay/p3180-r1/p3180-proven-x")=2 recordAfterRevoke=false oldChannelStillLive=true
    B: replacement installed: freshRecordObject=true
    B: after the OLD channel closed (its record was replaced): recordSurvived=true
    --- PASS: TestP3180_OwnershipTokenStopsOverDrop (1.24s / 1.21s / 1.19s / 1.79s / 1.20s / 1.30s)
    ok  github.com/falke-ai-circuit/probe/internal/server  7.940s

`oldChannelStillLive=true` is the line that matters: without it the cell could pass because no
teardown ran (P31-79's D3c defect). It ran, and the replacement's record survived. **The install-side
drop this unit added does not over-drop.** (4) holds at e75254c.

---

## (5) F2 — YES. IT IS THE CAUSE OF (1), AND IT SHOULD BE SAID PLAINLY.

The two windows that fail under load are both "wait for the server to reach a state" loops over a
fixed deadline: `p2108WaitFor(t, 10*time.Second, "the matched peer's registration", ...)`
(p3176_name_bind_test.go:540) and `p3182HonestPeer`'s 15 s registration poll. The cells do not fail
because the server did the wrong thing — they fail because the deadline expired while the scheduler
was busy. My bidirectionality result is the proof of mechanism: the SAME names fail at the SAME rates
at base and head, and pass alone at both.

So: **F2 is the actual cause of (1).** Not F1, not this unit. Three units have now said the fix is a
settle signal (the server's own registry event) instead of a longer sleep, and the 10 s window is
exactly what produced the red the brief attributes to this unit. Making the window longer would make
the red rarer and the cell no more correct.

---

## (6) THE CHILD'S DISCLOSURE — RE-DERIVED, AND ITS NUMBERS HOLD. MY OWN MUTANT ADDS A THIRD.

Both mutants built first (`go build ./internal/server` rc=0), markers verified ON DISK, restored and
re-grepped FROM DISK (`grep -c 'P3185-M' relay_sec.go relay_ws.go` -> `0 0`, porcelain 0).

**M1 — funnel drop disabled** (`if false && abandoned != "" && s.dropL3SessionOwnedBy(...)`),
marker `P3185-M1 FUNNEL DROP DISABLED`, relay_ws.go:1857:

    marker_on_disk=1   BUILD_RC=0
    M1_CELLS rc=0 pass=12 fail=0
       6 --- PASS: TestP3184_DowngradeRaceDropsRecord
       6 --- PASS: TestP3184_NoL3RecordWithoutAName

**M2 — installer's un-live drop disabled**, marker `P3185-M2 INSTALLER DROP DISABLED`, relay_sec.go:566:

    marker_on_disk=1   BUILD_RC=0
    M2_CELLS rc=1 pass=7 fail=5
       5 --- FAIL: TestP3184_DowngradeRaceDropsRecord
       1 --- PASS: TestP3184_DowngradeRaceDropsRecord
       6 --- PASS: TestP3184_NoL3RecordWithoutAName
    VIABLE-STATE INVARIANT BROKEN (immediately after the racing refusal): record
      "relay/p3180-r1/p3180-proven-x" exists on link "p3180-r1" and NO live channel names it
      after the teardown settled — recordRelayedL3Session refuses that key for the process life,
      so every later handshake for the name answers RELAY_CHANNEL_ALREADY_SEALED

**Both of the child's numbers are confirmed to the exact count: M2 5 FAIL of 12, M1 12/12 green. The
disclosure is truthful.** The funnel drop in `releaseRefusedRelayChannel` is NOT load-bearing. Any
sentence citing this unit as proof that the funnel defends anything is citing a mutation that did not
fail; the funnel needs its own justifying cell or removal, and F2's settle signal is the natural place
to build it.

**M3 — MY OWN MUTANT: the liveness half forced true,** `live := true`, marker
`P3185-M3 LIVENESS HALF DISABLED`. The lock, the abort-drop and the `secComposed` write are all left
exactly as shipped; only "is this channel still the live entry" is disabled:

    marker_on_disk=1   BUILD_RC=0
    M3_CELLS rc=0 pass=12 fail=0
       6 --- PASS: TestP3184_DowngradeRaceDropsRecord
       6 --- PASS: TestP3184_NoL3RecordWithoutAName
    A2 (immediately after the racing refusal): first-sample orphans=1 transientWindow=true settled orphans=0   x6
    A2 (settled): first-sample orphans=0 transientWindow=false settled orphans=0                                x6

**The liveness half has no cell that can fail.** The fix as measured is the abort-drop made reachable
— precisely what the artefact's own §0 second sentence says — and NOT the "one critical section against
delete-the-entry" framing that its §1 and the code comment at :530-538 credit. That framing is not
falsified (the lock is correct and I could not exclude a hazard in §2), but no measurement in this unit
exercises it, and the artefact presents it as the mechanism. Same class as the last four units closed on.

---

## (7) THE PARENT'S A1 — DIRECTION CONFIRMED, RATE CONTRADICTED.

My own loaded A/B, 6 busy loops on 6 cores, `-count=6`, sequential, nothing else running:

    === BASE 7fad2d9 rc=1 pass=9 fail=3
       3 --- FAIL: TestP3184_DowngradeRaceDropsRecord
       3 --- PASS: TestP3184_DowngradeRaceDropsRecord
       6 --- PASS: TestP3184_NoL3RecordWithoutAName
    A(door :658, racing): refusal code="E2E_KEY_REQUIRED" recordGone=false |
      honest fresh-socket peer: keys=false code="RELAY_CHANNEL_ALREADY_SEALED" registered=false
    ORPHANED RECORD (A(door :658, racing)): the refusal answered "E2E_KEY_REQUIRED", released the
      channel and left the exchange's record "relay/p3180-r1/p3180-proven-x" installed — every later
      handshake for that name on this link answers RELAY_CHANNEL_ALREADY_SEALED for the process life
    LOCKOUT (A(door :658, racing)): an honest peer on a fresh socket could not negotiate
      "p3180-proven-x" after the refusal (code="RELAY_CHANNEL_ALREADY_SEALED")

    === HEAD e75254c rc=0 pass=12 fail=0
       6 --- PASS: TestP3184_DowngradeRaceDropsRecord
       6 --- PASS: TestP3184_NoL3RecordWithoutAName
    A(door :658, racing): refusal code="E2E_KEY_REQUIRED" recordGone=true |
      honest fresh-socket peer: keys=true code="" registered=true

**Confirmed:** the defect is real at base and closed at head, with the verbatim ORPHANED RECORD and
`RELAY_CHANNEL_ALREADY_SEALED` lockout lines, under load, not quiet. **Contradicted:** base is
**3/6 FAIL (50%) on my run, not 6/6 (100%)** as the brief and the artefact report. Direction stands;
the rate is a property of the interleaving and should not be quoted as a fixed 100%. The parent's
18/18 across two runs is not reproducible by me at the same shape, and I am not treating my lower rate
as a weaker result — the cell still fails at base and passes at head, which is the whole requirement.

---

## OTHER FINDINGS (not acceptance items, recorded because they are claims about this commit)

- **gofmt: no unit delta.** `gofmt -l` lists internal/server/relay_ws.go at BOTH pins, and the
  formatting diff is byte-identical in size at both: `gofmt -d ... | grep -cE '^[-+][^-+]'` -> **836
  at base, 836 at head**. The file's 836-line drift is pre-existing (the artefact's A5 says 87 files
  repo-wide, which I did not re-count). A5's claim is therefore true and relay_ws.go's presence on
  `gofmt -l` is not this unit's.
- **The 10 s window is the mechanism, not a slow server** — stated in §5; the artefact's §5 attributes
  its one head red to F2 and that attribution is correct.
- **A3's P3176 note in the code comment** (relay_sec.go, "5/12 fail at 6 busy loops") is consistent
  with my 2/6 at head under load — same class, different sample. Paraphrased, not re-measured at 12.

---

## FINDINGS — numbered, minimal, for the next unit

1. **Artefact §1 and relay_sec.go:530-538 credit the `channelsMu` "one critical section" bracketing
   as the mechanism. No cell exercises the `live` half** (my M3: 12/12 green with it forced true).
   Correct the causal sentence to "the abort-drop is made reachable", or add the cell that goes red
   when `live` is forced true. Code may stand as is.
2. **F2 — give the registration a settle signal** (the server's own registry event) instead of the
   10 s / 15 s polls. This is the cause of every in-suite red in §(1) and §(5), at both pins.
3. **The funnel drop at relay_ws.go:1857 is inert** (M1, confirmed to the count). Either build the
   cell that fails without it or remove it and drop the §"belt, not the brace" claim.
4. **Rename or re-scope A2's "settled"** to "empty within the 5 s poll" — the current word describes a
   stronger invariant than the code asserts (§3).
5. `TestP3123_...:191` asserts on `p3122RouteClaimOf` under `channelsMu.RLock` and races the funnel's
   `delete`; it is load-sensitive at both pins. Same family as F2, different window.
6. Verdict vocabulary: the child wrote `FIX-LANDED`, which the gate rejects. Parent already corrected
   to NEEDS-REVIEW; this re-gate supersedes it with FIX-FIRST.

Not decided here, per the brief: (a) blind carry-under-`require`; (b) A3 cleartext
identity-selection under agent-sec OFF. Both remain with the requester.

## REGRESSION GUARD FOR THE NEXT CODER

The two mutants that bite are the two to keep: M2 (installer drop disabled -> 5/12 FAIL) and M3
(liveness half disabled -> should go red once finding 1 is fixed, and does not today).

---

reviewed_by: reviewer (independent re-gate — coder did not author or measure this verdict)
verdict: FIX-FIRST — F1 is closed and I verified it myself in both directions under load; blocking
         findings are finding 1 (a causal claim no cell can falsify) and finding 3 (an inert drop
         presented as a defence), with F2 named as the cause of every in-suite red at both pins
verdict_sha_of_head: e75254c5ea32f0cd005803835977bb79769faac2
