# The review: find, check, merge

Your prompt gives the scopes, each with its diff file, changed files and requirements, and the level. Several scopes merge into one list and one `review` file.

## 2. Review, in parallel

Only for a scope with a diff; `diff: none` goes to 2a or 2b.

Start them in the same step, each once per round. A lost agent report is asked for again (core rule 6a), never a relaunch.

- **`rubber-duck` agent.** What was asked: the requirements (path or text). What was produced: the diff file and the changed files. Add: "Check the `Invariants` and `Limits` of `CLAUDE.md` and the `❌` entries of `loc/PATTERNS.md`."
- **`Skill(skill: "code-review", args: "<changed files> <level> — also flag new code the project, its standard library, platform or dependencies already provide; in a test file, at any level, a test that cannot fail on wrong code: it compares with values copied from the source instead of taken from it, matches part of a value where the whole is meant, compares numbers as text, or re-implements a helper the code exports; do not run the test suite, it runs elsewhere: to confirm a finding, at most one short test, in the foreground, waiting for its result")`**: always the explicit files and level (it otherwise reuses the last one).
- **Design review**, only when the project's `CLAUDE.md` has a filled `## Frontend` and a changed file is part of what the user sees: the `design-critic` agent in `full` mode (`${CLAUDE_PLUGIN_ROOT}/skills/loc-orchestrate/references/design.md`), plus the `Design plugin` review command named there, read-only.

Meanwhile check yourself: every `Invariants` entry of the project's `CLAUDE.md` that the changed files touch, and every `❌` entry of `loc/PATTERNS.md` whose **When to use** matches them.

## 2a. Walkthroughs

1. The `researcher` agent, `Mode: walkthroughs`, with the requirements (paths): never the session history, so the stories show what is written, not what was meant. Save its report as `loc/review/<date>-<input or product>-walkthroughs.md`, never over an earlier one.
2. The `rubber-duck` agent. What was asked: the requirements. What was produced: that stories file, `Mode: walkthroughs`. Add: "Do the stories hang together: does each step follow from the code or the requirements, does one contradict another or a requirement, and where does a story reach `not found` or an end the requirements do not want?"
3. Its findings, source `[walkthrough]`, go to §3 and §4 like any other; `## Scope` names `walkthroughs` and the stories file.

## 2b. Patterns

Only when a `Scope:` line is `Patterns`.

1. Check every entry as `${CLAUDE_PLUGIN_ROOT}/skills/loc-init/references/patterns.md` says; the drafts go into `loc/tmp/pattern-drafts.md`. None: go on.
2. The `judge` agent, `Mode: entries`, with that file, `loc/PATTERNS.md`, `loc/PRD.md` and `CLAUDE.md`, by path. What it does not allow is dropped.
3. Write the allowed ones as that file says, and delete the drafts. They are done: no finding, no line in the `review` file, only the counts and lines in your report.

## 3. Merge

One list: duplicates merged, each finding with `file:line`, category (**Blocking**, **Non-blocking**, **Suggestion**, **Unrealistic** (`unrealistic`); code-review `high`, `medium`, `low`; definitions and the "who produces this?" test in `${CLAUDE_PLUGIN_ROOT}/skills/loc-orchestrate/references/gates.md`), the fix, and its source (`[rubber-duck]`, `[code-review]`, `[design]`, `[invariant]`, `[walkthrough]`). Check each against the code and give it a verdict (`gates.md`, "Verdicts"): a `rejected` one is dropped with one line saying why, a `needs_validation` one stays, marked unconfirmed. **"No findings" is a correct result**; do not invent any.

Then the `judge` agent, at once: the Blocking and Non-blocking findings (`file:line`, category), the requirements in place of a plan, `loc/PRD.md` and `CLAUDE.md`. Each such finding's line ends with its verdict, `Judge: fix — <reason>` or `Judge: enough — <reason> [<PRD point>]`; never overrule one.

## 4. Report to inbox

With findings: create the file and fill `## Scope` (range, files, requirements) and `## Findings`, one line per finding in the merged format, the category first; an Unrealistic one with `Who produces it:` and the answer:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/next_number.py --type review --slug "<scope>" --title "<what was reviewed>" --source "<range or plan>" --by loc-review
```

Fix nothing. The file has no `U`: `loc-planning` plans each `fix` from those verdicts, with no second `judge`; only an architect escalation reaches the user. With no findings, or only Unrealistic ones, create no file; list them in the report.

## 5. Report

First, a command that failed and worked another way goes to `loc/PATTERNS.md` (rule 10).

First line `Status: done`, then: scope and level; findings by severity, each with `file:line` and the judge's verdict (or "no findings"); what was `rejected`, one line each; the `review` file, if one was created; the report of `patterns.md`, if that scope ran.
