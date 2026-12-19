# A4-08R — M4-UI re-gate (FIX-FIRST remediation A4-07F)

```
unit: A4-08R | gate: M4-UI re-gate | verdict: PASS | verdict_sha_of_head: 2f13218
reviewed_by: reviewer | reviewed_at: 2026-12-19 23:50 UTC
**Commit:** 2f13218 (unit record) ; code head 162ee99
```
branch reviewed: `a4-07f` (2f13218; code 162ee99 — Fleet KPI/VM detail byte formatting via formatBytes, nav tab badges, user pill de-dupe, byte-fixture tests).
prior gate: /opt/data/tmp/anchor/M4/A4-08_GATE.md (FIX-FIRST @ 90f8490, code 725de74).
review copy committed: `REVIEWS/15-reviewer.md` on `a4-08r-reviewed` cut from 2f13218 (pushed).
method: own scratch clone of 2f13218; `npm run build` + `npx vitest run`; own mock API server byte-exact (7 VMs = 53,687,091,200 B memory / 858,993,459,200 B disk per `internal/api/handlers_vms.go:74`) on 127.0.0.1:19145; fresh 1440x900 Chromium captures of 9 route states; DOM measurements. SHAPE reuse `web/src/lib/format.ts:formatBytes` (new `fleetTotals` at `web/src/pages/FleetPage.tsx:40-46` is a 4-line sum helper, no parallel formatter).

## Suites at 2f13218 (re-run by this review)

| Suite | Command | Result |
|---|---|---|
| web build | `cd web && npm run build` | exit 0 — tsc --noEmit + vite 5.4.21, 108 modules, css 21.67 kB, built 2.04s |
| vitest | `cd web && npx vitest run` | exit 0 — Test Files 14 passed (14), Tests 88 passed (88) |
| `slate-*` in web/src | `grep -rn "slate-" web/src` | 0 utilities; 1 substring false positive `-translate-x-1/2` (ConsolePage.tsx:343) |
| `#3b82f6` in tsx/ts | `grep -rn "#3b82f6" web/src --include=*.ts --include=*.tsx` | 0 hits (`--info` token in index.css only, unchanged) |
| tokens unchanged | `git diff --stat 90f8490 2f13218 -- web/tailwind.config.js web/src/index.css` | empty (no token edits) |

## Findings re-verified (live @ 2f13218, byte-exact fixture)

| Finding | Fix site | Live measurement | Verdict |
|---|---|---|---|
| F1 Fleet KPI Memory/Disk byte-formatted | `FleetPage.tsx:290-301` `formatBytes(totals.memory)` / `formatBytes(totals.disk)`; `FleetPage.tsx:40-46` `fleetTotals`; tests `format.test.ts` (8589934592→8.0 GiB, 322122547200→300 GiB) + `FleetPage.test.tsx` byte KPI 8.0 GiB/300 GiB | `kpi-memory` = **50.0 GiB**, `kpi-disk` = **800 GiB** on 7-VM byte fixture (was 52428800 GB / 858993459.2 TB) | PASS |
| F2 VM detail CONFIG Memory formatted | `VmDetailPage.tsx:287-292` label `Memory`, `formatBytes(config.memory)`; `VmDetailPage.test.tsx` asserts formatted value + no `Memory (MB)` | `/vm/307` `config-memory` = **8.0 GiB**; `Memory (MB)` absent | PASS |
| F3 user pill de-duplicated | `NavBar.tsx:44-45,108-118` role chip only when `role !== username`; `FleetPage.test.tsx` asserts no `whoami-role` for admin/admin | `whoami` = `admin`; `whoami-role` absent; no `admin admin` in body text on all 8 pages | PASS |
| F4 nav counts as tab badges, loose block removed | `NavBar.tsx:41-42,64-71,91-98` badges `nav-badge-fleet` / `nav-badge-templates`; loose `fleet-counts` block removed | badges **7** / **5** on fixture; `fleet-counts` absent | PASS |

## Regression checks (DOM-measured on own captures, 1440x900)

| Check | Measured | Result |
|---|---|---|
| tokens | body bg rgb(10,10,15); card bg rgb(22,22,34) border rgb(30,30,46); active tab rgb(0,138,0); `+ New VM` bg rgb(0,138,0) fg rgb(4,18,10) | PASS |
| fonts | body `Inter, system-ui, -apple-system, sans-serif`; `.font-mono` `"JetBrains Mono", "Fira Code", monospace` | PASS |
| 44px nav | header height 44 on every captured page | PASS |
| KPI row / grid / drawer | 4 KPI tiles present; fleet grid `456px 456px 456px` @1440 (3 columns); drawer width 420, right edge 1440, bg rgb(22,22,34), border-left rgb(30,30,46) | PASS |
| overflow | `scrollWidth` 1440 (or 1432 with scrollbar) ≤ innerWidth=1440 on all 9 route states | PASS |
| other pages | templates 5 cards, deploy, deploy/7, console/307, settings/helpers, login rendered 1440x900 captures; pixel diff vs A4-08 captures ≤1.36% (fleet, expected) and ≤0.53% elsewhere (nav badge/whoami shift only) | PASS |

Note on grid: grid columns measured `456px 456px 456px` (3 columns @1440, scrollWidth 1440); the grid markup is untouched by `git diff 90f8490 2f13218 -- web/src/pages/FleetPage.tsx`. The A4-08 report's 356px figure is not reproduced on this build (measurement context differs), not a regression.

## Hostile attacks

1. MB-shaped mock could mask F1 again → unit test fixture uses raw bytes 8589934592/322122547200 and asserts 8.0 GiB/300 GiB; live mock byte-exact from `handlers_vms.go`.
2. Role chip suppression could hide role for non-matching users → condition is `role !== username`, diff shows `whoami-role` rendered only then; `admin/admin` shows single `admin`.
3. Badge addition could reintroduce a duplicate counts block → `fleet-counts` testid absent from DOM, badges sit inside tab links.
4. Formatter could diverge between card/detail/KPI → all three import the same `formatBytes` from `lib/format.ts`.

## Verdict

**PASS** @ `2f13218` (code 162ee99). F1–F4 closed with byte-exact live evidence; suites build exit 0, vitest 14/88 exit 0; tokens/fonts/44px nav/grid/drawer/overflow unchanged; no new findings.

A4-08R PASS — /opt/data/tmp/anchor/M4/A4-08R_GATE.md · verdict PASS @ 2f13218 · suite build exit 0, vitest 14 files/88 tests exit 0 · open: none
