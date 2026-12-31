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
2. Existing `loc/state/<NNN>.json` means **resume**: validate it (`sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/check_state.py loc/state/<NNN>.json`, exit `0` or fix it). `phase` `done` with `questions` left → §4 final-question handling, stop (no agent resume/§2); `phase` `done`: the plan is finished, say so and stop; `questions` left → §3; else step 3, then §2.
3. Run `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/check_plan.py --ready <plan>`. On non-zero or failed-gate status, or when an open `PRD:` `question` names this plan or its input in its `**Source:**`, **stop**: say why, point to `/masterskills:loc-planning`; no architect, no edits to the plan.
4. Create state with `"mode": "agent"` (`references/state.md`, Start value).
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
- `Status: stopped: …` → say what is missing in one line; giving it resumes from the state file.

Do no plan work and read no diffs here: the state file and report are the whole record.

## 3. Questions

The state's `questions` holds `{"file", "ask"}` entries, one per file (older runs: the plan U file's `## Questions`). Ask them all in one `AskUserQuestion` round, recommended first, named by file, letter and content. The U file's `## Errors` and `## To look at` are never asked: no work waits; report them.

Record each answer as core rule 8 says and run `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/inbox_owner.py --number <NNN> --director`; the hot file stays in `loc/inbox/`. This leaves `questions` and `next_action` unchanged and creates no `deferred` merely for rejecting the recommendation. Recording an answer never resumes the plan; report waiting; an unanswered question means no resume.

Only a later explicit `/masterskills:loc-orchestrate <NNN>` resumes it. When all questions were answered non-U before that invocation, it records their done paths in the plan's `## Resolution` and appends them to `next_action` (preserving its existing text; resolve old U names by number, no duplicates). With every path in both, it moves every answered file to `loc/inbox/done/` and clears `questions` only on that explicit resume. Then resume the same `orchestrator` with `SendMessage`: `Answers: <done paths>`, "continue from the same state file". Only a `SendMessage` that fails (the agent is gone) starts one fresh orchestrator as in §2, from the state file. Its report goes back to §2's list, with lost-report handling. Pass `Answers: <done paths>` in that fresh prompt too.

In a `loc-director` course the director goes on by that later invocation: never ask to continue. Until then a course does only independent work.

## 4. Report

The agent reports briefly in the user's language: commit, milestones, review/QA rounds, deviations, new inbox files, QA verdict with each acceptance criterion met, not met or for a person, every criterion `added in run`, plan U file contents, open `question` files and cost. After NOT APPROVED: the checkpoint sentence, word for word. No commit (`failed:`): the reason, the archived plan, the changes stay uncommitted; never commit it yourself. Then **"Judge: enough"**: numbered `enough` lines grouped by PRD point; "fix 2" goes to `loc-planning`. Rejecting an `added in run` criterion creates a `deferred` file (`next_number.py --type deferred … --by loc-orchestrate`) with the criterion and reason. Ask and record remaining questions as in §3; skipped or interrupted final questions stay saved, handled on later explicit invocation in §4 (no agent resume/§2). Once answered, remove that entry from `questions` in `loc/state/<NNN>.json`: an answer that requires a new plan stays non-U in `loc/inbox/` (sole hot input) for explicit `/masterskills:loc-planning <NNN>`; only a genuine no-further-work answer moves that answered file to `loc/inbox/done/`, records it in `## Resolution` and leaves no hot work item; the plan is done, so never back to §2.
