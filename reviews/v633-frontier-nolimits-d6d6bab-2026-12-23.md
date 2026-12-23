VERDICT FAIL /opt/data/tmp/m59/swap/hermes_router d6d6bab v6.33.0 frontier trigger-only removal

Reviewed commit d6d6bab (parent 5fae1c8) against the owner directive: remove the
daily cap, minimum time between emits, and per-task consult budget from the
frontier lane; keep PRE complexity+impact and POST volume triggers.

Working-tree note: at review start `git status` was clean and all checks were
run against the commit tree (d6d6bab). During the review (07:20-07:22 UTC)
another process modified 17 test files in the working tree (not this
reviewer; e.g. removing `_cooldown_test_reset` calls, dropping cap tests,
changing test_m37_06). Those edits are NOT in d6d6bab and are not credited
here; F1/F2/F10 grade the commit as delivered.

Evidence run in this review: grep sweeps at d6d6bab; `git diff 5fae1c8 d6d6bab`
on the emit path; `pytest` targeted files (venv + /opt/data/tmp/pytestlib);
`scripts/docs_drift_check.py`; the new six pins run against d6d6bab AND against
a clean archive of 5fae1c8.

## What is correct (verified)

- Money/time gates named in the brief are gone from live code. `git grep` over
  `*.py` excluding tests/reviews/scripts-archive returns zero hits for
  `daily_cap`, `cap_check`, `cap_blocked`, `consult_cooldown`, `anchor_backoff`,
  `consult_budget`, `consult_capped`, `consult_min_turns`,
  `consult_post_min_turns`, `routing_caps`, `routing_daily_cap_usd`. Only
  historical label maps remain in `decision.py:1131,1158,1169` (documented
  CHANGELOG decision 2) and prose/tests/CHANGELOG.
- `router_core.py` dispatch: `pre_cooldown_skip` branch and the R16 cooldown
  block in the complexity branch and the risk branch are deleted; the
  `budget_*` PRE check and `anchor_backoff_active` skip in `stage_model_swap`
  are deleted; `completion_audit._consult_meta` no longer calls
  `consult_budget.check` / `_refund_post`; `anchor_exec.maybe_execute_anchored`
  no longer calls `anchor_chain.cap_check`; `gate/orchestration.py` cap_blocked
  branch removed; `route_gate.py` both cap checks removed.
- Kept triggers are wired identically to 5fae1c8: PRE complexity branch and
  `complexity.pre_impact_gate` (`router_core.py:1030`), `pre_mode` shadow/off
  (`router_core.py:976`), benign-brief-frame suppression (`router_core.py:1002`),
  manual override `anchor` path, `_SWAP_DONE_TTL` dedupe; POST `work_mass_gate`
  (`completion_audit.py:483,1290`); semantic-aux breaker untouched
  (`semantic_classifier.py:211,239`, `route_gate.py:1572` —
  `git diff 5fae1c8 d6d6bab -- semantic_classifier.py complexity.py` is empty).
- Version 6.33.0 is consistent with this repo's 6.x minor convention; CHANGELOG
  entry is present; `python3 scripts/docs_drift_check.py` prints
  "docs-drift: OK — every referenced module exists".
- `tests/routing/test_v633_frontier_trigger_only.py` = 6 passed in 3.34s on
  d6d6bab.

## Blocking findings

F1. Deleted `router_core._cooldown_test_reset` is still called by 12 test
    files. Evidence: `git grep -l _cooldown_test_reset -- tests/` lists
    tests/delivery/test_m53_03_skipped_decides.py:67,83; test_m53_06:74,91;
    test_m53_38:99,132; test_m57_01:85,103; test_m63_no_swap:63,80;
    test_m88:132; test_m89:68; test_m90:185; test_m91:81; test_reask_wiring:70,89;
    tests/lanes/test_r34_13_complexity_skip.py:28,39;
    tests/routing/test_rider19_fixes.py:192. Ran pytest on
    tests/delivery/test_m53_03_skipped_decides.py and
    tests/lanes/test_r34_13_complexity_skip.py and
    tests/routing/test_rider19_fixes.py: every test in those fixtures errors
    `AttributeError: module 'hermes_router.router_core' has no attribute
    '_cooldown_test_reset'`. Fix: delete the calls (no replacement is needed;
    `_test_reset()` is the surviving reset).

