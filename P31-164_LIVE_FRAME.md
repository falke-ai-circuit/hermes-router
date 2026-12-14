# P31-164 — v1.20.13 rollout + LIVE relayed stream frame

```
unit: P31-164
owner: operative
hosts: ovh add4045f5ced1 StartedAt 2026-12-14T20:30:13.650129455Z image v1.20.13 | radxa a1ab8390d0d1 StartedAt 2026-12-14T20:30:54.213341629Z image v1.20.13
suite: C1 PASS | C2 PASS | C3 PASS | C4 PASS | C5 PASS (frame path clean; 2 msg_ rows/lifecycle from the direct path, see open) | C6 PASS | C7 PASS
reviewed_by: reviewer
verdict: NEEDS-REVIEW
verdict_sha_of_head: dac5cb1a39ee9d22fc5f9c11a9a119d859a0a5f5
open: relayed stream_data no longer writes msg_<millis> (15 relayed frames -> 0 new rows), but 2 rows per stream lifecycle still appear from radxa's LOCAL control results forwarded upstream (proven by a controlled direct-path run)
```

Image under test: `ghcr.io/falke-ai-circuit/probe:v1.20.13`
- index `sha256:1eec244e653582ecc6e5aeb2d0822bd10a739ebc0438b1a05a950a4afb0e1af2`
- amd64 `sha256:600f2ea61b8f291ab6d14aaed9ef8a8347117465d137496cd56eb2ec19a0024d`
- arm64 `sha256:3d2d8ab8fdf92de2d02db3a06fb75613a504705bdce57a9d6b3ba30bf72afdec`
- labels on both hosts: `version=1.20.13`, `revision=dac5cb1`; `/app/probe version` = `PROBE v1.20.13` on both.

## Host changes (recorded)

OVH CT100 (10.10.10.100, docker inside CT100):
- pre-change `operator-op01-probe-1-v12012` `ad54b9dae9eb1e398112e8a05be5df4c9959bc8c9e7aff3a4f718ffba460063c` (StartedAt 19:46:09.001558517Z, image index `c678d520`) renamed to `operator-op01-probe-1-v12012-pre164` and stopped (FinishedAt 2026-12-14T20:30:10.957506472Z). Kept, not removed.
- new `operator-op01-probe-1-v12013` `add4045f5ced174fc015e453293880d724489ef01f1839c7b429553ef9c2267e`, created from the old container's own inspect (argv/env/binds/ports/restart policy) with image pinned to the index digest.
- rollback (one line):
  `ssh root@139.99.209.235 "pct exec 100 -- sh -c 'docker rm -f operator-op01-probe-1-v12013; docker rename operator-op01-probe-1-v12012-pre164 operator-op01-probe-1-v12012; docker start operator-op01-probe-1-v12012'"`

radxa (radxa-e54c, aarch64):
- pre-change `probe-radxa-v12012` `20b954d2860cbb216ec3a9a2fd72a989a7fef15261f3ef2bb543e982d9793c6a` (StartedAt 19:41:49.401711376Z, image index `c678d520`) renamed to `probe-radxa-v12012-pre164` and stopped (FinishedAt 2026-12-14T20:30:37.041109417Z). Kept.
- new `probe-radxa-v12013` `a1ab8390d0d1712757335d551f7ea5444bcefe1a97d8fdc007be26a96ba8c7b0`.
- rollback (one line):
  `sshpass -p radxa ssh radxa@100.71.4.28 "docker rm -f probe-radxa-v12013; docker rename probe-radxa-v12012-pre164 probe-radxa-v12012; docker start probe-radxa-v12012"`

Recreate side effect (expected, already documented by P31-160): the radxa server identity name changes on recreate; the OVH topology now shows `radxa-e54c` with `host_id a1ab8390d0d1`, i.e. the new container. Peer identity `local_id srv-073dd2f8` / relay link `fwd-srv-073dd2f8` is unchanged.

