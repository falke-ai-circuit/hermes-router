```
unit: P32-03
owner: reviewer
sha: ffe3a017c1e71969e62c53012ece830582a71c90
suite: git rev-parse/log/show exit 0; grep json:"server" -> 6 exit 0; grep Contains(.*"/ws") -> 5 exit 0; grep json:"servers" -> 1 exit 0; grep '"servers"' -> 2 (design claims 3) exit 0; grep -i revoke internal/agent -> 0 exit 0; grep -c AgentSec cmd/probe/config.go -> 0 exit 0; code reads at ffe3a01 exit 0
reviewed_by: reviewer
verdict: FIX-FIRST
verdict_sha_of_head: ffe3a017c1e71969e62c53012ece830582a71c90
open: F1 §2.4 drop-site code block hops after a latched policy refusal (incl. FORWARD_AGENT_REVOKED); F2 policyRefusalLine does not classify PEER_ADMITTED_DENIED frames; F3 dual's process-wide `unsupported` flag leaks a pin failure onto later candidates; F4-F7 text/count corrections
```

# P32-03 — adversarial DESIGN GATE: P32-02 multi-server client fallback (before any code)

VERDICT FIX-FIRST /opt/data/tmp/probe123/P32/P32-02_DESIGN.md ffe3a017c1e71969e62c53012ece830582a71c90 G1 fail, G2 fail, G3 fail, G4 pass, G5 pass w/ F6, G6 4/6 match, G7 pass w/ F6, G8 pass, G9 pass w/ F7, G10 pass.

Reviewed artefact: `.workflow/architect/P32-02_DESIGN.md` at `ffe3a01` = `/opt/data/tmp/probe123/P32/P32-02_DESIGN.md`,
847 lines, 57809 B, sha256 `933ec8231f1c978875759f4706f9d7ef0ec33d6e09e7008ba854fc556f33fb1f` (both copies).
Repo `/opt/data/workspace-operative/probe`, branch `main`, HEAD `ffe3a017c1e71969e62c53012ece830582a71c90`, tree clean.
`git show --stat ffe3a01` = one file, 847 insertions (the design only; code at ffe3a01 == code at a342b9a).

RECIPIENT EXPERIENCE: I opened the design's cited code at ffe3a01 (agent.go:540-663, 950-1019, 2044-2172,
admission_refusal.go, agent_sec.go:190-207/272-331/380-500/640-702, relay.go:360-412/660-745,
forward_policy.go:70-80/982-1060, server_ws.go:470-492, relay_ws.go:1340-1385, sensors/status/builder),
ran the §7 premise greps, and read every §6 row against its line.

SHAPE none — design only; no code added.

## Gate 1 — fallback as revocation escape: FAIL (F1)

The design makes two claims that the code block in §2.4 does not implement.

- Design §2.3 (lines 209-213): "a policy refusal on candidate *i* **ends the walk at candidate i**: the
  candidate index does not advance".
- Design §2.2 (lines 201-204) defines `func (a *Agent) advanceOnFailure(refused bool, err error) bool` and
  says it is "called at exactly two places in `runOutbound`". Grep of the document: `advanceOnFailure`
  occurs at :201, :204, :281, :313 only — it is **never called in the §2.4 walk**.

§2.4 drop site, as written (design lines 242-251):

```
if refused, terminal := a.takePolicyRefused(); refused { /* :632-648 UNCHANGED, never advances */ }
if a.cfg.CanaryMode { /* unchanged :652-655 */ }
log.Printf("Disconnected, reconnecting...")              // unchanged :656
if len(order) > 1 && a.cfg.FailoverRevocation != FailoverStrict {
    next := (i + 1) % len(order)
    a.emitHop(i, next, errors.New("session dropped (transport)"))
    i = next
    a.setActiveURL(order[i].URL)
}
```

