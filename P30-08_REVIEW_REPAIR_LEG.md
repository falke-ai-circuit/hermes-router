# P30-08 — independent review of the P30 repair leg (P30-06 + P30-07)

reviewed_by: reviewer
verdict: FIX-FIRST
verdict_sha_of_head: dc9aa0db28d5f413a987d1fa838368a6f3498a82

VERDICT FIX-FIRST dc9aa0db28d5f413a987d1fa838368a6f3498a82 P3001/P3006/P3007 20/20 cells PASS (16 server + 4 relay), full suite 11 FAIL (known set, identical)

**Commit:** `dc9aa0db28d5f413a987d1fa838368a6f3498a82` — this unit made NO commit to the product
tree, exactly as P30-05 did not. Every mutation was on `git archive` copies under
`/opt/data/tmp/p3008*`; `wt-p3001` measured `porcelain 0` at `dc9aa0d` before and after. This
artefact itself is committed in `/opt/data/plugins/hermes_router` (the repo the P30-05 review
artefact lives in, per that precedent), message naming P30-08.

---

## 0. What this review is and how it was run

Both units reviewed at ONE head: `dc9aa0db28d5f413a987d1fa838368a6f3498a82`
(`P30-07` contains `899f579`; `origin == HEAD`, `porcelain 0` measured before and after).
Damage was done on `git archive` copies under `/opt/data/tmp/p3008*` — the product worktree was
never edited.

Two distinctions are used throughout:

- **MEASURED-BY-ME** — I ran it in this session and the output is in this document.
- **INHERITED** — taken from the units' artefacts or closes, with the source named. Inherited
  numbers are never load-bearing here.

The suite measurement in §5 was taken at this head in this session; no number in this review is
copied from a parent or child close.

---

## 1. F1 — the producer reads the real frame. **CONFIRMED**

### 1.1 The covering cell is not the map-literal trap (source read, MEASURED-BY-ME)

`internal/relay/p3006_advertise_test.go:25-46` builds the first frame from the production types:

```go
info, _   := json.Marshal(protocol.AgentInfo{Name: name, Version: "1.20.4", ...})
frame, _  := json.Marshal(protocol.Envelope{ID: "agent-info", Type: "agent_info", Result: info})
```

No `map[string]interface{}` anywhere in that file, so the `result.name` tag is actually
consulted. The parse path under test is `internal/relay/relay.go:83 clientNameFromFirstFrame`
→ `protocol.Envelope` → `protocol.AgentInfo` → `strings.TrimSpace(info.Name)`. The cell then
asserts the id is `relay/<relayID>/<name>` (`relay.go:74 clientID`), which matches the
receiver's own composition at `internal/server/relay_ws.go:473`
(`fmt.Sprintf("relay/%s/%s", session.relayID, agentID)`). The two compositions agree, which is
what makes the advertisement dedupe against a live channel instead of duplicating it.

### 1.2 My own run, not the producer's construction (MEASURED-BY-ME)

I did not stop at the cell. I built the real binaries from this head
(`go build ./cmd/probe-relay…` → `./bin/probe relay`, `./bin/probe-client`) and used a
stand-in upstream that **constructs no metadata at all** — `run/capture_reg.py`, ~60 lines,
opens a socket, records the bytes the relay sends, answers a framed `peer_hello`. Every field
in the recorded frame was produced by the relay's own `advertisedSnapshot()`.

Two real agents (`local-sensor-01`, `local-sensor-02`) connected to the real relay on
`127.0.0.1:17701`; the relay then registered upstream:

```
conn 1 advertised_children = [
  {"id":"relay/radxa-relay/local-sensor-02","name":"relay/radxa-relay/local-sensor-02","forwarded":false},
  {"id":"relay/radxa-relay/local-sensor-01","name":"relay/radxa-relay/local-sensor-01","forwarded":false}]
```

Both real clients appear, with the receiver's id convention and `forwarded:false`. Under the
old parse this set was empty for every real client — the defect F1 named.

### 1.3 The cell bites (MEASURED-BY-ME, copy `p3008_f1r`)

Old three-guess parse restored at the single parse site:

```
--- FAIL: TestP3006_RealClientFirstFrameIsAdvertised
    advertisedSnapshot = 0 entries ([]), want 1 — a real client's first frame must be readable
```

