# M03-03 — T34: gate the phase-3 build at head against spec 8781b0b1

```
unit            : M03-03 — gate phase-3 build (M03-02,07,08,09,10,11,12)
reviewed_by     : reviewer
verdict         : FIX-FIRST
verdict_sha_of_head: 3a60ee4581a7c7d6d8d95cfd11b1288c76cb3741
spec sha256     : 8781b0b1f56be73f22a84e1c4f65095afafb481970cddd3bbb1ad6ca677055f7 (738 L, 64,983 B — unchanged)
worktree        : /opt/data/tmp/router/m03_03/hermes_router (detached 3a60ee45, clean); base /opt/data/tmp/router/m03_03/base/hermes_router (detached 0776c9b)
venv            : /opt/data/tmp/router/m0210/venv (pytest 9.2.0, pyyaml, import-linter installed)
line            : M03-01 dd10c00 · M03-02 6f39381 · M03-07 9255e90 · M03-08 7d670ac · M03-09 b5ce78d · M03-10 2a31216 · M03-11 ec9dc88 · M03-12 3ee55a0/ac8a131/3a60ee4
```

## 0. Blocking findings (FIX-FIRST)

### F1 — `declared_labels` does not compose the lane: every real `pre_render` block fails `check()` (E1/E9 unreachable for that lane)

`kernel/schema/fields.py:124 declared_labels(lane)` looks up `LANE_FIELDS.get(ln)` with the raw lane name; `LANE_FIELDS` keys are `audit, decision, frontier, midturn, uncensored` (no `pre_render`). `check()` composes only for requiredness (`ln = compose_lane(lane)`, :238) and calls `_grammar_errors(lane, text)` → `declared_labels(lane)` (:153) with the UNCOMPOSED name. `_inject`/`emit_block_row` pass the emit lane (`pre_render`); the render edge (`gate/registration.py:1567`) passes the display lane (`uncensored`).

Measured probe (`probe_fail.py` / inline):
```
declared_labels("pre_render") -> 6 labels: BODY, DIALS, LIMITS, READ, SHADOW, TAKE   (compose_lane("pre_render") = "uncensored")
declared_labels("uncensored") -> 11 labels incl. ASSIMILATION, DOMAIN, LEVERAGE, EXPLOIT, STATUS
check("pre_render", CODER_RAW block) -> (7, ['undeclared_field:LEVERAGE', 'undeclared_field:ASSIMILATION', 'undeclared_field:DOMAIN'])
```
Consequence: the injector's `lane_block_schema` row for `pre_render` is `ok=0` (observed in the failing test row: `{'lane':'pre_render','fields':7,'ok':0,...}`), and the two call sites disagree on the SAME bytes (render edge checks as `uncensored` → ok, injector as `pre_render` → not ok): E9 identity fails and E1 (`ok=1` on every lane × seam, `pre_render` included) is unreachable at head. `mid_turn`/`decision`/`frontier`/`audit` are unaffected (their keys exist).

Fix: compose before the group lookup — in `declared_labels`, `ln = compose_lane(ln)` (or map `pre_render` in `LANE_FIELDS`); then re-run `test_p4_pre_render_parity_equal_through_injector` and the probe (expect `check("pre_render", block)` == `check("uncensored", block)`).

### F2 — four unpinned reds in affected scope, green at base 0776c9b

Run at head (`--tb=line`, 18 files): `4 failed, 142 passed in 114.21s`; the same four ids at base 0776c9b: `4 passed in 5.67s`; none is in `tests/baseline_failures.txt` (grep 0 hits).

| test | head failure | cause | fix |
|---|---|---|---|
| `tests/delivery/test_v63414_m01b25_pre_render_labels.py:131 test_p3_validator_not_widened` | `DID NOT RAISE ValueError` | asserts `build_lane` raises on `▌**BOGUS** x`; V5/§8 P1 now demote and never raise | rewrite the test to assert demotion (`schema_ok=0`, `violations=["undeclared:BOGUS"]`, block ships) and keep the `validate()` raw-flag half |
| `...:153 test_p4_pre_render_parity_equal_through_injector` | `lane_block_schema` row `ok=0` (fields=7) | F1 (pre_render compose) | fixed by F1 |
| `tests/delivery/test_m01b15_post_enrich.py:434 test_blocks_kwarg_no_regression` | `set(r2) == base_keys` fails, extra key `'schema'` | §4.6: the row gains `schema=<token>` next to `seam` | add `"schema"` to `base_keys` (line 420) |
| `tests/decision_lane/test_v6345_frontier_schema.py:210 test_g3c_lane_block_schema_row_per_block` | `by_lane["frontier"]["ok"] == 1` → `0` | prose-only frontier block now hits requiredness: `check("frontier", block) -> (1, ['required_missing:TAKE','required_missing:LIMITS'])` | update the fixture to a conforming frontier block (TAKE + LIMITS) or assert the new `ok=0` + violation rows |

