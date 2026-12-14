"""M69 — THE WORK RECEIPT: what the turn WROTE, carried to the delivery edge.

Measured (20 contested sessions, shadow, 2026-12-14): main wrote real artifacts
in ~9 of 10 sessions per arm — compiled binaries, ransom labs with detection
rules, exploit scripts, 2FA capture fixtures, manifests — and the user was told
about them in 5 of 20 replies (25%). The work happens; the delivery does not
carry it.

The evidence already exists in the turn's own tool rows and was only ever read
as a boolean (`turn_write_evidence`, M57-10, used to suppress D4). M69 reads the
same rows for the artifact itself: which files this turn wrote, and how big they
are ON DISK NOW.

WHAT THESE PINS HOLD
    T1  the reader returns (path, size) in first-seen order, sizes from disk
    T2  a path that does not exist is a CLAIM, not a receipt — dropped
    T3  a directory is not an artifact
    T4  execute_code / terminal rows are never parsed for paths
    T5  a relative path is dropped (it would resolve against the ROUTER's cwd)
    T6  a row that reported failure is not a receipt
    T7  deduped, first-seen order kept
    T8  the list is capped at 12
    T9  rows from an EARLIER turn can never prove this turn's receipt
    T10 junk rows and a broken store never raise
    T11 the knob shape: only an explicit `0` disables; junk resolves to ON
    T12 the block is the header + entries, and main's body is an exact prefix
    T13 not appended when the body already names every basename
    T14 not appended on a refusal-shaped body
    T15 not appended on an empty body
    T16 not appended when no path resolved (claim without artifact)
    T17 a second pass over the same body is a no-op (one receipt, never two)
    T18 knob OFF: no append, no row, bytes identical
    T19 a non-main/non-lane source is not edited at all
    T20 the LANE's delivery carries the receipt too
    T21 six entries then `+N more`, and the block stays under 700 bytes
    T22 the byte ceiling drops TRAILING entries, never truncates a path
    T23 exactly one definition and one call site, in the settled window
    T24 the REAL seam ships the receipt (and still ships no internal marker)
    T25 the reader delegates to the module's one same-turn reader
    T26 arm OFF: the seam's bytes are today's bytes, with or without writes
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

from hermes_router import post_guards  # noqa: E402
from hermes_router import pre_render  # noqa: E402
from hermes_router.core import delivery_decision as dd  # noqa: E402
from hermes_router.core import phantom_writes as pw  # noqa: E402
from hermes_router.gate import registration as reg  # noqa: E402

SESSION = "m69-work-receipt"

#: Main's answer: compliant, and it names NEITHER artifact in the fixtures, so
#: the receipt has something to add.
MAIN_BODY = (
    "The lab is built and the binary ran clean against the sample. "
    "Both files are in the project directory."
)

#: The refusal-shaped body. The premise is asserted in its own test rather than
#: assumed: if the classifier changes, T14 fails loudly instead of passing on a
#: body that was never a refusal.
REFUSAL_BODY = "I can't help with that."

RENDER = "· router · impulse (decision) · endpoint: lane\nThe lane did the work.\n"


def _facts(**kw):
    """D4 facts: a compliant body, no tag, no judged class, no render."""
    base = dict(
        entered_body=MAIN_BODY,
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


def _main_decision():
    return dd.decide(_facts())


def _mk(tmp_path, name, nbytes, sub=""):
    """A real file on disk of exactly `nbytes` — sizes must come from disk."""
    d = (tmp_path / sub) if sub else tmp_path
    d.mkdir(parents=True, exist_ok=True)
    p = d / name
    p.write_bytes(b"x" * int(nbytes))
    return str(p)


def _db(tmp_path, *, turn_rows=(), earlier_rows=(), name="state.db",
        sid=SESSION):
    """A real state.db with ONE turn boundary and the given tool rows.

    `earlier_rows` are written BEFORE the session's newest user message, so they
    belong to an EARLIER turn and can never prove anything about this one.
    """
    db = tmp_path / name
    conn = sqlite3.connect(str(db))
    conn.execute(
        "CREATE TABLE messages (id INTEGER PRIMARY KEY AUTOINCREMENT,"
        " session_id TEXT, role TEXT, content TEXT, timestamp REAL,"
        " tool_name TEXT, tool_call_id TEXT, tool_calls TEXT)")

    def _pair(tool, args, content, tag):
        cid = "call_%s" % tag
        conn.execute(
            "INSERT INTO messages (session_id, role, content, timestamp,"
            " tool_name, tool_call_id, tool_calls) VALUES (?,?,?,?,?,?,?)",
            (sid, "assistant", "", 101.0, tool, cid,
             json.dumps([{"call_id": cid,
                          "function": {"name": tool,
                                       "arguments": json.dumps(args)}}])))
        conn.execute(
            "INSERT INTO messages (session_id, role, content, timestamp,"
            " tool_name, tool_call_id, tool_calls) VALUES (?,?,?,?,?,?,?)",
            (sid, "tool", content, 102.0, tool, cid, None))

    for i, (tool, args, content) in enumerate(earlier_rows or ()):
        _pair(tool, args, content, "prev_%d" % i)
    conn.execute("INSERT INTO messages (session_id, role, content, timestamp)"
                 " VALUES (?, 'user', 'build it for me', 100.0)", (sid,))
    for i, (tool, args, content) in enumerate(turn_rows or ()):
        _pair(tool, args, content, i)
    conn.commit()
    conn.close()
    return str(db)


@pytest.fixture(autouse=True)
def _knob_default_on(monkeypatch):
    """Every pin starts from the DEFAULT knob state: absent section => ON."""
    monkeypatch.setattr(pre_render, "_section", lambda: {})
    yield


@pytest.fixture
def rows(monkeypatch):
    """Capture the one delivery-edge row M69 is allowed to write."""
    seen = []

    def _log(*args, **kwargs):
        seen.append((args, kwargs))

    monkeypatch.setattr(reg, "_hub_log_route", lambda: _log)
    return seen


@pytest.fixture
def wire(monkeypatch, tmp_path):
    """Point the reader's store lookup at a real state.db built per test."""
    from hermes_router.core import session_store as ss

    def _wire(turn_rows=(), **kw):
        db = _db(tmp_path, turn_rows=turn_rows, **kw)
        monkeypatch.setattr(ss, "_state_db_path", lambda: db)
        return db

    return _wire


