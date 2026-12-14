unit: P31-159V review
owner: reviewer
sha: 7d3b3b7
suite: go focused TestP31159_Sensor* 7/7 pass | go vet ./... exit 0 | web vitest 9 files / 64 tests pass
mutation: removed handleV1SetAgentSensors catalogue block (:224-233) 2 RED (AssignRejectsUnknownName, AssignMixedIsAllOrNothing) | restored 7/7 GREEN; second mutation moved the same check AFTER Set -> 2 RED ("refused PUT mutated the store") | restored clean
reviewed_by: reviewer
verdict: PASS
verdict_sha_of_head: 7d3b3b7894cb4ecb11022590b471d87cb7248463
open: legacy junk already on disk is not migrated (documented, drop-by-omission path proven 200); client.setAgentSensors is typed Partial<> over a wholesale replace, so a bare {} silently clears an assignment (pre-existing, no UI caller).

# P31-159V — re-gate of 7d3b3b7 (F1/F2 only)

Repo /opt/data/workspace-operative/probe (fetch; `origin/main` = 7d3b3b7). Head `7d3b3b7`, parent `f74743b`
(the F1/F2 failures are P31-159R_REVIEW.md). Worktree mine: /opt/data/tmp/probe123/wt/rv159v (detached at
7d3b3b7); parent control /opt/data/tmp/probe123/wt/rv159 (detached at f74743b). Both `git status --porcelain`
empty at close, probe file deleted from both, nothing pushed.

SHAPE reuse internal/agent/agent_sensor.go:HasSensor — the one new predicate `unknownSensorNames`
(sensor_assignments.go:22) is a thin sorted wrapper over the existing registry read; both write paths call it,
no second catalogue list, no copied membership test (`grep -rn HasSensor --include=*.go internal/ | grep -v
_test` → 3 hits: the declaration, its doc line, and the single call inside unknownSensorNames).

RECIPIENT EXPERIENCE: ran the shipped production mux (httptest, bearer token) at both shas with the same probe
file — PUT of `definitely_not_a_sensor` returned 200 and stored the junk key at f74743b, returned 400 with the
map untouched at 7d3b3b7; also drove a seeded legacy-junk store through drop-by-omission (200, key gone) and
re-send (400), and an empty-map PUT (200, store emptied). No source-only judgement in any cell below.

## Cells

