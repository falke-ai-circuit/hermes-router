#!/usr/bin/env bash
# scripts/ci.sh — P8b CI gate chain (Block C, roadmap).
# Usage: bash scripts/ci.sh            (run from repo root or anywhere)
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
FAILED=0

step() { echo "=== $1 ==="; }

step "ruff (errors-only gate; style classes are a future ratchet — see ruff.toml)"
if command -v ruff >/dev/null 2>&1; then
    ruff check . || FAILED=1
elif python3 -m ruff --version >/dev/null 2>&1; then
    python3 -m ruff check . || FAILED=1
else
    echo "SKIP: ruff not installed"
fi

step "pytest (mock suite, hermetic)"
python3 -m pytest tests -q -p no:cacheprovider -m "not live" || FAILED=1

step "swallow_audit (regression-only)"
python3 tools/swallow_audit.py || FAILED=1

step "import-linter (layer check L0<-L1<-L2<-L3<-L4)"
if command -v lint-imports >/dev/null 2>&1; then
    lint-imports || FAILED=1
else
    echo "SKIP: import-linter not installed"
fi

step "docs-drift check (architecture.md module table vs tree + mechanisms.md anchors)"
python3 tools/docs_drift_check.py || FAILED=1
python3 tools/docs_drift_check.py --anchors || FAILED=1
python3 tools/docs_drift_check.py --frozen || FAILED=1

step "structure_check (docs/structure-map.tsv: every prod .py mapped, at-target ratchet)"
python3 tools/structure_check.py || FAILED=1

step "gen_config check (config.example.yaml in sync with core/schema.py)"
python3 scripts/gen_config.py --check || FAILED=1

step "knob gate (M25-02 undeclared key reads + G4 edge ledger ratchet)"
# M02-16: this step needs an interpreter with pytest + pyyaml. Fail with a
# legible message instead of a bare ModuleNotFoundError traceback; the step's
# logic is unchanged. Where ci.sh is expected to run: CONTRIBUTING.md §
# "Where scripts/ci.sh runs".
if ! python3 -c "import pytest, yaml" >/dev/null 2>&1; then
    echo "ERROR: knob-gate step cannot run: $(command -v python3 || echo python3) lacks pytest and/or pyyaml."
    echo "       install both (pip install pytest pyyaml) or point PATH at a venv that has them;"
    echo "       see CONTRIBUTING.md 'Where scripts/ci.sh runs'. The gate was NOT evaluated."
    FAILED=1
else
    python3 -m pytest tests/config/test_m25_02_no_undeclared_key_reads.py \
        tests/test_m02_10_edge_ledger.py \
        tests/config/test_importlinter_parses.py \
        tests/test_structure_check_floor.py -q -p no:cacheprovider || FAILED=1
fi

step "battery pointer"
echo "NOTE: the behavioral battery runs orchestrator-side against a live"
echo "canary profile (benchmarks/behavioral_battery.py) — it is NOT part"
echo "of CI; see benchmarks/METHODOLOGY.md before trusting a result."

if [ "$FAILED" -ne 0 ]; then
    echo "CI: FAIL"
    exit 1
fi
echo "CI: PASS"
