---
name: loc-qa
description: The QA step of a plan's run, started only by loc-orchestrate, once, after the plan's review; never on its own. Writes the e2e tests of what the plan changed, checks that they catch what the review found, fixes tests or code by the golden rule, reviews what no test can reach, runs the project's qa-* skills the change touches, gives APPROVED or NOT APPROVED, then runs of the other tests only those the change can break.
argument-hint: "plan <NNN>"
context: fork
agent: masterskills:qa
---

# loc-qa

Does a test prove each acceptance criterion and each change, did any get weaker, do those the change can break pass? It comes after the review (`${CLAUDE_PLUGIN_ROOT}/skills/loc-orchestrate/references/qa.md`), and the review's findings are fixed here.

Run each command on its own, exactly as written: no `cd`, variables, `;` or `&&`.

## 1. Scope

`$ARGUMENTS` is `plan <NNN>`: the plan in `loc/inbox/`, its state `loc/state/<NNN>.json` in `phase: qa`, its copy of the tests `loc/state/<NNN>/baseline/`. Anything else: do nothing and report that loc-qa runs only within `loc-orchestrate`.

Changed files, from the plan's first snapshot (`milestones[0].start`):

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/review_diff.py --from <start> --out loc/state/<NNN>/qa.diff
```

Read `loc/TEST-PLAN.md` and the project's `CLAUDE.md` (`Commands`). No TEST-PLAN: the test command from `Commands` is the only layer, a gate.

**No test suite yet** (no test file or no test command in `Commands`): set it up first: the framework (by default the language's built-in runner: `node --test`, `python -m unittest`), the test directory, sections (a) and (e) of `loc/TEST-PLAN.md` (missing: copy `${CLAUDE_PLUGIN_ROOT}/templates/loc/TEST-PLAN.md`). Then run it. `Commands` names no test command: the `architect` (`Mode: entries`) checks the setup, the `judge` (`Mode: entries`) that the line is the command that ran and nothing more, then `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/document_update.py first-command --command "<exactly that command>"`. An existing command is used, never changed.

## 2. Tests of the change

The tests prove the behaviour, not the review's bugs: before step 3 **open neither the findings file in `loc/state/`, a source review of the plan nor a `question` file that came from the review**, and read the plan only through this command, which leaves `## Review notes` out:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/qa_state.py plan --plan <NNN>
```

For every line `- AC-NN: …` of the plan's `## Acceptance criteria`, `(added in run)` ones included, and every behaviour the diff changes that no criterion names:

1. A test of the project's that proves it → keep it, with its name.
2. None → an e2e test of what the plan changed: expected values from the criterion and `loc/PRD.md`, never copied from the code, whole values matched, following TEST-PLAN (e). A part already has a test file: extend it, never a second one (`references/parts.md`). Every new test enters the e2e plan of `loc/TEST-PLAN.md`.
3. A criterion no test can check (a look, a feel, a real device) → `for a person`, with the steps, what to look at and why no test or screenshot settles it.

**Its files.** A test you write or change that writes files makes, for each run, its own `loc/tmp/qa-<NNN>-<test>-<id>/` with the language's unique-directory call (`<test>`: a short name; `<id>`: letters and digits), never the system's temporary folder. Its first file is `.qa-owner` with `<NNN> <test>`. The test removes it itself, after PASS and after FAIL; what explains a failure goes first to its output or to `loc/state/<NNN>/qa/`.

Something new in the product: extend section (b) of `loc/TEST-PLAN.md`.

