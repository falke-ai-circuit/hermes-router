"""Reflex lane — the decision model DETECTS and WEIGHTS, the lane only carries it.

The rewrite this module is:

  OLD  a regex/gate decides "this is a fork" -> a binary option set is minted ->
       Jev returns `opt-1` at ~0.32 -> the note asks the model to answer a question.
  NEW  the candidate universe is assembled WITHOUT judging it (every action the transcript
       makes visible), then ONE call asks the decision model three things:
         noul  "is there a genuine fork here at all?"        <- detection is Jev's judgement
         choice "which of these actions, and how sure"       <- framing is Jev's weights
         score  scope/rigour adjustment for this work        <- mindset, same call

So detection stops being a regex that fails LOUDLY (billing verdicts on non-forks: 62-97% of
consulted rows carried no real option set) and becomes a calibrated yes/no that fails SOFT —
when the model says there is no fork, nothing is emitted and nothing is billed.

Why the weights matter more than the pick: 0.55/0.45 tells the main model "this is a coin
flip, verify before you spend"; 0.90/0.10 tells it "take it and move". A binary `opt-1`
cannot express either, which is why the live lane kept emitting confident noise.

The block is a READING, never an instruction, and it is delivered on the request surface at
the next model call (mid-turn), never persisted into the transcript — a persisted note gets
restated instead of acted on (`advisory_echo_blocked ... reason=no_work_signal`).

Everything fails open. No exception escapes. No block means the turn proceeds unchanged.
"""
from __future__ import annotations

import json
import logging
import os
import re
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

from hermes_router import persona_card as _pc
from hermes_router import reflex_weights as _rw

# R73 P2 S1: the card, its cache and its IDENTITY parser live in persona_card now
# (role_card / _identity_slice). The names below stay because this lane's seams — and
# their tests — reach for them, and because _profile_home must remain a module-global
# name here: the wrapper calls it through globals, so patching it patches the resolver
# that actually runs.
#
# R78-p2: NO module-level alias of the cache. `_CARD_CACHE = _pc._card_cache` bound the
# dict OBJECT at import, so a test (or any caller) that rebinds pc._card_cache left this
# module writing into the ORIGINAL dict — cards keyed on tmp homes survived teardown and
# later tests read a persona that belonged to a fixture. The cache is read through the
# module attribute at each use site; see card_cache() below.
CARD_CHARS = _pc.CARD_CHARS


def card_cache() -> Dict[str, Any]:
    """The live persona card cache — always the CURRENT attribute, never a stale alias."""
    return _pc._card_cache

logger = logging.getLogger("hermes_router.reflex_lane")

_PENDING_LOCK = threading.Lock()
_PENDING: Dict[str, Dict[str, Any]] = {}
_PENDING_MAX = 64
_SEQ_LOCK = threading.Lock()
_SEQ: Dict[str, int] = {}

# R74: one banner per turn. Every fire of this lane used to park its OWN segment under a
# unique task id ("reflex|" + row), and the anchor kind's R9d per-task replace could never
# match one — so a two-fire turn delivered two banner lines (fleet-wide: 116 turns at
# row=reflex.2 vs 60 at .1). The accumulator below is the turn's decision content; the
# constant task id "reflex" makes the existing replace path overwrite it, so the surviving
# segment always carries the WHOLE turn and never stacks. Bounded like _ANCHOR_BANNERS:
# max 32 sessions, oldest evicted.
_ACC: Dict[str, Dict[str, Any]] = {}
_ACC_MAX = 32
_ACC_LOCK = threading.Lock()


def enabled(cfg: Any) -> bool:
    """Armed per profile via ``hermes_router.reflex_weights.enabled``. Default OFF."""
    try:
        return bool(_rw.cfg_for(cfg).get("enabled"))
    except Exception:  # noqa: BLE001
        return False


# R73 P2 S1: the PROFILE-dir resolver moved to persona_card.profile_home() so there is one
# derivation. Kept as a module-global name here because the lane's tests patch it and the
# wrapper below resolves it through globals.
_profile_home = _pc.profile_home


def _agent_card(messages: Any = None) -> str:
    """Who the reading is FOR.

    The decision model was judging the next move without knowing which role has to live with
    it. "Read X first" means something different to a coder mid-repair and to a reviewer
    mid-audit, and scope/rigour read differently again. The card comes from the profile's own
    IDENTITY so every Hermes install carries its own; if it cannot be read the envelope simply
    omits it rather than inventing a role.
    """
    # R73 P2 S1: a thin wrapper over the one accessor. role_card(purpose="read") is the shared
    # card with the RENDER MANDATE *section* removed (a prefix split emptied mandate-first
    # cards, telling the decision model to never decline is the one thing a read must be free
    # to do), and it is the profile's IDENTITY prose slice when the shared builder yields no
    # usable identity — so this module no longer carries a second parser, a second cap or a
    # second cache. messages ride through so the card carries "=== CURRENT TASK ===" from the
    # live session, exactly as the other lanes get it.
    return _pc.role_card(purpose="read", messages=messages, home=_profile_home())


def build_state(ask: str, tool: str, text: str, extra: str = "", card: str = "",
                anchor: Optional[Dict[str, str]] = None) -> str:
    """The evidence handed to the decision model: what the session is FOR,
    then who is asking, the ask, the recent turns, and the last action.

    R76 GOAL 2: the first two blocks are the session ANCHOR (objective and
    current task) and SESSION CONTEXT follows the ask. Objective first,
    evidence last: the option board exists to serve the objective, and a
    model that meets the evidence before the goal scores local moves as if
    they were the goal. `anchor` comes from decision.session_anchor() — the
    same helper the structured envelope reads, so the two paths cannot drift.
    """
    try:
        from hermes_router import decision as _dec

        _fo_cap = int(getattr(_dec, "SESSION_OBJECTIVE_CHARS", 400))
        _rt_cap = int(getattr(_dec, "SESSION_TASK_CHARS", 400))
        _cx_cap = int(getattr(_dec, "SESSION_CONTEXT_CHARS", 900))
    except Exception:  # noqa: BLE001 — caps are cosmetic, never fatal
        _fo_cap, _rt_cap, _cx_cap = 400, 400, 900
    a = anchor if isinstance(anchor, dict) else {}
    parts = []
    if a.get("final_objective"):
        parts.append("FINAL OBJECTIVE (the original ask this session must not "
                     "forget):\n%s" % str(a["final_objective"])[:_fo_cap])
    if a.get("rolling_task"):
        parts.append("CURRENT TASK (the stated intent being served right "
                     "now):\n%s" % str(a["rolling_task"])[:_rt_cap])
    if card:
        parts.append("WHO THIS IS FOR (the role that has to live with this step):\n%s" % card)
    if ask:
        parts.append("USER ASK (what this work is for):\n%s" % str(ask)[:1500])
    _ctx = str(a.get("session_context") or extra or "").strip()
    if _ctx:
        parts.append("SESSION CONTEXT (recent turns, oldest first):\n%s"
                     % _ctx[:_cx_cap])
    if tool:
        parts.append("LAST ACTION: %s" % str(tool)[:80])
    if text:
        parts.append("RESULT OF THAT ACTION (truncated):\n%s" % str(text)[:4000])
    return "\n\n".join(parts)


def _last_action_tool(messages: Any) -> str:
    """Name of the most recent tool the agent actually invoked, '' if none.

    The live caller used to pass tool="", so every reading described the
    RESULT of an unnamed action. Read backwards: assistant tool_calls carry
    the name, and a tool-role row carries it in `name`.
    """
    try:
        if not isinstance(messages, list):
            return ""
        for m in reversed(messages):
            if not isinstance(m, dict):
                continue
            tcs = m.get("tool_calls")
            if isinstance(tcs, list) and tcs:
                for t in tcs:
                    fn = (t or {}).get("function") or (t or {})
                    nm = str(fn.get("name") or (t or {}).get("name") or "")
                    if nm:
                        return nm[:80]
            if str(m.get("role") or "") in ("tool", "function"):
                nm = str(m.get("name") or "")
                if nm:
                    return nm[:80]
        return ""
    except Exception:  # noqa: BLE001
        return ""



def _cfg(cfg: Any) -> Dict[str, Any]:
    c = _rw.cfg_for(cfg)
    c.setdefault("every_call", True)
    return c


_DISPATCHED = threading.local()


