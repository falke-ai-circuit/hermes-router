# P31-97 — three record fixes, marker at the site

owner: coder=site-marker-repair
artefact: /opt/data/tmp/probe123/P31/P31-97_MARKERS.md
repo: /opt/data/tmp/probe123/wt-p3001 (product, untouched) + /opt/data/plugins/hermes_router (artefact home)
branch: p30-01/topology-identity
base: a0e2d803e2a3665caeec44775e6e0fc456aff1a7 (P31-96 gated it FIX-FIRST on the RECORD layer only)
HEAD: a0e2d803e2a3665caeec44775e6e0fc456aff1a7 (unchanged — no executable byte in this unit)
research_leg: NONE — three markers in documents; nothing unfamiliar
unit_cap: 45min

Scope echo (4 lines): deliverable = three additive record fixes, each placed at the address a reader
lands on, in P31-91_PROSE.md and P31-93_CORRECTIONS.md. Done-probe = the extended marker quoted, both
greps re-run with RC/byte counts, the two citations repointed to content, and the declared root shown
to resolve internal/server/relay_sec.go. Out of scope = product code, the relay_sec.go comment, every
historical gate/close record, P31-92_REGATE, P31-92_CLOSE, P31-94_REGATE, P31-94_CLOSE, P31-96_REGATE.
Env pin = a0e2d80, wt-p3001.

**The idea these three fixes implement:** append-only is not corrected. A correction that appends a
repair while leaving the wrong text live at the address a reader actually lands on has moved the
reader's problem, not solved it. So each fix below sits at the site, not at the end of the file.

---

## A1 — Fix 1: the P31-91 head marker now covers the shift it caused

One line extended, in the marker that was already there. No second marker was added. The file head is
still a single line (`grep -c '' P31-91_PROSE.md` -> 418, same as before; only that line grew).

Quoted in full, `sed -n '1p' P31-91_PROSE.md`:

    [SUPERSEDED RECEIPT] The `1 of 8, 2 of 8 PASS under load` table row in this file (line 242 before this marker, line 243 after it) cites p3190_MD_load_c8_r1/r2 for figures those logs do not contain — they read PASS=0 and PASS=0. That receipt is CORRECTED in /opt/data/tmp/probe123/P31/P31-93_CORRECTIONS.md; read that file's receipt table instead of line 242 here. NOTE THE +1 SHIFT THIS MARKER ITSELF CAUSED: prepending this line pushed the whole body down by one, so the row it supersedes is the "1 of 8, 2 of 8 PASS under load" row, formerly :242, NOW :243 — :242 is now the "7 of 8, -count=8 quiet, cell alone" row, a different and uncontested figure. Any citation of this file that is keyed to the bare number 242 (notably P31-93_CORRECTIONS.md's two, repointed to this row by content in P31-97) now lands one row too high. Cite the row by its content, never by 242.

The shift demonstrated, not asserted:

    $ sed -n '242p' P31-91_PROSE.md
    | 7 of 8, -count=8 quiet, cell alone | 8f60907 | M-D | p3190_MD_quiet_c8.log |
    $ sed -n '243p' P31-91_PROSE.md
    | 1 of 8, 2 of 8 PASS under load | 8f60907 | M-D, 6 loops, cell alone, c8 | p3190_MD_load_c8_r1/r2 |

:242 holds the 7-of-8 quiet row; the superseded 1-of-8/2-of-8 row is at :243 and its falsified receipt
is still exactly where it always was (unrewritten, as this chain requires).

## A2 — Fix 2: the broken command now says so at its own address

The marker was inserted ABOVE the quoted command. It is now :142; the quoted command moved to :143.
The marker names both numbers because the citation the rest of the chain uses is the bare `:142`.

