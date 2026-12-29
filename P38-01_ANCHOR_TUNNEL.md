# P38-01 — ANCHOR TUNNEL via OVH probe server (agent gorproxmox) — BLOCKED (no transport)

unit: P38-01
owner: operative
workflow: wf_probe1 / milestone P38
reviewed_by: reviewer
verdict: NEEDS-REVIEW
Commit: aeca918f57bfcb1ee3345895cffdb4ee9941a945
sha: aeca918f57bfcb1ee3345895cffdb4ee9941a945
verdict_sha_of_head: aeca918f57bfcb1ee3345895cffdb4ee9941a945
result: BLOCKED — FIX-FIRST (no tunnel created; no URL for the owner)

## 0. Summary

The tunnel API requires a dispatchable agent. `gorproxmox` is registered but has NO live
websocket (`dispatchable:false`, `liveness_source:registry-only`, `stale_reason:no_transport`)
— measured 10:09Z → 10:35Z, last successful agent connection 09:11:08Z, disconnected 09:15:17Z.
POST /api/v1/agents/gorproxmox/tunnel → HTTP 503 SERVICE_UNAVAILABLE. No listener was opened,
no ANCHOR request was made, nothing was restarted, OVH DNAT/iptables untouched.

## 1. Host / probe server (measured)

Host: falke-ovh (OVH 139.99.239.235), CT100 = 10.10.10.100.

```
$ pct exec 100 -- docker ps --format "{{.Names}} | {{.Status}} | {{.Ports}}"
operator-op01-probe-1-v12014 | Up 4 hours | 0.0.0.0:7701->7701/tcp, [::]:7701->7701/tcp
$ pct exec 100 -- docker inspect operator-op01-probe-1-v12014 --format "net={{.HostConfig.NetworkMode}}"
net=bridge
```

```
$ curl -s -m 6 http://10.10.10.100:7701/health
{"active_agents":2,"server_version":"v1.20.14","stale_agents":2,"stale_threshold_seconds":90,"status":"ok","total_agents":4,"uptime_seconds":135762}
```

Agents (GET /api/v1/agents, operator token from /opt/data/projects/ANCHOR/.secrets/probe_operator_token — not printed):

```
gorproxmox      active  dispatchable=False  liveness_source=registry-only  last_heartbeat=2026-12-29T10:31:31Z
radxa-e54c      active  dispatchable=True   liveness_source=ws
relay/fwd-srv-073dd2f8/balrog-win  inactive dispatchable=False registry-only
dietpi-arr      active  dispatchable=True   liveness_source=ws
```

gorproxmox row (10:31:31Z):

```
{"agent_id":"gorproxmox","version":"1.20.11","os":"linux","arch":"amd64","status":"active",
 "dispatchable":false,"stale":true,"stale_reason":"no_transport","liveness_source":"registry-only",
 "connection_started_at":"2026-12-29T09:11:08Z","connection_uptime_seconds":4831,
 "ping_timeouts":768,"reconnects":179,"last_error":"tunnel not found",
 "dispatch_error":"agent gorproxmox has no route: not in the direct conn-map and no relay channel carries it; registered (status=active), no live ws connection, last seen 7s ago",
 "capabilities":["exec","filesystem","process","tunnel","mitm","debug","capture","input","clipboard","exec.system","credential","update"]}
```

Server log for gorproxmox (docker logs, --since 09:10Z --until 09:20Z):

```
09:11:08 [identity] minted id gorproxmox for agent gorproxmox recorded: path=/data/runtime/agent_identities.json
09:11:08 [server] agent connected: gorproxmox (linux/amd64, mode=outbound, protocol=2)
09:11:36 [server] read error from gorproxmox: websocket: close 1006 (abnormal closure): unexpected EOF
09:11:36 [server] agent disconnected: gorproxmox
09:15:17 [server] read error from gorproxmox: websocket: close 1006 (abnormal closure): unexpected EOF
09:15:17 [server] agent disconnected: gorproxmox
(no connect after 09:15:17Z; flows from 09:11:57Z on: "agent gorproxmox has no route ... no live ws connection")
```

Same outage already recorded by another unit: `.workflow/M12-55.md` (conductor) — "gorproxmox
PROBE agent transport no_transport since 2026-12-29T07:48:34Z, exec HTTP 503".

## 2. Tunnel API calls (measured)

Schema read from `internal/server/tunnel.go` / `api_v1.go`:
`POST /api/v1/agents/{id}/tunnel {"target_host":"…","target_port":N,"listen_port":N}`
→ `{"tunnel_id":"…","listen_port":N,"verified":true,"loopback":{"ok":true,"latency_ms":N}}`.
Close: `POST /api/v1/agents/{id}/tunnel-close {"tunnel_id":"…"}`. List: `GET /api/v1/agents/{id}/tunnels`.

Free listen port check on CT100 (e.g. 18890): `ss -lntp` shows only 0.0.0.0:7701; TCP connect 127.0.0.1:18890 → `18890_FREE`.

