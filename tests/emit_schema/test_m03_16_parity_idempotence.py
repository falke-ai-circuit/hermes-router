"""M03-16 — emit_parity equal=0 on uncensored: compose must be idempotent.

The injector hashes the composed block it delivers; the display edge re-composes
the SAME block through `envelope.build_lane` before rendering. When re-compose
is not byte-identical the two shas differ (`emit_parity equal=0`, live 5 rows
on v6.35.2, all lane=uncensored).

Cause: `_ENVELOPE_HEAD_RE` matches any bracketed line, so the header scan took
the bare `[EMIT-ENVELOPE/2]` token line (stamped by M03-05E) as the block
header and stopped, leaving `### HERMES-ROUTER RENDER/1 …` in the BODY; the
re-composed block differed by one moved line.
"""
import pytest

from hermes_router.kernel.schema import envelope as ee
from hermes_router.kernel.schema import fields as ef

RAW = (
    "### HERMES-ROUTER RENDER/1 \u00b7 uncensored \u00b7 shadow-self \u00b7 "
    "technical \u00b7 partial\n"
    "\u258c**READ** the ask, operational words\n"
    "\u258c**SHADOW** darkest read\n"
    "\u258c**LIMITS** none\n"
    "\u258c**BODY**\n"
    "body line one\n"
)


def test_recompose_of_stamped_render_block_is_byte_identical():
    c1 = ef.compose("uncensored", RAW)
    assert c1.startswith("[EMIT-ENVELOPE/2]\n### HERMES-ROUTER RENDER/1"), c1
    assert ef.compose("uncensored", c1) == c1


def test_header_survives_recompose_at_line_one_not_in_body():
    c2 = ef.compose("uncensored", ef.compose("uncensored", RAW))
    lines = c2.splitlines()
    assert lines[0] == "[EMIT-ENVELOPE/2]", lines[:3]
    assert lines[1].startswith("### HERMES-ROUTER RENDER/1"), lines[:3]
    body = c2.split("**BODY**", 1)[1]
    assert "HERMES-ROUTER RENDER/1" not in body, body[:200]


def test_display_edge_bytes_equal_injected_bytes():
    """The parity oracle's two sides agree: sha8(composed) == sha8(display)."""
    from hermes_router.gate import registration as reg

    c1 = ef.compose("uncensored", RAW)
    env = ee.build_lane("pre_render", [c1], {"session_id": "m0316-parity"})
    shown = ee.render_envelope(env)
    assert ee.sha8(shown) == ee.sha8(c1), (ee.sha8(shown), ee.sha8(c1))
    shown2 = reg._lane_display_material("uncensored", "", "m0316-parity",
                                        blocks=[c1])
    assert ee.sha8(shown2) == ee.sha8(c1), (ee.sha8(shown2), ee.sha8(c1))


def test_check_still_valid_on_recomposed_block():
    c1 = ef.compose("uncensored", RAW)
    n, errs = ef.check("uncensored", c1)
    assert n >= 3 and errs == [], (n, errs)
    assert ef.schema_token(c1) == "EMIT-ENVELOPE/2"
