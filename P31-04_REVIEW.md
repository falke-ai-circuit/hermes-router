VERDICT FIX-FIRST /opt/data/tmp/probe123/P31/P31-04_REVIEW.md 198fd0b170e312cdeaf6aea7f070eabd0dbe00c5 build_all=0 vet_server=0 crypto_tests=ok/0.002s server_suite=NOT_RUN

# P31-04 — Review of the P31-01 / P31-02 / P31-03 set

reviewed_by=reviewer
verdict=FIX-FIRST
verdict_sha_of_head=198fd0b
**Tree read:** `198fd0b170e312cdeaf6aea7f070eabd0dbe00c5` (branch `p30-01/topology-identity`).
**Read method:** clean detached worktree `/opt/data/tmp/probe123/P31/rvhead` (porcelain 0), NOT
`wt-p3001` — that worktree carries 5 uncommitted files from another lane (`internal/server/relay_ws.go`,
`forward_policy.go`, `enrollment.go` modified; `revoke_enforcement.go`, `p3120_relayed_deny_test.go`
untracked, 565 new lines). Every citation below was re-read from `git show HEAD:…`, so nothing here is
derived from that lane's in-flight work. Independent sha check of the three inputs: all three match the
brief (`238ae0c8`, `a9050e7b`, `b95ce115`).
**Not authored by me.** I wrote none of the three artefacts and touched no product code.

---

## 0. Answer to the question asked

The architecture resolves **most** of the audit's defects and its central structural claim is **true**. It
does **not** resolve all of them, and the misses are not cosmetic: five defects named in P31-01 have **no
mechanism anywhere in P31-03 §3-§9**, and one of them (§5.1) is re-introduced *by the new design's own front
door*. There are also four internal contradictions between P31-03's own sections (§10 vs §15.3, §10 vs §8.4,
§9.2 vs §10, §4 vs §6.2).

The research (P31-02) recommended ~260 LOC and one architecture; the architecture is the **same** architecture
with a **larger** net-new surface (P31-03 F1 admits it: `agent_identities.json`, mint path, namespace rule are
"the largest net-new surface in the programme"). So the answer to "is it the SIMPLEST stack that closes them"
is **no**: it is the simplest stack that closes *most* of them, and it adds ~4 units of net-new state on top of
two already-built reuse paths (enrollment/CA, `wss://`) that it does not mention. That is defensible on
merit and indefensible as presentation — §4 below names the divergences and picks winners.

Verdict **FIX-FIRST**: 5 blocking, 6 non-blocking, no cycle in the ordering.

---

## 1. DEFECT-TO-MECHANISM COVERAGE (blocking check 1)

**Method.** Enumerated every defect P31-01 states as CONFIRMED — the six verdict-table positions, the §A-§F
section findings, the 14 factual assertions, the 10 "attacks the design does not close", the 4 internal
inconsistencies — and searched P31-03 §3-§9 for a named mechanism. A defect counts as COVERED only if a
section states the mechanism *and* names the site it replaces. "The model handles it" without a site is
recorded as PARTIAL.

