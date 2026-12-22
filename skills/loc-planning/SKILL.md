---
name: loc-planning
description: Use when the user asks for a plan, or to turn a brainstorm, review, deferred item, stuck gate, answered question or PRD fragment into one (e.g. "loc-planning 004", "make a plan from the brainstorm"). Checks the frame and the PRD with the user, then starts the planner agent that writes a plan with milestones and acceptance criteria to loc/inbox/ and gates it; asks the user its questions in one round. Never executes the plan.
argument-hint: "<inbox number or file | PRD fragment | task text>"
---

# loc-planning

Starts the `planner` agent on an input. The agent reads the code, writes `loc/inbox/NNN-plan-<group>-<difficulty>-<topic>.md` and gates it; this session checks that planning may start, asks the user what the agent could not decide, and reports.

**Do not execute the plan, do not change code, do not write the plan here.** Do the steps in order; none is optional.

Run each command on its own, exactly as written: no `cd`, variables, `;` or `&&`, so the plugin's permissions cover it.

## 1. Input

`$ARGUMENTS` is one of:

- **An inbox number or file**: `brainstorm`, `review`, `deferred`, `stuck`, or a `question` that already has an answer under `## Resolution`. The number is enough; find the file in `loc/inbox/`, an answered question in `loc/inbox/done/`.
- **A fragment of `loc/PRD.md`**, named by its heading.
- **Plain text**: the task itself; `fix N`: the N-th `enough` line of the last report.
- **A plan marked `**Status:** needs rework (format 6)`**: the plan's number. The planner reworks it into a new plan and closes the old one.

An answered `PRD:` or `Pick:` question whose `**Source:**` is not a plan is planned from that input. Its key is the `key <key>` its `**Source:**` names, else the number of that input, never the question's own. No argument: if `loc/inbox/` has exactly one `brainstorm`, use it; otherwise ask what to plan. An open `question` is not an input.

The **key** names the run: the inbox number (`014`), else a short slug of the PRD heading or the text (`csv-export`). The note is `loc/state/plan-<key>.md`; when it exists, an earlier run left it: keep it.

## 2. Before the planner

Steps 1–3 and 6 of `references/plan.md` §2 are the planner's. Here, in this session, steps 5 and 6 ask together: every matter (each PRD point, a contradiction the input still holds, the criteria) in one `AskUserQuestion` call, never round after round:

4. The frame first, before anything else: `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/frame.py`; not `ok`: the one repair question of `${CLAUDE_PLUGIN_ROOT}/skills/loc-init/references/frame.md`. The answer "no" stops: no note, no planner.
5. **What the team will read, before the plan.** The `architect`, `judge`, `pm` and the critics weigh work against `loc/PRD.md` and `CLAUDE.md`, never the input. Compare the input with them: a goal, scenario, lasting decision (a brainstorm's `B-NN` later plans must follow becomes a `D-NN`), invariant, limit or visual direction it settles or relies on that is missing there or contradicted; an undecided name, text, look or concept is left to step 6 of `references/plan.md` §2. Any found: ask the user now (`references/prd.md`, "Before the plan"); no plan until they answer. An open `PRD:` question with this input as `**Source:**` already asks it: unanswered, point to it; answered under `## Resolution`, apply the answer (`references/prd.md`), then plan.

Then write the record, with the time from `date "+%Y-%m-%d %H:%M:%S"`: the line `PRD check: done <time>` in the note, replacing an older one, created with the heading `# Planning note <key>` when missing; for plain text or `fix N`, also `Task:` with the text or the chosen `enough` line. An unanswered `PRD:` question for this input: no record, no planner; a hook refuses the start without them.

6. **Acceptance criteria, for a PRD heading or plain text** (not `fix N`): draft them, one per thing the input changes, each a check that can be seen as met or not (`` `greet("Ann", "de")` returns `"Hallo, Ann"` ``), and ask: `Accept` (recommended), `Change` (their words), `Do not plan this` (close the input as `prd.md` "No" says). Write the accepted list in the note under `## Acceptance criteria` as `- AC-NN: …`, and the line `Criteria: accepted <date>`. A hook refuses the planner without it. In a `loc-director` course the item waits for the answer like a `PRD:` question. Other inputs bring their own (`references/plan.md`, "Acceptance criteria").

## 3. Run the planner

Start it, and wait for its report:

```
Agent(subagent_type: "masterskills:planner", prompt: "Input: <key>
Note: loc/state/plan-<key>.md
Procedure: ${CLAUDE_PLUGIN_ROOT}/skills/loc-planning/references/plan.md")
```

A lost report (empty, no `End of report.`) is asked for again from the same agent, up to 3 times (core rule 6a); still lost: stop, the note kept; never a second planner.

- `Status: done` → §5; a question file it names (a `PRD:` raised after the gate) → §4 first.
- `Status: waiting: questions` → §4.
- `Status: stopped: …` → tell the user what is missing in one line.

## 4. Questions

Read each `question` file the report names and ask every matter in one `AskUserQuestion` round: its `### ` choices with their options, the recommended option first, named by file, letter and content (`088 A: finish the entry`). Record each answer as core rule 8 says: under `## Resolution`, the file moved to `loc/inbox/done/`, an answer other than the interim option also as a `deferred` file.

After every answer round rewrite the record (a hook checks); an answer that changes the direction (not the recommended option, or one that adds or drops something) first reopens §2 step 5. A `PRD:` or `Pick:` question left unanswered: no resume; report it; its file says how to go on after the answer. Otherwise resume the same agent with `SendMessage`: `Input: <key>`, the answered files, and "continue from the note". Only a `SendMessage` that fails (the agent is gone) starts one fresh planner with the same prompt as §3: it goes on from the note. Its report goes back to §3's list, a lost one handled there.

## 5. Report

The agent's report, in the user's language and briefly: the plan's path and milestones, its acceptance criteria, an effect of `Not defended against` the user will notice (in plain words, never the list), the queue order with the `pm` agent's reasons (none for the only open plan), the gate result, new `question` files, the judge's numbered `enough` lines ("fix 2" goes back to `loc-planning`), what moved to `loc/inbox/done/` and what changed in `loc/PRD.md`.

End with the next step: `/masterskills:loc-orchestrate <NNN>` when the user decides. Do not start it. In a `loc-director` course the director goes on: never ask to continue.
