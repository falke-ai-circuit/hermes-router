# P31-110F — rotation must retire the fleet token as a principal

**Unit:** P31-110F (GATE P31-110G FIX-FIRST on P31-110)
**Repo:** `/opt/data/tmp/probe123/wt-p3001`, branch `p30-01/topology-identity`
**Base:** `47b6a38` (P31-108 release cut v1.20.7)
**Mode:** SURGEON — existing code, minimal diff
**Suite:** targeted cells only (package suite has known pre-existing reds; not run, per brief)

---

## 1. Deliverable

Three claims, each with a cell. All three were RED at `47b6a38` and are GREEN with the fix:

| # | Claim | Cell |
|---|-------|------|
| 1 | After rotating a node that was adopted under the fleet token, the fleet token is refused on that id | `TestP3110F_RotationRetiresFleetToken` |
| 2 | A record the fleet already holds (fleet fp sitting in `previous_token_fp`) does not re-admit the fleet token after a restart | `TestP3110F_PoisonedGraceOnDiskIsNotAGrace` |
| 3 | The grace expires — spent when the node presents the CURRENT credential, preserved while it still presents the previous one | `TestP3110F_GraceExpiresOnCurrentCredential` |

Plus the untouched regression: `TestP3154_RotationGraceSurvivesRestart` and
`TestP3154_PerNodePrincipalSurvivesRestart` still pass.

Files: `internal/server/p3110f_rotation_grace_test.go` (new, 355 lines),
`internal/server/relay_identity.go` (+58 / −4).

---

## 2. RED before the fix — exact output at `47b6a38`

Command (repo's pinned `GOCMD`; `env -u GOPATH` is the sanctioned form on this host — plain
`go test` dies inside `$GOROOT/src/runtime` with GOPATH==GOROOT redeclarations, which is an
invocation fault, not a cell result):

```
env -u GOPATH /opt/data/go/bin/go1.23.12 test ./internal/server/ -run '^TestP3110F_...$' -count=1 -v
```

Source reverted to `47b6a38`, test kept in the tree:

```
=== RUN   TestP3110F_RotationRetiresFleetToken
    p3110f_rotation_grace_test.go:279: p3110f-adopted-then-rotated: after rotation token_fp="1af7150e" previous_token_fp="4c5dc9b7" scope="per-node" rotations=1 (fleet fp "4c5dc9b7")
    p3110f_rotation_grace_test.go:285: grace value after rotating an adopt-under-the-fleet-token node: previous_token_fp="4c5dc9b7" (fleet fp "4c5dc9b7")
    p3110f_rotation_grace_test.go:296: rotated node + shared fleet token -> type="peer_hello" code="" closed=true reason=<nil>
    p3110f_rotation_grace_test.go:298: after rotation a holder of the SHARED fleet token was answered "peer_hello" on relay p3110f-adopted-then-rotated, want forward_refused — rotation must retire the fleet token as a principal on this node (previous_token_fp="4c5dc9b7" IS the fleet fingerprint)
--- FAIL: TestP3110F_RotationRetiresFleetToken (0.83s)
```

```
=== RUN   TestP3110F_PoisonedGraceOnDiskIsNotAGrace
    p3110f_rotation_grace_test.go:142: restarted over a poisoned grace (previous_token_fp==fleet) + fleet token -> type="peer_hello" code="" closed=true
    p3110f_rotation_grace_test.go:144: a fleet-token grace on disk admitted the SHARED fleet token after a restart: type="peer_hello" code="" — the rotate-time fix does not cover records the fleet already holds
--- FAIL: TestP3110F_PoisonedGraceOnDiskIsNotAGrace (1.62s)
```

```
=== RUN   TestP3110F_GraceExpiresOnCurrentCredential
    p3110f_rotation_grace_test.go:205: after a grace reconnect: token_fp="b38b3de6" previous="47470638"
    p3110f_rotation_grace_test.go:218: after presenting the CURRENT credential: token_fp="b38b3de6" previous="47470638"
    p3110f_rotation_grace_test.go:220: the grace was never spent: previous_token_fp="47470638" after the node reconnected with its current credential — an unexpiring grace is an open door on a node that never returns
--- FAIL: TestP3110F_GraceExpiresOnCurrentCredential (0.73s)
```

