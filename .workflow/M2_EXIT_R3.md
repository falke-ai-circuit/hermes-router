# M2_EXIT_R3 — EMIT-SCHEMA-2 §12 E1–E11 re-measured on the deployed v6.35.2 fleet

unit: M03-15 · owner: analyst=verify · research_leg: NONE
head measured: 9743296 (v6.35.2 cut; deployed tree identical to 9743296) · base: /opt/data/tmp/router/M2_EXIT_R2.md (M03-05R, v6.35.1)
worktree: /opt/data/tmp/router/m03_05/wt_r3 (detached at 9743296, clean) · PYTHONPATH=/opt/data/tmp/router/m03_05/pkg_r3
interp: /opt/data/tmp/router/m0210/venv/bin/python (pytest 9.2.0)
read-only: no repo source file written; only this artefact, the close record and the commit.
reviewed_by: pending-M03-06 · verdict: NOT MET · verdict_sha_of_head: 9743296

## Fleet on disk (confirmed, 11/11 profiles)

`plugin.yaml` = **6.35.2** ×11 · `kernel/` present ×11 · `pipeline/` present ×11 · `.py` count 190 ×11 · plugin.yaml mtime all `2026-12-29 15:27:16Z`.
sha compare deployed vs git 9743296 (190 files): only-deployed 0, only-head 0, content differ 0 → fleet runs 9743296 exactly.

## Window

`2026-12-29T16:24:17Z → 2026-12-29T17:54:17Z` (90 min, full window available at read 19:39Z).
Start = last gateway process on 6.35.2: M03-13G record `M03_FLEET_ROLLOUT_R3.md:82-85` — backup 15:59:44Z, 10 gateways
restarted 16:00:31Z (health 200 by 16:15:50Z), operative restart issued 16:23:31Z, `ps` operative pid 1509298 started
16:24:17Z, all 11 health 200 at 16:53:57Z. Rows before 16:24:17Z are excluded (mixed pre-restart build).
**5,716 rows · 4 profiles emitted** (operative 2865 · reviewer 1413 · coder 770 · analyst 668); 7 profiles (architect,
conductor, evol, orchestrator, researcher, shadow, valmet) had **0 log rows** in the window.

## §12 E1–E11

| row | measured on the v6.35.2 window | verdict |
|---|---|---|
| E1 | `lane_block_schema` **248 rows / 11 cells**, ok=1 **248**, ok=0 **0**, `schema=EMIT-ENVELOPE/2` **248/248**. Cells (n, ok1, tok): audit/llm_execution 5 (5,5) · audit/llm_request 19 (19,19) · audit/post 9 (9,9) · decision/llm_execution 19 (19,19) · decision/llm_request 140 (140,140) · frontier/llm_execution 13 (13,13) · frontier/llm_request 7 (7,7) · midturn/llm_execution 25 (25,25) · pre_render/llm_execution 2 (2,2) · pre_render/llm_request 6 (6,6) · uncensored/post 3 (3,3). Capture store (`hermes_router_block_capture.db`, same window): audit 52 · decision 238 · midturn 25 · frontier 34 · pre_render 12 · uncensored 5 = **366 blocks**. Cell criterion PASS; **per-agent coverage OPEN**: only 4/11 agents emitted, 7 silent, and the spec's decision `contract` cell is not separable on lane=seam (decision/llm_execution + midturn/llm_execution). For reference: rows in the excluded 15:27:16–16:24:17Z pre-cutover span carried **10 ok=0** (frontier ×4, uncensored ×3, pre_render ×3). | PASS (cells) / OPEN (7 agents + contract cell) |
| E2 | `emit_inject_failed` **0** · `undeclared_field` **0** · `emit_schema_error` **0** · `emit_schema_violation` **84**, all `label=NEEDS-REVIEW`, all `lane=pre_render` (seam llm_request + llm_execution), all one session `api_1798565507_ec85a4a2`, 17:33:07Z→17:53:57Z (e.g. `2026-12-29T17:33:07Z PRE event_detail=emit_schema_violation lane=pre_render label=NEEDS-REVIEW seam=llm_request turn_id=1 session_id=api_1798565507_ec85a4a2`). `schema_version:` labels 0 → that variant NOT MEASURABLE (no unknown-token block in window). | PASS (zero-drop, violations named); schema_version NOT MEASURABLE |
| E3 | decision rows **159**: `fields=7` **0** · fields=10 141 · fields=12 16 · fields=11 2 · token 159/159. Capture store: **238 decision blocks, 238 token, 238 with `DECISION.GOAL`+`DECISION.TASK` pair, 0 without**. `decision_goal_task` rows 130: `goal_basis/task_basis` = none/none 73 · model/model 49 · anchor/model 8. | PASS |
| E4 | audit POST delivery rows **9**, all `ok=1`, all token (`audit/post` cell); capture audit blocks 52 (includes PRE). Stash→delivery ratio **NOT MEASURABLE**: 0 rows containing `stash`/`audit_stash` in the window's log stream, so no denominator exists. | OPEN (rows ok=1; ratio unmeasurable) |
| E5 | `emit_parity` **193 rows, equal=1 188, equal=0 5** — all 5 lane=uncensored: 16:27:37Z `inject_sha=4b682c68 shown_sha=ec49d013` · 16:28:04Z `f3120300/b6e56f9e` · 16:45:36Z `61dfb41e/d8c86b00` · 17:33:08Z `c2746ea8/683ce858` · 17:33:34Z `b8ce2233/db6bcc63` (shape: `2026-12-29T16:27:37Z PRE event_detail=emit_parity turn_id=1 lane=uncensored inject_sha=4b682c68 shown_sha=ec49d013 equal=0`). | FAIL |
| E6 | same rows as E5: projection parity 188/193 ⇒ **5 delivered blocks whose displayed sha ≠ injected sha**, all uncensored. A live demoted block (post-demotion sample) was not observed → that half NOT MEASURABLE live. | FAIL |
| E7 | `lane_request` **247**, all `lane=decision` · `frontier_lane_request` **9** (e.g. 16:52:18Z `paths=explorer,verifier,skeptic,operator consult_kind=orientation`) · `pre_render_lane_request` **3** (16:27:35Z, 16:45:33Z, 17:33:05Z; `lane=uncensored seam=pre_render trigger=pre`, `ask_chars=0` 0 rows → every ask non-empty). | PASS |
| E8 | live: request rows carry no `context`/`slots` payload in the log line (0 of 247 `lane_request` rows) → **NOT MEASURABLE live**. HEAD: `tests/emit_schema` context-builder tests passed at 9743296 (not in the red list). | OPEN (live NOT MEASURABLE) |
| E9 | HEAD at 9743296: single `check()` (inject + render edge call the same `kernel/schema/fields.py check`); `test_m03_07_projection.py` passed. | PASS (HEAD) |
| E10 | HEAD: `tests/test_m03_12_frozen_ast_gate.py` 2 passed; kernel schema foundation tests passed. | PASS (HEAD) |
| E11 | HEAD: `test_m03_10_header_token.py::test_mixed_version_both_directions_accepted` + `::test_unknown_token_is_a_violation_never_a_drop` passed. Live: 0 unknown-token blocks in window. | PASS (HEAD) |

