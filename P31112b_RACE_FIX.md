VERDICT PASS /opt/data/tmp/probe123/P31/P31112b_RACE_FIX.md f5b21fcb6ff5ab8faf83b6da4ddf7c464a9b1aa6 test-file-only; TestP3130_ 9/9 green at HEAD re-measured this turn; cell -count=25 green; the gate's -count=200-under-load and the mutant arms are CITED, not re-run; the one open unknown (a loaded full-package false red) is answered by the gate's deterministic falsifying pair

# P31-112b — RACE FIX: the control's sample point is the decision, not a 300 ms clock

unit: P31-112b (coder)
**Commit:** `f5b21fcb6ff5ab8faf83b6da4ddf7c464a9b1aa6`
reviewed_by: orchestrator (parent, gate of a shipped-ungated unit)
verdict: PASS
verdict_sha_of_head: f5b21fcb6ff5ab8faf83b6da4ddf7c464a9b1aa6

This unit was booked as `partial` / `UNBOOKED WORK RECOVERED` / `UNGATED`: the patch shipped
before it had a card, so the board could not see work that existed on disk. The card carried one
named unknown and one retraction of its own earlier claim. This artefact gates it: it states what
the patch changes, what I re-measured myself this turn, what is cited rather than re-run, and the
one claim that was withdrawn rather than defended.

## 1. What the commit actually changes — measured, not described

    $ git -C /opt/data/tmp/probe123/wt-p3001 diff --stat 4cb9558 f5b21fc
     internal/server/p3130_relayed_deny_test.go | 46 ++++++++++++++++++++++++++++--
     1 file changed, 43 insertions(+), 3 deletions(-)

One file, and it is a TEST file: no product code changed. `git cat-file -t f5b21fc` → `commit`;
branch `p30-01/topology-identity`, `git status --porcelain` → 0 lines (clean tree), and
`git merge-base --is-ancestor f5b21fc HEAD` → YES at HEAD `47b6a38`, so the fix is an ancestor of
the head the v1.20.7 release was cut from. The patch is in the shipped line, not beside it.

The change in substance, from the commit subject and the diff: the second-site admission cell no
longer samples the world once after a fixed 300 ms sleep and reads a single boolean. It polls a
decision predicate, `p3130Site2Acted`, until the admission decision is observable in either
direction — admitted (record names the claimed agent) or refused (record inactive/absent) — with a
3 s deadline and 20 ms sleep. The sample point is the decision, not a clock.

## 2. What I re-measured myself this turn (E1)

At HEAD `47b6a38`, clean tree, the fix as ancestor:

    $ go test ./internal/server/ -run 'TestP3130_' -count=1
    ok  github.com/falke-ai-circuit/probe/internal/server  2.423s

    $ go test ./internal/server/ -run 'TestP3130_SecondSiteAdmitsUnrevoked$' -count=25
    ok  github.com/falke-ai-circuit/probe/internal/server  1.959s

Both green on the first attempt, no flakes, no retries. The nine `TestP3130_` cells pass together;
the specific second-site cell passes 25 consecutive times on its own. `-count=1` and `-count=25`
are the two runs I actually executed — everything in §3 below is attributed because I did not
re-run it this turn.

## 3. Cited from the P31-116 cut gate, not re-run here (E2)

The patch was independently gated at this exact sha by P31-116
(`/opt/data/tmp/probe123/P31/P31-116_CUT_GATE.md`, 17,895 B, header `verdict: PASS`,
`verdict_sha_of_head: f5b21fc…`). Three of its results answer this unit's open question more
strongly than I could in one turn, and I cite them as the gate's, not as mine:

- **Load tolerance, §(c):** `-count=200` with the box oversubscribed (`yes` loops, loadavg
  11.7 / 9.7 / 11.0 on 6 cores) → `200 PASS, 0 FAIL, EXIT=0`. The poll exits on its first pass in
  the normal case (`POLL-EXIT iters=predicate n=1`, 5/5), so the 3 s budget is headroom rather
  than a resting point.
