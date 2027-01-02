# Operator Guide

hermes-router augments a Hermes agent with three optional lanes — an
**uncensored render lane** (shadow), a **frontier lane** (higher-pre consult +
higher-post completion audit), and a **decision advisory lane** (decision, dark
by default) — plus a routing brain that decides per turn whether a lane should
fire. This guide covers install, verify, diagnose, and upgrade. Architecture:
`docs/architecture.md`. Lane reference: `docs/lanes.md`. Emit contract:
`docs/EMIT-SPEC.md`. Mechanisms: `docs/mechanisms.md`.

## Install

1. Copy (or clone) this repo into the target profile's plugin directory:
   `<profile>/plugins/hermes_router/`.
2. Ensure the profile `config.yaml` has a `hermes_router:` block (a missing
   block = safe defaults, router ON for the frontier lane). The legacy
   `uncensored_router:` section still resolves; canonical `hermes_router:`
   wins (`router_control` dual-writes).
3. Provide provider credentials as environment variables or in the profile
   `.env` (matching `plugin.yaml requires_env`):
   - `VENICE_API_KEY` — uncensored render endpoint (or OpenAI-compatible)
   - `OPENROUTER_API_KEY` — frontier anchor endpoint (`openrouter://` scheme)
   - `MINIMAX_API_KEY` — optional aux LLM for semantic stage-2 classification
   - (`NOUS_API_KEY` is a legacy providers entry (`providers.nous.key_env`); it
     is not in `requires_env`. Configure it only if you use a `nous://` anchor.)
4. Restart the gateway for the profile:
   `/command/s6-svc -r /run/service/gateway-<profile>`.
5. Verify: from the agent's Telegram surface, send `/router` — it replies with
   live status (lanes, level, endpoints). Slash commands work on the chat
   surface only, not the API surface.

Minimal config (frontier lane only):

```yaml
hermes_router:
  anchor_chain:
    primary: openrouter://<model-id>
  debug_banner: 1        # bool or 0..3 (developer verbosity); per-lane emit is the display knobs below
```

The uncensored lane is opt-in: it fires only when its endpoints/keys are
configured AND `pre_render_enabled` (or the legacy path) is armed; the
per-lane display knobs default `off`.

## What "working" looks like

- Frontier consults append a one-line BANNER/1 line to the delivered turn:

  ```
  **HERMES-ROUTER BANNER/1** · **higher-self (frontier)** · pre-check · anthropic/claude-sonnet-5.5 @ shim/frontier · tok 1465/16603 · $0.1690
  ```

  Every billed call shows one — if a consult ran, you will see its banner.
- This is the **no-swap** contract: the main body ships byte-identical. Lane
  display is appended AFTER it and controlled by the per-lane display knob
  (`render_display`, `decision_advisory_display`, `frontier_consult_display`;
  values `off | banner | render`, default `off`). With `off` (default) there
  is no visible router marker in the body; provenance lives in the route log,
  not the message. With `render` the appended block shows the exact material
  the lane injected (`lanes/uncensored/lane.read_lane_material:108`, turn-bound) — never
  truncated, no length knob. A turn that injected several blocks on one lane
  accumulates up to 4 blocks / 4000 chars and renders each block.
- Route decisions log to the route log (default `<profile>/uncensored-router.log`,
  legacy `/tmp/uncensored-router-<profile>.log`), one event per line:
  - `anchor_route_fired lane=… reason=…` (PRE consult dispatched)
  - `anchor_budget_retry model=… finish=length max_tokens_from=… max_tokens_to=…`
    then `anchor_budget_retry_recovered` / `_empty` / `_skipped reason=ceiling`
    (an emptied finish=length consult bought one larger-allowance retry)
  - `completion_audit_gate ok=True closure=True` (POST audit dispatched)
  - `route_fired_no_stash pattern_groups=…` (uncensored render path)
  - `audit_gate_skip reason=…` (gate considered and skipped — normal)

## What "failed open" looks like

Fail-open is silent by design — the turn always delivers. Signs to check:

- **No banner after a consult-shaped turn:** grep the route log for
  `dispatch_error` / `anchor_route_failed`. Ledger
  (`<profile>/hermes-router-spend.json`) shows whether a call was billed.
- **`anchor_route_failed reason=key_unavailable`:** credential missing from
  env AND profile dotenv. Fix the key; no restart needed for config reads.
- **`render_refusal` flag / empty render:** the uncensored provider declined;
  the retry ladder escalates then fails open. Check provider status; the
  backoff ledger (`hermes-router-backoff.json`) appears only after repeated
  anchor failures.
- **Slow turns (~45s):** sync completion audit in progress. Tune
  `complexity.audit_sync_seconds` (0 disables sync, falls back to the
  next-turn async path).

## Knobs that matter

