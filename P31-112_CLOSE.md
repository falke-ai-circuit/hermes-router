# P31-112 — CLOSE

**Commit:** 18f777bfd9f192f1964e5b4aeb2cbc5068cf67df
base: e78ff70ae26d1b969495c6cfb186ce6e635d3978 (P31-109 merge; the head the P31-111 gate ruled FIX-FIRST on)
repo: /opt/data/tmp/probe123/wt-p3001 · branch p30-01/topology-identity · porcelain 0 · pushed
docs repo: /opt/data/plugins/hermes_router · branch test/universal-lane-config
artefact: P31-112_CONTROL_FIX.md (this repo) / /opt/data/tmp/probe123/P31/P31-112_CONTROL_FIX.md,
  sha256 13eb84c900c3c69d7255366746c2588b758308c4d021a6f113a18290d9612d52, 10495 B on both sides
author: coder=merge-gate-fix
reviewed_by: PENDING (P31-111 merge-gate lane)
verdict: PENDING
verdict_sha_of_head: 18f777bfd9f192f1964e5b4aeb2cbc5068cf67df

## Delivered — TEST-ONLY, one file

    $ git -C /opt/data/tmp/probe123/wt-p3001 diff --numstat e78ff70..18f777b
    50  2  internal/server/p3130_relayed_deny_test.go

The 2 removed lines are the tautological arm and its `Fatalf`. No production byte changed: `relay_ws.go`
was mutated, exercised and restored three times during the measurement, and `git diff --stat
internal/server/relay_ws.go` printed nothing after every restore. No version bump, no tag, no reformat —
the pre-existing 863-line gofmt drift in relay_ws.go is untouched.

**Why the old arm could not fail.** `p2104RegistryHas` (p2104_forwardpolicy_test.go:53-60) asks only
whether a row with that AgentID exists. `Unregister` (registry.go:306-315) never removes a row — it flips
`Status` to `"inactive"` — and site 1 registered `composed` before site 2 was ever asked. Row existence
is therefore invariant under every possible behaviour of site 2.

**What replaced it — four reads a real admission produces and over-block/swallow destroy:**

| read | writer | destroyer |
|---|---|---|
| `Status == "active"` | `Registry.Register` :241 | `Unregister` :310 (M2) |
| `GetSession(composed) != nil` | `CreateSession` at site 2, :2151 | `RemoveSession` in `releaseRefusedRelayChannel`/`cleanupRelaySession` (M2) |
| `conns[composed]` is a `*virtualConn` with `agentID != ""` | install at :1448 | `delete(s.conns,…)` :1856-1861 and the cleanup sweep (M2) |
| `Name == "agent-b"` | the refinement at :233 — site 1 wrote `agent-a`, only site 2 writes `agent-b` | nothing writes it (M3) |

`conns` is read under `srv.mu` (server.go:48 guards the map), the way `p2816_admission_ownership_test.go`
samples it — not bare from the test goroutine. The `p2104RegistryHas(srv, second)` arm, the P31-23A guard,
is byte-identical to its `e78ff70` form; only its line number moved (330 → 378). The two `Fatalf` lines
are distinct so a red run names the defect class by output alone.

## Suite — executed at 18f777b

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
    ok  github.com/falke-ai-circuit/probe/internal/server  4.116s

Neighbours `-run 'TestP3120_|TestP3132_|TestP3133_|TestP3123A_'`: 24 of 24 PASS (4.344s).
`build ./...` rc=0, `vet ./internal/server/` rc=0, `gofmt -l` on the edited file prints nothing.
Full transcripts in the artefact §3.

Toolchain: the Makefile pins `GOCMD=/opt/data/go/bin/go1.23.12` (Makefile:3-4). Bare `go` here is
go1.24.4 with `GOPATH==GOROOT=/opt/data/go` and dies inside `$GOROOT/src/runtime/*`; every command above
is the pinned binary with `env -u GOPATH` — an environment fact, not a scope deviation.

## The discriminating result

    M2  relay_ws.go:2144  `if s.denyDecision(agentID, info.Name)` -> `if true`
        RED   p3130_relayed_deny_test.go:372: unrevoked re-registration NOT admitted:
              found=true status="inactive" session=false live=false
        -> the over-block message, and `found=true` is precisely the fact the old arm read as success

    M3  site-2 `Register` + `CreateSession` + log line -> a bare `return`
        RED   p3130_relayed_deny_test.go:375: site-2 admission swallowed:
              record still names "agent-a", frame claimed "agent-b"

    restored -> GREEN  --- PASS: TestP3130_SecondSiteAdmitsUnrevoked (0.42s)

**Old arm under the same two mutants, reproduced at e78ff70 in this turn:** M2 -> PASS (0.45s),
M3 -> PASS (0.93s). Green under both. That is the gate's finding re-measured, and it is what the new arm
turns red.

The cell is GREEN natively with the new arm: site 2 does admit an unrevoked re-registration, refines the
row's Name, keeps the session and keeps the live `*virtualConn`. The reds are mutant-induced only — no
assertion was loosened and no production line was touched to produce that green.

## Open item

None from this unit. Whether the control is now adequate is the P31-111 lane's call. Two carried-forward
P31 items are unchanged here and not this unit's booking: P31-103_UNIT.json's FIX-FIRST verdict against
an already-repaired close, and the nineteen P31-77..94/98 closes on disk in no commit.

---

reviewed_by: PENDING (P31-111 merge-gate lane)
verdict: PENDING
verdict_sha_of_head: 18f777bfd9f192f1964e5b4aeb2cbc5068cf67df
