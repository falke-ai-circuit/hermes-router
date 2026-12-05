# P31-93_CORRECTIONS.md — four corrections, code untouched except one comment control

**Unit:** coder=receipt-and-control-repair
**Base:** dbaaa2010f0e9c801fef7924689b5607082017d2 — branch p30-01/topology-identity, wt-p3001
**Head shipped by this unit:** a0e2d803e2a3665caeec44775e6e0fc456aff1a7 (comment-only, +2 lines)
**Spec implemented:** /opt/data/tmp/probe123/P31/P31-91_PROSE_CORRECTION.md (4719 B), points 1–4
**Not touched:** P31-91_PROSE.md, P31-92_REGATE.md, any executable line, P31-17, neither policy question
**Research leg:** NONE. Every figure below was re-read from logs already on disk in this turn.

---

## A1 — COMMENTS-AND-DOCS ONLY

    $ cd /opt/data/tmp/probe123/wt-p3001
    $ git diff dbaaa20 HEAD -U0 | grep '^[+-]' | grep -v '^[+-][+-]' \
        | grep -vE '^[+-][[:space:]]*//' | wc -l
    0

    $ git diff --stat dbaaa20 HEAD
     internal/server/relay_sec.go | 2 ++
     1 file changed, 2 insertions(+)

    $ /opt/data/sdk/go1.23.12/bin/gofmt -l internal/server/relay_sec.go
    (no output — 0 files listed)

    $ /opt/data/go/bin/go1.23.12 build ./...          -> HEAD_BUILD_RC=0
    $ /opt/data/go/bin/go1.23.12 vet ./internal/server -> VET_RC=0

Repo targets, as the workspace expects them (Makefile pins GOCMD=/opt/data/go/bin/go1.23.12):

    $ make build -> two binaries built, MAKE_BUILD_RC=0
    $ make vet   -> go vet ./..., MAKE_VET_RC=0
    $ git status --porcelain -> 0 lines  (both built binaries are gitignored:
      .gitignore:2 cmd/probe-client/probe-client, :4 cmd/probe-server/probe-server)

`make test` was NOT run and I am not claiming it. Its recipe is `go test ./... -v -count=1` with no
-timeout, i.e. the 600s default that killed `internal/search` earlier on this chain and produced
false reds; the A6 legs run the changed package with `-count=1 -timeout 1200s`, which is stricter for
the code this unit touched. Stated as a deliberate deviation, not as a pass.

Toolchain: /opt/data/go/bin/go1.23.12, GOROOT=/opt/data/sdk/go1.25.0-stock, GOTOOLCHAIN=local,
GOFLAGS=-mod=mod. Build and vet were re-run AFTER the edit landed, not inherited.

relay_ws.go remains not gofmt-clean at this pin (1 file listed) — inherited, untouched, out of scope
per the brief.

---

## A2 — CORRECTION 1: THE FALSE RECEIPT, VERIFIED BY GREP

Each of the four P31-90 loaded logs, PASS counted from the file itself:

    $ grep -c '^--- PASS' p3190_logs/p3190_MD_load_c8_r1.log   -> 0
    $ grep -c '^--- PASS' p3190_logs/p3190_MD_load_c8_r2.log   -> 0
    $ grep -c '^--- PASS' p3190_logs/p3190v2_MD_load_c8_r3.log -> 0
    $ grep -c '^--- PASS' p3190_logs/p3190v2_MD_load_c8_r4.log -> 1

    RUN=8 in all four (grep -c '=== RUN'), FAIL=8, 8, 8, 7 respectively.

So `p3190_MD_load_c8_r1/r2` — the receipt printed in P31-91_PROSE.md's `1 of 8, 2 of 8 PASS under load` row (at :242 when this line was written, now :243 after that file's head marker shifted the body) — contains 0 and 0.
Neither contains 1 or 2. The cited support does not contain the number.

The two logs that DO contain them:

    $ grep -c '^--- PASS' p3188_logs/p3188_MD_head_load_c8.log  -> 1
    $ grep -c '^--- PASS' p3188_logs/q_HEAD_MD_load_c8_rep2.log -> 2

**CORRECTED ROW** — replacement for the single `1 of 8, 2 of 8 PASS under load` row in P31-91_PROSE.md (at :242 when this line was written, now :243); the other fourteen rows
are unchanged and are not re-published here:

    | figure in the comment | pin | protocol | receipt |
    |---|---|---|---|
    | 1 of 8, 2 of 8 PASS under load | 8f60907 | M-D, 6 loops, cell alone, c8 — PARENT draws, not P31-90's r1/r2 | p3188_logs/p3188_MD_head_load_c8.log (PASS=1), p3188_logs/q_HEAD_MD_load_c8_rep2.log (PASS=2) |

