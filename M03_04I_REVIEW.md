# M03-04I — gate M03-04H at 82a61e35 (decision reading LIMITS producer)

```
unit               : M03-04I — gate M03-04H (decision reading LIMITS producer)
reviewed_by        : reviewer
verdict            : PASS
verdict_sha_of_head: 82a61e357104732ad855bc5faef0c5eed059e187
worktree           : /opt/data/tmp/router/m03_04i/hermes_router (detached 82a61e35, clean)
base               : 09b6d9eb (M03-04G) at /opt/data/tmp/router/m03_04i/base
diff 09b6d9eb..82a61e35: 3 files, +124/-9 — decision.py +19, decision_extract.py +22, tests/decision_lane/test_m03_04h_limits_producer.py +92 (new)
spec               : /opt/data/projects/HERMES_ROUTER/specs/EMIT-SCHEMA-2.md sha256 8781b0b1… (unchanged)
```

## 1. Strictness preserved — PASS (probe probe.py, head vs base)

| probe (`decision.validate_verdict`) | base 09b6d9eb | head 82a61e35 |
|---|---|---|
| `{"…", "limits":"unverified: no test run"}` | `malformed`, verdict None | `ok`, `limits == 'unverified: no test run'` |
| no `limits` key | `ok`, key absent | `ok`, key absent |
| `limits` = 123 / None / "" / "   " / ["x"] / {"text":"x"} | `malformed` (unknown key) | `ok`, key absent in verdict |
| unknown key `bogus:1` | `malformed` | `malformed` |
| `limits` = 200 chars | `malformed` | `ok`, `len(limits) == 120` |
| `limits` = `"  a\n  b  "` | n/a | `'a b'` (whitespace-normalised) |

- Strictness holds: unknown key still `REASON_MALFORMED` (`decision.py:3940` allowed set gains only `"limits"`; guard at :3941 unchanged).
- `limits` NOT required: no-limits body validates `ok` and renders `▌**LIMITS** none` (`decision_extract.render` via `trim_value(parsed.get("limits"), LIMITS_CHARS) or GOAL_NONE`, `decision_extract.py:688`).
- Non-string/blank `limits` never turns a valid answer malformed (`isinstance(_lim, str)` + blank check at `decision.py:4045-4049`; verdict key simply not set).
- Question text (`decision.build_envelope(...)["question"]["text"]`): base `limits` absent → head contains `limits` / `120` / `optional` (probe booleans True/True/True).

## 2. Cap 120 on a 200-char input, both paths — PASS

- `decision.validate_verdict(body(limits="x"*200))` → `ok`, `len(verdict["limits"]) == 120` (head); base `malformed`.
- `decision_extract.parse({answers:{action:{…,limits:"y"*200}}})` → `len(parsed["limits"]) == dx.LIMITS_CHARS == 120`; base `limits` absent (len 0).
- `decision_extract.parse` also reads `answers.limits` / `action.limits` / `{text|value}` wrapper: `{"text": "top text"}` → `'top text'`, `{"value":"val"}` → `'val'` (head; base None).

## 3. No kernel/schema change, REQUIRED_BY_LANE unchanged — PASS

- `git diff --name-only 09b6d9eb..82a61e35 -- kernel/` → 0 files; only the 3 files above changed.
- Probe: `REQUIRED_BY_LANE["uncensored"] == ('LIMITS','BODY')`; `REQUIRED_BY_LANE["decision"] == ('TAKE','DECISION.GOAL','DECISION.TASK')`; `"TAKE" in REQUIRED_BY_LANE["uncensored"]` → False — identical at base and head.

## 4. End-to-end: model text reaches render() — PASS

| step | base 09b6d9eb | head 82a61e35 |
|---|---|---|
| `dx.parse` with `limits="unverified: no network check"` | `limits` absent | `'unverified: no network check'` |
| `dx.render(parsed)` LIMITS line | `▌**LIMITS** none` | `▌**LIMITS** unverified: no network check` |
| `dx.parse` missing limits → render | `▌**LIMITS** none` | `▌**LIMITS** none` |

Render call: `decision_extract.render(parsed, anchor={})`; the rendered LIMITS line is the one built from `parsed["limits"]` — the same path `reflex_lane` / `decision_midturn` render through. `decision.validate_verdict` also carries the string into its verdict dict (`decision.py:4049`), so a decision-lane verdict that answers with `limits` is `ok` rather than `malformed`.

