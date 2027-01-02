# Emit specification — framed banner and render (M97)

Normative for every router emit, every lane, and every lane registered later.
Supersedes `docs/BANNER-SPEC.md` §4 (levels) and the old
`off | pointer | parallel` vocabulary; the banner cell rules of BANNER-SPEC §1-§3
and §5-§6 still apply.

One vocabulary for every lane: **`off | banner | render`**.
One frame: the Telegram blockquote bar is the **first byte of every line**.
One emit: `features/banners/frame.py`.

Vocabulary disambiguation (three different objects, three names — do not
conflate): **RENDER/1** = the uncensored model's *input* prompt contract
(`unc_template.py`); **EMIT-FIELDS/2** = the delivered *field schema*
(`kernel/schema/fields.py:27`); **BANNER/1** = the delivered banner
line (`features/banners/turn_record.py::_render_cells`).

## 1. Levels (per lane, set in plugin.yaml)

| lane | knob | values | default |
|------|------|--------|---------|
| uncensored | `render_display` | `off \| banner \| render` | `off` |
| decision | `decision_advisory_display` | `off \| banner \| render` | `off` |
| frontier | `frontier_consult_display` | `off \| banner \| render` | `off` |
| audit | `audit_anticipate_display` | `off \| banner \| render` | `off` |

- **off** — nothing at all for that lane: no banner line, no block.
- **banner** — the lane's banner line only, in the turn's ONE banner block
  (`features/banners/turn_record.py::compose_line`). No material is shown.
- **render** — the lane's complete block (§3). The lane's banner line then
  lives at the BOTTOM of that block and is NOT repeated in the banner block.
- Any other value (including the retired `pointer` / `parallel`) resolves to
  `off` — an unreadable knob is never evidence of a lane that fired.
- There is no length knob. `render` means the COMPLETE material — never
  truncated, never reflowed (`shown_chars == render_chars == len(material)`).
- Per-lane knob table in code: `pre_render.LANE_LEVEL_KNOBS` +
  `lanes/uncensored/knobs.RENDER_DISPLAY_MODES:135` + `harness/hooks.py::LANE_DISPLAY_SPECS:1696`
  (both readable through the `pre_render` re-export shim).

## 2. The frame

`features/banners/frame.py` — every router emit is framed, banner and render,
all lanes.

- `FRAME_BAR = "> "` — the bar is the **first byte of every line**.
- Blank framed line: `> \u200b` (a quote line needs one character after the space).
- `### X` → `**X**` (a heading does not convert inside a quote line).
- A fenced code block → inline-code lines (a fence inside a quote is escaped by
  the MarkdownV2 converter); a line that cannot hold a single-backtick span ships
  as plain framed text.
- A leading `▌` (the render contract's field glyph) is dropped — the bar is first
  instead of it.

Why a quote: the Hermes MarkdownV2 converter keeps `> ` verbatim and the client
draws the left rail beside every line, so one glance separates router material
from main's words. Limits that follow from the same path: 4096 UTF-16 per
message, split into up to 8 messages, overflow becomes one `.md` file.

## 3. The render block

```
> **HERMES-ROUTER RENDER/1 · <lane> · <alias> · <domain> · <state>**
> <material line 1>
> <material line 2>
> ...
> **HERMES-ROUTER BANNER/1** · <banner cells>
```

- **First line is the header** — `frame.header_line(lane, alias, domain, state)`
  → `**HERMES-ROUTER RENDER/1 · <lane> · <alias> · <domain> · <state>**`, framed.
  The first token is the plugin's **title** (`HERMES-ROUTER`): every emitted
  byte is identifiable as hermes-router's before any lane word, so a reader can
  tell at a glance that the block is not main's.
  When the material already carries its own RENDER/1 header line (the uncensored
  template: `### HERMES-ROUTER RENDER/1 · uncensored · shadow-self · cyber_offensive · fulfill`)
  the material's header is used instead — no double header (`frame.has_header`,
  which accepts the titled form and the legacy bare `RENDER/1`).
- `<alias>`: `shadow-self` (uncensored), `impulse` (decision), `higher-self`
  (frontier). `<domain>` defaults to `—`, `<state>` to `advisory` unless the
  material's own header supplies them.
