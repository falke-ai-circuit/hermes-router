# P32-10 — LIVE CANARY on Hetzner 128.140.61.103 (amd64): multi-server client fallback

```
unit: P32-10
owner: operative
sha: d63b5cb (main head; no product commit — canary artefact only)
sha_full: d63b5cb3a887ffe4861f9b6b924ce352d38bd378
suite: C1 PASS · C2 PASS · C3 PASS · C4 FAIL · C5 PASS  (4 PASS / 1 FAIL)
reviewed_by: reviewer
verdict: NEEDS-REVIEW
verdict_sha_of_head: d63b5cb3a887ffe4861f9b6b924ce352d38bd378
open: C4 — the revoke-triggered session kill surfaces as transport 1006, so the client hops out to the dead server 1 and back (hop=2, hop=3) BEFORE the FORWARD_AGENT_REVOKED refusal latches; after the refusal it never hops again (hop count frozen at 3 over 66 refusals). Brief's clause "no further hop line / no hop back to the dead server 1" is NOT met — owner decision whether the kill path must latch revocation before the walk, or whether design §4.2's 1006 hazard is the accepted behaviour.
host: 128.140.61.103 (falke-pbs-hetzner) x86_64/amd64
image: probe:p32-10-d63b5cb  sha256:a9d8bb2cb578e156e25fdc37dd89f4ebc9d5f56c56a0d27b402666a3d3ef9878
binary in image: /app/probe  sha256:5d9796edc21d38aeddb0227f0cacca914ba9de76d47e07f44256d4d6a26929db (17011199 B) PROBE v1.20.13
```

All commands run from CT100 over `ssh -i /opt/data/.ssh/hetzner_vps_key root@128.140.61.103`.
No token value is printed here; the server token is a random 48-hex string kept only in
`/opt/canary/p3210/cfg/client.json` (mode 600) and the two `docker run` argv lines.

## C1 BUILD + PARALLEL CANARY UP — PASS

Clean worktree at main head `d63b5cb`:

```
$ git -C /opt/data/tmp/probe123/wt-p32-10 log --oneline -1
d63b5cb P32-09J: re-gate of P32-09H at 27a513c — PASS; residual F1 closed: refusalEndsWalk lifted only by admission evidence ...

$ GOROOT=/opt/data/sdk/go1.23.12 GOFLAGS=-mod=vendor GOTOOLCHAIN=local GOOS=linux GOARCH=amd64 CGO_ENABLED=0 \
  /opt/data/sdk/go1.23.12/bin/go build -trimpath \
  -ldflags "-X github.com/falke-ai-circuit/probe/internal/version.Semver=1.20.13" \
  -o /opt/data/tmp/probe123/p3210_bin/probe ./cmd/probe/
$ ls -l .../probe ; sha256sum .../probe ; .../probe --version
-rwxr-xr-x 1 hermes hermes 17011199 .../probe
5d9796edc21d38aeddb0227f0cacca914ba9de76d47e07f44256d4d6a26929db  .../probe
PROBE v1.20.13
```

Image built on the Hetzner host from that binary (`FROM debian:bookworm-slim`, `COPY probe
/app/probe`, no RUN step — `apparmor_parser` is missing on the host; every container
needs `--security-opt apparmor=unconfined`):

```
$ docker build -q -t probe:p32-10-d63b5cb /opt/canary/p3210
sha256:a9d8bb2cb578e156e25fdc37dd89f4ebc9d5f56c56a0d27b402666a3d3ef9878
$ docker run --rm --security-opt apparmor=unconfined --entrypoint sha256sum probe:p32-10-d63b5cb /app/probe
5d9796edc21d38aeddb0227f0cacca914ba9de76d47e07f44256d4d6a26929db  /app/probe
$ docker run --rm --security-opt apparmor=unconfined --entrypoint /app/probe probe:p32-10-d63b5cb --version
PROBE v1.20.13
```

