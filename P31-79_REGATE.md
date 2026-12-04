VERDICT FIX-FIRST /opt/data/tmp/probe123/P31/P31-79_REGATE.md ae85ff22a018bfb9ce038f1f6a7192b3c7ea52ec suite 592.744s exit1 11 FAIL | NEW 0 | DROPPED 1 (TestP1512 known flake)

# P31-79 — independent re-gate of P31-78 at ae85ff2 (five fixes, scored separately)

reviewed_by: reviewer=name-bind-regate
reviewed object: ae85ff22a018bfb9ce038f1f6a7192b3c7ea52ec (base d903ab8b5bc50a82d68b26f5ef330474459e417c),
  as the work order P31-78 closed NEEDS-REVIEW
reviewed tree: /opt/data/tmp/probe123/wt-p3179 @ ae85ff2, `git status --porcelain` = 0 lines
probe trees (all OUTSIDE the reviewed tree): /opt/data/tmp/probe123/wt-p3179-probe @ ae85ff2,
  wt-p3179-base @ d903ab8, wt-p3179-m3 @ ae85ff2+M3. Probes in p3179_probes/, logs in p3179_logs/.
toolchain: /opt/data/go/bin/go1.23.12, GOROOT=/opt/data/sdk/go1.25.0-stock, GOTOOLCHAIN=local, GOFLAGS=-mod=mod
unit_cap: 45min | review only: no production patch, no push, no arm/close, P31-17 untouched, neither policy
question decided

Framing, before the evidence: the recipient of this unit is the NEXT reader of this chain — four prior reads
overturned the previous verdict, twice overturning a PASS. So the question is not "do the five fixes exist" but
"does each one hold where an attacker stands, and does the artefact's account of them survive being measured."
The request's own words: assume the same until you measure otherwise. I measured. Three fixes hold, one holds
with a reachability caveat that matters, and one control in the artefact is a decoration. The unit's own sentence
is now true; the class it names is still open through two doors it does not claim.

---

## SHAPE (G-SHAPE-FINDING)

SHAPE parallel internal/server/l3_terminus.go:dropL3SessionOwnedBy — the unit ADDS a second drop function
beside `dropL3Session` (l3_terminus.go:265) rather than parameterising it; both are called from
relay_ws.go (:1048/:1098/:1551 via dropL3Session, :840/:1472/:1684 via the new one). The reuse path existed:
`l3SessionLiveFor(agentID, transport)` already expresses "is this record backed by this arrival" (:250) and a
one-argument wrapper would have kept one delete site. Not scored blocking — the new function adds the ONE
critical-section property `l3SessionLiveFor`+delete could not give without a second lock — but a reviewer of the
next unit should know there are now two ownership predicates on one map, and only one of them is load-bearing
(Q14 below).

---

## A. THE FIVE FIXES, SCORED INDIVIDUALLY

### fix 1 — composed-id assertion drops before refusing — **HOLDS**

Order verified in source at ae85ff2 (`relay_ws.go:1083-1105`): the `if filed := vc.composedID(); filed != "" &&
filed != agentID` arm calls `s.dropL3Session(filed)`, `s.dropSealedSession(filed)` and only then
`s.refuseRelayChannel(...)` — drop-before-refuse, the shape the binding arm has.

Behaviour, my own run, front arm disarmed by MY M3 (one-line `false &&`, built first, marker verified on disk):

    $ P3178_M3=1 go test ./internal/server -run TestP3178_AssertionArmDropsBeforeRefusal -v
    D1a: codes=[PEER_ADMITTED_DENIED] recordGone=true assertionArmAnswered=true
    D1b: reconnect-as-proven-name: keys=true code=""
    --- PASS: TestP3178_AssertionArmDropsBeforeRefusal (2.49s)

`assertionArmAnswered=true` is the control that matters: it proves the arm that answered was the backstop, not
the front comparison. Repeat 3/3 PASS (2.530s / 2.421s / 2.444s).

RED side, re-derived by me at d903ab8 + the same M3 (cell copied in, mutant built, BUILD_RC=0, marker=1):

    D1a: codes=[PEER_ADMITTED_DENIED] recordGone=false assertionArmAnswered=true
    REFUSED WITH ORPHANED KEYS: record "relay/p3178-r1/p3178-proven-x" survived the assertion arm's refusal
    D1b: reconnect-as-proven-name: keys=false code="RELAY_CHANNEL_ALREADY_SEALED"
    LOCKOUT: the proven name could not negotiate after the assertion arm refused
    --- FAIL

