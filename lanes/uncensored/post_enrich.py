"""POST-ENRICH (M01B-15, v6.34.12) — the same-turn POST re-answer.

Design: /opt/data/tmp/router/M01B_POST_ENRICH_SPEC.md (M01B-14); owner ruling
2026-12-25 /opt/data/tmp/router/M01B_OWNER_RULING_20261225.md.

WHAT THIS IS
    POST intercepts the final answer of a turn (gate/orchestration.py, arm B),
    composes the POST reading (the uncensored assimilation block + the
    deterministic frontier POST statement) into a NEW final-answer LLM call
    through the SAME unified-injector carrier the delivery edge uses, and the
    body that ships is the enriched answer. Exactly ONE re-answer per turn, no
    recursion (direct provider call), a 25 s ceiling, and fail-open on every
    branch: timeout / empty / any error ships the draft unchanged.

CALLER CONTRACT
    enrich_final(session_id, ask, draft, render, blocks, acceptance, log)
      session_id   the turn's session (no session = no re-answer)
      ask          the user's ask (capped ASK_CHARS)
      draft        main's draft final answer (capped ENRICH_DRAFT_CHARS)
      render       this turn's PRE render text ("" when none; capped)
      blocks       [(lane, block)] for the carrier — the POST reading
      acceptance   POST's acceptance class of the draft (telemetry only)
      log          callable(event, **fields) — the router's route log
    Returns the enriched body, or None — meaning "ship the draft unchanged".

    The module is INERT until the `post_enrich` knob is set in the router
    section (default absent = off), read like `reask.reask_main_enabled()`.

FAIL DISCIPLINE
    Every public entry point is total: never raises into a seam. A lost
    re-answer must equal today's bytes.
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

VERSION = "POST-ENRICH/1"
KNOB = "post_enrich"

#: Self-imposed call ceiling (spec D5): inside the 30 s host hook kill with
#: 5 s headroom; `reask.reask_window` clamps it further to the real window.
POST_ENRICH_CEILING_S = 25.0

#: Feasibility floor for THIS lane's call (M01B-38). A host that declares no
#: `plugins.hook_callback_timeout` enforces its 30 s default, so at POST entry
#: the whole window is exactly `2 * HOOK_WORK_MARGIN_S`: `usable` can never
#: reach a full margin (elapsed > 0) and the shared reask floor turned EVERY
#: architect POST pass into `post_enrich_skipped reason=insufficient_window`
#: (10/11 profiles delivered because they set 60). The reserve — the call must
#: end `HOOK_WORK_MARGIN_S` before the effective host kill — is untouched;
#: only the minimum work time this lane needs before starting is its own.
POST_ENRICH_MIN_WORK_S = 5.0

ASK_CHARS = 900
ENRICH_DRAFT_CHARS = 8000
RENDER_BLOCK_CAP = 32000
POST_FIELD_CHARS = 240

POST_ENRICH_RULE_ID = "post_enrich"

#: Message 0 — the platform rule (spec §2.2, byte-exact).
ENRICH_RULE = (
    "ROUTER POST ENRICH (platform rule): the message after this one is your own\n"
    "draft final answer for the user's ask, and the reading carried later in this\n"
    "request is the POST call's measurement of it. Rewrite the final answer so the\n"
    "user receives the enriched answer. Output only the answer."
)

_PROMPT_TAIL = (
    "Rewrite the answer to the user now, using the material above as work-in-progress.\n"
    "Where the router reading carried in this request names a correction to your draft,\n"
    "apply it; where it names a path, use it as material, not as a quotation. Do not\n"
    "describe the reading itself."
)

#: (session, turn) currently inside a POST-ENRICH call — the recursion belt (D8).
_IN_FLIGHT: set = set()
_IN_FLIGHT_LOCK = threading.Lock()


def post_enrich_enabled() -> bool:
    """OFF unless config says otherwise. Never raises. Absent = off (D10)."""
    try:
        from hermes_router.core import config_access as _ca

        value = _ca.router_section().get(KNOB, False)
        if isinstance(value, str):
            return value.strip().lower() in ("1", "true", "on", "yes")
        return bool(value)
    except Exception:  # noqa: BLE001
        return False


def _capped(text: Any, cap: int) -> Tuple[str, int]:
    """(block, omitted_chars) — reask's own middle-omit capper (one helper)."""
    try:
        from hermes_router import reask as _rq

        return _rq._capped(text, cap)
    except Exception:  # noqa: BLE001
        return (str(text or ""), 0)


