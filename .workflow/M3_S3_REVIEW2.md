VERDICT FIX-FIRST /opt/data/tmp/router/M3_S3_REVIEW2.md 7e4305a4c06dd53790dbe36b9089bab1b679db78 decision_lane 649 passed 77 failed / 8-target 107 passed

# M04-02G — RE-GATE stage S3 after the M04-02F fix (head 7e4305a, base 50cee72 / gate e02d59d)

```
unit                : M04-02G
reviewed_by         : reviewer
verdict             : FIX-FIRST
verdict_sha_of_head : 7e4305a4c06dd53790dbe36b9089bab1b679db78
fix commit          : 7e4305a (M04-02F, coder; pushed origin/remove-swap)
gate record         : e02d59d (M04-02 FIX-FIRST at 50cee72, base 4cb46ac)
worktree measured   : /opt/data/tmp/router/m04_01/hermes_router @ 7e4305a (clean)
base worktree       : /opt/data/tmp/router/m04_02g_base/hermes_router @ 4cb46ac
interpreter         : /opt/data/tmp/router/m0210/venv/bin (pytest 9.2.0, lint-imports)
evidence logs       : m04_02g_dirlane.log (full dir, head) · m04_02g_r35.log (35-id run, head)
                      M3_S3F_dirlane.log (coder's full dir) · m04_02_base.log (base, 35-id)
```

## Checklist at 7e4305a (re-run, quoted)

| # | item | method | evidence (command output) | PASS/FAIL |
|---|---|---|---|---|
| 1 | lint-imports 9 kept / 0 broken; core-purity 14 ignored; core-no-cli 2 | `PYTHONPATH=... lint-imports` at 7e4305a | `Contracts: 9 kept, 0 broken.` · `core/ must not import other hermes_router modules (L0) KEPT (14 ignored imports)` · `core/ must not import hermes_cli (except the config_access adapter) KEPT (2 ignored imports)` · `Analyzed 222 files, 1277 dependencies.` | **PASS** |
| 2 | structure_check OK, at_target >= 56/171 | `python tools/structure_check.py` | `structure_check: 168 production modules, 171 map rows, 3 deleted, 0 unmapped` · `at_target 56/171 (32.7%)` · `at_target r8 rows 43/156 (27.6%) — floor 25` · `structure_check: OK` | **PASS** |
| 3 | 8 M03 targets 107 passed | `pytest tests/emit_schema tests/kernel/test_m03_02_emit_schema_foundation.py tests/test_m03_12_frozen_ast_gate.py tests/delivery/test_m03_12_b8_reask_pin.py tests/decision_lane/test_m03_04_decision_limits.py tests/decision_lane/test_m03_04h_limits_producer.py tests/decision_lane/test_m03_09_goal_task.py tests/delivery/test_m03_04_render_take.py -q` | `107 passed in 224.73s (0:03:44)` | **PASS** |
| 4 | r73 p2 pair 8 passed | `pytest tests/decision_lane/test_r73_p2_card.py tests/decision_lane/test_r73_p2_envelope.py -q` | `8 passed in 47.33s` | **PASS** |
| 5 | alias identity / shim body vs M04-01D ruling | `python -c "from hermes_router.core import config_access as ca; from hermes_router.kernel.config import access as ka"` | `identity True hermes_router.kernel.config.access` · `wc -l core/config_access.py` → `6` · `decision.py` = 107-line `_ShimModule` delegating shim (M04-01C split: 4 owners) — matches the M04-01D ruling's delegating-shim class | **PASS** |
| 6 | the 35 ids of `m04_02_regressed.txt` at 7e4305a | `pytest $(m04_02_regressed.txt) -q` | `1 failed, 34 passed in 240.59s (0:04:00)` — only id (a); ids (b)/(c) pass in this subset (ordering-dependent) | **PASS** |
| 7 | full `tests/decision_lane` dir at 7e4305a, 0 new teardown errors | `pytest tests/decision_lane/ -q -p no:cacheprovider` | `77 failed, 649 passed, 1 xfailed, 1 warning in 2660.81s (0:44:20)` · `grep -c '^FAILED'` = 77 · `grep -c '^ERROR'` = 0 (was 2 at 50cee72) | **FAIL** |
| 8 | three red ids adjudicated | base 4cb46ac run + lane-first repro + pytest source | see below | **FAIL** |

Suite delta vs the coder's number: coder `76 failed, 650 passed` (M3_S3F_dirlane.log) vs mine
`77 failed, 649 passed` — the single differing id is
`test_m42_02_probability_provenance.py::test_mechanical_default_is_tagged_mechanical` (see §(d)).

## The three red ids — adjudicated

### (a) `test_r19_midturn_hook.py::test_turn_boundary_sweep_detects_execute_code_result` — base-failing, NOT a regression

Run at base 4cb46ac (`pytest <id> -q` in `/opt/data/tmp/router/m04_02g_base/hermes_router`):
`1 failed in 13.23s` (assertion at `test_r19_midturn_hook.py:242`). Coder's claim stands. Out of scope.

### (b) `test_r35_outcome_capture.py::test_capture_outcome_is_idempotent` and (c) `test_r59k_single_seam.py::test_heuristic_hit_through_a_request_is_not_a_pre_fire` — REAL DEFECT

Neither is base-failing (both pass at 4cb46ac: `m04_02_base.log` 35-id run = 35 passed) and neither is
test-suite state. Deterministic reproduction — import `hermes_router.lanes.decision.lane` first, then run
the file:

```
python -c "import hermes_router.lanes.decision.lane; pytest.main(['tests/decision_lane/test_r35_outcome_capture.py','-q'])"
  1 failed, 25 passed in 61.84s   -> tests/decision_lane/test_r35_outcome_capture.py:209
     AttributeError: <module 'hermes_router.decision' …> has no attribute '_transcript_rows'
python -c "import hermes_router.lanes.decision.lane; pytest.main(['tests/decision_lane/test_r59k_single_seam.py','-q'])"
  1 failed, 4 passed in 6.66s     -> tests/decision_lane/test_r59k_single_seam.py:94
     AttributeError: <module 'hermes_router.decision' …> has no attribute '_invoke'
```

Both files pass alone without the lane-first import. Root cause (proved in-process):

1. Import cycle: `lanes/decision/lane.py:5850` imports `hermes_router.render_payload` at module level;
   `render_payload.py:607` imports `.decision`; `decision.py:100` imports `lanes.decision.lane` (still
   initialising — 301 names present). `decision.py:103-107` therefore snapshots a PARTIAL owner dict:
   `_ORIG['hermes_router.lanes.decision.lane']` lacks 20 names, incl. `_invoke`, `_transcript_rows`,
   and public names `capture_outcome`, `handle_decision_v3`, `choice_label`, `choice_label_with_source`,
   `extract_actual_choice`, `render_advisory`, `render_decision_banner`, `render_impulse_frame`,
   `render_verdict_record`, `_v3_worker`, `_park_suppressed_banner`, `_post_nondecision_frame`, …
   (lane `__dict__` 321 names vs `_ORIG` 301; decision-first import gives 321/321, lane-first gives 301/321).
2. pytest 9.2.0 `MonkeyPatch.setattr` takes the restore value from the target's OWN `__dict__`
   (`_pytest/monkeypatch.py`: `target_dict = getattr(target, "__dict__", None); oldval = target_dict.get(name, NOTSET)`).
   The shim's own dict has no such name → `oldval = NOTSET` → teardown calls `delattr(decision, name)`.
3. `decision.py:78-85` `__delattr__`: `name in m.__dict__` and `name not in _ORIG[lane]` → `delattr(m, name)`
   → the real function is DELETED from the owner module for the rest of the process.

Probe (same import order):

```
at start: in lane True | ORIG has it False
after patch: lane value is fake: True | in shim dict: False
after undo: in lane False | shim dict has it: False
```

In the dir-wide run the precondition is always present: `test_m42_05_anti_cosplay.py:26` and
`test_r36j_record_side.py:4` import `render_payload` at collection (`from hermes_router import render_payload as rp`),
so `decision` is built during lane's import. First test in a file that monkeypatches a missing-from-`_ORIG`
name (`:186` `_transcript_rows`) succeeds and its teardown deletes the name; the next test that patches the same
name (`:209`) dies on `AttributeError`. Same for `_invoke` in `test_r59k_single_seam.py:80 → :94`.

**(b)/(c) is the verdict-killing finding: FIX-FIRST, next leg = shim repair.** A test edit is not a fix.

### (d) `test_m42_02_probability_provenance.py::test_mechanical_default_is_tagged_mechanical` — base-failing state artefact

Fails in my full-dir run (`assert [0.6667, 0.3333] == [0.5, 0.5]`, `test_...py:60`) and alone
(`1 failed, 16 passed in 38.52s`), and identically at base 4cb46ac (`1 failed, 16 passed in 39.18s`).
`_board("m42-02-f2-fresh")` reads the shared ledger DB, which already carries rows for that fork class.
Not caused by S3/M04-02F; the coder's 76-vs-my-77 delta is exactly this id.

## Fix list (numbered)

1. `decision.py:103-107` / `:78-85` — make `__delattr__` restore only what a patch actually changed: capture
   the owner's value at `__setattr__` time (per name, per owner), never `delattr(owner, name)` for a name the
   shim did not shadow; the import-time `_ORIG` snapshot must not be the sole source of truth (it is partial
   whenever `decision` is built from inside the `lane → render_payload → decision → lane` cycle).
2. Acceptance for the re-gate: with `import hermes_router.lanes.decision.lane` first,
   `test_r35_outcome_capture.py` → 26 passed, `test_r59k_single_seam.py` → 5 passed; full
   `tests/decision_lane` at the fix commit with (b)/(c) green and 0 teardown errors, plus the 35-id list,
   8 M03 targets, r73 p2 pair, lint-imports, structure_check.
3. (a) and (d) stay out of scope (base-failing at 4cb46ac).

## Non-blocking

- Coder's close artefact reports `76 failed, 650 passed`; measured here `77 failed, 649 passed` — delta is (d),
  a state-dependent test, not a code change.
- `instinct_frame.py` docstring duplicated-path cosmetic from the prior gate: unchanged (cosmetic).

## Ruling

**FIX-FIRST.** The M04-02F correction is real (35-id run 34 passed / 1 base-failing; 37 fewer reds in the
full dir; 0 teardown errors; lint/structure/targets/r73 all green) but the shim still deletes owner-module
attributes on monkeypatch teardown when `_ORIG` was snapshotted across the `lane → render_payload → decision`
cycle — 2 tests red at 7e4305a that pass at base 4cb46ac, reproducible deterministically (lane-first import),
root cause proved to the line. Next leg: fix `_ShimModule.__delattr__` (fix 1), re-gate with fix 2.
