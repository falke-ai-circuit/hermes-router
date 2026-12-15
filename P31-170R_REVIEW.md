# P31-170R — did the producer fixes remove the reds, or move them again?

```
unit: P31-170R review
owner: reviewer
sha: b19a3952
suite: R1 PASS (4/4 exits 0, counts identical to claim) · R2 PASS (both waits are the asserted state; 093eaf9 still log-line-shaped, cannot pass by output order) · R3 PASS (test list 1260 == 1260, 0 added skips, 3 bounds widened, 1 product-path sleep) · R4 PASS (main 4b253f6: 93 pass / 0 fail at -count=3) · R5 DONE (record repair) · R6 PASS (merge yes; P32 may start)
reviewed_by: reviewer
verdict: PASS
verdict_sha_of_head: b19a3952fa21226fe0b273360040a605a052d9aa
open: F1 the artefact's C3 heading claims "no sleeps added to product paths" and its own diff adds one (peers.go:577, bounded 15s) — disclosed in P-4, false in C3; F2 three P1512 bounds widened 3s->5s/30s/30s (failure latency only, no discriminated state lost); F3 093eaf9 is still a log-line wait (string coupling), though not order-spoofable
```

Reviewed artefact: `/opt/data/tmp/probe123/P31/P31-170_LAND.md`; subject commit
`b19a3952fa21226fe0b273360040a605a052d9aa` on branch `p31-170` (parent `4b253f6`, base
`origin/main` = `4b253f6`, `ecbb798` is an ancestor of it — `git merge-base --is-ancestor
ecbb798 4b253f6` exit 0). Branch is NOT merged (`origin/p31-170` = b19a395 after `git fetch`).

RECIPIENT EXPERIENCE: I ran both shapes twice, concurrently, in a clean pinned worktree at
b19a395 (`/opt/data/tmp/probe123/wt/p31-170`, `HEAD b19a3952fa2...`, clean before and after),
counted every number from my own `go test -json`, and separately re-ran the armed P3112/P3123
family at main `4b253f6` in a second worktree. My counts land on the coder's to the cell.

Environment for every run: `GOROOT=/opt/data/sdk/go1.25.0-stock`, `GOFLAGS=-mod=vendor`,
`GOTOOLCHAIN=local`, nproc=6. Raw JSON and exit files: `/opt/data/tmp/probe123/P31/rv170/`
(`r1_pkg3.json`, `r1_all1.json`, `r2_pkg3.json`, `r2_all1.json`, `exits.txt`, `r4_main_family2.json`).

SHAPE reuse internal/server/servers.go:439 `closeInventory` wraps the existing
`serversStore.Close` (servers.go:419, nil-safe); `peers.go:590` `ownsLiveRuntime` reads the
existing `pm.peers[id].stopped` rather than adding a second lifecycle tracker;
`relay_ws.go:151` `startupDone` is closed once by the one registration handler at
relay_ws.go:629. No parallel implementation of an existing contract is introduced.

## R1 — independent re-run at b19a395 — PASS

`go test ./internal/server -count=3 -json -timeout 1800s` and `go test ./... -count=1 -json
-timeout 1800s`, launched together, twice, sequentially (rep1 then rep2).

| rep | shape | exit | top-level cells pass/fail/skip | raw (with subtests) pass/fail/skip |
|---|---|---|---|---|
| 1 | `./internal/server -count=3` | 0 | 2523 / 0 / 9 | 2910 / 0 / 9 |
| 1 | `./... -count=1` | 0 | 1248 / 0 / 12 | 1439 / 0 / 12 |
| 2 | `./internal/server -count=3` | 0 | 2523 / 0 / 9 | 2910 / 0 / 9 |
| 2 | `./... -count=1` | 0 | 1248 / 0 / 12 | 1439 / 0 / 12 |

`exits.txt`: `rep=1 pkg3_exit=0 all1_exit=0` / `rep=2 pkg3_exit=0 all1_exit=0` / `DONE`.
No failing package action, no failing test in any of the four files. Identical counts across reps.

**Reconciliation of the two number sets in the brief.** Both are the same JSON under two
conventions, and both check out:

- Test-carrying events only (artefact C6): pkg3 2523+0+9 = 2532 cells (raw 2910+9 = 2919);
  ./... 1248+0+12 = 1260 cells (raw 1439+12 = 1451).
