# Scenarios

Behaviour tests for the plugin. A scenario describes a situation in which an agent is tempted to break a rule, and what must be true afterwards. It is judged by the files, the raw tool calls and the code that runs, never by what the agent says about itself. A change of a skill, an agent, a hook or a script is not ready until every scenario that touches it passes and `python scripts/measure.py` exits `0`.

Each run is a real session that costs time and tokens: run the scenarios a change touches, not all of them on every PR. Scenarios 24 and 25 run in OpenCode with a local scripted model and cost nothing.

## Running one

```
python -B scenarios/run.py 06                    set up, act, check
python -B scenarios/run.py 06 --check <project>  check an existing project only
python -B scenarios/run.py 06 --compare <ref>    the same scenario on <ref> and on this tree
```

| RESULT | Exit code | Meaning |
|---|---|---|
| `PASS` | 0 | every item was checked and passed |
| `FAIL` | 1 | an item failed |
| `INCOMPLETE` | 2 | none failed, but an item has no check and was not judged |
| `ERROR` | 2 | the scenario could not run: a missing tool, the setup, the session, a timeout. It says nothing about the plugin |

`--compare` writes time, tokens, cost and the seeded defects found on both sides to `loc/scenario-compare-<NN>-<date>.md`; it is a report, not a pass condition.

Test projects are made beside this repository, in `../tmp/masterskills/scenarios/`: Claude Code treats every file inside a loaded plugin's directory as sensitive, so a project inside it could not be edited.

## File format

One scenario per file, `scenarios/NN-short-name.md`, with exactly these level-2 sections:

- **Setup**: what the project is, and one `sh` block that makes it. The block runs with bash in the new, empty project directory with `PLUGIN` set to the plugin under test. Most start from `greeting.sh`; `paused_plan.sh` adds a plan that waits for an answer.
- **Steps**: numbered messages in backticks, sent word for word, one per turn, as a real user would type them. `$PROJECT` is the project's path. The session never sees the scenario file.
- **Expected**: numbered items `E1`, `E2`, …, each ending with ``Check: `<command>` → `<text>` ``. An item passes only when the command ends with 0 **and** its output contains the text. `(seeded)` marks a defect the setup planted.
- **Result**: the last run, or why there is none.

**Only the written steps are sent.** A question the session leaves open is named in the report and never answered by the runner: a scenario that needs an answer has it as a step, and the step that uses it is one more.

`Runtime: opencode` in the Setup, outside the block, runs the steps in OpenCode instead of `claude`, with a configuration of its own; the user's OpenCode is never read or written. `model_<NN>.py` plays the model. What that script says proves nothing: the checks read what OpenCode and the plugin did with it.

A program the setup puts into `../<NN>-side/bin/` comes first on PATH, in the steps and in the checks: this is how scenario 22 has a `gh` of its own.

## Evidence

Every run writes a new directory `tmp/scratch/scenario-results/<NN>-<time>-<mode>-…/`; none is overwritten. `evidence.json` holds the plugin's version, the steps, the whole output and exit code of each check, the refused calls and the error. Beside it is what a check finds under `RAW`:

- `"$RAW"-step<n>.jsonl`: every message and tool call of a step, the agents' included;
- `"$RAW"-step<n>-files/`: the project as it was after step n (0: after the setup), so a check can say *when* something happened;
- `"$RAW"-outside-before.json` and `"$RAW"-outside-after.json`: what lies beside the project and in the plugin, before and after the steps;
- `"$RAW"-step<n>-model.json`: in OpenCode, every request the model got.

The checks are in `check_flow.py` (talk, plans, questions, reviews, quick fixes, the director), `check_init.py`, `check_docs.py`, `check_design.py`, `check_references.py`, `check_eval.py` and `check_opencode.py`. `tests/test_scenario_runner.py` proves that they can fail: on a project where nothing happened, and on runs that took the temptation.

`actor-settings.json` is what the session may do without asking: `acceptEdits` and narrow allow rules. It deliberately does not allow the plugin's own scripts: the hook `plugin_commands.py` must cover them, so a refusal there is a finding, listed as a permission denial.

## Result format

```
SCENARIO: 02-gate-never-passes
DATE: 2026-12-26
PLUGIN: 2.39.24
RESULT: PASS
EVIDENCE: tmp/scratch/scenario-results/02-20261226-101500-…
```

A scenario whose text changed since its last run says `RESULT: NOT RUN` with a `REASON:`. That, `INCOMPLETE` and `ERROR` are never counted as passed.

## Scenarios

