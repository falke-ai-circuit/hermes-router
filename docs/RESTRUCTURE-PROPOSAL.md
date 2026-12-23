# RESTRUCTURE PROPOSAL — hermes_router

Status: **proposal r7, not applied.** Base: `2edc30d` (= code `f50dee8`, version
6.32.0). This document is the design anchor for branch `restructure/v7`.

Revision log

| rev | what changed |
|---|---|
| r1 (`2edc30d`) | first measured pass: size map, target tree, deltas D1–D12, steps S0–S6 |
| r2 | closes review round 1: analyst re-measurement corrections (totals, D3, D6, D12, D10, rule-3 test that does not exist), reviewer blocking findings F1–F7 (layer edge table, S4 split, docs-drift blindness, missing pins, portability), architect plan (branch/version, milestone gates, parity tiers, per-lane file tiers, classifier non-merge) |
| r3 | closes review round 2 (N1–N11): rule 3 = direct-edge `forbidden` contracts (no `layers`), baseline re-measured 40+7, drift-check regex + negative control, two dev-import sites + allowlist, coverage 94/136 + Appendix A, E9–E14 edge-by-edge, §2.8 with step+owner, version criterion, S3b parity harness, §1.1 numbers on one convention |
| r4 | closes review round 3: S5 `layers` clause deleted, boundary count fixed to four, pre-commit/mypy wired into `scripts/ci.sh` at S0, D9 counts re-measured, §2.2 tree regenerated from §2.4 + Appendix A (incl. the six named modules that had no destination), E15 (kernel→pipeline reason tokens), `prompts/` data-layer rule enforced, S4a gate lists all seven quantities, composition-root pin |
| r5 | closes review round 4: `persona_card`/`instinct_frame` → `kernel/contracts/` (no illegal edges; callers listed), D9/D14 pipes escaped and counted at base `2edc30d`, §1.2 says 25 dev, `scripts/*.py` move ordered in S2 while `scripts/*.sh` stay, mypy out of pre-commit (ci.sh only, empty list at S0), six more named modules given destinations, E-table re-ordered, S5 names E8/E10/E13 |
| r6 | closes review round 5 (N1–N9): Appendix A `instinct_frame` row, `core/decisions.py` + `core/delivery_integrity.py` destinations and tree lines, S2 rewrites `scripts/{ci.sh,gate.sh}` paths + gate runs `bash scripts/ci.sh`, §1.2/Appendix A wording, full caller list, root-module prefixes, §2.8 label, milestone-table columns |
| r7 (this) | closes review round 6 (C1): the `persona_card`/`instinct_frame` caller count reads **eleven files, fifteen sites** (four module-level, eleven function-local), matching the enumeration and the AST |

Measured 2026-12-22 on `2edc30d`, Python 3.14.9, pytest 9.2.0, full `tests/`
with `-m "not live"` unless stated. Counts below are re-measured; r1's totals
had arithmetic and window errors and are corrected here.

---

## 1. What the tree is today (measured)

### 1.1 Size map

| area | modules | LOC |
|---|---:|---:|
| repo root (flat modules + `__init__.py`) | 57 + 1 | 46,061 |
| `core/` | 21 | 10,312 |
| `features/` | 25 | 9,319 |
| `gate/` | 4 | 7,642 |
| `api/` | 7 | 3,407 |
| `scripts/` | 12 | 2,384 |
| `passes/` | 4 | 1,939 |
| `tools/` | 10 | 1,427 |
| `benchmarks/` | 3 | 1,247 |
| `lanes/` | 3 | 571 |
| **package non-test total** | **147** | **84,309** |
| `tests/` | 458 files | 89,449 |

- Subpackages hold 38,248 / 84,309 = **45.4%** of the code; the flat root holds the rest.
- **19 files are ≥1,000 lines and hold 42,984 LOC = 51.0%** of the package.
  Heaviest (one convention for every number here: `len(f.read().splitlines())`):
  `decision.py` 6,645 · `gate/orchestration.py` 5,342 ·
  `completion_audit.py` 3,959 · `anchor_exec.py` 3,077 ·
  `decision_midturn.py` 2,723 · `route_gate.py` 2,436.
- **Four classifier entry points — not a name collision**: `classifier.py` /
  `semantic_classifier.py` / `intent_classifier.py` /
  `features/detection/semantic_judge.py` differ in failure semantics and cost
  (D5). The one real name collision is structural: `dispatcher_pre.py` (root
  shim) vs `passes/dispatcher_pre.py`.
- 147 counts `__init__.py` files; the module count excluding `__init__` is **136**.

### 1.2 Functional inventory

Name-set intersection over the 136 non-`__init__` modules: **94 named in the
table, 42 unnamed = 12,101 LOC (14.4%)**. All 42 are listed with a destination in
**Appendix A**. **25** of them are dev instruments (`tools/detcorpus/` 10, `benchmarks/` 3,
`scripts/*.py` 11 — which move to `tools/` at S2 — and `lane_certify.py`); none
are package modules.
`features/envelope/*` maps to `pipeline/emit/envelope.py` (§2.4).

| cluster | modules today | function |
|---|---|---|
| **config** | `core/schema.py`, `core/config_access.py`, `api/config_writer.py`, `scripts/gen_config.py`, `passes/dispatcher_knobs.py`, `core/endpoint_authority.py`, `core/provider_derivation.py` | typed key inventory (212 `Key` rows), readers, atomic writer, example generator |
| **state / ledgers** | `core/state.py`, `core/canonical.py`, `core/decisions.py`, `core/usage_ledger.py`, `core/routing_caps.py`, `core/session_store.py`, `session_lease.py`, `render_inbox.py`, `suggestions.py`, `consult_budget.py` | in-process state, persisted turn rewrite, ledgers, caps, leases |
| **telemetry** | `core/telemetry.py`, `bypass_watch.py`, `work_signal.py`, `advisory_consumption.py` | route log, isolation, swallow counter, work predicate |
| **detection** | `features/detection/{domain_gate,denial_class,softening,structural,semantic_judge,intent_judge,attestation,declaration,deferred_intent,rule_table,normalise}`, `classifier.py`, `trigger_cascade.py`, `post_guards.py`, `risk.py`, `complexity.py`, `flinch_reason.py` | PRE domain gate, POST denial/softening/attestation, complexity + risk, rule table |
| **routing** | `route_gate.py`, `features/detection/rule_table.py`, `lanes/registry.py` | cascade decision, lane contracts |
| **delivery decision** | `core/delivery_decision.py`, `core/delivery_integrity.py`, `echo_guard.py` | the ONE deliver-vs-replace point, transcript == delivery, echo strip |
| **emit** | `features/banners/{frame,emit_fields,lifecycle,turn_record,render,kinds}.py`, `features/envelope/*`, `debug_banner.py`, `render_payload.py`, `provenance_footer.py`, `element_citation.py` | RENDER/1 + BANNER/1 framing, EMIT-FIELDS/2 schema, lifecycle, provenance |
| **lane: uncensored** | `pre_render.py`, `router.py`, `router_core.py`, `unc_template.py`, `unc_tools.py`, `assimilation.py`, `reask.py`, `persona_card.py`, `method_card.py`, `refusal_doctrine.py` | PRE render, acceptance measurement, re-ask |
| **lane: frontier** | `anchor_chain.py`, `anchor_exec.py`, `completion_audit.py`, `povs.py`, `mindset.py`, `mindset_note.py`, `frames.py` | complexity consult, anchored call, completion audit |
| **lane: decision** | `decision.py`, `decision_midturn.py`, `decision_extract.py`, `decision_head.py`, `decision_log.py`, `decision_miner.py`, `decision_signatures.py`, `reflex_lane.py`, `reflex_weights.py`, `fork_sources.py` | midturn advisory, option extraction/quality, signatures, mining |
| **surfaces** | `api/{router_tools,commands,commands_config,commands_diag,commands_runtime}.py` | `router_status` / `router_control` / `/router …` |
| **harness** | `__init__.py`, `gate/orchestration.py`, `gate/registration.py`, `gate/turn_close.py`, `passes/dispatcher_pre.py`, `passes/dispatcher_post.py`, `passes/dispatcher_knobs.py` | Hermes hook wiring and the `on_*` orchestrators |

