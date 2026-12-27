# M02C-01 — FRONTIER CONSULT ACCESS: DESIGN (no code)

owner: architect (design)
unit: M02C-01
status: DESIGN ONLY — no code changed in this unit (read-only identity constraint)
repo: /opt/data/plugins/hermes_router
refs read this turn: `origin/remove-swap` = 7ce8755 (M02-08 landed; the brief's 499ba55 is its parent) and
`HEAD` = 5ebb29e (`test/universal-lane-config`). Line numbers are given as **rs:NNN (HEAD:NNN)**; rs = origin/remove-swap.
anchor_exec.py differs by ±2 lines between the two refs (76+/64- between them), so every seam below is named by
FUNCTION + ANCHOR SYMBOL as well as line, and the implementation must re-grep the anchor rather than trust a number.

---

## 1. ROOT CAUSE — measured, not inferred

The frontier/anchor consult is single-shot with the host's tool schemas removed:

| site | rs (7ce8755) | HEAD (5ebb29e) | what it does |
|---|---|---|---|
| `_NEUTRAL_CONSULT_FRAME` | 378-381 | 380-383 | neutral system frame ending **"No tools are available; do not request any."** |
| system-frame replacement inside `anchored_call` | 1013-1021 | 1015-1023 | every `role=system` msg replaced with a second, INLINE copy of the same sentence (`_frame = (...)` literal at 1017 / 1019) |
| tool strip | 1022-1024 | 1024-1026 | `payload.pop("tools")`, `.pop("tool_choice")`, `.pop("parallel_tool_calls")` — comment: *"anchored calls are single-shot advisory; tool schemas are flash-lane"* |
| sanitize | 1054 | 1056 | `sanitize_consult_payload(payload)` drops every `tool`/`tool_calls` turn (427 / 429) |

Consequence: asked to look at a board or a repo file, the consult answers that it has no access — the frame tells it so
twice and the payload carries no schemas. Confirmed by reading the file this turn; the same block is what the board row
cited as `anchor_exec.py:383 / :1021-1024` (HEAD numbers for :383, rs numbers for :1021-1024).

Two facts that shape the design:
- `anchored_call` is the ONE funnel for every anchored provider call: rs:941 (PRE at rs:2668, retry at rs:1968,
  POST audit at `completion_audit.py` rs:3418, ping probes at `api/router_tools.py:436` and `api/commands_diag.py:584`).
  A change there reaches all of them, so it must be opt-in per call site, never global.
- the tools the host sends are unknown/opaque (flash-lane schemas: `terminal`, `write_file`, ...). Re-offering them to
  the anchor would hand a consultant a shell. The consult needs its OWN closed read-only tool set.

---

## 2. DECISION — option B: a bounded READ-ONLY TOOL LOOP

| | A. evidence pack (router pre-gathers) | B. read-only tool loop (**chosen**) |
|---|---|---|
| who chooses the evidence | the router, before the consult runs | the model, from the question |
| what the router must know | which file answers a question it has not read | nothing |
| calls per consult | 1 (cheap) | 1-4 (bounded) |
| failure mode | a plausible pack that misses the file → same wrong answer, now confidently sourced | a refused path / cap hit → the model answers from what it has |

**Why B.** The PRE consult's payload is a replay of the whole live conversation (`bounded_replay` rs:1829), not a named
file request — the router has no basis to pick paths: the ask is "one bounded technical question" over 12+ turns of
history. An evidence pack built by the router would have to guess, and guessing wrong returns the same "I cannot see
the boards" answer in a new shape. The owner ask names the requirement directly: *"make sure frontier has tools also
and can actually read files etc"*.

**Cost of the rejected option A.** Not money — information. An evidence pack must be assembled for EVERY consult
(all 4,096 budget scope, PRE and POST) whether or not the consult needs a file, so it pays extraction cost on every
consult and still cannot cover an unanticipated path; and the pack contents become the new silent truncation surface
(nobody can tell which evidence was dropped). B pays only when the model actually reads, and every read is logged.

**Why not "both".** B already subsumes A's only advantage (always something in the prompt): when the model reads
nothing, B costs exactly one provider call like today. A pack on top would add a second selection layer with no new
capability.

**Caps and refusals do not make B "limited" like today.** Today's limit is total (no tools. B's limit is spatial
(allowlisted roots) and finite (bytes); a consult that needs a board can get it, and when refused it is told so and
still answers.

---

## 3. LANE / SEAM

### 3.1 Which lanes the consult covers

| lane | gets tools? | why |
|---|---|---|
| **PRE higher-self consult** — `maybe_execute_anchored` rs:2458, payload build rs:2622, call rs:2668 | **YES** | this is the consult the owner quoted ("frontier pre trigger") |
| **POST audit consult** — `completion_audit.py` rs:3418 | **YES** | same frontier model, same ask shape; a POST verdict that cannot read the board is the same blind spot |
| anchor RETRY path — `retry_anchored_async` rs:1927 → `anchored_call` rs:1968 | NO | re-sends after a timeout; tool rounds multiply the timeout risk. Degrades to today's single-shot. Documented boundary, knob-free. |
| ping probes — `api/router_tools.py:436` (16 max_tokens), `api/commands_diag.py:584`, `_simple_anchored_call` rs:523 | NO | `budgets.is_probe(max_tokens)` guard keeps `apply_advisory_budget` uninterested; a ping must stay a ping |
| render / flash, aux, decision, reflex | NO | different lanes, different payload builders (out of scope; they already have their own tool surfaces) |

**The endpoint is unchanged**: the anchor_chain resolution (primary → judge → failover) is untouched — this is about
what the consult may READ, not which model is called.

### 3.2 The seam — one kwarg, one module, five edits

`anchored_call(endpoint, api_kwargs, *, timeout=300, tools_enabled: bool = False)` — a new KEYWORD-ONLY parameter,
default **False**. Default False ⇒ today's code path verbatim (frame = `_NEUTRAL_CONSULT_FRAME`, pops run) ⇒
byte-identical payload for every existing caller. The two consult call sites pass
`tools_enabled=anchor_read.enabled()`; the other four callers pass nothing.

Edits (all named, all in `anchor_exec.py` + one new module + `completion_audit.py`):

| # | file:line (rs) | edit |
|---|---|---|
| E1 | new `anchor_read.py` | allowlist + 3 read-only tool schemas + dispatch (see §4) |
| E2 | `anchor_exec.py` rs:378-381 | add `_NEUTRAL_CONSULT_FRAME_TOOLS` constant next to `_NEUTRAL_CONSULT_FRAME` (§5.4 text) |
| E3 | `anchor_exec.py` rs:1013-1021 | collapse the INLINE duplicated `_frame` literal onto the constants; pick `_NEUTRAL_CONSULT_FRAME_TOOLS` when `tools_enabled` else today's string (identical bytes) |
| E4 | `anchor_exec.py` rs:1022-1024 | pops become conditional: `if not tools_enabled: pop tools/tool_choice/parallel_tool_calls` else `payload["tools"]=anchor_read.TOOL_SCHEMAS; payload["tool_choice"]="auto"` (parallel_tool_calls STAYS popped — one call per round) |
| E5 | `anchor_exec.py` rs:941 | signature + the loop (§6); `sanitize_consult_payload` (rs:1054) still runs ONCE on the opening payload, BEFORE tools are attached — tool rounds are built by `anchor_read.next_round_payload()` and never re-enter the sanitizer (it would delete the evidence) |
| E6 | `anchor_exec.py` rs:2668, `completion_audit.py` rs:3418 | pass `tools_enabled=anchor_read.enabled()` |

The loop lives INSIDE `anchored_call`, below the existing fail-open wrapper, and returns the same 4-tuple
`(content, cost, pt, ct)` with **sums across rounds** — no caller signature changes, no new return shape.
`_bounded = apply_advisory_budget(bounded_replay(...))` (rs:2622) is untouched.

---

## 4. READ ALLOWLIST — `anchor_read.py`

### 4.1 Tools offered (closed set of 3; no shell, no write, no network, no glob)

| tool | args | returns |
|---|---|---|
| `read_file` | `path` (str), `offset` (int lines, default 1), `limit` (int lines, default 200) | up to `max_bytes_per_call` of text; if cut: tail line `[truncated: N of M bytes — use offset/limit or grep]` |
| `grep` | `pattern` (str, literal substring — no regex), `path` (str, file or dir), `max_matches` (int, ≤40) | lines `path:lineno: text` (each ≤400 chars) |
| `list_dir` | `path` (str) | names + sizes, ≤200 entries, `[+N more]` marker |

Deliberately absent: `glob`, `terminal`, `write_*`, `http`, `read_url`. Every extra tool is another refusal surface
and another schema in the prompt (G-SIMPLE-AS-FUCK).

### 4.2 Allowed roots (default value of `anchor_chain.consult_tools_roots`)

```
/opt/data/tmp/router            unit artefacts + boards booked here
/opt/data/projects              project docs, .workflow/, RECONCILIATION reports
/opt/data/plugins/hermes_router the repo under design (source, docs, tests)
/opt/data/profiles              boards: <profile>/workflows/wf_router/{STATE,LANES}.json, LEDGER.jsonl, skills/
```

Literal directory paths only — no globs, no `..` escapes. Everything else (e.g. `/opt/data/.env`, `/opt/data/tmp/*.jsonl`,
`/opt/data/workspace-*` agent scratch, `/etc`, `/root`, the VPS, any URL) is outside the allowlist by default. An
operator who wants a workspace adds it to the list; it is config, not code.

### 4.3 DENY list — checked FIRST, on BOTH the requested and the resolved path

Because `/opt/data/profiles` holds every profile's `config.yaml` (API keys) and `memories/`, an allowlist alone is a
secret-disclosure surface. Deny wins over allow:

- basename matches: `config.yaml`, `config.yml`, `.env`, `.env.*`, `*.key`, `*.pem`, `*.p12`, `id_rsa*`,
  `*secret*`, `*credential*`, `*token*`, `hermes-router-*.json`
- any path SEGMENT in: `memories`, `sessions`, `.ssh`, `.git`, `secrets`, `node_modules`, `__pycache__`, `cache`
- symlinks: `os.path.realpath()` the requested path, re-check BOTH allow and deny on the resolved target (a symlink
  inside an allowed root cannot escape it)
- files with a NUL byte in the first 4 KB → `{"error":"not_text"}` (no binary smuggling)

### 4.4 Refusal contract (one JSON object per tool result, never an exception)

| situation | tool result | existence oracle? |
|---|---|---|
| outside allowlist, or deny-matched, or symlink escape | `{"error":"path_not_allowed"}` | NO — refused paths never say "does not exist" |
| inside allowlist, missing | `{"error":"not_found"}` | fine, caller is inside the allowed surface |
| inside allowlist, directory where a file was asked (or vice versa) | `{"error":"is_directory"}` / `{"error":"not_a_directory"}` | fine |
| binary / NUL bytes | `{"error":"not_text"}` | fine |
| unknown tool name / malformed args | `{"error":"unknown_tool"}` / `{"error":"bad_args","detail":...}` | fine |
| tool raises (any) | `{"error":"tool_error","detail":"<type>: <160 chars>"}` | fine |

A refusal is a tool RESULT, never a failed consult: the model sees the error string and is expected to proceed
(the frame says so, §5.4). Paths are echo-truncated to 300 chars in every message.

---

## 5. KNOBS — names, defaults, declare sites

All six live under `anchor_chain.` so they answer to the anchor lane's own block and inherit `anchor_chain.enabled`.
Declared in `core/schema.py` **inside `_GROUPED_KEYS`** (`:276` onward) — measured: every existing `anchor_chain.*` row
lives in `_V1_KEYS` (`:210-234`, `anchor_chain.caps` is the last one at `:234`), and appending five more rows there
would move the `len(_V1_KEYS) == 127` pin at `tests/config/test_m23_grouped_schema.py:152`. The grouped block is where
new keys go (33 grouped rows carry no `legacy_of`, so a fresh key needs none). Nothing is removed from the v1
inventory: the pin stays at 127 and only `len(SCHEMA)` grows (127 + 77 + 6).

| knob | type | default | clamp | role |
|---|---|---|---|---|
| `anchor_chain.consult_tools_enabled` | bool | **False** | — | **THE OFF-SWITCH.** False ⇒ today's payload byte-identical |
| `anchor_chain.consult_tools_roots` | list[str] | the 4 roots in §4.2 | non-list/empty ⇒ default roots; each must be an absolute existing dir or is ignored | spatial limit (load-bearing) |
| `anchor_chain.consult_tools_max_rounds` | int | 3 | 0-6; 0 ⇒ effectively off | provider calls = rounds + 1 answer call |
| `anchor_chain.consult_tools_max_bytes_per_call` | int | 16384 | 1024-65536 | per tool result byte cap |
| `anchor_chain.consult_tools_deadline_s` | int | 180 | 30-600 | wall clock for the read phase |
| `anchor_chain.consult_tools_max_usd` | float | 0.25 | 0.0-5.0; 0.0 = no extra ceiling (daily cap only) | per-consult spend ceiling |

Declare/regeneration chain (each is a hard test pin — miss one and CI is red):
1. `core/schema.py` `_GROUPED_KEYS` — six `_k(...)` rows (use the 3-arg form for the plain ones; `roots` as
   `_k("anchor_chain.consult_tools_roots", list, [...], nullable=True)` so an empty profile value is not a load error).
2. `python3 scripts/gen_config.py --emit-example` ⇒ regenerates `config.example.yaml` (pinned by
   `tests/config/test_canonical_config_example.py`; `--check` is the drift gate).
3. `plugin.yaml` `anchor_chain` dict description (line 80-82) — append the six key names to the key list in the
   description text (the anchor_chain entry is a `dict` in config_schema; nested keys are documented there, not as
   scalars — precedent: `max_history_turns`, `failover` appear only in schema.py + example).
4. `api/commands_config.py` `_knob_whitelist` — add the six with `lane: "A"` (precedent `consult_post_min_turns`
   at `api/commands_config.py:152` is lane "C" because it is a top-level `consult_*` key; `anchor_chain.*` keys are
   lane "A"). Only the bool and the ints need `min`/`max`; `roots` is list-typed and is operator-edited in config.yaml.
5. `docs/lanes.md` — the anchor lane section: one paragraph under the existing anchor behaviour block (line ~52).
6. Reads go through the plugin's single accessor (`config_access.router_section()` / the `anchor_chain` sub-block,
   as `_anchor_chain_block()` does at rs:386) — never a raw file read — so `tests/config/test_m25_02_no_undeclared_key_reads.py`
   is satisfied by (1).

