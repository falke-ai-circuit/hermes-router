```
unit: P32-03
owner: reviewer
sha: ffe3a017c1e71969e62c53012ece830582a71c90
suite: git rev-parse/log/show exit 0; grep json:"server" -> 6 exit 0; grep Contains(.*"/ws") -> 5 exit 0; grep json:"servers" -> 1 exit 0; grep '"servers"' -> 2 (design claims 3) exit 0; grep -i revoke internal/agent -> 0 exit 0; grep -c AgentSec cmd/probe/config.go -> 0 exit 0; code reads at ffe3a01 exit 0
reviewed_by: reviewer
verdict: FIX-FIRST
verdict_sha_of_head: ffe3a017c1e71969e62c53012ece830582a71c90
open: F1 §2.4 drop-site code block hops after a latched policy refusal (incl. FORWARD_AGENT_REVOKED); F2 policyRefusalLine does not classify PEER_ADMITTED_DENIED frames; F3 dual's process-wide `unsupported` flag leaks a pin failure onto later candidates; F4-F7 text/count corrections
```
Outcome: design gate FIX-FIRST on P32-02 at ffe3a01 — F1-F3 blocking (refusal→hop fallthrough in §2.4; PEER_ADMITTED_DENIED not in policyRefusalLine; process-wide `unsupported` flag across candidates), F4-F7 text/count fixes; gates 4, 8, 10 pass, 5/7/9 pass with the F6/F7 corrections. No code changed; P32-04 not released.
