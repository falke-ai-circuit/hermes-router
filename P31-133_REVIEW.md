VERDICT FIX-FIRST /opt/data/tmp/probe123/P31/P31-133_REVIEW.md aa11c14 suite: TestP3128_ 6/6 PASS at aa11c14 (ok 0.014s, my run); 40-RUN superset 36 PASS / 0 FAIL / 4 subtests, ok 14.805s (my run, p3133_superset.log); go build ./... RC=0; go vet ./internal/server/ RC=0. Prior 12-name baseline not re-run (P31-131R's, carried).

# P31-133 — the agent-ward writer at aa11c14, and F1

owner: reviewer
repo: /opt/data/tmp/probe123/wt-p3001 · branch p30-01/topology-identity · HEAD aa11c143e441fd8d7e4e1928ed17fdc1602b6461 · porcelain EMPTY
review object: commit aa11c14 (`internal/server/agent_ward.go` + 7 files, +738/−222) and the table it implements, P31-132 (`ee6add9`)
reviewed_by: reviewer (authored none of the commits under review)
**Commit:** aa11c14
verdict: FIX-FIRST
verdict_sha_of_head: aa11c14

RECIPIENT EXPERIENCE: ran it, did not read it. At aa11c14: `go test ./internal/server/ -run 'TestP3128_' -count=1 -v` → 6 PASS / 0 FAIL (`--- PASS` ×6), ok 0.014s. Superset `TestP3171_|TestP31122_|TestP3132_|TestP3135_|TestP31122S_|TestP3125_|TestP3126_|TestP3180_|TestP2805_` → 40 RUN / 36 PASS / 0 FAIL / 4 subtests (the `TestP3132_*` table-driven pairs), ok 14.805s. `go build ./...` RC=0, `go vet ./internal/server/` RC=0. Then I drove F1 myself in a throwaway worktree `wt-p3133` (detached at aa11c14, product tree untouched): `p3133_f1_probe.log` — two cells, both PASS, quoted in §F1.

## Ruling 1 — aa11c14 as a whole: FIX-FIRST

The writer is right and the table is right. The unit is incomplete against a spec item it was ordered to deliver, and the artefact's headline claim is false.

**What PASSes, verified from the tree, not from the artefact's account:**

| Property | Evidence |
|---|---|
| Interface returns facts only — no key, arm or preference | `agent_ward.go:37-59`; three methods, all scalars/socket. The property the unit exists for holds. |
| One liveness question, asked as liveness | `agent_ward.go:225` `s.l3SessionLiveFor(key, l3OwnerOf(peer.l3Transport()))` |
| Presence used only to name the cause, never to select | `agent_ward.go:238-243` — the `l3Session(key)` probe sits *below* the only L3 arm and its body is one `log.Printf` |
| Table rows R1-R10 as P31-132 §1.2 states them | `agent_ward.go:245-282`: inactive → `encryptAgentFrame` (R1/R4/R7); active+unproven → marshal+TextMessage (R2/R5/R8, deliberately *not* delegated, `:258-273`); active+proven+no live record → `sealAgentFrameFor(nil,…)` (R3/R6/R9) |
| `writeForwardRefusal` bool gone, 5 sites + pong pass a peer | `forward_policy.go:730` signature; production sites `server_ws.go:260` (`unreadPeer{}`), `:416`, `:447`, `:506`, `:570` (`directPeerFor`); pong `relay_ws.go:2319` (`vc`) — measured: `grep -rn 'writeForwardRefusal(' … \| grep -v _test` → exactly those 5 + the definition |
| `sealAgentFrameL3`, `refusalArm*` deleted | `grep -rn 'sealAgentFrameL3\|refusalArm' --include='*.go' .` → 2 hits, both comment text at `agent_ward.go:164` and `:175`. Confirmed, not assumed. |
| U2 author→drop→notify→release | `forward_policy.go:859-884`; the drop is `dropRefusedChannelRecord` at `:881`, after `agentRefusalBytesForChannel` at `:869`. My own count, repo-wide non-test drop-call rows: `grep -rn 'dropL3SessionOwnedBy(\|dropL3Session(' internal/server/ \| grep -v _test \| grep -v 'func (s'` → **13 at head vs 21 at 56c0bc5** (8-row reduction, the same delta the artefact reports as 23→15); `refuseRelayChannel` calls 19 → 19. |
| Cells bite | M-B2 re-introduced by me (`l3SessionLiveFor(...)` → `l3Session(key)`, one line, reverted): `TestP3128_StaleRecordPeerGetsFleetNotRecord` FAIL and `TestP3128_ForeignRecordPeerGetsFleetNotRecord` FAIL, other 4 PASS — exactly the two the artefact names. The superset also reds under it. |

The independent-witness argument the brief asks me to hang the table on does hold: the 36-cell superset I ran is authored by neither the coder nor the architect (`p3171_stale_record_floor_test.go`, `p31122_seal_refusal_test.go`, `p3132_*`, `p3135_*`, `p3125_*`, `p3126_*`, `p3180_*`), and under the *original* table P31-130 measured 8 of them RED. They are GREEN here. That is the non-self-referential proof that the P31-132 correction is right.

**B1 (BLOCKING) — `sendAgentFrame` was ordered migrated and was not, and the artefact says it was.**

P31-128 §2.4 is a table of two remaining hand-rolled resolvers, both to be re-expressed on the writer. Row 1:

    | l3_terminus.go:480-508 | rec := s.l3Session(agentID); … | body becomes s.sealAgentWard(directPeer{agentID}, env, deliver) … |

P31-132 §5 item 4 keeps that inside phase 1: "phase 1 (`agent_ward.go`, delete `sealAgentFrameL3`, `writeForwardRefusal`'s signature + 5 sites, `sendAgentFrame`)". The unit did three of the four. Measured:

    $ git diff 56c0bc5 aa11c14 -- internal/server/l3_terminus.go | grep '^+' | grep -v '^+++'
    (no output)          # 25 deletions, 0 additions: the sealAgentFrameL3 deletion only

So `l3_terminus.go:455-483` still reads `rec := s.l3Session(agentID)` and still seals. Against that, P31-131 §1 states: "Every agent-ward key decision in the server now flows through it." That is false, and the false claim is load-bearing — it is the sentence a downstream gate would read instead of re-grepping.

The omission is not cosmetic: `sendAgentFrame` is the busiest agent-ward writer in the process. `writeEncryptedJSON` (`server_ws.go:118-123`) is a one-line pass-through to it and has six production callers (`server_api.go:919`, `agent_token_api.go:179`, `server_token.go:256`, `credential_api.go:236`, `agent_visibility.go:330`, `tunnel.go:233`); plus two refusals (`server_ws.go:344` sec-pin, `:487` revoke) and the direct pong (`:836`). Every command the server sends an agent takes the un-migrated resolver.

Structural fingerprint that the migration is missing: `l3OwnerOf` exists solely to map a `*directConn` back to the raw socket (`agent_ward.go:122-127`), and its wrapper branch has no production caller today — because the only caller that would pass a wrapper is `sendAgentFrame`. Measured: delete the branch (return `c` unconditionally, reverted) → `TestP3128_` 6/6 PASS and the 40-RUN superset still green. An unexercised mapping is what the missing migration looks like from the tree.

**B2 (BLOCKING, non-code) — §8's residue claim is false at aa11c14.**

P31-131 §8: "`agent_sec.go` still has no `dropL3` on its `sec_sealed` write-failure arm, where the relayed twin (`relay_sec.go:456`) does." At aa11c14 `agent_sec.go:610-613` is that arm and it calls `recs.dropL3AfterFailure()`, and the direct `dropL3` closure is installed at `agent_sec.go:384-388`. The residue described was closed by P31-72 (`f5662a8`). A stale "flagged, not fixed" is not harmless bookkeeping: it is the only thing in the artefact that would explain where a lingering record comes from, and it explains it wrongly.

### Shape

SHAPE parallel `internal/server/l3_terminus.go:sendAgentFrame` — two resolvers of the same question: `agent_ward.go:223-236` (liveness) and `l3_terminus.go:456` (presence). Everything else is reuse, not parallel: `sealAgentFrameFor` (`l3_terminus.go:511`, both L3 and fleet arms), `encryptAgentFrame` (`server_ws.go:93`, plaintext arms), `dropL3SessionOwnedBy` (`l3_terminus.go:293`, relay drops).

## Ruling 2 — F1: real, reproduced, and yes it keeps B2 reachable — but the exposure is a window, not a hole

The question was whether a record that exists but was not negotiated by THIS peer's transport is treated as live at `sendAgentFrame`, so the frame is sealed under a key the peer cannot open. **Yes. Reproduced two ways at aa11c14** (`p3133_f1_probe.log`, probe source preserved at `P31-133_F1_PROBE_test.go.txt`, run in `wt-p3133`, reverted, product tree porcelain EMPTY):

    TestP3133_SendAgentFrameStaleRecordSealsUnreadable
      PRESENCE: frame opened under the DEAD transport's record: seq=1 err=<nil>
                plain="{\"type\":\"error\",\"error\":{\"code\":\"FORWARD_AGENT_REVOKED\",…}}"
      FLEET:    decrypt under the posture key the arrival actually holds:
                err=decrypt: cipher: message authentication failed
      WRITER:   same peer, same server, arm=fleet, fleet-decryptable=true

Same server, same peer facts, two answers: `sendAgentFrame` seals under the dead peer's record (unreadable to the peer standing here); `sealAgentWard` picks `fleet` and the bytes open under the posture key. That is B2 in one table.

The second form needs no death and no residue:

    TestP3133_SendAgentFrameLiveOtherTransport
      LIVE-OTHER: connA pong seq=1 opensUnderOwnersRecord(err=<nil>) fleetDecrypt(err=…authentication failed)

`connA` is an admitted, still-reading socket for the id; the record names `connB` because the direct path overwrites on re-handshake by design (`l3_terminus.go:170-176`). `connA`'s pong comes back sealed under `connB`'s keys. The agent opens L3 first with no fleet fallback (`internal/agent/agent.go:434-441`, pinned by `TestP3167_NoFleetFallbackAfterRecord`), so the tag failure is a link kill.

**Blast radius, stated honestly:** the divergence requires the record's transport and the live socket to differ for one id. In steady state they cannot: the record's owner *is* the registered socket, and it is dropped on teardown (`server_ws.go:725`), on failed ack (`agent_sec.go:610-613`) and on revoke (`revoke_enforcement.go:464`). The reachable window is update promotion — a new socket registers and overwrites the record while the predecessor is still live for `updatePromotionKillDelay = 3 * time.Second` (`server_ws.go:65`) — and any record residue. What the peer experiences is a spurious teardown of a socket that is about to be killed anyway; not data loss, not a silent posture downgrade, not a wrong-key *admission*. So this is not a stop-the-line seam, and it is not a reason to keep the design off the cut — but it is the exact defect class the unit was closed to remove, still live on the path that carries every command.

**Ruling on the question as asked: F1 is a FIX-FIRST for this unit, not a booked successor.** Three reasons, in order of weight: (1) the fix is already specified in P31-128 §2.4 and P31-132 §5.4 — the unit skipped it; a successor would be re-buying a decision already made; (2) the successor would inherit a document that says the migration is done, and would therefore have no reason to write the cell that catches it; (3) the migration is one call site plus its cell, and the shape is proven: `sealAgentWard`'s deliver closure can preserve the `TextMessage → conn.WriteJSON(env)` transport hook (the relayed pong at `relay_ws.go:2319-2326` is the working precedent), so the P28-20 hook requirement does not block it.

### Fix list (minimal, numbered)

1. `l3_terminus.go:455-483` — body becomes `s.sealAgentWard(directPeer{agentID: agentID, transport: conn, proven: true}, env, deliver)`, deliver = `conn.WriteJSON(env)` for `TextMessage` and `s.writeAgentFrameLocked(agentID, conn, mt, payload)` otherwise. `proven: true` is the same construction `directPeerFor` uses at the refusal sites; a peer that cannot open is refused before any of these sites (`server_ws.go:250-262`).
2. Add the cell: the peer of `TestP3133_SendAgentFrameLiveOtherTransport` (record owned by another transport, asserted to open under the fleet key and *not* under the record) — it is RED at aa11c14 and RED under M-B2, GREEN after fix 1. It is also the cell that makes `l3OwnerOf`'s `*directConn` branch live; without it that branch stays unexercised, which is how it got skipped.
3. Correct P31-131 §1 ("every agent-ward key decision") to name what actually flows through the writer and what does not, and delete or re-measure §8's `agent_sec.go` residue claim.
4. Carry, do not fix here: `relay_sec.go:253` (`writeSealed`, handshake frames precede the record) and `forward_toggle.go:157` (uplink-ward) remain direct `encryptAgentFrame` callers — P31-132 §5.7 excludes them by name, and I agree with the exclusion; they are not covered by fix 1 and the artefact should stop implying they are.

## Nemesis gate — six attacks, all resolved

| # | Attack | Result |
|---|---|---|
| N1 | A record whose transport is gone is treated as live | **True** — F1 probe 1. B1 above. |
| N2 | A *live* foreign record (update window) mis-seals a pong | **True** — F1 probe 2. Same root, same fix. |
| N3 | The unit claims a migration it did not perform | **True** — `git diff` shows 0 added lines in `l3_terminus.go`; §1 says otherwise. B1. |
| N4 | §8's open item is not real at head | **True** — `agent_sec.go:610-613` drops. B2. |
| N5 | A caller can still state the key somewhere in the writer | **False** — `agentWardPeer` returns a string, a `Conn`, a bool. No arm, no key. Holding. |
| N6 | The plaintext arm under an active posture is a downgrade | **False** — `agent_ward.go:258-273` is reached only when `fleetProven()` is false, i.e. the peer holds no key; sealing there answers it with a MAC failure instead of the code (R2/R5/R8). Pinned by C1. |

Recipient POV (the agent, not the server): every arm above is judged by whether the peer can *open* the frame — `session.OpenL3` / `crypto.Manager.Decrypt` in the probe, the same two calls the shipped agent makes (`agent.go:434-441`). Cell C4's assertion is the good one and I reused its method: the distinguishing fact is not "does it parse as L3" (any GCM ciphertext does) but "which key opens it".

Drift check, three loops: **request-drift** — the brief asked for two rulings and an artefact on disk first; delivered. **implementation-drift** — P31-132 §5.4 vs aa11c14: one of four phase-1 items absent (B1). **verification-drift** — the artefact's M-B1/M-B2 figures are not taken on trust: M-B2 re-run by me, 2/2 reds at the named cells; the 36-cell claim re-run by me, 36 PASS; the 23→15 drop count re-derived by raw grep.

## Not re-measured, on purpose

P31-131R's 36-cell PASS at 17.4s (re-taken by me at 14.805s, consistent), M-B1's 4 reds (I re-ran its sibling M-B2 instead — the brief allows one spot-check), and the 12-name `./internal/server/` failure baseline (carried from `BASELINE_CURRENT_487ca5e.md`, not rebuilt; my budget went to F1 rather than to a set already fixed by two prior units).

Not touched: no code fix, no cut, no tag, no version. `wt-p3001` HEAD aa11c14, porcelain EMPTY, 0/0 vs origin, before and after. Probe worktree `wt-p3133` carries the probe file and is detached; the only surviving copies are the log and `P31-133_F1_PROBE_test.go.txt` beside this artefact.
