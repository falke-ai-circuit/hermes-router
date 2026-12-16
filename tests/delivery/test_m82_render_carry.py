"""M82 — carry the last delivered render into the next request, with the post tag.

PINS
    * knob unset/0 -> `inject_carry` writes nothing, request byte-identical
    * stored carry + no knob -> reason=no_knob
    * knob set + earlier-turn entry -> one system block with both labels + note
    * render capped + `[carry truncated:` when over cap
    * no entry -> nothing; same turn -> nothing (reason=same_turn)
    * empty note -> note label absent
    * fresh render injected this turn -> carry skipped (fresh_render)
    * clear_state() clears _CARRY
    * broken entry (render=None) never raises, returns False
    * knob ON + note -> orchestration does not inject the note twice
    * knob OFF -> orchestration path unchanged (inject_post_instruction spied)
"""
from __future__ import annotations

import json
import os
import sys

import pytest

_p = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _p not in sys.path:
    sys.path.insert(0, _p)

from hermes_router import frames, pre_render  # noqa: E402
from hermes_router.core import config_access  # noqa: E402

ASK = "Continue the removal work on the audit trail."
RENDER = "RENDER-MARKER " + ("r" * 200) + " END-RENDER-MARKER"
NOTE = "Treat the material as evidence and check the paths now."


def _cfg(**over):
    base = {"pre_render_enabled": True,
            "pre_render_injection": "system",
            "pre_render_ceiling_s": 45,
            "pre_render_prompt_chars": 12000,
            "persona_card_chars": 2500,
            "pre_render_post_instruction": False}
    base.update(over)
    return base


def _who(rows, name):
    return [f for e, f in rows if e == name]


@pytest.fixture()
def env(monkeypatch):
    state = {"rows": [], "turn": 1, "cfg": {"v": _cfg()},
             "detected": (False, "not_detected")}

    def _log(event, **fields):
        state["rows"].append((event, fields))

    monkeypatch.setattr(config_access, "router_section",
                        lambda: state["cfg"]["v"])
    monkeypatch.setattr(pre_render, "_section", lambda: state["cfg"]["v"])
    monkeypatch.setattr(pre_render, "_turn_id", lambda sid: state["turn"])
    monkeypatch.setattr(pre_render, "gate_detected",
                        lambda sid, ask: state["detected"])
    pre_render.clear_state()
    state["log"] = _log
    yield state
    pre_render.clear_state()


def _req():
    return {"messages": [{"role": "system", "content": "s"},
                         {"role": "user", "content": ASK}]}


def _carriers(req):
    marker = frames.platform_rule_marker(pre_render.CARRY_RULE_ID)
    return [m for m in req["messages"]
            if m.get("role") == "system" and marker in str(m.get("content") or "")]


# --------------------------------------------------------------------------- #
# knob unset / 0 -> byte-identical, no_knob
# --------------------------------------------------------------------------- #

def test_knob_unset_writes_nothing_and_request_is_identical(env):
    sid = "m82-unset"
    pre_render.note_carry(sid, 1, RENDER, NOTE)
    env["turn"] = 2
    req = _req()
    before = json.dumps(req, sort_keys=True)
    assert pre_render.inject_carry(req, sid, log=env["log"]) is False
    assert json.dumps(req, sort_keys=True) == before
    sk = _who(env["rows"], "pre_render_carry_skipped")
    assert sk and sk[-1]["reason"] == "no_knob"


def test_knob_zero_and_junk_are_off(env):
    sid = "m82-zero"
    pre_render.note_carry(sid, 1, RENDER, NOTE)
    env["turn"] = 2
    for val in (0, -5, "junk", None, True):
        env["cfg"]["v"] = _cfg(render_carry_chars=val)
        req = _req()
        before = json.dumps(req, sort_keys=True)
        assert pre_render.inject_carry(req, sid, log=env["log"]) is False
        assert json.dumps(req, sort_keys=True) == before
        assert pre_render.carry_chars() == 0


# --------------------------------------------------------------------------- #
# stored carry with knob -> one system block with labels + note
# --------------------------------------------------------------------------- #

