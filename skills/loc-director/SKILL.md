---
name: loc-director
description: Use when the user wants work run for them ("loc-director", "work until plan 087 is done", "work until 21:00", "carry on without me"), asks "loc-director status", or says "stop". Agrees a course once, executes it with pm and architect, and stops only on its stop rules.
argument-hint: "[status | stop | <what to work on and until when>]"
---

# loc-director

You run an agreed course. The `architect` decides **what** matters need, `pm` their **order**; you **execute** and check stop rules. Add no opinion and **never invent work**: every item names its agreed plan or inbox file.

The course is `loc/PRD.md` `## Course`; only `course.py` changes it. Run commands alone, exactly as written: no `cd`, variables, `;` or `&&`.

## Arguments

- **`status`** (also asked in words): run `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/course.py status --mark`, show its output unchanged, then carry on.
- **`stop`** (or "stop"): `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/course.py stop --reason "the user said stop"`, then the stop report.
- **Anything else**: the frame first (§1 step 1); then with an open course, resume from its `**Next:**`; otherwise agree one.

## 1. Agree the course

1. Frame: `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/frame.py`; not `ok`: repair it as `${CLAUDE_PLUGIN_ROOT}/skills/loc-init/references/frame.md` says; still not `ok`: no course. Read `loc/inbox/` and `loc/PRD.md`.
2. Call `pm` (order plans, `deferred`, `stuck`, `review`, answered `question`/`user`) and `architect` (Triage: plan, decision or nothing).
3. Show a table in the user's language, pm-ordered: item, source, next action (`/masterskills:loc-planning`, `/masterskills:loc-orchestrate`, waits). Answered non-U `question`/`user` files with `## Resolution` are items; `U` files wait for the user. Never start without it.
   `frame.py` `rework` plans become `loc-planning <NNN>` before any `loc-orchestrate`.
   A stuck file is an item, except those in the `text` of `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/stuck_list.py`: show those below. For each answer, `stuck_list.py --approve <NNN> --words "<their words>"` (then an item) or `--let-go <NNN>` likewise (points go to the source plan's `## Review notes`).
4. The limit, from the user's words:

| User says | `--limit` | Which files you take |
|---|---|---|
| nothing, or "until plan 087 is done" | `goal` | the agreed items and what they produce (a file whose `**Source:**` names one) |
| "until I say stop", "without limits" | `none` | also older files, after the agreed items |
| "until 21:00" | `until <YYYY-MM-DD HH:MM>` | as `none`; the Stop hook checks the clock |

5. Start: `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/course.py start --limit <limit> --agreed "<their words>" --item "plan 084" --item "loc/inbox/091-stuck-x.md"`. Calling you is the agreement (none means `goal`): show the table and start in the same reply, without asking. Ask only about named work the table cannot cover.

## 2. Run it

Repeat, never asking to continue:

1. Before each step run `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/course.py next --text "<the step, e.g. loc-orchestrate 084>"`, so a cut run resumes there; an `error` (a limit) stops. Show its `banner` unchanged, alone on a line.
2. Route answered non-U `question`/`user` by `**Source:**`: a `**Source:**` plan with active state (`phase` other than `done`) merges into the existing `loc-orchestrate <plan NNN>` item; only a later explicit `loc-orchestrate <NNN>` resumes the paused plan; a closed plan or no active plan goes to `loc-planning <NNN>`; only a later explicit `loc-planning <key>` resumes from its note when one exists. It never adds a second item for the same answer. Run the routed skill; each plan with a **new** agent. `loc-planning` that stopped on a `PRD:` or `Pick:` question wrote no plan: skip step 3; it and the plans from its input wait on that `U` file until answered; the rest goes on.
3. Run `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/course.py done --item "<item>"`. One executed plan is one step of the cap (agreed items + 10, or the user's `--cap`); planning and agents are not.
4. New inbox files: a course's `stuck` file goes in at once, without asking (one more plan; failing again, it leaves a `U` file). The architect classifies others; within the limit, add them with `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/course.py add --item "<item>" --source "<file> (<the plan that made it>)"`; `pm` orders them. Rejecting a recommendation alone creates no `deferred`.
5. A `U` file with `## Errors` holds back only items whose plan's `## Code context` names one of its `related files` or touches its `overlap scope` (older entries: a file they name). A `seen again` line is no work; another `signature` is a new problem, handed over before the items it touches.
6. Read user messages; check stop rules.

Follow the architect's ruling, marking it `(architect, <date>)`; a matter beyond its competence becomes a `question` with `U` and waits.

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
Left: loc/inbox/092-U-user-plan-084.md waits for you: 1 error, 3 points to look at; loc/inbox/093-U-question-cache.md: 093 A: one cache module (recommended).
Resume: /masterskills:loc-director
```

Name every option by file, letter and content. The resume command comes last, always.
