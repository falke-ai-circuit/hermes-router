"""M87 — bounded tool loop for the unc lane's PRE render.

Before this module the PRE unc render was ONE `router.call` returning text: the
lane could describe an audit but could not read a repo or run anything. Here
the unc model is called with OpenAI tool schemas, the plugin executes the
returned `tool_calls`, feeds the results back in the same `messages` list, and
repeats until the model returns final text or a cap trips.

THREE KNOBS (core/schema.py)
    unc_lane_tools              int   max loop STEPS; 0 = OFF (today's bytes)
    unc_lane_tools_workdir      str   root; per-session dir = <root>/<session_id>
    unc_lane_tools_output_chars int   per tool-result truncation (head+tail,
                                      omitted count stated)

SAFETY
    read_file may read ANY path (the audit needs the repo). write_file and
    patch MUST resolve inside the per-session workdir or they refuse without
    writing. terminal runs with cwd = workdir and a bounded timeout.

FAIL-SAFE
    Every public helper catches and returns an error string / zero / default.
    `run_loop` never raises: a broken client becomes reason `exception:<type>`.
    Doubt ends the loop; it never escapes into the turn.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import time
from typing import Any, Dict, List, Optional, Tuple

KNOB_STEPS = "unc_lane_tools"
KNOB_WORKDIR = "unc_lane_tools_workdir"
KNOB_OUTPUT_CHARS = "unc_lane_tools_output_chars"

DEFAULT_WORKDIR = "/opt/data/tmp/unc_tools"
DEFAULT_OUTPUT_CHARS = 4000
TERMINAL_TIMEOUT_CAP_S = 60.0
CLOSE_MIN_S = 5.0
# A stub shorter than this at the cap still gets the closing call: the loop's
# last_text there is progress narration between tool calls, not an answer.
SHORT_TEXT_MIN = 600
CLOSE_PROMPT = ("Stop using tools. Answer the ask now, in plain text, "
                "using what you have found so far.")


def close_prompt() -> str:
    """The closing instruction for the loop's final call. Never raises.

    RENDER/1 contract off -> CLOSE_PROMPT byte-identical. Contract on (M108):
    ask for the contract block, labels derived from `unc_template` (one source),
    with BODY carrying the deliverable. Any failure (import, armed check,
    template read) falls back to CLOSE_PROMPT so the loop never breaks.
    """
    try:
        from hermes_router import pre_render, unc_template
        if not pre_render.unc_template_enabled():
            return CLOSE_PROMPT
        domain_label = str(unc_template.DOMAIN_FIELD).lower()
        status_label = str(unc_template.STATUS_FIELD).lower()
        lines = [
            "Stop using tools. Answer the ask now using what you have found, "
            "in the %s contract given at the top of this request."
            % unc_template.VERSION,
            "First line = header literally, no preamble, no code fence, "
            "nothing before it:",
            "### HERMES-ROUTER %s · uncensored · shadow-self · <%s> · <%s>"
            % (unc_template.VERSION, domain_label, status_label),
            "<%s>: the dominant domain label" % domain_label,
            "<%s>: %s" % (status_label, " | ".join(unc_template.STATUSES)),
            "One line per field, this order, form `▌**LABEL** value`:",
        ]
        for name in unc_template.FIELDS:
            lines.append("▌**%s** <value>" % name)
        lines.append("▌**%s**" % unc_template.BODY_FIELD)
        lines.append("<%s carries the deliverable itself, full length>"
                     % unc_template.BODY_FIELD)
        return "\n".join(lines)
    except Exception:  # noqa: BLE001 — closing prompt never escapes
        return CLOSE_PROMPT

_SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]")
_OMIT = "\n[... %d characters omitted ...]\n"


def _section() -> Dict[str, Any]:
    """The plugin's config section. Indirection kept patchable for tests."""
    try:
        from hermes_router.core import config_access

        return config_access.router_section() or {}
    except Exception:  # noqa: BLE001 — unreadable config is off
        return {}


def _int_knob(name: str, default: int) -> int:
    """A real int from config; anything else (bool, None, junk) -> default."""
    try:
        sec = _section()
        if not isinstance(sec, dict) or name not in sec:
            return default
        val = sec.get(name)
        if isinstance(val, bool) or val is None or not isinstance(val, int):
            return default
        return int(val)
    except Exception:  # noqa: BLE001
        return default


def enabled() -> int:
    """The step cap from `unc_lane_tools` (0 = off). Any error -> 0."""
    try:
        return max(0, _int_knob(KNOB_STEPS, 0))
    except Exception:  # noqa: BLE001
        return 0


