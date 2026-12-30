# Architecture

hermes-router sits **inside** the Hermes Agent turn pipeline and decides,
per turn, whether the main model's ordinary path is augmented by the
registered lanes. It never rewrites the user's message. The downstream
delivery contract is **no-swap**: the main body ships byte-identical, and
any lane display is appended after it (see `docs/EMIT-SPEC.md`). Every seam
fails open.

Generated on `80c580f` (M108 truth pass; measurements taken from the tree at
that commit). Drift guards: `tools/docs_drift_check.py` and
`tests/test_architecture_doc_contract.py`.

## Current architecture (measured at 80c580f, M108)

```
__init__.py (hub: re-exports + aliases into gate/registration)
   |
   +-- api/        L4   commands*, router_tools, config_writer
   |                     (only imported by gate.registration x6 and passes.dispatcher_pre x1)
   +-- gate/       L3   orchestration (5333), registration (2183), turn_close (105)
   +-- passes/     L2   dispatcher_pre (1241), dispatcher_post (346), dispatcher_knobs (350)
   +-- features/   L1   detection/ (11 modules), banners/ (6), envelope/ (2), patterns/ (engine + packs)
   +-- core/       L0   telemetry, config_access, schema, state, delivery_decision,
   |                     phantom_writes, usage_ledger, turn_provenance ...
   +-- lanes/      data-only (registry 402, builtins 164) — imports nothing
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
| `features-no-upward` | `features/` may not import api/gate/passes (direct) |
| `lanes-no-upward` | `lanes/` may not import api/gate/passes/features (direct) |
| `gate-no-api` | `gate/` may not import `api/` (direct); six pair-exact exemptions: `gate.registration -> api.{commands, commands_config, commands_diag, commands_runtime, config_writer, router_tools}` |
| `passes-no-api` | `passes/` may not import `api/` (direct); one exemption: `passes.dispatcher_pre -> api.router_tools` |
| `features-lanes-no-root` | enumerated module list (because `as_packages = False`) may not import the root package; four facility ignore entries: `banners.lifecycle -> debug_banner/render_inbox/advisory_consumption`, `detection.semantic_judge -> dispatcher_knobs/advisory_consumption` |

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

- `core/` — L0 facilities; no upward imports. Key files: `core/config_access.py`, `core/schema.py`, `core/delivery_decision.py`, `core/telemetry.py`, `core/state.py`, `core/phantom_writes.py`.
- `features/` — pure domain logic (`features/detection/`, `features/banners/`, `features/envelope/`, `features/patterns/`).
- `passes/` — `passes/dispatcher_pre.py`, `passes/dispatcher_post.py`, `passes/dispatcher_knobs.py` (root `dispatcher_*.py` are re-export shims).
- `gate/` — `gate/orchestration.py` (all seam bodies), `gate/registration.py` (composition root), `gate/turn_close.py`.
- `api/` — `/router` commands, `api/router_tools.py`, `api/config_writer.py`.
- `lanes/` — `lanes/registry.py` (`LaneSpec`, `LaneContract`, closed vocabularies), `lanes/builtins.py` (four lane data rows).
- `kernel/` — L0 schema/data: `kernel/config/access.py` (the one config adapter, `core/config_access.py` is a
  sys.modules alias shim), `kernel/contracts/{ports,persona_card,instinct_frame}.py`,
  `kernel/schema/{declaration,declarations,context,fields,envelope}.py`
  (EMIT-SCHEMA-2 §4.7 frozen constants + one validator) and `kernel/state/{skills_index,tools_index}.py`
  (D1/D2 names-only readers); `pipeline/emit/{context,inject}.py` (9-slot context builder + carrier).
- root tier — legacy monoliths: `decision.py`, `completion_audit.py`, `anchor_exec.py`, `route_gate.py`, `router_core.py`, `decision_midturn.py`, `pre_render.py`, `reflex_lane.py`, plus the smaller root modules listed in `docs/module-map.md`.

## Seams registered today

All wiring is in `gate/registration.py::register` (line 2062), each call
wrapped in `core.telemetry.isolate(gate, fn, on_fail="pass")`:

| Kind | Host surface | Registered callable | File:line | Contract |
|---|---|---|---|---|
| middleware | `llm_request` | `on_llm_request` | `gate/orchestration.py:343` (reg:2073-2074) | PRE for all lanes |
| middleware | `llm_execution` | `on_llm_execution` | `gate/orchestration.py:4789` (reg:2075-2076) | MID — consumes the staged consult record |
| hook | `transform_llm_output` | `on_transform_llm_output_guarded` -> `on_transform_llm_output` | `gate/registration.py:256` -> `gate/orchestration.py:1657` (reg:2077-2079) | POST for all lanes |
| hook | `post_llm_call` | `turn_close.on_post_llm_call` | `gate/turn_close.py:31` (reg:2084-2085) | turn-close observation edge |
| hook | `transform_terminal_output` | `on_transform_terminal_output` | `gate/orchestration.py:5279` (reg:2090-2092) | decision MID seam 1 |
| hook | `post_tool_call` | `decision_midturn.on_post_tool_call` | `decision_midturn.py:2378` (reg:2100-2102) | reflex MID seam (every tool) |
| tools | — | `api/router_tools.register(ctx)` -> `router_status`, `router_control` | `api/router_tools.py` (reg:2109-2110) | agent tools |

## Per-turn flow (three lanes)

Shared **PRE** (`on_llm_request`, `gate/orchestration.py:343`): seam-probe fire
→ `_hub()` fail-open → ephemeral-seam guard (background/curator fork is not a
user turn) → read-time scrub of router prose from outgoing assistant turns →
`domain_gate.start` → declared-shadow render ladder (`route_gate` phrase
match → `pre_render.run_pre_render:1400`) → frontier PRE consult claim
(staged into the `router_core` pending record) → decision-lane PRE claim →
`passes.dispatcher_pre` passes, each isolated.

Shared **MID** (`on_llm_execution`, `gate/orchestration.py:4789`): session-lease
hygiene → `decision_midturn.flush_and_scan` → if a consult record is pending
(`router_core.peek_pending_swap:2115`): masked pass-through for bounded hooks,
else anchored frontier call on a per-call client, result injected as a
provenance-stamped **system rule** (never a user rewrite) → decision advisory
stage → `next_call` exactly once.

Shared **POST** (`on_transform_llm_output`, `gate/orchestration.py:1657`):
seam probe + `maybe_advance` → lease release → work-invariant close →
`pre_render.post_turn` → `completion_audit` half-only gate → delivery
decision table (`core/delivery_decision.decide:896`) → lane display
(`gate/registration._lane_display_pick:1574`) → `phantom_writes.apply_guard`
→ final body. `gate/turn_close.py::on_post_llm_call` independently observes
the delivered body on `post_llm_call`.

### Uncensored lane (contract `gate`, lane id `shadow`)

1. **PRE**: a declared user variant in `route_gate.py` phrases matches →
   `pre_render.run_pre_render:1400` claims the turn-keyed slot and renders
   through the ordered chain (or the bounded tool loop
   `unc_tools.run_loop:406` when `unc_lane_tools > 0`), injects as a system
   frame (`pre_render.inject_render:1614`), records material
   (`note_lane_material:607`) and the render (`render_inbox.record_render`).
2. **MID**: none directly; the injected frame is what main reasons over.
3. **POST**: no swap — the render is never the delivered body
   (`core/delivery_decision.py:31` records that the D5 replace arm is
   deleted). What leaves is main's body + optional lane display block (render
   block only when `render_display: render`) framed by
   `features/banners/frame.py` + the BANNER/1 line + the EMIT-FIELDS/2
   assimilation block + spend row.

### Frontier lane (contracts `consult` / `audit`, lane ids `higher-pre` / `higher-post`)

1. **PRE**: declared phrase or complexity verdict (2-stage: stage-1
   regex/rule, stage-2 aux judge on the gray zone; `complexity.py`,
   `features/detection/`) → one claim per turn → `router_core` stages a
   pending consult record (`router_core.pending_model_swap:2100`).
2. **MID**: the staged record is consumed by `on_llm_execution`; the anchored
   model call is made **in addition** to `next_call`, and its answer enters as
   a tool result / provenance-stamped rule.
3. **POST**: `higher-post` audit gate (closure / every-N / ≥3 tool calls) →
   sync consult → optional revision; `completion_audit` stashes a verdict
   in-process (`_PENDING`, TTL) for next-turn injection; display per
   `frontier_consult_display`.

### Decision lane (contract `advisory`, lane id `decision`, dark by default)

1. **PRE**: declared midturn target (`route_gate.py:2204`) claims the turn;
   frame built from `state.db` FTS + `evol.jsonl` tail.
2. **MID**: `decision_midturn.on_terminal_output:674` (fork detection on
   terminal tool output) and `decision_midturn.on_post_tool_call:2514`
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
   (`core/delivery_decision.py:31`); the main body ships byte-identical and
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
  `gate/orchestration.py`, `anchor_exec.py`, `route_gate.py`,
  `router_core.py`, `decision_midturn.py` are hot-path function bags. Split on
  touch, not on schedule.
- **P4 two-level glow**: `debug_banner.debug_banner_level():91` (0..3 ladder)
  coexists with per-lane `off | banner | render`; twins
  `gate/registration.py::_render_display_for:1690` /
  `_render_display_row:1511` coexist with `_lane_display_pick:1574` /
  `_lane_display_row:1654`. `unc_template.py` speaks the RENDER/1 prompt
  contract while the delivered field schema is EMIT-FIELDS/2 — three names,
  three objects (see `docs/EMIT-SPEC.md`).
- **P5 in-process stash**: `completion_audit._PENDING`,
  `assimilation._LAST_ACCEPTANCE`, `router_core` staged record are
  process-local; a gateway bounce drops them (fail-open, next turn has no
  verdict).
- **P6 tree clutter**: `reviews/` and R-era docs remain in the published tree.
- Do not touch without a measured reason: `core/`,
  `lanes/registry.py`, `features/banners/frame.py`,
  `features/banners/turn_record.py::_render_cells`,
  `features/envelope/unified.py`, and the seam signatures in
  `gate/orchestration.py`.
