# M03-04G — gate the M03-P prompt change (TAKE on RENDER/1, LIMITS on the decision reading)

```
unit            : M03-04G — gate M03-P prompt change
reviewed_by     : reviewer
verdict         : PASS
verdict_sha_of_head: 20110f336fb992a43f1fd2606042d474078ffb7c
spec sha256     : 8781b0b1f56be73f22a84e1c4f65095afafb481970cddd3bbb1ad6ca677055f7 (unchanged)
worktree        : /opt/data/tmp/router/m03_04g/hermes_router (detached 20110f33, clean); base /opt/data/tmp/router/m03_04g/base (detached 5cd6cc37)
diff 5cd6cc37..20110f33: 8 files, +82/-11 (unc_template.py 4, decision_extract.py 11, 6 test files)
```

## 1. Prompt bytes and no schema change — PASS

- `unc_template.py`: `_BLOCK` gains `▌**TAKE** ≤240 chars — the lane's one-line verdict / synthesis.` after READ; `FIELDS = ("READ", "TAKE", "SHADOW", "LEVERAGE", "ASSIMILATION", "LIMITS", "DIALS")`. Cap 240 and the hint text are spec §4.1:151 (`TAKE | 240 | … | the lane's one-line verdict / synthesis`); prompt order READ → TAKE → SHADOW → LEVERAGE → ASSIMILATION → LIMITS → DIALS (test_m95 asserts the order).
- `decision_extract.py`: `LIMITS_CHARS = 120`; `render()` adds `("LIMITS", trim_value(parsed.get("limits"), LIMITS_CHARS) or GOAL_NONE)` after TAKE, before DIALS; default `limit` 800 → 820. Cap 120 = spec §4.1:153.
- No schema change: `git diff --name-only 5cd6cc37..20110f33 -- kernel/` → empty (kernel/schema untouched). Probe: `REQUIRED_BY_LANE["uncensored"] == ('LIMITS','BODY')`, `"TAKE" in REQUIRED_BY_LANE["uncensored"]` → False; `REQUIRED_BY_LANE["decision"] == ('TAKE','DECISION.GOAL','DECISION.TASK')`. `check("pre_render", block_without_TAKE)` → `(5, [])` at both base and head; `check("pre_render", block_with_TAKE)` → `(6, [])`.

## 2. Eval re-run (probe_eval.py; same script, base_pkg vs head, printed __file__ guard)

| metric | base 5cd6cc37 | head 20110f33 |
|---|---|---|
| `unc_template.block()` len (sha8) | 1124 (`bf2a9c98`) | 1188 (`1ea9a944`) |
| TAKE in RENDER/1 prompt | False | True |
| LIMITS in RENDER/1 prompt | True | True |
| `unc_template.FIELDS` | 6 labels, no TAKE | 7 labels, TAKE at index 1 |
| `dx.render(PARSED, anchor={})` len (sha8) | 747 (`4c8e68bd`) | 764 (`4dd4eb3d`) |
| decision LIMITS field present | False | True (`▌**LIMITS** none`) |
| `check("decision", block)` | `(9, [])` → ok=1 | `(10, [])` → ok=1 |
| `check("pre_render", RENDER no TAKE)` | `(5, [])` | `(5, [])` |
| `check("uncensored", RENDER no TAKE)` | `(5, [])` | `(5, [])` |
| `check("frontier", …)` | `(2, [])` | `(2, [])` |
| `check("audit", …)` | `(3, [])` | `(3, [])` |
| ok=0 blocks in these samples | 0 | 0 |

The decision `(9,1) → (10,1)` delta is exactly the new `▌**LIMITS**` line (diff of the two rendered blocks shows one added line, nothing else); the requiredness table is byte-identical (kernel untouched), so it is NOT a requiredness shift. No lane lost `ok=1`; drop count 0 → 0. Child's decision length (817→834) is a different fixture (with GOAL/TASK payload); delta is the same +17-char line; my measurement is the one quoted.

## 3. Pins moved — none weakened

