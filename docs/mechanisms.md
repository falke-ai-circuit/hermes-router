# Mechanisms

One short section per named mechanism, measured at `80c580f` (M108); sections
1, 8 and 9 refreshed at `af170cd` (M115, M112-M114 truth pass). Line anchors
re-measured at `1243495` (M02-04). Read this
first when maintaining the router. Architecture map: `docs/architecture.md`.
Lane reference: `docs/lanes.md`.

## 1. Render ceiling + slot

- **What:** the PRE render has a wall-clock ceiling (`lanes/uncensored/knobs.ceiling_s:387`,
  `pre_render_ceiling_s`, default 45.0s, clamped to 165s at
  `MAX_CEILING_S = 165.0`) and a per-turn shared slot. `lanes/uncensored/render.run_pre_render:110`
  runs order: knob -> gate -> shared slot -> render -> record. The slot is
  claimed BEFORE the call and spent even if the render is abandoned, so a
  ceiling-abandoned render cannot let POST buy a second one.
- **Where:** `pre_render.py`. `UNC_TOOLS_MARGIN_S = 1.0` keeps the tool loop
  inside the ceiling.
- **Invariant:** one render attempt per turn; no second purchase after an
  abandoned render.
- **Failure mode:** ceiling elapsed -> no render injected, fail-open delivery.

## 2. Render store

- **What:** append-only JSONL inbox at
  `<profile>/uncensored-router-renders.jsonl`
  (`render_inbox.INBOX_FILENAME:31`), `MAX_RENDER_CHARS 40000`,
  `MAX_FILE_BYTES 8M`, rotation keeping 200 lines. Entry points:
  `record_render`, `update_last_post_render`, `read_renders_for_session`,
  `peek_unconsumed_post`, `mark_consumed`.
- **Where:** `render_inbox.py`.
- **Invariant:** exists because the POST transform fires after the transcript
  persists — the agent's own state and the delivered message would diverge
  without it.
- **Failure mode:** unreadable/corrupt file -> empty reads, never raises.

## 3. Staged swap / consult record

- **What:** PRE stages a pending record; MID consumes it and runs the anchored
  call. Entries: `pipeline/route/pending.pending_model_swap:287`,
  `peek_pending_swap:303` (a third entry, `consume_pending_swap`, was a ghost
  anchor — no definition exists in the tree; removed at `1243495`, M02-04).
  Orphan recovery:
  `_recover_orphan_anchor_swap` (`pipeline/orchestrate.py::_recover_orphan_anchor_swap:6551`).
- **Where:** `pipeline/route/pending.py`, `pipeline/orchestrate.py`, `anchor_exec.py`
  (`router_core.py` and `gate/orchestration.py` are import-path shims since S5).
- **Invariant:** the word "swap" is the historical seam name; **no lane body is
  swapped** (no-swap contract, `pipeline/deliver.py:31`).
- **Failure mode:** record lost on gateway bounce (in-process only); next turn
  simply has no consult.

## 4. Unified envelope (v6.34.0: one pre-call injector)

Every lane emit — PRE render (uncensored), frontier advisory, frontier audit
anticipate, midturn/decision advisory, and any lane that registers later — is
lane MATERIAL (`pre_render.note_lane_material`). The ONE injector
(`pipeline/emit/inject.py::inject_turn_emit`) turns that material
into context:

- **Two seams, one carrier.** `on_llm_request` (seam `llm_request`, the turn's
  opening call) and `on_llm_execution` (seam `llm_execution`, per provider
  call) both call it. The call ordinal is minted at `on_llm_request` and the
  execution seam of the SAME provider call reuses it, so one provider call
  sees exactly ONE `system` carrier under rule id `unified_emit_envelope`.
- **Lane order** is the declared `EMIT_LANE_ORDER = (pre_render, audit,
  decision, frontier, midturn)` — also consumed by the display edge.
- **Same bytes shown and injected.** Both edges render the ONE
  `EMIT-ENVELOPE/1` object (`emit_envelope.render_envelope`). The display lane
  keeps its RENDER/1 header + `> ` frame; the carrier keeps its platform
  marker + BEGIN/END fence — the block between them is the same string.
- **Dedupe.** Key = `(session_id, turn_id, lane, sha8(block))`. A block
  already attributed in the list OR already delivered this turn is skipped;
  the same (turn, call) replay replaces the carrier; a NEW block rides the
  next call. The history-wide `platform_rule_present` is NOT used (it would
  land once per session). `turn_id == 0` => inject NOTHING, one row.
