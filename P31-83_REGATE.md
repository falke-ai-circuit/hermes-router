# P31-83 — REGATE: independent re-gate of P31-82 (the orphan doors)

owner: reviewer=p3182-regate
unit: P31-83 (independent re-gate of P31-82)
reviewed object: 7fad2d90b484f9d93e3357a6ca0c7b560d77d37f — branch p30-01/topology-identity
base: f1391d46f59dc674ddd12f7519855628ade95657 (P31-80's head)
my worktrees: /opt/data/tmp/probe123/wt-p3183 (7fad2d9) and /opt/data/tmp/probe123/wt-p3183base
              (f1391d4 + the P31-82 test file). /opt/data/tmp/probe123/wt-p3001 never entered.
artefact: this file. supersedes nothing; P31-82_ORPHAN_DOORS.md and P31-82_CLOSE.md untouched.
author: reviewer (this leg). NOT the author of the code under review, NOT the author of the acceptance.

---

## 0. WHY THIS UNIT EXISTS

P31-82 closed NEEDS-REVIEW for one stated reason: the parent wrote the acceptance AND ran the checks,
so no independent read of it existed. Every number below is derived at this head by this unit; none is
inherited from P31-82's close record, and where my number differs from the parent's I say so and show
the command.

**Note on the parent's history as evidence.** P31-82's own artefact §2 is dated at `head: f1391d4` and
describes the tree *before* the five door drops exist; its table's "verdict after P31-82" column is a
prediction, not a measurement of 7fad2d9. The measurements of the fixed tree in that artefact live in
its §3 (the RED/GREEN pair) and in the parent's scripts. I re-derived all of it rather than cite it.
This is a record-discipline observation, not a finding against the code.

---

## 1. ITEM (1) — THE NEWLY TOKENED SITES: ONE IS EXERCISED, ONE IS DECORATION

**The brief's premise, checked first.** The brief says `:1108` drops bare and `:1159` is the backstop.
At f1391d4 the two sites are `relay_ws.go:1109` and `:1159`:

    $ cd wt-p3183base && grep -rn 'dropL3Session(' internal/server/ --include=*.go
    internal/server/relay_ws.go:1109:   s.dropL3Session(filed)
    internal/server/relay_ws.go:1159:   s.dropL3Session(filed)
    internal/server/relay_ws.go:1631:   s.dropL3Session(filed)
    internal/server/relay_ws.go:1634:   s.dropL3Session(vc.agentID)
    internal/server/relay_sec.go:509 / :537        (the handshake's own abort path)
    internal/server/l3_terminus.go:265             (the definition)
    internal/server/server_ws.go:661, revoke_enforcement.go:464, agent_sec.go:386

At 7fad2d9 both are tokened (`:1187`, `:1238`) and the bare-drop count in `relay_ws.go` falls 4 -> 2
(the two `channel_close` drops of a REGISTERED channel, which are `owned`-gated at :1665 and out of
class). So the change is real and in the right direction.

**Does tokening an unreachable backstop change behaviour at all?** Measured, not argued:

    === M3: :1238 BACKSTOP reverted BARE (anchor: its own comment line) ===
      PATCHED   marker_on_disk=1   BUILD_RC=0
      CELLS rc=0 pass=7 fail=0
      BINDING_INVARIANT_lines=0
      restored marker=0 porcelain=0

Seven cells, one per door plus two controls, ALL GREEN with the token removed from the backstop, and
the backstop's own log line never printed once. Independent corroboration at suite scale:

    $ grep -c 'BINDING INVARIANT BROKEN' p3183_SUITE_HEAD.log   -> 0
    $ grep -c 'BINDING INVARIANT BROKEN' p3183_SUITE_BASE.log   -> 0
    $ grep -rc 'BINDING INVARIANT' internal/server/*_test.go | grep -v ':0' -> (none)

Zero occurrences in 881 test runs in each direction, and no shipped cell exercises the arm.

**Is the `:1187` tokening also unexercised?** No — and I had to go out of tree to show it, which is
itself the finding. P31-81's `TestP3181_OverDropThroughBindingArm` builds exactly the state the token
protects (A negotiates, A's record is revoked, B renegotiates the same name and installs a fresh
record, then A sends a mismatched registration). I copied that cell into my tree unmodified
(md5 75af445c75ef3c499d4057d82c58d270) and ran it both ways:

    === A. tokened (7fad2d9 as shipped) ===
      rc=0  B2: after A's mismatched registration: code="" B'sRecordSurvived=true
      --- PASS: TestP3181_OverDropThroughBindingArm (3.72s)
    === B. M2: :1187 reverted BARE ===
      marker_on_disk=1  BUILD_RC=0
      rc=0  B2: after A's mismatched registration: code="" B'sRecordSurvived=true
      --- PASS: TestP3181_OverDropThroughBindingArm (3.66s)

Two things are established by that pair. First, **`code=""`**: the binding refusal never fired in
either direction, so this cell does not reach the arm it was written for — it passes for the wrong
reason, at both pins, exactly the class this chain has now found repeatedly. Second, because it does
not reach the arm, **it cannot distinguish the tokened `:1187` from the bare one either**. So at this
head the `:1187` tokening has NO control that turns RED without it. That is not a claim that the
tokening is wrong; it is a claim that the evidence P31-82 §2 row #10 cites (`TestP3181_...` "passes on
the tokened code") is not evidence about the tokening.

**Verdict on (1): DOES-NOT-HOLD as an unqualified PASS.** The code change is correct and in-idiom. The
evidence does not cover it: the backstop's tokening is inert by measurement (M3, all green), and the
binding arm's tokening is not distinguished by any cell, including the one cited for it.

**On the brief's suggestion to DELETE the backstop.** I do not recommend it, and the measurement is
the reason. The backstop is not the same decoration as the six earlier ones: those asserted a
*property* that could not fail (a control). This is a *guard* whose reachability is a property of the
two shipped postures, and the comment at :1226-1237 says so and says no cell can RED it. Deleting it
would remove the only mechanism that catches a future second derivation before it becomes a silent
split key. What it must not do is count as a closed door or as evidence of one. The honest fix is one
line in the artefact's table: row #11's "TOKENED" is a hygiene change, not a verified door. Whether
the band is kept or deleted is a maintainer's call and I am not making it for them.

---

## 2. ITEM (2) — THE WIDENED 15 s WINDOW: IT MASKS A REAL DEFECT

The brief asked whether 15 s removed a scheduler artefact or MASKED a real timing defect, and specified
the test: does any cell pass ONLY because 15 s hides a slow path.

**Part 1 — the 5 s window under load.** I patched the helper back to 5 s (marker `P3183-M5`) and ran
all seven cells with one busy loop per core:

    === M5: window 15s -> 5s, cells run UNDER LOAD ===
      marker_on_disk=1  BUILD_RC=0   load: 6 busy loops
      CELLS rc=1 pass=3 fail=4
        --- FAIL: TestP3182_CleartextDowngradeDropsRecord (4.48s)
        --- FAIL: TestP3182_SeqFaultUnregisteredDropsRecord (4.66s)
        --- FAIL: TestP3182_SeqFaultRegisteredDropsRecord (5.44s)
        --- FAIL: TestP3182_BystanderRecordSurvivesRefusal (5.59s)
      --- same 5s window, QUIET ---
      CELLS rc=0 pass=7 fail=0

**Part 2 — the pristine 15 s tree under the SAME load.** This is the control the brief asked for:

    === 15s (PRISTINE 7fad2d9) UNDER THE SAME LOAD ===
      marker=0  load: 6 busy loops
      CELLS rc=1 pass=5 fail=2
        --- FAIL: TestP3182_CleartextDowngradeDropsRecord (4.52s)
        --- FAIL: TestP3182_RouteVerifyDropsRecord (4.44s)
      restored marker=0 porcelain=0

15 s does not fix it. The parent's premise — that the widened window "removes a load-dependent
verdict" — is falsified at the same load that produced the original contended failure.

**Part 3 — what the failure actually is.** I instrumented door 1 to print its own view at the instant
it decides (`P3183-M8`), and paired each decision with the cell's outcome in the same process:

    P3183-M8 DOOR1 filed="" phase="handshaking" agentID="" recordNow=false
      A(door :658): code="E2E_KEY_REQUIRED" recordGone=false | peer keys=false code="RELAY_CHANNEL_ALREADY_SEALED"
    P3183-M8 DOOR1 filed="relay/p3180-r1/p3180-proven-x" phase="sealed-pending-registration" recordNow=true
      A(door :658): code="E2E_KEY_REQUIRED" recordGone=true  | peer keys=true  registered=true
    P3183-M8 DOOR1 filed="relay/p3180-r1/p3180-proven-x" ... recordNow=true
      A(door :658): recordGone=true | peer keys=true registered=FALSE

That is the mechanism, in one line: **door 1 fires while the handshake goroutine is still running
(`phase="handshaking"`, `filed=""`), so its drop is a no-op; the handshake then installs the record and
`releaseRefusedRelayChannel` has already aborted the exchange, so nothing ever drops it.** The refusal
and the install are concurrent, and the drop is the loser. The record left behind produces exactly the
permanent lockout the door was fixed to prevent. The 7th run shows a further step: the record gone but
the honest peer not registered inside the window, i.e. the *next* cell's registration also racing.

So the answer to the brief's question is: the window change hid a real defect, and the defect is not a
timing *preference* — it is a check-then-act on `composedID()` with no synchronisation against the
thread that writes it. Widening the window made the cell quieter without making the door closed.

**Reproduction rate, recorded as a number rather than a shrug.** Pristine tree, `-count=6`, door 1 only,
under the same load: `rc=1 pass=4 fail=2`; an earlier `-count=4` gave `pass=2 fail=2`. Full suite
head run: door 1 PASSED. Full suite base run and the seven-cell runs: PASSED. So this is roughly a
1-in-3 to 1-in-2 event under CPU load and rare when quiet — which is precisely why six units have
walked past it, and why "it passed in the suite" is not the refutation it looks like.

Scope of the finding, stated conservatively: measured for door 1 (`:658`). The same shape exists at
every door that calls `vc.composedID()` and drops on the answer (`:851`, `:904`, `:938`, `:1028`,
`:1285`, `:1644`, `:1875`), because none of them holds `secMu` across the test and the drop. I measured
door 1; I did not measure the other seven, and I am not claiming their rate.

---

## 3. ITEM (3) — THE BYSTANDER CONTROL: BOTH HALVES HOLD

**My own mutant, not the parent's.** M1 replaces the shape-door's token'd, id-scoped drop with a
link-wide drop of every L3 record and its sealed label in one critical section (`P3183-M1`):

    PATCHED
    marker_on_disk=1
    BUILD_RC=0

    --- PASS: TestP3182_CleartextDowngradeDropsRecord
    --- PASS: TestP3182_SeqFaultUnregisteredDropsRecord
    --- PASS: TestP3182_SeqFaultRegisteredDropsRecord
    --- PASS: TestP3182_NotEnvelopeDropsRecord
    --- PASS: TestP3182_RouteVerifyDropsRecord
    --- PASS: TestP3182_AdmitInboundHoldsChannelAndRecord
    --- FAIL: TestP3182_BystanderRecordSurvivesRefusal
    pass=6 fail=1

    p3182_orphan_doors_test.go:456: C2: bystander record "relay/p3180-r1/p3180-never-locked"
        installed BEFORE the refusal: survived=false
    p3182_orphan_doors_test.go:456: LINK-WIDE DROP: the refusal for another channel's keys took the
        bystander's record — this is the blanket teardown the control exists to exclude

Exactly one RED, it is the bystander cell, and the mutant builds first. Restored and re-verified FROM
DISK, then the cells re-run:

    $ git checkout 7fad2d9 -- internal/server/relay_ws.go
    $ grep -c 'P3183-M1 LINK-WIDE DROP MARKER' internal/server/relay_ws.go   -> 0
    $ git status --porcelain                                                  -> (empty)
    --- PASS x7, ok ... 4.969s

**The fixture assertion, verified as asked.** The cell Fatal()s if the bystander's record is absent
before the refusal — and I proved that branch is live rather than reading it. M4 skips the bystander
install (`P3183-M4`, BUILD_RC=0) and the cell aborts instead of passing:

    --- FAIL: TestP3182_BystanderRecordSurvivesRefusal
    p3182_orphan_doors_test.go:432: FIXTURE: the bystander's record is not installed before the
        refusal — this cell cannot detect a link-wide drop

A broken fixture cannot masquerade as a pass. Scored HOLDS, on my mutant and my fixture break.

---

## 4. ITEM (4) — THE `admitInbound` MODEL: BOTH TEARDOWN PATHS DO FIND IT; THE RETAIN HAS NO EXPIRY

The model claims refuse-and-keep is safe because the channel stays in `session.channels` and "both
teardown paths that cover a negotiated channel still find it". Reading the two paths at 7fad2d9:

- `relay_ws.go:1642` `channel_close`, unregistered branch: `vc.agentID == ""` -> `composedID()` ->
  `dropL3SessionOwnedBy` -> `dropSealedSession`. Reached, and it is the path the cell drives.
- `relay_ws.go:1872-1879` `cleanupRelaySession` (link loss): iterates EVERY entry of
  `session.channels` under `channelsMu`, and for `vc.agentID == ""` drops the record. Not gated on the
  registered `sweep` list, so a channel sitting at the admit refusal is in it.

So the reachability half of the model HOLDS on code, and the cell measures the first half end to end.
My own mutant proves the cell has a failure mode — M9 makes the refusal do what the model forbids
(drop + release) and the cell goes RED with both halves quoted (`P3183-M9`, BUILD_RC=0):

    F: after the :1240 admission refusal: recordHeld=false channelHeld=false (model: refuse-and-keep)
    MODEL VIOLATED: the admission refusal dropped or released state (false/false) ...
    --- FAIL: TestP3182_AdmitInboundHoldsChannelAndRecord (0.96s)

**The brief's second half — can a peer that never retries hold a record forever?** I searched for a
reaper and there is none:

    $ grep -rn 'time.AfterFunc|reap|idleChannel|channelIdle|cleanupIdle' internal/server/relay_ws.go
        internal/server/relay_blind.go internal/server/forward_uplink.go   -> (no output)
    $ grep -n 'Ping/pong|idle' internal/server/relay_ws.go   -> :570, :1970 — link liveness only

Link liveness is ping/pong on the RELAY link; it says nothing about a channel that is open, unadmitted
and silent. So: a peer that registers into the limiter's refusal and then sends nothing holds its
composed record for the process life, and every later handshake for that name on that link is answered
RELAY_CHANNEL_ALREADY_SEALED — the exact outcome the model calls safe because it is "transient". The
refusal is transient; the retention is not. Nothing collects it unless the peer itself closes the
channel or the link dies.

Scored: the *release* half HOLDS (both teardown paths do find it, measured). The *safety* argument
DOES-NOT-HOLD as stated — "eventually collected" is conditional on the peer cooperating, which is the
assumption the whole orphan class exists because it cannot be relied on. This is a model-comment and a
finding, not a code defect: no shipped posture makes it worse than the pre-existing behaviour.

---

## 5. ITEM (5) — THE ENUMERATION: NO ROW MIS-CITED, BUT IT CANNOT EXPRESS THE FAILURE THAT MATTERS

Re-grepped at both pins myself, production files only:

    BASE f1391d4:  refuseRelayChannel 18   releaseRefusedRelayChannel 5   dropL3Session 10
                   dropL3SessionOwnedBy 7   total 40
    HEAD 7fad2d9:  refuseRelayChannel 18   releaseRefusedRelayChannel 5   dropL3Session 8
                   dropL3SessionOwnedBy 14  total 45

The brief's 40 at f1391d4 is reproduced exactly. The parent's summary says the re-grep "found no site
P31-81 missed". I did not find a *call site* missed either — but I found a row that is **wrong in
substance**, and it is the row that matters:

**Row #17 (`channel_close`, registered) cannot happen at this head.** At 7fad2d9 `admitInbound` is
called before the identity flip at `:1349`, and a refusal there `continue`s with `vc.agentID` still
`""` (`:1367` writes it only after admission). So a channel that reached "registered" passed admission,
and a channel that was refused at `:1349` is unregistered and is covered by `:1642`. Row #17's "out of
class, owned-gated, unchanged" is fine as a description; what is missing is the row that says **the
admit refusal is the only refusal in the terminal band that leaves the channel open**, which the table
records as a model (#15) rather than as the reachability question it is (see §4).

**Two further gaps in the table's own terms:**

1. **The door-1 race is not a row at all.** Every row of §2's table is a *path*; the finding in §2 of
   this artefact is a *property of every path* — the drop is decided on a value another goroutine is
   still writing. A twenty-row table of doors reads as complete while a whole class of failure (the
   door fires and its drop is a no-op) is invisible in it. That is the same failure mode this chain
   keeps finding: a list that names doors, not states.
2. **`relay_sec.go:509/:537` are classified "owns the id outright" and that is true of the ARGUMENT,
   not of the MAP.** `dropL3Session(composed)` deletes whatever record currently sits under
   `relay/<link>/<name>`, with no ownership test. The path that legitimately owns the id it composed
   can therefore still take a replacement's record if a replacement installed under the same composed
   id in the window. I did not build that cell, so I am not claiming it fires; I am claiming the §1
   sentence "the one legitimate bare-drop case" is a claim about the caller, and the function it calls
   offers no such guarantee.

Scored: enumeration DOES-NOT-HOLD as complete. No mis-cited line, one row whose importance is
mis-stated, and one class of failure the table's structure cannot express.

---

## 6. ITEM (6) — THE SUITE: MY NUMBERS, BOTH DIRECTIONS, AND A FLAKE THE PARENT SWEPT

Both runs in the background, `-v`, one at a time (never two suites concurrently — the brief's rule and
the reason is in my own log: 10440 / 12407 `uplink re-dial attempt` lines).

    HEAD 7fad2d9  /opt/data/tmp/probe123/p3183_SUITE_HEAD.log   FAIL  549.753s  rc=1
                  881 RUN, 668 PASS, 12 FAIL, 3 SKIP
    BASE f1391d4  /opt/data/tmp/probe123/p3183_SUITE_BASE.log   FAIL  485.430s  rc=1
                  881 RUN, 743 PASS, 16 FAIL, 3 SKIP
                  (base tree = wt-p3183base, f1391d4 + internal/server/p3182_orphan_doors_test.go
                   copied from 7fad2d9 — the only difference between the two trees)

    FAIL sets, diffed:
      HEAD (12): TestCredentialExec_{Negatives,RedactsAllSinks}, TestP1904_{...}x2,
                 TestP19R26_{...}x3, TestP2107_RotationReformsOneNodeOnly,
                 TestP2108_{DeadHopStaysNamed,TwoHopChain},
                 TestP3144_CycleQuiescesWithOneApplyPerNode, TestP818ExecRefusesMismatchedJobClaim
      BASE (16): the same 12, plus the five door cells:
                 TestP3182_{CleartextDowngrade,SeqFaultUnregistered,SeqFaultRegistered,
                            NotEnvelope,RouteVerify}DropsRecord

    NEW at HEAD = {TestP3144_CycleQuiescesWithOneApplyPerNode}   (not empty)
    DROPPED at HEAD relative to BASE = the five door cells (their fix landed)
    TestP1512CleanupDropsChannelsMuBeforeRelayMu: PASS in BOTH directions, quoted:
      HEAD :1619   --- PASS: TestP1512CleanupDropsChannelsMuBeforeRelayMu (0.00s)
      BASE :1592   --- PASS: TestP1512CleanupDropsChannelsMuBeforeRelayMu (0.00s)

**The parent's "NEW empty" does not reproduce.** The parent's two logs were run without `-v` and carry
no PASS lines, so its NEW/DROPPED were inferred from the FAIL set; mine are quoted from a `-v` run. The
extra name at my head is a flake, and I proved it before claiming it:

    $ go test ./internal/server -count=3 -run 'TestP3144_CycleQuiescesWithOneApplyPerNode$' -v
      HEAD: 3/3 PASS (2.12s, 2.13s, 2.10s)   ok 6.363s
      BASE: 3/3 PASS (2.21s, 2.08s, 2.17s)   ok 6.469s

So: **TestP3144 is a load-sensitive flake, NEW at the head in one run and not attributable to this
unit** (it is a revocation-cycle test; the unit touches relay_ws.go and one new test file, and the same
test passes 3/3 at both pins). Recorded, not swept — and recorded as a NEW name, not as "zero new".

Also recorded because it is the honest reading of a log I am quoting: 3 SKIPs at both pins, of which
`TestP3178_AssertionArmDropsBeforeRefusal` skips BY DESIGN (it needs `P3178_M3=1` in a tree carrying
that mutation) and says so at :291. A SKIP is not a PASS and I am not counting it as one.

---

## 7. ITEM (7) — SCOPE, AND WHETHER EVERY TEST LINE CAN FAIL

    $ git diff f1391d4..7fad2d9 --numstat
    465  0   internal/server/p3182_orphan_doors_test.go
    134 23   internal/server/relay_ws.go

`+599/-23` reproduces. Of the 134 added production lines, 98 are comments and 36 are code (mechanical
split of the diff); the 36 are six copies of a five-line token'd drop plus two two-line replacements.
The comment share is high and I am not scoring it against the unit: the comments are what makes the
door set auditable, which is the deliverable this chain asked for, and each names the measured failure.
Scope on production HOLDS as minimal — no refactor, no helper invented, no unrelated file touched.

**One defect in the code share, found by gofmt, and it is a real one:**

    $ /opt/data/sdk/go1.25.0-stock/bin/gofmt -l internal/server/relay_ws.go   -> internal/server/relay_ws.go
    $ git show 7fad2d9:internal/server/relay_ws.go | grep -n '^if s.dropL3SessionOwnedBy'
    1187:if s.dropL3SessionOwnedBy(filed, vc) {
    1238:if s.dropL3SessionOwnedBy(filed, vc) {

Both token'd replacements at `:1187` and `:1238` are written at **column 0**, so the file is not
gofmt-clean. P31-82's close record says "The two column-0 lines at :1187 and :1238 in the diff looked
like a formatting defect; `gofmt -l internal/server/` returns 0 files, so they are gofmt-clean and the
suspicion is closed rather than carried." That is false at this head. My command, on the file as
committed:

    sha=f1391d4 relay_ws.go gofmt-dirty=YES  diff_lines=781
    sha=7fad2d9 relay_ws.go gofmt-dirty=YES  diff_lines=863

Note the base is dirty too (this repo's `relay_ws.go` has 781 lines of pre-existing gofmt drift, so a
repo-wide `gofmt -l` count of 87 is mostly not this unit) — but the unit's own diff ADDS 82 lines of
drift, and both lines it adds are its own. I could not reproduce the parent's `gofmt_count=0`. Their
script runs `gofmt -l internal/server/` after `cd` into a worktree at 7fad2d9; I ran that exact command
in my worktree at the same commit, with and without their pinned `GOROOT`, and it prints **87** both
ways (`gofmt -l internal/server/ | wc -l`). So the parent's zero is not reproducible from this head and
I record the mechanism as UNEXPLAINED rather than invent one: what is certain is that the file as
committed is not gofmt-clean and the close record's "suspicion closed rather than carried" rests on a
measurement that does not reproduce. Either way the claim is false and the two lines are real.

**Which test lines can be shown to fail.** Three of the seven cells I certified by mutation: the
bystander cell (M1 and M4), the model cell (M9), and the five door cells collectively (the base run,
where all five are RED for the lockout reason). Item (3)'s bystander cell and item (4)'s model cell each
have a demonstrated failure mode; the parent's claim that no cell is decoration survives for those. The
one cell I could NOT prove bites is the *door-4 route-verify* cell under load, where it failed with
`WRONG ARM: expected AGENT_ROUTE_ID_MISMATCH ... got ""` — that is a fixture/timing failure, not the
door. It passes in every quiet run at both pins. Scored: no cell shown to be decoration; one cell
shown to be timing-fragile.

---

## 8. FINDINGS AND MINIMAL FIX LIST

Blocking (must be fixed before this unit can be PASS):

1. **F1 — the drop races the install at door 1, and the fix's own 15 s window hides it.** Measured
   mechanism (§2 Part 3): the door decides on `composedID()` while the handshake goroutine is mid-install,
   drops nothing, and the record then appears with the exchange already aborted, so nothing ever drops
   it — the permanent lockout returns. Rate ≈ 1-in-2 under CPU load, 0 in quiet runs (why six units
   missed it). Minimum fix: make the door's decision and its drop atomic with respect to the install —
   either hold `secMu` across test-and-drop (a token'd drop variant that takes the compose under the
   same lock), or refuse the frame after the handshake settles, or have `releaseRefusedRelayChannel`
   drop the composed record itself when the channel owns no record yet. Any of the three, plus a cell
   that drives the door CONCURRENTLY with the handshake. The current cells drive it after the exchange
   completes and so cannot see this. **Do not fix by widening a window.**
2. **F2 — the post-refusal registration window is load-dependent even at 15 s.** §2 Part 2: the
   pristine tree still fails at 15 s under load (`CleartextDowngrade`, `RouteVerify`), and the door-1
   instrument shows the honest peer not registered inside the window after the record was correctly
   dropped. Fix F1 first; if the registration wait is still load-sensitive afterwards, the cell needs a
   longer wait or a settle signal (the server's own registry event), not a longer sleep.

Non-blocking (record corrections, no code change):

3. **F3 — `relay_ws.go` is not gofmt-clean and the close record says it is.** `:1187` and `:1238` are
   at column 0. Run `gofmt -w` and correct the close record's sentence. The parent's own
   `gofmt_count=0` does not reproduce here (same command, same commit: 87), so that check should be
   re-run rather than trusted.
4. **F4 — row #11's "TOKENED" is hygiene, not a verified door.** No control can turn it RED (M3). Say
   so in the table instead of counting it among closed doors.
5. **F5 — the `:1187` tokening has no control that distinguishes it.** The cited evidence
   (`TestP3181_OverDropThroughBindingArm`) passes identically with the token removed, and never fires
   the binding arm (`code=""`). Either build the cell that reaches the arm or say plainly that the
   tokening is unverified.
6. **F6 — the `admitInbound` model's safety sentence overstates.** The release half holds (both
   teardown paths reach an unregistered channel: `:1642` and `:1872`). Retention has no expiry and no
   reaper: a peer that never retries holds the record for the process life. The comment should say
   "collected when the peer or the link closes", not "eventually collected".

---

## 9. THE NEMESIS GATE (>=3 named hostile attacks, 0 unaddressed)

- **H1 "the token is decoration because nobody can fire the backstop."** Addressed: true, and measured
  (M3 all-green, 0 BINDING INVARIANT lines in 881x2 runs). Not treated as a defect in the code, but
  struck from the evidence (§1, F4).
- **H2 "the control that was repaired to bite still cannot bite; the failure only moved."** Addressed
  by my own mutant (M1) and my own fixture break (M4): one RED, the right cell, and a Fatal when the
  fixture is broken. HOLDS.
- **H3 "the cells pass because the doors are never exercised concurrently."** This is the attack that
  landed (§2, F1, F2): three independent load runs, an instrument showing `filed=""` at the decision,
  and the implementation's proven wait-for-`sec_sealed`-then-compose-write ordering. Unaddressed by
  the unit.
- **H4 "the enumeration is complete because the counts match."** Partly landed: the counts do match
  (40 at base), but the table is a list of paths and cannot express a class that is a property of every
  path (§5). F5/F6 are the two rows it mis-states.
- **H5 "the suite proves the unit is clean."** Refuted by my own suite: NEW is not empty
  (`TestP3144`, proven a flake at both pins), the parent's two logs were non-`-v` and its NEW/DROPPED
  were inferred, and the same suite contains the door-1 flake the widened window was meant to hide.

Recipient POV: the recipient here is the next reader of this door list and the operator whose link
gets locked out. For the operator, the user-visible consequence is unchanged under load: one readable
frame plus a slow scheduler still answered `RELAY_CHANNEL_ALREADY_SEALED` for the life of the process —
quoted verbatim from my own M8 run, not from a diff.

Drift check (triple loop): **request drift** — the unit was asked to close five orphan paths and
reclassify one; it did, and it did not wander into policy or refactors. **Implementation drift** — the
idiom is uniform at all six sites and the gate is the composed id, as the brief's own correction
required; no drift. **Verification drift** — real and material: the acceptance cells drive every door
AFTER settle, and the parent's suite logs were non-`-v`, so both the "NEW empty" reading and the
"gofmt clean" reading are inferences that the instruments contradict.

---

## 10. SCORECARD

| item | question | score | basis |
|------|----------|-------|-------|
| (1) | do the newly tokened sites hold? | **DOES-NOT-HOLD** | backstop inert by M3 + 0 log lines in 881x2; binding-arm tokening not distinguished by any cell (§1) |
| (2) | did 15 s remove an artefact or mask a defect? | **DOES-NOT-HOLD — it masks F1** | 15 s still fails under the same load; instrument shows the drop racing the install (§2) |
| (3) | does the bystander control bite? | **HOLDS** | my M1: 6 PASS / 1 FAIL, the bystander; my M4: fixture Fatal, not a pass (§3) |
| (4) | is refuse-and-keep safe? | **HOLDS for release, DOES-NOT-HOLD for safety** | both teardown paths reach it (:1642, :1872); no reaper, no expiry (§4) |
| (5) | is the enumeration right/complete? | **DOES-NOT-HOLD** | counts reproduce (40); list is paths, cannot express the state class; row #11/#15 mis-stated (§5) |
| (6) | suite both directions, flake named | **HOLDS as measurement, parent's NEW-empty does not reproduce** | HEAD 12 FAIL / BASE 16 FAIL, NEW={TestP3144} proven flake, TestP1512 PASS quoted both ways (§6) |
| (7) | minimal scope, can every cell fail? | **HOLDS on scope, DOES-NOT-HOLD on gofmt** | +134/-23 = 98 comment / 36 code; `:1187`,`:1238` at column 0, close record says clean (§7) |

---

## 11. WHAT I DID NOT DO

- No production patch. Every mutation was reverted with `git checkout 7fad2d9 -- <path>` and re-grepped
  FROM DISK; final state `marker=0 porcelain=0`. No push, no arm/close, P31-17 untouched,
  `wt-p3001` never entered.
- Neither policy question decided: blind carry-under-`require`; A3 cleartext identity-selection under
  agent-sec OFF. Both remain with the requester.
- I did not measure the door-1 race at the other seven `composedID()` drop sites, and I do not claim
  their rate (§2, stated).
- I did not build the cell that proves `relay_sec.go:509/:537` can take a replacement's record (§5,
  stated as unmeasured).
- I did not edit P31-82's artefact or close record. This file is new; the corrections above (F3, F4,
  F5, F6) are addressed to their author, not applied to their document.

---

reviewed_by: reviewer=p3182-regate (independent of P31-82's author and of its parent-authored acceptance)
verdict: FIX-FIRST
verdict_sha_of_head: 7fad2d90b484f9d93e3357a6ca0c7b560d77d37f
