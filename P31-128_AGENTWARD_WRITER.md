# P31-128 — ONE writer owns the agent-ward key decision

**Commit:** 56c0bc56c10122cb7299718c3494d45e8174b8ab
head: 56c0bc56c10122cb7299718c3494d45e8174b8ab
reviewed_by: PENDING
verdict: PENDING
verdict_sha_of_head: PENDING

| field | value |
|---|---|
| unit | P31-128 (SPEC ONLY — no code, no test edits, no product bytes) |
| repo | `/opt/data/tmp/probe123/wt-p3001` · branch `p30-01/topology-identity` · HEAD `56c0bc5` · porcelain EMPTY · `rev-list --left-right --count origin/branch...HEAD` = `0  0` |
| re-measured this turn | `git log --oneline 176a871..HEAD -- internal/server/forward_policy.go internal/server/server_ws.go` → **empty**. The parent's U1/U2 are LIVE at HEAD. |
| measurements | every path:line below was read at `56c0bc5` and is quoted, not carried |
| toolchain | `GOROOT=/opt/data/sdk/go1.23.12` · `GOFLAGS=-mod=vendor` · `GOTOOLCHAIN=local` · `go version go1.23.12 linux/amd64` |

The decision sites, counted by the grep this brief specified:

```
$ grep -rn 'writeForwardRefusal(\|encryptAgentFrame(\|sealAgentFrameFor(\|sealAgentFrameL3(' \
    internal/ --include=*.go | grep -v _test.go
20 lines:
  relay_ws.go:2330      encryptAgentFrame(pong)          ← U3
  forward_toggle.go:157 encryptAgentFrame(...)           ← uplink-ward, NOT agent-ward (out of scope)
  server_ws.go:93       func encryptAgentFrame           ← the posture branch itself
  server_ws.go:257      writeForwardRefusal(..., false)   ← the one honest `false`
  server_ws.go:413      writeForwardRefusal(..., true)    ← U1
  server_ws.go:444      writeForwardRefusal(..., true)    ← U1
  server_ws.go:503      writeForwardRefusal(..., true)    ← U1
  server_ws.go:567      writeForwardRefusal(..., true)    ← U1
  l3_terminus.go:449    func sealAgentFrameL3             ← U4, zero callers
  l3_terminus.go:452    encryptAgentFrame(env)            ← inside U4
  l3_terminus.go:483    encryptAgentFrame(env)            ← sendAgentFrame fleet arm
  l3_terminus.go:505    sealAgentFrameFor(rec, ...)       ← the authorable half
  l3_terminus.go:536    func sealAgentFrameFor
  l3_terminus.go:538    encryptAgentFrame(env)            ← sealAgentFrameFor fleet arm
  relay_sec.go:253      encryptAgentFrame(env)            ← handshake window, correct by protocol
  forward_policy.go:728   func writeForwardRefusal        ← U1's bool
  forward_policy.go:744   encryptAgentFrame(env)          ← U1's fleet seal
  forward_policy.go:978   sealAgentFrameFor(rec, ...)     ← relayed L3 arm
  forward_policy.go:999   sealAgentFrameFor(nil, ...)     ← relayed fleet arm
```

Six of these twenty lines **decide** the key for an agent-ward frame; the rest are the helper, the
posture branch, or non-agent-ward. Six deciders is the defect.

---

## 0. The finding: it is one bug, and its shape is "the caller supplies the answer"

`sealAgentFrameFor` (`l3_terminus.go:536`) already contains a correct key decision — `rec == nil` →
fleet, else L3, sealed under `rec.outMu` so allocate-seq → seal → deliver is atomic
(`:550-559`). Three call paths use it. But **it asks for a `*sealedL3Session`, and obtaining that
record is the decision.** Each caller resolves it differently:

| caller | how it resolves "the record" | result for a record-holding peer |
|---|---|---|
| `sendAgentFrame` `:481` | `s.l3Session(agentID)` | correct — but `agentID` is the *registered* id, which is `""` pre-registration |
| `agentRefusalBytesForVC` `:965` | `s.l3Session(vc.composedID())` | correct |
| `writeForwardRefusal` `:728` | **a caller-supplied `bool`** | **fleet frame → seq fault → link death** |
| relayed pong `relay_ws.go:2330` | **never asks** — calls `encryptAgentFrame` | **fleet frame → seq fault → link death** |
| `sealAgentFrameL3` `:449` | `s.l3Session(agentID)` + caller-supplied `seq` | no callers |
| `writeSealed` `relay_sec.go:253` | fleet only | correct (handshake window; no record can exist) |

