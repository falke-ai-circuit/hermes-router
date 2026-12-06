# P31-25AG — GATE of P31-25A (tokenless corner fails closed; `--require-api-auth` cannot be voided)

**Commit:** cca5f7f6b5314a22a268bb28f433d77a02141cde
**Repo:** /opt/data/tmp/probe123/wt-p3001 · branch p30-01/topology-identity
**Base:** bc31d12
**reviewed_by:** reviewer
**verdict:** FIX-FIRST
**verdict_sha_of_head:** cca5f7f6b5314a22a268bb28f433d77a02141cde

`SHAPE reuse internal/server/server_token.go:isValidToken` — the predicate is extended in
place; no parallel admission helper was added, and `grep '== "Bearer "+'` across
`internal/` + `cmd/` (non-test) returns exactly the three comparisons inside it, all guarded
at head.

FIX-FIRST is not a verdict on the code at head, which is correct. It is a verdict on the
**pin**: the second of the three empty-token guards is unpinned and reachable, and the
artefact asserts it is covered by a test row that never executes it. Delete that guard and
all six cells stay green while an anonymous client holding no credential gets **200** on a
`--require-api-auth` server (measured, below).

---

## 1. Head state, independently confirmed (E1)

```
git rev-parse HEAD                -> cca5f7f6b5314a22a268bb28f433d77a02141cde
git status --porcelain            -> (empty)
git diff --cached --stat          -> (empty)
git show --stat cca5f7f           -> 2 files, +270/-5
git diff --name-only bc31d12..cca5f7f
  internal/server/p3125a_tokenless_corner_test.go
  internal/server/server_token.go
git diff bc31d12..cca5f7f | grep -cE 'uplink-sec|agent-sec|allowed-cidr' -> 0
go1.23.12 build ./...                       -> rc 0
go1.23.12 vet ./internal/server/ ./cmd/...  -> rc 0, 0 lines of output
```

Posture defaults untouched, as claimed. My own run of the gated family:

```
env -u GOPATH GOTOOLCHAIN=local PATH=/opt/data/go/bin:$PATH GOFLAGS=-mod=vendor \
  /opt/data/go/bin/go1.23.12 test ./internal/server/ -run 'TestP3125A_' -count=1 -v
  --- PASS: TestP3125A_TokenlessRequireAPIAuthRefusesHTTP     (0.00s)
  --- PASS: TestP3125A_TokenlessAuthOffStillAdmits            (0.00s)
  --- PASS: TestP3125A_TokenlessWSUpgradeRefusedByFlag        (0.00s)
  --- PASS: TestP3125A_TokenlessWSAuthOffStillUpgrades        (0.00s)
  --- PASS: TestP3125A_TokenlessBootNamesAuthOff              (0.00s)
  --- PASS: TestP3125A_TokenlessE2EOffCannotBeSilent          (0.00s)
  ok github.com/falke-ai-circuit/probe/internal/server 0.022s
```

Named-family regression set (`TestP3121_|TestP3118_|TestP3110F_|TestP3154_|TestP3110_|
TestP1901_|TestP2202_|TestDownloadURL_`), my run: **32 PASS / 0 FAIL**, `ok 18.048s`.

---

## 2. The four floors are real pins (E1) — revert measured, not transcribed

Scratch copy at `/opt/data/tmp/p3125ag` (product tree copied, `.git` removed), production
`server_token.go` replaced wholesale with the bc31d12 blob, test file kept:

```
--- FAIL: TestP3125A_TokenlessRequireAPIAuthRefusesHTTP
    agents, no header: GET /api/agents = 200, want 401 ...
--- PASS: TestP3125A_TokenlessAuthOffStillAdmits
--- FAIL: TestP3125A_TokenlessWSUpgradeRefusedByFlag
    tokenless WS upgrade with NO Authorization header SUCCEEDED under --require-api-auth ...
--- PASS: TestP3125A_TokenlessWSAuthOffStillUpgrades
--- FAIL: TestP3125A_TokenlessBootNamesAuthOff
    boot with no token and no --require-api-auth did not name the posture ...
--- FAIL: TestP3125A_TokenlessE2EOffCannotBeSilent
    tokenless + --e2e=false produced no NAMED open-plaintext warning ...
```

4 FAIL / 2 PASS — exactly the parent's tally and the artefact's §3 table. The RED is an
assertion failure at base, not a build error.

