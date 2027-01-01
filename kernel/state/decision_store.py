"""kernel/state/decision_store.py — the decision ledger store (L0).

Split out of decision.py (M04-01C S3, row 29). Pure persistence: schema, connect, counters, ledger write/read and the JSON sidecar helpers.
No hermes_router import: kernel is L0 (core-purity).
"""
from __future__ import annotations

import hashlib  # M04-01C fold stdlib
import json
import logging
import math
import os
import re
import threading
import time
from collections import deque
from typing import Any, Dict, List, Optional, Tuple

import hashlib
import json
import logging
import math
import os
import re
import sys
import threading
import time
from collections import deque
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("hermes_router.decision")


def _plugin_db_path() -> str:
    """Plugin state DB path: hermes_home/hermes_router_state.db. '' on miss.

    L0 (kernel imports no router module statically): the path is computed here.
    `decision_miner.plugin_db_path` stays the public / monkeypatch surface —
    when that module is loaded its (possibly patched) function wins, so tests
    that pin the DB by patching that symbol keep working after the M04-01C
    split (M04-02F).
    """
    # M04B-11: the miner module name is package-relative — under the gateway
    # load (hermes_plugins.hermes_router) an absolute "hermes_router.*" key
    # resolved to None and the patched miner was silently skipped.
    _pkg = (__package__ or "").rsplit(".", 2)[0] if __package__ else ""
    _miner = sys.modules.get(_pkg + ".decision_miner") if _pkg else None
    if _miner is None:
        logger.debug("decision_store: %s.decision_miner not loaded — local db path",
                     _pkg or "hermes_router")
    if _miner is not None:
        _fn = _miner.__dict__.get("plugin_db_path")
        if callable(_fn):
            try:
                return str(_fn())
            except Exception:  # noqa: BLE001 — fall back to the local computation
                pass
    try:
        import hermes_constants
        return str(hermes_constants.get_hermes_home() / "hermes_router_state.db")
    except Exception:  # noqa: BLE001
        return ""


TRIGGER_KINDS = {"pre": "pre_fork", "post": "post_fork_scan",
                 # R59L: the frontier lane shares THIS table, and until now its
                 # rows fell through to the ``pre_fork`` default -- so every
                 # metric counting decision pre-fires was partly counting the
                 # frontier lane. Proven live: one midturn-only turn under
                 # seam=midturn_prellm wrote 3 ``pre_fork`` rows whose fork_class
                 # was frontier_consult / frontier_post / frontier_adversarial_
                 # parse_fail, i.e. the seam gate had held perfectly and the
                 # ledger still reported pre-fires. Name them for what they are.
                 "frontier_consult": "frontier_consult",
                 "frontier_post": "frontier_post",
                 "frontier_adversarial_parse_fail": "frontier_adversarial_parse_fail",
                 "pre_cooldown": "pre_cooldown",
                 "manual": "on_demand", "midturn": "on_demand",
                 # R76: the explicitly-requested claim path (agent declared
                 # lane="decision" claim, co-fire stacks) passes trigger
                 # "on_demand"; without this it fell through to the
                 # "pre_fork" kind and its rows read as PRE fires the lane
                 # no longer has.
                 "on_demand": "on_demand",
                 # R19.2: the midturn HOOK (on_llm_execution seam) gets its
                 # own ledger trigger kind — distinct from the declared
                 # midturn on_demand claim.
                 "midturn_hook": "midturn_hook"}


# R35d: WHICH ROWS ARE DECISION FORKS AT ALL.
#
# decision_ledger is shared with the frontier/higher-self lane, which is a
# different measurement entirely (an advisory envelope, no option choice) and
# which writes ~2,070 rows/day across the fleet against ~450 real forks. Any
# "decision lane fill rate" computed over the whole table is diluted ~84% by
# rows that were never forks — which is why the 0.4% figure could not be
# interpreted: it described a polluted denominator, not a broken capture path.
#
# These are the triggers that represent an actual fork between named options.
FORK_TRIGGERS = ("pre", "midturn", "midturn_hook", "post", "manual",
                 "on_demand")
_NON_FORK_TRIGGERS = ("frontier_consult", "frontier_post",
                      "frontier_adversarial_parse_fail", "pre_cooldown")


