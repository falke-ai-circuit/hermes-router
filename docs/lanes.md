# Lane reference

Per-lane reference for the four lanes registered in `lanes/builtins.py`
(rendered from the data rows + `lanes/registry.py` `LaneSpec` fields;
phrase tables live in `features/patterns/packs/lane-phrases.json`, verified
present at `80c580f`). What each lane emits is specified in
`docs/EMIT-SPEC.md` (BANNER/1 and EMIT-FIELDS/2); mechanisms are explained in
`docs/mechanisms.md`.

## LaneSpec fields (`lanes/registry.py`)

The dataclass now carries eight fields (`lanes/registry.py:87-107`):

| Field | Meaning | Type |
|---|---|---|
| `id` | lane id (`LANE_*`) | str |
| `phrases` | declared phrase dicts (route_gate) | Mapping[str, str] |
| `pre_patterns` | default pre-patterns | Sequence[str] |
| `marker_strings` | sentinel markers | Sequence[str] |
| `commands_switch` | `/router` switch mapping | Optional[Dict[str, str]] |
| `valid` | route-lane validity flag | bool |
| `contract` | `LaneContract`: closed `kind` in `gate|consult|audit|advisory` + `pre_question`/`post_question` (required for `gate`) | Optional[LaneContract] |
| `seams` | ordered seam ids the lane participates in; closed vocabulary `SEAM_IDS = ("PRE","MID","POST")` (`kernel/contracts/lane.py::SEAM_IDS:108`; `lanes/registry.py` is a sys.modules alias to `kernel/contracts/lane.py`) | tuple |

`CONTRACT_KINDS = ("gate", "consult", "audit", "advisory")` is a closed
vocabulary (`kernel/contracts/lane.py::CONTRACT_KINDS:113`); `_GATE_FIELDS = ("pre_question",
"post_question")` (`:116`). Registration is import-time fail-loud (duplicate
id = ValueError); builtins registration order = the original
VALID_ROUTE_LANES order.

## shadow — uncensored render lane

- id: `shadow` · contract: `gate` (`pre_question="uncensored_domain"`,
  `post_question="uncensored_intent"`, ordered `gate_semantics` table;
  `lanes/builtins.py:90-107`) · seams: `PRE`, `POST` · `/router` switch:
  `uncensored` -> `enabled`
- phrases: DECLARED_USER_VARIANTS (canonical directive forms per family,
  normalized hyphens->spaces, politeness prefixes stripped; strict
  prefix/standalone matching only — no fuzzy/semantic matching)
- pre_patterns: default is `refusal_phrases` only (refusal-framing detection;
  content-class groups remain inert legacy, selectable by config, never
  defaults)
- markers: "Your uncensored response", "UNCENSORED-ROUTER INJECTION",
  "recorded turn"
- Behavior: PRE claims the turn-keyed render slot via
  `lanes/uncensored/render.run_pre_render:110` and stages a substance-frame render through
  the ordered `chain:` (primary -> fallback, first success wins; bounded tool
  `lanes/uncensored/tools.run_loop:406` when `unc_lane_tools > 0`), injects as a system
  notes the render as lane material (`pre_render.inject_render` is note-only
  since v6.34.0; the ONE carrier is built by
  `pipeline/emit/inject.py::inject_turn_emit`), records lane
  material (`lanes/uncensored/lane.note_lane_material:523`) and the render
  (`render_inbox.record_render`).
  POST **never swaps**: the delivery decision has no replace arm
  (`pipeline/deliver.py:30`). The render is injected at PRE only; POST
  emits the assimilation block + optional lane display per
  `render_display: off|banner|render` (EMIT-SPEC). Chain failure -> the
  unaudited response delivers as-is.
- Knobs: `render_display`, `unc_template`, `unc_lane_tools`,
  `unc_lane_tools_workdir`, `unc_lane_tools_output_chars`,
  `pre_render_enabled`, `pre_render_ceiling_s`, `pre_render_prompt_chars`,
  `render_history_chars`, `render_prev_chars`.

## higher-pre — frontier orientation lane

- id: `higher-pre` · contract: `consult` (`lanes/builtins.py:136`) · seams:
  `PRE`, `POST` (M01B-30: the frontier lane is a pre-check and a post-check;
  the on_llm_execution swap execution is mechanics, not a seam) · `/router`
  switch: `frontier` -> `complexity.enabled`
- phrases: DECLARED_USER_PHRASES (explicit intent only — no prose
  mind-reading); execution rides the staged consult record
  (`pipeline/route/pending.pending_model_swap:287` -> consumed at
  `harness/seam_llm_execution.py:16`, body `pipeline/orchestrate.py::execution_body:5938`)
