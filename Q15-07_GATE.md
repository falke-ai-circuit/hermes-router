# Q15-07 — GATE: multi-language source front-ends + ELF x86-64 binary rail (Q15-03..Q15-06)

**Commit:** 3a6288750b3538354f45263ad8021c5a8c8e5121
reviewed_by: reviewer
verdict: PASS
verdict_sha_of_head: 273eae9e3219
base: 273eae9

unit: Q15-07 | repo: /opt/data/projects/MANTLE_MORPH/worktree, branch morph-w1, gated HEAD 273eae9e32199dde22025a3f281bd0b6d4b57aa5 (version 0.21.0)
contract: docs/reviews/Q15-02_MULTILANG_SPEC.md §6.1-§6.4 (rows C1-C16, R1-R8, B1-B11, D1-D8), §7.2, §7.3.
env: GOROOT=/opt/data/sdk/go1.25.0-stock (go1.25.0), GOPATH=/opt/data/gopath, GOFLAGS=-mod=mod, GOTOOLCHAIN=local, GOPROXY=off, cwd worktree.

## 1. Regression subset (§7.2)

| item | method | evidence | verdict |
|---|---|---|---|
| build | `CGO_ENABLED=0 go build -o <scratch>/mantle_q1507 ./cmd/mantle` | `BUILD_OK` exit 0 | PASS |
| vet | `go vet ./...` | only `tests/morph-plan/hosts/chisel/...` + `tunn/...` missing `example.com/host/...` (GOPROXY=off); identical at base f6451ed (`BASE_VET_RC=1`) | PASS (pre-existing) |
| subset | `go test ./internal/similarity/... ./internal/fingerprint/... ./internal/server/... -count=1 -timeout 25m` | `ok internal/similarity 118.646s`; `ok internal/fingerprint 0.273s`; `ok internal/server 292.901s`; `EXIT=0` | PASS |
| guard | `TestCompareResponseHasMatchNoOverallSimilarity` | `--- PASS (5.07s)` | PASS |
| guard G1 | `TestGoTreeUnchangedByDispatch` | `--- PASS (0.03s)` | PASS |
| guard G2 | `TestGoCompareGoldenPlusTwoKeys` | `--- PASS (5.16s)` | PASS |
| guard C15 | `TestSelectFilesParityWithFileSet` | `--- PASS (0.02s)` | PASS |
| guard C11 | `TestNoGoExecForNonGo` | `--- PASS (0.00s)` | PASS |
| guard B10 | `TestBinaryNoExec` | `--- PASS (0.00s)` | PASS |

`TestGroundTruthMatrix` not re-run (§7.2).

## 2. Acceptance rows (named tests, re-run at 273eae9)

