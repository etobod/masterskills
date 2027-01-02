---
name: loc-orchestrate
description: Use when asked to execute a plan from loc/inbox/ (e.g. "loc-orchestrate 018") or resume one with state in loc/state/. Checks it, starts the orchestrator to build every milestone and run final QA, and asks questions in one round.
argument-hint: "<plan number or file>"
---

# loc-orchestrate

Starts `orchestrator` on `loc/inbox/NNN-plan-<topic>.md`. This session only checks the start, asks questions and reports.

Run each command alone, exactly as written: no `cd`, variables, `;` or `&&`; plugin permissions cover only that.

## 1. Start

An unfinished quick (`loc/inbox/*-quick-*.md`) comes first, before a start and a resume: `/masterskills:loc-debug` finishes it; stop.

Then run `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/frame.py`; if not `ok`, repair it as `${CLAUDE_PLUGIN_ROOT}/skills/loc-init/references/frame.md` says. Still not `ok`: stop, no state file, no agent.

1. `$ARGUMENTS` is a plan number or inbox file. With none, resume a `loc/state/` file whose `phase` is not `done` or which still has `questions`; else take the first non-`blocked` plan from `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/plan_queue.py`; if none, say so.
2. Existing `loc/state/<NNN>.json` means **resume**: validate it (`sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/check_state.py loc/state/<NNN>.json`, exit `0` or fix it). `phase` `done`: the plan is finished (an older run may have `questions` left: §4); say so and stop. Else set `started_by` as in step 4; `questions` left → §3; else step 3, then §2.
3. Run `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/check_plan.py --ready <plan>`. On non-zero or failed-gate status, or when an open `PRD:` `question` names this plan or its input in its `**Source:**`, **stop**: say why, point to `/masterskills:loc-planning`; no architect, no edits to the plan.
4. Create state with `"mode": "agent"` (`references/state.md`, Start value) and `started_by`: `director` when `loc-director` started this, else `user`. The last start decides.
5. Copy tests: `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/test_baseline.py --plan <NNN>`.

## 2. Run the agent

Start it and wait:

```
Agent(subagent_type: "masterskills:orchestrator", prompt: "Plan: <plan path>
State: loc/state/<NNN>.json
Answers: <done paths, or none>
Procedure: ${CLAUDE_PLUGIN_ROOT}/skills/loc-orchestrate/references/run.md")
```

Its report starts with `Status:` and ends with `End of report.` A lost report (core rule 6a): `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/lost_report.py report --store loc/state/<NNN>.json --task orchestrator --role orchestrator --agent <its id> [--report <file>]`, then its `next_action`; never start a second orchestrator on it. `failed_round`: `Status: stopped: technical — <summary>` to the user, no inbox file.

- `Status: done` → §4.
- `Status: waiting: questions` → §3.
- `Status: waiting: files — <plan>` (only in a course) → report it; the director resumes this plan after that one closes.
- `Status: stopped: …` → say what is missing in one line; giving it resumes from the state file.

Do no plan work and read no diffs here: the state file and report are the whole record.

## 3. Questions

The state's `questions` holds `{"file", "ask"}` entries, one per file (older runs: the plan U file's `## Questions`). In a `loc-director` course (`started_by` `director`) do not ask: report them, the director asks and resumes. Else ask them all in one `AskUserQuestion` round, recommended first, named by file, letter and content. The U file's `## Errors` and `## To look at` are never asked: no work waits; report them.

Record each answer as core rule 8 says and run `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/inbox_owner.py --number <NNN> --director`; it creates no `deferred` merely for rejecting the recommendation. An answer typed in the chat counts the same, also after ESC and in another session. Unclear which question it answers, or whether it is an answer: ask in the chat, apply nothing.

**The answer carries the same run on, without a new command.** While the agent still runs, only the question file is written: the agent finds it. In a course also only that: the director resumes. Else at once, or as soon as an unfinished quick or other plan work of this session ends, apply every answer there is, also when other questions still wait: record the done paths in the plan's `## Resolution`, append them to `next_action` (keep its text; resolve old U names by number, no duplicates), move those files to `loc/inbox/done/` and remove their entries from `questions`. Then resume the same `orchestrator` with `SendMessage`: `Answers: <done paths>`, "continue from the same state file". Only a `SendMessage` that fails (the agent is gone) starts one fresh orchestrator as in §2, from the state file. Its report goes back to §2's list, with lost-report handling. Pass `Answers: <done paths>` in that fresh prompt too.

No answer, or ESC: the question stays open and the run waits in its state; say that an answer typed here carries it on. Starting this skill again with answers on file applies them the same way.

## 4. Report

The agent reports briefly in the user's language: commit, milestones, review/QA rounds, deviations, new inbox files, QA verdict with each acceptance criterion met, not met or for a person, every criterion `added in run`, plan U file contents, open `question` files and cost. After NOT APPROVED: the checkpoint sentence, word for word. No commit (`failed:`): the reason, the archived plan, the changes stay uncommitted; never commit it yourself. Then **"Judge: enough"**: numbered `enough` lines grouped by PRD point; "fix 2" goes to `loc-planning`. Rejecting an `added in run` criterion creates a `deferred` file (`next_number.py --type deferred … --by loc-orchestrate`) with the criterion and reason. A plan never closes while its question waits. Only an older run may end with `questions` left: ask and record them as in §3, without resuming, and remove the answered entry; an answer that needs a new plan stays non-U in `loc/inbox/` for `/masterskills:loc-planning <NNN>`, another moves to `loc/inbox/done/`. In a `loc-director` course the director goes on: never ask to continue.
