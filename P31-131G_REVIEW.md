VERDICT PASS /opt/data/tmp/probe123/P31/P31-131G_REVIEW.md b81d4e5 suite: go build 0 / go vet 0 (my run); TestP3133_SendAgentFrameLiveOtherTransport PASS 0.008s (my run, detached b81d4e5, porcelain 0); M-B2 re-applied by me → 3 FAIL (the new cell + the two P3128 cells), restored; MUTANT-L3OWNER (l3OwnerOf → `return c`) → the new cell FAILS at p3133_send_agent_frame_test.go:162, sole red in a `TestP3133_|TestP3128_|TestP2820_` run; TestP2820_ ok 0.100s; gofmt clean on both changed files. Parent's `make test` 12 FAIL / 0 new carried, not re-run.

# P31-131G — final ruling on the agent-ward migration

owner: reviewer
repo: /opt/data/tmp/probe123/wt-p3001 · branch p30-01/topology-identity · HEAD b81d4e59a10f27b41eb78864d332685b2e975a05 · porcelain EMPTY · 0/0 vs origin
review object: commit b81d4e5 — `internal/server/l3_terminus.go` (+45/−27) + new `internal/server/p3133_send_agent_frame_test.go` (199 lines); diff `aa11c14..b81d4e5` +244/−27
reviewed_by: reviewer (authored none of the commits under review)
**Commit:** b81d4e5
verdict: PASS
verdict_sha_of_head: b81d4e5

RECIPIENT EXPERIENCE: ran it, and ran it mutated. At b81d4e5, wrapped as a recipient would be wrapped: `go test ./internal/server/ -run 'TestP3133_SendAgentFrameLiveOtherTransport' -count=1 -v` → `--- PASS` (0.00s), ok 0.008s, with the writer's cause line `agent-ward: "p3133-live-other" has a record that its transport did not negotiate — sealing under the key this peer demonstrably holds`. Then I drove the two mutations the questions turn on and read the bytes each produced (§4).

## 1. Is B1 closed? Yes — the decision left the function, it is not commented out

| Property the fix list ordered | Measured at b81d4e5 |
|---|---|
| body delegates to `s.sealAgentWard(directPeer{…}, env, deliver)` | `l3_terminus.go:481-499` — `_, err := s.sealAgentWard(directPeer{agentID: agentID, transport: conn, proven: true}, env, func(msgType int, payload []byte) error {…})` |
| `TextMessage` → `WriteJSON` (P28-20 reply hooks) | `l3_terminus.go:485-489` — `if msgType == websocket.TextMessage { return conn.WriteJSON(env) }` |
| binary → `writeAgentFrameLocked` (P31-56 / `TestP2820`) | `l3_terminus.go:491-497` — `return s.writeAgentFrameLocked(agentID, conn, msgType, payload)` |
| old `rec := s.l3Session(agentID)` decision gone | `git diff aa11c14..b81d4e5 -- internal/server/l3_terminus.go` deletes it: `-	rec := s.l3Session(agentID)` / `-	if rec == nil {` / `-	plain, err := json.Marshal(env)` / `-	return s.sealAgentFrameFor(rec, …)`. Live check on the new body: `sed -n '476,501p' … \| grep l3Session` → **rc=1, no match**. The only surviving occurrences in the region are comment text at `:457` and `:464`, which name the retired line as history — a comment is not a decision. |
| lock discipline unchanged | `sealAgentFrameFor:543-552` still takes `rec.outMu`, `rec.outSeq++`, seals, then `deliver` **under the lock**; `sealAgentWard:233` passes the closure straight in. The closure cannot be called twice from any arm (`:252`, `:269`, `:279`, `:233` are mutually exclusive returns). |

Behavioural equivalence where the old code was right, arm by arm, read from the two bodies: posture inactive → old `encryptAgentFrame`→`TextMessage`→`WriteJSON`; new R1/R4/R7 → same helper → same branch (:248-255). Posture active, no record → old sealed fleet + `writeAgentFrameLocked`; new R3/R6/R9 → `sealAgentFrameFor(nil,…)` → same. Posture active, record live for **this** transport → old sealed under it; new R10 → same `sealAgentFrameFor`. The only divergence is posture active + record owned by **another** transport: old sealed under that foreign record (the F1 defect), new falls to the fleet arm. That divergence is the fix.

