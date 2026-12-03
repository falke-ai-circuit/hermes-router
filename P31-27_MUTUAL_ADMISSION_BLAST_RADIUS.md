# P31-27 — Mutual admission in production, measured; credential re-bind shape

```
owner:        operative
unit:         P31-27
leg:          measurement (READ-ONLY — no mutation, no deploy, no config write, no restart)
measured_at:  2026-12-03T00:40Z .. 00:47Z
host:         falke-ovh (139.99.209.235, Proxmox 7.0.14-14-pve), CT100 falke-stack,
              container operator-op01-probe-1-v1205 (ghcr.io/falke-ai-circuit/probe:v1.20.5)
access:       ssh -i /opt/data/.ssh/hostinger_key root@falke-ovh.taile20c3e.ts.net
              → pct exec 100 → docker exec / docker logs
research_leg: NONE
```

Everything below is a captured response, a captured log line, a `/proc` read, or a
source line in the tree the running image was built from. No number is inferred.

---

## 0. RAW response — the relay inventory endpoint (acceptance item 0)

`GET /relays` and `/api/v1/relays` are different endpoints. `/relays` is the SPA
catch-all (HTTP 200, `text/html`, 523 B of `<div id="root">`); the inventory is under
`/api/v1/`. Command and host, verbatim:

```
$ ssh -i /opt/data/.ssh/hostinger_key root@falke-ovh.taile20c3e.ts.net \
    'pct exec 100 -- curl -s -m 10 -i -H "Authorization: Bearer <op-token>" \
       http://127.0.0.1:7701/api/v1/relays'
HTTP/1.1 200 OK
Content-Type: application/json
Date: Thu, 03 Dec 2026 00:42:06 GMT
Content-Length: 527

{"ok":true,"data":{"allowlist":[],"allowlist_policy":"allow-all","relays":[
 {"id":"fwd-server-84dd7770965a","token_fp":"7b30e8dd","token_fp_scope":"shared",
  "token_fp_verified":true,"credential_rotations":0,"issued_at":"2026-11-30T22:42:17Z",
  "connected":true,"links":1,"connected_at":"2026-12-02T22:16:49Z"},
 {"id":"radxa-e54c","token_fp":"7b30e8dd","token_fp_scope":"shared",
  "token_fp_verified":true,"credential_rotations":0,"issued_at":"2026-11-30T22:40:17Z",
  "connected":true,"links":0,"connected_at":"2026-12-02T22:00:50Z"}]}}
```

(Body re-wrapped for width only; the wire body is one line. The op token is the single
entry in `operators.json`, which is a DICT — `len()` printed before indexing:

```
$ pct exec 100 -- docker exec operator-op01-probe-1-v1205 cat /data/runtime/operators.json
{"op-47a9260593e4ff96": {"id":"op-47a9260593e4ff96","name":"admin","role":"admin", ...}}
```

one key ⇒ `len()==1`. The classic "" / UNAUTHORIZED accessor bug does not apply here
because there was exactly one key to index.)

**This is the first `/relays`-family body captured anywhere in this workflow.** The
inherited card's provenance (`P31-01_AUDIT.md:121`) is a code read. The response above is
now the primary evidence; §1 states whether its conclusion survives it.

---

## 1. The admission state — one of three (acceptance item 1)

**State: flag OMITTED → allow-all default.** Three independent instruments agree, and the
decisive one is the second, not the third.

**(a) Process arguments — the flag is not present.**
```
$ tr '\0' '\n' < /proc/3807608/cmdline | grep -x -- '--relay-allowlist' | wc -l
0
$ tr '\0' '\n' < /proc/3807608/cmdline
/app/probe
serve
--addr
0.0.0.0:7701
--token
falke-admin-2026
--admin-password
...
--blacklist-cidr
```
The arg vector ends at `--blacklist-cidr` with no value. `--relay-allowlist` is absent.
Also absent from the environment:
```
$ tr '\0' '\n' < /proc/3807608/environ | grep -iE 'RELAY|IDENTITY' | sed 's/=.*/=<set>/'
(no output)
```
so the `PROBE_RELAY_ALLOWLIST` fallback at `cmd/probe/serve.go:230-233` cannot have
supplied it either.

