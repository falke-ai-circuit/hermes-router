# R2-04 — post-deploy smoke of the canonical container (LEG 2)

**Commit:** NONE
reviewed_by: unassigned
verdict: SMOKED
verdict_sha_of_head: b169bab5b44a

unit: R2-04 (owner: operative=post-deploy-smoke)
date: 2026-12-26 (UTC)
measured container: `coder-cd01-mantle-1` on CT100 (`falke-ovh.taile20c3e.ts.net`), docker inside CT100
image: `sha256:ae3047996bcc53bbb7fc9cfbdcce5b08c9cc1e95a33169bbabd2c7158d2e3ccf` (`coder-cd01-mantle:latest`), version **0.20.0**
host port: 0.0.0.0:9191->9191/tcp (only container publishing 9191; `mantle-restore-1` is `Dead`, not used)
access: `ssh -i /opt/data/.ssh/hostinger_key root@falke-ovh.taile20c3e.ts.net` then
`pct exec 100 -- docker exec coder-cd01-mantle-1 …`
route facts: `/opt/data/projects/MANTLE_MORPH/artefacts/R2-05_COMPOSE_VOLUME.md` (external volume
`73209b4f711a675f6954c3ac889479ca3a0fc98563089690958e982a2be83cfc` mounted at `/data`, rw)

`docker ps -a` at start of this unit:

    coder-cd01-mantle-1|Up 48 minutes|0.0.0.0:9191->9191/tcp, [::]:9191->9191/tcp|coder-cd01-mantle:latest

## 1. GET /health — HTTP 200

    {"go_version":"go1.25.14","status":"ok","uptime":"48m40.397069451s","version":"0.20.0"}

## 2. Login + personas — HTTP 200 / HTTP 200

`POST /api/v1/auth/login {"password": …}` → 200, token 36 chars, prefix `mtk_` (token not quoted).
Password read from the `command:` list of `/docker/coder-cd01/docker-compose.yml`; not recorded here.

`GET /api/v1/personas` → 200:

    count 14, db_count 2
    db personas: probe-v16exe, probe-v17exe

(Matches R2-05 measurement.)

## 3. POST /api/morph — HTTP 200, 2m16.383783587s

Body used (Q8-03/Q8-04 verbatim, accepted by the 0.20.0 binary):

    {"source_repo":"/data/probe-real2","target_repo":"/data/projects/mtail",
     "host_main_rel":"cmd/mtail/main.go","payload_entry_rel":"cmd/probe-client",
     "goos":"linux","goarch":"amd64","trimpath":true,"cgo_enabled":"0"}

First attempt with numeric `"cgo_enabled":0` was refused:

    HTTP 400 {"error":"invalid request body: json: cannot unmarshal number into Go struct field morphRequest.cgo_enabled of type string"}

Accepted response fields (redacted to the keys):

    output_path   /tmp/mantle-merge-3543873131
    binary_path   /tmp/mantle-morph-1798322905
    binary_size   22650428
    duration      2m16.383783587s
    seed          1798322823026181707
    host_module   github.com/google/mtail
    payload_module github.com/falke-ai-circuit/probe
    import_rewrites 120  dep_count 2  files_copied 236  packages_created 15

Build artefact on disk inside the container:

    -rwxr-xr-x 1 root root 22650428 Dec 26 22:09 /tmp/mantle-morph-1798322905
    sha256 eebdd296fbea37dc13767a83681fe9063e19c9dff3350a15c4f9e869313cfd57

Deviation noted: the brief named source `/data/probe-src`; `/data/probe-src/cmd/probe-client` exists,
but the verbatim Q8-03 body used `/data/probe-real2` (also present) and that is the body the 0.20.0
binary accepts; the same body was used so the weave is directly comparable to Q8-03.

## 4. Linkage gate — HTTP 503, DETECTOR UNPROVEN

`POST /api/vt/scan {"binary_path":"/tmp/mantle-morph-1798322905"}` →

    HTTP 503
    {"error":"DETECTOR UNPROVEN (gate exit 2): ERROR        linkage gate control binary not readable: /app/scripts/fixtures/probe-client-control.exe (set MANTLE_LINKAGE_CONTROL) — cannot judge (detector unproven)"}

Gate verdict text: `DETECTOR UNPROVEN (gate exit 2)`; control binary absent from this image.
No upload, no ratio, no analysis id returned.

## 5. VT leg — NOT RUN

Same `POST /api/vt/scan` on the same binary → identical HTTP 503 body as step 4 (gate refuses
before any engine contact). `/api/vt/lookup` (0.20.2 endpoint) is not in this 0.20.0 image:

    POST /api/vt/lookup → HTTP 404 {"error":"endpoint not found"}

    ls -la /data/vt_key → ls: cannot access '/data/vt_key': No such file or directory

    /app/mantle serve -h → "-vt-key string   Path to VT API key file (optional)"

Recorded: VT leg **NOT RUN** — endpoint family absent / gate 503 / key file absent. No VT result
claimed.

## 6. Woven linux twin — produced; register + exec NOT RUN

Twin: `/tmp/mantle-morph-1798322905`, 22,650,428 B, sha256
`eebdd296fbea37dc13767a83681fe9063e19c9dff3350a15c4f9e869313cfd57`.
Merge dir `/tmp/mantle-merge-3543873131` carries the 0.20.0 init shim:

    internal/provider/provider_entry_3.go:7:func init() { main() }

Run from inside the container (inputs: progs/simple.mtail + input.log alpha/beta/gamma):

    R1 -version : rc 0, stdout 136 B, stderr 0 B
      1.20.13
      mtail version invalid:-use-make-to-build git revision invalid:-use-make-to-build go version go1.25.14 go arch amd64 go os linux
    R4-one_shot: rc 1, stdout 0 B, stderr 2,876 B, last line:
      Error: flag provided but not defined: -progs
    no-args     : stderr ends:
      Error: config not found: no --config, no probe-client.json beside /tmp, no mantle-morph-1798322905.json beside it, and 3 .json files beside it (ambiguous); refusing to start a canary that cannot read its config

Register + exec one command: **NOT RUN**. Cause: this is the 0.20.0 init-hijack build (Q8-03):
the relocated payload's `init()` runs probe-client `main()` before the host; it exits 1 on host
argv (`-progs`) and refuses to start without a config file, so the twin never reaches host mode
and no agent registration or command exec occurs. Rerun of the twin on a 0.20.2 build is required
after image rebuild; not claimed here.

## Acceptance statement

- Measured container named: `coder-cd01-mantle-1` (image ae3047996bcc, version 0.20.0).
- Every step's HTTP status/response quoted above.
- Steps that could not run are named with cause: VT leg (step 5, gate 503 + /api/vt/lookup 404 +
  /data/vt_key absent) and twin register/exec leg (step 6, 0.20.0 init-hijack build aborts).
- No product source edit; no image rebuild; no container recreated. Only runtime scratch under
  `/tmp` in the container and `/data/db` untouched by this unit.

## Evidence provenance

All commands run 2026-12-26 22:0x–22:1x UTC through
`ssh -i /opt/data/.ssh/hostinger_key root@falke-ovh.taile20c3e.ts.net` → `pct exec 100 -- docker exec
coder-cd01-mantle-1` on the live canonical container. `verdict_sha_of_head` is the first 12 hex of
sha256 of this file with that value's field left blanked; the artefact itself is committed to the
worktree repo under `docs/reviews/R2-04_SMOKE.md` and copied to the router artefact repo.
