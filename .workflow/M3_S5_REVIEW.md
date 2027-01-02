reviewed_by: reviewer · verdict: PASS · verdict_sha_of_head: 915932a1cc95d2c0aaf3f9f261a78274db1c3bf8

# M04-08 — GATE stage S5 (head 915932a, steps 1–7)

```
unit                : M04-08
reviewed_by         : reviewer
verdict             : PASS
verdict_sha_of_head : 915932a1cc95d2c0aaf3f9f261a78274db1c3bf8
head                : 915932a (== origin/remove-swap tip, git ls-remote this gate)
stage base          : 02a71a7 (M04-07A spec) · compare tree /opt/data/tmp/router/m04-08/basewrap/hermes_router (git archive 22a8d51)
interpreter         : /opt/data/tmp/router/m0210/venv (pytest 9.2.0, lint-imports)
logs                : /opt/data/tmp/router/m04-08/{set137,shim_patch_sites,config}.log · probes plugin_probe.py, mp_probe.py
```

## Gate re-run at 915932a (measured, quoted)

| # | item | evidence | verdict |
|---|---|---|---|
| 1 | lint-imports | `Contracts: 10 kept, 0 broken.` · `gate may not import api (direct) KEPT` (no ignored-imports suffix) · harness may not import api/gate/passes/features/lanes KEPT | PASS |
| 2 | G4 edge ledger | `8 passed in 2.90s` · `G4 direct upward edges (ignore entries on the five ladder contracts): 2 — pin 2; ignore entries 43 across 6 contracts; ledger rows 54` | PASS |
| 3 | structure_check | `181 production modules, 187 map rows, 6 deleted, 0 unmapped` · `at_target 71/187 (38.0%)` · `r8 51/165 (30.9%) — floor 25` · `OK` — exit row 7 needs >= 70 | PASS |
| 4 | 115-set (10 targets) + gateway_ctx_contract + m04b07_plugin_load | `129 passed in 43.54s` (emit_schema 81, m03_02 10, m03_12 2, b8_reask 2, m03_04 2, m03_04h 5, m03_09 8, m03_04_render 3, r73_p2_card 5, r73_p2_env 3, gateway_ctx 6, plugin_load 2); + G4 8 = 137 == coder's number | PASS |
| 5 | plugin-load (mandatory) | probe: `env -u PYTHONPATH` spec_from_file_location as `hermes_plugins.hermes_router`, hermes_router NOT importable → `LOAD_OK .../hermes_router/__init__.py`; root hooks on_llm_request / on_transform_llm_output / on_llm_execution / on_transform_terminal_output all True; `gate.registration is harness.hooks: True`; 2 pin tests passed | PASS |
| 6 | import surface of retired shims | router_core: base 39/39 names resolve, 0 missing · gate.orchestration: base 53/53 resolve, 0 missing · gate.registration: `is harness.hooks` True; install_legacy_aliases does NOT resolve through it at head — and did NOT at base 22a8d51 either (module already the sys.modules alias; probe quoted below), so no regression; root `hermes_router.install_legacy_aliases` exists (__init__.py:72) | PASS |
| 7 | monkeypatch surface | router_core wrappers: patch `rc._complexity_cfg=boom` → `rc._complexity_level()` raises PATCH_CONSULTED (consulted); aux_consult/_lane_enabled pass the patched fn into knobs (knobs swallows the exception → default 300/False = still consulted). gate.orchestration: `_contract_delivery_state`, `_attempt_tailored_reask`, `_banner_turn_snapshot` patches land in the shim dict only (owner `pipeline.orchestrate` unchanged) — INERT at head, and equally inert at base 22a8d51 (see FR-1) | PASS (finding FR-1) |
| 8 | dead ignores / E8 burn | 6 `gate.registration -> api.*` entries gone from .importlinter (gate-no-api block has no ignored_imports line); docs/edge-ledger.tsv E8 BURNED (M04-07H); ledger rows 54 (counted, no row deleted); ladder header restated `8 at 22a8d51 … 2 at M04-07H`; remaining 2 = passes.dispatcher_pre→api.router_tools (passes-no-api 1 ignore) + E3 core.delivery_integrity→gate.registration (core-no-layers 1 ignore) | PASS |
| 9 | docs maps | docs/structure-map.tsv rows 71 (router_core SPLIT/shim), 129 (gate/orchestration ALIGN-LATER + step-7 note), 130 (gate/registration → deleted, RETIRED note); docs/module-map.md rows 117 (gate/orchestration 5.2 KB/152 L/9 defs RETIRED shim), 118 (gate/registration —/—/— RETIRED), 89 knobs | PASS |
| 10 | tests/config | `44 failed, 48 passed, 3 errors in 31.68s` == coder's and baseline figure | PASS |
| 11 | 6 of 8 shim-patch test files at head | `1 failed, 35 passed in 31.23s`; the 1 = `test_m53_05_r18_state.py::test_genuinely_unattested_turn_still_logs_the_fallback` — carried red, reproduced on the base tree (`1 failed, 10 passed in 17.35s` at 22a8d51) | PASS |

## Judgements (a)–(d)