`peer_hello` is the confirmation: the registration was ACCEPTED. The node was reached with the
credential rotation was supposed to retire on it.

---

## 3. The fix — and which shape, and why

The brief named two acceptable shapes. **I implemented BOTH, because neither alone covers the
fleet**: (a) stops new poisoned records at the mint, (b) makes records the fleet ALREADY HOLDS
harmless. Choosing only (a) would leave every rotation performed before this unit — the records
on the live fleet — still admitting the fleet token after a bounce, because the restart branch
(`:281-291`) is the only admission path that consults `PreviousTokenFP` when `relaySecrets` is
empty. Choosing only (b) would leave the poisoned value written to disk and re-logged forever,
i.e. the door shut but the frame still standing around it.

Answering the brief's question — *which is preferred, the one that cannot be re-broken by a later
rotation* — **(a) is the primary**, because it removes the value from the record and from the
accepted list rather than teaching one admission branch to distrust it. Every admission path
(live list, restart fingerprint, `/ws` gate via `isPersistedPerNodeCredential`) reads the same
state, so retiring at the single write point fixes all of them at once and a future sixth caller
cannot reintroduce it. **(b) is the belt**: one predicate at the one branch that reads the field,
covering records minted before (a) existed.

### (a) at rotate — `relay_identity.go:394-421`

A pre-rotation secret equal to `s.token` is retired: no grace fingerprint, no list entry.

```go
previous := s.relaySecrets[relayID]
prev := ""
if len(previous) > 0 && subtle.ConstantTimeCompare([]byte(previous[0]), []byte(s.token)) != 1 {
        prev = tokenFingerprint(previous[0])
}
kept := make([]string, 0, len(previous)+1)
kept = append(kept, secret)
for _, old := range previous {
        if old == "" || subtle.ConstantTimeCompare([]byte(old), []byte(s.token)) == 1 {
                continue
        }
        kept = append(kept, old)
}
s.relaySecrets[relayID] = kept
```

Two carriers had to be pruned, not one: the fingerprint field **and** the credential list. The
live admit path is a constant-time loop over `known` (`:351-360`) — clearing `PreviousTokenFP`
alone would have left the live path open and only the restart path closed. Measured: the first
draft of this fix pruned the field only, and `TestP3110F_RotationRetiresFleetToken` failed on the
live branch with `peer_hello` while the record read `previous=""`.

### (b) at admit — `:284`

```go
matchesPrevious := rec.PreviousTokenFP != "" && fp == rec.PreviousTokenFP && fp != tokenFingerprint(s.token)
```

### Grace expiry (brief item 4) — done, event-based, no schema change

`:308` (restart branch) and `:354` (live branch): when the presented credential hashes to the
record's CURRENT `token_fp`, the grace is spent and `PreviousTokenFP` is cleared (and the list
narrowed to the current value). Trigger is the node's own proof of possession, so no clock field,
no new JSON key, no migration. A grace reconnect with the PREVIOUS credential does not clear it —
`TestP3110F_GraceExpiresOnCurrentCredential` asserts both directions.

Not done, deliberately: a wall-clock window after `RotatedAt` (the field exists and is already
persisted). That is an operational decision about how long a node may stay dark, it needs a
policy value in config rather than a constant, and it is a separate unit. The event-based expiry
removes the "never expires" property the brief named; the residual case — a node that rotated and
then NEVER reconnects with either credential — leaves the grace on the record, but that grace is
now never the fleet token, so it admits only a value that was already that node's own credential.

---

## 4. GREEN after the fix

