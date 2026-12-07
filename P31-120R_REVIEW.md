# P31-120R — second-party review of the legacy-key counter

VERDICT FIX-FIRST /opt/data/tmp/probe123/P31/P31-120R_REVIEW.md acb01e77e1feaacb494b24dcd88d4c7615a4e712 suite: TestP3120_* 12/12 PASS; internal/server full: HEAD 12 FAIL, BASE 12 FAIL (sets differ, see R2/F4)

| field | value |
|---|---|
| unit | P31-120R (review of P31-120) |
| reviewed_by | reviewer (second party; author was coder) |
| verdict | **FIX-FIRST** — 4 blocking findings, 1 carried risk |
| verdict_sha_of_head | `acb01e77e1feaacb494b24dcd88d4c7615a4e712` |
| subject artefact | `/opt/data/tmp/probe123/P31/P31-120_LEGACY_KEY_COUNTER.md` |
| repo | `/opt/data/tmp/probe123/wt-p3001` · branch `p30-01/topology-identity` |
| commit judged | `acb01e7` (parent `9de8971`) · diff 5 files +569/−1 |
| probes | `/opt/data/tmp/probe123/P31/p3120r_probes/` (3 files, scratch worktree `p3120mut` at `acb01e7`) |
| suite logs | `/opt/data/tmp/probe123/P31/p3120r_head_full.log`, `p3120r_base_full.log` |

SHAPE parallel `internal/server/server_token.go:isValidToken` ↔ `internal/server/legacy_key.go:classifyPresentedCredential` — the classifier re-walks the same three token sets (`s.token`, `s.tokens`, `s.rotatedTokens`) that `isValidToken` already walks, because `isValidToken` returns only a bool. That parallel walk is not cosmetic: it is the root of F1, where the two mechanisms answer differently about the same credential class.

---

## R1 — does it count the right fact? **FAIL**

One counter, two mechanisms, and they disagree about one credential class during the window the gate is read in.

Measured (probe P4, `p3120r_probe2_test.go`, real sockets through the real arrival path, `srv.SetExtraTokens([]string{"old-fleet-token"})`):

```
PROBE P4: direct_class="fleet-shared" after_direct=1 relay_scope="per-node" total=1
```

A direct agent presenting the rollover extra is classified `fleet-shared` and counted (`legacy_key.go:103-107` walks `s.tokens`). A relayed agent presenting **the same extra** is recorded `per-node` by `bindRelayIdentity` (`relay_identity.go:219-226`: `scope := CredentialScopePerNode`, narrowed to shared only when `secret == "" || secret == s.token`) and is **not** counted. Two live agents on one fleet-wide shared value read 1.

This is not the disconnected-agent blind spot the artefact declares. It is a live agent, on the fleet key, reading zero — the direction that authorises decommission.

Double-count side, measured (probe P2, `TestP3120R_OneAgentTwoRowsCountsTwice`):

```
PROBE P2: rows_for_one_agent=2 counter=2
```

The walk is over registry rows (`legacy_key.go:210`), so the number is a *transport* count, not an agent count. That direction is conservative — an over-count delays decommission, it cannot strand anyone — so I record it as a naming defect, not a blocker: the field's own comment at `seccounters.go:169` says "how many registered agents", and the header at `legacy_key.go:13-15` says "an agent is on the legacy key when the credential that admitted its live transport...". Those are two different populations and only one of them is served.

Not a proxy: confirmed. `pin_source` is not read by `agentsOnLegacyKey` (grep of the derivation, `legacy_key.go:173-223`, touches `legacyKeys`, `s.conns`, `relayIdentities`, `registry.ListAgents` only).

## R2 — can a cell go red? **FAIL** (the P31-25A defect class, again)

Cells that bite, measured as mutants that red them (worktree `p3120mut`, each reverted):

| mutant | result |
|---|---|
| classifier returns `per-agent` for the primary token | C1, C2a, C2b **RED** |
| `per-agent` counted as legacy | C2a, C4 **RED** |
| relayed branch dead (`scopes==` never matches) | relayed cell **RED** |
| `forgetAgentCredential` call removed (`server_ws.go:674`) | C2b, C2a **RED** |
| handler serves a second computation (`settings_api.go:165`) | C1, relayed **RED** |
| `secBlockKeyCount` not bumped (21) | `TestP3114A_NoSecretInSecBlock` **RED** |

Cells that **stayed green under a mutation of the guard they exist to protect** — 5 of them:

| mutant | result | guard it leaves unpinned |
|---|---|---|
| `s.tokens` rollover branch deleted (`legacy_key.go:103-107`) | all green | the extras half of "fleet-shared" |
| relayed scope guard removed — every relayed agent counts (`legacy_key.go:213`) | all green | the `== CredentialScopeShared` conjunct |
| `CredScopeOther` counted as legacy (`legacy_key.go:218`) | all green | "unknown therefore innocent" |
| `CredScopeOther` returned as `fleet-shared` (`legacy_key.go:120`) | all green | the unattributable class |
| forwarded-arrival seat removed (`server_ws.go:563`) | all green | the dual-registered population |

