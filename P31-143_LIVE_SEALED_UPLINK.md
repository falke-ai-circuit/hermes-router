# P31-143 — LIVE SEALED UPLINK verification

**unit:** P31-143
**owner:** operative = LIVE RIG (deploy and observe; no product code written)
**verdict_sha_of_head:** 69096fa18ad8f34b3005ca41e01ed0561e565066
**reviewed_by:** operative (self-measured — no second-party review)
**verdict:** PASS on the fix, with one blocking finding against the RIG BRIEF

---

## 0. Headline

The fix at 69096fa does what it claims on a live rig: under `--uplink-sec=require`
with an unreadable K1, the FORWARDER refuses locally by name and puts ZERO frames
on the wire; the pre-fix build at e15c277 opens plaintext, registers, and is refused
by the LISTENER. That is B1, measured live, fix vs parent, same rig, same cells.

**But the three cells the brief specified (P-a / P-b / P-c) do not measure the fix.**
I ran them against BOTH installs and they produced byte-identical results. Details in §5.
A PASS issued from those three cells alone would have been a false PASS — the exact
class of error that put `ghcr.io/...:v1.20.10` in the canary in the first place.

---

## 1. Provenance of the image actually run

The brief's core requirement: prove the image carries `69096fa`, because `v1.20.10`
does not (`git merge-base --is-ancestor 69096fa v1.20.10` → NO; v1.20.10 was cut at
`4727552`, the parent of the fix's base `e15c277`).

```
$ git -C /opt/data/tmp/probe123/wt-p3140 status --porcelain
(empty)
$ git -C /opt/data/tmp/probe123/wt-p3140 rev-parse HEAD
69096fa18ad8f34b3005ca41e01ed0561e565066
$ git -C wt-p3140 log --oneline -3
69096fa P31-140F: gate the outbound dial on the POSTURE, and invoke the pin callback
e15c277 P31-140: server uplink L1 dialer half — the outbound leg now seals
4727552 P31-127: cut v1.20.10 — version bump only
```

Source extracted by sha, never by working tree:

```
git archive --format=tar 69096fa | gzip -1 | ssh ... 'tar -xz -C /root/p3143/src'
221M    /root/p3143/src
```

Built twice, independently, and compared:

```
# on the VPS (Hetzner 128.140.61.103), golang:1.23-bookworm, CGO_ENABLED=0 GOFLAGS=-mod=vendor
$ go build -trimpath -buildvcs=false \
    -ldflags "-X github.com/falke-ai-circuit/probe/internal/version.Semver=1.20.11-p3143-69096fa" \
    -o /src/probe-v2 ./cmd/probe/
c9fe675b0c3eef57a600b3c18921a6e0a29e066ae71ccc4986993644da18965d  /src/probe-v2

# on the workstation, same extracted tree, same flags
c9fe675b0c3eef57a600b3c18921a6e0a29e066ae71ccc4986993644da18965d  /tmp/local_probe_v2
```

**Identical hash from two independent machines = the binary is that source state.**

Image:

```
$ docker image inspect probe:p3143-69096fa --format '{{.Id}} {{index .Config.Labels "org.opencontainers.image.revision"}}'
sha256:5d2b207232ff9843d0dc2fe22d6bfc92426f887d2412fc8aca487e15265c8918  69096fa18ad8f34b3005ca41e01ed0561e565066

$ docker image inspect ghcr.io/falke-ai-circuit/probe:v1.20.10 --format '{{.Id}}'
sha256:2bc4df24fa19f0dfc75a786491e83874915c1eaccf279a216198188f490e8af4
```

`5d2b207232ff ≠ 2bc4df24fa19` — the image run is NOT v1.20.10.

Binary inside the image, read back from the image itself:

```
$ docker run --rm --security-opt apparmor=unconfined --entrypoint sha256sum probe:p3143-69096fa /app/probe
c9fe675b0c3eef57a600b3c18921a6e0a29e066ae71ccc4986993644da18965d  /app/probe
```

**RIG DEVIATION (declared):** the committed Dockerfile cannot be built on this host.
Its `RUN` steps die because the daemon cannot load the docker-default AppArmor profile
(`apparmor_parser: executable file not found`) and 20.10 refuses `--security-opt` on
build (`The daemon on this platform does not support setting security options on build`).
`RUN go build` and `RUN npm ci` both abort the same way. I therefore built the binary
outside Docker with the identical toolchain/flags (above) and assembled an image by
`COPY` only — no `RUN` in the rig Dockerfile. The product source was not modified and
`wt-p3140` porcelain is empty. The binary hash is the provenance, not the Dockerfile.

Version stamp note: the first stamp `p3143-69096fa` was rejected by the server's own
ready-level parser (`normalizeSemver` → `vp3143` → first component non-numeric →
`{-1,0,0}` → `version-mismatch`), which stopped peer ADOPTION and made the whole rig
read as a dead fix. Re-stamped `1.20.11-p3143-69096fa` (suffix dropped by the parser,
`1.20.11 ≥ 1.20.0`). This was a rig defect, not a product finding.

---

## 2. The control on the control

A PASS at the fix means nothing unless the same rig FAILS at the parent. So I built
the parent too:

```
git archive e15c277 | gzip -1 | ssh ... 'tar -xz -C /root/p3143/prefix-src'
$ grep -c 'func TestP3140' prefix-src/internal/server/p3140_uplink_dialer_test.go
5                                   # vs 8 at 69096fa
$ grep -n 'sealPosture(cfg' prefix-src/internal/server/forward_uplink.go
244:func (f *UplinkForwarder) sealPosture(cfg relay.L1DialerConfig) bool {
        return cfg.Identity != nil && len(cfg.Identity.Priv) > 0      # ← the B1 gate
$ docker image inspect probe:p3143-pre-e15c277 --format '{{.Id}}'
sha256:c3d6ffc2b27c7f58af816e3d185f5aab2821e721e2ea47601c19101f20982fa7
```

Both images run through **one parameterised script**, non-overlapping ports, nothing
shared (`/root/p3143/discrim.sh <image> <label> <portA> <portB> <portC>`).
Prod untouched, verified on every run:

```
$ diff prod_before.txt prod_after.txt && echo PROD_UNCHANGED
PROD_UNCHANGED
# r6-c/r6-relay/r6-srv/c3-*/c2-* StartedAt identical before and after (2026-12-08T19:4x)
```

---

## 3. What the fix does — C5, the discriminating cell

B1's fail-open cannot be reached by the obvious route. Adoption (`applyPeerUplink`)
is what sets `forwardURL`, and adoption only happens after the peer link is up — which
under `require` already needs a working K1. So corrupting K1 before adoption just makes
B a chain root (`no uplink configured: relay_all cannot take effect on a chain root`)
and nothing dials at all. C4 measured exactly that on BOTH images: `b_local_refusal_mentions=5`,
`a_listener_refusals=1` (that one from the C3 control), i.e. **not discriminating**.

C5 therefore corrupts K1 **after** adoption, then restarts A so B's forwarder is forced
to re-dial on its own, with the posture still `require`:

```
STEP 0  restore B's healthy 32-byte K1 from the seed captured in C2      -> 32
STEP 1  A + B back on the SAME volumes (peer record + policies survive)
STEP 2  PUT peer upstream at THIS run's A; adoption wires forwardURL
STEP 3  overwrite /data/runtime/server_identity.key with 5 bytes          -> 20  (DEADBEEF + padding)
        # note: the store REFUSES to mint over it — "holds 20 bytes, want a 32-byte seed"
STEP 4  docker restart A  ->  B must re-dial
```

### fix 69096fa

```
2026/12/09 23:46:39 [forward] link fwd-srv-d313a0079516a0db dropped on its own: re-dial on a timer (500ms base, 30s cap, ±20% jitter)
2026/12/09 23:46:39 [l1] forward uplink: cannot resolve this server's K1 identity: session: server identity store unusable: /data/runtime/server_identity.key holds 20 bytes, want a 32-byte seed; refusing to mint over it — refusing the dial with PEER_SEC_REQUIRED rather than registering plaintext
2026/12/09 23:46:40 [forward] uplink re-dial refused by the peer (PEER_SEC_REQUIRED: forward: sealed handshake with ws://c5fix-a:7820/ws failed: PEER_SEC_REQUIRED: --uplink-sec=require needs this server's K1 identity, and none was supplied to the relay — refusing rather than dialling unsealed)
2026/12/09 23:46:40 [forward] uplink re-dial stopped after attempt 1: the peer refused or the target is gone — retrying cannot fix a decision
```

```
IMAGE=probe:p3143-69096fa
seals_before_corruption=3
seals_after_corruption=3
a_refusals_before=0
a_refusals_after=0                  <-- the listener was never reached
local_refusal_fix_wording=6         <-- refused HERE, by name, on the dialer
listener_refusal_pre_wording=0
```

### pre-fix e15c277

```
2026/12/09 23:48:00 [forward] uplink re-dial refused by the peer (PEER_SEC_REQUIRED: PEER_SEC_REQUIRED: this server requires a sealed uplink; the peer opened with no X-PROBE-Sec advertisement)
```

```
IMAGE=probe:p3143-pre-e15c277
seals_before_corruption=3
seals_after_corruption=3
a_refusals_before=0
a_refusals_after=1                  <-- A refused a PLAINTEXT registration that arrived
local_refusal_fix_wording=5         (peer-backend relay path only — see note)
listener_refusal_pre_wording=1      <-- A's wording, i.e. the fail-open reached the wire
```

The two reason strings name **where** the refusal happened:
`"none was supplied to the relay"` = the dialer refused locally (posture gate, the fix);
`"the peer opened with no X-PROBE-Sec advertisement"` = the listener refused an
already-open plaintext link (the fail-open, the parent).

Note on `local_refusal_fix_wording=5` at the parent: those 5 lines come from the
PEER-BACKEND relay path (`relay.go:424`), which has always gated on posture and is not
the fix. The forwarder half is the 1 line carrying A's wording. That is why a count of
the local phrase alone does not separate the builds — the *listener's* wording does.

---

## 4. Positive path — sealing works, and the pin is real on the wire

C1 (both `require`, healthy K1, forwarder dial forced via `relay_all`):

```
2026/12/09 23:40:00 [l1] uplink SEALED to srv-df79204ae7ba6400 (kdf=hmac-sha256/rfc5869, T=1b4b052f0140a68b, peer_fp=fa8ae27dd9a73cfa3571a1e6c9dd2bdea8883e53cafb230ca9a6f2b9e38d84fe)
2026/12/09 23:40:00 [l1] uplink SEALED to srv-df79204ae7ba6400 via ws://dfix-a:7800/ws (peer_fp=fa8ae27dd9a73cfa3571a1e6c9dd2bdea8883e53cafb230ca9a6f2b9e38d84fe)
2026/12/09 23:40:21 [l1] uplink SEALED to srv-df79204ae7ba6400 (kdf=hmac-sha256/rfc5869, T=51efa7f7ced0bffb, peer_fp=fa8ae27dd9a73cfa3571a1e6c9dd2bdea8883e53cafb230ca9a6f2b9e38d84fe)
```

**Log-counting pitfall, recorded so the next rig does not misread it:** ONE handshake
emits TWO lines — `relay/l1.go:306` (no `via`) and the server wrapper `relay/l1.go:335`
(append `via`). The forwarder's own seal is a SINGLE line with no `via` and a NEW
transcript. Hence `with_via=1 without_via=2` = 2 lines from the peer-backend handshake
+ 1 line from the forwarder handshake. `without_via=2` is NOT "two forwarder seals".

A's listener half, same transcript proving one handshake:

```
2026/12/09 23:40:00 [l1] pinned identity for peer srv-d313a0079516a0db at first sealed contact (fp=76abf2ec6c3fef5cb210ebca16a8cc0d4258344e5a14b8ae9c6b26928baa9099)
2026/12/09 23:40:00 [l1] SEALED link negotiated with srv-d313a0079516a0db (kdf=hmac-sha256/rfc5869, T=1b4b052f0140a68b, peer_fp=76abf2ec6c3fef5cb210ebca16a8cc0d4258344e5a14b8ae9c6b26928baa9099)
2026/12/09 23:40:21 [l1] SEALED link negotiated with srv-d313a0079516a0db (kdf=hmac-sha256/rfc5869, T=51efa7f7ced0bffb, peer_fp=76abf2ec6c3fef5cb210ebca16a8cc0d4258344e5a14b8ae9c6b26928baa9099)
```

C2 — the pin on B's durable record, compared against a fingerprint derived
**independently** from A's own key material (a small tool, `p3143_k1fp`, computing
`sha256(ed25519.NewKeyFromSeed(seed).Public())` — the file holds the 32-byte seed only):

