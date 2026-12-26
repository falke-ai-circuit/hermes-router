# Q3-08 — gate of Q3-07 (mantle service reads the VT verdict itself) at 97d135a

**Commit:** 97d135aaf3e1fc30a79aad6c12bd8deab405eca8
reviewed_by: reviewer
verdict: FIX-FIRST
verdict_sha_of_head: 97d135aaf3e1

## Request framed

Gate Q3-07 (`POST /api/vt/lookup`, `GET /api/v3/files/<sha256>` via the existing
`internal/vt` seam, `vt_lookups` persistence) on branch `morph-w1`, HEAD ==
origin/morph-w1 == `97d135aaf3e1fc30a79aad6c12bd8deab405eca8` at review time.
Six gates G1–G6 from primary evidence; Q3-07's own artefact asserts
NEEDS-REVIEW and carries no `**Commit:**` / `reviewed_by:` /
`verdict_sha_of_head:` header (known record defect, see F3). Deploy is out of
scope; the key-provisioning *statement* is not.

## Per-item gate table

| Gate | Verdict | Primary evidence |
|---|---|---|
| G1 key resolution | PASS | `vt_key.go:28` `resolveVTKey()`: `strings.TrimSpace(os.Getenv("VT_API_KEY"))` first, then trimmed `--vt-key` file; empty/unreadable → `errVTKeyMissing` naming both sources (`vt_key.go:19`, 38); handler resolves the key at `handler_vt_lookup.go:89` before the scanner at `:99`; `TestVTLookupKeyMissingRefusesBeforeContact` passes (503 `key_missing`, stub `contacted == false`). Diff contains no key literal (only 64-hex string is the `aaaa…` stub sha at `scanner_lookup_test.go`); no key in the log line (`handler_vt_lookup.go:149`), nor in error strings, response JSON, or the `vt_lookups` schema; the only key write is the outbound `x-apikey` header (`scanner.go:99,135,237`). |
| G2 lookup flow | FIX-FIRST (narrow, F2) | `handleVTLookup` (`handler_vt_lookup.go:61`) sha256s the artifact, calls `newVTScanner(apiKey).GetFileReport(sha)` (`:99`), maps `report == nil` (404 → `(nil,nil)` at `scanner.go:246-249`) to typed `vt_status:"absent"`, 200 → six buckets + `analysis_date` + `fetched_at` + `permalink`; 404/absent/omits `last_analysis_stats` in response (test pass); missing key → 503 before engine contact (test pass); no upload/poll added — `handler_vt.go` diff is key-resolution lines only and `handler_vt_lookup.go` makes a single `GetFileReport` call. BUT the "no stats block is never 0 malicious" contract has a hole: `scanner.go:297-299` sets `Stats` when `st != (FileStats{}) || len(LastAnalysisResults) > 0`, so a 200 report with `last_analysis_results` and no `last_analysis_stats` returns `Stats = &{0 0 0 0 0 0}` (probe below). |
| G3 persistence + surface | PASS | `vt_lookups` table in `db.go:160-174` + index `:175`; `migrate()` execs every statement on each `Open()` (`db.go:53-56`, `179-183`), so an older `mantle.db` gets the table on open. Row per lookup keyed by `sha256`, six buckets (`malicious/undetected/suspicious/timeout/failure/type_unsupported`), `analysis_date`, `fetched_at`, `permalink`, `artifact_path` (`vt_lookups.go:20-34`). `GetLatestVTLookupBySHA` selects `ORDER BY fetched_at DESC, id DESC LIMIT 1` (`vt_lookups.go:60-62`). |
| G4 tests are stub-only | PASS | `scanner_lookup_test.go` and `vt_lookup_test.go` both build `httptest.NewServer` and point the scanner at it (`SetBaseURL`, `scanner.go:34`; `stubVTAt` replaces `newVTScanner`). Grep of `internal/vt/*_test.go` + `internal/server/*_test.go` for `virustotal.com` hits only a permalink literal (`linkage_gate_test.go:222`). No test dials api.virustotal.com. |
| G5 suite | PASS (evidence citation defects F4) | `go build ./cmd/... ./internal/...` → BUILD_OK. `internal/vt`: `ok 0.016s`. `internal/server`: `ok 775.548s` with `-timeout 25m`; the same command WITHOUT `-timeout` fails at the Go default 10m (`panic: test timed out after 10m0s`, running `TestMorphWithholdsWhenControlMissing`) — the artefact's quoted `ok 633.311s` cannot be the output of the command it prints. `internal/store`: 14 FAIL at 97d135a, and the FAIL name set is identical (diff empty) at parent `3ab0810` — pre-existing, verified without touching the worktree (detached temp worktree). |
| G6 key-path requirement | FAIL (blocking, F1) | Q3-07 artefact never names `/data/vt_key`: `grep -n "/data/vt_key"` → no match. Live `mantle-restore-1` cmdline is `/app/mantle serve … -vt-key /data/vt_key -store /data/db/mantle.db`; `ls -la /data` shows no `vt_key`. Artefact "Key handling" (lines 46-48) gives only generic precedence; open item 1 says "Not deployed" with no provisioning requirement stated. |

