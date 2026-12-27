"""Compatibility alias (M02B-03 S2a) — the implementation moved to
kernel/schema/envelope.py. This old path resolves to the SAME module object as
the new path (module identity is preserved), so every existing importer and
every monkeypatch through the old path acts on the moved module exactly as
before; the test suite stays unchanged. A later rider deletes this alias once
zero importers remain.
"""
import sys as _sys

try:  # plugin-root import (hermes_router.features.banners.*)
    from ...kernel.schema import envelope as _impl
except ImportError:  # bare-root import (tests import `features.*` directly)
    from kernel.schema import envelope as _impl

_sys.modules[__name__] = _impl
