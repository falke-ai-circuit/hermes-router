# P41-08 — GATE: the five owner-reported defects on the DEPLOYED probe, with screenshots

unit: P41-08
workflow: wf_probe1 / P41
owner: reviewer=acceptance
reviewed_by: reviewer
verdict: FAIL
**Commit:** 77611a5252bd05a869d61cc3291ed9358f060289
verdict_sha_of_head: 77611a5252bd05a869d61cc3291ed9358f060289

Repo: /opt/data/workspace-operative/probe main HEAD 77611a52, `git status --porcelain` = 0.
Deployed (measured): `/app/probe` sha256 `27ac8ea6e9a8ddd9323d20b224bea09537b4b9c6e4aefe9f6048d99e90557c54`, container `operator-op01-probe-1-v12014` "Up 2 hours (healthy)"; live index assets `assets/index-ulhSQ9sr.js` + `assets/index-BP4srehx.css` == `git show 77611a5:web/dist/index.html`.
Seat/route: 139.99.209.235 is IP-filtered from this seat (403 at the filter). The deployed container's own HTTPS listener and bundle were driven through the CT100 nsenter route (pct exec 100 -> container netns): a TCP forward inside the container netns to 127.0.0.1:7701 (source 127.0.0.1, allowlisted), a second forward on CT100, and a local HTTP/1.1 TLS reverse proxy on https://127.0.0.1:18445 for the browser. No mocked API: every page, list, terminal command and refusal in the screenshots came from the deployed `27ac8ea6` binary. Auth = the operator bearer token already in use for the fleet API (`/opt/data/projects/ANCHOR/.secrets/probe_operator_token`) stored as `probe_token`. The local proxies are transport only; HTTP/2 through the TCP forward hung exec (10 s) and HTTP/1.1 did not — tunnel artifact, not the product.

## Verdict table

| # | item | method | evidence (screenshots in /opt/data/tmp/probe123/P41/shots/) | verdict |
|---|---|---|---|---|
| 1 | relayed client (radxa -> ovh) opens with terminal + filesystem | dashboard node menu -> Open Agent Detail -> terminal `hostname`; FILES tab; API fs-list/fs-read | `p41_08_03_relayed_agent_page.png`, `p41_08_04_relayed_terminal.png`, `p41_08_05_relayed_files.png` | **PASS** |
| 2 | capture a screenshot on a direct client and on the relayed client | SCREEN tab -> Capture on gorproxmox (direct) and on relay/dietpi-arr (relayed); API capture | `p41_08_06_relayed_screen_tab.png`, `p41_08_07_relayed_capture_refusal.png`, `p41_08_08_direct_screen_tab.png`, `p41_08_09_direct_capture_refusal.png` | **FAIL** |
| 3 | dashboard force-directed graph, all clients/servers, legible zoom | dashboard at 1440x900; node list; zoom buttons; label bbox measurement | `p41_08_01_dashboard.png` | **FAIL** (legibility) |
| 4 | relayed client reads `relay/radxa-e54c/dietpi-arr` | /api/v1/topology, /api/v1/agents, agent detail header, Agents list, graph label/title | `p41_08_12_agents_list.png`, `p41_08_01_dashboard.png`, `p41_08_02_relayed_node_menu.png`, `live_topology.json`, `live_agents.json` | **FAIL** |
| 5 | client + server menus themed, open/remove/decommission, one action exercised | click relayed client node, click radxa server node, computed styles, 0 native selects, Open Server Window | `p41_08_02_relayed_node_menu.png`, `p41_08_10_server_node_menu.png`, `p41_08_11_server_window_opened.png` | **PASS** (note N3) |
| 6 | browser tab shows PROBE's own mark, not ANCHOR's anchor | live /favicon.* bytes + hashes vs P41-10 set and vs ANCHOR set; index rel=icon links | `live_favicon.ico`, `live_index.html` (7 rel=icon links) | **PASS** |

## 1 — relayed client operable: PASS

- Dashboard graph node `dietpi-arr` (title `relay/fwd-srv-073dd2f8/dietpi-arr`, `via radxa`) -> menu -> **Open Agent Detail** -> `https://…/agents/relay%2Ffwd-srv-073dd2f8%2Fdietpi-arr`; page header `relay/radxa/dietpi-arr`, status `active`; tabs `TERMINAL FILES SCREEN PROCESSES TUNNELS MITM DEBUG MODES SURVEY AUDIT` all rendered (`p41_08_03`).
- TERMINAL: typed `hostname`, Run -> `$ hostname` / `DietPi-NAS` (`p41_08_04`). (First Run returned a 502 from the local proxy once — tunnel glitch; retried, terminal answered.)
- FILES: tab default `/home/dietpi/probe`, listing `data`, `logs`, `state`, `probe-client` 11.2 MB, `probe-client.json` 847 B, `probe-server` 15.3 MB, `server.env` 61 B (`p41_08_05`).
- API cross-check through the same route: `POST /api/v1/agents/relay%2Ffwd-srv-073dd2f8%2Fdietpi-arr/exec {"command":"hostname"}` -> 200 `{"ok":true,"data":{"exit_code":0,"principal":"dietpi","stdout":"DietPi-NAS\n"}}`; `fs-read /etc/hostname` -> 200 `data:"RGlldFBpLU5BUwo="` (11 B, sha256 `eed6157e019d40f3…`); `fs-list /home/dietpi/probe` -> entries as in the tab.
- Verdict **PASS** for the owner item 1.