| # | P31-01 defect (source) | P31-03 mechanism | Verdict |
|---|---|---|---|
| A1 | One fleet key `SHA-256(token)`, no KDF/salt/per-connection (`e2e.go:33-34`) | §4.2 X25519→HKDF, per-connection, two directions (`e2e.go:33` replaced; §13) | COVERED |
| A2 | AAD nil, ciphertext fungible (`e2e.go:53`, `:70`) | §4.1 frame 5 `AAD = chan_seq ‖ 1B dir`; §4.2 ids in `T` and `info` | COVERED |
| A3 | Any EXE holder decrypts all history; no FS | §4.3 forward secrecy; §3 K3 lifetime | COVERED |
| A4 | **Relay-path revocation absent**, deny key ≠ registry key (`relay_ws.go:495` prefix vs bare file) | §6.3 "Check 3" — *consult the same set at `relay_ws.go:500`* | **NOT COVERED — see B2** |
| A5 | Revocation does not kill a live session (`enrollment.go:737-755`) | §7.2(b) `closeSessionsFor` | COVERED |
| A6 | Relay identity re-bound after restart, `verified=false` (`relay_identity.go:261-274`) | §5.3 pin-at-create; §5 handshake makes the pin authoritative | COVERED |
| A7 | Allowlist `id:fp8`/`*:fp8` self-asserted (`relay_ws.go:283` + `:242`) | §8.1 invariant + §5.3 pin (fingerprint is no longer the gate) | COVERED |
| A8 | Registration parse needs plaintext identity (`relay_ws.go:451`→`:478`→`:534`) | §6.1-§6.3 route header + opaque forward | PARTIAL — **B1** |
| A9 | Relay advertisement parse (`relay.go:49`, `:83-97`) + false docstring `status.go:14` | §6.4 provenance labels only | PARTIAL — **N4** |
| A10 | **Tokenless server is open and unencrypted** (`server_mode.go:86`; `server_token.go:120-121` returns true) | none — grep `tokenless` in P31-03: 0 hits | **NOT COVERED — B3** |
| A11 | **Fleet/agent tokens compared with `==`, not constant-time** (`server_token.go:124-140`) | none; §5.1 frame 0 explicitly *reuses* `isValidToken` | **NOT COVERED — B4** |
| A12 | EXE is a portable credential; **config precedence overrides server+token** (`config_path.go:58-103`) | none — grep `config_path|precedence|sidecar` in P31-03: 0 hits | **NOT COVERED — B5** |
| A13 | Builder stamps `s.token` into every build (`builder_api.go:320`, `builder.go:383`) | §7.3 + P31-10 mint K2 at build | COVERED |
| A14 | Name squatting / displacement; revoke by declared name | §4.1 step 1 record lookup; §7.1 minter authority; §8.4 id from `servers.go:378` | COVERED |
| A15 | Relayed-registration replay; 5-byte header unauthenticated (`MakeFrame`, `mux.go:109`) | §4.2 key separation + §4.1 seq + E3/E4/E5 | COVERED |
| A16 | Revocation authority ambiguous; per-server minting de-facto | §7.1 D8, §7.4 D19 | COVERED |
| A17 | Item-1 premise ("server generates id hash") collides with the tree — no such artefact exists | F1 + §3 K2/K2.id (`H(minter‖pub)`) | COVERED |
| A18 | Audit §F: cheapest unused root of identity is `POST /api/v1/enroll` + `SignAgentCert` | not mentioned; architecture builds a parallel mint path | **PARTIAL — B-adjacent, see §4 D3** |
| A19 | Radxa host unverified (`P31-01` line 188) | §9 opens "both hosts on v1.20.5" as a *live fact* | **NOT COVERED — N5** |

**Blocking gaps, named:** B1 (A8), B2 (A4), B3 (A10), B4 (A11), B5 (A12). Five of nineteen.

The specific hunt the brief asked for — *"the gap where the audit lists a hole the architecture silently does
not address"* — has more than one answer, but A11 is the sharpest: P31-01 records that every fleet token
compares with `==` (`server_token.go:124`), and P31-03 §5.1 frame 0 then specifies the **front door of its own
new handshake** as "token valid (existing `isValidToken` / `isValidRelayCredential`)". The new design does not
inherit the defect by accident; it names the exact function and leaves the comparison alone.

---

## 2. ORDERING (blocking check 2)

**Method.** Built the edge set from §10's "Depends on" / "Must NOT ship before" columns, then checked every
§10.1 rule against the table and §9.2's release plan.

