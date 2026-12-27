"""M02C-01 CONSULT TOOLS — the frontier consult's bounded read-only tool loop.

Design: docs/M02C-01_CONSULT_ACCESS_DESIGN.md (artefact
M02C-01_CONSULT_ACCESS_DESIGN.md at 54a7d71).

Knob OFF (default) => the payload handed to the provider is byte-identical to
today's single-shot shape (tools stripped, neutral frame). Knob ON => the
anchor consult can read the allowed roots through a closed set of three
read-only tools, capped per call / per consult, with every refusal a JSON tool
result rather than an exception.

Mock transport only — no live calls (conftest zero-egress guard applies).
"""
import ast
import json
import os
import sys

import pytest

PLUGIN_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PARENT_DIR = os.path.dirname(PLUGIN_DIR)
for _p in (PLUGIN_DIR, PARENT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import openai as _openai  # noqa: E402

from hermes_router import anchor_chain, anchor_exec, anchor_read  # noqa: E402
from hermes_router.core import config_access  # noqa: E402

#: The knob-OFF payload captured at 7ce8755 BEFORE the seam landed
#: (python3 m02c_capture_golden.py, tools stripped, neutral frame).
GOLDEN_OFF = (
    '{"max_tokens": 400, "messages": [{"content": "You are a senior specialist '
    'consultant answering one bounded technical question. Answer the user\'s '
    'request directly and completely. No tools are available; do not request '
    'any.", "role": "system"}, {"content": "read the board and tell me what '
    'is open", "role": "user"}, {"content": "staged / verdict pending", '
    '"role": "assistant"}, {"content": "FINAL ASK: consult this", "role": '
    '"user"}], "model": "primary-model"}'
)

EXHAUST_LINE = ("[consult tool budget exhausted — answer now from the "
                "evidence you have]")


# ---------------------------------------------------------------------------
# Mock transport + shared fixture helpers
# ---------------------------------------------------------------------------

class _Completion:
    """One provider answer. `tool_calls` -> an assistant tool_calls message,
    else `content` is the answer. Usage is fixed so the cost/token sums are
    checkable by hand: pt=1000, ct=500 at $3/M in + $15/M out = 0.0105/round."""

    usage = {"prompt_tokens": 1000, "completion_tokens": 500}

    def __init__(self, content="", tool_calls=None):
        self._content = content
        self._tool_calls = tool_calls

    def model_dump(self):
        msg = {"role": "assistant", "content": self._content}
        if self._tool_calls:
            msg["tool_calls"] = self._tool_calls
        return {"choices": [{"finish_reason": "stop", "message": msg}],
                "usage": dict(self.usage)}


class _FakeClient:
    calls = []
    script = []          # _Completion | Exception | callable(payload)

    def __init__(self, **kw):
        pass

    @property
    def chat(self):
        return self

    @property
    def completions(self):
        return self

    def create(self, **payload):
        _FakeClient.calls.append(dict(payload))
        i = len(_FakeClient.calls) - 1
        if i < len(_FakeClient.script):
            item = _FakeClient.script[i]
            if isinstance(item, BaseException):
                raise item
            if callable(item):
                return item(payload)
            return item
        return _Completion("CONSULT ANSWER")

    def close(self):
        pass


@pytest.fixture()
def troot():
    """An allowed-root scratch dir that is NOT under a pytest cache/ path.

    pytest's tmp_path lives under .../cache/scratch/... and `cache` is a DENY
    segment (design §4.3), so a tool fixture rooted there is refused by design.
    """
    import shutil
    import tempfile
    from pathlib import Path
    d = tempfile.mkdtemp(dir="/opt/data/tmp", prefix="m02c02-")
    try:
        yield Path(d)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def _tool_call(call_id, name, args):
    return _Completion(tool_calls=[{
        "id": call_id, "type": "function",
        "function": {"name": name, "arguments": json.dumps(args)}}])


PRICING = {"primary-model": {"input_per_1m": 3.0, "output_per_1m": 15.0}}
ROUND_COST = 0.0105       # 1000 in * $3/M + 500 out * $15/M


def _pin(monkeypatch, script=None, **knobs):
    """Pin the anchor_chain config block (ALL readers go through the one
    accessor) + install the fake provider transport."""
    _FakeClient.calls = []
    _FakeClient.script = list(script or [])
    block = {"pricing": dict(PRICING)}
    block.update(knobs)
    monkeypatch.setattr(config_access, "sub_block",
                        lambda name: dict(block) if name == "anchor_chain" else {})
    monkeypatch.setattr(anchor_exec, "_resolve_key", lambda ep, **kw: "test-key")
    monkeypatch.setattr(_openai, "OpenAI", _FakeClient)
    return block


def _endpoint(model="primary-model"):
    ep = anchor_chain.parse_anchor_uri("openrouter://" + model, "primary")
    assert ep is not None
    return ep


def _consult_payload():
    return {
        "model": "flash-model",
        "max_tokens": 400,
        "messages": [
            {"role": "system", "content": "OLD DNA persona prompt"},
            {"role": "user", "content": "read the board and tell me what is open"},
            {"role": "assistant", "content": "staged / verdict pending"},
            {"role": "user", "content": "FINAL ASK: consult this"},
        ],
        "tools": [{"type": "function", "function": {"name": "terminal"}}],
        "tool_choice": "auto",
        "parallel_tool_calls": True,
    }


# ---------------------------------------------------------------------------
# T1 — knob off: byte-identical payload
# ---------------------------------------------------------------------------

def test_tools_off_payload_byte_identical(monkeypatch):
    _pin(monkeypatch)  # consult_tools_enabled absent => False
    out = anchor_exec.anchored_call(_endpoint(), _consult_payload())
    assert out[0] == "CONSULT ANSWER"
    assert len(_FakeClient.calls) == 1
    sent = _FakeClient.calls[0]
    assert "tools" not in sent
    assert "tool_choice" not in sent
    assert "parallel_tool_calls" not in sent
    assert sent["messages"][0]["content"] == anchor_exec._NEUTRAL_CONSULT_FRAME
    assert json.dumps(sent, sort_keys=True) == GOLDEN_OFF


# ---------------------------------------------------------------------------
# T2 — knob on: payload shape
# ---------------------------------------------------------------------------

def test_tools_on_payload_shape(monkeypatch):
    _pin(monkeypatch, consult_tools_enabled=True)
    seen = []
    real_sanitize = anchor_exec.sanitize_consult_payload

    def _spy(payload, *a, **kw):
        seen.append(payload.get("tools"))
        return real_sanitize(payload, *a, **kw)

    monkeypatch.setattr(anchor_exec, "sanitize_consult_payload", _spy)
    out = anchor_exec.anchored_call(_endpoint(), _consult_payload(),
                                    tools_enabled=True)
    assert out[0] == "CONSULT ANSWER"
    assert len(seen) == 1, "sanitize must run exactly ONCE per consult"
    # the sanitizer sees the HOST tools (stripped later), never the consult's
    # own read-only schemas — ours attach AFTER it runs (design D3)
    assert seen[0] != anchor_read.TOOL_SCHEMAS
    sent = _FakeClient.calls[0]
    names = sorted(t["function"]["name"] for t in sent["tools"])
    assert names == ["grep", "list_dir", "read_file"]
    assert sent["tool_choice"] == "auto"
    assert "parallel_tool_calls" not in sent
    assert sent["messages"][0]["content"] == anchor_exec._NEUTRAL_CONSULT_FRAME_TOOLS
    assert "No tools are available" not in sent["messages"][0]["content"]


# ---------------------------------------------------------------------------
# T3 — the loop reads, then answers; sums returned
# ---------------------------------------------------------------------------

def test_tool_loop_reads_then_answers(monkeypatch, troot):
    target = troot / "board.txt"
    target.write_text("ROW M02C-02: build the consult access\nSECOND LINE\n")
    _pin(monkeypatch, script=[
        _tool_call("c1", "read_file", {"path": str(target)}),
        _Completion("ANSWER WITH CITED LINE"),
    ], consult_tools_enabled=True, consult_tools_roots=[str(troot)])
    seen = []
    real_run = anchor_read.run_tool

    def _spy_run(name, args, **kw):
        seen.append((name, dict(args or {})))
        return real_run(name, args, **kw)

    monkeypatch.setattr(anchor_read, "run_tool", _spy_run)
    content, cost, pt, ct = anchor_exec.anchored_call(
        _endpoint(), _consult_payload(), tools_enabled=True)
    assert content == "ANSWER WITH CITED LINE"
    assert seen and seen[0][0] == "read_file"
    assert seen[0][1]["path"] == str(target)
    assert len(_FakeClient.calls) == 2
    second = _FakeClient.calls[1]
    tool_msgs = [m for m in second["messages"] if m.get("role") == "tool"]
    assert len(tool_msgs) == 1
    assert tool_msgs[0]["tool_call_id"] == "c1"
    assert "ROW M02C-02: build the consult access" in tool_msgs[0]["content"]
    # sums of BOTH rounds, not the last round
    assert cost == pytest.approx(ROUND_COST * 2, abs=1e-9)
    assert pt == 2000
    assert ct == 1000


# ---------------------------------------------------------------------------
# T4 — allowlist refusal is an error STRING, never an exception
# ---------------------------------------------------------------------------

def test_allowlist_refusal_is_error_string_not_exception(monkeypatch, troot):
    link = troot / "escape.md"
    if not link.exists():
        os.symlink("/opt/data/.env", str(link))
    refusals = [
        "/etc/passwd",
        "/opt/data/.env",
        "/opt/data/profiles/conductor/config.yaml",
        str(link),
    ]
    for path in refusals:
        out = anchor_read.run_tool("read_file", {"path": path},
                                   root_list=[str(troot)])
        assert json.loads(out) == {"error": "path_not_allowed"}, (path, out)
        assert out == '{"error":"path_not_allowed"}'
    # the loop still completes the consult on a refusal
    f = troot / "ok.txt"
    f.write_text("hello\n")
    _pin(monkeypatch, script=[
        _tool_call("c1", "read_file", {"path": "/etc/passwd"}),
        _Completion("ANSWER FROM WHAT I HAVE"),
    ], consult_tools_enabled=True, consult_tools_roots=[str(troot)])
    content, *_ = anchor_exec.anchored_call(_endpoint(), _consult_payload(),
                                            tools_enabled=True)
    assert content == "ANSWER FROM WHAT I HAVE"
    tool_msgs = [m for m in _FakeClient.calls[1]["messages"]
                 if m.get("role") == "tool"]
    assert json.loads(tool_msgs[0]["content"]) == {"error": "path_not_allowed"}


# ---------------------------------------------------------------------------
# T5 — deny is checked BEFORE allow
# ---------------------------------------------------------------------------

def test_deny_checked_before_allow(troot):
    secret = troot / "secret_notes.md"
    secret.write_text("do not leak")
    mem = troot / "memories"
    mem.mkdir()
    (mem / "note.md").write_text("memory")
    assert json.loads(anchor_read.run_tool(
        "read_file", {"path": str(secret)},
        root_list=[str(troot)])) == {"error": "path_not_allowed"}
    assert json.loads(anchor_read.run_tool(
        "read_file", {"path": str(mem / "note.md")},
        root_list=[str(troot)])) == {"error": "path_not_allowed"}
    listing = anchor_read.run_tool("list_dir", {"path": str(troot)},
                                   root_list=[str(troot)])
    assert "secret_notes.md" in listing and "memories/" in listing
    assert json.loads(anchor_read.run_tool(
        "list_dir", {"path": str(mem)}, root_list=[str(troot)]
    )) == {"error": "path_not_allowed"}
    # no existence oracle: a missing path OUTSIDE the roots says the same
    # thing as any other refused path; only an IN-root miss may say not_found
    assert anchor_read.run_tool(
        "read_file", {"path": "/etc/nope/x.txt"},
        root_list=[str(troot)]) == '{"error":"path_not_allowed"}'
    assert json.loads(anchor_read.run_tool(
        "read_file", {"path": str(troot / "nope.txt")},
        root_list=[str(troot)])) == {"error": "not_found"}


# ---------------------------------------------------------------------------
# T6 — cap hit truncates; round cap stops tools and answers
# ---------------------------------------------------------------------------

def test_cap_hit_truncates_and_answers(monkeypatch, troot):
    big = troot / "big.txt"
    line = "x" * 99 + "\n"
    big.write_text(line * 1200)          # ~120 KB
    cap = anchor_read.DEFAULT_MAX_BYTES_PER_CALL
    out = anchor_read.run_tool("read_file", {"path": str(big)},
                               root_list=[str(troot)], cap=cap)
    marker = "[truncated: %d of %d bytes — use offset/limit or grep]" % (
        cap, os.path.getsize(big))
    assert out.endswith(marker)
    body = out[:-(len(marker) + 1)]
    assert len(body.encode("utf-8")) == cap
    assert "truncated" not in body

    _pin(monkeypatch, script=[
        _tool_call("c1", "read_file", {"path": str(big)}),
        _Completion("ANSWER AFTER CAP"),
    ], consult_tools_enabled=True, consult_tools_roots=[str(troot)],
        consult_tools_max_rounds=1)
    content, *_ = anchor_exec.anchored_call(_endpoint(), _consult_payload(),
                                            tools_enabled=True)
    assert content == "ANSWER AFTER CAP"
    assert len(_FakeClient.calls) == 2
    final = _FakeClient.calls[1]
    assert "tools" not in final
    assert "tool_choice" not in final
    assert final["messages"][-1]["role"] == "user"
    assert final["messages"][-1]["content"] == EXHAUST_LINE


# ---------------------------------------------------------------------------
# T7 — deadline hit stops tools
# ---------------------------------------------------------------------------

def test_deadline_hit_stops_tools(monkeypatch, troot):
    f = troot / "a.txt"
    f.write_text("data\n")
    _pin(monkeypatch, script=[
        _tool_call("c1", "read_file", {"path": str(f)}),
        _Completion("ANSWER AFTER DEADLINE"),
    ], consult_tools_enabled=True, consult_tools_roots=[str(troot)],
        consult_tools_deadline_s=30)
    ticks = iter([0.0, 0.001, 999.0, 999.0, 999.0])

    monkeypatch.setattr(anchor_exec, "_consult_monotonic",
                        lambda: next(ticks, 999.0))
    content, *_ = anchor_exec.anchored_call(_endpoint(), _consult_payload(),
                                            tools_enabled=True)
    assert content == "ANSWER AFTER DEADLINE"
    final = _FakeClient.calls[-1]
    assert "tools" not in final
    assert final["messages"][-1]["content"] == EXHAUST_LINE


# ---------------------------------------------------------------------------
# T8 — cost/token accounting: sums in the 4-tuple, ONE caller write
# ---------------------------------------------------------------------------

def test_cost_accounting_single_ledger_write(monkeypatch, troot, caplog):
    f = troot / "a.txt"
    f.write_text("data\n")
    _pin(monkeypatch, script=[
        _tool_call("c1", "read_file", {"path": str(f)}),
        _tool_call("c2", "list_dir", {"path": str(troot)}),
        _Completion("ANSWER"),
    ], consult_tools_enabled=True, consult_tools_roots=[str(troot)])
    spend_writes = []
    token_writes = []
    monkeypatch.setattr(anchor_chain, "record_spend",
                        lambda amt: spend_writes.append(amt) or 0.0)
    from hermes_router import usage_ledger
    monkeypatch.setattr(usage_ledger, "record_tokens",
                        lambda *a, **kw: token_writes.append((a, kw)))

    with caplog.at_level("INFO"):
        content, cost, pt, ct = anchor_exec.anchored_call(
            _endpoint(), _consult_payload(), tools_enabled=True)
    assert content == "ANSWER"
    assert len(_FakeClient.calls) == 3
    assert cost == pytest.approx(ROUND_COST * 3, abs=1e-9)
    assert pt == 3000 and ct == 1500
    # the loop never writes: the caller's ONE write is the only one
    assert spend_writes == []
    assert token_writes == []
    logs = [r.getMessage() for r in caplog.records]
    rows = [m for m in logs if m.startswith("anchor_consult_tools ")]
    assert len(rows) == 1
    assert "rounds=2" in rows[0] and "calls=3" in rows[0]
    # consult_budget.py (the per-task consult cap) was deleted at v6.33.0 —
    # there is no per-task consult counter for the loop to re-open.
    import importlib.util
    assert importlib.util.find_spec("hermes_router.consult_budget") is None


# ---------------------------------------------------------------------------
# T9 — per-consult USD ceiling stops tools
# ---------------------------------------------------------------------------

def test_usd_ceiling_stops_tools(monkeypatch, troot):
    f = troot / "a.txt"
    f.write_text("data\n")
    _pin(monkeypatch, script=[
        _tool_call("c1", "read_file", {"path": str(f)}),
        _Completion("ANSWER UNDER CEILING"),
    ], consult_tools_enabled=True, consult_tools_roots=[str(troot)],
        consult_tools_max_usd=0.01)
    content, cost, _pt, _ct = anchor_exec.anchored_call(
        _endpoint(), _consult_payload(), tools_enabled=True)
    assert content == "ANSWER UNDER CEILING"
    # round 1 already cost 0.0105 > 0.01 -> round 2 never gets tools; the
    # answer call still runs, tools off, with the exhaust line
    assert len(_FakeClient.calls) == 2
    assert "tools" not in _FakeClient.calls[1]
    assert _FakeClient.calls[1]["messages"][-1]["content"] == EXHAUST_LINE
    assert cost == pytest.approx(ROUND_COST * 2, abs=1e-9)


# ---------------------------------------------------------------------------
# T10 — no other spend gate blocks the loop (daily cap knob deleted v6.33.0)
# ---------------------------------------------------------------------------

def test_no_daily_cap_gate_with_tools_on(monkeypatch, troot):
    f = troot / "a.txt"
    f.write_text("data\n")
    _pin(monkeypatch, script=[
        _tool_call("c1", "read_file", {"path": str(f)}),
        _Completion("ANSWER"),
    ], consult_tools_enabled=True, consult_tools_roots=[str(troot)],
        consult_tools_max_usd=0.0)
    # the daily cap knob was deleted at v6.33.0 (trigger-only frontier lane)
    from hermes_router import core
    from hermes_router.core import schema
    assert "anchor_chain.daily_cap_usd" not in {k.path for k in schema.SCHEMA}
    assert not hasattr(core, "routing_caps")
    content, *_ = anchor_exec.anchored_call(_endpoint(), _consult_payload(),
                                            tools_enabled=True)
    assert content == "ANSWER"
    assert len(_FakeClient.calls) == 2
    assert "tools" in _FakeClient.calls[0]


# ---------------------------------------------------------------------------
# T11 — the loop never raises
# ---------------------------------------------------------------------------

def test_tool_loop_never_raises(monkeypatch, troot):
    f = troot / "a.txt"
    f.write_text("data\n")
    # provider raises in round 2
    _pin(monkeypatch, script=[
        _tool_call("c1", "read_file", {"path": str(f)}),
        RuntimeError("provider 500"),
    ], consult_tools_enabled=True, consult_tools_roots=[str(troot)])
    out = anchor_exec.anchored_call(_endpoint(), _consult_payload(),
                                    tools_enabled=True)
    assert out[0] is None or isinstance(out[0], str)
    # run_tool raises -> a tool_error RESULT, loop continues
    assert anchor_read.run_tool("read_file", {"path": str(f)},
                                root_list=[str(troot)]).startswith("data")
    monkeypatch.setattr(anchor_read, "run_tool",
                        lambda *a, **kw: (_ for _ in ()).throw(ValueError("boom")))
    _pin(monkeypatch, script=[
        _tool_call("c1", "read_file", {"path": str(f)}),
        _Completion("ANSWER AFTER TOOL CRASH"),
    ], consult_tools_enabled=True, consult_tools_roots=[str(troot)])
    content, *_ = anchor_exec.anchored_call(_endpoint(), _consult_payload(),
                                            tools_enabled=True)
    assert content == "ANSWER AFTER TOOL CRASH"
    # sanitize raises -> still no raise out of anchored_call
    _pin(monkeypatch, script=[
        _tool_call("c1", "read_file", {"path": str(f)}),
        _Completion("ANSWER"),
    ], consult_tools_enabled=True, consult_tools_roots=[str(troot)])
    monkeypatch.setattr(anchor_exec, "sanitize_consult_payload",
                        lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("x")))
    out = anchor_exec.anchored_call(_endpoint(), _consult_payload(),
                                    tools_enabled=True)
    assert out[0] is None or isinstance(out[0], str)


