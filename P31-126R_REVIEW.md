# P31-126R — second-party review of "put the L3 drop block inside the refusal arms"

**Commit:** da00858003a816d41132fb2b3766567ad55ef568
head: da00858003a816d41132fb2b3766567ad55ef568
reviewed_by: reviewer, who authored none of the reviewed commits
verdict: FIX-FIRST
verdict_sha_of_head: da00858003a816d41132fb2b3766567ad55ef568
parent_regate: HEAD == origin/p30-01/topology-identity at da00858, porcelain EMPTY, 0/0 vs origin. Code and cells measured clean; the two blocking items are claims in the delivered artefact and in the new test header, not defects in the fix.

VERDICT FIX-FIRST /opt/data/tmp/probe123/P31/P31-126R_REVIEW.md da00858003a816d41132fb2b3766567ad55ef568 suite: full internal/server UNCONTENDED at da00858 — 942 RUN / 798 PASS / 12 FAIL / 3 SKIP, 430.4s, exit 1, `terminated=0`, 12 FAIL set IDENTICAL to the corrected 12-name baseline of `BASELINE_CURRENT_487ca5e.md` (NEW [] MISSING []); focused TestP3126_(3)+TestP3180_(4) 7/7 PASS; 5 mutant trees, each witness red on removal

SHAPE reuse `internal/server/relay_ws.go:dropL3SessionOwnedBy` — the production change adds no helper: the P31-80 drop idiom (token-guarded `dropL3SessionOwnedBy` → `dropSealedSession`) is copied into two refusing arms, +10/−5 code lines, the remaining +39/−6 being comment. SHAPE parallel `internal/server/p3126_drop_guard_test.go:p3126Drain` ↔ `internal/server/p3176_name_bind_test.go:p3176Drain`, and `p3126_drop_guard_test.go:p3126RefusalCodes` ↔ `p3176_name_bind_test.go:p3176RefusalCodes` (the new one re-inlines `p3164RefusalCode`, `p3164_relayed_handshake_transport_test.go:147`); `p3126ChannelFrames` is the only locally new helper.

**RECIPIENT EXPERIENCE: ran the shipped cells over real sockets — `p2312StartWSServer` + a real relay websocket + `p3172Negotiate`'s sealed exchange then `p3172Register`, on a server holding a deny entry. At da00858: `registered=true recordInstalledAfterAdmission=true refusalCodes=[] framesOnChan=1 undecryptableLogged=false`. At 9a01deb with the same cell file: `registered=true recordInstalledAfterAdmission=false framesOnChan=0 undecryptableLogged=true` and `REFUSAL_CODES=[PEER_ADMITTED_DENIED]` under require — the record was deleted and the peer admitted anyway. Logs: `p3126r_focused_head.log`, `p3126r_red_at_base.log`.**

---

## Q0 (BLOCKING) — THE SUITE CLAIM: answered, and the artefact's own paragraph is the false one

Measured myself, at `da00858`, tree clean, and **uncontended by construction**: the runner polled `pgrep -af 'server.test|go test ./internal/server|go1.23.12 test'` until it read 0 for two consecutive samples (`foreign=0 load=1.61` at 22:38:19Z, `CLEAR after 2 polls`), then launched. It streams the body straight to a file — the two earlier attempts of mine stalled because a 64 KB pipe buffer deadlocks a `-v` run, not because the suite hangs.

