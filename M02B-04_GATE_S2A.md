M02B-04 — T19 gate: S2a pure move (M02B-03 at e581348)

reviewed_by: reviewer
verdict: PASS
verdict_sha_of_head: e581348011b4fa5936827fa7b23389f9331dc17b

Subject: commit `e581348011b4fa5936827fa7b23389f9331dc17b` on `origin/remove-swap` (parent `408d80068669fe5d65af980f15333cdd74e1e9f5`), measured in a fresh detached worktree `/opt/data/tmp/router/m02b_04/head/hermes_router` (clean), base worktree `/opt/data/tmp/router/m02b_04/base/hermes_router` at `408d800`. Child artefact `/opt/data/tmp/router/M02B_S2A.md` (7631 B, sha256 `bedb40bfa949…`) — claims below gated from disk, not from its prose. `origin/remove-swap` was `e581348` at gate time (main checkout `test/universal-lane-config` carries later record commits only).

## Per-item table

| # | claim | measured at e581348 | PASS/FAIL |
|---|---|---|---|
| 1 | fields.py is the old emit_fields body, byte-identical | `git show 408d800:features/banners/emit_fields.py \| sha256sum` = `e23cd9cf7c1c…3d88` = sha256 `kernel/schema/fields.py`; both 645 L | PASS |
| 1 | envelope move touches only docstring + `from . import fields` | diff `408d800:features/banners/emit_envelope.py` vs `kernel/schema/envelope.py`: exactly 2 lines — line 1 docstring (path note), line 29 `from . import emit_fields as _ef` → `from . import fields as _ef`; both 328 L | PASS |
| 1 | no prompt-text edits | 21 files in `git diff --name-only 408d800 e581348`; none is `unc_template.py` or any prompt/template file (grep -iE "template|prompt" → none) | PASS |
| 1 | no renamed public functions | bodies byte-identical (fields) / 2-line diff (envelope) → no def/class name changed; AST surface unchanged | PASS |
| 2 | old paths are module-identity aliases | `features/banners/emit_fields.py` and `emit_envelope.py` are 13-line shims: `from ...kernel.schema import fields as _impl` (fallback `from kernel.schema import fields as _impl`), then `sys.modules[__name__] = _impl`. Probe: `of is f → True`; `oe is e → True`; parent attr `b.emit_fields is f → True`; `importlib.import_module(old) is f → True`; `of.__name__ == hermes_router.kernel.schema.fields`. | PASS (see RULING) |
| 2 | 16 production import sites repointed | measured **14** sites in 8 files (unified_inject 1, post_enrich 2, decision_extract 1, decision_midturn 3, anchor_exec 2, gate/registration 2, gate/orchestration 2, completion_audit 1) + 1 line inside the moved envelope module; the child's own parenthetical sums to 14. No stale production import of the old path left (grep empty). | PASS (claim count off by 2 — N1) |
| 3 | lint-imports 8 contracts, rc=0 | `Contracts: 8 kept, 0 broken.` rc=0. Contract names identical to 408d800 (8 sections, 8 names); core-purity ignored imports 10 → 13. | PASS |
| 3 | C16–C18 are real live edges, ledgered | `# edge:` comments in `.importlinter` for three entries: kernel.schema.envelope → hermes_router.frames (envelope.py:82, function-local try/except), kernel.schema.fields → hermes_router.povs (:386,388), kernel.schema.fields → hermes_router.unc_template (:493). `docs/edge-ledger.tsv` gained C16/C17/C18 rows (owner named, carry-set). Gate test: `ignore entries 32 across 7 contracts; ledger rows 34`; G4 pin 11 unchanged. | PASS |
| 3 | no contract dropped / widened | no contract removed (8 → 8, same names); `.importlinter` diff removes nothing but the two `source_modules = hermes_router.core` lines (replaced by lists adding `hermes_router.kernel`); forbidden list only gains `hermes_router.kernel`. | PASS |
| 3 | enforcement is live (not a dead assertion) | planted `import hermes_router.decision` at the end of `kernel/schema/fields.py` → `core/ must not import other hermes_router modules (L0) BROKEN`, `Contracts: 7 kept, 1 broken.` rc=1; reverted (`git checkout`). | PASS |
| 4 | suite 2 failed / 255 passed over the named 21 files | re-ran the same 21-file scope at e581348: `2 failed, 255 passed in 166.44s`; `FAILED tests/config/test_p4_schema_budgets.py::test_a2_no_hermes_cli_imports_outside_core_config_access`, `::test_b_no_max_tokens_literals_outside_budgets` — both listed in `tests/baseline_failures.txt` (:117, :67). Same two at clean 408d800 on the same two files: `2 failed, 13 passed` (identical names, head identical). | PASS |
| 5 | structure_check | `142 production modules, 142 map rows, 0 deleted, 0 unmapped`; `at_target 28/142 (19.7%)`; `at_target r8 rows 25/136 (18.4%) — floor 25`; OK rc=0 | PASS |
| 5 | gen_config / docs_drift | `in sync: 205 keys (section 'hermes_router')` rc=0; `docs-drift: OK` rc=0; `docs-drift --anchors: OK — 27 anchors resolve` rc=0. Anchor list re-read: 27 anchors, the 4 in §174/175 now read `kernel/schema/fields.py:27`, `validate:209`, `compose:529`, `strip_envelope:500`; no anchor points at the moved old path. `docs/mechanisms.md` :161-175 updated; module-map/structure-map rows updated (two NEW kernel rows; old rows marked DELETE shim). | PASS |
| 6 | gaps (no source modules) made no behaviour | `kernel/schema/` = `__init__.py`, `envelope.py`, `fields.py` only; no `declaration.py`, `declarations.py`, `context.py`; `features/envelope/unified.py` untouched (not in diff); `kernel/__init__.py` docstring only; `kernel/schema/__init__.py` docstring + re-exports + two alias names (`emit_fields`, `emit_envelope`) only. Child artefact names M03-02 for all of them; `kernel/schema/__init__.py` docstring names M03-02. | PASS |

