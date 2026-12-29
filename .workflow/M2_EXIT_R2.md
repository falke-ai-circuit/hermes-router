# M2_EXIT_R2 — EMIT-SCHEMA-2 §12 E1–E11 re-measured on the fleet running v6.35.1

unit: M03-05R · owner: analyst=verify · research_leg: NONE
head measured: f4f5a54 (origin/remove-swap tip at measure) — deployed tree identical to f4f5a54
worktree: /opt/data/tmp/router/m03_05/wt_r2 (detached at f4f5a54, clean) · PYTHONPATH=/opt/data/tmp/router/m03_05/pkg_r2
interp: /opt/data/tmp/router/m0210/venv/bin/python (pytest 9.2.0)
base: /opt/data/tmp/router/M2_EXIT.md (M03-05 at 62114e2) · spec §12 /opt/data/projects/HERMES_ROUTER/specs/EMIT-SCHEMA-2.md:523-535
read-only: no repo source file written; only this artefact, the close record and the commit.
reviewed_by: pending-M03-06 · verdict: NOT MET · verdict_sha_of_head: f4f5a54

## Fleet on disk (confirmed, 11/11 profiles)

`for d in /opt/data/profiles/*/plugins/hermes_router`: `version: 6.35.1` ×11 · `kernel/` present ×11 · `pipeline/` present ×11 · `.py` count 190 ×11.
sha compare deployed vs git f4f5a54 (190 files): only-deployed 0, only-head 0, content differ 0 → fleet runs f4f5a54 exactly.
M03-05's blocker is gone: the LIVE rows below are read from a phase-3 build.

## Window

`2026-12-29T07:40:51Z → 2026-12-29T08:43:25Z` (rollout 07:40:51Z; 62m34s elapsed at read — the 90-minute window is not yet
available, end bound = last row at snapshot) · 11 profiles · **7,688 rows** · `/opt/data/profiles/*/uncensored-router.log`
per profile: orchestrator 2673 · coder 1053 · shadow 912 · operative 809 · analyst 551 · conductor 464 · evol 440 ·
reviewer 227 · architect 224 · valmet 224 · researcher 111.

## §12 E1–E11

| row | measured on the v6.35.1 fleet | verdict |
|---|---|---|
| E1 | `lane_block_schema` **137 rows / 8 cells**, ok=1 **135**, ok=0 **2**, `schema=EMIT-ENVELOPE/2` **117/137**. Cells: audit/llm_execution 4 (4 ok, 4 tok) · audit/llm_request 9 (9, 9) · audit/post 2 (2, 2) · decision/llm_execution 7 (7, 7) · decision/llm_request 88 (88, 68 tok) · frontier/llm_execution 11 (9 ok, 2 ok=0, 11 tok) · frontier/llm_request 7 (7, 7) · midturn/llm_execution 9 (9, 9). **0 rows**: pre_render (no seam), uncensored, decision contract. ok=0 rows: `sha8=5b3a459d` 08:12:20Z session 20261006_192644_08377425 (frontier, fields=1, required_missing:TAKE + :LIMITS) and `sha8=e0968642` 08:32:45Z session 20261006_190903_c82cbbcc (same two labels). 20 rows without token = the decision fields=7 rows. | FAIL |
| E2 | `emit_inject_failed` **0** · `undeclared_field` **0** · `emit_schema_violation` **4** — `required_missing:LIMITS` ×2, `required_missing:TAKE` ×2 (lane=frontier seam=llm_execution, the two E1 ok=0 sessions) · `schema_version:` rows **0** → that label variant NOT MEASURABLE (no unknown-token block in window) · `emit_schema_error` 0 | PASS (zero-drop); schema_version variant NOT MEASURABLE |
| E3 | decision rows **95**: `fields=7` **20**, fields=10 70, fields=12 4, fields=11 1; token on 75/95. The 20 fields=7 rows: all `operative`, session `api_1798187776_d891e650`, 07:41:17Z→08:02:17Z, no `schema=` token. Capture store (`hermes_router_block_capture.db`, 11 DBs, same window): decision blocks **87**, with `DECISION.GOAL`+`DECISION.TASK` pair **67**, without **20** — same rows, shape `[DECISION READING | DECISION-LANE | PROVENANCE-LOGGED] ▌**TAKE** … ▌**DIALS** …` (no fork-note pair). | FAIL |
| E4 | audit POST delivery rows **2**, both `ok=1`, both token `EMIT-ENVELOPE/2` (`audit/post` cell above). audit total 15 (post 2 · llm_request 9 · llm_execution 4); capture store audit blocks 10. Stash→delivery ratio NOT MEASURABLE: no stash row exists in the log stream to join against. | PASS (rows exist, ok=1); ratio NOT MEASURABLE |
| E5 | `emit_parity` **117 rows, 117 `equal=1`** (`delivery.sha8 == injected block sha`). | PASS |
| E6 | live 117/117 equal=1 (same rows as E5); HEAD: `tests/emit_schema/test_m03_07_projection.py` 6 passed at f4f5a54 (same bytes both call sites, demotion inside projection, demoted-block parity/dedupe). A live **demoted** block (a post-demotion sample) was not observed in the window → that half NOT MEASURABLE live. | PASS |
| E7 | `lane_request` **148** — all `lane=decision` · `frontier_lane_request` **7** · `pre_render_lane_request` **0** (last row in any log 2026-12-28T20:06:07Z, pre-rollout build). | FAIL (pre_render request row absent) |
| E8 | HEAD: `tests/emit_schema/test_m03_08_context_builder.py` passed at f4f5a54 (7 top keys / 9 leaves, empty = `""`, request rows every lane). LIVE: request rows carry no `context`/`slots` payload in the log line (0 of 148 `lane_request` rows) → live half NOT MEASURABLE from the log stream. | PASS (HEAD); live NOT MEASURABLE |
| E9 | HEAD: one `check()` — `pipeline/emit/inject.py:234-236` (inline ok deleted), `gate/registration.py:1567` `_ef2.check(lane, material)`, `kernel/schema/fields.py:217 def check`; `test_m03_07_projection.py::test_demoted_block_delivery_violation_parity_dedupe` passed. | PASS |
| E10 | HEAD: `tests/test_m03_12_frozen_ast_gate.py` 2 passed; `tests/kernel/test_m03_02_emit_schema_foundation.py::test_every_frozen_constant_is_a_module_level_literal_in_one_module` + `::test_kernel_schema_reads_no_config_router_or_env` passed. | PASS |
| E11 | HEAD: `tests/emit_schema/test_m03_10_header_token.py::test_mixed_version_both_directions_accepted` + `::test_unknown_token_is_a_violation_never_a_drop` passed. Live: 0 unknown-token blocks in window (see E2). | PASS (HEAD) |

