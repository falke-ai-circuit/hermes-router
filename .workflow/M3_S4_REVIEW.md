VERDICT PASS /opt/data/tmp/router/M3_S4_REVIEW.md 53b8ae73eaea571b6a50e11bf815a93c405afa2c decision_lane 649 passed 77 failed / delivery 846 passed 9 failed (9/9 at base) / echo 54 passed 2 failed (2/2 at base) / 8-target 107 passed / r73-p2 8 passed

# M04-04 — GATE stage S4 (head 53b8ae7 = f26ce7e + 53b8ae7 on gate b52b4a1)

```
unit                : M04-04
reviewed_by         : reviewer
verdict             : PASS
verdict_sha_of_head : 53b8ae73eaea571b6a50e11bf815a93c405afa2c
worktree measured   : /opt/data/tmp/router/m04_01/hermes_router @ 53b8ae7 (clean)
compare worktrees   : m04_04_base/hermes_router @ b52b4a1 · m04_02g_base/hermes_router @ 4cb46ac
interpreter         : /opt/data/tmp/router/m0210/venv/bin (pytest 9.2.0, lint-imports)
evidence logs       : m04_04_dirlane.log (full decision_lane, head) · m04_04_delivery.log (tests/delivery, head)
                      m04_04_base_r19file.log (base 4cb46ac file) · m04_04_b52_r19file.log (base b52b4a1 file)
                      m04_04_head_r19file.log (head file) · m04_02i_dirlane.log (prior gate list)
```

## Gate re-run at 53b8ae7 (all commands re-run by me, quoted)