## 1. §4–§9 requirement rows (spec 8781b0b1)

| § | requirement | measured at head | verdict |
|---|---|---|---|
| 4.1 | requiredness per lane in `check()`; `required_missing:<LABEL>`; BODY read from body section | `check("decision", missing GOAL/TASK) -> (1, ['required_missing:DECISION.GOAL','required_missing:DECISION.TASK'])`; `check("uncensored", no LIMITS) -> (0, ['required_missing:LIMITS'])`; `check("frontier", no LIMITS) -> (1, ['required_missing:LIMITS'])`; `_has_body` scans body text | PASS (pre_render row stands via F1) |
| 4.2 | lane groups + per-lane aliases, canonical LEVERAGE | `FIELD_ALIASES = {uncensored:{EXPLOIT:LEVERAGE}, audit:{EXPLOIT:LEVERAGE, FRONTIER.CLAIM.WORLD-KNOWLEDGE:FRONTIER.POV.WORLD-KNOWLEDGE}, decision/midturn:{DECISION.MILESTONE:DECISION.TASK}, frontier:{FRONTIER.CLAIM.WORLD-KNOWLEDGE:…}}`; probe: `DECISION.MILESTONE` accepted on decision (4 fields, []); `FRONTIER.CLAIM.WORLD-KNOWLEDGE` accepted on frontier; `LEVERAGE` on frontier → `undeclared_field:LEVERAGE`; `EXPLOIT`/`LEVERAGE` both accepted on uncensored | PASS for declared lanes; **FAIL for pre_render** (F1) |
| 4.3 | compose map, audit = frontier ∪ uncensored | `EMIT_LANE_COMPOSE`; `ASSIMILATION` in `LANE_FIELDS["audit"]`; probe `check("audit", …ASSIMILATION…) -> (3, [])` | PASS |
| 4.4 | emit-lane resolution / trigger verbatim | not re-measured (unchanged code path `_emit_lane_for`) | UNVERIFIED (not in build diff scope of this gate) |
| 4.5 | `emit.field` record `{label,cap,required,hint}` | `kernel/schema/declarations.py` `FieldSpec` + `LANE_DECLARATIONS` | PASS (source) — not exercised by a probe |
| 4.6 | ONE validator, both call sites, same bytes; ok = n>0 and not errors; token; two signals | `gate/registration.py:1567 _ef2.check(lane, material)` and `pipeline/emit/inject.py:236 _ee._ef.check(ln, blk)`; inline `parse_fields`/`declared_labels` gone from inject (grep 0 hits). Probe (demoted block): delivered==shown (sha df6fc9cb), both `check` → `(1, [])`, injector row `{fields:1, ok:1, seam:llm_request}` matches. **But** pre_render: render edge (lane `uncensored`) and injector (lane `pre_render`) return different verdicts → **E9 FAIL at head** | PASS except pre_render (F1) |
| 4.7 | frozen constants: literals in `kernel/schema/`, no config read, no second declaration | `tools/docs_drift_check.py --frozen: OK`; `tests/test_m03_12_frozen_ast_gate.py` 2 passed; `kernel/schema/*.py` contains no `config_access`, no `os.environ`; header family in `declarations.py` (`DECISION_MARKER`/`HEAD_FRAME`/`INSTINCT_TAG`/`FRONTIER_MARKER_SUFFIX`/`UNC_HEADER_TOKEN_SUFFIX`) | PASS |
| 5 | input closed sets unchanged; unknown input refuses | `LANE_INPUTS` = decision 11 / frontier 5 / uncensored 3 exactly as spec; refusal path not re-probed (probe lacked required envelope keys) | PARTIAL — sets PASS, refusal UNVERIFIED |
| 6 | GOAL/TASK always present, model-extracted, trim 100/80, fail-elegant ladder, basis, goal_ledger | `decision_extract.py` `basis` ladder (:459-465), render reads `DECISION.GOAL/TASK` + basis (:694-703); `goal_ledger` in `decision.py:5264`; `tests/decision_lane/test_m03_09_goal_task.py` 8 passed | PASS (unit level); live `fields=7 → 0` not measured here (M03-05) |
| 7 | V1–V5: demote never drop; per-lane only aliases; FAIL demotes; never raises | probe demotion: `schema_ok=0`, `violations=['undeclared:FAIL']`, `▌**FAIL**` gone, `FAIL: could not verify` inside BODY after `▌**BODY**`, `check(demoted)=(1, [])`; `provenance` keys `marker, rule_id, seam, sha8`; `build_lane` does not raise on bad label (only on empty lane) | PASS (V2/V3/V4/V5 as probed) |
| 8 P1 | projection = header + fields + BODY; demotion before sha8/dedupe | `project_block` in `kernel/schema/envelope.py:152`; probe sha8 on post-demotion bytes; `delivered == shown` | PASS |
| 8 P3 | header token on first line; N and N-1 accepted; unknown token violation, ok=0, schema_ok untouched, block ships | probe: `| EMIT-ENVELOPE/2` ok, absent ok, `| EMIT-FIELDS/2` ok, `| EMIT-ENVELOPE/1` ok, `| EMIT-ENVELOPE/9` → `['schema_version:EMIT-ENVELOPE/9']`; `test_unknown_token_is_a_violation_never_a_drop` passes | PASS — NOTE (N1): token reader regex `EMIT-[A-Z]+/\d+` reads a non-EMIT-shaped suffix (`| FOO/2`) as "no token" (legacy pass), not as an unknown token |
| 9 | display `envelope` renders block + object; operator-only | `frame.emit("envelope", block, …, lane=…, ctx=…)` → section present, 1814 chars; `test_m03_11_e5_envelope_display.py` 6 passed; inject source has no `frame.emit` / envelope keys | PASS |

