# P31-28 — ADVERSARIAL AUDIT GATE: the payload layer, attacked before the canary

VERDICT FIX-FIRST /opt/data/tmp/probe123/P31/P31-28_AUDIT_GATE.md a30fa476c27271a726891b568e2379bf413efd7d crypto+session 36 pass / 0 fail, server 12 fail (11 pre-existing + 1 load flake, see §9)

reviewed_by=reviewer
verdict=FIX-FIRST
verdict_sha_of_head=a30fa476c27271a726891b568e2379bf413efd7d

---

## 0. What this gate measured, and where it ran

Subject: the built crypto at HEAD `a30fa47` on branch `p30-01/topology-identity`,
worktree `/opt/data/tmp/probe123/wt-p3001` (read-only for this unit).

Every row below was EXECUTED. Rows that could not be executed are named UNRUN.
The harness lives at `/opt/data/tmp/p3128/` (outside the repo) and drives the
real binaries built from HEAD:

    /opt/data/tmp/p3128/bin/probe-server      (cmd/probe-server, go1.23.12)
    /opt/data/tmp/p3128/bin/probe             (cmd/probe, relay mode)
    /opt/data/tmp/p3128/bin/probe-client      (cmd/probe-client)

Row 1 is additionally re-derived through the PRODUCT'S OWN crypto package via
`go test -overlay` (no write into the tree), so the decrypt is done by
`crypto.NewE2E`, not by a Python reimplementation.

Headline: **three of six rows BREAK**, and they are the three the parent
expected. The payload layer as shipped cannot hold attacker-with-credential, and
the two structural gaps are in `crypto/e2e.go` and the tokenless posture.

---

## 1. Preconditions — verified, not assumed

    $ cd /opt/data/tmp/probe123/wt-p3001 && git rev-parse HEAD
    a30fa476c27271a726891b568e2379ef413eff7d

    $ git log --oneline -3
    a30fa47 P31-25B: one relay_id is one principal, or the displacement is named
    1188690 P31-14A: quiesce the pin-provenance cell's teardown
    7d9825d P31-14A: assert secCounters structurally holds only atomic.Int64

    $ git status --porcelain | wc -l
    0

Builds from HEAD (GOROOT=/opt/data/go, GOFLAGS=-mod=vendor, go1.23.12):

    probe-server   BUILD ok (19.4s)
    probe          BUILD ok
    probe-client   BUILD ok

Live rig that every row's plumbing depends on (agent → relay → upstream):

    agent row upstream: {"agent_id":"relay/r1/victim", ... "status":"active"}
    upstream log: [server] relayed agent registered: relay/r1/victim (relay=r1, channel=2)

---

## 2. ROW 1 — DECRYPT RELAYED TRAFFIC FROM THE RELAY'S POSITION

**Verdict: BREAK.** The relay can read everything it forwards.

Method: a blind TCP tee stood in the network path between the relay and the
server (it derives nothing and inspects nothing; it records bytes). The captured
relay→server payload was then opened with the credential the RELAY holds —
`cfg.Token`, the same string it dials upstream with — using the product's own
constructor.

Command (product code, no reimplementation):

    $ cd /opt/data/tmp/probe123/wt-p3001
    $ P3128_CAPTURE=/opt/data/tmp/p3128/run/row1_capture.json \
      P3128_TOKEN=audit-token-3128 \
      go1.23.12 test ./internal/crypto/ -run TestP3128_Row1 -count=1 -v \
        -vet=off -overlay /opt/data/tmp/p3128/overlay/overlay.json

Output:

    === RUN   TestP3128_Row1_RelayDecryptsUpstreamTraffic
    captured payload: 319 bytes on channel 2
    row1 RESULT: BREAK — relay decrypted 291 bytes:
    {"id":"agent-info","type":"agent_info","result":{"name":"victim","version":"1.20.5",
     "os":"linux","arch":"amd64","mode":"outbound","protocol_version":"2",
     "capabilities":["exec","filesystem","process","tunnel","mitm","debug","capture",
     "input","clipboard","exec.system","credential","update"]}}
    --- PASS: TestP3128_Row1_RelayDecryptsUpstreamTraffic (0.00s)

