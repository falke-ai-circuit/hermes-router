"""core.config_access — compatibility shim; body is kernel/config/access.py (M04-01R option B)."""
import sys as _sys

from hermes_router.kernel.config import access as _impl

_sys.modules[__name__] = _impl
