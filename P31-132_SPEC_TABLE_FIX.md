# P31-132 — the agent-ward decision table, corrected

**Commit:** 56c0bc56c10122cb7299718c3494d45e8174b8ab
head: 56c0bc56c10122cb7299718c3494d45e8174b8ab
reviewed_by: PENDING
verdict: PENDING
verdict_sha_of_head: PENDING

| field | value |
|---|---|
| unit | P31-132 (SPEC ONLY — no code, no test edits, no product bytes) |
| corrects | `P31-128_AGENTWARD_WRITER.md` §1.1, §1.2, §2.5, D3, per P31-130's two blocking findings |
| product tree | `/opt/data/tmp/probe123/wt-p3001` · branch `p30-01/topology-identity` · HEAD `56c0bc5` · porcelain EMPTY before and after this unit · `rev-list --left-right --count HEAD...origin/p30-01/topology-identity` = `0  0` |
| `git rev-parse --short HEAD` | `56c0bc5` |
| re-measured this turn | every path:line below was opened at `56c0bc5` in this session and is quoted; P31-130's figures are attributed, not restated as mine |
| toolchain | `GOROOT=/opt/data/sdk/go1.23.12` · `GOFLAGS=-mod=vendor` · `GOTOOLCHAIN=local` · `go version go1.23.12 linux/amd64` |

