```
unit: P32-03J
owner: reviewer
sha: 5c03a8f
reviewed_by: reviewer
verdict: PASS
verdict_sha_of_head: 5c03a8f
open: none blocking — three non-blocking notes (N1 §16 F2 row still says "+ IsRefusalCode"; N2 line 256 parenthetical reads like the old ordering; N3 pre-existing ±1 openSealed :647 vs :646)
```

# P32-03J — FINAL RE-GATE: P32-02 design at 5c03a8f (fix of P32-03G F1)

VERDICT PASS /opt/data/tmp/probe123/P32/P32-02_DESIGN.md 5c03a8f 1071 lines 80968 B sha256 64f0bbb66248ab5abdc4c0d15cc92d29cb576e099e573c75e1e1a8c513ded894

Design artefact: `.workflow/architect/P32-02_DESIGN.md` at 5c03a8f, byte-identical to the /opt/data/tmp
copy (both sha256 64f0bbb6…). Repo `/opt/data/workspace-operative/probe` main = `5c03a8f`, tree clean.
`git show --stat 5c03a8f` = 1 file, +65/-26, `.workflow/architect/P32-02_DESIGN.md` only;
`git diff --name-only 8047964..5c03a8f` = the design file + the two P32-03G review/close files — no .go
file changed, so the code at 5c03a8f == 8047964 == a342b9a.

RECIPIENT EXPERIENCE: re-read §2.2 P1/P2 at 5c03a8f; read `policyRefusalLine` at 5c03a8f
(agent.go:957-979); re-ran the premise greps/seds the design cites; read the full 65/26 diff for
regressions.

SHAPE none — design only.

## Q1 — is P32-03G F1 closed? YES

- Placement: §2.2 P2 (design :235-237) now reads "**P2 — `policyRefusalLine` gains the `PEER_*` branch,
  INSERTED at `agent.go:971/972` — between the closing `}` of the `IsTerminalRefusalCode` branch
  (`:971`) and the guard at `:972`** … conditioned on `protocol.IsPeerRefusalCode` ONLY". At 5c03a8f
  `agent.go:971` is the `}` closing the terminal branch and `agent.go:972-974` is
  `if !protocol.IsForwardRefusalCode(env.Error.Code) { return "", false }` — the insertion point named
  is the exact gap between them (:971|:972).