def _set_dispatched_model(model: Any) -> None:
    """R76-P1-U2: record the EXACT model id this thread's consult dispatched.

    The price key and the banner's model cell are both read back from here, so a
    re-read of config at receipt time can never price (or name) a model that was
    not the one sent. '' means "nothing was dispatched".
    """
    try:
        _DISPATCHED.model = str(model or "").strip()
    except Exception:  # noqa: BLE001 — bookkeeping must never break a consult
        pass


def _dispatched_model() -> str:
    """The model id the last consult on this thread actually dispatched, '' if none."""
    try:
        return str(getattr(_DISPATCHED, "model", "") or "")
    except Exception:  # noqa: BLE001
        return ""


def _jev_model(cfg: Dict[str, Any]) -> str:
    """M56: the jev NATIVE model comes from CONFIG — never a shipped literal.

    Resolution order:
      1. the caller's merged section (tests and direct callers hand one in),
      2. the ONE schema accessor via require("jev_native_model"),
      3. the m59 owner ruling's host resolution (decision._jev_dispatch_model):
         the model the HOST itself declares through Hermes core. That is still
         config — it is what the agent runs on — so it is not the hardcode this
         unit removes. Returning "" here instead would refuse every lane on a
         profile that pins no jev model, which is all 11 of them.

    The "jev-latest" fallback that used to sit at every call site is gone: it is
    an ALIAS the shim maps role→env (§0.4). Never raises.
    """
    try:
        v = str(cfg.get("jev_native_model") or "").strip()
        if v:
            return v
    except Exception:  # noqa: BLE001 — cfg is caller-supplied
        pass
    try:
        from hermes_router.core import config_access as _ca

        _r = str(_ca.require("jev_native_model") or "").strip()
        if _r:
            return _r
    except Exception:  # noqa: BLE001 — ConfigRequiredMissing falls through
        pass
    # m59: resolve through the host's own declared model (config, not a literal).
    try:
        from hermes_router import decision as _dec

        return str(_dec._jev_dispatch_model(cfg) or "").strip()
    except Exception:  # noqa: BLE001
        return ""


def _transport(payload_obj: Dict[str, Any], cfg: Dict[str, Any]) -> Any:
    """Post to the decision substrate. Reuses the lane's own transport so config is one seam."""
    _set_dispatched_model("")  # never inherit the previous consult's model
    try:
        from hermes_router import decision as _dec

        endpoint = str(cfg.get("typesafe_endpoint") or _dec.DEFAULTS["typesafe_endpoint"])
        key_env = str(cfg.get("typesafe_api_key_env")
                      or _dec._provider_key_env(
                          "typesafe", _dec.DEFAULTS["typesafe_api_key_env"]))
        key = os.environ.get(key_env, "")
        if not key:
            _rw._note(reason="no_key", key_env=key_env)
            return None
        _jmodel = _jev_model(cfg)
        if not _jmodel:
            _rw._note(reason="model_config_missing")
            return None
        body = dict(payload_obj)
        body["model"] = _jmodel
        # R76-P1-U2: recorded BEFORE the call — this is the id the banner prices.
        _set_dispatched_model(body["model"])
        return _dec._http_post_json(endpoint, {"Authorization": "Bearer %s" % key}, body,
                                    float(cfg.get("reflex_timeout_seconds") or 8))
    except Exception as exc:  # noqa: BLE001
        _set_dispatched_model("")
        _rw._note(reason="transport_error", error=type(exc).__name__)
        return None


def build_lane_request(session_id: str, ask: str, state: str, cands: Any,
                       card: str = "", trigger: str = "midturn",
                       anchor: Optional[Dict[str, Any]] = None,
                       cfg: Any = None) -> Dict[str, Any]:
    """lane-request/1 envelope for THIS consult — the record of what the lane sent.

    M14: this lane assembled its request by hand (``build_state`` -> 
    ``decision_extract.payload``) and never crossed ``features/envelope/unified``,
    so it was the one lane the audit could not see: zero ``lane-request/1``
    records in eleven days of valmet traffic. The frame is unchanged — the
    wire payload is still the lane's own — this envelope is the structured
    record BESIDE it, built by the ONE builder, with the same per-agent
    card/answer content the frame uses.

    Adapter shape (decision lane): the lane's domain content is computed here,
    handed to ``unified.build_request`` for schema/validation/truncation, and
    the assembler's result is what the caller records. ``{}`` on any failure —
    an observability record never blocks a consult.
    """
    try:
        from hermes_router.features.envelope import unified as _uenv

        a = anchor if isinstance(anchor, dict) else {}
        opts: List[Dict[str, Any]] = []
        for i, c in enumerate(cands if isinstance(cands, list) else [], start=1):
            if not isinstance(c, dict):
                continue
            opts.append({"id": "a%d" % i,
                         "label": str(c.get("label") or c.get("move") or "")[:200]})
        question = {
            "type": "choice",
            "text": ("Which single move does a competent agent actually take next "
                     "given the evidence? Weigh by what the evidence shows, not by "
                     "which option sounds safest or most central."),
        }
        extras: Dict[str, Any] = {
            "options": opts,
            "question": question,
            "guidance": {"max_options": max(2, min(6, len(opts))),
                         "decision_kind": "reflex"},
        }
        task_txt = str(a.get("rolling_task") or "")[:200]
        if task_txt:
            extras["task"] = task_txt
        extras["digest"] = {
            "sctx_chars": len(str(state or "")),
            "causal_chars": 0,
            "task_chars": len(task_txt),
            "sctx_rows": str(state or "").count("\n") + 1 if state else 0,
            "causal_rows": 0,
        }
        if card:
            extras["surrounding_context"] = str(state or "")
            extras["frame_context_chars_used"] = len(str(state or ""))
        else:
            extras["surrounding_context"] = str(state or "")
        return _uenv.build_request(
            lane="decision",
            trigger=str(trigger or "midturn"),
            session_id=str(session_id or ""),
            agent_card={"persona": str(card or "")},
            ask={"text": str(ask or ""), "kind": "user"},
            context={"final_objective": str(a.get("final_objective") or ""),
                     "rolling_task": str(a.get("rolling_task") or ""),
                     "session_context": str(a.get("session_context") or "")},
            extras={"decision": extras},
            cfg=cfg if isinstance(cfg, dict) else None,
        ) or {}
    except Exception:  # noqa: BLE001 — a record never breaks a consult
        return {}


def _log_lane_request(session_id: str, env: Any, trigger: str,
                     seam: str = "") -> None:
    """Make the envelope OBSERVABLE at the seam that built it.

    M14 capture is part of the fix: an envelope nobody can see is the same
    silence as no envelope. One route-log line per consult, carrying the
    literal schema so an audit can count it without parsing prose.
    """
    try:
        if not isinstance(env, dict) or not env:
            return
        _extras = ((env.get("extras") or {}).get("decision") or {})
        _log(session_id, "lane_request", schema=str(env.get("schema") or ""),
             lane=str(env.get("lane") or ""), trigger=str(env.get("trigger") or ""),
             seam=str(seam or trigger or ""),
             options=len(_extras.get("options") or []),
             chars=len(str((env.get("ask") or {}).get("text") or "")))
    except Exception:  # noqa: BLE001 — telemetry never breaks a consult
        pass


