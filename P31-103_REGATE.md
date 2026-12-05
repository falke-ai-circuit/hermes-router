VERDICT FIX-FIRST /opt/data/tmp/probe123/P31/P31-103_REGATE.md docs=470ad63 product=a0e2d80 suite=NOT-RUN none-owed

# P31-103 — REGATE of P31-101: the completed index, the record set, and the convention it set

owner: reviewer=p31101-index-gate
product head: a0e2d803e2a3665caeec44775e6e0fc456aff1a7 (wt-p3001, `git status --porcelain | wc -l` -> 0, unchanged)
docs head: 470ad63 in /opt/data/plugins/hermes_router (porcelain 0)
graded from `git show 470ad63:<path>` for every shipped object; /tmp copies used only where the copy is the subject (Q2)

RECIPIENT EXPERIENCE: used the index as its stated reader does — a maintenance engineer at a0e2d80 holding
the comment's figures, resolving each one to its anchor and then to its receipt, in the command form the
document prints. Re-derived all 41 anchor rows independently from the shipped blob with a checker of my own
(`/opt/data/tmp/probe123/P31/p31103/anchor_check.py`, not shipped). The resolution failed on L7.

SHAPE none — no executable byte in this unit. `git diff --numstat dbaaa20..a0e2d80` is the 2 comment lines
that predate the chain; the unit's diff is markdown and JSON only. No suite was run and none is owed; no green
line is produced anywhere below.

---

## Q1 — ARE 41 PASSING ANCHORS SUFFICIENT? **NOT SUFFICIENT.** One live claim's receipts are false, and 41/41 answers a different question.

The 41/41 result reproduces, by a checker that reads the shipped blob rather than the parent's script:

    $ python3 anchor_check.py            # parses "ANCHOR\t..." rows out of git show 470ad63:P31_CITATION_INDEX.md
    ANCHOR rows parsed: 41
    rows=41 failing=0
    anchors landing in relay_sec.go: 16
    distinct comment lines anchored: [528, 529, 530, 535, 539, 543, 544, 559, 562, 563, 568, 570, 575, 576, 580]

So the mechanics are real. What the set governs is the question, and it governs one kind of thing only:

    $ git show 470ad63:P31_CITATION_INDEX.md | grep '^ANCHOR' | cut -f4 | sort | uniq -c
         41 1                                  # every row expects exactly 1
    $ ... | awk -F'\t' '$4==0' | wc -l
    0                                           # no row expects 0
    $ ... | awk -F'\t' '{for(i=2;i<=5;i++) if($i=="-") c++} END{print "dashfield="c+0}'
    dashfield=0                                 # no row carries a '-' field
    $ ... | grep '^ANCHOR' | grep -c '8f60907\|0031a1f'
    0                                           # no anchor names a pin
    $ ... | grep '^ANCHOR' | awk -F'\t' '$5 ~ /38\/0|311\/0|369\/0|766\/33|11\/4/' | wc -l
    0                                           # no anchor governs a lines_* figure
    $ ... | grep '^ANCHOR' | grep -c 'P31-99'
    0                                           # no anchor for P31-99's record at all
    $ ... | grep '^ANCHOR' | grep -c 'relay_ws'
    0                                           # no anchor for the product file the comment cites by line

Every one of the 41 tests *whether a sentence exists*, by string presence. None tests whether the number in
that sentence is true. That is why the set passes while a live claim under it is false.

### The finding: L7's two receipts are the two files L1 proves do not contain the figures

The live claim is in the shipped comment at a0e2d80:535-536 ("Under load ... it gave 1 of 8 and 2 of 8 PASS").
The index's own block for it, printed in the shipped file:

    $ git show 470ad63:P31_CITATION_INDEX.md | sed -n '216,225p'      (blank lines 217, 219 elided)
    ### L7 — M-D under load, mutation arm (comment :535)
    claim: under load (6 busy loops, that cell alone, `-count=8`) the mutation gave 1 of 8 and 2 of 8 PASS.
    receipts:
        $ grep -c '^--- PASS' p3190_logs/p3190_MD_load_c8_r1.log   -> 1
        $ grep -c '^--- PASS' p3190_logs/p3190_MD_load_c8_r2.log   -> 2
        $ grep -c '^--- PASS' p3190_logs/p3190v2_MD_load_c8_r3.log -> 0
        $ grep -c '^--- PASS' p3190_logs/p3190v2_MD_load_c8_r4.log -> 1
        (four reps, RUN=8 each; the comment quotes r1 and r2)