**Named strings bite (floors 3 and 4).** Renaming only the log literal, nothing else:

| Mutation | Result |
|---|---|
| `tokenless: API auth ON` -> `tokenless: api auth on` | **FAIL** BootNamesAuthOff only; other 5 PASS |
| `TOKENLESS_OPEN_PLAINTEXT` -> `TOKENLESS_OPEN` | **FAIL** E2EOffCannotBeSilent only; other 5 PASS |

Both floors assert the NAMED string, not "some line appeared". Acceptance items 3 and 4 met.

**Short-circuit revert alone** (`s.token == "" && !s.requireAPIAuth` -> `s.token == ""`):
3 reds — RefusesHTTP, WSUpgradeRefused, E2EOffCannotBeSilent. BootNamesAuthOff stays green
because the log naming lives in the setter, which that mutation does not touch. Correct split.

**Primary comparison guard** (`s.token != ""`) deleted: RefusesHTTP red. Pinned.

---

## 3. B1 — the extras-list guard is unpinned AND live if removed (E1)

Mutation: `if t != "" && authHeader == "Bearer "+t` -> `if authHeader == "Bearer "+t`.
Nothing else touched.

```
TestP3125A_  ->  6/6 PASS   ok 0.024s
```

All six green. The guard is unpinned. Reachability, measured on the same mutant with a
reviewer-authored probe on the real surface — tokenless fixture, `--require-api-auth` set,
`SetExtraTokens([]string{"rollover-token"})` called the way all three production entrypoints
call it (`cmd/probe/serve.go:377`, `cmd/probe-server/main.go:369`,
`internal/modes/server_mode.go:145`; `SetExtraTokens` appends `s.token` unconditionally at
`server_token.go:113`, so the list holds `""`):

```
mutant (guard deleted):
  no header                                 -> 401
  literal "Bearer " (empty credential)      -> 200   <-- BYPASS
  "Bearer anything-at-all"                  -> 401
  "Bearer rollover-token"                   -> 200
head (guard present), same probe:
  no header -> 401 | "Bearer " -> 401 | "Bearer anything-at-all" -> 401 | "Bearer rollover-token" -> 200
```

So: guard present = correct; guard absent = the exact hole this unit exists to close, opened
by a client with no credential, with **nothing going red in the six cells**. A future edit
that "simplifies" the extras comparison ships green. Same class, same repo, same chain as
P31-118G, which this gate standard graded FIX-FIRST for two unpinned `admitByRecord`
conjuncts; consistency requires the same answer here.

**B2 — the artefact's coverage claim for this hole is false.** §1 says the extras hole is
*"Closed in the same change, for the same reason, with the same test row (`\"empty bearer\"`)."*
It is not. The `empty bearer` row runs on `p3125aTokenless`, which never calls
`SetExtraTokens`; `s.tokens` is empty, the extras loop body never executes, and the row is
answered by the primary/short-circuit path. That sentence is the artefact's evidence that
the second hole is pinned; the evidence does not exist. Load-bearing false claim.

---

## 4. Non-blocking: the rotated guard, and what the artefact gets wrong about it

Deleting `rt != ""` leaves 6/6 green — unpinned, as the parent reported. The artefact's
justification is *"NO reachable producer"* because `generateToken()` never returns `""`. That
argument is correct for the two in-process write sites (`agent_token_api.go:96`,
`server_token.go:67` / `server_ws.go:833`) but it is **incomplete**: `rotatedTokens` has a
third population path, `rotatedTokenStore.postLoad` (`rotated_tokens.go:117-129`), which
copies every persisted row straight into the live map with no empty-value validation, and
`newRotatedTokenStore` accepts any JSON that unmarshals. Measured:

```
store file {"rotated":{"agent-a":""}}, tokenless server, --require-api-auth:
  head (guard present):  "" -> 401 | "Bearer " -> 401 | "Bearer anything" -> 401
  guard deleted:         "" -> 401 | "Bearer " -> 200   <-- BYPASS
```

So the guard is the sole barrier on the load path, not pure decoration. It is still **not a
live hole**: no code writes `""`, and reaching it needs write access to the server's own
0600 credential file — an attacker holding that already owns the fleet. Non-blocking,
carried. The artefact's sentence should be corrected to "no in-code producer; the persisted
store is not validated on load, so the guard is the only barrier there".