def is_decision_fork(trigger: Optional[str]) -> bool:
    """True when this ledger row is a fork the lane could measure an outcome
    for. Never raises; unknown triggers are NOT assumed to be forks."""
    try:
        t = str(trigger or "").strip().lower()
        if not t:
            return False
        if t in _NON_FORK_TRIGGERS or t.startswith("frontier") \
                or t.startswith("pre_cooldown"):
            return False
        return t in FORK_TRIGGERS or t.endswith("_fork")
    except Exception:  # noqa: BLE001
        return False


def trigger_kind(trigger: str) -> str:
    """§5.7 ledger trigger kind: pre_fork | post_fork_scan | on_demand."""
    try:
        return TRIGGER_KINDS.get(str(trigger or ""), "pre_fork")
    except Exception:  # noqa: BLE001
        return "pre_fork"


_LEDGER_SCHEMA = """
CREATE TABLE IF NOT EXISTS decision_ledger (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts REAL NOT NULL,
  session_id TEXT NOT NULL DEFAULT '',
  task_id TEXT NOT NULL DEFAULT '',
  trigger TEXT NOT NULL DEFAULT '',
  fork_class TEXT NOT NULL DEFAULT '',
  options_hash TEXT NOT NULL DEFAULT '',
  model TEXT NOT NULL DEFAULT '',
  model_version TEXT NOT NULL DEFAULT '',
  choice TEXT NOT NULL DEFAULT '',
  confidence REAL,
  fail_open_reason TEXT NOT NULL DEFAULT '',
  actual_choice TEXT NOT NULL DEFAULT '',
  outcome TEXT NOT NULL DEFAULT 'pending',
  verdict_json TEXT NOT NULL DEFAULT '',
  envelope_hash TEXT NOT NULL DEFAULT '',
  follow_verdict INTEGER NOT NULL DEFAULT 0,
  trigger_kind TEXT NOT NULL DEFAULT '',
  delta_source TEXT NOT NULL DEFAULT '',
  fork_signature TEXT NOT NULL DEFAULT '',
  midturn_mode TEXT NOT NULL DEFAULT '',
  envelope_ids TEXT NOT NULL DEFAULT '',
  tool_name TEXT NOT NULL DEFAULT '',
  seam TEXT NOT NULL DEFAULT '',
  sense_check TEXT,
  p_failure REAL,
  frame_context_chars_used INTEGER,
  choice_label TEXT NOT NULL DEFAULT '',
  label_source TEXT NOT NULL DEFAULT '',
  options_json TEXT NOT NULL DEFAULT '',
  signatures_json TEXT NOT NULL DEFAULT '',
  regime TEXT NOT NULL DEFAULT '',
  resolved_action TEXT NOT NULL DEFAULT '',
  resolver_rule TEXT NOT NULL DEFAULT '',
  evidence_json TEXT NOT NULL DEFAULT '',
  diagnosticity_json TEXT NOT NULL DEFAULT '',
  outcome_label TEXT NOT NULL DEFAULT '',
  envelope_digest TEXT NOT NULL DEFAULT '',
  envelope_json TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS decision_counters (
  name TEXT PRIMARY KEY,
  value INTEGER NOT NULL DEFAULT 0
);
"""

# R78 M42-01 — the persisted GOAL baseline. Additive `CREATE TABLE IF NOT
# EXISTS` only: no column is altered and no existing table is migrated.
# One row per session: the objective frozen at the first anchor read, its
# 16-char sha, the retained rolling text, the quantifier set Q(objective).
_GOAL_SCHEMA = """
CREATE TABLE IF NOT EXISTS goal_ledger (
  session_id TEXT PRIMARY KEY,
  objective TEXT NOT NULL DEFAULT '',
  objective_sha TEXT NOT NULL DEFAULT '',
  rolling_text TEXT NOT NULL DEFAULT '',
  quantifiers_json TEXT NOT NULL DEFAULT '',
  baseline_ts REAL NOT NULL DEFAULT 0,
  updated_ts REAL NOT NULL DEFAULT 0
);
"""


