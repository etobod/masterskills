---
name: loc-review
description: Use when the user asks for a review of changes ("loc-review", "review what changed", "review plan 018"). Runs the rubber-duck critic and code-review in parallel, checks the project's invariants, and only reports, to loc/inbox/; also runs all tests ("run all tests") and checks loc/PATTERNS.md ("check the patterns"), the one file it corrects. A plan run reviews itself in its QA step, never through this skill.
argument-hint: "[plan <NNN> | tests | walkthroughs [<input>] | patterns | run-tests | everything | <git range> | <paths>] [low|medium|high|max]"
---

# loc-review

An independent look at a finished change: does it do what was asked, and is it correct? The reviewers get **the requirements and the change**, never the history of the session.

## 1. Scope and requirements

Parse `$ARGUMENTS`:

- **Level**: `low`, `medium`, `high` or `max`; default `medium`. **`ultra` is recognised and dropped, never forwarded**: it sends the code to the cloud. Say so; use `medium`.
A review here reports, it never fixes; only `Patterns` corrects its one notes file. A plan run's review is its QA step (`${CLAUDE_PLUGIN_ROOT}/skills/loc-orchestrate/references/qa.md`).

- **`plan <NNN>`**: requirements the plan file; scope from `milestones[0].start` in `loc/state/<NNN>.json` to a fresh snapshot.
- **`tests`**: scope `Whole test suite` below, without asking.
- **`walkthroughs [<input>]`**: scope `Walkthroughs` below, without asking.
- **`patterns`**, **`run-tests`**, **`everything`**: scope `Patterns`, scope `Run all tests`, or all five scopes, without asking.
- **Anything else**: report only, no edits. Requirements: what the user named (a plan, an inbox file, their words); if nothing, "the change is correct and consistent with the project's rules". Scope: the git range given (`a..b`), else the named paths from `HEAD` (`--paths`), else, when requirements were named, everything uncommitted from `HEAD`.
- **No range, paths or requirements** (a level alone is fine): ask with `AskUserQuestion`, several answers allowed, "What should the review cover? To review everything (recommended), tick all four and `Yes`." The ticked scopes run in this order, each with its own requirements; their findings merge into one list and one `review` file:
  - `Whole product`: `--from empty --exclude <test paths>`; requirements: `loc/PRD.md` (if it exists) and `CLAUDE.md`, "does the product do what they say".
  - `Whole test suite`: `--from empty --paths <test paths>`; requirements: `loc/TEST-PLAN.md` and `loc/PRD.md` (those that exist, else `CLAUDE.md`), "does each test prove the behaviour it claims, can it fail on wrong code, does it test the project's code, does a gate layer of TEST-PLAN (run by `loc-qa`) run it; does it repeat what another test or layer checks, check the exact wording of text the user reads, or start its own browser or page load" (each Non-blocking, fixed by removing or merging the test). After its review, `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/suite_size.py --reviewed [--tests <test paths>]`.
  - `Walkthroughs`: does the product, as built and planned, hang together in realistic situations? Requirements: the input named (a brainstorm, a plan, a PRD fragment), else `loc/PRD.md` (if it exists) and `CLAUDE.md`. No diff: skip `review_diff.py` and the empty-diff stop, and its `Scope:` line has `diff: none`. Never inside a QA step.
  - `Patterns`: is every entry of `loc/PATTERNS.md` still true and useful? Requirements: `CLAUDE.md` and the code. `diff: none`, as above. Wrong and outdated entries are corrected or removed at once, when the `judge` agrees. No entries: say so, skip it.
  - `Run all tests`: does every test pass, e2e included? Requirements: `loc/TEST-PLAN.md`, else `Commands` of `CLAUDE.md`. `diff: none`. The tool takes four options, so this one is its own question in the same call: "Run all tests, e2e included?", `Yes` (recommended), `No`, `Only that` (drops the ticks).

  The tool's own free-text answer (never a fifth option): the user's words are the requirements, and the scope when they name one.

  Test paths: those `loc/TEST-PLAN.md` or `## Commands` of `CLAUDE.md` names, else those found at any depth (`**/tests/`, `**/test/`, `**/*.test.*`, `**/*.spec.*`, `**/*_test.*`, `**/test_*`), each passed by its path. None found: `Whole test suite` says the project has no tests and stops. A whole-product or whole-suite review first says how many files `files` holds; over 150, ask with `AskUserQuestion` which top-level directories to cover (one review each) or to narrow it; called as `tests` or `everything`, ask nothing: one review per top-level directory, each its own review file, `Walkthroughs`, `Patterns` and `Run all tests` once, with the last. `Scope:` and `Source:` (§2) name it `whole product` or `whole test suite`, not the empty-tree hash.

Write the diff to a file and list the changed files (`loc/inbox/` is left out; without `--to` the end is a fresh snapshot):

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/review_diff.py --from <from|empty> [--to <to>] --out loc/review/<NNN or date>-<scope>.diff [--paths <paths>] [--exclude <paths>]
```

`<scope>` is a word of its own for each scope or directory reviewed (`product`, `tests`, `tests-api`): two diffs under one name overwrite each other.

Run each command on its own, exactly as written: no `cd`, variables, `;` or `&&`, so the plugin's permissions cover it.

`empty: true` (only `loc/` changed): nothing to review. Stop.

## 2. Run the reviewer

```
Agent(subagent_type: "masterskills:reviewer", prompt: "Scope: <name> — diff: <diff file or none>; files: <changed files, or: all in the diff>; requirements: <paths, or the user's words>
Level: <level>
Source: <range, plan, whole product or whole test suite>
Note: loc/tmp/review-<what, few words>.md
Procedure: ${CLAUDE_PLUGIN_ROOT}/skills/loc-review/references/review.md")
```

One `Scope:` line per scope, all to one agent. One agent per review file; several files, one agent after another. It runs the reviewers, checks every finding against the code, has the `judge` weigh it and writes the `review` file. Never tell it what this session thinks of the change.

A lost report (core rule 6a): `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/lost_report.py report --store loc/tmp/review-<what, few words>.md --task reviewer --role reviewer --agent <its id> [--report <file>]`, then its `next_action`; never a second reviewer. `failed_round`: `Status: stopped: technical — <summary>` to the user, no inbox file.

`Status: incomplete`: a part is missing, so never a clean review; name it. Asked again for the same `Source:`, with a review file holding `## Missing coverage` (`loc/inbox/` or `done/`): add `Resume: <that file>`, scopes only the missing part.

After `Whole test suite`, run the `suite_size.py --reviewed` command above.

## 3. Report

The agent's report, briefly, in the user's language: scope and level; findings by severity, each with the judge's verdict (or "no findings"); the `review` file, if one was created; each test layer's result; what changed in `loc/PATTERNS.md`, and that the old text is in `loc/state/patterns-review.md`. Fix nothing.