## 5. Non-blocking: the HTTP no-regression control is masked by the fall-through

Both cells were supposed to prove A2 was not implemented by accident. Measured against an
A2-shaped predicate (`if false`, and `s.token == "" && false`):

```
--- PASS: TestP3125A_TokenlessAuthOffStillAdmits
--- FAIL: TestP3125A_TokenlessWSAuthOffStillUpgrades
```

The WS control bites; the HTTP control does **not**, because `checkAPIAuthWithHeader`
(`server_token.go:205` function, fall-through at `:218`) admits on `if !s.requireAPIAuth { return true }` after
`isValidToken` fails. With the flag unset, HTTP admission survives any predicate change, so
that cell pins end-to-end HTTP admission but not the predicate's tokenless short-circuit.
The unit's regression risk is still covered — by the WS cell — so this is a note on what the
cell proves, not a hole. Carried: the artefact's "both PASS" is stronger than the measurement
supports for the HTTP half.

---

## 6. Census spot-check (E1) — not decorative

Read at bc31d12: `server.go:1147` = `if s.isValidToken(r.Header.Get("Authorization")) {`
(inside `checkOperatorAuth`'s legacy fallback), `server_token.go:162` =
`if s.isValidToken(authHeader) {` (inside `checkAPIAuthWithHeader`), `api_v1.go:106` =
`if s.requireAPIAuth && !s.isValidToken(...)`, `api_v1.go:113` = `if !s.requireAPIAuth {`,
`server_ws.go:150` = `if !s.isValidToken(authHeader) {`. Every cited line is what the artefact
says it is. The "one predicate, five entry sites" framing holds (four direct call sites; the
fifth entry is `checkAPIAuth`, which reaches it at :162).

## 7. Suite honesty

Re-read the author's own two logs on disk and ran the set comparison myself:

```
head  p3125a_FULLPKG_head.log   : 11 distinct FAIL rows
base  p3125a_base_redset.log    : 11 distinct FAIL rows
diff  -> identical set (empty)
grep -c P3125A p3125a_FULLPKG_head.log -> 0
```

The full package suite is not clean and the artefact says so. Zero new reds, set-identical,
and the new cells are not in that log at all (they ran separately), which is consistent with
the artefact's account. The P1904/P19R26/P2107-8 cluster is pre-existing, untouched here.

`gofmt -l` flags `internal/server/server_token.go` — **and the bc31d12 blob identically**
(12 hunks each: import grouping + the file's pre-existing double blank lines). Pre-existing
tree-wide, not introduced by this unit; the added code sits inside hunks the base already
had. Not a finding.

---

## 8. Minimal fix list

1. **Pin the extras guard.** In `p3125a_tokenless_corner_test.go`, add a cell (or extend
   floor 1) that calls `srv.SetExtraTokens([]string{"rollover-token"})` on the tokenless
   fixture with `--require-api-auth` set, then asserts `GET /api/agents` with the literal
   header `"Bearer "` is **401** and with `"Bearer rollover-token"` is 200 (the real extras
   token must still admit, or the cell proves a blanket refusal instead). Verify the pin by
   deleting `t != ""` — the new cell must red. Two lines of fixture, one assertion pair.
2. **Correct artefact §1** — the extras hole is not covered by the `empty bearer` row; say it
   is closed by the guard and pinned by the cell added in (1).
3. **Correct artefact §1/§4 on the rotated guard** — replace "NO reachable producer" with
   "no in-code producer"; note `rotatedTokenStore.postLoad` does not reject an empty row, so
   the guard is the only barrier on the persisted-load path. (Optional: validate non-empty
   rows in `postLoad`; not required for this unit.)

Open item carried (does not block the unit): the rotated guard stays unpinned after fix (1);
if the author prefers, add one assertion against a `{"rotated":{"id":""}}` store file in
place of (3)'s text correction. Either closes the finding; the text correction is the
minimum.

---

## 9. Scope and hygiene

No product byte written; `wt-p3001` porcelain empty and index empty at close (verified after
all runs). Nothing rotated, no container touched, no process restarted. All mutations and
probes ran in `/opt/data/tmp/p3125ag` (`.git` removed) and are deleted; the head
`server_token.go` there was restored byte-identical (`f80aa220…`) after every mutation.

Adjacent, out of scope: A2 remains unimplemented by design (ruling), and the 11 pre-existing
full-suite reds stay with their owners.
