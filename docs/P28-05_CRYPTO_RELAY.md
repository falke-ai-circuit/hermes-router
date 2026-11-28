# P28-05 — carrier leg: radxa behind OVH, crypto over the forward uplink

unit: P28-05 · owner: architect (diagnosis + spec; no product edits) · date: 2026-11-28
repo: /opt/data/workspace-operative/probe · measured head: `8a8be1d` (tag v1.20.3, branch release/1.20.3)
scratch repro: reproduced at v1.20.3 + the two patches, preserved as /opt/data/tmp/probe123/P28-05_prototype.patch
(scratch worktree removed after measurement; never committed to the product tree, never deployed)
requirement (verbatim): "we need a carry from radxa to ovh so that you can reach radxa clients from ovh"
acceptance of record: OVH `GET /api/v1/agents` shows the radxa agent `active` + `dispatchable:true`, and an
`exec` against it returns real stdout with `exit 0`. Not link_state, not "connected", not "forward target set".

## 1. Verdict on the handed-down hypothesis: half confirmed, half refuted

CONFIRMED: `decryptAgentPayload` is a blanket posture gate — with E2E active it decrypts EVERY inbound frame on
the relay-channel read path and drops the frame on tag failure (server_ws.go:50-59, relay_ws.go:378-385). The
registration frame never gets parsed, so `vc.agentID` stays empty and registration never happens.

REFUTED: "the relayed channel is plaintext". The channel is **posture-mixed**. Only the FIRST frame (the
registration envelope) arrives plaintext; the steady-state frames arrive **sealed and decrypt correctly**.
Proof from the log pair itself: a decrypt failure ALWAYS logs `e2e decrypt error` and `continue`s
(relay_ws.go:379-382) — it can never reach relay_ws.go:472. So the `type=ping` (23:27:47) and `type=pong`
(23:27:52) lines are frames that **passed** the AEAD check, i.e. real ciphertext from the agent, and then hit
`expected agent info` only because the registration frame before them had been dropped.

This distinction decides the fix: exempting relay channels from the decrypt (option b) would break the frames
that already work. Reproduced in-tree (§5): RED prints exactly the production line
`relay relay-ds channel 1: e2e decrypt error: decrypt: cipher: message authentication failed`, and GREEN
prints `relayed agent registered: relay/relay-ds/sealed-a`.

## 2. Mechanism (file:line, one pass)

Direct-agent arrival at the forwarding hop (radxa):

1. server_ws.go:180-189 — binary first frame, posture active: `e2eMgr.Decrypt(firstData)` succeeds, and
   **`firstData = plaintext`** (line 189) overwrites the sealed bytes. The original frame is not retained.
2. server_ws.go:250-252 — `forwardArrival(..., firstData)` hands the **plaintext** envelope to the uplink as
   the channel's registration frame.
3. forward_uplink.go:377-379 — `ForwardAgent` writes `first` verbatim on channel `chID`. No crypto anywhere in
   this file: the hop forwards whatever bytes it was given.
4. relay_ws.go:378-385 (OVH) — posture active ⇒ decrypt the channel payload. The frame is plaintext JSON; AES-GCM
   reads the first 12 bytes of `{"id":...` as a nonce, tag check fails, frame dropped.
5. relay_ws.go:396/472 — `vc.agentID == ""`, so every later frame is judged "expected agent info" and skipped.
   OVH `active_agents 0`.

Steady-state after arrival (why the later frames decrypt): server_ws.go:384-388 mirrors frames upstream **raw as
received** — the agent's sealed ciphertext — so ping/pong/pong-replies decrypt fine at OVH and are discarded for
lack of a registered channel.

Policy-toggle path (the path the live log actually shows — `[forward] agent ... re-registered upstream via
fwd-server-... (policy toggle)`):

- forward_toggle.go:150-165 — `reRegisterAgentRow` **rebuilds** the agent_info with `json.Marshal` and passes the
  plaintext bytes as `first`. Same failure at step 4. A toggle can never register under an active posture, even
  though the agent's own frames keep flowing sealed.
