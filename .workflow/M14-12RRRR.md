**Commit:** b341dfb75b3ebd8d767a89929d718f29223c4158
reviewed_by: reviewer
verdict: FIX-FIRST
verdict_sha_of_head: b341dfb75b3ebd8d767a89929d718f29223c4158
unit: M14-12RRRR
workflow: wf_anchor

# M14-12RRRR — step 6 only (VM runs) at b341dfb

Repo /opt/data/workspace-coder/ANCHOR HEAD b341dfb75b3ebd8d767a89929d718f29223c4158 (`git status --porcelain` 0
lines). Read-only on product code; reviewer made no product-code edits.
Steps 4, 5, 7, 8 are not re-walked (M14-12RRR at b341dfb passed them).

## Build / canary provenance
- Binary /opt/data/tmp/anchor/M14/anchor-b341dfb (25976926 B, sha256
  `1b73c6dd66121e4ce315f1baba4aa7c127f1b378e5f3141f70c90d91e607703f`) mounted at /usr/local/bin/anchor-r8.
- Canary `anchor-m1412rrrr` on CT400 (pct exec 400), 127.0.0.1:18088->8080, data copy /tmp/m1412rrrr/data
  from /var/lib/anchor, NAS /mnt/nas mounted. `/api/v1/meta` commit b341dfb75b3ebd8d767a89929d718f29…,
  build_date 2027-01-01, pve_version 9.2.2, health 200.
- Image: `ghcr.io/falke-ai-circuit/anchor:v1.4.0` for the first run (deployment 6). After deployment 6 failed
  ISO_TOOL_MISSING, a derived canary image `anchor-canary-xorriso:b341dfb` was built on CT400:
  `FROM ghcr.io/falke-ai-circuit/anchor:v1.4.0` + `apk add --no-cache xorriso` (xorriso 1.5.6 confirmed in
  the image) — deployment 7 ran on it. Nothing else in the image was changed.
- Archive staged from `_unassigned/CELEBRITY_SILHOUETTE/2026-10-17_v1` hardlinked into
  `anchor/exchange/m1412rrrr/2026_12_31_C2018_M1412RSIL_{BU,Database}.7z` (BU 110292010 B, Database
  1739056317 B); imported + approved in this window: archive id a59b81c4173873a299fc8432ef70a6c0,
  dir anchor/backups/ships/C2018/M1412RSIL/2026-12-31_v1, parts BU + Database, set_state complete.
- Residual VM 101 from the prior window (deployment 7 at M14-12RRR, temporary=1, STOPPED) was checked at
  2027-01-01T01:56:33Z and was absent (`qm config 101`: configuration file does not exist); deployment 6
  in this window cloned a fresh VM 101, which was destroyed after the run (see Cleanup).

## Run 1 — deployment 6, image ghcr.io/falke-ai-circuit/anchor:v1.4.0 (no xorriso)
`POST /api/v1/deployments` 202, deployment id 6, vmid 101, name m1412rsil-v1, template 203, temporary=1,
snapshot_archive_id a59b81c4…, helpers adjust_licence + visual_check {dna_root=C:\dna, hwid=A4C1-9F2E-7B30-DE11}.
Stage record (deploy_stages, deployment 6):

| idx | stage | state | started | ended | message |
|-----|-------|-------|---------|-------|---------|
| 0 | validate | done | 02:11:53.29 | 02:12:03.45 | |
| 1 | provision_volume | done | 02:12:03.46 | 02:12:03.46 | |
| 2 | extract | done | 02:12:03.46 | 02:27:05.85 | |
| 3 | clone | done | 02:27:05.85 | 02:27:07.55 | |
| 4 | config | **failed** | 02:27:07.55 | 02:35:52.02 | `config: payload media: build iso: iso: ISO_TOOL_MISSING: xorriso not found in PATH: exec: "xorriso": …` |
| 5 | start | pending | — | — | never ran |
| 6 | post_provision | pending | — | — | never ran |
| 7 | archive | pending | — | — | never ran |

