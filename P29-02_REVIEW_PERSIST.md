VERDICT FIX-FIRST /opt/data/tmp/probe123/wt-p2835 22c0a01991bdbf579630f7cefe209e0d7b3084f1 P2835 10 PASS / 0 FAIL, pkg 11 FAIL both heads (set-identical, my runs)

# P29-02 — independent review of P28-35 (forward policy durability) at 22c0a01

reviewed_by: reviewer
verdict: FIX-FIRST
verdict_sha_of_head: 22c0a01991bdbf579630f7cefe209e0d7b3084f1
base: 833e524d85c62a89a0ae0820bbc0f873357dae32 (ancestor of HEAD: `git merge-base --is-ancestor` exit 0, MEASURED-BY-ME)
artefact of record under review: P28-35_PERSIST.md, 249 lines, sha256 810724c24fe2 (MEASURED-BY-ME)
scope of this leg: review only. Product tree wt-p2835 untouched, porcelain empty at 22c0a01 before and after.

Line-one identity: I am REVIEWER. I did not write P28-35 and did not fix it. All mutations ran on
copies under /opt/data/tmp/p2902/. No commit to the product tree, no artefact patched.

## Verdict in one paragraph

The mechanism is real and every load-bearing mechanism claim survived my own runs: I rebuilt both
binaries from source, reproduced the falsifying base sequence and the green head sequence on live
processes, reddened all five acceptance cells by mutation, and reproduced the 11-FAIL attribution
parity with a set diff of exit 0. **The FIX-FIRST is on the artefact of record, not the code**: the
document contradicts itself (`:181` claims 814 `--- PASS`; `:225` states no total-PASS number is
quoted because the suite ran without `-v`), and the log settles it against `:225` — the invocation
on line 1 of `p2835scripts/make_test.txt` is `go1.23.12 test ./... -v -count=1` and the log holds
exactly 814 top-level `--- PASS` lines. The number is real; the disclaimer is false. One paragraph
deleted clears it. A document of record that asserts a falsehood about its own evidence is precisely
the class this family keeps producing, and the release decision cites this document, so it is not
adjudicated away as cosmetic.

## (1) THE CONTRADICTION — :181 TRUE, :225 FALSE

MEASURED-BY-ME, from the log the artefact's own numbers come from:

```
$ head -1 p2835scripts/make_test.txt
/opt/data/go/bin/go1.23.12 test ./... -v -count=1
$ grep -cE '^--- PASS: '   p2835scripts/make_test.txt   -> 814
$ grep -cE '^[[:space:]]+--- PASS: ' p2835scripts/make_test.txt -> 135   (subtests, not the total)
$ grep -cE '^--- FAIL: '   p2835scripts/make_test.txt   -> 11
$ grep -cE '^=== RUN'      p2835scripts/make_test.txt   -> 962
```

814 = top-level PASS, 962 RUN, 11 FAIL. `:181` is correct and correctly counted. `:225`
("The suite ran without `-v`, so `--- PASS` lines are absent") is false on the same file: the log's
first line carries `-v -count=1` and the PASS lines are present in it. The parent's diagnosis is
CONFIRMED (stale disclaimer, true number) and I refuted the alternative — the number cannot be
arithmetic coincidence because the PASS lines are physically in the log.

Falsifiability: this claim fails if a `--- PASS` count under `-v` differs from 814, or if the log's
invocation line lacks `-v`. Both checked directly. Note the count is only correct on `^--- PASS: `
anchored at column 0; the 949 figure a naive `grep -c -- '--- PASS'` returns includes the 135
subtests and is how a reviewer could "disprove" a correct number.

INHERITED, not re-derived by me: that the whole-repo suite on a fresh host again yields 814. I did
not re-run `./...`; I re-ran the `internal/server` package at both heads myself (below) and counted
the log. The 814 number itself is inherited from the parent's log; its internal consistency and its
invocation are MEASURED-BY-ME.

## (2) THE FALSIFICATION, REBUILT FROM SOURCE — HOLDS

I did not cite base_seq.txt. I copied base (833e524) and head (22c0a01) out of the worktree, removed
the copied `.git` gitlinks first so a build could not touch wt-p2835's gitdir, and built both:

```
$ env -u GOPATH GOFLAGS=-mod=vendor go1.23.12 build -o probe-base ./cmd/probe   # BASE_BUILD=0
$ env -u GOPATH GOFLAGS=-mod=vendor go1.23.12 build -o probe-head ./cmd/probe   # HEAD_BUILD=0
```

BASE binary, live process, real HTTP, SIGKILL restart (my run, ports 7821):

```
VERSION: PROBE v1.20.4
POST  : {"agent":"survivor","applied":false,"note":"policy persisted; takes effect at next arrival: no uplink configured: relay_all cannot take effect on a chain root","ok":true,"policy":"relay_all"}
GET1  : {"agent":"survivor","ok":true,"policy":"relay_all"}
LIST1 : {"count":1,"ok":true,"policies":{"survivor":"relay_all"}}
DISK  : NO forward_policies.json
GET2  : {"agent":"survivor","ok":true,"policy":"local"}
LIST2 : {"count":0,"ok":true,"policies":{}}
2026/11/29 17:57:41 [forward] policy relay_all for survivor persisted; live apply deferred: ...
```

HEAD binary, same script (port 7822):

```
POST  : ... "note":"policy persisted to /opt/data/tmp/p2902/runhead/data/forward_policies.json; ..."
DISK  : {"version":1,"updated_at":"2026-11-29T17:57:42Z","policies":{"survivor":"relay_all"}}
GET2  : {"agent":"survivor","ok":true,"policy":"relay_all"}
LIST2 : {"count":1,"ok":true,"policies":{"survivor":"relay_all"}}
2026/11/29 17:57:43 [forward] loaded 1 persisted policies from .../forward_policies.json
```

All four reported symptoms reproduce at base and are gone at head, MEASURED-BY-ME. `count:0` + `local`
+ no file + a log saying "persisted" at 833e524; `count:1` + `relay_all` + the document + a load line
naming the path at 22c0a01. The load line is emitted before the health endpoint answers, which is the
observable form of "loaded before a listener is acquired".

Falsifiability: this pair fails if the base binary persists anything, or if the head reads back
`local`. Both directions exercised on real processes, not harness fakes.

INHERITED and only spot-carried: the exact text of the parent's two transcript blocks. I re-ran one
full leg on each side myself; I did not re-run their port or their temp path, and my timestamps and
pids differ (which is why they are not cited here).

## (3) CELL B — DISCLOSED GAP IS HONEST AND ADEQUATELY BOUNDED. NOT A BLOCK.

The artefact says at `:115-119`, in the Acceptance B section itself and not buried: "Live-B status:
NOT MEASURED at process level", with the concrete reason (`cmd/probe serve` has no forward-uplink
flag; `SetUplinkForwardTarget` is reached only through `peers.go:523` adoption). I verified that
reason myself rather than accepting it: the only non-test caller of `SetUplinkForwardTarget` is
`peers.go:523` inside `applyPeerUplink`, and `cmd/probe/serve.go` defines no uplink flag — its only
related knob is `--relay-status`, which is a topology display value, not a forward target. The
disclosure is accurate about its own cause.

What is actually bounded, and why it is enough for this unit's defect:

- The operator-visible defect was a restart reverting the row. That is the READ path
  (`GET /forward-policies`, agent reads `local`), and I proved it live at process level on both
  binaries. The live gap is only in the *enforcement* half.
- Enforcement after restart is proved in-process with real WebSockets and real HTTP, and the cell
  asserts the thing that could silently rot — `forwardPolicyFor("after-restart") == relay_all` on the
  second server, plus the upstream registry row `relay/relay-ds/after-restart`. It does not merely
  read a map: it dials a client and waits for the upstream to hold the row.
- The cell BITES. My mutation M_B_LOAD_NOCOPY (loader validates but never adopts the rows) reddens
  it with `resolved policy for the first arrival = "local", want "relay_all"` — so it is not a
  decoration around an adopted map.
- The remaining distance between in-process and live is one function: `forwardArrival` calls
  `forwardPolicyFor`, which reads the map the constructor filled. That chain has no process-dependent
  step; the process-level element (load happens at construction) is separately proved live by the
  head run's load line.

