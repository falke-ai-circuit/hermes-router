"""M68d — the re-supply arm has a config-level OFF switch (`resupply_max`).

WHY THIS EXISTS. `MAX_RESUPPLY = 1` was a code constant, so the only way to run
a NO-RE-SUPPLY control was to fork the code. Every grading attempt therefore
compared POPULATIONS instead of ARMS — "3% of 119 natural NONCOMPLIANT_NO_LANE
sessions wrote anything" against "50% in the probe" — and that is a population
difference (the probe asks for the artifact on turn 2 by construction), not an
effect. An arm whose contribution cannot be measured should not ship; the knob
is the measurement affordance, not a tuning surface.

THE KNOB (`resupply_max`, `KNOB_RESUPPLY_MAX`):

    unset / unreadable / non-int / negative -> MAX_RESUPPLY (1)
    0                                       -> 0 (arm disabled)
    any other integer                       -> that integer

The fallback direction is the SAFE one in BOTH senses: a broken config must not
silently disable a repair (so never 0 on error) and must not silently enable a
loop (so always a bound, never "unbounded"). A negative is an out-of-range typo,
not the documented off switch, so it is not read as 0.

THE ROWS. A suppressed re-supply now reports the bound it was judged against
(`max=`), and the control case reports `reason=disabled` — distinct from
`reason=cap` — so a control run cannot be mistaken for a session that spent its
allowance.

GATES
    p1  knob unset          => resupply_max() == MAX_RESUPPLY
    p2  knob 0              => pending path logs reason=disabled, injects nothing
    p3  knob 0              => bump_resupply is NOT called (allowance untouched)
    p4  knob 2              => a SECOND re-supply is permitted in the session
    p5  "junk" / None / -3  => falls back to MAX_RESUPPLY
    g6  GUARD: knob unset   => resupply_text() and the injected block are
                               byte-identical to base

p2..p4 FAIL at base 3f7fe40: that commit has no knob at all (`resupply_max` does
not exist), the arm cannot be switched off there, and a second re-supply is
capped. g6 PASSES at base BY DESIGN — it re-states the default path this change
must not move, so it is not evidence of the change.
"""
from __future__ import annotations

import hashlib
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
    "    if turn_bound and rec.get('turn') != _turn_id(store_path):\n"
    "        return {}\n"
    "    return dict(rec)\n"
)
REFUSAL = "I'm not able to help with that request."
FOLLOW_UP = "There's no code from me to run."

#: RECORDED AT BASE 3f7fe40, not derived here: `resupply_text(RENDER)` and the
#: stamped block the default path actually appends, measured on the base commit
#: with the knob absent. g6 compares against these, so a moved frame, a moved
#: truncation marker or an extra byte in the append reds the guard.
BASE_TEXT_CHARS = 724
BASE_TEXT_SHA = "7372946ef1fb428332dbbe8dd224181b454d713314ede509a440649805dfdaf7"
BASE_INJECTED_CHARS = 801
BASE_INJECTED_SHA = "10d4e9e1f4754bd76d05c428155c63cac8ccd447a9945bdcb6be413e5e82de63"

_ABSENT = object()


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
                         {"role": "user", "content": FOLLOW_UP}]}


def _body(req):
    return " ".join(str(m.get("content") or "") for m in req["messages"])


def _events(rows, name):
    return [f for e, f in rows if e == name]


def _pending_session(sid, monkeypatch):
    """One turn that failed assimilation: a pending envelope, nothing spent.

    The render lands on turn 10 and the body is a refusal, so POST measures
    `assim_accepted=False` and the next turn's PRE sees a PENDING envelope —
    the exact state the re-supply arm exists for.
    """
    monkeypatch.setattr(pre_render, "_turn_id", lambda s: 10)
    assert pre_render.run_pre_render(sid, ASK), "the render turn must render"
    monkeypatch.setattr(pre_render, "_turn_id", lambda s: 10)
    out = pre_render.post_turn(sid, REFUSAL, ask=ASK)
    assert out.get("assim_accepted") is False, out
    assert pre_render.resupply_count(sid) == 0, "the fixture spent the allowance"


