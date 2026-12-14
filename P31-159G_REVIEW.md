unit: P31-159G review
owner: reviewer
sha: 7d3b3b7
suite: go focused -run 'Sensor' 7/7 PASS (ok 0.143s; re-run 0.537s) | go vet ./... exit 0 | go build ./... exit 0 | vitest 9 files / 64 tests PASS
mutation: assignment-check-removed (unknownSensorNames(names) -> unknownSensorNames(names[:0])) 2 RED = SensorAssignRejectsUnknownName, SensorAssignMixedIsAllOrNothing | restored 7/7 GREEN; second mutation moved the same block AFTER Set 2 RED with set-unchanged messages | restored, git diff empty
reviewed_by: reviewer
verdict: PASS
verdict_sha_of_head: 7d3b3b7894cb4ecb11022590b471d87cb7248463
open: disable is still an unguarded write of arbitrary keys (enabled=false tombstone by design, cell (d)); the drop-by-omission recovery path claimed in the message has no cell — I proved it (200, key gone from RAM and disk) but nothing shipped pins it.

# P31-159G — verdict bound to 7d3b3b7 (wholesale-PUT bypass)

Read at head `7d3b3b7894cb4ecb11022590b471d87cb7248463` (parent `f74743b`) in my own worktree
`/opt/data/tmp/probe123/wt/rv159g` (detached, `git status --porcelain` empty at close, probe file deleted,
nothing pushed). GOROOT=/opt/data/sdk/go1.23.12, GOFLAGS=-mod=vendor, go1.23.12 linux/amd64.

Lane note: this session is reviewer/verifier only — no implementation, no commit to the probe repo.

The brief says this sha was closed PASS without a reviewer. An artefact `P31-159V_REVIEW.md` already sits in
/opt/data/plugins/hermes_router at commit `8c4a554` claiming PASS on this same sha. I did not adopt it: every
load-bearing claim below was re-derived here (own worktree, own probe, own two mutations, own suite runs). My
independent results reproduce its numbers, including the two nits it raised. The 159V close being unaccepted /
invisible to the orchestrator is an orchestrator-side discrepancy, not evidence about the code.

RECIPIENT EXPERIENCE: drove the shipped production mux (`srv.registerV1Routes()`, bearer token, real
SensorAssignmentManager on a temp file) — not the coder's cells — with my own probe
`internal/server/rv159g_probe_test.go` (deleted after the run):
`PROBE re-send-stale: status=400 disk_identical=true body={"ok":false,"error":{"code":"BAD_REQUEST","message":"unknown sensor(s) [\"retired_sensor\"]","detail":{"sensors":["retired_sensor"]}}}`
`PROBE drop-by-omission: status=200 keys=[memory_stats disk_usage] retired_present=false`
and the on-disk store after that PUT contains `disk_usage` + `memory_stats` and no `retired_sensor`. The
refusal is byte-identical on disk, not merely unchanged in RAM.

SHAPE reuse internal/agent/agent_sensor.go:HasSensor — `unknownSensorNames` (sensor_assignments.go:22) is the
single membership rule; both write paths call it, no second catalogue list. `grep -rn HasSensor --include=*.go
. | grep -v _test` → 3 hits: declaration `internal/agent/agent_sensor.go:67`, its doc line `:61`, and the one
call inside `unknownSensorNames` at `internal/server/sensor_assignments.go:25`. The pre-fix enable path had its
own inline `!agent.HasSensor(sensorName)`; it is gone, so the rule now has exactly one editable site.

## Cells

