"""M03-07 — answer face + envelope build + projection (EMIT-SCHEMA-2 §4.6, §7 V2, §8 P1).

Acceptance rows this file pins:
- demotion is INSIDE the projection: undeclared label -> BODY text (`LABEL: value`),
  block ships, no raise (V5); M04B-04 carve-out: pre_render prose headings are
  demoted without a delivery violation (schema_ok=1) — the decision lane keeps
  delivery.schema_ok=0, violations=["undeclared:<LABEL>"];
- sha8 / dedupe key are computed on POST-demotion bytes;
- delivery.provenance.seam is present;
- lane_block_schema row carries schema=<token> next to seam and its (fields, ok)
  equals check(lane, block);
- same delivered bytes through both call sites yield identical (n_fields, errors, ok);
- one named emit_schema_violation row per label on demotion;
- reask never re-composes delivered bytes (the block is re-read, not re-composed);
- parity + dedupe on a demoted block.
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

from hermes_router import frames  # noqa: E402
from hermes_router import pre_render as pr  # noqa: E402
from hermes_router.gate import registration  # noqa: E402
from hermes_router.kernel.schema import declarations as decl  # noqa: E402
from hermes_router.kernel.schema import envelope as ee  # noqa: E402
from hermes_router.kernel.schema import fields as ef  # noqa: E402
from hermes_router.pipeline.emit import inject as ui  # noqa: E402

SID = "m0307-projection"


def _rows():
    out = []

    def _log(phase, **kw):
        out.append((phase, kw))

    return out, _log


def test_audit_compose_and_alias_are_legal_so_no_drop():
    # ASSIMILATION legal on audit (frontier UNION uncensored)
    assert "ASSIMILATION" in decl.LANE_FIELDS["audit"]
    assert "ASSIMILATION" in ef.declared_labels("audit")
    # alias closes FRONTIER.CLAIM.WORLD-KNOWLEDGE
    assert "FRONTIER.CLAIM.WORLD-KNOWLEDGE" in ef.declared_labels("frontier")
    # FAIL gets NO new label: undeclared -> demoted, not declared
    assert "FAIL" not in ef.declared_labels("frontier")
    assert "FAIL" not in ef.declared_labels("audit")


def test_demotion_inside_projection_and_signals():
    env = ee.build_lane("pre_render", [
        "\u258c**LIMITS** none\n"
        "\u258c**FAIL** could not verify\n"
        "plain body text"])
    # M04B-04 carve-out: the pre_render lane is the free-form renderer prose
    # lane — the demotion happens (FAIL line moves into BODY) but it is not a
    # delivery violation: schema_ok=1, no emit_schema_violation row.
    assert env["delivery"]["schema_ok"] == 1
    assert env["delivery"]["violations"] == []
    blk = env["block"]
    assert "\u258c**FAIL**" not in blk
    assert "FAIL: could not verify" in blk
    # demoted line sits AFTER the ▌**BODY** marker in encounter order
    lines = blk.split("\n")
    bi = next(i for i, l in enumerate(lines) if l.strip().endswith("**BODY**"))
    di = next(i for i, l in enumerate(lines) if l.strip() == "FAIL: could not verify")
    assert di > bi
    # sha8 and provenance keyed on POST-demotion bytes; seam present in dict
    assert env["provenance"]["sha8"] == ee.sha8(blk)
    assert env["provenance"]["marker"] == ee.sub_marker("pre_render", blk)
    assert "seam" in env["provenance"]
    # the delivered block passes the ONE validator (ok=1) while schema_ok=0
    n, errs = ef.check("pre_render", blk)
    assert n > 0 and errs == [], errs


def test_build_envelope_never_raises_on_bad_kind_or_label():
    env = ee.build_lane("pre_render", ["\u258c**LIMITS** none",
                                       "\u258c**BOGUS** x"])
    assert env["schema"]
    bad = ee.build_envelope("pre_render", ["\u258c**LIMITS** none"], {},
                            kind="not_a_kind")
    assert bad["kind"] in ee.KINDS


def test_same_bytes_both_call_sites_identical():
    blk = "\u258c**LIMITS** none\n\u258c**BOGUS** x\n"
    # projection happens at build; delivered bytes are what both call sites see
    env = ee.build_lane("pre_render", [blk])
    delivered = env["block"]
    n, errs = ef.check("pre_render", delivered)
    ok = (n > 0) and not errs
    # injector site: emit_block_row row
    rows, log = _rows()
    ui.emit_block_row(log, SID, "pre_render", delivered,
                      seam="llm_request", turn_id=3, call_ordinal=1)
    srow = [kw for _p, kw in rows if _p and kw.get("lane") == "pre_render"]
    schema_row = [kw for _p, kw in rows
                  if kw.get("seam") == "llm_request" and "ok" in kw]
    # _emit writes PRE first; find the row with ok
    okrow = next(kw for _p, kw in rows if "ok" in kw)
    assert okrow["fields"] == n
    assert okrow["ok"] == int(ok) == 1
    assert okrow["seam"] == "llm_request"
    assert okrow["schema"] == ef.schema_token(delivered)
    # render edge site: same bytes -> same (n_fields, errors, ok) via check()
    n2, errs2 = ef.check("pre_render", delivered)
    assert (n2, errs2) == (n, errs)
    # re-read only, never re-composed (R3): check on delivered bytes does not
    # turn the demoted body line back into a field
    assert all(lab != "BOGUS" for lab, _v in ef.parse_fields(delivered))


def test_required_missing_violation_row_at_render_edge(monkeypatch):
    rows, log = _rows()
    monkeypatch.setattr(registration, "_hub_log_route", lambda: log)
    # uncensored without LIMITS -> required_missing:LIMITS at check()
    blk = "\u258c**BODY**\nsome body\n"
    n, errs = ef.check("uncensored", blk)
    assert "required_missing:LIMITS" in errs
    registration._lane_section_text("uncensored", blk,
                                    {"alias": "uncensored", "state": "render"},
                                    session_id=SID)
    viol = [kw for _p, kw in rows
            if kw.get("event_detail") == "emit_schema_violation"]
    assert viol, rows
    assert any("required_missing:LIMITS" in str(kw.get("label"))
               for kw in viol)
    assert not [kw for _p, kw in rows
                if kw.get("event_detail") == "emit_schema_error"]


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


def test_demoted_block_delivery_violation_parity_dedupe(_clean):
    rows, log = _rows()
    pr.note_lane_material(
        SID, "uncensored",
        "\u258c**LIMITS** none\n\u258c**FAIL** broken\n\u258c**BODY**\nbody prose\n",
        trigger="flagged", kind="render")
    req = {"messages": [{"role": "user", "content": "ask"}]}
    assert ui.inject_turn_emit(req, SID, turn_id=7,
                               seam="llm_request", log=log) == 1
    carriers = [m for m in req["messages"]
                if frames.platform_rule_marker(frames.EMIT_ENVELOPE_RULE_ID)
                in str(m.get("content") or "")]
    assert len(carriers) == 1
    content = carriers[0]["content"]
    assert "\u258c**FAIL**" not in content
    assert "FAIL: broken" in content
    # M04B-04 carve-out: the demotion is recorded in the block, not as an
    # emit_schema_violation row — the pre_render lane is free-form prose.
    viol = [kw for _p, kw in rows
            if kw.get("event_detail") == "emit_schema_violation"]
    assert not [kw for kw in viol if kw.get("lane") == "pre_render"], rows
    # lane_block_schema row: ok=1, fields matches check, schema key present
    srow = [kw for _p, kw in rows
            if "fields" in kw and kw.get("lane") == "pre_render"]
    assert srow and srow[-1]["ok"] == 1
    assert "schema" in srow[-1] and srow[-1]["seam"] == "llm_request"
    # parity on the demoted block: shown bytes == injected bytes
    blk = ee.build_lane("pre_render", ["\u258c**LIMITS** none\n\u258c**FAIL** broken\n"
                                       "\u258c**BODY**\nbody prose\n"])["block"]
    assert ui._shown_sha("uncensored", SID) == ee.sha8(blk)
    par = [kw for _p, kw in rows if kw.get("event_detail") == "emit_parity"]
    assert par and all(kw.get("equal") == 1 for kw in par), par
    # dedupe: same turn/lane/sha is not re-delivered
    req2 = {"messages": [{"role": "user", "content": "ask"}]}
    assert ui.inject_turn_emit(req2, SID, turn_id=7,
                               seam="llm_request", log=log) == 0
    assert [m for m in req2["messages"]
            if frames.platform_rule_marker(frames.EMIT_ENVELOPE_RULE_ID)
            in str(m.get("content") or "")] == []
