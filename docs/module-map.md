# Module map (measured at 80c580f, M108; rows for emit_fields, decision_midturn, pre_render and registration refreshed at af170cd, M115; kernel/schema rows for fields/envelope added by M02B-03 S2a; kernel/contracts/ports.py added by M02B-05 S2b; kernel/state/skills_index.py added by M02B-07 D1; kernel/state/tools_index.py added by M02B-09 D2; kernel/contracts/lane.py added by M04-07B S5 step 1; kernel/config/knobs.py added by M04-07C S5 step 2, _complexity_level added by M04-07CN step 2b; the 22 dispatcher knob readers moved into knobs.py by M04-07FA, passes/dispatcher_knobs.py deleted; 46 hub-seam ports added to kernel/contracts/ports.py by M04-07FB, adapters wired in harness/wiring._wire_hub_ports; harness/seam_llm_request.py + pipeline/orchestrate.py::pre_body added by M04-07FC S5 step 5c; harness/seam_llm_output.py + post_body added by M04-07FD S5 step 5d; harness/seam_llm_execution.py + harness/seam_terminal_output.py + pipeline/orchestrate.py::{execution_body,terminal_body} added by M04-07FE S5 step 5e; gate/registration.py split into harness/wiring.py + harness/hooks.py (gate/registration.py now a sys.modules shim) and the composition root moved into hermes_router/__init__.py by M04-07G S5 step 6; M04-07H S5 step 7: gate/orchestration.py + router_core.py retired to import-path shims, gate/registration.py deleted (path = sys.modules alias to harness/hooks.py in __init__.py, install_legacy_aliases moved there), six E8 gate-no-api ignores burned, _decision_wait_before_consume/_recover_orphan_anchor_swap/take_decl_strip moved to pipeline/orchestrate.py); M04-08B: display level `envelope` emits the RENDER EMIT (frame.render_emit / `EMIT-RENDER/1` — the frontier lane's ACTUAL answer, paired by route_id/turn_id with the EMIT-ENVELOPE/2 object) beside the ENVELOPE EMIT; frame.py, anchor_exec.py, harness/hooks.py, lanes/frontier/consult.py rows refreshed); M04-09 S6: rows for pipeline/deliver.py (from core/delivery_decision.py), lanes/registry.py, pre_render.py, debug_banner.py, unc_tools.py and the gate/registration._wire_* paths re-pointed to their S5 owners

Every non-test module in the repository, with size/AST columns generated from
the tree and a one-sentence responsibility verified against the code. The
architecture overview is `docs/architecture.md`; mechanism explanations are
`docs/mechanisms.md`.

Numbers below are measured at `80c580f` (M108). Reproduce the size/AST columns
with this command from the repo root:

```bash
python3 - <<'PY'
import ast, glob, os
files = sorted(p for pkg in ("core","features","passes","gate","api","lanes","kernel")
               for p in glob.glob(f"{pkg}/**/*.py", recursive=True)
               if "__pycache__" not in p)
for p in files:
    src = open(p, encoding="utf-8").read()
    t = ast.parse(src)
    fns = sum(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) for n in t.body)
    cls = sum(isinstance(n, ast.ClassDef) for n in t.body)
    print(f"{p}\t{os.path.getsize(p)/1024:.1f}\t{src.count(chr(10))+1}\t{fns}\t{cls}")
PY
```

(Add the root-tier files by name to the `files` list; the command above covers
the six packages.)

## Packages

### `core/` — L0 facilities (no upward imports)

