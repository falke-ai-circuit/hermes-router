```
unit: P32-01G
owner: reviewer
sha: a342b9a2ec2d1852529b45020506886074ff8177 (main)
suite: git rev-parse/log/diff/show exit 0; grep json:"server" -> 6 sites exit 0; grep Contains(.*"/ws") -> 5 hits exit 0; grep AgentSec cmd/probe/config.go -> 0 hits exit 0; sha256sum findings == ac674c19… exit 0; grep -c "Connected." sup.log -> 14681, grep -c "agent connected" srv.log -> 0
reviewed_by: reviewer
verdict: PASS
verdict_sha_of_head: a342b9a2ec2d1852529b45020506886074ff8177
open: none blocking — F1 closed; P32-02 may start from A25-A33 / B1-B13 as amended; supervisor 1006 storm stays UNPROVEN in the doc (OPEN ITEM, cause not asserted)
```

# P32-01G — reviewer re-gate: amended P32-01 findings at a342b9a (F1 fix)

VERDICT PASS /opt/data/tmp/probe123/P32/P32-01_FINDINGS.md a342b9a2ec2d1852529b45020506886074ff8177 V1 124, V3 1/1, drop 0/124, supervisor 124.

Reviewed artefact: `.workflow/analyst/P32-01_FINDINGS.md` at `a342b9a` = `/opt/data/tmp/probe123/P32/P32-01_FINDINGS.md`,
259 lines, 29561 B, sha256 `ac674c192525d2eebe16dccc77e93663ff9233ec410095deb03831c256a64436` (re-hashed, identical both copies).
Repo `/opt/data/workspace-operative/probe`, branch `main`, HEAD `a342b9a2ec2d1852529b45020506886074ff8177`,
tree clean. Diff `a8b88a7..a342b9a`: ONE file, +51/-5 (`git show --stat`). No mutation made to the product repo.

RECIPIENT EXPERIENCE: I read the amended document and the diff at head, opened every line cited by the new rows
in `cmd/probe/main.go`, `cmd/probe/config.go`, `cmd/probe/connect.go`, `cmd/probe-client/main.go` and
`internal/agent/agent.go`, re-ran the two count greps at head, and inspected the analyst's own run logs
(`/opt/data/profiles/analyst/cache/scratch/p32f/{sup.log,srv.log,probe-bin}`) for the quoted numbers.

SHAPE none — the unit edits a measurement document; no code is added to the product repo.

## G1 — F1 rows A25-A33, B13 — every row matches the line it cites (E1)

| row | claim | line at a342b9a | verdict |
|-----|-------|-----------------|---------|
| A25 | main.go:141 `json:"server"`, :148 `Server: uc.Client.Server`, fields :141-146 | 141 tag, 148 assignment, 142-146 token/name/mode/permissions/config_path | matches |
| A26 | main.go:284, :291 second wrapper, fields :284-289 | 284 tag, 291 assignment, 285-289 same 5 fields | matches |
| A27 | main.go:383 factory schema, factory opens :381, fields :383-389 | 381 `RegisterFactory("connect", …)`, 383 tag, 384-389 5 fields + `E2EEnabled` | matches |
| A28 | main.go:408-411 `url := c.Server`, `!strings.Contains(url, "/ws")`, trim+suffix | 408-411 exact | matches |
| A29 | main.go:415 `URL: url`, agent.Config :412-423 | 412 `ac := agent.Config{`, 415 `URL: url`, 423 `}` | matches |
| A30 | main.go:422 `resolveE2EEnabled(true, c.E2EEnabled)`, comment :420-421, wrappers carry no e2e_enabled | 420-421 comment, 422 expr; wrapper structs 141-146 and 284-289 have no e2e_enabled field | matches |
| A31 | config.go:280 `Relay.Upstream = RelayUpstreams{uc.Client.Server}`, gate :279 | 279 `if len(uc.Relay.Upstream) == 0 && uc.Client != nil`, 280 assignment | matches |
| A32 | config.go:295 `startConnect := uc.Client != nil && uc.Client.Server != ""` | 295 exact | matches |
| A33 | config.go:343 `URL: c.Server`, agent.Config :340-… | 340 `cfg := agent.Config{`, 343 `URL: c.Server` | matches |
| B13 | config.go:53-74 `ClientConfig` has no agent_sec field; `grep -n 'AgentSec\|agent_sec' cmd/probe/config.go` → 0 | struct opens 53, closes 74; grep → 0 | matches |

The doc's one delta note is correct: the prior review wrote main.go:421-422 for the E2E default; at head the
comment is :420-421 and the expression is :422.

## G2 — Counts — both match the head (E1)

```
$ grep -rn 'json:"server"' --include=*.go cmd internal | grep -v _test | wc -l
6
   cmd/probe-client/main.go:138, cmd/probe/config.go:54, cmd/probe/connect.go:31,
   cmd/probe/main.go:141, cmd/probe/main.go:284, cmd/probe/main.go:383
$ grep -rn 'Contains(.*"/ws")' --include=*.go cmd internal | grep -v _test | wc -l
5
   probe-client/main.go:449, probe/config.go:242, probe/connect.go:234, probe/main.go:409, internal/agent/agent.go:2064
```

