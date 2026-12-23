VERDICT PASS docs/RESTRUCTURE-PROPOSAL.md 0ede22d suite: not run (document review)

# Round-7 review — hermes_router restructure proposal (r7), C1 confirmation

Repo `/opt/data/tmp/m59/swap/hermes_router`, branch `remove-swap`, HEAD `0ede22d`,
parent `aadea62`. Artefact `docs/RESTRUCTURE-PROPOSAL.md`, 643 lines, 56,340 B,
sha256 `500c47dab46b154517b0f7a2d8ada03c7fb8b52068e6b48e52370fdce0749ede`.
Scope: round 6 left one condition (C1, count line vs its own enumeration). Checked
C1 closed and no other change since `aadea62`.

## C1 — CLOSED (E1/E2)

Line 359-361 now reads: "**Eleven files, fifteen sites — four at module level,
eleven function-local**". Independent AST scan of the package tree (own run, all
`.py`, scope-aware walk, tests excluded): 15 production import sites of
`persona_card`/`instinct_frame` in 11 files, 4 module-level, 11 function-local.
Matches the count line and the enumeration item for item:

| kind | sites |
|---|---|
| module-level (4) | `__init__.py:25`, `method_card.py:42`, `reflex_lane.py:37`, `refusal_doctrine.py:68` |
| function-local (11) | `core/canonical.py:132`, `render_payload.py:463`, `pre_render.py:1245`+`:1311`, `decision.py:2311`+`:2319`, `anchor_exec.py:2625`, `completion_audit.py:2642`+`:2671`, `instinct_frame.py:116`+`:126` |

All 15 sites still listed in the text, line numbers unchanged; the 7-files/11-sites
figure the r6 line quoted is now correctly labelled as the function-local subset
(7 files, 11 sites). No stale count elsewhere in the doc (grep for
`persona_card` + count words: only the r5/r7 log rows and the §2 move table).

## No other change (E1)

`git diff aadea62..HEAD` = two files:
- `docs/RESTRUCTURE-PROPOSAL.md`: 2 hunks only — status line `r6`→`r7`; revision log
  row `r6` loses "(this)" and an `r7 (this)` row is added; the count-line hunk.
  Enumeration, §2, Appendix A, milestones byte-identical (lines shown as context).
- `reviews/restructure-proposal-aadea62-2026-12-23.md`: new file, my own round-6
  verdict being committed (no proposal content).

`git diff --stat 2edc30d..HEAD -- . ':!docs' ':!reviews'` is empty: no code delta in
the tree; base measurements unaffected. One unrelated untracked file in the tree
(`reviews/restructure-proposal-c7af520-2026-12-22.md`), pre-existing, not in HEAD.

## Regression

None. 643 lines / 56,340 B, sha matches the stated size; C1 was text-only and the
fix touched text only. No new open condition.

## Disposition

C1 closed, round-6 verdict PASS-WITH-CONDITIONS converts to PASS. Coder may cut
`restructure/v7` from `0ede22d` and start S0. S0's own gates (baseline test count,
`bash scripts/ci.sh`, `.importlinter` contracts) still apply as written in §2.8.
