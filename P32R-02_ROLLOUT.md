# P32R-02 — ROLLOUT v1.20.14 (OVH CT100 + Radxa)

unit: P32R-02 [orchestrator]
image: ghcr.io/falke-ai-circuit/probe@sha256:a70d70844af189bfb7a5b4ff7590a0d49d71ad810f44ba269b32436457de6cd6 (index, amd64+arm64)
suite: R-OVH PASS · R-RADXA PASS · R-KEY PASS · R-SIDE PASS (other containers untouched)

| cell | host | evidence | verdict |
|------|------|----------|---------|
| OVH CT100 | falke-ovh (ssh hostinger_key), docker in CT100 (10.10.10.100) | new `operator-op01-probe-1-v12014` id `defdde83a1f2d27629faca84683e83f2b948a3a1d6391996bb51952ed6b8bdc0`, StartedAt `2026-12-27T20:48:51.803103146Z`, Config.Image = index digest a70d7084…; old `operator-op01-probe-1-v12013` (id add4045f5ced1) stopped, renamed `-pre` (kept); `/health` → `{"server_version":"v1.20.14","status":"ok","active_agents":3,"stale_agents":1,"total_agents":4,"uptime_seconds":17}`; `/app/probe version` → `PROBE v1.20.14`; secret.key sha256 `aac03656fc6e3cd498735e6a50b78fa0beccbef46d2e98eb2718f7b125324816` identical before/after | PASS |
| Radxa | 100.71.4.28 via OVH sshpass radxa@ | new `probe-radxa-v12014` id `6da1d494b48138317041dd0260a3efa0ec7943911fea6f68e0e34e479b3f1444`, StartedAt `2026-12-27T20:51:01.465524342Z`, Config.Image = ghcr.io/falke-ai-circuit/probe@sha256:a70d7084… (repo@digest form required on Radxa's classic store); old `probe-radxa-v12013` (id a1ab8390d0d1) stopped, renamed `-pre` (kept); `/health` → `{"server_version":"v1.20.14","status":"ok","active_agents":0,"stale_agents":2,"total_agents":2,"uptime_seconds":4}`; `/app/probe version` → `PROBE v1.20.14`; secret.key sha256 `78b16f5c0525c7532c0d3872b1f30ac96f6ec95f9bfb4437efe96ed2b28d380b` identical before/after | PASS |
| side containers | both hosts | OVH: 32 running containers, newest StartedAt other than ours = `router-canary-m01b45b` 2026-12-26T21:50:23Z (ours 20:48:51Z is the only 12-27 start); Radxa: only `probe-radxa-v12014` is a 12-27 start, `nop-postgres-1` 12-11, `nop-redis-1` 12-11, `probe-dl` older | PASS |
| health API after rollout | both hosts | OVH `/api/v1/health` → v1.20.14 `ok`, identity defdde83a1f2; Radxa `/api/v1/health` → v1.20.14 `ok`, identity 6da1d494b481 | PASS |

Rollback kept: OVH `docker rm -f operator-op01-probe-1-v12014; docker rename operator-op01-probe-1-v12013-pre operator-op01-probe-1-v12013; docker start operator-op01-probe-1-v12013`; Radxa same with probe-radxa-v12013 `.rollback path tested? NO — kept, not exercised`.

open: balrog-win inactive on both hosts (OVH relay child `relay/fwd-srv-073dd2f8/balrog-win`, Radxa `balrog-win` + `balrog-win-canary`) — the pre-existing BLOCKED unit (P31-177F, blocked on P36-10). Not changed by this rollout.

P32R-02 PASS
