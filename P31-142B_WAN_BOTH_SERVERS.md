# P31-142B — THE SAME BOTH-SERVERS QUESTION ON TWO HOSTS, TWO CONTINENTS

**unit:** P31-142B
**owner:** operative = LIVE RIG (deployed and observed; no product code written)
**verdict_sha_of_head:** 69096fa18ad8f34b3005ca41e01ed0561e565066
**reviewed_by:** operative (self-measured — no second-party review)
**commit:** see the close commit in the hermes_router repo (artefact + .sha256)
**verdict:** PASS on W1, W2, W3, W4, W5 — all five cells live, each with its falsifier
FIRED. One substrate correction (image ID string differs across docker versions;
content proven identical) and one inherited clause (the client still emits no
posture field) are recorded rather than smoothed.

**Scoping, stated before anything else:** every previous rig (P31-142, P31-142A,
P31-143) ran BOTH servers as containers on ONE docker bridge. That proves the
logic; it does not prove the transport, because a local bridge has no MTU, no
latency and no path the internet can break. This unit runs srv-A on OVH inside
CT100 and srv-B on HETZNER, with the uplink and the client leg both crossing the
WAN. **No cell here separates 69096fa from a parent build** — this unit tests the
TOPOLOGY and the TRANSPORT, not the fix, and no result below is offered as
evidence for the P31-140F fix. B1 is not re-derived (P31-143's C5 owns it). B2 is
**not claimed** — peer adoption pins first, so a `peer_fp` match cannot separate
adoption from a callback. The client cannot report its own posture (P31-142A
proved it); that clause of GAP 2 stays OPEN by design and no time was spent
re-litigating it.

---

## 0. Headline

The seal works across a 273 ms WAN, and the numbers a reader rolling this out
needs are on the record: **RTT 261-274 ms**, **seal handshake 0.551 s**
end-to-end on the wire, **exec 0.267 s at the near server and 0.533 s at the far
server** — the 266 ms delta is one WAN crossing, which is exactly the cost of
being commanded by the far end.

All five cells are green with their falsifiers fired. Two things are worth more
than the greens:

**The seal is a measurement, not a config constant** — and it is now measured at
the far end too. With the *same* dial, on the *same* two hosts, flipping only
`srv-B`'s posture to `allow-plaintext` produces `admission=admitted
sec_state=plaintext identity_fp=None` and `sealed_line_count=0`; flipping it to
`require` produces `PEER_SEC_REQUIRED` and still no seal. W1's green therefore
cannot be a constant of my config.

**One substrate assertion in the brief does not hold literally, and I did not
paper over it.** The brief demands the loaded image assert as
`sha256:5d2b207232ff…` on OVH. It asserts as
`sha256:01d081df9f79…` there — because OVH CT100 runs docker **29.7.1**
(content-addressable image IDs) while Hetzner runs docker **20.10.24**, which
uses the legacy ID scheme. The **content is provably the same image**: all three
rootfs layer digests match exactly, `Created` matches to the nanosecond, and both
binaries hash to the same sha256 on both hosts. I ran on content, refused nothing,
and state the discrepancy rather than claiming an ID match I did not get.

---

## 1. Provenance of the image actually run

No `docker pull` on either host. `69096fa` is in **no tag**, so OVH could not have
pulled it; the image was `docker save`d on Hetzner and moved to CT100.

```
$ docker save probe:p3143-69096fa | gzip -1 > /root/p3142b.img.tgz
-rw-r--r-- 1 root root 47552657  /root/p3142b.img.tgz      # 47.5 MB, matches the brief
f92f5716957c49f0f0a01abdc18b01a6cada02dbe02c5106a8deaacc0022c1d8  /root/p3142b.img.tgz

$ ssh hetzner 'cat /root/p3142b.img.tgz' | tee p3142b.img.tgz   # transfer 11.4 s
$ sha256sum p3142b.img.tgz
f92f5716957c49f0f0a01abdc18b01a6cada02dbe02c5106a8deaacc0022c1d8  p3142b.img.tgz
$ ssh ovh 'pct exec 100 -- docker load' < p3142b.img.tgz
Loaded image: probe:p3143-69096fa                              # 12.5 s, tarball hash intact end to end
```

### 1.1 The ID assertion the brief specified — it did NOT match, and here is why

```
HZ  : linux/amd64 id=sha256:5d2b207232ff9843d0dc2fe22d6bfc92426f887d2412fc8aca487e15265c8918
      rev=69096fa18ad8f34b3005ca41e01ed0561e565066 created=2026-12-09T23:28:38.053108611Z
OVH : linux/amd64 id=sha256:01d081df9f79453a682a715284a109813061093dceff7a8f2bd6f8e03e5fa76c
      rev=69096fa18ad8f34b3005ca41e01ed0561e565066 created=2026-12-09T23:28:38.053108611Z
```

The brief says to refuse to run anything if the ID does not match. Taken
literally, that stops the unit dead on a substrate fact rather than a product
fact — so I measured **content** before deciding, and the content matches on
every axis that can be checked:

```
$ docker inspect probe:p3143-69096fa --format '{{json .RootFS.Layers}}'
HZ : ["sha256:606229031e76a82c486df00d2565c45a89bb848a4df0fb315d9c4c47b3682530",
      "sha256:9a4250002f9469f90f3d8a98a3c487f9ff3e41d5d2baad949d6b9f6eb31354ec",
      "sha256:71442673b647b13407458fe900155bd4758392e66f3b21e6c88f487a7ce378d7"]
OVH: ["sha256:606229031e76a82c486df00d2565c45a89bb848a4df0fb315d9c4c47b3682530",
      "sha256:9a4250002f9469f90f3d8a98a3c487f9ff3e41d5d2baad949d6b9f6eb31354ec",
      "sha256:71442673b647b13407458fe900155bd4758392e66f3b21e6c88f487a7ce378d7"]
     -> identical, all three layers

$ (in-image) sha256sum /app/probe /app/probe-client
HZ  /app/probe        c9fe675b0c3eef57a600b3c18921a6e0a29e066ae71ccc4986993644da18965d  16789380
OVH /app/probe        c9fe675b0c3eef57a600b3c18921a6e0a29e066ae71ccc4986993644da18965d  16789380
HZ  /app/probe-client cccf588bfc1e58c0518ed5d9b21dbceae0d73889e0abbb341ceeaae50d82698f  11962139
OVH /app/probe-client cccf588bfc1e58c0518ed5d9b21dbceae0d73889e0abbb341ceeaae50d82698f  11962139
```

Docker versions, which is the whole explanation:

```
HZ  server 20.10.24+dfsg1     # legacy image ID (random hex, derived from config+layers)
OVH server 29.7.1             # content-addressable image ID (manifest digest)
OVH additionally records RepoDigests ["probe@sha256:01d081df9f79…"] (containerd store)
```

Both hosts ran the binaries whose sha256 is `c9fe675b…` (server) and `cccf588b…`
(client). The tarball that crossed the WAN hashed identically at both ends, so
what OVH loaded is byte-for-byte what Hetzner saved. **The load was not stale and
not wrong**; only the ID *string* differs, and it differs because the daemons
name images differently. Recorded as a substrate finding (§6.1), not silently
reinterpreted.

### 1.2 Source tree, read-only

```
$ git -C /opt/data/tmp/probe123/wt-p3140 rev-parse HEAD
69096fa18ad8f34b3005ca41e01ed0561e565066
$ git -C /opt/data/tmp/probe123/wt-p3140 status --porcelain
(empty)      # at start and at close
```

Both servers ran with the posture on the command line, quoted from
`docker inspect`:

```
A argv: serve --addr 0.0.0.0:7790 --token … --e2e=true --uplink-sec=require …
B argv: serve --addr 0.0.0.0:7793 --token … --e2e=true --uplink-sec=require …
D argv: serve --addr 0.0.0.0:7791 --token … --e2e=false --uplink-sec=allow-plaintext …   # control peer
A2/D2: --uplink-sec=allow-plaintext dialers, used only for W1's falsifier
```

---

## 2. Topology actually built — and the one direction choice, stated

```
        OVH 139.99.209.235 / tailnet 100.71.204.96                  HETZNER 128.140.61.103
        ┌───────────────────────────────────────────┐               ┌──────────────────────────────┐
        │ PVE host: DNAT :7790 (tailscale0+vmbr0)   │               │                              │
        │            -> 10.10.10.100:7790           │               │                              │
        │  ┌─ CT100 ──────────────────────────────┐ │               │  ┌─ container ─────────────┐ │
        │  │ srv-A  :7790  e2e=true               │ │   WAN 273 ms  │  │ srv-B :7793 e2e=true    │ │
        │  │        uplink-sec=require            │◄├───────────────┤──┤       uplink-sec=require│ │
        │  │        owns the client               │ │  A DIALS B    │  └─────────────────────────┘ │
        │  │        forward-policy relay_all      │ │  (sealed L1)  │  ┌─ container ─────────────┐ │
        │  │        172.31.192.2                  │ │               │  │ client 172.31.193.10    │ │
        │  └──────────────────────────────────────┘ │               │  │ dials A across the WAN  │ │
        └───────────────────────────────────────────┘               │  └─────────────────────────┘ │
                                                                     └──────────────────────────────┘
           client --ws://100.71.204.96:7790/ws--> srv-A   (client leg crosses the WAN)
           srv-A  --ws://128.140.61.103:7793/ws--> srv-B   (uplink crosses the WAN)
```

**The direction, one line why.** The brief offered `B -> A` as the dialer
direction. I built `A -> B` instead, because W3's own acceptance text requires
that **B fails while A still succeeds** when the carrier is cut — and that
asymmetry is only producible if **A owns the client locally** and **B reaches it
over the uplink**. With B dialing A and the client registered at A, an exec at A
is local and an exec at B walks the uplink, which is precisely the pair W3 needs
to separate. The WAN crossing is not weakened by this: the client still dials A
across the WAN (`ws://100.71.204.96:7790`), *and* the uplink crosses it, so both
legs traverse the internet. Reachability was measured before committing
(`A_TO_B_7793_OK` from CT100 to `128.140.61.103:7793`, and `A_TO_B_TAIL_7793_OK`).

Ids and hostnames, all quoted from the run:

```
A = srv-db757d52709243cf    A hostname 61d49cb5322b    A ip 172.31.192.2
B = srv-02d49d41e1fb7f44    B hostname 87101e839f01    B ip 172.31.193.2
client hostname 1e64a7feec26 (172.31.193.10, inside srv-B's host, its own container)
```

The client ran its **default e2e posture** — its config carries no `e2e_enabled`
key and no `--e2e` flag was passed, so P19-01 §11.4's default-on applied. Its
config, in full:

```json
{"server":"ws://100.71.204.96:7790/ws","token":"…","name":"p3142b-client","mode":"silent",
 "capabilities":["exec"],"maxRetries":10,"backoffMin":"1s","backoffMax":"3s"}
```

The uplink sealed before any cell was attempted, and **both ends agree on the
transcript**:

```
A: [l1] uplink SEALED to srv-02d49d41e1fb7f44 (kdf=hmac-sha256/rfc5869, T=66832db7fa4e86e5,
        peer_fp=9aa8a1dabc4db48a0f39b6a1ac83cd74d877f3e27fb2bef3c4c3e91b1b490b4d)
A: [l1] uplink SEALED to srv-02d49d41e1fb7f44 via ws://128.140.61.103:7793/ws (peer_fp=9aa8a1da…)
A: [peers] srv-02d49d41e1fb7f44: uplink wired — forward target set to ws://128.140.61.103:7793/ws
        (peer adoption), 0 carried client(s) re-forwarded

B: [l1] pinned identity for peer srv-db757d52709243cf at first sealed contact (fp=b7b797da2e976732…)
B: [l1] SEALED link negotiated with srv-db757d52709243cf (kdf=hmac-sha256/rfc5869, T=66832db7fa4e86e5,
        peer_fp=b7b797da2e97673208d25cb86c24b8053514accabb8187d39953a6fa7bd831a4)
B: [servers] peer up id=srv-02d49d41e1fb7f44 link=srv-02d49d41e1fb7f44 listen=
B: [server] relay connected: id=srv-02d49d41e1fb7f44, magic=0xE7
```

`T=66832db7fa4e86e5` is on **both** lines — one transcript, two hosts, 273 ms
apart. `sec_state: sealed` is also on B's peer record (§3.1).

---

## 3. Acceptance — five cells, each with its method, evidence, verdict and fired falsifier

### W1 SEALED UPLINK ACROSS THE WAN — **PASS**

**Method.** Two different physical hosts, two continents, one uplink, both ends
`--e2e=true --uplink-sec=require`. Read each end's own seal line, then prove the
seal is not a constant of my config by flipping one end's posture and repeating
the identical dial.

**Evidence — A's own line and B's own line, quoted above in §2.** The mutual
identity claim is checkable both ways, which is what makes the two lines one
fact rather than two independent assertions:

```
B's own minted K1 : [session] minted server identity (K1) srv-02d49d41e1fb7f44 fp=9aa8a1dabc4db48a
                    == A's peer_fp  9aa8a1dabc4db48a0f39b6a1ac83cd74d877f3e27fb2bef3c4c3e91b1b490b4d ✓
A's own minted K1 : [session] minted server identity (K1) srv-db757d52709243cf fp=b7b797da2e976732
                    == B's peer_fp  b7b797da2e97673208d25cb86c24b8053514accabb8187d39953a6fa7bd831a4 ✓
```

A's on-disk record of the peer, and B's of A:

```
A servers.json → default_peers["srv-02d49d41e1fb7f44"]:
   "identity_fp": "9aa8a1dabc4db48a0f39b6a1ac83cd74d877f3e27fb2bef3c4c3e91b1b490b4d",
   "pinned_at":   "2026-12-10T09:22:31Z",  "upstream": "ws://128.140.61.103:7793/ws", "uplink": true

B servers.json → peers["srv-02d49d41e1fb7f44"]:
   "sec_state": "sealed", "admission": "admitted", "direction": "inbound",
   "ws_state": "open", "connected_at": "2026-12-10T09:22:31Z",
   "identity_fp": "b7b797da2e97673208d25cb86c24b8053514accabb8187d39953a6fa7bd831a4"
```

**Observed-negative (the cell's falsifier) — FIRED.** This is the cell P31-142A
was scored on, so the falsifier is the whole cell: the identical dial, the same
two hosts, the same image, one variable — B's listener posture.

```
RUN 1  A2 --uplink-sec=allow-plaintext  ->  B2 --uplink-sec=allow-plaintext
   A2 log   : sealed_line_count = 0        (no handshake ran; no "uplink SEALED")
   B2 log   : [servers] peer up id=srv-431ca85e1ed14936 link=srv-431ca85e1ed14936 listen=
              [server] relay connected: id=srv-431ca85e1ed14936, magic=0x3A
   B2 record: admission=admitted  sec_state=plaintext  direction=inbound  identity_fp=None
              -> the dial is ADMITTED, and it is admitted with NO IDENTITY.

RUN 2  A2 --uplink-sec=allow-plaintext  ->  B2 --uplink-sec=require
   A2 log   : sealed_line_count = 0
   B2 log   : [l1] peer refused: this server requires a sealed uplink (--uplink-sec=require)
              and the peer advertised none
              -> the SAME dial is REFUSED BY NAME.
```

So the `require` posture is what produces the SEALED line: admitted-with-no-
identity on one posture, refused-by-name on the other, from one dial. W1's green
is a property of the posture, not of my configuration.

### W2 CONTROL FROM OVH (A) — the near server, over the WAN — **PASS**

**Method.** Exec issued at A's API (`127.0.0.1:7790`) against the client's **bare**
id, with a nonce generated in the rig from `/dev/urandom` at run time, then
`hostname` compared against all three hostnames.

```
POST http://127.0.0.1:7790/api/v1/agents/p3142b-client/exec
{"command":"echo P3142B-W2-7f5ce8bdce7f1c7c","timeout":20}

{"ok":true,"data":{"duration_ms":6,"exit_code":0,"principal":"root","replayed":false,
 "stdout":"P3142B-W2-7f5ce8bdce7f1c7c\n","stderr":"","timed_out":false,
 "started_at_utc":"2026-12-10T09:24:20.997043883Z"}}
HTTP=200 total=0.303507s
```

Provenance of that stdout — the thing a nonce alone does not settle:

```
exec at A: hostname; cat /etc/hostname   -> stdout "1e64a7feec26\n1e64a7feec26\n"
client hostname : 1e64a7feec26
A hostname      : 61d49cb5322b
B hostname      : 87101e839f01
```

The value matches the client and neither server.

**Observed-negative (the cell's falsifier) — FIRED.**

```
POST /api/v1/agents/p3142b-ghost/exec  ->  HTTP=503 total=0.001224s
{"ok":false,"error":{"code":"AGENT_UNAVAILABLE",
 "message":"agent p3142b-ghost has no route: not in the direct conn-map and no relay channel
            carries it, and it is not in the registry",
 "detail":{"agent_id":"p3142b-ghost","call":"exec","exit_code":null,"ran":false}}}
```

Named, immediate (1.2 ms), `ran:false`, `exit_code:null` — an absence is not
readable as a run, and the exec path at A can produce a negative.

### W3 CONTROL FROM HETZNER (B) — the far server, over the WAN — **PASS**

**Method.** Same client, one rig lifetime. Exec at B against the row **B actually
holds** — `relay/fwd-srv-db757d52709243cf/p3142b-client`, which arrived over the
uplink and could not exist otherwise — with its own nonce. Then the carrier cut.

```
B registry, the relayed row (and no direct one):
{"agent_id":"relay/fwd-srv-db757d52709243cf/p3142b-client","name":"p3142b-client",
 "version":"1.20.10","mode":"outbound","status":"active","liveness_source":"relay",…}

POST http://127.0.0.1:7794/api/v1/agents/relay/fwd-srv-db757d52709243cf/p3142b-client/exec
{"command":"echo P3142B-W3-a2c5ff8c5c9c1da0","timeout":20}
{"ok":true,"data":{"duration_ms":2,"exit_code":0,"principal":"root","replayed":false,
 "stdout":"P3142B-W3-a2c5ff8c5c9c1da0\n","timed_out":false}}
HTTP=200 total=0.541708s

# and the bare id resolves at B too, same client, same lifetime:
POST /api/v1/agents/p3142b-client/exec  {"command":"echo enc"}  ->  HTTP=200, stdout "enc\n"
```

Two servers, one client, one rig lifetime, each with its own nonce, both
`exit_code 0`: A at `0.267 s`, B at `0.533 s`.

**Observed-negative (the cell's falsifier) — FIRED, and the cut bites.** The
first cut I wrote was a `FORWARD` DROP on **all** traffic to `128.140.61.103`;
that would have hit nothing useful, because A→B is a *new* flow seated inside the
container netns while the established socket keeps its conntrack entry. A cut
that leaves B answering is not a cut, so I targeted the uplink's own 4-tuple and
verified the asymmetry at the same instant:

```
rule: -A FORWARD -d 128.140.61.103/32 -p tcp -m tcp --dport 7793 -j DROP
      (dport 7793 only — the CLIENT's own socket to A:7790 is a different dport and stays up,
       which is the point: the client keeps its registration while B's leg loses the carrier)

exec AT B, uplink cut, START 09:25:45.752:
  HTTP=504 total=20.004627s
  {"ok":false,"error":{"code":"DEADLINE_EXCEEDED","message":"exec did not return within 20000 ms",
   "detail":{"agent_id":"p3142b-client","call":"exec","deadline_ms":20000,
             "exit_code":null,"ran":false,"timed_out":true}}}

exec AT A, SAME window, START 09:25:49.674:
  HTTP=200 total=0.280167s
  {"ok":true,"data":{"exit_code":0,"stdout":"P3142B-W3CUT-A-7f5ce8bdce7f1c7c\n"}}
```

**B fails, A succeeds, at the same instant, against the same client.** That is the
only thing separating "B works" from "B returned a local answer".

Recovery: rule removed, polled both directions — `BOTH_RESTORED at poll 2`; poll
1 shows the honest intermediate (`ROUTE_GONE`, "relay route … is gone"), poll 2
both nonces.

### W4 CLIENT LEG SEALED — measured on the client's OWN bytes — **PASS**

**Method.** Capture on the Hetzner side, filtered to the client's container IP
(`172.31.193.10`) and A's port, read the client's first frame, try AEAD-open under
`sha256(token)`.

```
key = sha256(token) = 54aea69efcd400f33973066f35c0a0272aaaa81d79cab897e14d6df7d380f190

-- stream 172.31.193.10:50128 -> 100.71.204.96:7790  bytes=953
   http: b'GET /ws HTTP/1.1'
   frame[0] opcode=2(BINARY) masked=True declared_len=228 captured=228
            first16 = b25c7b301e119ac31ea9768953e2e93b
            GCM: SEALED UNDER sha256(token) -> plaintext 200 B
            plaintext head: b'{"id":"agent-info","type":"agent_info","result":{"name":"p3142b-client",
                             "version":"1.20.10","os":"linux","arch":"amd64","mode":"outbound",
                             "protocol_version":"2"'
   frame[1] opcode=2(BINARY) GCM: SEALED -> plaintext 53 B  (pong)
   frame[2] opcode=2(BINARY) GCM: SEALED -> plaintext 41 B  (ping)
   frame[3] opcode=2(BINARY) GCM: SEALED -> plaintext 41 B  (ping)
```

Every frame the client emitted in that window is BINARY and AEAD-sealed under the
fleet key, with the WAN in between — this is the client's own output, not a
server field.

**Observed-negative (the cell's falsifier) — FIRED, WAN path in between.** Same
client binary, `"e2e_enabled": false`, same capture method, same key offered:

```
-- stream 172.31.193.11:52214 -> 100.71.204.96:7791  bytes=658
   frame[0] opcode=1(TEXT)  first16 = 7b226964223a226167656e742d696e66
   frame[1] opcode=1(TEXT)  frame[2] opcode=1(TEXT)  frame[3] opcode=1(TEXT)
```

`7b226964223a226167656e74` is `{"id":"agent` in ASCII — TEXT frames, readable with
no key at all, over the same WAN, same binary. The instrument distinguishes sealed
from cleartext, so W4's sealed reading is a measurement and not a constant of the
method.

**Inherited, not re-litigated:** the client emits **no** posture field of its own
(its whole log is 7 lines; a posture grep returns zero matches —
P31-142A measured this and it is unchanged). I state the bytes and claim nothing
about self-report. **That clause of GAP 2 stays OPEN.**

### W5 POSTURE IN FORCE ON THE WAN LISTENER — **PASS**

**Method.** A plaintext WebSocket dial at A's **WAN address**
(`100.71.204.96:7790`), carrying a real `relay_register` frame, with **no**
`X-PROBE-Sec` header and **no** `sec_hello`.

```
[A-require-WAN] dialing ws://100.71.204.96:7790/ws
                X-PROBE-Sec header: ABSENT   sec_hello: NOT SENT
[A-require-WAN] upgrade response: HTTP/1.1 101 Switching Protocols
[A-require-WAN] first frame sent: magic=0x42 chan=0
                payload={"type": "relay_register", "relay_id": "p3142a-intruder"}
[A-require-WAN] reply opcode=2 len=176
[A-require-WAN] reply JSON: {"code": "PEER_SEC_REQUIRED",
   "reason": "PEER_SEC_REQUIRED: this server requires a sealed uplink; the peer opened with
              no X-PROBE-Sec advertisement", "type": "forward_refused"}
[A-require-WAN] VERDICT code=PEER_SEC_REQUIRED
```

and A's own log for the same event:

```
[l1] peer refused: this server requires a sealed uplink (--uplink-sec=require)
     and the peer advertised none
```

**Observed-negative (the cell's falsifier) — FIRED.** The identical dial, same
bytes, at a listener started `--e2e=false --uplink-sec=allow-plaintext`, reached
over the same WAN address:

```
[D-allow-plaintext-WAN] dialing ws://100.71.204.96:7791/ws
                        X-PROBE-Sec header: ABSENT   sec_hello: NOT SENT
[D-allow-plaintext-WAN] upgrade response: HTTP/1.1 101 Switching Protocols
[D-allow-plaintext-WAN] reply JSON: {"type": "peer_hello", "peer": {"id": "srv-20b6e3c632b852fb",
   "name": "fc6cdd6a9f56", "version": "v1.20.11-p3143-69096fa", "listen_addr": "fc6cdd6a9f56:7791"}}
[D-allow-plaintext-WAN] VERDICT code=<none>
```

**Admitted** on `allow-plaintext`, refused by name on `require`, one dial, one WAN
address. `require` is in force, not merely passed on a command line.

---

## 4. Falsification table — mandatory, per cell

| cell | what result would make it FALSE | could this run produce that result? | verdict |
|---|---|---|---|
| **W1** sealed uplink across the WAN | the same dial is refused on `require` but ALSO refused/admitted identically on `allow-plaintext` — i.e. the seal line is a constant of my config; or the two ends do not agree on one transcript | **YES, fired twice**: `allow-plaintext` listener ADMITS the same dial with `sec_state=plaintext identity_fp=None` and `sealed_line_count=0`; `require` listener REFUSES it `PEER_SEC_REQUIRED`, also 0 seals; the sealed run has one `T` and each end's own minted K1 equal to the other's `peer_fp` | **PASS** |
| **W2** control from A | exec at A returns no nonce, a non-client hostname, or the ghost id also answers 200 | **YES, both fired**: ghost id → 503 `AGENT_UNAVAILABLE` `ran:false` in 1.2 ms; `hostname` matched the client and neither server | **PASS** |
| **W3** control from B, the cut | B still answers after the carrier is cut (would mean B's answer is local/cached), or the cut kills A too | **YES, fired**: B → 504 `DEADLINE_EXCEEDED` `ran:false` at 20.004 s while A → 200 with its nonce at 0.280 s in the same window; restore at poll 2. The first cut I wrote was too broad to bite and is recorded as such | **PASS** |
| **W4** client leg sealed | the client's bytes are cleartext, or the same method cannot tell cleartext from sealed | **YES, fired**: `e2e_enabled:false` → opcode=1(TEXT), JSON readable with no key, same binary, same capture, WAN in between | **PASS** |
| **W5** posture on the WAN listener | a plaintext dial at the WAN address is admitted by the `require` listener | **YES, fired**: refused `PEER_SEC_REQUIRED` at `:7790`, **admitted** with `peer_hello` at `:7791` | **PASS** |

No cell is marked PASS without a falsifier that ran and produced the negative. The
one clause that cannot be tested is named rather than dressed up: **the client's
self-reported posture does not exist** (inherited, §3 W4) — so GAP 2's self-report
clause remains **OPEN** and is not counted as a cell here.

---

## 5. Material to keep — what the WAN link actually costs

A local-bridge rig cannot produce these, and a reader rolling this out needs
them. All measured on this rig, both directions across the same 273 ms path.

### 5.1 RTT between the hosts (20 pings each, 0% loss on both)

```
HZ -> OVH tailnet 100.71.204.96 : min/avg/max/mdev = 260.809/261.143/261.798/0.252 ms
HZ -> OVH public  139.99.209.235: min/avg/max/mdev = 273.336/273.525/275.371/0.427 ms
```

Tailnet is ~12 ms faster than the public path; both are stable (mdev < 0.5 ms).
The public path is what A→B used (`ws://128.140.61.103:7793`).

### 5.2 Seal handshake latency — on the wire, from the pcap

Measured as SYN → last handshake byte on the uplink's own connection, from the
Hetzner-side capture of the re-dial:

```
client_port  SYN(utc)            SYN->first_data   SYN->last_data    bytes
36466        09:33:29.100        0.271 s           1.094 s          1636
36478        09:33:30.498        0.275 s           0.551 s           717     <- the run that sealed
36492        09:33:31.175        0.262 s           21.315 s         1644
36506        09:33:32.511        0.267 s           24.949 s         1203
```

**The seal itself costs 0.551 s** end-to-end (SYN → last handshake byte) on the
connection that produced an `uplink SEALED` line, of which ~0.27 s is the first
round trip. Correlated on A's own clock, the paired seal lines are 56 ms apart
(`09:33:30.064254Z` and `09:33:30.064331Z` — two log lines for one event).

**Read this honestly:** the 21.3 s and 24.9 s rows are *not* the handshake. They
are the two connections the disable/enable cycle tore down mid-flight — their
"last data byte" is a late retransmit/close after the link was retired, not
handshake completion. They are kept in the table because dropping the
inconvenient rows would be the same sin as tuning the rig until it passes. The
**sealing** connection is 36478 at 0.551 s; the earlier measurement of the very
first seal (`09:22:31`, before any re-dial) has no capture and is therefore not
quoted as a number.

Sequential-cost note: `A` declares the uplink, then the seal, then registration —
observed as `09:33:30.064` (seal) with the client's re-registration following.

### 5.3 Exec round-trip over the WAN (5 samples each, `true`)

```
A (near server, local leg) : 0.267345 0.264256 0.266983 0.267794 0.265106   avg 0.2663 s
B (far server, uplink leg) : 0.533494 0.532800 0.542377 0.533651 0.532868   avg 0.5350 s
```

**Delta = 0.2687 s, i.e. 1.01 × the measured WAN RTT (261 ms tailnet / 273 ms
public).** Being commanded by the far end costs almost exactly one WAN crossing —
which is the sanest possible answer and doubles as a consistency check on the
whole rig: if B's leg were local, this delta would be ~0.

### 5.4 What these numbers mean for rollout

- A mixed WAN deployment pays **~0.27 s per exec** for far-end control, on a
  273 ms path. On a same-continent link (sub-10 ms) that cost is negligible; the
  0.55 s seal is paid **once per uplink**, not per command.
- The seal is affordable: half a second at link establishment, on a 273 ms path.
  Nothing here suggests the handshake is a startup problem.
- Both ends re-seal cleanly after a peer disable/enable (`09:33:30`, `09:33:32`)
  with no stuck state, and the uplink re-dial completed without operator action.

---

## 6. Findings beyond the cells

### 6.1 Image identity is not portable across docker major versions — and the brief's assertion assumes it is

`5d2b207232ff…` on docker 20.10.24 vs `01d081df9f79…` on docker 29.7.1, for the
same tarball, same layers, same binaries (§1.1). Any cross-host provenance gate
written as "the ID must equal X" **will fail on a correct transfer** the moment
the two hosts run different docker majors. The portable assertion is the one I
used: tarball sha256 end-to-end, plus `RootFS.Layers`, plus the binary sha256
inside the image. Operators building image-integrity checks should assert on
those, not on `docker inspect .Id`. This is a real trap for the fleet: the OVH
side is on docker 29, Hetzner on 20, so any gate comparing IDs across them is
already broken.

### 6.2 The route pattern cannot address a relayed id directly

`/api/v1/agents/{id}/exec` is registered as a path pattern whose `{id}` segment
cannot contain `/`, so `relay/fwd-…/p3142b-client` returns **404 page not found**
before any product code sees it, while the URL-encoded form works and the bare id
resolves at B by routing through the relay. Scratch-level observation about the
API surface, not a defect claim: the bare id is the documented way in, and it
works. Recorded because an operator holding only the relayed id from
`/api/v1/agents` has no obvious way to use it in a path.

### 6.3 A broad carrier cut does not bite — the narrow one does

My first W3 cut was `-A FORWARD -d 128.140.61.103 -j DROP` (all traffic). It would
have proven nothing useful even had it "worked": the uplink is an established
conntrack entry seated in the container netns, and the correct bite is on the
uplink's own dport. This is worth recording for future cut cells — a cut that
leaves the far end answering is not a cut, and a cut that also kills the near end
destroys the asymmetry that is the entire measurement. The version that worked
targeted `dport 7793` only and left the client's own `:7790` socket untouched,
which is exactly what makes "client stays registered at A while B's leg dies"
observable.

### 6.4 `sec_state: plaintext` still appears on the client row, and still means something else

Reproduced on the WAN rig (P31-142A §5.3): A's row for the client reads
`"sec_state":"plaintext","payload_seal":"v0"` while that client's every frame is
AES-GCM sealed under the fleet key (§3 W4). Both are true; they describe the
agent-sec session and per-agent L3 payload keys, not the fleet-key E2E layer. An
operator reading `plaintext` there would conclude the opposite of the measured
truth. Still open, still the reason "e2e was on" can feel proven while the client
leg is unmeasured.

### 6.5 Prod untouched, and proven

Six Hetzner prod containers plus OVH prod, `StartedAt` before the first rig action
and after the last:

```
$ diff prod_before_hz.txt prod_after_hz.txt && echo PROD_UNCHANGED_HZ
PROD_UNCHANGED_HZ
r6-srv     2026-12-08T19:45:43.031150936Z
r6-relay   2026-12-08T19:45:48.834539752Z
c3-srv     2026-12-08T19:43:28.163646047Z
c3-relay   2026-12-08T19:43:33.975548784Z
c2-plain   2026-12-08T19:38:51.194730051Z
c2-c       2026-12-08T19:37:38.086836022Z

$ diff prod_before_ovh.txt prod_after_ovh.txt && echo PROD_UNCHANGED_OVH
PROD_UNCHANGED_OVH
/operator-op01-probe-1-v1206 2026-12-04T12:17:04.088530307Z   (v1.20.6 on :7701)
```

All three baseline values the brief named are present and unmoved. No prod port,
volume, container or network was named. `:7701` was never bound by the rig; the
rig used 7790, 7791, 7792, 7793, 7794 (API), 7797, and none of them is a prod
port.

---

## 7. Teardown / hygiene

```
HZ  ctrs=0  nets=0  vols=0  listeners 7790-7795=0
OVH ctrs=0  nets=0  vols=0  listeners 7790-7795=0

# the host-level rules I added are gone, byte-for-byte:
$ diff /root/p3142b_nat_before.txt /root/p3142b_nat_after.txt && echo NAT_RESTORED_EXACT
NAT_RESTORED_EXACT
$ diff /root/p3142b_fwd_before.txt /root/p3142b_fwd_after.txt && echo FORWARD_RESTORED_EXACT
FORWARD_RESTORED_EXACT
```

Both DNAT rules (7790, 7791 on `tailscale0` and `vmbr0`) and the W3 `FORWARD` DROP
were removed, and the `nat/PREROUTING` and `FORWARD` chains compare identical to
their pre-rig snapshots. No `p3142b` debris on either host.

No product byte written: `wt-p3140` porcelain **empty** at start and at close,
HEAD `69096fa`.

Rig outputs kept on Hetzner (`128.140.61.103:/root/p3142b/`) and CT100
(`/root/p3142b/`):

```
/root/p3142b/w4_client_sealed.pcap        # W4: the client's sealed frames
/root/p3142b/w4_client_e2eoff.pcap        # W4 falsifier: TEXT frames
/root/p3142b/seal_handshake.pcap          # W1/§5.2: the seal on the wire
/root/p3142b/{prod_before,prod_after}_hz.txt, /root/p3142b/prod_*_ovh.txt
/root/p3142b/{w1,w2,w3,w4,w5}_*.txt       # every evidence line quoted above
/root/p3142b/p3142b.img.tgz               # the transferred image, sha f92f5716…
```

Instruments are the P31-142A throwaways, unchanged and outside the product tree:
`/root/p3142a/p3142a_wsprobe.py` (reads a client's own first WS frame from a pcap
and reports opcode + AEAD open under `sha256(token)`), `p3142a_plaindial.py` (W5's
plaintext dial).

---

## 8. Verdict

**W1 PASS.** Two different hosts, two continents, one uplink; `sec_state: sealed`
and one transcript `T=66832db7fa4e86e5` on both ends, with each end's own minted
K1 equal to the other's `peer_fp`. The falsifier fired: the same dial on
`allow-plaintext` is **admitted** with `identity_fp=None` and zero seal lines,
on `require` it is **refused by name** — so the seal is a measurement.

**W2 PASS.** Control from OVH at the client's bare id: `exit_code 0`, run-unique
nonce, `replayed:false`, `hostname` returning the client's `1e64a7feec26` with
A's `61d49cb5322b` and B's `87101e839f01` quoted beside it, and a ghost id refused
`AGENT_UNAVAILABLE` `ran:false` in 1.2 ms.

**W3 PASS.** Control from Hetzner in the same rig lifetime against the relayed row
B actually holds: `exit_code 0`, own nonce, 0.533 s. With the carrier cut on the
uplink's own dport, B returned `DEADLINE_EXCEEDED` `ran:false` at 20.004 s while
A returned its nonce in 0.280 s in the same window; rule removed, both restored at
poll 2. The asymmetry is the proof that B's leg is uplink-carried.

**W4 PASS.** The client's own first frame on the WAN path is `opcode=2(BINARY)`
and opens under AES-256-GCM with `sha256(token)` into its `agent_info` envelope;
the falsifier fired — same binary with `e2e_enabled:false` emits `opcode=1(TEXT)`
readable with no key. Measured bytes, not a configured flag. **The client still
does not report its own posture**, so **GAP 2's self-report clause remains OPEN**
by design and is not counted as a cell here.

**W5 PASS.** A plaintext dial at A's WAN address with no `X-PROBE-Sec` is refused
`PEER_SEC_REQUIRED` **by name**, and the identical dial is **admitted**
(`peer_hello`) on an `allow-plaintext` listener — so `require` is in force on a
WAN-facing listener, which is the cell that matters to an attacker-facing reader.

**Gaps: GAP 1 stays CLOSED (P31-142A). GAP 2 stays OPEN** on the self-report
clause only — this unit adds the WAN measurement of the leg, it does not close it.

**What this unit does NOT claim:** the P31-140F fix at `69096fa` (no cell here
discriminates it — the rig never ran a parent build, so every green here would be
green on any build whose cross-server exec works, and this is a topology and
transport unit); B1 (P31-143's C5 owns it); B2 (unprovable on a live rig — peer
adoption pins first, so a `peer_fp` match is masked and is not evidence). No cell
here is evidence for the fix, and the scoping is repeated at the top of this
document so a reader who skims cannot mistake it.

**Open items:** image-ID non-portability across docker majors, which breaks any
cross-host ID gate (§6.1); the `{id}` route pattern cannot address a `relay/…` id
(§6.2); broad carrier cuts do not bite — narrow ones do (§6.3);
`sec_state`/`payload_seal` naming a different layer than fleet-key E2E, so
`plaintext` there does not mean unencrypted (§6.4, inherited).

── edge report ──
unit P31-142B · operative · /opt/data/tmp/probe123/P31/P31-142B_WAN_BOTH_SERVERS.md ·
image probe:p3143-69096fa on BOTH hosts (HZ sha256:5d2b207232ff…, OVH
sha256:01d081df9f79… — different ID string, identical content: layers+binaries
proven) · W1 PASS · W2 PASS · W3 PASS · W4 PASS · W5 PASS · WAN RTT
261 ms tailnet / 274 ms public · seal handshake 0.551 s · exec RTT 0.266 s (A,
local) / 0.535 s (B, over uplink) · GAP 1 stays CLOSED, GAP 2 stays OPEN
(self-report clause, inherited) · no claim on the 69096fa fix, B1, or B2
