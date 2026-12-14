# P31-160 — seal key survives a container recreate on BOTH hosts

unit: P31-160
owner: operative
hosts: ovh CT100 `operator-op01-probe-1-v12012` (now `ad54b9dae9eb`, image index `sha256:c678d520…`) | radxa-e54c `probe-radxa-v12012` (now `20b954d2860c`, arm64 id `sha256:9b84a1c3…`)
key: ovh **ABSENT pre-change** -> `aac03656fc6e3cd498735e6a50b78fa0beccbef46d2e98eb2718f7b125324816` (created in the mount, unchanged across 3 recreates) | radxa `78b16f5c0525c7532c0d3872b1f30ac96f6ec95f9bfb4437efe96ed2b28d380b` -> `78b16f5c…d380b` (EQUAL)
suite: C1..C6 -> C1 PASS, C2 PASS, C3 PASS, C4 PASS, C5 PASS, C6 PASS (radxa VERIFIED live, not operator-reported)
reviewed_by: reviewer
verdict: NEEDS-REVIEW
verdict_sha_of_head: 149722b8c6f3b4e51054ddf708676d3cbb337a3b
open: OVH had no seal key at all before this unit (key created inside the mount at 19:40:12Z), so on OVH persistence is proven for keys created after the change, not for a pre-existing one; balrog-win mirror reports FORWARD_MIRROR_HAS_NO_LIVE_UPSTREAM (pre-existing relay-link condition, 0 unseal errors).

## Change (host config, no image/port/data-dir change)

Same image index `sha256:c678d5209219b6e500619c8cec5b1ca56fe7a83c3023726d43a84acff3103e3e`
(ovh amd64 id `c678d5209219`, radxa arm64 id `9b84a1c3077e`, label version 1.20.12), same cmd, same ports,
same restart policy, same binds — one bind added per host:

    ovh   /docker/agent-core/data/workspace-operative/probe/secrets  -> /var/lib/probe  (rw, bind, mode 700 root:root)
    radxa /home/radxa/probe-secrets                                  -> /var/lib/probe  (rw, bind, mode 700 radxa:radxa, key 600)

Container args were NOT hand-written: a generator (`p31160/genrun.py`) reads `docker inspect` and re-emits the
existing container with the image pinned by digest, every Binds entry, PortBindings, Env, WorkingDir and the full
Cmd vector, plus the extra `-v`. Verified present in the emitted line on both hosts:

    ovh : -v …/probe/secrets:/var/lib/probe  -p 0.0.0.0:7701:7701/tcp  --restart unless-stopped
    radxa: -v /home/radxa/probe-secrets:/var/lib/probe  -p 7701:7701/tcp  --restart unless-stopped

## C1 PRE-KEY IDENTITY — PASS

ovh (pre-change container `8cad8dc4f55d`, 19:37Z) — **no key existed**:

    $ pct exec 100 -- docker exec operator-op01-probe-1-v12012 sh -c 'ls -la /var/lib/probe; sha256sum /var/lib/probe/secret.key'
    /var/lib/probe: No such file or directory
    sha256sum: /var/lib/probe/secret.key: No such file or directory
    $ find / -name secret.key -not -path '/proc/*'      -> nothing
    $ pct exec 100 -- docker cp operator-op01-probe-1-v12011-parked:/var/lib/probe/secret.key …
    Could not find the file /var/lib/probe/secret.key in container …   (parked v1.20.11 has none either)

radxa (pre-change container `b71d4ba82336`, 19:41:16Z) — key present, copied out to two host paths before any change:

    $ docker exec probe-radxa-v12012 sh -c 'sha256sum /var/lib/probe/secret.key; stat -c "size=%s mtime=%y" …'
    78b16f5c0525c7532c0d3872b1f30ac96f6ec95f9bfb4437efe96ed2b28d380b  /var/lib/probe/secret.key
    size=32 mtime=2026-12-11 14:59:26.000000000 +0000
    $ docker cp probe-radxa-v12012:/var/lib/probe/secret.key /home/radxa/probe-backup/secret.key.p31160-pre
    $ sha256sum /home/radxa/probe-backup/secret.key.p31160-pre /home/radxa/probe-secrets/secret.key
    78b16f5c…d380b  /home/radxa/probe-backup/secret.key.p31160-pre
    78b16f5c…d380b  /home/radxa/probe-secrets/secret.key

## C2 MOUNT EXISTS ON A FRESH CONTAINER — PASS

    $ pct exec 100 -- docker inspect operator-op01-probe-1-v12012 --format '{{range .Mounts}}…'
    bind /docker/agent-core/data/logs/falke/probe -> /data/logs rw=true
    bind /docker/agent-core/data/workspace-operative/probe/secrets -> /var/lib/probe rw=true
    volume /var/lib/docker/volumes/operator-op01_probe-data/_data -> /data rw=true
    bind /docker/agent-core/data/workspace-operative/probe/runtime -> /data/runtime rw=true

    $ docker inspect probe-radxa-v12012 --format '{{range .Mounts}}…'      (radxa)
    bind /home/radxa/probe-data -> /data rw=true
    bind /home/radxa/probe-secrets -> /var/lib/probe rw=true

`Destination=/var/lib/probe`, `Type=bind`, host source dir, `RW=true` on both hosts. Not a named volume.

## C3 RECREATE PROVES PERSISTENCE — PASS