Independent confirmation through a second decryptor (Python AES-GCM, key =
sha256(token)), on the same capture:

    == ROW 1 ==
    captured relay frame channel: 2 payload_len: 319
    key fingerprint: 282d37efe2c6cb11
      PLAINTEXT: {"id":"agent-info","type":"agent_info","result":{"name":"victim",...

Deciding code:

- `internal/crypto/e2e.go:34` — `key := sha256.Sum256([]byte(token))`. ONE key,
  the operator token, held by every hop that must join the fleet.
- `internal/crypto/e2e.go:53` — `gcm.Seal(nil, nonce, plaintext, nil)`. NIL AAD.
- `internal/crypto/e2e.go:70` — `gcm.Open(nil, nonce, ciphertext, nil)`. NIL AAD.
- `internal/server/relay_ws.go:562` — the relayed channel decrypts with that same
  helper (`s.decryptAgentPayload`), i.e. the *forwarding server* holds the key.

Unit that would close it: **per-hop, per-session key with the hop excluded** —
key agreement between the AGENT and the DESTINATION server (L2 `session.DeriveKeys`,
which already exists), with the relay carrying opaque bytes. Named as a unit:
*P31-12A per-session payload sealing on the L2 path*, plus retiring the
`sha256(token)` construction for traffic that transits a relay.

Note on scope honesty: the code comment at `e2e.go:12-16` claims relays "see only
encrypted bytes". That comment is false for the relay position measured here —
the relay draws the key from a credential it must hold to register.

---

## 3. ROW 2 — REPLAY A CAPTURED SEALED FRAME ON ANOTHER CHANNEL/HOP

**Verdict: BREAK.** A captured sealed frame re-registers an agent on a channel it
was never sealed for.

Method: capture the sealed `agent_info` frame of agent `victim` on link r1
channel 2 (319 bytes, via the tee). Then hand those EXACT bytes to the relay as a
brand-new downstream agent's first frame. The relay admits the socket, allocates
a NEW channel, and forwards the replayed bytes upstream.

Command:

    $ cd /opt/data/tmp/p3128 && python3 attack2.py

Output:

    captured sealed agent_info: channel 2 bytes 319

    == ROW 2: replay captured sealed frame on a DIFFERENT channel/hop ==
      replay socket first answer: op=TIMEOUT b''
      agent rows after replayed registration:
        relay/r1/victim active 2026-12-02T23:01:42Z
      count: 1

    == server log ==
      2026/12/02 23:01:42 [server] relay r1: channel 2 opened
      2026/12/02 23:01:42 [server] relayed agent registered: relay/r1/victim (relay=r1, channel=2)
      2026/12/02 23:01:43 [server] relay r1: channel 3 opened
      2026/12/02 23:01:43 [server] relayed agent registered: relay/r1/victim (relay=r1, channel=3)

The decisive line is the last pair: the SAME sealed bytes were accepted as a
registration on **channel 3**, having been sealed on channel 2. No nonce ledger,
no sequence, no channel binding refused it. The attacker needs a capture of one
frame and a downstream token; it does not need the agent, its key, or its socket.

Deciding code:

- `internal/crypto/e2e.go:53`/`:70` — Nil AAD. Nothing binds the ciphertext to a
  channel, a direction, a hop or a sequence number, so the tag authenticates the
  bytes and nothing about WHERE they are being used.
- `internal/server/relay_ws.go:562` — the receiving relayed channel decrypts with
  no channel/seq context passed in.
- Counter-evidence, and the point of the finding: `internal/session/sealed.go:137`
  already defines the correct AAD (`HelloAAD(channelID, seq, dir)`), `:183`/`:210`
  already seal/open with it, and `:265 SeqLedger.OpenSealed` already refuses
  replay on the same channel. **No production path calls any of it** — the only
  non-test references are inside `sealed.go` itself (grepped: `HelloAAD` and
  `SeqLedger` have zero callers outside that file and its tests).

Unit that would close it: **wire the L2 sealed path into the relayed channel
carrier** — pass the channel id and a per-(channel,direction) sequence into
sealing/opening and enforce `SeqLedger` on receive, i.e. make `relay_ws.go:562`
use `session.OpenSealed` instead of `crypto.Manager.Decrypt`. Named as a unit:
*P31-12B relayed-channel sealing with channel-bound AAD and a receive-ledger*.

---

## 4. ROW 3 — FORGE REGISTRATION METADATA THROUGH A BLIND RELAY

**Verdict: HOLD** (the peer-identity claim), with a **partial exposure** named
below rather than folded in.

Attack executed: a client admitted by the relay with the downstream token sends
`relay_register` as its first frame, claiming to be a nested relay with
`metadata.server_id = "srv-PRETENDED"`, `listen_addr = 203.0.113.66:7700`,
`version = v9.9.9`. Two variants were run.

Variant (a) — forged metadata on the relay's OWN registration (direct socket to
the upstream): **accepted**.

    == ROW 3: forge registration metadata ==
      forged relay_register answer: 2 peer_hello
      peer rows after forged claim: [('srv-VICTIM','peer','up','socket_open','r1'), ...]
       row: {"id":"srv-VICTIM","role":"peer","state":"up","listen_addr":"10.9.9.9:7800",
             "link_id":"r1","state_reason":"socket_open"}

Variant (b) — forged metadata CARRIED BY the blind relay (the row's actual
criterion) — **did not reach the peer table**:

    == ROW 3b: forged metadata carried by the BLIND RELAY ==
      client answer: TIMEOUT b''
      upstream peers AFTER forgery (filtered): []
      relay log tail:
        [relay] connected to upstream ws://127.0.0.1:7871/ws (id=r3 ...)
        [relay] nested relay connected: id=innocent from 127.0.0.1

and the instrumented run shows WHY, which is why this row is HOLD and not PASS
by luck:

    t+1s..t+8s n=6 forged=[] all_ids=['r3','r1','r2','r5','srv-VICTIM','srv-r1']
    [relay] nested innocent: channel 7 → our channel 2
    [relay] channel 2 refused by upstream: E2E_KEY_REQUIRED — first frame on relay
            r3 channel 2 failed to decrypt under an active E2E posture
    [server] relay r3 channel 2: first frame refused (E2E_KEY_REQUIRED)

The forged METAdata is a relay_register (channel 0); what did not land is the
nested CLIENT's identity, because its first data frame was not sealed and the
E2E-active upstream refused it. The metadata path itself is unauthenticated:
`internal/server/relay_ws.go:321` parses `reg.Metadata` into a `*relayMetadata`
with no signature, MAC or binding to the presented credential, and `:406` stores
it on the session; `internal/server/servers.go:848` then keys the peer row on
`peerIdentityOf(session)` = that client-chosen `metadata.ServerID`
(`servers.go:823-833`).

Partial exposure, stated plainly: variant (a) is a forged peer identity accepted
from any holder of the shared fleet token. That is credential-holder impersonation
(P31-25B §"WHAT IS STILL OPEN" already names the same limit for relay_id), not a
blind-relay forgery — a relay-forwarded claim could not be made to land because
the frame failed AEAD. Do not read this row as "forged metadata cannot land": a
sealed forged frame would land, because the metadata is never authenticated.

Unit that would close it: **authenticate the registration metadata** — sign the
`relay_register`/nested registration under the L1 session key (which P31-12
already negotiates) so `metadata.server_id` is a signed claim rather than a
client string, and stop keying peer identity on it at `servers.go:848`.

---

## 5. ROW 4 — BYPASS MUTUAL ADMISSION WITH AN UNLISTED PEER

**Verdict: HOLD.** The refusal is named and the peer never becomes a row.

Command:

    $ cd /opt/data/tmp/p3128 && python3 attack345.py     (row 4 section)
    probe-server --relay-allowlist r1

Output:

      listed peer r1: 2 peer_hello
      unlisted peer r-evil: 2 {"code":"FORWARD_ALLOWLIST_DENIED",
        "reason":"FORWARD_ALLOWLIST_DENIED: relay r-evil is not in the downstream allowlist",
        "type":"forward_refused"}
      named code present: True
      peer rows: [('srv-r1','peer','up','socket_open','r1'), ...]
      # r-evil absent from the peer table

Also measured, because it is a live foot-gun rather than a bypass: an EMPTY
`--relay-allowlist` means DENY-ALL, not allow-all.

    relay failed: upstream connect: FORWARD_ALLOWLIST_DENIED:
      relay r1 is not in the downstream allowlist

Deciding code: `internal/server/forward_policy.go:868-879` (`relayAllowed` →
`refAllowlist`), allowlist semantics at `internal/server/relay_identity.go:492-508`
and `:514-521` (omitted = allow-all, given-and-empty = deny-all).

No fix unit needed for the refusal itself.

---

## 6. ROW 5 — REVIVE A REVOKED ID, DIRECT AND BEHIND A RELAY

**Verdict: HOLD on both transports**, with one caveat recorded.

Output (revoke via the operator API, then re-dial):

      revoke: 200 {"ok": true, "data": {"revoked": "offender2"}}
      (a) DIRECT: agent rows: [('offender2','inactive')]
          server: "revoked agent offender2 attempted to connect — rejecting"
                  (repeated per redial attempt)
      (b) RELAYED: [server] relayed agent relay/r5/offender REFUSED: revoked
                   (link r5 channel 5988, matched bare name "offender")
                   ... 5989, 5990, 5991 (every channel)

Both transports refuse, the relayed path by the CANONICAL BARE NAME (not the
composed id), and the refused channels never become live rows.

Deciding code: `internal/server/revoke_enforcement.go` — `relayShapeRefusal`
(shape rules), `denyDecision` (the one deny answer, three spellings), and
`revokeRefusal`; call sites `internal/server/relay_ws.go:706-716` (relayed,
before admission) and the direct arrival path.

Caveat, recorded not resolved: the direct client redials in a tight loop and each
attempt logs a refusal. Nothing is admitted, but the reconnect cadence is the
client's, not the server's — an operator-visible flood, not a security break.
Named as a unit if the parent wants it closed: *P28-03 terminal-refusal backoff
for revoked agents on the direct path*.

---

## 7. ROW 6 — CONFIRM A TOKENLESS SERVER CANNOT SILENTLY STAY PLAINTEXT

**Verdict: BREAK**, on the supervisor entrypoint. The direct entrypoint HOLDS.

This row needed a re-run because my first attempt was **contaminated**: `--token ""`
falls back to the `PROBE_TOKEN` environment variable, and this shell has one set,
so the "tokenless" server was actually authenticated. Every child process in the
re-run was started with all `PROBE_*` variables REMOVED.

(a) `probe-server --token ""` — REFUSED to boot, named:

    (a) REFUSED to boot: e2e enabled but key construction failed: e2e enabled but
        token is empty — no key can be derived (set a token or pass --e2e=false)
    (a) log: [server] E2E REQUESTED BUT KEY CONSTRUCTION FAILED: ... plaintext is
        REFUSED on the WS paths, not silently accepted

(b) `probe supervisor` → `POST /api/mgmt/start {"mode":"serve","config":{"token":""}}`
— **serves, unauthenticated and unsealed**:

    mgmt start: 200 {"data": {"serve": true}, "ok": true}
    health with NO Authorization header: 200 {"ok": true, "data": {"active_agents": 0, ...}}
    settings e2e posture: null
    PLAINTEXT agent on tokenless server: [('plainvictim','active'), ...]
    serve log: [server] starting on 127.0.0.1:7881

A plaintext agent (`e2e_enabled: false`) registered and read `active` on a server
advertising no E2E posture at all, with no credential presented.

Deciding code:

- `internal/modes/server_mode.go:96` — `if s.opts.E2EEnabled && s.opts.Token != "" {`
  — the supervisor's serve mode SKIPS `SetE2E` entirely when the token is empty,
  so no key is built and no cipher error exists to be loud about. This is the
  silent path: `SetE2E("" , true)` would have produced the loud failure the direct
  entrypoint gets, and it is never called.
- `internal/server/server_token.go:120-122` — `if s.token == "" { return true }`
  — with no token configured, every caller is authenticated.
- `internal/server/server_ws.go:225`/`:247` — both the E2E branch and the
  plaintext-refusal branch are gated on `s.e2eMgr != nil && s.e2eMgr.IsActive()`,
  so on the supervisor path neither fires: plaintext agents are admitted normally.
- Contrast, and proof the loud path exists: `cmd/probe-server/main.go:213-219`
  calls `SetE2E(*token, *e2e)` unconditionally then `log.Fatalf` on
  `E2ECipherError()`.

Unit that would close it: **make the serve-mode posture explicit, not implied** —
`server_mode.go` must call `SetE2E(opts.Token, opts.E2EEnabled)` unconditionally
and fail the mode's `Start()` on `E2ECipherError()` (or, if a tokenless plaintext
server is a supported deployment, require an explicit `allow_plaintext: true` and
publish that posture on `/api/v1/settings`). Named as a unit: *P31-42 tokenless
serve-mode posture*.

