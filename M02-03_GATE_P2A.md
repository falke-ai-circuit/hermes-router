VERDICT PASS /opt/data/tmp/router/M02-03_GATE_P2A.md 1243495c5263b61c2ad1043b16c2bf3fb584e5ab pin=257req+9opt measured=259red baseline_check=OK(exit0)

# M02-03 — GATE: M02-02 P2-A deletes + M02-02B baseline re-pin (remove-swap @ 1243495)

close header
- unit: M02-03
- repo: /opt/data/plugins/hermes_router — gate worktree /opt/data/tmp/m0203_wt (detached at 1243495c5263b61c2ad1043b16c2bf3fb584e5ab); main checkout untouched on test/universal-lane-config (a8213ab)
- head under gate: 1243495c5263b61c2ad1043b16c2bf3fb584e5ab (parent e601c8a, parent af69761)
- artefact: /opt/data/tmp/router/M02-03_GATE_P2A.md
- reviewed_by: reviewer
- verdict: PASS
- verdict_sha_of_head: 1243495c5263b61c2ad1043b16c2bf3fb584e5ab
- suite: baseline_check.py --no-run --junit /opt/data/tmp/router/m0202b/before_junit.xml at 1243495 → pinned required=257 optional=9, actual failures/errors=259, OK — failure set equals the pinned baseline, exit 0; junit 259 red / 4173 green, 0 unpinned red, 0 required absent
- open item: F1 doc-only citation error in M02-02B §5 (absent stale row attributed to m99b c12c423; actually deleted in 0158ab4 M35-17). ruff + lint-imports NOT installed in this container → lint UNVERIFIED (item 5).

SHAPE none — deletion-only unit: 6 files, 0 insertions / 198 deletions of source, plus 7+/7- line-key re-pin; no new file, function, branch or helper added.

## Verdict table

| # | item | method | evidence (command → output) | verdict |
|---|---|---|---|---|
| 1 | 15 CLEAN-NOW symbols deleted; 3 HOLD rows present | `git grep -w -c <sym> 1243495` per symbol | all 15: rc=1, lines=0 (agent_provider, provider_overlay_base_url, read_banner_records, host_provider_provider, _session_state, turn_incarnation, reset_render_scopes, clear_att_type, clear_route_class, reset_scope, breaker_state, _prune_locked, complexity_mode, shadow_enabled, adaptive_cfg). HOLD `git grep -w -c <sym> 1243495 -- '*.py'` → `core/delivery_decision.py:1`, `pre_render.py:1`, `features/banners/unified_inject.py:1` for sanctioned_markers_in, _pairable_tool_call_id, _marker_present | PASS |
| 2 | no cascading damage from the 6 source-delete commits | AST top-level name diff per commit (parent vs commit); `git show --numstat`; `py_compile` at 1243495; remnant-reference grep | removed top-level names per commit = exactly the 15 defs and nothing else (no import, no assign, no class removed; added={} in all 6). numstat: 74c5b21 0/55, 20a2fdf 0/8, 145a1e3 0/6, 4cfb213 0/73, d393e40 0/8, 811b1ce 0/48 (ins=0, del=198). py_compile of the 6 files → COMPILE_OK. Remnants still referenced: _SESSION_STATE 2 (core/state.py, incl. use at line 219-220), _TURN_INC_SEQ 4, _TASK_STATE 11, _SWAP_DONE 17, _complexity_cfg 93, _coLocatedPath 14 | PASS |
| 3 | e601c8a pin refresh: same joins/literals, only file:line moved | read full diff of e601c8a; line-text compare af69761→1243495; pinned test re-run both sides | e601c8a touches only 2 files, 7+/7-: DYNAMIC_CONFIG_REFS 445/481/524→390/426/469, allowed_literals keys 494-497→439-442, comments updated. Shifted line text identical True for all 7 pairs (`445 -> 390 … equal: True` ×7). `pytest tests/config/test_m25_01_no_hardcoded_endpoints.py` at af69761 → `2 failed, 6 passed in 22.99s`; at e601c8a → `2 failed, 6 passed in 14.68s`, same two failures (test_no_unallowed_hardcoded_literal, test_allowlist_has_no_stale_entries) = pre-existing stale decision.py keys, red at base too | PASS |
| 4a | pin counts 257 required + 9 optional vs 259 measured red ids | parse pin file + junit | pin: 266 node lines = 257 required + 9 optional. junit: 4432 distinct ids, red 259, green 4173. All 257 required present as red (0 not-red, 0 absent); unpinned red 0; optional 2 red + 7 green, 0 absent | PASS |
| 4b | every optional row carries reason= AND expect= | grep over the 9 optional lines | 9 rows printed; `grep '^optional ' \| grep -v reason=` → 0; `grep '^optional ' \| grep -v expect=` → 0 | PASS |
| 4c | sample-verify ≥10 required rows in measured junit | 12-row random sample + full 257-row check | SAMPLE12 all `in_red=True` (r33_fix_battery::test_addendum3_file_write_delivery_body_compliant, r19_midturn_hook::test_detection_triggers_off_tool_result_not_middleware, rider20_fixes::test_d3_hook_passes_budget_to_audit_gate, r13_4_delivered_body_legs::test_park_consume_delivers_banner_in_returned_body, doctrine_verdict::test_verdict_aux_failure_falls_through_to_route, m25_02::test_unresolvable_call_sites_are_pinned, r78u_m8_post_guards::test_declared_false_no_longer_cancels_the_route, rider10_fixes::test_r10_5_benign_capture_miss_is_loud_and_reparked, m41_11_async_intent::test_e_deferred_judge_never_counts_a_failure, r37_1_folded_revision::test_r37_1_folded_response_is_delivered, semantic_stage::test_moralizing_and_deflection_register_fixtures_flag_only, unc_post_1::test_render_unavailable_fail_open); full sweep required-in-red = 257/257 | PASS |
| 4d | 7 removed stale rows were green or renamed | per-id state in before_junit.xml + grep of the test tree at 1243495 | 6 GREEN in the e601c8a full run (r19_parked_loss_stacking ×2, r9_banner_delivery_seam ×2, semantic_stage::test_matrix1_undeclared_real_refusal_is_unrouted_by_design, r73_p2_card::test_pinned_card_suites_still_pass_unchanged); 1 ABSENT (`git grep -n test_benign_delivery_then_render_reemits_banner 1243495 -- tests/` rc=1; the only e601c8a hit is the pin file itself). None was a red | PASS |
| 4e | baseline_check re-run → OK | `scripts/baseline_check.py --no-run --junit /opt/data/tmp/router/m0202b/before_junit.xml` at 1243495 | `pinned required=257 optional=9` / `actual failures/errors=259` / `baseline_check: OK — failure set equals the pinned baseline` / EXIT=0 | PASS |
| 4f | pin not widened | old pin (1243495^) vs new pin diff; 811b1ce junit cross-check | old 40 req + 7 opt → kept 33 req, removed 7 (all green/absent above), added 224 req; old optional all 7 retained, +2 new optional (v350 test_perform_register_selfcheck_branches reason=order, m106 test_delta_wins_when_both_present reason=order). Flip confirmed at 811b1ce junit: v350 GREEN, m106 RED; both GREEN in the e601c8a junit → order-dependent, no red dropped | PASS |
| 5 | lint/perf cost options | `command -v ruff`, `import ruff`, `command -v lint-imports`, `import importlinter` | ruff rc=1, `ModuleNotFoundError: No module named 'ruff'`; lint-imports rc=1, `ModuleNotFoundError: No module named 'importlinter'` → UNVERIFIED, no lint claim made | UNVERIFIED (not a pass claim) |