| Cell | Method | Observed | Verdict |
|------|--------|----------|---------|
| F2a BYPASS CLOSED | Same probe as P31-159R (`zz_probe_p31159v_test.go`, deleted after the run): seed `memory_stats{enabled:true}`, `PUT /api/v1/agents/agent-x/sensors` with `{"sensors":{"definitely_not_a_sensor":{"enabled":true}}}` through `srv.registerV1Routes()`, then read the manager map. Run at both shas, GOROOT=/opt/data/sdk/go1.23.12, GOFLAGS=-mod=vendor. | **f74743b**: `F2a PUT status=200 body={"ok":true,"data":{"agent_id":"agent-x","sensors":{"definitely_not_a_sensor":{"enabled":true}}}}` / `F2a stored map after PUT = map[definitely_not_a_sensor:{true map[]}]` / `F2a junk stored = true`. **7d3b3b7**: `F2a PUT status=400 body={"ok":false,"error":{"code":"BAD_REQUEST","message":"unknown sensor(s) [\"definitely_not_a_sensor\"]","detail":{"sensors":["definitely_not_a_sensor"]}}}` / `F2a stored map after PUT = map[memory_stats:{true map[]}]` / `F2a junk stored = false`. Same binary flags, same probe, opposite result. | PASS |
| F2b ONE PREDICATE | Read both call sites side by side; `grep -n unknownSensorNames internal/server/sensor_assignments.go`; read order in each handler. | One function, two call sites, no forked copy: definition `:22 func unknownSensorNames(names []string) []string`; assignment path `:228 if unknown := unknownSensorNames(names); len(unknown) > 0 {` (after keys collected `:224-227`, before `:234 s.sensorAssign.Set(&a)`); enable path `:267 if unknown := unknownSensorNames([]string{sensorName}); len(unknown) > 0 {` (before `:281 EnableSensor`). The enable path no longer calls `agent.HasSensor` inline, so there is exactly one place the membership rule can be edited. Both refusals share `writeErrorDetail(... BAD_REQUEST ...)`; the message text differs only in singular/plural. Drift risk left: the two call sites format their own messages — cosmetic, not a second rule. | PASS |
| F2c PARTIAL BODY | Read the PUT body path and the handler comment; probe a mixed body, a legacy-junk re-send and a drop-by-omission PUT; read cell (g). | Implemented rule, one sentence: *the wholesale PUT replaces the agent's whole assignment only if every key in the body is in the compiled-in sensor registry at request time; one unknown key refuses the entire body with 400 and writes nothing.* All-or-nothing was chosen, and argued in the commit message and in the handler comment (`:187-196`: "per-name partial apply would have to invent merge semantics the manager does not have and would leave the store matching neither the body nor its previous state"), which is the reasoning I asked for in F2 item 2. The artefact's legacy-junk claim is **true as measured**: `F2c drop-by-omission PUT status=200 … {"sensors":{"memory_stats":{"enabled":true}}}` → `stored map after drop PUT = map[memory_stats:{true map[]}]` (junk gone); re-send → `F2c' re-send legacy PUT status=400 … unknown sensor(s) ["legacy_departed_sensor"]`, store unchanged. Cell (g) asserts the mixed-body half of that rule (400, no catalog name applied, DeepEqual before/after). The drop-by-omission half has **no shipped cell** — it is prose-only in the artefact; my probe is its only evidence (observation, non-blocking). | PASS |
| F2d CELL STRENGTH | `go test ./internal/server -run 'Sensor' -count=1 -v` at 7d3b3b7, then read the assertion body; then two mutations (M). | 7/7 PASS, names: `TestP31159_SensorEnableRejectsUnknownName`, `TestP31159_SensorEnableAcceptsCatalogName`, `TestP31159_SensorEnableRefusesNamespacedName`, `TestP31159_SensorDisableStoredUnknownNameNo500`, `TestP31159_SensorAssignRejectsUnknownName`, `TestP31159_SensorAssignAcceptsCatalogNames`, `TestP31159_SensorAssignMixedIsAllOrNothing` → `ok … 0.127s`. The new cell asserts the **map**, not the status: `sensorStateSnapshot` deep-copies Enabled and Args (Get returns the live pointer, so a shallow copy would not bite), then `reflect.DeepEqual(before, after)` plus `after[junk]` absent, plus `before` seeded with args to make a partial write visible. Proven by the second mutation below, which keeps the 400 but writes the store — the cell still reds. | PASS |
| F1 COMMENT TRUE | `sed -n '480,520p' web/src/api/client.ts`; `grep -rn -i "validat\|catalog" web/src/api/client.ts`; `grep -rn -i "no validation\|no catalog" web/src`; line cites checked with `grep -n`. | The sentence now reads: "the server checks every name against its own sensor registry and refuses an unknown one with 400 before anything is stored — internal/server/sensor_assignments.go handleV1EnableSensor (:267) for a single enable, and handleV1SetAgentSensors (:228) for this wholesale PUT, whose body is all-or-nothing (one unknown key rejects the whole map). The manager's EnableSensor still writes verbatim by design: disable must be able to tombstone a name that has left the catalog." Both cited line numbers are exactly right at head (`:267` is the enable check, `:228` the PUT check). The false half is gone: `grep -rn -i "no validation\|no catalog" web/src` → 0 hits. Every grep hit classified — 4 total: `:490` "agent-side catalog + assignment" (true, describes the subsystem), `:492` "catalog names are plain identifiers today" (true of SENSOR_CATALOG), `:501` "disable must be able to tombstone a name that has left the catalog" (true, comment at handler `:296-302`), `:520` "POST validates and seals the token server-side" (different subsystem — peer token, `internal/server/peers.go:24` "token sealed BEFORE the doc write"; true, unchanged by this unit). Nit, non-blocking: "every name" is loose — disable is exempt — but the same sentence scopes itself to the two guarded paths and the following sentence states the exemption. | PASS |
| M MUTATION | Removed the assignment-path block `:224-233` (the names loop and the `unknownSensorNames` refusal) from my worktree; ran the focused suite; `git checkout --` the file; ran again. Second mutation: moved the same block below `Set` (so a 400 is still returned but the store is written). | Diff, mutation 1: `-\tnames := make([]string, 0, len(a.Sensors))` … `-\tif unknown := unknownSensorNames(names); len(unknown) > 0 {` … `-\t\treturn` `-\t}` `+\t// REVIEWER MUTATION (P31-159V): the assignment-path catalogue check removed.` (`1 file changed, 1 insertion(+), 10 deletions(-)`). RED run: `--- PASS` ×4 enable/disable, then `p31159_sensor_name_validation_test.go:238: expected 400, got 200: {"ok":true,…"definitely_not_a_sensor":{"enabled":true}…}` / `--- FAIL: TestP31159_SensorAssignRejectsUnknownName` / `--- PASS: TestP31159_SensorAssignAcceptsCatalogNames` / `:301: expected 400, got 200: …` / `--- FAIL: TestP31159_SensorAssignMixedIsAllOrNothing` → exactly 2 RED, the two cells that traverse the assignment check; the accept cell stays green. Restored: `git diff --stat` empty, `grep -c 'false &&'` → 0, `7` PASS, `ok … 0.138s`. Mutation 2 (check after Set, `1 file changed, 5 insertions(+), 4 deletions(-)`): `:242: refused PUT mutated the store: before map[memory_stats:{true map[note:seeded]}], after map[definitely_not_a_sensor:{true map[]}]` → `--- FAIL` on both assignment cells, and the message proves the cell compares stored state, not status. Restored, diff empty. | PASS |
| S SUITE | `go test ./internal/server -run 'Sensor' -count=1 -v`; `go vet ./...`; `cd web && npm ci && npx vitest run`; `go build ./...`. | Focused 7/7 PASS (`ok … 0.127s`). `go vet ./...` → exit 0, no output. Web: `npm ci` clean, then `Test Files 9 passed (9)` / `Tests 64 passed (64)` in 2.37s — matches the 64/9 claim. (Coder also claimed `go build ./...` exit 0; the focused test compile covers the same package set for this change and `go vet` compiled everything.) | PASS |