- forward_uplink.go:239-277 — the return path (`dispatch` → `deliver(payload)` → server_ws.go:251
  `conn.WriteMessage(TextMessage, p)`) is opaque: sealed server→agent frames are handed to the agent TEXT-labelled,
  which the agent accepts because it decrypts regardless of WS type (agent.go:648-663). No fix needed here.

## 3. Does the forward leg ever seal? (Q1)

No. At v1.20.3 `internal/relay/` contains **zero** AEAD: only `crypto/rand` (relay.go:152,301) and
`crypto/sha256` for token fingerprints (relay.go:177). `internal/server/forward_uplink.go` contains no crypto
symbol at all. The relay wire protocol (`magic|chanID|payload`, makeRelayFrame forward_uplink.go:391-399) is
plaintext framing **around whatever payload it is given** — by design opaque, so it can carry ciphertext
end-to-end. The only E2E-aware point on the relay path is the agent-ward pong (relay_ws.go:731-742), which seals
before framing. Consequence: the forward leg preserves sealed frames correctly (mirror path) and destroys exactly
one: the registration frame it re-marshals.

## 4. Scope — every site where the posture gate meets a frame of relay provenance (Q3)

Applied to RELAY-CHANNEL payloads (radxa-side forward → OVH; also the internal/relay hop):
1. relay_ws.go:378-385 — blanket decrypt of every channel payload; on failure drop-and-continue. THE defect site.
2. relay_ws.go:367-370 — `vc.sink != nil` branch: frames re-forwarded upstream bypass the gate and stay opaque.
   This is the only relay-channel path that is already correct; it is the shape the fix restores.
3. relay_ws.go:429-432 — relay→forward chain: `forwardArrival(..., payload)` where `payload` is the **decrypted**
   plaintext from line 384. Same registration-frame defect one hop further out. Third fix site.
4. relay_ws.go:731-742 — agent-ward pong on a relay channel: seals via `encryptAgentFrame` (write side, correct).

Applied to DIRECT agent sockets:
5. server_ws.go:180-189 — first-frame classification: decrypt, else treat as relay framing (P23-12 GCM-auth
   classify). Correct as classification; the defect is that it discards the sealed bytes it just proved valid.
6. server_ws.go:202-211 — plaintext TEXT hello under active posture → typed `E2E_KEY_REQUIRED` refusal.
7. server_ws.go:397-404 — plaintext TEXT frame after registration → typed refusal.
8. server_ws.go:405-412 — blanket decrypt of every post-registration frame (the direct twin of site 1).

Emission sites that produce the frames the gate sees (where the bug is authored, not where it bites):
9. server_ws.go:250-252 — plaintext `firstData` into the uplink (arrival).
10. forward_toggle.go:150-165 — plaintext rebuilt agent_info into the uplink (toggle).
11. server_ws.go:384-388 — raw mirror (correct).

Not in scope: credential sealing (credential_api.go:162, credentials.go), audit (audit.go:69), posture report
(settings_api.go:77) — none of these touch agent-frame provenance.

## 5. Recommended fix — (a′): restore the sealed-frame invariant at the forward hop (Q2)

Not (a) as written ("opaque pass-through of already-sealed frames end-to-end **with a plaintext registration
preface**"). The preface is the defect: an e2e-active upstream cannot distinguish a plaintext registration from a
downgrade, and P23-14(b) deliberately refuses that shape. The invariant is stronger and cheaper: **a forwarded
channel carries exactly the bytes the agent produced — sealed when the agent is sealed.** No preface, no
re-encode, no per-channel negotiation.

Phase 1 — arrival (server_ws.go):
  keep the raw first frame before decryption (`firstDataRaw := firstData` right after ReadMessage, i.e. before
  line 189) and pass `firstDataRaw` at line 252 instead of `firstData`.
Phase 2 — toggle (forward_toggle.go):
  build the agent_info envelope and emit it through `s.encryptAgentFrame(env)` instead of `json.Marshal`, so the
  rebuilt registration frame has the same posture as the agent's own frames on this hop. (One author of frame
  shape; inactive posture still yields plaintext TextMessage.)
