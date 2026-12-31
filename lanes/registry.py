"""lanes/registry.py — compatibility shim; body is kernel/contracts/lane.py.

M04-07B (S5 step 1, E9): the lane registry data (LaneContract, LaneSpec, the
registered-lane store `_IDS` and every accessor) moved verbatim into the L0
contract layer. This path is a sys.modules alias, not a copy: every attribute
read AND write (monkeypatch.setattr / setitem on `_IDS`) lands on the one
module object, so `lanes.registry.X is kernel.contracts.lane.X` and the store
cannot fork. Retires in M04-07H when the importers read the kernel path.
"""
import sys as _sys

from ..kernel.contracts import lane as _impl

_sys.modules[__name__] = _impl
