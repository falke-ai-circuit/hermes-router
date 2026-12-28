"""M03-04 — the decision reading carries LIMITS (cap 120), optional on the lane."""
from __future__ import annotations

from hermes_router import decision_extract as dx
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
    "margin": 0.68, "confidence": 0.80,
    "mindset": {"scope": -0.5, "rigour": 1.0},
}


def test_decision_reading_always_has_limits_and_cap():
    block = dx.render(PARSED, anchor={})
    f = ef.fields_dict(block)
    assert "LIMITS" in f and len(f["LIMITS"]) <= dx.LIMITS_CHARS == 120
    assert f["LIMITS"] == "none"
    assert ef.check("decision", block)[1] == []


def test_decision_limits_value_is_capped_at_120():
    got = dict(PARSED, limits="x" * 200)
    f = ef.fields_dict(dx.render(got, anchor={}))
    assert len(f["LIMITS"]) == 120 and f["LIMITS"].endswith("…")
    assert ef.check("decision", dx.render(got, anchor={}))[1] == []
