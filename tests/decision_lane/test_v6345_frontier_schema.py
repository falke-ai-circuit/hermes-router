"""v6.34.5 — the frontier lane reaches the SAME schema as every other lane.

G3a  the frontier note path composes the advisory (the import resolved from
     the `gate` package — `.features` was a wrong-depth import swallowed by
     the fail-open except, so the advisory was noted RAW). The except now
     writes one `emit_fields_import_failed lane=frontier` row.
G3b  a frontier answer that matches none of the declared shapes is wrapped as
     ONE declared field (`▌**BODY** <frame-stripped text>`) — never prose-
     silent. Frontier compose path only; other lanes unchanged.
G3c  the unified injector writes ONE `lane_block_schema lane=<lane> fields=<N>
     ok=<1|0>` row per block that lands in the carrier.
"""
from __future__ import annotations

import os
import sys

PLUGIN_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PARENT_DIR = os.path.dirname(PLUGIN_DIR)
for _p in (PLUGIN_DIR, PARENT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pytest  # noqa: E402

import hermes_router as plugin  # noqa: E402
from hermes_router import anchor_exec, decision_midturn  # noqa: E402
from hermes_router import debug_banner as DB  # noqa: E402
from hermes_router import frames  # noqa: E402
from hermes_router import pre_render as pr  # noqa: E402
from hermes_router import router_core  # noqa: E402
from hermes_router.core import state  # noqa: E402
from hermes_router.kernel.schema import fields as ef  # noqa: E402
from hermes_router.pipeline.emit import inject as ui  # noqa: E402

SID = "v6345-frontier-schema"
ASK = "R34-12 dispatch: implement item 8 and commit."
PROSE = (
    "The proposal is workable but the risk sits in the migration step: the "
    "shared config is rewritten in place, so a partial failure leaves a "
    "half-migrated state. Mitigate by writing a copy first and verifying "
    "before swapping.")


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    ui.reset_state()
    pr.clear_state()
    monkeypatch.setattr(ui, "_section",
                        lambda: {"emit_inject_enabled": True,
                                 "emit_inject_max_chars": 8000})
    yield
    ui.reset_state()
    pr.clear_state()


def _drive_frontier_execution(monkeypatch, answer, sid=SID):
    """Drive the REAL on_llm_execution PRE frontier note path."""
    rows = []
    monkeypatch.setattr(plugin, "_log_route",
                        lambda phase, event_detail="", **kw: rows.append(
                            (phase, event_detail, dict(kw))), raising=True)
    monkeypatch.setattr(DB, "_banner_section", lambda: {"debug_banner": 1},
                        raising=True)
    monkeypatch.setattr(DB, "park_anchor_banner", lambda *a, **k: None,
                        raising=True)
    monkeypatch.setattr(_pend, "peek_pending_swap",
        lambda sid: {"task_id": "t-12", "route_id": "r-12",
                     "mode": "consult", "endpoint": None}, raising=True)
    monkeypatch.setattr(decision_midturn, "flush_and_scan",
                        lambda sid, req: [], raising=True)
    monkeypatch.setattr(anchor_exec, "advisory_char_budget", lambda: 8000,
                        raising=True)
    state.advance_turn_identity(sid, ASK)
    env = {"kind": "orientation", "answer": answer, "producer": "p",
           "route_id": "r-12", "limitations": "", "model": "m", "cost": 0.0}
    monkeypatch.setattr(anchor_exec, "maybe_execute_anchored",
                        lambda sid, req: ("done", dict(env)), raising=True)
    seen = {}

    def _next(req):
        seen["msgs"] = [dict(m) for m in req.get("messages") or []]
        return "RESULT"

    out = plugin.on_llm_execution(
        request={"messages": [{"role": "user", "content": ASK}]},
        next_call=_next, session_id=sid)
    return out, seen, rows


def _carrier(msgs):
    marker = frames.platform_rule_marker(frames.EMIT_ENVELOPE_RULE_ID)
    got = [str(m.get("content") or "") for m in msgs
           if marker in str(m.get("content") or "")]
    return got[0] if got else ""


# ---------------------------------------------------------------------------
# G3a — the frontier note path composes (import depth + fail-loud row)
# ---------------------------------------------------------------------------

def test_g3a_frontier_note_path_notes_a_composed_block(monkeypatch):
    """The note path must hand the store a COMPOSED block, never the raw
    advisory (the wrong-depth `.features` import swallowed by except shipped
    the raw HS_ORIENTATION frame at HEAD~1)."""
    sid = SID + "-g3a"
    out, seen, rows = _drive_frontier_execution(monkeypatch, PROSE, sid)
    assert out == "RESULT"
    rec = pr.read_lane_material(sid, "frontier", turn_bound=False)
    noted = str(rec.get("text") or "")
    assert noted
    parsed = ef.parse_fields(noted)
    assert len(parsed) >= 1, noted[:200]
    assert "\u258c**BODY**" in noted, noted[:200]
    # the raw frame never reaches the store
    assert "HIGHER-SELF ORIENTATION TURN" not in noted
    assert "MESSAGE FROM YOUR HIGHER SELF" not in noted
    # the delivered carrier carries the same composed field block
    carrier = _carrier(seen.get("msgs") or [])
    assert carrier, "the unified carrier must carry the frontier block"
    assert "\\u258c**BODY**" in carrier or "\u258c**BODY**" in carrier
    assert not [r for r in rows if r[1] == "emit_fields_import_failed"]


def test_g3a_import_failure_writes_a_row_not_silence(monkeypatch):
    """The except keeps the block alive but is no longer silent: one
    `emit_fields_import_failed lane=frontier` row."""
    import builtins

    real_import = builtins.__import__

    def _boom(name, globals=None, locals=None, fromlist=(), level=0):
        if "emit_fields" in str(fromlist or ()) and level:
            raise ImportError("simulated emit_fields import failure")
        return real_import(name, globals, locals, fromlist, level)

    sid = SID + "-g3a-boom"
    monkeypatch.setattr(builtins, "__import__", _boom)
    out, _seen, rows = _drive_frontier_execution(monkeypatch, PROSE, sid)
    assert out == "RESULT"  # fail-open: the schema never costs a block
    failed = [r for r in rows if r[1] == "emit_fields_import_failed"]
    assert failed, [r[1] for r in rows]
    assert failed[0][2].get("lane") == "frontier"


# ---------------------------------------------------------------------------
# G3b — a frontier block is never prose-silent
# ---------------------------------------------------------------------------

def test_g3b_prose_answer_is_wrapped_as_one_body_field():
    adv = frames.orientation_advisory("p", "r-1", PROSE, model="m1")
    out = ef.compose("frontier", adv)
    parsed = ef.parse_fields(out)
    assert len(parsed) >= 1, out[:200]
    assert PROSE in out
    # M03-13 Shape B (§4.1, R4 in field form): a required field the lane did
    # not fill is the value `none` — the prose-only answer carries TAKE none +
    # LIMITS none + the BODY section, and validates ok=1.
    assert ef.fields_dict(out)["TAKE"] == "none"
    assert ef.fields_dict(out)["LIMITS"] == "none"
    assert "HIGHER-SELF" not in out and "MESSAGE FROM YOUR HIGHER SELF" not in out
    assert ef.validate("frontier", out) == []
    n, errs = ef.check("frontier", out)
    assert n >= 2 and errs == [], (n, errs)
    assert ef.schema_token(out) == "EMIT-ENVELOPE/2"
    assert "\u258c**BODY**\n" + PROSE in out
    assert ef.compose("frontier", out) == out


def test_g3b_multiline_prose_wraps_once_and_stays_idempotent():
    multi = PROSE + "\nSecond paragraph stays body-verbatim.\nThird line."
    out = ef.compose("frontier", multi)
    assert "Second paragraph stays body-verbatim." in out
    assert out.count("**BODY**") == 1
    assert ef.compose("frontier", out) == out
    assert ef.check("frontier", out)[1] == []


def test_g3b_shaped_frontier_answer_is_unchanged():
    shaped = ("Practitioner: check the config path.\n"
              "Skeptic: the shared writer is the risk.\n"
              "synthesis: write a copy before swapping.")
    out = ef.compose("frontier", shaped)
    d = ef.fields_dict(out)
    assert d["FRONTIER.POV.PRACTITIONER"].startswith("check the config")
    assert d["FRONTIER.POV.SKEPTIC"].startswith("the shared writer")
    assert d["TAKE"] == "write a copy before swapping."
    assert "BODY" not in d  # no prose fallback when the shapes matched


def test_g3b_other_lanes_are_not_wrapped():
    prose = "a plain advisory sentence"
    # M03-05E P3: compose stamps the header schema token on EVERY lane's block.
    # The prose itself stays verbatim and is NOT wrapped in a BODY field marker —
    # only the frontier prose fallback (G3b) wraps.
    for ln in ("decision", "uncensored"):
        out = ef.compose(ln, prose)
        assert ef.schema_token(out) == "EMIT-ENVELOPE/2", (ln, out)
        assert out == "[EMIT-ENVELOPE/2]\n" + prose, (ln, out)
        assert "**BODY**" not in out, (ln, out)


# ---------------------------------------------------------------------------
# G3c — one compliance row per block in the carrier
# ---------------------------------------------------------------------------

def test_g3c_lane_block_schema_row_per_block(monkeypatch):
    rows = []
    monkeypatch.setattr(pr, "_turn_id", lambda sid: 7)
    frontier_ok = ("\u258c**TAKE** write a copy first\n"
                   "\u258c**LIMITS** local verification only")
    pr.note_lane_material(SID + "-g3c", "frontier", frontier_ok,
                          trigger="orientation")
    pr.note_lane_material(SID + "-g3c", "decision", "plain advisory prose",
                          trigger="midturn")
    req = {"messages": [{"role": "user", "content": ASK}]}
    n = ui.inject_turn_emit(req, SID + "-g3c", turn_id=7, seam="llm_request",
                            log=lambda phase, event_detail="", **kw: rows.append(
                                (phase, event_detail, dict(kw))))
    assert n == 1
    schema_rows = [r for r in rows if r[1] == "lane_block_schema"]
    assert len(schema_rows) == 2, schema_rows
    by_lane = {r[2]["lane"]: r[2] for r in schema_rows}
    assert by_lane["frontier"]["fields"] >= 1
    assert by_lane["frontier"]["ok"] == 1
    # a block with zero field lines is measured, not silently passed
    # (decision + trigger=midturn is attributed as the `midturn` emit lane)
    assert by_lane["midturn"]["fields"] == 0
    assert by_lane["midturn"]["ok"] == 0
    # v6.34.6 gate criterion 4: the row proves WHICH call carried the block
    # and WHICH seam — turn_id, call_ordinal, seam (+ session).
    for row in schema_rows:
        assert row[2]["turn_id"] == 7
        assert isinstance(row[2]["call_ordinal"], int)
        assert row[2]["call_ordinal"] >= 1
        assert row[2]["seam"] == "llm_request"
        assert row[2]["session"] == SID + "-g3c"


def test_g4a_lane_block_schema_carries_seam_on_llm_execution(monkeypatch):
    """The same row on the llm_execution seam names that seam (not PRE's)."""
    rows = []
    monkeypatch.setattr(pr, "_turn_id", lambda sid: 9)
    pr.note_lane_material(SID + "-g4a-exec", "frontier",
                          "Practitioner: check the path.", trigger="orientation")
    req = {"messages": [{"role": "user", "content": ASK}]}
    n = ui.inject_turn_emit(req, SID + "-g4a-exec", turn_id=9,
                            seam="llm_execution", log=lambda phase,
                            event_detail="", **kw: rows.append(
                                (phase, event_detail, dict(kw))))
    assert n == 1
    schema_rows = [r for r in rows if r[1] == "lane_block_schema"]
    assert len(schema_rows) == 1, schema_rows
    row = schema_rows[0][2]
    assert row["seam"] == "llm_execution"
    assert row["turn_id"] == 9
    assert row["call_ordinal"] >= 1

from hermes_router.pipeline.route import pending as _pend  # noqa: E402,F401  M04-07D patch redirect
