VERDICT FAIL docs/RESTRUCTURE-PROPOSAL.md 2edc30d (design review; no suite run — document review, not a code gate)

Reviewer: reviewer. Scope: proposal as a design document, cross-checked against the tree at 2edc30d (code = f50dee8, 6.32.0). No code changed.

## Blocking findings

### F1 — Target layering contradicts itself and leaves the real upward edges unmapped (Q1)
- §1.3 says `features/* → lanes` is "acceptable only if `lanes` is re-labelled as a DATA layer below L0". §2.1 rule 3 orders `kernel → pipeline → lanes → harness → surfaces`: lanes is ABOVE pipeline. §2.2 puts `pipeline/detect/registry.py` (from features/detection/rule_table.py, which imports `lanes.registry` at rule_table.py:151; domain_gate.py:42 imports `lanes`) below lanes. Post-move those are pipeline→lanes upward imports, violating the proposed rule. Nothing in the plan gives the lane-contract edge an owner (it belongs in kernel/lexicon or stays in pipeline/detect).
- `router_core.py` is proposed to become "`pipeline/orchestrate.py` helpers + `lanes/*/render.py`". Measured: router_core imports `lanes.registry`, `passes`, `route_gate`; completion_audit/anchor_exec (→ lanes/frontier) import router_core; completion_audit imports `gate.orchestration` (→ harness). That is a pipeline↔lanes cycle plus a lanes→harness edge — neither appears in D4's three-item leak list, and rule 3 cannot pass.
- Verdict on Q1: for the root flat modules the S2 move is largely a relabel; the edges that actually couple (detect→lanes, lane→router_core, lane→gate.orchestration) are named nowhere and are not changed by moving files.

### F2 — D12 is false
`core/turn_provenance.py:322` imports `tools.skill_provenance`, which §1.3 itself calls "a module that is not part of this repo — an external Hermes module". `grep -rnE "^(from|import) (tools|scripts|benchmarks)" --include=*.py` outside tests/reviews/tools/scripts/benchmarks returns zero hits. Repo `tools/` (10 .py files, all under tools/detcorpus/) is imported by nothing in production. Rule 7 is fine; D12's evidence is not. tools/ is also 1 package, not 10 modules at top level.

### F3 — D6 counts do not reproduce and S4 hides a behaviour change
Measured `debug_banner` in package .py (excl tests/reviews): 142 lines / 27 files, 148 occurrences; root-only 66/11. The proposal's "80 refs, 12 modules" matches none of those. Per-file spot values match (completion_audit 16, commands_config 9, anchor_exec 5), so the total is understated, not invented. debug_banner.py is 660 lines, not 661.
Class location matters: root `dispatcher_*` shims are 20 lines, not 21. D3's "twenty modules mirror the layer split twice" is unsupported — only 3 shims; `render_decision_banner` is a function at render_payload.py:239, not a module.
S4 is labelled "dedupe (D5, D6)" and retires debug_banner. Retiring it is semantic: `decision.py` derives `DELIVERED_MARK` from debug_banner (`_delivered_mark()`) and `anchor_exec.py` calls `_dbf.format_banner` (docs/r76-p4-refactor-plan.md §4a/§4b). Migrating 27 files changes the emitted marker and banner bytes — that is not a dedupe step and the gate ("behaviour battery (emit audit)") names no command and no golden.

### F4 — D10 cites a stale baseline and ignores the live baseline gate
Current tree carries `tests/baseline_failures.txt` (re-pinned 2026-10-31, 21 red = 9 required + 12 optional) and `scripts/baseline_check.py` (failure-set equality, junit diff, exit 0/1). The proposal never mentions either; it cites "M105: 238 failed / 121 errors" and schedules S6 to "allowlist the shim host in the zero-network guard" (tests/conftest.py:201 — a standing invariant, not legacy debt). S2/S6 re-invent a gate that already exists and is stricter (expect-strings, optional-class rules).

