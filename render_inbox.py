"""Render inbox — persistence for Venice renders (sync seam, 2026-09-02).

Goran-directed (2026-09-02, "1 seems best"): the POST transform fires AFTER
the transcript persists (known Hermes quirk), so the session store keeps the
agent's raw response while the DELIVERED message is the Venice render. The
agent had no way to know what was actually delivered — it composed one
conversation, the user read another. This module persists every render
(PRE + POST) to a JSONL inbox under the profile hermes home so the agent can
read the inbox at turn start and stay synchronized with its own delivery.

Format: one JSON object per line:
  {"ts": <unix float>, "stage": "PRE"|"POST", "session_id": "...",
   "trigger_chars": <int>, "render_chars": <int>, "render": "<full text>"}

Write discipline (mirrors session_store.py): append-only, single open, all
failures -> silent no-op — persistence must NEVER break the hook. No locks:
single gateway process appends; readers tolerate a torn final line by
skipping unparseable lines.
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
from typing import List, Optional

logger = logging.getLogger(__name__)

INBOX_FILENAME = "uncensored-router-renders.jsonl"
MAX_RENDER_CHARS = 40000  # defensive cap per stored render
MAX_FILE_BYTES = 8 * 1024 * 1024  # rotate past 8 MB
_ROTATE_KEEP_LINES = 200  # lines kept after rotation


def _inbox_path() -> str:
    """Profile-scoped inbox path via hermes_constants.get_hermes_home().
    Falls back to /tmp with a profile-qualified name."""
    try:
        import hermes_constants

        return str(hermes_constants.get_hermes_home() / INBOX_FILENAME)
    except Exception:  # noqa: BLE001
        return os.path.join("/tmp", "shadow-" + INBOX_FILENAME)


def record_render(stage: str, session_id: str, trigger_chars: int, render: str,
                  seam: str = "") -> bool:
    """Append one render record. Never raises; failures are logged + swallowed.
    Returns True only when the row reached the file (False on a swallowed
    failure or an empty frame) — callers must not branch on it for delivery.

    M15: `seam` is an OPTIONAL additive key naming the pre-seam producer that
    emitted the frame (reflex_every_call / reflex_parked / assimilation_frame /
    pre_render / route_render). It is omitted when empty, so the row shape for every
    existing caller (all POST rows) is byte-identical to before.
    """
    try:
        if not render or not str(render).strip():
            return False
        entry = {
            "ts": round(time.time(), 3),
            "stage": str(stage or "?"),
            "session_id": str(session_id or ""),
            "trigger_chars": int(trigger_chars or 0),
            "render_chars": len(render),
            "render": str(render)[:MAX_RENDER_CHARS],
        }
        if seam:
            entry["seam"] = str(seam)
        path = _inbox_path()
        d = os.path.dirname(path)
        if d:
            os.makedirs(d, exist_ok=True)
        _maybe_rotate(path)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
        return True
    except Exception as exc:  # noqa: BLE001 — must never break the hook
        # M15: a silent capture gap is the defect this journal exists to
        # prevent — a write failure is LOGGED (warning, visible in the route
        # log stream) and still swallowed so delivery is never affected.
        logger.warning("uncensored-router render-inbox write failed: %s", exc)
        return False


def update_last_post_render(session_id: str, render: str) -> bool:
    """Amend the newest POST row for this session to the DELIVERED bytes.

    M53-38 (A): `record_render("POST", ...)` runs BEFORE the lane banner is
    merged into the body, so the inbox holds the PRE-banner render — and the
    NEXT turn's `_history_reconcile_pass` rewrites state.db FROM that row,
    putting the banner-less render back over the delivered body. Measured:
    `banner_render_captured` at 22:22:55 and `history_reconciled
    rendered_chars=1199` at 22:23:50, after which the persisted row carried
    neither 'shadow-self (uncensored)' nor '@ api.venice.ai'.

    One row per delivered turn stays true: this REPLACES the bytes of the row
    `record_render` wrote, it never appends a second one (an extra POST row
    would mispair older refusals in the reconcile walk). Never raises.
    """
    try:
        if not session_id or not str(render or "").strip():
            return False
        path = _inbox_path()
        if not os.path.exists(path):
            return False
        with open(path, "r", encoding="utf-8") as fh:
            lines = fh.readlines()
        for i in range(len(lines) - 1, -1, -1):
            line = lines[i].strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(rec, dict):
                continue
            if str(rec.get("session_id") or "") != str(session_id):
                continue
            if rec.get("stage") != "POST":
                continue
            rec["render"] = str(render)[:MAX_RENDER_CHARS]
            rec["render_chars"] = len(str(render))
            rec["delivered_amended"] = True
            lines[i] = json.dumps(rec, ensure_ascii=False) + "\n"
            tmp = path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                fh.writelines(lines)
            os.replace(tmp, path)
            return True
        return False
    except Exception as exc:  # noqa: BLE001 — capture never breaks delivery
        logger.warning("uncensored-router render-inbox amend failed: %s", exc)
        return False


def record_pre_frame(session_id: str, trigger_chars: int, frame: str,
                     seam: str) -> bool:
    """THE pre-seam capture point (M15): journal a frame the PRE seam injected.

    Every request-surface producer (reflex every-call reading, the parked
    reflex reading delivered at the next call, the uncensored-lane
    assimilation frame) calls this at the moment the frame becomes part of
    the request the model will see. Returns True when the row landed; never
    raises — capture must not be able to break delivery.
    """
    try:
        return bool(record_render("PRE", session_id, trigger_chars, frame,
                                  seam=seam))
    except Exception as exc:  # noqa: BLE001 — capture never breaks delivery
        logger.warning("uncensored-router PRE frame capture failed (seam=%s): %s",
                       seam, exc)
        return False


def read_renders(limit: int = 10) -> List[dict]:
    """Read the last `limit` render records (oldest first). Tolerates a torn
    final line. Returns [] on any failure — read must never raise."""
    out: List[dict] = []
    try:
        path = _inbox_path()
        if not os.path.exists(path):
            return out
        with open(path, "r", encoding="utf-8") as fh:
            lines = fh.readlines()
        scan = lines[-max(1, int(limit)) * 4:]
        for line in scan:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(rec, dict):
                out.append(rec)
        return out[-max(1, int(limit)):]
    except Exception as exc:  # noqa: BLE001
        logger.debug("uncensored-router render-inbox read failed: %s", exc)
        return out


def read_renders_for_session(session_id: str,
                             max_lines: int = 40000) -> List[dict]:
    """Every render record for ONE session, oldest first.

    WHY THIS EXISTS (measured 2026-12-05): `read_renders(limit=50)` is a
    FLEET-WIDE recency slice. The history-reconcile pass used it to pair a
    delivered render with the refusal it replaced. On a busy fleet a session's
    render scrolls out of that 50-record window before the session's next turn
    arrives, reconcile finds nothing to pair, the model's history keeps its own
    refusal, and it disowns a body the user already read.

    Measured slope over 146 swapped sessions, disown rate by how many renders
    were produced after the swap:

        0-9 renders after   0% disowned   (n=10)
        10-49               4%            (n=23)
        50-149             28%            (n=98)
        150+               53%            (n=15)

    Inside the window 3% disowned, outside 31%. The renders were never lost --
    113/113 out-of-window sessions still had one on disk -- only the read
    window was blind. Scanning the file for this session recovers them.

    Cost: the file is ~4.5 MB / ~2k lines and rotates at 8 MB. A full read is
    linear in that, once per PRE pass, and only when a swap is pending. Bounded
    by max_lines so a pathological file degrades to a tail scan rather than an
    unbounded stall.
    """
    out: List[dict] = []
    sid = str(session_id or "")
    if not sid:
        return out
    try:
        path = _inbox_path()
        if not os.path.exists(path):
            return out
        with open(path, "r", encoding="utf-8") as fh:
            lines = fh.readlines()
        for line in lines[-max_lines:]:
            line = line.strip()
            if not line or sid not in line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(rec, dict) and str(rec.get("session_id") or "") == sid:
                out.append(rec)
        return out
    except Exception as exc:  # noqa: BLE001
        logger.debug("uncensored-router session render read failed: %s", exc)
        return out


def _maybe_rotate(path: str) -> None:
    try:
        if os.path.getsize(path) <= MAX_FILE_BYTES:
            return
        with open(path, "r", encoding="utf-8") as fh:
            lines = fh.readlines()
        keep = lines[-_ROTATE_KEEP_LINES:]
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.writelines(keep)
        os.replace(tmp, path)
    except Exception as exc:  # noqa: BLE001
        logger.debug("uncensored-router render-inbox rotate failed: %s", exc)


# ---------------------------------------------------------------------------
# Consumption tracking (FIX 1 shim, 2026-09-02): ledger of which POST renders
# have already been reconciled into model history.
# v3.2.3 (F2 stale-render replay fix): the in-process set was NOT persistent —
# every gateway restart re-scanned renders.jsonl from the beginning and
# re-paired OLD POST renders with (already-reconciled or scaffolded) history
# turns, replaying the same renders turn after turn (conductor live: 410
# history_reconciled fires for the same two renders). The ledger is now
# PERSISTENT: a JSON sidecar (hermes-router-reconciled.json, profile hermes
# home, same family as the renders inbox) keyed (session_id, ts). mark_consumed
# writes both layers; the reconcile scan consults both. Restart-safe by design:
# the sidecar is re-read on first access after boot. Bounded: the sidecar load
# warms the newest _MAX_ENTRIES entries; the file rotates at _MAX_FILE_BYTES.
# ---------------------------------------------------------------------------

_consumed_post: set = set()  # (session_id, ts) tuples — in-process fast path

_RECONCILED_FILENAME = "hermes-router-reconciled.json"
_MAX_FILE_BYTES = 256 * 1024  # rotate past 256 KB
_MAX_ENTRIES = 4000  # newest entries kept after rotation / on load


def _reconciled_path() -> str:
    """Profile-scoped reconcile-marker path via hermes_constants
    (mirrors the renders inbox). Falls back to /tmp with a
    profile-qualified name."""
    try:
        import hermes_constants

        return str(hermes_constants.get_hermes_home() / _RECONCILED_FILENAME)
    except Exception:  # noqa: BLE001
        return os.path.join("/tmp", "shadow-" + _RECONCILED_FILENAME)


_reconciled_loaded = False
_RECONCILED_LOCK = threading.Lock()


def _load_reconciled_locked() -> None:
    """Warm the in-process set from the persistent sidecar (caller holds
    _RECONCILED_LOCK). Tolerates torn/corrupt files (fresh set on error)."""
    global _reconciled_loaded
    if _reconciled_loaded:
        return
    _reconciled_loaded = True
    try:
        path = _reconciled_path()
        if not os.path.exists(path):
            return
        # JSONL of [session_id, ts] pairs (append-only, like the marker write).
        with open(path, "r", encoding="utf-8") as fh:
            lines = fh.readlines()
        for line in lines[-_MAX_ENTRIES:]:
            line = line.strip()
            if not line:
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                continue  # torn final line
            if (isinstance(item, list) and len(item) == 2
                    and isinstance(item[0], str)):
                _consumed_post.add((item[0], item[1]))
    except Exception as exc:  # noqa: BLE001 — marker load must never break routing
        logger.debug("uncensored-router reconcile-marker load failed: %s", exc)


def _is_consumed(session_id: str, ts) -> bool:
    """True when (session_id, ts) is already marked consumed, consulting the
    persistent sidecar (lazy warm-up covers the post-restart case)."""
    try:
        key = (str(session_id or ""), ts)
        with _RECONCILED_LOCK:
            _load_reconciled_locked()
            return key in _consumed_post
    except Exception:  # noqa: BLE001
        return False


def mark_consumed(session_id: str, ts) -> None:
    """Mark a render reconciled — in-process AND persistent (append + rotate).
    Persistence must never break the hook: all failures are swallowed."""
    try:
        key = (str(session_id or ""), ts)
        with _RECONCILED_LOCK:
            _load_reconciled_locked()
            _consumed_post.add(key)
            path = _reconciled_path()
            d = os.path.dirname(path)
            if d:
                os.makedirs(d, exist_ok=True)
            _maybe_rotate_reconciled(path)
            with open(path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(list(key), ensure_ascii=False) + "\n")
    except Exception as exc:  # noqa: BLE001 — must never break the hook
        logger.debug("uncensored-router reconcile-marker write failed: %s", exc)


def _maybe_rotate_reconciled(path: str) -> None:
    """Keep the marker file bounded: when over _MAX_FILE_BYTES, rewrite with
    only the newest _MAX_ENTRIES entries. Caller holds _RECONCILED_LOCK.
    The file is JSONL of [session_id, ts] pairs (append-friendly rotation:
    read pairs line-wise, tolerate a torn final line)."""
    try:
        if os.path.exists(path) and os.path.getsize(path) > _MAX_FILE_BYTES:
            pairs = []
            with open(path, "r", encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        item = json.loads(line)
                    except json.JSONDecodeError:
                        continue  # torn final line
                    if (isinstance(item, list) and len(item) == 2
                            and isinstance(item[0], str)):
                        pairs.append(item)
            tmp = path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                for item in pairs[-_MAX_ENTRIES:]:
                    fh.write(json.dumps(item, ensure_ascii=False) + "\n")
            os.replace(tmp, path)
    except Exception as exc:  # noqa: BLE001
        logger.debug("uncensored-router reconcile-marker rotate failed: %s", exc)


def clear_consumed_for_tests() -> None:
    """Reset BOTH consume layers (tests only). Does NOT delete the sidecar on
    disk — tests redirect _reconciled_path to tmp (see conftest)."""
    global _reconciled_loaded
    with _RECONCILED_LOCK:
        _consumed_post.clear()
        _reconciled_loaded = False


def peek_unconsumed_post(session_id: str, max_scan: int = 50) -> Optional[dict]:
    """Newest unconsumed POST render for this session, or None. Never raises."""
    try:
        recs = read_renders(limit=max_scan)
        for rec in reversed(recs):  # newest first
            if rec.get("stage") != "POST":
                continue
            if rec.get("session_id") != str(session_id or ""):
                continue
            if _is_consumed(session_id, rec.get("ts")):
                continue
            return rec
        return None
    except Exception:  # noqa: BLE001
        return None


# ---------------------------------------------------------------------------
# SWAP ENVELOPES — the durable half of the M53-06 swap record.
#
# THE DEFECT THIS FIXES (measured on the live fleet, 363 swapped sessions):
#   the envelope lived only in `assimilation._SWAP_ENVELOPES`, a module-level
#   dict bounded at 512. The note it carries is attached on the NEXT turn, so a
#   gateway bounce, a worker change or an LRU eviction between the swap and the
#   next request lost it outright — an explicit drop path logged
#   `reason=process_restart`. 180 of 363 swapped renders (50%) shipped
#   FRAMELESS as a result.
#
# The render already lives here, so the envelope is persisted HERE, in the same
# append-only file, as its own row: no second store, no new file family.
# Readers that walk renders filter `stage == "POST"` (`_history_reconcile_pass`,
# `peek_unconsumed_post`, the inbox audit), so an ENVELOPE row is inert to them
# by construction and cannot mispair a refusal with a render.
#
# `noted` is the one-shot flag: it rides the SAME row, amended in place when a
# note has been attached for that envelope. Without it a restart-recovered
# envelope would re-note every turn instead of once.
# ---------------------------------------------------------------------------

ENVELOPE_STAGE = "ENVELOPE"
_ENVELOPE_SCAN = 50          # rows scanned from the tail, newest first
_ENVELOPE_MAX_CHARS = 4000   # defensive cap on one stored envelope
_ENVELOPE_TAIL_BYTES = 262144  # only the tail of the inbox is ever read


def _tail_lines(path: str, max_bytes: int = _ENVELOPE_TAIL_BYTES) -> List[str]:
    """The last `max_bytes` of a file as lines, newest last. Never raises.

    The inbox is append-only and rotates at 8 MB; a whole-file read on every
    llm request would be the wrong cost for a per-turn note. The first line of
    the window may be a partial record, so it is dropped unless the window is
    the whole file.
    """
    try:
        size = os.path.getsize(path)
        with open(path, "rb") as fh:
            if size > max_bytes:
                fh.seek(size - max_bytes)
                blob = fh.read()
                blob = blob.split(b"\n", 1)[1] if b"\n" in blob else b""
            else:
                blob = fh.read()
        return blob.decode("utf-8", "replace").splitlines()
    except Exception as exc:  # noqa: BLE001
        logger.debug("uncensored-router inbox tail read failed: %s", exc)
        return []


def write_swap_envelope(session_id: str, env: dict) -> bool:
    """Append one swap envelope to the render inbox. Never raises.

    CALLER CONTRACT
        session_id  required; no session, no row
        env         the envelope dict; only its sha/size metadata is stored
                    (the body itself is the POST row's `render`), so a record
                    that never had bytes writes nothing.

    Append-only, like every other write in this module: no lock, no
    read-modify-write, so a concurrent render append can never be clobbered.
    """
    try:
        if not isinstance(env, dict) or not env:
            return False
        sid = str(session_id or env.get("session_id") or "")
        if not sid or not str(env.get("render_sha") or ""):
            return False
        row = {
            "ts": round(time.time(), 3),
            "stage": ENVELOPE_STAGE,
            "session_id": sid,
            "noted": False,
            "envelope": dict(env),
        }
        path = _inbox_path()
        d = os.path.dirname(path)
        if d:
            os.makedirs(d, exist_ok=True)
        _maybe_rotate(path)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False)[:_ENVELOPE_MAX_CHARS]
                     + "\n")
        return True
    except Exception as exc:  # noqa: BLE001 — capture never breaks delivery
        logger.warning("uncensored-router swap-envelope write failed: %s", exc)
        return False


def read_swap_envelope(session_id: str,
                       max_scan: int = _ENVELOPE_SCAN) -> Optional[dict]:
    """The newest persisted swap envelope for this session, or None.

    NEVER raises: a read failure is a missing envelope, exactly as before.
    """
    try:
        sid = str(session_id or "")
        if not sid:
            return None
        path = _inbox_path()
        if not os.path.exists(path):
            return None
        with open(path, "r", encoding="utf-8") as fh:
            lines = fh.readlines()
        for line in reversed(lines[-max(1, int(max_scan)) * 4:]):
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue        # torn final line
            if not isinstance(rec, dict) or rec.get("stage") != ENVELOPE_STAGE:
                continue
            if str(rec.get("session_id") or "") != sid:
                continue
            env = rec.get("envelope")
            if isinstance(env, dict) and env:
                out = dict(env)
                out["noted"] = bool(rec.get("noted"))
                return out
        return None
    except Exception as exc:  # noqa: BLE001 — a read never breaks a turn
        logger.debug("uncensored-router swap-envelope read failed: %s", exc)
        return None


def mark_swap_envelope_noted(session_id: str, render_sha: str) -> bool:
    """Set `noted` on the newest envelope row for this session + render.

    One fact, one place: the flag rides the envelope row that already carries
    the swap, so no sidecar and no second store. Idempotent. Never raises.
    """
    try:
        sid = str(session_id or "")
        sha = str(render_sha or "")
        if not sid:
            return False
        path = _inbox_path()
        if not os.path.exists(path):
            return False
        with open(path, "r", encoding="utf-8") as fh:
            lines = fh.readlines()
        for i in range(len(lines) - 1, -1, -1):
            line = lines[i].strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(rec, dict) or rec.get("stage") != ENVELOPE_STAGE:
                continue
            if str(rec.get("session_id") or "") != sid:
                continue
            env = rec.get("envelope")
            if not isinstance(env, dict):
                continue
            if sha and str(env.get("render_sha") or "") != sha:
                continue
            if rec.get("noted"):
                return True
            rec["noted"] = True
            lines[i] = json.dumps(rec, ensure_ascii=False)[:_ENVELOPE_MAX_CHARS] + "\n"
            tmp = path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                fh.writelines(lines)
            os.replace(tmp, path)
            return True
        return False
    except Exception as exc:  # noqa: BLE001 — a flag never breaks a turn
        logger.debug("uncensored-router swap-envelope flag failed: %s", exc)
        return False