Judged honestly: the gap is named, its cause is verified true, its blast radius is stated (rig task,
not a code change), and the half that would hide the original defect is covered live. Reasoned to a
conclusion rather than averaged: ACCEPT, carry as the stated open item. It would block if the live
read path were also unproven, or if the in-process cell asserted only a map lookup — neither holds.

## (4) THE RED CONTROLS ALL GO RED — including the two the killed leg never finished

Every mutation ran on a scratch copy of 22c0a01 (/opt/data/tmp/p2902/mut); the product tree was never
written. Full transcript: /opt/data/tmp/p2902/mutations_myrun.txt.

| Mutation | Target cell | Result |
|---|---|---|
| M_C_TOLERANT_LOAD — malformed doc warned and ignored (pre-unit shape) | `CorruptFileRefusesToServe` | **FAIL** (test times out; Start no longer returns) |
| M_D_WRITE_IGNORED — `saveForwardPoliciesLocked` error swallowed | `WriteFailureIsNotSuccess` | **FAIL** `:252` "toggle reported success with an unwritable store dir: HTTP 200 ... policy:local" |
| M_A_SAVE_NOOP — setter claims a write, never writes | `PolicySurvivesRestart` | **FAIL** `:78` "no such file or directory" |
| M_AR_GLOBAL_MAP — empty registry path leaks to a shared temp file | `NoPersistenceRevertsOnRestart` | **FAIL** `:128` "note claims a persisted path with no store dir" |
| M_B_LOAD_NOCOPY — validated, never adopted | `ForwardingWorksAfterRestartWithoutRetoggle` | **FAIL** `:163` "= \"local\", want \"relay_all\"" |

The two the killed leg was mid-way through are now closed:

- `TestP2835_CorruptFileRefusesToServe` — can fail, and I also proved the *defect* it guards at
  process level, which the in-process red only implies. Mutant binary with M_D-style Start bypass
  (`false && err != nil`) over `{ this is not json`:
  `PROCESS_ALIVE=YES PORT=YES LIST : {"count":0,"ok":true,"policies":{}} HEALTH: 200` — every policy
  silently `local` while the process serves. Unmutated head on the same corrupt file:
  `PROCESS_ALIVE=NO PORT=NO`, exit 1, path named twice, file byte-identical
  (md5 8c3e94a931d0815a6418728c4223569e before and after). The guard is load-bearing.
- `TestP2835_WriteFailureIsNotSuccess` — **EXECUTED, not skipped.** I ran as uid 10000 (hermes), not
  root, so `os.Geteuid()==0` is false; the skip branch was not taken, and the mutation above reddened
  it from the executed path (a skipped cell cannot produce that FAIL line). Live process on the same
  page: `toggle POST` → HTTP 500, `"persisted":false`, `"applied":false`, in-memory GET still
  `relay_all`, on-disk row still `relay_all`.

One quality note, non-blocking: M_C reddens cell C by **hanging** (60s timeout), because the mutant
falls through into `ListenAndServe` rather than returning. It does red the suite, but it does so
without a self-explaining assertion line. If anyone re-introduces exactly that regression, CI pays a
timeout in a package that already runs ~300s. Not a defect in the shipped code.

## (5) SCOPE — FOUR FILES, ONE COMMIT, NOTHING FORBIDDEN

MEASURED-BY-ME (`git diff --name-status 833e524..22c0a01`, `rev-list --count` = 1):

```
A  internal/server/forward_persist.go
M  internal/server/forward_toggle.go
A  internal/server/p2835_forward_persist_test.go
M  internal/server/server.go
4 files changed, 645 insertions(+), 10 deletions(-)
```

Only those four moved. On the forbidden list, I grepped the diff rather than trusting the table: no
`+`/`-` code line touches `forwardAll`, sealed-frame, admission, or the action vocabulary — the only
hits are comments in the new files and three test assertions that *pin* `--forward-all`. `--forward-all`
is defined only in `cmd/probe-server/main.go:54` and is absent from `cmd/probe/serve.go`, so the
artefact's point 4 ("cmd/probe does not define it") is true. `IsValidForwardAction` sits at
`forward_toggle.go:46`, above the first hunk at `:239`, and is not in the diff — the vocabulary is
untouched. 65 non-comment added lines across the two product files.