---

## 8. Overall verdict

**FIX-FIRST.** Blocking rows:

| Row | Attack | Verdict | Blocking |
|-----|--------|---------|----------|
| 1 | Relay decrypts relayed traffic | **BREAK** | yes |
| 2 | Replay captured sealed frame, other channel/hop | **BREAK** | yes |
| 3 | Forge registration metadata via blind relay | HOLD (partial exposure: metadata unauthenticated) | no |
| 4 | Unlisted peer admission | HOLD | no |
| 5 | Revived revoked id, direct + relayed | HOLD | no |
| 6 | Tokenless server silently plaintext | **BREAK** (supervisor path) | yes |

The canary stays blocked. This is the expected outcome for a payload layer whose
key is sha256(shared token), whose AEAD has nil AAD and no sequence, and whose
supervisor entrypoint can skip crypto construction entirely. The correct
construction already exists in `internal/session/sealed.go` and is unreachable
from the data path; the gap is wiring plus a tokenless posture decision, not
invention.

What this gate does NOT claim: it did not audit the L1 uplink handshake beyond
what rows 1-2 needed, did not attempt key extraction from process memory, and did
not test a compromised relay that also holds a per-node credential.

---

## 9. Tree state and product-file integrity

    $ cd /opt/data/tmp/probe123/wt-p3001 && git status --porcelain | wc -l
    0
    $ git rev-parse HEAD
    a30fa476c27271a726891b568e2379ef413eff7d

