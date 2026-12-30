# M04-01R — L0 contract ruling: config_access → kernel/config/access.py

unit: M04-01R · owner: architect=design · research_leg: NONE
artefact: /opt/data/tmp/router/M3_S3_L0_RULING.md
reviewed_by: pending-M04-02 · verdict: OPTION B · verdict_sha_of_head: b5616c6288d4495c946054e76dfb560aad13e015

Tree ruled on: `origin/remove-swap` **b5616c6288d4495c946054e76dfb560aad13e015** (`M04-01B`), read via
`git show b5616c6:<path>` and probed in a scratch extract (`/opt/data/profiles/architect/cache/scratch/m0401r`).
No code changed in the repo by this unit; nothing written to the main tree.

## VERDICT LINE

**OPTION B** — move the body to `kernel/config/access.py` and leave `core/config_access.py` as a
`_sys.modules` alias shim. Contract edit = ONE new exemption edge (C19) + ONE re-pointed exemption (C6).
The `hermes_router.kernel` entry in `core-purity.forbidden_modules` is NOT touched.

## 1. WHY NOT A, WHY NOT C (measured)

Baseline at b5616c6 (`PYTHONPATH=… lint-imports`): `Contracts: 9 kept, 0 broken.` (probe this turn, same).

### Option A — relax core-purity to allow core → kernel/config
- import-linter `forbidden` has no rule-level allow; the only lever is per-pair `ignored_imports`
  or deleting `hermes_router.kernel` from `forbidden_modules` (line 87). Deleting it unfreezes **every**
  core → kernel.* edge, not just config: measured by probe, a single `from hermes_router.kernel.schema import fields`
  inside a core module breaks the contract twice ("hermes_router.core is not allowed to import hermes_router" /
  "… hermes_router.kernel") — the `hermes_router.kernel` entry is the only thing grading kernel/schema and
  kernel/state from core.
- Per-pair form costs **5** exemption edges (measured core importers of config_access, 5 files / 8 import sites):
  `core/aux_endpoint.py:34`, `core/budgets.py:39`, `core/provider_derivation.py:34,44,69`,
  `core/shim_identity.py:99` (+ bare `import config_access` at `:101`), `core/telemetry.py:69,110`.
  Each edge needs an `# edge:` id + a `docs/edge-ledger.tsv` row (G4 pin), and each dies at the core → kernel
  rename → 5 dead ignore lines that make `lint-imports` exit 1 with **no contract report** (the R76-P4-S1
  failure class documented at `.importlinter:155-165`).
- NOTE for the record: `M3_S3B.md` (and `M04-01B_ORCH_CLOSE.md`) list 4 importers; measured is **5**
  — `core/aux_endpoint.py:34` is missing from that list, and `core/telemetry.py:110` is a second site.

### Option C — defer to the core → kernel rename
- Nothing on the board carries it: `core/*` is 19 rows (structure-map lines 76-94: 4 DELETE, 2 DEDUPE,
  3 pipeline targets, 10 kernel targets). Deferring means the whole 19-row dissolution + the 97 non-test
  `config_access` import sites land in one event that no unit owns → orphan risk on rows 45/52/79.
- C also does not keep the ladder cheaper: the rename is still the one contract change, and it is
  larger the longer it waits.

## 2. THE EXACT EDIT (Option B) — verified by probe

Probe this turn in a scratch extract of b5616c6, applying all five items below:

```
lint-imports -> Contracts: 9 kept, 0 broken.
  core/ must not import other hermes_router modules (L0) KEPT (14 ignored imports)   [was 13]
  core/ must not import hermes_cli (except the config_access adapter) KEPT (2 ignored imports)
pytest tests/test_m02_10_edge_ledger.py tests/config/test_importlinter_parses.py -> 11 passed
  G4: direct upward edges 10 — pin 10; ignore entries 32 across 6 contracts; ledger rows 35
runtime: from hermes_router.core import config_access as ca; ca is kernel.config.access -> True
         ca.__name__ == "hermes_router.kernel.config.access"; ca.router_section() -> dict
```