## Findings (numbered fix list)

1. **F1 (blocking, G6)** — `artefacts/Q3-07_VT_IN_SERVICE.md` does not state the
   deployed container's key path or provisioning requirement. Live container
   runs `-vt-key /data/vt_key` and `/data/vt_key` does not exist today. Fix:
   name `/data/vt_key` (the flag path the CT100 container already passes) and
   the `VT_API_KEY` env alternative; state the key must be provisioned before
   `/api/vt/lookup` can answer 200; keep the image rebuild/deploy as the open
   item it is.
2. **F2 (blocking, G2)** — `internal/vt/scanner.go:297-299`
   (`if st != (FileStats{}) || len(result.Data.Attributes.LastAnalysisResults) > 0`)
   yields a non-nil zero `FileStats` when a 200 report carries
   `last_analysis_results` but no `last_analysis_stats`: response JSON then
   contains `"last_analysis_stats":{"malicious":0,…}`. Fix: set `Stats` only
   when the stats block is actually present (decode `last_analysis_stats` into a
   pointer / detect key presence); drop the `|| len(results) > 0` arm.
3. **F3 (record, known)** — artefact has no `**Commit:**` / `reviewed_by:` /
   `verdict_sha_of_head:` header block. Add in the metadata commit.
4. **F4 (minor, evidence citation)** — quoted `go test ./internal/server/... -count=1`
   → `ok 633.311s` cannot be that command's output (default timeout 10m; re-run
   panics at 600.2s and passes at 775.548s only with `-timeout 25m`). Quote
   the timeout flag; also the `internal/store` pre-existing failure count is 14
   FAIL (persona 3 + trends 11), not 13 — same 14 names at parent 3ab0810.
5. **F5 (minor)** — artefact says live health reports "0.20.0/0.20.1"; actual
   `GET /health` → `{"go_version":"go1.25.14","status":"ok",…,"version":"0.20.0"}`.
6. **F6 (record)** — Q3-07's commit message ends `— artefact artefacts/Q3-07_VT_IN_SERVICE.md`
   but the path is not in the commit: `git cat-file -e 97d135a:artefacts/Q3-07_VT_IN_SERVICE.md`
   → `fatal: path 'artefacts/Q3-07_VT_IN_SERVICE.md' does not exist in '97d135a'`.
   The 5,674 B file exists only at `/opt/data/projects/MANTLE_MORPH/artefacts/`; the
   repo has no `artefacts/` tree at 97d135a (gate artefacts live in `docs/reviews/`).
   Commit the artefact in the metadata commit.