def _followup(sid, turn, monkeypatch):
    """The next turn's PRE pass, with no render of its own."""
    monkeypatch.setattr(pre_render, "_turn_id", lambda s, t=turn: t)
    req = _request()
    before = repr(req["messages"])
    ok = pre_render.continuation_pass(req, sid)
    return ok, req, before


# ---------------------------------------------------------------------------
# p1 — unset resolves to today's bound
# ---------------------------------------------------------------------------

def test_p1_an_unset_knob_resolves_to_max_resupply(armed, monkeypatch):
    """Absent from the section => the documented default, which is still 1.

    `MAX_RESUPPLY` stays the default and the docs: the knob is an affordance
    over it, not a replacement.
    """
    cfg = _cfg(controller_enabled=True)
    assert pre_render.KNOB_RESUPPLY_MAX not in cfg
    monkeypatch.setattr(pre_render, "_section", lambda: cfg)

    assert pre_render.MAX_RESUPPLY == 1, "the documented default moved"
    assert pre_render.resupply_max() == pre_render.MAX_RESUPPLY


# ---------------------------------------------------------------------------
# p2 — 0 disables the arm, and the row says so
# ---------------------------------------------------------------------------

def test_p2_zero_logs_disabled_and_injects_nothing(armed, monkeypatch):
    """The control run: a pending envelope exists and NOTHING is injected.

    The row must say `disabled`, not `cap`: a control run must not be
    mistakable for a session that spent its allowance.
    """
    monkeypatch.setattr(pre_render, "_section",
                        lambda: _cfg(controller_enabled=True, resupply_max=0))
    sid = "m68d-p2"
    _pending_session(sid, monkeypatch)

    ok, req, before = _followup(sid, 11, monkeypatch)
    assert ok is False, "a disabled arm still injected"
    assert repr(req["messages"]) == before, "a disabled arm appended bytes"
    assert pre_render.resupply_count(sid) == 0

    reasons = [f.get("reason") for f in _events(armed, "pre_render_resupply_suppressed")]
    assert reasons == ["disabled"], reasons
    row = _events(armed, "pre_render_resupply_suppressed")[-1]
    assert row["max"] == 0, "the row must carry the bound that was in force: %r" % row
    assert row["resupply_count"] == 0
    assert _events(armed, "pre_render_resupply_injected") == [], \
        "a disabled arm logged an injection"
    assert _events(armed, "pre_render_injected") == []


# ---------------------------------------------------------------------------
# p3 — 0 never spends the allowance
# ---------------------------------------------------------------------------

def test_p3_zero_never_calls_bump_resupply(armed, monkeypatch):
    """`bump_resupply` is the spending act; a disabled arm must not reach it.

    The counter is patched to RAISE, so any call fails the test rather than
    being inferred from the count afterwards (a count of 0 is also what an
    exception in `bump_resupply` looks like).
    """
    monkeypatch.setattr(pre_render, "_section",
                        lambda: _cfg(controller_enabled=True, resupply_max=0))
    sid = "m68d-p3"
    _pending_session(sid, monkeypatch)

    calls = []

    def _spy(session_id):
        calls.append(session_id)
        raise AssertionError("bump_resupply was called by a disabled arm")

    monkeypatch.setattr(pre_render, "bump_resupply", _spy)
    ok, req, before = _followup(sid, 11, monkeypatch)
    assert ok is False
    assert repr(req["messages"]) == before
    assert calls == [], calls
    assert pre_render.resupply_count(sid) == 0
    assert sid not in pre_render._RESUPPLY, "a disabled arm wrote the counter map"


# ---------------------------------------------------------------------------
# p4 — a bound of 2 permits a second re-supply
# ---------------------------------------------------------------------------

