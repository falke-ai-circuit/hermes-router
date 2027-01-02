reviewed_by: reviewer · verdict: PASS · verdict_sha_of_head: 032b15844de4718d7e70389b40bdd06a1a489dfa

# M04-08C — GATE over M04-08B (render emit at display level `envelope`), head 032b158

```
unit                : M04-08C
reviewed_by         : reviewer
verdict             : PASS
verdict_sha_of_head : 032b15844de4718d7e70389b40bdd06a1a489dfa
head                : 032b158 (== origin/remove-swap tip, git ls-remote this gate)
base                : 1374485 (M04-08 gate) · clean tree /opt/data/tmp/router/m04-08c/basewrap2/hermes_router (git archive 1374485)
interpreter         : /opt/data/tmp/router/m0210/venv (pytest 9.2.0, lint-imports)
logs                : /opt/data/tmp/router/m04-08c/{levelpins.log,ids_head.txt,ids_base.txt} · probes m0408b_sample.py, stale_probe.py
artefact gated      : /opt/data/tmp/router/M04-08B_RENDER_EMIT.md (8687 B, sha256 35626a28d311…) vs sha256sum 35626a28d311ba991fb31690e7d872cde5e1a28d911ac8e728682fa3f956a7f3
```

## Re-measured at 032b158

| # | item | evidence (observed) | verdict |
|---|---|---|---|
| 1 | level pins | `tests/emit_schema tests/delivery/test_m02b_13_envelope_display_level.py tests/delivery/test_v700_emit_parity.py` → `97 passed in 68.50s`; `tests/emit_schema/test_m04_08b_render_emit.py` → `8 passed in 5.89s`; `test_banner_and_render_levels_emit_neither[banner|render]` passes (neither label in section; banner → `""` + `banner_level`) | PASS |
| 2 | actual answer text | probe at head: `len 3410 | ENVELOPE/2: True | EMIT-RENDER/1: True | answer text: True`; section tail carries `> **TAKE** / > The plan holds; ship the seam test first. / > **BODY** / > frontier full answer line one / > frontier full answer line two / > **HERMES-ROUTER EMIT-RENDER/1** · lane frontier · route r-m0408b-route · turn 7 · model frontier-model · chars 119`; note site anchor_exec.py:3215-3243 runs BEFORE the R34-7 cap at anchor_exec.py:3257 (`envelope["answer"] = content[:_cap]`) | PASS |
| 3 | carrier untouched | `grep -c EMIT-RENDER pipeline/emit/inject.py` → 0; material store text unchanged after display (test_operator_only_carrier_has_no_render_emit); `build_frontier_request` output has no answer line; `test_v700_emit_parity.py` + `test_m63_no_swap_contract.py` green in the 97 | PASS |
| 4 | common id | probe object: `"route_id": "r-m0408b-route" … "turn_id": 7`; render meta: `route r-m0408b-route · turn 7`; test_envelope_object_and_render_emit_share_the_common_id passes | PASS |
| 5 | samples honest | probe on base 1374485: `(no render pair store at this head: AttributeError)` · `len 3096 | ENVELOPE/2: True | EMIT-RENDER/1: False | answer text: False`; probe on head 032b158: three runs → `len 3410` ×3 (first run 3409 — the `ts` float digits vary; the JSON `ts` field is time.time()) = coder's 3410 | PASS |
| 6 | harness-no-upward | `Contracts: 10 kept, 0 broken.`; `harness may not import api/gate/passes/features/lanes (direct) KEPT`; hooks reads the pair via `_up("consult")` (harness/hooks.py:1634) — resolved at runtime (the seam test and the probe both obtain the pair through the shim path) | PASS |
| 7 | no-regression spot-check | anchor/consult set (test_r34_item7_orientation_advisory, tests/lanes/test_r34_item8d_bounded_anchor_envelope, test_m40_08_envelope_channel, test_rider9_fixes, test_r34_item5_empty_consult_visible): head `2 failed, 33 passed in 41.47s` == base `2 failed, 33 passed in 41.10s` (same two rider9 ids). display/inject triple (test_v63413_frontier_shown, test_m114_lane_block_aggregation, tests/features/test_m83_banner_cells): head `11 failed, 19 passed` == base `11 failed, 19 passed`; `diff ids_head.txt ids_base.txt` empty (`ID_SETS_IDENTICAL`) | PASS |

## SHAPE (G-SHAPE-FINDING)

- lanes/frontier/consult.py: SHAPE parallel `_RENDER_PAIRS`/`_RENDER_PAIRS_MAX`/`_RENDER_LOCK` beside `_CONSULT_RESULTS`/`_CONSULT_RESULTS_MAX`/`_CONSULT_LOCK` (same module, same bounded-store pattern); one record per session, 32 sessions, `reset_state` clears both.
- features/banners/frame.py: SHAPE parallel `render_emit()` beside `envelope_object()` (reuses `frame_lines`, `RENDER_EMIT_SECTION` next to `ENVELOPE_SECTION`); `emit(..., render=None)` appends it only at level `envelope`.
- harness/hooks.py: SHAPE reuse `_up("consult")` upward port (no harness→lanes import).
- anchor_exec.py: SHAPE none — one call site (`note_render_pair`) before the cap.

## Findings (non-blocking)

- F1: the render pair is per SESSION, not turn-scoped (`_RENDER_PAIRS[sid]` overwritten per consult; hooks never compares turn ids). Probe: pair noted at turn 7, then a turn-9 frontier material with NO fresh consult → section still carries `EMIT-RENDER/1`, the turn-7 answer text, meta `turn 7`, and the envelope object `"turn_id": 7`. Display-only; the ids agree with each other (item 4 holds), but a later turn without a consult shows the previous answer labelled with the old turn id. Suggested guard: skip the render emit when `pair["turn_id"]` != current turn (or clear the pair at turn open).
- F2 (coder-disclosed): the `ask` half of the pair is stored but not printed; the ENVELOPE EMIT stays the request-side object.
- F3: pair store bounded to 32 sessions, evicts oldest by `ts`.

## Out of scope (carried, not re-run beyond the sets above)

test_m70 t3/t5, test_m53_05_r18_state::test_genuinely_unattested_*, FR-1 inert shim patch sites, test_m93 a5/b2, test_m35_04, tests/config 44/48/3, docs_drift_check MISSING gate/registration.py.

## Verdict

PASS. At 032b158 the display level `envelope` carries the ENVELOPE EMIT and the RENDER EMIT (the frontier lane's actual pre-cap answer) paired by route_id + turn_id; banner/render levels emit neither; carrier untouched (inject.py has no EMIT-RENDER, parity pins green); lint 10/0 with harness-no-upward kept; 97 level pins + 8 seam tests green; before/after probe reproduces (3096 → 3410); the anchored subset of the no-regression batch is identical at base 1374485 (2F/33P and 11F with identical id sets).
Open item: F1 (stale render pair on a later turn without a fresh consult).