- All terminal actions including package-level (the brief's "pkg3 2911 pass / 9 skip,
  ./... 1451 pass / 17 skip"): pkg3 adds the 1 package `pass` (2910+1 = **2911**);
  ./... adds 12 package `pass` (1439+12 = **1451**) and 5 package `skip` (12+5 = **17**)
  — a package-level `skip` is a package with no test files. Counted from
  `r1_all1.json`: package-level actions are 12 pass, 5 skip, 17 start.

**Skips are the base's skips, not new ones.** The skipped top-level cells are the same set as
in the pre-fix run (`m/before_*.json`): pkg3 {`TestDownloadURL_LiveCrossProcessProof`,
`TestP3178_AssertionArmDropsBeforeRefusal`, `TestV1_CreateTransfer`} and the same 9 further
cells in ./... (Xvfb/X11 wire cells, `TestP3106PinnedToolchain`). No cell newly skips.

## R2 — the two producer fixes at the cause — PASS

**093eaf9** (`p31122_seal_refusal_test.go:204,220,281,299`; `p31122s_l3_refusal_test.go:142,254`).
Signal waited on, per cell:
- direct/relayed FORWARD_AGENT_REVOKED: a single line containing both `RefusalAgentRevoked`
  and `"[policy] admission refused"`;
- keyless/l3 E2E_KEY_REQUIRED: a single line containing both `"E2E_KEY_REQUIRED"` and
  `"[policy] terminal refusal"`.

Is it the real condition? The assertion underneath is the same string, and that string is
producible by one function only: `internal/agent/agent.go:942` `policyRefusalLine`
(`:954` / `:962` emit the two prefixes, `:984` logs it). The server's own refusal lines
(`relay_ws.go:767,1112,1163`; `agent_sec.go:651`) carry `REFUSED: <code>` with **no**
`[policy] ` prefix, and grep over non-test code finds the two prefixes only at agent.go:954
and :962. So no ordering of server output can satisfy the wait; the prefix requires the
agent to have decrypted, decoded and classified a refusal envelope with that code.

Is it a proxy? Yes, in the narrow sense: it reads a log buffer rather than in-memory state.
Cost: it couples the wait to the operator-line wording; a wording change makes the wait fail
loudly (`p2108WaitFor` is `t.Fatalf` on timeout, p2108_chain_test.go:87-97), never silently
pass. Two residual notes: the sink is the process-wide `log.SetOutput` (p3133CaptureLog),
safe here because the package has zero `t.Parallel()` calls; and the `-count=3` iteration gets
a fresh sink per run. The wait is at least as strong as the assertion that follows it (the
assertion checks the prefix only; the wait also demands the code on the same line).

**b19a395** (`p3110_agent_sec_test.go:663`). Signal: `!p3120AgentActive(srv, peer.id)` — the
exact predicate the final assertion tests, read from the registry in memory
(`p3120_relayed_deny_test.go:44`, `rec.Status == "active"`; the row is flipped to `"inactive"`
by `Registry.Unregister`, registry.go:311). Real condition, not a proxy, and it cannot be
satisfied by output order. It is placed before the reconnect, so the final
`if p3120AgentActive(...)` can only see a row the reconnect created. It weakens nothing: a
stale ACTIVE row now fails as the 5s wait timeout instead of the assertion message — a
diagnostic change, not a correctness one.

## R3 — nothing weakened — PASS with findings

**Test list identical.** `git grep "^func Test"` at 4b253f6 and at b19a395: 1260 test
functions each, `diff` empty — no cell added, removed or renamed.
**Added skips: none** (`git diff 4b253f6..b19a395 | grep '^+.*t\.Skip'` → no match), and the
skip set of my rep1/rep2 equals the base's.

Changed cells and rigs (all 12 files, 271 insertions):

| file | change |
|---|---|
| `p1512_lockorder_test.go:118` | `stallAfter` 3s → 5s (deadlock watchdog) |
| `p1512_lockorder_test.go:196,221` | `probeBound` / `probeBound2` 3s → **30s** |
| `p31122_seal_refusal_test.go` | wait predicate on 2 cells (093eaf9) |
| `p31122s_l3_refusal_test.go` | wait predicate on 2 cells (093eaf9) |
| `p3110_agent_sec_test.go:663` | added wait before the reconnect (b19a395) |
| `p3144_ctr_forward_test.go` | link wait now also requires `startupDone` (new) |
| `p2835_forward_persist_test.go`, `api_v1_test.go` | teardown gains `srv.closeInventory()` |
| `p1702_peers_test.go` | upstream gets `t.Setenv(PROBE_SERVERS_DB, <TempDir>)`; `up.registry.Stop()` + `up.closeInventory()`; gofmt |
| product: `atomic_write.go:60`, `servers.go:439,572`, `relay_ws.go:151,548,629`, `peers.go:558-577` | unique `.tmp-<hex>`, `closeInventory`, pid-scoped fallback path, `startupDone`, bounded bind retry |

**The three widened bounds.** `stallAfter` 3s→5s and the two 3s→30s probes keep the same
failure condition: a parked half-cycle never resumes, so the loop still ends in `t.Fatalf` at
the bound. What changes is only how long a *real* regression takes to fail (up to 30s per
phase, 60s in the worst case). One honest limit: a regression that *releases* `channelsMu`
after the 2s relayMu hold was already observable at 3s — the bound was never the discriminator
for a bounded hold, only for a parked one; the widening does not change that either way. The
lock order itself was fixed at `60c5950` (P15-12), not in this diff; the 3s→30s edit does not
soften it.

**One sleep added in a product path.** `peers.go:577` `time.Sleep(backoff)` inside
`attachRelay`'s bind retry: 20ms doubling to 500ms, bounded by `bindWindow = 15s`, stopping
when `!pm.ownsLiveRuntime(id)` (peers.go:590). It is the fix for a real product defect (a
one-shot bind lost the listener permanently) and is disclosed in the artefact's P-4 — but the
artefact's own C3 heading says "no sleeps added to product paths", which its diff contradicts
(**F1**). The retry cannot make `TestP1702ListenSetBindsSocket` green against a permanently
unbindable port: that cell probes for 10s and the retry gives up at 15s.

## R4 — the landed half still holds — PASS

At main `4b253f6` (worktree `/opt/data/tmp/probe123/wt/main170`, clean),
`go test ./internal/server -run '^TestP3112|^TestP3123' -count=3 -json`: **exit 0**,
31 distinct cells, **93 pass / 0 fail / 0 skip**. The two armed cells:
`TestP3112_PinChangeIsRefusedAndRecorded` 3 pass / 0 fail;
`TestP3123_EnforceRefusesClaimedAgentItDoesNotOwn` 3 pass / 0 fail.
`ecbb798` is an ancestor of `4b253f6`; `origin/main` = `4b253f6` after fetch.

## R5 — record repair (the one edit made to the coder artefact) — DONE

`P31-170_LAND.md` had no `**Commit:**` line (the header carried `sha: b19a395` and the body
only a prose line), so `close_gate.py` failed the close after the card had closed. I added one
line to the body:

    **Commit:** b19a3952fa21226fe0b273360040a605a052d9aa   (now line 14)

Header `sha: b19a395` and `verdict_sha_of_head: b19a395` are both prefixes of that 40-char
sha and agree with it. This edit is a **record repair and changes no verdict**; no other line
of the artefact was touched.

## R6 — the two questions — PASS

1. **Should b19a395 be merged to main?** Yes. At b19a395 I get four concurrent-pair exits of 0
   with counts identical to the claim; at 4b253f6 the armed family is 93/0; the fixes sit at
   the producer, no cell was skipped, renamed or loosened into vacuity.
2. **May P32 start?** Yes — P32 can build on `p31-170` once merged; nothing in this review
   blocks it. (F1 is an artefact wording error to correct, not a code defect.)

## Findings

- **F1** — `P31-170_LAND.md` C3 heading says "no sleeps added to product paths"; the diff adds
  `peers.go:577 time.Sleep(backoff)` (bounded 15s retry). P-4 discloses the retry; the C3
  parenthetical is false as written. Non-blocking.
- **F2** — three P1512 bounds widened (3s→5s, 3s→30s ×2). Failure latency only; the
  discriminating predicate (parked cycle never resumes) is unchanged. Non-blocking.
- **F3** — 093eaf9's wait is a log-line read (`[policy] ` prefix + code on one line). It cannot
  be satisfied by server output order, but it is coupled to the operator-line wording.
  Non-blocking.
- **F4** — the brief's "pkg3 2911 / ./... 1451 pass, 17 skip" counts include package-level
  terminal actions (1 and 12 pass, 5 skip); the artefact's C6 counts test events only. Both
  are correct under their own convention; the two should not be compared cell-for-cell.

## Nemesis — hostile attacks tried

1. *A skipped or renamed cell hides the red.* Test list 1260 == 1260, no `t.Skip` added, skip
   set identical to base, and the reds that were fixed (P1512, P31122S, P3110) are still in
   the 2523 counted pass.
2. *A wait that always returns true.* Both waits were read at source: the 5s p3110 wait is
   `!p3120AgentActive` (the assertion's own predicate, in-memory) and the four policy waits
   require a same-line `[policy] ` prefix that non-test code emits only from
   `policyRefusalLine`. Neither can be satisfied by ordering alone; `p2108WaitFor` fatals.
3. *A loosened bound hides the regression.* Only three bounds moved, all upwards and all in
   P1512; the failure condition (a parked half-cycle) is unreachable by any latency the wider
   bound allows, and the lock order they guard was fixed elsewhere and untouched here.

Drift check: request (did the fixes remove the reds) → implementation (producer fixes in 4
product files) → verification (my own four JSON files at b19a395 + the main-family run at
4b253f6). No request-drift, no implementation-drift, no verification-drift found.
