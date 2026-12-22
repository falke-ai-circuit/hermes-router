# RESTRUCTURE PROPOSAL — hermes_router 6.32.0

Status: proposal, not applied. Measured against `f50dee8` (6.32.0, M121).

This document does three things: (1) states what the code actually does today,
measured from the tree rather than from doctrine; (2) proposes the target
architecture and the repo structure it implies; (3) lists the deltas between
today and that target, with evidence, in the order they should be paid down.

---

## 1. What the tree is today (measured)

### 1.1 Size map

| area | modules | LOC |
|---|---:|---:|
| repo root (flat modules) | 57 | 46,051 |
| `gate/` | 4 | 7,642 |
| `core/` | 21 | 10,308 |
| `features/` | 25 | 9,319 |
| `api/` | 7 | 3,404 |
| `scripts/` | 12 | 2,383 |
| `passes/` | 4 | 1,938 |
| `tools/` | 10 | 1,427 |
| `benchmarks/` | 3 | 1,247 |
| `lanes/` | 3 | 571 |
| **package non-test total** | **147** | **84,437** |
| `tests/` | 458 files | 89,417 |

Concentration: the 19 largest modules are ~40,000 LOC = ~47% of the package
code. The five heaviest are `decision.py` (6,646), `gate/orchestration.py`
(5,343), `completion_audit.py` (3,959), `anchor_exec.py` (3,077),
`decision_midturn.py` (2,724). The root is a **flat namespace of 57 modules** —
the subpackages (`core/ features/ gate/ lanes/ passes/ api/`) hold only ~40%
of the code, and the namespaces collide in meaning (`classifier.py` vs
`semantic_classifier.py` vs `intent_classifier.py` vs
`features/detection/semantic_judge.py`; `dispatcher_pre.py` at root vs
`passes/dispatcher_pre.py`).

### 1.2 Functional inventory (what each cluster does)

| cluster | modules today | function |
|---|---|---|
| **config** | `core/schema.py`, `core/config_access.py`, `api/config_writer.py`, `scripts/gen_config.py`, `passes/dispatcher_knobs.py`, `core/endpoint_authority.py`, `core/provider_derivation.py` | typed key inventory (212 `Key` rows), readers, atomic writer, example generator |
| **state / ledgers** | `core/state.py`, `core/canonical.py`, `core/decisions.py`, `core/usage_ledger.py`, `core/routing_caps.py`, `core/session_store.py`, `session_lease.py`, `render_inbox.py`, `suggestions.py`, `consult_budget.py` | in-process state, persisted turn rewrite, ledgers, caps, leases |
| **telemetry** | `core/telemetry.py`, `bypass_watch.py`, `work_signal.py`, `advisory_consumption.py` | route log, isolation, swallow counter, work predicate |
| **detection** | `features/detection/{domain_gate,denial_class,softening,structural,semantic_judge,intent_judge,attestation,declaration,deferred_intent,rule_table,normalise}`, `classifier.py`, `trigger_cascade.py`, `post_guards.py`, `risk.py`, `complexity.py`, `flinch_reason.py` | PRE domain gate, POST denial/softening/attestation, complexity + risk, rule table |
| **routing** | `route_gate.py`, `features/detection/rule_table.py`, `lanes/registry.py` | cascade decision, lane contracts (gate/consult/audit/advisory) |
| **delivery decision** | `core/delivery_decision.py`, `core/delivery_integrity.py`, `echo_guard.py` | the ONE deliver-vs-replace point (D1–D6), transcript == delivery, echo strip |
| **emit** | `features/banners/{frame,emit_fields,lifecycle,turn_record,render,kinds}.py`, `debug_banner.py`, `render_payload.py`, `provenance_footer.py`, `element_citation.py` | RENDER/1 + BANNER/1 framing, EMIT-FIELDS/2 schema, lifecycle, provenance |
| **lane: uncensored** | `pre_render.py`, `router.py`, `router_core.py`, `unc_template.py`, `unc_tools.py`, `assimilation.py`, `reask.py`, `persona_card.py`, `method_card.py`, `refusal_doctrine.py` | PRE render (chain call + optional tool loop), acceptance measurement, re-ask |
| **lane: frontier** | `anchor_chain.py`, `anchor_exec.py`, `completion_audit.py`, `povs.py`, `mindset.py`, `mindset_note.py`, `frames.py` | complexity consult, anchored call, completion audit, POV/mindset |
| **lane: decision** | `decision.py`, `decision_midturn.py`, `decision_extract.py`, `decision_head.py`, `decision_log.py`, `decision_miner.py`, `decision_signatures.py`, `reflex_lane.py`, `reflex_weights.py`, `fork_sources.py` | midturn advisory, option extraction/quality, signatures, mining |
| **surfaces** | `api/{router_tools,commands,commands_config,commands_diag,commands_runtime}.py` | `router_status` / `router_control` / `/router …` |
| **harness** | `__init__.py`, `gate/orchestration.py`, `gate/registration.py`, `gate/turn_close.py`, `passes/dispatcher_pre.py`, `passes/dispatcher_post.py`, `passes/dispatcher_knobs.py` | Hermes hook wiring and the three `on_*` orchestrators |

