reviewed_by: reviewer · verdict: PASS · verdict_sha_of_head: 2a04c49c242f1579d9e47877de2c038105210ccf

# M04-08E — GATE over M04-08D (F1: render pair turn-scoped), head 2a04c49

```
unit                : M04-08E
reviewed_by         : reviewer
verdict             : PASS
verdict_sha_of_head : 2a04c49c242f1579d9e47877de2c038105210ccf
head                : 2a04c49 (== origin/remove-swap tip, git ls-remote this gate); base 032b158 (M04-08B code base; b275d9b is the M04-08C gate record)
base tree           : /opt/data/tmp/router/m04-08e/basew/hermes_router (git archive 032b158)
interpreter         : /opt/data/tmp/router/m0210/venv (pytest 9.2.0, lint-imports)
logs                : /opt/data/tmp/router/m04-08e/{levelpins,nr_head,nr_base}.log · probes m04-08c/stale_probe.py, m04-08e/stale2.py
artefact gated      : /opt/data/tmp/router/M04-08D_RENDER_PAIR_TURN.md (5002 B, sha256 506316e69176… == sha256sum 506316e69176d5d85240782c737bd09fb7f90fff40d30c2e49e0d3a8191cf284)
```

## Re-measured at 2a04c49

| # | item | evidence (observed) | verdict |
|---|---|---|---|
| 1 | F1 case (stale pair) | stale_probe.py on base 032b158: `turn7 render present: True` · `turn9 render present: True | stale answer shown: True | turn 7 in meta: True | obj turn_id 7: True`; on head 2a04c49: `turn7 render present: True` · `turn9 render present: False | stale answer shown: False | turn 7 in meta: False | obj turn_id 7: False`. Second probe (envelope stays, old ids gone): head `envelope: True | render: False | stale answer: False | old route_id: False | obj turn_id 7: False` vs base `envelope: True | render: True | stale answer: True | old route_id: True | obj turn_id 7: True` | PASS |
| 2 | fresh consult unchanged | `tests/emit_schema/test_m04_08b_render_emit.py` → `13 passed in 9.45s` (8 M04-08B tests + 5 new: later turn, fresh consult on new turn, unknown turn, banner/render levels ×2); probe turn 7 at head still `render present: True, turn 7 in meta: True` | PASS |
| 3 | legal edge / harness-no-upward | `harness/hooks.py:1642` `from .. import pre_render as _prer_t` → root-tier `_ShimModule` (pre_render.py:29-37) resolving `_turn_id` from `lanes/uncensored/knobs.py:625`, which calls `core.state.current_turn_id_or_none` (state.py:580) — the SAME reader the write site anchor_exec.py:3228 uses; `lint-imports` → `Contracts: 10 kept, 0 broken.`, `harness may not import api/gate/passes/features/lanes (direct) KEPT`, `gate may not import api (direct) KEPT`; no new upward import | PASS |
| 4 | carrier untouched | `grep -c EMIT-RENDER pipeline/emit/inject.py` → 0; `test_v700_emit_parity.py` + `test_m02b_13_envelope_display_level.py` inside the 102 set; pair read only at `harness/hooks.py:1636` | PASS |
| 5 | gate sets | `tests/emit_schema tests/delivery/test_m02b_13_envelope_display_level.py tests/delivery/test_v700_emit_parity.py` → `102 passed in 79.46s`; seam file alone `13 passed in 9.45s`; structure_check `181 production modules, 187 map rows, 6 deleted, 0 unmapped` · `at_target 71/187 (38.0%)` · `r8 51/165 (30.9%) — floor 25` · OK | PASS |
| 6 | no-regression spot-check | 5 files (test_m105_audit_fixes, test_m01b27_frontier_pre, test_m63_no_swap_contract, test_r34_item7_orientation_advisory, tests/lanes/test_r34_item8d_bounded_anchor_envelope): head `27 passed in 42.54s` == base 032b158 `27 passed in 42.40s`; FAILED-id diff empty (`ID_SETS_IDENTICAL`) | PASS |

## SHAPE (G-SHAPE-FINDING)

- harness/hooks.py: SHAPE none — 11-line guard inside the existing envelope branch (`_lane_section_text`); the new import is the root-tier shim, no new module, no parallel helper.
- tests/emit_schema/test_m04_08b_render_emit.py: +5 tests in place (same fixtures/helpers `_pick`, `_split_envelope`).
- docs/EMIT-SPEC.md §11 TURN-SCOPED paragraph (line 398) + docs/module-map.md row 153 (harness/hooks.py 109.3 KB / 2261 L / 37-1).

## Findings (non-blocking)

- F1-edge: read and write both come from `state.current_turn_id_or_none`; if the turn counter advances between the consult note and the display edge, the pair is dropped (fail-closed, no render emit). Not observed in the tests; behaviour is the intended fail-closed direction.
- F2: `_turn_id` is patched in tests through the pre_render shim (`_ShimModule.__setattr__` writes to the owning lanes/uncensored/knobs module), consistent with the write site.

## Out of scope (carried, not re-run)

test_m70 t3/t5, test_m53_05_r18_state::test_genuinely_unattested_*, FR-1 inert shim patch sites, test_m93 a5/b2, test_m35_04, tests/config 44/48/3, docs_drift_check MISSING gate/registration.py.

## Verdict

PASS at 2a04c49: the stale render pair no longer renders on a later turn (probe 032b158 True → 2a04c49 False, envelope still present, no stale answer/route/turn), the fresh-consult path is unchanged (13 seam tests, turn-7 render still True), banner/render levels emit neither, harness-no-upward stays KEPT with lint 10/0 via the root-tier pre_render shim, carrier untouched (0 EMIT-RENDER in inject.py, parity pins green), 102 + 13 tests green, structure_check 71/187, and the anchor/display spot set is 27 passed on both heads with identical id sets.
