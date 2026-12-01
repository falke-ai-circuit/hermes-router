owner: reviewer=p30-review-sweep
artefact_path: /opt/data/tmp/probe123/P30-SWEEP_REVIEW.md
research_leg: NONE — in-repo review of existing artefacts and the shipped tree; no external research.
unit_cap: 45min
close: commit + one-line report (path, sha, suite, open item) + reviewed_by/verdict/verdict_sha_of_head in the close header
comms: SAME STANDARD AS THE PARENT — no prose, no restating the brief, no narration of intent, no interim acks, no
       re-deriving a number a command already printed. High signal only: command output, paths, sha, verdicts,
       numbers. Artefact + ONE close report; block only if a stated acceptance item cannot be met. A report longer
       than its evidence is a defect, not diligence.

# P30 SWEEP — independent review of 7 artefacts that carry NO review

## Why this exists
The P30 release (P30-22) is parked because its own precondition is unmet: it requires
P30-10/16/17/18/19/20/21 "confirmed green", and every one of those artefacts still reads
`verdict: NEEDS-REVIEW` with `reviewed_by: pending-p30-review`. Board-closed is not
review-confirmed. No reviewer has signed off a P30 unit since P30-14 on 2026-11-30T03:37Z.
Until someone independent reads them, 1.20.5 cannot ship.

## Target — the shipped branch, READ-ONLY
`/opt/data/tmp/probe123/wt-p3001`, branch `p30-01/topology-identity`, HEAD `60f1f97`.
`git status --porcelain` is 0. **Do not commit, do not push, do not edit any product file.**
You are reviewing, not repairing. If something is broken, report it — the fix is a separate unit.

## Toolchain (bare `go` is NOT on PATH)
```
export GOROOT=/opt/data/sdk/go1.25.0-stock
export PATH=/opt/data/sdk/go1.25.0-stock/bin:$PATH
export GOPATH=/opt/data/gopath
export GOTOOLCHAIN=local
export GOFLAGS=-mod=vendor
```

## Artefacts to review — all in /opt/data/tmp/probe123/
| Artefact | Unit claim |
|---|---|
| `P30-04_REVOKE_PERSIST.md` | agent revoke must survive restart |
| `P30-10_F7_NESTING.md` | client nesting / F7 |
| `P30-16_SERVER_AS_AGENT.md` | server appears as its own agent |
| `P30-17_SINGLE_UPLINK.md` | one uplink per host, second refused |
| `P30-18_RELAY_DELETE.md` | relay delete durable, 409 on connected |
| `P30-19_NEST_UNDER_PEER.md` | clients nest under the PEER id, server renders rectangular |
| `P30-20_UPLINK_EDGE.md` | a server shows its OWN uplink in its network view |

Also read `P30-05_REVIEW_TOPOLOGY.md` — it carries `verdict: FIX-FIRST` against **P30-01** at
sha `badd68f`, with findings stated to hold at both `badd68f` and `d41efc1`. Determine whether
those blocking findings still hold at **60f1f97**. This matters more than the other seven: a
FIX-FIRST that was never discharged is a release blocker on its own.

## Method — per artefact, and this is the whole job
1. **Verify the artefact's own numbers still hold at 60f1f97.** An artefact describing HEAD
   `55bdd34` tells you nothing about `60f1f97` unless the claim survives the diff. Re-run the
   specific test it names; count `=== RUN`, not `--- PASS` (subtests nest and inflate PASS).
2. **Grade the claims, do not summarise them.** For each factual assertion: MEASURED-BY-ME (you
   ran it), CARRIED (plausible, not re-run — label it), or FALSE (contradicted on disk). A
   number carried forward from an earlier unit inherits its provenance — say so.
3. **Falsification check.** Each artefact claims a RED-at-base / GREEN-on-fix. Spot-check at
   least the ones you can: does the tree at HEAD actually contain the fix the artefact says it
   added, and did the cited log really show a failure? Cited log paths are in `/tmp/` and may
   be gone — if a cited log is absent, that is a finding, not a footnote.
4. **Look for the cheap outs.** A cell that passes because its mechanism is disabled; a comment
   followed literally that breaks the guarantee it protects; a test that asserts on a mock the
   deployment never constructs; `web/dist` committed but stale against `web/src`.

## Deliverable — one file, one verdict per artefact
`/opt/data/tmp/probe123/P30-SWEEP_REVIEW.md`, and your close header carries the aggregate verdict.

For each of the 7 + P30-01, exactly one of:
- `PASS` — claims hold at 60f1f97, evidence named.
- `PASS-WITH-NOTE` — ships, one stated caveat.
- `FIX-FIRST` — a real defect; name the file and line, and what breaks.
- `UNVERIFIABLE` — the artefact's claims reference evidence that no longer exists; say which.

End the file with a line beginning `RELEASE:` that says either
`RELEASE: CLEAR — all eight reviewed` or `RELEASE: BLOCKED — <units>`.

A blanket "looks good" across eight artefacts with no per-item evidence is the failure mode this
unit exists to prevent; grade each one separately even when you are confident.

## Gates to run (report actual output, not a claim)
```
go build ./...
go vet ./internal/server/
go test ./internal/server/ -run 'TestP3001|TestP3016|TestP3017|TestP3018|TestP3019|TestP3020' -count=1 -v
npx tsc --noEmit
npx vitest run
```

## Close header (gate refuses without these four lines, exact form)
```
**Commit:** 60f1f9760c0427d95291040f45a724682db1c705
- reviewed_by: reviewer
- verdict: PASS|FIX-FIRST|NEEDS-REVIEW
- verdict_sha_of_head: 60f1f9760c04
```
No commit is expected from you — cite the head you reviewed. That is the one case where the
`Commit:` line names someone else's sha, and it is correct because you changed nothing.

## Comms — two hard requirements
1. Your FINAL assistant turn must contain the literal artefact path
   `/opt/data/tmp/probe123/P30-SWEEP_REVIEW.md`. Several siblings in this family ended on a
   skill save or router chatter and their closes had to be waived on row order. The close line
   is the LAST thing you write — no skills, no housekeeping after it.
2. Do not re-derive numbers a command already printed, and do not narrate intent.
