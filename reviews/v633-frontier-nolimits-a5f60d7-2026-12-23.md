VERDICT PASS-WITH-CONDITIONS a5f60d7 (pin file 10 passed; cadence+pin 12 passed; F1 12-file set 77 passed / 1 env-fail = parent; F2/F3 6-file set 101 passed / 4 env-fail = parent; docs-drift OK)

Repo: /opt/data/tmp/m59/swap/hermes_router, branch remove-swap, HEAD a5f60d7 (== origin/remove-swap), clean tree.
Range graded: 5fae1c8..a5f60d7 (7384b58, 3a81f98, a5f60d7). Parent archive: /opt/data/tmp/m59/head/hermes_router at 5fae1c8 (clean, restored after pin runs).

## Proof basis

E1/E2 unless marked. Runner: /opt/data/tmp/m68-venv/bin/pytest (pytest 9.2.0, Python 3.14.9).
That venv initially lacked `ruamel.yaml`; `hermes_cli.config` import errors masked 16 of 20 reds in the F2/F3 set. Installed `ruamel.yaml` into the scratch venv only (no repo change) and re-ran: 4 reds remain, each identical on the clean parent tree.
Full suite not re-run (per brief). No source file edited; no commit made.

## F1 — CLOSED

`git grep -n _cooldown_test_reset -- tests/` -> 0 hits, 0 files at a5f60d7.
Ran the 12 files named in round 1 (delivery/test_m53_03, m53_06, m53_38, m57_01, m63_no_swap, m88, m89, m90, m91, reask_wiring; lanes/test_r34_13_complexity_skip; routing/test_rider19_fixes): 77 passed, 1 failed.
The one red is tests/routing/test_rider19_fixes.py::test_item1_alias_package_lane_named_emission (`default` != `manual_open_question_frontier`, :108). Re-ran same test on the parent tree: identical failure at the same assertion. Environment-dependent, not a regression.

## F2 — CLOSED

- tests/routing/test_r6_model_override.py:205 `test_override_consult_never_cap_blocked` replaces `test_cap_still_enforced_on_override_consult` (diff :204-233). Drives `anchor_exec.maybe_execute_anchored` with a stub `anchored_call`, asserts the override model id is called and no `cap_blocked`. In this env it fails at :215 `assert rec is not None`; the parent equivalent fails at :212 `assert rec is not None` (same rec-None failure; root cause is the unresolvable `nous://` primary in this container, `anchor_scheme_failed` in the log).
- tests/commands/test_v350_commands.py: `test_cap_get` and `test_cap_set_issues_token_and_bump_rejects_lowering` deleted; `test_mutations_disabled_when_not_armed` now probes `"reload"` (:223). File: 47 passed.
- tests/banners/test_anchor_chain_and_config.py: `test_bump_cap_up_only`, `test_cap_check_*`, `test_estimate_call_cost_*` deleted; `daily_cap_usd` removed from the full-block fixture. File passes in the 6-file run.
- 6-file run (v350, anchor_chain_and_config, r6_model_override, router_tuning, r34_19c_cadence, pin file): 101 passed, 4 failed — all four in r6_model_override (:171, :191, :215, :249), and all four failure shapes (`rec is None` x3, cost 0.0) exist on the parent tree with the same four names (`test_cap_still_enforced...` at parent replaces the rewritten one). No new red.

## F3 — CLOSED

- Fire decision (completion_audit.py:1573-1677): `_fire = False` (:1581); arms are work_mass (:1586-1589, trigger `work_mass_<reason>`), closure (:1623), risk_report (:1644), negative_low_effort (:1661). No total-decision or modulo arm. No-arm refusal is `_skip("no_trigger", ...)` at :1677. The string `cadence` no longer appears as a trigger or skip reason (only in the docstring :1262, which states the cadence is gone, and in historical comments).
- `post_audit_min_turns`: 0 hits in docs/, plugin.yaml, config.example.yaml, api/, core/, router_core.py, completion_audit.py. Only hits: tests asserting absence (higher_self/test_r34_19c_cadence.py:24, routing/test_router_tuning.py:78) and CHANGELOG history.
- Ran tests/higher_self/test_r34_19c_cadence.py + tests/routing/test_v633_frontier_trigger_only.py: 12 passed. tests/routing/test_router_tuning.py passed in the 6-file run (all pre_cooldown tests gone).
- Pin (i) bites the parent (`trigger: 'cadence'` POST at 3rd turn at 5fae1c8) — see F4 matrix.

## F4 — PARTIALLY CLOSED (pin (h) does not bite the parent)

Pin file tests/routing/test_v633_frontier_trigger_only.py on a5f60d7: 10 passed.
Same file copied into the clean parent tree (then removed; parent `git status` empty): 6 failed, 4 passed.