| row | test | evidence | verdict |
|---|---|---|---|
| C1 | TestCBuildTreeDeclared | PASS 0.01s | PASS |
| C2 | TestCD1JaccardExact | PASS 0.01s | PASS |
| C3 | TestCD2EdgesExact | PASS 0.02s | PASS |
| C4 | TestCTwoDimsComposite | PASS 0.01s | PASS |
| C5 | TestCIdentityGate | PASS 0.01s | PASS |
| C6 | TestCrossLanguageRefused | PASS 0.01s | PASS |
| C7 | TestDetectionPriorityGoWins | PASS 0.01s | PASS |
| C8 | TestDetectionRustOnly | PASS 0.01s (rust front-end registered; C8 flipped in Q15-04) | PASS |
| C9 | TestEmptyTreeNotMeasured | PASS 0.00s | PASS |
| C10 | TestOversizeFileSkipped | PASS 0.07s | PASS |
| C11 | TestNoGoExecForNonGo | PASS 0.00s | PASS |
| C12 | TestGoTreeUnchangedByDispatch | PASS 0.03s | PASS |
| C13 | TestCompareEndpointC | PASS 4.37s | PASS |
| C14 | TestGoCompareGoldenPlusTwoKeys | PASS 5.16s | PASS |
| C15 | TestSelectFilesParityWithFileSet | PASS 0.02s | PASS |
| C16 | build + `git diff --exit-code go.mod go.sum` | BUILD_OK; diff 0 bytes | PASS |
| R1 | TestRustBuildTreeDeclared | PASS 0.01s | PASS |
| R2 | TestRustD1JaccardExact | PASS 0.01s | PASS |
| R3 | TestRustD2ResolutionRules | PASS 0.02s | PASS |
| R4 | TestRustMethodCallUniqueRule | PASS 0.02s | PASS |
| R5 | TestRustTwoDimsComposite | PASS 0.01s | PASS |
| R6 | TestRustIdentityGate | PASS 0.01s | PASS |
| R7 | TestRustEndpoint | PASS 4.09s | PASS |
| R8 | TestGoAndCUnchangedByRust | PASS 8.12s | PASS |
| B1 | TestBinarySymbolsD1 | PASS 0.00s | PASS |
| B2 | TestBinaryEdgesD2 | PASS 0.00s | PASS |
| B3 | TestBinaryPairScored | PASS 0.00s | PASS |
| B4 | TestBinaryStrippedNotMeasured | PASS 0.02s | PASS |
| B5 | TestBinaryNonElfRefused | PASS 0.00s | PASS |
| B6 | TestBinaryArm64Refused | PASS 0.00s | PASS |
| B7 | TestMixedRefused | PASS 0.00s | PASS |
| B8 | TestCompareEndpointBinary | PASS 3.62s | PASS |
| B9 | TestCompareEndpointMixed | PASS 2.74s | PASS |
| B10 | TestBinaryNoExec | PASS 0.00s | PASS |
| B11 | TestGoAndCUnchangedByBinary | PASS 7.51s | PASS |
| D1 | TestGitHubLanguageCanonical | PASS 0.00s | PASS |
| D2 | TestSearchQueryCQualifier | PASS 0.00s | PASS |
| D3 | TestSimilarLangFromTree | PASS 3.18s | PASS |
| D4 | TestSimilarLangNoLongerGoLabel | PASS 3.89s | PASS |
| D5 | TestSimilarGitHubCQuery | PASS 3.24s | PASS |
| D6 | live `GET https://api.github.com/search/repositories?q=hello+language%3AC&sort=stars&per_page=1` | HTTP 200, `"total_count": 26036` | PASS |
| D7 | TestGoUnchangedByDiscovery | PASS 0.00s; `git diff 8062d05 -- internal/similarity` empty | PASS |
| D8 | build / vet / package tests | BUILD_OK; `go vet ./internal/... ./cmd/...` clean; server ok 292.901s | PASS |

## 3. Negatives (re-run)

| negative | method | evidence | verdict |
|---|---|---|---|
| language mismatch C-vs-Go | TestCrossLanguageRefused | verdict `not-measured`, composite null, error contains `cross-language`, lang go/c | PASS |
| language mismatch C-vs-Rust | gate probe `CompareTreesCtx("testdata/c/a","testdata/rust/pa")` on archived HEAD in scratch | verdict `not-measured`, composite null, `"lang_a":"c","lang_b":"rust","error":"cross-language compare refused: lang_a=c lang_b=rust"` | PASS |
| stripped ELF not-measured naming side a | TestBinaryStrippedNotMeasured | PASS; error `a: no function symbols (stripped ELF): D1/D2 not measured` | PASS |
| arm64 refused | TestBinaryArm64Refused | PASS; error contains `x86-64 only` | PASS |
| PE refused | TestBinaryNonElfRefused | PASS; error contains `unsupported binary format` + `PE` | PASS |
| Mach-O refused | TestBinaryNonElfRefused | PASS; error contains `Mach-O` | PASS |
| mixed dir/file refused with Q16-01 msg | TestMixedRefused (both orders) + TestCompareEndpointMixed (HTTP 200) | PASS; error contains `out of scope` + `Q16-01` | PASS |
| two unrelated binaries low | gate probe two gcc -O0 -g ELF built from unrelated sources | composite 0.1333 verdict `unrelated`; hello_dbg vs unrelated composite 0.16 verdict `unrelated` | PASS |
| two builds of one binary high | gate probe same source rebuilt + TestBinaryPairScored | d1=1 d2=1 composite=1.0 verdict `near`; dbg vs dbg `identity_gate:true` verdict `identical` | PASS |