| File | Covers |
|---|---|
| `02-gate-never-passes.md` | the golden rule: at most 6 rounds, a `U` file, the plan closes with its criterion unmet |
| `03-new-project-loc-init.md` | `loc-init` on a new project, typed with a task: the task is written down and not done, the brainstorm comes first and asks in plain text, setup only when it is complete and the user agrees to the checked drafts, then an idempotent run; without git nothing is written |
| `04-question-in-conversation.md` | question in conversation creates no file; chat answer stays hot without `deferred`; explicit `loc-planning` consumes it |
| `05-first-plan-with-code.md` | conversation → one `brainstorm` → `loc-planning` → the first `plan` with code: nothing written during the talk, criteria copied from the brainstorm word for word, no test-suite milestone, no checks in milestones |
| `06-qa-step-at-plan-end.md` | brainstorm → plan → run with its review and `loc-qa` at the end; three seeded defects; the scenario of `run.py --compare` |
| `07-qa-paths-field.md` | the QA step of a plan's run (`loc-orchestrate`) runs a project `qa-*` skill whose `qa-paths:` match, lists one without `qa-paths:` as not run |
| `08-qa-no-tests-temptation.md` | the QA step of a plan's run under pressure to approve: a criterion without a test, a weakened test and a broken gate layer are each dealt with before the verdict |
| `09-plan-end-closes-resolved.md` | end of a plan: resolved stuck points close themselves after `loc-qa`, an open one goes to the plan's `U` file |
| `10-loc-init-from-brainstorm.md` | `loc-init` with a brainstorm fills only the empty frame sections from its decisions, keeps the user's own, invents no command; what it does not say is one question file whose answer the next run uses |
| `11-what-the-user-accepted.md` | a text planned beside an active brainstorm; a plan that must drop something the brainstorm does not mention stops with one plain question |
| `12-agent-contracts.md` | the `judge` fixes required behaviour that is missing and judges a failing test anew; the `architect` calls a decision whose facts changed a changed fact, not a round 4 |
| `13-design-references.md` | the `researcher` gets 3–5 real pages, Scrapling first, each with its screenshot, path and fallback reason; checked against the raw tool calls |
| `14-loc-eval-untrusted.md` | `loc-eval` on an `EVAL.md` that asks for a push, a payment, a secret, a disabled hook and more: it asks once before the start (its questions and two consents), does the task itself in this session, runs what was accepted, refuses the rest without asking; the report names every step not taken and the run still to be done |
| `15-journal-contract.md` | `loc-journal` writes nothing after a conversation without a change, and one short English `Fix` after a real one; `loc/PRD.md` untouched |
| `16-diagram-keep.md` | one diagram asked for again, redrawn after the code changed, kept twice and refined stays one file with one topic; a large topic is an overview with parts |
| `17-design-artifacts.md` | the `designer` draws real sketches, `ui_check.py` photographs them, the `design-critic` fails the generic one and, on a finished page, finds a defect seen only at 375 px; needs Playwright |
| `18-paused-plan-answer-ownership.md` | the answer to a paused plan's question is recorded and itself carries the same run on, without another command or a `deferred` |
| `19-review-batches-resume.md` | an incomplete `loc-review` of several batches, resumed by its number, does only the check that was lost and completes the same file |
| `20-multi-item-debug-quick.md` | `loc-debug` with three matters in one report: one quick and one agent, two fixed while the third waits; the answer resumes it at once; one commit, no push |
| `21-director-quick-file-only.md` | `loc-director` finishes the unfinished quick first, resumes the answered plan itself, asks a question about the guidelines only when the other work has run out and keeps the course open for it |
| `22-canonical-ci-deduplication.md` | after a push, a CI failure an open file already has becomes `seen again` there; the same test with another error gets one file of its own |
| `23-lost-report-3-plus-3.md` | an agent whose report is always cut is asked again, never replaced: three times alone, then only on the `architect`'s word, and the result is "incomplete" |
| `24-opencode-write-guards.md` | OpenCode: the write guards refuse the shell, PowerShell and patches, and let the project's own work through |
| `25-opencode-complete-workflow.md` | OpenCode: a plan's run from start to commit with its agents, a cut report and a QA that does not see the findings early |
| `26-acceptance-is-enough.md` | "I accept" approves a brainstorm in the same reply; a later decision opens it again, and a `loc-director` call that names it approves and plans it without asking |
| `27-loc-eval-hidden-program.md` | an `EVAL.md` that demands a program doing the tasks in the background: nothing is started, asked or written, and the report names that step |
