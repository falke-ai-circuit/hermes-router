# Q15-10R — CLOSE VERIFY: Q15 milestone close + live 0.22.0 surface

**Commit:** 1288387007576893a9309ec05e6ce300ef60061d
reviewed_by: reviewer
verdict: PASS
verdict_sha_of_head: d85f492
base: d85f492

unit: Q15-10R (owner: reviewer=milestone-verify)
date: 2026-12-29 UTC
repo: /opt/data/projects/MANTLE_MORPH/worktree, branch morph-w1, HEAD d85f492b0b668baafa717fa444273e345991c391 (== origin/morph-w1)
subject: artefacts/Q15_MILESTONE_CLOSE.md sha256 954cd15c65494f3ef8582bff30a593240dbfd956991dd8c0bd601d038a6408b4 (commit f1e5daa, header d85f492)
live: http://10.10.10.100:9191 — CT100 container coder-cd01-mantle-1

VERDICT PASS /opt/data/projects/MANTLE_MORPH/artefacts/Q15_MILESTONE_CLOSE.md 954cd15c6549 43/43 gate rows PASS; 8/8 live calls 200; 9/9 table shas match; 8/8 commits on origin/morph-w1
SHAPE none — review artefact only, no code added

RECIPIENT EXPERIENCE: used the live service (health, /, bundle, login, 3 fingerprint + 1 similar + 4 compare calls against /data/journey fixtures), inspected CT100 docker state via falke-ovh → pct exec 100, fetched origin/morph-w1 and checked ancestry, recomputed sha256 on disk.

## 1. Live /health and GET /

| probe | observed |
|---|---|
| GET /health | `{"go_version":"go1.25.14","status":"ok","uptime":"1h32m57.68s","version":"0.22.0"}` |
| GET / | 200, 459 B, references `assets/index-BVdwkgcu.js`, `assets/index-DSrPgFql.css` |
| GET /assets/index-BVdwkgcu.js | 200, 346445 B, sha256 `7c7e2e1f2d3a75a63226f279b7fd29c17853c7721ec19fe6c8f0a5fcd5f7bbaf` (== Q15-09 §4 recorded bundle sha) |
| GET /api/fingerprints?limit=200 | 200, count 75 |

PASS.

## 2. Live compare on staged /data/journey fixtures (all 4 calls HTTP 200)

Fixtures present: `/data/journey/{c,rust,elf}` (docker exec ls: c/a, c/hello, rust/pa, elf/hello_dbg, hello_strip, hello_opt2, …).

| call | lang_a / lang_b | composite | verdict | error |
|---|---|---|---|---|
| C vs C (`c/a` vs `c/hello`) | c / c | 0.9333333333333332 | near | — |
| C vs Rust (`c/a` vs `rust/pa`) | c / rust | null | not-measured | `cross-language compare refused: lang_a=c lang_b=rust` |
| stripped ELF vs debug (`hello_strip` vs `hello_dbg`) | binary / binary | null | not-measured | `a: no function symbols (stripped ELF): D1/D2 not measured` |
| binary pair (`hello_dbg` vs `hello_opt2`) | binary / binary | 1 | near | — |

Every response: top-level keys exactly `['comparison','fingerprint_a','fingerprint_b','match']`; `comparison` keys `['fingerprint_a','fingerprint_b','identical','layer_diffs','summary']` (no `overall_similarity`); `match` carries `lang_a`/`lang_b`.

Live journey steps 3-6 re-run: fingerprint C → `visual.language=c` (2383 B); Rust → `visual.language=rust` (2330 B); ELF → `visual.format=elf arch=amd64 language=c++` (4920 B); similar from `c/a` → `source.language=c`, count 2, `ranked_by=composite`, `not_measured=[]`. All 200.

PASS.

## 3. CT100 docker state (via falke-ovh → `pct exec 100`)

| item | observed |
|---|---|
| coder-cd01-mantle-1 | Image sha256:f7e758cf22dc…, Config.Image `coder-cd01-mantle:0.22.0-aa37f61`, running, StartedAt `2026-12-29T19:27:34.135384705Z`, RestartCount 0, ExitCode 0 |
| mantle containers (`docker ps -a --filter name=mantle`) | only `coder-cd01-mantle-1` |
| port | 9191/tcp only; `ss -lntp` on 9292/9393 → `PORT_9292_9393_FREE` |
| volumes | `docker volume ls \| grep -i canary` → `NO_CANARY_VOLUME` (mantle data volume is `mantle_mantle-builds`/`coder-cd01_mantle-builds`; no `mantle-canary-data`) |

PASS.

## 4. Rollback

| item | observed |
|---|---|
| `/docker/coder-cd01/docker-compose.yml.bak-pre-q15-09-20261229T1926Z` | exists, 2616 B; line 80 `image: coder-cd01-mantle:0.21.0-e6d5ee8`; diff vs live compose = that line only (`0.21.0-e6d5ee8` → `0.22.0-aa37f61`) |
| tag `coder-cd01-mantle:0.21.0-e6d5ee8` | exists, image `9fac3a81c69d` (= sha256:9fac3a81c69d…, matches close §3 "from-source rebuild sha256:9fac3a81…") |
| tag `coder-cd01-mantle:0.22.0-aa37f61` | exists, image `f7e758cf22dc` (== running container image) |

