VERDICT PASS /opt/data/tmp/router/M1_EXIT.md dd8c6ac104a8b48722577b95aea736ef2230d34cf8cf54ac047a1bd242d63442 head=408d80068669fe5d65af980f15333cdd74e1e9f5

# M02-15 — re-gate M02 after M02-14 (.importlinter repair) and M02-16 (carried pins)

- unit: M02-15 (owner reviewer=gate, research_leg NONE)
- measured head: 408d80068669fe5d65af980f15333cdd74e1e9f5 (origin/remove-swap; worktree /opt/data/tmp/router/m0215/wt/hermes_router, clean)
- commits gated: 28c0353 (M02-14, 4 files +285/-66), 408d800 (M02-16, 4 files +112/-5)
- prior gate: /opt/data/tmp/router/M1_MILESTONE_GATE.md (11715 B, sha256 174c253d5a39061dfade67522fa4c7e00a99a19cbf452bd30f7dbc1b9b344614) — FIX-FIRST at 45916c5, F1–F7
- exit measure (unchanged): /opt/data/tmp/router/M1_EXIT.md (7696 B, sha256 dd8c6ac104a8b48722577b95aea736ef2230d34cf8cf54ac047a1bd242d63442) — 4 PASS / 6 FAIL / 1 NOT RUN at 45916c5
- reviewed_by: reviewer
- verdict: PASS
- verdict_sha_of_head: 408d80068669fe5d65af980f15333cdd74e1e9f5
- suite (re-run at 408d800): lint-imports `Contracts: 8 kept, 0 broken.` rc=0 · gate tests 24 passed 23.35 s (test_m25_02 10, test_importlinter_parses 3, test_structure_check_floor 3, test_m02_10_edge_ledger 8; G4 prints `11 — pin 11; ignore entries 29 across 7 contracts; ledger rows 31`) · tests/config `5 failed, 90 passed` 290.45 s, all 5 pinned, in-scope drift 0 · gen_config --check 205 keys rc=0 · docs_drift --anchors 27 rc=0 · structure_check 140/140, at_target 26/140, r8 25/136 floor 25 rc=0 · pytest baseline still NOT RUN

## Ruling

PASS at 408d800 — M02 may close. Prior gate F1 (row 10) is fixed and measured: lint-imports parses, reports 8 contracts kept / 0 broken, rc=0; the repair removed no contract (the 8 contract ids are identical to 45916c5) and removed exactly one ignore entry (the stale `# edge: C5`); the other 11 added entries map to the 9 new direct edges named in M02-14 (C12, C13, C14, C15, E16 new ids; E1/E2/E3 restated; E4) and every ignore entry carries a `# edge:` id present in docs/edge-ledger.tsv (G4 gate passes). Prior gate F5 items are closed: baseline required 256→254 (2 rows dropped, both tests now pass at head: 2 passed, 32.21 s), ci.sh knob-gate step gained a pytest+pyyaml preflight (verified the branch fires on an interpreter without pytest), AT_TARGET_FLOOR pinned (tests/test_structure_check_floor.py, 3 passed). The four PASS rows reproduce at 408d800. Carried to M03 with owners: the 12 live HOLD-FOR-SCHEMA rows (owner M03/M03B per SPLIT §3 "input to M03"); C6 stays STALE in SPLIT (duplicate of the earlier F3 finding). Findings below are non-blocking; two need an M03 owner named (F2 deprecation rename; F1 §E row 9 number restatement).

## Item-by-item

1. §E row 10 — PASS at 408d800. `PYTHONPATH=/opt/data/tmp/router/m0215/pkg lint-imports` → `Contracts: 8 kept, 0 broken.` rc=0. Contract ids before/after identical (core-purity, core-no-cli, gate-no-api, passes-no-api, features-no-upward, lanes-no-upward, core-no-layers, features-lanes-no-root). Entry ledger delta: old 18 entries / new 29; removed {C5:1}; added {C12:1, E1:2, E2:2, C13:1, E3:2, E4:1, C14:1, E16:1, C15:1}. G4: `11 — pin 11; ignore entries 29 across 7 contracts; ledger rows 31`; 24 passed. The repair also set `allow_indirect_imports = True` on core-purity and re-enumerated its forbidden list from the tree (65 names incl. root + api/features/gate/lanes/passes; new gate test pins list == real non-core tree). E1 verification of the tests: 3+3+8+10 = 24 collected, 24 passed.
2. Row 9 pin 11 — justified. Independent parse of .importlinter: 11 ignore entries on the five ladder contracts (6 gate.registration→api.*, 1 passes.dispatcher_pre→api.router_tools, 1 features.banners.unified_inject→gate.registration, 3 core→features.detection.{attestation,denial_class}/gate.registration); all 11 load-bearing because import-linter refuses an ignore entry that matches no live edge (the 45916c5 failure mode) and the tool now returns rc=0. NOTE: the pin is an entry count, not a distinct-edge count — M02-14's comment says "11 entries over 9 distinct edges"; I measure 11 distinct pairs among the five ladder contracts (the 7 original pairs are 7 distinct; E1/E2/E3 appear twice only across core-purity + core-no-layers, not within the ladder set). The pin value 11 is right for the ladder set; the "9 distinct" comment is off by two (F3).
3. M02-16 items — all real. (a) tests/baseline_failures.txt: 254 required + 13 optional (counted from file: 254/13), two rows removed (test_unresolvable_call_sites_are_pinned, test_a_effective_gate_key_tuple_byte_equal_across_fleet); both re-run green at 408d800 (2 passed, 32.21 s). tests/config at 408d800: 5 failed, 90 passed; all 5 failing nodes present in the pin file (5/5); no tests/config node in the PINNED-RED-NOW-GREEN list ⇒ in-scope drift 0. (b) ci.sh knob-gate preflight present at scripts/ci.sh:44-55; simulated on an interpreter lacking pytest: branch fires with `ERROR: knob-gate step cannot run…` and FAILED=1. (c) tests/test_structure_check_floor.py: AT_TARGET_FLOOR==25 pinned + comparison-live probe, 3 passed.
4. Carried ownership — HOLD-FOR-SCHEMA 12 live rows (A4, A13, A18, B7, B8, B9, B10, B11, C1b, C4, C5, D1) → M03/M03B per SPLIT §3. C6 STALE row remains in SPLIT at :108/:112/:140 (still listed as HOLD-FOR-SCHEMA at :112 and :140; its pin already exists — M02-13 F3) → M03 should drop it. ignore_imports→ignored_imports deprecation rename: open in both M02-14 and M02-16 artefacts, **no owner named** → F2. Row 11 pytest baseline: still NOT RUN; no full-suite junit claimed or produced; honest label intact.
5. Four PASS rows re-run at 408d800 and unchanged: gen_config --check `in sync: 205 keys` rc=0; docs_drift --anchors `OK — 27 anchors resolve` rc=0; structure_check 140/140, at_target 26/140 (18.6%), r8 25/136 (18.4%) floor 25, OK rc=0; gate tests 24 passed.
6. Head: 408d80068669fe5d65af980f15333cdd74e1e9f5. Verdict: PASS.

