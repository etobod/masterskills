---
name: loc-review
description: Use when the user asks for a review of changes ("loc-review", "review what changed", "review plan 018"). Runs the rubber-duck critic and code-review in parallel, checks the project's invariants, and only reports, to loc/inbox/; also runs all tests ("run all tests") and checks loc/PATTERNS.md ("check the patterns"), the one file it corrects. A plan run reviews itself in its QA step, never through this skill.
argument-hint: "[<NNN> | plan <NNN> | tests | walkthroughs [<input>] | patterns | run-tests | everything | <git range> | <paths>] [low|medium|high|max]"
---

# loc-review

An independent look at a finished change: does it do what was asked, and is it correct? The reviewers get **the requirements and the change**, never the history of the session.

## 1. Scope and requirements

Parse `$ARGUMENTS`:

- **Level**: `low`, `medium`, `high` or `max`; default `medium`. **`ultra` is recognised and dropped, never forwarded**: it sends the code to the cloud. Say so; use `medium`.

A review here reports, it never fixes; only `Patterns` corrects its one notes file. A plan run's review is its QA step (`${CLAUDE_PLUGIN_ROOT}/skills/loc-orchestrate/references/qa.md`).

- **`<NNN>`** alone, a `review` file: resume it. `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/review_run.py resume --review <NNN>`, then §2 with its `run`; scope and level are the saved ones, ask nothing. `no saved run`: a new review of the scope that file names; say so.
- **`plan <NNN>`**: requirements the plan file; scope `"plan": "<NNN>"`, what its run recorded.
- **`tests`**: scope `Whole test suite` below, without asking.
- **`walkthroughs [<input>]`**: scope `Walkthroughs` below, without asking.
- **`patterns`**, **`run-tests`**, **`everything`**: scope `Patterns`, scope `Run all tests`, or all five scopes, without asking.
- **Anything else**: report only, no edits. Requirements: what the user named (a plan, an inbox file, their words); if nothing, "the change is correct and consistent with the project's rules". Scope: the git range given (`"from"`, `"to"`), else the named paths, whole (`"from": "empty", "paths"`), else, when requirements were named, everything uncommitted from `HEAD`.
- **No range, paths or requirements** (a level alone is fine): ask with `AskUserQuestion`, several answers allowed, "What should the review cover? To review everything (recommended), tick all four and `Yes`." The ticked scopes run in this order, each with its own requirements; their findings merge into one list and one `review` file:
  - `Whole product`: `"from": "empty", "exclude": [<test paths>]`; requirements: `loc/PRD.md` (if it exists) and `CLAUDE.md`, "does the product do what they say".
  - `Whole test suite`: `"from": "empty", "paths": [<test paths>]`; requirements: `loc/TEST-PLAN.md` and `loc/PRD.md` (those that exist, else `CLAUDE.md`), "does each test prove the behaviour it claims, can it fail on wrong code, does it test the project's code, does a gate layer of TEST-PLAN (run by `loc-qa`) run it; does it repeat what another test or layer checks, check the exact wording of text the user reads, or start its own browser or page load" (each Non-blocking, fixed by removing or merging the test). After its review, `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/suite_size.py --reviewed [--tests <test paths>]`.
  - `Walkthroughs`: does the product, as built and planned, hang together in realistic situations? Requirements: the input named (a brainstorm, a plan, a PRD fragment), else `loc/PRD.md` (if it exists) and `CLAUDE.md`. No diff: only its name and requirements. Never inside a QA step.
  - `Patterns`: is every entry of `loc/PATTERNS.md` still true and useful? Requirements: `CLAUDE.md` and the code. No diff. Wrong and outdated entries are corrected or removed at once, when the `judge` agrees.
  - `Run all tests`: does every test pass, e2e included? Requirements: `loc/TEST-PLAN.md`, else `Commands` of `CLAUDE.md`. No diff. The tool takes four options, so this one is its own question in the same call: "Run all tests, e2e included?", `Yes` (recommended), `No`, `Only that` (drops the ticks).

  The tool's own free-text answer (never a fifth option): the user's words are the requirements, and the scope when they name one.

  Test paths: those `loc/TEST-PLAN.md` or `## Commands` of `CLAUDE.md` names, else those found at any depth (`**/tests/`, `**/test/`, `**/*.test.*`, `**/*.spec.*`, `**/*_test.*`, `**/test_*`), each passed by its path. None found: `Whole test suite` says the project has no tests and is left out.

Write the scopes, in that order, into `loc/tmp/review-scopes.json`: `{"slug", "level", "source", "scopes": [{"name", "requirements", …}]}`. `source`: the range, the plan, `whole product` or `whole test suite`. `name`: `product`, `tests`, `walkthroughs`, `patterns`, `run-tests`, or a word of your own. Then:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/review_run.py start --scopes loc/tmp/review-scopes.json
```

Run each command on its own, exactly as written: no `cd`, variables, `;` or `&&`, so the plugin's permissions cover it.

It splits a scope of over 150 files into batches itself: never ask the user to narrow it. Say how many files and batches each scope has, and name the `unmatched` paths. `continue`: the same review was cut; it goes on. An empty scope (only `loc/` changed) does not stop the others. All empty: tell the user `Status: stopped: empty scope`; no agent, no file, never "no findings".

## 2. Run the reviewer

```
Agent(subagent_type: "masterskills:reviewer", prompt: "Run: <run>
Procedure: ${CLAUDE_PLUGIN_ROOT}/skills/loc-review/references/review.md")
```

One agent for the whole review: it takes the batches one after another and writes one `review` file. Never tell it what this session thinks of the change.

A lost report (core rule 6a): `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/lost_report.py report --store loc/tmp/review-<slug>.md --task reviewer --role reviewer --agent <its id> [--report <file>]`, then its `next_action`; never a second reviewer. `failed_round`: `Status: stopped: technical — <summary>` to the user, no inbox file; what was saved stays in the run.

`Status: incomplete`: a part is missing, so never a clean review; name it, and that `/masterskills:loc-review <NNN>` does only the missing part.

After a complete `Whole test suite`, run the `suite_size.py --reviewed` command above.

## 3. Report

The agent's report, briefly, in the user's language: scope and level; findings by severity, each with the judge's verdict (or "no findings"); the `review` file, if one was created; each test layer's result; what changed in `loc/PATTERNS.md`, and that the old text is in `loc/state/patterns-review.md`. Fix nothing.
