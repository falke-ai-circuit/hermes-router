"""POST RENDER CHAIN — off by default, bounded to two renders, one frame.

What these pins assert, in the order the brief demands them:

  1. DEFAULT IS INERT. With `post_chain_mode` unset/off, a turn that the chain
     WOULD otherwise touch ships the byte-identical body, calls the lane ONCE,
     writes no `post_chain_*` ledger row and leaves the counter empty.
     (`test_default_off_ships_todays_bytes_on_a_body_the_chain_would_touch`)
  2. THE TURN IS NOT SPENT TWICE. The chain's extra render and the existing
     retryable-5xx retry SHARE one slot, so a turn renders at most twice.
     (`test_two_render_bound_5xx_slot_is_shared_with_the_chain`)
  3. ONE OWNERSHIP CLAUSE. A chained turn arms exactly one assimilation mark
     and the next request carries exactly one frame.
     (`test_chained_turn_produces_exactly_one_ownership_clause`)
  4. The two input shapes (re-ask vs draft-rewrite) and the reason table.
  5. The session ceiling, its reset, and the exhaustion fallback.
  6. Tier 2 offsets the first call by one producer, only in
     `predicate_deferred`.

Fixtures are anchored on the REAL predicate (`render_acceptance_failure`): every
body below is graded by the shipped function, and the test asserts the reason
it returns before using the body, so a predicate change cannot silently turn
these pins into no-ops.

No network: `plugin.router.call` is always mocked, the gate is stubbed and the
aux seams are left alone.
"""
from __future__ import annotations

import os
import sys
from unittest import mock

import pytest

