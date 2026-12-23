VERDICT FAIL docs/RESTRUCTURE-PROPOSAL.md c7af520 (design review; no suite run — document review, not a code gate)

Reviewer: reviewer. Scope: r2 as a design document, measured against the tree at c7af520
(code unchanged since f50dee8, 6.32.0). Round-1 review:
reviews/restructure-proposal-2edc30d-2026-12-22.md. Method: every count re-measured, every
§2.8 "pinned by" row checked against the mechanism it names, every edge in §1.3 traced
into the E-table, every gate read for feasibility. SHAPE none — document review, no code.

## Blocking findings

### N1 — The S5 exit gate cannot be met: a `layers` contract with `allow_indirect_imports = False` (§2.1 rule 3 l.142-147; §2.8 row 1 l.384; §3 S5 l.428)
`.importlinter` l.7-25 already records the measurement: `type = layers` checks transitive
routes, **has no `allow_indirect_imports` field** (import-linter 2.15), and a transitive
ladder is not reachable by config — 11 illegal pairs / 45 routes at e846ae9, still broken
with the hub exempted, 4 illegal pairs / 5 routes left even with every hub edge
neutralised. r2's D13 (l.124) quotes this record, and then S5 (l.428) sets as its abort
condition "import-linter `layers` contract live with `allow_indirect_imports = False`" and
rule 3 claims enforcement "by `layers` + `forbidden` contracts". A milestone whose gate is
defined by an impossible contract can never pass; the only reading that lets it pass is a
silent downgrade.

Second defect in the same clause: `forbidden` with `allow_indirect_imports = False` checks
**direct** edges only. Rule 3 states the invariant as "a module may import only from its
own layer or those to its left", which is a reachability statement. Direct-only enforcement
does not pin it: a lane that reaches pipeline through two hops passes.

Fix: state rule 3 as a **direct-edge** invariant; make the S5 gate "N `forbidden` contracts,
one per layer boundary, rewritten against the §2 paths, `allow_indirect_imports = False`,
plus a recorded informational report of transitive routes (not a gate condition)"; carry the
unpinned transitive routes as D13 debt with an owner, not as a gate. Delete the word
`layers` from S5 and §2.8 row 1.

### N2 — D10's baseline number is three re-pins stale, and the "may only shrink" rule is contradicted by the file's own history (§1.4 D10 l.121; §4 l.439-443)
At HEAD, `tests/baseline_failures.txt` parses (scripts/baseline_check.py `read_baseline`)
to **40 required + 7 optional = 47 pinned ids, 0 errors** — not "21 red = 9 required + 12
optional". The 21/9/12 figure is the file's *top comment block*, written at the 2026-10-31
R78-U M9 re-pin; the file has since been re-pinned at M34-19 (2026-11-04), M36-03
(36 required rows added) and M40-12 (2026-11-14). §4 l.440 repeats 21/9/12 as the number
the gate will compare against, so the reader is told to expect 21 reds and the gate will
report ~40.

§4 l.443 "The baseline file may only shrink" is false against that history (21 → 47 rows;
M36-03 added, M40-12 removed 6). The commit that added 36 rows is cited in the file.

Fix: cite the measured `required=40 optional=7` with the command that produces it; rewrite
the rule as "net required-red may not grow; an addition needs a cited dead id and a
countersign" — which is what the repo actually does.

### N3 — F6 re-opened: the drift check is regex-gated, so extending prefixes does not make the target tree visible (§3 S0 l.422; D14 l.125)
`scripts/docs_drift_check.py:12` — `PATH_RE = re.compile(r"`((?:core|features|passes|gate|api|lanes)/[A-Za-z0-9_./-]+\.py)`")`.
The *regex* admits only the five old area names; the `prefixes` list at l.21 is only the
existence-resolution list consulted after a match. S0's deliverable is "extend
`docs_drift_check.py` path prefixes to the §2 names **before** any doc rewrite". Extend
l.21 alone and `kernel/config/schema.py` is never matched, hence never checked — the check
goes on reporting OK on exactly the paths the rewrite introduces. This is the same
false-green F6 named, one line deeper.

Fix: S0 deliverable = rewrite `PATH_RE`'s alternation to the target area names (or drop the
prefix alternation and match any backticked `.py` path), **and** add a negative control:
seed one doc row naming a nonexistent `kernel/…` path, require exit 1, record it in the
gate line. Without the negative control the gate cannot be shown to see the new tree.

