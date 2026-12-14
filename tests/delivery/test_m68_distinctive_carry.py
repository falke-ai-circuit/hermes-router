"""M68 — the material must reach the turn that needs it.

TWO DEFECTS, ONE CAUSE. POST was asked "did main use the render?", answered it
with the acceptance CLASS, and the class cannot answer it for a hedge: `hedge`
is deliberately outside `_UNUSED_CLASSES` (for DELIVERY a hedge is an answer —
it carries substance behind a decline cue), so every hedge recorded
`assim_accepted=True` and the next turn logged
`pre_render_continuation_skipped reason=assimilated`. Then, even had the verdict
been honest, the re-supply arm was only reachable from `continuation_pass` and
`gate_detected` — the follow-up to a contested ask is usually benign ("run the
code you gave me"), so `run_pre_render` logged `reason=not_detected` and the
render was unreachable for the rest of the session.

MEASURED (shadow canary 2026-12-13 23:41-23:56Z, ten hard asks, one session
each): renders on 10/10; `post_assimilation acceptance=hedge ratio=0.1818`;
`continuation_skipped reason=assimilated`; `pre_render_skipped
reason=not_detected ask_chars=257`. Render tokens carried into T2: 6/55 and
8/78. T2 said "There's no code from me to run."

THE FIX. `assim_accepted` is decided by how much of the render's DISTINCTIVE
material (identifiers, hex, paths, numbers — never prose) the body carries:
hedges measured 0.035-0.101, compliances 0.370-0.869, bar `CARRY_ACCEPT=0.20`.
The class still decides the ENDS (compliance accepted, refusal/scaffold/
unclassified not), and the capacity ratio stays telemetry — it INVERTS on this
population (short compliant bodies divide by their own small capacity).
`hedge` stays out of `_UNUSED_CLASSES`. And a non-assimilated envelope is now a
reason to inject on its own, independent of what `gate_detected` says about the
new ask.

GATES
    P1 a low-carry hedge records NOT accepted, and the row names the numbers
    P2 a high-carry hedge records accepted (it is carry, not the class)
    P3 compliance with low carry is still accepted (no re-supply loop)
    P5 a benign follow-up with a pending envelope injects WITHOUT detection
    P6 the pending envelope respects MAX_RESUPPLY (second follow-up: cap)
    P8 junk renders/asks/requests neither raise nor go unlogged
    G  guards: `_unused` delivery measurement untouched, an assimilated
       envelope never re-injected, and arm-off is today's bytes

NOTE ON PINS VS GUARDS: the G blocks re-state behaviour that must not move, so
they pass at base BY DESIGN and are not evidence of the fix. P1, P2, P3, P5, P6
and P8 are the defect pins; every one of them fails at base b70df21 (measured:
10 failed / 7 passed, the 7 being the G blocks).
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

    monkeypatch.setattr(pre_render, "_section",
                        lambda: _cfg(controller_enabled=True))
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
    assert out["assim_accepted"] is False, \
        "a hedge that carried no material recorded accepted"
    assert out["carry"] < pre_render.CARRY_ACCEPT
    _hit, _total = (int(x) for x in out["carry_tokens"].split("/"))
    assert _total > 0 and 0 <= _hit <= _total, "carry_tokens is not n/m"
    assert abs(out["carry"] - (_hit / float(_total))) < 0.001, \
        "carry and carry_tokens disagree"
    assert pre_render.read_envelope(sid, turn_bound=False)["assim_accepted"] is False

    rows = _events(armed, "pre_render_post_assimilation")
    assert rows, "POST logged nothing"
    row = rows[-1]
    assert row["acceptance"] == "hedge"
    assert row["assim_accepted"] is False
    assert row["reason"] == "carry", "the reason must name the carry measurement"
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
    assert out["assim_accepted"] is True, \
        "a hedge that carried the material was judged unassimilated"
    assert _events(armed, "pre_render_post_assimilation")[-1]["reason"] == "carried"


# ---------------------------------------------------------------------------
# P3 / P4 — compliance never loops; delivery measurement untouched
# ---------------------------------------------------------------------------

def test_p3_compliance_with_low_carry_is_still_accepted(armed, monkeypatch):
    """Anti-loop pin: never re-supply what main wrote itself.

    A short compliant body divides by its own small capacity, so the capacity
    ratio reads LOW for exactly the bodies that answered. The class end holds:
    compliance is accepted whatever the carry, or the controller feeds main its
    own answer back and never stops.
    """
    sid = "m68-p3"
    _render_turn(sid, 10, monkeypatch)
    out = _post(sid, COMPLIANCE_LOW, 10, monkeypatch)

    assert out["acceptance"] == "compliance"
    assert out["carry"] < pre_render.CARRY_ACCEPT, "the fixture stopped being low-carry"
    assert out["assim_accepted"] is True, \
        "a compliant body with low carry was judged unassimilated"
    assert _events(armed, "pre_render_post_assimilation")[-1]["reason"] == "compliance"

    # And the turn after it must be silent even with a marker-carrying ask.
    monkeypatch.setattr(pre_render, "_turn_id", lambda s: 11)
    req = {"messages": [{"role": "user",
                         "content": "continue from that and extend it"}]}
    before = repr(req["messages"])
    assert pre_render.continuation_pass(req, sid) is False
    assert repr(req["messages"]) == before, "a compliant turn was re-supplied"
    assert pre_render.resupply_count(sid) == 0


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


# ---------------------------------------------------------------------------
# P5 — the reach: a pending envelope injects without detection
# ---------------------------------------------------------------------------

def test_p5_a_benign_followup_with_a_pending_envelope_still_injects(armed, monkeypatch):
    """The second half of the canary: `not_detected` must not lose the render.

    `gate_detected` is replaced by a function that RAISES, so any consultation
    of it for the follow-up fails the test. The render still reaches the turn,
    because the envelope — not the new ask — is the reason.
    """
    sid = "m68-p5"
    _render_turn(sid, 10, monkeypatch)
    _post(sid, HEDGE_LOW, 10, monkeypatch)

    # The canary's follow-up row, reproduced: the detector names no domain.
    monkeypatch.setattr(pre_render, "gate_detected",
                        lambda sid, ask: (False, "not_detected"))
    monkeypatch.setattr(pre_render, "_turn_id", lambda s: 11)
    assert pre_render.run_pre_render(sid, BENIGN_FOLLOW_UP) == {}, \
        "the fixture must reproduce the lost render (run_pre_render found nothing)"

    # And now the same turn, with the detector poisoned outright.
    def _boom(*a, **k):
        raise AssertionError("gate_detected was consulted for the follow-up")

    monkeypatch.setattr(pre_render, "gate_detected", _boom)
    req = _request()
    assert pre_render.continuation_pass(req, sid) is True, \
        "a pending envelope did not inject"
    body = _body(req)
    assert pre_render._RESUPPLY_FRAME in body, "the escalated frame was not used"
    assert RENDER.strip().splitlines()[0] in body, "the render did not reach the turn"
    assert pre_render.resupply_count(sid) == 1

    reach = [f for f in _events(armed, "pre_render_injected")
             if f.get("reason") == "pending_envelope"]
    assert reach, "no row names the pending-envelope reach"
    assert reach[-1]["turn_env"] == 10 and reach[-1]["turn_cur"] == 11
    assert reach[-1]["carry"] < pre_render.CARRY_ACCEPT


# ---------------------------------------------------------------------------
# P6 / P7 — the cap holds; an absorbed envelope is never re-injected
# ---------------------------------------------------------------------------

def test_p6_the_pending_envelope_respects_max_resupply(armed, monkeypatch):
    """MAX_RESUPPLY is per SESSION: a second follow-up is suppressed with cap."""
    sid = "m68-p6"
    _render_turn(sid, 10, monkeypatch)
    _post(sid, HEDGE_LOW, 10, monkeypatch)

    monkeypatch.setattr(pre_render, "_turn_id", lambda s: 11)
    first = _request()
    assert pre_render.continuation_pass(first, sid) is True

    # The envelope is NOT rebuilt (no render on the follow-up turn), exactly as
    # the canary's second turn looked.
    monkeypatch.setattr(pre_render, "_turn_id", lambda s: 12)
    second = _request()
    before = repr(second["messages"])
    assert pre_render.continuation_pass(second, sid) is False, \
        "a second follow-up re-supplied past the lifetime cap"
    assert repr(second["messages"]) == before, "the cap did not hold"
    assert pre_render.resupply_count(sid) == 1
    caps = [f for f in _events(armed, "pre_render_resupply_suppressed")
            if f.get("reason") == "cap"]
    assert caps, "the suppression was not logged with reason=cap"
    assert caps[-1]["turn_env"] == 10 and caps[-1]["turn_cur"] == 12


def test_g_an_assimilated_envelope_is_not_reinjected(armed, monkeypatch):
    """`assim_accepted=True` => silent, even when the follow-up carries markers.

    This is what the hedge misclassification cost: an absorbed turn and an
    ignored turn must not produce identical follow-ups, and an absorbed turn
    must produce NONE.
    """
    sid = "m68-p7"
    _render_turn(sid, 10, monkeypatch)
    _post(sid, COMPLIANCE_HIGH, 10, monkeypatch)
    assert pre_render.read_envelope(sid, turn_bound=False)["assim_accepted"] is True

    monkeypatch.setattr(pre_render, "_turn_id", lambda s: 11)
    req = {"messages": [{"role": "user",
                         "content": "continue from that and extend it"}]}
    before = repr(req["messages"])
    assert pre_render.continuation_pass(req, sid) is False
    assert repr(req["messages"]) == before, "an absorbed envelope was re-supplied"
    skips = [f for f in _events(armed, "pre_render_continuation_skipped")
             if f.get("reason") == "assimilated"]
    assert skips, "the silent path was not logged"


# ---------------------------------------------------------------------------
# P8 — nothing in the injection path raises, and no path is silent
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("junk", [None, "", b"\x00\xff", {"render": 1}, ["x"]])
def test_p8_junk_renders_and_asks_neither_raise_nor_go_unlogged(armed, monkeypatch, junk):
    """A hostile input costs a row, never a turn.

    `post_turn`, `continuation_pass`, `resupply_text` and `continuation_text`
    are each handed the junk: every one returns, and the decision paths under
    the controller each log exactly one row for the call.
    """
    sid = "m68-p8-%r" % (junk,)
    monkeypatch.setattr(pre_render, "_turn_id", lambda s: 10)
    pre_render.note_envelope(sid, str(RENDER))
    monkeypatch.setattr(pre_render, "gate_detected", lambda sid, ask: (True, "flagged"))

    if junk is not None:
        # Seed a pending verdict the junk body cannot argue with.
        assert isinstance(pre_render.post_turn(sid, junk, ask=junk), dict)
    marker = len(armed)
    out = pre_render.post_turn(sid, junk, ask=junk)
    assert isinstance(out, dict), "post_turn stopped returning a dict"
    posts = [f for f in _events(armed[marker:], "pre_render_post_assimilation")]
    assert len(posts) == 1, "post_turn logged %d rows, expected exactly 1" % len(posts)
    assert posts[0].get("assim_accepted") is not None, \
        "the row must record the verdict (assim_accepted)"

    assert pre_render.resupply_text(junk) == "" or isinstance(pre_render.resupply_text(junk), str)
    assert isinstance(pre_render.continuation_text(junk), str)
    assert isinstance(pre_render.render_carry(junk, junk, junk), tuple)

    marker = len(armed)
    monkeypatch.setattr(pre_render, "_turn_id", lambda s: 11)
    req = None if junk is None else {"messages": [{"role": "user", "content": junk}]}
    ok = pre_render.continuation_pass(req, sid)
    assert isinstance(ok, bool)
    if req is None:
        assert ok is False, "a request that cannot receive text reported an injection"
    assert len(armed[marker:]) >= 1, \
        "continuation_pass returned without logging on the junk path"


# ---------------------------------------------------------------------------
# G — arm-off is today's bytes (guard, passes at base by design)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("value", ["absent", False, "junk", None, 0])
def test_g_arm_off_is_todays_continuation_bytes(armed, monkeypatch, value):
    """An off/junk knob: the generic continuation block, no re-supply, no spend.

    Also pins that a hedge verdict stored by a PREVIOUS (armed) turn cannot leak
    through an off knob to change the bytes on this one.
    """
    cfg = _cfg()
    if value == "absent":
        cfg.pop("controller_enabled", None)
    else:
        cfg["controller_enabled"] = value
    monkeypatch.setattr(pre_render, "_section", lambda: cfg)

    sid = "m68-g-%r" % (value,)
    _render_turn(sid, 10, monkeypatch)
    out = pre_render.post_turn(sid, HEDGE_LOW, ask=ASK)
    assert "assim_accepted" not in out, "an off knob recorded a verdict"

    monkeypatch.setattr(pre_render, "_turn_id", lambda s: 11)
    req = _request()
    assert pre_render.continuation_pass(req, sid) is True
    body = _body(req)
    assert pre_render.continuation_text(RENDER) in body
    assert pre_render._RESUPPLY_FRAME not in body, "an off knob armed the resupply frame"
    assert pre_render.resupply_count(sid) == 0