| # | item | evidence (observed output) | PASS/FAIL |
|---|---|---|---|
| 1 | lint-imports | `Contracts: 9 kept, 0 broken.` | PASS |
| 2 | structure_check | `170 production modules, 174 map rows, 4 deleted, 0 unmapped` · `at_target 59/174 (33.9%)` · `at_target r8 rows 45/158 (28.5%) — floor 25` · `OK — every production module is mapped and on its declared path` | PASS |
| 3 | edge-ledger G4 | `tests/test_m02_10_edge_ledger.py` → `8 passed in 9.45s` | PASS |
| 4 | 8 M03 targets | `107 passed in 129.50s` | PASS |
| 5 | r73 p2 pair | `8 passed in 36.20s` | PASS |
| 6 | 35-id list `m04_02_regressed.txt` | `1 failed, 34 passed in 140.29s` — the one failure is `test_r19_midturn_hook.py::test_turn_boundary_sweep_detects_execute_code_result` (base-failing, out of scope) | PASS |
| 7 | echo set (`tests/lanes/test_echo_reprompt_once.py`, `test_r34_14_ordering_and_execution_echo.py`, `test_r34_item12_echo_families.py`, `tests/routing/test_r34_19f_no_advisory_leak.py`, `tests/routing/test_r62_pov_projection_echo.py`, `tests/decision_lane/test_r37_3_branch_collapse.py`) | `2 failed, 54 passed in 80.17s`; both failures in `test_echo_reprompt_once.py`; same file at base b52b4a1: `2 failed, 3 passed in 14.97s` (same two ids) | PASS |
| 8 | full `tests/delivery` at head | `9 failed, 846 passed, 1 skipped in 1882.86s` — the same 9 ids re-run at base b52b4a1: `9 failed in 26.22s` (all 9 fail at base) | PASS |
| 9 | full `tests/decision_lane` at head | `77 failed, 649 passed, 1 xfailed, 1 warning in 2037.36s`; the log carries two summary lines (1559: `76 failed, 650 passed … 2021.13s`; 1572: `77 failed, 649 passed … 2037.36s`) and 87 `^FAILED` lines → 76 unique ids; unique-id set = the M04-02I gate list (76 ids) — `new vs M04-02I gate: none`, `gone: none` (coder's 75 failed / 651 passed differs only by the two known order-flakes, see §3) | PASS |

## Judgement 1 — move table vs board row

- `git ls-tree -r b52b4a1`: `core/delivery_decision.py`, `echo_guard.py`, `echo_reprompt.py` present; **no** `emit_fields.py` / `emit_envelope.py` / `unified_inject.py` source file at base (only `tests/.../test_v6344_emit_fields2.py`, `test_m99_emit_fields.py`, `test_v700_unified_inject.py`). Claim accepted: already consolidated by M03-02.
- head tree: `pipeline/echo.py` (980 L) + `pipeline/deliver.py` (1204 L); `core/delivery_decision.py` gone; `echo_guard.py` 56 L and `echo_reprompt.py` 56 L remain as delegating shims — all 34 owner public names resolve identically through both shims (`shim resolves all: True | er: True`).
- `delivery_decision` grep at head: only comments/strings in `pipeline/deliver.py`, `benchmarks/battery_predicates.py:27`, `gate/registration.py:234`, and 4 test files (comments only). No import path left on the old module.
- `REASON_MAIN_COMPLIED` → `kernel/contracts/decision.py`: `kd.REASON_MAIN_COMPLIED = main_complied`; `pipeline/deliver.py` re-exports it (`True`); reader `core/turn_provenance.py:74` now imports `..kernel.contracts.decision`.

## Judgement 2 — .importlinter edits: legitimate retirement, not weakening

`git diff b52b4a1..53b8ae7 -- .importlinter`:
- removed from `core-purity.ignored_imports`: E1, E2 (`core.delivery_decision -> features.detection.attestation/denial_class`), C13 (`core.delivery_decision -> post_guards`);
- removed from `core-no-layers.ignored_imports`: E1, E2;
- added to `core-purity.ignored_imports`: C20 `core.turn_provenance -> kernel.contracts.decision` (edge at `core/turn_provenance.py:74` verified present);
- added `ignored_imports` to the pipeline-no-upward contract: E1, E2 `pipeline.deliver -> features.detection.attestation/denial_class`;
- `tests/test_m02_10_edge_ledger.py` `DIRECT_UPWARD_EDGE_PIN` 10 → 8.

Ruling: every removed entry targeted a module that no longer lives in core; `lint-imports` exits 0 with `9 kept, 0 broken` (a dead ignore is a loud exit 1), so no ignore was dropped while its edge still existed. The E1/E2 edges are carried, not erased: same ids, now on the pipeline contract (pipeline must not reach features detection) — the ladder-counted pin falls 10 → 8 because core-no-layers no longer counts them, and the measured count is 8 (`G4 … 8 — pin 8`, 8 passed). C20 is the L0-allowed kernel-contract read and is the only new ignore. Legitimate retirement.

## Judgement 3 — new id `test_r19_midturn_hook.py::test_no_options_suppressed`

| context | result |
|---|---|
| standalone at head 53b8ae7 | `1 passed in 8.04s` |
| standalone at base 4cb46ac | `1 passed in 8.08s` |
| whole file at base 4cb46ac | `14 failed, 8 passed in 394.93s` — id NOT in the failing set |
| whole file at base b52b4a1 | `14 failed, 8 passed in 281.76s` — id NOT in the failing set |
| whole file at head 53b8ae7 | `14 failed, 8 passed in 406.44s` — id NOT in the failing set |
| full dir at head (my run) | 77 failed / 649 passed — failure set = the M04-02I gate list, id passes |
| coder's full dir | 75 failed / 651 passed — id in moving set |

Ruling: state/ordering-dependent flake, not an S4 defect. It passes in every isolated and file-order context I ran at both bases and at head, passes standalone, and appears only inside a full-directory run; my own full-directory run at head does not reproduce it and produces zero new ids vs the M04-02I gate set. Not attributable to f26ce7e/53b8ae7. Open item recorded for the coder's flake ledger: `test_no_options_suppressed` (full-dir only, varies run to run) — same class as `test_m106_addendum_envelope_options::test_delta_wins_when_both_present` and `test_m42_02_probability_provenance::test_mechanical_default_is_tagged_mechanical` (out of scope, base-failing).

## Hostile checks

- `tests/delivery` failures are not silently inherited: I re-ran the exact 9 failing ids at base b52b4a1 → `9 failed` (same 9). No carry-over masked.
- Root shims are not no-ops: attribute identity through both shims is True for all 34 owner public names; both shims use the `_PATCHED` per-name stack (M04-02H ruling preserved).
- No leftover import of `core.delivery_decision` in source or tests (comments only).
- Echo set: 54 passed / 2 failed, both failing at base with the same ids → no echo regression from the fold.

## Verdict

PASS. S4 moves complete and behaviour-neutral at the measured surface: lint 9/0, structure_check OK 59/174 (was 56/171), G4 8 passed pin 8, 8 M03 targets 107 passed, r73 p2 8 passed, 35-id 34 passed (1 base-failing), delivery 846 passed / 9 failed all reproduced at base, echo set 2 failed both at base, full decision_lane same 76-id set as the prior gate.

Open items (non-blocking): (a) `test_no_options_suppressed` full-dir ordering flake — coder flake ledger; (b) `DIRECT_UPWARD_EDGE_PIN` is now 8 and tracks the core ladder only, the E1/E2 edges live on the pipeline-no-upward contract and retire when `features/detection -> pipeline/detect` lands.
