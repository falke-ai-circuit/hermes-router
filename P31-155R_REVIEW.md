unit: P31-155R review
owner: reviewer
sha: 1b02db8
hosts: ovh verified live (docker inspect/ps/logs + /health + /api/v1/topology + /api/v1/agents over falke-ovh -> pct exec 100) | radxa operator-reported (root@100.71.4.28 refused /opt/data/.ssh/hostinger_key: "Permission denied (publickey,password)"; no sshpass, no paramiko on this host — no second route attempted, nothing scanned)
suite: /health ovh {"active_agents":2,"server_version":"v1.20.12","stale_agents":1,"stale_threshold_seconds":90,"status":"ok","total_agents":3,"uptime_seconds":1049} | topology ovh 3/2: server (v1.20.12), radxa-e54c (relay, 1.20.12, active), gorproxmox (agent, 1.20.11, active)
reviewed_by: reviewer
verdict: PASS
verdict_sha_of_head: 1b02db8e930a64227b6a6059a8548769f6ae6e5d
open: balrog-win stays radxa-local until its transport drops (no re-parent when the uplink wires, so "next reconnect" is unbounded); the seal-key hazard is OVH-wide (/var/lib/probe is not mounted on either host), not radxa-only; three radxa figures (first-boot 17:37:03 StartedAt, both key shas, the "0 carried" log line) have no capture in the bundle.

# P31-155R — review of the v1.20.12 rollout (OVH CT100 + Radxa)

RECIPIENT EXPERIENCE: I ran the live surface myself — `docker inspect` / `docker ps -a` / `docker logs` on 100, `curl /health`, `/api/v1/topology` and `/api/v1/agents` with the operator token — and re-derived every OVH number in P31-155_ROLLOUT.md. Radxa I could not enter; it is labelled operator-reported everywhere below and no radxa fact is load-bearing for the verdict.

Method: read the request (is each host running the new process, and is every claim measured) before opening the artefact; verified from the running surface, not from the report's prose; every command quoted below was executed in this session and its output is quoted verbatim. Materiality: V1/V2/V7 = M1 (verdict-bearing, live checks); V4 = M1 (source read at the cut sha); V5/V6 = M1 classification + M2 timeline; radxa bundle = M2 spot-check of internal consistency.

## V1 OVH PROCESS — PASS (E1)

```
8cad8dc4f55dd9fe40a2a62e42e0a7eb0b5a5340506e7d6716a6c9cec8fec8f1 2026-12-14T17:33:54.258599793Z
ghcr.io/falke-ai-circuit/probe@sha256:c678d5209219b6e500619c8cec5b1ca56fe7a83c3023726d43a84acff3103e3e 0
```

