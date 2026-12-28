"""kernel/schema/declarations.py — EMIT-SCHEMA-2 lane/field DATA (r9′).

Every row §4.7 freezes is a MODULE-LEVEL LITERAL here — no config read, no env,
no router_section: SCHEMA tokens, EMIT_LANE_ORDER, EMIT_LANE_COMPOSE, SHARED_FIELDS,
LANE_FIELDS, per-lane aliases (FIELD_ALIASES), GLYPH, FIELD_RE grammar, and the
§5 input closed sets. M03-02 (foundation); M03-07/M03-08/M03-10 consume these.

Alias direction is the OWNER RULING §14:624 (M01B-35 (c)): canonical LEVERAGE,
alias EXPLOIT; canonical DECISION.TASK, alias DECISION.MILESTONE; canonical
FRONTIER.POV.WORLD-KNOWLEDGE, alias FRONTIER.CLAIM.WORLD-KNOWLEDGE. Per lane,
never global (§7 V3); keyed by full label.
"""
from __future__ import annotations

from typing import Dict, Tuple

from .declaration import FieldSpec, LaneDeclaration

# --- SCHEMA tokens (§4.7) ---------------------------------------------------
#: The family version every delivered block carries (M03-10 moves the header
#: token; D4/M03-02 declares it here as the single literal).
SCHEMA = "EMIT-ENVELOPE/2"
#: Legacy N-1 tokens accepted for one release (§4.6, N3), plus the absent case.
SCHEMA_FIELDS_LEGACY = "EMIT-FIELDS/2"
SCHEMA_ENVELOPE_LEGACY = "EMIT-ENVELOPE/1"
ACCEPTED_SCHEMA_TOKENS: Tuple[str, ...] = (
    SCHEMA, SCHEMA_FIELDS_LEGACY, SCHEMA_ENVELOPE_LEGACY)

#: Envelope kinds (§2) and lane version (§2).
KINDS: Tuple[str, ...] = ("render", "verdict", "anticipate", "advisory")
LANE_VERSION = "1"

#: §8 P3 / §4.7 header family — ONE home, every header ends with SCHEMA.
#: Delivered header FIRST LINE ends with the token `EMIT-ENVELOPE/2`.
HEADER_TOKEN = SCHEMA
DECISION_MARKER = ("[DECISION READING | DECISION-LANE | PROVENANCE-LOGGED | %s]"
                   % SCHEMA)
HEAD_FRAME = DECISION_MARKER
INSTINCT_TAG = DECISION_MARKER
FRONTIER_MARKER_SUFFIX = "FRONTIER-DERIVED | PROVENANCE-LOGGED | %s" % SCHEMA
UNC_HEADER_TOKEN_SUFFIX = " \u00b7 %s" % SCHEMA

#: ONE declared lane order, consumed by BOTH the injector and the display edge.
EMIT_LANE_ORDER: Tuple[str, ...] = (
    "pre_render", "audit", "decision", "frontier", "midturn")

#: emit-lane id -> the field-vocabulary (compose) lane it speaks (§4.3).
EMIT_LANE_COMPOSE: Dict[str, str] = {
    "pre_render": "uncensored",
    "audit": "audit",
    "decision": "decision",
    "frontier": "frontier",
    "midturn": "decision",
}

#: Shared spine, in render order (§4.1). One meaning per label on every lane.
SHARED_FIELDS: Tuple[str, ...] = ("READ", "TAKE", "SHADOW", "LIMITS", "DIALS")

#: Spine caps + hints (§4.1 table). TAKE/LIMITS requiredness is per lane below.
SPINE_FIELD_SPECS: Tuple[FieldSpec, ...] = (
    FieldSpec("TAKE", 240, False, "the lane's one-line verdict / synthesis"),
    FieldSpec("LIMITS", 120, False, "what could not be verified, or `none`"),
    FieldSpec("READ", 120, False, "the ask as the lane read it"),
    FieldSpec("SHADOW", 200, False, "darkest read / single biggest risk"),
    FieldSpec("DIALS", 80, False, "scope=<±>; rigour=<±>"),
)

