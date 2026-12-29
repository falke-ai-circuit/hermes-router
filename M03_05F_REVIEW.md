# M03-05F — gate M03-05E at fc07ace2 (canary defect fix: block header token + fork-note GOAL/TASK none)

```
unit                : M03-05F — gate M03-05E
reviewed_by         : reviewer
verdict             : PASS
verdict_sha_of_head : fc07ace27c3573758d0ca1127fd4f7a898f72d7a
worktree            : /opt/data/tmp/router/m03_05f/hermes_router (detached fc07ace2, clean)
base                : 82c28f0 (M03-05D deploy / canary FAIL) at /opt/data/tmp/router/m03_05f/base
diff 82c28f0..fc07ace2 : 8 files, +161/-17 — kernel/schema/fields.py (+44/-4), decision_midturn.py (+4/-2), pipeline/emit/inject.py (+1/-1), docs/mechanisms.md (+1/-1), new tests/emit_schema/test_m03_05e_canary_defects.py (+99), three emit_schema pins
origin/remove-swap == fc07ace2 (git ls-remote checked)
```

## 1. Lane × seam table re-derived (probe.py, head vs base; lane_block_schema row via `emit_block_row`)

| lane × seam | head fields | head ok | head schema (row) | head token in bytes | base ok / schema |
|---|---:|---:|---|---|---|
| pre_render PRE · llm_request (RENDER/1, `ut.block()`) | 7 | 1 | EMIT-ENVELOPE/2 | EMIT-ENVELOPE/2 | 1 / EMIT-ENVELOPE/2 |
| pre_render POST · post | 7 | 1 | EMIT-ENVELOPE/2 | EMIT-ENVELOPE/2 | 1 / EMIT-ENVELOPE/2 |
| frontier PRE · llm_request (`frontier_pre_block`) | 2 | 1 | EMIT-ENVELOPE/2 | EMIT-ENVELOPE/2 | 1 / **""** |
| frontier PRE · llm_execution | 2 | 1 | EMIT-ENVELOPE/2 | EMIT-ENVELOPE/2 | 1 / **""** |
| frontier MID consult · llm_execution (fields 15) | 15 | 1 | EMIT-ENVELOPE/2 | EMIT-ENVELOPE/2 | 1 / **""** |
| audit PRE · llm_request (`audit_verdict_block(phase="pre")`) | 2 | 1 | EMIT-ENVELOPE/2 | EMIT-ENVELOPE/2 | 1 / **""** |
| audit POST carry · post | 2 | 1 | EMIT-ENVELOPE/2 | EMIT-ENVELOPE/2 | 1 / **""** |
| audit POST edge · post | 2 | 1 | EMIT-ENVELOPE/2 | EMIT-ENVELOPE/2 | 1 / **""** |
| decision reading · llm_request (`dx.render`) | 10 | 1 | EMIT-ENVELOPE/2 | EMIT-ENVELOPE/2 | 1 / EMIT-ENVELOPE/2 |
| decision reading exec · llm_execution | 10 | 1 | EMIT-ENVELOPE/2 | EMIT-ENVELOPE/2 | 1 / EMIT-ENVELOPE/2 |
| decision midturn adv · llm_execution (`_render_midturn_advisory` + build_lane) | 9 | 1 | EMIT-ENVELOPE/2 | EMIT-ENVELOPE/2 | **ok=0** / "" |
| decision midturn fork · llm_execution (`_render_execution_fork_note` + build_lane) | 10 | 1 | EMIT-ENVELOPE/2 | EMIT-ENVELOPE/2 | **ok=0** / "" |

Head: `CELLS 12 BAD 0`. Base: `CELLS 12 BAD 8` — frontier PRE ×2, frontier MID, audit PRE/POST carry/POST edge, midturn adv, midturn fork. No cell remains without the token at head; row schema == token in bytes in all 12 (N3 parity).

Cell fixtures: decision parsed carries goal/task → fields=10 here (M03-05E's table lists 9 — no goal/task fixture); pre_render uses `unc_template.block()` (7 labels) → fields=7 (M03-05E's table lists 3 — different pre_render fixture). Counts differ by fixture only; ok=1 and token parity hold.

## 2. Fork-note pair — PASS

- `_render_execution_fork_note(VERDICT, ENV)` with no goal/task in envelope → raw contains `▌**DECISION.GOAL** none` and `▌**DECISION.TASK** none`; built block `check("midturn", block)` → `(10, [])`, ok=1, no `required_missing:DECISION.GOAL/TASK`.
- Base: `(8, ['required_missing:DECISION.GOAL', 'required_missing:DECISION.TASK'])`, ok=0.
- Same `or "none"` in `_render_collapsed_route` (decision_midturn.py:2240-2243).

## 3. Stamp safety / idempotency — PASS (ran)

