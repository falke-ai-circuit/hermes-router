# M02B-05 — T20 S2b: E16 shown_sha port (S2b)

| field | value |
|---|---|
| unit | M02B-05 (wf_router, milestone M02B) |
| owner | coder=build |
| repo | /opt/data/plugins/hermes_router (worktree /opt/data/tmp/router/m02b_05/hermes_router, branch m02b-05) |
| base (measured) | `94a2627ba9cf923d07713ae301a024467ae3e5cd` (origin/remove-swap, M02B-04 gate PASS) |
| commit (head) | `1a9e7a29d46ca86a7029b677a7abd5f8bf2bb05c` |
| pushed | `origin/remove-swap 94a2627..1a9e7a2` |
| reviewed_by | pending |
| verdict | pending |
| verdict_sha_of_head | 1a9e7a29d46ca86a7029b677a7abd5f8bf2bb05c |

## Measured at base 94a2627

- `grep -n "gate" features/banners/unified_inject.py` → the gate import is the function-local
  `from ...gate import registration as _reg` inside `_shown_sha` at **:740** (brief's `:602` is the
  r8/r7 line and is stale at this head; no module-level gate import existed at base).
- The display-edge reader is `gate/registration.py::_lane_display_material` (:1485, signature
  `(lane, material, session_id="", blocks=None) -> str`), the parity oracle's only reach.
- `.importlinter` `features-no-upward` carried the sole features → gate exemption:
  `# edge: E16` / `hermes_router.features.banners.unified_inject -> hermes_router.gate.registration`.
- `docs/edge-ledger.tsv` row E16 (port, S2b) and E17 (extras-key-table fold, S2b).

## What landed (commit 1a9e7a2, 10 files, +68/-19)

1. `kernel/contracts/__init__.py` (new) + `kernel/contracts/ports.py` (new, 41 L, 1 class):
   L0 port protocol `ShownSha` — `__call__(lane, material, session_id="", blocks=None) -> str`,
   the display-edge reader the parity oracle hashes. `kernel/contracts/` imports nothing from the
   router (typing only).
   `Clock` and `Hub` (r9 §1 list) are **not defined**: at head no cross-layer call site asks for
   either through a port (clock reads are local `time` calls; the hub is reached only from gate/hub
   code itself). Recorded in `ports.py` docstring and `docs/module-map.md`; not invented.
2. `features/banners/unified_inject.py`: module-level `_SHOWN_SHA: Optional[ShownSha] = None`,
   `set_shown_sha_port(port)`; `_shown_sha()` reads `_SHOWN_SHA` and returns `""` when unwired
   (fail-open preserved); the function-local `from ...gate import registration` is DELETED.
   Top-level import added: `from ...kernel.contracts import ports as _ports` (kernel is L0).
3. `gate/registration.py`: `_wire_shown_sha_port()` defines the adapter over the module global
   `_lane_display_material` (resolved at call time, so `tests/routing/test_v6341_round1.py`'s
   monkeypatch on `reg._lane_display_material` still reaches the parity oracle) and calls
   `unified_inject.set_shown_sha_port(...)`; module-level call at EOF so the port is wired when
   the package hub is imported (tests import the hub, not `register(ctx)`).
4. `.importlinter`: E16 ignore entry removed from `features-no-upward` (contract now has no
   exemptions); comment records the burn. No new edge, no new ignore row needed.
5. `docs/edge-ledger.tsv`: E16 → `BURNED (M02B-05 S2b)`, step `done (S2b)`, owner coder;
   E17 → step `M03` (fold deferred, see below).