### 1.3 Layer model: claimed vs real

The docstrings claim five layers: L0 `core/`, L1 `features/`, L2 `passes/`,
L3 `gate/`, L4 `api/`. Measured import edges (top-level AND deferred):

- **L0 imports up** (all deferred, inside functions):
  - `core/delivery_decision.py:349` → `features.detection.attestation`
  - `core/delivery_integrity.py:292` → `gate.registration.RENDER_SECTION_SEP`
  - `core/turn_provenance.py:322` → `tools.skill_provenance` (a module that is
    not part of this repo — an external Hermes module)
- **`features/*` → `lanes`** (6 modules) — acceptable only if `lanes` is
  re-labelled as a DATA layer below L0, which it is not labelled today.
- **`lanes/builtins.py` imports `lanes.registry` while `registry` is declared
  "pure lane DATA"** — the registry is code, the imported builtins are data;
  the layering is stated backwards.

### 1.4 The real deltas (evidence-backed)

| # | delta | evidence |
|---|---|---|
| **D1** | **Config has two sources of truth.** `core/schema.py` has **212** typed keys; `plugin.yaml config_schema` declares **93**. 119 keys are live but undeclared in the manifest; nothing generates one from the other. | `len(SCHEMA)==212`, `len(config_schema)==93` |
| **D2** | **The root is a flat namespace of 57 modules (46,051 LOC).** Subpackages hold 40% of the code; the rest is ungrouped by concern and duplicated by name. | §1.1 module counts |
| **D3** | **Twenty modules mirror the layer split twice.** `dispatcher_pre.py`/`dispatcher_post.py`/`dispatcher_knobs.py` (root, 21-line re-export shims) exist alongside `passes/*`; `render_payload.py` and `render_decision_banner` sit beside `features/banners/*`. | tree |
| **D4** | **Three-step layering leaks.** L0 → L1/L3/external shown in §1.3. | line refs above |
| **D5** | **Four classifier entry points with overlapping contracts**: `classifier.py` (pattern data), `semantic_classifier.py` (aux call), `intent_classifier.py` (intent), `features/detection/semantic_judge.py` (R22 tier 2). Plus `trigger_cascade.py` and `post_guards.py` as further entry points. | module docs |
| **D6** | **Two banner systems, both live.** `debug_banner.py` (661 LOC, root) and `features/banners/*` (3,000+ LOC, 6 modules) both build/own banners. `debug_banner` is referenced from **80 sites across 12 modules** (16 in `completion_audit.py`, 9 in `api/commands_config.py`, 5 in `anchor_exec.py`, …) — it is not dead code; retiring it is a call-site migration, not a delete. | grep `debug_banner` (80 refs, 12 modules) |
| **D7** | **One lane's code looks like another's.** `decision.py` (6.6k) contains the goal/milestone/options/weights, frame and envelope builders while `decision_midturn.py` (2.7k) holds the seam; `anchor_exec.py` (3.1k) and `completion_audit.py` (4.0k) both belong to frontier but neither name says "frontier". | module docs |
| **D8** | **Knob getters are scattered.** `pre_render.py` alone exposes 14 owner-side getters (`frame_style`, `injection_shape`, `ceiling_s`, `gate_wait_s`, …); similar getters exist inside `decision.py`, `decision_midturn.py`, `anchor_chain.py`, `completion_audit.py`. There is no per-lane `knobs` module and no typed accessor pattern. | module inventories |
| **D9** | **Docs are half-historical.** 42 markdown files in `docs/` (7,499 lines) of which ~25 are dated review artefacts (`P28-*`, `P29-*`, `P30-*`, `P6-*`, `P9-*`, `M40-13_DEPLOY`); plus 41 `reviews/` directories; root carries 8 dated review files (`P28-34_FINAL_REVIEW.md`, …) and 3 stale `CHANGELOG_R12*` files. The living set is `architecture.md`, `mechanisms.md`, `module-map.md`, `lanes.md`, `operator-guide.md`, `EMIT-SPEC.md`, `BANNER-SPEC.md`, `README.md`. | `ls docs` |
| **D10** | **Tests are a 458-file, 89k-line mirror of history, not of the code.** Legacy baseline at M105: 238 failed / 121 errors (stale swap-contract assertions, old banner cells, and a zero-network guard that trips on local-shim curl). | M105 baseline |
| **D11** | **Emit path is spread over 4 owners**: `features/banners/frame.py` frames, `emit_fields.py` discretises, `turn_record.lifecycle` records, and the call sites in `gate/orchestration.py` + `gate/registration.py` decide. A lane's material is composed in three different places. | import edges |
| **D12** | **Dev instruments live inside the package.** `tools/` (10 modules), `scripts/` (12), `benchmarks/` (3) are importable by production code — `core/turn_provenance.py` proves it. | §1.3 |