### fix 2 — channel_close and cleanupRelaySession reach the L3 drop for composedID()!="" / agentID=="" — **HOLDS, and both sites are load-bearing**

Source at ae85ff2: `relay_ws.go:1470-1478` (channel_close) and `relay_ws.go:1680-1690` (cleanupRelaySession)
both guard on `vc.agentID == ""`, read `vc.composedID()`, and call `dropL3SessionOwnedBy`.

The author's D2 cell covers channel_close. It does NOT cover cleanupRelaySession, and neither does anything in
the P3178 file — so I measured link loss myself (Q7), socket closed with no channel_close:

    Q7a: installedByExchange=true | after LINK LOSS (no channel_close): recordGone=true
    Q7b: reconnect-after-link-loss: code="" recordReinstalled=true
    --- PASS

Same cell at d903ab8:

    Q7a: installedByExchange=true | after LINK LOSS (no channel_close): recordGone=false
    LINK-LOSS LEASE: a record negotiated by a channel whose LINK died survived cleanupRelaySession
    --- FAIL

Load-bearing by MY mutation M4 (fix-2 block disarmed with `false &&` at the channel_close site, built first):

    --- FAIL: TestP3178_CloseWithoutRegistrationDropsRecord (4.00s)
    --- PASS: TestP3179_Q7_LinkLossDropsUnregisteredRecord (0.49s)   <- cleanupRelaySession, independent
    --- FAIL: TestP3179_Q8_TwoChannelsOneName_TokenAttribution

Restored, `grep -c P3179_M4_FIX2_OFF` → 0 from disk.

### fix 3 — unopenable pre-registration frame drops its record and releases the channel — **HOLDS, and its cost argument is TRUE but for a reason the author did not measure**

Source: `relay_ws.go:794-843`, the `relayedOpenL3Drop` arm, gated `vc.agentID == "" && filed != ""`.

Q9, the author's own shape (L3-sealed under the right keys, wrong AAD), at ae85ff2:

    Q9f: exchangeInstalled=true | after ONE unopenable frame: recordGone=true
    Q9g: re-handshake on a NEW channel: keys=true answered=true code="" | registrationAdmitted=true
    --- PASS

TEH TEST THE BRIEF ASKED FOR — the relay-reachable shape (Q15). A relay cannot seal under the agent's keys, so
the honest attacker frame is opaque bytes; that is what I sent, 96 random bytes on the channel:

    Q15a: after ONE relay-forged opaque frame: recordDropped=true channelReleased=true
    Q15b: honest peer after the forgery: exchangeCompleted=true code="" registrationAdmitted=true
    --- PASS

Same cell at base d903ab8 — this is the strongest single result in this review:

    Q15a: after ONE relay-forged opaque frame: recordDropped=false channelReleased=false
    Q15b: honest peer after the forgery: exchangeCompleted=false code="" registrationAdmitted=false

Q10, the lever control the author's argument assumes and did not run — forgery vs channel_close, same rig:

    Q10: FORGERY arm: recordDropped=true honestPeerCompleted=true | CHANNEL_CLOSE arm: recordDropped=true honestPeerCompleted=true
    --- PASS

Lever-for-lever identical. So "the relay can already do this without forgery" is measured true, and "the cost is
one re-handshake" is measured true. The argument in the comment survives; the conclusion it reaches is correct.

### fix 4 — one derivation at the refusal arm — **HOLDS**

    $ grep -n "relayedL3ID(" internal/server/relay_ws.go
    1039:   // relayedL3ID(session.relayID, proven) a THIRD time, a     <- comment only
    (no call site: rc=1 on a call-site grep)

The arm is `filed := vc.composedID()` at :1047. Fix 4 is complete.

### fix 5 — the false sentence is scoped — **HOLDS, but the author's supporting claim about relay_blind.go is FALSE**

`relay_ws.go:1538` reads `// A CHANNEL THAT ADMITTED DROPS ITS COMPOSED KEY HERE.` and the paragraph above it
records why the old sentence was false. `relay_blind.go` carries no drop claim:

    $ grep -n "drops\|dropped\|composed key\|completed an exchange" internal/server/relay_blind.go
    (no matches, rc=1)

