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

from typing import Any, Dict, Optional, Protocol, Sequence, runtime_checkable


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

@runtime_checkable
class AttestationArmed(Protocol):
    """Attestation-pilot arming reader (r8 E10; ruling M04-07AR §e).

    Implemented by the composition root (gate/registration.py::
    _wire_attestation_armed_port) over passes/dispatcher_pre.py::
    attestation_armed(). Replaces the `from .passes import dispatcher_pre`
    upward import that pipeline/orchestrate.py::_route_independence_armed used
    to make. Returns True when the profile is inside the armed pilot; False is
    the unarmed / unreadable answer (fail-closed: an unreadable arming reads
    UNARMED)."""

    def __call__(self) -> bool: ...


@runtime_checkable
class AnchorChain(Protocol):
    """Anchor-chain reads for pipeline/route/pending.py (ruling §e).

    Implemented by the composition root (gate/registration.py::
    _wire_anchor_chain_port) over anchor_chain.py, resolved at CALL time so a
    test monkeypatch on anchor_chain.load_anchor_chain still bites.

    primary_model() -> the anchor chain's primary model id, or None when no
    chain / no primary endpoint is configured. configured() -> True when an
    anchor chain is configured and carries a primary endpoint."""

    def primary_model(self) -> Optional[str]: ...

    def configured(self) -> bool: ...

@runtime_checkable
class EnvelopeBuild(Protocol):
    """Lane envelope builder for lanes/frontier/consult.py (spec §4 E13).

    Implemented by the composition root (gate/registration.py::
    _wire_envelope_build_port) over features/envelope/unified.py — which lands
    at its r8 home pipeline/emit/request.py (row 112) without a code change
    here. lanes may not import features (lanes-no-upward, no ignore exists), so
    the two builders arrive through this port; unset reads {} ("no envelope"),
    the same fail-closed answer a refusal gives.

    build_request(...) -> one lane-request/1 envelope.
    build_assimilation(...) -> one lane-assimilation/1 envelope."""

    def build_request(self, **kwargs: Any) -> Dict[str, Any]: ...

    def build_assimilation(self, **kwargs: Any) -> Dict[str, Any]: ...


@runtime_checkable
class PersonaCardSource(Protocol):
    """Narrow persona source for kernel/config/knobs.py::_persona_system_prompt
    (M04-07FA, S5 step 5a).

    The kernel may not import persona_card / method_card, so the composition
    root (gate/registration.py::_wire_knob_sources) installs an adapter that
    resolves both modules at CALL time (a monkeypatch on
    persona_card.build_persona_context / method_card.build_method_context
    still bites). Only the six calls the prompt builder makes are declared:

      chars_budget()                  -> persona card char budget (int)
      enriched_context(budget, ...)   -> budget-aware persona card text
      base_context()                  -> the plain persona card text
      thread_digest(msgs, max_chars, arc_asks) -> thread arc digest (or "")
      continuity_stub(msgs)           -> continuity stub when no digest
      method_context(ask=...)         -> skill-derived method card (or "")
    """

    def chars_budget(self) -> int: ...

    def enriched_context(self, budget: int, messages: Any = None) -> str: ...

    def base_context(self) -> str: ...

    def thread_digest(self, messages: Any, *, max_chars: int, arc_asks: int) -> str: ...

    def continuity_stub(self, messages: Any) -> str: ...

    def method_context(self, *, ask: str) -> str: ...