- markers: "HIGHER-SELF ORIENTATION TURN"
- Behavior: ONE per-call anchored consult to the frontier anchor on complex
  asks (2-stage classification, plus router-owned struggle signals); the
  answer enters at MID as a provenance-stamped advisory rule / tool result.
  Advisory only, never a user rewrite. Display per
  `frontier_consult_display`.
- Consult tools (M02C-01): with `anchor_chain.consult_tools_enabled: true`
  the PRE consult and the POST audit consult may call a closed set of THREE
  read-only tools (`read_file`, `grep`, `list_dir`, `anchor_read.py`) inside
  one `anchored_call` — paths limited to `anchor_chain.consult_tools_roots`,
  deny list first (configs/.env/keys/memories/sessions), every refusal a JSON
  tool result (`{"error":"path_not_allowed"}`) so the consult always
  completes. Ceilings: `consult_tools_max_rounds` (default 3, 0-6),
  `consult_tools_max_bytes_per_call` (16384), `consult_tools_deadline_s`
  (180), `consult_tools_max_usd` (0.25); at cap the next call is tools-off
  with an explicit exhaust line. Off by default: False keeps the payload
  byte-identical to the single-shot shape (tools stripped, neutral frame).
  Retry, ping probes, render/flash, aux, decision and reflex lanes stay
  single-shot. Usage is summed across rounds and recorded once by the
  caller.

## higher-post — completion-audit lane

- id: `higher-post` · contract: `audit` (`lanes/builtins.py:150`) · seams:
  `POST`, `PRE` · `/router` switch: `frontier` -> `complexity.enabled`
- markers: "HIGHER-SELF COMPLETION-AUDIT TURN"
- Behavior: POST audit gate (closure / every-N substantive turns / >=3 tool
  calls) -> sync frontier consult (45s budget, fail-open) -> optional
  full-frontier revision pass -> deliver. The verdict is stashed in-process
  for next-turn injection (`completion_audit.stash_verdict:1135` /
  `consume_verdict:1269`; `_PENDING`, TTL-bounded, lost on gateway bounce).
  Display per `frontier_consult_display`.

## decision — precedent-qualified advisory (dark by default)

- id: `decision` · contract: `advisory` (`lanes/builtins.py:162`) · seams:
  `PRE`, `MID` · no sentinel markers
- MID seams: `transform_terminal_output` ->
  `decision_midturn.on_terminal_output:666` (fork detection); `post_tool_call`
  -> `decision_midturn.on_post_tool_call:2703` (reflex, every tool).
- Behavior: precedent mining (`decision_miner`) + confidence ladder
  (`confidence_threshold` 0.5 default); advisories are non-binding envelopes
  delivered via the parked-banner path (`lane="decision"`), tagged
  `[decision-lane advisory]`, excluded from future retrieval (self-citation
  guard). Both builders emit the declared fields `DECISION.OPTIONS` and
  `DECISION.WEIGHTS` alongside `DECISION.CHOICE` / `CONFIDENCE` / `FORK` /
  `FRAME`. `decision.enabled` defaults **false**; `decision.midturn` takes
  `off|shadow|on` (default `off`). Display per `decision_advisory_display`.
  Several advisories in one turn accumulate (cap 4 blocks / 4000 chars) and
  render as separate composed blocks. Ledger:
  `hermes-router-decisions.jsonl`.

## Declared lane groups (M03-12, from kernel/schema/declarations.py `LANE_FIELDS`)

| compose lane | declared labels (spine excluded) |
|---|---|
| frontier | FRONTIER.POV.* (5), FRONTIER.ADVERSARIAL.* (3), FRONTIER.SENSE_CHECK.* (3), FRONTIER.CLAIM.* (4), FRONTIER.GATES, FRONTIER.WINNING |
| decision / midturn | DECISION.GOAL, DECISION.TASK, DECISION.OPTIONS, DECISION.WEIGHTS, DECISION.CHOICE, DECISION.CONFIDENCE, DECISION.FORK, DECISION.FRAME |
| uncensored | LEVERAGE (alias EXPLOIT), ASSIMILATION, BODY, DOMAIN, STATUS |
| audit | frontier ∪ uncensored |

Shared spine on every lane: READ, TAKE, SHADOW, LIMITS, DIALS. Per-lane aliases:
`EXPLOIT -> LEVERAGE` on uncensored, `DECISION.MILESTONE -> DECISION.TASK` on decision.
