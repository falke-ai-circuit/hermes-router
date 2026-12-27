# Contributing to hermes-router

## Environment setup

- Python 3.11+ (stdlib-first: the L0 core layer depends on nothing but
  stdlib; the plugin must stay importable under the gateway's
  `hermes_plugins.*` alias).
- `pip install pytest ruff` (+ `import-linter` for the layer check).
- Dev copy: clone the repo (canonical = the plugin's own git repo); tests
  run from the repo root with `pytest tests -q`.

## Test doctrine

- **Two gates:** the mock suite (`pytest tests -q`, hermetic, fully mocked —
  no test may make a real provider call, no keys in env) and the behavioral
  battery (runs orchestrator-side against a live canary profile; see
  `benchmarks/METHODOLOGY.md` for the oracle pitfalls before trusting a
  result).
- **Cheap models in test legs:** any test leg that exercises a consult path
  must stub the model or use a cheap fixture-tier endpoint. Nothing in the
  suite bills a frontier/render provider.
- Live smoke is exactly ONE cheap call (`test_router_live.py -m live`,
  max_tokens 16, key-gated skip) — never part of the default run.
- **Baseline reds are pinned.** `tests/baseline_failures.txt` pins known-reds;
  `bash scripts/ci.sh` must show no NEW reds (`scripts/gate.sh` must verdict
  `EQUALS_BASELINE`; `tools/baseline_check.py` carries the full pin
  semantics). Do not delete a pinned red without removing its pin and naming
  the reason in the commit.

## Where new code goes

New modules go into a package (`core/`, `features/`, `passes/`, `gate/`,
`api/`). Root-tier modules are legacy; do not add root modules. The root tier
is outside the import guard; the package contracts in `.importlinter` must
keep passing. If you add a module under `features/` or `lanes/`, add it to
the `features-lanes-no-root` enumeration in `.importlinter` (`as_packages =
False`) — `tests/test_import_guard_liveness.py` fails if one is missing.

## Add-a-lane recipe

1. Define the `LaneSpec` data row in `lanes/builtins.py` (see
   `docs/lanes.md` for the field table): `id`, `phrases` (or a new pack
   entry in `features/patterns/packs/lane-phrases.json`), `pre_patterns`
   if the lane fires mechanically, `marker_strings` (REQUIRED — sentinel
   firewall; routed turns never re-trigger routing), plus
   `commands_switch` / `seams` / `contract` the lane needs.
2. Register it (import-time fail-loud; keep VALID_ROUTE_LANES order).
3. Fixtures: add phrase/variant rows to the lane-phrases pack.
4. Witness: every lane output must be recognizable by its
   `marker_strings` and stay out of canonical rows (artifacts only at
   the delivery edge).
5. Tests: a parity test if transplanted from an original table
   (byte-identical literals), plus behavioral tests in
   `tests/<functional-group>/` (see `docs/testing-history.md` for the
   grouping).

## Add-a-pattern-row recipe

1. Edit the pack data (`features/patterns/packs/*.json`) — patterns are
   data, not code (P7 engine). Fixture corpus rows go in
   `features/patterns/corpus/*.json`.
2. Keep literal parity with any consumer that still asserts the original
   table (the registry parity tests).
3. Add/extend a test in `tests/classification/` proving the row fires on
   its family and stays inert on meta-discussion (audit mentions, quotes).

## Patchpoint rules

- `core/patchpoints.py` is the ONE legal monkeypatch surface. Tests and the
  seam probe go through it; ad-hoc monkeypatching elsewhere in the package
  is forbidden. Tests use `core.telemetry.isolate(gate, fn)` boundaries.
- Never reintroduce a deferred `from hermes_router import ...` late-binding
  in engine code — import `core.telemetry` directly (the cycle is dead).

## Swallow-audit contract

`tools/swallow_audit.py` compares current-source swallow sites against
`tests/swallow_baseline.json` (recorded at P6). The audit FAILS when any
non-registered swallow appears or a baseline row disappears without a
recorded justification. Any new `except: pass`-shaped handler must either
telemetry-log or be added to the baseline with a reason. CI runs it in
regression-only mode (no baseline updates).

## CI gates (`scripts/ci.sh`)

ruff → pytest (mock suite, hermetic) → swallow_audit (regression-only) →
import-linter layer check → docs-drift check (the module/layer tables in
docs/architecture.md must not reference missing files) → battery pointer
(the behavioral battery runs orchestrator-side, not in CI).

### Where scripts/ci.sh runs

`scripts/ci.sh` runs on the operator/host shell, from the repo root, against
whatever `python3` is on PATH. It is NOT hermetic about its interpreter, so the
image must provide:

- `pytest` + `pyyaml` — the `pytest` step and the knob-gate step
  (`tests/config/test_m25_02_no_undeclared_key_reads.py` + `tests/test_m02_10_edge_ledger.py`)
  need both. The knob-gate step checks `import pytest, yaml` and fails with an
  explicit ERROR line naming the interpreter when either is missing (M02-16) —
  a missing image dependency must not read as a gate failure.
- `ruff` and `lint-imports` (import-linter 2.15) — the two steps SKIP with a
  printed line when absent, so a machine without them reports neither PASS nor
  FAIL for those contracts.
- `pyyaml` is also required by `scripts/gen_config.py --check` and the manifest
  tests under `tests/config/`.

The unit venv used for the M02 series is
`/opt/data/tmp/router/m0210/venv` (pytest 9.2.0, ruff 0.17.8, import-linter,
pyyaml 6.0.4); `PYTHONPATH` must hold the directory that CONTAINS the
`hermes_router` package for `lint-imports` (`grimp` locates the package through
`sys.path`).

## PR checklist

- [ ] Suite green (`scripts/ci.sh` or `pytest tests -q`) — no NEW reds vs
      `tests/baseline_failures.txt` (`VERDICT=EQUALS_BASELINE`)
- [ ] CHANGELOG.md entry for the next version
- [ ] New knobs documented in `docs/operator-guide.md` + present in
      `core/schema.py` SCHEMA
- [ ] Docs gates green: `python3 tools/docs_drift_check.py`;
      `pytest tests/test_architecture_doc_contract.py -q`;
      `pytest tests/test_import_guard_liveness.py -q`
- [ ] New lane outputs registered in the sentinel firewall
- [ ] No new top-level imports of `hermes_router` inside gateway code paths
      (use relative imports)
