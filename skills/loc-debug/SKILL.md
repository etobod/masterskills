---
name: loc-debug
description: Use when the user reports a bug outside a plan and wants it found and fixed (e.g. "loc-debug", "this doesn't work", "fix this bug", "why does it crash"). Reproduces it with a command, pins it with a failing test, tests hypotheses cheapest first and fixes the cause, not the symptom.
argument-hint: "[what goes wrong | error text | failing command]"
---

# loc-debug

A bug is fixed when a test that failed on it passes and nothing else broke. **Never fix on a guess**: a change made before the cause is shown hides the bug, it does not remove it.

Read first: the project's `CLAUDE.md` (`Commands`, `Invariants`), `loc/TEST-PLAN.md` (which layer catches what, how tests are written) and the entries of `loc/PATTERNS.md` whose **When to use** matches.

## 1. Reproduce

Get the bug as one command whose output shows it, e.g. `python -m pytest tests/test_export.py -k empty` → `KeyError: 'date'`. Use what the user gave; run it yourself. Note the command, input and output.

No reproduction: say what you ran and saw, and ask one question for what is missing (input, environment, steps), with an example answer. Do not go on without one.

A regression (it worked before): find the change that broke it with `git bisect run <the command>` when the command is quick, or by halving the input or the path through the code.

## 2. Failing test

Write the smallest test that fails **on this bug**, in the layer `loc/TEST-PLAN.md` names for it, the way section (e) says. Run it and see it fail on an assertion about the wrong behaviour, not on an import or a typo. A bug no test can reach (a device, the look of a page): the reproduction command from step 1 is the check, and say so.

## 3. Hypotheses

List two or three possible causes. For each, a check that tells it apart from the others: a value to print, a branch to force, an input to change, a line to read. Run the cheapest check first. A hypothesis is shown when its check gives the result it predicts and the others' do not.

Temporary logging and probe scripts go to `loc/tmp/` or are marked in the code so you can find them again; step 5 removes them all.

Rounds of hypotheses go by the golden rule (rule 6): 3 alone, then 3 more with the `architect` agent in Triage mode (the rounds so far, what was ruled out). When round 6 shows no cause, stop changing code: tell the user what was ruled out, with the checks and their results, and what is left, and write the same with the reproduction and the failing test's full text through `leftover.py` (below), so the work can be taken up later; then remove the test from the tree.

## 4. Fix the cause

Change the code where the cause is, not where the symptom shows: a missing `None` check at the crash hides a caller that should never pass `None`. The smallest change that makes the test pass; keep validation, error handling and the `Invariants`. Then run the failing test (it passes) and the project's fast suite from `CLAUDE.md` `Commands` (nothing else breaks). The test now enters the e2e plan: an `e2e: <the bug>` row in section (f) of `loc/TEST-PLAN.md` (a part with a test file: extend that file), so every later whole e2e run checks the bug stays fixed.

When the right fix is larger than one change (a design flaw, several modules, a decision the user must make): fix nothing, and write a `deferred` file for `loc-planning` with the cause, the reproduction, the failing test's full text and the fix you propose, then remove the test from the tree. An unfixed bug's test never enters `loc/TEST-PLAN.md`: it comes back with the fix.

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/next_number.py --type deferred --slug "<bug>" --title "<bug>" --source "loc-debug" --by loc-debug --what "<cause, reproduction, test, fix>" --why "larger than one change" --when "next planning"
```

No cause after round 6:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/leftover.py --source "loc-debug: <bug, few words>" --part errors --text "<what was ruled out, reproduction, failing test>"
```

Run each command on its own, exactly as written: no `cd`, variables, `;` or `&&`, so the plugin's permissions cover it.

## 5. Record

- A command that failed and another way that worked goes to `loc/PATTERNS.md` (rule 10).
- When the code changed: `Skill(skill: "masterskills:loc-journal", args: "<the bug, its cause, the fix and the test>")`.
- Remove the temporary logging and probes; `git status --short` shows only the fix and the test.

## 6. Report

Briefly, in the user's language: the reproduction, the cause with `file:line`, the fix, the test that now passes and the suite result; or what was ruled out; and the file written.