---

## 2. Target architecture

### 2.1 Design rules (each one enforceable by a test or a lint)

1. **One config source**: `kernel/config/schema.py` is the only declaration of a
   knob. `plugin.yaml.config_schema` is GENERATED from it; `docs/config-reference.md`
   is generated from it. A pin fails on drift in either direction.
2. **Knobs are typed objects, not dict lookups**: each lane owns
   `lanes/<lane>/knobs.py` returning a frozen dataclass built through
   `kernel.config.access.get(path)` (unknown path → typed default + telemetry).
   No bare numeric literals for thresholds anywhere in `lanes/` or `pipeline/`.
3. **Layers are one-directional**: `kernel` → `pipeline` → `lanes` → `harness` →
   `surfaces`. `kernel` imports nothing from above. `lanes/*` may import
   `pipeline/*` and `kernel/*` but no other lane. Enforced by
   `tests/test_import_graph.py` (wraps the `.importlinter` contract already in
   the repo).
4. **One lane = one vertical slice** with a fixed file set (§2.3).
5. **One emit path**: `pipeline/emit/frame.py` frames, `emit_fields.py`
   discretises, `banner.py` records; a lane never builds its own banner string
   and never writes to the delivery body.
6. **One detection surface**: `pipeline/detect/registry.py` lists detectors in
   one ordered table; every detector is a pure function `(facts) -> Verdict`.
7. **Dev instruments outside the importable package**: `tools/`, `scripts/`,
   `benchmarks/` must not be imported by package code (pin).
8. **Standardized filenames** (§2.3): a reader must be able to open
   `lanes/<lane>/lane.py` in any lane and know where to look for the knobs,
   prompt, render and acceptance.

### 2.2 Target tree (annotated)

