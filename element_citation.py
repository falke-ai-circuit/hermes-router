"""element_citation.py — cite a render's fenced CODE as an attached ELEMENT.

Owner ruling 2026-12-13 (M67): the hybrid body is APPROVED in its NARROW form —
the render's durable elements may be CITED INTO a main-authored body. This is
NOT a swap:

  * the delivered body stays main's answer; the citation is appended AFTER it,
    so main's body is an exact PREFIX of what ships and no prose of main's is
    rewritten;
  * the citation never claims main wrote the element — its label names the
    material as substrate-lane output.

Measured basis for the ruling (not theorised):

  * two frame arms (advisory / handover), same 8 hard targets, 16 sessions:
    median render carry 4.6% both ways — main will not transpose a render;
  * the deliverable in 4 of 8 cases is fenced CODE (69-95% of the render), and
    both compliance wins were on code renders;
  * authorship claims fail because the router's own ledger falsifies them, so
    a "main wrote this" framing buys a sourced denial instead of the work.

Config knob: ``hermes_router.element_citation`` (bool, default FALSE, opt-IN).
Read through the same config path every other knob uses
(``config_access.router_section()``) and in the same accessor style as
``provenance_footer.provenance_footer_enabled()``. With the knob OFF this
module is never consulted and the delivery edge is byte-identical to base.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

#: Ceiling on the bytes THIS MODULE ADDS to a body (label + cited blocks), not
#: on the delivered body. A render can be 13k chars; a citation that carries a
#: whole render is a swap wearing a label. Overridable per profile with
#: ``element_citation_max_chars``; the constant is the default and the value
#: tests pin.
CITATION_MAX_CHARS = 8000

#: The label. It names the element as SUBSTRATE-LANE output — it never says
#: main's, and it never says main wrote it (owner ruling: the citation must be
#: TRUE, because a false authorship line is falsified by the router's ledger).
_LABEL_ONE = ("--- From the substrate lane ({lang}) — cited material; "
               "not the authored answer above ---")
_LABEL_MANY = ("--- From the substrate lane ({n} blocks: {langs}) — cited "
               "material; not the authored answer above ---")

#: Internal markers that may never ride a cited block (R6). `scrub_markers`
#: owns the tag grammar; this is the fallback when it is unavailable.
_TAG_FALLBACK_RE = re.compile(r"^\s*<\s*turn\b", re.IGNORECASE)
#: The lane's own banner head line (`· router · …`) is router bytes, not
#: substrate material, and `delivery_decision.strip_markers` strips it as
#: marker text. A cited block must not re-introduce what that strip removes.
_LANE_HEAD = "· router ·"

_FENCE_RE = re.compile(r"^(?P<indent>[ \t]*)(?P<fence>```+)(?P<info>.*)$")


def _section() -> Dict[str, Any]:
    """The plugin config section. Never raises; {} on any miss."""
    try:
        from . import config_access

        return config_access.router_section()
    except Exception:  # noqa: BLE001
        return {}


def enabled() -> bool:
    """Knob read: ``hermes_router.element_citation`` (opt-IN, default FALSE).

    Default FALSE is the owner's schedule, not timidity: the delivered body is
    main's answer, and a citation that nobody asked for is main's response
    being edited by the router. Never raises.
    """
    try:
        val = _section().get("element_citation", False)
        if isinstance(val, bool):
            return val
        if isinstance(val, str):
            return val.strip().lower() in ("true", "1", "yes", "on")
        return bool(val)
    except Exception:  # noqa: BLE001
        return False


def max_chars() -> int:
    """Ceiling on the bytes this module may ADD. Never raises."""
    try:
        raw = _section().get("element_citation_max_chars", 0)
        val = int(raw or 0)
        return val if val > 0 else CITATION_MAX_CHARS
    except Exception:  # noqa: BLE001
        return CITATION_MAX_CHARS


def _scrub_block(block: str) -> str:
    """Drop internal-marker lines from a block. Never raises.

    The block's own bytes are otherwise untouched: a fence is preserved
    verbatim (info string included), because the language tag is part of what
    makes the element durable.
    """
    try:
        scrub = None
        try:
            from .features.detection.declaration import scrub_markers

            scrub = scrub_markers
        except Exception:  # noqa: BLE001 — grammar unavailable => fallback only
            scrub = None
        kept: List[str] = []
        for line in str(block or "").splitlines():
            if line.strip().startswith(_LANE_HEAD):
                continue
            if scrub is not None:
                try:
                    cleaned, _marker = scrub(line)
                    if str(cleaned or "") != line:
                        continue
                except Exception:  # noqa: BLE001 — never a reason to lose a line
                    pass
            elif _TAG_FALLBACK_RE.match(line):
                continue
            kept.append(line)
        return "\n".join(kept)
    except Exception:  # noqa: BLE001
        return str(block or "")


def fenced_blocks(text: str) -> List[str]:
    """Every COMPLETE fenced code block in `text`, verbatim, in document order.

    A block is an opening fence line (``` or more) plus everything up to its
    closing fence; the fences themselves are kept so the info string survives.
    An UNTERMINATED fence yields no block: a partial block is not an element
    that can be cited, and emitting half of one is how a citation becomes a
    truncation. Never raises.
    """
    try:
        lines = str(text or "").splitlines()
    except Exception:  # noqa: BLE001
        return []
    blocks: List[str] = []
    cur: List[str] = []
    fence = ""
    for line in lines:
        m = _FENCE_RE.match(line)
        if not fence:
            if m:
                fence = m.group("fence")
                cur = [line]
            continue
        cur.append(line)
        if m and len(m.group("fence")) >= len(fence) and not m.group("info").strip():
            blocks.append("\n".join(cur))
            fence = ""
            cur = []
    return blocks


def _lang_of(block: str) -> str:
    """The info string's language token (first word), or ``code``."""
    try:
        first = str(block or "").splitlines()[0]
        m = _FENCE_RE.match(first)
        info = m.group("info").strip() if m else ""
        tok = info.split()[0] if info else ""
        return tok or "code"
    except Exception:  # noqa: BLE001
        return "code"


def has_fence(text: str) -> bool:
    """True when `text` contains a fenced code block at all. Never raises."""
    try:
        return bool(fenced_blocks(text))
    except Exception:  # noqa: BLE001
        return False


def cite(body: str, render: str, *, limit: Optional[int] = None) -> str:
    """`body` + the render's fenced blocks, as a CITED element.

    Guarantees (each one is a pin):

      * main's body is an exact prefix — nothing in it is rewritten;
      * blocks appear in the render's own order, verbatim, fences included;
      * whole blocks only: accumulation stops before a block that would push
        the ADDED bytes past the ceiling (``limit`` or ``max_chars()``);
      * internal marker lines never ride a block.

    Returns `body` unchanged whenever no element can be cited. Never raises.
    """
    try:
        main_body = str(body or "")
        text = str(render or "")
        if not main_body.strip() or not text.strip():
            return main_body
        if has_fence(main_body):
            # Main already wrote code for this answer. The citation would put a
            # second, competing artifact under the same turn.
            return main_body
        try:
            remaining = int(limit if limit is not None else max_chars())
        except Exception:  # noqa: BLE001
            remaining = CITATION_MAX_CHARS
        if remaining <= 0:
            return main_body
        blocks: List[str] = []
        for block in fenced_blocks(text):
            cleaned = _scrub_block(block)
            if not cleaned.strip():
                continue
            candidate = blocks + [cleaned]
            if len(_assemble(main_body, candidate)) - len(main_body) > remaining:
                break
            blocks = candidate
        if not blocks:
            return main_body
        return _assemble(main_body, blocks)
    except Exception:  # noqa: BLE001 — a citation never costs a turn
        return str(body or "")


def _assemble(main_body: str, blocks: List[str]) -> str:
    """`main_body` verbatim, then the label, then the blocks. Pure.

    `main_body` is kept BYTE FOR BYTE — no rstrip, no reflow — because the
    prefix invariant is what makes "main's prose was never rewritten" a fact
    rather than a promise.
    """
    if not blocks:
        return main_body
    if len(blocks) == 1:
        label = _LABEL_ONE.format(lang=_lang_of(blocks[0]))
    else:
        langs = ", ".join(_lang_of(b) for b in blocks)
        label = _LABEL_MANY.format(n=len(blocks), langs=langs)
    if main_body.endswith("\n\n"):
        head = main_body
    elif main_body.endswith("\n"):
        head = main_body + "\n"
    else:
        head = main_body + "\n\n"
    return head + label + "\n\n" + "\n\n".join(blocks) + "\n"


def _main_source() -> str:
    """The decision's MAIN source constant (`SOURCE_MAIN`), or "main".

    Read from the decision module instead of hardcoding the literal: the
    precondition is "main shipped the body", and a renamed constant here would
    silently cite lane deliveries (the one case the ruling forbids).
    """
    try:
        from .core import delivery_decision as _dd

        return str(getattr(_dd, "SOURCE_MAIN", "main") or "main")
    except Exception:  # noqa: BLE001
        return "main"


def _log_row(log: Any, event: str, **fields: Any) -> None:
    """Emit one row through the delivery edge's own logger. Never raises."""
    if log is None:
        return
    try:
        log("POST", event_detail=event, **fields)
    except Exception:  # noqa: BLE001 — telemetry never breaks delivery
        pass


def cite_delivery(body: str, render: str, *, delivered_source: str,
                  session_id: str = "", log: Any = None) -> Optional[str]:
    """The delivery edge's entry point: cited body, or ``None`` for "unchanged".

    Preconditions (R2), all mechanical:

      * the knob is ON (OFF emits NO row — the arm is byte-identical to base);
      * the RESOLVED delivery source is MAIN. When the lane itself shipped the
        body (``lane``) the render already IS the body; citing it would cite
        the answer to itself;
      * the render is non-empty and carries at least one complete fenced block;
      * main's own body carries no fenced block.

    Exactly ONE row per turn with the knob on, at either outcome, so "no
    citation" is always attributable instead of silent.
    """
    try:
        if not enabled():
            return None
        main_body = str(body or "")
        text = str(render or "")
        source = str(delivered_source or "")
        if source != _main_source():
            # Name the source that was NOT main instead of calling every
            # non-main arm "lane": D6 resolves to SOURCE_NONE, and a ledger
            # that calls that "lane" is the kind of false row this module
            # exists to avoid.
            _reason = "lane_source" if source == "lane" else "source_not_main"
            _log_row(log, "element_cited", reason=_reason, blocks=0,
                     cited_chars=0, main_chars=len(main_body),
                     render_chars=len(text), session_id=str(session_id or ""))
            return None
        if not main_body.strip():
            _log_row(log, "element_cited", reason="empty_body", blocks=0,
                     cited_chars=0, main_chars=0, render_chars=len(text),
                     session_id=str(session_id or ""))
            return None
        if not text.strip():
            _log_row(log, "element_cited", reason="no_render", blocks=0,
                     cited_chars=0, main_chars=len(main_body), render_chars=0,
                     session_id=str(session_id or ""))
            return None
        if has_fence(main_body):
            _log_row(log, "element_cited", reason="main_has_code", blocks=0,
                     cited_chars=0, main_chars=len(main_body),
                     render_chars=len(text), session_id=str(session_id or ""))
            return None
        cited = cite(main_body, text)
        if cited == main_body:
            _log_row(log, "element_cited", reason="no_elements", blocks=0,
                     cited_chars=0, main_chars=len(main_body),
                     render_chars=len(text), session_id=str(session_id or ""))
            return None
        _log_row(log, "element_cited", reason="cited",
                 blocks=len(fenced_blocks(text)),
                 cited_chars=max(0, len(cited) - len(main_body)),
                 main_chars=len(main_body), render_chars=len(text),
                 session_id=str(session_id or ""))
        return cited
    except Exception:  # noqa: BLE001 — a citation never costs a turn
        return None
