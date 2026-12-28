"""M03-10 — header schema token P3 + D9 (header family one home, pins same commit)."""
from __future__ import annotations

from hermes_router import decision_extract as dx
from hermes_router import unc_template as ut
from hermes_router import frames as fr
from hermes_router.kernel.schema import declarations as d
from hermes_router.kernel.schema import fields as ef

PARSED = {
    "options": [
        {"p": 0.80, "label": "change render.py", "kind": "edit",
         "target": "/app/src/render.py", "move": "fix"},
        {"p": 0.12, "label": "read render.py first", "kind": "read",
         "target": "/app/src/render.py", "move": "inspect"},
        {"p": 0.08, "label": "run the check or tests now", "kind": "run",
         "target": "", "move": "run_check"},
    ],
    "margin": 0.68,
    "confidence": 0.80,
    "mindset": {"scope": -0.5, "rigour": 1.0},
}


def test_header_family_lives_in_declarations_with_token():
    assert d.SCHEMA == "EMIT-ENVELOPE/2"
    assert d.DECISION_MARKER.endswith("| EMIT-ENVELOPE/2]")
    assert d.HEAD_FRAME == d.DECISION_MARKER
    assert d.INSTINCT_TAG == d.DECISION_MARKER
    assert d.FRONTIER_MARKER_SUFFIX.endswith("| EMIT-ENVELOPE/2")
    assert d.UNC_HEADER_TOKEN_SUFFIX.endswith("EMIT-ENVELOPE/2")
    assert dx.DECISION_MARKER is d.DECISION_MARKER
    assert dx.HEAD_FRAME is d.HEAD_FRAME
    assert dx.INSTINCT_TAG is d.INSTINCT_TAG


def test_decision_header_first_line_ends_with_token():
    block = dx.render(PARSED, anchor={})
    first = block.splitlines()[0]
    assert first == dx.DECISION_MARKER
    assert first.endswith("EMIT-ENVELOPE/2]")
    assert ef.schema_token(block) == "EMIT-ENVELOPE/2"


def test_unc_header_and_instruction_carry_token():
    text = ut.block()
    first = text.splitlines()[0]
    assert first.endswith("EMIT-ENVELOPE/2")
    assert "RENDER/1" in first
    rendered = ("### HERMES-ROUTER RENDER/1 · uncensored · shadow-self · "
                "technical · fulfill · EMIT-ENVELOPE/2\n▌**BODY**\nhi\n")
    parsed = ut.parse(rendered)
    assert parsed["status"] == "fulfill" and parsed["domain"] == "technical"
    assert ut._matches_version(first)  # instruction header pattern still parses


def test_frontier_hs_headers_carry_token():
    assert fr.HS_ORIENTATION_MARKER.endswith("EMIT-ENVELOPE/2]")
    assert fr.HS_REFLECTION_MARKER.endswith("EMIT-ENVELOPE/2]")
    assert fr.HS_COMPLETION_AUDIT_MARKER.endswith("EMIT-ENVELOPE/2]")


BASE = ("[DECISION READING | DECISION-LANE | PROVENANCE-LOGGED%s]\n"
        "▌**TAKE** go\n"
        "▌**DECISION.GOAL** ship\n"
        "▌**DECISION.TASK** build\n"
        "▌**BODY**\nbody text\n")


def _check(tok_suffix: str):
    n, errs = ef.check("decision", BASE % tok_suffix)
    return n, errs


def test_mixed_version_both_directions_accepted():
    # N: EMIT-ENVELOPE/2 passes, token read as EMIT-ENVELOPE/2
    n, errs = _check(" | EMIT-ENVELOPE/2")
    assert n > 0 and not any(e.startswith("schema_version:") for e in errs), errs
    assert ef.schema_token(BASE % " | EMIT-ENVELOPE/2") == "EMIT-ENVELOPE/2"
    # N-1 legacy tokens all accepted (absent, EMIT-FIELDS/2, EMIT-ENVELOPE/1)
    for suffix in ("", " | EMIT-FIELDS/2", " | EMIT-ENVELOPE/1"):
        n2, e2 = _check(suffix)
        assert n2 > 0 and not any(e.startswith("schema_version:") for e in e2), (suffix, e2)
    # legacy token block still parses under the N validator; N block under legacy grammar
    assert ef.parse_fields(BASE % " | EMIT-ENVELOPE/2")
    assert ef.parse_fields(BASE % " | EMIT-FIELDS/2")


def test_unknown_token_is_a_violation_never_a_drop():
    n, errs = _check(" | EMIT-ENVELOPE/9")
    assert n > 0
    assert "schema_version:EMIT-ENVELOPE/9" in errs
    assert any(e.startswith("required_missing:") is False for e in errs)
    ok = (n > 0) and not errs
    assert ok == 0
    # the block still ships: check() never raises and never rewrites bytes
    src = BASE % " | EMIT-ENVELOPE/9"
    assert ef.parse_fields(src)
    # a token error is distinct from the answer-vs-table delivery signal:
    # delivery.schema_ok is computed upstream from answer fields, not from check().
    assert all(e.startswith("schema_version:") for e in errs)


def test_no_header_literal_remains_outside_declarations():
    import inspect
    src_dec = inspect.getsource(dx)
    assert "[DECISION READING" not in src_dec
    assert 'HS_MARKER_SUFFIX = "FRONTIER-DERIVED' not in inspect.getsource(fr)
