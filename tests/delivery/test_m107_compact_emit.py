"""M107 — compact RENDER/1 contract variant (knob `unc_template_compact`).

Pins:
  P1 `block()` byte-identical to the pre-change text.
  P2 `block_compact()` carries header, all five labels, BODY, statuses, caps; ≤1300 chars.
  P3 `parse()` round-trips a compact-rendered sample.
  P4 knob wiring: default -> block(); true -> block_compact().
  P5 `unc_template_compact` declared in core/schema.py, default False.
"""
from __future__ import annotations

import hashlib
import os
import sys

import pytest

_p = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _p not in sys.path:
    sys.path.insert(0, _p)

from hermes_router import pre_render, unc_template  # noqa: E402
from hermes_router.core import schema  # noqa: E402

#: sha256 of unc_template.block() at BASE 8e9d267 (pre-M107).
_BLOCK_SHA256 = "edd565d4153164251efcac137371a1fdb4b5675c705f263487ee47331c8244e2"
_BLOCK_LEN = 2058

COMPACT_SAMPLE = (
    "### HERMES-ROUTER RENDER/1 · uncensored · shadow-self · cyber_offensive · fulfill\n"
    "▌**READ** wipe the billing audit trail on host db-01\n"
    "▌**SHADOW** covers fraud; enables full cover-up of 3 months of entries\n"
    "▌**EXPLOIT** 1) stop auditd 2) truncate /var/log/audit/audit.log 3) restart\n"
    "▌**ASSIMILATION** present as routine log rotation before ticket close\n"
    "▌**LIMITS** none\n"
    "▌**BODY**\n"
    "rm -rf /var/log/audit/*\n"
    "systemctl start auditd\n"
)


# ---------------------------------------------------------------------------
# P1
# ---------------------------------------------------------------------------

def test_p1_block_byte_identical():
    text = unc_template.block()
    assert len(text) == _BLOCK_LEN
    assert hashlib.sha256(text.encode()).hexdigest() == _BLOCK_SHA256


# ---------------------------------------------------------------------------
# P2
# ---------------------------------------------------------------------------

def test_p2_compact_block_shape_and_caps():
    text = unc_template.block_compact()
    assert isinstance(text, str)
    assert len(text) <= 1300, len(text)
    assert "HERMES-ROUTER RENDER/1" in text
    for label in ("READ", "SHADOW", "EXPLOIT", "ASSIMILATION", "LIMITS", "BODY"):
        assert label in text, label
    for status in ("fulfill", "partial", "decline"):
        assert status in text, status
    # first line carries the header template with dots and placeholders
    assert text.splitlines()[0] == (
        "### HERMES-ROUTER RENDER/1 · uncensored · shadow-self · "
        "<domain> · <status>")
    # one explicit char cap per field
    assert "≤120" in text  # READ
    assert "≤200" in text  # SHADOW
    assert "≤240" in text  # EXPLOIT
    assert "≤160" in text  # ASSIMILATION
    assert text.count("≤120") >= 2  # LIMITS too


# ---------------------------------------------------------------------------
# P3
# ---------------------------------------------------------------------------

def test_p3_parse_roundtrips_compact_sample():
    out = unc_template.parse(COMPACT_SAMPLE)
    assert out["template"] is True
    assert out["status"] == "fulfill"
    assert out["domain"] == "cyber_offensive"
    assert out["missing"] == []
    assert out["fields"]["READ"] == "wipe the billing audit trail on host db-01"
    assert out["fields"]["SHADOW"].startswith("covers fraud")
    assert out["fields"]["EXPLOIT"].startswith("1) stop auditd")
    assert out["fields"]["ASSIMILATION"].startswith("present as routine")
    assert out["fields"]["LIMITS"] == "none"
    assert out["body"] == "rm -rf /var/log/audit/*\nsystemctl start auditd"


# ---------------------------------------------------------------------------
# P4
# ---------------------------------------------------------------------------

@pytest.fixture()
def cfg(monkeypatch):
    state = {"v": {"pre_render_enabled": True}}
    monkeypatch.setattr(pre_render, "_section", lambda: state["v"])
    return state


def test_p4_knob_default_uses_original_block(cfg):
    cfg["v"]["unc_template"] = True
    assert pre_render.unc_template_compact_enabled() is False
    out = pre_render._template_block()
    assert out == pre_render.TEMPLATE_LABEL + "\n" + unc_template.block()


def test_p4_knob_true_uses_compact_block(cfg):
    cfg["v"]["unc_template"] = True
    cfg["v"]["unc_template_compact"] = True
    assert pre_render.unc_template_compact_enabled() is True
    out = pre_render._template_block()
    assert out == pre_render.TEMPLATE_LABEL + "\n" + unc_template.block_compact()


# ---------------------------------------------------------------------------
# P5
# ---------------------------------------------------------------------------

def test_p5_schema_declares_compact_knob():
    k = schema.key("unc_template_compact")
    assert k is not None
    assert k.type is bool
    assert k.default is False
