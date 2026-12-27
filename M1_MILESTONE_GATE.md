VERDICT FIX-FIRST /opt/data/tmp/router/M1_EXIT.md dd8c6ac104a8b48722577b95aea736ef2230d34cf8cf54ac047a1bd242d63442 head=45916c59b209394eb3aa72f76b9727df360b9066 exit=4PASS/6FAIL/1NR

# M02-13 — T15 PHASE 2 milestone gate (M02)

- unit: M02-13 (owner reviewer=gate, research_leg NONE)
- gated artefact: /opt/data/tmp/router/M1_EXIT.md — 7696 B, sha256 dd8c6ac104a8b48722577b95aea736ef2230d34cf8cf54ac047a1bd242d63442
- parent close: /opt/data/tmp/router/M02-12_ORCH_CLOSE.md
- repo: /opt/data/plugins/hermes_router · measured head 45916c59b209394eb3aa72f76b9727df360b9066 (origin/remove-swap; worktree /opt/data/tmp/router/m0210/wt/hermes_router clean)
- reviewed_by: reviewer
- verdict: FIX-FIRST
- verdict_sha_of_head: 45916c59b209394eb3aa72f76b9727df360b9066
- suite (re-run at 45916c5): gen_config --check in sync 205 keys rc=0 · docs_drift --anchors OK 27 rc=0 · structure_check 140/140, at_target 26/140 (18.6%), r8 25/136 (18.4%) floor 25 rc=0 · gate tests 18 passed (32.11 s; G4 "7 — pin 7; ignore entries 18 across 5 contracts; ledger rows 28") · lint-imports rc=1 · pytest baseline NOT RUN (header 3113.52 s)

## Ruling

FIX-FIRST at 45916c5. M02's own slice is complete: of the 6 FAIL rows, 5 (rows 1,2,3,4,7) are exactly the rows in the M02-01 §3 HOLD-FOR-SCHEMA list (A4,A13,A18 / C1b,C4,C5 / B7,B8,B9 / B10 / D1) and are carried to M03; the 4 PASS rows reproduce at head. The blocking finding is one: §E row 10 (`lint-imports` 8/8 contracts rc=0) is FAIL, is not a HOLD-FOR-SCHEMA row, and has no valid owner or valid remediation — the exit's "8/8 at f702c81" baseline is false (measured rc=1 there) and the stated "one deletion" fix is false (the config has three independent parse defects; after repairing all three in a scratch worktree the tool reports 3 contracts kept, 5 broken, 36 broken pairs). The unit that must run before M02 closes: a guard-config repair unit (lane-assigned; proposed id M02-14, owner coder=build) — see F1/F5 scope — then re-gate.

## Row verification (each row checked at the head, not re-read from M1_EXIT)

