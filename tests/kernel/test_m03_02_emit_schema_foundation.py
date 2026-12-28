"""M03-02 — EMIT-SCHEMA-2 foundation: kernel/schema declarations, check(), context table.

Cut 2.1 acceptance:
- closed lane/field data are module-level literals in kernel/schema/ (no config read,
  one declaration each) — §4.7;
- check(lane, text) -> (n_fields, errors): required-missing per lane as
  required_missing:<LABEL>, body tested on the body section, schema tokens
  EMIT-ENVELOPE/2 | absent | EMIT-FIELDS/2 | EMIT-ENVELOPE/1 pass, anything else
  appends schema_version:<token>;
- aliases are ONE per-lane map keyed by full label (canonical LEVERAGE, alias
  EXPLOIT per §14:624; never global) — §7 V3;
- context.py carries the 9-slot table + caps only (builder is M03-08).
"""
from __future__ import annotations

import ast
import os
import sys

PLUGIN_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PARENT_DIR = os.path.dirname(PLUGIN_DIR)
for _p in (PLUGIN_DIR, PARENT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from hermes_router.kernel.schema import context, declarations, envelope, fields  # noqa: E402


# --------------------------------------------------------------------------- #
# §4.7 frozen constants — module-level literals, one declaration
# --------------------------------------------------------------------------- #
FROZEN = (
    "SCHEMA", "SCHEMA_FIELDS_LEGACY", "SCHEMA_ENVELOPE_LEGACY", "KINDS",
    "LANE_VERSION", "EMIT_LANE_ORDER", "EMIT_LANE_COMPOSE", "SHARED_FIELDS",
    "LANE_FIELDS", "REQUIRED_BY_LANE", "LANE_INPUTS", "FIELD_ALIASES", "GLYPH",
    "CONTEXT_SLOTS", "CONTEXT_TOP_KEYS", "CONTEXT_CAPS",
)
SCHEMA_DIR = os.path.join(PLUGIN_DIR, "kernel", "schema")


def _schema_modules():
    for name in sorted(os.listdir(SCHEMA_DIR)):
        if name.endswith(".py") and name != "__init__.py":
            yield name, open(os.path.join(SCHEMA_DIR, name), encoding="utf-8").read()


def _targets(stmt):
    names = []
    for node in list(getattr(stmt, "targets", []) or [getattr(stmt, "target", None)]):
        if isinstance(node, ast.Name):
            names.append(node.id)
        elif isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name):
            names.append(node.value.id)
    return names


def test_every_frozen_constant_is_a_module_level_literal_in_one_module():
    owners = {c: set() for c in FROZEN}
    for mod, src in _schema_modules():
        tree = ast.parse(src)
        for stmt in tree.body:
            if isinstance(stmt, (ast.Assign, ast.AugAssign, ast.AnnAssign)):
                for nm in _targets(stmt):
                    if nm in owners:
                        owners[nm].add(mod)
    bad = {c: sorted(v) for c, v in owners.items() if len(v) != 1}
    assert not bad, "frozen constant must be declared in exactly one kernel/schema module: %r" % bad
    assert owners["SCHEMA"] == {"declarations.py"}
    assert owners["FIELD_ALIASES"] == {"declarations.py"}


def test_kernel_schema_reads_no_config_router_or_env():
    for mod, src in _schema_modules():
        tree = ast.parse(src)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    assert "config_access" not in a.name and "router_section" not in a.name, (
                        "%s imports config: %s" % (mod, a.name))
            elif isinstance(node, ast.ImportFrom):
                base = node.module or ""
                assert "config_access" not in base and "router_section" not in base, (
                    "%s imports config: %s" % (mod, base))
        assert "os.environ" not in src and "getenv" not in src, "%s reads env" % mod