```
B local.id                     = srv-d313a0079516a0db
B.peers[srv-df79204ae7ba6400].identity_fp     = fa8ae27dd9a73cfa3571a1e6c9dd2bdea8883e53cafb230ca9a6f2b9e38d84fe
A fingerprint (derived)        = fa8ae27dd9a73cfa3571a1e6c9dd2bdea8883e53cafb230ca9a6f2b9e38d84fe
MATCH                          = True
pinned_at                      = 2026-12-09T23:40:00Z
```

C3 — negative control, `allow-plaintext` dialer against the `require` listener:

```
2026/12/09 23:40:38 [relay] upstream refused registration: PEER_SEC_REQUIRED: this server requires a sealed uplink; the peer opened with no X-PROBE-Sec advertisement
C seal lines (must be 0): 0
2026/12/09 23:40:38 [l1] peer refused: this server requires a sealed uplink (--uplink-sec=require) and the peer advertised none
link_state: "auth-rejected", state_detail: {"refusal_code":"PEER_SEC_REQUIRED", ...}
```

---

## 5. BLOCKING FINDING — the briefed cells do not discriminate

The brief defined P-a/P-b/P-c. Run against the parent, **every one of them passes
identically**:

| cell | fix 69096fa | pre-fix e15c277 | discriminates? |
|---|---|---|---|
| P-a forwarder seals, no `via` | `total=3 with_via=1 without_via=2` | `total=3 with_via=1 without_via=2` | **NO** |
| P-b pin on B's record == A's fp | `MATCH=True` | `MATCH=True` | **NO** |
| P-c allow-plaintext refused by name | refused, 0 seals | refused, 0 seals | NO (it is a control) |
| C5 corrupt-K1 after adoption | local refusal, `a_refusals_after=0` | plaintext reached A, `a_refusals_after=1` | **YES** |