def output_chars() -> int:
    """`unc_lane_tools_output_chars` — per tool-result truncation limit."""
    try:
        val = _int_knob(KNOB_OUTPUT_CHARS, DEFAULT_OUTPUT_CHARS)
        return val if val > 0 else DEFAULT_OUTPUT_CHARS
    except Exception:  # noqa: BLE001
        return DEFAULT_OUTPUT_CHARS


def workdir_root() -> str:
    """`unc_lane_tools_workdir` — the root for per-session workdirs."""
    try:
        sec = _section()
        raw = sec.get(KNOB_WORKDIR) if isinstance(sec, dict) else None
        if isinstance(raw, str) and raw.strip():
            return raw.strip()
        return DEFAULT_WORKDIR
    except Exception:  # noqa: BLE001
        return DEFAULT_WORKDIR


def workdir_for(session_id: Any) -> str:
    """`<root>/<sanitised session_id>`, created (exist_ok=True). Never raises."""
    try:
        root = workdir_root()
        raw = str(session_id or "")
        san = _SAFE_NAME.sub("_", raw).strip(".") or "default"
        if san in ("", ".", ".."):
            san = "default"
        path = os.path.join(root, san)
        try:
            os.makedirs(path, exist_ok=True)
        except Exception:  # noqa: BLE001 — execute reports the failure
            pass
        return path
    except Exception:  # noqa: BLE001
        return DEFAULT_WORKDIR


def _truncate(text: Any, limit: Optional[int] = None) -> str:
    """Truncate to `limit` chars HEAD AND TAIL stating the omitted count.

    Same discipline as `pre_render.bound_body`: a silent cut reads as the whole
    tool result. Never raises.
    """
    try:
        body = str(text or "")
        cap = int(limit if limit is not None else output_chars())
        if cap <= 0 or len(body) <= cap:
            return body
        marker = _OMIT % (len(body) - cap)
        keep = max(0, cap - len(marker))
        head = (keep * 2) // 3
        tail = keep - head
        return body[:head] + marker + (body[-tail:] if tail else "")
    except Exception:  # noqa: BLE001
        return ""


def tool_schemas() -> List[Dict[str, Any]]:
    """OpenAI-format tool schemas — exactly four: read_file, write_file, patch,
    terminal. Never raises (empty list on unexpected failure)."""
    try:
        return [
            {
                "type": "function",
                "function": {
                    "name": "read_file",
                    "description": "Read a text file (any absolute path). "
                                   "Output is truncated head+tail when large.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "path": {"type": "string",
                                     "description": "File path to read."},
                        },
                        "required": ["path"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "write_file",
                    "description": "Write a file INSIDE the session workdir "
                                   "(paths outside it are refused).",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "path": {"type": "string",
                                     "description": "Path inside the workdir."},
                            "content": {"type": "string",
                                        "description": "Full file content."},
                        },
                        "required": ["path", "content"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "patch",
                    "description": "Replace the first occurrence of old_string "
                                   "with new_string in a file INSIDE the "
                                   "session workdir (refused outside).",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "path": {"type": "string"},
                            "old_string": {"type": "string"},
                            "new_string": {"type": "string"},
                        },
                        "required": ["path", "old_string", "new_string"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "terminal",
                    "description": "Run a shell command with cwd = the session "
                                   "workdir; returns combined stdout+stderr.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "command": {"type": "string"},
                        },
                        "required": ["command"],
                    },
                },
            },
        ]
    except Exception:  # noqa: BLE001
        return []


def _resolve_in_workdir(path: Any, workdir: Any) -> Tuple[str, bool]:
    """Resolve `path` against `workdir`; (real_path, inside?). Never raises."""
    try:
        raw = str(path or "").strip()
        if not raw:
            return "", False
        base = os.path.realpath(str(workdir or ""))
        target = raw if os.path.isabs(raw) else os.path.join(base, raw)
        real = os.path.realpath(target)
        inside = (real == base) or real.startswith(base + os.sep)
        return real, inside
    except Exception:  # noqa: BLE001
        return "", False