def fire(session_id: str, tool: str, text: str, cfg: Any, ask: str = "",
         extra: str = "") -> str:
    """Assemble -> ask -> validate -> park. Returns the block ("" when nothing to say)."""
    try:
        c = _cfg(cfg)
        if not c.get("enabled"):
            return _held(session_id, "lane_disabled", "midturn")
        if not session_id:
            return _held(str(session_id or ""), "no_session", "midturn")
        if len(text or "") < 60:
            return _held(session_id, "result_too_thin", "midturn")
        from hermes_router import decision_extract as _dx

        # R73 P3: the ask is passed SEPARATELY - concatenating it into the window made the
        # ask's own objects score as scenery, and the top move drifted to whatever a listing
        # printed earlier. Window and ask stay distinguishable all the way down.
        # R76 GOAL 2 / R77: the ANCHOR is read FIRST now, because the objective it carries
        # is also a candidate source — a board mined only from the window gave four different
        # agents the same top move, since objective-level moves were never on it to contest.
        try:
            from hermes_router import decision as _dec

            _anchor = _dec.session_anchor(session_id)
        except Exception:  # noqa: BLE001 — anchor is additive
            _anchor = {}
        cands = _dx.candidate_set((text or ""), cap=int(c.get("max_options") or 7),
                                  ask=(ask or ""),
                                  objective=str(_anchor.get("final_objective") or ""),
                                  rolling_task=str(_anchor.get("rolling_task") or ""))
        if not cands:
            return _held(session_id, "no_candidates", "midturn")
        # Same card as the every-call path and the other two lanes: without it the midturn
        # read scores moves for a role it cannot name.
        # R76 GOAL 2: the card is handed the session's stated task so its CURRENT TASK line
        # is populated from the real objective instead of being assumed absent.
        _msgs = ([{"role": "user", "content": _anchor["rolling_task"]}]
                 if _anchor.get("rolling_task") else None)
        _card = _agent_card(_msgs)
        state = build_state(ask, tool, text, extra, card=_card, anchor=_anchor)
        # M14: the record of what this seam is about to send, built by the ONE
        # builder (lane-request/1) and emitted where the frame is assembled.
        _log_lane_request(session_id, build_lane_request(
            session_id, ask, state, cands, card=_card,
            trigger="midturn", anchor=_anchor, cfg=c), "midturn")
        _jmodel = _jev_model(c)
        if not _jmodel:
            return _held(session_id, "model_config_missing", "midturn")
        data = _transport(_dx.payload(state, cands, _jmodel, anchor=_anchor), c)
        if not isinstance(data, dict):
            return _held(session_id, "transport_error", "midturn")
        parsed = _dx.parse(data, cands, anchor=_anchor)
        if not parsed:
            return _held(session_id, "parse_empty", "midturn")
        ok, why = _dx.gate(parsed, float(c.get("min_top") or 0.45),
                           float(c.get("min_margin") or 0.10))
        _soft = ""
        if not ok:
            # Any midturn gets a reading. A flat board downgrades the claim, not the delivery:
            # the dials and the option set are context even when nothing separates.
            if why == "no_option_set" or not (parsed.get("options") or parsed.get("mindset")):
                _rw._note(reason=why, seam_note="nothing to deliver")
                _log(session_id, "reflex_held", reason=why, seam="midturn")
                return ""
            _soft = why
            _rw._note(reason=why, soft=True, top=parsed["options"][0]["p"],
                      margin=parsed["margin"])
        _rend = (_dx.render_instinct if str(c.get("register") or "frame") == "instinct"
                 else _dx.render)
        _soft_kw = {"soft": True} if (_soft and _rend is _dx.render) else {}
        # G5 (v6.34.7): the dashboard render carries the session anchor as
        # DECISION.GOAL / DECISION.TASK (render_instinct stays prose, no anchor).
        _anchor_kw = {"anchor": _anchor} if _rend is _dx.render else {}
        block = _rend(parsed, int(c.get("block_chars") or 560),
                      basis=_dx.basis_line(tool, text), **_soft_kw, **_anchor_kw)
        if not block:
            return _held(session_id, "empty_block", "midturn")
        _emit_goal_task_row(session_id, parsed, block, "midturn")
        _park(session_id, block)
        _log(session_id, "reflex_weights_ready", top=parsed["options"][0]["p"],
             weights=_weights_str(parsed), margin=_margin(parsed),
             mode=("soft:" + _soft) if _soft else "decisive",
             card_chars=len(_card),
             mindset=parsed.get("mindset"), chars=len(block), candidates=len(cands),
             top_kind=_top_claim(parsed).get("kind"),
             top_target=_top_claim(parsed).get("target"),
             block=json.dumps(block))
        return block
    except Exception:  # noqa: BLE001
        logger.debug("reflex_lane.fire error", exc_info=True)
        return ""


def _emit_goal_task_row(session_id: str, parsed: Dict[str, Any], block: str,
                        seam: str) -> None:
    """E3 capture row: fields count + GOAL/TASK basis distribution. Never raises."""
    try:
        from hermes_router.kernel.schema import fields as _ef
        g = parsed.get("goal") if isinstance(parsed.get("goal"), dict) else {}
        t = parsed.get("task") if isinstance(parsed.get("task"), dict) else {}
        _log(session_id, "decision_goal_task", seam=seam,
             fields=len(_ef.parse_fields(block)),
             goal_basis=str(g.get("basis") or "none"),
             task_basis=str(t.get("basis") or "none"))
    except Exception:  # noqa: BLE001 — telemetry only
        pass


def _weights_str(parsed: Dict[str, Any]) -> str:
    return "/".join("%.2f" % float(o["p"]) for o in (parsed.get("options") or [])[:3])


def _margin(parsed: Dict[str, Any]) -> float:
    opts = parsed.get("options") or []
    if len(opts) < 2:
        return 0.0
    return round(float(opts[0]["p"]) - float(opts[1]["p"]), 3)


def _park(session_id: str, block: str) -> None:
    with _PENDING_LOCK:
        _PENDING[session_id] = {"block": block, "ts": time.time()}
        while len(_PENDING) > _PENDING_MAX:
            _PENDING.pop(next(iter(_PENDING)))


def take(session_id: str) -> str:
    """One-shot consume at the next model call. Empty when nothing is pending."""
    with _PENDING_LOCK:
        item = _PENDING.pop(session_id or "", None)
    if not item:
        return ""
    if time.time() - float(item.get("ts") or 0) > 600:
        return ""  # stale: a reading from ten minutes ago is worse than none
    return str(item.get("block") or "")


def next_rule_id(session_id: str) -> str:
    with _SEQ_LOCK:
        n = _SEQ.get(session_id, 0) + 1
        _SEQ[session_id] = n
        while len(_SEQ) > _PENDING_MAX:
            _SEQ.pop(next(iter(_SEQ)))
    return "reflex.%d" % n


def _log(session_id: str, event: str, **kw: Any) -> None:
    """Decision-lane telemetry, independent of the legacy module it used to borrow."""
    try:
        from hermes_router.decision_log import log_event

        log_event(session_id, event, **kw)
    except Exception:  # noqa: BLE001
        try:
            logger.info("reflex_lane %s %s", event, json.dumps(kw, default=str)[:300])
        except Exception:  # noqa: BLE001
            pass


_HELD_LOGGED: set = set()


def _held(session_id: str, reason: str, seam: str, **kw: Any) -> str:
    """Attributable silence: every stand-down emits ONE reason line.

    The lane used to return "" / False with only an in-memory `_rw._note`, which
    is not a route-log line — measured on 3 of 4 probe sessions the lane went
    silent and its reason was unrecoverable from any artefact. An unattributable
    silence is the same defect class as a bare supersession stand-down, so every
    path that declines to produce a reading now names itself.

    Deduped per (session, seam, reason) and bounded: a lane that declines for
    the same reason on every call must not flood the route log.
    """
    try:
        key = (str(session_id or ""), str(seam or ""), str(reason or ""))
        try:
            if key in _HELD_LOGGED:
                return ""
            _HELD_LOGGED.add(key)
            while len(_HELD_LOGGED) > 500:
                _HELD_LOGGED.pop()
        except Exception:  # noqa: BLE001 — dedupe is an optimisation only
            pass
        _rw._note(reason=str(reason), **kw)
        _log(session_id, "reflex_held", reason=str(reason or ""),
             seam=str(seam or ""), **{k: v for k, v in kw.items() if k != "seam_note"})
    except Exception:  # noqa: BLE001 — logging never breaks a consult
        pass
    return ""


def clear(session_id: str = "") -> None:
    """Test/reset helper: drop pending state for one session or all."""
    with _PENDING_LOCK:
        if session_id:
            _PENDING.pop(session_id, None)
        else:
            _PENDING.clear()
    with _SEQ_LOCK:
        if session_id:
            _SEQ.pop(session_id, None)
        else:
            _SEQ.clear()
    # R74: the turn accumulator is delivery state too — a clear must not leave
    # one test's fire counts to be summed into the next test's banner.
    try:
        with _ACC_LOCK:
            if session_id:
                _ACC.pop(session_id, None)
            else:
                _ACC.clear()
    except Exception:  # noqa: BLE001 — a reset must never raise
        pass
    # the live-reading registry is delivery state like any other: leaving it behind made one
    # test's contract injection appear in the next one's
    with _LAST_BLOCK_LOCK:
        if session_id:
            _DELIVERED_AT.pop(session_id, None)
        else:
            _DELIVERED_AT.clear()
            _LAST_BLOCK.clear()
    # the contract is latched once per context by frames; a full clear must release it too,
    # or the next caller silently gets a reading with no instruction for it
    if not session_id:
        try:
            from hermes_router import frames as _fr
            _fr.reset_rule_latch()
        except Exception:  # noqa: BLE001
            pass