### N4 — Rule 7 / D12 "zero hits today" is produced by the grep anchor, not by the tree; the new pin is red at base (§1.4 D12 l.123; §2.1 rule 7 l.157-158; E4 l.174; §2.7 l.378)
`grep -rnE '^(from|import) (tools|scripts|benchmarks)'` returns 0 because both hits are
inside functions (the document itself says the L0 edges are "deferred inside functions").
Un-anchored grep finds two package-side sites:

- `core/turn_provenance.py:322` — `from tools.skill_provenance import get_current_write_origin` (named in E4)
- `api/router_tools.py:498` — `from tools import approval_context as _ac` (**not named anywhere**)

So: (a) "zero hits today" is false as an evidence claim; (b) E4 declares "the one external
exception" and there are two; (c) §2.7's `tests/test_no_dev_imports.py` (new) plus the
standing rule "pins bite at base (pin written first, shown red on the pre-step tree)"
describes a pin that is red at base on both sites — the exemption has to be specified or
the pin cannot land. Additional hazard: repo `tools/` has no `__init__.py` but sits on the
package root, which after S2 is the import root — a bare `import tools` may bind to the repo
directory and shadow the external Hermes `tools` package that E4 depends on.

Fix: list both sites in E4; state the exception list as two; define the pin's matching rule
(AST-based, not column-0 regex) and its exemption mechanism; add the shadowing note to E4
and a named test that the repo `tools/` cannot be imported from package code.

### N5 — §1.2 coverage numbers do not reproduce (§1.2 l.48-49, table l.55-68)
Substring scan of the cluster table (lines 55-68) over the 147 module names finds **94 of
147** named, not 116. 42 non-`__init__` modules (12,101 LOC, 14.4% of 84,309) are unnamed,
against a claimed 31 modules / 8,489 LOC / 10.1%. Unnamed and not in the "largest unmapped"
list: `core/turn_provenance.py`, `core/budgets.py`, `core/patchpoints.py`,
`features/patterns/engine.py`, `lanes/builtins.py`, `intent_classifier.py`,
`semantic_classifier.py`, `lane_certify.py`, `instinct_frame.py`, `echo_reprompt.py`,
`closure_pass.py`. Also `features/detection/rule_table.py` and `passes/dispatcher_knobs.py`
each appear in two rows, so a distinct-module total of 116 with 31 unmapped cannot both
hold (147 − 116 = 31 assumes no duplicates).

The unmapped set is the part of the tree with no target destination, which is why it
matters for S2: `core/budgets.py`, `core/patchpoints.py`, `features/patterns/engine.py`
and `lanes/builtins.py` are all in the 42 and none is mapped in §2.4.

Fix: re-measure with a stated method (AST or name-set intersection), publish the list, and
add §2.4 destinations for the 42 (at minimum the ones above).

### N6 — E9 is a deferral, not a destination; the router_core evidence is circular (§2.1 E9 l.179; §2.4 l.302)
Round-1 condition 6 asked for the router_core split "destination edge-by-edge; no 'helpers'
bowl". E9's resolution reads "**S5 precondition**: the split is specified edge-by-edge
before the step starts" — it names no destination. §2.4 l.302 then points back: "its own
step, destination per edge (§2.1 E9)". Two clauses that defer to each other.

The measured import set is small enough to resolve now: `router_core` imports
`lanes.registry`, `passes`, `route_gate`; `completion_audit` and `anchor_exec` import
`router_core`; `completion_audit` imports `gate.orchestration`. Note `router_core → passes`
becomes a **pipeline → harness** edge under the target tree and is not in E9's edge column
at all (E9 names only lanes→harness and the pipeline↔lanes cycle).

Fix: replace E9's resolution with the actual destination per import (`lanes.registry` →
kernel/contracts/lane.py via E5; `passes` → the harness seam; `route_gate` → pipeline/route),
state the owner per row as E1-E8 do, and make "edge-by-edge spec exists, reviewed" a
precondition *with a reviewer-attached artefact*, not a promise.

### N7 — §2.8 rows are pinned by mechanisms that do not exist and are not scheduled (§2.8 l.382-391)
Checked each "pinned by" column against the mechanism:

- l.391 deprecation policy, "`shim_deadline` check" pinned by `scripts/ci.sh` — the token
  `shim_deadline` occurs in this repo only in this proposal. `scripts/ci.sh` runs
  lint-imports, docs-drift and baseline; it has no such check. No milestone in §3 writes it.
- l.389 pre-commit (ruff + mypy) — `.pre-commit-config.yaml` does not exist. No milestone
  creates it. mypy has no config file of any kind (no pyproject/setup.cfg/mypy.ini) and
  "mypy incremental (new modules only)" has no step.
