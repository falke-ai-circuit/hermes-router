"""pipeline/route/ — pipeline routing sub-package (M04-07D, S5 step 3).

`pending.py` holds the PRE -> llm_execution pending-swap handoff (5 rows moved
out of router_core.py) and its state. `route_gate.py` (structure-map row 69)
keeps importing through the router_core shim until its own step.
"""