Header note: the three review fields are left `PENDING` on purpose. The unit's author cannot rule on
his own table, and P31-130 A3 accepted exactly this state ("lines 5-7 are still `PENDING`, which is
what makes this unit possible") while refusing the sibling that stamped itself PASS.

---

## 0. What was wrong, in one sentence each

**B1.** §1.1's peer fact `l3RecordKey() string` was read by §1.2 as "this peer holds a record". On the
direct leg it cannot mean that: `server_ws.go:376-380`

```go
agentID := info.Name
if agentID == "" {
    hostname, _ := os.Hostname()
    agentID = fmt.Sprintf("a0-%s", hostname)
}
```

makes `agentID` never `""`, and the shipped default never installs a record at all
(`cmd/probe-server/main.go:60` `"agent-sec", "", "…off = no handshake is offered or read…"`,
`internal/server/agent_sec.go:78` `DefaultAgentSec = AgentSecOff`, `agent_sec.go:214`
`func (s *Server) agentSecAdmitsSealing() bool { return s.agentSec.Load() == agentSecDualPosture }`,
gating the offer at `server_ws.go:288`). So every direct peer presented as record-holding, took the
author-nothing row, and the frame died. P31-130 measured it at `56c0bc5`: `l3Record=false`,
`messageType=1` delivered at head; `row B2 … authoring nothing` and `i/o timeout` under the spec.

**B2.** §1.2 asked `s.l3Session(key)` — presence — and marked posture and `fleetProven` irrelevant.
Presence answers "some record exists for this id", not "this peer holds those keys". The population
where the two differ is P31-71's whole subject: a record whose negotiating transport is gone
(`l3_terminus.go:104-118` `transport Conn`, `:230-259` `l3SessionLiveFor`). A v0 arrival standing
under such a record was sent a frame sealed under keys it never had, and P31-130 measured
`TestP3171_StaleRecordDoesNotSatisfyRequire` and `TestP31122_RefusalSealsUnderActivePosture` PASS at
head and FAIL under B1.

Both defects are one mistake: **the table asks a question about an id when the frame's key is a
question about a peer.**

---

## 1. The corrected decision table

### 1.1 The peer-fact change (the mechanism the table is derived from — §2 gives the Go)

The record's own owner token already exists and is already the codebase's answer to this question.
`l3_terminus.go:104-113`, quoted:

```go
// transport is the ONE thing that makes this record MORE than a map entry:
// the connection that negotiated it. P31-71 — the floor asks whether an id
// has a LIVE payload session, and "present in s.sec.l3" answers a different
// question.
transport Conn
```

`payload_seal_posture.go:124-138` already uses the pair — liveness for the decision, presence only to
name the cause:

```go
if s.l3SessionLiveFor(agentID, transport) != nil { return nil }
if rec := s.l3Session(agentID); rec != nil {  // the STALE arm, named
```

The writer adopts that pair and nothing newer:

- **live** = `s.l3SessionLiveFor(peer.l3RecordKey(), l3OwnerOf(peer.l3Transport())) != nil`
- **present** = `s.l3Session(peer.l3RecordKey()) != nil` (cause-naming only, never the arm)

### 1.2 The table — every row

`posture` is `s.e2eMgr != nil && s.e2eMgr.IsActive()` (`server_ws.go:94`), read once per frame.
`proven` is `peer.fleetProven()`. The posture triple (inactive → plaintext; active+unproven →
plaintext; active+proven → fleet) is identical in every family, because it is the existing
`encryptAgentFrame` dual branch (`server_ws.go:93-107`) and it stays the only author of it.

| # | `l3RecordKey()` | record for that key | live for **this peer's** transport | posture | proven | outcome | arm |
|---|---|---|---|---|---|---|---|
| R1 | `""` | — | — | inactive | any | plaintext JSON, code readable | `Plaintext` |
| R2 | `""` | — | — | active | false | plaintext JSON, code readable (`E2E_KEY_REQUIRED`'s row) | `Plaintext` |
| R3 | `""` | — | — | active | true | fleet seal, no seq | `Fleet` |
| R4 | `!=""` | **absent** | — | inactive | any | plaintext JSON, code readable | `Plaintext` |
| R5 | `!=""` | **absent** | — | active | false | plaintext JSON, code readable | `Plaintext` |
| R6 | `!=""` | **absent** | — | active | true | fleet seal, no seq | `Fleet` |
| R7 | `!=""` | present, **foreign** | no | inactive | any | plaintext JSON, code readable; stale fact logged | `Plaintext` |
| R8 | `!=""` | present, **foreign** | no | active | false | plaintext JSON, code readable; stale fact logged | `Plaintext` |
| R9 | `!=""` | present, **foreign** | no | active | true | fleet seal, no seq; stale fact logged | `Fleet` |
| R10 | `!=""` | present, **this peer's** | yes | **any** | **any** | L3 seal under that record; seq allocated inside `rec.outMu` | `L3` ★ |

Marked rows, both defects:

- **CHANGED #1 — B1's fix.** Old row `B2` is gone; its population splits into **R4/R5/R6** (no record
  at all — the whole direct population under `--agent-sec=off`, and every relayed channel before an
  exchange, `relay_sec.go:463-465`) and **R7/R8/R9** (a record that is not this peer's). Both families
  author a frame the peer can open. The question that selects is `live`, not `key != ""`.
- **CHANGED #2 — B2's fix.** Old row `B1` was one row on presence; it is now **R10** (live → L3) plus
  **R7/R8/R9** (present but foreign → posture). Same outcome for the peer that negotiated its own
  record; a different question for the peer that did not.
- **R10 is the row U1 needs** and its outcome is unchanged from §1.2's B1; what changed is the
  predicate. It is the only ★ row and the only one that allocates a seq.

**What is absent from the table, deliberately:** no row consults `proven` for a peer whose record is
its own (R10 marks it irrelevant); no row is reachable by a caller's opinion; and **no row authors
nothing** (§1.4).

### 1.3 The `--agent-sec=off` leg, explicitly — the leg that broke

Chain, all at `56c0bc5`: `--agent-sec` unset → `parseAgentSecPosture` returns `agentSecOffPosture`
(`agent_sec.go:178-181`) → `agentSecAdmitsSealing()` false (`:214`) → `sealedOffer` is never called
(`server_ws.go:288`) → `directHandshakeRecords`, the direct leg's only `recordL3Session` caller
(`agent_sec.go:381`), never runs → **no L3 record exists for any direct arrival, ever**.

For such a peer: `l3RecordKey()` is non-empty (`:376-380`) but `live` is nil and `present` is nil →
**R6** if the posture is active (`--e2e` defaults to `true`, `main.go:31`), **R4** if not.

R6 hands the envelope to `encryptAgentFrame` → fleet seal, `BinaryMessage`, no seq. The peer holds no
L3 record, so `openInboundFrame` (`internal/agent/agent.go:434-442`) has `liveL3() == nil` and takes
`a.e2eMgr.Decrypt` — it opens. R4 hands it `deliver`ed plaintext JSON — it opens. Neither frame
carries a seq, so no ledger exists to be wrong about.

Byte-equivalence check against today: R6 is `sendAgentFrame`'s existing `rec == nil` arm
(`l3_terminus.go:482-492`) and today's `writeForwardRefusal(…, true)` (`forward_policy.go:743-750`);
R4 is the same helper with the posture inactive. **The shipped-default direct leg is unchanged in
bytes.** What changes is that the table can no longer send it to a row that authors nothing.

Relayed leg on the same default: `tryRelayedHandshake` returns at `relay_sec.go:463`
(`if vc.agentID != "" || !s.agentSecAdmitsSealing() { return false }`), so `secComposed` is never
written (`:623`) → `composedID() == ""` → `l3RecordKey() == ""` → **R2/R3**, which is exactly
`agentRefusalBytesForChannel`'s existing posture arm (`forward_policy.go:991-1009`).

### 1.4 What a peer that holds no keys lands in — and whether "author nothing" survives

**It does not survive, on either leg, and it should not.**

- The peer that holds no keys lands in **R3/R6** (fleet) or **R2/R5** (plaintext, true code on the
  wire). That is the arm that speaks to the v0 population, and `refusalArmNone`'s own comment already
  describes it correctly (`forward_policy.go:875-878`: "a cleartext client … so the relay's plaintext
  envelope is the answer").
- On the **direct** leg, "author nothing" is literal silence — nothing else writes. On the shipped
  default it would fire for every direct peer, which is B1.
- On the **relayed** leg, "author nothing" was never silence. `internal/relay/relay.go:702-708`,
  quoted:

  ```go
  if payloadB64 != "" {
      if sealed, derr := base64.StdEncoding.DecodeString(payloadB64); derr == nil {
          payload = sealed
  ```

  An empty `forAgent` leaves `payloadB64` absent, so the relay writes its **own plaintext** envelope.
  P31-122T measured the consequence: `payload_b64_present=false`, then `ClassifyL3(seq gap)` →
  `L3FailLink` → the agent closes. So the old B2 row did not deliver "nothing"; it delivered an
  unreadable plaintext frame *and* a server log line claiming nothing was authored. Removing the row
  removes a lie, not a capability.

**The residual state that "nothing" would have been right for** is named and accepted rather than
built: a socket that negotiated a record which a *later* arrival's handshake then overwrote
(`recordL3Session` overwrites unconditionally — `agent_sec.go:381` → `l3_terminus.go:200-209`; the
`IfAbsent` variant is the relayed path's, `:184`). That peer holds old L3 keys this hop no longer has,
so R9's fleet frame reaches it as a seq fault — **which is exactly what happens at `56c0bc5` today**
(`writeForwardRefusal(…, true)` is fleet unconditionally), so it is unchanged, not a regression. A
fourth fact ("the foreign record's owner is still the registered conn") would separate it, and was
rejected: it needs `s.conns`, and `l3_terminus.go:239-246` ("WHY TRANSPORT IDENTITY AND NOT
`s.conns`") records this chain's own ruling that a conns-based liveness test is the wrong instrument. The state is a superseded socket in an
update-promotion window (P28-16) that is being torn down anyway.

---

## 2. The peer-fact change — Go signatures

Three facts, none of which names a key, an arm or a preference.

```go
// agentWardPeer is everything the ONE agent-ward writer is allowed to know about
// the peer it is addressing. Every method returns a FACT about the peer or the
// socket the frame must travel on. None returns a key, an arm or a preference:
// the key is DERIVED from these facts inside sealAgentWard and nowhere else, so
// no call site can express "seal this under the fleet key".
type agentWardPeer interface {
	// l3RecordKey is the map key this peer's L3 record is filed under:
	// hello.AgentID on the direct leg, vc.composedID() (relay/<link>/<name>) on
	// a relayed channel. "" means this peer never NAMED one — the pre-handshake
	// relayed channel and every unreadPeer. It is a name, not a claim: whether a
	// record exists under it is a separate question (l3Session / l3SessionLiveFor).
	l3RecordKey() string

	// l3Transport is the socket this frame must travel on, as the SAME value
	// recordL3Session stored as the record's owner: the raw *websocket.Conn on
	// the direct leg (agent_sec.go:381), the *virtualConn on a relayed channel
	// (relay_sec.go:506). The writer answers "is that record mine?" by comparing
	// it against the record's token with l3SessionLiveFor. nil = no socket to
	// name; such a peer is never live for any record (l3_terminus.go:250-254).
	l3Transport() Conn

	// fleetProven is the evidence that this peer holds the posture (fleet) key:
	// bytes it sent already opened under it. It is NOT "the posture is active",
	// and it is consulted only when the posture IS active.
	fleetProven() bool
}
```

Implementations — three lines each, no logic:

```go
// unreadPeer — a socket refused before any key material existed: the plaintext
// hello on an E2E-active server (server_ws.go:249-260). It has proved nothing.
type unreadPeer struct{}

func (unreadPeer) l3RecordKey() string { return "" }
func (unreadPeer) l3Transport() Conn   { return nil }
func (unreadPeer) fleetProven() bool   { return false }

// directPeer — a direct arrival after its first frame opened. agentID is the id
// the SERVER admitted (:376-380), which is also the record key on this leg
// (:394-402 requires hello.AgentID == agentID before registration).
//
// transport is the RAW *websocket.Conn the handshake recorded the record under.
// proven is a measurement, not an opinion: with the posture active, reaching any
// site that constructs this peer requires the arrival's first frame to have
// opened under the posture key (:227-236) — a plaintext hello is refused before
// the record question is ever asked (:249-260). With the posture inactive,
// proven is never consulted (R1/R4/R7).
type directPeer struct {
	agentID   string
	transport Conn
	proven    bool
}

func (p directPeer) l3RecordKey() string { return p.agentID }
func (p directPeer) l3Transport() Conn   { return p.transport }
func (p directPeer) fleetProven() bool   { return p.proven }

// *virtualConn is the relayed peer. Both facts already exist on the channel:
// composedID() is written only by a completed exchange on THIS channel
// (relay_sec.go:623) and is never cleared by abort/clearPhase, and sealedTraffic
// is this channel's own evidence that its client seals (relay_ws.go:280-285).
func (vc *virtualConn) l3RecordKey() string { return vc.composedID() }
func (vc *virtualConn) l3Transport() Conn   { return vc }
func (vc *virtualConn) fleetProven() bool   { return vc.sealedTraffic() }
```

The owner-token mapping, without which the whole direct leg would read as foreign:

```go
// l3OwnerOf maps a transport the writer was handed onto the value the record
// stores as its owner. A direct record's owner is the RAW socket: the handshake
// installs it (agent_sec.go:381, conn is the *websocket.Conn) BEFORE
// newDirectConn exists (server_ws.go:535 `dc := newDirectConn(conn, writeMu)`).
// Every later agent-ward write hands the writer the *directConn wrapper — which
// is why s.conns[agentID] holds dc (server_ws.go:581, :619) — so comparing the
// wrapper to the record's token directly would make every direct record read as
// "not mine" and send the entire direct leg to the posture arm: B1's failure
// class with a new cause. Relay-side values pass through untouched (*virtualConn
// is what relay_sec.go:506 stored).
func l3OwnerOf(c Conn) Conn {
	if dc, ok := c.(*directConn); ok {
		return dc.ws
	}
	return c
}
```

The writer, unchanged in shape from §1.2 except that its key derivation is now the liveness pair:

```go
func (s *Server) sealAgentWard(
	peer agentWardPeer,
	env protocol.Envelope,
	deliver func(msgType int, payload []byte) error,
) (agentWardArm, error)
```

`agentWardArm` keeps §1.2's four values (`None`, `Plaintext`, `Fleet`, `L3`) and its `String()`; it is
returned, not only logged, so a cell can assert the arm.

**Why not a bool, and why three methods is not a widening of the U1 defect.** `l3Transport()` is a
socket identity, and `fleetProven()` is key *possession* — the F2a conjunct, hoisted out of the call
site into the writer where it cannot be dropped. Neither can be read as "use key X". A `peerSeals
bool` was a verdict; these are three facts the writer turns into a verdict in one place. §2.4's call
sites supply each from a measurement or from state the channel already carries, never from taste.

---

## 3. The B2 resolution — narrow row B1, keep presence for cause-naming only

**Narrowed.** R10 requires the record to be *this peer's* (`l3SessionLiveFor`), so a peer that
negotiated nothing can never be sealed under a record it has never seen.

**The cells that keep the stale-record case honest** — both shipped, both GREEN at `56c0bc5`, both
required to stay GREEN:

| cell | what it pins |
|---|---|
| `TestP3171_StaleRecordDoesNotSatisfyRequire` | the v0 arrival under a stale record is **refused and TOLD**: it reads `RefusalAgentSecPinMismatch` with `STALE` in the reason (`p3171_stale_record_floor_test.go:97-121`). Under §1.2's B2 the writer authored nothing and P31-130 measured `a v0 peer … was ADMITTED — no refusal reached it`. Under R7/R8 it reads the refusal in the key it holds. |
| `TestP3171_LiveRecordStillAdmitted` | the CONTROL and the anti-over-blocking half: the peer whose record IS its transport is admitted and labelled `payload_seal=v1` (`:140-178`). Same predicate, opposite arm — a fix that made R10 unreachable fails here. |

**Where presence survives.** `s.l3Session(key)` is still called after liveness fails, purely to choose
the log cause — "no record for this peer" vs "a record for this id belongs to another transport" —
exactly the split `payload_seal_posture.go:127-138` makes. It never selects an arm.

**What this costs, stated.** R7/R8/R9 seal under the posture key for a peer that *might* hold L3 keys
(the overwritten-record residue of §1.4). That is today's behaviour byte for byte, and the case that
matters — a live record the peer actually negotiated — stays in R10. D3's original sentence ("a stale
record seals to a peer that cannot open it — same as today") was true of that residue and false of the
stale-at-the-floor population; the table now separates them instead of asserting one sentence over
both.

---

## 4. Cells — the two blocking defects, by name

C1–C4 keep their names and their assertions from P31-128 §4 (unchanged; §6 item 6). Two cells are
**added** for the two defects the old table could not witness. Their names are free in the tree:
`grep -rn 'TestP3128_' internal/ --include=*_test.go` → 0 hits.

### C5 — `TestP3128_ShippedDefaultDirectPeerGetsFleetArm` (B1)

Rig: `NewServer` with the shipped default — `SetE2E("test-token", true)`, AgentSec **left `off`** —
`agentID` non-empty, no record anywhere. Drive the writer directly:
`arm, err := srv.sealAgentWard(directPeer{agentID: "p3128-v0", transport: conn, proven: true}, env, capture)`.
Mutant **M5** (re-introduces B1): restore §1.2's B2 row — "key named, `s.l3Session(key)` nil →
`agentWardUnavailable`, author nothing".

Property asserted: `arm == agentWardArmFleet`, exactly one frame delivered, `BinaryMessage`, and the
bytes open under the fleet key (`crypto.NewManager("test-token", true).Decrypt`) into `env.Error.Code`.
At head the same bytes are what `sendAgentFrame`'s `rec == nil` arm produces (`l3_terminus.go:483`).
Witnessable at writer level: **yes** — this is the leg that broke, and it is one call.

### C6 — `TestP3128_ForeignRecordPeerGetsFleetNotRecord` (B2)

Rig: `srv.recordL3Session("p3128-stale", keys, 0, "", deadConn)` where `deadConn` is the transport that
"negotiated" and is not the socket under test; then
`sealAgentWard(directPeer{agentID: "p3128-stale", transport: liveConn, proven: true}, env, capture)`.
Mutant **M6** (re-introduces B2): replace `l3SessionLiveFor(key, l3OwnerOf(peer.l3Transport()))` with
`s.l3Session(key)` — presence.

Property asserted: `arm == agentWardArmFleet`; the bytes open under the **fleet** key; the bytes do
**not** open under the stale record's `k_s2c`; and the log carries the stale cause naming the peer key.
Witnessable at writer level: **yes** (the choice of key is the assertion). The wire-level half of the
same defect is the shipped `TestP3171_StaleRecordDoesNotSatisfyRequire`, which is the cell that must
stay GREEN.

### Mutant register for the unchanged cells (unchanged from P31-128 §4)

M1 `directPeer.l3RecordKey()` → `""` (C1) · M2 drop hoisted above `refuseRelayChannel` (C2) ·
M3 `s.encryptAgentFrame(pong)` restored at `relay_ws.go:2330` (C3) · M4 a `sealAgentFrameL3`-shaped
helper or a `peerSeals bool` re-added (C4).

### The shipped cells that must stay GREEN

P31-130 named these eight as RED under §1.2 applied literally (its `mut_broad.log`: 59 RUN / 51 PASS /
8 FAIL — attributed, not re-run by me: I re-ran all five families at head and got 21 RUN / 21 PASS /
0 FAIL, which is the baseline these must return to):

```
TestP2805_ForwardedSealedAgentRegistersUpstream
TestP2805_ThreeSealedDialsThreeUpstreamRows
TestP2805_ExecReplyCrossesHopConcurrentlyWithPings
TestP31122_RefusalSealsUnderActivePosture
TestP31122_DirectRevokedAgentToldUnderE2E
TestP3132_DirectNameCarryingRelayShapeRefused
TestP3132_NestedRelayNameStillRefused
TestP3135_NamelessDirectAgentIsRefused
```

plus, from P31-130's B2, `TestP3171_StaleRecordDoesNotSatisfyRequire` and its control
`TestP3171_LiveRecordStillAdmitted` — ten cells.

**One fixture adaptation, named so it is not mistaken for a weakened cell.**
`p31122_seal_refusal_test.go:56-61` calls the old signature with a `peerSeals bool`:

```go
srv.writeForwardRefusal(conn, nil, RefusalAgentRevoked,
    &ForwardRefusalError{…}, peerSeals)
```

Under the new signature that line becomes
`writeForwardRefusal(conn, nil, directPeer{agentID: "p31122-rigged", transport: conn, proven: peerSeals}, RefusalAgentRevoked, &ForwardRefusalError{…})`.
The three assertions at `:94-111` (message type `BinaryMessage`; opens under the fleet key;
`code == RefusalAgentRevoked`) are **byte-identical** and still discriminate: `posture=true,
proven=true` → R6 → `Fleet`; `posture=false` → R4 → `Plaintext`; `posture=true, proven=false` → R5 →
`Plaintext` (`TestP31122_RefusalStaysPlaintextForAKeylessPeer`). The rig states facts instead of a
verdict, which is the unit's direction of travel, not a dilution of it.

---

## 5. §2.5 count correction

P31-128 §2.5 says **15 drop sites** and lists 15 `dropL3Session*` lines. Measured at `56c0bc5`:

```
$ grep -rn 'dropL3SessionOwnedBy\|dropL3Session(' internal/server/relay_ws.go | wc -l
18
$ grep -c (code lines only, excluding comment rows :1788 and :1865)
16
```

The 16 code drops: `715 929 955 1003 1056 1090 1181 1261 1287 1339 1390 1437 1796 1894 1897 2059`.
The spec's 15 omit **`:1897`** — `s.dropL3Session(vc.agentID)`, the second half of the split-name
teardown, inside the same `if owned {` block as `:1894` (`relay_ws.go:1889-1901`, quoted):

```go
if owned {
    filed := vc.composedID()
    if filed != "" && filed != vc.agentID {
        log.Printf("… CLOSING WITH A SPLIT NAME — record %q, admitted id %q; dropping both" …)
        s.dropL3Session(filed)
        s.dropSealedSession(filed)
    }
    s.dropL3Session(vc.agentID)
```

So the corrected partition is **9 refuse-feeding + 3 release-only + 4 pure-teardown calls in 3
teardown sites** (`:1796` channel closed before registration; `:1894`+`:1897` the split-name pair, one
unconditional and one conditioned on the two spellings differing; `:2059` link lost) = **16**. It is not
a 16th door: both lines are the same `owned` block on the same channel and both are teardown, so §3
needs no change — only the count does.

While counting: **`refuseRelayChannel` has 19 production call sites in the package, not 18.**
`relay_ws.go` has exactly 18 (`720 933 959 1070 1095 1119 1124 1266 1291 1342 1393 1442 1456 1494
1561 1668 1682 2297` — the spec's list, verified) and `relay_sec.go:668` is the nineteenth: the
sealed-handshake refusal. It needs no change under §3 and the reason is a fact, not an omission: its
the record is dropped in the same function before the refusal is reached — token-guarded at `:653`, and by
`recs.dropL3` (`:509`) on every failure arm of the exchange — and the refusal itself is only reached when
`aborted` is false (`:656-659` returns first), so the peer standing there is one whose exchange FAILED and
which holds no L3 keys of its own; the posture arm is the readable one for it.
phase 2 does not re-derive it.

---

## 6. What this unit is NOT changing

1. **The writer's no-call-site-key-choice property.** No parameter names a key, an arm or a posture;
   the new fact is a socket, not a preference. U1 stays closed.
2. **The four cells' names** — `TestP3128_DirectRefusalSealedUnderPeerRecord`,
   `TestP3128_RefuseDoorAuthorsBeforeDrop`, `TestP3128_RelayedHeartbeatPongSealedUnderRecord`,
   `TestP3128_OneAgentWardKeyDecision`, with their rigs, mutants M1–M4 and assertions. C5/C6 are
   additions, not renames.
3. **The U2 author-before-drop ordering** — §3 of P31-128, verified by P31-130 A4 by measurement in
   both directions on `relay_ws.go:1442`. Unchanged.
4. **The phase split** — phase 1 (`agent_ward.go`, delete `sealAgentFrameL3`, `writeForwardRefusal`'s
   signature + 5 sites, `sendAgentFrame`), phase 2 (`refuseRelayChannel` = author→drop→notify→release),
   phase 3 (relayed pong). C5 and C6 are phase-1 cells.
5. **`sealAgentFrameL3` stays deleted (D6)**, and `sealAgentFrameFor`'s seq/lock discipline stays as it
   is — R10 still delegates to it (`l3_terminus.go:536-560`), including the "delivered while the lock
   is still held" property.
6. **D1, D2, D4–D8** stand. Amended: **D3** (presence → liveness for the crypto question, per §3),
   **D2** (`agentWardUnavailable` narrows to the failure role — nil peer, seal error, deliver error —
   because no *row* authors nothing any more; the un-ignorable typed error is still what a caller
   receives when nothing can be authored for a *failure* reason).
7. **`writeSealed`/`relay_sec.go:242-268`, `forward_toggle.go:157`, `encryptAgentFrame` itself, the six
   non-refuse-feeding drops, the relay, the wire format, the 12-name baseline, P31-126/126F, P31-127's
   cut and tagging** — all unchanged, for P31-128 §5's reasons, which this unit does not re-open.

**§7 projections, delta only (3 lines):** 1 month — the writer's third fact is a *transport*, so a new
agent-ward surface (push channel, stream) supplies a socket instead of inventing a peer; the risk
moves from "a fifth decider" to "a peer that lies about `proven`", which C4 catches only as a new
decider. 6 months — nested relays inherit the same question unchanged, because `l3Transport()` is
whatever negotiated the record and `relay_sec.go:506` already passes the channel. 1 year — if the
fleet key is retired for a per-hop ratchet, R3/R6/R9 move and R1/R2/R4/R5/R7/R8/R10 do not: the
split is now by *who holds the record*, which is the axis that outlives the key hierarchy.

---

## 7. Verification run in this unit

```
$ git -C /opt/data/tmp/probe123/wt-p3001 rev-parse --short HEAD
56c0bc5
$ git -C /opt/data/tmp/probe123/wt-p3001 status --porcelain
(empty)
$ git -C … rev-list --left-right --count HEAD...origin/p30-01/topology-identity
0	0
$ go version
go version go1.23.12 linux/amd64
$ go test ./internal/server/ -run 'TestP2805_|TestP31122_|TestP3132_|TestP3135_|TestP3171_' -count=1 -v
21 RUN / 21 PASS / 0 FAIL — ok github.com/falke-ai-circuit/probe/internal/server 3.164s
$ grep -rn 'dropL3SessionOwnedBy\|dropL3Session(' internal/server/relay_ws.go | wc -l  -> 18
$ (same, comment rows :1788 and :1865 excluded)                                        -> 16
$ grep -rn 'refuseRelayChannel(' internal/server/relay_ws.go | wc -l              -> 18
$ grep -rn 'refuseRelayChannel(' internal/server/*.go | grep -v _test.go | wc -l   -> 20 (18 + def + relay_sec.go:668)
$ grep -rn 'TestP3128_' internal/ --include=*_test.go | wc -l                     -> 0
$ grep -n 'writeForwardRefusal(' internal/server/*_test.go
    p31122_seal_refusal_test.go:56 (a call — the one fixture adaptation, §4)
    p31122s_l3_refusal_test.go:266 (a comment)
```

Zero product bytes, zero test edits: the 21-cell run and every grep above are read-only, and the
product tree's porcelain is empty at close. HEAD unmoved at `56c0bc5`.

## Decision log — deltas only

| # | decision | rationale | trade-off, accepted because |
|---|---|---|---|
| D3′ | The crypto question is `l3SessionLiveFor(key, l3OwnerOf(peer.l3Transport()))`, not `l3Session(key)` | Presence answers "some record exists for this id"; a v0 arrival under a stale record then gets a frame sealed under keys it never had — measured as P31-130 B2 | The overwritten-record residue (a superseded socket holding old keys) gets a posture frame it cannot open; that is byte-identical to `56c0bc5`'s behaviour and unchanged, and a fourth fact would need `s.conns`, which `l3_terminus.go:239-246` rules out as the liveness instrument |
| D9 | **No row authors nothing.** The old B2 row is deleted, not narrowed | On the direct leg "nothing" is silence that fires for the entire shipped-default population (B1); on the relayed leg it was never silence — `relay.go:702-708` writes plaintext instead, so the outcome was an unreadable frame plus a log line claiming nothing was authored | A peer whose record is genuinely gone now receives a frame it may not open instead of silence; on the relayed leg it received exactly that anyway, and on the direct leg the state is not reachable from any refusing door once phase 2 lands |
| D10 | The peer carries its **transport**, and `l3OwnerOf` maps a `*directConn` onto the raw socket | The record's owner token is the raw `*websocket.Conn` (`agent_sec.go:381`), installed before `newDirectConn` exists (`server_ws.go:535`); without the mapping every direct record reads as foreign and B1 returns with a new cause | One four-line helper in the writer's package, and a caller could hand the writer a different socket — which is already the contract every agent-ward write has |

## Open item

The table is fixed; the code is not written. Phase 1 (C5/C6 included) is what closes B1 and B2, and it
must land before phase 2's doors are re-pointed — phase 2 authors while the record is live, and that
argument assumes R10 is reachable, which is phase 1's predicate. P31-127 (the cut) must not land on
the old table.
