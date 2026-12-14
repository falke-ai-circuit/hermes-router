# P31-167R — is the per-stream frame key real, and is the fallback safe?

unit: P31-167R review
owner: reviewer
sha: bd4a050
suite: R1 PASS · R2 PASS · R3 PASS · R4 PASS · R5 PASS · R6 PASS (commands per cell)
reviewed_by: reviewer
verdict: PASS
verdict_sha_of_head: bd4a050d77c5d13006538bc333e6313fc0f0715b
open: the fallback is safe by construction, but the 409 says "live" while it means "holds a stored frame" (a live-but-frameless stream is invisible, a stopped stream's late frame is listed), and the embedded UI answers that 409 by spawning a full capture per tick

Reviewer's use of the deliverable: every cell below is driven through the real mux
(`srv.mux.ServeHTTP`) against a real agent websocket, with an independent probe file
(`internal/server/zz_p31167_probe_test.go`, deleted before filing; worktree clean at
`bd4a050`). Nothing here is a diff read where a run was possible.

## §0 — premises corrected before review

- Target is the unit doc `/opt/data/tmp/probe123/P31/P31-167_STREAM_SCOPED.md` plus the
  code at its head. `git worktree list` gives `/opt/data/workspace-operative/probe
  bd4a050 [main]` and the review worktree `/opt/data/tmp/probe123/wt/p31-167v` detached at
  `bd4a050d77c5d13006538bc333e6313fc0f0715b` — head is the main tip, as claimed ("merged
  to main: yes" ✓).
- **R6's premise is wrong.** This repo does contain UI *source*, tracked, not only built
  `.exe` artefacts: `git ls-files web/src/components/agent/ScreenTab.tsx web/src/api/client.ts`
  → both listed. The artefact's open-line claim is therefore **checkable here**, and true
  (§R6). It must not be labelled unverifiable-from-this-repo.

## R1 — KEY SHAPE — PASS

Key (real, quoted from `internal/server/stream_frames.go:41`):

```go
func streamFrameKey(streamID string) string { return streamFrameKeyPrefix + streamID }  // "stream_frame:"
```

The store call, both arms through one helper (`stream_frames.go:50-68`,
`internal/server/server_ws.go:912-915`, `internal/server/relay_ws.go:2346-2359`):

```go
s.sessions.SetMemory(agentID, streamFrameKey(streamID), frame)      // primary, one key per stream
if len(s.streamFrameIDs(agentID)) == 1 {
        s.sessions.SetMemory(agentID, legacyStreamFrameKey, frame)  // "last_stream_frame", fallback
}
```

Fallback read rule (`latestStreamFrame`, `stream_frames.go:85-95`): 1 per-stream key →
that key; 0 → the legacy key; ≥2 → `""` + the id list, which `handleV1StreamFrame`
turns into `409 AMBIGUOUS_STREAM` (`api_v1_transfer.go:400-408`).

**Can the fallback still return a frame belonging to a different stream? No — and I tried
the four ways it could.** Enumerated by writer, because the fallback has exactly two
writers:

1. *The counted branch* (`len(ids)==1`). The value written is the frame just stored beside
   it, so while the count stays 1 the fallback's value is the unique stream's own frame.
   At count 2 the branch is skipped — measured: A frames, then B frames, and the fallback
   still holds A (`TestZZProbe_FallbackScope`, line 213 assertion, green).
2. *The stream-less branch* (`streamID == ""`, line 57-60) writes with **no count guard**.
   This is the one path that can put a non-current frame in the fallback while others are
   live — but a stream-less frame is by definition not another stream's frame (it carries
   no `StreamID`), and the read side cannot serve it while two per-stream frames exist:
   measured `409 AMBIGUOUS_STREAM` with the stream-less frame sitting in the fallback
   (`TestZZProbe_FallbackScope`, line 225 assertion, green). Collapsed, that same probe goes
   red with `bare route served the stream-less fallback while two streams are live: 200`
   — i.e. the guard is doing work.
3. *Retire* (`retireStreamFrame`, `stream_frames.go:103-106`) deletes the per-stream key and
   the legacy key in two lock acquisitions. I attacked that window specifically: the value
   served inside the gap is either the frame the previous reader already got back
   (identical value, not a later one) or, after the per-stream key is gone, nothing —
   so the observable answer is monotone and never another stream's frame. Not a
   read-skew window that is *observable*; the only residue is that two concurrent stops
   can leave zero per-stream keys while the fallback still holds a stopped stream's own
   frame for the width of one `DeleteMemory` — same stream, so R1's question is answered
   no.
4. *Same-id collisions* across arms: relayed ids are `relay/<link>/<name>`, so a direct and
   a relayed stream cannot share a key space.

The one thing the count cannot see is a live stream that has **not yet produced a frame**:
with A and B live and only A framed, `streamFrameIDs` returns `[A]`, the bare route serves
A and does not 409. That is the pre-P31-167 single-stream answer (the compat path), not a
cross-stream serve — the alternative (409 on liveness) would need a start/stop ledger the
unit deliberately does not add. Named as F2 for the wording it produces, not as a hole.

Evidence: E2 (probe re-run by me), E1 (source quoted at line).

## R2 — CONCURRENCY — PASS

Command:
`GOROOT=/opt/data/sdk/go1.23.12 GOFLAGS=-mod=vendor GOTOOLCHAIN=local GOPROXY=off /opt/data/sdk/go1.23.12/bin/go test ./internal/server -run 'TestP31167|TestZZProbe|TestP31162|TestP1301Strict' -count=1 -v`
→ **9 PASS / 0 FAIL / 0 SKIP**, `ok ... 1.832s`; same selection with `-race` → `ok ... 3.807s`.

My probe (`TestZZProbe_FortyRoundsInterleaved`) is stricter than the unit's three rounds:
40 interleaved rounds, **per-round distinct payloads on both streams** (3000+seq vs
9000+seq), settling until each key equals that round's exact frame bytes before polling, then
asserting id/length/seq per poll; plus three concurrent pollers × 20 iterations with no swap.
Red under key collapse, round 1:
`A served stream="stream-B" len=9001 seq=1, want "stream-A"/3001/1`.
That is a swap caught **at round 1**, not at the end of the run — distinct payloads are
asserted throughout, not just finally.

## R3 — STOP ISOLATION — PASS

`TestZZProbe_StopIsolationBites` (green): stop A → A `404 NO_FRAME`; B still `200`
`stream-B`/9001; B's next frame is fresh (`seq 2`/9002) and the **bare route now serves B**;
fallback holds `stream-B`; stop B → A, B and the bare route all `404 NO_FRAME`, zero
per-stream keys, fallback empty.

Its killing power, measured: with the key collapsed to the agent-level key,
`--- FAIL: TestZZProbe_StopIsolationBites (0.03s)`
`B after stopping A: 404 stream="" len=-1, want 200/stream-B/9001`.
The delivered `TestP31167_StopIsolation` **passes under the same collapse** — see R4/F1.

## R4 — FALSIFICATION — PASS (with one artefact-accuracy finding)

Falsification applied: `streamFrameKey` → `legacyStreamFrameKey` (route kept intact, one-line
mutation), then
`... go test ./internal/server -run 'TestP31167|TestZZProbe' -count=1 -v`
→ log `/opt/data/tmp/probe123/P31/p31167r_red_keycollapse.log`:

```
--- FAIL: TestP31167_TwoStreamsDistinctFrames (0.04s)
    p31167_stream_scoped_test.go:304: C1: stream A's frame is not keyed by its stream
    (stream_frame:stream-A has 0 bytes); the agent-level key holds stream "stream-B" — the second live stream overwr...
--- PASS: TestP31167_StopIsolation (0.05s)
--- FAIL: TestP31167_RelayedArmUsesStreamKey (3.06s)
    p31167_stream_scoped_test.go:449: timed out waiting for relayed per-stream keys
--- FAIL: TestZZProbe_FortyRoundsInterleaved (0.53s)
--- FAIL: TestZZProbe_StopIsolationBites (0.03s)
--- FAIL: TestZZProbe_FallbackScope (0.04s)
```

Restored with `git checkout -- internal/server/stream_frames.go`; `sha256sum` =
`246a167f218d1498b4fe17e2a010dafb3ca6f152029217f122dff0945ecf2e69`, identical to the backup
taken before the mutation. Green re-run after restore: 9 PASS / 0 FAIL (R2 command).

**F1 (artefact accuracy, M2).** The artefact's C4 presents
`FAIL: TestP31167_StopIsolation ... "404 page not found"` as part of the red set. That red
comes from the pre-fix **route not existing** (the revert to `57486a3` removes
`/stream-frame/{stream_id}`), not from the key shape: with the route present and the key
collapsed, `TestP31167_StopIsolation` is **green** (above). So C4's stop-test red does not
evidence the key, and a reader who takes it as a guard on key shape is misled. The collision
claim is independently carried by `TestP31167_TwoStreamsDistinctFrames`, so this is a
credibility/wording defect, not a coverage hole in the claim that matters — but the stop
test's own line count should not be read as falsification. Recommended (not blocking): give
the unit a stop test that fails on the key alone (the shape of my probe's stop case).

Also re-derived: full package `go test ./internal/server -count=1` → `ok ... 259.699s`
(E1). The artefact's counts `841 PASS / 0 FAIL / 3 SKIP` were **not** re-derived with `-v`
(M2, treated as E4 — not load-bearing here); my own run is green either way.

## R5 — AMBIGUITY — PASS

Two live streams, bare route: `409`, code `AMBIGUOUS_STREAM`, message
`"more than one stream is live for this agent; poll the stream by id"`
(`api_v1_transfer.go:400-401`), detail carries `streams` and `reason`.
Listing asserted exactly per round: `live[0]==sidA && live[1]==sidB`, i.e.
`[stream-A stream-B]` sorted (`streamFrameIDs` sorts), in all 40 rounds of the R2 probe — it
was the *probe* that was wrong first (`details` vs `detail`), not the server.

Compatibility path intact: with one live stream the bare route serves that stream
(`TestP31162_DirectStreamFrameUnchanged` green in the 9-pass run; and after stopping A, the
bare route served B `200`/9002 in R3). Named route
`GET /api/v1/agents/{id}/stream-frame/{stream_id}` (`api_v1.go:517`) answers typed
`NO_FRAME` with `detail.stream_id` for a stopped or unknown stream, and refuses any query
parameter on both routes through the shared `refuseStreamFrameQuery`
(`TestP1301Strict.../5 stream-frame` included and green).

**F2 (naming, M2).** "live" is `MemoriesWithPrefix(agentID, "stream_frame:")` — streams that
**hold a stored frame**, not streams that are running (`handleV1StreamStart` records
nothing). Consequences: a live stream that has not yet framed is absent from the 409 list;
a stopped stream whose frame arrives *after* the acknowledged stop re-creates its key
(`storeStreamFrame` has no tombstone; `retireStreamFrame` only deletes at `api_v1_transfer.go:368`)
and is then listed as "live". A caller who trusts the list can be told a stopped stream is
live. No cross-stream value is served either way, so R1/R5 stand; the word should be
"streams with a frame", or the set should come from a start/stop ledger.

## R6 — HONESTY — PASS

The artefact's open line: *"the embedded UI still polls the stream-less route (correct for one
live stream; two live streams now get 409 AMBIGUOUS_STREAM instead of a wrong frame — the UI
has not been taught to poll `/stream-frame/{stream_id}`)"*. Checked, and true:

```
web/src/api/client.ts:155-156   streamFrame: (id: string) => apiFetch<unknown>(`/api/v1/agents/${encodeURIComponent(id)}/stream-frame`)
web/src/components/agent/ScreenTab.tsx:65-66   const frameData = await api.streamFrame(agentId)
```

and the built bundle is committed and embedded (`embed.go:15  //go:embed all:web/dist`;
`web/dist/assets/index-B2rk1qoc.js` contains `stream-frame`), so what ships matches the source.

**F3 (consequence, M2).** `ScreenTab.tsx:74-81`: the catch around `api.streamFrame` falls
back to `api.capture(agentId)` **per tick**. With two streams live the bare route now answers
409, so the UI takes that branch — a full PowerShell capture at the tick rate, on the exact
scenario this unit enables, silently (no error shown, the `setError` path is only reached
when the capture also fails). The artefact declares the UI is not taught; it does not say the
un-taught path degrades to capture rather than to a visible refusal. Not a defect of this
diff, but it is the recipient-visible cost of shipping the server half alone.

**F4 (doc drift, M3).** `docs/contracts/P10-04_CONTRACT_V3.md:359` still states of
`stream-frame`: *"The frame belongs to the stream started earlier; there is nothing to select
per frame"* — the new per-stream route makes that line stale. The artefact cites §5.5 row 5 /
§5.6 for the selector choice but does not list the contract line as updated.

## Shape (G-SHAPE-FINDING)

SHAPE reuse `internal/server/session.go:MemoriesWithPrefix` — the fix adds one prefix read and
one `DeleteMemory` to the existing `SessionManager` store (no parallel store: `grep -rn
'MemoriesWithPrefix\|DeleteMemory' --include=*.go . --exclude-dir=vendor` outside the diff
returns nothing), and both frame arms (`server_ws.go:914`, `relay_ws.go:2354`) collapse into
the one `storeStreamFrame` helper so they cannot drift. The only genuinely new surface is the
`/stream-frame/{stream_id}` route, which reuses `writeStreamFrame` and the shared
`refuseStreamFrameQuery`.

## Nemesis (hostile attacks, all addressed)

1. Collapse the key, keep the route → delivered stop test stays green (decoration found, F1);
   collision and relay tests bite (R4).
2. Two streams live, only one framed → bare route serves the framed one, no cross-stream serve
   (R1 case 1/§F2).
3. Stream-less frame written while two streams live → fallback holds it, bare route still 409
   (`TestZZProbe_FallbackScope` line 225); collapse turns this red (proves the guard).
4. Stop A, B frames next → fallback becomes B, bare route serves B fresh (R3).
5. 409 listing accuracy → exact sorted ids over 40 rounds; "live" overstates (F2).
6. Concurrency pressure → 3 pollers × 20, plus `-race` on the whole selection: clean (R2).

## Drift

- Request drift: none — the question asked (real key? safe fallback?) is the question
  answered; cells R1-R6 each carry the command behind them.
- Implementation drift: none — the shipped code is the helper + two call sites + one route the
  artefact describes; the two arms really do share one writer.
- Verification drift: one (F1) — C4's stop-test red attributes a route-absence failure to the
  key collapse. It does not change the verdict; it does change what that test line may be
  cited for.

Verdict: **PASS** — the per-stream key is real (two independent falsifiers go red without it),
the agent-level fallback has no window that can serve another stream's frame, and the bare
route's compatibility answer survives single-stream and post-stop cases. F1-F4 are wording,
consequence and doc findings, none of them a wrong-frame path.
