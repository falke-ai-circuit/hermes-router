"""R34-19c / v6.33.0: there is NO turn-count cadence on the POST gate.

The old every-N-substantive-turns arm was a TIME trigger; the owner's rule for
this lane is "post on volume". A turn with no trigger now defers with the
generic `no_trigger` label, and the cadence knob does not exist.
"""
import inspect

from hermes_router import completion_audit as ca
from hermes_router import router_core

# ordinary mid-work status text: long enough to clear the length floor, not
# closure-shaped, no work mass.
BODY = "Pin green, moving on. " + ("worklog detail. " * 40)


def test_no_cadence_arm_in_the_gate():
    """The fire decision is work mass / shape, never the substantive-turn count."""
    src = inspect.getsource(ca.audit_gate)
    assert "audit_cadence_bypassed_for_pair" not in src
    assert "pair_deferred" not in src
    assert '"cadence"' not in src
    assert "work_mass_gate" in src and "post_reflection_fired" in src
    assert not hasattr(router_core, "post_audit_min_turns")


def test_advanced_turn_count_still_skips_with_no_trigger(monkeypatch):
    """3rd / 6th substantive turn with NO work mass must NOT fire a POST — the
    skip is labelled `no_trigger`, never `cadence` (v6.33.0 pin)."""
    sid = "sess-r34-19c-cadence"
    events = []
    monkeypatch.setattr(ca, "work_mass_gate", lambda ctx=None: {
        "fire": False, "tools": 0, "files": 0, "mutations": 0,
        "thr": 40, "files_thr": 5, "muts_thr": 10, "reason": "thin",
        "reworks": 0})
    monkeypatch.setattr(ca, "_already_reflected", lambda s: False,
                        raising=False)
    monkeypatch.setattr(ca, "audit_enabled", lambda: True)
    monkeypatch.setattr(ca, "is_closure_response", lambda a, r: False,
                        raising=False)
    monkeypatch.setattr(ca, "_log", lambda ev, **kw: events.append((ev, kw)))

    for turn in (1, 2, 3, 4, 5, 6):
        out = ca.audit_gate(sid, BODY,
                            ask_override="continuing with the next pin %d" % turn)
        assert out is None, "turn %d: a volume-less POST must not fire" % turn
        skips = [kw for ev, kw in events if ev == "audit_gate_skip"]
        assert any(kw.get("reason") == "no_trigger" for kw in skips), skips
        assert not any(kw.get("reason") == "cadence" for kw in skips), skips
        assert not any(ev == "post_reflection_fired" for ev, _ in events), events
    assert ca.gate_cause() == "no_trigger", (
        "the cause token must name the deferral, not stay empty")
