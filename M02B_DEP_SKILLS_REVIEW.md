M02B-08 — T23 gate: skills index reader (M02B-07 at 7f4402e)

reviewed_by: reviewer=gate (M02B-08)
verdict: PASS
verdict_sha_of_head: 7f4402e2538524b6f7a1f73dcaec6090c9760b6f

Subject: commit `7f4402e2538524b6f7a1f73dcaec6090c9760b6f` on `origin/remove-swap` (base `110a4dc2a42f72f55d81c99515c89d21e9245308`). Measured in detached worktrees `/opt/data/tmp/router/m02b_08/head/hermes_router` (7f4402e) and `/opt/data/tmp/router/m02b_08/base/hermes_router` (110a4dc), both clean. `git ls-remote origin refs/heads/remove-swap` = `7f4402e25385…` at gate time. Child artefact `/opt/data/tmp/router/M02B_DEP_SKILLS.md` (6484 B, sha256 `d8358d219eeaa018b51e2ceb5158aab96e18c1942fcafa3d3b12702d6d70355c`). Diff: 5 files, 266 insertions, 1 deletion (`git diff --numstat 110a4dc 7f4402e`): `kernel/state/__init__.py` (+8), `kernel/state/skills_index.py` (+134), `tests/kernel/test_m02b_07_skills_index.py` (+121), `docs/structure-map.tsv` (+1), `docs/module-map.md` (+3/-1).

## Per-item table