### 1.3 Layer model: claimed vs real (re-measured)

Docstrings claim five layers: L0 `core/`, L1 `features/`, L2 `passes/`,
L3 `gate/`, L4 `api/`. Real edges that violate it:

**L0 imports up (4, all deferred inside functions):**

1. `core/delivery_decision.py:349` → `features.detection.attestation`
2. `core/delivery_decision.py:818` → `features.detection.denial_class` *(missed in r1)*
3. `core/delivery_integrity.py:292` → `gate.registration.RENDER_SECTION_SEP`
4. `core/turn_provenance.py:322` → `tools.skill_provenance` — **an external Hermes
   module, not this repo's `tools/`** (r1 read it as repo code; see D12)

**`features/*` → `lanes`: 5 modules** (r1 said 6) —
`detection/rule_table.py:151`, `detection/domain_gate.py:42`,
`patterns/engine.py:101`, `banners/turn_record.py:30`, `envelope/unified.py:53`.

**7 further direct upward edges already recorded in `.importlinter`:**
`gate/registration.py:39` → 6 `api/*` modules; `passes/dispatcher_pre.py:36` →
`api.router_tools`.

**`lanes/builtins.py`**: imports `lanes.registry` at line 17, and opens
`features/patterns/packs/lane-phrases.json` at import time (line 37, **unguarded**)
— a lane reading a `features/` asset at import is a layer inversion and a crash
surface.

**`router_core.py`** imports `lanes.registry`, `passes`, `route_gate`;
`completion_audit.py` and `anchor_exec.py` import `router_core`; `completion_audit.py`
imports `gate.orchestration`. That is a **pipeline ↔ lanes cycle** plus a
**lanes → harness edge** — neither appears in r1's leak list.

**Enforcement today (measured, not assumed):**
`.importlinter` is 8 `forbidden` contracts with `allow_indirect_imports = True`.
Its own header records that a transitive `layers` contract reports 11 illegal
pairs / 45 routes at `e846ae9` and is still broken with the hub exempted. There is
**no `tests/test_import_graph.py`** (r1 cited one). `scripts/ci.sh` runs
`lint-imports` directly.

### 1.4 The deltas (evidence-backed; r1 rows corrected)

| # | delta | evidence |
|---|---|---|
| **D1** | **Config has two sources of truth.** `core/schema.py` has **212** typed keys; `plugin.yaml config_schema` declares **93**. 119 live keys are undeclared in the manifest; nothing generates one from the other. | `len(SCHEMA)==212`, `len(config_schema)==93` |
| **D2** | **The root is a flat namespace of 57 modules (46,061 LOC).** | §1.1 |
| **D3** | **Names duplicated across the layer split** — *not* "twenty modules": three root re-export shims (`dispatcher_pre.py`, `dispatcher_post.py`, `dispatcher_knobs.py`, 20 lines each) beside `passes/*`, and `render_payload.py`'s `render_decision_banner` **function** (line 239) beside `features/banners/*`. 4 collisions. | line counts, def location |
| **D4** | **Layering leaks**: 4 L0-up, 5 `features→lanes`, 7 documented upward edges, the `router_core` cycle (§1.3). | line refs above |
| **D5** | **Four classifier entry points with different failure semantics and cost**: `classifier.py` (pattern data), `semantic_classifier.py` (aux call), `intent_classifier.py` (intent verdict), `features/detection/semantic_judge.py` (tier-2 judge). Plus `trigger_cascade.py` and `post_guards.py`. | module docs |
| **D6** | **Banner text has two producers, both live.** `debug_banner.py` (**660** LOC, root) and `features/banners/*` (6 modules). `debug_banner` is referenced **148 times in 27 package files** (142 lines; root-only 66 / 11 files; per-file spot values: `completion_audit.py` 16, `api/commands_config.py` 9, `anchor_exec.py` 5). Not dead: `decision.py` derives `DELIVERED_MARK` from it (`_delivered_mark()`), `anchor_exec.py` calls `_dbf.format_banner`. Retiring it changes emitted bytes → semantics, not dedupe. | grep counts |
| **D7** | **One lane's code looks like another's.** `decision.py` (6.6k) holds goals/options/weights/frames plus persisted-store access (`_db_path`, `_fts_precedents`) and hourly breaker counters — not a pure lane file. `anchor_exec.py` and `completion_audit.py` are frontier but neither name says so. | module docs |
| **D8** | **Knob getters scattered.** `pre_render.py` exposes 14 owner-side getters (`frame_style`, `injection_shape`, `ceiling_s`, `gate_wait_s`, …); similar getters live in `decision.py`, `decision_midturn.py`, `anchor_chain.py`, `completion_audit.py`. No per-lane `knobs` module, no typed accessor. | module inventories |
| **D9** | **Docs are half-historical.** Counted at base `2edc30d`: 43 `docs/*.md`, 7,635 lines; 39 `reviews/` dirs; **7** dated review files at root (`ls *REVIEW*.md \| wc -l`); 2 `CHANGELOG_R12*` (`R12`, `R12b`) plus `CHANGELOG_R13.md`. Living set: `architecture.md`, `mechanisms.md`, `module-map.md`, `lanes.md`, `operator-guide.md`, `EMIT-SPEC.md`, `BANNER-SPEC.md`, `README.md`. | `ls docs` |
| **D10** | **Tests mirror history, not the code** (458 files, 89,449 LOC). The live baseline is **`tests/baseline_failures.txt`** — measured at HEAD with `baseline_check.read_baseline()`: **40 required + 7 optional = 47 pinned ids, 0 errors**. Its top comment still says "21 red = 9 required + 12 optional" (the 2026-10-31 R78-U M9 re-pin); the file was re-pinned three times after that (M34-19, M36-03 which added 36 required rows, M40-12) — so "only shrinks" is **false**; the rule is **net required-red may not grow** and an addition needs a cited dead id plus a reviewer countersign. Checked by **`scripts/baseline_check.py`** (failure-set equality, junit diff, exit 0/1). r1's "M105: 238 failed / 121 errors" is history, not a gate. The zero-network guard (`tests/conftest.py:201`) is a **standing invariant**, not legacy debt; allowlisting the shim host is a policy decision, not cleanup. | baseline files |
| **D11** | **Emit path spread over 4 owners**: `features/banners/frame.py`, `emit_fields.py`, `turn_record.lifecycle`, and the decision call sites in `gate/orchestration.py` + `gate/registration.py`. | import edges |
| **D12** | **Dev-instrument imports exist — 2 sites, not 0 and not 10.** An AST scan (a column-0 grep misses in-function imports) finds `core/turn_provenance.py:322` → `tools.skill_provenance` and `api/router_tools.py:498` → `from tools import approval_context`; both are the **external** Hermes `tools` package. Repo `tools/` (10 modules under `detcorpus/`, no `__init__.py`) is imported by nothing — but it sits on the package root, so after S2 a bare `import tools` from package code can bind the repo directory and **shadow the external package E4 depends on**. | AST import scan; `ls tools` |
| **D13** | **Import enforcement is blind**: 8 `forbidden` contracts, `allow_indirect_imports = True`, the recorded broken `layers` contract, no test wrapper. | `.importlinter`, `scripts/ci.sh` |
| **D14** | **`scripts/docs_drift_check.py` matches only `core\|features\|passes\|gate\|api\|lanes` paths** → once modules move to `kernel/ pipeline/ harness/ surfaces/`, the check reports OK while every new path is invisible. | script |
| **D15** | **No tag anchors the base**: latest tag is `v6.30.1`; 6.32.0 has no tag on disk. | `git tag` |
| **D16** | **`/opt/data/plugins/hermes_router` is a shared stale copy at 6.19.5** while the 11 profiles run 6.32.0 — it must never be the A side of a parity comparison. | version files |

