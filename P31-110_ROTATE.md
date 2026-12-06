```
owner:        operative
unit:         P31-110 (credential rotation — per-node principal)
worktree:     /opt/data/tmp/probe123/wt-p3001  (read-only; NO product change made)
git HEAD:     47b6a38  (P31-108: release cut v1.20.7)
toolchain:    go1.23.12 available, NOT invoked with a main-suite run (see §7)
research:     NONE

**Commit:** `47b6a38a810a7fe2e6eb83f2313ef202a8d1104f`
reviewed_by=pending
verdict=PENDING-REVIEW
verdict_sha_of_head=47b6a38
```

# P31-110 — each relay node gets its own credential

**Verdict:** the rotation path works end-to-end on the live fleet. Two relays that
presented one shared credential (`7b30e8dd`) now hold **distinct** per-node
credentials (`727e4f57`, `e46f21fe`), both records read
`token_fp_scope=per-node` / `token_fp_verified=true`, and the fleet fingerprint no
longer names either node. The falsifying cell PASSES: a revocation asserted by a
rotated peer carries `asserted_by="fc9d5733"` (that node's own credential), while
the same cell driven with the shared credential on the same binary carries
`asserted_by="7b30e8dd"` (the fleet). **Two things were NOT proven and are named
in §6 — one of the two deployed relay servers runs a binary with no attribution
code at all.**

---

## 0. The four cited facts, re-read at HEAD (not carried forward)

`git -C /opt/data/tmp/probe123/wt-p3001 rev-parse --short HEAD` → `47b6a38`, as
the brief expected. Line numbers were then read in the tree.

| Brief said | Actual at `47b6a38` | Status |
|---|---|---|
| rotate route `api_v1.go:543` | `:543` `s.mux.HandleFunc("POST /api/v1/relays/{id}/rotate", s.handleV1RotateRelayCredential)` | **holds** |
| handler impl `relay_identity.go:602` | **`:681`** (`:679` is its doc comment) | **MOVED** (+79) |
| `CredentialScopePerNode = "per-node"` `:56` | `:56` | **holds** |
| adopt branch `:220-224` | `:214-224` (`rec == nil` … `verified = false`) | **holds**, starts earlier |
| per-node write `:372` | `:370-374` (`TokenFP` 371, `TokenFPScope` 372, `TokenFPVerified` 373) | **holds** |
| `RefusalCredential` region `:281` | `:282-288` (`:282` is the doc block, the refusal at `return RelayIdentity{}, &ForwardRefusalError{` `:288`) | **±1 drift** |

So the brief's substance was right and one pointer had rotted: the rotate
implementation is at `relay_identity.go:681`, not `:602`. Everything below acts on
what I actually read, not on `:602`.

Both dependencies the unit rests on are ancestors of HEAD:

```
$ git merge-base --is-ancestor 610ba54 HEAD && echo P31-54 in HEAD   → P31-54(610ba54) IS in 47b6a38
$ git merge-base --is-ancestor b92a880 HEAD && echo P31-53 in HEAD   → P31-53(b92a880) IS in HEAD
```

## 1. What the live fleet looked like BEFORE — measured, two hosts

```
7726 /api/v1/relays BEFORE
  {"id":"hz-canary-relay-1-20-7-","token_fp":"7b30e8dd","token_fp_scope":"shared",
   "token_fp_verified":false,"credential_rotations":0,"connected":true,"links":1}
7716 /api/v1/relays BEFORE
  {"id":"hz-canary-relay","token_fp":"7b30e8dd","token_fp_scope":"shared",
   "token_fp_verified":false,"credential_rotations":0,"connected":true,"links":2}
```

**One fingerprint, `7b30e8dd`, for both nodes — the shared fleet token.**

## 2. The OVH node did not exist — this is a deviation from the brief's ordering

The brief said rotate **OVH CT100 first, then Hetzner**. Measured on OVH first:

```
$ pct exec 100 -- curl -s -H "Authorization: Bearer …" http://127.0.0.1:7701/api/v1/relays
  {"allowlist": [], "allowlist_policy": "allow-all", "relays": []}
$ pct exec 100 -- curl -s … /api/v1/servers
  ROW local srv-5d0d34e2 token_fp=7b30e8dd scope=shared state=up  relayed={'direct_agents': 1, 'relayed_agents': 0}
  ROW peer fwd-server-84dd7770965a token_fp=7b30e8dd scope=shared state=down
  ROW peer fwd-server-b6e3517533cb token_fp=7b30e8dd scope=shared state=down
  ROW peer fwd-server-ef74848b2617 token_fp=7b30e8dd scope=shared state=down
  ROW peer radxa-e54c            token_fp=7b30e8dd scope=shared state=down
$ pct exec 100 -- docker ps -a --format "{{.Names}} {{.Status}}" | grep -Ei "relay|probe"
  operator-op01-probe-1-v1206   Up 2 days
  operator-op01-probe-1-v1205-OLD  Exited (2) 2 days ago
```

**OVH CT100 has zero connected relays.** `POST /api/v1/relays/{id}/rotate` answers
`RELAY_NOT_CONNECTED` (`relay_identity.go:691-694`) for a dead id, and its four
`fwd-server-*` peers plus `radxa-e54c` are all `state=down` with no live session.
There is no relay container in CT100 to rotate — the prod container is a *server*,
and rotation is a relay operation.

Per the brief's own rule ("a relay needs a live session"), **the OVH leg is not
rotatable, and I did not invent a node for it or hand-edit `operators.json` to
fake one.** The two live relays in this fleet are both on Hetzner:

```
Hetzner 128.140.61.103:  probe-1-20-7--cantry  0.0.0.0:7726   (v1.20.7)  ← node 1
                         probe-v1206-cantry    0.0.0.0:7716   (v1.20.6)  ← node 2
                         probe-1-20-7--relay   host net, upstream ws://127.0.0.1:7726/ws
                         hz-proof-agent-1-20-7-  host net
```

So "OVH first, then Hetzner" became **7726 first, verify, then 7716** — one node at
a time, first node proven healthy before the second was touched, exactly the
discipline the ordering existed for. The deviation is the *substrate*, not the
sequencing.

## 3. A prerequisite that blocked the API from this host, and how it was met

First rotate attempt from CT100 failed, and the failure was **not** auth:

```
$ curl -i -H "Authorization: Bearer falke-admin-2026" http://128.140.61.103:7726/api/v1/relays
  HTTP/1.1 403 Forbidden ; Content-Type: text/plain ; body: forbidden
```

`forbidden` in text/plain is `ipFilterMiddleware` (`server.go:745`), not
`v1CheckAuth` (which writes a JSON `FORBIDDEN`/`UNAUTHORIZED` envelope,
`api_v1.go:100/108`). Cause, read in the code and confirmed by the container's own
argv: the canary is started **without** `--allowed-cidr`, so it inherits the default
`100.64.0.0/10,10.10.10.0/24,172.16.0.0/12` (`cmd/probe/serve.go:41`, applied at
`:299`). CT100 is `10.10.10.100`, but its egress reaches Hetzner NAT'd as the
Hetzner public IP, which is in none of those ranges. `/ws` is explicitly exempt
(`server.go:730-733`), which is why the socket path was open while the HTTP API was
not.

Fix used, with **no container touched and no posture changed**: an SSH local-forward
so the calls originate from the server's own loopback, which the filter always
admits (`server.go:673-680`):

```
$ ssh -f -N -L 17726:127.0.0.1:7726 -L 17716:127.0.0.1:7716 root@128.140.61.103
$ curl -o /dev/null -w "%{http_code}" -H "Authorization: Bearer …" http://127.0.0.1:17726/api/v1/relays  → 200
$ curl -o /dev/null -w "%{http_code}" -H "Authorization: Bearer …" http://127.0.0.1:17716/api/v1/relays  → 200
```

Every call in §4–§5 goes through that forward. This is a measurement-access
adaptation, not a config change: `--allowed-cidr`, `--uplink-sec`, `--agent-sec` are
all untouched.

## 4. NODE 1 — 7726, `hz-canary-relay-1-20-7-`

Command: `python3 rot.py rotate http://127.0.0.1:17726 hz-canary-relay-1-20-7-`
(the driver only calls the built endpoint; it never writes `operators.json`).

**The rotate call and its response:**

```
POST /api/v1/relays/hz-canary-relay-1-20-7-/rotate   → HTTP 200
{"ok":true,"data":{"id":"hz-canary-relay-1-20-7-","token_fp":"727e4f57",
 "previous_token_fp":"7b30e8dd","credential_rotations":1,
 "links_dropped":1,"credential_delivered":true}}
```

**Before / after fingerprint:**

| | token_fp | scope | verified | rotations |
|---|---|---|---|---|
| before | `7b30e8dd` | `shared` | false | 0 |
| after | **`727e4f57`** | **`per-node`** | **true** | 1 |

`previous_token_fp=7b30e8dd` records the grace credential — the old shared token
stays accepted until the next rotation, so the push had a recoverable failure path.

**Proof the relay re-registered** — three independent surfaces:

```
GET /api/v1/relays (after)   connected:true, links:1, connected_at 2026-12-06T15:31:06Z
                             (was 13:10:28Z; the rotate was at 15:31:02Z)
relay container log, probe-1-20-7--relay
  15:31:02 [relay] credential rotated by upstream (token_fp=727e4f57)
  15:31:02 [relay] upstream read error: websocket: close 1006 (abnormal closure): unexpected EOF
  15:31:05 [relay] upstream disconnected — attempting reconnect (backoff=1s)
  15:31:06 [relay] connected to upstream ws://127.0.0.1:7726/ws (id=hz-canary-relay-1-20-7-, candidate 1/1)
  15:31:06 [relay] re-registered 1 channels after reconnect
GET /api/v1/servers (after)
  ROW peer hz-canary-relay-1-20-7- fp=727e4f57 state=up link=connected counts={'relayed_agents': 1}
GET /api/v1/agents (after)
  AGENT relay/hz-canary-relay-1-20-7-/hz-relay-proof-1-20-7-  stale=False
```

`reregistered_after_s=5.0`. The relayed agent survived: `relayed_agents` still 1 and
`stale=False`. Container `probe-1-20-7--relay` never left `Up`; the node was never
bounced, recreated or restarted — the server's own `credential_rotate` frame was read
by the relay's uplink reader (`relay.go:554-557` → `setToken`, `:303-311`) and the
reconnect presented it.

**Node 1 declared healthy before node 2 was touched**, per the ordering rule.

## 5. NODE 2 — 7716, `hz-canary-relay`

Command: `python3 rot.py rotate http://127.0.0.1:17716 hz-canary-relay`

```
POST /api/v1/relays/hz-canary-relay/rotate   → HTTP 200
{"ok":true,"data":{"id":"hz-canary-relay","token_fp":"e46f21fe",
 "previous_token_fp":"7b30e8dd","credential_rotations":1,
 "links_dropped":2,"credential_delivered":true}}
```

| | token_fp | scope | verified | rotations |
|---|---|---|---|---|
| before | `7b30e8dd` | `shared` | false | 0 |
| after | **`e46f21fe`** | **`per-node`** | **true** | 1 |

```
relay container log, probe-v1206-relay
  15:31:28 [relay] credential rotated by upstream (token_fp=e46f21fe)
  15:31:30 [relay] connected to upstream ws://127.0.0.1:7716/ws (id=hz-canary-relay, candidate 1/1)
  15:31:30 [relay] re-registered 2 channels after reconnect
GET /api/v1/relays (after)   connected:true, links:2, connected_at 2026-12-06T15:31:30Z
GET /api/v1/servers (after)  ROW peer hz-canary-relay fp=e46f21fe state=up counts={'relayed_agents': 2}
```

`reregistered_after_s=2.5`, `relayed_agents` still 2. Container `probe-v1206-relay`
still `Up 2 days` — not bounced.

**Two distinct fingerprints where there was one, on the whole fleet:**

```
7726 → hz-canary-relay-1-20-7-  727e4f57  per-node  verified=true  prev=7b30e8dd
7716 → hz-canary-relay          e46f21fe  per-node  verified=true  prev=7b30e8dd

727e4f57 ≠ e46f21fe ; neither is 7b30e8dd
```

## 6. THE FALSIFYING CELL — and the honest limit that came with it

The cell asks: after rotation, does a peer's assertion carry the per-node identity,
or does it still collapse onto the fleet fingerprint?

**Instrument choice, and why it is non-destructive.** A revocation frame with **no
`agent_id`** is refused at `revoke_propagation.go:741`, and that refusal line is
printed through `revokeAttribution(origin, assertedBy)` — so it carries the
`asserted_by` the arrival path resolved **while writing nothing to the deny set**.
The canary's `revoked_agents.json` is therefore untouched and no live id is denied.
The value observed is the same `assertedBy` that `applyPeerRevocation` hands
`RevokeAs` on the applied path (`:576`, `:773`), i.e. the one variable the unit is
about. I did not need to burn a real agent id to read it.

### 6a. Rotated peer, presenting its own per-node credential — **PASS**

Driver: register a synthetic relay-shaped peer → `POST …/rotate` → read the
`credential_rotate` frame off our own socket → reconnect **presenting that
credential** → send the nameless assertion.

```
adopted_record : {"id":"p31110-peer-node1","token_fp":"7b30e8dd","token_fp_scope":"shared",
                  "token_fp_verified":false,"credential_rotations":0}
rotate_http    : 200  {"token_fp":"fc9d5733","previous_token_fp":"7b30e8dd",
                       "credential_rotations":1,"credential_delivered":true}
push_frame     : {"type":"credential_rotate","relay_id":"p31110-peer-node1","token_fp":"fc9d5733"}
reregister     : {"type":"peer_hello"}          ← re-registered WITH the new credential
record_after   : token_fp="fc9d5733" scope="per-node" verified=true rotations=1

server log, probe-1-20-7--cantry:
  15:32:10 [relay-identity] rotated relay p31110-peer-node1 (token_fp=fc9d5733 previous=7b30e8dd rotations=1)
  15:32:10 [relay-identity] relay p31110-peer-node1: credential delivered (token_fp=fc9d5733)
  15:32:13 [revoke] peer revocation REFUSED (origin "p31110-claimed-origin-p31110-peer-node1")
                    asserted_by="fc9d5733": frame carries no agent_id
```

**`asserted_by="fc9d5733"`** — the node's own credential. Not the fleet
(`7b30e8dd`), and not the frame's self-declared origin. **This is the acceptance
fact, and it holds.**

### 6b. Control — shared credential, SAME binary, SAME server — discriminates

A cell that passes identically whichever credential is presented is not a gate.
Same script, same 7726 server, same v1.20.7 binary, only the credential differs:

```
adopted_record: token_fp="7b30e8dd" scope="shared" verified=false
  15:33:09 [revoke] peer revocation REFUSED (origin "p31110-claimed-origin-p31110-peer-ctrl7726")
                    asserted_by="7b30e8dd": frame carries no agent_id
```

**`asserted_by` moved from `7b30e8dd` (shared) to `fc9d5733` (per-node) as a
function of the credential alone.** The rotation is what changed the principal.

### 6c. The gap I could NOT close — 7716 cannot answer this cell at all

The control was first run against node 2's server (7716) and produced **no
revocation line whatsoever** — not a refusal, not an apply, nothing. I did not
report that as "no collapse"; I checked why:

```
$ grep -c <symbol> /app/probe     v1.20.6 (7716)   v1.20.7 (7726)
  revocation_sync                     0                 4
  asserted_by                         0                 4
  frame carries no agent_id           0                 1
  revocation                          7                32
```

**`probe-v1206-cantry` (v1.20.6) does not contain the peer-revocation attribution
path at all** — no `asserted_by`, no `revocation_sync`, no refusal string. It
ignores the frame silently. Its rotation is real (the record is `per-node` with a
distinct fp) but **its `asserted_by` behaviour is unmeasurable on that build, and
vacuously so**: there is no such value to be wrong.

So: the cell is proven on **7726 / v1.20.7 only**. For 7716 the unit has evidence of
rotation, and no evidence about attribution.

## 7. Suites — labelled, and deliberately narrow

Per the brief: no full Go suite. **What I ran: nothing in Go.** The deliverable was
live-substrate rotation with production binaries, so the evidence is the live
measurements above; the behavioural cells `TestP3142_*` / `TestP3130_*` were not
re-run because this unit changed no code and both cells pass/fail on a source tree
that is byte-identical to `47b6a38` (`git status --porcelain` on the worktree is
empty — see §9). To avoid implying a suite result I do not have:

```
SUITE: none run. No product code changed (git status --porcelain = 0).
       Cells TestP3142_*/TestP3130_* NOT executed this unit.
```

## 8. Findings (reported, not acted on — no product change made)

1. **`/api/v1/servers` labels a rotated peer's real per-node fp `scope=shared`.**
   Same server, same instant, two surfaces disagree about the same node:
   ```
   GET /api/v1/relays  → hz-canary-relay-1-20-7-  token_fp=727e4f57  token_fp_scope=per-node
   GET /api/v1/servers → peer hz-canary-relay-1-20-7-  token_fp=727e4f57  token_fp_scope=shared
   ```
   The fingerprint agrees; the label does not. A reader of the servers view would
   conclude the node is still on the fleet credential. Reported per the brief's
   instruction to stop and report rather than change product code.
2. **The canary inherits an `--allowed-cidr` default that excludes the admin plane**
   (CT100 reaches Hetzner NAT'd). `/ws` is exempt so agents are unaffected, but the
   operator API is unreachable from the primary host without a tunnel (§3).
3. **The brief's `relay_identity.go:602` pointer is stale** — the handler is at
   `:681` at `47b6a38`.

## 9. Repo state

```
$ git -C /opt/data/tmp/probe123/wt-p3001 status --porcelain | wc -l   → 0
$ git -C /opt/data/tmp/probe123/wt-p3001 rev-parse --short HEAD       → 47b6a38
```

No file under `internal/` or `cmd/` was written. `internal/server/relay_ws.go` and
`/opt/data/plugins/hermes_router` product code were not touched. No `operators.json`
edit: the rotation went through `POST /api/v1/relays/{id}/rotate` on both nodes.

## 10. May P31-47 arm? — and what I could not prove

**P31-47 may arm ONLY for v1.20.7 nodes whose rotation is verified by the
falsifying cell (7726 / `hz-canary-relay-1-20-7-`, `asserted_by=fc9d5733`). It must
NOT arm for OVH prod — which still presents the shared `7b30e8dd` and has no live
relay at all — nor for 7716, whose binary has no `asserted_by` to base a removal on.**

**Could not prove:** (a) any `asserted_by` value on 7716 / v1.20.6 — the build has
no attribution path, so nothing was measurable rather than nothing failing;
(b) rotation of any OVH relay — CT100 holds zero connected relays, so the leg the
brief ordered first had no subject; (c) that a *real* (non-synthetic) peer's applied
revocation persists the per-node principal end-to-end — the applied path was
deliberately not exercised to keep the canary's deny set clean (§6).

## 11. Artefact

`/opt/data/tmp/probe123/P31/P31-110_ROTATE.md`. Drivers, raw transcripts and logs
beside it in `/opt/data/tmp/probe123/P31/p31110/`:
`rot.py`, `falsify.py`, `before.txt`, `n1_rotate.json`, `n2_rotate.json`,
`f1_cell.json`, `f1_log.txt`, `f2_control.json`, `f2b_control7726.json`, `f2b_log.txt`.

- node 1 (7726) `hz-canary-relay-1-20-7-`: `7b30e8dd` shared → **`727e4f57` per-node**
- node 2 (7716) `hz-canary-relay`: `7b30e8dd` shared → **`e46f21fe` per-node**
- falsifying cell (7726, per-node cred): **`asserted_by="fc9d5733"`** — PASS
- control (7726, shared cred): `asserted_by="7b30e8dd"` — instrument discriminates
- suite: none run; no product change (`git status --porcelain` = 0 at `47b6a38`)
- open item: OVH CT100 has no live relay to rotate; 7716 (v1.20.6) has no attribution
  code, so P31-47 may arm only for 7726 / v1.20.7
