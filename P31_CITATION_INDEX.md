# P31_CITATION_INDEX — the sole live authority for every live claim in the P31-9x chain

owner: coder=citation-key-repair
created: 2026-12-05 (P31-99)
canonical: /opt/data/tmp/probe123/P31/P31_CITATION_INDEX.md
also committed as: P31_CITATION_INDEX.md in /opt/data/plugins/hermes_router (where the records it governs ship)
product head under discussion: a0e2d803e2a3665caeec44775e6e0fc456aff1a7 (wt-p3001, porcelain 0)

## SCOPE DECLARATION — read this before any older record

**As of 2026-12-05 no line number in any P31-9x record is live: P31-91_PROSE.md, P31-93_CORRECTIONS.md,
P31-95_CORRECTIONS.md, P31-96_REGATE.md, P31-97_MARKERS.md, P31-98_REGATE.md and every P31-9x_CLOSE.md
are historical documents; their line addresses record where a thing was when the line was written, and
this index is the only file whose claims are current. Read them for provenance, cite this index for truth.**

A line number is not a citation. A citation is (claim, receipt, content anchor) and this file is where
those live. Every marker written from here on points at an anchor in this file, not at a number in
another document.

## How to use an anchor

Each anchor below is a literal string that `grep -c` returns exactly 1 for, in the named file. The proof
column prints the command and its count. A reader resolves a claim by grepping the anchor; the line
number it lands on is an output of grep, never an input to a citation.

## Live claims

### L1 — the superseded load receipt (P31-91_PROSE.md row, corrected by P31-93)

claim: The P31-91 table row `1 of 8, 2 of 8 PASS under load` cites p3190_MD_load_c8_r1/r2, and those
logs contain PASS=0 and PASS=0 — the cited support does not contain the figure. The true receipts are
p3188_MD_head_load_c8.log (PASS=1) and q_HEAD_MD_load_c8_rep2.log (PASS=2).

receipts:
    $ grep -c '^--- PASS' p3190_logs/p3190_MD_load_c8_r1.log   -> 0
    $ grep -c '^--- PASS' p3190_logs/p3190_MD_load_c8_r2.log   -> 0
    $ grep -c '^--- PASS' p3188_logs/p3188_MD_head_load_c8.log -> 1
    $ grep -c '^--- PASS' p3188_logs/q_HEAD_MD_load_c8_rep2.log -> 2
    (receipt root: /opt/data/tmp/probe123/)

content anchor (row):     `^| 1 of 8, 2 of 8 PASS under load`      in P31-91_PROSE.md   -> grep -c = 1
content anchor (marker):  `^\[SUPERSEDED RECEIPT\]`                in P31-91_PROSE.md   -> grep -c = 1
replacement row:          `CORRECTED ROW`                          in P31-93_CORRECTIONS.md -> grep -c = 1

### L2 — the BRE/-nE grep (the claim P31-95/P31-97 repaired)

claim: The grep printed with UNESCAPED pipes over the shipped comment returns RC=1 and 0 bytes; the
`-nE` form returns RC=0 and exactly one hit, at internal/server/relay_sec.go:562, and that hit is
legitimate documentation of base-pin instability (37 of 37 in one run, 36 PASS + 1 FAIL in the next,
same pin, same command). The `:562` here is a line number inside a commit-pinned product file, which is
the one kind of address in this chain that has never needed repair.

receipts:
    $ cd /opt/data/tmp/probe123/wt-p3001
    $ grep 'of 37|16 of 21|37 of 37' internal/server/relay_sec.go >/tmp/o1; echo RC=$?; wc -c </tmp/o1
    RC=1
    0
    $ grep -nE 'of 37|16 of 21|37 of 37' internal/server/relay_sec.go; echo RC=$?
    562:	// either: -count=1 quiet over its 37-cell set gave 37 of 37 PASS in one run
    RC=0