Method note (recorded because it cost one failed start): on the OVH containerd image store the bare index digest works (`sha256:1eec244e...`), on radxa's classic store `docker run sha256:1eec244e...` fails with `No such image` — the reference must be `ghcr.io/falke-ai-circuit/probe@sha256:1eec244e...`. The radxa container was started with the repo@digest form; `Config.Image` records that reference.

## C1 DEPLOY PROOF — PASS

Commands (both hosts):
```
pct exec 100 -- docker inspect operator-op01-probe-1-v12013 --format 'Id={{.Id}} StartedAt={{.State.StartedAt}} Status={{.State.Status}} Config.Image={{.Config.Image}}'
docker inspect probe-radxa-v12013 --format 'Id={{.Id}} StartedAt={{.State.StartedAt}} Status={{.State.Status}} Config.Image={{.Config.Image}} Image={{.Image}}'
curl -s http://10.10.10.100:7701/health
curl -s http://127.0.0.1:7701/health     # on radxa
```
Measured:
- ovh `Id=add4045f5ced174fc015e453293880d724489ef01f1839c7b429553ef9c2267e StartedAt=2026-12-14T20:30:13.650129455Z Status=running Config.Image=sha256:1eec244e653582ecc6e5aeb2d0822bd10a739ebc0438b1a05a950a4afb0e1af2` — cut was 20:30:09Z, so StartedAt post-dates it by 4.6 s.
- radxa `Id=a1ab8390d0d1712757335d551f7ea5444bcefe1a97d8fdc007be26a96ba8c7b0 StartedAt=2026-12-14T20:30:54.213341629Z Config.Image=ghcr.io/falke-ai-circuit/probe@sha256:1eec244e...1af2 Image=sha256:f25bcb346bc066e7555b418cfc4fae7e40f60d240100ca5cd0821bc65925b50e` — cut 20:30:36Z, +18.2 s.
- ovh `/health` `{"active_agents":3,"server_version":"v1.20.13","stale_agents":0,"stale_threshold_seconds":90,"status":"ok","total_agents":3,"uptime_seconds":798}`
- radxa `/health` `{"active_agents":1,"server_version":"v1.20.13","stale_agents":0,"stale_threshold_seconds":90,"status":"ok","total_agents":1,"uptime_seconds":783}`
- `docker exec <ctr> /app/probe version` -> `PROBE v1.20.13` on both.
Rollback path present and untouched: `*-v12012-pre164` (this unit) plus `*-v12012-pre160` and `*-v12011-parked` still on both hosts, exited.

## C2 KEY SURVIVES THE RECREATE — PASS

Command: `docker exec <ctr> sha256sum /var/lib/probe/secret.key` before the cut and on the new container.
- radxa before `78b16f5c0525c7532c0d3872b1f30ac96f6ec95f9bfb4437efe96ed2b28d380b` / after `78b16f5c0525c7532c0d3872b1f30ac96f6ec95f9bfb4437efe96ed2b28d380b` — EQUAL.
- ovh before `aac03656fc6e3cd498735e6a50b78fa0beccbef46d2e98eb2718f7b125324816` / after `aac03656fc6e3cd498735e6a50b78fa0beccbef46d2e98eb2718f7b125324816` — EQUAL.
No unseal errors in either new container; radxa's uplink re-established and the relayed agent registered upstream without intervention.

## C3 RELAYED STREAM FRAMES — PASS (the cell P31-156 could not pass)

