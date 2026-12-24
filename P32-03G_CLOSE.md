```
unit: P32-03G
owner: reviewer
sha: 8047964
reviewed_by: reviewer
verdict: FIX-FIRST
verdict_sha_of_head: 8047964
open: F1 — the F2 fix (policyRefusalLine PEER_* branch) is placed after the `if !protocol.IsForwardRefusalCode(...) { return "", false }` guard at agent.go:972-974, so the branch is dead code for PEER_* codes; F1/F3/F4-F7 verified closed
```
Outcome: re-gate of P32-02 design at 8047964 — FIX-FIRST on one blocking finding: §2.2 P2 inserts the PEER_* branch "after the FORWARD_* branch" (agent.go:972-979) while the guard at agent.go:972-974 returns ("", false) for every non-FORWARD code, so PEER_ADMITTED_DENIED still never latches; the branch must go before the guard and branch on IsPeerRefusalCode (IsRefusalCode would also shadow FORWARD_*). Prior F1 (both hop sites gated by advanceOnFailure; !refused at drop site), F3 (unsupportedFor per URL), F4-F7 (2 hits, :94, main.go:409-411 one statement, §1.4 copy guard) are closed; gates 1, 2, 4 pass, gate 3 stays broken until F1 is fixed.
