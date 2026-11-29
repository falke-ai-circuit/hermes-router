VERDICT PASS /opt/data/tmp/probe123/P28-21_REVIEW_CONNECTION_MUTEX.md 530ea2c38b02a323ea0f0b42771406051ad59ef1 14/14 targeted PASS · 24/24 loop PASS · build 0 · vet 0

# P28-21 — INDEPENDENT REVIEW OF P28-20 (connection-scoped mutex, phase 1)

**Unit:** P28-21 (reviewer leg; no product code written or fixed by this leg).
**Head reviewed:** `530ea2c38b02a323ea0f0b42771406051ad59ef1` (`530ea2c`), branch `p28-09/sealed-frame`, worktree `/opt/data/tmp/probe123/wt-p2809` (clean, 0 porcelain).
**Base for the FAIL side:** `54c1b251025ca5e906f63eff448a499146dc5031` (`54c1b25`).
**Artefact under review:** `/opt/data/tmp/probe123/P28-20_CONNECTION_MUTEX.md` (14563 B).
**Author of this artefact:** reviewer.
reviewed_by: reviewer
verdict: PASS
verdict_sha_of_head: 530ea2c38b02a323ea0f0b42771406051ad59ef1

## 0. What this PASS covers, and what it does not

PASS covers the mutex class: no agent-ward write resolves a lock by agent id, and every direct socket is serialised by exactly one instance for **any number of live sockets per id**. It does **not** cover update promotion end-to-end: `s.conns` now stores `*directConn` instead of `*websocket.Conn`, and the proc_kill path through a promoted conn is the separately booked integration leg (spec §6 R-2, child §8). That leg is still owed; nothing in this verdict closes it.

## 1. Claim tested

> The socket now carries its own write lock, so no write path resolves a mutex by agent id, and the three-arrival chain is closed **for every number of live sockets** — not only when one exists.

Tested as written. No charitable read: the claim is about the *resolution*, not about the map's ownership rules, and it is judged on the mechanism in source plus the discrimination both ways.

## 2. Invariant by construction — verified in source, not from the cell

### 2.1 Write-path inventory (every non-test agent-ward write, classified)

| Site | Writes | Lock taken |
|---|---|---|
| `conn_direct.go:57,67` | the wrapper itself | `c.mu` |
| `server_ws.go:31` `writeAgentFrameLocked` | `conn.WriteMessage` (dc or vc) | transport's own (dc.mu / session.writeMu) |
| `server_ws.go:126,128` `writeEncryptedJSON` | `conn.WriteJSON/WriteMessage` | transport's own |
| `server_ws.go:304` deliver closure | `dc.WriteMessage` | `dc.mu` (same instance) |
| `forward_policy.go:490` `writeForwardRefusal` | raw `ws.WriteMessage` | explicit `mu` arg — `writeMu` at `server_ws.go:331`, `nil` at `:244` (site 8, §7) |
| `forward_toggle.go:213` | `tr.Conn.WriteMessage` | transport's own; its `NeedsWriteLock` branch is dead (§2.4) |
| `relay_ws.go:145,164,745` | `session.conn` (relay socket) | `session.writeMu` |
| `relay_ws.go:454,804,806` | `vc` | `session.writeMu` inside vc |
| `relay_identity.go:423` | relay socket credential push | `sess.writeMu` |
| `forward_uplink.go:168,323,340,370,379`, `forward_policy.go:575,594` | uplink / relay-registration socket | not an agent socket; separate lane |

Every write that can reach a **direct agent socket** goes through `*directConn` — except `writeForwardRefusal`, which is passed the socket's own armed instance (or nil before any wrapper exists). No site resolves `connWriteMu`.

### 2.2 Construction facts

