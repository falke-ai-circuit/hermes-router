# P28-12 — independent review of the P28-11 mutex-lifecycle fix

Unit: P28-12 (review leg; implemented by P28-11, closed NEEDS-REVIEW `reviewed_by: pending-p28-12`)
Reviewer: reviewer (verification lane)
Head reviewed: `d7d0741595bb4a39fe34115106af727041ed2642` (`d7d0741`), branch `p28-09/sealed-frame`
Parent: `9d5ac447687dc9c26f418032234691b32c23d9df` (`9d5ac44`), off tag `v1.20.3` = `8a8be1d`
My worktree: `/opt/data/tmp/probe123/wt-p2812` (detached at `d7d0741`; removed at the end)
Pre-fix worktree: `/opt/data/tmp/probe123/wt-p2812-pre` (detached at `9d5ac44`; removed at the end)
Environment for every run:
`export GOROOT=/tmp/r0c/goroot PATH=/tmp/r0c/goroot/bin:$PATH GOPATH=/opt/data/gopath GOTOOLCHAIN=local GOFLAGS=-mod=vendor`

Coordinate note: the P28-11 artefact's line numbers are stale, as the brief warned. Actual coordinates at
`d7d0741`, used below: `connWriteLock` `server_ws.go:74`, `writeAgentFrameLocked` `:46`,
`writeForwardRefusal` `forward_policy.go:464`, call sites `server_ws.go:267` (nil) and `:341` (`writeMu`),
deletes at `server_ws.go:331`, `:438`, `relay_ws.go:565`, `:612`.

VERDICT FIX-FIRST /opt/data/tmp/probe123/P28-12_REVIEW_MUTEX.md d7d0741 regression 1/1 PASS at head + 1/1 FAIL at parent, R5 24/24, P2805 6/6, R6 3/3 FAIL at both heads, build+vet 0

---

## R1–R6

| # | Settlement | Method | Evidence from disk | Verdict |
|---|-----------|--------|--------------------|---------|
| **R1** | Nobody deletes a mutex they did not create | Read `connWriteLock` and all four `delete(s.connWriteMu, …)` sites; then a scratch probe driving two concurrent arrivals of one id | Sequential duplicate-arrival case is fixed: `server_ws.go:329` deletes only when `muCreated`; `:438` deletes only when `s.conns[agentID] == conn`; `relay_ws.go:565/:612` are unguarded (see F1). **Residual live-mutex strip REPRODUCED on the changed line**: an arrival that DID create the entry deletes it while a different connection has since registered and now owns it — `RACE REPRODUCED: live conn in s.conns, connWriteMu entry GONE (armed mu=0xc00022c060)` (verbatim, probe below). `created` is not ownership at delete time. | **FAIL (blocking, B1)** |
| **R2** | The helper cannot deadlock | Two call sites only (`grep -rn "writeForwardRefusal("`, vendor excluded); read both; read helper body | `forward_policy.go:464-473`: locks only the mutex it was handed, never looks one up; callers are `server_ws.go:267` (nil, pre-registration, no id parsed, socket not in `s.conns`) and `:341` (`writeMu`, unlocked at the call — the arrival path arms before `forwardArrival` and never locks around it). No third caller. `s.mu` is released at `:332` before the refusal; no `s.mu` is held across any socket write (`:26-34`, `:50-58` release before `WriteMessage`). | **PASS** |
| **R3** | The O1 fold changed no behaviour | Re-read the `9d5ac44..HEAD` diff of the pong and refusal paths; re-grep `conn.WriteMessage` / `.WriteJSON` across `internal/server/*.go`; classify every agent-ward site | Byte-level behaviour identical in both bypasses: `virtualConn` still written bare (`:47-49`, it locks `session.writeMu` inside `relay_ws.go:143/:162`); `mu == nil` still writes bare (`:53-55`), which is what the pong path did in its `else` branch before the fold (`diff`, pong hunk). Classification of every agent-ward writer is in the table below — no unlocked agent-ward site remains on the direct path; the only bare writes left are the declared pre-registration fallback and the nil-entry fallback that the R1 residual can create. | **PASS (with R1 caveat)** |
| **R4** | The regression cell discriminates | `TestP2811_RefusedArrivalKeepsLiveConnMutex` at HEAD; then at `9d5ac44` with only the test file copied in | HEAD: `--- PASS (0.03s)`, `ok … 0.040s`, exit 0. Parent + test file only: `--- FAIL`: `p2811_mutex_lifecycle_test.go:93: INVARIANT BROKEN: a live direct connection remains in s.conns with no connWriteMu entry — its pong and command writers would both write the socket unlocked`, exit 1. Both outputs quoted below. | **PASS** |
| **R5** | Stability | 24 separate `-count=1` invocations of `^TestP2805_ForwardedSealedAgentRegistersUpstream$`; then the six `TestP2805_` cells | 24 runs: `PASS=24 FAIL=0 PANIC_STRINGS=0`; per-run log `/opt/data/tmp/probe123/p2812_r5_loop.log` (24 `exit=0` lines). Six cells: 6/6 PASS, `ok … 1.838s`, exit 0. | **PASS** |
| **R6** | The pre-existing-failure claim | The three suggested names at `d7d0741` AND at `9d5ac44`, bounded `-timeout 420s` | At HEAD: `CredentialExec_RedactsAllSinks` FAIL 60.18s (`DEADLINE_EXCEEDED … 60000 ms`), `P19R26_RestartKeepsRotatedToken` FAIL 0.10s (`no rotated token captured at the fake agent`), `P2108_TwoHopChain` FAIL 5.08s (`no upstream candidate accepted … i/o timeout`). At parent: same three, same failure text, 60.99s / 0.20s / 5.11s. No new failure among them; I did not inherit the other eight. | **PASS (claim upheld)** |

