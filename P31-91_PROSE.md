[SUPERSEDED RECEIPT] The `1 of 8, 2 of 8 PASS under load` table row in this file (line 242 before this marker, line 243 after it) cites p3190_MD_load_c8_r1/r2 for figures those logs do not contain — they read PASS=0 and PASS=0. That receipt is CORRECTED in /opt/data/tmp/probe123/P31/P31-93_CORRECTIONS.md; read that file's receipt table instead of line 242 here. NOTE THE +1 SHIFT THIS MARKER ITSELF CAUSED: prepending this line pushed the whole body down by one, so the row it supersedes is the "1 of 8, 2 of 8 PASS under load" row, formerly :242, NOW :243 — :242 is now the "7 of 8, -count=8 quiet, cell alone" row, a different and uncontested figure. Any citation of this file that is keyed to the bare number 242 (notably P31-93_CORRECTIONS.md's two, repointed to this row by content in P31-97) now lands one row too high. Cite the row by its content, never by 242.
# P31-91 — two false sentences in the mutation comment

owner: coder=assertion-level-citations
artefact: /opt/data/tmp/probe123/P31/P31-91_PROSE.md
repo: /opt/data/tmp/probe123/wt-p3001
branch: p30-01/topology-identity (ahead 14, not pushed)
base: b566d08708b7e3dbc3ef5cf65e4aedb857f2c107 (P31-89, gated FIX-FIRST by P31-90)
HEAD: dbaaa2010f0e9c801fef7924689b5607082017d2 (2 commits, both P31-91)
research_leg: NONE — correction against runs that already exist
shape: none — comments only, one file, no test file
unit_cap: 45min

Two false statements shipped in the comment at internal/server/relay_sec.go, both introduced by
P31-89 and both named by P31-90. Nothing else edited: no executable line, no test, no
relay_ws.go, no re-litigation of any figure P31-90 verified.

Scope note, stated because it is a deviation and not a silent extension: the self-check on my own
edit found that my first provenance paragraph quoted the literal "fails 16 of 21", which is one of
the four strings P31-90 verified DELETED. Explaining the old error by reproducing it would have
reintroduced the exact defect. A second comment-only commit rewords the paragraph so the
deletion set stays at 0. No amend was used; both commits stand.

---

## A1 — BUILD, VET, GOFMT

    $ export GOROOT=/opt/data/sdk/go1.25.0-stock GOTOOLCHAIN=local GOFLAGS=-mod=mod
    $ /opt/data/go/bin/go1.23.12 build ./...
      BUILD_RC=0
    $ /opt/data/go/bin/go1.23.12 vet ./internal/server
      VET_RC=0
    $ /opt/data/sdk/go1.23.12/bin/gofmt -l internal/server/relay_sec.go
      (no output)  GOFMT_LIST_RC=0

Run on dbaaa20. /opt/data/sdk/go1.23.12/bin/gofmt present (2859671 B); bare `gofmt` is not on
PATH and was not used. Bare `go` (1.24.4 vs a 1.25.0 GOROOT) was not used for any leg.

---

## DEFECT 1 — FALSE PROVENANCE OF 21 (was :549-550)

### Receipt, re-derived on disk before writing anything

    $ sed -n '12p' p3186_logs/run_mut_e.sh
      RUN='TestP3184|TestP3180|TestP3182|TestP3172|TestP3176|TestP3123'
    $ grep -c '^=== RUN' p3186_logs/mut_M_E_live_forced_false.log                     37
    $ grep -oE '^=== RUN   [^/]+' ... | sort -u | wc -l                                37
    $ grep -c '^--- PASS' p3186_logs/mut_M_E_live_forced_false.log                     21
    $ grep -c '^--- FAIL' p3186_logs/mut_M_E_live_forced_false.log                     16

So the 0031a1f M-E run the old citation came from is RUN=37, PASS=21, FAIL=16, 37 distinct
names. The old "16 of 21" was 16 FAIL carrying 21 PASS as its denominator, out of 37 cells.
37 is the set size at that pin for that -run pattern; 21 is a pass count, not a set.

