VERDICT PASS /opt/data/tmp/probe123/P28-22_UPDATE_PROMOTION.md 9b242d7bd41acd879a55e8eca2d011a40b843014 promotion-live-5/5 old-PID-SIGKILLed@+3.085s new-conn-survived-defer build-0 product-tree-0

# P28-22 — UPDATE PROMOTION WITH `s.conns` STORING `*directConn` (integration leg, architect R-2)

**Unit:** P28-22, driver leg (operative). No product code written, read, or fixed by this leg.
**Code head driven:** `530ea2c38b02a323ea0f0b42771406051ad59ef1` (`530ea2c`, P28-20 "the socket carries its own write lock").
**Unit head:** `9b242d7bd41acd879a55e8eca2d011a40b843014` (`9b242d7`, adds only the P28-21 review doc — no product code).
**Worktree:** `/opt/data/tmp/probe123/wt-p2809`, `git status --porcelain` = **0 lines**, HEAD = `9b242d7`, remote == HEAD.
**Binary under measurement:** `/opt/data/tmp/probe123/p2822_server`, `go build ./cmd/probe-server` at `9b242d7`, sha256 `ba74761311ac98bb41194df944fd89b7bf2cfad390847dbc81161cf688573b9c`, `--version` → `PROBE Server v1.20.3`.
**Transcript of record:** `/opt/data/tmp/probe123/p2822_final.log` (sha256 `e45753d80a59c317567eb865241ebe9db41a7b8997c4582442b97bda6a6d6991`) — every quote below is from it.

## 0. What this proves, and what it does not

Proves, on real OS processes and a real websocket server: the update-promotion path still promotes, still routes `proc_kill` to the **promoted** connection, still kills the predecessor PID on schedule, and the old `handleMessages` defer still does **not** delete the new connection's map entries now that `s.conns` stores `*directConn`.

Does not prove: the canary-commit branch (`runCanaryCommit`), the relay/uplink promotion lane, or E2E-sealed promotion (harness ran `--e2e=false`; E2E framing is the subject of P28-09/P28-19, orthogonal to which transport object the map stores). The server exposes no endpoint that dumps `s.conns`, so the map is observed through its three observable effects — `dispatchable`/`liveness_source` (presence + resolver), `active_agents`, and where a control frame actually lands.

## 1. Why this leg is not ceremony

The promotion is the only designed two-live-socket path. `server_ws.go:449-462` states the requirement in the code itself:

```go
stillOurs := s.conns[agentID] == Conn(conn)
if stillOurs {
    delete(s.conns, agentID)
    delete(s.connWriteMu, agentID)
}
```

If `s.conns` stored `*websocket.Conn` while `handleMessages` received a `*directConn` (or vice versa), that identity comparison would be false on **every** disconnect, and this specific gate would be dead — the old goroutine would delete the promoted connection and unregister the agent. P28-20 changed exactly what the map stores (`s.conns[agentID] = dc`, `:345` and `:377`, where `dc := newDirectConn(conn, writeMu)` at `:299`). Both sides of the comparison are now `*directConn`, which is what step 4 measures rather than assumes.

`proc_kill` is likewise routed by id, not by socket: `completeUpdatePromotion` (`server_ws.go:137`) sleeps `updatePromotionKillDelay = 3 * time.Second` (`:65`) then calls `forwardToAgentWithTimeout(agentID, protocol.TypeProcKill, …)`, which resolves the transport from `s.conns` — i.e. whatever the promotion installed.

## 2. Rig

Two real agent processes, built from the existing harness recipe rather than waiting for an external client (brief instruction), each a separate OS process with its own websocket:

| Process | Role | sha256 |
|---|---|---|
| `p2822_old.py` | old agent, `version 1.0.0`; registers, sends `agent_update_result` (old PID), spawns the new process as its child, then stays connected | `9e760815f8d8bc774b176dcbacb2ff7e30b1039782bf917aaaa4aa0c3e00f142` |
| `p2822_new.py` | new agent, `version 2.0.0`; dials the same id while the old socket is live; answers `proc_kill` by `SIGKILL`ing the old PID | `23da9e2cc87a862846c96f92539fa47f78e5f44bcf7db59ce6bd428737dc81a6` |
| `p2822_drive.py` | driver: server lifecycle, API reads, kernel-state reads, timeline | `96633305d4512283075226a48f180a52bd38ebbc5f85cdf91d86d0dbceb2d7cd` |

Server: `--e2e=false --allowed-cidr 127.0.0.1/32 --addr 127.0.0.1:7791`, fresh registry/files dirs under `p2822run/`, `token-ttl 24h`.