The two wrong ones are wrong for the same reason: **the caller states the answer instead of stating
the peer.** `peerSeals bool` is a key choice wearing a testimony's clothes. The pong site states
nothing at all and takes the fleet branch by default. The fix is not four patches; it is deleting the
ability to state the answer.

---

## 1. The writer: signature and decision table

### 1.1 What the writer may know: peer facts, not peer verdicts

New file `internal/server/agent_ward.go`. The peer is described by an interface with **two** methods,
neither of which names a key, an arm, or a posture:

```go
// agentWardPeer is everything the ONE agent-ward writer is allowed to know about
// the peer it is addressing. NO method here returns a key, an arm, or a
// preference: the key is DERIVED from these facts by sealAgentWard and nowhere
// else. A call site therefore cannot express "seal this under the fleet key" —
// it can only state what the peer demonstrably is.
type agentWardPeer interface {
	// l3RecordKey is the map key this peer's L3 record is filed under: the
	// direct leg's hello.AgentID, or the relayed channel's composedID
	// (relay/<link>/<name>). "" means no L3 session was ever negotiated for
	// this peer, and its reader has no L3 branch to be wrong about.
	l3RecordKey() string
	// fleetProven is the evidence that this peer holds the posture (fleet) key:
	// bytes it sent already opened under it. It is NOT "the posture is active".
	fleetProven() bool
}
```

Three implementations, each three lines, no logic:

```go
// unreadPeer — a socket refused before any key material existed. The plaintext
// hello on an E2E-active server (server_ws.go:249-260). It has proved nothing.
type unreadPeer struct{}
func (unreadPeer) l3RecordKey() string { return "" }
func (unreadPeer) fleetProven() bool   { return false }

// directPeer — a direct arrival AFTER its first frame opened. The direct leg
// files its L3 record under hello.AgentID, and server_ws.go:388-402 has already
// forced sealedFor == agentID before any of the four refusal sites is reachable,
// so agentID IS the record key on this leg.
type directPeer struct{ agentID string }
func (p directPeer) l3RecordKey() string { return p.agentID }
func (p directPeer) fleetProven() bool   { return true }

// *virtualConn is the relayed peer. It already answers both questions.
func (vc *virtualConn) l3RecordKey() string { return vc.composedID() }   // relay_sec.go:327
func (vc *virtualConn) fleetProven() bool   { return vc.sealedTraffic() } // relay_ws.go:281
```

`l3First` is deliberately **not** a method. A peer with a record is L3-first
(`internal/agent/agent.go:434-442` — `liveL3` wins, no fleet fallback; pinned by
`TestP3167_NoFleetFallbackAfterRecord`), and a peer without one is not. The one case where those two
facts come apart — `composedID != ""` and the record is gone (U2) — is expressed by **the lookup
failing**, not by a third bool a caller could set wrong. Carrying it as a bool is precisely how U2
became invisible.

### 1.2 The writer

```go
// agentWardArm is WHICH key produced an agent-ward frame, or that none did. The
// vocabulary is closed and returned (not only logged) so a cell can assert the
// arm and so no caller has to re-derive "was it sealed".
type agentWardArm int

const (
	agentWardArmNone agentWardArm = iota // nothing delivered
	agentWardArmPlaintext                // raw JSON: the peer holds no key it could open
	agentWardArmFleet                    // the posture key
	agentWardArmL3                       // the peer's own record, k_s2c
)

// agentWardUnavailable is returned when NO frame can be authored that this peer
// could read. It is a value, not a silent nil: an arm that authorises nothing is
// a verdict every caller must handle, which is what refusalArmL3NoRecord failed
// to be when it was returned as (nil, arm) and consumed by nobody.
type agentWardUnavailable struct {
	PeerKey string // the l3 map key that was expected — "" if the peer named none
	Why     string
}
func (e *agentWardUnavailable) Error() string { ... }

// sealAgentWard is the ONE agent-ward key decision. Given peer facts, it picks
// the key, seals, and delivers exactly once. It is the only place in the server
// that answers "under which key does this agent-ward frame travel".
func (s *Server) sealAgentWard(
	peer agentWardPeer,
	env protocol.Envelope,
	deliver func(msgType int, payload []byte) error,
) (agentWardArm, error)
```

Decision table — **every branch**, with the row that decides the key marked:

| # | `peer.l3RecordKey()` | `s.l3Session(key)` | posture | `peer.fleetProven()` | outcome | arm |
|---|---|---|---|---|---|---|
| A1 | `""` | n/a | inactive | any | plaintext, real code readable by the peer | `Plaintext` |
| A2 | `""` | n/a | active | **false** | plaintext, real code readable (the peer proved no key — `E2E_KEY_REQUIRED`'s row) | `Plaintext` |
| A3 | `""` | n/a | active | **true** | fleet seal, no seq — ordinary E2E peer, no AgentSec | `Fleet` |
| B1 | `!=""` | **present** | any (irrelevant) | any (irrelevant) | L3 seal under that record, seq allocated inside `rec.outMu` | `L3` ★ |
| B2 | `!=""` | **absent** | any | any | **author nothing**; return `*agentWardUnavailable{PeerKey: key}` | `None` |

★ B1 is the row U1 needs and cannot reach today. Note what is **absent from the table**: there is no
row in which posture decides for a record-holding peer, and no row reachable by a caller's opinion.
A3 is the only fleet-seal row and it requires `fleetProven` — the F2a conjunct survives, hoisted into
the writer where it cannot be dropped by a call site.

**Presence, not liveness.** B1 asks `s.l3Session` (`l3_terminus.go:221`), not
`l3SessionLiveFor`. That is correct and deliberate for a CRYPTO reader — `l3_terminus.go:216-220`
states it: presence is "the record's existence question and it is the right one for every key
reader", liveness is the *admission floor's* question. Using liveness here would send a
record-holding peer to the fleet key whenever transport identity differed, which is F1 reintroduced
by a refactor. State this in the implementation comment; a later "cleanup" to `...LiveFor` is a
regression.

### 1.3 How B1/B2 keep the existing atomicity

`sealAgentWard` **delegates**: B1/A3 call `s.sealAgentFrameFor(rec, deliver, env, nil)` — unchanged —
and A1/A2 call `deliver(websocket.TextMessage, marshalled)` through `s.encryptAgentFrame` (posture
inactive) so the inactive-posture dual branch stays a single author. The unit adds the peer→record
resolution; it does not touch the seq/lock discipline that P31-12D §3.3 and P31-56 already carry, and
which has cells.

### 1.4 What the third outcome actually is, and the honest limit of "a code the peer can read"

B2's peer is L3-first. Any plaintext frame is read by `L3FrameSeq` as a seq and faults the link; any
fleet frame is read the same way. **Once the record is gone, there is no frame this peer can read and
no code that reaches it.** So B2 is not a refusal path to be polished — it is a state that must not
be reachable from a door that refuses. See §3.

The "code the peer can read" requirement is therefore satisfied by A2, which is a real row: a peer
that proved no key, on a posture-active server, receives **plaintext** carrying the true code
(`E2E_KEY_REQUIRED`), which its reader parses because it never engaged L3. B2 returns an *operator*
fact — `agentWardUnavailable{PeerKey}` — surfaced in the server log and in the arm line. **B2 must
not rewrite the refusal code on the wire**: the relay control frame keeps the true code
(`FORWARD_AGENT_NAME_SHAPE`, `PEER_ADMITTED_DENIED`, …) because replacing a true reason with a
diagnostic is a regression in what the operator can see.

---

## 2. The routing list

Every agent-ward decider, its path:line at `56c0bc5`, and the call it makes instead. `writeForwardRefusal`
loses its `peerSeals` parameter entirely:

```go
// AFTER — no bool. The peer replaces it.
func (s *Server) writeForwardRefusal(conn *websocket.Conn, mu *sync.Mutex,
	peer agentWardPeer, code string, err error)
```
Its body keeps the P28-11/P28-13 mutex contract (`:702-718`) and builds one deliver closure that
takes `mu` — that contract is load-bearing and does not move.

### 2.1 U1 — the four `true` literals and the one `false`

| # | path:line | today | replacement |
|---|---|---|---|
| 1 | `server_ws.go:257` | `writeForwardRefusal(conn, nil, "E2E_KEY_REQUIRED", fmt.Errorf(...), false)` | `writeForwardRefusal(conn, nil, unreadPeer{}, "E2E_KEY_REQUIRED", fmt.Errorf(...))` |
| 2 | `server_ws.go:413` | `..., RefusalAgentNameShape, fmt.Errorf("%s: %s", …), true)` | `..., directPeer{agentID}, RefusalAgentNameShape, fmt.Errorf("%s: %s", …))` |
| 3 | `server_ws.go:444` | `..., RefusalAgentNameShape, fmt.Errorf("%s: %s", …), true)` | `..., directPeer{agentID}, RefusalAgentNameShape, fmt.Errorf("%s: %s", …))` |
| 4 | `server_ws.go:503` | `..., RefusalAgentSecPinMismatch, ferr, true)` | `..., directPeer{agentID}, RefusalAgentSecPinMismatch, ferr)` |
| 5 | `server_ws.go:567` | `..., code, ferr, true)` (under `writeMu`) | `..., directPeer{agentID}, code, ferr)` (under `writeMu`) |

Post-condition, greppable and asserted by C4 with the same regexes the brief used:

```
grep -n 'writeForwardRefusal(' internal/server/server_ws.go | grep -cE ',\s*(true|false)\)'   == 0
grep -n 'peerSeals' internal/server/forward_policy.go internal/server/server_ws.go            == 0
```

Site 2 is the exploit P31-122T measured at HEAD (`241 bytes, message type 1`, peer reads
`seq 8872770094665179682`). Under the replacement the peer is `directPeer{agentID}` with
`sealedFor == agentID` forced at `:388-393` and the record present → **row B1 → L3 seal → the peer
opens it and reads `FORWARD_AGENT_NAME_SHAPE`**.

### 2.2 U3 — the relayed heartbeat

| path:line | today | replacement |
|---|---|---|
| `relay_ws.go:2330` | `if mt, payload, e2 := s.encryptAgentFrame(pong); e2 == nil { if mt == websocket.TextMessage { vc.WriteJSON(pong) } else { vc.WriteMessage(mt, payload) } }` | `arm, err := s.sealAgentWard(vc, pong, func(mt int, p []byte) error { return vc.WriteMessage(mt, p) })` — peer is `vc`, the `*virtualConn` already type-asserted at `:2324` |

The deliver closure collapses to `vc.WriteMessage` for both arms: `virtualConn.WriteJSON`
(`relay_ws.go:297-317`) and `virtualConn.WriteMessage` (`:321-336`) perform the identical 5-byte
framing and differ only in that the former marshals; here the payload is already bytes. **This site
is the only agent-ward write on the relayed leg that never asked the author** — every command on a
relayed channel already goes `writeEncryptedJSON → sendAgentFrame → sealAgentFrameFor` with the
composed id, so the L3 record already carries a live `outSeq` that the pong bypasses. That is why the
agent's first 15s heartbeat (`agent.go:28`) faults: the pong is fleet-sealed while the ledger expects
`outSeq+1`.

### 2.3 U4 — delete `sealAgentFrameL3`, do not promote it

`l3_terminus.go:441-464`, zero callers (`grep -rn 'sealAgentFrameL3(' internal/ --include=*.go` →
only the declaration). **Delete.** Three reasons, in order of weight:

1. It takes `seq uint64` from the caller. Its own doc comment two lines above says the seq must be
   allocated *inside* the caller's write lock by the write path (`:445-448`, P31-12D §3.3 hazard 1).
   A function that accepts a caller-chosen seq is a duplicate-seq generator waiting for a caller.
2. Its `rec == nil → encryptAgentFrame` arm (`:451-453`) is the **fifth** fleet decision. After §1
   there is exactly one, so this arm has no meaning left.
3. It is not the centralised path and cannot be made one cheaply: it resolves by `agentID`, while the
   relayed record is keyed by the composed id — promoting it would import U1's resolution bug into
   the "fix".

`sealAgentFrameFor` stays; it is the authorable half, is cell-covered, and is what B1/A3 delegate to.

### 2.4 `sendAgentFrame` and `agentRefusalBytesForVC` re-expressed on the writer

Not defects, but they are the two remaining hand-rolled resolutions and leaving them means three
resolvers again by next month:

| path:line | today | replacement |
|---|---|---|
| `l3_terminus.go:480-508` | `rec := s.l3Session(agentID)`; `rec == nil → encryptAgentFrame`; else `sealAgentFrameFor` | body becomes `s.sealAgentWard(directPeer{agentID}, env, deliver)` where `deliver` preserves `conn.WriteJSON(env)` for the `TextMessage` arm (`:487-492`, the P28-20 transport-hook requirement) and `s.writeAgentFrameLocked` otherwise |
| `forward_policy.go:950-1010` | its own three-way `composedID` / `sealedTraffic` / posture ladder | `arm, err := s.sealAgentWard(vc, env, capture)`; keep the `session == nil \|\| vc == nil` guard at `:951-953` **before** constructing the peer (a nil `*virtualConn` would panic in `l3RecordKey`) |

`refusalArmL3NoRecord` / `refusalArmFleet` / `refusalArmL3` (`forward_policy.go:874-893`) are replaced
by `agentWardArm*`, so the log vocabulary collapses to one enum and the "sealed under the %s key"
arm line keeps its meaning (`l3` / `fleet` / `plaintext` / `none`).

### 2.5 Verified count

`grep -rn 'refuseRelayChannel(' internal/server/relay_ws.go` → **18 production call sites**:
`720, 933, 959, 1070, 1095, 1119, 1124, 1266, 1291, 1342, 1393, 1442, 1456, 1494, 1561, 1668, 1682,
2297`. `grep -rn 'dropL3SessionOwnedBy\|dropL3Session(' internal/server/relay_ws.go` → **15 drop
sites**: `715, 929, 955, 1003, 1056, 1090, 1181, 1261, 1287, 1339, 1390, 1437, 1796, 1894, 2059`.
They divide exactly, and the division is §3:

- **9 refuse-feeding** (the block immediately precedes the refuse, no intervening refuse/release):
  `715→720`, `929→933`, `955→959`, `1090→1095`, `1261→1266`, `1287→1291`, `1339→1342`,
  `1390→1393`, `1437→1442`.
- **3 release-only** (no refusal is authored; a dead or unopenable peer): `1003` (seq fault),
  `1056` (unopenable pre-registration), `1181` (carried-channel seq fault).
- **3 pure teardown**: `1796` (channel closed before registration), `1894` (split name),
  `2059` (link lost).

---

## 3. The U2 resolution: **drop AFTER author**, and the ordering site is `refuseRelayChannel`

`refusalArmL3NoRecord` (`forward_policy.go:887-892`) is the default on nine doors, and P31-122T
measured two of them. The mechanism: each door deletes the record, *then* calls
`refuseRelayChannel`, which authors through `agentRefusalBytesForChannel` — by which time
`s.l3Session(composed)` is nil, row B2 is reached, `payload_b64` is omitted, and the relay writes its
own plaintext control envelope (`internal/relay/relay.go:702-708` keeps the plaintext when
`payloadB64 == ""`). An L3-first agent reads those JSON bytes as an L3 frame, `ClassifyL3` returns
`L3FailLink` (`internal/session/l3.go:363-371`), and `agent.go:786-791` fails the link with no code.
P31-121 C3a through a new door.

**Decision: re-derivation from `composedID` is NOT the fix; ordering is.** Re-deriving would let the
author reconstruct *a* key from a string, but the keys are not derived from the id — they are the ECDH
output held in `sealedL3Session.keys` (`l3_terminus.go:64-119`), destroyed with the record. There is
nothing to re-derive from. The fix is to author while the record still exists.

`refuseRelayChannel` (`forward_policy.go:858-866`) becomes the ONE owner of the sequence
**author → drop → notify → release**:

```go
func (s *Server) refuseRelayChannel(session *relaySession, channelID uint32, err error) {
	// 1. AUTHOR FIRST — the record is still live, so row B1 is reachable.
	arm, forAgent, aerr := s.agentRefusalForChannel(session, channelID, err)
	// 2. THEN drop, under the ownership token, so the refusal cannot orphan the
	//    record that would answer RELAY_CHANNEL_ALREADY_SEALED for the process life.
	s.dropRefusedChannelRecord(session, channelID)
	// 3. log arm / aerr (B2 names the peer key and why), 4. notify, 5. release.
	s.notifyRelayChannelRefused(session, channelID, err, forAgent)
	s.releaseRefusedRelayChannel(session, channelID)
}
```

- `dropRefusedChannelRecord` = the block currently copy-pasted at the nine sites: `vc.composedID()`;
  if non-empty, `s.dropL3SessionOwnedBy(filed, vc)` then `s.dropSealedSession(filed)`. Ownership
  token unchanged — P31-72's over-drop guard is not touched.
- The **nine refuse-feeding blocks are deleted** from their doors. The **six others**
  (`1003, 1056, 1181, 1796, 1894, 2059`) keep exactly one each: they refuse nothing, so they have no
  author to precede them.
- Lock discipline: each step takes its own lock alone and none is held across a socket write —
  author takes `channelsMu` (RLock) then releases before `rec.outMu`; notify takes `session.writeMu`;
  release takes `channelsMu` then `vc.secMu`. No nesting is introduced, so no lock-order graph
  changes.

**Failure it prevents, named:** a peer holding live keys, on nine admission doors, receiving zero
frames it can read — the link closing with no code and no server-side mention of the refusal's
reason. **Failure it does not prevent, stated:** if the record is genuinely gone for another reason
(a replacement transport dropped it), row B2 still fires and the peer still learns nothing. That is
unavoidable and is why B2 logs the peer key: the operator gets a diagnosable line where today there
is a sentence in a comment claiming "nothing correct can be authored here, so nothing is".

**This is the unit that makes `refusalArmL3NoRecord` dead**, and the spec says so rather than
pretending the arm is now safe.

---

## 4. Four cells, by name

Every cell names its mutant. Where a defect cannot be witnessed at the writer level, the lowest level
that CAN witness it is named instead.

### C1 — `TestP3128_DirectRefusalSealedUnderPeerRecord` (U1)
Rig: direct peer, E2E **and** AgentSec negotiated (record live), registering a relay-shaped name so
`server_ws.go:413` fires — the P31-122T E1 configuration.
Mutant **M1**: `directPeer.l3RecordKey()` returns `""` (the pre-fix behaviour: the fleet key for
everyone). Cell must go **RED**.
Property asserted — what the *recipient* sees, not "it refused": the bytes written on the peer's
socket open under `rec.keys.ServerKey()` at `L3FrameSeq == rec.outSeq+1` into
`env.Error.Code == FORWARD_AGENT_NAME_SHAPE`, **and** the peer's ledger does not fault (no
`expected-next`/`observed` gap). At HEAD the same probe yields `message type 1` and
`seq 8872770094665179682`.
Witnessable at writer level: yes — assert `sealAgentWard(directPeer{...})` returns `ArmL3` and the
bytes open under the record.

