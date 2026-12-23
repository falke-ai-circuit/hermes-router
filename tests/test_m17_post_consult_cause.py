"""R78U M17 — the POST consult must produce text when it RUNS, and must NAME
why when it does not.

Live (conductor pass 3, post-deploy): 5 orchestrator fires, all
`audit_gate_returned returned=none chars=0`; the only cause token on any row
was the generic `post_consult_failed`. The terminal row must carry the real
class the consult reported (6.33.0 retired the daily-cap sizing arm this file
was written beside; the cause-naming contract below is unchanged).
"""
from types import SimpleNamespace

from hermes_router import anchor_exec as ax
from hermes_router import completion_audit as ca
from hermes_router import router_core

PRICING = {"frontier-x": {"input_per_1m": 3.0, "output_per_1m": 75.0}}
RESP = "Done. " + "The change is in place and the build is green. " * 20
ASK = "fix the audit lane and report the evidence"


class _Chain:
    def __init__(self):
        self.pricing = PRICING
        self.endpoint = SimpleNamespace(
            model="frontier-x", base_url="https://frontier.invalid",
            api_key="k", provider="x")

    def endpoint_for(self, name):
        return self.endpoint


def test_audit_gate_terminal_row_carries_the_real_cause(monkeypatch):
    """`returned=none` is never causeless: the gate records WHY it stood down."""
    events = []
    monkeypatch.setattr(ca, "_log", lambda ev, **kw: events.append((ev, kw)))
    monkeypatch.setattr(ca, "_log_pair", lambda stage, ok, **kw: events.append(
        ("higher_self_pair", dict(kw, stage=stage, paired=ok))))
    monkeypatch.setattr(ca, "audit_topology", lambda: "sync")
    monkeypatch.setattr(ca, "audit_sync_seconds", lambda: 24)
    monkeypatch.setattr(ca, "audit_enabled", lambda: True)
    monkeypatch.setattr(ca, "eligible", lambda *a, **k: (True, "test"))
    monkeypatch.setattr(ca, "is_closure_response", lambda a, r: False,
                        raising=False)
    monkeypatch.setattr(ca, "stash_verdict", lambda *a, **k: None)
    monkeypatch.setattr(router_core, "post_audit_min_turns", lambda: 99)

    def _sync(*a, **k):
        k["diag"]["reason"] = "consult_raised"
        k["diag"]["detail"] = "RuntimeError: provider down"
        return None

    monkeypatch.setattr(ca, "run_completion_audit_sync", _sync)
    ca._set_gate_cause("")
    out = ca.audit_gate("s-m17-cause", RESP, ask_override=ASK,
                        context={"request": {"messages": [
                            {"role": "tool", "content": "ok"}] * 60}})
    assert out is None
    assert ca.gate_cause() == "consult_raised", ca.gate_cause()
    empty = [kw for e, kw in events if e == "completion_audit_consult_empty"]
    assert empty and empty[0].get("cause") == "consult_raised", events


def test_a_skip_sets_the_cause_too(monkeypatch):
    """The ordinary skip path (short unpaired reply) also names its cause."""
    monkeypatch.setattr(ca, "_log", lambda ev, **kw: None)
    monkeypatch.setattr(ca, "_log_pair", lambda *a, **k: None)
    monkeypatch.setattr(ca, "audit_enabled", lambda: True)
    ca._set_gate_cause("")
    assert ca.audit_gate("s-m17-skip", "ok", ask_override=ASK) is None
    assert ca.gate_cause() == "response_too_short_unpaired", ca.gate_cause()
