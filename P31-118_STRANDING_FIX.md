# P31-118 — the live admit loop reaches the record's verdict, so a grace reconnect cannot strand the current credential

unit: P31-118 · owner: coder · mode: SURGEON
repo: /opt/data/tmp/probe123/wt-p3001 · branch: p30-01/topology-identity
base: e4caa86 (= origin) · head: 622a171 (pushed, == origin)
**Commit:** `622a171720721f7e7e82f28be15dd00c941a5814`
reviewed_by: reviewer (P31-118G independent gate — verdict transcribed at close, not authored by the parent)
verdict: FIX-FIRST (blocking B1: two of three admitByRecord conjuncts unpinned; the fix itself is sound and is kept)
verdict_sha_of_head: 622a171720721f7e7e82f28be15dd00c941a5814

---

## 0. Status of this file

No gate has run on this artefact. `reviewed_by`, `verdict` and
`verdict_sha_of_head` are therefore placeholders naming the head the gate must
judge — they are not a review claim, and nothing in this file should be read as
one. The RED and GREEN evidence below was produced by this unit's own runs and
is quoted verbatim with the file it came from.

Close check (`child_close_verify.py --unit P31-118 --repo /opt/data/tmp/probe123/wt-p3001`):
`head: 622a171 P31-118: the live admit loop reaches the record's verdict, ...`
→ `verdict: CLOSABLE` (rc=0). Run without `--repo` it reports NOT CLOSABLE
because its default repo is the record repo `/opt/data/plugins/hermes_router`,
which carries no product commits by design; the unit's commit lives in the
worktree named above.

Verification re-run at the commit, after it landed (log
`P31/p3118_green_fresh_622a171.txt`): `go build ./...` rc=0, `go vet
./internal/server/` rc=0, and the six targeted cells 6/6 PASS —
`ok github.com/falke-ai-circuit/probe/internal/server 17.575s`.



---

## 1. The defect, as measured

P31-110F gate finding A2. Three steps in one process, after one restart:

```
step 4 (previous credential after restart): admitted; in_memory_len=1
step 5 (CURRENT credential, same process):  forward_refused RELAY_CREDENTIAL_DENIED
step 6 (same CURRENT credential after one more bounce): peer_hello
```

Pre-existing: the gate reproduced the same three lines at base `47b6a38`.

Reproduced here as a cell at head-of-base `e4caa86`
(`internal/server/p3118_stranding_test.go`, `-count=1 -v`):

```
p3118_stranding_test.go:91: step 4 (previous credential after restart): admitted; in_memory_len=1 session_token_fp="aba466cd" (current "aba466cd")
p3118_stranding_test.go:107: step 5 (CURRENT credential, same process): type="forward_refused" code="RELAY_CREDENTIAL_DENIED" closed=true in_memory_len=1
p3118_stranding_test.go:109: step 5: the CURRENT credential was refused (RELAY_CREDENTIAL_DENIED) on its own record after a grace reconnect — the node is locked out of the credential the operator minted until another bounce empties the list. in_memory_len=1, record token_fp="aba466cd"
--- FAIL: TestP3118_CurrentCredentialAdmittedAfterGraceReconnect (5.22s)
FAIL	github.com/falke-ai-circuit/probe/internal/server	5.225s
```

Cause, read in the source rather than taken from the brief: the restart branch of
`bindRelayIdentity` writes

```go
s.relaySecrets[relayID] = []string{candidate}
```

so after a grace reconnect the in-memory list holds exactly the credential that
reconnected. The live admit loop then compared **only** against that list, and
the record's own `TokenFP` was never consulted there — it was consulted in the
restart branch, so the two paths disagreed about which credential is in force.

Interaction with P31-110F, confirmed by the RED log above: the expiry clears
`PreviousTokenFP` only when the presented value hashes to `rec.TokenFP`, which in
this scenario is never admitted, so the expiry never fires and the stranding is
independent of it. The fix below therefore does not rely on the expiry.

---

## 2. Shape chosen, and why the alternative was rejected

**Chosen: (i) — the live admit loop compares the presented value against the
record's `TokenFP` by fingerprint, not only against the list.**

The live path now computes two independent evidences before it decides:

- `matched` — the presented value is in the in-memory list (unchanged
  behaviour; this is what admits a current credential and a live grace value),
- `admitByRecord` — not in the list, but the record is per-node, the presented
  value's `tokenFingerprint` equals `rec.TokenFP`, and `rec.TokenFP` is not the
  fleet token's fingerprint.