The relayed-scope mutant is the exact shape P31-25A failed on: a live guard with no cell that reds when it is deleted. The counter's most load-bearing semantics — *which* scope, *which* class, *which* registration seat — are decorative by the project's own standard.

Per-cell red conditions, stated against the product (what change turns green→red):

- **C1** — classifier stops returning `fleet-shared` for `s.token`, or the count stops incrementing on that class. Both red. Real.
- **C2a** — the per-agent class is counted, or the record survives a reconnect with a stale class. Red. Real (this is the strongest cell in the set).
- **C2b** — `forgetAgentCredential` is dropped, or the walk stops requiring a live transport. Red. Real but weak, as the artefact itself says.
- **C3** — the served leaf is computed anywhere but `SecCounters()`. Red. Real.
- **C4** — the `CredScopeOther`/unrecorded class is counted. **Green** — the negative control does not catch the class it is closest to.
- **relayed** — the scope conjunct or the whole branch is removed. **Green for the conjunct**; only deletion of the entire branch reds. Half-pinned.

## R3 — the blind spot, taken seriously: **PARTLY**

The declared gap is real and it is stated in the product, not only in the note: `legacy_key.go:41-49` says zero means "no live agent is authenticating on the fleet key", not "nobody in the fleet holds it", and the artefact's Open item repeats it. Whoever runs P31-15 cannot read `0` without meeting the sentence. On that axis: satisfied.

The gap is **understated**, and that is load-bearing. A decommission authorised by this counter can strand an agent two ways, and only one of them is declared:

1. **Declared** — the agent was offline at measurement. `P31-03:469` says removing the shared path while a single legacy agent exists bricks it with the 5×401 typed exit, a console-recovery. The artefact names this. Loud enough.
2. **Undeclared** — the agent was *live and relayed on a fleet-wide rollover extra* at measurement, and still read zero (R1/P4). This is a live agent made invisible by the mechanism split, not by disconnection. The artefact's own sentence — "no LIVE agent is authenticating on the fleet key" — is **false** in that state, and the note's authority is exactly what would stop a P31-15 runner from looking further.

Rowless-live-socket risk, carried (F5): the walk is over registry rows, so a live transport with no row counts 0. I measured the mechanism directly (`TestP3120R_LiveSocketWithoutRowIsInvisible`: `conn_live=true recorded_class="fleet-shared" counter=0`), but I did **not** settle whether a production path reaches that state — `handleV1DeleteAgent` refuses with `AGENT_CONNECTED` while connected (`api_v1.go:663`), and `refuseTeardownForwardedAgent` (`forward_toggle.go:106-116`) removes the row while the arrival's own registration may or may not follow. I am not claiming reachability I did not measure.

## R4 — no second truth: **PASS**

- `SecCounters()` computes it on every read: `seccounters.go:273`, `AgentsOnLegacyKey: s.agentsOnLegacyKey()`. No cached copy, no field in `secCounters` (which the `atomic.Int64`-only structural cell pins).
- One endpoint: `settings_api.go:165` `p.Sec = s.SecCounters()`. Grep of the leaf across the product tree (`--include=*.go`, non-test) returns exactly two files, `seccounters.go` and `legacy_key.go` — no route, handler or second accessor.
- Constant walk: `3+5+4+4+3+1+1` = 21 → `+1` = 22. The `+1` is a scalar leaf, not a per-entity array; `TestP3114A_NoSecretInSecBlock` walks the served JSON and asserts the count, and reds if the constant is not bumped (measured, 21 vs 22 leaves). Not a loosened guard: the array/`per-entity` arm of the same cell is untouched.

## R5 — refused self-certification: **PASS on the version briefed; provenance broke during review**

The version the brief pinned (`c5d0acf87f65…`, 194 lines, 10886 B, mtime 18:40) carried `reviewed_by | **none** — implementer self-measured; no second-party review of this artefact has run` at line 11, and its Open item 1 repeated it. The `verdict | PASS` in that header was the author's own measurement claim, explicitly not a review claim. Nothing in it asserted a review that did not happen. Satisfied.

The file then changed under me: at 19:05 it was rewritten to 152 lines / 8296 B, sha256 `77def93b23a32b510ca80738a207a4082bf85eee549e378cc8270ff35fb3b62c`. The rewritten version has **no metadata header at all** — `reviewed_by`, `verdict` and `verdict_sha_of_head` are gone. That is F4 below: the brief's pin no longer identifies the artefact on disk, and the refusal-to-self-certify that was explicit is now an omission.

## Suite — what I ran, what I did not

Ran at HEAD (`acb01e7`) and at BASE (`9de8971`, worktree `p3120base`), Go `1.23.12` per the Makefile's pinned `GOCMD`:

- `TestP3120_` — 12/12 PASS at HEAD, including the 5 counter cells and the pre-existing revoke/deny cells that share the prefix.
- The 5 counter cells under `-race` — ok, no WARNING.
- The 5 cells under 5 reverting mutants + 6 guard mutants — table in R2.
- Full `internal/server`, both trees to completion: **HEAD 12 FAIL / 419.7s**, **BASE 12 FAIL / 433.0s**.

I did **not** reproduce the artefact's counts (it claims base 11 FAIL, HEAD 15 then 13). My runs give 12/12 with **different sets**: HEAD's twelfth is `TestP3176_MismatchedNameRefusedBeforeRecord`, BASE's is `TestP3151_V0FloorStillCarriesFleetKey`. Both pass in isolation at both trees (measured: `ok 3.334s`, `ok 0.362s` / `ok 0.346s`), so both are full-package-load flakes. The artefact's attribution of the 13-name set to "identical at both trees" is therefore not what I measured, and it does not name `TestP3151`. Bookkeeping, not the counter — but the artefact's suite table is the part a later unit would cite.

## Findings

**F1 (blocking, R1).** `internal/server/legacy_key.go:213` counts a relayed agent on `rec.TokenFPScope == CredentialScopeShared`, but `internal/server/relay_identity.go:219-226` labels every presented credential that is not `s.token` as `per-node` — including the rollover extras that `legacy_key.go:103-107` counts as fleet-shared. Measured: direct-on-extra → 1, relayed-on-same-extra → 0. Required: one classifier for the class of a presented credential, used by both transports, or `bindRelayIdentity` must recognise a presented extra as a fleet-wide value (it is: `SetExtraTokens` is the documented rollover path, `server_token.go:112-116`). A cell must red on the current asymmetry.

**F2 (blocking, R2).** Four guards in the derivation and one registration seat are unpinned; each survives its own deletion with the whole five-cell suite green: `legacy_key.go:103-107` (extras branch), `:213` (relayed scope conjunct), `:120` (other-class return), `:218` (unrecorded/other counted), `server_ws.go:563` (forwarded-arrival seat). Required: one cell per guard, verified to red on a *weakening* not just a deletion — the standard P31-118RG set for this repo.

**F3 (blocking, R3).** The declared blind spot is true but incomplete: the artefact's sentence "no live agent is authenticating on the fleet key" is falsified by F1's state. Required: the Open item must name the relayed-on-extra case alongside the offline case, or F1 must close it. As written, a P31-15 runner reading `0` is told the live population has been counted, and it has not.

**F4 (blocking, R5/provenance).** The subject artefact no longer matches the brief's pin: `c5d0acf87f65…` (194 lines) → `77def93b…` (152 lines), with the `reviewed_by`/`verdict`/`verdict_sha_of_head` header and both citations I checked (`relay_identity.go:202-438`, `server_ws.go:147-189`) deleted. Its suite table claims counts I could not reproduce (11/15/13 vs measured 12/12) and omits the `TestP3151` flake. Required: re-file the artefact with the header restored, the measured counts, and a sha that identifies what is on disk.

**F5 (carried, not blocking).** The walk is over registry rows (`legacy_key.go:210`), not live transports, so a live socket whose row is gone reads 0 (measured: `conn_live=true counter=0`). I did not establish that a production path reaches it; `api_v1.go:663` refuses delete-while-connected. Required: either walk the conn map, or pin the state as unreachable with a cell that reds if a row-removal path lets a live socket keep serving.

## What I did not do

No product byte written: `wt-p3001` porcelain empty at `acb01e7` before and after; all mutants and probes ran in `p3120mut` (a detached worktree at `acb01e7`) and `p3120base` (detached at `9de8971`). I did not read the source of `ForwardAgent` to settle the post-open-refusal ordering behind F5. I did not re-derive the P31-14A surface's existing five counters.

## Nemesis gate

- Hostile: "the number is two numbers" → measured, P4, F1 survives.
- Hostile: "the cells are decoration" → 5 survivors under mutation, F2 survives.
- Hostile: "0 authorises a strand" → F1's state is live-and-zero, F3 survives; the offline case is properly declared.
- Recipient POV: the P31-15 runner reads one integer from `GET /api/v1/settings`. They get the artefact's sentence, which is false in the rollover window. They do not get F1's state, and nothing in the response distinguishes 0-with-a-live-relayed-agent from 0.
- Drift: request (make P31-15's gate measurable) → delivered (measurable, one accessor, no second endpoint). Implementation drift: the request was "count agents on the shared fleet key"; the delivery counts *direct-transport classes plus relay-record scopes*, which is a different predicate wearing the request's name — that is F1, not a scope change I am inventing.
- Verification drift: the artefact's mutation table (3 mutants) reads as pin coverage; 5 guards survive. The table measured the branch, not the guard.
