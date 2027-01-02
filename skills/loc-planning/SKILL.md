---
name: loc-planning
description: Use when the user asks for a plan, or to turn a brainstorm, review, deferred item, stuck gate, answered question, a plan's `user` file, PRD fragment, a text or what was just talked over into one (e.g. "loc-planning 004", "make a plan from what we agreed"). Makes sure the input is something the user accepted, then starts the planner agent that writes a plan with milestones and acceptance criteria to loc/inbox/, gates it and brings loc/PRD.md and CLAUDE.md up to date with it. Never executes the plan.
argument-hint: "<inbox number or file | PRD fragment | task text>"
---

# loc-planning

Starts the `planner` agent on an input. The agent reads the code, writes `loc/inbox/NNN-plan-<group>-<difficulty>-<topic>.md`, gates it and writes what it changes in `loc/PRD.md` and `CLAUDE.md`; this session gives it an input, asks the user what nobody else may decide, and reports.

**DO NOT GUESS ANYTHING**: a fact about the code is read before it is written or said.

**Do not execute the plan, do not change code, do not write the plan here.** Do the steps in order; none is optional.

Run each command on its own, exactly as written: no `cd`, variables, `;` or `&&`, so the plugin's permissions cover it.

## 1. Input

The planner always gets an inbox file, and its number is the **key** of the run. `$ARGUMENTS` is one of:

- **An inbox number or file**: a `brainstorm`, `deferred` or `stuck`, a `review` with `**Status:** done`, a `question` or `user` file without `U`, answered under `## Resolution` (in `loc/inbox/` or `loc/inbox/done/`); the user's wish to fix a `user` file's errors is written there first; or a plan marked `**Status:** needs rework (format 6)`, which the planner reworks into a new one.
- **Anything else**: a text, "as we agreed above", a heading of `loc/PRD.md`, `fix N` (the N-th `enough` line of the last report). When it is about the open brainstorm, or an approved one not planned yet, that file is the input: record there first what was said since. Otherwise make a hidden brainstorm (below).

An `incomplete` review is no input: say that `/masterskills:loc-review <NNN>` finishes it and stop: no planner, no plan, the file untouched.

An answered `PRD:` or `Pick:` question whose `**Source:**` names another inbox file is planned from that file. No argument: the open brainstorm; else an approved one not planned yet; else what this conversation settled; else ask what to plan. An open `question` is not an input.

### An answered `user` file

First `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/planning_resume.py resume --user <NNN>`; `ok: false`: do what `problems` says. `same_plan: false`: an input like any other. `same_plan: true`: the plan that failed its gate goes on, never a new plan: `key` is the key of the run. Check the quick and the frame (§2), then resume the same agent with `SendMessage`: `Input: <key>`, `Answered: <user>`, "continue from the note". Only a `SendMessage` that fails (the agent is gone) starts one fresh planner with §3's prompt. The answer to a `user` file alone resumes nothing.

### The hidden brainstorm

The user asked for the plan, so what they said is accepted: write it down, ask nothing.

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/next_number.py --type brainstorm --hidden --slug "<topic, few words>" --title "<topic>" --source "conversation" --by loc-planning
```

It names an unplanned hidden brainstorm instead: the same matter → go on with that file; another → again with `--new-matter`. Fill in English:

- `## Topic`; `## Notes`: what was said and found, with `file:line`.
- `## Decisions`: `- B-01: <decision>. The user: "<their own words, unchanged>"`. What you add because they did not say it: `- B-02 (assumption): <…>`. An assumption settles a detail; it never removes something or moves the project's goal. A heading: its text is the decision, the user's words the call. `fix N`: the finding with its `file:line`, the words "fix N".
  Each ends with where you read the code fact it rests on, `` (code: `src/app.py:184-190`) ``, or `(code: none)`.
- `## Acceptance criteria`: `- AC-01 (B-01): <a check seen as met or not>`, at least one per decision that changes something.

## 2. Before the planner

An unfinished quick (`loc/inbox/*-quick-*.md`) comes first: `/masterskills:loc-debug` finishes it; stop, no planner.

1. **The frame**: `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/frame.py`; not `ok`: repair it as `${CLAUDE_PLUGIN_ROOT}/skills/loc-init/references/frame.md` says. Still not `ok`: stop, no planner.
2. **An open brainstorm**: calling this skill on it accepts its decisions. Only what it leaves open or contradicts is asked, all in one `AskUserQuestion` call, the recommended answer first. Each matter becomes a decision `B-NN`, or moves unchanged to `## Not planned`, marked `(not planned)`. An old `(put off)` becomes that without a question. Then set `**Status:** approved <date>` (date from `date "+%Y-%m-%d"`) and run `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/inbox_owner.py --number <NNN> --director`.
3. **An open `PRD:` or `Pick:` question about this input** (its `**Source:**`): go to §4 with it. Also go to §4 with a question in its existing note.

A hook refuses the planner while one of these is missing.

## 3. Run the planner

Start it, and wait for its report:

```
Agent(subagent_type: "masterskills:planner", prompt: "Input: <key>
Note: loc/state/plan-<key>.md
Started by: <director when loc-director started this, else user>
Procedure: ${CLAUDE_PLUGIN_ROOT}/skills/loc-planning/references/plan.md")
```

A lost report (core rule 6a): `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/lost_report.py report --store loc/state/plan-<key>.md --task planner --role planner --agent <its id> [--report <file>]`, then its `next_action`; never a second planner. `failed_round`: `Status: stopped: technical — <summary>` to the user, no inbox file.

- `Status: done` → §5; a question file it names → §4 first.
- `Status: waiting: questions` → §4.
- `Status: stopped: …` → tell the user what is missing in one line.

## 4. Questions

Ask the report's `question` files in one `AskUserQuestion` round, recommended first and named by file, letter and content (`088 A: finish the entry`). Ask a `PRD:` question in its plain sentences, never entry wording. Record answers as core rule 8 says; run `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/inbox_owner.py --number <NNN> --director`. A different answer creates no `deferred` merely for rejecting the recommendation. An answer typed in the chat counts the same, also after ESC and in another session; unclear which question it answers, or whether it is an answer: ask in the chat, apply nothing.

**The answer carries the same planning on, without a new command.** While the planner still runs, write only the question file: the planner finds it. In a `loc-director` course (`**Started by:** director` in the note) do not ask and only record: the director asks and resumes. Else at once, or as soon as an unfinished quick or other plan work of this session ends, move every answered file to `loc/inbox/done/`, also when others still wait, and resume the same agent with `SendMessage`: `Input: <key>`, the answered files, and "continue from the note". Only a `SendMessage` that fails (the agent is gone) starts one fresh planner with the same prompt as §3: it goes on from the note. Its report goes back to §3's list, a lost one handled there. No answer: the question stays open and the planning waits in its note; say that an answer typed here carries it on.

## 5. Report

The agent's report, in the user's language and briefly: the plan's path and milestones, its acceptance criteria, each assumption of a hidden brainstorm in one line, an effect of `Not defended against` the user will notice (in plain words, never the list), what changed in `loc/PRD.md` and `CLAUDE.md` in at most five lines (the old wording is in the plan), the queue order with the `pm` agent's reasons (none for the only open plan), the gate result, new `question` files, the judge's numbered `enough` lines ("fix 2" goes back to `loc-planning`), what moved to `loc/inbox/done/`. A premise the code proved wrong is named as the model's error, first.

End with the next step: `/masterskills:loc-orchestrate <NNN>` when the user decides. Do not start it. In a `loc-director` course the director goes on: never ask to continue.
