# Q16-07R — CLOSE VERIFY: Q16 milestone close + live 0.23.0 surface

**Commit:** f4c0e65ab3351eb4b82bed68b6c0fc35dcecceeb
reviewed_by: reviewer
verdict: PASS
verdict_sha_of_head: 4dda6e0
base: 4dda6e0

unit: Q16-07R (owner: reviewer=milestone-verify)
date: 2026-12-30 UTC
repo: /opt/data/projects/MANTLE_MORPH/worktree, branch morph-w1, HEAD 4dda6e0f038ce30bc1d18781107e432650e8dc51 (== origin/morph-w1)
subject: `/opt/data/tmp/mantle/Q16/Q16-07_CLOSE.md` sha256 `e33d923605c5` (8563 B); copy `docs/reviews/Q16_MILESTONE_CLOSE.md` commit `4dda6e0`
gate: `Q16-06C_REGATE.md` PASS sha `78fa72510982`; `Q16-06_GATE.md` FIX-FIRST sha `3d07ef26a440`
mode: read-only on prod — no deploy, no restart, no CT100 write

## 1. Rows

| # | check | method | observed | result |
|---|---|---|---|---|
| 1 | `/health` version 0.23.0 | `curl /health` live | `{"go_version":"go1.25.14","status":"ok","uptime":"3h29m29.909311605s","version":"0.23.0"}` | PASS |
| 2 | `/api/match` hello.s | POST JSON `repo_path=/data/uploads/hello.s` | HTTP 200, `"count":14` | PASS |
| 3 | `/api/fingerprint/graph` hello.s | POST JSON `source_path=/data/uploads/hello.s` | HTTP 200, `node_count:2`, `edge_count:1`, `cluster_count:1`, `source:"asm-parse"`, nodes `asm/hello.s._start`, `asm/hello.s.add`, edge `_start→add type call weight 1` | PASS |
| 4 | `/api/profile` language asm | POST JSON `repo_path=/data/uploads/hello.s` | HTTP 200, `language asm` | PASS |
| 5 | CT100 container image/tag | `docker ps` + `docker inspect` via falke-ovh→pct 100 | `coder-cd01-mantle-1` image `coder-cd01-mantle:0.23.0-8123281`; inspect `0.23.0-8123281 ; 2026-12-30T07:25:48.976545284Z ; 0 ; sha256:e96dd66395ba8052de25054d51880278fc90c8e6074d634c3229fc17ff4901f3` | PASS |
| 6 | one mantle container; no 9292 residue | `docker ps -a` | one mantle row (`Up 3 hours`); `docker ps -a --format '{{.Ports}}'` matched 9292 = 0 | PASS |
| 7 | rollback tag + compose backup | `docker images`; `ls`; `grep image:` | `0.22.0-pre-q16` → `f7e758cf22dc`; `/docker/coder-cd01/docker-compose.yml.bak-pre-q16-06d-20261230T0725Z` 2616 B Dec 30 07:25; compose:80 `image: coder-cd01-mantle:0.23.0-8123281` | PASS |
| 8 | §6.4 alias claim | images table + Q16-05B §2 | `0.22.0-aa37f61` → `fcebaa074a96`; Q16-05B records 0.23.0 build image `fcebaa074a96` retagged `0.23.0-df85cd8` → pre-F1 0.23.0 image is under the `0.22.0-aa37f61` tag. Claim holds | PASS |
| 9 | §1 sha256(12) of twelve units | `sha256sum` tmp + committed, prefix-12 | all 12 identical tmp==committed==table: aa55dec44e0d, 1f968743a643, a6130123ea5d, ddd9e97bd005, f1a48d0068a8, 17a172c4f472, 15c9bcc4b7f7, 3d07ef26a440, a75761d661e0, 704665bc7af8, 68db0ff271d4, 78fa72510982 | PASS |
| 10 | named commits ancestors of origin/morph-w1 | `git merge-base --is-ancestor` for the 12 artefact commits | 067c986, 3b047df, a4548a0, efa8d32, 8014a51, f4643e2, 521fa68, d15600f, c2aa16e, 2a00f8a, 150df73, bbbab01 — 12/12 `ancestor OK` | PASS |
| 11 | version constants 0.23.0 | read files | `internal/server/server.go:18` `var Version = "0.23.0"`; `cmd/mantle/main.go:24` `const Version = "0.23.0"` | PASS |
| 12 | diff 4f4da31..HEAD = 77 files | `git diff --shortstat 4f4da31..bbbab01`; `..HEAD` | `..bbbab01` = 77 files, 5937 insertions, 816 deletions (matches close §1 exactly); `..4dda6e0` = 78 files, 6030+, 816- (the extra file is the close copy). Close states the range as `..bbbab01` | PASS |
| 13 | §4 docs lines | grep + ls | `CHANGELOG.md:10 ## [0.23.0] - 2026-12-30`; `README.md:562 ### Q16 engine + UI (v0.23.0)`; `KNOWLEDGE.md:212 ## Q16 engine + UI (v0.23.0, Q16-05B)`; `/opt/data/projects/MANTLE_MORPH/HANDOVER.md:58 ## Q16 — engine + UI unification (0.23.0 release, 2026-12-30)`; `docs/reviews/Q16*` = 13 files (12 unit artefacts + close copy) | PASS |
| 14 | "ARCHITECTURE.md absent" | `ls ARCHITECTURE.md` | `No such file or directory` | PASS |
| 15 | §5 REMOVED client-side name set diff | grep views + source read | no `toLowerCase()` name-set diff in `SimilarCompare.tsx` / `MatchView.tsx`; `SimilarCompare.tsx:17` states shared/only come from the server payload (`ov?.d1_shared`, `no?.shared`) | PASS |
| 16 | §5 internal/adapter imports dropped | grep handler_profile/persona_fromhost/morph | 0 matches in all three | PASS |
| 17 | §5 KEPT graphLayout.ts / matchLabel.ts | ls + imports | `web/src/lib/graphLayout.ts` 12989 B; `FingerprintMapV2.tsx:3 import { computeGraphLayout } from '../lib/graphLayout'`; `matchLabel.ts:11 export function scoreLabel` imported by ConfrontCompare.tsx:5, MatchView.tsx:10, SimilarCompare.tsx:6 | PASS |
| 18 | §5 STRUCTURE files exist | ls | `internal/similarity/lang_asm.go`, `internal/callgraph/asm.go`, `internal/sourceir/sourceir.go`, `internal/profiler/generic.go`, `web/src/components/Fingerprint3D.tsx`, `web/src/components/views/ConfrontCompare.tsx`, `web/src/components/views/FingerprintDecompilationPanel.tsx` all present | PASS |
| 19 | §6.1 / §5 BOOKED pipeline.go:154 | `sed -n 154p` | `profile, err := adapter.ProfileWithAdapter(effectiveRepoPath)` with fallback comment to Go profiler — stated accurately, not misattributed | PASS |
| 20 | §6.5 A17 not re-runnable | read Q16-03 A17 + Q16-06C | Q16-03 A17 = `/api/decompile {"source_path":"<nosrc dir with only .txt>"}` 422; Q16-06C records A17 not re-runnable because `/data/journey` is not the `.txt`-only fixture — attribution to Q16-03 correct | PASS |
| 21 | §2 C01-C04 | `git show c4a4c807` stat | Q16-05 theme commit 30 files all under web/; `internal/` touched = 0; no `-data-testid` removed in web diff | PASS |
| 22 | §2 D rows at Q16-06 | read Q16-06 gate table | D02 FAIL (J1 banner, F1), D08 FAIL (A04 red, F2), D01/D03–D07 PASS — as the close states | PASS |
| 23 | J1 re-walk | live UI, `/data/uploads/hello.s` | 1 Files / 15 Lines / 0 Patterns / 1 Packages, no error banner; `/api/match` 200 count 14. `Q16-07R_evidence/j1_analyze_07r.png` | PASS |
| 24 | J2 re-walk | live UI | `fp_52e3c76d3a929156`, source, asm, manifest `c5aea6f41181`, 2 nodes, 5 layer chips, canvas nonzero. `j2_fingerprint_07r.png` | PASS |
| 25 | J4 re-walk | live UI drag + wheel | yaw 35°→104°, zoom 1.00×→1.27×. `j4_drag_07r.png` | PASS |
| 26 | J6 re-walk | live UI decompile | `_start: / call add / mov rax, 60 / mov rdi, 0 / syscall`. `j6_decompile_07r.png` | PASS |
| 27 | J9 re-walk | live UI confront uploads vs anew | `composite 0.5000 = D1 0.5000 — verdict unrelated`; `shared 1 · only A 1 · only B 0 · Jaccard 0.50`. `j9_compare_07r.png` | PASS |
| 28 | J10 re-walk local | live UI confront c/a vs c/b | `composite 0.5667 = 40% D1 + 60% D2 (D3 not measured) — verdict between`; `shared 4 · only A 1 · only B 1`. `j10_confront_local_07r.png` | PASS |
| 29 | J10 re-walk URL | `POST /api/repo/clone` 200 `{"name":"anew","path":"/data/projects/anew/anew"}` then UI confront c/a vs that path | `no score — cross-language/cross-class; name overlap Jaccard 0.20 (1 of 5 declared names shared)`; chip `CROSS-LANGUAGE — name overlap only, no score`; no "GitHub URL detected" text in the confront view. `j10_confront_crosslang_07r.png` | PASS |
| 30 | J3/J5/J7/J8 not re-walked | cited | Q16-06C §3 rows + screenshots `j5_layers_regate.png`, `j7_{go,c,rust,elf}_regate.png`, `j8_github_discovery_regate.png` claim executed same session | CITED |
| 31 | subject copy vs committed copy | `sha256sum`, `wc -c`, diff | tmp `e33d923605c5…` 8563 B; committed `a43bc9e0bd17…` 8559 B; single-line delta: line 3 `**Commit:** NONE` (committed) vs `**Commit:** 4dda6e0d` (tmp) | SEE F1 |

