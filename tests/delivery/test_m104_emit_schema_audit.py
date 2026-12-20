"""M104 audit — the emit schema is respected on every lane, at both edges.

The claim audited: for each lane the block handed to the model and the block
shown to the reader parse to the SAME declared fields, and every label it uses
is declared for that lane (EMIT-FIELDS/2 — shared spine + lane group).

Inject == render is structural for decision (one string is both injected and
noted as lane material) and for frontier (the advisory is normalised before
the inject, and normalise is idempotent so the render's own call returns the
same bytes).
"""
import pytest

from hermes_router import decision_midturn as dmt
from hermes_router import unc_template as uct
from hermes_router.features.banners import emit_fields as ef

ENV = {
    "options": [{"id": "opt-1", "label": "ship the narrow fix"},
                {"id": "opt-2", "label": "revert the branch"}],
    "weighting": {"weights": {"opt-1": 0.7, "opt-2": 0.3},
                  "band": "strong", "evidence": []},
    "scope": {},
    "fork_class": "delivery_vs_revert",
    "mindset": {"scope": 0.0, "rigour": 0.0},
}

VERDICT = {"choice": "opt-1", "confidence": 0.82, "alternatives": ["opt-2"],
           "why_not": "revert loses the seam", "sig": "abc",
           "frame": "execution"}


def _render(monkeypatch, register):
    cfg = {"frame": register} if register else {}
    monkeypatch.setattr(dmt, "_cfg", lambda: dict(cfg))
    return dmt._render_midturn_advisory(VERDICT, ENV, {})


def test_decision_execution_block_validates(monkeypatch):
    out = _render(monkeypatch, "execution")
    assert ef.validate("decision", out) == []
    d = ef.fields_dict(out)
    assert d["DECISION.CHOICE"] == "ship the narrow fix"
    assert d["DECISION.CONFIDENCE"] == "0.82"
    assert d["DECISION.FRAME"].startswith("execution")
    assert d["LIMITS"]
    assert len(out) <= dmt.FORK_NOTE_MAX_CHARS


def test_decision_impulse_block_validates(monkeypatch):
    out = _render(monkeypatch, "impulse")
    assert ef.validate("decision", out) == []
    d = ef.fields_dict(out)
    assert d["TAKE"] == "ship the narrow fix"
    assert d["DECISION.CONFIDENCE"] == "0.82"


def test_decision_block_survives_the_render_edge_unchanged(monkeypatch):
    """The render edge validates — it must not rewrite the injected bytes."""
    out = _render(monkeypatch, "execution")
    assert ef.normalise("decision", out) == out
    assert ef.fields_dict(out) == ef.fields_dict(ef.normalise("decision", out))


def test_frontier_normalised_block_validates_and_is_idempotent():
    sample = (
        "The single biggest risk is that a bad config change persists.\n\n"
        "practitioner: on the actual system it is shared.\n"
        "outsider: someone outside would ask why.\n"
        "skeptic: I'd question the word config.\n"
        "world-knowledge: this class is well known.\n"
        "person: protect your time.\n"
        "synthesis: the risk is permanent bad state.\n"
        "claim: the biggest gap is that nothing verifies it.\n"
        '{"adversarial": {"strongest_objection": "x", "failure_mode": "y", '
        '"p_failure": 0.72}}'
    )
    a = ef.normalise("frontier", sample)
    assert ef.validate("frontier", a) == []
    assert ef.normalise("frontier", a) == a
    d = ef.fields_dict(a)
    assert d["TAKE"] == "the risk is permanent bad state."
    assert d["FRONTIER.ADVERSARIAL.P_FAILURE"] == "0.72"


def test_every_lane_declares_the_shared_spine():
    for lane in ("uncensored", "decision", "frontier"):
        allowed = ef.declared_labels(lane)
        for name in ef.SHARED_FIELDS:
            assert name in allowed, (lane, name)


def test_unc_template_fields_are_all_declared():
    allowed = ef.declared_labels("uncensored")
    for name in uct.FIELDS:
        assert name in allowed, name
    assert uct.BODY_FIELD in allowed


def test_undeclared_label_is_an_error_not_a_silent_pass():
    bad = "\u258c**FRONTIER.POV.SKEPTIC** x"
    assert ef.validate("decision", bad) == ["undeclared_field:FRONTIER.POV.SKEPTIC"]
    assert ef.validate("frontier", bad) == []
