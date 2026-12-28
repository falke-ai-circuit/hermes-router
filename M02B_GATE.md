# M02B-16 — T31 M02B milestone gate (PRE-M03)

```
unit            : M02B-16 — T31 gate M02B milestone (PRE-M03)
reviewed_by     : reviewer=gate
verdict         : PASS — M03 unlocked
verdict_sha_of_head: 0a1f83af092917098f966aa0f33ace4ce9f0d198
spec sha256     : 8781b0b1f56be73f22a84e1c4f65095afafb481970cddd3bbb1ad6ca677055f7 (Unchanged since M02B-01)
measured at     : origin/remove-swap head 0a1f83af092917098f966aa0f33ace4ce9f0d198 (git ls-remote origin refs/heads/remove-swap)
base            : 408d80068669fe5d65af980f15333cdd74e1e9f5 (M02 close)
worktree        : /opt/data/tmp/router/m02b_16/head/hermes_router (detached 0a1f83a, clean, git status porcelain 0 lines; git branch -r --contains HEAD → origin/remove-swap)
spec            : /opt/data/projects/HERMES_ROUTER/specs/EMIT-SCHEMA-2.md — 738 L, 64,983 B, mtime 2026-12-26 12:21:18Z, sha256 8781b0b1f56be73f22a84e1c4f65095afafb481970cddd3bbb1ad6ca677055f7 (same sha M02B-01 gated; M02B_SPEC23_VERDICT.md 7876 B)
```

## 1. Line — every named unit commit is an ancestor of head

`git merge-base --is-ancestor <c> 0a1f83af…` → ANCESTOR-OF-HEAD for all ten:

| unit | commit | subject (git log -1) | in line |
|---|---|---|---|
| M02B-03 | e581348 | S2a pure move — emit-schema pack to kernel/schema/ | yes |
| M02B-04 | 94a2627 | T19 gate S2a pure move (M02B-03) at e581348 — PASS | yes |
| M02B-05 | 1a9e7a2 | T20 S2b E16 ShownSha port — kernel/contracts/ports.py::ShownSha | yes |
| M02B-06 | 110a4dc | T21 gate S2b E16 ShownSha port (M02B-05) at 1a9e7a2 — PASS | yes |
| M02B-07 | 7f4402e | T22 D1 skills index reader for context.card.procedures | yes |
| M02B-08 | 02922cc | T23 gate skills index reader (M02B-07) at 7f4402e — PASS | yes |
| M02B-09 | 4ce15aa | T24 D2 request tools reader for context.tools | yes |
| M02B-10 | d33f320 | T25 gate request tools reader (M02B-09) at 4ce15aa — PASS | yes |
| M02B-13 | d1c1e21 | T28 D4 envelope display level + render_display schema row | yes |
| M02B-14 | 0a1f83a | T29 gate envelope display level (M02B-13) at d1c1e21 — PASS | yes (head) |

## 2. (a) E0b green — re-measured at head

Affected-scope suite (23 paths: tests/kernel, tests/emit_schema, tests/envelope, 12 delivery files incl. `test_m02b_13_envelope_display_level.py`, 2 routing, 2 decision_lane, 2 config, `test_m02_10_edge_ledger.py`, `test_structure_check_floor.py`, `test_architecture_doc_contract.py`), run with `/opt/data/tmp/router/m0210/venv/bin/python -m pytest -q -p no:cacheprovider`, PYTHONPATH=<head worktree>:

```
FAILED tests/config/test_p4_schema_budgets.py::test_a2_no_hermes_cli_imports_outside_core_config_access
FAILED tests/config/test_p4_schema_budgets.py::test_b_no_max_tokens_literals_outside_budgets
2 failed, 278 passed in 124.56s (0:02:04)
```

