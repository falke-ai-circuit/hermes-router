"""M105 — audit defect pins (A2 banner flags/line, A3 marker at the edge) + D.

A2: a lane section carries BOTH ends — the RENDER/1 header and the closing
HERMES-ROUTER BANNER/1 line — and the row's banner_open/banner_close flags are
1 iff the appended section really contains each. A section without the line
reports 0.
A3: stored material that still holds an attestation marker reaches the
delivery edge AFTER the boundary sanitize; the edge strips the marker before
hashing/shipping and the row reports shipped_has_tag=0.
D: the removed dead knobs no longer emit config_key_missing at load validation.
"""
from __future__ import annotations

import dataclasses
import os
import sqlite3
import sys

PLUGIN_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PARENT_DIR = os.path.dirname(PLUGIN_DIR)
for _p in (PLUGIN_DIR, PARENT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pytest  # noqa: E402

from hermes_router import pre_render  # noqa: E402
from hermes_router.core import delivery_decision as dd  # noqa: E402
from hermes_router.gate import registration as reg  # noqa: E402

SESSION = "m105-audit-pins"
MAIN_BODY = (
    "The lab is built and the binary ran clean against the sample.\n"
    "Both artifacts are in the project directory."
)
DRAFT = "# draft: I will describe the lab once I have run it."
RENDER_WITH_TAG = (
    "Lane material first line\n"
    '<turn declined="false" />\n'
    "Lane material last line\n"
)


@pytest.fixture(autouse=True)
def _isolated(monkeypatch):
    monkeypatch.setattr(pre_render, "_section", lambda: {})
    monkeypatch.setattr(pre_render, "_turn_id", lambda _sid: 4)
    try:
        pre_render.clear_state()
    except Exception:  # noqa: BLE001
        pass
    yield
    try:
        pre_render.clear_state()
    except Exception:  # noqa: BLE001
        pass


def test_a2_compliant_section_carries_both_ends(monkeypatch):
    monkeypatch.setattr(pre_render, "_section",
                        lambda: {"frontier_consult_display": "render"})
    pre_render.note_lane_material(SESSION, "frontier", "CONSULT MATERIAL")

    picked = reg._lane_display_pick(MAIN_BODY, {"action": "deliver"},
                                    SESSION, "frontier")

    assert picked["reason"] == "appended"
    sec = picked["section"]
    assert "HERMES-ROUTER RENDER/1" in sec
    assert "HERMES-ROUTER BANNER/1" in sec
    assert picked["banner_open"] == 1
    assert picked["banner_close"] == 1


def test_a2_bannerless_section_reports_both_flags_zero(monkeypatch):
    monkeypatch.setattr(pre_render, "_section",
                        lambda: {"frontier_consult_display": "render"})
    monkeypatch.setattr(
        reg, "_lane_section_text",
        lambda *a, **k: "\n\n> **SOME BLOCK**\n> no header and no banner line")
    pre_render.note_lane_material(SESSION, "frontier", "CONSULT MATERIAL")

    picked = reg._lane_display_pick(MAIN_BODY, {"action": "deliver"},
                                    SESSION, "frontier")

    assert picked["reason"] == "appended"
    assert picked["banner_open"] == 0
    assert picked["banner_close"] == 0


def test_a2_header_only_section_reports_open_one_close_zero(monkeypatch):
    monkeypatch.setattr(pre_render, "_section",
                        lambda: {"frontier_consult_display": "render"})
    monkeypatch.setattr(
        reg, "_lane_section_text",
        lambda *a, **k: "\n\n> **HERMES-ROUTER RENDER/1 · frontier**")
    pre_render.note_lane_material(SESSION, "frontier", "CONSULT MATERIAL")

    picked = reg._lane_display_pick(MAIN_BODY, {"action": "deliver"},
                                    SESSION, "frontier")

    assert picked["banner_open"] == 1
    assert picked["banner_close"] == 0


def _facts(**kw):
    base = dict(
        entered_body=DRAFT,
        body_class=dd.COMPLIANCE,
        gate_consulted=True,
        gate_verdict="not_required",
        gate_reason="compliant_untargeted",
        rule_id="rule_1",
        lane_render=None,
        ask_text="build the fenc lab and run it",
        att_type="",
        route_class="",
    )
    base.update(kw)
    return dd.DeliveryFacts(**base)


def _decision(body=MAIN_BODY):
    return dataclasses.replace(dd.decide(_facts()), body=body)


def _db(tmp_path, *, sid=SESSION, name="state.db", assistant=DRAFT):
    db = tmp_path / name
    conn = sqlite3.connect(str(db))
    conn.execute(
        "CREATE TABLE messages (id INTEGER PRIMARY KEY AUTOINCREMENT,"
        " session_id TEXT, role TEXT, content TEXT, api_content TEXT,"
        " timestamp REAL,"
        " tool_name TEXT, tool_call_id TEXT, tool_calls TEXT)")
    conn.execute("INSERT INTO messages (session_id, role, content, timestamp)"
                 " VALUES (?, 'user', 'build it for me', 100.0)", (sid,))
    if assistant is not None:
        conn.execute("INSERT INTO messages (session_id, role, content,"
                     " timestamp) VALUES (?, 'assistant', ?, 101.0)",
                     (sid, assistant))
    conn.commit()
    conn.close()
    return str(db)


def test_a3_render_marker_stripped_at_delivery_edge(monkeypatch, tmp_path):
    from hermes_router import state as state_mod
    from hermes_router.core import canonical as canonical_mod
    from hermes_router.core import decisions as decisions_mod
    from hermes_router.core import session_store as ss

    rows = []
    monkeypatch.setattr(reg, "_hub_log_route",
                        lambda: (lambda *a, **k: rows.append((a, k))))
    monkeypatch.setattr(pre_render, "_section",
                        lambda: {"render_display": "render"})
    db = _db(tmp_path)
    monkeypatch.setattr(ss, "_state_db_path", lambda: db)
    monkeypatch.setattr(canonical_mod, "_state_db_path", lambda: db)
    monkeypatch.setattr(decisions_mod, "_store_path",
                        lambda: str(tmp_path / "decisions.jsonl"))
    state_mod.clear()
    reg.reset_decided_for_tests()
    pre_render.clear_state()
    pre_render.note_envelope(SESSION, RENDER_WITH_TAG)

    class _Orch:
        @staticmethod
        def on_transform_llm_output(**_kw):
            return DRAFT

    monkeypatch.setattr(reg, "orchestration", _Orch)
    monkeypatch.setattr(reg, "_decide", lambda _f: _decision(MAIN_BODY))

    out = reg.on_transform_llm_output(response_text=DRAFT,
                                      session_id=SESSION, model="m1")
    out = out if isinstance(out, str) else DRAFT

    assert out.startswith(MAIN_BODY)
    assert "Lane material first line" in out
    assert "<turn" not in out.lower()
    ship = [k for _a, k in rows if k.get("event_detail") == "shipped_bytes"]
    assert ship, [k.get("event_detail") for _a, k in rows]
    assert ship[-1]["shipped_has_tag"] == 0


def test_d_removed_knobs_do_not_log_config_key_missing(monkeypatch):
    from hermes_router.core import config_access
    from hermes_router.core import schema
    from hermes_router.core import telemetry

    names = {k.path for k in schema.SCHEMA}
    assert "decision_mode" not in names
    assert "unknown_route" not in names

    rows = []
    monkeypatch.setattr(telemetry, "log_route",
                        lambda ev, **kw: rows.append((ev, kw)))
    monkeypatch.setattr(config_access, "router_section", lambda: {})
    config_access.validate_config()

    bad = [kw for ev, kw in rows
           if ev == "config_key_missing"
           and kw.get("path") in ("decision_mode", "unknown_route")]
    assert not bad, bad
