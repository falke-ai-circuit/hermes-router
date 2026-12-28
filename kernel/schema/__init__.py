"""kernel/schema/ — the emit-schema pack (ARCH_SPEC_FIT §1, r9').

S2a (M02B-03) is a PURE MOVE: the only modules here are the ones with a source
on disk today — ``fields.py`` (from features/banners/emit_fields.py) and
``envelope.py`` (from features/banners/emit_envelope.py).

Still to land (no source on disk; owned by M03-02, the EMIT-SCHEMA-2
implementation): the family registry (EMIT-ENVELOPE/2 vs legacy /1 version
gate), ``declaration.py``, ``declarations.py`` (lane rows + SPINE + input
sets), ``context.py`` (9-slot table + caps), and the absorption of
features/envelope/unified.py into ``envelope.py``.
"""
from . import context, declaration, declarations, fields, envelope  # noqa: F401 — M03-02 pack

# S2a (M02B-03): the frontier seam's G3a fault-injection probe in
# tests/decision_lane/test_v6345_frontier_schema.py keys on the imported name
# ``emit_fields``; the seam imports this alias so the probe still exercises the
# failure path with the test suite unchanged. Canonical path: kernel.schema.fields.
emit_fields = fields
emit_envelope = envelope