Both reds are the live baseline pins: `tests/baseline_failures.txt:117` (`test_a2_no_hermes_cli_imports_outside_core_config_access`, "red: AssertionError: hermes_cli imports…") and `:67` (`test_b_no_max_tokens_literals_outside_budgets`, "real: bare max_tokens literals in api/router_tools.py…"). 2 failed / 278 passed matches the expected baseline.

`lint-imports` (python -c "from importlinter.cli import lint_imports_command; sys.exit(lint_imports_command())", PYTHONPATH=<head>, venv on PATH):

```
Contracts: 8 kept, 0 broken.
li_rc=0
```

Eight contract names present (`grep -n "name =" .importlinter`): core/ must not import other hermes_router modules (L0) · core/ must not import hermes_cli · gate may not import api · passes may not import api · features may not import api/gate/passes · lanes may not import api/gate/passes/features · core may not import api/gate/passes/features/lanes · features/lanes may not import the root package. Stderr carries 6× "The 'ignore_imports' option is deprecated. Use 'ignored_imports' instead." (carry, §7).

## 3. (b) S2a / S2b landed

- `kernel/schema/` = `__init__.py`, `fields.py` (28434 B), `envelope.py` (12871 B); `kernel/` = `__init__.py`, `contracts/`, `schema/`, `state/`.
- Old paths are 10-line shims: `features/banners/emit_fields.py` and `emit_envelope.py` each do `from ...kernel.schema import fields|envelope as _impl` then `_sys.modules[__name__] = _impl`. Identity probe at head: `fields_alias_identity True envelope_alias_identity True`.
- Alias removal owner is **M03-02**: `M02B-04_GATE_S2A.md:41` ("alias layer is accepted with M03-02 named as its removal owner"), `kernel/schema/__init__.py:7` ("Still to land (no source on disk; owned by M03-02 …)"), `docs/module-map.md:93` ("Pending in kernel/schema/ … M03-02"). Shim docstring: "A later rider deletes this alias once zero importers remain."
- `kernel/contracts/ports.py` (1883 B): `@runtime_checkable class ShownSha(Protocol)` with `__call__(lane, material, session_id="", blocks=None) -> str`; AST imports = `['__future__', 'typing']` only → L0. `kernel/contracts/__init__.py` imports `.` only and re-exports `ShownSha = ports.ShownSha`.
- E16 burned: `.importlinter:274` carries only the burn comment ("M02B-05 (S2b): E16 burned …"); grep for `unified_inject` in `.importlinter` hits that comment line alone — no exemption remains. `docs/edge-ledger.tsv:39` row E16 `BURNED (M02B-05 S2b): …`. `features/banners/unified_inject.py` grep `gate` hits prose/docstring lines only (:16, :18, :20, :85, :92 — ":85 `gate.registration._wire_shown_sha_port`); this module never imports gate."). `tests/test_m02_10_edge_ledger.py:56 DIRECT_UPWARD_EDGE_PIN = 10` and the ledger test passed inside the 278.
- S2a ledgered edges present: `docs/edge-ledger.tsv:55-57` C16 `kernel.schema.envelope -> hermes_router.frames` (:82), C17 `kernel.schema.fields -> hermes_router.povs` (:386,:388), C18 `kernel.schema.fields -> hermes_router.unc_template` (:493), each "function-local try/except late-bind carried by the S2a pure move; L0 boundary stands"; `.importlinter:183-188` carries the matching `# edge: C16/C17/C18` comments. `kernel/schema/fields.py:388 from hermes_router import povs as _povs` is the only `hermes_router` root reference measured in fields.py.
- Contract source lists: `.importlinter:42` and `:87` include `hermes_router.kernel`; `:197` kernel under core-no-cli.

## 4. (c) D1 / D2 / D4 landed

