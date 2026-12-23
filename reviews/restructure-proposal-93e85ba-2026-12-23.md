VERDICT FAIL docs/RESTRUCTURE-PROPOSAL.md 93e85ba suite: not run (document review)

# Round-5 review — hermes_router restructure proposal (r5)

Repo: `/opt/data/tmp/m59/swap/hermes_router`, branch `remove-swap`, HEAD `93e85ba`,
parent `21c312b` (r4). Artefact reviewed: `docs/RESTRUCTURE-PROPOSAL.md`, 628 lines,
54,750 B, sha256 `4684027e…031c`. Base for all measurements: `2edc30d`.

Method: read r5 end to end; `git diff 21c312b..HEAD -- docs/RESTRUCTURE-PROPOSAL.md`
to isolate every r5 edit (92 changed lines, docs only — no code delta); re-measured
the base tree from git (`147` package `.py` files, `11` `__init__`, `136` non-init,
`84,309` LOC); recomputed every destination set; re-grepped the caller set of
`persona_card` / `instinct_frame`; parsed every table row for cell count; checked
every §2.4 target against the §2.2 tree and Appendix A; read `scripts/ci.sh`,
`scripts/gate.sh`, `.github/workflows/ci.yml`. No suite run.

SHAPE none — document review; r5 adds no code.

## Closure of the nine round-4 findings

| r4 F | r5 claim | Status | Evidence |
|---|---|---|---|
| 1 blocking — illegal lane→lane edges | `persona_card`/`instinct_frame` → `kernel/contracts/`; callers listed | PARTIAL | Destinations and reasoning are right; no illegal edge remains. But Appendix A l.620 still routes `instinct_frame.py` to `lanes/uncensored/` (contradiction, N1) and the caller list is incomplete (N6). |
| 2 — D9 numbers, pipe escapes | counted at base; pipes escaped in D9/D14 | CLOSED | D9 (l.128) and D14 (l.133) each have 4 unescaped pipes → 3 cells, matching the 3-col header. 43 `docs/*.md`, 7,635 lines at `2edc30d` confirmed. |
| 3 — §1.2 dev count | "**25** … none are package modules" | CLOSED (nit N4) | l.57-60; no "stay where they are" left. |
| 4 — scripts split | shells stay, 11 `*.py` move at S2, tree lines | PARTIAL | Tree l.268-275 and S2 l.507 say it; but `ci.sh`/`gate.sh` call the moved paths and §4 l.523 still writes `scripts/baseline_check.py` (N3). |
| 5 — mypy out of pre-commit | ruff-only pre-commit; mypy in ci.sh, empty list at S0; load-bearing at S2 | CLOSED (label nit N8) | Tree l.219, §2.8 row l.470, S0 l.505. |
| 6 — six more destinations + coverage claim | six named + eight further; "every one of the 136 has a stated destination" | PARTIAL | All 14 destinations exist in the tree. Claim is false: 2 modules have no destination (N2). |
| 7 — E-table order | E14 then E15 | CLOSED | l.189-203 strictly E1…E15; E14 cited at l.380 and l.512, E15 at l.311 — all resolve. |
| 8 — S5 closes E8/E10/E13 | S5 row names all three | CLOSED | l.512. |
| 9 — prompts/ comment | wording fixed | CLOSED | l.259 "data layer; imports nothing but kernel contracts (rule 3)". |

## Findings

### N1 — BLOCKING. Appendix A contradicts §2.4 on `instinct_frame.py`
Appendix A l.620: ``| `instinct_frame.py` | 235 | `lanes/uncensored/instinct_frame.py` (imports `persona_card`, so it cannot sit in the data-only `prompts/`) | S2 |``
§2.4 l.349-350 and the tree l.240 say `kernel/contracts/instinct_frame.py`. The
Appendix row was not updated by r5 (not in the 21c312b..HEAD diff), so the move
ledger has two mutually exclusive destinations for the same module — and the
Appendix one re-creates the lane→lane edges r5 exists to remove (`decision.py:2311`,
`reflex_lane.py:37`).
Fix: Appendix A l.620 destination → `kernel/contracts/instinct_frame.py`, rationale
→ "imports `persona_card` + `sqlite3`; called from lanes + pipeline".

