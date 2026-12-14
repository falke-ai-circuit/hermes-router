unit: P31-157R review
owner: reviewer
sha: 32aa4cf
suite: vitest 64 passed / 9 files | build ok | dist rebuilt byte-identical (index-B2rk1qoc.js sha256 a5bc1c4d6418996e5118cb1889076dad54d628a05857fbd7d7b795bd3653a73d)
mutation: flows guard-removed 1 failed/12 passed | survey guard-removed 2 failed/11 passed | sensors-get guard-removed 1 failed/12 passed | restored 13 passed
reviewed_by: reviewer
verdict: PASS
verdict_sha_of_head: 32aa4cf6c2504a418039385a67e5ae97ef4382ad
open: live SPA exercise of flows/survey/sensors against a relayed agent not run (no relayed agent reachable); client.ts:494 and the commit message claim "the server validates names regardless" is FALSE — SensorAssignmentManager.EnableSensor stores any name unchecked — comment correction owed, no behaviour impact on today's catalog

# P31-157R — independent review of 32aa4cf

Repo: /opt/data/workspace-operative/probe (origin/main HEAD 32aa4cf, parent 0327ea0)
Worktree (mine, detached): /opt/data/tmp/probe123/wt/rv157 @ 32aa4cf — final `git status --porcelain` empty; nothing pushed.

SHAPE reuse web/src/api/client.ts:apiFetch — all six sites pass the segment through the one existing request builder; the diff adds no parallel URL-building path. Test-side helper `urlSeen` (client.test.ts:128) has no pre-existing named equivalent (downloadBuild cells stub fetch inline at :47/:64/:86/:103), so it is new scaffolding, not a duplicate.