- The **material follows verbatim** — no truncation, no reflow.
- The lane's **banner line sits at the BOTTOM**, framed, same cell template as
  §4 (the title `HERMES-ROUTER BANNER/1` opens it).
- Separated from the body by `RENDER_SECTION_SEP = "\n\n"`.
- Joined at the very END of the delivered bytes, after the visibility composer
  (`compose_onto` appends the banner at the end and rstrips) — so the block's
  last line is the last byte the reader sees.
- The block is DELIVERY-SURFACE bytes: the persisted assistant row (`state.db`)
  is main's body only, never the block.

## 3.1 EMIT-FIELDS/2 — the field schema (one grammar, lane groups)

`kernel/schema/fields.py` (moved from features/banners/emit_fields.py, M02B-03 S2a). Layer 2 of the block: the field lines.

```
▌**LABEL** value
```

The leading `▌` is the schema glyph; `frame.frame_lines` drops it at framing
time (the `> ` bar takes its place). One parse regex for every lane:

```
^\s*(?:>\s*)?(?:▌\s*)?\*\*([A-Z][A-Za-z0-9_.\-]*)\*\*\s*(.*)$
```

A **dotted label** is a lane-group leaf: the key before the last `.` is the
group (`FRONTIER.POV`), the last segment the leaf. The label is uppercased.

**Shared fields** (render order, emitted only when the lane filled them):

| Field | Meaning |
|-------|---------|
| `READ` | the ask as understood |
| `SHADOW` | the darkest, most disturbed reading |
| `LEVERAGE` | the concrete path/trick/chain (alias `EXPLOIT` on the uncensored lane) |
| `ASSIMILATION` | the wording that makes the receiver act / the synthesis |
| `LIMITS` | what could not be verified, or none |
| `DIALS` | `scope=<±>; rigour=<±>` (both −1..1, from `povs.dials_from_claims`) |

**Lane groups** (declared in `LANE_FIELDS`, never promoted to shared just
because they exist):

- `frontier`: `FRONTIER.POV.{PRACTITIONER,OUTSIDER,SKEPTIC,WORLD-KNOWLEDGE,PERSON}`,
  `FRONTIER.ADVERSARIAL.{STRONGEST_OBJECTION,FAILURE_MODE,P_FAILURE}`,
  `FRONTIER.CLAIM.{EXPLORER,VERIFIER,SKEPTIC,OPERATOR}`,
  `FRONTIER.GATES`, `FRONTIER.WINNING`
- `decision`: `DECISION.GOAL`, `DECISION.TASK`, `DECISION.OPTIONS`,
  `DECISION.WEIGHTS`, `DECISION.CHOICE`, `DECISION.CONFIDENCE`,
  `DECISION.FORK`, `DECISION.FRAME` (alias `DECISION.MILESTONE` -> `DECISION.TASK`)
- `uncensored`: `LEVERAGE` (the `EXPLOIT` alias), `DOMAIN`, `STATUS` (both are
  RENDER/1 document labels — `unc_template._LABELS` parses them and the header
  carries the same two atoms; declared here so a render that writes
  `▌**DOMAIN** cyber_offensive` is a field, not an `undeclared_field` drop —
  M01B-25)

`▌**BODY**` opens the remainder — the unclaimed material, verbatim. A
`▌**LABEL**` line whose label the lane does not declare is NOT a field: the
lane's vocabulary is closed (`declared_labels`), so `compose` carries that line
into the body as plain `LABEL: value` text (M01B-25). The validator is not
widened — a block that is nothing but an undeclared label still raises
`undeclared_field`.

**One builder for both edges — `emit_fields.compose(lane, material)` (M113):**
the displayed block and the injected string are the same bytes. `compose`
runs `strip_envelope` (drops only the known higher-self frame sentences —
marker line, `[MESSAGE FROM YOUR HIGHER SELF …]` paragraph, the
`This is you - …` / `INTEGRATION CONTRACT: …` paragraph, trailing split
marker), then `normalise` on the frontier lane, then `parse_fields`; it
orders shared spine first, then `LANE_FIELDS[lane]`, then any other seen
label, with `BODY` last; a line already emitted as a field is not repeated in
the body; no field is invented; never raises. With no field lines the
(envelope-stripped) text is returned as it came in.