### R3 — every agent-ward write site, classified

| Site | Writer | Locking |
|---|---|---|
| `server_ws.go:321` | arrival `deliver` closure, direct socket | `writeMu` captured from `connWriteLock` (`:317`) |
| `server_ws.go:48/:54/:58` | `writeAgentFrameLocked` | virtualConn bare (locks internally) / nil-entry bare (unregistered) / `mu` |
| `server_ws.go:151` | `writeEncryptedJSON` sealed branch | caller-locked: all six callers take `tr.WriteMu` or `connWriteMu` (`tunnel.go:229`, `server_api.go:917`, `credential_api.go:233`, `agent_token_api.go:175`, `server_token.go:208`, `agent_visibility.go:330`) — checked each |
| `forward_toggle.go:213` | policy re-register deliver | `tr.WriteMu` (`:209-212`) |
| `forward_policy.go:472` | `writeForwardRefusal` | explicit `mu` parameter (O2); callers nil / `writeMu` |
| `relay_ws.go:145/:164` | `virtualConn.WriteJSON/WriteMessage` | `session.writeMu` (`:143`, `:162`) |
| `relay_ws.go:454` | relayed-agent deliver | `vc.WriteMessage` → `session.writeMu` |
| `relay_ws.go:761/:763` | relayed pong | `vc.WriteJSON/WriteMessage` → `session.writeMu` |
| Relay/uplink transport sockets (not agent sockets) | `forward_policy.go:557/:576`, `relay_ws.go:702`, `relay_identity.go:423`, `forward_uplink.go:323/:340/:370/:379` | `session.writeMu` / `f.writeMu`; `forward_uplink.go:168` only on a just-dialled socket before it is published |

No agent-ward site is unlocked by design or omission, other than the nil-entry fallback itself. That fallback is
safe only while the map entry exists for a registered socket — which is exactly what B1 breaks.

### R1 — the reproduced window (BLOCKING)