F2. Tests still assert the removed money surface (5 failures reproduced):
    - tests/routing/test_r6_model_override.py:204-219
      `test_cap_still_enforced_on_override_consult` expects
      `out[0] == "cap_blocked"` (fails; the function now calls the anchor).
    - tests/commands/test_v350_commands.py:130 `test_cap_get`, :210
      `test_cap_set_issues_token_and_bump_rejects_lowering`, :233
      `test_mutations_disabled_when_not_armed` (all send `/router cap ...` and
      now get "unknown subcommand: cap"; the third was only using cap as the
      mutation-gate probe — switch it to `complexity.level` or `reload` and
      keep that assertion).
    - tests/banners/test_anchor_chain_and_config.py:223
      `test_bump_cap_up_only` calls deleted `config_writer.bump_cap`
      (fails).
    Fix: rewrite to assert the new contract (spend never denies, unknown cap
    subcommand) or delete; keep the mutation-gate coverage on a live knob.

F3. POST is not volume-trigger-only: `post_audit_min_turns` is still a live
    turn-cadence fire arm. completion_audit.py:1557 reads it, :1577
    `_fire = bool(_min_turns <= 1 or (_turn_n > 0 and _turn_n % _min_turns == 0))`,
    :1581 labels it `trigger="cadence"`; a turn with zero work mass fires the
    POST on every 3rd substantive turn, and a non-multiple turn with no
    work-mass fire is refused with `_skip("cadence")` at :1673. Owner said
    "post on volume"; CHANGELOG.md:65 resolves this by calling it "a POST
    cadence trigger, not a suppression" — that is only half true (it is both a
    volume-less trigger and a turn-count floor). Fix: remove the cadence arm
    and `post_audit_min_turns` (router_core.py:426-429,
    api/commands_config.py:148, tests/conftest.py:420 pin,
    docs/operator-guide.md:98, README.md:71, INSTALL.md:70), OR get explicit
    owner sign-off that cadence stays; do not silently keep a time-based POST
    trigger under a "post on volume" directive.

F4. Pin (c) does not pin the removed POST floor. tests/routing/
    test_v633_frontier_trigger_only.py:120-146 stubs
    `ca.run_completion_audit_sync` (:132), so the test never reaches
    `completion_audit._consult_meta` where the retired `consult_post_min_turns`
    / `consult_capped` refusal lived. Verified empirically: the pin file run
    against a clean archive of parent 5fae1c8 gives "2 failed, 4 passed"
    (only test_a and test_b fail; test_c, test_d, test_e, test_f pass). Fix:
    drive the real POST path (stub `anchored_call`/endpoint, not
    `run_completion_audit_sync`) on a fresh task with 0 model turns and assert
    a consult result, not None with `below_min_turns`.
    Coverage gaps also left by the deletions: no pin covers the removed
    `pre_cooldown` (a *different* task in the same session immediately after a
    staged consult — the old `test_router_tuning.py` tests were deleted with
    no replacement) or the removed anchor-failure backoff
    (`test_v331_anchor_backoff.py` deleted, no replacement). test_a only
    repeats the identical ask/same task, which the old pre_cooldown exempted
    by task_id.

## Non-blocking findings (dead code / stale surfaces)

F5. Orphaned state helper and writer: `state.last_staged_consult`
    (core/state.py:514) has zero callers in the tree, while
    passes/dispatcher_pre.py:656,662 still calls `record_staged_consult` with
    the comment "for the PRE cooldown gate". Delete the helper and the writer
    call/comment (the state entry is now write-only dead weight). Also
    `route_gate.mark_claim_refused` (route_gate.py:1051) has no caller — the
    CHANGELOG notes it was kept as an API; delete it or add a pin.

F6. `.importlinter` still configures ignore_imports for the deleted module:
    `.importlinter:89,90,114` name `hermes_router.core.routing_caps` (plus
    comment block :97-101). The file's own rule (:79-81) says an entry with no
    live edge "is a lie and is deleted"; scripts/ci.sh:26-28 runs lint-imports
    when installed (not installed in this container, so not run here). Remove
    those three entries and the comment.

