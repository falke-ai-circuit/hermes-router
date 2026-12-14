unit: P31-155
owner: operative
image: ghcr sha256:c678d5209219b6e500619c8cec5b1ca56fe7a83c3023726d43a84acff3103e3e (index; amd64 id == index on CT100 containerd store, arm64 id 9b84a1c3 on radxa classic store)
hosts: ovh-ct100 v1.20.12 | radxa v1.20.12
suite: /health ovh ok | /health radxa ok | topology ovh 3/2 | topology radxa 3/2
reviewed_by: reviewer   (review leg follows)
verdict: NEEDS-REVIEW
verdict_sha_of_head: 1b02db8 (no source commit this unit — the only commit is this report)
open: seal key /var/lib/probe/secret.key is image-layer and does NOT survive a container recreate — radxa peer token came up unsealable until the old key was restored; balrog-win landed local on radxa instead of carried upstream (DecideForward rule 1 fired 1s before the uplink wired); OVH still logs E2E_KEY_REQUIRED for a plaintext hello from 10.10.10.1
---

# P31-155 — v1.20.12 rollout: OVH CT100 + Radxa

Proven on the RUNNING process, not on the tag: `docker inspect` StartedAt moved on both hosts,
`/health` answers `server_version: v1.20.12`, and `/app/probe version` inside each container prints
`PROBE v1.20.12`. Method: recreate each container from its own OLD inspect (argv/env/mounts/ports
copied, image pinned by digest), park the old container under a `-parked` name, never `docker rm`.

## Image (one pinned index, two platform ids)

| fact | value |
|---|---|
| tag | `ghcr.io/falke-ai-circuit/probe:v1.20.12` |
| index digest | `sha256:c678d5209219b6e500619c8cec5b1ca56fe7a83c3023726d43a84acff3103e3e` |
| label version / revision | `1.20.12` / `1b02db8e930a64227b6a6059a8548769f6ae6e5d` |
| created | `2026-12-14T16:55:25.798Z` |
| amd64 | CT100 image id `sha256:c678d520…` (id == index digest under the containerd store) |
| arm64 | radxa image id `sha256:9b84a1c3077e87de43a8aa5e48cde09716effded4051d201579667f744e8c597`, RepoDigests still the index |

Both platforms exist for this tag — verified before either swap, not assumed from the amd64 pull.

## OVH CT100 (operator-op01)

| | before (D0) | after (D1) |
|---|---|---|
| container | `ec9570904a65f87c8b17a9a6806f45ccc9454a33711ebce41efd015dd3a73e86` | `8cad8dc4f55dd9fe40a2a62e42e0a7eb0b5a5340506e7d6716a6c9cec8fec8f1` |
| name | `operator-op01-probe-1-v12011` | `operator-op01-probe-1-v12012` |
| StartedAt | `2026-12-11T15:37:50.712687729Z` | `2026-12-14T17:33:54.258599793Z` |
| image | `d946b96c69e3` (v1.20.11) | `c678d5209219` (v1.20.12) |
| /health | `server_version v1.20.11`, 3 active / 3 total | `server_version v1.20.12`, 2 active / 3 total / 1 stale |
| `/app/probe version` | — | `PROBE v1.20.12` |

Cmd, Env and WorkingDir are byte-identical to the parked container (the image's default Cmd drops
`--allow-disabled-token-ttl`, `--flows-path` and `--blacklist-cidr`; the rollout deliberately kept the
OLD Cmd). Mounts are the same three (volume `operator-op01_probe-data:/data`,
`/docker/agent-core/data/workspace-operative/probe/runtime:/data/runtime`,
`/docker/agent-core/data/logs/falke/probe:/data/logs`), only the listing order differs.
Port 7701/tcp unchanged. Parked container exited 2 at `2026-12-14T17:33:51Z`.

Data parity: `/data/runtime/revoked_agents.json` sha256 `302d19b5943f08cb17698f32c640463ba65becde0d3caa936388fb0acec292fe`
(30 entries) — byte-identical to D0. `registry.json` moved `aad2d519…` → `7ca54abd…` because
`radxa-e54c` re-registered with a new host id after its own recreate (expected, not drift).

