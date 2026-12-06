VERDICT PASS /opt/data/tmp/probe123/P31/P31-116_CUT_GATE.md f5b21fcb6ff5ab8faf83b6da4ddf7c464a9b1aa6 test-file-only; TestP3130_ 9/9; cell -count=200 200/200; full package serial 760 PASS / 11 FAIL (= baseline 11); M2 :424 red, M3 :427 red, M4 sibling red

# P31-116 — CUT GATE at f5b21fc

**Commit:** `f5b21fcb6ff5ab8faf83b6da4ddf7c464a9b1aa6`
record_commit: see the copy commit in /opt/data/plugins/hermes_router (this artefact's landing commit)
reviewed_by: reviewer (cut gate)
verdict: PASS
verdict_sha_of_head: f5b21fcb6ff5ab8faf83b6da4ddf7c464a9b1aa6

Repo: /opt/data/tmp/probe123/wt-p3001 (branch p30-01/topology-identity; HEAD == origin == f5b21fc at entry).
Gate target: f5b21fc. Previous gated head: 39fca1b (P31-115 → FIX-FIRST, discharged F2, named this cut).
No measurement below was taken in the shared worktree. All runs in detached worktrees pinned to an exact
sha, each verified clean (`git status --porcelain` = 0) and at the intended rev before use:

    /opt/data/tmp/p3116/head      f5b21fc  (subject)
    /opt/data/tmp/p3116/base      e78ff70  (baseline)
    /opt/data/tmp/p3116/presleep  39fca1b  (pre-fix clock arm)
    /opt/data/tmp/p3116/m2 m3 m4 blind blind_m2 blind_m3 sleeparm delay_sleep delay_poll predwin gap window

Toolchain: GOROOT=/opt/data/sdk/go1.25.0-stock, GOTOOLCHAIN=local, GOPROXY=off, GOFLAGS=-mod=mod.

VERDICT PASS /opt/data/tmp/probe123/wt-p3001 f5b21fcb6ff5ab8faf83b6da4ddf7c464a9b1aa6 test-file-only; TestP3130_ 9/9; cell -count=200 200/200; full package serial 760 PASS / 11 FAIL (= baseline 11); M2 :424 red, M3 :427 red, M4 sibling red

## 1. DIFF SCOPE — PASS

    $ git diff --name-only e78ff70 f5b21fc
    internal/server/p3130_relayed_deny_test.go
    $ git diff --stat e78ff70 f5b21fc
     internal/server/p3130_relayed_deny_test.go | 118 ++++++++++++++++++++++++++---
     1 file changed, 109 insertions(+), 9 deletions(-)

No production line, no test file other than this one. The commit's own stat, and the tight range:

    $ git show --stat f5b21fc | tail -2
     internal/server/p3130_relayed_deny_test.go | 46 ++++++++++++++++++++++++++--
     1 file changed, 43 insertions(+), 3 deletions(-)
    $ git diff --numstat 39fca1b f5b21fc
    45	4	internal/server/p3130_relayed_deny_test.go

43/3 is f5b21fc against its parent 4cb9558; 45/4 is the whole 39fca1b..f5b21fc range (4cb9558 is P31-114's
comment correction, also test-only). Both are the same file. Not a discrepancy — different ranges.

Version and tag discipline:

    $ git show f5b21fc:internal/version/version.go | grep -n 'Semver ='
    21:var Semver = "1.20.6"
    $ git show 39fca1b:internal/version/version.go | grep -n 'Semver ='
    21:var Semver = "1.20.6"
    $ git tag --points-at f5b21fc
    (empty)

No bump present, so P31-108 owns the bump as briefed; nothing to block. Untagged head.

Build/vet/format on the subject tree:

    $ go build ./...   → rc=0
    $ go vet ./internal/server/ → rc=0
    $ gofmt -l internal/server/p3130_relayed_deny_test.go → (blank)

(repo-wide `gofmt -l internal/server/` lists pre-existing unformatted files unrelated to this diff; not a finding here.)

## 2. THE NEW SAMPLE POINT — PASS on all three sub-claims

Addresses as seen at f5b21fc, not copied from the brief: `p3130Site2Acted` is defined at
p3130_relayed_deny_test.go:93-107; the poll is at :402-405; the assertion block is :406-429.

### (a) The predicate covers BOTH outcomes — measured, not assumed

Two arms, in this order:

    :98      if rec.Name == claimed || rec.Status != "active" { return true }   // admission OR refusal
    :104-107 srv.mu.RLock(); vc, isVirtual := srv.conns[composed].(*virtualConn); ...
             return !isVirtual || vc.agentID == ""                              // teardown dropped the entry

Admission is observable as the row's Name being refined to the claimed value (Registry.Register updates
Name in place, registry.go:232-241, so `first` -> `second` is the only trace site 2 leaves). Refusal is
observable twice over: `rec.Status != "active"` (Unregister flips status, registry.go:306-315, never deletes)
and the conns entry vanishing (releaseRefusedRelayChannel deletes it at relay_ws.go:1856-1861).

