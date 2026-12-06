# P31-118R — the two unpinned `admitByRecord` conjuncts now have cells that bite

unit: P31-118R · owner: coder · mode: SURGEON
repo: /opt/data/tmp/probe123/wt-p3001 · branch: p30-01/topology-identity
base: 622a171 (= origin/p30-01/topology-identity at dispatch) · head: bc31d12638273db3822d9929179150bb896ca79b (pushed, == origin)
**Commit:** `bc31d12638273db3822d9929179150bb896ca79b`
reviewed_by: reviewer (P31-118RG independent gate — verdict transcribed at close, not authored by the parent)
verdict: PASS (both negative cells are real pins; gate reproduced the weakening mutants that decide it)
verdict_sha_of_head: bc31d12638273db3822d9929179150bb896ca79b

---

## 0. What this unit is, in one paragraph

The P31-118 gate (`P31-118_GATE.md`, finding **B1**) measured that two of the
three conjuncts guarding the P31-118 admission widening were unpinned: deleting
the fleet exclusion (`relay_identity.go:403`) left the targeted set `ok 18.490s`,
and deleting the scope conjunct (`:402`) left it `ok 17.159s`. Only
`presentedIsCurrent` (`:401`) was pinned, and only by the base-blob RED. This
unit adds **two negative cells** — one per unpinned conjunct — proves each cell
turns red when its conjunct is deleted, proves the same two mutants would have
passed against the pre-unit cell set, and repairs the two artefact-text defects
the gate filed (F2, F1). No product byte changed.

---

## 1. The two new cells

Both live in `internal/server/p3118_stranding_test.go` (blob now `32d0fa67`,
was `f20f5b10`). Both build their state the way the gate's attack-1 probe did —
write the record to disk, then let the product's own restart path run — and both
run in well under a second.

| cell | what it pins | state |
|---|---|---|
| `TestP3118_FleetExclusionRefusesFleetFingerprintRecord` | `rec.TokenFP != tokenFingerprint(s.token)` (`:403`) | per-node record whose CURRENT `token_fp` IS the fleet fingerprint, grace = the node's own prior credential; restart → grace reconnect on the node's own credential (restart branch admits via `matchesPrevious`, narrows the list away from the fleet fp) → fleet token presented on that id |
| `TestP3118_SharedScopeRecordNotAdmittedByRecord` | `rec.TokenFPScope == CredentialScopePerNode` (`:402`) | shared-scope record whose current fp names a server-level extra token (`SetExtraTokens`, admitted by `isValidToken` at the /ws gate), in-memory list narrowed onto a different credential |

Why each is decisive. In cell 1 `presentedIsCurrent` is true by construction and
the scope is per-node, so `:403` is the **only** conjunct that can produce the
refusal; in cell 2 the narrowed list has no match, so `:402` is the only conjunct
that can produce it. Neither cell can pass for the wrong reason.

State-construction honesty (stated in both cell doc comments, not buried): neither
record is reachable through the public surface — adopt forces `scope=shared` for
the fleet value, rotation mints a random per-node credential, and no surface mints
a shared record naming a non-primary server credential. The gate established the
same reachability limit for its attack-1 probe. Everything **after** the record
write in cell 1 is the product's own path. In cell 2 the list narrowing is a
direct write (`p3142SeedCredential`) because `relaySecrets` has no on-disk
writer. These cells are guard pins, not field-reachability claims.

---

## 2. Mutant evidence — each cell turns RED when its conjunct is deleted

Technique: `go test -overlay` against a scratch copy
(`/opt/data/tmp/probe123/P31/p3118r/tree`, a `cp -a` of the worktree with `.git`
removed). The repo tree was never mutated — the `relay_identity.go` blob in
`wt-p3001` was `6c67db9e` before this unit and is `6c67db9e` after it.

Mutant A — `rec.TokenFP != tokenFingerprint(s.token)` conjunct deleted:

