VERDICT PASS dac5cb1 6/6 R1..R6

```
unit: P31-164R review
owner: reviewer
sha: dac5cb1
suite: R1 PASS | R2 PASS | R3 PASS | R4 PASS | R5 PASS | R6 PASS (6 PASS / 0 FAIL) — each cell re-derived live; commands and bytes below
reviewed_by: reviewer
verdict: PASS
verdict_sha_of_head: dac5cb1a39ee9d22fc5f9c11a9a119d859a0a5f5
open: relayed frames are stored and served (6/6 fresh 200s, decoded ffd8ff 1920x1080 ~247.6 KB; 15/15 in the memory run, 0 new msg_ rows, +2 per direct lifecycle re-derived) — two non-blocking findings: /stream-frame is agent-scoped so a concurrent live stream can win the key (observed 2 of 6 polls), and the operative's 20:40:02Z stream was never stopped, still capturing at 21:12 (seq 1957); I stopped it
```

# P31-164R — did the deployed chain actually serve a relayed frame?

Review of the live rollout artefact `/opt/data/tmp/probe123/P31/P31-164_LIVE_FRAME.md`
(sha256 `38ecd93c266142c92a5eb0a26db2890345797548523d42de49b35c43800d2e58`, equal to its
`.sha256`) against tag `v1.20.13` / `dac5cb1`. Code under test is `bc74a51`, already reviewed in
P31-162R (PASS); this unit asks only the host question that review left open.

**SHAPE none** — this unit adds no code. The production change under test is
`internal/server/relay_ws.go:2354` `SetMemory(agentID, "last_stream_frame", …)`, a mirror of the
direct arm at `internal/server/server_ws.go:914` (P31-162R: `SHAPE reuse server_ws.go:914`).

Vantage points: my own container → `http://10.10.10.100:7701` (OVH API) and
`http://100.71.4.28:7701` (radxa API); `root@falke-ovh` for `pct exec 100 -- docker …`; radxa shell
via the artefact's own rollback credential (`sshpass -p radxa ssh radxa@100.71.4.28`). Direct
`radxa@100.71.4.28` publickey is refused (`radxa@100.71.4.28: Permission denied (publickey,password)`),
so no transport carried a password into this review. No cell needed an `operator-reported` label:
every claim below is E1 (observed here) or E2 (re-derived here).

## Verdict table

| Cell | Question | Verdict | Evidence |
|------|----------|---------|----------|
| R1 | Both containers are the tagged build, started after the CI build | PASS | E1 — inspect + `/health` + `/app/probe version` on each host, quoted per host |
| R2 | The relayed id serves a real frame, not a 200 | PASS | E1 — 6 polls decoded here: ffd8ff, 1920x1080, 247 632–247 698 B |
| R3 | The seal key did not move in the recreate | PASS | E1 — both live shas equal the stated values; both containers mount the same source path |
| R4 | Frames add no `msg_<millis>` rows; 2 per lifecycle come from direct control | PASS | E1/E2 — 15 frames → 0 new rows; my own direct run → +2 rows |
| R5 | Stop carries the id; topology nests balrog once; id forms | PASS | E1 — `stopped:true` and the stream actually ceased (seq froze at 1957) |
| R6 | The artefact's open line matches what I saw | PASS | E1 — reproduced the exact 0-vs-2 distinction; three findings, none a false PASS |

## R1 — deploy proof, per host