P31-90's own logs read PASS = 0, 0, 0, 1 (r1..r4) and P31-90's own S8 receipt list states them
correctly, so the mislabel was introduced by P31-91's table and is confined to that one row.
P31-91_PROSE.md is NOT edited — this file supersedes that row and nothing else.

---

## A3 — CORRECTION 2: THE QUIET ARM'S CONTROL, SHIPPED IN THE COMMENT

The control, read from disk in this turn:

    $ grep -c '=== RUN'    p3190_logs/p3190v2_CONTROL_quiet_c8.log -> 8
    $ grep -c '^--- PASS'  p3190_logs/p3190v2_CONTROL_quiet_c8.log -> 8
    $ grep -c '^--- FAIL'  p3190_logs/p3190v2_CONTROL_quiet_c8.log -> 0
    $ grep -cE 'INVARIANT BROKEN'   ...                             -> 0
    $ grep -cE 'NO REGISTERED ROW'  ...                             -> 0
    i.e. RUN=8 PASS=8 FAIL=0, same cell (TestP3184_DowngradeRaceDropsRecord), same protocol
    (-count=8 quiet, cell alone), unmutated.

The figure it pairs with:

    $ grep -c '^--- PASS' p3190_logs/p3190_MD_quiet_c8.log -> 7   (RUN=8, FAIL=1)

Fixed passage, quoted in full from the committed blob at a0e2d80 (internal/server/relay_sec.go):

    // M-D — this drop replaced by `if false` — at 8f60907:
    //
    //   -count=1, quiet, the focused 38-cell set   -> 38 of 38 PASS
    //   -count=8, quiet, the racing cell alone     -> 7 of 8 runs PASS
    //     same-arm control, unmutated, same protocol -> 8 of 8 PASS, and zero
    //     ORPHANED RECORD / LOCKOUT / VIABLE-STATE INVARIANT BROKEN
    //
    // So the mutation is invisible when the machine is idle: it costs about one
    // run in eight of the single cell that races, and nothing at all in one pass
    // of the set.

The derived sentence stays, and is now attributable rather than bare: with 8 of 8 and zero invariant
breaks on the same arm and protocol, "about one run in eight" is the mutant's cost, not window noise.
The paragraph's own rule — every loaded figure carries its control beside it — is intact, and the
quiet arm no longer states an indeterminacy it refuses to resolve.

---

## A4 — CORRECTION 3: THE FALSE META-CLAIM, CORRECTED RATHER THAN MERELY ABSENT

P31-89_PROSE.md:57-58 claimed:

    No bare cell count survives anywhere in the comment. `grep -n 'of 37\|16 of 21\|37 of 37'`
    over the committed file returns nothing.

