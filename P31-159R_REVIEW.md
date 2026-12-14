unit: P31-159R review
owner: reviewer
sha: f74743b
suite: go focused TestP31159_Sensor* 4/4 pass | go vet ./... exit 0 | full go test ./... exit 1, 13 pre-existing reds in internal/server (same 13 at 2a5c00b), other 11 pkgs ok | web vitest 64 passed / 9 files
mutation: neutered `if !agent.HasSensor(sensorName)` -> `if false && !agent.HasSensor(sensorName)` 2 RED (RejectsUnknownName, RefusesNamespacedName) | restored 4/4 GREEN
reviewed_by: reviewer
verdict: FIX-FIRST
verdict_sha_of_head: f74743b0682e0f832fd36783d98fa5cab4a8d357
open: F1 client.ts:493-497 still says the server stores a sensor name "with no catalog lookup and no validation" — false at head; F2 the sibling PUT /api/v1/agents/{id}/sensors route stores an unknown name (200, proven) so the enable guard is bypassable.

# P31-159R — independent review of f74743b

Repo: /opt/data/workspace-operative/probe (fetch; origin). Head under test `f74743b` (parent `2a5c00b`).
Worktree (mine, detached): /opt/data/tmp/probe123/wt/rv159 @ f74743b — `git status --porcelain` empty at close,
probe files removed, mutation reverted; nothing pushed by me.

SHAPE reuse internal/agent/agent_sensor.go:Get — `HasSensor` is `_, ok := agentSensors.Get(name)`, no second
registry, no copied list. The new test helper `newSensorTestServer` (p31159_sensor_name_validation_test.go:21)
follows the repo's existing per-family constructor pattern (`newV1TestServer`, api_v1_test.go:21) and adds no
production path.

RECIPIENT EXPERIENCE: ran the shipped handler through the production mux (httptest, token auth) — enable of
`definitely_not_a_sensor` → 400 BAD_REQUEST with the name in the body and the seeded map intact; enable of
`disk_usage` → 200 and the key written; `disk%2Fio` → 400 naming `disk/io`; disable of a stored-but-unknown
name → 200 with an enabled=false tombstone. Plus one probe of my own (below) showing the PUT route still stores
what enable refuses.

