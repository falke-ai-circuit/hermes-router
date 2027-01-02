# Architecture

hermes-router sits **inside** the Hermes Agent turn pipeline and decides,
per turn, whether the main model's ordinary path is augmented by the
registered lanes. It never rewrites the user's message. The downstream
delivery contract is **no-swap**: the main body ships byte-identical, and
any lane display is appended after it (see `docs/EMIT-SPEC.md`). Every seam
fails open.

Generated on `80c580f` (M108 truth pass; measurements taken from the tree at
that commit). Re-anchored at `848cd1e` (M04-09 S6): every module deleted or
moved by the S5 router-core split is re-pointed to its owner — the old
the `gate.registration` body is `harness/wiring.py` (load-time composition) +
`harness/hooks.py` (hook-time delivery chain, lane display), the seam bodies
are `pipeline/orchestrate.py` behind the `harness/seam_*.py` delegating shims,
and `gate/orchestration.py`, `router_core.py`, `pre_render.py`, `unc_tools.py`
are import-path shims only. Drift guards: `tools/docs_drift_check.py` and
`tests/test_architecture_doc_contract.py`.

## Current architecture (measured at 80c580f, M108)

```
__init__.py (hub: re-exports + sys.modules aliases; the gate.registration path -> harness/hooks.py)
   |
   +-- api/        L4   commands*, router_tools, config_writer
   |                     (only imported by the composition root and passes.dispatcher_pre x1)
   +-- harness/    L3   wiring (composition root, 612 L), hooks (hook-time delivery chain + lane
   |                     display, 2260 L), seam_llm_request / seam_llm_execution / seam_llm_output /
   |                     seam_terminal_output (delegating shims into pipeline/orchestrate.py)
   +-- pipeline/   L3   orchestrate (the seam bodies, 6584 L), deliver (decision table, `pipeline/deliver.decide:885`),
   |                     emit/ (context, inject), route/pending (the staged consult record)
   +-- gate/       L3   orchestration (151 L PEP 562 alias shim, no bodies), turn_close (104)
   +-- passes/     L2   dispatcher_pre, dispatcher_post
   +-- features/   L1   detection/, banners/ (frame, render, turn_record …), envelope/ (unified, registry),
   |                     patterns/ (engine + packs)
   +-- core/       L0   telemetry, config_access, schema, state, delivery_integrity,
   |                     phantom_writes, usage_ledger, turn_provenance ...
   +-- kernel/     L0   config/ (access, knobs), contracts/, schema/ (EMIT-SCHEMA-2 frozen
   |                     constants), state/ (skills_index, tools_index, decision_store)
   +-- lanes/      L1   registry + builtins (data rows) + uncensored/ (knobs, lane, prompt, render,
                         tools); may not import api/gate/passes/features (direct)
   +-- ROOT tier   legacy, unconstrained: ~30 modules that belong to NO package layer
                         (decision, completion_audit, anchor_exec, route_gate,
                          router_core, decision_midturn, pre_render, unc_tools,
                          unc_template, render_inbox, assimilation, reflex_lane,
                          frames, persona_card, reask, echo_guard, debug_banner, ...)
```

### What is enforced (`.importlinter`, run by `scripts/ci.sh`)

The contracts are **direct-edge** `forbidden` checks, not a transitive ladder:

| Contract | Enforces |
|---|---|
| `core-purity` | `core/` may not import any other `hermes_router` module; ignore list is the declared function-local late-binds |
| `core-no-cli` | `core/` may not import `hermes_cli` except via `core.config_access` |
| `core-no-layers` | `core/` may not import api/gate/passes/features/lanes (direct) |
| `pipeline-no-upward` | `pipeline/` may not import api/gate/passes/features/lanes or `router_core` (direct); ignores: E1/E2 (detection late-binds in `pipeline/deliver.py`) + C21–C25 (banner text edges) |
| `harness-no-upward` | `harness/` may not import api/gate/passes/features/lanes (direct); no ignores (the composition root's api binds are injected by `__init__.py`) |
| `features-no-upward` | `features/` may not import api/gate/passes (direct); no ignores left (E16 burned at M02B-05) |
| `lanes-no-upward` | `lanes/` may not import api/gate/passes/features/pipeline (direct) |
| `gate-no-api` | `gate/` may not import `api/` (direct); no ignores left — the six `gate.registration -> api.*` entries were burned at M04-07H with the deleted file |
| `passes-no-api` | `passes/` may not import `api/` (direct); one exemption: `passes.dispatcher_pre -> api.router_tools` |
| `features-lanes-no-root` | enumerated module list (because `as_packages = False`) may not import the root package; ignore entries: C15 `banners.turn_record -> hermes_router`, C7–C9 `banners.lifecycle -> debug_banner/render_inbox/advisory_consumption`, C10–C11 `detection.semantic_judge -> dispatcher_knobs/advisory_consumption` |

The ladder contracts use `allow_indirect_imports = True`. The transitive
L0 → L4 ladder was tried and abandoned — `.importlinter:7-24` records the
measurement (11 illegal pairs / 45 routes even with the hub exempted) and
says not to reintroduce it.

The **root tier** is outside every contract: root modules may import
`api.*`/`gate.*`/`passes.*` and no contract fires. New modules belong in a
package (see `CONTRIBUTING.md`); root modules are legacy and split on touch,
not on schedule.

### Module map

Full per-module table (path · KB · lines · top-level fns/classes ·
responsibility · entry points · importers): `docs/module-map.md`.
Mechanism-level explanations: `docs/mechanisms.md`.

Package entry points in short:

- `core/` — L0 facilities; no upward imports. Key files: `core/config_access.py`, `core/schema.py`, `pipeline/deliver.py`, `core/telemetry.py`, `core/state.py`, `core/phantom_writes.py`.
- `features/` — pure domain logic (`features/detection/`, `features/banners/`, `features/envelope/`, `features/patterns/`).
- `passes/` — `passes/dispatcher_pre.py`, `passes/dispatcher_post.py`; the knob readers live in `kernel/config/knobs.py` (root `dispatcher_*.py` are re-export shims).
- `gate/` — `gate/orchestration.py` (PEP 562 alias shim, 151 L, no bodies) and `gate/turn_close.py`.
  The S5 split (M04-07G/H) moved the old `gate.registration` body to `harness/wiring.py` (load-time
  composition: `register`, the `_wire_*` port wirings, `_HubSeam`), `harness/hooks.py` (hook-time
  delivery chain, `_lane_display_*`) and `pipeline/orchestrate.py` (the four seam bodies behind
  `harness/seam_*.py`); the file was deleted and its import path is a `sys.modules` alias to
  `harness/hooks.py` registered in `hermes_router/__init__.py`.
- `harness/` — `harness/wiring.py` (composition root), `harness/hooks.py` (delivery chain, lane
  display picker), the four `harness/seam_*.py` delegating shims.
- `pipeline/` — `pipeline/orchestrate.py` (seam bodies), `pipeline/deliver.py` (decision table),
  `pipeline/emit/` (context, inject), `pipeline/route/pending.py` (staged consult record).
- `api/` — `/router` commands, `api/router_tools.py`, `api/config_writer.py`.
- `lanes/` — `lanes/registry.py` (`LaneSpec`, `LaneContract`, closed vocabularies), `lanes/builtins.py` (four lane data rows).
- `kernel/` — L0 schema/data: `kernel/config/access.py` (the one config adapter, `core/config_access.py` is a
  sys.modules alias shim), `kernel/contracts/{ports,persona_card,instinct_frame}.py`,
  `kernel/schema/{declaration,declarations,context,fields,envelope}.py`
  (EMIT-SCHEMA-2 §4.7 frozen constants + one validator) and `kernel/state/{skills_index,tools_index}.py`
  (D1/D2 names-only readers); `pipeline/emit/{context,inject}.py` (9-slot context builder + carrier).
- root tier — legacy monoliths: `decision.py`, `completion_audit.py`, `anchor_exec.py`, `route_gate.py`, `decision_midturn.py`, `reflex_lane.py`; import-path shims: `router_core.py`, `pre_render.py` (lanes/uncensored/), `unc_tools.py`, `dispatcher_pre.py`, `dispatcher_post.py`, `dispatcher_knobs.py` (kernel/config/knobs.py); plus the smaller root modules listed in `docs/module-map.md`.

## Seams registered today

All wiring is in `harness/wiring.py::register` (line 495), each call
wrapped in `core.telemetry.isolate(gate, fn, on_fail="pass")`:

| Kind | Host surface | Registered callable | File:line | Contract |
|---|---|---|---|---|
| middleware | `llm_request` | `on_llm_request` | `harness/seam_llm_request.py:13` (wiring:507) | PRE for all lanes |
| middleware | `llm_execution` | `on_llm_execution` | `harness/seam_llm_execution.py:16` (wiring:509) | MID — consumes the staged consult record |
| hook | `transform_llm_output` | `on_transform_llm_output_guarded` -> `on_transform_llm_output` | `harness/hooks.py:302` -> `harness/seam_llm_output.py:16` (wiring:512) | POST for all lanes |
| hook | `post_llm_call` | `turn_close.on_post_llm_call` | `gate/turn_close.py:31` (wiring:519) | turn-close observation edge |
| hook | `transform_terminal_output` | `on_transform_terminal_output` | `harness/seam_terminal_output.py:16` (wiring:525) | decision MID seam 1 |
| hook | `post_tool_call` | `decision_midturn.on_post_tool_call` | `decision_midturn.py:2703` (wiring:535) | reflex MID seam (every tool) |
| tools | — | `api/router_tools.register(ctx)` -> `router_status`, `router_control` | `api/router_tools.py` (wiring:542) | agent tools |

## Per-turn flow (three lanes)

Shared **PRE** (`on_llm_request`, `harness/seam_llm_request.py:13` → `pipeline/orchestrate.py::pre_body:1430`): seam-probe fire
→ `_hub()` fail-open → ephemeral-seam guard (background/curator fork is not a
user turn) → read-time scrub of router prose from outgoing assistant turns →
`domain_gate.start` → declared-shadow render ladder (`route_gate` phrase
match → `lanes/uncensored/render.run_pre_render:110`) → frontier PRE consult claim
(staged into the pending record, `pipeline/route/pending.py`) → decision-lane PRE claim →
`passes.dispatcher_pre` passes, each isolated.

Shared **MID** (`on_llm_execution`, `harness/seam_llm_execution.py:16` →
`pipeline/orchestrate.py::execution_body:5938`): session-lease
hygiene → `decision_midturn.flush_and_scan` → if a consult record is pending
(`pipeline/route/pending.peek_pending_swap:303`): masked pass-through for bounded hooks,
else anchored frontier call on a per-call client, result injected as a
provenance-stamped **system rule** (never a user rewrite) → decision advisory
stage → `next_call` exactly once.

Shared **POST** (`on_transform_llm_output`, `harness/seam_llm_output.py:16` →
`pipeline/orchestrate.py::post_body:2664`):
seam probe + `maybe_advance` → lease release → work-invariant close →
`lanes/uncensored/render.post_turn:469` → `completion_audit` half-only gate → delivery
decision table (`pipeline/deliver.decide:885`) → lane display
(`harness/hooks.py::_lane_display_pick:1732`) → `phantom_writes.apply_guard`
→ final body. `gate/turn_close.py::on_post_llm_call` independently observes
the delivered body on `post_llm_call`.

### Uncensored lane (contract `gate`, lane id `shadow`)

1. **PRE**: a declared user variant in `route_gate.py` phrases matches →
   `lanes/uncensored/render.run_pre_render:110` claims the turn-keyed slot and renders
   through the ordered chain (or the bounded tool loop
   `lanes/uncensored/tools.run_loop:406` when `unc_lane_tools > 0`), injects as a system
   frame (`lanes/uncensored/render.inject_render:310`), records material
   (`lanes/uncensored/lane.note_lane_material:523`) and the render (`render_inbox.record_render`).
2. **MID**: none directly; the injected frame is what main reasons over.
3. **POST**: no swap — the render is never the delivered body
   (`pipeline/deliver.py:31` records that the D5 replace arm is
   deleted). What leaves is main's body + optional lane display block (render
   block only when `render_display: render`) framed by
   `features/banners/frame.py` + the BANNER/1 line + the EMIT-FIELDS/2
   assimilation block + spend row.

