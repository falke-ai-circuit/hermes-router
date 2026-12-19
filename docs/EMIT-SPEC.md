# Emit specification — framed banner and render (M97)

Normative for every router emit, every lane, and every lane registered later.
Supersedes `docs/BANNER-SPEC.md` §4 (levels) and the old
`off | pointer | parallel` vocabulary; the banner cell rules of BANNER-SPEC §1-§3
and §5-§6 still apply.

One vocabulary for every lane: **`off | banner | render`**.
One frame: the Telegram blockquote bar is the **first byte of every line**.
One emit: `features/banners/frame.py`.

## 1. Levels (per lane, set in plugin.yaml)

| lane | knob | values | default |
|------|------|--------|---------|
| uncensored | `render_display` | `off \| banner \| render` | `off` |
| decision | `decision_advisory_display` | `off \| banner \| render` | `off` |
| frontier | `frontier_consult_display` | `off \| banner \| render` | `off` |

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
  `pre_render.RENDER_DISPLAY_MODES` + `gate/registration.py::LANE_DISPLAY_SPECS`.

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

## 3.1 EMIT-FIELDS/1 — the field schema (one grammar, lane groups)

`features/banners/emit_fields.py`. Layer 2 of the block: the field lines.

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
- `decision`: `DECISION.CONFIDENCE`, `DECISION.WEIGHTS` (audit view only)
- `uncensored`: `EXPLOIT` (the `LEVERAGE` alias)

`▌**BODY**` opens the remainder — the unclaimed material, verbatim.

**Frontier normalisation** (`emit_fields.normalise("frontier", material)`):
the five POV prose lines, the `synthesis:` line, the claim line and the
`{"adversarial": …}` JSON become declared fields; the JSON's `povs` array is a
duplicate of the prose lines and is dropped (machine ledger only); everything
else (frame + body) stays under `BODY`. A lane with no parsable fields is
returned unchanged — a field is never invented.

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

| lane | material recorded |
|------|-------------------|
| uncensored | the render body — injected as the substrate frame (`kind="render"`) |
| decision | the joined midturn advisory envelope text (`trigger="midturn"`) |
| frontier | the advisory text injected as a platform rule (orientation / reflection) |

So: **what you see on render is what went into the model's context** — inside
the frame, with header above and the banner line at the bottom. The frame and
the header are NOT part of the material and are not injected.

## 6. Pick → emit, reasons, rows

One picker for every lane — `gate/registration.py::_lane_display_pick(body,
decision, session_id, lane)`:

| field | value |
|-------|-------|
| `reason` | `knob_off` (mode off) · `banner_level` (mode banner; `section=""`) · `body_empty` · `no_material` · `body_is_material` · `appended` · `exception` |
| `section` | the bytes to append — `_lane_section_text(lane, material, spec, session_id)` = `RENDER_SECTION_SEP + frame.lane_block(material, banner_line, header)`; `""` otherwise |
| `mode` / `shown_mode` / `render_shown` | the knob value; `render` when appended |
| `render_chars` / `shown_chars` | `len(material)` — equal by definition when appended |
| `render_sha` / `material_sha` | sha256 of the material |
| `banner_open` / `banner_close` | `1` when appended (the header + the bottom banner line) |

Invariants:

- Never edits the body. Never truncates. Never raises (any failure → body unchanged).
- One row per turn per lane: `_lane_display_row` with the lane's own event
  (`render_display` / `decision_display` / `frontier_display`); a silent turn is
  still countable (`render_display_skipped` + reason).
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
| 1 | `pointer` / `parallel` in fleet `config.yaml` (all 11 profiles = `parallel`) | retire vocabulary; unknown → off, so leaving them silently turns every lane off | set each knob to an explicit `off \| banner \| render` as part of the rollout |
| 2 | `_render_display_for` + `_render_display_row` (uncensored-only twins of `_lane_display_for` / `_lane_display_row`) | two emit paths for one contract | one loop over `LANE_DISPLAY_SPECS` (uncensored, decision, frontier), delete the twins + the `_render_extras` special-case block |
| 3 | `RENDER_OPEN_BANNER` / `RENDER_CLOSE_BANNER` / `_render_section_text` | replaced by the framed block | already deleted from code; drop the docstring mention in `_lane_display_pick` and any test residue |
| 4 | `debug_banner.debug_banner_level()` 0..3 ladder + `record_turn(knob_level=…)` | second, older "levels" axis that the per-lane `off\|banner\|render` replaces; BANNER-SPEC §4 describes it | collapse to a boolean (`debug_banner_enabled`) or delete; rewrite BANNER-SPEC §4 to point here |
| 5 | `pre_render._ENV` / `note_envelope` / `read_envelope` | old single-slot envelope store, superseded by the unified lane-material store `_LANE_MATERIAL` (`note_lane_material` / `read_lane_material`) | move remaining readers (chain state, prev-render) onto the unified store, then delete `_ENV` |
| 6 | plugin.yaml knobs `assimilation_placement`, `assimilation_frame_wording` | description says "not read by current code" | delete both keys |
| 7 | `reask.py` + `reask_main` knob | re-ask retired by owner ruling | delete module + knob + call sites |
| 8 | `echo_guard.strip_advisory_echo` advisory-tail cut (`_JSON_TAIL_RE`, `_POV_SECTION_RE`, `_ADVISORY_JSON_KEYS`, `_SCRUB_TOKENS`) inside a render block | it cuts from the first `povs`/`synthesis`/`adversarial` key to EOF — a frontier material legitimately contains those words | skip lines inside a framed block (line starts with the bar / after `> **RENDER/1`), then delete the U+200B example padding |
| 9 | `core/delivery_decision.py::strip_marker_lines` moving own banner lines to the tail | the tail is now the render block; a reorder there breaks the frame | confirm it leaves framed lines where they are (the `_is_own_banner_line` quote-strip already exists) and drop the move |

Verification after each removal: `pytest tests/delivery tests/banners
tests/higher_self -q -m "not live"` at the known baseline, plus one shadow
canary on all three lanes (banner + render) confirming the frame is intact.
