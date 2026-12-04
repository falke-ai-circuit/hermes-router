# P31-68 — INDEPENDENT REVIEW OF THE RELAYED-L3 CHAIN

UNIT P31-68 | reviewed_by: reviewer (independent; first reader of this chain)
branch p30-01/topology-identity | head 07353e4f08dd73596b595c164ee3767c22072600 | verdict_sha_of_head: 07353e4f08dd73596b595c164ee3767c22072600
range 709b69b..07353e4 | 6 commits (the 7th, 709b69b, is the base) | 19 files, +2638/-107
verdict: FIX-FIRST — four blocking findings; claims 2, 3, 4 verified; claim 1 verified only
for ENDPOINT channels and FALSE for a CARRYING hop that negotiates; claims 5 and 6 are live defects.

Authorship note. `reviewed_by` was unset on P31-61/63/64/65 ("review lane open") and
"PENDING (reviewer gate not yet run)" on P31-66/67. This is the first reading of anything
after 9fa4f2a by anyone but its author. Every cell below was run by me at 07353e4; the
probe sources are listed in §7 and live OUTSIDE the reviewed repo.

Diffstat note (M3). The brief states 20 files / +2950 / -125. That is the range INCLUDING
709b69b's own change. As written (`709b69b..07353e4`, base exclusive) it is 19 / +2638 / -107:
```
$ git diff --shortstat 709b69b..07353e4
 19 files changed, 2638 insertions(+), 107 deletions(-)
$ git diff --shortstat 709b69b^..07353e4
 20 files changed, 2950 insertions(+), 125 deletions(-)
```
Benign, base-exclusivity artefact. No verdict impact; recorded so the close header is checkable.

---

## B1 (BLOCKING) — THE CARRY BRANCH IS BLIND ONLY UNTIL THE HOP NEGOTIATES

Claim 1 as stated ("a hop that forwards a channel must not be able to decrypt it") is
FALSE for a carrying hop configured `--agent-sec=dual`. The sealed-handshake dispatch runs
BEFORE the carry decision, so a carrier answers a sec_hello, completes the exchange, and
records the agent's L3 keys for a channel it is supposed to forward blind.

The ordering, in the committed object:
```
internal/server/relay_ws.go:647   if s.dispatchRelayedHandshake(session, vc, payload, frame) { continue }
internal/server/relay_ws.go:674   carry := s.forwardPolicyFor(principal) == PolicyRelayAll
```
`:647` runs for every frame, unconditionally. `:674` is the point at which this server decides
whether the channel is an endpoint it terminates or a channel it carries. A sec_hello on a
carried channel therefore reaches the handshake machinery before anything asks whether the
channel is carried.

MEASURED — arm B, real peer derivation (X25519 against the hop's ephemeral, salt cnonce‖snonce,
`session.DeriveRoleKeys` exactly as `internal/session/l3.go:134`), then a peer-sealed frame
offered to the record the CARRIER installed:
```
$ go test ./internal/server/ -run 'TestP3168_CarrierHopHandshakesArmB' -count=1 -v
    hop answered on channel 31 with sec_challenge
    THE CARRIER COMPLETED THE HANDSHAKE: it wrote sec_sealed on channel 31
    ARM B: the CARRIER holds an L3 record for "relay/p3168-c1/p3168-carried" (aad="p3168-carried" chan=0 kdf=hmac-sha256/rfc5869)
    CARRIER opens a PEER-SEALED frame: err=<nil> plain="{\"type\":\"agent_info\",\"result\":{\"name\":\"p3168-carried\"}}"
```
The hop wrote `sec_sealed` — the exchange's terminal frame — on a channel whose disposition is
`relay_all`. The record it installed opens a frame the agent sealed from keys the hop never
should have derived. This is not a copy-of-its-own-key tautology: the peer derived from
(ephA, ephS, cnonce, snonce, T) and the carrier's record opened that ciphertext.

