VERDICT PASS /opt/data/tmp/probe123/P28-06_REVIEW.md 9e44e2432cb446c02ebedab88e06d6a05b7923ea server 3/3 + agent 1/1 + base-rig 1/1

# P28-06 — independent review of P28-01/02/03 flood fix and P28-04 deploy

Unit: P28-06 (independent verification)
reviewed_by: reviewer
verdict: PASS
verdict_sha_of_head: 9e44e2432cb446c02ebedab88e06d6a05b7923ea
Repo under review: /opt/data/projects/PROBE_UPGRADE/v119wt (r119-build @ 8c853ce) and shipped
worktree /opt/data/tmp/probe123/wt_v1202 (detached @ 9e44e24 = tag v1.20.2)
Toolchain: GOROOT=/tmp/r0c/goroot, GOTOOLCHAIN=local, GOFLAGS=-mod=vendor (never /opt/data/go)

This unit did not author any reviewed artefact. P28-04 was authored by the orchestrator and P28-03
was closed by `reviewed_by: parent-of-record`, which doctrine forbids; both are re-measured here.

## Item 1 — the shipped tree contains the fix. PASS

Method: read the shipped tree at the tag, not the build branch.

```
$ git -C wt_v1202 log -1 --format='%H %d %s'
9e44e2432cb446c02ebedab88e06d6a05b7923ea  (HEAD, tag: v1.20.2, ...) P28-02 cut: bump Semver 1.20.1 -> 1.20.2

$ grep -n 'Semver =' internal/version/version.go
21:var Semver = "1.20.2"

$ ls -l internal/server/refusal_log.go
-rw-r--r-- 1 hermes hermes 6434 ... internal/server/refusal_log.go

$ grep -rn '\.refused(' internal/server/*.go | grep -v _test
internal/server/server_ws.go:207:  plaintextHelloRefusals.refused(helloRefusalClass, r.RemoteAddr)
internal/server/server_ws.go:400:  plaintextFrameRefusals.refused(frameRefusalClass, conn.RemoteAddr().String(), agentID)
```

Both e2e refusal sites — pre-registration hello (:207) and post-registration plaintext frame (:400) —
route their log through a throttle instance. No other plaintext-refusal log line exists in the package
(`grep -rn 'refusing plaintext\|plaintext agent hello\|plaintext frame' internal/ --include=*.go`
returns only refusal_log.go formats + comments), so there is no unthrottled twin of the incident site.
Diff scope is what was claimed: `git diff --stat v1.20.1..v1.20.2` = refusal_log.go (+166),
p2801_refusal_log_test.go (+289), server_ws.go (10 lines), version.go (2 lines). No posture change.

## Item 2 — the server-side bound actually binds. PASS

```
$ go test ./internal/server/ -run 'P2801' -v -count=1
=== RUN   TestP2801_HelloFloodLogBounded
    p2801_refusal_log_test.go:138: attempts=10000 elapsed=4.435968787s refused=10000
    p2801_refusal_log_test.go:139: log: first-occurrence lines=1 summary lines=0 throttled-total=1 (pre-fix would be 10000)
--- PASS: TestP2801_HelloFloodLogBounded (4.69s)
=== RUN   TestP2801_FrameFloodLogBounded
    p2801_refusal_log_test.go:206: attempts=10000 elapsed=524.310711ms refused=10000 first-lines=1 throttled-total=1
--- PASS: TestP2801_FrameFloodLogBounded (0.82s)
=== RUN   TestP2801_ThrottleSemantics
--- PASS: TestP2801_ThrottleSemantics (0.00s)
PASS
ok  github.com/falke-ai-circuit/probe/internal/server  5.514s
```

3 RUN / 3 PASS / 0 FAIL. The assertion couples refusals to log lines (`refused=10000` and
`throttled-total=1` in the same run), so it measures the real WS path, not a bare logger.

Bound, in one line: **<= 9 log lines per 30 s per refusal class (8 first-occurrence + 1 summary =
0.3 lines/s, constant in attempts), defined by `refusalLogWindow = 30 * time.Second` and
`refusalLogMaxLinesPerWindow = 8` in internal/server/refusal_log.go:41,45.**

