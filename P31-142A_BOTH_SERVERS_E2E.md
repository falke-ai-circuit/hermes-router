# P31-142A — BOTH SERVERS COMMAND THE CLIENT, AND THE CLIENT LEG IS MEASURED

**unit:** P31-142A
**owner:** operative = LIVE RIG (deployed and observed; no product code written)
**verdict_sha_of_head:** 69096fa18ad8f34b3005ca41e01ed0561e565066
**reviewed_by:** operative (self-measured — no second-party review)
**commit:** see the close commit in the hermes_router repo (artefact + .sha256)
**verdict:** PASS on N1, N2, N4 (live, with their negatives inside the run).
N3 PARTIAL: the client's own emitted bytes are provably AES-GCM sealed and that
cell carries a working falsifier — but **the client does not report its own
posture anywhere**, so GAP 2's self-report clause stays **OPEN**. GAP 1 is
**CLOSED**.

**Scoping, stated before anything else:** N1/N2 measure the LEG (can each server
command the client). N4 measures the POSTURE (is `require` in force). N3
measures the CLIENT LEG'S ENCRYPTION. **None of these cells measures the
P31-140F fix at 69096fa** — no cell here separates 69096fa from a parent build,
and none is offered as doing so. B1/B2 are not re-derived (carry-forward).

---

## 0. Headline

P31-142 asked for control of one client from BOTH servers and left two holes:
every exec in it was issued at B (`:7871`), and nothing in the record observed
the client's own encryption — `--e2e=true` was configured on the servers and
called proven.

Both holes are now measured, and they did not close symmetrically.

**GAP 1 — CLOSED.** Control from the near server works. Exec issued AT A
(`:7870`) against the client's bare id returns `exit_code 0` with a run-time
nonce, and `hostname` issued at A returns the **client's** hostname with A's and
B's quoted beside it. In a **single rig lifetime** both servers commanded the
same client, each with its own nonce, both `exit_code 0`. Then the carrier was
cut: B answered `DEADLINE_EXCEEDED`, `ran:false`, `exit_code:null` while A
returned its nonce at the same instant — the asymmetry that makes "B works"
something other than "B returns a local answer".

**GAP 2 — the half of it that can be closed, is; the half that cannot, is
named.** The client's own output carries **no** posture field: its entire log is
7 lines and a grep for `e2e|seal|sec=|encrypt|posture|payload` returns **zero
matches**. So "the client reports its own encryption state" remains **false
today** and **GAP 2's self-report clause stays OPEN.** What I could do instead
is measure the client's own **bytes**: its first frame on the wire is a
**BINARY** frame that opens under AES-256-GCM with `sha256(token)` into its
`agent_info` envelope. That cell has a falsifier that fires — the same client
binary with `e2e_enabled:false` emits **TEXT** frames whose JSON is readable
without any key. So the client leg **is** encrypted and the claim is now
measurable rather than asserted; it is simply not **self-reported**.

Two findings fell out of N3's falsifier and are worth more than the cell itself:
a server at `--e2e=false` cannot parse a sealed client hello (it reads the
ciphertext as relay framing) and the client answers that with **4,732
reconnects in 12.06 s** and no named cause; and the one registry field that
looks like it answers "is the client leg encrypted" (`sec_state`,
`payload_seal`) answers a **different question** and reads `plaintext` / `v0`
for a client whose bytes are demonstrably sealed.

---

## 1. Provenance of the image actually run

No `docker pull`. The image is P31-143's source build at `69096fa`, reused and
proven present here:

```
$ docker images | grep -E 'probe +p3143'
probe    p3143-pre-e15c277   c3d6ffc2b27c   9 hours ago   104MB
probe    p3143-69096fa       5d2b207232ff   9 hours ago   104MB

$ docker image inspect probe:p3143-69096fa --format '{{.Id}}'
sha256:5d2b207232ff9843d0dc2fe22d6bfc92426f887d2412fc8aca487e15265c8918
$ docker image inspect probe:p3143-69096fa --format '{{index .Config.Labels "org.opencontainers.image.revision"}}'
69096fa18ad8f34b3005ca41e01ed0561e565066
$ docker image inspect probe:p3143-69096fa --format '{{.Created}}'
2026-12-09T23:28:38.053108611Z
```

