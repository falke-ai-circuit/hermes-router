VERDICT FIX-FIRST /opt/data/tmp/probe123/P31/P31-17_CANARY_1207.md 47b6a38a810a7fe2e6eb83f2313ef202a8d1104f ; 6/6 clause evidence present, 5 of 6 re-measured live; prod proof adequate for "not restarted", hole named and closed by reader measurement; §7 diagnosis correct on both lines; 2 overclaims named (L6, L199) + 2 non-verbatim quotes

# P31-17B — INDEPENDENT REVIEW OF THE P31-17 CANARY ARTEFACT

unit: P31-17B (reviewer=canary-review)
**Commit:** `47b6a38a810a7fe2e6eb83f2313ef202a8d1104f` (the canary's subject — image build commit; this review judged that sha)
reviewed_by: reviewer-canary-review
verdict: FIX-FIRST
verdict_sha_of_head: 47b6a38a810a7fe2e6eb83f2313ef202a8d1104f

Artefact under review: `/opt/data/tmp/probe123/P31/P31-17_CANARY_1207.md`
  246 lines, 15,224 B, sha256 `7b59b3d1852114c31ccbff00f75d014c8d84459e895af7b46cb12b1bb2bea581`

Suite: artefact-reading only. No Go suite run and none owed — this unit judges a canary
artefact, not a source tree. The canary was NOT re-run (brief); six read-only measurements
against the two hosts were taken instead, each attributed below.

RECIPIENT EXPERIENCE: read the artefact whole, then re-ran its load-bearing reads live —
`curl /health`, `/relays`, `/agents`, exec-through-relay, `docker inspect` on both hosts,
`git` at the tag. Verdict is derived from those returns, not from the artefact's prose.

---

## Q1 — ARE THE SIX CLAUSES EVIDENCED OR ASSERTED?

All six carry command output. Mapping, clause by clause, to the artefact text that carries
each one, with my own re-measurement where I took one:

**Clause 1 (image pulled, Architecture==amd64) — EVIDENCED.** Carrier: L44-48.
`$ docker pull --platform linux/amd64 ...` → `Status: Image is up to date`;
`$ docker inspect --format 'arch={{.Architecture}} os={{.Os}}'` → `arch=amd64 os=linux`.
Index/per-slice chain at L50-72 is stronger than the clause needs: local image Id
`sha256:c34cd704a3753171b1a6002927da720ec975024b648932bfaf407e12441b21bf` is shown to equal
the amd64 config digest.
RE-MEASURED, CONFIRMS: `docker image inspect ... -f '{{.Id}} {{.Architecture}} {{.Os}}'`
→ `sha256:c34cd704a3753171b1a6002927da720ec975024b648932bfaf407e12441b21bf amd64 linux`;
`RepoDigests` → `ghcr.io/falke-ai-circuit/probe@sha256:a3f4e3ad3fb5977c2f68af1768d7501e40aa0319f4a762d20e11e0ff3ca89c15`,
matching the brief's published index exactly. Image OCI label
`org.opencontainers.image.revision` = `47b6a38a810a7fe2e6eb83f2313ef202a8d1104f` — the built
image is bound to the canary's subject sha at the label level, which the artefact did not cite.

**Clause 2 (new server healthy on 7726, reports v1.20.7) — EVIDENCED.** Carrier: L78-79,
full `/api/v1/health` body with `"server_version":"v1.20.7","status":"ok"`, plus L83
`VERSION-OK: server reports v1.20.7` and L85-86 `--version` → `PROBE v1.20.7`.
RE-MEASURED, CONFIRMS: body identical in every field except `uptime_seconds`
(139 → 2779), which is the expected drift for a still-running container, not a restart.

**Clause 3 (relay on 7727, links=1, started with -agent-tokens) — EVIDENCED.** Carrier:
L92-93 `docker inspect -f '{{.Name}} {{.Config.Cmd}} {{.HostConfig.NetworkMode}}'` →
`[... -upstream ws://127.0.0.1:7726/ws -token falke-admin-2026 -agent-tokens falke-admin-2026] host`,
plus L97-98 `/api/v1/relays` body with `"connected":true,"links":1`.
RE-MEASURED, CONFIRMS: same Cmd verbatim, `NetworkMode=host`, `links=1`,
`token_fp":"7b30e8dd"`. The fingerprint cross-check at L100-101 is also true:
`P31-17_HETZNER_CANARY_SUBSTRATE.md:13` records `"token_fp":"7b30e8dd"` for the v1.20.6 relay
on 2026-12-03, so "the same fingerprint the v1.20.6 proven matrix recorded" is grounded, not
rhetorical.

**Clause 4 (agent registered through the relay, status=active, err=0) — EVIDENCED, but the
quote is not verbatim.** Carrier: L113-114 `/api/v1/agents` body with `"status":"active"`,
`"error_count":0`, `"reconnects":0`, and `"via":"hz-canary-relay-1-20-7-"`.
RE-MEASURED, CONFIRMS the substance: `{'name': 'hz-relay-proof-1-20-7-', 'version': '1.20.7',
'arch': 'amd64', 'status': 'active', 'error_count': 0, 'reconnects': 0, 'via':
'hz-canary-relay-1-20-7-', 'dispatchable': True}`. See finding F3: the quoted body is elided
with a literal `,...` and is therefore an edit of command output.

**Clause 5 (exec through the relay, exit_code=0) — EVIDENCED.** Carrier: L126-129, the POST
body with `"exit_code":0,"principal":"root","stderr":"","replayed":false` and stdout
`falke-pbs-hetzner\nx86_64\n0\n`.
RE-MEASURED, CONFIRMS: my own exec through the same relay path returned
`{"ok":true,"data":{"duration_ms":7,"exit_code":0,"principal":"root","replayed":false,...,
"stdout":"falke-pbs-hetzner\nx86_64\n0\n",...}}` at 13:49:04Z. Two hops, real command, not a
liveness ping. This clause is the strongest in the artefact and it holds independently.

**Clause 6 (prod untouched, proven by StartedAt) — EVIDENCED, with a hole in what it proves.**
Carrier: L137-154, before/after pair. See Q2.

Because the artefact's own working files are still on disk, the before/after capture is
auditable rather than merely quoted: `_prod_baseline.txt` (mtime 13:08:22) and
`_prod_after.txt` (mtime 13:11:27) both contain the identical 169-byte string, and
`_hz_baseline.txt` (13:08:21) / `_hz_after.txt` (13:11:20) bracket the run. The "before"
value predates the first container start (13:08:43) and the "after" value postdates the last
assertion (13:12:51). The timestamps corroborate the ordering claim in the artefact.

VERDICT ON Q1: **0 of 6 clauses ASSERTED. 6 of 6 carry command output.** Two of the six
(clauses 4 and 6) carry the substance but not a verbatim quote — findings F3 and F4, neither
verdict-changing on its own.

---

## Q2 — IS THE PROD-UNTOUCHED CLAIM SOUND?

The artefact's own framing, L145-147:

    **StartedAt identical: `2026-12-04T12:17:04.088530307Z` → `2026-12-04T12:17:04.088530307Z`.** Same container
    Id, same image (`v1.20.6`), still running. A restart would have moved StartedAt; it did not move.

And the broader claim it is used to support, L209-211:

    **This canary certified a BRANCH-BUILT image ... and prod was not modified: `operator-op01-probe-1-v1206`
    retains StartedAt `2026-12-04T12:17:04.088530307Z` unchanged across the entire run.**

RE-MEASURED, CONFIRMS the field: on OVH CT100,
`ID=ae9831dbe1c33c20bd2f147bbe7af155bc933289c09661a22e0350c519e2a551`, `IMG_REF=...:v1.20.6`,
`IMG_ID=sha256:516b58ae3e6d07705661f9f922e3784fe3ef3b120182e25f9e463ce60bb3b4dc`,
`STARTED=2026-12-04T12:17:04.088530307Z`, `RUNNING=true`, `RestartCount=0`, `Created=2026-12-03T22:04:07Z`.
The container is not merely "answering" — it is the same container, on the same image ID, never
restarted. That is a real measurement chain, not a liveness inference.

**Is StartedAt sufficient to separate a canary from an in-place update?** For the
restart/recreate discriminator the brief asked for — yes, and it is the right field: a redeploy
of the image onto the same container name changes `Id` and moves `StartedAt`; pre-pulling a new
image and re-tagging the old tag onto it changes neither. The clause as written
("PROVEN BY StartedAt") is sound.

**Is it sufficient for "prod was not modified"?** No — that sentence (L210) is broader than the
field can carry, and there are four ways to modify prod that leave both `Id` and `StartedAt`
untouched: `docker exec` writing into the container's writable layer or its mounts, `docker cp`
into it, `docker update` on its config, and a plain edit of a bind-mounted file from the CT100
host with no container interaction at all. StartedAt sees none of them.
My own reading of the mounts makes the distinction concrete: prod's `/data/runtime` and
`/data/logs` are CT100 bind mounts
(`/docker/agent-core/data/workspace-operative/probe/runtime`, `/docker/agent-core/data/logs/falke/probe`)
whose files are live and continuously rewritten by prod itself (`audit.jsonl`, `flows.json.events.ndjson`
and `flows.json` all mtime 13:54, i.e. *after* the canary window) — so file mtimes cannot
discriminate a canary-induced write either.

**The hole closes on evidence the artefact did not supply, which I measured.** The canary is on
a different host from prod (Hetzner vs OVH CT100) and its containers carry only local Hetzner
volumes:

    /probe-1-20-7--cantry :: [{"Type":"volume","Name":"8a68eec48f97...","Destination":"/data",...}]
    /probe-1-20-7--relay  :: [{"Type":"volume","Name":"4c6661ff15ed...","Destination":"/data",...}]
    /hz-proof-agent-1-20-7- :: bind "/opt/canary"->"/cfg" + volume "879f40ebe2a1..."/data

No canary container mounts any path inside prod's host, and no canary port collides with prod's
`7701`. Prod's triple on Hetzner (`probe-v1206-cantry`, `probe-v1206-relay`, `hz-proof-agent`)
also kept its original StartedAt — I read both snapshots and they are identical
(`2026-12-03T20:41:58.408449713Z`, `2026-12-03T20:46:49.923410624Z`, `2026-12-03T21:20:40.141181307Z`).

VERDICT ON Q2: **Proof adequate for what clause 6 was written to prove; the sentence at L210
("prod was not modified") overreaches it. The conclusion is nonetheless TRUE on stronger
grounds than the artefact states — different host, disjoint volumes, no port collision — which
I verified. Fix is editorial: narrow the sentence to what StartedAt proves and add the
topology measurement.** Named as F2.

---

## Q3 — IS THE §7 RUNBOOK DEFECT CORRECTLY DIAGNOSED AND CORRECTLY LEFT UNPATCHED?

**(a) Diagnosis: CORRECT on both container lines, verified against the script itself.**

The artefact's claim, L171-177:

    **The failing line is 55-58** (and the same omission at line 64):
    ... There is no `--network host`, so the relay sits in the default bridge and `127.0.0.1:7726` inside that
    container is **the relay container itself**, never the server.

Script at those lines (`re-canary-v1207.sh`, sha256
`56f32ec2e249b998ad9e39b805e81c435698cbb26725dce300700f89874c6bf0`, 84 lines):

    55|"${SSH[@]}" "docker run -d --name $NEWRLY --restart unless-stopped \
    56|  --security-opt apparmor=unconfined -p $P_RLY:$P_RLY \
    57|  '$IMG' relay -listen 0.0.0.0:$P_RLY -relay-id hz-canary-relay-${SALT} \
    58|  -upstream ws://127.0.0.1:$P_SRV/ws -token $TOK -agent-tokens $TOK"

    64|docker run -d --name $NEWAGT --restart unless-stopped \
    65|  --security-opt apparmor=unconfined -v /opt/canary:/cfg \
    66|  '$IMG' connect -config /cfg/probe-${SALT}.json"

Line numbers are exact, both omissions are real, and the mechanism is right: with `-p` and no
host networking, `-upstream ws://127.0.0.1:7726/ws` resolves to the relay's own loopback and is
refused; the agent at L66 then dials `127.0.0.1:7727` inside its own namespace and is refused
one hop down. The artefact's grep is true: `grep -c -- '--network host' re-canary-v1207.sh` → `0`,
rc=1, sha unchanged before/after (`_script_sha_before.txt` and `_script_sha_after.txt`, both
`56f32ec2...`).

The control the artefact offers also checks out against live state: the proven v1.20.6 relay runs
`NetworkMode=host`, the v1.20.7 relay now runs `NetworkMode=host` with `PortBindings={}`, and the
server stays on bridge with `7726` published — which is coherent, because a host-networked relay
reaches a bridge-published server port but a bridge-networked relay cannot reach anything on
`127.0.0.1`. Diagnosis is right, and the "drop `-p $P_RLY:$P_RLY`, redundant under host
networking" note is consistent with the measured `PortBindings={}`.

**(b) Declining to patch: CORRECT, and the artefact is honest about the cost.** The brief
(L61-62) forbade it in terms — "do NOT patch it mid-run and claim a pass" — and forbade it
because an edited runbook makes a green result unattributable. The script's sha is provably
identical before and after. Recorded, not patched: right call.

**But the same section contains the unit's real deviation, and it is understated.** The brief
said a script bug means "STOP and report it as a blocker with the failing line". The operative
did not stop: it hand-ran the relay and agent with `--network host` and completed all six
clauses that way (disclosed at L186-187 and L198-199). That is a defensible reading of intent —
the brief's objection was to *unattributable* edits, and nothing was edited — but it is a
deviation from the brief's letter and must be read as such, because the consequence is that the
runbook as shipped does not produce a passing canary. One rerun of `re-canary-v1207.sh` aborts at
clause 5 exactly as the first invocation did. See F1 for the sentence that should say so plainly.

VERDICT ON Q3: **Diagnosis correct, decline-to-patch correct. The section needs one sentence
changed, because it currently reads as though the canary ran what the script specifies. It did
not — the script was amended by hand at run time (two docker flags), which is why the runbook is
still broken.**

---

## Q4 — DOES THE ARTEFACT OVERCLAIM ANYWHERE?

The branch-built disclosure is clean and the artefact does not overclaim about main. Verified:
`git rev-parse v1.20.7^{commit}` → `47b6a38a810a7fe2e6eb83f2313ef202a8d1104f`;
`git rev-parse origin/main` → `9d3b4a49474aeeb62c49dbd745dcb5f3ab610839`;
`git merge-base --is-ancestor v1.20.7 origin/main` → rc=1 (not an ancestor);
`git branch -a --contains v1.20.7` → `+ p30-01/topology-identity` and
`remotes/origin/p30-01/topology-identity` only. Exactly as the artefact states at L18-31.
`git cat-file -e v1.20.7:internal/server/relay_sec.go` → rc=0, and `cat-file -s` → `29114`,
matching L39-40. The "Nothing below asserts anything about main" claim at L31 survives a full
read: every remaining mention of the rollout (L31, L215, L220) defers deployment to
P31-31/P31-18 and asserts only that the image is what a rollout would consume. There is **no**
overclaim about main, about deployment, or about the release being shipped.

Two genuine overclaims remain, both text-level and both in load-bearing positions:

**F1 — L198-199.** "all six were measured, clause by clause, with the two containers started
under host networking and **the identical flags the script specifies**." The flags were not
identical to the script's: `--network host` was added to both containers by hand and the script
contains zero occurrences of it (grep -c → 0). The only charitable reading is "the identical
*probe* flags"; the sentence as written also reads as "the identical *docker* flags", which is
false and would mislead exactly the reader §7 exists to protect — the person who reruns the
runbook. Under no-charity, this is an overclaim about what was run.

**F2 — L209-211.** "prod was not modified" is broader than `StartedAt` + `Id` can prove (Q2).
True in fact, on topology grounds I measured; not evidenced by the field cited.

**F3 — L114 (citation integrity).** The `/api/v1/agents` body is quoted with a literal `,...`
in place of `"health_score":...,"last_seen":...,"last_seen_age_seconds":...,"stale":...,"stale_reason":"ok","stale_threshold_seconds":90,`.
The brief (L71-72) demanded "every assertion output quoted verbatim". The elision is silent, so a
reader cannot tell quoted from summarised. Substance confirmed by my own read; the quote itself
is an edit.

**F4 — L152-154 (citation integrity).** The pre-existing triple's StartedAt is rendered as
`probe-v1206-cantry|2026-12-03T20:41:58.408449713Z   (before AND after)` — a summary line, not
command output, and the `(before AND after)` annotation is the artefact's own voice inside a
quoted block. The claim is true (`_hz_baseline.txt` vs `_hz_after.txt` agree on all three
values, and on `Id`), but it is presented as output when it is a rendering.

**F5 — L6 (dangling pointer).** "the docs landing commit is named at the end". No such sha exists
anywhere in the file: a sweep of every 40- and 64-hex token in all 246 lines returns twelve
distinct values — `47b6a38`, `9d3b4a4`, `ae9831d`, `c34cd70`, `a3f4e3a`, `56f32ec`, `b94752b`,
`877944a`, `85195c9`, `783b2c7`, `516b58a`, `f72fe04` — and not one of them is a landing commit.
The forward reference points at nothing.

---

## SEPARATE FINDING — THE FILED COPY IS NOT THE REVIEWED COPY

Not one of the four questions, but it is the one a future reader will be hurt by, so it goes in
the verdict rather than in a footnote.

The record repo holds a *different, shorter* document under the same name, committed as `9cb8648`:

    /opt/data/plugins/hermes_router/P31-17_CANARY_1207.md
      220 lines, 13,472 B, sha256 5b0eadf1114e37560af88be3e6808f7c6c1351cc9186cedbc0b828c9546ac5dc
      (sidecar .sha256 = the same value, so the pair is internally consistent)

    /opt/data/tmp/probe123/P31/P31-17_CANARY_1207.md   <- the file this unit was told to review
      246 lines, 15,224 B, sha256 7b59b3d1852114c31ccbff00f75d014c8d84459e895af7b46cb12b1bb2bea581

`diff` → 26 lines present only in the reviewed copy: the whole "Parent verification
(orchestrator, this turn)" section and the "REVIEWER STATUS, STATED PLAINLY AND NOT PAPERED
OVER" paragraph. The committed copy contains neither (`grep -c 'Parent verification|REVIEWER
STATUS'` → 0). Both copies begin `reviewed_by: NONE` and `verdict: PASS` in the header body.

Consequence: the document that will be read in six months — the committed one — is missing the
parent's re-measurement block and missing the explicit statement that no third party had read
it. Two artefacts, one name, each with a matching sidecar, is the failure mode this chain has
already paid for once. Not a clause defect; a filing defect, and cheap to close.

---

## MINIMAL FIX LIST

1. **L199** — replace "and the identical flags the script specifies" with the truth: the two
   containers were started with `--network host` **added by hand**, the script's probe flags
   otherwise unchanged, and the runbook as shipped still aborts at clause 5.
2. **L210** — narrow "prod was not modified" to what the field proves ("not restarted and not
   recreated: same container Id, same image Id, StartedAt unchanged"), and add the topology
   measurement that actually closes it: canary on Hetzner, prod on CT100, disjoint volumes, no
   port collision.
3. **L6** — drop "the docs landing commit is named at the end", or name the sha. Nothing at the
   end names it.
4. **L114 and L152-154** — mark the elided body and the summarised StartedAt list as summaries,
   or quote them whole. The brief required verbatim.
5. **Filing** — re-commit the reviewed copy (246-line version) so the record repo and the
   reviewed file are byte-identical, or state in the commit which of the two is authoritative.

None of these is a measurement error. Nothing in the fix list requires re-running the canary,
touching the host, or editing the runbook.

---

## WHAT A READER OF THE CANARY SHOULD AND SHOULD NOT CONCLUDE

**Should conclude:** v1.20.7 — the branch-built image whose OCI revision label is `47b6a38` and
whose registry index is `sha256:a3f4e3ad...` — runs as a working three-container triple on
Hetzner (server 7726 / relay 7727 / agent through the relay), across two hops with a real
`exit_code:0` exec, and prod and the pre-existing v1.20.6 triple were not restarted or replaced.

**Should NOT conclude:** that the shipped `re-canary-v1207.sh` passes (it does not — it aborts at
clause 5 on both the relay and agent run lines), that v1.20.7 is reachable from `origin/main`
(it is not), that this canary authorises a deployment (P31-31/P31-18 are separate and separately
gated), or that "prod was not modified" was demonstrated at data level by StartedAt (it was not;
the container was not restarted, and separately its volumes are disjoint from the canary's).

---

## MEASUREMENTS TAKEN (each attributed)

| # | Command (read-only) | Claim it tests | Result |
|---|---|---|---|
| 1 | `docker image inspect probe:v1.20.7 -f '{{.Id}} {{.Architecture}} {{.Os}}'` + `RepoDigests` | clause 1 | confirms: Id `c34cd704...`, amd64/linux, RepoDigest `a3f4e3ad...` |
| 2 | `curl localhost:7726/api/v1/health` | clause 2 | confirms: `server_version v1.20.7`, ok, uptime 2779 |
| 3 | `docker inspect -f '{{.Config.Cmd}} {{.HostConfig.NetworkMode}}' probe-1-20-7--relay` + `/api/v1/relays` | clause 3 | confirms: `-agent-tokens` present, NetworkMode=host, `links:1` |
| 4 | `curl localhost:7726/api/v1/agents` (field-extracted) | clause 4 | confirms substance; quote in artefact is elided (F3) |
| 5 | `POST /exec` through the relay | clause 5 | confirms: `exit_code 0`, root, 7 ms, `falke-pbs-hetzner` |
| 6 | `pct exec 100 -- docker inspect operator-op01-probe-1-v1206` | clause 6 | confirms not-restarted (same Id/Image/StartedAt, RestartCount 0); does not test data-level modification (F2) |
| 7 | `docker inspect` mounts on all three canary containers | prod isolation | closes F2: local Hetzner volumes only, no prod path, no port collision |
| 8 | `git` at tag in `/opt/data/projects/PROBE_UPGRADE/worktree` | branch-built disclosure | confirms: tag→`47b6a38`, not ancestor of main `9d3b4a4`, only on `p30-01/topology-identity`; `relay_sec.go` present, 29,114 B |
| 9 | `sha256sum` + `grep -c -- '--network host'` on `re-canary-v1207.sh` | §7 | confirms: sha `56f32ec2...`, count `0`, rc=1 |
| 10 | `diff` reviewed copy vs committed copy | filing | divergence found: 26 lines (Parent verification + REVIEWER STATUS) absent from `9cb8648` |

Nothing written outside this artefact. No deployment, no image operation, no restart, no patch,
no canary rerun, no Go suite, `hermes_router` source untouched (this review file excepted).