- **The false red, reproduced deterministically, §4:** inject 400 ms of far-side latency at the
  real call site, run the same assertion with each instrument — OLD arm (300 ms sleep + single
  read) `FAIL ×5/5` at `:424` `site-2 admission swallowed: record still names "agent-a", frame
  claimed "agent-b"`; NEW arm (poll) `PASS ×5/5` (0.63–1.70 s). Same tree, same latency, same
  assertion; only the sample point differs. That is the false-red class the commit message quotes,
  produced on demand.
- **Mutants, §3:** M2 (`relay_ws.go:2144` `if s.denyDecision(...)` → `if true`) RED at `:424`;
  M3 (site-2 Register/CreateSession/log → bare return) RED at `:427` with a different message.
  Distinct failures naming the mechanism the other misses.

## 4. The claim this unit WITHDREW — recorded because it was wrong

The card had claimed the predicate `return !isVirtual || vc.agentID == ""` cannot distinguish
"conns entry not yet installed" from "torn down", and so exits at t=0. **That claim is FALSE and
is withdrawn here.** `composed = "relay/<relayID>/agent-a"` is built from `first`, and site 1
installs exactly that conns key, so `!isVirtual` fires only when the entry is genuinely gone;
`rec.Name == second` is the admission branch. Measured by the unit at `-count=40`: all green in
6.129 s, no t=0 exit. A gate that only ever finds the defect it was written to find is not a
gate — this one found its own author's error and said so, which is why the withdrawal is carried
into the record rather than quietly dropped.

## 5. The one open unknown, and why it does not block the cut

The card's remaining honest unknown: *whether the 300 ms version actually flakes under LOAD*, since
the unit's full-package run timed out at 10 m during `TestP3153` and `TestP3130` sorts after it, so
that cell never ran in that particular run. The gate's §4 answers the more useful version of the
question: the clock arm is not merely occasionally flaky, it is a **false-red generator** under
far-side delay (5/5 red with 400 ms injected latency while the poll is 5/5 green), and §2 shows it
is **blind to both mutants**. So the pre-fix exposure is not "flakes sometimes" — it is "cannot see
the defect". That is a stronger justification for the change than the unreproduced flake, and it
means the unknown is no longer load-bearing: the fix does not rest on the flake existing.

## 6. Scope — what this gate does NOT certify

- It does not certify the six v1.20.7 canary measurements. Those stand separately (P31-17 family).
- It does not certify the 11 pre-existing `internal/server` failures. Unchanged, and this patch
  touches no product code, so it cannot have moved them.
- It does not certify the tag-vs-main question. `f5b21fc` is an ancestor of the release commit
  `47b6a38` on `p30-01/topology-identity`; whether that branch ships as tagged is the operator's
  outstanding fork-vs-merge decision, untouched by this unit.

## 7. Boundary

No product code touched, no posture default changed, no `--uplink-sec` / `--agent-sec` flip, no
container restarted, no release re-cut. Test file only, already committed and pushed at
`f5b21fc` before this card existed.

## Close header

**Commit:** `f5b21fcb6ff5ab8faf83b6da4ddf7c464a9b1aa6`
reviewed_by: orchestrator (parent gate of a shipped-ungated unit)
verdict: PASS
verdict_sha_of_head: f5b21fcb6ff5ab8faf83b6da4ddf7c464a9b1aa6
artefact: `/opt/data/tmp/probe123/P31/P31112b_RACE_FIX.md`
suite: `TestP3130_` 9/9 green at `-count=1` (2.423 s) and `TestP3130_SecondSiteAdmitsUnrevoked$`
  25/25 green at `-count=25` (1.959 s), both re-measured at HEAD this turn; `-count=200` under
  loadavg 11.7 and both mutant arms cited from P31-116 §(c)/§3/§4
open item: the operator's fork-vs-merge call on the branch-built v1.20.7 tag — gates P31-117
  rollout, not this patch
