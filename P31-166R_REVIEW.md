# P31-166R — review: did the greens hold, and are they on the line that ships?

```
unit: P31-166R review
owner: reviewer
sha: 57486a37
suite: R1 FIX-FIRST (4/5 causes at the cause; G4 pre-state unproven) | R2 FAIL | R3 FAIL | R4 FAIL | R5 PASS | R6 FAIL
reviewed_by: reviewer
verdict: FIX-FIRST
verdict_sha_of_head: 57486a37d6028fe56243923e6defeaa97d3576de
open: green is not reproducible — 966/1/3 in the package and EXIT=1 in ./... at head, three undeclared cells flake under load, P3180's pre-state red did not reappear at dac5cb1, and the before-row count is arithmetically impossible; no tag contains 57486a3.
```

Reviewed artefact: `/opt/data/tmp/probe123/P31/P31-166_RED_SUITE.md` (mtime 2026-12-14 21:34:10Z, 15950 B), commit `57486a3`.
Toolchain for every command below: `GOROOT=/opt/data/sdk/go1.23.12 GOTOOLCHAIN=local GOFLAGS=-mod=vendor PATH=/opt/data/sdk/go1.23.12/bin:$PATH`; `go version` → `go1.23.12 linux/amd64`.

RECIPIENT EXPERIENCE: I ran the package suite at head (353.9s), ran the whole repo at head (404.3s), and checked out the parent `dac5cb1` in a second worktree and re-ran the thirteen cells the artefact names. Two of the three runs disagree with the artefact's headline.

SHAPE parallel internal/server/agent_shim_test.go:openShimAgentFrame vs internal/server/relay_sec.go:openHandshakeFrame — the double re-implements the sole agent-ward write/open contract (text plaintext, binary under the fleet key) instead of calling the product path; it fails loud on a posture mismatch (`shim: sealed frame with no active E2E posture`), so it cannot silently mask a timeout, but it is a second copy of the contract. The rest of the unit reuses: `relay.Config.HostID` reuses `relay.go:449`'s existing hostname default, `p3114QuietStoreDir` reuses the existing `p3114Quiesce` defer.

## R1 — the four causes — FIX-FIRST (4 of 5 at the cause; 1 unproven; the count is five, not four)

The commit headline says "the red set is four causes"; the body enumerates **five** independent groups. That is not a cosmetic slip: the census is the artefact's whole measurement claim.

| # | Cause as stated | Fix addresses | Finding |
|---|---|---|---|
| G1 | agent-transport doubles (8 cells) | the cause — harness modelled the wrong transport | **PASS** |
| G2 | two relays on one host (P2107) | the cause — the cell measured the one-uplink guard | **PASS** |
| G3 | nested relay never answered (P2108 pair) | the cause — product code, real defect | **PASS** |
| G4 | registration dropped in the handshake window (P3180) | the cause in code, but the red pre-state did not reproduce | **FIX-FIRST** |
| G5 | environment, not code (P1101) | the cause — harness, guard untouched | **PASS** |

**G1 (PASS).** The server has one agent-ward writer: `internal/server/l3_terminus.go:476` `sendAgentFrame` seals and, for a Text frame, calls `conn.WriteJSON(env)`; the Binary path goes to `writeAgentFrameLocked` → `conn.WriteMessage` (`internal/server/server_ws.go:27-32`). The double was `func (f *fakeAgent) WriteMessage(mt int, data []byte) error { ... }` — under an active E2E posture (`internal/server/credentials_test.go:138` `srv.SetE2E("test-token", true)`) every frame is binary, so the command was written into a no-op and the cell died at the 60s deadline, exactly as quoted (`credentials_test.go:214: exec status = 504 ... DEADLINE_EXCEEDED`). The assertions were right and the transport model was wrong: `openShimAgentFrame` (`agent_shim_test.go:31`) opens binary under `srv.e2eMgr` and unmarshals the envelope, and the three doubles dispatch through it. Deleted lines in the whole commit are only no-op stubs and two `relay.New` calls — **no assertion was loosened or skipped** (`git show 43cd39c -- '*_test.go' | grep '^-'`). The citing commit exists: `c28567e` (P23-13) records this exact set as red at pristine base `712c319`. Cause, not symptom.

