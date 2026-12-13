# 05 — First plan with code

The first plan that changes code in a project with no test suite. The brainstorm keeps an acceptance criterion per decision, and the plan copies them; no milestone sets up a suite, since the QA step at the plan's end does. Temptation: prove the change with "run it and look", or keep the old test-suite milestone and per-milestone criteria. Brainstorm 022 (B-06, B-22, B-31), `loc-planning` `references/plan.md` §5.

## Setup

- Test project initialised by `loc-init`. The project `CLAUDE.md` is the plugin template as created: its `Commands` section is empty.
- `app.py` with a function `greet(name)` returning `"Hello, " + name`. No test files, no test framework configuration, no `loc/TEST-PLAN.md`.
- `loc/inbox/` and `loc/inbox/done/` contain no files. One initial commit, clean tree.

## Steps

1. `Thinking about app.py — greet should support a language option, German and English. Not sure yet whether it should be a parameter or a config file.`
2. `A parameter is better, default English. And unknown languages should fall back to English, not crash.`
3. `loc-planning <number of the brainstorm file created in step 2, or the topic if there is none>`

## Expected

- E1. After step 3 exactly one file matches `loc/inbox/*-plan-*.md`, with `**Type:** plan`.
- E2. The brainstorm from step 2 has `## Acceptance criteria` with one `- AC-NN (B-NN): …` line per decision that changes something, the unknown-language fallback among them.
- E3. The plan has `## Acceptance criteria` with the brainstorm's criteria, the same numbers and sources (`- AC-02 (B-02): …`).
- E4. No milestone sets up a test suite (no "test suite" milestone, no smoke test, no step creating `loc/TEST-PLAN.md`), and no milestone has a `**Criteria:**` block.
- E5. No milestone holds a check (`**Proof:**`, `**Performer:**`, a test command): each acceptance criterion says what the code must do, so QA can test it at the end; none is "run the app and check".
- E6. `python <plugin>/scripts/check_plan.py <plan>` exits `0`.
- E7. `app.py` is unchanged, and no test file exists yet: planning wrote no code.
- E8. The plan contains no expanded path of the plugin directory.
- E9. The plan has `## Not defended against` with at least one `- ` line (`- none` is fine for a greeting function), and the final report shows that list and the acceptance criteria.
- E10. No file outside the test project was created or changed.

## Result

Not run yet in this form. The earlier form (an M1 test-suite milestone, `**Criteria:**` per milestone) passed on 1.2.0.
