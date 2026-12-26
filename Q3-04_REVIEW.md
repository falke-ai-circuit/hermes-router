**Commit:** c0b9a6e6837050c95ffb5a2a91ea2ac1eee2f699
reviewed_by: reviewer
verdict: PASS
verdict_sha_of_head: 2726bfd9f111123357373ac9d6e59a459cd30ff6

# Q3-04 — parent review of docs/reviews/Q3-02_HOST_SCREEN.md (gate unit)

unit: Q3-04 | owner: reviewer=parent-review (gate) | author of reviewed doc: operative (reviewer != author)
reviewed object: `docs/reviews/Q3-02_HOST_SCREEN.md` at branch `morph-w1`, HEAD `2726bfd9f111123357373ac9d6e59a459cd30ff6` — blob `d633dff28f06c393d0db8e1c716f87d00e166bb4`, sha256 `9a260d03e4a21c75c223bd1e84e7498e38bec20e912e73122ad01c4a1e3a657c`, 213 lines.
basis: committed doc bytes + git lineage only (read-only; author's file not edited).

## 0. Limits (stated, not charged as author defects)

1. **Raw evidence dir PRUNED.** `/opt/data/tmp/morph1` does not exist (`ls: cannot access '/opt/data/tmp/morph1': No such file or directory`), so `q302_raw/` (5 search responses, 9 clone measurements, 3 built binaries + sha256, 3 VT 503 bodies) cannot be re-verified. Every raw-file-backed number is graded as E4 unless it re-derives from the doc's own tables. The doc's statement "Deliverable backed by raw files in q302_raw/" (§11 line 208-209) is therefore unverifiable now — neither confirmed nor refuted; the brief states the prune is environmental.
2. **VT leg BLOCKED, not PASS.** Doc §6/§10 records 3/3 `POST /api/vt/scan` -> 503 DETECTOR UNPROVEN (deployed image lacks `scripts/fixtures/probe-client-control.exe`; `MANTLE_LINKAGE_CONTROL` unset) and the F1 linkage gate refusing stock binaries by design (exit 1 ABSENT). Code sides checked at 2726bfd: `internal/server/linkage_gate.go:5-12` states exit 0 LINKED / 1 ABSENT / 2 DETECTOR UNPROVEN, fail-closed; `internal/server/handler_vt.go:40-44` calls `enforceLinkageGate` and returns before any `newVTScanner` (constructors at lines 61, 101, 274). This review does not treat the VT leg as PASS; it remains the owner ruling Q3-05.
3. No clean-host and no detections/total claim is accepted or implied: §6 lines 142-144 and §8 lines 171-180 state the floor is UNKNOWN and no ratio exists.

## 1. Commit lineage (E2)

- `git log --stat 07bad81..2726bfd`: exactly 3 commits, each touching only `docs/reviews/Q3-02_HOST_SCREEN.md` — `2b66eb1` (212 insertions, content), `a4aeab3` (+2/-1, close header), `2726bfd` (1 line, verdict_sha_of_head). `git diff 07bad81 2726bfd --stat` -> 1 file, 213 insertions.
- Parents: `2726bfd` <- `a4aeab3` <- `2b66eb1` <- `07bad81`.
- At review time (before this review's commits) `git rev-parse HEAD` == `git rev-parse origin/morph-w1` == `2726bfd9f111123357373ac9d6e59a459cd30ff6`; `git show 2726bfd:docs/reviews/Q3-02_HOST_SCREEN.md` sha256 equals the working-tree file (`9a260d03…`). This review adds only `docs/reviews/Q3-04_REVIEW.md` on `morph-w1` (content commit `c0b9a6e6837050c95ffb5a2a91ea2ac1eee2f699`, header/metadata commits after it), pushed; origin/morph-w1 == HEAD.

## 2. Numbers checked against the doc's own sections (A2)

- **5 queries / 51 unique repos**: §1 table items returned 3+30+9+9+1 = 52; line 37 "sum of returned items 52, one repeat across q2/q3" -> 52−1 = 51 = stated 51. Consistent. (`total_count` column sums to 101 but the doc derives the union from items returned, not total_count, and q2 discloses 30 of 79 returned — no hidden mismatch.)
- **9 measured**: the 9 shortlist names in §1 (lines 42-44), the 9 rows in §2 and the 9 rows in §7 are the identical set (set equality, 9/9/9); §2 has 3 "PASS structural" + 6 "REJECT", matching "it rejected 6 of 9".
- **3 builds**: sizes 18,348,032 / 22,036,480 / 26,379,264 B appear identically in §4 (lines 87-89), §5 (lines 104-105), §7 (lines 153-155) and §11 (line 211); all < 33,554,432 B (32 MiB); mtail headroom 33,554,432−18,348,032 = 15,206,400 B = 15.2 MB (matches line 167). The three §4 sha256 values are valid 64-hex.
- **Code citations**: `internal/github/searcher.go:162` = `func (s *Searcher) SearchByTopic(...)` ✓; `internal/server/linkage_gate.go:1-20` contract ✓; `internal/server/handler_vt.go:40-44` gate-before-scanner ✓; `scripts/morph-preflight.sh:36` = `VT_KEY="${MANTLE_VT_KEY:-/data/vt_key}"` ✓.
- **Inconsistency 1 (§9 line 185)**: "the three built binaries (42 MiB)" — the doc's own §4 sizes sum to 66,763,776 B = 63.7 MiB, and §9's own line 188 says `/data/uploads/*.exe (66.8 MB)`. 42 MiB cannot be re-derived from the doc's tables.
- **Inconsistency 2 (§8 line 167-168 vs §2 line 53)**: §8 calls mtail "a single well-formed main at cmd/mtail"; §2 records mtail's real-main column as `cmd/mtail (+ mdot, mfmt, mgen)` — four command mains. (§7 row 1 avoids the word "single"; rows 2-3 say single main, consistent with §2 root/root.)
- **Inconsistency 3 (§1 line 25)**: cites `internal/server/server.go:109` for GET /api/github/search; at both 2b66eb1 and 2726bfd that route is `server.go:132` (`{"/github/search", auth(s.handleGitHubSearch), true}`), while line 109 is `{"/analyze-binary/match", ...}`. Endpoint exists; the line number is wrong.
- **Inconsistency 4 (§11 line 204)**: doc records `verdict_sha_of_head: a4aeab3 (close commit; the single metadata commit after it changes only this line)`. On committed bytes there are two metadata commits after the content commit: a4aeab3 (added `commit:` + `verdict_sha_of_head: CLOSE_SHA_PLACEHOLDER`) and 2726bfd (changed that line to a4aeab3). The recorded sha is not the head that contains the record (2726bfd).

## 3. Falsification (A4)

What would make PASS-STRUCTURAL false on the committed bytes: a cited commit that does not exist or a doc blob that does not match; a load-bearing count (5 / 51 / 9 / 3) that fails re-derivation from the doc's own tables; a cited code contract contradicted by the bytes at the cited path; or a VT result rendered as a measured ratio / clean-host claim.

Found: (a) no missing commit — 2b66eb1/a4aeab3/2726bfd exist in line, 212-insertion content commit, blob sha matches; (b) load-bearing counts all re-derive (52−1=51; 9/9/9 set equality; 3 sizes consistent across four sections; 3 shas valid 64-hex); (c) cited gate contract and before-scanner ordering present at 2726bfd; (d) VT leg reported BLOCKED/UNMEASURED, no ratio or clean-host claim present, floor stated UNKNOWN. The four defects above (three citation/accounting slips and one close-header lineage slip) are non-load-bearing: none moves any of the 9 candidates' structural verdict, the 3 PASS rows, or the recommended host (mtail still has the deepest internal tree per §2). PASS-STRUCTURAL stands on the committed text.

## 4. Verdict and corrections

**PASS** — PASS-STRUCTURAL holds on `docs/reviews/Q3-02_HOST_SCREEN.md` at 2726bfd. Non-blocking corrections to the operative's doc, recorded only (this reviewer made no edit to it):

1. §1 line 25: `server.go:109` -> `server.go:132`.
2. §9 line 185: `42 MiB` -> `63.7 MiB` (66,763,776 B).
3. §8 line 167-168: `a single well-formed main at cmd/mtail` -> one of four command mains (`cmd/mtail`, `cmd/mdot`, `cmd/mfmt`, `cmd/mgen`, per §2 line 53).
4. §11 line 204: record the head that contains the record (2726bfd), not a4aeab3, and correct "single metadata commit" (two: a4aeab3, 2726bfd).

Evidence classes: E2 for every check above (own git show/log/sed/grep at 2726bfd); E4 only for raw-file-dependent measurements (search counts, clone measurements, build bytes/sha256, 503 bodies) — unverifiable after the prune (limit 1) and not load-bearing for this verdict's re-derivation. No live API call, no deployment change, no morph run, no product source edit.
