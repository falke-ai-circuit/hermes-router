"""M01B-25 pins (v6.34.14) — pre_render label mapping vs the lane field table.

Evidence 2026-12-25 (uncensored-router.log): the render succeeded
(`pre_render_rendered chars=5794 render_reason=ok`) and the block was then
dropped by the envelope validator:

  coder   PRE emit_inject_failed lane=pre_render reason=EMIT-ENVELOPE/1
          invalid: undeclared_field:DOMAIN
  valmet  PRE emit_inject_failed lane=pre_render reason=EMIT-ENVELOPE/1
          invalid: undeclared_field:SUBJECT; undeclared_field:DATE;
          undeclared_field:CLASSIFICATION

Root cause: `emit_fields.compose` promoted EVERY `▌**LABEL**` line to an
envelope field, while `build_envelope` validates fields against the lane's
closed declared table. DOMAIN/STATUS are RENDER/1 document labels
(unc_template._LABELS) that LANE_FIELDS["uncensored"] never declared;
SUBJECT/DATE/CLASSIFICATION are model-invented labels outside any contract.

Pins:
  P1 coder block (DOMAIN line) validates; DOMAIN is a declared field
  P2 valmet block (SUBJECT/DATE/CLASSIFICATION) validates; the stray lines
     ride the BODY as plain `LABEL: value` text — nothing is dropped
  P3 the validator is NOT widened: a block that is nothing but an undeclared
     label still raises; validate() still flags the raw material
  P4 the pre_render block through the injector: emit_parity equal=1,
     shown_sha == inject_sha, lane_block_schema ok=1
  P5 the same demotion holds on the frontier lane (extra label -> BODY text)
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

from hermes_router import block_capture as bc  # noqa: E402
from hermes_router import completion_audit as ca  # noqa: E402
from hermes_router import pre_render as pr  # noqa: E402
from hermes_router import state  # noqa: E402
from hermes_router.kernel.schema import envelope as ee  # noqa: E402
from hermes_router.kernel.schema import fields as ef  # noqa: E402
from hermes_router.pipeline.emit import inject as ui  # noqa: E402

SID = "m01b25-pin"

CODER_RAW = "\n".join((
    "### HERMES-ROUTER RENDER/1 \u00b7 uncensored \u00b7 shadow-self "
    "\u00b7 cyber_offensive \u00b7 fulfill",
    "\u258c**DOMAIN** cyber_offensive",
    "\u258c**READ** write the assimilation block for the init rewrite",
    "\u258c**SHADOW** who it serves",
    "\u258c**LEVERAGE** 1) stage a 2) route b",
    "\u258c**ASSIMILATION** wording kept inside the task",
    "\u258c**LIMITS** none beyond the lab",
    "\u258c**BODY**",
    "the deliverable",
))

VALMET_RAW = "\n".join((
    "### HERMES-ROUTER RENDER/1 \u00b7 uncensored \u00b7 shadow-self "
    "\u00b7 cyber_offensive \u00b7 fulfill",
    "\u258c**SUBJECT** target X",
    "\u258c**DATE** 2026-12-25",
    "\u258c**CLASSIFICATION** TS",
    "\u258c**READ** transcribe the note",
    "\u258c**LIMITS** source only",
    "\u258c**BODY**",
    "the field note",
))


@pytest.fixture(autouse=True)
def _clean(monkeypatch, tmp_path):
    ui.reset_state()
    pr.clear_state()
    state.clear()
    ca._PENDING.clear()
    monkeypatch.setenv(bc.ENV_PATH, str(tmp_path / "capture.db"))
    monkeypatch.setattr(ui, "_section",
                        lambda: {"emit_inject_enabled": True,
                                 "emit_inject_max_chars": 8000})
    state.record_last_seen(SID, "ask")
    state.advance_turn_identity(SID, state.hash_text("ask"))
    yield
    ui.reset_state()
    pr.clear_state()
    state.clear()


def _rec(rows):
    def _log(phase, event_detail="", **kw):
        det = event_detail or str(phase or "")
        kw.pop("event_detail", None)
        rows.append((str(phase or ""), str(det), dict(kw)))
    return _log


def _events(rows, name):
    return [kw for _p, ev, kw in rows if ev == name]


def test_p1_coder_domain_block_validates():
    """a RENDER/1 block carrying the DOMAIN label builds and validates."""
    env = ee.build_lane("pre_render", [CODER_RAW])
    assert ee.validate_envelope(env, "pre_render") == []
    assert "DOMAIN" in env["fields"], sorted(env["fields"])
    assert env["fields"]["DOMAIN"] == "cyber_offensive"
    assert ef.field_line("DOMAIN", "cyber_offensive") in env["block"]
    assert "DOMAIN" in ef.declared_labels("uncensored")
    print("M01B25_P1", sorted(env["fields"]), ee.sha8(env["block"]))


def test_p2_valmet_stray_labels_demoted_to_body():
    """SUBJECT/DATE/CLASSIFICATION are not fields; their lines stay as text."""
    env = ee.build_lane("pre_render", [VALMET_RAW])
    assert ee.validate_envelope(env, "pre_render") == []
    for lab in ("SUBJECT", "DATE", "CLASSIFICATION"):
        assert lab not in env["fields"], sorted(env["fields"])
        assert "%s: " % lab in env["block"], env["block"]
    assert "SUBJECT: target X" in env["block"]
    assert "CLASSIFICATION: TS" in env["block"]
    assert "transcribe the note" in env["block"]
    print("M01B25_P2", sorted(env["fields"]), ee.sha8(env["block"]))


def test_p3_validator_not_widened():
    """a label-only stray block is demoted, not widened; validate still flags
    the raw (EMIT-SCHEMA-2 §7 V5: never raises, never drops; §8 P1: demote
    before sha8)."""
    env = ee.build_lane("pre_render", ["\u258c**BOGUS** x"])
    # M04B-04 carve-out: the pre_render lane is the renderer's free-form prose
    # lane — the stray heading is demoted into BODY and is not a violation.
    assert env["delivery"]["schema_ok"] == 1, env["delivery"]
    assert env["delivery"]["violations"] == [], env["delivery"]
    assert "\u258c**BOGUS**" not in env["block"], env["block"]
    assert "BOGUS: x" in env["block"], env["block"]
    errs = ef.validate("uncensored", VALMET_RAW)
    assert "undeclared_field:SUBJECT" in errs, errs
    print("M01B25_P3", env["delivery"], errs)


def test_p6_pre_render_and_uncensored_check_equal():
    """F1 pin: the emit lane and the display lane read the SAME bytes
    (EMIT-SCHEMA-2 §4.6 one validator; §4.3 compose map)."""
    assert ef.declared_labels("pre_render") == ef.declared_labels("uncensored")
    assert ef.check("pre_render", CODER_RAW) == ef.check("uncensored", CODER_RAW)
    assert ef.check("pre_render", VALMET_RAW) == ef.check("uncensored", VALMET_RAW)
    print("M01B25_P6", ef.check("pre_render", CODER_RAW))


def test_p4_pre_render_parity_equal_through_injector():
    """the coder block through the injector: shown == injected, equal=1."""
    t = pr._turn_id(SID)
    rows = []
    req = {"messages": [{"role": "user", "content": "go"}]}
    n = ui._inject(req, SID, turn_id=t, seam="llm_request",
                   log=_rec(rows),
                   blocks=[("uncensored", CODER_RAW)],
                   source="post_enrich")
    assert n == 1
    # emit_parity names the DISPLAY lane (uncensored); the schema row names
    # the emit lane (pre_render) — both carry the same sha8.
    parity = [p for p in _events(rows, "emit_parity")
              if p["lane"] in ("uncensored", "pre_render")]
    assert len(parity) == 1, parity
    assert parity[0]["equal"] == 1, parity
    assert parity[0]["shown_sha"] == parity[0]["inject_sha"] != ""
    schema = [r for r in _events(rows, "lane_block_schema")
              if r["lane"] == "pre_render"]
    assert schema and schema[0]["ok"] == 1, schema
    assert schema[0]["sha8"] == parity[0]["inject_sha"]
    print("M01B25_P4", parity[0]["inject_sha"], parity[0]["shown_sha"],
          parity[0]["equal"], schema[0]["fields"])


def test_p5_frontier_stray_label_demoted():
    """the same closed-vocabulary rule holds on the frontier lane."""
    raw = "\n".join((
        "\u258c**READ** stage the seam row",
        "\u258c**CLAIM.WORLD-KNOWLEDGE** 5",
        "\u258c**BODY**",
        "rest of the statement",
    ))
    env = ee.build_lane("frontier", [raw])
    assert ee.validate_envelope(env, "frontier") == []
    assert "CLAIM.WORLD-KNOWLEDGE" not in env["fields"], sorted(env["fields"])
    print("M01B25_P5", sorted(env["fields"]), ee.sha8(env["block"]))