- Predicate: the P2 code block (:243) is `if protocol.IsPeerRefusalCode(env.Error.Code) {`, and P1
  (:214-230) defines only `IsPeerRefusalCode` (`strings.HasPrefix(code, "PEER_")`) and explicitly rejects
  the combinator: "NO `IsRefusalCode` combinator … a `IsRefusalCode = IsForwardRefusalCode ||
  IsTerminalRefusalCode || IsPeerRefusalCode` helper is rejected because any branch conditioned on it
  that runs before the `FORWARD_*` guard is also true for `FORWARD_*` and would shadow the branch at
  `agent.go:972-978`" (:225-230).
- No shadow: with the branch before :972 and the predicate narrowed to `PEER_`, a `FORWARD_*` code
  matches false and falls through to :972-978 (`[policy] admission refused: …`); a terminal code is
  returned at :964 first; :964-971 and :972-979 keep their form. The new cell §7.2
  `TestP32_02_ExistingRefusalLinesUnchanged` asserts the FORWARD_* and `E2E_KEY_REQUIRED` lines are
  byte-identical to 8047964 and that a `PEER_*` envelope never prints "admission refused".
- No stale operative placement: `grep -n 'after the `FORWARD_\*` branch'` over the design returns only
  :1062 (§16.1, which quotes the OLD text as the thing fixed). Updated placement strings verified at
  §2.1 (:196), §2.2 P2 (:235-237, code block :239-249), §2.2 table (:270-271), §6 P1/P2 (:576-577),
  §7.2 PREMISE/WRONG-if (:642-646), D-10 (:932-938), §16 F2 row (:1047), header (:5-11).
- §7.2 premise correction: "→ 39 (CodePeerAdmittedDenied), 51 (CodePeerSecRequired), 56 (comment): two
  constants, no predicate" (:642) matches x → 39, 51, 56.

## Q2 — code citations at 5c03a8f (== 8047964 for .go)

- P1 anchors: `IsForwardRefusalCode` :90, `IsTerminalRefusalCode` :110-112 (body `E2E_` ||
  `CodeAgentRouteIDMismatch`); `grep -rn 'IsPeerRefusalCode' --include=*.go . | grep -v vendor` → 0 hits
  (still absent today).
- PEER constants: admission_refusal.go:39 `CodePeerAdmittedDenied`, :51 `CodePeerSecRequired`;
  `server/agent_sec.go:120` `const RefusalAgentSecPinMismatch = protocol.CodePeerAdmittedDenied`.
- Failure-mode rows: agent.go:2156 `isUnauthorizedDialErr`; agent.go:41 `authRefusalMaxAttempts = 5`;
  agent.go:544-562 the 401 rotate/fall-through block; agent.go:957-979 `policyRefusalLine`;
  agent.go:1011-1019 latch (`policyRefusalTerminal = protocol.IsTerminalRefusalCode(...)` at :1015);
  agent.go:632-648 refused block; agent.go:671 `terminalRefusalBackoffFloor = 30 * time.Second`;
  agent_sec.go:309-312 (pin err → `CodePeerSecRequired`), :487-494 (verify fail → `CodePeerSecRequired`);
  agent.go:613-614 (log + `return serr` at :614); relay.go:393-396 `*ForwardRefusal` ⇒ return;
  relay_ws.go:1368-1374 `Code: RefusalAgentSecPinMismatch`; forward_policy.go:1007-1014 error envelope;
  relay.go:697-703 the JSON refusal envelope. All match; only the pre-existing ±1 on openSealed (N3).

## Q3 — §7.2 cells still literally true

Cells named at :633-653: `TestP32_02_PolicyRefusalDoesNotFailover`,
`TestP32_02_PeerAdmittedDeniedDoesNotFailover`, `TestP32_02_Auth401DoesNotFailover`,
`TestP32_02_TransportFailureFailsOver`, `TestP32_02_RevocationRefusalEndsWalk`,
`TestP32_02_SingleTargetPeerRefusalLatches`, `TestP32_02_ExistingRefusalLinesUnchanged`. The new cell's
quoted strings match the code at 5c03a8f: terminal `"[policy] terminal refusal: %s — %s; %s"` (:969-970)
and FORWARD `"[policy] admission refused: %s — %s (limit=%d current=%d); refused by policy, not a
handshake/auth/TLS failure"` (:977-978); the new branch prints `"[policy] refusal: %s — %s; refused by
policy, not a handshake/auth/TLS failure"` (:244). "policyRefusalLine returns (\"\", false) at
agent.go:973" is true (line 973 is the `return "", false`). The WRONG-if now names the guard check
"or `agent.go:972-974` is not the `if !protocol.IsForwardRefusalCode(env.Error.Code) { return \"\",
false }` early return" — true at 5c03a8f.

## Q4 — regression check of the +65/-26 diff

Hunks: header fields (:2-11, amended_by P32-03F+P32-03H, head_at_fix 8047964, reviewed_by
pending-P32-03J, open line), repo line (:16, HEAD 192dad3 with the "code identical" note), §2.1 row
(:196), §2.2 P1 (:214-230), §2.2 P2 (:235-260), table rows (:270-271), §6 P1/P2 (:576-577), §7.2 premise
+ WRONG-if (:663-668), one added acceptance cell (:656), D-10 (:932-943), §16 F2 row (:1047), new §16.1
(:1056-1071). No other claim changed: no count, sha, line reference to the walk/pin/revocation sections
(§2.3, §2.4, §3.3, §4, §6 B-rows, §7.3, §8) was touched; the F1/F3/F4-F7 fixes from 8047964 are
byte-identical to the P32-03G state.

## Non-blocking notes

- **N1** §16 F2 row (:1047) still reads "§2.2 P1 `IsPeerRefusalCode` + `IsRefusalCode` in
  internal/protocol/admission_refusal.go" while P1 (:214-230) and §6 P1 (:576) drop the combinator. The
  operative rows are consistent; the history cell is stale.
- **N2** :256 "a `FORWARD_*` code never reaches it (it is after it)" reads like the old ordering. Under
  the new placement a `FORWARD_*` code does reach the new `if` (it evaluates false) and falls through to
  :972-978; the operative statements (:235-237, :243, :576-577, D-10, §16.1) and the code block place
  the branch before the guard. Wording only.
- **N3** pre-existing: `openSealed` cited as agent_sec.go:647-702 (:129, :197); the func signature is at
  :646. Not touched by this fix.

## Verdict

PASS. P32-03G's sole blocking finding is closed in the design text; prior F1/F3/F4-F7 remain closed;
gates 1-4 read true at 5c03a8f. The design is ratified to P32-04. No design edit; no product code change.