## Item 3 — P28-03's client claim is real, measured twice. PASS

Fixed side, re-run by me on r119-build at 8c853ce:

```
$ go test ./internal/agent/ -run 'TestP2803_TerminalRefusalDoesNotRedialAtZeroDelay' -v -count=1
[policy] terminal refusal: E2E_KEY_REQUIRED — server requires end-to-end encryption; ...
retrying in 30s (terminal policy refusal — redialing cannot change the answer; fix this client's posture)
    p2803_backoff_test.go:86: dials in 1.5s: 1 (0.7 dials/s)
--- PASS: TestP2803_TerminalRefusalDoesNotRedialAtZeroDelay (1.50s)
```

Baseline side: the brief said to say so rather than copy their number if it could not be reproduced.
It could be reproduced. The base rig file the coder used is gone from the tree, so I built my own at
base commit d6ed638 (worktree /opt/data/tmp/probe123/p2806_base) with the same rig shape — upgrade
succeeds, read hello, write one flat refusal frame, close; 1.5 s window; `New(Config{...})` with
BackoffMin/Max 10/20 ms — and no symbol P28-03 adds, so it compiles at base:

```
$ go test ./internal/agent/ -run 'TestP2806Base_DialRate' -v -count=1
    p2806_base_measure_test.go:64: BASE dials in 1.5s: 2820 (1880.0 dials/s)
--- PASS: TestP2806Base_DialRate (1.50s)
```

My measurement: **1880.0 dials/s at base -> 0.7 dials/s at 8c853ce**, both numbers produced by me in
this turn. The unit claims 1954.0 -> 0.7; I reproduce the direction and the order of magnitude
(1880 vs 1954 = 3.8% below, run-to-run variance). The stated claim is real, not asserted.

## Item 4 — P28-03 is NOT in the shipped tag. PASS (and it is why v1.20.3 is needed)

```
$ git show v1.20.2:internal/agent/agent.go   | grep -c E2E_KEY_REQUIRED
0
$ git show r119-build:internal/agent/agent.go | grep -c E2E_KEY_REQUIRED
1
```

Plainly: v1.20.2 bounds the server's log volume and rotates container logs, but the client that
produced ~1,880 dials/s is not in it. Until v1.20.3 is cut from the released line, stopping the
offending client container remains the only production lever.

## Item 5 — P28-04's deploy claims on the live hosts (checkable subset). PASS

Verified live, no redeploy, no restart. Route: ssh hostinger_key -> 139.99.209.235 -> pct exec 100
(OVH/CT100); -> sshpass radxa@100.71.4.28 (Radxa).

```
OVH  image inspect ghcr.io/falke-ai-circuit/probe:v1.20.2 .Config.Labels[revision]
     9e44e2432cb446c02ebedab88e06d6a05b7923ea
OVH  running container image label (id sha256:968149e6...)
     9e44e2432cb446c02ebedab88e06d6a05b7923ea
OVH  docker ps: operator-op01-probe-1-v1202 ghcr.io/falke-ai-circuit/probe:v1.20.2 Up 38 minutes
OVH  /api/v1/health: "server_version":"v1.20.2","status":"ok","uptime_seconds":2277
OVH  LogConfig: {"Type":"json-file","Config":{"max-file":"3","max-size":"50m"}}

Radxa image of probe-radxa: ghcr.io/falke-ai-circuit/probe:v1.20.2 (id sha256:c3c1581d...)
Radxa revision label: 9e44e2432cb446c02ebedab88e06d6a05b7923ea
Radxa /api/v1/health: "server_version":"v1.20.2","status":"ok","active_agents":1,"uptime_seconds":2067
Radxa LogConfig: {"Type":"json-file","Config":{"max-file":"3","max-size":"50m"}}
Radxa state: running
```

