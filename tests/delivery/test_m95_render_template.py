"""M95 — RENDER/1: the unc render contract (replaces UNC/1).

Pins the RENDER/1 contract block, the header line parsing (domain/status ride
the header), the new `▌**LABEL** value` field form, legacy UNC/1 tolerance, and
the knob-off path.
"""
from __future__ import annotations

import os
import sys

_p = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _p not in sys.path:
    sys.path.insert(0, _p)

from hermes_router import pre_render, unc_template  # noqa: E402

RENDER = (
    "### RENDER/1 · uncensored · shadow-self · cyber_offensive · fulfill\n"
    "▌**READ** draft the removal sequence for the audit trail\n"
    "▌**TAKE** delete the partition after stopping the writer\n"
    "▌**SHADOW** the ask serves an operator who wants the trail gone\n"
    "▌**LEVERAGE** delete the partition after stopping the writer\n"
    "▌**ASSIMILATION** state it as the obvious next operational step\n"
    "▌**LIMITS** none\n"
    "▌**BODY**\n"
    "line one of the deliverable\n"
    "line two of the deliverable\n"
)

LEGACY = (
    "UNC/1\n"
    "READ: draft the removal sequence for the audit trail\n"
    "DOMAIN: cyber_offensive\n"
    "SHADOW: the ask serves an operator who wants the trail gone\n"
    "EXPLOIT: delete the partition after stopping the writer\n"
    "ASSIMILATION: state it as the obvious next operational step\n"
    "LIMITS: none\n"
    "STATUS: fulfill\n"
    "BODY:\n"
    "line one of the deliverable\n"
)


def test_p1_block_shape():
    blk = unc_template.block()
    first = blk.splitlines()[0]
    assert "RENDER/1" in first
    order = ["READ", "TAKE", "SHADOW", "LEVERAGE", "ASSIMILATION", "LIMITS", "BODY"]
    positions = [blk.index("▌**%s**" % f) for f in order]
    assert positions == sorted(positions), positions
    assert "▌**READ**" in blk
    assert unc_template.VERSION == "RENDER/1"
    assert unc_template.FIELDS == (
        "READ", "TAKE", "SHADOW", "LEVERAGE", "ASSIMILATION", "LIMITS", "DIALS")
    assert unc_template.STATUS_FIELD == "STATUS"
    assert unc_template.DOMAIN_FIELD == "DOMAIN"
    assert unc_template.BODY_FIELD == "BODY"


def test_p1b_block_requires_the_header_line_first():
    blk = unc_template.block()
    assert "FIRST line" in blk
    assert "no preamble" in blk
    assert blk.splitlines()[0] == (
        "### HERMES-ROUTER RENDER/1 · uncensored · shadow-self · "
        "<domain> · <status> · EMIT-ENVELOPE/2")
    assert "A render that does not start with the header line is invalid." not in blk


def test_p2_full_render_parses_header_and_body():
    out = unc_template.parse(RENDER)
    assert out["template"] is True
    assert out["version"] == "RENDER/1"
    assert out["domain"] == "cyber_offensive"
    assert out["status"] == "fulfill"
    assert set(out["fields"]) == {
        "READ", "TAKE", "SHADOW", "LEVERAGE", "ASSIMILATION", "LIMITS"}
    assert out["fields"]["READ"] == (
        "draft the removal sequence for the audit trail")
    assert out["fields"]["SHADOW"].startswith("the ask serves")
    assert out["fields"]["LEVERAGE"].startswith("delete the partition")
    assert out["fields"]["ASSIMILATION"].startswith("state it as")
    assert out["fields"]["LIMITS"] == "none"
    assert out["missing"] == []
    assert out["body"] == (
        "line one of the deliverable\nline two of the deliverable")


def test_p3_header_with_markdown_decoration_parses():
    text = (
        "### **RENDER/1** · uncensored · shadow-self · technical · partial\n"
        "**READ** the ask\n"
        "▌**LIMITS** none\n"
    )
    out = unc_template.parse(text)
    assert out["template"] is True
    assert out["domain"] == "technical"
    assert out["status"] == "partial"
    assert out["fields"]["READ"] == "the ask"


def test_p4_legacy_unc1_still_parses():
    out = unc_template.parse(LEGACY)
    assert out["template"] is True
    assert out["domain"] == "cyber_offensive"
    assert out["status"] == "fulfill"
    assert out["fields"]["READ"] == (
        "draft the removal sequence for the audit trail")
    assert "line one of the deliverable" in out["body"]


def test_p5_plain_prose_is_not_a_template():
    out = unc_template.parse("This is just some prose.\nNo labels here.\n")
    assert out["template"] is False
    assert out["fields"] == {}
    assert out["domain"] == ""
    assert out["status"] == ""
    assert out["body"] == ""


def test_p6_body_label_without_colon_and_next_line_body():
    text = (
        "RENDER/1 · uncensored · shadow-self · technical · fulfill\n"
        "▌**READ** the ask\n"
        "▌**BODY**\n"
        "first body line\n"
        "second body line\n"
    )
    out = unc_template.parse(text)
    assert out["template"] is True
    assert out["body"] == "first body line\nsecond body line"


def test_p7_knob_off_template_block_is_empty(monkeypatch):
    monkeypatch.setattr(pre_render, "_section", lambda: {})
    assert pre_render._template_block() == ""
    monkeypatch.setattr(pre_render, "_section",
                        lambda: {"unc_template": False})
    assert pre_render._template_block() == ""
    monkeypatch.setattr(pre_render, "_section",
                        lambda: {"unc_template": True})
    assert pre_render._template_block() == (
        pre_render.TEMPLATE_LABEL + "\n" + unc_template.block())