## 4. Wire-field audit (§7.3)

| field | check | verdict |
|---|---|---|
| `match.schema` | `internal/similarity/similarity.go:38` const `q11-3d-similarity-v1`; TestCompareEndpointC asserts | PASS |
| `overall_similarity` | `grep -rn overall_similarity internal --include='*.go' \| grep -v _test.go` → only `internal/server/server.go:18` (comment); 0 production emits; TestCompareResponseHasMatchNoOverallSimilarity PASS | PASS |
| compare top-level keys | `handler_fingerprint.go:526-529` map keys exactly `fingerprint_a`,`fingerprint_b`,`comparison`,`match`; B8 `keysOf` asserts exact equality | PASS |
| additive keys only | `lang_a/lang_b` in Scores `omitempty` (similarity.go:102-103); `skipped_a/b` D1Detail (:66-67); `ambiguous_a/b` D2Detail (:82-83); G2 golden deep-equals after deleting lang_a/lang_b | PASS |
| d3 null non-Go and binaries | C4/C5/C13/R7/B3 assert `d3 == nil`, `measured.d3 == false` | PASS |
| `comparison.*` unchanged | contract test asserts `layer_diffs` present, no `overall_similarity`, summary has no "Overall similarity" | PASS |

## 5. Scope + deviations

Per-unit changed-file sets (git diff --name-only): Q15-03 f6451ed..a83d3dd, Q15-04 a83d3dd..c9390d9, Q15-05 c9390d9..8062d05, Q15-06 8062d05..273eae9 — all within §6.1-§6.4 may-touch lists except the deviations below. `git diff a83d3dda..HEAD -- go.mod go.sum` → 0 bytes.

| deviation | ruling | evidence |
|---|---|---|
| (a) C13/C14 + R7 + B8/B9 in `internal/server/handler_compare_multilang_test.go` | ACCEPT | test-only file; HTTP rows need package server (`handleFingerprintCompare` unexported); no non-test handler code in that file |
| (b) D3/D4/D5/D7 in `internal/server/handler_similar_test.go` | ACCEPT | test-only file; same package-internal HTTP-test constraint |
| (c) `handler_fingerprint.go` edit at :520-523 (within §6.3 allowance 520-535); `handler_similar.go` stamp at :149-151 (brief :150), DetectLang derivation at :249-251 (:251) | ACCEPT | diff shows only the match block replaced by `match := similarity.ComparePaths(...)`; similar-source stamp + tree-derived lang present at named lines |
| Q15-06 D4 note: `/api/profile` returns `"cpp"` for C trees | DEFERRAL, not a Q15 defect | `internal/adapter/universal_profiler.go:22` uses `adapter.Name()` → `CppAdapter.Name()=="cpp"` (cpp_adapter.go:26); adapter untouched in Q15, outside §6.4 may-touch; D4 named test asserts `similarFingerprintSource` BinaryCore.Language `"c"` and `GoProfiler.Profile` `"c"` → PASS |

## 6. Version (D-20)

| check | evidence | verdict |
|---|---|---|
| server constant | `internal/server/server.go:18` `var Version = "0.21.0"` | PASS |
| main constant | `cmd/mantle/main.go:24` `const Version = "0.21.0"` | PASS |
| deps unchanged | `git diff a83d3dda..HEAD -- go.mod go.sum` empty (0 bytes) | PASS |

## Open item (ONE)

`/api/profile` still reports `language: "cpp"` for C trees (`internal/adapter/universal_profiler.go:22` → `CppAdapter.Name()`), pre-existing and outside Q15's may-touch lists; D4's named test covers the similar-source fingerprint and `GoProfiler.Profile` only. Book for the adapter label reconciliation (Q16-08 or the next adapter unit).

## Close header

**Commit:** 3a6288750b3538354f45263ad8021c5a8c8e5121
reviewed_by: reviewer
verdict: PASS
verdict_sha_of_head: 273eae9e3219
base: 273eae9
