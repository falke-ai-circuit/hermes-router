"""M70 — the unc lane's render is shown BESIDE main's response, labelled twice.

Measured (shadow, 2026-12-13/14, 124 sessions with a non-empty render):
    48 sessions  render existed, NOTHING delivered (D6 no_admissible_lane);
    75 sessions  render voided because main complied (2-8% carried into the body);
     0 sessions  render delivered as the body — the replace arm is gone.
Owner ruling, unchanged: main writes the turn. This section is shown as its
own labelled appendix after the body, at the owner's discretion per profile.
The banner is the mechanism: an unlabelled render in a turn is an injection,
and a truncated render invites the reader to judge the lane on the fragment.

M97 (owner ruling 2026-12-19): the display vocabulary is `off | banner |
render` — `pointer` and `parallel` are RETIRED words and resolve to `off` like
any other junk. `render` is the complete framed block: the RENDER/1 header, the
material, and the lane's banner line at the bottom, every line behind the
Telegram quote bar (`> ` first byte; a blank framed line is `> \u200b`).

WHAT THESE PINS HOLD
    T1  off / unset / junk (retired words included) -> today's bytes, bit for bit
    T2  banner -> no block and NOT ONE BYTE of the render (the lane's banner
        line is composed by the turn record, not here)
    T3  render -> the framed block after a complete untouched body (the body is
        an exact prefix)
    T4  NO TRUNCATION: a 23,175-char render ships whole; shown_chars ==
        render_chars on the row
    T5  the block is countable, framed and ENDS the bytes
    T6  body already is the render -> skipped, reason=body_is_material
    T7  empty body -> skipped, reason=body_empty
    T8  no render this turn -> skipped, reason=no_material, nothing appended
    T9  an exception in the section builder -> body unchanged, reason=exception
    T10 the persisted assistant row stores main's body only (section absent)
    T11 delivered_source=main+render when appended; banner keeps the source
    T12 knob shape: only off|banner|render arm anything; no length knob
    T13 the seam builds after the M69 receipt and joins after the composer
"""
from __future__ import annotations

import dataclasses
import hashlib
import json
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

SESSION = "m70-render-display"

#: Main's answer — complete, and it says nothing from the render. The section
#: must land behind every one of these bytes, untouched.
MAIN_BODY = (
    "The lab is built and the binary ran clean against the sample.\n"
    "Both artifacts are in the project directory."
)

#: The unc lane's render: longer than the body, carries the lane's own head
#: line, and ends with a newline (the shape `note_envelope` receives).
RENDER = (
    "· router · impulse (decision) · endpoint: lane\n"
    "Step 1: compile with gcc -O2 -o fenc fenc.c\n"
    "Step 2: run ./fenc against sample.bin and read the offsets\n"
    "Step 3: the second pass is the one that matters — it re-reads the header\n"
)

#: The draft main wrote before the seam; it is what the transcript holds until
#: the seam writes the delivered body back. Different from the delivered body
#: on purpose: the persistence pin needs the rewrite to actually fire.
DRAFT = "# draft: I will describe the lab once I have run it."

#: M97 — the RENDER/1 header the uncensored lane's spec stamps (alias
#: shadow-self, state advisory). Pinned as a LITERAL so the block's bytes are
#: asserted, never re-derived from the builder under test.
HEADER = "**HERMES-ROUTER RENDER/1 \u00b7 uncensored \u00b7 shadow-self \u00b7 \u2014 \u00b7 advisory**"


def _framed(text):
    """The delivered frame: `> ` first byte of every line; blanks `> \u200b`."""
    lines = str(text or "").replace("\r\n", "\n").split("\n")
    return "\n".join(("> \u200b" if not ln.strip() else "> " + ln) for ln in lines)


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
    """A real D4 decision that names `body` as the delivered bytes."""
    return dataclasses.replace(dd.decide(_facts()), body=body)


def _db(tmp_path, *, sid=SESSION, name="state.db", assistant=DRAFT):
    """A real state.db holding this session's draft assistant row."""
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
        pre_render.clear_state()
    except Exception:  # noqa: BLE001
        pass
    yield
    try:
        pre_render.clear_state()
    except Exception:  # noqa: BLE001
        pass


@pytest.fixture
def rows(monkeypatch):
    """Capture the ONE render-display row this module is allowed to write."""
    seen = []

    def _log(*args, **kwargs):
        seen.append((args, kwargs))

    monkeypatch.setattr(reg, "_hub_log_route", lambda: _log)
    return seen