```
$ curl -s -m 20 -X POST -H "Authorization: Bearer $TOK" -H 'Content-Type: application/json' \
  -d '{"target_host":"10.99.0.50","target_port":8080,"listen_port":18890}' \
  http://10.10.10.100:7701/api/v1/agents/gorproxmox/tunnel
http=503
{"ok":false,"error":{"code":"SERVICE_UNAVAILABLE","message":"agent gorproxmox has no route: not in the direct conn-map and no relay channel carries it; registered (status=active), no live ws connection, last seen 10s ago"}}

$ curl -s -m 15 -X POST -H "Authorization: Bearer $TOK" -H 'Content-Type: application/json' \
  -d '{"command":"hostname"}' http://10.10.10.100:7701/api/v1/agents/gorproxmox/exec
http=503
{"ok":false,"error":{"code":"AGENT_UNAVAILABLE","message":"agent gorproxmox has no route: not in the direct conn-map and no relay channel carries it; registered (status=active), no live ws connection, last seen 6s ago","detail":{"agent_id":"gorproxmox","call":"exec","exit_code":null,"ran":false,"started_at_utc":"2026-12-29T10:35:52.984089145Z","tz":"Local","tz_offset_min":0}}}

$ curl -s -m 8 -H "Authorization: Bearer $TOK" http://10.10.10.100:7701/api/v1/agents/gorproxmox/tunnels
{"ok":true,"data":{"data":{"tunnels":[]},"ok":true}}
```

## 3. Reachability matrix (what could be dialled)

| from | target | command | result |
|------|--------|---------|--------|
| gorproxmox agent host | 10.99.0.50:8080/443, 127.0.0.1:8080/443, docker bridge IPs, caddy port | — | **NOT RUN** — agent not dispatchable, no exec path onto that host |
| CT100 (10.10.10.100) | 10.99.0.50:8080 | `timeout 5 bash -c 'cat </dev/null >/dev/tcp/10.99.0.50/8080'` | FAIL |
| CT100 (10.10.10.100) | 10.99.0.50:443 | same, port 443 | FAIL |
| radxa-e54c (exec, HTTP 200) | 10.99.0.50:8080 / 443 | `timeout 4 bash -c 'cat </dev/null >/dev/tcp/10.99.0.50/8080'` | FAIL8080 / FAIL443 (hostname 6da1d494b481) |
| dietpi-arr (exec, HTTP 200) | 10.99.0.50:8080 / 443 | same | FAIL8080 / FAIL443 (hostname DietPi-NAS) |
| operative container | 172.16.120.51:8006 / :22 | `cat </dev/null >/dev/tcp/...` | FAIL / FAIL |
| OVH host tailnet | gorizia node | `tailscale status` | no Gorizia/Gorproxmox node in tailnet; only falke-ovh, falke-hetzner-1, balrog, dietpi-arr, etc. |

No subnet scan was performed; each candidate got a single TCP connect.

## 4. What was stood up

NOTHING. No listener, no socat/nc forward, no pct exec 400 call, no token change, no iptables/DNAT change,
no container restart, no delete. Port 18890 on CT100 confirmed free before the attempt and still free.

## 5. StartedAt — before/after

`deploy-anchor-1` and `deploy-caddy-1` live in CT400 (10.99.0.50) on the Gorizia PVE host.
That host is reachable only through the gorproxmox agent (dead) — `10.99.0.50`, `172.16.120.51:22/8006`
all fail from every reachable host (see §3). StartedAt is therefore **NOT MEASURABLE this unit**, and
**no action was taken** on CT400 or on any container anywhere (no restart, no write).

## 6. URL for the owner

NONE. No tunnel exists (`tunnels: []`), so there is no `http://10.10.10.100:<port>` to hand over.

Close command when a tunnel exists (for the record):
`curl -s -X POST -H "Authorization: Bearer $TOK" -H 'Content-Type: application/json' -d '{"tunnel_id":"<id>"}' http://10.10.10.100:7701/api/v1/agents/gorproxmox/tunnel-close`
Nothing was left open by this unit, so no close call is owed.

## 7. Open items (in dependency order)

1. **BLOCKER — gorproxmox agent has no transport.** Agent host (Gorizia PVE, 172.16.120.51) needs the
   probe agent service restarted / its ws re-established (agent v1.20.11, server v1.20.14; 179 reconnects,
   last connected 09:11:08Z, disconnected 09:15:17Z, `ping_timeouts 768`). Only GR15/iDRAC/VPN reaches that host.
2. **Then — tunnel target.** Precedent `M12-32 §0`: a tunnel to `10.99.0.50:8080` through gorproxmox
   REFUSED with `TUNNEL_FIRST_BYTE_FAILED` (the agent host cannot reach the CT400 address). Per brief the
   fallback is a listener that does reach ANCHOR, stood up inside CT400 via `pct exec 400` (socat/nc on
   the anchor loopback port) and the tunnel pointed at that — this needs the agent exec route back.
3. **Exposure hazard (pre-existing):** the tunnel listener is opened by the probe server process inside its
   container network namespace (measured `net=bridge`, only 7701 published). So a tunnel listen port is
   NOT `10.10.10.100:<port>` — it would bind the container IP (172.x) and would not be reachable at the CT
   address unless published. And as the brief notes, the tunnel is unauthenticated on the listen address.
   Reviewer should grade both.