MEASURED — arm A, same carrier with no K2 pin for the carried name:
```
$ go test ./internal/server/ -run 'TestP3168_CarrierHopHandshakesArmA' -count=1 -v
    hop answered on channel 31 with sec_challenge
    [relay p3168-c1 channel 31] sealed handshake REFUSED: PEER_ADMITTED_DENIED (session: peer has no pinned key: p3168-carried)
    [server] relay p3168-c1: refused channel 31 released (agent "")
    ARM A (no pin): exchangeCompleted=false l3RecordAtCarrier=false channelStillOpen=false
```
Arm A is the functional half of the same defect: the carrier does not merely fail to hold keys,
it REFUSES the channel (the channel is released, not carried). A dual carrier hop therefore
cannot carry an unpinned agent at all, and hands itself the keys of a pinned one.

Reachability, stated plainly so this is not overclaimed. Three conditions together:
(a) the hop's policy for the channel is `relay_all` (`SetForwardDefaultAll` or a per-agent
policy); (b) the hop runs `--agent-sec=dual`; (c) a K2 pin or K2 binding exists for the carried
name (an enrolled fleet has one). `DefaultAgentSec = AgentSecOff` (`internal/server/agent_sec.go:78`)
and `forwardAll` defaults false, so a stock server does not exhibit it. But this chain's entire
purpose is to make relayed channels negotiate, and a hop that carries for some agents while
terminating others is the topology the policy is for. Under those conditions the property the
design exists to protect is false.

Why no shipped cell caught it: every relayed-negotiation cell (`p3164`, `p3162`, `p3167`,
`p3151`) drives a server whose disposition for the channel is LOCAL. `forwardPolicyFor` is
never `relay_all` in any of them. The carry branch is tested only by cells in which the hop does
NOT negotiate; the negotiation branch is tested only in cells where the hop does not carry.

Fix direction (not applied — review only): move the carry decision above the handshake dispatch,
or make `dispatchRelayedHandshake` return "not mine" when `forwardPolicyFor(principal) == PolicyRelayAll`.
The second is smaller and keeps one decision point.

---

## B2 (BLOCKING) — P31-62 §9 STEP 8 WAS NEVER SHIPPED: `require` DOES NOT BIND A RELAYED PEER

A `--payload-seal=require` server admits a relayed peer that never negotiated v1. Step 8 is
absent from the code, not merely incomplete: the floor predicate has exactly ONE call site and
it is the direct arrival path.

```
$ grep -rn "payloadSealFloorRefusal(" internal/ --include=*.go | grep -v _test.go
internal/server/payload_seal_posture.go:112:func (s *Server) payloadSealFloorRefusal(agentID string) error {
internal/server/server_ws.go:457:	if ferr := s.payloadSealFloorRefusal(agentID); ferr != nil {
```
One definition, one caller, direct path only (`internal/server/server_ws.go:457`). The relayed
admission path (`internal/server/relay_ws.go:820-960`) never asks it.

