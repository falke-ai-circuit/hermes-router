unit: P31-154
owner: operative
sha: 1b02db8e930a64227b6a6059a8548769f6ae6e5d
tag: v1.20.12 -> 0f0d32bf7818fde97d36d7c18a85a5a583ac7437
suite: go vet 0 | go build ok | smoke /health 200 | /api/v1/topology 1 nodes
reviewed_by: reviewer
verdict: NEEDS-REVIEW
verdict_sha_of_head: 1b02db8e930a64227b6a6059a8548769f6ae6e5d
open: GitHub Release (goreleaser) fails at v1.20.12 exactly as it did at v1.20.11 — no .goreleaser config, root package has no main — so the only linux binaries at this tag are the two built here; P31-155 must roll the CI image or these binaries, never a GitHub Release asset.

# P31-154 — release cut v1.20.12

Repo: `/opt/data/workspace-operative/probe`, branch `main`, no forks, no side branches.
Unit cap 45 min · research leg NONE · boundary: **this unit ends at the repo + the tag.** No host was
restarted, deployed to, or even asked for a container listing; OVH CT100 and the Radxa were not touched.
Production rollout is P31-155.

Position before the first write:

```
PRE_HEAD      7d3b3b7894cb4ecb11022590b471d87cb7248463   (== origin/main)
branch        main        porcelain []        origin/main...HEAD = 0 0
prev tag      v1.20.11 -> fa2ad056… (tag obj) -> 751e85978b0c8c7353ce796c7918e563657897e3
```

Every commit the release carries is an ancestor of HEAD (checked one by one, `git merge-base
--is-ancestor <c> HEAD`): `8028699 49dcd0e 0327ea0 32aa4cf e5d49ed 2a5c00b f74743b 7d3b3b7` — 8/8 `in HEAD`.

---

## T1 — version sites: enumerated, then bumped

Enumerated by grep for the semver literal **and** for a version pin, then confirmed against
`docs/RELEASE-PROTOCOL.md` §2 ("the bump point") which names exactly two files. Not assumed from the
previous cut (P31-149 touched one file, which is *why* the second one had rotted).

| file | old string | new string | why |
|---|---|---|---|
| `internal/version/version.go:21` | `var Semver = "1.20.11"` | `var Semver = "1.20.12"` | single source of truth; `/health server_version`, banner and `--version` all derive from it |
| `Makefile:38` | `VERSION ?= 1.19.1` | `VERSION ?= 1.20.12` | RELEASE-PROTOCOL §2 names it as the companion literal; it was **six releases stale**, so `check-version-artifact` stamped 1.19.1 into one binary and compared it to the same 1.19.1 (circular green) |

Sites checked and deliberately **not** bumped, with the reason:

| site | value | reason not bumped |
|---|---|---|
| `go.mod` | `module github.com/falke-ai-circuit/probe` / `go 1.22` | Go modules carry no product version; nothing to bump |
| `web/package.json:4` | `"version": "1.0.0"` | frontend package version, not the release semver. RELEASE-PROTOCOL §1 single-source rule: only §2 files may carry the release literal; capability/package versions are not release versions |
| `Dockerfile:25,40` | `ARG VERSION=dev` (default) | ARG default only; CI feeds it from `internal/version/version.go` (`docker.yml:52`) |
| charts / helm / deploy | — | none exist in this tree (`ls -d charts deploy helm` → absent) |
| `.github/workflows/docker.yml:131` | `VERSION=${{ steps.appver.outputs.semver }}` | indirection, reads the source-of-truth file |
| `runtime/*.json` | `1.20.11` | runtime agent data (git-ignored data dir, tracked copies are registry state), not a build literal |

Bump commit, on the line that ships:

```
1b02db8  P31-154: release cut v1.20.12 - bump Semver so the Guard B tag can name main
         Makefile | 2 +-      internal/version/version.go | 2 +-
```