```
=== RUN   TestP3110F_PoisonedGraceOnDiskIsNotAGrace
    p3110f_rotation_grace_test.go:142: restarted over a poisoned grace (previous_token_fp==fleet) + fleet token -> type="forward_refused" code="RELAY_CREDENTIAL_DENIED" closed=true
--- PASS: TestP3110F_PoisonedGraceOnDiskIsNotAGrace (0.16s)
=== RUN   TestP3110F_GraceExpiresOnCurrentCredential
    p3110f_rotation_grace_test.go:205: after a grace reconnect: token_fp="6bfb314c" previous="47470638"
    p3110f_rotation_grace_test.go:218: after presenting the CURRENT credential: token_fp="6bfb314c" previous=""
    p3110f_rotation_grace_test.go:239: retired credential after the grace was spent -> refused at the /ws gate: websocket: bad handshake
--- PASS: TestP3110F_GraceExpiresOnCurrentCredential (0.20s)
=== RUN   TestP3110F_RotationRetiresFleetToken
    p3110f_rotation_grace_test.go:279: p3110f-adopted-then-rotated: after rotation token_fp="deacd8e4" previous_token_fp="" scope="per-node" rotations=1 (fleet fp "4c5dc9b7")
    p3110f_rotation_grace_test.go:296: rotated node + shared fleet token -> type="forward_refused" code="RELAY_CREDENTIAL_DENIED" closed=true reason=RELAY_CREDENTIAL_DENIED: credential presented for relay p3110f-adopted-then-rotated does not match its bound identity (token_fp mismatch)
    p3110f_rotation_grace_test.go:312: record after the refused fleet token: token_fp="deacd8e4" previous="" scope="per-node" rotations=1
    p3110f_rotation_grace_test.go:337: p3110f-own-per-node-previous: rotated to "d31629a4" (minted len 48), previous="4667d39a" — a per-node node's own grace, not the fleet's
    p3110f_rotation_grace_test.go:350: p3110f-own-per-node-previous + shared fleet token -> type="forward_refused"
--- PASS: TestP3110F_RotationRetiresFleetToken (0.19s)
```

`grace value after rotating an adopt-under-the-fleet-token node: previous_token_fp=""` — the value
that admitted the fleet is no longer written.

### Legit grace intact (brief item 3) — `TestP3154_` full set, file NOT edited

```
=== RUN   TestP3154_PerNodePrincipalSurvivesRestart
    ... after restart, per-node record + shared fleet token -> type="forward_refused" code="RELAY_CREDENTIAL_DENIED" closed=true
    ... after restart, own credential -> session token_fp="8620627a" (own "8620627a", fleet "4c5dc9b7")
    ... cross-id: p3154-other-node presenting p3154-pernode-node's credential -> type="forward_refused" code="RELAY_CREDENTIAL_DENIED" closed=true
--- PASS: TestP3154_PerNodePrincipalSurvivesRestart (5.32s)
=== RUN   TestP3154_RotationGraceSurvivesRestart
    ... after restart, rotation-grace credential (fp "0039b8fd") -> session token_fp="92af93cf" (record "92af93cf")
    ... record after grace re-verification: token_fp="92af93cf" previous="0039b8fd" scope="per-node" verified=true
--- PASS: TestP3154_RotationGraceSurvivesRestart (5.23s)
PASS
ok      github.com/falke-ai-circuit/probe/internal/server       11.120s
```

The restart grace cell still shows `previous="0039b8fd"` after its grace reconnect — the expiry
deliberately does not fire on a previous-credential reconnect. That is the cell the brief said
must not be weakened, and it is not: a node presenting its OWN previous per-node credential is
still admitted, in both the live and restart branches.

### Adjacent identity cells (no widening)

`TestP3142_PrincipalFollowsCredentialNotFrame`, `TestP3142_OriginlessFrameBehavesAsBefore`,
`TestP3142_UplinkArrivalHasNoInventedPrincipal`, `TestP3153_PerNodeCredentialsYieldDistinctPersistedPrincipals`,
`TestP3153_SharedTokenIsRefusedLiveAndAfterRestart`, `TestP2107_FingerprintsOnlyOnDiskAndInResponses`,
`TestP2107_AllowlistPolicies`, `TestP2107_InstalledAllowlistRefusesAndAdmits` — all PASS
(asserted_by still the per-link fingerprint, fleet token still refused on per-node records,
fresh ids on the shared token still record `scope=shared`).

`go vet ./internal/server/` → rc=0. `gofmt -l` on both files → clean.

---

## 5. No broader change

```
$ git diff --stat
 internal/server/relay_identity.go | 62 ++++++++++++++++++++++++++++++++++++---
 1 file changed, 58 insertions(+), 4 deletions(-)

$ git status --porcelain
 M internal/server/relay_identity.go
?? internal/server/p3110f_rotation_grace_test.go
```