content anchors:
    `BROKEN COMMAND — DO NOT RUN AS WRITTEN`   in P31-93_CORRECTIONS.md -> grep -c = 1
    `^## CORRECTION — P31-95`                  in P31-93_CORRECTIONS.md -> grep -c = 1
    `either: -count=1 quiet over its 37-cell set` in wt-p3001/internal/server/relay_sec.go -> grep -c = 1

The heading `## CORRECTION — P31-95` still embeds the string ":142" in its own title. That is disclosed
and tolerated: the heading is findable by the text `^## CORRECTION`, and the count for that pattern is 1
because the only other heading in the file does not begin `## CORRECTION` (it begins `## RECEIPT ROOTS`).

### L3 — the quiet-arm control (P31-93 CORRECTION 2)

claim: the comment's 7-of-8 quiet-cell figure carries its own same-arm control, and the mutation's
38-of-38 focused figure is receipted by p3190_MD_focus38_quiet.log.

receipts:
    $ grep -c '^--- PASS' p3190_logs/p3190_MD_quiet_c8.log        -> 7
    $ grep -c '^--- PASS' p3190_logs/p3190_MD_focus38_quiet.log   -> 38

content anchors:
    `^| 7 of 8, -count=8 quiet, cell alone`     in P31-91_PROSE.md -> grep -c = 1
    `^| 38 of 38 PASS, -count=1 quiet, focused set` in P31-91_PROSE.md -> grep -c = 1

### L4 — the receipt roots

claim: product paths cited by these records resolve from /opt/data/tmp/probe123/wt-p3001; the log roots
are p3188_logs/, p3190_logs/, p3186_logs/ under /opt/data/tmp/probe123.

receipts:
    $ ls /opt/data/tmp/probe123/wt-p3001/internal/server/relay_sec.go   -> present
    $ ls /opt/data/tmp/probe123/internal/server/relay_sec.go            -> No such file or directory
    $ ls /opt/data/tmp/probe123/P31/internal/server/relay_sec.go        -> No such file or directory

content anchor: `^## RECEIPT ROOTS`   in P31-93_CORRECTIONS.md -> grep -c = 1

### L5 — the unit records (corrected by P31-99)

claim: P31-95, P31-96 and P31-97 changed zero product bytes. Each close declares base = a0e2d80 = head,
so the product diff is empty. The documents each unit wrote are separate commits in
/opt/data/plugins/hermes_router, and those are what lines_* measure.

receipts:
    $ git -C /opt/data/tmp/probe123/wt-p3001 diff --name-only a0e2d80..a0e2d80 | wc -l   -> 0
    $ git -C /opt/data/plugins/hermes_router diff --numstat 3b09130^..3b09130 \
        -- P31-91_PROSE.md P31-93_CORRECTIONS.md
      1	1	P31-91_PROSE.md
      10	3	P31-93_CORRECTIONS.md
    sum -> 11/4     (this is the number P31-97_UNIT.json shipped as 8/3, underived)
    $ git -C /opt/data/plugins/hermes_router diff --numstat 590657c^..590657c \
        -- P31-91_PROSE.md P31-93_CORRECTIONS.md   -> 726/0
    $ git -C /opt/data/plugins/hermes_router diff --numstat 7d48482^..07cb368 \
        -- P31-96_REGATE.md                        -> 311/0
    $ git -C /opt/data/plugins/hermes_router cat-file -t a0e2d80
      fatal: Not a valid object name a0e2d80        (so head_sha_resolved must be false in THAT repo)
    $ git -C /opt/data/tmp/probe123/wt-p3001 cat-file -t a0e2d80   -> commit

content anchors: `"docs_commit"` in P31-9[567]_UNIT.json -> grep -c = 1 each
                 `"head_sha_resolved": false` in docs_commit blocks -> present

## Addresses demoted, not deleted

The following strings remain in the historical files and are correct only as dated observations. They
are listed here so nobody cites them as live: `:242`, `:243`, `:273`, `:285`, `:126`, `:142`, `:143`,
`:291`, `:307`, `:308`, and every `at :N when this line was written` clause. If a future marker must
refer to one of them, it must cite this sentence instead.
