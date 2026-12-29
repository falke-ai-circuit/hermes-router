VERDICT PASS /opt/data/tmp/router/m03_13/hermes_router/M03_13F_REVIEW.md 2b6146f2c3e2804ed52c685a4e2a4ebe856454db tests/emit_schema 71 passed; selection 4 failed / 116 passed

# M03-13F — gate M03-13 at 2b6146f (two live ok=0 lane_block_schema classes)

```
unit                : M03-13F — gate M03-13
reviewed_by         : reviewer
verdict             : PASS
verdict_sha_of_head : 2b6146f2c3e2804ed52c685a4e2a4ebe856454db
worktree            : /opt/data/tmp/router/m03_13/hermes_router (detached 2b6146f, clean)
base                : 3973cc65793546acf2cb7c748e76341fbf08646e (archive tree, same package layout)
diff 3973cc6..2b6146f : 6 files, +80/-33 — gate/orchestration.py (31), kernel/schema/fields.py (31), 4 test files
origin/remove-swap == 2b6146f2c3e2804ed52c685a4e2a4ebe856454db (git ls-remote checked)
SHAPE reuse kernel/schema/fields.py:compose
```

## 1. Both ok=0 classes re-derived on the committed tree (base vs head)

Shape A — lane=uncensored, seam=post, trigger=post (probe = the real `on_transform_llm_output` post-turn hook
via the M03-13 test fixture; A_ROW is the `lane_block_schema` row, key-sorted):

```
BASE {"call_ordinal": 0, "fields": 2, "lane": "uncensored", "len": 175, "ok": 0, "seam": "post",
      "sha8": "86bf7364", "trigger": "post", "turn_id": 1}
HEAD {"call_ordinal": 0, "fields": 2, "lane": "uncensored", "len": 203, "ok": 1,
      "schema": "EMIT-ENVELOPE/2", "seam": "post", "session": "mxe1-unc-probe",
      "sha8": "bfce8c70", "trigger": "post", "turn_id": 1}
HEAD violations: []   (base emitted required_missing:BODY)
```

Shape B — lane=frontier, seam=llm_execution, trigger=orientation (probe = the real `on_llm_execution` hook,
prose-only answer, same shape as the 4 live `fields=1` rows):

```
BASE {"call_ordinal": 1, "fields": 1, "lane": "frontier", "len": 116, "ok": 0,
      "schema": "EMIT-ENVELOPE/2", "seam": "llm_execution", "sha8": "b2b1b814",
      "trigger": "orientation", "turn_id": 8}
BASE violations: [required_missing:TAKE, required_missing:LIMITS]
HEAD {"call_ordinal": 1, "fields": 2, "lane": "frontier", "len": 148, "ok": 1,
      "schema": "EMIT-ENVELOPE/2", "seam": "llm_execution", "sha8": "5b93e48c",
      "trigger": "orientation", "turn_id": 8}
HEAD violations: []
```

No shape in either class is still ok=0. Head sha8s differ from the live M03-05R rows because the fixture
session/content differs; the construction path is the same and the base probe reproduces ok=0 with the same
`required_missing` labels.

## 2. Requiredness ruling (explicit)

- `git diff 3973cc6 2b6146f -- kernel/schema/declarations.py` → empty. `REQUIRED_BY_LANE` equal:
  pre_render/uncensored `(LIMITS,BODY)`, decision/midturn `(TAKE,DECISION.GOAL,DECISION.TASK)`,
  frontier/audit `(TAKE,LIMITS)`. `check()` untouched; no required field removed or relaxed.
- `check()` still fires on the bytes that used to ship: uncensored block with no marker →
  `(2, ['required_missing:BODY'])`; raw frontier `BODY`-only → `(0, ['required_missing:TAKE','required_missing:LIMITS'])`;
  frontier with `TAKE none` only → `(1, ['required_missing:LIMITS'])`.
- BODY marker (Shape A): EMIT-SCHEMA-2 §4.1 (`specs/EMIT-SCHEMA-2.md:163`) — "`BODY` requiredness … tested on
  the body section — the `▌**BODY**` marker / non-empty body text — never on parse_fields pairs … a pair test
  would fire `required_missing:BODY` on every pre_render block and make E1's `ok=1` unreachable."
  **Spec supports the marker**; the producer (`gate/orchestration.py:2172-2185`) now emits it. Not a weakening:
  BODY remains required and a marker-less, body-less block still returns ok=0 (probed above).
- TAKE/LIMITS `none` (Shape B): §4.1 `:162` "`required: yes` with nothing to say is the value `none`, never an
  absent line (R4 in field form)"; §4.5 `:209` "`required:true` fields MUST be present with a value (`none`
  allowed)". **Spec supports the value**; `compose()` writes it for the frontier lane only (audit, which has the
  same required pair, is not touched).
- Ruling on "requiredness weakening that hides the defect": **NOT a weakening.** Both changes leave the
  requirement and the validator intact and repair the producer bytes; the pre-fix bytes still fail check().
  Side effect named (non-blocking): because `compose()` now supplies TAKE/LIMITS for every frontier block,
  `required_missing:TAKE/LIMITS` can no longer fire on a composed frontier block (raw bytes only), so the
  "frontier answered prose, not fields" compliance signal is gone from `emit_schema_violation`. That is the
  spec's R4 fail-elegant outcome (the block is compliant with `none`); if the compliance signal is wanted, it
  belongs in a later unit, not this gate.

## 3. Block ships (V5) and compose idempotence — ran

- Rows exist at both base and head with the block captured (`MXE_UNC_POST_CAPTURE` sha8 == row sha8, `capped=0`,
  `MXE_UNC_POST_SHA8_MATCH True`); no drop path in the diff; `ca.peek_verdict` unchanged.