- Container id equals the artefact's D1 id (`8cad8dc4f55d…`) and differs from the D0 id (`ec9570904a65…`, verified on the parked container).
- StartedAt `17:33:54Z` post-dates the cut: commit 1b02db8e930a64227… is `2026-12-14 16:53:35 +0000`, the image is `created 2026-12-14T16:55:25.798Z`. StartedAt is 40 min after the cut, 38 min after the build. It is a new process, not a restarted old one.
- `Config.Image` names the index digest `c678d520…` exactly; RestartCount 0.
- `/health` on 7701: `"server_version":"v1.20.12"`, `"status":"ok"`, 2 active / 3 total / 1 stale — matches the artefact body field for field.
- `/app/probe version` in the container: `PROBE v1.20.12` (artefact's claim confirmed).
- RestartPolicy `unless-stopped` on both new and parked — the rollout did not change it.

## V2 OVH CONTINUITY — PASS (E1)

`docker ps -a` (trimmed to the probe project plus the only other recent entries):

```
operator-op01-probe-1-v12012         Up 17 minutes                c678d5209219
operator-op01-probe-1-v12011-parked   Exited (2) 17 minutes ago    d946b96c69e3
agent-core-hermes-1                  Up 2 days                    nousresearch/hermes-agent:v1.0.2
buildx_buildkit_p31builder0          Up 4 days                    moby/buildkit:buildx-stable-1
researcher-rs01-crawl4ai-1           Up 10 days (healthy)         unclecode/crawl4ai:latest
... (remaining 21 containers: Up 2 weeks / 8 days / 2 days — none restarted today)
```

- Old container is **stopped, not deleted**: id `ec9570904a65f87c…`, StartedAt `2026-12-11T15:37:50.712687729Z`, FinishedAt `2026-12-14T17:33:51.293283074Z`, exit code 2, image `sha256:d946b96c69e3…` (v1.20.11). Both D0 values match the artefact exactly.
- Rollback path is real, not paper: the parked name in the artefact's command (`operator-op01-probe-1-v12011-parked`) is the name on disk; the rename target `operator-op01-probe-1-v12012-bad` is free; image `d946b96c69e3` is still present (it is the parked container's own image). Four commands run as written. (Minor: the rollback never removes the `-bad` container, so parked containers accumulate — one per rollout. Not blocking.)
- "Nothing else was touched" survives the test: every other container's uptime predates 17:3x today by at least 2 days; the only two 17-minute objects are the new container and the parked one.
- Config parity with the parked container, byte-compared through `docker inspect` (not eyeballed): Cmd True, Env True, WorkingDir True, Mounts True (same three: volume `operator-op01_probe-data:/data`, binds `…/probe/runtime:/data/runtime`, `…/logs/falke/probe:/data/logs`), PortBindings True, NetworkMode True. The artefact's claim that the image default Cmd drops `--allow-disabled-token-ttl`, `--flows-path`, `--blacklist-cidr` is true: container Cmd has all three, image Cmd (32 args) has none of them (`HAS []`). Keeping the old Cmd was right — `--blacklist-cidr ''` and `--token-ttl 0` with `--allow-disabled-token-ttl` are behaviour, not cosmetics.
- Data continuity: `/data/runtime/revoked_agents.json` sha256 `302d19b5943f08cb17698f32c640463ba65becde0d3caa936388fb0acec292fe`, **30 revoked entries** — both figures in the artefact, both re-derived. `registry.json` is live and has moved on again since capture (`33e7bd11…` now); that is a volatile file, so "7ca54abd at D1" is a point-in-time statement, not a discrepancy. `audit.jsonl` carries 898,372 lines and 18 entries inside the 17:33–17:35 swap window — no audit gap across the cut.

## V3 RADXA EVIDENCE — PASS as operator-reported (E4 for container facts, E1 corroboration from OVH)

