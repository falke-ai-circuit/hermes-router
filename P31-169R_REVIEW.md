# P31-169R — is the 409 predicate liveness, and does the UI really stop capturing on it?

VERDICT FIX-FIRST /opt/data/tmp/probe123/P31/P31-169R_REVIEW.md b293602ddfcd7eb87ff5385efa2732c3c1d0f0e4 1449 test-pass / 12 pkg-ok / 0 fail (go1.23.12 ./... exit 0); focused 8/0/0 exit 0; vitest 65/65 exit 0

unit: P31-169R review
owner: reviewer
sha: b293602ddfcd7eb87ff5385efa2732c3c1d0f0e4 (branch p31-169; main is 7eb4cb6; not merged)
suite: R1 PASS · R2 PASS · R3 FIX-FIRST (one predicate revert stays green) · R4 PASS · R5 PASS · R6 FIX-FIRST
reviewed_by: reviewer
verdict: FIX-FIRST
verdict_sha_of_head: b293602ddfcd7eb87ff5385efa2732c3c1d0f0e4
open: `latestStreamFrame`'s legacy-fallback tombstone check is not covered by the committed tests — reverting it leaves both TestP31169 tests green (probe shows the branch is reachable and load-bearing). Merge: no until a `late frame after the last stop` test is added.

**Commit:** b293602ddfcd7eb87ff5385efa2732c3c1d0f0e4

RECIPIENT EXPERIENCE: ran the two new server tests through the real mux + websocket at
b293602 (2 PASS), ran the four predicate reversions in a second worktree, rebuilt
`web/dist` from `web/src` in a scratch copy (byte-identical), ran the full vitest suite
(65 PASS) and a mutated 409 branch (1 FAIL, 5 capture calls), and ran `go test -json
./...` under the shipped toolchain (exit 0).

SHAPE parallel internal/server/stream_frames.go:liveStreamIDs (new liveness ledger beside internal/server/stream_frames.go:streamFrameIDs; the stored-frame key `stream_frame:` is untouched)

## §0 — suite-claim conflict resolved (toolchain)

Product toolchain is **Go 1.23**, not 1.25:

- `Dockerfile:19` → `FROM golang:1.23-bookworm AS builder`
- `Makefile:3` → `GOCMD=/opt/data/go/bin/go1.23.12`
- `go.mod` → `go 1.22`
- repo grep for `1.25` / `go1.25` across Dockerfile/Makefile/yml/yaml/sh/go.mod → no hits.

I ran `./...` once under the shipped toolchain
(`GOROOT=/opt/data/sdk/go1.23.12 go test -json -count=1 -timeout 900s ./...`,
`GOFLAGS=-mod=vendor`) at b293602: **exit 0**, 17 packages = **12 pass, 0 fail, 5
no-test skip**, 1449 test-level passes (`internal/server` 972 tests, 222.002s).

The coder's `./...` red was under `/opt/data/sdk/go1.25.0-stock` and is a suite
observation about the existing `internal/server/atomic_write_fsize_test.go`
(`RLIMIT_FSIZE` + testlog flush), not about this fix. I ran that one test alone under
1.25.0-stock: `TestRegistrySave_SurvivesFullDisk` → `ok` exit 0, so the red is
order/full-package dependent as well as toolchain-dependent. Not a blocker while 1.23
is the build toolchain; would become one if 1.25 is adopted.

The diff does not touch the per-stream frame key or `streamFrameIDs`; it adds
`live_stream:` / `stopped_stream:` keys and a new `liveStreamIDs` predicate. P31-167R's
per-stream key is intact.

## R1 — PREDICATE is liveness — PASS

Replaced predicate, `internal/server/stream_frames.go:93`:

```go
func (s *Server) streamFrameIDs(agentID string) []string {
        for key := range s.sessions.MemoriesWithPrefix(agentID, streamFrameKeyPrefix) {
                ids = append(ids, strings.TrimPrefix(key, streamFrameKeyPrefix))
        }
        return ids
}
```

New predicate, `internal/server/stream_frames.go:128-149` (quoted from the worktree):

