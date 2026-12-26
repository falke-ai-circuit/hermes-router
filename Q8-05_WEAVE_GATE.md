**Commit:** 68c82266d8c9a179882c8cc8e5d5d6e5fc94de67
reviewed_by: reviewer
verdict: PASS
verdict_sha_of_head: 68c82266d8c9

# Q8-05 — gate Q8-04 (weave entry wired from host main(), Q8-03 startup-hijack fix)

unit: Q8-05 (owner: reviewer=gate-q8-04) | judged: Q8-04 at `68c82266d8c9a179882c8cc8e5d5d6e5fc94de67`
(`== git rev-parse HEAD == git rev-parse origin/morph-w1` in
`/opt/data/projects/MANTLE_MORPH/worktree`, branch `morph-w1`)
artefact under gate: `artefacts/Q8-04_WEAVE_ENTRY.md` == `docs/reviews/Q8-04_WEAVE_ENTRY.md` in 68c8226, 10266 B

## 0. Record defects (noted, not charged — per brief)

1. Q8-04 artefact carries NO close header (`**Commit:**` / `reviewed_by` / `verdict*` lines absent from its head).
2. The coder child's final turn read "STATUS: INCOMPLETE … no commit, no artefact". Disproved on disk: commit
   `68c8226` exists and is pushed (`origin/morph-w1` == `68c82266…de67`), 7 files, tests green (V2).