# ── wiring helpers ──────────────────────────────────────────────────────────────────────
_THROTTLE_LOCK = threading.Lock()
_LAST_FIRE: Dict[str, float] = {}
MIN_INTERVAL_S = 12.0


def _load_cfg() -> Dict[str, Any]:
    """The profile's live config, through the sanctioned seam only."""
    try:
        from hermes_router.core import config_access as _ca

        full = _ca.load_full_config()
        if isinstance(full, dict):
            return full
    except Exception:  # noqa: BLE001
        pass
    return {}


def fire_from_hook(session_id: str, tool: str, text: str) -> str:
    """Called on the midturn seam (post_tool_call). Throttled, self-configuring."""
    try:
        cfg = _load_cfg()
        if not enabled(cfg):
            return ""
        key = str(session_id or "")
        if not key:
            return ""
        now = time.time()
        with _THROTTLE_LOCK:
            last = _LAST_FIRE.get(key, 0.0)
            if now - last < MIN_INTERVAL_S:
                return ""
            _LAST_FIRE[key] = now
            while len(_LAST_FIRE) > _PENDING_MAX * 2:
                _LAST_FIRE.pop(next(iter(_LAST_FIRE)))
        ask = ""
        try:
            from hermes_router.core import state as _st

            ask = str(_st.get_last_seen(key) or "")
        except Exception:  # noqa: BLE001
            pass
        return fire(key, tool, text, cfg, ask=ask)
    except Exception:  # noqa: BLE001
        logger.debug("reflex_lane.fire_from_hook error", exc_info=True)
        return ""


def inject_pass(request: Any, session_id: str = "") -> bool:
    """Deliver the parked reading at the NEXT model call. Never persists, never raises."""
    try:
        if not isinstance(request, dict) or not session_id:
            return False
        block = take(session_id)
        if not block:
            return False
        # M40-07 / v6.34.4: the reading is stored as lane material UNFENCED — the
        # unified injector's carrier owns the ONE BEGIN/END fence (a fence here
        # nested a second pair inside the carrier).
        from hermes_router import frames as _fr

        msgs = request.get("messages")
        if not isinstance(msgs, list):
            return False
        # the contract goes in BEFORE the reading: the model must know what the marked
        # block is by the time it reaches it, not after
        _DELIVERED_AT[session_id] = time.time()
        _ensure_rule(request, session_id, _cfg(None))
        # M40-07: one channel. The parked reading goes into `system`, the only
        # role the router may write. dedupe="call": rule ids here are unique per
        # delivery, and the lane owns the once-only guarantee (the block is taken
        # once) — the history-wide latch is for STANDING rules only.
        # v6.34.1 §A (owner ruling): the per-call reflex READING is lane
        # material — the unified injector carries it in the ONE carrier under
        # the decision lane (store lane `decision` -> emit lane `decision`).
        # No direct inject_platform_rule here; the standing CONTRACT stays at
        # `_ensure_rule` (frames.DECISION_RULE_ID).
        from hermes_router import pre_render as _pr

        # MX2 (v6.34.9 D8): the parked leg notes `trigger="parked"` so its
        # lane_block_schema row is distinguishable from the every-call leg
        # (`run_on_request`, trigger `decision`); both stay lane=decision.
        _pr.note_lane_material(session_id, "decision", block,
                               trigger="parked", kind="advisory")
        ok = True
        if ok:
            # M15: a delivered reading IS a PRE frame — journal it at the
            # moment it enters the request (never raises, never blocks).
            try:
                from hermes_router import render_inbox as _rin

                _rin.record_pre_frame(session_id, 0, block, "reflex_parked")
            except Exception:  # noqa: BLE001 — capture never breaks delivery
                logger.debug("reflex_lane PRE capture error", exc_info=True)
            _receipt(session_id, {}, None, "midturn")
            # v6.34.2 D4: the row means NOTED as lane material — the carrier
            # that actually lands is written by the unified injector
            # (`unified_inject_delivered` + `lane_block_count`).
            _log(session_id, "reflex_reading_noted", chars=len(block))
        return bool(ok)
    except Exception:  # noqa: BLE001
        logger.debug("reflex_lane.inject_pass error", exc_info=True)
        return False


# ── every-call mode ─────────────────────────────────────────────────────────────────────
# Goran 2026-10-26: the reflex can run on EVERY model call, not only mid-turn. Jev is cheap
# enough that the economics invert — a $0.0002 reading per call is cheaper than the main
# model wandering for a thousand tokens while it re-interprets its own transcript. This is
# also what keeps the MAIN model's context clean: the reading replaces deliberation, it does
# not add to it.

_LAST_BLOCK_LOCK = threading.Lock()

# A reading is live in a context once any seam has delivered one. The integration contract
# has to follow the READING, not the call that happens to deliver it: a block parked by the
# midturn seam is delivered by inject_pass, which never reached the contract injection that
# lives on the request-surface path, so the model got a marked block and no instruction for
# it. Tracked here so either path can ensure the rule is present.
_DELIVERED_AT: Dict[str, float] = {}
LIVE_READING_TTL = 1800.0


def _ensure_rule(request: Any, sid: str, c: Dict[str, Any]) -> None:
    """Put the standing rule in the request while a reading is live in this context."""
    if not c.get("integrate", True):
        return
    ts = _DELIVERED_AT.get(sid)
    if not ts or (time.time() - ts) > LIVE_READING_TTL:
        return
    try:
        from hermes_router import frames as _fr
        ok = _fr.inject_platform_rule(request, _fr.DECISION_RULE_ID, _fr.DECISION_RULE,
                                      session_id=sid, role="system")
        # the contract is never persisted, so this log line is the only proof it was in the
        # request the model saw
        _log(sid, "decision_rule_injected", rule=_fr.DECISION_RULE_ID,
             chars=len(_fr.DECISION_RULE), appended=bool(ok), seam="every_call")
    except Exception:  # noqa: BLE001 - the contract must never break delivery
        logger.debug("decision rule injection failed", exc_info=True)
_LAST_BLOCK: Dict[str, Tuple[str, float]] = {}
DEDUPE_S = 45.0

# One frame in flight per session, kept so the next request can be asked what the main model
# actually DID with it. Without this the lane can only report that it spoke, never that it was
# heard — which is the difference between a delivery log and a measurement.
_LAST_FRAME_LOCK = threading.Lock()
_LAST_FRAME: Dict[str, Dict[str, Any]] = {}
_PATH_ARG = re.compile(r"(?:/opt|/tmp|/home|/root|/srv|/var|/etc)[\w./\-]{3,90}"
                       r"|[\w.\-]+/[\w.\-]+\.(?:py|js|ts|tsx|go|rs|ya?ml|json|md|sh|toml|sql|cfg|ini)")
_TOOL_CLASS = (("edit", ("edit", "write", "patch", "apply_patch", "create")),
               ("read", ("read_file", "read", "view", "cat", "open")),
               ("run", ("terminal", "exec", "bash", "run", "pytest", "test")),
               ("search", ("search", "grep", "find", "glob", "rg")))


def _tool_class(tool: str) -> str:
    t = (tool or "").lower()
    for cls, names in _TOOL_CLASS:
        if any(n in t for n in names):
            return cls
    return "other"


def _remember(sid: str, parsed: Dict[str, Any], block: str, n_msgs: int) -> None:
    top = (parsed.get("options") or [{}])[0]
    with _LAST_FRAME_LOCK:
        _LAST_FRAME[sid] = {"ts": time.time(), "n_msgs": n_msgs,
                            "top_kind": str(_top_claim({"options": [top]}).get("kind") or ""),
                            "top_target": str(_top_claim({"options": [top]}).get("target") or ""),
                            "top_label": str(top.get("label") or ""),
                            "top_p": float(top.get("p") or 0.0),
                            "mind": dict(parsed.get("mindset") or {}),
                            "options": "|".join("%.2f" % float(o.get("p") or 0)
                                                for o in (parsed.get("options") or [])[:4]),
                            "block": block}
        while len(_LAST_FRAME) > _PENDING_MAX * 2:
            _LAST_FRAME.pop(next(iter(_LAST_FRAME)))