| # | item | measured at 7f4402e | verdict |
|---|---|---|---|
| 1 | names only: one per line, sorted, deduped; no descriptions/bodies/paths | `skill_names()` returns `List[str]` from a set, `sorted()`; `skill_index()` = `"\n".join`. Probe (`probe_gate.py`): fixture 3 names under a 60+60-char nested dir → `['alpha','mid','zeta']`, `os.sep in text False`, tmp path in text False, `SKILL.md` in text False. `_clean_name` rejects `/`, `\`, `os.sep`, `\r`, `\n`, `.`, `..`; only the name value is kept — description and body never enter the result | PASS |
| 2a | name cap 40 | 45 skills → `len(skill_names)==40`, `len(skill_index().splitlines())==40`, last `s39` | PASS |
| 2b | char cap 1200 binds before 40 | 30 names of 60 chars → 19 names, `len(join)==1158` (<1200; 20th would be 1219), <40 | PASS |
| 2c | single name over the char cap | one 1300-char name → `skill_names()==[]`, `skill_index()==""` | PASS |
| 3 | empty case, never raises (C4) | missing dir → `[]`/`""`; a file path → `[]`/`""`; `None` → `[]`/`""`; empty dir → `""`. `os.fspath` TypeError caught; `os.walk` OSError caught; `_frontmatter_name` OSError → `""` | PASS |
| 4a | frontmatter `name:` honoured else dir name; body `name:` ignored | test fixture: no-frontmatter → dir name, no-name-key → dir name, quoted `name:` unquoted, `.disabled` dir with frontmatter → frontmatter name; body `name:` line → dir name. Fence scan stops at the closing `---`; body never read | PASS |
| 4b | real profile skills dirs | 11 profiles, `*/skills`. Reproduced at head with a gate-run census **excluding hidden dirs**: 671 SKILL.md, 671/671 carry frontmatter `name:` (0 fallbacks), 7 name≠dir (shadow `.disabled`, conductor `.archive`, orchestrator/valmet `.disabled`). Counting hidden dirs too (`.disabled`, `.archive`, `.references-archive-disabled`) the tree holds 932 SKILL.md, 14 name≠dir — same rule, frontmatter wins in all 14 | PASS |
| 4c | hostile SKILL.md: path chars fall back; 1300-char name | planted `name: /etc/passwd` → dir name `slashname`; `name: a\b` → dir name `back`; `name: ` + 1300 chars → char cap ends the list (see N2); 1300-char-only fixture → `""`. No `/` or `\` in any returned name | PASS |
| 5a | placement L0, stdlib only | `kernel/state/skills_index.py` imports `os`, `typing.List` (+ `__future__`) only; `kernel/state/__init__.py` is docstring + `from . import skills_index`. `lint-imports` 8 kept 0 broken rc=0 (core-purity contract holds with `hermes_router.kernel` a source) | PASS |
| 5b | unwired: nothing imports it | repo-wide grep for `skills_index` / `kernel.state` outside the test: only `kernel/state/__init__.py:8` (package re-export) and its own docstrings. No caller in `features/`, `gate/`, `api/`, `pipeline/` | PASS |
| 5c | spec §6 sentence the child cites | `EMIT-SCHEMA-2.md:606`: context builders "must sit in `kernel/state` or `kernel/contracts` before `pipeline/emit/context.py` is written" — verbatim match; §3.1:128 cap 40/1200; §3 C4:124 never raises; §15 D1:647 names the reader | PASS |
| 6 | structure / gen_config / anchors / lint | `structure_check: 144 production modules, 144 map rows, 0 deleted, 0 unmapped`; `at_target 30/144 (20.8%)`; `at_target r8 rows 25/136 (18.4%) — floor 25`; OK rc=0. `gen_config --check` `in sync: 205 keys` rc=0. `docs_drift --anchors` `27 anchors resolve` rc=0. `lint-imports` `Contracts: 8 kept, 0 broken.` rc=0 | PASS |
| 7 | suite baseline | 23-path scope (M02B-05 21 files + `tests/kernel`): `2 failed, 264 passed in 183.12s`; failures = `tests/config/test_p4_schema_budgets.py::test_a2_no_hermes_cli_imports_outside_core_config_access` and `::test_b_no_max_tokens_literals_outside_budgets` — both `tests/baseline_failures.txt` rows (:117, :67); pin file untouched by this commit. Base 110a4dc same file: `2 failed, 10 passed in 5.32s`, same two ids. New file alone: `9 passed in 3.13s`. 264−255 = 9 | PASS |

## Notes (non-blocking)

N1 — the child's 671 / 7 census is the **non-hidden-dir** count. Including hidden dirs the head tree has 932 SKILL.md and 14 name≠dir (the extra 7 are under `.disabled` / `.archive` / `.references-archive-disabled`); all 14 obey frontmatter-wins. `os.walk` in the reader does not skip hidden dirs, so a `.disabled` sibling's frontmatter name can enter the list (dedupe collapses it when an active twin exists). Spec §3.1 says `skills/**/SKILL.md` with no hidden-dir exclusion; not a stated acceptance item — flag for M03-02 to decide if `.disabled` should be filtered.
N2 — a frontmatter name longer than 1200 chars is not rejected as malformed: it is accepted as a candidate, then ends the list at its sorted position (single-name fixture → `""`; mixed fixture `['a','back','slashname']` where the 1300-char name had the next slot). Matches "cap binds first"; one pathological SKILL.md can truncate later names.

## Verdict

PASS at `7f4402e2538524b6f7a1f73dcaec6090c9760b6f`. Names-only reader with sorted/deduped output and no path/description/body leakage (probe under long dir path, hostile frontmatter `/etc/passwd`, backslash); both caps reproduced by gate fixtures (45→40; 60-char names→19/1158 chars; single 1300-char→`""`); missing/non-dir/None return `[]`/`""` without raising; frontmatter rule measured on 11 real profile dirs (671 visible SKILL.md, 7 differ; 932 incl. hidden, 14 differ — frontmatter wins in all); hostile SKILL.md plants fall back or hit the cap with no path leakage; `kernel/state/skills_index.py` is stdlib-only (L0), unchanged lint == 8 kept 0 broken rc=0, and no non-test importer; spec §6:606 placement sentence matches verbatim; structure 144/144 + at_target 30/144, gen_config 205, anchors 27 re-measured at head; suite 2 failed / 264 passed with only the two baseline-pinned reds, reproducing at 110a4dc, and the 9 new tests green. Unlocks M02B-09 (request tools reader).
