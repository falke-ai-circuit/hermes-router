unit: P31-154R review
owner: reviewer
sha: 1b02db8
tag: v1.20.12 -> 0f0d32bf7818fde97d36d7c18a85a5a583ac7437 -> 1b02db8e930a64227b6a6059a8548769f6ae6e5d
suite: go build 2/2 arches (plain + image ldflags) 0 err; go vet ./... exit 0; version paths 3/3 v1.20.12; smoke 18999 /health 200 v1.20.12 + /api/v1/topology 1 node; 5 CI runs via API; GHCR manifest+config labels re-read
reviewed_by: reviewer
verdict: PASS
verdict_sha_of_head: 1b02db8e930a64227b6a6059a8548769f6ae6e5d
open: P31-155 rolls ghcr 1.20.12 index sha256:c678d520… (amd64 manifest ff9d66e7…, revision label 1b02db8) or the two hand-built binaries — never a Release asset; two text corrections to the P31-154 artefact are listed in §Notes and change no verdict.

# P31-154R — review of the v1.20.12 cut

Reviewer lane only: I inspected, built and ran a copy of the tree; I deployed nothing and touched no host.
Worktree `/opt/data/tmp/probe123/wt/rv154` (detached at `1b02db8`), built artefacts and smoke logs under
`/opt/data/tmp/probe123/P31/p31154r/`.

**RECIPIENT EXPERIENCE: built from the worktree twice (plain and image-flag), ran the resulting binary on
127.0.0.1:18999 with a fresh data dir, read /api/v1/health, /api/v1/topology and / myself; both artefact
sha256s reproduced byte-for-byte; GHCR index and per-arch config labels read from the registry.**

SHAPE none — this unit adds no code (review artefact only).

---

## R1 — version is one truth: PASS

`grep -rn "1\.20\.11\|1\.20\.12" --include='*.go' --include='Makefile' --include='*.json' --include='*.yaml'
--include='*.yml' .` at the head worktree (vendor/.git excluded), every hit:

```
./Makefile:38:VERSION ?= 1.20.12
./internal/version/version.go:21:var Semver = "1.20.12"
./internal/server/p3153_topology_alias_fold_test.go:8:// Measured on the Radxa server (GET /api/v1/topology, v1.20.11):
./runtime/builds.json:288:        "version": "1.20.11",
./runtime/builds.json:314:        "version": "1.20.11",
./runtime/registry.json:5:    "version": "1.20.11",
./runtime/registry.json:48:    "version": "1.20.11",
```

Classification:
- `internal/version/version.go:21` — **current**, and it is the only value any surface reports (E1: plain
  build with no `-X` prints `PROBE v1.20.12`; see R4).
- `Makefile:38` — **current** (`VERSION ?= 1.20.12`); a consumer literal, not a second truth: it stamps a
  check binary and asserts what that binary prints (`Makefile:39-45`).
- `p3153_topology_alias_fold_test.go:8` — **stale prose in a comment** ("Measured on … v1.20.11"); compiled
  into no runtime surface.