At ffe3a01 the "unchanged" block `agent.go:632-648` waits and **falls through** (no `continue`; the loop
ends at :662 and re-dials the same URL). The design's §2.4 inserts the hop block after `:656` with **no
`refused` guard and no `continue`**, so as written a latched `FORWARD_AGENT_REVOKED` refusal
(`forward_policy.go:75`, latched at `agent.go:1011-1019`, `policyRefusalLine` at :972-978) sleeps, then
hops to candidate i+1 — the exact revocation escape the gate asks about, and the clause-2 rule
(policy refusal never advances) broken by the walk's own code.

Predicate wiring proof: `policyRefusalLine` (agent.go:957-979) → latch `policyRefused` (:1011-1019) →
`takePolicyRefused` (:986-994) → the design's refused branch. Nothing in the block sets a flag or
`continue`s. Fix is one guard (call `advanceOnFailure(refused, …)` at the drop site, or `continue` inside
the refused branch, mirroring the "never advances" comment).

## Gate 2 — pin downgrade / MITM: FAIL (F3)

`unsupported` is per-process state, not per-candidate. At ffe3a01 `secClientState.unsupported` is an
Agent field (`agent_sec.go:200-204`: "stops this process offering again") read at `agent_sec.go:653`
(`skip := st.unsupported`) and set at `:678` / `:697` in `openSealed`, including the `dual` arm for a
named refusal (`:696-700`).

Design §3.1 (lines 281-283) says: "In `dual` the existing 'record unsupported, reconnect plaintext'
behaviour (agent_sec.go:690-702) applies to that candidate only; the next candidate is never dialled from
that branch." That is false as a property of the design: a pin failure on candidate i in `dual` sets
`unsupported = true` for the process; when the walk later advances (a transport drop at i, or the
reconnect after the plaintext fallback) candidate i+1's dial runs `openSealed` → `skip=true` → `dual`
returns `(nil, nil)` → plaintext registration on i+1 **without ever offering sealed or checking its
pinned pin**. The design must scope the flag per candidate (or clear it on a hop) and say so in §3.1/§2.4.

Rule 2g (all-pinned or all-unpinned) is present at design :100-101 and does block a mixed list; 2e
(:95-96) rejects `agent_sec_server_pin` next to `servers[]`; 2d (:92-94) rejects same-url-different-pin —
those parts pass. `serverPin()` (agent_sec.go:278-295) reading `a.activeTarget().Pin` is coherent.

## Gate 3 — refusal treated as transport: FAIL (F1 + F2)

§2.1 sites checked at ffe3a01, all four say what the design says:

- `isUnauthorizedDialErr` at agent.go:2156, consumed :544-562, `authRefusalMaxAttempts = 5` at :41 — yes.
- `policyRefusalLine` at :957-979, `IsTerminalRefusalCode` at :964, `IsForwardRefusalCode` at :972,
  latch :1011-1019, consumed :632-648 — yes.
- `openSealed` agent_sec.go:647-702, codes :309-312 and :487-494, `require` return at agent.go:614,
  `dual` plaintext at agent_sec.go:690-702 — yes.
- `relay.go:393-396` `*ForwardRefusal` → `handleRefusal` + `return`, other errors `continue` — yes.

Breaks:

- **F1** (above): latched refusals advance at the drop site.
- **F2**: the "closed table" row `refusal frame (policyRefusalLine ok) | policy` (design line 194) is
  only as wide as `policyRefusalLine`, which recognises `E2E_*` / `AGENT_ROUTE_ID_MISMATCH`
  (`protocol/admission_refusal.go:110-112`) and `FORWARD_*` (`:90-92`). The server sends
  `PEER_ADMITTED_DENIED` (`protocol/admission_refusal.go:39`, alias `server/agent_sec.go:120`) to an agent
  as an error envelope on a relayed channel refusal: `server/relay_ws.go:1369` → `forward_policy.go:1007-1014`
  → `relay.go:697-702` (`{"type":"error","error":{"code":code,…}}`). `policyRefusalLine` returns
  `("", false)` for that code → no latch → the drop is seen as transport → the walk hops. The design
  classifies refusals by "is policyRefusalLine ok", so this refusal is classified transport by omission.
  Fix: in §2.1/§2.2 add the wire-code predicate (any `PEER_*`/`FORWARD_*`/`E2E_*` refusal code) or name
  `PEER_ADMITTED_DENIED` explicitly and add it to the TestP32_02 cells.

