VERDICT GO-WITH-REORDER — S5 order + port ruling, head ba23c5b (supersedes M3_S5_SPEC.md §5 rows 3-5)
architect 2026-12-31 · verdict_sha_of_head ba23c5b · reviewed_by pending-M04-07R · unit M04-07AR

# M04-07AR — S5 order + port ruling (M04-07D parked blocked before its first move)

Measured at ba23c5b by this unit (commands, not recall):
```
router_core.py: dispatch 563-1208 · _complexity_level 472 · _primary_model 1208 · _consult_no_frontier_config 1217
                _route_independence_armed 1604 (`from .passes import dispatcher_pre as _pre` at 1611,
                `_pre.attestation_armed()`)
kernel/contracts/ports.py : ShownSha only (1 Protocol)
kernel/contracts/          : decision.py instinct_frame.py lane.py persona_card.py ports.py (lane.py = E9, M04-07B landed)
prompts/                   : absent
pipeline/                  : __init__.py deliver.py echo.py emit/{banner,context,inject,provenance}.py  (no route/ package)
grep -rn router_core pipeline/ -> 1 hit, a comment (banner.py:84); 0 imports
contract pipeline-no-upward: forbidden = api, gate, passes, features, lanes (root modules NOT forbidden for pipeline)
AST closure measured at ba23c5b (top-level calls, transitive):
  the 22 orchestrate rows reach 6 names outside the set: _complexity_cfg, _decision_cfg, _lane_enabled (already
  in knobs, delegating wrappers) + _complexity_level (472) + _primary_model (1208) + _consult_no_frontier_config (1217)
  the 5 pending rows reach 2 names outside the set: _obs_warn (51), _note_stage_refusal (190) — BOTH orchestrate rows
  the 5 consult rows: closure 5, no external dep
```

## (d) What closes the cycle — decide first, it drives the order

The dependency is MUTUAL, not one-way: orchestrate needs `_primary_model` + `_consult_no_frontier_config` (pending rows)
and pending needs `_obs_warn` + `_note_stage_refusal` (orchestrate rows). Any order that moves one set first leaves
`router_core <-> pipeline.orchestrate` open for a commit. So:

**RULE D1 — orchestrate + pending land in ONE commit.** 22 + 5 = 27 rows, step 3 (M04-07D, retry). Not two steps.
**RULE D2 — the shim is ONE-DIRECTION: `router_core` imports `pipeline`, never the reverse.** Enforced by contract,
not convention: add `hermes_router.router_core` to `pipeline-no-upward.forbidden_modules` in the same commit
(measured green at ba23c5b: 0 pipeline imports of router_core). A `pipeline -> router_core` import is a
FIX-FIRST at any later step.
**RULE D3 — a row may leave router_core only when its whole backward closure is landed in a layer that is
legal for it.** Measured closure after step 2b (§b) is inside {orch 22, pend 5, knobs 6} + root modules
(frames, complexity, anchor_chain) + the two ports (§e). That is the exact, complete prerequisite set.

## (a) Corrected step order (supersedes M3_S5_SPEC §5 rows 3-5)

| step | unit | content | blocker it clears |
|---|---|---|---|
| 1 | M04-07B | E9 registry data → kernel/contracts/lane.py | DONE (lane.py present) |
| 2 | M04-07C | knobs: 5 of 6 readers | DONE (5 rows; `_complexity_level` left, self-documented in the knobs docstring) |
| 2b | M04-07C2 (NEW, ~20 min) | `kernel/config/knobs.py::complexity_level(complexity_cfg, normalize_level, anchor_configured)`; `router_core._complexity_level` becomes a delegating wrapper passing its own `_complexity_cfg`, `complexity.normalize_level`, and a local `lambda: anchor_chain.load_anchor_chain()` read (root->root, legal). No test redirect (patch surface unmoved while the caller is still router_core). | clears the L0 blocker (§b) |
| 3 | M04-07D retry | ONE commit = 22 orchestrate rows → `pipeline/orchestrate.py` + 5 pending rows → `pipeline/route/pending.py` + ports `AttestationArmed`, `AnchorChain` + `gate/registration.py` `_wire_attestation_armed_port()` / `_wire_anchor_chain_port()` + `pipeline-no-upward` forbidden += `hermes_router.router_core` + patch-site redirects (§a.1) + refusal ring lock split (§a.2) | the cycle (D1/D2), E10 (port), state split (E3), frames (E12) |
| 4 | M04-07E | 5 consult rows → `lanes/frontier/consult.py` + `EnvelopeBuild` port (`features/envelope/unified.py` never imported from lanes; lanes-no-upward has no ignore) | unchanged from the spec |
| 5 | M04-07F | gate/orchestration.py 66 defs → 4 seam modules + 4 pipeline/orchestrate bodies; `_hub()` → ports; `harness-no-upward` contract | unchanged |
| 6 | M04-07G | gate/registration.py → harness/wiring.py + harness/hooks.py; composition root (E8) | unchanged |
| 7 | M04-07H | retire shim, dead ignores, module-map regen | unchanged |