Deployment 6 ended failed 02:35:57. Root cause verified, not inferred: the released image carries no ISO
tool — `docker exec anchor-m1412rrrr ls -l /usr/bin/xorriso /usr/bin/mkisofs /usr/bin/genisoimage` → all
"No such file or directory"; same three absent inside prod `deploy-anchor-1` (also
ghcr.io/falke-ai-circuit/anchor:v1.4.0). `deploy/Dockerfile:36` installs the package
(`apk add --no-cache ca-certificates curl p7zip xorriso`) since 5fa9b9e (M12-54, 2026-12-29), and
`internal/iso/iso.go:9` states "the deploy image installs it" — the published v1.4.0 image does not.
Every deploy whose config stage builds payload media (post_provision payload) fails here on the shipped image.

## Run 2 — deployment 7, derived image with xorriso
Staged again (`POST /api/v1/ship-archives/stage` 201, upload id ccbfab795c8f41cb458c3cc162b7d3af),
`POST /api/v1/deployments` 202 at 02:45:15, deployment id 7, vmid 101, same options and helpers.
Stage record (deploy_stages, deployment 7):

| idx | stage | state | started | ended | message |
|-----|-------|-------|---------|-------|---------|
| 0 | validate | done | 02:45:15.89 | 02:45:26.50 | |
| 1 | provision_volume | done | 02:45:26.50 | 02:45:26.54 | |
| 2 | extract | done | 02:45:26.54 | 03:00:41.04 | |
| 3 | clone | done | 03:00:41.04 | 03:00:42.66 | |
| 4 | config | done | 03:00:42.67 | 03:11:26.87 | payload ISO 4,371,046,400 B built, uploaded `nas-isos:iso/anchor-payload-7.iso`, attached sata1, then cdrom detached + iso deleted at 03:13:44 |
| 5 | start | **done** | 03:11:26.87 | 03:12:00.38 | VM 101 started; guest agent ping ok after 0s (attempt 1) at 03:12:01 and again 03:12:19 |
| 6 | post_provision | **failed** | 03:12:00.38 | 03:13:45.74 | `post_provision: payload expand exec exit=5: Exception calling "ExtractToFile" with "3" argument(s): "The file 'C:\Temp\anchor-7\BU\fc61_hosts' already exists."` |
| 7 | archive | pending | — | — | never ran |

Deployment 7 row: status failed, current_stage 5, progress 55, error_code STAGE_FAILED, started_at
2027-01-01T02:45:15.88, ended_at 2027-01-01T03:13:45.74, created_vm=1. `deploy_helper_runs` for
deployment 7 is empty — adjust_licence and visual_check never executed (post_provision died before helpers).

Event log tail for deployment 7 (deploy_events ids 233-240):
- 03:12:01 `post_provision: agent wait: ping ok after 0s (attempt 1)`
- 03:12:19 `post_provision: payload expand exec error (pve PVE_ERROR /nodes/proxmox/qemu/101/agent/exec-status?pid=2776: VM 101 qga command 'guest-exec-status' failed - got timeout); re-waiting for the agent`
- 03:12:19 `post_provision: agent wait: ping ok after 0s (attempt 1)`
- 03:13:44 `post_provision: cdrom detached slot=sata1` / `iso deleted volid=nas-isos:iso/anchor-payload-7.iso`
- 03:13:45 stage 6 failed, stage 6 state failed, deployment failed STAGE_FAILED

The expand exec had already run and written `C:\Temp\anchor-7\BU\fc61_hosts` before the qga
`guest-exec-status` poll timed out; the retry re-ran the expand script and it fails on the existing file
(ExtractToFile without overwrite) — the retry path is not idempotent.

## Step 6 verdict — VM RUNS

