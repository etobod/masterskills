# The review: find, check, merge

Your prompt gives the scopes, each with its diff file, changed files and requirements, and the level. Several scopes make one list and file.

## 2. Review, in parallel

Only for a scope with a diff; `diff: none` has its own step, 3 to 5.

Start them in the same step, each once per round, never a relaunch. A lost agent report is asked for again (core rule 6a); `failed_round`: go on, §7 records it as missing coverage. `Resume:` given: only what its `## Missing coverage` lists; the results go into that file.

- **`rubber-duck` agent.** What was asked: the requirements (path or text). What was produced: the diff file and the changed files. Add: "Check the `Invariants` and `Limits` of `CLAUDE.md` and the `❌` entries of `loc/PATTERNS.md`."
- **`Skill(skill: "code-review", args: "<changed files> <level> — also flag new code the project, its standard library, platform or dependencies already provide; in a test file, at any level, a test that cannot fail on wrong code: it compares with values copied from the source instead of taken from it, matches part of a value where the whole is meant, compares numbers as text, or re-implements a helper the code exports; do not run the test suite, it runs elsewhere: to confirm a finding, at most one short test, in the foreground, waiting for its result")`**: always the explicit files and level.
- **Design review**, only when `CLAUDE.md` has a filled `## Frontend` and a changed file is part of what the user sees: the `design-critic` agent in `full` mode (`${CLAUDE_PLUGIN_ROOT}/skills/loc-orchestrate/references/design.md`), plus the `Design plugin` review command there, read-only.

Meanwhile check yourself: every `Invariants` entry of `CLAUDE.md` the changed files touch, and every `❌` entry of `loc/PATTERNS.md` whose **When to use** matches them.

## 3. Walkthroughs

1. The `researcher` agent, `Mode: walkthroughs`, with the requirements (paths), never the session history. Save its report as `loc/review/<date>-<input or product>-walkthroughs.md`, never over an earlier one.
2. The `rubber-duck` agent. What was asked: the requirements. What was produced: that stories file, `Mode: walkthroughs`. Add: "Do the stories hang together: does each step follow from the code or the requirements, does one contradict another or a requirement, where does one reach `not found` or an unwanted end?"
3. Its findings: source `[walkthrough]`; `## Scope` names the stories file.

## 4. Patterns

Only when a `Scope:` line is `Patterns`.

1. Check every entry as `${CLAUDE_PLUGIN_ROOT}/skills/loc-init/references/patterns.md` says; the drafts go into `loc/tmp/pattern-drafts.md`.
2. The `judge` agent, `Mode: entries`, with that file, `loc/PATTERNS.md`, `loc/PRD.md` and `CLAUDE.md`, by path. The rest is dropped.
3. Write the allowed ones as that file says, and delete the drafts. No finding, no line in the `review` file: only your report has them.

## 5. Run all tests

Only when a `Scope:` line is `Run all tests`, after steps 2 to 4 have reported.

Run every layer of TEST-PLAN (a) once, whole, one after another, fixing nothing; not `CI only` or model behaviour. **Long commands** of `${CLAUDE_PLUGIN_ROOT}/skills/loc-orchestrate/references/run.md` holds; §6 waits for every result. No TEST-PLAN: the test command of `Commands`. Per layer: PASS, FAIL, or SKIPPED (no command, cannot start, zero tests, time limit). Each failing test: `{"test", "raw_file"}` in `loc/tmp/failure.json`, `raw_file` its unchanged output kept in `loc/review/`, then `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/failure_signature.py --record loc/tmp/failure.json`. `known_in` names a file: no finding, the report cites it. Otherwise a finding, source `[tests]`, with its failure line, `signature` and output file: a fact, never `rejected`.

## 6. Merge

One list: duplicates merged, each finding with `file:line`, category (**Blocking**, **Non-blocking**, **Suggestion**, **Unrealistic** (`unrealistic`); code-review `high`, `medium`, `low`; definitions and the "who produces this?" test in `${CLAUDE_PLUGIN_ROOT}/skills/loc-orchestrate/references/gates.md`), the fix, and its source (`[rubber-duck]`, `[code-review]`, `[design]`, `[invariant]`, `[tests]`, `[walkthrough]`). Check each against the code and give it a verdict (`gates.md`, "Verdicts"): a `rejected` one keeps one line why, a `needs_validation` one is unconfirmed; both go to the judge. **"No findings" is a correct result**; do not invent any.

Then the `judge` agent, at once: every finding (`file:line`, category, verdict), the requirements in place of a plan, `loc/PRD.md` and `CLAUDE.md`. Each finding's line ends with its verdict, `Judge: fix — <reason>` or `Judge: enough — <reason> [<PRD point>]`; never overrule one.

## 7. Report to inbox

With findings: create the file and fill `## Scope` (range, files, requirements) and `## Findings`, one line per finding in the merged format, the category first:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/next_number.py --type review --slug "<scope>" --title "<what was reviewed>" --source "<range or plan>" --by loc-review
```

Fix nothing. The file has no `U`: `loc-planning` plans each `fix` from those verdicts, with no second `judge`; a `question` verdict or an architect escalation goes through `pre_user.py` (core rule 3; a note in `loc/tmp/`): agreed, its `line` ends the finding; else a `question` file. A decision whose facts changed: `pre_user.py changed-fact` and its `question` file at once. With no findings, or only `rejected` or Unrealistic ones judged `enough`, create no file.

**Missing coverage.** A report lost for good makes the review incomplete, never clean: write the file also with no findings, with `**Status:** incomplete`. `## Missing coverage` gets one entry per lost report: the agent; the test, directory or batch not checked; what was covered; the attempts and last error (the script's `summary`); the findings saved without verdicts, when the `judge` was lost; `Next action:` only the missing part. A resumed run removes what it filled; nothing left: `open` again, or `closed <date>` with nothing to plan.

## 8. Report

First, a command that failed and worked another way goes to `loc/PATTERNS.md` (rule 10).

First line `Status: done`, or `Status: incomplete` with what is missing (§7), then: scope and level; findings by severity, each with `file:line` and the judge's verdict (or "no findings"); the Unrealistic and `rejected`, one line each; the `review` file, if one was created; the report of `patterns.md` and each test layer's result, if run.
