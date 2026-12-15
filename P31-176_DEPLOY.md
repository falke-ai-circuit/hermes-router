unit: P31-176
owner: coder
sha: 61004ddc34c119e6264f529529e7b6bbef30e88e (main; no new commit)
suite: arm64 sha256 d3468dc3aac5def6fde4fa95a6f285d0eb9bc630cb3750c3f7947623e6932790 ; windows sha256 8554506b8ae341326983d7a8ca9280b6eecb13421f0811dbc90bc3fc851083be ; both report PROBE v1.20.13
reviewed_by: reviewer
verdict: NEEDS-REVIEW
verdict_sha_of_head: 61004ddc34c119e6264f529529e7b6bbef30e88e
open: deploy record pending review; balrog swap exec returned 503 ROUTE_GONE as the script stopped the agent process (script survived, swap+relaunch verified); connect-before-uplink race did not recur

# P31-176 — Deploy main head 61004dd to radxa-e54c and balrog-win

No probe source, config or registry change. No new commit in the probe repo; HEAD and origin/main remain 61004ddc34c119e6264f529529e7b6bbef30e88e (clean detached worktree /opt/data/tmp/probe123/wt/p31-176main at that sha). Deployment is a binary swap plus container restart on radxa and an exe swap plus relaunch on balrog-win.

## C1 — REBUILD FROM MAIN (done)

Env: GOROOT=/opt/data/sdk/go1.23.12, GOTOOLCHAIN=local, GOFLAGS=-mod=vendor, go version go1.23.12 linux/amd64.
Recipe: `go build -trimpath -ldflags '-X github.com/falke-ai-circuit/probe/internal/version.Semver=1.20.13' ./cmd/probe/`
(linux/arm64 CGO_ENABLED=0 ; windows/amd64 CGO_ENABLED=0). Version not bumped.

C1 build outputs (/opt/data/tmp/probe123/P31/p31176/):
- probe_main_arm64 — sha256 d3468dc3aac5def6fde4fa95a6f285d0eb9bc630cb3750c3f7947623e6932790, size 16265099
- probe_main_win.exe — sha256 8554506b8ae341326983d7a8ca9280b6eecb13421f0811dbc90bc3fc851083be, size 17404416
- strings contains 1.20.13 on both.

Pre-deploy production binaries (now parked, see C5):
- radxa /app/probe — sha256 a687de631c66f3e3430f98a8a06b07c43fced0f23d7d8d7cc4490e9c73ca414d (P31-175 build of e70cacb)
- balrog-win probe_balrog-win.exe — sha256 b313cc17c570d0088ec3e4fcea07b2720ccec27c7cb9f57827d5256e1990ece1 (P31-175 build of e70cacb)

## C2 — CANARY FIRST on radxa (done, removed)

Canary ran from /home/radxa/p31176_canary with the C1 arm64 build (sha256 d3468dc3aac5def6fde4fa95a6f285d0eb9bc630cb3750c3f7947623e6932790), alt port 127.0.0.1:17702, own data dir /home/radxa/p31176_canary/runtime, e2e=false, while production container probe-radxa-v12013 stayed untouched on 0.0.0.0:7701.
- argv: `probe serve --addr 127.0.0.1:17702 --token *** --admin-password canarypw --require-api-auth --token-ttl 0 --allow-disabled-token-ttl --e2e=false --registry /home/radxa/p31176_canary/runtime/registry.json --operator-db .../operators.json --enrollment-db .../enrollment.json --builder-db .../builds.json --builder-output-dir .../builds --profiles-db .../profiles.json --ca-dir .../ca --audit-log .../logs/audit.jsonl --flows-path .../runtime/flows.json`
- process evidence: actual probe pid 258602, user radxa, `ps -o lstart` Tue Dec 15 14:42:25 2026, `/home/radxa/p31176_canary/probe version` = PROBE v1.20.13.
- log: `Created default admin operator (id=op-dbcbeea036c9d698, name=admin)`, `Configured 1 reverse proxy route(s)`, `[ui] embedded frontend registered at /`, `[server] starting on 127.0.0.1:17702`.
- health: HTTP 200 `{"ok":true,"data":{"active_agents":0,...,"server_version":"v1.20.13","status":"ok","uptime_seconds":96}}` (identity version v1.20.13).
- cleanup: killed pid 258602, port 17702 closed (ss), /home/radxa/p31176_canary removed (`No such file or directory`); prod container untouched during canary.