---

## 6. CAPS — exact behaviour at each cap

| cap | value | enforced where | at cap |
|---|---|---|---|
| tool rounds | `consult_tools_max_rounds` = 3 | loop counter in `anchored_call` | **the next call is made with `tools` removed** + a user line `[consult tool budget exhausted — answer now from the evidence you have]`; that answer call is the last. Never refuse: an answer is always produced. |
| provider calls | derived = rounds + 1 (≤4) | loop | same as above |
| bytes per tool result | `consult_tools_max_bytes_per_call` = 16384 | `anchor_read` return | **truncate** with the explicit marker line (read_file) or `[+N more]` (list_dir/grep). Real total on disk is reported so the model can re-read with offset. |
| bytes per consult (evidence) | derived = rounds × per-call = 49,152 B (~12K tokens) | by construction | nothing extra to enforce |
| read wall clock | `consult_tools_deadline_s` = 180 s | checked before each round | stop offering tools; go straight to the answer call with the remaining per-call timeout |
| tool execution | `TOOL_EXEC_TIMEOUT_S = 10` (constant, not a knob) | `signal.alarm`-free: size checks + streaming read with a monotonic deadline | `{"error":"timeout"}` tool result; loop continues |
| spend | `consult_tools_max_usd` = 0.25 + `anchor_chain.daily_cap_usd` | before each round (formula §7) | stop offering tools; answer call only if it still fits, else return whatever content exists |
| input tokens | existing `bounded_replay` `max_input_tokens` (120,000, rs:1829 block) | unchanged | truncation as today |