| Path | KB | Lines | Fns/Cls | Responsibility |
|---|---:|---:|---:|---|
| `core/config_access.py` | shim (5 L) | sys.modules alias shim for `kernel/config/access.py` (M04-01R option B). |
| `core/schema.py` | 25.2 | 501 | 5/1 | Typed `Key` inventory (`SCHEMA`) — single source of truth for declared config paths, types, defaults, aliases. |
| `pipeline/deliver.py` | 60.1 | 1205 | 18/2 | M04-03 S4: moved from core/delivery_decision.py (no root shim; importers path-updated). Closed delivery-decision table (`decide:885`) with D2/D3/D4/D6 arms; the D5 replace arm is deleted (`:30`). |
| `core/telemetry.py` | 14.0 | 365 | 19/0 | Route log (`log_route`), `isolate()` gate wrapper, seam probe (`seam_probe_register/fire/maybe_advance`). |
| `core/state.py` | 35.0 | 882 | 50/0 | In-process state: pending-render map, counters, sidecars, `state.db` access. |
| `core/phantom_writes.py` | 72.3 | 1645 | 42/6 | Strips/rewrites unexecuted write claims in delivered bodies (`apply_guard`). |
| `core/usage_ledger.py` | 17.4 | 390 | 11/0 | Token/spend ledger (`record_tokens` -> `hermes-router-tokens.jsonl`), cost estimation and aggregation. |
| `core/decisions.py` | 18.7 | 453 | 13/0 | Decision-record writer (`hermes-router-decisions.jsonl`). |
| `core/canonical.py` | 27.8 | 642 | 20/1 | Canonical row formatting for ledgers/artefacts. |
| `core/turn_provenance.py` | 45.4 | 1012 | 27/1 | Per-turn provenance row assembly. |
| `core/delivery_integrity.py` | 24.3 | 605 | 18/1 | Delivery-edge integrity: marker scrub, render-section strip, banner-line regex. |
| `core/lane_payload.py` | 8.4 | 210 | 5/0 | Lane payload helpers. |
| `core/aux_endpoint.py` | 9.2 | 221 | 7/0 | Auxiliary endpoint resolution. |
| `core/budgets.py` | 2.4 | 55 | 2/0 | Budget profiles and central `max_tokens` clamp. |
| `core/canonical.py`, `core/endpoint_authority.py`, `core/provider_derivation.py`, `core/shim_identity.py`, `core/session_store.py`, `core/patchpoints.py` | 0.9–27.8 | 21–642 | see command | Endpoint authority, provider derivation, shim identity, message-history access, the one legal monkeypatch surface. |

Note: `core/patchpoints.py` is the one legal monkeypatch surface; `core/session_store.py` exposes message-history access (68 lines).

### `features/` — L1 pure domain logic

| Path | KB | Lines | Fns/Cls | Responsibility |
|---|---:|---:|---:|---|
| `features/banners/frame.py` | 12.1 | 291 | 10/0 | The one emit frame: `FRAME_BAR = "> "` first byte of every line, `header_line`, `lane_block`, `envelope_object`; `emit("envelope")` renders the operator-only `EMIT-ENVELOPE/2` object plus (M04-08B) the RENDER EMIT `render_emit` (`EMIT-RENDER/1`) — the lane's ACTUAL answer, paired with the envelope object by route_id/turn_id. |
| `features/banners/turn_record.py` | 45.7 | 1093 | 38/0 | Banner record/compose; `_render_cells:760` is the only banner-text producer, `compose_line:910`, `lane_banner_line:889`. |
| `features/banners/lifecycle.py` | 39.4 | 801 | 5/2 | BannerLifecycle park/consume and the delivery chokepoint. |
| `features/banners/kinds.py` | 2.9 | 78 | 2/2 | Registered BannerKind data rows. |
| `features/banners/render.py` | 2.7 | 72 | 3/0 | Render-block helpers. |
| `features/detection/domain_gate.py` | 64.7 | 1301 | 21/0 | Synchronous domain-gate cue layer. |
| `features/detection/intent_judge.py` | 31.3 | 724 | 30/0 | Intent-level judgement. |
| `features/detection/semantic_judge.py` | 31.7 | 701 | 18/0 | Stage-2 semantic judge (aux model). |
| `features/detection/attestation.py` | 26.2 | 596 | 15/0 | Attestation markers and checks. |
| `features/detection/deferred_intent.py` | 18.3 | 444 | 17/0 | Deferred-intent state. |
| `features/detection/softening.py` | 4.1 | 99 | 2/0 | Softening detection (routes like denial, M53-41). |
| `features/detection/declaration.py` | 16.0 | 370 | 8/0 | Declared-refusal/decline parsing. |
| `features/detection/denial_class.py` | 17.5 | 375 | 5/0 | Denial classification. |
| `features/detection/rule_table.py` | 13.6 | 306 | 5/0 | Rule table data/compiler. |
| `features/detection/structural.py` | 30.4 | 603 | 7/0 | Structural refusal-shape detection. |
| `features/detection/normalise.py` | 1.7 | 40 | 2/0 | Text normalisation helpers. |
| `features/envelope/unified.py` | 25.8 | 639 | 23/0 | Unified envelope (`lane-request/1`, `lane-assimilation/1`), deterministic truncation, never raises. |
| `features/envelope/registry.py` | 8.8 | 226 | 3/2 | Closed envelope kind/extra vocabulary. |
| `features/patterns/engine.py` | 4.6 | 117 | 4/0 | Pattern-pack compiler + matcher; packs live in `features/patterns/packs/*.json`. |