Rollback (one line each):
```
pct exec 100 -- docker stop operator-op01-probe-1-v12012
pct exec 100 -- docker rename operator-op01-probe-1-v12012 operator-op01-probe-1-v12012-bad
pct exec 100 -- docker rename operator-op01-probe-1-v12011-parked operator-op01-probe-1-v12011
pct exec 100 -- docker start operator-op01-probe-1-v12011
```

## Radxa (radxa-e54c, aarch64, host 100.71.4.28)

| | before (D0) | after (D1) |
|---|---|---|
| container | `cfe0e4209f2261057d740a6e03c817a8136d215d6efa6b0fe1618dbc1750f0f2` | `b71d4ba823368a69958a5cdb65c2bded8d7c8f3667d9e7b276128e6ec84e23d3` |
| name | `probe-radxa-v12011` | `probe-radxa-v12012` |
| StartedAt | `2026-12-11T15:01:18.639165432Z` | `2026-12-14T17:37:03.248638354Z`, then `2026-12-14T17:45:06.382946831Z` (seal-key restore restart, same container id) |
| image | `00277e21f54f` (v1.20.11) | `9b84a1c3077e` (v1.20.12, arm64) |
| /health | `server_version v1.20.11`, 1 active / 1 total | `server_version v1.20.12`, 1 active / 1 total / 0 stale |
| `/app/probe version` | — | `PROBE v1.20.12` |

Cmd/Env identical to the parked container (bind `/home/radxa/probe-data:/data`, port 7701/tcp,
`--e2e=true`, `--audit-log /data/logs/audit.jsonl`, admin password `v4lm37.RADXA`, same allowed CIDRs).
Parked container exited 2 at `2026-12-14T17:37:01Z`.

Rollback:
```
sshpass -p radxa ssh radxa@100.71.4.28 'docker stop probe-radxa-v12012 && docker rename probe-radxa-v12012 probe-radxa-v12012-bad && docker rename probe-radxa-v12011-parked probe-radxa-v12011 && docker start probe-radxa-v12011'
```
(The parked container carries the original `/var/lib/probe/secret.key`, so a rollback needs no key work.)

## What did not go as planned — the seal key is not persisted

First boot of `probe-radxa-v12012` logged
`[peers] radxa-e54c: token unsealable — no retry` and `/api/v1/peers` reported
`link_state auth-rejected, state_detail.token_unsealable: true`. The uplink to OVH stayed down and
OVH counted `radxa-e54c` stale.

Root cause (read from `internal/server/credentials.go`, same at 1b02db8): the AES-256 seal key is
`PROBE_SECRET_KEY`, else `<store dir>/secret.key` — and the store defaults to
`/var/lib/probe/secrets.json`, i.e. **inside the container filesystem, not under `/data`**. The
`token_sealed` blob for peer `radxa-e54c` lives in `/data/runtime/servers.json` (survives), the key that
seals it does not (new container minted key `7e51bcf2…` at 17:37 against the old key `78b16f5c…`).
The same break happened on 12-11 during the v1.20.11 roll (old logs, 14:59:26) and was then fixed
by an operator token re-entry — so this is a pre-existing recreate hazard, surfaced again, not new to v1.20.12.

Fix applied (no plaintext token handled): extracted the key from the parked container and installed it
in the new one, then restarted the new container.
```
docker cp probe-radxa-v12011-parked:/var/lib/probe/secret.key /tmp/p31155_old_secret.key   # 78b16f5c0525c7532c0d3872b1f30ac96f6ec95f9bfb4437efe96ed2b28d380b
docker cp /tmp/p31155_old_secret.key probe-radxa-v12012:/var/lib/probe/secret.key
docker restart probe-radxa-v12012
```
Kept on the host for the next recreate: `/home/radxa/probe-data/secret.key.restored-20261214`
(same sha256, 0600). After the restart: `[relay] connected to upstream ws://139.99.209.235:7701/ws
(id=radxa-e54c, transport=7701, candidate 1/1)`, `[peers] uplink wired … (peer adoption)`, and
`/api/v1/peers` → `link_state: connected`.