## Head suite at 9743296 (same 8 targets as M03-05R)

`PYTHONPATH=/opt/data/tmp/router/m03_05/pkg_r3 python -m pytest tests/emit_schema tests/kernel/test_m03_02_emit_schema_foundation.py tests/test_m03_12_frozen_ast_gate.py tests/delivery/test_m03_12_b8_reask_pin.py tests/decision_lane/test_m03_04_decision_limits.py tests/decision_lane/test_m03_04h_limits_producer.py tests/decision_lane/test_m03_09_goal_task.py tests/delivery/test_m03_04_render_take.py -q -p no:cacheprovider`
→ **7 failed, 96 passed in 113.07s** (at 62114e2 the same set was 100 passed; at f4f5a54 6 failed / 97 passed).

FAILED at 9743296:
- `tests/emit_schema/test_m03_05e_canary_defects.py::test_frontier_pre_row_carries_schema_token`
- `tests/emit_schema/test_m03_05e_canary_defects.py::test_frontier_consult_row_carries_schema_token`
- `tests/emit_schema/test_m03_05e_canary_defects.py::test_fork_note_emits_goal_task_none_and_validates_ok`
- `tests/emit_schema/test_v63410_mxe_post_seams.py::test_e5_triggers_gains_post_and_composer_validates`
- `tests/emit_schema/test_v63410_mxe_post_seams.py::test_e1_uncensored_post_row_from_the_real_transform` (new vs f4f5a54)
- `tests/emit_schema/test_v63411_f1_audit_union.py::test_p4_audit_origin_bytes_unchanged_lane_group_is_union`
- `tests/emit_schema/test_v6349_mx2_seam_rows.py::test_m3_frontier_mid_row`

None of the 7 is pinned in `tests/baseline_failures.txt` at 9743296 nor at 59d587b. Re-measured at tip 59d587b
(`tests/emit_schema` only): **7 failed, 64 passed in 74.22s** — same reds, so they are not a 9743296-only artefact.
Import provenance: `import hermes_router` under the measured env → `/opt/data/tmp/router/m03_05/pkg_r3/hermes_router/__init__.py` (wt_r3 @ 9743296).

## Overall

**NOT MET** — FAIL: E5, E6 (5 uncensored `emit_parity equal=0` of 193). OPEN: E1 per-agent coverage (4/11 agents
emitted; 7 silent; decision `contract` cell not separable), E4 stash ratio (no stash row in stream), E8 live context
payload (not in log rows). PASS: E1 cells (248/248 ok=1 + token), E2 zero-drop (84 named `NEEDS-REVIEW` pre_render
violations from one session), E3 (fields=7 = 0; 238/238 pair), E7, E9, E10, E11.
Head at 9743296: 7 failed / 96 passed, unpinned; the same 7 red at tip 59d587b.
