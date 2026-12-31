VERDICT GO — S5 spec + signed E14 per-function destination table, head 1b70761c54a9d72462f4eb224874e371f479a29f
signed by architect 2026-12-31 · verdict_sha_of_head 1b70761c54a9d72462f4eb224874e371f479a29f · reviewed_by pending-M04-07

# M04-07A — S5 spec: router_core split (E14 table), gate/orchestration + gate/registration seam split

unit M04-07A · owner architect=design · research_leg NONE · artefact /opt/data/tmp/router/M3_S5_SPEC.md
repo commit of record: docs/specs/S5-router-core-split.md + .workflow/M04-07A.md (+ .sha256) on origin/remove-swap

## 0. Measured at 1b70761 (this unit, quoted)

```
router_core.py 1686 L · gate/orchestration.py 5493 L · gate/registration.py 2346 L
router_core.py top-level defs/classes: 38 (37 def + 1 class RouteDecision)
lint-imports            : Contracts: 9 kept, 0 broken.
structure_check         : 172 production modules, 176 map rows, 4 deleted, 0 unmapped
                          at_target 61/176 (34.7%) · at_target r8 rows 47/160 (29.4%) — floor 25 · OK
G4 edge-ledger          : 8 passed — "direct upward edges 8 — pin 8; ignore entries 35 across 7 contracts; ledger rows 40"
8 M03 targets + r73 p2  : 115 passed in 168.33s (re-run by me at 1b70761 this unit)
decision_lane / delivery: NOT re-run by me in this 45-min unit — gate M04-06 measured at this same head
                          1b70761: `75 failed, 651 passed` (unique failure set == M04-02I gate list 76 ids,
                          0 new) and `9 failed, 846 passed, 1 skipped` (== baseline 9); logs
                          m04_06_dirlane.log / m04_06_delivery.log, quoted in .workflow/M3_S4b_REVIEW.md
test refs to router_core: 128 files (91 call router_core._test_reset) → the split MUST leave router_core.py
                          in place as a delegating shim, or 128 test files break in one commit
```
structure-map rows in play: `71 router_core.py → SPLIT per E9-E14 (S5 spec table) DELETE` ·
`127 gate/orchestration.py → harness/seam_*.py + pipeline/orchestrate.py (SPLIT at S5) ALIGN-LATER` ·
`128 gate/registration.py → harness/wiring.py (+ harness/hooks.py) DEDUPE` ·
`58 povs.py → lanes/frontier/povs.py` · `112 features/envelope/unified.py → pipeline/emit/request.py` ·
`166 lanes/registry.py → stays + FOLD of features/envelope/registry.py DEDUPE`.

## 1. E14 — router_core.py per-function destination table (38 of 38, no bucket rows)

Destination modules (4 new + the retained root shim). Rule per row: a row's destination is a module, never "the shim".

| destination | rows | why there |
|---|---|---|
| `pipeline/orchestrate.py` | 22 | the PRE body the seams call (dispatch + its classifier helpers + task-state recorders + swap-independent route decision) |
| `kernel/config/knobs.py` | 6 | config readers only; L0, needs no router import once E9 lands (`lanes/registry.py` registry data → `kernel/contracts/lane.py`) |
| `pipeline/route/pending.py` | 5 | the pending-swap store + frontier model resolution; called by pipeline `route_gate.py` and by harness seams |
| `lanes/frontier/consult.py` | 5 | frontier consult envelopes; co-located with `povs.py` (row 58) — the cross-layer envelope builder is injected as a port, see §4 E13 |
| `router_core.py` (shim, retained) | 0 | delegating shim over the 4 modules; 128 test files + every root importer keep the legacy path |

