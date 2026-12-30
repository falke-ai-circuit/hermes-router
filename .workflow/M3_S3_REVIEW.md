VERDICT FIX-FIRST /opt/data/tmp/router/M3_S3_REVIEW.md 50cee725742e14fe2cd21f5b5624ca0cb2a35870 8-target 107 passed; decision_lane 613 passed 113 failed / 35 regressed

# M04-02 — Gate S3 (stage S3 complete: M04-01/01A/01B/01C/01D, base 4cb46ac)

```
unit                : M04-02
reviewed_by         : reviewer
verdict             : FIX-FIRST
verdict_sha_of_head : 50cee725742e14fe2cd21f5b5624ca0cb2a35870
base                : 4cb46ac (M03-06 gate commit)
stage commits       : 247a0c3 (M04-01) · 3d06c3b (M04-01A) · b5616c6 (M04-01B) · b1a09c5 (M04-01C) · 50cee72 (M04-01D)
ruling              : /opt/data/tmp/router/M3_S3_L0_RULING.md (M04-01R, OPTION B)
worktree measured   : /opt/data/tmp/router/m04_01/hermes_router @ 50cee72 (clean)
base worktree       : /opt/data/tmp/router/m04_02base/hermes_router @ 4cb46ac
interpreter         : /opt/data/tmp/router/m0210/venv/bin (python, pytest, lint-imports)
evidence logs       : /opt/data/tmp/router/m04_02_dirlane.log (head), m04_02_base.log (base),
                      m04_02_failed.txt (113 head FAILED ids), m04_02_regressed.txt (35 ids)
```

## Verdict table (checklist §4)