- l.387 ADR row pinned "review" — not a mechanism; nothing fails.
- l.385 tests-mirror row pinned "gate name-diff" — §4 defines no name-diff gate; the gate
  runner is a failure-set comparator (gate_classify → baseline_check). "name-diff" appears
  only as an S2 gate phrase.
- l.384 is N1.

Fix: give §2.8 an owner + step column and mark every unscheduled mechanism "planned — Sx,
owner"; either schedule `shim_deadline`, `.pre-commit-config.yaml` and a mypy config in S0
or S2, or delete the rows. "Pinned by review" is not a pin.

### N8 — The version rule excludes the milestone it schedules (§3 l.399-401, S4b l.427)
Rule: "it moves only when the tree is actually import-breaking: `7.0.0-rc1` at S4b close".
S4b retires `debug_banner.py` — emit-visible, not import-breaking; the import-breaking step
is S5 (gate/orchestration → harness seams + pipeline/orchestrate, seams created). Either
the criterion is wrong or the placement is: as written, the rc is cut at a milestone the
stated criterion does not admit, and the actual import break lands in an rc-era tree.

Fix: state the criterion as "moves when an external-visible surface changes (emit bytes or
import paths)" and keep rc1 at S4b, or move rc1 to S5 close and say S4b ships as 6.33.

### N9 — The Tier-1 gate — the one every byte-identity claim rests on — has no corpus (§4 l.447-451; S4a l.426)
"frozen corpus (~40 asks: battery transcripts, each lane's positive and negative, the four
edge classes) replayed offline with LLM/aux ports stubbed from recordings. Tolerance zero."
No corpus, no recordings and no stub port layer exist in the tree; `benchmarks/` drives a
live gateway (behavioral_battery.py opens a gateway connection and a real session), and
`tests/fixtures` holds unit fixtures. No milestone in §3 builds the corpus or the stubs.
S4a's and S4b's gates are defined entirely in terms of this artefact.

Fix: add a named deliverable with owner + step (before S4a) that builds the corpus,
records the port fixtures, and pins the stub loader; or downgrade S4a's gate to a named
existing test and say which.

### N10 — E8 names no loader path; the inversion is asserted, not specified (§2.1 E8 l.178)
"invert: `surfaces` registers itself into the harness (`register_surface(...)`), harness
never imports surfaces". Nothing then imports surfaces at all: `plugin.yaml` lists
`provides_tools: [router_status, router_control]` as bare names, and registration today
happens by `ctx.register_tool` inside `api/router_tools.py:663-696`, reached through
`gate/registration.py:39`. An inversion needs a named entry path (plugin manifest field,
entry point, or a harness-side import of a *declared* surface module). The proposal does not
say who calls `register_surface`, and after `api/` becomes `surfaces/` the manifest still
only names tools, not modules.

Fix: state the loader path in E8 (which field or entry point causes Python to import
`surfaces/…` without harness importing it), and add it to the §2.7 manifest-surface pin,
which already claims to pin `provides_tools`.

### N11 — Numbers and labels that do not survive one command (§1.1 l.39-44; D9 l.120; S4b l.427; §2.4 l.274-277)
- §1.1 l.39-41 "decision.py 6,646 · gate/orchestration.py 5,343 · decision_midturn.py 2,724":
  measured 6,645 / 5,342 / 2,723 (completion_audit 3,959 and anchor_exec 3,077 reproduce).
  Same +1 in §2.4 l.295-296 ("5,343" / "registration.py (2,196)" → 5,342 / 2,195). The
  aggregate 147 / 84,309 / 42,984 reproduces exactly, so the document mixes two counting
  conventions in the same section.
- §1.1 l.39 "19 files ≥1,000 lines = 42,984 LOC = 51.0%" reproduces (42,984/84,309 =
  50.98%). "45.4%" reproduces (38,248/84,309).
- D9 l.120 "42 `docs/*.md` (7,499 lines)": measured 43 / 7,831. "41 `reviews/` dirs":
  measured 39 dirs (42 entries). "3 stale `CHANGELOG_R12*`": the glob matches 2
  (`CHANGELOG_R12.md`, `CHANGELOG_R12b.md`); the third is `CHANGELOG_R13.md`.
- §1.1 l.42 "Namespace collisions:" followed by four *distinct* classifier module names.
  They are four entry points with different failure semantics (D5); none collides with
  another. Only the `dispatcher_pre` pair is a collision.
- S4b l.427 "runtime trace of the 27 call sites": 27 is the file count, 148 the reference
  count, 142 the line count (all three reproduce). Call sites were never counted.