## 5. Suite classification — no regression from the allowed-key change

- New + neighbouring pins: `tests/decision_lane/test_m03_04h_limits_producer.py`, `test_m03_04_decision_limits.py`, `test_r71_frame_contract.py` → **13 passed in 7.97s**.
- Broad selection (coder's 8 files, correct paths): `m116_option_precision`, `r19_decision_lane_v3`, `r57_decision_mindset`, `r58_jev_mindset`, `m42_02_option_probabilities`, `m03_09_goal_task`, `m92_unc_template`, `m03_04_render_take` → **6 failed, 108 passed, 1 xfailed in 83.52s** (matched the coder's count).
  - Failures: `test_r19_decision_lane_v3.py` ×3 (`test_lane_precedence_complexity_over_decision`, `test_dispatch_manual_on_demand_gated`, `test_envelope_options_carry_causal_frames`) + `test_r58_jev_mindset.py` ×3 (`test_payload_asks_for_mindset_in_the_same_request`, `test_mindset_questions_use_the_score_type`, `test_score_criteria_stay_inside_the_api_bounds`).
  - Cause in log: `decision_native_payload_skipped reason=model_config_missing path=jev_native_model` → `KeyError: 'questions'` — environment; `tests/baseline_failures.txt:68` pins `test_envelope_options_carry_causal_frames` (M36-06 debt), the other 5 unpinned.
  - Base 09b6d9eb, same 6 ids: **6 failed in 5.74s**, identical ids → pre-existing, not caused by the allowed-key change.
- Wider validate_verdict consumers (8 files: `m120_midturn_no_cooldown`, `d3_jev_native`, `r19_17_addendum2_outcomes`, `r19_18_frame_context`, `r34_11_items_1_to_5`, `r53_midturn_mindset`, `m42_02_probability_provenance`, `option_board_persistence`) → **3 failed, 95 passed in 194.35s**; all 3 in `test_r53_midturn_mindset.py` (`test_m1_envelope_carries_the_current_stance`, `test_m10_midturn_path_makes_no_frontier_call`, `test_m10_no_stance_line_when_backend_says_nothing`), all pinned in `tests/baseline_failures.txt`, and identical at base (`3 failed in 9.76s`).
- `tools/structure_check.py`: `OK — every production module is mapped and on its declared path`; `at_target 36/151 (23.8%)`; `r8 25/137 (18.2%) — floor 25`.
- `scripts/gen_config.py --check`: `in sync: 232 keys (section 'hermes_router')`.
- `tools/docs_drift_check.py --anchors`: `OK — 27 anchors resolve`; `--frozen`: `OK — §4.7 constants are module-level literals in kernel/schema/`.

## 6. Notes (non-blocking)

- N1: `decision.validate_verdict` keeps `verdict["limits"]` in the verdict dict, but no render path in `decision.py` / `decision_midturn.py` prints it — the reading's LIMITS line comes only from `decision_extract.parse`'s `answers.action.limits` (grep: only `decision.py:4045/4049`, `decision_extract.py:538/540/546/688` touch `limits`). The M03-04G §6 gap ("constant none") is closed on the reading path; the verdict-side carry is ledger-only.
- N2: `test_m03_04h_limits_producer.py` pins 5 cases; no pin asserts `validate_verdict` whitespace normalisation or the `{value:…}` wrapper (probe covered both; behaviour present).

## 7. Verdict

**PASS** at `82a61e357104732ad855bc5faef0c5eed059e187`. Strictness preserved (unknown key malformed; no-limits validates; non-string/blank ignored; limits not required); cap 120 holds in both `decision.validate_verdict` and `decision_extract.parse`; no kernel/schema change and `REQUIRED_BY_LANE` unchanged; end-to-end `parse → render` carries model text into `▌**LIMITS** <text>` and missing renders `none`; 13 passed on new + neighbouring pins; broad selection 6 failed / 108 passed is 6 base-identical env/baseline reds (one pinned `:68`); wider consumers 3 failed / 95 passed are 3 base-identical pinned reds; structure / gen_config / docs_drift green. M03-05 exit measure may start. Open notes N1 (verdict-side limits is ledger-only), N2 (two probe-only behaviours unpinned).