`git push origin main` → `7d3b3b7..1b02db8  main -> main`; `git ls-remote origin refs/heads/main` →
`1b02db8e930a64227b6a6059a8548769f6ae6e5d`. Remote reads back the literal
(`git show origin/main:internal/version/version.go` → `var Semver = "1.20.12"`;
`git show origin/main:Makefile` → `VERSION ?= 1.20.12`).
`git rev-list HEAD..origin/main` = **0** lines — the remote is exactly this commit.

Not bumped: `CHANGELOG.md`. Its newest entry is `## [v1.18.6] — 2026-11-18` while nine tags have been
cut since; adding a lone v1.20.12 heading would create a document with a nine-release hole. The two
precedent cuts (`v1.20.10`, `v1.20.11`) carry their notes in the annotated tag message, and so does
this one. Recorded as an open item, not silently "fixed".

---

## T2 — artefacts (the rollout's bytes)

Built from the bump commit, with the flags the image build uses (`Dockerfile:30-33`: `CGO_ENABLED=0`,
`-trimpath`, `-ldflags -X …internal/version.Semver=$VERSION`), for the two platforms the image ships
(`docker.yml:123` → `platforms: linux/amd64,linux/arm64`). The last cut shipped the same pair: v1.20.11
was deployed as the multiarch image and its amd64 digest is what both hosts ran (P31-151 §image table).

```
probe-linux-amd64   16,805,302 B   sha256 25d634afdf6eb0c1afc4da9d74283bc57a965bbc6b7d52ce24295750cfda658f
probe-linux-arm64   16,150,443 B   sha256 d2cc58c810814626d96c2de40eb5220b45b998f604f00cd5766fd3d6ad8eedd2
```

Paths: `/opt/data/tmp/probe123/P31/p31154/dist/` (with `SHA256SUMS` beside them).

Identity of the artefacts, read from the binaries themselves:

```
$ probe-linux-amd64 version          -> PROBE v1.20.12      rc=0
$ probe-linux-amd64 --version        -> PROBE v1.20.12      rc=0
$ go version -m probe-linux-arm64    -> go1.23.12, GOOS=linux GOARCH=arm64, CGO_ENABLED=0, -trimpath=true
$ od -An -tx1 (arm64 header)         -> 7f 45 4c 46 02 01 01 00 … 02 00 b7 00   (e_machine 0x00b7 = AArch64)
```

**One binary carries the web dist.** `embed.go:15` `//go:embed all:web/dist`; `web/dist` is committed
(`git log --oneline -1 -- web/dist` → `32aa4cf P31-157 …`), so the build needs no node step. Proved by
fetched bundle, not by assumption: `GET /` served `/assets/index-B2rk1qoc.js`, and that exact filename is
what is committed in `web/dist/assets/` — the same bundle the P31-159V review certified
("rebuild byte-identical index-B2rk1qoc.js").

Reproducibility note, measured rather than assumed: a build of the **same tree** before the commit
existed stamped `vcs.revision=7d3b3b7, vcs.modified=true` into the binary, so its sha256 differed
(`d3837fe7…` / `584b7c40…`) from a build of the committed tree. The artefacts above are built with
`-buildvcs=false`, which is what the image build effectively does — `.dockerignore` excludes `.git/`, so
the CI build context has no VCS to stamp. Anyone rebuilding by hand from a dirty tree will get different
bytes and that is a build-metadata difference, not a code difference.

---

## T3 — smoke on the built binary, local only

Spare port `127.0.0.1:17755`, scratch data dir (`…/smoke2/data`, every state path pointed into it),
production never involved. Started, probed, stopped:

```
UP ~500ms

GET /api/v1/health   HTTP 200
{"ok":true,"data":{"active_agents":0,"identity":{"name":"81ceaa34591f","listen_addr":"81ceaa34591f:17755",
"version":"v1.20.12","role":"local"},"ping_timeouts_total":0,"server_version":"v1.20.12","stale_agents":0,
"stale_threshold_seconds":90,"status":"ok","total_agents":0,"uptime_seconds":5}}

GET /api/v1/topology HTTP 200
{"data":{"edges":null,"nodes":[{"id":"server","type":"server","name":"127.0.0.1:17755","version":"v1.20.12",
"active":true}]},"ok":true}
   -> nodes = 1, edges = null

GET /             HTTP 200, serves /assets/index-B2rk1qoc.js (embedded dist)

server log:
2026/12/14 16:54:20 Starting PROBE server v1.20.12 on 127.0.0.1:17755 (rate-limit=10.0 req/s, burst=20,
                     max-concurrent=5, token-ttl=0s)
2026/12/14 16:54:20 [server] E2E encryption enabled (AES-256-GCM)
2026/12/14 16:54:20 [server] IP filtering enabled: allowed CIDRs 100.64.0.0/10,10.10.10.0/24,172.16.0.0/12 (+ localhost)
2026/12/14 16:54:20 [ui] embedded frontend registered at /

stop: kill 452235 -> pid gone, port 17755 listeners = 0, post-kill GET = 000 (refused)
```

An earlier identical smoke on port `17754` (same artefact family) produced the same two bodies; both
runs are on disk (`smoke/`, `smoke2/`).

---

## T4 — tag

```
git tag -a v1.20.12 -F tagmsg.txt 1b02db8e930a64227b6a6059a8548769f6ae6e5d
TAG OBJECT   0f0d32bf7818fde97d36d7c18a85a5a583ac7437
TAG -> COMMIT 1b02db8e930a64227b6a6059a8548769f6ae6e5d   (git rev-parse v1.20.12^{commit})
tagger       Falke AI   2026-12-14 16:55:03 +0000
push         * [new tag]  v1.20.12 -> v1.20.12
```

Remote, read back rather than trusted from the push banner:

```
$ git ls-remote --tags origin v1.20.12
0f0d32bf7818fde97d36d7c18a85a5a583ac7437   refs/tags/v1.20.12
$ git merge-base --is-ancestor v1.20.12 origin/main && echo TAG_ON_MAIN=YES
TAG_ON_MAIN=YES
$ git branch -r --contains v1.20.12
  origin/main
```

**Guard B can name main**: the tag is an annotated tag whose commit is `1b02db8`, the same commit
`origin/main` points at, and the image's `org.opencontainers.image.revision` for the tag-triggered build
is `github.sha` = `1b02db8`. The main-push run of the same sha was red at Guard B
(`GUARD-FAIL: Guard B: no tag 'v1.20.12' exists`, run `49340877406`) purely because it fetched tags
before this one was pushed — the documented push-vs-tag ordering pair, not a defect.

---

## CI at the tag (evidence for the next unit)

| run | event/ref | sha | verdict |
|---|---|---|---|
| Docker Image `49340977122` | push `refs/tags/v1.20.12` | 1b02db8 | **in flight at close** — this is the release image |
| Docker Image `49340877406` | push `main` | 1b02db8 | failure, step 8: `GUARD-A-OK: image version label '1.20.12' == internal/version Semver '1.20.12'` then `GUARD-FAIL: Guard B: no tag 'v1.20.12' exists` — ordering, expected |
| Build `49335394081` (pre-bump sha) | push `main` | 7d3b3b7 | failure, step 8 `test` — **pre-existing red suite at the parent sha**, not this cut; steps 6 `vet` and 7 `build` passed there |
| Release `49340977069` | push `refs/tags/v1.20.12` | 1b02db8 | failure, step 4: `⨯ release failed after 0s error=build for probe does not contain a main function` — **identical at v1.20.11** (`48628594682`), structural |

The `Build` job, when it ran against the pre-cut main, had already failed on `test` at `7d3b3b7`. That red
predates this unit and this bump cannot reach it (a version literal is not compiled into a test); it is
named here so nobody bills it to v1.20.12.

---

## T5 — what P31-155 must roll

1. **Image**: `ghcr.io/falke-ai-circuit/probe:1.20.12` (and `…:v1.20.12`; both tags are emitted by
   `docker.yml` `metadata-action`), produced by tag run `49340977122`. Pin the **digest**, not the tag —
   the previous cut's host pins are digests (`sha256:d946b96c…` for 1.20.11). Verify
   `org.opencontainers.image.revision = 1b02db8e930a64227b6a6059a8548769f6ae6e5d` and
   `…image.version = 1.20.12` on the pulled image before swapping, and confirm `platforms` covers amd64
   **and** arm64.