- `kernel/state/skills_index.py` (4951 B) — AST imports `['__future__', 'os', 'typing']`; `kernel/state/tools_index.py` (3928 B) — AST imports `['__future__', 'typing']`. Both stdlib-only; unwired: grep `skills_index|tools_index` outside `tests/` and `kernel/state/` returns nothing; `kernel/state/__init__.py` re-exports both (`from . import skills_index`, `from . import tools_index`); docstrings name the caller `M03-02 pipeline/emit/context.py`.
- D4: `pre_render.py:162 DISPLAY_LEVELS = ("off", "banner", "render", "envelope")`, `:164 RENDER_DISPLAY_MODES = DISPLAY_LEVELS`; probe `alias_is_same_object True`; `DEFAULT_LANE_DISPLAY off`; int map round-trips off→0…envelope→3, unknown/out-of-range → 0/"off" (measured in M02B-14 and re-read at head); `core/schema.py:135 _k("render_display", str, "off")`.
- `gen_config --check` at head: `in sync: 206 keys (section 'hermes_router')` rc=0.

## 5. (d) structure / docs

```
structure_check: 145 production modules, 145 map rows, 0 deleted, 0 unmapped
at_target 31/145 (21.4%)
at_target r8 rows 25/136 (18.4%) — floor 25
structure_check: OK — every production module is mapped and on its declared path   rc=0
docs-drift: OK — every referenced module exists                                    rc=0
docs-drift --anchors: OK — 27 anchors resolve (module, line and symbol)            rc=0
```

## 6. (e) E5 envelope renderer — NOT owed here

The level is legal in the closed tuple and its config row exists; no envelope bytes are emitted. `features/banners/frame.py:144-153 emit()` branches only `banner` and `render`, default `return ""`; probe at head `frame.emit("envelope", "material", "banner", "H")` → `''` (vs `frame.emit("banner", …)` → `'> line'`). `features/banners/turn_record.py:946` keeps only `lvl == "banner"` lines. `pre_render.py:159` comment calls `envelope` "OPERATOR-ONLY, NEVER IN THE CARRIER" (N1). No EMIT-ENVELOPE/2 emitter exists in the tree (`grep EMIT-ENVELOPE --include=*.py` hits only `kernel/schema/envelope.py` SCHEMA `EMIT-ENVELOPE/1`, docstrings, and `gate/registration.py` display-edge docstring). E5 owns the renderer; not claimed by M02B.

## 7. (f) Carried opens — none blocks M03

| open | measured at head | blocks M03? | owner |
|---|---|---|---|
| spec §15 D4:650 "`gen_config --check` exit 1 today" and §9:374-376 "Today's vocabulary is off\|banner\|render … lands in M02" | stale text: base d33f320 rc=0/205, head 0a1f83a rc=0/206; D4 landed at d1c1e21 | no — doc only, level + schema row landed and green | no owner named |
| spec §4.2:168 declares `EXPLOIT ≤240` / alias `LEVERAGE → EXPLOIT`; §7 V3:312 alias rule; vs §14:624 owner ruling canonical `LEVERAGE`, alias `EXPLOIT` | §14:624 reads "OWNER RULING (2026-12-25): canonical `LEVERAGE`, alias `EXPLOIT`"; §4.2:168 still reads the opposite direction | no — ruling is authoritative and dated; M03-02 must build the lane table from §14:624 | no owner named (spec-owner / M03-02) |
| spec §12:508-510 "Today 6 of 8 rows are open" | dated pre-E0a state; E0a closed f5cbc51 (before M02) | no — historical status text | no owner named |
| `ignore_imports` → `ignored_imports` deprecation rename | 6 warnings per lint-imports run, measured; `.importlinter` has 6 `ignore_imports` entries | no — works today; rename is one unit touching `.importlinter` + G4 parser in the same edit | no owner named (M03 dispatch assigns) |
| C6 stale HOLD row in `/opt/data/tmp/router/M02-01_SPLIT.md:108,:140` | row says STALE: `unc_template.py:26 FIELDS` has LEVERAGE, no EXPLOIT; pin exists | no — record hygiene | no owner named |
| §E row 9 restate 7 → 11 in `/opt/data/tmp/router/M1_EXIT.md:23` | row 9 reads "direct upward edges 7 → 7 (+0) | 7 | …pin 7; ignore entries 18 across 5 contracts; ledger rows 28"; head pin now `DIRECT_UPWARD_EDGE_PIN = 10` (11→10 by E16 burn), `.importlinter` 6 ignore_imports entries, 8 contracts | no — record restatement (7 → 11 → 10 after S2b) | no owner named |
| ci.sh fast-step coverage gap (F4): `scripts/ci.sh:52-57` knob-gate step runs only `test_m25_02_no_undeclared_key_reads.py` + `test_m02_10_edge_ledger.py`; `test_importlinter_parses.py` and `test_structure_check_floor.py` run only in the full `pytest tests` step (`:21`) | read at head | no — coverage exists in the full step | no owner named |
| pytest baseline NOT RUN (row 11, `M1_EXIT.md:25` "NOT RUN") | full `pytest tests` not run at this gate; affected-scope scope measured 2 failed / 278 passed (both pinned) | no — affected scope green | no owner named |

