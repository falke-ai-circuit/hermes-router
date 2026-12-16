unit: P31-178R
owner: reviewer
sha: f2d9cf925b0de3e29648a1233f0bfcb84eb79309 (main)
suite: vitest 10 files / 67 tests passed exit 0; tsc exit 0; focused topologyLayout.test.ts 24 passed exit 0; mutation 2 failed | 22 passed exit 1
reviewed_by: reviewer
verdict: PASS
verdict_sha_of_head: f2d9cf925b0de3e29648a1233f0bfcb84eb79309
open: none blocking; no deploy owed by this unit

# P31-178R — gate f2d9cf9: relayed children on their parent's ray

Reviewed at HEAD f2d9cf9 in a detached worktree grounded on the commit object;
the default checkout also sits at f2d9cf9 with `origin/main...HEAD` 0/0. Worktree:
`/opt/data/tmp/probe123/wt/p31-178` (detached at f2d9cf9), restored file hash
`19f23ae0139a75b2e2b844c5db5c65fb62f4c701` == `git rev-parse f2d9cf9:web/src/components/topologyLayout.ts`.

## V1 CODE — topologyLayout.ts (blob at f2d9cf9)

Depth 1 is byte-identical to the prior rule: `angles.set(n.id, start + (i * 2 *
Math.PI) / list.length)` under `if (ring.depth === 1)` (:226).

Depth >= 2 inherits the parent's placed angle (:233-256):
- grouping key: `parentId = n.parent && byId.has(n.parent) ? n.parent : serverId` (:233)
- `const parentAngle = placedAngles.get(parentId)`; if undefined, deterministic
  uniform-ring fallback (:243-249) — hit only for a MAX_DEPTH-clamped parent on
  the same ring, so angle never depends on iteration order.
- `const delta = k > 1 ? Math.min(SIBLING_STEP, MAX_SIBLING_FAN / (k - 1)) : 0`
  with SIBLING_STEP=0.35 (:214), MAX_SIBLING_FAN=1.0 (:215). Symmetric fan:
  `parentAngle + (j - (k - 1) / 2) * delta` (:253). Total spread
  (k-1)*delta <= 1.0 rad, so bounded; k==1 gives delta 0 (exactly on the ray).
- siblings sorted by `a.id.localeCompare(b.id)` (:242) => deterministic id order.
- each ring's angles are resolved before placement, then
  `placedAngles.set(n.id, angle)` (:260) — shallow parents always placed before
  deeper children.

Cycle / missing parent: depth resolution unchanged (:168-176). A missing parent
or a parent cycle terminates at `seen.has(n.id)` / `parent.id === n.id` /
`seen.size >= MAX_DEPTH` -> depth 1, so those nodes stay on the depth-1 ring.

labelAnchor / labelDx / labelDy still derive from the new angle: `cos`/`sin`
of the resolved angle (:262-274), unchanged expressions.

No randomness, no physics: only occurrence of `Math.random` in the file is the
comment at :17 (grep verified).

SHAPE reuse web/src/components/topologyLayout.ts:computeLayout — the derivation
is inline in the existing ring loop; no new file, function, or parallel helper.

## V2 TESTS — topologyLayout.test.ts at f2d9cf9

C1 (:307-331): live 3-node payload shape — relay `radxa-e54c` + relayed child
`relay/fwd-srv-073dd2f8/balrog-win` (parent radxa-e54c, relayed) + direct
`gorproxmox`. Asserts parent depth 1, child depth 2 (:320-321), |angle diff child-parent|
< 0.5 (:324), < PI/2 (:327), cos(diff) > 0 (:328), child closer to parent than
to the direct agent (:329-330).
C2 (:333-352): 4 siblings under relay-a; offsets vs parent strictly increasing
in id order (:346), min separation >= 0.2 rad (:347), fan bounded within
(-PI/2, PI/2) (:350-351).

## V3 MUTATION — reset depth>=2 to uniform `start + i*2*PI/count`

Changed `if (ring.depth === 1)` -> `if (true)` (exact-string replace, count 1) so
every ring used the old uniform slot formula; ran in web/:
  Test Files  1 failed (1)
       Tests  2 failed | 22 passed (24)
  FAIL C1: expected 2.741592653589793 to be less than 0.5 (test :324)
  FAIL C2: expected -2.741592653589793 to be greater than 1.9707963267948965 (test :346)
  EXIT=1
Restored (`git checkout --`), hash matches blob: 24 passed (24), 1 file, EXIT=0.

## V4 SUITE — from /opt/data/tmp/probe123/wt/p31-178/web

- `npx vitest run`: Test Files 10 passed (10); Tests 67 passed (67); EXIT=0.
- `npx vitest run src/components/topologyLayout.test.ts`: 24 passed (24); EXIT=0.
- `npx tsc --noEmit`: EXIT=0.
- `npx vite build`: exit 0, emitted dist/index.html, dist/assets/index-CiifwtTc.js,
  dist/assets/index-D-YjhIoS.css — same hashed name as the committed bundle.
  `git status --porcelain -- web/dist` and `git diff --stat -- web/dist` are both
  EMPTY after the rebuild: the committed dist bytes are the build of this source
  (no hand-merge). embed.go:15 `//go:embed all:web/dist` ships the committed tree;
  old index-CO8iWvHg.js was deleted in the same commit.

## V5 VERDICT

PASS. Code matches every V1 check; C1/C2 are real (they red on the old uniform
rule and green on the fix); full web suite, tsc and reproducible dist all exit 0.

Deploy: none owed by this unit. The commit changes client geometry plus the
embedded dist; no Semver bump. The rebuilt UI reaches hosts only through a
separate server deploy/rollout unit (P31-177F balrog-win blocker is separate
and untouched here).