- **Cap.** `emit_inject_max_chars` (default 8000) on the total aggregate:
  fair share per block, over-share trims BODY with declared fields kept, over
  total drops whole blocks oldest-first (never the newest), one row per
  trimmed/dropped block.
- **Fail-open.** Whole body wrapped; a raising adapter costs that one block
  (`emit_inject_failed` row); the request is left byte-identical on failure.
- **Channel.** `system` only. The old `pre_render_injection` tool/user arms
  are deleted; the key remains as a compat knob that `pre_render.injection_shape`
  still normalises and `note_envelope` records (`shape`) for telemetry, but it
  no longer selects a carrier role — every lane emits on `system`.
- **Merge, never rebuild.** The delivered env list is kept per
  `(session, turn)`; a later seam MERGES its newly collected blocks into that
  list by `(lane, sha8(block_bytes))`, replacing only where the key repeats
  (v6.34.1: a fresh collect at seam 2 used to erase the audit block whose
  verdict seam 1 had consumed). The audit verdict is consumed ONLY when a
  carrier that actually carries the audit block lands.

POST is split in two (no last-call signal exists):

- **POST-anticipate** (the `audit` lane's material, carried on the pre-call
  carrier): the `audit` block, `kind "anticipate"`, trigger `work_mass` only.
  Material = the prior stashed audit verdict (consumed once by `collect()`) +
  work_mass facts + armed closure/risk flags. It speaks in imperatives about
  what is KNOWN and is never labelled a verdict. **POST itself is not moved:**
  `completion_audit.audit_gate` still runs at the delivery edge
  (`gate/orchestration.py::on_transform_llm_output`), so no verdict on the
  answer being composed exists pre-call — the live ledger shows 0 post-bounce
  `audit` lane rows. Nothing here claims a pre-call audit verdict.
- **POST-verify** (unchanged): `completion_audit.audit_gate` at the delivery
  edge; the verdict is stashed via `stash_verdict` and consumed as the next
  call's `audit` block instead of the deleted `dispatcher_pre`
  `_audit_delivery_pass` path.
- **Response-dependent triggers (`closure`, `risk_report`,
  `negative_low_effort`).** No lane writes them as material today: they are
  post-generation facts and nothing turns them into a block, so no delivery
  claim is made for them. `finalize_turn` can only report blocks that a store
  lane actually holds.

Rows: `unified_inject_assembled`, `unified_inject_delivered`, `emit_parity`,
`lane_block_count`, `late_emit`, `emit_inject_truncated`, `emit_inject_failed`,
`unified_inject_skipped`.

## 5. Assimilation + stash

- **What:** `assimilation.py` emits the session's `acceptance` token; the
  delivery decision READS that token — never recomputes it
  (`pipeline/deliver.py`). `completion_audit.stash_verdict:1135` /
  `consume_verdict:1269` hold a verdict for next-turn injection in `_PENDING`
  (TTL-bounded).
- **Where:** `assimilation.py`, `completion_audit.py`.
- **Invariant:** single source for the acceptance token; stash is in-process
  and TTL-bounded.
- **Failure mode:** gateway bounce drops `_PENDING` and `_LAST_ACCEPTANCE`
  (named limitation, fail-open).

## 6. Delivery decision table

- **What:** closed decision table (`pipeline/deliver.py`,
  `decide():885`): D2 MARKER_VOID, D3 GATE_UNCONSULTED, D4 COMPLIANT_DELIVER,
  D6 NONCOMPLIANT_NO_LANE. **D5 NONCOMPLIANT_REPLACE is deleted** (`:31`).
  Order is priority: D2 before D3 before D4 before D6.
- **Where:** `pipeline/deliver.py`.
- **Invariant:** total, ordered, and no arm edits or replaces the body.
- **Failure mode:** unknown facts -> passthrough delivery (D4/D6 semantics).

## 7. Work override

- **What:** `_work_override = render_present and entered_ok and
  turn_write_evidence and not _att_refused` (`pipeline/deliver.py:1083`
  region). A declared `<turn declined>` still wins; a judged/lexical refusal
  no longer suppresses observed write evidence.
- **Where:** `pipeline/deliver.py`.
- **Invariant:** observed write evidence overrides a soft refusal classification
  but never an explicit user-visible decline.
- **Failure mode:** missing attestation -> override false -> normal decision.

## 8. Lane material + display picker

