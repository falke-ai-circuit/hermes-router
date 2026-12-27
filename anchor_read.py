"""anchor_read — the frontier consult's bounded READ-ONLY tool surface (M02C).

The anchor consult used to be single-shot with the host's tool schemas
stripped: asked to look at a board or a repo file it answered "I cannot see
the boards", because the frame told it so twice and the payload carried no
schemas (M02C-01 design §1). This module is the ONE closed tool set the consult
may call instead of the flash lane's opaque schemas (which would hand a
consultant a shell).

Contract
--------
* Closed set of THREE tools — ``read_file``, ``grep``, ``list_dir``. No shell,
  no write, no network, no glob (design §4.1). Every extra tool is another
  refusal surface and another schema in the prompt.
* Spatial limit: a path must live under one of the configured
  ``anchor_chain.consult_tools_roots`` (default: the four roots in
  ``DEFAULT_ROOTS``). A literal directory list, never a glob; ``..`` and
  symlinks are resolved with ``os.path.realpath`` and re-checked.
* The DENY list is checked FIRST, on the requested AND the resolved path
  (design §4.3): ``/opt/data/profiles`` holds every profile's config.yaml
  (API keys) and memories/, so an allowlist alone would be a secret-disclosure
  surface. Deny beats allow.
* Refusals are tool RESULTS, never exceptions (design §4.4): one compact JSON
  object ``{"error":"path_not_allowed"}`` etc. An out-of-bounds path never says
  "does not exist" — no existence oracle. The consult always completes.
* Oversize => TRUNCATE with an explicit marker (the model can re-read a slice);
  out-of-bounds => REFUSE; out-of-budget => the caller stops offering tools.

Caller supplies nothing: the knobs are read through the plugin's single config
accessor (``config_access.sub_block("anchor_chain")``), so
``tests/config/test_m25_02_no_undeclared_key_reads`` stays satisfied by the six
declared keys in ``core/schema.py``.
"""
from __future__ import annotations

import fnmatch
import json
import os
import time
from typing import Any, Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

#: Default allowed roots (design §4.2). Literal directory paths only.
DEFAULT_ROOTS: List[str] = [
    "/opt/data/tmp/router",             # unit artefacts + boards booked here
    "/opt/data/projects",               # project docs, .workflow/, RECONCILIATION
    "/opt/data/plugins/hermes_router",  # the repo under design
    "/opt/data/profiles",               # wf_router STATE/LANES/LEDGER (deny list trims secrets)
]

#: Knob defaults — must equal the core/schema.py rows (design §5).
DEFAULT_ENABLED = False
DEFAULT_MAX_ROUNDS = 3
DEFAULT_MAX_BYTES_PER_CALL = 16384
DEFAULT_DEADLINE_S = 180
DEFAULT_MAX_USD = 0.25

#: Clamps (design §5).
MAX_ROUNDS_CLAMP = (0, 6)
MAX_BYTES_CLAMP = (1024, 65536)
DEADLINE_CLAMP = (30, 600)
MAX_USD_CLAMP = (0.0, 5.0)

#: Per-tool-call wall clock (design §6) — a constant, not a knob.
TOOL_EXEC_TIMEOUT_S = 10

#: Hard caps inside the tools (design §4.1).
GREP_MAX_MATCHES = 40
GREP_LINE_CHARS = 400
LIST_DIR_MAX_ENTRIES = 200
READ_DEFAULT_LIMIT = 200
NUL_PROBE_BYTES = 4096

#: DENY list (design §4.3) — checked on the requested AND the resolved path.
DENY_BASENAME_PATTERNS: Tuple[str, ...] = (
    "config.yaml", "config.yml", ".env", ".env.*", "*.key", "*.pem", "*.p12",
    "id_rsa*", "*secret*", "*credential*", "*token*", "hermes-router-*.json",
)
DENY_SEGMENTS = frozenset({
    "memories", "sessions", ".ssh", ".git", "secrets", "node_modules",
    "__pycache__", "cache",
})