### N2 — BLOCKING. Coverage claim is false: two modules have no destination
§2.4 l.337-339: "with these and Appendix A, every one of the 136 non-`__init__`
modules has a stated destination". Independent check against `2edc30d` leaves two
modules named nowhere in §2.4, Appendix A, or the tree (both appear only in the
§1.2 cluster table):
- `core/decisions.py` (452 LOC) — no target; the tree has no `decisions.py`
  under `kernel/state/` either. Caller-relevant: `decisions.py` is a top-level
  package module, not a `core/` subpackage file (see N7 class).
- `core/delivery_integrity.py` (655 LOC) — E3 only moves its constant; the module
  itself is never given a home (`pipeline/integrity.py` exists but the doc does not
  state that it takes this file).

The stated check ("`tools/gen_module_map.py` at S2 would fail") does not rescue the
sentence: the doc asserts coverage now, and S2 would abort on these two.
Fix: assign both in §2.4 and add tree lines (e.g. `core/decisions.py` →
`kernel/state/decisions.py` or folded into `ledger.py`; `core/delivery_integrity.py`
→ `pipeline/integrity.py`, stated explicitly).

### N3 — BLOCKING. The scripts move breaks the two shell wrappers that stay
S2 (l.507) moves the 11 `scripts/*.py` to `tools/` and keeps `scripts/{ci.sh,gate.sh,install.sh}`.
The wrappers invoke those files by literal path:
- `scripts/gate.sh:85` → `"$ROOT/scripts/gate_classify.py"`
- `scripts/ci.sh:24` → `python3 scripts/swallow_audit.py`
- `scripts/ci.sh:34` → `python3 scripts/docs_drift_check.py`
- `scripts/gate.sh` header + `--status` path also names `scripts/baseline_check.py`

Neither the S2 deliverable, nor the S2 gate, nor §2.8/§3 says the wrappers' internal
paths are rewritten, and the S2 gate has no check that `bash scripts/ci.sh` still
runs. As specified, the move leaves CI and the gate runner pointing at vacated
paths. §4 l.523 also still says `scripts/gate.sh → scripts/baseline_check.py`.
(This is the unclosed half of r4 F4: the doc now says the shells stay but not how
they keep working.)
Fix: add to S2 deliverable: "rewrite `scripts/ci.sh`, `scripts/gate.sh` internal
paths to `tools/…`"; add to the S2 gate: "`bash scripts/ci.sh` green post-move";
update §4 l.523 and §5 l.560-561 wording to the post-S2 paths, or state that the
paths are rewritten in the same step.

### N4 — §1.2 dev enumeration double-counts a group (minor)
l.57-60 lists "`tools/`, `tools/detcorpus/`, `benchmarks/`, the 11 `scripts/*.py`…,
and `lane_certify.py`" — `tools/` has no modules outside `tools/detcorpus/` at
`2edc30d` (10 files, all under `tools/detcorpus/`), so a literal sum reads 35, not 25.
Fix: drop the bare `tools/` (or write `tools/detcorpus/` only).

### N5 — Appendix A header wording still says `scripts/` is absorbed (minor)
l.595-596: "`scripts/` is absorbed into `tools/` at S2 (11 files)". Contradicts
"shells stay". Fix: "the 11 `scripts/*.py` move to `tools/` at S2 (3 shell entry
points stay in `scripts/`)".

### N6 — caller list for `persona_card` is incomplete (minor; conclusion still holds)
§2.4 l.351-355 lists `core/canonical.py:132`, `render_payload.py:463`,
`decision.py:2311/2319`, `reflex_lane.py:37`, `anchor_exec.py:2625`,
`completion_audit.py:2642`. Compile-time importers at `2edc30d` also include
`pre_render.py:1245`, `pre_render.py:1311`, `completion_audit.py:2671`,
`method_card.py:42`, `refusal_doctrine.py:68`, `instinct_frame.py:116/126`,
`__init__.py:25`. Verified destinations: all legal (uncensored/frontier/decision →
kernel, kernel → kernel, root → kernel); no illegal edge remains. The "five caller
edges" phrasing undercounts (six sites, eight modules) — fix the count and add
`pre_render.py:1245/1311` so the S2 ledger carries them.

