VERDICT FAIL docs/RESTRUCTURE-PROPOSAL.md 42be04e suite: not run (document review only; docs-only commit)

Review round 3 — `docs/RESTRUCTURE-PROPOSAL.md` rev r3 (570 lines, 48,506 B, sha256 `a3d6ffa…`).
Repo `/opt/data/tmp/m59/swap/hermes_router`, branch `remove-swap`, HEAD `42be04e`; base `2edc30d` (code `f50dee8`, 6.32.0).
Round-2 review: `reviews/restructure-proposal-c7af520-2026-12-22.md` (FAIL, N1–N11).
Method: read the proposal end to end; re-measured every load-bearing count at HEAD; traced every Appendix A destination into §2.1/§2.2/§2.4/the E-table; checked the three dev-import facts and the two new edges by AST and `grep`. No suite run. No code delta between base and HEAD (`git diff --stat 2edc30d 42be04e` → only the proposal and the round-2 review).
`SHAPE none` — document review, no code unit.

Evidence (all re-run at `42be04e`):
- `read_baseline('tests/baseline_failures.txt')` → **40 required, 7 optional, 0 errors** (47).
- name-set scan of the §1.2 cluster table over 136 non-`__init__` modules → **94 named, 42 unnamed**, unnamed LOC **12,101** (14.36% of 84,309).
- `ls docs/*.md | wc -l` → 43; `cat docs/*.md | wc -l` → **7,903** (splitlines 7,904).
- `ls *REVIEW*.md | wc -l` → **7**; `ls -d reviews/*/ | wc -l` → 39; `CHANGELOG_R12*` = 2 plus `CHANGELOG_R13.md`.
- `git diff --stat c7af520 42be04e -- docs/RESTRUCTURE-PROPOSAL.md` → 122 insertions, 50 deletions (net **+72**).
- `.pre-commit-config.yaml`, `mypy.ini`, `tools/` absent at HEAD; `scripts/ci.sh` runs ruff, pytest, swallow_audit, lint-imports, docs-drift only.
- `grep -n` for `persona_card|method_card|refusal_doctrine|decision_extract|decision_head|decision_log` in the proposal → only the cluster table lines 69/71.

---

## N1–N11 disposition (r3 claim → line → measured)

| N | r3 claim line(s) | disposition |
|---|---|---|
| N1 | rule 3 l.147–159; E-table l.186–199; §2.8 l.408; S5 l.455 | **PARTIAL** — rule 3, §2.1 and §2.8 are direct-edge/`forbidden` now, but **S5's deliverable still requires the `layers` contract** (F1). S5 precondition also names E9 instead of the E14 artefact (F2); boundary count wrong (F3). |
| N2 | D10 l.126; §4 l.466–471 | CLOSED — 40+7=47 confirmed; 21/9/12 header called stale; rule "net required-red may not grow" stated. |
| N3 | S0 l.448 | CLOSED — `PATH_RE` rewrite and negative control both in the S0 deliverable and gate. |
| N4 | E4 l.189; rule 7 l.169–173; §2.7 l.399; S2 l.450 | CLOSED — both sites verified (`core/turn_provenance.py:322`, `api/router_tools.py:498`), allowlist + shadowing note + AST pin present. |
| N5 | l.54–57; Appendix A l.531–570 | CLOSED numerically (94/42/12,101 reproduced; all 42 listed) but Appendix A carries classification and destination defects (F7–F12). |
| N6 | E9–E14 l.194–199 | CLOSED at import-row level (`passes` E10, `frames` E12); E14 remains a deferred signed artefact (accepted in round 2 as an attach-to-S5-spec condition). New edge found (F11). |
| N7 | §2.8 l.406–415; S0 l.448; S2 l.450 | **PARTIAL** — pre-commit/mypy mechanism is not built by any step or gate (F4); tests-mirror row misattributes the S6 name-diff (F5). |
| N8 | §3 l.423–433 | CLOSED — external-visible criterion (emitted bytes or importable paths) and rc1 at S4b close justified by `debug_banner` retirement. |
| N9 | S3b l.452 | CLOSED — corpus, port fixtures, stub loader, determinism gate all present. Gate lists 5 of 7 quantities (F13). |
| N10 | E8 l.193; §2.7 l.393 | CLOSED — composition root path and "no new manifest key" stated; the manifest pin does not carry it (F14). |
| N11 | l.41–50; D9 l.125; S4b l.454 | **PARTIAL** — one-convention numbers, four entry-point labels and "27 files" fixed; **D9's two counts are still stale** (F6). |

---

## Findings

