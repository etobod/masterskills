<div align="center">

# masterskills

**A project workflow for Claude Code that works like a small team.**<br>
An architect, a judge, a PM, QA and two critics take your idea from a conversation to reviewed, tested commits,<br>
and they ask you only what they cannot decide.

[![version](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2Fetobod%2Fmasterskills%2Fmain%2F.claude-plugin%2Fplugin.json&query=%24.version&label=version&color=blue)](CHANGELOG.md)
[![license](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Claude Code plugin](https://img.shields.io/badge/Claude%20Code-plugin-d97757)](#1-install)
[![OpenCode](https://img.shields.io/badge/OpenCode-supported-555)](#opencode)

[1. Install](#1-install) · [2. Quick start](#2-quick-start) · [3. How it works](#3-how-it-works) · [Why](#why-masterskills) · [The team](#the-team) · [Frontend](#frontend-projects) · [Compared with](#compared-with-other-skill-packs) · [Changelog](CHANGELOG.md)

</div>

---

## 1. Install

The repository is its own plugin marketplace. In Claude Code:

```text
/plugin marketplace add etobod/masterskills
/plugin install masterskills@masterskills
```

Restart Claude Code, open your project and run:

```text
/masterskills:loc-init
```

To update later: `/plugin marketplace update masterskills`, then run `/masterskills:loc-init` again in each project. It only adds what is missing, and checks the project against the acceptance criteria of `loc/` format 8 (`scripts/format_check.py`, listed in `skills/loc-init/references/format.md`): the frame filled, a test command, the parts map, no plan or run of the old flow, `open-code.bat` updating from origin/main (only its `masterskills` block is replaced, so your own lines in it, such as a local server start, stay). Format 8 adds one review: `loc-init` reads `loc/PRD.md` and `CLAUDE.md` against the code and drops decision history, states between plans and anything the code no longer has; the `judge` checks each change and the old lines stay in `loc/state/prd-review.md`. An upgrade writes the new format only when every item is met; what a script cannot add, `loc-init` drafts from the project, and asks you only what no file says. A skill or command named `loc-*` in the project that is not the plugin's is moved to `loc/tmp/`.

<details>
<summary><b>Requirements</b></summary>

- **git.** The project root must be a git repository: plans snapshot every milestone with git, reviews read the diff and work ends in a commit. `loc-init` offers to run `git init` when there is none.
- **Python 3** on `PATH` as `python3`, `python` or `py`. Hooks and skills run the plugin's helper scripts with it. On Windows one from the Microsoft Store is used only when there is no other: it can take longer to start than a hook may run.
- **A POSIX `sh`.** Hooks and skills start scripts through `sh scripts/py.sh`. macOS and Linux have it. On Windows, install Git for Windows (Git Bash).

</details>

## 2. Quick start

```text
/masterskills:loc-init                     new project: a brainstorm first, then loc/ and CLAUDE.md from it
/masterskills:loc-brainstorm               turn a conversation into numbered decisions
/masterskills:loc-planning 001             the planner agent makes a plan from brainstorm 001 and keeps PRD.md current
/masterskills:loc-planning                 or straight from what you just talked over, no file needed
/masterskills:loc-orchestrate 002          build plan 002, review it, test it, commit
/masterskills:loc-director until 21:00     or let the team run a course on its own
/masterskills:loc-debug <what fails>       fix everything you report outside a plan, cause first, and commit it
```

## 3. How it works

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/img/flow-dark.svg">
    <img alt="You and Claude talk: loc-init, loc-brainstorm, loc-planning. The team works alone: plan, build, review, test, record. You get one commit, and one file only if something is left." src="docs/img/flow-light.svg" width="880">
  </picture>
</p>

**The golden rule** is the same wherever something is fixed in rounds: the plan check, the tests after the review, a bug:

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/img/golden-rule-dark.svg">
    <img alt="Three rounds of fixing alone, three with the architect, then the work closes and what is left waits in one file for you. Under loc-director it is planned and built once more first." src="docs/img/golden-rule-light.svg" width="880">
  </picture>
</p>

- **Your session stays small.** The `planner` and the `orchestrator` do a plan's work in their own context; you see the start, one round of questions and the report.
- **No work starts without a frame.** `loc/PRD.md` says the goal, the core idea and the scenarios; `CLAUDE.md` gives a test command and the `Invariants`, `Limits` and `User language` the reviewers weigh by; `loc/` is in the current format.
- **Something missing is repaired, not asked.** An agent drafts it from the project, each line with its source; the `architect` checks the wording, the `judge` whether the source says it. You are asked only what no file can tell, or before the goal, the core idea or a scenario would change.
- **A plan always closes, and says how.** It closes when every finding has its outcome and every open problem or question has its complete file in `loc/inbox/`; what depends on that file still waits. When QA does not approve, the commit's subject starts with `NOT APPROVED:` and its body names each unmet criterion and those files: a checkpoint on your branch, not a release. When a hook refuses the commit or git fails, the plan closes all the same: the report gives the reason, the changes stay uncommitted, and the commit is not tried again.
- **You see the cost.** Each plan's journal entry ends with it, e.g. `1.8M tokens: orchestrator 55%, rubber-duck 25%, main 5%`.

### Build and search milestones, divergent choices

Most milestones are **build** milestones: work described so it can be built without deciding anything, checked only at the end of the plan. When the goal is a number to improve with no known ceiling, `loc-planning` makes a **search** milestone instead, and only then: never as a way out of hard work.

```markdown
### M2 — best prompt for the classifier
**Kind:** search
**Metric:** `python -B eval/score.py` prints the pass rate of `eval/cases/`
**Quick metric:** `python -B eval/score.py --failed` (the cases plan 041 failed, 2 min)
**Baseline:** 64, plan 041's run of the same metric
**Target:** >= 80
**Budget:** 50
**Give up:** no gain in 8 tries in a row
**May change:** `prompts/classify.txt`
**Hold-out:** `eval/holdout/`, scored at the start and the end only
```

Measuring stays in proportion to the work: a result the project already has is the baseline, tries run on a quick metric, and the full one only confirms a gain that meets the target and runs once at the end, also after a budget or give-up stop. Each try is one change with a hypothesis from a fresh `searcher` agent; `search_log.py` decides keep or revert and keeps the log, so a search resumes after `/clear`. The budget is 50 tries by default and more only with your consent. The metric changes only when the `judge` agrees it was wrong, at most twice. The result reads `64 → 78 (target >= 80), stopped: budget`, with ideas for going further kept as a deferred item.

A **divergent choice** is no milestone: a name, a tagline, a visual direction or a concept you have not decided, where the risk is the first answer everyone gives. The `planner` makes it before the plan. It writes the default answer down so it can be avoided, makes two to four variants that differ in kind (each with its reason from a project fact, at most one safe; a visual one as a `designer` sketch with screenshots), and has the `design-critic` judge them: would it fit another project, would most people make it first, is it only the default's opposite, does it repeat a move from `loc/moves.md`. Then your session asks you to pick, the recommended variant first, and the plan builds only your pick, so no work is redone after a later answer. A pick later plans must follow (the project's name, its look) goes into `loc/PRD.md` or the `## Frontend` of `CLAUDE.md`. Not answered in the session, it waits as a `Pick:` question and no plan is written. `seed.py` gives a random start when the project offers no facts, and `divergent_log.py` keeps the log.

Everything the workflow writes stays in `loc/`, ignored by git with one line:

| Path | What it holds |
|---|---|
| `loc/inbox/` | open work: brainstorms, plans, unfinished `loc-debug` runs (`quick`), reviews, deferred and stuck items, `U` files that wait for you, and answered files until their answer is applied |
| `loc/PRD.md` | what the project is for, its decisions (`D-01`…) and directions |
| `loc/TEST-PLAN.md` | the project's test contract: layers, commands, the e2e test plan that grows with every plan, and the parts map (one test file per part of the product, so no behaviour is tested twice; `parts_map.py --check` finds rows and files that no longer match the disk) |
| `loc/PATTERNS.md` | commands that failed and what worked instead |
| `loc/MEMORY.md` | lessons from finished work |
| `loc/diagrams/` | the diagrams you asked for |

### One file for you

What a plan leaves for you is one file, `loc/inbox/NNN-U-user-….md`, with up to two parts, each entry with what the problem is, where, and what to do about it:

- **Errors**: what still failed after round 6, and old errors the plan did not cause, each with its `file:line` and the judge's word;
- **To look at**: what no command can see (the look, the feel, a real device), with the steps and the screenshots.

Each question gets its own file, `loc/inbox/NNN-U-question-….md`, with the recommended option first. No work that depends on the answer starts or advances before you answer; only independent work may continue. Inside a plan that means its other milestones: the review, `loc-qa` and the closing wait until every question of the plan is answered.

Answer in chat or in the file. The answer is recorded under `## Resolution`, and the `question` or `user` file loses its `U` marker but stays in `loc/inbox/` as the active input. Rejecting the recommendation alone creates no `deferred` item. **The answer itself carries the work on:** a plan or a planning run you started goes on from where it stood, with no new command, whether you picked the answer in the prompt or typed it in the chat, also after ESC, in another session or while the agent still works. In a `loc-director` course the director resumes it. An answer no paused run waits for is used when you run `/masterskills:loc-planning <key>`. The answer to the `user` file of a plan that failed its gate goes on with the same plan, its notes and its used rounds: a passed gate opens it, another failure gives you the same file back with what is left. The answer is archived in `loc/inbox/done/` when the next step takes it up. A final answer that leaves no work can be archived without resuming anything. Historical answers remain readable.

In a `loc-director` course the errors go to a `stuck` file instead, which the director plans and builds once more before anything reaches you. Before a run can close, `check_state.py` uses `leftover.py` to validate active `user` and `stuck` handoffs: they need a non-empty `Source`, the problem and its evidence, and a `suggest:` line with a recommended action. A `stuck` file records what is left under `What remains`; a blank template does not count.

A failing test is handed over as a complete record: the test, its command, the failure and the unchanged output, what was expected, the related files, how it was seen and what to do next. `failure_signature.py` gives it a signature from the test, the failure type and the message without what changes from run to run (times, line numbers, temporary paths, run ids, memory addresses). By that signature the same failure stays in the one file that has it, whoever meets it next: QA, a review, a bug search or the CI check. A new test, error code or value is a new problem.

## Why masterskills

- **One check, at the end.** Milestones are only built, with no test, proof or review between them. At the end of the plan the critics review the whole change once and fix nothing. Then `loc-qa` writes and saves the e2e tests of the acceptance criteria before it opens the review: `qa_state.py` keeps the findings and verdicts closed until then and records when each was first read. It checks the tests on those findings, fixes, runs the project's own `qa-*` checks that match the change, puts back any weakened test, gives the verdict, and then runs of the older tests only those the change can break, never the whole set: `loc-review` runs it when you ask. The verdict rests on the plan's own change. An old error it did not cause is first judged: a wrong old test is corrected, a real old defect is reported and waits for you, its test untouched; the plan stays approved. A passed test runs again only when the code it ran on has changed.
- **A finding is proved by a test.** Before the code is fixed, a test must fail on the finding and show the whole problem; one that does not is rewritten. What no test can reach is fixed too and reviewed again until it is right. The list is one file, `loc/state/<NNN>-findings.md`, with every finding, its verdict, the criterion it breaks and the last result, so a run cut in between loses none, and a plan cannot close while one is open. A plan made from a `review` names each of its findings under `## Review traceability`, fixed, answered or left out with the reason, and QA works only on the accepted ones.
- **Tests clean up after themselves, and only that.** A test QA writes keeps its files in its own marked `loc/tmp/qa-<plan>-<test>-<id>/` and removes it after a pass and after a failure. What a cut run leaves, `qa_temp.py` first saves in `loc/state/`, then removes; a directory without that test's mark, or a link, is never touched.
- **No lost reports.** Every agent ends its report with `End of report.`, and the reviewers start it with the number of findings. A cut, empty or short report is asked for again from the same agent, three times alone and up to three more, before each of which the `architect` says how, or that it is stuck. After six the round fails: what is missing is written down with every attempt, a standalone review is marked incomplete until `loc-review <NNN>` finishes it, and no other agent is started in its place. The count is kept in a file, so a resume goes on with it. A slow model's half answer never passes as "nothing found".
- **Only you decide what needs your answer.** Before a matter reaches you, the sources and a test are tried first, then the `architect` decides and the `judge` checks the decision against your guidelines, for at most three rounds of corrections. What they agree on is applied and recorded with its source; the rest goes into question files with recommendations, and the work that depends on your answer waits. When a decision of yours rests on something no longer true, it is neither defended nor worked around: you get one question at once, with what it was based on, what is true now, both sources and a proposed new wording. After your answer the documents are corrected and the same run goes on from where it stood.
- **Loops that end.** One golden rule for every loop: 3 rounds of fixing alone, then 3 more, before each of which the `architect` says whether to continue and how, or that the error is stuck. What is stuck waits for you in one file. There is no round 7. Before any fixing the `judge` checks every review finding against the code and the goal: `fix`, which nobody drops later, or `enough`, recorded with its reason, so review does not turn into polishing. A real defect no criterion covers becomes a new criterion, never a pass. A failing test is never `enough`: the judge says which is wrong, the test or the code.
- **One file for you.** What a plan leaves for a person (errors, things only you can judge by looking) is one `U` file in the inbox; each question has its own. Nothing left: no file.
- **Less code.** Before writing code, the team checks whether it needs to exist: already in the project, the standard library, the platform or an installed dependency. Validation, error handling, security and accessibility are never cut.
- **Search when there is no pass/fail.** A milestone can improve a number toward a target instead (a prompt's pass rate, a run time): a fresh agent tries one idea at a time, only a better score is kept, and the search stops at the target, at its budget or when ideas run out. Missing the target is an accepted result, not a failure.
- **Bugs fixed at the cause.** The `debugger` agent of `loc-debug` takes your whole report at once. It reproduces every matter with a command, pins it with a failing test and tests hypotheses before changing any code; nothing is put off for its size.
- **A cut bug run goes on where it stopped.** `quick_debug.py` keeps the run of `loc-debug` in one `quick` file: your words, every matter, what was tried. What cannot be reproduced becomes a question, asked once everything else is done; your answer resumes the run, and `abandon quick` ends it and hands you what is left.
- **A bug run commits only its own files.** `loc-debug` commits them without asking, never the changes you had before it, and never pushes. Say that you want no commit and there is none.
- **Your session stays small.** Planning, building, debugging, a review and the reading of an existing project run in agents; your session keeps the questions and the results.
- **Your own rules stay yours.** Mark a `## ` section of `CLAUDE.md` with `READ-ONLY FOR AI`: a hook refuses the edit tools there, and where it differs from a skill, it wins.
- **Memory that survives `/clear`.** Ideas, decisions, plans, open questions and lessons live in `loc/` inside your project, and every session starts with what is open.
- **Small by contract.** 824 words of rules are always loaded; each skill loads only when it is used. Word budgets are enforced by the test suite, not promised.
- **Answers with a picture.** Ask "how does saving an entry work?" and get a simple diagram drawn from the code: plain words in the boxes, `?` on what was inferred, the `file:line` of every box kept in the file. Ask again and you get the same file: unchanged code gives the same picture, changed code a new one in it. Say "keep it" and a script moves it to `loc/diagrams/` and lists it once under `## Diagrams` of `CLAUDE.md`. Drawn only when you ask.

## The team

Agents are spawned with a clean context and narrow tools, so each one judges only what it is given.

| | Role | Agent | What it does | Limits |
|---|---|---|---|---|
| 🗺️ | **Planner** | `planner` | Makes the plan: reads the code, drafts what changes in `loc/PRD.md` and `CLAUDE.md`, makes the divergent variants, writes acceptance criteria and milestones, runs the plan gate, then writes both files | never asks you; returns its questions; your answer resumes it, in a course the director does |
| 🎼 | **Orchestrator** | `orchestrator` | Runs one plan to its end: builds every milestone, runs the review once, starts `qa` and `journal`, commits, resumes from the state file | never asks you; leaves its questions in the state file; your answer resumes it, in a course the director does |
| 🏛️ | **Architect** | `architect` | Decides what you need not: settles a choice a skill would ask you, challenges recorded decisions, says before each of rounds 4–6 whether to continue and how, proposes decisions from finished plans | read-only |
| ⚖️ | **Judge** | `judge` | Weighs every finding of a review against the code and the project's goal, before any fixing: `fix` (with a new criterion when it breaks none), `enough`, `question` or `challenges D-NN`, each with a reason. For a failing test it says what is wrong, the test or the code, and whether the plan caused it | read-only, adds no findings |
| 📋 | **PM** | `pm` | Orders open plans and deferred, stuck and review work into one queue, so a plan is not first only because it is new | read-only |
| 🦆 | **Rubber duck** | `rubber-duck` | Independent critic of a plan, and once of its finished change: are all requirements covered, can every check really fail | read-only |
| 🧪 | **QA** | `qa` | Writes the e2e tests of what the plan changed, checks them on what the review found, fixes the test or the code by the golden rule, reviews what no test can reach, runs the project's `qa-*` checks that match the change, puts back a test weakened since the plan's starting copy, gives the verdict, then runs only the older tests the change can break, sets up a suite where there is none, keeps the parts map (one test file per part, one end-to-end row per change a plan makes), says whether each criterion is met; says when the suite has grown enough for a whole-suite review | never weakens a test; leaves a failure the plan did not cause to you |
| 🐞 | **Debugger** | `debugger` | Finds and fixes everything you report outside a plan: reproduction, failing test, hypotheses, cause | changes nothing before the cause is shown; without a reproduction it leaves a question and goes on with the rest |
| 🧾 | **Reviewer** | `reviewer` | Runs a review you ask for: starts the critics, checks each finding against the code, merges them, has the `judge` weigh them, writes the review file; saves each part of a large review before the next | changes no code |
| 🖼️ | **Framer** | `framer` | Reads an existing project for `loc-init`: drafts the missing parts of `loc/PRD.md` and `CLAUDE.md`, finds what is out of date in them, translates old files | writes nothing in them before the `judge` accepts |
| 📓 | **Journal** | `journal` | Writes the plan's entry in `loc/MEMORY.md`: what was done, why, what did not work out | one entry, at most 3 sentences |
| ✏️ | **Diagrammer** | `diagrammer` | Reads the code from start to end and draws how it works, in plain words | only when you ask |
| 🎯 | **Searcher** | `searcher` | One try of a search milestone: one change with its hypothesis, read from the log of earlier tries | changes only the files the plan allows, never the metric |
| 🎨 | **Designer** | `designer` | Builds a screen that looks good: plans the tokens, challenges the plan against the generated look, builds from the tokens | changes only the files it is given and the tokens, never takes screenshots |
| 👁️ | **Design critic** | `design-critic` | Looks at the screenshots in the review at the end of the plan, against the direction, the references and a checklist; judges the variants of a divergent choice before the plan | read-only |
| 🔎 | **Researcher** | `researcher` | Maps what exists before a change: files, call sites, tests, commands, with `file:line`; writes the stories of a walkthrough review; finds the design references on the web, Scrapling first, the built-in web tools only when it is missing or could not get the page | documents, never judges |
| 🔍 | **Code reviewer** | `code-review` | Reviews the whole plan's diff once, then only the fixes no test can check, or a range you name; lock, minified and generated files are left out | read-only |

In Claude Code the code reviewer is its built-in `code-review` skill; the OpenCode build ships it as an agent.

## Skills

| Skill | Use it to |
|---|---|
| `loc-init` | start a new project with a brainstorm (a task you type with it is written down there, not done) and set up `loc/`, `CLAUDE.md` and `loc/PRD.md` from it; bring an existing project up to date: an agent reads it, translates and drafts, corrects or removes wrong and outdated entries of `loc/PATTERNS.md`, the `judge` checks |
| `loc-brainstorm` | keep the notes and decisions of a design conversation in one file, contradictions and wild ideas included. It stays the active one, also once approved, until everything in it is planned; a separate file only when you ask for one. "I accept" approves it at once and the reply says so; if something is still open, one round clears it up first: each matter becomes a decision or is kept, word for word, as not planned; "grill me" to be questioned about an idea |
| `loc-planning` | turn a brainstorm, a review, an answered file without the `U` marker, a sentence or what you just talked over into plans with acceptance criteria and milestones, and bring `loc/PRD.md` and `CLAUDE.md` up to date with them; you are asked only about what a brainstorm left open and about anything you never agreed to; it takes only a finished review (`loc-review <NNN>` finishes an incomplete one) |
| `loc-orchestrate` | execute a plan in the `orchestrator` agent: the milestones with no checks between them, one review, `loc-qa` with the tests and the fixes, the journal entry, one commit; your session asks its questions, and your answer carries the paused plan on by itself (in a course, the director does) |
| `loc-qa` | not a command of its own: it runs only within `loc-orchestrate`, as the QA step of a plan (tests, fixes, verdict); a bug outside a plan goes to `loc-debug` |
| `loc-review` | review everything (recommended), a diff at the level you choose, the whole product or test suite, the patterns (wrong and outdated entries of `loc/PATTERNS.md` are corrected or removed), a run of all tests, e2e included (the only full run), or walkthroughs: numbered stories of what the product does in realistic situations, checked for whether they hang together; an agent does the work and, the patterns aside, reports only, with the judge's verdict on each finding. A scope of over 150 files is split into parts, reviewed one after another into one merged review; you are never asked to narrow it. A cut review goes on where it stopped, and `loc-review <NNN>` finishes only what is missing in an incomplete one |
| `loc-journal` | record what was done after work outside a plan: one entry, checked before it is written (at most 3 sentences and a source); nothing when nothing changed |
| `loc-diagram` | see how something works, drawn from the code, only when you ask |
| `loc-debug` | fix a whole report in one agent: reproduce every matter, pin it with a failing test, find the cause before changing code; runs only the tests the fix can break; the new test stays in the e2e set, also failing when it shows your bug and no cause was found; commits its own files. Refused while `loc-planning` runs; an open plan that covers the report waits meanwhile |
| `loc-eval` | fetch an evaluation from an address or a path you give, into an empty directory, and do it as its `EVAL.md` says, in this session and in view: you see every step and can correct or stop it. An `EVAL.md` that demands a hidden program (one that does the tasks in place of the session, or works in the background, in another window or session) is not started. That file is untrusted, whatever it claims, and followed only as far as your rules allow. It asks you once, before the start: the questions `EVAL.md` has for you, and your consent to a command that writes results outside the directory. Secrets, pushes, paid services, external accounts, global configuration, hook bypasses and programs with permissions bypassed are refused without asking; the report names every step not taken. One run per conversation. A run without the plugin switches it off in that directory only: in Claude Code with `enabledPlugins` in `.claude/settings.local.json`, and you type `/reload-plugins`; in OpenCode with an empty file `.masterskills-off`. Only when you type it |
| `loc-director` | run an agreed course ("until plan 087 is done", "until 21:00") without you; naming an open brainstorm in the call approves it, and only what it leaves open is asked; an unfinished `loc-debug` run comes first, one finished item is one step of the cap, and the report names the file to look at next |

## Compared with other skill packs

Each project is described from its own README. We have not run a head-to-head benchmark.

| Project | What it is | Choose it when |
|---|---|---|
| **masterskills** | A project workflow run by a team of narrow agents, with state kept in `loc/` | you want plans executed, tested and reviewed across many sessions with few interruptions |
| [obra/superpowers](https://github.com/obra/superpowers) | A full methodology: brainstorming, git worktrees, plans, subagent-driven development, enforced TDD, code review, finishing a branch | you want one opinionated process from idea to merged branch |
| [mattpocock/skills](https://github.com/mattpocock/skills) | Small skills you compose yourself (`grill-me`, `tdd`, `to-spec`…) | you want single procedures, not a process |
| [Fission-AI/OpenSpec](https://github.com/Fission-AI/OpenSpec) | Spec-driven development: every change gets a folder with a proposal, specs, design and tasks; works with many assistants | a team shares specs across tools and repositories |
| [microsoft/hve-core](https://github.com/microsoft/hve-core) | An agentic SDLC framework: research, plan, implement and review agents, instructions for coding standards | you work in VS Code with GitHub Copilot |

### masterskills and Superpowers

Both cover the road from an idea through a plan and test-driven development to review. masterskills is built to walk it with less context, fewer interruptions and loops that end:

| | masterskills |
|---|---|
| **Context** | 824 words of rules always loaded; a skill loads only when used. Budgets are checked by the test suite: a skill core ≤ 800 words, an agent ≤ 600, each exception listed with its own limit in `scripts/measure.py` |
| **Interruptions** | The `architect` and the `judge` settle what you need not decide; your questions wait in files with a recommended option, and only independent work may continue before you answer; `loc-director` runs a course overnight and marks a question that need not stop it `Delivery: file-only`: it is put to you only when the other work has run out, and the course waits for the answer |
| **Review loops** | One review per plan, its findings fixed on tests; at most six rounds, three alone and three on the `architect`'s word, then the work closes and the rest waits in one file; the `judge` stops fixes the project does not need |
| **Tests you can trust** | Every plan has acceptance criteria you accepted; QA tests each with expected values from the criterion, never from the code, and compares the final tests with the plan's starting copy |
| **Across sessions** | Plans, decisions, questions and lessons in `loc/`; the open inbox and the installed plugin version are injected at every session start, resumed session, `/clear` and compaction, so a skill text an old session kept is replaced by the installed one |
| **Project knowledge** | Project facts live in your `CLAUDE.md` and `loc/PRD.md`, never in the skills, so the skills stay the same in every project |
| **Understanding the code** | Diagrams drawn from the code in plain words, on request, with a `file:line` behind every box |
| **Other tools** | The same skills build for OpenCode |

## Frontend projects

Tests prove that a page works, not that it looks good. masterskills has its own designer and critic, and a `## Frontend` section of your `CLAUDE.md` tells them about the project (`loc-init` fills it when it finds a user interface):

```markdown
## Frontend
UI check: sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/ui_check.py
Screenshots: on
References: on
Tokens: src/styles/tokens.css
Widths: 375, 768, 1440
Pages: index.html
Design plugin: none
```

With that section filled:

- **`loc-planning`** has you choose a visual direction for every new screen before the plan, from two or three options drawn from good pages on the same subject (`References: on`; Scrapling first, every page really fetched and its screenshot taken; the search uses only general words about the subject, and those pages give principles, never copied images or text). Each option is a real page in `loc/tmp/design/sketches/`, photographed at every width; the critic's verdict on each stays in `loc/state/divergent/`;
- **plans** start the first UI work with a milestone that sets up the section and the tokens file, and the review at the end runs `ui_check.py` on every changed page: horizontal scroll, cut-off text, contrast below WCAG AA, no visible focus, and raw colours or sizes outside the tokens file all fail it;
- **`loc-orchestrate`** builds those milestones with the `designer` agent (it plans the tokens, challenges its own plan against the generated look, then builds from the tokens), and at the end of the plan takes screenshots at every width and has the `design-critic` agent look at them; its findings go to `loc/state/<NNN>-findings.md` with the screenshot they were seen in; each changed screen goes to the To look at part of the plan's `U` file with its screenshots and a reference;
- **`loc-review`** runs the `design-critic` in full mode beside `rubber-duck` and `code-review`, and its findings go through the `judge` like the rest.

Screenshots and page checks need Playwright (`python -m pip install playwright`, then `python -m playwright install chromium`). Without it the plugin asks once; say no and it records `Screenshots: declined`, the critic judges from code and the `U` file names no images. The token check needs no browser.

An external design plugin is optional: name it in `Design plugin` and its review runs too. [pbakaus/impeccable](https://github.com/pbakaus/impeccable) has a deterministic slop detector; [Leonxlnx/taste-skill](https://github.com/Leonxlnx/taste-skill) adds art direction. An empty `## Frontend` means the project has no user interface, and nothing changes.

## Guards

Hooks apply wherever the plugin is enabled:

- **The skills' own commands run without a prompt.** A `Bash` command that is exactly one of the plugin's scripts, `date +<format>`, a move of one file from `loc/inbox/` to `loc/inbox/done/`, the deletion of the planner's note, or the CI status check (the list of runs and the log of a failed one) is allowed, and so are reads inside the plugin's own directory. Anything with `;`, `&&`, a pipe, a redirection or a `$` goes through the normal permission rules.
- **Writes stay in the project.** `Write`, `Edit` and `NotebookEdit` outside the project directory are denied, also in the directories of `permissions.additionalDirectories`. For `Bash` and `PowerShell`, redirections, `tee` and the common PowerShell write cmdlets are checked.
- **One CI check after a push.** In a project with `.github/workflows/`, every GitHub Actions run of the pushed commit is checked once; the log of a failed or timed-out one is split into single tests, and only a failure that no open file has becomes a `stuck` inbox file, one per run, with the run's address and the unchanged log lines. A known failure is one sentence naming the file that has it. A run still going is asked about again at the next session start, until all have finished, for at most a day.
- **Agents start only after their checks.** `agent_gate` denies the start of the `planner` or the `orchestrator` while the project's frame is missing, `loc/` is in an old format, a `PRD:` question the work depends on is open, or an unfinished `quick` of `loc-debug` is in `loc/inbox/`, also one that waits for your answer, and the `planner` until its input is a file you accepted: a brainstorm that is approved, or one made from your words where every decision quotes them. A `SendMessage` that resumes the planner is checked the same way, one that resumes the orchestrator for an unfinished `quick`. Each plan gets a new agent with a clean context: a message that hands a new plan to an agent of an earlier one is denied; within its plan the same agent goes on, fixes included.
- **No guessing.** Every decision of a brainstorm ends with the place in the code it rests on, ``(code: `src/app.py:184-190`)``, or `(code: none)`. Without it, or when the file or the lines do not exist, the brainstorm cannot be handed over as approved and the `planner` is denied. The planner then reads those lines and reports a wrong premise as the model's error, not yours.
- **Your guidelines change only on your word.** Changes to `loc/PRD.md` and `CLAUDE.md` are drafted in copies, each with the decision it follows from. `frame_draft.py` refuses a change without one, a removal or a rewrite that rests only on the model's assumption, and a change of the goal, core idea, scenarios or priorities that rests on an assumption or a review finding. The `architect` checks how the entries are written, the `judge` whether you accepted them; both files are then written after the plan has passed its gate, all or none (`document_update.py`): when a write fails, every document gets its original back, and the report says what still differs, where the original and the prepared text are and how to recover. Narrow exceptions need no plan: an answer to a question of a running plan, a document that contradicts the bug you reported to `loc-debug` (your words are the basis), and the first test command of a project that names none; an existing command is never replaced. You get at most five lines about it, and the plan keeps the old wording.
- **A new project starts with its brainstorm.** Nothing is set up until the brainstorm says what the project is, the `architect` and the `judge` have checked the drafts of `loc/PRD.md` and `CLAUDE.md`, and you agree to exactly those: when a draft or the brainstorm changes afterwards, `init_project.py --setup` refuses. What only you can say becomes one question file. Until then the setup waits in `loc/state/init.json`, which every session start reads out, so another session goes on where this one stopped. The write takes only the lines you or the `judge` accepted, word for word (`document_update.py apply --accepted`), all files or none. `skill_gate` refuses every skill of the plugin but `loc-init` and `loc-brainstorm` until the project is set up, and says which directory it checked; `loc-eval` needs no project, and in its directory only it runs.
- **No AI in commits.** A `git commit` whose message, author, trailer or message file holds any mention of AI is denied: a model or its maker, `Co-authored-by`, "generated with", a session link. The file name `CLAUDE.md` is no such mention. A commit you ask for outside a plan is made by `ad_hoc_commit.py`: every current change, new and deleted files too, in one commit, never a selection.

A deny from a guard wins over an allow. A managed setting that allows only managed hooks (`allowManagedHooksOnly`) turns these off.

## OpenCode

`opencode/build.py` translates the plugin for [OpenCode](https://opencode.ai) at install time: skills, a command per skill, agents with permissions, and the hooks as an OpenCode plugin (OpenCode has no Stop event, so the director's course is kept going when the main session goes idle). The agent gate runs on OpenCode's `task` too. On Windows, clone the repository and run `opencode-install.bat`: it always installs `origin/main`, built in a worktree under `tmp/`, whatever branch the clone has checked out; elsewhere run `python opencode/build.py --install`. Restart OpenCode afterwards. The install sets `experimental.subagent_depth` to 3 in `opencode.json`, because the plugin's agents start other agents and OpenCode forbids that by default; a value of your own stays. To work in one directory without the plugin, create an empty file `.masterskills-off` in it: rules, hooks, skills and agents are off at once, and on again when you delete the file.

What works as in Claude Code, by OpenCode's own means:

- **Agents go on.** A question to an agent that already ran goes on in the same session (`task_id`). A session that is gone is an error, never a silent new agent.
- **QA is independent.** `loc-qa` runs in its own agent, in a context of its own.
- **Long commands** run in the foreground with a timeout, which ends them with everything they started; OpenCode has no background commands.
- **The plugin's own commands run without approval**, also when your rules ask for every command: one of its scripts, started exactly as its skills write it. Any other command, or one with something added, still asks. A `deny` of yours wins. `opencode run` still prints that it was asked.
- **A hook that fails stops what it guards.** Without Python, or when a hook is missing, crashes, hangs or answers nonsense, the write, command, skill or agent is refused with the hook's name and the error. A plan's state file that could not be checked stops the next step until it is.
- **The write guard knows the shell and the patch.** It reads PowerShell as PowerShell, and a patch by the text it would leave, so sections marked `READ-ONLY FOR AI` and files outside the project are safe from both.
- **A typed `/loc-…`** is checked before the model is asked.
- **`code-review` takes the level `max`** too. It is one agent on your machine, not Claude Code's review.

**Slow models: raise the request timeout.** OpenCode cuts a single model request after 5 minutes by default. A reasoning model can think longer than that inside a review agent; the agent then returns an empty answer, and the gate counts it as a lost report and asks again. Give the provider you use a longer timeout in `~/.config/opencode/opencode.json` (milliseconds; `false` turns it off), then restart OpenCode:

```json
{
  "provider": {
    "opencode-go": { "options": { "timeout": 900000 } }
  }
}
```

Use your provider's id: the part before `/` in your `model` (`opencode-go/deepseek-v4.1-flash` → `opencode-go`). The install never changes this value.

## Tests

The whole suite, from the repository's root:

```
python -B -m unittest discover -s tests
```

It takes about half an hour on Windows, so run it in the background, or give the limit to whatever starts it: Windows' own `timeout` command is not a time limit and cannot start Python.

One file runs on its own with the repository on `PYTHONPATH`. In PowerShell:

```powershell
$env:PYTHONPATH = (Get-Location).Path
python -B tests/test_hooks.py
```

The tests of `py.sh` need `sh`, and the setups and checks of the scenarios need `bash`. Where there is none they are skipped, and the skip names the missing command. To run them on Windows, put Git's own first on `PATH`:

```powershell
$env:PATH = "C:\Program Files\Git\bin;C:\Program Files\Git\usr\bin;$env:PATH"
```

`SCENARIO_BASH` names a `bash` for the scenarios alone. Page checks need Playwright, and the OpenCode end-to-end tests need `opencode`.

## License

[MIT](LICENSE)