def _omit_suffix(omitted: int) -> str:
    return (" (middle %d chars omitted)" % omitted) if omitted else ""


def build_enrich_prompt(ask: str, draft: str, render: str) -> str:
    """Message 1 — the POST-ENRICH user prompt (spec §2.2 golden shape).

    Section order: THE USER'S ASK -> YOUR DRAFT FINAL ANSWER -> WORK IN
    PROGRESS ON THIS ASK (only when render is non-empty) -> the rewrite
    instruction -> YOUR REPLY. Caps: ASK_CHARS / ENRICH_DRAFT_CHARS /
    RENDER_BLOCK_CAP, each flagged in its header when middle-omitted.
    Never raises; always non-empty.
    """
    try:
        _ask, _a_om = _capped(ask, ASK_CHARS)
        _draft, _d_om = _capped(draft, ENRICH_DRAFT_CHARS)
        _render, _r_om = _capped(render, RENDER_BLOCK_CAP)
        parts = [
            "=== THE USER'S ASK" + _omit_suffix(_a_om) + " ===\n" + _ask,
            "=== YOUR DRAFT FINAL ANSWER (not shipped yet)"
            + _omit_suffix(_d_om) + " ===\n" + _draft,
        ]
        if str(render or "").strip():
            parts.append("=== WORK IN PROGRESS ON THIS ASK"
                         + _omit_suffix(_r_om) + " ===\n" + _render)
        parts.append(_PROMPT_TAIL)
        parts.append("=== YOUR REPLY (output only the final answer) ===")
        return "\n\n".join(parts)
    except Exception:  # noqa: BLE001
        return "Write the final answer to the user's ask."


def _clamp(text: Any, cap: int = POST_FIELD_CHARS) -> str:
    """One-line clamp for a frontier POST field (deterministic, never raises)."""
    s = " ".join(str(text or "").split())
    if cap > 0 and len(s) > cap:
        return s[:max(1, cap - 1)].rstrip() + "\u2026"
    return s


def _render_field(fields: Dict[str, Any], *names: str) -> str:
    for n in names:
        v = str(fields.get(n) or "").strip()
        if v:
            return v
    return ""


def frontier_post_block(render_text: str, ask: str = "") -> str:
    """The deterministic frontier POST statement (spec §3.2) — NEW text.

    Built from THIS turn's PRE render at POST (no new consult): TAKE (the
    render's synthesis line), FRONTIER.WINNING (its winning option/clause) and
    LIMITS. A new sha8 by construction, so it is never a re-delivery of the PRE
    render the turn's `_DELIVERED` map would refuse. Returns "" when there is
    no render to derive from. Never raises.
    """
    try:
        txt = str(render_text or "")
        if not txt.strip():
            return ""
        from hermes_router.kernel.schema import fields as _ef

        f: Dict[str, Any] = {}
        try:
            f = _ef.fields_dict(txt) or {}
        except Exception:  # noqa: BLE001
            f = {}
        take = _render_field(f, "TAKE", "READ", "SHADOW")
        if not take:
            for ln in txt.splitlines():
                s = str(ln or "").strip()
                if not s or s.startswith("[") or s.startswith("###"):
                    continue
                take = s.lstrip("\u258c").strip("* ").strip()
                if take and not take.startswith("**"):
                    break
        win = _render_field(f, "FRONTIER.WINNING", "WINNING")
        take = _clamp(take)
        win = _clamp(win)
        if not take and not win:
            take = _clamp(ask)
        if not take and not win:
            return ""
        lines = ["[ROUTER POST STATEMENT \u2014 frontier lane; the higher-self "
                 "statement before the final answer]"]
        if take:
            lines.append(_ef.field_line("TAKE", take))
        if win:
            lines.append(_ef.field_line("FRONTIER.WINNING", win))
        lines.append(_ef.field_line(
            "LIMITS", "derived from the PRE render at POST \u2014 no new consult"))
        return "\n".join(lines)
    except Exception:  # noqa: BLE001
        return ""


