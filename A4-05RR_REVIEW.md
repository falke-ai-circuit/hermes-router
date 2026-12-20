# A4-05RR — M4 re-gate #2 (Templates & OVA) at a4-05rf c56c973

```
unit: A4-05RR | gate: M4 re-gate #2 | verdict: PASS | verdict_sha_of_head: c56c973
reviewed_by: reviewer | reviewed_at: 2026-12-20 01:38 UTC
**Commit:** c56c973fa692db5407284f811b2be9e642228305 (unit record) ; code d583d5d9154e2720a4001fbcde6c81cc20fc2fe7
**Prior gate:** /opt/data/tmp/anchor/M4/A4-05R_GATE.md — FIX-FIRST @ 2f13218 (code 162ee99)
**Artefact:** /opt/data/tmp/anchor/M4/A4-05RR_GATE.md
**Review copy:** REVIEWS/16-reviewer.md, branch a4-05rr-reviewed cut from c56c973 (pushed origin)
```

branch reviewed: `a4-05rf` = origin/a4-05rf = c56c973 (`git ls-remote` verified); working tree clean (0 porcelain lines).
toolchain: PATH=/opt/data/sdk/go1.23.12/bin, GOROOT=/opt/data/sdk/go1.23.12, go1.23.12.
remediation scope (`git diff --name-only 2f13218..c56c973`): `.workflow/{A4-05F,A4-05RF,A4-07,A4-07F,A4-08,A4-08R}.md`, `docs/knowledge/{graph.json,INDEX.md}`, `tools/kg/main.go` — no product code, no web code.

## Verification at c56c973

| Item | Command / check | Evidence | Result |
|---|---|---|---|
| F1 kg-check | `make kg-check GO=go` | `kg-check OK`, exit 0 | PASS |
| F1 fresh regen | `go run ./tools/kg -root . -out-dir <tmp>` + `cmp` | committed graph.json and INDEX.md **byte-identical** to fresh regen; `kg: 783 nodes, 900 edges`; INDEX `Nodes: 783 · Edges: 900` | PASS |
| F1 node drop | diff nodes/edges 2f13218 vs c56c973 | 783 vs 791 = −8 docs (REVIEWS/02,03,04,08,09,10,11,12), 0 nodes added; 900 vs 968 = −68 edges, **0 removed edges not incident to REVIEWS docs**, 0 edges added; remaining 9 doc nodes = ARCHITECTURE, CHANGELOG, README, SPEC, deploy/lxc-setup, docs/DEPLOY, docs/RELEASES, docs/pve-capabilities, internal/console/assets/README (all product docs intact) | PASS |
| F1 skip correctness | `tools/kg/main.go:105-110` | `if rel == "REVIEWS" { return filepath.SkipDir }` inside the WalkDir callback, `rel` relative to absRoot (root only), placed beside the existing `web/dist`/`web/node_modules`/`docs/knowledge` skips (L101); no other path named REVIEWS affected | PASS |
| F2 A4-05F.md | header vs gate | `reviewed_by: reviewer / verdict: PASS / verdict_sha_of_head: 21bd07a`; 21bd07a ancestor of c56c973 (merge-base exit 0); A4-05R re-verified its F2/F3 closed (annotation on file) | PASS |
| F2 A4-07.md | header vs gate | `reviewer / PASS / 90f8490`; 90f8490 ancestor (exit 0); at 90f8490 the recorded verdict (A4-08_GATE, REVIEWS/14) was **FIX-FIRST** — see F2 below | LOW (F2) |
| F2 A4-07F.md | header vs gate | `reviewer / PASS / 2f13218`; 2f13218 ancestor (exit 0); matches A4-08R_GATE `PASS @ 2f13218 (code 162ee99)` | PASS |
| F2 A4-08.md | header vs gate | `reviewer / FIX-FIRST / 90f8490 (unit record; code 725de74)`, artefact /opt/data/tmp/anchor/M4/A4-08_GATE.md (copy REVIEWS/14-reviewer.md @ 4291e8a, exists, ancestor); matches A4-08_GATE header verbatim | PASS |
| F2 A4-08R.md | header vs gate | `reviewer / PASS / 2f13218 (unit record; code 162ee99)`; matches A4-08R_GATE header verbatim; artefact pointer sha issue — see F1 below | LOW (F1) |
| A4-01..A4-04 headers | `merge-base --is-ancestor` | A4-01 reviewer/PASS/76271f2, A4-02 reviewer/PASS/a4fb306, A4-03 reviewer/PASS/d026d9e, A4-04 reviewer/FIX-FIRST/c1f8805 — all four exit 0 | PASS |
| theme tokens | grep at head | `web/src/index.css:8` `--accent: #008a00; --accent-hover: #005700; --accent-dim: #0b771a`; `web/tailwind.config.js:15` accent block | PASS |
| formatBytes wired | grep at head | `FleetPage.tsx:9,288,295`; `VmDetailPage.tsx:12,239,244,289`; `TemplatesPage.tsx:19,406,409,489` | PASS |
| A4-08R review copy byte-equal | `git show b2cd862:REVIEWS/15-reviewer.md \| diff - A4-08R_GATE.md` | diff exit 0 | PASS |

SHAPE: the only added code is an early-return guard inside the existing WalkDir callback (`tools/kg/main.go:105-110`); no new file, function, or parallel helper. `SHAPE none`.