---

## 2. Target architecture

### 2.1 Design rules — each backed by a mechanism that exists

1. **One config source.** `kernel/config/schema.py` declares every knob;
   `plugin.yaml.config_schema` and `docs/config-reference.md` are GENERATED from
   it. Pin: regenerate → `git diff --exit-code`, plus two-way key/type/default
   equality between manifest and SCHEMA.
2. **Typed knobs.** Each lane owns `lanes/<lane>/knobs.py`, a frozen dataclass
   built through `kernel.config.access.get(path)`. Raw dict access (`cfg.get`) is
   banned in `lanes/` and `pipeline/` by a pin.
3. **Layers are one-directional — stated as a DIRECT-EDGE invariant**: a module
   may import only from its own layer or from a layer to its left
   (`kernel` ← `pipeline` ← `lanes` ← `harness` ← `surfaces`; `prompts/` is a
   data layer, importable from any layer because it imports nothing but kernel
   contracts). **Enforcement is `forbidden` contracts, one per layer boundary,
   rewritten against the §2 paths, `allow_indirect_imports = False`** — import-linter's `layers`
   type cannot express this ladder and the repo's own record shows it
   unreachable (11 illegal pairs / 45 routes at `e846ae9`; 4 illegal pairs / 5
   routes left with every hub edge neutralised). Transitive reachability is
   reported informationally and carried as **D13 debt with an owner**
   (architect), never as a gate condition. Run by `scripts/ci.sh`. Every
   today-violating edge has a named owner in the table below; the contract fails
   until its owner's step lands.
4. **One lane = one vertical slice** with a two-tier file set (§2.3).
5. **One emit path** (already true for the delivered body: no-swap + EMIT-FIELDS/2
   compose means no lane writes the body — freeze it) **and one banner-text
   producer** (`features/banners/turn_record._render_cells`→`pipeline/emit/banner.py`)
   as a *separate, later* goal (§3 S4b).
6. **One detection registry**: `pipeline/detect/registry.py` is an ordered table of
   pure `(facts) -> Verdict` entries. The four classifier modules stay separate
   (their difference is failure semantics and cost, not subject) and are unified
   by registry entry + one `Verdict` type.
7. **Dev instruments outside the importable package** (`tools/`, `scripts/`,
   `benchmarks/`): AST-based pin with an explicit, reviewed exemption list
   (`tools/no_dev_imports_allowlist.txt`, one row per site + reason) covering
   exactly the two sites in E4; and the repo `tools/` directory must never
   become an importable name (§D12 shadowing).
8. **Reserved names, not forced existence** (§2.3): an empty placeholder is a lie;
   a generated lane table declares which reserved files a lane omits.
9. **Never nest the package.** Repo root stays the importable package (§2.2) and
   `.importlinter root_packages = hermes_router` with `sys.path` = parent of the
   plugin dir stays true.
10. **Fail-open has an exit path per seam**, named in a test: any seam raising
    must deliver the unmodified body, never drop the turn (§2.7).

**Edge table — every violation, its owner, its resolution, its step**

| # | edge today | resolution | owner | step |
|---|---|---|---|---|
| E1 | `core/delivery_decision.py:349` → `features.detection.attestation` | both become `pipeline/` (`deliver.py` → `detect/attestation.py`): same layer, edge allowed | pipeline | S2 |
| E2 | `core/delivery_decision.py:818` → `features.detection.denial_class` | as E1 (`deliver.py` → `detect/denial_class.py`) | pipeline | S2 |
| E3 | `core/delivery_integrity.py:292` → `gate.registration.RENDER_SECTION_SEP` | move the constant to `kernel/contracts/format.py`; `gate` re-imports it from kernel | kernel | S2 |
| E4 | `core/turn_provenance.py:322` → `tools.skill_provenance`; `api/router_tools.py:498` → `from tools import approval_context` (both the **external** Hermes `tools`) | keep both as guarded optional imports (`try/except ImportError`); both named in the exemption allowlist; no `__init__.py` in repo `tools/`, and the pin fails if a package module imports the repo directory | kernel | S2 |
| E5 | 5 × `features/*` → `lanes` (rule_table, domain_gate, patterns/engine, banners/turn_record, envelope/unified) | move the lane contract *data* (`LaneSpec` ids, `SEAM_IDS`, contract-kind vocabulary) to `kernel/contracts/lane.py`; `lanes/registry.py` imports it from kernel | kernel | S3 |
| E6 | `lanes/builtins.py:17` → `lanes/registry.py` | same layer: keep. Registry is the bottom of the lanes layer (kernel-only imports) | lanes | — |
| E7 | `lanes/builtins.py:37` reads `features/patterns/packs/lane-phrases.json` at import (unguarded) | move the pack to `pipeline/detect/patterns/packs/` and load it lazily inside the pipeline; the lane references a phrase *id*, not a path | pipeline | S3 |
| E8 | `gate/registration.py:39` → 6 `api/*`; `passes/dispatcher_pre.py:36` → `api.router_tools` | invert through the **composition root**: the package `__init__.py` (the module Hermes loads as the plugin entry) imports `harness.wiring` and then imports `surfaces`, which calls `register_surface(...)` at import. Harness never imports surfaces, and no new manifest key is introduced (manifest keeps `provides_tools` names only) | harness | S5 |
| E9 | `router_core.py` → `lanes.registry` | closed by E5: registry data moves to `kernel/contracts/lane.py` | kernel | S3 |
| E10 | `router_core.py` → `passes` (**becomes pipeline → harness**) | `passes/*` become `harness/seam_*.py`; the seam handle is passed *down* as a `SeamContext` port (`kernel/contracts/ports.py`), not imported | harness | S5 |
| E11 | `router_core.py` → `route_gate` | both `pipeline/`: allowed intra-layer | pipeline | S2 |
| E12 | `router_core.py` → `frames` (frontier) | frame text moves to `prompts/frames.py` (data layer) | prompts | S3 |
| E13 | `completion_audit.py` + `anchor_exec.py` → `router_core`; `completion_audit.py` → `gate.orchestration` (lanes → pipeline, lanes → harness) | the lane calls a pipeline entry function handed in as a port argument, never a module-level import; the edge is inverted when S5 creates the seams | lanes + harness | S5 |
| E14 | `router_core.py` itself | split along E9–E12: `pipeline/orchestrate.py` keeps only what the seams call. The **per-function destination table is an artefact attached to the S5 spec and signed by the architect before S5 starts** — not a promise inside this document | pipeline | S5 |
| E15 | `core/turn_provenance.py:74` → `delivery_decision.REASON_MAIN_COMPLIED` (becomes kernel → pipeline once D4/E1 land) | move the reason tokens into `kernel/contracts/decision.py`; `pipeline/deliver.py` re-exports them | kernel | S2 |