The F1 cell is not decorative. **F1 holds.**

---

## 2. F2 — zero-client claim survives real JSON, nil still absent. **CONFIRMED**

### 2.1 Both directions, through real JSON, importing the product type (MEASURED-BY-ME)

`f2/main.go` marshals `relay.RelayMetadata` (the product's own wire type, not a restatement) and
prints what survives:

```
empty-claim            present=true  raw=[]
old-peer-nil           present=true  raw=null
two-children           present=true  raw=[{"id":"relay/r/a","forwarded":false},{"id":"relay/r/b","forwarded":false}]
```

Same probe, receive side:

```
wire-absent (old peer) -> nil slice: true  len: 0
wire-null   (old peer) -> nil slice: true  len: 0
wire-empty  (claims 0) -> nil slice: false len: 0
```

The distinguishability F2 exists to create is real and survives round-trip: a fresh relay with
no clients emits `[]`; a peer with no claim emits `null` or nothing; the consumer separates them
(`nil` vs non-nil empty). The old-peer case remains distinguishable from the empty-claim case.

This is also confirmed on the wire by the real producer: the zero-client registration captured in
§1.2's first frame carried `"advertised_children": []` with the key present while the relay had no
clients attached.

### 2.2 Both directions bite (MEASURED-BY-ME, copy `p3008_f2r`)

`omitempty` restored on the wire tag:

```
--- FAIL: TestP3001_EmptyAdvertisementIsAClaim
--- FAIL: TestP3006_EmptyAdvertisementIsOnTheWire
--- PASS: TestP3006_OldRelayOmitsTheField
```

The empty-claim cells go RED and the old-peer cell stays GREEN — which is the correct asymmetry:
removing `omitempty` must not damage the absent case, and it does not. **F2 holds.**

### 2.3 One thing the cell could have passed for the wrong reason (checked, not blocking)

`TestP3001_EmptyAdvertisementIsAClaim` was rewritten this unit to cross a real socket rather than
injecting the slice past the boundary (`p3001_topology_identity_test.go` diff: old body called
`rs.setAdvertisement([]AdvertisedChild{}, …)` directly). The new body marshals
`relay.RelayMetadata` in the helper and registers over `httptest`, so the tag is met. Verified by
the RED above — the old body would have stayed green under the restored tag.

---

## 3. F3 — SetHostID wiring. **CONFIRMED, with one cell that does not bite**

The wiring is `internal/server/forward_policy.go:384 nf.SetHostID(s.ownHostID())`, on the live
path (`SetUplinkForwardTarget → forwardArrival → uplinkForward`). The covering cell
`TestP3006_ForwarderWiringDeclaresHostID` drives two real servers over real sockets and reads the
`host_id` the UPSTREAM recorded — not a field the test set.

Revert (MEASURED-BY-ME, copy `p3008_r3`, line deleted):

```
--- FAIL: TestP3006_ForwarderWiringDeclaresHostID (3.05s)
```

Full focused run on that copy: the only RED. **F3's covering cell bites.**

One honest note, since the brief asks me to check what the new cell reads: the older
`TestP3001_ForwarderDeclaresHostID` (`p3001_realproducer_test.go:17`) stays GREEN under the same
revert. It sets `f.hostID` on a struct literal and reads it back — it never touches
`forward_policy.go`. It is harmless (it is a wire-shape assertion, not a wiring assertion) but it
is not coverage of F3 and must not be cited as such. The P30-06 artefact does not cite it for F3;
it cites the new cell. Correct.

**F3 holds.**

---

## 4. F5 — the cap on the only live path. **CONFIRMED**

`capAdvertisement` is called at `internal/server/relay_ws.go:323`, the registration path — the
live one. I grepped every reference to the mechanism before calling any cell decorative, exactly
because the parent lost a round here:

```
topology_identity.go:70    func capAdvertisement(...)          (definition)
relay_ws.go:323            session.setAdvertisement(capAdvertisement(relayID, meta.Advertised), …)
relay_ws.go:645            len(adv.Children) > maxAdvertisedChildren   (the DEAD frame path, F9)
```

Revert applied **at the call site** (`p3008_r5`), not at the dead path:

```
--- FAIL: TestP3006_RegistrationCapIsEnforced
    rendered 2500 children from a 2500-entry claim, want the cap 2000
```

I also reproduced the parent's own failure mode to check the trap is real: disabling the
`case "advertised_children"` check leaves the cell GREEN, because nothing produces that frame
(F9, queued). A green-on-revert is therefore ambiguous until the revert is confirmed to have
reached the live path — my first attempt at this revert (mutating `capAdvertisement` to a no-op)
also failed to build for an unrelated reason (`log` became unused), which is a reminder that a
build failure must not be read as a GREEN.

Truncation-not-refusal is the right call and is stated in the code: a refused claim would leave
`advSeen=false`, rendering identically to a pre-P30-01 relay and re-creating the F2
indistinguishability. **F5 holds.**

---

## 5. F7 — both directions, with the revert. **CONFIRMED for the two stated shapes; the gate's predicate is narrower than its own doc**

### 5.1 Both directions hold at this head (MEASURED-BY-ME)

Cells at `dc9aa0d`: `TestP3007_TwoRelaysOnOneBoxStayTwoNodes` PASS (two listeners, same host,
two nodes, own children each, no aliases, `identity_confidence: unknown`);
`TestP3007_ForwarderFoldStillProves` PASS (forwarder link folds, alias carried,
`identity_confidence: host-id`); `TestP3007_DisagreeingServerIDsNeverMergeOnHostID` PASS;
`TestP3007_SameServerIDStillMergesExplicitly` PASS (explicit branch untouched).

### 5.2 Revert `hostIDMayProve` → gate returns true (MEASURED-BY-ME, copy `p3008_r7`)

```
--- FAIL: TestP3007_TwoRelaysOnOneBoxStayTwoNodes
    got nodes=[server radxa-relay] — a folded listener is invisible to the operator
--- FAIL: TestP3007_DisagreeingServerIDsNeverMergeOnHostID
    merged on host_id="shared-box-01"; nodes=[server edge-a]
--- PASS: TestP3007_ForwarderFoldStillProves
--- PASS: TestP3001_OneNodePerProvenPeer
--- PASS: TestP3001_UnprovenPairStaysTwoNodes
--- PASS: TestP3007_SameServerIDStillMergesExplicitly
```

That is the asymmetry the ruling claims: the two "stay two" cells RED, every fold cell GREEN.
A green fold cell on revert is correct — the gate *preserves* the fold, it does not create it.

### 5.3 BLOCKING: the gate recognises a forwarder by the `fwd-` spelling, not by the "no listener" behaviour its own doctrine states

`hostIDMayProve` decides "forwarder-style" with
`isForwarderStyleID(id) = strings.HasPrefix(id, "fwd-")` (`topology_identity.go:531`). The
doc comment one screen above defines the same case behaviourally: *"one side is a forwarder-style
link … no independent listener, an id derived from that box."* The predicate implements the
spelling; the doctrine states the behaviour. They diverge in both directions.

**Reachable false positive (MEASURED-BY-ME, `p3008_x`).** `--relay-id` is a free-form operator
string (`cmd/probe/relay.go`), and the relay id becomes the node id. A relay that **owns a
listener** but is named with a `fwd-` prefix is classified as a forwarder link, so equal HostID
folds a real listener away:

```
node id=radxa-relay-443  modes=listen=0.0.0.0:443  conf=host-id  aliases=[fwd-edge-a]
        children=[relay/fwd-edge-a/agent-on-7701]
PREFIX FALSE POSITIVE: "fwd-edge-a" OWNS ListenAddr 0.0.0.0:7701 but was demoted to an alias
        because its id begins with fwd-; its child moved off it
```

`fwd-edge-a` is gone as a node; its child now hangs off the *other* listener. That is exactly the
F7 defect — a listener the operator runs is invisible, its clients attributed to a different node —
reached through a name rather than through a genuine forwarder link.

**Latent false negative, not reachable today (MEASURED-BY-ME, `p3008_x`).** The mirror case also
fails: a forwarder link on the same host with an id that does **not** begin with `fwd-`
(measured with `p3006-ds`) stays a separate node with `conf=unknown`, so acceptance A does not
hold for it. I checked reachability before grading it and it is **not** reachable at this head:
`forwarderID` is written only by `SetForwarderID` (`forward_policy.go:628`), and that method has
**no non-test caller** in this tree — `forwardLinkIDLocked()` therefore always returns
`fwd-<chain>` in production. So this half is a latent gap in the predicate, not a live defect. I
am recording it as such rather than inflating it.

Both halves come from the same root, and the same fix closes both: test whether the link carries
its own `ListenAddr` (the behaviour the doctrine names), with `fwd-` at most a fallback.

**Order-independence checked, no defect** (MEASURED-BY-ME, `p3008_x`): with the forwarder link
registering FIRST, the fold still produces canonical `radxa-relay` with
`aliases=[fwd-server-7b2fadc8c3ca]` and `conf=host-id` — `relayNodeFor`
(`topology_identity.go:504-514`) refuses to merge a peer into a forwarder-style id. There is a
literal `fwd-`-vs-operator-facing preference there too, but it fails safe.

### 5.4 The two directions were also driven with real binaries (MEASURED-BY-ME)

A real relay registered to the real server and rendered through the production
`GET /api/v1/topology`:
`[server] peer up id=radxa-relay listen=127.0.0.1:17701` — a real producer registration, from
`Receive` to node resolution. The two-listener shape and the fold shape are pinned by the cells in
§5.2 and are stated as such; the live rig confirms the registration path, not a second copy of the
resolver.

---

## 6. Suite parity at the final head

Measured by me at `dc9aa0d` (round: one full run, this session, `p3008`):

```
FAIL github.com/falke-ai-circuit/probe/internal/server  685.610s
ok   github.com/falke-ai-circuit/probe/internal/relay    28.047s
```

The `--- FAIL` name set, compared name for name against the known eleven
(`comm -23` / `comm -13` both empty, `diff` identical — a set, not a count):

```
TestCredentialExec_Negatives
TestCredentialExec_RedactsAllSinks
TestP1904_CredentialsGetBodiesNeverCarryToken
TestP1904_RotateAgentEndToEnd
TestP19R26_PostRestartIdempotentRerotate
TestP19R26_RestartKeepsRotatedToken
TestP19R26_RotationsPersistIncrementally
TestP2107_RotationReformsOneNodeOnly
TestP2108_DeadHopStaysNamed
TestP2108_TwoHopChain
TestP818ExecRefusesMismatchedJobClaim
```

Eleven, identical, zero new, zero missing, and no P3001/P3006/P3007 name among them.
`internal/relay` is green. My durations are longer than the parent's because the full suite and
several probe copies ran concurrently on this host; duration is not load-bearing, the name set is.

Focused gates at this head (MEASURED-BY-ME):

```
go build ./...                                  exit 0
go vet ./internal/server/ ./internal/relay/      exit 0
TestP3001|P3006|P3007 server -count=1            16/16 PASS (ok 0.380s)
TestP3001|P3007 server -race -count=1            ok 1.229s, no DATA RACE
TestP3006 relay -count=1                         4/4 PASS (ok 0.004s)
```

20 focused cells in total across the two packages, all PASS.

---

## 7. The parent's citation defect — graded

`P30-06_REPAIR_ADVERTISE.md:23-24` says: *"Two new files … four touched. `git diff --stat`: 6
files, +124/−46."*

MEASURED-BY-ME: `git diff --numstat d41efc1..899f579` → **8 files, +408/−46**.

The file names in the artefact's list are right; the counts are wrong, and the "+124" understates
the diff by 284 added lines. I checked whether anything is *unaccounted for*: the artefact names
all eight files by name somewhere (`mux.go`, `relay.go`, `p3006_advertise_test.go`,
`p3001_registration_adv_test.go`, `p3001_topology_identity_test.go`, `p3006_wiring_test.go`,
`relay_ws.go`, `topology_identity.go`) — the undercount is arithmetic, not a hidden change.

**Grade: non-blocking, but it is the wrong grade to call it "cosmetic".** A review artefact's diff
line is the number a reader uses to size the change, and being wrong by 3.3× on the file count and
284 lines is a measurement error in the section other readers trust. It does not change what the
unit did — I verified the work from the tree, not the number — so it does not hold the release.
It does need correcting in the artefact, not in a close note, because the artefact is the document
of record. (Same class as the P30-01 §5 defect the parent itself flagged; one grade milder only in
that the underlying work here is present.)

---

## 8. Drift check (triple loop)

- **Request drift:** the two units' claims (F1 parser, F2 tag, F3 wiring, F5 cap; F7 gate) map
  to the four F-numbers and the F7 ruling this leg was dispatched for. Nothing in the repair
  solves a different problem than the one named. Clean.
- **Implementation drift:** one real gap — §5.3, the gate implements the *spelling* of
  "forwarder-style" where its own doctrine states the *behaviour*. Also carried: the
  `relay/<relayID>/<name>` convention now exists in two packages
  (`relay.go:74` and `relay_ws.go:473`) with only a comment binding them; a change to one without
  the other re-introduces duplicate rendering, and no cell spans both. Named, not blocking.
- **Verification drift:** the parent's own numbers re-derived here rather than inherited (suite
  set, diff counts, all four reverts). One parent claim I could not confirm as stated and did not
  need to: the F5 wrong-site story reproduces as described (dead path stays green), so the
  lesson the parent recorded is true.

