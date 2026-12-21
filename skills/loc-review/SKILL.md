---
name: loc-review
description: Use when the user asks for a review of changes ("loc-review", "review what changed", "review plan 018"). Runs the rubber-duck critic and code-review in parallel, checks the project's invariants, and only reports, to loc/inbox/. A plan run reviews itself in its QA step, never through this skill.
argument-hint: "[plan <NNN> | tests | walkthroughs [<input>] | <git range> | <paths>] [low|medium|high|max]"
---

# loc-review

An independent look at a finished change: does it do what was asked, and is it correct? The reviewers get **the requirements and the change**, never the history of the session.

## 1. Scope and requirements

Parse `$ARGUMENTS`:

- **Level**: `low`, `medium`, `high` or `max`; default `medium`. **`ultra` is recognised and dropped, never forwarded**: it sends the code to the cloud. Say so; use `medium`.
Every review here is the user's own (or `tests`, which the QA step may start): it reports, it never fixes. A plan run's review is its QA step (`${CLAUDE_PLUGIN_ROOT}/skills/loc-orchestrate/references/qa.md`).

- **`plan <NNN>`**: requirements the plan file; scope from `milestones[0].start` in `loc/state/<NNN>.json` to a fresh snapshot.
- **`tests`**: scope `Whole test suite` below, without asking.
- **`walkthroughs [<input>]`**: scope `Walkthroughs` below, without asking.
- **Anything else**: report only, no edits. Requirements: what the user named (a plan, an inbox file, their words); if nothing, "the change is correct and consistent with the project's rules". Scope: the git range given (`a..b`), else the named paths from `HEAD` (`--paths`), else, when requirements were named, everything uncommitted from `HEAD`.
- **No range, paths or requirements** (a level alone is fine): ask with `AskUserQuestion`, "What should the review cover?":
  - `Everything` (recommended): `Whole product`, then `Whole test suite`, then `Walkthroughs`, in that order, each with its own requirements; their findings merge into one list (§3) and one `review` file.
  - `Whole product`: `--from empty --exclude <test paths>`; requirements: `loc/PRD.md` (if it exists) and `CLAUDE.md`, "does the product do what they say".
  - `Whole test suite`: `--from empty --paths <test paths>`; requirements: `loc/TEST-PLAN.md` and `loc/PRD.md` (those that exist, else `CLAUDE.md`), "does each test prove the behaviour it claims, can it fail on wrong code, does it test the project's code, does a gate layer of TEST-PLAN (run by `loc-qa`) run it; does it repeat what another test or layer checks, check the exact wording of text the user reads, or start its own browser or page load" (each Non-blocking, fixed by removing or merging the test). After it, `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/suite_size.py --reviewed [--tests <test paths>]`.
  - `Walkthroughs`: does the product, as built and planned, hang together in realistic situations? Requirements: the input named (a brainstorm, a plan, a PRD fragment), else `loc/PRD.md` (if it exists) and `CLAUDE.md`. No diff: skip `review_diff.py` and the empty-diff stop, and go to §2a. Never inside a QA step; in `Everything` it comes last.
  The tool's own free-text answer (never a fifth option): the user's words are the requirements, and the scope when they name one.

  Test paths: those `loc/TEST-PLAN.md` or `## Commands` of `CLAUDE.md` names, else those found at any depth (`**/tests/`, `**/test/`, `**/*.test.*`, `**/*.spec.*`, `**/*_test.*`, `**/test_*`), each passed by its path. None found: `Whole test suite` says the project has no tests and stops. A whole-product or whole-suite review first says how many files `files` holds; over 150, ask with `AskUserQuestion` which top-level directories to cover (one review each) or to narrow it; called as `tests`, ask nothing: one review per top-level test directory, each its own review file. `## Scope` and `--source` (§4) name it `whole product` or `whole test suite`, not the empty-tree hash.

Write the diff to a file and list the changed files (`loc/inbox/` is left out; without `--to` the end is a fresh snapshot):

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/review_diff.py --from <from|empty> [--to <to>] --out loc/review/<NNN or date>.diff [--paths <paths>] [--exclude <paths>]
```

Run each command on its own, exactly as written: no `cd`, variables, `;` or `&&`, so the plugin's permissions cover it.

`empty: true` (only `loc/` changed): nothing to review. Stop.

## 2. Review, in parallel

Start them in the same step, each once per round. A lost agent report is asked for again (core rule 6a), never a relaunch.

- **`rubber-duck` agent.** What was asked: the requirements (path or text). What was produced: the diff file and the changed files. Add: "Check the `Invariants` and `Limits` of `CLAUDE.md` and the `❌` entries of `loc/PATTERNS.md`."
- **`Skill(skill: "code-review", args: "<changed files> <level> — also flag new code the project, its standard library, platform or dependencies already provide; in a test file, at any level, a test that cannot fail on wrong code: it compares with values copied from the source instead of taken from it, matches part of a value where the whole is meant, compares numbers as text, or re-implements a helper the code exports; do not run the test suite, it runs elsewhere: to confirm a finding, at most one short test, in the foreground, waiting for its result")`**: always the explicit files and level (it otherwise reuses the last one).
- **Design review**, only when the project's `CLAUDE.md` has a filled `## Frontend` and a changed file is part of what the user sees: the `design-critic` agent in `full` mode (`${CLAUDE_PLUGIN_ROOT}/skills/loc-orchestrate/references/design.md`), plus the `Design plugin` review command named there, read-only.

Meanwhile check yourself: every `Invariants` entry of the project's `CLAUDE.md` that the changed files touch, and every `❌` entry of `loc/PATTERNS.md` whose **When to use** matches them.

## 2a. Walkthroughs

1. The `researcher` agent, `Mode: walkthroughs`, with the requirements (paths): never the session history, so the stories show what is written, not what was meant. Save its report as `loc/review/<date>-<input or product>-walkthroughs.md`, never over an earlier one.
2. The `rubber-duck` agent. What was asked: the requirements. What was produced: that stories file, `Mode: walkthroughs`. Add: "Do the stories hang together: does each step follow from the code or the requirements, does one contradict another or a requirement, and where does a story reach `not found` or an end the requirements do not want?"
3. Its findings, source `[walkthrough]`, go to §3 and §4 like any other; `## Scope` names `walkthroughs` and the stories file.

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

Briefly, in the user's language: scope and level; findings by severity, each with the judge's verdict (or "no findings"); the `review` file, if one was created.
