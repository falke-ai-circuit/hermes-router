# M03-03G — re-gate the phase-3 build after M03-03F (rows M03-03 failed)

```
unit            : M03-03G — re-gate after M03-03F
reviewed_by     : reviewer
verdict         : PASS
verdict_sha_of_head: 9ee331d211159001ff36c95f4caf63e664fd1c03
spec sha256     : 8781b0b1f56be73f22a84e1c4f65095afafb481970cddd3bbb1ad6ca677055f7 (unchanged)
worktree        : /opt/data/tmp/router/m03_03g/hermes_router (detached 9ee331d2, clean)
prior verdict   : M03-03 FIX-FIRST at 3a60ee45 (F1 declared_labels compose; F2 four unpinned reds)
fix commit      : 9ee331d2 M03-03F (4 files +24/-8; pushed origin/remove-swap)
```

Diff `3a60ee45..9ee331d2`: `kernel/schema/fields.py` 1 line; `tests/delivery/test_v63414_m01b25_pre_render_labels.py`; `tests/delivery/test_m01b15_post_enrich.py`; `tests/decision_lane/test_v6345_frontier_schema.py` (+ the prior M03-03 review artefact). No production code outside `fields.py`.

## 1. F1 re-run — PASS

`kernel/schema/fields.py:137` now `ln = compose_lane(str(lane or "").strip().lower())` (was `ln = str(lane or "").strip().lower()`).

Probe (`probe_fail_g.py`, same script as the M03-03 gate, PYTHONPATH=/opt/data/tmp/router/m03_03g):
```
check("pre_render", CODER_RAW block) -> (7, [])
```
M03-03 measured `(7, ['undeclared_field:LEVERAGE','undeclared_field:ASSIMILATION','undeclared_field:DOMAIN'])`. The three undeclared errors are gone; the emit lane now reads the uncensored group.

## 2. E9 / E1 row — PASS

- E9 (same bytes, both call sites): new pin `tests/delivery/test_v63414_m01b25_pre_render_labels.py::test_p6_pre_render_and_uncensored_check_equal` passes — asserts `ef.declared_labels("pre_render") == ef.declared_labels("uncensored")` and `ef.check("pre_render", CODER_RAW) == ef.check("uncensored", CODER_RAW)` and the same for `VALMET_RAW` (3 files run: `26 passed in 14.29s`, includes `test_p4_pre_render_parity_equal_through_injector`).
- E1 row (`pre_render ok=1` at the injector): `test_p4_pre_render_parity_equal_through_injector` passes — the `lane_block_schema` row for the pre_render block is `ok=1` after F1 (M03-03 measured `{'lane':'pre_render','fields':7,'ok':0}`). Live lane × seam `ok=1` on 11 agents remains M03-05 (not provable at this head; unchanged from M03-03 §2).

## 3. F2 re-pins — each checked against the spec text

| test | change | spec line | verdict |
|---|---|---|---|
| `tests/delivery/test_v63414_m01b25_pre_render_labels.py:132 test_p3_validator_not_widened` | replaced `pytest.raises(ValueError)` with: `env["delivery"]["schema_ok"] == 0`, `"undeclared:BOGUS" in violations`, `"▌**BOGUS**" not in block`, `"BOGUS: x" in block`; the `ef.validate("uncensored", VALMET_RAW)` → `undeclared_field:SUBJECT` half is unchanged | V5 §7:314 "validation never raises and never drops a block. (`emit_envelope.build_envelope` raises today — that is the defect, not the contract.)"; V2 §7:311 demote keeps text into BODY as `LABEL: value` with no `▌**`; §8 P1:322-325 demotion inside the projection before sha8 | PASS — asserts MORE than the old test (demotion + violation + text kept + raw flag), not less |
| `...:156 test_p4_pre_render_parity_equal_through_injector` | unchanged body; now passes because of F1 | §4.6:229-243 one validator, `lane_block_schema.ok` | PASS |
| `tests/delivery/test_m01b15_post_enrich.py:418 test_blocks_kwarg_no_regression` | `base_keys` gains `"schema"` (line 419); both `base_keys <= set(row)` and `set(r2) == base_keys` now require the key on both injector and collect paths | §4.6:243 "The `lane_block_schema` row gains `schema=<token>` next to the existing `seam`"; the token VALUE is pinned at `tests/emit_schema/test_m03_07_projection.py:111` (`okrow["schema"] == ef.schema_token(delivered)`) | PASS — stricter, not weaker |
| `tests/decision_lane/test_v6345_frontier_schema.py:198 test_g3c_lane_block_schema_row_per_block` | frontier fixture changed from prose to `▌**TAKE** …\n▌**LIMITS** …`; assertions unchanged (`fields >= 1`, `ok == 1`, midturn `fields == 0`, `ok == 0`, turn_id/call_ordinal/seam/session rows) | §4.1:151 `TAKE` required on decision, midturn, frontier, audit; §4.1:172 frontier required `TAKE`, `LIMITS`; §4.1:161 required-missing = violation row, block ships | PASS — the old fixture asserted `ok=1` on a block the spec makes `ok=0`; fixture now conforms, no assertion dropped |