## 2. Is `proven: true` legitimate, or a stamp? It holds — and the reasoning is the code's, not the fix leg's

The claim is that under an active posture a peer cannot reach this function without having opened a frame under the posture key. Measured at the arrival path:

- `server_ws.go:249` — `if msgType == websocket.TextMessage && s.e2eMgr != nil && s.e2eMgr.IsActive()` → `plaintextHelloRefusals.refused(…)`, `writeForwardRefusal(conn, nil, unreadPeer{}, "E2E_KEY_REQUIRED", …)`, `conn.Close()`, `return`. A plaintext hello under an active posture **never reaches registration**, so it never reaches any `sendAgentFrame` site.
- The only other way past the first-frame dispatch with the posture active is `server_ws.go:227-236`: `msgType == websocket.BinaryMessage` and `s.e2eMgr.Decrypt(firstData)` **succeeded** — that success *is* `fleetProven()`'s definition (`agent_ward.go:55-58`: "bytes it sent already opened under it"). A binary frame that fails to decrypt is routed to `handleRelayConnection` and returns (`:232-233`).
- So under an active posture every direct arrival that can be named has proved the key by construction; under an inactive posture `proven` is never consulted (`sealAgentWard:245` returns before `:258`).

Two hostile probes of that reasoning, both negative:

1. **Runtime posture flip** — would make a plaintext-registered peer `proven: true` later. `SetE2E` has three callers and all are startup: `internal/modes/server_mode.go:97`, `cmd/probe-server/main.go:234`, `cmd/probe/serve.go:224`; `settings_api.go:128-150` only *reports* `p.E2E.Enabled/State` and has no writer. No live path flips the posture on a registered socket.
2. **A relayed peer reached through this function.** `writeEncryptedJSON` → `resolveAgentTransport` can hand a `*virtualConn` (`relay_routes.go:277-291`), and `sendAgentFrame` builds `directPeer{proven: true}` regardless of `vc.sealedTraffic()`. Is that a wrong-key seal? No, and it is not new: the key passed is the **bare** `agentID` while a relayed record is filed under `relay/<link>/<name>` (`relay_sec.go:90`), so `l3SessionLiveFor(key, l3OwnerOf(vc))` → `l3Session(bare)` → nil, and the frame takes the fleet arm — byte-identical to the pre-migration behaviour, where `rec := s.l3Session(agentID)` was nil for the same reason. The divergence this exposes (a relayed channel with a live composed record receiving a fleet-sealed token-rotate) predates this unit, is unchanged by it, and is outside P31-133's fix list. Recorded as carried, not blocking.

One correction to the citation the fix leg leans on: the refusal's **condition** is at `server_ws.go:249`, not `:250`; `:250-262` is its body. The reasoning survives the off-by-one; the pointer should say 249-263.

## 3. Does the cell make `l3OwnerOf`'s `*directConn` branch live? Yes — measured by removing it

The branch now has a production caller: `agent_ward.go:225` (`s.l3SessionLiveFor(key, l3OwnerOf(peer.l3Transport()))`) reached from `sealAgentWard` ← `l3_terminus.go:481`. Before this unit `sendAgentFrame` sealed on presence and never asked, which is why deleting the branch left every cell green at `aa11c14` (P31-133 §1).

MUTANT-L3OWNER applied by me — `l3OwnerOf` body reduced to `return c` (3 lines deleted, nothing else touched):

    $ go test ./internal/server/ -run 'TestP3133_SendAgentFrameLiveOtherTransport|TestP3128_|TestP2820_' -count=1
    --- FAIL: TestP3133_SendAgentFrameLiveOtherTransport (0.00s)
        p3133_send_agent_frame_test.go:162: connB's pong does not open under the record it negotiated:
        session: l3 payload did not authenticate: agent "p3133-live-other" channel 0 dir 2 origin 1
        seq 18364794068136870027: cipher: message authentication failed — the l3OwnerOf branch is
        missing or not applied on this path
    FAIL	github.com/falke-ai-circuit/probe/internal/server	0.119s

