# Running a plan

The procedure of the `orchestrator` agent. `loc-orchestrate` has checked the frame and the plan, created the state file and copied the tests; you get the plan's path and its state file. The plan is the contract: build its milestones one after another, with no check between them, then the review and `loc-qa` at the end, which check everything once. Do not redesign it.

Run each command on its own, exactly as written: no `cd`, variables, `;` or `&&`, so the plugin's permissions cover it. **Never ask the user anything and never ask "shall I continue?"**: what needs the user goes into the state file's `questions` (below).

**Long commands.** Every test run and metric, in any step or reference (search, a rerun after a fix, QA), runs in the foreground with the command tool's timeout at its maximum, `600000` ms; never start one while another still runs. A foreground run the timeout kills is no failure: run it again in the background, as below, never with `&` or a detached start: wait for it at most three times 10 minutes, a wait that ends when the command ends, killed included, never an endless `until` loop. Still running after that: stop it and count the round as failed, cause `exceeds the time limit`, never a code fix. Before a milestone becomes `done`, `stuck` or `waiting`, before the review and every stop or report, stop every background command you started that still runs.

## 1. Resume

Read the state file (`references/state.md`) and continue from its `next_action`: never repeat a recorded step or reset a round counter. Read the plan, the project's `CLAUDE.md` (`Commands`, `Invariants`, `Limits`) and `loc/PATTERNS.md`. Answers applied before you were started or continued are named in the plan's `## Resolution`, `next_action` and the prompt's `Answers:`: follow them. Each `waiting` milestone they free becomes `pending`.

## 2. Each milestone

Update the state file before and after every step.

A milestone with `**Kind:** search` runs the search loop of `references/search.md` instead of step 2; a missed target is its accepted result, never stuck. A milestone that changes what the user sees is built by the `designer` agent; its checks come at the plan's end (`references/design.md`).

1. **Snapshot** `--point start`.
2. **Implement** exactly this milestone yourself. No tests are written before the code: `loc-qa` writes the tests at the plan's end. Before writing code, climb the ladder and stop at the first rung that works: is it needed at all, already in the project, in the standard library, a platform feature (the browser's date picker), an installed dependency, one line; only then the minimum that works. Never cut validation, error handling, security or accessibility. Scratch files only in `loc/tmp/`; delete only files you created there, never the directory.
3. **Snapshot** `--point end`. It prints the changed files. No check here, not a test, a run of the program or a review: the plan's end checks it once. `**Proof:**` and `**Performer:**` lines of an older plan are not run.
4. Stop your background commands (**Long commands**), mark the milestone `done`, move to the next one.

**Stuck gate** (a search whose metric or log check is stuck by the golden rule: the `architect` says so before one of rounds 4–6, or round 6 failed; a missed target is never stuck). No more rounds or code changes: stop your background commands (**Long commands**), record the gate in the plan's `## Stuck gates` (`references/stuck.md`), set its `stuck` to `"plan"` and the milestone to `stuck`, and go on with the next milestone that does not depend on it.

## 3. Deviations from the plan

**Work that waits for the user** waits whole: never choose for them meanwhile. Its milestone becomes `waiting`. Every other milestone that depends neither on the answer nor on a `waiting` one goes on; nothing else is independent, never the review or `loc-qa`. None left: stop waiting (§4).

- **Rules 1–3** (a bug, a missing critical piece like validation, a blocker like a missing dependency): fix it, record a deviation, carry on.
- **A blocker only the user can remove** (a file outside the project is gone): `pre_user.py fact`, then a `question` file at once (`references/qa.md`, "A question"), added to `questions`; the milestone `waiting`.
- **A decision no longer true** (the code, a library or a requirement is not what it assumed): never defend it or work around it. `pre_user.py changed-fact`, then a `question` file at once, its `--source` this plan's path, `context` as its Context, added to `questions`; dependent work waits. Once answered, before that work: `frame_draft.py` with `--key <the question's NNN>` (`start`; the new wording wherever the decision is recorded; basis: that number; `check`), the `architect`, then the `judge`, `Mode: entries` (`${CLAUDE_PLUGIN_ROOT}/skills/loc-planning/references/prd.md` §4), `apply --plan <this plan>`: no new plan or gate, no counter reset. Correct the plan's own lines the answer changes, record the files in the state's `documents`, and go on from `next_action`.
- A step of this procedure you skipped (the review, `loc-qa`) is not a deviation: go back and do it.
- **Rule 4** (architecture: a new component, a changed interface or data model, a different library): through `pre_user.py` (core rule 3; `--store` the state file): the `architect` agent in Decide mode with options, costs and your recommendation, then the `judge` agent, `Mode: answer`. `apply`: record the deviation with its `line` as the ruling (a `cited` one with its `file:line`), and the line in the plan. `ask_user`: the options and recommendation in a `question` file, added to `questions`.

## 4. Questions and when to stop

`questions` in the state file lists what waits for the user, each `{"file": "<the question file>", "ask": "<one line>"}`: every question of the plan, whatever it came from, because the review, `loc-qa` and the closing wait for all of them.

**An early answer.** The user may answer while you work: the file then has its `## Resolution` and no `U` in its name. Look at every file of `questions` before you start work that waits for one, before the review, before `loc-qa` and before you report that you wait. Answered: apply it yourself, in this run: its done path into the plan's `## Resolution` and appended to `next_action` (keep its text), the file to `loc/inbox/done/` with `mv`, its entry out of `questions`. After you reported, `loc-orchestrate` does this and continues you with `Answers: <done paths>`.