```
<repo root>                      # = the plugin directory (hermes_router)
├── plugin.yaml                  # generated config_schema block; hooks/tools declared by hand
├── README.md                    # what it is, the three lanes, the config, how to run docs checks
├── CHANGELOG.md
├── CONTRIBUTING.md  LICENSE  SECURITY.md  INSTALL.md
├── docs/
│   ├── architecture.md          # normative layers + invariants (rewritten to match §2)
│   ├── mechanisms.md            # the request→decision→delivery walk, per seam
│   ├── emit-spec.md             # EMIT-SPEC + BANNER-SPEC merged; RENDER/1 · BANNER/1 · EMIT-FIELDS/2
│   ├── lanes.md                 # the registry + each lane's contract, knobs, fields
│   ├── operator-guide.md
│   ├── config-reference.md      # GENERATED from schema.py
│   ├── module-map.md            # GENERATED from the AST (one row per module)
│   └── archive/                 # dated review artefacts moved here (P28-*, P29-*, P30-*, M40-13_DEPLOY, …)
├── hermes_router/               # <-- NOT a new nesting: the root IS the package today,
│   ...                          #     see §2.4 for the mapping — this box only shows target
├── kernel/
│   ├── config/   schema.py  access.py  writer.py  generate.py
│   ├── state/    store.py  canonical.py  lease.py  ledger.py  inbox.py
│   ├── telemetry/ log.py  isolate.py  swallow.py  work_signal.py
│   └── contracts/ turn.py (TurnProvenance)  facts.py (DeliveryFacts)
│                  decision.py (Decision)  errors.py  ports.py (Protocols)
├── harness/
│   ├── hooks.py           # the four hooks + two middleware: names → callables only
│   ├── wiring.py          # registration: build kernel, register lanes, install
│   ├── seam_llm_request.py     # PRE
│   ├── seam_llm_execution.py   # MID
│   ├── seam_llm_output.py      # POST
│   ├── seam_terminal_output.py # decision midturn
│   ├── seam_tool_call.py
│   └── seam_turn_close.py
├── pipeline/
│   ├── orchestrate.py     # the one on_* orchestrator body (from gate/orchestration.py + registration.py)
│   ├── detect/
│   │   ├── registry.py    # ORDERED detector table (was rule_table.py)
│   │   ├── domain_gate.py  denial_class.py  softening.py  structural.py
│   │   ├── semantic.py (semantic_judge + classifier.py)  intent_judge.py
│   │   ├── attestation.py  declaration.py  deferred.py
│   │   ├── complexity.py  risk.py  normalise.py
│   │   └── patterns/ engine.py  packs/
│   ├── route/
│   │   ├── cascade.py     # route_gate.py
│   │   ├── budget.py      # consult_budget.py
│   │   └── caps.py        # routing_caps.py
│   ├── deliver.py         # delivery_decision.py (the D-table, unchanged semantics)
│   ├── integrity.py       # delivery_integrity.py + echo_guard.py
│   └── emit/
│       ├── frame.py  fields.py  banner.py  provenance.py  element.py
│       └── (debug_banner.py retires here — see D6)
├── lanes/
│   ├── registry.py        # LaneSpec / LaneContract — pure data, imports nothing but kernel
│   ├── builtins.py
│   ├── uncensored/  lane.py  knobs.py  prompt.py  render.py  template.py
│   │                tools.py  accept.py  carry.py
│   ├── frontier/    lane.py  knobs.py  anchor.py  consult.py  audit.py  povs.py  mindset.py
│   └── decision/    lane.py  knobs.py  midturn.py  extract.py  quality.py
│                    sources.py  signatures.py  miner.py
├── prompts/               # shared text assets (lane-independent)
│   ├── frames.py  persona_card.py  method_card.py  instinct_frame.py
│   └── refusal_doctrine.py
├── surfaces/
│   ├── tools.py           # router_status / router_control
│   └── commands/{core.py,config.py,diag.py,runtime.py}
├── tools/                 # dev instruments — NEVER imported by package code
│   ├── gen_config_schema.py  gen_module_map.py  docs_drift_check.py
│   ├── gate_classify.py  baseline_check.py  verify_fleet_sync.py
│   └── detcorpus/
├── benchmarks/
└── tests/                 # mirrors the tree: tests/kernel/ tests/pipeline/ tests/lanes/uncensored/ … tests/emit_schema/
```