- **One wrapper per direct socket.** `newDirectConn` has exactly one production call site, `server_ws.go:299`, after the upgrade and before the park; every relay branch returns at `:219`/`:226` before it. `TestP2820_OneWrapperConstructionSite` counts `directConn{` in non-test source = 1 (observed PASS, 0.01s).
- **mu is the armed instance.** `writeMu, _ := s.connWriteLock(agentID)` at `:294`, then `newDirectConn(conn, writeMu)` at `:299`. No second mutex is minted.
- **mu is never replaced or copied.** `grep '\.mu ='` in non-test source yields no assignment; the field is private with no setter; `directConn` is only ever used as a pointer (`dc`, `*directConn`), never dereferenced into a copy. A nil `mu` is loud: `WriteJSON`/`WriteMessage` return `errNilWriteMutex`, never a bare write.
- **The stored object is the same object the closure captured.** `s.conns[agentID] = dc` at both registration sites (`:345`, `:377`); the deliver closure captured that same `dc`.

### 2.3 Generality over live-socket count (the proof the brief demands)

Let S be a direct socket, `dc_S` its single wrapper, `mu_S` the instance armed at its arrival. Every write path to S takes `mu_S` (§2.1). `mu_S` is fixed at construction and never mutated (§2.2). Therefore, for any N and any state of `connWriteMu` — including the state where the map names a **different** instance than a live socket carries — every writer on S takes `mu_S`, and two writers on S cannot hold different instances. The map can disagree with a live socket (the three-arrival chain reaches exactly that: map names M1, connC carries M2) and the disagreement is inert because no writer reads it. That is the class removed, not a rule added.

The pre-registration case is the only writer outside the wrapper: `writeForwardRefusal(conn, nil, …)` at `:244`, before `dc` exists, before `s.conns` names the socket, before any deliver closure or `handleMessages` goroutine — no other writer exists, so nil is correct, not an omission.

### 2.4 Hostile attacks (all addressed)

| # | Attack | Result |
|---|---|---|
| A1 | Get a foreign mutex through the demoted map | Survives: zero write-path reads (§3); the only explicit-lock writer gets `mu_S` or nil-pre-registration |
| A2 | Double-wrap / replace / copy the wrapper's mutex | Survives: one call site, no setter, no copies; structural cell counts literals; mutations M1/M2 bite (§5) |
| A3 | Refusal path races the deliver closure (it writes the raw socket) | Survives: both take the same `writeMu`; the mutex is not reentrant and the refusal never runs while holding it |
| A4 | N sockets, repeated delete/re-mint, 4th arrival adopts a published instance | Survives: per-socket lock is the socket's own regardless of which instance the map names. Cost noted: two live sockets can share one instance (B and a later arrival both M1) — cross-socket head-of-line blocking, pre-existing, not a correctness defect |
| A5 | Dead control paths still take `tr.WriteMu` → self-deadlock | Survives: `NeedsWriteLock` is never set true (no assignment site in non-test source), so the guarded `Lock()` never executes |

## 3. Grep gate — re-run independently, every line classified

```
$ grep -rn 'connWriteMu\[' internal/server --include=*.go | grep -v _test
server_ws.go:54   if existing := s.connWriteMu[agentID]; existing != nil
server_ws.go:58   s.connWriteMu[agentID] = mu
server_ws.go:319  if s.conns[agentID] == nil && s.connWriteMu[agentID] == writeMu
server_ws.go:359  s.connWriteMu[agentID] = writeMu
server_ws.go:386  s.connWriteMu[agentID] = writeMu
relay_ws.go:498   if s.connWriteMu[agentID] == nil || displacedVirtual
relay_ws.go:499   s.connWriteMu[agentID] = &session.writeMu
relay_ws.go:595   if s.connWriteMu[vc.agentID] == &vc.session.writeMu
relay_ws.go:652   if s.connWriteMu[vc.agentID] == &vc.session.writeMu
```

Nine lines, matching the parent's count. Classification, done line by line: `:54/:58` = mint/adopt inside `connWriteLock` (writes no socket); `:359/:386` = the two registration publishes (write no socket); `:319` = refusal delete identity guard (writes no socket); `:498/:499` = relay admission ownership + token; `:595/:652` = relay teardown/sweep ownership. **Zero write-path reads.** Confirmed, not inherited.

## 4. Discrimination both ways — both sides parent-measured