## Head test run at f4f5a54 (same 8 targets as M03-05)

command: `PYTHONPATH=/opt/data/tmp/router/m03_05/pkg_r2 python -m pytest tests/emit_schema tests/kernel/test_m03_02_emit_schema_foundation.py tests/test_m03_12_frozen_ast_gate.py tests/delivery/test_m03_12_b8_reask_pin.py tests/decision_lane/test_m03_04_decision_limits.py tests/decision_lane/test_m03_04h_limits_producer.py tests/decision_lane/test_m03_09_goal_task.py tests/delivery/test_m03_04_render_take.py -q -p no:cacheprovider`
→ **6 failed, 97 passed in 56.10s** (at 62114e2 the same set was 100 passed).

FAILED:
- `tests/emit_schema/test_m03_05e_canary_defects.py::test_frontier_pre_row_carries_schema_token` — `assert '' == 'EMIT-ENVELOPE/2'` (:51)
- `tests/emit_schema/test_m03_05e_canary_defects.py::test_frontier_consult_row_carries_schema_token` — `assert '' == 'EMIT-ENVELOPE/2'` (:73)
- `tests/emit_schema/test_m03_05e_canary_defects.py::test_fork_note_emits_goal_task_none_and_validates_ok` — `assert '▌**DECISION.GOAL** none' in '…fork note…'` (:88)
- `tests/emit_schema/test_v63410_mxe_post_seams.py::test_e5_triggers_gains_post_and_composer_validates`
- `tests/emit_schema/test_v63411_f1_audit_union.py::test_p4_audit_origin_bytes_unchanged_lane_group_is_union`
- `tests/emit_schema/test_v6349_mx2_seam_rows.py::test_m3_frontier_mid_row`

The canary file was added in `fc07ace` (M03-05E), the commit gated by `0eb6650` as "tests/emit_schema 71 passed" — at f4f5a54
the same tests are red. f4f5a54 vs fc07ace touches only CHANGELOG.md, plugin.yaml, M03_05F_REVIEW.md(.sha256); the reds
are present at fc07ace too. Live witness: the two frontier ok=0 rows (E1) carry the same shape the tests assert on.

## Overall

**NOT MET** — FAIL: E1 (2 frontier ok=0 rows; pre_render and uncensored cells at 0; 20 rows tokenless), E3 (20 decision
blocks `fields=7`, no GOAL/TASK pair), E7 (no pre_render request row). PASS: E2 (zero-drop), E4, E5, E6, E8 (HEAD), E9,
E10, E11. NOT MEASURABLE: E2 `schema_version:` variant, E4 stash ratio, E6 live demoted block, E8 live context payload.
Head suite at f4f5a54: 6 failed / 97 passed — the failures are the frontier-token and fork-note defects the live rows show.

## Attribution notes (measured, not inferred)

- E3's 20 `fields=7` decision blocks: all from profile `operative`, session `api_1798187776_d891e650`, 07:41:17Z→08:02:17Z (last row); blocks carry no `EMIT-ENVELOPE/2` token and no `DECISION.GOAL`/`DECISION.TASK`. Capture store per profile in window: operative 20 rows (tok 0, pair 0) · orchestrator 44 (44, 44) · shadow 20 (20, 20) · analyst 3 (3, 3). `ps` shows the operative gateway process started 08:04:50Z (`hermes ... -p operative gateway run --replace`), i.e. after those rows and ~24 min after the 07:40:51Z rollout. Hypothesis (unverified): those rows came from a not-yet-restarted operative process serving pre-phase-3 code; the rows themselves are inside the window and counted as measured.
- Head-run import provenance: `import hermes_router` under the measured env resolves to `/opt/data/tmp/router/m03_05/pkg_r2/hermes_router/__init__.py` (symlink → wt_r2 at f4f5a54), so the 6 failures are read from the measured tree, not a stale install.