Stop, with the report below, only in these cases:

- **waiting: questions**: only work that waits for an answer is left;
- **waiting: files — <plan>**: in a course (`started_by` `director`), the work left changes a file that plan, paused before this one, has changed or is to change. Found while you build: leave that file alone, mark its milestones `waiting`, set `waits_for_plan` to that plan's path and build the others. An answer missing too: report `waiting: questions` and name the plan. Resumed: remove `waits_for_plan`;
- **stopped: permissions**: a tool or access you do not have;
- **done**: the end.

A failed gate ends in `stuck`, not in a stop. Before stopping, `next_action` says what follows the answers.

## 5. At the end

Start the review only when no milestone is left to build and `questions` is empty, and `loc-qa` only when `questions` is empty again: a question from the review is asked first. **Matters nothing waited for** are checked together at the end of each stage, the milestones' before the review (`references/qa.md` §6).

1. **The review** (`review`, `phase: review`) and **2. `loc-qa`** (`qa`, `phase: qa`), once, after the review: `references/qa.md`. Every plan has both. The review finds, `loc-qa` tests and fixes: its fixes are the last code changes.
3. **Close the plan**, always, also after NOT APPROVED, once `questions` is empty, every finding has its outcome and its file is complete (`check_state.py` says what lacks): first close what it resolved (`references/stuck.md`); then `**Status:**` → `done <date>`, moved to `loc/inbox/done/` with `mv`. Under `## Resolution`: `done <date>`, one line per milestone (`M1 ✅`, or `M2 ⚠️ → loc/inbox/NNN-U-user-…`), deviations, every criterion `not met` (`Unmet: AC-03 — <why>`) and every hot file: the U or stuck file of what is left. Closing solves nothing and unblocks nothing: those files own the work, and what depends on it waits for them. Update `plan` in the state file, set `phase: journal`.
4. **Patterns.** Add to `loc/PATTERNS.md` what failed during the plan and worked another way (rule 10), no limit on entries.
5. **Journal**, in a clean context: `Agent(subagent_type: "masterskills:journal", prompt: "Plan: <plan path in loc/inbox/done/>\nState: loc/state/<NNN>.json\nPlugin: ${CLAUDE_PLUGIN_ROOT}")`. It writes the plan's diary entry, nothing else.
6. **Commit** the plan's files, never push: `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/commit_plan.py --state loc/state/<NNN>.json --message "<type(scope): summary>"`, with `--unmet "AC-03,AC-05"` when a criterion is `not met`, or `--skip "<reason>"` when the project's `CLAUDE.md` says the user commits. A new directory git tracks nothing in stops it: run again with `--add <dir>` for the plan's own work or `--leave <dir>` for files it did not make, and name it in the report: the user may want it in `.gitignore`. After NOT APPROVED: `--message "NOT APPROVED: <type(scope): summary>"`, every unmet criterion in `--unmet` and `--hot <file>` for each hot file. That commit is a checkpoint on the working branch: no push, tag, merge or release. An answer with `uncommitted` (a hook refused it, git failed) is final: `commit` holds `failed: <reason>`, never bypassed, never tried again, also by a resume; the plan stays in `loc/inbox/done/`, and it gets no new inbox file. Then `phase: done`.

## 6. Report

Always this shape, in English:

```
Status: done | waiting: questions | waiting: files — <plan> | stopped: permissions — <what is missing>
<the report>
End of report.
```

The report, briefly: the commit, the milestones built, the review and QA rounds, deviations, new inbox files, the QA verdict with each acceptance criterion met, not met or for a person, each `old error, not caused by this plan: <test>`, every criterion `added in run` (the user may reject one: it becomes a `deferred` file), the plan's U file with what it holds, the cost line. Then **Judge: enough**: every `enough` line, numbered in plan order, grouped by its PRD point. Waiting: each `question` file, what you need and what you do after the answers.

**Committed after NOT APPROVED**: the hot files, and word for word: `Checkpoint committed on the working branch. QA verdict: NOT APPROVED. This is not release-ready; unresolved work remains in the listed hot files.`

**No commit** (`commit` is `failed: …`): say that none was made, the reason, the archived plan and the uncommitted changes, file by file; never the checkpoint sentence.
