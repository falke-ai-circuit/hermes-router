# P32-11 — CLOSE verification of milestone P32 (multi-server client fallback)

```
unit: P32-11
owner: orchestrator
sha: d63b5cb3a887ffe4861f9b6b924ce352d38bd378 (probe main head; no product commit by this unit)
suite: R1 PASS · R2 PASS · R3 PASS (build/vet/tests) · C4 FAIL (recorded, owner ASK pending)
verdict: PASS
reviewed_by: orchestrator (self-verified from primary evidence — no child claim inherited)
verdict_sha_of_head: d63b5cb3a887ffe4861f9b6b924ce352d38bd378
open: C4 — revoke session-kill 1006 hops 7803->7802->7803 before FORWARD_AGENT_REVOKED latches (design §4.1(2) named hazard; owner ASK msg 19093 default accept per D-6)
DOCS: README.md:99-106 already documents servers[] + per-entry pins at d63b5cb; CHANGELOG.md has no 1.20.x entry (top is v1.18.6) — changelog entry owed with the cut, not with this CLOSE
release_vehicle: next PATCH cut on the 1.20 line (v1.20.14); client-behaviour change only, NO protocol change (version policy 26.11 forbids a minor jump)
```

## What this unit did

Verified the milestone gate rows from primary evidence with the orchestrator's own
commands, re-reading the raw capture files and the repo at d63b5cb. No verdict in
this artefact is inherited from a child's close report.

## R1 — failover observed live (kill server 1, agent lands on server 2, hop logged, same agent id) — PASS

Raw capture files (operative, Hetzner 128.140.61.103 amd64, 2026-12-27), re-read
this turn from `/opt/data/tmp/probe123/`:

- `p3210_c3_stop.txt` — server 1 (`p32-10-s1`) stopped.
- `p3210_c3_log.txt` — client log after the kill:
  `2026/12/27 17:42:19 [failover] hop=1 agent=p32-a from_index=0 to_index=1
  from=ws://127.0.0.1:7802/ws to=ws://127.0.0.1:7803/ws trigger=transport
  attempts=0 revocation_state=unconfirmed err="session dropped (transport)"`
  followed by `Connected.`
- `p3210_c3_status.json` — `revocation_state: unconfirmed`,
  `active_server: ws://127.0.0.1:7803/ws`, `failover_hops: 1`.
- `p3210_c3_s2_agents.txt` — server 2 `/api/v1/agents`: `agent_id p32-a`,
  `status active`, `connected_at 2026-12-27T17:42:19Z` — the SAME agent id.
- `p3210_startedat_before.txt` vs `p3210_startedat_after.txt` — `diff` empty,
  33 rows: prod containers' StartedAt unchanged.

## R2 — back-compat cell on an unchanged old config — PASS (orchestrator's own run)

Run by this lane at 18:55Z from a fresh build of d63b5cb (scratch
`/opt/data/profiles/orchestrator/cache/scratch/p3211/`), single-`server` config:

```
{"server":"ws://127.0.0.1:7799","token":"testtok","name":"p32-agent",
 "backoffMin":"1s","backoffMax":"8s","maxRetries":0,"e2e_enabled":false}
```

One server on 127.0.0.1:7799, client connects, server `kill -9`, backoff, server
restart, client reconnects. Measured greps on the client log:

| assertion | count |
|---|---|
| `Connected.` | 2 |
| `read error: websocket: close 1006` | 1 |
| `Disconnected, reconnecting...` | 2 |
| `Connection failed (attempt 1)` | 1 |
| `Connect candidates:` | 0 |
| `[failover]` | 0 |
| `agent connected` (srv.log) | 2 |

Backoff observed: 1.43s → 2.93s → 5.10s → 8.19s (backoffMax 8s). Status record
snapshot while connected contains no `revocation_state` key (omitempty holds for a
no-hop run). All §9 assertions hold.

## R3 — in-repo gate at d63b5cb (orchestrator's own commands) — PASS

```
go build ./...                                                BUILD_OK
go vet ./internal/agent ./internal/modes ./cmd/...            VET_OK
go test ./internal/agent -run 'TestP3204|TestP3205|TestP3206|TestP3207|TestP3208|TestP3209' -count=1
   ok github.com/falke-ai-circuit/probe/internal/agent  15.843s
go test ./internal/agent -run 'P2803|P1904|P19R1' -count=1
   ok github.com/falke-ai-circuit/probe/internal/agent  9.234s
```

## C4 — recorded FAIL (not a P32 gate row)

`p3210_c4_log.txt` / `p3210_c4_status.json`: refusal `FORWARD_AGENT_REVOKED` is
logged and the refusal latch holds (hop count frozen at 3 over 66 refusals), but
the revoke-triggered session kill arrives as a transport 1006 and hops
(hop=2, hop=3) before the latch. Design §4.1(2) names exactly this hazard and
D-6 ships the explicit degraded state instead of a gate. Owner decision asked in
banner msg 19093 (18:17Z) — default: accept per D-6.

## Milestone gate

`failover observed live (…) + back-compat cell on an unchanged old config` — both
rows verified above from primary evidence. Milestone P32 closes with the C4 item
open on the owner's desk.