```go
func (s *Server) liveStreamIDs(agentID string) []string {
        live := make(map[string]bool)
        for key := range s.sessions.MemoriesWithPrefix(agentID, liveStreamKeyPrefix) {
                live[strings.TrimPrefix(key, liveStreamKeyPrefix)] = true
        }
        for key := range s.sessions.MemoriesWithPrefix(agentID, streamFrameKeyPrefix) {
                live[strings.TrimPrefix(key, streamFrameKeyPrefix)] = true
        }
        for key := range s.sessions.MemoriesWithPrefix(agentID, stoppedStreamKeyPrefix) {
                delete(live, strings.TrimPrefix(key, stoppedStreamKeyPrefix))
        }
        ids := make([]string, 0, len(live))
        for id := range live {
                ids = append(ids, id)
        }
        sort.Strings(ids)
        return ids
}
```

Call site, `stream_frames.go:163`:

```go
func (s *Server) latestStreamFrame(agentID string) (frameJSON string, live []string) {
        live = s.liveStreamIDs(agentID)
```

`markStreamLive` is called from `handleV1StreamStart` after `assertContextRef`
(`api_v1_transfer.go:315-317`), keyed by `streamIDFromResult(resp)`, before any frame
can arrive. A live-but-frameless stream is therefore in the candidate list. Proven by
`TestP31169_LiveButFramelessIsACandidate`: A framed, B started-but-frameless → 409
`AMBIGUOUS_STREAM` with `detail.streams = [stream-A stream-B]`; a lone unframed stream
→ 404 `NO_FRAME` naming `stream_id` and `streams`. Both assertions green at b293602.

## R2 — STOPPED STREAM's late frame drops out — PASS

Removal code (`stream_frames.go:116-122` and `187-191`, `retireStreamFrame`):

```go
func (s *Server) markStreamStopped(agentID, streamID string) {
        if streamID == "" { return }
        s.sessions.DeleteMemory(agentID, liveStreamKey(streamID))
        s.sessions.SetMemory(agentID, stoppedStreamKey(streamID), "1")
}
func (s *Server) retireStreamFrame(agentID, streamID string) {
        s.markStreamStopped(agentID, streamID)
        s.sessions.DeleteMemory(agentID, streamFrameKey(streamID))
        s.sessions.DeleteMemory(agentID, legacyStreamFrameKey)
}
```

