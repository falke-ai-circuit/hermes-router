VERDICT PASS /opt/data/tmp/router/M2_MILESTONE_GATE.md dbdcef95e4617116d285d4074bcf9a7bff831292 tests 8-target suite 107 passed; context builder 17 passed

# M03-06 — M03 milestone gate (phase 3, EMIT-SCHEMA-2 §12 E1–E11)

```
unit                : M03-06
reviewed_by         : reviewer
verdict             : PASS
verdict_sha_of_head : dbdcef95e4617116d285d4074bcf9a7bff831292 (v6.35.3 cut; deployed tree identical)
base artefact       : /opt/data/tmp/router/M2_EXIT_R4.md (M03-19, 6657 B) — not modified
rollout             : /opt/data/tmp/router/M03_FLEET_ROLLOUT_R4.md (M03-18, head dbdcef9, 11/11 6.35.3)
worktree measured   : /opt/data/tmp/router/m03_19/run/hermes_router (detached dbdcef9)
fleet deployed tree : /opt/data/profiles/reviewer/plugins/hermes_router; `diff -rq` (tests/md excluded) vs dbdcef9 -> no diff
```

## 1. Re-measured from disk (my own commands, not the brief)

Window `2026-12-29T22:35:50Z → 2026-12-30T00:05:50Z`, `/opt/data/profiles/*/uncensored-router.log` current files,
8,530 rows, **9 profiles emitted** (analyst 218 · architect 473 · coder 2954 · operative 376 · orchestrator 3287 ·
researcher 444 · reviewer 224 · shadow 330 · valmet 224).

| row | re-measured | verdict |
|---|---|---|
| E1 | `lane_block_schema` **400 rows / 11 lane×seam cells**, ok=1 **400/400**, `schema=EMIT-ENVELOPE/2` **400/400**, `seam` on 400/400. Cells: audit/llm_execution 11 · audit/llm_request 25 · audit/post 11 · decision/llm_execution 46 · decision/llm_request 163 · frontier/llm_execution 28 · frontier/llm_request 11 · midturn/llm_execution 88 · pre_render/llm_execution 4 · pre_render/llm_request 9 · uncensored/post 4. Capture store: **340 unique blocks**, equal to the 340 distinct `(session,turn,lane,sha8)` log keys (0 missing, 0 extra); **2 rows capped** (coder pre_render len 7820, architect pre_render len 7866, CAP 4096, `capped=1`; sha8 over full block — by design `block_capture.py:9-13,24`). | PASS (cells) |
| E2 | `emit_inject_failed` **0** · `undeclared_field` **0** · `emit_schema_error` **0** · `emit_schema_violation` **99**, all `lane=pre_render label=BASE` (one session `api_1798585992_a110b678`). `schema_version:` 0 rows (not measurable live). Blocks still ship: all 400 `lane_block_schema` rows ok=1. | PASS |
| E3 | decision rows **209** (llm_execution 46 + llm_request 163); `fields=7` = **0** (10:162, 11:1, 12:21, 13:25); capture **163/163** decision blocks carry `DECISION.GOAL`+`DECISION.TASK` and the token. | PASS |
| E5/E6 | `emit_parity` **254 rows, equal=1 254, equal=0 0** (decision 176 · audit 36 · frontier 29 · uncensored 13). | PASS (254/254) |
| E7 | `lane_request` **259**, all `lane=decision` · `frontier_lane_request` **18** · `pre_render_lane_request` **5** (e.g. 23:15:13Z `ask_chars=4968`, 23:15:38Z `ask_chars=3145`; no `ask_chars=0`). | PASS |
| head suite | command of M03-19 re-run at dbdcef9: `pytest tests/emit_schema tests/kernel/test_m03_02_emit_schema_foundation.py tests/test_m03_12_frozen_ast_gate.py tests/delivery/test_m03_12_b8_reask_pin.py tests/decision_lane/test_m03_04_decision_limits.py tests/decision_lane/test_m03_04h_limits_producer.py tests/decision_lane/test_m03_09_goal_task.py tests/delivery/test_m03_04_render_take.py -q -p no:cacheprovider` → **107 passed in 139.84s** (0 failed). | PASS |
| context | `tests/emit_schema/test_m03_08_context_builder.py` → **17 passed in 20.58s** | PASS |

