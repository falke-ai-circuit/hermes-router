```
unit: P32-01R
owner: reviewer
sha: a8b88a7990ae167a02abb3b03def68d2a015b784 (main)
suite: V1 pc-embed timeout 14 run exit 124; V3 probe-client clientC/clientD exit 1 each; drop harness client_exit 0, probe-client 7799 drop/restart exit 124; probe supervisor --config clientD2.json exit 124 (8s timeout); greps exit 0
reviewed_by: reviewer
verdict: FIX-FIRST
verdict_sha_of_head: a8b88a7990ae167a02abb3b03def68d2a015b784
open: F1 A1-A24 omits the unified-config consumer path (cmd/probe/config.go:280,295,343; cmd/probe/main.go:141,148,284,291,383,408-415) — P32-02 must not start from the list as stated
```

# P32-01R — reviewer gate: P32-01 multi-server client fallback, measured findings + landing sites

VERDICT FIX-FIRST /opt/data/tmp/probe123/P32/P32-01_FINDINGS.md a8b88a7990ae167a02abb3b03def68d2a015b784 V1 124, V3 1/1, drop 0/124, supervisor 124.

Reviewed artefact: `.workflow/analyst/P32-01_FINDINGS.md` at `a8b88a7` = `/opt/data/tmp/probe123/P32/P32-01_FINDINGS.md`,
213 lines, sha256 `a1cd578b0b809e2c015b1f54bd040e9d143083199ff131df3f501b8d29cc2538` (re-hashed, identical).
Repo `/opt/data/workspace-operative/probe`, branch `main`, HEAD `a8b88a7990ae167a02abb3b03def68d2a015b784`, tree clean
before and after (`git status --porcelain` empty). No code change in this unit; no mutation made to the product repo.

RECIPIENT EXPERIENCE: I rebuilt `probe-client`, `probe-server`, `pc-embed` (ldflags `-X main.configB64=…`) and
`probe` (cmd/probe) from `a8b88a7` in my own scratch (`/opt/data/profiles/reviewer/cache/scratch/p32r`,
`go1.26.5`, `GOROOT=/opt/data/sdk/go1.26.5`, `GOFLAGS=-mod=vendor`), then ran: the embedded-config binary with a
sibling `servers[]` (V1), the wrong-schema configs (V3), a live kill -9 / restart drop against `probe-client`
(V4), and `probe supervisor --config` with the structured `client:{server}` form (V5). Raw logs:
`/opt/data/profiles/reviewer/cache/scratch/p32r/{pc-embed.log,v3_clientC.json.log,v3_clientD.json.log,drop_client.log,probe_sup.log,srv_b.log}`.

SHAPE none — the reviewed document adds no code; no new file, function, branch or helper is introduced in the product repo.

## V1 — Falsifier A (`servers[]` never dialled) — HOLDS (E1)

Harness `/opt/data/profiles/reviewer/cache/scratch/p32r/run_v1_v3.sh`: `pc-embed.json` kept the embedded target
`ws://127.0.0.1:7798`, sibling `servers.json` had `ws://127.0.0.1:7799`; `probe-server` listened on 7799.

```
$ timeout 14 ./pc-embed            → EXIT=124
grep -c 7799 pc-embed.log          → 0
grep -c 7798 pc-embed.log          → 7
```

Quoted log lines (pc-embed.log):

```
16:25:24 config: …/pc-embed.json (<executable basename>.json beside the executable)
16:25:24 Connecting to ws://127.0.0.1:7798/ws as 'p32r-embed' (mode: silent)
16:25:35.278496 agent.go:570: Connection failed (attempt 1): dial: dial tcp 127.0.0.1:7798: connect: connection refused, retrying in 1.165161673s
16:25:49.113930 main.go:489: PROBE Client shutting down...
```

The only dial target is 7798; 7799 never appears. The claim stands: a client-side `servers[]` key is ignorable
and silently dials nothing of it. Exit 124 is the timeout, not a client failure.

## V2 — Falsifier B (no client-side `servers` field) — HOLDS (E1)

```
$ grep -rn '"servers"' --include=*.go cmd internal | grep -v _test
internal/server/servers.go:246:	Servers []serverEntry `json:"servers"`
internal/server/openapi.go:541:		"servers": []interface{}{
```

No client struct carries the field at head. The pin grep matches B12 exactly:

```
$ grep -rn agent_sec_server_pin --include=*.go cmd internal
cmd/probe-client/main.go:125  (flag help)
cmd/probe-client/main.go:167  (ConfigFile field)
cmd/probe/connect.go:55       (ConfigFile field)
internal/agent/agent_sec.go:281 (error text)
```

Four non-test hits, same four as B12. `grep -nE "AgentSec|agent_sec" cmd/probe/config.go` → 0; same in
`internal/server/builder.go` → 0. The pin list B1-B12 is complete for the sites the analyst enumerated (see V5
for the schema-copy count correction); one landing-site fact worth recording: `ClientConfig` (config.go:54)
has no agent_sec field at all, so the supervisor connect path cannot carry a pin today.