**BUT** the artefact's §C1 states: "The two `relay_blind.go` sites are the carry-key resolver ... `composedID()`
is \"\" there, so it is not a substitute." That is false for tier 1, measured (Q11):

    Q11: at the tier-1 carry site: boundName()="p3179-q11-x" composedID()="relay/p3179-q11/p3179-q11-x"
         | composedID==relayedL3ID(link,bound)=true

At `relay_blind.go:216`, tier 1 answers only when `boundName() != ""` — which by construction (relay_sec.go:521-522
writes `secComposed` and `secBound` in one critical section) means `composedID()` is non-empty at exactly that
site. The artefact's justification for not reusing `composedID()` there rests on a claim that is false at the one
site where the question is live. The CONCLUSION (don't substitute) may still be right for other reasons — tier 1
answers before the record is necessarily consulted — but the stated reason is not. Documentation defect, not a
behaviour defect; carried because this chain's currency is that its reasons be true.

---

## B. THE OVER-DROP ATTACK (brief A) — answered by measurement

Two channels, one name (Q8). A negotiates and installs the record; B is a second channel on the same link
claiming the same name.

    Q8a: A negotiated keys=true installedRecord=true | B: keys=false answered=false code="" | recordAfterB=true sameRecordObject=true
    Q8c: after channel B (transport != record owner) closed while A is live: recordSurvived=true
    Q8b: after the OWNER channel A closed: recordGone=true
    Q8d: reconnect-as-same-name after both closed: code=""
    --- PASS

The over-drop does not occur. But my first reading of WHY was wrong, and the correction is the finding:

- B's exchange is refused upstream (`RELAY_CHANNEL_ALREADY_SEALED` appears in the log on the second channel), so
  a refused channel NEVER acquires a `composedID()` — `secComposed` is written only after a non-erroring
  exchange (relay_sec.go:517-522). A refused channel's teardown therefore cannot call the drop at all.
- The author's D3c has the same defect, from the other side: at ae85ff2 the LOG proves channel A (211) is
  RELEASED by fix 3 ("refused channel 211 released (agent \"\")") at the moment of the unopenable frame, so the
  later `channel_close(211)` finds no vc and runs no teardown. D3c prints `recordForTheNewChannel=true` because
  nothing examined A's drop path — not because the ownership token refused it.

I proved both are blind to the token by removing the token (my mutant M5, drop-by-key-only, built first):

    $ grep -c P3179_MUTANT_OWNER internal/server/l3_terminus.go   -> 1 (on disk)
    TestP3178_UnopenableRegistrationDropsRecord        PASS
    TestP3178_CloseWithoutRegistrationDropsRecord      PASS
    TestP3179_Q8_TwoChannelsOneName_TokenAttribution   PASS

Every ownership control in this unit — shipped and mine — passes with the token deleted. A control that cannot
fail when the mechanism under test is removed is a decoration, not a control.

So I built the production path that DOES reach the token (Q14). A negotiates (record transport=A, never
registers); a revoke drops the record while A stays live in `session.channels` (revoke's victim sweep skips
`agentID == ""`); B negotiates the same name and installs a FRESH record (transport=B); A finally closes.

    MUTANT_OWNER2 on disk (token removed):
    Q14b: closeSessionsFor(...)=2 recordAfterRevoke=false A_still_in_channels=true
    Q14c: B exchange keys=true recordInstalled=true newRecordObject=true
    Q14d: after the OLD channel A closed: recordSurvived=false
    OVER-DROP: the old channel's teardown took the replacement channel's live record
    --- FAIL

    MUTANT_OWNER2 restored to ae85ff2 (grep=0 from disk):
    Q14b: closeSessionsFor(...)=2 recordAfterRevoke=false A_still_in_channels=true
    Q14c: B exchange keys=true recordInstalled=true newRecordObject=true
    Q14d: after the OLD channel A closed: recordSurvived=true
    --- PASS

**Answer to brief A, plainly:** the token matches correctly when reached, and I could not construct a case where
it matches wrongly. It is sound. It is reached by none of the unit's own controls (see above), but it IS
reachable through a documented production input: `agent_identities.go:32-34` states the contract explicitly —
"A revocation of a COMPOSED id is INSTANCE-scoped: it denies that instance on that link" — and the reverse index
(id -> canonical) exists so that a revocation written against any one spelling names the others. A composed-id
revoke reaches `closeSessionsFor` with exactly the string that keys the record, which is what Q14 exercises:
revoke drops the record, the abandoned channel's transport goes stale, the replacement installs, and the token is
the only thing that keeps the replacement's record. So the token is a production guard, not dormant insurance.
What remains true and is the finding: no shipped control reaches its mismatch branch, so deleting the token
leaves every shipped cell green (M5) — the guard is unregression-tested, not unreachable. D3c in particular
cannot serve, because its channel was already released by fix 3 before the close it relies on. I am not scoring the
token as a defect; it is correct, cheap, and production-reachable. I am scoring the CLAIM that D3c exercises it
as false.

---

## C. FIX 1's PRODUCTION REACHABILITY (brief C) — stated plainly

**The arm is unreachable in production at this head, for every input I could construct.** It fires only when
`vc.composedID() != ""` AND `vc.composedID() != agentID`. The front binding comparison at :1037 refuses whenever
`boundName() != "" && boundName() != info.Name`, and the admission path composes `agentID` from `info.Name`, so
on a channel that completed an exchange the two can only differ if the front arm was disarmed or a future edit
reintroduced a second derivation.

Evidence that it cannot fire on shipping code: the full suite at ae85ff2 ran 592.744s and produced
`BINDING INVARIANT BROKEN` ZERO times (`grep -c` over the whole log → 0) across 25 P31 cells and the whole
package. A backstop that never fires is not closure — it is a backstop. Fix 1 is therefore scored HOLDS as a
repair of the arm's own failure mode (measured under M3, both directions, above), and NOT as closure of a live
defect. The artefact's framing ("this arm is the BACKSTOP: it only fires when the front comparison was disarmed")
is honest and matches this measurement; I confirm it rather than dispute it.

---

## D. DO FIXES 1-3 HOLD TOGETHER (brief D) — yes, and the doors are independent

Each was measured alone: fix 1 under M3 with fixes 2/3 present (Q8's file untouched, D1 PASS); fix 2 under M4
with fix 3 present (Q7 PASS while D2 RED); fix 3 under Q15/Q9 with fix 2 present (Q15 PASS). No cell required
another fix to have run first, and no ordering dependency appeared: the three sites key off `vc.agentID == ""`,
`vc.agentID == ""` and the dispatch verdict respectively, and no site reads state another site writes.

The one interaction that IS real is benign and worth naming: fix 3 releases A's channel, which makes D3c's later
close a no-op — that is why D3c is blind (B above), not a coupling defect.

---

## E. THE FOURTH DOOR — a finding the brief did not ask for, and the reason this is not PASS

This unit's subject is "a record that outlives its channel makes `recordRelayedL3Session` refuse the name for the
life of the process", closed through three doors. There is a fourth door of the same shape, upstream of the arm
fix 1 repairs. `relay_ws.go:988` (`info.Name == ""` under a deny list) and `relay_ws.go:999`
(`relayShapeRefusal`) both `refuseRelayChannel` and `continue` BEFORE the binding comparison at :1037, and
neither drops the record the exchange installed.

Q12, shape refusal (registration opens fine — right keys, right AAD — declaring a name that fails the shape
check):

    Q12a: installedByExchange=true | after a SHAPE refusal: codes=[FORWARD_AGENT_NAME_SHAPE] recordGone=false
    --- FAIL

Q13, the consequence that matters — can an HONEST peer complete afterwards, on a fresh socket, clean frames:

    Q13a: installedByExchange=true | after the SHAPE refusal: recordSurvived=true channelReleased=true
    Q13b: honest fresh-socket reconnect: exchangeAnswered=false code="" keys=false registeredAndAdmitted=false
    server log: "sealed handshake REFUSED: RELAY_CHANNEL_ALREADY_SEALED ... link p3179-q13b already holds an L3
                 record for \"p3179-q13b-x\" — the first channel keeps them"
    --- FAIL

Both cells FAIL identically at d903ab8, so this is INHERITED, not introduced — which is why the verdict is
FIX-FIRST and not FAIL: P31-78's three fixes are real, and the residue is real. But the unit's own sentence at
:1538 is scoped to ADMITTED and the unregistered case is claimed closed by "the two sites above
(channel_close, and the unopenable-registration drop)" — and that claim is incomplete: a registration that
opens and is then refused for NAME SHAPE leaves the record behind and locks the honest peer out of that link.
A relay does it with one channel and one well-formed frame; no forgery, no garbage.

Minimal numbered fix: at `relay_ws.go:999` (and :988 for the nameless case), before `refuseRelayChannel`, drop
`vc.composedID()` exactly as the binding arm at :1037 does — `if filed := vc.composedID(); filed != "" {
s.dropL3SessionOwnedBy(filed, vc); }`. One call site each, same idiom, no new question.

---

## F. MUTATIONS (brief E) — mine, beyond P31-77 M3 / P31-78 P3178_M3 / parent M3

Every mutant BUILT (`go build ./internal/server` → BUILD_RC=0) before any test ran; no build break quoted as a
red cell. Each restored with `git checkout ae85ff2 -- <path>` and the marker re-grepped FROM DISK.

| # | Mutant | Build | Result | Restored |
|---|---|---|---|---|
| M3 (mine, re-derived) | front binding arm disarmed `false &&` at :1037 | OK (1 file, 1 line) | head: PASS with `assertionArmAnswered=true` 3/3; base d903ab8: FAIL, orphan + LOCKOUT | marker 0 |
| M4 (mine) | fix-2 channel_close block disarmed `false &&` at :1470 | OK | RED: D2, Q8; Q7 (cleanupRelaySession) still PASS — sites independent | marker 0 |
| M5 (mine) | ownership token removed, drop-by-key-only in `dropL3SessionOwnedBy` | OK | **GREEN on every ownership control** — D2, D3, Q8 all PASS ⇒ token is decorative as tested | marker 0 |
| M6 (mine) | as M5, used WITH Q14 (the cell that reaches the token) | OK | RED: `recordSurvived=false`, OVER-DROP | marker 0 |

M5 is the reason the unit is FIX-FIRST rather than PASS on the ownership half; M6 is the reason the token itself
is still scored sound.

---

## G. THE SUITE, BOTH DIRECTIONS

    $ go test ./internal/server -count=1 -timeout 1200s      (background, 592.744s)
    FAIL github.com/falke-ai-circuit/probe/internal/server   592.744s
    $ grep -c '^--- FAIL'  ->  11

Both directions against `/opt/data/tmp/probe123/P31/BASELINE_NAMES_487ca5e.txt` (12 names):

    NEW (in head, not baseline):     (empty)
    DROPPED (in baseline, not head): TestP1512CleanupDropsChannelsMuBeforeRelayMu

The dropped name is the known lock-order flake and passes 4/4 alone in this tree. The other 10 names are identical
in both directions, including `TestP818ExecRefusesMismatchedJobClaim`. I do not claim "zero new" as a property:
five distinct cells have rotated through the extra slot across this chain and this is one sample. Note also a
SECOND artifact of the flake: P31-78's artefact cites an earlier 612.380s run with the same 11 names — two runs,
same set, is consistency, not a property.

Capacity check before it: `go build ./...` rc=0, `go vet ./internal/server` rc=0, tree porcelain 0 at ae85ff2.

Focused re-run of the prior closures, one command, 25 PASS / 0 FAIL / 1 SKIP in this tree:

    $ go test ./internal/server -run 'TestP3178|TestP3172|TestP3176|TestP3171|TestP3170|TestP3169|TestP3174|TestP2805' -v
    --- PASS count: 25    --- FAIL count: 0
    --- SKIP: TestP3178_AssertionArmDropsBeforeRefusal   (M3-gated by design)
    TestP1512 lock-order cells: PASS ×4

Parent's numbers reproduced: 25/0/1 across the eight prefixes, the M3 pair RED at d903ab8 / GREEN at ae85ff2, the
unmutated control SKIP. The parent's earlier misreading of that control as a product failure is not repeated here:
forced to run without the disarm it FAILS with `WRONG ARM`, which is what a working control does.

---

## H. THE RECORD DEFECT — CONFIRMED

The P31-78 artefact's verdict block pins 8e62056; the branch head is ae85ff2. Measured:

    $ git diff --stat 8e62056 ae85ff2
     internal/server/p3178_name_bind_doors_test.go | 37 +++++++++++++++++++++++++--
     1 file changed, 35 insertions(+), 2 deletions(-)

    $ git diff --stat 8e62056 ae85ff2 -- ':(exclude)*_test.go'
    (empty)

    blob hashes, product files:
    internal/server/relay_ws.go    54b8e81fbb8a0e60bd6ccfc62b5ad5ef1819919d == 54b8e81... (identical)
    internal/server/l3_terminus.go a487ba1dedb1f0bb460af90f9951401a38c94aa6 == a487ba1... (identical)

Product files are BYTE-IDENTICAL across the two pins. The delta is the test file only (+35/-2). The stale pin is a
documentation defect, not code drift, and the suite the artefact reports stands for ae85ff2 as well — I re-ran it
at ae85ff2 rather than inherit (G above). Confirmed as stated in the brief.

---

## I. WHAT I DID NOT DECIDE

Neither policy question. Blind carry-under-`require` and the A3 cleartext identity-selection exposure under
agent-sec OFF are untouched by this review; nothing in the five fixes changes either behaviour, and I did not
re-measure them beyond confirming the carry predicate is not consulted on the four drop paths (they read
`vc.composedID()` and `vc.agentID`, never `relayedChannelCarries`).

---

## J. VERDICT AND THE NUMBERED FIXES

Three fixes hold outright (1, 2 with both sites proven, 4), one holds with its argument measured true (3), one is
scoped correctly (5) with one false supporting sentence in its own justification. That would be PASS on the five.

What keeps it FIX-FIRST, in the discipline that overturned the last four reads in this chain:

1. **The ownership token is untested by any shipped control.** The control that claims to exercise it (D3c)
   cannot: its channel was already released by fix 3 before the close it relies on (measured, §B). Deleting the
   token leaves every shipped cell green (M5) — the guard is production-reachable but unregression-tested. This
   is the finding the brief predicted could be here.
2. **A fourth door of the same class is open and inherited** (§E): a registration that OPENS and is refused for
   name SHAPE at :999 leaves the record installed and locks an honest peer out of the link permanently — measured
   at both pins. The unit's claim that the unregistered case is closed by "the two sites above" is incomplete.
3. **One justification in the artefact is false** (§A fix 5): `composedID()` is NOT "" at the tier-1 carry site;
   it equals the composed id there, measured. Conclusion unaffected; reason wrong.

Not findings: fix 1's unreachability is stated, not scored (§C) — the artefact already describes the arm as a
backstop; fix 3's cost is bounded and measured at one re-handshake in the relay-reachable shape (§A, Q15).

Numbered fixes for the next unit:

1. `relay_ws.go:999` and `:988` — drop `vc.composedID()` (via `dropL3SessionOwnedBy`, matching the ownership
   discipline) before `refuseRelayChannel`, closing the fourth door. Measured failure without it: Q12/Q13.
2. Correct the `relay_blind.go` sentence in P31-78's §C1 — at tier 1 `composedID()` is non-empty and equals
   `relayedL3ID(link, bound)`; Q11. Keep or change the conclusion, but on a true reason.
3. `dropL3SessionOwnedBy`'s mismatch branch is production-reachable (composed-id revoke, agent_identities.go:32-34)
   but NO shipped control exercises it — deleting the token leaves every shipped cell green (M5). Add Q14 as a
   regression cell so the guard cannot be removed silently.
4. Restate the artefact's D3c: it observes channel A's RELEASE by fix 3, not A's teardown. A control that reports
   the right value for the wrong reason is the exact failure mode this chain keeps paying for.

---

## K. VERDICT BLOCK

reviewed_by: reviewer=name-bind-regate
verdict: FIX-FIRST
verdict_sha_of_head: ae85ff22a018bfb9ce038f1f6a7192b3c7ea52ec
base_measured: d903ab8b5bc50a82d68b26f5ef330474459e417c (Q7/Q8/Q9/Q15 all RED there; fix-1 red re-derived under my own M3)
suite: 592.744s exit 1 | 11 FAIL | NEW 0 | DROPPED 1 (TestP1512, known flake, 4/4 alone)
focused: 25 PASS / 0 FAIL / 1 SKIP (M3-gated by design) across P3178|P3172|P3176|P3171|P3170|P3169|P3174|P2805
build/vet: rc=0 both at ae85ff2; reviewed tree porcelain 0
mutants: M3 (mine, both pins), M4 (fix-2 off), M5 (token removed → all shipped controls green), M6 (token removed → Q14 RED); all built first, all restored, markers 0 from disk
probes: /opt/data/tmp/probe123/p3179_probes/ (6 files: Q7-Q15), run only in wt-p3179-probe / wt-p3179-base / wt-p3179-m3, never in the reviewed tree
open items: (1) fourth door at relay_ws.go:999/:988 — inherited, locks an honest peer out; (2) ownership token production-reachable but exercised by NO shipped control (deleting it leaves every shipped cell green, M5) and P31-78's D3c cannot serve because fix 3 released that channel first; (3) false relay_blind.go claim in P31-78 §C1; (4) two policy questions still with the requester, undecided here.
