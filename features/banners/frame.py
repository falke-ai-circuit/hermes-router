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

import json
import re
from typing import Any, Iterable, Optional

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


#: Operator-only section label for the E5 envelope object (never in carrier, N1).
ENVELOPE_SECTION = "HERMES-ROUTER EMIT-ENVELOPE/2"
#: M04-08B: operator-only section label for the RENDER EMIT — the lane's ACTUAL
#: answer, shown beside the ENVELOPE EMIT at display level `envelope`.
RENDER_EMIT_SECTION = "HERMES-ROUTER EMIT-RENDER/1"
#: Display lane key -> emit lane id (same map the injector uses).
_EMIT_LANE = {"uncensored": "pre_render", "decision": "midturn",
              "frontier": "frontier", "audit": "audit"}


def render_emit(lane: str, pair: Optional[dict] = None) -> str:
    """The RENDER EMIT: what the lane ANSWERED, framed, with the pairing id.

    Operator-only (display edge, level `envelope`): the ACTUAL answer text (not
    a digest, not a header — the complete answer) plus the common id that
    pairs it with the lane's EMIT-ENVELOPE/2 object (route_id + turn_id).
    "" when there is no answer to show. Never raises.
    """
    try:
        p = dict(pair or {})
        ans = str(p.get("answer") or "")
        if not ans.strip():
            return ""
        meta = ("**%s** \u00b7 lane %s \u00b7 route %s \u00b7 turn %s \u00b7 "
                "model %s \u00b7 chars %d" % (
                    RENDER_EMIT_SECTION,
                    str(p.get("lane") or lane or ""),
                    str(p.get("route_id") or "") or "\u2014",
                    int(p.get("turn_id") or 0),
                    str(p.get("model") or "") or "\u2014",
                    len(ans)))
        return (RENDER_EMIT_SECTION + "\n" + frame_lines(ans) + "\n"
                + frame_lines(meta))
    except Exception:  # noqa: BLE001
        return ""


def envelope_object(lane: str, material: str = "", env: Optional[dict] = None,
                    ctx: Optional[dict] = None) -> Optional[dict]:
    """The EMIT-ENVELOPE/2 object for the operator display (E5, M03-11).

    Carries context keys (9-slot table), input digest, emit table, answer and
    delivery (incl. delivery.sha8 == the injected block's sha8 and provenance).
    OPERATOR-ONLY: called from frame.emit("envelope") on the display edge, never
    by the carrier (pipeline/emit/inject). Never raises; None on failure.
    """
    try:
        from ...kernel.schema import envelope as _ee
        from ...kernel.schema import fields as _ef
        from ...kernel.schema import declarations as _dc
        _ctx = dict(ctx or {})
        ln = str(lane or "").strip().lower()
        emit_lane = _EMIT_LANE.get(ln, ln or "pre_render")
        e = env if isinstance(env, dict) else _ee.build_lane(
            emit_lane, material,
            {"session_id": str(_ctx.get("session_id") or ""),
             "shown": True, "injected": bool(_ctx.get("injected", True)),
             "turn_id": int(_ctx.get("turn_id") or 0)})
        block = str(e.get("block") or "")
        prov = dict(e.get("provenance") or {})
        sha = str(prov.get("sha8") or _ee.sha8(block))
        cl = _ee.compose_lane(emit_lane)
        decl = _dc.LANE_DECLARATIONS.get(cl)
        emit_tbl = {
            "fields": ([{"label": f.label, "cap": int(f.cap),
                         "required": bool(f.required), "hint": str(f.hint or "")}
                        for f in decl.fields] if decl else []),
            "body": {"required": bool(getattr(decl, "body_required", False)),
                     "hint": "the reading preamble"},
        }
        context = {}
        try:
            from ...pipeline.emit import context as _cc
            context = dict(_cc.build_context(
                objective=_ctx.get("objective", ""),
                task=_ctx.get("task", ""),
                ask=_ctx.get("ask", ""),
                history=_ctx.get("history", ""),
                persona=_ctx.get("persona", "")) or {})
            context = dict(context.get("context") or context)
        except Exception:  # noqa: BLE001
            context = {}
        _deliv = dict(e.get("delivery") or {})
        delivery = {
            "provenance": prov,
            "sha8": sha,
            "shown": 1 if _ctx.get("shown", True) else 0,
            "injected": 1 if _ctx.get("injected", bool(e.get("injected"))) else 0,
            "late": 1 if e.get("late") else 0,
            "schema_ok": int(_deliv.get("schema_ok", 1)),
            "violations": list(_deliv.get("violations") or []),
        }
        answer = {
            "fields": _ef.fields_dict(block),
            "body": str(e.get("body") or ""),
            "basis": dict(_ctx.get("basis") or {}),
        }
        return {
            "schema": "EMIT-ENVELOPE/2",
            "lane": str(e.get("lane") or emit_lane),
            "lane_version": str(e.get("lane_version") or ""),
            "trigger": str(e.get("trigger") or _ctx.get("trigger") or ""),
            "kind": str(e.get("kind") or ""),
            "session_id": str(e.get("session_id") or _ctx.get("session_id") or ""),
            "turn_id": int(e.get("turn_id") or _ctx.get("turn_id") or 0),
            "route_id": str(e.get("route_id") or _ctx.get("route_id") or ""),
            "ts": float(e.get("ts") or 0.0),
            "context": context,
            "input": {"digest": _ee.sha8(material),
                      "options": list(_ctx.get("options") or []),
                      "question": _ctx.get("question") or {},
                      "guidance": _ctx.get("guidance") or {}},
            "emit": emit_tbl,
            "answer": answer,
            "delivery": delivery,
        }
    except Exception:  # noqa: BLE001 — the object never costs a block
        return None


def emit(level: str, material: str = "", banner_line: str = "",
         header: str = "", lane: str = "", env: Optional[dict] = None,
         ctx: Optional[dict] = None, render: Optional[dict] = None) -> str:
    """The ONE emit: off -> "", banner -> banner line, render -> block,
    envelope -> block + the operator-only EMIT-ENVELOPE/2 object (+, when
    `render` carries a frontier render pair, the RENDER EMIT: the lane's
    ACTUAL answer, paired with the envelope object by route_id / turn_id)."""
    lvl = str(level or "").strip().lower()
    try:
        if lvl == "banner":
            return banner_block([banner_line]) if str(banner_line or "").strip() else ""
        if lvl == "render":
            return lane_block(material, banner_line, header)
        if lvl == "envelope":
            block = lane_block(material, banner_line, header)
            obj = envelope_object(lane, material, env=env, ctx=ctx)
            if obj is None:
                return block
            out = (block + "\n\n" + ENVELOPE_SECTION + "\n"
                   + json.dumps(obj, ensure_ascii=False, sort_keys=True))
            _re = render_emit(lane, render) if render else ""
            if _re:
                out = out + "\n\n" + _re
            return out
        return ""
    except Exception:  # noqa: BLE001
        return ""