---

## 9. Hostile attacks (nemesis gate) — ≥3, all addressed

1. **"The F1 cell is a map literal in disguise."** Attacked: read the helper body — it marshals
   `protocol.AgentInfo`/`protocol.Envelope`. Then ran a real relay binary against a stand-in
   upstream that builds nothing, and got the two real clients back. Not vacuous.
2. **"The empty-claim cell passes because the helper injects past the boundary."** Attacked: read
   the diff (old body did inject; new body crosses `httptest`), then restored `omitempty` and got
   RED on both empty-claim cells. Bites.
3. **"The F5 revert went to the dead path again."** Attacked: grepped every reference to the
   mechanism first, mutated the live call site, reproduced the dead-path-green trap deliberately,
   and discarded one revert that failed to build rather than reading it as GREEN.
4. **"F7's gate is really just the two shapes the cells were written for."** Attacked with an
   id the cells do not use. Two probes, both informative: a non-`fwd-` *forwarder* id does not
   fold (latent — `SetForwarderID` has no production caller, so I graded it latent, not live), and
   a `fwd-`-named *listener* does fold away (live — `--relay-id` is free-form). §5.3, and it is why
   this review is not a PASS. My first draft of this finding claimed the false-negative half was
   live; grep falsified my own claim and the section was rewritten to what I could measure.
