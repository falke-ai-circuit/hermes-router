# M02B-16 — T31 M02B milestone gate (PRE-M03)

```
unit            : M02B-16 — T31 gate M02B milestone (PRE-M03)
reviewed_by     : reviewer=gate
verdict         : PASS — M03 unlocked
verdict_sha_of_head: d0cb425823f22c305116979feb90143e64810ca0
spec sha256     : 8781b0b1f56be73f22a84e1c4f65095afafb481970cddd3bbb1ad6ca677055f7 (unchanged since M02B-01)
measured at     : origin/remove-swap head d0cb425823f22c305116979feb90143e64810ca0 (git ls-remote origin refs/heads/remove-swap, this gate)
base            : 408d80068669fe5d65af980f15333cdd74e1e9f5 (M02 close)
worktree        : /opt/data/tmp/router/m02b_16/head/hermes_router (detached d0cb425, clean); base worktree /opt/data/tmp/router/m02b_16/base408/hermes_router (detached 408d800)
delta since prior gate head: 0a1f83a..d0cb425 = 2 files, +114 (M02B_GATE.md, M02B_GATE.md.sha256) — artefact-only, no code
spec            : /opt/data/projects/HERMES_ROUTER/specs/EMIT-SCHEMA-2.md — 738 L, 64,983 B, mtime 2026-12-26 12:21:18Z, sha256 8781b0b1… (same sha M02B-01 gated; M02B_SPEC23_VERDICT.md 7876 B unchanged)
O sheet         : /opt/data/tmp/router/M01B_O_SHEET.md — 6369 B, sha256 bcc295196caadafd0f4231d2050675dc63044638e87276b439560d5b7cd08312
```

## 1. Line — the ten named unit commits are ancestors of head

`git merge-base --is-ancestor <c> HEAD` → ANC for all ten: e581348, 94a2627, 1a9e7a2, 110a4dc, 7f4402e, 02922cc, 4ce15aa, d33f320, d1c1e21, 0a1f83a.

## 2. (a) E0b green — re-measured at head

Affected-scope suite, 25 paths (tests/kernel, tests/emit_schema, tests/envelope, 12 delivery files incl. test_m02b_13_envelope_display_level.py, 2 routing, 2 decision_lane, test_importlinter_parses.py, test_p4_schema_budgets.py, test_m02_10_edge_ledger.py, test_structure_check_floor.py, test_architecture_doc_contract.py), `-q -p no:cacheprovider`, PYTHONPATH=<head>, venv /opt/data/tmp/router/m0210/venv:

```
FAILED tests/config/test_p4_schema_budgets.py::test_a2_no_hermes_cli_imports_outside_core_config_access
FAILED tests/config/test_p4_schema_budgets.py::test_b_no_max_tokens_literals_outside_budgets
2 failed, 278 passed in 170.56s (0:02:50)
```