## Gate 4 — silent hop: PASS

Both hop sites in §2.4 call `a.emitHop(...)` (lines 231 and 248); §5 (design :349-385) names the single
line, field order, `hop` counter, `agent` identity, `from/to_index`, `from/to`, `trigger=transport`,
`attempts`, `revocation_state=unconfirmed`, `err`; tests `TestP32_05_HopTelemetryEmitted`,
`TestP32_05_NoHopLineForSingleTarget`, `TestP32_05_SameIdentityAcrossHop` are named and the regex asserted
is the documented one. `len(order)==1` guard present. No silent path found (conditional on F1 being fixed:
the drop-site hop must not fire for refusals).

## Gate 5 — landing sites: PASS, one contradiction (F6)

All 33 A rows and 13 B rows are present (§6 A1-A33, B1-B13; counted). Sample reads at ffe3a01:
A21 config.go:54 ✓; A25 main.go:141,148 ✓; A26 :284,291 ✓; A27 :383 ✓; A28 :408-411 ✓; A29 :415 ✓;
A30 :422 ✓; A31 config.go:280 ✓ (gate at :279); A32 :295 ✓; A33 :343 ✓; B1 connect.go:55 ✓; B2 :222 ✓;
B3 probe-client:167 ✓; B4 :444 ✓; B5 :125 ✓; B6 agent.go:250 ✓; B7 agent_sec.go:278-295 ✓;
B8 :309-312 ✓; B9 :487-494 ✓; B10 spot-checked :114/:326 ✓; B11 builder.go:380-407 ✓; B12 ✓;
B13 config.go:53-74 ✓.

**F6** — internal contradiction on main.go:409-411: §1.3 step 2 (design :116-117) says the legacy `/ws`
`if` at "main.go:409-411 still runs first, unchanged", and D-2 (:744-745) says "the four legacy ones are
untouched so their diff is zero"; §6 A28 (:425) says main.go:408-411 is "replaced by
`agent.ResolveTargets(c.Server, "", c.Servers)`". Pick one (behaviour is the same either way, the text
must not say both).

## Gate 6 — counts: 4/4 gate premises match; two secondary premises wrong (F4, F5)

At ffe3a01:

```
grep -rn 'json:"server"'  --include=*.go cmd internal | grep -v _test | wc -l   → 6   (matches)
grep -rn 'Contains(.*"/ws")' --include=*.go cmd internal | grep -v _test | wc -l → 5   (matches)
grep -rn 'json:"servers"' --include=*.go cmd internal | grep -v _test | wc -l    → 1 (internal/server/servers.go:246)
grep -rn -i 'revoke' internal/agent --include=*.go | grep -v _test | wc -l       → 0
```

**F4** — design §7.1 line 475 and §15 line 834 claim `grep -rn '"servers"' --include=*.go cmd internal |
grep -v _test` → **3** hits. Actual: **2** (`internal/server/servers.go:246`, `internal/server/openapi.go:541`).
**F5** — design §7.4 line 548 claims `grep -n 'frameRevocation ' internal/server/revoke_propagation.go`
→ "104-ish". Actual: **line 94** (`frameRevocation = "revocation"`).

## Gate 7 — clause 1 back-compat: PASS (with F6)

§1.3 (design :112-126) names the exact path (Load → Resolve → `New()` folding → `runOutbound` one-candidate
guards); §9 (design :671-719) gives the byte-identical old config, the drop-and-restart script, and
greps asserting no `[failover]`/`Connect candidates:` lines and the old timing. Verified the guards it
cites exist: `New` at agent.go:460, `len==1` guard in §2.4, existing refusal branches at :544-562 /
:632-648. The F6 contradiction does not change behaviour.