### `kernel/` — L0 schema pack (imports nothing from the router)

| Path | KB | Lines | Fns/Cls | Responsibility |
|---|---:|---:|---:|---|
| `kernel/schema/declaration.py` | 2.0 | 46 | 0/2 | M03-02 declaration types: `FieldSpec` (one emit-table row) and `LaneDeclaration` (per-lane fields, body, aliases, inputs, compose). DATA only. |
| `kernel/schema/declarations.py` | 7.0 | 180 | 2/0 | M03-02 frozen lane/field DATA (§4.7): SCHEMA tokens, `EMIT_LANE_ORDER`, `EMIT_LANE_COMPOSE`, `SHARED_FIELDS`, `LANE_FIELDS`, per-lane `FIELD_ALIASES`, `REQUIRED_BY_LANE`, §5 `LANE_INPUTS`; all module-level literals. |
| `kernel/schema/context.py` | 2.5 | 66 | 0/0 | M03-02 context table + caps (§3): 9 leaf slots over 7 top keys, char caps (400/400/1500/900/4000/1200/1200/80/4000) and name caps (40, 60); builder is M03-08. |
| `kernel/schema/fields.py` | 27.8 | 646 | 12/0 | EMIT-FIELDS/2 field schema (moved from features/banners/emit_fields.py, M02B-03 S2a): `normalise()`, `validate()`, the one builder `compose()` + `strip_envelope()`. |
| `kernel/schema/envelope.py` | 12.6 | 329 | 18/0 | EMIT-ENVELOPE/1: one envelope for shown + injected blocks (moved from features/banners/emit_envelope.py, M02B-03 S2a); `EMIT_LANE_ORDER`, `build_lane`, `render_envelope`, adapter registry `register_lane_adapter` / `registered_lanes` (unknown lane raises). |
| `kernel/config/access.py` | 43.9 | 1071 | 38/2 | Live config reads against `SCHEMA`; the one adapter allowed to import `hermes_cli`, telemetry row on unknown/missing key (moved from core/config_access.py by M04-01R option B). |
| `kernel/contracts/persona_card.py` | 47.9 | 1191 | 31/0 | Persona-card loading/caching (moved from persona_card.py, M04-01D); root path is a delegating shim. |
| `kernel/contracts/instinct_frame.py` | 9.4 | 235 | 0/0 | Instinct-frame reader (moved from instinct_frame.py, M04-01D, row 45); root path is a delegating shim. |
| `kernel/config/knobs.py` | 21.7 | 536 | 34/0 | Config-only knob readers: `_int_knob`, `aux_consult_min_interval`, `_complexity_cfg`, `_decision_cfg`, `_lane_enabled`, `_complexity_level` (M04-07C step 2 + M04-07CN step 2b, moved from router_core.py) and the 22 dispatcher knob readers moved out of `passes/dispatcher_knobs.py` by M04-07FA (step 5a): `_cfg`, `_classification_cfg`, `_enabled`, `_dry_run`, `_flinch_reason_gate`, `_pre_patterns`, `_post_patterns`, `_match_threshold`, `_doctrine_verdict_enabled`, `_aux_classify_enabled`, `_aux_mode`, `_pending_ttl`, `thread_digest_chars`, `thread_digest_asks`, `render_max_chars`, `cap_render`, `_substance_frame`, `_persona_system_prompt`, `_extract_last_user_message`, `_extract_text_from_message`, `_replace_last_user_message`, `_session_id_from_context`. Root modules/constants are INJECTED via `set_complexity_level_sources` + `set_knob_sources` (config section, pre-pattern default, `PersonaCardSource`, log-route, render marker, pending ttl), wired by `harness/wiring._wire_complexity_level_port` / `_wire_knob_sources`. |
| `kernel/contracts/lane.py` | 18.1 | 403 | 0/0 | Lane registry data (LaneContract, LaneSpec, the registered-lane store and every accessor) moved from lanes/registry.py (M04-07B S5 step 1, E9); stdlib-only, no hermes_router import; lanes/registry.py is a sys.modules alias. |
| `kernel/contracts/ports.py` | 24.7 | 560 | 0/51 | L0 port protocols: `ShownSha` (r8 E16, M02B-05 S2b, display-edge reader for the emit parity oracle), `AttestationArmed`, `AnchorChain`, `EnvelopeBuild`, `PersonaCardSource` (M04-07FA) and the 46 hub-seam ports `Hub*` (M04-07FB S5 step 5b: one per hub reader gate/orchestration.py reached via `_hub().<name>` — adapters in `harness/wiring._wire_hub_ports` re-read `getattr(hub, name)` at CALL time). Type-only; wiring in `harness/wiring.py`. |
| `kernel/state/tools_index.py` | 3.9 | 105 | 3/0 | Request tools index reader for `context.tools` (EMIT-SCHEMA-2 §3.2, D2, M02B-09): `tool_names()`, `tool_index()` — `tools[]` → `function.name` (flat `name` tolerated), sorted names one per line, deduped, capped 60 names / 1200 chars, absent/malformed → `[]` / `""`, never raises (§3 C4); names only, no descriptions/schemas. |
| `kernel/state/skills_index.py` | 4.8 | 135 | 4/0 | Profile skills index reader for `context.card.procedures` (EMIT-SCHEMA-2 §3.1, D1, M02B-07): `skill_names()`, `skill_index()` — sorted names one per line, frontmatter `name:` else dir name, capped 40 names / 1200 chars, missing dir → `[]` / `""`, never raises (§3 C4). |

