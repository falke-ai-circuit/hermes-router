"""M03-05E — canary defect pins.

DEFECT 1 (FRONTIER-TOKEN): every lane x seam that ships a block carries the
schema token on its first line and on its `lane_block_schema` row.
DEFECT 2 (FORK-NOTE-PAIR): decision midturn fork-note blocks always carry
DECISION.GOAL / DECISION.TASK (value `none` when the envelope has neither)
so the block validates ok=1 and still ships when the pair is missing.
"""
from __future__ import annotations

import os
import sys

PLUGIN_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PARENT_DIR = os.path.dirname(PLUGIN_DIR)
for _p in (PLUGIN_DIR, PARENT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from hermes_router import anchor_exec as ax  # noqa: E402
from hermes_router import decision_midturn as dmt  # noqa: E402
from hermes_router.kernel.schema import envelope as ee  # noqa: E402
from hermes_router.kernel.schema import fields as ef  # noqa: E402
from hermes_router.pipeline.emit import inject as ui  # noqa: E402

TOKEN = "EMIT-ENVELOPE/2"


def _row_recorder():
    rows = []

    def log(phase, event_detail="", **kw):
        rows.append((phase, event_detail, dict(kw)))

    return rows, log


def _row_for(lane, block, seam):
    rows, log = _row_recorder()
    ui.emit_block_row(log, "m03-05e", lane, block, seam=seam, trigger="test",
                      turn_id=1, call_ordinal=1)
    got = [kw for _p, ev, kw in rows if ev == "lane_block_schema"]
    assert got, rows
    return got[0]


def test_frontier_pre_row_carries_schema_token():
    raw = ax.frontier_pre_block("why did the audit fail", "orientation")
    env = ee.build_lane("frontier", raw, {})
    block = env["block"]
    assert ef.schema_token(block) == TOKEN
    assert block.splitlines()[0].endswith("]")
    assert TOKEN in block.splitlines()[0]
    n, errs = ef.check("frontier", block)
    assert n == 2 and errs == [] and (n > 0 and not errs)
    row = _row_for("frontier", block, "llm_execution")
    assert row["schema"] == TOKEN and row["ok"] == 1 and row["fields"] == 2


def test_frontier_consult_row_carries_schema_token():
    lines = ["\u258c**READ** why did the audit fail",
             "\u258c**TAKE** check the audit trail",
             "\u258c**LIMITS** none",
             "\u258c**DIALS** scope=+0.2; rigour=+0.7"]
    for v in ("PRACTITIONER", "OUTSIDER", "SKEPTIC", "WORLD-KNOWLEDGE",
              "PERSON"):
        lines.append("\u258c**FRONTIER.POV.%s** note" % v)
    for v in ("EXPLORER", "VERIFIER", "SKEPTIC", "OPERATOR"):
        lines.append("\u258c**FRONTIER.CLAIM.%s** 0.6 | note" % v)
    lines.append("\u258c**FRONTIER.GATES** precedent=0 consequence=1")
    env = ee.build_lane("frontier", "\n".join(lines), {})
    block = env["block"]
    assert ef.schema_token(block) == TOKEN
    n, errs = ef.check("frontier", block)
    assert n == 15 and errs == []
    row = _row_for("frontier", block, "llm_execution")
    assert row["schema"] == TOKEN and row["ok"] == 1 and row["fields"] == 15


def test_fork_note_emits_goal_task_none_and_validates_ok():
    verdict = {"choice": "opt-1", "confidence": 0.82,
               "options": [{"label": "opt-1", "p": 0.85},
                           {"label": "opt-2", "p": 0.08}]}
    env = {"ask": "why", "fork_class": "generic",
           "options": [{"label": "opt-1", "p": 0.85},
                       {"label": "opt-2", "p": 0.08}]}
    raw = dmt._render_execution_fork_note(verdict, env)
    assert "\u258c**DECISION.GOAL** none" in raw
    assert "\u258c**DECISION.TASK** none" in raw
    built = ee.build_lane("midturn", raw, {})
    block = built["block"]
    n, errs = ef.check("midturn", block)
    assert n >= 10 and errs == []
    assert "required_missing:DECISION.GOAL" not in errs
    assert "required_missing:DECISION.TASK" not in errs
    assert ef.schema_token(block) == TOKEN
    row = _row_for("midturn", block, "llm_execution")
    assert row["ok"] == 1 and row["schema"] == TOKEN
    assert row["fields"] in (10, 11, 12)