Instrumented both arms with println at f5b21fc and confirmed each fires with the right value:

    admission run : HIT[registry] name=agent-b status=active claimed=agent-b        → PASS
    M2 run        : PREDICATE[conns] isVirtual=true
                    PREDICATE[registry] name=agent-a status=inactive               → RED

A poll that could only see admission would have exited on nothing under M2; this one exits on the refusal.
It is not admission-only.

Pre-fire check (does the predicate start TRUE on an untouched tree, which would make the poll a no-op):
`srv.conns[composed]` is installed by site 1, so the conns arm could read absent before that install. Printed
the predicate five times immediately BEFORE the second envelope was sent, three separate runs:

    PRE-SEND predicate=false   ×15   (5 per run, 3 runs)

It does not pre-fire in practice. See O2 for the residual window that makes this "in practice" and not "never".

### (b) M3's silent no-op spends its deadline and reports the correct red

M3 reduces site-2 admission to a bare `return` (relay_ws.go:2150-2153 deleted: Register, CreateSession, log).
Nothing is written, so no predicate can observe it; the loop must run out. Measured:

    --- FAIL: TestP3130_SecondSiteAdmitsUnrevoked (3.31s)
        p3130_relayed_deny_test.go:427: site-2 admission swallowed: record still names "agent-a", frame claimed "agent-b"

3.31s = the full 3s deadline plus setup, and the message is the swallowed-admission red, not a
`timed out waiting for` / deadline failure. The arm reports the correct defect the slow way, as designed.

### (c) The deadline is generous enough under load

    $ go test ./internal/server/ -run 'TestP3130_SecondSiteAdmitsUnrevoked$' -count=10 -v
    --- PASS ×10   (0.37s, 0.39s, 0.41s, 0.42s, 0.42s, 0.44s, 0.46s, 0.47s, 0.48s, 0.79s)

Re-run -count=10 with the box oversubscribed (four `yes` loops, loadavg 7.8 / 9.1 / 10.4 on 6 cores):

    --- PASS ×10   (0.08s, 0.08s, 0.08s, 0.09s, 0.12s, 0.12s, 0.15s, 0.15s, 0.19s, 0.24s)

Then 200 consecutive runs with the box oversubscribed (`yes` loops, loadavg 11.7 / 9.7 / 11.0 on 6 cores):

    $ go test ./internal/server/ -run 'TestP3130_SecondSiteAdmitsUnrevoked$' -count=200 -v
    200 PASS, 0 FAIL, EXIT=0

The poll exits on its first pass in the normal case (`POLL-EXIT iters=predicate n=1`, 5/5), so the 3s budget
is headroom, not a resting point.

## 3. MUTANTS AT f5b21fc — both RED, distinct messages, restored clean, native green

M2 — `relay_ws.go:2144`, `if s.denyDecision(agentID, info.Name)` -> `if true` (address matches the one
f5b21fc's own comment cites; the brief's :383/:386 were P31-115's TEST lines at 39fca1b, which are :424/:427
here — +41 on both, the net line delta of the range):

    --- FAIL: TestP3130_SecondSiteAdmitsUnrevoked (0.32s)
        p3130_relayed_deny_test.go:424: unrevoked re-registration NOT admitted:
        found=true status="inactive" session=false live=false

M3 — `relay_ws.go:2150-2153`, site-2 Register/CreateSession/log -> bare return:

    --- FAIL: TestP3130_SecondSiteAdmitsUnrevoked (3.31s)
        p3130_relayed_deny_test.go:427: site-2 admission swallowed: record still names "agent-a", frame claimed "agent-b"

Distinct messages, and each names the mechanism the other does not: M2 is caught by the four admission facts
(over-block), M3 by the refined name (swallowed admission).

Restore, all mutation worktrees:

    $ git checkout -- . ; git diff --stat   → empty in m2, m3, m4, blind, blind_m2, blind_m3, sleeparm
    $ git -C head status --porcelain | wc -l → 0

Native green after restore:

    $ go test ./internal/server/ -run 'TestP3130_' -count=1 -v
    9 × --- PASS (Acceptance_RelayedRevokedAgentNeverLive, CanonicalAgentID, DeniedFailsClosed,
                  NestedRelayIDDenied, RefusalArrivesBeforeAnyFrame, RelayedRevokedAgentRefused,
                  SecondAdmissionPointDenied, SecondSiteAdmitsUnrevoked, UnrevokedRelayedAgentAdmitted)
    ok  github.com/falke-ai-circuit/probe/internal/server  2.920s

    $ go test ... -run '<both site-2 cells>' -race -count=5 → ok 4.066s, no DATA RACE

