```
unit: P32-03G
owner: reviewer
sha: 8047964
reviewed_by: reviewer
verdict: FIX-FIRST
verdict_sha_of_head: 8047964
open: F1 — the F2 fix (policyRefusalLine PEER_* branch) is placed after the `if !protocol.IsForwardRefusalCode(...) { return "", false }` guard at agent.go:972-974, so the branch is dead code for PEER_* codes; F1/F3/F4-F7 verified closed
```

# P32-03G — adversarial RE-GATE: P32-02 design at 8047964 (fix of P32-03 F1-F7)

VERDICT FIX-FIRST /opt/data/tmp/probe123/P32/P32-02_DESIGN.md 8047964 1032 lines 75704 B sha256 59ea7c3d57ab7e387bb8611b2b84473bd25f89730d3d2baa1548a87432f8d4d7

Artefact: `.workflow/architect/P32-02_DESIGN.md` (same bytes as /opt/data/tmp copy, sha256 59ea7c3d…).
Repo `/opt/data/workspace-operative/probe` main = `8047964`, clean. `git show --stat 8047964` = 1 file
(.workflow/architect/P32-02_DESIGN.md only; code at 8047964 == code at 9b41435 == a342b9a).
Prior review: P32-03_DESIGN_REVIEW.md (FIX-FIRST, F1-F7). Fix record: P32-03F_CLOSE.md + design §16.

RECIPIENT EXPERIENCE: re-ran every premise command at 8047964 and read the exact code the design patches
(agent.go:541-570, 623-662, 957-979, 1008-1020, agent_sec.go:200-206/652-698, main.go:405-412,
revoke_propagation.go:94, protocol/admission_refusal.go:39-116).

SHAPE none — design only.

## Finding (blocking)

**F1 — the P2 fix cannot fire as specified: the new PEER_* branch is unreachable.**
Design §2.2 P2 (lines 233-241): "`policyRefusalLine` gains the family branch (`agent.go:972-979`, after
the `FORWARD_*` branch; the two existing branches at `:964` and `:972` are untouched byte-for-byte)" with

```go
if protocol.IsRefusalCode(env.Error.Code) {   // PEER_* — a refusal family the latch did not see
    return fmt.Sprintf("[policy] refusal: %s — %s; refused by policy, not a handshake/auth/TLS failure",
        env.Error.Code, env.Error.Message), true
}
```

At 8047964 `agent.go:972-974` is the early return that rejects every non-FORWARD code:

```
972|	if !protocol.IsForwardRefusalCode(env.Error.Code) {
973|		return "", false
974|	}
```

So a `PEER_ADMITTED_DENIED` envelope is rejected at :973 and never reaches a branch placed "after the
`FORWARD_*` branch" (the only position after it is the end of the function). The design's own test
`TestP32_02_PeerAdmittedDeniedDoesNotFailover` (§7.2, lines 619-630) fails on the text as written; F2's
premise stays true and the latch still never sees `PEER_*`.

Second half of the same defect: if the branch is moved before :972 without changing its condition, the
`IsRefusalCode` condition is also true for `FORWARD_*` codes (P1: `IsRefusalCode` = forward || terminal
|| peer) and would shadow the `:972-978` branch, changing the FORWARD_* log line — contradicting "the
two existing branches at `:964` and `:972` are untouched byte-for-byte".

