# P31-125R — second-party review of "ask the deny question with the name the sealed frame yields"

VERDICT FIX-FIRST /opt/data/tmp/probe123/P31/P31-125R_REVIEW.md 9a01deb4512a7617d29d98554893af06871386ff suite: focused 10/10 PASS at 9a01deb (P3125 A-E, P3180_NamelessDoor, P3123A x3, P3132, all green); parent full run 796/11/3 with 11 FAIL set-equal to baseline (verified)

| field | value |
|---|---|
| unit | P31-125R (review of P31-125) |
| reviewed_by | reviewer, who authored none of the reviewed commits |
| verdict | **FIX-FIRST** — 1 blocking finding, 1 test-claim defect, 3 carried |
| verdict_sha_of_head | `9a01deb4512a7617d29d98554893af06871386ff` |
| subject | `relay_ws.go` +127/−40, `p3125_sealed_admission_deny_test.go` +257, `p3180_fourth_door_test.go` +20/−14 |
| repo | `/opt/data/tmp/probe123/wt-p3001` branch `p30-01/topology-identity`, 0/0 vs origin |
| probes | `/opt/data/tmp/p3125r/` — `*.log` + `p3125r_probe*_test.go.txt` (sources preserved); rerun reproduced in `P31/p3125r_repro_check.log`; scratch trees removed after measurement |

SHAPE reuse `internal/server/relay_l3_endpoint.go:openRelayedEndpointFrame` — the unit adds no second open; the endpoint arm at `relay_ws.go:951` reads the hoisted result. No parallel helper added. The one structural break is not a reuse question: a teardown block was moved out of its guard (F1).

**RECIPIENT EXPERIENCE: ran the shipped endpoint admission over real sockets — p3180Rig + p3172Negotiate + p3172Register, a sealed handshake then a clean-name registration on a deny-listed server, at 9a01deb. Observed: `admitted=true recordAfterAdmission=false`, and the peer's next L3 frame answered `undecryptable frame at the endpoint — dropped (decrypt: cipher: message authentication failed)`. Re-verified from the preserved probe sources after the scratch trees were removed (`P31/p3125r_repro_check.log`).**

---

## R1 (BLOCKING as briefed) — ONE FRAME, ONE OPEN — **PASS on double-open; the branch is worse than the brief's target**

The endpoint arm's second call is **GONE, not shadowed**. In the admission region `relay_ws.go:795-1072` there is exactly **one** `openRelayedEndpointFrame` call, at `:865`; the endpoint arm reads the hoisted triple at `:951`:

```
951|				f, verdict, derr := opened, openedVerdict, openedErr
```

No branch discards `opened` and re-opens; the deny arm `continue`s at `:917` and the blind arm at `:929`, so neither falls through to `:951`. The only other production call site is the post-admission loop at `:1134` (a different frame, a different iteration).

Falsified by mutation, not by reading (two mutant trees, second open re-inserted above `:951`): with the double open in place `TestP3125_*` A/B/C/D/E all still PASS and cell **B** still reports `registered=true`. **Cell C is not the structural witness the brief claims** — C refuses at the deny arm before reaching `:951`, so no mutation of `:951` can red it. The cell that reds on a double open is `TestP3180_NamelessDoorDropsRecord` (`m2_doubleopen.log`):

```
[server] relay p3180-r1 channel 312: L3 seq fault at this ENDPOINT — channel torn down
  (l3 link fault: agent "relay/p3180-r1/p3180-proven-x" channel 0 dir 1 origin 3
   expected-next 2 observed 1: session: seq already consumed on this channel: channel 0 dir 1 saw seq 1, already consumed 1)
--- FAIL: TestP3180_NamelessDoorDropsRecord
```

So the "ONE FRAME, ONE OPEN" property IS held by the shipped code, but the cell credited with witnessing it (C, per `p3125_sealed_admission_deny_test.go:29-33`) does not. That is a claim defect in the test's own header, not a code defect.

## F1 (BLOCKING, found) — THE DROP BLOCK WAS MOVED OUT OF ITS GUARD