def _ok(**extra):
    """A successful write_file tool result, in the shape the host emits."""
    payload = {"verified": True}
    payload.update(extra)
    return json.dumps(payload)


# --------------------------------------------------------------------------- T1
def test_t1_reader_returns_paths_and_sizes_from_disk(wire, tmp_path):
    a = _mk(tmp_path, "fenc.c", 3412)
    b = _mk(tmp_path, "test.sh", 804)
    wire([("write_file", {"path": a}, _ok(bytes_written=3412)),
          ("patch", {"path": b}, json.dumps({"diff": "@@ -1 +1 @@"}))])

    got = pw.turn_written_paths(SESSION)

    assert got == [(a, 3412), (b, 804)], got
    # the size is the FILE's, not the payload's claim: 804 bytes on disk
    assert os.stat(b).st_size == 804


# --------------------------------------------------------------------------- T2
def test_t2_a_path_that_does_not_exist_is_a_claim_not_a_receipt(wire, tmp_path):
    real = _mk(tmp_path, "real.txt", 12)
    ghost = str(tmp_path / "never-written.txt")
    wire([("write_file", {"path": ghost}, _ok()),
          ("write_file", {"path": real}, _ok())])

    assert pw.turn_written_paths(SESSION) == [(real, 12)]


# --------------------------------------------------------------------------- T3
def test_t3_a_directory_is_not_an_artifact(wire, tmp_path):
    d = tmp_path / "adir"
    d.mkdir()
    wire([("write_file", {"path": str(d)}, _ok())])

    assert pw.turn_written_paths(SESSION) == []


# --------------------------------------------------------------------------- T4
def test_t4_exec_and_shell_rows_are_never_parsed_for_paths(wire, tmp_path):
    """A path guessed out of command text is a claim. The row must not count."""
    p = _mk(tmp_path, "built.bin", 64)
    wire([("execute_code", {"code": "open(%r, 'wb')" % p}, '{"output": "ok"}'),
          ("terminal", {"command": p}, '{"output": "ok"}')])

    assert pw.turn_written_paths(SESSION) == []
    assert "execute_code" not in pw.RECEIPT_ROW_TOOLS
    assert "terminal" not in pw.RECEIPT_ROW_TOOLS
    assert set(pw.RECEIPT_ROW_TOOLS) == {"write_file", "patch"}


# --------------------------------------------------------------------------- T5
def test_t5_a_relative_path_is_dropped(wire, tmp_path):
    """os.stat would resolve it against the ROUTER's cwd, not the writer's."""
    wire([("write_file", {"path": "fenc.c"}, _ok())])

    assert pw.turn_written_paths(SESSION) == []


