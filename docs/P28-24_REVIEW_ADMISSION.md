VERDICT FIX-FIRST /opt/data/tmp/probe123/P28-24_REVIEW_ADMISSION.md 1835d4e1f4e034cec1ede0ac0d58d9a6c9d3e683 P2820 11/11 PASS · package 11 FAIL (all pre-existing rotation/credential/chain, 0 admission)

# P28-24 — independent review: admission hardening at 1835d4e

reviewed_by: reviewer (independent leg; did not write this code)
verdict: FIX-FIRST — 1 blocking finding (B1), 4 non-blocking findings
verdict_sha_of_head: 1835d4e1f4e034cec1ede0ac0d58d9a6c9d3e683
base: 8a8be1d3c530e12cfb4654848324b78f79b1aa79 (release/1.20.3)
worktree: /opt/data/tmp/probe123/wt-p2820 (clean: `git status --porcelain` empty)
measurement worktree: /opt/data/tmp/probe123/wt-p2824-probe (detached at the same HEAD; reviewer cells only, never committed)
binary: /opt/data/tmp/probe123/p2824/probe-server-1835d4e (CGO off, built from the worktree at HEAD)

Lane check: my role is reviewer/verifier; my lane is verdicts and audits, not
implementation. This unit's ask (independent review of a closed code unit) is
inside that lane. I changed nothing in the product tree and did not weaken
p2820_admission_test.go.

## Framing (before the code)

Original request, as the parent states it: a rejected dial must not cost the
server CPU — and, explicitly, no legitimate client may be throttled or banned.
The recipient is not the attacker and not the author: it is the operator whose
fleet sits behind shared egress (N agents, one NAT address) and the agents
themselves, whose only recovery path is to dial again. Satisfaction for that
recipient means every legitimate reconnect is admitted at the stated floors
(5 dials/s sustained, burst 30) no matter how many peers share the address.

The artefact asserts "No behaviour change for legit clients: proved twice". That
claim is the one this review tests, and it does not survive the shared-NAT case.

## Verdict summary

| # | Brief item | Result | Evidence |
|---|---|---|---|
| 1 | Destructive policy: legit clients not throttled/banned | **FAIL — BLOCKING (B1)** | 60-agent NAT fleet bans its whole egress IP for 60 s at the shipped client backoff; 40-agent fleet refuses ~92 % of reconnects after round 1 |
| 2 | Cost claim proven, not accepted | **PASS on the claim, with F2/F3** | CPU 3.9–4.3 % ON vs 40.0 % / 143.7 % OFF; but the budget serialises the accept path (legit p50 0 ms → 410–1,502 ms) and the achieved drop rate is 305–358/s, not 160/s |
| 3 | Ordering: 429 before Upgrade/auth/hello; 256 KiB bound released | **PASS** | source order + live 429-before-auth; 300 KiB frame → close 1009, no allocation (−0.5 KiB/dial); post-registration 300 KiB frame reaches E2E_KEY_REQUIRED, not 1009 |
| 4 | Counter integrity on the refusal path | **PASS** | 302 refusals counted with 12 log lines written; 17,524 limited dials with a quiet log |
| 5 | No posture change | **PASS** | `--e2e` default true; plaintext hello refused `E2E_KEY_REQUIRED` |
| 6 | Map bound / behaviour at the bound | **PARTIAL — F4** | cap 4096 holds; 89 µs per new-source decision at cap; a ban is evictable by 22 k new sources; IPv6 /64 rotation 5,000/5,000 admitted, 0 limited |

## B1 (BLOCKING) — a shared-NAT fleet bans itself; this is worse than the flood it prevents

The bucket is keyed on the peer IP (`admission.go:97-135`, `allowKey` at
`227-268`), burst is 30, and the ban fires after 50 denials with **no window**
(`admission.go:260-264`; the policy text says "inside one window" — see F5).
Sixty agents behind one address all reconnect together after a restart or a
network flap. That is the canonical legitimate pattern, and it is the brief's
named blocking condition.