`sed -n '142p' P31-93_CORRECTIONS.md`:

    [BROKEN COMMAND — DO NOT RUN AS WRITTEN] The grep printed in the sentence below (the quoted command is at :143; it was :142 until THIS marker was inserted above it, so a citation of the bare number 142 now lands here) has UNESCAPED pipes: in BRE `|` is a literal character, so the pattern matches no line at all and the command returns RC=1 with 0 bytes of stdout. The finding beside it is TRUE (one hit, internal/server/relay_sec.go:562) — only the command text is wrong. CORRECTED FORM: the `-nE` grep in the section headed "CORRECTION — P31-95 — the grep quoted at :142 matches nothing" near the end of this file (:273 after this line was inserted; the `-nE` command itself at :285).

The historical object was not deleted — `sed -n '143,146p'` still reads:

    P31-89's "returns nothing" was FALSE. `grep 'of 37|16 of 21|37 of 37'` over the committed
    file returns ONE hit — internal/server/relay_sec.go:562 (line 560 at dbaaa20, before this
    unit's two-line insert) — and that hit is legitimate documentation of base-pin instability.
    A reader running that grep and finding it has found the comment being correct, not a defect.

Both forms run in this turn, from the worktree, not copied from the parent:

    $ cd /opt/data/tmp/probe123/wt-p3001
    $ grep 'of 37|16 of 21|37 of 37' internal/server/relay_sec.go > /tmp/p97_b.out
    BROKEN_RC=1
    BROKEN_STDOUT_BYTES=0
    $ grep -nE 'of 37|16 of 21|37 of 37' internal/server/relay_sec.go
    562:	// either: -count=1 quiet over its 37-cell set gave 37 of 37 PASS in one run
    NE_RC=0
    NE_HITS=1

    $ ls -l internal/server/relay_sec.go
    -rw-r--r-- 1 hermes hermes 29114 Dec  5 10:54 internal/server/relay_sec.go

Both expectations met: broken form RC=1 / 0 stdout bytes; `-nE` form RC=0 / one hit at :562.

## A3 — Fix 2b: :60 and :68 repointed to the row by content

`sed -n '58,69p' P31-93_CORRECTIONS.md`, surrounding text included:

        RUN=8 in all four (grep -c '=== RUN'), FAIL=8, 8, 8, 7 respectively.

    So `p3190_MD_load_c8_r1/r2` — the receipt printed in P31-91_PROSE.md's `1 of 8, 2 of 8 PASS under load` row (at :242 when this line was written, now :243 after that file's head marker shifted the body) — contains 0 and 0.
    Neither contains 1 or 2. The cited support does not contain the number.

    The two logs that DO contain them:

        $ grep -c '^--- PASS' p3188_logs/p3188_MD_head_load_c8.log  -> 1
        $ grep -c '^--- PASS' p3188_logs/q_HEAD_MD_load_c8_rep2.log -> 2

    **CORRECTED ROW** — replacement for the single `1 of 8, 2 of 8 PASS under load` row in P31-91_PROSE.md (at :242 when this line was written, now :243); the other fourteen rows
    are unchanged and are not re-published here:

Neither sentence now depends on the number alone: each names the row by its content first, and states
the number only as a dated observation ("at :242 when this line was written"). A reader who follows
either address lands on a row that identifies itself.

## A4 — Fix 3: RECEIPT ROOTS now covers the worktree its own greps run against

The option chosen: ADD the worktree root, rather than narrow the sentence. Reason: the worktree root
is real, the greps in this file demonstrably run against it, and a reader needs the path — narrowing
the sentence would have made the block accurate but useless.