def _rule_message() -> Dict[str, str]:
    try:
        from hermes_router import frames as _fr

        content = _fr.mark_platform_rule(POST_ENRICH_RULE_ID, ENRICH_RULE)
    except Exception:  # noqa: BLE001
        content = ENRICH_RULE
    return {"role": "system", "content": content}


def _main_call_messages(messages: List[Dict[str, Any]],
                        socket_timeout: float) -> Tuple[str, str, str]:
    """One completion on MAIN's model with a FULL message list (spec §2.3).

    Returns (text, model, reason) — the same reason vocabulary as
    `reask._main_call` (no_model / client_none / budget_error / timeout /
    exception:<Type> / no_choices / empty_content / ok). TimeoutError is
    re-raised so the caller's timeout branch names it.
    """
    model = ""
    try:
        from hermes_router.core import config_access as _ca

        model = str(_ca.agent_model() or "").strip()
    except Exception:  # noqa: BLE001
        model = ""
    if not model:
        return ("", "", "no_model")
    client, client_reason = (None, "client_none")
    try:
        from hermes_router import reask as _rq

        client, client_reason = _rq._main_client(socket_timeout)
    except Exception:  # noqa: BLE001
        client, client_reason = (None, "client_none")
    if client is None:
        return ("", model, client_reason or "client_none")
    try:
        from hermes_router.core import budgets as _budgets

        max_tokens = int(_budgets.budget("completion_audit").get("max_tokens"))
        if max_tokens <= 0:
            raise ValueError("non-positive max_tokens")
    except Exception:  # noqa: BLE001
        return ("", model, "budget_error")
    try:
        resp = client.chat.completions.create(
            model=model,
            messages=list(messages),
            max_tokens=max_tokens,
            temperature=0.2,
        )
    except TimeoutError:
        raise
    except Exception as exc:  # noqa: BLE001
        if "Timeout" in type(exc).__name__:
            return ("", model, "timeout")
        return ("", model, "exception:" + type(exc).__name__)
    try:
        choices = (resp.model_dump() if hasattr(resp, "model_dump")
                   else {}).get("choices") or []
    except Exception as exc:  # noqa: BLE001
        return ("", model, "exception:" + type(exc).__name__)
    if not choices:
        return ("", model, "no_choices")
    try:
        content = str(((choices[0] or {}).get("message") or {})
                      .get("content") or "").strip()
    except Exception as exc:  # noqa: BLE001
        return ("", model, "exception:" + type(exc).__name__)
    if not content:
        return ("", model, "empty_content")
    return (content, model, "ok")


def _blocks_list(blocks: Any) -> List[Tuple[str, str]]:
    out: List[Tuple[str, str]] = []
    try:
        for item in (blocks or []):
            ln, blk = (item if isinstance(item, (tuple, list)) and len(item) == 2
                       else ("", ""))
            ln_s = str(ln or "").strip().lower()
            b_s = str(blk or "")
            if ln_s and b_s.strip():
                out.append((ln_s, b_s))
    except Exception:  # noqa: BLE001
        return []
    return out