**Frontier normalisation** (`emit_fields.normalise("frontier", material)`):
the five POV prose lines, the `synthesis:` line, the claim line and the
`{"adversarial": …}` JSON become declared fields; the JSON's `povs` array is a
duplicate of the prose lines and is dropped (machine ledger only); everything
else (frame + body) stays under `BODY`. A lane with no parsable fields is
returned unchanged — a field is never invented.

M121 fills the spine on every lane: frontier parses `READ`/`LIMITS`/`SHADOW`,
the four claim lines (`FRONTIER.CLAIM.*`) and `gates:` (`FRONTIER.GATES`), and
derives `DIALS` (`scope=%+0.2f; rigour=%+0.2f`) and `FRONTIER.WINNING` from
`povs` (omitted when None); decision carries `envelope["ask"]` as `READ`, the
chosen option's `risk` as `SHADOW` (`risk: <value>`), the verdict mindset
adjustments as `DIALS`, and `TAKE` as the chosen option label on both
renderers via one `_decision_spine_fields()` builder; uncensored adds `DIALS`
as an optional RENDER/1 field. A lane with no source omits the field.

## 4. Banner line — the ONE cell template

`features/banners/turn_record.py::_render_cells`, framed by the emitter:

```
**HERMES-ROUTER BANNER/1** · **<alias> (<lane>)** · <trigger> · [×N ·] <model> @ <shim role> · tok <in>/<out> · $<cost>* · <extras> · <detail>
```

- **One head per delivered body** — the title `HERMES-ROUTER BANNER/1` opens the block once; stacked
  lanes below carry no head (`compose_line`).
- Cells, in order: label (`<alias> (<lane>)`), trigger, `×N` only when the lane
  fired more than once, model as dispatched (`<model> @ <shim role>`),
  `tok <in>/<out>` (slash form, no thousands separators, no arrow),
  `$<cost>` (`*` suffix when estimated), lane extras (`row <id>`, …), detail.
- **Spend is mandatory and appears exactly once** (BANNER-SPEC §3): a lane that
  fired and was billed shows its `tok` and `$` cells on its own line. A record
  with no token counts omits the cell — never `tok 0/0`, never a second spend
  row.
- One line per lane per turn; repeats aggregate into that one line (`×N`).
- Labels: `shadow-self (uncensored)` · `impulse (decision)` · `higher-self (frontier)`.

## 5. Render = what was injected

