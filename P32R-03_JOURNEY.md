# P32R-03 — POST-ROLLOUT ACCEPTANCE JOURNEY

unit: P32R-03 [orchestrator]
hosts: OVH CT100 (139.99.209.235:7701, container operator-op01-probe-1-v12014) and Radxa (100.71.4.28:7701, probe-radxa-v12014) — both on image sha256:a70d7084… (v1.20.14)
suite: 1 PASS · 2 PASS · 3 PASS · 4 PASS · 5 PASS · 6 PASS · 7 PASS · 8 PASS (browser walk, post-rollout; same captures as P32R-04)

| # | step | result | evidence |
|---|------|--------|----------|
| 1 | sign in to OVH UI with the admin operator | PASS — login POST returns operator op-47a9260593e4ff96 role admin; UI header reads host defdde83a1f2 v1.20.14 | journey/01_dashboard.png |
| 2 | dashboard reports the new version and the fleet | PASS — SERVER STATUS ok v1.20.14; TOTAL AGENTS 4 / ACTIVE 3 / STALE 1 | journey/01_dashboard.png |
| 3 | Agents list shows all agents with live status | PASS — 4/4 rows; balrog-win `inactive` (known), dietpi-arr / gorproxmox / radxa-e54c active | journey/02_Agents.png |
| 4 | agent detail loads and reports the agent's version | PASS — radxa-e54c: VER 1.20.14, linux/arm64, outbound, tabs TERMINAL…AUDIT render; page took ~7 s (audit call 6.6 s) | journey/12_agent_detail.png |
| 5 | Flows list and graph open with the existing flow | PASS — 1 flow `gorproxmox-usercommand-tracker`, 4 steps render, last run ✓ completed 84b57ce3 | journey/04_Flows.png, 11_flow_graph.png |
| 6 | Builder wizard renders all 5 steps | PASS — OS & ARCH → CAPABILITIES → CONNECTION → PERMISSIONS → DISGUISE | journey/09_Builder.png |
| 7 | Settings shows operators + enrollment tokens | PASS — op-47a926059… admin, `enr-a4f9d34ff2088638… q801-test-twin` | journey/10_Settings.png |
| 8 | Radxa UI reports v1.20.14 and its own fleet | PASS — host 6da1d494b481 v1.20.14, TOTAL AGENTS 2, ACTIVE 0, STALE 2 (balrog-win, balrog-win-canary inactive) | journey/20_radxa_dashboard.png, 21_radxa_agents.png |

API cross-check (same turn): OVH `/api/v1/health` → server_version v1.20.14, status ok, total 4 active 3 stale 1; Radxa `/api/v1/health` → v1.20.14, ok, total 2 active 0 stale 2; OVH `/api/v1/agents` → 4 agents (dietpi-arr, gorproxmox, radxa-e54c, relay/fwd-srv-073dd2f8/balrog-win inactive); Radxa `/api/v1/agents` → 2 agents both inactive.

open: balrog-win still inactive on both hosts (P31-177F blocked on P36-10, the BALROG console route) — the pre-existing failure this rollout did NOT clear. Audit endpoint unbounded (booked P32R-06).

P32R-03 PASS
