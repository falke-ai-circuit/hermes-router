unit: P31-175
owner: coder
sha: e70cacbc2cb87e61aaf62617ee078d1f77603b0d (main; no new commit)
suite: arm64 sha256 a687de631c66f3e3430f98a8a06b07c43fced0f23d7d8d7cc4490e9c73ca414d ; windows sha256 b313cc17c570d0088ec3e4fcea07b2720ccec27c7cb9f57827d5256e1990ece1 ; both report PROBE v1.20.13
reviewed_by: reviewer
verdict: NEEDS-REVIEW
verdict_sha_of_head: e70cacbc2cb87e61aaf62617ee078d1f77603b0d
open: balrog-win connected 1s before radxa uplink wired after container restart and stayed local-only until relaunched (DecideForward race, same as P31-155); review of this deploy record pending

# P31-175 — Deploy main head e70cacb to radxa-e54c and balrog-win

No source, config or registry change. No new commit in the probe repo; HEAD and origin/main remain e70cacbc2cb87e61aaf62617ee078d1f77603b0d (worktree /opt/data/tmp/probe123/wt/p31-175main clean at that sha). Deployment is a binary swap plus container restart on radxa and an exe swap plus relaunch on balrog-win.

## C1 — REBUILD FROM MAIN (done)

Env: GOROOT=/opt/data/sdk/go1.23.12, GOTOOLCHAIN=local, GOFLAGS=-mod=vendor.
Recipe: `go build -trimpath -ldflags '-X github.com/falke-ai-circuit/probe/internal/version.Semver=1.20.13' ./cmd/probe/`
(linux/arm64 CGO_ENABLED=0 ; windows/amd64)

C1 build outputs (new builds from e70cacb, NOT the old p31174 builds):
- /opt/data/tmp/probe123/P31/p31175/probe_main_arm64 — sha256 a687de631c66f3e3430f98a8a06b07c43fced0f23d7d8d7cc4490e9c73ca414d, size 16268452
- /opt/data/tmp/probe123/P31/p31175/probe_main_win.exe — sha256 b313cc17c570d0088ec3e4fcea07b2720ccec27c7cb9f57827d5256e1990ece1, size 17398272
- strings on both contains version 1.20.13; version not bumped in this unit.

Pre-deploy production binaries (parked aside, see C5):
- radxa /app/probe.p31169bak — sha256 e41c079db37aad4c69c686d51d79031ea2f90f03ffe6ddede4a543e4671bad13
- balrog-win probe_balrog-win.exe.p31169bak — sha256 92dd29c272c84c23ab2740f5bacadcd760e60192aa86a1065827b8e4da6628e9

## C2 — CANARY FIRST on radxa (done, removed)

Canary ran from alt directory /home/radxa/p31175_canary with the same arm64 build (copy of probe_main_arm64), alt port 127.0.0.1:17701, own data dir /home/radxa/p31175_canary/runtime, e2e=false, while the production container probe-radxa-v12013 stayed untouched on 0.0.0.0:7701.
- argv: `probe serve --addr 127.0.0.1:17701 --token canarytok --admin-password canarypw --require-api-auth --token-ttl 0 --allow-disabled-token-ttl --e2e=false --registry .../runtime/registry.json --operator-db .../operators.json --enrollment-db .../enrollment.json --builder-db .../builds.json --builder-output-dir .../builds --profiles-db .../profiles.json --ca-dir .../ca --audit-log .../logs/audit.jsonl`
- process evidence: wrapper pid 254585, actual probe pid 254586, user radxa, process start Tue Dec 15 13:30:24 2026 (PS/`ps` start), `PROBE v1.20.13`.
- log: `Starting PROBE server v1.20.13 on 127.0.0.1:17701 ...`, one reverse proxy route, embedded frontend, admin op-996d6310d18370a9.
- health: HTTP 200 `{"ok":true,"data":{...,"active_agents":0,"total_agents":0,"status":"ok"}}` (server_version v1.20.13).
- cleanup: killed pid 254586, port returned 000 (closed), /home/radxa/p31175_canary removed (`canary-gone`); prod container untouched during the canary run.