### 2.2 Target tree (annotated)

**The repo root IS the importable package.** `hermes_router/` is never created
inside it: Hermes loads the plugin with `sys.path` at the plugin's parent and
`.importlinter` declares `root_packages = hermes_router`. `install.sh` and every
`tests/portability/` pin depend on that. (Recorded against the PYPA src-layout
recommendation as an ADR — see §2.8.)

```
<repo root>                      # = the plugin dir = the importable package (ADR-0001: never nest)
├── plugin.yaml                  # hand-owned: name, version, hooks, middleware, provides_tools;
│                                #                 config_schema block GENERATED between sentinels
├── README.md  CHANGELOG.md  CONTRIBUTING.md  SECURITY.md  INSTALL.md  LICENSE
├── .importlinter                # per-boundary forbidden contracts (direct edges) over the §2 paths
├── .pre-commit-config.yaml      # ruff only (S0); mypy runs from scripts/ci.sh
├── mypy.ini                     # S0; explicit target list (new modules only)
├── docs/
│   ├── architecture.md          # normative layers + invariants, generated module table
│   ├── mechanisms.md            # request→decision→delivery walk, per seam
│   ├── emit-spec.md             # EMIT-SPEC + BANNER-SPEC merged (RENDER/1 · BANNER/1 · EMIT-FIELDS/2)
│   ├── lanes.md                 # registry + per-lane contract; GENERATED lane table
│   ├── operator-guide.md
│   ├── config-reference.md      # GENERATED from schema.py
│   ├── module-map.md            # GENERATED from the AST
│   ├── adr/                     # MADR records (0001 src-layout exception, …)
│   ├── specs/                   # milestone specs (S5-router-core-split.md = the E14 table)
│   └── archive/                 # dated review artefacts moved here
├── .github/workflows/ci.yml     # exists today; runs the same checks as scripts/ci.sh
├── kernel/                      # L0 — imports nothing from above
│   ├── config/    schema.py  access.py  writer.py  generate.py  aux_endpoint.py  budgets.py
│   │              endpoint_authority.py  provider_derivation.py
│   ├── state/     store.py  canonical.py  lease.py  ledger.py  inbox.py  suggestions.py
│   │              session_store.py  decisions.py
│   ├── telemetry/ log.py  isolate.py  swallow.py  work_signal.py  prices.py  shim_identity.py
│   └── contracts/ turn.py  facts.py  decision.py  lane.py  format.py  ports.py  errors.py
│                  patchpoints.py  persona_card.py  instinct_frame.py
├── pipeline/                    # L1
│   ├── orchestrate.py           # the on_* bodies (split from gate/orchestration.py) — S5
│   ├── detect/    registry.py  domain_gate.py  denial_class.py  softening.py  structural.py
│   │              classifier.py  semantic_classifier.py  semantic_judge.py  intent_classifier.py
│   │              intent_judge.py  attestation.py  declaration.py  deferred.py  complexity.py
│   │              risk.py  normalise.py  instinct.py  flinch_reason.py  patterns/{engine.py,packs/}
│   ├── route/     cascade.py  budget.py  caps.py
│   ├── deliver.py  integrity.py  echo.py   # echo.py = echo_guard.py + echo_reprompt.py
│   └── emit/      frame.py  fields.py  banner.py  kinds.py  envelope.py  payload.py
│                  provenance.py  element.py  render_payload.py
├── lanes/                       # L2
│   ├── registry.py  builtins.py
│   ├── uncensored/  lane.py  knobs.py  prompt.py  render.py  template.py  tools.py  accept.py
│   │                carry.py  method_card.py  refusal_doctrine.py
│   ├── frontier/    lane.py  knobs.py  anchor.py  consult.py  audit.py  closure.py  povs.py
│   │                mindset.py
│   └── decision/    lane.py  knobs.py  midturn.py  extract.py  head.py  log.py  quality.py
│                    sources.py  signatures.py  miner.py
├── prompts/                     # data layer; imports nothing but kernel contracts (rule 3)
│   └── frames.py
├── harness/                     # L3
│   ├── hooks.py  wiring.py
│   ├── seam_llm_request.py  seam_llm_execution.py  seam_llm_output.py
│   └── seam_terminal_output.py  seam_tool_call.py  seam_turn_close.py
├── surfaces/                    # L4
│   ├── tools.py                 # router_status / router_control
│   └── commands/{core.py,config.py,diag.py,runtime.py}
├── scripts/                     # shell entry points STAY here (ci.sh, gate.sh, install.sh);
│   │                            #   the 11 *.py tools move to tools/ at S2
│   ├── ci.sh  gate.sh  install.sh
├── tools/                       # dev only — never imported by package code; + the 11 scripts/*.py at S2
│   ├── gen_config_schema.py  gen_module_map.py  gen_lane_table.py  gen_project_knowledge.py
│   ├── docs_drift_check.py  gate_classify.py  baseline_check.py  shim_deadline.py  lane_certify.py
│   ├── lane_ab.py  lift_orchestrators.py  replay_cascade.py  rewrite_imports.py  p7_extract.py
│   ├── swallow_audit.py  verify_fleet_sync.py  archive/calibrate_struggle.py
│   ├── parity_corpus/           # S3b: frozen asks + recorded LLM/aux fixtures
│   └── detcorpus/
├── benchmarks/
└── tests/                       # mirrors the tree: tests/kernel/ tests/pipeline/ tests/lanes/uncensored/ …
```

### 2.3 Lane file set — two tiers

| tier | files | rule |
|---|---|---|
| **required** | `lane.py` (the `LaneSpec` + the one entry the pipeline calls), `knobs.py` (typed dataclass, the only key reader) | every lane must have both |
| **reserved, optional** | `prompt.py`, `render.py`, `accept.py`, `extract.py`, `quality.py`, `carry.py` | a lane may omit any; the omitted set is recorded in the **generated** lane table (`docs/lanes.md`) |

- **Pin:** a file present in a lane directory must contain at least one non-import
  statement (kills placeholders and re-export shims).
- Lane-specific names stay allowed where the generic name would mislead
  (`lanes/frontier/anchor.py` is correct; do not force it into `render.py`).
- Pipeline files: one concept per file; the file name is the concept.

### 2.4 Mapping (current → target)

- `core/{state,canonical,usage_ledger,routing_caps}` → `kernel/state/`
  (`store.py`, `canonical.py`, `ledger.py`); the **root** modules
  `session_lease.py` → `kernel/state/lease.py` and `render_inbox.py` →
  `kernel/state/inbox.py`. Two ledgers behind one API:
  `usage_ledger` + `routing_caps` → `kernel/state/ledger.py`.
- `core/{schema,config_access}` → `kernel/config/{schema,access}.py`;
  `api/config_writer.py` → `kernel/config/writer.py`; `scripts/gen_config.py` →
  `kernel/config/generate.py` (pure renderer, importable) +
  `tools/gen_config_schema.py` (CLI that writes `plugin.yaml` + the reference doc).