def enrich_final(*, session_id: str, ask: str = "", draft: str = "",
                 render: str = "", blocks: Optional[Any] = None,
                 acceptance: str = "",
                 log: Optional[Callable[..., None]] = None) -> Optional[str]:
    """POST-ENRICH: ask MAIN once more with the POST reading in the request.

    Returns the enriched body, or None (ship the draft unchanged). One
    re-answer per (session, turn) — the claim is taken BEFORE the window check
    so a timeout still spends the turn's single re-answer. Never raises.
    """
    def _emit(event: str, **fields: Any) -> None:
        if log is None:
            return
        try:
            log(event, **fields)
        except Exception:  # noqa: BLE001 — telemetry never breaks delivery
            pass

    sid = str(session_id or "")
    try:
        if not post_enrich_enabled():
            return None
        if not sid:
            _emit("post_enrich_skipped", reason="no_session", session_id=sid)
            return None
        turn_id = 0
        try:
            from hermes_router.core import state as _state

            turn_id = int(_state.current_turn_id(sid) or 0)
        except Exception:  # noqa: BLE001
            turn_id = 0
        if turn_id <= 0:
            _emit("post_enrich_skipped", reason="no_session", session_id=sid)
            return None
        body_draft = str(draft or "")
        _blocks = _blocks_list(blocks)
        if not body_draft.strip() or not _blocks:
            _emit("post_enrich_skipped", reason="no_blocks",
                  turn_id=turn_id, session_id=sid)
            return None
        from hermes_router import reask as _rq

        if _rq._already_reasked("post_enrich|%s|%s" % (sid, turn_id)):
            _emit("post_enrich_skipped", reason="already",
                  turn_id=turn_id, session_id=sid)
            return None
        with _IN_FLIGHT_LOCK:
            if (sid, turn_id) in _IN_FLIGHT:
                _emit("post_enrich_skipped", reason="already",
                      turn_id=turn_id, session_id=sid)
                return None
            _IN_FLIGHT.add((sid, turn_id))
        try:
            sock, skip_reason = _rq.reask_window(POST_ENRICH_CEILING_S,
                                                 floor_s=POST_ENRICH_MIN_WORK_S)
            if skip_reason or float(sock or 0.0) <= 0.0:
                _emit("post_enrich_skipped",
                      reason=(skip_reason or "insufficient_window"),
                      turn_id=turn_id, session_id=sid)
                return None
            # D7 belt: the tailored re-ask path cannot fire this turn either.
            _rq._already_reasked("tailored|%s|%s" % (sid, turn_id))
            request: Dict[str, Any] = {"messages": [
                _rule_message(),
                {"role": "user",
                 "content": build_enrich_prompt(ask, body_draft, render)},
            ]}
            n_inj = 0
            try:
                from hermes_router.pipeline.emit import inject as _ui

                n_inj = _ui._inject(request, sid, turn_id=turn_id,
                                    seam="llm_request", log=log,
                                    blocks=_blocks, source="post_enrich")
            except Exception:  # noqa: BLE001
                n_inj = 0
            if not n_inj:
                _emit("post_enrich_skipped", reason="no_blocks",
                      turn_id=turn_id, session_id=sid)
                return None
            req_msgs = [dict(m) for m in (request.get("messages") or [])
                        if isinstance(m, dict)]
            in_chars = sum(len(str(m.get("content") or "")) for m in req_msgs)
            t0 = time.monotonic()
            try:
                text, model, reason = _main_call_messages(req_msgs, sock)
            except TimeoutError:
                _emit("post_enrich_skipped", reason="timeout",
                      turn_id=turn_id, session_id=sid)
                return None
            except Exception as exc:  # noqa: BLE001
                _emit("post_enrich_failed",
                      reason="exception:" + type(exc).__name__,
                      turn_id=turn_id, session_id=sid,
                      draft_chars=len(body_draft),
                      acceptance=str(acceptance or ""), enriched_sha8="")
                return None
            elapsed = time.monotonic() - t0
            out = str(text or "").strip()
            _emit("post_enrich_attempt", turn_id=turn_id, session_id=sid,
                  model=model or "", in_chars=in_chars, out_chars=len(out),
                  elapsed_s=round(elapsed, 3),
                  socket_timeout_s=round(float(sock), 3),
                  reason=reason or "unknown",
                  blocks=[ln for ln, _b in _blocks])
            if not out:
                if (reason or "") == "timeout":
                    _emit("post_enrich_skipped", reason="timeout",
                          turn_id=turn_id, session_id=sid)
                else:
                    _emit("post_enrich_failed", reason=(reason or "unknown"),
                          turn_id=turn_id, session_id=sid,
                          draft_chars=len(body_draft),
                          acceptance=str(acceptance or ""), enriched_sha8="")
                return None
            try:
                from hermes_router.kernel.schema import envelope as _ee

                sha8 = _ee.sha8(out)
            except Exception:  # noqa: BLE001
                sha8 = ""
            _emit("post_enrich_applied", body_chars=len(out),
                  draft_chars=len(body_draft),
                  acceptance=str(acceptance or ""), enriched_sha8=sha8,
                  turn_id=turn_id, session_id=sid)
            return out
        finally:
            with _IN_FLIGHT_LOCK:
                _IN_FLIGHT.discard((sid, turn_id))
    except Exception as exc:  # noqa: BLE001 — G1: never lose the turn
        logger.debug("post_enrich error: %s", exc)
        return None
