VERDICT FIX-FIRST /opt/data/plugins/hermes_router/P31-17_CANARY_1207.md 9a52f1d4c643caafda6a163ea2560408f8698038 ; 0/0 suite (no source tree, none owed); F1 PASS F2 FAIL(new overclaims) F3 PASS F4 PASS F5 FAIL(pointer retargeted to the pre-repair blob); 3 named text fixes, no measurement disputed

# P31-17D — RE-REVIEW: DO THE FIVE REPAIRED TEXTS SAY WHAT THE EVIDENCE SAYS?

unit: P31-17D (reviewer=canary-review)
**Commit:** `9a52f1d4c643caafda6a163ea2560408f8698038` (the repair commit — this unit's head)
reviewed_by: reviewer-canary-review
verdict: FIX-FIRST
verdict_sha_of_head: 9a52f1d4c643caafda6a163ea2560408f8698038
canary_subject_sha: 47b6a38a810a7fe2e6eb83f2313ef202a8d1104f (the image build commit the CANARY judged; untouched by this unit)
SHAPE none — text re-review; no code, no new file, no branch anywhere in this unit.
LANE: reviewer/verifier — verdicts only, no implementation; a gate re-review is my lane.

Artefact under review: `/opt/data/plugins/hermes_router/P31-17_CANARY_1207.md`
  297 lines, 19,375 B, sha256 `4f7baaf9e3a6bb101873d86ae13e118559436d8292b953dab4d9c42b106e7d08`
  byte-identical to `/opt/data/tmp/probe123/P31/P31-17_CANARY_1207.md` — CONFIRMED, E1:
    `sha256sum` on both → same digest; `git show 9a52f1d:P31-17_CANARY_1207.md | sha256sum` → same digest.
    `git status --porcelain` in the repo before this unit → empty; sidecar carries the same digest.

Suite: none. No Go suite run and none owed — this unit judges prose, not a source tree. The canary was
NOT re-run, nothing was pulled, tagged, rebuilt, deployed or restarted, and no container or file outside
this review's own artefact was written.

RECIPIENT EXPERIENCE: read the repaired file whole at 297 lines, diffed it against the reviewed blob
(`git diff 77fba28 9a52f1d -- P31-17_CANARY_1207.md`), then re-ran the reads the repaired paragraphs
depend on — `ls -d /docker/agent-core` and `ss -ltn` on Hetzner, `docker inspect` on both hosts,
`nsenter` into the canary containers' network namespaces, `/api/v1/agents` field order, the two
`_hz_*` snapshots, `grep -c -- '--network host'` on the script. Verdict derives from those returns.

SCOPE NOTE, so the measurement baseline is not silently widened: the six canary measurements stand and
are not re-opened. What is judged is whether each repaired sentence is true of the world I can still
measure. Every removal in the diff is prose — `git show --shortstat 9a52f1d` → `2 files changed, 64
insertions(+), 13 deletions(-)` (of which the artefact file itself is `63 12` by `--numstat`; the rest is
the sidecar), and no removed line was verbatim command output. The three removed `probe-v1206-*|…(before
AND after)` lines were the F4 rendering, not tool output; their values survive in the admitted table.

---

## F1 — "the identical flags the script specifies" — PASS

Gone, and replaced by the truth. E1/E2:

    $ grep -c 'identical flags the script specifies' P31-17_CANARY_1207.md
    0            rc=1

    $ grep -c -- '--network host' re-canary-v1207.sh
    0            rc=1

    $ sed -n '55,58p;64,66p' re-canary-v1207.sh
    55  "${SSH[@]}" "docker run -d --name $NEWRLY --restart unless-stopped \
    56    --security-opt apparmor=unconfined -p $P_RLY:$P_RLY \
    57    '$IMG' relay -listen 0.0.0.0:$P_RLY -relay-id hz-canary-relay-${SALT} \
    58    -upstream ws://127.0.0.1:$P_SRV/ws -token $TOK -agent-tokens $TOK"
    64  docker run -d --name $NEWAGT --restart unless-stopped \
    65    --security-opt apparmor=unconfined -v /opt/canary:/cfg \
    66    '$IMG' connect -config /cfg/probe-${SALT}.json"

The replacement, L218-229, says exactly the three things the evidence supports — quoted from the file:

    No acceptance clause depends on this defect, but the canary did NOT run the script as shipped, and that has to be
    said plainly rather than glossed. The first invocation aborted at clause 5 with the script's own guard; the
    operative then started the relay and agent **by hand with `--network host` added at run time**, the script's
    probe flags otherwise unchanged, and the six clauses were measured against that hand-started pair. So:

      - The measured containers carried `--network host`; the script's `docker run` lines do NOT
        (`grep -c -- '--network host' re-canary-v1207.sh` → `0`, rc=1).
      - Therefore **the runbook as shipped still aborts at clause 5.** Rerunning `re-canary-v1207.sh` unchanged
        reproduces the AGENT_UNAVAILABLE at assertion 5, exactly as the first invocation did.
      - What this canary certifies is the built image running as a correct triple with host networking — not a
        passing run of the shipped script.

Consistent with measurement, not merely with itself (E1): `probe-1-20-7--relay` and `hz-proof-agent-1-20-7-`
are `NetworkMode=host` with `PortBindings=map[]` (so `-p` was dropped too, as §7's fix note says), and
`probe-1-20-7--cantry` is `NetworkMode=default` with `PortBindings=map[7726/tcp:…]` — i.e. the server never
needed the flag, which is why the script got as far as clause 5. "Probe flags otherwise unchanged" is the
precise wording: the app flags match script L57-58 verbatim, the docker flags did not.

## F2 — "prod was not modified" — FAIL (narrowed correctly, then two NEW overclaims put back)

The narrowing itself is right. L239-243 (quoted):

    **This canary certified a BRANCH-BUILT image (v1.20.7, tag → 47b6a38, reachable only from
    p30-01/topology-identity, NOT from origin/main). Prod was not restarted and not recreated:
    `operator-op01-probe-1-v1206` retains the same container Id
    (`ae9831dbe1c33c20bd2f147bbe7af155bc933289c09661a22e0350c519e2a551`), the same image Id, and
    StartedAt `2026-12-04T12:17:04.088530307Z` unchanged across the entire run.**

Limits stated, and the four counterexamples named, at L245-248:

    That is what `StartedAt` + `Id` prove, and it is all they prove: `docker exec` writing into the
    container or its mounts, `docker cp`, `docker update`, and a host-side edit of a bind-mounted file
    all leave both fields untouched. The statement "prod was not modified" would therefore be broader
    than this canary's evidence, and it is not made here.

Withdrawal consistency (extra check 2) — swept the file, all surviving hits accounted for:

    $ grep -n -E 'not modified|not touched|untouched|PROVEN BY' P31-17_CANARY_1207.md
    143:## 6. PROD NOT RESTARTED, NOT RECREATED — PROVEN BY StartedAt + TOPOLOGY — PASS
    247:all leave both fields untouched. The statement "prod was not modified" would therefore be broader
    264:Out of scope and untouched: the 11 pre-existing internal/server failures, the goreleaser failure (no

L247 is the quotation that withdraws the claim; L264's "untouched" has a different subject (scope of the
canary, not prod's state). Heading, L12-13 and L19 are all narrowed. Nothing softened survived.

**But the paragraph that closes the gap re-opens it twice.** Both are new text written by this repair,
both are load-bearing in a certification artefact, and both are false or unsupported as measured.

**D1 — "no canary container or port could reach it" (L12-13 and L262) is falsified.** L12-13:

    Prod: OVH CT100 falke-stack, container `operator-op01-probe-1-v1206`. Prod was **not** restarted or
    recreated, and no canary container or port could reach it (different host, disjoint volumes — §6).

L262 repeats it as the section's conclusion. Measured, E1 — from inside the canary containers' own network
namespaces on Hetzner, against prod's published port:

    $ ssh hetzner "nsenter -t 302916 -n curl -s -m8 -o /dev/null -w '%{http_code}' http://139.99.209.235:7701/api/v1/health"
    relay_netns_7701=200
    $ ssh hetzner "nsenter -t 303005 -n curl ... 139.99.209.235:7701/api/v1/health"
    agent_netns_7701=200
    $ ssh hetzner "nsenter -t 301141 -n curl ... 139.99.209.235:7701/api/v1/health"   # canary server, bridge
    cantry_netns_7701=200

and the body returned is prod, not something local (E1):

    {"ok":true,"data":{"active_agents":1,"identity":{"name":"ae9831dbe1c3","listen_addr":"ae9831dbe1c3:7701",
     "version":"v1.20.6","role":"local"},"ping_timeouts_total":311,"server_version":"v1.20.6",...}}

`ss -ltn` on Hetzner shows nothing on 7701 — full output, filtered to the three lines it returns:

    $ ssh hetzner "ss -ltn | grep -E '77(01|26|27)'"
    LISTEN 0 4096 0.0.0.0:7726 0.0.0.0:*
    LISTEN 0 4096 *:7727 *:*
    LISTEN 0 4096 [::]:7726 [::]:*

so that 200 came across the internet from the OVH host (`hostname -I` on falke-ovh → `139.99.209.235`), whose inspect reports
`PB=map[7701/tcp:[{invalid IP 7701}]]`. Two of the three canary containers run in the host netns
(`net:[4026531840]`, identical to the host's), so "different host" is not a containment argument at the
network layer: the canary could reach prod, and did, when I asked it to. Nothing in the file measures
reachability; the claim is inferred from host sameness and volume disjointness, and the inference is wrong.

Severity: this is the exact class the last review caught — a blast-radius claim broader than its evidence —
and it is the sentence a P31-18 reader would use to conclude the canary was network-isolated from prod.

**D2 — "Nothing in this canary executed on the prod host" (L250-251) contradicts §6's own sourcing.** The
bullet reads:

    - **Different hosts.** The canary triple runs on **Hetzner 128.140.61.103**; prod runs on
      **OVH CT100 falke-stack**. Nothing in this canary executed on the prod host.

The before/after prod values this section is built on can only be read where docker can see prod, and the
repair account says so in its own words — `P31-17C_CANARY_TEXTS.md:107`: "# OVH CT100, via `pct exec 100 --
docker inspect operator-op01-probe-1-v1206`". `pct exec 100` executes inside CT100, which IS the prod host.
I reproduced that read myself (E1) and it is the only method in evidence for L147/L151. The true statement
is narrower: nothing executed **inside the prod container**, and the only command against prod's daemon was
a read-only `docker inspect`. As written, the sentence is false at the level it is written at.

**The three topology assertions the brief flagged are sound — checked, not assumed.** (a) `ls -d
/docker/agent-core` → `ls: cannot access '/docker/agent-core': No such file or directory`, rc=2 — TRUE, but
that command output is in the repair account (L105) and NOT in the artefact, which only asserts
"not present on Hetzner" at L257; asserted in-file, true in fact. (b) prod listens on 7701 — TRUE, measured
`PB=map[7701/tcp:[{invalid IP 7701}]]`; the artefact gives the map inline. (c) no canary container mounts a
prod path — TRUE, measured all three: `volume 8a68eec4…→/data`, `volume 4c6661ff…→/data`,
`bind /opt/canary→/cfg` + `volume 879f40eb…→/data`, against prod's
`bind /docker/agent-core/data/workspace-operative/probe/runtime→/data/runtime`,
`bind /docker/agent-core/data/logs/falke/probe→/data/logs`, `volume operator-op01_probe-data→/data`.

So F2 = **FAIL**: the withdrawal is correct and consistent, and the topology that replaces it carries two
claims the evidence does not support and one that is false.

## F3 — elided `/api/v1/agents` body — PASS

L117-122 carries a QUOTE NOTICE naming six fields and inventing none:

    QUOTE NOTICE — the body above is **not whole**. The literal `,...` between `"error_count":0` and
    `"reconnects":0` stands in place of six real fields omitted for length: `health_score`, `last_seen`,
    `last_seen_age_seconds`, `stale`, `stale_reason`, `stale_threshold_seconds`.

Verified against the live response, not against the notice (E1) — the six between the two anchors, by key
order, are exactly those six and no others:

    $ ssh hetzner "curl -s localhost:7726/api/v1/agents | python3 -c ..."
    BETWEEN: ['health_score','last_seen','last_seen_age_seconds','stale','stale_reason','stale_threshold_seconds']
    N= 6

No field invented, none omitted from the notice, quoted characters unchanged by the diff.

## F4 — summary rendered inside a quoted block — PASS

Now an admitted table with a named source per value, and it declines the column it cannot source. L160-174
(quoted in part):

    **Summary rendering, not command output.** The three lines below are not one command's output: each StartedAt
    is a separate `docker inspect -f '{{.Name}}|{{.State.StartedAt}}'` read, collated by hand. Presented as a
    table so the author's voice is not mistaken for a tool's:

    | container | StartedAt | source of the value |
    |---|---|---|
    | probe-v1206-cantry | `2026-12-03T20:41:58.408449713Z` | live `docker inspect`, Hetzner |
    | probe-v1206-relay | `2026-12-03T20:46:49.923410624Z` | live `docker inspect`, Hetzner |
    | hz-proof-agent | `2026-12-03T21:20:40.141181307Z` | live `docker inspect`, Hetzner |

and the repair account records why the second column was dropped
(`P31-17C_CANARY_TEXTS.md:184-188`: "I did NOT place a 'before' column beside them, because the run-window
before/after files are not on this host any more … the alternative was to re-print the same values twice
under a 'before' and an 'after' heading I could no longer source"). That paragraph is in the repair account,
not in the artefact — the artefact states only the table and its per-value source, which is the correct
division: the artefact carries the claim, the account carries the editor's reasoning. Values re-measured
live (E1) and the attribution checked against the primaries (E2):

    /probe-v1206-cantry|2026-12-03T20:41:58.408449713Z
    /probe-v1206-relay|2026-12-03T20:46:49.923410624Z
    /hz-proof-agent|2026-12-03T21:20:40.141181307Z

    _hz_baseline.txt and _hz_after.txt both contain all three values, identically — the reviewer's
    "identical before and after" is a true report of those files, not a rendering of one command.

Prose voice is now outside the quote, the judgement is attributed to the party that made it, and no
unsourced before/after column was printed.

## F5 — dangling "docs landing commit" pointer — FAIL (dangling pointer replaced by a wrong one)

The dangling reference is gone:

    $ grep -c 'docs landing commit' P31-17_CANARY_1207.md
    0            rc=1

But the replacement names a commit that does not hold the text the reader is holding. L6:

    **Commit:** `47b6a38a810a7fe2e6eb83f2313ef202a8d1104f` (the image's build commit — the subject of this canary; no docs-landing commit exists yet — the record copy of this artefact is committed as `77fba28` in `hermes_router`)

Measured, E1/E2:

    $ git -C /opt/data/plugins/hermes_router show 77fba28:P31-17_CANARY_1207.md | wc -l
    246
    $ git show 77fba28:P31-17_CANARY_1207.md | sha256sum
    7b59b3d1852114c31ccbff00f75d014c8d84459e895af7b46cb12b1bb2bea581
    $ git show 9a52f1d:P31-17_CANARY_1207.md | sha256sum
    4f7baaf9e3a6bb101873d86ae13e118559436d8292b953dab4d9c42b106e7d08
    $ git log -1 --format='%H %s' 77fba28
    77fba284dc9c0ebcd2b2f7ba6bb4224e88ec11ec P31-17B F5: sync the filed canary artefact to the reviewed copy …

`77fba28` holds the **pre-repair 246-line, 7b59b3d1** file — the text P31-17B rejected. The repaired
297-line, 4f7baaf9 text is committed at `9a52f1d`. So the sentence "the record copy of this artefact is
committed as 77fba28" is false of the artefact as committed one step later, and a reader following the
pointer lands on the defective version. **D3** — the dangling pointer was not closed, it was retargeted onto
a commit that holds the text this repair replaced. The fix is in the minimal list below (item 3), which also
handles the self-reference trap that naming `9a52f1d` alone would create.

## EXTRA CHECK 3 — THE TWO-HEAD HEADER

Honest where it matters, ambiguous where the artefact is read alone.

The repair account carries both fields, each labelled with what it is
(`P31-17C_CANARY_TEXTS.md:7-8`):

    verdict_sha_of_head: 9a52f1d4c643caafda6a163ea2560408f8698038 (the record commit carrying the repair — this unit's head)
    canary_subject_sha: 47b6a38a810a7fe2e6eb83f2313ef202a8d1104f (the image build commit the CANARY judged; unchanged by this unit)

That is the right split and it is stated, not papered over: the unit's head and the canary's subject are
different shas, and each is named for the role it plays. No reader of the repair account can mistake one for
the other.

The canary artefact itself, though, carries one sha and no pointer to the repair commit
(`P31-17_CANARY_1207.md:9`): `verdict_sha_of_head: 47b6a38a810a7fe2e6eb83f2313ef202a8d1104f`. `grep -n
'9a52f1d' P31-17_CANARY_1207.md` → no hits (rc=1). So the artefact, standing alone in the record tree,
claims its head is the build commit while its bytes live in `9a52f1d`. Not dishonest — the canary did judge
47b6a38 — but the field name over-promises, and this is the same drift D3 already names. Fold the fix in.

## THE THREE EXTRA CHECKS — ANSWERS IN ONE PLACE

1. **New overclaim introduced while the old one was removed? YES — two, both in F2's closing paragraph.**
   D1 "no canary container or port could reach it" (L12-13, L262) is false as measured: prod's 7701 answered
   200 from inside the canary relay's, the canary agent's and the canary server's own netns. D2 "Nothing in
   this canary executed on the prod host" (L250-251) is contradicted by the repair account's own `pct exec
   100` line. The three topology assertions the brief asked about are separately checked and **all three are
   true** — (a) `/docker/agent-core` absent on Hetzner, (b) prod on 7701, (c) no canary container mounting a
   prod path — though (a) is evidenced in the repair account rather than in the artefact, where it is only
   asserted.
2. **Withdrawal consistent everywhere? YES.** `grep -n -E 'not modified|not touched|untouched|PROVEN BY'` →
   three hits: the §6 heading (narrowed to "NOT RESTARTED, NOT RECREATED — PROVEN BY StartedAt + TOPOLOGY"),
   L247 (the quotation that withdraws the phrase), L264 ("untouched" with a different subject — the canary's
   scope, not prod's state). L12-13 and L19 both narrowed. No softened claim survived. The inconsistency is
   not a leftover of the old claim; it is two fresh claims (D1, D2) authored by the repair.
3. **Two-head header honest and unambiguous? HONEST IN THE REPAIR ACCOUNT, AMBIGUOUS IN THE ARTEFACT.**
   `P31-17C_CANARY_TEXTS.md:7-8` labels both shas by role and cannot be misread; the canary artefact itself
   carries only `verdict_sha_of_head: 47b6a38…` (L9) with zero occurrences of `9a52f1d`, so standing alone it
   claims a head whose bytes do not contain it. Not a papering-over of the split — an under-labelling of it.

## THE THREE FIXES, MINIMAL

1. **L12-13 and L262** — delete or narrow "no canary container or port could reach it". What is measurable:
   no shared volume, no shared filesystem, no port collision, and (if the operative's run log supports it)
   no request issued to 7701. Network reachability is not among them — prod's 7701 answered 200 from inside
   the canary relay's and server's netns.
2. **L250-251** — narrow "Nothing in this canary executed on the prod host" to what §6's own method
   supports: nothing executed inside the prod container; the only command against prod's daemon was a
   read-only `docker inspect` on CT100.
3. **L6** — point at the bytes the reader is holding, not at the rejected text. Naming `9a52f1d` alone has a
   self-reference trap (the next repair commit will be later still), so the honest minimal form is: "no
   docs-landing commit exists yet; the record copy is tracked at `P31-17_CANARY_1207.md` in `hermes_router`,
   first filed pre-repair at `77fba28` and repaired at `9a52f1d`". And give the artefact's own header the
   second sha the repair account already carries (`canary_subject_sha: 47b6a38…`, beside
   `verdict_sha_of_head`), so the artefact states its own split instead of only the account doing so.

Each is a text edit. None requires a new measurement, a re-run, a rebuild or a touch to any container.

## VERDICT

**FIX-FIRST.** F1, F3 and F4 now say what the evidence says and I checked them against the world rather
than against the repair account. F2's withdrawal is correct, consistent and complete — but the paragraph
that closes the gap puts back two claims the canary never measured, one of which I falsified by measurement
(reachability from inside the canary's own network namespaces) and one of which contradicts the sourcing the
same section rests on. F5's dangling pointer now points at the wrong commit. Two of five defects intact,
three fixes, all text.

Canary safe for P31-18 to consume as certification: **not yet** — the six measurements stand and the core
certification (image runs as a correct triple; prod not restarted or recreated) holds, but a certifier
reading "no canary container or port could reach it" would inherit a containment claim the canary did not
establish, and D3 leaves the record pointing at the rejected text. Safe immediately after fixes 1-3.