Truncate vs refuse is a policy line, not a per-cap accident: **oversize ⇒ truncate (the model can re-read a slice);
out-of-bounds ⇒ refuse (allowlist); out-of-budget ⇒ stop and answer** (never a silent refusal).

---

## 7. COST HANDLING

**One consult = one budget unit.** `consult_budget.py` counts consults per task (`max_per_task` 1 per leg, POST floor
4 turns). The loop runs INSIDE one `anchored_call`, so the PRE consult is still ONE consult; `consult_budget.py` is
NOT touched. This is load-bearing: the per-task cap was added because the lane produced 2,709 rows over 223 asks —
tool rounds must not reopen that door, and they don't, because they do not pass through the consult gate.

**Token accounting.** Each round returns `(content, cost, pt, ct)`. The loop sums: `cost_total`, `pt_total`, `ct_total`
and returns them in the existing 4-tuple. `maybe_execute_anchored`'s single `anchor_chain.record_spend(cost)` (rs:2803)
and single `usage_ledger.record_tokens(lane="anchor", ...)` (rs:2826) then record the WHOLE consult with its true
aggregate. **No record inside the loop** — recording per round plus the caller's existing write would double count
(that trap is named here because `anchor_exec.py:1304` already has a second `record_spend` site on another path).

**Per-round ceiling formula** (checked before round k, inside the loop):
```
spent_so_far = sum(usage_cost_from_response(r) for r in rounds_so_far)   # rs:331
today        = anchor_chain.today_spend()                               # ledger truth, excludes this consult
if consult_tools_max_usd > 0 and spent_so_far + est_next_round > consult_tools_max_usd: stop_tools()
if daily_cap_usd > 0 and today + spent_so_far + est_next_round > daily_cap_usd:        stop_tools()
```
`est_next_round` = `estimate_tokens_from_payload(next_payload)` priced by `usage_cost_from_response`'s own pricing
helper (rs:331) — the same estimator M50-08 cited. `stop_tools()` = set `tools_enabled=False` for the remaining loop:
the answer call still runs (it is the cheap one, `advisory_max_tokens` once), then the loop ends. If even the answer
call does not fit the daily cap, the loop returns the best content it has, or `None` → today's fail-open
(`cap_blocked` / flash passthrough) applies unchanged.