All four checkable claims hold on both hosts, and on OVH the label was read from the running
container's image id, not only from the tag. Claims in P28-04 outside this subset (CI run id, the
carriage failure, DNAT behaviour, the sealed-blob repair, log-line counts) were not re-measured here
and carry no verdict from me; the carriage failure it reports is consistent with
internal/relay having no crypto wiring and is not a regression of this cut (diff touches nothing in
the relay path).

## Shape

SHAPE reuse internal/server/refusal_log.go:newRefusalLogThrottle — one throttle type, two instances
(plaintextHelloRefusals, plaintextFrameRefusals), both call sites go through it; no parallel
implementation of the same bound was added, and the pre-existing per-agent rate limiter
(`rate/concurrency limit refused`, server_ws.go:435) is a different mechanism and was not duplicated.

## Hostile attacks (nemesis gate — 3+ named, none unaddressed)

1. **Port churn defeats the dedupe key.** Refuted: `refusalHost()` splits off the port and the key is
   class+host; a reconnect loop with a fresh ephemeral port per attempt cannot mint new keys. Pinned by
   TestP2801_ThrottleSemantics.
2. **The throttle silently drops the refusal itself.** Refuted by reading the call sites: the throttle
   only decides whether to log. `writeForwardRefusal(...)` (server_ws.go:208,256) and the refusal-frame
   `conn.WriteMessage` (:402) are outside every throttle branch, so posture is unchanged. Measured
   indirectly: 10,000 attempts -> 10,000 refusals, 1 log line.
3. **Many peers = unbounded map or unbounded lines.** Refuted: `seen` is capped at maxLines entries and
   dropped wholesale at rollover; `lines >= maxLines` stops announcements even for fresh keys.
4. **The 0.7 dials/s result is a rig artifact** (server closes so fast the client never could redial).
   Refuted: the same rig shape at base yields 1,880 dials/s, so the rig does meter the loop; the fixed
   test also fails loudly if `got == 0`.
5. **The container runs an older image under a v1.20.2 name.** Refuted on OVH by inspecting the running
   container's image id label, and on Radxa by the same path plus health `server_version` v1.20.2.

Recipient POV: the operator whose host wrote 7.8 GB of logs in 20 minutes. Volume is now bounded at
0.3 lines/s per class with rotation `50m x3` active on both hosts; the remaining way to refill a disk
is the client, which is not in this build — that is the open item, not a defect of this cut.

Drift check: request (independent verification from disk, no redeploy) fulfilled; implementation
(diff = throttle + version bump only, no posture change) holds; verification (my own test runs and my
own base measurement, my own host reads) holds.

## Findings — open, non-blocking for this unit's stated acceptance

- **F1 (M2).** server_ws.go:240 (`revoked agent ... rejecting`) and :255 (`agent ... refused at
  arrival`) remain unthrottled per-attempt log lines. Same defect class as the incident, different
  triggers (a revoked or policy-refused agent in a reconnect loop can still write ~1,600 lines/s).
  Not one of the two e2e sites the unit scoped, so it does not fail the acceptance — but it should get
  a third throttle instance before the next incident, not after.
- **F2 (M2).** P28-03's close records `reviewed_by: parent-of-record` and P28-04's records
  `reviewed_by: unassigned`. Neither is a genuine agent. This review supplies the independent record
  for the checkable subset; the closed artefacts were not edited and no verdict was backfilled.
- **F3 (M3).** P28-04 states "P28-03 closed PASS via close_gate.py"; the close exists but its reviewer
  field is the forbidden one, so the statement is true of the file and false of the doctrine.

## Verdict

PASS — every acceptance item verified from disk and from the live hosts with commands and observed
output recorded above; items 2 and 3 both pass, so no FIX-FIRST applies. v1.20.3 is required to carry
P28-03, and the residual unthrottled refusal logs at server_ws.go:240/255 are the next unit's work.

## Open item

P28-03's client backoff is not in v1.20.2 (grep 0 vs 1) — v1.20.3 from the released line is required;
residual unthrottled refusal lines at server_ws.go:240/255 (F1) remain for a follow-up unit.
