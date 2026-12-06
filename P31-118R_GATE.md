# P31-118R gate — are the two negative cells real pins?

unit: P31-118RG · owner: reviewer (independent gate, dispatch 3 of 4) · verdict written by this gate
repo: /opt/data/tmp/probe123/wt-p3001 · branch p30-01/topology-identity
**Commit:** `bc31d12638273db3822d9929179150bb896ca79b`
judged head: bc31d12638273db3822d9929179150bb896ca79b (== origin/p30-01/topology-identity, verified)
base: 622a171720721f7e7e82f28be15dd00c941a5814 · diff 622a171..bc31d12 = 1 file, +175/-2, test file only
unit under judgement: /opt/data/tmp/probe123/P31/P31-118R_PIN_GUARDS.md (that artefact declares itself ungated — no reviewer had run on it when it was filed; the verdict in THIS file is the gate's own)

reviewed_by: reviewer (independent)
verdict: PASS
verdict_sha_of_head: bc31d12638273db3822d9929179150bb896ca79b

---

## 0. What was asked, and what I did not take on trust

The request is not "is the suite green". It is: do two cells that assert a REFUSAL
constitute pins on two specific `admitByRecord` conjuncts, or are they green for an
earlier reason / green by construction. Every number below is mine, measured in a
scratch copy at `/opt/data/tmp/probe123/P31/p3118rg/tree` (`cp -a` of the worktree,
`.git` removed, product blobs hashed before and after: `relay_identity.go`
`6c67db9e` both). `wt-p3001` was read only — `git status --porcelain` empty before
and after the whole gate.

Mutants were built by me from the head source, not reused from the coder's scratch
tree: mutant A deletes `:403`, mutant B deletes `:402`, and I added two the brief
did not ask for (see attack 3b) that WEAKEN each conjunct while keeping it
syntactically present.

---

## 1. Per-attack verdict table

| attack | what I did | observed output | verdict |
|---|---|---|---|
| **1. do the cells assert the ADMIT layer, or pass for the wrong reason?** | read the refusal site; confirmed the discriminating string is produced at exactly one place; then argued from the credentials each cell presents. Cell 1 presents `test-token`, which IS the rig's primary token (`NewServer("", "test-token", …)`), so `/ws` `isValidToken` necessarily admits it and the socket upgrades. Cell 2 presents a token installed by `SetExtraTokens`, also admitted by `isValidToken`. A refusal therefore cannot come from the `/ws` gate — and could not be read as a pass anyway: `p3153Dial` `t.Fatalf`s on a dial error, so a gate refusal is a test FAILURE, not a green. `grep` for the reason text: only `relay_identity.go:409` produces `"does not match its bound identity (token_fp mismatch)"`; sites `:420/:426/:439` (allowlist, cycle, duplicate host) carry different reasons and codes. Clean run logs: `[server] relay p3118r-fleet-fp-record refused: RELAY_CREDENTIAL_DENIED: credential presented for relay p3118r-fleet-fp-record does not match its bound identity (token_fp mismatch)` and the same for `p3118r-shared-scope-record` — i.e. the `:406-410` return. | refusal observed at the admit layer, from `bindRelayIdentity`'s own `ForwardRefusalError`; `code="RELAY_CREDENTIAL_DENIED"`, `closed=true` | **PASS** |
| **1b. does each mutant's failure carry `type="peer_hello"` (admission actually happened)?** | counted the `relay connected: id=<id>` line per run — one means only the grace reconnect got through, two means the fleet token also got through. | clean: fleet id **1** connected line, shared id **0**. Mutant A: fleet id **2**. Mutant B: shared id **1**. Failure frames: `type="peer_hello" code=""`. Mutant-A log shows the admission went through `admitByRecord` then spent the grace: `rotation grace spent for relay p3118r-fleet-fp-record (previous=32006c87 cleared after the current credential reconnected)`. Mutant-B log shows the branch by name: `relay p3118r-shared-scope-record admitted on the record's current credential after a grace reconnect (list held a different credential)`. | a green clean run and a red mutant run differ in whether a SESSION WAS ESTABLISHED, not in a message string | **PASS** |
| **2. is the state construction legitimate — guard pin or tautology?** | read both doc comments against the product's own writers: `adopt` forces `scope=shared` for the fleet value; `rotateRelayCredential` mints `generateToken()`, sets `scope=per-node`, and (P31-110F) refuses to record the fleet fingerprint as grace. So no surface mints cell 1's record (per-node, `token_fp` IS the fleet fp) nor cell 2's (shared, naming a non-primary server token). Cell 1's POST-write state is product-reachable — restart + grace reconnect on the previous credential leaves `list=[prev] ≠ rec.TokenFP`, which is exactly the stranding state P31-118 is about. Cell 2's list narrowing (`p3142SeedCredential`) is not reachable: a shared record's restart branch rewrites the list to the presented value. | both cells are **guard pins**, not tautologies. Neither is satisfied without its conjunct: deleting the conjunct flips each to `peer_hello` (attack 3). They pin code, not field reachability — labelled as such in both cell comments and in the unit's §1. | **PASS** (acceptable instrument for a B1-class "conjunct unpinned" finding; a guard pin is the only instrument that can pin a defense-in-depth conjunct whose state no surface mints. What it does NOT prove, and does not claim: that the guarded state occurs in deployment.) |
| **3. discrimination — mutants reproduced independently** | `go test -overlay` in my scratch copy, `-run '^TestP3118_' -count=1 -v`. | mutant A → `--- FAIL: TestP3118_FleetExclusionRefusesFleetFingerprintRecord (0.71s)`, `--- PASS: …CurrentCredential… (7.13s)`, `--- PASS: …SharedScope… (0.08s)`, package `FAIL 7.096s`. Mutant B → `--- PASS: …CurrentCredential… (6.47s)`, `--- PASS: …FleetExclusion… (0.31s)`, `--- FAIL: …SharedScope… (0.60s)`, package `FAIL 7.395s`. Clean → 3/3 PASS, `ok 6.605s`. Flake check: `-count=3` on both new cells → 6/6 PASS. | each mutant reds exactly its own cell, greens the other, and greens the pre-existing stranding cell — the coder's discrimination claim reproduces | **PASS** |
| **3b. (added) do the cells bite a WEAKENING, or only a deletion?** | two extra mutants of my own: `:403` replaced by `rec.TokenFP != ""` (conjunct present, fleet exclusion gone), and `:402` replaced by `(scope==perNode \|\| !rec.TokenFPVerified)` (the "legacy relay" temptation the restart branch already contains at `:366`). | weak-`:403` → only `FleetExclusion` FAIL (0.73s). weak-`:402` → only `SharedScope` FAIL (0.66s). Both weakenings still compile, still read as guarded, and both are caught by the cell that names them and by no other. | **PASS** — the cells are keyed to the *meaning* of each conjunct, not to the presence of a line of code. This is the strongest single result in this gate. |
| **4. is the delta attributable (pre-unit cells overlaid)?** | restored `git show 622a171:internal/server/p3118_stranding_test.go` as an overlay on top of each mutant, full targeted set. | mutant A + old cells: `ok … 19.238s`. mutant B + old cells: `ok … 18.149s`. Both GREEN. The gate's B1 reproduces at a second independent hand (`18.490s` / `17.159s` there; wall time differs, verdict identical). | **PASS** — the red/green difference on these two mutants is the two cells, nothing else in this unit |
| **5. are the two artefact repairs real?** | opened `/opt/data/tmp/probe123/P31/P31-118_STRANDING_FIX.md` and grepped; hashed both copies; checked the durable commit. | 13,374 B, sha256 `78d814b0b45b1e67d125756148a0716f4371000a121b6225375c62f66e44e1fb` — matches the unit's claim exactly; the `/opt/data/plugins/hermes_router` copy is byte-identical and its `.sha256` sidecar carries the same hash; committed at `09612f5`. `grep -ci "no widening"` → **0**. Row 4 now reads `admission widened in exactly ONE direction — measured, not instrument-labelled`, and that row contains **0** occurrences of `vet`/`gofmt` — the instruments that cannot see admission width no longer carry it. Row 1 now reads `restoring the BASE blob … (git show e4caa86:internal/server/relay_identity.go > …)`. `git rev-parse e4caa86:…` = `d3fd5e9f…` (BASE — the blob the RED was produced from), `622a171:…` = `6c67db9e…` (= head). Both repairs are real and now true. | **PASS** (F2 and F1 both closed) |
| **5b. F2's "measured here" evidence** | re-ran the two G118 probes the repair now leans on, in my scratch copy against head product code (byte-identical to 622a171's). | `TestG118_CrossIDCredentialRefused` PASS — `A's current credential on B's id: type="forward_refused" code="RELAY_CREDENTIAL_DENIED"`. `TestG118_GraceNotImmortal` PASS — `record after current admitted: token_fp="83892b32" previous="" verified=true`; `previous credential re-presented after current admitted: … bad handshake`. | **PASS** |
| **6. did any product byte move?** | `git diff --name-only 622a171..bc31d12`; `git rev-parse` and `git hash-object` on both files; worktree vs HEAD; `origin`. | one file: `internal/server/p3118_stranding_test.go` (`175/2`). `relay_identity.go` = `6c67db9e…` at 622a171, at HEAD and in the worktree — unmoved. Test file `32d0fa67…` at HEAD and in the worktree. `git status --porcelain` empty (0 lines). HEAD == `origin/p30-01/topology-identity` == `bc31d12`. | **PASS** — the test-only claim is true |

## 2. What must still hold, at the judged head

```
--- PASS: TestP3118_CurrentCredentialAdmittedAfterGraceReconnect (7.87s)
--- PASS: TestP3118_FleetExclusionRefusesFleetFingerprintRecord (0.19s)
--- PASS: TestP3118_SharedScopeRecordNotAdmittedByRecord (0.04s)
--- PASS: TestP3110F_GraceExpiresOnCurrentCredential (0.32s)
--- PASS: TestP3110F_PoisonedGraceOnDiskIsNotAGrace (0.16s)
--- PASS: TestP3110F_RotationRetiresFleetToken (0.09s)
--- PASS: TestP3154_PerNodePrincipalSurvivesRestart (5.35s)
--- PASS: TestP3154_RotationGraceSurvivesRestart (5.14s)
ok  github.com/falke-ai-circuit/probe/internal/server  17.941s
```
8/8, one run, `-count=1 -v`, targeted cells only. `go vet ./internal/server/` → rc=0.
`gofmt -l` on both touched files → no output. The full package suite was not run
(11 known pre-existing reds), per the brief.

## 3. The sentence this gate exists to write

**Each new cell is a real pin, not a tautology.** `TestP3118_FleetExclusionRefusesFleetFingerprintRecord`
is satisfied only while `:403` compares the record's fingerprint against the fleet
token's — it reds on deletion (0.71s) and on the weakening `rec.TokenFP != ""`
(0.73s), and greens under the other conjunct's mutant. `TestP3118_SharedScopeRecordNotAdmittedByRecord`
is satisfied only while `:402` requires per-node scope — it reds on deletion (0.60s)
and on the `!TokenFPVerified` widening (0.66s), and greens under the other
conjunct's mutant. In both cells the refusal is produced by
`bindRelayIdentity`'s `:406-410` return, not by `/ws` authentication or the
handshake — in cell 1 the presented value is the rig's primary token and in
cell 2 an extra token, so `isValidToken` admits both by construction and a gate
refusal would have failed the cell at dial, not passed it.

Both cells pin state that no public surface mints, and both say so. They are
guard pins on a defense-in-depth conjunct; they are not evidence that the guarded
record shape occurs in the field, and the unit does not claim it does.

## 4. Non-blocking observations (recorded, not blocking)

1. **F2's row 4 now borrows its evidence from a later unit.** Row 4's "measured"
   column cites the two mutant results, which exist only once P31-118R's cells
   land. If that unit were ever reverted the row would lose its support — but the
   row no longer rests on an instrument that cannot see admission width, which was
   the finding, and the cells are at head. Acceptable; a future reader should know
   the dependency runs forward in time.
2. **Cell 2's list narrowing is the only construction write in either cell that is
   not product-reachable.** Cell 1's post-restart `list ≠ rec.TokenFP` is exactly
   the P31-118 state; a shared record's restart branch rewrites the list to the
   presented value, so cell 2's mismatch exists only because the test wrote it.
   This changes nothing about whether the cell bites (it does, twice measured), only
   about how much of the cell is state versus construction.
3. **`:403`'s guard has no field-reachable producer in the current tree.** For the
   exclusion to matter, a per-node record must carry the fleet fingerprint as its
   CURRENT `token_fp`, which no writer produces — the exposure is a hand-edited or
   legacy file. Pre-P31-110F rotation produced the fleet fp as a GRACE value
   (`previous`), not as current, and `matchesPrevious:292` carries its own exclusion.
   So the conjunct is defense-in-depth against a poisoned record, worth pinning, not
   a live hole. Stated so no one reads this gate as having found one.
4. Unchanged by this gate, still open from the family: F3 (restart-branch
   `matchesCurrent:283` carries no fleet exclusion), F4 (stale grace from
   `list[0]:474`), F5 (32-bit fingerprint forgery cost).

## 5. Reproduce

```
cp -a /opt/data/tmp/probe123/wt-p3001 /opt/data/tmp/probe123/P31/<scratch>/tree   # then rm -rf .git
# mutant A: delete the :403 line; mutant B: delete the :402 line
env -u GOPATH GOTOOLCHAIN=local PATH=/opt/data/go/bin:$PATH GOFLAGS=-mod=vendor \
  /opt/data/go/bin/go1.23.12 test ./internal/server/ -run '^TestP3118_' -count=1 -v \
  -overlay <ov.json>
```
Overlays and mutant sources: `/opt/data/tmp/probe123/P31/p3118rg/` (`mutA.go`,
`mutB.go`, `weak403.go`, `weak402.go`, `old_p3118_test.go`, `ov_*.json`).

*No product byte was written by this gate; nothing was rotated, bounced or
restarted; `wt-p3001` porcelain empty before and after.*