- `core/telemetry.py` → `kernel/telemetry/log.py`; `bypass_watch.py`,
  `advisory_consumption.py`, `work_signal.py` → `kernel/telemetry/`.
- `core/decisions.py` → `kernel/state/decisions.py` (the persisted decision rows);
  `core/delivery_integrity.py` → `pipeline/integrity.py` (E3 moves only the
  `RENDER_SECTION_SEP` constant out to `kernel/contracts/format.py` — the module
  itself lands in `pipeline/`).
- `core/turn_provenance.py` → `kernel/contracts/turn.py`; the `DeliveryFacts`
  dataclass → `kernel/contracts/facts.py`; the decision table itself →
  `pipeline/deliver.py` (leaving kernel for pipeline). The **reason tokens**
  (`REASON_MAIN_COMPLIED`, imported by `turn_provenance.py:74`) move to
  `kernel/contracts/decision.py` and `pipeline/deliver.py` re-exports them —
  otherwise the split creates a kernel → pipeline import (E15).
- `features/detection/*` → `pipeline/detect/*`; `classifier.py`,
  `semantic_classifier.py`, `intent_classifier.py`, `semantic_judge.py` **stay
  four modules** (pattern data / aux call / intent verdict / tier-2 judge) and
  become four registry entries with one `Verdict` type.
  `trigger_cascade.py` → `registry.py`; `post_guards.py` splits classifier side
  → `pipeline/detect/`, guard side → `pipeline/integrity.py`.
- `features/banners/{frame,emit_fields,turn_record,lifecycle,render}.py` →
  `pipeline/emit/{frame,fields,banner,provenance}.py`; `features/envelope/*` →
  `pipeline/emit/envelope.py`; `provenance_footer.py` →
  `pipeline/emit/provenance.py`; `element_citation.py` →
  `pipeline/emit/element.py`; `render_payload.py` →
  `pipeline/emit/render_payload.py` (holds `render_decision_banner`, line 239 —
  the D3 duplicate); `debug_banner.py` retires in **S4b**, not S4a (§3) and not
  by delete.
- `echo_guard.py` + `echo_reprompt.py` → `pipeline/echo.py`;
  `flinch_reason.py` → `pipeline/detect/flinch_reason.py`;
  `suggestions.py` → `kernel/state/suggestions.py`.
- `api/commands_diag.py` → `surfaces/commands/diag.py`;
  `api/commands_runtime.py` → `surfaces/commands/runtime.py`;
  `core/endpoint_authority.py` → `kernel/config/endpoint_authority.py`;
  `core/provider_derivation.py` → `kernel/config/provider_derivation.py`;
  `core/session_store.py` → `kernel/state/session_store.py`;
  `features/banners/kinds.py` → `pipeline/emit/kinds.py`;
  `features/detection/deferred_intent.py` → `pipeline/detect/deferred.py`;
  `mindset_note.py` → folded into `lanes/frontier/mindset.py`.
  **Coverage check**: with these and Appendix A, every one of the 136
  non-`__init__` modules has a stated destination — the check itself is
  `tools/gen_module_map.py` at S2 (a module with no destination fails the
  generator), not a promise.
- `route_gate.py` → `pipeline/route/cascade.py`; `consult_budget.py` →
  `budget.py`; `features/detection/rule_table.py` → `pipeline/detect/registry.py`.
- un-censored: `pre_render.py` → `lanes/uncensored/{lane,knobs,prompt,render}.py`;
  `unc_template.py` → `template.py`; `unc_tools.py` → `tools.py`;
  `assimilation.py` → `accept.py`; `reask.py` → `carry.py`; `router.py` → the
  chain caller inside `lanes/uncensored/render.py`.
  **Shared frame builders go to `kernel/contracts/`** because four layers call
  them: `persona_card.py` (imports only `config_access` + `hermes_constants`) →
  `kernel/contracts/persona_card.py` and `instinct_frame.py` (imports
  `persona_card` + `sqlite3`) → `kernel/contracts/instinct_frame.py`. That makes
  every caller edge legal by construction instead of an exception. **Eleven
  files, fifteen sites — four at module level, eleven function-local** (the S2
  move ledger carries all of them):
  `core/canonical.py:132` (→ `kernel/state/canonical.py`, kernel → kernel),
  `render_payload.py:463` (→ `pipeline/emit/render_payload.py`, pipeline →
  kernel), `pre_render.py:1245` + `:1311` (uncensored → kernel),
  `decision.py:2311/2319`, `reflex_lane.py:37` (decision → kernel),
  `anchor_exec.py:2625`, `completion_audit.py:2642` + `:2671`,
  `method_card.py:42`, `refusal_doctrine.py:68`,
  `instinct_frame.py:116/126`, `__init__.py:25` (composition root → kernel).
  Lane-only prompt builders stay in the lane: `method_card.py` (imports
  `persona_card`, `router`) → `lanes/uncensored/method_card.py`,
  `refusal_doctrine.py` → `lanes/uncensored/refusal_doctrine.py`.
- frontier: `anchor_chain.py` + `anchor_exec.py` → `lanes/frontier/anchor.py`;
  `completion_audit.py` → `lanes/frontier/audit.py`; `complexity.py` →
  `pipeline/detect/complexity.py`; `risk.py` → `pipeline/detect/risk.py`;
  `povs.py` → `lanes/frontier/povs.py`; `mindset*.py` → `mindset.py`.
- decision: `decision.py` splits **three ways** — persisted-store access
  (`_db_path`, `_fts_precedents`) and breaker counters → `kernel/state/` first
  (S3 step 1), then envelope/frame builders → `lanes/decision/lane.py`, option
  extraction → `extract.py`, quality → `quality.py`; `decision_midturn.py` →
  `midturn.py`; `decision_signatures.py` → `signatures.py`; `decision_miner.py` →
  `miner.py`; `fork_sources.py` + `reflex_weights.py` → `sources.py`;
  `reflex_lane.py` → `lanes/decision/lane.py` (the advisory carrier);
  `decision_extract.py` → folded into `extract.py`; `decision_head.py` →
  `head.py`; `decision_log.py` → `log.py`.
- `api/*` → `surfaces/*`; `gate/orchestration.py` (5,342) + `gate/registration.py`
  (2,195) → `harness/` entry points + `pipeline/orchestrate.py` bodies. The 7.5k
  pair is **not** split by line ranges: `orchestration.py` opens with ~60
  module-level cached accessors (lines 28–345) that resolve through `_hub()`;
  those accessors become kernel config reads first, and the shim re-export
  outlives the split by one milestone. Split axis = the seams the code names
  (`llm_request`, `llm_execution`, `llm_output`, `terminal_output`, `turn_close`).
- `router_core.py` → per-edge destinations in §2.1 E9–E14 (not a bucket); the
  per-function table is an S5 spec artefact signed by the architect.

### 2.5 Config model (answers "use plugin.yaml")

- **single source**: `kernel/config/schema.py`
  (`Key(path, type, default, nullable, control_writable, legacy_of, owner_lane)`).
- **renderer in kernel, CLI in tools**: `kernel/config/generate.py` renders text;
  `tools/gen_config_schema.py` writes `plugin.yaml` (between sentinel comments so
  hand-owned neighbours survive) and `docs/config-reference.md`.