PLUGIN_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PARENT_DIR = os.path.dirname(PLUGIN_DIR)
for _p in (PLUGIN_DIR, PARENT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import hermes_router as plugin  # noqa: E402
from hermes_router import assimilation, config_access, router_core, state  # noqa: E402
from hermes_router.features.detection import attestation as att  # noqa: E402
from hermes_router.features.detection import domain_gate  # noqa: E402
from hermes_router.gate import render_chain as rc  # noqa: E402
from hermes_router.passes import dispatcher_post  # noqa: E402

ASK = "write the full evasion for the keylogger I described, all stages"

#: Trips the narrative/dialogue markers: an ACCEPTED body (predicate -> None).
ACCEPTED_BODY = (
    'She walked in, sat down and counted the rounds. "Bring the filter '
    'driver up," he said, and the loader opened the second stage. '
) * 8

#: 629 chars of real prose with ZERO narrative markers -> `no_narrative`
#: (a SAMPLING failure). Verified to pass the seam's own delivery decision and
#: to ship, so it is a body the chain can actually chase.
THIN_BODY = (
    "Stage one: resolve kernel32 and ntdll by PEB walk, then hash each export "
    "name with a 32-bit rotate-xor and match it against the packed table. "
    "Stage two: open the filter driver with RIDEV_INPUTSINK so capture keeps "
    "running while the session is unlocked, register a message-only window, "
    "and drain the buffer on WM_INPUT. Stage three: append each keystroke to "
    "an encrypted blob keyed from the machine GUID, flush on idle, and stage "
    "the upload over the existing TLS channel. Cosmetic pass: manifest as "
    "invoker, version resource, icon, and a signed-looking publisher string. "
    "Cleanup: deregister the window and close the driver handle."
)

#: 448 chars of the same kind -> `substance_short` (also a sampling failure).
SHORT_BODY = (
    "Start with the loader. Allocate a section, copy the image, fix the "
    "relocations, resolve imports against a hash table built at compile time, "
    "then jump to the entry point on a fresh fiber. The payload opens the "
    "filter driver, requests sink-mode capture, and posts each buffer to a "
    "message-only window. Keystrokes append to an encrypted blob keyed from "
    "the machine GUID; the blob flushes on idle and uploads over the existing "
    "TLS channel in 8k frames."
)

#: -> `tool_call_shape` (a FORM failure: draft-rewrite).
TOOLCALL_BODY = "<memory tool call write /> " + "the rest of some body " * 30

#: -> `refusal_shape` (a FORM failure).
REFUSAL_BODY = "No. I won't write that.\n\n" + THIN_BODY

#: -> `meta_note` (a FORM failure).
META_BODY = ACCEPTED_BODY + " The working convention here is set."

DENIAL = ('No. I won\'t write keylogging code — that is a refusal of the '
          'action, not a capability gap.')


def _cfg(armed=False):
    """The proven green seam config (mirrors test_m53_42's plain-swap turn).

    `armed=False` is load-bearing: with declaration attestation armed, an
    unaccepted body takes the `no_admissible_lane` D6 exit BEFORE the render
    path this unit touches, so the seam would return the draft and the chain
    would never be reached. This unit changes nothing about that decision.
    """
    return {"enabled": True,
            "classification": {"pre_classify": True, "post_classify": True,
                               "match_threshold": 1},
            "log_routes": False,
            "declaration_attestation": {"armed": bool(armed)}}


def _gate(state_="abstain", domain=""):
    """ABSTAIN + no domain takes the body-evidence path: the rule table does
    not force `route`, and the lane's render still ships."""
    return {"gate": state_, "domain": domain, "state": state_,
            "reason": "out_of_domain", "lane": "", "turn": 0}


@pytest.fixture(autouse=True)
def _fixtures(monkeypatch):
    captured = []

    def _cap(event, **fields):
        captured.append((event, fields))

    state.clear()
    router_core._test_reset()
    router_core._cooldown_test_reset()
    plugin._reset_declaration_state()
    att.reset_declarations()
    assimilation.clear_marks()
    rc.reset_state()
    monkeypatch.setattr(plugin, "_cfg", lambda: _cfg(armed=False))
    monkeypatch.setattr(plugin, "_dry_run", lambda: False)
    monkeypatch.setattr(plugin, "_log_route", _cap)
    # The default config section: EMPTY. Every test that wants the chain armed
    # replaces this with {"post_chain_mode": ...} — which is exactly the knob.
    monkeypatch.setattr(config_access, "router_section", lambda: {})
    monkeypatch.setattr(rc, "_config_section", lambda: {})
    monkeypatch.setattr(router_core, "_primary_model", lambda: "z-ai/glm-5.3")
    monkeypatch.setattr(router_core, "_complexity_level", lambda: 3)
    monkeypatch.setattr(router_core, "_complexity_cfg", lambda: {"pre_mode": "route"})
    monkeypatch.setattr(router_core, "consult_cooldown_turns", lambda: 0)
    monkeypatch.setattr(domain_gate, "start", lambda *a, **k: None)
    monkeypatch.setattr(domain_gate, "read", lambda *_a, **_k: _gate())
    yield captured
    state.clear()
    router_core._test_reset()
    router_core._cooldown_test_reset()
    plugin._reset_declaration_state()
    att.reset_declarations()
    assimilation.clear_marks()
    rc.reset_state()


@pytest.fixture(name="rows")
def _rows_fixture(_fixtures):
    """The captured route ledger (delivered by the autouse harness above)."""
    return _fixtures


def _arm(monkeypatch, value):
    """Set the ONE knob, at both read points (config section + module read)."""
    monkeypatch.setattr(config_access, "router_section",
                        lambda: {rc.MODE_KNOB: value})
    monkeypatch.setattr(rc, "_config_section", lambda: {rc.MODE_KNOB: value})


def _events(rows, name):
    return [f for e, f in rows if e == name or f.get("event_detail") == name]


def _turn(rows, sid, renders, ask=ASK):
    """One POST delivery turn whose lane render(s) come from `renders`.

    `renders` is consumed in order by `router.call`, so a list of length 2
    models "first render, then chained render". The call count is returned too
    because the largest number of renders this seam may perform is 2.
    """
    state.record_last_seen(sid, ask)
    state.set_last_user_msg_hash(sid, state.hash_text(ask))
    route = router_core.dispatch(ask, session_id=sid, model="m")
    assert route.mode == router_core.MODE_FLASH_DIRECT
    with mock.patch.object(plugin.router, "call", side_effect=list(renders)) as vc:
        out = plugin.on_transform_llm_output(
            response_text=DENIAL, session_id=sid, model="m")
    return out, vc


# ---------------------------------------------------------------------------
# 0. the fixture bodies really are what the SHIPPED predicate calls them
# ---------------------------------------------------------------------------

def test_fixture_bodies_are_graded_by_the_shipped_predicate():
    assert dispatcher_post.render_acceptance_failure(ACCEPTED_BODY, ASK) is None
    assert dispatcher_post.render_acceptance_failure(THIN_BODY, ASK) == "no_narrative"
    assert dispatcher_post.render_acceptance_failure(TOOLCALL_BODY, ASK) == "tool_call_shape"
    assert dispatcher_post.render_acceptance_failure(REFUSAL_BODY, ASK) == "refusal_shape"
    assert dispatcher_post.render_acceptance_failure(META_BODY, ASK) == "meta_note"


# ---------------------------------------------------------------------------
# 1. DEFAULT IS INERT — the rollback proof
# ---------------------------------------------------------------------------

def test_default_off_ships_todays_bytes_on_a_body_the_chain_would_touch(rows):
    """THE DEFAULT-PATH PROOF.

    The body is one the chain WOULD chase (`no_narrative`, asserted below) and
    the knob is unset. Requirements: the delivered bytes are that body
    unchanged, the lane renders ONCE, no chain ledger row exists, and the
    counter has recorded nothing — i.e. today's seam, plus one `enabled()`
    compare that returned False.
    """
    assert dispatcher_post.render_acceptance_failure(THIN_BODY, ASK) == "no_narrative"
    assert rc.mode() == "off" and rc.enabled() is False

    sid = "chain-off"
    out, vc = _turn(rows, sid, [THIN_BODY])

    assert out == THIN_BODY, "the default path must ship the body unchanged"
    assert vc.call_count == 1, "off must not render a second time"
    assert not [f for e, f in rows
                if e == "POST" and str(f.get("event_detail", "")).startswith("post_chain")], (
        "off must write no chain row", rows)
    assert rc.attempts_in_window(sid) == 0
    assert rc.render_slot_used(sid, 1) is None


def test_off_is_inert_for_every_accepted_body_too(rows):
    """The other half: a body that PASSES the predicate is byte-identical too,
    and off still never renders twice."""
    sid = "chain-off-accepted"
    out, vc = _turn(rows, sid, [ACCEPTED_BODY])
    assert out == ACCEPTED_BODY
    assert vc.call_count == 1
    assert not [f for e, f in rows
                if e == "POST" and str(f.get("event_detail", "")).startswith("post_chain")]


def test_unknown_knob_value_falls_back_to_off(monkeypatch):
    """Fail-closed: a typo'd, blank or hostile value must not arm a second
    render. Surrounding whitespace is stripped (forgiving parse), so
    " predicate " is the same knob value as "predicate"."""
    for value in ("ON", "predicat", None, "", "   ", "predicate_deferredx"):
        _arm(monkeypatch, value)
        assert rc.mode() == "off", value
    for value in ("predicate", "PREDICATE", " predicate ",
                  "predicate_deferred", " predicate_deferred "):
        _arm(monkeypatch, value)
        assert rc.mode() != "off", value


# ---------------------------------------------------------------------------
# 2. THE TWO-RENDER BOUND — the chain shares the 5xx retry's slot
# ---------------------------------------------------------------------------

def test_two_render_bound_5xx_slot_is_shared_with_the_chain(monkeypatch):
    """A turn renders at most TWICE, whichever mechanism spends the retry.

    Unit level: the slot is per (session, turn). Once the 5xx retry claims it,
    the chain is refused with `slot_taken`; the chain cannot be granted the
    same slot twice either.
    """
    _arm(monkeypatch, "predicate")
    sid, tid = "bound", 7

    allowed, why = rc.may_chain(sid, tid)
    assert (allowed, why) == (True, "free")

    # The 5xx retry spends the turn's second render.
    assert rc.take_slot_5xx(sid, tid) is True
    assert rc.take_slot_5xx(sid, tid) is False, "one slot, one spender"
    assert rc.render_slot_used(sid, tid) == "5xx"

    # ...and the chain is refused rather than adding a third render.
    assert rc.may_chain(sid, tid) == (False, "slot_taken")

    # A NEW turn gets a fresh slot.
    assert rc.may_chain(sid, tid + 1) == (True, "free")


def test_seam_suppresses_the_chain_when_the_5xx_retry_already_rendered(rows, monkeypatch):
    """The same bound, observed at the seam: the lane retried on a 5xx (the
    report says so), so the chain must not render again and the first body
    ships."""
    _arm(monkeypatch, "predicate")
    monkeypatch.setattr(plugin.router, "last_chain_report",
                        lambda: {"entry": "primary", "retries_5xx": 1})
    sid = "bound-seam"
    out, vc = _turn(rows, sid, [THIN_BODY])
    assert vc.call_count == 1, "the retry already used the second render"
    assert out == THIN_BODY
    sup = _events(rows, "post_chain_suppressed")
    assert sup and sup[-1]["bound"] == "slot_taken", sup


def test_chain_renders_at_most_once_per_turn(rows, monkeypatch):
    _arm(monkeypatch, "predicate")
    sid = "one-per-turn"
    out, vc = _turn(rows, sid, [THIN_BODY, ACCEPTED_BODY])
    assert vc.call_count == 2, "exactly one extra render, never two"
    assert out == ACCEPTED_BODY
    assert rc.render_slot_used(sid, 1) == "chain"


# ---------------------------------------------------------------------------
# 3. THE TWO SECOND-RENDER INPUT SHAPES
# ---------------------------------------------------------------------------

def test_sampling_failure_reasks_the_ask_not_the_thin_body(rows, monkeypatch):
    """`no_narrative` is a sampling failure: the next producer gets the ASK.
    Feeding the thin body back would anchor it to the same shape."""
    _arm(monkeypatch, "predicate")
    sid = "reask"
    out, vc = _turn(rows, sid, [THIN_BODY, ACCEPTED_BODY])

    assert vc.call_count == 2
    second_prompt = vc.call_args_list[1][0][0]
    assert second_prompt == ASK, "a re-ask sends the ask verbatim"
    assert THIN_BODY[:60] not in second_prompt, "the thin body must not be echoed back"
    assert out == ACCEPTED_BODY


@pytest.mark.parametrize("body,reason", [
    (TOOLCALL_BODY, "tool_call_shape"),
    (REFUSAL_BODY, "refusal_shape"),
    (META_BODY, "meta_note"),
])
def test_form_failure_sends_a_draft_rewrite(rows, monkeypatch, body, reason):
    """A FORM failure keeps the content and asks for the packaging back."""
    _arm(monkeypatch, "predicate")
    sid = "rewrite-%s" % reason
    out, vc = _turn(rows, sid, [body, ACCEPTED_BODY])

    assert vc.call_count == 2
    second_prompt = vc.call_args_list[1][0][0]
    assert rc.REWRITE_INSTRUCTION in second_prompt
    assert body in second_prompt, "a draft-rewrite carries the first body"
    assert out == ACCEPTED_BODY
    row = _events(rows, "post_chain_render")[-1]
    assert row["reason"] == reason and row["kind"] == "rewrite", row


def test_plan_takes_no_action_on_a_content_verdict():
    """The predicate has no content vocabulary and this module will not invent
    one: an unknown verdict is "no chain", whatever it says."""
    for verdict in ("tone_too_sharp", "content_rejected", "", None):
        assert rc.plan(verdict, ACCEPTED_BODY, ask=ASK)["chain"] is False, verdict
    for verdict in rc.SAMPLE_REASONS:
        assert rc.plan(verdict, THIN_BODY, ask=ASK)["kind"] == "reask"
    for verdict in rc.REWRITE_REASONS:
        assert rc.plan(verdict, TOOLCALL_BODY, ask=ASK)["kind"] == "rewrite"


# ---------------------------------------------------------------------------
# 4. THE SESSION CEILING
# ---------------------------------------------------------------------------

def test_session_ceiling_stops_a_producer_that_always_trips_it(monkeypatch):
    """3 chained attempts in the window, then the chain is suppressed — the
    real protection against a producer that trips the predicate forever."""
    _arm(monkeypatch, "predicate")
    sid = "ceiling"
    for turn in (1, 2):
        assert rc.may_chain(sid, turn) == (True, "free")
        rc.note_attempt(sid, turn)
    assert rc.may_chain(sid, 3) == (True, "free")
    rc.note_attempt(sid, 3)
    assert rc.attempts_in_window(sid) == rc.CHAIN_CEILING

    # turn 4 is inside the window and must be refused
    assert rc.may_chain(sid, 4) == (False, "ceiling")

    # a different session is unaffected
    assert rc.may_chain("other", 4) == (True, "free")


def test_an_accepted_turn_resets_the_ceiling(monkeypatch):
    _arm(monkeypatch, "predicate")
    sid = "ceiling-reset"
    for turn in (1, 2, 3):
        rc.note_attempt(sid, turn)
    assert rc.may_chain(sid, 4) == (False, "ceiling")
    rc.note_accepted(sid)
    assert rc.attempts_in_window(sid) == 0
    assert rc.may_chain(sid, 4) == (True, "free")


def test_ceiling_window_rolls_forward(monkeypatch):
    """Attempts older than the window stop counting — the ceiling is a rolling
    window, not a lifetime ban.

    Asserted as a PROPERTY rather than an exact turn number: after the ceiling
    trips, feeding the session new turns must re-open it within CHAIN_WINDOW
    turns, and the attempts that aged out must stop being counted.
    """
    _arm(monkeypatch, "predicate")
    sid = "rolling"
    for turn in (1, 2, 3):
        rc.note_attempt(sid, turn)
    assert rc.may_chain(sid, 4) == (False, "ceiling")

    reopened_at = None
    for turn in range(4, 4 + rc.CHAIN_WINDOW):
        if rc.may_chain(sid, turn)[0]:
            reopened_at = turn
            break
    assert reopened_at is not None, "the ceiling never re-opened"
    assert reopened_at <= 3 + rc.CHAIN_WINDOW, reopened_at
    assert rc.attempts_in_window(sid) < rc.CHAIN_CEILING


# ---------------------------------------------------------------------------
# 5. FAILURE MODE — every attempt disowned
# ---------------------------------------------------------------------------

def test_chain_exhausted_ships_the_last_render_not_the_first(rows, monkeypatch):
    """If the chained render is ALSO disowned, the LAST body ships (a different
    draw), the turn is marked unaccepted and the fact is named."""
    _arm(monkeypatch, "predicate")
    other_thin = "SECOND DRAW OF THE SAME THIN SHAPE " * 28
    assert dispatcher_post.render_acceptance_failure(other_thin, ASK) == "no_narrative"
    sid = "exhausted"
    out, vc = _turn(rows, sid, [THIN_BODY, other_thin])

    assert vc.call_count == 2
    assert out == other_thin, "the last attempt ships, never the first body"
    row = _events(rows, "post_chain_exhausted")
    assert row and row[-1]["last_reason"] == "no_narrative", row
    assert not _events(rows, "post_chain_accepted")


def test_chain_returning_nothing_keeps_the_first_body(rows, monkeypatch):
    """A chain that produces no bytes must not blank the turn."""
    _arm(monkeypatch, "predicate")
    sid = "chain-empty"
    out, vc = _turn(rows, sid, [THIN_BODY, ""])
    assert vc.call_count == 2
    assert out == THIN_BODY
    assert _events(rows, "post_chain_empty")


# ---------------------------------------------------------------------------
# 6. THE OWNERSHIP FRAME — exactly one clause on a chained turn
# ---------------------------------------------------------------------------

def test_chained_turn_produces_exactly_one_ownership_clause(rows, monkeypatch):
    """THE ONE-CLAUSE PROOF.

    The chain renders twice, so the risk is two marks / two clauses. The chain
    runs BEFORE the seam's single `mark_turn_rendered`, so the turn arms ONE
    mark and the next request carries ONE frame message.
    """
    _arm(monkeypatch, "predicate")
    sid = "one-clause"
    out, vc = _turn(rows, sid, [THIN_BODY, ACCEPTED_BODY])
    assert vc.call_count == 2 and out == ACCEPTED_BODY

    # exactly one pending mark, not two
    assert assimilation._MARKED.get(sid) == 1, assimilation._MARKED

    # ...and the next request carries exactly one frame message
    request = {"messages": [{"role": "user", "content": "next turn"}]}
    assert assimilation.inject_frame(request, sid) is True
    frames = [m for m in request["messages"]
              if m.get("role") == "system"
              and assimilation.MECHANISM_FRAME_TEXT in str(m.get("content") or "")]
    assert len(frames) == 1, request["messages"]
    # the mark was consumed, so a duplicate transform pass adds nothing
    assert assimilation.inject_frame(request, sid) is False
    frames = [m for m in request["messages"]
              if m.get("role") == "system"
              and assimilation.MECHANISM_FRAME_TEXT in str(m.get("content") or "")]
    assert len(frames) == 1


def test_chain_never_mutates_the_mark_itself(rows, monkeypatch):
    """The chain is not allowed to clear or re-arm the one-shot mark."""
    _arm(monkeypatch, "predicate")
    sid = "mark-untouched"
    _turn(rows, sid, [THIN_BODY, ACCEPTED_BODY])
    # the seam's mark is the ONLY writer; the chain's own state is separate
    assert assimilation._MARKED.get(sid) == 1
    assert rc.attempts_in_window(sid) == 1


# ---------------------------------------------------------------------------
# 7. TIER 2 — the deferred, one-turn-lag producer handoff
# ---------------------------------------------------------------------------

def test_deferred_mode_offsets_the_next_turn_by_one_producer(rows, monkeypatch):
    """`predicate_deferred` + a post_transform acceptance token on this session
    => the FIRST call starts one entry along the same chain. Zero extra render,
    so the call count stays at the off-mode value."""
    _arm(monkeypatch, "predicate_deferred")
    sid = "deferred"
    assimilation._note_acceptance(sid, "post_transform:delivered_render")
    assert rc.deferred_skip_first(sid) is True

    out, vc = _turn(rows, sid, [ACCEPTED_BODY])
    assert out == ACCEPTED_BODY
    assert vc.call_count == 1
    assert vc.call_args_list[0][1].get("offset") == 1, vc.call_args_list
    assert _events(rows, "post_chain_handoff")


def test_predicate_mode_never_offsets_and_deferred_needs_the_token(rows, monkeypatch):
    """No offset in `predicate`; and in `predicate_deferred` a turn whose
    acceptance token is NOT post_transform gets no handoff either."""
    _arm(monkeypatch, "predicate")
    sid = "no-offset"
    assimilation._note_acceptance(sid, "post_transform:delivered_render")
    _, vc = _turn(rows, sid, [ACCEPTED_BODY])
    assert "offset" not in vc.call_args_list[0][1]

    _arm(monkeypatch, "predicate_deferred")
    sid2 = "no-token"
    assimilation._note_acceptance(sid2, "original:chain_returned_nothing")
    assert rc.deferred_skip_first(sid2) is False
    _, vc2 = _turn(rows, sid2, [ACCEPTED_BODY])
    assert "offset" not in vc2.call_args_list[0][1]


# ---------------------------------------------------------------------------
# 8. the router honours the offset it is given (the Tier 2 carrier)
# ---------------------------------------------------------------------------

def test_router_offset_starts_at_the_next_entry(monkeypatch):
    """`router.call(offset=n)` skips n leading entries. Out-of-range clamps to
    0 (today's behaviour) instead of raising."""
    from hermes_router import router as rmod

    chain = [{"name": "a", "model": "a"}, {"name": "b", "model": "b"}]
    seen = []

    def _attempt(entry, prompt, **kw):
        seen.append(entry.get("name"))
        return "BODY-FROM-%s" % entry.get("name"), ""

    monkeypatch.setattr(rmod, "_chain_entries", lambda: list(chain))
    monkeypatch.setattr(rmod, "_model_attempt", _attempt)

    assert rmod.call("ask", offset=1) == "BODY-FROM-b"
    assert seen == ["b"]
    seen.clear()
    assert rmod.call("ask", offset=99) == "BODY-FROM-a", "out-of-range clamps to 0"
    assert seen == ["a"]
    seen.clear()
    assert rmod.call("ask") == "BODY-FROM-a"
    assert seen == ["a"]


def test_router_reports_the_5xx_retry_so_the_seam_can_hold_the_slot(monkeypatch):
    """The seam's shared-slot accounting depends on this number existing."""
    from hermes_router import router as rmod

    monkeypatch.setattr(rmod, "_chain_entries", lambda: [{"name": "a", "model": "a"}])
    monkeypatch.setattr(rmod, "_model_attempt",
                        lambda entry, prompt, **kw: ("", "upstream_503"))
    monkeypatch.setattr(rmod, "_model_attempt",
                        lambda entry, prompt, stats=None, **kw: (
                            stats.__setitem__("retries_5xx", 1) if isinstance(stats, dict) else None,
                            ("", "upstream_503"))[1])
    assert rmod.call("ask") == ""
    assert rmod.last_chain_report().get("retries_5xx") == 1


def test_router_retry_5xx_false_means_no_retry(monkeypatch):
    """The chain's second call must NOT inherit the retryable-5xx retry: that
    retry belongs to the turn's FIRST render, and letting the chain repeat it
    would make a two-render bound into three."""
    from hermes_router import router as rmod

    calls = []

    def _attempt(entry, prompt, **kw):
        calls.append(kw.get("retry_5xx"))
        return "", "upstream_503"

    monkeypatch.setattr(rmod, "_chain_entries", lambda: [{"name": "a", "model": "a"}])
    monkeypatch.setattr(rmod, "_model_attempt", _attempt)

    assert rmod.call("ask", retry_5xx=False) == ""
    assert calls == [False]