Edges: `01→04`, `04→07`, `07→06`, `02→06`, `03→06`, `05→06`, `03→05`, `05→10`, `04→09`, `02→09`, `03→09`,
`05→08`, `04→08`, `06→08`, `04→11`, `06→11`, `09→11`, `*→12`.
**No cycle exists.** Every §10.1 constraint ("06 not before 07", "07 not before 04", "09 not before 04", "10
not before 05", "06 not before 05 completes", "12 last") is satisfied by the table as written, and §9.2 R1-R8
honours `07` before `06` (R2 vs R3) — the tightest constraint in the set.

Four defects, none a cycle:

**N1 — a unit violates its own "ships dark" claim.** §10 P31-03 = "Ships dark: **yes**", and the same row
delivers the F6 fix: `peer_hello.id` moves from `server-<hostname>` (`uplink.go:133`) to `servers.json
local.id` (`servers.go:378`). That id is the key the upstream persists peers by (`peerRecord.ID`,
`servers.go:202-215`) and the key `relay_identity` binds credentials to. Changing it is observable at the
upstream on the next `peer_hello`, on every host that *has* a store — which is the production case. §9.2
therefore cannot claim "nothing observable changes until step 5". Fix: either move the F6 fix to P31-04
(where `Admission` already rewrites the record) or reclassify P31-03 as not-dark and put it in the release
plan.

**N2 — F6 is double-assigned.** §10 assigns it to P31-03 ("**and F6 fix** (`servers.go:378`)"); §8.4 —
inside §8, which §10 assigns to P31-04 — says "*P31-04 must settle it* (§8.4)". Two units, one deliverable,
each entitled to assume the other shipped it. Fix: one owner, named once.

**N3 — P31-07's enforce path depends on P31-06 and the table does not say so.** §6.3 Check 2 verifies
"the `agent_id` **derived** from `sec_hello`" against `route.agent_id` — that comparison needs the L2
handshake that P31-06 delivers, yet P31-07's row lists "Depends on 04, 05". Only §9.2's split (07 dark in R2,
enforce in R3 with 06) keeps this from being a cycle. Fix: state "07-enforce depends on 06" in the row,
because as written a coder can ship 07's enforcement alone and its central check has nothing to compare.

**N4 — §10 vs §15.3 disagree on F5's home.** §10 P31-09 lists "F5 (drop token from frame body)" as a
deliverable; §15.3 recommends folding F5 into "whichever unit ships next, **not** into P31-09". Direct
contradiction between the plan and the open item about the same line of work. Fix: pick one; the §15 argument
(removing the body copy is safe today, header authenticates) is the better one and would make it shippable
in R1.

**N5 — the migration order rests on an unverified live fact.** §9 opens "Live facts: both hosts on v1.20.5".
P31-01's NOT CHECKED block states Radxa was unreachable and the "both run v1.20.5" claim rests on OVH only
(`P31-01:188`). R1-R2's "upgrade OVH, then Radxa" sequence assumes Radxa is a v1.20.5 peer. Fix: mark it
E4-unverified in §9 and make step 1 confirm Radxa's wire version before step 2.

---

## 3. RELAY BLINDNESS CLAIM (blocking check 3)

**Claim under test** (§0.2): per-agent keys make `relay_ws.go:451` unable to parse registration, therefore
P31-07 (blind relay) is a **prerequisite**, not an enhancement.

**Verified at HEAD, in order of execution:**

| Site | Fact | E-class |
|---|---|---|
| `relay_ws.go:450` | `payloadRaw := payload` — pre-decrypt bytes retained | E1 |
| `relay_ws.go:451` | `plain, active, derr := s.decryptAgentPayload(payload)` | E1 |
| `relay_ws.go:461-466` | `derr != nil` **and** `vc.agentID == ""` ⇒ `refuseRelayChannel(… "E2E_KEY_REQUIRED" …)`, channel continues agent-less | E1 |
| `relay_ws.go:472-474` | `if active { payload = plain }` | E1 |
| `relay_ws.go:478` | `json.Unmarshal(payload, &env)` — the *agent's* registration parse | E1 |
| `relay_ws.go:493-495` | `agentID := info.Name` → `fmt.Sprintf("relay/%s/%s", …)` | E1 |
| `relay_ws.go:500` | `admitInbound(agentID, true)` = rate limiter only (`forward_policy.go:693-714`) | E1 |
| `relay_ws.go:518/521` | `forwardPolicyFor(agentID)`; `forwardArrival(…, payloadRaw)` | E1 |
| `relay_ws.go:534` | `registry.Register(agentID, info.Name, …)` | E1 |
| `relay_ws.go:573` | `setRelayRoute(agentID, …)` (`relay_routes.go:142`) | E1 |
| `e2e.go:33-34`, `agent.go:394`, `server.go:485`, `cmd/probe-server/main.go:190` | the key is one value derived from the server token, on both ends | E1 |

**Verdict: the claim is CONFIRMED.** With per-agent ephemeral keys the hop holds no key, `decryptAgentPayload`
returns `derr != nil`, and at `:461` a first frame is refused `E2E_KEY_REQUIRED` before `:478` can parse, so
`:534` never registers and `:573` never routes. §0.2's "breaks every relayed agent, symptom class
`active_agents 0`, log says only envelope parse error" is an accurate description of `:461-466` + `:472`.
The audit's *counter*-claim (that `forward_uplink.go` is key-blind so the forwarding hop needs no key, `P31-01`
line 155) does not weaken this: the key-blind hop re-forwards `payloadRaw` (`:521`), and the *receiving*
server is the one that must parse. So P31-07-before-06 is structurally correct, and the whole ordering
survives.

**But the solution has no specified input.** §6.2 places the route in `channel_open`, which the **relay**
writes (`relay.go:787-796` → `sendChannelOpen`; `mux.go:19-38` `ControlMessage`). §6.3's Check 2 then
compares that declared `route.agent_id` against the id **derived** from `sec_hello`. The relay must therefore
obtain `agent_id` *before* the payload it cannot read. §4 line 142 states the opposite: "*every frame below is
an ordinary channel payload, so a relay carrying it sees opaque bytes*". No frame in §4 is readable by the
relay; no section specifies an agent→relay route frame; and §6.2's "no framing change" rules out lengthening
the header. **The producer of `route` is unspecified and contradicts §4** — see B1. The prerequisite claim is
right; the mechanism it depends on is not yet a mechanism.

---

## 4. RESEARCH vs ARCHITECTURE DIVERGENCE (blocking check 4)

Five divergences. Silence on any of them would be a defect in this review.