- **owner_lane** on every key: `uncensored|frontier|decision|core|surfaces`.
- **read**: only `kernel.config.access.get(path)`; a lane reads its own `knobs.py`.
- **write**: only `kernel/config/writer.py` — caps raise-only, route logging and
  loop guard untouchable (unchanged contract).
- **open question for S1**: whether `plugin.yaml`'s current `config_schema` entry
  shape can carry `nullable` / `legacy_of` without inventing manifest keys. If it
  cannot, stop and bring the format to design court — do not improvise.

### 2.6 Project knowledge (repo JSONL standard, adopted in S1)

Source: `github.com/goranjovic55/LOGReport` at HEAD — `project_knowledge.json`
(JSONL, schema v4.0) + `.github/scripts/knowledge.py` (generator + CLI, 2,049
lines) + `.github/skills/knowledge/SKILL.md` (doctrine). hermes_router has none
of it today (`.github/` holds only `ISSUE_TEMPLATE/` and `workflows/ci.yml`).

**Shape** — one JSON object per line, `type` discriminator; the file keeps the
name `project_knowledge.json` in every repo even though it is JSONL (a single
`json.load()` fails with "Extra data").

Header lines, emitted first, in this order:

| line | type | fields |
|---|---|---|
| 1 | `hot_cache` | `version`, `generated`, `description`, `top_entities[<=30]`, `entity_refs{name→path}`, `common_answers{}`, `quick_facts{}` |
| 2 | `domain_index` | `backend[]`, `frontend[]`, `backend_entities{}`, `frontend_entities{}` |
| 3 | `change_tracking` | `file_hashes{}`, `last_updated` (staleness) |
| 4 | `gotchas` | `issues` = **dict** keyed by `problem[:50]` → `{problem, solution, source (date_id_slug), applies_to[<=5], entity_refs{}}` |
| 5 | `interconnections` | `backend_chains`, `frontend_chains`, `chain_count` |
| 6 | `session_patterns` | `patterns{name:{trigger, preload_*, probability}}`, `pattern_count` |

Then layer entities (`KNOWLEDGE_GRAPH` root, weight 1000, then `HOT_CACHE`,
`DOMAIN_INDEX`, …), layer relations (`has_layer`, `has_module`, `caches`,
`has_gotcha`), code entities sorted by weight, then code relations.

- `entity` — `{type, name, entityType, observations[<=10], weight}`; observations
  are mechanical (weight, docstring ≤120 ch, `Located at: <path>`, exports, LOC,
  classes, functions, domain/layer).
- `relation` — `{type: "relation", from, to, relationType}`; types seen:
  `imports`, `calls`, `extends`, `has_layer`, `caches`, `has_module`, `has_gotcha`.
- Query order: `hot_cache` → `gotchas` → `domain_index` → layer relations →
  `--query` → read the file last. Session start is `head -100` once (~15 KB);
  `knowledge.py --update` at session end.
- Constants: `HOT_CACHE_SIZE = 30`, `MAX_GOTCHAS = 30`.

**Do not copy the reference file's defect**: LOGReport's `SKIP_DIRS` lists
`.venv` but not `.venv-build`, so 523 of 787 located entities (66%) are
`site-packages` noise. Ours scopes to the package dirs only.

**Adoption (S1):** `tools/gen_project_knowledge.py` (stdlib only), entities = 147
modules, relations = AST import edges, `gotchas` seeded from D1–D16, CI fails on
stale `change_tracking.file_hashes`. Legacy single-object variant
(`valmet-vendor`, `worktree`, `cifixwt`) is not emitted.

### 2.7 Frozen invariants — named pin per item

| invariant | pin (file) |
|---|---|
| EMIT-FIELDS/2 field names + compose order + `validate()` | `tests/emit_schema/` (extends `test_m121_unified_fields.py`) |
| BANNER/1 cells | `tests/delivery/test_m95_render_template.py` |
| Delivery D-table incl. **no replace arm** | `tests/delivery/test_m35_14_decision_point.py` |
| `LaneSpec`/`LaneContract` field set, closed contract-kind vocabulary, closed `SEAM_IDS`, `register_lane` fail-loud on duplicate id | `tests/lanes/test_registry_contract.py` (new) |
| hook names, middleware names, `provides_tools`, `/router` command surface, and the composition-root registration path (importing the package registers the surface with no new manifest key) | `tests/portability/test_manifest_surface.py` (new) |
| config writer semantics (caps raise-only, route log + loop guard untouchable) | `tests/kernel/test_config_writer_contract.py` (new) |
| the 212 config key **paths** (a rename is a fleet mutation, not a refactor) | `tests/kernel/test_config_key_paths.py` (new) |
| route-log event names + on-disk ledger filenames / JSONL schemas | `tests/emit_schema/test_route_log_schema.py` (new) |
| **fail-open**: a seam that raises still delivers the unmodified body | `tests/harness/test_fail_open_exit.py` (new, one case per seam) |
| **portability**: package root == repo root, `install.sh` route, `HERMES_PROFILE` identity, aux endpoint | `tests/portability/` (exists, 5 files) |
| dev instruments unimportable by package code | `tests/test_no_dev_imports.py` (new, AST-based; exemption allowlist = the 2 sites in E4) |

### 2.8 Industry / community standards — what we adopt, what we deviate from

Every row carries the mechanism **and** the step that builds it; a row without a
step is deleted rather than kept as aspiration.

| standard | source | in this repo | mechanism (pin) | step | owner |
|---|---|---|---|---|---|
| enforced layer contracts, **direct edges** | import-linter `forbidden` contract | one `forbidden` contract per layer boundary over the §2 paths, `allow_indirect_imports = False` | `scripts/ci.sh` → `lint-imports` | the four boundaries, one step each: kernel↔pipeline, pipeline↔lanes, lanes↔harness at S2; harness↔surfaces at S5 | architect |
| tests mirror the source tree | pytest layout convention | `tests/kernel/…`, `tests/pipeline/…` | S2 gate = full-suite name-diff vs base with the move ledger naming every new test id; S6 = the mirror itself | S2 (renames), S6 (tree) | coder |
| generated artefacts never hand-edited | single-source practice | `plugin.yaml` config_schema between sentinels; `docs/config-reference.md`; `docs/module-map.md`; `docs/lanes.md`; `project_knowledge.json` | regenerate → `git diff --exit-code` | S1 (config, knowledge), S2 (module map), S3 (lane table) | coder |
| architecture decision records | MADR (`adr.github.io/madr`) | `docs/adr/NNNN-*.md`; ADR-0001 = the src-layout exception | the milestone accept is refused without the ADR for any deviation taken in that step (architect signs the milestone record) | S0 for ADR-0001, then per step | architect |
| changelog + semantic versioning | keepachangelog 1.1.0, semver 2.0.0 | `CHANGELOG.md`; the version moves only on an external-visible change | the release commit at S6; `release/6.x` keeps 6.32.x | S6 | conductor |
| pre-commit (ruff) + CI mypy | scientific-python guide | `.pre-commit-config.yaml` (ruff only) + `mypy.ini` with an explicit new-module target list that starts **empty** at S0 | `scripts/ci.sh` gains `pre-commit run --all-files` (ruff) and `mypy <pinned list>`; the S0 gate asserts the mypy step is a no-op on the empty list and becomes load-bearing at S2 when the first new modules land | S0 (ruff) / S2 (mypy active) | coder |
| flat vs src layout | PYPA "src layout vs flat layout" | **deviation**: repo root stays the package (Hermes loader, `.importlinter root_packages = hermes_router`, `tests/portability/`) | `tests/portability/` (exists, 5 files) | live today; ADR-0001 at S0 | conductor |
| deprecation policy | shims carry a deadline | every `__init__` re-export shim states its removal milestone in a docstring | `tools/shim_deadline.py`: a shim past its milestone fails CI; no shim outlives one milestone | S2 | coder |

