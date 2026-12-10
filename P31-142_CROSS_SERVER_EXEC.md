# P31-142 — CROSS-SERVER EXEC over the sealed uplink

**unit:** P31-142
**owner:** operative = LIVE RIG (deployed and observed; no product code written)
**verdict_sha_of_head:** 69096fa18ad8f34b3005ca41e01ed0561e565066
**reviewed_by:** operative (self-measured — no second-party review)
**commit:** 95e1e26 (hermes_router repo; artefact + .sha256)
**verdict:** PASS on the LEG (E1–E5 met, live). NON-DISCRIMINATING for the P31-140F fix: all five cells also pass at the pre-fix parent e15c277. One brief defect found (the briefed direction cannot carry the leg).

---

## 0. Headline

The leg works, measured on the wire: a client registered behind srv-A, exec issued at
srv-B, that client's own stdout returned through the sealed uplink. E1–E5 all met with
the negatives behaving as negatives.

**But the five cells do not measure the fix.** I ran the identical script against the
pre-fix build `e15c277` and every cell produced the same verdict, byte-for-byte in
shape: sealed uplink, same registry rows, exit_code 0 with the nonce, same ghost
refusal, same fail-on-cut. This unit therefore certifies the FEATURE, not commit
69096fa. The one axis that did discriminate — sealed vs plaintext — I falsified
separately by running the fix image under `--uplink-sec=allow-plaintext`: E3 still
passed there with **zero** SEALED lines on the wire. That is the proof that E3 alone
never measured the seal, exactly the trap the brief named.

Two brief-level findings, both measured, both mine to report:

1. **The briefed topology cannot carry the leg.** With B declaring upstream to A
   (the brief's literal shape), exec at B for a client at A answers
   `AGENT_UNAVAILABLE` and B's registry is **empty** — the uplink carries B's clients
   UP to A, never A's clients down to B. Measured in §5.1. The working shape reverses
   the carrier: A dials B and forwards the client up.
2. **The brief's suggested E5 method (delete the peer record / stop A's uplink) does
   not sever the leg.** Measured: after `DELETE /api/v1/peers/<B>` at A the same nonce
   still returned HTTP 200. The peer-backend relay is not the socket that carries the
   channel. A control that passes on a live leg is not a control; §5.5 gives the valid
   cut.

---

## 1. Provenance of the image actually run

No `docker pull`. The image is the one P31-143 built from source at `69096fa`, reused,
and proven present and correct here:

```
$ docker images | grep -E 'probe +p3143'
probe    p3143-pre-e15c277   c3d6ffc2b27c   22 minutes ago   104MB
probe    p3143-69096fa       5d2b207232ff   31 minutes ago   104MB

$ docker image inspect probe:p3143-69096fa --format '{{.Id}}'
sha256:5d2b207232ff9843d0dc2fe22d6bfc92426f887d2412fc8aca487e15265c8918
$ docker image inspect probe:p3143-69096fa --format '{{index .Config.Labels "org.opencontainers.image.revision"}}'
69096fa18ad8f34b3005ca41e01ed0561e565066
$ docker image inspect probe:p3143-69096fa --format '{{.Created}}'
2026-12-09T23:28:38.053108611Z
$ docker image inspect probe:p3143-pre-e15c277 --format '{{.Id}}'
sha256:c3d6ffc2b27c7f58af816e3d185f5aab2821e721e2ea47601c19101f20982fa7
```

Not v1.20.10: `ghcr.io/falke-ai-circuit/probe:v1.20.10` is `sha256:2bc4df24fa19…`,
which differs from `5d2b207232ff` in the first 12 hex digits, and per P31-143
`git merge-base --is-ancestor 69096fa v1.20.10` is NO. **v1.20.10 was never run in
this rig.**

Source tree, read-only, clean at start and at close:

```
$ git -C /opt/data/tmp/probe123/wt-p3140 rev-parse HEAD
69096fa18ad8f34b3005ca41e01ed0561e565066
$ git -C /opt/data/tmp/probe123/wt-p3140 status --porcelain
(empty)     # at start and at close
```

Binary provenance is P31-143's, carried not re-derived: `/app/probe` inside this image
is `c9fe675b…`, built twice independently from a `git archive 69096fa` tree on two
machines with identical hash.

Both servers ran with the posture on the command line, quoted from `docker inspect`:

```
A argv: serve --addr 0.0.0.0:7870 --token … --e2e=true --uplink-sec=require …
B argv: serve --addr 0.0.0.0:7871 --token … --e2e=true --uplink-sec=require …
```

Both ends `require`. No `allow-plaintext` in the acceptance rig.

### Prod untouched

StartedAt of 16 prod containers, before the first rig action and after the last:

```
$ diff rig/prod_before.txt prod_after_FINAL.txt && echo PROD_UNCHANGED
PROD_UNCHANGED
```

(r6-c r6-relay r6-srv c3-c c3-relay c3-srv c2-plain c2-c c2-relay c2-srv
c123-innocent c123-relayed c123-plain c123-direct c123-relay c123-srv — all
2026-12-08T19:3x–19:4x, unchanged.)

Rig ports 7830–7875, own networks on 172.31.1[4-8]x.0/24, own volumes. No prod port,
volume or container named.

---

## 2. Topology actually built

```
   client --connect-->  srv-A  (owns the client, listener :7870, require)
                          |
                          |  A->B SEALED uplink  (A DIALS B; uplink:true at A;
                          |  forward-policy relay_all for the client)
                          v
                        srv-B  (listener :7871, require)  <== exec issued HERE

   plus a second uplink B->A, declared so that B's own peer record is the one
   that carries the pinned identity fingerprint of A (E1's briefed evidence).
```

A ids: `srv-c5a3ee22af23347f` (A) / `srv-3377f36b8d350376` (B).

Why the carrier runs A->B and not B->A: measured, §5.1. Direction is the whole
finding.

---

## 3. Acceptance

### E1 SEALED UPLINK ESTABLISHED — MET

Method: B's dialer-side seal lines, B's durable peer record read off disk, and A's
fingerprint derived **independently** from A's own key material (the file holds the
32-byte seed; `p3143_k1fp` computes `sha256(ed25519.NewKeyFromSeed(seed).Public())`).

B side, seal named with kdf, transcript and peer fingerprint:

```
2026/12/10 00:22:29 [l1] pinned identity for peer srv-c5a3ee22af23347f at first sealed contact (fp=2c477ef040306f32ff01ef4425bc6059a969da470d36081295cbed1c9b336c36)
2026/12/10 00:22:29 [l1] SEALED link negotiated with srv-c5a3ee22af23347f (kdf=hmac-sha256/rfc5869, T=a80e7c1fff0cb252, peer_fp=2c477ef0…36c36)
2026/12/10 00:22:30 [l1] uplink SEALED to srv-c5a3ee22af23347f (kdf=hmac-sha256/rfc5869, T=407a437df71b2b80, peer_fp=2c477ef0…36c36)
2026/12/10 00:22:30 [l1] uplink SEALED to srv-c5a3ee22af23347f via ws://p3142-fin-a:7870/ws (peer_fp=2c477ef0…36c36)
```

B's peer record, from `servers.json` on B's volume (the API view at `/api/v1/peers`
does not emit the observed pin — the observation lives in `peers[]`):

```
peers[srv-c5a3ee22af23347f]  identity_fp=2c477ef040306f32ff01ef4425bc6059a969da470d36081295cbed1c9b336c36  pinned_at=2026-12-10T00:22:29Z
default_peers[srv-c5a3ee22af23347f] identity_fp='2c477ef0…36c36' upstream=ws://p3142-fin-a:7870/ws
```

Independently derived from A's seed:

```
$ /root/p3143/k1fp a_seed.bin
2c477ef040306f32ff01ef4425bc6059a969da470d36081295cbed1c9b336c36
```

**MATCH.** And B's local record reports the link's security state as `sealed`, not
`connected`:

```
{"id": "srv-3377f36b8d350376", "sec_state": "sealed", "link_state": "connected", "role": "peer"}
```