Live, default policy (`rate=5 burst=30 ban_after=50 ban=60s`), real binary,
plaintext hello (the admission decision is transport-level and identical for a
sealed E2E hello — proven by cell 5 below), 60 concurrent dials per round from
one source, rounds 1 s apart (the agent's own `BackoffMin` is 1 s,
`internal/agent/agent.go:160,464`):

```
$ ./loadgen -mode fleet -addr 127.0.0.1:18120 -src 127.0.0.19 -n 60 -rounds 4 -gap 1s
round=1 n=60 upgraded101=30 refused429=30 reset_at_accept=0  elapsed_ms=7
round=2 n=60 upgraded101=5  refused429=55 reset_at_accept=0  elapsed_ms=4
round=3 n=60 upgraded101=0  refused429=0  reset_at_accept=60 elapsed_ms=2
round=4 n=60 upgraded101=0  refused429=0  reset_at_accept=60 elapsed_ms=4
TOTAL map[101:35 429:85 reset:120]
```

Reading: round 1, 30 admitted and 30 refused (burst). Round 2, 55 more denials
→ 50-denial threshold crossed → the **entire IP** is banned. Rounds 3–4: all 60
sockets are closed inside `admissionListener.Accept()` with no HTTP response —
the fleet's egress address is banned for 60 s and every agent behind it is
locked out, including agents that were never part of the burst. After 60 s they
retry into the same wall.

40-agent fleet (the more modest, more plausible size), 500 ms rounds:

```
round=1 upgraded101=30 refused429=10
round=2 upgraded101=2  refused429=38
round=3 upgraded101=3  refused429=37
TOTAL map[101:35 429:85]
```

Roughly 92 % of reconnects are refused after the first round. No ban within
three rounds only because each admitted dial resets `violations`
(`admission.go:256`); with 60 peers the reset does not happen often enough and
the ban lands. Either way, the fleet does not "keep working at the stated
floors": the floor is per-IP, and 30 is a hard ceiling on simultaneous legit
connects from one address.

Self-reinforcing detail: a 429 is an HTTP handshake failure to the agent, so it
takes the generic connect-failure backoff path (`agent.go:459-469`), not the
30 s terminal-refusal floor (`agent.go:491-499`). Refused agents therefore
retry at 1 s and keep feeding the denial counter — the policy's own refusal
drives the ban.

A real sealed E2E client is refused exactly like the flood shape while its IP is
banned (cell 5): the ban is a property of the address, not of the payload, so
"a legitimate client is unaffected" is false for any fleet sharing an egress.

What is *not* broken: one client reconnecting every 2 s (6/6 admitted) and a
single source at exactly 5 dials/s for 12.6 s (64/64 admitted, 0 × 429). The
floors hold for one client; they fail for a fleet on one address.

## 2 — the cost claim: verified, with two corrections

Server CPU is the process's own user+sys from `/proc/<pid>/stat`, flood from a
distinct source, legit probe from another source in the same window.

```
ON  1,200 offered/s : 0.53 s / 12.40 s =  4.27 % of one core (30 upgraded, 50×429, 3,698 dropped)
OFF 1,200 offered/s : 4.82 s / 12.06 s = 39.98 % of one core (14,464 upgraded, 0 dropped)
ON  4,400 offered/s : 0.49 s / 12.61 s =  3.89 % of one core (4,031 dropped)
OFF 4,400 offered/s : 17.33 s / 12.06 s = 143.67 % of one core (53,058 upgraded, 0 dropped)
ON  unthrottled/512 : 0.52 s / 13.22 s =  3.93 % of one core (4,291 dropped)
```

Commands: `python3 cpu_measure2.py <pid> <addr> <src> <rate> <threads> <secs> <label>`,
outputs in `run-final/cpu_{on,off}*.txt`. The claim holds in direction and in
order of magnitude: ON is ~4 % of a core flat from 1,200 to unthrottled offered
rate, OFF tracks the attacker (40 % → 144 %). Per dropped dial my number is
121 µs (0.49 s / 4,031) and 143 µs (0.53 s / 3,698), versus the artefact's
87–93 µs — same order, and mine is an upper bound because it includes the 30
upgrades and 50 handler-level 429s in the same window. The claim is not
falsified.