Required fix (one sentence in P2): insert the branch BEFORE the guard at agent.go:972 and branch on
`protocol.IsPeerRefusalCode(env.Error.Code)` (or widen the :972 guard to `IsRefusalCode` — but then the
FORWARD_* log line changes and §1.3's "only deliberate single-target difference" must say so). Either
way the :964 and :972-978 branches keep their byte-identical form and their output.

## F1 (prior gate) — CLOSED

§2.4 at 8047964: HOP SITE 1 (line 299) `if a.advanceOnFailure(false, err)`, HOP SITE 2 (line 318)
`if !refused && a.advanceOnFailure(false, hopErr)`; `refused, terminal := a.takePolicyRefused()` lifted
to :313. Read the whole block (lines 288-325):

- Latched refusal: `refused` true ⇒ `!refused` false ⇒ hop site 2 skipped; the verbatim :632-648 block
  still runs and sleeps (agent.go:635-647), then `Disconnected, reconnecting...` (:656) prints — no
  continue added, single-target log flow unchanged. `terminal` is still consumed by the verbatim block
  (agent.go:638-646).
- Dial failure: `advanceOnFailure(false, err)` ⇒ ClassifyDialFailure(ErrBadHandshake) = policy ⇒ false,
  so a 401 frame does not hop; §2.4 line 294 keeps the `:544-562` rotate/fall-through verbatim.
- Single target: `advanceOnFailure` false at len==1 (design :265, :327-329) ⇒ both sites inert;
  `failStreak % 1 == 0` keeps the old backoff cadence. No continue added in the refused branch.
- No double hop: one hop per iteration; the `failStreak%len(order)` continue only decides whether the
  post-hop sleep is taken (lines 304-308).
- Cells named and present in §7.2: `TestP32_02_RevocationRefusalEndsWalk`,
  `TestP32_02_PolicyRefusalDoesNotFailover` (design :633-638).

## F2 (prior gate) — PREMISE TRUE, classification answer correct, fix text defective (F1 above)

- `grep -rn 'IsPeerRefusalCode\|IsRefusalCode' --include=*.go .` → 0 hits (excluding vendor): the two
  functions do not exist today ✓. `grep -n 'PEER_' internal/protocol/admission_refusal.go` → 39
  (`CodePeerAdmittedDenied`), 51 (`CodePeerSecRequired`), 56 comment — note the §7.2 premise comment
  "only the constant (39)" is imprecise (two constants; no predicate), not material.
- P1 text (design :217-228) is coherent: `IsPeerRefusalCode` = prefix `PEER_`; `IsRefusalCode` = the
  union; `IsTerminalRefusalCode` NOT widened (D-10; agent.go:1015 sets `policyRefusalTerminal` from
  `IsTerminalRefusalCode(env.Error.Code)`, so a PEER_* code latches refused=true and ordinary backoff).
- §2.1 new row (:196) and §2.2 table rows (:254-255) classify `PEER_ADMITTED_DENIED` policy; §2.2 cites
  relay_ws.go:1368-1374 → forward_policy.go:1007-1014 → relay.go:697-703 (checked, correct).
- §14.5 (design :981-984) leaves the 30 s terminal floor as an open question and does NOT weaken the
  gate-3 answer: the latch still sets `policyRefused=true`, so the walk ends regardless of the backoff
  length. D-10 says the same (:914-920).
- Defect: P2 placement/predicate (F1 above).

## F3 (prior gate) — CLOSED

§3.3 (design :373-398): `unsupportedFor map[string]bool` keyed by `activeTarget().URL`, read at
agent_sec.go:652-654, set at :677-679 and :696-698; `refusals` stays process-wide. Premise verified at
8047964: `grep -n 'unsupported bool' internal/agent/agent_sec.go` → 204; `grep -n 'st.unsupported'` →
653 (read), 678, 697 (set). Scoping closes the leak: candidate i's dual refusal sets
unsupportedFor[url_i]; after a hop to candidate i+1, `skip := st.unsupportedFor[url_{i+1}]` is false ⇒
openSealed offers sealed and verifies candidate i+1's own pin. Not clearing on hop is justified and
stated (:393-396). Cell `TestP32_03_DualRefusalDoesNotLeakAcrossCandidates` present in §7.3 (:672-675)
and asserts candidate 1 received `sec_hello` and sealed with its own pin.

## F4-F7 (prior gate) — CLOSED

- F4: `grep -rn '"servers"' --include=*.go cmd internal | grep -v _test | wc -l` → **2**
  (servers.go:246, openapi.go:541). Design §7.1 (:588) and §15 (:993) now say 2 with both hits ✓.
- F5: `grep -n 'frameRevocation ' internal/server/revoke_propagation.go` → **94**; design §7.4 (:689)
  now says 94 (95 = revocation_sync) ✓.
- F6: §1.2 (:107-111), §1.3 step 2 (:121-124), D-2 (:885-889) and A28 (:530) now one statement: THREE
  legacy `/ws` ifs untouched; the fourth (main.go:409-411) replaced. Read main.go:408-411: it is the
  `if url != "" && !strings.Contains(url, "/ws") { ... }` block in the supervisor factory ✓.
- F7: §1.4 acceptance split (:172-180): round trip guards the FIELD SET only; the copy guard is
  `grep -c 'connectModePayload' cmd/probe/main.go` ≥ 4 and `grep -c 'Server: *uc.Client.Server'
  cmd/probe/main.go` → 0 after. Re-ran: `grep -n 'Server: *uc.Client.Server' cmd/probe/main.go` →
  148, 291 (2 today) ✓. §7.6 acceptance lines carry the same two greps (:743-744) ✓.
- §16 finding map (:1018-1030): F1, F3, F4-F7 rows match the text; the F2 row repeats the defective
  P2 placement ("agent.go:972-979") — same finding as F1 above.

## The four original gate questions at this sha

1. fallback-as-revocation-escape — no: hop site 2 is `!refused`-guarded; `FORWARD_AGENT_REVOKED` is a
   `FORWARD_*` code latched at agent.go:1011-1019 (unchanged), so no hop. (Clause 4 still uses the
   explicit degraded state, as designed and previously accepted.)
2. fallback-as-pin-downgrade/MITM — no: `unsupportedFor` is per candidate URL; the pin is
   `activeTarget().Pin`; mixed lists rejected (rules 2e/2g, design :97-103).
3. refusal-treated-as-transport — the classification answer in §2.1/§2.2 is correct for every family,
   but the P2 patch as written does not latch `PEER_*` (F1) — this gate question stays BROKEN until
   the branch is placed before the :972 guard with `IsPeerRefusalCode`.
4. silent hop — every hop calls `emitHop` (lines 301, 320); chip §5 unchanged.

Verdict FIX-FIRST: one blocking finding (F1, the P2 placement/predicate), everything else from P32-03
closed. No design edit; no product code change.
