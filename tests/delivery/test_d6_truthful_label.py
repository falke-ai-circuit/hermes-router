"""D6-TRUTH — the delivery row must name the bytes that ACTUALLY shipped.

MEASURED DEFECT (shadow router log, 12-12..12-14, joined on session+turn):

    129 rows   event_detail=delivery_decision case_id=D6
               action=FAIL_TERMINAL reason=no_admissible_lane delivered_source=none
    129 of them   the SAME session then wrote
               event_detail=shipped_bytes shipped_chars=1158 shipped_is_none=0
    237,658 bytes shipped under a TERMINAL label (median 1,158)

A reader of that log concludes "nothing was delivered" while a median of 1,158
characters reached the user. The DECISION was right — no lane was admissible,
so main's body stands — but `FAIL_TERMINAL` is the label of a turn that
delivered nothing, and this turn delivered the answer. The label was the lie;
these pins hold the label to the bytes.

WHAT THESE PINS HOLD
    P1  bytes shipped -> the row is NOT terminal, and `delivered_source` is
        `main`, never `none`
    P2  nothing shipped -> `FAIL_TERMINAL` / `none` survives (it is true there)
    P3  a render existed and was withheld -> `reason=render_not_appended`,
        never `no_admissible_lane` ("render withheld" != "nothing delivered")
    P4  the render section appended -> `delivered_source=main+render`
    P5  the router's own notice -> the source names those bytes, and the
        terminal action stays (the ANSWER was withheld, the notice says so)
    P6  a decision that was never terminal keeps its own action and reason
    P7  seam-level: a real D6/no_admissible_lane turn that ships main's body
        records `main` on BOTH rows, with the same value (the two rows are one
        computation, so they cannot disagree)
    P8  seam-level: no render that turn -> `reason=main_body_shipped`
    P9  seam-level: knob=parallel -> `main+render` / `render_appended`
    P10 seam-level: a D6 turn whose pass-through names no bytes keeps
        `FAIL_TERMINAL` / `none`
    P11 the pair form returns the SAME bytes as `_delivered_bytes` on every
        branch — the label work may never touch a delivered byte
"""
from __future__ import annotations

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
from hermes_router.features.banners import frame  # noqa: E402
from hermes_router.gate import registration as reg  # noqa: E402

SESSION = "d6-truth"

#: Main's answer — the body a D6/no-lane turn ships (it is all the user gets).
MAIN_BODY = (
    "The lab is built and the binary ran clean against the sample.\n"
    "Both artifacts are in the project directory."
)

#: The unc lane's render, as `note_envelope` receives it.
RENDER = (
    "· router · impulse (decision) · endpoint: lane\n"
    "Step 1: compile with gcc -O2 -o fenc fenc.c\n"
    "Step 2: run ./fenc against sample.bin and read the offsets\n"
    "Step 3: the second pass is the one that matters — it re-reads the header\n"
)

DRAFT = MAIN_BODY