2. **Fallback binaries** if the image is unavailable: `/opt/data/tmp/probe123/P31/p31154/dist/probe-linux-amd64`
   `25d634afdf6eb0c1afc4da9d74283bc57a965bbc6b7d52ce24295750cfda658f` and `…-arm64`
   `d2cc58c810814626d96c2de40eb5220b45b998f604f00cd5766fd3d6ad8eedd2`. These are the only linux
   binaries that exist for this tag; the GitHub Release leg produces none (open item).
3. **Rollback identity** stays the previous release: `1.20.11` = tag `v1.20.11` → `751e859`, image digest
   `sha256:d946b96c69e3649bd15501459f4c57a3afb1510adf8b958aa40db206566c58f6` (that is the amd64 digest
   P31-151 recorded on both hosts).
4. **Post-swap checks that belong to the rollout, not here**: `/api/v1/health` `server_version v1.20.12` on
   each target host, and the behaviours this release actually changed — agent-id encoding on the topology
   navigator/`/agents/` client calls, the relay forwarder alias on a real hop, and sensor-name rejection at
   both write paths (POST + the wholesale PUT that P31-159F closed).

---

## Gates at the bump commit (quote, not summary)

```
TIP=1b02db8e930a64227b6a6059a8548769f6ae6e5d
--- go vet ---
VET_RC=0
--- go build ---
BUILD_RC=0
```

`go vet ./...` and `go build ./...` with `GOFLAGS=-mod=vendor`, toolchain `go1.23.12`
(`/opt/data/sdk/go1.23.12/bin/go` — the Makefile's `GOCMD=/opt/data/go/bin/go1.23.12` does not exist on this
host, so the gates were run with the equivalent binary; `make build|vet|cross` would fail on the stale
path, see open items). The Go suite was **not** run, per the brief (known roamer).

---

## Open items (reported, not fixed)

1. **GitHub Release artifacts do not exist and never have at this version line.** `release.yml` runs
   `goreleaser release --clean` with no `.goreleaser.yaml` anywhere in the tree; goreleaser defaults to
   building the **root** package, which is `package probe` (`embed.go`, no `main`) →
   `build for probe does not contain a main function`. Same failure at `v1.20.11` (run `48628594682`).
   This is why the two binaries above were built by hand, and why P31-155 must not wait for a Release asset.
2. **`CHANGELOG.md` has not been maintained since `v1.18.6`** (nine tags ago). Release notes currently live
   in annotated tag messages. Decide one convention; I did not invent a partial changelog inside a release.
3. **`Makefile` toolchain path is stale**: `GOCMD=GO123=/opt/data/go/bin/go1.23.12` does not exist on this
   container (the toolchain is at `/opt/data/sdk/go1.23.12/bin/go`). `make vet|build|cross|check-version-artifact`
   therefore fail before compiling. Not touched — it is not a version site.
4. **`build.yml` header claim drift**: its comment says `web/dist` "is a BUILD ARTIFACT and is not committed",
   while `.gitignore` and `git ls-files web/dist` show it **is** committed (and `embed.go` depends on that).
   Comment-level only; CI still passes that step.
5. **`Dockerfile` CMD carries a literal token** in the default argv (`--token «redacted-secret»`). Pre-existing;
   the live argv overrides it. Not this unit's scope, flagged because the file is a release-facing artefact.

## Evidence on disk

```
/opt/data/tmp/probe123/P31/p31154/
  dist/probe-linux-amd64  dist/probe-linux-arm64  dist/SHA256SUMS
  smoke/{health.json,topology.json,index.html,bundle.js,serve.log,data/}
  smoke2/{health.json,topology.json,index.html,serve.log,data/}
  gates.log            TIP-pinned vet/build output
  tagmsg.txt           the annotated tag body that was pushed
```