def test_schema_tokens_and_single_source():
    assert declarations.SCHEMA == "EMIT-ENVELOPE/2"
    assert set(declarations.ACCEPTED_SCHEMA_TOKENS) == {
        "EMIT-ENVELOPE/2", "EMIT-FIELDS/2", "EMIT-ENVELOPE/1"}
    assert fields.SCHEMA == "EMIT-FIELDS/2"
    assert envelope.SCHEMA == "EMIT-ENVELOPE/1"
    assert envelope.EMIT_LANE_ORDER == declarations.EMIT_LANE_ORDER
    assert envelope.EMIT_LANE_COMPOSE == declarations.EMIT_LANE_COMPOSE
    assert envelope.KINDS == declarations.KINDS


# --------------------------------------------------------------------------- #
# check() — tokens, requiredness, body section
# --------------------------------------------------------------------------- #
def test_check_accepts_the_four_schema_token_cases():
    base = "[DECISION READING | lane=decision | EMIT-ENVELOPE/2]\n**TAKE** go\n**DECISION.GOAL** ship\n**DECISION.TASK** build\n"
    n, errs = fields.check("decision", base)
    assert n >= 3 and errs == []
    for tok in ("EMIT-ENVELOPE/2", "EMIT-FIELDS/2", "EMIT-ENVELOPE/1"):
        txt = base.replace("EMIT-ENVELOPE/2", tok)
        _n, errs = fields.check("decision", txt)
        assert errs == [], (tok, errs)
    # absent token passes
    _n, errs = fields.check("decision", base.split("\n", 1)[1])
    assert errs == []
    # unknown token appends schema_version:<token>
    bad = base.replace("EMIT-ENVELOPE/2", "EMIT-ENVELOPE/9")
    _n, errs = fields.check("decision", bad)
    assert errs == ["schema_version:EMIT-ENVELOPE/9"], errs


def test_check_required_missing_per_lane():
    # decision required: TAKE + DECISION.GOAL + DECISION.TASK
    n, errs = fields.check("decision", "[x | EMIT-ENVELOPE/2]\n**TAKE** only\n")
    assert n == 1
    assert errs == ["required_missing:DECISION.GOAL",
                    "required_missing:DECISION.TASK"], errs
    ok = "**TAKE** go\n**DECISION.GOAL** g\n**DECISION.TASK** t\n"
    assert fields.check("decision", ok)[1] == []
    # frontier required: TAKE + LIMITS
    n, errs = fields.check("frontier", "**TAKE** go\n")
    assert "required_missing:LIMITS" in errs
    assert "required_missing:TAKE" not in errs
    assert fields.check("frontier", "**TAKE** go\n**LIMITS** none\n")[1] == []
    # uncensored (and pre_render compose) required: LIMITS + BODY (body section)
    n, errs = fields.check("uncensored", "**LIMITS** none\n")
    assert "required_missing:BODY" in errs, errs
    assert "required_missing:LIMITS" not in errs
    marker = "**LIMITS** none\n\u258c**BODY**\n"
    assert fields.check("uncensored", marker)[1] == []
    # pre_render speaks the uncensored vocabulary
    assert fields.check("pre_render", marker)[1] == []
    # midturn speaks the decision vocabulary
    assert fields.check("midturn", ok)[1] == []
    # audit required: TAKE + LIMITS
    assert fields.check("audit", "**READ** x\n")[1] == [
        "required_missing:TAKE", "required_missing:LIMITS"]


def test_check_returns_n_fields_and_grammar_errors():
    n, errs = fields.check("decision",
                           "**TAKE** go\n**DECISION.GOAL** g\n**DECISION.TASK** t\n"
                           "**BOGUS** x\n")
    assert n == 4
    assert errs == ["undeclared_field:BOGUS"], errs