#: The three schemas the consult is offered (design §4.1). Closed set.
TOOL_SCHEMAS: List[Dict[str, Any]] = [
    {"type": "function", "function": {
        "name": "read_file",
        "description": ("Read lines from a file under the allowed roots. "
                        "Returns text; a cut result ends with a "
                        "[truncated: N of M bytes ...] line — re-read with "
                        "offset/limit or grep."),
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string", "description": "absolute file path"},
            "offset": {"type": "integer",
                       "description": "1-based first line (default 1)"},
            "limit": {"type": "integer",
                      "description": "max lines to read (default 200)"},
        }, "required": ["path"]}}},
    {"type": "function", "function": {
        "name": "grep",
        "description": ("Literal substring search (no regex) in a file or "
                        "directory under the allowed roots. Returns lines "
                        "'path:lineno: text'."),
        "parameters": {"type": "object", "properties": {
            "pattern": {"type": "string", "description": "literal substring"},
            "path": {"type": "string", "description": "file or directory path"},
            "max_matches": {"type": "integer",
                            "description": "1-40 matches (default 40)"},
        }, "required": ["pattern", "path"]}}},
    {"type": "function", "function": {
        "name": "list_dir",
        "description": ("List a directory under the allowed roots: names and "
                        "sizes, at most 200 entries."),
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string", "description": "directory path"},
        }, "required": ["path"]}}},
]

TOOL_NAMES: Tuple[str, ...] = ("read_file", "grep", "list_dir")


# ---------------------------------------------------------------------------
# Config accessors — one accessor, never a raw file read (design §5.6)
# ---------------------------------------------------------------------------

