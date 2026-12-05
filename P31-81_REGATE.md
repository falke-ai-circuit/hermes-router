# P31-81 — independent re-gate of P31-80 (the fourth and fifth doors)

owner: reviewer=p3180-regate
unit: P31-81 — independent re-gate of P31-80. P31-80 closed NEEDS-REVIEW because the parent
wrote the acceptance and ran the checks, so no independent read of it existed.
unit head (reviewed object): f1391d46f59dc674ddd12f7519855628ade95657, base ae85ff22a018bfb9ce038f1f6a7192b3c7ea52ec
repo: /opt/data/tmp/probe123/wt-p3181 (my own worktree, detached @ f1391d4, porcelain 0). wt-p3001 never touched.
toolchain: /opt/data/go/bin/go1.23.12, GOROOT=/opt/data/sdk/go1.25.0-stock, GOTOOLCHAIN=local, GOFLAGS=-mod=mod
reviewed_by: reviewer=p3180-regate (independent of P31-80's author and of its parent-authored verdict)
verdict: FIX-FIRST
verdict_sha_of_head: f1391d46f59dc674ddd12f7519855628ade95657

**Headline answer: the door list is NOT complete.** Four paths that refuse a relayed channel which has
a composed id and no registration still ORPHAN the record — #1 `E2E_KEY_REQUIRED` (readable frame),
#3/#7 the L3 seq fault, #6 not-an-envelope, #12 route-verify under `enforce` — each measured RED on
this head with a cell that builds the state the list is about, and each leaving an honest fresh-socket
peer answered `RELAY_CHANNEL_ALREADY_SEALED` for the process life. A fifth (#15 `admitInbound`) orphans
by code and is left unmeasured. A fourth control in the same test file cannot fail. P31-80's two drops
are correct and their cells genuinely bite; the enumeration around them is not.

---

## A. THE ENUMERATION (headline question)

Every path in `internal/server` that can refuse or tear down a relayed channel **with a composed id
and no registration** (`vc.composedID() != ""`, `vc.agentID == ""` — i.e. the sealed exchange
completed and registration has not assigned an id). Status is from the code at f1391d4; MEASURED rows
carry the cell that produced the verdict.

| # | site | arm | class | verdict |
|---|---|---|---|---|
| 1 | relay_ws.go:658 | `E2E_KEY_REQUIRED` — readable frame on an E2E-active server | refuse+continue, no drop | **ORPHANS — MEASURED** (`TestP3181_CleartextDowngradeOnNegotiatedChannel`) |
| 2 | relay_ws.go:759-764 | ADMISSION POINT 1 — sealed + deny list in force | token'd drop | DROPS (P31-80) — MEASURED, M1 turns it RED |
| 3 | relay_ws.go:813 | L3 seq fault at this ENDPOINT (site 2's twin) | `releaseRefusedRelayChannel`, no drop | **ORPHANS — MEASURED** (`TestP3181_SeqFaultOnNegotiatedChannel`) |
| 4 | relay_ws.go:861-865 | `relayedOpenL3Drop` — unopenable pre-registration frame | token'd drop | DROPS (P31-78) |
| 5 | relay_ws.go:875 | `relayedOpenNoKey` | refuse, no drop | NOT-REACHABLE — a composed record means `openRelayedEndpointFrame` resolves a key (relay_l3_endpoint.go:88-97) |
| 6 | relay_ws.go:885 | `relayedOpenNotEnvelope` — opens, is not an envelope | refuse+continue, no drop | **ORPHANS — MEASURED** (`TestP3181_NotEnvelopeOnNegotiatedChannel`) |
| 7 | relay_ws.go:964 | seq fault, second dispatch site (`!frame.Cleartext` branch) | `releaseRefusedRelayChannel`, no drop | **ORPHANS — code; same arm as #3, same fix** |
| 8 | relay_ws.go:1030-1036 | nameless band (`info.Name == ""` + deny in force) | token'd drop | DROPS — and NOT-REACHABLE: see §B1. Dead band, not a door |
| 9 | relay_ws.go:1057-1061 | `relayShapeRefusal` band | token'd drop | DROPS (P31-80) — base RED / head GREEN measured |
| 10 | relay_ws.go:1108-1111 | binding comparison (proven ≠ declared) | **bare** `dropL3Session`, no token | DROPS — CLOSED, but ungated; see §B2 |
| 11 | relay_ws.go:1159-1161 | BINDING INVARIANT backstop | **bare** `dropL3Session`, no token | DROPS — ungated backstop, unreachable in production (BINDING INVARIANT BROKEN count over the suite = 0) |
| 12 | relay_ws.go:1179 | `applyRouteVerify` refusal (`AGENT_ROUTE_ID_MISMATCH`) | refuse, no drop | **ORPHANS — MEASURED** under the shipped `enforce` posture (`TestP3181_RouteVerifyArmOnNegotiatedChannel`) |
| 13 | relay_ws.go:1193 | deny refusal for a NAMED registration | refuse, no drop | NOT-REACHABLE for this class — MEASURED twice: with E2E on, #2 answers first (`FORWARD_AGENT_REVOKED`, "un-nameable arrival"); under `--e2e=false` the arm fires (`FORWARD_AGENT_REVOKED`, "matched bare name p3180-proven-x") and `recordInstalled=false` — no exchange ran, so there is no record to orphan (`TestP3181_DenyArmCannotOrphanAComposedRecord`, PASS) |
| 14 | relay_ws.go:1231 | payload-seal floor under `require` | refuse, no drop | NOT-REACHABLE for this class: the record this channel just installed has `transport == vc`, so `l3SessionLiveFor(agentID, vc)` returns non-nil and the floor returns nil (payload_seal_posture.go:124) |
| 15 | relay_ws.go:1240 | `admitInbound` rate/concurrency refusal | log + continue, no release, no drop | **ORPHANS — code** (not measured; needs a link at max_agents with a negotiated channel) |
| 16 | relay_ws.go:1533-1534 | `channel_close`, unregistered | token'd drop | DROPS (P31-78) |
| 17 | relay_ws.go:1631-1636 | `channel_close`, registered | bare drops on `filed`/`agentID` | DROPS — out of this class (`agentID != ""`); owned-gated at :1553 |
| 18 | relay_ws.go:1764-1765 | `cleanupRelaySession` — link loss, unregistered | token'd drop | DROPS (P31-78) |
| 19 | relay_sec.go:537-549 | handshake failed / aborted | `dropL3Session(composed)` + `dropSealedSession` on abort; refusal path via `recs.dropL3` | DROPS |
| 20 | relay_ws.go:1405,1419 | `channel_open` refusals (dup id, max_agents) | refuse, no drop | NOT-REACHABLE for this class — a compose exists only after an exchange, which needs an open channel |

**Four measured ORPHANS (#1, #3, #6, #12) + one code-read orphan (#15), and one ungated door inside
the six (#10/#11), out of twenty enumerated sites.** The list in the source names six. Each of the four
measured ones is reachable by a relay with one frame on a channel it opened — the same threat shape as
door 2 on P31-80's own list, which P31-78 treated as a real door.

### A.measure — the cells and their output

Probes live OUTSIDE the reviewed tree (`/opt/data/tmp/probe123/p3181/probe`), against the head.

```
$ go1.23.12 test ./internal/server -count=1 -run 'TestP3181_' -v
    A: cleartext frame on a negotiated channel: code="E2E_KEY_REQUIRED" recordGone=false stillInstalled=true
    A: reason="E2E_KEY_REQUIRED: relay p3180-r1 channel 311: plaintext frame on an E2E-active server — refusing the silent downgrade (E2E_KEY_REQUIRED)"
--- FAIL: TestP3181_CleartextDowngradeOnNegotiatedChannel (2.77s)
    B: sealed non-envelope at seq 1 on the negotiated channel: recordGone=false stillInstalled=true
--- FAIL: TestP3181_NotEnvelopeOnNegotiatedChannel (2.83s)
    C: authentic frame at seq 5 on the negotiated channel: recordGone=false stillInstalled=true
    [server] relay p3180-r1 channel 311: L3 seq fault at this ENDPOINT — channel torn down (l3 link fault: ... expected-next 1 observed 5)
--- FAIL: TestP3181_SeqFaultOnNegotiatedChannel (2.39s)
    D: recordGone=false | honest fresh-socket peer: keys=false code="RELAY_CHANNEL_ALREADY_SEALED" admitted=false
--- FAIL: TestP3181_LockoutAfterSixthDoor (2.50s)
    G: route-verify enforce on a negotiated channel: code="AGENT_ROUTE_ID_MISMATCH" recordGone=false stillInstalled=true
    G: reason="AGENT_ROUTE_ID_MISMATCH: relayed on link p3180-r1 channel 311: claimed agent_id \"p3181-claimed-something-else\" is not the id this server admitted (\"relay/p3180-r1/p3180-proven-x\") ..."
--- FAIL: TestP3181_RouteVerifyArmOnNegotiatedChannel (2.38s)
FAIL	github.com/falke-ai-circuit/probe/internal/server	10.495s
```

Cell G's claim header is written by the RELAY on `channel_open`, before any exchange, so a mismatching
claim needs no cooperation from the agent — under `enforce` it is a one-frame door.

Cell D is the consequence: after ONE cleartext frame, an honest peer on a fresh socket, same link,
same name, clean frames, is answered `RELAY_CHANNEL_ALREADY_SEALED`. That is the user-visible lockout
the whole chain is about, reproduced through a door the list does not have.

---

## B. THE SIX SPECIFIC ITEMS

### B1. (1) THE DOOR-4 SITE — **HOLDS** (and :988 is provably a band, not a door)

The author's site move is correct and I re-measured it rather than taking the log:

- The arm that answers a SEALED nameless registration is ADMISSION POINT 1. My deny cell reached it
  and quoted it: `code="FORWARD_AGENT_REVOKED"`, reason "carries a payload this hop cannot read
  (sealed) and a deny list is in force: an un-nameable arrival cannot be cleared". The drop at :759
  is on that arm, under the record's token. **Right site.**
- `:1030` (:988's band) is **unreachable**, and I can close that question rather than repeat it:
  reaching it needs a READABLE frame with `info.Name == ""` on a channel that has a composed record.
  A composed record implies a completed exchange, so the registration frame is either L3-sealed —
  refused at #2 first, the author's own argument — or cleartext, refused at #1 (:658) on every
  shipped E2E-on server, and under `--e2e=false` the exchange itself is refused at #2 whenever a deny
  list is in force, so the composed id never exists. Both branches measured above.
- Consequence for the record: `:1030` is dead code carrying a comment that explains itself the wrong
  way twice ("this branch is reached only by a READABLE frame" — under E2E it is not reached at all;
  "means no exchange ran" — a readable frame on a composed channel is refused upstream). It is
  harmless, and it is not one of the six doors. **A sixth door is not here.**

### B2. (2) THE TOKEN — **the token is sound; the comment about it is false**

Re-derived with my own mutant (M3), not the parent's:

```
===== M3: ownership token removed from dropL3SessionOwnedBy (my own mutant) =====
marker_on_disk=1
BUILD_RC=0
--- PASS: TestP3180_ShapeDoorDropsRecord (0.60s)
--- PASS: TestP3180_NamelessDoorDropsRecord (4.56s)
    OVER-DROP: the old channel's teardown took the replacement channel's live record — the ownership token did not stop it (P28-14 hazard)
--- FAIL: TestP3180_OwnershipTokenStopsOverDrop (1.31s)
--- PASS: TestP3180_CarryTier1ComposedIDIsNotEmpty (0.59s)
restore marker_on_disk=0 porcelain=0
```

Same shape as the parent's result: only the token cell goes RED. The token is load-bearing and its
cell bites.

**The question the parent did not ask.** Can two distinct `virtualConns` compare equal where they
should not? No. `Conn` is an interface with `*websocket.Conn` and `*virtualConn` as its only
implementers; `rec.transport != owner` with both sides a `*virtualConn` is a pointer comparison, and
`nil` is checked first (l3_terminus.go, the guard I mutated). There is no value type, no wrapper, no
copy: every `virtualConn` in the tree is heap-allocated once at channel open (relay_ws.go:1438) and
passed by pointer. The token cannot confuse two channels.

**But over-drop is not unreachable by construction, because two doors drop with a BARE key.**
`:1109` and `:1159` call `s.dropL3Session(filed)` with no ownership question, while `:1602` states:

```
// The full set, each gated on the RECORD's own ownership token (dropL3SessionOwnedBy), is:
```

That sentence is **false at its own door 6** — the binding comparison it names drops bare. I tried to
exploit it and could not: my cell builds P31-80's exact over-drop state (negotiate, revoke the
composed id, replace with a fresh record, then make the OLD channel send a mismatched registration)
and the frame dies at `relayedOpenL3Drop` instead — because the old channel's keys cannot open a frame
against the *new* record's ledger, and that refusal path (`:861`) *is* token'd:

```
    [l3] payload frame from relay/p3180-r1/p3180-proven-x did not authenticate under its session keys
    [server] relay p3180-r1 channel 321: L3 frame did not authenticate — dropped, never parsed
    B2: closed=2 aStillLive=true | B's fresh record installed (owned by B)
    B2: after A's mismatched registration: code="" B'sRecordSurvived=true
--- PASS: TestP3181_OverDropThroughBindingArm (3.78s)
```

So the answer is: **over-drop is unreachable in production, but the reason is the ledger, not the
token.** A channel that no longer owns the record cannot produce a frame that opens under it. The
token is the second line, not the first — and the comment credits it with work the ledger does. That
is the same class of overstatement P31-78 was closed on (a sentence that claims more than the code).

### B3. (3) THE BYSTANDER CLAIM — **DOES-NOT-HOLD. Cell C cannot fail.**

`p3180CleanNameNegotiates` asserts a never-locked name negotiates and installs a record, "so the drop
cannot be a blanket teardown of the link or a drop that reaches a bystander's keys". **It is measured
incapable of failing for that purpose.** I replaced the key-scoped drop at door 4 with a LINK-WIDE
drop of every record on the link — the blanket teardown the control claims to exclude — and all four
cells stayed GREEN:

```
===== M2: drop becomes LINK-WIDE (does the bystander control bite?) =====
marker_on_disk=2
BUILD_RC=0
--- PASS: TestP3180_ShapeDoorDropsRecord (0.47s)
--- PASS: TestP3180_NamelessDoorDropsRecord (4.61s)
--- PASS: TestP3180_OwnershipTokenStopsOverDrop (1.27s)
--- PASS: TestP3180_CarryTier1ComposedIDIsNotEmpty (0.34s)
restore marker_on_disk=0 porcelain=0
```

The reason is structural, not incidental: cell C runs the bystander's negotiation **after** the
refusal, so the bystander's record does not exist when the bad drop fires. A link-wide drop at door 4
deletes records that exist at that moment; C's record is created afterwards and is therefore untouched.
To bite, the control must have the bystander's record installed **before** the refusal and assert it
survives. This is P31-78's D3c defect in a new costume: right value, wrong reason, no failure mode.
**Finding: one of P31-80's four cells is decoration.**

### B4. (4) THE §C1 CORRECTION — **substantively accurate; the edit was the wrong call**

The correction is **true**, re-measured at this head (cell D):

```
    D: at the tier-1 carry site: boundName()="p3180-proven-x" composedID()="relay/p3180-r1/p3180-proven-x"
       relayedL3ID(link,bound)="relay/p3180-r1/p3180-proven-x" equal=true
```

`composedID()` is non-empty at relay_blind.go's tier-1 site and equals `relayedL3ID(link,bound)`, so
P31-78's struck reason was false and P31-80's replacement text is right. The **method** was wrong:

- `/opt/data/tmp/probe123/P31` is **not a git repository** (`git rev-parse --show-toplevel`: "not a git
  repository ... stopping at filesystem boundary"), and `P31-78_NAME_BIND_REMEDIATION.md` is **not
  tracked** in the repo that holds the other P31 artefacts (`git ls-files | grep P31-7` lists 73/75/77/79
  only). So there is no diff, no author, no timestamped record of the edit — only the current bytes.
- The edit broke the artefact's own integrity claim: `P31-78_CLOSE.md:6` certifies "14154 B,
  sha256 1c564fe8…", and the file on disk is **16255 B, sha256 8dcbd430…**. The close record now
  describes a document that no longer exists, and nothing says who changed it or why.

**Rule for next time:** never edit another unit's artefact in place. Append a dated CORRECTION block
under the original text — `corrected_by: P31-80 at <head>; sha_corrected: <old>; finding: <what was
false>; replaced_reason: <new>` — so both the false claim and its correction stay in the record and the
artefact's certified sha continues to verify. If the original must change, publish a NEW file
(`…_v2.md`) and have the correcting unit's close record name the sha it supersedes. A correction that
destroys the evidence that a claim was made is a rewrite of the record, however true the correction is.

### B5. (5) THE DOOR LIST AT :1538 — **DOES-NOT-HOLD (one claim overstates, one door ungated)**

Verified door by door by code at f1391d4, not by the comment:

| door | meant | closed at head | token'd |
|---|---|---|---|
| 1 channel_close, unregistered | :1531-1538 | yes | yes (:1533) |
| 2 unopenable pre-registration frame | :860-866 | yes | yes (:861) |
| 3 link loss, unregistered | :1763-1768 | yes | yes (:1764) |
| 4 sealed nameless, deny in force | :759-763 | yes | yes (:760) |
| 5 name-shape refusal | :1056-1060 | yes | yes (:1057) |
| 6 binding comparison | :1108-1110 | yes | **NO — bare `dropL3Session`** |

So five of six are closed and five of six carry the token; the parenthetical at :1602 — "The full set,
each gated on the RECORD's own ownership token (dropL3SessionOwnedBy)" — is **false at door 6**, the
door the same block names. The comment also still calls the set "full" while three measured doors
(§A #1, #3, #6) and one code-read door (#15) sit outside it. That is precisely the defect P31-78 was
closed on: a comment that claims completion the code does not deliver. P31-80 rewrote this block and
kept the claim.

### B6. (6) SCOPE — **HOLDS on size, DOES-NOT-HOLD on the 453 test lines**

`git diff ae85ff2 f1391d4 --stat`: `relay_ws.go +86/-6`, `p3180_fourth_door_test.go +453`,
`l3_terminus.go` 0 lines of diff. Confirmed untouched.

Minimality: of the 86 added lines in relay_ws.go, **71 are comment** and **15 are code** — four
`if filed := vc.composedID(); filed != "" { if s.dropL3SessionOwnedBy(...) { s.dropSealedSession(...) } }`
blocks and their braces, plus log lines. No restructure, no new helper, no second predicate. The
production delta is the minimum for two doors.

The test file is not minimal in the same sense: four cells, of which **one cannot fail** (§B3, proven
by M2) and one (`TestP3180_CarryTier1ComposedIDIsNotEmpty`) is a §C1 correction cell rather than a
door. Two genuine door cells, three genuine door-cell properties, one decoration.

---

## C. MUTATIONS — mine, red quoted, restored, marker 0 from disk

All four built first (`go build ./internal/server` rc=0 with the marker grepped ON DISK), and every
restore is `git checkout f1391d4 -- <path>` followed by a marker count of 0 and `porcelain=0`.

| mutant | what it removes | result |
|---|---|---|
| **M1** | the door-4 live drop (:759) | `TestP3180_NamelessDoorDropsRecord` RED with "ORPHANED KEYS: the nameless refusal left record … installed"; the other three cells GREEN. Marker 1→0, BUILD_RC=0 |
| **M2** | key-scoping at door 4 (drop becomes link-wide) | **all four cells GREEN** — the decoration proof in §B3. Marker 1→0, BUILD_RC=0 |
| **M3** | the ownership token in `dropL3SessionOwnedBy` | only `TestP3180_OwnershipTokenStopsOverDrop` RED: "OVER-DROP: the old channel's teardown took the replacement channel's live record". Marker 1→0, BUILD_RC=0 |
| **M4** | the carry resolver (`relayedChannelCarries` always carries) | all four cells RED — a deliberate harness-wide break, recorded only to show the rig is not silent under a global change. Marker 1→0, BUILD_RC=0 |

Mutant markers across `internal/` after all runs: `grep -rn "P3181_MUTANT" internal/ | wc -l` → `0`.

---

## D. TESTS AND SUITE — both directions, honest shape

### D.1 RED-first at the base (ae85ff2, clean detached worktree, same test file)

Test file md5 `929b6307d292777fccf82ca9fc9fc3c7` in both worktrees.

```
--- FAIL: TestP3180_ShapeDoorDropsRecord (4.47s)
    ORPHANED KEYS: the shape refusal left record "relay/p3180-r1/p3180-proven-x" installed
    A: honest fresh-socket reconnect: keys=false code="RELAY_CHANNEL_ALREADY_SEALED"
--- FAIL: TestP3180_NamelessDoorDropsRecord (4.58s)
    ORPHANED KEYS: the nameless refusal left record "relay/p3180-r1/p3180-proven-x" installed
    A: honest fresh-socket reconnect: exchangeKeys=false code="RELAY_CHANNEL_ALREADY_SEALED"
--- PASS: TestP3180_OwnershipTokenStopsOverDrop (1.22s)
--- PASS: TestP3180_CarryTier1ComposedIDIsNotEmpty (0.39s)
```

Both door cells RED at the base, for the lockout reason, with the honest peer refused. The token cell
and the carry cell pass at base because they do not measure P31-80's fix — correct, and stated.

### D.2 Focused set at the head

```
$ go1.23.12 test ./internal/server -count=1 -run 'TestP3180_|TestP3178_|TestP3176_|TestP3174_|TestP3172_|TestP3171_|TestP3170_|TestP3169_|TestP2805_' -v
29 PASS:  1 SKIP:
```

One earlier invocation of the same command in the same tree returned 28 PASS / 1 FAIL
(`TestP3172_ReconnectAfterCloseStillWorks`). It passes alone (2/2) and passes in the 29-pass run, so it
is an ordering flake in the shared fixture, not a regression — recorded rather than dropped, and not
claimed as clean.

### D.3 Full suite, both pins, background

| pin | time | rc | FAIL | NEW vs baseline | DROPPED |
|---|---|---|---|---|---|
| head f1391d4 | 576.185s | 1 | **11** | **empty** | TestP1512CleanupDropsChannelsMuBeforeRelayMu |
| base ae85ff2 | 485.798s | 1 | **13** | `TestP3180_ShapeDoorDropsRecord`, `TestP3180_NamelessDoorDropsRecord` | TestP1512CleanupDropsChannelsMuBeforeRelayMu |

Both directions computed against `BASELINE_NAMES_487ca5e.txt` (12 names). The base run's two NEW names
are exactly P31-80's two door cells — they do not exist at the base, so they are the RED-first pair and
nothing else. TestP1512 is the known lock-order flake: **re-run alone 3/3 PASS**, not inherited.

Not claimed as "zero new": NEW is empty at the head *and* the two names that appear as NEW at the base
are the two cells under test.

---

## E. THE FIXED-FUNCTION SHAPE (carried, now scored)

`dropL3SessionOwnedBy` has **6 call sites** in relay_ws.go (:760, :861, :1031, :1057, :1533, :1764 —
measured, not carried: the brief and P31-79 both say five) while `dropL3Session` still has **4**
(:1109, :1159, :1631, :1634). Two drop paths on one map is still true at this head, and it is not
cosmetic:

- `SHAPE parallel` — `l3_terminus.go:265` `dropL3Session` and `l3_terminus.go:293`
  `dropL3SessionOwnedBy` both mutate `s.sec.l3` under `s.sec.mu`, and both are live in production.
- The two ungated call sites (:1109, :1159) sit on this unit's own door class, which is how the :1602
  comment came to overstate: it describes the token'd five and forgets the bare two.

I **score it DOES-NOT-HOLD** rather than decline: the token'd path is the right idea, but leaving two
of seven drops on the class tokened means the invariant is a convention, not a shape. The fix is one
helper — `dropL3IfOwned(filed, vc)` — used at all seven sites, with `dropL3Session` kept only for the
revoke path that legitimately owns the id outright.

---

## F. WHAT I DID NOT DO

- No production patch, no push, no arm/close. P31-17 untouched. `wt-p3001` never entered.
- Neither policy question decided (blind carry-under-`require`; A3 cleartext identity-selection under
  agent-sec OFF). Both remain with the requester.
- Item #15 (`admitInbound`, :1240) is marked ORPHANS by code and **not measured** — reaching it needs a
  link at its `max_agents` with a channel already negotiated, which I did not build inside the cap. It
  is listed so the next unit inherits it as open, not as closed.

## G. FINDINGS AND MINIMAL FIX LIST

1. **Four orphan doors** (#1 :658, #3/:7 :813/:964, #6 :885, #12 :1179) drop nothing and release the
   channel — each one leaves the proven name locked out for the process life. Fix: the same token'd drop
   idiom at each, gated `vc.agentID == ""`. #12 needs it under every `enforce` posture, not only the
   default.
2. **Model check for #15**: `admitInbound` refusal at :1240 leaves both the channel and the record;
   decide drop-and-release or refuse-and-keep, and say which in the comment.
3. **Cell C is decoration** — move the bystander's negotiation BEFORE the refusal and assert its record
   survives; add a mutant (link-wide drop) to prove the new cell bites.
4. **The :1602 comment is false at door 6** — either token :1109/:1159 (preferred, §E) or delete the
   "each gated on" clause. A comment that overstates is the defect, not a wording preference.
5. **The :1030 band's comment describes a mechanism that cannot occur** — mark it dead-by-construction
   or delete it; do not leave a paragraph explaining a reachability that both postures exclude.
6. **P31-78's artefact was edited in place** and its certified size/sha no longer match. Adopt the
   append-only correction rule in §B4; do not repeat the rewrite.