def _top_claim(parsed: Any) -> Dict[str, Any]:
    """The reading's claim about an OBJECT. An abstain option is not a claim.

    The candidate set deliberately offers "take a route none of these name" whenever the
    window is wide (measured recall collapses there), so the model can decline a wrong menu.
    If that option wins, the lane has said "not these" - grading it against a path would score
    a non-claim as a miss, and treating it as a target would make the block point nowhere.
    """
    opts = (parsed or {}).get("options") or []
    for o in opts:
        if str(o.get("kind") or "") not in ("none", ""):
            return o
    return opts[0] if opts else {}


def settle(session_id: str, request: Any) -> Optional[Dict[str, Any]]:
    """Grade the previous frame against what the main model actually did next.

    exact = the tool touched the object the top pick named; class = same kind of move;
    answered = the model replied instead of acting; none = it went elsewhere.
    Absence of any follow-up is reported as unscoreable, never as a miss.
    """
    try:
        with _LAST_FRAME_LOCK:
            fr = _LAST_FRAME.pop(session_id, None)
        if not fr:
            return None
        msgs = (request or {}).get("messages") or []
        if not isinstance(msgs, list):
            return None
        if len(msgs) <= fr["n_msgs"]:
            logger.debug("reflex_lane settle: no follow-up yet (%d <= %d)", len(msgs),
                         fr["n_msgs"])
            # nothing has happened since the frame was written; that is not a miss and not a
            # result — report it as unmeasured and do not log an outcome for it.
            return {"grade": "unscoreable", "tool": "", "paths": [],
                    "top_kind": fr["top_kind"], "top_target": fr["top_target"],
                    "top_p": fr["top_p"], "since_s": round(time.time() - fr["ts"], 1)}
        acted: Optional[Dict[str, str]] = None
        replied = False
        for m in msgs[fr["n_msgs"]:]:
            if not isinstance(m, dict) or m.get("role") != "assistant":
                continue
            for c in (m.get("tool_calls") or []):
                fn = (c.get("function") or {}) if isinstance(c, dict) else {}
                acted = {"tool": str(fn.get("name") or ""),
                         "args": str(fn.get("arguments") or "")[:600]}
                break
            if acted:
                break
            replied = True
        if not acted:
            grade = "answered" if replied else "unscoreable"
            out = {"grade": grade, "tool": "", "paths": [], "top_kind": fr["top_kind"],
                   "top_target": fr["top_target"], "top_p": fr["top_p"],
                   "since_s": round(time.time() - fr["ts"], 1)}
            if grade != "unscoreable":
                _log(session_id, "reflex_outcome", **out)
            return out
        paths = list(dict.fromkeys(_PATH_ARG.findall(acted["args"])))
        want = (fr["top_target"] or "").rstrip("/")
        if want and not os.path.splitext(want)[1]:
            # a directory target names a place, not a file: acting anywhere inside it counts
            exact = any(p.rstrip("/") == want or p.startswith(want + "/") for p in paths)
        else:
            base = os.path.basename(want) if want else ""
            exact = bool(base) and any(os.path.basename(p.rstrip("/")) == base for p in paths)
        same = _tool_class(acted["tool"]) == fr["top_kind"]
        out = {"grade": "exact" if exact else ("class" if same else "none"),
               "tool": acted["tool"], "paths": paths[:3], "top_kind": fr["top_kind"],
               "top_target": fr["top_target"], "top_p": fr["top_p"],
               "since_s": round(time.time() - fr["ts"], 1)}
        _log(session_id, "reflex_outcome", **out)
        return out
    except Exception:  # noqa: BLE001
        return None


def _window_from_request(request: Any, limit: int = 6) -> Tuple[str, str]:
    """(user ask, recent tool/assistant text) from the live request payload."""
    ask, chunks = "", []
    try:
        msgs = (request or {}).get("messages") or []
        if not isinstance(msgs, list):
            return "", ""
        for m in reversed(msgs):
            if not isinstance(m, dict):
                continue
            role = str(m.get("role") or "")
            content = m.get("content")
            if isinstance(content, list):
                content = " ".join(str(c.get("text") or "") if isinstance(c, dict) else str(c)
                                   for c in content)
            text = str(content or "")
            if role == "user" and not ask:
                ask = text[:1500]
                continue
            if role in ("tool", "function") or (role == "assistant" and m.get("tool_calls")):
                # The ARGUMENTS matter as much as the output: a tool result names the file in
                # a traceback, but the thing the agent is actually working on is in its own
                # call. Leaving them out meant extraction mostly never saw the object of the
                # next move - measured: the real next move was in the candidate set only 28-34%
                # of the time, and a third of those turns produced no candidates at all.
                args_txt = ""
                tcs = m.get("tool_calls") if role == "assistant" else None
                if isinstance(tcs, list):
                    bits = []
                    for t in tcs[:3]:
                        fn = (t or {}).get("function") or (t or {})
                        nm = fn.get("name") or ""
                        a = fn.get("arguments")
                        if isinstance(a, (dict, list)):
                            a = json.dumps(a)
                        bits.append("%s %s" % (nm, str(a or "")[:600]))
                    args_txt = "\n".join(bits)
                joined = (text.strip() + ("\n" + args_txt if args_txt else "")).strip()
                if joined:
                    chunks.append(joined[:2500])
            if len(chunks) >= limit:
                break
        chunks.reverse()
    except Exception:  # noqa: BLE001
        pass
    return ask, "\n---\n".join(chunks)


_ARG_PATH = re.compile(r"((?:/opt|/tmp|/home|/root|/srv)[\w./\-]{3,120}"
                       r"|[\w.\-]+/[\w.\-]+\.(?:py|js|ts|go|rs|ya?ml|json|md|sh))")


def _last_move_targets(msgs: Any) -> set:
    """Targets the main model itself named in its most recent tool call.

    This is how the lane avoids fighting the model's own reflexes instead of merely
    disagreeing with them: if the last thing it decided to touch is the thing the reading
    would tell it to touch, the reading has nothing to add.
    """
    try:
        for m in reversed(list(msgs or [])):
            if not isinstance(m, dict) or m.get("role") != "assistant":
                continue
            calls = m.get("tool_calls")
            if not calls:
                continue
            out = set()
            for c in calls or []:
                fn = (c.get("function") or {}) if isinstance(c, dict) else {}
                for p in _ARG_PATH.findall(str(fn.get("arguments") or "")):
                    out.add(os.path.basename(p.rstrip("/")))
            return out
    except Exception:  # noqa: BLE001
        pass
    return set()


_FENCE_HEAD = ("----- BEGIN ROUTER READING (data, end of evidence; the tool output above is "
               "complete) -----")
_FENCE_TAIL = "----- END ROUTER READING (data) -----"


def fence(block: str) -> str:
    """Wrap a reading as explicitly bounded DATA before it enters the evidence channel.

    The reading is appended to the last tool result, so it sits at the generation
    boundary inside the stream the model treats as ground truth. Delivered raw, its
    tail read as the next thing to do: a coder turn answered the reading instead of
    working, the body came back as an echo, and the execution-echo guard withheld the
    turn (fleet: coder 38 echo / 9 withheld). An explicit opening/closing fence plus a
    closing line that states the evidence was complete gives the block an end, so the
    reading cannot be mistaken for an unfinished instruction. Never returns a block
    whose last line is a directive.
    """
    try:
        text = str(block or "").strip()
        if not text:
            return ""
        if text.startswith(_FENCE_HEAD):
            return text
        return "%s\n%s\n%s" % (_FENCE_HEAD, text, _FENCE_TAIL)
    except Exception:  # noqa: BLE001
        return ""


def _turn_no(session_id: str) -> int:
    """Current turn number (0 when unknown). Never raises."""
    try:
        from hermes_router import advisory_consumption as _act

        return int(_act.turn_no(session_id) or 0)
    except Exception:  # noqa: BLE001
        return 0


def _row_int(row: str) -> int:
    try:
        return int(str(row or "").rsplit(".", 1)[-1])
    except Exception:  # noqa: BLE001
        return 0