## RULING on the alias layer (item 2)

Acceptable as a pure-move device. It is the only way to satisfy "tests unchanged" while the pure move is graded from the same tree: `sys.modules[__name__] = _impl` makes the old path the SAME module object (identity probe above), so monkeypatch-through-old-path and `from features.banners import emit_fields` behave exactly as at 408d800 — verified by `of is f`, parent-attr identity and reimport identity. It adds no behaviour and no new import edge. Removal owner named: **M03-02** (the spec-build unit that rewrites these modules' public surface and the tests that still import the old path; its commit must delete the two shims and the `kernel/schema/__init__.py` alias names once zero importers remain). Carried row for M03; no other unit may delete them earlier (the test suite still imports the old path).

## Notes (non-blocking)

N1 — child artefact says "16 production import sites repointed"; measured 14 (its own parenthetical lists 14). No code consequence; the repoint is complete (grep shows zero old-path production importers).
N2 — `at_target 26/140 → 28/142`: the two new `kernel/schema/*.py` rows have target == src (class NEW), so they count as at-target; r8 metric unchanged at 25/136 floor 25. Correct accounting, worth stating.
N3 — a worktree directory NOT named `hermes_router` makes `tests/config/test_importlinter_parses.py::test_every_module_named_in_the_config_exists` fail (it derives PKG_PARENT from REPO_ROOT and looks for `hermes_router/<module>`); in a correctly named tree it passes (13 passed / 2 failed on the two config files). Environment artefact of my checkout, not a defect.
N4 — `tests/test_import_guard_liveness.py`: 2 failed at head and 2 failed identically at clean 408d800 (needs `lint-imports` on PATH; 2 skipped without it). Pre-existing, unchanged by the move.

## Verdict

PASS at `e581348011b4fa5936827fa7b23389f9331dc17b`. The move is pure (fields byte-identical; envelope 2-line diff; no prompt edits; no renamed public functions); the alias layer is accepted with M03-02 named as its removal owner; `.importlinter` keeps 8 contracts, 0 broken, rc=0, and the enforcement was proved to bite (planted import → broken, rc=1); the 21-file suite is 2 failed / 255 passed with both failures baseline-pinned and reproducing at clean 408d800; structure/gen_config/docs numbers re-measured at head; the no-source gaps are declared and owned by M03-02. Unlocks M02B-05 (S2b port).