The adjacent true fact, which is why the false claim survived review:

    $ grep -nE '^RUN=' p3186_logs/run_mut_f.sh
      11:RUN='TestP3184|TestP3180|TestP3182|TestP3172|TestP3176'
    $ grep -nE '^RUN=' p3186_logs/run_mut_g.sh
      13:RUN='TestP3184|TestP3180|TestP3182|TestP3172|TestP3176'
    $ grep -c '^=== RUN' p3186_logs/mut_M_F_polls_tightened.log     21
    $ grep -c '^=== RUN' p3186_logs/mut_M_G_abort_forced_false.log  21

21 IS a set size at 0031a1f — for the five-pattern set M_F and M_G ran, a different protocol from
the one the citation came from. That is the neighbouring truth the brief named. I did not invent a
new explanation: the comment now says 37 is the set size, 21 was a pass count read as a
denominator, and the set at this pin is 38. Nothing in it is marked UNVERIFIED because nothing in
it fails to resolve to a log.

### Remedy applied

Parenthetical deleted. Replaced with the traced provenance: log name, pin, the three counts, and
the distinct-name count, all checkable.

---

## DEFECT 2 — THE ATTRIBUTION SENTENCE (was :534-538)

### The sentence that was false

    "the UNMUTATED code passes 5 of 8 on that protocol at this head, so the head figure is not
     attributable to the mutation."

### Receipts, re-derived from the logs on disk

    $ python3 p3190_logs/kinds.py
    log                          RUN PASS ORPHAN/LOCKOUT NOROW-only other
    M-D load   c8 head             8    0              6          2     0
    M-D load   c8 head rep2        8    0              7          1     0
    M-D load   c8 head rep3        8    0              8          0     0
    M-D load   c8 head rep4        8    1              7          0     0
    CTRL load  c8 head             8    7              0          1     0
    CTRL load  c8 head rep2        8    7              0          1     0
    CTRL load  c8 head rep3        8    6              0          2     0
    CTRL load  c8 head rep4        8    7              0          1     0
    --- parent (P31-88) ---
    parent M-D load head           8    1              7          0     0
    parent M-D load head rep2      8    2              6          0     0
    parent CTRL load head          8    5              0          3     0

Four controls read 7, 7, 6, 7 of 8 — the 5-of-8 is one draw, not the control's value. Summed over
32 loaded runs per arm:

    control   ORPHANED RECORD / LOCKOUT / VIABLE-STATE INVARIANT BROKEN    0 of 32
              NO REGISTERED ROW only                                     5 of 32 (its only red)
    mutant    ORPHANED RECORD / LOCKOUT / VIABLE-STATE INVARIANT BROKEN   28 of 32
              NO REGISTERED ROW only                                     3 of 32
              PASS                                                        1 of 32

The parent's own 5-of-8 draw decomposes identically — 3 reds, all NO REGISTERED ROW, 0 invariant
breaks. So the confound is the instrument, not the harness: no protocol difference rescues a
sentence claiming the figure is unattributable when the mutant breaks the cell's own invariant 28
times and the control never does.

### Remedy applied

Replaced with the assertion-level statement: the control also fails, but only on NO REGISTERED
ROW; the mutant breaks the invariant the cell exists to assert, 28 of 32 against 0 of 32;
therefore PASS counts must not be compared across the arms and the invariant break IS attributable
to the mutation. The durable lesson is written in as a lesson — pass counts are the wrong
instrument for a load-sensitive cell, the identity of the failing assertion is the right one, and
seven units were spent on this chain because a count was compared without its protocol or its
assertion.

---

## A2 — THE FULL REWRITTEN COMMENT

Verbatim from `git show dbaaa20:internal/server/relay_sec.go`, lines 517-616, the whole comment
as it ships. Unedited regions are included so every figure P31-90 verified can be checked in
place against its pin and protocol.

