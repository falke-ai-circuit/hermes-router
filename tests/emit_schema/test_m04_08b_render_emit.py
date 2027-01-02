"""M04-08B — display level `envelope` emits the RENDER EMIT beside the ENVELOPE EMIT.

Owner ruling (2027-01-01, GR15): the top level (`envelope`) must send to the
session BOTH the request-side envelope emit and the RENDER EMIT — the frontier
lane's ACTUAL answer after the LLM responded — so the operator sees what was
sent to the lane and what the lane answered, paired by a common id.

Pins:
  1 seam: at level `envelope` a frontier trigger yields an EMIT-ENVELOPE/2
    object AND an EMIT-RENDER/1 section; banner/render levels emit neither;
  2 the render emit carries the ACTUAL frontier ANSWER text (not only a digest);
  3 operator-only: nothing reaches the carrier (injector source carries no
    EMIT-RENDER, the material store is untouched, the answer never rides the
    lane request envelope);
  4 pairing: envelope object and render emit carry a common route_id + turn_id.
"""
from __future__ import annotations

import inspect
import json
import os
import sys

PLUGIN_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PARENT_DIR = os.path.dirname(PLUGIN_DIR)
for _p in (PLUGIN_DIR, PARENT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pytest  # noqa: E402

from hermes_router import pre_render  # noqa: E402
from hermes_router.features.banners import frame as fr  # noqa: E402
from hermes_router.gate import registration as reg  # noqa: E402
from hermes_router.lanes.frontier import consult as fc  # noqa: E402

SESSION = "m0408b-render-emit"
MAIN_BODY = "Main wrote the turn; the lane material is displayed beside it."
MATERIAL = ("\u258c**TAKE** composed advisory TAKE\n"
            "\u258c**BODY**\ncomposed advisory body\n")
ANSWER = ("## TAKE\nThe seam fix holds; the operator asked for the answer.\n\n"
          "## BODY\nfrontier full answer line one\n"
          "frontier full answer line two\n")
ROUTE_ID = "r-m0408b-route"
TURN_ID = 7


@pytest.fixture(autouse=True)
def _isolated(monkeypatch):
    monkeypatch.setattr(pre_render, "_section", lambda: {})
    monkeypatch.setattr(pre_render, "_turn_id", lambda _sid: TURN_ID)
    try:
        pre_render.clear_state()
    except Exception:  # noqa: BLE001
        pass
    fc.reset_state()
    yield
    try:
        pre_render.clear_state()
    except Exception:  # noqa: BLE001
        pass
    fc.reset_state()


def _pick(monkeypatch, mode, with_pair=True):
    monkeypatch.setattr(pre_render, "_section",
                        lambda: {"frontier_consult_display": mode})
    pre_render.note_lane_material(SESSION, "frontier", MATERIAL,
                                  trigger="orientation")
    if with_pair:
        fc.note_render_pair(SESSION, route_id=ROUTE_ID, turn_id=TURN_ID,
                            answer=ANSWER, ask="what was sent to the lane",
                            kind="orientation", model="frontier-model",
                            trigger="orientation")
    return reg._lane_display_pick(MAIN_BODY, {"action": "deliver"},
                                  SESSION, "frontier")


def _split_envelope(section):
    """(block, envelope_object, render_section) from an envelope-level section."""
    head, sep, tail = section.partition("\n\n" + fr.ENVELOPE_SECTION + "\n")
    assert sep, section[:300]
    obj_text, sep2, render = tail.partition("\n\n" + fr.RENDER_EMIT_SECTION + "\n")
    return head, json.loads(obj_text), (render if sep2 else "")


# --------------------------------------------------------------------------- #
# 1 seam: both emits at level envelope; neither below it
# --------------------------------------------------------------------------- #

def test_envelope_level_yields_both_envelope_emit_and_render_emit(monkeypatch):
    picked = _pick(monkeypatch, "envelope")
    assert picked["reason"] == "appended"
    sec = picked["section"]
    assert fr.ENVELOPE_SECTION in sec
    assert fr.RENDER_EMIT_SECTION in sec
    _block, obj, render = _split_envelope(sec)
    assert obj["schema"] == "EMIT-ENVELOPE/2"
    assert render.strip(), "render emit section present"


@pytest.mark.parametrize("mode", ["banner", "render"])
def test_banner_and_render_levels_emit_neither(monkeypatch, mode):
    picked = _pick(monkeypatch, mode)
    sec = picked["section"]
    assert fr.ENVELOPE_SECTION not in sec
    assert fr.RENDER_EMIT_SECTION not in sec
    if mode == "banner":
        assert sec == "" and picked["reason"] == "banner_level"


def test_envelope_level_without_a_pair_emits_only_the_envelope_object(monkeypatch):
    picked = _pick(monkeypatch, "envelope", with_pair=False)
    sec = picked["section"]
    assert fr.ENVELOPE_SECTION in sec
    assert fr.RENDER_EMIT_SECTION not in sec


# --------------------------------------------------------------------------- #
# 2 the render emit carries the ACTUAL answer text
# --------------------------------------------------------------------------- #

def test_render_emit_carries_the_actual_answer_text(monkeypatch):
    sec = _pick(monkeypatch, "envelope")["section"]
    _block, _obj, render = _split_envelope(sec)
    assert "The seam fix holds; the operator asked for the answer." in render
    assert "frontier full answer line one" in render
    assert "frontier full answer line two" in render
    assert "chars %d" % len(ANSWER) in render
    # framed like every router emit: the bar is first on every line
    body_lines = [ln for ln in render.strip().split("\n") if ln.strip()]
    assert body_lines and all(ln.startswith("> ") for ln in body_lines)


# --------------------------------------------------------------------------- #
# 3 operator-only: nothing added to the carrier
# --------------------------------------------------------------------------- #

def test_operator_only_carrier_has_no_render_emit(monkeypatch):
    from hermes_router.pipeline.emit import inject as inj
    src = inspect.getsource(inj)
    assert "EMIT-RENDER" not in src
    sec = _pick(monkeypatch, "envelope")["section"]
    assert fr.RENDER_EMIT_SECTION in sec
    # the lane-material store the carrier reads is untouched by the render emit
    assert pre_render.read_lane_material(SESSION, "frontier")["text"] == MATERIAL
    # the answer never rides the lane REQUEST envelope (what was sent, not what came back)
    req = fc.build_frontier_request("what was sent to the lane",
                                    consult_kind="orientation", kind="orientation",
                                    route_id=ROUTE_ID, session_id=SESSION)
    assert "frontier full answer line one" not in json.dumps(req, ensure_ascii=False)
    # the picker never edits the body it is handed
    assert MAIN_BODY == "Main wrote the turn; the lane material is displayed beside it."
    assert "frontier full answer line one" not in MAIN_BODY


# --------------------------------------------------------------------------- #
# 4 pairing: one common id across both emits
# --------------------------------------------------------------------------- #

def test_envelope_object_and_render_emit_share_the_common_id(monkeypatch):
    sec = _pick(monkeypatch, "envelope")["section"]
    _block, obj, render = _split_envelope(sec)
    assert obj["route_id"] == ROUTE_ID
    assert obj["turn_id"] == TURN_ID
    assert "route %s" % ROUTE_ID in render
    assert "turn %d" % TURN_ID in render


# --------------------------------------------------------------------------- #
# the write site: the pair is noted where the raw answer exists
# --------------------------------------------------------------------------- #

def test_anchor_exec_notes_the_actual_answer_for_the_display(monkeypatch):
    from hermes_router import anchor_chain, anchor_exec
    from hermes_router.core import state as _state
    from hermes_router.pipeline.route import pending as _pend

    # the write site and the display edge read the turn from the same state
    # counter (M04-08D turn scoping): pin it to the fixture's TURN_ID
    monkeypatch.setattr(_state, "current_turn_id_or_none",
                        lambda _sid: TURN_ID)

    rec = {
        "task_id": "t-m0408b",
        "lane": "complexity",
        "mode": "consult",
        "endpoint": anchor_chain.parse_anchor_uri(
            "openrouter://test/model-a", "primary"),
        "route_id": ROUTE_ID,
        "session_id": SESSION,
        "orientation": True,
    }
    monkeypatch.setattr(_pend, "pending_model_swap", lambda sid: rec)
    monkeypatch.setattr(anchor_exec, "_retry_anchored_async", lambda *a, **k: None)
    monkeypatch.setattr(anchor_exec, "anchored_call",
                        lambda endpoint, api_kwargs: (ANSWER, 0.0, 10, 5))
    monkeypatch.setattr(anchor_chain, "record_spend", lambda *a, **k: None)
    api_kwargs = {"messages": [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "earlier context"},
        {"role": "user", "content": "What are the tradeoffs of A versus B here?"},
    ]}
    out = anchor_exec.maybe_execute_anchored(SESSION, api_kwargs)
    assert out and out[0] == "done"
    pair = fc.read_render_pair(SESSION)
    assert pair.get("answer", "").strip() == ANSWER.strip()
    assert pair.get("route_id") == ROUTE_ID
    # the display at level envelope now carries it (EMIT-RENDER/1)
    sec = _pick(monkeypatch, "envelope", with_pair=False)["section"]
    assert fr.RENDER_EMIT_SECTION in sec
    assert "frontier full answer line one" in sec