## C3 — ROLLOUT (done)

### radxa-e54c
- parked old binary as /app/probe.p31175bak (sha256 a687de631c66f3e3430f98a8a06b07c43fced0f23d7d8d7cc4490e9c73ca414d); pre-existing /app/probe.p31169bak untouched (e41c079db37aad4c69c686d51d79031ea2f90f03ffe6ddede4a543e4671bad13).
- replaced /app/probe with the C1 arm64 build (staged /home/radxa/p31176_rollout/probe sha d3468dc3..., docker cp to /app/probe.new then mv over /app/probe).
- `docker restart probe-radxa-v12013` (container id a1ab8390d0d1712757335d551f7ea5444bcefe1a97d8fdc007be26a96ba8c7b0).
- post-restart verification:
  - docker inspect StartedAt=2026-12-15T14:44:42.566884831Z status=running
  - `sha256sum /app/probe` = d3468dc3aac5def6fde4fa95a6f285d0eb9bc630cb3750c3f7947623e6932790 (== C1 arm64)
  - `sha256sum /app/probe.p31175bak` = a687de631c66f3e3430f98a8a06b07c43fced0f23d7d8d7cc4490e9c73ca414d
  - `/app/probe version` = PROBE v1.20.13
- uplink wired 14:44:43, balrog-win forwarded upstream 14:44:44 — the P31-155/P31-175 connect-before-uplink race did NOT recur this time.

### balrog-win (windows/amd64, via relayed route fwd-srv-073dd2f8)
- staged C1 windows build into probe-dl served dir: written through `docker run --rm -i -v /home/radxa/probe-data/builds:/b nginx:alpine` to /b/p31176/probe_balrog-win.exe; radxa local curl `http://127.0.0.1:8099/p31176/probe_balrog-win.exe` = http 200 size 17404416, sha256 8554506b8ae341326983d7a8ca9280b6eecb13421f0811dbc90bc3fc851083be (== C1 windows).
- on Windows, via PowerShell script p31176_swap.ps1 driven through the relayed exec route, log C:\Users\petrich\Downloads\p31176_swap.log:
  - 15:45:50+01:00 start exe hash B313CC17C570D0088EC3E4FCEA07B2720CCEC27C7CB9F57827D5256E1990ECE1
  - stopping pid 976; parked bak hash B313CC17... (probe_balrog-win.exe.p31175bak, 17398272 B)
  - downloaded hash 8554506B8AE341326983D7A8CA9280B6EECB13421F0811DBC90BC3FC851083BE size 17404416
  - installed hash 8554506B...; started pid 13332 path C:\Users\petrich\Downloads\probe_balrog-win.exe; done 15:46:15+01:00
- live verification: Get-FileHash exe = 8554506B... (== C1 windows); bak = B313CC17...; process pid 13332 running from canonical path; launched with existing config `connect --config C:\Users\petrich\Downloads\probe_balrog-win-config.json`.
- transport note (not hidden): the exec call that launched the swap returned HTTP 503 ROUTE_GONE at 14:45:48Z because the script stopped the agent process (pid 976) at 14:45:50; the PowerShell script itself survived its parent probe process and completed the download/swap/relaunch. The new agent reconnected and forwarded upstream via fwd-srv-073dd2f8 at 14:46:14Z.
- staging path /home/radxa/probe-data/builds/p31176 and /home/radxa/p31176_rollout removed after use.

## C4 — LIVE CHECK (done)

