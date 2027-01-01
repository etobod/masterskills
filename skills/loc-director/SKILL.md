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
- **`stop`** (or "stop"): `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/course.py stop --reason "the user said stop" --user`. State `stopping`: finish the started step first, run `done`, start nothing new, repeat the command. Then the stop report.
- **Anything else**: the frame first (§2 step 1), then §1 and a named open brainstorm (§2 step 2); then with an open course, resume from its `**Next:**`; otherwise agree one.

## 1. Quick first

An unfinished `loc-debug` run comes before the table and any next step. Run `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/director_work.py status` (with `--item "<item>"` per item, in pm's order, once there is one). Its `action`:

- `wait`: another session works on it: no planning, no building. Run `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/director_work.py wait --quick <NNN>` in the background; when it ends, ask again.
- `resume`: `loc-debug <NNN>` before any other work, written with `course.py next` when a course is open. `"owner": "this session"` and its `debugger` still runs here: wait for its report instead.
- `escalate`, or the resumed run crashed or cannot go on: `references/quick.md`.
- `ask`: ask `questions` now; the answer resumes the quick.
- `work`: go on.

A quick is never moved to `done/` unfinished, nor counted as done.

## 2. Agree the course

1. Frame: `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/frame.py`; not `ok`: repair it as `${CLAUDE_PLUGIN_ROOT}/skills/loc-init/references/frame.md` says; still not `ok`: no course. Read `loc/inbox/` and `loc/PRD.md`.
2. The user's call names an open `NNN-U-brainstorm-…` (also while a course is open): that call approves its decisions. Ask nobody whether it is approved, neither the user nor an agent. Ask only what is open or contradictory in it, in one `AskUserQuestion` round, recommended first: each matter becomes a decision `B-NN` or moves unchanged to `## Not planned`, marked `(not planned)`. Then set `**Status:** approved <date>` (from `date "+%Y-%m-%d"`), run `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/inbox_owner.py --number <NNN> --director`, and it is an item for `loc-planning` (`course.py add` in an open course). Unanswered, it stays open and is no item. A call that names none approves none.
3. Call `pm` (order plans, approved `brainstorm`, `deferred`, `stuck`, `review` with `**Status:** done` (an `incomplete` one goes on with `/masterskills:loc-review <NNN>`), answered `question`/`user`) and `architect` (Route: plan, decision or nothing, per file).
4. Show a table in the user's language, pm-ordered: item, source, next action (`/masterskills:loc-planning`, `/masterskills:loc-orchestrate`, waits). Answered non-U `question`/`user` files with `## Resolution` are items; files still with `U` wait for the user. Never start without it.
   `frame.py` `rework` plans become `loc-planning <NNN>` before any `loc-orchestrate`.
   A stuck file is an item, except those in the `text` of `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/stuck_list.py`: show those below. For each answer, `stuck_list.py --approve <NNN> --words "<their words>"` (then an item) or `--let-go <NNN>` likewise (points go to the source plan's `## Review notes`).
5. The limit, from the user's words:

| User says | `--limit` | Which files you take |
|---|---|---|
| nothing, or "until plan 087 is done" | `goal` | the agreed items and what they produce (a file whose `**Source:**` names one) |
| "until I say stop", "without limits" | `none` | also older files, after the agreed items |
| "until 21:00" | `until <YYYY-MM-DD HH:MM>` | as `none`; the Stop hook checks the clock |

6. Start: `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/course.py start --limit <limit> --agreed "<their words>" --item "plan 084" --item "loc/inbox/091-stuck-x.md"`. Calling you is the agreement (none means `goal`): show the table and start in the same reply, without asking. Ask only about named work the table cannot cover.

## 3. Run it

Repeat, never asking to continue:

1. Ask `director_work.py status` (§1) and take the first of `runnable`. Then run `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/course.py next --text "<the step, e.g. loc-orchestrate 084>"`, so a cut run resumes there; an `error` (a limit) stops. Show its `banner` unchanged, alone on a line.
2. Route answered non-U `question`/`user` by `**Source:**`: a `**Source:**` plan with active state (`phase` other than `done`) merges into the existing `loc-orchestrate <plan NNN>` item; only a later explicit `loc-orchestrate <NNN>` resumes the paused plan; a closed plan or no active plan goes to `loc-planning <NNN>`; only a later explicit `loc-planning <key>` resumes from its note when one exists. It never adds a second item for the same answer. Run the routed skill; each plan with a **new** agent. `loc-planning` that stopped on a `PRD:` or `Pick:` question wrote no plan: skip step 3; it and the plans from its input wait on that `U` file until answered; the rest goes on.
3. Run `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/course.py done --item "<item>"`. One finished item is one step of the cap (agreed items + 10, or the user's `--cap`), planned, built or debugged; a resumed item counts once, a new file raises no cap.
4. New inbox files: a course's `stuck` file goes in at once, without asking (one more plan; failing again, it leaves a `U` file). The architect (Route) says what others need; within the limit, add them with `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/course.py add --item "<item>" --source "<file> (<the plan that made it>)"`; `pm` orders them. Rejecting a recommendation alone creates no `deferred`.
5. `held` names what waits and for which file: the items of an open question, and those that touch the `related files` or `overlap scope` of an error in a `U` file. A line of `## Code context` alone holds nothing back. Weigh `scopes` and `unplaced` against the item yourself: the script sees only equal words. A `seen again` line is no work; another `signature` is a new problem, handed over before the items it touches.
6. A new `U` question, whichever skill made it: with an independent item in `runnable`, run `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/director_work.py file-only --question <NNN> --item "<item>"` (each item) instead of asking, and go on; it is never asked in the chat during this course, also when that work runs out. Refused: ask it now, and wait. A recommendation is never carried out as an interim.
7. Read user messages; check stop rules.

Follow the architect's ruling, marking it `(architect, <date>)`; a matter beyond its competence becomes a `question` with `U` and waits.

## 4. Stop rules

Stop only when:

- every item is done (with `goal`, also what they produced, within the limit);
- what is left waits for the user (`U` files; an open `PRD:` question named as the cause), and nothing else can go on;
- `course.py` refuses a stuck file: it waits in the stuck list; go on with the rest;
- the Stop hook or `course.py next` says the time limit or step cap is reached: finish the started step first.

Then `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/course.py stop --reason "<which rule>"` and the stop report; add `--ended` when the started step waits for the user. It is refused while a quick can go on or a handed-over file lacks its facts: do that first. After a limit or the user's stop an unfinished quick is first in the next course.

## 5. Stop report

Briefly, in the user's language:

```
Done: plan 084 (commit a1b2c3d), plan 091 from stuck 091.
Skipped: loc/inbox/080-deferred-old.md — outside the goal of this course.
Left: loc/inbox/092-U-user-plan-084.md waits for you: 1 error, 3 points to look at; loc/inbox/093-U-question-cache.md: 093 A: one cache module (recommended).
Quick: loc/inbox/075-quick-export.md — first in the next course: Q-02, fix it.
Hot file: loc/inbox/075-quick-export.md
Resume: /masterskills:loc-director
```

Take `Quick` and the hot file from `course.py status`. A `Delivery: file-only` question goes under `Left` with its path: name it, never ask it.

Name every option by file, letter and content. The resume command comes last, always.
