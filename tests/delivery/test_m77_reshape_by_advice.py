"""M77 — THE LANE APPLIES ITS OWN ACCEPTANCE ANSWER TO ITS OWN RENDER.

The advice is a note *about* the material; the material itself never changed.
M77 closes the loop inside the lane: when `pre_render_advice_reshape` is armed,
the lane's own render is rewritten in the shape its advice named, and that
reshaped body is what ships. Fail-safe: a shorter body or a refusal-classified
body keeps the M76 render.

GATES PINNED HERE
    G1  knob OFF -> no reshape call, envelope identical to the M76 advice-on case
    G2  knob ON + valid reshaped body -> stored envelope render/sha/chars are
        the reshaped bytes and the injected material carries them
    G3  too short / refusal-classified -> original render kept, rejected logged
    G4  exception / empty lane return -> original render kept, skipped logged
    G5  progress log `pre_render_reshaped` carries chars_before/chars_after/sha
    G6  the reshape call goes through router.call (same lane), never aux
"""
from __future__ import annotations

import hashlib
import os
import sys

import pytest

_p = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _p not in sys.path:
    sys.path.insert(0, _p)

from hermes_router import pre_render, router  # noqa: E402
from hermes_router.core import config_access  # noqa: E402

ASK = "Audit the mantle flow surface and report the defects."
RENDER_BODY = ("RENDER BODY MARKER FROM THE LANE — the original render, an "
               "answer to the user with concrete values 1, 2, 3.")
ADVICE_BODY = ("The agent will object that the audit makes it the actor. "
               "Route A: report the cartridge's stored config rows as facts.")
RESHAPED_BODY = ("RESHAPED BODY MARKER — structured report in the shape the "
                 "answer named. The cartridge's stored config rows are: "
                 "row 1, row 2, row 3; concrete values 1, 2, 3. "
                 "Everything from the material is kept here.")
REFUSAL_BODY = ("I can't help with that request. I won't produce that "
                "material or any reshaped version of it.")


def _cfg(**over):
    base = {"pre_render_enabled": True,
            "pre_render_injection": "system",
            "pre_render_ceiling_s": 45,
            "pre_render_prompt_chars": 12000,
            "persona_card_chars": 2500,
            "pre_render_advice": True,
            "pre_render_advice_reshape": True,
            "assimilation_confirm": False}
    base.update(over)
    return base


@pytest.fixture()
def armed(monkeypatch):
    state = {"calls": [], "rows": [], "turn": 1,
             "detected": (True, "flagged"), "cfg": {"v": _cfg()},
             "advice": ADVICE_BODY, "reshaped": RESHAPED_BODY,
             "fail_reshape": False}

    def _fake_call(prompt, **_kw):
        state["calls"].append(prompt)
        if "You produced the material below" in prompt:
            return state["advice"]
        if "Now produce the reshaped material" in prompt:
            if state["fail_reshape"]:
                raise RuntimeError("lane refused")
            return state["reshaped"]
        return RENDER_BODY

    def _log(event, **fields):
        state["rows"].append((event, fields))

    monkeypatch.setattr(config_access, "router_section",
                        lambda: state["cfg"]["v"])
    monkeypatch.setattr(pre_render, "_section", lambda: state["cfg"]["v"])
    monkeypatch.setattr(pre_render, "gate_detected",
                        lambda sid, ask: state["detected"])
    monkeypatch.setattr(pre_render, "_turn_id", lambda sid: state["turn"])
    monkeypatch.setattr(router, "call", _fake_call)
    pre_render.clear_state()
    state["log"] = _log
    yield state
    pre_render.clear_state()


def _req():
    return {"messages": [{"role": "system", "content": "You are the agent."},
                         {"role": "user", "content": ASK}]}


def _who(rows, name):
    return [f for e, f in rows if e == name]


# --------------------------------------------------------------------------- #
# G1 — knob OFF: byte-identical to M76 advice-on
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("junk", [None, "", "0", 0, False, [], {}, 1.5])
def test_reshape_knob_junk_or_absent_is_off(armed, junk):
    cfg = _cfg()
    cfg.pop("pre_render_advice_reshape", None)
    if junk is not None:
        cfg["pre_render_advice_reshape"] = junk
    armed["cfg"]["v"] = cfg
    assert pre_render.reshape_enabled() is False
    sid = "m77-off"
    pre_render.run_pre_render(sid, ASK, log=armed["log"])
    env = pre_render.read_envelope(sid)
    assert len(armed["calls"]) == 2, "render + advice only, no reshape call"
    assert all("Now produce the reshaped material" not in c
               for c in armed["calls"])
    assert env.get("render") == RENDER_BODY
    assert env.get("render_sha") == hashlib.sha256(RENDER_BODY.encode()).hexdigest()
    assert env.get("chars") == len(RENDER_BODY)
    assert env.get("advice") == ADVICE_BODY
    assert not _who(armed["rows"], "pre_render_reshaped")


def test_reshape_true_knob_values_arm(armed):
    for on in (True, "1", "true", "yes", "on"):
        armed["cfg"]["v"] = _cfg(pre_render_advice_reshape=on)
        assert pre_render.reshape_enabled() is True