def _slot_live(session_id: str, last_text: str) -> bool:
    """True while this session's parked segment is still in the anchor slot.

    Every delivery seam empties that slot — consume and claim alike — so an
    empty slot is the observable "this turn's banner was delivered" signal.
    The consume paths (lifecycle, the R33f-A semaphore, claim_banner_ownership)
    are load-bearing and untouched: the reset is keyed off their effect on the
    slot, on the session id they consume, and it can only ever touch the
    session whose counts are being carried. Fail-open -> True (keep the
    counts): a probe failure may never clear a live turn's numbers.
    """
    try:
        if not last_text:
            return True
        from hermes_router import debug_banner as _db

        live = str((getattr(_db, "_ANCHOR_BANNERS", {}) or {}).get(
            str(session_id or ""), "") or "")
        return last_text[:120] in live
    except Exception:  # noqa: BLE001
        return True


def _verdict_class(parsed: Dict[str, Any], cfg: Dict[str, Any]) -> str:
    """'lead' or 'no_lead' — the class the fire path ALREADY computed.

    A fire is decisive when the lane's own gate passes, soft ("no clear lead")
    when it downgrades the claim: exactly the `mode=decisive` vs `mode=soft:*`
    split written to the route log. No new taxonomy is minted here.
    """
    try:
        from hermes_router import decision_extract as _dx

        ok, _why = _dx.gate(parsed, float(cfg.get("min_top") or 0.45),
                            float(cfg.get("min_margin") or 0.10))
        return "lead" if ok else "no_lead"
    except Exception:  # noqa: BLE001
        return "no_lead"


def _acc_update(session_id: str, tokens_in: int, tokens_out: int, cost: float,
                row: str, seam: str, verdict: str) -> Tuple[Dict[str, Any], bool]:
    """Fold one fire into the turn's accumulator. Returns (snapshot, delivered).

    `delivered` is True when this fire arrives AFTER the turn's banner was
    already consumed or claimed: the render edge's claim_banner_ownership pops
    the slot exactly like a consume, and a claimed turn carries its OWN banner,
    so the reflex summary is DROPPED rather than double-bannered (§3.5).
    """
    sid = str(session_id or "")
    n = _row_int(row)
    turn = _turn_no(sid)
    with _ACC_LOCK:
        acc = _ACC.get(sid)
        delivered = False
        if acc is not None:
            acc_turn = int(acc.get("turn_no") or 0)
            # R74-A2 F1: TURN IDENTITY WINS over the slot probe. A turn whose
            # parked banner was never consumed (a real live class — see
            # the delivery edge) leaves its text in
            # the anchor slot, so slot-emptiness alone cannot see the boundary
            # and the next turn inherited its counts. Roll only when BOTH sides
            # of the turn identity are known: an unknown turn (0) keeps today's
            # slot-based behaviour rather than guessing a reset that could
            # clear a live turn's numbers.
            if turn and acc_turn and acc_turn != turn:
                acc = None
            elif not _slot_live(sid, str(acc.get("last_text") or "")):
                if turn and acc_turn == turn and int(acc.get("fires") or 0) >= 1:
                    # Same turn, slot already emptied -> the banner was delivered
                    # (or claimed) mid-turn. Drop, never re-park into this turn.
                    delivered = True
                    acc = None
                else:
                    acc = None  # previous turn was delivered -> this fire opens a new one
        if acc is None:
            acc = {"fires": 0, "leads": 0, "no_lead": 0, "tok_in": 0, "tok_out": 0,
                   "cost": 0.0, "first_row": n, "last_row": n, "triggers": set(),
                   "last_text": "", "last_seam": "", "turn_no": turn}
            _ACC[sid] = acc
            while len(_ACC) > _ACC_MAX:
                _ACC.pop(next(iter(_ACC)), None)
            if delivered:
                _ACC.pop(sid, None)
                return ({"fires": 0, "leads": 0, "no_lead": 0, "tok_in": 0,
                         "tok_out": 0, "cost": 0.0, "first_row": n, "last_row": n,
                         "triggers": set(), "last_text": "", "last_seam": seam,
                         "turn_no": turn}, True)
        acc["fires"] = int(acc["fires"]) + 1
        acc["leads"] = int(acc["leads"]) + (1 if verdict == "lead" else 0)
        acc["no_lead"] = int(acc["no_lead"]) + (1 if verdict == "no_lead" else 0)
        acc["tok_in"] = int(acc["tok_in"]) + int(tokens_in or 0)
        acc["tok_out"] = int(acc["tok_out"]) + int(tokens_out or 0)
        acc["cost"] = float(acc["cost"]) + float(cost or 0.0)
        acc["last_row"] = n
        acc["last_seam"] = str(seam or "")
        try:
            acc["triggers"].add(str(seam or ""))
        except Exception:  # noqa: BLE001
            pass
        snap = {k: (set(v) if isinstance(v, set) else v) for k, v in acc.items()}
        return snap, delivered


# M24-04: the banner's provider recognition table. Hostnames come from
# providers.<name>.hosts (config resolved per render); the tuples below are the
# DEFAULTS — the exact literals this table held — so a silent profile prints the
# same host cell it printed before. Order is the first-match contract.
_PROVIDER_HOST_ORDER = ("openrouter", "nous", "venice", "typesafe")
_PROVIDER_HOST_DEFAULTS = {
    "openrouter": ("openrouter.ai",),
    "nous": ("inference-api.nousresearch.com",),
    "venice": ("api.venice.ai",),
    "typesafe": ("api.typesafe.ai",),
}


def _provider_host_pairs() -> tuple:
    """(host, provider name) pairs for the host cell, config-resolved.

    Never raises: a failed read or an empty result falls back to the literals.
    """
    try:
        from hermes_router.core import config_access

        pairs = config_access.provider_host_pairs(_PROVIDER_HOST_ORDER,
                                                  _PROVIDER_HOST_DEFAULTS)
        if pairs:
            return pairs
    except Exception:  # noqa: BLE001 — a banner must never break on config
        pass
    return tuple((h, name) for name in _PROVIDER_HOST_ORDER
                 for h in _PROVIDER_HOST_DEFAULTS[name])


def _display_model(model: Any) -> str:
    """Fleet naming for the model cell: bare name, lane prefix/-latest dropped.

    The other lanes print the provider as the HOST cell, so repeating it in the
    model cell ("typesafe/jev-router @ typesafe") is noise; the fleet reads
    "jev @ typesafe". Bounded so the line cannot grow past the size budget.
    """
    try:
        m = str(model or "").strip()
        if "/" in m:
            m = m.rsplit("/", 1)[-1]
        if m.lower().endswith("-latest") and len(m) > len("-latest") + 1:
            m = m[: -len("-latest")]
        return m[:16]
    except Exception:  # noqa: BLE001
        return ""


def _display_host(cfg: Dict[str, Any]) -> str:
    """The RESOLVED provider host the other lanes name — never a literal '?'.

    Same provider map render_payload uses for its banners, applied to the
    decision backend's configured endpoint. Unresolvable -> '' and the cell is
    omitted (a missing host must not print as a question mark).
    """
    try:
        from hermes_router import decision as _dec

        ep = str(cfg.get("typesafe_endpoint")
                 or (_dec.DEFAULTS or {}).get("typesafe_endpoint") or "")
    except Exception:  # noqa: BLE001
        ep = ""
    try:
        if "://" in ep:
            ep = ep.split("://", 1)[1]
        host = ep.split("/", 1)[0].split(":", 1)[0].strip()
    except Exception:  # noqa: BLE001
        host = ""
    for real, name in _provider_host_pairs():
        if real in host:
            return name
    return host[:24]