| Item | Result | Evidence |
|------|--------|----------|
| VM 101 running in PVE | **PASS** | `qm status 101` → `status: running` at 03:16:11Z; `qm config 101` name `m1412rsil-v1`, description carries `anchor-deploy:7`, cores 2, agent 1 |
| VM reachable and booted | PASS | guest agent ping ok immediately after start (03:12:01, 03:12:19); payload expand executed inside the guest (exit 5 on file-exists, i.e. the script ran in Windows) |
| UI visual confirm | PASS | fleet card `vm-card-101` text: `m1412rsil-v1 #101 10.99.0.1 ● RUNNING no collection 2 vCPU 4.0 GiB RAM 200 GiB disk … uptime 4m anchor C2018/M1412RSIL v001 · v1 · by user:1 · 1/1/2027, 2:45:15 AM`; screenshot /opt/data/tmp/anchor/M14/M14-12RRRR_step6_fleet.png (160865 B, sha256 9eb2c2c7f587aa5dbd401aae405ab495cb3543a07a6d144873870978d3961984) |
| Wall-clock to VM running | — | deploy 7: submit 02:45:15.89 → start done 03:12:00.38 = **26 m 45 s** (extract 15 m 15 s, config 10 m 44 s incl. 4.37 GB ISO build+upload, start 34 s). Run 1 (shipped image): submit 02:11:53 → config fail 02:35:52 = 23 m 59 s, VM never started |
| Deploy completes with helpers | **FAIL** | deployment 7 failed at stage 6 post_provision 03:13:45; helper runs empty; archive stage (7) pending, VM left running on a failed deployment |

## Verdict: FIX-FIRST

Step 6 "VM runs" is observed (VM 101 running, guest agent live, UI shows ● RUNNING, 26 m 45 s to start),
but the deploy leg does not complete and two blocking defects were isolated:

1. **Image lacks xorriso** (blocking, owner: release/packaging). ghcr.io/falke-ai-circuit/anchor:v1.4.0
   (canary and prod deploy-anchor-1) has no xorriso/mkisofs/genisoimage; `deploy/Dockerfile:36` installs it
   since 5fa9b9e (M12-54). Deployment 6 fails at stage 4 config: `iso: ISO_TOOL_MISSING: xorriso not found
   in PATH`. A derived image adding only xorriso (`anchor-canary-xorriso:b341dfb`) gets past config.
   The repro for deployment 7 is the shipped-image gap closed by hand, not a product-code change.
2. **post_provision payload expand retry is not idempotent** (blocking, owner: coder). After the qga
   `guest-exec-status` timeout at 03:12:19 deployment 7 re-ran the expand script, which fails
   `ExtractToFile` on the already-written `C:\Temp\anchor-7\BU\fc61_hosts` (exit 5) and fails the
   deployment at stage 6. `deploy_helper_runs` is empty: adjust_licence and visual_check never ran; stage 7
   archive never ran; Proxmox tag `anchor-deploy:7` and the fleet card are present from earlier stages.

Not re-walked (carried PASS from M14-12RRR at b341dfb): steps 4, 5, 7, 8. No suite run (read-only on
product code).

## Cleanup
Canary container anchor-m1412rrrr removed on CT400; derived image anchor-canary-xorriso:b341dfb removed;
/tmp/m1412rrrr, /tmp/anchor-b341dfb, /tmp/step6_fleet.png removed; NAS anchor/exchange/m1412rrrr and
anchor/backups/ships/C2018/M1412RSIL removed. Residual temporary VM 101 (deployment 6/7, temporary=1,
running at 03:16:11Z) stopped and destroyed: `qm stop 101`, `qm destroy 101 --purge
--destroy-unreferenced-disks 1` → disk vm-101-disk-0 removed, 101.conf purged, `lvs | grep -c vm-101` = 0.
Prod deploy-anchor-1 untouched (not restarted, Up 4 days healthy); no PVE writes to templates 200-206 /
VMs 307-313 / 102.