| Cell | Method | Observed | Verdict |
|------|--------|----------|---------|
| C1 SCOPE | `git show f74743b --stat --numstat --format=""` and the full diff | 4 files, 222 insertions, 6 deletions: `internal/agent/agent_sensor.go` +11 (HasSensor), `internal/server/p31159_sensor_name_validation_test.go` +181 (new), `internal/server/sensor_assignments.go` +26/-3 (one import, three comment blocks, one guard), `web/src/pages/Sensors.tsx` +4/-3 (one comment). The disable path gains only a comment — `handleV1DisableSensor` body untouched (diff hunk ends at the comment). No peer, relay, sealed-token, or routing file in the diff. Added guard, verbatim: `if !agent.HasSensor(sensorName) {` / `writeErrorDetail(w, http.StatusBadRequest, "BAD_REQUEST",` / `fmt.Sprintf("unknown sensor %q", sensorName),` / `map[string]interface{}{"sensor": sensorName})` / `return` / `}`. | PASS |
| C2 GUARD IS REAL | Read order in `handleV1EnableSensor` (sensor_assignments.go:216-250) and the wrapper (:14-23); compare the check list with the list the agent serves | Order is auth (:217) → nil store check (:220) → **catalog guard (:224-228, returns)** → body read (:230) → `EnableSensor` (:238). Nothing writes before the guard; the only pre-guard calls are `v1CheckAuth` (refusal-only) and a pointer nil test. Probe-backed: a neutered guard turns two cells red (C4), which is only possible if the cells traverse the real path. The catalogue is not a second copy: `HasSensor` reads the same package-global `agentSensors` map that `(*sensorRegistry).List` (agent_sensor.go:73-97) feeds to `Agent.handleSensorList` (:118-121) — the list the agent advertises over `TypeSensorList`. There is no HTTP catalogue endpoint to compare against (grep `SensorList\|TypeSensorList` in internal/server → 0 hits); the HTTP API publishes only the assignment map (`GET /api/v1/agents/{id}/sensors`). The UI's `SENSOR_CATALOG` is a separate hand-maintained JS copy: measured set equality today, 18 vs 18, `UI - registry = []`, `registry - UI = []` (F3, observation). | PASS |
| C3 REFUSAL LEAVES NO TRACE | `go test ./internal/server -run 'Sensor' -count=1 -v`, then read the assertion body | 4/4 PASS: `TestP31159_SensorEnableRejectsUnknownName`, `TestP31159_SensorEnableAcceptsCatalogName`, `TestP31159_SensorEnableRefusesNamespacedName`, `TestP31159_SensorDisableStoredUnknownNameNo500` (`ok … internal/server 0.072s`). Cell (a) asserts the stored set, not just the status: seeds `memory_stats`, then `len(got.Sensors) != 1`, `got.Sensors[junk]` absent, and `memory_stats` still `Enabled`. Not a weak cell. Cell (c) likewise asserts the decoded name in the error and `len(...) == 0` after the refused namespaced enable. Limit, not a defect: it asserts the in-memory map, not the JSON file — the guard returns before any write call, so the file cannot have changed (C2 order). | PASS |
| C4 MUTATION BOTH DIRECTIONS | Minimal neuter in my worktree; `git diff` quoted; run; `git checkout --`; run again | Removed the guard outright first: build FAILED (`undefined: agent` — import became unused), so the minimal neuter is `- if !agent.HasSensor(sensorName) {` → `+ if false && !agent.HasSensor(sensorName) { // REVIEWER MUTATION: guard neutered`, 1 file / +1/-1. RED run: `--- FAIL: TestP31159_SensorEnableRejectsUnknownName`, `--- PASS: TestP31159_SensorEnableAcceptsCatalogName`, `--- FAIL: TestP31159_SensorEnableRefusesNamespacedName`, `--- PASS: TestP31159_SensorDisableStoredUnknownNameNo500` → 2 red, exactly the two guard cells; the accept and disable cells correctly stay green (they do not depend on the guard). Restored (`git diff --stat` empty), GREEN 4/4. | PASS |
| C5 COMMENTS TRUE AT HEAD | `sed -n '1,20p' web/src/pages/Sensors.tsx`; `sed -n '492,499p' web/src/api/client.ts`; `grep -rn -i validat web/src` (2 hits) | Sensors.tsx:6-9 is now true and cites the real handler: "Built-in catalog, shipped client-side … The server does not read this list: it checks the name against its own sensor registry and refuses an unknown one with 400 — internal/server/sensor_assignments.go handleV1EnableSensor." The old "the server validates sensor names" is gone; "server is the source of truth" is gone. **client.ts:493-497 is false at head**: "Encoding is transport hygiene only, not a name check: the / server stores the decoded segment as-is — internal/server/sensor_assignments.go / SensorAssignmentManager.EnableSensor writes a.Sensors[sensorName] with no / catalog lookup and no validation." The server no longer stores an unknown decoded segment as-is: handleV1EnableSensor refuses it at :224 before the manager is reached. The cited manager method does still write verbatim, but no HTTP caller reaches it with an unchecked name on the enable route — the sentence describes the server's behaviour and is wrong. `grep -rn -i validat web/src` → 2 hits: client.ts:497 "catalog lookup and no validation" (**STALE/false at head**) and client.ts:516 "POST validates and seals the token server-side" (TRUE, peer-token subsystem). No "server validates sensor names" claim survives anywhere. | FAIL (F1) |
| C6 BEHAVIOUR EDGE | Read the three write paths; probe PUT with the same junk name; in-package probe of runtime registration; cell (d) for disable | No runtime registration exists in production: `There is no runtime add/remove` (agent_sensor.go:33), registration is `init()`-only (sensors_register.go:5-38) plus the conditional `exploit_coverage` (`sensors_exploit.go:260-268`, fails closed when `PROBE_EXPLOIT_CONFIG` is unset). `HasSensor` is a live map read, not a snapshot: in-package probe `HasSensor("zz_runtime_probe_sensor")` false → `agentSensors.Register(...)` → true. Disable of a stored-but-unknown name works: 200 and `Enabled:false` (cell d green), no 5xx. **But the acceptance rule is not a server invariant**: `PUT /api/v1/agents/{id}/sensors` (`handleV1SetAgentSensors`, :164-208) unmarshals a whole assignment and calls `Set` with no catalog check. My probe: `PUT status=200 body={"ok":true,"data":{…"sensors":{"definitely_not_a_sensor":{"enabled":true}}}}`, `stored map after PUT = map[definitely_not_a_sensor:{true map[]}]` — the exact unreadable assignment the unit exists to prevent, stored through the sibling route. Rule as implemented, one sentence: *a name may be enabled only if it is present in the server binary's compiled-in sensor registry at request time; disable accepts any key; the bulk PUT accepts any key.* Defensible for enable and disable; indefensible as the unit's stated goal while the third writer is unchecked. | FAIL (F2) |
| C7 SUITE + VET | `go test ./internal/server -run 'Sensor' -count=1`; `go vet ./...`; `go test ./...`; `cd web && npm ci && npx vitest run` | Focused 4/4 PASS (`ok … 0.076s`). `go vet ./...` exit 0, 0 output lines. Web: `Test Files 9 passed (9)` / `Tests 64 passed (64)` in 2.22s — matches 64/9. Full `go test ./...` exit 1: 11 packages `ok`, `FAIL … internal/server 533.374s` with **13 reds, none in the sensor family** — TestCredentialExec_RedactsAllSinks, TestCredentialExec_Negatives, TestBuildMatrixMissingTargetFailsLoud, TestP1904_RotateAgentEndToEnd, TestP1904_CredentialsGetBodiesNeverCarryToken, TestP19R26_RestartKeepsRotatedToken, TestP19R26_RotationsPersistIncrementally, TestP19R26_PostRestartIdempotentRerotate, TestP2107_RotationReformsOneNodeOnly, TestP2108_DeadHopStaysNamed, TestP2108_TwoHopChain, TestP3180_NamelessDoorDropsRecord, TestP818ExecRefusesMismatchedJobClaim. Pre-existing, not inherited from this commit: the identical 13 fail at 2a5c00b in a clean detached worktree (/opt/data/tmp/probe123/wt/rv159base), same names, same counts — the unit touches only the sensor handler, comments and a new test file. | PASS (claimed counts reproduced; reds pre-existing) |

