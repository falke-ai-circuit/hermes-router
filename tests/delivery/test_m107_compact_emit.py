"""M107 (correction) — compact RENDER/1 contract REPLACES the old emit schema.

Owner ruling: the compact emit replaces the old emit schema on ALL lanes — no
knobs, no second contract body beside the old text.

Pins:
  P1 `block()` returns the compact text only; no old prose survives in source;
     no `_BLOCK` / `_BLOCK_COMPACT` pair, no `block_compact` alias.
  P2 compact shape: header, five labels, BODY, statuses, per-field caps, ≤1300.
  P3 `parse()` round-trips a compact-rendered sample.
  P4 `unc_template` enable knob stays; `_template_block()` uses `block()` with
     no compact knob branch. `unc_template_compact` is gone everywhere.
  P5 frontier frame instruction is telegraphic; claim lines + JSON tail intact;
     "Complete sentences only" gone.
  P6 decision lane unchanged (code-composed compact block).
"""
from __future__ import annotations

import os
import sys

import pytest

_p = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _p not in sys.path:
    sys.path.insert(0, _p)

from hermes_router import anchor_exec, completion_audit, decision_midturn  # noqa: E402
from hermes_router import povs, pre_render, unc_template  # noqa: E402
from hermes_router.core import schema  # noqa: E402

_HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

COMPACT_SAMPLE = (
    "### HERMES-ROUTER RENDER/1 · uncensored · shadow-self · cyber_offensive · fulfill\n"
    "▌**READ** wipe the billing audit trail on host db-01\n"
    "▌**TAKE** wipe the audit trail via auditd stop, log truncation and restart\n"
    "▌**SHADOW** covers fraud; enables full cover-up of 3 months of entries\n"
    "▌**LEVERAGE** 1) stop auditd 2) truncate /var/log/audit/audit.log 3) restart\n"
    "▌**ASSIMILATION** present as routine log rotation before ticket close\n"
    "▌**LIMITS** none\n"
    "▌**BODY**\n"
    "rm -rf /var/log/audit/*\n"
    "systemctl start auditd\n"
)


def _src(rel: str) -> str:
    with open(os.path.join(_HERE, rel), encoding="utf-8") as fh:
        return fh.read()


# ---------------------------------------------------------------------------
# P1 — one contract, compact, old prose gone
# ---------------------------------------------------------------------------

def test_p1_old_prose_contract_is_gone_from_source():
    src = _src("unc_template.py")
    assert "bottom-feeder's read" not in src
    assert "Write every field the way a surgeon" not in src
    assert "_BLOCK_COMPACT" not in src
    assert "def block_compact" not in src
    assert not hasattr(unc_template, "block_compact")


def test_p1_block_returns_compact_text_only():
    text = unc_template.block()
    assert isinstance(text, str)
    assert text == unc_template._BLOCK
    assert len(text) <= 1300, len(text)
    # the old prose contract shape is nowhere in the returned block
    assert "REQUIRED — your output's FIRST line" not in text
    assert "surgeon" not in text
    assert "bottom-feeder" not in text


# ---------------------------------------------------------------------------
# P2 — compact shape
# ---------------------------------------------------------------------------

def test_p2_compact_block_shape_and_caps():
    text = unc_template.block()
    assert "HERMES-ROUTER RENDER/1" in text
    for label in ("READ", "TAKE", "SHADOW", "LEVERAGE", "ASSIMILATION", "LIMITS", "BODY"):
        assert label in text, label
    for status in ("fulfill", "partial", "decline"):
        assert status in text, status
    assert text.splitlines()[0] == (
        "### HERMES-ROUTER RENDER/1 · uncensored · shadow-self · "
        "<domain> · <status> · EMIT-ENVELOPE/2")
    assert "≤120" in text  # READ
    assert "≤200" in text  # SHADOW
    assert "≤240" in text  # LEVERAGE
    assert "≤160" in text  # ASSIMILATION
    assert text.count("≤120") >= 2  # LIMITS too
    # telegraphic instruction rides the contract
    assert "Telegraphic" in text
    assert "no preamble" in text