I transplanted the seams myself rather than trusting the child's FAIL side. Scratch worktree at `54c1b25`, shipped cell copied verbatim (235 lines, `git show 530ea2c:…`), plus **only** the two seams: `write_probe.go` (22 lines) and probe calls at the two write paths + `forwardArrivalFn` dispatch — 13 insertions across `forward_policy.go` (+7) and `server_ws.go` (+6). No mechanism.

FAIL side at `54c1b25` (parent-run):

```
--- FAIL: TestP2820_SocketCarriesItsOwnWriteLock (0.07s)
    p2820_connection_mutex_test.go:198: INVARIANT BROKEN on connC: its pong path locks 0xc00013c0c0,
    not the instance it minted (M2) (0xc000388070) — the pong path resolved a mutex by agent id
    instead of taking the socket's own
```

Fails on connC, two distinct instances, connB passed — the specified shape. The child's addresses differ (expected: different run), the diagnostic is identical in substance.

PASS side at `530ea2c` (parent-run, shipped cell unmodified):

```
--- PASS: TestP2820_SocketCarriesItsOwnWriteLock (0.09s)
--- PASS: TestP2820_OneWrapperConstructionSite (0.01s)
```

Both live sockets, both writers, pointer-equal — the cell asserts `want` against the armed/adopted map instance, so this is identity of the mechanism, not just self-consistency.

Scratch trees removed this turn (`git worktree remove --force`, verified absent from `git worktree list`).

## 5. Floor edits — mutation battery (mutations in a scratch tree at `530ea2c`, reverted per mutation)

| Mutation | What it models | P2811 | P2813 | P2820 |
|---|---|---|---|---|
| **M1** `newDirectConn(conn, &sync.Mutex{})` | wrapper mints its own instance | **FAIL** `:118` "live socket's write mutex (0xc00013c4a8) is not the instance the arrival armed (0xc00013c4a0)" | **FAIL** `:158` "B's socket carries 0xc000504d40, not the instance it armed" | **FAIL** `:195` on connB, "not the instance it adopted (M1)" |
| **M2** `newDirectConn(conn, nil)` | socket's instance stripped | **FAIL** `:115` "carries no write mutex" | **FAIL** `:155` "does not carry a write mutex" | **FAIL** `:195` "reported no write mutex" |
| **M3** refusal deletes unconditionally on `muCreated` | refusal strips the map record while a live conn owns it | PASS (`muCreated=false` in that scenario — branch not taken) | **FAIL** `:133` "live conn, no mutex — A's refused arrival deleted a connWriteMu entry that B registered under" | PASS |

Ruling: the floor edits **still discriminate** — they bite the two ways the socket's instance can be replaced (M1, M2), which is the harm they exist for, and M1 is precisely the child's declared load-bearing choice (wrapper adopts the armed instance). M3 shows the residual: the map-token half of P2813 no longer describes a serialisation defect — after P28-20 the live socket keeps `dc.mu` and its writers stay locked — so that assertion now guards the registration record, and its failure message overstates ("would both write the socket unlocked"). Non-blocking, finding F-2.

## 6. Stability and suites

- `go build ./...` exit **0** (12.4 s); `go vet ./internal/server` exit **0**, no diagnostics.
- Targeted run, `-count=1`: **14/14 PASS**, 0 FAIL, 0 SKIP — six `TestP2805_*` (`ForwardedSealedAgentRegistersUpstream` 0.87s, `ToggledSealedAgentRegistersUpstream`, `ThreeSealedDialsThreeUpstreamRows`, `ExecReplyCrossesHopConcurrentlyWithPings`, `FirstFrameDecryptFailureIsRefused`, `RelayHopForwardedAgentRegistersUpstream`), `TestP2811_RefusedArrivalKeepsLiveConnMutex`, `TestP2813_RefusedArrivalKeepsLaterArrivalsMutex` (2.06s), three `TestP2814_*`, `TestP2816_RelayAdmissionDoesNotClobberParkedDirectMutex`, both `TestP2820_*`.
- Own loop: 24 sequential runs of `TestP2805_ForwardedSealedAgentRegistersUpstream` — **24/24 PASS, 0 FAIL, 0 occurrences of `panic:`** (log `/opt/data/tmp/probe123/p2821_loop24.log`).
- Full-suite red set: not re-run here; the child's §7 attribution (11 run-dependent cells, 8 reproduced at base) is E4 in this artefact and is **not load-bearing** — no P28 cell is in that set, and the targeted set above is the one this unit's acceptance names.