Command (from the OVH host, operator token, relayed id URL-encoded):
```
POST /api/v1/agents/relay%2Ffwd-srv-073dd2f8%2Fbalrog-win/stream-start  {"fps":1,"quality":70}
GET  /api/v1/agents/relay%2Ffwd-srv-073dd2f8%2Fbalrog-win/stream-frame   (6 polls, ~1.1 s apart)
```
Measured (`/root/p31164/c3_out.txt`):
```
STREAM_START status=200 t+0ms wall=308ms body={"ok":true,"data":{"stream_id":"stream-1797280822888281800"}}
FRAME n=1 t+1.45s status=200 wall=40ms  seq=21 dims=1920x1080 b64chars=329824 bytes=247368 magic=ffd8ff jpeg_dims=(1920, 1080) sha256=3ea0095217e87d49 frame_stream_id=stream-1797280802748477000
FRAME n=2 t+2.93s status=200 wall=382ms seq=2  dims=1920x1080 b64chars=329824 bytes=247368 magic=ffd8ff jpeg_dims=(1920, 1080) sha256=3ea0095217e87d49 frame_stream_id=stream-1797280822888281800
FRAME n=3 t+4.07s status=200 wall=29ms  seq=3  dims=1920x1080 b64chars=329824 bytes=247368 magic=ffd8ff jpeg_dims=(1920, 1080) sha256=3ea0095217e87d49 frame_stream_id=stream-1797280822888281800
FRAME n=4 t+5.21s status=200 wall=37ms  seq=4  dims=1920x1080 b64chars=330008 bytes=247504 magic=ffd8ff jpeg_dims=(1920, 1080) sha256=769b87020af1f873 frame_stream_id=stream-1797280822888281800
FRAME n=5 t+6.34s status=200 wall=28ms  seq=5  dims=1920x1080 b64chars=330008 bytes=247504 magic=ffd8ff jpeg_dims=(1920, 1080) sha256=769b87020af1f873 frame_stream_id=stream-1797280822888281800
FRAME n=6 t+7.85s status=200 wall=412ms seq=7  dims=1920x1080 b64chars=330008 bytes=247504 magic=ffd8ff jpeg_dims=(1920, 1080) sha256=769b87020af1f873 frame_stream_id=stream-1797280822888281800
```
Six successive 200s with a base64 JPEG payload, magic `ffd8ff`, SOF dimensions parsed as 1920x1080, 247368-247504 bytes per frame. Frame 1 at t+1.45 s still carries the previous stream's last frame (`stream-1797280802748477000`, seq 21) — `last_stream_frame` is a sticky last-value key; the new stream's frames land from t+2.93 s under `stream-1797280822888281800`. Before P31-162 this id returned `404 NO_FRAME` for the life of the stream; on v1.20.13 the relayed build serves frames.

## C4 DIRECT CONTROL UNCHANGED — PASS

On radxa, against the same agent over the direct path:
```
POST /api/v1/agents/balrog-win/stream-start {"fps":1,"quality":70}
GET  /api/v1/agents/balrog-win/stream-frame
POST /api/v1/agents/balrog-win/stream-stop  {"stream_id":...}
```
Measured (`/home/radxa/p31164/c4_out.txt`, two independent runs 20:41 and 20:45):
```
STREAM_START status=200 wall=43ms body={"ok":true,"data":{"stream_id":"stream-1797280862536708500"}}
FRAME n=1 t+1.19s status=200 seq=60 dims=1920x1080 b64chars=330704 bytes=248028 magic=ffd8ff jpeg_dims=(1920, 1080) sha256=ab67261c70e51d58 frame_stream_id=stream-1797280802748477000
FRAME n=2 t+2.34s status=200 seq=2 dims=1920x1080 b64chars=330076 bytes=247557 magic=ffd8ff jpeg_dims=(1920, 1080)
FRAME n=3 t+3.48s status=200 seq=3 ...
FRAME n=4 t+4.62s status=200 seq=4 ...
```
Direct path behaves exactly as on v1.20.12 (P31-156 control): 200 + JPEG at t+1.19 s.

## C5 NO msg_<millis> ROWS PER FRAME — PASS (with a residual, measured)

Instrument: host-side read of the live server's anonymous rw mappings via `/proc/<pid>/mem` (pid resolved with `pgrep -f '^/app/probe serve'` on the PVE host) counting distinct `msg_[0-9]{13}` key strings. No API exposes session memory (`Memories` appears only in `internal/server/session.go`; the v1 debug routes are agent-side), and no pprof is compiled in, so the process heap is the only live reader. Control that the scan reads live dynamic strings: the same scanner found the frame's own base64 JPEG prefix (`/9j/2wCE`) in the heap.