### C2 — `TestP3128_RefuseDoorAuthorsBeforeDrop` (U2)
Rig: relayed channel with a **completed exchange and no registration** (record installed, awaiting
registration) entering a refusing door — `relay_ws.go:1266` (name-shape) or `:1442` (route-verify).
Mutant **M2**: hoist `dropL3SessionOwnedBy` above `refuseRelayChannel` again (the pre-fix shape).
Cell must go **RED**.
Property asserted: the `forward_refused` control frame carries `payload_b64` which opens under the
record's `k_s2c` at the asserted seq into the true code (`FORWARD_AGENT_NAME_SHAPE` /
`AGENT_ROUTE_ID_MISMATCH`) — **and** the record is gone *afterwards* (drop still happens; P31-80's
orphan prevention preserved) — **and** no `refusal NOT sealed` line is logged. At HEAD the probe reads
`payload_b64_present=false`, then `[l3] failing the link … seq gap`, which is the P31-122T
measurement.
Witnessable at writer level: no — the defect is the *order of two call sites*, so the lowest witness
is the relayed-channel rig above, asserting the framed control frame and the post-condition on
`s.l3Session(composed)`.

### C3 — `TestP3128_RelayedHeartbeatPongSealedUnderRecord` (U3)
Rig: real agent → real relay → server, L3 live (the `p31122s` rig, `p31122s_l3_refusal_test.go:83`),
sending one `TypePing`.
Mutant **M3**: restore `s.encryptAgentFrame(pong)` at `relay_ws.go:2330`. Cell must go **RED**.
Property asserted: the agent's own read path yields a pong (`NewPong(env.ID)`) and its `openL3Inbound`
ledger advances by exactly 1, and the link survives two heartbeat intervals. Failure signature at
HEAD, already measured twice (P31-122T U3 and at base `5766688`): `[l3] FAILING LINK … expected-next 1
observed 24670473319147051` then `failing the link`.
Witnessable at writer level: **no** — the defect is a call site that does not call the writer at all,
so no writer-level mutation can red it. Lowest witness: the real-agent relay rig.