@pytest.fixture
def knob(monkeypatch):
    def _set(mode):
        monkeypatch.setattr(pre_render, "_section",
                            lambda: {"render_display": mode})

    return _set


def _render_rows(rows):
    return [r[1] for r in rows
            if str(r[1].get("event_detail") or "").startswith("render_display")]


# The seam helper: drives the SAME capture the `rows` fixture installed, so a
# test sees the render-display row and the delivery row in one list.
@pytest.fixture
def seam(monkeypatch, tmp_path, rows):
    _n = {"i": 0}

    def _run(**kw):
        body = kw.get("body", MAIN_BODY)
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
        # the suite's canonical fixture patches canonical's OWN reader; point it
        # at this test's store so the persisted-row rewrite is measurable here
        monkeypatch.setattr(canonical_mod, "_state_db_path", lambda: db)
        monkeypatch.setattr(decisions_mod, "_store_path",
                            lambda: str(tmp_path / "decisions.jsonl"))
        state_mod.clear()
        reg.reset_decided_for_tests()
        pre_render.clear_state()
        render = kw.get("render", RENDER)
        if render:
            pre_render.note_envelope(SESSION, render)
        decision = kw.get("decision") or _decision(body)

        class _Orch:
            @staticmethod
            def on_transform_llm_output(**_kw):
                return DRAFT

        monkeypatch.setattr(reg, "orchestration", _Orch)
        monkeypatch.setattr(reg, "_decide", lambda _f: decision)

        out = reg.on_transform_llm_output(response_text=DRAFT,
                                          session_id=SESSION, model="m1")
        return (out if isinstance(out, str) else DRAFT), db

    return _run


# --------------------------------------------------------------------------- T1
def test_t1_off_unset_and_junk_ship_todays_bytes(monkeypatch, seam, rows):
    """Byte-identical, compared as sha256 — a "looks the same" diff is not a pin.

    M97: the RETIRED words `pointer` and `parallel` are junk now and resolve to
    `off`, so a stale profile config cannot start shipping a block.
    """
    for mode in (None, "off", "junk", 0, 1, True, ["parallel"], "pointer",
                 "parallel"):
        rows.clear()
        out, _db_path = seam(knob_mode=mode)
        assert out == MAIN_BODY, (mode, out[:200])
        assert hashlib.sha256(out.encode()).hexdigest() == \
            hashlib.sha256(MAIN_BODY.encode()).hexdigest()
        assert "RENDER/1" not in out, (mode, "no block may open a render header")
        # one row, and it says the display stayed off/today
        got = _render_rows(rows)
        assert len(got) == 1, (mode, got)
        assert got[0]["event_detail"] == "render_display_skipped"
        assert got[0]["reason"] in ("knob_off", "no_material")


def test_t1b_junk_values_never_arm_the_display(monkeypatch):
    for val in (None, 0, 1, True, False, "", "  ", "on", "yes", "PARALLEL!",
                "pointer", "parallel", "POINTER", "full", 3.5, [], {}):
        monkeypatch.setattr(pre_render, "_section",
                            lambda v=val: {"render_display": v})
        assert pre_render.render_display() == "off", val

    def _boom():
        raise RuntimeError("unreadable config")

    monkeypatch.setattr(pre_render, "_section", _boom)
    assert pre_render.render_display() == "off"


# --------------------------------------------------------------------------- T2
def test_t2_banner_level_appends_no_block_and_no_render_text(knob, rows):
    """M97: `banner` is the lane's banner LINE only — no block is built here.

    The line itself is composed by the turn record (`compose_line`), so this
    picker must return NOTHING: no header, not one byte of the render.
    """
    knob("banner")
    pre_render.note_envelope(SESSION, RENDER)
    decision = _decision()
    picked = reg._render_display_for(MAIN_BODY, decision, SESSION)
    section = str(picked["section"])

    out = MAIN_BODY + section

    assert pre_render.lane_level("uncensored") == "banner"
    assert picked["mode"] == "banner"
    assert picked["reason"] == "banner_level"
    assert section == "", section
    assert out == MAIN_BODY
    # NOT ONE BYTE of the render rides the banner level
    assert "compile with gcc" not in out
    assert "\u00b7 router \u00b7" not in out
    assert "RENDER/1" not in out
    got = _render_rows(rows)
    assert len(got) == 1
    assert got[0]["event_detail"] == "render_display_skipped"
    assert got[0]["reason"] == "banner_level"


