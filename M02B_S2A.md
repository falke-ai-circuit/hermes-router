# M02B-03 — T18 S2a pure move: emit-schema pack → kernel/schema/

| field | value |
|---|---|
| unit | M02B-03 (wf_router, milestone M02B) |
| owner | coder=build |
| repo | /opt/data/plugins/hermes_router (worktree /opt/data/tmp/router/m02b_03/hermes_router, branch m02b-03) |
| base (measured) | `408d80068669fe5d65af980f15333cdd74e1e9f5` (origin/remove-swap, M02-16) |
| commit (head) | `e581348011b4fa5936827fa7b23389f9331dc17b` |
| pushed | `origin/remove-swap 408d800..e581348` |
| at_target | `at_target 28/142 (19.7%)` · `at_target r8 rows 25/136 (18.4%) — floor 25` |
| reviewed_by | pending |
| verdict | pending |
| verdict_sha_of_head | e581348011b4fa5936827fa7b23389f9331dc17b |

## What S2a moved (ARCH_SPEC_FIT §1 authority)

PURE MOVE, tests unchanged, no prompt-text edits, no renamed public functions.

| old path | new path (r9' home) | body diff vs base |
|---|---|---|
| features/banners/emit_fields.py | kernel/schema/fields.py | `diff` = empty (byte-identical, 645 L) |
| features/banners/emit_envelope.py | kernel/schema/envelope.py | line 1 docstring path note; line 29 `from . import emit_fields` → `from . import fields` (2 lines only) |
| — | kernel/__init__.py (new) | docstring only |
| — | kernel/schema/__init__.py (new) | docstring + package re-exports `fields`, `envelope` and S2a aliases `emit_fields`/`emit_envelope` (see below) |

- Old paths kept as **module-identity aliases** (`sys.modules[__name__] = _impl`), so
  `import hermes_router.features.banners.emit_fields` IS `hermes_router.kernel.schema.fields`
  (verified: `ef is f True`, `ee is e True`; bare-root `features.*` path too). Monkeypatch-through-old-path
  therefore acts on the moved module exactly as before; tests stay unchanged.
- 16 production import sites repointed to `kernel.schema.{fields,envelope}`
  (post_enrich, decision_midturn ×3, anchor_exec ×2, decision_extract, completion_audit,
  gate/registration ×2, gate/orchestration ×2, features/banners/unified_inject).
- kernel/schema is a **new L0 top-level package beside core/** (ARCH_SPEC_FIT §6 trap 2: rename OUT of
  core/, never a subdirectory — otherwise every `core.schema` import inside core is illegal).
- The frontier seam's G3a fault-injection probe (tests/decision_lane/test_v6345_frontier_schema.py)
  keys on the imported name `emit_fields`; the seam imports `from ..kernel.schema import emit_fields`
  and kernel/schema `__init__` exposes the alias (canonical module is `kernel.schema.fields`) so the
  failure path stays testable with the suite unchanged.

## Gaps recorded for the M02B-04 gate (ARCH_SPEC_FIT §1 modules without a source on disk)

| module/step | why no source | which M03 unit fills it |
|---|---|---|
| kernel/schema/declaration.py | NEW per §1 (`FieldSpec`, `LaneDeclaration`, `RequestSpec`, `RenderSpec`, `InjectSpec`, `PromptSpec`) — no source exists | M03-02 (spec §4) |
| kernel/schema/declarations.py | NEW per §1 (4 lane rows + midturn alias, DATA) | M03-02 |
| kernel/schema/context.py | NEW per §1 (9-slot table + caps, names/limits only) | M03-02 (spec §3; needs S2b port work) |
| kernel/schema/__init__.py family registry | §1 assigns the `EMIT-ENVELOPE/2` vs legacy `/1` version gate; nothing to move — only seeded (docstring + re-exports) | M03-02 |
| kernel/contracts/ports.py | NEW (`Clock`, `Hub`, `ShownSha`) | S2b (E16 parity port, before M03) |
| kernel/config/schema.py | NEW (generated config rows) | M03 |
| features/envelope/unified.py → absorbed into kernel/schema/envelope.py | absorption is a spec merge/behaviour step, not a pure move | M03-02 (spec §1/§2) |
| features/banners/unified_inject.py | not in the schema pack; r8/r9' home is pipeline/emit/inject.py (S5), left in place | S5 |

`features/detection/declaration.py` was inspected and is NOT §1's `declaration.py`: it is the
uncensored-lane self-declaration routing trigger (`<turn declined=...>` anchor), unrelated to the
`LaneDeclaration` schema — not moved.

## .importlinter rewrite (ARCH_SPEC_FIT §6)

- `core-purity`: source_modules gains `hermes_router.kernel`; forbidden list gains `hermes_router.kernel`
  (kernel is a second L0 source; a new router module must not be importable from kernel).
- `core-no-cli`: source_modules gains `hermes_router.kernel` (kernel-no-cli keeps the rule verbatim).
- 3 pre-existing function-local try/except late-binds inside the moved modules are carried as
  ignore entries with owners (not a licence — the L0 boundary stands for every new kernel edge):
  C16 kernel.schema.envelope → hermes_router.frames; C17 kernel.schema.fields → hermes_router.povs;
  C18 kernel.schema.fields → hermes_router.unc_template (docs/edge-ledger.tsv rows added).
- Ladder contracts untouched (11 direct upward edges pin unchanged).

## Acceptance evidence (all commands run in the worktree at e581348)

1. lint-imports (unit venv, PYTHONPATH=/opt/data/tmp/router/m02b_03):
   `Contracts: 8 kept, 0 broken.` rc=0

2. Moved modules importable from new paths; no stale imports of old paths in production:
   ```
   new paths import ok: EMIT-FIELDS/2 EMIT-ENVELOPE/1
   old paths alias same module: True True        (rc=0)
   grep -rnE "features\.banners (import|\.) ?emit_(fields|envelope)|from \. import emit_envelope" --include=*.py . \
     | grep -v "^./tests/" | grep -v "^./features/banners/emit_"   → NONE
   ```
   (tests keep importing the old path on purpose — tests unchanged; they resolve to the same module.)

3. structure_check rc=0, 0 unmapped; module-map rows updated in same commit:
   ```
   structure_check: 142 production modules, 142 map rows, 0 deleted, 0 unmapped
   at_target 28/142 (19.7%)
   at_target r8 rows 25/136 (18.4%) — floor 25
   structure_check: OK — every production module is mapped and on its declared path
   ```
   (`tools/structure_check.py` AREAS gained `kernel`; docs/module-map.md refreshed shim rows + new kernel/ section;
   docs/structure-map.tsv: two NEW rows + the two old paths marked DELETE shim.)

4. gen_config --check: `in sync: 205 keys (section 'hermes_router')` rc=0

5. docs_drift_check: default rc=0; `--anchors`: `OK — 27 anchors resolve (module, line and symbol)` rc=0
   (docs/mechanisms.md §8/§9 re-anchored to kernel/schema/fields.py:27 — line numbers preserved;
   docs/EMIT-SPEC.md + edge-ledger.tsv updated in the same commit.)

6. Test suite scope (pytest -q, addopts -m "not live", 21 files / 5 dirs):
   ```
   tests/emit_schema tests/envelope
   tests/delivery/{test_v63414_m01b25_pre_render_labels,test_m01b15_post_enrich,test_m113_unified_emit,
     test_m117_option_quality,test_m104_emit_schema_audit,test_m99_emit_fields,test_v63413_frontier_shown,
     test_m114_lane_block_aggregation,test_m01b27_audit_post,test_m01b27_frontier_pre,test_v700_emit_parity}
   tests/routing/{test_v6341_round1,test_v700_unified_inject}
   tests/decision_lane/{test_v6344_emit_fields2,test_v6345_frontier_schema}
   tests/config/{test_importlinter_parses,test_p4_schema_budgets}
   tests/{test_m02_10_edge_ledger,test_structure_check_floor,test_architecture_doc_contract}
   → 2 failed, 255 passed in 218.69s
   ```
   Both failures are the two baseline-pinned reds (tests/baseline_failures.txt rows for
   test_p4_schema_budgets::test_a2_no_hermes_cli_imports_outside_core_config_access and
   ::test_b_no_max_tokens_literals_outside_budgets) — reproduced identically on the clean 408d800
   tree (m0216 worktree: 2 failed, 10 passed). No new failures.
   tests/test_import_guard_liveness.py likewise fails its 2 known cases identically at clean 408d800
   (pre-existing, not caused by this move).
