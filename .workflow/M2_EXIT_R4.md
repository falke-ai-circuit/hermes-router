# M2_EXIT_R4 — EMIT-SCHEMA-2 §12 E1–E11 re-measured on the deployed v6.35.3 fleet

unit: M03-19 · owner: analyst=verify · research_leg: NONE
head measured: dbdcef9 (v6.35.3 cut; deployed tree identical to dbdcef9)
base: /opt/data/tmp/router/M2_EXIT_R3.md (M03-15, v6.35.2)
worktree: /opt/data/tmp/router/m03_19/run/hermes_router (copy of dbdcef9; parent holds no other hermes_router checkout) ·
PYTHONPATH=/opt/data/tmp/router/m03_19/run · interpreter /opt/data/tmp/router/m0210/venv/bin/python (pytest 9.2.0)
read-only: no repo source file written; only this artefact, the close record and the commit.
reviewed_by: pending-M03-06 · verdict: NOT MET · verdict_sha_of_head: dbdcef9

## Fleet on disk (confirmed, 11/11 profiles)

`plugin.yaml` = **6.35.3** ×11 · `kernel/` present ×11 · `pipeline/` present ×11 · `.py` count 190 ×11 · plugin.yaml mtime all
`2026-12-29 22:15:43Z`. sha compare deployed vs git dbdcef9 (190 files): only-deployed 0, only-head 0, content differ 0.

## Window

`2026-12-29T22:35:50Z → 2026-12-30T00:05:50Z` (90 min). Read at `2026-12-30T00:15:13Z` → **a full 90 min was available**
(the window end lies 9m23s before the read).
Start = M03-18 record `M03_FLEET_ROLLOUT_R4.md:62-65` (deploy 22:26:29→22:26:51Z, 10 gateways 22:27:49–22:27:50Z, operative
22:35:50Z = LAST). Observed `ps` start times: 11 gateway processes 22:28:06Z → 22:43:19Z (shadow latest) — the in-window
span 22:35:50–22:43:19 carries **1,557 rows and 0 ok=0** `lane_block_schema` rows, so no failed row is lost by the
record's start. **8,530 rows · 9 profiles emitted**: orchestrator 3287 · coder 2954 · architect 473 · researcher 444 ·
operative 376 · shadow 330 · reviewer 224 · valmet 224 · analyst 218. Silent in window: conductor, evol (0 rows).

## §12 E1–E11