ovh — key materialised inside the mounted dir on first seal, then survived `docker rm -f` + `docker run` three times:

    19:40:12  PUT /api/v1/credentials/p31160-canary  -> {"ok":true,…}
              inside: aac03656fc6e3cd498735e6a50b78fa0beccbef46d2e98eb2718f7b125324816
              host  : aac03656fc6e3cd498735e6a50b78fa0beccbef46d2e98eb2718f7b125324816
                      600 root:root 32 2026-12-14 19:40:12.852411384 +0000
    BEFORE_RM 0c2a03b31645 19:39:38Z -> rm -f -> run -> df2e06f75ec8 : aac03656…4816 (mtime 19:40:12 preserved)
    BEFORE_RM df2e06f75ec8 19:40:27Z -> rm -f -> run -> ad54b9dae9eb : aac03656…4816
    host dir after 3 recreates: only secret.key   (canary entry dropped: GET /api/v1/credentials -> {"count":0})

radxa — pair side by side, 2 recreates:

    PRE  (b71d4ba82336, image-layer key)     78b16f5c0525c7532c0d3872b1f30ac96f6ec95f9bfb4437efe96ed2b28d380b
    POST (20b954d2860c, bind-mounted key)    78b16f5c0525c7532c0d3872b1f30ac96f6ec95f9bfb4437efe96ed2b28d380b
    host file /home/radxa/probe-secrets/secret.key  78b16f5c…d380b
    size=32 mtime=2026-12-11 14:59:26.000000000 +0000   (original mtime preserved through recreate)

## C4 PEERS STAY SEALED — PASS

radxa (the host that actually holds a sealed peer token; `token_sealed` still 60 chars, unchanged `token_fp=7b30e8dd`):

    $ docker exec probe-radxa-v12012 cat /data/runtime/servers.json | python3 …   (parsed on host, no plaintext printed)
    radxa-e54c upstream= ws://139.99.209.235:7701/ws token_fp= 7b30e8dd token_sealed_len= 60 enabled= True
    $ curl -s -X POST …/api/v1/peers/radxa-e54c/action -d '{"action":"dial-now"}'
    {"ok":true,"data":{"id":"radxa-e54c","state":"dialing"}}
    $ docker logs probe-radxa-v12012 | tail
    [relay] connected to upstream ws://139.99.209.235:7701/ws (id=radxa-e54c, transport=7701, candidate 1/1)
    $ docker logs probe-radxa-v12012 | grep -ciE 'unsealable|auth-rejected'  -> 0
    $ GET /api/v1/peers/radxa-e54c  -> connected, no state_detail.token_unsealable

ovh (receiving end; the sealed uplink re-authenticates to it after every recreate):

    [servers] peer up id=radxa-e54c link=radxa-e54c         19:40:40 / 19:41:27 / 19:41:50 / 19:46:14
    [servers] peer up id=radxa-e54c link=fwd-srv-073dd2f8   19:46:10
    [server] relay connected: id=radxa-e54c, magic=0x9D    19:46:42
    $ GET /api/v1/agents/radxa-e54c            -> 200   (authenticated call through the carried host agent)
    $ GET /api/v1/topology                     -> nodes 3 edges 2 (server, radxa-e54c, gorproxmox)
    $ docker logs … | grep -ciE 'unsealable|auth-rejected'  -> 0
    servers.json: radxa-e54c last_seen=2026-12-14T19:46:14Z state_reason=socket_open admission=admitted token_fp=7b30e8dd

No peer reported `token unsealable`; no key was hand-restored at any point after the mount was in place.

## C5 ROLLBACK — PASS (pre-change containers kept stopped-but-present)

    ovh   : operator-op01-probe-1-v12012-pre160  id 8cad8dc4f55dd9fe…f8f1  image sha256:c678d520…  StartedAt 2026-12-14T17:33:54.258599793Z  exited
    radxa : probe-radxa-v12012-pre160            id b71d4ba823368a69…e23d3  image sha256:9b84a1c3…  StartedAt 2026-12-14T17:45:06.382946831Z  exited

Rollback (one line per host, restores the exact pre-unit container INCLUDING its image-layer key):

    pct exec 100 -- sh -c 'docker rm -f operator-op01-probe-1-v12012; docker rename operator-op01-probe-1-v12012-pre160 operator-op01-probe-1-v12012; docker start operator-op01-probe-1-v12012'
    docker rm -f probe-radxa-v12012 && docker rename probe-radxa-v12012-pre160 probe-radxa-v12012 && docker start probe-radxa-v12012      (on radxa)

Extra safety net: radxa key backup `/home/radxa/probe-backup/secret.key.p31160-pre` (78b16f5c…), OVH key lives only in
`/docker/agent-core/data/workspace-operative/probe/secrets/secret.key` (aac03656…, sha equal inside and outside).

## C6 BOTH HOSTS — PASS, both VERIFIED live

radxa was reached from the OVH host with `sshpass -p radxa ssh radxa@100.71.4.28` (password auth; root key still refused).
C1/C2/C3/C4 were re-run there with the container inspected on the host itself — no cell is operator-reported.

Side effect to note (not caused by the mount): any recreate changes the container-hostname identity, so
`identity.name` moved 8cad8dc4f55d -> 0c2a03b3 -> df2e06f7 -> ad54b9da (ovh) and b71d4ba82336 -> ff7f4247 -> 20b954d2860c (radxa).
Peer identity is unaffected (`local_id srv-073dd2f8`, `token_fp 7b30e8dd` unchanged).

## Evidence files

ovh host (falke-ovh): `/root/p31160/` — run_ovh.sh (generated run line), ovh_peers.json, ovh_agents.json, ovh_c4.out
radxa: `/home/radxa/p31160_run.sh`, `/home/radxa/radxa_c3c4.sh`, `/tmp/p31160_srv.json`, `/home/radxa/probe-backup/secret.key.p31160-pre`