Why P-a passes at the parent: `sealPosture(cfg)` at e15c277 is
`cfg.Identity != nil && len(Priv) > 0`. With a **readable** K1 that is `true`, so the
forwarder runs the handshake and seals — correctly. B1 only manifests when the K1 is
**unreadable**, which is the state the briefed cells never create.

Why P-b passes at the parent: the pin is already on B's record before any forwarder
dial, because peer-link ADOPTION seals first and `pinPeerIdentity` never overwrites
(`l1_pin.go`). `pinned_at` in C1 is 23:40:00 — the adoption instant — while the
forwarder's seal is 23:40:21. So the matching `identity_fp` is **not attributable to
B2's callback live**; it is masked by the peer-backend path. B2's live invocation is
**NOT independently proven by this rig**, and no arrangement of this rig can prove it,
because adoption (which sets `forwardURL`) requires the very link that pins first.
B2 remains proven only by the source-level mutation at P31-145 (`M-B2` reds exactly the
pin cell). Recorded as a carried limitation, not a PASS.

**Consequence for the gate:** a PASS for P31-143 must rest on C5, not on the three
briefed cells. Issued from the briefed cells alone this rig would have certified the
parent — a false PASS of exactly the kind that put v1.20.10 in the canary.

---

## 6. Teardown / hygiene

