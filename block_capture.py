"""MX1 — block-text capture store (EMIT-SCHEMA-2 §13 MX1 / §15 D3).

`lane_block_schema` rows prove a delivered block speaks EMIT-FIELDS/2, but they
carry no bytes. E1 must compare shown vs injected by sha8, so this module
persists the delivered block text in its OWN sqlite store, keyed by
`(session, turn, lane, sha8)`.

The store is deliberately separate: never inline the block into existing log
rows. A block longer than `CAP` is truncated in `text`; `len` records the FULL
length and `sha8` is computed over the FULL block, so a recompute from stored
bytes only matches when the block was not capped (`capped == 0`).

Every entry point is fail-quiet: capture must never cost a delivery.
"""
from __future__ import annotations

import hashlib
import os
import sqlite3
import time
from typing import Any, Dict, List, Optional

#: Characters of block text kept in the store. `len` keeps the full length.
CAP = 4096
DB_FILENAME = "hermes_router_block_capture.db"
#: Test/ops override for the store path.
ENV_PATH = "HERMES_ROUTER_BLOCK_CAPTURE"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS block_capture (
    session      TEXT    NOT NULL,
    turn         INTEGER NOT NULL,
    lane         TEXT    NOT NULL,
    sha8         TEXT    NOT NULL,
    len          INTEGER NOT NULL,
    cap          INTEGER NOT NULL,
    capped       INTEGER NOT NULL,
    seam         TEXT    NOT NULL DEFAULT '',
    call_ordinal INTEGER NOT NULL DEFAULT 0,
    ts           REAL    NOT NULL,
    text         TEXT    NOT NULL,
    PRIMARY KEY (session, turn, lane, sha8)
)
"""


def store_path() -> str:
    """Path of the capture store; '' on miss. Never raises."""
    try:
        env = str(os.environ.get(ENV_PATH) or "").strip()
        if env:
            return env
        home = ""
        try:
            import hermes_constants

            home = str(hermes_constants.get_hermes_home())
        except Exception:  # noqa: BLE001
            home = str(os.environ.get("HERMES_HOME") or "")
        if not home:
            return ""
        return os.path.join(home, DB_FILENAME)
    except Exception:  # noqa: BLE001
        return ""


def sha8(text: Any) -> str:
    """First 8 hex of sha256(text) — the same convention as emit_envelope."""
    try:
        return hashlib.sha256(
            str(text or "").encode("utf-8", "replace")).hexdigest()[:8]
    except Exception:  # noqa: BLE001
        return ""


def _connect(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(path, timeout=2.0)
    conn.row_factory = sqlite3.Row
    conn.execute(_SCHEMA)
    return conn


def capture(session_id: str, turn_id: int, lane: str, block: Any, *,
            seam: str = "", call_ordinal: int = 0,
            path: Optional[str] = None) -> bool:
    """Persist one delivered block's bytes. True when the row was written.

    `sha8` is over the FULL block; `text` holds the first `CAP` chars; `len`
    the full length; `capped` whether truncation happened. Never raises.
    """
    try:
        sid = str(session_id or "")
        ln = str(lane or "").strip().lower()
        body = str(block or "")
        t = int(turn_id or 0)
        if not sid or not ln or not body or t <= 0:
            return False
        p = path or store_path()
        if not p:
            return False
        digest = sha8(body)
        capped = int(len(body) > CAP)
        conn = _connect(p)
        try:
            conn.execute(
                "INSERT OR REPLACE INTO block_capture"
                " (session, turn, lane, sha8, len, cap, capped, seam,"
                "  call_ordinal, ts, text)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (sid, t, ln, digest, len(body), CAP, capped,
                 str(seam or ""), int(call_ordinal or 0), time.time(),
                 body[:CAP]))
            conn.commit()
        finally:
            conn.close()
        return True
    except Exception:  # noqa: BLE001 — capture never breaks delivery
        return False


def rows(session_id: str, *, turn_id: int = 0, lane: str = "",
         path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Read captured rows for a session (optionally turn/lane), or [].

    Never raises; a missing store answers [].
    """
    try:
        sid = str(session_id or "")
        if not sid:
            return []
        p = path or store_path()
        if not p or not os.path.exists(p):
            return []
        q = "SELECT * FROM block_capture WHERE session = ?"
        args: List[Any] = [sid]
        if int(turn_id or 0) > 0:
            q += " AND turn = ?"
            args.append(int(turn_id))
        if str(lane or "").strip():
            q += " AND lane = ?"
            args.append(str(lane).strip().lower())
        conn = _connect(p)
        try:
            return [dict(r) for r in conn.execute(
                q + " ORDER BY ts, lane, sha8", args).fetchall()]
        finally:
            conn.close()
    except Exception:  # noqa: BLE001
        return []


def get(session_id: str, turn_id: int, lane: str, digest: str, *,
        path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """One captured row by its key, or None. Never raises."""
    try:
        p = path or store_path()
        if not p or not os.path.exists(p):
            return None
        conn = _connect(p)
        try:
            r = conn.execute(
                "SELECT * FROM block_capture WHERE session=? AND turn=?"
                " AND lane=? AND sha8=?",
                (str(session_id or ""), int(turn_id or 0),
                 str(lane or "").strip().lower(), str(digest or ""))
            ).fetchone()
            return dict(r) if r else None
        finally:
            conn.close()
    except Exception:  # noqa: BLE001
        return None
