VERDICT FAIL docs/RESTRUCTURE-PROPOSAL.md 21c312b suite: not run (document review only; docs-only commit)

Review round 4 — `docs/RESTRUCTURE-PROPOSAL.md` rev r4 (594 lines, 51,684 B, sha256 `395ed811…`), at HEAD `21c312b` on branch `remove-swap`. The brief states 50,845 B; the file on disk at `21c312b` is 51,684 B, so this review covers the on-disk artefact.
Round-3 review: `reviews/restructure-proposal-42be04e-2026-12-23.md` (FAIL, 15 findings).
Method: read r4 end to end; re-measured every count at `21c312b`; traced all 17 Appendix A destinations into §2.2; re-derived the E-table; grepped the caller set of every module whose destination changed. No suite run. `git diff --stat 42be04e..21c312b` → the proposal and the round-3 review only (no code delta).
`SHAPE none` — document review, no code unit.

Evidence (all re-run at `21c312b`):
- `ls docs/*.md | wc -l` → 43; `cat docs/*.md | wc -l` → **7,927**; excluding the proposal → **7,333**. `ls *REVIEW*.md | wc -l` → **7**; `ls -d reviews/*/ | wc -l` → 39; `ls CHANGELOG_R12* CHANGELOG_R13.md` → R12, R12b, R13.
- Appendix A: 17 package rows sum **7,241**; dev rows 3+11+10+1 = **25**, 1,247+2,124+1,427+62 = **4,860**; 4,860+7,241 = 12,101 = 14.35% of 84,309.
- `read_baseline('tests/baseline_failures.txt')` → required **40**, optional **7**, errors 0.
- Tree: every one of the 17 Appendix A destinations has a line; `detect/` lists `classifier.py semantic_classifier.py semantic_judge.py intent_classifier.py`; no `semantic.py` (none exists at base either); `prompts/` has `frames.py`; all 11 `scripts/*.py` appear under `tools/`.
- Callers of the moved lane modules: `core/canonical.py:132` `from .. import persona_card as _pc`; `render_payload.py:463` `from . import persona_card as _seam`; `decision.py:2311` `from . import instinct_frame as _ifr`; `decision.py:2319`, `reflex_lane.py:37`, `anchor_exec.py:2625`, `completion_audit.py:2642` → `persona_card`; `persona_card.py:171/710/820` → `config_access`.

---

## Disposition of the 15 round-3 findings

| F | r4 claim (line) | disposition |
|---|---|---|
| F1 | S5 l.478: per-boundary `forbidden`, "no `layers` contract" | **CLOSED** — deliverable and gate both say per-boundary `forbidden`; transitive report informational only |
| F2 | S5 l.478: E8 + E13; E14 table at `docs/specs/S5-router-core-split.md`, signed | **CLOSED** — E9 replaced; E14 artefact path is now concrete (see 8 for E10) |
| F3 | §2.8 l.431: "the four boundaries … S2; harness↔surfaces at S5" | **CLOSED** — four names, one step each |
| F4 | S0 l.471 + §2.8 l.436: both invocations, gate runs them, explicit mypy list | **CLOSED as written** — see finding 5: the S0 gate cannot pass as stated |
| F5 | §2.8 l.432: name-diff at S2, mirror at S6 | **CLOSED** |
| F6 | D9 l.126: 43 / 7,903 / 7,334 / 7 root reviews + commands | **PARTIAL** — 43, 7, 39, R12/R12b/R13 reproduce; the two line counts do not (finding 2); commands break the table row |
| F7 | Appendix A l.561-574: 25 / 4,860, 17 / 7,241, `lane_certify` in dev | **CLOSED (arithmetic verified)** — residue at §1.2 l.57 (finding 3) |
| F8 | tree l.263-269 lists the 11 `scripts/` files under `tools/` | **PARTIAL** — all 11 present; §1.2 still says they stay put, S2 does not order the move, shell entry points unresolved (findings 3, 4) |
| F9 | tree regenerated | **CLOSED** — four classifiers listed, `semantic.py` gone, `prompts/frames.py` present, all 17 destinations present |
| F10 | §2.4 l.319-337: six named modules given destinations | **CLOSED as asked** — but the `persona_card` destination creates new illegal edges (finding 1) |
| F11 | E15 l.200, §2.4 l.300-303 | **CLOSED** — `turn_provenance.py:74` verified verbatim; token moves to `kernel/contracts/decision.py`, `pipeline/deliver.py` re-exports |
| F12 | `instinct_frame.py` → `lanes/uncensored/` l.586; prompt builders l.319-324 | **CLOSED** — see finding 9 (one wording nit) |
| F13 | S4a l.476 lists seven quantities | **CLOSED** — matches §4 l.500-502 one-for-one |
| F14 | §2.7 l.416: composition-root registration path in the pin | **CLOSED** |
| F15 | status l.3 "proposal r4"; revision log l.13 r4 row; "r3 (this)" fixed | **CLOSED** |