```
PROD_UNCHANGED              (every run, StartedAt diff of 8 prod containers)
all p3143-*/d*-*/c5*-*/pre-* containers removed
networks p3143-net, p3143-pre-net, p3143-d-* removed
volumes removed with them
ports 7796-7832 released
```

No product byte written. `wt-p3140` porcelain empty at start and at close.
Rig artefacts kept on the VPS at `/root/p3143/discrim/{fix,pre}/` with the exact
outputs quoted above (`c1_*`, `c2_*`, `c3_*`, `c4_*`, `c5_*`).

---

## 7. Verdict

**PASS** for the fix at `69096fa`: under a live rig, with an unreadable K1 and
`--uplink-sec=require`, the forwarder now refuses **locally by name with zero frames on
the wire**, where the parent opened plaintext and was refused by the listener. Image
provenance is the binary hash, reproduced identically on two machines.

**FIX-FIRST for the RIG BRIEF** (not for the code): the specified P-a/P-b/P-c cells
pass at the parent and therefore cannot certify this fix. C5's shape
(corrupt-K1-after-adoption, then force the forwarder re-dial) is the live cell that
measures B1 and must be part of any re-run.

**Carried, non-blocking:** B2's live pin attribution (masked by adoption); the
observability gap noted in P31-140F (a `require` dial refused for want of this server's
own K1 is visible only as a log line, no counter analogous to
`noteL1PinnedPlaintextAdmission`).
