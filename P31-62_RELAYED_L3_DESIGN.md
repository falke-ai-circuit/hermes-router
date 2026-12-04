# P31-62 — RELAYED L3: WHERE THE RECORD COMES FROM

**Unit:** P31-62 (design leg) · **Owner:** architect=relay-design
**Head measured:** `709b69b82f8823abbdb617a1edb11d5db5e393b8` (worktree `/opt/data/tmp/probe123/wt-p3001`, `git status --porcelain` = 0 lines)
**Toolchain:** `/opt/data/go/bin/go1.23.12` (`go1.23.12 linux/amd64`)
**Scope:** Phase B design for the relayed payload-sealing path. Consumes P31-12D (L3 key schedule, AAD, ledger) and P31-40 (Phase A carrier/write-target/ordering). Reopens neither. Produces: the decision P31-61 could not implement, and the coder brief for it.
**Not in scope:** P31-12E subscriber-proof gate (§6.3 D1 is the operator's); P31-17 canary authorisation (human decision, untouched); any edit to the L3 key schedule.

---

## 0. Measurements re-taken at this head

Every line number below was read at `709b69b`. Where P31-40 or P31-12D cite a line that has moved, the corrected line is given and the stale one is not carried.

### M1 — the L3 record has exactly one production writer, and it is on the direct path

```
$ grep -rn "recordL3Session(" --include=*.go internal/ | grep -v _test
internal/server/agent_sec.go:509:	s.recordL3Session(hello.AgentID, l3keys, 0)
```
Definition `internal/server/l3_terminus.go:89`. CONFIRMED. The writer is inside `negotiateSealedHandshake`, which is called from exactly one place:

```
$ grep -rn "negotiateSealedHandshake(" --include=*.go internal/ | grep -v _test
internal/server/agent_sec.go:351:func (s *Server) negotiateSealedHandshake(...)
internal/server/server_ws.go:290:			if _, serr := s.negotiateSealedHandshake(conn, hello, ""); serr != nil {
```
`server_ws.go:290` is the direct arrival branch. No relayed call site exists.

### M2 — the relayed path contains no handshake, and no handshake consumer exists anywhere for it

```
$ grep -cE "sec_hello|negotiateSealedHandshake|secFrameHello" internal/server/relay_ws.go
0
$ grep -c "sealedOffer" internal/server/relay_ws.go
0
$ ls internal/server/relay_sec*.go
ls: cannot access 'internal/server/relay_sec*.go': No such file or directory
$ grep -rl "TestP3140" --include=*_test.go .
(no output)
$ grep -rn "secWire\|channelSecWire" --include=*.go internal/ | wc -l
0
```
CONFIRMED, and it is wider than the brief states: **neither P31-12D §8 Step 0 (`internal/server/relay_sec.go`, new file) nor P31-40's seam (Steps 1–7) was ever implemented.** Both artefacts are design-only. `relay_ws.go` is 1512 lines and has zero handshake vocabulary.

### M3 — the failing column, re-run at this head

```
$ go1.23.12 test ./internal/server -run 'TestP3151' -count=1
--- FAIL: TestP3151_RelayCannotDecryptPayloadItForwards
    p3151_relay_decrypt_test.go:456: ROW 1 BREACH — the relay DECRYPTED a payload it forwards ...
        Recovered 297 bytes of plaintext: {"id":"agent-info","type":"agent_info","result":{"name":"p3151-victim",...}}
--- FAIL: TestP3151_CapturedFrameCannotReRegisterOnAnotherChannel
    p3151_frame_replay_test.go:180: ROW 2 BREACH — a captured sealed frame RE-REGISTERED the agent on a
        channel it was never sealed for: [relay/p3151-r2/p3151-victim] (sealed on link p3151-r1,
        replayed on link p3151-r2 channel 9)
```
Both rows are the relayed column. Both are red for the same root cause: the frame carries `sha256(token)`, which the hop holds.

### M4 — the full suite baseline, measured (not inherited)

```
$ go1.23.12 test ./internal/server -count=1      # 394.818s, 13 FAIL
TestCredentialExec_RedactsAllSinks, TestCredentialExec_Negatives,
TestP1904_RotateAgentEndToEnd, TestP1904_CredentialsGetBodiesNeverCarryToken,
TestP19R26_RestartKeepsRotatedToken, TestP19R26_RotationsPersistIncrementally,
TestP19R26_PostRestartIdempotentRerotate, TestP2107_RotationReformsOneNodeOnly,
TestP2108_TwoHopChain, TestP2108_DeadHopStaysNamed,
TestP3151_CapturedFrameCannotReRegisterOnAnotherChannel,
TestP3151_RelayCannotDecryptPayloadItForwards,
TestP818ExecRefusesMismatchedJobClaim
```
13 FAIL, all `internal/server`, matching the brief's inherited count. Two are this design's target. `TestP3161_*` (both cells) are green at this head — the dispatch is correct and inert, as the brief states.

### M5 — the relay package's complete crypto surface is zero

```
$ grep -rnE "aes\.|cipher\.|\.Decrypt\(|\.Encrypt\(" --include=*.go internal/relay/ | wc -l
0
$ grep -rnE "sec_hello|sec_challenge|sec_finish|sec_sealed|eph_a|cnonce|snonce|agent_pub|sig_a" \
      --include=*.go internal/relay/ | grep -v "l1.go" | wc -l
0
```
The relay implements L1 (`internal/relay/l1.go:106-287`) and nothing else cryptographic. It is a copier.

### M6 — the agent cannot know its relay channel id, and hardcodes 0

```
internal/agent/agent.go:413-419
func (a *Agent) liveL3() (*l3Payload, string, uint32) {
	...
	return a.sec.live.l3, a.cfg.Name, 0
}
internal/agent/agent_sec.go:504
		l3:         &l3Payload{keys: l3keys, in: session.NewL3Ledger(a.cfg.Name, 0)},
```
The agent's L3 AAD is built with `agent_id = cfg.Name` (BARE) and `channelID = 0`, unconditionally. The relay never tells the downstream agent its channel number: the only frames written to an agent socket are data payloads (`internal/relay/relay.go:580`) and refusals (`:697`); `sendChannelOpen` writes upstream only (`:936` → `:1246-1262`). Two consequences, both load-bearing for Q1/Q2:

- **the AAD's `agent_id` on a relayed session can only be the BARE name** — it is the only identity the agent can reproduce, and it is already what `liveL3` reports;
- **the AAD's `channel_id` on a relayed session can only be 0** unless the agent is told otherwise by a party the relay can forge (it holds the fleet token, so any pre-L3 frame is forgeable to it). See §2.3.

### M7 — today's first channel frame is ciphertext on an E2E link, so the relay already cannot read the name

`clientNameFromFirstFrame` (`internal/relay/relay.go:84-100`) unmarshals `ch.FirstFrame` into `protocol.Envelope` → `AgentInfo` → `.result.name`, called from `advertisedSnapshot` (`:50`) and `routeClaimFor` (`:1283`). `ch.FirstFrame` is captured raw at `:929`. Under an active E2E posture the agent writes the registration through `writeMessage` (`internal/agent/agent_sec.go:675`, sealed at `agent.go` `writeMessage`), so `FirstFrame` is AES-GCM ciphertext — `json.Unmarshal` fails, name is `""`, the channel is skipped, `routeClaimFor` returns nil.

This is directly measured by the row-1 fixture, which captured a **325-byte sealed** first payload whose plaintext is the `agent_info` (`p3151_relay_decrypt_test.go:429-431`): the registration was already sealed, not clear. **The D2 cost is already paid on every E2E relayed link today.**

### M8 — `recordSealedState` is still the no-op P31-40 §0.6 describes

```
internal/server/agent_sec.go:265-275
func (s *Server) recordSealedState(agentID string) bool {
	rec, ok := led.sealed[agentID]
	if !ok { return false }
	rec.agentID = agentID      // <- rename of a field, not of the map key
	return true
}
```
It cannot move a key. P31-40 Step 6 proposed `recordSealedState(from, to)`. **This design does not need that change** — see §2.1, which composes the final id at handshake time instead, because the link id is known where the offer arrives. That removes the window the rename existed to cover. Decision D-L3-62-01.

### M9 — a failed ack leaves the L3 record installed

```
internal/server/agent_sec.go:522-548
	k1, err := s.serverK1Identity()   ; if err != nil { s.dropSealedSession(hello.AgentID); return ... }
	sigS, err := k1.Sign(t)           ; if err != nil { s.dropSealedSession(hello.AgentID); return ... }
	if err := conn.WriteMessage(websocket.TextMessage, ack); err != nil {
		s.dropSealedSession(hello.AgentID)
		return nil, fmt.Errorf("write sec_sealed: %w", err)
	}
```
Every failure path after `recordL3Session` (`:509`) drops the **L2** record and leaves the **L3** record live. On the direct path that record is harmless-in-practice because the socket dies with the arrival and `dropL3Session` runs at teardown (`server_ws.go:631`). On the relayed path the channel can outlive the failed exchange (the retry rides the same channel), so a stale record would hold keys for a session the peer never completed — the F3 shape in reverse. **Defect, named here, fixed by the coder brief (§9 Step 6).**

---

## 1. Q1 — WHERE A RELAYED CHANNEL'S L3 RECORD COMES FROM

The L3 keys are the L2 ECDH secret re-expanded under three role labels (P31-12D §1.2, implemented at `internal/server/agent_sec.go:479-499`). They therefore cannot exist without a completed L2 exchange **in which the deriving party holds one of the two ephemeral private keys**. Everything in Q1 reduces to: which pair of parties runs that exchange.

### 1.1 Candidate (i) — the agent's own `sec_hello`, relayed through the channel's data plane, consumed at the endpoint

**CHOSEN.**

The agent already writes the offer (`internal/agent/agent_sec.go:303-353`) and already derives the role keys (`:491`). The offer is a payload frame on the agent's own socket; the relay copies it (`relay.go:1216-1236` agent→upstream, `:576-586` upstream→agent) without a reader (M5). The endpoint server therefore receives a byte-for-byte offer from the agent, runs the existing `negotiateSealedHandshake`, records the L3 session, and answers down the same channel.

Nothing in the derivation changes. The relay holds neither ephemeral private key, so it cannot compute the shared secret, so it cannot derive the L3 keys. The blindness is a property of the key schedule that P31-12D already fixed and P31-56 already implements — this leg only supplies the missing *transport* for the offer.

Cost, stated: the three handshake frames ride the channel under the **fleet** key (the only key both sides have before the exchange completes), so a hop that holds the operator token can read `eph_a`, `cnonce`, `eph_s`, `snonce`, `sig_a`, `minter_id`, the agent's name, and `server_id`. It cannot read the ECDH secret or anything sealed under L3 after the exchange. Quantified in §3.

### 1.2 Candidate (ii) — a server→agent challenge initiated over the channel

**REJECTED**, on three measured counts.

1. **It cannot name the agent it is challenging.** The endpoint's only pre-handshake identity for a relayed channel is `blindChannelPrincipal` (`internal/server/relay_blind.go:117-119`) — `relay/<link>/ch<n>`. The transcript requires a non-empty `agent_id` for *both* sides (`internal/session/transcript.go:94-100`, `agent_sec.go:364-366`), and the server's half must equal the id the agent built T with. A server-initiated challenge must therefore ask the agent for its name first — i.e. it must wait for a frame from the agent anyway. The round it saves, it spends.
2. **It inverts the first-frame gate.** The branch that decides "this channel is sealed and un-nameable" runs before any read of a payload (`relay_ws.go:609-620`), and it refuses when a deny list is in force. A challenge written before the agent's first frame would be answered on a channel this server has not yet admitted and cannot name; the refusal at `:617` would fire on the answer.
3. **It is a second implementation of the same transcript.** The server half is `negotiateSealedHandshake` (`agent_sec.go:351`) and it writes `sec_challenge` as its *second* frame, not its first (`:387-399`). Making it first means a second state machine with its own ordering rules — the exact drift P31-40 §2.1 refused a write-only seam to avoid.

### 1.3 Candidate (iii) — a per-hop re-seal

**REJECTED**, and it is the candidate that must be rejected loudly because it *sounds* like the cheap answer.

A per-hop seal means each hop terminates the payload layer and re-seals for the next hop. Then the hop holds a key that opens what it carries — by construction. It does not make the relay blind; it makes the relay a principal. That is `internal/crypto/e2e.go`'s current design (`NewE2E(token)`, one key, nil AAD) with an extra hop-key layer: it moves the trust boundary one hop and leaves row 1 red for the last hop before the server, which is the hop in the cell.

Measurement that settles it: the cell's side (a) builds its key from `rig.rl.Token()` — **the credential the running relay actually holds** (`p3151_relay_decrypt_test.go:391-398`), not a constant. Any design in which the hop's own credential opens the payload it forwards fails side (a) by definition. Per-hop re-seal is that design.

Secondary cost: a per-hop seal needs a per-hop key exchange, i.e. a second handshake family, i.e. the coordinated fleet upgrade P31-12B §5.2 designed against, and it makes the multi-hop chain O(hops) in key material instead of O(1).

### 1.4 The carrier is the channel's data plane, and the proof is the same shape as P31-40 §1.2

The relay's complete inventory of payload **reads**, re-measured at this head:

| # | site | what it reads | effect |
|---|---|---|---|
| 1 | `internal/relay/relay.go:539-572` | `json.Unmarshal(payload, &ctrl)` **only when `chanID == 0`** | acts on exactly three names — `peer_hello` (`:546`), `credential_rotate` (`:554`), `forward_refused` (`:568`) — then `continue`. Every other channel-0 type is DROPPED, never forwarded |
| 2 | `internal/relay/relay.go:84-100` (`clientNameFromFirstFrame`) | `ch.FirstFrame` → `.result.name` | called from `:50` (`advertisedSnapshot`) and `:1283` (`routeClaimFor`) |
| 3 | `internal/relay/relay.go:910-918` | `ParseFrame` + `relay_register` on a binary first message | channel classification (nested relay vs agent), not payload content |
| 4 | `internal/relay/relay.go:1064-1070` | nested-relay control | channel mapping for chaining |
| 5 | `internal/relay/relay.go:614-620` | `readRegistrationAnswer` | the relay's own registration answer |

Sites 1, 3, 4, 5 are control-plane and never see an agent payload. Site 2 is the only agent-payload read, it is **ciphertext-blind under any active posture** (M7), and after this design it stays blind for a different reason (the registration is L3-sealed, §2.4).

The copying half, verbatim:

| direction | code | what it does |
|---|---|---|
| agent → server | `relay.go:1216-1236` | `_ = msgType` (`:1221`); `frame := MakeFrame(r.magic, ch.ID, data)` (`:1224`); `r.upstream.WriteMessage(websocket.BinaryMessage, frame)` (`:1234`) — `data` untouched |
| server → agent | `relay.go:530` → `:576-586` | `ParseFrame` consumes 5 header bytes; `ch.Conn.WriteMessage(websocket.TextMessage, payload)` (`:580`) — payload verbatim |

Both directions preserve the bytes. A four-frame handshake plus an L3-sealed registration crosses a hop with no relay source change. **This is the same proof P31-40 §1.2 made for Phase A; it is re-measured here, not inherited.**

### 1.5 What this candidate does NOT get for free (the part P31-40 left open)

P31-40 designed the offer's *transport* and its *ordering against the first frame*. It did not design what the endpoint does with the derived keys, and it explicitly deferred the record (`:672-675`). Three things are missing between "the endpoint received a hello" and "a frame opens under L3":

1. a **channel-backed `Conn` shim** — `negotiateSealedHandshake` takes `*websocket.Conn` (`agent_sec.go:351`) and writes with `conn.WriteMessage(websocket.TextMessage, …)` at `:397` and `:545`, and reads the finish with `conn.ReadMessage()` at `:407-414`. On a relayed channel the write target is `vc.WriteMessage` (`relay_ws.go:238-253`, which frames with `magic|chanID`), and there is no blocking read — the frame arrives on the session's read loop. P31-40 §2.2 named the seam; this leg fixes its exact shape (§6.2).
2. a **record keyed by a name the agent can use in its own AAD** — M6. §2.
3. a **state that says "a handshake is in progress on this channel"**, because the frame that follows `sec_sealed` arrives before the channel has an id (§6.3).

---

## 2. Q2 — THE TWO-NAME PROBLEM

A relayed channel has, at different moments, three names:

| name | who can compute it | where it exists today |
|---|---|---|
| `name` (bare) | the agent (`cfg.Name`), the server (from `hello.AgentID` or `info.Name`), the relay (from the first frame, when readable) | the transcript's `agent_id`; the agent's L3 AAD (`agent.go:419`) |
| `relay/<link>/<name>` | the server only (`relay_ws.go:829`) | the registry id, the route, the UI, `TestP3161`'s `composed` |
| `relay/<link>/ch<n>` | the server only (`relay_blind.go:117-119`) | the pre-registration principal; `TestP3161`'s `principal` |

`TestP3161_RelayedEndpointRecordUnderEitherChannelName` (`p3161_relayed_l3_endpoint_test.go:115-148`) already pins that **the dispatch must find a record under either of the first two** and that the fleet token must not open the channel when a record exists. It is green at this head. The design must not regress it.

### 2.1 DECISION D-L3-62-01 — the record's **map key** is the composed id, composed at handshake time

At the endpoint, the offer arrives on a concrete `*relaySession`, so `session.relayID` is in scope when the hello is consumed. The record is therefore keyed:

```
key = relayIDPrefix + session.relayID + "/" + hello.AgentID      // relay/<link>/<claimed name>
```

matching the composition `relay_ws.go:829` performs at registration, and the composition `clientID` performs in the relay (`internal/relay/relay.go:74-76`).

Why compose at handshake instead of writing under the bare name and renaming at registration (P31-40 Step 6):

- **the bare name is not unique across links.** Two links each carrying an agent named `victim` are two principals and would collide in one map keyed by `"victim"`. The composed id is unique by construction (P31-25B: one relay_id is one principal).
- **it removes the window the rename existed to cover.** P31-40's rename was designed for a world where the composed id is not known until registration. It is known here — the link the offer rode is the link.
- **it keeps `recordSealedState` as-is.** The no-op (M8) stays a no-op, and no direct-path call site changes. Smaller diff, one fewer thing to get wrong.

Consequence: between the hello and the registration there is already a live record under the composed id. `AgentSecState(composed)` would answer `"sealed"` only while the transport is live (`agent_sec.go:237-255` requires `s.conns[agentID]`), and `s.conns` is written at registration (`relay_ws.go:946`), so the row cannot read `sealed` before the channel is addressable. **No projection is leaked.**

### 2.2 DECISION D-L3-62-02 — the record carries **two** ids: `agentID` (map key, composed) and `aadID` (bare, from the transcript)

This is the decision no prior artefact states, and it is the one a coder will otherwise get wrong in a way that looks like a key bug: with a single `agentID` field, the endpoint builds `L3AAD(composed, …)` while the agent builds `L3AAD(bare, …)` (`agent.go:419`), the GCM tag fails on **every** frame, and the symptom is "L3 does not work on relays" with no refusal that names the cause.

```
internal/server/l3_terminus.go:64-83  (proposed)
type sealedL3Session struct {
	agentID   string   // map key: relay/<link>/<name> on a relayed channel, bare on a direct one
	aadID     string   // the agent_id the AAD MUST carry: hello.AgentID on a relayed channel,
	                   // identical to agentID on the direct channel
	...
}
```

Rules:
- `L3AAD`, `SealL3`, `OpenL3` are called with **`rec.aadID`**, never `rec.agentID` (`l3_terminus.go:208`, `:228`, `:338`).
- logging, ledger construction and the replay audit keep `rec.agentID` (the addressable id) — `l3_terminus.go:217-222` already names the composed id in its audit line, which is the one an operator can look up.
- **an L3 frame sealed with the composed id must NOT open.** Negative control: same keys, AAD built from `rec.agentID`, expect a tag failure. Without that cell, a coder who "helpfully" tries both ids passes the positive cell and silently accepts a replay surface where the addressable id is also a valid AAD.

### 2.3 DECISION D-L3-62-03 — the relayed session's AAD `channel_id` is **0**, and the binding is the key

M6: the agent cannot learn its channel id, and any party that tells it is a party that holds the fleet token, i.e. the adversary. A channel id supplied by the relay is therefore not a binding — it is a value the adversary chooses.

What is actually bound, and it is stronger: **the L3 session is per-channel by construction.** One channel runs one handshake, produces one secret, one key set, one ledger. A frame sealed on channel A cannot open on channel B because B's record holds a different secret — the tag fails before any AAD field is consulted. With the exactly-next ledger (P31-12D §3.2, `session/l3.go:316-322`), replay within the channel fails too.

So the AAD's `channel_id` field on a relayed session is **0 on both sides**, and the doc comment on `sealedL3Session.channelID` (`l3_terminus.go:74-78`, "on a relayed channel it is the channel number") must be corrected: it is the channel number on the *server's* direct path only (where it is 0 anyway), and 0 on a relayed channel because the sender cannot know otherwise.

Delta this forces, stated so the coder does not discover it as a test failure: **`TestP3161_*` record with `chanID = 7` / `4` and seal with the same value** (`p3161_relayed_l3_endpoint_test.go:35-38`, `:116-126`). Those cells assert the *dispatch's* name resolution and the no-fallback rule, not the AAD's channel value; they are re-pointed to `0` with a comment saying why. Their assertions (verdict, opened name, fleet-token drop) are unchanged, so the cells lose no power. Any cell that keeps a non-zero channel id while the agent hardcodes 0 is a cell for a wire that will never exist.

### 2.4 DECISION D-L3-62-04 — the registration is **L3-sealed**, and that requires a direct-path change

`writeRegistration` (`internal/agent/agent_sec.go:663-676`) writes the registration **raw** (`conn.WriteMessage(websocket.TextMessage, data)`) whenever a sealed session is live. That exists for one reason: the direct server reads it with `conn.ReadMessage` + `json.Unmarshal` immediately after the handshake (`server_ws.go:298-312`), so an E2E-sealed frame there would be parsed as ciphertext.

Two facts make "raw" unacceptable on the relayed path:

1. **raw is cleartext on the wire.** Not "E2E-off"; *plaintext on a socket the relay copies*. The registration carries `name`, `version`, `os`, `arch`, `mode`, `capabilities`, `protocol_version` (`protocol.AgentInfo`, `internal/protocol/messages.go:280-288`). Today, on a sealed direct session, that metadata crosses the network unencrypted — a defect the relayed leg surfaces and that the health of the direct path hides.
2. **the row-1 cell cannot pass with it.** The cell captures the first channel payload that is *not* a cleartext envelope and opens into an `agent_info` (`p3151_relay_decrypt_test.go:317-370`). If the registration goes raw, the only `agent_info` on the wire is cleartext JSON, `readRelayedFrame` reports `Cleartext=true`, the capture skips it, and the cell dies with `FIXTURE: no sealed agent_info frame was captured` — a fixture failure, i.e. the design would have made its own target cell unfalsifiable.

**Decision:** the agent seals the registration whenever an L3 payload session is live (`liveL3() != nil`), and **both** readers ask L3 first:

| reader | today | after |
|---|---|---|
| direct, post-handshake (`server_ws.go:298-312`) | raw read, `json.Unmarshal` | try `decryptAgentPayloadL3(agentID, bytes)`; if `l3 && err == nil` use the plaintext, else fall back to the existing raw parse |
| relayed, endpoint (`relay_l3_endpoint.go:99`) | L3-first dispatch already | unchanged |

The direct fallback is not a downgrade path: the L3 attempt only *adds* a reader for a frame the old code would have refused to parse at all, and a failed L3 open on a channel that has a record returns `relayedOpenL3Drop`-equivalent behaviour (drop, `l3` true) rather than raw. Cost: one extra code path on a critical parse, guarded by a cell that drives a v1.20.5-style agent (no handshake, raw registration) and asserts it still registers.

Note the ordering this preserves: `recordL3Session` at `agent_sec.go:509` runs **before** the ack at `:545`, so on the direct path the record exists before the agent can seal anything under it — Q5's invariant holds there for free.

### 2.5 The mismatch rules — three kinds, three different answers

| mismatch | answer | why not the other |
|---|---|---|
| `hello.AgentID` ≠ `env.Result.name` at registration | **fail the link** (`refuseRelayChannel`, which notifies and releases, `forward_policy.go:812-815`) and `dropL3Session(composed)` | the record is keyed by the hello's name; registration builds a different composed id; leaving both would let a frame whose AAD matches the un-registered name open a channel the registry never admitted. A frame-level drop would leave the channel alive under keys for an identity nobody admitted — the F3 shape |
| AAD id ≠ `rec.aadID` (frame sealed under the wrong name) | **drop the frame**, channel untouched | this is a wrong-key/injector case, indistinguishable from a forgery; P31-56's rule (`l3_terminus.go:230-234`, "one attempt, one answer") already covers it and does not advance the ledger |
| seq reuse / gap on an authentic frame | **fail the link** (`l3LinkFault`) | already implemented (`l3_terminus.go:213-223`); the ledger is exactly-next and cannot be repaired in place |

Additionally: **a second handshake for an already-recorded composed id must be refused**, not silently overwritten. `recordL3Session` overwrites unconditionally today (`l3_terminus.go:99`). Two channels claiming the same name on one link are two sessions for one principal; the second would reset the first's keys and ledger, and the first channel's frames would start failing as forgeries. Refuse the second offer with a named code and release that channel. (Same shape as P31-25B's "one relay_id is one principal".)

---

## 3. Q3 — WHAT THE RELAY STILL SEES, stated as the regression it is

P31-40 §1.3's form: a table of what the hop reads, then the cost named as a cost, not as "residual risk".

### 3.1 Before (measured, M3)

The hop holds `sha256(token)`. It opens every agent-ward frame on every channel it forwards: the registration, every command response, every tunnel byte. Row 1 recovered 297 bytes of the victim's `agent_info` from a 325-byte payload it was in the middle of copying.

### 3.2 After

| item | readable by the hop | how |
|---|---|---|
| `agent_info` / registration metadata | **NO** | L3-sealed (§2.4) |
| agent→server application payloads (exec results, file bodies, tunnel data, pongs) | **NO** | L3, `k_c2s_agent` (`session/l3.go:205-233`) |
| server→agent commands, credentials, token inits, pings | **NO** | L3, `k_s2c_agent` (`l3_terminus.go:310-345`) |
| `sec_hello` body (`eph_a`, `cnonce`, `minter_id`, `agent_id`, `agent_pub`, `ts`) | **YES** | it is written through `writeMessage` (`agent_sec.go:351`) under the **fleet** key, which the hop holds |
| `sec_challenge` body (`eph_s`, `snonce`, `server_id`) | **YES** | same — the server's answer must be readable by the agent before any L3 key exists |
| `sec_finish` body (`sig_a`) | **YES** | same window |
| `sec_sealed` body (`server_pub`, `sig_s`, `transcript`, `kdf`, `sec_state`) | **YES** | same window |
| the ECDH shared secret, the L2 keys, the L3 role keys | **NO** | requires one of the ephemeral private keys, which never leave `agent_sec.go:479` and `:479-499` respectively |
| link id, channel id, frame lengths, timing, frame counts | **YES** | framing (`mux.go:205-220`, `MakeFrame`) |

So: **the hop stops reading work and keeps reading the handshake.** That is a strict improvement over M3 (everything → handshake only) and it is not blindness. Stated as a regression cost, in the same voice as P31-40 §1.3:

- a hop that logs handshake frames learns **which named agent is on which channel of its own link**, and which server id it is sealing to. It could not do that on an E2E link before M7 anyway (the first frame was already ciphertext), but on a **plaintext-posture** deployment (`--e2e=false`, and `--agent-sec=dual`) it is new: today it reads the `agent_info`; after, it reads the hello, and learns the same name from `agent_id`.
- it learns `sig_a`. P31-12D §5.4's W1 claims a relay can use `sig_a` to sign a fresh transcript "with the agent's K2, which it can obtain exactly because it can decrypt the agent's own sec_finish". **That is wrong and should be corrected before anyone builds on it:** a signature does not yield its private key. What the relay can do with `(T, sig_a)` is replay it — and `T` is per-attempt by construction (`agent_sec.go:375-384` generates a fresh `eph_s` and `snonce` on every attempt, so a replayed `sig_a` verifies against nothing). The loss is unlinkability and metadata, not authentication. The successor that closes the metadata is P31-12E's subscriber-only key (relay holds neither the token nor the session), and this design neither implies nor depends on it.
- the hop can still **drop, delay, reorder across channels, or replay**. Dropping is a denial of service it could always perform (it carries the bytes). Replay is now refused (§2.3). Cross-channel reorder is not a payload hazard because each channel has its own ledger.

### 3.3 What is deliberately NOT claimed

The design does not claim the hop "cannot identify the agent". It claims the hop cannot read the agent's **work**, and it names the handshake as the place where its knowledge stops.

---

## 4. Q4 — D2 COUPLING: which option this design assumes, and what breaks under the other

P31-40 §8 D2 offers (a) accept that a handshaking channel loses its advertised child and its route claim, or (b) a ~4-line relay change caching the first frame whose `.result.name` is non-empty instead of the literal first frame (`relay.go:929`).

**This design ASSUMES (a)**, and on an E2E link it costs nothing at all, because M7 shows the name is already unavailable there: `ch.FirstFrame` is ciphertext, `clientNameFromFirstFrame` returns `""`, the channel is skipped (`relay.go:51-56`) and `routeClaimFor` returns nil (`:1279-1292`). Nothing regresses; the loss predates the design.

What exactly breaks under **(b)**:

- nothing in this design depends on (b), and (b) is orthogonal — it reads a *name* out of a frame, never the handshake, so blindness survives. It would restore `advertised_children` and the `route` header for handshaking channels **on a plaintext-posture link only**, because on an L3-sealed channel the registration is ciphertext (M5/§2.4) and no frame on that channel carries a readable name. A relay that caches "the first frame whose name is non-empty" therefore caches **nothing** on a sealed link.
- (b) also has a hidden cost the D2 text does not name: `FirstFrame` is *replayed* to the upstream after an uplink reconnect (`relay.go:786-798`, replay at `:797`). If the cached frame is the registration rather than the first frame, the replay changes which frame the server re-admits on. Under this design that is the L3-sealed registration, which the endpoint opens at seq 1 of a ledger that has already consumed seq 1 — a link fault, so (b) would turn an uplink bounce into a `l3LinkFault` rather than a re-registration. **So (b) is not free in this world; it is actively hostile to it.** If an operator wants the advertised child back, the correct change is a relay-side *announcement* derived from `channel_open`'s route claim, not a replayed payload.
- the D-L3-06 ordering (registration before offer) would make (b) work — because the first frame would be a readable registration again — and that is precisely the ordering §5 rejects, because it hands the frame that establishes the key to the party the key excludes.

**Assumption recorded as decision D-L3-62-05.** No relay change is required by this design; no relay change is permitted by it.

---

## 5. Q5 — THE FRAME-ORDER INVARIANT

### 5.1 The invariant, stated so it can be checked

> **INV-L3-62-A.** On a relayed channel, a frame sealed under L3 may not be written before the endpoint has recorded the session, and the endpoint must record it before it writes `sec_sealed`.

Three clauses, three mechanisms:

1. *the agent seals only after `sec_sealed`* — it has no keys before `agent_sec.go:491`, and `liveL3()` returns nil until `st.live` is set at `:604`; `writeMessage`'s L3 branch (`agent.go:379-391`) is therefore unreachable during the exchange;
2. *the endpoint records before it writes the ack* — `recordL3Session` at `agent_sec.go:509` precedes `conn.WriteMessage(conn, ack)` at `:545`, so a frame that arrives one RTT after the ack always finds a record;
3. *a handshake frame is not an L3 frame* — the handshake frames are fleet-sealed, not L3-sealed, so the L3 dispatch is never asked to open one (this is what the `handshaking` channel state in §6.3 exists to keep true, and it is where a coder will otherwise break the invariant).

### 5.2 The named failure mode when it is violated

A frame arrives at the endpoint with L3 framing and no record. `openRelayedEndpointFrame` asks `decryptAgentPayloadL3` (`relay_l3_endpoint.go:99`), which finds `rec == nil` (`l3_terminus.go:180-184`) and takes the **posture** path: `decryptAgentPayload` tries `sha256(token)` on an L3-framed payload, fails, returns `l3=false, err != nil` → verdict `relayedOpenNoKey` (`relay_l3_endpoint.go:109`) → site 1 **refuses the channel by name** with `E2E_KEY_REQUIRED` and releases the slot (`relay_ws.go:657-672`).

That is the correct answer and it must be stated as such: the failure is **loud, immediate, and channel-scoped**, not a silent downgrade. What it must never become, and what the coder brief forbids explicitly: a fallback that tries the token after L3 fails, or an attempt to open an L3 frame under the token "just in case". Both would make "wrong key" indistinguishable from "cleartext", which is P23-14 (b)'s rule and the reason the row-1 cell exists.

### 5.3 Why the carrier is not reopened

P31-40 §1.4 rejected channel-0 on three measured counts. Re-measured at this head, all three still hold: channel 0 is per-link with no routing key (the relay allocates channel ids per downstream agent, `mux.go:205-220`); an unknown channel-0 type is dropped after three names (`relay.go:539-572`, names at `:546`/`:554`/`:568`), so a control-carried handshake needs a relay release to function at all; and the server has no per-channel control path — `handleRelayControl` (`relay_ws.go:982-1200`) switches on registration/close/advertise/revoke, none of which carry a per-agent exchange. **No new measurement contradicts any of the three, so the rejection stands unmodified.**

---

## 6. THE SEQUENCE, FRAME BY FRAME

### 6.1 The exchange

| # | frame on the channel | writer | key it rides | endpoint state after | agent state after |
|---|---|---|---|---|---|
| 1 | `sec_hello` | agent (`agent_sec.go:351`, `writeMessage` → fleet-sealed) | fleet | `handshaking`, hello held on the `*virtualConn` | awaiting answer |
| 2 | `sec_challenge` | endpoint, via the channel shim (`vc.WriteMessage`) | **fleet-sealed** (see §6.2) | `handshaking` | derives keys (`:479-494`) |
| 3 | `sec_finish` | agent (`:414`, raw on the direct path — **fleet-sealed here**) | fleet | verifies `sig_a`, derives, records L3 under the composed id | awaiting ack |
| 4 | `sec_sealed` | endpoint, channel shim | fleet | `sealed-pending-registration` | `live` set (`:604`), L3 keys live |
| 5 | `agent_info` | agent (`writeRegistration`, **L3-sealed** per §2.4) | L3, `k_c2s_agent`, seq 1 | opens under L3, enters today's registration block at `relay_ws.go:773` unchanged | — |

`vc.agentID` stays `""` until frame 5, so every admission check (nameless `:798`, name shape `:809`, route verify `:839`, deny `:853`, `admitInbound` `:863`) runs at exactly the point it runs today, on the id the server builds at `:829`. **No admission gate moves.** That is P31-40 §4.1's property, preserved.

### 6.2 The shim, exactly (the part P31-40 left as "a seam")

`negotiateSealedHandshake` needs two verbs the channel does not have:

```
write(v any)        ->  marshal, then vc.WriteMessage(websocket.BinaryMessage, encryptAgentFrame-equivalent)
readFinish()        ->  the next payload delivered to this channel by the session read loop
```

- **write**: the direct path writes plaintext `TextMessage` (`agent_sec.go:397`, `:545`) because the direct agent reads raw. The relayed agent's read loop decrypts **everything inbound** when E2E is active (`agent.go:776-782`: `a.e2eMgr.Decrypt(msg)` on every message, `msgType` is only a transport label — the P23-13/P28-09 finding). A plaintext challenge down a relayed channel would fail GCM, be skipped at `:780`, and the agent would never answer — a 3-second `secOfferWait` (`agent_sec.go:97`) timeout that looks like "the server ignored the offer". So on a relayed channel the challenge and the ack are written **fleet-sealed**, exactly like `relay_ws.go:1472` already does for a relayed pong. One line of reuse, not a new cipher.
- **read**: there is no `ReadMessage` on a `virtualConn`. The finish arrives on the session's read loop (`relay_ws.go:518-`). The shim holds a one-slot channel the loop delivers into while the channel is `handshaking`; the handshake goroutine blocks on it under `secHandshakeTimeout` (10s, `agent_sec.go`). This is a **blocking read on the session's own goroutine**, so the handshake must run on a goroutine of its own — never inline in the read loop — or a peer that offers and goes quiet stalls the whole link. Bound by the same `secHandshakeTimeout` and aborted on `channel_close` (`relay_ws.go:1104`) and on `cleanupRelaySession` (`:1233`).

### 6.3 The channel state, and why it is not optional

A `*virtualConn` gains one field:

```
secPhase  // "" (default) | secPhaseHandshaking | secPhaseSealedPendingRegistration
```

The read loop's dispatch order becomes:

```
1. vc.secPhase == handshaking  ->  open with the FLEET key only, deliver to the handshake's read slot,
                                  never to sealedOffer's caller, never to openRelayedEndpointFrame
2. else                        ->  today's order, unchanged: cleartext rule (:598), blind admission (:609),
                                  openRelayedEndpointFrame, admission
```

Without step 1, frame 3 (`sec_finish`) is offered to the **arrival** dispatch and it does not merely get refused — it gets **admitted as a phantom agent**. Traced through the exact code at this head:

1. `sec_finish` is fleet-sealed (§6.2), so `readRelayedFrame(payload)` on the raw bytes returns `Cleartext=false` → the blind branch at `relay_ws.go:609` fires while `vc.agentID == ""`. With no deny list in force it falls through to `:632`; `forwardPolicyFor(principal)` is not `PolicyRelayAll` for a terminating hop, so it takes the ENDPOINT branch at `:640`.
2. No record exists yet — it is written *after* the finish verifies (`agent_sec.go:491` is after `:472`) — so `decryptAgentPayloadL3` takes the posture path (`l3_terminus.go:180-184`) and `decryptAgentPayload` opens the frame under the fleet key (`server_ws.go:75-84`). It succeeds: this is a fleet-sealed frame by construction.
3. `readRelayedFrame(plain)` sees `{"type":"sec_finish","result":{"type":"sec_finish","sig_a":"…"}}`. That `Result` **decodes cleanly into `protocol.AgentInfo`** with every field zero, so `Cleartext=true` and `Named=true`, `Info.Name=""` (`relay_blind.go:88-104`). Verdict `relayedOpenOK` — the dispatch is satisfied.
4. The cleartext admission block at `:773` then runs with `frame.Named == true` and `info.Name == ""` → `bare := info.Name` is `""` → `agentID = fmt.Sprintf("relay-%s-ch%d", …)` (`:824-827`) → composed as `relay/<link>/relay-<link>-ch<n>`. `admitInbound`, `registry.Register`, a minted identity (`:895`), `s.conns[agentID] = vc` (`:946`), a route — **a registry row and a live conn for an agent that does not exist**, built out of a signature frame.

That is P31-40 §0.3's "zero `AgentInfo`" branch arriving through the front door. Two things must be said precisely about it, because overstating the novelty would be as wrong as missing it:

- the *shape* — a nameless sealed arrival minting `relay-<link>-ch<n>` — is pre-existing and deliberate: `relay_ws.go:798` refuses a nameless arrival only while a deny list is in force (P31-33's backward-compatible branch), so a nameless sealed client already gets a minted id at this head. §6.3 does not introduce that.
- what is *new and specific to a handshake* is that the frame consumed this way is the one the exchange is waiting for. After the phantom admission `vc.agentID` is no longer `""`, so the real registration on frame 5 no longer enters the registration block at `:773` at all — it is routed to `processAgentMessage(vc.agentID, env)` as if the channel were long since admitted. The handshake can then never complete, and the channel ends up addressable under an id derived from a signature frame while the agent it actually carries is not the agent registered.

So the state is not a nicety: **without it, a relayed channel cannot handshake at all**, and the observable is a phantom registry row plus an agent whose registration was misrouted — not a refusal an operator can read.

With step 1, the finish never reaches the application dispatch: it is delivered to the handshake's read slot, verified at `agent_sec.go:472`, and only then does a record exist for frame 5.

`secPhase` is cleared on every exit: admission (frame 5 completes), refusal (`refuseRelayChannel`), `channel_close`, `cleanupRelaySession`, and `secHandshakeTimeout` expiry. A `virtualConn` whose phase outlives its channel is the F3 shape in the handshake key.

---

## 7. FAILURE PATHS, component by component (designed first)

| component | how it fails | what happens | what the operator sees |
|---|---|---|---|
| offer arrives, server posture `off` | `agentSecAdmitsSealing()` false (`agent_sec.go:214`) | not read at all; frame 1 falls through to today's registration path (`relay_ws.go:773`); an L3-sealed registration on such a server is `relayedOpenNoKey` → channel refused | `E2E_KEY_REQUIRED` refusal with the no-key reason |
| offer arrives, no pin for the agent | `ErrNoPin` at `agent_sec.go:472` (`VerifyPerPeer`) | one named refusal, channel released (`forward_policy.go:812-815`), no record written | `PEER_ADMITTED_DENIED` + `classifySealRefusal` (`:598-611`) |
| offer arrives, pin mismatch | `ErrPinnedKeyMismatch` | same, closed | `PEER_ADMITTED_DENIED` |
| peer offers then goes quiet | `secHandshakeTimeout` (10s) | handshake goroutine returns, refusal written, channel released, `secPhase` cleared | named refusal + released slot |
| ack write fails (`sec_sealed`) | `agent_sec.go:545-548` | **today: L2 dropped, L3 left live (M9).** After: `dropL3Session` alongside | log line + no record |
| registration arrives fleet-sealed while a record exists | `l3_terminus.go:228-233` | frame DROPPED, no second attempt | `l3Refusals` bounded counter + one line |
| registration name ≠ hello name | §2.5 | channel refused, record dropped | `PEER_ADMITTED_DENIED`-class refusal |
| second handshake, same composed id | `recordL3Session` collision (§2.5) | second offer refused, that channel released, first channel untouched | named refusal |
| seq gap / replay on authentic traffic | `l3LinkFault` (`l3_terminus.go:213-223`) | channel torn down, nothing diagnostic to the peer | five-field local audit line |
| relay socket dies mid-handshake | session teardown (`relay_ws.go:493`/`:525` → `cleanupRelaySession:1233`) | handshake aborted via its own `done`, record dropped before the conns entry is swept | `[server] relay <id> disconnected` + no record |
| revocation lands mid-handshake | `closeSessionsFor` (`revoke_enforcement.go:440-553`) drops sealed + L3 state first (`:456`, `:464`) then tears the channel | no window where keys outlive the socket | the existing `revoke: dropped …` lines |
| uplink reconnect, relay replays `FirstFrame` | `relay.go:786-798` | the replayed hello is a stale offer; the endpoint generates fresh `eph_s`/`snonce` (`agent_sec.go:375-384`), the agent's `sec_finish` never arrives, timeout → refusal → the agent re-dials and re-handshakes | one refusal per bounce, self-healing (P31-40 §3.6, unchanged) |

One thing this table makes visible: `releaseRefusedRelayChannel` (`relay_ws.go:1185-1224`) and `cleanupRelaySession` (`:1233`) do **not** call `dropL3Session` — measured (`grep dropL3Session` returns only `revoke_enforcement.go:464`, `server_ws.go:631`, and the definition). On the relayed path that is a leak of exactly the keys this design creates. **Required delta, §9 Step 7.**

---

## 8. EDGE CASES (named before the happy path)

**E1 — two links, the same bare agent name.** Record map keyed by the composed id (§2.1) so they are two entries; the bare name is only ever an AAD value and never a map key. Mutation that proves the design: key by `hello.AgentID` instead → link B's handshake overwrites link A's record, and link A's next frame fails its tag. Cell: two links, one name, both channels keep opening.

**E2 — two channels, one link, the same name.** Collision on one composed id. Refused (§2.5); the first channel keeps its record and ledger. Cell: second channel gets the named refusal, first channel's next frame still opens at its next seq.

**E3 — a v1.20.5-line agent behind a relay.** It never offers. `sealedOffer(env)` is false on its `agent_info` (`agent_sec.go:329-341`, type mismatch), the handshake branch is not taken, and `relay_ws.go:773-975` runs byte-identically — including `relayedOpenNoKey` → fleet-token open, because no record exists. Row reads `payload_seal=v0` (`l3_terminus.go:146-168`). This must be a cell, not an assumption: it is the deployment the fleet actually has.

**E4 — a channel that is carried, not terminated.** `forwardPolicyFor(principal) == PolicyRelayAll` (`relay_ws.go:632`) — the carry branch (`:686-712`) never consults a key and never enters `secPhase`. A handshake on such a channel terminates at the hop that serves it, one link further up, with the composed id built from **that** link's id. Because the AAD id is the bare name (§2.2), no hop count changes the transcript. Cell: a two-hop chain (`TestP2108_TwoHopChain` shape) seals end-to-end and the intermediate hop logs no key use.

**E5 — the agent reconnects while the endpoint's record is live.** Teardown order: `dropL3Session` before the conns entry is deleted (`server_ws.go:631` sits inside the deferred teardown, before the `relay_ws.go` sweep for the relayed path — §9 Step 7 adds the relayed calls). A reconnecting agent must find **no** record (fresh seq from 1) or the ledger's exactly-next rule would refuse its first honest frame. Cell: kill the agent socket, reconnect, assert the first frame at seq 1 opens.

**E6 — posture `require`.** `payloadSealFloorRefusal` (`payload_seal_posture.go:112-125`) has exactly one call site, the direct arrival (`server_ws.go:427`). A relayed peer that never reaches v1 is **not** floor-refused today — measured: no relayed caller. That is a hole in a shipped flag: `--payload-seal=require` does not bind the relayed transport. **Required delta** (one call site at `relay_ws.go`, before `admitInbound` at `:863`), or the flag's own doc comment (`:18-21`, "a peer that does not reach v1 is REFUSED BEFORE REGISTRATION") is false for every relayed agent.

---

## 9. CODER-READY STEPS — file, cell, and the mutation that proves the cell is not decorative

Ordered; each is independently shippable. Step 6 is the defect fix from M9; Step 7 is the leak from §7; Step 8 is the flag hole from E6. None of them re-decides anything in §1–§5.

### Step 1 — the record carries `aadID` (`internal/server/l3_terminus.go`)

Add `aadID string` to `sealedL3Session` (`:64-83`); `recordL3Session(agentID string, keys *session.L3RoleKeys, channelID uint32)` gains a fourth parameter `aadID string`; when empty it defaults to `agentID` (so every existing call site — `agent_sec.go:509`, `p3156:91`, `p3161:38`,`:123` — stays correct without edits where the ids are equal). Use `rec.aadID` in `L3AAD`/`SealL3`/`OpenL3` at `:208`, `:228`, `:338`; keep `rec.agentID` in the ledger, the audit line `:217-222`, and the map key.

- **Cell** `TestP3162_RecordCarriesBothIds`: record under composed with `aadID = "victim"`; a frame sealed with `"victim"` opens; the same keys sealed with the composed id **does not** (expect a tag failure, not a seq fault).
- **Mutation**: pass `rec.agentID` to `OpenL3` instead of `rec.aadID` → the positive half goes red.

### Step 2 — compose at handshake (`internal/server/relay_sec.go`, NEW FILE)

`recordL3Session(relayIDPrefix+session.relayID+"/"+hello.AgentID, l3keys, 0, hello.AgentID)`, called on the relayed offer path only. Refuse a collision on an existing key (§2.5) with `RELAY_CHANNEL_ALREADY_SEALED`.

- **Cell** `TestP3162_RecordKeyedByComposedIdAtHandshake`: after the offer/finish/ack completes and **before** registration, `l3Session("relay/<link>/<name>") != nil` and `l3Session("<name>") == nil`.
- **Mutation**: key by `hello.AgentID` → E1's two-link cell goes red.

### Step 3 — the channel shim + `secPhase` (`internal/server/relay_sec.go`, `relay_ws.go`)

Three verbs over `*virtualConn`: `writeSealed(v any)` (marshal → `encryptAgentFrame` → `vc.WriteMessage`), `deliverFinish([]byte)` (one-slot, non-blocking, drops on full like `Channel.QueueMessage`, `mux.go:302-309`), `abort()`. `secPhase` field + the dispatch order of §6.3. Handshake runs on its own goroutine under `secHandshakeTimeout`, aborted from `channel_close:1104`, `cleanupRelaySession:1233`, `releaseRefusedRelayChannel:1185`.

- **Cell** `TestP3162_RelayedAgentNegotiatesL3`: real relay (`p3151` rig shape), agent with `AgentSec=dual`, `AgentSecMinter` and `AgentSecServerPin` set, server pin installed (`SetAgentSecPin`, `agent_sec.go:220`) — assert `srv.l3Session("relay/<link>/<name>") != nil`, `srv.AgentSecState(composed) == "sealed"` once registered, and `srv.AgentPayloadSeal(composed) == PayloadSealV1`.
- **Cell** `TestP3162_FinishIsNotOfferedToTheDispatch`: deliver a fleet-sealed `sec_finish` while `secPhase == handshaking` and assert the channel is **not** refused (the §6.3 failure mode).
- **Cell** `TestP3162_FinishNeverBecomesAPhantomRegistration`: drive a fleet-sealed `sec_finish` onto a channel with no record and no `handshaking` state (the pre-fix behaviour) and assert the phantom id `relay/<link>/relay-<link>-ch<n>` is **not** in the registry — the cell is the negative control for §6.3, and it is RED on the unpatched tree.
- **Mutation**: remove the `handshaking` branch → the second cell goes red (honest frame refused) **and** the phantom cell goes red (a signature frame registers an agent).

### Step 4 — the registration is L3-sealed, both readers ask L3 first (`internal/agent/agent_sec.go`, `internal/server/server_ws.go`)

`writeRegistration` (`:663-676`): seal when `liveL3() != nil`, else keep today's behaviour exactly. Direct reader (`server_ws.go:298-312`): try `decryptAgentPayloadL3(sealedFor, next)`; on `l3 && err == nil` use the plaintext; on `l3 && err != nil` **refuse** (do not fall back to raw); else parse raw as today.

- **Cell** `TestP3162_SealedRegistrationIsNotCleartext`: on a live sealed direct session, capture the registration bytes at the socket and assert they are not parseable as JSON (they are L3-framed).
- **Cell** `TestP3162_LegacyRawRegistrationStillParses`: a client that never handshakes registers exactly as at `709b69b` (the E3 path) — the fallback must not regress it.
- **Mutation**: skip the L3 attempt in the direct reader → the first cell goes red at the parse (`agent_info` decoded from ciphertext fails).

### Step 5 — `channel_id = 0` on relayed sessions, and the cells re-pointed

`recordL3Session(…, 0, …)` for relayed (§2.3); re-point `p3161_relayed_l3_endpoint_test.go:35-38` and `:116-126` to `0` with a comment naming M6. Their assertions do not change.

- **Cell** `TestP3162_RelayedAADChannelIsZero`: the agent's first L3 frame (sealed with `channelID = 0`) opens at a record whose `channelID` is the channel number — this must **fail**, i.e. the cell asserts the design does **not** smuggle the channel number in, catching a coder who "fixes" it from `vc.channelID`.
- **Mutation**: record with `chanID` → the cell above goes green when it must be red, and `TestP3162_RelayedAgentNegotiatesL3` goes red on the tag.

### Step 6 — M9: the ack failure must drop the L3 record (`internal/server/agent_sec.go:522-548`)

Add `s.dropL3Session(hello.AgentID)` beside each `dropSealedSession(hello.AgentID)` in the three post-record failure branches (`:524`, `:529`, `:546`).

- **Cell** `TestP3162_FailedAckLeavesNoKeys`: force the ack write to fail (closed conn after the finish), assert both `l3Session(composed) == nil` and `AgentSecState(composed) == "plaintext"`. **This cell fails on the relayed path today**, before any of this design exists, which is why it is a step rather than a note.

### Step 7 — the relayed teardown must drop L3 state (`internal/server/relay_ws.go`)

`dropL3Session(vc.agentID)` and `dropL3Session(blindChannelPrincipal(...))` in `channel_close` (`:1104-1139`), `releaseRefusedRelayChannel` (`:1185-1224`, inside the `owned` branch), `cleanupRelaySession` (`:1233-1300`, same branch), and `closeSessionsFor`'s relayed sweep already covers the composed id via `:464` before the sweep. Also: on Step 3's handshake abort, drop **both** spellings.

- **Cell** `TestP3162_TeardownLeavesNoL3Record`: negotiate, close the channel, assert `l3Session(composed) == nil` **and** `l3Session(principal) == nil`; same for a relay socket drop.
- **Mutation**: omit the `channel_close` call → the cell reports a surviving record (the F3 shape).

### Step 8 — E6: the floor binds the relayed transport (`internal/server/relay_ws.go`)

Call `payloadSealFloorRefusal(agentID)` immediately before `admitInbound` at `:863` (after the deny check at `:853`, so a revoked peer still gets `FORWARD_AGENT_REVOKED`, not a seal code), and the same before the blind admission at `:689` for a channel that carries.

- **Cell** `TestP3162_RequireBindsRelayedPeer`: `--payload-seal=require`, a relayed agent that never offers → `RefusalAgentSecPinMismatch`, channel released, no registry row.
- **Mutation**: remove the call → the peer is admitted at v0 under a `require` posture, which is the flag lying.

### Step 9 — the anti-drift gate (test only)

A grep-cell in the style of `internal/session/p3106_dark_test.go:55-95`: walk `internal/relay` and fail if any file outside `l1.go` mentions `sec_hello|sec_challenge|sec_finish|sec_sealed|eph_a|cnonce|snonce|agent_pub|sig_a`, or if any file in the package calls `Decrypt`/`Encrypt`/`aes.`. Measured baseline for the cell: both counts are **0** today (M5), so it can ship green without touching the relay.

- **Mutation**: add the string `"sec_hello"` to a comment in `relay.go` → the cell fails. That is the point: the blindness is a property of the package, and the cell keeps it from eroding in a review that "just adds a name read".

---

## 10. DECISIONS

| id | decision | why (evidence) |
|---|---|---|
| **D-L3-62-01** | record map key = composed id, composed at handshake from `session.relayID` + `hello.AgentID` | §2.1: the bare name is not unique across links; the rename P31-40 Step 6 proposed becomes unnecessary because the link is known where the offer arrives; `recordSealedState` stays a no-op and no direct call site changes (M8) |
| **D-L3-62-02** | the record carries `aadID` (bare) beside `agentID` (composed); AAD uses `aadID` | §2.2: the agent hardcodes `cfg.Name` in its AAD (`agent.go:419`), the endpoint composes `relay/<link>/<name>` (`relay_ws.go:829`); one field = every relayed frame fails its tag with no causal refusal |
| **D-L3-62-03** | relayed AAD `channel_id` = 0; channel binding is the per-channel key | §2.3 + M6: the agent cannot learn its channel id, and a relay-supplied id is adversary-chosen; per-channel session keys + exactly-next ledger bind strictly more than the field |
| **D-L3-62-04** | registration is L3-sealed; the direct reader asks L3 first and keeps a raw fallback for the pre-handshake client | §2.4: raw is cleartext on the wire (a direct-path defect the relayed leg exposes), and raw makes the row-1 cell unfalsifiable |
| **D-L3-62-05** | D2 option (a) assumed; **no relay source change** in this design, and (b) is rejected as hostile to the replay semantics | §4: M7 shows the cost is already paid on E2E links; (b) replays `FirstFrame` (`relay.go:797`) and under this design the cached frame would be the L3-sealed registration, turning an uplink bounce into a link fault |
| **D-L3-62-06** | offer first (frame 1), registration frame 5 — **P31-40 §3.2's ordering, not P31-12D D-L3-06's** | §11.1: the two closed artefacts contradict each other; offer-first is the only one that satisfies INV-L3-62-A on the first data frame |
| **D-L3-62-07** | the handshake's only refusal verb is `refuseRelayChannel` | unchanged from P31-40 D-NOREFUSE; it is the one function that notifies **and** releases (`forward_policy.go:812-815`) |

### 10.1 The contradiction this leg resolves (and why it is not a preference)

P31-12D §8 Step 0 states the ordering rule as D-L3-06: *"on the relayed path the offer arrives **after** `agent_info`"*, because *"the first channel frame is what both the server's id construction and the nameless refusal read, and a `sec_hello` there would parse as a zero `AgentInfo` and be refused nameless whenever a deny list is in force."*

P31-40 §1.4 rejects "registration first, handshake after" as a carrier: *"it inverts the property the unit exists to create: P31-12E's record gate has to be answerable AT admission, and a proof that arrives after admission is a post-hoc teardown, not a gate."* And §3.2 fixes offer-first with `vc.agentID == ""` as the pre-registration gate.

Both cannot be implemented. **Neither is a preference: the ordering decides what the first data frame is sealed with.**

- Under D-L3-06 (registration first), frame 5 is the registration and it must be readable by the registration block at `relay_ws.go:773`, i.e. **fleet-sealed or clear** — and the whole point of the unit is that fleet-sealed is readable by the hop. Measured by the cell itself: a fleet-sealed registration is exactly what row 1 recovers 297 bytes from (M3). Shipping D-L3-06 leaves row 1 red *by construction*, and no amount of terminus work can change what the agent already emitted. **This is the same structural reason P31-61 was inert**, one layer up.
- Under offer-first, frame 5 is the registration and it is **L3-sealed** (§2.4), which is the only configuration in which row 1 can go green.

So D-L3-62-06 takes P31-40's ordering. D-L3-06's objection is real but narrower than it looks, and it is answered rather than waved away:

- the nameless refusal (`relay_ws.go:798`) and the name-shape refusal (`:809`) run on the **registration** frame, which is frame 5 instead of frame 1. A client that offers and then declares no name reaches the same code with the same reason, one frame later. No client evades it, and the deny question at `:853` still runs before admission.
- the one case D-L3-06 is genuinely right about: **a deny list in force + an E2E-sealed hello**, which hits the blind branch at `:609-620` (a sealed payload on an unnamed channel while revocations are in force → `blindAdmissionRefusal`) and refuses the channel *before* the hello is ever read. §6.3's dispatch order fixes it: while `secPhase` is empty the first sealed payload must be offered to `sealedOffer` **before** the blind deny branch, because a hello is a handshake frame, not an arrival with an identity to clear. That is a deliberate, named re-ordering of two branches inside the relayed read loop, and it must carry a cell of its own: `TestP3162_OfferReadsBeforeBlindDeny` — deny list in force, sealed hello, assert the channel is **not** refused with `FORWARD_AGENT_REVOKED` and that the handshake proceeds (the denial then applies at frame 5 to the name the registration declares). Without that cell, the design ships an ordering that refuses every sealed handshake on any server with a revocation in force, which is the deployment P31-F3 exists for.

### 10.2 DECISION-NEEDED (operator, not this leg)

**D1 — does a channel that offers but never completes get its slot back?** The design says yes (timeout → refusal → release, F1's rule). The alternative is to hold the slot for a grace period so a slow agent can retry without the relay counting a refusal. Cost of holding: `channel_open` counts `len(session.channels)` against `max_agents` (`relay_ws.go:1009-1016` opening guard; `forward_policy.go:802-811` measured 5 refusals leaving 5 slots), so holding is a denial-of-service lever. **Recommendation: release (as designed).** Recorded because it is an operator-visible fleet behaviour under `max_agents`, not a technical default.

**D2 — the handshake's fleet-key window (P31-12D §5.4 W1's successor).** This design leaves four handshake frames readable by a hop that holds the operator token (§3.2). Closing that requires a key the relay never holds, i.e. P31-12E's subscriber key. **Out of scope, named, and not implied.** No design decision here depends on it.

---

## 11. DEFECTS FOUND ON THE WAY (not this leg's deliverable, but measured)

1. **M9** — a failed `sec_sealed` write leaves the L3 record installed (`agent_sec.go:522-548`). Fixed by Step 6.
2. **Raw registration on the direct path** — `writeRegistration` writes the registration as cleartext `TextMessage` on a sealed session (`agent_sec.go:663-674`), and the direct server reads it raw (`server_ws.go:298-312`). Agent name, version, OS, arch, capabilities cross the network unencrypted on a link whose whole purpose is sealing. Fixed by Step 4.
3. **The relayed transport is outside `--payload-seal=require`** — one call site, direct only (`server_ws.go:427`; E6). Fixed by Step 8.
4. **Relayed teardown never drops L3 state** — `grep -rn "dropL3Session(" | grep -v _test` returns `revoke_enforcement.go:464`, `server_ws.go:631` and the definition; no relayed site. Fixed by Step 7.
5. **The agent's L3 seq is not under a write lock** — `agent.go:379-391` does `rec.seq++` (`:384`), `SealL3` (`:385`), `conn.WriteMessage` (`:390`) with no mutex, while the comment above it (`:376-378`) states the rule that those three must be atomic. Two writers (ping ticker `:813`, command response) can take sequential seqs and write them out of order, which the server's exactly-next ledger reads as a gap and fails the link over. Pre-existing on the direct path; the relayed path adds a third writer (the handshake) and makes the window easier to hit. **Step 3 must hold `a.writeMu` across allocate→seal→write**, mirroring `l3_terminus.go:296-310`'s reasoning on the server side.
6. **P31-12D §5.4's W1 overstates what `sig_a` gives a relay** — a signature is not a key; `T` is per-attempt (`agent_sec.go:375-384`), so `sig_a` cannot be re-used. Corrected in §3.2 so no later unit builds a mitigation for a non-attack.

---

## 12. FUTURE PROJECTIONS

**1 month.** Only relayed agents whose operator set `--agent-sec=dual` *and* provisioned `agent_sec_minter` / `agent_sec_server_pin` handshake; every other relayed channel keeps the v0 fleet key and keeps reading `payload_seal=v0` on its row (`l3_terminus.go:146-168`). Both row-1 and row-2 cells go green for the handshaking subset. The first thing an operator notices is not security, it is `advertised_children` losing entries for those channels on plaintext-posture links — the D2 cost, which §4 shows is already the status quo on E2E links. Expected support load: one question, "why did my child list shrink", answered by the row.

**6 months.** `require` gets turned on for one plant. At that point E6's fix (Step 8) is load-bearing: without it, `require` binds direct agents and silently admits relayed ones, and the operator's mental model ("require means nobody is at v0") is false for exactly the transport that motivated the work. By then the fleet will have mixed v1.20.5 and v1.21-line agents behind relays — E3's cell is the one that keeps that upgrade from being an outage. Second-order: `AgentSecState`/`AgentPayloadSeal` become the two fields an operator reads to answer "is this agent sealed", and their liveness rules (`agent_sec.go:237-255`, `l3_terminus.go:146-168`) mean a row flips to `plaintext`/`v0` the instant the transport drops — so a flapping relay produces a flapping row. That is correct and will still generate one ticket.

**12 months.** Multi-hop chains become real (the relay chain code exists: `relay.go:963-1100`). This design scales to them for free because the AAD id is the bare name and the record is composed at whichever hop terminates — but the *handshake* terminates once, at the serving hop, so a chain has one key exchange and N-1 blind carriers. The projection that matters: **nothing in this design closes the handshake-metadata window** (§3.2). If the fleet's threat model moves from "a relay must not read work" to "a relay must not learn which agent is where", the next unit is P31-12E's subscriber key, and it will need the composed-id record and the `aadID` split from this leg to exist first — they are the substrate it plugs into, not a competing design.

---

## 13. CLAIMS → THE LINE THAT ANSWERS EACH

| claim | answered at |
|---|---|
| the L3 record has one production writer, on the direct path | M1 (`agent_sec.go:509`; `server_ws.go:290` is the only negotiate caller) |
| the relayed path has no handshake *and no consumer was ever built* | M2 (`relay_sec.go` absent; `TestP3140` absent; `secWire` 0) |
| both relayed rows are red at this head, with their plaintext | M3 |
| the suite baseline is 13 FAIL in `internal/server` | M4 (own run, 394.818s) |
| the relay has no crypto surface at all | M5 (both greps = 0) |
| the agent cannot know its channel id | M6 (`agent.go:419`, `agent_sec.go:504`; relay never writes it downstream: `:580`, `:697`) |
| the relay already cannot read the name on an E2E link | M7 (325-byte sealed first frame captured by the cell itself) |
| the relay copies both directions verbatim | §1.4 table (`relay.go:1216-1236`, `:576-586`) |
| candidate (ii) cannot name the agent it challenges | §1.2 (`transcript.go:94-100`, `agent_sec.go:364-366`, `relay_ws.go:609-620`) |
| candidate (iii) fails row 1 by definition | §1.3 (`p3151_relay_decrypt_test.go:391-398` builds side (a) from the live `relay.Token()`) |
| the record must carry two ids | §2.2 (agent AAD = `cfg.Name`; server id = `relay/<link>/<name>`) |
| relayed AAD channel must be 0 | §2.3 + M6 |
| the registration is raw on a sealed session | §2.4 (`agent_sec.go:663-674`; direct read `server_ws.go:298-312`) |
| skipping the channel state admits a phantom agent | §6.3, four-step trace (`relay_ws.go:609`→`:640`→`relay_blind.go:88-104`→`:824-827`→`:946`) |
| D2's cost is already paid on E2E links | §4 + M7 |
| the invariant holds for free on the direct path | §5.1 (`:509` precedes `:545`) |
| violating it refuses the channel loudly, not silently | §5.2 (`l3_terminus.go:180-184` → `relay_l3_endpoint.go:109` → `relay_ws.go:657-672`) |
| channel 0 is still the wrong carrier | §5.3 (three counts re-measured at this head) |
| the two closed artefacts disagree on ordering | §10.1 (P31-12D §8 Step 0 vs P31-40 §1.4/§3.2) |
| offer-first is the only ordering that can flip row 1 | §10.1 (registration must be L3-sealed; D-L3-06 forces it fleet-sealed, i.e. relay-readable) |
| a failed ack leaks the L3 record | M9 (`agent_sec.go:522-548`) |
| the relayed transport is outside `require` | E6 (`payload_seal_posture.go:112` has one caller, `server_ws.go:427`) |
| relayed teardown never drops L3 state | §7 + Step 7 (grep: no relayed site) |
| the agent's seq is not under a lock | §11.5 (`agent.go:379-391`) |
| `sig_a` does not yield a key | §3.2 (`agent_sec.go:375-384`, per-attempt `eph_s`/`snonce`) |

---

*Design leg. Zero product code, zero test files, nothing committed to `wt-p3001`. The coder brief is §9; the operator decisions are §10.2.*
