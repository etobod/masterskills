---
name: loc-qa
description: Use when the user asks for a QA verdict on a plan or a change ("loc-qa", "loc-qa 018", "is plan 018 tested enough?"), and in the QA step at a plan's end (loc-orchestrate). Writes the tests of the plan's acceptance criteria, runs the full test suite once, compares the tests with the plan's baseline copy, runs the project's matching qa-* skills and ends with APPROVED or NOT APPROVED. Changes tests and loc/TEST-PLAN.md only.
argument-hint: "[plan <NNN> | <NNN>] [model]"
context: fork
agent: masterskills:qa
---

# loc-qa

A quality verdict for a plan: does a test prove each acceptance criterion, did any test get weaker, does the whole suite pass? In a plan run this is steps 2–3 of the QA step (`${CLAUDE_PLUGIN_ROOT}/skills/loc-orchestrate/references/qa.md`); the orchestrator reviews, judges and fixes the code. **Change test files and `loc/TEST-PLAN.md` only**: never production code.

Run each command on its own, exactly as written: no `cd`, variables, `;` or `&&`, so the plugin's permissions cover it.

## 1. Scope

`$ARGUMENTS`:

- **`plan <NNN>` or `<NNN>`**: the plan in `loc/inbox/` or `loc/inbox/done/`, its state `loc/state/<NNN>.json`, its copy of the tests `loc/state/<NNN>/baseline/`. The QA file is `loc/state/<NNN>/qa.md`.
- **Nothing**: the plan whose state file has `phase: qa`; if none, the uncommitted changes, without plan checks; the QA file is `loc/state/qa-<YYYY-MM-DD>.md`.
- **`model`** anywhere: also run the model-behaviour layer (step 2).

Changed files, from the plan's first snapshot (`milestones[0].start`) or, without a plan, from `HEAD`:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/review_diff.py --from <start or HEAD> --out loc/state/<NNN>/qa.diff
```

Without a plan, `--out loc/state/qa.diff`.

Read `loc/TEST-PLAN.md` and the project's `CLAUDE.md` (`Commands`). No TEST-PLAN: the test command from `Commands` is the only layer, a gate.

**No test suite yet** (no test file, `Fast tests: none yet` or no test command in `Commands`): set it up first, in the plan's first QA step: the framework (the language's built-in runner when nothing is obvious: `node --test`, `python -m unittest`), the test directory, the test command and `Fast tests:` line in `CLAUDE.md` `Commands` (the one edit outside tests you make), and sections (a) and (e) of `loc/TEST-PLAN.md` (copied from `${CLAUDE_PLUGIN_ROOT}/templates/loc/TEST-PLAN.md` when missing) filled in.

## 2. Full suite, once

Each layer of TEST-PLAN section (a), in order:

- **gate** layer: run its command once. PASS or FAIL from the output. Missing command, a command that cannot start, or zero tests run: **SKIPPED** with the reason.
- **report** layer: run it; the result is **INFO**.
- **CI only**: do not run; **INFO** "CI only".
- **Model behaviour**: only with `model`; otherwise **SKIPPED** "not requested". When run, compare with the last line of `loc/state/qa-history.log` and append one line: `<date> <plan or -> <layer> <result summary>`. Its result is **INFO**.

Then measure the suite (`--tests` with the test paths `loc/TEST-PLAN.md` or `## Commands` of `CLAUDE.md` names, if any, as `loc-review` takes them):

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/suite_size.py --record <NNN or -> [--tests <paths>]
```

`due: true` → row **INFO** `suite review due` with its `reason`, and say it in the report.

## 3. Tests against the copy

With a plan and a copy:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/test_baseline.py --plan <NNN> --compare
```

For each `changed` or `removed` file, compare it with `loc/state/<NNN>/baseline/files/<path>`. A removed or loosened assertion, a new skip or expected-failure marker, or a deleted test is **FAIL** unless a deviation in the state file or the plan's `## Resolution` gives the reason. Added tests are fine. No copy: **INFO** "no baseline".