**D1 — `wss://` (P31-02 §8 move 3, ranked option 1 "~50 LOC config/rollout") vs no transport change
(P31-03 K24 confirms plaintext, §5 seals the application layer).** Winner: **P31-03 on G-B, with a cost it
does not book.** The L1 seal makes the *payload* unreadable to an on-path observer, which `wss://` alone never
does (TLS terminates at each hop). But §5.1 frame 0 keeps the credential in a plaintext `Authorization:
Bearer` header on `ws://`, and after F5 removes the body copy the header is still a packet-capture-able
fleet credential — the exact `P31-01` §B passive-observer finding. The architecture chose to fix content and
leave the credential on the wire. That is a defensible trade only if stated; it is not stated.

**D2 — static-key authentication: P31-02 concedes its 167-LOC spike has "no static-key authentication of
either party" (CC-2) and recommends "the IK *shape*", not its own lines; P31-03 §4 adds Ed25519 `sig_A`/
`sig_S` over `T` with the minter key pinned at build.** Winner: **P31-03, unambiguously.** It is the only
artefact of the three that closes the "prove possession, not just presence" hole in `P31-01` attack #1.

**D3 — identity root: P31-02 §8 move 1 wants `PeerCertificates` + `CN == agentID` (~40 LOC, machinery
already in `enrollment.go:183-360`, `:633-681`, `api_v1.go:439`); P31-01 §F and its item-6 correction say the
same — "the cheapest root authority is already built and unused". P31-03 uses Ed25519 K2 minted by the
minter, and never mentions enrollment, `PeerCertificates`, or the CA (0 hits).** Winner: **P31-03 on blast
radius and on ops (no CA, no cert distribution, no CRL/OCSP), P31-02 on cost.** The architecture is right that
Go gives no revocation checking and that a CA is new distribution work (`P31-02` §3 proves this itself), so
K2 + pin is the sounder *shape*. What is not defensible is burying the choice: it discards the one
fleet-wide-proven root the tree already contains, and F1 admits the replacement is "the largest net-new
surface in the programme". A reviewer reading only P31-03 cannot see that trade was made.

**D4 — revocation composite: P31-02 §6 recommends `min(TTL, propagation)` (short-lived cert + local
deny-list, CC-4); P31-03 has propagation only (§7.2c) and explicitly says "No expiry" (§7.2 point 4).**
Winner: **P31-03**, because TTL is off in production (`server_token.go` rotation disabled by
`--token-ttl 0 --allow-disabled-token-ttl`, `server.go:530-534`, K16) so the research's TTL leg does not
exist today and would be a new renewal dependency. But §7.2 point 4's "no expiry" is about *deny entries*,
not credentials; the architecture never states that the revocation latency it delivers is bounded by link
liveness alone (`relay_ws.go:816-843` ping/pong) and not by any credential lifetime. Name it.

**D5 — relay registry ownership: P31-02 CC-5 says the biggest cost is registry ownership and offers two
escapes (cleartext authenticated header, or relay stops registering); P31-03 §6.4 keeps the relay
registering from claims and labels provenance instead.** Winner: **P31-03** — labelling preserves the
operator's topology while removing the trust, which is cheaper than either escape. Aligned in substance;
P31-02's CC-5 is the better statement of the cost, and §6.4 should cite it.

---

## 5. OPEN ITEMS FOR THE OWNER (blocking check 5)

| §15 item | Decision or already-decided | Evidence |
|---|---|---|
| 1. `agents_on_legacy_key == 0` vs a date | **ALREADY DECIDED in-document.** §10.1 last bullet: "Never on a date; only on `agents_on_legacy_key == 0`". §15.1 asks the owner only to ratify. | P31-03 §10.1, §9.2 R8 |
| 2. F3 shipped separately | **OWNER DECISION, and it collides with §10.** §10 has no unit for it; shipping "as its own unit" puts a unit outside the 12-unit decomposition and outside the ordering graph, while its only described mechanism (§6.3 Check 3) is one of P31-07's deliverables. | §10 table has 12 rows; §15.2 |
| 3. F5 body token | **ALREADY DECIDED twice, inconsistently.** §10 puts it in P31-09; §15.3 says "not into P31-09". Owner must break the tie, so: decision, but the doc should not have pre-decided both ways. | §10 row -09 vs §15.3 (N4) |
| 4. `--agent-sec` default | **GENUINE OWNER DECISION.** Two live options, neither implemented, and §9.1's transition value (`dual`) is a third thing again. Note "off for existing / require for new" makes the default depend on store presence — the subtlety §15.4 itself flags. | §15.4, §9.1, §10 row -06 |

**F3 verified at file:line as a live defect independent of P31** — the brief asked:
- `IsAgentRevoked` call sites at HEAD: **exactly one** production site, `server_ws.go:275`
  (`git grep -n IsAgentRevoked HEAD -- internal/ | grep -v _test`). Definition only at
  `enrollment.go:428-434`.
- The relay path registers with **no** deny consultation: `relay_ws.go:493-534` → `:500` is
  `admitInbound` = rate limiter (`forward_policy.go:693-714`, `rateLimit.Allow`).