### C4 — `TestP3128_OneAgentWardKeyDecision` (U4, and the class)
Structural cell: assert that no production file outside `agent_ward.go` calls `encryptAgentFrame` for
an agent-ward frame, that `sealAgentFrameL3` does not exist, and that `writeForwardRefusal`'s
signature contains no boolean parameter. Precedent for reading the tree from a cell exists in this
package (`p3105_seccaps_version_test.go:36-59` reads `go.mod` and the `Makefile` from disk and fails
loudly).
Mutant **M4**: reintroduce a `sealAgentFrameL3`-shaped helper, or re-add a `peerSeals bool`. Cell must
go **RED**.
Property asserted: the grep is the assertion. **State plainly: this cell guards the class, not a
behaviour** — it has no recipient-observable, and it is the only one of the four that does not. It is
included because three artefacts in this family have now shipped a second decider while every
behavioural cell stayed green; the class needs a witness that no behaviour cell can provide.

---

## 5. What this unit is NOT changing

So the implementation brief cannot drift. Explicit non-scope, each with why:

1. **`writeSealed` / `relayedSecIO.writeEnvelope`** (`relay_sec.go:242-268`) — the handshake window.
   Fleet-only is correct there: the record is written only after the finish verifies, and
   `openHandshakeFrame` (`relay_sec.go:398-400`) is fleet-only by protocol. Not steady-state
   agent-ward. Unchanged.