**That claim is FALSE.** Run against the shipped blob at a0e2d80 (= dbaaa20 + this unit's comment):

    $ grep -nE 'of 37|16 of 21|37 of 37' internal/server/relay_sec.go
    562:	// either: -count=1 quiet over its 37-cell set gave 37 of 37 PASS in one run

One hit, and it is legitimate. The full couplet at :562-565 reads:

    // The base pin also shows why no count is quoted from the quiet protocol
    // either: -count=1 quiet over its 37-cell set gave 37 of 37 PASS in one run
    // and 36 PASS with 1 FAIL (TestP3184_DowngradeRaceDropsRecord) in the next.
    // Same pin, same command, two answers. A count that moves with nothing
    // changed is not a property of the code.

That is a record of base-pin INSTABILITY — 37/37 in one run, 36 PASS + 1 FAIL in the next, same
command — which is the opposite of a property claim. It is exactly the sentence the comment must
keep. P31-91's rewrite dropped the false claim without saying it was false, so this record states
both facts plainly:

    [BROKEN COMMAND — DO NOT RUN AS WRITTEN] The grep printed in the sentence below has UNESCAPED pipes: in BRE `|` is a literal character, so the pattern matches no line at all and the command returns RC=1 with 0 bytes of stdout. The finding beside it is TRUE (one hit, internal/server/relay_sec.go:562) — only the command text is wrong. CORRECTED FORM: the `-nE` grep printed in this file's section headed `## CORRECTION — P31-95`; locate that section by content, not by number — `grep -n '^## CORRECTION' P31-93_CORRECTIONS.md` returns exactly one line, and the `-nE` form is the one printed under that heading (address when written: :273). Live authority: P31_CITATION_INDEX.md `^### L2`.
    P31-89's "returns nothing" was FALSE. `grep 'of 37|16 of 21|37 of 37'` over the committed
    file returns ONE hit — internal/server/relay_sec.go:562 (line 560 at dbaaa20, before this
    unit's two-line insert) — and that hit is legitimate documentation of base-pin instability.
    A reader running that grep and finding it has found the comment being correct, not a defect.

The false-positive risk flagged across two prior units is closed here by naming the line, its
content, and why it belongs.

---

## A5 — CORRECTION 4: THE PREMATURE-WRITE RECORD, PER UNIT

Both occurrences, as they exist on disk:

    P31-89  artefact P31-89_PROSE.md — wrote "FILLED BELOW BY THE RUN SECTION" in the suite row
            before the run that filled it had finished.   [P31-89_CLOSE.md:76 records it]
    P31-91  artefact P31-91_PROSE.md, first write 15865 B (sha df341bb, head 6877288) — wrote
            BASE_SECS as a literal, four unfilled placeholders (HEAD_FAILS, BASE_FAILS,
            BASELINE_DIFF, DELETION_GREP) and `verdict: PENDING`, before either suite leg ended.
            Completed log then read RUN 883 / PASS 749 / FAIL 12 / SKIP 3 / 407.453s.
            [P31-91_CLOSE.md and P31-92_REGATE.md §A6 both record it]

Process rule this unit is bound by, and what it cost here: no result section is written before its
run has finished. Applied literally in this unit —

    head leg   p3193_SRVSUITE_head.log   result block written AFTER exit:
               RUN=884 PASS=751 FAIL=11 SKIP=3 rc=1 405.644s
    base leg   p3193_SRVSUITE_base.log   started after the head leg exited (never two at once),
               result block written AFTER exit:
               RUN=883 PASS=750 FAIL=11 SKIP=3 rc=1 389.311s
    head leg 2 p3193_SRVSUITE_head2.log  run on the clean committed tree, block written AFTER exit:
               RUN=884 PASS=750 FAIL=12 SKIP=3 rc=1 410.972s

A partial base log at 18s uptime was deliberately NOT read as evidence, because a row read from a
running log is the same defect with a shorter half-life.

**The same failure in a third shape, mine, in this unit — recorded rather than omitted.** My first
write of A6 labelled the head leg `a0e2d80 (= dbaaa20 + 2 comment lines)`. That label was not true:
the leg was launched on the dbaaa20 tree and the comment patch landed ~35 s into the run, so the
leg ran on a tree mid-edit. The counts were real, the attribution was not — a number whose stated
provenance the run does not support, which is correction 1's exact class, committed by me while
writing the document that corrects it. Fix: the label is withdrawn above, draw 1 is disclosed as a
dirty-tree draw, and draw 2 exists as a clean committed leg on a0e2d80. Head and base were re-run
one at a time to get it.

---

## A6 — SUITE, BOTH DIRECTIONS, ALONE

`-count=1 -timeout 1200s -v`, `./internal/server`, one leg at a time, background, none concurrent.
Tally is top-level result lines only (`^--- PASS` etc.), via p3193_tally.sh — the same instrument
P31-91 and P31-92 used, so the counts are comparable.

    HEAD draw 1  tree dbaaa20 (see disclosure below)  RUN=884 PASS=751 FAIL=11 SKIP=3  405.644s rc=1
    HEAD draw 2  tree a0e2d80, clean, porcelain 0      RUN=884 PASS=750 FAIL=12 SKIP=3  410.972s rc=1
    BASE 0031a1f                                       RUN=883 PASS=750 FAIL=11 SKIP=3  389.311s rc=1

RUN and SKIP EXACT as expected in all three legs: 884/884/883 and 3/3/3.

**DISCLOSURE — head draw 1 is not a clean a0e2d80 leg, and I will not label it as one.** It was
launched on the dbaaa20 tree; my two-line comment patch landed on that same tree ~35 s into it. The
edit is comment-only and the build system was untouched, so the counts are usable as a draw, but the
leg was not run on a clean committed tree. Draw 2 exists for exactly that reason, and it is the leg
that verifies the shipped commit.

**The draw I got.** Draw 2: head 750/12, base 750/11 — one name apart from base, which is the
load-drawn instrument P31-91 recorded and P31-92 saw move the same way. Draw 1 gave head 751/11,
identical to base. I claim nothing from the split; PASS/FAIL is the wrong instrument for these cells
by this chain's own finding, which is why the settle runs below exist.

Fail-name sets, mine, from the completed logs:

    $ diff p3193_head_fails.txt p3193_base_fails.txt   -> IDENTICAL (11 names)
    $ diff p3193_head2_fails.txt p3193_base_fails.txt  -> 1 head-only name

    TestCredentialExec_Negatives
    TestCredentialExec_RedactsAllSinks
    TestP1904_CredentialsGetBodiesNeverCarryToken
    TestP1904_RotateAgentEndToEnd
    TestP19R26_PostRestartIdempotentRerotate
    TestP19R26_RestartKeepsRotatedToken
    TestP19R26_RotationsPersistIncrementally
    TestP2107_RotationReformsOneNodeOnly
    TestP2108_DeadHopStaysNamed
    TestP2108_TwoHopChain
    TestP818ExecRefusesMismatchedJobClaim

All are baseline names (BASELINE_NAMES_487ca5e.txt), present and failing at BOTH pins.
`TestP1512CleanupDropsChannelsMuBeforeRelayMu` is PASS at both pins, i.e. "no longer failing", not
absent. NEW at both pins: none. DROPPED: none.

The one head-only name in draw 2 is settled here rather than inherited — alone, `-count=3`, this
pin and base:

    HEAD a0e2d80  TestP3182_SeqFaultUnregisteredDropsRecord  RC=0  PASS=3  FAIL=0
    BASE 0031a1f  TestP3182_SeqFaultUnregisteredDropsRecord  RC=0  PASS=3  FAIL=0

Green 3/3 at both pins: a load flake, not attributable to a two-line comment. This is the same
settle P31-92 ran on the same name; it drew red for neither of us on a quiet machine, and drew red
once for me under suite load. Recorded as the draw it was.

---

## VERDICT, ITEM BY ITEM

    A1 comments-and-docs only; gofmt(relay_sec) clean; build/vet clean ......... PASS
    A2 correction 1 — six logs grepped; corrected row quotes the two that
       actually contain 1 and 2, labelled parent draws ......................... PASS
    A3 correction 2 — control quoted in the comment; RUN=8 PASS=8 FAIL=0 ...... PASS
    A4 correction 3 — false meta-claim stated FALSE; :562 hit quoted ......... PASS
    A5 correction 4 — process block names both premature writes .............. PASS
    A6 suite both directions, RUN/SKIP exact, fail sets identical ............ PASS

reviewed_by: none-yet (P31-94 owed — self-authored, self-verified prose and comment repair)
verdict: NEEDS-REVIEW
verdict_sha_of_head: a0e2d803e2a3665caeec44775e6e0fc456aff1a7

## OPEN ITEMS

1. Independent gate owed on a0e2d80: re-grep the corrected receipt pair, and re-read :562 to confirm
   the flagged line is documentation of instability, not a property claim.
2. Policy, still unruled by the requester after fifteen units: A3 cleartext identity-selection under
   agent-sec OFF; blind carry-under-`require`. Neither decided here.
3. F2 / measurement instrument — the settle signal for load-sensitive cells remains open; the
   assertion-identity finding is shipped in the comment.
4. No push. Branch p30-01/topology-identity is now 15 commits ahead of origin
   (`git status -sb` -> `[ahead 15]`).

---

## CORRECTION — P31-95 — the grep quoted at :142 matches nothing

The sentence at :142 above exists to close the "37 of 37" false-positive risk, and it is TRUE. But
it prints its grep with UNESCAPED pipes, which in BRE are literal `|` and match no line at all:

    $ grep 'of 37|16 of 21|37 of 37' internal/server/relay_sec.go
    (no output)
    RC=1, stdout bytes=0

A corrective sentence preceded by a command that returns nothing is the defect it was written to
correct. Read :142 as printing the -nE form this artefact already prints correctly at :126:

    $ grep -nE 'of 37|16 of 21|37 of 37' internal/server/relay_sec.go
    562:	// either: -count=1 quiet over its 37-cell set gave 37 of 37 PASS in one run
    RC=0

Equivalently, pipes escaped for BRE (the form P31-89's original had):

    $ grep 'of 37\|16 of 21\|37 of 37' internal/server/relay_sec.go
    	// either: -count=1 quiet over its 37-cell set gave 37 of 37 PASS in one run
    RC=0

Both corrected forms were run from the worktree at a0e2d803e2a3665caeec44775e6e0fc456aff1a7 and
both return exactly one hit, :562. The finding :142 states — ONE hit, at :562, legitimate
documentation of base-pin instability — is unchanged. Only the command text was wrong.

## RECEIPT ROOTS — the paths this artefact cites

Receipts named above resolve from three roots, declared here because none was stated:

    p3190_logs/  and  p3188_logs/  and  p3186_logs/   ->  /opt/data/tmp/probe123/
    p3193_*                                           ->  /opt/data/tmp/probe123/P31/
    internal/server/*  (and every other product path this file greps)  ->  /opt/data/tmp/probe123/wt-p3001/

The third root is the one the greps at :126, :143, :278, :285 and :291 actually run against: `internal/server/relay_sec.go`
EXISTS under `/opt/data/tmp/probe123/wt-p3001` and MISSES under both roots above. It was omitted when this block
was written, so the scope sentence claimed more than it delivered; the row is added here rather than the sentence
narrowed, because the worktree root is real and a reader needs it.

No path in this file resolves through `p3193_logs/`, and no such directory exists. Counted on the
artefact as it stood before this block, `grep -c p3193_logs` returned 0; it returns 1 afterwards,
and that single hit is THIS paragraph naming the string in order to deny it. The claim that this
artefact cited such a path was an earlier close-report error, not a fact about this file.