- radxa-e54c: OVH GET /api/v1/agents/radxa-e54c → 200, version 1.20.13, status active, connection_started_at 2026-12-15T14:44:44Z; radxa local /api/v1/health → 200 status ok, server_version v1.20.13, active_agents 1, total_agents 2, stale_agents 1.
- balrog-win exec: OVH POST /api/v1/agents/relay%2Ffwd-srv-073dd2f8%2Fbalrog-win/exec {"command":"hostname"} → HTTP 200, exit_code 0, stdout `BALROG\r\n` (54 ms).
- balrog-win capture: OVH POST same agent id /capture {"format":"png"} → HTTP 200, envelope ok, format png, source screen_region, target screen, width 1920 height 1080, size_bytes 818220, base64 decodes to 818220 bytes PNG magic 89504e470d0a1a0a (sha256 e65da8b2ba66752d8a37ad55cdf21a34d137d28a87bf3f002e161f9fc8b4de3d; saved /opt/data/tmp/probe123/P31/p31176/c4_balrog.png).
- radxa capture: OVH POST /api/v1/agents/radxa-e54c/capture {"format":"png"} → HTTP 501 PRIMITIVE_UNSUPPORTED: "capture: context \"\" has no display to capture; no X11 display is available and this build's capture backend is X11 only" (detail reason NO_BACKEND). Typed 501 as before.
- gorproxmox untouched: OVH GET /api/v1/agents/gorproxmox → 200, version 1.20.11, status active, connected_at 2026-12-04T12:19:54Z, connection_started_at 2026-12-15T14:13:32Z (before this unit; no restart, no binary change, not targeted).
- OVH /api/v1/health → 200, server_version v1.20.13, status ok, active_agents 3.

## C5 — ROLLBACK PATHS (named, NOT run)

radxa-e54c (rollback to parked a687de63 build):
```
ssh radxa@100.71.4.28
docker exec probe-radxa-v12013 sha256sum /app/probe.p31175bak   # expect a687de631c66f3e3430f98a8a06b07c43fced0f23d7d8d7cc4490e9c73ca414d
docker exec probe-radxa-v12013 cp -p /app/probe.p31175bak /app/probe.rollback
docker exec probe-radxa-v12013 mv /app/probe.rollback /app/probe
docker restart probe-radxa-v12013
docker exec probe-radxa-v12013 sha256sum /app/probe            # expect a687de631c66f3e3430f98a8a06b07c43fced0f23d7d8d7cc4490e9c73ca414d
docker exec probe-radxa-v12013 /app/probe version              # expect PROBE v1.20.13
```
Note: mv-over-running-exe then restart; the running inode is replaced only after docker restart.

balrog-win (rollback to parked b313cc17 exe, relaunch with original config):
```
powershell -NoProfile -Command "Get-Process | Where-Object { $_.Name -like 'probe_balrog-win*' } | Stop-Process -Force"
powershell -NoProfile -Command "Copy-Item -Force C:\Users\petrich\Downloads\probe_balrog-win.exe.p31175bak C:\Users\petrich\Downloads\probe_balrog-win.exe"
powershell -NoProfile -Command "Start-Process -FilePath C:\Users\petrich\Downloads\probe_balrog-win.exe -ArgumentList 'connect','--config','C:\Users\petrich\Downloads\probe_balrog-win-config.json' -WindowStyle Hidden"
powershell -NoProfile -Command "certutil -hashfile C:\Users\petrich\Downloads\probe_balrog-win.exe SHA256"   # expect b313cc17c570d0088ec3e4fcea07b2720ccec27c7cb9f57827d5256e1990ece1
```
If the upstream relay route is down at rollback time (e.g. balrog local-only after a radxa restart), run the same PowerShell through the radxa local API: POST http://100.71.4.28:7701/api/v1/login (admin) then POST /api/v1/agents/balrog-win/exec, or SSH to radxa and use 127.0.0.1:7701. Expect b313cc17... deployed, version 1.20.13, agent active/forwarded via fwd-srv-073dd2f8.

Alternate rollback artefact (P31-175 builds retained outside the parked names): /opt/data/tmp/probe123/P31/p31175/probe_main_arm64 (a687de63...) and probe_main_win.exe (b313cc17...). No probe source/config/commit change was made, so there is nothing else to revert.
