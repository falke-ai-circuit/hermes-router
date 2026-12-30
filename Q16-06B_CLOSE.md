# Q16-06B — CLOSE RECORD (MANTLE_MORPH, F2 ruling)

**Commit:** 8fc92ae823250ae73715454f3040f53eb288d0f6
reviewed_by: architect
verdict: PASS
verdict_sha_of_head: d15600f18426

unit: Q16-06B (owner: architect=ruling)
repo: /opt/data/projects/MANTLE_MORPH/worktree @ morph-w1 — heads 8fc92ae (artefact), 2a00f8a (header sha); pushed to origin/morph-w1
artefact: /opt/data/tmp/mantle/Q16/Q16-06B_A04_RULING.md == docs/reviews/Q16-06B_A04_RULING.md
ruling: F2 = option (a) — /data/uploads/hello.s gains `  call add` after the `_start:` label (14 → 15 lines; nodes 2 / edges 1); A04 row text UNCHANGED (Q16-02 §4 line 319). Staged by coder via POST /api/binary/upload (handler_upload.go:33-34); bytes of record internal/similarity/testdata/asm/hello.s. Divergence = fixture-set defect (Q16-01 staged a call-free hello.s against §1.5 `edge_count ≥1 (fixture has a call)`), not a gate-row defect.
units changed: Q16-06A (F1 fix + fixture restage), Q16-06C (re-gate: A04 verbatim after restage; precondition node_count 2 / edge_count 1).
open item: CT100 restage not yet performed (coder, Q16-06A); reviewer CT100 write was out of scope for the gate unit.