2. **`forward_toggle.go:157`** — the frame is uplink-ward to a peer holding the shared token, not
   agent-ward. Unchanged.
3. **`encryptAgentFrame` itself** (`server_ws.go:93-107`) — the posture dual branch stays the single
   author of "sealed or plaintext when there is no peer record". Posture is a *server* fact; only the
   *site selection* moves. Unchanged.
4. **The six non-refuse-feeding drops** (`1003, 1056, 1181, 1796, 1894, 2059`) and every teardown
   rule, including P31-72's ownership token and P31-87's deletion of the belt in
   `releaseRefusedRelayChannel` (`relay_ws.go:1982-1997`). Untouched.
5. **`sealAgentFrameFor`'s seq/lock discipline** (`l3_terminus.go:536-560`) — delegated to, not
   rewritten.
6. **P31-126's drop-inside-the-arm placement** — preserved; the two arm drops become the writer's
   step 2, but the deny arm and blind arm still drop only on the paths that refuse.
7. **The relay** (`internal/relay/`) — no change. `refuseDownstreamChannel` (`relay.go:702-715`) and
   `ControlMessage.PayloadB64` (`mux.go:57`) already carry what the server hands them.
8. **Wire format** — zero bytes change shape. Same envelopes, same framing, same codes; only the
   decider moves, plus the pong gains an L3 seq it should always have had.