## Findings (non-blocking)

F1 — §E row 9 target ("direct upward edges 7 — +0 added") no longer describes the tree: measured 11 on the five ladder contracts at 408d800 (and 29 ignore entries over 7 contracts / 26 distinct pairs overall). None of the 11 is new code: the 7 original pairs are still the 7 original pairs, the additions are one previously-unlisted live edge (features.banners.unified_inject -> gate.registration, ledger E16) and three restatements (E1/E2/E3 on core-no-layers). The plan's 7 came from a config that could not parse (prior gate F2). Action: M03 restates §E row 9 to 11 and re-measures at the M03 base.
F2 — `ignore_imports` → `ignored_imports`: import-linter 2.15 prints 7 deprecation warnings per run (one per contract that carries an ignore block); rename is deliberately deferred because tests/test_m02_10_edge_ledger.py parses the old spelling and G4 would have to change in the same edit. No owner named in any artefact → the M03 dispatch must assign it (single unit: .importlinter + G4 parser together).
F3 — tests/test_m02_10_edge_ledger.py comment says "11 entries over 9 distinct edges"; measured 11 distinct pairs within the five ladder contracts. Comment only; pin and gate logic unaffected.
F4 — ci.sh's fast knob-gate step (scripts/ci.sh:54-55) runs only test_m25_02 + test_m02_10_edge_ledger; the two new guard tests (tests/config/test_importlinter_parses.py, tests/test_structure_check_floor.py) run only in the full `pytest tests` step (ci.sh:21). lint-imports itself runs at ci.sh:28. Coverage exists; the fast step does not include the new guard tests.
F5 — carried but unowned: the deprecation rename (F2). Everything else in the prior gate's F5 is closed by M02-16.
F6 — pre-existing pin-file prose drift, unchanged: tests/baseline_failures.txt:11 still reads "259 red = 257 required + 2 optional-of-9" (historic note) while the file measures 254 required + 13 optional (the required marker line :60 was updated to (254) by M02-16). Cosmetic; counts in evidence come from the file itself.

## Nemesis attacks (all addressed)

1. "Green by deletion" — diffed contract ids (8 identical), counted entry delta (removed only C5; 11 added with ledger ids), confirmed each id owner-filled (C12–C15 owner "coder (M02-14 config repair)", E16 owner "r8-architect"), and G4 green. Addressed.
2. "Pin 11 is still an inventory" — re-parsed independently; 11 entries = 11 distinct live pairs; rc=0 means every entry matched a live edge (import-linter rejects unmatched); a lowered count would have meant fewer exemptions and the tool would still be green only if the edges were absent — they are present in the source lines (E16 at features/banners/unified_inject.py:602). Addressed.
3. "M02-16 baseline drop hides a red" — re-ran the two dropped tests (2 passed) and the whole tests/config scope (5 failed, all 5 pinned; no in-scope greenward). Addressed.
4. "Row 11 NOT RUN sneaks to PASS" — not claimed; still NOT RUN and stated so; tests/config scope is the only measured baseline evidence at head.
5. Recipient seat (lane planner / M03 owner): carried rows with owners, two new owner-assignments (F1 restatement, F2 rename), and the one honest NOT RUN.

## Drift check

- request-drift: brief said verify at 408d800 and not accept the artefacts' own numbers — every number re-run or independently parsed; artefacts' claims matched.
- implementation-drift: measured at 408d80068669fe5d65af980f15333cdd74e1e9f5; worktree /opt/data/tmp/router/m0215/wt/hermes_router clean; scratch junit at /opt/data/tmp/router/m0215/junit_config.xml.
- verification-drift: load-bearing claims E1/E2 (tool output re-run, tests re-run); JUnit scope caveat stated in item 3.