Phase 3 — relay→forward chain (relay_ws.go:429-432):
  pass the pre-decrypt channel payload to `forwardArrival` (the same raw-bytes invariant), keeping the decrypted
  copy for local parsing only.

Verified RED→GREEN in scratch (not committed, not deployed; v1.20.3 + the two patches, retained as
/opt/data/tmp/probe123/P28-05_prototype.patch):
- RED at v1.20.3, `TestP2805_ForwardedSealedAgentRegistersUpstream`: 1 sealed dial → upstream live rows 0
  (timeout 3s), log = the production decrypt-error line.
- GREEN with phase 1: 1 dial → `relayed agent registered: relay/relay-ds/sealed-a`, and a sealed ping returns a
  sealed pong through the hop (0.09s).
- RED at v1.20.3 + phase 1, `TestP2805_ToggledSealedAgentRegistersUpstream`: 1 dial, POST relay_all → upstream
  rows 0 (timeout).
- GREEN with phase 1+2: 1 dial, POST relay_all → upstream row live (2.36s suite incl. P2206/P2313/P2314 green).

Phase-4 (recommended, not required for acceptance): make the failure loud. At relay_ws.go:379, when the frame is
a channel's FIRST frame (`vc.agentID == ""`) and decryption fails, answer the channel with
`refuseRelayChannel(session, chanID, &ForwardRefusalError{Code: "E2E_KEY_REQUIRED", ...})`
(helper: forward_policy.go:545-560) instead of drop-and-continue. Today a posture mismatch between two peers is
indistinguishable from an idle link: OVH logs forever and the operator sees `active_agents 0` with no cause.

## 6. Rejected alternatives and what each still leaves broken

(b) Exempt relay channels from the blanket decrypt. REJECTED — factually wrong about the channel. Post-registration
frames on the same channel are sealed (proved by the log pair, §1). Exemption would turn every sealed ping/pong
into `envelope parse error: invalid character ...` and still never register the agent. It also re-opens the
downgrade P23-14(b) closed.

(c) Per-channel posture negotiation. REJECTED for this unit — it does not remove the defect, it labels it: the
registration frame is authored plaintext at forward_toggle.go:150 and at server_ws.go:252, so a negotiated
"sealed" channel would still receive a plaintext first frame. Negotiation also needs a protocol field in
relay_register/peer_hello and a compatibility matrix across three deployed versions — surface with no acceptance
gain, since both hops already share the same token-derived key (P25-08: no negotiation by design, agent.go:645-647).

(a) with plaintext preface. REJECTED — asks an e2e-active server to accept a plaintext registration, which is
exactly the silent-downgrade class P23-14(b) refuses; and it leaves the agent's steady-state frames sealed on the
same channel, i.e. the same mixed-posture channel the current bug produces, now blessed by protocol.

## 7. Is `--e2e=false` a viable workaround? (Q4)

No — code-confirmed, not just measured, and it breaks the leg that works today in both directions:
- Turning E2E off on RADXA: the sealed agent hello arrives as a BinaryMessage; with the posture inactive
  server_ws.go:190-193 classifies any binary first frame as RELAY framing and routes it to
  `handleRelayConnection` → frame parse fails → socket closed. The working agent leg dies on the first frame.
- Turning E2E off on OVH: registration now parses (gate inactive), but every agent-ward envelope is emitted
  plaintext (server_ws.go:68-72) and the sealed agent drops it — agent.go:656-661 decrypts every inbound frame
  under an active posture and fails closed. Exec can never return stdout, so the acceptance item fails by
  construction. Other agents' sealed traffic also becomes unparseable at OVH.
No per-link or per-forward posture knob exists (settings_api.go:77 reports one global manager). **Config-only path:
none. Code is the only path.**

## 8. Acceptance test the coder must ship (dials/registration counts, not log greps)