Either admits. The second is the same one-way verdict the restart branch already
makes against the same field, so the two paths can no longer disagree: if a
fingerprint is good enough to admit a value after a restart, it is good enough to
admit the same value in the live process. List narrowing becomes harmless —
which is the property the brief asked for — rather than being repaired.

Why (ii) — re-push the current credential on a grace reconnect — was rejected:
`rec.TokenFP` is a fingerprint and the plaintext is deliberately not persisted or
retained anywhere (`SetRelayIdentityPath` comment: "The credential itself is never
on disk, so it cannot be restored"), so "send the current credential again" can
only be implemented as **mint a new one**. That is an unannounced re-key on every
grace reconnect, it invalidates a credential the operator may already be holding,
and it makes the reconnect itself a rotation — strictly more state change to fix
a comparator. It also needs the `relay_ws.go` write path (`makeRelayFrame` +
`sess.writeMu`) to reach a branch that today only decides admission; the chosen
shape needs no new wire frame and no new writer.

Constraint the brief set on any third shape — must not weaken the grace — is met
without a third shape: the grace admission is byte-identical to before (the
`matched` branch plus the untouched restart branch), and the expiry's own
condition (`presentedIsCurrent`) is the same predicate it had.

---

## 3. Verdict table

| item | how checked | RED evidence (fix reverted) | GREEN evidence | verdict |
|---|---|---|---|---|
| 1. cell FAILS at base, PASSES at head | `p3118_stranding_test.go`, restart → previous credential admitted → CURRENT credential presented in the same process, `-count=1 -v`; RED produced by restoring the BASE blob of `relay_identity.go` over the fixed file (`git show e4caa86:internal/server/relay_identity.go > ...`), GREEN by `cp` back + `git reset -- <path>` | `step 5 (CURRENT credential, same process): type="forward_refused" code="RELAY_CREDENTIAL_DENIED" closed=true in_memory_len=1` → `--- FAIL: TestP3118_...(5.22s)` (full log `P31/p3118_red_cell_only.txt`) | `step 5 (CURRENT credential, same process): type="peer_hello"`, `step 5 record after admission: token_fp="a8de3532" previous="" verified=true`, `step 6 ... type="peer_hello"` → `--- PASS: TestP3118_...(7.03s)` (`P31/p3118_green_raw.txt`) | **PASS** |
| 2. grace still works, both directions, files NOT edited | `TestP3154_RotationGraceSurvivesRestart` + `TestP3154_PerNodePrincipalSurvivesRestart`, unchanged; `git diff --name-only e4caa86..622a171` lists neither file | (not reverted — these are regression cells, RED would be a mutation of P31-54, not of this unit) | `--- PASS: TestP3154_PerNodePrincipalSurvivesRestart (5.46s)` / `--- PASS: TestP3154_RotationGraceSurvivesRestart (5.20s)` at 622a171 (`P31/p3118_green_suite_at_622a171.txt`) | **PASS** |
| 3. P31-110F's guarantees survive | `TestP3110F_` 3/3 at 622a171; the fleet door cells specifically | (see note below) | `--- PASS: TestP3110F_PoisonedGraceOnDiskIsNotAGrace (0.17s)` / `--- PASS: TestP3110F_GraceExpiresOnCurrentCredential (0.37s)` / `--- PASS: TestP3110F_RotationRetiresFleetToken (0.26s)` | **PASS** |
| 4. admission widened in exactly ONE direction — measured, not instrument-labelled | the four guard measurements below, each with the mutation that makes it decisive; `relay_ws.go` untouched | fleet exclusion deleted → `FAIL TestP3118_FleetExclusionRefusesFleetFingerprintRecord` `type="peer_hello"` (fleet token admitted as the node); scope conjunct deleted → `FAIL TestP3118_SharedScopeRecordNotAdmittedByRecord` `type="peer_hello"` | fleet fp excluded `forward_refused/RELAY_CREDENTIAL_DENIED`; cross-id refused `forward_refused/RELAY_CREDENTIAL_DENIED`; scope required `forward_refused/RELAY_CREDENTIAL_DENIED`; expiry runs and persists (`previous="" verified=true` on the admitting path) | **PASS** |

Additional run, same commit: `-race` on `^TestP3118_|^TestP3154_RotationGraceSurvivesRestart`
→ `ok github.com/falke-ai-circuit/probe/internal/server 12.600s` (no data race
reported). Not a substitute for the package-wide race run, which this unit does
not claim.

### Why the fleet door cannot be reopened by this change

`admitByRecord` requires `rec.TokenFP != tokenFingerprint(s.token)` and
`rec.TokenFPScope == per-node`, and it only ever admits a value that **hashes to
the record's current fingerprint**. A rotated node's record names a minted
per-node fingerprint, and P31-110F already guarantees the fleet token is neither
a grace value nor a list entry after rotation — so there is no state in which the
fleet token's fingerprint equals such a record's `TokenFP`. That is what
`TestP3110F_RotationRetiresFleetToken` and `TestP3110F_PoisonedGraceOnDiskIsNotAGrace`
continue to assert, and both pass unchanged at 622a171.

### What was NOT changed

- `relay_identity.go`'s P31-110F blocks: the expiry predicate is the same
  predicate (`presentedIsCurrent`, previously
  `tokenFingerprint(presented) == rec.TokenFP` — now shared with the admission
  decision so the two cannot drift). No P31-110F *condition* was edited.
- `relay_ws.go`: untouched, as the brief expected. No new frame, no new writer.
- `TestP3154_*`, `TestP3110F_*`: not edited (`git diff --name-only` above).
- Posture defaults (`--uplink-sec`, `--agent-sec`, `--allowed-cidr`): untouched.
- No live credential was rotated; no container was bounced or restarted. The live
  7726 process was not touched.

---

## 4. Worktree hygiene at close

Revert for RED was done with `git show HEAD:<path> > <path>` (worktree write only,
index untouched), then restored with `cp` + `git reset -- <path>`. Index verified
empty against the worktree immediately after restore (`git diff --cached --stat`
empty), so no commit could have reverted the fix.

At close (`622a171`, pushed to `origin/p30-01/topology-identity`):

```
$ git status --porcelain
(empty)

$ git rev-parse HEAD
622a171720721f7e7e82f28be15dd00c941a5814
$ git rev-parse origin/p30-01/topology-identity
622a171720721f7e7e82f28be15dd00c941a5814
```

Blob identity per touched file — worktree blob == HEAD blob:

```
internal/server/relay_identity.go        worktree=6c67db9eb395fef1dff676871b8a5fa1d6e3adc4  HEAD=6c67db9eb395fef1dff676871b8a5fa1d6e3adc4
internal/server/p3118_stranding_test.go  worktree=f20f5b10e4dd573657309f4b87539cbba503f5d0  HEAD=f20f5b10e4dd573657309f4b87539cbba503f5d0
```

The index is clean against the worktree (`git diff --cached --stat` empty), so the
defect the P31-110F gate found in this worktree — an index holding a reverted base
blob while the worktree looked right — is not present here.

Commit contents (`git show --stat 622a171`):

```
 internal/server/p3118_stranding_test.go | 142 ++++++++++++++++++++++++++++++++
 internal/server/relay_identity.go       | 104 ++++++++++++++++++-----
 2 files changed, 224 insertions(+), 22 deletions(-)
```

---

## 5. Diff summary (the change, not the reasoning)

`bindRelayIdentity`, live branch only:

- the list walk now sets `matched` instead of returning (no behaviour change on
  a hit),
- `presentedFP` / `presentedIsCurrent` computed once, before the walk,
- `admitByRecord` = per-node record ∧ presented hashes to `rec.TokenFP` ∧ that
  fingerprint is not the fleet token's,
- refusal only when neither evidence holds,
- on admission: `TokenFPVerified = true` (unchanged); the P31-110F expiry still
  fires on `presentedIsCurrent` with an unchanged grace condition; and the new
  `else if admitByRecord` branch rewrites the list to the presented value with a
  named log line, so the next reconnect is a plain list hit.

---

## 6. Open items (not this unit's to close, stated so nobody infers a claim)

1. **No live proof.** This is an in-process cell at a pinned commit. The live
   7726 process still carries its pre-fix in-memory list and was deliberately not
   touched. Nothing here claims the shipped binary behaves this way until it is
   rebuilt and the observed reconnect is re-measured.
2. **P31-110G F3 still gates the real fleet.** The live hosts pass no
   `--relay-identity-db`, so `relayIdentities` starts empty after a restart and
   this restart branch is never reached on those hosts. The A2 stranding is
   therefore *latent* on the current live argv: fixing it is necessary and not
   sufficient until an identity DB is provisioned. Already filed by the
   P31-110F gate; unchanged by this unit.
3. **A2b (one-way expiry) still stands.** After a node presents its current
   credential, a rollback to the retired credential is refused until the next
   rotation or process restart. Deliberate (P31-110F), unchanged here.
4. **A3 (former fleet token) still open.** A record whose grace value is a
   *former* fleet token's fingerprint still admits that former token. Narrower,
   needs a `--token` change, filed by the P31-110F gate, untouched here.