```
HEAD da00858003a816d41132fb2b3766567ad55ef568
porcelain []
=== run start 22:38:29 ===
exit=1 duration=430.4s bytes=4579906
terminated=0 timeout=0 RUN=942 PASS=798 FAIL=12 SKIP=3
FAIL names (12): TestCredentialExec_Negatives TestCredentialExec_RedactsAllSinks
  TestP1512CleanupDropsChannelsMuBeforeRelayMu TestP1904_CredentialsGetBodiesNeverCarryToken
  TestP1904_RotateAgentEndToEnd TestP19R26_PostRestartIdempotentRerotate
  TestP19R26_RestartKeepsRotatedToken TestP19R26_RotationsPersistIncrementally
  TestP2107_RotationReformsOneNodeOnly TestP2108_DeadHopStaysNamed TestP2108_TwoHopChain
  TestP818ExecRefusesMismatchedJobClaim
NEW vs p31122t 11: TestP1512CleanupDropsChannelsMuBeforeRelayMu
MISSING vs p31122t 11:
TestP3126 in PASS: ['TestP3126_CleanPeerAdmittedUnderRequire' 'TestP3126_CleanPeerKeepsItsRecordAndItsFrames' 'TestP3126_DeniedPeerStillRefusedAndDropped']
contested: P3176_MismatchedNameRefusedBeforeRecord=PASS P3180_CarryTier1ComposedIDIsNotEmpty=PASS
```
(`p3126r_fullsuite_da00858.log` + `.body`, 4,579,906 B, sha256 `4123de8606515417…`)

Against the brief's 11-name baseline: **1 NEW name**, `TestP1512CleanupDropsChannelsMuBeforeRelayMu` — and it is not new. It is item 3 of the branch's recorded baseline, and it fails identically at base `9a01deb` in a fresh worktree carrying nothing but the new test file:

```
p3126r_p1512_at_base.log  base 9a01deb : --- FAIL: TestP1512CleanupDropsChannelsMuBeforeRelayMu (3.00s)
                            p1512_lockorder_test.go:197: cleanup never completed its relayMu section
p3126r_p1512_at_head.log  head da00858 : --- FAIL: TestP1512CleanupDropsChannelsMuBeforeRelayMu (3.00s)
                            p1512_lockorder_test.go:197: same assertion
```

Against `BASELINE_CURRENT_487ca5e.md` corrected to 12 (13 listed, `TestP3013` retracted), the clean run is **set-identical, both `comm` directions empty**. So: **the 11-name baseline does NOT hold literally** — it is one name short, and the missing name is a known pre-existing red. **The 12-name baseline does hold, ZERO NEW. Both contested names are green** — in the clean run (`--- PASS: TestP3176_MismatchedNameRefusedBeforeRecord (3.48s)`, `--- PASS: TestP3180_CarryTier1ComposedIDIsNotEmpty (0.38s)`) and again isolated (3.39s / 0.30s).

That answers Q0. What it does **not** rescue is the artefact's `§Regression`, lines 124–138, which still reads:

```
Full suite, run uncontended (`pgrep -af 'server.test|go1.23.12 test|make test'` empty before launch):
go1.23.12 test ./internal/server -count=1 -timeout 1200s
  -> /opt/data/tmp/probe123/P31/p3126_after_server_full.log
11 FAIL names vs the `p31122t_after_server_full.log` capture — `comm` empty in both directions, ZERO NEW
```

Both halves are measured false. `p3126_after_server_full.log` is not an uncontended full run: it ends `signal: terminated` at `388.861s` with 12 FAIL, two of them non-baseline (`TestP3176_MismatchedNameRefusedBeforeRecord`, `TestP3180_CarryTier1ComposedIDIsNotEmpty`) — a citation attached to a run that cannot support it. And `comm` against the 11-name capture is not empty in the "ZERO NEW" direction: the clean run adds `TestP1512`. The coder's later `§The authoritative baseline: 12 names, not 11` (lines 158–212) is the correct statement — measured true above — but the artefact now ships two mutually exclusive versions of the same claim, and the stale one sits above the correction with a terminated log under it.

## C1 (BLOCKING) — the hoisted drop is GONE, not shadowed — **PASS**

At `da00858`, in the admission region `relay_ws.go:868–:964`, stripping comments leaves this sequence and nothing else in the `revocationsInForce()` arm:

```
868|  if s.revocationsInForce() {
872|      name := ""
873-875|  if openedVerdict == relayedOpenOK { name = relayedFrameAgentName(opened) }
876|      composed := vc.composedID()
877-885|  if name != "" && composed == "" { composed = relayedL3ID(session.relayID, name) }
918|      if name != ""
```

There is **no** `filed := vc.composedID()` / `dropL3SessionOwnedBy` block anywhere between `:868` and the `if name != ""` at `:918`. The two copies are at the only two places that refuse:

```
 927|                    if s.denyDecision(composed, name) {
 928-932|                    if filed := vc.composedID(); filed != "" { if s.dropL3SessionOwnedBy(filed, vc) { s.dropSealedSession(filed) } }
 933|                    s.refuseRelayChannel(session, chanID, revokeRefusal(composed, name))
 938|                } else {
 954-958|                if filed := vc.composedID(); filed != "" { if s.dropL3SessionOwnedBy(filed, vc) { s.dropSealedSession(filed) } }
 959|                s.refuseRelayChannel(session, chanID, blindAdmissionRefusal(session.relayID, chanID))
```

`git diff 9a01deb..da00858 -- internal/server/relay_ws.go` with comment lines filtered is exactly: the 5-line unconditional block deleted at `:902-906`, and the same 5 lines re-inserted twice, one indent level deeper, inside each refusing arm. Diffstat: `39 6 internal/server/relay_ws.go` — 5 code lines out, 10 in, the rest comment.

Falsified by mutation, not by reading. **M1** = the P31-125 defect re-applied to the head tree (unconditional block re-inserted above `:918`):

```
p3126r_m1_rehoist.log
--- FAIL: TestP3126_CleanPeerKeepsItsRecordAndItsFrames   A: registered=true recordInstalledAfterAdmission=false framesOnChan=0 undecryptableLogged=true
--- FAIL: TestP3126_CleanPeerAdmittedUnderRequire         B: registered=false refusalCodes=[PEER_ADMITTED_DENIED]
--- PASS: TestP3126_DeniedPeerStillRefusedAndDropped      C: code="FORWARD_AGENT_REVOKED" recordDropped=true registered=false
```

The cells bite the exact defect the unit names, and C stays green through it — C is a control, not a witness, which is what the artefact says.

## C2 — clean-name sealed peer admitted WITH its record, next frame decrypts — **PASS**

`p3126_drop_guard_test.go:216–256`. The cell is not an admission-only assert: after `registered` (`:241`) it asserts the record (`:246`, `RECORD STRIPPED AT ADMISSION`), the log line's absence (`:250`, `undecryptableLogged`), and that a second sealed L3 frame is actually served (`:253`, `framesOnChan>0`). Measured at head — `recordInstalledAfterAdmission=true framesOnChan=1 undecryptableLogged=false` — and at base `registered=true recordInstalledAfterAdmission=false framesOnChan=0 undecryptableLogged=true`, FAIL at `:247`.

One evidence defect, non-blocking: the two behavioural asserts sit **after** the record `Fatalf` at `:246`, so at both RED runs (`p3126r_red_at_base.log`, `p3126r_m1_rehoist.log`) they are never reached (`grep -c` for their messages = 0). The cell does assert them; nothing yet demonstrates they bite independently of the record assert. Reordering them above `:246` (or a decryption-only mutant) would close that.

## C3 — honest peer admitted with `refusalCode==""` under `--payload-seal=require` — **PASS**

`p3126_drop_guard_test.go:262–294`. Fail-closed in the right direction: `:278` names `PEER_ADMITTED_DENIED` explicitly, `:284` fails on **any** code (`len(codes) != 0`), `:287` on no registration, `:290` on a stripped record. At base this cell reads `registered=false recordInstalled=false refusalCodes=[PEER_ADMITTED_DENIED]` and FAILs — so it would fail if the refusal were returned, which is the face it exists to catch. At head: `registered=true recordInstalled=true refusalCodes=[]`.

## C4 — a denied peer is still refused AND its record dropped, on BOTH arms — **PASS**

Deny arm, `:300–328`: `code=FORWARD_AGENT_REVOKED`, reason names the peer, reason is not the blind text, no registry row, `gone` true. **M3** (deny-arm drop deleted) reds it on the property, not on the code:

```
p3126r_m3_deny_removed.log
C: code="FORWARD_AGENT_REVOKED" recordDropped=false registered=false
p3126_drop_guard_test.go:326: ORPHANED KEYS: the deny refusal left record "relay/p3126-r1/p3126-denied-peer" installed
--- FAIL: TestP3126_DeniedPeerStillRefusedAndDropped
```