| # | claim | check at 45916c5 | agree |
|---|-------|------------------|-------|
| 1 | FAIL dead symbols 18→0; 3 remain (A4,A13,A18) | 15 CLEAN-NOW names all 0 hits (agent_provider, provider_overlay_base_url, read_banner_records, host_provider_provider, _session_state, turn_incarnation, reset_render_scopes, clear_att_type, clear_route_class, reset_scope, breaker_state, _prune_locked, complexity_mode, shadow_enabled, adaptive_cfg); survivors: core/delivery_decision.py:236 sanctioned_markers_in, pre_render.py:1699 _pairable_tool_call_id, features/banners/unified_inject.py:681 _marker_present — all three in SPLIT §3 | yes |
| 2 | FAIL dup rows open C1–C8 7→0; 4 open (C1b,C4,C5,C6) | C1b open (debug_banner.py:129 _LANE_LABEL_ROWS + features/banners/turn_record.py:43 _LANE_LABELS); C4 open (decision.py:905 def render_envelope); C5 open (features/detection/attestation.py:500 def emit_envelope); **C6 is NOT open** — tests/delivery/test_m01b15_post_enrich.py:387 test_leverage_canonical pins the 6-tuple + EXPLOIT alias, tests/delivery/test_m104_emit_schema_audit.py:94-97 test_unc_template_fields_are_all_declared loops all 6 uct.FIELDS against ef.declared_labels("uncensored"); both roles pass at head (8 passed, 5.21 s) and both present at e0f9c80. Open = 3 | **no** (C6) |
| 3 | FAIL undeclared top-level knobs 3 remain (B7,B8,B9) | schema.py hits 0 / 0 / 0; plugin.yaml 1 / 1 / 0; reads: pre_render.py:303 pre_render_frame_style, gate/orchestration.py:1601,2096 reask_main, turn_record.py:395 banner_in_body. HOLD rows B7,B8,B9 | yes |
| 4 | FAIL undeclared decision-block keys 25 remain | decision.DEFAULTS 36 keys; gen_config leaf_paths(S) 205; decision.*/decision_head.* leaves 19; DEFAULTS keys with no decision.<k> leaf = 25 (HOLD row B10) | yes |
| 5 | PASS gen_config --check 205 rc=0 + ci.sh:40-41 | `in sync: 205 keys (section 'hermes_router')` rc=0; ci.sh:40 python3 scripts/gen_config.py --check, :41 the step's fail path | yes |
| 6 | PASS docs_drift_check --anchors 27 rc=0 | `OK — 27 anchors resolve (module, line and symbol)` rc=0 | yes |
| 7 | FAIL prod .py 162 vs §E 146 (fold) | `git ls-files '*.py'` excl tests/benchmarks + excl __init__ = 162; features/envelope/registry.py still present (D1 not landed). At f702c81 same filter 158 (excl scripts+tools 136, with __init__ 169); neither 147 nor 146 matches any filter tried | yes (FAIL), count pair unreproducible |
| 8 | PASS structure 140/140, at_target 26/140, r8 25/136 floor 25 | `140 production modules, 140 map rows, 0 deleted, 0 unmapped`; `at_target 26/140 (18.6%)`; `at_target r8 rows 25/136 (18.4%) — floor 25`; OK rc=0 | yes |
| 9 | PASS edges 7 pin 7, 18 ignore entries, 28 ledger rows | 18 passed, output `G4 direct upward edges (ignore entries on the five ladder contracts): 7 — pin 7; ignore entries 18 across 5 contracts; ledger rows 28` | yes as counted (see F2) |
| 10 | FAIL lint-imports rc=1 phantom | head: `No matches for ignored import hermes_router.core.telemetry -> hermes_router.` rc=1, no contract report; f702c81 (fresh worktree /opt/data/tmp/router/m0213/wt_f702c81): identical rc=1 — pre-existing, and the §E baseline cell "8/8 contracts" is false. Defect is 3 layers (F1) | yes (FAIL), attribution incomplete |
| 11 | NOT RUN pytest baseline | baseline_failures.txt:8 = 3113.52 s (51.9 min > 45 min cap); `python3 -c "import openai"` → ModuleNotFoundError in the unit venv; pin counts 256 required + 13 optional (header text says 257 + 2-of-9 — F7) | yes (NOT RUN), label honest |

## Findings

F1 (blocking) — §E row 10 has no valid remediation and no valid owner. .importlinter is unparseable/red for three independent reasons:
  (a) the C5 stale exemption `.importlinter:127-128` (`# edge: C5` / `hermes_router.core.telemetry -> hermes_router`) that the tool matches against no edge;
  (b) 38 comma-terminated entries in the core-purity `forbidden_modules` list (lines 38-75); import-linter 2.15 treats each newline as a module name (reproduced in a minimal ini at /opt/data/tmp/router/m0213/mini: `Module 'pkg.b,' does not exist.` rc=1);
  (c) 8 listed modules that do not exist at head: benchmarks, commands, commands_config, commands_diag, commands_runtime, config_writer, reflex, router_tools (7 live under api/, benchmarks has no __init__.py).
  E1 probe at head (scratch worktree /opt/data/tmp/router/m0213/wt_head, restored): delete (a) only → rc=1 `Module 'hermes_router.decision_midturn,' does not exist.`; (a)+(b) → rc=1 `Module 'hermes_router.commands_runtime' does not exist.`; (a)+(b)+(c) → lint-imports reports 8 contracts: 3 kept, 5 broken, 36 broken pairs (output /opt/data/tmp/router/m0213/refresh_probe.out). Examples: `hermes_router.core.delivery_integrity -> hermes_router.gate.registration (l.292)` (the inline import at core/delivery_integrity.py:292), `hermes_router.core.delivery_decision -> hermes_router.features.detection.denial_class (l.818)`, `hermes_router.features.banners.turn_record -> hermes_router (l.492)`.
  The "owner D1" claim (M1_EXIT §10, M02-11 close item 1) is false in mechanism: D1's only .importlinter edit is the features/lanes enumeration row for registry.py (PHASE2_PLAN:336); the phantom entry is in the core-purity ignore block; the comma and stale-name defects are not in any unit's scope. "One deletion turns it green" is false. Whether the 5 broken contracts are intended-state or further config rot was NOT adjudicated here — that is the repair unit's first question.