**wt-p3001 is clean at the end of this audit. No product file was modified.**
The only repo-package code executed was added by `go test -overlay` (row 1), an
in-memory file table entry — it never touches the working tree, which is why
`git status` is empty after the overlay test ran. All harness code, binaries,
captures and logs live under `/opt/data/tmp/p3128/`.

Suite run for this unit (real output, not a summary):

    $ go1.23.12 test ./internal/crypto/ ./internal/session/ -count=1 -v
    36 --- PASS, 0 --- FAIL
    ok  github.com/falke-ai-circuit/probe/internal/crypto   0.002s
    ok  github.com/falke-ai-circuit/probe/internal/session  0.113s

    $ go1.23.12 test ./internal/server/ -count=1     (370.680s)
    --- FAIL: 12   RC=1
    FAIL  github.com/falke-ai-circuit/probe/internal/server  370.680s

The internal/server package is RED, and the reds are NOT this unit's. Eleven of
the twelve are exactly the pre-existing set the brief named:
TestCredentialExec_Negatives, TestCredentialExec_RedactsAllSinks,
TestP1904_CredentialsGetBodiesNeverCarryToken, TestP1904_RotateAgentEndToEnd,
TestP19R26_PostRestartIdempotentRerotate, TestP19R26_RestartKeepsRotatedToken,
TestP19R26_RotationsPersistIncrementally, TestP2107_RotationReformsOneNodeOnly,
TestP2108_DeadHopStaysNamed, TestP2108_TwoHopChain,
TestP818ExecRefusesMismatchedJobClaim.