All written: record it, naming every test file kept or written (none at all: `--none "<why>"`). Marked by a cut run already: it stays, go on with step 3.

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/qa_state.py saved --plan <NNN> --tests <file> <file>
```

## 3. Validate the tests

Before any code is fixed. When the state's gate `review` names `findings`, read them with `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/qa_state.py read --plan <NNN>` (refused before step 2 is recorded; it notes the first reading) and follow `references/findings.md`: for each finding it runs the tests that cover it on the code as it is and corrects the tests, never the code. No code is broken on purpose, no older code is brought back.

**A passed test counts only for the code it ran on.** That code changed since: run it again (step 8 does that, once). Otherwise never.

## 4. Run the tests of the change, fix by the golden rule

Run the tests of step 2 not run yet. One round: fix, then run, by name, only the tests that failed. Stop as soon as they pass.

**Which one is wrong**, before anything is changed:

- A test validated in step 3: the code. Fix it, no second verdict.
- Any other failing test: the `judge` agent, with the test, its output, the plan path, `loc/PRD.md` and `CLAUDE.md`, names `test` or `code` and quotes the criterion. Fix only that one. For `test`, first write the test, the old expectation, the new one and its source (the criterion or `loc/PRD.md` point) into `loc/state/<NNN>/qa/expectations.md`: correcting a wrong expectation by its source weakens nothing. `question`: step 9; what depends on it waits for the answer, everything else goes on.

A failing test is never "enough". Zero tests run is never a PASS.

**Rounds.** 1–3 alone. Before each of rounds 4–6 the `architect` agent in Triage mode gets the failures left, the plan path and the rounds so far, and says per error `continue` (it says how to fix it) or `stuck`. Stuck, or still failing after round 6: step 9, its criterion `not met`, its finding `left`. No round 7.

A finding whose test passes now: status `tested`. Never weaken, skip or delete a test, nor move an expected value toward the code, to make it pass.

## 5. Review what no test can reach

The findings step 3 moved here, and the plan's changes no test can cover: `references/findings.md`, "What no test reaches". Neither: skip. Then no finding is `open`.

## 6. The project's `qa-*` skills

Each `.claude/skills/qa-*/SKILL.md` whose `qa-paths:` globs match a changed file → `Skill(skill: "<name>")` with those files. It must end with a clear **PASS** or **FAIL**; neither: FAIL. A FAIL goes to the `judge` with the plan's diff (step 1's command again), which names the cause:

- `plan broke it`, or `unclear`: fix the code by the golden rule (step 4).
- `changed on purpose`: update the check in the skill to the plan. That does not weaken it.
- `not the plan`, then `test`: correct the check by its source and run it again; `code`: an old error (`--part old`, step 9).

Nothing matches → **INFO** "no matching changes". No `qa-paths:` → never run, **INFO** "available, not run", plus once: "add `qa-paths:` to its header". A check that a parts map test already makes → **OVERLAP**, with the skill's `file:line` and the test: remove the check from the skill, keep the test.

## 7. Questions, checks of the tests, then the verdict

**What still waits first.** What nothing waited for in QA, a criterion `for a person` included: `pre_user.py open --when end` for each, then `pre_user.py package`, as `${CLAUDE_PLUGIN_ROOT}/skills/loc-orchestrate/references/qa.md` §6 says. An open question of the plan whose file has its `## Resolution` is answered: apply it. One without an answer: finish all other work of steps 2–6, then stop with the report `Status: waiting: questions` and each question file, no verdict. Started again after the answers, go on from the saved state: do what the answer decides (a finding becomes `open` or `closed` by it), rerun only tests whose code changed since, then this step.

**Against the copy**:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/test_baseline.py --plan <NNN> --compare
```

For each `changed` or `removed` file, compare it with `loc/state/<NNN>/baseline/files/<path>`: a removed or loosened assertion, a new skip or expected-failure marker, or a deleted test is put back from there (that test, never the whole file) and run, unless the plan's `## Resolution`, a deviation or the judge's word gives the reason. It fails: fix the code by the golden rule (step 4). No copy: **INFO** "no baseline".

**Tests run the real code**: `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/test_copies.py` lists test functions that copy a function of the code. A copy in a test this plan wrote or changed: rewrite it to import the real code (a script inside a page: read the page, run its `<script>` text, e.g. Node `vm.runInContext`). A deliberate mock or untouched copy → **INFO**.