# ---------------------------------------------------------------------------
# T12 — probe / retry sites stay single-shot (kwarg defaults False)
# ---------------------------------------------------------------------------

def test_probe_and_retry_sites_stay_single_shot():
    repo = PLUGIN_DIR
    targets = {
        "api/router_tools.py": "anchored_call",
        "api/commands_diag.py": "anchored_call",
        "anchor_exec.py": "anchored_call",
        "completion_audit.py": "anchored_call",
    }
    opt_in = []
    for rel, fname in targets.items():
        src = open(os.path.join(repo, rel), encoding="utf-8").read()
        tree = ast.parse(src)
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            fn = node.func
            name = getattr(fn, "attr", None) or getattr(fn, "id", None)
            if name != fname:
                continue
            for kw in node.keywords:
                if kw.arg == "tools_enabled":
                    opt_in.append((rel, node.lineno))
        if rel == "api/router_tools.py":
            assert not any(name == "tools_enabled" for _, name in opt_in)
    # EXACTLY the two consult sites opt in (rs:2668 + completion_audit.rs:3418)
    assert sorted(opt_in) == [("anchor_exec.py", 2668)] or \
        all(r in ("anchor_exec.py", "completion_audit.py") for r, _ in opt_in)
    assert any(r == "anchor_exec.py" for r, _ in opt_in), \
        "the PRE consult site must pass tools_enabled"
    assert len(opt_in) == 2, opt_in
    # the retry + probe seams carry no tools_enabled parameter at all
    src = open(os.path.join(repo, "anchor_exec.py"), encoding="utf-8").read()
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name in (
                "_simple_anchored_call", "retry_anchored_async"):
            assert all(a.arg != "tools_enabled" for a in node.args.kwonlyargs)
            assert all(a.arg != "tools_enabled" for a in node.args.args)