```
--- PASS: TestP3118_CurrentCredentialAdmittedAfterGraceReconnect (6.27s)
--- FAIL: TestP3118_FleetExclusionRefusesFleetFingerprintRecord (0.67s)
--- PASS: TestP3118_SharedScopeRecordNotAdmittedByRecord (0.04s)
FAIL	github.com/falke-ai-circuit/probe/internal/server	6.984s
```
```
p3118_stranding_test.go:227: fleet token on a per-node record whose current fp IS the fleet fp, list narrowed: type="peer_hello" code="" closed=true list_len=1
p3118_stranding_test.go:230: the FLEET token was admitted as p3118r-fleet-fp-record (type="peer_hello" ...): `admitByRecord` admitted a value by a fingerprint that names the fleet, so `rec.TokenFP != tokenFingerprint(s.token)` is not holding on this path
```

Mutant B — `rec.TokenFPScope == CredentialScopePerNode` conjunct deleted:

```
--- PASS: TestP3118_CurrentCredentialAdmittedAfterGraceReconnect (6.51s)
--- PASS: TestP3118_FleetExclusionRefusesFleetFingerprintRecord (0.16s)
--- FAIL: TestP3118_SharedScopeRecordNotAdmittedByRecord (0.61s)
FAIL	github.com/falke-ai-circuit/probe/internal/server	7.292s
```
```
p3118_stranding_test.go:310: shared-scope record, its own credential presented with the list narrowed: type="peer_hello" code="" closed=true
p3118_stranding_test.go:312: a SHARED-scope record admitted a registration by fingerprint (type="peer_hello" code="" closed=true, scope="shared"): a fleet-scope fingerprint proves no node identity, so `rec.TokenFPScope == CredentialScopePerNode` is not holding
```

Note the discrimination: each mutant turns exactly its own cell red and leaves
the other green. A cell that fired on both mutants could not tell the guards
apart; these do.

Raw logs: `p3118r/mut_nofleet_cells.txt`, `p3118r/mut_noscope_cells.txt`;
mutant sources `p3118r/mut_nofleet.go`, `p3118r/mut_noscope.go`.

---

## 3. The delta is the cells, and nothing else

Same two overlays, but with the **pre-unit** cell blob (`f20f5b10`, restored by
overlay from `git show 622a171:internal/server/p3118_stranding_test.go`), full
targeted set:

```
fleet exclusion deleted, old cells : ok  github.com/falke-ai-circuit/probe/internal/server  17.446s
scope conjunct  deleted, old cells : ok  github.com/falke-ai-circuit/probe/internal/server  17.755s
```

Both GREEN — the gate's B1 reproduced independently (`18.490s` / `17.159s`
there; wall-time differs per run, the verdict is identical). So the difference
between green and red on these two mutants is the two cells added here, not any
other change in this unit. Logs: `p3118r/old_nofleet.txt`,
`p3118r/old_noscope.txt`.

---

## 4. Verdict table