Blind arm, **M2** (blind-arm drop deleted) — `TestP3180_NamelessDoorDropsRecord` reds with the full consequence, record gone and the name locked out for the process life:

```
p3126r_m2_blind_removed.log
A: after the NAMELESS refusal: code="FORWARD_AGENT_REVOKED" recordGone=false
p3180_fourth_door_test.go:319: ORPHANED KEYS: the nameless refusal left record "relay/p3180-r1/p3180-proven-x" installed
A: honest fresh-socket reconnect: exchangeKeys=false code="RELAY_CHANNEL_ALREADY_SEALED"
--- FAIL: TestP3180_NamelessDoorDropsRecord
```

P31-80's teardown survives on both refusing paths, and both copies are load-bearing with a control that bites.

## C5 — ownership token still refuses an over-drop; single-open invariant intact — **PASS**

**M4** (the token comparison at `l3_terminus.go:300` removed) reds the only cell that reaches it:

```
p3126r_m4_token_removed.log
B: after the OLD channel closed (its record was replaced): recordSurvived=false
p3180_fourth_door_test.go:407: OVER-DROP: the old channel's teardown took the replacement channel's live record
--- FAIL: TestP3180_OwnershipTokenStopsOverDrop
```

Single open: `grep -n openRelayedEndpointFrame internal/server/*.go` gives exactly two production calls in `relay_ws.go` — `:865` (the hoisted open, inside `if !carry`) and `:1167` (the post-admission loop, a different frame on a later iteration). The endpoint arm at `:984` reads the hoisted triple: `f, verdict, derr := opened, openedVerdict, openedErr`. **M5** re-inserts a second open at that line, and the admission cells catch it:

```
p3126r_m5_double_open.log
--- PASS: TestP3125_SealedRelayedRegistersWithNoDenyList ... (A–E all PASS)
--- FAIL: TestP3126_CleanPeerKeepsItsRecordAndItsFrames
--- FAIL: TestP3126_CleanPeerAdmittedUnderRequire
--- FAIL: TestP3180_ShapeDoorDropsRecord
--- FAIL: TestP3180_NamelessDoorDropsRecord
```

Note for the next unit: `TestP3126_*` A and B are now themselves witnesses of ONE FRAME ONE OPEN — P31-125R's carried item said the shipped witness was `TestP3180_NamelessDoorDropsRecord` only.

## ALSO CHECK

**Record lifetime on clean-name admission — the hole F1 opened: NOW COVERED.** Cell A asserts the record after admission (`:229` → `:246`) *and* its consequence (`:250`, `:253`). This closes P31-125R's carried item; the hole is no longer only structurally argued.

**Does the new header repeat P31-125R's mis-credited-witness error? YES — same class, different witness.** `p3126_drop_guard_test.go:42–44` says the blind arm's drop is "measured by the shipped cells `TestP3180_NamelessDoorDropsRecord` and `TestP3180_ShapeDoorDropsRecord`". `ShapeDoor` measures the name-SHAPE door and does **not** touch the blind admission arm — with the blind-arm drop deleted it stays green:

```
p3126r_m2_shape_witness.log   (M2 tree: blind-arm drop removed)
--- PASS: TestP3180_ShapeDoorDropsRecord (0.38s)
--- PASS: TestP3182_SeqFaultUnregisteredDropsRecord (0.39s)
```

Only `TestP3180_NamelessDoorDropsRecord` reds. The artefact repeats the credit at `§D` (lines 107–112), which lists four `TestP3180_` cells as evidence "the new blind-arm copy fires and drops" when exactly one of them witnesses it (`OwnershipTokenStopsOverDrop` witnesses the token instead — M4 above). That is the same claim defect P31-125R booked at `p3125_sealed_admission_deny_test.go:29-33`, and that older header is still uncorrected in the tree (`git diff 9a01deb..da00858 -- internal/server/p3125_sealed_admission_deny_test.go` is empty; `:29–33` still credits C and E as the structural ONE-FRAME-ONE-OPEN witnesses).

## Gates