(a) Import paths: 39/39 router_core, 53/53 gate.orchestration resolve at head; gate.registration aliases harness.hooks; root hooks 4/4.
Monkeypatch targets: router_core works (call-through wrappers). gate.orchestration's `on_transform_llm_output` patches work (shim dict wins, tests call the hook through the shim); `og._hub` works for completion_audit.py:3951 which imports `_hub` from gate.orchestration at call time. FOUR sites are inert: tests/delivery/test_m01b15_post_enrich.py:174,371 (`_attempt_tailored_reask`), tests/delivery/test_m53_05_r18_state.py:80 (`_contract_delivery_state` fixture), tests/delivery/test_m71_banner_turn_key.py:186 (`_hub` before calling orc._banner_turn_snapshot → resolves in pipeline.orchestrate). Probe: after `setattr(o, name, fake)` the owner attribute is unchanged (`owner is PATCHED: False`). Measured at base 22a8d51: `gate.orchestration._contract_delivery_state.__module__ == hermes_router.pipeline.orchestrate` → already inert at base, so this is a step-5 carry, not a step-7 regression; the tests pass, several of them vacuously (assert-not-called / assert-not-logged). Recorded as FR-1.

(b) The six removed ignores were dead: the source module gate/registration.py is deleted (structure_check: 6 deleted rows, 0 unmapped), lint-imports reports gate-no-api KEPT with ZERO ignored imports, and the 6 E8 entries named `gate.registration -> api.*`. No ignore shrank a live edge (counts: 43 across 6 contracts unchanged elsewhere; core-purity 12, core-no-cli 2, pipeline-no-upward 21, features-lanes-no-root 6, passes-no-api 1, core-no-layers 1).

(c) Pin drop 8 → 2 is the intended burn: only the six E8 entries died; the two that remain are exactly the two live ladder-contract ignores lint reports (`passes-no-api (1)`, `core-no-layers (1)`) and G4 counts them (`2 — pin 2`). No ceiling slipped: DIRECT_UPWARD_EDGE_PIN = 2 at tests/test_m02_10_edge_ledger.py and the ledger header states the same.

(d) Behaviour: `on_transform_llm_output_guarded` is still the sole registered POST hook body (harness/hooks.py:302, aliased 2227, registered harness/wiring.py:512); seam_llm_output.on_transform_llm_output → pipeline.orchestrate.post_body; hooks.py imports only `..pipeline.deliver` and `.wiring` (grep: no api/gate/passes/features/lanes import; the two `gate.registration` hits are comments) — harness-no-upward KEPT. The gate shim's `_banner_turn_snapshot`/`_resolve_midturn_capture_failure` resolve to pipeline.orchestrate, same as base.

E3 ruling: `core.delivery_integrity.py:292 -> gate.registration` still resolves statically through grimp because the import spelling survives; it is counted in the pin (2) and in the core-no-layers ignore (1) — nothing hidden. Acceptable at this stage; repoint to harness.hooks in the next unit that touches delivery_integrity.

## SHAPE (G-SHAPE-FINDING)

- M04-07H router_core.py: SHAPE parallel 39-name re-export table + 17 one-line call-through wrappers over pipeline.orchestrate / pipeline.route.pending / lanes.frontier.consult / kernel.config.knobs — no bodies retained.
- M04-07H gate/orchestration.py: SHAPE parallel PEP 562 `__getattr__`/`__dir__` over 11 canonical owners (`_SOURCE_SUFFIXES`), vs the sys.modules alias pattern in hermes_router/__init__.py (gate.registration → harness.hooks) — two different retirement shapes for two shims.
- M04-07H gate/registration.py: SHAPE none — file deleted; alias registered in __init__.py:70 (sys.modules.setdefault gate.registration → harness.hooks).
- Docs: docs/structure-map.tsv 71/129/130 + docs/module-map.md 117/118 hand-updated (no generator in tools/).

## Findings (non-blocking)

- FR-1 (carried from step 5, not introduced here): 4 monkeypatch sites on gate.orchestration are inert at head and already were at base 22a8d51 (test_m01b15_post_enrich.py:174,371 · test_m53_05_r18_state.py:80 · test_m71_banner_turn_key.py:186). Those tests pass vacuously. Fix: repoint to `hermes_router.pipeline.orchestrate`.
- FR-2: harness/hooks.py `_OrchEdge` resolves `gate.orchestration` through sys.modules at call time (hooks.py:59-100) — the shim cannot be deleted without editing hooks; documented in-file.
- FR-3: E3 edge (core.delivery_integrity → gate.registration) still pinned as one of the 2.
- FR-4: coder's "137 passed" = my 129 (12 targets at head) + G4 8.

## Not run (cap)

- tests/routing full suite (baseline 211 failed / 1062 passed / 15 errors in 687 s; coder killed at 50% — adjudication deferred, nothing observed new).
- 22-file surface batch (coder: 7 failed / 153 passed, matched a clean 22a8d51 baseline); I ran the 6 files that patch the retired shims instead (item 11).

## Verdict

PASS. Stage S5 at 915932a: lint 10/0 with gate-no-api 0 ignores, G4 8 passed pin 2, structure_check 71/187, 129+8 = 137 tests green, plugin loads as hermes_plugins.hermes_router with hermes_router off sys.path, 39/39 + 53/53 retired-shim names resolve, six dead E8 ignores burned with ledger intact (54 rows), docs maps updated.
Open items: FR-1 (4 inert shim monkeypatch sites, pre-existing), FR-2, FR-3, tests/routing parity unmeasured.
