# P31-112 — the site-2 negative control made to bite

Unit: P31-112 [FIX-FIRST] · repo `/opt/data/tmp/probe123/wt-p3001` · branch `p30-01/topology-identity` · base `e78ff70`
Cell: `TestP3130_SecondSiteAdmitsUnrevoked` (`internal/server/p3130_relayed_deny_test.go`)
Change class: TEST-ONLY. No production line changed, no version bump, no tag, `relay_ws.go` not reformatted.

---

## 1. Why the arm that was there could not fail

The arm under the merge gate's finding (P31-111, FIX-FIRST at `e78ff70`) was:

```go
if !p2104RegistryHas(srv, composed) {
    t.Fatalf("%s lost its row on an unrevoked re-registration — the deny check over-blocked the channel principal", composed)
}
```

`p2104RegistryHas` (`p2104_forwardpolicy_test.go:53-60`) answers one question only — **does a row
with this AgentID exist in `ListAgents()`**. `Unregister` (`registry.go:306-315`) never removes a row;
it flips `rec.Status = "inactive"`. And site 1 already registered `composed` before site 2 was ever
asked. The assertion is therefore true of every possible behaviour of site 2: the row exists whether
site 2 admits, refuses, or does nothing.

That is a control that certifies the defect class the cell exists to catch. Measured below (§4) with
both mutants against the OLD arm: **PASS under M2, PASS under M3**.

---

## 2. What replaced it

`p2104RegistryHas(srv, second)` — the P31-23A arm — is untouched, verbatim, in place.

The positive arm now reads the four facts that only a real site-2 admission produces, and that
over-block or a swallowed admission destroys:

| read | who writes it | who destroys it |
|------|---------------|-----------------|
| `rec.Status == "active"` | `Registry.Register` existing-row branch, `registry.go:241` | `Unregister`, `registry.go:310` (M2) |
| `rec.Name == second` | `Registry.Register` existing-row branch, `registry.go:233` — the refinement claims `agent-b` over site 1's `agent-a` | nothing writes it (M3: the refinement never runs) |
| `srv.sessions.GetSession(composed) != nil` | `CreateSession` at site 2 (`relay_ws.go:2151`) | `sessions.RemoveSession` in `releaseRefusedRelayChannel`/`cleanupRelaySession` (M2) |
| `srv.conns[composed]` is a `*virtualConn` with `agentID != ""` | the conns install at `relay_ws.go:1448`, live because `vc.agentID` is set | `delete(s.conns, ...)` in `releaseRefusedRelayChannel` (`:1856-1861`) and `cleanupRelaySession` (M2) |

Two design notes, both deliberate:

- **`name` is the M3-discriminating read.** Status, session and conns are all already correct after
  site 1 for an *unrevoked* re-registration — they are quiet because *nothing tore down*. Only the
  Name field distinguishes "site 2 ran and refined the row" from "site 2 returned early and the row is
  exactly as site 1 left it". Site 1 writes `first`; only site 2 can write `second`.
- **`srv.conns` is read under `srv.mu`** (`server.go:48` guards the map), mirroring how
  `p2816_admission_ownership_test.go` samples it, rather than touching the map bare from the test
  goroutine.

The message split is intentional: the first `Fatalf` is the **over-block** message (found/status/
session/live), the second is the **swallowed-admission** message (name), so a red run says which
defect class fired. Both greps in §4 hit different lines.

---

## 3. Native acceptance (all commands verbatim, toolchain as pinned by the Makefile)

Toolchain note (environment fact, not a scope deviation): the Makefile pins `GOCMD=/opt/data/go/bin/go1.23.12`
(Makefile:3-4). Bare `go` on this host is go1.24.4 with `GOPATH==GOROOT=/opt/data/go` and dies inside
`$GOROOT/src/runtime/*` (`mallocHeaderSize redeclared …`). Every command below is
`env -u GOPATH GOTOOLCHAIN=local <pinned binary>`.

### 3.1 `-run 'TestP3130_' -count=1` — 9 cells, all PASS

