---
name: loc-qa
description: Use when the user asks for a QA verdict on a plan or a change ("loc-qa", "loc-qa 018", "is plan 018 tested enough?"), and once at a plan's end, after its review (loc-orchestrate). Writes the e2e tests of what the plan changed, checks that they catch what the review found, fixes tests or code by the golden rule, runs once, without fixes, only the tests the change can break, and ends with APPROVED or NOT APPROVED.
argument-hint: "[plan <NNN> | <NNN>] [model]"
context: fork
agent: masterskills:qa
---

# loc-qa

Does a test prove each acceptance criterion and each change, did any get weaker, do those the change can break pass? In a plan run it comes after the review (`${CLAUDE_PLUGIN_ROOT}/skills/loc-orchestrate/references/qa.md`), and the review's findings are fixed here.

Run each command on its own, exactly as written: no `cd`, variables, `;` or `&&`.

## 1. Scope

`$ARGUMENTS`:

- **`plan <NNN>` or `<NNN>`**: the plan in `loc/inbox/` or `loc/inbox/done/`, its state `loc/state/<NNN>.json`, its copy of the tests `loc/state/<NNN>/baseline/`.
- **Nothing**: the plan whose state file has `phase: qa`; if none, the uncommitted changes, without plan checks; what is left goes into your report, not a file.
- **`model`** anywhere: also run the model-behaviour layer (step 5).

Changed files, from the plan's first snapshot (`milestones[0].start`) or, without a plan, from `HEAD`:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/review_diff.py --from <start or HEAD> --out loc/state/<NNN>/qa.diff
```

Without a plan, `--out loc/state/qa.diff`.

Read `loc/TEST-PLAN.md` and the project's `CLAUDE.md` (`Commands`). No TEST-PLAN: the test command from `Commands` is the only layer, a gate.

**No test suite yet** (no test file or no test command in `Commands`): set it up first: the framework (by default the language's built-in runner: `node --test`, `python -m unittest`), the test directory, the test command in `Commands`, sections (a) and (e) of `loc/TEST-PLAN.md` (missing: copy `${CLAUDE_PLUGIN_ROOT}/templates/loc/TEST-PLAN.md`).

## 2. Tests of the change

The tests prove the behaviour, not the review's bugs: **do not open `loc/state/<NNN>/findings.json` before step 3**.

For every line `- AC-NN: …` of the plan's `## Acceptance criteria`, `(added in run)` ones included, and every behaviour the diff changes that no criterion names:

1. A test of the project's that proves it → keep it, with its name.
2. None → an e2e test of what the plan changed: expected values from the criterion and `loc/PRD.md`, never copied from the code, whole values matched, following TEST-PLAN (e). A part already has a test file: extend it, never a second one (`references/parts.md`). Every new test enters the e2e plan of `loc/TEST-PLAN.md`.
3. A criterion no test can check (a look, a feel, a real device) → `for a person`: `leftover.py --part look` (step 7), with the steps and what to look at.

Something new in the product: extend section (b) of `loc/TEST-PLAN.md`.

## 3. The tests against the findings

Run the tests of step 2, each once. **From here on a test that passed is never run again**, also after a fix, unless the test itself changed. Every test is a normal e2e test: none has to fail first, none runs on code broken on purpose or older code. Then, when `loc/state/<NNN>/findings.json` is there, follow `references/findings.md`. None stays `open`.

## 4. Fix by the golden rule

Each round runs, by name, only the tests that have not passed. A failure that is a finding's: fix the code, no second verdict. Any other goes to the `judge` agent, with the test, its output, the plan path, `loc/PRD.md` and `CLAUDE.md`: `fix` → fix the test when the test is wrong, the code when the code is; `enough` or `question` → step 7 with the judge's words, unfixed. Rounds 1–3 alone; from round 4, before fixing, the `architect` agent in Triage mode with the failures left, the plan path and the rounds so far: it says how to fix each. No round 7: each failure left goes to step 7, its criterion `not met`, its finding `left`.