F2 — §E row 9's "7 direct upward edges" is an inventory of ignore entries, not a measured edge count: tests/test_m02_10_edge_ledger.py:42 DIRECT_UPWARD_EDGE_PIN = 7 and :197 counts entries parsed from the five ladder contracts' ignore_imports blocks. Because the config cannot parse, no contract has evaluated since before Phase 2; F1's probe is the first evaluation and it reports 36 broken pairs. The PASS label on row 9 is true only for the ledger/inventory it asserts.
F3 — Row 2's C6 claim is false: the C6 pin exists (tests above) and passes at head; the HOLD list's C6 row is stale and should be dropped (dup rows open = 3, not 4). The row 2 FAIL verdict stands on C1b/C4/C5.
F4 — §E's prod .py count pair (147 → 146) is not reproducible by any filter tried at f702c81 (158 excl tests+benchmarks+__init__; 136 also excl scripts+tools; 169 with __init__). Row 7's FAIL stands on the D1 fold being absent; the plan number is wrong.
F5 — carried items with no live owner: tests/baseline_failures.txt:103 (pins test_unresolvable_call_sites_are_pinned; the test now passes at head — 10 passed — so the pin is greenward and would read DRIFT on a full run; owner "M02-07B" is a closed unit); CI image pytest+pyyaml (ci.sh knob-gate step; named in no close); tools/structure_check.py AT_TARGET_FLOOR unpinned (M02-10 review F1; "follow-up candidate", no owner).
F6 — review-trail bookkeeping: M02-10_UNIT.json reviewed_by null and M02-10_ORCH_CLOSE.md "verdict: pending" although M02-11 delivered PASS at 45916c5 (M02-10_REVIEW.md sha 8a09ae64…, M02-11_UNIT verdict PASS reviewed_by reviewer, commit 2c1cda8). M02-12_UNIT reviewed_by null; its close says pending-M02-13 (this gate is its gate; verdict FIX-FIRST). Every M02-00..M02-12 unit json carries a verdict + verdict_sha_of_head.
F7 — tests/baseline_failures.txt header says "259 red = 257 required + 2 optional-of-9"; measured file: 256 required + 13 optional (269 rows). Pre-existing pin-file header drift.

## Carried rows and ownership

| item | owner | status |
|------|-------|--------|
| HOLD 12 live rows: A4, A13, A18, B7, B8, B9, B10, B11, C1b, C4, C5, D1 | M03/M03B (SPLIT §3 "input to M03") | carried |
| C6 | — | already pinned/green (F3); drop from HOLD |
| `.importlinter` repair for §E row 10 (F1) | none — this gate's FIX-FIRST unit (M02-14) | open |
| baseline pin :103 (greenward) | none — M02-07B closed | open |
| CI image pytest+pyyaml | none | open |
| AT_TARGET_FLOOR pin | none | open |

## Nemesis attacks (three POVs; all addressed)

1. HOLD labels hide undone M02 work — walked rows 1-4 and 7 name by name against SPLIT §3 and re-grepped the closed set; every survivor is a HOLD row. Addressed: rows 1,3,4,7 pass as HOLD-carried; row 2 loses C6 (F3).
2. The exit's PASS rows were taken on faith — re-ran all four at 45916c5 (gen_config, anchors, structure, gate tests): all four reproduce. Addressed.
3. "One-deletion fix" and "owner D1" accepted from the close — applied the deletion at head: still rc=1; found comma and stale-name defects; minimal repro; full repair probe gives 5 broken contracts. Addressed: F1.
4. §E baseline column accepted — ran lint-imports at f702c81: rc=1 (falsifies "8/8 at f702c81"); counted prod .py under three filters at f702c81: 147 not reproduced. Addressed: F1/F4.
5. Recipient seat (lane planner / M03 owner): what they act on — which rows may be carried, what blocks close, which unit runs next. The blocking item is a config repair, not new schema work; M03's HOLD list is 12 rows, not 13.

## Drift check

- request-drift: brief said gate the milestone, sample-check rows that decide the verdict, do not re-run the whole measure — done: four PASS rows + FAIL predicates re-run; full pytest not re-run (row 11 stays NOT RUN).
- implementation-drift: measured at 45916c59b209394eb3aa72f76b9727df360b9066, clean worktree; all edits confined to scratch worktrees /opt/data/tmp/router/m0213/{wt_head,wt_f702c81,mini} and restored after each probe.
- verification-drift: every load-bearing claim is E1/E2 with the command's own output; the only E4-turned-E1 were C6 and the §E baseline — both falsified.