F2 — the budget does not bound availability, only process CPU. `boundRefusalWork`
sleeps 6 ms in the single `admissionListener.Accept()` goroutine
(`admission.go:298-311`, called at `347`). Every new connection — from every
source — is consumed by that one loop, so a banned attacker's dials sit in front
of legitimate dials in the kernel accept queue. Measured time from connect to
first response byte for a legit client from an *unbanned* address, during the
flood:

```
baseline (no flood)        p50 0 ms    p95 0 ms    max 2 ms
1,200 offered/s, ON        p50 410 ms  p95 417 ms  max 418 ms
4,400 offered/s, ON        p50 627 ms  p95 772 ms  max 902 ms
unthrottled (512 thr)      p50 1,502 ms p95 1,505 ms max 1,507 ms
1,200–4,400 offered/s, OFF p50 0 ms    p95 0 ms    max 2 ms
```

All of those probes succeeded (status 101) — the cost is delay, not refusal, and
it scales with the attacker's dial rate. The honest answer to "kernel queues or
bounds it": it bounds *process CPU*; the excess is queued in the kernel and paid
as connect latency by every client, because the pacing runs in the shared accept
goroutine. At the incident's 4,400 dials/s that is ~0.6–0.9 s to reach any new
connection; it is not bounded from above by anything in this code.

F3 — 160/s is a free allowance, not the achieved bound. Observed drop rates with
the budget armed: 305/s, 326/s, 358/s (three runs). The counter resets each
second and the first 160 dials cost no sleep, so steady-state throughput is
~160 + (remaining time / 6 ms) ≈ 300/s, not 160/s. The comment and the artefact
quote the constant as the bound; the measured bound is roughly twice it.

## 3 — ordering and the first-frame bound: PASS

Source order in `handleWebSocket`: `allow()` → 429 at
`internal/server/server_ws.go:140-144`; auth at `147-162`; `Upgrade` at `164-174`;
first `ReadMessage` under `SetReadLimit(firstFrameMaxBytes)` at `186-187`, released
with `SetReadLimit(0)` at `188` (`firstFrameMaxBytes = 256 << 10`,
`server_ws.go:20`). Live confirmation that 429 precedes auth: 40 no-token
`GET /ws` from a fresh source — the first 31 reach the auth check (401), the
rest are 429 without auth work:

```
31 401
 9 429
```

300 KiB first frame (fresh source, real binary):

```
upgrade_status="HTTP/1.1 101 Switching Protocols"
sent_frame_bytes=307214  write_err=<nil>
reply="\x88\x02\x03\xf1"  close_code=1009
```

The server answers the WebSocket upgrade, reads the 14-byte frame header, and
closes 1009 without sending a posture refusal — the payload was never parsed.
1,000 KiB frame: the client's write breaks after 524,288 bytes (`broken pipe`),
still close 1009: the server refused from the header and did not drain.

Allocation cell (`TestP2824_HugeFirstFrameAlloc`, in-process server, client run
as a separate process so only the server's heap is measured; both sizes take the
same 1009 path, so a buffered payload would show ~600 KiB/dial):

```
TotalAlloc 300KiB=2718456 bytes 900KiB=2710776 bytes over 15 dials each;
delta=-7680 bytes (-0.5 KiB/dial)
```

No buffering. Limit released afterwards (`TestP2824_FirstFrameLimitReleased`): a
sealed E2E agent registers, then sends a 300 KiB TEXT frame — above the
first-frame bound — and receives the post-registration plaintext refusal
`E2E_KEY_REQUIRED` (`server_ws.go:427`), not close 1009. The cell passes cleanly
(6/6 reviewer cells PASS, `ok … 2.556s`); an earlier run had reported FAIL from a
teardown race (`TempDir RemoveAll cleanup: directory not empty`) after the
assertion — harness hygiene, repaired, not the mechanism.

## 4 — counter integrity: PASS

