# P31-107 — close record: the lag is adopted as the rule, and the last two records land

**Commit:** a0e2d803e2a3665caeec44775e6e0fc456aff1a7
base: a0e2d80 (docs-only; product base == head, porcelain 0, zero P31 files in that tree)
repo: /opt/data/tmp/probe123/wt-p3001 (HEAD a0e2d80, porcelain 0)
docs head at start: 4c899e4 in /opt/data/plugins/hermes_router (porcelain 0)
artefact: P31-107_RECORDS.md — /opt/data/tmp/probe123/P31/P31-107_RECORDS.md
author: coder=lag-adopter
reviewed_by: null (awaiting the next gate)
verdict: NEEDS-REVIEW
verdict_sha_of_head: a0e2d803e2a3665caeec44775e6e0fc456aff1a7

## A1 — P31-106_CLOSE_PARENT.md, 10555 B, verbatim

    /tmp    e14ec69c7405b2718b3582c75e66c21837e54c8ca4c0918269e107b931c23dab  10555 B
    tracked e14ec69c7405b2718b3582c75e66c21837e54c8ca4c0918269e107b931c23dab  10555 B
    blob    e14ec69c7405b2718b3582c75e66c21837e54c8ca4c0918269e107b931c23dab  10555 B  (git cat-file -s)

Byte-identical three ways. Landed at `62a4ecb`, 170 added / 0 removed — nothing already tracked moved.
The document carries `verdict_sha_of_head a0e2d80` and a close_gate PASS at wt-p3001 a0e2d80, so it was
copied, never edited: a byte change would invalidate the gate result it records.

## A2 — P31-103_UNIT.json, 1323 B, verbatim — INCOMPLETE, and committed AS-IS

    /tmp    sha256 822d517d4a0a8ab4f28b4535fa368da0cbd2dd8bcb150fafa9f648f4e6f184a9
    tracked sha256 822d517d4a0a8ab4f28b4535fa368da0cbd2dd8bcb150fafa9f648f4e6f184a9

Branch taken: **as-is.** Read before commit; no placeholder tokens (`grep -Ei
'pending|todo|tbd|placeholder|fixme|XXX'` -> 0), verdict populated (`FIX-FIRST`), `reviewed_by` and
`verdict_sha_of_head` populated. Two structural defects recorded, not patched:

1. `verdict: FIX-FIRST` is 103's *gate* verdict, and the artefact it points at
   (`P31-103_REGATE.md`) says FIX-FIRST on its own line 11 — so the record is populated and misleading at
   once, since later units re-gated and repaired the findings and nothing in the record says so.
2. `close_artefact` is the absolute `/opt/data/tmp/probe123/P31/P31-103_CLOSE.md` while `P31-103_CLOSE.md`
   is tracked (8875 B, at `d8281e3`, sha256 `1410a5e0…`, byte-identical to the /tmp file). It resolves on
   disk, fails the census's repo-resolvability test — the P31-99 defect shape repeated. P31-103 is the
   second unit of this band still carrying it.

Patching either field to make a census read clean is the falsification class this chain exists to correct.

## A3 — census at the head produced

    $ python3 /opt/data/tmp/probe123/P31/_p31105_a3_census.py 62a4ecb
    tracked files at the (b) paths: 16  (5 close, 5 parent, 6 record)
    units with both (fully (b)-compliant): 4  P31-101 P31-104 P31-105 P31-106
      of those, close_artefact resolves:   5  P31-100 P31-101 P31-104 P31-105 P31-106
    units in the P31-100+ band: 6  (P31-100 P31-101 P31-103 P31-104 P31-105 P31-106)
    never committed: P31-100_CLOSE.md  7755 B

**4 compliant of 6** (was 3 of 6 at 4c899e4: +1 numerator, denominator unchanged, because this commit
lands P31-106's parent close on a row already in the band). No regression: the one record that does not
repo-resolve, P31-103, did not at 4c899e4 either, for the A2 reason. Disk-level resolution is 8 of 8.

## A4 — the index sentence

`(b) is NOT in force — 3 fully compliant units` replaced by **"in force — with one permanent named
exception and one by-design lag"**, separating (iii) 4 compliant units of the band, (i) P31-102 the
parent-owned instrument with no document in this tree and therefore no census row, (ii) the by-design lag
on the newest unit, plus the band reconciliation 7 = 4 + 1 + 2. `grep -c '^ANCHOR'` -> 41, unchanged.

## A5 — closed / deliberately left

Closed: the record-provenance repair chain (all 100+ closes tracked, all `close_artefact` fields resolve on
disk, 41/41 citations hold). Left, not started: the `:1617` product citation (product-authorised unit);
P31-102 (parent-owned, unarmed); the stale `scripts/baseline_check.py` pin (47 rows vs 150 failing ids —
fleet re-pin, not a docs unit); P31-103's two record defects; P31-100_CLOSE.md, a sweep item.

## Finding — no successor, and why that is the correct end state

Each unit commits its predecessor's parent close because the parent authors a close it cannot commit across
the write boundary. So the newest parent close is always uncommitted, and a unit booked to "close the lag"
lands one close and deposits its own: the count of uncommitted parent closes after such a unit is 1, as
before. P31-104, then P31-105, then P31-106 reproduced the state each was booked to remove. The end state
is a documented lag plus a standing sweep. This document is the documentation; **no successor is booked.**
