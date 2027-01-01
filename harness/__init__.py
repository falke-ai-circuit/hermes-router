"""harness/ — the seam layer between the host plugin hooks and the pipeline bodies.

M04-07FC (S5 step 5c) created the first seam module (seam_llm_request.py). The
remaining seams land with the steps that move their bodies: seam_llm_output.py,
seam_llm_execution.py, seam_terminal_output.py (FD/FE) and wiring.py / hooks.py
(step 6, M04-07G).
"""