| file | change | verdict |
|---|---|---|
| `tests/delivery/test_m92_unc_template.py` | WELL_FORMED gains a TAKE line; label-order list gains `▌**TAKE**`; new assert `out["fields"]["TAKE"] == …` | tightened |
| `tests/delivery/test_m95_render_template.py` | RENDER fixture gains TAKE; order list gains TAKE; `FIELDS` tuple gains TAKE; `set(out["fields"])` gains TAKE | tightened |
| `tests/delivery/test_m107_compact_emit.py` | COMPACT_SAMPLE gains TAKE; shape label loop gains TAKE; `len(text) <= 1300` kept (measured 1188) | tightened, cap still pinned |
| `tests/delivery/test_m01b15_post_enrich.py` | `FIELDS` tuple gains TAKE; parse sample gains `▌**TAKE**` before `**EXPLOIT**` | tightened |
| `tests/delivery/test_m03_04_render_take.py` (new) | TAKE in prompt with `≤240 chars`; TAKE declared on uncensored; TAKE NOT in `REQUIRED_BY_LANE["uncensored"]`; `check("pre_render", block)` `(5, [])` without TAKE, `(6, [])` with; parses TAKE value | new pin |
| `tests/decision_lane/test_m03_04_decision_limits.py` (new) | LIMITS always present `none`, `len ≤ LIMITS_CHARS == 120`, 200-char input trimmed to 120 ending `…`, `check("decision", block)[1] == []` | new pin |

Six files run: `45 passed in 20.45s`.

## 4. 800 → 820 — what it buys (measured)

`dx.render(PARSED, basis="x"*N, anchor={})` at base vs head:

| basis len | base len / register kept | head len / register kept |
|---:|---|---|
| 88 | 797 / True | 814 / True |
| 92 | 783 / **False** | 818 / **True** |
| 96 | 787 / False | 804 / False |

The +17-char LIMITS line pushes a reading whose pre-change block was 784–803 past the old 800 default, shedding the audit-furniture `register: board` line first; 820 keeps the register line for the added band (818 ≤ 820 with register intact, base equivalent loses it). r71 frame contract (`tests/decision_lane/test_r71_frame_contract.py`, asserts `register: board` in block and the header/marker/tail) passes in the full run. Compact-emit cap `len(text) <= 1300` still asserted and met (1188).

## 5. Suites at head (all run by me)

- moved + new pin files (6): `45 passed in 20.45s`
- `tests/emit_schema`: `68 passed in 46.76s`
- `tests/decision_lane` full: **`75 failed, 646 passed, 1 xfailed, 1 warning in 729.29s`** (722 collected)
  - 38 of the 75 are in `tests/baseline_failures.txt` (pinned reds)
  - 37 unpinned; re-ran the same 37 at base 5cd6cc37 → `37 failed in 66.74s`, same id set (`same set True`) → pre-existing, none introduced by M03-P
- `tools/structure_check.py`: `148 production modules, 151 map rows, 3 deleted, 0 unmapped`; `at_target 36/151 (23.8%)`; `r8 25/137 (18.2%) — floor 25`; OK
- `scripts/gen_config.py --check`: `in sync: 232 keys (section 'hermes_router')`
- `tools/docs_drift_check.py`: OK; `--anchors`: 27 resolve; `--frozen`: OK

## 6. Note (non-blocking) — LIMITS on the decision reading is constant `none` in every production path

`grep "limits"` over production `.py` finds only `decision_extract.py:676`; nothing sets `parsed["limits"]`. The decision model's answer schema is strict (`decision.py:3936` `allowed = {"choice","confidence","alternatives","mindset","probabilities","weights"}`; unknown keys → `REASON_MALFORMED`) and the question text (`decision.py:3282-3295`) asks for no `limits`. So `render()` emits `▌**LIMITS** none` unless a caller passes an anchor/parsed carrying it; the field is present with the right cap but cannot carry content from the model today. Recorded for M03-05 (live measure) / any follow-up prompt item; not a blocking item under §4.1:157-164 (which only commissions the prompt line).

## 7. Verdict

**PASS** at `20110f336fb992a43f1fd2606042d474078ffb7c`. TAKE on RENDER/1 (cap 240, prompt + FIELDS + parse), LIMITS on the decision reading (cap 120); no kernel/schema change, requiredness unchanged (uncensored stays LIMITS+BODY); eval deltas are the two new lines only; 0 drops, no lane lost ok=1; six pin files tightened, none weakened; 820 keeps `register: board` for the 801–820 band; tests/decision_lane 75 failed / 646 passed = 38 pinned + 37 reproducing identically at base; tests/emit_schema 68 passed; structure 148/151; gen_config 232; docs_drift OK / 27 anchors / frozen OK. M03-05 may start. Open note: decision LIMITS renders `none` from every production producer (parsed never carries `limits`, strict answer schema rejects it).