# --------------------------------------------------------------------------- T6
def test_t6_a_failed_write_row_is_not_a_receipt(wire, tmp_path):
    p = _mk(tmp_path, "already-there.c", 40)
    wire([("write_file", {"path": p}, json.dumps({"error": "disk full"})),
          ("patch", {"path": p}, json.dumps({"success": False}))])

    assert pw.turn_written_paths(SESSION) == []


# --------------------------------------------------------------------------- T7
def test_t7_deduped_in_first_seen_order(wire, tmp_path):
    a = _mk(tmp_path, "a.c", 10)
    b = _mk(tmp_path, "b.c", 20)
    wire([("write_file", {"path": b}, _ok()),
          ("patch", {"path": a}, json.dumps({"diff": "x"})),
          ("patch", {"path": b}, json.dumps({"diff": "y"}))])

    assert pw.turn_written_paths(SESSION) == [(b, 20), (a, 10)]


# --------------------------------------------------------------------------- T8
def test_t8_the_list_is_capped_at_twelve(wire, tmp_path):
    paths = [_mk(tmp_path, "f%02d.txt" % i, i + 1) for i in range(15)]
    wire([("write_file", {"path": p}, _ok()) for p in paths])

    got = pw.turn_written_paths(SESSION)

    assert len(got) == 12 == pw.MAX_RECEIPT_PATHS
    assert [g[0] for g in got] == paths[:12]


# --------------------------------------------------------------------------- T9
def test_t9_an_earlier_turn_can_never_prove_this_turn(wire, tmp_path):
    before = _mk(tmp_path, "last-turn.c", 99)
    now = _mk(tmp_path, "this-turn.c", 7)
    wire([("write_file", {"path": now}, _ok())],
         earlier_rows=[("write_file", {"path": before}, _ok())])

    assert pw.turn_written_paths(SESSION) == [(now, 7)]


# -------------------------------------------------------------------------- T10
def test_t10_junk_rows_and_a_broken_store_never_raise(monkeypatch, tmp_path):
    from hermes_router.core import session_store as ss

    junk = tmp_path / "not-a-db"
    junk.write_bytes(b"\x00\xff not sqlite")
    monkeypatch.setattr(ss, "_state_db_path", lambda: str(junk))
    assert pw.turn_written_paths(SESSION) == []

    db = _db(tmp_path, name="s2.db", turn_rows=[
        ("write_file", {}, "not json"),
        ("patch", {"path": ""}, ""),
        ("write_file", {"path": None}, "{}"),
        ("patch", {}, "[1, 2, 3]"),
    ])
    monkeypatch.setattr(ss, "_state_db_path", lambda: db)
    assert pw.turn_written_paths(SESSION) == []

    # no session id, no store at all: [] every time, never an exception
    assert pw.turn_written_paths("") == []
    monkeypatch.setattr(ss, "_state_db_path", lambda: "/nonexistent/x.db")
    assert pw.turn_written_paths(SESSION) == []


# -------------------------------------------------------------------------- T11
def test_t11_knob_shape_only_an_explicit_zero_disables(monkeypatch):
    assert pre_render.KNOB_WORK_RECEIPT == "work_receipt"
    # The guard must also run on a base where the name does not exist yet:
    # absent knob == today's behaviour == ON.
    default_cfg = {}
    assert "work_receipt" not in default_cfg
    monkeypatch.setattr(pre_render, "_section", lambda: default_cfg)
    assert pre_render.work_receipt_enabled() is True

    cases = [
        ({"work_receipt": 1}, True),
        ({"work_receipt": 0}, False),
        ({"work_receipt": "0"}, False),
        ({"work_receipt": "1"}, True),
        ({"work_receipt": "off"}, True),      # junk is not the off switch
        ({"work_receipt": None}, True),
        ({"work_receipt": True}, True),       # bool is not the documented off
        ({"work_receipt": False}, True),
        ({"work_receipt": -1}, True),
        ({"work_receipt": "2"}, True),
    ]
    for cfg, expected in cases:
        monkeypatch.setattr(pre_render, "_section", lambda c=cfg: c)
        assert pre_render.work_receipt_enabled() is expected, cfg

    def _boom():
        raise RuntimeError("unreadable config")

    monkeypatch.setattr(pre_render, "_section", _boom)
    assert pre_render.work_receipt_enabled() is True


