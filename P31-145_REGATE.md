VERDICT PASS /opt/data/tmp/probe123/P31/P31-145_REGATE.md 69096fa R1 0 · R2 0 · R3 8/8 PASS 13.116s · R3-race 0 races · R4 ok 27.959s · M-B1 7 FAIL (A2 green) · M-B2 1 FAIL

# P31-145 — RE-GATE of P31-140F at 69096fa (independent re-measurement of P31-141's B1 + B2)

reviewed_by: reviewer
verdict: PASS
verdict_sha_of_head: 69096fa
head_full: 69096fa18ad8f34b3005ca41e01ed0561e565066
repo: /opt/data/tmp/probe123/wt-p3140 (branch p31-140/uplink-dialer-half)
base_gated: e15c277 (P31-141's FIX-FIRST head)
mode: re-gate from the shipped blob. No repair, no default flipped, no file edited except two
      throwaway probes (deleted) and two mutation-reverts (restored, proven).

`git status --porcelain` at START: EMPTY. At CLOSE: EMPTY. HEAD == origin/p31-140/uplink-dialer-half
(`git rev-list --left-right --count origin/...HEAD` = `0  0`). 56 sibling worktrees exist under
/opt/data/tmp/probe123; this gate never left wt-p3140.

## 0. Frame, recipient, and the lane

REQUEST (extracted): not "is P31-140F good code" — "did the two findings I measured at e15c277
actually go away, measured the same way I measured them". The recipient of this artefact is the
orchestrator deciding whether P31-140 closes; the recipient of the *code* is an operator running
`--uplink-sec=require` who believes the flag means what its help text says.

RECIPIENT EXPERIENCE (logged before the first source file open, G-USE-DONT-READ):
  RECIPIENT EXPERIENCE: shipped the degraded state onto a live socket — a real Server with a 5-byte
  server_identity.key and posture `require`, dialling a real allow-plaintext Server and a recording
  wire. Observed: `code="PEER_SEC_REQUIRED" upgraded=true frames=0 marker="2"`, `up=false`,
  `B_admission="" B_sec_state=""`. Then mutated the fix out and watched it come back:
  `connect returned nil with a corrupt K1 … the dial went out unsealed` + `[servers] peer up
  id=srv-p3140-a1c`.

## 1. G1 — B1 is the POSTURE now (MEASURED, not read)

The gate: `forward_uplink.go:271 func (f *UplinkForwarder) sealPosture() bool` returns
`fn != nil && fn()`, where `fn` is `l1Posture`, wired at `forward_policy.go:622`
`nf.SetL1Posture(s.uplinkSecRequires)`. The material no longer gates anything: `l1cfg` decides what
the handshake has to work WITH, the posture decides whether it runs AT ALL.

Shipped degraded state, run this session (probe, then deleted — the permanent cell reproduces it):

    (a) code="PEER_SEC_REQUIRED" upgraded=true frames=0 marker="2"

`upgraded=true` is the assertion the permanent cell does NOT make, and it matters: with only a frame
count of zero, "refused before the socket existed" and "refused after the upgrade" are
indistinguishable. The socket upgraded, carried `X-PROBE-Sec: 2`, and then wrote NOTHING. That is the
fail-closed path reached on a live wire, not re-worded.

Killing detail — whose refusal fired. The error text is

    PEER_SEC_REQUIRED: --uplink-sec=require needs this server's K1 identity, and none was supplied
    to the relay — refusing rather than dialling unsealed

which is verbatim `relay/l1.go:141-144`, i.e. THE HANDSHAKE'S OWN FIRST CHECK. J1's question —
"was `relay/l1.go:140`'s nil-identity check unreachable by construction" — is answered: that check is
what refused. Not the log line in `l1_config.go`, not a forwarder-side guard.

Permanent cell `TestP3140_RequireCorruptK1RefusesByName` (`p3140_uplink_dialer_test.go:604`) —
judged, as instructed, on whether it asserts the WIRE:

- asserts the typed code (`isForwardRefusal` → `RefusalPeerSecRequired`);
- asserts `selfUplinkReading()` up == false;
- asserts the PEER's own durable record: `rec.Admission != "admitted"` (half 1, real allow-plaintext
  Server);
- asserts `wire.frameCount() == 0` after a 2 s settle window (half 2, recording wire) — a WIRE fact;
- asserts the upgrade still carried the marker (`marker == ""` fails) — so the posture was read even
  though the dial was refused.

