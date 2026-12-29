# P33-11 — CORRECT THE P33-08 RECORD (wrong repo)

unit: P33-11
owner: operative
workflow: wf_probe1 / P33
reviewed_by: reviewer
verdict: NEEDS-REVIEW
sha: b403655348ffefb5b2d9b7a402d22c305293da81
Commit: b403655348ffefb5b2d9b7a402d22c305293da81
verdict_sha_of_head: b403655348ffefb5b2d9b7a402d22c305293da81

## Verdict table

| # | acceptance item | method | evidence (from disk) | verdict |
|---|-----------------|--------|----------------------|---------|
| A1 | hermes_router `test/universal-lane-config` no longer carries `P33_08.md` at its tip | `git ls-tree -r --name-only origin/test/universal-lane-config \| grep '^P33_08'` | no line, rc=1; tip `34a981e` = `73567bc..34a981e` pushed on `test/universal-lane-config` | PASS |
| A2 | probe `main` carries `.workflow/operative/P33_08.md`, `origin/main == local` | `git show f8f3c0e:.workflow/operative/P33_08.md \| head -1`; `git rev-parse HEAD origin/main`; sha256 | `# P33-08 — ROLL OUT wss + CLOSE THE PLAINTEXT DOORS`; `f8f3c0e4eae6d55bd26b543d6225d86d5ce94f15` == `f8f3c0e4eae6d55bd26b543d6225d86d5ce94f15`; sha256 `fdc2d1a9ae7802877209aeb1862e2258daa7c0ec755054628955fd8d39153e86` == `/opt/data/tmp/probe123/P33/P33_08.md` | PASS |
| A3 | no other file changed by either commit | `git show --name-status <sha>` | hermes_router `34a981e`: `D P33_08.md` only (175 deletions); probe `f8f3c0e`: `A .workflow/operative/P33_08.md` only (175 insertions) | PASS |

## 1. hermes_router — wrong-home pair removed

Repo `/opt/data/plugins/hermes_router`, branch `test/universal-lane-config`.

```
$ git log --oneline -3            # BEFORE
73567bc M12-59 record: peer command link review fixes (ANCHOR 4d5304c8)
71f8a23 P33-08: record sha in header
adae75b P33-08: ROLL OUT wss + CLOSE PLAINTEXT DOORS — …; artifact P33_08.md

$ git show --stat adae75b | tail -2
 P33_08.md | 175 +++++++++++++++++…  (1 file changed)
$ git show --stat 71f8a23 | tail -2
 P33_08.md | 6 +++---             (1 file changed)
```

Revert (both, one commit, no conflicts):

```
$ git revert --no-commit 71f8a23 && git revert --no-commit adae75b
$ git status --porcelain
D  P33_08.md
$ git commit -m "P33-11: revert P33-08 record from hermes_router (wrong repo/branch) …"
[34a981e] P33-11: revert P33-08 record from hermes_router (wrong repo/branch) …

$ git log --oneline -3            # AFTER
34a981e P33-11: revert P33-08 record from hermes_router (wrong repo/branch) …
73567bc M12-59 record: peer command link review fixes (ANCHOR 4d5304c8)
71f8a23 P33-08: record sha in header

$ git show --stat 34a981e | tail -2
 P33_08.md | 175 --------------------------------------------------------------
 1 file changed, 175 deletions(-)

$ git push origin test/universal-lane-config
   73567bc..34a981e  test/universal-lane-config -> test/universal-lane-config

$ git rev-parse HEAD origin/test/universal-lane-config
34a981e56aa2902c98d84bc2440400567cb2ddd1
34a981e56aa2902c98d84bc2440400567cb2ddd1

$ git ls-tree -r --name-only origin/test/universal-lane-config | grep '^P33_08'
(no output, rc=1)
```

`adae75b` / `71f8a23` remain in history (reverted, not rewritten); the branch tip `34a981e` has no `P33_08.md`.

## 2. probe — record placed on main

Repo `/opt/data/workspace-operative/probe`, branch `main`, HEAD before = `2310031` == `origin/main` (unchanged by this unit).

```
$ cp /opt/data/tmp/probe123/P33/P33_08.md .workflow/operative/P33_08.md
$ git add .workflow/operative/P33_08.md && git commit
[f8f3c0e] P33-08: ROLL OUT wss + CLOSE PLAINTEXT DOORS — …; record corrected from hermes_router (34a981e revert)

$ git show --stat f8f3c0e | tail -2
 .workflow/operative/P33_08.md | 175 ++++++++++++++++++++++++++++++++++++++++++
 1 file changed, 175 insertions(+)
$ git show --name-status --oneline f8f3c0e | head -2
f8f3c0e P33-08: ROLL OUT wss + CLOSE PLAINTEXT DOORS — …
A	.workflow/operative/P33_08.md

$ git push origin main
   2310031..f8f3c0e  main -> main

$ git rev-parse HEAD origin/main
f8f3c0e4eae6d55bd26b543d6225d86d5ce94f15
f8f3c0e4eae6d55bd26b543d6225d86d5ce94f15

$ git log --oneline 2310031..HEAD
f8f3c0e P33-08: … record corrected from hermes_router (34a981e revert)
$ git merge-base --is-ancestor 2310031 HEAD && echo yes   # HEAD^1 == 2310031
yes
$ git merge-base --is-ancestor 5fe16d5 HEAD && echo yes
yes
$ git rev-parse HEAD^1
2310031310463615538dbae49b989e54096d797c
$ sha256sum .workflow/operative/P33_08.md /opt/data/tmp/probe123/P33/P33_08.md
fdc2d1a9ae7802877209aeb1862e2258daa7c0ec755054628955fd8d39153e86  .workflow/operative/P33_08.md
fdc2d1a9ae7802877209aeb1862e2258daa7c0ec755054628955fd8d39153e86  /opt/data/tmp/probe123/P33/P33_08.md
```

`2310031` history untouched (HEAD^1 == 2310031; `5fe16d5` ancestor). One file added, content byte-identical to the tmp record. No rollout step was re-run.

## 3. Open item

Guard at the source: P33-08 was committed to `hermes_router` (a coordination repo) because the agent's cwd was `/opt/data/plugins/hermes_router` when the artefact was written, and no gate checks that a unit's `<MILESTONE>_<NN>.md` lands in the repo that owns that milestone. A pre-commit / skill-level check — reject a commit of `P33_*.md` at a repo root that is not in the unit's declared repo list (or require the artefact path's repo to match the workflow's repo) — would have blocked the pair before it landed. NOT BUILT here (stated only, per brief).

## 4. Close line

P33-11 PASS — /opt/data/tmp/probe123/P33/P33-11_RECORD.md · sha 34a981e (hermes_router revert) + f8f3c0e (probe record) · suite A1 PASS/A2/A3 PASS 3/3 · open: wrong-home guard at source (stated, not built)