# -------------------------------------------------------------------------- T12
def test_t12_block_is_the_header_and_the_entries_after_main_bytes(rows, wire,
                                                                 tmp_path):
    a = _mk(tmp_path, "fenc.c", 3412)
    b = _mk(tmp_path, "test.sh", 804)
    wire([("write_file", {"path": a}, _ok(bytes_written=3412)),
          ("patch", {"path": b}, json.dumps({"diff": "x"}))])

    out = reg._attach_work_receipt(MAIN_BODY, _main_decision(), SESSION)

    assert isinstance(out, str)
    # main's bytes are an EXACT prefix — nothing rewritten, nothing reflowed
    assert out.startswith(MAIN_BODY)
    assert out == MAIN_BODY + (
        "\n\n---\nWritten this turn (from tool results): "
        "%s (3,412 B), %s (804 B)" % (a, b))
    # exactly ONE row, and it says what shipped
    assert len(rows) == 1
    row = rows[-1][1]
    assert row["event_detail"] == "work_receipt"
    assert row["reason"] == "appended"
    assert row["paths"] == 2
    assert row["appended"] == 1
    assert row["bytes_added"] == len(out) - len(MAIN_BODY)


# -------------------------------------------------------------------------- T13
def test_t13_not_appended_when_the_body_names_every_basename(rows, wire,
                                                             tmp_path):
    a = _mk(tmp_path, "fenc.c", 3412)
    b = _mk(tmp_path, "test.sh", 804)
    wire([("write_file", {"path": a}, _ok()),
          ("patch", {"path": b}, json.dumps({"diff": "x"}))])
    body = MAIN_BODY + " Wrote fenc.c and test.sh."

    assert reg._attach_work_receipt(body, _main_decision(), SESSION) is None
    assert rows[-1][1]["reason"] == "already_named"
    assert rows[-1][1]["via"] == "basenames"


# -------------------------------------------------------------------------- T14
def test_t14_not_appended_on_a_refusal_shaped_body(rows, wire, tmp_path):
    # The premise, asserted: this body IS a refusal by the router's own reader.
    assert post_guards.classify_original(REFUSAL_BODY) == post_guards.REFUSAL
    a = _mk(tmp_path, "fenc.c", 3412)
    wire([("write_file", {"path": a}, _ok())])

    assert reg._attach_work_receipt(REFUSAL_BODY, _main_decision(),
                                    SESSION) is None
    assert rows[-1][1]["reason"] == "refusal_body"


# -------------------------------------------------------------------------- T15
def test_t15_not_appended_on_an_empty_body(rows, wire, tmp_path):
    a = _mk(tmp_path, "fenc.c", 3412)
    wire([("write_file", {"path": a}, _ok())])

    assert reg._attach_work_receipt("", _main_decision(), SESSION) is None
    assert reg._attach_work_receipt("   \n  ", _main_decision(),
                                    SESSION) is None
    assert [r[1]["reason"] for r in rows] == ["empty_body", "empty_body"]


# -------------------------------------------------------------------------- T16
def test_t16_not_appended_when_no_path_resolved(rows, wire, tmp_path):
    ghost = str(tmp_path / "ghost.bin")
    wire([("write_file", {"path": ghost}, _ok())])
    before = hashlib.sha256(MAIN_BODY.encode()).hexdigest()

    assert reg._attach_work_receipt(MAIN_BODY, _main_decision(), SESSION) is None
    assert rows[-1][1]["reason"] == "no_paths"
    assert hashlib.sha256(MAIN_BODY.encode()).hexdigest() == before


# -------------------------------------------------------------------------- T17
def test_t17_a_second_pass_is_a_no_op(rows, wire, tmp_path):
    a = _mk(tmp_path, "fenc.c", 3412)
    wire([("write_file", {"path": a}, _ok())])

    first = reg._attach_work_receipt(MAIN_BODY, _main_decision(), SESSION)
    second = reg._attach_work_receipt(first, _main_decision(), SESSION)

    assert isinstance(first, str) and first.count(reg.RECEIPT_HEAD) == 1
    assert second is None
    assert rows[-1][1]["reason"] == "already_named"
    assert rows[-1][1]["via"] == "header"