- `ssh -i /opt/data/.ssh/hostinger_key root@100.71.4.28` → `Permission denied (publickey,password)`. `sshpass` and `paramiko` are both absent here, so even the artefact's documented password path could not be exercised. I did not reach radxa and I am not claiming I did.
- The bundle `/opt/data/tmp/probe123/P31/p31155/radxa_final/` stands on its own mechanically: `radxa_new_inspect.json` → id `b71d4ba82336…`, StartedAt `2026-12-14T17:45:06.382946831Z`, image `…@sha256:c678d520…`, RestartCount 0, mounts `[('bind','/home/radxa/probe-data','/data')]`; `radxa_new_img.json` → image id `sha256:9b84a1c3…` with RepoDigests pointing at the index; `radxa_health.json` → `"server_version":"v1.20.12"`, 1 active / 1 total / 0 stale, `uptime_seconds:145`; `radxa_topo.json` → 3 nodes / 2 edges (server, srv-5d0d34e2 relay, balrog-win agent); `radxa_peers.json` → `link_state:"connected"`, `token_present:true`, `token_fp:"7b30e8dd"`.
- Internal consistency check that a hand-written file set would have to fake deliberately: uptime 145 s against a 17:47:32 capture implies a process start at 17:45:07, which is the restarted StartedAt (17:45:06) to the second. D0 radxa inspect (`radxa_old_inspect.json`) carries id `cfe0e4209f22…` and StartedAt `2026-12-11T15:01:18.639165432Z`, matching the artefact's D0 column.
- Independent corroboration from OVH (E1, not radxa's word): `/api/v1/agents` shows `radxa-e54c` version **1.20.12**, status active, `last_seen_age_seconds: 6`, `connection_started_at: 2026-12-14T17:45:07Z`. A radxa process running v1.20.12 with a live link is therefore measured from the far side even though the host is closed to me.
- Flags — claims with **no capture in the bundle**, prose only: (a) the first-boot StartedAt `2026-12-14T17:37:03.248638354Z` — the inspect file holds only the post-restart value, so "StartedAt twice" is a narrative, not evidence; (b) the two key shas `78b16f5c…` / `7e51bcf2…` — no command output; (c) `uplink wired … 0 carried client(s) re-forwarded` — no log capture. The consequence those support is independently visible (balrog is radxa-local; OVH's relayed identity is inactive), so none of the three is load-bearing for the verdict, but they are not measured.
- Timeline wrinkle (M2): `radxa_topo.json` records the current uplink edge `connected_at 2026-12-14T17:46:30.489431385Z`, while OVH records `radxa-e54c connection_started_at 17:45:07Z`. Both are "connected now", but they are not the same connection start — there was an intervening redial the narrative does not timestamp (it only says a `dial-now` was issued later).

## V4 THE SEAL-KEY DEVIATION — cause CORRECT, remedy CORRECT, residual named but under-scoped

Source at the cut (`/opt/data/workspace-operative/probe`, HEAD `1b02db8`, clean tree):

- `internal/server/credentials.go:58-67` — `DefaultCredentialStore()`: `path := os.Getenv("PROBE_SECRET_STORE")`, default `"/var/lib/probe/secrets.json"`.
- `:69-71` — "The AES key is read from PROBE_SECRET_KEY … or from a 0600 key file **beside the store**."
- `:99-112` — `PROBE_SECRET_KEY` (hex/base64/raw) else `keyPath := filepath.Join(dir, "secret.key")`.
- `:113-120` — mints 32 random bytes and writes `0600` when the file is absent. Read once, at `OpenCredentialStore` — i.e. at process start.

So the artefact's stated cause is exactly right: key and store live at `/var/lib/probe/…`, which is container-filesystem (image layer) unless something mounts it; the radxa container mounts only `/home/radxa/probe-data:/data` (verified in the evidence inspect), and the sealed peer blob lives under `/data/runtime/servers.json` which does survive. New container ⇒ new minted key ⇒ `token_unsealable`. Not a mounted-volume mistake, an unmounted-path mistake. Pre-existing since the 12-11 roll, as the artefact says.

Remedy is the one that could have worked, and did: because the key is read only at startup and `docker restart` keeps the writable layer, `docker cp` from the parked container + restart restores the pre-existing key without a recreate. Corroborated from the far side — `token_fp:"7b30e8dd"`, `link_state:"connected"`, `radxa-e54c connection_started_at 17:45:07Z` (the restart was 17:45:06); a link cannot come up if the token does not unseal.

Residual risk: named ("kept on the host for the next recreate"; "product fix (open): persist the seal key across recreates") but **under-scoped on two counts**:
1. The stash `/home/radxa/probe-data/secret.key.restored-20261214` is a manual file, not a wired path — nothing reads it at boot; the next recreate repeats the outage unless a human repeats the copy. The peer stays sealed to a key whose only surviving copies are the parked container and that stash.
2. It is not radxa-only. The new OVH container mounts only `/data`, `/data/runtime`, `/data/logs`, and `/var/lib/probe` **does not exist in it at all** (`ls: cannot access '/var/lib/probe/'`). OVH's vault key is minted lazily on first credential write, and any OVH recreate loses it — same failure mode, same operator surprise, on the host the artefact calls clean.

A permanent fix has to do all four: (a) put the store and its key on the persisted volume — either `PROBE_SECRET_STORE=/data/secrets.json` (already supported, no code change) so the key lands at `/data/secret.key`, or a bind/named volume on `/var/lib/probe`; (b) migrate the **existing** key (`78b16f5c…` on radxa, whatever OVH mints) into that location *before* the next recreate, or the already-sealed tokens become unreadable again; (c) make the roll script assert key safety pre-recreate (copy the key out, or refuse if `PROBE_SECRET_KEY` is unset and the store is not on a volume); (d) make the boot failure loud and actionable — it already logs `token unsealable — no retry`, which should name the path and the restore command, not just the symptom.

## V5 THE FORWARDING DEVIATION — deployment artefact at the trigger (classification correct), product gap at the consequence (under-stated)

Evidence quoted in the artefact, `internal/server/forward_policy.go` at 1b02db8:

```
193 //  1. no uplink -> chain root -> register locally (relay/relay_all terminate)
210 return ForwardDecision{Policy: policy, Reason: "chain root: no uplink configured, registered locally"}, nil
```

Rule 1 firing while the uplink was not yet wired is the documented behaviour, not a misconfiguration: nothing on either host is set wrong, and the same window exists on any restart of radxa, including a rollback. On that axis the artefact is right, and it is right to call the window a deployment artefact.

What the artefact under-states is persistence. It says "the carry resumes on balrog's next reconnect". True conditionally — but balrog is registered locally and **active**, so nothing schedules a reconnect, and OVH's copy is `inactive / stale_reason:"no_transport" / dispatchable:false / last_heartbeat 2026-12-14T17:33:48Z` (it never re-reported after the 17:33:54 swap). "Next reconnect" can therefore be tomorrow or never. Radxa's topology also reports `advertised_children: 0` and OVH shows the relay with no balrog child, i.e. there is no re-parent of locally-registered clients when the uplink transitions to up. That missing behaviour is a product gap a next unit should chase (re-parent queued local registrations on uplink wire, or defer the local decision briefly while an uplink is configured); it is not a rollout defect and it does not block this deployment. The artefact does name the impact ("at D0 that agent was commandable from OVH through radxa and right now it is not") — which is why this is a correction to the sentence about self-healing, not a reclassification.

## V6 E2E_KEY_REQUIRED — expected refusal, pre-existing, not introduced (E1/E2)

New container: 37 `refusing plaintext agent hello (posture on) — E2E_KEY_REQUIRED remote=10.10.10.1:<port>` lines in ~19 minutes. Parked v1.20.11 container: **10,888** identical lines (`grep -c` = 10888), spanning 2026-12-10 21:23 → 2026-12-14 17:33, i.e. the same refusal at the same rate before this rollout. E2E posture was not touched: `--e2e=true` is in both containers' Cmd, and Cmd is byte-identical (verified above). Classification "expected refusal of a plaintext peer by a key-required listener" is correct.

Two precision notes the artefact should carry: (a) the ~30 s cadence is the **throttle**, not the attempt rate — the throttled line itself says `refused 37 plaintext hello(s) since last report` every ~30 s, so the client at 10.10.10.1 is retrying ≈1.2×/s, ~37× more refusals than "repeats every ~30s" implies; (b) it is not gorproxmox — that agent is connected and heartbeating (`connection_started_at 17:33:56Z`, `last_seen_age 2s`, `sec_state:plaintext`), so placing its row next to the refusal lines invites the wrong inference. The refused peer is some other plaintext client on 10.10.10.1 in a retry loop — a pre-existing client-side config issue, outside this rollout.

## V7 TOPOLOGY COUNTS — PASS (E1 on OVH; operator-reported on radxa)

Live `/api/v1/topology` on OVH: **3 nodes / 2 edges** — `server` (v1.20.12, active), `radxa-e54c` (relay, 1.20.12, active, `advertised_children: 0`, `identity_confidence: unknown`, `host_id: b71d4ba82336`), `gorproxmox` (agent, 1.20.11, active). Exactly **one** agent node, one relay, one server: the P31-153 duplicate-local-agent defect is **not** present. `total_agents: 3` in /health is the agent registry (gorproxmox + radxa-e54c + the inactive relayed `relay/fwd-srv-073dd2f8/balrog-win`), not a third topology node — the two numbers are consistent, not contradictory. Radxa's 3/2 (server, srv-5d0d34e2 relay, balrog-win agent) comes from the operator bundle and has the same single-agent shape.

Identity advisory (M3, recurring): OVH logs `topology: radxa-e54c declares server_id "radxa-e54c" and no relay node carries that name — keeping its own node instead of merging on host_id "b71d4ba82336"` about once a minute. Counts are unaffected (verified), so "cosmetic" is defensible, but `identity_confidence: unknown` on the relay OVH depends on is worth a follow-up, not a silent cosmetic.

## Shape

SHAPE none — the reviewed unit adds no code (rollout + report only; no source, compose or config change in the cut).

## Hostile attacks (recorded, all addressed)

- A1 "radxa evidence is fabricated": the bundle is internally consistent (uptime 145 s ⇒ start 17:45:07 vs StartedAt 17:45:06) and OVH independently reports radxa-e54c at v1.20.12 with a live link — a forger would have to fool OVH's agent table too. Residual: the three prose-only figures in F2 are not covered.
- A2 "rollback is a paper path": names, free target name, image presence and the parked container's original key all checked on disk.
- A3 "data loss hidden behind a matching hash": revoked_agents.json sha AND 30-entry count both re-derived; audit log has no gap across the swap.
- A4 "'nothing else touched' is untrue": full `docker ps -a` uptime sweep — nothing else restarted today.
- A5 "E2E_KEY_REQUIRED is the rollout's fault": 10,888 identical pre-rollout lines on the parked container.
- Drift check — request: the brief asked for the running surface, and the review used it, not the report's prose. Implementation: no code in this unit. Verification: I re-ran every OVH figure rather than restating the artefact; the only cells resting on operator output are labelled E4.

## Findings (none blocking)

- F1 (M2, classification sharpening): "carry resumes on balrog's next reconnect" — the un-carried state is unbounded (balrog active, no re-parent on uplink wire). Next unit: carry over locally-registered clients when the uplink wires.
- F2 (M2, measurement): three radxa figures have no capture in the bundle — first-boot StartedAt 17:37:03, the two key shas, the "0 carried client(s) re-forwarded" line. Capture them next recreate.
- F3 (M2, scope): the seal-key hazard is OVH-wide — `/var/lib/probe` is absent from the new OVH container, so the next OVH recreate loses its vault key the same way. Apply the V4 permanent fix to both hosts, and migrate the existing key before any recreate.
- F4 (M3, precision): E2E rates — quote the throttled counter (`37 refused / 30 s`) rather than the log cadence, and say explicitly that gorproxmox is not the refused peer.

## Verdict

PASS. V1 proves the new process on OVH with a post-cut StartedAt (`17:33:54Z`), the `c678d520` index digest and `v1.20.12` /health; V2's rollback path exists on disk and nothing else was disturbed; V3 is honestly labelled — radxa is operator-reported (login refused), corroborated from OVH but not invented as verified; V4's cause and remedy are correct against the source and the far-side link state, with the residual risk named; V5 is correctly a deployment-window artefact with the impact raised; V6 is the expected pre-existing refusal; V7 shows 3/2 with a single agent node on both hosts. F1–F4 are corrections and follow-ups for the next unit, not blockers on this deployment.

Reproduce (all read-only): `ssh -i /opt/data/.ssh/hostinger_key root@falke-ovh.taile20c3e.ts.net` then `pct exec 100 -- docker inspect operator-op01-probe-1-v12012`, `docker ps -a`, `docker logs … | grep -c E2E_KEY_REQUIRED`, `curl -s http://127.0.0.1:7701/health`, and `curl -H "Authorization: Bearer $TOK" http://10.10.10.100:7701/api/v1/{topology,agents}`; source at `/opt/data/workspace-operative/probe` @ 1b02db8.