| line | object | kind | destination | first caller (outside router_core.py) | caller sites (prod, comments excluded) |
|---|---|---|---|---|---|
| 50 | `_obs_warn` | def | `pipeline/orchestrate.py` | (internal to router_core) | — |
| 60 | `_clean_opinion_tradeoff` | def | `pipeline/orchestrate.py` | (internal to router_core) | — |
| 79 | `_no_manual_trigger_pre` | def | `pipeline/orchestrate.py` | (internal to router_core) | — |
| 89 | `_declared_fork_pre` | def | `pipeline/orchestrate.py` | (internal to router_core) | — |
| 127 | `RouteDecision` | class | `pipeline/orchestrate.py` | anchor_exec.py | anchor_exec.py:3200, passes/dispatcher_pre.py:746 |
| 189 | `_note_stage_refusal` | def | `pipeline/orchestrate.py` | (internal to router_core) | — |
| 203 | `last_stage_refusal` | def | `pipeline/orchestrate.py` | (internal to router_core) | — |
| 222 | `task_id_for` | def | `pipeline/orchestrate.py` | completion_audit.py | completion_audit.py:949, passes/dispatcher_pre.py:71 |
| 230 | `task_state` | def | `pipeline/orchestrate.py` | (internal to router_core) | — |
| 240 | `record_provider_failure` | def | `pipeline/orchestrate.py` | passes/dispatcher_pre.py | passes/dispatcher_pre.py:115 |
| 267 | `record_tool_call` | def | `pipeline/orchestrate.py` | passes/dispatcher_pre.py | passes/dispatcher_pre.py:98 |
| 339 | `_normalize_call_sig` | def | `pipeline/orchestrate.py` | (internal to router_core) | — |
| 357 | `_classify_error_text` | def | `pipeline/orchestrate.py` | (internal to router_core) | — |
| 380 | `_novel_text` | def | `pipeline/orchestrate.py` | (internal to router_core) | — |
| 397 | `_int_knob` | def | `kernel/config/knobs.py` | (internal to router_core) | — |
| 407 | `aux_consult_min_interval` | def | `kernel/config/knobs.py` | (internal to router_core) | — |
| 446 | `_is_verify_class_exempt` | def | `pipeline/orchestrate.py` | (internal to router_core) | — |
| 466 | `_complexity_cfg` | def | `kernel/config/knobs.py` | anchor_exec.py | anchor_exec.py:1951, anchor_exec.py:2023, api/commands_runtime.py:330, completion_audit.py:218 |
| 486 | `_decision_cfg` | def | `kernel/config/knobs.py` | (internal to router_core) | — |
| 511 | `_complexity_level` | def | `kernel/config/knobs.py` | (internal to router_core) | — |
| 542 | `_lane_enabled` | def | `kernel/config/knobs.py` | lanes/registry.py | lanes/registry.py:65 |
| 585 | `_is_system_injected_turn` | def | `pipeline/orchestrate.py` | (internal to router_core) | — |
| 595 | `_prompt_injection_flag` | def | `pipeline/orchestrate.py` | (internal to router_core) | — |
| 604 | `_strip_injection_clause` | def | `pipeline/orchestrate.py` | (internal to router_core) | — |
| 615 | `dispatch` | def | `pipeline/orchestrate.py` | lanes/decision/lane.py | lanes/decision/lane.py:2800, passes/dispatcher_pre.py:712 |
| 1260 | `_primary_model` | def | `pipeline/route/pending.py` | passes/dispatcher_pre.py | passes/dispatcher_pre.py:750 |
| 1269 | `_consult_no_frontier_config` | def | `pipeline/route/pending.py` | (internal to router_core) | — |
| 1285 | `stage_model_swap` | def | `pipeline/route/pending.py` | passes/dispatcher_pre.py | passes/dispatcher_pre.py:587, passes/dispatcher_pre.py:754 |
| 1464 | `pending_model_swap` | def | `pipeline/route/pending.py` | anchor_exec.py | anchor_exec.py:2729, anchor_exec.py:2742, anchor_exec.py:6, reviews/r76-p2-u5-2026-10-27/probe_u5_byte_identity.py:30 |
| 1479 | `peek_pending_swap` | def | `pipeline/route/pending.py` | api/router_tools.py | api/router_tools.py:141, gate/orchestration.py:5002 |
| 1494 | `build_frontier_request` | def | `lanes/frontier/consult.py` | anchor_exec.py | anchor_exec.py:2906 |
| 1537 | `_frontier_pov_claims` | def | `lanes/frontier/consult.py` | (internal to router_core) | — |
| 1574 | `build_frontier_envelope` | def | `lanes/frontier/consult.py` | anchor_exec.py | anchor_exec.py:3207 |
| 1620 | `store_consult_result` | def | `lanes/frontier/consult.py` | anchor_exec.py | anchor_exec.py:3287, reviews/r76-p2-u5-2026-10-27/probe_u5_byte_identity.py:32, reviews/r76-p2-u5a-2026-10-27/probe_u5_byte_identity.py:32 |
| 1631 | `take_consult_result` | def | `lanes/frontier/consult.py` | (internal to router_core) | — |
| 1644 | `_test_reset` | def | `pipeline/orchestrate.py` | (internal to router_core) | — |
| 1656 | `_route_independence_armed` | def | `pipeline/orchestrate.py` | (internal to router_core) | — |
| 1670 | `_note_route_independence` | def | `pipeline/orchestrate.py` | (internal to router_core) | — |