Sequence (`/root/p31164/c5_out.txt`), 15 relayed frames at fps 1:
```
N0_before_start                scanned=50294784 msg_rows=2 keys=[msg_1797280862688 20:41:02.688, msg_1797280867311 20:41:07.311]
start status=200 stream_id=stream-1797280928676397600
frames http200=15 of=15 seqs=[126..141]
N1_after_15_frames_before_stop scanned=50294784 msg_rows=2 keys=[the same two]
stop status=200 {"stopped":true,...}
N2_after_stop                  scanned=50294784 msg_rows=2 keys=[the same two]
```
15 relayed frames produced 0 new `msg_` rows; the pre-fix build wrote one per second (P31-162/P31-156 measurement), which would have been ~15 rows for this window.

The two rows that exist were not created by frames, and their origin was measured rather than assumed: a controlled direct-path run on radxa (4 frames + start/stop) added exactly two rows on the OVH relayed id, timed at start+0.15 s and at stop, with the neighbouring heap context strings `stream_begin_result` / `stream_end_result`:
```
ovh_before_direct_radxa msg_rows=2 keys=[msg_1797280862688, msg_1797280867311]
radxa direct: STREAM_START 200 stream-1797280971830418700 ... 4x FRAME 200 ... STREAM_STOP 200
ovh_after_direct_radxa  msg_rows=4 new=[msg_1797280971977, msg_1797280976574]
```
So the residual is 2 rows per direct-path stream lifecycle (radxa's local control results forwarded upstream and stored under the relayed id), 0 per frame.

## C6 STREAM-STOP CARRIES THE stream_id — PASS

Relayed id:
```
POST /api/v1/agents/relay%2Ffwd-srv-073dd2f8%2Fbalrog-win/stream-stop {"stream_id":"stream-1797280822888281800"}
{"ok":true,"data":{"stopped":true,"stream_id":"stream-1797280822888281800"}}   HTTP=200
```
Direct id on radxa: `{"ok":true,"data":{"stopped":true,"stream_id":"stream-1797280862536708500"}}` HTTP=200; the second controlled run also returned 200 for `stream-1797280971830418700`.

## C7 TOPOLOGY — PASS

OVH (`/root/p31164/ovh_topo_post.json`): 3 top-level node records + 1 nested relayed child = 4 rendered, 3 edges:
```
node server (server)                 edge server -> radxa-e54c            relay
node radxa-e54c (relay) aliases=[fwd-srv-073dd2f8], host_id=a1ab8390d0d1
node gorproxmox (agent)              edge server -> gorproxmox            direct
                                     edge radxa-e54c -> relay/fwd-srv-073dd2f8/balrog-win  relayed
child relay/fwd-srv-073dd2f8/balrog-win  relayed=true via radxa-e54c  forwarded=true
```
radxa renders it once, no alias-fold duplicate: `nodes 3 edges 2, ids {'server':1,'srv-5d0d34e2':1,'balrog-win':1}`; edges `server->srv-5d0d34e2 uplink`, `server->balrog-win direct`.
Reachability of the relayed id: encoded form `GET /api/v1/agents/relay%2Ffwd-srv-073dd2f8%2Fbalrog-win` -> 200 (`agent_id` echoed, `name balrog-win`, `version 1.20.11`, `os windows`); raw-slash form -> 404 `404 page not found` (unchanged v1 semantics).

## Notes / open

1. The relayed agent's *client* version stays 1.20.11 (balrog-win binary on the Windows box); only the servers moved to 1.20.13.
2. Two `msg_` rows per direct-path stream lifecycle are still written under the relayed id on v1.20.13 (C5). They are not frame-proportional, but they are memory rows the relayed dispatcher's default arm could keep avoiding — worth a follow-up unit, together with P31-162 R6's five relayed-switch asymmetries.
3. `last_stream_frame` is sticky: a poll immediately after `stream-start` can still return the *previous* stream's frame (C3 n=1, C4 n=1). Any future cell that asserts a fresh frame should key on `frame_stream_id` or wait for seq reset.
4. Frame content is near-static (identical sha256 across seconds on a mostly idle Windows desktop), so frame *delivery*, not frame *difference*, is what this suite proves.
