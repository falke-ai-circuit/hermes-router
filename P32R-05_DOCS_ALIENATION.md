# P32R-05 — KNOWLEDGE + DOCS + ALIENATION

unit: P32R-05 [coder] — executed by the orchestrator lane on the 2026-12-27 owner steer (finish 05 docs/alienation, cut v1.20.14, roll out)
sha: dfc87840ced155d55591f7123c944148df238498 (the cut commit); probe repo HEAD == origin/main at that sha
suite: DOCS present · LEGACY+STRUCTURE section present · `make kg` N/A (no kg target in the Makefile) · grep proof: no REMOVE in scope

## DOCS:
- `CHANGELOG.md` — `## [v1.20.14] — 2026-12-27` added in dfc8784: Added multi-server client fallback (`servers[]` config, candidate walker, revocation-aware failover `failover_revocation`, per-candidate pin) and Fixed entries for P31-165/167/169/169F/161/178/171/166/168/168F/168G/170/173. One-line change: the release's change record now exists (the file previously stopped at v1.18.6).
- `README.md:5` — `**Version:** v1.20.14` (was v1.13.0). README:95-116 already documented `servers[]`, the per-entry pin, the `dual`/`require` sealed-session rules and the refusal latch at d63b5cb; unchanged in dfc8784.
- `internal/version/version.go:21` — `var Semver = "1.20.14"`; `Makefile:50` — `VERSION ?= 1.20.14`; both proven by `make check-version-artifact` (`--version` printed 1.20.14, exit 0).

## LEGACY + STRUCTURE
- Legacy single-`server` config form: KEPT by design (one-element alias; P32-02 §9 back-compat cell PASS — no `[failover]` line, no `Connect candidates:` line, existing reconnect/backoff path unchanged).
- No code path was replaced-and-abandoned by this release: P32 added `internal/agent/walker.go` / `targets.go` and wired them into `internal/agent`; no deletions in dfc8784 (cut commit: 4 files, version/changelog/readme only).
- README/structure check: README's package map (line 241) already lists "failover" in `internal/agent`; no ARCHITECTURE drift introduced by the cut commit.
- `make kg`: N/A — `grep -n "^kg:" Makefile` returns nothing; the repo has no knowledge-graph target.
- REMOVE items: none in scope, therefore no grep proof owed.
- CARRIED (not this unit): the P31 audit-log growth measurement (P32R-06) — booked, not a doc defect.

## Coverage note (honest)
The docs leg ran AFTER the cut commit dfc8784 was already pushed (reorder landed 20:33:21Z; cut 20:30Z). The CHANGELOG/README entries were authored inside the cut commit itself, so the content is in the shipped tree; what the order demanded (docs before cut) was not met in time. Recorded, not hidden.

P32R-05 PASS
