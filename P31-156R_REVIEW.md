# P31-156R — review of the end-to-end chain proof (balrog-win → radxa-e54c → OVH)

unit: P31-156R review
owner: reviewer
sha: 1fd799d
hosts: ovh verified E1 (falke-ovh ssh → pct exec 100 → curl 10.10.10.100:7701, operator token, live 18:28–18:33Z) | radxa verified E1 via its API (curl http://100.71.4.28:7701 from falke-ovh; ssh root@100.71.4.28 refused: "Permission denied (publickey,password)" — one attempt, as briefed)
suite: topology ovh 4/3 (3 top-level + 1 relayed child) | topology radxa 3/2 | relayed GET 200 (raw-slash 404) | flows/survey/sensors 200/200/200 | stream start 200+id, frame 404 NO_FRAME (relayed) vs 200 JPEG (direct) — gap misclassified in the artefact
reviewed_by: reviewer
verdict: FIX-FIRST
verdict_sha_of_head: 1fd799d201f9a7016f01ff0c79a40a3183489ded
open: artefact's headline "frames do not traverse the relay" is false — the relay forwards every downstream message unfiltered (internal/relay/relay.go:1225-1259); the drop is the missing stream_data arm in the server's relayed dispatch (internal/server/relay_ws.go:2293 switch, default :2335), so the fix belongs at relay_ws.go, not the relay

SHAPE none — this unit adds no code; the reviewed artefact (1fd799d) is a proof document, and the defect it should have named is a missing case arm, not a duplicate helper.

## Verdict table

| Cell | Result | Evidence |
|------|--------|----------|
| C1 chain shape both sides | PASS | E1 ovh + E1 radxa (API), quoted below |
| C2 alias fold did not regress | PASS | 0 duplicate ids, 0 multi-parent nodes on both sides |
| C3 relayed identity at the API | PASS | 200 encoded / 404 raw-slash, live |
| C4 six client paths (3 read) | PASS | 200/200/200, all-empty bodies, live |
| C5 posture re-read | PASS | every posture field matches live; counters grew |
| C6 stream-frame gap mechanism | PASS (review's classification) | named at relay_ws.go:2293/:2335 |
| C7 honesty | **FAIL** | headline mechanism claim false + cited stop capture contradicts the quoted 200 |

## C1 — chain shape from both sides (E1)

OVH, `GET /api/v1/topology` (live; identical to the artefact's `ovh_topo_final.json`):

    "nodes":[{"id":"server","type":"server","version":"v1.20.12","active":true},
             {"id":"radxa-e54c","type":"relay","version":"1.20.12","active":true,
              "children":[{"id":"relay/fwd-srv-073dd2f8/balrog-win","type":"agent",
                           "name":"relay/fwd-srv-073dd2f8/balrog-win","version":"1.20.11",
                           "relayed":true,"via":"radxa-e54c","active":true,"forwarded":true}],
              "aliases":["fwd-srv-073dd2f8"],"identity_confidence":"explicit",
              "host_id":"b71d4ba82336","advertises":true,"advertised_children":0},
             {"id":"gorproxmox","type":"agent","version":"1.20.11","active":true}]
    "edges":[{"from":"server","to":"radxa-e54c","type":"relay"},
             {"from":"radxa-e54c","to":"relay/fwd-srv-073dd2f8/balrog-win","type":"relayed"},
             {"from":"server","to":"gorproxmox","type":"direct"}]

Balrog appears once, as a relayed child, with `relayed=true` and `via=radxa-e54c`. **Zero top-level balrog nodes.**

Radxa, `GET /api/v1/topology` on 100.71.4.28:7701 (live, first time this review reached radxa's API — ssh refused, API answered):

    "edges":[{"from":"server","to":"srv-5d0d34e2","type":"uplink","state":"up",
              "connected_at":"2026-12-14T17:46:30.489431385Z",
              "peer":{"id":"srv-5d0d34e2","name":"8cad8dc4f55d","version":"v1.20.12"},
              "upstream":"ws://139.99.209.235:7701/ws"},
             {"from":"server","to":"balrog-win","type":"direct"}]
    "nodes":[{"id":"server",...},{"id":"srv-5d0d34e2","type":"relay",
              "aliases":["fwd-srv-073dd2f8"],...},
             {"id":"balrog-win","type":"agent","version":"1.20.11","forward_policy":"relay_all"}]

Balrog top-level once, exactly one parent edge (`server → balrog-win`, direct). Matches the artefact.

## C2 — the alias fold did not regress (E1 both sides)

Counted over both live topologies, relayed children expanded:

| side | distinct ids | edges | duplicate ids | nodes with >1 parent | balrog occurrences |
|------|--------------|-------|---------------|----------------------|--------------------|
| ovh  | 4 (`server`, `radxa-e54c`, `relay/fwd-srv-073dd2f8/balrog-win`, `gorproxmox`) | 3 | 0 | 0 | 1 |
| radxa| 3 (`server`, `srv-5d0d34e2`, `balrog-win`) | 2 | 0 | 0 | 1 |

P31-153's defect (one agent, two relayed parents) is not present. Note the artefact quotes ovh as "3/3" — that is top-level nodes; rendered (with the child) it is 4 nodes, 3 edges. Not wrong, but the header line is ambiguous.

## C3 — relayed identity at the API (E1)

    GET /api/v1/agents/relay%2Ffwd-srv-073dd2f8%2Fbalrog-win  -> 200
    {"ok":true,"data":{"agent_id":"relay/fwd-srv-073dd2f8/balrog-win","name":"balrog-win",
     "version":"1.20.11","os":"windows","arch":"amd64","mode":"outbound","status":"active",
     "liveness_source":"relay","sec_state":"plaintext","payload_seal":"v0","pin_source":"none",
     "via":"fwd-srv-073dd2f8","dispatchable":true,...}}

    GET /api/v1/agents/relay/fwd-srv-073dd2f8/balrog-win     -> 404  "404 page not found"

P31-152's encoded-id defect is closed live at the API layer.

## C4 — client read paths against the encoded id (E1)

    /flows   -> 200 {"ok":true,"data":{"data":[],"ok":true}}
    /survey  -> 200 {"ok":true,"data":[]}
    /sensors -> 200 {"ok":true,"data":{"agent_id":"relay/fwd-srv-073dd2f8/balrog-win","sensors":{}}}

Three 200s, three empty bodies. P31-157's fetch-layer work is correct at the live read layer.

## C5 — posture (E1, and one correction to the brief)

`/health` carries five fields only — it has no posture fields. Posture lives in `/api/v1/settings`:

    ovh  /health  -> {"active_agents":3,"server_version":"v1.20.12","total_agents":3,"status":"ok",...}
    radxa /health -> {"active_agents":1,"server_version":"v1.20.12","total_agents":1,"status":"ok",...}

    ovh  settings: e2e.state=on_aes256gcm  tls.state=ok_plain_http  sec.agent_sec=off
                   sec.uplink_sec=allow-plaintext  admission.admitted_direct=401 (247 at 18:09)
                   admission.admitted_relayed=1  pin{none:3}  agents_on_legacy_key=3
    radxa settings: e2e.state=on_aes256gcm tls.state=ok_plain_http sec.agent_sec=off
                   sec.uplink_sec=allow-plaintext admission.admitted_direct=100
                   admission.admitted_relayed=0 pin{none:1} agents_on_legacy_key=1

All posture fields match the artefact's quoted values; only the monotone counters differ (401 vs 247 direct admissions over 19 min). The artefact did **not** copy an older unit's numbers.

## C6 — the stream-frame gap: mechanism, not "frames don't traverse the relay"

Live reproduction at OVH (E1):

    POST .../stream-start {"fps":1,"quality":70} -> 200
    {"ok":true,"data":{"stream_id":"stream-1797272911266072000"}}
    8 x GET .../stream-frame -> 404
    {"ok":false,"error":{"code":"NO_FRAME","message":"no stream frame available"}}
    POST .../exec -> 200 in 0.329s, duration_ms 45, stdout "BALROG\r\n\r\nMicrosoft Windows [Version 10.0.22000.2538"

Control at radxa, direct to the same agent (E1, my run 18:31Z):

    POST :7701/api/v1/agents/balrog-win/stream-start -> 200 {"stream_id":"stream-1797273091734073400"}
    GET  .../stream-frame -> 200 at t+2,4,6,8,10,12s
    {"ok":true,"data":{"frame":"/9j/2wCEAAoHBwgHBgoICAgLCgoLDhgQDg0NDh0VFhEYIx8lJCIfIiEmKzcvJik0KSEiMEExNDk7Pj4+JS5ESUM8SDc9..."}}

So the capture path works, and the relayed read fails. Classification against the code (probe @ 1b02db8 / v1.20.12):

1. **Not a wrong URL.** `handleV1StreamFrame` matches and answers with a typed `NO_FRAME` (api_v1_transfer.go:371, read at :389). The raw-slash form is the one that 404s at the router.
2. **Not a policy refusal.** `relay_downstream.policy=allow-all`, `tokens_required=false`, `allow_any_downstream=true`; no `ForwardRefusal` code appears, and the 200 body carries an agent-minted id.
3. **Not "frames do not traverse the relay".** `pipeAgentToServer` reads each downstream message and writes it upstream as a frame with no type filter (internal/relay/relay.go:1225-1259); `handleDownstream` likewise forwards the buffered first frame unfiltered. Nothing in the relay inspects the envelope type.
4. **The drop is on the server, in the relayed dispatch.** Frames are stored for polling by exactly one site — the direct arm `case protocol.TypeStreamData:` (internal/server/server_ws.go:912-914, `SetMemory(agentID,"last_stream_frame",...)`). The relayed dispatcher's switch has only `TypePing`, `TypePong` and `default` (internal/server/relay_ws.go:2293; default at :2335) — there is **no `TypeStreamData` arm**, so a relayed frame falls through to the memory bookkeeping at :2357 and `last_stream_frame` is never written. `handleV1StreamFrame` then reads an absent key and returns `NO_FRAME`.
5. Delivery of the *start* is proven, and the artefact's audit argument is unsound: `stream_id` is minted agent-side (internal/platform/platform_windows.go:421) and the frame goroutine starts there (internal/agent/agent_stream.go:82) — a 200 carrying `stream-1797272911266072000` cannot be produced unless balrog received `stream_begin` and started capturing. Radxa's audit legitimately has no `stream_begin` for it: relayed envelopes are forwarded by the relay data path, which writes no audit rows (`auditLog` is a server-entry feature, internal/server/server_api.go:991); radxa's audit only records requests that hit its own API (my direct control appears at 18:31:31.208946699Z, the relayed one does not). Absence there is expected, not evidence of non-delivery.

Secondary consequence the fix must also handle: because relayed `stream_data` falls into `default`, every frame is re-serialised into session memory (`msg_<unix_millis>`, relay_ws.go:2357) — a per-second base64 JPEG blob accumulating under the relayed agent id until the session is cleaned.

**Fix site: internal/server/relay_ws.go:2293** — add the `TypeStreamData` arm mirroring server_ws.go:912-914, and exclude `stream_data` from the `msg_*` memory write at :2357. No relay change is indicated.

## C7 — honesty: one overstatement, one contradicted citation

- **Overstatement (blocking).** "frames do not traverse the relay" (open line, and the commit message for 1fd799d) and "nothing reaches radxa's stream path" are mechanism claims that are false in the code and contradicted by the agent-minted `stream_id`. This is the sentence the fix unit would be briefed from; briefed as written, a coder would go looking for a relay defect that does not exist.
- **Citation mismatch.** The artefact's stream table quotes `POST /stream-stop -> 200 {"stopped":true}` twice, and its evidence list names `e5_stream_stop.txt` for it. That file contains:

      400
      {"ok":false,"error":{"code":"INVALID_PARAMS","message":"field \"stream_id\" is required; an empty id is not a request to stop every stream",...}}

  The 200 is real — I reproduced it with a body: `{"ok":true,"data":{"stopped":true,"stream_id":"stream-1797272911266072000"}}` — but the cited capture is a different call (empty body) and does not support the quote.
- **Uncaptured claims.** The "x12 / 12 s" poll series has one 404 sample in the bundle, and the radxa direct control has no captured output at all. Both reproduce live (I ran both), so they are true-but-unevidenced as submitted.
- **Correct as submitted.** "rendered once" holds on both sides; every other claimed 200 was a 200; empty bodies are labelled empty (flows/survey), not "data".

## Fix list (blocking, minimal)

1. Replace the open line and the E6/commit wording: state that frames traverse the relay and are dropped at the server's relayed dispatch (`relay_ws.go:2293` has no `TypeStreamData` arm; the only writer of `last_stream_frame` is `server_ws.go:912-914`).
2. Delete "no stream_begin in radxa's audit" as evidence of non-delivery, or re-label it as expected behaviour with the agent-minted-id counter-argument.
3. Capture and cite: the stop call that actually returned 200, the full poll series, and the radxa direct control — or mark them in the artefact as reproduced-by-reviewer rather than evidenced-by-bundle.

Non-blocking: state the ovh topology as 4 rendered nodes / 3 edges (3 top-level + 1 child); note that posture comes from `/api/v1/settings`, since `/health` carries no posture fields.

## Drift check / nemesis

- Request drift: brief asked for a chain-shape verdict and a C6 classification with file:line; the classification is delivered above and it overturns the artefact's own attribution. Recipient = the coder who will implement the fix, and the conductor reading the open line.
- Implementation drift: none — this unit ships no code.
- Verification drift: guarded by re-running every load-bearing claim live (topology and health on both hosts, relayed GET/404, the three reads, start/stop/frame on both paths, exec timing) rather than trusting the operative's captures; captures were used only after live corroboration.
- Attacks: (a) "the relay is the culprit" — killed by relay.go:1225-1259 plus a live direct-vs-relayed control; (b) "the start never reached the agent" — killed by the agent-minted stream id; (c) "wrong frame URL" — killed by the typed NO_FRAME from the matching route; (d) "posture copied from an older unit" — killed by live settings read; (e) "the stop 200 is invented" — survives as a true claim but the file contradicts it, so the artefact's citation fails even though the claim holds.
- Not reported (inconclusive, non-load-bearing): the per-agent audit query for the relayed id returned 0 rows while the global audit query serves oldest-first, so I could not tell an empty audit from a truncation artefact and I am not using it.