## 4. THE FALSE-RED CLAIM — NOT REPRODUCED as a loaded full-package event; the property it motivates IS proven load-bearing

Honest answer first: I did **not** reproduce the specific event the commit message quotes, and I am not
claiming it. Two full-package runs with a clock-only arm alive in the tree, both with the cell green:

    presleep (39fca1b, real pre-fix clock arm, full package) → --- PASS: TestP3130_SecondSiteAdmitsUnrevoked (0.41s)
    sleeparm (f5b21fc with the poll replaced by `time.Sleep(300ms)` + the single read, full package)
                                                              → --- PASS: TestP3130_SecondSiteAdmitsUnrevoked (0.59s)
    sleeparm, 10 consecutive runs with the box oversubscribed  → --- PASS ×10  (0.39s-0.79s)

So P31-115's E4 stays E4: the commit message's `:375 site-2 admission swallowed` from a 774-cell / 819.7s
run is not reproduced by this gate either. (Both of those full-package runs were also contaminated — I ran
two suites concurrently on one box, they share /tmp/probe-servers.json, and both hit the default 10m test
timeout. See §6 for what the clean run says.)

What I did establish, on its own feet and as E1/E2, is the property being certified — with a falsifying pair
rather than an assertion. Inject 400ms of far-side latency into the real call site (`processAgentMessage`,
immediately before the deny question — a slow machine, green tree, no defect), then run the cell with each
instrument:

    OLD instrument (sleep 300ms + single read) + 400ms latency:
        --- FAIL ×5/5  p3130_relayed_deny_test.go:424: site-2 admission swallowed:
                       record still names "agent-a", frame claimed "agent-b"
    NEW instrument (p3130Site2Acted poll) + the SAME 400ms latency:
        --- PASS ×5/5  (0.63s, 0.75s, 1.10s, 1.54s, 1.70s)

Same tree, same latency, same assertion; only the sample point differs. That is the false-red class
reproduced deterministically, and it is exactly the message the commit message quotes. The clock arm is a
false-red generator under far-side delay; the poll is not. The property is load-bearing.

A second, stronger fact fell out of the same arms, and it is the real reason the change matters more than
the flake story: the clock arm is **blind to both mutants**. With the old arm restored at f5b21fc:

    blind    (old arm, green tree)  → PASS 0.48s
    blind_m2 (old arm + M2)         → PASS 0.44s      ← over-block invisible
    blind_m3 (old arm + M3)         → PASS 0.46s      ← swallowed admission invisible

The instrument f5b21fc replaces could not fail on either defect. That is why P31-112's tautology survived as
long as it did, and it is a stronger justification than the unreproduced flake. P31-108's canary premise
should be read accordingly: the pre-fix head's exposure is not "flakes sometimes", it is "cannot see the
defect at all, and false-reds when the far side is slow".

## 5. NO REGRESSION IN THE PAIR — PASS

The gated cell cannot cover the deny QUESTION; the sibling must. Measured with the bypass mutant
(`if s.denyDecision(...)` -> `if false && s.denyDecision(...)`, relay_ws.go:2144):

    --- PASS: TestP3130_SecondSiteAdmitsUnrevoked (0.10s)        ← bypass leaves the gated cell green
    --- FAIL: TestP3130_SecondAdmissionPointDenied (2.47s)
        p3130_relayed_deny_test.go:272: no control refusal arrived:
        read tcp 127.0.0.1:38556->127.0.0.1:44543: i/o timeout

The pairing holds at f5b21fc: the pos/neg control reads admission state, the sibling reads the refusal on
the wire. Neither substitutes for the other and the bypass is caught by exactly one of them.

## 6. FULL PACKAGE + BASELINE — the cell is green, the 11 are the same 11

Clean serial run at f5b21fc (this is the run the earlier contaminated ones must be read against):

    $ go test ./internal/server/ -count=1 -v -timeout 25m -p 1
    FAIL github.com/falke-ai-circuit/probe/internal/server  591.016s
    760 × --- PASS   (includes TestP3130_SecondSiteAdmitsUnrevoked, 0.11s)
    11  × --- FAIL:
        TestCredentialExec_Negatives
        TestCredentialExec_RedactsAllSinks
        TestP1904_CredentialsGetBodiesNeverCarryToken
        TestP1904_RotateAgentEndToEnd
        TestP19R26_PostRestartIdempotentRerotate
        TestP19R26_RestartKeepsRotatedToken
        TestP19R26_RotationsPersistIncrementally
        TestP2107_RotationReformsOneNodeOnly
        TestP2108_DeadHopStaysNamed
        TestP2108_TwoHopChain
        TestP818ExecRefusesMismatchedJobClaim

That is the baseline 11 P31-115 named, same names, and the cell is absent from the list. The count does not
differ, so per the brief it is reported once here and not re-raised.