Product fix (open, for the review leg): persist the seal key across recreates — either
`PROBE_SECRET_KEY` from the data volume or bind `/var/lib/probe` into the volume.

## Second deviation — balrog-win is local on radxa, not carried upstream

`DecideForward` rule 1 ("no uplink → chain root → register locally") ran at `17:45:06` when
`balrog-win` reconnected, one second BEFORE the uplink wired at `17:45:07`, so the client registered
locally and was never re-forwarded (`uplink wired … 0 carried client(s) re-forwarded`). Radxa topology
now: `server v1.20.12 → srv-5d0d34e2 (relay, uplink up)`, `balrog-win (1.20.11) direct, active`.
OVH side: `relay/fwd-srv-073dd2f8/balrog-win` is `inactive` (was active at D0). `POST
/api/v1/peers/radxa-e54c/action {"action":"dial-now"}` redialled the uplink (`link_state connected`
again) but did not move a client that had already registered locally. The carry resumes on balrog's
next reconnect — nothing on either host needs changing. Raised as an open item, not silently accepted:
at D0 that agent was commandable from OVH through radxa and right now it is not.

Also still true after the roll (checked, not introduced by it): OVH logs
`[server] e2e: refusing plaintext agent hello (posture on) — E2E_KEY_REQUIRED remote=10.10.10.1:40604`
and repeats every ~30s (`:48624` 17:47:39, `:55336` 17:48:09; 30 lines in the first 15 min) while
`gorproxmox` (1.20.11, amd64, sec_state plaintext) stays active. The parked v1.20.11 container carried
10,888 of the same lines over ~3 days (≈ every 24s), so the rate and the refusal predate this rollout.
E2E posture was not touched.

## Suite evidence (D1)

- ovh `/health`: `{"ok":true,… "server_version":"v1.20.12","active_agents":2,"total_agents":3,"stale_agents":1,"status":"ok","uptime_seconds":810}`
- ovh topology: 3 nodes / 2 edges — `server v1.20.12`, `radxa-e54c relay 1.20.12 active`, `gorproxmox agent 1.20.11 active`
- radxa `/health`: `{"ok":true,… "server_version":"v1.20.12","active_agents":1,"total_agents":1,"stale_agents":0,"status":"ok","uptime_seconds":145}`
- radxa topology: 3 nodes / 2 edges — `server v1.20.12`, `srv-5d0d34e2 relay v1.20.12 active`, `balrog-win agent 1.20.11 active (direct)`
- cross-host: radxa→OVH uplink `connected`, id `radxa-e54c`, transport 7701

## Identity note

Both servers name themselves after their container hostname: OVH `ec9570904a65` → `8cad8dc4f55d`,
radxa `cfe0e4209f22` → `b71d4ba82336`. Harmless, but OVH now logs the advisory
`topology: radxa-e54c declares server_id "radxa-e54c" and no relay node carries that name — keeping its own
node instead of merging on host_id "b71d4ba82336"`. Cosmetic node naming only; counts unaffected.

## Evidence files

Report commit: the `P31-155` commit on `/opt/data/plugins/hermes_router` main (report file only — no
source, compose or config change was made or pushed by this unit; the cut remains `1b02db8`).

`/opt/data/tmp/probe123/P31/p31155/final/` — `ovh_new_inspect.json`, `ovh_parked_inspect.json`,
`ovh_new_img.json`, `ovh_health.json`, `ovh_topo.json`.
`/opt/data/tmp/probe123/P31/p31155/radxa_final/` — `radxa_new_inspect.json`, `radxa_new_img.json`,
`radxa_health.json`, `radxa_topo.json`, `radxa_peers.json`, `radxa_servers.json`.
D0 bundle: `D0_ovh_inspect.json`, `radxa_old_inspect.json`, `topo_pre.json`.
Scripts: `ovh_roll.py`, `radxa_roll.py`, `radxa_fixkey.sh`, `radxa_evidence.sh`, `ovh_evidence.sh`.