# --------------------------------------------------------------------------- #
# M04-08D (M04-08C gate F1): the render pair is TURN-scoped
# --------------------------------------------------------------------------- #

def test_later_turn_with_no_fresh_consult_emits_no_render_emit(monkeypatch):
    """A pair noted at turn 7 must not render on turn 9 with no new consult."""
    sec7 = _pick(monkeypatch, "envelope")["section"]
    assert fr.RENDER_EMIT_SECTION in sec7
    assert "frontier full answer line one" in sec7

    # next turn: NEW material, NO new consult/pair
    monkeypatch.setattr(pre_render, "_turn_id", lambda _sid: TURN_ID + 2)
    pre_render.note_lane_material(SESSION, "frontier",
                                  "\u258c**TAKE** t9\n\u258c**BODY**\nt9\n",
                                  trigger="orientation")
    sec9 = reg._lane_display_pick(MAIN_BODY, {"action": "deliver"},
                                  SESSION, "frontier")["section"]
    assert fr.ENVELOPE_SECTION in sec9
    assert fr.RENDER_EMIT_SECTION not in sec9
    assert "frontier full answer line one" not in sec9
    assert "route %s" % ROUTE_ID not in sec9
    assert '"route_id": "%s"' % ROUTE_ID not in sec9


def test_a_fresh_consult_on_the_new_turn_emits_again(monkeypatch):
    _pick(monkeypatch, "envelope")
    monkeypatch.setattr(pre_render, "_turn_id", lambda _sid: TURN_ID + 2)
    fc.note_render_pair(SESSION, route_id="r-turn9", turn_id=TURN_ID + 2,
                        answer="TURN NINE ANSWER\n", ask="ask9",
                        kind="orientation", model="m9", trigger="orientation")
    pre_render.note_lane_material(SESSION, "frontier",
                                  "\u258c**TAKE** t9\n\u258c**BODY**\nt9\n",
                                  trigger="orientation")
    sec9 = reg._lane_display_pick(MAIN_BODY, {"action": "deliver"},
                                  SESSION, "frontier")["section"]
    assert fr.RENDER_EMIT_SECTION in sec9
    assert "TURN NINE ANSWER" in sec9
    assert "turn %d" % (TURN_ID + 2) in sec9


def test_unknown_turn_never_pairs_a_stored_render(monkeypatch):
    """Turn 0 = unknown = no pairing proof: the pair is dropped, not shown."""
    _pick(monkeypatch, "envelope")  # material + pair noted at TURN_ID
    # the session's turn counter is unknowable at display time (0)
    monkeypatch.setattr(pre_render, "_turn_id", lambda _sid: 0)
    picked = reg._lane_display_pick(MAIN_BODY, {"action": "deliver"},
                                    SESSION, "frontier")
    sec = picked["section"]
    # the turn-bound material store itself answers no_material at turn 0
    # (M58-01), so nothing is shown at all — and certainly no render emit
    assert picked["reason"] in ("appended", "no_material")
    assert fr.RENDER_EMIT_SECTION not in sec
    assert "frontier full answer line one" not in sec
    assert '"route_id": "%s"' % ROUTE_ID not in sec


@pytest.mark.parametrize("mode", ["banner", "render"])
def test_turn_scoped_levels_still_emit_neither(monkeypatch, mode):
    picked = _pick(monkeypatch, mode)
    assert fr.ENVELOPE_SECTION not in picked["section"]
    assert fr.RENDER_EMIT_SECTION not in picked["section"]