- Idempotence, exact probes:
  - uncensored post block: `compose(compose(pe)) == compose(pe)` True; token count 1; header lines 1;
    BODY markers 1; `check("uncensored", …)` → `(2, [])`; with two stash body lines appended, idem True,
    both lines kept, `(2, [])`.
  - frontier prose-only: idem True, `(2, [])`; multi-line prose with blank line + bullet: idem True, `(2, [])`,
    one `▌**BODY**` marker, continuation verbatim.
  - First compose normalises field order (LIMITS before ASSIMILATION) — pre-existing, documented in
    `tests/delivery/test_m01b15_post_enrich.py:197-203`; `compose∘compose = compose` holds.
  - `A_idem` on the raw pe_block is false for the first application (ordering only), true thereafter.

## 4. Suites, pins, the 4 reds

- `pytest tests/emit_schema -q` → **71 passed in 47.52s**.
- Selection (6 paths: emit_schema, v6345, m113, m01b15, v63413, m01b27):
  - head 2b6146f → **4 failed, 116 passed in 70.61s**
  - base 3973cc6 → **5 failed, 115 passed in 83.98s**
  - the 5th base red `test_v6345_frontier_schema.py::test_g3b_prose_answer_is_wrapped_as_one_body_field`
    passes at head (intended flip).
- The 4 remaining reds fail identically at base (same test ids, same assertion sites) — pre-existing pin drift
  from M03-05E (`fc07ace`) token stamping, not defects of M03-13:
  1. `test_v6345_frontier_schema.py::test_g3b_other_lanes_are_not_wrapped` :194 — `compose("decision", prose)`
     now returns `[EMIT-ENVELOPE/2]\nprose` (base: same).
  2. `test_m113_unified_emit.py::test_d5_uncensored_take_comes_from_the_header_status` :327 — line 1 is
     `[EMIT-ENVELOPE/2]`, not `### HERMES-ROUTER RENDER/1` (base: same).
  3. `test_m01b15_post_enrich.py::test_blocks_kwarg_no_regression` :425 — row sha8 vs composed-block sha8
     (head `cee84ffc` vs `bf941c8a`; base `d4c13b76` vs `bf941c8a`) (base: same assertion).
  4. `test_m01b27_audit_post.py::test_audit_verdict_phases_unchanged` :248 — expects bare audit block; got
     `[EMIT-ENVELOPE/2]` + TAKE/LIMITS/BODY (base: same).
  **Disposition: pre-existing, out of scope of the two classes; needs its own pin-update unit.**
- Child artefact count correction: `M03_13_FIX.md` says base "5 failed, 55 passed"; measured base is
  **5 failed, 115 passed** (head 4/116; 120 collected both sides). Substance unchanged; the 55 is a citation
  error, recorded not blocking.
- Pins updated by this unit are stricter, not weaker: `test_e1` now asserts `schema=EMIT-ENVELOPE/2`, `ok=1`,
  no violations; `test_m3` asserts `ok=1` + no violations; `test_g3b_prose…` asserts `check()==(≥2,[])`,
  token, `▌**BODY**\n<PROSE>` and idempotence; `g3a` assertion moved from `fields_dict BODY` to marker presence
  per §4.1 R2.

## 5. Diff scope — what changed, what was ruled unchanged

- Touched: `gate/orchestration.py` post-turn `_pe_block` (stamp_header_token + `▌**BODY**` marker);
  `kernel/schema/fields.py::compose` (frontier G3b wrap → marker + verbatim body lines with `wrapped` flag;
  frontier TAKE/LIMITS `none` fill; `saw_body_marker` preserves an explicit empty BODY marker on any lane);
  4 test files.
- Unchanged: `kernel/schema/declarations.py` (0 diff), `check()`/`parse_fields`/`declared_labels`, audit lane
  (no TAKE/LIMITS fill; its required pair and header handling untouched), decision/midturn/pre_render
  requiredness, uncensored `_unc_status` TAKE fill, RENDER/1 and decision header stamping, seam wiring and
  capture. `tests/emit_schema` 71/71 and the selection delta (only the intended test flip) show no other
  lane/seam behaviour moved.

## 6. Notes (non-blocking)

- N1: `M03_13_FIX.md` base-suite pass count is 55; measured 115. Correct the number if the artefact is reissued.
- N2: frontier requiredness now tautologically satisfied post-compose (see §2 ruling) — signal change, spec-legal.
- N3: `compose()` preserves an explicit empty `▌**BODY**` marker on all lanes (not only uncensored) — this is
  the §4.1 R2 rule applied where the marker is present; blocks with no marker and no body text still fail.

## 7. Verdict

**PASS** at `2b6146f2c3e2804ed52c685a4e2a4ebe856454db`. Both live ok=0 classes re-derived: uncensored post block
`fields=2 ok=1 schema=EMIT-ENVELOPE/2 errs=[]` (base ok=0), frontier prose-only row `fields=2 ok=1
schema=EMIT-ENVELOPE/2 errs=[]` (base fields=1 ok=0, required_missing TAKE+LIMITS); no shape in either class left
ok=0; requiredness intact per `REQUIRED_BY_LANE` and `check()` probes — the BODY marker is §4.1 R2 and the
TAKE/LIMITS `none` is §4.1/§4.5 field form, not a weakening; compose idempotent (token 1, header 1, BODY marker 1,
continuations kept); tests/emit_schema 71 passed; selection 116 passed / 4 failed with all 4 identical at base
3973cc6 (pre-existing M03-05E pin drift, separate pin-update unit); diff scope limited to the two files + tests.
M03-13G deploy 6.35.2 may start.