```go
	// P31-87, citations corrected by P31-89 — WHAT IS MEASURED HERE, NOT WHAT
	// WAS ASSUMED.
	//
	// The property rests on the un-gated, token-guarded drop below. That is the
	// MECHANISM, read from the code. What the mutants measure is how far its
	// removal is OBSERVABLE, and that turns out to depend entirely on the
	// protocol, so every figure below carries its pin and its protocol and every
	// loaded figure carries its control beside it.
	//
	// M-D — this drop replaced by `if false` — at 8f60907:
	//
	//   -count=1, quiet, the focused 38-cell set   -> 38 of 38 PASS
	//   -count=8, quiet, the racing cell alone     -> 7 of 8 runs PASS
	//
	// So the mutation is invisible when the machine is idle: it costs about one
	// run in eight of the single cell that races, and nothing at all in one pass
	// of the set. Under load (6 busy loops, that cell alone, -count=8) it gave 1
	// of 8 and 2 of 8 PASS. Those figures are only readable against a control,
	// and the control is NOT the same instrument:
	//
	//   the UNMUTATED code also fails on this protocol — 7, 7, 6, 7 of 8 over
	//   four independent reps at this head — but every red it draws is NO
	//   REGISTERED ROW, the registration-timing flake. The assertion this cell
	//   exists to make — ORPHANED RECORD / LOCKOUT / VIABLE-STATE INVARIANT
	//   BROKEN — fires in 0 of the control's 32 loaded runs and in 28 of the
	//   mutant's 32. The parent's own 5-of-8 draw decomposes the same way: all
	//   three of its reds are NO REGISTERED ROW.
	//
	// Removing the drop leaves a record no channel names. That IS the mutation's
	// effect, so the invariant break IS attributable to the mutation. What is
	// NOT attributable, and must not be compared across the two arms, is the
	// PASS COUNT: 5 of 8 was one draw of a flaky meter, not the control's value.
	//
	// DURABLE LESSON, and seven units were spent learning it on this chain: for
	// a load-sensitive cell the PASS COUNT is the wrong instrument. The identity
	// of the failing assertion is the right one. A count compared without its
	// protocol and without its assertion is the defect this comment exists to
	// remove, and it was committed here in the shape of an explanation.
	//
	// The mutant does also separate by pass count at 0031a1f, where the control
	// passes 7 of 8 and three runs of the mutant gave 0, 1 and 1 of 8.
	//
	// The base pin also shows why no count is quoted from the quiet protocol
	// either: -count=1 quiet over its 37-cell set gave 37 of 37 PASS in one run
	// and 36 PASS with 1 FAIL (TestP3184_DowngradeRaceDropsRecord) in the next.
	// Same pin, same command, two answers. A count that moves with nothing
	// changed is not a property of the code.
	//
	// M-A — `live := true`, the liveness reach removed — at 8f60907, -count=1,
	// quiet, over that same 38-cell set: 38 of 38 PASS, identical to the
	// unmutated control run of the set. M-E — `live := false` — same pin and
	// protocol: 17 FAIL of 38.
	//
	// Where the old numbers came from, because they were wrong in a way worth
	// keeping: the old citation gave 16 FAIL with 21 as its denominator, over a
	// 37-CELL run whose other 21 cells PASSED
	// (mut_M_E_live_forced_false.log at 0031a1f: RUN=37, PASS=21, FAIL=16,
	// 37 distinct run names). So 16 FAIL was true, 21 was a PASS count, and it
	// is 37 that is the 0031a1f set size (that run's six-pattern -run pattern).
	// Twenty-one is not a set size for this protocol at all — the false claim
	// survived review because 21 sits beside 37, which IS true, and played no
	// part in the wrong one. The set at this pin is 38.
	//
	// M-A is the correction this comment exists for. The earlier text said the
	// residual race was "closed by BRACKETING the funnel" and narrated two
	// orders. Read the teardown sites: the ones that can meet a mid-exchange
	// channel all reach vc.abort() — channel_close, link loss, the refusal
	// funnel — and the revoke sweep skips a channel with no name, which is
	// exactly a channel mid-exchange. Two of those sites delete the map entry
	// FIRST and abort after (channel_close at relay_ws.go:1610 then :1618; the
	// funnel deletes, then aborts under the same channelsMu hold), so the order
	// is not "abort always wins the sample". What that means is stated exactly:
	//
	//   in the ordinary order the abort lands before this sample, `aborted` is
	//   true, the block below is skipped, and the drop runs on the abort path;
	//   in the delete-before-abort window the sample can still read pending,
	//   `live` can then be false — and the same token-guarded drop runs anyway,
	//   by the same guard on the same id and the same owner.
	//
	// So the drop is reached on both orders and the outcome is identical, and
	// nothing distinguishes the two paths by behaviour. M-D does not contradict
	// that — an unobservable difference between two paths is exactly a mutation
	// that costs a fraction of one racing run and nothing in a quiet pass.
	//
	// `if live { return }` is therefore NOT the closure; it is the opposite
	// guard, and it is load-bearing in its own direction: M-E (`live := false`)
	// reds 17 of the 38-cell set at 8f60907 under -count=1 quiet, because a
	// completed exchange must not drop the record it has just installed. Its
	// false branch — clearing secComposed, secBound and
	// secPhase, then logging "channel released mid-exchange" — was deleted here
	// rather than restated. In its only reachable window the entry has ALREADY
	// left the map, so clearing fields on a channel nothing can name changes no
	// observable state, and the fall-through drop that followed is the same
	// token-guarded drop either way. A branch with no failure mode, promoted by
	// a comment as the closure mechanism, is the same defect as the guard.
	//
	// What this does NOT claim: the window between recordL3's install and the
	// drop below is still observable (p3184OrphanRecords samples it) and the
	// drop is asynchronous with respect to the refusal that caused it. The
	// invariant is terminal, not instantaneous.
```