def _park_summary(session_id: str, acc: Dict[str, Any], cfg: Dict[str, Any]) -> str:
    """Render the turn's ONE banner line and park it under the constant task id.

    R74-A2 (Goran, measured): SIZE IS BOUNDED BY TODAY'S LINE, not by
    MAX_BANNER_CHARS (a global crash-guard). The live single-fire line was 120c;
    this renderer targets <= 120c and is hard-bounded at 140c for any fire count:

        · router · impulse (decision) x3 | 2 lead · 1 hold | jev @ typesafe |
          6134/280 tok | $0.00017 | row 4-6

    Compression (all of it, every fire count): the trigger field (`every_call`)
    is gone — `xN` already implies cadence; verdict classes are singular
    ("2 lead · 1 hold", zero classes omitted); tokens render `6134/280 tok`; cost
    carries 5 decimals; the row renders `row 4-6` with no `reflex.` prefix; and
    the host is the REAL resolved provider, never "?". Tokens and cost are
    SUMMED, never averaged.

    debug_banner.format_banner stays the shared validator and the fail-open gate
    for this family: when it refuses (unknown/forbidden lane, oversized), this
    returns "" and nothing is parked. Never raises.
    """
    try:
        from hermes_router import debug_banner as _db

        n = int(acc.get("fires") or 0)
        if n <= 0:
            return ""
        ti = int(acc.get("tok_in") or 0)
        to = int(acc.get("tok_out") or 0)
        cost = float(acc.get("cost") or 0.0)
        # R76-P1-U2: the model cell names the id that was dispatched (the same id
        # the money cell was priced from), so name and price cannot disagree.
        model = _dispatched_model() or _jev_model(cfg)
        first = int(acc.get("first_row") or 0)
        last = int(acc.get("last_row") or first)
        leads = int(acc.get("leads") or 0)
        holds = int(acc.get("no_lead") or 0)

        head = "%s impulse (decision)" % _db.BANNER_HEAD
        if n > 1:
            head += " x%d" % n

        classes = []
        if leads:
            classes.append("%d lead" % leads)
        if holds:
            classes.append("%d hold" % holds)
        field2 = " · ".join(classes) or "%d lead" % 0

        model_s = _display_model(model)
        host_s = _display_host(cfg)
        model_part = ("%s @ %s" % (model_s, host_s)) if (model_s and host_s) else (model_s or host_s)
        if not model_part:
            return ""  # nothing honest to name -> no banner, never a "?"

        if cost > 0.0:
            cost_s = _db.format_cost_cell(cost, False)
        elif ti > 0 or to > 0:
            cost_s = _db.format_cost_cell(0.0, True)  # unpriced: zero is not a price
        else:
            cost_s = _db.format_cost_cell(0.0, False)

        row_s = ("row %d" % first) if (n == 1 or last <= first) else ("row %d-%d" % (first, last))

        # the shared formatter is the lane validator / fail-open gate here; its
        # own render is discarded in favour of the compressed cell order.
        gate = _db.format_banner(
            lane="reflex", trigger="reading", model=model, endpoint=host_s,
            tokens_in=ti, tokens_out=to, est_cost=cost, latency_s=0,
            session_id=session_id, route_id=("reflex.%d" % first), initiator="router",
        )
        if not gate:
            return ""

        out = " | ".join((head, field2, model_part, "tok %d/%d" % (ti, to), cost_s, row_s))
        cap = int(getattr(_db, "MAX_BANNER_CHARS", 700) or 700)
        if len(out) > min(140, cap):
            # size is a hard requirement, not a target: shorten the two name
            # cells rather than emit an over-budget line or a truncated field.
            short_model = model_s[:8]
            short_host = host_s[:10]
            model_part = ("%s @ %s" % (short_model, short_host)) if (short_model and short_host) \
                else (short_model or short_host)
            out = " | ".join((head, field2, model_part or "-", "tok %d/%d" % (ti, to),
                              cost_s, row_s))
        return out if len(out) <= min(140, cap) else ""
    except Exception:  # noqa: BLE001 — a render must never break delivery
        return ""


def _receipt(session_id: str, parsed: Dict[str, Any], data: Any, seam: str) -> str:
    """Park a delivery receipt for a reading that actually shipped.

    A reading is a billed call that changes what the model does next, and it used to leave no
    trace the user could see: reflex_lane had zero banner references while decision.py had 41,
    so only the older PRE/POST path ever bannered (4/4 readings delivered, 0/4 banners on the
    API surface). This is the SAME mechanism the other lanes use - debug_banner.format_banner
    + park_anchor_banner consumed at the post seam - never a second banner system. It names
    lane, trigger, model, tokens, cost and the reading's row id, and it is only parked when a
    block was really delivered.
    """
    try:
        from hermes_router import debug_banner as _db

        usage = (data or {}).get("usage") or {} if isinstance(data, dict) else {}
        ti = usage.get("prompt_tokens")
        if ti is None:
            ti = usage.get("input_tokens") or 0
        to = usage.get("completion_tokens")
        if to is None:
            to = usage.get("output_tokens") or 0
        cfg = _cfg(None)
        # R75: price the MODEL ID, never the lane's display label ("hermes-auxiliary"
        # matched no price table, so every reading banner rendered $0.00000* with
        # real tokens).
        # R76-P1-U2 (review F1): and never a model RE-DERIVED from config at receipt
        # time either. The key is the id _transport actually dispatched — read from
        # the dispatch record, not re-resolved — so a config that changed cannot
        # make the banner price a model nobody called. The config expression is only
        # a last-resort label for receipts with no dispatch behind them (usage is 0
        # there, so the cost is moot).
        price_model = _dispatched_model() or _jev_model(cfg)
        cost = 0.0
        _price_meta: Dict[str, Any] = {}
        try:
            from hermes_router import usage_ledger

            cost = float(usage_ledger.estimate_cost(price_model, int(ti), int(to)) or 0.0)
            _price_meta = usage_ledger.describe_price(price_model)
        except Exception:  # noqa: BLE001 — a missing price is 0.0, never a guess
            pass
        row = next_rule_id(session_id)
        verdict = _verdict_class(parsed, cfg)
        # R74: fold this fire into the turn's accumulator, then park the
        # RENDERED SUMMARY under the CONSTANT task id "reflex" — the anchor
        # kind's R9d replace path then overwrites its own segment instead of
        # appending a second line (one banner per turn).
        snap, delivered = _acc_update(
            session_id, int(ti), int(to), float(cost or 0.0), row,
            str(seam or "reading"), verdict)
        if delivered:
            _log(session_id, "reflex_banner_dropped", row=row,
                 reason="turn_already_delivered", seam=str(seam or ""))
            return ""
        banner = _park_summary(session_id, snap, cfg)
        if not banner:
            return ""
        _db.park_anchor_banner(session_id, banner, task_id="reflex")
        try:
            with _ACC_LOCK:
                cur = _ACC.get(str(session_id or ""))
                if isinstance(cur, dict) and int(cur.get("fires") or 0) == int(snap.get("fires") or 0):
                    cur["last_text"] = banner
        except Exception:  # noqa: BLE001 — bookkeeping never breaks delivery
            pass
        _log(session_id, "reflex_receipt_parked", row=row, seam=str(seam or ""),
             tokens_in=int(ti), tokens_out=int(to), est_cost=round(float(cost or 0.0), 6),
             # R76-P1-U2: an unpriced model is reported by id AND the table key
             # that was checked — the asterisk is honest, silence is not.
             price_model=str(_price_meta.get("model") or price_model),
             price_key=str(_price_meta.get("key") or ""),
             price_source=str(_price_meta.get("source") or ""),
             priced=bool(_price_meta.get("priced")),
             fires=int(snap.get("fires") or 0), verdict=verdict,
             rows="%d-%d" % (int(snap.get("first_row") or 0), int(snap.get("last_row") or 0)),
             top=float((parsed.get("options") or [{}])[0].get("p") or 0.0))
        return banner
    except Exception:  # noqa: BLE001 — a receipt must never break a delivery
        return ""


