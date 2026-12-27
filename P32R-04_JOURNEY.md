# P32R-04 — USER JOURNEY (browser walk)

unit: P32R-04 [conductor] — run by the orchestrator lane on the owner's 2026-12-27 steer ("if conductor's journey is not on disk, run it yourself now — real browser, capture + screenshot, numbered flows, irregularities booked as units")

host / build under walk: v1.20.14 = dfc87840ced155d55591f7123c944148df238498 (running in operator-op01-probe-1-v12014 on OVH CT100 and probe-radxa-v12014 on Radxa)
browser: Chrome via browser-use; unauthenticated load first, then operator session token placed in localStorage `probe_token` (POST /api/v1/login, admin operator op-47a9260593e4ff96)
evidence: /opt/data/tmp/probe123/P32R/journey/*.png (14 screenshots) + walk1.json
suite: F1 PASS · F2 PASS · F3 PASS · F4 PASS · F5 PASS · F6 PASS · F7 PASS · F8 PASS · F9 PASS · F10 PASS · F11 PASS · F12 PASS · F13 PASS · F14 PASS · 1 irregularity booked (P32R-06)

NOTE (order, stated plainly): the G-DELIVERY-ORDER reorder that put P32R-04 before P32R-01 landed at 20:33:21Z, after the cut commit dfc8784 (20:30Z). So this walk ran on the rolled-out v1.20.14 rather than on the pre-cut build — same code that shipped, but the journey did not precede the cut as the order demands.

| # | flow | result | evidence |
|---|------|--------|----------|
| F1 | Unauthenticated root `http://139.99.209.235:7701/` | PASS — login screen renders, title "PROBE — Platform for Remote Operations & Bridge Environment", server block `host defdde83a1f2 / version v1.20.14` | journey/ (F1 read before token set); page text quoted in walk log |
| F2 | Dashboard (OVH) after sign-in | PASS — server status ok v1.20.14, TOTAL AGENTS 4, ACTIVE 3, STALE 1, UPTIME 15m, TOTAL TASKS 0; agent chips dietpi-arr v1.20.13, gorproxmox v1.20.11, radxa-e54c v1.20.14 | journey/01_dashboard.png |
| F3 | Agents list (OVH) | PASS — 4/4 rows with OS/ARCH, status, health %, capabilities, "Remove all inactive (1)", Manage/Caps/Delete per row; balrog-win `inactive` (relay child, P31-177F blocked on P36-10) | journey/02_Agents.png |
| F4 | Network (OVH) | PASS — THIS SERVER 0.0.0.0:7701 v1.20.14, relays 1, agents 2, via relay 0; PEERS — OUTBOUND UPLINKS (0) "No peers configured" | journey/03_Network.png |
| F5 | Flows list (OVH) | PASS — FLOWS (1) `gorproxmox-usercommand-tracker` with New Flow / Refresh | journey/04_Flows.png |
| F6 | Flow graph open | PASS — 4 steps (command stat, command read → emit_stat, emit_content) with per-step type picker, once/delayed/recurring, Save / ▶ Run, last run `✓ completed 84b57ce3` | journey/11_flow_graph.png |
| F7 | Sensors | PASS — 0 of 18 enabled, category tabs 0/3 process, 0/5 filesystem, 0/5 network, 0/3 time, 0/2 agent; per-agent toggles, agent chips include balrog-win · inactive | journey/05_Sensors.png |
| F8 | Tasks | PASS — empty state "No tasks" + New Task | journey/06_Tasks.png |
| F9 | Transfers | PASS — totals 0/0/0/0, filter tabs, empty state | journey/07_Transfers.png |
| F10 | Credentials | PASS — SCAN AGENT dropdown lists the 3 active agents (gorproxmox, radxa-e54c, dietpi-arr), Scan Agent, scan manual input, FOUND CREDENTIALS (0) | journey/08_Credentials.png |
| F11 | Builder | PASS — 5-step wizard (OS & ARCH → CAPABILITIES → CONNECTION → PERMISSIONS → DISGUISE), presets panel, build history rows (P11-05-live …) | journey/09_Builder.png |
| F12 | Settings | PASS — operators table shows op-47a926059… admin created 8/3/2026, last seen 4:05:55 PM; enrollment token `enr-a4f9d34ff2088638… q801-test-twin`; SECURITY + audit panels | journey/10_Settings.png |
| F13 | Agent detail (radxa-e54c · Manage) | PASS — loads after ~7 s (the agent audit call took 6.6 s), tabs TERMINAL/FILES/SCREEN/PROCESSES/TUNNELS/MITM/DEBUG/MODES/SURVEY/AUDIT, OS linux/arm64, VER 1.20.14, MODE outbound, UP 26d 22h, CAPS exec, filesystem, process, tunnel, mitm, debug… | journey/12_agent_detail.png |
| F14 | Radxa server UI (100.71.4.28:7701) | PASS — dashboard v1.20.14, host 6da1d494b481, TOTAL AGENTS 2, ACTIVE 0, STALE 2 (balrog-win, balrog-win-canary, both inactive v1.20.13); Agents 2/2 both inactive, "Remove all inactive (2)" | journey/20_radxa_dashboard.png, 21_radxa_agents.png |

IRREGULARITY (booked as P32R-06, coder):
- `GET /api/v1/audit` is unbounded: HTTP 200, 231,349,086 bytes in 7.9 s (curl from the OVH host, operator token). `GET /api/v1/audit?limit=5` → HTTP 200, 310,863 bytes in 6.1 s — the limit does not cap the payload. The Settings page's audit panel issues no `/api/v1/audit` request in its resource timings.
- Secondary observation inside the same unit: `GET /api/v1/agents/radxa-e54c/audit` measured 6.6 s (324 B response) in the agent-detail page load; the page sat on "Loading agent…" for that window.

NOT booked (measured, not a defect): the dashboard text "No stale or inactive agents — the full fleet list is on Agents." appeared only in the pre-load render (`f.length===0` branch in the bundle) and was replaced by the stale row once data arrived — a load flash, not a wrong state.

P32R-04 PASS
