"""harness/seam_llm_output.py — the POST hook seam (S5 step 5d, M04-07FD).

The plugin's `transform_llm_output` middleware entry point: a thin seam over
pipeline/orchestrate.py::post_body (the hook body moved there verbatim). Nothing
is cached here — `on_transform_llm_output` resolves `post_body` on the pipeline
module at CALL time, so a monkeypatch on either module attribute still
intercepts.
"""
from __future__ import annotations

from typing import Optional

from ..pipeline import orchestrate as _orchestrate


def on_transform_llm_output(*, response_text: str = "", session_id: str = "",
                            model: str = "", platform: str = "",
                            **context) -> Optional[str]:
    """Enter the POST hook body (pipeline/orchestrate.py::post_body)."""
    return _orchestrate.post_body(
        response_text=response_text, session_id=session_id, model=model,
        platform=platform, **context)