`pipeline/route/` is a NEW package in step 3 (`__init__.py` + `pending.py`); its r8 sibling `route_gate.py ->
pipeline/route/cascade.py` (structure-map row 69) is NOT in this stage — route_gate keeps importing through the shim.

### a.1 Patch surface rule (the cost the coder must budget — measured at ba23c5b)

The shim keeps IMPORT paths (128 test files import router_core). It does NOT keep PATCH points: once the caller
lives in another module, `monkeypatch.setattr(router_core, "_x", ...)` rebinds a name nobody reads.
RULE: **a monkeypatch site follows the definition, in the commit that moves the caller.**
Counted sites to redirect in step 3 (`grep -rhn "monkeypatch.setattr(router_core, \"...\"" tests`):
`_complexity_level` 38 · `_complexity_cfg` 38 · `_decision_cfg` 17 · `_lane_enabled` (knobs) · `_primary_model` 23 ·
`stage_model_swap` 21 · `pending_model_swap` 14 · `peek_pending_swap` 5 · `dispatch` 3 · `_consult_no_frontier_config`
+ the remaining names on a second pass. `aux_consult_min_interval` 8 and `store_consult_result` 4 follow on their
own steps. Gate of the step: `grep -rn "monkeypatch.setattr(router_core" tests` shows only names still defined in
router_core (wrappers not yet moved out).
Target: the owning module's name (`pipeline.orchestrate.<name>`, `pipeline.route.pending.<name>`,
`kernel.config.knobs.<name>`). A wrapper in router_core must keep passing its own global names (the M04-07C
`_lane_enabled(lane, complexity_cfg=_complexity_cfg, ...)` pattern) so any leftover site still bites.

### a.2 State split (blocker 3) — do not split the refusal ring across the commit

`_note_stage_refusal` (190) / `last_stage_refusal` (204) borrow `_PENDING_SWAP_LOCK` (165) and `_SWAP_DONE_MAX` (179).
RULE: in step 3 the refusal ring becomes self-contained in `pipeline/orchestrate.py`:
`_STAGE_REFUSAL_LOCK = threading.Lock()` and `_STAGE_REFUSAL_MAX = 128` (same value, same eviction, no shared lock;
the ring is touched by nothing else). `_PENDING_SWAP_LOCK`, `_SWAP_DONE_TTL` (178), `_SWAP_DONE_MAX`, `_PENDING_SWAP`,
`_SWAP_DONE` go to `pipeline/route/pending.py` with the swap rows. Behaviour is byte-identical; state no longer
crosses the step boundary.

## (b) L0 path for `_complexity_level` — knobs-with-injected-callables, NOT a port

Named: `kernel/config/knobs.py::complexity_level(complexity_cfg: Callable[[], Dict[str, Any]],
normalize_level: Callable[[Any], int], anchor_configured: Callable[[], bool]) -> int`.
The kernel holds no root import (core-purity unbroken); the caller injects. Why not a port: a port is the typed
seam for an implementation the composition root supplies from ABOVE; `complexity.normalize_level` is a pure
function of a root module that lands in `pipeline/detect/complexity.py` (row 27) and `anchor_chain` lands in
`lanes/frontier/anchor.py` (row 18) — a kernel port for either would bind L0 to a seam that dies in S6.
Precedent: M04-07C already did this for `_lane_enabled(lane, complexity_cfg=..., decision_cfg=...)`.
In step 3 the wrapper in `pipeline/orchestrate.py` passes the AnchorChain-port-backed `anchor_configured`
(§e) instead of the root read. Until then router_core passes its local root lambda. Lands as M04-07C2 (step 2b).

## (c) prompts/frames.py — NOT created in S5; the E12 rows move now

`pipeline` may import root modules (measured: `pipeline-no-upward.forbidden_modules` = api, gate, passes, features,
lanes; `hermes_router.frames` is none of them). RULE: `_prompt_injection_flag` + `_strip_injection_clause` move in
step 3 with `from ..frames import flag_prompt_injection / strip_injection_clause` (line-level unchanged apart from
the relative depth). `prompts/frames.py` is structure-map row 47 = **DEDUPE** with `features/banners/frame.py`, i.e. a
merge of two owners, not a move — it is an S6 unit and must not ride inside a move commit. When it lands, these are
two import lines in `pipeline/orchestrate.py`; nothing else in S5 changes. No prompts/ package is created here.