agent.go:2064 is inside `handleReconfigure` (`newURL := params.ServerURL`, server-pushed, :2063-2066) — not a
config schema, exactly as the doc says. The document's numbers (4 `/ws` config sites, 6 tags) match head.

## G3 — Amendments — present with the head basis (E1)

- A21 now reads: "NOT consumed by `probe connect` / `probe-client` (measured: clientD, exit 1, § D2) but IS
  consumed by `probe supervisor --config` (measured: connect mode started, dials ws://127.0.0.1:7799, § E1)".
- D2 amended to the same effect (refusal is entrypoint-specific) and § E1 was added with the quoted run:
  `timeout 8 ./probe-bin supervisor --config clientD2.json` → EXIT=124; sup.log:2 connect mode started, :13
  Connecting to ws://127.0.0.1:7799/ws, :14-15 Connected. then 1006.
- Header records `head_at_fix: a8b88a7990ae167a02abb3b03def68d2a015b784 (main)`, `amended_by: P32-01F (F1
  fix-first from P32-01R_REVIEW.md § V5)`, `measured_at: 2026-12-23 (UTC)`.
- `reviewed_by: pending-P32-01G`, `verdict: NEEDS-REVIEW` left for this gate to fill — expected.

## G4 — Supervisor storm carried as UNPROVEN (E1)

Document § "OPEN ITEM (unproven — for P32-02, not a finding)" states both counts (reviewer 13627, analyst 14681
in 8 s), the server log observation, then "CAUSE NOT VERIFIED: three candidate explanations remain open" and
"until then this is an observation, not a finding, and it must not be cited as a root cause." The P32-02 leg is
named as the measurer. I verified the analyst's log on disk: `grep -c "Connected\." sup.log` → 14681;
`grep -c "agent connected" srv.log` → 0; srv.log:11-15 carry `[server] expected relay registration on channel 0,
got channel <nonzero>`. No other section cites the storm or E2E posture as a cause: grep `storm|CAUSE|root cause`
returns only the OPEN ITEM block plus the pre-existing KI-1 (line 188), which is the measured zero-delay redial
finding from the 7799 live drop, not a storm root cause.

Minor wording nuance, non-blocking: A30's "the factory always sees nil" is true of the two auto-start wrappers
it describes; a supervisor config started through the management API (`POST /api/mgmt/start`, main.go:191) can
pass `e2e_enabled` directly to the factory struct (main.go:389). The row as written is scoped to the wrappers
and does not affect the E2E-default landing-site fact.

## G5 — No regression (E1)

`git diff --unified=0 a8b88a7..a342b9a` hunks land only at: doc lines 9 (header reviewed_by → pending, plus
head_at_fix/amended_by), 40 (A21), 44-59 (A25-A33 + count corrections), 79 (B13), 146 (D2), 151-171 (§ E1 +
OPEN ITEM), 232 (NOT CHECKED item 2 correction), 252-258 (commands block additions). The five deleted lines are
exactly those four replaced lines and the closing code fence. No hunk touches § C1-C4 (lines 88-126), § D1
(131-141) or the five-field deliverable (172-229). V1 (7799 count 0 / EXIT=124), V2 (no client `servers` tag),
V3 (clientC/clientD EXIT=1, no unknown-key warning) and V4 (live drop 1006 → immediate attempt 1 → reconnect on
the same token) stand on unchanged text; the NOT CHECKED correction (three separate agent.Config construction
sites, not one shared build) matches my prior § V6 reading.

## Hostile attacks

1. **Row cites a line that says something else** — checked all ten rows line by line at head; all match, including
   the field-range claims for the two wrappers and the factory.
2. **Counts were adjusted to fit the fix** — re-ran both greps at head: 6 and 5, and the 5th hit is genuinely
   `handleReconfigure` at agent.go:2064.
3. **Storm quietly promoted to a finding** — the OPEN ITEM header, the "CAUSE NOT VERIFIED" sentence and the
   "must not be cited as a root cause" clause are in the document; no other section asserts a cause.
4. **Fix weakened a falsifier** — diff hunk list shows C1-C4/D1 untouched; the only published claim edits are
   A21, D2 and NOT CHECKED item 2, all directional (they add the consumer, not subtract evidence).
5. **Analyst log numbers are E4** — checked their scratch directly: sup.log 14681 `Connected.`, srv.log 0
   "agent connected" and the relay-registration lines at srv.log:11-15.

## Verdict — PASS

F1 is closed: the unified-config/supervisor consumer path is now named with file:line (A25-A33), the pin-absent
fact is recorded (B13), counts match head (4 /ws config sites, 6 json:"server" tags), A21/D2 state the measured
supervisor consumption, and the storm is fenced as UNPROVEN. No new gap found. P32-02 may start from the
A25-A33 / B1-B13 list as amended.