The sequence reproduces what the shipped agent does on update (`agent_update.go:28`: "Old process stays alive until server sends proc_kill"): the old process reports `old_pid`, the server records `pendingUpdates`, the **new** process is its child and dials the same id, and the old process never restarts itself — it waits to be killed.

## 3. The five steps, with the transcript

### Step 1 — agent X registers, one active connection

```
07:16:48.736 [OLD pid=218234] SENT agent_info name=p2822-x version=1.0.0
07:16:48.832 [DRIVE] T1 registry row: 200 {"agent_id":"p2822-x", … "version":"1.0.0", "reconnects":0,
  "connection_started_at":"2026-11-29T07:16:48Z", "stale":false, "stale_reason":"ok",
  "dispatchable":true, "liveness_source":"ws"}
07:16:48.839 [DRIVE] T1 ps old: 218234 218227 S 0 /usr/bin/python3 …/p2822_old.py …
07:16:48.840 [DRIVE] T1 health active_agents: 1
```

### Step 2 — a second process dials the same id while the first is live (the promotion window)

```
07:16:50.236 [OLD pid=218234] SENT agent_update_result old_pid=218234 success=true
2026/11/29 07:16:50 [update] agent p2822-x update result: success=true, oldPID=218234, newPID=0, …
2026/11/29 07:16:50 [update] agent p2822-x: old PID=218234 recorded, waiting for new agent to connect
07:16:50.737 [OLD pid=218234] SPAWNED new agent process pid=218236 (child)
07:16:50.850 [NEW pid=218236] SENT agent_info name=p2822-x version=2.0.0
2026/11/29 07:16:50 [update] agent p2822-x reconnected after update — scheduling kill of old PID 218234
2026/11/29 07:16:50 [server] agent connected: p2822-x (linux/amd64, mode=outbound, protocol=2)
07:16:50.944 [DRIVE] T2 registry row: 200 {"version":"2.0.0", "reconnects":1,
  "connection_started_at":"2026-11-29T07:16:50Z", "dispatchable":true, "liveness_source":"ws"}
07:16:50.955 [DRIVE] T2 ps old: 218234 218227 S 2 …p2822_old.py…
07:16:50.964 [DRIVE] T2 ps new: 218236 218234 S 0 …p2822_new.py --old-pid 218234
07:16:50.964 [DRIVE] T2 both sockets live: old=True new=True
```

Two live sockets, one id. The row's `connection_started_at` moved to the new arrival and `reconnects` incremented — the new connection is the one the registry now reports.

### Step 3 — the new connection receives `proc_kill`; the old PID dies on schedule

```
07:16:53.935 [NEW pid=218236] RECV proc_kill id=proc_kill-1795936613935-1 pid=218234 signal=9
07:16:53.935 [NEW pid=218236] SENT SIGKILL to pid=218234
07:16:53.935 [NEW pid=218236] SENT proc_kill_result killed=True pid=218234
2026/11/29 07:16:53 [update] successfully killed old PID 218234 — update complete
```

Delay from the promoted connection being established (`07:16:50.850`) to the kill frame arriving at it (`07:16:53.935`) = **3.085 s**, i.e. `updatePromotionKillDelay` (3 s) plus one write.

The old process, live and reading the whole time, received **nothing**: its entire log is three self-sent lines and the spawn line — no `RECV` at all. `proc_kill` was written to the promoted socket, not to the id's previous socket.

Kernel-level death of the predecessor:

```
07:16:53.977 [DRIVE] T3 old pid=218234 kernel-state=Z (Z = SIGKILL landed, unreaped)
07:16:53.986 [DRIVE] T3 after wait: 218234 218227 Z 5 [python3] <defunct> kernel-state=Z
07:16:53.986 [DRIVE] T3 old reaped by driver; os.kill(pid,0) now: ESRCH (dead)
07:16:53.986 [DRIVE] T3 new pid=218236 kernel-state=S alive=True
07:16:53.987 [DRIVE] T3 health active_agents after promotion: 1
```

### Step 4 — the old goroutine's defer runs and does NOT delete the new connection

The old socket dies with the process, so its `handleMessages` read fails and the defer executes:

```
2026/11/29 07:16:53 [server] read error from p2822-x: websocket: close 1006 (abnormal closure): unexpected EOF
2026/11/29 07:16:53 [server] agent disconnected: p2822-x
```

`stillOurs` was false, so no `Unregister`, no `RemoveSession`, no map delete. Measured two seconds later, and by a control frame that must be delivered through the map:

```
07:16:55.996 [DRIVE] T4 registry row: 200 {"version":"2.0.0", "status":"active", "stale":false,
  "stale_reason":"ok", "reconnects":1, "connection_started_at":"2026-11-29T07:16:50Z",
  "dispatchable":true, "liveness_source":"ws"}
07:16:56.001 [DRIVE] T4 exec through the promoted conn: 200 {"exit_code":0,
  "stdout":"p2822-new-proc pid=218236 version=2.0.0 command=echo p2822-after-promotion\n"}
07:16:56.001 [NEW pid=218236] RECV exec id=exec-1795936616000-2 command='echo p2822-after-promotion'
```