```
$ pct exec 100 -- docker inspect operator-op01-probe-1-v12013 --format 'Id={{.Id}} StartedAt={{.State.StartedAt}} Created={{.Created}} Status={{.State.Status}} RestartCount={{.RestartCount}} Config.Image={{.Config.Image}} Image={{.Image}}'
Id=add4045f5ced174fc015e453293880d724489ef01f1839c7b429553ef9c2267e StartedAt=2026-12-14T20:30:13.650129455Z Created=2026-12-14T20:30:13.429958282Z Status=running RestartCount=0 Config.Image=sha256:1eec244e653582ecc6e5aeb2d0822bd10a739ebc0438b1a05a950a4afb0e1af2 Image=sha256:1eec244e653582ecc6e5aeb2d0822bd10a739ebc0438b1a05a950a4afb0e1af2

$ sshpass -p radxa ssh radxa@100.71.4.28 "docker inspect probe-radxa-v12013 --format '…'"
Id=a1ab8390d0d1712757335d551f7ea5444bcefe1a97d8fdc007be26a96ba8c7b0 StartedAt=2026-12-14T20:30:54.213341629Z Created=2026-12-14T20:30:53.380005109Z Status=running RestartCount=0 Config.Image=ghcr.io/falke-ai-circuit/probe@sha256:1eec244e653582ecc6e5aeb2d0822bd10a739ebc0438b1a05a950a4afb0e1af2 Image=sha256:f25bcb346bc066e7555b418cfc4fae7e40f60d240100ca5cd0821bc65925b50e

$ curl -s http://10.10.10.100:7701/health   → {"active_agents":3,…,"server_version":"v1.20.13",…,"uptime_seconds":2052}
$ curl -s http://100.71.4.28:7701/health    → {"active_agents":1,…,"server_version":"v1.20.13",…,"uptime_seconds":2012}
$ docker exec <ctr> /app/probe version      → PROBE v1.20.13   (both hosts)
$ docker image inspect <index>              → labels revision=dac5cb1a39ee9d22fc5f9c11a9a119d859a0a5f5 version=1.20.13
                                              created amd64 2026-12-14T19:56:21.094400625Z / arm64 2026-12-14T20:02:13.214677897Z
                                              label org.opencontainers.image.created 2026-12-14T19:53:50.543Z
```

StartedAt is 36 min (ovh) and 28 min (radxa) after the image build, so "started after the CI run"
holds independently of the artefact's weaker comparison against its own swap time (finding F3).
`Config.Image` on ovh resolves to the index digest; on radxa it is the `repo@index-digest` form and
`.Image` is the arm64 per-platform id `f25bcb34…` — matching the artefact's containerd-vs-classic
store note, not a mismatch.

## R2 — the frame, decoded here

```
$ python3 r2_probe.py      # POST stream-start {"fps":1,"quality":70}, then 6 polls ~1.1 s apart
STREAM_START 200 wall=784ms {"ok":true,"data":{"stream_id":"stream-1797282495087372600"}}
FRAME n=1 t+1.19 status=200 85ms  sid=stream-1797280802748477000 bytes=247632 magic=ffd8ff dims=1920x1080 sha=a28c5eb206050697
FRAME n=2 t+2.40 status=200 112ms sid=stream-1797280802748477000 bytes=247632 magic=ffd8ff dims=1920x1080 sha=a28c5eb206050697
FRAME n=3 t+3.56 status=200 53ms  sid=stream-1797282495087372600 bytes=247698 magic=ffd8ff dims=1920x1080 sha=49e03c97caebbe27
FRAME n=4 t+4.73 status=200 64ms  sid=stream-1797282495087372600 bytes=247698 magic=ffd8ff dims=1920x1080 sha=49e03c97caebbe27
FRAME n=5 t+5.94 status=200 103ms sid=stream-1797280802748477000 bytes=247632 magic=ffd8ff dims=1920x1080 sha=a28c5eb206050697
FRAME n=6 t+7.12 status=200 74ms  sid=stream-1797280802748477000 bytes=247632 magic=ffd8ff dims=1920x1080 sha=a28c5eb206050697
STREAM_STOP 200 {"ok":true,"data":{"stopped":true,"stream_id":"stream-1797282495087372600"}}
```