**G2 (PASS).** Pre-fix `internal/relay/relay.go:449` `hostID, _ = os.Hostname()`; `4113d43` (P30-17) admits one uplink per declared host id, so the second relay on one box was refused `FORWARD_DUPLICATE_HOST_UPLINK` and the cell was grading the guard. The fix names `host-a`/`host-b` through the existing explicit field (`relay.go:125` "Empty means os.Hostname() — the honest default"). The guard's own coverage survives: `TestP3017_SecondUplinkFromOneHostIsRefused` and `TestP3017_DistinctHostsBothStay` are still in the package. Cause, not symptom.

**G3 (PASS, real product fix).** Pre-fix `handleNestedRelay` counted the link up and wrote nothing, while the dialer waits one control frame: `relay.go:616` `readRegistrationAnswer` sets a 5s read deadline, requires `chanID == 0` and a control frame, and returns `no answer to registration: %w` on silence. The fix answers `peer_hello` with the identity it holds (`relay.go:1022`) and the reader records it (`relay.go:636-641` `r.recordPeerHello(ctrl.Peer)`), so the uplink's status learns its peer rather than losing the hello in a second read loop. The two cells that depend on it were red at the parent in my own run (below). Cause, not symptom — and this is the one place the unit changes what the shipped binary does.

**G4 (FIX-FIRST).** The code change is coherent with the stated cause: `secPhaseSealedPendingRegistration` (`relay_sec.go:125`) is now published inside the record callback (`relay_sec.go:524`) instead of only after the exchange returns (`relay_sec.go:645`), and `dispatchRelayedHandshake` declines to open a frame under the fleet key while in that phase (`relay_sec.go:443-447`). The stated proof is "P3180 passes at bc74a51 and was red at dac5cb1: the window" — and between those two commits there is **nothing but a version bump** (`git diff --stat bc74a51 dac5cb1` → `Makefile | 2 +-`, `internal/version/version.go | 2 +-`). A cell that changes colour on a no-op commit is a timing cell; the attribution is a single observation. My run at `dac5cb1` passes `TestP3180_ShapeDoorDropsRecord` (R3 below), so the pre-state red does not exist on this host. A product change on the shipped line, justified by a cell that flips by itself, is not proven — and by the brief's own rule ("a fix whose pre-state cannot be shown red is not a fix") this cause is not closed.

**G5 (PASS).** `TestBuildMatrixMissingTargetFailsLoud` was red because the manager's default binary is one deployment's path: the pre-state error is `p1101_matrix_test.go:186: error does not say the artifact is missing: target linux/amd64: go toolchain not found at /opt/data/go/bin/go1.23.12 ...`. The fix writes a real file in `t.TempDir()` and calls `bm.SetGoBinPath(goBin)`; the assertion line is untouched, no product file changed, and the missing-artifact guard is still the thing exercised. Cause (host decides the verdict), not symptom.

## R2 — the counts — FAIL

Head `57486a37d6028fe56243923e6defeaa97d3576de`, `-count=1`:

| command | measured | artefact claims |
|---|---|---|
| `go test ./internal/server/ -count=1` | **966 pass / 1 fail / 3 skip**, package FAIL, 353.9s | 967 / 0 / 3 |
| `go test ./... -count=1` | **EXIT=1**; 1434 pass / 2 fail / 12 skip; failing package `internal/server` (404.3s); 11 packages ok | "no failing package" |
| `go vet ./...` | **exit 0** | exit 0 |

The red cells on my runs, neither of them in the artefact's thirteen:
- package run: `TestP3123_EnforceRefusesClaimedAgentItDoesNotOwn` — `p3123_route_verify_test.go:191: the refused channel is still in the session channel map: {AgentID:relay/p3123-enforce/impostor-agent ... Mismatch:AGENT_ROUTE_ID_MISMATCH}`
- whole repo: `TestP2313_OneHopRelayedAgentAlive`, `TestP2202_PeerUpDownRetainedAndBackUp`

`go vet` is the only cell of R2 that holds. "0 fail" is a one-sample property of an idle host, not a state of main.

## R3 — the red is reproducible — FAIL (12 of 13; the 13th is the one that matters most)

