"""kernel/contracts/ — L0 port contracts the composition root fills (ARCH_SPEC_FIT §1).

Seeded by M02B-05 (S2b) with ``ports.py``: ``ShownSha`` (r8 E16). The kernel
imports nothing from the router; implementations are wired by gate/registration.
"""
from . import ports  # noqa: F401 — package re-export

#: r8 E16 parity port (see ports.ShownSha).
ShownSha = ports.ShownSha

#: r8 E10 attestation-arming port (see ports.AttestationArmed).
AttestationArmed = ports.AttestationArmed
#: anchor-chain read port (see ports.AnchorChain).
AnchorChain = ports.AnchorChain
#: lane envelope builder port (see ports.EnvelopeBuild).
EnvelopeBuild = ports.EnvelopeBuild

#: persona card/thread/method source (see ports.PersonaCardSource).
PersonaCardSource = ports.PersonaCardSource