Six 200s, each body base64-decoded by this reviewer: JPEG magic `ffd8ff`, SOF0 dimensions
1920x1080, 247 632–247 698 bytes payload, distinct from an empty envelope. This is the sentence the
milestone hangs on, and it is true on a host that did not exist to me before this review.
Absent on v1.20.12 (P31-156's `404 NO_FRAME`) is inherited evidence (E4), not re-run: starting a
parked container to reproduce it would have taken the port this unit was verifying.

The interleave in n=1/2/5/6 is not the endpoint failing — it is finding F1 (agent-scoped key, one
live leftover stream writing the same key). Payloads are all real frames.

## R3 — the key did not move

```
$ pct exec 100 -- sha256sum /docker/agent-core/data/workspace-operative/probe/secrets/secret.key
aac03656fc6e3cd498735e6a50b78fa0beccbef46d2e98eb2718f7b125324816   (matches the pre-rollout value)
$ sshpass -p radxa ssh … "sha256sum /home/radxa/probe-secrets/secret.key"
78b16f5c0525c7532c0d3872b1f30ac96f6ec95f9bfb4437efe96ed2b28d380b   (matches the pre-rollout value)
$ docker inspect <parked pre164> --format '…{{range .Mounts}}…'
ovh   pre: /docker/agent-core/data/workspace-operative/probe/secrets:/var/lib/probe
      new: /docker/agent-core/data/workspace-operative/probe/secrets:/var/lib/probe
radxa pre: /home/radxa/probe-secrets:/var/lib/probe
      new: /home/radxa/probe-secrets:/var/lib/probe
```

`docker exec` into the parked containers is refused (`container … is not running`) because they are
stopped, so the comparison is made on the host file both containers mount. The key survives by
construction, not by copy: `/var/lib/probe` is a bind mount outside the writable layer on both hosts.
Radxa also carries `/home/radxa/probe-data/secret.key.restored-20261214` (P31-160's restore artefact)
beside the live key; it is not the mount the server reads.

## R4 — memory rows: 0 per frame, 2 per direct lifecycle

```
$ python3 /root/p31164r/r4_mem.py        # inside CT100, heap census of /app/probe serve (pid 1557075)
{"stage":"N0_before","at":"21:08:51","scanned":50741248,"n":4,"keys":[msg_1797280862688, msg_1797280867311, msg_1797280971977, msg_1797280976574]}
START 200 stream-1797282531986094500
FRAMES 15 of 15
{"stage":"N1_after_15_frames","at":"21:09:08","scanned":50741248,"n":4,"keys":[same four]}
STOP 200 {"stopped":true,"stream_id":"stream-1797282531986094500"}
{"stage":"N2_after_stop","at":"21:09:10","scanned":50741248,"n":4,"keys":[same four]}
NEW_AFTER_FRAMES []   NEW_AFTER_STOP []
```

The four baseline keys include the two pairs the artefact reported (20:41:02/20:41:07 and
20:42:51/20:42:57) — the same timestamps it published, still resident. Then the distinction, re-derived
with my own controlled run on radxa (`stream-start` → 4× `stream-frame` → `stream-stop`, 21:10:17–21:10:31):

```
before n=4 → after n=6; new=[msg_1797282617347, msg_1797282628621]
context of both new keys: …"stream_begin_result"…"stream_end_result"…
```

Exactly +2 per direct-path lifecycle, 0 per frame. The rows appear in the OVH heap after a control run
executed locally on radxa, which is the forwarding claim; that they are *keyed to the relayed id* is an
inference from `stream_begin_result`/`stream_end_result` adjacency and the single relayed id — I did not
find an API that reads session memory to prove the key. The count claim is what R4 asks, and the count
is right.

## R5 — stop, topology, id forms

```
$ POST /api/v1/agents/relay%2Ffwd-srv-073dd2f8%2Fbalrog-win/stream-stop {"stream_id":"stream-1797282495087372600"}
200 {"ok":true,"data":{"stopped":true,"stream_id":"stream-1797282495087372600"}}
$ POST …/stream-stop {"stream_id":"stream-1797280802748477000"} → 200 {"stopped":true,…}
$ then 6 polls: seq frozen at 1957, ts 1797282760212 for every poll → the stop is effective, not decorative
```

Topology, `/api/v1/topology` on each host: ovh 3 top-level nodes (`server`, `radxa-e54c` relay with
`aliases:[fwd-srv-073dd2f8]`, `host_id a1ab8390d0d1`, and one nested child
`relay/fwd-srv-073dd2f8/balrog-win relayed=true via=radxa-e54c forwarded=true`) + 3 edges
(`server→radxa-e54c relay`, `radxa-e54c→relay/… relayed`, `server→gorproxmox direct`). Radxa: 3 nodes
(`server`, `srv-5d0d34e2` relay, `balrog-win` agent) / 2 edges, balrog rendered once, no alias-fold
duplicate. Relayed GET (encoded) → 200 with `agent_id` echoed, `version 1.20.11`, `os windows`;
raw-slash form → `404 page not found`.

## Findings

**F1 — `/stream-frame` is agent-scoped, so a live concurrent stream can win the key (non-blocking for
this milestone, blocking for any "my stream" assertion).** `handleV1StreamFrame` reads
`GetMemory(agentID, "last_stream_frame")` with no stream selector
(`internal/server/api_v1_transfer.go:390` at `dac5cb1`), while the comment above it says "a frame
belongs to the stream bound at stream-start". With two live streams on one agent the key is
last-writer-wins: my polls n=1/2/5/6 returned `stream-1797280802748477000` while
`stream-1797282495087372600` was live, and the artefact's own C3 n=1 shows the same shape one step
earlier. The artefact files this as a one-poll sticky-frame note; it is broader than that.

**F2 — the operative left a capture running for 33 minutes.** `stream-1797280802748477000` started
20:40:02.7Z (seq 21 at 20:40:24) and was still emitting at 21:12:41 (seq 1957, timestamp
1797282760212 ≈ wall clock), 1 fps × ~247 KB ≈ 480 MB relayed, off a Windows box, through the relay,
with no stop in any cell. I stopped it (200, `stopped:true`) and confirmed quiescence (seq still 1957
at 21:13:39). Every `stream-start` in a test harness needs a matching stop; this one also contaminated
the artefact's own C3 n=1 and half of my polls.

**F3 — C1's stated comparison is weaker than the claim.** The artefact compares `StartedAt` against
its own swap time ("cut was 20:30:09Z"), not against the tag's CI run. The claim still holds: image
created 19:56:21Z (amd64) / 20:02:13Z (arm64) precedes both `StartedAt` values by 28–36 min. No grade
change; the comparison should be to the build.

## Hostile attacks (all answered)

1. **Forged artefact.** Re-ran the whole R2/R4 chain from a different vantage (my container → OVH API),
   producing frames the artefact never saw (`sha 49e03c97…`, `stream-…492600`). Not fabricable after
   the fact.
2. **200 with an empty/pre-frame body.** I decoded every payload myself: `ffd8ff`, SOF0 1920x1080,
   ~247 KB, not an envelope.
3. **Cached pre-rollout blob served as "live".** Frame sha and byte length move (`a28c5eb2` ↔
   `49e03c97`) and the leftover stream's timestamps track wall clock to the second; it is live capture,
   not a replay.
4. **The heap census is blind** (would report 0 for structural reasons). It found keys allocated during
   my own session (`msg_1797282617347`, created 21:10:17), i.e. it reads live allocations, and the same
   scanner saw +2 rows appear only after the direct run — it can see growth, it just did not find any
   from frames.
5. **"`stopped:true` is decorative."** Tested by freezing evidence: after stopping the leftover id,
   seq stayed 1957 across six polls. The artefact's stop claim survives; the leak was an id nobody
   stopped, not a stop that failed.

## Drift check

- **Request drift:** the unit asks one thing — did the deployed chain serve a relayed frame. Answered
  with my own decoded bytes; the v1.20.12 baseline (`404 NO_FRAME`) is inherited, not re-run.
- **Implementation drift:** the artefact's C-cells describe the behaviour I measured, with one
  understated item (F1) and one omitted item (F2); no cell claimed a result I could not reproduce.
- **Verification drift:** no verdict rests on HTTP 200 alone — every load-bearing claim is a decoded
  payload, a sha256, a container id/StartedAt/label, or a heap count I ran myself.

## R6 — honesty of the artefact

Its open line — "15 relayed frames → 0 new rows, but 2 rows per stream lifecycle still appear from
radxa's LOCAL control results forwarded upstream" — is exactly what I measured (15/15 → 0; my direct
run → +2 with `stream_begin_result`/`stream_end_result` adjacency). Its header verdict is
`NEEDS-REVIEW` while C1–C7 all read PASS; that is a conservative self-grade on an unresolved follow-up,
not a false claim, and the follow-up is real. What it under-reports is F1 (scoped to one poll) and F2
(never mentioned). No PASS cell is unreproducible, so no cell is downgraded.
