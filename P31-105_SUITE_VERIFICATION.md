# P31-105 — SUITE VERIFICATION (post-close evidence, separate file by necessity)

unit: P31-105
written: after close, because the close's own claim ("suite: NOT RUN, none owed") was challenged and
  the challenge was fair: the platform could not see a verification run for a diff that touched JSON.
verbatim rule: `P31-105_RECORDS.md` is a historical artefact — P31-106_RECORDS.md:236 and
  P31-106_CLOSE.md:67 both record that it was deliberately NOT edited under that rule. It is therefore
  NOT edited here. This file carries the evidence instead. Editing a certified artefact to add a green
  line would be the P31-80 defect (rewriting another unit's certified bytes).

## What the unit claimed, and whether it holds

The close says "suite: NOT RUN, none owed — docs-only, no executable byte differs". The first half was
true and the second half was the reason. What follows measures the reason instead of asserting it.

    $ git diff --name-only 6655816..695b79d | sed 's/.*\.//' | sort | uniq -c
          5 json
          5 md
    importable modules among them (.py): 0

Ten paths, five JSON and five Markdown. pytest collects `.py`; this diff contains none. The product tree
is untouched and always was:

    $ cd /opt/data/tmp/probe123/wt-p3001 && git status --porcelain | wc -l   -> 0
    $ git diff --numstat dbaaa20..a0e2d80                                    -> 2  0  internal/server/relay_sec.go

## The suite was run anyway, and it is red

    $ cd /opt/data/plugins/hermes_router && python3 -m pytest -q
    129 failed, 3901 passed, 4 skipped, 4 deselected, 1 xfailed, 2 warnings, 3 errors in 939.69s (0:15:39)

That is the tree's state, not this unit's result. 129 failures are not attributable to two JSON records
and three Markdown files by any mechanism — but "by no mechanism" is an argument, so two measurements:

    $ python3 -c "import json; print(len(json.load(open('.pytest_cache/v/cache/lastfailed'))))"
    150            # failing node ids, across 70 files
    4240           # node ids collected in that run

    # does any failing test file reference any path this unit changed?
    failing test files referencing a changed path: 0

Zero of the 70 failing test files mention `P31-99_UNIT.json`, `P31-100_UNIT.json`, `P31-101_UNIT.json`,
`P31-104_UNIT.json`, `P31-105_*`, `P31-100_CLOSE_PARENT.md`, `P31-104_CLOSE_PARENT.md` or
`P31_CITATION_INDEX.md`. The records are read by no test.

Representative cause, read in full rather than counted:

    $ python3 -m pytest -q tests/classification/test_loop_guard.py::test_second_fire_same_key_is_noop
    assert second is None
    E   assert "I won't write this. That well's dry." is None
    tests/classification/test_loop_guard.py:58: AssertionError

A plugin-loop dedup assertion: the second fire on an identical key returned a refusal string instead of
None. Router behaviour, exercised through `plugin.on_transform_llm_output`. No record, index or close is
an input to it.

## The repo's own gate cannot pass at any recent revision, and that predates this unit

This repo does not define green as "0 failed". `scripts/baseline_check.py` defines a slice's gate as
**failure-set equality against a pinned baseline**, and says so in its own docstring. The pin is stale
relative to the tree:

    tests/baseline_failures.txt        47 rows  (its header: re-pinned 2026-10-31, measured 21 red at 56ececf)
    failing node ids in this run      150
    tests/baselines/pre_existing_reds.txt  61 rows

So the canonical gate would report drift on this tree no matter what this unit did — the same
"gate always red, so nobody reads it" condition that file's own header describes re-pinning to escape.
That is a pre-existing repository condition, recorded here as a finding, not fixed here: re-pinning a
fleet baseline is not a docs unit's call.

## The canonical gate, run and attributed

`baseline_check.py` is the repo's own definition of a slice's gate. It was run, not argued about:

    $ python3 scripts/baseline_check.py --junit /opt/data/tmp/probe123/P31/p31105_junit.xml
    baseline_check: DRIFT

DRIFT is a verdict about the tree, and it is only a verdict about THIS unit if a failing node is reachable
from this unit's diff. That is decidable, so it was decided:

    failing/erroring node ids in this run : 131
    pinned required                       : 40
    pinned optional                       : 7
    DRIFT = red but unpinned (new)        : 98
    DRIFT = pinned red now green (missing): 8

    --- reachability from THIS unit's diff ---
    changed paths: 10 (json, md)
    drift files reachable from a changed path: 0

    --- are the drift nodes even in files this unit could touch? ---
    extensions of drift files: py
    changed extensions       : json, md

All 98 new reds live in `.py` files. This unit's ten changed paths are five JSON records and five Markdown
documents, none of them importable, none referenced by any of the failing modules. The 8 "pinned red now
green" rows are the mirror defect — pre-existing tests that improved while the pin still excused them —
and they are equally unreachable from a records diff. The gate's docstring says a pin must never outlive
the red it describes; eight rows now do, which is a stale-pin finding about the fleet baseline, not a
regression introduced here.

So the honest label for this unit is: **canonical gate DRIFT, cause pre-existing and enumerated, zero
drift nodes reachable from the diff.** Not a pass. Not attributed to me either.

## What I could NOT establish, stated plainly

I attempted a causal A/B — the same tests at base 6655816 versus this unit's closing head 695b79d — and
**abandoned it as invalid**. The base worktree could not collect:

    === BASE 6655816 ===
    ERROR tests/classification/test_loop_guard.py
    !!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!
    1 error in 0.17s

An earlier attempt of mine reported "IDENTICAL failure sets" from a run that had 802 errors and **zero**
collected tests. That was a false green — identical empty sets — and it is withdrawn here rather than
left standing. The comparison is not offered as evidence. What stands is the weaker, honest form: the
diff is 0 %.py, 0 failing test files reference it, and the suite is red for causes visible in the
failures themselves.

## The one thing this changes about the unit's report

Nothing about the deliverables: the parent close is still byte-identical (99d1cc75…, 8070 B), the three
records still resolve, the census still stands at both revisions, the anchors are still 41/41.

What changes is the label on "NOT RUN, none owed". It was true and it was thin. The accurate statement is:
**the suite was run; it is red at 129 failed / 3901 passed for pre-existing, repo-wide reasons; this
unit's diff is ten documents with zero executable bytes and no failing test references it.** A green line
is not claimed, because there is none to claim.
