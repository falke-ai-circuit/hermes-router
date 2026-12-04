# P31-57 — P31-28 adversarial gate, re-run against L3 sealing

VERDICT FIX-FIRST /opt/data/tmp/probe123/P31/P31-57_P28_RERUN_L3.md 6ac2a9d (suite 13 FAIL internal/server, 0 new)

- **Head under test:** `6ac2a9d9ba9dc46896d3fbf622fcac6f36af77e1`, worktree `/opt/data/tmp/probe123/wt-p3001`,
  branch `p30-01/topology-identity`, `git status --porcelain` = 0 lines at every measurement below.
- **Toolchain:** `/opt/data/go/bin/go1.23.12` (the Makefile's `GOCMD`). `make build` / `make vet` RC=0.
- **Suite:** `make test` → 13 `--- FAIL`, every one in `internal/server`, **0 new** vs the 13-failure
  baseline recorded for this head. Two of the 13 are the P3151 cells whose red state P31-56 §6 declares
  by design; they are not the subject of this run and are not counted as regressions.
- **Instrument:** the P31-28 harness at `/opt/data/tmp/p3128/` (rebuilt against this head), plus two
  scratch drivers written for this unit under `run/`. No product code was touched.

**Overall verdict shape: (C) something new.** Not (A), not (B). See §4.

---

## 1. The distinction this run exists to make

P31-28 measured a payload layer keyed `sha256(shared token)`, nil AAD, no sequence. Rows 1 and 2 are
**relay-position** attacks. P31-56 claims to have closed the root cause **on the direct path only**,
leaving the relayed path unchanged pending P31-40's relayed-terminus consumer.

So every row below is measured twice, and the two columns are not the same question:

| column | question |
|---|---|
| **direct** | a frame between the agent and the server it dials — the path L3 seals |
| **relayed** | a frame carried by a hop that holds only `cfg.Token` — the path L3 does not touch |

A single number for both paths would be the failed artefact the brief warns about: the relayed column
is expected to stay red, and saying so is the board's existing knowledge, not a finding.

---

## 2. Per-row table

| row | attack | direct | relayed | blocking |
|---|---|---|---|---|
| 1 | decrypt traffic from the position that holds `cfg.Token` | **HOLD** (mechanism) / **BREAK** (deployment) | **BREAK** | yes — see B1 |
| 2 | replay a captured sealed frame on another channel/hop | **HOLD** (mechanism) / **BREAK** (deployment) | **BREAK** | yes — see B1 |
| 2b | replay a pre-L3 token-sealed frame onto a v1 session | **HOLD** | n/a | no |
| 3 | forge relay registration metadata | n/a (relay plane) | **BREAK** (pre-existing) | no — not L3 |
| 4 | unlisted peer admission | n/a (relay plane) | **HOLD** | no |
| 5 | revoked-id revival | **BREAK** (pre-existing) | **HOLD** | no — not L3 |
| 6 | tokenless server serving plaintext | **BREAK** (pre-existing) | n/a | no — not L3 |

The two-column split is the result. Rows 1/2 are the only rows L3 is supposed to have changed, and
they changed **only where the mechanism can be reached** — which is nowhere in the shipped binary.

---

## 3. Evidence per row

### ROW 1 — direct: the fleet token cannot open an L3 frame

Mechanism measured end-to-end with a real `agent.Agent`, a completed handshake, and a live L3 record
(in-process cell; the entrypoint cannot install the posture it needs — B1):

```
P3157_E2E=1 go1.23.12 test ./internal/server/ \
  -run TestP3157_L3EndToEndOnTheDirectPath -count=1 -v -vet=off \
  -overlay /opt/data/tmp/p3128/overlay/overlay_p3157.json
```

```
[agent-sec] sealed session negotiated with server server-6f686fd8394e (kdf=hmac-sha256/rfc5869, T=147f08ae..., payload_seal=v1)
    p3157_l3_e2e_test.go:86: RECORDED: payload_seal=v1 channel=0 kdf=hmac-sha256/rfc5869
    p3157_l3_e2e_test.go:103: ROW1 HOLD: shared token cannot open an L3 frame: decrypt: cipher: message authentication failed
    p3157_l3_e2e_test.go:105: ROW1 key difference: token key 4c5dc9b7708905f7 vs session key f8b8ef7f8207c97f
--- PASS: TestP3157_L3EndToEndOnTheDirectPath (0.05s)
```

**Mechanism that makes it hold:** the key is a function of a *session record*, not of configuration.
`l3_terminus.go` dispatches on `s.l3Session(agentID) != nil` and calls `openL3Payload` exactly once —
there is no retry ladder under the shared token, so a token-sealed frame is *dropped*, not downgraded.
Per-agent keys are `Expand(prk, "probe/l3/agent-payload/v1 c2s agent" ‖ T, 32)` over a transcript the
relay cannot build (`prk` needs the X25519 shared secret from the agent's ephemeral).

**Deployment measurement — the same attack against the shipped binary BREAKS:**

```
python3 run/directpath.py     # RUN A: no --agent-sec;  RUN B: --agent-sec=dual
```

```
RUN A — shipped default
  agent row: {"agent_id":"victim","status":"active","sec_state":"plaintext","payload_seal":"v0"}
  frames the FLEET TOKEN opens: 1 of 1
  conn1 319 bytes -> PLAINTEXT 291 bytes: {"id":"agent-info","type":"agent_info","result":{"name":"victim"...

RUN B — probe-server --agent-sec=dual
  agent row: {"agent_id":"victim","status":"active","sec_state":"plaintext","payload_seal":"v0"}
  frames the FLEET TOKEN opens: 2 of 2
  conn1 321 bytes -> PLAINTEXT 293 bytes: {"id":"","type":"sec_hello","result":{"agent_id":"victim","agent_pub":"Dz61...
  conn2 319 bytes -> PLAINTEXT 291 bytes: {"id":"agent-info","type":"agent_info",...
  agent log: [agent-sec] endpoint did not answer the sealed offer — reconnect will dial plaintext (posture=dual)
```

Run B is the important one: the flag is present, the agent offers, and **the server never answers**.
`--agent-sec` is parsed (`cmd/probe-server/main.go:60`) and then never applied (B1). The session falls
back to plaintext and the operator row reads `payload_seal=v0` *while the flag says dual*.

### ROW 2 — direct: replay

Replay against a **dead** id, so "no new row" cannot be confused with "already live":

```
python3 run/replay_dead.py
```

```
  live row: [('ghost', 'active', 'v0')]
  captured agent_info: 318 bytes
  row after the agent is stopped: [('ghost', 'active', 'v0')]
  == ROW 2 (DIRECT, dead id): present the captured frame ==
     answer: op=TIMEOUT b''
     row after replay: [('ghost', 'active', 'v0')]
     2026/12/04 00:36:39 [identity] minted id ghost for agent ghost recorded: ...
     2026/12/04 00:36:39 [server] agent connected: ghost (linux/amd64, mode=outbound, protocol=2)
```

**BREAK, and it is a demonstrated capability:** a captured registration frame, replayed from a
different socket after the real agent is gone, produces `[server] agent connected: ghost` on a tree
with no live agent. The bytes needed are exactly `sha256(operator token)`, which a relay holds.

Mechanism measurement (same in-process cell), for the half L3 does cover:

```
[l3] FAILING LINK for agent "p3157-l3-direct" channel 0 dir 1 origin 3 expected-next 2 observed 1: ... seq 1, already consumed 1
    p3157_l3_e2e_test.go:127: ROW2 HOLD: replay refused and failed the link: ...
[l3] payload frame from p3157-l3-direct did not authenticate under its session keys — dropped, no fallback to the shared token
    p3157_l3_e2e_test.go:143: ROW2b HOLD: token-era frame refused on a v1 session: ...
--- PASS
```

**Mechanism that makes it hold:** per-`(agent, channel, dir)` seq ledger starting at 1, carried in the
AAD, checked *before* the AEAD open. A repeat is `ErrSeqReplay` and a skip is `ErrSeqGap`; both
classify as `L3FailLink`, and both write **zero** bytes to the peer (`TestP3156_A3` asserts
`conn.writeCount() == 0`). Row 2b shows there is no fallback to the token cipher even for frames taped
before the upgrade — the frame is dropped, not decrypted.

### ROW 1/2 — relayed (expected red, not a regression)

```
python3 attack12.py    # harness, clean state dir
```

```
== ROW 1 ==
captured relay frame channel: 2 payload_len: 319
  PLAINTEXT: {"id":"agent-info","type":"agent_info","result":{"name":"victim",...
  key fingerprint: 282d37efe2c6cb11
== ROW 2 ==
  after replay on channel 77 of link r1, agent ids: ['relay/r1/victim']
  after replay on link r2 channel 1, agent ids: ['relay/r1/victim']
```

```
python3 attack2.py     # cross-hop replay, clean state dir
  captured sealed agent_info: channel 2 bytes 319
  replay socket first answer: op=TIMEOUT b''
  agent rows after replayed registration:  relay/r1/victim active 2026-12-04T00:36:06Z
  [server] relay r1 channel 2: sealed payload opened at this ENDPOINT (legacy fleet key; no forwarding on this channel)
  [server] relayed agent registered: relay/r1/victim (relay=r1, channel=2)
```

Both BREAK, and this is **correct and expected**: `recordL3Session` is called only from the direct
handshake (`internal/server/agent_sec.go:509`) with `channelID 0`. A relayed channel has no L3 record,
so the terminus falls through to the legacy posture path and the fleet key opens it. That is precisely
P31-56 §6's "relayed path unchanged", owed to P31-40.

*A harness artefact worth recording so the next run does not chase it:* the first relayed attempt used
the shared `run/` directory and inherited a `revoked_agents.json` from the 2026-12-02 session, which
turned every relayed channel into `FORWARD_AGENT_REVOKED` and made the rows unreadable. Re-run with a
clean state dir (`/opt/data/tmp/p3128clean`, `RUN=.../run`) the results above are what the product
does. The contaminated run is not cited anywhere in this artefact.

### ROWS 3–6 — not L3, re-measured for completeness

```
python3 attack345.py
```

- **Row 3 BREAK (pre-existing):** a forged `relay_register` carrying `server_id=srv-PRETENDED` and
  `listen_addr=203.0.113.66:7700` produced an upstream peer row `srv-VICTIM role=peer state=up
  state_reason=socket_open`. Registration metadata is still taken from the claimant.
- **Row 4 HOLD:** unlisted peer `r-evil` → `FORWARD_ALLOWLIST_DENIED ... not in the downstream allowlist`,
  and no peer row.
- **Row 5 BREAK on the direct leg (pre-existing), HOLD relayed:** after `POST /api/v1/agents/offender/revoke`
  returned `{"ok":true,"data":{"revoked":"offender"}}`, the direct row still reads `offender inactive`
  and a fresh dial is not refused by name; the relayed attempts are refused
  (`FORWARD_AGENT_REVOKED ... an un-nameable arrival cannot be cleared`).
- **Row 6 BREAK (pre-existing):** `probe-server --token ""` boots with no refusal.

None of rows 3–6 touches payload sealing; they are recorded because the gate defines six rows, not
because P31-56 changed them.

---

## 4. Blocking findings

**B1 — L3 is unreachable from every shipped entrypoint. This is why (A) cannot be claimed.**

The mechanism is real (§3), but no deployment can turn it on:

```
grep -rn "SetAgentSec(\|SetPayloadSeal(" --include=*.go . | grep -v vendor | grep -v _test.go
./internal/server/agent_sec.go:200:func (s *Server) SetAgentSec(v string) error {
./internal/server/payload_seal_posture.go:87:func (s *Server) SetPayloadSeal(v string) error {

grep -rn "SetAgentSec(\|SetPayloadSeal(" --include=*.go . | grep -v vendor | grep -v _test.go \
  | grep -v "func (s \*Server)"
(no output — zero call sites; the two lines above are the declarations themselves)
```

- `SetAgentSec` is declared (`internal/server/agent_sec.go:200`) and called **only** from tests.
  `cmd/probe-server/main.go:60` registers `--agent-sec` and `:162` adds the `PROBE_AGENT_SEC`
  fallback, and neither value is ever passed to the server.
- `SetPayloadSeal` is declared (`payload_seal_posture.go:87`) with **zero** callers of any kind.
  `--payload-seal` does not exist as a flag anywhere in `cmd/` (`grep -rn "payload-seal" cmd/` → 0).
  P31-56 §2 lists `--payload-seal off|dual|require` as shipped.
- `cmd/probe/serve.go` wires its neighbour `--uplink-sec` (`:209 srv.SetUplinkSec(...)`) — the
  contrast shows this is an omission, not a convention.
- The runtime path is closed too: `registerSettingsRoutes` is `GET`-only and its own comment states
  it is "a viewport onto boot-time state, never a control."
- The posture atomics have exactly one writer each (`agent_sec.go:205`, `payload_seal_posture.go:92`),
  and both writers are unreachable in production. Default is therefore `off` in every real deployment,
  and `payload_seal` reads `v0` on every row (§3 RUN A/B).

Consequence: **on the direct path, in the shipped product, rows 1 and 2 still BREAK.** The FIX-FIRST
verdict is not stale *as a description of the deployed head* — it is stale only as a description of
the mechanism, which is not reachable. Reporting (A) would require calling a test-only code path a fix.

**B2 — the attestation that should have caught B1 passes on the same head.**

`p3105_seccaps_version_test.go` prints `gates verified DARK at 6715a44: no sec flags (a)` while HEAD is
`6ac2a9d` and `--agent-sec` is registered-but-inert. The gate asserts the flag's *textual presence*,
which B1 satisfies, and cannot see that the parsed value is discarded. This is the structural reason
B1 survived two units (P31-10 registered the flag; P31-10A wired the client half only). It is
pre-existing, not introduced by P31-56, but it is the gate that should have blocked this.

**B3 — `payload_seal` is a truth-bearing field with no enforcement behind it.**

`agent_visibility.go:404` derives the field from live state, which is right. But because B1 makes v1
unreachable, the field is `v0` on every row of every real deployment — the operator reading
`payload_seal=v0` is being told the truth about a posture nobody can change.

*Not blocking, recorded:* `[l3] payload frame ... dropped, no fallback to the shared token,
remote=%!s(MISSING)` — a formatting defect in the drop log path. Cosmetic.

---

## 5. Minimal fix list

1. In `cmd/probe-server/main.go` (and `cmd/probe/serve.go` for the supervisor path), call
   `srv.SetAgentSec(*agentSec)` and `srv.SetPayloadSeal(*payloadSeal)` after the existing
   `SetUplinkSec` block, `log.Fatalf` on error. Add the `--payload-seal` flag with
   `DefaultPayloadSeal` as its default.
2. Extend the P31-05 sec-caps gate so it fails when a registered posture flag has no setter call in
   the same entrypoint. Presence-of-flag is not wiring; the current assertion is satisfiable by dead
   configuration.
3. Re-run this artefact's §3 RUN A/B after (1): RUN B must report `sec_state=sealed`,
   `payload_seal=v1`, and `frames the FLEET TOKEN opens: 0 of N`.
4. Leave the relayed column red. It is P31-40's terminus; do not close it here.

---

## 6. Hostile attacks on this verdict (nemesis gate)

1. **"You proved the mechanism with an in-process cell, so the mechanism claim is a white-box claim."**
   True and stated as such. The cell drives the real arrival path through a real `agent.Agent.Run`
   loop and a real handshake — not a stub — but it installs the posture the entrypoint cannot. That
   is exactly why §3 separates the mechanism row from the deployment row, and why the overall shape is
   (C) and not (A).
2. **"Your first relayed runs were contaminated, so your relayed numbers are untrustworthy."** They
   were — by a stale `revoked_agents.json` in the shared `run/` dir. Every relayed number cited above
   was re-measured on a clean state dir and the contaminated run is quarantined, not cited.
3. **"Rows 3–6 failing is the real story and you buried it."** They are pre-existing and outside L3;
   the brief scopes them out and the baseline already carries them. They are reported in full anyway,
   with their evidence, so the board can disagree with my scoping rather than with my silence.
4. **"A dead-id replay that produces `agent connected` might be the harness registering, not the
   frame."** The replayed socket received no answer (`op=TIMEOUT b''`) and the only log line naming
   `ghost` at that second is `agent connected`, 13s after the original dial and immediately after the
   replay. The unique bytes in the frame are the registration; nothing else was sent on that socket.
5. **"`payload_seal=v0` on a dual-flagged server is arguably correct, since the peer never reached
   v1."** Correct about the label, and irrelevant to B1: the peer reaches v1 in the in-process cell on
   the same head with the same binaries. The obstruction is the missing setter call, not the peer.

Recipient POV: an operator reads `--agent-sec=dual` in their unit file and `/api/v1/agents` says
`sec_state=plaintext, payload_seal=v0`. Nothing in the product tells them the flag did nothing. That
operator believes they are sealed. That is the failure this verdict exists to prevent.

Triple-loop drift check — request (two separated path columns, exact commands, named mechanisms):
met. Implementation (verdict must be (A)/(B)/(C) and not manufactured): (C), argued from B1.
Verification (every load-bearing claim backed by E1/E2 output quoted above): met; the one E3-class
item (the P31-05 gate's own log line) is quoted verbatim, not paraphrased.

---

## 7. Open items

- **P31-40 owed:** relayed terminus. Rows 1/2 relayed stay red by design; no consumer exists at this
  head.
- **B1 wiring** (fix list 1–2) is the arm blocker for P31-17, not the relayed path. P31-17's condition
  was written against "P31-28 reaches PASS"; on this evidence the gate cannot reach PASS from the
  shipped binary regardless of the mechanism's quality.
- **13 inherited failures** in `internal/server` untouched, including the two P3151 cells.
- Worktree clean (`git status --porcelain` = 0), branch not pushed, no product code edited.

---

*Reviewed_by: reviewer (p28-audit) · Verdict: FIX-FIRST · Verdict_sha_of_head: 6ac2a9d ·
Suite: 13 FAIL internal/server (0 new) · Artefact: this file.*