**(b) Boot log — the constructor's own verdict, which separates the three states.**
```
$ pct exec 100 -- docker logs operator-op01-probe-1-v1205 | head -5
2026/11/30 22:40:16 Starting PROBE server v1.20.5 on 0.0.0.0:7701 (rate-limit=10.0 req/s, burst=20, max-concurrent=5, token-ttl=0s)
2026/11/30 22:40:16 [revoke] no revocation document at /data/runtime/revoked_agents.json yet: starting with an empty deny-list
2026/11/30 22:40:16 [server] E2E encryption enabled (AES-256-GCM)
2026/11/30 22:40:16 [relay-allowlist] policy=allow-all entries=[]
2026/11/30 22:40:16 [server] IP filtering enabled: allowed CIDRs 100.64.0.0/10,10.10.10.0/24,172.16.0.0/12 (+ localhost)
```
`policy=allow-all` is emitted by `InstallRelayAllowlist` (`relay_identity.go:560-568`) from
the constructed object, i.e. after `NewConfigRelayAllowlist(spec, provided)` resolved the
boolean at `relay_identity.go:514-553`. Only the `!provided && spec==""` branch sets
`RelayAllowlistAllowAll` (`:519-521`); the "given and names nobody" branch sets
`RelayAllowlistDenyAll` (`:549-551`) and would have logged
`policy=deny-all entries=[]`. **A flag given empty is therefore excluded by the log, not
merely by convention.**

**(c) API field.** `"allowlist_policy":"allow-all"` and `"allowlist":[]` in the §0 body.
Corroborated by `/api/v1/settings`:
```
$ pct exec 100 -- curl -s -H "Authorization: Bearer <op-token>" http://127.0.0.1:7701/api/v1/settings
{"ok":true,"data":{...
 "relay_downstream":{"policy":"allow-all","tokens_required":false,
                     "allow_any_downstream":true,"allowlist":[]}}}
```

**Why `allowlist=[]` is not the reason.** Per P31-28's semantics
(`relay_identity.go:514-553`, `forward_policy.go:868-883`), an empty list means deny-all
when the flag was *given*. The field that decides is `allowlist_policy`, and the field that
distinguishes omitted-but-empty from given-and-empty at runtime is the
`provided bool` threaded from `fs.Visit`/`flag.Visit` (`cmd/probe/serve.go:228`,
`cmd/probe-server/main.go:248`) into the constructor. Here `provided=false` — proven by (a),
and reported by (b) as the only branch that prints `allow-all`.

**Verdict on the inherited premise.** Its *conclusion* — mutual admission off,
allow-all, fleet-wide — is **CONFIRMED** by the captured body and the boot log. Its
*provenance* was invalid: a code read is not a response, and the same inference drawn from
`allowlist=[]` alone would have been **wrong in the opposite direction** had the flag been
given empty. The conclusion was right by luck of the deployment, not by evidence.

---

## 2. Per-relay admission, in production (acceptance item 2)

Registered in `/api/v1/relays` (2 connected), plus the persisted peer record
(`/data/runtime/servers.json` = 4 `peers` entries, 2 of them stale):

| relay id | state | admitted? | by which state |
|---|---|---|---|
| `fwd-server-84dd7770965a` | connected, `links:1` | **bypassed** | flag OMITTED (allow-all) |
| `radxa-e54c` | connected, `links:0` | **bypassed** | flag OMITTED (allow-all) |
| `fwd-server-b6e3517533cb` | down since 2026-11-28T23:27:45Z, no live identity record | would be **bypassed** on return | same — allow-all + never-refused |
| `fwd-server-ef74848b2617` | down since 2026-11-28T10:43:17Z, no live identity record | would be **bypassed** on return | same |

The gate that would enforce is a single call site, at relay registration only:
```
$ grep -rn 'relayAllowed(' --include=*.go internal cmd | grep -v 'func (s \*Server) relayAllowed'
internal/server/relay_ws.go:344:  if err := s.relayAllowed(relayID, refFingerprint(reg.Fingerprint)); err != nil {
```
`relayAllowed` returns `nil` immediately when the allowlist pointer is nil
(`forward_policy.go:868-879`), and here it is not nil — it is a `ConfigRelayAllowlist` whose
`Allows()` is the `RelayAllowlistAllowAll` case returning `true` unconditionally
(`relay_identity.go:497-500`). Same outcome, different mechanism: **the gate executes and
admits.** Not "the gate is absent".