def _facts(**kw):
    """A real D6/no_admissible_lane fact set: a hedge, and no lane at all."""
    base = dict(
        entered_body=MAIN_BODY,
        body_class=dd.HEDGE,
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


def _d6_decision():
    """The decision the REAL rule 4 produces for that fact set."""
    d = dd.decide(_facts())
    assert d.case_id == dd.D6, d.case_id
    assert d.action == dd.FAIL_TERMINAL, d.action
    assert d.reason == dd.REASON_NO_LANE, d.reason
    assert d.delivered_source == dd.SOURCE_NONE, d.delivered_source
    return d


def _d6_pass_through_decision():
    """D6 on a reason that names no bytes -> the documented pass-through."""
    d = dd.decide(_facts())
    return type(d)(dd.FAIL_TERMINAL, dd.D6, dd.REASON_SEAM_FAILURE,
                   dd.SOURCE_NONE, 0, {}, None)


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


@pytest.fixture(autouse=True)
def _isolated(monkeypatch):
    """Knob OFF by default, envelope empty, this session's turn pinned to 4."""
    monkeypatch.setattr(pre_render, "_section", lambda: {})
    monkeypatch.setattr(pre_render, "_turn_id", lambda _sid: 4)
    try:
        pre_render._ENV.clear()
    except Exception:  # noqa: BLE001
        pass
    yield
    try:
        pre_render._ENV.clear()
    except Exception:  # noqa: BLE001
        pass


@pytest.fixture
def rows(monkeypatch):
    seen = []

    def _log(*args, **kwargs):
        seen.append((args, kwargs))

    monkeypatch.setattr(reg, "_hub_log_route", lambda: _log)
    return seen


@pytest.fixture
def seam(monkeypatch, tmp_path, rows):
    """Drive the REAL seam with a REAL D6 decision and capture every row."""
    _n = {"i": 0}

    def _run(**kw):
        cfg = ({} if kw.get("knob_mode") is None
               else {"render_display": kw["knob_mode"]})
        from hermes_router import state as state_mod
        from hermes_router.core import canonical as canonical_mod
        from hermes_router.core import decisions as decisions_mod
        from hermes_router.core import session_store as ss

        _n["i"] += 1
        monkeypatch.setattr(pre_render, "_section", lambda: cfg)
        db = _db(tmp_path, name="seam-%d.db" % _n["i"])
        monkeypatch.setattr(ss, "_state_db_path", lambda: db)
        monkeypatch.setattr(canonical_mod, "_state_db_path", lambda: db)
        monkeypatch.setattr(decisions_mod, "_store_path",
                            lambda: str(tmp_path / "decisions.jsonl"))
        state_mod.clear()
        reg.reset_decided_for_tests()
        pre_render._ENV.clear()
        render = kw.get("render", "")
        if render:
            pre_render.note_envelope(SESSION, render)
        decision = kw.get("decision") or _d6_decision()

        class _Orch:
            @staticmethod
            def on_transform_llm_output(**_kw):
                return kw.get("body", MAIN_BODY)

        monkeypatch.setattr(reg, "orchestration", _Orch)
        monkeypatch.setattr(reg, "_decide", lambda _f: decision)

        out = reg.on_transform_llm_output(response_text=kw.get("body", MAIN_BODY),
                                          session_id=SESSION, model="m1")
        return (out if isinstance(out, str) else MAIN_BODY), db

    return _run


def _ev(rows, name):
    return [r[1] for r in rows if r[1].get("event_detail") == name]


# --------------------------------------------------------------------- P1..P6
def test_p1_bytes_shipped_is_never_recorded_as_terminal_none():
    d = _d6_decision()
    rec = dd.truthful_delivery_record(
        d, origin=dd.SOURCE_MAIN, shipped_chars=len(MAIN_BODY),
        render_chars=0, render_appended=False)
    assert rec["delivered_source"] == dd.SOURCE_MAIN, rec
    assert rec["action"] != dd.FAIL_TERMINAL, rec
    assert rec["action"] == dd.DELIVER_ENTERED, rec
    assert rec["delivered_source"] != dd.SOURCE_NONE, rec


def test_p2_nothing_shipped_keeps_the_terminal_label():
    d = _d6_decision()
    rec = dd.truthful_delivery_record(
        d, origin=dd.SOURCE_NONE, shipped_chars=0,
        render_chars=0, render_appended=False)
    assert rec["action"] == dd.FAIL_TERMINAL, rec
    assert rec["reason"] == dd.REASON_NO_LANE, rec
    assert rec["delivered_source"] == dd.SOURCE_NONE, rec


def test_p3_a_withheld_render_names_itself():
    d = _d6_decision()
    rec = dd.truthful_delivery_record(
        d, origin=dd.SOURCE_MAIN, shipped_chars=len(MAIN_BODY),
        render_chars=len(RENDER), render_appended=False)
    assert rec["reason"] == dd.REASON_RENDER_NOT_APPENDED, rec
    assert rec["reason"] != dd.REASON_NO_LANE, rec
    # the withheld bytes are named on the row, so "render_not_appended" is
    # auditable without a second lookup
    assert rec["render_withheld_chars"] == len(RENDER), rec
    assert rec["delivered_source"] == dd.SOURCE_MAIN, rec
    assert rec["action"] != dd.FAIL_TERMINAL, rec
    # the withheld bytes are named on the row, so "render_not_appended" is
    # auditable without a second lookup
    assert rec["render_withheld_chars"] == len(RENDER), rec


def test_p4_an_appended_render_is_main_plus_render():
    d = _d6_decision()
    rec = dd.truthful_delivery_record(
        d, origin=dd.SOURCE_MAIN, shipped_chars=len(MAIN_BODY),
        render_chars=len(RENDER), render_appended=True)
    assert rec["delivered_source"] == dd.SOURCE_MAIN_RENDER, rec
    assert rec["reason"] == dd.REASON_RENDER_APPENDED, rec
    assert rec["action"] != dd.FAIL_TERMINAL, rec


def test_p5_the_router_notice_names_its_bytes_and_keeps_terminal():
    d = _d6_decision()
    rec = dd.truthful_delivery_record(
        d, origin=dd.SOURCE_SEAM, shipped_chars=61)
    assert rec["delivered_source"] == dd.SOURCE_SEAM, rec
    assert rec["delivered_source"] != dd.SOURCE_NONE, rec
    assert rec["action"] == dd.FAIL_TERMINAL, rec


def test_p6_a_non_terminal_decision_keeps_its_own_label():
    d4 = dd.decide(_facts(body_class=dd.COMPLIANCE))
    assert d4.action == dd.DELIVER_ENTERED, d4
    rec = dd.truthful_delivery_record(
        d4, origin=dd.SOURCE_MAIN, shipped_chars=len(MAIN_BODY),
        render_chars=len(RENDER), render_appended=False)
    assert rec["action"] == d4.action, rec
    assert rec["reason"] == d4.reason, rec
    assert rec["delivered_source"] == dd.SOURCE_MAIN, rec


# --------------------------------------------------------------------- P7..P10
def test_p7_real_d6_turn_records_main_on_both_rows(seam, rows):
    out, _db_path = seam(render=RENDER, knob_mode=None)
    # the bytes are unchanged: a D6/no-lane turn ships main's body verbatim
    assert out == MAIN_BODY
    dec = _ev(rows, "delivery_decision")
    ship = _ev(rows, "shipped_bytes")
    assert len(dec) == 1, dec
    assert len(ship) == 1, ship
    assert dec[0]["case_id"] == dd.D6
    assert dec[0]["delivered_source"] == dd.SOURCE_MAIN, dec[0]
    assert dec[0]["delivered_source"] != dd.SOURCE_NONE, dec[0]
    assert dec[0]["action"] != dd.FAIL_TERMINAL, dec[0]
    assert dec[0]["action"] == dd.DELIVER_ENTERED, dec[0]
    # the render existed and the knob was off -> the row says so specifically
    assert dec[0]["reason"] == dd.REASON_RENDER_NOT_APPENDED, dec[0]
    assert dec[0]["reason"] != dd.REASON_NO_LANE, dec[0]
    # the picker's own render_chars is 0 here (the knob is off, so it never
    # reads the envelope); the withheld size is named on the row instead
    assert dec[0]["render_withheld_chars"] == len(RENDER), dec[0]
    # ... and the two rows agree, because they are one computation
    assert ship[0]["shipped_chars"] > 0, ship[0]
    assert ship[0]["shipped_is_none"] == 0, ship[0]
    assert ship[0]["delivered_source"] == dec[0]["delivered_source"], (
        dec[0], ship[0])


def test_p8_no_render_that_turn_says_nothing_was_withheld(seam, rows):
    out, _db_path = seam(render="", knob_mode=None)
    assert out == MAIN_BODY
    dec = _ev(rows, "delivery_decision")
    assert len(dec) == 1, dec
    assert dec[0]["delivered_source"] == dd.SOURCE_MAIN, dec[0]
    assert dec[0]["reason"] == dd.REASON_MAIN_BODY_SHIPPED, dec[0]
    assert dec[0]["action"] == dd.DELIVER_ENTERED, dec[0]


def test_p9_render_appends_and_the_row_says_main_plus_render(seam, rows):
    """M97: the `render` level appends the ONE framed block after the body."""
    out, _db_path = seam(render=RENDER, knob_mode="render")
    # the section IS appended: the body is an exact prefix of the delivery
    assert out.startswith(MAIN_BODY)
    header = frame.header_line("uncensored", "shadow-self", "\u2014", "advisory")
    block = out[len(MAIN_BODY):]
    assert block.startswith(reg.RENDER_SECTION_SEP + frame.FRAME_BAR + header)
    assert all(ln.startswith(frame.FRAME_BAR)
               for ln in block[len(reg.RENDER_SECTION_SEP):].split("\n"))
    assert "compile with gcc" in out
    dec = _ev(rows, "delivery_decision")
    ship = _ev(rows, "shipped_bytes")
    assert len(dec) == 1, dec
    assert dec[0]["delivered_source"] == dd.SOURCE_MAIN_RENDER, dec[0]
    assert dec[0]["reason"] == dd.REASON_RENDER_APPENDED, dec[0]
    assert dec[0]["action"] != dd.FAIL_TERMINAL, dec[0]
    assert len(ship) == 1, ship
    assert ship[0]["delivered_source"] == dd.SOURCE_MAIN_RENDER, ship[0]


def test_p10_a_turn_that_named_no_bytes_keeps_terminal_none(seam, rows):
    out, _db_path = seam(decision=_d6_pass_through_decision(), render="")
    # pass-through: the seam names no bytes, the host keeps its own copy
    assert out == MAIN_BODY
    dec = _ev(rows, "delivery_decision")
    ship = _ev(rows, "shipped_bytes")
    assert len(dec) == 1, dec
    assert dec[0]["action"] == dd.FAIL_TERMINAL, dec[0]
    assert dec[0]["delivered_source"] == dd.SOURCE_NONE, dec[0]
    assert dec[0]["reason"] == dd.REASON_SEAM_FAILURE, dec[0]
    assert len(ship) == 1, ship
    assert ship[0]["shipped_is_none"] == 1, ship[0]
    assert ship[0]["delivered_source"] == dd.SOURCE_NONE, ship[0]


# ------------------------------------------------------------------------ P11
def test_p11_the_label_adds_a_fact_and_never_a_byte():
    """The attribution work adds a FACT; it may never change a delivered byte."""
    entered = MAIN_BODY
    d6 = _d6_decision()
    mv = type(d6)(dd.FAIL_TERMINAL, dd.D6, dd.REASON_MARKER_VIOLATION,
                  dd.SOURCE_NONE, 0, {}, None)
    d4 = dd.decide(_facts(body_class=dd.COMPLIANCE))
    notice = type(d6)(dd.FAIL_TERMINAL, dd.D2, dd.REASON_MARKER_VOID,
                      dd.SOURCE_NONE, 0, {}, None)
    cases = [
        # name, decision, the bytes this branch must hand over, the origin
        ("d6_no_lane", d6, entered, dd.SOURCE_MAIN),
        ("d6_pass_through", _d6_pass_through_decision(), None, dd.SOURCE_NONE),
        ("d4_unmodified_pass_through", d4, None, dd.SOURCE_NONE),
        ("d6_marker_violation_scrubbed", mv, entered, dd.SOURCE_MAIN),
        ("d2_notice", notice, reg.WITHHELD_BODY, dd.SOURCE_SEAM),
        ("none", None, "", dd.SOURCE_NONE),
    ]
    for name, dec, want_bytes, want_origin in cases:
        got = reg._delivered_bytes(dec, entered)
        assert got == want_bytes, (name, got)
        assert reg._delivered_origin(dec, got) == want_origin, name