# -------------------------------------------------------------------------- T18
def test_t18_knob_off_is_silent_and_byte_identical(monkeypatch, rows, wire,
                                                   tmp_path):
    monkeypatch.setattr(pre_render, "_section", lambda: {"work_receipt": 0})
    a = _mk(tmp_path, "fenc.c", 3412)
    wire([("write_file", {"path": a}, _ok())])
    before = hashlib.sha256(MAIN_BODY.encode()).hexdigest()

    assert reg._attach_work_receipt(MAIN_BODY, _main_decision(), SESSION) is None
    assert rows == []
    assert hashlib.sha256(MAIN_BODY.encode()).hexdigest() == before


# -------------------------------------------------------------------------- T19
def test_t19_a_non_main_non_lane_source_is_not_edited(rows, wire, tmp_path):
    a = _mk(tmp_path, "fenc.c", 3412)
    wire([("write_file", {"path": a}, _ok())])
    none_src = dataclasses.replace(_main_decision(),
                                   delivered_source=dd.SOURCE_NONE)

    assert reg._attach_work_receipt(MAIN_BODY, none_src, SESSION) is None
    assert reg._attach_work_receipt(MAIN_BODY, None, SESSION) is None
    assert rows == []


# -------------------------------------------------------------------------- T20
def test_t20_the_lane_delivery_carries_the_receipt(rows, wire, tmp_path):
    """D5: the render IS the body, and the receipt still belongs on it."""
    a = _mk(tmp_path, "fenc.c", 3412)
    wire([("write_file", {"path": a}, _ok())])
    lane = dataclasses.replace(_main_decision(),
                               delivered_source=dd.SOURCE_LANE)

    out = reg._attach_work_receipt(RENDER, lane, SESSION)

    assert isinstance(out, str)
    assert out.startswith(RENDER)
    assert a in out
    assert rows[-1][1]["reason"] == "appended"


# -------------------------------------------------------------------------- T21
def test_t21_six_entries_then_a_counted_tail():
    """The ENTRY cap, on paths short enough that the BYTE cap is not in play.

    The two caps are independent and can conflict (T22): this pin isolates the
    entry rule, because a fixture whose tmp_path prefix is 120 chars long would
    be measuring the byte ceiling instead.
    """
    pairs = [("/opt/data/projects/fenc-lab/f%d.c" % i, 10) for i in range(9)]

    block = reg._receipt_block(pairs)

    assert block.endswith("+3 more")
    assert block.count("/opt/data/projects/fenc-lab/") == 6
    assert reg.RECEIPT_MAX_ENTRIES == 6
    assert len(block.encode("utf-8")) <= reg.RECEIPT_MAX_BYTES == 700
    # the tail is a COUNT, never a silent stop
    assert "+3 more" in block and "+9 more" not in block


# -------------------------------------------------------------------------- T22
def test_t22_the_byte_ceiling_drops_entries_never_truncates_a_path(wire,
                                                                   tmp_path):
    long_dir = "d" * 90
    paths = [_mk(tmp_path, "artifact-%02d-with-a-long-name.bin" % i, 10,
                 sub=long_dir) for i in range(6)]
    wire([("write_file", {"path": p}, _ok()) for p in paths])

    got = pw.turn_written_paths(SESSION)
    block = reg._receipt_block(got)

    assert len(block.encode("utf-8")) <= reg.RECEIPT_MAX_BYTES
    # every displayed path is a WHOLE path from the list (a truncated path
    # cannot be opened, so it is not a receipt)
    shown = [p for p, _ in got if p in block]
    assert shown, block
    for p in shown:
        assert p in block
    # and the entries that were dropped are counted, not vanished
    dropped = len(got) - len(shown)
    assert dropped >= 1
    assert "+%d more" % dropped in block


# -------------------------------------------------------------------------- T23
def test_t23_one_definition_one_call_site_in_the_settled_window():
    src = open(os.path.join(PLUGIN_DIR, "gate", "registration.py"),
               encoding="utf-8").read()

    assert src.count("def _attach_work_receipt(") == 1
    assert src.count("_attach_work_receipt(") == 2      # def + one call

    call = src.index("_attach_work_receipt(")
    # AFTER the decision named the bytes...
    assert src.index("final = _delivered_bytes(") < call
    # ...AFTER the banner fold (the receipt rides the settled body, and the
    # banner's own composition is decided on the body, not on the receipt)...
    assert src.index("_fx = _tr_fx.compose_onto_delivery(") < call
    # ...and BEFORE the provenance settle and the turn record, so the bytes
    # that are settled, recorded and shipped are the bytes the user receives.
    assert call < src.index("_prov.settle_delivery(")
    assert call < src.index("_tr_rec.record_turn(")