Run in exactly that form, from the directory those bare paths assume (/opt/data/tmp/probe123):

    $ grep -c '^--- PASS' p3190_logs/p3190_MD_load_c8_r1.log
    0
    $ grep -c '^--- PASS' p3190_logs/p3190_MD_load_c8_r2.log
    0
    $ grep -c '^--- PASS' p3190_logs/p3190v2_MD_load_c8_r3.log
    0
    $ grep -c '^--- PASS' p3190_logs/p3190v2_MD_load_c8_r4.log
    1

Two of the four printed numbers are wrong, and they are the two the comment quotes. The files are not empty
or missing — they are the same two files L1 of the same document describes:

    $ git show 470ad63:P31_CITATION_INDEX.md | sed -n '/^### L1/,/^### L2/p' | sed -n '8,11p'
        $ grep -c '^--- PASS' p3190_logs/p3190_MD_load_c8_r1.log   -> 0     (receipt RESULT: the defect)
        $ grep -c '^--- PASS' p3190_logs/p3190_MD_load_c8_r2.log   -> 0     (receipt RESULT: the defect)
        $ grep -c '^--- PASS' p3188_logs/p3188_MD_head_load_c8.log -> 1
        $ grep -c '^--- PASS' p3188_logs/q_HEAD_MD_load_c8_rep2.log -> 2
    $ grep -c '^--- PASS' p3188_logs/p3188_MD_head_load_c8.log
    1
    $ grep -c '^--- PASS' p3188_logs/q_HEAD_MD_load_c8_rep2.log
    2

L1 says these two files contain PASS=0 and PASS=0 — "the cited support does not contain the figure", the
falsehood the whole chain exists to correct. L7 offers the same two files as containing 1 and 2. Measured:
0 and 0. L7 is wrong, and it is wrong in the precise way L1 documents: it printed the *row's* numbers beside
the *row's* (false) citation instead of measuring, and the true receipts — PASS=1, PASS=2 — are in two
different files, which L1 names and L7 does not.

This is load-bearing for Q1 because it is the one receipt block that carries a comment figure the comment
quotes, and it is the one the unit added last (`### L7` returns 0 at a1c63fc; added in d5d7ffc). The index
would send a reader to the two logs that contain the defect. 41/41 anchors cannot see this, because no anchor
in the set reads a log.

### Second live claim with no anchor, and a false value: the product citation at :588

    $ cd /opt/data/tmp/probe123/wt-p3001 && git show a0e2d80:internal/server/relay_sec.go | sed -n '588p'
    	// FIRST and abort after (channel_close at relay_ws.go:1610 then :1618; the
    $ git show a0e2d80:internal/server/relay_ws.go | sed -n '1610p;1617p;1618p'
    		delete(session.channels, ctrl.ChannelID)
    			vc.abort()
    		}

`:1610` is the delete, `:1617` is the abort, `:1618` is a closing brace. The comment's own citation is off by
one, it has no anchor (`relay_ws` -> 0 in the ANCHOR set), and it is the one class of number this index
declares LIVE and immune:

    $ git show 470ad63:P31_CITATION_INDEX.md | sed -n '341,343p'
    ... A number is LIVE when it addresses a line in a
    product file at a pinned commit (`relay_sec.go:562` at a0e2d80), because a pinned blob cannot move and
    `grep -n` on that blob reproduces it. Every number in the list above is of the first kind.   [:341-:343]

A pinned blob cannot move; it can still be cited wrong. The index's demotion rule therefore asserts
correctness for a number it never checks, and the one product-file number in the set outside the :562
couplet is wrong.

### Third: the set's own description is false about itself

    $ git show 470ad63:P31_CITATION_INDEX.md | sed -n '64,68p'
    Each anchor below is a literal string that `grep -c` returns exactly 1 for ...
    print a count of 0 on purpose: where the claim being recorded is *"the cited support does not contain
    the figure"*, the zero IS the finding, and it is labelled a receipt RESULT rather than offered as an
    anchor.