At `server_ws.go:317-333`:

    writeMu, muCreated := s.connWriteLock(agentID)
    link, ferr := s.forwardArrival(...)          // A may park here
    if ferr != nil {
        if muCreated { s.mu.Lock(); delete(s.connWriteMu, agentID); s.mu.Unlock() }

`muCreated` records who created the entry, not who owns it at delete time. Registration (`:375-379`) keeps a
populated entry, so B — a second arrival of the same id that succeeds while A's forward attempt fails — is left
live in `s.conns` with the entry deleted. Its pong path (`writeAgentFrameLocked`, nil branch) and
`writeToAgentLocked` (nil branch) then write bare on one socket, which is the same two-writer state P28-10
found, reached through concurrency instead of sequence.

Reachability is not theoretical: the policy is read per arrival, so a policy toggle (or a flapping uplink that
refuses A and accepts B) between two nearly simultaneous dials of one name produces exactly this. My probe does
it deterministically: A is parked inside `ForwardAgent` on a TCP listener that accepts and never answers,
policy flips `relay_all`→`local`, B dials and registers, the listener is closed, A's refusal branch runs.

## My run outputs (commands verbatim)

**R4 HEAD (PASS):**

    $ go test ./internal/server/ -run '^TestP2811_RefusedArrivalKeepsLiveConnMutex$' -count=1 -timeout 120s -v
    === RUN   TestP2811_RefusedArrivalKeepsLiveConnMutex
    [server] agent connected: dup-a (linux/amd64, mode=, protocol=1)
    [server] forward policy set: agent=dup-a action=relay_all
    [server] agent dup-a refused at arrival: forward: dial upstream ws://127.0.0.1:1/ws: dial tcp 127.0.0.1:1: connect: connection refused
        p2811_mutex_lifecycle_test.go:80: second dial refused at arrival: code= reason=forward: dial upstream ws://127.0.0.1:1/ws: dial tcp 127.0.0.1:1: connect: connection refused
    --- PASS: TestP2811_RefusedArrivalKeepsLiveConnMutex (0.03s)
    ok  	github.com/falke-ai-circuit/probe/internal/server	0.040s
    EXIT=0

**R4 parent + test file (FAIL — the cell bites):**

    $ git worktree add --detach /opt/data/tmp/probe123/wt-p2812-pre 9d5ac44
    $ cp …/p2811_mutex_lifecycle_test.go /opt/data/tmp/probe123/wt-p2812-pre/internal/server/
    $ git status --porcelain     → ?? internal/server/p2811_mutex_lifecycle_test.go
    $ go test ./internal/server/ -run '^TestP2811_RefusedArrivalKeepsLiveConnMutex$' -count=1 -timeout 120s -v
        p2811_mutex_lifecycle_test.go:93: INVARIANT BROKEN: a live direct connection remains in s.conns with no connWriteMu entry — its pong and command writers would both write the socket unlocked
    --- FAIL: TestP2811_RefusedArrivalKeepsLiveConnMutex (0.03s)
    FAIL	github.com/falke-ai-circuit/probe/internal/server	0.031s
    EXIT=1

**B1 probe at HEAD (RACE REPRODUCED):**

    $ go test ./internal/server/ -run '^TestP2812Probe_ConcurrentArrivalDeleteRace$' -count=1 -timeout 120s -v
    === RUN   TestP2812Probe_ConcurrentArrivalDeleteRace
        p2812_race_probe_test.go:95: RACE REPRODUCED: live conn in s.conns, connWriteMu entry GONE (armed mu=0xc00022c060)
    --- PASS: TestP2812Probe_ConcurrentArrivalDeleteRace (0.22s)
    EXIT=0

Probe file was untracked, removed after the run; `git status --porcelain` at `d7d0741` is 0 lines. Source in
Appendix A so remediation can turn it into a product cell.

**R5 (24 separate invocations):**

    $ for i in $(seq 1 24); do go test ./internal/server/ -run '^TestP2805_ForwardedSealedAgentRegistersUpstream$' -count=1 -timeout 120s; done
    R5 PASS=24 FAIL=0 PANIC_STRINGS=0 of 24
    run=22 exit=0 ok  … 0.952s    run=23 exit=0 ok … 0.936s    run=24 exit=0 ok … 0.877s

**R5 six cells:**

    $ go test ./internal/server/ -run '^TestP2805_' -count=1 -timeout 300s -v
    --- PASS: TestP2805_ForwardedSealedAgentRegistersUpstream (0.87s)
    --- PASS: TestP2805_ToggledSealedAgentRegistersUpstream (0.10s)
    --- PASS: TestP2805_ThreeSealedDialsThreeUpstreamRows (0.10s)
    --- PASS: TestP2805_ExecReplyCrossesHopConcurrentlyWithPings (0.15s)
    --- PASS: TestP2805_FirstFrameDecryptFailureIsRefused (0.24s)
    --- PASS: TestP2805_RelayHopForwardedAgentRegistersUpstream (0.37s)
    ok … 1.838s    EXIT=0

**R6, HEAD then parent:**

    $ go test ./internal/server/ -run '^(TestCredentialExec_RedactsAllSinks|TestP2108_TwoHopChain|TestP19R26_RestartKeepsRotatedToken)$' -count=1 -timeout 420s -v   # d7d0741
    credentials_test.go:214: exec status = 504 body={"code":"DEADLINE_EXCEEDED","message":"exec did not return within 60000 ms",…}
    --- FAIL: TestCredentialExec_RedactsAllSinks (60.18s)
    p19r26_rotated_tokens_test.go:41: no rotated token captured at the fake agent
    --- FAIL: TestP19R26_RestartKeepsRotatedToken (0.10s)
    p2108_chain_test.go:114: relay relay-B exited: upstream connect: no upstream candidate accepted the connection (… i/o timeout)
    --- FAIL: TestP2108_TwoHopChain (5.08s)
    FAIL … 65.369s   EXIT=1

    $ same command in wt-p2812-pre at 9d5ac44 (test file removed, porcelain 0 lines)
    --- FAIL: TestCredentialExec_RedactsAllSinks (60.99s)
    --- FAIL: TestP19R26_RestartKeepsRotatedToken (0.20s)
    --- FAIL: TestP2108_TwoHopChain (5.11s)
    FAIL … 66.313s   EXIT=1

**Build / vet at HEAD:**

    $ go build ./...            → BUILD_EXIT=0
    $ go vet ./internal/server/ → VET_EXIT=0
    $ git status --porcelain    → 0 lines; head=d7d0741

## Hostile attacks on THIS fix

| # | Attack | Outcome |
|---|--------|---------|
| **A1** | "`created` is the ownership claim, so the refusal branch can delete on it" (the helper doc's own words, `:69-73`) | **Upheld — the invariant is false.** Reproduced: the creator can outlive its ownership. The delete needs a second condition — no live registrant (`s.conns[agentID] == nil`) — not a comment rewrite. |
| **A2** | "The new regression cell proves the ownership invariant" | **Answered for its scenario, upheld as insufficient.** It drives a *sequential* duplicate arrival and it does discriminate (FAIL at parent). It cannot see the concurrent interleaving: the same head passes the cell and fails the probe in 0.22 s. A gate for an invariant has to cover the interleavings the invariant quantifies over. |
| **A3** | "The O1 fold changed the pong path's behaviour" | **Answered.** The diff's pong hunk is a pure extraction: same virtualConn branch, same nil branch, same lock/unlock. `git diff 9d5ac44..HEAD -- internal/server/server_ws.go` quoted above; 24/24 loop and the six cells pass. |
| **A4** | "`writeForwardRefusal(conn, writeMu)` self-deadlocks, because the caller might already hold it" | **Answered.** Two call sites, both verified unlocked at the call; the helper takes only what it is handed; `s.mu` is released before both calls. No inversion exists (no `s.mu` held while writing). Residual, non-blocking: the helper can *wait* on a `writeMu` held by a gorilla write with no deadline (`server_ws.go:321` has none) — a stall, not a deadlock, and pre-existing in shape. |
| **A5** | "24 green runs prove the race is gone" | **Partially answered.** 24/24 with 0 panic strings on the registration path — real, and it covers the P28-09 defect. It does not exercise duplicate-name arrivals or the refusal branch, so it cannot speak to B1; my probe fires in 0.22 s against the same binary. Stability of the fixed path: proven. Absence of the ownership race: not proven by it. |
| **A6** | "The relay path is out of scope, so its deletes are irrelevant" | **Upheld as a finding, not as a dismissal.** `relay_ws.go:475-478` overwrites `connWriteMu[agentID]` with `&session.writeMu`, and `:565/:612` delete it, all without an identity check. A live direct connection answering to the same name can therefore have its entry replaced or removed by relay traffic. Pre-existing (identical at `9d5ac44`), out of P28-11's declared scope, so it does not block *this* unit — but the brief asked, and it is the same defect class one lane over. Filed as F1. |

## Shape note

SHAPE reuse `internal/server/server_ws.go:connWriteLock` — one map (`s.connWriteMu`), one mutex type, no new
mechanism; `writeAgentFrameLocked` (`:46`) is the raw-frame sibling of the existing `writeToAgentLocked` (`:22`)
over the same map, folded rather than duplicated; `writeForwardRefusal` (`forward_policy.go:464`) gained a
parameter, not a second write path. No parallel lock, no per-connection struct, no new registry.

## Findings

**B1 (blocking) — delete still licensed by `created`, not by ownership at delete time.**
`server_ws.go:329-333`. Acceptance:
1. Guard the delete on *no live owner*, under `s.mu`: `if muCreated && s.conns[agentID] == nil { delete(...) }`
   (or an equivalent identity check against the connection this arrival would have registered).
2. Add a product cell that reproduces the concurrent window — Appendix A is a working seed; it must FAIL on
   `d7d0741` and PASS after the fix, and must be quoted both ways like the P28-11 cell.
3. Correct the helper doc (`:69-73` and the O2 comment `:453-463`): `created` licenses a delete only while no
   live connection has since registered under the id.

**F1 (carried forward, non-blocking for this unit) — relay path strips/replaces a live same-id entry.**
`relay_ws.go:475-478` (overwrite), `:565`, `:612` (delete): no `s.conns` identity check, so relay traffic can
take the entry out from under a live direct connection of the same name. Pre-existing at `9d5ac44`. Needs the
same ownership rule and its own cell; it is relay ownership, so it belongs to the relay lane, not here.

**F2 (record) — citation drift in the P28-11 artefact.** It cites `:53-75`, `:300-322`, `:265`, `:311`; the code
at `d7d0741` has `:74`, `:317-344`, `:267`, `:341`. No behavioural claim is wrong; the coordinates are.

## Gate verdict

**FIX-FIRST.** The defect P28-10 found is genuinely fixed on the sequential path, the regression cell
discriminates, the O1/O2 refactors are behaviour-preserving, and the stability loop is clean. One blocking
finding remains: the ownership rule the fix states in prose is not the rule the code enforces, and the gap is
reproducible on the changed line. Ship after B1 plus a cell that fails at `d7d0741`.

Reviewed at `d7d0741`; no product file was edited and no commit was made to `p28-09/sealed-frame`.

---

## Appendix A — B1 seed cell (untracked in a worktree; not shipped)

    package server

    // Two arrivals of one id: A reads policy=relay_all, arms the mutex (created),
    // and parks in ForwardAgent on an uplink that accepts and never answers.
    // Policy flips to local; B registers and keeps A's mutex. A's uplink then
    // fails, and A's refusal branch deletes the entry B is relying on.

    import ("net"; "testing"; "time")

    func TestP2812Probe_ConcurrentArrivalDeleteRace(t *testing.T) {
        srv, ts, cleanup := p2104Server(t); defer cleanup()
        srv.SetE2E("test-token", true)
        ln, err := net.Listen("tcp", "127.0.0.1:0"); if err != nil { t.Fatalf("listen: %v", err) }
        defer ln.Close()
        var held []net.Conn
        go func() { for { c, aerr := ln.Accept(); if aerr != nil { return }; held = append(held, c) } }()
        srv.SetUplinkForwardTarget("ws://"+ln.Addr().String()+"/ws", "test-token")
        const id = "race-a"
        srv.SetForwardPolicy(id, PolicyRelayAll)
        a, err := p2809Dial(ts.URL, id); if err != nil { t.Fatalf("dial A: %v", err) }; defer a.conn.Close()
        p2104Wait(t, "A armed the mutex", func() bool {
            srv.mu.RLock(); defer srv.mu.RUnlock(); return srv.connWriteMu[id] != nil })
        time.Sleep(150 * time.Millisecond)
        srv.SetForwardPolicy(id, PolicyLocal)
        b, err := p2809Dial(ts.URL, id); if err != nil { t.Fatalf("dial B: %v", err) }
        defer b.conn.Close(); b.t = t; go b.readLoop()
        p2104Wait(t, "B registered locally", func() bool {
            srv.mu.RLock(); defer srv.mu.RUnlock(); c, ok := srv.conns[id]; return ok && c != nil })
        ln.Close(); for _, c := range held { c.Close() }
        deadline := time.Now().Add(5 * time.Second)
        for time.Now().Before(deadline) {
            srv.mu.RLock(); _, inConns := srv.conns[id]; mu, muOk := srv.connWriteMu[id]; srv.mu.RUnlock()
            if inConns && (!muOk || mu == nil) { t.Fatalf("INVARIANT BROKEN: live conn, no mutex") }
            time.Sleep(20 * time.Millisecond)
        }
    }