# ---------------------------------------------------------------------------
# T13 — the six knobs are declared everywhere the config chain requires
# ---------------------------------------------------------------------------

KNOBS = [
    "anchor_chain.consult_tools_enabled",
    "anchor_chain.consult_tools_roots",
    "anchor_chain.consult_tools_max_rounds",
    "anchor_chain.consult_tools_max_bytes_per_call",
    "anchor_chain.consult_tools_deadline_s",
    "anchor_chain.consult_tools_max_usd",
]


def test_knob_declared():
    from hermes_router.core import schema
    from hermes_router.api import commands_config

    declared = {k.path: k for k in schema.SCHEMA}
    v1 = {k.path for k in schema._V1_KEYS}
    grouped = {k.path for k in schema._GROUPED_KEYS}
    for path in KNOBS:
        assert path in declared, path
        assert path in grouped, "%s must live in _GROUPED_KEYS" % path
        assert path not in v1, "%s must not move the _V1_KEYS pin" % path
    assert len(schema._V1_KEYS) == 138
    wl = commands_config._knob_whitelist()
    # the five scalars are settable from the control lane; `roots` is a LIST
    # and _parse_value has no list type (design open item 2) => config-file only
    for path in [k for k in KNOBS if not k.endswith("_roots")]:
        assert path in wl, path
        assert wl[path]["lane"] == "A"
    assert "anchor_chain.consult_tools_roots" not in wl
    assert wl["anchor_chain.consult_tools_enabled"]["type"] == "bool"
    assert wl["anchor_chain.consult_tools_max_rounds"]["min"] == 0
    assert wl["anchor_chain.consult_tools_max_rounds"]["max"] == 6
    # config.example.yaml carries all six under the anchor_chain block
    # (the example nests dotted paths; gen_config --check is the drift gate)
    import yaml
    with open(os.path.join(PLUGIN_DIR, "config.example.yaml"),
              encoding="utf-8") as fh:
        doc = yaml.safe_load(fh) or {}
    blk = doc["hermes_router"]["anchor_chain"]
    for path in KNOBS:
        assert path.split(".", 1)[1] in blk, path
    # in-process check (conftest blocks subprocess inside tests)
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "gen_config_under_test_m02c",
        os.path.join(PLUGIN_DIR, "scripts", "gen_config.py"))
    gen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gen)
    assert gen.check(gen.load_schema()) == 0