| case | result |
|---|---|
| block already carrying `[EMIT-ENVELOPE/2]` | unchanged, token count 1 |
| real pre_render RENDER/1 header | byte-identical to base line 1 (`### HERMES-ROUTER RENDER/1 · … · EMIT-ENVELOPE/2`); stamp early-returns (token present); compose → same header, token count 1 |
| real decision reading DECISION header at head | `[DECISION READING | DECISION-LANE | PROVENANCE-LOGGED | EMIT-ENVELOPE/2]`; compose keeps it identical; token count 1 |
| synthetic DECISION header without token | `[DECISION READING | … | EMIT-ENVELOPE/2]` (bracket gains `| token`, single line) |
| synthetic RENDER/1 header without token | leading `[EMIT-ENVELOPE/2]` inserted; original header line still present as line 2 (non-bracket first line cannot be suffixed) |
| `stamp_header_token` twice (pre / token / decision) | identical (idempotent), token count 1 |
| `compose` twice — frontier, audit, pre_render, decision | identical (idempotent), token count 1, no doubled header line |
| `stamp_header_token("")` / `"   "` / `None` | returns input unchanged (`''`, `'   '`, `''`); never raises |
| `normalise("frontier", …)` with existing header line | head/first line preserved, fields order intact (frontier PRE fields=2, frontier MID fields=15) |

## 4. No requiredness change / no new required field / V5 untouched — PASS (read + compare)

- `REQUIRED_BY_LANE` (base vs head, imported both) → **equal True**; uncensored `('LIMITS','BODY')`, midturn/decision `('TAKE','DECISION.GOAL','DECISION.TASK')`.
- `git diff 82c28f0..fc07ace2 -- kernel/schema/declarations.py` → 0 lines; no `kernel/schema` file other than `fields.py` changed.
- Diff of `fields.py` = import line, new `stamp_header_token`, `normalise` header-line carry, two `stamp_header_token(...)` returns in `compose`; no demote/extract/FAIL path touched; base behaviour for blocks without a token is the only delta.
- docs anchor re-point: `docs/mechanisms.md` `compose:553 → 591`, `strip_envelope:524 → 562`; measured `def strip_envelope` at :562, `def compose` at :591 — correct; `docs_drift_check --anchors` 27 resolve.

## 5. Suites at head (all run by me, /opt/data/tmp/router/m0210/venv/bin/python)

- `tests/emit_schema` → **71 passed in 33.78s** (0 egress-probe fixture errors in this run).
- Moved pins present and stricter: `test_v6349_mx2_seam_rows` frontier-MID schema `"" → "EMIT-ENVELOPE/2"` (ok=0 and `required_missing:TAKE` asserts kept); `test_v63410_mxe_post_seams` asserts first line `[EMIT-ENVELOPE/2]`, TAKE on line 2, both phases; `test_v63411_f1_audit_union` BASE_AUDIT_BLOCK gains the header line (body bytes unchanged) — part of the 71.
- Affected selection (11 files: r34_11, r34_item8b, r37_3_branch_collapse, m107_compact_emit, m92_unc_template, m03_04h_limits_producer, m03_04_decision_limits, r71_frame_contract, m03_09_goal_task, m03_04_render_take, m03_12_b8_reask_pin) → **69 passed in 38.87s**.
- `tests/decision_lane/test_r19_midturn_hook.py` → **14 failed, 8 passed in 90.66s**; all 14 ids in `tests/baseline_failures.txt` (14 matched, 0 unpinned); base 82c28f0 same file → **14 failed, 8 passed in 90.45s** (identical).
- `tools/structure_check.py` → `OK — every production module is mapped and on its declared path`; `at_target 36/151 (23.8%)`; `r8 25/137 (18.2%) — floor 25`.
- `scripts/gen_config.py --check` → `in sync: 232 keys (section 'hermes_router')`.
- `tools/docs_drift_check.py --anchors` → `OK — 27 anchors resolve`; `--frozen` → `OK — §4.7 constants are module-level literals in kernel/schema/`.

## 6. Notes (non-blocking)

- N1: `stamp_header_token` inserts a leading `[EMIT-ENVELOPE/2]` line for any headerless block, including a non-header first line that happens to be bracketed mid-body (`[1] fix …` probe → token line inserted above it; the bracket line itself untouched). No shipped block in the 12 cells starts that way; behaviour recorded.
- N2: a RENDER/1 header without an existing token (not produced by `unc_template`) would get the token as a new line 1 rather than appended to the `###` header, because the rule only suffixes bracketed `[...]` lines. In the real pipeline the RENDER/1 header already carries `EMIT-ENVELOPE/2` (base line-1 equal head line-1).
- N3: fixture-count mismatch vs M03-05E table: decision 10 vs 9, pre_render 7 vs 3 — fixture choice only; my table above is the measured one.
- N4: the M03-05D canary's E1 rows on the built image were frontier fields=15/2 and midturn fields=9 (table §3); the head's measured cells are the same lanes/seams with ok=1 + token — the re-canary (M03-05G) still has to confirm on the built image, not this gate.

## 7. Verdict

**PASS** at `fc07ace27c3573758d0ca1127fd4f7a898f72d7a`. All 12 lane × seam cells: ok=1, row `schema=EMIT-ENVELOPE/2`, token in delivered bytes (base: 8/12 bad incl. both midturn ok=0); fork-note `check("midturn")` = `(10, [])` with `DECISION.GOAL/TASK none` (base `(8, two required_missing)`); stamp does not damage token-present / RENDER/1 / DECISION headers; stamp and compose are idempotent (token count 1, no doubled header); `REQUIRED_BY_LANE` byte-equal base vs head, no kernel/schema change besides `fields.py`, V5 path untouched; tests/emit_schema 71 passed; affected 11-file selection 69 passed; test_r19_midturn_hook 14 failed/8 passed with all 14 pinned and identical at base; structure / gen_config / docs_drift green. M03-05G re-canary + rollout may start. Open notes N1–N4 (non-blocking).