### 2.3 Standardized file names (a lane)

Every lane directory holds the same set; absent = the lane has no such concern,
not "some other name was used":

| file | responsibility |
|---|---|
| `lane.py` | the `LaneSpec` declaration + the one entry the pipeline calls |
| `knobs.py` | typed knob dataclass for this lane; the only place keys are read |
| `prompt.py` | every string this lane sends to a model |
| `render.py` | build the lane's render body (the `RENDER/1` pre-block) |
| `accept.py` | measure whether the delivered body used the render |
| `extract.py` | parse a model response into the lane's structured result |
| `quality.py` | pure predicates over the lane's own output |
| `carry.py` | state the lane hands to the next turn |

Pipeline files: one concept per file, name = concept (`frame.py`, `fields.py`,
`deliver.py`, `cascade.py`). No file may declare `def`s for two concepts.

### 2.4 Mapping (current → target), by cluster

- `core/state.py` → `kernel/state/store.py`; `core/canonical.py` →
  `kernel/state/canonical.py`; `session_lease.py` → `kernel/state/lease.py`;
  `core/usage_ledger.py` + `core/routing_caps.py` → `kernel/state/ledger.py`
  (two ledgers behind one API); `render_inbox.py` → `kernel/state/inbox.py`.
- `core/schema.py` → `kernel/config/schema.py`; `core/config_access.py` →
  `kernel/config/access.py`; `api/config_writer.py` → `kernel/config/writer.py`;
  `scripts/gen_config.py` → `kernel/config/generate.py` +
  `tools/gen_config_schema.py`.
- `core/telemetry.py` → `kernel/telemetry/log.py`; `bypass_watch.py`,
  `advisory_consumption.py`, `work_signal.py` → `kernel/telemetry/`.
- `core/turn_provenance.py`, `core/delivery_decision.py` (the `DeliveryFacts`
  dataclass only) → `kernel/contracts/`.
- `features/detection/*` → `pipeline/detect/*`; `classifier.py` merges into
  `pipeline/detect/semantic.py`; `trigger_cascade.py` → `pipeline/detect/registry.py`;
  `post_guards.py` (classifier side) → `pipeline/detect/`, (guard side) →
  `pipeline/integrity.py`.
- `features/banners/{frame,emit_fields,turn_record,lifecycle,render}.py` →
  `pipeline/emit/{frame,fields,banner,provenance}.py`; `debug_banner.py` dies
  (D6) or becomes `pipeline/emit/banner_legacy.py` deleted in a later pass.
- `route_gate.py` → `pipeline/route/cascade.py`; `consult_budget.py` →
  `pipeline/route/budget.py`; `features/detection/rule_table.py` →
  `pipeline/detect/registry.py`.
- `pre_render.py` → `lanes/uncensored/{lane,knobs,prompt,render}.py`;
  `unc_template.py` → `lanes/uncensored/template.py`; `unc_tools.py` →
  `lanes/uncensored/tools.py`; `assimilation.py` → `lanes/uncensored/accept.py`;
  `reask.py` → `lanes/uncensored/carry.py`; `router.py` →
  `lanes/uncensored/render.py` (the chain caller).
- `anchor_chain.py` + `anchor_exec.py` → `lanes/frontier/anchor.py` (2 files,
  one concern: resolve + call); `completion_audit.py` →
  `lanes/frontier/audit.py`; `complexity.py` → `pipeline/detect/complexity.py`;
  `risk.py` → `pipeline/detect/risk.py`; `povs.py` → `lanes/frontier/povs.py`;
  `mindset*.py` → `lanes/frontier/mindset.py`.