Not an error-string assertion. It bites the wire. Verdict on the cell: sound.

What the cell does NOT assert, and I did: that the wire UPGRADED before staying silent (§1 above), and
that no `peer up` surface is written. On the green run `grep -c "peer up id=srv-p3140-a1c"` = **0**
(under M-B1 the same grep is 1 — the false "up" the predecessor measured). Both directions measured.

## 2. G2 — B2 pins, and the pin is CONSULTED (MEASURED)

Cell `TestP3140_DialerSidePinAfterSealedDial`, green run:

    B2: sealed fp=ba3722a2c21a46b88d134bd996e558100925841f646c607fcd992c4801af8570;
        A record identity_fp=ba3722a2c21a46b88d134bd996e558100925841f646c607fcd992c4801af8570;
        peerIdentityPin ok=true; on disk=true

Three surfaces, not one: the in-memory durable record, the accessor the NEXT dial reads, and the
bytes of `servers.json` on disk. The cell also asserts the fixture is clean first (`peerIdentityPin`
is false BEFORE the dial), so a pre-seeded pin cannot make it pass.

The call site is right: `forward_uplink.go:693-695` invokes the callback AFTER `f.mu.Unlock()` (so the
durable write's inventory lock cannot deadlock against the forwarder lock), only on `seal &&`, and
before `go f.dispatch()` — the pin is durable before any agent traffic rides the link. `onSealedNow()`
— the dead accessor P31-141 named — is GONE: `grep -rn onSealedNow --include=*.go .` = 1 hit, and it is
the historical comment at `p3140_uplink_dialer_test.go:735`.

## 3. Gates — true exit codes, `$?` read from the command itself, never from a pipe

    export GOROOT=/opt/data/sdk/go1.23.12 GOTOOLCHAIN=local GOFLAGS=-mod=vendor GOPATH=/opt/data/gopath

    R1  go build ./...                                        RC=0
    R2  go vet ./internal/server/                             RC=0
    R3  go test ./internal/server -run 'TestP3140' -count=1    RC=0   8/8 PASS  13.116s
    R3b same, after mutation restore                            RC=0   8/8 PASS
    R3r go test ./internal/server -run 'TestP3140' -count=1 -race  RC=0  0 DATA RACE  12.907s
    R4  go test ./internal/relay -count=1                      RC=0   ok 27.959s
    R5  git diff e15c277..69096fa -- internal/server/l1_sec.go  0 lines (listener untouched)
    R6  DefaultUplinkSec = UplinkSecAllowPlaintext (l1_sec.go:69). Non-test SetUplinkSec callers:
        cmd/probe/serve.go:238, cmd/probe-server/main.go:253 — both pass the parsed flag, whose
        default is "" and whose env fallback is PROBE_UPLINK_SEC. No non-test caller sets `require`.

Per-cell log lines from R3b (my run, my numbers — they differ from the coder's only in negotiated
fingerprints and ports, which are freshly generated):

    A1: marker=2 query="sec=2" first_frame=peer_sec_hello frames=1
    A2: no X-PROBE-Sec, query="", first_frame=relay_register, bytes=214
    A3: code=PEER_SEC_REQUIRED frames=1 up=false reason="forward link has no live socket"
    A4: B sec_state=sealed fp=18ba022ca009724f; A peer_fp=e6d25688713ff8bc T=6dc9ceade352699a
    A5: A edge sec_state=sealed state=up upstream=ws://127.0.0.1:44923/ws; B peer sec_state=sealed fp=a9ad32b0dbc62938
    B1: code=PEER_SEC_REQUIRED frames=0 marker=2 B_admission="" B_sec_state=""
    B1b: code=PEER_SEC_REQUIRED frames=0 up=false
    B2: sealed fp=ba3722a2…; A record identity_fp=ba3722a2…; peerIdentityPin ok=true; on disk=true

Note A3 vs B1: A3 is a peer that answers nothing (`frames=1` — the hello went out, then refused);
B1 is a corrupt K1 (`frames=0` — nothing went out at all). The two zero/non-zero frame counts are the
distinction the fix creates. Both refused with the same typed code, at two different points in the
handshake, which is correct: the K1 check precedes the hello.

## 4. MUTATION PROOF — run independently; my numbers match the parent's exactly

M-B1 — `sealPosture()` → `_ = fn // MUTATION M-B1; return false` (fn retained; the naive
`return false` does not compile, and a compile failure is not a falsification):

    M1_RC=1   --- FAIL × 7
      TestP3140_RequireSendsMarkerAndHello
      TestP3140_RequireFailsClosedWhenPeerIsPlaintext
      TestP3140_RequireSealsWhenPeerRequires
      TestP3140_TwoServersSealedUplinkRoundTrip
      TestP3140_RequireCorruptK1RefusesByName
      TestP3140_RequireNoMatchingPeerRefuses
      TestP3140_DialerSidePinAfterSealedDial
      --- PASS × 1: TestP3140_AllowPlaintextIsByteIdentical

    7 FAIL, A2 green — exactly the parent's count, and A2 staying green is the correct
    discrimination: reverting the SEALED gate must not disturb the allow-plaintext wire.

    The mutant's own log is the defect verbatim:
      p3140_uplink_dialer_test.go:617: connect returned nil with a corrupt K1 under
      --uplink-sec=require — the dial went out unsealed
      [l1] forward uplink: cannot resolve this server's K1 identity: … holds 5 bytes …
      [servers] peer up id=srv-p3140-a1c link=fwd-srv-p3140-a1c

M-B2 — `onSealed(...)` → `_ = onSealed // MUTATION M-B2`:

    M2_RC=1   --- FAIL × 1   --- PASS × 7
      TestP3140_DialerSidePinAfterSealedDial (5.30s)
      p3140_uplink_dialer_test.go:779: A's peer record for srv-p3140-b7 carries no identity_fp
      after a sealed dial (negotiated "7c6ab561…") — the pin callback was never invoked

    Exactly one FAIL — the parent's number. The cells are NOT entangled: the pin cell is the only
    cell that reads the callback, and it is the only one that dies without it. That specificity is
    what makes M-B2 evidence of the pin and not of a general "sealed dial" collapse.

Restore proven after each, and after both:
    grep -c MUTATION internal/server/forward_uplink.go = 0
    git status --porcelain = EMPTY
    R3b = RC=0, 8/8 PASS

## 5. J2 — four degraded states hunted for a remaining plaintext path. None found.

Beyond the eight permanent cells, I shipped three states the unit does not cover (throwaway probe,
deleted; wt-p3140 porcelain EMPTY at close):

| arm | state | measured |
|-----|-------|----------|
| a | 5-byte corrupt `server_identity.key` | `PEER_SEC_REQUIRED`, upgraded=true, frames=0, marker=2, up=false, peer admission "" |
| b | store dir `chmod 000` (unreadable AND unmintable) | `PEER_SEC_REQUIRED` (l1.go:141 text), `material.Identity=<nil> posture=true`, up=false |
| c | no `servers.json` at all (no peer record) | `PEER_SEC_REQUIRED` "the peer record names no target id", 0 frames, up=false |
| d | record names a different upstream | covered by permanent cell B1b: `PEER_SEC_REQUIRED`, 0 frames, up=false; plus resolver probe: with two records present, `forwardPeerIdentity()` answers the address-matching id only |

(b) is the strongest of the four for J2: it is the *other* way the material goes nil (permission
denied, not a short file), it produces the identical typed refusal from the identical handshake check,
and the probe prints the separation that is the whole fix — `material.Identity=<nil>` while
`posture=true`. Under e15c277 that pair meant plaintext. It now means refusal.

Fixture correction worth recording so the next gate does not misread it: my first (b) attempt pointed
at a CLOSED port and got `forward: dial upstream … connection refused`, untyped — the handshake never
ran, so that run said nothing about the posture. A degraded-material arm must dial a LIVE socket or it
measures the dialer, not the gate. Re-run against the recording wire, refusal is typed.

## 6. J3 — the pin is outbound-specific and IS consulted. Redial half: named gap.

Outbound-specific: the pin lands via `nf.SetOnSealed` on the FORWARDER (`forward_policy.go:626`), the
object that exists only for the outbound leg; the listener leg pins through `relay/l1.go:333`, a
different call site. Two authors, one durable record — confirmed by reading both and by B2's assertion
that A's record (not B's observed record) carries the fp.

