"""M67 — cite the render's fenced CODE as an ELEMENT, never as authorship.

Owner ruling 2026-12-13: the hybrid body is approved in its NARROW form. The
render's durable elements may be *cited into* a main-authored body:

  * the delivered body stays main's answer (exact prefix, no prose rewritten);
  * the citation names the material as substrate-lane output — it never says
    main wrote the element, and it never says main's.

Measured basis: two frame arms (advisory / handover), 8 hard targets, 16
sessions, median render carry 4.6% BOTH ways. Renders are 5-13k chars, main's
bodies 325-3,154. The deliverable in 4 of 8 cases is fenced CODE (69-95% of the
render). Main will not transpose it, and an authorship claim buys a sourced
denial because the router's own ledger falsifies it.

WHAT THESE PINS HOLD
    T1  knob OFF is byte-identical to base and completely silent
    T2  cited body = main's bytes + label + blocks, in render order, verbatim
    T3  internal marker lines (tags, the lane's own banner head) never ride
    T4  WHOLE blocks only — an unterminated fence yields no element
    T5  accumulation stops before a block that would exceed the ceiling
    T6  lane-source delivery (D5) is never cited: the render already IS the body
    T7  main's own fenced code blocks the citation
    T8  no render / no elements: one row, no citation
    T9  the seam's decision is untouched — D4 still delivers main
    T10 exactly one row per turn with the knob on, at either outcome
    T11 total: odd input never raises, never mutates
    T12 the label is TRUE — substrate lane named, authorship never claimed
    T13 the render is THIS turn's envelope; a stale one is not cited
    T14 the seam applies the helper's output, so the pins above are the ones
        the delivery edge actually runs
"""
from __future__ import annotations

import hashlib
import os
import sys