## 2. Findings

F1 (non-blocking, bookkeeping). The committed copy `docs/reviews/Q16_MILESTONE_CLOSE.md` is not byte-identical to the sha-pinned close: sha256 `a43bc9e0bd17…` vs `e33d923605c5…`, 8559 vs 8563 B, delta is line 3 only — committed copy says `**Commit:** NONE`, tmp says `**Commit:** 4dda6e0d`. The Q15-10R precedent runs a second commit ("record commit sha … in artefact header"); no such commit exists for Q16-07. No factual claim in the close changes; the milestone state is unaffected. Brief's stated file size 8503 B is wrong — actual 8563 B.

F2 (scope note). Close §1 writes the diff as `4f4da31..bbbab01 — 77 files, 5937 insertions, 816 deletions`; reproduces exactly for `bbbab01`. At HEAD `4dda6e0` it is 78 files / 6030 insertions / 816 deletions (the +1 file, +93 lines is `docs/reviews/Q16_MILESTONE_CLOSE.md`). The close scopes the number to `bbbab01` and its header line records `HEAD bbbab01 (== origin/morph-w1 at close)`, so the claim is accurate, not stale-by-assertion.

F3 (gesture variance, not a discrepancy). J4 re-walk yaw 35→104, zoom 1.00→1.27 vs 06C's 46→115 / 1.00→1.35 — same controls respond, different gesture lengths.

F4 (method note). J10 URL leg was exercised as clone-API + UI confront on the cloned path, not through the Workspace URL input: the browser harness tab dropped to `about:blank` during the long clone wait. The UI path does exactly these two calls (view header text: "a URL is cloned via POST /api/repo/clone first"); the claim "URL B clones then CROSS-LANGUAGE chip" is confirmed.

## 3. Verdict

PASS. `verdict_sha_of_head: 4dda6e0`. All 30 content rows verified against the live 0.23.0 surface, CT100 docker state, and the repo at HEAD; one bookkeeping delta in the committed close copy's `**Commit:**` line (F1), one scope note (F2), neither alters a milestone claim.

Evidence files: `/opt/data/tmp/mantle/Q16/Q16-07R_evidence/` — j1_analyze_07r.png, j2_fingerprint_07r.png, j4_drag_07r.png, j6_decompile_07r.png, j9_compare_07r.png, j10_confront_local_07r.png, j10_confront_crosslang_07r.png, j9_confront_open_07r.png, similar_07r.png. API captures: `/opt/data/profiles/reviewer/cache/scratch/q16_07r_match.json`, `q16_07r_graph.json`.