3. Observation at gate time, unrelated to 68c8226: worktree carries uncommitted `M internal/vt/scanner.go`
   and `?? internal/server/vt_key.go` (no vt file is in 68c8226's diff; `go list -deps ./internal/merger` has
   0 `internal/vt` deps, so V2's test is unaffected). Left untouched; this review staged only its own artefact.

## 1. Per-item verdict table

| Item | What was checked | Verdict | Evidence class |
|------|------------------|---------|----------------|
| V1 diff | `git show --stat 68c8226` + diff of merger.go / inject.go / merger_entry_test.go / CHANGELOG / version files | PASS (1 factual slip, §2.1) | E1 (own git show) |
| V2 suite | `go test ./internal/merger/...` from worktree, go1.23.12 | PASS — `ok … internal/merger 2.662s` | E1 (ran it) |
| V3 A1 claims | R1–R4 + both binary sha256 re-run on CT100 `mantle-restore-1` | PASS — all four byte-identical as claimed; shas match | E1 (own runs) |
| V4 negative control | `go tool nm` on both binaries; merged tree static; runtime HTTP+SIGTERM order | PASS — symbol present, imported+called at end of main, entered only after host serves | E1 (nm + re-ran) |
| V5 design question | `Entry()` at end of host main vs concurrent start | ACCEPTABLE for this unit (open design item, non-blocking) | E1/E2 |

## 2. Evidence

### 2.1 V1 — diff at 68c8226 (E1)

`git show --stat 68c8226`: 7 files, 372 insertions(+), 77 deletions(-) —
`CHANGELOG.md`, `cmd/mantle/main.go`, `docs/reviews/Q8-04_WEAVE_ENTRY.md`, `internal/merger/inject.go`,
`internal/merger/merger.go`, `internal/merger/merger_entry_test.go`, `internal/server/server.go`.
No payload file, no host (mtail) file.

- renamed entry: `merger.go` `mainFnRe := regexp.MustCompile(`(?m)^func main\(\)`)` → when `emitEntryShim`,
  `content = mainFnRe.ReplaceAllString(content, "func Entry()")`; the `os.WriteFile(shimPath, …"func init() { main() }"…)`
  block is deleted and replaced by `m.entryWired = true`. `git grep "init() { main() }" 68c8226 -- '*.go'`
  returns only the two test assertions, no emitter.
- host main wiring: `wirePayloadBlank` sets `skipPath = hostModule + "/" + m.entryDestPkg` and `continue`s it from the
  blank-import list, then adds a NAMED import (`addNamedImport(content, pickImportAlias(content, m.entryPkgName), importPath)`)
  and `injectCallIntoFunc(content, "main", fmt.Sprintf("%s.Entry()", alias), "end_of_func")`. New helper `pickImportAlias`
  in the same file (suffix `Entry1..n` on collision).
- `inject.go`: `injectCallIntoFunc` gains `case "end_of_func": idx = len(stmts)` — appended to the target func body.
- test: fails on any `func init() { main() }`, requires `func Entry()` and no `func main()` in the relocated entry
  package, requires the host main to import the entry path and contain `.Entry()` after `func main()`.
- CHANGELOG: `## [0.20.1] — 2026-12-26 (Q8-04 weave entry)` with the three Fixed bullets. Version strings at 68c8226:
  `cmd/mantle/main.go:24 const Version = "0.20.1"`, `internal/server/server.go:18 var Version = "0.20.1"` — in sync.
- **Slip (non-blocking)**: the brief and the Q8-04 artefact both say the bump was 0.20.0 → 0.20.1 in *both* files.
  At the parent (`68c8226^`) `server.go:18` was `"0.19.12"`, not `"0.20.0"`; this commit moved it 0.19.12 → 0.20.1,
  thereby restoring the sync. End state is correct; only the prior value is misstated.

### 2.2 V2 — suite (E1)

From the worktree, `export PATH=/opt/data/sdk/go1.23.12/bin:$PATH; go test ./internal/merger/...`:

    ok  	github.com/falke-ai-circuit/mantle/internal/merger	2.662s

(`go vet ./internal/merger/...` clean, rc 0.) Orchestrator's recorded run: `ok internal/merger 18.430s`,
2026-12-26 — same package, both ok.

### 2.3 V3 — A1 probe claims re-run (E1; container toolchain go1.25.14)

Host: `ssh -i /opt/data/.ssh/hostinger_key root@falke-ovh.taile20c3e.ts.net` →
`pct exec 100 -- docker exec mantle-restore-1`. `/tmp/q804/{stock,twin}` were present but mode 0644 (not
executable); copied to `/tmp/q805/` and `chmod +x` (copies, sha256 unchanged):

    sha256sum stock twin
    2a01377d000e37ba7759bc5f2abda8f7f2ede61ae4ba037a34e2be14e87a4a1c  stock   (19642856 B)
    ea68c44d5da8613e86e314e7e4359355cfefc2f59ad1db92ff17d8941e71a180  twin    (22650289 B)
    sha256sum /tmp/mantle-q804
    7272dea160910c0be4a722a77e69df300c035574dad7db71ee2aabfc3cb44f2b  (/tmp/mantle-q804 -version → MANTLE v0.20.1)

Both shas match the artefact verbatim. Probes (`progs/simple.mtail` 44 B, `input.log` = alpha/beta/gamma):

    R1  ./-version         stock rc 0, out 128 B, err 0 | twin rc 0, out 128 B, err 0 → cmp IDENTICAL
    R2  ./-h               stock rc 0, out 0, err 5313   | twin rc 0, out 0, err 5313   → cmp IDENTICAL
    R3  ./-nosuchflag      stock rc 2, out 0, err 5356   | twin rc 2, out 0, err 5356   → cmp IDENTICAL
    R4  -progs … -logs … -one_shot -one_shot_format=json -port 0
                           stock rc 0, out 321 B, err 0 | twin rc 0, out 321 B, err 0
                           cmp after s/"Time": <digits>/"Time": T/ → IDENTICAL; "Value": 3 in both (grep -c = 1 each)

R1 head: `mtail version invalid:-use-make-to-build git revision invalid:-use-make-to-build go version go1.25.14 go arch amd64 go os linux`.
All four claims hold, re-run from primary (not taken on the artefact's word).

### 2.4 V4 — negative control (E1)

- `go tool nm /tmp/q804/twin | grep internal/asset.Entry` →
  `a971a0 T github.com/google/mtail/internal/asset.Entry`; same grep on `/tmp/q804/stock` → 0 matches.
- Merged tree `/tmp/mantle-merge-2269273042` (`cmd/mtail/main.go`):
  line 25 `asset "github.com/google/mtail/internal/asset"` (named import),
  line 118 `func main() {`, line 294 `asset.Entry()` as the last statement before the closing brace;
  `grep -rn "func init() { main() }" $M --include=*.go` → 0 hits; `grep -rn "func init()" $M/internal/asset/*.go` → 0 hits;
  `internal/asset/asset_check_2.go:265:func Entry()` (the only `Entry`/`main`/`init` decl in that package).
- Runtime (my re-run, container): twin `-progs … -logs … -port 18222` → HTTP 200 on /variables, process alive,
  0 "PROBE Client" lines before SIGTERM; after SIGTERM `wait` rc 1, 1 banner line, 2800 B stderr
  (`PROBE Client v1.20.13 … Error: flag provided but not defined: -progs`), payload log side-effect file
  `/tmp/q805/logs/probe-client-20261226-163845.log` created. stock on 18221: HTTP 200, SIGTERM rc 0, 0 banner,
  0 stderr. So the entry is reached only after the host has served, and only on main unwind.
  (An earlier trial on port 18106 aborted with `bind: address already in use`; discarded, not counted.)

### 2.5 V5 — end-of-main call: verdict

**Acceptable for this unit.** The unit's own contract (and the Q8-03 falsification it closes) is "host CLI/normal
behaviour identical to stock": R1–R4 identity is *bought by* the call sitting after the host's exit paths. The
residual — in normal serve mode the payload entry runs on SIGTERM unwind (after the host stops serving), and never
on `-version` / `-h` / bad flag / `-one_shot` — is a design question for the entry's usefulness, not a defect of
Q8-04: concurrent start with argv isolation would break R4 and is a new unit with its own acceptance. Recorded as
open design item Q8-05-O1 (non-blocking).

## 3. Nemesis gate (three named attacks, all addressed)

1. *"init hijack moved, not removed"* — merged entry package `internal/asset` has 0 `func init()`, merged tree has
   0 `func init() { main() }`, host main's custom import is the only reference, and the injected call is a plain
   statement at end of body. Residual: other payload packages are still blank-imported (their own init() runs at
   startup) — pre-existing, unchanged by 68c8226, and R1–R4 show no observable effect. Out of this unit's scope.
2. *"test pin is textual and can pass with the call in the wrong place"* — true of the test alone
   (`strings.Index(".Entry()") > strings.Index("func main()")`), but the mechanism is AST-based:
   `injectCallIntoFunc` locates target `main` and appends to `target.Body.List`; verified in merged output line 294
   inside func main() (line 118). Pin weakness recorded as M3 observation, not load-bearing.
3. *"uncommitted worktree means the tested tree is not 68c8226"* — dirty files are `internal/vt/scanner.go` /
   `internal/server/vt_key.go`, absent from the diff; `go list -deps ./internal/merger` shows 0 `internal/vt`
   deps. The tested pin is 68c8226 + unrelated files.
4. *"alias/duplicate import could silently drop the wiring"* — `pickImportAlias` suffixes on collision and
   `addNamedImport` is only skipped when the import path is already in the file; if the host main already
   imported the entry path under another name the file would fail to compile (build gate), not silently drop.
   M3, no evidence of occurrence.

Shape: `SHAPE reuse internal/merger/merger.go:wirePayloadBlank` — the fix extends the existing wirePayloadBlank /
addNamedImport / injectCallIntoFunc path (new helper pickImportAlias in the same file, new `end_of_func` switch
case); no parallel duplicate of an existing symbol.

Drift check (triple loop): request-drift none — delivered shape is exactly the brief's "named import + Entry()
call at END of host main, init shim gone, no payload/host source change, CHANGELOG + version, tests"; 2.1's
0.19.12 prior-value slip is a statement about the past, not a shape deviation. Implementation-drift none found in
code vs claims. Verification-drift: every load-bearing claim in the artefact was re-run here (V2/V3/V4), not
carried over from its text.

## 4. Verdict

**PASS** at `68c82266d8c9a179882c8cc8e5d5d6e5fc94de67`. Q8-04 removes the `func init() { main() }` startup
hijack, wires the relocated `Entry()` from host `main()` via a named import, leaves payload/host source untouched,
bumps MANTLE to 0.20.1 in sync, and its four probe claims and binary shas reproduce under re-run. Non-blocking:
§0 record defects (missing close header; wrong child closing message), §2.1 prior-version misstatement
(`server.go` was 0.19.12, not 0.20.0), §3.2 test pin is textual, §2.5 open design item Q8-05-O1.