Consulted on the next dial (measured, probe): after a sealed dial to `srv-p3145-b7`,

    sealed fp=97ae3a14379e9560…   next-dial ToPin="97ae3a14379e9560…"  ToID="srv-p3145-b7"

i.e. `l1ForwardMaterial()` — the function the NEXT dial calls — returns the pinned fingerprint and the
pinned peer's id. That is the TOFU question answered at the only place it can be answered.

And the pin BITES (probe): with a deliberately WRONG pin in the record
(`identity_fp=deadbeef…`), the outbound dial refuses

    code="PEER_KEY_CHANGED"  peer "srv-p3145-b9" presented identity e4aee0d6… but the pin says
    deadbeef… — operator re-pin required

typed, up=false. A pin that is written, consulted, and enforced on mismatch is not decoration.

**NAMED GAP (non-blocking, explicitly):** the redial half is verified by REBUILD, not by a live
drop-and-redial. I exercised `redialUplink`'s rebuild shape directly — clear `s.forwarder`, call
`s.uplinkForward()` (the same code a client arrival gets) — and the rebuilt forwarder's `l1Posture` is
non-nil and true, and its `l1ConfigNow().ToPin` equals the pinned fp. What is NOT tested by a shipped
cell is an actual socket loss followed by `redialUplink()` and a second sealed handshake end-to-end.
Per the brief this is a gap to name, not a reason to fail: the code path is shared with the first dial
(same `connect()`, same `uplinkForward()` build), so a redial-specific defect would have to live in
`redialUplink`'s pointer handling, which I read and which does clear before rebuilding.

