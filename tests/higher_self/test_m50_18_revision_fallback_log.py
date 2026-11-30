"""M50-18 / M56: a POST model fallback must never be SILENT — and there is no
longer a shipped fallback model to be silent about.

Owner ruling: this lane should NOT fall back at all — PRE and POST must run the
same model. M56 finishes that: the hard-coded "z-ai/glm-5.3" is RETIRED, so the
only remaining case is "config supplied nothing", reported as
`model_config_missing` with the pre-M56 spelling `unset_model_key` dual-emitted
alongside it for one release (spec §4).

Background (kept for the audit trail): operative reported PRE/POST model
divergence; verified false on the current fleet — resolution is
anthropic/claude-sonnet-5.5 for both on all 11 profiles. The claim was only
*latently* true: the revision defaulted to a hard-coded z-ai/glm-5.3 and reached
the anchor model via an override inside a swallowed try/except, so a thrown read
silently ran glm-5.3 at reasoning_effort=max — the empty-response pairing.
"""
from hermes_router.completion_audit import (
    _REVISION_MODEL_FALLBACK,
    _revision_fallback_reason,
)


def test_fallback_reported_when_config_names_no_model():
    """No configured model is the failure case now, and it is NAMED."""
    assert _revision_fallback_reason("", "") == "model_config_missing"


def test_no_fallback_when_anchor_model_resolved():
    assert _revision_fallback_reason("", "anthropic/claude-sonnet-5.5") == ""


def test_anchor_failure_is_the_reported_reason():
    r = _revision_fallback_reason("anchor_load_raised:ValueError", "x")
    assert r == "anchor_load_raised:ValueError"


def test_missing_primary_is_reported():
    assert _revision_fallback_reason("no_anchor_primary", "x") == "no_anchor_primary"


def test_reason_wins_even_if_model_looks_fine():
    """A swallowed read failure matters even when a model name is present."""
    assert _revision_fallback_reason("no_anchor_primary",
                                     "anthropic/claude-sonnet-5.5") == "no_anchor_primary"


def test_never_throws_on_junk():
    # M56: a blank model is the missing-config case, whatever the input shape.
    # `0` is not a model id, so it is blank — not "fine".
    assert _revision_fallback_reason(None, None) == "model_config_missing"
    assert _revision_fallback_reason(123, _REVISION_MODEL_FALLBACK) == "123"
    assert _revision_fallback_reason("", 0) == "model_config_missing"


def test_fallback_constant_is_retired():
    """M56: there is NO shipped fallback model — config names it, or the lane
    reports model_config_missing. Pinned so a literal cannot creep back in."""
    assert _REVISION_MODEL_FALLBACK == "", (
        "a shipped fallback model is the hardcode M56 removed")