### 2.1 Files
1. `mkdir kernel/config/` + `kernel/config/__init__.py` (one-line docstring).
2. `git mv core/config_access.py kernel/config/access.py` — body unchanged.
3. `core/config_access.py` = 5-line shim (the `_sys.modules` alias pattern already used 9 times in M04:
   7 root shims at M04-01, 2 at M04-01B; `features/banners/emit_fields.py` same form):

```python
"""core.config_access — compatibility shim; body is kernel/config/access.py (M04-01R option B)."""
import sys as _sys

from hermes_router.kernel.config import access as _impl

_sys.modules[__name__] = _impl
```

Alias (not `__getattr__` forwarding) is deliberate: the module carries mutable process state (`_cache`,
`_note_missing_key_once` dedupe) and 97 sites do `from .core import config_access`; an alias makes
`core.config_access is kernel.config.access`, so every attribute read/write/monkeypatch lands on one object.

4. Verified safe to move one level deeper: `_coLocatedPath()` (`core/config_access.py:102-135`) walks up
   until the directory is **named** `plugins` (`:115-124`) — name-based, not `dirname()`-counted
   (the 2026-09-07 live-caught bug it replaced). No `__file__` depth arithmetic exists in the file.
5. docs: `docs/structure-map.tsv` row 79 `core/config_access.py -> kernel/config/access.py DEDUPE`
   becomes the shim annotation + a KEEP row at `kernel/config/access.py` (precedent: M04-01B rows for
   `decision_extract.py` / `reflex_lane.py`); `docs/module-map.md` + `docs/architecture.md` rows for the
   new module (docs_drift_check requires the module path to exist in the module table).

### 2.2 Contract edits — exactly two lines of `.importlinter` + two ledger rows

(a) `core-purity.ignored_imports` — append after line 189 (`…kernel.schema.fields -> hermes_router.unc_template`):

```
    # edge: C19
    hermes_router.core.config_access -> hermes_router.kernel.config.access
```

(b) `core-no-cli.ignored_imports` line 207 — re-point the same exemption to the new path:

```
-    hermes_router.core.config_access -> hermes_cli
+    hermes_router.kernel.config.access -> hermes_cli
```

(c) `docs/edge-ledger.tsv`: line 45 (C6) edge column → `hermes_router.kernel.config.access -> hermes_cli`
   (owner/carry-set unchanged); new row **C19**:

```
C19	hermes_router.core.config_access -> hermes_router.kernel.config.access	delegating shim (sys.modules alias); retires when the last core importer leaves core (rows 76/77/87/90/92)	—	coder (M04-01R option B)	temp-shim
```

C19 is a C-id, not an E-id, and core-purity is not one of the five ladder contracts
(`tests/test_m02_10_edge_ledger.py:40-42`), so `DIRECT_UPWARD_EDGE_PIN = 10` does not move.
`core-no-cli.source_modules` already includes `hermes_router.kernel` (line 198), so the moved
`hermes_cli` import is still graded — that is why (b) is mandatory, not cosmetic.
`test_core_purity_forbidden_list_is_the_real_non_core_tree` does not move: `kernel/config/` is inside
`hermes_router.kernel`, already in the forbidden list.

### 2.3 Retirement trigger (the one line that must die later)
When the last of rows 76 (`core/aux_endpoint.py`), 77 (`core/budgets.py`), 87 (`core/provider_derivation.py`,
DELETE), 90 (`core/shim_identity.py`), 92 (`core/telemetry.py`) has left core or been deleted, the C19 ignore
line matches no edge → `lint-imports` exits 1 ("No matches for ignored import") → delete the line and the
C19 ledger row in that commit. The failure is loud, so the retirement cannot be missed silently.

## 3. ROWS IT UNBLOCKS

| structure-map row | src → target | class | unlocked by |
|---|---|---|---|
| 79 | `core/config_access.py` → `kernel/config/access.py` | DEDUPE | this ruling, directly (move + shim) |
| 52 | `persona_card.py` → `kernel/contracts/persona_card.py` | ALIGN-LATER | after 79; `persona_card.py:171,710,820` each `from . import config_access` must be re-spelled `from hermes_router.kernel.config import access as config_access` in the same commit (kernel → kernel = legal today, measured: intra-kernel relative imports already pass core-purity) |
| 45 | `instinct_frame.py` → `kernel/contracts/instinct_frame.py` | ALIGN-LATER | after 52 — measured: it holds NO `config_access` and NO `hermes_cli` reference; its only cross-module imports are `persona_card` (`:116`, `:126`), which becomes intra-`kernel.contracts` once 52 lands. So 45 is gated on 52, not on 79 |