## 2. §12 E1–E11

| # | unit-level provable at head? | measured | verdict |
|---|---|---|---|
| E1 | no (live) — needs fleet (M03-05) | `lane_block_schema` row now carries `schema=` + `seam`; `emit_block_row` emits it. But `pre_render` rows are `ok=0` because of F1 | **FAIL (F1)** — lane × seam `ok=1` not reachable for pre_render at head |
| E2 | partly (unit) | demotion probe: `schema_ok=0` + violation + `ok=1` at both call sites for a demoted block (counter `emit_schema_violation` rows emitted per error); live drops = 0 needs 90-min window | PASS unit / live → M03-05 |
| E3 | no (live) | M03-09 tests 8 passed; live `fields=7=0` not measured | M03-05 |
| E4 | no (live) | compose R1 present (`ASSIMILATION` legal on audit); live 180 → 0 not measured | M03-05 |
| E5 | unit only | display probe + 6 tests pass; `delivery.sha8 == sha8(built block)` in test; live turn → M03-05 | PASS unit |
| E6 | unit | probe: `sha8(answer projection) == delivered` (`df6fc9cb`), demoted block included; parity row equal=1 asserted in test | PASS unit |
| E7 | unit | `pre_render_lane_request` row added (`pre_render.py:1667`), `lane_request` (reflex_lane.py:366), `frontier_lane_request` (anchor_exec.py:2919); 3 context tests pass | PASS unit |
| E8 | unit | `test_m03_08_context_builder.py`: 7 top keys / 9 leaves, caps, empty `""`, never raises | PASS unit |
| E9 | **yes** | `test_same_bytes_both_call_sites_identical` passes, but it calls `ef.check` twice rather than the render edge; my probe of the real pair: delivered==shown, both `(1, [])` for pre_render with only LIMITS/BODY — **and (7, undeclared×3) vs (7, ok) for a real pre_render block because the render edge checks `uncensored` while the injector checks `pre_render`** | **FAIL (F1)** |
| E10 | yes | `docs_drift --frozen OK`, test file 2 passed | PASS |
| E11 | yes — in the EMIT-* token space | probe + `test_mixed_version_both_directions_accepted` / `test_unknown_token_is_a_violation_never_a_drop` (58-test batch) | PASS, N1 noted |

## 3. "emit_inject_failed 251 → 0 dropped" — what is provable at head

- The label-drop code path is gone: `git diff 0776c9b..3a60ee45 -- features/banners/unified_inject.py pipeline/emit/inject.py` shows the old inline `parse_fields`+`declared_labels` ok computation replaced by `check()`; `emit_block_row` never skips a block on a label error; `build_lane` demotes undeclared labels instead of raising; probe: an undeclared `FAIL` line ships demoted with `ok=1` and one violation row.
- The four remaining `emit_inject_failed` sites in `pipeline/emit/inject.py` are non-label: :505 `collect` audit exception, :588 a raising lane adapter, :919 `carrier_refused`, :1053 `inject_turn_emit` outer exception. So a label CANNOT emit the row today; an exception/no-op carrier still can.
- The 251 → 0 count is a live-window claim: NOT measurable here (no fleet logs at this head) — belongs to M03-05.