## 4. Acceptance criteria have tests

For every line `- AC-NN: …` of the plan's `## Acceptance criteria`, `(added in run)` ones included:

1. A test that proves it exists (a test you wrote in an earlier round, or one of the project's) and passed in step 2 → **PASS** with its name.
2. None → write it, following TEST-PLAN (e), with expected values from the criterion and `loc/PRD.md`, never copied from the code, and whole values matched, in the file the parts map gives (`references/parts.md`); run it. At most 3 rounds for all new tests together. It passes → **PASS** ("written by loc-qa"). It fails on its assertion → **FAIL**: the code does not meet the criterion; do not touch the code. Still broken after round 3 → **FAIL**.
3. A criterion no test can check (a look, a feel, a real device) → **INFO** "by review" or, with a user performer, the milestone's `**Manual check:**`, which must be a point of the checks sheet (`checks.py --list`, or rated in `loc/inbox/done/`); if none is, add it (`loc-orchestrate` step 5) and list it.

When the plan adds something new to the product, extend section (b) of `loc/TEST-PLAN.md` to match. Then the parts map and the e2e tests: `references/parts.md`. A gap in a test layer you cannot fill in this plan → a `deferred` file:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/next_number.py --type deferred --slug "<few words>" --title "<title>" --source "loc-qa <NNN>" --what "<the work, with the milestone>" --why "<reason>" --when "<when to return>" --by loc-qa
```

The three texts go in this command, never as a later edit: a file left as the template is an empty promise.

## 4a. Tests run the real code

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/test_copies.py
```

It lists functions a test file defines with the name and nearly the body of a function in the code (`fft` copied from `fourier.html`). Such a test passes whatever the code does. For each copy in a test this plan names or changed:

- Rewrite the test to run the real code: import it; for a script inside a page, read the page, take its `<script>` text and run it (Node: `readFileSync` and `vm.runInContext`, then the functions are on the context). Run it → **PASS** ("rewritten by loc-qa"). It now fails on its assertion → **FAIL**: the code does not do what the copy did.
- A deliberate mock (it replaces a dependency the test does not check) → **INFO** with the reason.
- Copies in tests this plan did not touch → **INFO**, one row.

## 5. Project `qa-*` skills

Find `.claude/skills/qa-*/SKILL.md` in the project and read each header:

- has `qa-paths:` (a list of globs) and a changed file matches one → `Skill(skill: "<name>")` with the changed files that match. Its report decides **PASS** or **FAIL**.
- has `qa-paths:`, nothing matches → **INFO** "no matching changes".
- no `qa-paths:` → **INFO** "available, not run", plus once: "add `qa-paths:` to its header to run it automatically".

A check a skill makes that a parts map test already makes → **OVERLAP**, with the skill's `file:line` and the test (`CLAUDE.md` `## Tests`).

## 6. Verdict and QA file

**APPROVED** only when there is no FAIL and no SKIPPED gate layer. SKIPPED is allowed only in optional layers (report, model behaviour, CI only). OVERLAP does not block it.

Write the QA file in English:

```
# QA — plan <NNN>

**Verdict:** APPROVED | NOT APPROVED
**Date:** <date "+%Y-%m-%d %H:%M">
**Scope:** <from>..<to>, <n> changed files

| Check | Status | Proof or reason |
|---|---|---|
| layer unit: `python -m pytest -q` | PASS | `42 passed` |
| AC-02 → `tests/test_export.py::test_empty` | FAIL | `AssertionError: …` |
| qa-docs | INFO | available, not run |
```

Then the rows for tests written by `loc-qa` (file and name) and new `deferred` files.

## 7. Report

Return: the verdict, the QA file's path, each FAIL, SKIPPED and OVERLAP with its reason, tests written, new inbox files. The caller records the `qa` gate; do not edit the state file.