---

## Findings

1. **[blocking, new — created by the F10/F12 fix] §2.4 l.319-324 sends `persona_card.py` to `lanes/uncensored/`, which makes two illegal upward edges that no E-row owns.**
   `core/canonical.py:132` does `from .. import persona_card as _pc`; §2.4 l.289-291 sends `core/canonical.py` → `kernel/state/canonical.py`. After S2 that is **kernel → lanes** (skips pipeline), which rule 3 l.148-153 forbids. `render_payload.py:463` imports `persona_card` too, and its destination is not stated anywhere (finding 6); the tree puts payload/render modules in `pipeline/emit/`, which would be **pipeline → lanes**. E15 is the precedent: r4 created a row for the identical failure mode in `turn_provenance.py:74`; this one is the same defect class and is absent from the table. Two more callers cross lanes as well, now that `instinct_frame.py` is in `uncensored/`: `decision.py:2311` (decision lane) and `decision.py:2319` / `reflex_lane.py:37`; `anchor_exec.py:2625` / `completion_audit.py:2642` (frontier lane). Same-layer imports are legal under rule 3, but they contradict rule 4's "one lane = one vertical slice" and no text acknowledges them.
   Fix: either add E16 (kernel→lanes, `canonical.py:132`) and E17 (pipeline→lanes, `render_payload.py:463`) with an inversion — the card/profile accessor moves down (`persona_card` imports stdlib plus `config_access` at :171/:710/:820 only) and the text builder calls it — or place the shared card outside `lanes/` in a layer kernel and pipeline may import. In both cases list the four cross-lane callers in the §2.4 line so the S2 move ledger carries them.

2. **[F6 residue] D9 l.126 carries the round-3 measurement, not a current one.** At `21c312b`: `cat docs/*.md | wc -l` → **7,927** (7,903 + the 24 lines r4 added); excluding the proposal → **7,333** (the stated 7,334 was already one too high at r3: 7,903 − 570 = 7,333). The row also pins no commit, so the number can never be falsified against the r4 document that states it. Fix: "43 files, 7,927 lines at `21c312b` / 7,333 without this proposal", or drop the "incl./excl." split and state the count as of base `2edc30d` (measured: 43 files, 7,635 lines). Second defect in the same row: the two commands contain unescaped `|` inside a 3-column table cell (6 pipes → 5 cells); GFM splits pipes inside code spans, so the D9 row renders broken. Escape as `\|`. `D14` l.131 has the same problem (`core|features|passes|gate|api|lanes` → 8 cells) — pre-existing, unflagged in rounds 1-3, worth fixing in the same commit.

3. **[F7/F8 residue] §1.2 l.57-58 still reads "24 of them are dev instruments … that stay where they are".** Appendix A now says **25** (lane_certify added) and "`scripts/` is absorbed into `tools/` at S2 (11 files)". The two statements contradict each other. Fix: "25 of them are dev instruments (`benchmarks/`, `scripts/` — absorbed into `tools/` at S2 — `tools/detcorpus/`, `lane_certify.py`); none are package modules."

4. **[F8 residue] The `scripts/` → `tools/` move is ordered nowhere, and the three shell entry points have no home.** The absorption appears only in the tree comment (l.263) and the Appendix A header (l.561-562). S2's deliverable l.473 does not mention it and its gate (move ledger, name-diff) does not cover it. Worse, the same commit still cites `scripts/ci.sh` as the mechanism in §2.8 l.431 and l.436, S0 l.471, §5 l.526, and `scripts/gate.sh` in §3 l.458 and §4 l.489; `scripts/install.sh` is what §2.2 l.207 says `tests/portability/` depends on. After "scripts/ absorbed into tools/" every one of those paths is dead, and the tree (l.263-269) lists neither `ci.sh`, `gate.sh`, `install.sh` nor `.github/workflows/ci.yml` (which exists at HEAD). Fix: state that the move is the 11 `*.py` files only and that `scripts/{ci.sh,gate.sh,install.sh}` stay in `scripts/` (or move them and rewrite all six references); add the shell files and `.github/workflows/ci.yml` to the tree; add the move to S2's deliverable and gate.

