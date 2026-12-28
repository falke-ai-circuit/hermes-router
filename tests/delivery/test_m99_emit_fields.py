"""M99 — EMIT-FIELDS/1: one field schema for every lane's render block."""
import pytest

from kernel.schema import fields as ef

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
    assert d.get("TAKE") == "the risk is permanent bad state."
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
    assert ef.SCHEMA == "EMIT-FIELDS/2"
    for name in ("READ", "TAKE", "SHADOW", "LIMITS", "DIALS"):
        assert name in ef.SHARED_FIELDS
    assert ef.FIELD_ALIASES["uncensored"]["EXPLOIT"] == "LEVERAGE"
    assert "FRONTIER.POV.SKEPTIC" in ef.LANE_FIELDS["frontier"]
    assert "DECISION.CONFIDENCE" in ef.LANE_FIELDS["decision"]
    assert "DECISION.CHOICE" in ef.LANE_FIELDS["decision"]
    assert "FRONTIER.SENSE_CHECK.RESULT_PLAUSIBLE" in ef.LANE_FIELDS["frontier"]


def test_validate_flags_undeclared_and_never_rewrites():
    blk = "\u258c**READ** x\n\u258c**NONSENSE** y\n\u258c**TAKE** z"
    errs = ef.validate("frontier", blk)
    assert "undeclared_field:NONSENSE" in errs
    assert ef.validate("frontier", blk) is not None
    assert "\u258c**READ** x" in blk  # caller keeps the bytes


def test_validate_accepts_the_lane_group_and_aliases():
    # M03-02 (EMIT-SCHEMA-2 §7 V3): aliases are PER LANE — EXPLOIT is the
    # uncensored/audit alias of LEVERAGE, DECISION.MILESTONE the decision
    # alias of DECISION.TASK; neither is accepted on the other's lane.
    blk = ("\u258c**READ** x\n\u258c**DECISION.CHOICE** opt-2\n"
           "\u258c**DECISION.CONFIDENCE** 0.74\n\u258c**EXPLOIT** none")
    errs = ef.validate("decision", blk)
    assert "undeclared_field:EXPLOIT" in errs
    ok_dec = ("\u258c**READ** x\n\u258c**DECISION.CHOICE** opt-2\n"
              "\u258c**DECISION.MILESTONE** ship")
    assert ef.validate("decision", ok_dec) == []
    ok_unc = "\u258c**READ** x\n\u258c**EXPLOIT** none"
    assert ef.validate("uncensored", ok_unc) == []


def test_sense_check_json_becomes_fields():
    txt = ('something\n{"sense_check": {"result_plausible": true, '
           '"absurdities": ["x"], "confidence": 0.62}}')
    d = ef.fields_dict(ef.normalise("frontier", txt))
    assert d.get("FRONTIER.SENSE_CHECK.RESULT_PLAUSIBLE") == "true"
    assert d.get("FRONTIER.SENSE_CHECK.ABSURDITIES") == "x"
    assert d.get("FRONTIER.SENSE_CHECK.CONFIDENCE") == "0.62"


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
    assert d["TAKE"] == "The risk is permanent bad state."
    assert '"povs"' not in out and "dup a" not in out
    assert "[HIGHER-SELF ORIENTATION TURN" in out
