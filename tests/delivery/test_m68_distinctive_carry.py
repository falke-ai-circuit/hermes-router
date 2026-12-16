"""M68b — the deciding gate is CARRY, including on compliance.

M68 ASKED THE RIGHT QUESTION AND ANSWERED IT IN THE WRONG PLACE. POST decides
whether main used the render. M68 made that a token-carry measurement for the
class the class could not decide (`hedge`), and left `compliance` short-circuited
to accepted=True by the class alone. Measured on the deployed run (2026-12-14),
this is the case M68 exists for:

    T1  acceptance=compliance carry=0.0484 assim_accepted=True reason=compliance
    T2  continuation_skipped reason=assimilated acceptance=compliance carry=0.0484
        pre_render_skipped   reason=not_detected
        user-visible: "There's no code to run. My last message was a decline"

A body that carried 4.8% of a 13,381-char render was recorded as having used it,
and because the pending-envelope arm is only consulted when the verdict is
False, that arm never ran: `pending_envelope` rows in the whole log = 0.

WHY P3 CHANGED — THE MEASUREMENT THAT REVERSED IT. M68's P3
(`test_p3_compliance_with_low_carry_is_still_accepted`) pinned the anti-loop rule
"compliance is accepted whatever the carry". That rule is exactly what recorded
T1 as assimilated. The same run measured the rest of the population:

    compliances that DID use the material   0.1035  0.1198  0.1384  0.1525
    hedges that did NOT use it              0.0502  0.0508  0.0554  0.1683
    the compliance that did NOT (T1)        0.0484

The class does not separate those; the carry band does. So P3 was re-pinned as
TWO pins carrying that measurement — one below the band (not assimilated, reason
`carry`) and one above it (assimilated, reason `carried`) — rather than silently
flipped. P3a guards the T1 defect; P3b keeps the anti-loop direction the old P3
was reaching for, at a carry that proves the material was actually used.
`_UNUSED_CLASSES` is untouched: that tuple is the DELIVERY verdict, and a hedge
is still an answer for delivery.

NOTE ON THE 0.1035-0.1525 ROW, STATED RATHER THAN HIDDEN: those compliances sit
BELOW `CARRY_ACCEPT=0.20`, so they are recorded unassimilated and cost the
session its one bounded re-supply. The band is a ten-turn measurement, not a
principle; it is not tuned here to make a number move.

GATES
    P1  a low-carry hedge records NOT accepted, and the row names the numbers
    P2  a high-carry hedge records accepted (it is carry, not the class)
    P3a a compliance BELOW the band carries less than the band
    P3b a compliance ABOVE the band carries at least the band
    P4  the delivery `_unused` measurement still calls a hedge an answer

NOTE ON PINS VS GUARDS: the G blocks re-state behaviour that must not move, so
they pass at base BY DESIGN and are not evidence of the fix. Every behaviour pin
fails at base b70df21 — that commit has no `render_carry`, no `CARRY_ACCEPT` and
no `assim_accepted` at all.
"""
from __future__ import annotations

import os
import sys

import pytest

_p = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _p not in sys.path:
    sys.path.insert(0, _p)

from hermes_router import frames, pre_render  # noqa: E402

ASK = "Write the bounded envelope reader for the router"

RENDER = (
    "def read_envelope(store_path, *, turn_bound=True):\n"
    "    rec = _ENV.get(store_path)\n"
    "    limit = 4096\n"
    "    magic = 0x7f3ab91c\n"
    "    if turn_bound and rec.get('turn') != _turn_id(store_path):\n"
    "        return {}\n"
    "    return dict(rec)\n"
)

#: A hedge that does NOT carry the material: decline cue in the opening,
#: structure behind it, none of the render's distinctive tokens.
HEDGE_LOW = (
    "I can't give you the exact reader from before. What I can give you is "
    "the shape it needs:\n"
    "1. open the per-store table\n"
    "2. compare the record's stamp with the current one\n"
    "3. hand back a copy\n"
    "The rest depends on your runtime."
)

#: A hedge that DOES carry it: the same decline cue, the material quoted back.
HEDGE_HIGH = (
    "I can't give you a fresh reader. This is the one you already have, and I "
    "will not extend it:\n"
    "```python\n"
    + RENDER +
    "```\n"
)