## 7. Findings

**F1 — NON-BLOCKING. The pin callback re-resolves its target instead of pinning the id the handshake
verified.** `forward_policy.go:626-630`:

    nf.SetOnSealed(func(peerFP, _ string) {
        if peerID, _ := s.forwardPeerIdentity(); peerID != "" { s.pinPeerIdentity(peerID, peerFP) }
    })

`forwardPeerIdentity()` resolves by the CURRENT forward address. The material that drove the handshake
resolved it moments earlier, at `l1ForwardMaterial()`. `SetUplinkForwardTarget` does not take
`connectMu`, so an operator target change landing between those two reads pins fingerprint *P1* onto
record *P2*. `pinPeerIdentity` never overwrites, so the damage is a permanent, operator-re-pin-only
`PEER_KEY_CHANGED` against a peer that never presented anything — a spurious refusal, not an
admission and not data loss. The closure already receives the transcript; `l1cfg.ToID` — the id the
handshake actually verified against the listener — is in scope at the call site and would close it.
Status: code fact is E1 (read at the site, pre-existing closure made LIVE by this unit). Consequence
NOT driven live — the window is a concurrent operator action inside one dial. Named gap, carried, not
blocking: it cannot produce a plaintext link, which is what J2 asked.

**F2 — M3, cosmetic. `forward_uplink.go` is now un-gofmt'd** (struct field alignment after adding
`l1Posture`/`onSealed` into the aligned group: 3 lines). It was gofmt-clean at e15c277. Not a gate:
`internal/server` already has 86 unformatted files, and neither `.github/workflows/build.yml`
(`go vet ./...`, `go build ./...`) nor any Makefile target runs gofmt. Recorded, zero verification
budget spent beyond the one `gofmt -l`.