Sealed and not merely connected: `sec_state` is derived from what the link carried
(§5.1's exchange completing on the live socket), not from the socket being open; and
the discriminating control is §5.4, where the same cells run under `allow-plaintext`
and produce **zero** SEALED lines and no `sec_state=sealed`. A plaintext link cannot
produce a `peer_fp` at all.

**Carried limitation, not claimed:** this pin match is consistent with peer-link
ADOPTION pinning the identity first (`l1_pin.go`, `pinPeerIdentity` never overwrites;
`pinned_at` = the adoption instant). It is **not** evidence for B2's dialer-side pin
callback, which P31-143 recorded as unprovable on a live rig. I do not claim B2.

### E2 CLIENT REGISTERS AT A — MET (and, alone, worth nothing)

A's registry row, quoted:

```
agent_id: p3142-client   status: active   liveness_source: ws
capabilities: ["exec","exec.system"]   dispatchable: true
connected_at: 2026-12-10T00:22:21Z   last_heartbeat: 2026-12-10T00:22:40Z
```

Per the brief this cell is not proof, and the rig demonstrates why: after A applied
`relay_all`, B's registry shows the same client as a **relayed** row that could only
have arrived over the uplink —

```
agent_id: relay/fwd-srv-c5a3ee22af23347f/p3142-client   status: active
liveness_source: relay   via: fwd-srv-c5a3ee22af23347f
```

— and §5.1 shows a rig where B lists nothing at all while A lists the client, which
is the honest contrast: registration at A plus a relay row at B is still not the leg.

### E3 THE LEG — MET

Request at B, nonce generated at run time:

```
POST http://127.0.0.1:7871/api/v1/agents/p3142-client/exec
{"command":"echo P3142-ee6bff66c54daa01","timeout":20}
```

Response at B:

```
{"ok":true,"data":{"duration_ms":1,"exit_code":0,"principal":"root","replayed":false,
 "stdout":"P3142-ee6bff66c54daa01\n","stderr":"","timed_out":false,
 "started_at_utc":"2026-12-10T00:22:47.75957714Z"}}
HTTP=200
```

A nonce cannot be cached or replayed: it did not exist before this run, and the
`replayed` field is `false`.

**Independent confirmation that the stdout came from the CLIENT's filesystem and not
from B's**, which is the thing the nonce alone does not settle:

```
exec at B: {"command":"hostname; cat /etc/hostname"}  ->  stdout "d46f9554ddb1\nd46f9554ddb1\n"
client container hostname: d46f9554ddb1
B container hostname     : 07398f857895
```

B executed the command on the client's machine and returned the client's own
hostname. That is the leg.

### E4 NEGATIVE CONTROL — id that does not exist — MET

```
POST /api/v1/agents/p3142-ghost/exec  ->  HTTP 503
{"ok":false,"error":{"code":"AGENT_UNAVAILABLE",
 "message":"agent p3142-ghost has no route: not in the direct conn-map and no relay channel carries it, and it is not in the registry",
 "detail":{"agent_id":"p3142-ghost","ran":false,"exit_code":null}}}
```

Named, immediate, no hang, no silent success. `exit_code` is `null`, not `0` — an
absence cannot be read as a run.

### E5 NEGATIVE CONTROL ON THE LEG — MET, with the brief's method replaced

**5.5a — the brief's suggested method does not work.** Stopping the uplink by
deleting A's peer record left the leg answering:

```
DELETE /api/v1/peers/srv-3377f36b8d350376  ->  HTTP=204
same exec, same nonce, at B                ->  HTTP=200  stdout "P3142-ee6bff66c54daa01\n"
```

Reason, from A's own log: the delete retires the peer-backend RELAY, while the
channel travels on the forwarder's own socket, which stayed up. **A control that
still passes on a live leg measures nothing** — recorded here rather than used.

**5.5b — the valid cut: sever only the carrier.** A host iptables rule drops A→B
inside `DOCKER-USER`; B's published API port keeps serving because host traffic is
DNAT'd in `nat/OUTPUT` and never matches, and the client↔A socket is untouched.

```
-A DOCKER-USER -s 172.31.180.2/32 -d 172.31.180.3/32 -j DROP
```

Both APIs provably alive at the moment of the re-issue, and the client still
registered at A:

```
B health: {"ok":true,"data":{"active_agents":2, …}}
A health: {"ok":true,"data":{"active_agents":2, …}}
client still connected to A: 1
```

The SAME exec, SAME nonce, uplink dropped:

```
curl: (28) Operation timed out after 20000 milliseconds with 0 bytes received
HTTP=000
```

…and once the link's own liveness teardown completes, a named refusal:

```
HTTP=503 {"ok":false,"error":{"code":"ROUTE_GONE",
 "message":"agent p3142-client has no route: not in the direct conn-map and no relay channel carries it"}}
```

**Recovery, same nonce, after removing the rule:** `RESTORED at poll 2`

```
{"ok":true,"data":{"exit_code":0,"stdout":"P3142-ee6bff66c54daa01\n"}}   HTTP=200
```

with the seal re-negotiated (`[l1] uplink SEALED to srv-3377f36b8d350376 … T=c8ed509630a750a7`).

So: leg up → leg down when and only when the uplink is cut → leg back when it is
restored. E3 crossed the uplink.

---

## 4. Falsification — mandatory, and the reason this verdict is scoped

Every cell was re-run against the **pre-fix** build `e15c277` with the identical
script (`p3142_final.sh`, label `finp`, same ports shifted, same postures), and one
extra rig ran the fix image under `allow-plaintext`.

| cell | fix 69096fa | pre-fix e15c277 | discriminates the FIX? | discriminates *anything*? |
|---|---|---|---|---|
| E1 sealed uplink + pin | PASS, fp MATCH | PASS, fp MATCH (seal lines identical in shape) | **NO** | YES vs `allow-plaintext`: 0 SEALED, no `sec_state` |
| E2 client registered at A, relayed row at B | PASS | PASS | **NO** | vs §5.1 (B lists nothing) — weak |
| E3 leg: exit 0 + nonce + client hostname | PASS `P3142-ee6b…` | PASS `P3142-9cc9d3e5dadb7eba` | **NO** | YES vs E5b (times out) and vs ghost id (503) |
| E4 ghost id | PASS, 503 `AGENT_UNAVAILABLE` | PASS, 503, same wording | **NO** | it *is* the control |
| E5 cut → fail → restore | PASS | PASS | **NO** | the control that makes E3 mean anything |

**Not one of the five cells separates 69096fa from e15c277.** Why: the fix gates the
forwarder's OUTBOUND dial on the posture and invokes the pin callback; with a
readable K1 both builds seal correctly and both carry a channel, so a rig built on
"readable K1 + both require" is a rig in which the fix and its parent are
behaviourally identical. P31-143 already found this class of defect in its own
briefed cells and measured the discriminating shape (corrupt-K1-after-adoption,
`C5`), which is why this unit does not re-derive B1.

### The falsification that DID bite — E3 without the seal

Fix image, both servers `--uplink-sec=allow-plaintext`, otherwise identical:

```
$ grep -c SEALED plain3.log
0
E3: {"ok":true,"data":{"exit_code":0,"stdout":"P3142-5399144a6c31dc03\n"}}   HTTP=200
```

A full cross-server exec succeeded with **zero** sealing on the wire. Therefore
**E3 does not measure the seal** — it measures routing. The seal is measured by E1's
`sec_state=sealed` + `peer_fp`, and by that control's absence. Any future brief that
offers E3 as evidence of a sealed path is certifying a property it never tested.

### What I am NOT claiming

- **Not** a PASS for the fix at 69096fa. These cells would have certified e15c277.
- **Not** B2. The pin match is consistent with adoption; P31-143's carried
  limitation stands untouched.
- **Not** B1. P31-143's C5 owns it.

What *is* established: the cross-server exec leg over a sealed uplink works
end-to-end on 69096fa, and it is genuinely uplink-carried (§5.5b). That is the
feature the third leg asked for, and it is real.

---

## 5. Findings beyond the cells

### 5.1 The briefed direction cannot carry the leg (brief defect, measured)

The brief's literal topology — B's upstream declared to A — was built first
(`p3142_phase1.sh`, ports 7830/7831):

```
B POST /api/v1/peers {"id":"<A>","upstream":"ws://p3142-a:7830/ws","uplink":true} -> HTTP=201
exec at B for p3142-client -> HTTP=503 AGENT_UNAVAILABLE
   "agent p3142-client has no route: not in the direct conn-map and no relay channel carries it, and it is not in the registry"
B registry filtered for p3142: []
```

A's log shows the seal (E1 would have "passed") and B's record says
`link_state: connected` — so a rig built to the brief's letter produces a **sealed,
connected uplink, a registered client at A, and no leg**, while looking healthy. The
uplink's data direction is B's clients UP to A; a client at A is never carried down
to B. The carrier must be the A→B direction (§2). If a future brief wants B to reach
A's client, it must say A dials B.

### 5.2 `POST /api/v1/peers` without `upstream` is refused, as the brief required

```
{"ok":false,"error":{"code":"PEER_UPSTREAM_INVALID","message":"upstream must be a ws:// or wss:// URL"}}   HTTP=400
```

### 5.3 Identity-store race, observed live (open item)

One handshake on A was refused while a sibling mint was in flight:

```
2026/12/10 00:22:29 [l1] handshake REFUSED: PEER_ADMITTED_DENIED: server identity:
  session: server identity store unusable: chmod /data/runtime/server_identity.key.tmp:
  chmod /data/runtime/server_identity.key.tmp: no such file or directory
```

The handshake then succeeded on the same second (`uplink SEALED … T=a80e7c1fff0cb252`),
so it is self-healing, but the `.tmp` path is shared and the failure surfaces as
`PEER_ADMITTED_DENIED` — the wording an operator reads as "the peer refused me", when
the fault is local. Not in this unit's scope to fix; recorded because a concurrent
mint can turn a healthy link into a security-looking refusal.

### 5.4 Stale registry row after the carrier died

With the uplink cut and the leg dead (HTTP 000 then `ROUTE_GONE`), B still listed the
client `status: active, via: fwd-srv-c5a3ee22af23347f`. Liveness lag from the relay
row, not a routing lie — the exec correctly refused — but a reader of the registry
alone would have called that agent healthy while its leg was gone.

### 5.5 Code/wording mismatch on the swept route

After the tombstone window the refusal carries `code: ROUTE_GONE` with the *absence*
message ("not in the direct conn-map and no relay channel carries it"), whereas the
parent rig's equivalent case produced the route-naming message ("relay route for
agent … is gone: link … channel 1 closed, nothing was sent", §5.5 in `rel12.log`).
Same code, two different wordings, only one of which names the dead link. Low
severity, operator-facing.

---

## 6. Teardown / hygiene

```
nets: 0    vols: 0    ctrs: 0
iptables -S DOCKER-USER:
-N DOCKER-USER
-A DOCKER-USER -j RETURN          # no rig rule survives
PROD_UNCHANGED                    # 16 prod containers, StartedAt diff empty
```

Ports 7830–7875 released. No product byte written: `wt-p3140` porcelain empty at
start and at close, HEAD `69096fa`.

Rig outputs kept on the VPS (Hetzner 128.140.61.103), per run:

```
/root/p3142/rig/        # phase 1: the brief-literal direction (§5.1)
/root/p3142/fix/        # first fix pass (E5a non-discriminating, discovered here)
/root/p3142/fix2/       # disconnect-based cut (invalid: killed B's API)
/root/p3142/fix3/       # first VALID cut (iptables DROP)
/root/p3142/mutual/     # both uplinks declared, brief's letter + the leg
/root/p3142/fin/        # ** THE ACCEPTANCE RUN, image 69096fa **
/root/p3142/finp/       # ** same cells, pre-fix e15c277 **
/root/p3142/plain3/     # fix image under allow-plaintext (§4 falsification)
/root/p3142/rel12/      # fix-image 2nd pass + parent cross-check
```

Scripts: `/root/p3142_final.sh` (parameterised: image, label, A posture, B posture),
`/root/p3142_phase1.sh`, `/root/p3142_phase2.sh`, `/root/p3142_phase3.sh`,
`/root/p3142_phase4.sh`, `/root/p3142_phase5.sh`.

---

## 7. Verdict

**PASS on the leg.** E1–E5 met, measured live on `69096fa`, with the negatives doing
real work: the leg fails when the carrier is cut (times out, then `ROUTE_GONE`), fails
for an id that does not exist (`AGENT_UNAVAILABLE`), and returns when the carrier is
restored — same nonce throughout. Stdout provenance is doubly anchored: a run-time
nonce, and the client's own hostname returned from a command executed at B.

**NON-DISCRIMINATING for the fix.** All five cells also pass on the pre-fix parent
`e15c277`. This unit must not be cited as evidence that 69096fa is correct; it is
evidence that cross-server exec over a sealed uplink works. The fix's own
discriminating cell remains P31-143's C5.

**Brief defects (2), both measured, both mine:** the briefed direction cannot carry
the leg (§5.1) and the briefed E5 method does not sever it (§5.5a). Both are rig
defects, not product defects.

**Open items:** the identity-store `.tmp` race surfacing as `PEER_ADMITTED_DENIED`
(§5.3); the stale `active` registry row after carrier loss (§5.4); the two wordings
under `ROUTE_GONE` (§5.5).