## 7. Phase-2 ruling — site 8 (`writeForwardRefusal` signature)

**The child's argument holds; the signature does not have to change to close the family.** Both call sites hand the socket its own lock or nothing: `:331` passes `writeMu`, the exact pointer installed in `dc`; `:244` passes nil before `dc` exists, while the socket is unregistered and no other writer exists. So no foreign instance is reachable today, and the grep gate is unaffected (the helper reads no map).

The cost of leaving it: it is the last place on a direct transport where the write lock is a **separate argument** rather than a property of the value written — the pattern the mechanism exists to make unrepresentable. Under M1 (wrapper minting its own) the refusal's lock and the wrapper's would diverge and the refusal would race the deliver closure; the cells catch M1, so that divergence cannot ship silently, but the type does not forbid it. Recommendation, phase 2 and non-blocking: `writeForwardRefusal(conn Conn, code string, err error)` passing `dc` at `:331`, so the lock cannot be supplied independently. Do it in the booked integration leg or a doc cleanup — not as a condition of this close.

## 8. Findings (no blocking item)

- **F-1 (M1, non-blocking, doc).** `relay_routes.go:14` still says "`s.conns` stays the truth for a DIRECT connection (`*websocket.Conn`)" — false after `:345/:377`. Correct it with the family record.
- **F-2 (M2, non-blocking, assertion wording).** P2813's map-token assertion now guards the registration record, not live serialisation (M3 above). Keep it, re-word its message so a future reader is not told the socket is unlocked when it is not.
- **F-3 (M3, observation).** `conn_interface.go:16` still asserts `var _ Conn = (*websocket.Conn)(nil)`, so a bare socket remains a legal `Conn`. No production site stores one, and the wrapper-count cell guards the constructor; the type system would not stop a future `s.conns[id] = conn` from reintroducing a bare writer. Family-record note only.

## 9. Drift check (triple loop)

- **Request drift:** tested the claim as stated (resolution by id, every live-socket count), not a narrower cell claim.
- **Implementation drift:** phase 1 scope as the spec's own split; site 8 deferred, ruled in §7.
- **Verification drift:** the FAIL side is parent-measured, not inherited; the floor edits were mutated rather than read; the grep gate was re-run and re-classified.

## 10. Open item (owner: next leg)

Update promotion with the old socket live: `s.conns` stores `*directConn` now, and `proc_kill` must still reach the promoted conn and kill the old PID on schedule. Booked as the integration leg, not a mutex-class round.

## 11. Evidence index

- Head suite: `/opt/data/tmp/probe123/p2821_suite_head.log` (14/14).
- 24-run loop: `/opt/data/tmp/probe123/p2821_loop24.log` (24 PASS, 0 panic).
- FAIL-side transplant: scratch worktree at `54c1b25`, seams-only diff (13 insertions, 2 files) + shipped cell verbatim; removed this turn.
- Mutation battery: scratch worktree at `530ea2c`, M1/M2/M3 applied and reverted per run; removed this turn.

SHAPE reuse internal/server/conn_interface.go:Conn (with relay_ws.go:virtualConn) — `directConn` is a new implementation of the existing interface, and `writeAgentFrameLocked` collapsed onto `Conn.WriteMessage`; no parallel write path was added.

**Verdict: PASS.** The invariant holds by construction for any live-socket count, the grep gate is empty of write-path reads, the cell fails on the pre-fix tree on connC with two distinct instances and passes here on both sockets, the floor edits still bite on instance replacement, and stability is clean over 14 targeted cells and a 24-run loop. Non-blocking findings F-1/F-2/F-3 and the phase-2 recommendation in §7 do not reopen the mutex class.