| pin | head | parent 5fae1c8 | bites parent |
|-----|------|---------------|--------------|
| a (PRE twice same task)          | pass | FAIL | yes |
| b (over old cap / no cap_blocked)| pass | FAIL | yes |
| c (POST first turn, real path)   | pass | pass | no — parent work-mass overrode cadence; c is a real-path guard, not a removal discriminator |
| d (low-impact PRE suppressed)    | pass | pass | n/a (kept trigger) |
| e (low-volume POST suppressed)   | pass | FAIL | yes |
| f (stale knobs tolerated)        | pass | pass | n/a |
| g (anchor-failure backoff gone)  | pass | FAIL | yes |
| h (pre-cooldown gone)            | pass | pass | NO — see finding 1 |
| i (no cadence on turn 3/6)       | pass | FAIL | yes |
| j (work-mass fires any turn)     | pass | FAIL | yes |

Round-1 pin (c) complaint is fixed: the pin no longer stubs `run_completion_audit_sync`; it reaches `anchored_call` and asserts a `post_reflection_fired` event (:125-162). Backoff pin (g) covers the removed surface. The pre_cooldown pin exists but is non-discriminating.

## F5–F11

- F5 CLOSED: `git grep -n "last_staged_consult|mark_claim_refused" -- "*.py"` = 0 hits; dispatcher_pre.py:639-653 holds only bump/mark_pre_fired/reset, no `record_staged_consult`.
- F6 CLOSED: .importlinter diff drops the three `core.routing_caps -> ...` entries and the routing_caps comment block; only the historical note at :81 remains.
- F7 CLOSED: plugin.yaml:27 "no cap since 6.33.0"; README.md:96 "(no cap since 6.33.0 - spend is recorded only)"; api/commands.py has no cap/`bump_cap` wording (only `_cap` at :219 and "output capped" at :33).
- F8 CLOSED: `post_audit_min_turns` gone from api/commands_config.py whitelist and from the reader; the dead-path mismatch no longer exists.
- F9 CLOSED: CHANGELOG.md:37 says "713 lines"; `git show 5fae1c8:consult_budget.py | wc -l` = 713.
- F10 PARTIALLY CLOSED (see finding 2): banner test renamed (`test_render_events_never_consume_suggestion_budget`); m50_24 module docstring reworded, but :157 still quotes `consult_capped count=1`; test_router_core_v3.py:219-227 untouched.
- F11 CLOSED: tests/swallow_baseline.json loses `core/routing_caps.py`; docs/SPEC-impulse-lane-v1.1-addendum.md:40-44 marks §2 SUPERSEDED in v6.33.0.

## Open findings

1. Pin (h) is vacuous against the parent — the removed pre_cooldown has no failing-at-parent guard.
   tests/routing/test_v633_frontier_trigger_only.py:261-274. It calls `router_core.dispatch` + `stage_model_swap` directly; on the parent that path never writes the cooldown substrate (`state.last_staged_consult` is written only in passes/dispatcher_pre.py:662), so the pin passes at 5fae1c8 and would still pass with the cooldown reinstated verbatim. Fix: drive task A's PRE through `dispatcher_pre` (as pin (a) does) so the parent records the staged consult, then dispatch task B in the same session and assert `reason == "complexity_orientation"` and `stage_model_swap` non-None; re-run the file against the parent archive and confirm pin (h) fails there.
2. F10 residual — dead knob and stale test text.
   tests/routing/test_router_core_v3.py:219-227 still cites deleted `tests/test_m45_25_consult_budget.py` and monkeypatches the removed knob `consult_min_turns=0`; tests/routing/test_m50_24_declared_claim_staging_handoff.py:157 still quotes the removed `consult_capped count=1` refusal. Fix: delete the stale comment and the `consult_min_turns` monkeypatch (keep `router_section={}`), reword :157 as historical.
3. Stale cadence prose left behind by F3 (cosmetic).
   passes/dispatcher_pre.py:646-649 says the reset exists so "the POST every-N audit counter" counts between consults; core/state.py:514-517 docstring says "the every-N audit cadence restarts from the consult". The cadence is deleted; the reset now only serves turn identity for `pre_fired_this_turn`. Fix: reword both to turn identity (and confirm the PRE reset is still needed at all). .importlinter:103 says "these two modules" where only one remains.

## What is correct (verified)

- Live decision path has no money/time gate and no turn-count POST arm: completion_audit.py fire block is work_mass + closure/risk_report/negative_low_effort only, refusal `no_trigger`; `post_audit_min_turns`, `pre_cooldown_seconds`, `anchor_backoff`, `consult_budget`, `routing_caps`, `daily_cap_usd` absent from live code and config surfaces (CHANGELOG/historical labels only).
- Config load tolerates a profile that still carries the removed knobs (pin f passes on head).
- docs_drift_check.py: "docs-drift: OK — every referenced module exists".
- All reds observed in this container on the graded tree are reproduced identically on the clean parent: F1 set 1 (rider19 alias-lane reason), F2/F3 set 4 (r6 env `rec is None` / pricing). Nothing red is new to a5f60d7 beyond the rewritten test carrying the same environment failure as its parent predecessor.

## Conditions

The lane behaviour is verified; the remaining conditions are test-side and should close before tagging the canary:
1. Make pin (h) bite the parent (finding 1) and record its parent run.
2. Clear the F10 residual and the stale cadence comments (findings 2-3).