## V3 — Falsifier C + config behaviour — HOLDS (E1)

`clientC.json` = `{"servers":[{"url":"ws://127.0.0.1:7799",…}],"token":"testtok",…}` ;
`clientD.json` = `{"name":"p32r-d","client":{"server":"ws://127.0.0.1:7799",…}}`.

```
$ ./probe-client --config clientC.json   → EXIT=1
$ ./probe-client --config clientD.json   → EXIT=1
```

Both print the full usage block and end with:

```
Error: config file must contain a 'server' or 'listen' field.
```

`grep -i unknown` on both logs → 0 lines each. The claim holds: no warning names an unknown key — the
`servers[]` key is not even diagnosed, it is simply not a field, and the config dies on the missing `server`.

## V4 — Reconnect measured on a live drop — HOLDS (E1)

Analyst logs on disk support the claim (clientA.log: server PID killed, 1006, attempts 1-3 backoff,
re-CONNECT on the same token, srv2 "agent connected: p32-agent"). I reproduced it independently on my own
build with `clientA2.json` (`server ws://127.0.0.1:7799, token testtok, maxRetries 0, backoffMin 1s,
backoffMax 4s, e2e_enabled false`), server started, `kill -9 <server pid>` at 16:26:06.904, server restarted
16:26:11, `client_exit=0` at 16:26:23.936:

```
drop_client.log:7  16:26:03.957021 agent.go:578: Connected.
drop_client.log:8  16:26:06.932703 agent.go:834: read error: websocket: close 1006 (abnormal closure): unexpected EOF
drop_client.log:9  16:26:06.932842 agent.go:656: Disconnected, reconnecting...
drop_client.log:10 16:26:06.932973 agent.go:570: … attempt 1 … retrying in 1.083365945s
drop_client.log:11 16:26:08.017210 … attempt 2 … retrying in 2.421453823s
drop_client.log:12 16:26:10.440296 … attempt 3 … retrying in 5.616510576s
drop_client.log:13 16:26:16.062141 agent.go:578: Connected.
drop_client.log:14 16:26:23.936155 main.go:489: PROBE Client shutting down...
srv_b.log: agent connected: p32r-drop
```

Attempt 1 is logged 0.0002s after the 1006 (no delay between disconnect and first redial), then exponential
with cap. The measurement is real and it is a single-target reconnect: on re-CONNECT the client goes back to
the same 7799, no fallback is attempted — which is the finding itself. V4 holds.

## V5 — Consumer list completeness — GAP F1 (E1)

I searched the repo independently for every reader of the client server target:

```
grep -rn 'json:"server"' --include=*.go cmd internal | grep -v _test     → 6 sites
grep -n "uc.Client.Server|c.Server|/ws\"|URL:" on the client path        → see table
```

The A1-A24 list covers the two flat CLI schemas (connect.go, probe-client), the agent's runtime `Config.URL`,
the embedded-config builder and the relay candidate walk. It does NOT contain any reader in the unified-config
(`probe` binary / supervisor) path — the only path where `client:{server}` is actually consumed. Measured:
`probe supervisor --config clientD2.json` with `{"client":{"server":"ws://127.0.0.1:7799","token":"testtok",
"name":"p32r-struct"}}` started a connect mode that dialled 7799:

```
$ timeout 8 ./probe-bin supervisor --config clientD2.json   → EXIT=124
probe_sup.log: [modes] starting connect
probe_sup.log:   ✓ connect mode started → ws://127.0.0.1:7799/ws as 'p32r-struct'
probe_sup.log: 16:27:33 Connecting to ws://127.0.0.1:7799/ws (mode: outbound)
```

(`./probe-bin --config clientD2.json` without the `supervisor` word dispatches to `runConnect` and exits 1 with
the same `'server' or 'listen'` error — consistent with C3.)

Missing consumer sites (file:line, all read the client server target):

| site | role |
|------|------|
| cmd/probe/main.go:141,148 | supervisor auto-start wrapper struct copy of `uc.Client.Server` into the connect factory payload |
| cmd/probe/main.go:284,291 | second supervisor wrapper copy (`runSupervisorWithAutoStart`) |
| cmd/probe/main.go:383 | `Server string json:"server"` — the supervisor connect factory's own schema (4th copy) |
| cmd/probe/main.go:408-411 | `/ws` normalisation in the factory (4th normalisation site) |
| cmd/probe/main.go:415 | `URL: url` — the factory's `agent.Config` target assignment |
| cmd/probe/config.go:343 | `UnifiedConfig.ToAgentConfig` → `URL: c.Server` |
| cmd/probe/config.go:295 | `AutoDetect` presence gate `uc.Client != nil && uc.Client.Server != ""` |
| cmd/probe/config.go:280 | `uc.Relay.Upstream = RelayUpstreams{uc.Client.Server}` — the client target also seeds the relay upstream |

Consequential count corrections: `/ws` normalisation of the client target is 4 sites (connect.go:234-236,
probe-client/main.go:449-451, config.go:242-243, main.go:409-411), not 3; `json:"server"` non-test struct tags
are 6 (the three schemas plus three supervisor wrapper copies), not 3; A21's "NOT consumed by
`probe connect`/`probe-client`" is true of those two entrypoints but the structured schema IS consumed — by
`probe supervisor`, which the list never names.