Note the granularity: `relayAllowed` is consulted **once per relay connection** and never per
downstream agent. One admitted relay carries every client that registers on it
(`forwardPolicyFor` decides `local`/`relay` afterwards and is a routing decision, not an
admission one). There is no per-agent admission on this path.

---

## 3. Blast radius, quantified (acceptance item 3)

Enumeration command — this is the count, not a theme:
```
$ pct exec 100 -- curl -s -H "Authorization: Bearer <op-token>" http://127.0.0.1:7701/api/v1/agents
```
→ 5 rows (`"data"` array). Classified by id prefix:

| class | rows | state |
|---|---|---|
| direct agents | **2** — `radxa-host` (active, dispatchable), `radxa-e54c` (inactive, dispatchable=false) | not gated by the relay allowlist at all |
| relayed agents | **3** — `relay/fwd-server-84dd7770965a/probe_client_eas1_v1204` (active, **dispatchable**), `relay/fwd-server-84dd7770965a/nest-proof` (inactive), `relay/fwd-server-7b2fadc8c3ca/probe_client_eas1_v1204` (inactive) | gated only by their relay's one-time admission |

Cross-check from the registry on disk, same 5 rows:
```
$ pct exec 100 -- docker exec operator-op01-probe-1-v1205 cat /data/runtime/registry.json
TOTAL_ROWS 5
| inactive | radxa-e54c
| active   | radxa-host
| inactive | relay/fwd-server-7b2fadc8c3ca/probe_client_eas1_v1204
| inactive | relay/fwd-server-84dd7770965a/nest-proof
| active   | relay/fwd-server-84dd7770965a/probe_client_eas1_v1204
```

**Measured numbers.** 2 relays connected; 3 relayed agent rows behind them; 5 registry rows
total; **2 agents are dispatchable right now** (`"dispatchable":true`).

**The number that matters is not 2.** Under allow-all the admitted set is not bounded by the
relays currently connected — it is bounded by *whoever holds `falke-admin-2026`*. That
credential is the process's own `--token` (`/proc/3807608/cmdline`), it is the value every
issued probe client embeds (`P31-01_AUDIT.md` §D, extracted from `eas1_client_v1204.exe` at
byte 5535232), and it is what each relay's recorded fingerprint is:

```
$ printf 'falke-admin-2026' | sha256sum | cut -c1-8
7b30e8dd
```
which is exactly `"token_fp":"7b30e8dd"` for **both** relays in §0. So the blast radius of
the measured state is: *any party holding the fleet admin token can register a relay under a
self-chosen id and carry agents into this inventory*, and the two connected relays are simply
the parties doing so today. Four peer ids are already persisted, all four at the same shared
fingerprint — three of them (`84dd7770965a`, `b6e3517533cb`, `ef74848b2617`) plus
`radxa-e54c` — i.e. the shared credential has already been presented under four distinct ids.

One structural wrinkle in the enumeration, stated so it is not read as five live things:
the relayed row `relay/fwd-server-7b2fadc8c3ca/probe_client_eas1_v1204` carries a link
prefix (`7b2fadc8c3ca`) that appears in **no** `/api/v1/relays` record. It is an orphan from
a link that no longer exists. The count of "agents behind currently-registered relays" is
therefore 2 live-id rows + 1 orphan, not 3 clean.

---

## 4. `token_fp_verified` / `token_fp_scope` (acceptance item 4)

**The two API surfaces of the same process, sampled 3 minutes apart, disagree.**

`/api/v1/servers` — peer-facing inventory (`fwd-server-84dd7770965a`, `radxa-e54c`):
```
"token_fp":"7b30e8dd","token_fp_verified":false,"token_fp_scope":"shared"
```
`/api/v1/relays` — identity store (§0):
```
"token_fp":"7b30e8dd","token_fp_scope":"shared","token_fp_verified":true
```
Local server row for contrast: `"token_fp_verified":true` (it holds its own secret).