`relay_ws.go:902-906` sits **inside `if s.revocationsInForce()` (`:868`) and unconditionally above the name branch (`:907`)**. At base the same block lived inside the refusal arm (`984c0ec`, drop at the blind refusal's own body, verified: `git show 984c0ec:internal/server/relay_ws.go`, the `dropL3SessionOwnedBy` at line 27 of that hunk, inside `if s.revocationsInForce()` AND before the `refuseRelayChannel`).

Consequence: on a server with **any** deny entry, a frame that yields a **CLEAN** name — the canary's own innocent peer — has its L3 record deleted and is then **admitted**. Measured (`/opt/data/tmp/p3125r/shipped_probes.log`, probe `TestP3125R_RecordSurvivesCleanAdmissionWithDenyList`, real sockets, deny list holds `p3180-nobody`):

```
PROBE stage=after-exchange   recordInstalled=true  id="relay/p3180-r1/p3180-proven-x"
PROBE stage=after-admission  admitted=true         recordInstalled=false
PROBE stage=after-seq2       recordInstalled=false
REGRESSION: a CLEAN sealed peer was ADMITTED and its L3 record was DROPPED
```

Base control, same probe at 984c0ec (`base_probes.log`): `admitted=false` — the peer was refused, so the record never mattered. No-deny control at 9a01deb: `admitted=true recordInstalled=true` — the drop only fires when a deny list exists, which is exactly why every shipped cell missed it.

Recipient-visible, two faces:

1. **The channel admits and cannot read** (`shipped_probes.log`, probe 2): `admitted=true recordAfterAdmission=false`; the peer's next L3 frame is answered `[server] relay p3180-r1 channel 312: undecryptable frame at the endpoint — dropped (decrypt: cipher: message authentication failed)`. A sealed peer admitted on the canary path has every subsequent payload dropped silently.
2. **Under `--payload-seal=require` the honest peer is refused with a false reason** (probe 3): `refusalCode="PEER_ADMITTED_DENIED"`, reason *"did not negotiate payload_seal v1"* — for a peer that DID negotiate, whose record this block deleted one statement earlier. That is the canary's own defect shape re-created on a stricter posture.

The fix is one move: the drop belongs inside the two refusal arms, not above them. Measured in a scratch tree with that move applied — drop into the deny arm (before `revokeRefusal`) and into the blind arm (before `blindAdmissionRefusal`):

```
--- PASS: TestP3125_* (A-E all)
--- PASS: TestP3180_NamelessDoorDropsRecord / _ShapeDoorDropsRecord / _OwnershipTokenStopsOverDrop / _CarryTier1ComposedIDIsNotEmpty
--- PASS: TestP3123A_* (5 cells)
PROBE require-posture: admitted=true recordInstalled=true refusalCode=""
```

The moved block preserves the P31-80 drop's purpose (a refusal must not orphan the record: the blind arm still drops, and `p3180`'s `recordGone=true` still holds), and `:691-694`'s own warning — *"the block is a refusal's teardown, not a per-frame housekeeping step, and an unconditional copy above the condition would drop a live channel's record"* — names this exact defect in a neighbouring door.

## R2 — THE COMPOSED ID — **PASS**

Asked with `vc.composedID()` when an exchange ran, else `relayedL3ID(session.relayID, name)`; never `""` with a non-empty name. `relay_ws.go:876-885`:

```
876|				composed := vc.composedID()
877|				if name != "" && composed == "" {
884|					composed = relayedL3ID(session.relayID, name)
913|					if s.denyDecision(composed, name) {
```

Reachability of an empty composed id at `:913`: impossible. `:913` is guarded by `name != ""` (`:907`); when `name != ""` and `composed == ""`, `:877` rewrites it to `relayedL3ID(relayID, name)`, which always begins `relay/` (`revoke_enforcement.go:28`) and therefore is never `""` (an empty `relayID` yields `relay//<name>`, still non-empty). The only way `denyDecision` sees `""` is the `bare == ""` case, and that branch is not reached from here. `TestP3132_ComposedIdIsServerBuilt` PASS in my run.

## R3 — MINT-FROM-PAYLOAD — **PASS**

The name read from the opened frame (`relayedFrameAgentName(opened)`, `:874`) enters exactly one expression: the boolean `s.denyDecision(composed, name)` (`:913`). Swept `:902-931` for `info.Name`, `registry`, `Register`, `identities`, `setRelayRoute`, `l3Session` — **zero hits**. Admission identity is built at `:1329-1336` from the frame's `info.Name` as it always was, but the L3 record key and the channel identity remain `vc.composedID()` (`:1342`), and the binding arm `:1295` still refuses a registration whose declared name differs from the proven one. The parent adjudication's line — *the answer may depend on the payload; the identity may not* — holds. `TestP3123A_SecondAdmissionSiteCannotMintFromPayload` PASS.

## R4 — THE INVERTED SHIPPED CELL — **PASS on the tightening, and the tightening does bite**

Only the bystander expectation moved (`p3180_fourth_door_test.go:+20/−14`): the nameless-door subject (`code == RefusalAgentRevoked`, record dropped, no lockout) is unchanged; `if admitted { t.Errorf("CURE-BY-ADMITTING"…) }` became `if !admitted { t.Errorf("OVER-BLOCK"…) }`.

The tightened assertion cannot pass on the deny arm: `strings.Contains(reason, "un-nameable arrival")` (`:314`) matches only `blindAdmissionRefusal`'s text (`relay_blind.go:247`); the deny arm's text is `agent %s is on the deny list (relayed id %s, matched bare name %s)` (`revoke_enforcement.go:393`), which contains no such substring. Re-run at 9a01deb: `code="FORWARD_AGENT_REVOKED"`, `reason="…carries a payload this hop cannot read (sealed) and a deny list is in force: an un-nameable arrival cannot be cleared…"`, `recordGone=true` — the blind arm, as asserted.