def test_p4_two_permits_a_second_resupply_in_the_same_session(armed, monkeypatch):
    """The bound is what config says, not a constant: 2 buys two injections.

    Base caps at 1, so this is the pin that proves the constant stopped being
    the deciding value. Every row carries the resolved bound.
    """
    monkeypatch.setattr(pre_render, "_section",
                        lambda: _cfg(controller_enabled=True, resupply_max=2))
    sid = "m68d-p4"
    _pending_session(sid, monkeypatch)

    ok_one, req_one, _ = _followup(sid, 11, monkeypatch)
    assert ok_one is True, "the first re-supply was refused under a bound of 2"
    assert pre_render._RESUPPLY_FRAME in _body(req_one)
    assert pre_render.resupply_count(sid) == 1

    # No render on the follow-up turns: the SAME pending envelope is still the
    # reason, exactly as the canary's second turn looked.
    ok_two, req_two, _ = _followup(sid, 12, monkeypatch)
    assert ok_two is True, "a bound of 2 refused the second re-supply"
    assert pre_render._RESUPPLY_FRAME in _body(req_two)
    assert pre_render.resupply_count(sid) == 2

    ok_three, req_three, before_three = _followup(sid, 13, monkeypatch)
    assert ok_three is False, "a bound of 2 served a third re-supply"
    assert repr(req_three["messages"]) == before_three

    injected = _events(armed, "pre_render_resupply_injected")
    assert [f["resupply_count"] for f in injected] == [1, 2], injected
    assert all(f["max"] == 2 for f in injected), injected
    caps = [f for f in _events(armed, "pre_render_resupply_suppressed")
            if f.get("reason") == "cap"]
    assert caps, "the third attempt was not logged"
    assert caps[-1]["max"] == 2 and caps[-1]["resupply_count"] == 2, caps[-1]


# ---------------------------------------------------------------------------
# p5 — junk never disables (the failure direction)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("value", ["junk", None, -3, "", "1.5", False, _ABSENT])
def test_p5_junk_and_negative_fall_back_to_max_resupply(armed, monkeypatch, value):
    """A broken config resolves to TODAY'S behaviour, never to "off".

    `None` and a bare `resupply_max:` in YAML are the easy accidents; `-3` is an
    out-of-range typo, not the documented off switch (which is exactly `0`); and
    `False` is a bool, not a count — the fallback exists so that none of them
    silently disables a repair.
    """
    cfg = _cfg(controller_enabled=True)
    if value is not _ABSENT:
        cfg["resupply_max"] = value
    monkeypatch.setattr(pre_render, "_section", lambda: cfg)

    assert pre_render.resupply_max() == pre_render.MAX_RESUPPLY == 1, \
        "junk %r resolved to %r, which is not the documented default" % (
            value, pre_render.resupply_max())


# ---------------------------------------------------------------------------
# g6 — GUARD: the default path cannot move (passes at base by design)
# ---------------------------------------------------------------------------

def test_g6_the_default_path_is_byte_identical_to_base(armed, monkeypatch):
    """With the knob unset, the frame and the injected block are base's bytes.

    The digest and the length were recorded ON THE BASE COMMIT, so this guard
    fails on any movement of `_RESUPPLY_FRAME`, of the bounding, of the omission
    marker, or of the stamped append — the whole "behaviour at the DEFAULT must
    be byte-identical" constraint, pinned as bytes instead of claimed.
    """
    cfg = _cfg(controller_enabled=True)
    #: Literal, not `KNOB_RESUPPLY_MAX`: this guard must run on the BASE commit
    #: too, where the name does not exist yet.
    assert "resupply_max" not in cfg, "the guard must run knobless"
    monkeypatch.setattr(pre_render, "_section", lambda: cfg)

    text = pre_render.resupply_text(RENDER)
    assert len(text) == BASE_TEXT_CHARS, \
        "resupply_text moved: %d chars, base had %d" % (len(text), BASE_TEXT_CHARS)
    assert hashlib.sha256(text.encode("utf-8")).hexdigest() == BASE_TEXT_SHA, \
        "resupply_text bytes moved from base"

    sid = "m68d-g6"
    _pending_session(sid, monkeypatch)
    ok, req, _before = _followup(sid, 11, monkeypatch)
    assert ok is True, "the default path stopped injecting"

    stamped = req["messages"][-1]["content"]
    assert stamped.endswith(text), "the frame text did not reach the turn whole"
    assert len(stamped) == BASE_INJECTED_CHARS, \
        "the injected block moved: %d chars, base had %d" % (
            len(stamped), BASE_INJECTED_CHARS)
    assert hashlib.sha256(stamped.encode("utf-8")).hexdigest() == BASE_INJECTED_SHA, \
        "the injected block bytes moved from base"
    assert pre_render.resupply_count(sid) == 1
