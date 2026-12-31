VERDICT PASS /opt/data/tmp/router/M3_S3_REVIEW3.md 812df0b245a18f8c7cb9828418b906d229b5af96 decision_lane 650 passed 76 failed / 8-target 107 passed / r73-p2 8 passed

# M04-02I — RE-GATE stage S3 after the M04-02H shim repair (head 812df0b, base 7e4305a / gate 0faa0a6)

```
unit                : M04-02I
reviewed_by         : reviewer
verdict             : PASS
verdict_sha_of_head : 812df0b245a18f8c7cb9828418b906d229b5af96
fix commit          : 812df0b (M04-02H, coder; pushed origin/remove-swap)
gate record         : 0faa0a6 (M04-02G FIX-FIRST at 7e4305a)
worktree measured   : /opt/data/tmp/router/m04_01/hermes_router @ 812df0b (clean)
compare worktrees   : m04_02i_7e/hermes_router @ 7e4305a · m04_02g_base/hermes_router @ 4cb46ac
interpreter         : /opt/data/tmp/router/m0210/venv/bin (pytest 9.2.0, lint-imports)
evidence logs       : m04_02i_dirlane.log (full dir, head) · m04_02i_r35.log (35-id, head)
                      m04_02g_dirlane.log (full dir at 7e4305a) · M3_S3H_dirlane.log (coder's full dir)
```

## Checklist at 812df0b (re-run, quoted)

| # | item | method | evidence (command output) | PASS/FAIL |
|---|---|---|---|---|
| 1 | lane-first repro r35 | `python -c "import hermes_router.lanes.decision.lane; pytest.main(['tests/decision_lane/test_r35_outcome_capture.py','-q','-p','no:cacheprovider'])"` | `26 passed in 42.50s` (was `1 failed, 25 passed in 61.84s` at 7e4305a) | **PASS** |
| 2 | lane-first repro r59k | same, `test_r59k_single_seam.py` | `5 passed in 9.55s` (was `1 failed, 4 passed in 6.66s` at 7e4305a) | **PASS** |
| 3 | 35-id list `m04_02_regressed.txt` | `pytest $(cat m04_02_regressed.txt) -q -p no:cacheprovider` | `1 failed, 34 passed in 162.09s (0:02:42)` — only `test_r19_midturn_hook.py::test_turn_boundary_sweep_detects_execute_code_result` (a, base-failing) | **PASS** |
| 4 | 8 M03 targets | `pytest tests/emit_schema tests/kernel/test_m03_02_emit_schema_foundation.py tests/test_m03_12_frozen_ast_gate.py tests/delivery/test_m03_12_b8_reask_pin.py tests/decision_lane/test_m03_04_decision_limits.py tests/decision_lane/test_m03_04h_limits_producer.py tests/decision_lane/test_m03_09_goal_task.py tests/delivery/test_m03_04_render_take.py -q` | `107 passed in 189.80s (0:03:09)` | **PASS** |
| 5 | r73 p2 pair | `pytest tests/decision_lane/test_r73_p2_card.py tests/decision_lane/test_r73_p2_envelope.py -q` | `8 passed in 36.50s` | **PASS** |
| 6 | lint-imports | `PYTHONPATH=... lint-imports` at 812df0b | `Contracts: 9 kept, 0 broken.` · `core/ must not import other hermes_router modules (L0) KEPT (14 ignored imports)` · `core/ must not import hermes_cli (except the config_access adapter) KEPT (2 ignored imports)` | **PASS** |
| 7 | structure_check OK, at_target >= 56/171 | `python tools/structure_check.py` | `168 production modules, 171 map rows, 3 deleted, 0 unmapped` · `at_target 56/171 (32.7%)` · `at_target r8 rows 43/156 (27.6%) — floor 25` · `structure_check: OK — every production module is mapped and on its declared path` | **PASS** |
| 8 | full `tests/decision_lane` at 812df0b | `pytest tests/decision_lane/ -q -p no:cacheprovider` | `76 failed, 650 passed, 1 xfailed, 1 warning in 2087.53s (0:34:47)` · `grep -c '^FAILED'` = 76 · `grep -c '^ERROR'` = 0 · b and c both green | **PASS** |
| 9 | no NEW failures vs 7e4305a list | set diff of `^FAILED` ids, 7e4305a (77) vs 812df0b (76) | fixed: b, c. new: `test_m106_addendum_envelope_options.py::test_delta_wins_when_both_present` — adjudicated base-failing in isolation (§ below) | **PASS** |
| 10 | shim read vs M04-01D ruling class | `git diff 7e4305a..812df0b -- decision.py` | delegation + `_ALIASES` unchanged; `_PATCHED` stack added; `_ORIG` computed at :144-148 but not consulted by `__delattr__` | **PASS** |