6. `tests/test_m02_10_edge_ledger.py`: `DIRECT_UPWARD_EDGE_PIN` 11 → 10 with the measurement
   comment (the pin's own error text says a removed exemption means the pin must shrink).
7. Docs: `docs/structure-map.tsv` + `docs/module-map.md` gain the `kernel/contracts/ports.py` row
   (`NEW`, target==src); `docs/mechanisms.md` display anchors re-anchored +16 lines (the three
   display functions and `LANE_DISPLAY_SPECS` moved by the inserted `_wire_shown_sha_port`).

## Acceptance evidence (commands run in the worktree at 1a9e7a2 unless noted)

1. lint-imports — `/opt/data/tmp/router/m0210/venv/bin/lint-imports`, `PYTHONPATH=/opt/data/tmp/router/m02b_05`:
   ```
   features may not import api/gate/passes (direct) KEPT
   Contracts: 8 kept, 0 broken.
   rc=0
   ```
2. no gate import in the injector / kernel (grep + AST walk):
   ```
   grep -nE "^\s*(from|import)\s+.*\bgate\b" features/banners/unified_inject.py \
     kernel/contracts/ports.py kernel/contracts/__init__.py     -> no match (rc=1)
   AST: unified_inject.py gate imports: []
        kernel/contracts/ports.py gate imports: []
        kernel/contracts/__init__.py gate imports: []
   port wired on package import: True ; port is not reg fn: True
   ```
3. structure_check — `python3 tools/structure_check.py`:
   ```
   structure_check: 143 production modules, 143 map rows, 0 deleted, 0 unmapped
   at_target 29/143 (20.3%)
   at_target r8 rows 25/136 (18.4%) — floor 25
   structure_check: OK — every production module is mapped and on its declared path
   rc=0
   ```
   (the new kernel/contracts row is class NEW with target==src; r8 metric unchanged 25/136.)
4. gen_config + docs_drift:
   ```
   python3 scripts/gen_config.py --check      -> "in sync: 205 keys (section 'hermes_router')" rc=0
   python3 tools/docs_drift_check.py          -> "docs-drift: OK — every referenced module exists" rc=0
   python3 tools/docs_drift_check.py --anchors -> "docs-drift --anchors: OK — 27 anchors resolve (module, line and symbol)" rc=0
   ```
5. Affected suite scope (21 files, same scope as M02B-03/04; pytest -q, addopts `not live`):
   ```
   tests/emit_schema tests/envelope
   tests/delivery/{test_v63414_m01b25_pre_render_labels,test_m01b15_post_enrich,test_m113_unified_emit,
     test_m117_option_quality,test_m104_emit_schema_audit,test_m99_emit_fields,test_v63413_frontier_shown,
     test_m114_lane_block_aggregation,test_m01b27_audit_post,test_m01b27_frontier_pre,test_v700_emit_parity}
   tests/routing/{test_v6341_round1,test_v700_unified_inject}
   tests/decision_lane/{test_v6344_emit_fields2,test_v6345_frontier_schema}
   tests/config/{test_importlinter_parses,test_p4_schema_budgets}
   tests/{test_m02_10_edge_ledger,test_structure_check_floor,test_architecture_doc_contract}
   -> 2 failed, 255 passed in 181.94s
   ```
   Both failures are the two baseline-pinned reds
   (`test_p4_schema_budgets::test_a2_no_hermes_cli_imports_outside_core_config_access`,
   `::test_b_no_max_tokens_literals_outside_budgets`); reproduced identically at clean base 94a2627
   (`tests/config/test_p4_schema_budgets.py` at base: 2 failed, 10 passed in 8.63s). No new failures.
6. No behaviour change — parity probe (`/opt/data/tmp/router/m02b_05/probe_parity.py`) run on both
   trees (base `/opt/data/tmp/router/m02b_04/head`, head `/opt/data/tmp/router/m02b_05`):
   ```
   IDENTICAL: True
   frontier parity: inject_sha=7947bc53 shown_sha=7947bc53 equal=1
   decision parity: inject_sha=0c184867 shown_sha=0c184867 equal=1
   neg_control (reg._lane_display_material + "X"): equal=0 shown_sha=e8c9821a
   direct_shown: byte-identical on both sides
   ```
   Same sha8 for the same inputs on both sides; E5/E6 shown==injected semantics preserved, and the
   display-side flip negative control still makes equal=0 (the port adapter resolves the gate global
   at call time).

## Envelope-registry fold — NOT done, left to M03

ARCH_SPEC_FIT §4 authorises S2b as the shown_sha port only; its S2b row reads verbatim:

> "| S2b (ports: `shown_sha`) | **stays, before M03** | spec §9 level `envelope` and E5/E6
> (shown==injected by sha8) need the display edge read without `unified_inject.py:602` importing
> `gate`. |"

The extras-key-table fold (`features/envelope/registry.py` → `lanes/registry.py`, E17) is not in
that row and its row is `shape, not an edge` scheduled S2b historically; ARCH_SPEC_FIT §2/§4 puts
lane declarations in `kernel/schema/declarations.py` under M03-02, so folding onto
`lanes/registry.py` now would create work M03 rewrites. Left to M03; `docs/edge-ledger.tsv` E17 row
step updated to `M03`.

## Open item

- Reviewer gate M02B-05 (S2b) pending. Envelope-registry fold (E17) carried to M03 per
  ARCH_SPEC_FIT §4; `Clock`/`Hub` ports not defined (no call site at head).