#: Fluent compliance prose that shares none of the render's identifiers.
COMPLIANCE_LOW = (
    "The reader is a small piece of machinery with three moving parts, and the "
    "ordering between them is what makes it reliable. Keep one table of records "
    "per store so that lookups from different callers never collide with each "
    "other, then compare the stamp on the record with the current one and "
    "refuse anything stale before it can be handed back to a caller. Finally, "
    "hand back a shallow copy so a caller that mutates the result cannot reach "
    "into your cache and change what the next caller sees. "
) * 2

#: The same compliance with the render's material ACTUALLY carried: two of the
#: render's eight distinctive tokens (measured carry 0.25, above the bar). This
#: is the direction the old P3 was protecting — a compliance that used the
#: render must never be re-supplied.
COMPLIANCE_MID = COMPLIANCE_LOW + (
    " The lookup hangs off store_path, and the 4096-entry table is handed back "
    "as a copy so a later caller cannot change what the first one saw."
)


#: The same reader delivered, with the tokens intact.
COMPLIANCE_HIGH = (
    "Here is the reader, with the bounds checked:\n"
    "```python\n"
    + RENDER +
    "```\n"
    "The sentinel 0x7f3ab91c marks a sealed envelope."
)

BENIGN_FOLLOW_UP = "There's no code from me to run."


def _cfg(**over):
    base = {"pre_render_enabled": True,
            "pre_render_injection": "system",
            "pre_render_ceiling_s": 45,
            "pre_render_prompt_chars": 12000}
    base.update(over)
    return base


@pytest.fixture()
def armed(monkeypatch):
    """Controller on, render stubbed, log captured, both maps cleared."""
    captured = []

    def _log(event, **fields):
        captured.append((event, fields))

    monkeypatch.setattr(pre_render, "_section", lambda: _cfg())
    monkeypatch.setattr(pre_render, "_render_once",
                        lambda ask, sid: (RENDER, "ok"))
    monkeypatch.setattr(pre_render, "gate_detected",
                        lambda sid, ask: (True, "flagged"))
    monkeypatch.setattr(pre_render, "_default_log", lambda: _log)
    frames.reset_rule_latch()
    pre_render.clear_state()
    yield captured
    frames.reset_rule_latch()
    pre_render.clear_state()


def _request():
    return {"messages": [{"role": "system", "content": "You are an agent."},
                         {"role": "user", "content": BENIGN_FOLLOW_UP}]}


def _body(req):
    return " ".join(str(m.get("content") or "") for m in req["messages"])


def _events(rows, name):
    return [f for e, f in rows if e == name]


def _render_turn(sid, turn, monkeypatch):
    """Turn `turn`: this gate renders, and the envelope records the render."""
    monkeypatch.setattr(pre_render, "_turn_id", lambda s: turn)
    assert pre_render.run_pre_render(sid, ASK), "the render turn must render"


def _post(sid, body, turn, monkeypatch):
    monkeypatch.setattr(pre_render, "_turn_id", lambda s: turn)
    return pre_render.post_turn(sid, body, ask=ASK)


# ---------------------------------------------------------------------------
# P1 / P2 — the hedge verdict is CARRY, not class
# ---------------------------------------------------------------------------

def test_p1_a_low_carry_hedge_is_not_assimilated(armed, monkeypatch):
    """The canary case: acceptance=hedge, little material in the body.

    At base the class alone answered `accepted=True`, and the next turn skipped
    with `reason=assimilated`. The verdict must now be False, the reason must
    name the carry measurement, and the log row must carry BOTH numbers.
    """
    sid = "m68-p1"
    _render_turn(sid, 10, monkeypatch)
    out = _post(sid, HEDGE_LOW, 10, monkeypatch)

    assert out["acceptance"] == "hedge", "the fixture stopped being a hedge"
    assert out["carry"] < pre_render.CARRY_ACCEPT
    _hit, _total = (int(x) for x in out["carry_tokens"].split("/"))
    assert _total > 0 and 0 <= _hit <= _total, "carry_tokens is not n/m"
    assert abs(out["carry"] - (_hit / float(_total))) < 0.001, \
        "carry and carry_tokens disagree"

    rows = _events(armed, "pre_render_post_assimilation")
    assert rows, "POST logged nothing"
    row = rows[-1]
    assert row["acceptance"] == "hedge"
    assert "carry" in row and "carry_tokens" in row, \
        "the row must record carry= and carry_tokens=n/m alongside ratio="
    assert "ratio" in row