The row stayed `active`/`dispatchable`, `connection_started_at` stayed at the promotion instant (07:16:50, not re-written), `active_agents` stayed 1, and a control frame resolved through `s.conns` landed on PID 218236 — the promoted socket — after the old defer had already run. If the gate had been dead, this row would have gone `stale`/`dispatchable:false` and this exec would have refused with the not-connected code.

### Step 5 — one registration, no duplicate, no published-but-dead row

```
07:16:56.002 [DRIVE] T5 list: 200 {"data":[ {… "agent_id":"p2822-x", "version":"2.0.0",
  "status":"active", "reconnects":1, "dispatchable":true, "liveness_source":"ws"} ]}
```

Exactly one row for the id, version 2.0.0, active, dispatchable; no `<id>-canary` row (none was created on this path — `purgeCanaryRegistryRow` is a no-op here, not evidence it works).

`p2822run/registry.json` on disk carries the same single record. Its last two fields read `"dispatchable": false, "liveness_source": ""`, which is **by design, not staleness**: `registry.go:71-75` documents these as "derived on every read (applyLiveness), never trusted from the persisted file", and `registry.go:88-92` repeats "They are derived, never persisted". The persisted file therefore cannot carry a live verdict; the live verdict is the API read in T4/T5 above. No second row, and no row claiming liveness it does not have.

## 4. Findings

| # | Finding | Class |
|---|---|---|
| F-1 | Promotion intact with `*directConn` in `s.conns`: row converges on the promoted conn, `proc_kill` lands on it, predecessor killed at +3.085 s, `stillOurs` holds, one row after. | none (pass) |
| F-2 | `proc_kill` is gated on the agent advertising the `process` capability — a hello without it is refused before any frame is written: `[update] failed to kill old PID …: agent p2822-x lacks required capability "process" for command "proc_kill"`. First harness run hit this (my hello advertised only `exec`/`filesystem`); corrected and re-run. The shipped agent advertises it (`internal/agent/capabilities_elevation.go:29`), so this is a harness precondition, not a product defect — but it is the failure shape a real fleet sees if a build ever drops the capability: the promotion *completes* (new conn promoted, row live) while the old PID survives, logged as a failed kill. | note, pre-existing, out of scope |
| F-3 | The kill is a *request to the agent*, not a server-side kill: an agent that ignores or mis-handles `proc_kill` leaves the old process alive with no server-side escalation. Measured here only in the compliant direction (`killed=True`). | note, pre-existing, out of scope |

## 5. Bounds of this evidence

- The map itself is never dumped by the server (no debug route, `grep "conns\[" internal/server/api_*.go` → presence checks and the resolver only). Map state is evidenced by its effects: resolver target of a control frame, `dispatchable`/`liveness_source`, `active_agents`, and the absence of an unregister after the old defer.
- `--e2e=false`: promotion frames are plaintext envelopes. E2E sealing is orthogonal to the transport object the map stores, and it is covered by P28-09/P28-19 — not re-tested here.
- Single-agent, single-host, loopback. Concurrency at promotion (a third arrival inside the window) belongs to the mutex family already closed by P28-16/P28-20/P28-21; this leg drove the ordinary two-arrival path the update flow actually produces.
- Nothing in the product tree was modified; `wt-p2809` porcelain = 0 at close. Harness, binary and transcript are under `/opt/data/tmp/probe123/`.

## 6. Reproduction

```
export GOROOT=/tmp/r0c/goroot PATH=/tmp/r0c/goroot/bin:$PATH GOPATH=/opt/data/gopath \
       GOTOOLCHAIN=local GOFLAGS=-mod=vendor
cd /opt/data/tmp/probe123/wt-p2809 && go build -o /opt/data/tmp/probe123/p2822_server ./cmd/probe-server
cd /opt/data/tmp/probe123 && python3 p2822_drive.py > p2822_final.log 2>&1
```

Evidence index: `p2822_final.log` (driver + server + both agent logs, one run), `p2822_server.log`, `p2822_old.log`, `p2822_new.log`, `p2822run/registry.json`.

**Verdict: PASS.** Update promotion survives the P28-20 change of what `s.conns` stores: the promoted `*directConn` becomes the id's connection, receives `proc_kill`, and the predecessor is dead 3.085 s later; the old goroutine's `stillOurs` gate — the one comparison the wrapper could have silently broken — held, leaving one live registration and a working control path through the promoted socket.