def _anchor_block() -> Dict[str, Any]:
    """Raw anchor_chain config block. {} on any failure. Never raises."""
    try:
        from . import config_access

        block = config_access.sub_block("anchor_chain")
        return block if isinstance(block, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def _clamp_int(raw: Any, default: int, lo: int, hi: int) -> int:
    try:
        v = int(raw)
    except Exception:  # noqa: BLE001
        return default
    return max(lo, min(hi, v))


def _clamp_float(raw: Any, default: float, lo: float, hi: float) -> float:
    try:
        v = float(raw)
    except Exception:  # noqa: BLE001
        return default
    return max(lo, min(hi, v))


def max_rounds() -> int:
    """anchor_chain.consult_tools_max_rounds (default 3, clamp 0-6)."""
    return _clamp_int(_anchor_block().get("consult_tools_max_rounds"),
                      DEFAULT_MAX_ROUNDS, *MAX_ROUNDS_CLAMP)


def enabled() -> bool:
    """anchor_chain.consult_tools_enabled (default False) — THE OFF-SWITCH.

    False (or max_rounds == 0) leaves the consult payload byte-identical to
    the single-shot shape every existing caller sends.
    """
    try:
        raw = _anchor_block().get("consult_tools_enabled", DEFAULT_ENABLED)
        on = raw if isinstance(raw, bool) else str(raw).strip().lower() in (
            "true", "1", "on", "yes")
        return bool(on) and max_rounds() > 0
    except Exception:  # noqa: BLE001
        return False


def roots() -> List[str]:
    """Allowed roots: absolute existing directories only (design §4.2).

    Non-list / empty => DEFAULT_ROOTS. Each entry that is not an absolute
    existing directory is ignored; all ignored => DEFAULT_ROOTS.
    """
    try:
        raw = _anchor_block().get("consult_tools_roots")
        out: List[str] = []
        if isinstance(raw, (list, tuple)):
            for entry in raw:
                if not isinstance(entry, str) or not entry.strip():
                    continue
                p = entry.strip()
                if not os.path.isabs(p) or ".." in p.split("/"):
                    continue
                try:
                    if not os.path.isdir(p):
                        continue
                except OSError:
                    continue
                out.append(os.path.normpath(p))
        return out or list(DEFAULT_ROOTS)
    except Exception:  # noqa: BLE001
        return list(DEFAULT_ROOTS)


def max_bytes_per_call() -> int:
    """anchor_chain.consult_tools_max_bytes_per_call (default 16384)."""
    return _clamp_int(_anchor_block().get("consult_tools_max_bytes_per_call"),
                      DEFAULT_MAX_BYTES_PER_CALL, *MAX_BYTES_CLAMP)


def deadline_s() -> int:
    """anchor_chain.consult_tools_deadline_s (default 180, clamp 30-600)."""
    return _clamp_int(_anchor_block().get("consult_tools_deadline_s"),
                      DEFAULT_DEADLINE_S, *DEADLINE_CLAMP)


def max_usd() -> float:
    """anchor_chain.consult_tools_max_usd (default 0.25; 0.0 = no ceiling)."""
    return _clamp_float(_anchor_block().get("consult_tools_max_usd"),
                        DEFAULT_MAX_USD, *MAX_USD_CLAMP)


# ---------------------------------------------------------------------------
# Refusal contract — one compact JSON object, never an exception (§4.4)
# ---------------------------------------------------------------------------

def _json(obj: Dict[str, Any]) -> str:
    return json.dumps(obj, separators=(",", ":"), sort_keys=True)


def _refuse(code: str, detail: Optional[str] = None) -> str:
    o: Dict[str, Any] = {"error": code}
    if detail:
        o["detail"] = str(detail)[:160]
    return _json(o)


def error_code(result: str) -> str:
    """The error code of a tool result ("" when the result is not an error)."""
    try:
        if isinstance(result, str) and result.startswith("{") and \
                '"error"' in result[:200]:
            o = json.loads(result)
            if isinstance(o, dict) and o.get("error"):
                return str(o.get("error"))
    except Exception:  # noqa: BLE001
        pass
    return ""


# ---------------------------------------------------------------------------
# Allowlist + deny list (§4.2, §4.3)
# ---------------------------------------------------------------------------

def _basename_denied(path: str) -> bool:
    try:
        base = os.path.basename(path.rstrip("/")).lower()
    except Exception:  # noqa: BLE001
        return True
    for pat in DENY_BASENAME_PATTERNS:
        if fnmatch.fnmatch(base, pat.lower()):
            return True
    return False


def _segment_denied(path: str) -> bool:
    try:
        segs = [s for s in str(path).split("/") if s]
    except Exception:  # noqa: BLE001
        return True
    return any(s.lower() in DENY_SEGMENTS for s in segs)


def _denied(path: str) -> bool:
    return _basename_denied(path) or _segment_denied(path)


def _under_roots(path: str, root_list: List[str]) -> bool:
    try:
        target = os.path.normpath(str(path))
        for r in root_list:
            rr = os.path.normpath(str(r)).rstrip("/") or "/"
            if target == rr or target.startswith(rr + "/"):
                return True
    except Exception:  # noqa: BLE001
        return False
    return False


def _check_path(path: Any, root_list: List[str]
                ) -> Tuple[Optional[str], str]:
    """(error_code, resolved_path). Deny FIRST on requested AND resolved paths.

    Returns ("path_not_allowed", "") for anything outside the allowlist, deny-
    matched, relative, or escaping through a symlink — no existence oracle.
    """
    if not isinstance(path, str) or not path.strip():
        return "bad_args", ""
    raw = path.strip()
    if "\x00" in raw or not os.path.isabs(raw):
        return "path_not_allowed", ""
    if ".." in raw.split("/"):
        return "path_not_allowed", ""
    if _denied(raw):
        return "path_not_allowed", ""
    if not _under_roots(raw, root_list):
        return "path_not_allowed", ""
    try:
        real = os.path.realpath(raw)
    except Exception:  # noqa: BLE001
        return "path_not_allowed", ""
    if _denied(real) or not _under_roots(real, root_list):
        return "path_not_allowed", ""
    return None, real


def _binary(path: str, deadline: float) -> bool:
    """True when the first 4 KB carry a NUL byte (no binary smuggling)."""
    try:
        with open(path, "rb") as fh:
            head = fh.read(NUL_PROBE_BYTES)
        return b"\x00" in head
    except Exception:  # noqa: BLE001
        raise


# ---------------------------------------------------------------------------
# The three tools
# ---------------------------------------------------------------------------

def _clip(text: str, cap: int) -> str:
    """Clip to `cap` BYTES (utf-8), keeping the decode valid."""
    b = text.encode("utf-8", "replace")
    if len(b) <= cap:
        return text
    return b[:cap].decode("utf-8", "ignore")


def _read_file(real: str, args: Dict[str, Any], cap: int,
               deadline: float) -> str:
    if not os.path.exists(real):
        return _refuse("not_found")
    if os.path.isdir(real):
        return _refuse("is_directory")
    try:
        if _binary(real, deadline):
            return _refuse("not_text")
    except OSError as exc:
        return _refuse("tool_error", "%s: %s" % (type(exc).__name__, exc))
    try:
        offset = int(args.get("offset") or 1)
        limit = int(args.get("limit") or READ_DEFAULT_LIMIT)
    except Exception:  # noqa: BLE001
        return _refuse("bad_args", "offset/limit must be integers")
    offset = max(1, offset)
    limit = max(1, limit)
    total_bytes = os.path.getsize(real)
    out: List[str] = []
    used = 0
    with open(real, "r", encoding="utf-8", errors="replace") as fh:
        lineno = 0
        for line in fh:
            lineno += 1
            if lineno < offset:
                continue
            if lineno >= offset + limit:
                break
            if time.monotonic() > deadline:
                return _refuse("timeout")
            b = line.encode("utf-8", "replace")
            if used + len(b) > cap:
                room = cap - used
                if room > 0:
                    out.append(b[:room].decode("utf-8", "ignore"))
                    used += room
                break
            out.append(line)
            used += len(b)
    body = "".join(out)
    if used >= cap:
        body = _clip(body, cap) + "\n[truncated: %d of %d bytes — use offset/limit or grep]" % (
            cap, total_bytes)
    return body


def _iter_files(real: str, deadline: float):
    """Yield candidate files under an allowed directory, bounded."""
    if os.path.isfile(real):
        yield real
        return
    for dirpath, dirnames, filenames in os.walk(real):
        if time.monotonic() > deadline:
            return
        dirnames[:] = [d for d in dirnames
                       if d.lower() not in DENY_SEGMENTS]
        for fn in filenames:
            if time.monotonic() > deadline:
                return
            p = os.path.join(dirpath, fn)
            if _denied(p):
                continue
            yield p


def _grep(real: str, args: Dict[str, Any], cap: int,
          deadline: float, root_list: List[str]) -> str:
    pattern = args.get("pattern")
    if not isinstance(pattern, str) or not pattern:
        return _refuse("bad_args", "pattern required")
    try:
        want = int(args.get("max_matches") or GREP_MAX_MATCHES)
    except Exception:  # noqa: BLE001
        want = GREP_MAX_MATCHES
    want = max(1, min(GREP_MAX_MATCHES, want))
    if not os.path.exists(real):
        return _refuse("not_found")
    if os.path.isdir(real) and not _under_roots(real, root_list):
        return _refuse("path_not_allowed")
    lines: List[str] = []
    used = 0
    more = 0
    for path in _iter_files(real, deadline):
        if time.monotonic() > deadline:
            return _refuse("timeout")
        try:
            if _binary(path, deadline):
                continue
            with open(path, "r", encoding="utf-8", errors="replace") as fh:
                for lineno, line in enumerate(fh, 1):
                    if time.monotonic() > deadline:
                        return _refuse("timeout")
                    if pattern not in line:
                        continue
                    if len(lines) >= want:
                        more += 1
                        continue
                    row = "%s:%d: %s" % (path, lineno,
                                         line.rstrip("\n")[:GREP_LINE_CHARS])
                    b = len(row.encode("utf-8", "replace")) + 1
                    if used + b > cap:
                        more += 1
                        continue
                    lines.append(row)
                    used += b
        except (OSError, UnicodeError):
            continue
    if more:
        lines.append("[+%d more]" % more)
    return "\n".join(lines)


def _list_dir(real: str, cap: int, deadline: float) -> str:
    if not os.path.exists(real):
        return _refuse("not_found")
    if not os.path.isdir(real):
        return _refuse("not_a_directory")
    try:
        names = sorted(os.listdir(real))[:LIST_DIR_MAX_ENTRIES]
        total = len(os.listdir(real))
    except OSError as exc:
        return _refuse("tool_error", "%s: %s" % (type(exc).__name__, exc))
    rows: List[str] = []
    used = 0
    for name in names:
        if time.monotonic() > deadline:
            return _refuse("timeout")
        p = os.path.join(real, name)
        try:
            if os.path.isdir(p):
                rows.append("d        %s/" % name)
                continue
            size = os.path.getsize(p)
        except OSError:
            continue
        row = "%10d %s" % (size, name)
        if used + len(row) + 1 > cap:
            rows.append("[+%d more]" % (len(names) - len(rows)))
            break
        rows.append(row)
        used += len(row) + 1
    if total > len(names):
        rows.append("[+%d more]" % (total - len(names)))
    return "\n".join(rows)


# ---------------------------------------------------------------------------
# Dispatch
# ---------------------------------------------------------------------------

def run_tool(name: Any, args: Any, *, root_list: Optional[List[str]] = None,
             cap: Optional[int] = None) -> str:
    """Execute ONE tool call and return its result STRING. Never raises.

    `name` outside the closed set => {"error":"unknown_tool"}. Any refusal is
    a result, not an exception; any escape is refused without revealing
    existence. `root_list`/`cap` default to the configured knobs.
    """
    try:
        if not isinstance(name, str) or name not in TOOL_NAMES:
            return _refuse("unknown_tool")
        if not isinstance(args, dict):
            return _refuse("bad_args", "args must be an object")
        roots_ = list(root_list) if root_list is not None else roots()
        cap_ = int(cap) if cap is not None else max_bytes_per_call()
        deadline = time.monotonic() + float(TOOL_EXEC_TIMEOUT_S)
        path = args.get("path")
        if name == "read_file":
            if path is None:
                return _refuse("bad_args", "path required")
        elif name == "grep":
            if path is None:
                return _refuse("bad_args", "path required")
        elif name == "list_dir":
            if path is None:
                return _refuse("bad_args", "path required")
        err, real = _check_path(path, roots_)
        if err:
            return _refuse(err, None if err == "path_not_allowed" else
                           "path must be an absolute path string")
        if name == "read_file":
            return _read_file(real, args, cap_, deadline)
        if name == "grep":
            return _grep(real, args, cap_, deadline, roots_)
        return _list_dir(real, cap_, deadline)
    except Exception as exc:  # noqa: BLE001 — a refusal is a result, never a raise
        return _refuse("tool_error",
                       "%s: %s" % (type(exc).__name__, str(exc)[:160]))


def next_round_payload(payload: Dict[str, Any], assistant_msg: Dict[str, Any],
                       tool_msgs: List[Dict[str, Any]], *,
                       max_tokens: Optional[int] = None,
                       attach_tools: bool = True) -> Dict[str, Any]:
    """Build the NEXT round's payload from the opening one.

    Tool rounds never re-enter ``sanitize_consult_payload`` (it deletes every
    ``tool`` role — design D3), so the messages are appended verbatim here.
    ``attach_tools=False`` is the tools-off answer call.
    """
    out = dict(payload or {})
    msgs = list(out.get("messages") or [])
    if assistant_msg:
        msgs.append(assistant_msg)
    msgs.extend(tool_msgs or [])
    out["messages"] = msgs
    if attach_tools:
        out["tools"] = TOOL_SCHEMAS
        out["tool_choice"] = "auto"
    else:
        out.pop("tools", None)
        out.pop("tool_choice", None)
    out.pop("parallel_tool_calls", None)
    if max_tokens is not None:
        out["max_tokens"] = int(max_tokens)
    return out