Additional finding, pre-existing (not caused by M02B), carried:

- `tests/test_import_guard_liveness.py` = **2 failed** at head (`2 failed in 3.36s`), same two at base `408d800` (`2 failed in 6.54s`): `test_every_contract_fails_on_a_real_violation` — `AssertionError: hermes_router.features.banners.emit_envelope missing from the hub contract sources` (:161); `test_gate_exemption_is_pair_exact_not_a_wildcard` — `AssertionError: the six pair-exact exemptions no longer match six live edges` (:208). Neither id is in `tests/baseline_failures.txt`; the file is outside the affected scope. No owner named (introduced at or before M02-14 / M02-16; reproduces at 408d800 before S2a). Does not block M03.

## 8. Verdict

PASS at `0a1f83af092917098f966aa0f33ace4ce9f0d198` — **M03 unlocked**.

- Spec: measured sha256 `8781b0b1f56be73f22a84e1c4f65095afafb481970cddd3bbb1ad6ca677055f7`, 738 lines, 64,983 bytes — unchanged since the M02B-01 gate (`M02B_SPEC23_VERDICT.md`, 7876 B, same sha). Spec PASS stands.
- O1–O4 sheet present: `/opt/data/tmp/router/M01B_O_SHEET.md` 6369 B, sha256 `bcc295196caadafd0f4231d2050675dc63044638e87276b439560d5b7cd08312`; O1 canonical LEVERAGE / alias EXPLOIT (owner ruling 2026-12-25), O2 threshold 0.5, O3 procedures names-only 40 names / 1200 chars, O4 tools 60 names sorted deduped — matches spec §14.
- All ten named unit commits are on `origin/remove-swap` and ancestors of head.
- E0b green re-measured: affected-scope suite `2 failed, 278 passed` (both reds the pinned `test_p4_schema_budgets` pair, pins `:117`, `:67`); `lint-imports` `Contracts: 8 kept, 0 broken.` rc=0.
- S2a/S2b landed: kernel/schema/{fields,envelope}.py present, old paths module-identity aliases (`True`/`True`) with M03-02 named as removal owner; `kernel/contracts/ports.py::ShownSha` L0 (typing only); E16 burned (ledger row BURNED, no ignore entry left, pin 10).
- D1/D2/D4 landed: `kernel/state/{skills_index,tools_index}.py` unwired stdlib-only; four-level display tuple + schema row; `gen_config --check` rc=0 (206 keys).
- structure_check 145/145, at_target 31/145 (21.4%), r8 25/136 floor 25, rc=0; docs_drift OK rc=0; anchors 27 resolve rc=0.
- E5 envelope renderer NOT owed and not claimed: level legal, `frame.emit("envelope", …)` → `''`, no envelope bytes.
- Carried opens (§7) do not block M03; two additional findings recorded (deprecation warnings count, guard-liveness 2 unpinned pre-existing reds).
