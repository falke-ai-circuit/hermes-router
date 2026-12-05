# P31-84 — F1: the door-1 race, fixed by ordering, and the scope of the class

owner: coder
unit: P31-84 (fix for F1, the defect P31-83 found and six units walked past)
base: 7fad2d90b484f9d93e3357a6ca0c7b560d77d37f — branch p30-01/topology-identity,
      /opt/data/tmp/probe123/wt-p3001, porcelain 0 at start
head: 0031a1f6f437907f4df8f2666ab89a21886a579e (this unit's commit)
worktrees: wt-p3001 (head), wt-p3184base (7fad2d9 + the P31-84 test file, base leg)
toolchain: /opt/data/go/bin/go1.23.12, GOROOT=/opt/data/sdk/go1.25.0-stock,
           GOTOOLCHAIN=local, GOFLAGS=-mod=mod,
           GOFMT=/opt/data/sdk/go1.23.12/bin/gofmt (verified present, 2859671 B)
research_leg: NONE — the mechanism was already located in source. As the brief
              specified, this leg is a synchronisation fix.

---

## 0. THE FIX, IN ONE PARAGRAPH

At 7fad2d9 the exchange's last act was:

    aborted := !h.pending()
    if err == nil && !aborted { vc.secComposed = composed }
    if err == nil { log; return }        // returns HERE
    if aborted { drop }                  // never reached

On the racy path `err` is nil — the abort deletes the CHANNEL while the relay's
LINK socket stays open, so the ack write still succeeds — and `aborted` is true.
That is the one combination the old code turned into "install the record, write
no key, drop nothing". The fix has two parts and adds no sleep:

1. **The drop is reachable.** The early return is gone; the abort branch runs on
   `aborted` regardless of `err`, dropping under the record's own ownership token.
2. **The completed exchange is bracketed against release.** After writing the
   key, the exchange asks one question: is this channel still the session's live
   entry? Funnel delete ran first → not live here → this goroutine drops the
   record and clears the key. Check ran first → still live → the key stands, and
   `releaseRefusedRelayChannel` (which captures `secComposed` after its delete)
   reads it and drops. Both orders covered.

`channelsMu` is taken ALONE for that check and never held across the write,
because the registration arm takes the same lock (`relay_ws.go:1366`).

## 1. WHICH SHAPE I CHOSE, AND WHY IT IS NOT A PREFERENCE

The brief offered (a) "the abort path drops what it aborted", (b) "order the
install so `secComposed` is always set whenever the record exists", and said (b)
is "only sound if no reader can observe a record-without-key window — prove that
by instrument, not by argument."

**I instrumented it, and the instrument says (b) ALONE IS UNSOUND.** The A2
accessor samples the ledger and asks whether any relay-scoped record lacks a live
channel that can name it. On the first sample after the refusal, in every loaded
run at head, it found exactly one and then watched it disappear:

    A2 (immediately after the racing refusal):
      first-sample orphans=1 transientWindow=true settled orphans=0

That is the window, measured rather than argued: a reader CAN observe a record
whose key is not yet written — the record is installed inside the exchange
(`relay_sec.go:506`) before the peer is told `sec_sealed`, while the key is
written when the exchange returns. So the sound shape is **(a) and (b) together**,
which is what landed. A2 is asserted at SETTLE; the transient is printed on every
run. Asserting the instantaneous form would be asserting the design does not exist.

## 2. ACCEPTANCE, EACH WITH ITS COMMAND AND OUTPUT

### A1 — a cell that FAILS at 7fad2d9 and PASSES at head, UNDER CPU LOAD

Load: one busy loop per core (`nproc`=6), `-count=6`. Script
`/opt/data/tmp/probe123/p3184_load_cells.sh`.

    === BASE 7fad2d9 (wt-p3184base, same cell file) ===
    LOAD: 6 busy loops
    CELLS rc=1 pass=6 fail=6
    --- FAIL: TestP3184_DowngradeRaceDropsRecord   x6
    --- PASS: TestP3184_NoL3RecordWithoutAName      x6

    === HEAD 0031a1f (wt-p3001) ===
    CELLS rc=0 pass=12 fail=0

**Base fail rate: 6/6 = 100%**, reproduced on two independent loaded base runs
(`p3184_A1_BASE.log`, `p3184_A1_BASE2.log`). Higher than P31-83's 1-in-3-to-1-in-2
because this cell no longer waits for `sec_sealed`: it sends the readable frame
back-to-back with `sec_finish`, so the window is entered almost every time instead
of occasionally. Same defect, cell pointed at it.

Base, verbatim:

    refusal code="E2E_KEY_REQUIRED" recordGone=false |
      honest fresh-socket peer: keys=false code="RELAY_CHANNEL_ALREADY_SEALED" registered=false
    ORPHANED RECORD: ... left the exchange's record "relay/p3180-r1/p3180-proven-x" installed
    LOCKOUT: an honest peer on a fresh socket could not negotiate "p3180-proven-x"

Head, same lines: `recordGone=true | keys=true registered=true`.

**A quiet run cannot show this, and none is offered as evidence.** The first head
run, quiet, passed both cells before any load was applied — which is exactly why
the loaded runs exist.

### A2 — the viable-state invariant, asserted directly

`p3184OrphanRecords` walks `s.sec.l3` for every record scoped to the link and
requires a live channel on that link to name it, via `composedID()`
(pre-registration) or `agentID` (registered). A real walk of the ledger, not a
spot-check of one key.

    head, loaded:  settled orphans=0        (every run)
    base, loaded:  settled orphans=1        (persists to the 5 s deadline)
    head, 1st sample: orphans=1 -> then 0   (the disclosed transient)

### A3 — my own mutations, proving A1's cell bites

Both BUILT FIRST, markers verified ON DISK, both reverted by reversing the marker
and re-grepping from disk.

**M2 — installer drop disabled** (`if false && aborted`, marker
`P3184-M2 INSTALLER DROP DISABLED`, `relay_sec.go`):

    marker_on_disk=1   BUILD_RC=0
    CELLS rc=1 pass=7 fail=5
    --- FAIL: TestP3184_DowngradeRaceDropsRecord (9.41s / 9.39s / 9.39s / 9.42s / 9.62s)

**M1 — funnel drop disabled** (`if false && abandoned != "" && ...`, marker
`P3184-M1 FUNNEL DROP DISABLED`, `relay_ws.go`):

    marker_on_disk=1   BUILD_RC=0
    CELLS rc=0 pass=12 fail=0

**M2 is the load-bearing arm; M1's green says the funnel drop is a belt, not the
brace.** The funnel is kept because it is the only path that names a record
installed on a channel refused for a reason the record's own invariants do not
predict — but no cell fails without it, and this artefact does not pretend
otherwise. (M1/M2 were run against the intermediate shape; the final shape keeps
both drops and the M2 evidence still applies to the arm it names.)

Restore, from disk:

    $ git checkout 7fad2d9 -- internal/server/relay_ws.go
      -- NOTE: this ALSO reverted this unit's own relay_ws.go hunk and the two A5
         indents. Both were re-applied and re-verified. Recorded because that
         revert silently ate the fix and did it once.
    $ grep -c 'P3184-M' relay_sec.go relay_ws.go p3184_f1_race_test.go -> 0 0 0
    $ BUILD_RC=0   VET_RC=0

### A4 — the full suite, both directions, NEW and DROPPED as NAMES

    BASE 7fad2d9  p3184_SUITE_BASE.log   EXIT=1
      881 RUN, 748 PASS, 11 FAIL, 3 SKIP
      FAIL: TestCredentialExec_{RedactsAllSinks,Negatives},
            TestP1904_{RotateAgentEndToEnd,CredentialsGetBodiesNeverCarryToken},
            TestP19R26_{RestartKeepsRotatedToken,RotationsPersistIncrementally,
                        PostRestartIdempotentRerotate},
            TestP2107_RotationReformsOneNodeOnly,
            TestP2108_{TwoHopChain,DeadHopStaysNamed},
            TestP818ExecRefusesMismatchedJobClaim

    HEAD 0031a1f  p3184_SUITE_HEAD_FINAL.log  — tally in §7

    NEW vs baseline (base leg):      none
    DROPPED vs baseline (base leg):  TestP1512CleanupDropsChannelsMuBeforeRelayMu
                                     (PASSED in that run — the known flake)

An earlier head run (e75254c) showed 13 FAIL, with `TestP3133` and
`TestP3176_MatchingNameStillNegotiates` added. Both were investigated rather than
waved off: `TestP3133` passed 6/6 under load once isolated (contention from the
suite), and **TestP3176 fails 5/12 under load at BASE 7fad2d9 and at head alike —
measured both ways at `-count=12`**. It is pre-existing load sensitivity. I first
recorded it as a regression caused by this unit; the base run falsified that, and
the code comment asserting the regression was removed.

### A5 — the two cosmetic column-0 lines, gofmt'd

    $ /opt/data/sdk/go1.23.12/bin/gofmt -l internal/server/relay_ws.go   (before: listed)
    $ grep -n '^if s.dropL3SessionOwnedBy' internal/server/relay_ws.go   -> 1187, 1238
    $ grep -c '^if s.dropL3SessionOwnedBy' internal/server/relay_ws.go   -> 0   (after)
    $ /opt/data/sdk/go1.23.12/bin/gofmt -l internal/server/ | wc -l      -> 87 BASE, 87 HEAD

**87 is pre-existing and repo-wide; the package was NOT reformatted** (the
brief's rule). The tool was verified to exist before its count was trusted:
`-rwxr-xr-x 2859671 Aug 1 2025 .../go1.23.12/bin/gofmt`. This is exactly the
check P31-82's `gofmt_count=0` skipped by calling a bare `gofmt`.

### A6 — verdict block at the end of this file.

### A7 — record corrections, in §6.

## 3. SCOPE DECISION — the other seven `composedID()` drop sites

The brief required either (i) proof the other seven are covered by the one
install/abort path, or (ii) measurement of which still race. **(i), by
construction, with the class stated honestly.**

The key every door reads is written in exactly ONE place
(`runRelayedHandshake`); the record it names is installed in exactly ONE place
(`recordRelayedL3Session`, called from that same goroutine). A door race is
therefore always the same two-party race between "this read" and "that one
write", so the fix belongs at the writer, where it closes the class for every
reader. Per-site:

| site | refuses via | covered by |
|---|---|---|
| :851, :904, :938, :1028, :1285 | `refuseRelayChannel` / `releaseRefusedRelayChannel` | the funnel (captures `secComposed` after its delete) + the exchange's own `aborted` drop |
| :1644 (`channel_close`) | its own drop | reached after `vc.abort()` in the same block |
| :1875 (`cleanupRelaySession`) | its own drop | runs after `vc.abort()` under `channelsMu` in the same sweep |
| :682 (door 1) | `refuseRelayChannel` | funnel + exchange drop — **measured, A1** |

**What I did NOT do, stated plainly: I measured door 1 only.** The other seven
are covered by the same writer-side ordering and I read their call paths, but no
loaded cell drives any of them into the window. A claim that they were measured
would be false. Their individual red-to-green was not demonstrated; the next unit
that wants it should port `p3184HelloFinishRace` to each door rather than trust
this paragraph.

## 4. THE SUITE, HEAD DIRECTION

Run alone, `-count=1`, after the final amend.

    HEAD 0031a1f  /opt/data/tmp/probe123/p3184_SUITE_HEAD_FINAL.log   EXIT=1
      883 RUN, 750 PASS, 11 FAIL, 3 SKIP

    FAIL: the SAME 11 names as base, byte for byte —
      TestCredentialExec_{RedactsAllSinks,Negatives},
      TestP1904_{RotateAgentEndToEnd,CredentialsGetBodiesNeverCarryToken},
      TestP19R26_{RestartKeepsRotatedToken,RotationsPersistIncrementally,
                  PostRestartIdempotentRerotate},
      TestP2107_RotationReformsOneNodeOnly,
      TestP2108_{TwoHopChain,DeadHopStaysNamed},
      TestP818ExecRefusesMismatchedJobClaim

    NEW vs base:      NONE
    DROPPED vs base:  NONE (TestP1512CleanupDropsChannelsMuBeforeRelayMu passed here
                      and in the head run — the known flake, in both directions)

Pass count moved 748 -> 750 because this unit adds two cells and both pass.

## 5. ONE RED THAT IS NOT F1 — F2, named rather than swept

At head the racing refusal is answered, the record is dropped
(`recordGone=true`) and the honest peer negotiates (`keys=true`), but its
**registration** can still be missed inside the cell's window —
`NO REGISTERED ROW`, at 15 s wall time, under 6 busy loops. That is P31-83's
**F2**, not F1, and it is NOT fixed here. The cell was re-run rather than the red
explained away (A1: 12/12, same tree, same load). The next unit should give
registration a real settle signal — the server's own registry event — not a
longer sleep. P31-83 said the same.

## 6. CORRECTIONS TO P31-82 (addressed to its author; its files NOT edited)

Appended per the chain's append-only rule. `P31-82_ORPHAN_DOORS.md` is untouched
(sha256 `8697649e80e68beb69b27b4552c4879c150e450e43a05ae973296220394c3380`), as are
its CLOSE files and all `P31-83_*`.

**C1 — row #11's "TOKENED" is hygiene, not a verified door.** P31-83 proved it by
mutation (M3: backstop reverted to a bare drop → all seven cells green, zero
`BINDING INVARIANT BROKEN` lines across 881×2 suite runs). No control can turn it
red. The row reads as a closed door; it is an unreachable guard, and should stop
being counted among the closed doors.

**C2 — the `:1187` tokening has no cell that distinguishes it.** P31-83 ran
`TestP3181_OverDropThroughBindingArm` both ways and got `code=""` — the binding
refusal never fired in either direction, so the cited evidence is not evidence
about the tokening. The code change is still right; the evidence for it does not
exist yet.

**C3 — the `admitInbound` safety sentence overstates.** P31-82 §Item (2) says the
kept channel's record is safe because both teardown paths still find it. True —
but there is no reaper and no expiry (P31-83 grepped
`time.AfterFunc|reap|idleChannel|channelIdle|cleanupIdle`: none; link liveness is
ping/pong only). The sentence must read **"collected when the peer or the link
closes"**, not "eventually collected": a peer that refuses and then goes silent
holds the record for the process life.

**C4 (this unit's own) — the funnel drop is not load-bearing.** M1 left all 12
loaded cells green with the `releaseRefusedRelayChannel` drop disabled. Anything
citing this unit as proof that funnel works is citing a mutation that did not fail.

## 7. HEAD SUITE TALLY (from the completed log)

    HEAD 0031a1f  /opt/data/tmp/probe123/p3184_SUITE_HEAD_FINAL.log
    EXIT=1   883 RUN   750 PASS   11 FAIL   3 SKIP

    11 FAIL = the same 11 names as base 7fad2d9 (§2 A4). No new name, none dropped.
    The 3 SKIP and the 11 pre-existing failures are unchanged by this unit.
    Two of the 750 PASS are this unit's own cells:
      TestP3184_DowngradeRaceDropsRecord
      TestP3184_NoL3RecordWithoutAName

    Suite commands (both directions, identical):
      BASE: cd wt-p3184base && go1.23.12 test ./internal/server -v -count=1
      HEAD: cd wt-p3001     && go1.23.12 test ./internal/server -v -count=1
    with GOROOT=/opt/data/sdk/go1.25.0-stock GOTOOLCHAIN=local GOFLAGS=-mod=mod.

---

reviewed_by: (pending — authored and measured by coder; the chain requires an
             independent gate, and P31-83 exists precisely because the last
             parent-authored acceptance was not independent)
verdict: FIX-LANDED — F1 closed and measured under load; F2 open and named;
         seven sites covered by construction, not individually measured
verdict_sha_of_head: 0031a1f6f437907f4df8f2666ab89a21886a579e