1. **[N1, blocking] §3 S5 deliverable (l.455) still orders the impossible `layers` contract.** Deliverable text: "import-linter `layers` contract live with `allow_indirect_imports = False`". Rule 3 (l.151–155) and the S5 gate in the same row say the opposite: `forbidden` contracts only, `layers` cannot express the ladder and is recorded unreachable (11/45 routes). A coder reading the deliverable builds the contract that round 2 proved is not enforceable. Fix: delete that clause from the S5 deliverable; the deliverable should read "the four per-boundary `forbidden` contracts live; the transitive-route report is informational (D13)".

2. **[N1] S5 precondition names the wrong closed edge (l.455).** "E8 + E9 closed (edge-by-edge spec is a precondition)" — E9 is a router_core import closed at S3 by E5 (l.194); the S5 spec precondition named in §2.4 (l.322–323) and E14 (l.199) is the **per-function destination table signed by the architect**. Fix: replace "E9" with "the E14 per-function destination table", and say where that artefact is committed (e.g. under `docs/adr/` or the S5 spec path) so "signed before S5" is checkable.

3. **[N1] Boundary count is wrong in §2.8 row 1 (l.408).** "S2 (5 boundaries), S5 (harness↔surfaces)" against a five-layer ladder (kernel ← pipeline ← lanes ← harness ← surfaces) gives **four** boundaries total; S5 owns one of them, so S2 can own at most three (kernel↔pipeline, pipeline↔lanes, lanes↔harness). Five plus one double-counts and leaves one undefined. Fix: name the four boundaries explicitly and assign each to exactly one step.

4. **[N7, blocking] §2.8 pre-commit row (l.413) names a mechanism no step builds.** Mechanism "`pre-commit run` inside `scripts/ci.sh`", step S0. S0's deliverable (l.448) adds `.pre-commit-config.yaml` + `mypy.ini` but no step edits `scripts/ci.sh`; S0's gate runs only docs-drift and module-map regen. At HEAD `scripts/ci.sh` (verified) has no pre-commit and no mypy step, and neither config file exists. `mypy.ini` also cannot select "new modules only" by itself — that needs an explicit target list. Fix: add to S0's deliverable "`scripts/ci.sh` gains `pre-commit run --all-files` and `mypy <pinned new-module list>`" and put both invocations in the S0 gate line.

5. **[N7] §2.8 tests-mirror row (l.409) attributes the S6 gate a check S6 does not have.** "S6 gate = full-suite name-diff vs base" — S6's gate (l.456) has no name-diff; the name-diff is S2's gate (l.450). Fix: either retarget the claim to S2 or add the name-diff to S6's gate cell.

6. **[N11] D9 (l.125) carries two counts that do not reproduce at HEAD.** "43 `docs/*.md` (7,832 lines …), …, 8 dated review files at root": measured 43 files / **7,903** lines (`cat docs/*.md | wc -l`; 7,904 splitlines) and **7** root review files (`P28-34…` through `P30-14…`). The 7,832 is the r2 measurement: 7,904 − 7,832 = 72 = r3's own net line delta (`git diff c7af520 42be04e`: +122 −50), because `docs/*.md` includes this proposal. Fix: restate the count as measured at commit (7,903, or 7,334 excluding the proposal) and "7 dated review files at root"; add the measurement command beside the count.

7. **[N5] Appendix A's 24/18 partition contradicts its own row (l.568).** `lane_certify.py` | 62 | `tools/lane_certify.py` "(DARK: no delivery wiring — **a dev instrument**)" is listed under "Package modules (18, 7,303 LOC)" (l.549), while the dev section's premise is that dev instruments live in `tools/`, `scripts/`, `benchmarks/` (l.538; §1.2 l.56). Fix: move it to the dev bucket — 25 dev / 4,860 LOC, 17 package / 7,241 LOC (total and 14.4% unchanged).

8. **[N5] "Dev instruments — stay where they are" contradicts the target tree (l.538–547 vs l.253–256).** Appendix A says `scripts/` (11) and `tools/detcorpus/` stay put, but §2.2 has **no `scripts/` directory** and puts `docs_drift_check.py`, `gate_classify.py`, `baseline_check.py` under `tools/` — three of the eleven said to stay; S0 (l.448) also edits `docs_drift_check.py` while the tree has it in `tools/`. Fix: pick one — either the tree gains `scripts/` and `tools/` drops those three, or Appendix A lists a `scripts/ → tools/` move with a step, and S0's path matches.