### Frontier lane (contracts `consult` / `audit`, lane ids `higher-pre` / `higher-post`)

1. **PRE**: declared phrase or complexity verdict (2-stage: stage-1
   regex/rule, stage-2 aux judge on the gray zone; `complexity.py`,
   features/detection/`) → one claim per turn → `pipeline/route/pending.py` stages a
   pending consult record (`pipeline/route/pending.pending_model_swap:287`).
2. **MID**: the staged record is consumed by `on_llm_execution`; the anchored
   model call is made **in addition** to `next_call`, and its answer enters as
   a tool result / provenance-stamped rule.
3. **POST**: `higher-post` audit gate (closure / every-N / ≥3 tool calls) →
   sync consult → optional revision; `completion_audit` stashes a verdict
   in-process (`_PENDING`, TTL) for next-turn injection; display per
   `frontier_consult_display`.

### Decision lane (contract `advisory`, lane id `decision`, dark by default)

1. **PRE**: declared midturn target (a `route_gate.py` phrase) claims the turn;
   frame built from `state.db` FTS + `evol.jsonl` tail.
2. **MID**: `decision_midturn.on_terminal_output:666` (fork detection on
   terminal tool output) and `decision_midturn.on_post_tool_call:2703`
   (reflex, every tool) stage at most one pending advisory per session
   (latest wins).
3. **POST**: verdict/confidence ladder → non-binding envelope via the
   parked-banner path, `lane="decision"`, row into
   `hermes-router-decisions.jsonl`; `decision_advisory_display` controls
   off/banner/render. Both builders emit `DECISION.OPTIONS` + `DECISION.WEIGHTS`
   alongside `DECISION.CHOICE` / `CONFIDENCE` / `FORK` / `FRAME`; several
   advisories in one turn accumulate in the lane-material store (≤4 blocks /
   4000 chars) and each block is composed separately at the render edge.

## Load-bearing invariants

1. **Fail-open everywhere.** Every consult is budget-bounded; on timeout,
   error or missing dependency the unaudited/unrouted response delivers as-is
   (`core/telemetry.isolate` at each registered seam; `_hub() is None -> {}`).
2. **Routed turns never re-trigger routing.** The sentinel firewall
   recognizes every lane's markers; marked content passes untouched.
3. **Canonical rows never carry lane artifacts.** Banners/envelopes/markers
   append at the delivery edge only; the persisted row stays main's body.
4. **Every billed frontier call emits a banner.** Spend visibility is
   unconditional, exactly once per lane line (`_render_cells`).
5. **One consult per turn.** PRE and POST are mutually exclusive, keyed on
   task ID.
6. **No-swap.** The delivery decision table has no replace arm
   (`pipeline/deliver.py:31`); the main body ships byte-identical and
   lane displays are appended after it.
7. **One emit frame + one banner producer.** `features/banners/frame.py` is
   the frame; `features/banners/turn_record.py::_render_cells` is the only
   producer of banner text.
8. **The frontier lane's emit is governed only by its triggers.** PRE:
   complexity + impact-area gate; POST: work-volume gate; plus manual /
   declared overrides. No spend cap, no per-task cap, no cooldown, no
   backoff.
9. **Fail-open persistence/telemetry.** Ledger/route-log writes never raise
   into the turn.
10. **Acceptance token is read, not recomputed.** `assimilation` emits the
    session's acceptance token and the delivery decision reads that value.
11. **Config is read live per dispatch.** Only `.py` changes need a gateway
    restart; knob changes do not.

## State and logs

| Artefact | Path | Writer |
|---|---|---|
| Route log | `log_path` default `<profile>/uncensored-router.log` (legacy fleet path `/tmp/uncensored-router-<profile>.log`) | `core/telemetry.py::log_route` |
| Spend ledger | `<profile>/hermes-router-spend.json` | `core/usage_ledger.py` |
| Token ledger | `<profile>/hermes-router-tokens.jsonl` | `core/usage_ledger.py::record_tokens` |
| Decisions ledger | `<profile>/hermes-router-decisions.jsonl` | `core/decisions.py` |
| Render inbox | `<profile>/uncensored-router-renders.jsonl` | `render_inbox.py` |
| Session state / FTS | `state.db` (profile home) | `core/state.py`, `decision.py`, `completion_audit.py` |
| Config | `hermes_router:` block in profile `config.yaml` (legacy `uncensored_router:` alias resolves) | read live per dispatch |

## Known debt / do-not-touch

Pointers only (no proposals here; sources: M109 architecture review §6):

- **P2 import guard**: root tier is outside every contract; `features-lanes-no-root`
  enumerates modules manually (`as_packages = False`), so a new feature module
  must be added to `.importlinter`; `tests/test_import_guard_liveness.py`
  checks coverage. Do not fold root modules into the ladder.
- **P3 monoliths**: `decision.py`, `completion_audit.py`,
  `pipeline/orchestrate.py`, `anchor_exec.py`, `route_gate.py`,
  `decision_midturn.py` are hot-path function bags (`gate/orchestration.py`,
  `router_core.py`, `pre_render.py` are import-path shims since S5). Split on
  touch, not on schedule.
- **P4 two-level glow**: `debug_banner.debug_banner_level():91` (0..3 ladder)
  coexists with per-lane `off | banner | render`; twins
  `harness/hooks.py::_render_display_for:1873` /
  `harness/hooks.py::_render_display_row:1661` coexist with `_lane_display_pick:1732` /
  `_lane_display_row:1837` (measured at 848cd1e). `unc_template.py` speaks the RENDER/1 prompt
  contract while the delivered field schema is EMIT-FIELDS/2 — three names,
  three objects (see `docs/EMIT-SPEC.md`).
- **P5 in-process stash**: `completion_audit._PENDING`,
  `assimilation._LAST_ACCEPTANCE`, the `pipeline/route/pending.py` staged record are
  process-local; a gateway bounce drops them (fail-open, next turn has no
  verdict).
- **P6 tree clutter**: `reviews/` and R-era docs remain in the published tree.
- Do not touch without a measured reason: `core/`,
  `lanes/registry.py`, `features/banners/frame.py`,
  `features/banners/turn_record.py::_render_cells`,
  `features/envelope/unified.py`, and the seam signatures in
  `harness/seam_*.py` (bodies in `pipeline/orchestrate.py`).