- `decision.py` → split: envelope/frame builders → `lanes/decision/lane.py`,
  option extraction → `lanes/decision/extract.py`, quality →
  `lanes/decision/quality.py`; `decision_midturn.py` →
  `lanes/decision/midturn.py`; `decision_signatures.py` →
  `lanes/decision/signatures.py`; `decision_miner.py` → `miner.py`;
  `fork_sources.py` + `reflex_weights.py` → `sources.py`;
  `reflex_lane.py` → `lanes/decision/lane.py` (the advisory carrier).
- `api/*` → `surfaces/*`; `gate/orchestration.py` + `gate/registration.py` →
  `harness/` (entry points) + `pipeline/orchestrate.py` (body) — this is the
  single largest split in the plan (7,540 LOC into three owned files).
- `router_core.py` → `pipeline/orchestrate.py` helpers + `lanes/*/render.py`.

### 2.5 Config model (answers "use plugin.yaml")

- **single source**: `kernel/config/schema.py` (`Key(path, type, default,
  nullable, control_writable, legacy_of, owner_lane)`).
- **generated**: `plugin.yaml.config_schema` (manifest-visible), and
  `docs/config-reference.md`. CI pin: regenerate → no diff.
- **owns**: every key gains an `owner_lane` (`uncensored|frontier|decision|core|surfaces`)
  so the knob's home is answerable from the manifest.
- **read**: only `kernel.config.access.get(path)`; a lane reads its own
  `knobs.py` dataclass. Raw dict access (`cfg.get(...)`) is banned in
  `lanes/` and `pipeline/` by a pin.
- **write**: only `kernel/config/writer.py` — caps raise-only, route logging
  and loop guard untouchable (unchanged contract).

### 2.6 Project knowledge (repo JSONL standard, adopted in S1)

The fleet standard, read from `github.com/goranjovic55/LOGReport` at HEAD:
`project_knowledge.json` (JSONL, schema v4.0) + `.github/scripts/knowledge.py`
(generator + CLI, 2,049 lines) + `.github/skills/knowledge/SKILL.md` (doctrine).
hermes_router has none of it today (`.github/` holds only `ISSUE_TEMPLATE/` and
`workflows/ci.yml`) — this is an S1 deliverable, not an assumption.

**Shape — one JSON object per line, `type` discriminator.** File keeps the name
`project_knowledge.json` in every repo; the content is JSONL (a single
`json.load()` fails with "Extra data").

Header lines, emitted first in this fixed order:

| line | type | fields |
|---|---|---|
| 1 | `hot_cache` | `version`, `generated`, `description`, `top_entities[<=30]`, `entity_refs{name→path}`, `common_answers{}`, `quick_facts{}` |
| 2 | `domain_index` | `backend[]`, `frontend[]`, `backend_entities{}`, `frontend_entities{}` |
| 3 | `change_tracking` | `file_hashes{}`, `last_updated` (staleness) |
| 4 | `gotchas` | `issues` = **dict** keyed by `problem[:50]` → `{problem, solution, source (date_id_slug), applies_to[<=5], entity_refs{}}` |
| 5 | `interconnections` | `backend_chains`, `frontend_chains`, `chain_count` |
| 6 | `session_patterns` | `patterns{name:{trigger, preload_*, probability}}`, `pattern_count` |

Then: layer entities (`KNOWLEDGE_GRAPH` root, weight 1000, then `HOT_CACHE`,
`DOMAIN_INDEX`, …), layer relations (`has_layer`, `has_module`, `caches`,
`has_gotcha`), code entities **sorted by weight**, then code relations.

- `entity` — `{type, name, entityType, observations[<=10], weight}`. Observations
  are mechanical: weight, docstring (120 ch), `Located at: <path>`, exports, LOC,
  classes, functions, domain/layer.
- `relation` — `{type: "relation", from, to, relationType}`; types in the
  reference file: `imports`, `calls`, `extends`, `has_layer`, `caches`,
  `has_module`, `has_gotcha`, `contains_orphan`.