MEASURED — real agent → real relay → real server, `require` installed before the v0 client dials:
```
$ go test ./internal/server/ -run 'TestP3168_RequireDoesNotBindRelayedPeer' -count=1 -v
    wire-arrival server posture: "require"
    relayed v0 peer REGISTERED under --payload-seal=require: true
      sec_state="plaintext" payload_seal="v0" l3record=false
    POSTURE HOLE: the gate would refuse this id (PEER_ADMITTED_DENIED: payload seal posture is require: agent relay/p3151-r1/p3151-victim did not negotiate payload_seal v1 ...) but no relayed caller asks it
```
The predicate, asked directly about the very id that was just admitted, refuses it. The
admission path never asks. A require-mode server therefore labels the peer `v0`, admits it, and
the operator's floor is a suggestion for every relayed arrival — which is precisely the class of
peer (a client behind a hop, whose payloads the hop's token can open) the floor exists to refuse.

This is a posture hole in the shipped sense: on a relayed fleet, `require` and `dual` are
indistinguishable at admission. Not a style note.

---

## B3 (BLOCKING) — A STALE L3 RECORD BYPASSES THE `require` FLOOR (B2 × claim 6 compound)

Two defects P31-62 measured separately compose into a live bypass. The floor's predicate admits
ANY id that has a record, without asking whether the record's transport is alive:
```
internal/server/payload_seal_posture.go:112-119
	if !s.payloadSealRequiresV1() { return nil }
	if rec := s.l3Session(agentID); rec != nil { return nil }
	return &ForwardRefusalError{ Code: RefusalAgentSecPinMismatch, ... }
```
Claim 6's M9 leaves exactly such a record behind (see B4). A peer arriving under that name is
then admitted at v0 because a record nobody serves exists.

MEASURED — control, then the stale record installed the way a failed ack leaves one (no live conn):
```
$ go test ./internal/server/ -run 'TestP3168_StaleRecordBypassesRequireFloor' -count=1 -v
    control: require refuses "p3168-v0-peer" with no record: PEER_ADMITTED_DENIED: payload seal posture is require: ...
    stale record installed for "p3168-v0-peer" with NO live conn (conns entry absent)
    after the stale record: require floor for "p3168-v0-peer" -> <nil>
    BLOCKING: a stale L3 record left by a failed ack BYPASSES --payload-seal=require — the floor admits a v0 peer because a record nobody serves exists
    AgentPayloadSeal("p3168-v0-peer")="" AgentSecState("p3168-v0-peer")="plaintext" with the record present
```
The reporting surfaces already agree the record is NOT a live posture (`AgentPayloadSeal=""`,
`AgentSecState="plaintext"`) while the floor treats it as one. Two subsystems, two answers, one
of them admitting traffic.

This is the sharpest finding in the review: the floor's own liveness rule already exists two
functions away (`AgentPayloadSeal`, `internal/server/l3_terminus.go:226-234`, which checks
`s.conns[agentID]` live before returning v1). The gate does not apply it.

---

## B4 (BLOCKING) — CLAIM 6: BOTH NAMED DEFECTS ARE STILL LIVE, AND ONE COSTS A RECONNECT

### B4a — P31-62 defect 4 (relayed teardown never drops L3) is LIVE.
`channel_close` tears down the route, the live set, the registry row, the session context and the
token expiry — and not the L3 record:
```
$ awk 'NR>=1156 && NR<=1196' internal/server/relay_ws.go | grep -nE "dropL3|Unregister|RemoveSession|ClearTokenExpiry"
1186: s.dropRelayRoute(vc.agentID)
1188: s.registry.Unregister(vc.agentID)
1189: s.sessions.RemoveSession(vc.agentID)
1190: s.ClearTokenExpiry(vc.agentID)
```
No `dropL3Session`. Confirmed against every non-test call site:
```
$ grep -rn "dropL3Session(" internal/ --include=*.go | grep -v _test.go
internal/server/relay_sec.go:456:		dropL3: func() { s.dropL3Session(composed) }
internal/server/relay_sec.go:483:		s.dropL3Session(composed)
internal/server/revoke_enforcement.go:464:	if s.dropL3Session(agentID) {
internal/server/server_ws.go:661:			s.dropL3Session(agentID)
internal/server/l3_terminus.go:204:func (s *Server) dropL3Session(agentID string) bool {
```
Four call sites: the handshake's abort arm (456), the abort path (483), revocation (464), and the
DIRECT socket teardown (661). Zero in the relayed teardown at 1156-1196.

MEASURED on the real read loop, over the relay wire:
```
$ go test ./internal/server/ -run 'TestP3168_RelayedTeardownLeavesKeys' -count=1 -v
    DEFECT 4 LIVE: channel_close left the L3 record for "relay/p3168-r1/p3168-agent" installed (aad="p3168-agent", next=1)
    reconnect attempt: recordL3SessionIfAbsent -> false
    CONSEQUENCE: the reconnecting agent is refused RELAY_CHANNEL_ALREADY_SEALED by the stale record
```
The consequence is not hypothetical: a relayed agent that reconnects on the same link and name is
refused `RELAY_CHANNEL_ALREADY_SEALED` (`internal/server/relay_sec.go:58`) by a record left over
from its own previous session, because `recordL3SessionIfAbsent`
(`internal/server/l3_terminus.go:161`) refuses a collision on the relayed path (correctly — P31-62
§2.5) and nothing dropped the old one. Availability defect plus stale key material held for a
session nobody is serving.

Probe caveat, stated because it bounds the evidence: the probe set `vc.agentID`/`vc.bareName` and
the `conns` entry directly rather than via a full registration, so the teardown's `owned` branch
would run. That assignment is what `internal/server/relay_ws.go:929` does on admission. The
behaviour measured is the shipped branch; the grep above is independent of the probe.

### B4b — P31-62 defect 1/M9 is LIVE ON THE DIRECT PATH, FIXED ON THE RELAYED PATH.
```
internal/server/agent_sec.go:352-358   direct: secHandshakeRecords{sealedKey, recordL3} — no dropL3
internal/server/relay_sec.go:450-457   relayed: secHandshakeRecords{sealedKey, recordL3, dropL3} — dropL3 set
internal/server/agent_sec.go:579-583   on ack failure: dropSealedSession(recs.sealedKey); recs.dropL3AfterFailure()
```
MEASURED both paths, same exchange, same injected `sec_sealed` write failure:
```
$ go test ./internal/server/ -run 'TestP3168_M9AckFailureLeavesRecord' -count=1 -v
    exchange failed at the ack: write sec_sealed: p3168: injected write failure on sec_sealed
    M9 LIVE on DIRECT (dropL3 nil, agent_sec.go:352): the failed sec_sealed write left the L3 record for "p3168-m9" INSTALLED (aad="p3168-m9" nextC2S=1, sealedSessionRow=false)
    M9 ABSENT on this path: the failed ack DROPPED the L3 record for "relay/p3168-r9/p3168-m9"
```
So Step 6 was shipped for the relayed transport only. The direct path still installs keys, drops
the L2 row, and returns — and because the strip is `sealedSessionRow=false` with the L3 record
still live, the two records disagree about a session that never completed. On the direct path
P31-62 argues the socket dies and `server_ws.go:661` cleans up, which is why it is ranked below
B1-B3 — but B3 shows the *stale record* is itself load-bearing, so "harmless in practice" now
has a counterexample whenever the name is reused before teardown runs.

Note for the fix: `dropL3AfterFailure()` on the relayed path is implemented via `recs.dropL3`
(`relay_sec.go:456`) — the record it drops is keyed `composed`, while `sealedKey` is also
`composed`. Consistent. The direct path's `sealedKey` is the bare `hello.AgentID` and the record
is keyed `h.AgentID`; the missing call is the whole of the defect.

---

## CLAIM 2 — VERIFIED (fleet-key window is the handshake only)

Server arm, fleet-sealed frame onto a channel with a live record:
```
$ go test ./internal/server/ -run 'TestP3168_ServerNoFleetFallbackAfterRecord' -count=1 -v
    fleet-sealed frame onto a live-record channel -> verdict=1 err=session: l3 payload did not authenticate: agent "p3168-agent" channel 0 dir 1 origin 3 seq ...: cipher: message authentication failed
    honest L3 frame -> verdict=0 cleartext=true err=<nil>
```
`verdict=1` is `relayedOpenL3Drop` (`internal/server/relay_l3_endpoint.go:56`), the branch at
`:104-108` — "NO FALLBACK. A frame that did not authenticate under the agent's key does not get a
second attempt under the shared token." The honest frame on the same channel still opens
(`verdict=0` = `relayedOpenOK`), so the refusal is the record, not a blanket deny.

Agent arm, the shipped trip wire, re-run by me:
```
$ go test ./internal/agent/ -run 'TestP3167_NoFleetFallbackAfterRecord' -count=1 -v
--- PASS: TestP3167_NoFleetFallbackAfterRecord (0.00s)
```
The handshake window closes at the record by construction — `internal/agent/agent_sec.go:627-629`
returns `errSealedNoAnswer` when `liveL3()` is non-nil, and the fleet key at `:633` is reached only
after that guard. `internal/agent/agent.go:435-441`: the L3 branch is first and there is no
`e2eMgr.Decrypt` retry anywhere after it in the inbound path (the only other `Decrypt` in the
package is the handshake's, `agent_sec.go:633`).

Residual, unverified and not ranked: `openHandshakeFrame`'s plaintext passthrough
(`agent_sec.go:624-626`) precedes the liveL3 guard, so a JSON frame is returned as-is before the
record check. I could not build a reachable path: `openSealed` runs pre-registration, and
`clearSealedSession` (`internal/agent/agent.go:716`) nils the label at teardown, so a reconnect
does not carry a live record into a handshake. Labelled UNVERIFIED — no exploit shown, no
verdict impact.

---

## CLAIM 3 — VERIFIED (the ledger fails the link, not the frame, and never wedges)

```
$ go test ./internal/server/ -run 'TestP3168_LedgerNoWedge' -count=1 -v
    (a) forged seq-1 refused; linkFault=false err=session: l3 payload did not authenticate: ... seq 1: cipher: message authentication failed
    (b) honest seq 1 opened after a failed open at seq 1 — no seq burned
    (c) replay of seq 1 -> linkFault=true err=l3 link fault: ... expected-next 2 observed 1: seq already consumed
    (d) gap to seq 5 -> linkFault=true err=l3 link fault: ... expected-next 2 observed 5: seq gap
    (e) honest seq 2 opened after the gap — the gap did not advance the ledger
```
All four properties hold. (a) is the discriminator that matters: a frame that fails to AUTHENTICATE
is a frame drop (`linkFault=false`), not a link kill — so an unauthenticated packet cannot deny a
link. Confirmed independently at a future seq:
```
$ go test ./internal/server/ -run 'TestP3168_ForgedFutureSeqDoesNotWedge' -count=1 -v
    forged frame at seq 9 (expected 1): l3=true linkFault=false err=... seq 9: cipher: message authentication failed
    honest seq 1 opened after the forged seq-9 frame — no wedge
```
(c) and (d) fail the link only for frames that DID authenticate — the correct side of the split,
since only a key holder can produce those. The mechanism is the Check/Commit split at
`internal/session/sealed.go:278` and `:297` ("Split from Check so a frame that fails to open does
not consume its seq — otherwise a forged frame with seq n+1 would wedge the channel by burning n+1").

Citation correction (M3): the brief cites `internal/session/sealed.go:219-275` for the ledger.
That range is `SealHello`/`OpenHello`. `Check` is at `:278`, `Commit` at `:297`.

---

## CLAIM 4 — VERIFIED (two ids are not one)

```
$ go test ./internal/server/ -run 'TestP3168_TwoIDsNotOne' -count=1 -v
    record: agentID="relay/p3168-r1/p3168-agent" aadID="p3168-agent" channelID=0 ledgerAgent="relay/p3168-r1/p3168-agent"
    (a) frame sealed with the BARE id opened under the composed record
    (b) frame sealed with the COMPOSED id -> err=session: l3 payload did not authenticate: ... cipher: message authentication failed
    (c) link-2 id (no record) on a link-1 frame -> l3=false err=decrypt: cipher: message authentication failed
```
(a) the agent's own AAD (`cfg.Name`, bare) is the one the record binds — so a shipped agent works.
(b) sealing for the COMPOSED string does not open, even though that string is the record's map key:
the AAD is the bare id, and the map key is not in the AAD. (c) an id with no record is not answered
by the L3 branch at all (`l3=false`), so a second link cannot be addressed by the first's bytes.

The composed key and the bare AAD are both real and distinct in the record, and neither substitutes
for the other. `channelID=0` for the relayed record matches P31-62 §2.3 / M6.

Also verified by construction (the collision arm P31-62 §2.5 requires):
```
$ go test ./internal/server/ -run 'TestP3168_SecondHandshakeRefusesAndPreservesFirst' -count=1 -v
    first handshake installed "relay/p3168-r1/p3168-agent"
    first channel's frame at seq 1 opened (ledger now expects 2)
    second handshake for "relay/p3168-r1/p3168-agent" -> err=RELAY_CHANNEL_ALREADY_SEALED: link p3168-r1 already holds an L3 record for "p3168-agent": ...
    first channel's seq 2 still opens — keys and ledger survived the refused collision
    (c) the refused handshake's keys do not open — the first install stands
```
A second channel claiming one composed id is refused by name, the first channel's keys and ledger
survive, and the refused handshake's keys open nothing. That is the F3 shape closed on this path.

---

## CLAIM 1 — VERIFIED FOR ENDPOINT CHANNELS, FAILED FOR CARRIERS (see B1)

Endpoint channel, shipped posture (the row-1 cell, re-run by me):
```
$ go test ./internal/server/ -run 'TestP3151_RelayCannotDecryptPayloadItForwards' -count=1 -v
    premise holds: 333 sealed bytes, no link/channel binding inside them (channel 2 is framing only)
    side (b) holds: the destination-side key holder opens the 333 captured bytes
    secure property holds: the relay's credential FAILED to open a frame it forwards (decrypt: cipher: message authentication failed) while the destination-side key holder succeeded
--- PASS (0.64s)
```
Same measurement under the E2E-ACTIVE posture — the configuration P31-67 made reachable, which no
shipped cell exercises for this property:
```
$ go test ./internal/server/ -run 'TestP3168_CarryBlindUnderE2EActive' -count=1 -v
    E2E-active chain negotiated: record "relay/p3151-r1/p3151-victim" aad="p3151-victim" chan=0
    captured 333 bytes on channel 2 (raw 338)
    CARRY BLIND under E2E-active: the hop's credential could not open the 333 bytes it forwarded: decrypt: cipher: message authentication failed
```
Negative control, so the refusal is key exclusion and not a missing key:
```
$ go test ./internal/server/ -run 'TestP3168_CarryHopCannotOpenForwarded' -count=1 -v
    control: the same hop's key DOES open a v0-floor frame — the L3 refusal is the record, not a missing key
```
So: the v0 floor still carries the fleet key (`TestP3151_V0FloorStillCarriesFleetKey` PASS — the
documented floor, not the defect), the L3 record excludes the hop, and the exclusion survives the
E2E posture. B1 is the exception: a carrier that negotiates is not blind, because it becomes an
endpoint for a channel it forwards.

---

## CLAIM 5 — FAILED (see B2). CLAIM 6 — FAILED (see B4).

---

## RIG AUDIT (the "could the rig mask a breach" question)

P31-66/P31-67 pin the posture in ways that are sound but narrow, and I found one real coverage hole.

1. `p3151AssertNegotiated` (`internal/server/p3151_relay_decrypt_test.go:397-425`) is the right
   shape: it Fatalfs unless a record exists under the composed id, `aadID == bare`, the server says
   v1 and the agent says "sealed". A rig that silently fell back to the floor reds by name. This is
   the opposite of the earlier rig that could not reach the mechanism, and I re-ran the cells that
   depend on it (`TestP3167_E2EActiveRelayedHandshakeCompletes` PASS 1.33s).
2. Coverage hole: `p3151NegotiateE2E` is used by exactly ONE cell
   (`internal/server/p3167_e2e_handshake_test.go:70`), and that cell asserts only that the handshake
   COMPLETES. No shipped cell captures a frame on the E2E-active posture and attacks the hop.
   `p3151CapturedSealedForm` is called only from the plaintext-posture rigs
   (`p3151_relay_decrypt_test.go:573`, `:635`; `p3151_frame_replay_test.go:129`). I supplied the
   missing cell (`TestP3168_CarryBlindUnderE2EActive`) and it passes — so the rig does not mask a
   breach here, but until now nothing would have said so either way.
3. The rigs do not exercise `relay_all` at all (B1). A green P31-66/P31-67 says nothing about a
   carrier hop, which is the configuration claim 1 is actually about.

---

## SUITE / BASELINE

```
$ go test ./internal/server/ ./internal/agent/ ./internal/session/ -count=1
FAIL github.com/falke-ai-circuit/probe/internal/server   506s
ok   github.com/falke-ai-circuit/probe/internal/agent     14.078s
ok   github.com/falke-ai-circuit/probe/internal/session    0.613s
```
The 11 `internal/server` failures are pre-existing, verified by running the same names at the base:
```
$ git worktree add .../wt-p3168-base 709b69b && go test ./internal/server/ -count=1 -run '<the 11 names>'
--- FAIL: TestCredentialExec_RedactsAllSinks (60.28s)
--- FAIL: TestCredentialExec_Negatives (60.42s)
--- FAIL: TestP1904_RotateAgentEndToEnd (0.05s)
--- FAIL: TestP1904_CredentialsGetBodiesNeverCarryToken (0.11s)
--- FAIL: TestP19R26_RestartKeepsRotatedToken (0.16s)
--- FAIL: TestP19R26_RotationsPersistIncrementally (0.15s)
--- FAIL: TestP19R26_PostRestartIdempotentRerotate (0.17s)
--- FAIL: TestP2107_RotationReformsOneNodeOnly (10.05s)
--- FAIL: TestP2108_TwoHopChain (5.05s)
--- FAIL: TestP2108_DeadHopStaysNamed (5.05s)
--- FAIL: TestP818ExecRefusesMismatchedJobClaim (60.22s)
FAIL github.com/falke-ai-circuit/probe/internal/server 201.760s
```
Identical set at 709b69b and at 07353e4. The authors' "NEW vs baseline = 0" is TRUE (E2). It is
also the reason the suite could not have caught B1-B4: none of the four has a cell.

---

## FINDINGS, RANKED

| # | Sev | Finding | Evidence |
|---|-----|---------|----------|
| B1 | BLOCKING | A carrying hop that negotiates (`--agent-sec=dual` + `relay_all` + a pin) completes the handshake and holds the agent's payload key for a channel it forwards. Handshake dispatch at `relay_ws.go:647` precedes the carry decision at `:674`. Unpinned variants REFUSE the channel instead of carrying it. | E1 (arm B peer-derived open; arm A refusal) |
| B2 | BLOCKING | `--payload-seal=require` does not bind a relayed peer: Step 8 unshipped, one call site, direct only (`payload_seal_posture.go:112` → `server_ws.go:457`). A relayed v0 peer registers with `payload_seal="v0"`. | E1 |
| B3 | BLOCKING | A stale L3 record bypasses the `require` floor (`payload_seal_posture.go:118` admits any id with a record, no liveness test), so B4b's M9 record is a floor bypass. Reporting surfaces disagree (`AgentPayloadSeal=""` while the floor returns nil). | E1 |
| B4a | BLOCKING | P31-62 defect 4 live: relayed teardown does not drop L3 state (`relay_ws.go:1156-1196`, zero `dropL3Session`), so a reconnecting agent on the same link+name is refused `RELAY_CHANNEL_ALREADY_SEALED`. | E1/E2 + E3 grep |
| B4b | HIGH (non-blocking alone) | P31-62 defect 1/M9 live on the DIRECT path (`agent_sec.go:352-358` no `dropL3`; record survives the failed ack). Fixed on the relayed path (`relay_sec.go:456`). Load-bearing via B3. | E1 |
| C1 | MEDIUM (coverage) | No shipped cell exercises the carry property under the E2E-active posture; `p3151NegotiateE2E` is used by one cell that asserts completion only. Property holds when tested (my probe PASSes). | E1 |
| M1 | LOW (doc) | Brief's 20/2950/125 is `709b69b^..07353e4`; the stated range is 19/2638/107. | E3 |
| M2 | LOW (doc) | Ledger cited at `sealed.go:219-275`; `Check` is `:278`, `Commit` `:297`. | E3 |
| U1 | UNVERIFIED | `openHandshakeFrame` returns JSON as plaintext (`agent_sec.go:624-626`) before the liveL3 guard. No reachable path found (pre-registration only; label cleared at teardown). Not ranked, no verdict impact. | UNVERIFIED |

Blocking for a canary: B1, B2, B3, B4a. B4b ships with them (same fix locus) but is not blocking alone.

## WHAT PASSED, INDEPENDENTLY

Claims 2, 3, 4; claim 1 on endpoint channels (including under E2E-active); the composed-id
collision refusal (§2.5); the v0 floor's documented behaviour; the ledger's Check/Commit split;
`NEW vs baseline = 0`. The chain's central mechanism — one per-agent key set, composed id in the
record key, bare id in the AAD, no fleet-key retry after a record exists — is real and measured.

## §7 PROBE SOURCES (outside the reviewed repo; nothing committed, nothing patched)

Scratch copy of 07353e4 at `/opt/data/tmp/probe123/P31/scratch/p3168`; probes are
`internal/server/p3168_review_probe{,2,3,4,5}_test.go` there. Each was written to answer one claim
and is named for it. The reviewed worktree `/opt/data/tmp/probe123/wt-p3168` was never modified:
```
$ git -C /opt/data/tmp/probe123/wt-p3168 status --porcelain
(no output)
```
Toolchain: `/opt/data/sdk/go1.23.12`, `GOTOOLCHAIN=local GOPROXY=off GOFLAGS=-mod=mod`.
No push. P31-17 not opened, not commented, not armed.