9. **The 12-name baseline** (`BASELINE_CURRENT_487ca5e.md`) — not touched, not re-litigated. New
   cells must not appear in that FAIL set.
10. **P31-126 / P31-126F** — closed. Not re-opened. P31-129 owns their gate verdict.
11. **P31-127_CUT.md, tagging, the registry** — separate unit, BLOCKED on this one landing.

---

## 6. Implementation phases (each shippable alone)

| phase | content | defect closed | cells |
|---|---|---|---|
| **1** | `agent_ward.go` (interface, 3 impls, writer, arm enum, `agentWardUnavailable`); delete `sealAgentFrameL3`; `writeForwardRefusal` signature + 5 direct sites; `sendAgentFrame` re-expressed | U1, U4 | C1, C4 |
| **2** | `refuseRelayChannel` = author→drop→notify→release; `dropRefusedChannelRecord`; delete the 9 refuse-feeding drop blocks; `agentRefusalBytesForVC` re-expressed on the writer | U2 | C2 |
| **3** | `relay_ws.go:2330` pong through the writer | U3 | C3 |

Phase 1 alone removes the direct-leg exploit. Phase 2 alone is safe after phase 1 (it needs the arm
vocabulary). Phase 3 is independent of both but cheapest to prove after 1.

**Failure paths, per component (designed before the success path):**

- `sealAgentWard` with a nil `agentWardPeer` → `(ArmNone, errNoPeer)`; callers log and still
  drop/release. Never a silent return.
- `deliver` returns an error → error propagates; the caller **still** runs drop/notify/release. A
  failed write must not become an orphaned record.
- `session == nil || vc == nil` → guard before any peer method (`agentRefusalBytesForVC:951-953`
  today); a nil `*virtualConn` would panic on `secMu`.
- `s.e2eMgr == nil` → treated as posture-inactive → plaintext, matching `server_ws.go:94-97`.
- Row B2 reached → `agentWardUnavailable` logged with the peer key; the wire keeps the true refusal
  code; the channel is dropped and released as normal.