| Cell | Method | Observed | Verdict |
|------|--------|----------|---------|
| **G1 SCOPE** | `git show 7d3b3b7` full; `git show --stat`; `git diff --name-only 7d3b3b7 origin/main` | 3 files, +185 −6 (`git show --numstat`: `132 0` test file, `46 3` sensor_assignments.go, `7 3` client.ts): `internal/server/sensor_assignments.go` (+46/−3 — predicate + PUT guard + two doc corrections), `internal/server/p31159_sensor_name_validation_test.go` (new, 313 lines), `web/src/api/client.ts` (+7/−3, comment only). Nothing outside the assignment handler, the shared predicate, the cell file and the client comment — `git diff --stat 7d3b3b7 origin/main -- <those three>` is empty (main's P31-154 `1b02db8` touches only `Makefile` + `internal/version/version.go`, so the reviewed tree is what main carries for the files under test; full-tree diff main↔head = 2 files). Predicate `:22-31`: `func unknownSensorNames(names []string) []string { var unknown []string; for _, name := range names { if !agent.HasSensor(name) { unknown = append(unknown, name) } }; sort.Strings(unknown); return unknown }`. Call sites: `:228 if unknown := unknownSensorNames(names); len(unknown) > 0 {` (PUT) and `:267 if unknown := unknownSensorNames([]string{sensorName}); len(unknown) > 0 {` (enable). | PASS |
| **G2 ORDER** | Read the handler body in order; then mutation 2 below (check moved after `Set`). | `:223 a.AgentID = agentID` → `:224-227` collect `names` from the unmarshalled local body → `:228-233` **refuse + return** → `:234 if err := s.sensorAssign.Set(&a)`. Before `:228` the only store touch is none at all: the body is read at `:205`, unmarshalled into a fresh local `var a SensorAssignment` at `:212-216`, and `Set`/`EnableSensor`/`DisableSensor` are not called anywhere above the guard. Refusal is pre-store by construction, and mutation 2 shows the cell notices when it is not: with the identical check relocated below `Set`, the status is still 400 but the cells red with `refused PUT mutated the store: before map[memory_stats:{true map[note:seeded]}], after map[definitely_not_a_sensor:{true map[]}]`. | PASS |
| **G3 CELLS** | `go test ./internal/server -run 'Sensor' -count=1 -v`; read the assertions | 7/7 PASS: EnableRejectsUnknownName, EnableAcceptsCatalogName, EnableRefusesNamespacedName, DisableStoredUnknownNameNo500, AssignRejectsUnknownName, AssignAcceptsCatalogNames, AssignMixedIsAllOrNothing. The filter matches exactly those seven (`grep -rn "^func Test.*Sensor" internal/server` → 7). The PUT cell asserts the stored set, not the status: `sensorStateSnapshot` (`:89-103`) deep-copies `Enabled` **and** `Args` per key with the comment "Get returns the live *SensorAssignment, so a shallow copy would pass even if the handler mutated the map in place"; then `:240-243 after := sensorStateSnapshot(...); if !reflect.DeepEqual(before, after) { t.Fatalf("refused PUT mutated the store: before %v, after %v", before, after) }` plus `:244 if _, wrote := after[junk]; wrote`. Mutation 2 is the proof this assertion bites a real store write while the status stays 400. | PASS |
| **G4 MUTATION** | Two mutations in my worktree, focused suite each time, `git checkout --` between. | M1, assignment path only: `-	if unknown := unknownSensorNames(names); len(unknown) > 0 {` → `+	if unknown := unknownSensorNames(names[:0]); len(unknown) > 0 {` (1 file changed, 1 insertion(+), 1 deletion(-); enable path untouched). RED: `:238: expected 400, got 200: {"ok":true,..."definitely_not_a_sensor":{"enabled":true}}` → FAIL AssignRejectsUnknownName; `:301: expected 400, got 200: ...` → FAIL AssignMixedIsAllOrNothing; the four enable/disable cells stay PASS. Restored → 7/7 PASS, `git diff --stat` empty. M2 (order): block `:224-233` moved below `Set` (1 file changed, 5 insertions(+), 4 deletions(-)) → the same 2 RED with the set-comparison messages quoted in G2. Restored, diff empty. | PASS |
| **G5 BYPASS CLOSED** | Enumerate routes (`api_v1.go:459-462`) and every writer of the store: `grep -rn sensorAssign --include=*.go . | grep -v _test`, `grep -rn "\.Sensors\[" --include=*.go .`, `grep -rn byID internal/server/sensor_assignments.go` | Four routes, three write paths, no fourth. `PUT /api/v1/agents/{id}/sensors` → `handleV1SetAgentSensors`, guarded `:228`, writes via `Set :234`. `POST .../sensors/{name}/enable` → `handleV1EnableSensor`, guarded `:267`, writes via `EnableSensor :281`. `POST .../sensors/{name}/disable` → `handleV1DisableSensor`, **not** guarded, writes via `DisableSensor :311` — deliberate, documented `:296-302` ("writes an enabled=false tombstone for whatever key is named … so an assignment that was stored while its sensor was in the catalog … can still be turned off instead of being stranded") and pinned by cell (d). `GET .../sensors` is read-only (`:179`). The only map writers in the package are `:122 a.Sensors[sensorName] = SensorState{Enabled: true…}` and `:129 …{Enabled: false}`, both reached from those three handlers; `m.byID[a.AgentID] = a` at `:110` has `Set` as its only caller. No third unguarded write path exists. | PASS |
| **G6 PARTIAL BODY** | Read `:224-233`; read cell (g); ran my own re-send and drop-by-omission probes against the seeded store. | Chosen behaviour = **all-or-nothing**: any unknown key refuses the whole body with 400 naming only the offending entries (`message "unknown sensor(s) [\"retired_sensor\"]"`, `error.detail.sensors`), nothing applied. Pinned by cell (g) `TestP31159_SensorAssignMixedIsAllOrNothing`: mixed `{process_detail, junk}` → 400, the refusal does not name `process_detail` (`:302`), `before`/`after` DeepEqual, and `after[good]` absent. Legacy junk already in a store **cannot be re-sent** — a store holding `retired_sensor` refuses a PUT that carries it (`status=400 disk_identical=true`, my probe) — it **must be dropped by omission**, which does work: catalog-only PUT → 200, `retired_sensor` gone from RAM and from the file on disk. That recovery half is asserted nowhere in the shipped cells (open item, N2) — I measured it rather than taking the message's word. | PASS |
| **G7 COMMENT** | `sed -n '480,520p' web/src/api/client.ts`; line cites checked with `grep -n`; `grep -rn -i "validat" web/src`; `grep -rn -i "no catalog lookup\|no validation" web/src` | New text `:494-500`: "Encoding is transport hygiene only, not a name check: the server checks every name against its own sensor registry and refuses an unknown one with 400 before anything is stored — internal/server/sensor_assignments.go handleV1EnableSensor (:267) for a single enable, and handleV1SetAgentSensors (:228) for this wholesale PUT, whose body is all-or-nothing (one unknown key rejects the whole map). The manager's EnableSensor still writes verbatim by design: disable must be able to tombstone a name that has left the catalog." Every clause is true at head: `:267` is the enable guard, `:228` the PUT guard, `:234` the `Set` that the 400 precedes, `:122` the verbatim write, `:296-302` the disable exemption. The old falsehood is gone: `grep -i "no catalog lookup\|no validation" web/src` → 0 hits. `grep -rn -i "validat" web/src` → 1 hit, `client.ts:520` "POST validates and seals the token server-side" — peers/uplink subsystem (`internal/server/peers.go`), unrelated to sensor names, unchanged by this unit. Nit: "every name" is looser than the code (disable is exempt), but the same sentence scopes itself to the two guarded paths and the next sentence states the exemption. | PASS |
| **G8 SUITE** | `go test ./internal/server -run 'Sensor' -count=1 -v`; `go vet ./...`; `cd web && npx vitest run` (reused the repo's installed node_modules via a symlink, removed after); `go build ./...` | Focused 7/7 PASS (`ok … 0.143s`, re-run `0.537s`). `go vet ./...` → exit 0, no output. `go build ./...` → BUILD_OK. Web: `Test Files 9 passed (9)` / `Tests 64 passed (64)` — reproduces 64/9. | PASS |

## Hostile attacks (3 named, 0 unaddressed)

1. **Null / absent map.** `{"sensors":null}` or `{}` → `a.Sensors` nil → `names` empty → guard passes → `Set`
   normalises to an empty map (`:107-109`). No bypass; it clears the assignment, which is the wholesale-replace
   contract. (Pre-existing `Partial<>` typing on the client is noted in N3, out of scope here.)
2. **Key smuggling.** Case or whitespace variants, duplicate JSON keys, `\u005f` escapes, `disk%2Fio` inside a
   JSON key — every variant lands in `a.Sensors` after `json.Unmarshal` and is compared by exact string against
   `agent.HasSensor`; a variant is unknown → 400. Cell (c) pins the percent-encoded path form separately.
3. **Guard reachable around by another route.** Answered in G5: only three writers exist, two guarded, the third
   (disable) writes `enabled=false` only and is required for tombstones. Reaching the store through `byID`
   directly is impossible from HTTP — `Set` is the only `byID` writer and every handler line that writes goes
   through it.

Also checked and clean: auth precedes the guard on every path (`:198`, `:260`, `:304`), so an unauthenticated
junk PUT gets 401 without touching validation; the validated map and the stored map are the same object with no
shared-state window (fresh local unmarshal → `Set` under the manager mutex); `sort.Strings` makes the refusal
deterministic (my probe's `detail.sensors` is ordered).

## Drift check (triple loop)

- **Request drift:** the ask is a verdict on 7d3b3b7's bypass closure. Reviewed that, plus the two write paths
  and the comment the same commit touched. Did not re-open f74743b's design or the release cut.
- **Implementation drift:** commit message claims map 1:1 to the diff — one predicate, both call sites, 400
  before `Set`, all-or-nothing, comment correction. No claim in the message outruns the diff; the one prose claim
  without a shipped cell (drop-by-omission) I measured myself rather than accepted.
- **Verification drift:** every number here is from my own worktree; the coder's "7/7, 2 RED" and the prior
  159V artefact were both treated as claims to reproduce, not evidence.

## Findings

**N1 (nit, F1) — "every name" is broader than the code.** `client.ts:495`; disable is deliberately exempt. The
paragraph self-scopes and then explains the exemption, so a reader lands correctly. Non-blocking.

**N2 (observation, F2c) — the recovery path has no cell.** "A stale key … can still be dropped by omitting it
from a later PUT" is true as measured (my probe: 400 on re-send with the file byte-identical, 200 with the key
gone on omission) but nothing in `p31159_sensor_name_validation_test.go` pins it; cell (g) pins only the
all-or-nothing half. A ~10-line cell seeding a departed key and PUTting without it closes it.

**N3 (observation, pre-existing, out of scope) — `Partial<>` over a wholesale replace.** `client.ts:504
setAgentSensors(agentID, assignment: Partial<SensorAssignment>)` invites omission while the server replaces the
whole map; a bare `{}` clears the assignment. Not introduced by this commit, no production UI caller (only
`client.test.ts:186`). Candidate for its own unit.

**N4 (observation, by declaration) — no migration.** Pre-fix junk already on disk stays until a PUT omits it.
The commit says so in its own message; no silent store rewrite. Correct default.

## Evidence index

- `git show 7d3b3b7` (3 files, +185/−6); `git show --stat 1b02db8` (Makefile, internal/version only);
  `git diff --stat 7d3b3b7 origin/main -- <3 files under test>` → empty.
- Source quotes: predicate `sensor_assignments.go:22-31`; PUT order `:224-234`; enable guard `:267`; disable
  exemption `:296-302`; store writers `:122`, `:129`, `:110`.
- My probe `internal/server/rv159g_probe_test.go` (deleted; `git status --porcelain` empty): re-send-stale 400
  with `disk_identical=true`; drop-by-omission 200 with the key gone from RAM and disk; UI catalog check — all
  18 names in `web/src/pages/Sensors.tsx` SENSOR_CATALOG are `agent.HasSensor`-known, so the fix creates no 400
  landmine for the operator.
- Mutations: `1 file changed, 1 insertion(+), 1 deletion(-)` → 2 RED / 5 PASS; `1 file changed, 5 insertions(+),
  4 deletions(-)` → 2 RED with `refused PUT mutated the store` / `mixed body was partially applied`; both
  reverted (`git diff` empty).
- Suite: focused 7/7; `go vet ./...` exit 0; `go build ./...` OK; vitest 9 files / 64 tests.