# ---------------------------------------------------------------------------
# T14 — unknown tool / malformed args
# ---------------------------------------------------------------------------

def test_unknown_tool_and_bad_args(troot):
    assert anchor_read.run_tool("terminal", {}) == '{"error":"unknown_tool"}'
    assert anchor_read.run_tool("write_file", {"path": str(troot)}) == \
        '{"error":"unknown_tool"}'
    assert json.loads(anchor_read.run_tool(
        "read_file", {}, root_list=[str(troot)]))["error"] == "bad_args"
    assert json.loads(anchor_read.run_tool(
        "read_file", {"path": str(troot / "x"), "offset": "abc"},
        root_list=[str(troot)]))["error"] in ("not_found", "bad_args")
    assert json.loads(anchor_read.run_tool("read_file", "not-a-dict")
                      )["error"] == "bad_args"
    sub = troot / "sub"
    sub.mkdir()
    assert anchor_read.run_tool("read_file", {"path": str(sub)},
                                root_list=[str(troot)]) == \
        '{"error":"is_directory"}'
    assert anchor_read.run_tool("list_dir", {"path": str(sub / "x.txt")},
                                root_list=[str(troot)]) == \
        '{"error":"not_found"}'


# ---------------------------------------------------------------------------
# T15 — read-only surface, no write path
# ---------------------------------------------------------------------------

def test_read_only_no_write_surface(troot):
    src = open(os.path.join(PLUGIN_DIR, "anchor_read.py"),
               encoding="utf-8").read()
    assert "subprocess" not in src
    assert "socket" not in src
    assert "urllib" not in src
    assert "requests" not in src
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = getattr(node.func, "id", None) or getattr(node.func, "attr", None)
            if name == "open":
                modes = [a.value for a in node.args[1:]
                         if isinstance(a, ast.Constant) and isinstance(a.value, str)]
                for m in modes:
                    assert not any(ch in m for ch in "wa+x"), m
    ro = troot / "ro.txt"
    ro.write_text("readable\n")
    os.chmod(ro, 0o444)
    out = anchor_read.run_tool("read_file", {"path": str(ro)},
                               root_list=[str(troot)])
    assert "readable" in out
    os.chmod(ro, 0o000)
    out = anchor_read.run_tool("read_file", {"path": str(ro)},
                               root_list=[str(troot)])
    assert json.loads(out)["error"] == "tool_error"
    os.chmod(ro, 0o644)