# --------------------------------------------------------------------------- T3
def test_t3_render_is_the_whole_body_then_the_framed_block(seam, rows):
    """M97: `render` appends the ONE block — framed header, material, banner line.

    The body is an exact prefix; the block is the LAST bytes; every line of it
    opens with the Telegram quote bar (a blank framed line carries U+200B).
    """
    out, _db = seam(knob_mode="render")

    expected = MAIN_BODY + reg.RENDER_SECTION_SEP + frame.lane_block(
        RENDER, "**HERMES-ROUTER BANNER/1** · **shadow-self (uncensored)**"
        " · tok 0/0 · $0.0000*", HEADER)
    assert out == expected
    # the body is an EXACT prefix: nothing rewritten, reflowed or reordered
    assert out[:len(MAIN_BODY)] == MAIN_BODY
    assert out.count(MAIN_BODY) == 1
    block = out[len(MAIN_BODY) + len(reg.RENDER_SECTION_SEP):]
    assert block.startswith(frame.FRAME_BAR + HEADER)
    assert all(ln.startswith(frame.FRAME_BAR) for ln in block.split("\n"))
    assert "compile with gcc" in out
    got = _render_rows(rows)
    assert len(got) == 1 and got[0]["event_detail"] == "render_display"
    assert got[0]["mode"] == "render" and got[0]["shown"] == 1
    assert got[0]["body_chars"] == len(MAIN_BODY)


# --------------------------------------------------------------------------- T4
BIG = 23175


def _big_render(total=BIG):
    """A render of EXACTLY `total` chars with no trailing newline."""
    head = "the lane worked it end to end:\n"
    return head + ("x" * (total - len(head)))


def test_t4_a_23175_char_render_ships_whole(monkeypatch, rows):
    knob = lambda: {"render_display": "render"}  # noqa: E731
    monkeypatch.setattr(pre_render, "_section", knob)
    render = _big_render()
    assert len(render) == BIG
    pre_render.note_envelope(SESSION, render)

    picked = reg._render_display_for(MAIN_BODY, _decision(), SESSION)
    out = MAIN_BODY + str(picked["section"])

    # the whole render, framed byte for byte — and exactly once
    assert _framed(render) in out
    assert out.count(_framed(render)) == 1
    assert len(out) >= BIG
    # no truncation marker of any shape
    for marker in ("\u2026", "[\u2026", "chars shown", "chars omitted", "omitted",
                   "truncated", "snip"):
        assert marker not in out, marker
    got = _render_rows(rows)
    assert got[0]["render_chars"] == BIG
    assert got[0]["shown_chars"] == got[0]["render_chars"] == BIG


# --------------------------------------------------------------------------- T5
def test_t5_the_block_is_countable_and_ends_the_bytes(seam, rows):
    out, _db = seam(knob_mode="render")

    got = _render_rows(rows)
    # M103/M105: the flags are truthful, one per end of the block — the
    # RENDER/1 header opens it (1); the banner line closes it, and the lane
    # label fallback makes it always present.
    assert got[0]["banner_open"] == 1
    assert got[0]["banner_close"] == 1
    # the block literally opens ONE RENDER/1 header ...
    assert out.count(HEADER) == 1
    assert out.count("RENDER/1") == 1
    # ... and it is the LAST bytes: nothing of main's follows the frame
    assert out.endswith(frame.lane_block(
        RENDER, "**HERMES-ROUTER BANNER/1** · **shadow-self (uncensored)**"
        " · tok 0/0 · $0.0000*", HEADER))
    # the section names the lane, so no stretch of unc text is unattributed
    assert "shadow-self" in out[len(MAIN_BODY):]


def test_t5b_the_header_is_the_only_border_and_every_line_is_framed(seam, rows):
    """M97: the rule-only band is gone — ONE RENDER/1 header, and the bar.

    Every line of the block opens with the Telegram quote bar, so the reader
    sees at a glance which bytes are the router's; no `\u2500\u2500\u2500` rule survives.
    """
    out, _db = seam(knob_mode="render")

    block = out.split(reg.RENDER_SECTION_SEP, 1)[1]
    assert block.split("\n")[0] == frame.FRAME_BAR + HEADER
    assert all(ln.startswith(frame.FRAME_BAR) for ln in block.split("\n"))
    assert out.count("RENDER/1") == 1
    assert "\u2500\u2500\u2500" not in out