## Supporting counts

- 259 distinct red ids from 260 outcomes (254 failed + 6 errors): the single duplicated node id is `tests/decision_lane/test_m59_decision_arm.py::test_call_backend_routes_host_shape_to_aux_seam` observed twice, once with `failure` and once with `error` — matches the M02-02B claim "one id carries both".
- Pin diff af69761..1243495 = 9 files: the 6 source files, tests/baseline_failures.txt, tests/config/allowed_literals.json, tests/config/test_m25_01_no_hardcoded_endpoints.py. No other file touched.
- Overall source deletion 198 lines (matches the M02-02 artefact's "198 lines across 15 symbols").
- Pre-existing unused imports at 1243495 (already present at af69761): `router_core.py` `json` 1 ref at both refs; `decision.py` `_impulse_persona_slot`/`render_impulse_frame` 2 refs at both refs (`# noqa: F401`). Not introduced by this slice.

## Findings

F1 (doc, non-blocking) — /opt/data/tmp/router/M02-02B_BASELINE_REPIN.md:198 states the absent stale row `tests/banners/test_r19_11_banner_and_jev.py::test_benign_delivery_then_render_reemits_banner` was "renamed/removed by m99b c12c423". Evidence: `git show --name-only --format= c12c423 | grep -c test_r19_11_banner_and_jev` → 0 (c12c423 does not touch the file); `git log --oneline -S 'test_benign_delivery_then_render_reemits_banner' -- tests/` → `0158ab4 M35-17: migrate the banner node onto the record contract` whose diff removes the def (`-def test_benign_delivery_then_render_reemits_banner(monkeypatch):`) and rewrites the battery onto register/render(record). Correct mechanism: deleted/rewritten in 0158ab4, not renamed by c12c423. The pin removal itself is correct — the function is absent from the tree at 1243495, so the row was a pin naming nothing. Head line 206 ("6 green, 1 absent (renamed)") carries the same mislabel. No pin content, test or code depends on the attribution.

F2 (info) — lint gate unmeasurable: ruff and lint-imports are absent from this container (commands above), so no import/unused-name verifier ran. Structural replacement: AST top-level name diff (item 2) shows only the 15 defs removed and no new dangling reference; `py_compile` clean. Recorded as UNVERIFIED, not as a pass.

## Hostile attacks (G-NEMESIS-GATE)

1. Ghost pin: a required row that never ran would still let baseline_check print OK if it filtered by id presence only — checked all 257 required ids against the junit: 0 absent, and `--no-run` count is 259 measured vs 266 pin lines, so 9 optional-7 green accounts for the slack exactly.
2. Widened pin: removed required rows could hide new reds — old-vs-new pin diff shows the 7 removed rows are 6 green + 1 deleted; no new red is left unpinned (unpinned red 0).
3. Cascade: a deleted helper's name might survive in a string/getattr or a conditional import — `git grep -w` over the whole tree at 1243495 (source + tests + reviews) returns 0 for all 15, and the AST top-level diff shows nothing but defs removed.
4. Re-pin that also changed behaviour: the e601c8a pin refresh could have moved a literal instead of a line — line-text equality check on all 7 pairs is exact, and the pinned file's 2 failures are byte-for-byte the same two at base and at head.
5. Attribution drift in the artefact's own evidence: F1 — found by falsifying the "m99b c12c423" citation against the git history.

## Verdict

PASS at 1243495c5263b61c2ad1043b16c2bf3fb584e5ab (verdict_sha_of_head same). One doc-only finding F1 (attribution of the absent stale row), one UNVERIFIED item (lint tooling absent). No pin content, no source deletion and no test outcome is affected.