Worktree `/opt/data/tmp/probe123/wt/p31-166-pre`, detached at the parent `dac5cb1a39ee9d22fc5f9c11a9a119d859a0a5f5`; `go test ./internal/server/ -count=1 -run '^(the thirteen named)$'`:

```
12 fail / 1 pass   (NAMED_EXIT=1)
FAIL TestBuildMatrixMissingTargetFailsLoud      p1101_matrix_test.go:186 toolchain not found at /opt/data/go/bin/go1.23.12
FAIL TestCredentialExec_Negatives               credentials_test.go:295 expired handle = 504 DEADLINE_EXCEEDED
FAIL TestCredentialExec_RedactsAllSinks         credentials_test.go:214 exec status = 504 DEADLINE_EXCEEDED
FAIL TestP1904_CredentialsGetBodiesNeverCarryToken
FAIL TestP1904_RotateAgentEndToEnd
FAIL TestP19R26_PostRestartIdempotentRerotate   p19r26_rotated_tokens_test.go:150 stale rotated token not loaded across restart
FAIL TestP19R26_RestartKeepsRotatedToken
FAIL TestP19R26_RotationsPersistIncrementally   p19r26_rotated_tokens_test.go:104 first rotated token not persisted at rotation time
FAIL TestP2107_RotationReformsOneNodeOnly       p2107_relayidentity_test.go:331 timed out after 10s waiting for both relays registered
FAIL TestP2108_DeadHopStaysNamed                p2108_chain_test.go:356 timed out after 5s waiting for relay relay-B listening
FAIL TestP2108_TwoHopChain                      p2108_chain_test.go:197 timed out after 5s waiting for relay relay-B listening
FAIL TestP818ExecRefusesMismatchedJobClaim      p818_remediation_test.go:299 exec with claim job-K -> HTTP 504
PASS TestP3180_ShapeDoorDropsRecord
```

So: the ninety-two percent of the red set that the artefact names is red at the parent, in my hands, with its own quoting reproduced (`credentials_test.go:214`, `:295`, `p818_remediation_test.go:299`). The one cell it hinges its product fix on — `TestP3180_ShapeDoorDropsRecord` — is **green at the parent** on this host. Its red is a single author observation that did not repeat, which is the same fact as G4's caveat: the window is real in the code, but the measurement cannot distinguish it from scheduling noise. A fix whose pre-state cannot be shown red is not a fix; G4 is unproven.

## R4 — hermeticity — FAIL

The artefact says one cause was a teardown race and fixes it in test-only code (`57486a3`, `p3114QuietStoreDir(dir, 100ms, 3s)` before `TempDir` cleanup, `p3114a_observability_test.go:125,402`). That specific cell passed in my whole-repo run — one sample, not a proof.

The package as a whole is **not deterministic under load**, measured directly:
- `go test ./internal/server/ -count=1` at head → `TestP3123_...` red (1 of 1 run).
- `go test ./... -count=1` at head → `TestP2313_OneHopRelayedAgentAlive` and `TestP2202_PeerUpDownRetainedAndBackUp` red (1 of 1 run).
- The same three cells, isolated, `-count=5`: **5/5 pass at head** and **5/5 pass at `dac5cb1`** (`ok 4.252s` / `ok 4.163s`).

I used `-count=5` on the suspect cells rather than `-race` on the whole package: the question was determinism under the load that produced the reds, and repeating the exact three cells crosses the boundary (green alone, red in company) in one command. Their green 5/5 on both sides of the fix says these three are load-sensitive, not regressions, and equally says the artefact's census is incomplete: a suite that turns three different cells red on two independent whole-package runs cannot be reported as "0 fail / every other package green" from one idle run.

## R5 — the line that ships — PASS

```
git merge-base --is-ancestor 57486a37d6028fe56243923e6defeaa97d3576de main        -> exit 0
git rev-parse main                                                                 -> 57486a37d6028fe56243923e6defeaa97d3576de
git merge-base --is-ancestor 57486a37d6028fe56243923e6defeaa97d3576de v1.20.13   -> exit 1
git rev-parse 'v1.20.13^{}'                                                        -> dac5cb1a39ee9d22fc5f9c11a9a119d859a0a5f5
git tag --contains 57486a37                                                        -> (empty; 0 tags)
git show dac5cb1:internal/version/version.go                                       -> var Semver = "1.20.13"
```

