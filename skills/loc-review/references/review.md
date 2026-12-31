# The review: find, check, merge

## 1. The run

Your prompt gives `Run:`, a file that `review_run.py` (`--help` first) keeps: the level, the scopes with their requirements, and the parts with their checks. Read it. What to do now: `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/review_run.py next --run <run>`, and the `next_action` of every later step, also after a cut or a resume. A finished check, finding or verdict is never repeated.

Save every check, also one with no findings, with `done` before the next part starts; its findings already checked against the code (§6).

## 2. Review, in parallel

For each batch, in the order of the run, one batch at a time, always you, never a second reviewer. Start its reviewers in the same step, each once per round, never a relaunch. A lost agent report is asked for again (core rule 6a), `--store` the run, `--task` the check's id; `failed_round`: go on, it is missing coverage (§7).

- **`rubber-duck` agent.** What was asked: the requirements (path or text). What was produced: the batch's diff file and files. Add: "Check the `Invariants` and `Limits` of `CLAUDE.md` and the `❌` entries of `loc/PATTERNS.md`."
- **`Skill(skill: "code-review", args: "<changed files> <level> — also flag new code the project, its standard library, platform or dependencies already provide; in a test file, at any level, a test that cannot fail on wrong code: it compares with values copied from the source instead of taken from it, matches part of a value where the whole is meant, compares numbers as text, or re-implements a helper the code exports; do not run the test suite, it runs elsewhere: to confirm a finding, at most one short test, in the foreground, waiting for its result")`**: always the explicit files and level.
- **Design review**, only when `CLAUDE.md` has a filled `## Frontend` and a changed file is part of what the user sees: the `design-critic` agent in `full` mode (`${CLAUDE_PLUGIN_ROOT}/skills/loc-orchestrate/references/design.md`; `add --check <batch>/design-critic` first), plus the `Design plugin` review command there, read-only.
- **`large-files`**: too large for the diff. Read each whole yourself, in parts (for a change, `git diff <from> <to> -- <file>`).

`shared/invariants-patterns`, once for the whole review, after the last batch: check yourself every `Invariants` entry of `CLAUDE.md` the reviewed files touch, and every `❌` entry of `loc/PATTERNS.md` whose **When to use** matches them.

## 3. Walkthroughs

1. The `researcher` agent, `Mode: walkthroughs`, with the requirements (paths), never the session history. Save its report as `loc/review/<date>-<input or product>-walkthroughs.md`, never over an earlier one.
2. The `rubber-duck` agent. What was asked: the requirements. What was produced: that stories file, `Mode: walkthroughs`. Add: "Do the stories hang together: does each step follow from the code or the requirements, does one contradict another or a requirement, where does one reach `not found` or an unwanted end?"
3. Its findings: source `[walkthrough]`; `## Scope` names the stories file.

## 4. Patterns

Only for the scope `patterns`; its check is `patterns/entries`.

1. Check every entry as `${CLAUDE_PLUGIN_ROOT}/skills/loc-init/references/patterns.md` says; the drafts go into `loc/tmp/pattern-drafts.md`.
2. The `judge` agent, `Mode: entries`, with that file, `loc/PATTERNS.md`, `loc/PRD.md` and `CLAUDE.md`, by path. The rest is dropped.
3. Write the allowed ones as that file says, and delete the drafts. No finding, no line in the `review` file: only your report has them.

## 5. Run all tests

Only for the scope `run-tests`, after steps 2 to 4. `add --check run-tests/<layer>` for each layer, then `done` for `run-tests/layers`.

Run every layer of TEST-PLAN (a) once, whole, one after another, fixing nothing; not `CI only` or model behaviour. **Long commands** of `${CLAUDE_PLUGIN_ROOT}/skills/loc-orchestrate/references/run.md` holds; §6 waits for every result. No TEST-PLAN: the test command of `Commands`. A layer that ran is `done`, PASS or FAIL; one with no command, that cannot start, with zero tests, over the time limit or without a result is `missing`, with that as its `--error`. Each failing test: `{"test", "raw_file"}` in `loc/tmp/failure.json`, `raw_file` its unchanged output kept in `loc/review/`, then `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/failure_signature.py --record loc/tmp/failure.json`. `known_in` names a file: no finding, the report cites it. Otherwise a finding, source `[tests]`, with its failure line, `signature` and output file: a fact, never `rejected`.

## 6. Merge

One list over all batches: duplicates merged (`merge`) before the judge, each finding with `file:line`, category (**Blocking**, **Non-blocking**, **Suggestion**, **Unrealistic** (`unrealistic`); code-review `high`, `medium`, `low`; definitions and the "who produces this?" test in `${CLAUDE_PLUGIN_ROOT}/skills/loc-orchestrate/references/gates.md`), the fix, and its source (`[rubber-duck]`, `[code-review]`, `[design]`, `[invariant]`, `[tests]`, `[walkthrough]`). Check each against the code and give it a verdict (`gates.md`, "Verdicts"): a `rejected` one keeps one line why, a `needs_validation` one is unconfirmed; both go to the judge. None is dropped, no Suggestion or Unrealistic one either. **"No findings" is a correct result** of a complete review; do not invent any.

Then the `judge` agent, at once: every finding without its word yet (`file:line`, category, verdict), in one call, the requirements in place of a plan, `loc/PRD.md` and `CLAUDE.md`. Save its words with `judge`: `Judge: fix — <reason>` or `Judge: enough — <reason> [<PRD point>]`; never overrule one.

A `question` or `challenges D-NN` goes through `pre_user.py` (core rule 3; `--store` the run): the `architect` agent, then the `judge`. Agreed: its `line` ends the finding, after `settled:`; else a `question` file, named there. A decision whose facts changed: `pre_user.py changed-fact` and its `question` file at once.

## 7. Report to inbox

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/review_run.py finish --run <run> --title "<what was reviewed>"
```

It writes the one `review` file, no `U`, or updates the resumed one under its number; never create one by hand or per batch. `Status: done`: `loc-planning` plans each `fix` from those verdicts, with no second `judge`. A complete review with no findings, or only `rejected` or Unrealistic ones judged `enough`, creates no file; a resumed one moves to `loc/inbox/done/`. Fix nothing.

**Missing coverage.** A report lost for good or a layer with no result makes the review incomplete, never clean, also with no findings: the file gets `**Status:** incomplete` and `## Missing coverage`: the agent, test, directory or batch not checked; what was covered; the attempts and last error; findings the `judge` gave no verdicts; `Next action:` only the missing part.

## 8. Report

First, a command that failed and worked another way goes to `loc/PATTERNS.md` (rule 10).

First line `Status: done`, or `Status: incomplete` with what is missing (§7), then: scope and level; findings by severity, each with `file:line` and the judge's verdict (or "no findings"); the Unrealistic and `rejected`, one line each; the `review` file, if there is one; the report of `patterns.md` and each test layer's result, if run.