Diff check 9743296 (6.35.2) → dbdcef9 (6.35.3): 15 files, +218/-12 — `kernel/schema/fields.py` (compose header scan),
`tests/conftest.py` (import-provenance guard), 4 pin files, `tests/emit_schema/test_m03_16_parity_idempotence.py`,
CHANGELOG/docs, `.workflow`. No display/frontend file touched.

## 2. Ruling on each OPEN row (spec §12 clause)

### R1 — E1 per-agent coverage (conductor + evol silent) → SPEC-ACCEPTABLE MEASUREMENT LIMIT, §12 E1
- §12 **E1** quantifies **lane × seam**, not agents: "every lane × seam has a live `lane_block_schema` row `ok=1`,
  `seam` recorded, `schema` token = `EMIT-ENVELOPE/2`, with the block text captured (capture store, D3):
  pre_render (PRE + POST), decision (reading, midturn, contract), frontier (PRE orientation, MID consult),
  audit (PRE + POST carry)." All 11 lane×seam cells are present and green (table above), 340/340 distinct
  blocks captured. Per-agent coverage is the **E0a** entry gate ("matrix green on all 11 agents", §12 E0a),
  not an exit criterion of E1.
- conductor and evol had **no turns in the window**: their `uncensored-router.log` last rows are
  2026-12-29T22:33:37Z (conductor) and 22:33:02Z (evol), 0 rows in 22:35:50Z–00:05:50Z. Activity fact,
  not a missing cell.
- Capture cap is per D3: MX1 "Store block bytes (cap + sha8)" (§13 MX1, `block_capture.py:9-13,24`), `len` =
  full length, `capped=1` flagged; the 2 capped pre_render rows are still captured by sha8-over-full-block.

### R2 — E4 stash→delivery ratio → SPEC-ACCEPTABLE MEASUREMENT LIMIT on the completion-verdict population; target met, §12 E4
- **Correction to M2_EXIT_R4**: stash-point rows do exist. The word `stash` is not a log field, so the R4
  grep found nothing; `stash_verdict` (`completion_audit.py:1135-1165`, the single POST choke point) emits
  `lane_block_schema lane=… seam=post trigger=post call_ordinal=0` at the stash point.