## C3 — ROLLOUT (done)

### radxa-e54c
- parked old binary as /app/probe.p31169bak (untouched sha e41c079db37aad4c69c686d51d79031ea2f90f03ffe6ddede4a543e4671bad13).
- replaced /app/probe with the C1 arm64 build (staged at /home/radxa/p31175_rollout/probe, sha a687de63..., copied over /app/probe in container).
- `docker restart probe-radxa-v12013` (container id a1ab8390d0d1712757335d551f7ea5444bcefe1a97d8fdc007be26a96ba8c7b0).
- deployed verification (post-restart):
  - docker inspect StartedAt=2026-12-15T13:34:53.608856168Z status=running
  - `sha256sum /app/probe` = a687de631c66f3e3430f98a8a06b07c43fced0f23d7d8d7cc4490e9c73ca414d (== C1 arm64)
  - `sha256sum /app/probe.p31169bak` = e41c079db37aad4c69c686d51d79031ea2f90f03ffe6ddede4a543e4671bad13
  - `/app/probe version` = PROBE v1.20.13

### balrog-win (windows/amd64, relayed via fwd-srv-073dd2f8)
- staged C1 windows build into the probe-dl served dir on radxa: `docker run --rm -i -v /home/radxa/probe-data/builds:/b nginx:alpine ... base64 -d > /b/p31175/probe_balrog-win.exe`; radxa local curl `http://127.0.0.1:8099/p31175/probe_balrog-win.exe` = http 200 size 17398272; downloaded sha b313cc17... matched C1.
- on Windows (C:\Users\petrich\Downloads), via PowerShell script p31175_swap.ps1:
  - parked old exe: probe_balrog-win.exe.p31169bak sha 92dd29c272c84c23ab2740f5bacadcd760e60192aa86a1065827b8e4da6628e9 (log line 14:36:51+01:00)
  - downloaded new exe 14:37:10+01:00 sha b313cc17... size 17398272
  - stopped old process pid 3792 (probe_balrog-win.exe.next, the canary-named previous process).
  - replaced probe_balrog-win.exe; certutil -hashfile = b313cc17c570d0088ec3e4fcea07b2720ccec27c7cb9f57827d5256e1990ece1 (== C1 windows)
  - relaunched with its existing config: pid 976 `probe_balrog-win.exe connect --config C:\Users\petrich\Downloads\probe_balrog-win-config.json` (no canary args; canonical name). Log ends `done` at 14:37:26+01:00.
  - agent reconnected: radxa log `[server] agent connected: balrog-win (windows/amd64, mode=outbound, protocol=2)` then `agent balrog-win forwarded upstream via fwd-srv-073dd2f8 (policy enforced, mirrored; serving locally too)` at 13:37:24Z; OVH agent record active, via fwd-srv-073dd2f8, connection_started_at 2026-12-15T13:37:24Z.
- staging path removed from probe-dl after use (/b/p31175) and /home/radxa/p31175_rollout removed.

Deployment note (transport detail, not a code change): after the radxa restart at 13:34:53Z, balrog-win connected 1 second before the radxa uplink wired (`[peers] uplink wired ... 0 carried client(s) re-forwarded` at 13:34:54), so it remained local-only and OVH reported it inactive/no route. It was not dispatchable upstream, so the swap was driven through radxa's own local API (127.0.0.1:7701 over SSH tunnel, exec agent id `balrog-win`); after relaunch it registered forwarded upstream. This is the same DecideForward race recorded in P31-155 (rule 1 fired 1s before uplink wired).

## C4 — LIVE CHECK (done)