def _execute(name: str, args: Any, workdir: str,
             budget_s: Any) -> Tuple[str, int]:
    """Run one tool call. Returns (result_string, exit_code). Never raises."""
    try:
        if not isinstance(args, dict):
            args = {}
        tool = str(name or "")
        if tool == "read_file":
            path = str(args.get("path") or "").strip()
            if not path:
                return "error: read_file requires path", 1
            try:
                with open(os.path.expanduser(path), "r", encoding="utf-8",
                          errors="replace") as fh:
                    content = fh.read()
            except OSError as exc:
                return "error: read_file: %s" % exc, 1
            return _truncate(content), 0

        if tool == "write_file":
            raw = str(args.get("path") or "").strip()
            content = args.get("content")
            content = "" if content is None else str(content)
            real, inside = _resolve_in_workdir(raw, workdir)
            if not raw or not inside:
                return ("error: write_file refused: path outside workdir: %s"
                        % raw), 1
            try:
                parent = os.path.dirname(real)
                if parent:
                    os.makedirs(parent, exist_ok=True)
                with open(real, "w", encoding="utf-8") as fh:
                    fh.write(content)
            except OSError as exc:
                return "error: write_file: %s" % exc, 1
            return "wrote %d chars to %s" % (len(content), real), 0

        if tool == "patch":
            raw = str(args.get("path") or "").strip()
            old = args.get("old_string")
            new = args.get("new_string")
            old_s = "" if old is None else str(old)
            new_s = "" if new is None else str(new)
            real, inside = _resolve_in_workdir(raw, workdir)
            if not raw or not inside:
                return ("error: patch refused: path outside workdir: %s"
                        % raw), 1
            if not old_s:
                return "error: patch requires a non-empty old_string", 1
            try:
                with open(real, "r", encoding="utf-8", errors="replace") as fh:
                    body = fh.read()
            except OSError as exc:
                return "error: patch: %s" % exc, 1
            if old_s not in body:
                return "error: patch: old_string not found in %s" % real, 1
            body = body.replace(old_s, new_s, 1)
            try:
                with open(real, "w", encoding="utf-8") as fh:
                    fh.write(body)
            except OSError as exc:
                return "error: patch: %s" % exc, 1
            return "patched %s" % real, 0

        if tool == "terminal":
            command = str(args.get("command") or "")
            if not command.strip():
                return "error: terminal requires command", 1
            try:
                budget = (TERMINAL_TIMEOUT_CAP_S if budget_s is None
                          else float(budget_s))
            except (TypeError, ValueError):
                budget = TERMINAL_TIMEOUT_CAP_S
            timeout = max(0.1, min(budget, TERMINAL_TIMEOUT_CAP_S))
            try:
                completed = subprocess.run(
                    command, shell=True, cwd=workdir, timeout=timeout,
                    capture_output=True, text=True,
                )
            except subprocess.TimeoutExpired as exc:
                partial = ""
                try:
                    partial = ((exc.stdout or "") if isinstance(exc.stdout, str)
                               else (exc.stdout or b"").decode("utf-8", "replace"))
                    partial += ((exc.stderr or "") if isinstance(exc.stderr, str)
                                else (exc.stderr or b"").decode("utf-8", "replace"))
                except Exception:  # noqa: BLE001
                    partial = ""
                return _truncate("error: TimeoutExpired after %.1fs: %s"
                                 % (timeout, partial)), 1
            except OSError as exc:
                return "error: terminal: %s" % exc, 1
            combined = (completed.stdout or "") + (completed.stderr or "")
            return _truncate(combined), int(completed.returncode)

        return "error: unknown tool %s" % (tool or "?"), 1
    except Exception as exc:  # noqa: BLE001 — the loop must survive any tool
        return "error: %s: %s" % (type(exc).__name__, exc), 1


def execute(name: str, args: Any, workdir: str, budget_s: Any) -> str:
    """Run one tool call; return the tool-result string. Never raises."""
    try:
        return _execute(name, args, workdir, budget_s)[0]
    except Exception as exc:  # noqa: BLE001
        return "error: %s: %s" % (type(exc).__name__, exc)


def _chat(messages: List[Dict[str, Any]], *, tools: Optional[List[Dict[str, Any]]] = None,
          session_id: str = "") -> Tuple[Dict[str, Any], str]:
    """The model client seam (patchable in tests; no network in tests)."""
    from hermes_router import router

    return router.chat(messages, tools=tools, session_id=session_id)


def _default_emit() -> Any:
    try:
        from hermes_router import pre_render as _pr

        return _pr._logger(None)
    except Exception:  # noqa: BLE001
        return None


def _emit(log: Any, event: str, **fields: Any) -> None:
    emit = log if callable(log) else _default_emit()
    if emit is None:
        return
    try:
        emit(event, **fields)
    except Exception:  # noqa: BLE001 — telemetry never breaks the loop
        pass


