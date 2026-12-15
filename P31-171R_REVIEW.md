VERDICT PASS /opt/data/tmp/probe123/P31/P31-171R_REVIEW.md 7eb4cb6 8/0/0 focused; 1447/0/12 full

```
unit: P31-171R review
owner: reviewer
sha: 7eb4cb683ef5ff47a1330885ab4e1a9e2a675883 (branch p31-171, merged to main: no — origin/main b19a395)
suite: R1 PASS | R2 PASS | R3 PASS | R4 PASS | R5 PASS | R6 PASS (6 PASS / 0 FAIL) — every cell re-derived here
reviewed_by: reviewer
verdict: PASS
verdict_sha_of_head: 7eb4cb683ef5ff47a1330885ab4e1a9e2a675883
open: prod (radxa container /app/probe + balrog-win exe) runs unmerged 7eb4cb6; both binaries are byte-exact builds of 7eb4cb6 (reproduced); merge 7eb4cb6 to main = YES, which closes the drift; rollback artefacts exist on both hosts; F1 process finding below
```

**Commit:** `7eb4cb683ef5ff47a1330885ab4e1a9e2a675883` — "P31-171: non-X11 capture reaches platform CaptureDisplay; stream gate matches frame backend". `origin/p31-171 == 7eb4cb6`; `origin/main == b19a395`; not merged.

**SHAPE** reuse `internal/agent/capture.go:captureSeam` — the new `platformCaptureSeam` implements the existing seam; `handleCapture`'s hash/encode path is reused unchanged, no parallel capture pipeline.

RECIPIENT EXPERIENCE: before reading source I called the deliverable live from the OVH API — relayed `capture` on balrog-win, `capture`/`stream-start`/`exec` on radxa-e54c, `capture`/`exec` on gorproxmox, and `certutil` for the deployed exe hash. All evidence below is E1 (observed here) or E2 (re-derived here).

## R1 — LIVE ON ALL THREE — PASS

Vantage: `http://10.10.10.100:7701` (OVH) with the P31 token; relayed agent id `relay%2Ffwd-srv-073dd2f8%2Fbalrog-win`.

**Windows (relayed) capture — 200 real PNG.** `POST /api/v1/agents/relay%2Ffwd-srv-073dd2f8%2Fbalrog-win/capture {"format":"png"}` → HTTP 200. Recomputed here:

- base64-decoded bytes: 620156; `size_bytes` 620156 (equal); sha256 `08122dcdd4b0d15bdd5f00639721f80875eb9fbd221a07d0aa3bb8fc4b009819`
- header: `89504e470d0a1a0a` (PNG), IHDR 1920 x 1080; meta `format png`, `source screen_region`, `detail.encoded_by agent`, `context_ref.resolved display::0`
- `hash` `sha256:7636d22c7e41b2f96603f16ee3aadee68a96a105b8f18329dd227d2f4e84408e` — independently recomputed: decoded PNG converted to RGBA (PIL 13.0.0), sha256 of raw RGBA bytes `7636d22c…` **match**. So the 200 carries real decoded pixels, not just a base64 blob.
- A first capture at 10:29 returned 620265 B / sha `5b456e5b…` / pixel hash `ed9e2a04…`; the 10:33 capture returned the coder's exact 620156 / `08122dcd…` / `7636d22c…`. The screen is live, so size/sha are per-frame; the later match confirms the artefact's quoted numbers are reproducible.

**Headless Linux (radxa-e54c) — typed 501 naming the missing display.** `POST /api/v1/agents/radxa-e54c/capture {}` → HTTP 501:

```json
{"ok":false,"error":{"code":"PRIMITIVE_UNSUPPORTED","message":"capture: context \"\" has no display to capture; no X11 display is available and this build's capture backend is X11 only","detail":{"context":"","ran":false,"reason":"NO_BACKEND","window":""}}}
```

That is the NEW message from `internal/agent/geometry_linux.go` (`primitive == "capture"` branch); the old binaries still say "has no X display to place a window-relative point in".

**Third live agent (gorproxmox, v1.20.11, untouched)** — `capture {}` → HTTP 501 with the OLD wording ("no X display to place a window-relative point in"). Still a typed refusal, no crash; gorproxmox was deliberately not updated (not in this deploy).

**Non-capture call still works.** `POST …/balrog-win/exec {"command":"hostname"}` → 200, stdout `BALROG\r\n`, exit_code 0. `POST /agents/radxa-e54c/exec` → 200 (used for the binary hashes below). Agent versions now: radxa-e54c 1.20.13, balrog-win 1.20.13, gorproxmox 1.20.11.

## R2 — STREAM GATE — PASS