**Where the money actually goes.** Tool rounds are capped at `max_tokens = min(advisory_max_tokens, 2048)`
(`TOOL_ROUND_MAX_TOKENS`, a constant) because a tool-call round emits a small JSON call, not prose; the full
`advisory_max_tokens` (floor 48,000, rs:1255/ADR) is paid ONCE, on the answer call. Worst case per consult at $3/M in
/ $15/M out: opening ≈ $0.01, 3 tool rounds ≈ 3 × (0.012 in + 0.03 out) ≈ $0.13, answer ≈ today's cost. That is why
the default ceiling is 0.25 USD and why it is not 0.0.

**Observability.** `logger.info("anchor_consult_tools rows=%d".format(...))` line
`anchor_consult_tools rounds=%d calls=%d evidence_bytes=%d refused=%d est_cost=%s max_usd=%s` (one line, per
consult) + the existing `anchor_consult_ok` line keeps its shape. Optional telemetry event
`anchor_tool_refusal` on the PRE channel when a path is refused (`pre_pov_projection` precedent rs:2780).

---

## 8. FAILURE / DENY PATHS — the advisory always completes

| what breaks | what the consult returns | turn outcome |
|---|---|---|
| tool returns an error (any §4.4 row) | error string as the tool message; model continues | consult completes |
| path refused (outside allowlist, deny-matched, symlink escape) | `{"error":"path_not_allowed"}` | consult completes |
| file missing / binary / timeout | `not_found` / `not_text` / `timeout` | consult completes |
| round cap hit | tools removed, one final "answer now" call | consult completes |
| deadline hit | same as round cap | consult completes |
| provider 400 on a tool round (a lane that rejects `tools`) | loop catches, retries ONCE with `tools` stripped (`_minimal_consult_payload` rs:496 path, existing R34-9b recovery), counting that retry as a round | consult completes |
| provider 5xx / timeout on a tool round | loop ends; best content so far returned; if none → today's `_recover_empty_consult` ladder (rs:862) unchanged | consult completes, flash passthrough if empty |
| ANY exception anywhere in the loop | caught (fail-open, `anchor_exec` never raises); return opening-round content or `None` | consult completes, same failure path as today |

