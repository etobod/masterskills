# A bug, from its reproduction to its cause

A bug is fixed when a test that failed on it passes and nothing else broke. **Never fix on a guess**: a change made before the cause is shown hides the bug, it does not remove it.

Read first: the project's `CLAUDE.md` (`Commands`, `Invariants`), `loc/TEST-PLAN.md` (which layer catches what, how tests are written) and the entries of `loc/PATTERNS.md` whose **When to use** matches.

## 1. Reproduce

Get the bug as one command whose output shows it, e.g. `python -m pytest tests/test_export.py -k empty` → `KeyError: 'date'`. Use what the user gave; run it yourself. Note the command, input and output.

No reproduction: change nothing and stop with `Status: waiting: <one question>` for what is missing (input, environment, steps), with an example answer. First write to the note what you ran, what it printed and what it rules out: the answer comes back to you, or to a fresh agent that has only the note.

`loc/PRD.md` or `CLAUDE.md` contradicts or omits what the user expects: change it before any finding is evaluated (**The documents**).

A regression (it worked before): find the change that broke it with `git bisect run <the command>` when the command is quick, or by halving the input or the path through the code.

## 2. Failing test

Write the smallest test that fails **on this bug**, in the layer `loc/TEST-PLAN.md` names for it, the way section (e) says. Run it and see it fail on an assertion about the wrong behaviour, not on an import or a typo. A bug no test can reach (a device, the look of a page): the reproduction command from step 1 is the check, and say so.

## 3. Hypotheses

List two or three possible causes, each with a check that tells it apart: a value to print, a branch to force, an input to change. Run the cheapest check first. A hypothesis is shown when its check gives the result it predicts and the others' do not.

Temporary logging and probe scripts go to `loc/tmp/` or are marked in the code so you can find them again; step 5 removes them all.

Rounds of hypotheses go by the golden rule (rule 6): 3 alone; before each of rounds 4–6 the `architect` agent in Triage mode (the rounds so far, what was ruled out) says `continue` or `stuck`. Stuck, or round 6 shows no cause: stop changing code: the reproduction, what was ruled out by which check and the failing test's full text go through `leftover.py` (below); then remove the test from the tree.

## 4. Fix the cause

Change the code where the cause is, not where the symptom shows: a missing `None` check at the crash hides the wrong caller. The smallest change that makes the test pass; keep validation, error handling and the `Invariants`. Then run the failing test (it passes) and, only the tests the fix can break: those that run a changed file, directly or through code that uses it (grep), never the whole suite unless the fix reaches every test or the command takes no selection (say why); cannot tell for a test: run it. One the fix broke is fixed by the golden rule. The test now enters the e2e plan: an `e2e: <the bug>` row in section (f) of `loc/TEST-PLAN.md` (a part with a test file: extend that file), so later plans touching this code check it.

When the right fix is larger than one change (a design flaw, several modules): fix nothing, and write a `deferred` file for `loc-planning` with the cause, the reproduction, the failing test's full text and the fix you propose, then remove the test from the tree. A choice only the user seems able to make: `pre_user.py` first (core rule 3; `--store` the note): agreed, its `line` goes into your report. A decision whose facts changed: `pre_user.py changed-fact`, its `question` file at once, and `Status: waiting: <it>`. The fix changes what a document says: **The documents**, once its tests pass. An unfixed bug's test never enters `loc/TEST-PLAN.md`: it comes back with the fix.

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/next_number.py --type deferred --slug "<bug>" --title "<bug>" --source "loc-debug" --by loc-debug --what "<cause, reproduction, test, fix>" --why "larger than one change" --when "next planning"
```

No cause after round 6: a record, `loc/tmp/failure.json`, with every key the first command prints, `quick_item`, `ruled_out` and `test_text` too. No test possible: `test` is the reproduction command, `test_text` its steps.

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/failure_signature.py --keys
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/leftover.py --source "loc-debug: <bug, few words>" --part errors --record loc/tmp/failure.json
```

`"known": true`: the file it names already has this failure. `problems`: complete the record. The `architect`'s report lost for good (`failed_round`, core rule 6a): the same `leftover.py` line, its `summary` in `evidence`, never a fix without a shown cause.

Run each command on its own, exactly as written: no `cd`, variables, `;` or `&&`, so the plugin's permissions cover it.

## The documents

Only when `loc/PRD.md` or `CLAUDE.md` must change; the note `loc/tmp/debug-<bug>.md` holds the user's report word for word.

1. `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/frame_draft.py start --key debug-<bug>`; edit the copies; `check`, each basis `user: "<their words>"`. No such words: `pre_user.py`, never a guess. An answered changed decision: `--key <its question's NNN>`, that number as the basis.
2. The `architect`, then the `judge` agent, `Mode: entries`, with the copies, `changes.md` and the note; after each, `reviewed --by`; an edit starts both again (golden rule).
3. `apply --key debug-<bug>`; its `summary` goes into the report. `ok: false`: do what `recover` or `problems` says.

## 5. Record

- A command that failed and another way that worked goes to `loc/PATTERNS.md` (rule 10).
- When the code changed: `Skill(skill: "masterskills:loc-journal", args: "<the bug, its cause, the fix and the test>")`.
- Remove the note, the temporary logging and the probes; `git status --short` shows only the fix and the test.

## 6. Report

First line: `Status: done`, or `Status: waiting: <the question>`. Then, briefly: the reproduction, the cause with `file:line`, the fix, the test that now passes and the other tests run and their result; or what was ruled out; and the file written.