Pending in `kernel/contracts/ports.py` (r9 §1; no call site yet, not invented):
`Clock` and `Hub` land with their first real cross-layer caller.

M03-02 landed `declaration.py`, `declarations.py`, `context.py` (table only) and the
family re-exports in `__init__.py`. Pending: absorption of `features/envelope/unified.py`
into `envelope.py` (later unit) and the context builder (M03-08, `pipeline/emit/context.py`).

| `pipeline/emit/context.py` | — | — | — | M03-08 9-slot context builder (`build_context`, `empty_context`, `flatten`): fills CONTEXT_CAPS/CONTEXT_NAME_CAPS, records `trimmed[]`, wires D1/D2 (`skill_names`/`tool_names`), never raises; 7 top keys / 9 leaves, `""` for absent. |

### `passes/` — L2 PRE/POST middleware bodies

| Path | KB | Lines | Fns/Cls | Responsibility |
|---|---:|---:|---:|---|
| `passes/dispatcher_pre.py` | 62.4 | 1241 | 32/0 | PRE pass dispatcher; one function-local late-bind to `api.router_tools`. |
| `passes/dispatcher_post.py` | 16.6 | 346 | 12/0 | POST pass dispatcher. |

Root `dispatcher_*.py` are re-export shims (held by `tests/test_architecture_doc_contract.py`).

### `gate/` — L3 orchestration