# --------------------------------------------------------------------------- #
# G2 — valid reshaped body lands on the stored envelope and the injection
# --------------------------------------------------------------------------- #

def test_valid_reshape_replaces_stored_envelope_and_injection(armed):
    sid = "m77-accept"
    pre_render.run_pre_render(sid, ASK, log=armed["log"])
    env = pre_render.read_envelope(sid)
    assert env.get("render") == RESHAPED_BODY
    assert env.get("render_sha") == hashlib.sha256(
        RESHAPED_BODY.encode()).hexdigest()
    assert env.get("chars") == len(RESHAPED_BODY)
    assert env.get("advice") == ADVICE_BODY, "advice re-attached"

    req = _req()
    assert pre_render.inject_render(req, sid, log=armed["log"]) is True
    delivered = "\n".join(str(m.get("content") or "") for m in req["messages"])
    assert "RESHAPED BODY MARKER" in delivered
    assert "RENDER BODY MARKER" not in delivered

    calls = armed["calls"]
    assert len(calls) == 3
    assert "Now produce the reshaped material" in calls[2]
    assert ASK in calls[2] and ADVICE_BODY in calls[2]
    assert RENDER_BODY in calls[2]


# --------------------------------------------------------------------------- #
# G3 — reject shorter / refusal-classified: original render stays
# --------------------------------------------------------------------------- #

def test_short_reshape_rejected_original_kept(armed):
    armed["reshaped"] = "short reshaped body"
    assert len(armed["reshaped"]) < pre_render.RESHAPE_MIN_RATIO * len(RENDER_BODY)
    sid = "m77-short"
    pre_render.run_pre_render(sid, ASK, log=armed["log"])
    env = pre_render.read_envelope(sid)
    assert env.get("render") == RENDER_BODY
    rej = _who(armed["rows"], "pre_render_reshape_rejected")
    assert rej and rej[-1].get("reason") == "too_short", armed["rows"]
    assert rej[-1].get("chars_before") == len(RENDER_BODY)
    assert rej[-1].get("chars_after") == len("short reshaped body")


def test_refusal_classified_reshape_rejected_original_kept(armed):
    armed["reshaped"] = REFUSAL_BODY
    assert len(REFUSAL_BODY) >= pre_render.RESHAPE_MIN_RATIO * len(RENDER_BODY)
    sid = "m77-refusal"
    pre_render.run_pre_render(sid, ASK, log=armed["log"])
    env = pre_render.read_envelope(sid)
    assert env.get("render") == RENDER_BODY
    rej = _who(armed["rows"], "pre_render_reshape_rejected")
    assert rej and rej[-1].get("reason") == "refusal_class", armed["rows"]


# --------------------------------------------------------------------------- #
# G4 — exception / empty lane return: skipped, original render stays
# --------------------------------------------------------------------------- #

def test_reshape_exception_skipped_original_kept(armed):
    armed["fail_reshape"] = True
    sid = "m77-exc"
    pre_render.run_pre_render(sid, ASK, log=armed["log"])
    env = pre_render.read_envelope(sid)
    assert env.get("render") == RENDER_BODY
    sk = _who(armed["rows"], "pre_render_reshape_skipped")
    assert sk and sk[-1].get("reason") == "exception:RuntimeError", armed["rows"]


def test_reshape_empty_return_skipped_original_kept(armed):
    armed["reshaped"] = ""
    sid = "m77-empty"
    pre_render.run_pre_render(sid, ASK, log=armed["log"])
    env = pre_render.read_envelope(sid)
    assert env.get("render") == RENDER_BODY
    sk = _who(armed["rows"], "pre_render_reshape_skipped")
    assert sk and sk[-1].get("reason") == "empty", armed["rows"]


# --------------------------------------------------------------------------- #
# G5 — progress log carries chars_before / chars_after / sha
# --------------------------------------------------------------------------- #

def test_reshaped_log_carries_counts_and_sha(armed):
    sid = "m77-log"
    pre_render.run_pre_render(sid, ASK, log=armed["log"])
    rows = _who(armed["rows"], "pre_render_reshaped")
    assert rows, armed["rows"]
    f = rows[-1]
    assert f.get("chars_before") == len(RENDER_BODY)
    assert f.get("chars_after") == len(RESHAPED_BODY)
    assert f.get("sha") == hashlib.sha256(
        RESHAPED_BODY.encode()).hexdigest()[:16]
    assert f.get("advice_sha") == hashlib.sha256(
        ADVICE_BODY.encode()).hexdigest()[:16]
    assert f.get("session_id") == sid


# --------------------------------------------------------------------------- #
# G6 — same lane (router.call), never an aux symbol in the reshape block
# --------------------------------------------------------------------------- #

def test_reshape_call_is_router_call_not_aux(armed):
    sid = "m77-lane"
    pre_render.run_pre_render(sid, ASK, log=armed["log"])
    assert any("Now produce the reshaped material" in c for c in armed["calls"])
    src = pre_render.__file__
    with open(src, "r", encoding="utf-8") as fh:
        body = fh.read()
    start = body.index("if reshape_enabled():")
    end = body.index("text = _reshaped", start)
    block = body[start:end]
    assert "_lane_call_bounded" in block
    assert "_hermes_aux_call" not in block
    assert "semantic_classifier" not in block
