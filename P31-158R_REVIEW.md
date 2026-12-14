unit: P31-158R review
owner: reviewer
sha: e5d49ed
suite: vitest 64 passed / 9 files | tsc && vite build ok | dist unchanged (index-B2rk1qoc.js, git status web/dist clean)
reviewed_by: reviewer
verdict: FIX-FIRST
verdict_sha_of_head: e5d49eda97e3f215152ae7480236d9d734711ea8
open: F1 — e5d49ed's message asserts "the commit message of 32aa4cf carried the same assertion"; 32aa4cf's message contains no validation claim (0 hits). The corrected comment itself is true and the diff is comment-only.

# P31-158R — independent review of e5d49ed

Repo: /opt/data/workspace-operative/probe (origin/main HEAD e5d49ed, parent 32aa4cf).
Worktree (mine, detached): /opt/data/tmp/probe123/wt/rv158 @ e5d49ed — `git status --porcelain` empty at
close; nothing pushed by me.

SHAPE none — the unit adds no code: one comment block rewritten in place, no new symbol, branch, file,
helper, or string literal. Nothing to reuse or duplicate.

| Cell | Method | Observed | Verdict |
|------|--------|----------|---------|
| C1 DIFF IS COMMENT-ONLY | `git show e5d49ed --name-status`, `--stat`, full `-U0` diff; mechanical filter `git show e5d49ed -U0 \| grep '^[+-]' \| grep -v '^[+-][+-]' \| grep -v '^[+-][[:space:]]*//'` | `M web/src/api/client.ts`; `1 file changed, 4 insertions(+), 1 deletion(-)`. Removed: `-  // the segment. The server validates names regardless.` Added (client.ts:494-497): `+  // the segment. Encoding is transport hygiene only, not a name check: the`, `+  // server stores the decoded segment as-is — internal/server/sensor_assignments.go`, `+  // SensorAssignmentManager.EnableSensor writes a.Sensors[sensorName] with no`, `+  // catalog lookup and no validation.` The filter printed an EMPTY line — every added/removed line begins `//`. Hunk header `@@ -491,7 +491,10 @@ export const api = {`; the surrounding executable lines (`getAgentSensors`, `setAgentSensors`) are unchanged context. No export, signature, runtime string, test, or dist file in the diff. 1 file / +4/-1 reproduced exactly. | PASS |
| C2 THE TEXT IS TRUE | Side-by-side: web/src/api/client.ts:490-497 vs internal/server/sensor_assignments.go:12-21, 92-96, 205-234; api_v1.go:461-462; server.go:829-838; live mux probe + end-to-end store probe (below) | Comment: "Encoding is transport hygiene only, not a name check: the server stores the decoded segment as-is — …EnableSensor writes a.Sensors[sensorName] with no catalog lookup and no validation." Code: `agentID := r.PathValue("id")` / `sensorName := r.PathValue("name")` → auth → `h(w, r, agentID, sensorName)` (:14-19); `handleV1EnableSensor` does auth, nil check, body unmarshal, then `s.sensorAssign.EnableSensor(agentID, sensorName, req.Args)` (:205-234, no name test); `EnableSensor` is `a := m.Get(agentID)`; `a.Sensors[sensorName] = SensorState{Enabled: true, Args: args}`; `return m.Set(a)` (:92-96); `Set` (:81-89) only nil-guards the map and persists. Service handler chain is securityHeaders→blacklist→ipFilter→mux (server.go:832-838) — no name middleware. Probe (GODEBUG=httpmuxgo121=0, i.e. the mux semantics the module's `go 1.22` directive activates; `go test ./internal/server -run TestV1_MethodRouting` → `ok`): `/.../sensors/disk%2Fio/enable` → `name="disk/io"`, `/.../agents/ag%2F1/...` → `id="ag/1"`, `memory%20stats` → `"memory stats"`, `..%2F..%2Fetc%2Fpasswd` → `"../../etc/passwd"` — all one segment, all decoded. End-to-end store probe through the shipped manager: `stored compact: "{\n \"ag1\": {\n \"agent_id\": \"ag1\",\n \"sensors\": {\n \"../../etc/passwd\": {\n \"enabled\": true\n },\n \"disk/io\": {\n \"enabled\": true\n }…` — keys persisted verbatim, no lookup, no rejection. "Catalog names are plain identifiers today, so encoding is a no-op": all 18 `{ name: '…' }` entries in Sensors.tsx re-quoted with `urllib.parse.quote(n, safe='')` → 0 of 18 changed. No residual validation claim, no new false claim. | PASS |
| C3 NO FALSE CLAIM LEFT AT THE NAMED SITES | `grep -n -i validat web/src/api/client.ts`; read Sensors.tsx:6-9; read P31-158_COMMENT_TRUTH.md "Open" | client.ts hits: :497 `// catalog lookup and no validation.` (the correction itself, true per C2) and :516 `// Peers / uplink (P17-02) — POST validates and seals the token server-side;` — different subsystem, and true: `handleV1CreatePeer` (peers_api.go:93-140) runs `validatePeerID`, `validatePeerUpstream`, rejects an empty token, then `sealPeerToken` before the doc write. Sensor-name class gone from the file. Residue is real and still live: Sensors.tsx:8 `// here are metadata for the UI; the server validates sensor names.` — same false claim, third site. Coder's out-of-scope statement is correct and specific: "web/src/pages/Sensors.tsx:8 ships the same claim in a third place … It is not one of the two sites this unit names, and `git show --stat` was required to stay client.ts-only, so it is left untouched and reported here rather than folded in. Same defect class, same subsystem, needs a unit." Confirmed present, correctly scoped out, follow-on unit is real. | PASS |
| C4 SUITE | `cd web && npm ci`; `npx vitest run`; `npm run build`; `git status --porcelain web/dist`; `git ls-tree -r --name-only HEAD web/dist`; `cat web/dist/index.html` | `Test Files 9 passed (9)` / `Tests 64 passed (64)`, 2.34s. Build: `✓ 1822 modules transformed`, `dist/index.html 0.44 kB`, `dist/assets/index-D-YjhIoS.css 26.13 kB`, `dist/assets/index-B2rk1qoc.js 365.03 kB`, `✓ built in 2.04s`. `git status --porcelain web/dist` EMPTY after the build → the rebuild is byte-identical to committed dist (minifier strips the comment), matching the message's "dist unchanged". Tree holds exactly three files: `web/dist/assets/index-B2rk1qoc.js`, `web/dist/assets/index-D-YjhIoS.css`, `web/dist/index.html`; index.html names `/assets/index-B2rk1qoc.js` and `/assets/index-D-YjhIoS.css`, both present. Counts match the message and the P31-157R baseline. | PASS |
| C5 COMMIT MESSAGE | `git show -s --format=%B e5d49ed`; `git cat-file -p 32aa4cf \| sed -n '6,$p' \| grep -n -i "validat\|check"`; scan of last 10 commit messages for `server validates\|validates names\|validates sensor`; `git fsck --unreachable --no-reflogs` + message scan of 262 unreachable commits | e5d49ed's message negates the false claim for the code — "client.ts:494 asserted that the server validates sensor names. It does not." — and states the correction correctly. But it also asserts: "The commit message of 32aa4cf carried the same assertion; this message states the correction instead." That is FALSE. 32aa4cf's message says only: "The sensor `name` is encoded too: catalog names are plain identifiers today, so it is a no-op on them, and it stops a namespaced name from splitting the segment." Raw-object grep for `validat\|check` → no match; 10-commit message scan → only e5d49ed's own line; of 262 unreachable commits, none is a P31-157 variant carrying the claim. The false sentence existed at client.ts:494 (added by 32aa4cf) and in the P31-157 coder report (P31-157_CLIENT_ID_ENCODE.md:42, "the server validates names regardless of what the client sends") — not in any commit message. | FAIL (F1) |

## Findings

**F1 (blocking, C5) — the corrective commit ships a new unchecked provenance claim.** e5d49ed's message
says 32aa4cf's *commit message* carried the validation assertion. It did not. Two independent reads
suffice (raw commit object grep; last-10 message scan), and the 262-unreachable-commit sweep rules out a
pre-amend P31-157 message. This is the same defect class the unit exists to remove — an assertion about
what was said, never checked against the thing itself — landing in the permanent record.

Provenance, stated plainly because it is mine: P31-157R's open line read `client.ts:494 and the commit
message claim "the server validates names regardless" is FALSE` and its C5 row read "(client.ts:494,
commit message)". The parenthetical was wrong when I wrote it: the phrase is in client.ts:494 and in the
coder report, never in 32aa4cf's message. P31-158 inherited it from that review and repeated it as fact.
The correction belongs in the record, not just in this review.

**O1 (observation, not a defect of this unit) — what the true comment now documents.** The server does
store any decoded string as a sensor key; the probe persisted `../../etc/passwd` and `disk/io` verbatim.
The comment states this accurately and makes no safety claim, which is exactly right for a source
comment. Whether the write should validate or look up a catalog is a hardening question outside a
comment-only unit; it is not a falsehood in the text reviewed here.

**O2 (observation) — Sensors.tsx:8** carries the same false claim a third time; correctly excluded from
this unit and named in its open line. Real follow-on work, not a rumour.

## Hostile attacks (6 named, 0 unaddressed)

1. *The edit is not comment-only* — a line inside a template literal or a runtime string could sit in the
   hunk. Failed: mechanical filter of every +/- line returned empty; hunk context shows the changed lines
   are `//` comments between `listAgentSurveyEvents` and `getAgentSensors`; no test/dist file in
   `--name-status`. (E1)
2. *The new text is false because ServeMux hands back the escaped segment, or something downstream
   normalises* — failed by the mux probe (decoded `disk/io`, `ag/1`, `../../etc/passwd`) plus source read
   of wrapper→handler→EnableSensor→Set plus the middleware chain (no name middleware). Trap recorded for
   the next reviewer: under GOPATH/GO111MODULE=off the old mux answers 404 for these patterns; the module
   builds with `go 1.22`, and `TestV1_MethodRouting` passes there, so the probe was run with
   `GODEBUG=httpmuxgo121=0` to match the shipped semantics. (E2/E1)
3. *"Catalog names are plain identifiers" is an assumption dressed as fact* — failed: all 18 catalog
   names re-quoted; none changes under encoding. (E2)
4. *"dist unchanged" hides a stale bundle* — failed: rebuild of this tree leaves `git status
   --porcelain web/dist` empty (byte-identical), and index.html's two asset hashes both resolve in the
   committed tree. (E1/E2)
5. *The suite counts are inflated or a test was dropped* — failed: 64 passed / 9 files re-ran here; the
   commit touches no test file; count matches the P31-157R baseline. (E1)
6. *The message's claim about 32aa4cf's message is true* — SUCCEEDED: it is false. This is F1. (E1)

## Recipient POV

Recipient one: the maintainer reading client.ts before trusting a sensor name. The block now answers the
only question that matters — the server does not check the name, encoding is transport hygiene — and it
does so with the exact file and symbol to check. Reading it, I could follow the cited path and land on
`a.Sensors[sensorName] = …` in one hop; that is what I did.

Recipient two: the next auditor of P31 history, who reads e5d49ed's message to learn what 32aa4cf
claimed. They will find the opposite of what the message says, and — because the message is the unit's
own account of its purpose — the corrected comment's credibility takes the hit. That is the F1 cost, and
it is why a commit-message defect is material here rather than cosmetic.

## Drift check (triple loop)

- Request drift: asked to correct one false comment, comment only. Done — nothing else touched.
- Implementation drift: none — 1 file, +4/-1, all comments, behaviour identical (suite + byte-identical dist).
- Verification drift: present, in C5. The inherited assertion about 32aa4cf's message was E4 (never
  verified) and was written up as fact. That is exactly the failure this review catches; it is now
  corrected on the record here and must be corrected in the repo's record by F1.

## Fix list (minimal, in order)

1. Do not rewrite pushed main. Land a follow-up commit whose message records the true provenance:
   the false validation claim lived in `web/src/api/client.ts:494` (added by 32aa4cf) and in
   `P31-157_CLIENT_ID_ENCODE.md:42`; 32aa4cf's commit message never carried it; P31-157R's
   "(client.ts:494, commit message)" was the source of the error.
2. No source change. The comment at client.ts:490-497 is true as shipped (C2) — leave it byte-for-byte.
3. Keep the Sensors.tsx:8 residue as its own unit (already open, O2); do not fold it into this fix.

Evidence classes: C1 E1/E3, C2 E1/E2 (live mux + store probes, plus source), C3 E1, C4 E1/E2 (re-ran),
C5 E1 (falsified from the raw object, not from a summary).