F7. Docs/help drift not caught by docs_drift_check:
    - plugin.yaml:27,29 still describes "Daily cap guard (default $2/day,
      UP-only)" and "caps raise-only".
    - README.md:95 `anchor_chain.*` row still ends "..., caps".
    - api/commands.py:17-18 module docstring "Cap is UP-only via bump_cap ...
      (documented in /router cap output)"; :403 "lanes, cap, spend, counters";
      :404 "spend vs cap"; :413 "bills the cap"; :424 "cap/threshold/reload".
    Fix: spend-only wording; `/router cap` no longer exists.

F8. `api/commands_config.py:148` whitelists `classification.post_audit_min_turns`
    but the reader is top-level: router_core.py:416-429 `_int_knob(
    "post_audit_min_turns", 3)` reads `router_section()["post_audit_min_turns"]`,
    and `_apply_config_set` nests `classification.*` via `_set_nested_value`
    (api/commands_config.py:323-328), while INSTALL.md:70 and
    docs/operator-guide.md:98 show it top-level. The whitelisted path is
    therefore a dead knob (pre-existing, but this commit explicitly kept and
    called it out). Fix: whitelist `post_audit_min_turns` (top-level) or move
    the reader to `classification.post_audit_min_turns`; pick one.

F9. CHANGELOG.md:37 says `consult_budget.py` "deleted whole (673 lines" —
    the file was 713 lines at 5fae1c8 (`git show 5fae1c8:consult_budget.py |
    wc -l` = 713; diff stat = 713 deletions). Fix the number (or drop it).

F10. Stale test text: tests/routing/test_router_core_v3.py:222-227 still
    cites deleted `tests/test_m45_25_consult_budget.py` and monkeypatches the
    dead knob `consult_min_turns=0`; tests/routing/
    test_m50_24_declared_claim_staging_handoff.py:10,157 docstring still says
    `consult_capped leg=pre count=1 cap=1`; tests/banners/
    test_v360_debug_banner.py:186 name `test_render_events_never_consume_consult_budget`
    (it tests the suggestions budget, not consult_budget). Fix names/comments.

F11. tests/swallow_baseline.json:23 keeps `"core/routing_caps.py": 21` for a
    deleted module — regenerate/prune the baseline. docs/
    SPEC-impulse-lane-v1.1-addendum.md:42-48 still describes the removed
    `emit_pre_cooldown_suppressed_consult` as live; mark the addendum
    superseded or note 6.33.0 removal.

## Behaviour decisions check

- CHANGELOG decision 1 (async topology `socket_timeout >= 120` now parks a
  later-turn banner instead of refusing `after_delivery`) is a real semantic
  change beyond deletion and has no pin; it re-enables billed POSTs whose
  banner lands on a later turn. Safe only if the owner accepts later-turn
  banner delivery — worth a one-line confirmation and a pin either way.
- Decisions 2 (historical `pre_cooldown` label maps in decision.py), 3
  (`last_stage_refusal` kept), 4 (`/router cap` deleted, spend shown via
  status/stats) are honest. Decision 5 is the unresolved F3 above.

## Pins / test deletion accounting

Deleted suites map to removed features: test_m45_25_consult_budget,
test_m46_06_consult_floor, test_m46_07_knob_reader, test_m46_10_post_floor_rebase,
test_m47_09_turn_scope, test_r16_consult_cooldown, test_v331_anchor_backoff,
test_routing_caps, test_agent_cap_scope — all consult_budget/routing_caps/
cooldown/backoff coverage. No kept-feature suite was deleted wholesale, but the
12 files in F1 and 5 tests in F2 were left broken rather than adjusted.
Pins a,b,f bite the parent commit (2 failed at 5fae1c8); c is not a regression
pin (F4); d,e pin kept triggers as intended.

## Verification totals

- Six new pins on d6d6bab: 6 passed.
- Targeted suites: 3 failed in tests/commands/test_v350_commands.py; 2 errors
  in tests/delivery/test_m53_03_skipped_decides.py; 2 errors in
  tests/lanes/test_r34_13_complexity_skip.py; 1 error in
  tests/routing/test_rider19_fixes.py; 1 failed in
  tests/routing/test_r6_model_override.py; 1 failed in
  tests/banners/test_anchor_chain_and_config.py (full-suite baseline from
  conductor not duplicated).
- docs_drift_check.py: OK. Tree grep for removed knobs in live code: clean.