The new cell is the **only** red in that set: the six `TestP3128_` cells and `TestP2820_` stay GREEN under the mutant, which is exactly the discrimination the old tree lacked. Reverted (`cp` from backup), `git status --porcelain` empty, HEAD `b81d4e5`.

The cell is also not self-satisfying: it pins its own fixture (`:128-133` — the record must be live for `rawB` and **not** for `rawA`, else `FIXTURE:` fails), uses real upgraded sockets rather than stubs (`p3133SocketPair:66-99`, `httptest` + `gorilla.Upgrader`, both ends held open), and asserts the recipient's question rather than a parse: `OpenL3` under the record **fails** for connA (`:181-184`), `mgr.Decrypt` under the posture key **succeeds** and decodes to `Type == "pong"` (`:185-192`), and `rec.outSeq` moves by exactly 1 across both sends (`:167-170`, `:196-198`). The `L3FrameSeq` trap P31-133 §F1 warned about (any GCM ciphertext parses as a seq) is not what carries the assertion.

## 4. Are the two false claims corrected? Yes — both are quotations, and §1's live content matches the tree

- **§1** — `P31-131_WRITER_IMPL.md:18`: the old sentence appears only inside `This paragraph said "Every agent-ward key decision in the server now flows through it." That was false at aa11c14…`, prefixed `**CORRECTED BY P31-131F (P31-133 B1).**`. The live text is the table at `:20-33`. Row-by-row against the tree: `sendAgentFrame` → "**yes** — `l3_terminus.go:481`" ✓ (the `sealAgentWard` call); `writeForwardRefusal` → `forward_policy.go:747` ✓; `agentRefusalBytesForVC` → `forward_policy.go:961` ✓; relayed pong → `relay_ws.go:2319` ✓; `writeSealed`/`forward_toggle.go:157` → "**no — by design**" ✓. Its count — "production callers of `encryptAgentFrame` excluding its definition: **4**" — re-derived by me: `internal/server/forward_toggle.go:157`, `l3_terminus.go:531`, `agent_ward.go:248`, `relay_sec.go:253` = 4 ✓.
- **§8** — `:194`: `**CORRECTED BY P31-131F (P31-133 B2).** This section claimed: "…still has no dropL3…" **That was false at aa11c14 and is deleted as a claim.**` The re-measurement that follows is correct at head: `agent_sec.go:584-589` (K1 load) → `recs.dropL3AfterFailure()` at `:588`; `:591-595` (sign) → `:594`; `:610-613` (the `sec_sealed` write) → `:612`. Closure installed `agent_sec.go:384-388`; `git show f5662a8 -- internal/server/agent_sec.go` contains `+		dropL3: func()` / `+			s.dropL3Session(recorded)` — the attribution to P31-72 is real.
- No live deployment of either sentence survives in `wt-p3001`'s tree (both hits are inside `CORRECTED BY` blocks).

**Carried, non-blocking (M3, inherited):** §1's symbol inventory at `:37-45` carries stale pointers — `directPeerFor` `:94` vs actual `103`, `l3OwnerOf` `:114` vs `122`, `agentWardUnavailable` `:186` vs `177`; `agentWardPeer` `:38-56` vs `37-59`. `agent_ward.go` is untouched by `b81d4e5` (`git diff --name-status` lists only `l3_terminus.go` + the cell), so this drift predates the unit and no behavioural claim rests on it. Named so the next reader does not re-derive it — not a fix demand.

## 5. Scope — clean

    $ git diff --name-status aa11c14..b81d4e5
    M	internal/server/l3_terminus.go
    A	internal/server/p3133_send_agent_frame_test.go
    $ git tag --points-at HEAD          → (no output; 0 tags)
    $ git diff aa11c14..b81d4e5 --name-only | grep -i 'version\|CHANGELOG'  → rc=1