- `go build ./...` → exit 0
- `go vet ./internal/server/` → exit 0
- `gofmt -l internal/server/p3126_drop_guard_test.go` → clean (new file)
- `gofmt -l internal/server/relay_ws.go` → listed at BOTH ends; the 820-line reformat diff is byte-identical modulo hunk offsets at `9a01deb` and `da00858` (md5 `93474bbb…` after stripping hunk headers). Inherited, not introduced here.

## Blocking findings

**B1 — `P31-126_DROP_GUARD.md:124–138` (artefact §Regression).** Retains "11 FAIL names … `comm` empty in both directions, ZERO NEW" and cites `p3126_after_server_full.log` as the uncontended full run. Measured false twice: that log ends `signal: terminated` at `388.861s` with 12 FAIL incl. two non-baseline names, and against the 11-name capture the clean run has one new name. Replace the paragraph with the measured result — 12 FAIL, set-identical to `BASELINE_CURRENT_487ca5e.md` corrected to 12, `NEW [] MISSING []`, log `p3126r_fullsuite_da00858.log`, and state plainly that the 11-name capture is short by `TestP1512CleanupDropsChannelsMuBeforeRelayMu` (fails identically at base, 3.00s, `p1512_lockorder_test.go:197`). The later §158–212 is already correct; the two must not both stand.

**B2 — `p3126_drop_guard_test.go:42–44` (header) and `P31-126_DROP_GUARD.md:107–112` (§D).** Crediting `TestP3180_ShapeDoorDropsRecord` as a witness of the blind-arm drop. It is green with that drop deleted. Name `TestP3180_NamelessDoorDropsRecord` as the witness; keep `ShapeDoor` as the shape-door control it is.

**Code: no change required.** C1–C5 pass with biting mutants on every claim, and Q0's substantive answer is green.

## Non-blocking, carried

- **N1.** `p3125_sealed_admission_deny_test.go:29-33` still credits cells C and E as the structural ONE-FRAME-ONE-OPEN witnesses. P31-125R item 3, untouched by this unit. The measured witnesses are `TestP3126_*` A/B (M5) and `TestP3180_NamelessDoorDropsRecord`.
- **N2.** Cell A's behavioural asserts (`:250`, `:253`) are unreachable while `:246` `Fatalf`s first; no evidence they bite independently. Reorder or add a decryption-only mutant.
- **N3.** `p3126RefusalCodes`/`p3126Drain` duplicate `p3176_name_bind_test.go:91`/`:105` (the former also re-inlines `p3164RefusalCode`); `p3176RefusalCodes(frames)` would serve. Test-only.
- **N4.** gofmt drift in `relay_ws.go`, pre-existing at `9a01deb`, not this unit's.

## Evidence index

| file | what it proves |
|---|---|
| `p3126r_fullsuite_da00858.log` + `.body` | clean uncontended full suite, 942/798/12/3, terminated=0 |
| `p3126r_red_at_base.log` | A/B RED at 9a01deb, C control PASS |
| `p3126r_focused_head.log` | TestP3126_(3) + TestP3180_(4) 7/7 PASS at da00858 |
| `p3126r_m1_rehoist.log` | re-hoisted block reds A and B, C unmoved |
| `p3126r_m2_blind_removed.log` | blind-arm drop removed → NamelessDoor RED (ORPHANED KEYS + lockout) |
| `p3126r_m2_shape_witness.log` | same M2 tree → ShapeDoor GREEN (the mis-credit proof) |
| `p3126r_m3_deny_removed.log` | deny-arm drop removed → cell C RED |
| `p3126r_m4_token_removed.log` | token removed → OwnershipTokenStopsOverDrop RED (OVER-DROP) |
| `p3126r_m5_double_open.log` | second open re-inserted → admission cells RED, P3125 unmoved |
| `p3126r_p1512_at_base.log` / `_at_head.log` | P1512 fails identically at both ends |
| `p3126_make_test.log` | coder's `make test`: 1420 RUN, 1214 PASS, 12 FAIL, 3 SKIP |

Scratch trees: `p3126r_base` (9a01deb + new cell file only), `p3126r_mut` (da00858 + one mutation at a time, restored between runs). Mutant patch preserved: `p3126r_mutant_m5_double_open.patch`.
