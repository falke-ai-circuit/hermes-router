"""M04B-04 — pre_render prose labels are not EMIT-ENVELOPE schema violations.

The pre_render lane (compose group `uncensored`) carries the renderer's
free-form prose. A `▌**LABEL**` heading outside the uncensored vocabulary is a
render paragraph heading, not a field: `project_block` demotes it into BODY as
`LABEL: value` (M01B-25) and the block ships unchanged — no
`emit_schema_violation` row (orchestrator profile had 228 such rows since
v6.35.3: Artefact 80, Board 65, Repo 65, Cleanup 18, while lane_block_schema
was ok=1 2076/2076). The decision lane keeps the violation record.

When NOT to use: this pins the pre_render carve-out only; the demotion
mechanics themselves live in tests/emit_schema/test_m03_07_projection.py.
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

from hermes_router import pre_render as pr  # noqa: E402
from hermes_router.kernel.schema import envelope as ee  # noqa: E402
from hermes_router.kernel.schema import fields as ef  # noqa: E402
from hermes_router.pipeline.emit import inject as ui  # noqa: E402

SID = "m04b04-prose-labels"
# The four heading labels measured in the 228 orchestrator emit_schema_violation rows.
PROSE = ("\u258c**Artefact** /opt/data/tmp/x.md\n"
         "\u258c**Board** 3 rows\n"
         "\u258c**Repo** hermes_router\n"
         "\u258c**Cleanup** none\n")
RENDER = "\u258c**LIMITS** none\n" + PROSE + "\u258c**BODY**\nthe render prose\n"


@pytest.fixture()
def _clean(monkeypatch):
    ui.reset_state()
    pr.clear_state()
    monkeypatch.setattr(ui, "_section",
                        lambda: {"emit_inject_enabled": True,
                                 "emit_inject_max_chars": 8000})
    monkeypatch.setattr(pr, "_turn_id", lambda sid: 7)
    yield
    ui.reset_state()
    pr.clear_state()


def _rows():
    out = []

    def _log(phase, **kw):
        out.append((phase, kw))

    return out, _log


def test_pre_render_prose_headings_are_not_violations():
    env = ee.build_lane("pre_render", [RENDER])
    assert env["delivery"]["schema_ok"] == 1, env["delivery"]
    assert env["delivery"]["violations"] == [], env["delivery"]
    blk = env["block"]
    # the headings are demoted into BODY text, glyph stripped, text kept
    assert "\u258c**Artefact**" not in blk
    assert "Artefact: /opt/data/tmp/x.md" in blk
    for lab in ("Board", "Repo", "Cleanup"):
        assert lab not in env["fields"], sorted(env["fields"])
    n, errs = ef.check("pre_render", blk)
    assert n > 0 and errs == [], errs


def test_inject_emits_no_violation_rows_for_pre_render_headings(_clean):
    rows, log = _rows()
    pr.note_lane_material(SID, "uncensored", RENDER,
                          trigger="flagged", kind="render")
    req = {"messages": [{"role": "user", "content": "ask"}]}
    assert ui.inject_turn_emit(req, SID, turn_id=7,
                               seam="llm_request", log=log) == 1
    viol = [kw for _p, kw in rows
            if kw.get("event_detail") == "emit_schema_violation"
            and kw.get("lane") == "pre_render"]
    assert viol == [], viol
    srow = [kw for _p, kw in rows
            if "fields" in kw and kw.get("lane") == "pre_render"]
    assert srow and srow[-1]["ok"] == 1
    assert "schema" in srow[-1]


def test_decision_lane_still_records_undeclared_labels():
    env = ee.build_envelope("decision",
                            ["\u258c**TAKE** move\n"
                             "\u258c**DECISION.GOAL** g\n"
                             "\u258c**DECISION.TASK** t\n"
                             "\u258c**NEEDS-REVIEW.** x\n"])
    assert env["delivery"]["schema_ok"] == 0, env["delivery"]
    assert "undeclared:NEEDS-REVIEW." in env["delivery"]["violations"], \
        env["delivery"]
