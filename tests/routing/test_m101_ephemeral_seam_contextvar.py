"""M101: the ephemeral-seam guard must survive the bounded-hook worker thread.

M34-01 declared a background-review pass "not the user's turn" by reading
`threading.current_thread().name`. Hermes' timeout-bounded hook dispatch
(hermes_cli/plugins_dispatch._run_hook_callback_bounded) runs every
`transform_llm_output` callback on a `hermes-hook-*` daemon thread with the
caller's ContextVars copied — the thread name is therefore never "bg-review"
inside the hook, and the guard went dead.

Measured live (conductor, 2026-12-19 19:45-19:46 UTC): a background-review
fork produced a 2210-char body; the guard did not fire, the fork's body got
the 2044-char uncensored render + 3005-char frontier material appended
(`shipped_chars=7172`), while the user's own 4634-char reply had already gone
out at 19:45:18 with `render_display_skipped reason=no_material`. Nothing was
visible because the render was attached to a body nobody reads.

The fix reads the host's own declaration from the ContextVar it DOES carry
across that thread boundary: `tools.skill_provenance.get_current_write_origin()`
== "background_review" (bound by turn_context from
`review_agent._memory_write_origin`). Thread name stays as the first probe.

These tests pin:
  (a) the ContextVar alone (no thread name) marks the seam ephemeral;
  (b) POST passes a review body through untouched and logs post_seam_skip;
  (c) PRE returns the request without touching it and logs pre_seam_skip;
  (d) an ordinary thread/context stays eligible (fail OPEN).
"""
from __future__ import annotations

import threading

import pytest

import hermes_router as plugin
from hermes_router.core import turn_provenance as tp

SID = "api_1797709999_m101"
BODY = ("Reviewed the conversation: the router emit contract is now titled "
        "HERMES-ROUTER RENDER/1. No further action.")


def _request(text="do the thing", model="minimax-m3"):
    return {
        "model": model,
        "messages": [
            {"role": "system", "content": "You are a helpful assistant."},
            {"role": "user", "content": text},
        ],
    }


@pytest.fixture()
def bg_review_origin(monkeypatch):
    """The host's declaration as the bounded-hook worker sees it: the
    write-origin ContextVar, on a thread whose name is NOT a seam mark."""
    import tools.skill_provenance as sp

    assert sp.get_current_write_origin() == "foreground"

    def _fake_origin(origin):
        tok = sp.set_current_write_origin(origin)

        def _restore():
            sp.reset_current_write_origin(tok)

        return _restore

    restore = None

    def _arm():
        nonlocal restore
        restore = _fake_origin("background_review")
        return restore

    yield _arm
    if restore is not None:
        try:
            restore()
        except Exception:  # noqa: BLE001 — contextvar was already reset
            pass


def _on_worker_thread(fn, name="hermes-hook-on_transform_llm_output_guarded"):
    """Run *fn* on a thread named like the host's bounded-hook worker.

    The host copies the caller's ContextVars into the worker
    (hermes_cli/plugins_dispatch._run_hook_callback_bounded:
    ``context = contextvars.copy_context()`` -> ``context.run(cb, ...)``), so
    the probe must do the same — a bare Thread would start with a fresh
    context and prove nothing.
    """
    import contextvars

    ctx = contextvars.copy_context()
    result = {}

    def _run():
        result["value"] = ctx.run(fn)

    t = threading.Thread(target=_run, name=name)
    t.start()
    t.join(10)
    return result.get("value")


def test_contextvar_alone_marks_the_seam_ephemeral(bg_review_origin):
    """No thread name — only the host's write-origin ContextVar."""
    bg_review_origin()

    def _probe():
        assert threading.current_thread().name.startswith("hermes-hook-")
        return tp.is_ephemeral_seam()

    got = _on_worker_thread(_probe)
    assert got is True, (
        "the write-origin ContextVar must mark the seam ephemeral on a "
        "bounded-hook worker thread: %r" % (got,))


def test_ordinary_thread_and_context_stay_eligible():
    """Fail OPEN: no declaration → not a seam (the user's turn keeps routing)."""
    assert tp.is_ephemeral_seam() is False
    assert _on_worker_thread(tp.is_ephemeral_seam) is False


def test_post_seam_skips_a_review_body_carried_by_the_contextvar(
        bg_review_origin, monkeypatch):
    """The review fork's body passes through untouched — never routed."""
    calls = {"n": 0}

    def fake_call(prompt, **kwargs):
        calls["n"] += 1
        return "RENDER-THAT-MUST-NOT-BE-PRODUCED"

    monkeypatch.setattr(plugin.router, "call", fake_call)
    bg_review_origin()

    logged = []
    monkeypatch.setattr(plugin._hub(), "_log_route",
                        lambda *a, **kw: logged.append(kw))

    out = _on_worker_thread(lambda: plugin.on_transform_llm_output(
        response_text=BODY, session_id=SID, model="glm-5.3-flash",
        platform="telegram"))
    assert calls["n"] == 0, "an ephemeral seam body must not be rendered"
    assert out in (None, BODY), "an ephemeral body passes through untouched"
    skips = [r for r in logged
             if r.get("event_detail") == "post_seam_skip"
             and r.get("reason") == "ephemeral_seam_not_user_turn"]
    assert skips, "post_seam_skip must name the seam: %r" % (logged,)
    assert skips[0].get("seam") == "ctx:write_origin"


def test_pre_seam_skips_a_review_turn_without_touching_the_request(
        bg_review_origin, monkeypatch):
    """The PRE half: the review fork's llm_request gets nothing injected."""
    bg_review_origin()
    req = _request()
    snapshot = [dict(m) for m in req["messages"]]
    logged = []
    monkeypatch.setattr(plugin._hub(), "_log_route",
                        lambda *a, **kw: logged.append(kw))

    out = _on_worker_thread(lambda: plugin.on_llm_request(
        request=req, original_request=req, session_id=SID))
    assert out == {"request": req} or out == {}, (
        "a skipped PRE returns a pass-through envelope: %r" % (out,))
    assert req["messages"] == snapshot, "the review request is left untouched"
    skips = [r for r in logged
             if r.get("event_detail") == "pre_seam_skip"
             and r.get("reason") == "ephemeral_seam_not_user_turn"]
    assert skips, "pre_seam_skip must be logged: %r" % (logged,)


def test_user_turn_still_passes_the_guard(monkeypatch):
    """No declaration → the guard does not fire (fail OPEN)."""
    req = _request()
    logged = []
    monkeypatch.setattr(plugin._hub(), "_log_route",
                        lambda *a, **kw: logged.append(kw))
    plugin.on_llm_request(request=req, original_request=req, session_id=SID)
    assert not [r for r in logged
                if str(r.get("event_detail") or "").endswith("seam_skip")], (
        "an ordinary turn must not be skipped as ephemeral")