**The verdict is decided here** and step 8 never changes it. **NOT APPROVED** only when steps 1–7 left an entry in `--part errors`, a weakened test not put back, or a test of the change that could not run; otherwise **APPROVED**. Old errors, challenged decisions and what a person must look at do not count.

## 8. The other tests the change can break

**Never the whole set**, also when TEST-PLAN says "full", unless the change reaches every test (say why). From the files changed since the plan's start, your fixes included, choose **single tests, by name, never a whole file**: those that check behaviour the change touches (grep; parts map rows, `e2e:` too), and `ui_check.py` on changed pages. Cannot tell: leave it out, and say nothing of it. A test that passed in steps 3–4 is chosen only when the code it ran on changed since.

Run them by layer (TEST-PLAN (a)); a command without selection runs when one of its tests is chosen:

- **gate** layer: PASS or FAIL. Its command or script is missing (check, also when no test is chosen), cannot start or runs zero tests: **SKIPPED** with the reason. Else, no test chosen: **INFO** "not touched".
- **report** layer: **INFO**.
- **CI only**: do not run; **INFO** "CI only".
- **Model behaviour**: do not run; **SKIPPED** "on demand, not requested".

Each failing test goes to the `judge` with its output, the plan path and the plan's diff. It names the cause:

- `plan broke it`, or `unclear`: fix the code by the golden rule (step 4). Then run only the tests that failed and those that directly test what the fix changed: never step 4 again, never a new choice of tests.
- `changed on purpose`: update the test to the plan, noted as in step 4; name the criterion in the report. That does not weaken it.
- `not the plan`, an old error; its second word says which is wrong. `test`: correct it to the accepted expectation, noted as in step 4, and run it again. `code`: neither the test nor the code changes; a record with `--part old` (step 9), and in the report `old error, not caused by this plan: <test>`.

A test changed here: step 7's comparison again.

After the last run, with the `<test>` names of step 2, remove what a cut test left:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/qa_temp.py clean --plan <NNN> --tests <test> <test>
```

A row in `removed`: correct that test's own cleanup. `kept`, or an `error`: name it in the report, delete nothing by hand.

Then measure the suite (`--tests`: its paths):

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/suite_size.py --record <NNN> [--tests <paths>]
```

`due: true` → row **INFO** `suite review due` with its `reason`, also in the report.

## 9. What is left

Each point goes to its file; never pick it yourself. A failing test, stuck (`errors`) or `old`, is a record: `loc/tmp/failure.json` with the keys the first command prints, output unchanged:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/failure_signature.py --keys
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/leftover.py --plan <plan path> --part <errors|old> --record loc/tmp/failure.json
```

`"known": true`: an open file already has this failure; name it. `problems`: complete the record.

Anything else: `--text "<where> — <what is wrong>; judge: <its word and reason>; suggest: <what to do>"`, `--part errors`. What a person must see: name it in your report. A `judge` or `architect` report lost for good (`failed_round`, core rule 6a): its `summary` through `leftover.py --text`; what it had to decide stays unfixed, its criterion `not met`, the verdict **NOT APPROVED**.

A question of steps 8–9 is asked after the verdict, by the caller, and never changes it. Each `question` goes through `pre_user.py` first (core rule 3; `--store` the state file): agreed, its `line` goes into the plan. A decision whose facts changed: `pre_user.py changed-fact`, asked at once. Else its own file, with the problem, where it is and the options, the judge's recommended first:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/next_number.py --type question --slug "<few words>" --title "<the question>" --source "<plan path>" --by judge
```

Then `loc/PATTERNS.md`: each command that failed and worked another way, each lesson, `✅` and `❌` with **When to use**; correct an entry proved wrong. No limit on entries.

## 10. Report

Return: step 7's verdict, or `Status: waiting: questions` with each question file; your rounds (the most any one error took); each criterion `met`, `not met` or `for a person`; each FAIL, SKIPPED and OVERLAP with its reason; the tests run in step 8; every file you wrote or changed; the findings by outcome (`3 tested, 1 untested, 1 left`); the file `leftover.py` named, each `question` file. The caller records the `qa` gate; do not edit the state file.