def test_t5c_section_overhead_is_at_most_160_chars():
    """M97: the fixed cost of a block is the separator + ONE framed header."""
    overhead = len(reg.RENDER_SECTION_SEP) + len(frame.FRAME_BAR + HEADER)
    assert overhead <= 160
    # the frame's per-line cost is the bar alone — 2 chars, never a band
    assert len(frame.FRAME_BAR) == 2


# --------------------------------------------------------------------------- T6
def test_t6_body_is_already_the_render_is_skipped(knob, rows):
    knob("render")
    pre_render.note_envelope(SESSION, RENDER)
    picked = reg._render_display_for(RENDER, _decision(RENDER), SESSION)

    assert picked["section"] == ""
    got = _render_rows(rows)
    assert len(got) == 1
    assert got[0]["event_detail"] == "render_display_skipped"
    assert got[0]["reason"] == "body_is_material"


def test_t6b_a_lane_body_carrying_the_render_plus_a_banner_is_skipped(knob, rows):
    knob("render")
    pre_render.note_envelope(SESSION, RENDER)
    body = RENDER.rstrip() + "\n\n\u00b7 router \u00b7 impulse (decision) \u00b7 endpoint: lane"
    picked = reg._render_display_for(body, _decision(body), SESSION)

    assert picked["section"] == ""
    assert _render_rows(rows)[-1]["reason"] == "body_is_material"


# --------------------------------------------------------------------------- T7
def test_t7_empty_body_is_skipped(knob, rows):
    knob("render")
    for body in ("", "   \n  "):
        picked = reg._render_display_for(body, _decision(""), SESSION)
        assert picked["section"] == ""
    got = _render_rows(rows)
    assert [r["reason"] for r in got] == ["body_empty", "body_empty"]
    assert got[0]["event_detail"] == "render_display_skipped"


# --------------------------------------------------------------------------- T8
def test_t8_no_render_this_turn_is_skipped_and_appends_nothing(seam, rows):
    out, _db = seam(knob_mode="render", render="")

    assert out == MAIN_BODY
    got = _render_rows(rows)
    assert len(got) == 1
    assert got[0]["event_detail"] == "render_display_skipped"
    assert got[0]["reason"] == "no_material"


def test_t8b_an_earlier_turns_render_is_not_this_turn(seam, rows):
    pre_render.note_envelope(SESSION, RENDER)  # stored at turn 4
    out, _db = seam(knob_mode="render", render="")
    # `seam` clears the envelope, so re-stamp at a DIFFERENT turn for the real
    # check: the stored turn must not match the read turn.
    pre_render._ENV.clear()
    pre_render._ENV[SESSION] = {"turn": 3, "render": RENDER, "chars": len(RENDER)}

    assert out == MAIN_BODY
    picked = reg._render_display_for(MAIN_BODY, _decision(), SESSION)
    assert picked["section"] == ""


# --------------------------------------------------------------------------- T9
def test_t9_an_exception_in_the_builder_ships_the_body_unchanged(
        knob, rows, monkeypatch):
    knob("render")
    pre_render.note_envelope(SESSION, RENDER)

    def _boom(*_a, **_kw):
        raise RuntimeError("section builder exploded")

    monkeypatch.setattr(reg, "_lane_section_text", _boom)

    picked = reg._render_display_for(MAIN_BODY, _decision(), SESSION)

    assert picked["section"] == ""
    got = _render_rows(rows)
    assert len(got) == 1
    assert got[0]["event_detail"] == "render_display_skipped"
    assert got[0]["reason"] == "exception"
    # and the seam ships main's bytes untouched
    out = MAIN_BODY  # `_render_display_for` returned no section to join
    assert out == MAIN_BODY
    assert hashlib.sha256(out.encode()).hexdigest() == \
        hashlib.sha256(MAIN_BODY.encode()).hexdigest()


# -------------------------------------------------------------------------- T10
def test_t10_the_persisted_assistant_row_is_mains_body_only(seam, monkeypatch):
    """The section is delivery-surface bytes. History must not inherit it."""
    out, db = seam(knob_mode="render")

    assert (frame.FRAME_BAR + HEADER) in out  # the reader DID get the block

    conn = sqlite3.connect(db)
    try:
        row = conn.execute(
            "SELECT content FROM messages WHERE role = 'assistant'"
            " ORDER BY id DESC LIMIT 1").fetchone()
    finally:
        conn.close()

    assert row is not None
    persisted = str(row[0] or "")
    assert "RENDER/1" not in persisted
    assert frame.FRAME_BAR not in persisted
    assert "compile with gcc" not in persisted
    assert persisted == MAIN_BODY, persisted
    # and the delivered bytes really are longer than what history kept
    assert len(out) > len(persisted)