`relay_ws.go` NOT touched — the fix genuinely did not need the frame path. Nothing outside the
identity/grace path: no posture default flipped (`--uplink-sec`, `--agent-sec`, `--allowed-cidr`
untouched), no container touched, no credential rotated on Hetzner/OVH,
`/opt/data/plugins/hermes_router` not opened.

Note one thing the diff does NOT change and the brief should be told: `TestP3110F_GraceExpires…`
observes that a fully retired credential is refused at the `/ws` GATE (401, `bad handshake`)
rather than by a `forward_refused` frame — because with the grace cleared, the value matches no
per-node record's fingerprint, so `isPersistedPerNodeCredential` refuses before the register
handler runs. That is correct and strictly cheaper, but it means the operator sees a 401 in the
log, not a named `RELAY_CREDENTIAL_DENIED` frame, for the "rotation complete, old credential
retired" case. Worth a line in the operator docs when P31-47 arms; it is not a defect.

---

## 6. Findings for other units

1. **`TestP2107_RotationReformsOneNodeOnly` is red at baseline, for a reason unrelated to this
   unit.** Six consecutive runs at `47b6a38` (fix reverted) never reached the rotation: the cell
   fails its own preconditions. Two distinct causes observed:
   - `p2107_relayidentity_test.go:336: dial downstream agent-a: ... connection refused` — the
     downstream listener is not up when the cell dials it.
   - `FORWARD_DUPLICATE_HOST_UPLINK: one uplink per host: host_id "6f686fd8394e" already holds the
     live uplink "relay-a"` — the cell's two relays (`relay-a`, `relay-b`) both register with the
     same default `host_id`, so the second is refused and the "both relays registered" wait times
     out. This is the duplicate-uplink rule working; the FIXTURE is what is wrong.
   One run in a combined `-run` batch reached the 45 s reconnect wait. Because that one run got
   past rotation, it was checked rather than dismissed: the deliverable the reconnect push needs
   is intact — `RotateRelay` still pushes `credential_rotate`, `relay.setToken` still installs it,
   and `TestP3110F_GraceExpiresOnCurrentCredential` reconnects with a minted credential and is
   admitted. The cell needs `HostID` set per relay in its fixture; it cannot certify rotation on
   this host until then. **Not fixed here — out of scope, and it would be a second unit.**
2. **The unexpiring grace also made every rotation accumulate credentials.** `relaySecrets[id]`
   was `append([]string{secret}, old...)` with no prune, so N rotations left N accepted values.
   The (a) prune plus the expiry clear now bound it at two entries (current + one grace), and at
   one once the node reconnects. Same defect family, no separate unit needed.

---

## 7. Relationship to P31-47

P31-47's removal route assumes "the fleet token no longer works on this id" is true. It now is,
by measurement: `previous_token_fp=""` after rotating a fleet-adopted node, and the presented
fleet token answered `forward_refused / RELAY_CREDENTIAL_DENIED` with the record unchanged. The
statement also holds for records the fleet already holds (`TestP3110F_PoisonedGraceOnDiskIsNotAGrace`),
which is the half a rotate-time-only fix would have left false. P31-47 may cite this unit.

---

## Close header

**Commit:** `e4caa865c3cb2064a7ef5472a6082989f00a9ff3`
reviewed_by: reviewer (P31-110FG, independent gate — verdict transcribed here, not authored by the parent)
verdict: PASS
verdict_sha_of_head: e4caa865c3cb2064a7ef5472a6082989f00a9ff3
text repaired at close: "367 lines" -> 355 (gate A5.1, `git show e4caa86:...| wc -l` = 355); §5 quotes a pre-commit snapshot — the committed diff at `e4caa86` is 2 files, +413/-4, test tracked. Parent also cleared the worktree index hazard the gate flagged as A5.3 (my own revert/restore had staged the base blob; `git reset --` restored worktree==HEAD==d3fd5e9f, porcelain 0).
open item: A1 — 7726 has not restarted since its 15:31:02 rotation, so its pre-fix in-memory list still holds the fleet token; claim 1 must not be asserted on that host until the rollout restart is observed and re-measured.
