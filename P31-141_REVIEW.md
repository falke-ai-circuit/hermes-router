VERDICT FIX-FIRST /opt/data/tmp/probe123/P31/P31-141_REVIEW.md e15c277 suite: TestP3140 5/5 PASS at e15c277 (ok 10.598s, my run); go build ./... RC=0; go vet ./internal/server/ RC=0; go test ./internal/relay RC=0 (ok 27.970s); mutation M1 4 FAIL/1 PASS, M2 1 FAIL (both reverted, porcelain EMPTY); six probes (J1/J2/J3/H1/P1/B1) run in-package and deleted. Full ./internal/server not re-run (12-name baseline carried, not this unit's).

# P31-141 — GATE on P31-140 at e15c277

reviewed_by: reviewer
verdict: FIX-FIRST
verdict_sha_of_head: e15c277
unit: P31-141 · gate of P31-140 (coder=FIX) · repo `/opt/data/tmp/probe123/wt-p3140`
head verified as shipped: `git rev-parse HEAD` = `e15c27729d8fe618ff00846a85dc1557968e241c`, `git status --porcelain` EMPTY, HEAD == `origin/p31-140/uplink-dialer-half`. Every gate below ran against that tree; the only writes were throwaway probes, all deleted, porcelain re-verified EMPTY.

Working-tree note (disclosed, not hidden): at close time `git status` showed one change I did not author — the `log.Printf("[l1] uplink SEALED …")` line deleted from `internal/relay/l1.go:335` (1 deletion, nothing else). No gate quoted below ran in that state (V8's 27.970s and every mutation run predate it, porcelain verified EMPTY at each). Restored with `git checkout -- internal/relay/l1.go`; `sha256sum` of the file and of `git show HEAD:internal/relay/l1.go` both `4c727ad228957d7523601d1875dfd62971b263abe3631d39539d1089ac239d9b`; gates re-run on the restored tree: V1 exit 0, V3 `ok … 11.015s` exit 0, V8 `ok … 27.979s` exit 0, porcelain EMPTY. Recorded because a tree that changed under the review is a fact about the review.

RECIPIENT EXPERIENCE: ran the deliverable — dialled the shipped forwarder over real httptest websockets (A1-A5 in-package), then drove six adversarial probes through the same `uplink.connect()` (J1/J2/J3/H1/P1/B1). Not a read.

## 0. Gate results (true exit codes, no pipes)

    GOROOT=/opt/data/sdk/go1.23.12 GOTOOLCHAIN=local GOFLAGS=-mod=vendor

| gate | command | exit |
|---|---|---|
| V1 | `go build ./...` | 0 |
| V2 | `go vet ./internal/server/` | 0 |
| V3 | `go test ./internal/server -run 'TestP3140' -count=1 -v` | 0 — A1-A5 all PASS, `ok … 10.598s` |
| V8 | `go test ./internal/relay -count=1` | 0 — `ok … 27.970s` |

V5 `grep -n RunL1DialerHandshake internal/server/forward_uplink.go` → `544:		sealed, err = relay.RunL1DialerHandshake(c, l1cfg)` — a call site, not an import. Posture gating: see B1, it is NOT gated on the posture.
V6 `internal/server/l1_sec.go:69` → `DefaultUplinkSec = UplinkSecAllowPlaintext`, unchanged; no non-test caller sets `require` (`grep -rn "SetUplinkSec(" --include=*.go` → startup flag paths only).
V7 `git diff 4727552..e15c277 -- internal/server/l1_sec.go` → 0 lines. Listener half untouched.
Scope: `M relay/l1.go, M api_v1_phase4.go, M forward_policy.go, M forward_uplink.go, M l1_config.go, A p3140_uplink_dialer_test.go, M topology_identity.go, M uplink_self.go`. `forward_uplink.go` +152/−4; the 4 deletions are the `dialURL` rename and a struct-field realignment, so the registration/answer path is byte-identical.

## 1. V4 — can the cells actually fail? Yes, measured twice.

M1 — the call at `forward_uplink.go:544` replaced with `sealed = relay.L1Sealed{}` (no-op), everything else intact:

    --- FAIL: TestP3140_RequireSendsMarkerAndHello (0.11s)
        p3140_uplink_dialer_test.go:313: first frame type = "relay_register", want "peer_sec_hello" — the hello must precede relay_register (frames=1)
    --- PASS: TestP3140_AllowPlaintextIsByteIdentical (3.00s)
    --- FAIL: TestP3140_RequireFailsClosedWhenPeerIsPlaintext (3.10s)
        p3140_uplink_dialer_test.go:461: failure is not a typed refusal: forward: no answer to registration ... i/o timeout
    --- FAIL: TestP3140_RequireSealsWhenPeerRequires (0.13s)
        p3140_uplink_dialer_test.go:504: sealed dial between two `require` servers failed: PEER_SEC_REQUIRED: ... the peer opened with no X-PROBE-Sec advertisement
    --- FAIL: TestP3140_TwoServersSealedUplinkRoundTrip (0.11s)
        p3140_uplink_dialer_test.go:541: A could not establish the sealed uplink to B: PEER_SEC_REQUIRED: ...
    FAIL github.com/falke-ai-circuit/probe/internal/server 6.456s   MUT_EXIT=1

A2 stays PASS exactly as the brief requires — plaintext is *supposed* to be unaffected, so the guard is correctly scoped, not over-broad. A1/A3/A4/A5 die. The parent's result reproduces (the parent mutated the hello, I mutated the whole handshake; the red set differs by A3, which is the stronger result — A3 does not merely notice "no hello", it requires the *typed* `PEER_SEC_REQUIRED`, so an untyped transport error fails it).

M2 — made the marker unconditional (`L1DialHeaders(true)` + `L1MarkURL(…, true)` outside the `if seal`):

    --- FAIL: TestP3140_AllowPlaintextIsByteIdentical (0.00s)
        p3140_uplink_dialer_test.go:383: allow-plaintext set X-PROBE-Sec = "2" — the default's upgrade must be untouched

So A2 is a WIRE assertion, not a branch assertion: it bites a one-line wire change on the default path.

Restore: `cp` back, `sha256sum` = `90d3638855a61da0eccaa5554c44df07f6709e560d23be2d2935c3b9aca424b6` (matches the pre-mutation copy), `grep -c MUTATION` → 0 (rc=1), `git status --porcelain` EMPTY. Re-ran V3 → `ok … 10.598s`, exit 0. No residue.

## 2. J1 — does allow-plaintext stay byte-identical? YES, twice over.

Code: `l1_config.go:100-105` — `l1ForwardMaterial` tests `s.uplinkSecRequires()` FIRST and returns `relay.L1DialerConfig{}` before any store is touched; `connect()` then computes `seal := f.sealPosture(cfg)` = `cfg.Identity != nil` = false (`forward_uplink.go:522`, `:244`), so no header, no `?sec=`, no hello.
Wire: A2's own evidence `A2: no X-PROBE-Sec, query="", first_frame=relay_register, bytes=214` plus its assertions at `:382-407` (header absent, query `==""`, first frame `relay_register`, no `peer_sec_hello` in ANY frame, magic == `f.magic`, chan 0, body = the registration naming `f.LinkID()`). M2 above proves those assertions bite.
Behaviour: probe `TestZP3141_AllowPlaintextTouchesNoKey` (throwaway) — after a full allow-plaintext dial the store dir held `[servers.json]` and nothing else: no `server_identity.key` created, so the "no key opened" half of the claim is true, not just the wire half.

## 3. J2 — posture is read PER DIAL, measured.

`f.l1Material` is a func (`forward_uplink.go:153`, read at `:513` inside `connect()`), and `l1ForwardMaterial` calls `uplinkSecRequires()` on every invocation. Probe `TestZP3141_PostureIsReadPerDial` — boot allow-plaintext, dial (refused `PEER_SEC_REQUIRED` by the require peer), then `SetUplinkSec(require)` at runtime on the SAME `Server` and the SAME forwarder, dial again:

    J2 dial1 (allow-plaintext -> require peer): err=PEER_SEC_REQUIRED … typed=true code="PEER_SEC_REQUIRED"
    J2 dial2 (posture flipped to require): err=<nil>
    J2 dial2: B sec_state=sealed fp=041328ba38b2c040…

Per-dial, not cached at construction. The artefact states this (§1, "read at dial time") and the record is accurate.

## 4. J3 — unattributable target: the path exists, works, and is UNTESTED by the unit.

Code: `forwardPeerIdentity` (`l1_config.go:137`) returns `"",""` when no enabled `default_peers` record's normalised `Upstream` matches; `out.ToID` stays empty; `RunL1DialerHandshake` refuses at `relay/l1.go:153-157` (`"the peer record names no target id; to_id is what the listener checks to catch a redirect"`).
Probe `TestZP3141_NoMatchingPeerRefusesByName` (peer record naming a DIFFERENT upstream):

    J3: err=PEER_SEC_REQUIRED: … the peer record names no target id; to_id is what the listener checks to catch a redirect  typed=true code="PEER_SEC_REQUIRED"
    J3: frames=0 types=[]

Zero frames on the wire — no hello, no plaintext `relay_register` — so no empty `to_id` escapes and nothing falls back to plaintext. The path is CORRECT.
Coverage: all five shipped fixtures seed a MATCHING peer (`p3140WritePeers` at `:301, :364, :440, :498, :533`), so no shipped cell reaches the no-match arm. Real gap, stated as one: a regression here would be silent. Non-blocking (code verified by probe), fix list item 3.

## 5. BLOCKING B1 — the fail-closed answer is not fail-closed; the gate is the MATERIAL, not the posture.

`seal := f.sealPosture(l1cfg)` (`forward_uplink.go:522`) with `sealPosture` = `cfg.Identity != nil && len(cfg.Identity.Priv) > 0` (`:244-246`). `l1ForwardMaterial` returns `out` **without** an identity when `serverK1Identity()` errors (`l1_config.go:114-117`), logging *"the sealed dial will be refused by name"*. It is not refused by name: `seal` is false, so `RunL1DialerHandshake` is never called, and `connect()` proceeds to `relay_register` on a plaintext socket. The handshake's own first check (identity nil → `PEER_SEC_REQUIRED`, `relay/l1.go:140-147`) — the check `sealPosture`'s comment cites as the guarantee — is unreachable by construction, because it is gated on the very field that is nil.

Measured on the shipped tree, A=`require` with a 5-byte (corrupt) `server_identity.key`, B an allow-plaintext peer:

    [l1] forward uplink: cannot resolve this server's K1 identity: session: server identity store unusable: …server_identity.key holds 5 bytes, want a 32-byte seed; refusing to mint over it — the sealed dial will be refused by name
    B1: connect err=<nil> ; A link up=true sec_state="plaintext" peer_fp=""
    B1: B recorded peer srv-p3141-a sec_state="plaintext" admission="admitted"

A server told `--uplink-sec=require` came UP, admitted, on a plaintext outbound link, and logged that it would refuse. This is the defect P31-140 exists to kill, one layer down. Reachability: not first-boot (a fresh store mints successfully); it needs a corrupt/short/unreadable key or a store dir that cannot be written — i.e. exactly the degraded state where an operator needs the posture to hold. The peer backend path does not share this hole: `relay.go:424` calls the handshake on `UplinkSecRequires()` — the POSTURE — so nil identity refuses there. The forwarder is the only dialer gated on material.

Grep confirms nothing pins the equivalence: `sealPosture` appears only at `:244` and its one call site `:522`; no cell asserts `posture==require ⇒ seal`, and A3/A4/A5 all have a loadable K1.

## 6. BLOCKING B2 — the dialer-side pin is claimed, registered, and never invoked.

Artefact §1: *"The completed handshake pins the peer through `SetOnSealed` → `pinPeerIdentity`, the same durable record the listener path writes."* Registration exists (`forward_policy.go:617` → `nf.SetOnSealed(...)`, stored at `forward_uplink.go:218`), but nothing reads it back: `onSealedNow()` (`:223`) has ZERO callers repo-wide, and `f.onSealed` is never dereferenced in `connect()` or anywhere else.

Measured, probe `TestZP3141_DialerSidePinAfterSealedDial` — both ends `require`, dial completes sealed:

    P1: A.peers[B] identity_fp="" sec_state="" ; peerIdentityPin="" ok=false ; A's sealed peer_fp="b777ceeb3cbb0ea6499541025645e71e76e0468eaf5c5d8c8dd25fa5a66c8c1e"

A negotiated and recorded B's fingerprint for the life of the socket, and A's durable peer record for B stays empty. Consequence: `ToPin` is empty on EVERY redial forever, so "pin at first sealed contact" never becomes a pin on the outbound leg — the outbound direction is permanently trust-on-first-use, and an operator reading `servers.json` sees no fingerprint. The listener path (`peers.go:458` → `l1ConfigFor`'s `OnSealed`) does pin, so the artefact's "same durable record" is false in the direction it claims. A load-bearing claim behind an unexercised seam — E4 dressed as fact.

## 7. Non-blocking findings

- N1 `l1Config.go`'s log line at `:116` is the same lie as B1 and should not survive the fix.
- N2 Artefact §8's open item names the no-peer-record refusal but not the unloadable-K1 plaintext path (B1). The record understates its own fail-open surface.
- N3 A1's `wire.waitFirst` proves *a* frame arrived, then asserts on it; a build that sent `relay_register` first would fail A1 at `:312` — verified red under M1 — so this is sound, not a hole.
- N4 Not re-run to completion: the full `./internal/server` suite (baseline 12-name failures are not this unit's; the artefact's targeted sweep naming `TestP2108_TwoHopChain`/`TestP2108_DeadHopStaysNamed` is consistent with `BASELINE_CURRENT_487ca5e.md`). Not primary evidence, per brief. `make build` exit 0 and `make vet` exit 0 (whole tree) were run afterwards on the restored tree. `make test` (which is `go test ./... -v -count=1`) produced 8 packages `ok` including `internal/relay 28.032s`, **0 `--- FAIL` lines**, then was terminated inside `internal/server` at ~300s — the documented state of that package (artefact §5: 600s default-timeout run with a goroutine dump in `handleRelayConnection`). Completing it is not possible within a turn's budget; per brief it is not this unit's gate. The remainder — every package except `internal/server` — re-ran to completion separately: exit 0.

## 8. Shape (G-SHAPE-FINDING)

SHAPE reuse internal/relay/l1.go:RunL1DialerHandshake — `forward_uplink.go:544` calls the extracted exchange; no second handshake authored. Verified by diff: `relay/l1.go` +172/−50 is the extract-and-rename (`runL1DialerHandshake` survives at `:314-337` as a wrapper over `RunL1DialerHandshake` + status surfaces), and `relay` stands green at 27.970s.
SHAPE parallel internal/server/l1_config.go:l1ForwardMaterial (:100) vs internal/server/l1_config.go:l1ConfigFor (:43) — a second resolver of the same four values (posture, K1, own id, peer id+pin) for the second dialer, plus a NEW peer lookup `forwardPeerIdentity` (:137) that scans `doc.DefaultPeers` by normalised upstream; no pre-existing upstream→peer-id resolver exists (`grep normalizeUpstreamURL` in `internal/server` non-test: `peers.go:820`, `host_agent.go:61`, `forward_uplink.go:167/464`, `uplink_self.go:108` — none maps an address to a peer id). The duplication is defensible for the record shape, but it is duplication: B1 is where the two twins diverged in behaviour (one refuses on nil identity, the other dials plaintext), which is the cost of the parallel being paid already.

## 9. Nemesis gate — three hostile attacks

1. **"The default is only wire-identical, not behaviour-identical."** Attacked by probing the store dir after an allow-plaintext dial: `[servers.json]` only, no key minted. Claim survives.
2. **"The cells are branch assertions in wire clothing."** Attacked twice: suppressing the handshake reds four cells and leaves A2 green; making the marker unconditional reds A2 on the header. Both cells bite wire facts. Claim survives — but note the brief's premise ("A2 is supposed to be unaffected") is confirmed rather than assumed.
3. **"`require` means require."** Attacked with a corrupt K1 — and the attack WON: link up, plaintext, admitted, while the log promised a named refusal. This is the finding, and it is the exact asymmetry the unit was chartered to remove (enforced on the receiving side only) reappearing behind a degraded key. Not a charitable-read candidate: two independent reads (the code path, and a live admitted plaintext link between two real Servers) agree.

Drift check — request-drift: the ask was "give the SERVER's outbound uplink the L1 dialer half". Delivered and demonstrated. implementation-drift: the extraction is honest (one implementation, relay green, no second handshake); the drift is in the *gate condition*, which should be the posture and is the material. verification-drift: the cells verify the happy path and the old-peer refusal; they never verify "posture require + no usable identity", which is why B1 shipped green.

## 10. Fix list

1. Gate the handshake on the POSTURE, not the material: `seal := f.sealPosture(l1cfg)` must become "this server requires sealing" (`s.uplinkSecRequires()` reaching the forwarder, or `l1ForwardMaterial` returning a posture flag that `connect()` consumes), so nil identity under `require` reaches `relay/l1.go:140` and refuses by name. Then B1's probe must be a shipped cell: `--uplink-sec=require`, corrupt/short `server_identity.key`, allow-plaintext peer → typed `PEER_SEC_REQUIRED`, zero `relay_register` frames, link not up.
2. Call the registered callback on a completed sealed dial (`if fn := f.onSealedNow(); fn != nil { fn(sealed.PeerFP, sealed.Transcript) }` in `connect()` where `upstreamSecState` is set), and pin the fact: after a sealed dial A's own peer record for B carries `identity_fp == sealed.PeerFP` and `peerIdentityPin(B)` returns it. Without the cell, the seam stays dead and the claim stays false.
3. Ship the J3 cell: `require`, a peer record naming a different upstream, zero frames, typed `PEER_SEC_REQUIRED`.
4. Correct `l1_config.go:116` so the log names what actually happens, and extend artefact §8 to state the unloadable-K1 path and that it is closed by fix 1.

## 11. Verdict

FIX-FIRST. The extraction is real, the default is untouched on the wire and in behaviour, the listener half is untouched, the relay is green, five cells bite, and the fail-closed posture works whenever the K1 loads. But `--uplink-sec=require` still yields an admitted plaintext outbound link in the one degraded state that matters (B1, measured), and the dialer-side pin the record claims does not exist (B2, measured). Both are the unit's own subject matter. Re-gate on the two probes above, run as shipped cells.
