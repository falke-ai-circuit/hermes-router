"""features/banners/frame.py — ONE framed emission for every router emit.

Owner ruling (2026-12-19): every router emit is framed — banner and render,
all three lanes, and every lane that registers later. The bar is FIRST on every
line: a reader sees at a glance that the text is the router's material and not
main's words.

Showing levels are per-lane knobs in plugin.yaml (one vocabulary, all lanes):

  off     -> nothing emitted at all
  banner  -> the lane's banner line only (tokens, model, cost, trigger)
  render  -> the lane's complete block, banner line at the BOTTOM

The frame is Telegram's own blockquote line prefix (`> `): the Hermes
MarkdownV2 converter keeps it verbatim and the client draws the left rail
beside every line of the block. Two converter facts shape the body:

  * a fenced code block cannot live inside a quote (the converter escapes the
    fences there), so each code line is emitted as an inline code line;
  * a blank quote line must carry a character, so blanks carry U+200B.

Never raises: a frame failure returns the text un-framed.
"""
from __future__ import annotations

import re
from typing import Iterable

#: Telegram blockquote line prefix — the frame bar, first on every line.
FRAME_BAR = "> "
#: M98 (owner ruling 2026-12-19): every router emit is TITLED with the plugin
#: name first, so a reader sees at a glance the bytes are the router plugin's
#: and not main's prose.
RENDER_TITLE = "HERMES-ROUTER RENDER/1"
BANNER_TITLE = "HERMES-ROUTER BANNER/1"
#: A quote line needs a character after the space; a blank line carries U+200B.
_BLANK = FRAME_BAR + "\u200b"
#: Fence opener: ``` or ~~~ with an optional info string.
_FENCE_RE = re.compile(r"^\s{0,3}(`{3,}|~{3,})\s*[^`]*$")
_HEADING_RE = re.compile(r"^#{1,6}\s+(.+?)\s*$")
#: The unc render's field glyph; the frame bar replaces it at display time.
_FIELD_GLYPH = "\u258c"


def _bar_line(line: str) -> str:
    """One plain line -> one framed line (blank lines keep the bar too)."""
    if not str(line or "").strip():
        return _BLANK
    return FRAME_BAR + line


def _code_line(line: str) -> str:
    """A code-block line inside the frame: inline code when it can carry one.

    A single-backtick span cannot contain a backtick (the converter's span
    stash closes on the next run), so such a line ships as plain framed text.
    """
    body = str(line or "").rstrip()
    if not body.strip():
        return _BLANK
    if "`" in body:
        return FRAME_BAR + body
    return FRAME_BAR + "`" + body + "`"


def frame_lines(text: str) -> str:
    """Raw markdown block -> the framed block. Every line starts with the bar.

    - leading `▌` (the render contract's field glyph) is dropped — the bar is
      first instead of it;
    - `### X` becomes `**X**`: a heading does not convert inside a quote line;
    - a fenced code block becomes inline-code lines (never a raw fence).
    """
    try:
        out = []
        in_fence = False
        for raw in str(text or "").replace("\r\n", "\n").split("\n"):
            line = raw.rstrip()
            if _FENCE_RE.match(line):
                in_fence = not in_fence
                continue
            if in_fence:
                out.append(_code_line(line))
                continue
            stripped = line.lstrip()
            if stripped.startswith(_FIELD_GLYPH):
                line = stripped[len(_FIELD_GLYPH):].lstrip(" ")
            m = _HEADING_RE.match(line.strip())
            if m:
                line = "**" + m.group(1).strip("*").strip() + "**"
            out.append(_bar_line(line))
        return "\n".join(out)
    except Exception:  # noqa: BLE001 — a frame never costs a turn
        return str(text or "")


def banner_block(lines: Iterable[str]) -> str:
    """The ONE banner block: one framed line per lane that fired. "" when none."""
    try:
        kept = [str(x).strip() for x in (lines or []) if str(x).strip()]
        if not kept:
            return ""
        return frame_lines("\n".join(kept))
    except Exception:  # noqa: BLE001
        return ""


def header_line(lane: str, alias: str, domain: str = "\u2014",
                state: str = "advisory") -> str:
    """The ONE block header for every lane:
    HERMES-ROUTER RENDER/1 · lane · alias · domain · state."""
    return "**%s \u00b7 %s \u00b7 %s \u00b7 %s \u00b7 %s**" % (
        RENDER_TITLE, str(lane or "").strip(), str(alias or "").strip(),
        str(domain or "").strip() or "\u2014", str(state or "").strip() or "advisory")


def has_header(material: str) -> bool:
    """True when the material already opens with its own RENDER/1 header line."""
    try:
        first = str(material or "").lstrip().split("\n", 1)[0]
        head = first.lstrip("#").strip().lstrip("*").strip()
        return head.startswith(RENDER_TITLE) or head.startswith("RENDER/1")
    except Exception:  # noqa: BLE001
        return False


def lane_block(material: str, banner_line: str = "",
               header: str = "") -> str:
    """The ONE render block: [header] + framed material + banner line at bottom."""
    try:
        body = str(material or "")
        if header and not has_header(body):
            body = header + "\n" + body
        block = frame_lines(body)
        bl = str(banner_line or "").strip()
        if bl:
            block = block + "\n" + frame_lines(bl)
        return block
    except Exception:  # noqa: BLE001
        return str(material or "")


def emit(level: str, material: str = "", banner_line: str = "",
         header: str = "") -> str:
    """The ONE emit: off -> "", banner -> framed banner line, render -> block."""
    lvl = str(level or "").strip().lower()
    try:
        if lvl == "banner":
            return banner_block([banner_line]) if str(banner_line or "").strip() else ""
        if lvl == "render":
            return lane_block(material, banner_line, header)
        return ""
    except Exception:  # noqa: BLE001
        return ""