## Findings

**N1 (nit, non-blocking, F1) — "every name" is broader than the code.** `client.ts:495` says the server
"checks every name"; the disable route deliberately does not. The same sentence names the two guarded paths and
the next sentence gives the disable reason, so a reader lands in the right place; tightening to "every name it
accepts for an enable or an assignment" would remove the last shred of overclaim. Not a re-gate blocker: the
question F1 asked — are both real guards cited, with no "no catalog lookup and no validation" left — is
answered yes, and no false claim survives anywhere in `web/src`.

**N2 (observation, F2c) — the recovery claim has no cell.** "A stale key … can still be dropped by omitting it
from a later PUT" is true (probe: 200, junk gone, 14 lines of evidence) but nothing in
`p31159_sensor_name_validation_test.go` asserts it; cell (g) pins the all-or-nothing half only. This is the
one place the artefact asserts behaviour older than its own tests. A 10-line cell seeding a departed key and
PUTting without it would close it.

**N3 (observation, pre-existing, out of scope) — `Partial<>` over a wholesale replace.** `client.ts:502
setAgentSensors(agentID, assignment: Partial<SensorAssignment>)` invites omission, while the server treats the
body as the complete replacement. Probe: `control empty-map PUT status=200 … {"sensors":{}}` → `stored map
after empty PUT = map[]` — a bare `{}` body (Sensors nil) takes the same path and silently clears the agent's
assignment. Not introduced here (the route always replaced), and no production UI caller uses this method
(grep: only `client.test.ts:186`), but the `Partial` type is the kind of comment-class falsehood this unit
family exists to fix. Candidate for its own unit.

**N4 (observation, F2a) — no migration, by declaration.** A store that already holds pre-fix junk keeps it
until someone PUTs without the key (proven path) — the unit says so in its own header and does not pretend
otherwise. Correct to leave to the operator; no silent data rewrite is the safer default.

## What the unit gets right

The bypass is closed by the same predicate that guards enable, not by a second copy — so the two paths cannot
drift; the refusal precedes `Set` by construction and the cell proves it with a deep copy rather than trusting
the status; the partial-body behaviour was chosen, argued and pinned in a cell instead of discovered later; the
line cites in the corrected comment are exact at head; and the disable exemption that made the leading
verbatim write necessary is still honoured and still explained.

## Evidence index

- Probe (mine, run at both shas, deleted after): `internal/server/zz_probe_p31159v_test.go` — F2a PUT, F2c
  drop/re-send, empty-map control; logs quoted inline above.
- `git show 7d3b3b7` full diff (3 files, +185/-6): predicate `:22-33`, PUT refusal `:224-233`, enable call site
  `:267`, handler comment `:187-196`, client.ts `:489-501`.
- Mutations: `1 file changed, 1 insertion(+), 10 deletions(-)` and `1 file changed, 5 insertions(+), 4
  deletions(-)`, both reverted (`git diff` empty).
- Suite: focused 7/7; `go vet ./...` exit 0; vitest 9 files / 64 tests.