- `runtime/builds.json:288,314`, `runtime/registry.json:5,48` — **agent data, not a build literal**. These
  are per-agent rows for `gorproxmox` (1.20.11), `radxa-e54c` (1.20.11), `radxa-host` (1.20.4) — versions
  the *agents* last reported, which is what `/api/v1/topology` shows for those nodes. The server's own node
  reports `Semver` (E1: the smoke's topology node says `"version":"v1.20.12"` on an empty data dir).

Other sites that could carry a release literal, checked and not bumped:
`web/package.json:4` = `"version": "1.0.0"` (frontend package version; nothing reads it as the release —
the dashboard renders `health.server_version`, `web/src/pages/Dashboard.tsx:58-59`);
`internal/server/openapi.go:539` = `"version":"1.0.0"` (OpenAPI document version, same family);
`Dockerfile:25,40` `ARG VERSION=dev` (default only — CI passes `VERSION=${{ steps.appver.outputs.semver }}`,
`docker.yml:104,131`); no `charts/`, `helm/`, `deploy/` directory exists; `docker-compose.yml` pins an image
by digest, not a version literal.

**No place that the runtime reports still says 1.20.11.**

## R2 — the diff is a cut: PASS

`git show 1b02db8` in full is two hunks, two files:

```
 Makefile                    | 2 +-
 internal/version/version.go | 2 +-
 2 files changed, 2 insertions(+), 2 deletions(-)

-VERSION ?= 1.19.1
+VERSION ?= 1.20.12
-var Semver = "1.20.11"
+var Semver = "1.20.12"
```

No code change rides the bump. The release is not the bump alone — `git rev-list --count v1.20.11..1b02db8`
= **9** (the 8 feature commits the tag message names, plus this bump), and all nine are on the line the tag
resolves to. `git rev-parse 1b02db8^{tree}` = `git rev-parse v1.20.12^{tree}` = `7df17de7c8fa8d307429e121639cebd95df7b537`.

## R3 — tag bound: PASS

```
$ git cat-file -t v1.20.12
tag
$ git rev-parse v1.20.12            # the tag object
0f0d32bf7818fde97d36d7c18a85a5a583ac7437
$ git rev-parse v1.20.12^{}
1b02db8e930a64227b6a6059a8548769f6ae6e5d
$ git ls-remote --tags origin v1.20.12
0f0d32bf7818fde97d36d7c18a85a5a583ac7437	refs/tags/v1.20.12
$ git branch -r --contains 1b02db8
  origin/main
$ git rev-parse HEAD; git rev-parse origin/main
1b02db8e930a64227b6a6059a8548769f6ae6e5d
1b02db8e930a64227b6a6059a8548769f6ae6e5d
```

Annotated (`cat-file -p v1.20.12` → `object 1b02db8…`, `type commit`, `tag v1.20.12`, tagger
`Falke AI 1797267303 +0000`), pushed, and its commit is exactly `origin/main`.
`git merge-base --is-ancestor v1.20.12 origin/main` exits 0 (that is the line-that-ships check).

## R4 — the built binary reports the version: PASS

Entry point is `./cmd/probe/` (`Dockerfile:32` builds `-o /probe ./cmd/probe/`, `ENTRYPOINT ["/app/probe"]`).
Built twice in the worktree with `GOROOT=/opt/data/sdk/go1.23.12`, `GOFLAGS=-mod=vendor`, `CGO_ENABLED=0
-trimpath -buildvcs=false`:

1. **No `-X` at all** — the const alone decides:

```
$ ./probe-plain version          -> PROBE v1.20.12      rc=0
$ ./probe-plain --version        -> PROBE v1.20.12      rc=0
$ ./probe-plain serve --version  -> PROBE Server v1.20.12  rc=0
   sha256 ca3ef9f11769b0fb72bb0b0b10dfd90c8490b75690c2ed02ed883f9fc17a348f  (16,805,216 B)
```

2. **With the image's `-ldflags "-X …internal/version.Semver=1.20.12"`** — reproduces the shipped bytes:

```
probe-ci     sha256 25d634afdf6eb0c1afc4da9d74283bc57a965bbc6b7d52ce24295750cfda658f  16,805,302 B
probe-arm64  sha256 d2cc58c810814626d96c2de40eb5220b45b998f604f00cd5766fd3d6ad8eedd2  (GOARCH=arm64)
```

Both match the P31-154 artefact's claimed `probe-linux-amd64` / `probe-linux-arm64` sha256 and sizes exactly
(E2 — built here, not compared to a copied file). `go vet ./...` at the head exits **0**.

A const that disagreed with the binary would show in build (1); it does not. Note the shipped `make build`
target cannot run in this container — `/opt/data/go/bin/go1.23.12` does not exist, so `make build` dies with
`Error 127` before compiling (the artefact's open item 3, confirmed). That is a toolchain-path defect in the
Makefile, not a version defect; the builds above are the same flags the image uses.

## R5 — smoke reproduced: PASS

Fresh dir `/opt/data/tmp/probe123/P31/p31154r/data`, port `127.0.0.1:18999`, every state path (`--registry
--builder-db --enrollment-db --rotated-tokens-db --ca-dir --profiles-db --audit-log --operator-db
--flows-path --relay-identity-db --builder-output-dir`) pointed into it, `--addr 127.0.0.1:18999`,
`--token-ttl 0 --allow-disabled-token-ttl`. No production surface touched.

```
UP after ~250ms

GET /api/v1/health   HTTP 200
{"ok":true,"data":{"active_agents":0,"identity":{"name":"81ceaa34591f","listen_addr":"81ceaa34591f:18999",
"version":"v1.20.12","role":"local"},"ping_timeouts_total":0,"server_version":"v1.20.12","stale_agents":0,
"stale_threshold_seconds":90,"status":"ok","total_agents":0,"uptime_seconds":3}}

GET /api/v1/topology HTTP 200   (identical with and without the bearer token)
{"data":{"edges":null,"nodes":[{"id":"server","type":"server","name":"127.0.0.1:18999","version":"v1.20.12",
"active":true}]},"ok":true}
   -> nodes = 1, edges = null

GET /            HTTP 200  bytes=445, serves assets/index-B2rk1qoc.js
   (that file is tracked at head: git log -1 -- web/dist/assets/index-B2rk1qoc.js -> 32aa4cf; 365,339 B)

log: 2026/12/14 17:14:31 Starting PROBE server v1.20.12 on 127.0.0.1:18999 (… token-ttl=0s)
     2026/12/14 17:14:31 [server] E2E encryption enabled (AES-256-GCM)
     2026/12/14 17:14:31 [ui] embedded frontend registered at /

stop: kill 462162 -> PID_GONE, listeners on 18999 = 0, post-kill GET = 000 (refused); data dir removed.
```

Claims `/health 200` and `/api/v1/topology 1 node` reproduced independently on a different port with a
different scratch dir.

## R6 — nothing deployed: PASS (with one thing named explicitly)

- **Git**: `git show --name-only 1b02db8` = `Makefile`, `internal/version/version.go` only. No workflow, no
  `docker-compose.yml`, no Dockerfile change.
- **Deploy pin unchanged**: `git show 1b02db8:docker-compose.yml` and `git show v1.20.11:docker-compose.yml`
  both carry the identical line — `image: ghcr.io/falke-ai-circuit/probe:62a3b8e68d…@sha256:df0cac38ae1baf…`.
- **No operative image push.** The operative pushed *git* only (`7d3b3b7..1b02db8 main`, tag `v1.20.12`).
- **But an image WAS published — by CI, not by hand, and that must be said**: the tag-triggered run
  `49340977122` (`Docker Image`, `push refs/tags/v1.20.12`, sha `1b02db8`) is now **success**, and GHCR holds
  `ghcr.io/falke-ai-circuit/probe:1.20.12` and `:v1.20.12`, index digest
  `sha256:c678d5209219b6e500619c8cec5b1ca56fe7a83c3023726d43a84acff3103e3e`:
  amd64 manifest `sha256:ff9d66e730aebd741173be4f6f08a9fd1106961f03f1c403ac4889c3ad4afcd1` (config labels
  `image.version=1.20.12`, `image.revision=1b02db8e930a64227b6a6059a8548769f6ae6e5d`), arm64 manifest
  `sha256:dd5921f6d0044e5afb6dade872f7148dd62a559c60a83f56472aef1eee3be204` (same two labels). Both platforms
  present in one index; `:latest` is 404, as before.
- **No container restart, no host touched.** Nothing in the cut addresses a host; the published image is not
  a live surface until P31-155 pulls it, and the compose pin still names the old digest.

Scope limit, stated rather than glossed: I did not probe the hosts. The brief forbids touching the production
surface, CT100, the Radxa or any running service, so "no restart" is evidenced from the repository, the
registry and the CI record — not by `docker inspect StartedAt` on a host. A host-level restart claim would
need that probe and belongs to P31-155.

## R7 — artefact honesty (the goreleaser open item): PASS, claim accurate, one wording error

- **No `.goreleaser*` anywhere**: `find . -iname '*goreleaser*' -not -path './vendor/*'` → empty.
- **Root package has no `main`**: the root has exactly one Go file, `embed.go`, and it declares
  `package assets` (not `package probe`), with no `func main` (`grep -n "func main" *.go` → none).
  `release.yml` runs `goreleaser release --clean` with no config, so goreleaser targets the root package
  (build id `probe`, from the module name) and fails.
- **Runs, from the GitHub API (E3)**:
  `49340977069` Release, push `refs/tags/v1.20.12`, sha `1b02db8`, completed **failure** (job `goreleaser`,
  step `Run GoReleaser` failure);
  `48628594682` Release, push `refs/tags/v1.20.11`, sha `751e859`, completed **failure** — identical shape at
  the previous release, so the "fails exactly as at v1.20.11" claim is accurate.
- The two other CI rows the artefact carries also check out: `49340877406` (Docker Image, `push main`, sha
  `1b02db8`) = failure (the Guard-B-before-tag ordering it names); `49335394081` (Build, `push main`, sha
  `7d3b3b7`) = failure with steps `vet` success, `build` success, `test` failure — pre-existing red at the
  parent sha, as the artefact says.

So the open item's operative claim is true: the Release leg produces no binaries, and P31-155 must roll the
CI image or the two hand-built binaries, never a Release asset.

**Wording error (non-blocking)**: open item 1 says "which is `package probe` (`embed.go`, no `main`)". The
root package is `package assets`. `probe` is goreleaser's build id (module basename), which is where the
`build for probe does not contain a main function` string comes from — the cause is right, the package name
is wrong.

---

## Hostile attacks (3 named, 0 unaddressed)

1. **"1.20.12 is a label on a tree that adds nothing."** Countered: 9 commits between `v1.20.11` and the
   tag, `16 files changed, 1046 insertions(+), 42 deletions(-)`, and the tag's tree equals head's tree —
   the cut ships the eight feature commits, not an empty bump. (E1)
2. **"The binary says 1.20.12 because `-X` overrode a stale const."** Countered by the no-ldflags build:
   `PROBE v1.20.12` from the literal alone, and `serve --version` / `/health` agree. A stale const would
   have shown `v1.20.11` in that build. (E1)
3. **"The tag is annotated but planted on a commit CI never built."** Countered: tag object points at
   `1b02db8`; the tag-push CI run built `1b02db8` and the published per-arch config blobs carry
   `image.revision=1b02db8e930a64227b6a6059a8548769f6ae6e5d` with `image.version=1.20.12`. (E2/E3)
4. **"The artefact's byte claims are self-reported."** Countered: I rebuilt both arches and got the same
   sha256 and sizes. (E2)
5. **"A stale 1.20.11 in `runtime/registry.json` is reported as the server version after this cut."**
   Countered: those rows are agent versions; the server node reads `Semver` (E1: topology on an empty data
   dir reports `v1.20.12`; the same file's agents still report their own 1.20.11 until P31-155 upgrades them).

## Drift check

- **Request drift**: the ask was "is the version real, is the tag bound to main, does the built binary report
  it, without touching a live host." Cells R1-R7 answer exactly that; nothing about the eight feature
  commits' correctness was re-litigated (that is P31-152R…P31-159G's lane, already filed).
- **Implementation drift**: `make build` as shipped is broken (stale GOCMD) — the operative built by hand and
  said so; I confirmed the failure and built with the same flags, so the artefacts are not unexplained.
- **Verification drift**: two smoke runs (theirs 17754/17755, mine 18999) and two independent builds agree;
  the one claim I could not re-derive is host-level "no restart", and that is declared as a scope limit, not
  converted into evidence.

## Notes — two text corrections for the P31-154 artefact (no verdict change)

1. R1 table row `runtime/*.json`: "git-ignored data dir, **tracked copies are registry state**" is wrong on
   VCS state — `runtime/` is git-ignored (`.gitignore:21`) and `git ls-files runtime` returns nothing, so
   there are no tracked copies. Correct wording: "untracked, git-ignored live data (agent rows last reported
   1.20.11/1.20.4); read by the server as data, never as its own version."
2. Open item 1: "root package is `package probe`" → `package assets` (see R7).

Neither changes a cell outcome, the PASS, or what P31-155 must do. Both are one-line edits.

## Evidence on disk

```
/opt/data/tmp/probe123/P31/p31154r/
  bin/probe-plain   sha256 ca3ef9f1…  (no -X; version.go const alone)
  bin/probe-ci      sha256 25d634af…  (image ldflags; == artefact amd64)
  bin/probe-arm64   sha256 d2cc58c8…  (image ldflags; == artefact arm64)
  serve.log         the 18999 run, start to stop
  index.html        served index (references assets/index-B2rk1qoc.js)
/opt/data/tmp/probe123/wt/rv154   detached worktree at 1b02db8
```