Why this is blocking for the gate clause and for P32-02: the gate says every consumer of the client server
target named with file:line. Under a design that adds `servers[]` to the three schemas the list names, the
supervisor wrappers (main.go:141-153, 284-296) would drop the field before the factory, and the factory
(main.go:383-423) would drop it again — the same silent-drop pitfall the findings exist to prevent, on a path
the doc asserts is not a consumer.

Everything else in V5 checks out: A23's `grep -rn "URL:" internal/agent/*_test.go | wc -l` → 16 (matches);
A12/A13/A14 lines verified at 148/541/543; A18/A19/A20 verified (builder.go:382, :475; build_matrix.go:317);
B1-B12 all present and no unnamed non-test pin site found.

## V6 — NOT CHECKED adjudication — LEGITIMATE SCOPE DISCLOSURE, NOT A BREACH

The gate clause reads "the list has no 'not investigated' entry". The consumer lists A1-A24 and B1-B12 carry no
such entry (`grep -in "not investigated" P32-01_FINDINGS.md` → 0 lines); every row names a file:line and a role.
The `## NOT CHECKED` section (4 items: frame-level refusal only via repo test; `probe connect` read not run;
Windows service path; wss/mTLS multi-server) is an explicit out-of-scope disclosure, not an entry inside the
consumer list, and the unit's core clauses (consumers named; reconnect measured on a live drop) are satisfied
by the body. So V6 is NOT a gate breach.

Caveat that merges with F1: item 2 (`probe connect` not run live) is the schema the unit is named for, and the
live runs used `probe-client` — a second copy. That is disclosed, and the shared `agent.Config` build is
verified (connect.go:189-236 vs probe-client main.go:413-451 vs main.go:408-423 are three separate
constructions, not one — so "both share the same agent.Config build" in the disclosure is loose: they build
structs at three sites). The reviewer's own V5 run covers the supervisor path; the fix list asks for the
supervisor rows, which is what closes the remaining blind spot.

## Hostile attacks (nemesis gate)

1. **Wrong-schema config dies before any target parse** — so `servers[]` is not "ignored", it is fatal. Tested
   both `clientC` and `clientD`; the doc's C3/D2 wording is accurate. Not a breach.
2. **"Measured reconnect" could be an artefact of the analyst's binary, not head** — re-derived with my own
   build from a8b88a7 (different binary sha) and got the same 1006 → attempt 1 same ms → backoff → re-CONNECT
   on the same token. Not a breach.
3. **Consumer list could be complete because the structured schema is dead** — refuted by running
   `probe supervisor --config clientD2.json` (connect mode started on 7799). This is the one attack that landed:
   F1.
4. **Pin list could miss a builder/enrolment site** — `grep agent_sec_server_pin` gives 4, `AgentSec` in
   builder.go/config.go gives 0; B12 holds.
5. **Out-of-gate observation, recorded not scored**: the supervisor connect path I exercised entered an
   immediate 1006 reconnect storm — `grep -c "Connected\." probe_sup.log` → 13627 in the 8s window, with no
   backoff between a `Connected.` that is closed immediately (same `[...] close 1006` at 16:27:33 twice in a
   row). Config had no `e2e_enabled` and the factory defaults E2E ON (main.go:420-422) while my server ran
   `--e2e=false`; the cause is not verified. Consequence for P32: the unified path is not just an unlisted
   consumer, it behaves differently from the measured `probe-client` path — the design leg should measure it.

## Drift check

- Request drift: the gate named a specific clause (consumers + pin + live replay + no "not investigated"); the
  findings answer all four; no drift in what was asked.
- Implementation drift: V1/V2/V3/V4 reproduce the analyst's numbers on my own build; none of the measured
  claims fail. The one deviation is the consumer list's completeness (F1), the same obligation the clause names.
- Verification drift: my first V3 run reused the analyst's log files (no exit code); I re-ran both configs to
  observe EXIT=1 and the "unknown" count directly, so no verdict rests on E4.

## Verdict and fix list — FIX-FIRST

The gate fails one clause only: "every consumer of the client server target ... named with file:line". The
supervisor/unified-config path was not listed, and it is a live consumer (measured). Everything else passes.

F1 (blocking, fixable in the findings, no code change): add the unified-config rows to the A-list:
cmd/probe/main.go:141/148, :284/291, :383, :408-411, :415, :421-422 (E2E default in the factory);
cmd/probe/config.go:280, :295, :343. Correct the counts: 4 `/ws` normalisation sites, 6 `json:"server"` tags.
Amend A21/C3/D2 to state the structured schema is refused by `probe connect`/`probe-client` but IS consumed by
`probe supervisor --config` (connect mode started, dials the target). Record that `ClientConfig` has no
agent_sec field, so no pin rides the supervisor path.

Re-run the gate after those rows land; the rest of the document can be carried forward unedited. P32-02 should
not start from the A/B list until F1 is in.