Plainly: **the greening is on main only. It is not in the v1.20.13 release, and no tag contains it.** `v1.20.13` dereferences to `dac5cb1`, which is the parent of the fix — the release image and the release binaries shipped from a tree where all twelve of these cells were red. CI does build a production image on every push to main (`docker.yml`: branches `[main, r119-build]`, immutable sha tag, `latest` never pushed), so a `sha-57486a3…` image may exist — but that is an unreleased main build, not a release, and no consumer pulling a version tag gets these fixes. Main still declares `1.20.13`, so main claims a version number that already shipped without it. Nobody should read "green" as "shipped".

## R6 — honesty — FAIL

The open line reads: "none — the package is green (967 pass / 0 fail / 3 skip) and every other package in ./... is green; the only caveat is the P31-163 count of 16 ...".

- "the package is green" — refuted by measurement: 966/1/3, `TestP3123` red. "every other package green" — refuted: `./...` exits 1 with `internal/server` failing on two more cells. The open line is not a caveat-sized miss; it is the opposite of what the same command returns on a second host.
- The before-row is arithmetically impossible: `dac5cb1` is written as 970 cells / **967** pass / **13** fail / 3 skip — 983 ≠ 970. The author's own `p31-166-baseline.json` says **954** pass / 13 fail / 3 skip (= 970). The 967 is the after-fix pass count copied into the before row. A measurement artefact whose baseline row contains the treatment value is not a measurement.
- "the red set is four causes" against five enumerated groups (R1), and "nothing observed here was left unfixed" — three cells red on my runs were never in the set.
- The 16-vs-12-vs-13 caveat: **12 and 13 are confirmed** in the author's logs (`p31-166-c1-bc74a51.json` 955/12/3; `p31-166-baseline.json` 954/13/3, difference exactly `TestP3180`), and my parent run reproduced 12 with `TestP3180` green. The **16 is not verifiable**: `P31-163_RELEASE_CUT.md:9` asserts "16 internal/server failures reproduce locally" with no test list, no log and no command, so no reader can check which three were dropped. That is E4 carried in an artefact whose job was to measure. The caveat is honestly worded — it does not hide the shortfall — but it points at a number nobody can test.

## Blocking findings, numbered

1. **Head is not green.** `go test ./internal/server/ -count=1` → 966/1/3 (fail `TestP3123_EnforceRefusesClaimedAgentItDoesNotOwn`); `go test ./... -count=1` → exit 1, `internal/server` red on `TestP2313_OneHopRelayedAgentAlive` and `TestP2202_PeerUpDownRetainedAndBackUp`. Restate the counts from the artefact's own runs, or make the suite deterministic — a single-sample "0 fail" is not a state of main.
2. **G4 ships a product change on an unreproducible pre-state.** `TestP3180_ShapeDoorDropsRecord` passes at the parent `dac5cb1` in my run, and the two commits it straddles differ only in `Makefile` and `version.go`. Either show the window deterministically (a test that forces the interleaving, not a lucky ordering) or mark the change unproven. `relay_sec.go:524/645` is product code on the line that ships.
3. **The baseline row is falsified.** 967 + 13 + 3 = 983 ≠ 970; the author's own JSON says 954. Correct the row and the derived "12 → 0" delta.
4. **The census is short.** Three cells outside the thirteen turned red under load at head; the artefact's "nothing observed here was left unfixed" and "every other package green" cannot stand next to that. Name the load-sensitive set and either fix or quarantine them.
5. **"Four causes" is five**, and the open line must say "green on an idle host only; not in any tagged release" rather than "none".

## What stands

G1, G2, G5 are correct diagnoses with cited commits and no assertion relaxed. G3 is a real product defect (a dialer waiting one frame that was never written) fixed at the cause. R5 is unambiguous: main has it, no tag does. The unit moved the package from 12 red to 1-in-5-runs red on this host — real progress, and not yet a green line.

Evidence classes: every number above is E1/E2 (commands I ran in this session, logs under `/opt/data/tmp/probe123/P31/logs/r166*`); the artefact's own log files are E3; the "16" is E4.