`sed -n '299,310p' P31-93_CORRECTIONS.md`:

    ## RECEIPT ROOTS — the paths this artefact cites

    Receipts named above resolve from three roots, declared here because none was stated:

        p3190_logs/  and  p3188_logs/  and  p3186_logs/   ->  /opt/data/tmp/probe123/
        p3193_*                                           ->  /opt/data/tmp/probe123/P31/
        internal/server/*  (and every other product path this file greps)  ->  /opt/data/tmp/probe123/wt-p3001/

    The third root is the one the greps at :126, :143, :278, :285 and :291 actually run against: `internal/server/relay_sec.go`
    EXISTS under `/opt/data/tmp/probe123/wt-p3001` and MISSES under both roots above. It was omitted when this block
    was written, so the scope sentence claimed more than it delivered; the row is added here rather than the sentence
    narrowed, because the worktree root is real and a reader needs it.

Proof that the declared root resolves the file, and that the other two do not:

    $ ls -l /opt/data/tmp/probe123/wt-p3001/internal/server/relay_sec.go
    -rw-r--r-- 1 hermes hermes 29114 Dec  5 10:54 /opt/data/tmp/probe123/wt-p3001/internal/server/relay_sec.go
    WT_RC=0
    $ ls -l /opt/data/tmp/probe123/internal/server/relay_sec.go
    ls: cannot access '/opt/data/tmp/probe123/internal/server/relay_sec.go': No such file or directory
    $ ls -l /opt/data/tmp/probe123/P31/internal/server/relay_sec.go
    ls: cannot access '/opt/data/tmp/probe123/P31/internal/server/relay_sec.go': No such file or directory

The five line references in the block were re-derived after the insert, not guessed:

    $ grep -n "^## CORRECTION — P31-95" P31-93_CORRECTIONS.md    -> 273
    $ grep -n "grep 'of 37"              P31-93_CORRECTIONS.md    -> 143, 278, 291
    $ grep -n "grep -nE 'of 37"          P31-93_CORRECTIONS.md    -> 126, 285

## A5 — nothing else moved

Byte counts before -> after, per file touched. "Before" is the unit-start copy, snapshotted as
`cp` at the top of this turn and hashed before any write.

| file | before | after | delta | lines before -> after |
|---|---|---|---|---|
| P31-91_PROSE.md | 22178 B, sha 4bfa668c… | 22687 B, sha 5ed7bc2c… | +509 B | 418 -> 418 |
| P31-93_CORRECTIONS.md | 15814 B, sha a929d17b… | 17244 B, sha 99258795… | +1430 B | 308 -> 315 |

Exact list of files written by this unit (all workspace documents, no code):

    1. /opt/data/tmp/probe123/P31/P31-91_PROSE.md
    2. /opt/data/tmp/probe123/P31/P31-93_CORRECTIONS.md
    3. /opt/data/tmp/probe123/P31/P31-97_MARKERS.md        (this artefact)
    4. the repo copies of 1, 2 and 3 under /opt/data/plugins/hermes_router (artefact home; byte-identical)

Diff arithmetic against the snapshots — every changed line is one the brief named:

    P31-91: deletions=1 insertions=1     (the existing head marker, extended)
    P31-93: deletions=3 insertions=10    (the :60 repoint, the :68 repoint, the roots-intro sentence
                                          "two roots / neither" -> "three roots / none"; plus the
                                          inserted command marker and the roots-block addition)

Note on append-only, stated plainly rather than claimed: Fix 2b EDITS two existing lines, so the
byte-prefix witness cannot reproduce on the new object by construction. It reproduces on the
preserved pre-unit object, which is what the witness was ever evidence about:

    $ git -C /opt/data/plugins/hermes_router show 590657c:P31-93_CORRECTIONS.md | wc -c
    15814
    $ git -C /opt/data/plugins/hermes_router show 590657c:P31-93_CORRECTIONS.md | head -c 13877 | sha256sum
    21d096c3daa7132b3558bda03c1c62e7ab935c577f8d35d9b52c23679749d350

That is P31-94's pre-P31-95 witness, unchanged, and it still verifies against the commit that carried
it. The current file's 13877-byte prefix necessarily hashes differently (802f4d2b…) because :60 and
:68 — both inside that prefix — were repointed under this brief. This is a mandated, disclosed edit of
two record lines, not a silent rewrite: the deletions are enumerated above and each is named in the
brief. P31-91's body, by contrast, is untouched apart from its head marker:

    $ tail -n +2 P31-91_PROSE.md | wc -c        -> 21812
    $ tail -n +2 P31-91_PROSE.md | sha256sum    -> f326acebbce4f2fed6f492aa26004b04eb0e9652d0dbf116a0e069b3ae568d61

which is exactly the body witness P31-91_CLOSE_SIZE_CORRECTION.md records.

Historical records confirmed NOT edited — shas identical to the values read at session start:

    fecf323c253c6d823815731aa2afabbe577fe5ae2272ec2bfb5fca0b8b2377d5  P31-92_REGATE.md
    0b5ea46eb43154703df8555c85f650a517c7f8f765b568f5c404a566984afd95  P31-92_CLOSE.md
    71eeb4266ff20bc8dde9fb92deb584e58ca231c3300dfca92d995cdc8705784f  P31-94_REGATE.md
    0b4234a6fb0d47b4062f985e8d01dfde7e4e29954b56b8c0d773562ea1541c09  P31-94_CLOSE.md
    b8b57ecbcc6ccb9662716abffffc5b00bfae198fc6621ef1c8ac4987047bb8ef  P31-96_REGATE.md
    2c26fbe5b8b14ba3ff2f6cc1e515c60743b485eff0d9049b223c16e0dad823fd  P31-95_CORRECTIONS.md
    9e141a0818bf6615e97b887ee1d7fbd21804a28a8200e10f68f9ff470abcecfe  P31-91_PROSE_CORRECTION.md
    d967e722d04594ee8e594b94208b04dfb1aa94f8f14b6d3266557e256d6c6263  P31-91_PROSE_CORRECTION_MARKER.md

The 7 historical `:242` citations that sit in gate/close records were left alone, as instructed —
P31-92_REGATE (x2), P31-92_CLOSE (x2), P31-94_REGATE (x2) — plus the one in
P31-91_PROSE_CORRECTION.md:13, which quotes the row inline and is self-identifying, and the ones in
P31-95_CORRECTIONS.md, which already say "at :242 then, :243 now".

Product tree, untouched:

    $ git -C /opt/data/tmp/probe123/wt-p3001 rev-parse HEAD
    a0e2d803e2a3665caeec44775e6e0fc456aff1a7
    $ git -C /opt/data/tmp/probe123/wt-p3001 status --porcelain | wc -l
    0
    $ git -C /opt/data/tmp/probe123/wt-p3001 diff --stat dbaaa20 a0e2d80
     internal/server/relay_sec.go | 2 ++
     1 file changed, 2 insertions(+)

## Suite

NOT RUN, and none is owed. No executable byte differs: the product tree is at the same HEAD it was
gated at, porcelain 0, and the P31-96 diff dbaaa20..a0e2d80 is two comment lines. A suite here would
re-measure an unmodified tree and produce a green line that certifies nothing about this unit. There
is no green line below because there is nothing for one to mean.

## Open items

1. **Gate owed (reviewer):** three record fixes, docs-only. What a gate needs to check is that each
   marker sits at the address the brief named, that :242/:243 and :142/:143 were demonstrated rather
   than asserted, and that the three deletions are exactly the two repoints plus the roots-intro
   sentence — nothing else.
2. **One residual citation shape, disclosed:** the P31-95 section heading at :273 still reads "the
   grep quoted at :142 matches nothing". :142 is now the marker, and the marker itself states the
   command moved to :143, so a reader following the heading lands on the explanation rather than on
   the broken command. The heading was left as written because it is a prior unit's text and this
   chain does not rewrite what it corrects.
3. F2 / the measurement instrument — unchanged; the settle signal for load-sensitive cells remains the
   open design item.
4. Policy, unruled by the requester: A3 cleartext identity-selection under agent-sec OFF; blind
   carry-under-`require`. Neither decided here.
5. No push, no arm, no close. P31-17 untouched.

reviewed_by: NONE — authoring unit; the gate is a separate dispatch and no reviewer has read this artefact
verdict: AWAITING-GATE (self-declared placeholder: this line asserts the ABSENCE of a review, not the fact of one)
verdict_sha_of_head: a0e2d803e2a3665caeec44775e6e0fc456aff1a7
