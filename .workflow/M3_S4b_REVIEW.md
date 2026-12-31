VERDICT PASS /opt/data/tmp/router/M3_S4b_REVIEW.md 1b70761c54a9d72462f4eb224874e371f479a29f decision_lane 651 passed 75 failed (0 new ids vs M04-02I gate) / delivery 846 passed 9 failed (same 9) / 8-target 107 passed / r73-p2 8 passed / G4 8 passed

# M04-06 — GATE stage S4b (head 1b70761, gate e527d19)

```
unit                : M04-06
reviewed_by         : reviewer
verdict             : PASS
verdict_sha_of_head : 1b70761c54a9d72462f4eb224874e371f479a29f
worktree measured   : /opt/data/tmp/router/m04_01/hermes_router @ 1b70761 (clean)
compare worktrees   : m04_04_base/hermes_router @ b52b4a1 (debug_banner.py byte-identical to e527d19)
interpreter         : /opt/data/tmp/router/m0210/venv/bin (pytest 9.2.0, lint-imports)
evidence logs       : m04_06_dirlane.log (full decision_lane, head) · m04_06_delivery.log (tests/delivery, head)
                      m04_02i_dirlane.log (gate list) · m04_04_dirlane.log (prior S4 run) · del9.txt (baseline 9)
```

## Gate re-run at 1b70761 (re-run by me, quoted)

| # | item | evidence (observed output) | PASS/FAIL |
|---|---|---|---|
| 1 | lint-imports | `Contracts: 9 kept, 0 broken.` · core-purity `12 ignored imports`, core-no-cli `2`, pipeline-no-upward `7 ignored imports` | PASS |
| 2 | structure_check | `172 production modules, 176 map rows, 4 deleted, 0 unmapped` · `at_target 61/176 (34.7%)` · `at_target r8 rows 47/160 (29.4%) — floor 25` · `OK — every production module is mapped and on its declared path` | PASS |
| 3 | edge-ledger G4 | `tests/test_m02_10_edge_ledger.py` → `8 passed in 13.85s`; `G4 direct upward edges (ignore entries on the five ladder contracts): 8 — pin 8; ignore entries 35 across 7 contracts; ledger rows 40`; `DIRECT_UPWARD_EDGE_PIN = 8` (line 60) | PASS |
| 4 | 8 M03 targets | `107 passed in 229.29s (0:03:49)` | PASS |
| 5 | r73 p2 pair | `8 passed in 42.89s` | PASS |
| 6 | full `tests/decision_lane` | `75 failed, 651 passed, 1 xfailed, 1 warning in 2060.10s (0:34:20)`; unique failure set vs M04-02I gate (76 ids): **new = none**, gone = `test_m106_addendum_envelope_options::test_delta_wins_when_both_present` (out-of-scope flake, passed this run); vs M04-04 run set: 0 new | PASS |
| 7 | full `tests/delivery` | `9 failed, 846 passed, 1 skipped in 1955.65s (0:32:35)`; failure id set == baseline 9 (no diff) | PASS |
| 8 | `tests/banners/test_v360_debug_banner.py` | `16 passed in 22.71s` at head; `16 passed in 23.05s` at base b52b4a1 | PASS |
| 9 | banner text smoke | `format_banner('decision','pre-check','m','http://x',1,2,0.0,0.1)` → `'HERMES-ROUTER BANNER/1 impulse (decision) | pre-check | m @ x | tok 1/2 | $0.0000*'` len 82 at head and base (identical) | PASS |

Both full suites ran concurrently (separate TMPDIRs) — same conditions as the prior gates.

## Judgement (a) — C21–C25 ignores legitimate

- Every edge pre-existed from the root `debug_banner.py` at the same call sites: base lines 130, 146, 464, 479, 486, 545, 569, 577, 652 (`from .features.banners...` / `from .lanes.registry...`) → head `pipeline/emit/banner.py:133,149` and `pipeline/emit/provenance.py:145,160,167,226,250,258,333` verbatim (grep of those lines quoted in the run).
- All 5 sit on `pipeline-no-upward` (not a ladder contract) → `DIRECT_UPWARD_EDGE_PIN` still 8, measured 8.
- Ledger rows C21–C25 appended with owner `coder (M04-05 S4b)`; totals `ignore entries 35 across 7 contracts; ledger rows 40` match the test readout. lint-imports `0 broken` (no dead ignore) — the move caused the edges, nothing was added that did not exist before.
- Verdict: legitimate carry, not weakening.