## Suites at c56c973 (re-run by this review)

| Suite | Command | Result |
|---|---|---|
| kg | `make kg-check GO=go` | exit 0 — `kg-check OK` |
| Go build/vet | `go build ./... && go vet ./...` | exit 0 |
| Go test (run 1) | `go test ./... -count=1` | **exit 1** — `internal/api` 132.140s FAIL `TestDeployStreamSSEEmitsAndReplays` (handlers_deployments_test.go:284 SSE event types = map[log:true progress:true stage:true], `done` missing) — see F3 |
| Go test (run 2) | `go test ./... -count=1` | exit 0 — cmd/anchor 6.328s, api 169.586s, auth 1.555s, console 0.010s, helpers 14.173s, inspect 0.078s, jobs 94.190s, pve 0.050s, store 44.523s, version 0.025s (10 ok + 9 no-test-files) |
| flake isolation | `go test ./internal/api -run TestDeployStreamSSEEmitsAndReplays -count=1` ×3 | PASS 1.33s / 1.53s / 2.58s |
| web build | `cd web && npm run build` | exit 0 — vite 5.4.21, css 21.67 kB, built 1.56s |
| vitest | `cd web && npx vitest run` | exit 0 — Test Files 14 passed (14), Tests 88 passed (88), 10.57s |

## Findings

- **F1 (LOW, non-blocking) — `.workflow/A4-08R.md:6` review-copy sha does not resolve in this repo**: `artefact: /opt/data/tmp/anchor/M4/A4-08R_GATE.md (copy REVIEWS/15-reviewer.md @ 5dabb68)`. `5dabb68` is not an object in the ANCHOR repo (`git cat-file -t 5dabb68` → invalid). It is the commit of `A4-08R_REVIEW.md` in the hermes_router repo (`/opt/data/plugins/hermes_router` HEAD 5dabb68, content byte-equal to A4-08R_GATE.md); the ANCHOR copy `REVIEWS/15-reviewer.md` is at `b2cd862` on `a4-08r-reviewed` (pushed, content byte-equal to A4-08R_GATE.md). The verdict/sha pair itself (PASS @ 2f13218, code 162ee99) is correct. Exact fix: replace `@ 5dabb68` with `@ b2cd862` on a4-08r-reviewed (or write both: `REVIEWS/15-reviewer.md @ b2cd862; hermes_router A4-08R_REVIEW.md @ 5dabb68`).
- **F2 (LOW, non-blocking) — `.workflow/A4-07.md:7-8` binds PASS to the sha whose recorded verdict was FIX-FIRST**: `verdict: PASS / verdict_sha_of_head: 90f8490`. A4-08_GATE (REVIEWS/14) records `verdict: FIX-FIRST | verdict_sha_of_head: 90f8490`; the PASS came from A4-08R @ 2f13218 via the A4-07F remediation (the file's own comment says so). Chain convention keeps the original unit at the verdict recorded at its head (cf. `.workflow/A4-04.md` still FIX-FIRST). Exact fix: set `verdict: FIX-FIRST / verdict_sha_of_head: 90f8490` and add `# remediated by A4-07F; PASS @ 2f13218 per A4-08R` (or bind `verdict: PASS / verdict_sha_of_head: 2f13218` if the header is meant to state final state).
- **F3 (LOW, non-blocking) — load-sensitive flake in the gate suite, pre-existing**: `internal/api/handlers_deployments_test.go:245-281` `TestDeployStreamSSEEmitsAndReplays` failed in full-suite run 1 at c56c973 (5s HTTP client timeout, `done` event not reached while the api package ran 132s under parallel load); full-suite rerun exit 0 and isolated 3/3 pass. Product code is unchanged between 2f13218 and c56c973, so this is not a regression of the remediation. Exact fix: raise the 5s client timeout / read the persisted events via the store instead of relying on the stream finishing in 5s.
- **F4 (INFO, carried — not reopened)**: live M4 acceptance (template convert, OVA `tar tf`, import boot) still NOT RUN — no reachable PVE host. Recorded as carried, non-blocking.

## Verdict

**PASS** @ `verdict_sha_of_head c56c973` (code d583d5d). F1 of A4-05R is closed with a root-cause fix: `tools/kg` now skips root `REVIEWS/` (`tools/kg/main.go:105-110`), committed graph and INDEX are byte-identical to a fresh regen (783 nodes / 900 edges), and the 791→783 node drop is fully accounted for by the 8 REVIEWS doc nodes and 68 REVIEWS-incident edges with zero product docs lost. F2 headers are bound with reviewer/verdict/sha ancestors of the head and match the gate artefacts on verdict and sha; two LOW record-accuracy defects remain (F1/F2 above) and one pre-existing test flake is named (F3). Suites: kg-check exit 0, Go build/vet exit 0, go test exit 0 (rerun; one flaky failure in run 1), web build exit 0, vitest 14/88 exit 0. Accent #008a00 / formatBytes on FleetPage+VmDetailPage / A4-01..A4-08R chain re-verified at the head. **M4 may close**, with F4 (live acceptance) carried as the open item.

A4-05RR PASS — /opt/data/tmp/anchor/M4/A4-05RR_GATE.md · verdict PASS @ c56c973 · suite kg-check exit 0 (783/900 byte-identical regen), go test exit 0, web build exit 0, vitest 14/88 exit 0 · open: live M4 acceptance not run (no reachable PVE host)