| Path | KB | Lines | Fns/Cls | Responsibility |
|---|---:|---:|---:|---|
| `gate/orchestration.py` | 5.2 | 152 | 9/0 | M04-07H S5 step 7: RETIRED import-path shim (PEP 562 `__getattr__` + `__dir__` over the 11 canonical owners — pipeline/orchestrate.py, the four harness/seam_*.py, pipeline/route/pending.py, lanes/frontier/consult.py, kernel/config/knobs.py, passes/dispatcher_{pre,post}.py, core/telemetry.py; no bodies; orphan-load stand-ins for `_hub()`/`on_llm_request`/`on_transform_llm_output`). |
| `gate/registration.py` | — | — | — | M04-07H S5 step 7: RETIRED (file deleted) — body was harness/wiring.py + harness/hooks.py (M04-07G); the import path stays a `sys.modules` alias to `harness/hooks.py` registered in `hermes_router/__init__.py`, where `install_legacy_aliases` now runs (six api binds = composition root's own; six `gate.registration -> api.*` E8 ignores burned) |
| `gate/turn_close.py` | 4.7 | 105 | 2/0 | `on_post_llm_call` turn-close edge (observes the delivered body). |

### `api/` — L4 command/tool surface

| Path | KB | Lines | Fns/Cls | Responsibility |
|---|---:|---:|---:|---|
| `api/commands.py` | 24.4 | 656 | 68/0 | `/router` command handlers. |
| `api/commands_config.py` | 37.9 | 827 | 30/0 | `/router` config subcommands. |
| `api/commands_diag.py` | 24.6 | 601 | 21/0 | `/router diag` diagnostics. |
| `api/commands_runtime.py` | 17.0 | 386 | 15/0 | `/router` runtime commands. |
| `api/config_writer.py` | 8.6 | 226 | 7/0 | Atomic config writer with canonical section rules. |
| `api/router_tools.py` | 32.7 | 709 | 14/0 | Agent tools `router_status` / `router_control` (`register(ctx)`). |

### `lanes/` — data-only lane registry

| Path | KB | Lines | Fns/Cls | Responsibility |
|---|---:|---:|---:|---|
| `lanes/registry.py` | 0.6 | 15 | 0/0 | M04-07B S5 step 1: sys.modules alias to `kernel/contracts/lane.py` (not a copy) — `LaneSpec`, `LaneContract`, `SEAM_IDS` (`kernel/contracts/lane.py::SEAM_IDS:108`), `CONTRACT_KINDS:113`, `LANE_VALUE_TO_ID` and the `_IDS` store live there. |
| `lanes/builtins.py` | 8.0 | 164 | 1/0 | The four builtin lane data rows (`shadow`, `higher-pre`, `higher-post`, `decision`). |

## Root tier — legacy, unconstrained by `.importlinter`

| Path | KB | Lines | Fns/Cls | Responsibility |
|---|---:|---:|---:|---|
| `decision.py` | 295.8 | 6394 | 140/0 | Decision-lane machinery: precedent mining, frame, verdict scoring, envelope render, v3 handlers. |
| `completion_audit.py` | 193.8 | 3948 | 85/0 | POST completion audit: sync gate, `stash_verdict:1140`, `consume_verdict:1157`, work digest, consult budget. |
| `anchor_exec.py` | 163.0 | 3384 | 66/0 | Frontier consult execution: prompt frame (`build_orientation_frame:2207`), backend calls, usage/cost rows; M04-08B: notes the render pair (`consult.note_render_pair` — request ask + ACTUAL answer + route_id/turn_id) the moment the consult returns. |
| `route_gate.py` | 117.9 | 2437 | 53/1 | Phrase tables, declared-route detection, model-override detection (`detect_model_override:172`), `/router` switch semantics. |
| `pipeline/orchestrate.py` | 362.8 | 6491 | 49/3 | M04-07D S5 step 3: 22 orchestration rows moved from router_core.py (dispatch, RouteDecision, task-scoped state, stage-refusal ring, E12 frames rows); AttestationArmed port (kernel/contracts/ports.py) wired by harness/wiring._wire_attestation_armed_port. M04-07FC S5 step 5c: `pre_body` (the PRE hook body, moved verbatim from gate/orchestration.py) + its 4 helpers (`_in_tool_loop`, `_canonical_ingress_ask`, `claim_reason_for`, `_note_contract_delivered`) + the late-bound hub accessor (`_hub`), the `_HUB_PORTS` global/setter/fallback ports and `_CONTRACT_DELIVERED_AT`. M04-07FD S5 step 5d: `post_body` (the POST hook body, moved verbatim from gate/orchestration.py) + its 8 helpers (`_attempt_tailored_reask`, `_banner_turn_snapshot`, `_contract_delivery_state`, `_note_decl_strip`, `_report_original_delivery`, `_reset_declaration_state`, `_route_intent_of`, `_route_precondition_ok`) + `_resolve_midturn_capture_failure` + the declaration/contract state dicts (`_PASS_COUNT`, `_DECLARATION_CACHE`, `_DECLARATION_LAST`, `_DECL_STRIP_BYTES`, `_REPORT_REASONS`). M04-07FE S5 step 5e: `execution_body` (the EXECUTION middleware body, moved verbatim from gate/orchestration.py) and `terminal_body` (the TERMINAL hook body, moved verbatim) appended; no new helper (both use the `_HUB_PORTS` global and function-local late-binds). |
| `harness/seam_llm_execution.py` | 0.8 | 19 | 1/0 | M04-07FE S5 step 5e: the EXECUTION seam module — `on_llm_execution` (the plugin `llm_execution` middleware entry point) calling `pipeline/orchestrate.py::execution_body` (resolved on the module at CALL time). |
| `harness/seam_llm_output.py` | 0.9 | 22 | 1/0 | M04-07FD S5 step 5d: the POST seam module — `on_transform_llm_output` (the plugin `transform_llm_output` middleware entry point) calling `pipeline/orchestrate.py::post_body` (resolved on the module at CALL time). |
| `harness/seam_llm_request.py` | 0.7 | 17 | 1/0 | M04-07FC S5 step 5c: the first seam module — `on_llm_request` (the plugin `llm_request` middleware entry point) calling `pipeline/orchestrate.py::pre_body` (resolved on the module at CALL time). |
| `harness/seam_terminal_output.py` | 1.0 | 23 | 1/0 | M04-07FE S5 step 5e: the TERMINAL seam module — `on_transform_terminal_output` (the plugin `transform_terminal_output` hook entry point) calling `pipeline/orchestrate.py::terminal_body` (resolved on the module at CALL time). |
| `harness/wiring.py` | 27.1 | 624 | 15/4 | M04-07G S5 step 6: the composition side of the old `gate/registration.py` — `register(ctx)`, `hub_getattr`, `install_legacy_aliases`, `_wire_shown_sha_port` + the six other `_wire_*` port wirings, `_HubSeam` (the 46 hub-seam adapters: `_HubCallAdapter`/`_HubAttrAdapter`/`_HubConstAdapter`, call-time `getattr(_hub_root(), name)`), `reset_decided_for_tests`; the api surfaces (`commands`, `router_tools`) and the 9 upward modules are INJECTED by `hermes_router/__init__.py` (E8 composition root: `set_surfaces` / `set_upward_ports` / `install_ports`) — harness imports no api/gate/passes/features/lanes. |
| `harness/hooks.py` | 109.3 | 2261 | 37/1 | M04-07G S5 step 6: the hook-time delivery chain moved verbatim out of `gate/registration.py` — `on_transform_llm_output_guarded` (+ `on_transform_llm_output` alias), `_sanitize_delivery`, `_drop_residual_marker_lines`, `_decision_failure_marker`, `_fallback_after_decision_error`, `_build_facts`, `_decide`, `_consult_gate`, `_attach_element_citation`, `_receipt_block`/`_receipt_row`/`_attach_work_receipt`, `_lane_display_material`/`_lane_section_text`/`_render_display_row`/`_lane_display_pick`/`_lane_display_row`/`_lane_display_for`/`_render_display_for`, `_last_mile_declaration_strip`, `_delivered_bytes`, `_delivered_origin`, `_force_main_row`, `_DECIDED`/`_decision_key`/`_mark_decided`/`decision_logged`/`_log_decision`, `decide_skipped_turn`, `_ask_for`, `_m5306_default_route`, `_route_class_of`, `_att_type_of`, `_fmt_size`. |
| `pipeline/route/pending.py` | 14.6 | 311 | 0/0 | M04-07D S5 step 3: 5 pending-swap rows + swap state moved from router_core.py; AnchorChain port wired by harness/wiring._wire_anchor_chain_port. |
| `lanes/frontier/consult.py` | 11.2 | 264 | 9/0 | M04-07E S5 step 4: 5 consult rows moved from router_core.py (build_frontier_request, _frontier_pov_claims, build_frontier_envelope, store_consult_result, take_consult_result) + _CONSULT_RESULTS; envelope builders arrive via the EnvelopeBuild port wired in harness/wiring._wire_envelope_build_port; M04-08B: + the render-pair store (`note_render_pair`/`read_render_pair`, `_RENDER_PAIRS`) read by the display edge at level `envelope`. |
| `router_core.py` | 7.2 | 169 | 17/0 | M04-07H S5 step 7: RETIRED delegating shim → import-path shim (127+ test modules import it): static re-exports of the 22 orchestration rows / 5 pending / 5 consult / knob readers from their canonical owners + one-line call-through wrappers for the patch surface (`_complexity_cfg`, `_decision_cfg`, `aux_consult_min_interval`, `_complexity_level`, `_lane_enabled`, `_int_knob`, the pending-swap 5, the consult 5, `_test_reset`). |
| `decision_midturn.py` | 120.0 | 2565 | 54/1 | Midturn decision seams: `on_terminal_output:674` (fork detection), `on_post_tool_call:2514` (reflex, every tool); emits `DECISION.OPTIONS` + `DECISION.WEIGHTS`. |
| `pre_render.py` | 1.6 | 50 | 1/1 | Thin re-export shim (M04-01A S3): the PRE render pipeline lives in `lanes/uncensored/` — `lanes/uncensored/render.py::run_pre_render:110`, `inject_render:310`, `post_turn:469`; lane material `lanes/uncensored/lane.py::note_lane_material:523`, `read_lane_material:108`; knobs in `lanes/uncensored/knobs.py`. |
| `reflex_lane.py` | 67.9 | 1481 | 43/0 | Reflex lane: cause -> verdict on every tool result. |
| `persona_card.py` | 47.9 | 1192 | 31/0 | Persona-card loading/caching. |
| `reask.py` | 47.7 | 1077 | 23/0 | Tailored re-ask path (`reask_main`, default off). |
| `frames.py` | 45.6 | 972 | 24/0 | Frame text and helpers. |
| `echo_guard.py` | 37.5 | 808 | 17/1 | Advisory-echo guards. |
| `debug_banner.py` | 3.0 | 91 | 0/0 | Thin re-export shim (M04-05 S4b): banner text/format live in `pipeline/emit/banner.py` (`pipeline/emit/banner.py::debug_banner_level:94`, 0..3 / bool), record/park state in `pipeline/emit/provenance.py`. |
| `unc_tools.py` | 1.0 | 28 | 0/0 | Thin re-export shim: the bounded unc-lane tool loop lives at `lanes/uncensored/tools.py::run_loop:406`. |
| `render_inbox.py` | 16.5 | 406 | 14/0 | Append-only render store `uncensored-router-renders.jsonl` (`record_render`, `mark_consumed`). |
| `assimilation.py` | 10.2 | 241 | 8/0 | Acceptance token + assimilation envelope. |
| `unc_template.py` | 9.5 | 256 | 7/0 | RENDER/1 prompt contract text for the uncensored model. |

Other root modules (not individually measured above): `advisory_consumption.py`,
`anchor_chain.py`, `bypass_watch.py`, `classifier.py`, `closure_pass.py`,
`complexity.py`, `decision_extract.py`, `decision_head.py`,
`decision_log.py`, `decision_miner.py`, `decision_signatures.py`,
`element_citation.py`, `flinch_reason.py`, `fork_sources.py`, `instinct_frame.py`,
`instinct_triggers.py`, `intent_classifier.py`, `lane_certify.py`,
`method_card.py`, `mindset.py`, `mindset_note.py`, `post_guards.py`, `povs.py`,
`provenance_footer.py`, `provider_prices.py`, `reflex_weights.py`,
`refusal_doctrine.py`, `render_payload.py`, `risk.py`, `router.py`,
`router_tools.py` (re-export shim), `semantic_classifier.py`,
`session_lease.py`, `suggestions.py`, `trigger_cascade.py`, `work_signal.py`.
These are root-tier legacy modules; new code belongs in a package.
| `features/banners/lane_labels.py` | 1.6 | 36 | 0/0 | ONE display label table (M03-11 C1b): banner + envelope labels; read by debug_banner and turn_record. |
| `pipeline/emit/inject.py` | 0.0 | — | — | M03-02 carrier moved from features/banners/unified_inject.py; emits lane_block_schema rows via kernel check(), seam + provenance; never emits the operator envelope object (N1). |