| Cell | Method | Observed | Verdict |
|------|--------|----------|---------|
| C1 SCOPE | `git show 32aa4cf --stat` + `--numstat` + full diff of client.ts | 4 files / +134 / -22 reproduced exactly: client.test.ts 106/0, client.ts 13/7 (=20 changed lines), dist js rename 14/14, index.html 1/1. client.ts diff contains only the six id segments + comments. `grep -c 'agents/${' client.ts` = 47, `grep -c 'agents/${encodeURIComponent' client.ts` = 47, `grep 'agentID}' \| grep -v encodeURIComponent` = 0. All six sites encoded at 467/486/496/498/504/509; no /agents/ family left half-done. | PASS |
| C2 TEST SHAPE | Read client.test.ts:112-217; apiFetch at client.ts:47-49 calls global `fetch(\`${BASE}${path}\`, …)` | Asserts the URL the fetch layer receives: `vi.stubGlobal('fetch', vi.fn(async (url, init) => { seen = {url: String(url), init} … }))` then `expect(pathSegments(url)).toEqual(['api','v1','agents',ENCODED_ID,'flows'])`, `expect(url).toBe('/api/v1/agents/relay%2Ffwd-srv-073dd2f8%2Fbalrog-win/flows')`, `expect(url).not.toContain(RELAYED_ID)`. `pathSegments` splits the recorded pathname without decoding. Not a re-typed source string: the input to the assertion is the stub's captured argument. | PASS |
| C3 MUTATION A (flows) | Reverted client.ts:467 to `` `/agents/${agentID}/flows` `` in my worktree, `npx vitest run src/api/client.test.ts` | `× flows: GET /agents/{id}/flows keeps a relayed id in ONE segment → expected [ Array(7) ] to deeply equal [ 'api', 'v1', 'agents', …(2) ]`; Tests 1 failed \| 12 passed (13). Segments 7 = the raw path splitting exactly as the router saw it. | PASS (red) |
| C3 MUTATION B (sensors get) | Reverted client.ts:496 only (the :498 PUT left encoded), same run | `× sensors get: GET /agents/{id}/sensors keeps the id in one segment → expected [ Array(7) ] …`; Tests 1 failed \| 12 passed (13) — the cell isolates its own family. | PASS (red) |
| C3 MUTATION C (survey, extra) | Reverted client.ts:486 (the qs-bearing family, most distinct shape) | `× survey … query intact` and `× survey: same with no opts`; Tests 2 failed \| 11 passed (13). | PASS (red) |
| C3 RESTORED | `cp` back from pre-mutation copy; `npx vitest run src/api/client.test.ts` | Tests 13 passed (13). Full suite after restore: 64 passed / 9 files. | PASS (green) |
| C4 SUITE + BUILD | `npm ci` (114 packages), `npx vitest run`, `npm run build` at 32aa4cf in rv157 | 9 files / 64 tests passed, 0 failed; `✓ 1822 modules transformed`, `dist/index.html 0.44 kB`, `dist/assets/index-B2rk1qoc.js 365.03 kB`, `✓ built`. Committed index.html references `/assets/index-B2rk1qoc.js` and `/assets/index-D-YjhIoS.css`; both present in `git ls-tree -r 32aa4cf web/dist` — no other js bundle in the tree, so the old `index-C5hXGaNf.js` was removed, not left stale. Rebuild of this tree reproduced the committed asset byte-for-byte: built sha256 `a5bc1c4d…53a73d` == `git show 32aa4cf:web/dist/assets/index-B2rk1qoc.js` sha256, and `git status --porcelain web/dist` after the build is EMPTY → the committed dist IS a real build of this source, not a stale bundle. Bundle contains `encodeURIComponent` at the six sites (`grep -c` = 56 in the minified file, including the 47 id sites). | PASS |
| C5 SENSOR `name` | `grep` all callers of enableSensor/disableSensor; read Sensors.tsx:1-115; read internal/server/sensor_assignments.go:12-21,91-103,204-234 | Only caller is web/src/pages/Sensors.tsx (:69,:78,:103). `name` comes from the fixed client-side `SENSOR_CATALOG` (18 entries, every name matches ^[a-z_]+$ — process_detail … file_write) or from `Object.entries(assignment.sensors)` server-stored keys; the only text inputs on the page are the list `filter` (:219) and sensor `args` key=value (:341). No free-text sensor-name path → "plain identifiers, encoding is a no-op" is a CHECKED FACT for today's names, not an assumption; the added cell (`disk/io` → `disk%2Fio`, one segment) pins the forward case. The accompanying claim "the server validates names regardless" (client.ts:494, commit message) is FALSE: v1WrapSensorHandler (:12-21) passes `r.PathValue("name")` straight to handleV1EnableSensor (:205-234), and SensorAssignmentManager.EnableSensor (:92-96) writes `a.Sensors[sensorName]` with no catalog lookup or validation. Non-blocking (comment only, encoding is correct either way) but the sentence must be corrected. | PASS, 1 comment correction owed |
| C6 RESIDUE | grep every `agents/` reference in web/src (69 refs), filter out encodeURIComponent, inspect each survivor; also searched concat forms (`'/agents/' +`) | Survivors are non-URL or non-source: App.tsx:36 client route `path="/agents/:id"`; client.ts:343 static `'/agents/revoked'`; client.ts:491 a comment; comments/test title strings in TopologyGraph.nav.test.ts and client.test.ts. No `.ts`/`.tsx` in web/src interpolates an agent id into a request path without encoding. Concat form: none. Class gone file-wide, not just in client.ts. | PASS |

## Hostile attacks (3, all addressed)

1. Test mirrors implementation — defeated by C2/C3: the assertion reads the stub's `url` argument, and removing the encode in three separate families reds the corresponding cells (E1, reproduced in my worktree).
2. Committed dist is a stale bundle from before the fix — defeated by C4: rebuilding this tree produced a byte-identical asset (same sha256) and a clean `git status web/dist` (E1/E2).
3. "Names are plain identifiers" is an unproven assumption dressed as fact — C5: verified as a checked fact from the only two name sources; the separate server-validation sentence is false and is recorded above (E1 from Go source).

Drift check: request (six remaining raw /agents/ id sites encoded + a test that observes the fetch URL) = implementation (six sites, 47/47 encoded, cells read the fetch argument) = verification (three mutations red, restore green, rebuild byte-identical). No drift.

Evidence classes: C1 E1/E3, C2 E1, C3 E1/E2 (re-ran), C4 E1/E2, C5 E1 (source read; no relayed agent available for a live run), C6 E1.