`ghcr.io/...:v1.20.10` was **never pulled and never run** in this rig. Per
P31-142/P31-143, `git merge-base --is-ancestor 69096fa v1.20.10` is NO and that
tag's image id differs from `5d2b207232ff` at the first 12 hex digits; pulling
it would have certified the pre-fix parent.

Source tree, read-only, clean at start and at close:

```
$ git -C /opt/data/tmp/probe123/wt-p3140 rev-parse HEAD
69096fa18ad8f34b3005ca41e01ed0561e565066
$ git -C /opt/data/tmp/probe123/wt-p3140 status --porcelain
(empty)     # at start and at close
```

Both servers ran with the posture on the command line, quoted from
`docker inspect`:

```
A argv: serve --addr 0.0.0.0:7870 --token … --e2e=true --uplink-sec=require …
B argv: serve --addr 0.0.0.0:7871 --token … --e2e=true --uplink-sec=require …
```

The `--uplink-sec=require` on those lines is a **passing** claim, not a proven
one — N4 exists because of that, and it is the cell that turns it into a fact.

### Prod untouched

Six prod containers, `StartedAt` before the first rig action and after the last:

```
$ diff prod_before.txt prod_after.txt && echo PROD_UNCHANGED
PROD_UNCHANGED

r6-srv     2026-12-08T19:45:43.031150936Z
r6-relay   2026-12-08T19:45:48.834539752Z
c3-srv     2026-12-08T19:43:28.163646047Z
c3-relay   2026-12-08T19:43:33.975548784Z
c2-plain   2026-12-08T19:38:51.194730051Z
c2-c       2026-12-08T19:37:38.086836022Z
```

Rig ports 7870–7876, three own networks on 172.31.19[0-3].0/24, own volumes. No
prod port, volume or container named.

---

## 2. Topology actually built

The carrier runs **A dials B** — the direction P31-142 measured as the only one
that carries a client registered at A (§5.1 of that record). Same image lineage,
same shape:

```
   client --connect-->  srv-A  (:7870, e2e=true, uplink-sec=require)
                          |         owns the client; forward-policy relay_all
                          |  A->B SEALED uplink (A DIALS B, uplink:true)
                          v
                        srv-B  (:7871, e2e=true, uplink-sec=require)
```

Ids and hostnames, all quoted from the run:

```
A=srv-e66a43d9a6d3fe48   B=srv-18b3f3b510bb72f4
client hostname f2a8ac6de8a4   A hostname 931cc084d6eb   B hostname a04da6ddba35
```

The uplink sealed before any cell was attempted:

```
[l1] uplink SEALED to srv-18b3f3b510bb72f4 (kdf=hmac-sha256/rfc5869,
     T=627c6ed701f4299d, peer_fp=4c73c8f57a09f98fcea29c0fdd747b1caa5768eaaf4ec4718e9dcd2e83123945)
[l1] uplink SEALED to srv-18b3f3b510bb72f4 via ws://p3142a-b:7871/ws
```

The client ran its **default e2e posture**: its config carries no `e2e_enabled`
key and no `--e2e` flag was passed, so P19-01 §11.4's default-on applied. That
matters — a client launched `--e2e=false` would have made N3 a test of the flag
rather than of the client.

```
{"server":"ws://p3142a-a:7870/ws","token":"…","name":"p3142a-client",
 "mode":"silent","capabilities":["exec"],"maxRetries":0,
 "backoffMin":"1s","backoffMax":"5s"}
```

Registry at B shows the relayed row that could only have arrived over the
uplink, `via: fwd-srv-e66a43d9a6d3fe48`, `liveness_source: relay`.

---

## 3. Acceptance

### N1 CONTROL FROM THE NEAR SERVER A — **MET** (GAP 1, the direction never before tested)

Method: exec issued at A's API (`127.0.0.1:7870`), the server that owns the
client, against the client's **bare** id — not a `relay/fwd-…` id, which is what
B must use.

```
POST http://127.0.0.1:7870/api/v1/agents/p3142a-client/exec
{"command":"echo P3142A-3ac3daa01af2f5a6","timeout":20}

{"ok":true,"data":{"duration_ms":12,"exit_code":0,"principal":"root","replayed":false,
 "stdout":"P3142A-3ac3daa01af2f5a6\n","stderr":"","timed_out":false,
 "started_at_utc":"2026-12-10T08:17:09.863825893Z"}}
HTTP=200
```