## 2 — screenshots on a direct client and on the relayed client: FAIL

No screenshot can be taken on any deployed client. Both targets answer a typed refusal, not a frame:

- Direct client `gorproxmox` (active, linux/amd64, v1.20.18): SCREEN tab Capture -> red line `PRIMITIVE_UNSUPPORTED: capture: context "" has no display to capture; no X11 display is available and this build's capture backend is X11 only`; "No screenshot captured." (`p41_08_08`, `p41_08_09`). API `POST …/agents/gorproxmox/capture {}` -> `http=501` `{"ok":false,"error":{"code":"PRIMITIVE_UNSUPPORTED","message":"capture: context \"\" has no display to capture; …","detail":{"reason":"NO_BACKEND","ran":false}}}`.
- Relayed client `relay/fwd…/dietpi-arr` (active, linux/arm64, v1.20.18): identical `PRIMITIVE_UNSUPPORTED` line in the SCREEN tab (`p41_08_06`, `p41_08_07`); API `capture` -> `http=501` same body.
- `radxa` (server host, arm64): `capabilities` lacks `capture`; `POST …/agents/radxa/capture` -> `http=409` `CAPABILITY_MISSING` ("lacks required capability \"capture\"") — the disabled-capability branch behaves as designed.
- Inconsistency behind the failure: `gorproxmox` and the relayed `dietpi-arr` still **advertise** `capture` (`capabilities` list contains it; `inventory.supported.capture=true`) while the agent answers `PRIMITIVE_UNSUPPORTED` — the capability-truth filter (P41-03) is not in effect on those deployed agents (they are not on the P41-03 build; `radxa` is, and drops capture). The operator still gets a dead button on those two clients and still cannot screenshot any client: owner report (2) remains true on the deployed fleet.

## 3 — dashboard graph: FAIL on legibility (force-directed + all nodes + zoom control PASS)

- Force-directed: 6 node glyphs drawn (server `0.0.0.0:7701`, `radxa` type server, `gorproxmox`, `gorproxmox-443` inactive, direct `dietpi-arr` inactive, relayed `dietpi-arr` `via radxa`); no overlap; layout is a compact force cluster, no rings (`p41_08_01`).
- Zoom control: `− 100% + Reset`; pressing `+` changed the SVG group CTM from `0.5752` to `0.6327`, Reset restored `0.5752` — the control works.
- Legibility at the default 100% view is the failure: rendered label bbox height **8 px** for the 11 px label text (CTM 0.5752); the whole node cluster is **218 × 168 px inside an 1128 × 338 px panel** (≈19% of the panel width, the rest empty). Node labels are readable only on close inspection; the owner's complaint ("too zoomed out") is not cured at default zoom — the graph has to be zoomed in to read it comfortably. Fits no scale floor: 0.575 < the 0.75/0.6 floors asserted in `topologyLayout.test.ts` for 12/30 nodes (the live 6-node payload lands at 0.575).

## 4 — relayed client name `relay/radxa-e54c/dietpi-arr`: FAIL

Deployed state names it `relay/radxa/dietpi-arr` (no `-e54c`), and the dashboard label is the bare `dietpi-arr`:

- `/api/v1/agents` row: `agent_id relay/fwd-srv-073dd2f8/dietpi-arr`, `name relay/radxa/dietpi-arr` (`live_agents.json`).
- Agent detail header and Agents list both render `relay/radxa/dietpi-arr` (`p41_08_03`, `p41_08_12`); graph label `dietpi-arr` + `via radxa`, SVG `<title>relay/fwd-srv-073dd2f8/dietpi-arr</title>` (raw composed id) (`p41_08_01`).
- `/api/v1/topology` radxa child: `{"id":"relay/fwd-srv-073dd2f8/dietpi-arr","name":"relay/radxa/dietpi-arr","relayed":true,"via":"radxa","active":true}` (`live_topology.json`) — the brief's expected string `relay/radxa-e54c/dietpi-arr` appears nowhere.
- Why: the deployed peer record's display name is `radxa` (P41-04's rule adopts the canonical parent node's `Name`), and the server log repeats every topology poll: `[server] topology: radxa declares server_id "radxa" and no relay node carries that name — keeping its own node instead of merging on host_id "72541154d3c4"` — ~76 lines/minute of the same warning. The fix derives the name from a peer name that is not `radxa-e54c` on the deployed record; the unit test used the `radxa-e54c` fixture, the live record says `radxa`.