- The deny set is keyed on the **bare** name: `revoked_agents.json` (25 ids, all bare — P31-01 line 22),
  `IsRevoked` is a plain map lookup `ra.revoked[agentID]` (`enrollment.go:406-412`).
- The relay rewrites the id to `relay/<relayID>/<name>` **before** any registry row exists
  (`relay_ws.go:495`), so a lookup with the composed id can never match.
- Revoking closes nothing: `handleV1RevokeAgent` (`enrollment.go:737-755`) writes, logs, returns 200; no conn
  close, no session teardown.
**F3 CONFIRMED live at 198fd0b.** P31-03 §6.3's prescription — "consult the same set at `relay_ws.go:500`" —
is **insufficient as written**: it omits the canonicalisation step, so implemented literally it answers "not
revoked" forever. That is B2, and it is the same defect P31-01 §C already diagnosed ("the strings can never
match").

---

## 6. MIGRATION HONESTY (blocking check 6)

**Question: are §9.1's two answers reconcilable or contradictory?**

**Rule: RECONCILABLE — they are per-layer, not competing.** §9.1 answers the L2 question "yes, and it must"
(`--agent-sec=dual` keeps legacy agents admitted on the old path, `server_ws.go:204-247`, counted as
`agents_on_legacy_key`) and the L1 question "no for the sealed path, yes for plaintext" (a sec-2 dialer cannot
negotiate with a sec-1 listener, §5.1 frame 0). Different layers, different answers, both correct. Not a
blocking contradiction.

**Two defects inside §9.1, one of them material:**

**M1 — "does not require both hosts to swap in the same second" is contradicted by its own step 3.**
Step 3 is "**This is the simultaneous moment** — the link drops and re-establishes sealed within one
reconnect cycle". D17 ("Enforcement (sealing) is a separate act from upgrade") is the *defence*, and it is
sound — upgrade is serial, enforcement is joint — but §9.1 states the conclusion in a form its own step
refutes, and D17's "avoids a big-bang simultaneous swap" reads as if no simultaneous act exists. Fix: say
"no simultaneous *upgrade*; enforcement is jointly flipped and is reversible via `allow-plaintext`". Not
blocking, but a migration doc whose headline guarantee is contradicted four lines later is how an operator
gets talked into a bad cutover.

**M2 — the `require` dialer's detection of a v1 peer is unspecified.** §5.1 frame 0 says a v1.20.5 peer
"ignores both and proceeds plaintext, and the dialer then **fails closed** (§9)". §9 never says *how* the
dialer learns it is talking to a v1 peer, or how long it waits, and E10 states `ts` is informational with no
expiry logic. A v1 listener that accepts the socket and then behaves normally is indistinguishable from a
sec-2 listener whose `peer_sec_hello` is slow. Without a stated detection (marker echo / capability frame /
handshake timeout value), "fails closed" is a promise with no mechanism, on the live uplink, at the one
moment the fleet is mid-cutover. Fix: specify the detection and the timeout in §5.1.

---

## 7. HOSTILE AUDIT (nemesis gate — ≥3 named, 0 unaddressed)

1. **Read-only reviewer failure.** All three docs are designs; nothing was executed that could refute their
   behavioural claims. *Addressed:* I re-derived every load-bearing site from `HEAD` via `git show`, ran
   `go build ./...` (0), `go vet ./internal/server` (0), `go test ./internal/crypto` (ok, 0.002s), and
   re-ran P31-02's own probe harness (`verify_p31_02.sh` → ALL AD-HOC CHECKS PASSED, 12/12 checks, 0
   failures) instead of trusting its reported 12/12.
2. **K29/D22 was the one claim the whole no-dependency argument rests on, and no surviving artefact
   proves it.** P31-03 cites a `/tmp/hkdfprobe`; P31-02's spike `go.mod` says `go 1.25`, so neither proves
   `crypto/hkdf` works under this repo's `go 1.22` directive. *Addressed, and the claim is **half false**.*
   My probe at `go 1.22` on the 1.25 toolchain (`/opt/data/tmp/probe123/P31/rv_hkdf`):
   `go build` → exit 0 cold, `go run` → `ok agree=true shared=32` (X25519 both sides agree, 32B secret,
   HKDF key derived) — so **the code compiles and runs**, which is what K29 literally asserts. But
   **`go vet` at `go 1.22` fails, cold and reproducibly**: `./main.go:29:19: hkdf.Key requires go1.24 or
   later (module is go1.22)`, and the same probe vets clean at `go 1.24`. D22's "no `go.mod` bump needed"
   is therefore wrong for any build that gates on vet — and this set's own harness does:
   `verify_p31_02.sh:26` runs `go vet`. Bumping the directive to `go 1.24` is the honest fix; asserting
   "no bump" and then running vet is a gate that fails on the first CI run. **Correction to my own
   earlier claim in this review: I first recorded "K29 holds; no bump needed" from `go run` alone. That
   was a warm-path result that vet contradicts — the corrected position is above.**
   Residual: `go build` passing at 1.22 while `go vet` refuses at 1.22 is itself unexplained by me; a
   coder must reconcile those two gates before relying on either.