5. **"The suite is green enough — the eleven are flakes."** Attacked: compared the name set, not
   the count; the eleven are the known set name for name, and no P3001/P3006/P3007 name appears.

Recipient POV: the recipient here is the operator reading `GET /api/v1/topology`. What they act
on is: does a peer's client appear at all (F1: yes, verified on a real binary), can they tell
"advertises nothing" from "too old" (F2: yes, both directions), does a hostile claim flood their
view (F5: capped, truncated and logged), and is every listener they run visible (F7: yes for
listeners; **no for a forwarder whose id is not `fwd-`** — its children vanish onto a second node
while the operator-facing node shows none).

---

## 10. Verdict and required fixes

**FIX-FIRST at `dc9aa0db28d5f413a987d1fa838368a6f3498a82`.** F1, F2, F3 and F5 hold. F7's two
stated directions hold at this head, but the gate's predicate is narrower than its own doctrine
and acceptance A fails for a forwarder id that is not `fwd-`-prefixed. The release stays closed.

Numbered, minimal:

1. `hostIDMayProve` must test the property, not the spelling: a link "owns no listener" when it
   carries no `ListenAddr` (or an equivalent behaviour test), with `fwd-` at most a fallback.
   Both directions need a cell: a listener named `fwd-*` must stay two nodes, and a same-host
   forwarder with a non-`fwd-` id must fold.
2. Correct `P30-06_REPAIR_ADVERTISE.md:23-24` to `8 files, +408/−46` in the artefact itself.
3. (Carried, not required here) F4, F6, F9, registration-time-only advertisement; the duplicated
   `relay/<relayID>/<name>` convention in two packages wants one shared helper or a cell that
   spans both.

Carried as correct: F4, F6, F9 and the registration-time-only limit are out of scope for this
review and are not re-required.