A finding whose test passes now: status `tested`. Never move an expected value toward the code to make a test pass.

## 5. Only the tests the change can break, once

**Never the whole set**, also when TEST-PLAN says "full", unless the change reaches every test (say why). From the files changed since the plan's start, your fixes included, choose **single tests, by name, never a whole file**: those that check behaviour the change touches (grep; parts map rows, `e2e:` too), and `ui_check.py` on changed pages. Cannot tell: leave it out. Leave out each that passed in steps 3–4.

Run them once, by layer (TEST-PLAN (a)), **fixing nothing**; a command without selection runs when one of its tests is chosen:

- **gate** layer: PASS or FAIL. Its command or script is missing (check, also when no test is chosen), cannot start or runs zero tests: **SKIPPED** with the reason. Else, no test chosen: **INFO** "not touched".
- **report** layer: **INFO**.
- **CI only**: do not run; **INFO** "CI only".
- **Model behaviour**: only with `model`; otherwise **SKIPPED** "not requested". Compare it with the last line of `loc/state/qa-history.log`, append one: `<date> <plan or -> <layer> <result summary>`. Result: **INFO**.

Every failure goes to the `judge`, which rates it and drops none, then to step 7 with its rating.

Then measure the suite (`--tests`: its paths):

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/suite_size.py --record <NNN or -> [--tests <paths>]
```

`due: true` → row **INFO** `suite review due` with its `reason`, also in the report.

## 6. Checks of the tests

**Against the copy**, with a plan and a copy:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/test_baseline.py --plan <NNN> --compare
```

For each `changed` or `removed` file, compare it with `loc/state/<NNN>/baseline/files/<path>`: a removed or loosened assertion, a new skip or expected-failure marker, or a deleted test is **FAIL** unless the plan's `## Resolution` or a deviation gives the reason. No copy: **INFO** "no baseline".

**Tests run the real code**: `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/test_copies.py` lists test functions that copy a function of the code. A copy in a test this plan wrote or changed: rewrite it to import the real code (a script inside a page: read the page, run its `<script>` text, e.g. Node `vm.runInContext`). A deliberate mock or untouched copy → **INFO**.

**Project `qa-*` skills**: each `.claude/skills/qa-*/SKILL.md` whose `qa-paths:` globs match a changed file → `Skill(skill: "<name>")` with them; its report decides **PASS** or **FAIL**. Nothing matches → **INFO** "no matching changes"; no `qa-paths:` → **INFO** "available, not run", plus once: "add `qa-paths:` to its header". A check that a parts map test already makes → **OVERLAP**, with the skill's `file:line` and the test (`CLAUDE.md` `## Tests`), fixed by removing the check from the skill, never the test.

## 7. What is left

With a plan, each point goes to its file; never pick the file yourself:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/leftover.py --plan <plan path> --part errors --text "<test> — <failure line>; judge: <its word and reason>"
```

`--part look` for what a person must see, `--part questions` for a `question` with the judge's recommended text. A failure an open `loc/inbox/*-U-user-*.md` already lists (the same test): add `--file <that file>`, so it stays in one file.

Then `loc/PATTERNS.md`: each command that failed and worked another way, each lesson worth remembering, `✅` and `❌` with **When to use**; correct an entry proved wrong. No limit on entries.

## 8. Verdict and report

**APPROVED** only when nothing went to `--part errors` and no gate layer is SKIPPED. OVERLAP does not block it.

Return: the verdict; your rounds; each criterion `met`, `not met` or `for a person`; each FAIL, SKIPPED and OVERLAP with its reason; tests written; the tests run in step 5, how many test files were left out; the findings by outcome (`3 tested, 1 untested, 1 false`); the file `leftover.py` named. The caller records the `qa` gate; do not edit the state file.