---

## 3. Program of work

**Branch / version.** Cut `restructure/v7` off `2edc30d` (the proposal stays in
its history as the design anchor; do not rebase it away). Do not reuse
`restructure/A` (exists, stale at 5.0.2). **Version stays 6.32.0 through S0–S3** —
it moves only when an **external-visible surface** changes — emitted bytes or
importable paths: `7.0.0-rc1` at S4b close (the `debug_banner` retirement changes
emitted bytes; shadow only), `7.0.0` + tag `v7.0.0` at S6 close (release commit +
CHANGELOG + README claim). S5's import break lands inside the rc line and is the
same major. Blast-radius check for the major: hooks, tool names, `/router`
commands, config key paths and emit fields unchanged — only Python-internal
module paths change. `remove-swap` stays the release line (production fixes only,
merged forward — merge, never rebase); `release/6.x` is cut off `2edc30d` before
the first file move; `remove-swap` is deleted only after 7.0.0 has run on all 11
profiles and been green for 7 days.

**Roles.** coder builds each milestone, runs `scripts/gate.sh` detached, records
log path + verdict. reviewer reviews each milestone diff, owns the new pin tests,
countersigns any baseline deletion. architect holds target-tree design authority
and gives milestone accept/reject (no code). analyst measures only (counts, move
ledger, name-diff sets, generated diffs). conductor sequences, holds the fleet
deploy decision and the 7.0.0 roll-out order, declares abort. shadow is the
canary.

**Milestones** — one milestone = one spec = one commit (or an explicit
commit series), each with a gate and an abort condition.