5. **[F4 residue] The S0 gate cannot pass as written.** S0 l.471 requires `mypy.ini` with an explicit "new-module target list" and a gate where "`scripts/ci.sh` passes pre-commit + mypy on the pinned list". At S0 the target modules (`kernel/`, `pipeline/`, …) do not exist until S2, so the pinned list is empty and the gate has nothing to type-check. And §2.8 l.436 / tree l.217 put mypy in `.pre-commit-config.yaml` as well as in `ci.sh`: `pre-commit run --all-files` passes every file to the hook (filenames override `mypy.ini`'s `files=`), which at S0 means type-checking the whole 147-module legacy tree. Fix: state that the list starts empty and the S0 gate asserts the mypy step is a no-op until the first new module lands (or move mypy gating to S2 and keep S0 to ruff), and scope the hook (`pass_filenames: false` + `files:`) or drop mypy from `.pre-commit-config.yaml` and keep the single `mypy <list>` invocation in `ci.sh`.

6. **[new — same class as F10] Six named modules still have no destination in §2.4 and are not in Appendix A** (they are among the 94 "named in the cluster table", so the 42-unnamed coverage claim hides them): `render_payload.py`, `provenance_footer.py`, `element_citation.py` (l.69), `echo_guard.py` (l.68), `flinch_reason.py` (l.66), `suggestions.py` (l.64). Each appears exactly once in the document — the cluster table. The tree has `pipeline/emit/provenance.py` and `pipeline/emit/element.py` but never says what feeds them; `render_payload.py` has no destination at all. Fix: add the §2.4 rows (emit: `provenance_footer.py` → `provenance.py`, `element_citation.py` → `element.py`, `render_payload.py` → its emit file; `echo_guard.py` → `pipeline/echo.py` or `integrity.py`; `flinch_reason.py` → `pipeline/detect/`; `suggestions.py` → `kernel/state/` or `lanes/decision/`).

7. **[new] The E-table is no longer ordered.** l.200 is E15, l.201 is E14 (E1…E13, E15, E14). Row-level content is intact, but the sequence is broken and the reference set is mixed (E14 is cited at §2.4 l.346 and S5 l.478; E15 at §2.4 l.303). Fix: move E15 after E14, or renumber the pair and update the four citations.

8. **[S5, minor] "E8 + E13 closed" (l.478) omits two rows the E-table assigns to S5.** E10 (`router_core → passes`, becomes pipeline → harness) and E14 (the split itself) are both `step = S5` (l.196, l.201). A gate reader cannot tell whether they closed. Fix: "E8, E10, E13 closed; the E14 per-function table …".

9. **[nit] prompts/ comment (l.254) contradicts itself**: "data layer — text only; imports nothing but kernel contracts". Text-only files import nothing. Rule 3 l.150-152 already states the contract. Fix: use the rule's wording ("data layer; imports nothing but kernel contracts").

---

## Regression check — did r4 break anything r3 had right?

Verified unchanged: rule 3 text (l.148-160, no hunk in the diff), the 40+7 baseline statement (§4 l.490 and D10 l.127), §1.1 totals (147 modules / 84,309 LOC re-summed: 57+1+21+25+4+7+12+4+10+3+3 = 147; LOC sum = 84,309), the 19-file 42,984 / 51.0% figure, the four classifier entry points, the D5 non-merge, S3b corpus/stub/determinism gate, S4b retirement wording, version criterion, §2.7 pin table (only the manifest row gained the registration path), and E1–E13 row content. Appendix A arithmetic re-derived: 25 dev / 4,860, 17 package / 7,241, total 12,101 = 14.4%.

Two reversals: the E-table order (finding 7) and §1.2's "24 … stay where they are" (finding 3).

Blocking residue: finding 1 (two illegal edges with no E-row, created by the F10/F12 destinations). Findings 2-5 are incomplete closures of F6/F7/F8/F4; findings 6-9 are new but smaller. Twelve of the 15 round-3 findings are closed cleanly; r4 is a genuine improvement and the tree regeneration is verifiably complete.