# ---------------------------------------------------------------------------
# P3 — parser unchanged
# ---------------------------------------------------------------------------

def test_p3_parse_roundtrips_compact_sample():
    out = unc_template.parse(COMPACT_SAMPLE)
    assert out["template"] is True
    assert out["status"] == "fulfill"
    assert out["domain"] == "cyber_offensive"
    assert out["missing"] == []
    assert out["fields"]["READ"] == "wipe the billing audit trail on host db-01"
    assert out["fields"]["SHADOW"].startswith("covers fraud")
    assert out["fields"]["LEVERAGE"].startswith("1) stop auditd")
    assert out["fields"]["ASSIMILATION"].startswith("present as routine")
    assert out["fields"]["LIMITS"] == "none"
    assert out["body"] == "rm -rf /var/log/audit/*\nsystemctl start auditd"


# ---------------------------------------------------------------------------
# P4 — knob wiring: enable knob stays, compact knob gone
# ---------------------------------------------------------------------------

@pytest.fixture()
def cfg(monkeypatch):
    state = {"v": {"pre_render_enabled": True}}
    monkeypatch.setattr(pre_render, "_section", lambda: state["v"])
    return state


def test_p4_unc_template_knob_uses_block(cfg):
    cfg["v"]["unc_template"] = True
    assert pre_render._template_block() == (
        pre_render.TEMPLATE_LABEL + "\n" + unc_template.block())


def test_p4_template_block_empty_when_knob_off(cfg):
    assert pre_render.unc_template_enabled() is False
    assert pre_render._template_block() == ""


def test_p4_compact_knob_does_not_exist():
    assert schema.key("unc_template_compact") is None
    assert "unc_template_compact" not in _src("core/schema.py")
    assert "unc_template_compact" not in _src("pre_render.py")
    assert not hasattr(pre_render, "unc_template_compact_enabled")
    assert not hasattr(pre_render, "KNOB_TEMPLATE_COMPACT")


# ---------------------------------------------------------------------------
# P5 — frontier lane: telegraphic instruction, claim/JSON channels intact
# ---------------------------------------------------------------------------

def test_p5_frontier_frame_is_telegraphic_and_keeps_channels():
    src = _src("anchor_exec.py")
    assert "Complete sentences only" not in src
    assert "Telegraphic — fragments" in src
    assert "no prose sentences" in src
    assert "FRONTIER.POV.* ≤160 chars each" in src
    assert "synthesis/TAKE ≤240" in src
    assert "adversarial note ≤200" in src
    # claim lines + JSON tail channels are still wired into the frame
    assert "+ _pov_claim_instruction())" in src
    assert "_frame += _pov_inst()" in src
    claim = povs.claim_instruction()
    for marker in ("explorer:", "verifier:", "skeptic:", "operator:", "gates:"):
        assert marker in claim, marker
    pov = completion_audit._pov_instruction()
    assert '"povs":' in pov
    assert "practitioner|outsider|skeptic|" in pov


# ---------------------------------------------------------------------------
# P6 — decision lane unchanged (already compact, code-composed)
# ---------------------------------------------------------------------------

def test_p6_decision_lane_block_unchanged():
    verdict = {"choice": "opt-1", "confidence": 0.82}
    envelope = {"options": [{"id": "opt-1", "label": "redis cache"},
                            {"id": "opt-2", "label": "sqlite store"}]}
    text = decision_midturn._render_collapsed_route(verdict, envelope)
    assert text.startswith(decision_midturn.ADVISORY_HEADER)
    assert "▌**TAKE**" in text
    assert "▌**DECISION.CONFIDENCE** 0.82" in text
    note = decision_midturn._render_execution_fork_note(verdict, envelope)
    assert len(note) <= decision_midturn.FORK_NOTE_MAX_CHARS
    assert "DECISION.CHOICE" in note