def _ledger_connect(db_path: str = "") -> Optional[Any]:
    try:
        import sqlite3
        

        path = db_path or _plugin_db_path()
        if not path:
            # FIX 2 observability: a silent None here is how the ledger
            # "never materializes" from the operator's viewpoint — surface
            # the missing store path at debug instead of failing silently.
            logger.debug("decision: ledger store unavailable (no plugin db"
                         " path — hermes_constants import failed?)")
            return None
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        conn = sqlite3.connect(path, timeout=5.0)
        conn.executescript(_LEDGER_SCHEMA)
        # R78 M42-01: additive goal baseline table on the same store.
        conn.executescript(_GOAL_SCHEMA)
        # schema drift migration: pre-v4.10.1 ledgers lack trigger_kind
        try:
            cols = {r[1] for r in conn.execute("PRAGMA table_info(decision_ledger)")}
            if "trigger_kind" not in cols:
                conn.execute("ALTER TABLE decision_ledger"
                             " ADD COLUMN trigger_kind TEXT NOT NULL DEFAULT ''")
                conn.commit()
            # R35: structural outcome capture. The option set was never
            # persisted (only a 12-char options_hash + one choice_label), so a
            # per-option signature could not be reconstructed afterwards and
            # the construct was unmeasurable by construction.
            for _r35col in ("options_json", "signatures_json", "regime",
                            "resolved_action", "resolver_rule", "evidence_json",
                            "diagnosticity_json", "outcome_label",
                            "envelope_digest", "envelope_json"):
                if _r35col not in cols:
                    try:
                        conn.execute("ALTER TABLE decision_ledger"
                                     " ADD COLUMN %s TEXT NOT NULL DEFAULT ''"
                                     % _r35col)
                        conn.commit()
                    except Exception:  # noqa: BLE001
                        pass
            # R19.2 midturn hook columns (drift migration, best-effort)
            for _ncol in ("delta_source", "fork_signature", "midturn_mode",
                          "envelope_ids", "tool_name", "seam"):
                if _ncol not in cols:
                    # R19.17 ADDENDUM 2 (4): per-column try — one failing
                    # ALTER (old/partial schema, e.g. evol's pre-R19.2
                    # decision_ledger lacking fork_signature) no longer
                    # aborts the remaining migrations. Fail-open.
                    try:
                        conn.execute("ALTER TABLE decision_ledger"
                                     " ADD COLUMN %s"
                                     " TEXT NOT NULL DEFAULT ''" % _ncol)
                        conn.commit()
                    except Exception:  # noqa: BLE001
                        pass
            # R19.13 (Frontier Part 2): sense_check outcome column — NULLABLE,
            # no default (future labeling: did the flagged absurdity
            # materialize / was it real?). Best-effort.
            if "sense_check" not in cols:
                conn.execute("ALTER TABLE decision_ledger"
                             " ADD COLUMN sense_check TEXT")
                conn.commit()
            # R19.13 B+ 5e: adversarial p_failure — NULLABLE REAL, no
            # default (future materialization labeling). Best-effort.
            if "p_failure" not in cols:
                conn.execute("ALTER TABLE decision_ledger"
                             " ADD COLUMN p_failure REAL")
                conn.commit()
            # R19.18: frame richness — chars of surrounding session
            # context supplied to the envelope (A/B agreement later).
            if "frame_context_chars_used" not in cols:
                conn.execute("ALTER TABLE decision_ledger"
                             " ADD COLUMN frame_context_chars_used INTEGER")
                conn.commit()
            # R34-3: the chosen option's label text + its provenance
            # (model/envelope/heuristic). ADDITIVE — old rows keep '' and
            # remain parseable; opt-N rendering stays the fallback.
            for _ncol in ("choice_label", "label_source"):
                if _ncol not in cols:
                    try:
                        conn.execute("ALTER TABLE decision_ledger"
                                     " ADD COLUMN %s TEXT NOT NULL DEFAULT ''"
                                     % _ncol)
                        conn.commit()
                    except Exception:  # noqa: BLE001
                        pass
        except Exception:  # noqa: BLE001 — migration best-effort
            pass
        return conn
    except Exception:  # noqa: BLE001
        return None