Both reds are the live pins: `tests/baseline_failures.txt:117` (`test_a2…`: hermes_cli imports outside core/config_access.py: ['core/turn_provenance.py']) and `:67` (`test_b…`: bare max_tokens literals in api/router_tools.py and tools/detcorpus/*). Matches expected 2 failed / 278 passed.

`lint-imports` via `python -c "from importlinter.cli import lint_imports_command; sys.exit(lint_imports_command())"`:

```
Contracts: 8 kept, 0 broken.
li_rc=0
```

8 `name =` entries in `.importlinter`; stdout carries 6× "The 'ignore_imports' option is deprecated. Use 'ignored_imports' instead." `.importlinter` has 6 `ignore_imports` option lines (137, 204, 241, 261, 306, 365) plus 2 comment mentions (277, 303); `ignored_imports` = 0.

## 3. (b) S2a / S2b landed

- `kernel/schema/` = `__init__.py`, `envelope.py`, `fields.py`; `kernel/` = `__init__.py`, `contracts/`, `schema/`, `state/`.
- Old paths are shims: `features/banners/emit_fields.py`, `emit_envelope.py` (`from ...kernel.schema import fields|envelope as _impl`; `_sys.modules[__name__] = _impl`). Probe at head: `fields_alias_identity True`, `envelope_alias_identity True`.
- Alias removal owner **M03-02** (M02B-04 gate artefact; `kernel/schema/__init__.py` docstring; `docs/module-map.md`).
- `kernel/contracts/ports.py`: `@runtime_checkable class ShownSha(Protocol)`; AST imports = `['__future__', 'typing']` only → L0.
- E16 burned: `.importlinter:274` burn comment only, no `unified_inject` ignore entry; `docs/edge-ledger.tsv:39` row `E16 … BURNED (M02B-05 S2b)…`; `tests/test_m02_10_edge_ledger.py:56 DIRECT_UPWARD_EDGE_PIN = 10`; ledger test passes inside the 278.
- S2a ledgered edges C16/C17/C18 present in `docs/edge-ledger.tsv` with matching `# edge:` comments in `.importlinter`.
- Contract source lists include `hermes_router.kernel` (core-purity source_modules and kernel under core-no-cli).

## 4. (c) D1 / D2 / D4 landed

- `kernel/state/skills_index.py`: AST imports `['__future__', 'os', 'typing']`; `kernel/state/tools_index.py`: `['__future__', 'typing']`. Both stdlib-only. Unwired: `grep -rn "skills_index|tools_index" --include=*.py` outside `tests/` and `kernel/state/` → 0 lines; `grep "skill_index(|tool_index("` same filter → 0 lines. `skill_index`/`tool_index` callables present.
- D4: `pre_render.py DISPLAY_LEVELS = ('off','banner','render','envelope')`, `RENDER_DISPLAY_MODES is DISPLAY_LEVELS` → True; `core/schema.py` row `render_display` type str default off (probe: `render_display str off`).
- `gen_config --check`: `in sync: 206 keys (section 'hermes_router')` rc=0.

## 5. (d) structure / docs

```
structure_check: 145 production modules, 145 map rows, 0 deleted, 0 unmapped
at_target 31/145 (21.4%)
at_target r8 rows 25/136 (18.4%) — floor 25
structure_check: OK — every production module is mapped and on its declared path
docs-drift: OK — every referenced module exists
docs-drift --anchors: OK — 27 anchors resolve (module, line and symbol)
```

## 6. (e) E5 envelope renderer — NOT owed here

Level legal in the closed tuple and config row present; no envelope bytes emitted. Probe at head: `frame.emit("envelope","material","banner","H")` → `''`; `frame.emit("banner",…)` → `'> banner'`. `features/banners/frame.py emit()` has banner/render branches only, default `return ""`; `turn_record.py` keeps only `lvl == "banner"` lines. No EMIT-ENVELOPE/2 emitter in the tree. E5 owns the renderer; not claimed by M02B.

## 7. (f) Carried opens — none blocks M03

| open | measured at head / disk | blocks M03? | owner |
|---|---|---|---|
| spec §15 D4:650 "gen_config --check exit 1 today"; §9:374-376 "Today's vocabulary is off\|banner\|render … lands in M02" | text still present; actual measured base rc=0 (M02B-14 gate) and head rc=0/206; D4 landed d1c1e21 | no — doc text only, feature green | no owner named |
| spec §4.2:168 `EXPLOIT ≤240` + `Alias LEVERAGE → EXPLOIT`; §7 V3:312 alias rule; vs §14:624 owner ruling canonical LEVERAGE | §14:624 reads "OWNER RULING (2026-12-25): canonical `LEVERAGE`, alias `EXPLOIT`"; §4.2:168 still the opposite direction | no — §14:624 is authoritative; M03-02 builds from it | no owner named (spec-owner / M03-02) |
| spec §12:508-510 "Today 6 of 8 rows are open" | text still present; E0a closed before M02 | no — dated status text | no owner named |
| `ignore_imports` → `ignored_imports` rename | 6 deprecation warnings per lint-imports run measured; 6 `ignore_imports` option lines in `.importlinter` | no — works today; one unit edits .importlinter + G4 parser together | no owner named (M03 dispatch assigns) |
| C6 stale HOLD row, `/opt/data/tmp/router/M02-01_SPLIT.md:108,:140` | row reads STALE (unc_template.py:26 FIELDS has LEVERAGE, no EXPLOIT) | no — record hygiene | no owner named |
| §E row 9 restate 7 → 11, `/opt/data/tmp/router/M1_EXIT.md:23` | reads "direct upward edges 7 → 7 … pin 7; ignore entries 18 across 5 contracts; ledger rows 28"; head pin now 10 (11→10 by E16 burn) | no — record restatement | no owner named |
| ci.sh fast-step coverage gap F4 | `scripts/ci.sh` knob-gate step runs `test_m25_02_no_undeclared_key_reads.py` + `test_m02_10_edge_ledger.py` only; `test_importlinter_parses.py` and `test_structure_check_floor.py` run in the full `pytest tests` step (`:21`) | no — coverage exists in the full step | no owner named |
| pytest baseline row 11 NOT RUN (`M1_EXIT.md:25`) | full `pytest tests` not run at this gate; affected-scope measured 2 failed / 278 passed (pinned pair) | no — affected scope green | no owner named |

Additional finding, pre-existing (not M02B-caused), carried:

- `tests/test_import_guard_liveness.py`: **2 failed** at head (`2 failed in 3.13s`) and the same two at 408d800 (`2 failed in 5.43s`): `test_every_contract_fails_on_a_real_violation`, `test_gate_exemption_is_pair_exact_not_a_wildcard`. Neither id is in `tests/baseline_failures.txt`; file is outside the affected scope; reproduces before S2a. Does not block M03. No owner named.

## 8. Verdict

PASS at `d0cb425823f22c305116979feb90143e64810ca0` — **M03 unlocked**.

- Spec measured sha256 `8781b0b1f56be73f22a84e1c4f65095afafb481970cddd3bbb1ad6ca677055f7`, 738 L, 64,983 B — unchanged since the M02B-01 PASS at the same sha (artefact 7876 B).
- O1–O4 sheet present (6369 B, sha256 `bcc29519…`): O1 canonical LEVERAGE / alias EXPLOIT (owner ruling 2026-12-25), O2 threshold 0.5, O3 procedures names-only 40 names / 1200 chars, O4 tools 60 names.
- All ten named unit commits ancestors of head.
- E0b green re-measured: `2 failed, 278 passed` (both pinned), lint-imports `Contracts: 8 kept, 0 broken.` rc=0.
- S2a/S2b landed: kernel/schema/{fields,envelope}.py, aliases identity True/True, M03-02 named removal owner; ports.py ShownSha L0; E16 burned, pin 10.
- D1/D2/D4 landed: kernel/state readers stdlib-only and unwired; four-level tuple + render_display row; gen_config rc=0 (206).
- structure_check 145/145, at_target 31/145 (21.4%), r8 25/136 floor 25; docs_drift OK; anchors 27.
- E5 renderer NOT owed, not claimed: level legal, `frame.emit("envelope",…)` → `''`.
- Carried opens (§7) non-blocking; one extra pre-existing finding recorded (guard-liveness 2 unpinned reds, reproduces at 408d800).
