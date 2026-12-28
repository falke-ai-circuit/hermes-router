"""kernel/contracts/ports.py — L0 port protocols (r8 E16; ARCH_SPEC_FIT §1).

A port is the typed seam a lower layer accepts from the composition root
instead of importing the layer above it. The kernel defines only the shape;
the wiring (`gate/registration.py`) supplies the implementation.

Landed by M02B-05 (S2b): ``ShownSha`` — the display-edge reader the injector's
parity oracle (`features/banners/unified_inject.py::_shown_sha`) used to reach
by importing ``gate.registration`` (the E16 upward edge).

``Clock`` and ``Hub`` from r9's §1 list are NOT defined here: at head no
cross-layer call site asks for either through a port (clock reads are local
`time` calls, the hub is reached only from gate/hub code itself), and a port
with no caller would be an invented contract. They land with their first real
call site.
"""
from __future__ import annotations

from typing import Optional, Protocol, Sequence, runtime_checkable


@runtime_checkable
class ShownSha(Protocol):
    """Display-edge material reader for the emit parity oracle (r8 E16).

    Implemented by the composition root (`gate/registration.py`) over its
    display edge (`_lane_display_material`). Returns the bytes the display
    renders for ``lane`` — the injector hashes that with ``sha8`` and compares
    it to ``sha8(injected)``, so a display-side byte flip makes parity 0
    measurable. Returns ``""`` when the display edge cannot render the lane.

    Args:
        lane: display lane id (``uncensored`` / ``decision`` / ``frontier`` ...).
        material: the lane's stored text as read by the injector.
        session_id: the session the material belongs to.
        blocks: the delivered (post-cap) blocks, in carrier order, when known.
    """

    def __call__(self, lane: str, material: str, session_id: str = "",
                 blocks: Optional[Sequence[str]] = None) -> str: ...