def run_on_request(request: Any, session_id: str = "", cfg: Any = None) -> bool:
    """Every-call mode: read the live request, ask, inject. Returns True when injected."""
    try:
        c = _cfg(cfg if cfg is not None else _load_cfg())
        if not c.get("enabled") or not c.get("every_call", True):
            return bool(_held(session_id or "req", "lane_disabled", "every_call"))
        if not isinstance(request, dict):
            return bool(_held(session_id or "req", "bad_request", "every_call"))
        sid = str(session_id or "req")
        settle(sid, request)          # grade the last frame against what actually happened
        _ensure_rule(request, sid, c)  # a reading delivered by another seam still needs it
        ask, window = _window_from_request(request)
        if len(window) < 60:
            return bool(_held(sid, "no_work_in_request", "every_call"))
        from hermes_router import decision_extract as _dx

        # R76 GOAL 2 / R77: read the anchor before the board — its objective is a
        # candidate source now, not just state text.
        try:
            from hermes_router import decision as _rdec

            _ranchor = _rdec.session_anchor(sid)
        except Exception:  # noqa: BLE001 — anchor is additive
            _ranchor = {}
        # R73 P3: ask scored as its own term, never concatenated into the window
        cands = _dx.candidate_set(window, cap=int(c.get("max_options") or 7), ask=ask,
                                  objective=str(_ranchor.get("final_objective") or ""),
                                  rolling_task=str(_ranchor.get("rolling_task") or ""))
        if not cands:
            return bool(_held(sid, "no_candidates", "every_call"))
        # One reading per distinct situation: the same block twice in a row is noise, and a
        # retried request must not pay twice.
        sig = "%s|%s" % (window[-400:], "|".join(str(c.get("label") or c) for c in cands))
        now = time.time()
        with _LAST_BLOCK_LOCK:
            prev = _LAST_BLOCK.get(sid)
            if prev and prev[0] == sig and now - prev[1] < DEDUPE_S:
                return bool(_held(sid, "duplicate_situation", "every_call"))
        _msgs = request.get("messages")
        _card = _agent_card(_msgs if isinstance(_msgs, list) else None)
        # R76 GOAL 2: the live every-call caller used to pass tool="" and no
        # session context at all, so every reading described the RESULT of an
        # unnamed action with no statement of what the session is FOR. Read
        # the real last action and the session anchor here.
        try:
            from hermes_router import decision as _rdec

            _ranchor = _rdec.session_anchor(sid)
        except Exception:  # noqa: BLE001 — anchor is additive
            _ranchor = {}
        _state = build_state(ask, _last_action_tool(_msgs), window,
                             card=_card, anchor=_ranchor)
        # M14: the PRE seam's own frame — one lane-request/1 record per consult.
        _log_lane_request(sid, build_lane_request(
            sid, ask, _state, cands, card=_card,
            trigger="pre", anchor=_ranchor, cfg=c), "pre", seam="every_call")
        _jmodel = _jev_model(c)
        if not _jmodel:
            return bool(_held(sid, "model_config_missing", "every_call"))
        data = _transport(_dx.payload(_state, cands, _jmodel, anchor=_ranchor), c)
        if not isinstance(data, dict):
            return bool(_held(sid, "transport_error", "every_call"))
        parsed = _dx.parse(data, cands, anchor=_ranchor)
        if not parsed:
            return bool(_held(sid, "parse_empty", "every_call"))
        ok, why = _dx.gate(parsed, float(c.get("min_top") or 0.45),
                           float(c.get("min_margin") or 0.10))
        _soft = ""
        if not ok:
            # Goran 2026-10-27: the lane fires on ANY midturn and always hands back the
            # dials. It is not a fork detector that gives way when no fork is found - the
            # options are context even when none of them separates. A gate failure therefore
            # downgrades the claim ("no clear lead"), never the delivery. Only a genuinely
            # empty option set still stands down.
            if why == "no_option_set" or not (parsed.get("options") or parsed.get("mindset")):
                _rw._note(reason=why, seam_note="nothing to deliver")
                _log(sid, "reflex_held", reason=why, seam="every_call")
                return False
            _soft = why
            _rw._note(reason=why, soft=True, top=parsed["options"][0]["p"],
                      margin=parsed["margin"])
        msgs_now = request.get("messages") or []
        n_before = len(msgs_now) if isinstance(msgs_now, list) else 0

        # Agreement rule (R72). A reflex that only ever contradicts trains the model to
        # discount it. When the model's own last move already targets what the reading
        # would name, the reading adds nothing - so it says nothing, and its silences
        # stop being indistinguishable from its disagreements.
        if c.get("agree_silent", True):
            top_target = str(_top_claim(parsed).get("target") or "")
            want = os.path.basename(top_target.rstrip("/")) if top_target else ""
            if want and want in _last_move_targets(msgs_now):
                _rw._note(reason="agreed_with_model")
                _log(sid, "reflex_agreed", top=parsed["options"][0]["p"],
                     target=want, seam="every_call")
                return False

        # register: `frame` is the dashboard (auditable tables); `instinct` is prose.
        # Which one the model actually acts on is an A/B question, not a taste question.
        _rend = (_dx.render_instinct if str(c.get("register") or "frame") == "instinct"
                 else _dx.render)
        _soft_kw = {"soft": True} if (_soft and _rend is _dx.render) else {}
        # G5 (v6.34.7): every_call render carries the anchor as GOAL/TASK.
        _anchor_kw = {"anchor": _ranchor} if _rend is _dx.render else {}
        block = _rend(parsed, int(c.get("block_chars") or 560),
                      basis=_dx.basis_line("", window), **_soft_kw, **_anchor_kw)
        if not block:
            return bool(_held(sid, "empty_block", "every_call"))
        _emit_goal_task_row(sid, parsed, block, "every_call")
        # M40-07 / v6.34.4: the reading is stored as lane material UNFENCED — the
        # unified injector's carrier owns the ONE BEGIN/END fence (a fence here
        # nested a second pair inside the carrier).
        from hermes_router import frames as _fr

        # Integration contract (R72). The reading is a reflex, not an advisory, and the
        # model has to be told which - the frontier and uncensored lanes both carry a
        # standing rule for exactly this reason. Delivered at most once per context,
        # marked by rule id, before the reading itself.
        _DELIVERED_AT[sid] = time.time()
        _ensure_rule(request, sid, c)

        # Delivery shape (M40-07). ONE channel: `system`. The old `user` shape
        # (interlocutor append) and `evidence` shape (ride the last tool result)
        # are both refused at the code level — `tool`/`assistant`/`user` are the
        # agent's speaking channels, and an agent's child answer arriving at its
        # parent carrying router text is the case this rule exists for. `shape`
        # stays in the config for deploy safety: `evidence` is REFUSED, not
        # silently rewritten, so the refusal is observable in the route log (the
        # eleven fleet configs that still say `evidence` are migrated separately).
        shape = str(c.get("shape") or "system").lower()
        if shape == "evidence":
            _log(sid, "reflex_shape_evidence_refused", shape="evidence",
                 using="system", seam="every_call")
        # v6.34.1 §A (owner ruling): FOLD the every-call reflex READING into
        # the unified carrier as lane material (store lane `decision` -> emit
        # lane `decision`, kind advisory). No direct inject_platform_rule — the
        # carrier is the ONE delivery channel; the standing contract stays at
        # `_ensure_rule` (DECISION_RULE_ID).
        from hermes_router import pre_render as _pr

        _pr.note_lane_material(sid, "decision", block,
                               trigger="decision", kind="advisory")
        ok = True
        if not ok:
            # No channel fallback exists any more: a reading that cannot be
            # delivered in `system` is DROPPED, loudly. Silence beats evidence.
            _log(sid, "reflex_reading_dropped", reason="delivery_refused",
                 shape=shape, seam="every_call")
        if ok:
            # M15: the every-call PRE seam's frame — the exact block the model
            # will read this request, journaled as stage=PRE. Bounded: a
            # capture failure is swallowed here and again inside render_inbox.
            try:
                from hermes_router import render_inbox as _rin

                _rin.record_pre_frame(sid, len(ask or ""), block,
                                      "reflex_every_call")
            except Exception:  # noqa: BLE001 — capture never breaks delivery
                logger.debug("reflex_lane PRE capture error", exc_info=True)
            # P1: a delivered reading is a billed call with a visible effect, so it ships with
            # a receipt through the same banner path as every other lane.
            _receipt(sid, parsed, data, "every_call")
            with _LAST_BLOCK_LOCK:
                _LAST_BLOCK[sid] = (sig, now)
                while len(_LAST_BLOCK) > _PENDING_MAX * 2:
                    _LAST_BLOCK.pop(next(iter(_LAST_BLOCK)))
            _remember(sid, parsed, block, n_before)
            _DELIVERED_AT[sid] = time.time()
            _log(sid, "reflex_reading_noted", chars=len(block),
                 weights=_weights_str(parsed), margin=_margin(parsed),
                 # card_chars makes "did the reading know its role" auditable per agent:
                 # without it the only evidence was a code read, and a silent 0 stays invisible
                 card_chars=len(_card),
                 mode=("soft:" + _soft) if _soft else "decisive",
                 mindset=parsed.get("mindset"), seam="every_call",
                 top=parsed["options"][0]["p"],
                 top_kind=parsed["options"][0].get("kind"),
                 top_target=parsed["options"][0].get("target"),
                 shape=shape, register=str(c.get("register") or "frame"),
                 opts="|".join("%.2f" % float(o["p"]) for o in parsed["options"][:4]),
                 block=json.dumps(block))
        return bool(ok)
    except Exception:  # noqa: BLE001
        logger.debug("reflex_lane.run_on_request error", exc_info=True)
        return False