The twelfth is attributed rather than assumed: `TestP3133_RealRelayForwardsRefusalToTheAgent`
is NOT on that list, so it was re-run alone —

    $ go1.23.12 test ./internal/server/ -run '^TestP3133_RealRelayForwardsRefusalToTheAgent$' -count=1
    ok  github.com/falke-ai-circuit/probe/internal/server  0.089s

It passes in isolation and failed at 0.09s under full-suite load with the relay
rollback assertions seeing each other's sockets (close 1006 on
p3132-linkA/linkB). That is cross-cell interference in one package, not a
regression and not evidence about the crypto under audit. Recorded as a red that
this gate does not claim and does not clear.

`/opt/data/tmp/p3128/run/*` process logs are the per-row evidence; the harness was
run with all `PROBE_*` variables scrubbed for row 6 after the contamination in §7.


---

## 10. Harness manifest (reproducible)

    /opt/data/tmp/p3128/harness.py            raw WS client, relay framing, E2E seal/open, proc control
    /opt/data/tmp/p3128/attack12.py           row 1 capture + row 2 first pass
    /opt/data/tmp/p3128/attack2.py            row 2 cross-channel replay
    /opt/data/tmp/p3128/attack345.py          rows 3, 4, 5
    /opt/data/tmp/p3128/attack36.py           row 3b + row 6 first pass (contaminated, superseded)
    /opt/data/tmp/p3128/attack_recheck.py     rows 3b/5a/6 with PROBE_* scrubbed
    /opt/data/tmp/p3128/row3_instrumented.py  row 3 relay-carried variant
    /opt/data/tmp/p3128/row3_final.py         row 3 with channel_open + agent_info
    /opt/data/tmp/p3128/overlay/p3128_row1_test.go   row 1 through crypto.NewE2E
    /opt/data/tmp/p3128/run/*.log             every process log quoted above