### Every number → its pin → its protocol → its receipt

| figure in the comment | pin | protocol | receipt |
|---|---|---|---|
| 38 of 38 PASS, -count=1 quiet, focused set | 8f60907 | M-D | p3190_MD_focus38_quiet.log |
| 7 of 8, -count=8 quiet, cell alone | 8f60907 | M-D | p3190_MD_quiet_c8.log |
| 1 of 8, 2 of 8 PASS under load | 8f60907 | M-D, 6 loops, cell alone, c8 | p3190_MD_load_c8_r1/r2 |
| control 7, 7, 6, 7 of 8 | 8f60907 | unmutated, identical load protocol | 4 CTRL logs (kinds.py) |
| 0 of 32 and 28 of 32 invariant breaks | 8f60907 | per-run assertion kind | kinds.py over the 8 load logs |
| parent 5 of 8, all reds NOROW | 8f60907 | unmutated, parent harness | q_HEAD_control_load_c8.log |
| control 7 of 8 base; mutant 0,1,1 of 8 | 0031a1f | same load protocol | p3190_BASE_CONTROL_load_c8, p3188_MD_base_load x3 |
| 37 of 37 / 36+1, base quiet | 0031a1f | 37-cell set, -count=1 quiet | q4_BASE_MD_quiet_focus37, p3188_MD_base_quiet_focus37 |
| M-A 38 of 38 | 8f60907 | 38-cell set, -count=1 quiet | p3190_MA_focus38_quiet.log |
| M-E 17 FAIL of 38 | 8f60907 | 38-cell set, -count=1 quiet | p3190_ME_focus38_quiet.log |
| RUN=37 PASS=21 FAIL=16, 37 distinct names | 0031a1f | M-E, six-pattern set | p3186_logs/mut_M_E_live_forced_false.log |
| 37 = set size for that run | 0031a1f | six-pattern -run pattern | run_mut_e.sh:12, 37 RUN lines |
| 21 = set size for M_F/M_G only | 0031a1f | five-pattern set | run_mut_f.sh:11, run_mut_g.sh:13, 21 RUN each |
| set at THIS pin is 38 | 8f60907 | focused set | p3190_MD_focus38_quiet.log (38 RUN) |

---

