unit: P31-162R review
owner: reviewer
sha: bc74a51
suite: go test ./internal/server/ -run 'Stream|Relay' -count=1 -> 77 run / 77 pass (75 top-level + 2 subtests) / 0 fail / 0 skip, ok 18.597s; go vet ./... -> exit 0, 0 lines out; mutation M1 (arm deleted) -> 2 FAIL (TestP31162_RelayedStreamFrameStoredAndServed, TestP31162_RelayedStreamFrameNotAMessage), M2 (fallthrough) -> 1 FAIL (TestP31162_RelayedStreamFrameNotAMessage, "stored as a MESSAGE: [msg_1797275520531]"), restored -> 77/77; reviewer E2E through production relay code -> 200 with frame, 0 msg_ rows (reds when the arm is removed)
reviewed_by: reviewer
verdict: PASS
verdict_sha_of_head: bc74a5132754576dd8d9808886761c910533b73f
open: host-level proof absent — the OVH server still runs pre-fix image c678d520 (v1.20.12, revision 1b02db8) so no live relayed frame has been served from a build containing bc74a51; the chain is proven in-process through the production relay code, and R6 lists five pre-existing relayed-switch asymmetries outside this unit's fix

# P31-162R — relayed stream frames: stored, served, kept out of session memory

Review of `bc74a51` ("P31-162: store and serve stream frames for a relayed agent") in
`/opt/data/workspace-operative/probe`, `origin/main` head at dispatch.

Worktree: `/opt/data/tmp/probe123/wt/p31-162r`, detached at `bc74a51`. The shared clone's
HEAD was not touched.

Toolchain: `GOROOT=/opt/data/sdk/go1.23.12`, `GOPATH=/opt/data/gopath`, `GOFLAGS=-mod=vendor`.

SHAPE reuse `internal/server/server_ws.go:914` — the new arm is the direct arm's own
`SetMemory` statement, same key, same value expression, no helper added and no duplicated
logic; the 235 new lines are the test file (new cells, not new production code).

## Verdict table

| Cell | Question | Verdict | Evidence |
|------|----------|---------|----------|
| R1 | Relayed `stream_data` arm exists and mirrors the direct arm | PASS | E1 — both arms quoted, identical statement |
| R2 | Relayed frames no longer re-serialised into `msg_<millis>`, and the exclusion is `stream_data` only | PASS | E1 — real-relay probe: stream_data 0 rows, health_result still stored |
| R3 | `internal/relay/` untouched | PASS | E1 — `git show --stat` lists 2 files, both `internal/server/` |
| R4 | Coder's cells bite on the claimed mutations | PASS | E1/E2 — 77/77 green; M1 and M2 red exactly the named tests |
| R5 | The served shape is the shape the UI reads | PASS | E1 — identical stored bytes, single reader; real-relay 200 with `frame` |
| R6 | No sibling envelope type left in the same hole | PASS with open items | E1 — full switch inventory below; five pre-existing asymmetries, none carrying a servable frame |
| R7 | The artefact is honest | PASS, one correction owed | E1 — every claim re-derived; "open: none" understates (host E2E unmeasured) |

## R1 — the arm exists and mirrors the direct path

```
$ git show --stat bc74a51
 .../server/p31162_relayed_stream_frame_test.go     | 235 +++++++++++++++++++++
 internal/server/relay_ws.go                        |  21 ++
 2 files changed, 256 insertions(+)
```

Direct arm, `internal/server/server_ws.go:912-914`:

```
			case protocol.TypeStreamData:
				// Agent sent a screen stream frame. Store as latest frame for polling.
				s.sessions.SetMemory(agentID, "last_stream_frame", string(env.Result))
```

Relayed arm, `internal/server/relay_ws.go:2335-2354` (inside `processAgentMessage`,
immediately before `default:` at 2356):

```
$ grep -n 'case protocol.TypeStreamData\|SetMemory(agentID, "last_stream_frame"' internal/server/relay_ws.go internal/server/server_ws.go
internal/server/relay_ws.go:2335:	case protocol.TypeStreamData:
internal/server/relay_ws.go:2354:		s.sessions.SetMemory(agentID, "last_stream_frame", string(env.Result))
internal/server/server_ws.go:914:			s.sessions.SetMemory(agentID, "last_stream_frame", string(env.Result))
```

Same key, same value expression, same type. No near-miss: the frame is `env.Result` verbatim
on both paths, no re-encoding, no truncation, no envelope wrapper.

Writer/reader census — one key, two writers, one reader:

```
$ grep -rn last_stream_frame --include=*.go internal/
internal/server/server_ws.go:914:			s.sessions.SetMemory(agentID, "last_stream_frame", string(env.Result))
internal/server/relay_ws.go:2354:		s.sessions.SetMemory(agentID, "last_stream_frame", string(env.Result))
internal/server/api_v1_transfer.go:389:	frameJSON := s.sessions.GetMemory(agentID, "last_stream_frame")
```