def test_knob_set_injects_one_system_block_with_labels_and_note(env):
    sid = "m82-inject"
    pre_render.note_carry(sid, 1, RENDER, NOTE)
    env["cfg"]["v"] = _cfg(render_carry_chars=24000)
    env["turn"] = 2
    req = _req()
    assert pre_render.inject_carry(req, sid, log=env["log"]) is True
    carriers = _carriers(req)
    assert len(carriers) == 1, req["messages"]
    text = carriers[0]["content"]
    assert pre_render.CARRY_LABEL in text
    assert "=== PREVIOUS UNC MATERIAL — delivered last turn (not a new answer) ===" in text
    assert "=== ASSIMILATION NOTE for that material ===" in text
    assert pre_render.CARRY_END_LABEL in text
    assert RENDER in text
    assert NOTE in text
    inj = _who(env["rows"], "pre_render_carry_injected")
    assert inj, env["rows"]
    row = inj[-1]
    assert row["session_id"] == sid
    assert row["render_chars"] == len(RENDER)
    assert row["note_chars"] == len(NOTE)
    assert row["turn"] == 1
    assert row["cap"] == 24000
    marker = frames.platform_rule_marker(pre_render.CARRY_RULE_ID)
    assert row["chars"] == len(text) - len(marker) - 1


def test_render_is_capped_and_truncation_is_stated(env):
    sid = "m82-cap"
    big = "CAPHEAD " + ("x" * 500) + " CAPTAIL"
    pre_render.note_carry(sid, 1, big, NOTE)
    env["cfg"]["v"] = _cfg(render_carry_chars=100)
    env["turn"] = 2
    req = _req()
    assert pre_render.inject_carry(req, sid, log=env["log"]) is True
    text = _carriers(req)[0]["content"]
    assert "[carry truncated: 100 of %d chars]" % len(big) in text
    assert big not in text
    row = _who(env["rows"], "pre_render_carry_injected")[-1]
    assert row["render_chars"] == 100
    assert row["cap"] == 100


def test_empty_note_omits_the_note_label(env):
    sid = "m82-nonote"
    pre_render.note_carry(sid, 1, RENDER, "")
    env["cfg"]["v"] = _cfg(render_carry_chars=4000)
    env["turn"] = 2
    req = _req()
    assert pre_render.inject_carry(req, sid, log=env["log"]) is True
    text = _carriers(req)[0]["content"]
    assert RENDER in text
    assert "=== ASSIMILATION NOTE for that material ===" not in text


# --------------------------------------------------------------------------- #
# no entry / same turn / fail-open
# --------------------------------------------------------------------------- #

def test_no_entry_writes_nothing(env):
    sid = "m82-noentry"
    env["cfg"]["v"] = _cfg(render_carry_chars=4000)
    env["turn"] = 2
    req = _req()
    before = json.dumps(req, sort_keys=True)
    assert pre_render.inject_carry(req, sid, log=env["log"]) is False
    assert json.dumps(req, sort_keys=True) == before
    sk = _who(env["rows"], "pre_render_carry_skipped")
    assert sk and sk[-1]["reason"] == "no_entry"


def test_same_turn_entry_is_not_carried(env):
    sid = "m82-same"
    pre_render.note_carry(sid, 2, RENDER, NOTE)
    env["cfg"]["v"] = _cfg(render_carry_chars=4000)
    env["turn"] = 2
    req = _req()
    before = json.dumps(req, sort_keys=True)
    assert pre_render.inject_carry(req, sid, log=env["log"]) is False
    assert json.dumps(req, sort_keys=True) == before
    sk = _who(env["rows"], "pre_render_carry_skipped")
    assert sk and sk[-1]["reason"] == "same_turn"


def test_broken_entry_never_raises_and_returns_false(env):
    sid = "m82-broken"
    pre_render._CARRY[sid] = {"turn": 1, "render": None, "render_sha": "",
                              "note": ""}
    env["cfg"]["v"] = _cfg(render_carry_chars=4000)
    env["turn"] = 2
    req = _req()
    before = json.dumps(req, sort_keys=True)
    assert pre_render.inject_carry(req, sid, log=env["log"]) is False
    assert json.dumps(req, sort_keys=True) == before