`refusal_log.go:97-143` returns whether *this* call wrote a line; the counter is
incremented by the caller on the refusal path, unconditionally
(`server_ws.go:235`; `admission.go:379-385`). `noteRefusal` is called with the
throttle's return value as an argument, so it cannot be short-circuited.

After the live runs, with the log throttled:

```
rejections_total=302  rejections_throttled_total=290  admission_limited_total=17,524
banned_sources=2      goroutines=7                     open_connections=1
refusal log lines written: 12 ("refusing plaintext agent hello"), 23 lines total in the file
```

302 refusals are counted while 12 lines exist: the count is not throttled, which
is exactly the P28-01 blindness this closes. `admission_limited_total` rises
during the quiet log and is monotonic. (429s are counted only in
`admission_limited_total`, not `rejections_total`; that split is documented and
consistent between `/api/v1/metrics` and the health block, both authored by
`admissionSnapshot`, `api_v1.go:612-640`.)

## 5 — posture: PASS

`--e2e` defaults true (`cmd/probe-server/main.go:31`); the built binary logged
`[server] E2E encryption enabled (AES-256-GCM)` with no flags; every admitted
plaintext hello in every run was answered with `E2E_KEY_REQUIRED` (sample in
`run-final/nat_fleet_60_1s.txt`). A sealed E2E hello still registers. Nothing in
the unit admits plaintext.

## 6 — map bound and behaviour at the bound: PARTIAL (F4)

Cap holds. `TestP2824_MapBoundEviction`: map filled to 4,096, then 22,000
fresh sources — `after_flood=4096`, never above the cap. What happens at the
bound is three distinct things:

1. Cost: every new source at the cap runs `sweepLocked` over all 4,096 entries
   while holding the limiter's global mutex (`admission.go:275-289`). Measured
   81.5 µs and 89.4 µs per new-source decision — a per-dial cost that only
   appears once the map is full, i.e. exactly under the spoofed-source attack
   the bound exists for, and it serialises every other source's admission.
2. Ban eviction: when the sweep frees nothing, the code deletes an arbitrary
   entry (`283-288`). A ban lives in that entry. After 22,000 new sources past
   the cap, a previously banned entry was gone (`ban_entry_survived=false`): a
   large-address-space attacker can erase the ban state, including its own.
3. IPv6: the key is a single IP (`sourceKeyFromAddr`, `admission.go:100-115`).
   One host owns a /64, so rotating source addresses needs no spoofing.
   `TestP2824_IPv6RotationBypassesLimiter`: 5,000 distinct addresses in
   2001:db8::/64 → 5,000 admitted, 0 limited, 0 banned. For an IPv6 client the
   limiter is decorative: no rate, no ban, full handler cost every dial.

## F5 — the policy text describes a window the code does not have

`DefaultAdmissionConfig` (`admission.go:77-89`) and the artefact say "ban 60 s
after 50 denials inside one window". There is no window: `violations` is reset
only by a successful admission (`admission.go:256`) and never by time.
`TestP2824_BanWindowDoesNotExist`: 49 denials spread over a simulated hour, then
one more → ban. For a NAT peer that occasionally misses a token, the count is
cumulative until one dial succeeds, not windowed as documented.

## Why the unit's own tests cannot see B1

`p2312_c6_handshake_test.go:58` opts its fixture out of admission entirely, and
the legitimising test is five reconnects at 200 ms from one client
(`p2820_admission_test.go:319-351`). Neither can produce 31 simultaneous dials
from one address, so the shared-NAT case is structurally outside the fixture
set — as the parent suspected. B1 was found only by an independent 60-client
fleet against the built binary.

## Fix list (minimal, in order)

1. **B1 — key the bucket on identity, not on the address, for authenticated
   dials.** The flood is unauthenticated/looping; a legit fleet presents N
   distinct valid tokens from one IP. Hash the presented credential (cheap header
   work, already available before `Upgrade`) into the bucket key for
   authenticated dials, and keep the IP key only for unauthenticated ones. Then
   one looping agent still gets its own ban, while 60 agents behind one NAT get
   60 buckets. If identity-keying is rejected, the minimum alternative is an
   explicit per-deployment `--admission-burst` sized above the largest fleet per
   egress, plus never banning on posture refusals alone — but that is tuning,
   not a fix.