3. **Citation drift.** I am reviewing three documents that cite a worktree which another lane is actively
   editing; a review that reads the working tree would certify line numbers that do not exist at `198fd0b`.
   *Addressed:* all citations re-read from `git show HEAD:` in a detached clean worktree.
4. **Charity risk on the biggest claim.** §0.2's "prerequisite" ruling is the kind of claim a reviewer is
   tempted to accept because it sounds structural. *Addressed:* traced all ten sites in §3 and found the
   input gap (B1) that the section conceals.
5. **Residual risk this review cannot close:** whether the relay's topology view (empty advertisements under
   blind relay, N4/§6.4) is load-bearing for the operator UI. P31-02 CC-5's own open question. If live
   per-relay inventory matters, blind relay costs a visible feature and P31-07's scope is understated.

---

## 8. Blocking list

**B1 — Route header has no producer and contradicts §4.** §6.2 makes the *relay* publish `route.agent_id`
in `channel_open` (`relay.go:787-796`, `mux.go:19-38`); §4 line 142 makes every agent frame opaque to the
relay; §6.2 forbids a framing change. The relay must therefore learn `agent_id` before the payload it cannot
read, and no section says how. Fix: specify the route source (an unsealed pre-handshake claim frame with its
own forgery story, or accept `route_unknown` until the L2 handshake and drop the relay-side policy
pre-read), and reconcile §4's "opaque bytes" sentence with whatever §6.2 ends up requiring.

**B2 — Revocation identity does not survive the change, and the F3 fix as prescribed cannot work.**
(a) §6.3 "consult the same set at `relay_ws.go:500`" omits the bare-name canonicalisation; `IsRevoked` is a
literal map lookup (`enrollment.go:406-412`) against a set of bare names while the id at that point is
`relay/<link>/<name>` (`relay_ws.go:495`) — it answers "not revoked" forever. (b) The 25 live bare-name
entries have no migration into the minted-id space, and §7.2 point 4's "a revoked id can never be re-minted …
reminting creates a new id" makes that loss permanent by design: a revoked agent re-minted under P31-05/10
arrives with an id the deny-list has never heard of. Fix: state the canonicalisation explicitly, and add a
one-shot migration that carries existing bare-name revocations into `agent_identities` as `revoked` records
(or an explicit `legacy_denied` set consulted at both paths).

**B3 — Tokenless server is silently open in the new design.** `server_mode.go:86` builds the cipher only when
`Token != ""`; `server_token.go:120-121` returns true for every caller when `s.token == ""`. §5.1 frame 0
keeps `isValidToken` as the L1 front door and §5.1's `tk` is derived from K4 — on a tokenless server that is
the empty string, and §5.1's "password must be ≥32" rule applies at peer-create, not at a listener that has
no token. A tokenless server in the new design authenticates nobody and seals nothing. Fix: make an empty
token a startup refusal for `--peer-admission=enforce` / `--uplink-sec=require` (it is a configuration
corner, not a code path).

**B4 — Non-constant-time credential comparison is re-adopted, not fixed.** P31-01 records that the admin and
agent tokens compare with `==` (`server_token.go:124-140`); §5.1 frame 0 names that function as the new
handshake's admission gate. The timing oracle survives the whole programme and P31-12 does not remove it.
Fix: one constant-time comparison in `isValidToken`/`isValidRelayCredential` (the codebase already uses
`subtle.ConstantTimeCompare` at `relay_identity.go:289`), folded into R1.

**B5 — EXE config precedence defeats build-minted identity.** `ResolveConfigPath`
(`config_path.go:58-103`) walks `--config` → `probe-client.json` beside the exe → `<exe>.json` → *the only
.json in the directory* → embedded. P31-03 puts `K2.priv` in the embedded config and pins `minter_pub` there,
so a single sidecar JSON replaces the whole identity *and* the pinned minter — and, during the §9.1 dual
window, a sidecar that omits K2 selects the legacy shared-key path, which is a **downgrade** the design keeps
open until `agents_on_legacy_key == 0`. P31-01 proved the vector live (one binary family, five targets, one
credential; `P31-01` §D). Fix: name the precedence rule in §9 and P31-10 — either the embedded key wins over
a sidecar for identity fields, or `dual` must refuse legacy admission from a binary that carries a K2.