Disclosure on the earlier runs: presleep and head were run **concurrently by me**, share
/tmp/probe-servers.json, and both panicked at the default 10m timeout (`TestP3151_...` / `TestP3154_...`).
Their fail lists are therefore contaminated — presleep shows `TestP2105_DirectBeatsRelayRoute` (passes
-count=3 at both endpoints: ok 0.956s / ok 0.800s) where head shows `TestP3123_EnforceRefuses...` instead.
Neither substitution appears in the clean serial run. The sleeparm run (14 fails) was additionally
oversubscribed by my own load injection. The serial run above is the only count that should be quoted.

## 7. SHAPE (G-SHAPE-FINDING)

SHAPE parallel internal/server/p3130_relayed_deny_test.go:p3130Site2Acted vs internal/server/p2104_forwardpolicy_test.go:p2104Wait

The unit adds code: a new predicate plus a 3s / 20ms poll loop that duplicates the shape of the existing
`p2104Wait` helper (p2104_forwardpolicy_test.go:64, deadline 3s, sleep 20ms — identical constants) instead of
calling it. The deviation is justified and should be kept: `p2104Wait` calls `t.Fatalf("timed out waiting
for %s")` on expiry, which is precisely the wrong red for the M3 arm (the brief and the code both require
the swallowed-admission message, not a deadline message). Naming it so the next reader does not "clean it up"
into `p2104Wait` and silently change M3's failure class.

## 8. OUT OF SCOPE — not re-raised

- P31-109_MERGE_RECONCILE.md §4 truthfulness: settled twice (P31-113, P31-115). Not touched.
- The rename/route hole at site 2 (setRelayRoute absent, routeById=true / routeByClaimedName=false after a
  re-registration): real, measured elsewhere, belongs to P31-23A and P31-17's canary. Not this merge.
- The 11 baseline failures: count unchanged (11), names unchanged. Reported once, above.

## 9. OPEN ITEMS (non-blocking — none of them changes the cut decision)

O1 (concurrency-sensitive cell, not the subject). `TestP3123_EnforceRefusesClaimedAgentItDoesNotOwn` failed
once at 0.15s in the contaminated parallel run (`head_full.log`) with "the refused channel is still in the
session channel map", and passes -count=3 at both f5b21fc (ok 0.956s) and e78ff70 (ok 0.800s); absent from
the clean serial run. Contention sensitivity in a route-verify cell, not a P31-112b regression and not this
gate's subject — but the canary should not call a single occurrence of it a merge regression.

O2 (residual window in the predicate, measured, not observed in anger). The conns arm treats "entry absent"
as "refused", but the entry is also absent between site 1's `registry.Register` and its `s.conns[agentID] = vc`
(relay_ws.go:1420 -> :1448), and `p2104Wait` returns as soon as the ROW appears — i.e. inside that gap. A
poll whose first pass lands in the gap reads `!isVirtual` = true with the row still named `first`, and would
report "admission swallowed" on a green tree. Gap measured at f5b21fc with a store-less registry: 3441, 3697,
3789, 5004, 5376 ns (5 samples). On a canary with a persisted store, `identities.Record` and the registry save
sit inside that span, so the window scales to milliseconds. Never observed: 200/200 green, plus PRE-SEND
predicate=false ×15. The one-line tightening, if anyone wants it: require `rec.Name == claimed` as the only
admission signal and let the refusal arms be evaluated only after the same 20ms interval has elapsed once
(so "not yet installed" cannot be read as "torn down"). Not a gate block.

O3 (cosmetic, for the canary log only). The cell's own comment calls `status`, `session` and `live` "the four
facts admission produces"; three of them are site-1 facts and only `name == second` is site-2-specific. They
still kill M2 (the teardown flips them), so the control works; the prose is loose, the mechanism is not.

## 10. CUT AUTHORISATION

The cut head is **f5b21fc** (`f5b21fcb6ff5ab8faf83b6da4ddf7c464a9b1aa6`) and **v1.20.7 may be cut from it**,
subject to P31-108 — which is parked on an operator decision (fork-vs-merge for the release) and has nothing
to do with this gate.

Basis: test-file-only range, no version bump, no tag; the sample point is a predicate over both outcomes
rather than a clock (both arms instrumented and seen firing); M2 and M3 each go red with their own message;
the bypass mutant is caught by the sibling and by the sibling alone; the cell survives 200 loaded runs and the
full package serial shows the baseline 11 and nothing else; and the property being certified was shown
load-bearing by a bad-instrument/good-instrument pair at identical far-side latency.

Narrower than the commit message claims, and stated so: the loaded full-package false red is **not
reproduced** (E4 remains E4). The change is still correct and still necessary — because the instrument it
replaces is blind to both mutants, which the latency experiment demonstrates directly.