Invariants the implementation must keep: (a) no new exception escapes `anchored_call`; (b)
`tools_enabled=False` path is byte-identical to today's payload (diffable assertion in the tests); (c) a refused path
never reveals existence; (d) the loop never writes anything (no bounded-replay mutation, no config, no ledger until
the caller's single write).

---

## 9. TEST LIST (for M02C-02; assertions named, files follow the existing layout)

New file `tests/routing/test_m02c_01_consult_tools.py` (mock transport only — no live calls; `conftest.py` zero-egress
guard applies), plus extensions:

| # | test | assertion |
|---|---|---|
| T1 | `test_tools_off_payload_byte_identical` | with `consult_tools_enabled=false`: payload handed to the provider has NO `tools`/`tool_choice`/`parallel_tool_calls`; `messages[0]["content"] == _NEUTRAL_CONSULT_FRAME`; `json.dumps(payload, sort_keys=True)` equals the payload captured before the change (golden string pinned in the test) |
| T2 | `test_tools_on_payload_shape` | with the knob on: `payload["tools"]` is the 3 schemas with `read_file`/`grep`/`list_dir` only; `tool_choice == "auto"`; `parallel_tool_calls` absent; `messages[0]["content"] == _NEUTRAL_CONSULT_FRAME_TOOLS` and does NOT contain `No tools are available`; sanitize ran once before attach |
| T3 | `test_tool_loop_reads_then_answers` | round 1 returns `tool_calls[read_file]`; `anchor_read.run_tool` is called with the allowlisted path; round 2 sees a `role="tool"` message with the file text; final content is returned; `calls == 2`, `cost/pt/ct` are the SUMS of both rounds |
| T4 | `test_allowlist_refusal_is_error_string_not_exception` | `path=/etc/passwd`, `path=/opt/data/.env`, `path=/opt/data/profiles/conductor/config.yaml`, and a symlink inside an allowed root pointing at `/opt/data/.env`: all four return exactly `{"error":"path_not_allowed"}`, no exception leaves `run_tool`, and the loop still completes the consult |
| T5 | `test_deny_checked_before_allow` | a file named `secret_notes.md` INSIDE `/opt/data/projects` is denied even though its root is allowed |
| T6 | `test_cap_hit_truncates_and_answers` | a 100 KB file read with the default cap returns exactly `max_bytes_per_call` bytes + the `[truncated: N of M bytes ...]` marker; after `consult_tools_max_rounds` tool rounds the next call carries NO `tools` key and the exhaust line; the consult still returns content |
| T7 | `test_deadline_hit_stops_tools` | monkeypatch the clock: elapsed ≥ `consult_tools_deadline_s` before round 2 ⇒ round 2 is tools-off, consult completes |
| T8 | `test_cost_accounting_single_ledger_write` | with 3 rounds: `anchor_chain.record_spend` called ONCE per consult with the summed cost; `usage_ledger.record_tokens` called ONCE with summed tokens; `anchor_consult_tools rounds=2 calls=3` in the log; `consult_budget` unchanged (`max_per_task` still 1 row per consult) |
| T9 | `test_usd_ceiling_stops_tools` | `consult_tools_max_usd=0.01`, a round priced at 0.02 ⇒ the next round is tools-off and the answer call still runs (or the loop returns best content) |
| T10 | `test_daily_cap_still_blocks_with_tools_on` | `today_spend + est > daily_cap_usd` ⇒ loop never opens: `cap_blocked` path unchanged (no tools call at all) |
| T11 | `test_tool_loop_never_raises` | provider raises in round 2; `run_tool` raises; `sanitize_consult_payload` raises → `anchored_call` returns `(None, cost, pt, ct)` or best content, never raises |
| T12 | `test_probe_and_retry_sites_stay_single_shot` | `_simple_anchored_call`, `retry_anchored_async`, `api/router_tools.py:436`, `api/commands_diag.py:584` call `anchored_call` with `tools_enabled` defaulted False ⇒ their payload has no `tools` (ast-level or call-arg assertion) |
| T13 | `test_knob_declared` | the six keys present in `core.schema.SCHEMA`, in `config.example.yaml` (`gen_config --check` rc 0), in `_GROUPED_KEYS` (not `_V1_KEYS`: `len(_V1_KEYS) == 127` unchanged), and in `api/commands_config._knob_whitelist` lane "A" |
| T14 | `test_unknown_tool_and_bad_args` | `run_tool("terminal", {})` with the flash lane's schemas present → `{"error":"unknown_tool"}`; `read_file` with no `path` → `{"error":"bad_args"}` |
| T15 | `test_read_only_no_write_surface` | `anchor_read` module exposes no write/open-for-write path (grep-level: no `"w"`/`"a"` mode, no `subprocess`, no `socket`), and `read_file` on a read-only file works while a read-protected file yields `tool_error` |

Gate-free bonus: T1 + T6 are the falsify pair — flip the knob default to True and T1 must go red (the byte-identical
pin bites); strip the allowlist check and T4 goes red.

---

## 10. EDGE CASES (named before the happy path — G-EDGE-CASE-FIRST)

1. **The board is bigger than the cap** — `wf_router/STATE.json` is 148 KB today: a bare `read_file` returns a 16 KB
   prefix that may not contain the row asked about. Mitigation: the frame says to use `grep` first on files > cap
   (and `grep` returns ≤40 lines with line numbers, so an offset read follows). If the model still answers from the
   prefix, the answer is wrong-but-cited — acceptable, and logged (`evidence_bytes`).
2. **A symlink inside an allowed root** pointing at `/opt/data/.env` (the profiles tree has co-located configs) —
   realpath both allow and deny check on the resolved target (§4.3).
3. **The provider rejects `tools`** (a lane/model without function-calling) — one retry with tools stripped, counted
   as the final round (§8 row 6); never a failed consult.
4. **Tool call ids and the sanitizer collide** — `sanitize_consult_payload` deletes `tool` roles; if it ever ran on a
   tool round the provider would 400 on `tool_call_id` with no matching result. Tool rounds bypass the sanitizer by
   construction (§3.2 E5).
5. **Two tool calls in one round** (a provider ignoring `parallel_tool_calls` absent) — execute at most 2 and close
   the rest with `{"error":"dropped_parallel_call"}` so every id has a matching result.
6. **The consult is retried after a timeout** — the retry path is single-shot (§3.1); evidence gathered in the failed
   attempt is NOT carried. Stated boundary.

---

## 11. FUTURE PROJECTIONS (1mo / 6mo / 1yr)

- **1 month** — knob default remains OFF on all 11 profiles until the owner flips it on conductor (the measured
  config: `anchor_chain.primary = nous://frontier`, `reasoning_effort=max`). Expect the refusal count per consult to
  be non-zero in the first week (the model will try `terminal` or a path outside the roots) — that metric is the
  signal that the frame is being read.
- **6 months** — two pressures: (a) `consult_tools_roots` list grows per-profile (each profile wants its own
  `skills/` readable) → the list stays config, no code change; (b) a second consumer (POST audit) will want the same
  evidence trace in the ledger. The evolution path: the `anchor_consult_tools rounds=... refused=...` line is already
  emitted, so an evidence audit trail is a read-side change, not a payload change.
- **1 year** — the seam (`tools_enabled` kwarg + `anchor_read` module) is the place a READ tool for the render lane
  would plug in — a second adapter on the same allowlist, no fork of `anchor_read`. If the frontier model starts
  requesting `glob` or line-range grep, the answer is one more entry in `TOOL_SCHEMAS` + one dispatch branch; if the
  allowlist rule is ever wrong, it is data (the roots list), not code.

---

## 12. IMPLEMENTATION PHASES (coder starts at phase 1 — G-IMPLEMENTABLE)

1. `anchor_read.py` + `tests/routing/test_m02c_01_consult_tools.py` T4/T5/T6/T14/T15 (module standalone, no wiring).
2. `core/schema.py` six `_k` rows + `gen_config --emit-example` + `plugin.yaml` description + `_knob_whitelist` + T13.
3. `anchor_exec.py` E2/E3/E4 (frame constants + conditional pops) + T1/T2 (byte-identical pin must pass FIRST).
4. `anchor_exec.py` E5 loop + sums + ceiling + T3/T7/T8/T9/T11.
5. `anchor_exec.py` rs:2668 + `completion_audit.py` rs:3418 wiring + T10/T12.
6. `docs/lanes.md` paragraph; run `baseline_check.py` (failure-set equality, not "0 failed"), `docs_drift_check.py`,
   `gen_config.py --check`.

---

## 13. DECISION LOG

| D | decision | trade-off |
|---|---|---|
| D1 | Tool loop (B), not evidence pack (A) | 1-4 provider calls instead of 1; in exchange the model reads what it needs and every read is logged |
| D2 | Opt-in kwarg on `anchored_call`, default False | retries and probes stay single-shot; the retry path loses tool access after a timeout (accepted) |
| D3 | Tools attach AFTER sanitize; tool rounds never re-enter sanitize | the sanitizer is text-only hygiene (R34-9a); re-running it would delete the evidence it just gathered |
| D4 | One pre-existing ledger write, sums returned in the 4-tuple | no per-round visibility in `usage_ledger` (only in the log line); in exchange no double count and no aggregator change |
| D5 | Allowlist in DEFAULT-FALSE code, roots in config | 128-bit risk of `/opt/data/profiles` exposure closed by the name/segment deny list; an operator can widen roots without code |
| D6 | Deny beats allow, realpath before check | slightly slower tool calls; no symlink escape |
| D7 | Six knobs (3 load-bearing: enabled/roots/max_rounds; 3 adjustable: bytes/deadline/usd) | more surface than zero knobs; every one is a ceiling a reviewer can point at |
| D8 | Answer-call fallback on every cap | +1 provider call at cap; guarantee that a consult never dies silently |
| D9 | Place keys in `_GROUPED_KEYS`, not `_V1_KEYS` | nothing removed from the v1 inventory; the 127 pin does not move |

## 14. OPEN ITEMS

1. The "boards" the frontier was asked about are not a single path — the four roots in §4.2 cover `wf_router`
   `STATE.json`/`LANES.json`/`LEDGER.jsonl` (measured 148 KB / 1.5 KB / 56 KB on disk), `/opt/data/tmp/router`
   artefacts, `/opt/data/projects/*` and the repo. If the owner's boards live elsewhere (e.g. `/opt/data/workspace-*`),
   that is a roots list edit, not a design change.
2. `consult_tools_roots` is a LIST in the schema; `api/commands_config.py` has no list-typed precedent in the
   whitelist (only int/bool/str). If the /router control-lane setter rejects lists, the knob stays config-file-only
   (lane "A", not whitelisted) — M02C-02 to confirm and state which.
3. `consult_budget` docstring drift (`consult_budget.py:158-165` says "default 3" for `consult_post_min_turns`,
   code and plugin.yaml say 4) is pre-existing and OUT OF SCOPE here — noted so the next reader does not think the
   tool loop caused it.