2. **F2 — stop pacing in the shared Accept goroutine.** Move the 6 ms pacing out
   of the accept loop (per-banned-source drop pacing, or accept-and-close in a
   bounded worker so the listener keeps serving other sources). Re-measure legit
   p50 under a banned flood; target baseline + a few ms, not 0.4–1.5 s.
3. **F3 — disclose the real bound.** State 160/s as the un-slept allowance and
   the measured 305–358/s as throughput; or make the pacing produce the number
   the comment claims.
4. **F4 — prefix aggregation and non-evictable bans.** Aggregate IPv6 by /64
   (and consider /24 for IPv4 only if spoofing is in scope); never evict a
   non-expired ban — evict only non-banned entries, and when every entry is
   banned, refuse the new insertion instead of discarding a ban.
5. **F5 — implement the stated window or correct the text.** One line of
   `now.Sub(e.last) > window` reset, or delete "inside one window" from the
   config comment and the artefact.

## Suite

```
go test ./internal/server/ -run TestP2820 -count=1 -v
11 PASS / 0 FAIL   ok  github.com/falke-ai-circuit/probe/internal/server  2.326s

go test ./internal/server/ -count=1 -timeout 900s        (HEAD 1835d4e)
FAIL  github.com/falke-ai-circuit/probe/internal/server  319.668s
11 failing tests: TestCredentialExec_RedactsAllSinks, TestCredentialExec_Negatives,
TestP1904_RotateAgentEndToEnd, TestP1904_CredentialsGetBodiesNeverCarryToken,
TestP19R26_RestartKeepsRotatedToken, TestP19R26_RotationsPersistIncrementally,
TestP19R26_PostRestartIdempotentRerotate, TestP2107_RotationReformsOneNodeOnly,
TestP2108_TwoHopChain, TestP2108_DeadHopStaysNamed, TestP818ExecRefusesMismatchedJobClaim
```

None of the 11 is admission-related; the set matches the author's branch list
(11). I did not re-run the base tree, so the "strict subset of base" claim is
their number, not mine, and nothing in this verdict depends on it.

Reviewer cells: `/opt/data/tmp/probe123/wt-p2824-probe/internal/server/p2824_probe_test.go`
6/6 PASS (`ok … 2.556s`): limit release, allocation, map bound/eviction, IPv6
rotation, real E2E client under ban, windowless ban. Outputs: `run-final/cells3.txt`.

## Evidence index

- `/opt/data/tmp/probe123/p2824/run-final/nat_fleet_60_1s.txt` — B1 (60 agents, 1 s cadence → ban)
- `/opt/data/tmp/probe123/p2824/run-final/nat_fleet_60.txt` — B1 (60 agents, 500 ms cadence → ban)
- `/opt/data/tmp/probe123/p2824/run-final/cpu_on_4400.txt`, `cpu_on_1200b.txt`, `cpu_on_512.txt` — F2/F3
- `/opt/data/tmp/probe123/p2824/run-final/cpu_off_1200.txt`, `cpu_off_4400.txt` — red leg
- `/opt/data/tmp/probe123/p2824/run-final/cells2.txt` — items 3/6/1 cells
- `/opt/data/tmp/probe123/p2824/run-final/p2820_suite.txt`, `full_suite_head.txt` — suites
- `/opt/data/tmp/probe123/p2824/loadgen.go`, `cpu_measure2.py` — instruments (reviewer-authored, outside the product tree)

## Triple-loop drift check

- Request drift: the unit's stated acceptance included "no behaviour change for
  legit clients"; the artefact's proof covers one client, not a fleet on one
  address. Result: FAIL on that acceptance item, not on the CPU item.
- Implementation drift: CPU, ordering, counters, posture, map cap all do what
  the artefact says; two disclosures are wrong (160/s as the bound; "inside one
  window"). No hidden posture weakening found.
- Verification drift: the author's own legitimate-client test is too narrow to
  reach the destructive case and its other big fixture opts out of admission.
  The independent fleet is what closed that gap.