#: Declared lane groups (dotted labels, no spine), §4.2. % labels as canonical.
LANE_FIELDS: Dict[str, Tuple[str, ...]] = {
    "frontier": (
        "FRONTIER.POV.PRACTITIONER",
        "FRONTIER.POV.OUTSIDER",
        "FRONTIER.POV.SKEPTIC",
        "FRONTIER.POV.WORLD-KNOWLEDGE",
        "FRONTIER.POV.PERSON",
        "FRONTIER.ADVERSARIAL.STRONGEST_OBJECTION",
        "FRONTIER.ADVERSARIAL.FAILURE_MODE",
        "FRONTIER.ADVERSARIAL.P_FAILURE",
        "FRONTIER.SENSE_CHECK.RESULT_PLAUSIBLE",
        "FRONTIER.SENSE_CHECK.ABSURDITIES",
        "FRONTIER.SENSE_CHECK.CONFIDENCE",
        "FRONTIER.CLAIM.EXPLORER",
        "FRONTIER.CLAIM.VERIFIER",
        "FRONTIER.CLAIM.SKEPTIC",
        "FRONTIER.CLAIM.OPERATOR",
        "FRONTIER.GATES",
        "FRONTIER.WINNING",
    ),
    "decision": ("DECISION.GOAL", "DECISION.TASK",
                 "DECISION.OPTIONS", "DECISION.WEIGHTS", "DECISION.CHOICE",
                 "DECISION.CONFIDENCE", "DECISION.FORK", "DECISION.FRAME"),
    "uncensored": ("LEVERAGE", "EXPLOIT", "ASSIMILATION", "BODY",
                   "DOMAIN", "STATUS"),
    # midturn speaks the decision vocabulary (§4.2)
    "midturn": ("DECISION.GOAL", "DECISION.TASK",
                "DECISION.OPTIONS", "DECISION.WEIGHTS", "DECISION.CHOICE",
                "DECISION.CONFIDENCE", "DECISION.FORK", "DECISION.FRAME"),
}
#: R1 (§4.2): audit composes frontier ∪ uncensored.
LANE_FIELDS["audit"] = LANE_FIELDS["frontier"] + LANE_FIELDS["uncensored"]

#: Per-lane alias map, keyed by FULL label: alias -> canonical (§7 V3). One
#: table, never the pre-M02B global set. Canonical spelling per §14:624.
FIELD_ALIASES: Dict[str, Dict[str, str]] = {
    "uncensored": {"EXPLOIT": "LEVERAGE"},
    "audit": {"EXPLOIT": "LEVERAGE",
              "FRONTIER.CLAIM.WORLD-KNOWLEDGE":
                  "FRONTIER.POV.WORLD-KNOWLEDGE"},
    "decision": {"DECISION.MILESTONE": "DECISION.TASK"},
    "midturn": {"DECISION.MILESTONE": "DECISION.TASK"},
    "frontier": {"FRONTIER.CLAIM.WORLD-KNOWLEDGE":
                     "FRONTIER.POV.WORLD-KNOWLEDGE"},
}
#: Back-compat name an existing reader may import; empty — per-lane only.
GLOBAL_ALIASES: Dict[str, str] = {}

#: Per-lane required labels (§4.1 + §4.2). Decision/midturn carry TAKE plus the
#: GOAL/TASK pair (§4.2 required); pre_render(uncensored) has no TAKE, decision
#: has no LIMITS; BODY is required on uncensored and tested on the body section.
REQUIRED_BY_LANE: Dict[str, Tuple[str, ...]] = {
    "pre_render": ("LIMITS", "BODY"),
    "uncensored": ("LIMITS", "BODY"),
    "decision": ("TAKE", "DECISION.GOAL", "DECISION.TASK"),
    "midturn": ("TAKE", "DECISION.GOAL", "DECISION.TASK"),
    "frontier": ("TAKE", "LIMITS"),
    "audit": ("TAKE", "LIMITS"),
}

