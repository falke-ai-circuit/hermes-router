"""SPEC v6.34.0 D1 — EMIT-ENVELOPE/1 schema + adapter pins (P11).

P11 envelope_schema_and_adapter — shared fields present, closed EMIT-FIELDS/2
    vocabulary per lane, block == compose bytes, render_envelope(env) == block;
    an unknown lane or a duplicate registration is an error, never a pass.
"""
from __future__ import annotations

import os
import sys

PLUGIN_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PARENT_DIR = os.path.dirname(PLUGIN_DIR)
for _p in (PLUGIN_DIR, PARENT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pytest  # noqa: E402

from hermes_router.features.banners import emit_envelope as ee  # noqa: E402
from hermes_router.features.banners import emit_fields as ef  # noqa: E402


def test_envelope_schema_and_adapter():
    material = ["\u258c**TAKE** answer line\nplain body"]
    env = ee.build_lane("pre_render", material, {"session_id": "s1",
                                                 "turn_id": 3})
    for k in ee.SHARED_ENVELOPE_FIELDS:
        assert k in env, k
    assert env["schema"] == "EMIT-ENVELOPE/1"
    assert env["lane"] == "pre_render"
    assert env["kind"] == "render"
    assert env["provenance"]["sha8"] == ee.sha8(env["block"])
    assert env["block"] == ee.compose_blocks("pre_render", material)
    assert ee.render_envelope(env) == env["block"]
    allowed = ef.declared_labels("uncensored")
    assert all(k in allowed for k in env["fields"])
    assert ee.validate_envelope(env, "pre_render", material) == []

    # unknown lane -> error, never a pass
    with pytest.raises(KeyError):
        ee.get_lane_adapter("not_a_lane")
    with pytest.raises(KeyError):
        ee.build_lane("not_a_lane", material)

    # duplicate registration fails loud
    with pytest.raises(ValueError):
        ee.register_lane_adapter("pre_render", lambda m, c: {})

    # an undeclared label is rejected by validation, not silently passed
    bad = dict(env)
    bad["fields"] = dict(env["fields"], BOGUS="1")
    assert any(e.startswith("undeclared_field:BOGUS")
               for e in ee.validate_envelope(bad, "pre_render"))
    with pytest.raises(ValueError):
        ee.build_lane("pre_render", ["\u258c**BOGUS** x"])