### Does the same ruling resolve rows 76-94 (the rest of core → kernel)?
**Yes, without a further contract edit.** Every core importer of config_access is itself one of the 19
core rows (76, 77, 87, 90, 92). While they stay in core they import the shim (`from . import config_access`
→ `hermes_router.core.config_access`, a same-package edge, legal). When each moves to its `kernel/*` target,
its import becomes intra-kernel (legal, no exemption). The C19 line retires at the last one. The other 14
core rows (78, 80-86, 88, 89, 91, 93, 94) neither import nor are imported by config_access and are untouched
by this ruling — they move with their own units and add no core → kernel edge.

### Does it keep the r9' ladder (kernel-purity) reachable without a second contract change?
**Yes.** At the core → kernel rename the ONLY contract change is the one `.importlinter:32` comment already
promises: `core-purity` → `kernel-purity` (source `hermes_router.kernel`, forbidden = the non-kernel modules;
`hermes_router.kernel` itself drops out of its own forbidden list so intra-kernel edges stay legal).
C19 is not a second ladder change — it is a deletion of a line that has gone dead; C6 keeps the same id and
only re-spells the path, and it is already the rule `kernel-no-cli` keeps verbatim (ARCH_SPEC_FIT §6).

## 4. WHAT THE S3 GATE (M04-02) MUST ACCEPT / CHECK

1. `PYTHONPATH=<pkg> lint-imports` → `Contracts: 9 kept, 0 broken.`, core-purity reports **14** ignored
   imports, core-no-cli **2** (measured in the probe; 13/2 at base).
2. `tests/test_m02_10_edge_ledger.py` + `tests/config/test_importlinter_parses.py` green; G4 line
   `direct upward edges 10 — pin 10`; ledger gains C19 with an owner; C6 edge text re-pointed.
3. `core.config_access is kernel.config.access` (alias identity) and `core/config_access.py` body ≤ 8 lines.
4. `docs/structure-map.tsv`: row 79 annotated as shim + KEEP row `kernel/config/access.py`; `structure_check`
   verdict OK, at_target count ≥ the b5616c6 value (50/165).
5. Suite: same 8 M03 target files 107 passed (no behaviour edit beyond the move), plus
   `tests/decision_lane/test_r73_p2_card.py` / `test_r73_p2_envelope.py` 8 passed if persona_card moves in
   the same unit.
6. Gate accepts S3 as complete only after rows 79, 45, 52 are landed; rows 76-94 (minus 79) stay recorded
   as deferred to the core → kernel units, with the C19 retirement trigger named in the S3 record.

## 5. REVERT PATH IF WRONG

`git revert <unblock-commit>` restores `core/config_access.py` as the body and deletes
`kernel/config/access.py`, the C19 ignore line + ledger row, and the C6 re-point (all in one commit, so one
revert). Zero importers change in either direction (the shim keeps all 97 sites pointing at
`core.config_access`), so the revert is a single-commit operation with no cascading edits.
Bounded blast radius: if the alias shim misbehaves (e.g. a test monkeypatches `sys.modules` spelling), the
symptom is a config read returning `{}` — the module's documented "never raises, returns {} on total miss"
contract makes the failure quiet, so the gate check in §4.3 (alias identity) and the config tests are the
detectors; if they miss it, the revert stands clean.

## 6. OPEN ITEM

`docs/edge-ledger.tsv` `source` column carries `carry-set` for every C-row today; C19 is the first row with
`temp-shim`. If a later gate pins that column's vocabulary, C19 is the row to re-class — one cell, not a design
change. Second open: rows 45/52 in the S3 unit must also re-spell `persona_card.py`'s three `from . import
config_access` sites, which the coder brief for M04-01B did not list.