- Window POST-stash rows: **4** (`lane=uncensored seam=post trigger=post call_ordinal=0`, sha8
  298b0b76 · 2ade84e9 · 4afd19c0 ×2). Deliveries (audit-lane blocks carrying "uncensored POST assimilation
  (prior turn)"): architect 54c4696e 23:31:02 · coder 1ae96816 23:51:56 · orchestrator 69818eea 23:14:01
  (turn 1) and 00:06:03 (turn 2, 85 s after window end, same sha8). **4/4 delivered, 0 lost**;
  `emit_inject_failed` 0; 0 audit `emit_schema_violation`.
- Completion-audit **verdict** stashes (`audit completion:` TAKE) in window = **0** (all-time capture 21,
  last 2026-12-29T06:51Z). Window audit blocks: 14 anticipate · 22 post_edge · 3 unc_post. So the E4
  population (completion-audit stashed POST verdicts) did not occur in the window — no denominator — while
  the numerical target **180 → 0 lost** is met (0 drops) and the path is pinned at HEAD by
  `test_e2_audit_post_row_at_stash_verdict` + M5 anticipate (in the 107 passed).
- Spec-text ambiguity already recorded at `M01B_MXE_SPEC.md:130` ("E4 should name which row counts") —
  a text fix, not a defect of this build.

### R3 — E8 live context payload not in log rows → SPEC-ACCEPTABLE MEASUREMENT LIMIT (live log payload), criterion met on a sampled turn, §12 E8
- §12 **E8**: "`context` key set identical across lanes on a sampled turn: 9 slots counted as leaves —
  `objective, task, ask, history, card.persona, card.procedures, tools, last_action.tool, last_action.result`
  — present on every lane (…7 top-level keys); empty slots are `\"\"`."
- Measured on the deployed tree (dbdcef9; `diff -rq` vs deployed profile dir: no diff): the three request
  builders return **identical key sets** — top-level `(objective, task, ask, history, card, tools, last_action)`
  (7) and leaves `CONTEXT_SLOTS` (9) for frontier, decision **and** pre_render. Pinned by
  `test_empty_context_has_seven_keys_and_nine_empty_leaves` and
  `test_request_rows_every_lane_carry_nine_slot_context_and_ask` (17 passed).
- Live log rows carry no payload: 0 of 259 `lane_request` rows include a context/slot object (the row logs
  `schema/lane/seam/ask_chars` only) — there is no live instrument for it. §12 E8 names no log-row
  requirement (contrast E1 "live `lane_block_schema` row", E2 "over a 90-minute fleet window"); the sampled
  turn is exercised through the deployed request builders. Measurement limit, not a conformance gap.

## 3. Notes (non-blocking)

- N1 — `M03-19_UNIT.json` `suite` reads `failed: 7, passed: 107`; measured at dbdcef9 is **107 passed, 0 failed**
  (139.84 s). The 7 comes from the M03-15 line quoted in the close text ("7 failed / 96 passed" — import-shadow
  artefact, M03-17). Correct the unit record; no code effect.
- N2 — E5's live envelope-level turn is not in the v6.35.3 window: fleet display knobs are `render`
  (`decision_advisory_display: render`, `frontier_consult_display: render`) and `audit_display mode=off`.
  The envelope display level was exercised on the v6.35.2 built-image canary (`M03_FLEET_ROLLOUT_R3.md:73`:
  `render_display mode=envelope shown=1 … delivery.sha8=b0b197cd == injected`), and 9743296..dbdcef9 touches
  no display file; E5 stands on that canary + 254/254 `emit_parity` (delivery.sha8 == injected).
- N3 — E1's sentence names frontier "MID consult"; M03-01 recorded the re-baseline (M01B-30 dropped the
  frontier MID seam; the cut accepts E1 over the 8 re-baselined rows, `M03-01_CUT.md:176-179`) — a spec-text
  fix, no build change.
- N4 — window edge: the 4th stash (orchestrator turn 2, 00:04:38Z) was delivered at 00:06:03Z, 85 s after
  the window end; in-window ratio 3/4, complete 4/4 by 00:06:03Z. Not lost.

## 4. Nemesis checks run

1. "Are the counts copied from R4?" — no: re-parsed the logs myself (8,530 / 9 profiles / 400 rows / 11 cells /
   400 ok=1 / 400 token / 99 violations / 254 parity / 259·18·5 request rows / 209 decision / 163 pair).
2. "Is E1's 11-cell claim hiding a missing leg?" — cell list includes all E1 legs; frontier MID was re-baselined
   by M03-01, not dropped silently; capture 340/340 distinct, 2 capped per D3.
3. "Does E4 have a denominator?" — yes for the POST-stash rows that occurred (4/4 delivered, 1 at +85 s);
   0 completion-verdict stashes in window; 0 drops.
4. "Is E8 only a code reading?" — no: executed the deployed tree's three request builders and compared their
   context tuples; 17 tests passed. Live payload absence is a telemetry limit.
5. "Suite claim 107/0?" — re-ran the exact 8-target command at dbdcef9: 107 passed in 139.84s.

## 5. Verdict

**PASS** at `dbdcef95e4617116d285d4074bcf9a7bff831292` — M03 phase-3 exit is met. No FAIL row on the v6.35.3
window; the three OPEN rows are ruled as above (E1 per-agent: outside §12 E1's lane×seam quantifier — two
agents had no turns; E4: 4/4 stashed POST blocks delivered, 0 lost, completion-verdict stash population
empty in window; E8: identical 7-key/9-leaf context across the three request lanes on a sampled turn at the
deployed tree, live log payload has no instrument). Counts re-measured from disk; head suite 107 passed / 0
failed at dbdcef9; deployed tree equals dbdcef9. M03 closes; M04 may start.