### 1.1 Module-level state that moves with its owner (12 `Assign` nodes, lines 47-572)

| line | name | destination | note |
|---|---|---|---|
| 47 | `logger` | all 4 (per-module) | each destination defines its own `logging.getLogger(__name__)` |
| 104-113 | `LANE_UNCENSORED/COMPLEXITY/DECISION`, `MODE_FLASH_DIRECT/PLAN/CONSULT/DECISION_SCORE`, `VALID_MODES` | `pipeline/orchestrate.py` | carriers of RouteDecision; the shim re-exports them (tests read `router_core.LANE_*`, 29+18+6 refs) |
| 152 | `_LOCK` | `pipeline/orchestrate.py` | guards `_TASK_STATE` |
| 157 | `_TASK_STATE_MAX` | `pipeline/orchestrate.py` | |
| 164 | `_PENDING_SWAP_LOCK` | `pipeline/route/pending.py` | guards `_PENDING_SWAP` / `_SWAP_DONE` |
| 177-178 | `_SWAP_DONE_TTL`, `_SWAP_DONE_MAX` | `pipeline/route/pending.py` | |
| 219 | `_CONSULT_RESULTS_MAX` | `lanes/frontier/consult.py` | |
| 427 / 429 / 440 | `_VERIFY_CLASS_MAX_CHARS`, `_VERIFY_IMPERATIVE_RE`, `_VERIFY_ANALYSIS_DIMS_RE` | `pipeline/orchestrate.py` | read by `_is_verify_class_exempt` |
| 572 | `_SYSTEM_INJECTED_PREFIXES` | `pipeline/orchestrate.py` | read by `_is_system_injected_turn` |

### 1.2 Two test hooks added by the split (named, not implicit)

`_test_reset` (1644) resets state that now lives in two modules. Ruling: `pipeline/orchestrate.py::_test_reset`
keeps the name and calls `pipeline.route.pending.reset_for_tests()` and `lanes.frontier.consult.reset_for_tests()`;
the shim re-exports `_test_reset`, so all 91 test call sites stay byte-identical. Two new functions, both
added in the commit that moves their state.

### 1.3 E9-E12/E14 edge closures the table implements

- E9 `router_core → lanes.registry` (`:44-45`) closes when registry data lands in `kernel/contracts/lane.py`;
  only `_lane_enabled` reads `_contract_kind` / `_lane_id_for_value`, so its row is the one that waits.
- E10 `router_core → passes` is ONE line today: `:1664` inside `_route_independence_armed`
  (`from .passes import dispatcher_pre as _pre`). The row moves to `pipeline/orchestrate.py` and the call
  becomes the `SeamContext` port (`kernel/contracts/ports.py`), passed down from the harness.