Read the test (not just its name): `internal/platform/p31171_stream_gate_test.go` has 4 subtests against `ScreenStreamStart` — no tool refuses naming import/scrot; import alone succeeds; scrot alone succeeds; ffmpeg alone refuses. Production code: `internal/platform/platform_linux.go` `linuxCaptureTool()` (LookPath import then scrot) is called by both `CaptureDisplay` and `ScreenStreamStart`. `internal/agent/agent_stream.go:151` `streamFrames` calls `a.plat.CaptureDisplay` — ffmpeg is invoked nowhere in the frame path. So gate == backend.

Live on radxa-e54c: `POST /stream-start {"fps":5,"quality":80}` → HTTP 503 `{"code":"PLATFORM_NOT_SUPPORTED","message":"streaming requires a display capture tool (import or scrot not found)"}`; exec `which import scrot ffmpeg` → empty (none present). New message, no ffmpeg name. Accept-with-import/scrot cannot be exercised live without adding a binary to the container; the subtests (plus R4 revert-red) carry that cell.

## R3 — DEPLOYED PROVENANCE AND ROLLBACK — PASS (with F1 below)

**What is deployed.** radxa-e54c container `/app/probe`: sha256 `e41c079db37aad4c69c686d51d79031ea2f90f03ffe6ddede4a543e4671bad13`, 16,279,310 B, mtime 2026-12-15 10:08:14; `/proc/1/exe -> /app/probe`; process start 10:08:28 (container uptime 1376 s at 10:30); `/app/probe version` → `PROBE v1.20.13`. balrog-win `C:\Users\petrich\Downloads\probe_balrog-win.exe`: certutil SHA256 `92dd29c272c84c23ab2740f5bacadcd760e60192aa86a1065827b8e4da6628e9`, 17,387,520 B; agent reports 1.20.13.

**How the 7eb4cb6 correspondence was checked (E2, exact reproduction).** I made a clean detached worktree at 7eb4cb6 (`/opt/data/tmp/probe123/wt/p31-171r`, `git status --porcelain` empty) and rebuilt with the coder's own recipe (found in the coder session log): `GOROOT=/opt/data/sdk/go1.23.12 GOTOOLCHAIN=local GOFLAGS=-mod=vendor`, `go build -trimpath -ldflags '-X github.com/falke-ai-circuit/probe/internal/version.Semver=1.20.13' ./cmd/probe/` for GOOS/GOARCH windows/amd64, linux/arm64 (CGO_ENABLED=0) and linux/amd64 (CGO_ENABLED=1). My outputs:

```
7e12670e61ea102a76557cfcdffb4c36a3e7cac27123fe192337ee186111f6c0  rebuild_ld_amd64
e41c079db37aad4c69c686d51d79031ea2f90f03ffe6ddede4a543e4671bad13  rebuild_ld_arm64
92dd29c272c84c23ab2740f5bacadcd760e60192aa86a1065827b8e4da6628e9  rebuild_ld_windows.exe
```

Both live hashes equal my rebuilds bit-for-bit. (A build without the `-X …Semver=1.20.13` ldflag differs — `60d9d47f…` arm64 / `123f3682…` windows — so the ldflag was load-bearing for the match; with it, deterministic, including a second identical rebuild.) The deployed binaries are builds of `7eb4cb683ef5ff47a1330885ab4e1a9e2a675883`.

**Plainly: prod runs an unmerged branch.** Both `radxa-e54c` (/app/probe) and `balrog-win` (exe) run `7eb4cb6` from branch `p31-171`; `origin/main` is `b19a3952fa21226fe0b273360040a605a052d9aa` and does not contain it. The hosts are ahead of main by exactly this unit's 7 files (460+/15-).

**Rollback path (both pre-existing; I ran none of these).**
- balrog-win: old exe parked at `C:\Users\petrich\Downloads\probe_balrog-win.exe.old`, 12,318,208 B, sha256 `d90da5a0d72a51935a7b7bf624ebc6600576eaebc561a7b9080257a853679da7`. Revert: stop the running exe, copy `.old` over `probe_balrog-win.exe`, relaunch with `--config C:\Users\petrich\Downloads\probe_balrog-win-config.json` (e.g. via `POST /api/v1/agents/relay%2Ffwd-srv-073dd2f8%2Fbalrog-win/exec`).
- radxa: old binary parked inside the container as `/app/probe.p31171bak`, 16,163,331 B, sha256 `0eba1798bb55f595d14eb0487a2ab01b0e7c74098f239c3e1043663c182d7f3c`. Exact command (not executed): `sshpass -p radxa ssh radxa@100.71.4.28 "docker exec probe-radxa-v12013 cp /app/probe.p31171bak /app/probe && docker restart probe-radxa-v12013"`; alternative: recreate the container from its image `ghcr.io/falke-ai-circuit/probe@sha256:1eec244e653582ecc6e5aeb2d0822bd10a739ebc0438b1a05a950a4afb0e1af2` (v1.20.13 main build).

