# The QA step

The whole end of a plan is this one step, run by you, the `orchestrator`: the tests of the acceptance criteria, the whole suite, the review, the fixes and the check of each criterion. Nothing before it reviews the plan's code, and nothing after it changes code. Gate `qa`, `phase: qa`; at most 3 rounds of steps 2–6.

## 1. Scope

The plan, its `## Acceptance criteria` and the diff from the first milestone:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/review_diff.py --from <milestones[0].start> --out loc/review/<NNN>.diff
```

`empty: true` (only `loc/` changed): no review; the gate gets `rounds: 0, passed: true` once every criterion is met (step 7).

## 2–3. Tests and scripts

`Skill(skill: "masterskills:loc-qa", args: "plan <NNN>")`. The `qa` agent writes a test for each acceptance criterion, expected values from the criterion and `loc/PRD.md`, never copied from the code; runs the whole suite once, the baseline comparison, the test-copies check and the project's matching `qa-*` skills; and returns a row per criterion. It changes tests and `loc/TEST-PLAN.md` only (one test file per part of its parts map); a project with no test suite gets one set up by it. A criterion test that fails is a Blocking finding of this round, `[qa]`; a `qa-*` check that repeats a mapped test (`CLAUDE.md` `## Tests`) is a Non-blocking one, fixed by removing the check from the skill, never the test.

## 4. Review, in parallel

Start them in the same step, each once per round; a lost report is asked for again (core rule 6a).

- **`rubber-duck` agent.** What was asked: the plan path. What was produced: the diff file and the changed files, tests included. Add: "Check the `Invariants` and `Limits` of `CLAUDE.md` and the `❌` entries of `loc/PATTERNS.md`."
- **`Skill(skill: "code-review", args: "<changed files> medium — also flag new code the project, its standard library, platform or dependencies already provide; in a test file, a test that cannot fail on wrong code: it compares with values copied from the source instead of taken from it, matches part of a value where the whole is meant, compares numbers as text, or re-implements a helper the code exports; do not run the test suite, it runs elsewhere")`**: always the explicit files and level, **never `ultra`** (it leaves the machine).
- **Design review**, when the plan changes what the user sees (`## Frontend` filled in `CLAUDE.md`): first the `ui_check.py` checks and screenshots, then the `design-critic` agent in `full` mode (`references/design.md`, "End of the plan").

Rounds 2 and 3 review only the fixes (`references/gates.md`).

## 5. The judge

Give every finding a category and a verdict (`references/gates.md`). The `judge` agent gets the Blocking and Non-blocking findings not `rejected`, the plan path (its acceptance criteria), `loc/PRD.md` and `CLAUDE.md`. Per finding: `fix`, `enough`, `challenges D-NN`, or `fix` with a new criterion: a real defect that breaks no criterion. Add that criterion to the plan's `## Acceptance criteria` as `- AC-NN (added in run): <text>`; the next round tests it. A `question` verdict (no document says what is correct): a `question` file with the judge's recommended text for `loc/PRD.md` or `CLAUDE.md`, added to `questions`, then stop with `waiting: questions`; after the answer, add the text, then the criterion, and run the round again. That round counts toward the 3.

## 6. Fix

Fix the code behind each `fix`; a criterion test that is itself wrong goes back to `loc-qa` in the next round, never edited by you. An `enough` Non-blocking finding of a few lines in a file this run changed is fixed in the same round too, with no review note and no `deferred` file. Other `enough` findings, Suggestions and Unrealistic ones become review notes, gate `qa` (`references/gates.md`). Then the next round: the whole suite runs again in its step 2–3.

## 7. Each criterion, met or not

The gate **passes** when a round leaves nothing to fix and every acceptance criterion is met: by its passing test, or, for one no test can check, by reviewers who found nothing against it. One criterion not met is NOT APPROVED. Append to the QA file (`loc/state/<NNN>/qa.md`) one row per criterion (`AC-03 | met | tests/test_export.py::test_empty`) and the review rounds.

## 8. Stuck

After a third round that still leaves something to fix, change no more code: write the `## qa` section of the plan run's `stuck` file and record its path in the gate's `stuck`; the architect's Triage follows at once (`references/stuck.md`). A `retry` gives rounds 4–6, once.

When QA reported `suite review due`, then `Skill(skill: "masterskills:loc-review", args: "tests")`: its review file is planned like any other.