# --------------------------------------------------------------------------- #
# per-lane aliases (§7 V3, §14:624)
# --------------------------------------------------------------------------- #
def test_aliases_are_one_per_lane_map_keyed_by_full_label():
    assert declarations.FIELD_ALIASES["uncensored"] == {"EXPLOIT": "LEVERAGE"}
    assert declarations.FIELD_ALIASES["decision"] == {
        "DECISION.MILESTONE": "DECISION.TASK"}
    assert declarations.FIELD_ALIASES["frontier"] == {
        "FRONTIER.CLAIM.WORLD-KNOWLEDGE": "FRONTIER.POV.WORLD-KNOWLEDGE"}
    assert declarations.FIELD_ALIASES["audit"]["EXPLOIT"] == "LEVERAGE"


def test_alias_accepted_only_on_its_lane_and_never_globally():
    unc = fields.declared_labels("uncensored")
    assert "LEVERAGE" in unc and "EXPLOIT" in unc
    dec = fields.declared_labels("decision")
    assert "DECISION.TASK" in dec and "DECISION.MILESTONE" in dec
    assert "EXPLOIT" not in dec
    fro = fields.declared_labels("frontier")
    assert "FRONTIER.POV.WORLD-KNOWLEDGE" in fro
    assert "FRONTIER.CLAIM.WORLD-KNOWLEDGE" in fro
    assert "DECISION.MILESTONE" not in fro
    assert "EXPLOIT" not in fro
    # check() stays clean on the alias of its own lane
    txt = "**TAKE** go\n**DECISION.GOAL** g\n**DECISION.MILESTONE** t\n"
    assert fields.check("decision", txt)[1] == []


# --------------------------------------------------------------------------- #
# context table (§3) — 9 slots, 7 top keys, caps
# --------------------------------------------------------------------------- #
def test_context_table_nine_slots_seven_top_keys_and_caps():
    assert len(context.CONTEXT_SLOTS) == 9
    assert context.CONTEXT_TOP_KEYS == (
        "objective", "task", "ask", "history", "card", "tools", "last_action")
    assert context.CONTEXT_CAPS == {
        "objective": 400, "task": 400, "ask": 1500, "history": 900,
        "card.persona": 4000, "card.procedures": 1200, "tools": 1200,
        "last_action.tool": 80, "last_action.result": 4000}
    assert context.CONTEXT_NAME_CAPS == {"card.procedures": 40, "tools": 60}
    assert set(context.CONTEXT_SLOTS) == set(context.CONTEXT_CAPS)
    assert set(context.CONTEXT_SOURCES) == set(context.CONTEXT_SLOTS)


# --------------------------------------------------------------------------- #
# lane declarations / order
# --------------------------------------------------------------------------- #
def test_lane_order_compose_and_required_declaration():
    assert declarations.EMIT_LANE_ORDER == (
        "pre_render", "audit", "decision", "frontier", "midturn")
    assert set(declarations.EMIT_LANE_COMPOSE) == set(declarations.EMIT_LANE_ORDER)
    assert declarations.compose_lane("pre_render") == "uncensored"
    assert declarations.compose_lane("midturn") == "decision"
    assert declarations.LANE_FIELDS["audit"] == (
        declarations.LANE_FIELDS["frontier"] + declarations.LANE_FIELDS["uncensored"])
    fr = declarations.LANE_DECLARATIONS["frontier"]
    req = {spec.label for spec in fr.fields if spec.required}
    assert {"TAKE", "LIMITS"} <= req
    assert fr.aliases == (("FRONTIER.CLAIM.WORLD-KNOWLEDGE",
                           "FRONTIER.POV.WORLD-KNOWLEDGE"),)
    assert fr.inputs == declarations.LANE_INPUTS["frontier"]
    assert declarations.LANE_DECLARATIONS["uncensored"].body_required is True
    # every field row carries the §4.5 shape
    for decl in declarations.LANE_DECLARATIONS.values():
        for spec in decl.fields:
            assert set(spec.__dataclass_fields__) == {"label", "cap", "required", "hint"}
            assert spec.label and isinstance(spec.cap, int) and spec.cap >= 0