## (6) ATTRIBUTION BY MY OWN RUN — 11 = 11, SET-IDENTICAL

I did not copy the artefact's table. I ran the whole `internal/server` package at both heads on my own
copies, sequentially per head but concurrently with each other:

```
base 833e524 : FAIL  internal/server  355.257s   11 FAIL
head 22c0a01 : FAIL  internal/server  358.997s   11 FAIL
diff of sorted names (timings stripped) -> DIFF_EXIT=0
```

The set, from my run: CredentialExec_Negatives, CredentialExec_RedactsAllSinks,
P1904_CredentialsGetBodiesNeverCarryToken, P1904_RotateAgentEndToEnd,
P19R26_PostRestartIdempotentRerotate, P19R26_RestartKeepsRotatedToken,
P19R26_RotationsPersistIncrementally, P2107_RotationReformsOneNodeOnly, P2108_DeadHopStaysNamed,
P2108_TwoHopChain, P818ExecRefusesMismatchedJobClaim. Zero P2835 names among them, at either head.

Honest divergence from the artefact: my durations (355s/359s) are longer than the parent's
(310.553/319.934/309.536) because I ran the two heads in parallel on a 6-core host. Duration is not
load-bearing; the name set is, and it is identical. I did not reproduce the parent's third
(re-verify) run — two are enough for a set comparison, and a third would not change the verdict.

P2835 selection at head, my run: **10 PASS / 0 FAIL, `ok 1.449s`**; and under `-race`,
`ok 2.702s`, 10/10, no DATA RACE (the artefact's `-race` figure was over five forward families at
6.501s — INHERITED; mine covers the P2835 set only, MEASURED-BY-ME).

## SHAPE

SHAPE reuse internal/server/atomic_write.go:writeFileAtomic — the new persistence path does not author
a second write discipline; it calls the existing temp+fsync+rename+dir-fsync helper, which is the
right call and is what makes "no partial document" true by construction rather than by test.

SHAPE parallel internal/server/forward_persist.go:forwardPoliciesPath vs internal/server/servers.go:serversPath
— the "<ENV override> else <dir of registry.savePath> else <fallback>" store-path rule now exists twice
in one package, and the two sites DIVERGE at the fallback: `serversPath` returns
`filepath.Join(os.TempDir(), "probe-servers.json")` while `forwardPoliciesPath` returns `""` meaning
"persistence disabled". The divergence is deliberate and documented at `forward_persist.go:53-56`, and
I think it is the right one (a policy document written to a shared temp path would be worse than none),
but it is a real second copy of a rule that can drift — a future edit to the store-dir convention
touches one site and silently misses the other. Non-blocking; named so the next reader sees it.

## Gates I ran (all MEASURED-BY-ME unless marked)

- build ./cmd/probe at both heads: exit 0 (the repo's pinned `/opt/data/go/bin/go1.23.12`, `env -u GOPATH`,
  `GOFLAGS=-mod=vendor` — a bare `go` on this host resolves GOPATH==GOROOT and dies inside `runtime/*`).
- P2835 selection at head: 10/10 PASS, `ok 1.449s`; `-race` 10/10 `ok 2.702s`, no DATA RACE.
- Full `internal/server` package at both heads: 11 FAIL each, sorted-name diff exit 0.
- `make test` 814 PASS / 962 RUN / 11 FAIL log: counted directly; the 814 number is INHERITED, its
  consistency and its `-v -count=1` invocation are verified.
- `make build` / `make vet` exit 0 and the `-race` over five families at 6.501s: INHERITED (E4 as
  evidence, not load-bearing — my own build and race gates above carry the same weight for this unit).

## Falsifiability ledger (every claim, marked)