#: §5 input closed sets (unchanged from features/envelope/registry.py).
LANE_INPUTS: Dict[str, Tuple[str, ...]] = {
    "decision": ("options", "causal_context", "question", "guidance",
                 "weighting", "fork_class", "slice", "task", "digest",
                 "surrounding_context", "frame_context_chars_used"),
    "frontier": ("paths", "evidence_refs", "consult_kind", "route_id", "kind"),
    "uncensored": ("leg", "work_text", "voice_mode"),
}

#: ONE glyph + the field grammar literal (§4.7).
GLYPH = "\u258c"
FIELD_RE_TEXT = r"^\s*(?:>\s*)?(?:\u258c\s*)?\*\*([A-Z][A-Za-z0-9_.\-]*)\*\*\s*(.*)$"

#: Per-lane field specs (spine + group) with caps (§4.2). Bodies are declared
#: separately; the label tuple stays LANE_FIELDS above.
_FIELD_CAPS: Dict[str, int] = {
    "LEVERAGE": 240, "ASSIMILATION": 160, "BODY": 0, "DOMAIN": 0, "STATUS": 0,
    "DECISION.GOAL": 100, "DECISION.TASK": 80,
    "FRONTIER.POV.PRACTITIONER": 160, "FRONTIER.POV.OUTSIDER": 160,
    "FRONTIER.POV.SKEPTIC": 160, "FRONTIER.POV.WORLD-KNOWLEDGE": 160,
    "FRONTIER.POV.PERSON": 160,
    "FRONTIER.ADVERSARIAL.STRONGEST_OBJECTION": 200,
    "FRONTIER.ADVERSARIAL.FAILURE_MODE": 200,
    "FRONTIER.ADVERSARIAL.P_FAILURE": 8,
    "FRONTIER.SENSE_CHECK.RESULT_PLAUSIBLE": 8,
    "FRONTIER.SENSE_CHECK.ABSURDITIES": 200,
    "FRONTIER.SENSE_CHECK.CONFIDENCE": 8,
    "FRONTIER.CLAIM.EXPLORER": 160, "FRONTIER.CLAIM.VERIFIER": 160,
    "FRONTIER.CLAIM.SKEPTIC": 160, "FRONTIER.CLAIM.OPERATOR": 160,
    "FRONTIER.GATES": 240, "FRONTIER.WINNING": 80,
}


def _lane_declaration(lane: str) -> LaneDeclaration:
    ln = str(lane or "").strip().lower()
    fields = []
    for spec in SPINE_FIELD_SPECS:
        req = spec.label in REQUIRED_BY_LANE.get(ln, ())
        fields.append(FieldSpec(spec.label, spec.cap, req, spec.hint))
    for lab in LANE_FIELDS.get(ln, ()):
        req = lab in REQUIRED_BY_LANE.get(ln, ())
        fields.append(FieldSpec(lab, _FIELD_CAPS.get(lab, 240), req, ""))
    return LaneDeclaration(
        lane=ln, fields=tuple(fields),
        body_required=("BODY" in REQUIRED_BY_LANE.get(ln, ())),
        aliases=tuple(FIELD_ALIASES.get(ln, {}).items()),
        inputs=LANE_INPUTS.get(ln, ()),
        compose=EMIT_LANE_COMPOSE.get(ln, ln))


#: Materialised per-lane declarations (label -> FieldSpec via .fields).
LANE_DECLARATIONS: Dict[str, LaneDeclaration] = {
    ln: _lane_declaration(ln) for ln in sorted(set(LANE_FIELDS))}


def compose_lane(lane: str) -> str:
    """The field-vocabulary lane an emit lane speaks (§4.3). Never raises."""
    try:
        ln = str(lane or "").strip().lower()
        return str(EMIT_LANE_COMPOSE.get(ln) or ln)
    except Exception:  # noqa: BLE001
        return ""
