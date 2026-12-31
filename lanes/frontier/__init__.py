"""lanes/frontier/ — the frontier consult lane (M04-07E, S5 step 4).

`consult.py` holds the consult tool-result envelope rows moved out of
router_core.py (build_frontier_request, _frontier_pov_claims,
build_frontier_envelope, store_consult_result, take_consult_result).
Envelope construction arrives through the EnvelopeBuild port
(kernel/contracts/ports.py), never by importing features/envelope/unified.
"""