Diff surface `7e4305a..812df0b`: 5 files (+234/-16) — `decision.py`, `.workflow/M04-02G.md`,
`.workflow/M3_S3_REVIEW2.md` + `.sha256`, `.workflow/coder/M04-02F.md`. No test edited.

## Fix (M04-02H) — read against the ruling

`decision.py` `_ShimModule`:

- `_PATCHED[(modname, attr)] -> stack`, `_push()` called in `__setattr__` before every delegated write
  (owner lookup AND the `_cfg -> lane._decision_cfg` alias), recording the owner's own value or `_MISSING`.
- `__delattr__` → `_pop_restore()`: pops one frame, restores the recorded value, deletes the owner attribute
  only when that write CREATED it; no `delattr` for a name the shim never shadowed; `_pop_restore_anywhere()`
  covers a name that vanished from the owner dict between patch and teardown.
- `_LOCAL` extended with `_PATCHED`; delegation rule (any owner-defined name, private included → owner;
  unknown → `self.__dict__`) and `_ALIASES` behaviour are byte-for-byte the M04-02F behaviour.
- The partial `_ORIG` snapshot (301/321 when `decision` is built inside the
  `lane -> render_payload:607 -> decision` cycle) is no longer a restore source — the root cause of (b)/(c).

## Adjudication of the one new id vs my 7e4305a run

`test_m106_addendum_envelope_options.py::test_delta_wins_when_both_present` (`assert len(hits) == 1`, got `[]`):

```
812df0b  pytest tests/decision_lane/test_m106_addendum_envelope_options.py -q   -> 2 failed, 2 passed in  9.55s  (x3 runs identical)
7e4305a  same file, m04_02i_7e worktree                                        -> 2 failed, 2 passed in  9.34s
7e4305a  single id                                                             -> 1 failed  (assert 0 == 1, [] == hits)
4cb46ac  same file, m04_02g_base worktree                                      -> 2 failed, 2 passed in 17.63s
```

Base-failing and order-dependent at every sha measured; its full-dir pass at 7e4305a was leaked module
state, not a property of the fix. Out of scope by the same rule as (a) and (d).

Coder's full-dir list (`74 failed, 652 passed`) vs mine (`76 failed, 650 passed`): the two extra ids are
this one and `test_m42_02_probability_provenance.py::test_mechanical_default_is_tagged_mechanical`
(gate prior §(d): base-failing state artefact). No id in my list is absent from the 4cb46ac baseline class.

## Non-blocking

- `_ORIG` is now dead state in `decision.py` (:144-148) — retained, harmless; remove in a later cleanup.
- `instinct_frame.py` duplicated-path docstring cosmetic (from M04-01D): unchanged.
- C19 retirement trigger (M04-01D) still stands, untouched by this leg.

## Ruling

**PASS.** The M04-02H repair fixes the defect booked at M04-02G: with the lane-first import that made the
failure deterministic, r35 → 26 passed and r59k → 5 passed; both ids are green in the full dir at 812df0b;
teardown errors 0; 76 vs 77 failed overall with the one new id proved base-failing standalone at 4cb46ac and
7e4305a. Lint 9/0, structure_check OK at 56/171, 8 M03 targets 107 passed, r73 p2 8 passed, shim delegation
and alias behaviour unchanged. Open items are the base-failing/order-dependent ids (a), (d), and the m106
delta pair — none introduced by this leg.
