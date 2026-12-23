VERDICT PASS-WITH-CONDITIONS docs/RESTRUCTURE-PROPOSAL.md aadea62 suite: not run (document review)

# Round-6 review — hermes_router restructure proposal (r6)

Repo: `/opt/data/tmp/m59/swap/hermes_router`, branch `remove-swap`, HEAD
`aadea623a58cb81b826964d22f2acd64172c6de7`, parent `93e85ba`. Artefact:
`docs/RESTRUCTURE-PROPOSAL.md`, 641 lines, 56,083 B, sha256
`a71777426be3669de30eb20de58de379adafb36880e8e581358510916dfc6237`.
Diff `93e85ba..aadea62`: docs + the round-5 review only (53 doc lines, 191
insertions / 20 deletions, no code delta). Base for all measurements: `2edc30d`.

Method (E2, re-run here): `git ls-tree`/`git show` at `2edc30d` for the module
set and LOC; AST scan of every package `.py` for `persona_card` /
`instinct_frame` import sites; re-read `scripts/ci.sh`, `scripts/gate.sh`,
`scripts/install.sh`, `.github/workflows/ci.yml` for `scripts/*.py` references;
parsed every markdown table for cell count; checked every §2.4 / Appendix A
target against the §2.2 tree; re-parsed `tests/baseline_failures.txt`. No suite
run.

SHAPE none — document review; r6 adds no code.

## Closure of N1–N9

| N | r6 claim | Status | Evidence |
|---|---|---|---|
| 1 | Appendix A `instinct_frame.py` → `kernel/contracts/instinct_frame.py` | CLOSED | l.633 row now matches §2.4 l.356-357 and tree l.240. Rationale (imports `persona_card` + `sqlite3`) matches AST of the file (l.116/126 `persona_card`, l.53 `sqlite3`); `persona_card` itself imports only `hermes_constants` + `config_access` (AST). |
| 2 | `decisions.py` → `kernel/state/decisions.py`; `delivery_integrity.py` → `pipeline/integrity.py`; "every one of the 136" true | CLOSED | §2.4 l.309-312; both destinations present in the §2.2 tree (l.238, l.249). Independent coverage: all 136 non-`__init__` modules resolve to a stated destination (explicit bullet, Appendix row, or the `features/detection/*` / `api/*` / `features/envelope/*` / `passes/*` rules); none without. Destination legality spot-checked: `core/decisions.py` imports only `suggestions` + `telemetry` (kernel→kernel); `core/delivery_integrity.py` imports `provenance_footer` + `session_store` + `gate.registration` (pipeline → pipeline/kernel after E3 moves `RENDER_SECTION_SEP` to `kernel/contracts/format.py`). |
| 3 | S2 rewrites `scripts/ci.sh:24/:34`, `scripts/gate.sh:85` + `--status` paths same commit; S2 gate `bash scripts/ci.sh` green; §4 names `tools/baseline_check.py` | CLOSED | Call sites real at base: `ci.sh:24` `python3 scripts/swallow_audit.py`, `ci.sh:34` `python3 scripts/docs_drift_check.py`, `gate.sh:85` `"$PYTHON" "$ROOT/scripts/gate_classify.py"`. `gate.sh:27` + `:31` are the `--status` comment references to `scripts/gate_classify.py` / `scripts/baseline_check.py`. `ci.yml` has no `scripts/` reference; `install.sh` has none. `gate_classify.py:50` imports `baseline_check` via `_HERE` sys.path — survives the co-move to `tools/` (both files land there); `REPO_ROOT = dirname(_HERE)` stays the repo root. §4 gate-runner line updated. |
| 4 | §1.2 dev enumeration = 10 + 3 + 11 + 1 = 25 | CLOSED | l.59-60. Counts measured at `2edc30d`: detcorpus 10, benchmarks 3, scripts non-`gen_config` 11 (the 12th, `scripts/gen_config.py`, is in the §1.2 config cluster and mapped in §2.4 l.304), `lane_certify.py` 1. LOC: 1,427 + 1,247 + 2,124 + 62 = 4,860 ✓. |
| 5 | Appendix A header: 11 py move, 3 shells stay | CLOSED | l.607-609. The 11 is the unnamed scripts set (sums 2,124 ✓); headers scoped to the 42 unnamed modules. |
| 6 | Caller list complete; "seven files / eleven sites" | PARTIAL — list is complete, the count is wrong | AST at base finds 11 files / 15 sites, all 15 listed with correct lines: `__init__:25`, `anchor_exec:2625`, `completion_audit:2642,2671`, `core/canonical:132`, `decision:2311,2319`, `instinct_frame:116,126`, `method_card:42`, `pre_render:1245,1311`, `reflex_lane:37`, `refusal_doctrine:68`, `render_payload:463`. No unlisted importer exists (grep + AST agree). The stated number (l.358-359) is the function-local subset only (7 files / 11 sites); 4 module-level imports (`__init__:25`, `method_card:42`, `reflex_lane:37`, `refusal_doctrine:68`) are in the list but not in the number → C1. |
| 7 | Root vs core prefixes (`session_lease.py`, `render_inbox.py`) | CLOSED | l.299-301: "the **root** modules `session_lease.py` … `render_inbox.py`"; matches `git ls-tree` (both at repo root, not `core/`). |
| 8 | §2.8 row label | CLOSED | l.481 "pre-commit (ruff) + CI mypy", matching the mechanism column (mypy in `ci.sh`, not pre-commit). |
| 9 | Milestone table 3 columns | CLOSED | l.514 header + 9 rows = 3 cells each; all 11 tables in the doc parse to header cell count, 0 mismatches. |