### N7 — §2.4 prefixes two root modules with `core/` (minor)
l.297: `core/{state,canonical,session_lease,usage_ledger,routing_caps,render_inbox}`.
At `2edc30d`, `session_lease.py` and `render_inbox.py` are root-level modules
(`ls-tree` confirms no `core/session_lease.py`). Fix: split the sentence —
`core/{state,canonical,usage_ledger,routing_caps}` plus root `session_lease.py`,
`render_inbox.py`.

### N8 — §2.8 row label still says "pre-commit hooks (ruff + mypy)" (nit)
l.470 label vs cell "`.pre-commit-config.yaml` (ruff only)". Fix label to
"pre-commit (ruff) + CI mypy".

### N9 — pre-existing: milestone table rows render one column short (observation)
Rows 505-513 of the milestone table (header l.503) carry 4 pipes → 3 cells against
a 4-column header, so "step" and "deliverable" render merged; the gate and abort
columns are intact. Present in r4 and earlier — not an r5 regression, not a blocker.

## Verified correct in r5 (no finding)

- Import claims: `persona_card` imports repo-side only `config_access` +
  `hermes_constants` (l.171/710/820; 57/949) plus stdlib; `instinct_frame` imports
  `persona_card` + `sqlite3` only. `method_card` also imports `router`,
  `refusal_doctrine` also imports `semantic_classifier` — both stay in
  `lanes/uncensored` as stated, and lane→kernel is legal.
- All 14 new destinations appear in the §2.2 tree (kernel/contracts `persona_card.py`,
  `instinct_frame.py`; kernel/state `suggestions.py`, `session_store.py`;
  kernel/config `endpoint_authority.py`, `provider_derivation.py`;
  pipeline/emit `kinds.py`, `render_payload.py`; pipeline/detect `flinch_reason.py`,
  `deferred.py`; pipeline/echo.py; surfaces/commands diag/runtime; lanes/frontier
  `mindset.py`).
- Numbers: 147 package `.py` / 11 `__init__` / 136 non-init / 84,309 LOC at
  `2edc30d`; Appendix A 17 package rows sum 7,241; dev 25 = 1,247+2,124+1,427+62 =
  4,860; 7,241+4,860 = 12,101 = 14.35% of 84,309; 19 files ≥1,000 LOC = 42,984 =
  51.0% (recomputed); baseline 40 required + 7 optional untouched.
- Unnamed set = 42 = 25 dev + 17 Appendix rows, consistent with the Appendix list.
- No reversal from r4 beyond N1: E15 reason tokens → `kernel/contracts/decision.py`
  intact; four classifier entry points intact; D5 non-merge intact; S3b, S4a/S4b,
  S4b `debug_banner` retirement intact; D3's `render_decision_banner` note preserved.

## Conditions

All three blocking findings are text edits in the doc (no new analysis needed):
1. N1 Appendix A l.620 `instinct_frame` row → `kernel/contracts/`.
2. N2 give `core/decisions.py` and `core/delivery_integrity.py` destinations + tree
   lines (or correct the coverage sentence and say where they go).
3. N3 state and gate the shell-path rewrite in S2; fix §4 l.523.
N4-N8 are one-line cleanups; do them in the same commit.

## Verdict

FAIL. Three of the nine r4 findings are closed cleanly (2, 3, 5, 7, 8, 9), two are
closed with minor residue (4, 6), one is a contradiction (1). The two hard blockers
are N1 (two destinations for `instinct_frame`) and N2 (the r5 coverage claim is
false by two modules); N3 means S2 as written would break `scripts/ci.sh` and
`scripts/gate.sh`. Do not cut `restructure/v7` or start S0 until the three text
fixes land; re-review is a single-line check per finding.