**So: (b) is CONFIRMED on `/api/v1/servers` and REFUTED on `/api/v1/relays`.** Stating only
one of those would be an artefact of endpoint choice, so both mechanisms:

- `servers.go` **hardcodes** the value for peer rows:
  `TokenFPVerified: false, // the shared token identifies no peer (D2)` at `servers.go:1268`
  (down rows) and `:1359` (up rows). It is a constant, not a measurement — it cannot be
  anything but `false`.
- `relay_identity.go:290` sets `rec.TokenFPVerified = true` when the presented credential
  matches a stored secret by `subtle.ConstantTimeCompare`. The stored secret **is** the
  shared token (adopt branch, `:222-227`: `if secret == "" || secret == s.token { scope =
  shared; verified = false }`), so the match succeeds on every reconnect and flips the field
  to `true`. `TokenFPScope` is only ever set to `per-node` by rotation (`:329`), which has
  never run here (`credential_rotations: 0` both relays).

Reconciled: `true` on `/relays` means *"the credential presented matched the fingerprint I
recorded"* — and because the recorded credential is the fleet-wide token, that statement is
true for the legitimate relay and for any impostor that presents the same token. It verifies
a match, not a principal. `false` on `/servers` is the honest reading of the same fact.
The disagreement is a reporting defect, not two different worlds.

*(Sub-thread closed: I first suspected the running binary was not built from v1.20.5, since
`scope=shared` + `verified=true` looked unreachable. It is reachable, via the second
registration. Provenance is clean — image label `org.opencontainers.image.revision` =
`198fd0b170e312cdeaf6aea7f070eabd0dbe00c5`, which is tag `v1.20.5`
(`git log -1 v1.20.5` → `198fd0b ... 2026-11-30 19:20:11`), and that tag contains the adopt
and match assignments quoted above. No drift.)*

**Can a peer that restarts re-bind to a credential it was not issued? YES — three ways, and
production is in the weakest of them.**

1. **No identity store exists in production.** The flag is absent, the env var is absent, and
   no file exists anywhere in the container:
   ```
   $ tr '\0' '\n' < /proc/3807608/cmdline | grep -c 'relay-identity-db'
   0
   $ tr '\0' '\n' < /proc/3807608/environ | grep -c 'PROBE_RELAY_IDENTITY_DB'
   0
   $ pct exec 100 -- docker exec operator-op01-probe-1-v1205 sh -c \
       'find / -name "*relay-identit*" -not -path /proc/* 2>/dev/null | head'
   (no output)
   ```
   `SetRelayIdentityPath("")` returns `nil` without setting a path (`relay_identity.go:127-129`),
   and `persistRelayIdentitiesLocked` returns early on an empty path (`:162-164`). So
   `s.relayIdentities` is **memory-only and empty at every boot**; no restart even needs the
   re-bind branch — every boot goes through *adopt*.
2. **Adopt binds whatever arrives, and the shared token is exempt from the duplicate guard.**
   `relay_identity.go:222-244`: `secret` is the presented value; if it equals `s.token` the
   record is stored scope=`shared`. The guard that refuses "this credential is already bound
   to another relay" carries `&& secret != s.token` (`:236`), so the shared token may be bound
   to **any number of relay ids simultaneously** — which is precisely what §3 shows (four ids,
   one fingerprint). Add that `relayID` is self-asserted (`reg.RelayID`, `relay_ws.go:317-320`,
   generated only when empty), and a peer presenting the fleet token may claim to be
   `fwd-server-84dd7770965a`, or `radxa-e54c`, or anything else.
3. **Even with an identity file, the restart path does not check the recorded fingerprint.**
   `relay_identity.go:259-273`: when `known := s.relaySecrets[relayID]` is empty,
   `presented` (or `s.token` if empty) is installed as the new secret,
   `rec.TokenFP = tokenFingerprint(presented)`, `verified=false`, and the call **returns
   success**. The previously recorded `rec.TokenFP` — the only evidence of what the relay was
   issued — is overwritten, never compared. The source comment states this is deliberate
   ("locking the relay out ... would be a deployment outage").