## 4. Sweeps / gates measured

- deletions: `sanctioned_markers_in` 0 production refs, `_pairable_tool_call_id` 0, `_marker_present` 0 (only test-name/probe hits); `features/banners/{emit_fields,emit_envelope}.py` deleted (shims gone) — git name-status D ×2; `features/envelope/unified.py` still present (KEEP — accepted: spec §5/§13 keeps the input sets in `kernel/schema/declarations.py`; the file is unchanged in the diff and carries no new edge).
- `.importlinter`: `ignored_imports` rename landed (6 option lines; 0 `ignore_imports`), `hermes_router.pipeline` added to the L0 forbidden list. **`lint-imports` IS installed in this gate's venv and was run**: `Contracts: 9 kept, 0 broken.` rc=0, 0 deprecation warnings.
- `gen_config --check`: `in sync: 232 keys` rc=0.
- `structure_check`: `148 production modules, 151 map rows, 3 deleted, 0 unmapped`; `at_target 36/151 (23.8%)`; `r8 25/137 floor 25`; OK.
- `docs_drift`: OK; `--anchors`: 27 resolve; `--frozen`: OK.
- suites (venv `/opt/data/tmp/router/m0210/venv`, `PYTHONPATH=/opt/data/tmp/router/m03_03`):
  - 8 new M03 test files: `58 passed in 22.60s`
  - `tests/emit_schema`: `68 passed in 37.48s`
  - `tests/kernel tests/envelope tests/config/{test_importlinter_parses,test_p4_schema_budgets} tests/test_m02_10_edge_ledger.py tests/test_structure_check_floor.py tests/test_architecture_doc_contract.py tests/test_m03_12_frozen_ast_gate.py`: `2 failed, 122 passed in 58.64s` — the two reds are the baseline-pinned `test_p4_schema_budgets` pair (`tests/baseline_failures.txt:67,:117`)
  - 18-file delivery/routing/decision selection: **`4 failed, 142 passed in 114.21s`** — F2 (all 4 green at base 0776c9b)
  - `tests/routing/test_m02c_01_consult_tools.py` collection ERROR: `ModuleNotFoundError: No module named 'openai'` — environment, excluded from the runs above
  - the wider `tests/delivery tests/decision_lane` full-directory run was not completed inside the unit cap (>=11% at 8 min); the 18-file selection above is the quoted scope

## 5. Live observation (context for M03-05, not a gate row)

A decision block injected into this session's own carrier during the gate carries the pre-build shape: `[DECISION READING | DECISION-LANE | PROVENANCE-LOGGED]` (no `EMIT-ENVELOPE/2`) with 7 fields (TAKE, DIALS, DECISION.OPTIONS/WEIGHTS/CHOICE/CONFIDENCE/FRAME; no GOAL/TASK). The deployed fleet is not yet on this build; E1–E8 live counts must be taken after deployment (M03-05).

## 6. Verdict

**FIX-FIRST** at `3a60ee4581a7c7d6d8d95cfd11b1288c76cb3741`.

F1 — `kernel/schema/fields.py:124 declared_labels` (called from `_grammar_errors` :153): compose the lane (`compose_lane`) so `pre_render` gets the `uncensored` group; without it every real pre_render block fails `check()` at the injector (`ok=0`), the two call sites disagree on the same bytes (E9), and E1 (`pre_render ok=1`) is unreachable.
F2 — update the four stale tests: `tests/delivery/test_v63414_m01b25_pre_render_labels.py:131` (raise → demote), `:153` (passes once F1 is fixed), `tests/delivery/test_m01b15_post_enrich.py:420-434` (add `"schema"` to `base_keys`), `tests/decision_lane/test_v6345_frontier_schema.py:210` (fixture needs TAKE+LIMITS or assert the new ok=0). All four are green at base 0776c9b and unpinned at head.

Non-blocking notes: N1 token reader treats a non-`EMIT-` header suffix as "absent" (legacy pass) rather than as an unknown token; §4.4/§4.5/§5 refusal not re-probed in this pass; `KEEPs` accepted (unc_template regex untouched, `features/envelope/unified.py` remains, input sets live in `kernel/schema/declarations.py`); full-directory suites not completed (scope quoted above).