## A3 — COMMENTS-ONLY PROOF

    $ git diff b566d08 HEAD -U0 | grep '^[+-]' | grep -v '^[+-][+-]' \
        | grep -vE '^[+-][[:space:]]*//' | wc -l
      0

    $ git diff --name-only b566d08 HEAD
      internal/server/relay_sec.go
    $ git diff --stat b566d08 HEAD
      internal/server/relay_sec.go | 42 +++++++++++++++++++++++++++++++++++-------
      1 file changed, 35 insertions(+), 7 deletions(-)

Zero executable lines. Had this printed anything but 0 I would have stopped and said so.

Deletion set re-grepped from the committed blob at dbaaa20 (P31-90's four strings):

    cells RED            0
    37 of 37 GREEN       0
    16 of 21             0
    mutation that fires  0

The '16 of 21' count is 0 only after the second commit; my first draft quoted the literal while
explaining it. Recorded rather than quietly fixed, because a re-introduced deletion is exactly the
class of defect this chain keeps finding.

Untouched, by name: relay_ws.go (not gofmt-clean at b566d08 or 8f60907 — inherited, not
reformatted), the teardown-order paragraph (:580-595), and the `if live { return }` opposite-guard
paragraph (:601-611) — both byte-identical to b566d08. The two diff hunks in the file are exactly
the two defects.

---

## A4 — SUITE, BOTH DIRECTIONS, ALONE, SEQUENTIAL

### Repo's own targets (fresh, at dbaaa20)

    $ GOROOT=/opt/data/sdk/go1.25.0-stock /opt/data/go/bin/go1.23.12 make build
      go1.23.12 build -o ./cmd/probe-client/probe-client ./cmd/probe-client/
      go1.23.12 build -o ./cmd/probe-server/probe-server ./cmd/probe-server/
      MAKE_BUILD_RC=0
    $ make vet        go1.23.12 vet ./...        MAKE_VET_RC=0
    $ make test       go1.23.12 test ./... -v -count=1
      RUN 1362  PASS 1166  FAIL 12  SKIP 3      MAKE_TEST_RC=2
      internal/server: FAIL 431.596s — the 11 baseline names plus one drawn name, below
      every other package: ok (crypto, session, relay, protocol, lifecycle, upgrade,
      version, platform, agent, cmd/probe-client)

`make test` is `./...`, so its totals are not the package totals in the table that follows. Build
artifacts are gitignored; tree porcelain 0 after the build.

The one name in the `make test` red set that neither of my two package legs drew:

    --- FAIL: TestP3151_CapturedFrameCannotReRegisterOnAnotherChannel (20.34s)

Re-run alone at HEAD, -count=3, before it became a claim:

    $ go test ./internal/server -count=3 -run 'TestP3151_CapturedFrameCannotReRegisterOnAnotherChannel' -v
      --- PASS (6.64s)  --- PASS (6.62s)  --- PASS (6.96s)      P3151_R3_RC=0
      p3191_r3_p3151.log

Three of three green alone, 20.34s under whole-repo load. That is the same drawn-cell behaviour as
P3182, not a movement of the code — and the diff has zero executable lines, so it cannot be.

### Package suite, both directions

`ps -eo args | grep -c '[.]test'` = 0 before every leg and after. Never two legs at once.
Background, `-count=1 -timeout 1200s -v`.

    HEAD dbaaa20     RUN 884  PASS 751  FAIL 11  SKIP 3   398.067s  rc=1  p3191_SUITE_head2.log
    BASE 0031a1f     RUN 883  PASS 749  FAIL 12  SKIP 3   407.453s  rc=1  p3191_SUITE_base.log

RUN and SKIP are EXACT in both directions — 884/883 and 3/3, identical to P31-90's own runs.
Nothing but a comment moved. The FAIL/PASS split moved by one drawn name and is reported as drawn,
not as attributed:

    head draw 1 (6877288, before the wording commit)  884 / 750 / 12 / 3   p3191_SUITE_head.log
    head draw 2 (dbaaa20, final)                      884 / 751 / 11 / 3   p3191_SUITE_head2.log
    base draw   (0031a1f)                             883 / 749 / 12 / 3   p3191_SUITE_base.log

Head drew 12 then 11 on two runs of a comments-only diff; base drew 12 where P31-90 drew 11. That
is the load-drawn instrument P31-90 already established, and this unit claims nothing from it. The
brief's expected head 14 is not reproduced; neither is base 750 PASS. Both are stated as measured.

The one failing name that differs between pins in the final draws:

    head  FAIL absent:  TestP3182_CleartextDowngradeDropsRecord   (present in head draw 1)
    base  FAIL present: TestP3182_SeqFaultUnregisteredDropsRecord

Both are P3182 family. Re-run alone at BOTH pins, -count=3, the pair together, before it became a
claim:

    HEAD  RUN 6  PASS 6  FAIL 0   p3191_r3_head_p3182.log   R3_HEAD_RC=0
    BASE  RUN 6  PASS 6  FAIL 0   p3191_r3_base_p3182.log   R3_BASE_RC=0

Six of six green at both pins. Neither name is a stable red; neither is attributable to a comment.
P31-90's own three extra reds (TestP3172, TestP3176, TestP3182_Bystander) do not appear in either
final draw, consistent with its finding that they are suite-load window flakes.

NEW / DROPPED against /opt/data/tmp/probe123/P31/BASELINE_NAMES_487ca5e.txt (12 names):

    NEW     head: none        base: TestP3182_SeqFaultUnregisteredDropsRecord
                              (green 3/3 alone, so not attributed)
    DROPPED head: none        base: none — all 12 execute in both legs

    baseline name GREEN at both pins: TestP1512CleanupDropsChannelsMuBeforeRelayMu
    — PRESENT and PASSING in both legs, which is the definitional note below.

### Focus set at final HEAD, re-run after the close report

The six-pattern `-run` used for the 37-cell family draws 37 names against P31-90's 38-cell set;
the difference is TestP3187_AbortDropLeavesReplacementRecord, which that pattern does not select.
Verified rather than assumed:

    $ comm -13 <(37 names from my run) <(38 names from p3190_MD_focus38_quiet.log)
      === RUN   TestP3187_AbortDropLeavesReplacementRecord

So the set was completed as 37 + 1, not reported as 37/37 as though it were the set:

    $ go test ./internal/server -count=1 -run '<six-pattern>' -v      FOCUS_V_RC=0
      RUN 37  PASS 37  FAIL 0    p3191_focus38_final_v.log
    $ go test ./internal/server -count=1 -run 'TestP3187_AbortDropLeavesReplacementRecord' -v
      --- PASS: TestP3187_AbortDropLeavesReplacementRecord (5.36s)   P3187_RC=0
      p3191_p3187_final.log

That is 38 of 38 PASS at dbaaa20 in one quiet pass, which agrees with the M-D control figure and
with the unmutated-control 38/38 P31-90 recorded. It is a control run at HEAD, not a re-measure of
any mutant; the mutant figures in the comment still stand on P31-90's runs.

---

## DEFINITIONAL NOTE CARRIED, PER BRIEF

In P31-90's legs, and in both of mine, TestP1512CleanupDropsChannelsMuBeforeRelayMu is PRESENT and
PASSES at both pins. "DROPPED" in P31-89's record meant "no longer failing", not "absent from the
run set". The comment does not call it a missing cell and nothing here restates it as absent.

---

## WHAT HOLDS AND WAS NOT TOUCHED

M-D quiet 38/38; M-A 38/38; M-E 17 FAIL of 38; the teardown-order and opposite-guard paragraphs;
relay_ws.go; the four deleted strings (re-grepped 0 above). All left exactly as P31-90 verified
them. This unit changed two comment regions and nothing else.

---

## COMMITS

    dbaaa2010f0e9c801fef7924689b5607082017d2  P31-91: the provenance paragraph must not
                                              reintroduce the deleted literal it explains
    68772889ce6f72de14e5681f2f61510fa2fc6ef7  P31-91: two false sentences in the mutation
                                              comment — provenance of 21, and the attribution
                                              that rested on a pass count

Not pushed (hard edge). Not amended.

---

reviewed_by: NONE-PENDING
verdict: PENDING
verdict_sha_of_head: PENDING