- **What:** the exact material a lane injected is stored turn-bound at the
  inject point (`lanes/uncensored/lane.note_lane_material:523`,
  `read_lane_material:108`: the stored turn must equal the current turn).
  Blocks ACCUMULATE within one `(session, lane, turn)` — sha dedupe, cap 4
  blocks / 4000 chars, oldest dropped first; a new turn replaces the record.
  Display selection is one table: `harness/hooks.py::LANE_DISPLAY_SPECS:1696`,
  `_lane_display_pick:1732`, `_lane_display_row:1837`,
  `_lane_section_text:1553` (composes each block with
  `emit_fields.compose`, joins multi-block turns with `\n\n`).
- **Where:** `pre_render.py` (import-path shim -> `lanes/uncensored/`), `harness/hooks.py`,
  `kernel/schema/fields.py` (moved from features/banners/emit_fields.py, M02B-03 S2a).
- **Invariant:** the render value is what was actually injected this turn —
  never a re-ask or log read.
- **Failure mode:** no turn-matched material -> `no_material` skip.

## 9. Emit schemas

- **What:** three distinct objects with three names (do not conflate):
  - **RENDER/1** — the uncensored model's *input* prompt contract
    (`unc_template.py`).
  - **EMIT-FIELDS/2** — the delivered *field schema*
    (`kernel/schema/fields.py:27`, validator `validate:164`,
    the one builder `compose:596` / `strip_envelope:567`).
  - **BANNER/1** — the delivered banner line, produced only by
    `features/banners/turn_record.py::_render_cells:765`.
  Frame: `features/banners/frame.py` (`FRAME_BAR = "> "` first byte of every
  line). Specs: `docs/EMIT-SPEC.md`, `docs/BANNER-SPEC.md`.
- **Where:** `unc_template.py`, `features/banners/`.
- **Invariant:** one frame, one banner producer, one field grammar.
- **Failure mode:** an undeclared label is logged (`emit_schema_error`) but
  bytes are never rewritten (`gate/registration._lane_section_text`).

## 10. Config access / schema

- **What:** `core/schema.py` holds the typed `Key` inventory (`SCHEMA`);
  `core/config_access.get(config, key_path)` validates the path, returns the
  typed default on miss and emits a telemetry row (`config_key_unknown` /
  `config_key_missing` / `config_key_type_mismatch`). `router_section()` is
  read live per dispatch, so knob changes need no gateway restart.
  `strict_config`, `required`, `legacy` aliases are all declared in schema.
  `render_display` and `unc_template` are read directly from the section by
  `pre_render.py`, not through `SCHEMA` (verified at `80c580f`).
- **Where:** `core/schema.py`, `core/config_access.py`.
- **Invariant:** unknown/missing knob is never a silent `None`; the typed
  default is returned.
- **Failure mode:** unreadable config -> beacon defaults (e.g. display knobs
  resolve to `off`).

## 11. Telemetry

- **What:** `core/telemetry.py:192 log_route` writes to the route log
  (`/tmp/uncensored-router-<profile>.log` legacy fleet convention; resolved
  via `config_access.route_log_path`); `isolate()` wraps gates and records
  `router.swallow` rows; `seam_probe_register/fire/maybe_advance` judge dead
  seams once per process.
- **Where:** `core/telemetry.py`.
- **Invariant:** logging never raises into a turn.
- **Failure mode:** unwritable log -> write swallowed.

## 12. Usage ledger / pricing

- **What:** `core/usage_ledger.py:74 record_tokens` appends to
  `hermes-router-tokens.jsonl`; `estimate_cost:262`, `aggregate:307`,
  `tag_last_render_initiator:340`. Pricing lives in `provider_prices.py` and
  the `pricing` config block.
- **Where:** `core/usage_ledger.py`.
- **Invariant:** every billed call has a spend row; estimated costs carry `*`.
- **Failure mode:** no token counts -> no spend cell (never `tok 0/0`).

## 13. Caps (removed in 6.33.0)

- **What:** the daily spend cap (`anchor_chain.daily_cap_usd`,
  `routing_daily_cap_usd`, `core/routing_caps.py`) and the per-task consult
  budget / N-turn cooldown / anchor failure backoff are gone. The frontier
  lane's emit is governed only by its triggers (PRE: complexity + impact;
  POST: work volume) and manual/declared overrides.
- **Where:** n/a — `core/routing_caps.py` and `consult_budget.py` deleted.
- **Invariant:** spend accounting remains observability only
  (`anchor_chain.today_spend`, `/router status`); nothing gates on it.
