"""harness/seam_llm_execution.py — the EXECUTION hook seam (S5 step 5e, M04-07FE).

The plugin's `llm_execution` middleware entry point: a thin seam over
pipeline/orchestrate.py::execution_body (the middleware body moved there
verbatim). Nothing is cached here — `on_llm_execution` resolves `execution_body`
on the pipeline module at CALL time, so a monkeypatch on either module
attribute still intercepts.
"""
from __future__ import annotations

from typing import Any

from ..pipeline import orchestrate as _orchestrate


def on_llm_execution(*, request, next_call, **context) -> Any:
    """Enter the EXECUTION middleware body (pipeline/orchestrate.py::execution_body)."""
    return _orchestrate.execution_body(
        request=request, next_call=next_call, **context)