## R5 — THE CARRY PATH — **PASS**

Ordering is right in code: the disposition is read at `:856` (`carry := s.relayedChannelCarries(...)`) **before** the open at `:864-866`, and the open is guarded `if !carry`. A carried channel therefore reaches no `openRelayedEndpointFrame` at all — `openedVerdict` stays `relayedOpenNoKey` and the arm taken is the blind refusal at `:926`.

`TestP3123A_SealedChannelRefusedWhileDenyListInForce` and `TestP3123A_BlindHopForwardsOpaqueBytes` both PASS in the parent's 487.9s run (`p3125_after_server_full.log`) and again in my focused run. Their log line is the blind text: `relayed channel relay/blind-deny/ch11 REFUSED: FORWARD_AGENT_REVOKED (sealed, no readable name, and a deny list is in force — an un-nameable arrival cannot be cleared)`.

## Carried (not blocking this unit)

- **C1 — the `relayedOpenFault` arm is unmeasurable on a deny-listed server at either commit, and I could not settle it.** Probe 4 (`p3125r_probe4_test.go.txt`, preserved) sent an authentic seq-1 replay to provoke `L3FailLink`. At 9a01deb the result is `refusalCode="" recordInstalled=false` — but for F1's reason, not the fault arm's: the record was already deleted by the hoisted drop, so the replay falls to the fleet open and dies as `undecryptable frame at the endpoint — dropped`. At 984c0ec the same input gives `refusalCode="FORWARD_AGENT_REVOKED"` (the blind refusal) because the peer never got past admission. **Neither reading reaches `relayedOpenFault`, so my earlier phrasing of this item was a claim I had not measured and is withdrawn.** What is established: on a deny-listed server the fault arm cannot be reached by this input at either commit, and the ordering at `:868` (deny question) precedes `:953` (`switch verdict`) by construction.
- **C2 — no cell covers the deny-list-plus-clean-name admission's record lifetime.** That is the hole F1 lived in. Whatever fixes F1 needs a cell that asserts `l3Session(composed) != nil` after a clean-name admission on a deny-listed server; my probe is that cell.
- **C3 — `gofmt` is dirty at both ends** (`relay_ws.go`, `p3180_fourth_door_test.go` are unformatted at 9a01deb *and* at 984c0ec), so it is inherited, not added — but the unit's own new block is inside the unformatted region.

## Verification I ran

- `go build ./...` rc=0, `go vet ./internal/server/` rc=0 at 9a01deb (`gofmt` available only at `/opt/data/sdk/go1.23.12/bin`).
- Focused: 10/10 PASS — `TestP3125_` A-E, `TestP3180_NamelessDoorDropsRecord`, `TestP3123A_` x3, `TestP3132_ComposedIdIsServerBuilt` (`p3125r_r1_focus.log`, 3.0s, 10 RUN lines / 10 PASS lines).
- Parent full run not re-run; parent counts verified from `p3125_after_server_full.log` (39210 lines, sha `caa6156e…`): 796 PASS / 11 FAIL / 3 SKIP, and the 11 FAIL names are set-equal to `p31122t_after_server_full.log` (sha `9c1430d3…`) — `comm` both directions empty.
- Mutants: double-open re-inserted (reds `P3180_NamelessDoor`, not `P3125_C`); fix shape validated on the focused set in a scratch tree.
- Full `internal/server` on the fix shape (`p3125r/patched_full.log`, 433.5s): 12 FAIL — the parent's 11 by name, plus **one TempDir-cleanup flake** — `TestP3112_AllowPlaintextIsByteIdentical`, `testing.go:1232: TempDir RemoveAll cleanup: unlinkat …: directory not empty`. It PASSes in isolation on the same tree (0.10s) and PASSed in the parent's run, so it is a cleanup flake and not the fix: **0 attributable new reds**.
- **Product tree untouched**: `wt-p3001` restored to `9a01deb` on branch `p30-01/topology-identity`, `git status --porcelain` empty, 0/0 vs origin. (One copy step detached the shared worktree's HEAD; restored and verified clean before this artefact was written.)

## Fix list

1. `relay_ws.go:902-906` — move the `dropL3SessionOwnedBy`/`dropSealedSession` pair **into** the deny arm (before `:914`) and **into** the blind arm (before `:926`); delete the unconditional copy above `:907`. Validated in `wt`: P3125 A-E, P3180 x4, P3123A x5 all green, and the clean-name record survives (`recordInstalled=true`).
2. Add a cell asserting `srv.l3Session(composed) != nil` after a clean-name admission on a deny-listed server (probe `TestP3125R_RecordSurvivesCleanAdmissionWithDenyList` is the shape; it reds at 9a01deb and greens with fix 1).
3. Correct the test header at `p3125_sealed_admission_deny_test.go:29-33`: C is not the ONE-FRAME-ONE-OPEN witness (it refuses before the endpoint arm); the witness is `TestP3180_NamelessDoorDropsRecord`, which reds on a double open.
