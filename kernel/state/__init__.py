"""kernel/state/ — L0 state/index readers (ARCH_SPEC_FIT §1, r9').

Members:

* ``skills_index.py`` (M02B-07, EMIT-SCHEMA-2 §15 D1) — profile skills index
  reader behind ``context.card.procedures``.
* ``tools_index.py`` (M02B-09, EMIT-SCHEMA-2 §15 D2) — request-payload tools
  reader behind ``context.tools``.

Context builders (§15 / spec §6) sit in kernel/state or kernel/contracts
before ``pipeline/emit/context.py`` (M03-02) is written.
"""
from . import skills_index  # noqa: F401 — package re-export
from . import tools_index  # noqa: F401 — package re-export