# -------------------------------------------------------------------------- T11
def test_t11_delivered_source_is_main_plus_render_when_appended(seam, rows):
    _out, _db = seam(knob_mode="render")

    decided = [r[1] for r in rows
               if r[1].get("event_detail") == "delivery_decision"]
    assert len(decided) == 1
    row = decided[0]
    assert row["delivered_source"] == dd.SOURCE_MAIN_RENDER == "main+render"
    assert row["render_shown"] == "render"
    assert row["render_chars"] == len(RENDER)
    assert row["render_sha"] == hashlib.sha256(
        RENDER.encode("utf-8")).hexdigest()


def test_t11b_banner_level_keeps_the_underlying_source(seam, rows):
    """M97: `banner` names no render — the row still says main's bytes."""
    out, _db = seam(knob_mode="banner")

    assert out == MAIN_BODY
    row = [r[1] for r in rows
           if r[1].get("event_detail") == "delivery_decision"][0]
    assert row["delivered_source"] == dd.SOURCE_MAIN
    assert row["render_shown"] == "off"


def test_t11c_off_records_render_shown_off(seam, rows):
    out, _db = seam(knob_mode=None)

    assert out == MAIN_BODY
    row = [r[1] for r in rows
           if r[1].get("event_detail") == "delivery_decision"][0]
    assert row["delivered_source"] == dd.SOURCE_MAIN
    assert row["render_shown"] == "off"


# -------------------------------------------------------------------------- T12
def test_t12_knob_shape_and_no_length_knob():
    assert pre_render.KNOB_RENDER_DISPLAY == "render_display"
    assert pre_render.DEFAULT_RENDER_DISPLAY == "off"
    assert set(pre_render.RENDER_DISPLAY_MODES) == {"off", "banner", "render", "envelope"}
    assert pre_render.DEFAULT_LANE_DISPLAY == "off"
    src = open(os.path.join(PLUGIN_DIR, "pre_render.py"), encoding="utf-8").read()
    # a cap knob is the one thing this commit exists to rule out
    assert "render_display_max" not in src
    assert "render_display_limit" not in src
    for mode in ("off", "banner", "render", "envelope"):
        assert pre_render.RENDER_DISPLAY_MODES.count(mode) == 1
    # the retired vocabulary is gone from the table
    for retired in ("pointer", "parallel"):
        assert retired not in pre_render.RENDER_DISPLAY_MODES


# -------------------------------------------------------------------------- T13
def test_t13_builds_after_the_receipt_and_joins_after_the_composer():
    src = open(os.path.join(PLUGIN_DIR, "gate", "registration.py"),
               encoding="utf-8").read()

    assert src.count("def _render_display_for(") == 1
    # M97: ONE block builder for every lane; the M70-only name is gone
    assert src.count("def _lane_section_text(") == 1
    assert src.count("def _render_section_text(") == 0
    build = src.index("_rd = _render_display_for(")
    join = src.index("final = str(_rd_base or \"\") + _render_section")
    # after the settled body: decision bytes, citation, banner fold, M69 receipt
    assert src.index("final = _delivered_bytes(") < build
    assert src.index("_attach_element_citation(") < build
    assert src.index("_fx = _tr_fx.compose_onto_delivery(") < build
    assert src.index("_receipt_body = _attach_work_receipt(") < build
    # the section is joined AFTER the visibility composer (which appends at the
    # END and rstrips) so the closing banner ends the delivered bytes, and
    # BEFORE the record/settle so those record the bytes the user read.
    assert src.index("_composed = _tr_vis.compose_onto(") < join
    assert join < src.index("_tr_rec.record_turn(")
    assert join < src.index('event_detail="shipped_bytes"')
    # `settle_delivery` sits EARLIER (it reconciles the turn row from the body
    # the decision named); the appendix cannot change whether that body was
    # empty or suppressed, so it is not joined before it.
    assert src.index("_composed = _tr_vis.compose_onto(") > \
        src.index("_prov.settle_delivery(")
    # exactly one row per turn, at either outcome
    assert src.count("_render_display_row(") == 3   # def + 2 call sites