## R2 — the memory bloat is gone, and only for `stream_data`

A `case` arm returns to the read loop, so `stream_data` never reaches the `default:` write at
`relay_ws.go:2378-2379`:

```
$ sed -n '2356,2365p' internal/server/relay_ws.go
	default:
		// Check if this is a response to a pending request
		s.pendingMu.Lock()
		if ch, ok := s.pendingReqs[env.ID]; ok {
			delete(s.pendingReqs, env.ID)
			s.pendingMu.Unlock()
			ch <- env
			return
		}
		s.pendingMu.Unlock()
...
$ sed -n '2377,2379p' internal/server/relay_ws.go
		// Store in session context
		s.sessions.AddMemory(agentID, "last_msg_type", env.Type)
		s.sessions.AddMemory(agentID, fmt.Sprintf("msg_%d", time.Now().UnixMilli()), string(mustMarshalRaw(env)))
```

That the exclusion does **not** swallow other relayed messages was proven by a reviewer probe
(not committed) that drives a raw agent through the **production relay code**
(`relay.New`/`Run`), sends one `stream_data` frame and then one `health_result`:

```
--- PASS: TestP31162R_ExclusionIsStreamDataOnlyViaRealRelay (0.11s)
    zz_p31162r_excl_probe_test.go:49: real relay: stream_data added 0 msg_ rows;
      non-stream rows=[msg_1797275837552] last_msg_type="health_result"
```

A non-stream relayed envelope still reaches `last_msg_type` / `msg_<millis>`; the frame adds
zero rows.

## R3 — the relay is untouched

`git show --stat bc74a51` (above) lists only `internal/server/relay_ws.go` and the new test
file. Nothing under `internal/relay/`. The relay already forwards downstream messages
unfiltered, so a relay-side filter would have been the wrong fix and was not attempted.

```
$ git diff --name-status bc74a51^ bc74a51
A	internal/server/p31162_relayed_stream_frame_test.go
M	internal/server/relay_ws.go
```

## R4 — the suite is green and the mutations red exactly the claimed cells

```
$ go test ./internal/server/ -run 'Stream|Relay' -count=1 -v
--- PASS: TestP3170_RequireAdmitsNegotiatedRelayedPeer (0.42s)
PASS
ok  	github.com/falke-ai-circuit/probe/internal/server	18.597s
$ grep -c '^--- PASS' p31162r_suite.log   -> 75
$ grep -c '    --- PASS' p31162r_suite.log -> 2      (77 total, 0 FAIL, 0 SKIP)
$ go vet ./...                            -> exit 0, no output
```

M1 — delete the new arm (`rc=1`):

```
--- FAIL: TestP31162_RelayedStreamFrameStoredAndServed (3.06s)
    p31162_relayed_stream_frame_test.go:166: timed out waiting for last_stream_frame for relay/p31162-fwd/p31162-win
--- FAIL: TestP31162_RelayedStreamFrameNotAMessage (3.05s)
    p31162_relayed_stream_frame_test.go:192: timed out waiting for last_stream_frame for relay/p31162-fwd/p31162-win
--- PASS: TestP31162_DirectStreamFrameUnchanged (0.04s)
```

M2 — `fallthrough` under the new arm, i.e. the exclusion removed (`rc=1`):

```
--- PASS: TestP31162_RelayedStreamFrameStoredAndServed (0.07s)
--- FAIL: TestP31162_RelayedStreamFrameNotAMessage (0.06s)
    p31162_relayed_stream_frame_test.go:197: a relayed stream_data was stored as a MESSAGE: [msg_1797275520531]
--- PASS: TestP31162_DirectStreamFrameUnchanged (0.04s)
```

Restored after each mutation: `git checkout -- internal/server/relay_ws.go`,
`sha256 = 23d78cd7cb4e09f0…`, `git status --porcelain` empty, HEAD `bc74a51`.

The coder artefact's mutation claim ("C1 arm removed -> FAIL; C2 fallthrough -> FAIL (C1
still PASS); restored -> PASS") reproduces exactly. Note that M1 also reds C2 — the coder
says so; C2 is not independent of the arm's existence, only of its *exclusion* behaviour,
which is what M2 isolates.

## R5 — what `/stream-frame` serves is what the UI reads

Both producers store identical bytes (`string(env.Result)`, quoted in R1); one reader
consumes them:

```
$ sed -n '389,400p' internal/server/api_v1_transfer.go
	frameJSON := s.sessions.GetMemory(agentID, "last_stream_frame")
	if frameJSON == "" {
		writeError(w, http.StatusNotFound, "NO_FRAME", "no stream frame available")
		return
	}
	// Parse the stored frame JSON and re-wrap in API envelope
	var frameObj interface{}
	if err := json.Unmarshal([]byte(frameJSON), &frameObj); err != nil {
		writeError(w, http.StatusInternalServerError, "PARSE_ERROR", "failed to parse frame")
		return
	}
	writeJSON(w, http.StatusOK, frameObj)
```

