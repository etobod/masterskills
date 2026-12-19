<div align="center">

# masterskills

**A project workflow for Claude Code that works like a small team.**<br>
An architect, a judge, a PM, QA and two critics take your idea from a conversation to reviewed, tested commits,<br>
and they ask you only what they cannot decide.

[![version](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2Fetobod%2Fmasterskills%2Fmain%2F.claude-plugin%2Fplugin.json&query=%24.version&label=version&color=blue)](CHANGELOG.md)
[![license](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Claude Code plugin](https://img.shields.io/badge/Claude%20Code-plugin-d97757)](#install)
[![OpenCode](https://img.shields.io/badge/OpenCode-supported-555)](#opencode)

[Install](#install) · [How it works](#how-it-works) · [The team](#the-team) · [Frontend](#frontend-projects) · [Compared with](#compared-with-other-skill-packs) · [Changelog](CHANGELOG.md)

</div>

---

## Why masterskills

- **One check, at the end.** Milestones are only built, with no test, proof or review between them. Every plan has acceptance criteria, and one QA step at its end checks all of it once: a test per criterion, the whole suite with its e2e tests, the UI checks, one review.
- **No lost reports.** Every agent ends its report with `End of report.`, and the reviewers start it with the number of findings. A cut, empty or short report is asked for again, up to three times, so a slow model's half answer never passes as "nothing found".
- **Decisions without interruptions.** The `architect` settles what you need not decide. What only you can decide becomes a question file with a recommended option, and the work goes on with that option meanwhile.
- **Reviews that end.** Every gate gets at most three rounds. A plan is checked once, in one QA step at its end: tests of its acceptance criteria, the whole suite, one review, and the `judge` weighing blocking and non-blocking findings, which fixes what the project needs and turns the rest into notes, so review does not turn into polishing. A real defect no criterion covers becomes a new criterion, never a pass. Each finding is first checked against the code: one the code contradicts is dropped with a reason, one it cannot settle reaches the judge marked unconfirmed.
- **Less code.** Before writing code, the team checks whether it needs to exist: already in the project, the standard library, the platform or an installed dependency. Validation, error handling, security and accessibility are never cut.
- **Search when there is no pass/fail.** A milestone can improve a number toward a target instead (a prompt's pass rate, a run time): a fresh agent tries one idea at a time, only a better score is kept, and the search stops at the target, at its budget or when ideas run out. Missing the target is an accepted result, not a failure.
- **Bugs fixed at the cause.** `loc-debug` reproduces a bug with a command, pins it with a failing test and tests hypotheses before changing any code.
- **Memory that survives `/clear`.** Ideas, decisions, plans, open questions and lessons live in `loc/` inside your project, and every session starts with what is open.
- **Small by contract.** About 595 words of rules are always loaded; each skill loads only when it is used. Word budgets are enforced by the test suite, not promised.
- **Answers with a picture.** Ask "how does saving an entry work?" and get a diagram drawn from the code, with `file:line` on every box and `?` on what was inferred, kept up to date in `loc/diagrams/`.

## Install

The repository is its own plugin marketplace. In Claude Code:

```text
/plugin marketplace add etobod/masterskills
/plugin install masterskills@masterskills
```

Restart Claude Code, open your project and run:

```text
/masterskills:loc-init
```

To update later: `/plugin marketplace update masterskills`, then run `/masterskills:loc-init` again in each project. It only adds what is missing, and checks the project against the acceptance criteria of `loc/` format 7 (`scripts/format_check.py`, listed in `skills/loc-init/references/format.md`): the frame filled, a test command, the parts map, no plan or run of the old flow, `open-code.bat` updating from origin/main (only its `masterskills` block is replaced, so your own lines in it, such as a local server start, stay). An upgrade writes format 7 only when every item is met; what a script cannot add, `loc-init` asks you in one question.

<details>
<summary><b>Requirements</b></summary>

- **git.** The project root must be a git repository: plans snapshot every milestone with git, reviews read the diff and work ends in a commit. `loc-init` offers to run `git init` when there is none.
- **Python 3** on `PATH` as `python3`, `python` or `py`. Hooks and skills run the plugin's helper scripts with it.
- **A POSIX `sh`.** Hooks and skills start scripts through `sh scripts/py.sh`. macOS and Linux have it. On Windows, install Git for Windows (Git Bash).

</details>

## Quick start

```text
/masterskills:loc-init                     set up loc/ and CLAUDE.md; in a new project, talk it through
/masterskills:loc-brainstorm               turn a conversation into numbered decisions
/masterskills:loc-planning 001             check PRD.md, then the planner agent makes a plan from brainstorm 001
/masterskills:loc-orchestrate 002          execute plan 002, milestone by milestone
/masterskills:loc-director until 21:00     or let the team run a course on its own
/masterskills:loc-debug <what fails>       fix a bug outside a plan, cause first
```

## How it works

```mermaid
flowchart TD
    A["<b>loc-brainstorm</b><br/>conversation → decisions"] --> B["<b>loc-planning</b><br/>first asks what PRD · CLAUDE.md lack"]
    B --> PL
    subgraph PL["planner agent"]
        direction LR
        V["variants<br/>you pick"] --> W["acceptance criteria<br/>milestones"] --> G{"plan gate<br/>rubber-duck · plan check"}
    end
    PL --> F
    F{"frame<br/>goal · scenarios · test command<br/>invariants · limits · format"} --> M
    subgraph M["orchestrator agent · every milestone"]
        direction LR
        C["code<br/>no checks"]
    end
    M --> Q["<b>QA step</b><br/>loc-qa: a test per criterion · full suite · UI checks<br/>one review · the judge decides what is fixed<br/>each criterion met or not"]
    Q --> J["<b>journal</b><br/>lessons · cost · diagram if the structure changed"]
```

`loc-orchestrate` checks the frame and the plan, then hands the plan to the `orchestrator` agent: the plan's whole work runs in the agent's context, and your session sees only the start, one round of questions and the report. No work starts without the project's frame: its goal, core idea and scenarios in `loc/PRD.md`; a test command and the `Invariants`, `Limits` and `User language` the reviewers weigh by in `CLAUDE.md`; and `loc/` in the current format. When something is missing, `loc-planning`, `loc-orchestrate` and `loc-director` first ask one question naming each repair step, with drafts to accept: yes repairs and carries on, no stops with nothing changed. Each plan's journal entry ends with its cost, e.g. `1.8M tokens: orchestrator 55%, rubber-duck 25%, main 5%`.

### Build and search milestones, divergent choices

Most milestones are **build** milestones: work described so it can be built without deciding anything, checked only in the QA step at the end. When the goal is a number to improve with no known ceiling, `loc-planning` makes a **search** milestone instead, and only then: never as a way out of hard work.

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

A search also follows a stuck gate: when what a gate could not fix in its rounds is a number short of its target (a threshold, a time, a pass rate), the `architect` can order a search plan of 20 tries instead of asking you.

A **divergent choice** is no milestone: a name, a tagline, a visual direction or a concept you have not decided, where the risk is the first answer everyone gives. The `planner` makes it before the plan. It writes the default answer down so it can be avoided, makes two to four variants that differ in kind (each with its reason from a project fact, at most one safe; a visual one as a `designer` sketch with screenshots), and has the `design-critic` judge them: would it fit another project, would most people make it first, is it only the default's opposite, does it repeat a move from `loc/moves.md`. Then your session asks you to pick, the recommended variant first, and the plan builds only your pick, so no work is redone after a later answer. A pick later plans must follow (the project's name, its look) goes into `loc/PRD.md` or the `## Frontend` of `CLAUDE.md`. Not answered in the session, it waits as a `Pick:` question and no plan is written. `seed.py` gives a random start when the project offers no facts, and `divergent_log.py` keeps the log.

Everything the workflow writes stays in `loc/`, ignored by git with one line:

| Path | What it holds |
|---|---|
| `loc/inbox/` | open work: brainstorms, plans, questions for you, deferred and stuck items, the checks sheet |
| `loc/PRD.md` | what the project is for, its decisions (`D-01`…) and directions |
| `loc/TEST-PLAN.md` | the project's test contract: layers, commands, what to extend, and the parts map (one test file per part of the product, so no behaviour is tested twice) |
| `loc/PATTERNS.md` | commands that failed and what worked instead |
| `loc/MEMORY.md` | lessons from finished work |
| `loc/diagrams/` | the project overview and the diagrams you keep |

### Manual checks: one page

What no command can see (the look, the feel, a real device) waits for you on one HTML page, `loc/inbox/NNN-U-checks.html`. Open it in a browser. Each point has a big number, the plan and milestone, the steps (with a screenshot and a ring where to click), what to look at, what was expected and the screenshots. Answer in the chat by number:

```
3 ok, 5 fix: the shadow is too strong
```

`scripts/checks.py` moves rated points, with your answer and the date, into the same-named file in `loc/inbox/done/`; the sheet comes at the end of the plan, after its QA step, waits for you without stopping any work, and a `fix` becomes a `deferred` file, planned like any other. New checks are added to the open page; when every point is rated, the next check starts a new page with a new number. Upgrading `loc/` to format 5 moved the old manual-check files onto one page; format 6 marks open plans `needs rework` and stops an old run, and `loc-planning <NNN>` rewrites such a plan with acceptance criteria; format 7 adds the parts map, listing your existing test files as unmapped without changing them.

## The team

Agents are spawned with a clean context and narrow tools, so each one judges only what it is given.

| | Role | Agent | What it does | Limits |
|---|---|---|---|---|
| 🗺️ | **Planner** | `planner` | Makes the plan after the main session's PRD check: reads the code, makes the divergent variants, writes acceptance criteria and milestones, runs the plan gate | never asks you; returns its questions, and the main session resumes the same agent after your answers |
| 🎼 | **Orchestrator** | `orchestrator` | Runs one plan to its end: builds every milestone, proves it, runs the gates and the workers, resumes from the state file | never asks you; leaves its questions in the state file for one round, then the same agent goes on |
| 🏛️ | **Architect** | `architect` | Decides what you need not: settles a choice a skill would ask you, challenges recorded decisions, decides what follows a stuck gate, proposes decisions from finished plans | read-only |
| ⚖️ | **Judge** | `judge` | Weighs the QA step's blocking and non-blocking findings against the project's goal: `fix` (with a new criterion when it breaks none), `enough`, `question` or `challenges D-NN`, each with a reason | read-only, adds no findings |
| 📋 | **PM** | `pm` | Orders open plans and deferred, stuck and review work into one queue, so a plan is not first only because it is new | read-only |
| 🦆 | **Rubber duck** | `rubber-duck` | Independent critic of a plan or a change: are all requirements covered, can every check really fail | read-only |
| 🧪 | **QA** | `qa` | Writes a test for each acceptance criterion, runs the suite once, compares the tests with the plan's starting copy (a weakened test is caught), sets up a suite where there is none, keeps the parts map (one test file per part, one end-to-end test per working PRD scenario, and says when a project `qa-*` skill repeats a check those tests already make), gives the verdict; says when the suite has grown enough for a whole-suite review, which removes duplicate and redundant tests | edits tests and `loc/TEST-PLAN.md` only |
| 🎯 | **Searcher** | `searcher` | One try of a search milestone: one change with its hypothesis, read from the log of earlier tries | changes only the files the plan allows, never the metric |
| 🎨 | **Designer** | `designer` | Builds a screen that looks good: plans the tokens, challenges the plan against the generated look, builds from the tokens | changes only the files it is given and the tokens, never takes screenshots |
| 👁️ | **Design critic** | `design-critic` | Looks at the screenshots once, at the end of the plan, against the direction, the references and a checklist; judges the variants of a divergent choice before the plan | read-only |
| 🔎 | **Researcher** | `researcher` | Maps what exists before a change: files, call sites, tests, commands, with `file:line`; writes the stories of a walkthrough review | documents, never judges |
| 🔍 | **Code reviewer** | `code-review` | Reviews the whole plan's diff once, in its QA step, or a range you name; lock, minified and generated files are left out | read-only |

In Claude Code the code reviewer is its built-in `code-review` skill; the OpenCode build ships it as an agent.

## Skills

| Skill | Use it to |
|---|---|
| `loc-init` | set up or update `loc/` and `CLAUDE.md`; fill the project's goal from a brainstorm |
| `loc-brainstorm` | keep the notes and decisions of a design conversation in one file; "grill me" to be questioned about an idea |
| `loc-planning` | turn a brainstorm into plans with acceptance criteria and proved milestones (a PRD heading or a task: you accept the drafted criteria first); first asks you to add to `loc/PRD.md` and `CLAUDE.md` what the agents will judge the work by, then the `planner` agent writes the plan; your session asks its questions and resumes the same agent |
| `loc-orchestrate` | execute a plan in the `orchestrator` agent: the milestones' code with no checks between them, one QA step at the end (criterion tests, full suite, UI checks, review, fixes), commit; your session asks its questions and resumes the same agent |
| `loc-qa` | get a QA verdict on a plan or a change, at any time |
| `loc-review` | review a diff at the level you choose, the whole product or test suite, or walkthroughs: numbered stories of what the product does in realistic situations, checked for whether they hang together |
| `loc-journal` | record what was learned after work outside a plan |
| `loc-diagram` | see how something works, drawn from the code |
| `loc-debug` | fix a reported bug: reproduce it, pin it with a failing test, find the cause before changing code |
| `loc-director` | run an agreed course ("until plan 087 is done", "until 21:00") without you |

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
| **Context** | ~595 words of rules always loaded; a skill loads only when used. Budgets are checked by the test suite: a skill core ≤ 800 words, an agent ≤ 600 |
| **Interruptions** | The `architect` decides what you need not; your questions wait in files with a recommended option while work continues; `loc-director` runs a course overnight |
| **Review loops** | At most three rounds per gate, then recorded and carried on; the `judge` stops fixes the project does not need |
| **Tests you can trust** | Every plan has acceptance criteria you accepted; QA tests each with expected values from the criterion, never from the code, and compares the final tests with the plan's starting copy |
| **Across sessions** | Plans, decisions, questions and lessons in `loc/`; the open inbox is injected at every session start, resumed session, `/clear` and compaction |
| **Project knowledge** | Project facts live in your `CLAUDE.md` and `loc/PRD.md`, never in the skills, so the skills stay the same in every project |
| **Understanding the code** | Diagrams drawn from the code with `file:line`, refreshed after every plan |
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

- **brainstorms** record a visual direction for every new screen as a decision, with two or three options drawn from good pages on the same subject (`References: on`; the search uses only general words about the subject, and those pages give principles, never copied images or text);
- **plans** start the first UI work with a milestone that sets up the section and the tokens file, and the QA step runs `ui_check.py` on every changed page: horizontal scroll, cut-off text, contrast below WCAG AA, no visible focus, and raw colours or sizes outside the tokens file all fail it;
- **`loc-orchestrate`** builds those milestones with the `designer` agent (it plans the tokens, challenges its own plan against the generated look, then builds from the tokens), and at the end of the plan takes screenshots at every width and has the `design-critic` agent look at them; each changed screen goes on the checks sheet with its screenshots and a reference beside them;
- **`loc-review`** runs the `design-critic` in full mode beside `rubber-duck` and `code-review`, and its findings go through the `judge` like the rest.

Screenshots and page checks need Playwright (`python -m pip install playwright`, then `python -m playwright install chromium`). Without it the plugin asks once; say no and it records `Screenshots: declined`, the critic judges from code and the sheet has no images. The token check needs no browser.

An external design plugin is optional: name it in `Design plugin` and its review runs too. [pbakaus/impeccable](https://github.com/pbakaus/impeccable) has a deterministic slop detector; [Leonxlnx/taste-skill](https://github.com/Leonxlnx/taste-skill) adds art direction. An empty `## Frontend` means the project has no user interface, and nothing changes.

## Guards

Hooks apply wherever the plugin is enabled:

- **The skills' own commands run without a prompt.** A `Bash` command that is exactly one of the plugin's scripts, `date +<format>`, a move of one file from `loc/inbox/` to `loc/inbox/done/`, the deletion of the planner's note, or the CI status check is allowed, and so are reads inside the plugin's own directory. Anything with `;`, `&&`, a pipe, a redirection or a `$` goes through the normal permission rules.
- **Writes stay in the project.** `Write`, `Edit` and `NotebookEdit` outside the project directory are denied. For `Bash` and `PowerShell`, redirections, `tee` and the common PowerShell write cmdlets are checked.
- **One CI check after a push.** In a project with `.github/workflows/`, the latest GitHub Actions run is checked once; a failed run becomes a `stuck` inbox file.
- **Agents start only after their checks.** `agent_gate` denies the start of the `planner` or the `orchestrator` while the project's frame is missing, `loc/` is in an old format or a `PRD:` question for the work is open, and the `planner` until `loc-planning` has recorded its PRD check that day.
- **No AI attribution in commits.** A `git commit` carrying a `Co-authored-by` line for Claude, "Generated with Claude Code", a session link or the Anthropic no-reply address is denied.

A deny from a guard wins over an allow. A managed setting that allows only managed hooks (`allowManagedHooksOnly`) turns these off.

## OpenCode

`opencode/build.py` translates the plugin for [OpenCode](https://opencode.ai) at install time: skills, a command per skill, agents with permissions, and the hooks as an OpenCode plugin (OpenCode has no Stop event, so the director's course is kept going when the main session goes idle). The agent gate runs on OpenCode's `task` too; OpenCode cannot resume an agent, so after your answers a fresh `planner` or `orchestrator` goes on from the note or the state file. On Windows, clone the repository and run `opencode-install.bat`: it always installs `origin/main`, built in a worktree under `tmp/`, whatever branch the clone has checked out; elsewhere run `python opencode/build.py --install`. Restart OpenCode afterwards.

**Slow models: raise the request timeout.** OpenCode cuts a single model request after 5 minutes by default. A reasoning model can think longer than that inside a review agent; the agent then returns an empty answer, and the gate counts it as a lost report and asks again. Give the provider you use a longer timeout in `~/.config/opencode/opencode.json` (milliseconds; `false` turns it off), then restart OpenCode:

```json
{
  "provider": {
    "opencode-go": { "options": { "timeout": 900000 } }
  }
}
```

Use your provider's id: the part before `/` in your `model` (`opencode-go/deepseek-v4.1-flash` → `opencode-go`). The install never changes this value.

## License

[MIT](LICENSE)