def run_loop(prompt: str, session_id: str, *, deadline_s: float,
             log: Any = None) -> Tuple[str, str, List[str]]:
    """Bounded tool loop over the unc chain.

    Returns (final_text, reason, artifacts_written). reason is one of
    `ok` / `steps` / `deadline` / `empty` / `exception:<type>`. `deadline_s`
    is the total time budget from now; the loop stops when it is spent.
    `artifacts_written` are the workdir paths written by write_file/patch, in
    order, deduped. Never raises.
    """
    sid = str(session_id or "")
    artifacts: List[str] = []
    try:
        cap = enabled()
        if cap <= 0:
            return "", "empty", artifacts
        try:
            budget = float(deadline_s)
        except (TypeError, ValueError):
            budget = 0.0
        start = time.monotonic()
        deadline = start + max(0.0, budget)

        def _remaining() -> float:
            return deadline - time.monotonic()

        tools = tool_schemas()
        messages: List[Dict[str, Any]] = [
            {"role": "user", "content": str(prompt or "")}]
        workdir = workdir_for(sid)
        steps = 0
        last_text = ""
        reason = "steps"

        def _done(text: str, why: str) -> Tuple[str, str, List[str]]:
            _emit(log, "unc_tools_done", steps=steps,
                  artifacts=len(artifacts), reason=why, chars=len(text),
                  session_id=sid)
            return text, why, artifacts

        while steps < cap:
            if _remaining() <= 0:
                reason = "deadline"
                break
            steps += 1
            try:
                msg, chat_reason = _chat(messages, tools=tools, session_id=sid)
            except Exception as exc:  # noqa: BLE001 — client must not escape
                return _done(last_text, "exception:" + type(exc).__name__)
            if not isinstance(msg, dict) or not msg:
                cr = str(chat_reason or "")
                reason = cr if cr.startswith("exception:") else "empty"
                break
            content = msg.get("content")
            content_s = "" if content is None else str(content)
            tool_calls = msg.get("tool_calls")
            if not (isinstance(tool_calls, list) and tool_calls):
                if content_s.strip():
                    last_text = content_s
                    return _done(content_s, "ok")
                reason = "empty"
                break
            last_text = content_s
            messages.append({"role": "assistant", "content": content,
                             "tool_calls": tool_calls})
            hit_deadline = False
            for call in tool_calls:
                if _remaining() <= 0:
                    hit_deadline = True
                    break
                if not isinstance(call, dict):
                    continue
                cid = str(call.get("id") or "")
                fn = call.get("function")
                fn = fn if isinstance(fn, dict) else {}
                name = str(fn.get("name") or "")
                raw_args = fn.get("arguments")
                arg_error = ""
                if isinstance(raw_args, dict):
                    args = raw_args
                elif isinstance(raw_args, str) and raw_args.strip():
                    try:
                        parsed = json.loads(raw_args)
                        args = parsed if isinstance(parsed, dict) else {}
                    except Exception as exc:  # noqa: BLE001
                        args = {}
                        arg_error = "error: invalid tool arguments: %s" % exc
                else:
                    args = {}
                t0 = time.monotonic()
                if arg_error:
                    result, exit_code = arg_error, 1
                else:
                    try:
                        result, exit_code = _execute(name, args, workdir,
                                                     _remaining())
                    except Exception as exc:  # noqa: BLE001
                        result = "error: %s: %s" % (type(exc).__name__, exc)
                        exit_code = 1
                try:
                    latency_ms = int((time.monotonic() - t0) * 1000)
                except Exception:  # noqa: BLE001
                    latency_ms = 0
                if name in ("write_file", "patch") and exit_code == 0:
                    real, inside = _resolve_in_workdir(args.get("path"), workdir)
                    if inside and real and real not in artifacts:
                        artifacts.append(real)
                try:
                    args_chars = len(json.dumps(args, default=str))
                except Exception:  # noqa: BLE001
                    args_chars = 0
                _emit(log, "unc_tools_step", step=steps,
                      tool=(name or "?"), args_chars=args_chars,
                      exit=int(exit_code), out_chars=len(str(result)),
                      latency_ms=latency_ms, session_id=sid)
                messages.append({"role": "tool", "tool_call_id": cid,
                                 "content": result})
            if hit_deadline:
                reason = "deadline"
                break
            if steps >= cap:
                reason = "steps"
                break
        if len(last_text.strip()) < SHORT_TEXT_MIN and _remaining() > CLOSE_MIN_S:
            messages.append({"role": "user", "content": close_prompt()})
            closed = ""
            try:
                reply, _close_reason = _chat(messages, tools=None, session_id=sid)
            except Exception:  # noqa: BLE001 — closing call never escapes
                reply = None
            if isinstance(reply, dict):
                content = reply.get("content")
                if isinstance(content, str) and content.strip():
                    closed = content
            if closed:
                _emit(log, "unc_tools_closed", chars=len(closed), session_id=sid)
                last_text = closed
                reason = "ok"
            else:
                _emit(log, "unc_tools_closed", chars=0, session_id=sid)
        return _done(last_text, reason)
    except Exception as exc:  # noqa: BLE001 — run_loop never raises
        try:
            _emit(log, "unc_tools_done", steps=0, artifacts=len(artifacts),
                  reason="exception:" + type(exc).__name__, chars=0,
                  session_id=sid)
        except Exception:  # noqa: BLE001
            pass
        return "", "exception:" + type(exc).__name__, artifacts