`writeJSON` emits `{"ok":true,"data":<frame object>}`. Because the relayed arm stores the
frame's own JSON rather than an envelope around it, the response for a relayed id carries the
same object the direct path produces — `stream_id`, `frame` (base64 JPEG), `width`, `height`,
`seq_num`, `timestamp`. A client cannot tell the two apart: same route, same key, same bytes
in, same bytes out.

Proof through the production relay code (reviewer probe, not committed): one real server, one
real `relay.New`/`Run`, one raw agent websocket behind it.

```
--- PASS: TestP31162R_RealRelayEndToEnd (0.49s)
    zz_p31162r_e2e_probe_test.go:57: REAL-RELAY E2E: composed=relay/p31162r-relay/p31162r-e2e
      GET stream-frame -> 200 frame=QUJDREVG bytes=106, msg_ rows=0
```

The same probe with the arm deleted reds (`timed out waiting for last_stream_frame set via the
real relay`, `rc=1`), so the probe is not decoration.

## R6 — sibling envelopes: what the two switches handle

Agent→server arms, direct (`server_ws.go`) vs relayed (`relay_ws.go`, post-fix):

| Envelope | Direct | Relayed | Effect of the gap on a relayed id |
|---|---|---|---|
| `ping` / `pong` | 821 / 841 | 2294 / 2330 | none |
| `stream_data` | 912 | 2335 (new) | **fixed here** |
| `tunnel_data` | default special-case | default special-case | none (parity kept, P22-07) |
| `health_result` | 847 `registry.UpdateHealth` + `UpdateCapabilities` | absent | resource usage/capabilities never refresh; the reply is stored as a `msg_` row instead |
| `error` | 863 `registry.RecordError` | absent | errors not recorded on the agent record (pending-reply delivery still works) |
| `auth_refresh_result` / `token_rotate_result` | 880 `token_rotated_at` + `SetTokenExpiry` | absent | rotation ack lost; expiry not rescheduled |
| `auth_request` / `token_refresh` | 894 `InitiateTokenRotation` | absent | **relayed agent's proactive refresh request is dropped — no new token is sent** |
| `agent_update_result` | 907 `handleAgentUpdateResult` | absent | old PID never recorded, so the post-update kill path cannot fire |

`stream_begin` / `stream_end` are server→agent requests; the agent's `*_result` replies are
delivered by the `pendingReqs` path on both switches, so they are not a gap.

None of the five missing arms carries a servable frame — there is no second key and no second
reader — so the P31-162 defect does not ship again under a different type name. They are
pre-existing (present at `bc74a51^`), outside this unit's fix, and are named here rather than
folded into the verdict. The `auth_request` row is the one with real operational weight: a
relayed agent cannot rotate its token proactively.

## R7 — honesty check of the coder artefact

Re-derived, all true: the mechanism (only the direct arm wrote the key; the relayed switch had
`ping`/`pong`/`default`; `default` wrote `last_msg_type` and `msg_<millis>`), the fix site, the
relay being untouched, the three cells, both mutations, 77/77, `go vet` clean, and "no
`stream_data` test existed at this base" (no `stream_data`/`TypeStreamData` hit in any
`*_test.go` at `bc74a51^`; `p1301_strict_test.go:135` covers the query-parameter refusal, not
frame production).

Not honest enough on one point: `open: none`. Nothing in the chain has yet served a relayed
frame from a build containing `bc74a51` — the OVH server still runs the pre-fix image
(`operator-op01-probe-1-v12012`, `c678d5209219`, revision `1b02db8`), so the fix is not
deployed. The artefact's own scope says the mechanism is "accepted as measured by P31-156 /
P31-156R", which is honest, but the header line should have named the host gap instead of
`none`. This review closes part of it — the frame now demonstrably reaches
`/stream-frame` through the production relay code — but not the deployed-chain half, which
belongs to the rollout unit.

That is a header correction, not a code defect, and it misdirects no work, so it does not
change the verdict.

## Conditions on the PASS

1. Correct `P31-162_RELAY_FRAMES.md`'s `open:` line to name the host-level gap: OVH runs
   `c678d520` (pre-fix, revision `1b02db8`); the served frame is proven in-process through
   `relay.New`/`Run`, not on the live chain.
2. The five relayed-switch asymmetries in R6 stay open as their own units; `auth_request` /
   `token_refresh` is the one to schedule first.

## Notes (non-blocking)

- Suite wall time differs from the coder's (18.597s vs 19.414s); counts are identical.
- The artefact's "HEAD == origin/main == bc74a51" described its own worktree at write time.
  The shared clone is left at `1b02db8` by this review on purpose (detached worktree rule);
  `origin/main` is `bc74a51`.