- Query order (SKILL.md): `hot_cache` → `gotchas` → `domain_index` → layer
  relations → `knowledge.py --query` → read the file (last resort). Session start
  is `head -100 project_knowledge.json` **once** (~15 KB, holds the lookup data).
  Update at session end: `knowledge.py --update` (also `--suggest`, `--dry-run`,
  `--analyze`, `--generate`).
- Constants in the generator: `HOT_CACHE_SIZE = 30`, `MAX_GOTCHAS = 30`.

**Defect in the reference file — do not copy it.** LOGReport's `SKIP_DIRS` has
`.venv` but not `.venv-build`, so 523 of the 787 entities that carry a path
(66%) are `site-packages` vendor noise; only 264 are project code. Ours is
scoped to the package directories (`hermes_router/`, `tests/` optional) and
excludes `.venv*`, `site-packages`, `dist`, `build`, `__pycache__`.

**Adoption (S1).** Entities = the 147 modules; relations = the AST import edges
already measured (`.importlinter` + the inventory pass); `gotchas` seeded from
our measured defect records (D1–D12, the baseline reds); `change_tracking.file_hashes`
checked in CI so a stale knowledge file fails the gate. The generator stays
stdlib-only so it runs without pytest.

**Not the standard — do not emit:** the older single-object shape still sitting
in `valmet-vendor` (9 keys incl. `file_inventory`, `lane`) and in
`worktree`/`cifixwt` (7 keys). Legacy variant, not a second format.

---

## 3. Delta paydown order (each step is a separate commit + gate)

| step | what | risk | gate |
|---|---|---|---|
| **S0** | docs pass: rewrite `architecture.md`, `module-map.md`, `mechanisms.md`; move dated review artefacts to `docs/archive/`; delete stale root review files + `CHANGELOG_R12*`; update `README.md` to the §2 layers | none (docs only) | `docs_drift_check` + module-map regeneration diff |
| **S1** | config truthing (D1): add `owner_lane`; generate `plugin.yaml.config_schema` from `schema.py`; add the drift pin; generate `docs/config-reference.md`; **add `project_knowledge.json` (JSONL, §2.6) + `.github/scripts/knowledge.py` generator + staleness pin** | low (generated only) | pin: generated == committed; 212 keys present; knowledge generator idempotent; `change_tracking.file_hashes` clean |
| **S2** | mechanical moves (D2, D3, D12, D11 partial): move files into target packages keeping `__init__` re-export shims so no importer breaks; delete the three root shim modules after the last importer is moved | low-medium | full suite name-diff vs base: zero new reds |
| **S3** | lane verticalisation (D7, D8): per-lane `knobs.py` + entry rename; move `decision.py` split; move anchor/audit under `frontier/` | medium | pins for each lane's public entry + suite delta |
| **S4** | dedupe (D5, D6): one detection registry; retire `debug_banner.py`; merge the 4 classifier surfaces into `pipeline/detect/{semantic,intent,structural}.py` | medium | behaviour battery (emit audit) before/after |
| **S5** | orchestration split (the 7.5k-file pair) → `harness/` + `pipeline/orchestrate.py`; L0→up imports removed | high | full suite + live shadow canary all three lanes |
| **S6** | test tree mirror + legacy red cleanup (D10): move tests to mirror the package; delete stale swap-contract tests; allowlist the shim host in the zero-network guard | medium | baseline: red set shrinks monotonically, no new reds |

Rule for every step: **pins bite at base**, **zero new reds vs the pre-step
tree**, and a shadow canary before anything touches the fleet.

---

## 4. What this proposal did NOT verify

- No runtime call-path trace was taken: the cluster mapping is read from module
  docstrings + import edges, not from live profiling.
- The counts (212 / 93 keys, 147 modules, 84,437 LOC) are from `f50dee8` and a
  single AST pass; `tests/`, `reviews/`, `docs/` excluded from the LOC total.
- The D6 "two banner systems" claim is structural (both exist); whether
  `debug_banner.py` still has a live caller was not traced.
- No estimate was made of how much of the legacy suite red is caused by each
  target move; S6 needs its own measurement.