## Findings

**F1 (blocking, C5) — the "no validation" comment is now the false one.** `web/src/api/client.ts:493-497`
says the server stores the decoded name "with no catalog lookup and no validation". At f74743b that is the
pre-fix behaviour. The commit corrected the comment that claimed a guard which did not exist
(Sensors.tsx:8) and left the comment that denies the guard that now does exist. Same defect class as the
P31-158 family — a comment asserting something about the code that the code does not do — inverted, in the
same file the family already touched once (e5d49ed). Fix: restate it against `handleV1EnableSensor` (400 on
an unknown name, guard before the store), keeping the still-true half (encoding is transport hygiene, not a
name check). Note `EnableSensor` itself does still store verbatim — say that, and say why (disable/tombstone).

**F2 (blocking, C6) — the guard is bypassable through the sibling write route.** `PUT /api/v1/agents/{id}/sensors`
stores any key: probe returned 200 and persisted `definitely_not_a_sensor` with `Enabled:true`. The unit's
premise is "an operator-supplied string became an assignment no agent could read"; that outcome is still
reachable, one route over. Either validate the keys in `handleV1SetAgentSensors` (reject unknown names with
the same 400 shape) or state in the commit/comment that the PUT is a deliberate wholesale-replace escape
hatch — silence is the one option that is not defensible. Pre-existing, not introduced here, but the unit
claims the class.

**F3 (observation, non-blocking, C2/C6) — two hand-maintained catalogues, equal today.** The checked list
(`agentSensors`) and the UI's `SENSOR_CATALOG` are separately maintained; measured equal (18/18, zero
difference) at head, and `exploit_coverage` is absent from both the static list and the UI (it appears only
when its verify gate passes, so it is enable-able by API but invisible in the UI). Nothing enforces the
equality. Not a defect of this commit; a candidate for a later unit (serve the catalogue, or assert parity in
a test).

**F4 (observation, C2) — version skew is unmodeled.** The guard validates against the registry compiled into
the server binary, while agents can be separately built and deployed. A sensor added to the agent build but
not the server build would be refused; one the server knows but an older agent lacks would still store and
fail at read time. Within one build the claim "not a second list" holds; across builds it does not. Not
blocking for this unit, which is scoped to the handler.

## What the unit gets right

The rejection precedes every write by construction (order read, not inferred from the test); the catalogue
is the live registry rather than a copy; the cell asserts the map, not just the status; the mutation reds
exactly the two guard cells; the enable/disable asymmetry is a real design decision, commented and pinned
(cell d); and `HasSensor` reuses `Get` instead of adding a parallel list.

## Record duty

The commit message's provenance correction (2a5c00b claimed the false validation claim was "the client.ts:494
comment only"; it was also Sensors.tsx:8 and the P31-157 coder report) is accurate as far as I can check:
Sensors.tsx:8 carried it at 2a5c00b (quoted from `git show 2a5c00b:web/src/pages/Sensors.tsx`), client.ts:494
carried it and was corrected by e5d49ed. The message does not mention that its own fix makes the corrected
client.ts text stale — that is F1.

## Fixes required before PASS (numbered)

1. `web/src/api/client.ts:493-497` — restate the sentence against `handleV1EnableSensor`: the server refuses an
   unknown name with 400 at :224, before `EnableSensor` is reached; the manager still writes verbatim, which is
   what makes the disable tombstone work. Drop "no catalog lookup and no validation".
2. `internal/server/sensor_assignments.go handleV1SetAgentSensors` (:164-208) — either run the same
   `agent.HasSensor` check over the incoming keys (same 400 shape, name in the body) or document the wholesale-
   replace escape hatch in the handler comment and the commit message. Silence re-opens the exact defect F2
   proves.
3. Re-run `go test ./internal/server -run 'Sensor' -count=1 -v` and `npx vitest run` after 1-2; both are cheap.

## Evidence index

- `git show f74743b` full diff (4 files, +222/-6); mutation diff +1/-1; both test runs quoted above.
- Probes (mine, deleted after the run): `internal/server/zz_probe_put_test.go` (PUT junk-name), `internal/agent/zz_probe_live_test.go` (Register → HasSensor).
- Tests: `go test ./internal/server -run 'Sensor' -count=1 -v` 4/4; `go vet ./...` exit 0; `npx vitest run` 64/9.
