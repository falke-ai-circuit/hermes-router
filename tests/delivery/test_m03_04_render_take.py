"""M03-04 — RENDER/1 prompt gains TAKE (≤240); uncensored requiredness unchanged."""
from __future__ import annotations

from hermes_router import unc_template as uct
from hermes_router.kernel.schema import fields as ef


def test_render1_prompt_has_take_line_with_cap():
    block = uct.block()
    assert "▌**TAKE** ≤240 chars" in block
    assert "TAKE" in uct.FIELDS
    assert "TAKE" in ef.declared_labels("uncensored")


def test_uncensored_requiredness_stays_limits_body_only():
    assert "TAKE" not in ef.REQUIRED_BY_LANE["uncensored"]
    block = ("▌**READ** x\n▌**SHADOW** none\n▌**LEVERAGE** none\n"
             "▌**ASSIMILATION** none\n▌**LIMITS** none\n▌**BODY**\nx")
    assert ef.check("pre_render", block) == (5, [])


def test_take_parses_when_present_but_is_not_required():
    block = ("▌**READ** x\n▌**TAKE** the verdict\n▌**SHADOW** none\n"
             "▌**LEVERAGE** none\n▌**ASSIMILATION** none\n▌**LIMITS** none\n"
             "▌**BODY**\nx")
    assert ef.check("pre_render", block)[1] == []
    assert ef.fields_dict(block)["TAKE"] == "the verdict"
