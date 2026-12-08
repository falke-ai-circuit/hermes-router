P31-121: canary v1.20.8 on Hetzner — verdict FAIL

C1 image identity PASS: local Id sha256:4bcb2d9aac6db81a992db218a772d18f670c8efa242669f8b196e62fcb703a3c
== amd64 config digest of index sha256:03b5e5da981f…; revision label 9de8971c7cf4795b0b9d9939eb49348a470f90c2;
label/banner/health all 1.20.8.
C2 parallel PASS: canary on 7724/7725, own volumes; prod operator-op01-probe-1-v1206 StartedAt
2026-12-04T12:17:04.088530307Z identical at 09:02:06Z and 09:21:09Z (diff IDENTICAL).
C5 basics PASS: health ok, /openapi.json 200 41474B, /api/v1/chain 200, relay links 1,
exec through relay exit_code=0 principal=root.

C3a FAIL. Direct leg, e2e OFF on both ends, canary121c-revoked revoked and reconnecting:
21,065 agent log lines contain 0 occurrences of FORWARD_AGENT_REVOKED and 0 [policy] lines;
7,019 bare "close 1006 unexpected EOF" + redial loop. server_ws.go:446 deny branch calls
conn.Close() with no writeForwardRefusal(), pinned by TestP3120_DirectRevokedAgentStillRefused
("the proof is the close, not a payload"). P31-33 fixed the relay leg only.

C3b PASS with both sides plaintext, FAIL on the shipped posture. Relay leg, e2e OFF: the named
refusal reaches the agent 10x, verbatim "admission refused: FORWARD_AGENT_REVOKED — … is on the
deny list (relayed id relay/hzp31121c/canary121c-revoked, matched bare name …)". Same relay, same
revoke, default --e2e=true: 0 FORWARD_ codes, 7,008 "e2e decrypt error … message authentication
failed". writeForwardRefusal (forward_policy.go:701) writes the envelope UNSEALED, and prod runs
--e2e=true, so no named refusal reaches any agent. Same writer on the shape gate: 8 codes at
e2e=false, 0 codes / 5,848 decrypt errors at e2e=true.

C4 slot release PASS: 0 -> 0 channels after 41 refused relay attempts, 41 "refused channel … released",
0 FORWARD_MAX_AGENTS (v1.20.6 leak gone), innocent agent active via relay, exec exit 0. Carried,
not charged: on the default posture with any deny list in force an innocent RELAYED agent is refused
(FORWARD_AGENT_REVOKED, "sealed and a deny list is in force") — measured identical on v1.20.7
(3,913 vs 4,267 refusals, both channels 0), so pre-existing, not a v1.20.8 regression.

Branch-built disclosure: v1.20.8 tag = 9de8971 on p30-01/topology-identity, NOT an ancestor of
origin/main 9d3b4a4 (merge-base --is-ancestor -> 1). Not released.

Fix reported, not applied (no product byte written): (1) server_ws.go:446 must call
writeForwardRefusal(..., RefusalAgentRevoked, …) before Close and the P3120 cell re-pinned to assert
the code; (2) forward_policy.go:701 must seal the refusal on the socket's negotiated session like
encryptAgentFrame, and internal/relay/relay.go refuseDownstreamChannel likewise.

Evidence: /opt/data/tmp/probe123/P31/_p31121_{b,c,d,e,fg,h,i,final}.out and _p31121_prod_{before,close}.txt
(prod files byte-identical, sha256 161f74f20251e0d9…). Teardown: control containers/volumes removed;
canary triple kept on 7724/7725; 7726/7727 and 7716/7717 untouched.