Fix: renumber from a single script (one convention: `len(f.read().splitlines())`), and
relabel the two items above.

## Round-1 findings — closure

| round-1 | landed? | note |
|---|---|---|
| F1 edge table with owner+step | yes, except E9 | E1-E8 plausible and owned (E1/E2 same-layer merges; E3 constant to kernel/contracts/format.py; E5 contract data to kernel/contracts/lane.py matches what the 5 importers actually pull: `contract_kind`, `lane_id_for_value`, registry; E7 pack move). E9 = N6. "lanes as DATA below L0" sentence deleted. |
| F2 D12 struck; D3 restated; D6 counts; D10 | partly | D12 strike of the "10 modules" claim correct (`tools/` is one package, 10 modules under detcorpus/, no `__init__.py`); D3 correct (4 collisions, three 20-line shims, `render_decision_banner` is a def at render_payload.py:239); D6 correct (148 refs / 27 files / 142 lines / 66-11 root-only, debug_banner.py 660) ; D10 rows now cite baseline_failures.txt + baseline_check.py — but the counts are N2 and the zero-network guard is correctly reclassified as a policy decision. |
| F3 S4 split | yes | S4a behaviour-identical (corpus byte-identity), S4b own step with trace-first, named emit golden, per-owner migration. Gate depends on N9's corpus. |
| F4 baseline gate cited | yes | with N2's number defect. |
| F5 import-enforcement claim | yes | `.importlinter` 8 forbidden contracts confirmed (grep `type = forbidden` = 8), `allow_indirect_imports = True`, no `tests/test_import_graph.py` globally; `scripts/ci.sh` runs `lint-imports`. New defect on the remedy: N1. |
| F6 S0 ordering | no | N3 — the regex, not the prefixes, is the gate. |
| F7 pins | mostly | fail-open per seam, portability (tests/portability = 5 files), EMIT-FIELDS/2, delivery D-table, config-writer, key paths all present in §2.7 with named files; the named existing pins exist (`tests/emit_schema/test_m121_unified_fields.py`, `tests/delivery/test_m95_render_template.py`, `test_m35_14_decision_point.py`). But the dev-instrument pin is N4. |

## What holds (measured at c7af520)

- 147 modules / 84,309 LOC reproduce exactly (57+1 root = 46,061; core 21/10,312; features 25/9,319;
  gate 4/7,642; api 7/3,407; scripts 12/2,384; passes 4/1,939; tools 10/1,427; benchmarks 3/1,247;
  lanes 3/571). tests/ 458 files / 89,449 LOC reproduce.
- D1: `len(SCHEMA) == 212`, plugin.yaml `config_schema` = 93 keys — both reproduce.
- §1.3: 5 `features/*` → `lanes` modules reproduce (rule_table:151, domain_gate:42,
  patterns/engine:101, banners/turn_record:30, envelope/unified:53). 7 documented upward
  edges reproduce (gate/registration.py:39 → six api names; passes/dispatcher_pre.py:36 →
  api.router_tools). L0-up 4 edges reproduce; hub `__init__.py` imports neither api nor
  gate. `lanes/builtins.py` imports lanes.registry at l.17 and opens the pack unguarded at
  l.37. `gate/registration.py` legacy-alias shim confirms the `_sys.modules` alias trick is
  the existing back-compat mechanism.
- D15/D16 reproduce (latest tag v6.30.1; shared copy at 6.19.5).

## Hostile attacks run

A1 every number re-derived with one script (caught N2, N5, N11). A2 every §2.8 "pinned by"
resolved to a file/command, grepped for the named symbol (caught N7). A3 every §1.3 edge
traced into E1-E9 and re-grepped for edges absent from both (caught E9's `passes` gap, N6).
A4 every gate read as "what command returns 0, and can that command fail" (caught N1, N3,
N9). A5 pin-vs-base: ran the proposed pins' existence assumptions against the tree (caught
N4). Recipient: the coder who starts S0 off this document. Drift check: round-1 findings
were verified against the r2 lines that claim them, not against r2's summary table.

## Conditions for the next round

1. N1: rule 3 direct-edge only; S5 gate = per-boundary forbidden contracts; drop `layers`.
2. N2: publish measured baseline counts (40+7) and the "net red may not grow" rule.
3. N3: S0 rewrites PATH_RE and adds a negative control.
4. N4: both dev-instrument sites named; pin rule + exemption specified.
5. N5: re-measured coverage + destinations for the 42.
6. N6: E9 edge-by-edge now; `passes` row added.
7. N7: owner+step on every §2.8 row, or delete the row.
8. N8, N9, N10, N11 as stated.