| Claim | Mark | Fails if |
|---|---|---|
| base 833e524 is an ancestor of 22c0a01 | MEASURED-BY-ME | `merge-base --is-ancestor` non-zero |
| base loses relay_all on SIGKILL restart, no file, log says "persisted" | MEASURED-BY-ME | base persists or reads back relay_all |
| head keeps relay_all across restart and names the path in the load log | MEASURED-BY-ME | head reads `local` or writes no document |
| corrupt document refuses to serve, exit 1, nothing listening, file untouched | MEASURED-BY-ME (live + in-process) | a listener answers 200 or the file changes at load |
| a failed write is not success (500, unchanged memory, unchanged disk) | MEASURED-BY-ME (live + mutation) | HTTP 200 with a read-only store dir |
| all five acceptance cells can go red | MEASURED-BY-ME (5 mutations) | any mutation leaves its cell green |
| cell D executed rather than skipped | MEASURED-BY-ME (uid 10000; skip branch not taken) | `--- SKIP` under root, or no FAIL from the mutant |
| 11 FAILs are the identical set at base and head | MEASURED-BY-ME (diff exit 0) | any name differs |
| scope is those four files and one commit | MEASURED-BY-ME | any other path in name-status |
| forbidden areas untouched | MEASURED-BY-ME (diff grep + `IsValidForwardAction` above the hunks) | a code line in the diff touching them |
| `:181`'s 814 PASS is real | MEASURED-BY-ME for the log's content, INHERITED for the run | log invocation lacks `-v`, or top-level PASS != 814 |
| `:225`'s "ran without -v" is false | MEASURED-BY-ME | the log lacks PASS lines or `-v` |
| Cell B live gap | INHERITED disclosure, cause MEASURED-BY-ME | a `cmd/probe` uplink flag exists, or another caller of `SetUplinkForwardTarget` |
| `-race` 6.501s / `make build` 0 / `make vet` 0 | INHERITED | not load-bearing; my own build+race gates above cover the unit |

## Non-blocking observations

1. `SetForwardPolicy` holds `forwardMu` across `writeFileAtomic`, which fsyncs the file and the
   directory. `forwardPolicyFor` takes the read lock on the arrival path, so a policy write stalls
   arrivals for the length of an fsync. Correctness is fine (that is the price of "disk and memory
   agree, or the call failed"); it is a latency note for the operator-action path only, and an
   operator action is rare.
2. Cell C's red form is a hang, not an assertion (see (4)).
3. The `Version` field in `forwardPolicyDoc` is written and never read. `servers.go` upgrades
   `doc.Version` on load; `forward_persist.go` does not, so a future v2 reader would need the
   migration path it currently lacks. Not a defect today — no v2 exists.
4. `forwardPoliciesPath` resolves beside the registry, so a deployment running the documented
   `cmd/probe` default (`/tmp/probe-registry.json`) persists policies into `/tmp`. That is consistent
   with `serversPath`'s existing rule, so it inherits the convention rather than introducing a new
   hazard — but it means "durable" is only as durable as the registry's directory.

## The one required fix

**F1 (blocking, artefact only).** `P28-35_PERSIST.md:225` — delete "The suite ran without `-v`, so
`--- PASS` lines are absent and no total-PASS number is quoted here rather than guessed from
arithmetic." and leave `:181` standing. It is false about the log that produced the adjacent numbers
(the invocation is `-v -count=1`, 814 top-level PASS lines are present) and it contradicts `:181`
twelve lines earlier, inside the section titled "Acceptance E — suite, exact numbers". Nothing else
changes: no code, no test, no re-measure required, because the number it disclaims is already correct
and already evidenced.

After that one deletion the artefact matches its evidence and this verdict converts to PASS without
re-running anything.

## Open item (carried, not created by me)

Live two-hop process proof of Acceptance B is unmeasured at binary level — judged honest and
adequately bounded in (3). Filling it is a rig task (peers API adoption with a sealed peer token),
not a code change, and it does not gate this unit.

## What I did not do

I did not patch the product tree, P28-35_PERSIST.md, or P28-35_CLOSE.md. I did not re-run the
whole-repo `./...` suite (my package-level runs at both heads carry the attribution claim). I did not
reproduce the parent's third re-verify run or its five-family `-race` figure, both marked INHERITED.
Every mutation lives under /opt/data/tmp/p2902/; the product worktree was copied with its `.git`
gitlink removed before any build or `git` command ran in it, so no copy could move wt-p2835's HEAD.