- E11 `router_core → route_gate` is one function-local import (`:807`, `_pkg_fn`) inside `dispatch`;
  after the move both live in pipeline → intra-layer, allowed, no contract change.
- E12 `router_core → frames` is two function-local imports (`:599` `flag_prompt_injection`,
  `:610` `strip_injection_clause`) inside `_prompt_injection_flag` / `_strip_injection_clause`; the frame
  text goes to `prompts/frames.py` (data layer), pipeline → prompts is downward → allowed.
- E14 (this table) closes the file: after step 3 no row has router_core as its home.

## 2. gate/orchestration.py — seam split (5493 L, 66 top-level defs at 1b70761)

Measured shape: 4 hook entry points, 22 knob wrappers, 18 other bodies, 12 module-level `Assign` nodes.

| seam module (harness/) | entry point (line) | body module | takes |
|---|---|---|---|
| `harness/seam_llm_request.py` | `on_llm_request` (339, 900 L to 1239) | `pipeline/orchestrate.py::pre_body` | the whole PRE body; helpers reached today: `_canonical_ingress_ask`, `_in_tool_loop`, `_note_contract_delivered`, `claim_reason_for` |
| `harness/seam_llm_output.py` | `on_transform_llm_output` (1667, 3274 L to 4940) | `pipeline/orchestrate.py::post_body` | the whole POST body; helpers reached today: `_attempt_tailored_reask`, `_banner_turn_snapshot`, `_contract_delivery_state`, `_note_decl_strip`, `_report_original_delivery`, `_reset_declaration_state`, `_route_intent_of`, `_route_precondition_ok` (plus `_resolve_midturn_capture_failure` via `_hub()`) |
| `harness/seam_llm_execution.py` | `on_llm_execution` (4941, 499 L to 5439) | `pipeline/orchestrate.py::execution_body` | the middleware body (consumes `router_core.pending_model_swap` → `pipeline.route.pending`) |
| `harness/seam_terminal_output.py` | `on_transform_terminal_output` (5440, 54 L to 5493) | `pipeline/orchestrate.py::terminal_body` | the terminal body |
| `harness/seam_tool_call.py`, `harness/seam_turn_close.py` | (no hook in this file at 1b70761 — `post_tool_call` / `post_llm_call` are declared in plugin.yaml and today resolve through the hub `_tap_*` / `turn_close`) | `pipeline/orchestrate.py` | created in the step that moves `gate/turn_close.py`; do not create empty modules earlier |

- The 22 knob wrappers (`_cfg`, `_enabled`, `_dry_run`, `_persona_system_prompt`, `_classification_cfg`,
  `_flinch_reason_gate`, `_pre_patterns`, `_post_patterns`, `_match_threshold`, `_doctrine_verdict_enabled`,
  `_aux_classify_enabled`, `_aux_mode`, `_pending_ttl`, `thread_digest_chars`, `thread_digest_asks`,
  `render_max_chars`, `cap_render`, `_substance_frame`, `_extract_last_user_message`,
  `_extract_text_from_message`, `_replace_last_user_message`, `_session_id_from_context`) become
  `kernel/config/knobs.py` reads FIRST (proposal §2.4) and keep their names; the shim keeps re-exporting
  them for one milestone. They are the reason the file opens with ~310 lines of `_hub()._dispatcher_knobs.*`
  indirection — that indirection is deleted, not moved.
- `_hub()` (28) is the split's blocker: every remaining helper is resolved through it (`_hub().<name>`),
  so static reach under-counts (measured: `on_llm_request` reaches 5, `on_llm_output` 10, the other two 1,
  and 48 defs are unreached because the caller is `_hub().x(...)`). Attribution rule for the coder:
  a helper goes to the body module; a helper called by ≥2 bodies stays in `pipeline/orchestrate.py`;
  the assignment is confirmed by replacing `_hub().x` with a direct module-local call and letting the
  suite + `lint-imports` speak.