### F5 — The claimed import enforcement does not exist
Rule 3 cites `tests/test_import_graph.py` wrapping `.importlinter`. No such test exists (glob over tests/ → none; scripts/ci.sh runs `lint-imports` directly). `.importlinter` is 8 `forbidden` contracts with `allow_indirect_imports = True`; its own header records that a transitive `layers` contract reports 11 illegal pairs / 45 routes at e846ae9 and is still broken with the hub exempted. A new five-layer ladder needs new contracts written against the new paths, not a wrapper of the old ones.

### F6 — S0 gate passes falsely
`scripts/docs_drift_check.py` only matches paths under core|features|passes|gate|api|lanes. Rewriting architecture.md to the §2 tree (kernel/, pipeline/, harness/, surfaces/) makes every new module path invisible to the check: it exits OK while the doc names files that do not exist yet. S0 edits docs before any move (S2+) with a "risk: none" gate — that is a documented-false claim. Deleting root review files and CHANGELOG_R12* also drops history; git keeps it, but the plan gives no rationale.

### F7 — Missing from the plan (Q4)
- fail-open: the word does not appear (grep → 0 matches). The orchestration split (S5) is the exact place it can regress.
- portability: not mentioned; `tests/portability/` (5 files) pins the install route, HERMES_PROFILE identity and aux endpoint. The §2.2 tree shows both `<repo root>` and `hermes_router/` with an ambiguous note; if the package dir stops being the importable root (`.importlinter root_packages = hermes_router`; sys.path = parent of plugin dir), install.sh and every test import break. State "repo root remains the package; never nest".
- emit / EMIT-FIELDS/2: only a doc merge and file moves; D11's four owners are not assigned in any S-step; no golden-byte pin named (tests/delivery, tests/emit_schema exist and are the carriers).
- delivery-decision table: one clause, "unchanged semantics", but echo_guard is merged into delivery_integrity.py and DeliveryFacts moves to kernel/contracts. Needs a named pin (tests/delivery/test_m35_14_decision_point.py).
- config writer safety: asserted unchanged, no pin named for caps raise-only / route-log untouchable.
- test tree: S6 last, after 458 files importing 38 flat module names; shims can cover S2 only if the hub `__init__.py` re-exports and `.importlinter` path lists are updated in S2 (29 modules import the hub per .importlinter:7-24).

## What holds
D1 verified (SCHEMA 212, plugin.yaml config_schema 93). D2 verified in substance (root 57 flat modules + __init__; total 147 modules, 84,309 LOC by fresh walk vs 84,437 — minor). D4 line refs verified (delivery_decision.py:349, delivery_integrity.py:292, turn_provenance.py:322). D5 entry points exist and are live (classifier imported by 45 files, semantic_classifier 18, intent_classifier 4). S5 named high risk is correct — it is the riskiest.

## Conditions to turn this into PASS-WITH-CONDITIONS
1. Re-draw rule 3 as an actual edge table; name owners for detect→lanes, lane→router_core, lane→harness; delete the "lanes as DATA below L0" sentence or move it into the target.
2. Fix D12 (strike the evidence; drop "10 modules" claim), D6 counts (142/27 measured), D3 "twenty", D10 (cite baseline_failures.txt / baseline_check.py).
3. Split S4: S4a behaviour-identical dedupe; S4b retire debug_banner as its own step with a named emit-golden and the 27 call sites migrated per owner lane.
4. S0: move doc rewrite AFTER the moves or extend docs_drift_check prefixes; don't claim the gate proves the target tree.
5. Add explicit sections: fail-open exit-path pin per seam; portability pin (package root, install.sh, tests/portability); EMIT-FIELDS/2 + delivery D-table pins; config-writer pin; test-migration + .importlinter rewrite inside S2, not S6.
6. State the router_core split's destination edge-by-edge; no "helpers" bowl.