No cut, no tag, no version file. `relay_sec.go:253` and `forward_toggle.go:157` are untouched and remain direct `encryptAgentFrame` callers, as P31-132 §5.7 excludes them. Product bytes changed = exactly the 27 deletions/45 insertions in one file plus one new test file.

### Shape

SHAPE reuse `internal/server/l3_terminus.go:sendAgentFrame` — the second resolver of the key question is gone; the body now calls the existing `sealAgentWard` (`agent_ward.go:206`) and the existing `sealAgentFrameFor` (`l3_terminus.go:529`) rather than adding an author. The new cell reuses `p3156Keys` (`p3133_send_agent_frame_test.go:124`); its only new helper is the socket-pair fixture (`:66`), which has no production analogue to reuse.

## Nemesis gate — seven attacks, none standing

| # | Attack | Result |
|---|---|---|
| N1 | `proven: true` is a stamp for a peer that never held the key | **False** — `server_ws.go:249-263` refuses a plaintext hello under an active posture; the only other admission is a successful posture decrypt (`:228`). No runtime posture writer (§2). |
| N2 | `l3OwnerOf`'s wrapper branch is still unexercised, so the same skip can recur | **False, measured** — MUTANT-L3OWNER reds the new cell at `:162` and nothing else (§3). |
| N3 | The migration silently changed an arm on a path nobody tested | **False** — four arms compared body-to-body (§1); the only divergence is the foreign-transport case, which is the ordered fix. |
| N4 | A relayed peer reaching this function now gets a different key | **False** — bare-id key vs composed record key gives the fleet arm before and after; unchanged, carried. |
| N5 | The cell passes for the wrong reason (parse instead of key) | **False** — it asserts `OpenL3` failure under the record **and** successful posture decrypt **and** `outSeq` unchanged (`:181-198`). |
| N6 | The cell's conns are stubs, proving the mapping on a value the product never stores | **False** — two real upgraded WebSockets (`:66-99`), fixture preconditions asserted (`:128-133`). |
| N7 | §1's corrected table overclaims again | **False** — all five rows plus the count of 4 resolve at b81d4e5 (§4). |

Recipient POV (the agent on the socket, not the server): every assertion is "can the peer open these bytes with the key it actually holds" — `session.OpenL3` under the record, `crypto.Manager.Decrypt` under the posture key, the same two calls the shipped agent makes (`internal/agent/agent.go:434-441`, no fleet fallback after a record). The stale-record log line is operator-facing only; nothing in the arm depends on it (`agent_ward.go:238-243` body is one `log.Printf`).

Drift check, three loops: **request-drift** — five questions, answered on the tree at b81d4e5; the P31-132 table was not re-litigated. **implementation-drift** — fix list items 1-4 all present: body migrated (`:481`), cell added and mutant-biting, both claims corrected, named carry untouched. **verification-drift** — the parent's figures were input, not gospel: I re-ran the cell, re-applied M-B2 myself (3 FAIL: the cell + `TestP3128_StaleRecordPeerGetsFleetNotRecord` + `TestP3128_ForeignRecordPeerGetsFleetNotRecord`), and derived the `l3OwnerOf` mutant the question required. Not re-run, by budget: `make test` / the 12-name baseline (carried from `BASELINE_CURRENT_487ca5e.md` as the brief allows), the 40-cell superset, `go build`/`go vet` I did run (both 0).

## Ruling

**PASS.** B1 is closed by code, not by assertion: the key decision is gone from `sendAgentFrame`, the deliver closure preserves both transport properties, and the cell that makes the wrapper branch load-bearing bites when the branch is removed. `proven: true` is a measurement at every live call site — the one place a wrong answer would ship a wrong-key seal is the one place I probed hardest, and it holds. Both false claims are corrected as quotations with live text that matches the tree. Scope is two files, no tag, no cut, no version.

Carried, not blocking: the relayed-leg token-rotate fleet-seal divergence (predates this unit, unchanged, outside the fix list) and §1's stale symbol-inventory line numbers (inherited, M3).

Not touched: no code fix, no cut, no tag, no version. Mutants applied and reverted twice; `wt-p3001` porcelain EMPTY at b81d4e5, 0/0 vs origin, before and after.