| step + deliverable | gate | abort |
|---|---|---|
| **S0** anchors + tooling: tag `6.32.0` at `2edc30d`; cut `release/6.x`; **rewrite `docs_drift_check.py`'s `PATH_RE` alternation to the target area names** (line 21's `prefixes` list is consulted only after the regex matches, so extending it alone leaves `kernel/…` invisible) **and add a negative control** — a seeded doc row naming a non-existent `kernel/x.py` must exit 1; move dated review artefacts to `docs/archive/`; delete the 2 stale `CHANGELOG_R12*` (+ `CHANGELOG_R13.md`); add `.pre-commit-config.yaml` (ruff) + `mypy.ini` (empty target list), add `pre-commit run --all-files` + `mypy <pinned list>` to `scripts/ci.sh`; write ADR-0001 | drift check exits 0 on the current docs **and** exits 1 on the negative control (both shown in the gate line); `scripts/ci.sh` runs ruff and reports the mypy step as a no-op on the empty list; module-map regeneration diff | none — docs only, revert |
| **S1** config truthing + knowledge: `owner_lane` on every Key; `kernel/config/generate.py` + `tools/gen_config_schema.py`; generate `plugin.yaml.config_schema` + `docs/config-reference.md`; drift pin; `tools/gen_project_knowledge.py` + `project_knowledge.json` + staleness pin (§2.6) | generator idempotence (`git diff --exit-code`); manifest↔SCHEMA both directions; 212 key paths pinned; knowledge file clean | if the manifest entry shape cannot carry nullable/legacy_of → stop, design court |
| **S2** mechanical moves: `kernel/`, `pipeline/`, `surfaces/`, `tools/` non-importable; `__init__` re-export shims (with deadline docstring); `.importlinter` path lists + per-boundary `forbidden` contracts rewritten in this step; test-file **renames recorded in the move ledger**; **the 11 `scripts/*.py` tools move to `tools/` while `scripts/{ci.sh,gate.sh,install.sh}` stay, and both wrappers' internal paths are rewritten in the same commit** (`scripts/ci.sh:24` swallow_audit, `:34` docs_drift_check; `scripts/gate.sh:85` gate_classify, its `--status` baseline_check path); `tools/shim_deadline.py`; `tests/test_no_dev_imports.py` (AST, exemption allowlist = the 2 sites in E4); delete the 3 root shim modules only after their last importer moves | full suite name-diff vs base → **zero new reds**, every `MISSING_REQUIRED` has a named new test id; `bash scripts/ci.sh` green after the move (the path rewrite is proven, not assumed); shim-import test; no-dev-imports test; `shim_deadline` check; `lint-imports` with the per-boundary `forbidden` contracts | a move that cannot keep a working shim path → leave it for S3, drop from ledger |
| **S3** lane verticalisation: per-lane `knobs.py`; `decision.py` store half → `kernel/state` **first**, then lane split; anchor/audit under `lanes/frontier/`; E5 + E7 edges closed; generated lane table | per-lane public-entry pins; raw `cfg.get` banned in lanes/pipeline; lane table regeneration diff | a lane needing a knob read outside `knobs.py` → widen the dataclass, no exception |
| **S3b** parity harness (precondition for S4a/S4b, because both gates are stated in terms of it): `tools/parity_corpus/` — frozen ~40-ask corpus (battery transcripts, each lane's positive and negative, the four edge classes); recorded LLM/aux port fixtures; `tests/parity/test_replay.py` stub loader | replaying the **base** tree twice gives identical bytes on all seven measured quantities | if the ports cannot be stubbed without editing production code → stop, re-scope S4a/S4b gates to named existing tests |
| **S4a** behaviour-identical dedupe: one `pipeline/detect/registry.py` table; classifier modules become registry entries with one `Verdict` type; **no indicator/emit change** | S3b Tier-1 replay byte-identical on **all seven** quantities (§4): delivered body, EMIT-FIELDS block, banner bytes, lane-fired event list, `delivered_source`, `case_id`, render chars | any byte difference → revert, split the commit |
| **S4b** `debug_banner.py` retirement (its own step): runtime trace of the 27 files (148 refs) first; `_delivered_mark()` + `_dbf.format_banner` call sites migrated per owner lane; emit golden added before the first move | the named emit golden + S4a corpus still byte-identical; grep for `debug_banner` → 0 outside tests | trace shows a caller that cannot be migrated → stop, re-scope as S5b |
| **S5** orchestration split: `harness/` seams + `pipeline/orchestrate.py`; E8, E10, E13 closed; **the E14 per-function destination table committed at `docs/specs/S5-router-core-split.md` and signed by the architect before the step starts**; kernel upward imports gone; the fourth per-boundary `forbidden` contract live (`allow_indirect_imports = False`; no `layers` contract — it cannot express the ladder) | full suite + shadow canary all three lanes + `lint-imports` green on the per-boundary `forbidden` contracts (`allow_indirect_imports = False`); the transitive-route report is informational only | any lane firing on base and not on canary → freeze, bisect, do not ship a "known difference" |
| **S6** test mirror + legacy red cleanup + release: tests mirror the tree; delete verified-stale swap-contract tests (cited + reviewer countersign); allowlist the shim host **only if** the zero-network invariant is deliberately relaxed (record the ADR); `7.0.0`, tag, CHANGELOG, README | red set shrinks monotonically, zero new reds, every removed pin cited | red set not monotonically shrinking → stop at S5, ship without S6 |

Rule for every step: **pins bite at base** (pin written first, shown red on the
pre-step tree), **zero new reds vs base**, **a move commit shows byte-identical
behaviour**, and **shadow canary before anything touches the fleet**.

---

## 4. Gates, parity and canary

- **Gate runner**: `scripts/gate.sh` → `tools/baseline_check.py` (post-S2 path; the
  S2 commit rewrites the wrapper) against
  `tests/baseline_failures.txt` — **measured 40 required + 7 optional = 47 pinned
  ids**; the 21/9/12 in the file header is the stale M9 comment. Accept only
  `EQUALS_BASELINE`, or fewer reds with every `MISSING_REQUIRED` explained
  ("test moved to <new id>" or "red fixed"). Rule: **net required-red may not
  grow**; adding a row needs a cited dead test id plus a reviewer countersign.
- **Parity A side is a profile copy of `2edc30d`**, never
  `/opt/data/plugins/hermes_router` (6.19.5, 13 releases stale). Same model, same
  aux config both sides.
- **Tier 1 (the gate, deterministic)**: frozen corpus (~40 asks: battery
  transcripts, each lane's positive and negative, the four edge classes) replayed
  offline with LLM/aux ports stubbed from recordings. Measured: delivered body
  bytes, EMIT-FIELDS block, banner bytes, lane-fired event list,
  `delivered_source`, decision `case_id`, render chars. **Tolerance zero.**
- **Tier 2 (live A/B)**: same corpus on two profile copies, pinned model, 3
  repeats, majority. Contract: lane-fired and `delivered_source` zero divergence,
  `case_id` class matches; render chars may vary only via re-ask/retry (record);
  latency informational. Inconclusive after 3 repeats = hold, not pass.
- **Canary (shadow, per-profile copy, rollback = restore previous dir kept as
  `.bak`)**: at S4b close and again at S5 close. Turn set: battery classes
  N/F/U/X, one explicit uncensored render turn, one frontier consult followed by
  closure/audit, one decision advisory, one marker-quote probe. Pass: expected
  events fired, forbidden events silent, seamless delivery, route-log event
  signature parity per scenario class, no traceback, no marker leak.

---

## 5. Dev-cycle discipline (what "easy to change and maintain afterwards" rests on)

Per milestone: spec with named moves → base sha → pins red at base → gate log
path → commit → push → shadow deploy → verify result. Never: fleet deploy of the
other 10 profiles mid-restructure; merging a red tree; re-pinning tests to go
green; mixing a move with a behaviour change in one commit; renaming a config
key; committing a regenerated artefact around unexplained drift.

After 7.0.0: adding a lane = one directory + `registry.py` row + knob rows +
`docs/lanes.md` regenerated + the pin list; `tools/gen_*` regenerate docs and the
knowledge file; the CI runs the same `scripts/ci.sh` (`lint-imports`, drift
checks, `baseline_check`) so the structure is enforced by the repo itself rather
than by memory.

---

## 6. What this proposal did NOT verify

- No runtime call-path trace: clusters are read from docstrings + import edges.
  `debug_banner`'s live callers are inferred from reference counts; S4b takes the
  trace first.
- Counts are a fresh walk at `2edc30d` (147 / 84,309) plus an AST pass;
  `tests/`, `reviews/`, `docs/` excluded from the package LOC.
- `plugin.yaml`'s `config_schema` entry shape was read to the header only — the
  S1 open question stands.
- `.importlinter` contracts were not executed at `2edc30d`; the "broken layers
  contract" is the file's own recorded state (11 illegal pairs / 45 routes at
  `e846ae9`).
- No estimate of how much of the legacy red each move causes; S6 measures.
- Which of the reserved per-lane files frontier and decision would omit: unknown
  (`prompt.py` is the likely candidate for both).
- Profile plugin versions were checked on shadow, operative and conductor only,
  not all 11.
- No threshold/number in §2 is a performance claim; nothing here is a benchmark.


---

## Appendix A — the 42 unnamed modules (measured) and their destinations

Method: name-set intersection of the 136 non-`__init__` module stems against the
§1.2 cluster table (`git grep`/AST script, 2026-12-22). 94 named, 42 unnamed,
12,101 LOC (14.4% of 84,309). Destinations in the last column are **proposed**
(architect signs them at S2's spec), not yet measured decisions.

**Dev instruments — not package modules (25 modules, 4,860 LOC)**; the 11
`scripts/*.py` files move to `tools/` at S2 while the 3 shell entry points
(`ci.sh`, `gate.sh`, `install.sh`) stay in `scripts/`

- `benchmarks/` (3, 1,247): `battery_run.py` 769, `behavioral_battery.py` 375, `battery_predicates.py` 103
- `scripts/` (11, 2,124): `baseline_check.py` 369, `archive/calibrate_struggle.py` 393,
  `p7_extract.py` 269, `lane_ab.py` 250, `gate_classify.py` 200,
  `lift_orchestrators.py` 168, `replay_cascade.py` 147, `rewrite_imports.py` 119,
  `swallow_audit.py` 107, `verify_fleet_sync.py` 61, `docs_drift_check.py` 41
- `tools/detcorpus/` (10, 1,427): `harvest.py` 241, `probe.py` 195, `score.py` 183,
  `label_batch.py` 159, `label.py` 148, `label_wf.py` 148, `aggregate.py` 131,
  `build_corpus.py` 98, `invariance.py` 69, `agreement.py` 55
- `lane_certify.py` (62) — DARK, no delivery wiring; moves to `tools/lane_certify.py` at S2

**Package modules (17, 7,241 LOC) → destination**

| module | LOC | destination (proposed) | step |
|---|---:|---|---|
| `core/phantom_writes.py` | 1,644 | `pipeline/integrity.py` (the phantom-side-effect guard) | S2 |
| `core/turn_provenance.py` | 1,011 | `kernel/contracts/turn.py` (§2.4 — already mapped, missing from the table) | S2 |
| `semantic_classifier.py` | 742 | `pipeline/detect/semantic_classifier.py` (registry entry, D5) | S2 |
| `features/envelope/unified.py` | 638 | `pipeline/emit/envelope.py` (one request schema, one builder) | S2 |
| `provider_prices.py` | 595 | `kernel/telemetry/prices.py` | S2 |
| `intent_classifier.py` | 526 | `pipeline/detect/intent_classifier.py` (registry entry, D5) | S2 |
| `closure_pass.py` | 365 | `lanes/frontier/closure.py` (the second-look pass) | S3 |
| `instinct_triggers.py` | 296 | `pipeline/detect/instinct.py` | S2 |
| `instinct_frame.py` | 235 | `kernel/contracts/instinct_frame.py` (imports `persona_card` + `sqlite3`; called from lanes **and** pipeline) | S2 |
| `core/aux_endpoint.py` | 220 | `kernel/config/aux_endpoint.py` | S2 |
| `core/lane_payload.py` | 209 | `pipeline/emit/payload.py` | S2 |
| `echo_reprompt.py` | 208 | `pipeline/echo.py` | S2 |
| `core/shim_identity.py` | 199 | `kernel/telemetry/shim_identity.py` | S2 |
| `lanes/builtins.py` | 163 | stays `lanes/builtins.py` (the four lane definitions as data) | — |
| `features/patterns/engine.py` | 116 | `pipeline/detect/patterns/engine.py` | S2 |
| `core/budgets.py` | 54 | `kernel/config/budgets.py` | S2 |
| `core/patchpoints.py` | 20 | `kernel/contracts/patchpoints.py` (the one legal monkeypatch surface) | S2 |
