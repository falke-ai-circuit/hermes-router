"""kernel/contracts/decision.py — the delivery-decision reason tokens (L0 data).

M04-03 S4 (r8 edge ledger E15): the decision table itself moved from
core/delivery_decision.py to pipeline/deliver.py, but core/turn_provenance.py
still reads the "main complied" token. Keeping the token here (L0) lets the
kernel side import it without a kernel -> pipeline edge; pipeline/deliver.py
re-exports it, so ``deliver.REASON_MAIN_COMPLIED`` is the same string object.

Add a token here only when a LOWER layer needs it (core/ or kernel/); tokens
only the pipeline and above read stay in pipeline/deliver.py.
"""

REASON_MAIN_COMPLIED = "main_complied"