No row prints, expects, or carries a 0 (histogram above: 41 x 1, dashfield=0). The two zeros the paragraph
describes are not in the 41; they sit in L1's prose. Same error in the artefact:

    $ git show 470ad63:P31-101_RECORDS.md | sed -n '52p'
    Two of those 41 are '-' counted on purpose: L1's receipts for p3190_MD_load_c8_r1/r2 are printed

Neither of those 41 is a '-'. The distinction the unit is proudest of — receipts vs anchors — is stated
correctly in prose and then mis-counted against its own table twice.

### Also under Q1, and not a defect of the 41: the pin half of every claim is unauditable

The index says every figure carries its pin. No anchor names one, and no cited log contains one:

    $ for f in p3190_MD_focus38_quiet p3190_MD_quiet_c8 p3190v2_CONTROL_quiet_c8 p3190_MD_load_c8_r1 p3190_MD_load_c8_r2; do grep -cE '8f60907|0031a1f' p3190_logs/$f.log; done
    0 0 0 0 0
    $ grep -cE '8f60907|0031a1f' p3186_logs/mut_M_E_live_forced_false.log
    0

So "at 8f60907" is unverifiable from the support the index names. That is not introduced by this unit, but the
index now presents itself as the authority for it, and it should say the pin is taken from the record and not
from the logs rather than implying the receipts carry it.

### What Q1 scores as verified

Sufficient and correct, re-derived here rather than inherited: 14 of 14 P31-91 table rows match an ANCHOR
literal (all 14 tested, 0 unanchored); L6-L12 exist as 7 blocks covering the 7 comment figure groups; the
counts the close quotes on three strings reproduce (`'28 of the'` 0 -> 2, `'17 FAIL of 38'` 0 -> 4,
`'same-arm control'` 1 -> 6). The COMPLETE-over-NARROW decision is also right for the stated reason, and the
citation half is answered honestly: the repos share no file, so a pointer from relay_sec.go's comment would be
a dangling reference. I checked that independently (`git ls-files | grep -c 'relay_sec'` -> 0 in the docs repo;
`git ls-files | grep -c 'P31'` -> 0 in the product repo) and it holds.

---

## Q2 — DOES "closes ship with their unit" CONFLICT WITH ITS OWN EXEMPTIONS? **YES. Met for neither of the two instances that exist, and the "byte-identical" claim is false.**

The convention as shipped:

    $ git show 470ad63:P31_CITATION_INDEX.md | sed -n '/## Closes/,/close_artefact still/p'
    `git ls-files | grep -c '_CLOSE'` -> 5 at d710051, all P23/P25 reviews; no P31-9x `*_CLOSE.md` had ever
    been tracked here. ...
    **Stated convention from P31-101 onward: closes SHIP with their unit.** ...
    P31-101's own close ships the same way. `close_artefact` still records the /tmp working path each unit
    wrote to; the tracked sibling is the shipped one, and the two are byte-identical at the commit that
    introduces them.

The census half is right for its revision and stale for the head:

    $ git ls-tree -r --name-only d710051 | grep -c '_CLOSE'
    5
    $ git ls-files | grep -c '_CLOSE'
    7
    $ git ls-files | grep '_CLOSE' | grep -c P31
    2

The instance check, both units:

    $ git log --all --oneline --diff-filter=A -- P31-100_CLOSE.md | wc -l
    0
    $ git ls-files | grep -c 'P31-100_UNIT'
    0
    $ git log --all --oneline --diff-filter=A -- P31-101_CLOSE.md
    7af87c5 P31-101: commit the unit's own records — the artefact, the close, and P31-99's regenerated UNIT record