## C1 — count line contradicts its own enumeration (non-blocking, text only)

l.358-359: "**Seven files, eleven sites** (the S2 move ledger carries all of
them):" followed by an enumeration of **11 files / 15 sites**. Measured by AST at
`2edc30d`: 15 import sites in 11 files (4 module-level: `__init__.py:25`,
`method_card.py:42`, `reflex_lane.py:37`, `refusal_doctrine.py:68`; 11
function-local in 7 files — `anchor_exec`, `completion_audit`×2,
`core/canonical`, `decision`×2, `instinct_frame`×2, `pre_render`×2,
`render_payload`). The 7/11 figure is the nested subset only and will under-count
the move ledger by the four top-level imports — the ones that fail at import
time if dropped.

Fix (one line): "**Eleven files, fifteen sites** (four at module level, eleven
function-local)". Nothing else in §2.4 changes.

## Regression sweep (r5-right items)

| Item | Result |
|---|---|
| E15 reason tokens → `kernel/contracts/decision.py`, re-exported by `pipeline/deliver.py` | present l.204, l.315-318; `core/turn_provenance.py:74` really imports `REASON_MAIN_COMPLIED` from `.delivery_decision` (defined `core/delivery_decision.py:99`) |
| Four classifier entry points, stay four | l.48-52, D5 l.125, l.319-322; tree l.245 |
| D5 non-merge | l.125, l.170-172, S4a l.521 |
| S3b / S4a / S4b rows | l.520-522 intact, S4b = `debug_banner` retirement, l.331-332 "not S4a" |
| `debug_banner` retirement wording | l.331-332, l.522, l.581 |
| Baseline 40 required + 7 optional = 47 | re-parsed `tests/baseline_failures.txt`: 40 + 7 ✓ (l.130, l.536) |
| 147 package / 11 `__init__` / 136 non-init / 84,309 LOC | re-measured ✓ |
| 19 files ≥1,000 LOC = 42,984 = 51.0% | re-measured ✓ |
| Appendix A sums 7,241 + 4,860 = 12,101 (14.4%) | re-summed ✓ (17 rows / 25 dev) |
| Every §2.4 destination present in §2.2 tree | 60 file-level targets checked, 0 absent |
| Table cell counts | 11 tables, 0 mismatches |

## Observations (no text change required)

- `scripts/gate.sh` does not invoke `baseline_check.py`; `--status` calls
  `gate_classify.py`, which imports `baseline_check` (l.50). The §4 chain is
  `gate.sh → gate_classify.py → baseline_check.py`; both files move to `tools/`
  together, so the bare import still resolves.
- The S2 gate proves `bash scripts/ci.sh`; it does not exercise `gate.sh`. The
  S2 review should run `bash scripts/gate.sh --status /nonexistent` (expects the
  usage/no-such-log path) once to prove the wrapper still resolves after the
  rewrite.
- `gate/registration.py:38` and `core/__init__.py:5` docstrings name
  `scripts/rewrite_imports.py` / `scripts/import_portability.py`; docstring-only,
  not a call path.

## Verdict

PASS-WITH-CONDITIONS. N1–N3 (the three round-5 blockers) are closed, N4–N5 and
N7–N9 closed, N6 closed on the list and open only on the arithmetic (C1).

Condition: change l.358-359 to "eleven files, fifteen sites" (or the
four-module-level/eleven-function-local split). That is a text fix inside §2.4,
one line, no destination and no step changes; no re-review of the closure set is
needed once it reads eleven/fifteen. Coder may cut `restructure/v7` and start S0
(the S0 work — anchors, tag, `docs_drift_check` regex + negative control,
pre-commit, mypy empty list, ADR-0001 — does not depend on this count); the
count line should be corrected before the S2 move ledger is generated from §2.4.