- Move order (mandatory): (1) knobs → `kernel/config/knobs.py`; (2) the `_hub()` seam → a `SeamContext`
  port (`kernel/contracts/ports.py`); (3) the four `on_*` bodies split; (4) create the two empty-body
  seams only when `gate/turn_close.py` moves. A seam module lands only after the port it consumes exists.

## 3. gate/registration.py — harness/{wiring,hooks}.py boundary (2346 L, 40 top-level defs)

| destination | takes | why at 1b70761 |
|---|---|---|
| `harness/wiring.py` | `register` (2219), `hub_getattr` (2205), `install_legacy_aliases` (30), `_wire_shown_sha_port` (1508, called at module level 2346), `reset_decided_for_tests` (2047) | the composition side: what the hub asks for at load time and the port wiring |
| `harness/hooks.py` | the 21 delivery/decision bodies currently hung off the `on_transform_llm_output_guarded` chain: `on_transform_llm_output_guarded` (256), `_sanitize_delivery` (133), `_decision_failure_marker`, `_fallback_after_decision_error`, `_build_facts` (1133), `_decide` (1240), `_consult_gate` (1249), `_attach_element_citation` (1278), `_receipt_block`/`_receipt_row`/`_attach_work_receipt` (1338-1386), `_lane_display_material` (1485), `_lane_section_text` (1524), `_render_display_row` (1607), `_lane_display_pick` (1678), `_lane_display_row` (1783), `_lane_display_for` (1808), `_render_display_for` (1819), `last_mile_declaration_strip` (1847), `_delivered_bytes` (1875), `_delivered_origin` (1949), `_force_main_row` (1991), `_decision_key`/`_mark_decided`/`decision_logged`/`_log_decision` (2012-2055), `decide_skipped_turn` (2084), `_ask_for` (1062), `_m5306_default_route` (1062), `_route_class_of` (1093), `_att_type_of` (1110), `_fmt_size` (1330), `_drop_residual_marker_lines` (100) | the hook-time body: everything evaluated per delivery, none of it needed at load |
| stays in `gate/registration.py` (until the shim retires) | a 3-line `_sys.modules` alias, the M04-02H pattern | `__init__` imports `registration`; the shim keeps `importlib` consumers working |

- E8 (registration → 6 `api/*` at `:39`) is NOT closed by this split: the boundary above only relocates
  code. E8's inversion is the composition root — `__init__.py` imports `harness.wiring`, then imports
  `surfaces`, which calls `register_surface(...)` at import. Boundary ruling: harness must never import
  `surfaces`; the `api.router_tools` edge from `passes/dispatcher_pre.py:36` is the same inversion.

## 4. Contract consequences, per step

- No new `.importlinter` contract is added by the router_core table itself. Two are added by S5 as a whole
  (proposal §2.1): `harness-no-upward` (harness must not import surfaces) and the per-boundary `forbidden`
  contract with `allow_indirect_imports = False`.
- Ignores that RETIRE when their edge dies: `C16`, `C17`, `C18` on `core-purity` (the late-bound
  `kernel/schema/*` → `frames` / `povs` / `unc_template` imports) fall due when `prompts/frames.py`,
  `lanes/frontier/povs.py` and the unc lane's template land; `C21-C25` on `pipeline-no-upward` retire when
  `features/banners` + `lanes/registry` land in their r8 homes (measured: 35 ignore entries / 7 contracts
  at 1b70761). None of them is caused or consumed by this table.
- Ignores that are ADDED: any core → kernel edge is still governed by `core-purity`; the moved modules add
  none (`knobs.py` is kernel → kernel/contracts = same layer). New pipeline → kernel edges are downward
  and need no ignore. `lanes/frontier/consult.py` must NOT import `features.envelope.unified` (lanes must
  not import features, contract `lanes-no-upward`, no ignore exists): the unified builder is injected as a
  port, and `features/envelope/unified.py` lands at its r8 destination `pipeline/emit/request.py` (row 112).