def bump_counter(name: str, db_path: str = "") -> int:
    """Append-only durable counter (malformed / wrong_and_confident, §5.6).
    Never raises."""
    try:
        conn = _ledger_connect(db_path)
        if conn is None:
            return 0
        try:
            conn.execute(
                "INSERT INTO decision_counters(name, value) VALUES(?, 1)"
                " ON CONFLICT(name) DO UPDATE SET value = value + 1", (name,))
            conn.commit()
            row = conn.execute("SELECT value FROM decision_counters"
                               " WHERE name = ?", (name,)).fetchone()
            return int(row[0]) if row else 0
        finally:
            conn.close()
    except Exception:  # noqa: BLE001
        return 0


def get_counter(name: str, db_path: str = "") -> int:
    try:
        conn = _ledger_connect(db_path)
        if conn is None:
            return 0
        try:
            row = conn.execute("SELECT value FROM decision_counters"
                               " WHERE name = ?", (name,)).fetchone()
            return int(row[0]) if row else 0
        finally:
            conn.close()
    except Exception:  # noqa: BLE001
        return 0


# Measurement surface: the ledger persists the option BOARD, not just its
# names. A row that carried {"id","label"} alone could never be re-audited for
# ranking quality or calibration — the fork's own causal frame was in the
# envelope at write time and thrown away one line later.
# M42-02 F2: `probability_source` rides the persisted shape, because a
# measured 0.7/0.3 row and the mechanical 0.5/0.5 default are byte-identical
# without it — the calibration audit this column exists for cannot separate a
# measurement from a prior, and the default is a CONSTANT that reads as data.
_OPTION_PERSIST_KEYS = ("cause_effect", "cost", "priors", "risk",
                        "probability_source")
_PROBABILITY_SOURCES = ("verdict", "mechanical")
_OPTION_JSON_CAP = 8000
_ENVELOPE_JSON_CAP = 8000
_ENVELOPE_JSON_MARK = "...[truncated]"
_ENVELOPE_JSON_KEYS = ("agent_frame", "final_objective", "rolling_task",
                       "session_context", "mindset", "options")


def _finite_probability(v: Any) -> Optional[float]:
    """A real, finite probability in [0,1] — or None.

    Mirrors the verdict-path filter (`_measured_probability_map`) so the two
    doors into the ledger agree on what a probability IS. Booleans are not
    numbers (`isinstance(True, int)` is True in Python), a numeric STRING is
    not a number, and NaN/Infinity are not JSON — each of those persisted as
    `7.0`/`NaN`/`Infinity` before this check existed. Omission and refusal are
    the only two outcomes; nothing is clamped or coerced. Never raises.
    """
    try:
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            return None
        f = float(v)
        if not math.isfinite(f) or f < 0.0 or f > 1.0:
            return None
        return f
    except Exception:  # noqa: BLE001
        return None


def _probability_source(o: Any, default: str = "mechanical") -> str:
    """Which side of the seam produced this number: the backend's verdict or
    the mechanical prior. An unrecognized/absent declaration falls back to the
    DEFAULT rather than being passed through — a provenance value nobody
    defined is worse than the known-mechanical one on the request path."""
    try:
        src = str((o or {}).get("probability_source") or "").strip().lower()
    except Exception:  # noqa: BLE001
        src = ""
    return src if src in _PROBABILITY_SOURCES else default


def _option_probability_map(verdict: Optional[Dict[str, Any]]
                            ) -> Dict[str, float]:
    """Per-option probability, keyed by option id, ONLY when the verdict
    actually carries such a distribution.

    Mechanism: the envelope question now REQUESTS `probabilities` (keyed by
    option id, covering every id, summing to 1), `validate_verdict` parses it
    through `_measured_probability_map` (filtered to offered ids and finite
    [0,1]) and attaches it to the verdict, and this reads it back. So a
    compliant backend yields a distribution and an ignored clause yields {};

    It is read defensively because the ranking belongs in the record wherever
    a verdict does provide it. `confidence` is NOT promoted to a probability here: it is
    the model's confidence in ONE pick, not a distribution, and writing it as
    a per-option number would corrupt exactly the calibration audit this
    column exists to serve. Never raises.
    """
    out: Dict[str, float] = {}
    try:
        v = verdict if isinstance(verdict, dict) else {}
        probs = v.get("probabilities")
        if isinstance(probs, dict):
            for k, val in probs.items():
                f = _finite_probability(val)
                if f is not None:
                    out[str(k)] = f
        opts = v.get("options")
        if isinstance(opts, list):
            for o in opts:
                if not isinstance(o, dict):
                    continue
                oid = str(o.get("id") or "")
                f = _finite_probability(o.get("p", o.get("probability")))
                if oid and f is not None:
                    out.setdefault(oid, f)
    except Exception:  # noqa: BLE001 — persistence never breaks a turn
        return {}
    return out