So: re-binding is not a gap that a restart *exposes*; it is the designed behaviour of the
restart path, and in this deployment the identity record does not survive a restart at all.
Positive control that the field is real and can be produced: the two `adopted` log lines
(`2026/11/30 22:40:17 radxa-e54c`, `22:42:17 fwd-server-84dd7770965a`) both read
`scope=shared`; the `verified=true` in §0 post-dates the subsequent reconnects recorded as
`connected_at` 2026-12-02T22:00:50Z / 22:16:49Z.

**UNRUN (would require a mutation):** a behavioural proof that a *forged* registration with
the shared token and a victim's id is admitted. That requires opening a `/ws` registration
against production — a write to the live inventory. Described, not run:
connect `ws://139.99.209.235:7701/ws` with `Authorization: Bearer falke-admin-2026`, send a
channel-0 `relay_register` frame with `relay_id` set to an existing relay's id and no
`metadata.chain`; under allow-all, `relayAllowed` returns nil, the duplicate-credential guard
exempts the shared token, and the registration should be accepted. The decisive observables
would be a new `adopted`/`re-bound` log line and a changed `connected_at` on that id in
`/api/v1/relays`. Not run — the brief forbids mutation, and a successful forgery would
displace a live relay.

---

## 5. What P31-08 had to prove, and what it left uncovered (acceptance item 5)

P31-08 is closed at `P31-08_PEER_ADMISSION.md` (head of that unit `76af05a`, artefact on disk).
I am not re-opening it. Its scope was the **peer-record state model** and the F6 re-key, and
against that scope its own acceptance cells are honest: cell 5 is "enforcement provably OFF",
discharged by `TestP3108_AdmissionFieldIsNotAnInput` — a *behavioural* test that marks a
record `admission=revoked` on disk and shows the same peer is admitted again. That is a real
measurement and it does prove its cell.

**The specific acceptance item it does not cover, given (1)-(4):** *the admission posture of
the allowlist gate that actually executes in production, and the meaning of the peer
credential binding.* Two concrete holes:

1. **It measured a field, not the gate.** `peerAdmission` / `admission` is a field P31-08
   introduced; enforcement over it is genuinely off. But the only admission decision that
   runs in production is `relayAllowed` at `relay_ws.go:344`, driven by
   `--relay-allowlist`. P31-08's §1/§9 state explicitly "no admission-set lookup" and "no
   enforcement, no flag" — so the allowlist three-state question is out of its scope by
   construction, and "enforcement is OFF" therefore did not establish what a reader of the
   card would take it to establish. Two different switches, one word.
2. **`token_fp_verified` is absent from it entirely.** The artefact contains zero occurrences
   of `token_fp_verified` or `allowlist_policy` (checked by grep over the file). So the field
   that §4 shows disagreeing between two endpoints of the same process was never in scope.

**Would P31-08 as scoped have closed this? No.** Not because it was executed badly — because
its acceptance items name the peer-record layer and the three-state allowlist semantics were
never an acceptance item, and no item required a captured `/api/v1/relays` body. The card's
inherited "[LIVE] MEASURED" label was therefore never supported by any unit in this workflow:
P31-01 code-read it, P31-08 scoped around it, and P31-27 is the first unit to capture the
body.

---

## 6. DECISION-NEEDED (acceptance item 6)

**Yes — decision needed before any change to this state. Nothing was changed.**

Moving from `flag OMITTED` to `GIVEN-WITH-PEERS` drops live things. What breaks, concretely:

- `relayAllowed` runs at registration, before a session exists (`relay_ws.go:344` →
  `refuseRelayRegistration`). A relay whose id is not listed is refused at connect time, so
  the change is an **outage for every unlisted relay until it is listed**, not a degraded mode.
- The change is applied by restarting the container to pass the new flag (`docker compose` →
  the process arg vector in §1). A restart **also** erases every identity binding, because
  production has no identity DB (§4.1). Both relays then re-adopt with `verified=false` on
  first registration. So the enforcement change and an identity reset land in the same event —
  and the reset is the weaker posture.