New file internal/server/p2805_forward_e2e_test.go, production objects only (`server.NewServer`,
`SetUplinkForwardTarget`, `SetE2E`, real WebSocket). Named cells:

1. `TestP2805_ForwardedSealedAgentRegistersUpstream`
   - 1 sealed dial (agent_info sealed with the shared token) to the forwarding server; policy relay_all.
   - Assert: within 3s the upstream server has exactly 1 live registry row for `relay/<link>/<name>`
     (status active). Pre-fix: 0. Post-fix: 1.
   - Assert: a sealed ping sent on that socket returns a sealed pong with the same envelope ID through the hop
     (the same `writeEncryptedJSON` path exec uses). Pre-fix: no pong (no registration). Post-fix: 1 pong.
2. `TestP2805_ToggledSealedAgentRegistersUpstream`
   - 1 sealed dial, policy local; then POST forward-policy relay_all.
   - Assert: within 3s upstream live rows for that agent == 1. Pre-fix: 0. Post-fix: 1.
3. `TestP2805_ThreeSealedDialsThreeUpstreamRows` — 3 concurrent sealed dials ⇒ exactly 3 upstream live rows and
   3/3 sealed pings answered (no head-of-line break, no duplicate channel).
4. Operator cell (not in-tree): OVH `GET /api/v1/agents` → radxa agent `active` + `dispatchable:true`; one exec
   returns real stdout, exit 0.

Negative proof is mandatory and cheap: cells 1 and 2 must be shown RED at the pre-fix head with the same command
the coder reports green (`-count=1`), as in §5.

## 9. Open risks

- R1 Key identity is assumed, not negotiated. The fix sends the agent's own ciphertext (or a locally sealed frame)
  upstream; it works only because both hops derive the key from the same shared token. If a peer is deliberately
  issued a different credential, the channel fails exactly as today (silent). Phase 4 converts that into a typed
  refusal; real per-peer keys would need (c).
- R2 Mixed-version peers. A 1.20.3 forwarding hop + an OLDER upstream (no relay decrypt before parse) will now
  receive ciphertext where it used to receive plaintext: it fails `json.Unmarshal` instead of failing AEAD. Same
  outcome (no registration), but the log line changes; do not let a reviewer mistake that for a new defect.
- R3 Posture-OFF upstream + posture-ON forwarder stays broken (sealed frames, inactive gate, parse error). Not
  reachable in the radxa→OVH topology (both v1.20.3, both active), but it is the same silent shape and is not
  fixed by this unit.
- R4 The mirror path (server_ws.go:384-388) sends sealed bytes with the agent's own IDs; nothing here re-sequences.
  Verified only for single-channel round trips in scratch. Multi-channel interleaving on one uplink is covered by
  relay_ws.go's shared writeMu (relay_ws.go:143-145) and unchanged by this fix.
- R5 Local serving continues on the forwarding hop after a failed forward (dual registration). After the fix, a
  failed registration at OVH still leaves a live local row on radxa — the operator can see two truth sources.
  Phase 4's refusal tears the twin down via `OnRefused` (forward_policy.go:417-420); without it, do not read radxa's
  local row as evidence that OVH sees the agent.

## 10. Close header

path: /opt/data/tmp/probe123/P28-05_CRYPTO_RELAY.md
sha: `8a8be1d` (v1.20.3 — head the diagnosis is measured against; no product edits in this unit)
suite: `go build ./...` OK; `go test ./internal/server/ -run 'TestP2805_|TestP2206|TestP2314|TestP2313_' -count=1`
→ ok 2.36s (scratch worktree, fix applied); pre-fix `TestP2805_*` RED (0/1 and 0/1 registrations)
open item: phase 4 (typed E2E_KEY_REQUIRED refusal on a failed registration frame) is recommended, not specified
as blocking; R3 (posture-OFF upstream) remains open outside this topology
reviewed_by: pending (reviewer leg)
verdict: SPEC DELIVERED — coder leg unblocked; no verdict on implementation yet
verdict_sha_of_head: 8a8be1d3c530e12cfb4654848324b78f79b1aa79