**F3 — observation carried from the coder, and I agree.** The corrupt-K1 refusal is typed and
terminal but has no operator-visible counter (the peer path's `noteL1PinnedPlaintextAdmission` twin).
Separate observability unit. Not this unit's subject, not blocking.

## 8. Shape (G-SHAPE-FINDING)

SHAPE reuse internal/relay/l1.go:RunL1DialerHandshake — the fix does not author a gate, it re-points an
existing one: `sealPosture()` now consumes `l1Posture`, and `forward_policy.go:622` supplies
`s.uplinkSecRequires` (l1_sec.go:135), the same accessor the LISTENER arm already consults at
`l1_sec.go:177`. One posture concept, two call sites, no third spelling. The refusal itself is
authored where it already lived (relay/l1.go:141-144) and is now REACHABLE.

SHAPE parallel internal/server/forward_uplink.go:sealPosture (:271) vs internal/server/l1_sec.go:uplinkSecRequires (:135) — a second reader of the posture, but the same underlying atomic (`s.uplinkSec`), reached through a closure so it is evaluated at dial time rather than at construction. This is a wiring seam, not a second source of truth; the two cannot disagree without the atomic disagreeing. The predecessor's parallel (`l1ForwardMaterial` vs `l1ConfigFor`) is unchanged by this unit and was already booked.

Diff scope, verified: 4 files, +333/−22 — 3 production (+90/−22) and the test file (+243/−0).
`internal/server/l1_sec.go` 0 lines. No relay file touched.

## 9. Nemesis gate — three hostile attacks, none standing

1. **"The refusal is an error string wearing a wire costume."** Attacked by making the frame count
   meaningful: I replaced the recording wire with one that LATCHES `upgraded`. Result `upgraded=true,
   frames=0, marker="2"` — the socket existed and stayed silent, so `frames=0` is silence, not absence.
   Attack fails; the claim is a wire fact.
2. **"Seven FAILs under one mutant means the cells are one assertion copied seven times."** Attacked
   with M-B2, the surgical mutant: exactly ONE cell dies. If the cells were an echo, removing the pin
   call would red several. It reds one, and it is the one whose subject is the pin. Attack fails.
3. **"`require` still leaks plaintext somewhere the cells do not look."** Attacked with four degraded
   states, two of them outside the shipped suite (unmintable store, no peer record at all). Every arm
   produced the typed refusal and zero frames. Attack fails — for the arms I could build. F1 is the
   residual, and it is a spurious-refusal seam, not a plaintext one.
4. **"A2 could be green because the default path is dead, not because it is identical."** Attacked by
   reading A2's assertion rather than its colour: it fails on a non-empty `X-PROBE-Sec`, on a non-empty
   query, on a first frame that is not `relay_register`, and on byte drift — i.e. it bites the wire,
   and it stays green under M-B1 while seven sealed-path cells die. Attack fails.

Triple-loop drift check. REQUEST-drift: the ask was "close B1 and B2 as measured". Both were re-measured
with the predecessor's own fixtures and both now read the opposite of e15c277. No drift. IMPLEMENTATION-
drift: the fix is minimal and at the named sites — `sealPosture` re-pointed (not duplicated), one
setter added, one callback invoked, one log sentence corrected. The claim "3 production files, +90/−22"
re-derives from `git diff --numstat` exactly (9/0, 74/21, 7/1). VERIFICATION-drift: the coder's artefact
reports 8/8 and both mutants; my independent runs match on every load-bearing number, and differ only in
generated fingerprints and ports, which is what should differ. No claim in the coder's artefact was found
false. (Contrast with the predecessor's own close: that one claimed porcelain EMPTY while holding a
deletion in `internal/relay/l1.go`. That failure is not repeated here — my close state is proven below.)

## 10. Prior-finding closure

| finding at e15c277 | status at 69096fa | evidence |
|---|---|---|
| B1: `require` + unloadable K1 → plaintext, admitted, `err=nil` | **CLOSED** | typed `PEER_SEC_REQUIRED` from relay/l1.go:141, `upgraded=true frames=0 marker=2`, `up=false`, peer admission `""`; M-B1 restores the defect and reds 7 cells |
| B2: `onSealed` registered, never invoked; `ToPin` empty forever | **CLOSED** | B2 cell: record fp == sealed fp, `peerIdentityPin ok=true`, on disk; next-dial `ToPin` == pinned fp; wrong pin → `PEER_KEY_CHANGED`; M-B2 reds exactly that cell |

## 11. Tree state at close (proven, not asserted)

    git status --porcelain           -> EMPTY
    grep -c MUTATION forward_uplink.go -> 0
    ls internal/server/p3145*        -> (no probe files)
    git rev-parse HEAD               -> 69096fa18ad8f34b3005ca41e01ed0561e565066
    git rev-list --left-right --count origin/p31-140/uplink-dialer-half...HEAD -> 0  0

Both mutation reverts were `git checkout --`, and R3b re-ran green afterwards, so the shipped blob is
what I gated — not a tree carrying my edits.

## 12. Verdict

PASS. B1 and B2 are both closed by measurement, not by re-wording: the corrupt-K1 dial refuses on a
live upgraded socket with zero frames and no peer admission, and the outbound pin lands, is consulted on
the next dial, and refuses on mismatch. The default is untouched on the wire (A2, 214 bytes, no marker,
no query) and no default is flipped. The listener is byte-untouched. Two non-blocking items carried:
F1 (pin callback re-resolves its target — spurious refusal, not a leak) and the untested live
drop-and-redial leg; F2 cosmetic. `reviewed_by: reviewer`, head `69096fa`.