## Gate 8 — supervisor 1006 storm: PASS (fenced, no cause asserted)

Header open line (:8) and §8 (:615-667) say UNPROVEN, name no cause; D-8 (:763-764) keeps the E2E default
unchanged; §14 item 1 (:814) repeats UNPROVEN. The decision table (design :656-663) is conditional
("if/cell moves M1"). No sentence asserts a cause or cites one as root cause.

## Gate 9 — supervisor copies collapse: PASS (with F7)

§1.4 (:128-158) defines ONE `connectModePayload` used by both wrappers and the factory; the wrappers
(:141-146, :284-289 at ffe3a01) have no `e2e_enabled`, the new type carries `E2EEnabled *bool` and the
design says it is "carried, NOT defaulted here (A30 unchanged)" — so the wrapper path's default-ON
behaviour (main.go:422 `resolveE2EEnabled(true, c.E2EEnabled)`) is unchanged. Coherent.

**F7** — design :157-158 claims a future second struct copy "fails that test" (`TestP32_06_SupervisorPayloadRoundTrip`).
The test marshals and decodes the same type, so it cannot detect a copy elsewhere (e.g. in main.go);
only the `grep -c 'connectModePayload' cmd/probe/main.go ≥ 4` acceptance is a real guard. Reword.

## Gate 10 — falsifying cells: PASS

Each clause 1-6 has a runnable cell in §7.1-§7.6 (§8/§9 for 8/9); premise commands exist and were re-run
above; acceptance test names are declared new files (`internal/agent/p32_failover_test.go`,
`internal/agent/targets.go` absent at ffe3a01 as expected for a design). Cells map clause 4 to
TestP32_04_*, clause 5 to TestP32_05_*, clause 3 to TestP32_03_*, clause 2 to TestP32_02_*, clause 1 to
TestP32_01_*.

## Findings

- **F1 (blocking, Gates 1+3)** — design §2.4 lines 243-251: hop block runs after the latched-refusal
  branch with no `refused` guard/`continue`; `advanceOnFailure` (§2.2 :204, "called at exactly two places")
  is never called in the walk. A `FORWARD_AGENT_REVOKED` refusal falls through to the hop. Fix: call
  `advanceOnFailure(refused, …)` at the drop site (or `continue` in the refused branch) and re-state
  that the walk's two hop sites are both gated by it.
- **F2 (blocking, Gate 3)** — design §2.2 line 194 / §2.1: `policyRefusalLine` (agent.go:957-979) does
  not recognise `PEER_ADMITTED_DENIED` (sent to an agent on a relayed refusal: server/relay_ws.go:1369 →
  forward_policy.go:1007-1014 → relay.go:697-702); such a refusal is classified transport and the walk
  hops. Fix: widen the predicate to the refusal-code families (or name the code) and add a TestP32_02
  cell for it.
- **F3 (blocking, Gate 2)** — design §3.1 lines 281-283: `unsupported` is process-wide
  (agent_sec.go:200-204, 653, 678, 697); a `dual` pin refusal on candidate i disables the sealed offer
  for candidate i+1 after a later hop. Fix: make the flag per-candidate / clear on hop, and say so.
- **F4** — §7.1 :475 and §15 :834: `grep '"servers"'` non-test = 2 hits, not 3 (servers.go:246,
  openapi.go:541).
- **F5** — §7.4 :548: `frameRevocation` at revoke_propagation.go:94, not "104-ish".
- **F6** — §1.3 :116-117 and D-2 :744-745 say main.go:409-411 is untouched; A28 :425 says it is replaced.
  Make them agree.
- **F7** — §1.4 :157-158: the round-trip test cannot fail on a second struct copy elsewhere; only the
  grep acceptance guards it. Reword.

Verdict FIX-FIRST: F1-F3 are blocking; F4-F7 are text/count corrections. No code was changed; no product
commit was made by this review.