9. **[N5] Appendix A destinations are missing from the §2.2 tree, and one is claimed to be in it.** Tree l.226–258 has no line for `pipeline/detect/semantic_classifier.py`, `pipeline/detect/intent_classifier.py`, `pipeline/detect/instinct.py`, `pipeline/emit/payload.py`, `kernel/config/aux_endpoint.py`, `kernel/config/budgets.py`, `kernel/contracts/patchpoints.py`, `lanes/frontier/closure.py`, `prompts/instinct_frame.py`; Appendix A l.561 says the last is "already in the §2.2 tree", but `prompts/` (l.245) lists no files. The tree's detect line (l.233–236) lists `semantic.py`, `semantic_judge.py`, `intent_judge.py` — none of `classifier.py` / `semantic_classifier.py` / `intent_classifier.py` that §2.4 (l.288–291) says "stay four modules", and `semantic.py` is the destination of no row. Fix: regenerate the §2.2 tree from §2.4 + Appendix A and drop the unverified parenthetical.

10. **[N5, new] Six "named" modules have no destination anywhere.** Name-set intersection marks 94 modules named, but `persona_card.py` (1,191), `method_card.py` (170), `refusal_doctrine.py` (214), `decision_extract.py` (664), `decision_head.py` (374), `decision_log.py` (58) — 2,671 LOC — appear only in the cluster table (l.69, l.71) and in no §2.4 mapping, E-row, or Appendix A row (Appendix A lists only the 42 unnamed, so these are invisible to the coverage claim). Fix: add a destination row for each (§2.4 uncensored and decision paragraphs), or say explicitly they stay at the root and why.

11. **[N6/E-table, new] A kernel→pipeline edge created by Appendix A's destination is not in the E-table.** `core/turn_provenance.py:74` does `from .delivery_decision import REASON_MAIN_COMPLIED as MAIN_COMPLIED`; Appendix A l.554 confirms `→ kernel/contracts/turn.py` and §2.4 (l.285–287) / E1 (l.186) send `delivery_decision.py` to `pipeline/deliver.py`. After S2 the edge is kernel → pipeline, an illegal direct import under rule 3, and no E-row owns it. Fix: add an E-row — move the reason tokens to `kernel/contracts/decision.py` (already in the tree, l.230) and have `pipeline/deliver.py` re-export them, or keep the token defined in `turn.py`.

12. **[N5/rule 3, new] `prompts/instinct_frame.py` violates the prompts rule.** Rule 3 (l.149–151): `prompts/` "imports nothing but kernel contracts". Appendix A l.561 sends `instinct_frame.py` to `prompts/`, and the module imports `persona_card` at l.116 and l.126 (function-local) — a lanes-layer module. Fix: make the destination `lanes/uncensored/` (a prompt-text producer), or split the text asset from the builder so `prompts/` holds no code that imports a lane.

13. **[N9] S4a's gate lists 5 of the 7 Tier-1 quantities (l.453 vs §4 l.475–479).** The gate names delivered body, EMIT-FIELDS block, banner bytes, `case_id`, render chars and omits the lane-fired event list and `delivered_source`. Fix: write "all seven Tier-1 quantities" or list the seven.

14. **[N10] §2.7's manifest pin does not carry E8's registration path (l.393).** E8's mechanism is "`__init__.py` imports `harness.wiring` then `surfaces`; `surfaces` calls `register_surface` at import; no new manifest key". The pin row (l.393) names only hook names, middleware names, `provides_tools`, `/router` commands. Fix: add to the pin row "importing the package registers the plugin surface with no new manifest key", so the composition-root path is pinned rather than described.

15. **Status line is stale (l.3).** "Status: **proposal v2, not applied.**" while the revision log ends at r3. Fix: v3.

---

## Regression check — did r3 break anything r2 got right?

No reversal found in: the ladder and direct-edge rule text (l.147–159), the §1.1 one-convention numbers (l.41–44, re-measured: 6,645 / 5,342 / 3,959 / 3,077 / 2,723 / 2,436; 19 files ≥1,000 = 42,984 = 51.0%), the four-classifier entry-point labels (l.45–49), the D5 split table, the §2.7 pin table, the 27-files wording (l.454), the 40+7 baseline rule (§4), and E8's composition-root statement (l.193). N1's S5 `layers` clause is not a regression — it was present in r2 and was the surviving defect r3 was asked to delete; it survived in the deliverable while being removed from the rule and the gate.

Verified PASS-parts: N2, N3, N4, N8, N9; N5's numbers; N6's import rows; N10's loader path; the Appendix A aggregate arithmetic (4,798 + 7,303 = 12,101). The blocking residues are F1 (S5 still orders `layers`), F4 (pre-commit/mypy not built), and the destination conflicts F7–F12, which leave Appendix A's "all 42 have a destination" true only for the unnamed set while the mapped set is internally inconsistent and still has six unmapped named modules plus one new kernel→pipeline edge.