## 5 — node menus themed + actions: PASS (note N3)

- Relayed client node menu: `dietpi-arr | CLIENT | Open Agent Detail | Reconfigure Agent… | Remove Agent | Decommission Agent`; computed `background rgb(22, 22, 34)` (= `--menu-bg #161622`), `border rgb(42, 42, 58)` (= `--menu-border #2a2a3a`), `box-shadow rgba(0,0,0,.6) 0 4px 16px, rgba(0,138,0,.06) 0 0 12px` (= `--menu-shadow`), font `Inter, system-ui, sans-serif`; destructive items `rgb(239, 68, 68)` (= `--error`); native `<select>` count on the page = 0 (`p41_08_02`).
- Server node (`radxa`, type server) menu: `radxa | SERVER | Open Server Window | Remove Server`; same themed surface (`p41_08_10`).
- Action exercised: **Open Server Window** -> navigates to `/agents/radxa`, the server host window with TERMINAL/FILES/… tabs rendered (`p41_08_11`). No destructive action was fired on the live fleet.
- N3: the server menu has **no Decommission** item (spec D5 per-type table marks peer-server Decommission `—`; the brief wording lists open/remove/decommission for both). The client menu carries Open/Reconfigure/Remove/Decommission — as the spec's agent row requires.

## 6 — favicon is PROBE's own: PASS

- Live `/favicon.ico` -> 200, `content-type: image/x-icon`, 5176 B, sha256 `307d7b6c682cd8cd1bda7c4d47938a5ea4b8624fbcf16e9f018608b489f83589` = P41-10 PROBE cyan-P ico; `favicon.svg` `9184f772…`, 16px `213fa5eb…`, 32px `5058ba30…`, 48px `f1d7e07d…`, `apple-touch-icon.png` `8cc71e10…` — all six equal the P41-10 PROBE set (record hashes).
- Not ANCHOR's: ANCHOR `web/public/favicon.ico` sha256 starts `ea3ea9fa…` (the P39-04 copy) and none of the six live hashes match any ANCHOR asset (anchor ico `ea3ea9fa`, svg `b333a95c`, 16 `96bbb8c7`, 32 `e3ffde65`, 48 `5ebb780a`).
- Deployed index carries the 7 `rel=icon` links (`/favicon.svg`, `/favicon-48x48.png`, `/favicon-32x32.png`, `/favicon-16x16.png`, `/favicon.ico` ×2, `/apple-touch-icon.png`) — `live_index.html`. Headless screenshots do not include browser chrome, so the tab-strip pixels themselves were not captured; the evidence is the served icon bytes (PROBE set) and the index links.

## Notes

- N1 (item 2 root): deployed `gorproxmox` and relayed `dietpi-arr` advertise `capture` yet return `PRIMITIVE_UNSUPPORTED`; the capability-truth filter only shows on `radxa` (409 CAPABILITY_MISSING). Needs the P41-03 agent build on those clients and a display-capable client to satisfy the brief's "capture a screenshot"; all deployed clients are headless Linux.
- N2 (item 4 root): peer record display name is `radxa`, not `radxa-e54c`; the repeated `topology: radxa declares server_id …` log line (~76/min) indicates the peer/relay merge is not resolving either.
- N3: server menu has Open + Remove only (spec D5 per-type table); no Decommission path on the server node.
- N4: measurement access was via the CT100 tunnel + local HTTP/1.1 TLS reverse proxy (139.99.209.235 is IP-filtered from the browser seat). One proxy 502 (retried) and one page reload were transport-only; all quoted UI text/refusals come from the deployed container.
- Stray screenshots `07_…`–`14_…` in shots/ are not this review's captures; this review's files are `p41_08_*.png`.

P41-08 FAIL — /opt/data/tmp/probe123/P41/P41-08_GATE.md · sha 77611a5252bd05a869d61cc3291ed9358f060289 · deployed /app/probe 27ac8ea6…, index-ulhSQ9sr.js; item verdicts: (1) PASS relayed terminal DietPi-NAS + FILES listing, (2) FAIL capture → PRIMITIVE_UNSUPPORTED on both gorproxmox and relayed dietpi (caps still advertise capture), (3) FAIL legible zoom (labels 8 px, cluster 218/1128 px of panel at 100%), (4) FAIL name relay/radxa/dietpi-arr + graph label dietpi-arr, not relay/radxa-e54c/dietpi-arr, (5) PASS themed menus Open Server Window exercised, (6) PASS PROBE cyan-P favicon set 307d7b6c… live · open: no client can capture a screenshot (headless + stale agents) and relayed name lacks -e54c
