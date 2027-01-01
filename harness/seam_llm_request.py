"""harness/seam_llm_request.py — the PRE hook seam (S5 step 5c, M04-07FC).

The plugin's `llm_request` middleware entry point: a thin seam over
pipeline/orchestrate.py::pre_body (the hook body moved there verbatim). Nothing
is cached here — `on_llm_request` resolves `pre_body` on the pipeline module at
CALL time, so a monkeypatch on either module attribute still intercepts.
"""
from __future__ import annotations

from ..pipeline import orchestrate as _orchestrate


def on_llm_request(*, request, original_request, **context) -> dict:
    """Enter the PRE hook body (pipeline/orchestrate.py::pre_body)."""
    return _orchestrate.pre_body(
        request=request, original_request=original_request, **context)