- `DIRECT_UPWARD_EDGE_PIN`: stays 8 for the whole S5 unless a step adds a ladder-contract ignore. The
  router_core table adds none. Gate prints the pin every step.
- Rows owed in the SAME commit as each move: delete the old row's target or annotate it `SPLIT (shim)`,
  add one row per NEW destination module (`pipeline/orchestrate.py`, `kernel/config/knobs.py`,
  `pipeline/route/pending.py`, `lanes/frontier/consult.py`, `harness/seam_*.py`, `harness/wiring.py`,
  `harness/hooks.py`), add a ledger row only if an ignore is added, run `docs/module-map.md` regeneration.

## 5. Commit plan (one commit per step; lint-imports green in each)

| step | unit | content | exit signal |
|---|---|---|---|
| 1 | M04-07B | E9: `lanes/registry.py` registry data → `kernel/contracts/lane.py` (data only; `lanes/registry.py` stays as a re-export) | lint 9/0; registry identity test; structure_check at_target ≥ 61 |
| 2 | M04-07C | `kernel/config/knobs.py`: the 6 router_core config rows + the 22 orchestration knob wrappers (a wrapper is moved only when no `_hub()` call remains) | lint 9/0; structure_check; G4 8 |
| 3 | M04-07D | `pipeline/orchestrate.py` (22 rows) + `router_core.py` → shim; row 71 annotated | 128 test refs still green; 115-test set green |
| 4 | M04-07E | `pipeline/route/pending.py` (5 rows) + `lanes/frontier/consult.py` (5 rows) + the `EnvelopeBuild` port | lint 9/0 (no `lanes → features` edge); row 58/112 rows |
| 5 | M04-07F | `gate/orchestration.py` → 4 seam modules + 4 `pipeline/orchestrate.py` bodies; `_hub()` seam → `SeamContext` port; `harness-no-upward` contract | `contracts 10 kept, 0 broken`; pin unchanged 8 |
| 6 | M04-07G | `gate/registration.py` → `harness/wiring.py` + `harness/hooks.py`; composition root in `__init__.py` (E8) | `lint-imports` green; `api/*` edge gone from harness |
| 7 | M04-07H | retire the 3 shims + dead ignores + regenerate module-map + edge-ledger cleanup | structure_check at_target ≥ 70; pin 8 |

Gate M04-07 (stage S5) accepts the stage on the exit of step 6 with step 7 as a follow-up unit; any commit
that leaves lint red or the 115-test set green-but-fewer is a FIX-FIRST, not a stage boundary.

## 6. Acceptance baseline at 1b70761 (what a gate must re-measure, not carry)

`lint-imports 9 kept / 0 broken` · `structure_check OK, 172 prod / 176 rows / 4 deleted / 0 unmapped,
at_target 61/176 (34.7%), r8 47/160` · `G4 8 passed, pin 8, 35 ignore entries / 7 contracts / 40 ledger rows` ·
`8 M03 targets + r73 p2 115 passed` (own run) · `decision_lane 75 failed / 651 passed, unique set ==
M04-02I 76 ids, 0 new` and `tests/delivery 9 failed / 846 passed / 1 skipped == baseline 9` (gate M04-06 at
this head; not re-run inside this unit's cap).

## 7. Ruling

GO. The E14 table above is the signed precondition for M04-07 (coder S5) and is row-complete: 38 of 38
top-level objects, each to one module, plus the 12 module-level state bindings and the two test hooks.
No further architect leg is needed before the coder starts step 1; the gate M04-07 owns the per-step
re-measure. Open (non-blocking): step 4's `EnvelopeBuild` port signature is the coder's to fix at step 4
and the architect reviews the shape in the M04-07 gate; if a helper turns out to be called by two bodies
the shipping rule is "stays in `pipeline/orchestrate.py`" (§2).