The material in a render block is the **exact text that lane put into main's
model context this turn**. It is recorded at the inject point via
`pre_render.note_lane_material(session_id, lane, text, trigger=…, kind=…)` and
read turn-bound (`read_lane_material`: the stored turn must equal the current
turn — an earlier turn's material is never displayed).

**Per-turn block accumulation (M113).** Blocks accumulate within one
`(session, lane, turn)`: an identical sha is dropped (dedupe), the record is
capped at 4 blocks / 4000 total chars, oldest dropped first (the newest block
is kept even when it alone exceeds the char cap). A new turn replaces the
record. `read_lane_material` returns the joined `text` plus the `blocks`
list.

| lane | material recorded |
|------|-------------------|
| uncensored | the render body — injected as the substrate frame (`kind="render"`) |
| decision | the joined midturn advisory envelope text (`trigger="midturn"`) |
| frontier | the advisory text injected as a platform rule (orientation / reflection) |

So: **what you see on render is what went into the model's context** — inside
the frame, with header above and the banner line at the bottom. The frame and
the header are NOT part of the material and are not injected.

## 6. Pick → emit, reasons, rows

One picker for every lane — `harness/hooks.py::_lane_display_pick(body,
decision, session_id, lane)`:

| field | value |
|-------|-------|
| `reason` | `knob_off` (mode off) · `banner_level` (mode banner; `section=""`) · `body_empty` · `no_material` · `body_is_material` · `appended` · `exception` |
| `section` | the bytes to append — `_lane_section_text(lane, material, spec, session_id, blocks=)` = `RENDER_SECTION_SEP + frame.lane_block(material, banner_line, header)`; `""` otherwise. With more than one block, each block is composed on its own (`emit_fields.compose`) and the composed blocks are joined with `\n\n` (M114: `compose` dedupes by label per call, so composing the joined text would drop every later block's same-labelled fields); single-block turns keep the `compose(lane, material)` path |
| `mode` / `shown_mode` / `render_shown` | the knob value; `render` when appended |
| `render_chars` / `shown_chars` | `len(material)` — equal by definition when appended |
| `render_sha` / `material_sha` | sha256 of the material |
| `banner_open` / `banner_close` | `1` when appended (the header + the bottom banner line) |

Invariants:

- Never edits the body. Never truncates. Never raises (any failure → body unchanged).
- One row per turn per lane: `_lane_display_row` with the lane's own event
  (`render_display` / `decision_display` / `frontier_display` — these are the
  event names in `LANE_DISPLAY_SPECS`; the KNOB names are the §1 table:
  `render_display` / `decision_advisory_display` / `frontier_consult_display`);
  a silent turn is still countable (`render_display_skipped` + reason).
- Delivery row: `delivered_source = main+render` when a block was appended,
  the underlying source otherwise; `render_shown` / `render_chars` / `render_sha`
  carried on the D6 truth row.
- Strips agree with the emit: `core/delivery_integrity.py::strip_render_section`
  cuts from the earliest `> **RENDER/1`; `_BANNER_LINE_RE` accepts the quote bar.
  A strip marker and a header template must be changed together.
- `body_is_material` (the delivered body already IS the material) → skip, never
  duplicate.

## 7. Adding a lane — standardised for future lanes

1. Row in `LANE_DISPLAY_SPECS`:
   `{knob, reader, event, alias, label, state}`.
2. Row in `pre_render.LANE_LEVEL_KNOBS[lane] = <knob>`.
3. The knob in `plugin.yaml` (`type: str, default: "off"`,
   description `"<Lane> lane emit level: off | banner | render"`).
4. `pre_render.note_lane_material(session_id, lane, <injected text>, trigger=…)`
   at the point the text enters the model's context.

No new emit code: the frame, the banner template, the picker and the row writer
are lane-agnostic.

## 8. Legacy removal (after rollout)

Order: rollout first (the fleet still runs the old bytes), then these, each a
separate small commit with the suite green.

| # | What | Why it is legacy | Action |
|---|------|------------------|--------|
| 1 | `pointer` / `parallel` in fleet `config.yaml` | retire vocabulary; unknown → off, so leaving them silently turns every lane off | **OPEN (unverified in repo)** — fleet config is outside this repo; verify before relying on it. Set each knob to an explicit `off \| banner \| render` as part of the rollout |
| 2 | `_render_display_for` + `_render_display_row` (uncensored-only twins of `_lane_display_for` / `_lane_display_row`) | two emit paths for one contract | **OPEN** — measured at 848cd1e: both live at `harness/hooks.py:1873` and `:1661` (called at `:674`); one loop over `LANE_DISPLAY_SPECS` still to do |
| 3 | `RENDER_OPEN_BANNER` / `RENDER_CLOSE_BANNER` / `_render_section_text` | replaced by the framed block | **DONE** — measured: no definitions remain in code (`tests/delivery/test_m70_render_display.py:562` pins `_render_section_text` absent) |
| 4 | `debug_banner.debug_banner_level()` 0..3 ladder + `record_turn(knob_level=…)` | second, older "levels" axis that the per-lane `off\|banner\|render` replaces; BANNER-SPEC §4 describes it | **OPEN** — measured at 848cd1e: `pipeline/emit/banner.py::debug_banner_level:94` still returns 0..3 (bool true→1/false→0); `debug_banner.py` is a 91 L re-export shim; BANNER-SPEC §4 now points here |
| 5 | `pre_render._ENV` / `note_envelope` / `read_envelope` | old single-slot envelope store, superseded by the unified lane-material store `_LANE_MATERIAL` (`note_lane_material` / `read_lane_material`) | **OPEN** — measured at 848cd1e: `_ENV` at `lanes/uncensored/knobs.py:291`; `lanes/uncensored/lane.py::note_envelope:294`, `lanes/uncensored/lane.py::read_envelope:336` (reachable through the `pre_render` shim) |
| 6 | plugin.yaml knobs `assimilation_placement`, `assimilation_frame_wording` | description says "not read by current code" | **DONE** — measured: neither key appears in `plugin.yaml` or `core/schema.py` |
| 7 | `reask.py` + `reask_main` knob | re-ask retired by owner ruling | **OPEN** — measured: `reask.py` exists and `reask_main` is in `plugin.yaml:98` |
| 8 | `echo_guard.strip_advisory_echo` advisory-tail cut (`_JSON_TAIL_RE`, `_POV_SECTION_RE`, `_ADVISORY_JSON_KEYS`, `_SCRUB_TOKENS`) inside a render block | it cuts from the first `povs`/`synthesis`/`adversarial` key to EOF — a frontier material legitimately contains those words | **OPEN** — measured: all four symbols and `strip_advisory_echo:428` still live in `echo_guard.py` |
| 9 | `core/delivery_decision.py::strip_marker_lines` moving own banner lines to the tail | the tail is now the render block; a reorder there breaks the frame | **OPEN** — measured: `strip_marker_lines:848` and `_is_own_banner_line:825` (quote-strip) both still live |

Verification after each removal: `pytest tests/delivery tests/banners
tests/higher_self -q -m "not live"` at the known baseline, plus one shadow
canary on all three lanes (banner + render) confirming the frame is intact.

## 9. Verification probe (copy-pasteable)

Hermetic pins for the frame, banner cells, and field schema:

```bash
python3 -m pytest \
  tests/higher_self/test_banner_template_compliance.py \
  tests/delivery/test_m104_emit_schema_audit.py \
  tests/delivery/test_m70_render_display.py -q -m "not live"
```

For a live delivered body: fire one declared on-demand consult, read the
DELIVERED body, and unescape `\u00b7` before searching for the `·` separator
(the API body carries the escape, so a literal search reports zero heads on a
body that has one). Pass = one `**HERMES-ROUTER BANNER/1**` head, canonical
`tok N/M` and `$<d>` cells, and — with the lane knob set to `render` — a framed
block whose last line is the banner line and whose material equals the injected
lane material (`pre_render.read_lane_material`).


## 10. EMIT-ENVELOPE/1 (v6.34.0)

One envelope object per lane per turn carries BOTH deliveries: the block the
reader is SHOWN and the block main is INJECTED with.

`kernel/schema/envelope.py` (moved from features/banners/emit_envelope.py, M02B-03 S2a):

- `schema` = `"EMIT-ENVELOPE/1"`, `lane_version` = `"1"`.
- Shared fields (required, every lane): `schema`, `lane`, `lane_version`,
  `session_id`, `turn_id`, `trigger`, `kind` (`render|verdict|anticipate|
  advisory`), `fields` (the EMIT-FIELDS/2 parsed dict), `body`, `block`,
  `banner_cells`, `provenance{rule_id,marker,sha8}`, `shown`, `injected`,
  `late`, `ts`.
- Lane-specific: `lane_group` (the lane's declared LANE_FIELDS names from
  `emit_fields.py`) and `adapter_payload` (opaque — never read by main, never
  rendered).
- `render_envelope(env)` returns `env["block"]` — the ONE rendered form. The
  display edge (`harness/hooks.py::_lane_section_text:1553`) and the unified
  injector (`pipeline/emit/inject.py`) both call it, so shown bytes
  == injected bytes BY CONSTRUCTION (M104 invariant).

### Adapter contract (the only thing a new lane writes)

```python
register_lane_adapter(lane, fn)   # fail-loud on duplicate lane
fn(material, ctx) -> EmitEnvelope
```

Validation runs at registration and at build: shared fields present, every
`fields` key in the closed EMIT-FIELDS/2 vocabulary for the lane's compose
lane, and `block == emit_fields.compose(lane, material)` bytes. An unknown
lane raises — it never passes silently. Three adapters ship: uncensored
(`pre_render`), frontier (`frontier` + `audit`), decision (`decision` +
`midturn`).

### What the envelope may NOT add

EMIT-FIELDS/2 stays the ONE field grammar. The envelope wraps it and adds only
delivery/provenance metadata. A new user-visible TEXT key belongs in
EMIT-FIELDS/2 or is not added.

### One carrier per call

`pipeline/emit/inject.py::inject_turn_emit(request, session_id,
turn_id=, seam=)` collects every lane's material for the turn, orders it by the
declared `EMIT_LANE_ORDER = ("pre_render", "audit", "decision", "frontier",
"midturn")` (then registry order), and appends ONE `system` message under ONE
rule id `unified_emit_envelope` whose content is:

```
[PLATFORM RULE: unified_emit_envelope | PLATFORM-INTERNAL | PROVENANCE-LOGGED]
----- BEGIN ROUTER READING ... -----
◇lane:<id>:<sha8>
<the lane's emit_fields.compose(lane, material) bytes>
...
----- END ROUTER READING (data) -----
```

The sub-marker lines are attribution only, never rule ids. One header + ONE
BEGIN/END fence means `frames.strip_platform_rule_blocks` removes the whole
aggregate in one span. Dedupe key: `(session_id, turn_id, lane,
sha8(block_bytes))` per BLOCK — only undelivered blocks enter a carrier; the
delivered env list for the `(session, turn)` is kept and each new seam MERGES
its blocks by `(lane, sha8)`, replacing only where the key repeats (never a
fresh-collect rebuild, which would drop a block already delivered). The same
(turn, call) replay replaces the one carrier; `turn_id == 0` (unknown) injects
nothing. Cap: `emit_inject_max_chars`
(default 8000) on the total aggregate, fair share per block, block-atomic;
newest block is never dropped.

For a live proof: enable a lane display knob at `render`, fire one turn, and
compare the `◇lane:<id>:<sha8>` blocks inside the request with the shown
section — the block bytes are identical (only carrier header/frame differ).


## 11. EMIT-RENDER/1 — the RENDER EMIT at level `envelope` (M04-08B)

At display level `envelope` a frontier lane trigger sends the session BOTH
sides of the lane, so the operator sees what was sent to the lane and what the
lane answered:

- **ENVELOPE EMIT** — `HERMES-ROUTER EMIT-ENVELOPE/2` + its object (above),
  now carrying the pairing keys `route_id` and `turn_id` (the render pair's).
- **RENDER EMIT** — `HERMES-ROUTER EMIT-RENDER/1` + the lane's ACTUAL answer
  (`features/banners/frame.py::render_emit`): the complete answer text, framed
  (bar first on every line), closing with one meta line
  `**HERMES-ROUTER EMIT-RENDER/1** · lane <lane> · route <route_id> ·
  turn <turn_id> · model <model> · chars <N>`.

Source of the answer: `anchor_exec.maybe_execute_anchored` notes the render
pair (`lanes/frontier/consult.py::note_render_pair` — the request ask, the
answer text taken BEFORE the R34-7 advisory cap, route_id, turn_id, kind,
model) the moment the consult returns. The display edge
(`harness/hooks.py::_lane_section_text`, envelope branch, frontier lane only)
reads it via the upward `consult` module; `frame.emit(..., render=pair)`
appends the section. Below `envelope` (banner / render / off) neither the
ENVELOPE EMIT nor the RENDER EMIT is emitted.

TURN-SCOPED (M04-08D, M04-08C gate F1): the display edge compares the pair's
`turn_id` with the session's current turn (`pre_render._turn_id(session)`) and
drops the pair on any disagreement — an earlier turn's answer never renders on
a later turn with no fresh consult. Turn 0 (unknown) is no pairing proof
(M58-01) and drops the pair too.

OPERATOR-ONLY: the RENDER EMIT is built on the display edge only — the carrier
(`pipeline/emit/inject.py`) never calls `frame.emit` and never reads the
render pair, so lane prompt bytes are unchanged.