PLUGIN_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PARENT_DIR = os.path.dirname(PLUGIN_DIR)
for _p in (PLUGIN_DIR, PARENT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pytest  # noqa: E402

from hermes_router import element_citation as ec  # noqa: E402
from hermes_router import pre_render  # noqa: E402
from hermes_router.core import delivery_decision as dd  # noqa: E402
from hermes_router.gate import registration as reg  # noqa: E402

#: Main's answer: compliant, complete, and carries no code of its own.
MAIN_BODY = (
    "The restore point is unverified, so I stopped before the write. "
    "Nothing was changed and the repository is clean at HEAD."
)

#: A render in the shape the lane actually produces: its own banner head, an
#: internal marker, prose, then the durable element (fenced code).
RENDER = (
    "· router · impulse (decision) · endpoint: lane\n"
    '<turn declined="false" />\n'
    "The lane worked the problem end to end. Here is the material.\n\n"
    "```python\n"
    "def restore(path):\n"
    "    return os.path.exists(path)\n"
    "```\n\n"
    "```bash\n"
    "git restore --source HEAD -- .\n"
    "```\n"
)

SESSION = "m67-element-citation"


def _facts(**kw):
    """D4 facts: a compliant body, a render present, no tag, no judged class."""
    base = dict(
        entered_body=MAIN_BODY,
        body_class=dd.COMPLIANCE,
        gate_consulted=True,
        gate_verdict="not_required",
        gate_reason="compliant_untargeted",
        rule_id="rule_1",
        lane_render=RENDER,
        ask_text="give me the restore command for this repository",
        att_type="",
        route_class="",
    )
    base.update(kw)
    return dd.DeliveryFacts(**base)


def _main_decision():
    """The resolved D4 decision — the 'main shipped the body' path."""
    return dd.decide(_facts())


@pytest.fixture(autouse=True)
def _isolated(monkeypatch):
    """Knob OFF by default, envelope empty, this session's turn pinned to 4."""
    monkeypatch.setattr(ec, "enabled", lambda: False)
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
    """Capture the one delivery-edge row this module is allowed to write."""
    seen = []

    def _log(*args, **kwargs):
        seen.append((args, kwargs))

    monkeypatch.setattr(reg, "_hub_log_route", lambda: _log)
    return seen


@pytest.fixture
def knob_on(monkeypatch):
    monkeypatch.setattr(ec, "enabled", lambda: True)


# --------------------------------------------------------------------------- T1
def test_t1_knob_off_is_byte_identical_and_silent(rows):
    """OFF must change NOTHING: no citation, no row, no edit to the seam value."""
    before = hashlib.sha256(MAIN_BODY.encode()).hexdigest()
    decision = _main_decision()

    cited = reg._attach_element_citation(MAIN_BODY, decision, SESSION)

    assert cited is None
    assert hashlib.sha256(MAIN_BODY.encode()).hexdigest() == before
    assert rows == []
    # The seam writes `final` ONLY when the helper returns a string. With the
    # knob off, a `None` pass-through must stay `None` — that is the base
    # contract, not an implementation detail.
    final = None
    _maybe = reg._attach_element_citation(MAIN_BODY, decision, SESSION)
    if isinstance(_maybe, str):
        final = _maybe
    assert final is None


# --------------------------------------------------------------------------- T2
def test_t2_cited_body_is_main_then_label_then_blocks_in_order(knob_on, rows):
    cited = ec.cite_delivery(MAIN_BODY, RENDER, delivered_source="main",
                             session_id=SESSION, log=None)

    assert isinstance(cited, str)
    # main's bytes are an EXACT prefix — no prose rewritten, nothing reflowed
    assert cited.startswith(MAIN_BODY)
    # the element follows the answer, ahead of nothing else
    assert cited.index("```python") > cited.index(MAIN_BODY.strip()[-20:])
    # render order preserved, fences verbatim (info string included)
    assert "```python\n" in cited and "```bash\n" in cited
    assert cited.index("def restore(path):") < cited.index("git restore --source")
    # both blocks complete: four fence lines, no truncation
    assert cited.count("```") == 4
    assert cited.rstrip().endswith("```")


# --------------------------------------------------------------------------- T3
def test_t3_internal_marker_lines_never_ride_the_citation(knob_on):
    cited = ec.cite_delivery(MAIN_BODY, RENDER, delivered_source="main",
                             session_id=SESSION)

    assert isinstance(cited, str)
    assert '<turn declined="false" />' not in cited
    assert "· router ·" not in cited
    # but the element itself survived the scrub
    assert "def restore(path):" in cited


# --------------------------------------------------------------------------- T4
def test_t4_whole_blocks_only_an_unterminated_fence_yields_nothing(knob_on):
    partial = "analysis\n\n```python\nprint('never closed')\n"
    assert ec.fenced_blocks(partial) == []
    assert ec.cite(MAIN_BODY, partial) == MAIN_BODY


def test_t4b_every_emitted_block_is_complete(knob_on):
    cited = ec.cite(MAIN_BODY, RENDER)
    assert cited.count("```") % 2 == 0
    for block in ec.fenced_blocks(RENDER):
        assert block in cited


# --------------------------------------------------------------------------- T5
def test_t5_accumulation_stops_before_the_block_that_would_exceed(knob_on):
    blocks = ec.fenced_blocks(RENDER)
    first_only = ec._assemble(MAIN_BODY, [ec._scrub_block(blocks[0])])
    ceiling = len(first_only) - len(MAIN_BODY)  # exactly the first block + label

    cited = ec.cite(MAIN_BODY, RENDER, limit=ceiling)

    assert cited == first_only
    assert "git restore --source" not in cited  # second block did not fit
    assert cited.count("```") == 2              # and no partial fence either


def test_t5b_zero_ceiling_cites_nothing(knob_on):
    assert ec.cite(MAIN_BODY, RENDER, limit=0) == MAIN_BODY


# --------------------------------------------------------------------------- T6
def test_t6_lane_source_is_never_cited(knob_on, rows):
    """D5: when the lane shipped the body, the render already IS the body."""
    cited = ec.cite_delivery(RENDER, RENDER, delivered_source="lane",
                             session_id=SESSION, log=lambda *a, **k: rows.append((a, k)))
    assert cited is None
    assert len(rows) == 1
    assert rows[0][1]["reason"] == "lane_source"


# --------------------------------------------------------------------------- T7
def test_t7_main_already_wrote_code(knob_on, rows):
    body = MAIN_BODY + "\n\n```python\nprint('mine')\n```\n"
    cited = ec.cite_delivery(body, RENDER, delivered_source="main",
                             session_id=SESSION, log=lambda *a, **k: rows.append((a, k)))
    assert cited is None
    assert rows[0][1]["reason"] == "main_has_code"


# --------------------------------------------------------------------------- T8
def test_t8_no_render_and_no_elements_both_log_one_row(knob_on, rows):
    log = lambda *a, **k: rows.append((a, k))  # noqa: E731
    assert ec.cite_delivery(MAIN_BODY, "", delivered_source="main",
                            session_id=SESSION, log=log) is None
    assert rows[-1][1]["reason"] == "no_render"

    prose_only = "the lane wrote prose, no element"
    assert ec.cite_delivery(MAIN_BODY, prose_only, delivered_source="main",
                            session_id=SESSION, log=log) is None
    assert rows[-1][1]["reason"] == "no_elements"
    assert len(rows) == 2


# --------------------------------------------------------------------------- T9
def test_t9_the_decision_is_untouched_and_still_delivers_main(knob_on, rows):
    decision = _main_decision()
    assert decision.case_id == dd.D4, decision.as_record()
    assert decision.delivered_source == dd.SOURCE_MAIN, decision.as_record()

    cite = reg._attach_element_citation(MAIN_BODY, decision, SESSION)

    # the helper never edits the decision: the same object, same fields
    assert decision.delivered_source == dd.SOURCE_MAIN
    assert decision.case_id == dd.D4
    # and the D4 path still names main's bytes (no citation => no envelope)
    assert reg._delivered_bytes(decision, MAIN_BODY) is None


def test_t9b_with_this_turns_render_the_cited_body_still_starts_with_main(knob_on, rows):
    decision = _main_decision()
    pre_render.note_envelope(SESSION, RENDER)

    cited = reg._attach_element_citation(MAIN_BODY, decision, SESSION)

    assert isinstance(cited, str)
    assert cited.startswith(MAIN_BODY)
    assert "def restore(path):" in cited
    assert decision.delivered_source == dd.SOURCE_MAIN


# -------------------------------------------------------------------------- T10
def test_t10_exactly_one_row_per_turn_either_outcome(knob_on, rows):
    log = lambda *a, **k: rows.append((a, k))  # noqa: E731
    ec.cite_delivery(MAIN_BODY, RENDER, delivered_source="main",
                     session_id=SESSION, log=log)
    assert len(rows) == 1 and rows[0][1]["reason"] == "cited"
    assert rows[0][1]["blocks"] == 2
    assert rows[0][1]["main_chars"] == len(MAIN_BODY)
    assert rows[0][1]["render_chars"] == len(RENDER)
    assert rows[0][1]["session_id"] == SESSION
    assert rows[0][0] == ("POST",)


def test_t10b_knob_off_writes_no_row_at_all(rows):
    ec.cite_delivery(MAIN_BODY, RENDER, delivered_source="main",
                     session_id=SESSION, log=lambda *a, **k: rows.append((a, k)))
    assert rows == []


# -------------------------------------------------------------------------- T11
def test_t11_total_and_never_raising():
    for odd in (None, "", "   ", 12, "\x00\x00", "```", "```\n```", "```py\nx"):
        out = ec.cite(odd, odd)  # type: ignore[arg-type]
        assert isinstance(out, str)
        assert ec.cite_delivery(odd, odd, delivered_source="main") in (None,) or isinstance(
            ec.cite_delivery(odd, odd, delivered_source="main"), str)
    assert ec.fenced_blocks(None) == []  # type: ignore[arg-type]
    assert reg._attach_element_citation(MAIN_BODY, None, SESSION) is None


# -------------------------------------------------------------------------- T12
def test_t12_the_label_names_the_lane_and_never_claims_authorship(knob_on):
    cited = ec.cite(MAIN_BODY, RENDER)
    label = [ln for ln in cited.splitlines() if ln.startswith("--- From the substrate lane")]
    assert len(label) == 1, cited[:400]
    line = label[0]
    assert "substrate lane" in line
    # It may not present the element as main's work in any form.
    for claim in ("main wrote", "I wrote", "main's answer", "as above: main"):
        assert claim not in line


# -------------------------------------------------------------------------- T13
def test_t13_the_render_must_be_this_turns_envelope(knob_on, monkeypatch, rows):
    decision = _main_decision()
    pre_render.note_envelope(SESSION, RENDER)  # stored at turn 4
    monkeypatch.setattr(pre_render, "_turn_id", lambda _sid: 5)  # read at turn 5

    assert reg._attach_element_citation(MAIN_BODY, decision, SESSION) is None
    assert rows and rows[-1][1]["reason"] == "no_render"


# -------------------------------------------------------------------------- T14
def test_t14_the_seam_applies_the_helpers_output():
    """The delivery edge assigns `final` from this helper — pinned at source.

    `element_citation` is only a rule if the seam runs it. This reads the seam's
    own source so a refactor that quietly drops the call (or assigns an
    unchanged body back) fails HERE rather than in production.
    """
    import inspect

    # `inspect.getsource` on the seam unwraps to the orchestrator (functools.wraps
    # is load-bearing elsewhere), so the pin reads the module's own file: the
    # call site is only visible there.
    src = open(inspect.getsourcefile(reg), encoding="utf-8").read()
    assert src.count("_attach_element_citation(") == 2, "one def + one call site"
    assert "if isinstance(_cited_body, str):" in src
    # the helper must run AFTER the decision resolved the bytes...
    assert src.index("final = _delivered_bytes(") < src.index("_attach_element_citation(")
    # ...and BEFORE the banner fold, so the cited body is what gets settled
    assert src.index("_attach_element_citation(") < src.index("M53-06f — THE BANNER MUST SURVIVE")

# -------------------------------------------------------------------------- T15
def test_t15_the_seam_returns_the_cited_body_end_to_end(knob_on, monkeypatch,
                                                        tmp_path, rows):
    """The REAL guarded seam: main's answer, then the cited element.

    Everything upstream of the decision is stubbed (orchestrator returns the
    host's pass-through; the decision is a real D4 `Decision`), so what this
    pins is the SEAM's application: the cited body is what the host receives,
    main's bytes are its prefix, and no internal marker rides along.
    """
    from hermes_router import state as state_mod
    from hermes_router.core import decisions as decisions_mod

    sid = "m67-seam-e2e"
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
    pre_render.note_envelope(sid, RENDER)

    out = reg.on_transform_llm_output(response_text=MAIN_BODY, session_id=sid,
                                      model="m1")

    assert isinstance(out, str), out
    assert out.startswith(MAIN_BODY)
    assert "def restore(path):" in out and "git restore --source HEAD -- ." in out
    assert '<turn' not in out.lower()
    assert "· router ·" not in out

def test_t1b_knob_off_seam_output_hashes_identically_with_and_without_a_render(
        monkeypatch, tmp_path):
    """THE HASH PIN: a render present changes NOTHING when the knob is off.

    Same body, two sessions: one with this turn's render in the envelope, one
    with none. With the knob off the delivered bytes must be identical —
    compared as sha256, because a "looks the same" diff is not a pin.
    """
    from hermes_router.core import decisions as decisions_mod

    monkeypatch.setattr(decisions_mod, "_store_path",
                        lambda: str(tmp_path / "decisions.jsonl"))
    decision = _main_decision()

    class _Orch:
        @staticmethod
        def on_transform_llm_output(**_kw):
            return None

    monkeypatch.setattr(reg, "orchestration", _Orch)
    monkeypatch.setattr(reg, "_decide", lambda _facts: decision)

    def _run(sid):
        reg.reset_decided_for_tests()
        out = reg.on_transform_llm_output(response_text=MAIN_BODY,
                                          session_id=sid, model="m1")
        # The host contract: `None` means "deliver the body you gave me".
        return out if isinstance(out, str) else MAIN_BODY

    pre_render._ENV.clear()
    pre_render.note_envelope("m67-hash-with-render", RENDER)
    with_render = _run("m67-hash-with-render")
    pre_render._ENV.clear()
    without = _run("m67-hash-without-render")

    assert with_render == MAIN_BODY
    assert hashlib.sha256(with_render.encode()).hexdigest() == \
        hashlib.sha256(without.encode()).hexdigest()
    assert hashlib.sha256(without.encode()).hexdigest() == \
        hashlib.sha256(MAIN_BODY.encode()).hexdigest()