Open item (not a Q3-07/Q3-08 defect): image rebuild to carry 0.20.2, plus
provisioning of `/data/vt_key` (or `VT_API_KEY` env) on `mantle-restore-1`.
Live probe of `/api/vt/lookup` is impossible until that deploy; recorded as
NOT VERIFIED, not a FAIL.

## Evidence (commands and quoted output)

Worktree at review time:

    $ git -C /opt/data/projects/MANTLE_MORPH/worktree rev-parse HEAD
    97d135aaf3e1fc30a79aad6c12bd8deab405eca8
    $ git show --stat 97d135a
    ... 13 files changed, 680 insertions(+), 27 deletions(-)   (code + tests + CHANGELOG + version + artefact; no payload/host source)

Key-literal sweep of the diff (`git show 97d135a | grep -E '^\+.*[a-f0-9]{64}'`):

    +const stubLookupSHA = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"

G5 build + tests (`export PATH=/opt/data/sdk/go1.23.12/bin:$PATH`):

    $ go build ./cmd/... ./internal/...
    BUILD_OK
    $ go test ./internal/vt/... ./internal/server/... -count=1
    ok   github.com/falke-ai-circuit/mantle/internal/vt     0.016s
    panic: test timed out after 10m0s
      running tests:
        TestMorphWithholdsWhenControlMissing (16s)
    FAIL github.com/falke-ai-circuit/mantle/internal/server 600.213s
    $ go test ./internal/server/... -count=1 -timeout 25m
    ok   github.com/falke-ai-circuit/mantle/internal/server 775.548s

Targeted lookup tests:

    --- PASS: TestVTLookupFoundPersistsStats (20.63s)
    --- PASS: TestVTLookupAbsentIsTypedOutcome (19.60s)
    --- PASS: TestVTLookupKeyMissingRefusesBeforeContact (0.00s)
    --- PASS: TestVTLookupKeyFileFallbackAndEnvPrecedence (22.37s)
    ok   github.com/falke-ai-circuit/mantle/internal/server 62.615s

Store failure set, HEAD vs parent (detached temp worktree at 3ab0810):

    $ (go test ./internal/store/... -count=1 | grep '^--- FAIL' | sed 's/ (.*//' | sort) > head.txt
    $ (cd /opt/data/tmp/q308_parent && same) > parent.txt
    $ diff parent.txt head.txt && echo IDENTICAL
    IDENTICAL
    $ wc -l < head.txt
    14

F2 probe (clean `git archive 97d135a` copy, stub 200 report with
`last_analysis_results` and no `last_analysis_stats`):

    Stats=&{0 0 0 0 0 0}
    stats non-nil (zero-reads-as-0-malicious): malicious=0

G6 live evidence (`ssh … root@falke-ovh…` → `pct exec 100` → `docker exec mantle-restore-1`):

    /app/mantle serve -addr 0.0.0.0:9191 -password *** -go /usr/local/go/bin/go -vt-key /data/vt_key -store /data/db/mantle.db
    ls -la /data/  → no vt_key (audit, db, logs, probe-real, probe-real2, probe-src, projects, uploads, vt-review)
    GET /health → {"go_version":"go1.25.14","status":"ok",…,"version":"0.20.0"}

Artefact key-path grep (F1) and repo presence (F6):

    $ grep -n "/data/vt_key" /opt/data/projects/MANTLE_MORPH/artefacts/Q3-07_VT_IN_SERVICE.md
    (no output)
    $ git cat-file -e 97d135a:artefacts/Q3-07_VT_IN_SERVICE.md
    fatal: path 'artefacts/Q3-07_VT_IN_SERVICE.md' does not exist in '97d135a'
    $ stat -c '%s %n' /opt/data/projects/MANTLE_MORPH/artefacts/Q3-07_VT_IN_SERVICE.md
    5674 /opt/data/projects/MANTLE_MORPH/artefacts/Q3-07_VT_IN_SERVICE.md