The nonce is run-unique (generated in the rig from `/dev/urandom` at run time,
not present in any prior artefact) and `replayed:false`.

**Provenance of that stdout** — the thing the nonce alone does not settle, since
A could in principle have echoed its own host:

```
exec at A: {"command":"hostname"} -> stdout "f2a8ac6de8a4\n"
client hostname : f2a8ac6de8a4
A hostname      : 931cc084d6eb
B hostname      : a04da6ddba35
```

The value came from the client. It matches neither server.

**Observed-negative (the cell's falsifier), fired:**

```
POST /api/v1/agents/p3142a-ghost/exec   ->   HTTP 503
{"ok":false,"error":{"code":"AGENT_UNAVAILABLE",
 "message":"agent p3142a-ghost has no route: not in the direct conn-map and no relay
            channel carries it, and it is not in the registry",
 "detail":{"agent_id":"p3142a-ghost","call":"exec","exit_code":null,"ran":false}}}
```

Named, immediate, `ran:false`, `exit_code:null` — an absence is not readable as
a run. The exec path at A can therefore produce a negative; N1's green is not a
path that always answers 200.

### N2 BOTH DIRECTIONS IN ONE RUN, AND THE ASYMMETRY — **MET**

Method: one rig lifetime, one client, one exec at A with nonce A and one exec at
B with nonce B. Two rig lifetimes would not satisfy this; the point is that both
servers command the same client **at the same time**.

```
POST A :7870  {"command":"echo P3142A-3ac3daa01af2f5a6"}  ->  HTTP=200
  {"exit_code":0,"stdout":"P3142A-3ac3daa01af2f5a6\n","timed_out":false}
POST B :7871  {"command":"echo P3142A-6300799631c21a33"}  ->  HTTP=200
  {"exit_code":0,"stdout":"P3142A-6300799631c21a33\n","timed_out":false}
```

Two nonces, both `exit_code 0`, same client, same rig, seconds apart.

**Observed-negative — the carrier cut, and the asymmetry it produces.** A host
iptables rule drops A→B inside `DOCKER-USER` (B's published API stays served
because host traffic is DNAT'd in `nat/OUTPUT` and never matches; the
client↔A socket is untouched):

```
-A DOCKER-USER -s 172.31.190.2/32 -d 172.31.190.3/32 -j DROP
```

Both APIs provably alive at the moment of the re-issue, client still registered
at A:

```
B health: {"ok":true,"data":{"active_agents":2, …}}
A health: {"ok":true,"data":{"active_agents":1, …}}
client still registered at A: 1
```

Then, same client, same cut:

```
exec AT B  ->  HTTP 504
{"ok":false,"error":{"code":"DEADLINE_EXCEEDED",
  "message":"exec did not return within 20000 ms",
  "detail":{"agent_id":"p3142c-client","exit_code":null,"ran":false,
            "timed_out":true,"deadline_ms":20000}}}
  total=20.002526s

exec AT A  ->  HTTP 200
{"ok":true,"data":{"exit_code":0,"stdout":"P3142C-e5182fa155e2e814\n"}}
```

**B fails, A succeeds, at the same instant, against the same client.** That is
the whole cell: B's leg is real and travels the uplink; A's is local. A "B
works" result without this cut is indistinguishable from B returning a cached or
local answer, which is exactly why the brief demanded it.

Recovery, rule removed, both directions polled: `BOTH RESTORED at poll 2`, A and
B each returning their own nonce again.

**Instrument honesty, recorded rather than smoothed.** In the first rig the
B-side read `HTTP=000` after a 10 s client-side timeout, which looks like a hang.
It is not the server: my `curl` bound was 10 s while the server's exec deadline
is 20 s. Re-measured with a 90 s client bound the server answers **by name** at
20.002 s (`DEADLINE_EXCEEDED`, `ran:false`). The negative is a named refusal, and
the "hang" was my instrument, not the product. Both readings are kept in §7.

### N3 CLIENT-SIDE SEAL — **PARTIAL: leg measured, self-report ABSENT (GAP 2 stays OPEN)**

The brief's instruction was to report the client's own transport security state
**from the client's own output or its own log**. So, first, the client's own
output in full — this is all of it:

```
2026/12/10 08:16:38.214302 main.go:335: config: /cfg/client.json (explicit --config)
PROBE Client v1.20.10
Config: /cfg/client.json
Connecting to ws://p3142a-a:7870/ws as 'p3142a-client' (mode: silent)
2026/12/10 08:16:38.220090 statusfile.go:87: [status] run state published to /var/lib/probe/status.json
2026/12/10 08:16:38.220913 agent.go:526: Connecting to ws://p3142a-a:7870/ws (mode: outbound)
2026/12/10 08:16:38.226171 agent.go:563: Connected.
```

```
$ grep -inE 'e2e|seal|sec=|encrypt|posture|payload' client_log_full.txt
(zero matches)
```

**The client does not report its own posture.** Not "reports plaintext" — emits
nothing. Its run-state record (`/var/lib/probe/status.json`, written at
`statusfile.go:87`) carries PID, version, mode, name, hostname, start time,
config path and executable, and by construction (`internal/agent/statusfile.go`)
no posture field: the record is built from facts about the process, not from
configuration. So the brief's own escalation clause applies verbatim — *"the
client does not report its own posture" is a finding, and it means GAP 2 stays
OPEN.* **GAP 2 stays OPEN on the self-report clause.**

What I could measure instead is the client's own **bytes** — not the server's
view of the connection, and not the fact that `--e2e=true` appeared on a command
line. A capture on the rig bridge, filtered to the client's IP and A's port:

```
$ python3 p3142a_wsprobe.py client_capture.pcap 172.31.190.10 7870 <token>
key = sha256(token) = 19ea5d85d1853375545bb84e04a4a4e9d17165fe4d7f44261df0b40e10c6449a

-- stream 172.31.190.10:42922 -> 172.31.190.2:7870  bytes=624
   http: b'GET /ws HTTP/1.1'
   frame[0] opcode=2(BINARY) masked=True declared_len=228 captured=228
            first16 = 244931782b9bfd67273cbea597216146
            GCM: SEALED UNDER sha256(token) -> plaintext 200 B
            plaintext head: b'{"id":"agent-info","type":"agent_info","result":{"name":"p3142a-client",…
   frame[1] opcode=2(BINARY)  GCM: SEALED UNDER sha256(token) -> plaintext 53 B  (pong)
   frame[2] opcode=2(BINARY)  GCM: SEALED UNDER sha256(token) -> plaintext 41 B  (ping)
```

The decrypted first frame, in full:

```json
{"id":"agent-info","type":"agent_info","result":{"name":"p3142a-client","version":"1.20.10",
 "os":"linux","arch":"amd64","mode":"outbound","protocol_version":"2",
 "capabilities":["exec","exec.system"]}}
```

Every frame the client emitted in that window is BINARY and AEAD-sealed under the
fleet key. That is the client leg's encryption, observed on the client's own
output rather than read off a server field.

**Observed-negative 1 (the instrument falsifier) — fired.** Same client binary,
config with `"e2e_enabled": false`, same capture method, same key offered:

```
-- stream 172.31.191.10:50794 -> 172.31.191.2:7872  bytes=609
   frame[0] opcode=1(TEXT)  first16 = 7b226964223a226167656e742d696e66
   frame[1] opcode=1(TEXT)  frame[2] opcode=1(TEXT)  frame[3] opcode=1(TEXT)
```

`7b226964223a226167656e74` is `{"id":"agent` in ASCII — the frames are TEXT and
readable with no key at all. So the instrument distinguishes sealed from
cleartext on the same client binary, and N3's sealed reading is a measurement,
not a constant of the method.

**Observed-negative 2 (the brief's prescribed control: same client vs a server
at `--e2e=false`) — fired, and it produced a finding.** The client's sealed
binary hello is not something a non-e2e server can read:

```
[srv-D] expected relay registration on channel 0, got channel 3272961168
[srv-D] expected relay registration on channel 0, got channel 2382948913
```

— the server parses the ciphertext as relay framing and closes. The client's own
side of that:

```
Connected.
read error: websocket: close 1006 (abnormal closure): unexpected EOF
Disconnected, reconnecting...
Connected.
…
4,732 reconnects between 08:17:51.229760 and 08:18:03.293353  (~392 dials/s)
```

So the client **does** behave differently against a non-e2e peer — it cannot
register at all — but it **cannot tell why**: there is no named code, no
posture line, and the reconnect backoff that P28-03 installed does not engage on
this path. A misconfigured peer turns into a ~400 dials/s storm. Recorded as an
open item (§5.2).

**The vocabulary trap that made this gap hard to see in the first place.**
A's registry row for this client, on the same read as its liveness:

```json
{"agent_id":"p3142a-client", "status":"active", "liveness_source":"ws",
 "dispatchable":true, "sec_state":"plaintext", "payload_seal":"v0"}
```

`sec_state: plaintext` for a client whose bytes are demonstrably AES-GCM sealed.
Both are true and they answer different questions: `sec_state`/`payload_seal`
describe the **agent-sec** sealed session and the **per-agent L3** payload keys
(`internal/server/agent_visibility.go:394-404`), both of which are off unless
`--agent-sec` asks for them. The **fleet-key E2E** layer N3 measures is not
reported in that row at all. An operator reading `plaintext` there would conclude
the client leg is unencrypted; that inference is false. This collision is why
"e2e was on" felt proven while the client leg was never measured — the one field
that looks like the answer is an answer to a different question. Recorded as an
open item (§5.3).

**Would I call N3 PASS?** No. The leg's encryption is measured and falsifiable;
the client's **self-report** — the thing the brief actually asked for — does not
exist. Splitting it: *"the client's traffic is sealed"* is **PASS by
measurement**; *"the client reports its own encryption state"* is **UNTESTED, in
fact absent**, and GAP 2 therefore **remains OPEN**.

### N4 POSTURE IS ACTUALLY ON — **MET**

Method: a plaintext dial at A's listener — a real WebSocket upgrade carrying a
`relay_register` frame, with **no** `X-PROBE-Sec` header and **no** `sec_hello`.
This is the control that stops the rig from being a demonstration of a flag
nobody set.

```
dialing ws://127.0.0.1:7870/ws   X-PROBE-Sec header: ABSENT   sec_hello: NOT SENT
upgrade response: HTTP/1.1 101 Switching Protocols
first frame sent: magic=0x42 chan=0 payload={"type":"relay_register","relay_id":"p3142a-intruder"}
reply opcode=2 len=176
reply JSON: {"code": "PEER_SEC_REQUIRED",
             "reason": "PEER_SEC_REQUIRED: this server requires a sealed uplink; the peer
                        opened with no X-PROBE-Sec advertisement",
             "type": "forward_refused"}
VERDICT code=PEER_SEC_REQUIRED
```

and A's own log for the same event:

```
[l1] peer refused: this server requires a sealed uplink (--uplink-sec=require)
     and the peer advertised none
```

Refused **by name**, on the wire, with the reason naming the missing marker.

**Observed-negative (the cell's falsifier) — fired.** The same dial, same bytes,
against a server started `--e2e=false --uplink-sec=allow-plaintext`:

```
dialing ws://127.0.0.1:7872/ws   X-PROBE-Sec header: ABSENT   sec_hello: NOT SENT
upgrade response: HTTP/1.1 101 Switching Protocols
reply JSON: {"type": "peer_hello", "peer": {"id": "srv-5e64a6fbb6633838", …
             "version": "v1.20.11-p3143-69096fa", "listen_addr": "083f21ac9844:7872"}}
VERDICT code=<none>
```

The identical dial is **admitted** on the `allow-plaintext` listener. The refusal
is therefore caused by the posture and not by a malformed dial — which is what
makes N4's green mean `require` is in force rather than "my dial was bad".

---

## 4. Falsification table — mandatory, per cell

| cell | what result would make it FALSE | could this run produce that result? | verdict |
|---|---|---|---|
| **N1** exec at A, bare id | exec at A returns no nonce, a non-client hostname, or the ghost id also answers 200 | **YES, both fired**: ghost id → 503 `AGENT_UNAVAILABLE` `ran:false`; `hostname` compared against A's and B's and matched neither | **MET** |
| **N2** both directions, one run | B still answers after the carrier is cut (would mean B's answer is local/cached) | **YES, fired**: B → 504 `DEADLINE_EXCEEDED` `ran:false` at 20.002 s while A → 200 with its nonce at the same instant; restore at poll 2 | **MET** |
| **N3** client-side seal | (a) the client's bytes are cleartext, or the same method cannot tell cleartext from sealed; (b) the client reports a posture field | **(a) YES, fired**: `e2e_enabled:false` → TEXT frames, JSON readable with no key, same binary and method. **(b) NO such result was possible** — the field does not exist, so the self-report clause is **UNTESTED and absent** | **PARTIAL** — leg PASS by measurement, self-report **OPEN** |
| **N4** posture in force | a plaintext dial is admitted by the `require` listener | **YES, fired**: the same dial is refused `PEER_SEC_REQUIRED` on `require` and **admitted** with `peer_hello` on `allow-plaintext` | **MET** |

No cell here is marked PASS without a falsifier that ran. N3's second half is
marked UNTESTED rather than PASS, per the brief's instruction — the absence of a
client posture field is the result, and it is the reason GAP 2 remains open.

---

## 5. Findings beyond the cells

### 5.1 What each cell measures, and what it does not

N1 and N2 measure the **leg**. N4 measures the **posture**. N3 measures the
**client leg's encryption**, and only its observable half. **No cell in this
unit measures the P31-140F fix at 69096fa**, and none is evidence for it: the
rig never ran a parent build, so every green here would be green on any build
whose cross-server exec works. That limitation is P31-142's finding, restated
because it still holds — this unit does not re-litigate it and adds no
discrimination.

### 5.2 A plaintext peer produces a ~400 dials/s storm with no named cause

From N3's second falsifier: the client's sealed hello hit a `--e2e=false` server,
which closed with 1006, and the client reconnected **4,732 times in 12.06 s**.
`backoffMin` was 1 s in that config; the backoff never engaged on this path,
because the socket **upgrades** and the read error arrives after `Connected.` —
the same class P28-03 fixed for *policy* refusals, where here there is no named
code at all for the client to classify. Operator-facing: a single misconfigured
peer can be hit at ~400 dials/s indefinitely, and the client's log names neither
e2e nor the real cause. Not in this unit's scope to fix; recorded because it is
what "the client cannot tell" costs in practice.

### 5.3 `sec_state: plaintext` does not mean "unencrypted"

A's registry row reports `sec_state: plaintext`, `payload_seal: v0` for a client
whose every emitted frame is AES-GCM sealed under the fleet key (§N3). Both
statements are correct and they name different layers: those fields describe the
**agent-sec** sealed session and **per-agent L3** payload keys, while the
fleet-key E2E layer goes unreported in that row. The collision is the reason
GAP 2 could survive a record full of `--e2e=true`: the field an operator would
read as the answer answers something else.

### 5.4 A version string that disagrees across the same image

Same image (`5d2b207232ff`, built at `69096fa`), two different self-reports:

```
client banner:      PROBE Client v1.20.10
server peer_hello:  version "v1.20.11-p3143-69096fa"
```

An operator certifying by version string could not tell these were the same
build. Low severity, operator-facing.

### 5.5 Stale `active` row during the cut (P31-142's §5.4, reproduced)

With the carrier cut and B unable to answer, B still listed the client:

```json
{"agent_id":"relay/fwd-srv-d4574440a55d7fb9/p3142c-client","status":"active",
 "liveness_source":"relay","stale":false,"stale_reason":"ok",
 "last_seen_age_seconds":21,"via":"fwd-srv-d4574440a55d7fb9"}
```

The exec correctly refused, so this is liveness lag on a relay row rather than a
routing lie — but a reader of the registry alone would have called that agent
healthy while its leg was gone. Same behaviour as P31-142; still open.

---

## 6. Teardown / hygiene

```
leftover rig ctrs: 0    nets: 0    vols: 0
iptables -S DOCKER-USER:
-N DOCKER-USER
-A DOCKER-USER -j RETURN          # no rig rule survives
PROD_UNCHANGED                    # 6 prod containers, StartedAt diff empty
ports 7870-7880: 0 listeners
```

Checked after each of the three rig lifetimes (a, b, c). No product byte
written: `wt-p3140` porcelain empty at start and at close, HEAD `69096fa`.

Rig outputs kept on the VPS (Hetzner 128.140.61.103):

```
/root/p3142a/rig/a/   # ** ACCEPTANCE RUN: N1, N2, N3 (+ its two falsifiers), N4 **
/root/p3142a/rig/b/   # N2 negative, second pass (10 s client bound)
/root/p3142a/rig/c/   # N2 negative, 90 s client bound -> the NAMED 504 at 20.002 s
/root/p3142a/rig/run.log runb.log runc.log
```

Instruments (throwaway, outside the product tree):

```
/root/p3142a/p3142a_wsprobe.py    # reads the client's own first WS frame from a pcap,
                                  # reports opcode and tries AES-GCM under sha256(token)
/root/p3142a/p3142a_plaindial.py  # N4: plaintext WS dial, no X-PROBE-Sec, no hello
/root/p3142a/p3142a_rig.sh  p3142a_rigb.sh  p3142a_rigc.sh
```

---

## 7. Verdict

**N1 MET — GAP 1 CLOSED.** Control from the near server A works: `exit_code 0`
with a run-time nonce against the client's bare id, `hostname` returning the
client's hostname (`f2a8ac6de8a4`) with A's (`931cc084d6eb`) and B's
(`a04da6ddba35`) quoted beside it, and a ghost id refused by name with
`ran:false`. The direction P31-142 never issued an exec in is now measured.

**N2 MET.** In one rig lifetime both servers commanded the same client, each
with its own nonce, both `exit_code 0`; with the carrier cut, B returned
`DEADLINE_EXCEEDED` `ran:false` while A returned its nonce at the same instant;
removing the rule restored both at poll 2. The asymmetry is the proof that B's
leg is uplink-carried and A's is local.

**N3 PARTIAL — GAP 2 REMAINS OPEN.** The client's traffic is sealed and this is
now observed on the client's own emitted bytes (BINARY frames opening under
AES-256-GCM with `sha256(token)` into its `agent_info` envelope), with a
falsifier that fired — the same binary at `e2e_enabled:false` emits TEXT frames
readable with no key. But **the client does not report its own posture**: its
entire log is 7 lines, the posture grep returns zero matches, and its run-state
record has no posture field by construction. "E2E on the client" is therefore
measurable at the wire and **not certifiable from the client's own word** — which
is exactly the condition the brief said keeps GAP 2 open. It stays open.

**N4 MET.** A plaintext dial at A's listener is refused **by name**
(`PEER_SEC_REQUIRED`, reason naming the absent `X-PROBE-Sec` advertisement), and
the identical dial is **admitted** on an `allow-plaintext` listener — so
`require` is in force, not merely passed.

**Gaps: GAP 1 CLOSED. GAP 2 OPEN** (leg measured; client self-report absent).

**Open items:** the ~400 dials/s reconnect storm and absent named cause when a
sealed client meets a non-e2e peer (§5.2); `sec_state`/`payload_seal` naming a
different layer than E2E, so `plaintext` there does not mean unencrypted (§5.3);
version strings disagreeing across one image (§5.4); stale `active` relay row
during carrier loss, reproduced from P31-142 (§5.5).

**Not claimed:** the P31-140F fix at 69096fa (no cell here discriminates it);
B1 (P31-143's C5 owns it); B2 (unprovable on a live rig — peer-link ADOPTION
pins first, so a matching fingerprint is masked). Instrument caveat kept on the
record: the 10 s-bound `HTTP=000` in rig a/b is my curl timeout, not a server
hang — the server answers `DEADLINE_EXCEEDED` by name at 20.002 s under a 90 s
bound (§N2, rig c).

── edge report ──
unit P31-142A · operative · /opt/data/tmp/probe123/P31/P31-142A_BOTH_SERVERS_E2E.md ·
image probe:p3143-69096fa sha256:5d2b207232ff (rev 69096fa) · N1 MET · N2 MET ·
N3 PARTIAL · N4 MET · GAP 1 CLOSED · GAP 2 OPEN (client leg sealed by
measurement; client does not report its own posture)