def _option_margin(verdict: Optional[Dict[str, Any]]) -> Optional[float]:
    """The verdict's own margin (lead over the runner-up), when it states one.
    Absent => None => key omitted; a made-up 0.0 would read as a dead heat."""
    try:
        v = verdict if isinstance(verdict, dict) else {}
        m = v.get("margin")
        if isinstance(m, bool) or not isinstance(m, (int, float)):
            return None
        return float(m)
    except Exception:  # noqa: BLE001
        return None


def _option_objects(opts: Any, verdict: Optional[Dict[str, Any]] = None
                    ) -> List[Dict[str, Any]]:
    """The option objects to persist. `id`/`label` are always present (they
    are what every reader joins on); every other field rides along only when
    the source actually carries it — absent means OMITTED, never null and
    never 0.0, which is indistinguishable from a real zero-probability pick."""
    probs = _option_probability_map(verdict)
    margin = _option_margin(verdict)
    out: List[Dict[str, Any]] = []
    for o in (opts or []):
        if isinstance(o, str):
            o = {"label": o}
        if not isinstance(o, dict):
            continue
        item: Dict[str, Any] = {"id": str(o.get("id") or ""),
                                "label": str(o.get("label") or "")}
        for k in _OPTION_PERSIST_KEYS:
            v = o.get(k)
            if v is None:
                continue
            if isinstance(v, str) and not v.strip():
                continue
            item[k] = v
        oid = item["id"]
        if oid in probs:
            item["probability"] = probs[oid]
            # F2: the backend MEASURED this number.
            item["probability_source"] = "verdict"
        else:
            # Verdict precedence above; a board that already carries its own
            # measured key keeps it rather than losing the distribution.
            own = _finite_probability(o.get("p", o.get("probability")))
            if oid and own is not None:
                item["probability"] = own
                # Not from the verdict (that branch returned above), so this
                # is the mechanical prior — unless the board declares
                # otherwise, which a hand-back board legitimately does.
                item["probability_source"] = _probability_source(o)
        if margin is not None:
            item["margin"] = margin
        out.append(item)
    return out


def _options_json_fits(items: List[Dict[str, Any]], cap: int) -> Optional[str]:
    try:
        s = json.dumps(items, default=str)
    except Exception:  # noqa: BLE001
        return None
    return s if len(s) <= cap else None


def ledger_options_json(opts: Any, verdict: Optional[Dict[str, Any]] = None,
                        cap: int = _OPTION_JSON_CAP) -> str:
    """Serialize the option board for decision_ledger.options_json.

    PERSISTENCE ONLY — no routing, gating or delivery read this back at write
    time. The column is parsed as JSON (an array of objects, each with at
    least `label`) by capture_outcome and the measurement tooling, so
    truncation must never emit a half-serialized array: whole options are
    dropped from the TAIL first (the board is ranked, so the loss is the
    weakest end), and if even one full option overflows, the whole set falls
    back to `id`+`label`. Never raises; returns "[]" at worst.
    """
    try:
        full = _option_objects(opts, verdict)
        if not full:
            return "[]"
        s = _options_json_fits(full, cap)
        if s is not None:
            return s
        for n in range(len(full) - 1, 0, -1):
            s = _options_json_fits(full[:n], cap)
            if s is not None:
                return s
        lean = [{"id": o["id"], "label": o["label"]} for o in full]
        s = _options_json_fits(lean, cap)
        if s is not None:
            return s
        for n in range(len(lean) - 1, 0, -1):
            s = _options_json_fits(lean[:n], cap)
            if s is not None:
                return s
        # One label alone is over the cap: keep the payload parseable.
        one = dict(lean[0])
        room = cap - len(json.dumps([dict(one, label="")], default=str))
        if room > 0:
            one["label"] = one["label"][:room]
            s = _options_json_fits([one], cap)
            if s is not None:
                return s
        return "[]"
    except Exception:  # noqa: BLE001 — persistence never breaks a turn
        return "[]"