**Edge cases before the happy path (≥3 per component):**
(1) a record present but installed by a *different* transport — presence wins deliberately (§1.2);
(2) posture toggled between the arm decision and the write — the writer reads posture once, for one
frame, so no frame is split across two decisions; (3) a peer whose `l3RecordKey` is non-empty while
`agentID` is empty (pre-registration relayed channel) — B1 on the composed key, which is exactly the
U2-adjacent case C2 covers; (4) the relayed pong arriving for a channel whose record the exchange
goroutine is concurrently aborting — authoring takes `rec.outMu` on the record it resolved, and
`dropL3Session` deletes the map entry, so a pong either gets a key or gets row B2, never a torn seq.

---

## 7. Future projections

**1 month.** The writer is the only decider; C1–C4 are the regression net. Expected pressure: a new
agent-ward surface (a push channel, a stream) will want to write and will not have a `Conn`.
`sealAgentWard`'s deliver-callback shape already accommodates it — it takes bytes to a sink, not a
socket — so the first such caller is a one-line peer construction, not a fifth decider. Risk: someone
adds a fourth peer implementation that lies in `fleetProven`; C4 catches only *new deciders*, not a
wrong fact. Mitigation: the two existing implementations are three lines each and both derive from
the record/channel state, so a wrong one is visible in review.

**6 months.** Relay topology grows (nested relays, `NestedWrite` at `relay.go:716-727`). The refusal
path currently stops being readable one hop down: a nested relay's channel has no `payload_b64`
forwarding (`relay.go:719-724` builds a control frame without `PayloadB64`). That is out of this
unit's scope and will surface as "refusals reach the second hop as plaintext". The writer does not
need to change — the control frame needs the field — but this unit should not be credited with fixing
it.

**1 year.** If the fleet key is retired for a per-hop ratchet, `encryptAgentFrame`'s posture branch
becomes the only fleet decision left and A3 becomes the only row that moves; the peer interface is
unchanged because it never named a key. That is the property worth paying for now: **the peer
abstraction outlives the key hierarchy**, which a `peerSeals bool` never could.

---

## Decision log

| # | decision | rationale | trade-off, accepted because |
|---|---|---|---|
| D1 | The writer takes `agentWardPeer` (two facts), not a bool, not an arm | U1 is "the caller states the answer". Any parameter that can name a key re-creates it | Two tiny impls + one interface (~25 lines) vs. one bool |
| D2 | `l3First` is not a method; "record gone" is expressed by the lookup failing | Every bool is a thing a call site can set wrong; that is exactly how U2 stayed invisible | The B2 row needs a *typed* error to be un-ignorable — hence `agentWardUnavailable`, not `(nil, arm)` |
| D3 | B1 uses `l3Session` (presence), not `l3SessionLiveFor` | `l3_terminus.go:216-220`: presence is the crypto question; liveness is the admission floor's | A stale record seals to a peer that cannot open it — same as today, owned by P31-72's teardown |
| D4 | U2 fixed by ordering (author→drop), not by re-deriving a key | The keys are ECDH output in `sealedL3Session.keys`, not derived from the id; there is nothing to re-derive | The record must survive a few more microseconds per refusal; no new state, no new lock |
| D5 | The 9 refuse-feeding drops move into `refuseRelayChannel`; the other 6 stay | One owner of a sequence is checkable; the 9 were copy-paste and the copy order was the bug | A slightly larger `refuseRelayChannel` (5 steps) vs. 9 chances to order it wrong |
| D6 | `sealAgentFrameL3` deleted, not promoted | It takes a caller-supplied `seq`, contradicting its own `:445-448`, and its fleet arm is a fifth decider | Losing a "convenient" helper that has never had a caller |
| D7 | B2 does not rewrite the wire code | Replacing a true refusal reason with a diagnostic degrades what the operator can see | The peer learns nothing either way once the record is gone — ordering is the only real fix |
| D8 | C4 is a structural cell with no recipient observable | Three artefacts in this family shipped a second decider with every behavioural cell green | One cell that guards the class rather than a behaviour; labelled as such so it is not mistaken for evidence |

## Open item

U1/U2/U3 are closed only when phase 2 lands: phase 1 fixes the direct leg and deletes the fourth
decider, but the nine relayed doors still reach row B2 until `refuseRelayChannel` owns the
author-before-drop order. P31-127 (the cut) must not land on phase 1 alone — C2 is the gate.