## R4 — REVERT-RED — PASS

Own worktree `p31-171r` at 7eb4cb6, go1.25.0-stock / `-mod=vendor`.

- Revert capture fix (`git checkout b19a395 -- internal/agent/capture.go internal/agent/geometry_linux.go`): `go test ./internal/agent/ -run '^TestP31171' -json` → exit 1, 3 cells: 1 pass / 2 fail. FAIL `TestP31171_PlatformCaptureUsesCaptureDisplay` ("capture refused: PRIMITIVE_UNSUPPORTED capture: context \"\" has no X display …") and `TestP31171_HeadlessLinuxCaptureIsTypedNoDisplay` (message = old "no X display to place a window-relative point in"). The window-refusal cell stays green at base, as expected (base also refuses windows).
- Revert gate change (`git checkout b19a395 -- internal/platform/platform_linux.go`): `go test ./internal/platform/ -run '^TestP31171' -json` → exit 1, 5 cells: 0 pass / 5 fail — parent + all 4 subtests: "import present and no ffmpeg: streaming requires ffmpeg (not found)", "scrot … streaming requires ffmpeg", "refusal still names ffmpeg", and "ffmpeg alone succeeded" (base accepted it).
- Restored both files (`git checkout HEAD -- …`); `git status --porcelain` empty, HEAD 7eb4cb6.

## R5 — SUITE + VET AT 7eb4cb6 — PASS

Run by me in `/opt/data/tmp/probe123/wt/p31-171v` (7eb4cb6, clean), `GOROOT=/opt/data/sdk/go1.25.0-stock GOFLAGS=-mod=vendor GOTOOLCHAIN=local`:

- focused: `go test ./internal/agent/ ./internal/platform/ -run '^TestP31171' -count=1 -json` → exit 0; cells 8, pass 8, fail 0, skip 0; 8+0+0 = 8 OK; 2 packages pass.
- full: `go test ./... -count=1 -json -timeout 1800s` → exit 0; cells 1459, pass 1447, fail 0, skip 12; 1447+0+12 = 1459 OK; packages 12 pass / 0 fail / 5 skip (17 total — the 5 skips are packages with no test files).
- `go vet ./...` → exit 0, 0-byte log.

Arithmetic note vs artefact: its "1447/0/12, 12 pkgs ok / 0 fail" matches cells and tested packages; the raw package tally is 17 entries because 5 no-test packages are reported skip.

## R6 — VERDICT — PASS, merge 7eb4cb6 to main: YES

The code change is correct on all cells, tests bite when reverted, suite and vet are clean, and the deployed binaries are exact builds of the reviewed head. Merge `7eb4cb6` to main.

Findings:

- **F1 (process, non-code; disclose-not-blocking):** the unit deployed builds of an unmerged branch to two live hosts (radxa `/app/probe`, balrog-win exe) before review/merge. The cells demanded live evidence from the fixed binary, and the deploys are truthful in the artefact, but prod now runs code main does not contain — deployment drift until the merge lands. Resolution: merge 7eb4cb6 to main (recommended, yes), after which prod == main byte-for-byte (the exact builds above); if the merge is not taken, use the rollback paths in R3. I performed no rollback or deploy.
- **F2 (minor accuracy):** the artefact's "12 pkgs ok / 0 fail" omits that `go test ./...` lists 17 packages with 5 no-test skips; the 1447/0/12 cell counts are exact.
- **F3 (observation):** capture image sha/size are per-frame (620265/`5b456e…` at 10:29 vs 620156/`08122dcd…` at 10:33); the coder's quoted value reproduces exactly when the screen is idle. Not a defect.

Hostile attacks tried: (1) deployed sha could be a build of a dirty/different tree — refuted by exact bit-for-bit rebuild from 7eb4cb6 with the recorded ldflags (and a no-ldflags build differs, showing the match is not fluke); (2) tests could be decorative — refuted by two reverts going red (capture 2 fails, gate 5 fails); (3) capture could be a cached/forged 200 — refuted by fresh per-frame sizes and independent PIL RGBA pixel-hash match; (4) radxa could still be running the old in-memory binary with the new file on disk — refuted by `/proc/1/exe -> /app/probe`, process start 10:08:28, and the new refusal wording only present in 7eb4cb6.