def envelope_json(envelope: Dict[str, Any],
                  cap: int = _ENVELOPE_JSON_CAP) -> str:
    """Bounded JSON body of the envelope actually sent (audit column).

    PERSISTENCE ONLY — nothing reads this back at fire time. Serialization must
    never emit invalid JSON, so an oversized envelope is shrunk by clipping its
    longest string values to a decreasing bound (with a visible marker), never
    by cutting the serialized string: every truncation step is re-serialized
    and re-measured. The top-level keys the lane's audit needs
    (agent_frame / final_objective / rolling_task / session_context / mindset /
    options) survive every step. Never raises; returns "{}" at worst.
    """
    try:
        if not isinstance(envelope, dict) or not envelope:
            return "{}"

        def _clip(obj: Any, limit: int) -> Any:
            if isinstance(obj, str):
                if len(obj) <= limit:
                    return obj
                keep = max(0, limit - len(_ENVELOPE_JSON_MARK))
                return obj[:keep] + _ENVELOPE_JSON_MARK
            if isinstance(obj, dict):
                return {str(k): _clip(v, limit) for k, v in obj.items()}
            if isinstance(obj, (list, tuple)):
                return [_clip(v, limit) for v in obj]
            return obj

        full = json.dumps(envelope, default=str, ensure_ascii=False)
        if len(full) <= cap:
            return full
        for limit in (1500, 800, 400, 200, 120, 64, 32, 16):
            cand = _clip(dict(envelope), limit)
            cand["_truncated"] = True
            cand["_full_chars"] = len(full)
            out = json.dumps(cand, default=str, ensure_ascii=False)
            if len(out) <= cap:
                return out
        # Last resort: only the keys an audit needs, clipped hard. Still JSON.
        slim = {k: _clip(envelope.get(k), 16) for k in _ENVELOPE_JSON_KEYS
                if k in envelope}
        slim["_truncated"] = True
        slim["_full_chars"] = len(full)
        out = json.dumps(slim, default=str, ensure_ascii=False)
        if len(out) <= cap:
            return out
        return json.dumps({"_truncated": True, "_full_chars": len(full),
                           "_keys": sorted(str(k) for k in envelope.keys())})
    except Exception:  # noqa: BLE001 — persistence never breaks a turn
        return "{}"