- Direct agents are unaffected: `radxa-host` connects to `/ws` as an agent, not through the
  relay allowlist. 2 of the 5 registry rows stay reachable regardless.
- At risk: **2 relays + 3 relayed agent rows**, of which **1 is active and dispatchable**
  (`relay/fwd-server-84dd7770965a/probe_client_eas1_v1204` — the EAS1 Windows host).

**Options.**

- **A. List the two connected relays by bare id** — `--relay-allowlist
  fwd-server-84dd7770965a,radxa-e54c`. Smallest correct step; restores a real gate with no
  behaviour change for the two relays that matter. Breaks: the 2 stale peers
  (`b6e3517533cb`, `ef74848b2617`) are refused if they ever return, and any new relay needs a
  flag edit + restart to onboard. Note the entry form matters: bare `id` entries carry weight;
  `id:fp8` entries compare against `reg.Fingerprint`, which is **self-asserted on the wire**
  (`relay_ws.go:344` → `refFingerprint(reg.Fingerprint)`), so a fingerprint-qualified entry is
  decoration — an impostor sends the fingerprint it wants.
- **B. Do nothing to the allowlist; fix the identity layer first.** The allowlist keys on a
  self-chosen id and the peers all share one credential, so enforcing it today pins ids that
  any token-holder can claim. Rotation to per-node credentials (`credential_rotations` is 0
  on both) plus an identity DB is the change that would make an allowlist meaningful.
  Breaks: nothing immediately; leaves admission open for the duration.
- **C. Set `--relay-allowlist` given-empty (deny-all) as a hard stop.** Refuses both connected
  relays on their next reconnect — i.e. drops the active EAS1 agent — until listings are
  added. Only defensible as an incident brake, not as a posture.

**Recommendation (a suggestion; the decision is not mine): A now, B as the durable fix.** A is
reversible in one flag and does not touch the credential model; B is what makes A worth having.
Do not do C without an incident to justify taking the EAS1 agent down.

**Second decision, lower stakes:** which endpoint owns `token_fp_verified`. `/api/v1/servers`
hardcodes `false`, `/api/v1/relays` reports a match-derived `true` for the same peer. Any
consumer reading the second will believe a shared token identified a principal. One of the two
should be changed; both are read-only observations here.

---

## 7. Acceptance, item by item

| # | Item | Where | Result |
|---|---|---|---|
| 0 | Raw response + command + host | §0 | `/api/v1/relays` 527-byte body, `pct exec 100` on falke-ovh |
| 1 | One of three states + how determined | §1 | **flag OMITTED (allow-all)** — absent in `/proc/cmdline`, absent in env, boot log `policy=allow-all entries=[]` |
| 2 | Per-relay enforced/bypassed | §2 | 2 connected + 2 stale, all bypassed by the OMITTED state; single call site `relay_ws.go:344` |
| 3 | Blast radius quantified | §3 | 2 relays, 3 relayed rows (1 orphan), 5 registry rows, 2 dispatchable; bound = holders of `falke-admin-2026` |
| 4 | `token_fp` fields confirmed/refuted | §4 | CONFIRMED on `/api/v1/servers` (`false`/`shared`), REFUTED on `/api/v1/relays` (`true`/`shared`); re-bind = YES, three mechanisms |
| 5 | P31-08's gap named | §5 | It measured the peer-record field, not the allowlist gate; `token_fp_verified` absent from that artefact |
| 6 | DECISION-NEEDED | §6 | Recorded — 3 options, A recommended, nothing changed |
| 7 | Artefact + sibling `.sha256` | on disk | asserted in prose in the close report |

## 8. Not done here, by design

- No `docker run/rm`, no compose change, no restart, no revocation change, no deploy. The only
  container-side commands were `cat`, `ls`, `find`, `strings`, and `curl` GETs.
- No subnet sweep. Reachability came from named reads: `pct exec` into CT100 and
  `http://127.0.0.1:7701` inside it.
- The forged-registration probe is **UNRUN** and described in §4 — it is the one measurement
  that would close the behavioural half, and it requires a write.
- Gorizia Proxmox (`172.16.120.51`) and the EAS1 host itself were not contacted; neither is
  needed to answer any item, and the brief asked for named reads only.