**Non-blocking, must fix before the set is re-issued:** N1 (P31-03 not dark), N2 (F6 double-assigned), N3
(07-enforce depends on 06), N4 (§10 vs §15.3 on F5), N5 (§9's unverified Radxa fact), M1 (§9.1 headline
contradicted by step 3), M2 (`require` detection unspecified), N6 (three id spaces, below), N4-relay-advertisement (A9: sealed first frame
⇒ `clientNameFromFirstFrame` returns `""` ⇒ `relay.go:49-57` skips the channel ⇒ the upstream renders
`advertises` with zero children, indistinguishable from a peer with none — §6.4 labels provenance but does not
address the empty set, and `status.go:14`'s "never parses AgentInfo" docstring stays false).

**N6 — §8.4's fix collides with the id space the peer registry already uses.** §8.4 sets `peer_hello.id` from
`servers.json local.id` (`srv-<hex>`, `servers.go:378`) and calls it "a one-line wiring change". But the peer
registry is keyed by **`session.relayID`** (`servers.go:639` `st.doc.Peers[session.relayID] = rec`, built from
`peerRegistered`, `servers.go:607-650`), and `relay_identity` binds credentials under `relayID` too
(`relay_identity.go:252-253`, `:259-265`). A forwarder link declares `relay_id = f.linkID`
(`forward_uplink.go:271`) where `linkID` is `fwd-<chainID>` (`forward_policy.go:336-341`), and `chainID`
itself falls back to `server-<hostname>` (`forward_policy.go:315-324`). So the tree carries **three** id
spaces at once — `srv-<hex>`, `fwd-<chainID>`, `server-<hostname>` — and §8.4 only reconciles the first with
the third. Setting `peer_hello.id = local.id` does not by itself make the *registry key* match the *pinned
peer id*, which is precisely what §5.3 pin verification needs. Fix: §8.4 must name the registry key and the
pin key as the same value, not just the hello field.

**N7 — `localID()` writes from a read path.** `servers.go:373-383` takes `st.mu.Lock()` (not RLock), calls
`loadLocked()`, and on an empty id **mints and persists** (`st.dirty = true; st.writeLocked(true)`). It is
called from `servers.go:471` inside the `serverEntry` builder that serves the API/inventory read path. Making
this id the fleet's identity key (§8.4) turns a read into a write-before-read that must never return "" —
under concurrent first-boot reads two callers can both observe `Local.ID == ""`. Fix: mint at store open, and
make `localID()` a pure read with an explicit error when unset.

---

## 8a. Disclosure — artefact collision on the target path

**Stated because a review that hides its own provenance is worth less than its findings.** The target path
`/opt/data/tmp/probe123/P31/P31-04_REVIEW.md` was already occupied when this review wrote to it: a sibling
dispatch (`api_1796151299_6f39f644`, recorded in `/opt/data/tmp/probe123/P31/resp_reviewer.json`) had written
its own P31-04 gate review there first. My write replaced it. **Its content is preserved verbatim at
`/opt/data/tmp/probe123/P31/P31-04_REVIEW.sibling-api_1796151299_6f39f644.md` (7,166 B, sha256 `3d1fc94c…`),
and nothing in it was discarded unread** — I read it in full and, where it found something I had missed, the
finding is now in this artefact under my own verification:

| Sibling finding | My independent verification | Disposition |
|---|---|---|
| F6: `main.go:204` passes `""`, so `server-<hostname>` is the production default, not an edge case | `cmd/probe-server/main.go:204` `srv.SetServerIdentity("", *serverName)`; `uplink.go:129-134` | folded into N1/N6 — confirmed |
| §8.4 keys differ from the peer registry's key | `servers.go:639`; `forward_uplink.go:271`; `forward_policy.go:336-341` | **N6** — confirmed, and worse than stated (three spaces) |
| `localID()` mutates from a read path | `servers.go:373-383` vs call at `:471` | **N7** — confirmed |
| P31-01's 8 kernel anchors hold at HEAD | `sha256sum` on all 8 at `198fd0b`: all 8 identical | **E3 confirmed**, ledger row 21 |

**Where I do not adopt the sibling's ruling**, on this review's own evidence: it resolves §0.2 vs §10 by
striking §10 and ordering **U06 before U07** (blind relay before L2 handshake). §0.2's text says the opposite
— "*Same release, 07 first*" (§10.1) and "*P31-07 is not an enhancement to P31-06; it is a prerequisite*"
(§0.2). Both readings are defensible against a self-contradicting document, which is why N-ordering above
treats the §0.2/§10 conflict as a document defect requiring the architect to state **one** rule rather than
a reviewer picking a winner by fiat. My B1 stands either way: whichever unit ships first, the route header
still has no specified producer.

---

## 9. What is genuinely strong (stated because it is true, not as balance)

- §0.2's prerequisite ruling is **correct and important** — it is the one thing that would have broken the
  fleet silently if the owner had been told 06 and 07 were independent. Verified at ten sites (§3 above).
- §8.3's one-code-on-the-wire / five-reasons-in-the-log is the right answer to F4 and the codebase already
  has the audit plumbing (`auditPeer`) to carry it.
- §7.2c's refusal to merge peer revocations into the local deny-list (E9) is the security-critical call in
  the whole revocation design and it is stated as an invariant, not a suggestion.
- §7.2 point 4 — ids never reused, so permanent deny entries cannot go stale — is a real justification for
  the mint scheme, and it is the reason B2(b) is worth fixing rather than papering over.

## 10. Evidence ledger

E1 = observed directly at `198fd0b` · E2 = re-derived by me · E3 = executed tool output · E4 = unverified
claim · E5 = document assertion I did not verify.

| # | Claim | Evidence | Class |
|---|---|---|---|
| 1 | Fleet key `sha256(token)`, AAD nil | `e2e.go:33-34`, `:53`, `:70` (git show HEAD) | E1 |
| 2 | Relay hop decrypts then parses then registers then routes | `relay_ws.go:450,451,472,478,493-495,500,518,521,534,573` | E1 |
| 3 | Blind relay is a prerequisite for per-agent keys | same sites + `:461-466` refusal path | E2 |
| 4 | `IsAgentRevoked` has one production call site | `git grep HEAD` → `server_ws.go:275` only | E2 |
| 5 | Relay path registers with no deny check; `:500` is a rate limiter | `relay_ws.go:500`; `forward_policy.go:693-714` | E1 |
| 6 | Deny set is a bare-name map lookup | `enrollment.go:406-412`; id rewrite `relay_ws.go:495` | E1 |
| 7 | Revoke closes no socket | `enrollment.go:737-755` | E1 |
| 8 | Tokenless server admits all | `server_mode.go:86`; `server_token.go:119-123` | E1 |
| 9 | Tokens compared with `==` | `server_token.go:124-140` | E1 |
| 10 | Config precedence can override server+token | `config_path.go:58-103` | E1 |
| 11 | F6: two different server ids coexist | `uplink.go:133` vs `servers.go:378` | E1 |
| 12 | `peer_hello.id` is a persisted peer key | `servers.go:202-215`; `relay_identity.go` bind | E1 |
| 13 | Registration parse is the agent's first frame, not `relay_register` | `relay_ws.go:245-249` (relay_register) vs `:478` (agent) | E1 |
| 14 | `crypto/hkdf` + `crypto/ecdh` build and agree at `go 1.22`, **but `go vet` refuses at that directive** | 4-cell cold-cache matrix: build 0 · run `agree=true shared=32` · **vet FAIL `hkdf.Key requires go1.24 or later (module is go1.22)`** · vet clean at `go 1.24` | E3 |
| 15 | Tree builds and vets clean at HEAD | `go build ./...` 0; `go vet ./internal/server` 0 | E3 |
| 16 | P31-02's 12/12 spike checks reproduce | `bash verify_p31_02.sh` → ALL AD-HOC CHECKS PASSED | E3 |
| 17 | §6.2's route has no specified producer | P31-03 §4 line 142 vs §6.2; tree: `relay.go:787-796` | E2 |
| 18 | §5.1 reuses `isValidToken` as the new front door | P31-03 §5.1 frame 0 | E1 (doc) |
| 19 | Both hosts on v1.20.5 | P31-03 §9 asserts it; P31-01:188 could only confirm OVH | E4 |
| 20 | Full `internal/server` suite | **NOT RUN** — no claim in the three documents depends on the current suite's state; a ~300 s re-derivation would be M3 spend behind an M2 claim | — |
| 21 | All 8 kernel anchors P31-01 quotes match HEAD | `sha256sum` on all 8 files at `198fd0b` — 8/8 identical (`e2e.go` 84b539d0…, `relay_ws.go` 1a550c21…) | E3 |
| 22 | Three id spaces coexist (§8.4's fix is incomplete) | `servers.go:378` (`srv-`), `forward_policy.go:336-341` (`fwd-`), `:315-324` (`server-`), registry key `servers.go:639` | E1 |
| 23 | `localID()` mints+persists from a read path | `servers.go:373-383` under `Lock()`; called at `:471` | E1 |

**Not checked, stated rather than implied:** the full `internal/server` suite; Radxa's live flags/image (no
route from this session, same limit P31-01 recorded); the relay UI's dependence on per-relay inventory
(§7 hostile #5). No packet capture was taken. Every behavioural statement about the *proposed* design is
necessarily a reading of the design, not an execution of it — the design does not exist as code yet, which is
the largest single limit of this review and the reason the verdict is FIX-FIRST rather than PASS.

reviewed_by=reviewer
verdict=FIX-FIRST
verdict_sha_of_head=198fd0b170e312cdeaf6aea7f070eabd0dbe00c5
blocking=5 (B1 route producer, B2 revocation identity/canonicalisation, B3 tokenless server, B4 non-constant-time compare, B5 config precedence) · non-blocking=10