def ledger_write(row: Dict[str, Any], db_path: str = "") -> Optional[int]:
    """Append-only INSERT into decision_ledger + bounded eviction. Never
    raises; returns the row id (None => unusable store)."""
    conn = None
    try:
        conn = _ledger_connect(db_path)
        if conn is None:
            # R19.13 FIX 4: ledger write failures were SILENT (reviewer audit
            # fix-first 1: coder tape-recorder gap, 0 rows for hours while the
            # lane fired) — surface at WARN so the gap is diagnosable.
            logger.warning("decision_ledger write failed: store unavailable "
                           "(%s)", db_path or "default")
            return None
        # DECISION-1(f) DEFERRED (see unit report): a provenance gate at the
        # ledger-write level cannot distinguish a fixture verdict row from a
        # legitimate billing row (rider9 writes decision_ledger rows for billed
        # frontier consults under fixture session ids), so gating here breaks
        # 40+ existing pins. The gate needs a provenance COLUMN set by the
        # dispatch seam, not a state.db lookup at insert time.
        cols = ("ts", "session_id", "task_id", "trigger", "trigger_kind",
                "fork_class", "options_hash", "model", "model_version", "choice",
                "confidence", "fail_open_reason", "actual_choice", "outcome",
                "verdict_json", "envelope_hash", "follow_verdict",
                "delta_source", "fork_signature", "midturn_mode",
                "envelope_ids", "tool_name", "seam", "sense_check",
                "p_failure", "frame_context_chars_used",
                "choice_label", "label_source", "options_json",
                "signatures_json", "regime", "resolved_action", "resolver_rule",
                "evidence_json", "diagnosticity_json", "outcome_label",
                "envelope_digest", "envelope_json")
        vals = []
        for c in cols:
            v = row.get(c)
            if c == "fork_class" and not v:
                v = "" if is_decision_fork(str(row.get("trigger") or "")) else "not_a_fork"
            if c == "ts" and v is None:
                v = time.time()
            if c == "outcome" and not v:
                v = "pending"
            if c == "trigger_kind" and not v:
                # derive from the trigger when the caller didn't stamp it
                v = trigger_kind(str(row.get("trigger") or "pre"))
            if v is None and c not in ("confidence", "sense_check",
                                       "p_failure",
                                       "frame_context_chars_used"):
                v = "" if c not in ("follow_verdict",) else 0
            vals.append(v)
        cur = conn.execute(
            "INSERT INTO decision_ledger(%s) VALUES(%s)"
            % (",".join(cols), ",".join("?" * len(cols))), vals)
        conn.commit()
        rid = int(cur.lastrowid or 0) or None
        try:
            cap = max(10, int(row.get("_cap") or 5000))
        except Exception:  # noqa: BLE001
            cap = 5000
        try:
            n = conn.execute("SELECT COUNT(*) FROM decision_ledger").fetchone()[0]
            if n > cap:
                conn.execute(
                    "DELETE FROM decision_ledger WHERE id NOT IN"
                    " (SELECT id FROM decision_ledger ORDER BY id DESC LIMIT ?)",
                    (cap,))
                conn.commit()
        except Exception as _exc:  # noqa: BLE001 — eviction never breaks a turn
            # M42-03: a failed eviction leaves the store above its cap. That is
            # recoverable (the next write retries) but must not be invisible —
            # an oversized ledger with no log line is a dead instrument.
            try:
                logger.warning("decision_ledger eviction failed (cap=%s): %s",
                               cap, str(_exc)[:200])
            except Exception:  # noqa: BLE001 — logging never raises
                pass
        return rid
    except Exception as _exc:  # noqa: BLE001
        # R19.13 FIX 4: never silent — a tape-recorder gap (lane firing,
        # ledger empty) must be diagnosable from the log alone.
        try:
            logger.warning("decision_ledger write failed: %s",
                           str(_exc)[:200])
        except Exception:  # noqa: BLE001 — logging never raises
            pass
        return None
    finally:
        try:
            if conn is not None:
                conn.close()
        except Exception:  # noqa: BLE001
            pass


def ledger_update_actual(ledger_id: int, actual_choice: str,
                         outcome: str, db_path: str = "") -> bool:
    """The ONLY non-append mutation: filling actual_choice/outcome on the
    POST run-close audit. Never raises."""
    try:
        conn = _ledger_connect(db_path)
        if conn is None:
            return False
        try:
            conn.execute(
                "UPDATE decision_ledger SET actual_choice = ?, outcome = ?"
                " WHERE id = ?", (str(actual_choice or ""), str(outcome or ""),
                                  int(ledger_id)))
            conn.commit()
            return True
        finally:
            conn.close()
    except Exception:  # noqa: BLE001
        return False


def ledger_recent(limit: int = 20, db_path: str = "") -> List[Dict[str, Any]]:
    """Diagnostic reader (tests + conductor inspection). Never raises."""
    try:
        conn = _ledger_connect(db_path)
        if conn is None:
            return []
        try:
            rows = conn.execute(
                "SELECT * FROM decision_ledger ORDER BY id DESC LIMIT ?",
                (max(1, int(limit)),)).fetchall()
            cols = [d[0] for d in conn.execute(
                "SELECT * FROM decision_ledger LIMIT 0").description]
            return [dict(zip(cols, r)) for r in rows]
        finally:
            conn.close()
    except Exception:  # noqa: BLE001
        return []


def ledger_row_by_id(rid: Any, db_path: str = "") -> Dict[str, Any]:
    """F1 (rider 6): read back the verdict-of-record row — the banner renders
    ONLY what this row records (choice + confidence), so the rendered
    confidence can never diverge from the ledger. {} on any miss. Never
    raises."""
    try:
        conn = _ledger_connect(db_path)
        if conn is None:
            return {}
        try:
            r = conn.execute(
                "SELECT id, choice, confidence FROM decision_ledger"
                " WHERE id = ?", (int(rid or 0),)).fetchone()
            if not r:
                return {}
            return {"id": int(r[0]), "choice": str(r[1] or ""),
                    "confidence": r[2]}
        finally:
            conn.close()
    except Exception:  # noqa: BLE001
        return {}
