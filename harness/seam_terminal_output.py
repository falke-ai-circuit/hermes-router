"""harness/seam_terminal_output.py — the TERMINAL hook seam (S5 step 5e, M04-07FE).

The plugin's `transform_terminal_output` hook entry point: a thin seam over
pipeline/orchestrate.py::terminal_body (the hook body moved there verbatim).
Nothing is cached here — `on_transform_terminal_output` resolves `terminal_body`
on the pipeline module at CALL time, so a monkeypatch on either module
attribute still intercepts.
"""
from __future__ import annotations

from typing import Any

from ..pipeline import orchestrate as _orchestrate


def on_transform_terminal_output(*, command: str = "", output: Any = None,
                                 returncode: int = 0, task_id: str = "",
                                 env_type: str = "",
                                 **context) -> None:
    """Enter the TERMINAL hook body (pipeline/orchestrate.py::terminal_body)."""
    return _orchestrate.terminal_body(
        command=command, output=output, returncode=returncode,
        task_id=task_id, env_type=env_type, **context)