| row | measured on the v6.35.3 window | verdict |
|---|---|---|
| E1 | `lane_block_schema` **400 rows / 11 cells**, ok=1 **400**, ok=0 **0**, `schema=EMIT-ENVELOPE/2` **400/400**. Cells (n, ok1, tok): audit/llm_execution 11 (11,11) · audit/llm_request 25 (25,25) · audit/post 11 (11,11) · decision/llm_execution 46 (46,46) · decision/llm_request 163 (163,163) · frontier/llm_execution 28 (28,28) · frontier/llm_request 11 (11,11) · midturn/llm_execution 88 (88,88) · pre_render/llm_execution 4 (4,4) · pre_render/llm_request 9 (9,9) · uncensored/post 4 (4,4). Capture store (same window): audit 39 · decision 163 · frontier 33 · midturn 88 · pre_render 13 · uncensored 4 = **340 blocks**. Cell criterion PASS; **per-agent coverage OPEN**: 9/11 agents emitted, conductor + evol silent. | PASS (cells) / OPEN (2 agents) |
| E2 | `emit_inject_failed` **0** · `undeclared_field` **0** · `emit_schema_error` **0** · `emit_schema_violation` **99**, all `lane=pre_render label=BASE`, one session `api_1798585992_a110b678` (e.g. `2026-12-29T23:15:39Z PRE event_detail=emit_schema_violation lane=pre_render label=BASE seam=llm_request turn_id=1 session_id=api_1798585992_a110b678`). `schema_version:` label 0 rows → that variant NOT MEASURABLE (no unknown-token block in window). | PASS (zero-drop, violations named); schema_version NOT MEASURABLE |
| E3 | decision rows **209**: `fields=7` **0** · fields=10 162 · fields=13 25 · fields=12 21 · fields=11 1 · token 209/209. Capture store: **163 decision blocks, 163 token, 163 `DECISION.GOAL`+`DECISION.TASK` pair, 0 without**. `decision_goal_task` rows 130: `goal_basis/task_basis` = none/none 124 · anchor/model 4 · model/model 2. | PASS |
| E4 | audit POST delivery rows **11**, all `ok=1`, all token (`audit/post` cell); capture audit blocks 39 (incl. PRE). Stash→delivery ratio **NOT MEASURABLE**: 0 rows containing `stash` in the window's log stream (no denominator). | OPEN (rows ok=1; ratio unmeasurable) |
| E5 | `emit_parity` **254 rows, equal=1 254, equal=0 0**. By lane: decision 176 · audit 36 · frontier 29 · **uncensored 13** — the v6.35.2 equal=0 class (5 uncensored rows) is 0 in this window. | PASS |
| E6 | same rows as E5: projection parity 254/254 equal=1. Live demoted block (post-demotion sample) not observed → that half NOT MEASURABLE live. | PASS |
| E7 | `lane_request` **259**, all `lane=decision` · `frontier_lane_request` **18** · `pre_render_lane_request` **5** (e.g. 23:15:13Z `ask_chars=4968`, 23:15:38Z `ask_chars=3145`; no `ask_chars=0`). | PASS |
| E8 | live: 0 of 259 `lane_request` rows carry a `context`/`slots` payload (grep `context\|slots` = 0) → **NOT MEASURABLE live**. HEAD: `tests/emit_schema` context-builder tests passed at dbdcef9 (in the 107 passed). | OPEN (live NOT MEASURABLE) |
| E9 | HEAD at dbdcef9: one `check()` (inject + render edge call `kernel/schema/fields.py check`); `test_m03_07_projection.py` passed. | PASS (HEAD) |
| E10 | HEAD: `tests/test_m03_12_frozen_ast_gate.py` 2 passed; kernel schema foundation tests passed. | PASS (HEAD) |
| E11 | HEAD: `test_m03_10_header_token.py::test_mixed_version_both_directions_accepted` + `::test_unknown_token_is_a_violation_never_a_drop` passed. Live: 0 unknown-token blocks (see E2). | PASS (HEAD) |

## Head suite at dbdcef9 (same 8 targets as M03-05R)

`cd /opt/data/tmp/router/m03_19/run/hermes_router; PYTHONPATH=/opt/data/tmp/router/m03_19/run python -m pytest tests/emit_schema tests/kernel/test_m03_02_emit_schema_foundation.py tests/test_m03_12_frozen_ast_gate.py tests/delivery/test_m03_12_b8_reask_pin.py tests/decision_lane/test_m03_04_decision_limits.py tests/decision_lane/test_m03_04h_limits_producer.py tests/decision_lane/test_m03_09_goal_task.py tests/delivery/test_m03_04_render_take.py -q -p no:cacheprovider`
→ **107 passed in 104.08s** (0 failed). Import provenance: `import hermes_router` →
`/opt/data/tmp/router/m03_19/run/hermes_router/__init__.py` (real directory named `hermes_router`, parent holds no other checkout).
The M03-15 "7 failed / 96 passed" line was an import-shadow artefact (M03-17 47eaf3b); corrected here: 0 failed on the
deployed cut. The conftest guard fired on a symlinked PYTHONPATH entry during setup of this measure
(`ERROR: hermes_router import provenance: …/pkg/hermes_router/__init__.py != …/tree/__init__.py`) — the run above uses a
real directory and the guard passes.

## Overall

**NOT MET** — no FAIL row on the v6.35.3 window; OPEN: E1 per-agent coverage (conductor, evol silent), E4 stash ratio
(no stash row in stream), E8 live context payload (not in log rows). PASS: E1 cells (400/400 ok=1 + token), E2 zero-drop
(99 named `BASE` pre_render violations, one session), E3 (fields=7 = 0; 163/163 pair), E5, E6, E7, E9, E10, E11.
Head at dbdcef9: 107 passed / 0 failed on the same 8 targets.