| # | item | method | evidence (command output) | PASS/FAIL |
|---|---|---|---|---|
| 1 | lint-imports 9 kept / 0 broken; core-purity 14 ignored, core-no-cli 2; kernel still forbidden | `PYTHONPATH=/opt/data/tmp/router/m04_01 lint-imports` at 50cee72 | `Contracts: 9 kept, 0 broken.` · `core/ must not import other hermes_router modules (L0) KEPT (14 ignored imports)` · `core/ must not import hermes_cli (except the config_access adapter) KEPT (2 ignored imports)` · `.importlinter:87` `hermes_router.kernel` in core-purity `forbidden_modules` (block at :32-195). Base 4cb46ac: 13 / 2. | **PASS** |
| 2 | edge-ledger + parsers green; G4 10/pin 10; ledger C19 + C6 re-point | `pytest tests/test_m02_10_edge_ledger.py tests/config/test_importlinter_parses.py -q` | `11 passed in 24.82s` · `G4 direct upward edges (ignore entries on the five ladder contracts): 10 — pin 10; ignore entries 32 across 6 contracts; ledger rows 35` · `docs/edge-ledger.tsv:45` `C6  hermes_router.kernel.config.access -> hermes_cli  … carry-set` · `:58` `C19  hermes_router.core.config_access -> hermes_router.kernel.config.access  delegating shim (sys.modules alias); retires when the last core importer leaves core (rows 76/77/87/90/92)  —  coder (M04-01R option B)  temp-shim` | **PASS** |
| 3 | runtime identity; shim <= 8 lines | `python -c "from hermes_router.core import config_access as ca; from hermes_router.kernel.config import access as ka; …"` | `identity True hermes_router.kernel.config.access hermes_router.kernel.config.access` · `router_section dict` · `wc -l core/config_access.py` → `6` | **PASS** |
| 4 | structure-map rows 79/52/45 shim annotations + KEEP rows; structure_check OK; at_target >= 56/171 | `python tools/structure_check.py`; grep structure-map | `structure_check: 168 production modules, 171 map rows, 3 deleted, 0 unmapped` · `at_target 56/171 (32.7%)` · `at_target r8 rows 43/156 (27.6%) — floor 25` · `structure_check: OK` · `:45 instinct_frame.py DELETE (root re-export shim; body is kernel/contracts/instinct_frame.py)` · `:52 persona_card.py …` · `:79 core/config_access.py DELETE (root re-export shim; body is kernel/config/access.py)` · KEEP rows `:185 kernel/config/access.py`, `:186 kernel/contracts/persona_card.py`, `:187 kernel/contracts/instinct_frame.py` | **PASS** |
| 5a | 8 M03 target files 107 passed | pytest 8 targets at 50cee72 | `107 passed in 162.16s` | **PASS** |
| 5b | test_r73_p2_card.py + test_r73_p2_envelope.py 8 passed | pytest pair at 50cee72 | `8 passed in 33.31s` | **PASS** |
| 5c | test_d1_impulse_lane.py at 50cee72 (M04-01C self-contradiction) | pytest file at 50cee72 | `22 passed in 94.40s` — the artefact line "Re-run at head: 22 passed" is TRUE at 50cee72; the "Steps still open: red at head" line (`M3_S3C.md:95-98`) is stale (superseded by the re-run recorded at `M3_S3C.md:86`) | **PASS** |
| 5d | full `tests/decision_lane` dir at 50cee72 | `pytest tests/decision_lane -q` at 50cee72; then the 113 failed ids re-run at base 4cb46ac | head: `113 failed, 613 passed, 1 xfailed, 1 warning, 2 errors in 2107.17s` (log `m04_02_dirlane.log`, 113 FAILED lines + 2 ERROR). base on the same 113 ids: `78 failed, 35 passed … in 858.92s` (log `m04_02_base.log`). **35 tests pass at base 4cb46ac and fail at 50cee72** (`m04_02_regressed.txt`). | **FAIL** |
| 6 | rows 79/45/52 landed; 76-94 minus 79 deferred recorded; C19 retirement trigger named | `M3_S3D.md:94-96`; `.importlinter:190-194` | `C19 retirement trigger recorded: when the last of rows 76/77/87/90/92 leaves core, delete the C19 ignore line and the C19 ledger row…` · `rows 76-94 (minus 79) remain deferred to the core -> kernel units; no further contract edit is needed for them` · `.importlinter` comment `Retires when the last core importer leaves core (rows 76/77/87/90/92) — dead ignore = loud exit 1.` | **PASS** |
| 7 | no behaviour edit beyond moves / import spelling / shims | diff 4cb46ac..50cee72 + AST/def comparison | 15 pure moves byte-exact modulo imports (0 deleted lines): config_access→kernel/config/access (1014 L), persona_card (1191 L), instinct_frame (235 L), unc_template, unc_tools, method_card, post_enrich, refusal_doctrine, reask→carry (1087 L …). reflex_lane→lane: 44 defs, 0 changed bodies; decision_extract→extract: 19 defs, 0 changed. pre_render→{knobs,lane,prompt,render,accept}: 59 defs, 0 unexplained (all edits are `_m_knobs.` alias prefixes). decision→{lane,quality,store,extract,shim}: 147 defs, 2 explained (`_cfg` collision rename, `_ledger_connect` `decision_miner.plugin_db_path()` → kernel-local `_plugin_db_path()`). | **PASS** |
| 8 | no illegal NEW upward edge | `.importlinter` diff 4cb46ac..50cee72; lint counts | diff = +C19 edge + C6 re-point only; `core-purity` 13→14 ignored, `core-no-cli` 2→2; other contracts unchanged (gate 6, passes 1, core 3, features/lanes 6 at both). | **PASS** |

## Failing check 5d — detail (blocking)

**What is wrong.** `decision.py` root shim (introduced by M04-01C b1a09c5, still present at 50cee72) has
`_ShimModule.__setattr__` at `decision.py:36`:

```python
if name.startswith("_") and name not in _ALIASES:
    self.__dict__[name] = value
    return
```

Any private name other than `_cfg` is stored on the shim instead of delegated to the owner module, while
the folded code reads its own module-global (`lanes.decision.lane._db_path`, `kernel.state.decision_store.
_ledger_connect`, `lane._invoke`, `lane._http_post_json`, …). Tests that `monkeypatch.setattr(decision,
"<private>", …)` therefore patch the shim and the implementation never sees the patch. Probed live at
50cee72:

```
before  d._db_path is lane._db_path: True
after   setattr(d, "_db_path", sentinel):  d._db_path is lane._db_path: False | lane is sentinel: False | shim dict has _db_path: True
lane.build_frame(...) with d._db_path patched -> dict (real precedents; test expects {})
lane.build_frame(...) with lane._db_path patched directly -> {}
```

**Where.** `decision.py:36` (`_ShimModule.__setattr__`). The shadow copy also survives `__delattr__`
(:47-55 walks owner dicts only and never clears the shim `__dict__` entry), so `monkeypatch` teardown leaves
the shim serving the shadow value. Introduced `b1a09c5` (M04-01C), present at head `50cee72`.

**Blast radius (35 tests, 13 files; ids in `/opt/data/tmp/router/m04_02_regressed.txt`):**

| file | regressed |
|---|---:|
| test_r19_decision_lane.py | 10 |
| test_r19_decision_lane_v3.py | 8 |
| test_r59k_single_seam.py | 2 |
| test_r59k_mindset_habitual_baseline.py | 2 |
| test_r35_outcome_capture.py | 2 |
| test_option_board_persistence.py | 2 |
| test_m42_06_option_frame.py | 2 |
| test_m42_05_anti_cosplay.py | 2 |
| test_r37_3_branch_collapse.py | 1 |
| test_r19_midturn_hook.py | 1 |
| test_m59_decision_arm.py | 1 |
| test_m42_03_ledger_cap_boundary.py | 1 |
| test_decision1_context_envelope.py | 1 |

Patch sites observed: `_db_path` (×7), `_ledger_connect`, `_http_post_json`, `_invoke`, `_transcript_rows`,
`_session_trace_rows`, `_note_unreadable`, `_goal_write`. Also 2 teardown ERRORs at head
(`test_backend_jev_pipeline`, `test_call_backend_legacy_key_env_contract_unchanged`), 0 at base.

Not regressed (fail at both base and head, pre-existing): 13 × `test_post_fallback.py` and the other 65
of the 78 base-failing ids — unchanged by S3.

## Fix list (numbered)

1. `decision.py:36` — in `_ShimModule.__setattr__`, delegate any name that exists in an owner module's
   `__dict__` to that owner (drop the `startswith("_")` early return for owner-defined names); keep
   shim-internal bookkeeping (`_MODNAMES`, `_ALIASES`, `_ORIG`, dunders) local. Mirror in `__delattr__`
   so teardown restores the import-time value.
2. Keep `_cfg` → `lane._decision_cfg` alias behaviour unchanged.
3. Re-run `tests/decision_lane` at the fix commit and show the 35 ids in `m04_02_regressed.txt` pass
   (0 new teardown errors); re-run the 8 M03 targets + r73 pair + lint-imports.

## Non-blocking findings

- `instinct_frame.py` shim docstring says `implementation moved to kernel/contracts/kernel/contracts/
  instinct_frame.py` (path duplicated) — cosmetic; `lane`/`persona_card` shims correct.
- `persona_card.py` / `instinct_frame.py` root shims are delegating (`_ShimModule` with `__getattr__`/
  `__setattr__`/`__delattr__`); they forward all names (no private-name early return) — verified read and
  write delegation; only `decision.py` has the underscore-name defect.
- `M03-19_UNIT.json` style record drift not in scope here; `M3_S3C.md` still carries the stale "Steps still
  open: red at head" line for d1 (measured 22 passed at 50cee72) — close text fix only.

## Ruling

**FIX-FIRST** — stage S3 is structurally correct (lint contracts, identity, structure rows, ledger, no logic
edits, no new upward edge) but the cumulative stage is not behaviour-equal: the `decision.py` shim breaks
private-name monkeypatch delegation, causing 35 tests that pass at base 4cb46ac to fail at 50cee72
(`tests/decision_lane`: 113 failed / 613 passed / 1 xfailed / 2 errors vs base 78 failed / 35 passed on the
same 113 ids). Fix list above; re-gate after the shim repair.
