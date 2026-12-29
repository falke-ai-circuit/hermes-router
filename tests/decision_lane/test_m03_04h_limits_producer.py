"""M03-04H — decision reading LIMITS producer (optional answer field, default none)."""
from __future__ import annotations

import json
import os
import sys

PLUGIN_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PARENT_DIR = os.path.dirname(PLUGIN_DIR)
for _p in (PLUGIN_DIR, PARENT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from hermes_router import decision as dec  # noqa: E402
from hermes_router import decision_extract as dx  # noqa: E402


def _envelope():
    return {
        "options": [{"id": "opt-1", "label": "ship"},
                    {"id": "opt-2", "label": "hold"}],
        "frame": "choose a route",
        "fork_class": "delivery_vs_hold",
    }


def _body(**over):
    obj = {"choice": "opt-1", "confidence": 0.7, "alternatives": ["opt-2"]}
    obj.update(over)
    return json.dumps(obj)


CANDS = [
    {"label": "run the check", "move": "run_check", "kind": "run", "target": ""},
    {"label": "read the file", "move": "inspect", "kind": "read", "target": "a.py"},
    {"label": "edit the file", "move": "edit", "kind": "edit", "target": "a.py"},
]


def _data(limits_marker="missing"):
    action = {"probabilities": {"a1": 0.7, "a2": 0.2, "a3": 0.1}}
    data = {"answers": {"action": action}}
    if limits_marker != "missing":
        action["limits"] = limits_marker
    return data


def test_question_asks_limits_optional_120():
    env = dec.build_envelope("s-lim-q", "redis or memcached?",
                             ["redis", "memcached"], "pre", {})
    text = str((env.get("question") or {}).get("text") or "")
    assert "limits" in text
    assert "none" in text
    assert "120" in text
    assert "optional" in text


def test_validate_verdict_carries_limits_and_ignores_bad_value():
    v, why = dec.validate_verdict(_body(limits="no test run yet"), _envelope())
    assert why == "ok" and v["limits"] == "no test run yet"
    # missing: no key invented; renderer defaults to none
    v2, why2 = dec.validate_verdict(_body(), _envelope())
    assert why2 == "ok" and "limits" not in v2
    # non-string / blank never REASON_MALFORMED
    for bad in (123, None, "", "   ", ["x"]):
        v3, why3 = dec.validate_verdict(_body(limits=bad), _envelope())
        assert why3 == "ok" and "limits" not in v3
    # unknown keys still rejected
    _v4, why4 = dec.validate_verdict(_body(bogus=1), _envelope())
    assert why4 == dec.REASON_MALFORMED


def test_validate_verdict_caps_limits_120():
    v, why = dec.validate_verdict(_body(limits="x" * 200), _envelope())
    assert why == "ok" and len(v["limits"]) == 120


def test_parsed_limits_renders_text_and_missing_renders_none():
    got = dx.parse(_data("unverified: no network check"), CANDS, anchor={})
    block = dx.render(got, anchor={})
    assert "▌**LIMITS** unverified: no network check" in block
    plain = dx.parse(_data("missing"), CANDS, anchor={})
    block2 = dx.render(plain, anchor={})
    assert "▌**LIMITS** none" in block2


def test_parsed_limits_capped_and_invalid_ignored():
    got = dx.parse(_data("y" * 200), CANDS, anchor={})
    assert len(got["limits"]) == dx.LIMITS_CHARS == 120
    for bad in (123, None, "", ["x"]):
        p = dx.parse(_data(bad), CANDS, anchor={})
        assert "limits" not in p