P31-100 fails twice over: its close was never tracked in any commit, and its UNIT record is absent from the
repo entirely — while P31-99's and P31-101's are both present, so the set is not uniform either. P31-101's
*path* is tracked; the document at that path is not the close this brief asks me to judge:

    $ git show 470ad63:P31-101_CLOSE.md | wc -c ; git show 470ad63:P31-101_CLOSE.md | wc -l
    3155
    56
    $ git show 470ad63:P31-101_CLOSE.md | grep -c '^## A[1-6]'
    0
    $ wc -c < /opt/data/tmp/probe123/P31/P31-101_CLOSE.md ; wc -l < /opt/data/tmp/probe123/P31/P31-101_CLOSE.md
    10269
    169
    $ grep -c '^## A[1-6]' /opt/data/tmp/probe123/P31/P31-101_CLOSE.md
    6
    $ git show 470ad63:P31-101_CLOSE.md | md5sum ; md5sum < /opt/data/tmp/probe123/P31/P31-101_CLOSE.md
    e3ca442a48da0dd1333190fef7debee9
    6e1a18b5f7dc8cf148510567965d5d10

The tracked file is the child's 56-line summary (line 3: "unit: P31-101 (coder=index-completeness)"); the
parent-authored close — the one with A1-A6, the self-correction account, and the char/byte table — is the
10269 B document, and it is untracked. So "byte-identical" is false by 7114 bytes and by content: the shipped
close carries none of the findings the parent's close reports. And the record's own field still points out of
the repo:

    $ git show 470ad63:P31-101_UNIT.json | grep close_artefact
      "close_artefact": "/opt/data/tmp/probe123/P31/P31-101_CLOSE.md",

Same for P31-99 (`close_artefact` -> /opt/data/tmp/...) and for P31-100, whose close_artefact names a file
that is in no commit. The convention's stated rationale — "a `close_artefact` path pointing outside the repo
is the same defect class as a marker pointing at a /tmp copy" — is live in all three records the unit touched.

**What the convention requires and whether it is met:** it requires the close to ship with its unit, at the
path the record names, as the same bytes. Met for neither instance. P31-99's close *is* tracked and *is* the
same document (md5 d9dd4cbb identical, 7409 B both), so the unit's retro-fit of P31-99 genuinely worked — but
its `close_artefact` field was left pointing at /tmp anyway, so even the compliant instance fails the reason
the rule was written. That is exactly the class the brief names: a rule declared while the declaring unit is
the counter-example, as with an index that declares itself sole authority while partial.

On the framing in the brief: the parent can commit to this tree — it committed P31-101_CLOSE.md itself at
7af87c5. What it cannot do is commit *its own* close as the same path, because the child's close already
occupies it and the parent authored a different document afterwards (`/tmp` mtime 15:39:11, after all five
commits, latest at 15:26:10). "Cannot" is the wrong word for the untracked parent close; "did not, and then
asserted byte-identity across the difference" is the accurate one.

---

## Q3 — THE A6 CHAR/BYTE TABLE: **the parent's reading verifies on all five commits; the table is consistent within a document and not across two; the self-correction account is accurate and incomplete.**

Measured with all three instruments, one command per commit, in the form that produces every cell:

    $ for c in 3b09130 d187886 5fa81dc a1c63fc d710051; do printf '%s  ' $c; \
        git show $c:P31-91_PROSE.md | sed -n 1p | python3 -c 'import sys;l=sys.stdin.readline().rstrip("\n");print("chars=%d content_bytes=%d"%(len(l),len(l.encode())),end="  ")'; \
        git show $c:P31-91_PROSE.md | sed -n 1p | wc -c | tr -d '\n'; echo; done
    3b09130  chars=870  content_bytes=874  875
    d187886  chars=696  content_bytes=702  703
    5fa81dc  chars=690  content_bytes=698  699
    a1c63fc  chars=739  content_bytes=747  748
    d710051  chars=739  content_bytes=747  748

The parent's close (lines 123-127) prints exactly these three columns and its reading is correct: the chars
column is content characters without the newline, the third column is `sed -n 1p | wc -c`, and the third is
content_bytes + 1 for all five, uniformly. 739/748 is therefore two instruments, not an arithmetic error: 4 of
the 739 characters are em dashes (3 bytes each, 8 extra bytes over 739). Reproduced, not inherited.

    $ git show d710051:P31-91_PROSE.md | sed -n 1p | python3 -c '... non-ascii in line 1 ...'
    chars 739 bytes 747 nonascii_count 4 extra_bytes 8
    (75, '—', '0x2014', 3)
    (186, '—', '0x2014', 3)
    (485, '—', '0x2014', 3)
    (526, '—', '0x2014', 3)

