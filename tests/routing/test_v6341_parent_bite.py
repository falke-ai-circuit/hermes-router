"""v6.34.1 §D2 — parent-bite pins, BEHAVIOURAL (no new-module imports).

These pins import ONLY the public surface that exists on the parent
(1de48ea): `reflex_lane.inject_pass`, `plugin.on_llm_request` /
`on_llm_execution`. Each asserts the NEW observable (the folded reading is
lane material, never a loose platform rule; the one carrier is the only lane
channel), so at 1de48ea they fail BY ASSERTION — never by ImportError.
"""
from __future__ import annotations

import os
import sys

PLUGIN_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PARENT_DIR = os.path.dirname(PLUGIN_DIR)
for _p in (PLUGIN_DIR, PARENT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import hermes_router as plugin  # noqa: E402
from hermes_router import reflex_lane as rl  # noqa: E402

CARRIER_RULE = "unified_emit_envelope"


def test_parent_bite_inject_pass_does_not_append_a_loose_rule():
    """Parent appended `[PLATFORM RULE: reflex_<n>]` + the reading to the
    request. Now the reading is noted as decision-lane material and the ONE
    carrier carries it — inject_pass touches no message byte."""
    sid = "v6341-d2-a"
    rl.clear(sid)
    rl._park(sid, "block body d2")
    req = {"messages": [{"role": "user", "content": "hi"}]}
    rl.inject_pass(req, sid)
    joined = "\n".join(str(m.get("content") or "") for m in req["messages"])
    assert "block body d2" not in joined, (
        "the reading must ride the unified carrier, not a loose direct rule")
    assert "reflex_" not in joined.lower()


def test_parent_bite_plugin_request_has_no_reflex_rule_only_the_one_carrier():
    """Driving the REAL on_llm_request seam with a parked reading: the parent
    emitted a `[PLATFORM RULE: reflex_<n>]` beside the standing contract. Now
    every lane block is inside the ONE unified_emit_envelope carrier."""
    sid = "v6341-d2-b"
    rl.clear(sid)
    rl._park(sid, "block body plugin d2")
    req = {"messages": [{"role": "user", "content": "fix the renderer"}],
           "model": "z-ai/glm-5.3-flash"}
    saved = plugin._log_route
    plugin._log_route = lambda *a, **kw: None
    try:
        plugin.on_llm_request(request=req, original_request=req,
                              session_id=sid)
    finally:
        plugin._log_route = saved
    joined = "\n".join(str(m.get("content") or "") for m in req["messages"])
    assert "reflex_" not in joined.lower(), (
        "no standing reflex.<n> rule id may remain for a folded reading")
    assert CARRIER_RULE in joined, "the folded reading must ride the ONE carrier"
    carriers = [m for m in req["messages"]
                if CARRIER_RULE in str(m.get("content") or "")]
    assert len(carriers) == 1
    assert carriers[0].get("role") == "system"
    assert "\u25c7lane:decision:" in str(carriers[0].get("content") or "")
