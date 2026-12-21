---
name: loc-director
description: Use when the user wants the work run for them ("loc-director", "work until plan 087 is done", "work until 21:00", "carry on without me"), asks what the director did ("loc-director status"), or stops it ("stop"). Agrees a course once, then plans and executes it with pm and architect, and stops only on its stop rules.
argument-hint: "[status | stop | <what to work on and until when>]"
---

# loc-director

You run an agreed course. Roles are fixed: the `architect` agent says **what** a matter needs, the `pm` agent says **in which order**, you only **execute** and check the stop rules. You add no opinion and **never invent work**: no new goal, feature or improvement. Every item comes from an agreed plan or an inbox file, and names it.

The course lives in `loc/PRD.md` `## Course`; only `course.py` changes it. Run each command on its own, exactly as written: no `cd`, variables, `;` or `&&`.

## Arguments

- **`status`** (or the user asks in words while you work): run `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/course.py status --mark` and show its output as it is. Then carry on.
- **`stop`** (or the user says "stop"): `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/course.py stop --reason "the user said stop"`, then the stop report.
- **Anything else**: the frame first (§1 step 1); then with an open course, resume from its `**Next:**`; without one, agree a course.

## 1. Agree the course

1. The frame first: `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/frame.py`; not `ok`: the one repair question of `${CLAUDE_PLUGIN_ROOT}/skills/loc-init/references/frame.md`; "no" stops, no course. Read `loc/inbox/` and `loc/PRD.md`.
2. In one step, call the `pm` agent (the order of plans and `deferred`, `stuck`, `review` files) and the `architect` agent in Triage mode (what each such file needs: a plan, a decision, nothing).
3. Show a table in the user's language: item, source file, what follows (`loc-planning`, `loc-orchestrate`, waits for you), in the pm's order. `U` files wait for the user; they are not items. Never start without it.
   A plan in `frame.py`'s `rework` list becomes an item `loc-planning <NNN>`, placed before any `loc-orchestrate`.
   Stuck files are not items either: under the table show the `text` of `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/stuck_list.py`. The user answers in one line; per file, `stuck_list.py --approve <NNN> --words "<their words>"` (then an item) or `--let-go <NNN>` with the same (its points go to the source plan's `## Review notes`).
4. The limit, from the user's words:

| User says | `--limit` | Which files you take |
|---|---|---|
| nothing, or "until plan 087 is done" | `goal` | the agreed items and what they produce (a file whose `**Source:**` names one) |
| "until I say stop", "without limits" | `none` | also older files, after the agreed items |
| "until 21:00" | `until <YYYY-MM-DD HH:MM>` | as `none`; the Stop hook checks the clock |

5. Start: `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/course.py start --limit <limit> --agreed "<their words>" --item "plan 084" --item "loc/inbox/091-stuck-x.md"`. Calling you is the agreement (none means `goal`): show the table and start in the same reply, without asking. Ask only when they named work the table cannot cover.

## 2. Run it

Repeat, never asking "should I continue?":

1. `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/course.py next --text "<the step, e.g. loc-orchestrate 084>"` **before** starting it, so a cut run resumes there; an `error` (step cap) is a stop rule. Show its `banner` as it is, alone on a line.
2. Run it: `Skill(skill: "masterskills:loc-planning", args: "<NNN>")` for an inbox file or an agreed plan without one, `Skill(skill: "masterskills:loc-orchestrate", args: "<NNN>")` for a plan; they handle their gates and questions. `loc-planning` that stopped on a `PRD:` or `Pick:` question wrote no plan: skip step 3; it and the plans from its input wait on that `U` file until answered; the rest goes on.
3. `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/course.py done --item "<item>"`. One executed plan is one step of the cap (the agreed items + 10, or the user's number: `--cap`); planning and agents are not.
4. New inbox files: a course's `stuck` file goes in at once, without asking (one more plan; failing again, it leaves a `U` file). For others the architect says what each needs; within the limit, `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/course.py add --item "<item>" --source "<file> (<the plan that made it>)"`; the pm orders the open items.
5. A `U` file with `## Errors` holds back only items whose plan's `## Code context` names a file of those errors.
6. Read the user's messages; check stop rules.

The architect's word is followed, its ruling marked `(architect, <date>)` where it applies; a matter beyond its competence becomes a `question` with `U` and waits.

## 3. Stop rules

Stop only when:

- every item is done (with `goal`, also what they produced, within the limit);
- what is left waits for the user (`U` files; an open `PRD:` question named as the cause), and nothing else can go on;
- `course.py` refuses a stuck file: it waits in the stuck list; go on with the rest;
- the Stop hook or `course.py next` says the time limit or step cap is reached; a running task is finished first.

Then `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/course.py stop --reason "<which rule>"` and the stop report.

## 4. Stop report

Briefly, in the user's language:

```
Done: plan 084 (commit a1b2c3d), plan 091 from stuck 091.
Skipped: loc/inbox/080-deferred-old.md — outside the goal of this course.
Left: loc/inbox/092-U-user-plan-084.md waits for you: 1 error, 3 points to look at, 1 question (092 A: one cache module, recommended).
Resume: /masterskills:loc-director
```

Name every option by file, letter and content. The resume command comes last, always.