| Knob (config.yaml) | Default | Meaning |
|---|---|---|
| `debug_banner` | false (code default level 1 when unset) | developer verbosity: accepts bool (true→1/false→0) or 0..3 (`debug_banner.py:91`); distinct from the per-lane display knobs |
| `complexity.level` | 0/2 | 0 = manual only, 2 = auto |
| `complexity.audit_mode` | complex | POST audit: off / complex / always |
| `complexity.audit_sync_seconds` | 45 | sync consult budget; 0 = async |

### Knob reference — lane display & render

| Knob | Default | Effect |
|---|---|---|
| `render_display` | `off` | uncensored lane emit level: `off | banner | render` |
| `decision_advisory_display` | `off` | decision lane emit level: `off | banner | render` |
| `frontier_consult_display` | `off` | frontier lane emit level: `off | banner | render` |
| `audit_anticipate_display` | `off` | audit-anticipate lane emit level: `off | banner | render` |
| `pre_render_enabled` | false | arm PRE render + POST assimilation (fail-closed: unset/unreadable = off) |
| `pre_render_injection` | `system` | channel for the injected render — system only (the tool/user arms are gone; the value is accepted for compat and ignored) |
| `pre_render_ceiling_s` | 45.0 | wall ceiling (seconds) for one PRE render; clamped to 165 |
| `pre_render_prompt_chars` | 12000 | injected render body ceiling in chars (head+tail) |
| `render_history_chars` | 4000 | conversation-history block ceiling for the render prompt; 0 = off |
| `render_prev_chars` | 0 (off) | prior-render material block ceiling; 0 = off (read directly from the section) |
| `unc_template` | false | append the RENDER/1 render contract block to the render payload (read directly from the section) |
| `unc_lane_tools` | 0 | max unc-lane tool-loop steps (`lanes/uncensored/tools.run_loop:406`); 0 = off |
| `unc_lane_tools_workdir` | `/opt/data/tmp/unc_tools` | root dir for unc-lane tool workdirs |
| `unc_lane_tools_output_chars` | 4000 | per tool-result truncation limit |
| `post_banner_cap_per_run` | 3 | max POST banners per run |
| `pov_mode` | `auto` | POV mode for consults: auto or explicit |
| `decision.midturn` | `off` | decision MID mode: `off | shadow | on` |
| `uncensored_router.*` | `{}` | legacy config block alias; canonical `hermes_router:` wins |

Display values are one closed vocabulary: `off` = nothing for the lane,
`banner` = banner line only, `render` = complete framed block with the banner
line at bottom. Any unknown value (including retired `pointer`/`parallel`)
resolves to `off`. There is no render length knob — `render` shows the complete
injected material.

Config edits are read live per dispatch. Plugin `.py` changes require a
gateway restart.

## Upgrade

1. `git pull` (or copy) the new tree into each profile's plugin dir.
2. Restart each gateway.
3. State sidecars are forward-compatible JSON keyed by profile; old ledgers
   load, unknown fields are ignored. No migration step has been required
   through v6.30.0 — if a future version needs one, its CHANGELOG entry will
   say so explicitly.

## Manual lane controls (per turn, chat surface)

- `anchor this` — force a frontier consult on this turn.
- `skip anchor` — bypass all routing for this turn.

## Gated suite runs (the suite is polled, never waited on)

A full-suite run takes 6–10 minutes. Never run it in the foreground of an
agent turn — a blocking wait outlives the turn and the session is killed with
the work verified-but-uncommitted. Use the detached gate:

```
bash scripts/gate.sh                 # returns in ~1s: PID=… / LOG=… / JUNIT=…
bash scripts/gate.sh --status <LOG>  # RUNNING | DONE | TIMEOUT
```

`--status` on `DONE` prints the pytest summary line and then the
baseline comparison against `tests/baseline_failures.txt`:

```
BEYOND_BASELINE=<n> <ids>     # reds nobody pinned -> REGRESSION
MISSING_REQUIRED=<n> <ids>    # pinned reds now green -> DRIFT
VERDICT=EQUALS_BASELINE|REGRESSION|DRIFT
```

Commit only on `VERDICT=EQUALS_BASELINE`. The run is bounded by
`GATE_TIMEOUT` (default 1800s) and writes under `GATE_DIR` (default
`/opt/data/tmp/gate`); `--status` exits 0/1/3 for equal/regression/drift, so
a shell can gate on it directly. `tools/baseline_check.py` remains the
authoritative gate for the full pin semantics (reason= / expect= signature
matching); `gate.sh` is the pollable set-equality view of the same file.

## Known limitations

- Sentinel markers are string-matched; injected text can forge them to
  suppress routing (see SECURITY.md).
- No concurrency stress coverage yet: parallel sessions on one profile are
  serialized by the gateway, but sidecar locking is untested under synthetic
  parallelism.
- In-process stash is lost on gateway bounce (`completion_audit._PENDING`,
  `assimilation._LAST_ACCEPTANCE`); next turn simply has no verdict.
- The battery (`benchmarks/`) is a live canary harness, not part of CI.
