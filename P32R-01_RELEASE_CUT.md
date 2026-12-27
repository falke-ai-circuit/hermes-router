# P32R-01 — RELEASE CUT v1.20.14

unit: P32R-01 [orchestrator]
repo: /opt/data/workspace-operative/probe (origin https://github.com/falke-ai-circuit/probe.git)
cut base: d63b5cb3a887ffe4861f9b6b924ce352d38bd378 (P32-09J, P32 complete)
release commit: dfc87840ced155d55591f7123c944148df238498 — "P32R-01: release cut v1.20.14 — Semver 1.20.13 -> 1.20.14; CHANGELOG v1.20.14 …; README version"
tag: v1.20.14 annotated, tag object a17f3ea93d0b0846465422a4220189cc71ef370f, peeled dfc8784
suite: CUT PASS · TAG PASS · GHCR multiarch PASS · ON-LINE PASS

| cell | checks | verdict |
|------|--------|---------|
| CUT | `internal/version/version.go:21` `var Semver = "1.20.14"`; `Makefile:50` `VERSION ?= 1.20.14`; `make check-version-artifact VERSION=1.20.14` → "version artifact OK: --version printed 1.20.14, exit 0" (GO 1.23.12, GOTOOLCHAIN=local, -mod=vendor, CGO_ENABLED=0); files touched: Makefile, internal/version/version.go, CHANGELOG.md, README.md | PASS |
| TAG | `git ls-remote` tag v1.20.14 → dfc8784; `git merge-base --is-ancestor v1.20.14 origin/main` exit 0 | PASS |
| GHCR | index `sha256:a70d70844af189bfb7a5b4ff7590a0d49d71ad810f44ba269b32436457de6cd6` mediaType application/vnd.oci.image.index.v1+json; amd64 `sha256:27ea4b5a885638ebbe6b8c47b97cae0436c66eb1632eb4deccd0ce87c30e6cb3`; arm64 `sha256:bbf100fc225717faf525f3463bb8d7ab2a075c97d8ffc091412464e4d64ffc87` | PASS |
| ON-LINE | `check-release-on-line.sh v1.20.14 . falke-ai-circuit/probe` → tag on main, `on_main yes`, `carried_by: origin/main`, ghcr HTTP=200, `arches amd64+arm64 present: yes`, "RESULT: on main, multiarch image present — release is real by both tests", rc=0 | PASS |
| CI | Docker Image run 52167284990 (tag push) completed success; main-push Docker run 52167239294 failed Guard B at 20:32:05Z "no tag 'v1.20.14' exists" — the main push predated the tag push (ordering artifact, superseded by the tag run); Build run 52167239273 failed `test` = pre-existing P31-166R FIX-FIRST (16 internal/server failures); Release run 52167285038 failed GoReleaser by design — the CI image is the deliverable | PASS (with notes) |

open: Build workflow at dfc8784 is still red at `test` (pre-existing P31-166R FIX-FIRST, not introduced by this cut).

P32R-01 PASS