## (e) SeamContext — NO bundle; two narrow Protocols, module-global binding (ShownSha pattern)

`SeamContext` as a bundle is REJECTED: a bundle is a god-object, and its one construction site in the harness would
have to be threaded through every callsite in `passes/dispatcher_pre.py` and `route_gate.py`. The precedent in-tree
(`pipeline/emit/inject.py:86-90` `_SHOWN_SHA` + `set_shown_sha_port`, wired by
`gate/registration.py:1508 _wire_shown_sha_port`) is one protocol per reader, bound once at load.

`kernel/contracts/ports.py` — add, same shape as ShownSha (`@runtime_checkable class X(Protocol)`):
```
class AttestationArmed(Protocol):          # E10: pipeline/orchestrate.py::_route_independence_armed
    def __call__(self) -> bool: ...        #   replaces `from .passes import dispatcher_pre` at 1611

class AnchorChain(Protocol):               # E2/E-ana: anchor-chain reads (pending rows + the complexity fallback)
    def primary_model(self) -> Optional[str]: ...
    def configured(self) -> bool: ...
```
Consumers (module global + setter, no per-call argument):
- `pipeline/orchestrate.py`: `_ATTESTATION_ARMED: Optional[ports.AttestationArmed] = None` +
  `set_attestation_armed_port(port)`; `_route_independence_armed()` = `bool(_ATTESTATION_ARMED())` when set,
  `False` when unset (today's except-branch: an unreadable arming reads UNARMED).
- `pipeline/route/pending.py`: `_ANCHOR_CHAIN: Optional[ports.AnchorChain] = None` + `set_anchor_chain_port(port)`;
  `_primary_model()` = `None` when unset (fail-closed: `_consult_no_frontier_config()` stays True, consults blocked);
  `_consult_no_frontier_config()` unchanged (`_primary_model() is None`).
Wiring (`gate/registration.py`, called from `register()` beside `_wire_shown_sha_port()`):
- `_wire_attestation_armed_port()` → adapter `lambda: dispatcher_pre.attestation_armed()` with the `from ..passes import
  dispatcher_pre` import FUNCTION-LOCAL and resolved at call time, so a test monkeypatch on `dispatcher_pre.attestation_armed`
  still bites.
- `_wire_anchor_chain_port()` → adapter resolving `anchor_chain.load_anchor_chain()` at call time (`endpoint_for("primary")`
  for `primary_model`, `chain is not None and chain.primary` for `configured`).
Who constructs / passes down: the composition root constructs both adapters at `register()` time and binds them as
module globals; the harness seams (`harness/seam_llm_request.py` → `passes/dispatcher_pre.py` → `dispatch`) pass
NOTHING per call. Reason: the pipeline functions are called from 27 prod sites through the shim; a per-call argument
would change 27 signatures for a dependency that is fixed for the process lifetime.
Unwired default is always the fail-closed value (False / None) — a profile whose composition root never ran the
wiring gets no consult and no attestation arming, exactly as today's except branches.

## (f) Corrected §0 ref counts at ba23c5b

| quantity | spec §0 said | coder said | measured now (this unit) |
|---|---|---|---|
| test files referencing router_core | 128 | 127 | **127 .py modules** (`grep -rl router_core tests --include='*.py'`) + 1 non-py (`tests/swallow_baseline.json`) = **128** files. Both numbers were right about different denominators; the spec's missing qualifier was the defect, not the coder's 127 |
| `_test_reset` call sites | 91 | 69 | **70 test FILES** call it through router_core — 69 via the qualified `router_core._test_reset` (91 lines) + `tests/commands/test_v361_completion_audit.py:8` (`from hermes_router import router_core as rc`, 4 `rc._test_reset()` lines) = **95 call lines**. Spec's 91 = lines (qualified only); coder's 69 = files (qualified only); neither was a call-site count |
| files containing `_test_reset` (any name, incl. `anchor_chain._test_reset`) | — | — | 71 |

Corrected wording for the spec: "127 test modules reference router_core (128 files incl.
tests/swallow_baseline.json); 70 test files call `router_core._test_reset` over 95 call lines (91 qualified + 4
via the `rc` alias)." Coder's re-measured line numbers (post-M04-07C) are accepted as the
table's line column for step 3; they supersede the spec table's line numbers, which were taken at 1b70761.

## Ruling

GO-WITH-REORDER. M04-07D as briefed (orchestrate rows first, no port, no pending) was correctly parked: it could not
have moved a single row. The reorder is: M04-07C2 (step 2b, complexity_level knob) → M04-07D retry as ONE commit of
27 rows + 2 ports + the cycle-guard contract + patch redirects → then E, F, G, H as signed.
No re-design of steps 4-7. Everything else in M3_S5_SPEC.md stands.
