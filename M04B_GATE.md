# M04B-05 — gate M04B-01..04 at head 2244bf6 (four behavioural fixes)

reviewed_by: M04B-05 · verdict: PASS · verdict_sha_of_head: 2244bf64856d378543faaae93dce8c38e03596c1
unit: M04B-05 · head 2244bf6 (M04B-04) · worktree /opt/data/tmp/router/m04_01/hermes_router (detached 2244bf6, clean)
origin/remove-swap tip: 2244bf64856d378543faaae93dce8c38e03596c1 (git ls-remote, this gate) — head == tip
run logs: /opt/data/tmp/router/m04b05/{m01,m0203,m04,emitschema_all}.log

| item | method (code at head + command) | evidence path | verdict |
|---|---|---|---|
| M04B-01 gate 1 ask A→B rebases | `lanes/decision/lane.py::_goal_topic_same` (Jaccard 0.34 floor, <3 tokens keep) in `_goal_guard` drift branch → `goal_guard_action=rebased` + `_goal_write`; `test_genuine_topic_change_rebases_the_goal`, `test_topic_change_moves_the_stored_baseline` (ledger objective_sha==B), `test_live_shape_topic_change_rebases` | tests/decision_lane/test_goal_rebase_on_change.py:38,52,103 · m01.log | PASS |
| M04B-01 gate 2 ACK keeps goal | ACK/non-intent branch runs BEFORE the drift check (lane.py:3698-3712); `test_ack_retains_the_goal_instead_of_becoming_it` → goal_guard=persisted, objective unchanged | test_goal_rebase_on_change.py:90 · m01.log | PASS |
| M04B-01 gate 3 reword no rebase | `test_reworded_restatement_does_not_rebase` (action=task_advanced, stored sha==A), `test_short_continuation_does_not_rebase` | test_goal_rebase_on_change.py:63,78 · m01.log | PASS |
| M04B-01 gate 4 E3 green | probe at head: fields=10, DECISION.GOAL+DECISION.TASK present, ef.validate==[], header token EMIT-ENVELOPE/2, build_envelope delivery {schema_ok:1, violations:[]}; `test_m03_09_goal_task` green; emit_parity equal=1 pinned in test_m01b33_decision_midturn:212 | probe stdin (this session) · test_m03_09_goal_task.py:34 · test_m01b33_decision_midturn.py:212 · 8 passed 18.06s | PASS |
| M04B-02 handoff not an ask | `_COMPACTION_HANDOFF`/`_compaction_handoff` skip sites at head: session_last_user (25-row DESC scan), session_anchor `_clean` + session_context loop, handle_decision_v3 entry (`decision_suppressed reason=compaction_handoff`), `decision_midturn.sweep_turn_start` (`midturn_suppressed`), `knobs._extract_last_user_message` | lanes/decision/lane.py:1963-1980,2694-2719,3874,3945,6135 · decision_midturn.py:1010 · kernel/config/knobs.py:480-518 · m0203.log | PASS |
| M04B-03 carrier dedupe | `pipeline/emit/inject.py::_inject` sha8 pass after lane-order sort, before `_apply_cap`; first lane keeps label (decision > midturn); `_emit(... emit_inject_duplicate_block_dropped, sha8, lane, turn_id, call_ordinal)`; duplicate count on fresh carrier = 0 (2 tests) + different-blocks-still-land | pipeline/emit/inject.py:874-893 · tests/emit_schema/test_m04b03_dup_blocks.py · m0203.log | PASS |
| M04B-04 residual schema violations | carve-out `if cl == "uncensored": drop violations startswith("undeclared:")` (kernel/schema/envelope.py:263-274); fleet measured this gate: orchestrator lane=pre_render 228 rows = Artefact 80 / Repo 65 / Board 65 / Cleanup 18 (artefact's counts exact); FULFILL rows are lane=pre_render; decision lane still records undeclared (`test_decision_lane_still_records_undeclared_labels`) | kernel/schema/envelope.py:263 · tests/emit_schema/test_m04b04_pre_render_prose_labels.py · m04.log · fleet logs /opt/data/profiles/*/uncensored-router.log | PASS |

## Commands at head (verbatim tails)
```
m01   (goal_rebase_on_change, goal_from_ask, v6347_goal_task_fields, m03_09_goal_task,
       r78_goal_ledger_quantifier, m42_05_anti_cosplay, m42_07_quantifier_capture)
       44 passed in 25.44s   M01 rc=0
m0203 (m04b02_compaction_handoff, emit_schema/test_m04b03_dup_blocks)
       9 passed in 11.31s    M0203 rc=0
m04   (m04b04_pre_render_prose_labels, m03_07_projection, v700_envelope_schema,
       v63414_m01b25_pre_render_labels, test_m02_10_edge_ledger)
       24 passed in 12.24s   M04 rc=0   [G4: 8 passed — pin 8; ignore entries 35 / 7 contracts / ledger rows 40]
parity (test_m01b33_decision_midturn, m03_16_parity_idempotence)
       8 passed in 18.06s
tests/emit_schema (whole directory)  81 passed in 28.59s   rc=0
E3 probe: fields 10 ['TAKE','LIMITS','DIALS','DECISION.GOAL','DECISION.TASK','DECISION.OPTIONS',
          'DECISION.WEIGHTS','DECISION.CHOICE','DECISION.CONFIDENCE','DECISION.FRAME']
          validate []  header [DECISION READING | DECISION-LANE | PROVENANCE-LOGGED | EMIT-ENVELOPE/2]
          build_envelope schema_ok=1 violations=[] nfields=10
structure_check: 176 production modules, 181 map rows, 5 deleted, 0 unmapped; at_target 65/181 (35.9%);
          r8 51/165 (30.9%) — matches baseline 65/181
ci.sh: FAIL on one step only — knob-gate cannot run (/opt/hermes/.venv lacks pytest/pyyaml); env, not code
lint-imports: NOT RE-RUN — importlinter not installed in any venv on this host (m68-venv, /opt/hermes/.venv
          both ModuleNotFoundError); baseline 9 kept / 0 broken quoted, unverified here (E4)
```

## SHAPE (G-SHAPE-FINDING)
- M04B-01: SHAPE none — two module-private helpers `_goal_topic_tokens`/`_goal_topic_same` added in lanes/decision/lane.py; grep finds no other token-similarity/Jaccard helper in lanes/ kernel/ pipeline/.
- M04B-02: SHAPE parallel lanes/decision/lane.py::_compaction_handoff vs kernel/config/knobs.py::_is_compaction_handoff — the same 6-branch regex literal is written twice (lanes/decision/lane.py:2700-2707, kernel/config/knobs.py:480-487). Behaviour identical; drift risk if one marker list changes.
- M04B-03: SHAPE parallel pipeline/emit/inject.py::_inject sha8 pass vs pipeline/emit/inject.py::_build_envs (lane, sha8) map — both sites named; the carrier pass cannot reuse the (lane, sha8) key because it must catch the same bytes under two lanes.
- M04B-04: SHAPE none — 3-line filter in `build_envelope`; reuses raw_undeclared/project_block, no new helper.

## Hostile attacks (G-NEMESIS-GATE)
1. M04B-04 carve-out silence test: decision lane fed `▌**NEEDS-REVIEW.** x` still yields schema_ok=0 and `undeclared:NEEDS-REVIEW.` in violations (test_m04b04:92-101, passed) — the carve-out is lane-scoped, not global.
2. M04B-04 byte-preservation: pre_render prose labels are demoted into BODY with glyph stripped ("Artefact: /opt/data/tmp/x.md" present after build, `▌**Artefact**` absent, fields exclude the four labels) — record-only change, delivered bytes unchanged.
3. M04B-04 count honesty: orchestrator profile lane=pre_render emit_schema_violation = 228, labels exactly Artefact 80 / Repo 65 / Board 65 / Cleanup 18 — matches the artefact; FULFILL rows verified lane=pre_render.
4. M04B-01 threshold attack: reword pair gets task_advanced (baseline kept), live-shape pair gets rebased; empty derivation keeps goal; short continuation (<3 content tokens) never rebases.
5. M04B-02 fail-direction: handoff predicate excludes the row instead of substituting it; a session whose only user row is the handoff yields "" (no ask) rather than the handoff prose.
6. M04B-03 duplicate drop ordering: lane-order sort puts decision before midturn, so the kept env is the decision label; a genuinely different second block still lands (test_two_different_blocks_still_both_land passed).

## Findings (non-blocking, recorded)
- F1 (M04B-02): duplicated handoff regex in two modules (SHAPE parallel above) — recommend one home (kernel) imported by lane.py.
- F2 (M04B-04, disclosed open item, not hidden): lane=uncensored `required_missing:BODY` rows (74 fleet-wide; fixture session ids f1-p2/f1-p7/m113-unified-emit/...) are a different violation class, untouched by the carve-out. The artefact's NEEDS-REVIEW. claim is unverifiable — 0 such rows exist in the current fleet logs (FULFILL verified).
- F3 (M04B-01): the rebase writes the NEW objective but carries the OLD `baseline_ts` (baseline_ts=stored["baseline_ts"]), same as the pre-existing goal_closed branch; baseline_ts no longer marks when the current baseline was set.
- Base-reds named in the brief not counted; also red at head per coder artefacts (not chased): r76_session_anchor (2), m117_option_quality (1), r19_decision_lane_v3 (3).