Running container is this build: `docker inspect -f '{{.Name}} {{.Image}}' p32-10-s1 p32-10-s2`
→ `/p32-10-s1 sha256:a9d8bb2cb578e156e25fdc37dd89f4ebc9d5f56c56a0d27b402666a3d3ef9878`
(and `p32-10-s2` the same). It is a local tag, not a ghcr pull (host's ghcr probe images are
`v1.20.7 c34cd704a375`, `v1.20.8 4bcb2d9aac6d`, `v1.20.9 e3550e29d469`, `v1.20.10 2bc4df24fa19`
— different IDs).

Two servers, alt ports, own data dirs, host network, own names:

```
p32-10-s1  serve --addr 127.0.0.1:7802 --token <T> --registry /data/runtime/registry.json
           --operator-db /data/runtime/operators.json --enrollment-db /data/runtime/enrollment.json
           --ca-dir /data/runtime/ca --allowed-cidr 127.0.0.1/32 --token-ttl 0
           --allow-disabled-token-ttl --audit-log /data/logs/audit.jsonl   -v /opt/canary/p3210/s1:/data
p32-10-s2  same, --addr 127.0.0.1:7803, -v /opt/canary/p3210/s2:/data
```

(First attempt passed `--files-dir`, which `serve` does not define: `flag provided but not
defined: -files-dir`, containers exited 2; flags corrected. e2e left at its default ON.)

/health 200 on both:

```
port 7802: {"active_agents":0,"server_version":"v1.20.13","stale_agents":0,"stale_threshold_seconds":90,"status":"ok","total_agents":0,"uptime_seconds":11}  http=200
port 7803: {"active_agents":0,"server_version":"v1.20.13","stale_agents":0,"stale_threshold_seconds":90,"status":"ok","total_agents":0,"uptime_seconds":6}   http=200
```

Prod StartedAt table before/after — identical (33 rows, diff empty):

```
$ docker inspect -f '{{.Name}} {{.State.StartedAt}}' $(docker ps -aq) | sort > before
$ ... (after canary up, after cleanup)
$ diff <(sort -k1 before) <(sort -k1 after) && echo STARTEDAT_IDENTICAL rows=$(wc -l < after)
STARTEDAT_IDENTICAL rows=33
```

Disclosure: one stray `Created` container `elated_buck` was produced by a first `docker run`
tried WITHOUT `--security-opt apparmor=unconfined` (docker creates the container, then fails
to start it). It was removed (`docker rm elated_buck`) before the servers were started; the
33-row table above is the pre-existing set, unchanged.

## C2 BASELINE — PASS

Client container `p32-10-agent` (`-v /opt/canary/p3210/agent:/data -v /opt/canary/p3210/cfg:/cfg`,
`--network host`), config `/cfg/client.json`:

```
{"servers":[{"url":"ws://127.0.0.1:7802/ws"},{"url":"ws://127.0.0.1:7803/ws"}],
 "token":"<redacted>","name":"p32-a","maxRetries":0,"backoffMin":"1s","backoffMax":"2s"}
```

Command: `probe connect --config /cfg/client.json --status-file /data/status.json`.

```
2026/12/27 17:41:28 Connecting to ws://127.0.0.1:7802/ws as 'p32-a' (mode: silent)
2026/12/27 17:41:28 Connecting to ws://127.0.0.1:7802/ws (mode: outbound)
2026/12/27 17:41:28 Connect candidates: 2 [ws://127.0.0.1:7802/ws, ws://127.0.0.1:7803/ws]
2026/12/27 17:41:28 Connected.
```

Server 1 `GET /api/v1/agents` (17:41:43Z):

```
{"agent_id": "p32-a", "name": "p32-a", "version": "1.20.13", "os": "linux", "arch": "amd64",
 "status": "active", "mode": "outbound", "last_heartbeat": "2026-12-27T17:41:43Z",
 "connected_at": "2026-12-27T17:41:28Z", "connection_started_at": "2026-12-27T17:41:28Z"}
```

Status record — no-hop record, the three P32 fields are OMITTED:

```json
{"pid":1,"version":"v1.20.13","mode":"outbound","name":"p32-a","hostname":"falke-pbs-hetzner",
 "started_at":"2026-12-27T17:41:28.47Z","updated_at":"2026-12-27T17:41:43.872228654Z",
 "config_path":"/cfg/client.json","executable":"/app/probe"}
```

`docker logs p32-10-agent | grep -c '[failover]'` → `0`.

## C3 KILL SERVER 1 — PASS

```
$ docker stop p32-10-s1
p32-10-s1
$ docker ps -a --filter name=p32-10-s1 --format '{{.Names}} {{.Status}}'
p32-10-s1 Exited (2) Less than a second ago
```

Client log after the kill:

```
2026/12/27 17:42:19 read error: websocket: close 1006 (abnormal closure): unexpected EOF
2026/12/27 17:42:19 Disconnected, reconnecting...
2026/12/27 17:42:19 [failover] hop=1 agent=p32-a from_index=0 to_index=1 from=ws://127.0.0.1:7802/ws to=ws://127.0.0.1:7803/ws trigger=transport attempts=0 revocation_state=unconfirmed err="session dropped (transport)"
2026/12/27 17:42:19 Connected.
```

Status record after the hop (`updated_at 17:42:43Z`):

```json
{ ..., "revocation_state":"unconfirmed", "active_server":"ws://127.0.0.1:7803/ws", "failover_hops":1 }
```

Server 2 `GET /api/v1/agents` (17:42:47Z) — same agent id:

```
{"agent_id": "p32-a", "name": "p32-a", "version": "1.20.13", "os": "linux", "arch": "amd64",
 "status": "active", "mode": "outbound", "last_heartbeat": "2026-12-27T17:42:47Z",
 "connected_at": "2026-12-27T17:42:19Z", "connection_started_at": "2026-12-27T17:42:19Z"}
```

Server 2 log: `[server] agent connected: p32-a (linux/amd64, mode=outbound, protocol=2)`.

## C4 DE-ADMIT SERVER 2 — FAIL (one clause: hop lines after the revoke)

```
$ curl -s -X POST -w '\nhttp=%{http_code}\n' http://127.0.0.1:7803/api/v1/agents/p32-a/revoke
{"ok":true,"data":{"revoked":"p32-a"}}
http=200
```

Server 2 log at the same second (17:43:02):

```
[revoke] agent p32-a revoked and persisted: path=/data/runtime/revoked_agents.json count=1 origin="srv-aab0352d0dc0d1f9" asserted_by=""
[server] agent p32-a revoked by operator
[server] agent p32-a revoked: 1 live session(s) terminated
[server] agent disconnected: p32-a
[server] server: revoked agent p32-a attempted to connect — rejecting (FORWARD_AGENT_REVOKED)   (repeats)
```

Client log — the refusal line, quoted verbatim (it is the `admission refused` form, NOT
`[policy] refused:` / `terminal refusal:`):

```
2026/12/27 17:43:10 [policy] admission refused: FORWARD_AGENT_REVOKED — FORWARD_AGENT_REVOKED: agent p32-a is on the deny list — this endpoint refuses it (limit=0 current=0); refused by policy, not a handshake/auth/TLS failure
```

The hop-line count is where the cell FAILS the brief's wording. Before the revoke the count
was 1; the revoke's live-session kill is a transport drop (1006), so the client hopped twice
in that same second, BEFORE any refusal frame reached it:

```
$ docker logs p32-10-agent | grep -c '[failover]'      (immediately before the POST)  → 1
...
2026/12/27 17:43:02 [failover] hop=2 agent=p32-a from_index=1 to_index=0 from=ws://127.0.0.1:7803/ws to=ws://127.0.0.1:7802/ws trigger=transport attempts=0 revocation_state=unconfirmed err="session dropped (transport)"
2026/12/27 17:43:02 [failover] hop=3 agent=p32-a from_index=0 to_index=1 from=ws://127.0.0.1:7802/ws to=ws://127.0.0.1:7803/ws trigger=transport attempts=1 revocation_state=unconfirmed err="dial: dial tcp 127.0.0.1:7802: connect: connection refused"
2026/12/27 17:43:10 [policy] admission refused: FORWARD_AGENT_REVOKED — ... (repeats)
$ docker logs p32-10-agent | grep -c '[failover]'      (after 66 refusals)           → 3
$ docker logs p32-10-agent | grep -c 'FORWARD_AGENT_REVOKED'                           → 66
```

