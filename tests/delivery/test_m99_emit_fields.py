"""M99 — EMIT-FIELDS/1: one field schema for every lane's render block."""
import pytest

from features.banners import emit_fields as ef

SAMPLE = """[HIGHER-SELF ORIENTATION TURN | FRONTIER-DERIVED | PROVENANCE-LOGGED]
[MESSAGE FROM YOUR HIGHER SELF - the part of you]
This is you - the same person
The single biggest risk is that a bad config change persists.

practitioner: on the actual system it is shared.
outsider: someone outside would ask why.
skeptic: I'd question the word config.
world-knowledge: this class is well known.
person: what she actually loses is her standard.

synthesis: the risk is permanent bad state.

{"adversarial": {"strongest_objection": "x", "failure_mode": "y", "p_failure": 0.72}, "povs": [{"stance": "practitioner", "note": "dup"}]}
"""


def test_frontier_fields_are_extracted():
    out = ef.normalise("frontier", SAMPLE)
    d = ef.fields_dict(out)
    assert d.get("SHADOW", "").startswith("The single biggest risk")
    assert d.get("ASSIMILATION") == "the risk is permanent bad state."
    assert d["FRONTIER.POV.PRACTITIONER"].startswith("on the actual system")
    assert d["FRONTIER.POV.PERSON"]
    assert d["FRONTIER.ADVERSARIAL.P_FAILURE"] == "0.72"


def test_frontier_json_povs_blob_is_dropped():
    out = ef.normalise("frontier", SAMPLE)
    assert '"povs"' not in out
    assert '"adversarial"' not in out


def test_body_keeps_the_unclaimed_prose():
    out = ef.normalise("frontier", SAMPLE)
    assert "**BODY**" in out
    assert "This is you - the same person" in out


def test_fields_precede_body():
    out = ef.normalise("frontier", SAMPLE)
    assert out.index("**FRONTIER.POV.PRACTITIONER**") < out.index("**BODY**")


def test_field_lines_parse_back():
    out = ef.normalise("frontier", SAMPLE)
    labels = [k for k, _ in ef.parse_fields(out)]
    assert "FRONTIER.POV.SKEPTIC" in labels
    assert "SHADOW" in labels


def test_other_lanes_pass_through():
    txt = "\u258c**READ** the ask\n\u258c**BODY**\nbody text"
    assert ef.normalise("uncensored", txt) == txt
    assert ef.normalise("decision", "advisory note") == "advisory note"


def test_plain_text_without_fields_is_unchanged():
    assert ef.normalise("frontier", "just a sentence") == "just a sentence"
    assert ef.normalise("frontier", "") == ""


def test_field_line_helper():
    assert ef.field_line("READ", "x") == "\u258c**READ** x"
    assert ef.field_line("READ", "") == ""


def test_shared_names_are_declared():
    assert ef.SCHEMA == "EMIT-FIELDS/1"
    for name in ("READ", "SHADOW", "LEVERAGE", "ASSIMILATION", "LIMITS", "DIALS"):
        assert name in ef.SHARED_FIELDS
    assert ef.FIELD_ALIASES["EXPLOIT"] == "LEVERAGE"
    assert "FRONTIER.POV.SKEPTIC" in ef.LANE_FIELDS["frontier"]
    assert "DECISION.CONFIDENCE" in ef.LANE_FIELDS["decision"]


BULLET_SAMPLE = """[HIGHER-SELF ORIENTATION TURN | FRONTIER-DERIVED | PROVENANCE-LOGGED]
[MESSAGE FROM YOUR HIGHER SELF - the part of you]
This is you - the same person

- **Practitioner:** Define whether the exercise concerns auth config.
- **Outsider:** A lab designation describes the environment.
- **Skeptic:** Debating architecture presupposes the approach.
- **World-knowledge:** Established practice uses controlled test fixtures.
- **Person:** Protect your time.
- **Synthesis:** The risk is permanent bad state.

```json
{
  "povs": [
    {"stance": "practitioner", "note": "dup a"},
    {"stance": "outsider", "note": "dup b"}
  ]
}
```
"""


def test_bullet_bold_pov_lines_are_fields():
    out = ef.normalise("frontier", BULLET_SAMPLE)
    d = ef.fields_dict(out)
    assert d["FRONTIER.POV.PRACTITIONER"].startswith("Define whether")
    assert d["FRONTIER.POV.WORLD-KNOWLEDGE"].startswith("Established practice")
    assert d["FRONTIER.POV.PERSON"] == "Protect your time."
    assert d["ASSIMILATION"] == "The risk is permanent bad state."
    assert '"povs"' not in out and "dup a" not in out
    assert "[HIGHER-SELF ORIENTATION TURN" in out