| item | how checked | mutant evidence (conjunct deleted → new cell RED) | clean evidence (cell GREEN) | verdict |
|---|---|---|---|---|
| 1a. fleet exclusion (`:403`) pinned | `TestP3118_FleetExclusionRefusesFleetFingerprintRecord`, `-overlay ov_mut_nofleet.json`, scratch copy | `--- FAIL: TestP3118_FleetExclusionRefusesFleetFingerprintRecord (0.67s)`, `type="peer_hello"` — fleet token admitted as the node | `--- PASS: TestP3118_FleetExclusionRefusesFleetFingerprintRecord (0.15s)`; `type="forward_refused" code="RELAY_CREDENTIAL_DENIED" closed=true list_len=1` (head) | **PASS** |
| 1b. scope conjunct (`:402`) pinned | `TestP3118_SharedScopeRecordNotAdmittedByRecord`, `-overlay ov_mut_noscope.json`, scratch copy | `--- FAIL: TestP3118_SharedScopeRecordNotAdmittedByRecord (0.61s)`, `type="peer_hello"`, `scope="shared"` | `--- PASS: TestP3118_SharedScopeRecordNotAdmittedByRecord (0.04s)`; `type="forward_refused" code="RELAY_CREDENTIAL_DENIED" closed=true` (head) | **PASS** |
| 1c. the delta is attributable | pre-unit blob `f20f5b10` overlaid onto both mutants, full targeted set | (old cells GREEN on both mutants: `ok 17.446s` / `ok 17.755s`) | (new cells RED on exactly their own mutant — §2) | **PASS** |
| 2a. F2 text repair — row 4 relabelled | §3 row 4 of `P31-118_STRANDING_FIX.md` rewritten; no `vet`/`gofmt` instrument cited for admission width | label was literally false ("no widening") — the change widens admission by design; replaced with "admission widened in exactly ONE direction — measured" | row now cites: fleet fp excluded (+ the cell that proves the exclusion decisive), cross-id refused, scope required, expiry runs and persists | **PASS** |
| 2b. F2 evidence is measured here, not copied | `TestG118_CrossIDCredentialRefused` + `TestG118_GraceNotImmortal` re-run by this unit against 622a171 product code in the scratch copy | — | `A's current credential on B's id: type="forward_refused" code="RELAY_CREDENTIAL_DENIED"`; `record after current admitted: token_fp="7f7d64f4" previous="" verified=true`; `previous credential re-presented after current admitted: ... bad handshake` | **PASS** |
| 3. F1 citation repair — row 1 | `git rev-parse e4caa86:internal/server/relay_identity.go` = `d3fd5e9f…`; `622a171:…` = `6c67db9e…` | — | row 1 now says BASE blob, names `e4caa86` as the tree it comes from; no "HEAD" reading left open | **PASS** |
| 4. stranding fix still green | `TestP3118_CurrentCredentialAdmittedAfterGraceReconnect` at `bc31d12` | (fails on the base blob — P31-118's own RED, not re-derived here) | `--- PASS: TestP3118_CurrentCredentialAdmittedAfterGraceReconnect (7.29s)` | **PASS** |
| 5. fleet door still shut / grace still admits | `TestP3110F_` 3/3 + `TestP3154_` 2/2, files not edited | — | `--- PASS: TestP3110F_PoisonedGraceOnDiskIsNotAGrace (0.11s)` / `TestP3110F_GraceExpiresOnCurrentCredential (0.15s)` / `TestP3110F_RotationRetiresFleetToken (0.18s)` / `TestP3154_PerNodePrincipalSurvivesRestart (5.29s)` / `TestP3154_RotationGraceSurvivesRestart (5.22s)` | **PASS** |
| 6. targeted set at head | `-run '^(TestP3118|TestP3110F_|TestP3154_)' -count=1 -v` | — | 8/8 PASS, `ok github.com/falke-ai-circuit/probe/internal/server 18.831s` | **PASS** |
| 7. vet / fmt / scope of diff | `go vet ./internal/server/`; `gofmt -l` on touched files; `git diff --name-only e4caa86..HEAD` | — | `vet rc=0`; `gofmt -l` no output; diff = `p3118_stranding_test.go` + `relay_identity.go` (the latter unchanged by this unit) | **PASS** |

**The B1 claim, restated with its evidence:** two guard-deletion mutants that
were GREEN before this unit (`ok 17.446s`, `ok 17.755s` against the pre-unit cell
blob) now turn a cell RED each (`FAIL` on `TestP3118_FleetExclusionRefusesFleetFingerprintRecord`,
`FAIL` on `TestP3118_SharedScopeRecordNotAdmittedByRecord`). All three
`admitByRecord` conjuncts are now pinned: `:401` by the base-blob RED, `:402` and
`:403` by these two cells.

---

## 5. The two artefact repairs, quoted

**F2 — `P31-118_STRANDING_FIX.md` §3 row 4.** Was:

```
| 4. no widening | `go vet ./internal/server/` rc=0; `gofmt -l` on the two touched files → no output;
  `git diff --name-only e4caa86..622a171` = the 2 files below; `relay_ws.go` untouched | — | ... | **PASS** |
```
Now:

```
| 4. admission widened in exactly ONE direction — measured, not instrument-labelled |
  the four guard measurements below, each with the mutation that makes it decisive; `relay_ws.go` untouched |
  fleet exclusion deleted → FAIL TestP3118_FleetExclusionRefusesFleetFingerprintRecord type="peer_hello";
  scope conjunct deleted → FAIL TestP3118_SharedScopeRecordNotAdmittedByRecord type="peer_hello" |
  fleet fp excluded ...; cross-id refused ...; scope required ...; expiry runs and persists
  (previous="" verified=true on the admitting path) | **PASS** |
```

The gate's finding was that `vet`, `gofmt` and a 2-file diff are instruments that
cannot see admission width — they would pass on a fix that admitted the fleet
token. They no longer carry that row.

**F1 — `P31-118_STRANDING_FIX.md` §3 row 1.** Was: "restoring the HEAD blob …
(`git show HEAD:...`, blob `d3fd5e9f` = `git rev-parse
HEAD:internal/server/relay_identity.go`)". Measured:

```
$ git rev-parse e4caa86:internal/server/relay_identity.go   -> d3fd5e9f97340693c153aba3456381908c8466b8
$ git rev-parse 622a171:internal/server/relay_identity.go   -> 6c67db9eb395fef1dff676871b8a5fa1d6e3adc4
```

`d3fd5e9f` is the **base** blob. Row 1 now reads "restoring the BASE blob … `git
show e4caa86:internal/server/relay_identity.go`". Both readings are closed: the
revert that produced the RED was from base, named as base.

Both repaired files carry the same repair: the worktree copy at
`/opt/data/tmp/probe123/P31/P31-118_STRANDING_FIX.md` (sha256
`78d814b0b45b1e67d125756148a0716f4371000a121b6225375c62f66e44e1fb` post-repair,
13,374 B — was `bcb4b91713df20bf…` / 12,924 B pre-repair) and the durable record
copy at `/opt/data/plugins/hermes_router/P31-118_STRANDING_FIX.md` committed with
this unit — the gate artefact in that repo cites the file by name, so the
repaired text is what the record now resolves.

---

## 6. What this unit did NOT do

- No product byte changed. `internal/server/relay_identity.go` is `6c67db9e`
  before and after; `relay_ws.go` untouched; `TestP3154_*` and `TestP3110F_*`
  files not edited.
- No credential rotated, no container bounced or restarted, no live process
  touched. All mutants ran in a scratch copy via `go test -overlay`.
- The full package suite was not run (11 known pre-existing reds); targeted
  `-run` cells only.
- F3 (restart-branch `matchesCurrent:283` lacks the fleet exclusion), F4 (stale
  grace from `list[0]:474`) and F5 (32-bit fp forgery cost) are untouched and
  remain filed, per the brief.

---

## 7. Worktree hygiene

```
$ git status --porcelain
(empty)

$ git rev-parse HEAD
bc31d12638273db3822d9929179150bb896ca79b
$ git rev-parse origin/p30-01/topology-identity
bc31d12638273db3822d9929179150bb896ca79b

internal/server/p3118_stranding_test.go  worktree=32d0fa673d78dccbb67aba9463a3b6e291da1135  HEAD=32d0fa673d78dccbb67aba9463a3b6e291da1135
internal/server/relay_identity.go        worktree=6c67db9eb395fef1dff676871b8a5fa1d6e3adc4  HEAD=6c67db9eb395fef1dff676871b8a5fa1d6e3adc4
```

`git show --stat bc31d12`: 1 file changed, 175 insertions(+), 2 deletions(-).
Cumulative `git diff --numstat e4caa86..bc31d12`: `315 0` and `82 22` — the
test file grew, the product file is P31-118's own 82/22 unchanged.

The scratch trees used for mutants live outside the repo
(`/opt/data/tmp/probe123/P31/p3118r/`, `/opt/data/tmp/probe123/P31/g118/tree`);
neither is a git worktree, so neither can hold a staged revert.
