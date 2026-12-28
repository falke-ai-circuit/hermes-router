M02B-10 — T25 gate: request tools reader (M02B-09 at 4ce15aa)

reviewed_by: reviewer=gate (M02B-10)
verdict: PASS
verdict_sha_of_head: 4ce15aa483a079045268b8c2ce93802c785a5da8

Subject: commit `4ce15aa483a079045268b8c2ce93802c785a5da8` on `origin/remove-swap` (base `02922cc06ccb36bb8313f7e03e924de1c2c1e908`). Measured in detached worktrees `/opt/data/tmp/router/m02b_10/head/hermes_router` (4ce15aa) and `/opt/data/tmp/router/m02b_10/base/hermes_router` (02922cc), both clean. `git ls-remote origin refs/heads/remove-swap` = `4ce15aa483a0…` at gate time. Child artefact `/opt/data/tmp/router/M02B_DEP_TOOLS.md` (5900 B, sha256 `bac2f68f93baa6c91d95d7fd1a1ad6c34fcdbc8f2542f118b3434755ead8894b`). Diff: 5 files, 236 insertions, 5 deletions (`git diff --numstat 02922cc 4ce15aa`): `kernel/state/tools_index.py` (+105 new), `kernel/state/__init__.py` (+10/-4), `tests/kernel/test_m02b_09_tools_index.py` (+118 new), `docs/structure-map.tsv` (+1), `docs/module-map.md` (+2/-1). No pipeline/context/gate file touched.

## Per-item table

| # | item | measured at 4ce15aa | verdict |
|---|---|---|---|
| 1a | names only, one per line, sorted, deduped | `tool_names()` returns `List[str]` from a set, `sorted()`; `tool_index()` = `"\n".join`; probe: 4 names incl. duplicate → `alpha\nmid\nzeta` (via `['alpha','mid','zeta']`), dedupe collapses twins | PASS |
| 1b | no description/parameters/schema key read | planted nested `function.description=SECRETDESC`, `parameters.properties.p.description=SECRETPARAM`, `extra.schema=SECRETSCHEMA`, flat `description=SECRETFLAT` → output `'dedupe\nflat\nread_file'`; leak map all False for `SECRET`, `description`, `parameters`, `schema`, `path`, `/`. `_entry_name` reads only `entry["function"]["name"]` and `entry["name"]` | PASS |
| 1c | hostile names: newline, `/`, `..` | planted `bad\nname`, `/etc/passwd`, `..`, `a\b`, `"   "` → all rejected; only valid names returned; no `/`, `\`, newline in output | PASS |
| 2 | source shapes | `{"type":"function","function":{"name":…}}` honoured; flat `{"name":…}` → `flat_tool`; `{"function":"not-a-dict","name":…}` → `tolerated`; `{"function":{"description":"d"},"name":"fallback"}` → `fallback` (see N1); malformed (`"s"`, `None`, `1`, `{}`, `{"type":"function"}`, `{"function":{"name":42}}`) → `[]` | PASS |
| 3a | name cap 60 | 61-entry fixture → `len(tool_names)==60`, `len(tool_index().splitlines())==60`, first `tool-00` last `tool-59` | PASS |
| 3b | char cap 1200 before 60 names | 30 names of 60 chars → 19 names, `len(join)==1158` (<1200; 20th 1219), <60 | PASS |
| 3c | single oversized name | one 1300-char name → `[]` / `""`; mixed `aa` + 1300-char + `cc` → `['aa']` (see N2) | PASS |
| 4 | empty / malformed never raises (C4) | `None` → `[]`/`""`; missing `tools` key (`{}.get("tools")`) → `[]`/`""`; `{}` → `[]`/`""`; non-list str → `[]`/`""`; `[]` → `[]`/`""`; tuple → `[]`/`""`. Only `isinstance(tools, (list, tuple))` guard, no exception path | PASS |
| 5a | placement L0, stdlib only | `kernel/state/tools_index.py` 105 L, imports `from __future__ import annotations` + `typing.List` only (grep `^(import|from)`); `kernel/state/__init__.py` = docstring + `from . import skills_index` + `from . import tools_index`. `lint-imports` 8 kept 0 broken rc=0 with `hermes_router.kernel` a core-purity source | PASS |
| 5b | unwired, no context builder touched | repo-wide grep for `tools_index` / `kernel.state` outside the test: only `kernel/state/__init__.py:14` re-export and module docstrings; diff file list has no `features/`, `gate/`, `api/`, `pipeline/` path | PASS |
| 5c | spec sentences cited | `EMIT-SCHEMA-2.md:132` (`tools` array → `function.name`, `api_kwargs`, names only), `:627` O4 "60 names, sorted, deduped", `:648` D2 "`api_kwargs[\"tools\"]` → `function.name`" + absent-array test, `:606` kernel/state-or-kernel/contracts placement — all verbatim | PASS |
| 6 | structure / gen_config / anchors / lint | `structure_check: 145 production modules, 145 map rows, 0 deleted, 0 unmapped`; `at_target 31/145 (21.4%)`; `at_target r8 rows 25/136 (18.4%) — floor 25`; OK rc=0. `gen_config --check` `in sync: 205 keys` rc=0. `docs_drift --anchors` `27 anchors resolve` rc=0. `lint-imports` `Contracts: 8 kept, 0 broken.` rc=0 | PASS |
| 7 | suite baseline | 23-path scope (M02B-07 21 files + `tests/kernel`): `2 failed, 272 passed in 113.97s`; failures = `tests/config/test_p4_schema_budgets.py::test_a2_no_hermes_cli_imports_outside_core_config_access` and `::test_b_no_max_tokens_literals_outside_budgets` — both `tests/baseline_failures.txt` rows (:117, :67), pin file untouched by this commit. Base 02922cc `tests/config/test_p4_schema_budgets.py tests/kernel`: `2 failed, 19 passed in 6.02s`, same two ids. New file alone: `8 passed in 2.31s`. 272−264 = 8 | PASS |

## Notes (non-blocking)

N1 — `_entry_name` falls back to the flat `name` key whenever `function.name` is missing/None, including when `function` is a dict without a name (probe: `{"function":{"description":"d"},"name":"fallback"}` → `fallback`). Wider than the brief's "when function is absent/not a dict" wording; benign, no leak path.
N2 — a name over 1200 chars is accepted as a candidate, then ends the list at its sorted position (single-name fixture → `""`; mixed fixture `['aa']` with `b`*1300 next). Same semantics as M02B-07's skills reader ("cap binds first"); one pathological entry can truncate later names.
N3 — `tool_names` accepts a tuple as well as a list; the spec says "array" — harmless tolerance, returns `[]` for `()`.

## Verdict

PASS at `4ce15aa483a079045268b8c2ce93802c785a5da8`. Names-only reader, sorted/deduped, one per line; hostile nested description/parameters/schema strings and flat description all absent from output, hostile names (newline, `/`, `..`, `\`, blank) rejected; both shapes honoured (function.name, flat name) and malformed entries skipped; both caps reproduced by gate fixtures (61→60; 60-char names→19/1158 chars; single 1300-char→`""`); None/missing key/non-list/empty/{} return `[]`/`""` without raising; `kernel/state/tools_index.py` is 105 L, `typing`-only (L0), lint 8 kept 0 broken rc=0, no non-test importer, no context builder touched; spec §3.2/:627/:648/:606 sentences match verbatim; structure 145/145 + at_target 31/145, gen_config 205, anchors 27 re-measured at head; suite 2 failed / 272 passed with only the two baseline-pinned reds, reproducing at 02922cc, and the 8 new tests green. Unlocks M02B-13 (envelope display level).