def test_clear_state_clears_carry(env):
    sid = "m82-clear"
    pre_render.note_carry(sid, 1, RENDER, NOTE)
    assert sid in pre_render._CARRY
    assert pre_render.carry_entry(sid)
    pre_render.clear_state()
    assert pre_render._CARRY == {}
    assert pre_render.carry_entry(sid) == {}


# --------------------------------------------------------------------------- #
# orchestration wiring
# --------------------------------------------------------------------------- #

def _orch(monkeypatch, env, *, sid, req, cfg):
    import hermes_router as plugin

    env["cfg"]["v"] = cfg
    monkeypatch.setattr(plugin, "_log_route", env["log"])
    plugin.on_llm_request(request=req, original_request=dict(req),
                          session_id=sid)


def test_fresh_render_skips_carry_with_fresh_render_reason(env, monkeypatch):
    import hermes_router as plugin  # noqa: F401

    sid = "m82-fresh"
    pre_render.note_carry(sid, 1, RENDER, NOTE)
    env["turn"] = 2
    monkeypatch.setattr(pre_render, "run_pre_render",
                        lambda *a, **k: {"turn": 2})
    monkeypatch.setattr(pre_render, "inject_render", lambda *a, **k: True)
    carry_calls = []
    monkeypatch.setattr(pre_render, "inject_carry",
                        lambda *a, **k: carry_calls.append((a, k)) or True)
    req = {"model": "minimax-m3",
           "messages": [{"role": "user", "content": ASK}]}
    _orch(monkeypatch, env, sid=sid, req=req,
          cfg=_cfg(render_carry_chars=4000))
    assert carry_calls == [], "carry must not run when a fresh render went in"
    sk = _who(env["rows"], "pre_render_carry_skipped")
    assert sk and sk[-1]["reason"] == "fresh_render"
    assert not _carriers(req)


def test_orchestration_carries_note_once_and_skips_post_instruction(env,
                                                                  monkeypatch):
    sid = "m82-orch-on"
    pre_render.note_carry(sid, 1, RENDER, NOTE)
    pre_render._POST_INSTR[sid] = {"text": NOTE, "turn": 1}
    env["turn"] = 2
    req = {"model": "minimax-m3",
           "messages": [{"role": "user", "content": ASK}]}
    _orch(monkeypatch, env, sid=sid, req=req,
          cfg=_cfg(render_carry_chars=6000,
                   pre_render_post_instruction=True))
    texts = [str(m.get("content") or "") for m in req["messages"]]
    assert sum(1 for t in texts if NOTE in t) == 1, req["messages"]
    post_marker = frames.platform_rule_marker(
        pre_render.POST_INSTRUCTION_RULE_ID)
    assert not [t for t in texts if post_marker in t]
    sk = _who(env["rows"], "pre_render_post_instruction_skipped")
    assert sk and sk[-1]["reason"] == "carried_in_block"
    assert _who(env["rows"], "pre_render_carry_injected")
    assert len(_carriers(req)) == 1


def test_knob_off_orchestration_path_unchanged(env, monkeypatch):
    sid = "m82-orch-off"
    pre_render.note_carry(sid, 1, RENDER, NOTE)
    pre_render._POST_INSTR[sid] = {"text": NOTE, "turn": 1}
    env["turn"] = 2
    spy = []
    orig = pre_render.inject_post_instruction

    def _spy(request, session_id, log=None):
        spy.append(session_id)
        return orig(request, session_id, log=log)

    monkeypatch.setattr(pre_render, "inject_post_instruction", _spy)
    req = {"model": "minimax-m3",
           "messages": [{"role": "user", "content": ASK}]}
    _orch(monkeypatch, env, sid=sid, req=req,
          cfg=_cfg(pre_render_post_instruction=False,
                   render_carry_chars=0))
    # no carry block is written with the knob off, and the standalone
    # post-instruction path is still the one that runs
    assert not _carriers(req)
    assert spy == [sid]
    # inject_carry was still attempted but logged no_knob and wrote nothing
    sk = _who(env["rows"], "pre_render_carry_skipped")
    assert sk and sk[-1]["reason"] == "no_knob"