The table is internally consistent. It is not consistent *between* the two documents of this unit: the index's
history table labels the wc -c column "bytes",

    $ git show 470ad63:P31_CITATION_INDEX.md | sed -n '371,376p'
        $ for c in 3b09130 d187886 5fa81dc a1c63fc d710051; do ...
        3b09130 chars=870 bytes=875     (P31-97's marker — the "870 → 748 chars" figure mislabels bytes)
        d187886 chars=696 bytes=703
        5fa81dc chars=690 bytes=699
        a1c63fc chars=739 bytes=748
        d710051 chars=739 bytes=748     (unchanged by P31-101: this unit appends to the index, not the marker)

whereas the close's table calls the *content* byte count "bytes" (702) and puts wc -c (703) in a third column.
One word, two objects, one unit, two documents. There is even a third reading in play — `wc -m` on the a0e2d80
line 1 returns 740 because GNU `wc -m` counts the newline it reads:

    $ git show d710051:P31-91_PROSE.md | sed -n 1p | wc -m
    740

**Is two instruments in one cell acceptable in a document whose subject is precision?** For this cell, yes —
conditionally. The index's marker paragraph names its instrument ("`sed -n 1p | wc -c` = 748 counts the
newline; the character count is 739"), so a reader can re-derive both numbers and the pairing is honest. What
is not acceptable is the bare form in the artefact's A6 bullet, "**739 chars / 748 bytes**", and the history
table's unqualified "bytes=", because a reader who takes 748 as the size of the line is 1 byte and 9 characters
out, which is precisely the defect P31-100 charged. The fix is a unit in the label, not a new number.

**The self-correction account is accurate.** The close says its first draft called d187886 "695/702, off by
one" and that one command disproved it. Measured: chars = 696, content bytes = 702. 702 was right and 695 was
one short of 696, so the draft was the parent's arithmetic error, as claimed, and the correction is
reproducible. This is the only number in the parent's close that I could reproduce exactly, which is the point
below.

**But the account is incomplete in the same section.** The same A6 paragraph carries a census triple, twice,
that is false:

    $ /opt/data/tmp/probe123/P31/P31-101_CLOSE.md, lines 114-115 and 139-140
    Extended and restored, measured: P31-90_REGATE 2 hits, P31-92_REGATE 3, P31-94_REGATE 3
    ... (P31-90 2 hits, P31-92 3, P31-94 3, the occupant note present as one clause)

    $ for f in P31-90_REGATE.md P31-92_REGATE.md P31-94_REGATE.md; do printf '%s ' $f; git show d710051:$f | grep -c ':242'; done
    P31-90_REGATE.md 0
    P31-92_REGATE.md 2
    P31-94_REGATE.md 2

Measured 0 / 2 / 2; the close says 2 / 3 / 3, and no instrument I tried yields 2/3/3 (P31-90 is 0 under
`:242`, `242`, `:24[0-9]` and `:2[0-9][0-9]`). The child's artefact has it right — "P31-90_REGATE.md 0 `:242`,
P31-92_REGATE.md 2, P31-94_REGATE.md 2" — so the parent's close is wrong where its child was correct, and did
not notice. The A6 occupant clause itself does verify: `grep -c` for the clause -> 1, restored as one clause.

### The parent's close is bound to an artefact two commits stale

    $ grep -n '18351\|e2ed64be' /opt/data/tmp/probe123/P31/P31-101_CLOSE.md
    7:artefact: .../P31-101_RECORDS.md — 18351 B,
    8:sha256 e2ed64be7a732ccb818d71e6816ce2f9206d77b2f8e9e8642f7208ab32b88f6d
    $ for r in 7af87c5 671c2b7 f385f9d 470ad63; do echo -n "$r "; git show $r:P31-101_RECORDS.md | sha256sum | cut -c1-16; done
    7af87c5 e2ed64be7a732ccb          18351 B
    671c2b7 b9950c1ab54dd2ef          20499 B
    f385f9d b9950c1ab54dd2ef          20499 B
    470ad63 08c786e6d5cd6450          20499 B

e2ed64be is the blob at 7af87c5 — the artefact *before* its Verification section existed. The /tmp copy the
close bound is that stale blob (18351 B, mtime 15:24:08) and it differs from the shipped record by the entire
Verification section:

    $ diff <(git show 470ad63:P31-101_RECORDS.md) /opt/data/tmp/probe123/P31/P31-101_RECORDS.md | wc -l
    40        # "## Verification" .. "RESULT: PASS" absent from the bound copy

So the parent's close certifies a document that is not the shipped artefact. This is the brief's own warning
("three parents running have each verified the wrong object") landing a fourth time, and it is in the close
whose Q3 self-discipline I was asked to judge.

---

## Other record-layer findings (M2, corrected by the unit, one introduced by it)

    $ git show 470ad63:P31-101_UNIT.json | python3 -c '... commit_total ...'
    stated 1459/176, files listed 9
    $ git diff --numstat d710051..671c2b7 | awk '{a+=$1;r+=$2;n++}END{print "files="n, a"/"r}'
    files=10 1459/176
    $ git diff --numstat d710051..671c2b7 -- P31-101_UNIT.json
    92	0	P31-101_UNIT.json

The total is right and the file list omits the tenth file (92/0): a consumer summing `commit_total.files` gets
1367/176, not 1459/176. Same class as Q3 — the number is honest, the enumeration under it is not.

A4 mixes its own instruments and then calls a reproducible number unreproducible. Same three commands, both forms:

    $ for u in P31-95 P31-96 P31-97; do git show d710051:${u}_UNIT.json | python3 -c 'import json,sys;print(json.load(sys.stdin)["record_correction"])' | md5sum; done
    f93eddd1dfdfd9fb6529dc738c059f0d  -        (print(): newline appended)
    f93eddd1dfdfd9fb6529dc738c059f0d  -
    f93eddd1dfdfd9fb6529dc738c059f0d  -
    $ ... print(json.load(sys.stdin)["record_correction"],end="")' | md5sum   (end="": no newline)
    1d141c0ea1a0b20b1564b68c64f8a602  -        (the artefact's "before")
    1d141c0ea1a0b20b1564b68c64f8a602  -
    1d141c0ea1a0b20b1564b68c64f8a602  -
    $ same two forms at the shipped 470ad63
    print()    P31-95 1f29858119a705ab2eb0eabb7fc3a909   P31-96 dd08c6755f388da5927c22c8b5bd9f02   P31-97 b4ce722f1451459fcbec987299d175d3
    end=""     P31-95 5877fcc35c27a0cf945fb69de073fecb   P31-96 644531ddc6c14492f23ccc34d2275fa7   P31-97 49622f08a55312c9be476112d08dce7a

The close's three after-values reproduce exactly, and so does the brief's before-value f93eddd1 — both under
`print()`. The artefact's "before" (1d141c0e) and the index's after-values (5877fcc3 / 644531dd / 49622f08) are
the `end=""` form. Two instruments, four numbers, all reproducible. The artefact nonetheless states:

    $ git show 470ad63:P31-101_RECORDS.md | sed -n '195,197p'
    Note on the brief's own number: it quoted the shared string as md5 f93eddd1dfdfd9fb6529dc738c059f0d.
    That value does not reproduce under any derivation I ran (value md5, raw JSON line md5, whole-file
    md5 of each record, at both a1c63fc and d710051 — the three whole-file md5s are ead14985…, cfe2245a…,

It reproduces in one step. "Under any derivation I ran" is true and the conclusion drawn from it is false —
the same class as Q3's 2/3/3: a measurement that is honest about its instrument and wrong about the world.

The index also prints one command that cannot be run, in the section that argues receipts must be openable:

    $ git show 470ad63:P31_CITATION_INDEX.md | sed -n '30p'
        $ grep -c '^| ' P31-91_PROSE.md | grep -v ... (14 rows; all 14 have an anchor in L1-L3, L6-L12)

The claim is true (all 14 rows match an anchor literal — I tested each one) and the command is elided. A
placeholder standing where a proof should be, in the file whose subject is proofs.

---

## Hostile attacks, and what happened

1. **The anchors are green because they are trivial.** Confirmed: 41 x expected-1 string presence, 0 testing
   a figure's truth. Not fatal on its own — but L7 demonstrates the gap is live, not theoretical.
2. **The unit added a receipt that reproduces the defect it was built to remove.** Confirmed and blocking:
   L7 prints 1 and 2 over the two files L1 declares contain 0 and 0.
3. **The convention is declared by a unit that violates it.** Confirmed: P31-100's close in no commit, its
   UNIT record absent, P31-101's tracked close 3155 B against the parent's 10269 B, "byte-identical" false,
   `close_artefact` still pointing out of the repo in all three records.
4. **The self-correction section is theatre — one honest correction covering a wrong census.** Upheld: the
   695/702 account is accurate and reproducible, the 2/3/3 census beside it is false twice and uncorrected.
5. **The close certifies a stale object.** Confirmed: sha e2ed64be is the 7af87c5 blob; the shipped record is
   two commits and 40 diff lines later.
6. **Product-file citations under a pinned blob need no anchor because they cannot move.** Refuted by
   measurement: relay_ws.go:1618 is a closing brace; the abort is :1617. Pinned means reproducible, not correct.

Drift check — request: grade three questions plus the close's account, from the shipped blobs, without
deciding either policy question or touching product code. Kept: nothing in this artefact decides blind
carry-under-`require` or A3 cleartext identity-selection; no product byte read except by `git show`; no
historical gate or close edited; no suite run. Implementation drift found in the child: L7's receipts, the
'41 dash' mis-description, the elided command. Verification drift found in the parent: 2/3/3 census, stale
artefact binding, byte-identical. Escalated rather than resolved: whether the pin half of each claim can be
made auditable at all from logs that carry no pin — that is a design question for the parent, not a defect
I should rule on.

---

## Fix list (minimal, numbered, in order)

1. **L7 receipts.** Either print the logs that actually return 1 and 2 — `p3188_logs/p3188_MD_head_load_c8.log`,
   `p3188_logs/q_HEAD_MD_load_c8_rep2.log`, which L1 already names — or state the claim at its measured 0 and 0
   and reconcile it with L1 in the same block. Re-run in the printed form before the numbers are committed.
2. **Say what the 41 do not cover.** Add one sentence to "How to use an anchor": the set verifies that each
   anchored sentence exists at the named revision; it does not verify that a receipt's number is true, and the
   receipts are the half a reader must check by hand. This is the honest version of what the file already
   implies.
3. **Delete or correct the dash/zero sentences.** `Some rows print a count of 0 on purpose` (index) and
   `Two of those 41 are '-'` (artefact §A1): 0 of 41 rows expects 0 and 0 carries a '-' field. Describe the two
   L1 zeros as receipts outside the anchor set, which is what they are.
4. **Correct :1610/:1618 in the product comment.** The abort is at :1617. That is a product byte, so it needs
   its own product-authorised unit — book it beside the existing relay_sec.go pointer item rather than
   leaving the index's demotion rule asserting correctness for a wrong number.
5. **Q2, one of two ways.** Either track the parent-authored P31-100_CLOSE.md and P31-101_CLOSE.md and replace
   the child's 56-line summary with the document it claims to be, or restate the convention as "from P31-102
   onward" and record 100 and 101 as the two non-complying instances, with the reason. Delete "byte-identical":
   it is false across 3155 B and 10269 B.
6. **A4, one instrument.** Print before and after md5 with the same form, and stop calling f93eddd1
   unreproducible — it reproduces with `print()` (newline), the form the after-values use.
7. **`commit_total.files`.** Add `P31-101_UNIT.json` (92/0) so the enumeration sums to the stated 1459/176.
8. **Index line 30.** Replace the elided `grep -v ...` with a command that runs and prints 14.

Not a fix, recorded only: the product size claim is right and the suite is genuinely not owed —
`git diff --numstat dbaaa20..a0e2d80` -> `2 0 internal/server/relay_sec.go`, wt-p3001 at a0e2d80 with porcelain
0. No executable byte differs; nothing above is a green line and none was run.

---

reviewed_by: reviewer=p31101-index-gate
verdict: FIX-FIRST
verdict_sha_of_head: a0e2d803e2a3665caeec44775e6e0fc456aff1a7