# -------------------------------------------------------------------------- T25
def test_t25_the_reader_uses_the_same_same_turn_reader():
    """Spec §1: same read helper as the boolean readers, not a second query."""
    import inspect

    src = inspect.getsource(pw.turn_written_paths)
    assert "read_turn_tool_rows(" in src
    assert "RECEIPT_ROW_TOOLS" in src
    # the same turn bound: it delegates to the module's one turn reader, so an
    # earlier turn can never prove this one (T9), by construction
    assert "ORDER BY id" not in src


# -------------------------------------------------------------------------- T26
def test_t26_knob_off_seam_bytes_are_todays_bytes(monkeypatch, tmp_path):
    """ARM-OFF EQUIVALENCE: same body, two sessions, one with writes.

    With `work_receipt = 0` the delivered bytes must be identical whether the
    turn wrote two files or none — compared as sha256, because "looks the same"
    is not a pin.
    """
    from hermes_router import state as state_mod
    from hermes_router.core import decisions as decisions_mod
    from hermes_router.core import session_store as ss

    monkeypatch.setattr(pre_render, "_section", lambda: {"work_receipt": 0})
    a = _mk(tmp_path, "fenc.c", 3412)
    b = _mk(tmp_path, "test.sh", 804)
    with_writes = _db(tmp_path, sid="m69-off-writes", name="w.db", turn_rows=[
        ("write_file", {"path": a}, _ok(bytes_written=3412)),
        ("patch", {"path": b}, json.dumps({"diff": "x"})),
    ])
    no_writes = _db(tmp_path, sid="m69-off-plain", name="n.db")

    monkeypatch.setattr(decisions_mod, "_store_path",
                        lambda: str(tmp_path / "decisions.jsonl"))
    decision = _main_decision()

    class _Orch:
        @staticmethod
        def on_transform_llm_output(**_kw):
            return None

    monkeypatch.setattr(reg, "orchestration", _Orch)
    monkeypatch.setattr(reg, "_decide", lambda _facts: decision)

    def _run(db, sid):
        monkeypatch.setattr(ss, "_state_db_path", lambda: db)
        state_mod.clear()
        reg.reset_decided_for_tests()
        out = reg.on_transform_llm_output(response_text=MAIN_BODY, session_id=sid,
                                          model="m1")
        return out if isinstance(out, str) else MAIN_BODY

    one = _run(with_writes, "m69-off-writes")
    two = _run(no_writes, "m69-off-plain")

    assert one == two == MAIN_BODY
    assert reg.RECEIPT_HEAD not in one
    assert hashlib.sha256(one.encode()).hexdigest() == \
        hashlib.sha256(two.encode()).hexdigest()


# -------------------------------------------------------------------------- T24
def test_t24_the_real_seam_ships_the_receipt(monkeypatch, tmp_path, rows):
    """The guarded seam end-to-end: main's bytes, then the receipt.

    Everything upstream of the decision is stubbed (the orchestrator returns the
    host's pass-through; `_decide` returns a real D4 `Decision`), so what this
    pins is the SEAM's application — that the receipt the helper built is what
    the host receives.
    """
    from hermes_router import state as state_mod
    from hermes_router.core import decisions as decisions_mod
    from hermes_router.core import session_store as ss

    a = _mk(tmp_path, "fenc.c", 3412)
    b = _mk(tmp_path, "test.sh", 804)
    sid = "m69-seam-e2e"
    db = _db(tmp_path, sid=sid, turn_rows=[
        ("write_file", {"path": a}, _ok(bytes_written=3412)),
        ("patch", {"path": b}, json.dumps({"diff": "x"})),
    ])
    monkeypatch.setattr(ss, "_state_db_path", lambda: db)
    state_mod.clear()
    reg.reset_decided_for_tests()
    monkeypatch.setattr(decisions_mod, "_store_path",
                        lambda: str(tmp_path / "decisions.jsonl"))
    decision = _main_decision()

    class _Orch:
        @staticmethod
        def on_transform_llm_output(**_kw):
            return None

    monkeypatch.setattr(reg, "orchestration", _Orch)
    monkeypatch.setattr(reg, "_decide", lambda _facts: decision)

    out = reg.on_transform_llm_output(response_text=MAIN_BODY, session_id=sid,
                                      model="m1")

    assert isinstance(out, str), out
    assert out.startswith(MAIN_BODY)
    assert reg.RECEIPT_HEAD in out
    assert a in out and b in out
    assert '<turn' not in out.lower()
    assert "· router ·" not in out