- hop back to the dead server 1: OCCURRED (hop=2, 7803→7802; hop=3 back, dial-refused err)
  — the brief's clause "no further `[failover] hop=` line (walk ended, no hop back to the
  dead server 1)" is NOT met.
- after the refusal latched, the walk ended: hop count frozen at 3 over 66 refusal retries
  (17:44:25Z), no hop line since.
- client does NOT connect: server 2 `/api/v1/agents` → `{"agent_id":"p32-a","status":"inactive",
  "last_heartbeat":"2026-12-27T17:42:49Z","last_seen_age_seconds":97,"stale":true,
  "stale_reason":"no_transport","dispatchable":false}`; `/api/v1/agents/revoked` →
  `{"ok":true,"data":{"revoked_agents":["p32-a"]}}`.
- run-state still reports the DEGRADED state (last heartbeat 17:44:13Z):

```json
{"revocation_state":"unconfirmed","active_server":"ws://127.0.0.1:7803/ws","failover_hops":3}
```

Reading: the observed order is the hazard design §4.2 names — "revocation applied on server A
tears down the live session (`closeSessionsFor`), so the client sees a 1006 — a transport
drop — and may hop to B before B has applied the propagated revocation". The hop here went
the other way (to the dead server 1 and back) because the revoked server is candidate 1.
The refusal latch itself works: no hop after FORWARD_AGENT_REVOKED was received.

## C5 CLEANUP + PROD UNCHANGED — PASS

```
$ docker logs p32-10-s1 > /opt/canary/p3210/logs/s1.log ; docker logs p32-10-s2 > .../s2.log ; docker logs p32-10-agent > .../agent.log
$ docker rm -f p32-10-agent p32-10-s2 p32-10-s1
p32-10-agent
p32-10-s2
p32-10-s1
$ docker ps -a --filter name=p32-10 --format '{{.Names}}' | wc -l
0
$ diff <(sort -k1 before) <(sort -k1 after) && echo STARTEDAT_IDENTICAL rows=$(wc -l < after)
STARTEDAT_IDENTICAL rows=33
```

Removed: p32-10-agent, p32-10-s2, p32-10-s1 (containers). Left for the reviewer: image
`probe:p32-10-d63b5cb a9d8bb2cb578`, host logs `/opt/canary/p3210/logs/`, data dirs
`/opt/canary/p3210/s1|s2|agent`. Prod containers not modified, not restarted.

## Suite

| cell | verdict | basis |
|---|---|---|
| C1 BUILD + PARALLEL CANARY UP | PASS | image a9d8bb2c… from d63b5cb, /health 200 ×2 on 7802/7803, prod StartedAt 33 rows identical |
| C2 BASELINE | PASS | p32-a active on s1, status fields omitted, 0 `[failover]` lines |
| C3 KILL SERVER 1 | PASS | hop=1 line, revocation_state=unconfirmed / active_server=7803 / failover_hops=1, same id on s2 |
| C4 DE-ADMIT SERVER 2 | FAIL | refusal line ✓, DEGRADED ✓, not connected ✓, but hop=2 and hop=3 occurred at the revoke instant (session-kill 1006) before the refusal latched — clause "no hop back to the dead server 1" not met |
| C5 CLEANUP + PROD UNCHANGED | PASS | 3 containers removed, StartedAt 33 rows identical |

P32-10 FAIL — /opt/data/tmp/probe123/P32/P32-10_CANARY.md · image a9d8bb2cb578 / binary sha 5d9796edc21d · suite C1..C5 4 PASS 1 FAIL · open: revoke kill 1006 makes the client hop 7803→7802→7803 before FORWARD_AGENT_REVOKED latches (hop count 1→3); decide if the walk must not hop on a revocation-killed session