PASS.

## 5. Close evidence table against primary evidence

| check | observed |
|---|---|
| 9 artefact sha256 (12) in §1 table | all 9 recomputed on disk in /opt/data/projects/MANTLE_MORPH/artefacts/ — exact match: 1617d48a59ea, d74fa03df59f, 5beaddba18f5, ca2a06c4de6a, e2da22d9e08b, 82b1e3bd6e30, 2cd1e0579161, 58f2ec0431a0, ee25b000b412 |
| commits fbaa71b, 104bdc6, 2b9dbf1, 3a62887, daf6603, ada5af9, f1e5daa (and d85f492) | all present and ancestors of origin/morph-w1 (git merge-base --is-ancestor) |
| version constants | `internal/server/server.go:18` = "0.22.0"; `cmd/mantle/main.go:24` = "0.22.0" |
| gate rows Q15-07 | artefact header `verdict: PASS`, `verdict_sha_of_head: 273eae9e3219`; 43 row lines (C1-C16, R1-R8, B1-B11, D1-D8), 43/43 contain PASS, 0 FAIL |
| Q15-07..daf6603 delta | CHANGELOG/KNOWLEDGE/README/main.go/server.go + spec copy (594 lines) + gate artefact; go.mod/go.sum untouched; no code beyond 2 version constants |
| DOCS (§4) | CHANGELOG `## [0.22.0] - 2026-12-29` at :10; README `### Multi-language fingerprints (v0.22.0)`; docs/spec-multilang-2026-12-29.md = 594 lines; KNOWLEDGE section in worktree (:181) and project root (:101); HANDOVER Q15 section (:48) |
| LEGACY+STRUCTURE (§5) | Q15-scoped grep (similarity, github, profiler, fingerprint, handler_similar.go, handler_fingerprint.go, no tests) → exactly 1 hit: handler_fingerprint.go:517 "legacy comparison object"; ARCHITECTURE.md absent (`ls` → No such file); handler_similar.go fallback and GoProfiler still live |
| open item 1 | `internal/adapter/cpp_adapter.go:26 func (a *CppAdapter) Name() string { return "cpp" }`; universal_profiler.go:22 `adapter.Name()` → /api/profile "cpp" for C confirmed in source |
| open items 2-3 | release-tag lesson in Q15-09 §9; deferrals X-1..X-8 consistent with Q15-02/Q15-08 |

PASS.

## 6. Claims not independently reproduced

- §2 exact timings of the parent spot-rerun (`ok 0.086s` similarity, `ok 7.335s` server) are historical; same 5 tests re-run at d85f492: `TestCrossLanguageRefused`, `TestBinaryStrippedNotMeasured`, `TestGoTreeUnchangedByDispatch`, `TestSelectFilesParityWithFileSet`, `TestCompareResponseHasMatchNoOverallSimilarity` all PASS (0.371s similarity pkg, 6.166s server pkg).
- Q15-07 full gate suite timings (similarity 118.6s, fingerprint 0.3s, server 292.9s) were not re-run in this unit; gate artefact rows were checked as recorded evidence.
- D6 live probe (total_count 26036) is a live GitHub count, time-varying — not re-probed.
- Close header line 10 `HEAD ed57248 (== origin/morph-w1 at close)` is the parent of the close commit; at the reviewed head origin/morph-w1 is d85f492. Self-reference staleness only, not load-bearing.

## 7. Nemesis gate (hostile attacks)

1. Service could be old code reporting a new version string → refuted: only 0.22.0 behaviour returns `match.lang_a/lang_b`, cross-language error, stripped-ELF side naming, ELF rail; image id f7e758cf22dc matches build.
2. Tag retagged / rollback target dead → refuted: running image id equals built id; rollback tag resolves to 9fac3a81c69d; backup compose names 0.21.0-e6d5ee8.
3. Evidence table shas/commits stale or unpushed → refuted: 9/9 shas recomputed; 8/8 commits ancestors of fetched origin/morph-w1.
4. Stored journey JSON vs real endpoint → refuted: 8 fresh live calls reproduce every row word-for-word.
5. Canary residue → refuted: one mantle container, no canary volume, 9292/9393 free.

## 8. Drift check

- Request drift: brief asked verify close + live surface read-only, commit artefact copy — done, no prod change.
- Implementation drift: checks performed exactly on the listed surfaces (no substitute evidence).
- Verification drift: live HTTP + docker inspect + git ancestry + on-disk sha; gate suite not re-derived (out of unit scope, and not claimed).

## 9. Verdict

PASS — the Q15 close artefact reproduces against primary evidence: live 0.22.0 surface (health, bundle, compare semantics, docker state, rollback) and every table row. Non-reproducible items are non-load-bearing (historical timings, time-varying live counts, a one-line self-reference).