## Judgement (b) — multi-owner shim parity

- Base `debug_banner.py` at b52b4a1/e527d19 has 49 non-dunder module names (24 public + 25 internal): **all 49 resolve through the head shim** (`missing at head shim: []`).
- Public 24/24 resolve to the **same object** as the owner module's name (`identity ok 24 of 24`): of the 23 non-`logger` public names, 11 live in `pipeline/emit/banner.py` and 13 in `pipeline/emit/provenance.py`, with `MAX_BANNER_CHARS` defined in both; `logger` is also in both (two distinct Logger objects, provenance's wins through the shim).
- setattr/delattr stack (the M04-02H semantics): patch `park_record` → reads PATCHED + owner sees it; patch again → PATCHED2; `del` → back one stack level; fresh single patch + `del` → `pv.park_record is orig: True`. Banner-half: `debug_banner.format_banner = …` reaches `pipeline/emit/banner.format_banner`, `del` restores the original. Unknown name goes to the shim `__dict__` (no owner mutation).
- **Residual finding (non-blocking, named):** for names defined in **both** owners (`MAX_BANNER_CHARS`, `logger` are the only two shared names), `__setattr__` writes to the first owner in `_MODNAMES` (provenance) only. Probe: after `debug_banner.MAX_BANNER_CHARS = 5` → `provenance.MAX_BANNER_CHARS = 5`, `banner.MAX_BANNER_CHARS = 700`. The base module had one binding, so `monkeypatch.setattr(debug_banner, "MAX_BANNER_CHARS", 100)` (tests/banners/test_v360_debug_banner.py:101) now reaches `provenance.py:174` but no longer `banner.py:335`. Measured impact: none — that test asserts only `"ANSWER" == "ANSWER"` (trivial), passes at head and base, and no other test or production line patches the name (grep: one setattr site, zero `debug_banner.logger` readers). Minimal fix when shim work resumes: push/set on every owner module that defines the name, restore each on `del`.

## Judgement (c) — behaviour unchanged in banner text / park / ownership

- Banner rendering smoke identical at head and base (len 82, same bytes).
- `tests/banners/test_v360_debug_banner.py` 16 passed at both heads.
- All 4 banner-bearing delivery files are inside the full `tests/delivery` run: 9 failed / 846 passed, the identical baseline 9 ids (all base-failing).
- `tests/decision_lane` unique failure set = gate list minus one known flake, 0 new ids.

## Judgement (d) — importer census and the stage exit

- Re-measured at head: **45 production files / 171 refs** (grep `debug_banner`, tests excluded); with tests **133 files / 710 refs**. Coder's numbers confirmed; the board's "163 refs in 42 files" is stale.
- T43 exit reads: "Exit: stage complete, suite baseline unchanged." Ruling: the shim-kept approach **satisfies the exit** — no importer rewrite is required in S4b; the 45 prod importers stay on the legacy path until the shim is retired in a later unit. Suite baseline unchanged (items 3–8).

## Verdict

PASS. S4b move complete and behaviour-neutral at every measured surface: lint 9/0, structure_check OK 61/176, G4 8 passed pin 8, 8 targets 107 passed, r73 8 passed, full decision_lane 0 new ids vs gate, delivery 9 failed = baseline 9, banner text identical, all 49 base names resolve and 24/24 public identities hold, stack set/del verified.

Open items (non-blocking):
1. Shared-name shim setattr (`MAX_BANNER_CHARS`, `logger`) reaches only the first owner — patch on all owners defining the name; today no test or prod path depends on it.
2. 45 production importers still point at the `debug_banner` shim (171 refs) — legacy path stays until a later retirement unit; C21–C25 retire when `features/banners` + `lanes/registry` land in their r8 homes.
3. `pipeline/emit/provenance.py` is also the declared destination of `provenance_footer.py` (structure-map row 58) — merge still open.
