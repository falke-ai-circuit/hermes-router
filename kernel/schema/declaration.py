"""kernel/schema/declaration.py — declaration types (EMIT-SCHEMA-2 §4–§5, r9′).

FieldSpec is ONE emit-table row: `{label, cap, required, hint}` (§4.5).
LaneDeclaration is ONE lane's closed declaration: its field specs, body
requirement, per-lane alias map (alias -> canonical, keyed by full label, §7 V3),
closed input key set (§5) and compose lane (§4.3).

DATA only — the rows live in declarations.py; this module holds the types and
never reads config, env or the router (§4.7 frozen constants).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple


@dataclass(frozen=True)
class FieldSpec:
    """One emit-table row: the label, its char cap, required flag and hint."""

    label: str
    cap: int = 0
    required: bool = False
    hint: str = ""


@dataclass(frozen=True)
class LaneDeclaration:
    """One compose lane's closed declaration (EMIT-SCHEMA-2 §4.2, §5)."""

    lane: str
    fields: Tuple[FieldSpec, ...] = ()
    body_required: bool = False
    body_hint: str = ""
    aliases: Tuple[Tuple[str, str], ...] = ()
    inputs: Tuple[str, ...] = ()
    compose: str = ""

    def label_specs(self) -> Tuple[FieldSpec, ...]:
        return tuple(self.fields)