- radxa-e54c version: OVH GET /api/v1/agents/radxa-e54c → 200, version 1.20.13, status active, connection_started_at 2026-12-15T13:34:55Z, last_seen_age 0s. Radxa /api/v1/health → status ok, server_version v1.20.13, active_agents 1, total_agents 2, stale_agents 1.
- balrog-win exec: OVH POST /api/v1/agents/relay%2Ffwd-srv-073dd2f8%2Fbalrog-win/exec `{"command":"hostname"}` → 200, exit_code 0, stdout `BALROG\r\n` (52 ms). Exec path proven through the relayed upstream route.
- balrog-win capture: OVH POST same agent id `/capture` `{"format":"png"}` → HTTP 200, JSON envelope ok, format png, source screen_region, target screen, width 1920 height 1080, size_bytes 495070, data base64 decodes to 495070 bytes with PNG magic `\x89PNG\r\n\x1a\n` (saved /opt/data/tmp/probe123/P31/p31175/c4_balrog.png; envelope c4_balrog_capture.png).
- radxa capture: OVH POST /api/v1/agents/radxa-e54c/capture `{"format":"png"}` → HTTP 501 `PRIMITIVE_UNSUPPORTED`: "no display to capture; no X11 display is available and this build's capture backend is X11 only" (detail reason NO_BACKEND). Still typed 501 as before.
- gorproxmox untouched: OVH GET /api/v1/agents/gorproxmox → version 1.20.11, status active, connected_at 2026-12-04T12:19:54Z, connection_started_at 2026-12-14T20:30:16Z, reconnects 68. No restart, no binary change, not targeted in this unit.
- OVH /api/v1/health → 200, server_version v1.20.13, status ok.

## C5 — ROLLBACK PATHS (named, NOT run)

radxa-e54c (rollback to parked e41c079d build):
```
ssh radxa@100.71.4.28
docker exec probe-radxa-v12013 sha256sum /app/probe.p31169bak   # expect e41c079db37aad4c69c686d51d79031ea2f90f03ffe6ddede4a543e4671bad13
docker exec probe-radxa-v12013 cp -p /app/probe.p31169bak /app/probe.rollback
docker exec probe-radxa-v12013 mv /app/probe.rollback /app/probe
docker restart probe-radxa-v12013
docker exec probe-radxa-v12013 sha256sum /app/probe            # expect e41c079db37aad4c69c686d51d79031ea2f90f03ffe6ddede4a543e4671bad13
docker exec probe-radxa-v12013 /app/probe version              # expect PROBE v1.20.13
```
Note: mv-over-running-exe then restart; the running inode is replaced only after docker restart.

balrog-win (rollback to parked 92dd29c2 exe, relaunch with original config):
```
# stop both canonical/canary-named probe processes, restore parked exe over the canonical name, relaunch
powershell -NoProfile -Command "Get-Process | Where-Object { $_.Name -like 'probe_balrog-win*' } | Stop-Process -Force"
powershell -NoProfile -Command "Copy-Item -Force C:\Users\petrich\Downloads\probe_balrog-win.exe.p31169bak C:\Users\petrich\Downloads\probe_balrog-win.exe"
powershell -NoProfile -Command "Start-Process -FilePath C:\Users\petrich\Downloads\probe_balrog-win.exe -ArgumentList 'connect','--config','C:\Users\petrich\Downloads\probe_balrog-win-config.json' -WindowStyle Hidden"
powershell -NoProfile -Command "certutil -hashfile C:\Users\petrich\Downloads\probe_balrog-win.exe SHA256"   # expect 92dd29c272c84c23ab2740f5bacadcd760e60192aa86a1065827b8e4da6628e9
```
If the upstream relay route is down at rollback time (e.g. balrog local-only after a radxa restart), run the same PowerShell through the radxa local API: POST http://100.71.4.28:7701/api/v1/login (admin) then POST /api/v1/agents/balrog-win/exec, or SSH to radxa and use 127.0.0.1:7701. Expect 92dd29c2… deployed, version 1.20.13, agent active/forwarded via fwd-srv-073dd2f8.

Alternate hidden rollback artefact (old binaries retained outside the parked names): /opt/data/tmp/probe123/P31/p31174_main_arm64 (sha e41c079d…) and p31174_main_win.exe (sha 92dd29c2…), the pre-merge 7eb4cb6 builds. No source/config/commit change was made, so there is nothing else to revert.