`grep -c` of the four ids in `tests/baseline_failures.txt` → 0 (no pin added).

## 4. Nothing moved PASS → FAIL (M03-03 §4–§9 rows)

| run | result |
|---|---|
| 18-file delivery/routing/decision selection (the exact files of M03-03 §4) | `147 passed in 72.17s` (M03-03: 4 failed, 142 passed; +1 new pin test) |
| `tests/kernel tests/envelope tests/config/{test_importlinter_parses,test_p4_schema_budgets} tests/test_m02_10_edge_ledger.py tests/test_structure_check_floor.py tests/test_architecture_doc_contract.py tests/test_m03_12_frozen_ast_gate.py tests/emit_schema` | `2 failed, 190 passed in 76.17s` — the two are the baseline-pinned `test_p4_schema_budgets` pair (`tests/baseline_failures.txt:67` `test_b_no_max_tokens_literals_outside_budgets`, `:117` `test_a2_no_hermes_cli_imports_outside_core_config_access`) |
| `lint-imports` (importlinter CLI in venv) | `Contracts: 9 kept, 0 broken.` rc=0 |
| `scripts/gen_config.py --check` | `in sync: 232 keys (section 'hermes_router')` |
| `tools/structure_check.py` | `148 production modules, 151 map rows, 3 deleted, 0 unmapped`; `at_target 36/151 (23.8%)`; `r8 25/137 (18.2%) — floor 25`; OK |
| `tools/docs_drift_check.py` / `--frozen` / `--anchors` | OK / `§4.7 constants are module-level literals in kernel/schema/` OK / 27 anchors resolve |

All rows PASS at 9ee331d2 stay PASS: §4.1–§4.3, §4.6, §4.7, §6–§9 same evidence classes as M03-03; §4.4, §4.5 and §5 refusal remain UNVERIFIED/PARTIAL as recorded there (unchanged; not part of F1/F2).

## 5. N1 — recorded, non-blocking

The header token reader regex `EMIT-[A-Z]+/\d+` still reads a non-`EMIT-` header suffix (`| FOO/2`) as "no token" (legacy pass), not as an unknown token. UNFIXED by M03-03F, recorded as in M03-03 §1 P3 NOTE. Outside the §4.7 frozen-literal gate.

## 6. Verdict

**PASS** at `9ee331d211159001ff36c95f4caf63e664fd1c03`. F1 fixed at `kernel/schema/fields.py:137` (compose in `declared_labels`); probe `check("pre_render", block) == (7, [])`; `test_p6` pins declared_labels/check equality; all four F2 tests re-pinned to spec text (§7 V5, §7 V2, §8 P1, §4.1 TAKE/LIMITS, §4.6 `schema=`), no assertion weakened; 147 passed in the M03-03 failing selection; 2 failed (pinned) / 190 passed across kernel+envelope+config+emit_schema; lint-imports 9 kept 0 broken; gen_config 232; structure 148/151; docs_drift/--frozen/--anchors OK. M03-04 may start. Open: N1 (token reader non-``EMIT-`` suffix = absent); live E1–E8 counts remain M03-05.