```
$ env -u GOPATH GOTOOLCHAIN=local /opt/data/go/bin/go1.23.12 test ./internal/server/ -run 'TestP3130_' -count=1 -v
--- PASS: TestP3130_Acceptance_RelayedRevokedAgentNeverLive (2.12s)
--- PASS: TestP3130_CanonicalAgentID (0.00s)
--- PASS: TestP3130_DeniedFailsClosed (0.00s)
--- PASS: TestP3130_RelayedRevokedAgentRefused (0.08s)
--- PASS: TestP3130_NestedRelayIDDenied (0.13s)
--- PASS: TestP3130_SecondAdmissionPointDenied (0.28s)
--- PASS: TestP3130_UnrevokedRelayedAgentAdmitted (0.35s)
--- PASS: TestP3130_SecondSiteAdmitsUnrevoked (1.04s)
--- PASS: TestP3130_RefusalArrivesBeforeAnyFrame (0.11s)
PASS
ok  	github.com/falke-ai-circuit/probe/internal/server	4.116s
```

### 3.2 Neighbours `-run 'TestP3120_|TestP3132_|TestP3133_|TestP3123A_' -count=1` — PASS

```
--- PASS: TestP3120_RevokeDropsLiveDirectSession (0.02s)
--- PASS: TestP3123A_BlindHopForwardsOpaqueBytes (0.07s)
--- PASS: TestP3123A_BlindChannelHoldsNoLocalIdentity (0.14s)
--- PASS: TestP3123A_SealedChannelRefusedWhileDenyListInForce (0.09s)
--- PASS: TestP3123A_SealedChannelWithoutUplinkRefusedByName (0.03s)
--- PASS: TestP3123A_CleartextPathStillRegistersByName (0.10s)
--- PASS: TestP3123A_SecondAdmissionSiteCannotMintFromPayload (0.20s)
--- PASS: TestP3132_DirectNameCarryingRelayShapeRefused (0.10s)
--- PASS: TestP3132_RelayedNameCarryingRelayShapeRefused (0.13s)
--- PASS: TestP3132_NestedRelayNameStillRefused (0.18s)
--- PASS: TestP3132_HonestNamesUnaffected (0.31s)
--- PASS: TestP3132_ComposedIdIsServerBuilt (0.79s)
--- PASS: TestP3133_RealRelayForwardsRefusalToTheAgent (0.45s)
--- PASS: TestP3133_RealRelayRevokeClosesTheAgentsSocket (0.43s)
--- PASS: TestP3133_RefusalsDoNotGrowChannelCount (0.10s)
--- PASS: TestP3133_InnocentAgentRegistersAfterDeniedHammer (0.10s)
--- PASS: TestP3133_NamelessAgentIsRefused (0.10s)
--- PASS: TestP3133_NamelessAgentAdmittedWhenNoDenyList (0.09s)
--- PASS: TestP3133_NamedAgentStillRegisters (0.13s)
--- PASS: TestP3133_AcceptedChannelHoldsItsSlot (0.14s)
--- PASS: TestP3133_RevokeReleasesTheRelaySlot (0.06s)
--- PASS: TestP3133_LimitRefusalReleasesWithoutDenyList (0.08s)
--- PASS: TestP3133_RefusalNamesTheChannel (0.06s)
PASS
ok  	github.com/falke-ai-circuit/probe/internal/server	4.344s
```

### 3.3 build / vet

```
$ env -u GOPATH GOTOOLCHAIN=local GOFLAGS=-mod=vendor /opt/data/go/bin/go1.23.12 build ./...
BUILD_RC=0
$ env -u GOPATH GOTOOLCHAIN=local /opt/data/go/bin/go1.23.12 vet ./internal/server/
VET_RC=0
$ env -u GOPATH GOTOOLCHAIN=local /opt/data/go/bin/gofmt -l internal/server/p3130_relayed_deny_test.go
(no output — the edited file is gofmt-clean)
```

---

## 4. THE DISCRIMINATING RESULT — the control bites

Each mutant is applied at the real call site `relay_ws.go:2144` (M2) / `:2150-2153` (M3), the cell is
run, then `relay_ws.go` is restored from a pre-mutation copy and `git diff --stat` is shown empty.
Restoration is verified, not asserted: `git diff --stat internal/server/relay_ws.go` prints nothing
before each next step.

### 4.1 M2 — site 2 refuses EVERY agent_info (`if s.denyDecision(agentID, info.Name)` -> `if true`)

NEW arm — **RED**, and with the over-block message:

```
$ env -u GOPATH GOTOOLCHAIN=local /opt/data/go/bin/go1.23.12 test ./internal/server/ \
    -run 'TestP3130_SecondSiteAdmitsUnrevoked' -count=1 -v
=== RUN   TestP3130_SecondSiteAdmitsUnrevoked
    p3130_relayed_deny_test.go:372: unrevoked re-registration NOT admitted: found=true status="inactive" session=false live=false
--- FAIL: TestP3130_SecondSiteAdmitsUnrevoked (0.42s)
FAIL
FAIL	github.com/falke-ai-circuit/probe/internal/server	0.429s
```

`found=true status="inactive"` is exactly the shape the finding named: the row is present (which is
all the old arm ever asked) while the status flip, the session delete and the conns delete are all
observable.

### 4.2 M3 — site-2 admission reduced to a silent no-op

`s.registry.Register(...)` + `s.sessions.CreateSession(...)` + the log line replaced by a bare `return`.

NEW arm — **RED**, and with the swallowed-admission message (a *different* line from 4.1, so the two
defect classes are distinguishable by output alone):

```
$ env -u GOPATH GOTOOLCHAIN=local /opt/data/go/bin/go1.23.12 test ./internal/server/ \
    -run 'TestP3130_SecondSiteAdmitsUnrevoked' -count=1 -v
=== RUN   TestP3130_SecondSiteAdmitsUnrevoked
    p3130_relayed_deny_test.go:375: site-2 admission swallowed: record still names "agent-a", frame claimed "agent-b"
--- FAIL: TestP3130_SecondSiteAdmitsUnrevoked (0.45s)
FAIL
FAIL	github.com/falke-ai-circuit/probe/internal/server	0.457s
```

### 4.3 Restored — same cell GREEN, tree clean of production edits

```
$ git diff --stat internal/server/relay_ws.go
(no output)
$ env -u GOPATH GOTOOLCHAIN=local /opt/data/go/bin/go1.23.12 test ./internal/server/ \
    -run 'TestP3130_SecondSiteAdmitsUnrevoked' -count=1 -v
=== RUN   TestP3130_SecondSiteAdmitsUnrevoked
--- PASS: TestP3130_SecondSiteAdmitsUnrevoked (0.42s)
PASS
ok  	github.com/falke-ai-circuit/probe/internal/server	0.422s
```

### 4.4 The same two mutants against the OLD arm — reproduced as the gate measured them

For the record that the replacement is the thing that fixed this, and not an unrelated tree change,
the OLD cell (checked out via `git show HEAD:…` into place, M-arms identical) under the same mutants:

```
$ # old arm + M2
--- PASS: TestP3130_SecondSiteAdmitsUnrevoked (0.45s)
PASS
ok  	github.com/falke-ai-circuit/probe/internal/server	0.455s

$ # old arm + M3
--- PASS: TestP3130_SecondSiteAdmitsUnrevoked (0.93s)
PASS
ok  	github.com/falke-ai-circuit/probe/internal/server	0.933s
```

Green under both. That is the finding, reproduced end-to-end at `e78ff70`, and it is what the new arm
turns red.

---

## 5. Native cell turns red once the control bites?

No. The cell is GREEN natively (§3.1, 1.04s) with the new arm in place — site 2 does admit an
unrevoked re-registration, refines the row's Name to the claimed value, keeps the session and keeps
the live `*virtualConn`. The reds in §4 are mutant-induced only. No assertion was loosened and no
production code was touched to make this so.

---

## 6. Diff summary

```
 internal/server/p3130_relayed_deny_test.go | 52 ++++++++++++++++++++++++++++--
 1 file changed, 50 insertions(+), 2 deletions(-)
```

The 2 deleted lines are the old `if !p2104RegistryHas(srv, composed)` arm and its `Fatalf`. The
`p2104RegistryHas(srv, second)` arm (P31-23A) is byte-identical to `e78ff70`.

Open items: none. `verdict`/`reviewed_by` left PENDING — the P31-111 gate lane rules on this, not
this unit.

---

**Commit:** `18f777bfd9f192f1964e5b4aeb2cbc5068cf67df`
author: coder (test-only change; parent authored no product line)
reviewed_by: `p31-114-merge-gate-rereview`
verdict: NEEDS-REVIEW
verdict_sha_of_head: `18f777bfd9f192f1964e5b4aeb2cbc5068cf67df`
review_status: PENDING INDEPENDENT READ — P31-114 is the gate lane. The header above records the
parent's measurement (both mutants RED by independent re-run, native green 9/9, diff test-only
+50/-2); it is not an independent review and must not be read as one.