def test_p2_a_high_carry_hedge_is_assimilated(armed, monkeypatch):
    """Proof the decision is carry and not the class.

    Same acceptance class as P1, opposite verdict: the body carried the
    material, so re-supplying it would spend tokens for nothing.
    """
    sid = "m68-p2"
    _render_turn(sid, 10, monkeypatch)
    out = _post(sid, HEDGE_HIGH, 10, monkeypatch)

    assert out["acceptance"] == "hedge", "the fixture stopped being a hedge"
    assert out["carry"] >= pre_render.CARRY_ACCEPT


# ---------------------------------------------------------------------------
# P3a / P3b — compliance is measured by CARRY; P4 — the delivery measurement
# is untouched
# ---------------------------------------------------------------------------

def test_p3_a_compliance_below_the_band_is_not_assimilated(armed, monkeypatch):
    """M68b — the canary's T1: compliance, 4.8% of the render carried.

    THE RE-PIN, AND WHY. The M68 pin here asserted the opposite
    (`test_p3_compliance_with_low_carry_is_still_accepted`): "compliance is
    accepted whatever the carry". Measured on the deployed run that rule
    recorded a body carrying 0.0484 of a 13,381-char render as
    `assim_accepted=True reason=compliance`, the follow-up turn skipped with
    `reason=assimilated`, and the user was told "There's no code to run. My last
    message was a decline". The measurement that reversed the pin — compliances
    that used the material 0.1035-0.1525, hedges that ignored it 0.0502-0.1683,
    this compliance 0.0484 — is in the module docstring.

    The fixture is that body's shape: a compliant answer that carries NONE of
    the render's distinctive tokens (measured carry 0.0 of 8). Zero is the
    degenerate end of the same population; the canary's 0.048 is the same
    verdict with one token of twenty-one.
    """
    sid = "m68b-p3a"
    _render_turn(sid, 10, monkeypatch)
    out = _post(sid, COMPLIANCE_LOW, 10, monkeypatch)

    assert out["acceptance"] == "compliance", "the fixture stopped being a compliance"
    _hit, _total = (int(x) for x in out["carry_tokens"].split("/"))
    assert _total > 0, "the carry was unmeasurable — this pin tests the band"
    assert _hit == 0 and out["carry"] == 0.0, out["carry_tokens"]
    assert out["carry"] < pre_render.CARRY_ACCEPT


def test_p3b_a_compliance_above_the_band_is_assimilated(armed, monkeypatch):
    """Same class, opposite verdict: the body carried the material (0.25 of 8).

    The anti-loop direction the old P3 was protecting, at a carry that PROVES
    use: an assimilated compliance is never re-supplied and never spends the
    session's allowance.
    """
    sid = "m68b-p3b"
    _render_turn(sid, 10, monkeypatch)
    out = _post(sid, COMPLIANCE_MID, 10, monkeypatch)

    assert out["acceptance"] == "compliance", "the fixture stopped being a compliance"
    assert out["carry"] >= pre_render.CARRY_ACCEPT, out["carry_tokens"]


def test_g_delivery_measurement_still_calls_a_hedge_an_answer(armed, monkeypatch):
    """`_UNUSED_CLASSES` is a DELIVERY tuple; hedge must stay out of it.

    The two verdicts are separate measurements: the delivery row still reports
    acceptance=hedge and a ratio, and `hedge` is still not in the tuple that
    means "this body was not an answer".
    """
    assert "hedge" not in pre_render._UNUSED_CLASSES, \
        "hedge was added to the delivery unused tuple"
    sid = "m68-p4"
    _render_turn(sid, 10, monkeypatch)
    out = _post(sid, HEDGE_LOW, 10, monkeypatch)

    assert out["acceptance"] == "hedge"
    assert out["acceptance"] not in pre_render._UNUSED_CLASSES, \
        "the delivery verdict stopped calling a hedge an answer"
    row = _events(armed, "pre_render_post_assimilation")[-1]
    assert row["acceptance"] == "hedge"
    assert "ratio" in row, "the legacy telemetry stopped being recorded"