`liveStreamIDs` subtracts every `stopped_stream:` id after unioning started and framed
ids, so a late frame stored after the stop cannot re-list it. Test assertion at
`p31169_liveness_predicate_test.go:174-175` (green): after stopping A and landing A's
late frame, candidate list is exactly `[stream-B stream-C]`; after B and C stop too,
bare route answers `404/NO_FRAME` (not a 200 with A's late frame).

## R3 — REVERT-RED — FIX-FIRST

Ran each change's revert in a clean detached worktree at b293602
(`/opt/data/tmp/probe123/wt/p31-169mut`):

| # | Revert | Focused result |
|---|--------|----------------|
| 1 | `live = s.liveStreamIDs(agentID)` → `s.streamFrameIDs(agentID)` | RED, exit 1: line 108 `answered 200/, want 409/AMBIGUOUS_STREAM`; line 175 `candidate list ... = [stream-A stream-B stream-C], want [stream-B stream-C]` |
| 2 | remove `markStreamStopped(agentID, streamID)` from `retireStreamFrame` | RED, exit 1: line 175 `[stream-A stream-B stream-C]`, want `[stream-B stream-C]` |
| 3 | remove `markStreamLive` call in `handleV1StreamStart` | RED, exit 1: line 108 `answered 200/, want 409` |
| 4 | remove the legacy-fallback tombstone guard in `latestStreamFrame` (`storedFrameStreamID` + `stopped_stream:` lookup, lines 169-173) | **GREEN, exit 0 — both TestP31169 tests pass** |

**Finding F1 (blocking): the legacy-fallback tombstone guard is untested.** Removing it
leaves `go test ./internal/server -run TestP31169` at exit 0. The branch is not dead: I
wrote an independent probe (`TestZZ_P31169_LateFrameAfterLastStopLegacyFallback`, run
and deleted before filing) that starts A, frames it, stops A, then lands a late frame
when A is the only stored frame. At that point `streamFrameIDs` returns 1, so
`storeStreamFrame` writes A's late frame into `last_stream_frame`. With the guard:
bare route → `404/NO_FRAME`. With the guard removed: bare route → `200` serving the
stopped stream's frame. So the guard is load-bearing, and the committed suite does not
prove it. Add that scenario as a third assertion/test.

## R4 — THE UI — PASS

`web/src/components/agent/ScreenTab.tsx:88-98` (quoted):

```ts
if (e instanceof ApiError && (e.status === 409 || e.code === 'AMBIGUOUS_STREAM')) {
  if (!streamScopedRef.current) {
    streamScopedRef.current = true
    if (streamIdRef.current) {
      setError('More than one stream is live; polling this stream by id')
    } else {
      setError('More than one stream is live and this tab has no stream id; stop and restart the stream')
      stopStream()
    }
  }
  return
}
if (e instanceof ApiError && e.code === 'NO_FRAME') return
```

The 409 sets the one-shot `streamScopedRef`, shows the message, and returns — it does
not fall through to the `api.capture(agentId)` fallback (which remains only for other
errors, line 105). Once scoped, tick polls `api.streamFrameForStream(agentId,
streamIdRef.current)` (`ScreenTab.tsx:73-75`), whose client path is
`/api/v1/agents/{id}/stream-frame/{streamId}` (`web/src/api/client.ts:161-164`);
`ApiError` carries `status` (`client.ts:30-34,68`).

Evidence:

- `ScreenTab.ambiguous.test.ts` 1 PASS under `vitest run` (repo runner, 10 files / 65
  tests PASS exit 0, in a scratch copy with the checked-out `web/` + `package-lock.json`).
- Mutated the 409 condition to `false && ...`: focused test FAILS, `expected "capture"
  to not be called at all, but actually been called 5 times` — the test bites.
- Rebuild check: `npm run build` (tsc + vite) from `web/src` produced
  `assets/index-CO8iWvHg.js` byte-identical to the committed bundle, sha256
  `e08fb7954960af46332027068fd2fc1d26ec4ce3bce67b7063c00b05e9dd02f0`; `diff -r` of the
  built `dist` vs committed `web/dist` → identical. `index.html` points at the new
  chunk; old `index-B2rk1qoc.js` deleted. Bundle contains the 409 handler and
  `More than one stream is live; polling this stream by id`.

## R5 — SUITE + VET at b293602 — PASS

Shipped toolchain go1.23.12, `GOFLAGS=-mod=vendor`:

- `go test -json -count=1 -timeout 900s ./...` → **exit 0**; 17 packages = 12 pass, 0
  fail, 5 no-test skip; 1449 test-level passes + 12 package-level pass events = 1461
  pass actions (matches the parent's "every package ok, internal/server ok 222.106s";
  my run 222.002s). `internal/server`: 972 test passes.
- `go vet ./...` → exit 0.
- Focused `go test ./internal/server -run 'TestP31169|TestP31167|TestP31162' -count=1
  -v` → 8 PASS, exit 0 (2 P31169 + 3 P31167 + 3 P31162); TestP31169 alone 2 PASS.
- Web: `npx vitest run` → 10 files / 65 tests PASS, exit 0.
- Note: coder's `./...` exit 1 under go1.25.0-stock is not reproduced under the ship
  toolchain; see §0. Coder's §C5 "11 ok / 1 fail" is a 1.25-stock count, not a b293602
  result under the product toolchain.

## R6 — VERDICT

**FIX-FIRST.** Core behavior is real and proven: liveness predicate, both revert-red
paths on the main predicate and the stop/live marking, UI 409 answered once with no
capture, rebuilt bundle matches source, full suite + vet green under go1.23.12.

One fix before merge (F1): add a test for a late frame landing after the last stream is
stopped, where it is the only stored frame and `storeStreamFrame` writes it into
`last_stream_frame`; assert the bare route still answers `404/NO_FRAME`. Today
reverting `latestStreamFrame`'s tombstone guard leaves the suite green.

Merge b293602 to main: **no** (after F1's test is added and re-verified, merge).
