# A report, from its reproductions to its causes

A bug is fixed when a test that failed on it passes and nothing else broke. **Never fix on a guess**: a change made before the cause is shown hides the bug, it does not remove it.

Read first: the project's `CLAUDE.md` (`Commands`, `Invariants`), `loc/TEST-PLAN.md` (which layer catches what, how tests are written) and the entries of `loc/PATTERNS.md` whose **When to use** matches.

Run each command on its own, exactly as written: no `cd`, variables, `;` or `&&`, so the plugin's permissions cover it.

## The quick

Your working plan is the `quick` file `loc/inbox/<NNN>-quick-<slug>.md`: `## Report` holds the user's words, `## Items` every matter `Q-NN`. Write it only with `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/quick_debug.py` (`--help` first), each step the moment it is known: a cut run goes on from it and repeats nothing. Do its `next_action` until `state` is `waiting` or `complete`. A source plan named there: only the accepted tasks are yours.

## 1. Reproduce

Every matter of the report becomes an item. What the user says is wrong and expects is true; a cause they name is only a hypothesis.

Get each as one command whose output shows it, e.g. `python -m pytest tests/test_export.py -k empty` → `KeyError: 'date'`. Use what the user gave; run it yourself. A related defect you meet is an item too (`--related`).

`loc/PRD.md` or `CLAUDE.md` contradicts or omits what the user expects: change it before any finding is evaluated (**The documents**).

A regression (it worked before): find the change that broke it with `git bisect run <the command>` when the command is quick, or by halving the input or the path through the code.

No reproduction: change nothing for this item. Write to it what you ran, what it printed and what it rules out, then one question for what is missing (input, environment, steps), with an example answer and the answer `abandon quick`:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/next_number.py --type question --slug "<few words>" --title "<the question>" --source "quick <NNN>" --by loc-debug
```

Fill it, and set the item `--status waiting --question <its number>`. Go on with the other items.

## 2. Evaluate

Once for all items, before any fix, and again for items added later:

1. The `architect` agent (Decide): what is right for each item, given the quick, the documents and each finding with its evidence and `file:line`.
2. The `judge` agent, with the same and the architect's rulings: per item `fix` or `enough`, recorded in the item.

Every `fix` is done in this run, however large. `enough` needs no change: its reason goes into the report.

## 3. Failing test

Write the smallest e2e test that fails **on this bug**, the way sections (e) and (f) of `loc/TEST-PLAN.md` say. Run it and see it fail on an assertion about the wrong behaviour, not on an import or a typo. One that passes has reproduced nothing: change the test, never the production code. A bug no test can reach (a device, the look of a page): the reproduction command from step 1 is the check, and say so.

## 4. Hypotheses

List two or three possible causes, each with a check that tells it apart: a value to print, a branch to force, an input to change. Run the cheapest check first. A hypothesis is shown when its check gives the result it predicts and the others' do not.

Temporary logging and probe scripts go to `loc/tmp/` or are marked in the code so you can find them again; step 6 removes them all.

Rounds of hypotheses go by the golden rule (rule 6), each recorded with `quick_debug.py try`: 3 alone; before each of rounds 4–6 the `architect` agent in Triage mode (the rounds so far, what was ruled out) says `continue` or `stuck`. Stuck, or round 6 shows no cause: stop changing code for this item and undo what you tried.

**No cause.** The `judge` says whether the test shows what the user reported, recorded in `guard`. `confirmed`: it stays in the tree as an ordinary failing test, never `skip` or `xfail`. `not confirmed`: hand over first; the test goes only after that, and only when the answer to `--handoff` says `remove_test`. The record is `loc/tmp/failure.json`, with every key the first command prints, `quick_item`, `ruled_out` and `test_text` too; no test possible: `test` is the reproduction command, `test_text` its steps.

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/failure_signature.py --keys
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/leftover.py --quick <NNN> --part errors --record loc/tmp/failure.json
```

`"known": true`: the file it names already has this failure. `problems`: complete the record. The `architect`'s report lost for good (`failed_round`, core rule 6a): the same `leftover.py` line, its `summary` in `evidence`, never a fix without a shown cause. Then go on with the next independent item.

## 5. Fix the cause

Change the code where the cause is, not where the symptom shows: a missing `None` check at the crash hides the wrong caller. The smallest change that makes the test pass; keep validation, error handling and the `Invariants`. Then run the failing test (it passes) and, only the tests the fix can break: those that run a changed file, directly or through code that uses it (grep), never the whole suite unless the fix reaches every test or the command takes no selection (say why). One the fix broke is fixed by the golden rule. The test now enters the e2e plan: an `e2e: <the bug>` row in section (f) of `loc/TEST-PLAN.md` (a part with a test file: extend that file), so later plans touching this code check it. An unfixed bug's test gets no row.

A choice only the user seems able to make: `pre_user.py` first (core rule 3; `--store` the quick): agreed, its `line` goes into your report. A decision whose facts changed: `pre_user.py changed-fact`, its `question` file at once, and the item waits on it. The fix changes what a document says: **The documents**, once its tests pass.

## The documents

Only when `loc/PRD.md` or `CLAUDE.md` must change, never a section marked `READ-ONLY FOR AI`. The key is the quick's number.

1. `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/frame_draft.py start --key <NNN>`; edit the copies; `check`, each basis `user: "<their words>"`. No such words: `pre_user.py`, never a guess. An answered changed decision: `--key <its question's NNN>`, that number as the basis.
2. The `architect`, then the `judge` agent, `Mode: entries`, with the copies, `changes.md` and the quick; after each, `reviewed --by`; an edit starts both again (golden rule).
3. `apply --key <NNN>`; its `summary` goes into the report. `ok: false`: do what `recover` or `problems` says.

## 6. Record

`state` is `waiting`: stop here with the question files. `complete`:

1. A command that failed and another way that worked goes to `loc/PATTERNS.md` (rule 10).
2. Remove your temporary logging and probes; `git status --short` shows only the run's changes and what was there before.
3. When the code changed: `Skill(skill: "masterskills:loc-journal", args: "<the bugs, their causes, the fixes and the tests>")`, once.
4. `quick_debug.py close --quick <NNN>`, with `--plan-next "<its next action>"` when it took part of a plan. Never start `loc-qa` or `loc-review`.
5. `"commit": true` in its answer: commit without asking, only this run's files. Never push.

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/commit_plan.py --quick <NNN> --message "fix(<area>): <what now works>"
```

## 7. Report

First line: `Status: done`, or `Status: waiting: <the question files>`. Then, briefly, per item: the reproduction, the cause with `file:line`, the fix, the test that now passes and the other tests run and their result; or what was ruled out and the file written. Last, the commit, or why there is none.
