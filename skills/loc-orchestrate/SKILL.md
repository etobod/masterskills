---
name: loc-orchestrate
description: Use when the user asks to execute a plan from loc/inbox/ (e.g. "loc-orchestrate 018", "execute plan 018"), or to resume one that has a state file in loc/state/. Checks the plan, starts the orchestrator agent that builds its milestones one after another with no check between them and one QA step at the end, and asks the user its questions in one round.
argument-hint: "<plan number or file>"
---

# loc-orchestrate

Starts the `orchestrator` agent on `loc/inbox/NNN-plan-<topic>.md`. The agent builds the plan; this session only checks that it may start, asks the user what the agent could not decide, and reports. The main session's context then holds the start, the questions and the report, never the plan's work.

Run each command on its own, exactly as written: no `cd`, variables, `;` or `&&`, so the plugin's permissions cover it.

## 1. Start

Before anything else, the frame: `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/frame.py`; not `ok`: repair it as `${CLAUDE_PLUGIN_ROOT}/skills/loc-init/references/frame.md` says. Still not `ok`: stop, no state file, no agent.

1. `$ARGUMENTS` is a plan number or file in `loc/inbox/`. No argument: if `loc/state/` holds a file whose `phase` is not `done`, resume it; otherwise the first plan in `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/plan_queue.py` not `blocked`; no open plan: say so.
2. If `loc/state/<NNN>.json` exists, this is a **resume**: validate it (`sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/check_state.py loc/state/<NNN>.json`, exit `0` or fix it). `phase` `done`: the plan is finished, say so and stop. Otherwise, with `questions` left go to §3, else to step 3, then §2.
3. Run `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/check_plan.py --ready <plan>`. If it exits non-zero, the plan's status says the gate failed, or an open `PRD:` `question` names this plan or its input in its `**Source:**`, **stop**: say why, point to `/masterskills:loc-planning`; no architect, no edits to the plan.
4. Create the state file with `"mode": "agent"` (`references/state.md`, Start value).
5. Copy the tests: `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/test_baseline.py --plan <NNN>`.

## 2. Run the agent

Start it, and wait for its report:

```
Agent(subagent_type: "masterskills:orchestrator", prompt: "Plan: <plan path>
State: loc/state/<NNN>.json
Procedure: ${CLAUDE_PLUGIN_ROOT}/skills/loc-orchestrate/references/run.md")
```

Its report starts with `Status:` and ends with `End of report.` A lost report (empty, no end line) is asked for again from the same agent, up to 3 times (core rule 6a); still lost: stop and tell the user the run is lost at the state file's `next_action`, never start a second orchestrator on it.

- `Status: done` → §4.
- `Status: waiting: questions` → §3.
- `Status: stopped: …` → tell the user what is missing in one line; the run resumes from the state file once it is given.

Do not do the plan's work here, and do not read its diffs: the state file and the report are the whole record.

## 3. Questions

The state file's `questions` lists each matter, `{"file", "ask"}`. Each file is a `question` file with one question (an older run: the plan's U file, the matters of its `## Questions`). Ask them all in one `AskUserQuestion` round, with their options, the recommended option first, named by file, letter and content (`088 A: finish the entry`). The U file's `## Errors` and `## To look at` are never asked: no work waits for them; the report names them.

Record each answer as core rule 8 says: under `## Resolution`, the file moved to `loc/inbox/done/`; a U file moves there only once every point of it has an answer. An answer other than the interim option is also a `deferred` file. Then set `questions` to `[]` and `next_action` to what follows the answers, and resume the same `orchestrator` with `SendMessage`: the answered files, and "continue from the state file". Only a `SendMessage` that fails (the agent is gone) starts one fresh orchestrator as in §2, from the state file. Its report goes back to §2's list, a lost one handled there.

In a `loc-director` course the director goes on after the answers: never ask to continue.

## 4. Report

The agent's report, in the user's language and briefly: the commit, the milestones built, the review and QA rounds, deviations, new inbox files, the QA verdict with each acceptance criterion met, not met or for a person, every criterion `added in run`, the plan's U file with what it holds, each open `question` file, the cost line. Then **"Judge: enough"**: its numbered `enough` lines, grouped by PRD point; "fix 2" goes to `loc-planning`. The user rejecting an `added in run` criterion: a `deferred` file (`next_number.py --type deferred … --by loc-orchestrate`) with that criterion and their reason. Questions the agent left at the end (`questions` not empty) are asked first, in one round, and recorded as in §3 without the resume, then `questions` set to `[]`; the plan is done, so never back to §2.
