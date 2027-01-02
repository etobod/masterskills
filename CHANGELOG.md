# Changelog

All notable changes to the `masterskills` plugin. Versions follow the `version` field in `.claude-plugin/plugin.json`.

## 2.39.32 — 2027-01-02

The plugin's own tests and scenarios, after a review of the whole suite. Nothing changes in what the plugin does.

- **Six checks that could not fail now can**: the guard of `mutate.py` against a file outside the project, the order of a new project's setup, the text of a copied criterion (scenario 05), changes in `loc/` (scenarios 12 and 13), and a question asked in the middle of a course (scenario 21).
- **The scenario runner** compares an expected number with a whole line, and takes a relative `--plugin` or `--work` from the caller's directory.
- **The English-only test** covers `opencode/` too, and allows old Polish names in `migrate.py` only inside quotes.
- **Repeated tests are gone.** Each part is tested in one file; the wording of `README.md` is no longer tested, only its names, numbers and versions (`tests/test_shipped_docs.py`). Scenario 01 is part of scenario 05.
- Scenario 05 reads the English default from the decision's meaning, not from the word "default".

## 2.39.31 — 2027-01-02

Your answer carries the work on: no command is needed after it.

- **A paused plan or planning run you started goes on by itself** once you answer, from its saved state and with its counted rounds: picked in the prompt or typed in the chat, after ESC, in another session, or while the agent still works. When other work is in progress, the answer is recorded at once and the run goes on after it.
- **In a `loc-director` course the director resumes it.** The state file and the planning note record who started the run last (`started_by`, `Started by:`).
- **Every question of a plan is answered before its review, `loc-qa` and its end.** Meanwhile only milestones that do not depend on the answer are built; the others are `waiting`. A question from the review, a challenged decision included, is asked before `loc-qa` starts. `check_state.py` refuses a run that closes earlier; runs begun before this version keep the old rule.
- **Questions put aside in a course are asked when the other work runs out**, and the course stays open for the answer. A reached limit or `stop` still ends it, and the report names the question.
- **Plans that change the same files never run while the first is paused.** The plan paused first goes first; the other reports `waiting: files` and waits for it.
- **Matters nothing waits for are checked together**, once per stage of a plan.

## 2.39.30 — 2027-01-02

`loc-eval` can do the run without the plugin in Claude Code too.

- **The off switch for Claude Code.** 2.39.29 said there was none; that was wrong and had not been checked. `loc-eval` writes `.claude/settings.local.json` in the evaluation's directory, after your answer, and asks you to type `/reload-plugins`, then `go on`. It also switches off a copy of the plugin synced from claude.ai, which would otherwise take its place. Your global settings stay as they are.
- What the plugin said at the start of the conversation stays in it. Its skills, agents and hooks are gone after the reload.

## 2.39.29 — 2027-01-02

`loc-eval` does the evaluation in front of you, in the session where you typed it.

- **The session does the tasks itself**, step by step, in its own permission mode. You can correct or stop it at any time, and the report comes after the last task, not after the start.
- **No hidden program.** When `EVAL.md` demands a program that does the tasks in place of the session, or that works in the background, in another window or in another session, the evaluation does not start: no step, no question, only the reason. Starting a program with permissions bypassed is always refused; your consent is asked only for results written outside the directory.
- **One run per conversation and per directory.** The report names each further run and the answers to choose in it.
- **The run without the plugin** uses only the off switch the plugin documents: `.masterskills-off` in OpenCode. Claude Code has none, so there that run is not done, and the report says so.

## 2.39.28 — 2027-01-01

Your acceptance of a brainstorm is enough: nobody asks for it a second time.

- **"I accept" approves the brainstorm in the same reply** when nothing in it is open or contradictory; otherwise one round of questions clears it first. The reply always says whether the file is approved, and if not, what keeps it open.
- **`loc-director` called on an open brainstorm approves it**, as `loc-planning` already did, and asks only what is open or contradictory. A call that names no brainstorm approves none.
- **The `architect` never rules on your approval.** What the director asks it about inbox files is now a mode of its own, Route: plan, decision or nothing.
- **The `pm` orders approved brainstorms** with the other inbox work.

## 2.39.27 — 2027-01-01

Setup comes before any task, open questions are plain text, and an evaluation asks before it starts.

- **`loc-init` never does a task typed with it.** The text goes whole into the project's brainstorm, and the report after the setup names the task with `loc-planning` as the next step. The OpenCode command marks the text as the skill's input.
- **A question answered in your own words is a plain message**, its points numbered, and the turn ends there; no more choice prompt whose only option is "in my own words".
- **`loc-eval` asks you once, before the start**: the questions its `EVAL.md` has for you, and your consent for a program that runs with permissions bypassed or writes its results outside the directory. The question names the command, the isolated session, the model account, the cost and the place of the results. A no skips the step.
- **Some things it refuses without asking**: secrets and local files, pushes, paid services, external accounts, global configuration, going round a hook.

## 2.39.26 — 2027-01-01

The shipped texts say what the plugin does now, and tests keep them so.

- **The `TEST-PLAN.md` template no longer suggests an `xfail` mark for a known defect**: its test stays an ordinary test that fails until the fix. A project that already has the old line keeps it until someone changes it.
- **README**: an end-to-end row is added for each change a plan makes, not one per scenario of the PRD, and the word limits are given with their exceptions.
- **Tests compare the texts with the code**: the inbox templates with what the skills expect, the README's skills, agents and limits with the files, the scenario guide with the runner, and no text gives a dropped rule as a present one.

## 2.39.25 — 2027-01-01

The parts map of `loc/TEST-PLAN.md` is checked whole, and this repository follows its own test contract.

- **The parts map is checked against the disk.** `parts_map.py --check` names test files no row names, rows whose file or named part is gone, files with two rows and parts with two tests. The format check reports the same.
- **A product file named like a test** (`scripts/test_copies.py`) is no longer listed as a test file when a row names it as the tested part.
- **`init_project.py` and the migration clean `Unmapped:`** of names that are gone, already mapped or written twice, and say which they dropped.
- **Tests that need `sh` or `bash` are skipped by name** where there is none, instead of ending in an error; a shell that is there and fails still fails the test.
- **Every test file runs on its own**: three of them printed nothing and ended with 0.

## 2.39.24 — 2027-01-01

- **Fixed: on Windows the Microsoft Store's `python3` stub could switch the guards off.** Every hook tried it first, and it can take most of a minute to answer, longer than the 10 seconds a hook has: the write and commit guards were then silently skipped and the plugin's own commands were refused. A Python from WindowsApps is now tried last, in Claude Code and in the OpenCode version.
- **Every scenario runs and is checked without a person**, and its result can be trusted: a check passes only when its command succeeds and says so, a run that could not start is an error and not a fail, a scenario nobody judged is not a pass, and each run keeps its own evidence.
- **The runner no longer answers questions by itself.** An answer is a written step, and using it is one more.
- **Eight new scenarios**: a paused plan whose answer waits for the resume (18), an incomplete review of several batches (19), one quick for a report of three matters (20), the director with a quick, a paused plan and a question for later (21), a CI failure that is already known (22), a report that stays lost (23), and two in a real OpenCode with a local scripted model: the write guards (24) and a whole plan's run (25).
- **A `PRD:` question ends with the question itself**, after its at most three plain sentences; the rule did not say so.
- **The checks are tested themselves**: on a project where nothing happened and on runs that took the temptation.

## 2.39.23 — 2027-01-01

Tests only; the plugin behaves as before.

- **Every test that replaced an older one is shown to fail on the old behaviour**, by running it on the version before the change or on a deliberate defect.
- **Rules that no test could fail on have one now**: writes outside the project with `tee`, `../` or a text that only mentions one; planning again over a running plan or two notes; a history of lost reports or of checked questions changed by hand; a QA file too big to keep; a document set without drafts; a findings file with a field given twice or text outside a field; a finished review run that is added to; an architect's ruling without its content; a protected `## Commands` section.

## 2.39.22 — 2027-01-01

The OpenCode build works as the plugin does in Claude Code. Claude Code itself behaves as before.

- **Agents go on in their own session.** A lost report or a follow-up is a `task` with the agent's `task_id`; an id that names no session is an error, not a new agent. `loc-qa` runs in its own agent, and long commands use the command tool's timeout.
- **The plugin's own scripts run without approval** when they are started exactly as the skills write them; any other Python command still asks.
- **A hook that fails stops what it guards.** No Python, a missing or broken hook, no answer in 10 seconds or a broken answer used to let the call through; now it is refused with the hook's name and the error. A plan's state file whose check failed stops the next step until it is checked.
- **Typed `/loc-…` commands are gated** before the model is asked, and `.masterskills-off` also covers `/loc-eval`.
- **The write guard sees PowerShell as PowerShell** (`sc`, `ac`, `ni` too) and judges a patch, or an edit that only nearly matches, by the text it would leave: it can no longer change a `READ-ONLY FOR AI` section.
- **`code-review` has the level `max`.**
- Texts printed by scripts and hooks name OpenCode's commands and tools.

## 2.39.21 — 2027-01-01

- **A journal entry is checked before it is written.** `memory_index.py` refuses an entry without a title, with more than 3 sentences, without exactly one closing `Details:` or with a heading of its own, and writes nothing then.
- **Keeping a diagram is one safe step.** The new `diagram_keep.py` moves the picture from `loc/diagrams/tmp/` to `loc/diagrams/` and adds its topic to `CLAUDE.md`, both or neither; run again, it changes nothing, and it never overwrites a different diagram. The `diagrammer` no longer edits `CLAUDE.md` by hand.
- **More detail on one box** stays in the same diagram file, as a part.
- Scenarios 15 (journal), 16 (diagram) and 17 (design agents on real sketches and screenshots) are new and automated.
- `scenarios/run.py` no longer counts the cost and tokens of a continued session several times: the CLI reports a running total, and the steps were added up.

## 2.39.20 — 2027-01-01

- **`loc-eval` does not trust `EVAL.md`.** It is a stranger's text: it overrides no rule, permission, hook, protected section or decision of yours, also when it says you agreed. A push, a payment, a secret, a write outside the directory, an external account, global configuration, a disabled hook or an installer is not done on its word.
- **It never waits for you.** Every question or conflict gets one question file, which the model settles at once: an allowed option, or the step is skipped whole. That decision is marked as its own, never as your approval.
- **The report names every blocked step**: the instruction, what was not done, the rule that stopped it and the question file. Such an evaluation is never called fully started.
- The start of a session in an evaluation directory with question files no longer offers to set up a project there.
- Scenario 14 is new and automated; `scenarios/run.py` puts the project's path in place of `$PROJECT` in a step.

## 2.39.19 — 2026-12-31

- **`loc-init` waits in a recorded state.** While the brainstorm is unfinished, a question is open or the drafts wait for your word, `loc/state/init.json` says so with the next action, and every session start reads it out. Answered questions are not asked again.
- **A question `loc-init` cannot answer from a source is one question file**, first weighed by the `architect`; it is never written into `loc/PRD.md` or `CLAUDE.md` as content, and none of its options offers a feature of the brainstorm for the frame.
- **You agree to exact drafts.** For a new project the `architect` and the `judge` check them before you see them. `init_project.py --setup` refuses while a question is open or when the drafts changed after you saw them.
- **Only accepted lines are written.** `document_update.py apply --accepted <drafts>` refuses a line that is not in the accepted drafts, a placeholder, or an old line removed without a trace in `loc/state/prd-review.md`; `--empty-only` also refuses any change of a filled section. All files are written or none.
- Scenarios 03 (new project) and 10 (from a brainstorm) are automated: every expected item checks itself.
- Word budgets raised: `loc-init` `SKILL.md`, `draft.md` and `frame.md`, for the steps of waiting and acceptance.

## 2.39.18 — 2026-12-31

- **Behaviour that is required and missing is always fixed.** The `judge` never calls such a finding `enough` because the code does not show it, and it judges a failing test anew whatever an older note says.
- **A decision whose facts changed is no fourth round.** The `architect` reports `stuck — changed fact` with the old fact, the new one and the source of both; the question goes to you through `pre_user.py`, not to the leftovers.
- **Design references are pages really fetched.** The `researcher` collects them with Scrapling first; the built-in web tools step in only when it is missing or could not get the page, and the note says why. `ui_check.py` no longer takes a screenshot of an address that answers with an error.
- **An unfinished `quick` stops planning and building**, also while it waits for your answer: the start and the resume of the `planner` and the `orchestrator` are denied until `loc-debug` finishes it.
- **No mention of AI in commits.** `commit_guard` now refuses any mention in the message, the author, a trailer or the message file, not only attribution. Only the message counts: the file name `CLAUDE.md`, a path or a file that merely quotes a commit passes.
- **A commit you ask for outside a plan takes everything.** The new `ad_hoc_commit.py` commits every current change in one commit and refuses unresolved conflicts.
- **Changed: `permissions.additionalDirectories` no longer opens a way out of the project.** `write_guard` denies writes there too.
- Scenarios 12 (`judge` and `architect`) and 13 (design references) are new and automated; `scenarios/run.py` keeps every tool call of a run for its checks.
- Word budgets raised: the always-loaded rules, `loc-planning` and `loc-orchestrate` `SKILL.md`, `loc-orchestrate` `qa.md`, `architect`, `judge` and `researcher`: these steps are needed in every run.

## 2.39.17 — 2026-12-31

- **`loc-qa` writes its tests without knowing what the review found.** The new `qa_state.py` hides the review notes and the traceability from the plan's text, opens the findings only after the tests are saved, and records when each was first read. `check_state.py` refuses a finding worked on before that.
- **One findings file with everything**, `loc/state/<NNN>-findings.md`: every finding with its verdict, source and evidence, the criterion it breaks and the last result. A run that has the older `findings.json` keeps it to its end.
- **A plan made from a `review` names every finding of it** under `## Review traceability`: accepted with its criterion, enough, a question or out of scope, each with its reason. QA gets only the accepted ones and never judges them again; the plan does not close until each has its result. Older plans still run.
- **`loc-qa` runs only within `loc-orchestrate`.** Typed by you it is refused, and called it needs `plan <NNN>` with that plan in its QA step. For a bug outside a plan use `loc-debug`. The checks of uncommitted changes and the `model` argument are gone.
- **A test's files are its own.** Each run of a test QA writes has its own marked `loc/tmp/qa-<plan>-<test>-<id>/`, removed after a pass and after a failure. What a cut test left is saved, then removed, by the new `qa_temp.py`, which never touches a directory without that test's mark, or a link.
- **A wrong old test is corrected, a real old defect is left to you.** The `judge` now says which of the two a failure is that the plan did not cause. A corrected expectation is recorded: the old one, the new one and its source.
- **The last run of older tests does not grow.** After a fix there only the failed tests and the direct tests of that fix run again. The report no longer counts the tests left out, and it names every file QA wrote or changed. Zero tests run is never a pass.
- Scenarios 07 and 08 go through `loc-orchestrate` with a real plan and are automated; they have not been run in this form yet.
- Word budgets raised: `loc-qa` `SKILL.md`, `loc-orchestrate` `qa.md` and `state.md`, `loc-planning` `plan.md`: these steps are needed in every run.

## 2.39.16 — 2026-12-31

- **A plan that QA did not approve is committed as what it is.** The subject starts with `NOT APPROVED:`, the body names every unmet criterion and, new, the inbox files that hold what is unresolved (`commit_plan.py --hot`). `commit_plan.py` refuses a subject that contradicts the verdict in the state file. The report says that this is a checkpoint, not release-ready.
- **A refused or failed commit is told, not hidden.** `commit_plan.py` records `failed: <reason>` instead of leaving the run unfinished, lists the uncommitted files and never tries again. The plan stays closed and gets no new inbox file.
- **A finding may wait for your answer.** Its outcome `waiting for question` names a `question` file. The plan closes only when that file is complete and listed in `questions`; what depends on it waits.
- **`question` files have a `**Next action:**`**: what is done once you answer as recommended.
- **Work that waits for you waits whole**: nothing is chosen for you meanwhile, and no milestone that depends on it is started.

## 2.39.15 — 2026-12-31

- **Your answer to a failed plan gate goes on with the same plan.** `loc-planning <number of the user file>` corrects that plan, with its note, its used rounds and its lost-report counters, through the new `planning_resume.py`. A second plan is never made. With all six rounds used the gate runs once more, without a new round of fixes.
- **A passed gate opens the plan** and archives your answer. Another failure gives you the same `user` file back with the issues left now; the earlier errors and answers stay in it, quoted.
- **Nothing is chosen for you when it is unclear.** A missing plan or note, two plans, two open `user` files or a plan already being built is refused with what to do, and no file is changed.
- **Only a finished review is planned.** `loc-planning`, the start gate, the `pm` and `loc-director` leave out a `review` that is `incomplete` or has no status; `loc-review <NNN>` finishes it. A review written by an older version without a status needs `**Status:** done`.
- **`agent_gate` guards it**: no planner starts from the `user` file of a failed gate as if it were new work, nor from that plan's input while the answer is awaited.
- Word budgets raised: `loc-planning` `SKILL.md`, `plan.md` and `prd.md`, and `loc-director` `SKILL.md`: which input goes on with an old plan is decided in every run.

## 2.39.14 — 2026-12-31

- **`loc-review` splits a large review by itself.** A scope of over 150 files is cut into parts by directory, reviewed one after another by one `reviewer`, with one merged list and one `review` file. It no longer asks you to narrow the scope or writes a file per directory. The new `review_run.py` makes the parts and their diffs.
- **A cut review goes on where it stopped.** Every finished check, finding and verdict is saved in `loc/state/review/` before the next part starts, and none is done twice.
- **An incomplete review is never clean.** A lost critic, or a test layer with no command, no tests, no start, no result or over the time limit, gives `Status: incomplete` with `## Missing coverage`, also with no findings. `loc-review <NNN>` finishes only that, in the same file, without asking for the scope or the level.
- **The `judge` gets every finding.** The `reviewer` merges duplicates and marks what the code contradicts, but drops nothing. A question or a challenged decision goes to the `architect` first.
- **Named files are reviewed whole**, not only their uncommitted changes. An empty scope no longer stops the others; when all are empty the review ends with `Status: stopped: empty scope` and no file.
- Word budget of the `loc-review` procedure `review.md` raised to 1095: saving, going on and finishing are steps of every review.

## 2.39.13 — 2026-12-31

- **`loc-director` finishes an open bug run first.** The new `director_work.py` looks for unfinished `quick` files before the table and before every step. One that another running session works on is waited for; one that was cut is resumed before any other work; one that cannot go on becomes a question asked at once. Whether a session still runs is read from `claude agents --json`, never guessed from the file.
- **A question holds back only what depends on it.** With independent work left it is marked `Delivery: file-only`: the course goes on, never asks it later and names it in the report. Without such work it is asked at once. A `PRD:` or `Pick:` question holds only the plans of its input, an error only what touches its files or scope; a mention in `## Code context` holds nothing.
- **One finished item is one step.** Planning, building and a bug run each count when they are done, a resumed one once; a new file raises no cap. `course.py` and its banner say `steps`.
- **A stop finishes what runs.** After a limit or your "stop" the course is `stopping`: the started step ends, nothing new starts. An ordinary end is refused while a bug run can go on or a handed-over file lacks its facts. An unfinished run is first in the next course.
- **The status names the hot file**, every `quick` with its state, and the questions kept for the report.
- Word budget of `loc-director` raised to 1255: the check for an open bug run and for waiting work is a step of every course.

## 2.39.12 — 2026-12-31

- **`loc-debug` takes the whole report.** One `debugger` carries every matter you name and every related defect it meets, in one `quick` file of `loc/inbox/` written by the new `quick_debug.py`: your words, the reproductions, the tests, the rounds and the exact next action. A cut run goes on from it.
- **Nothing is put off for its size.** The `architect` and the `judge` weigh all findings against your report and the aligned documents; every `fix` is done in the same run. The `deferred` file for a larger fix is gone.
- **Only what cannot be reproduced waits.** It becomes a question with an example answer, asked after everything else is done. The answer resumes the run at once; `abandon quick` ends it and leaves what is unfinished in one file for you. No answer: the question and the quick stay.
- **A test that shows your bug stays, also without a cause.** The `judge` confirms it, and it remains an ordinary failing test, never skipped. Only a new test the `judge` did not confirm may go, after a complete hand-over.
- **An open plan is never done twice.** `loc-debug` asks whether to take part or the whole of an open plan that covers the report. That plan is marked `**Paused:**`, which `check_plan.py --ready` and the queue respect, and comes back with what was done. A run is refused while `loc-planning` works.
- **A finished run is committed.** `commit_plan.py --quick <NNN>` commits what changed since the run started, never your earlier changes, and never pushes. Say that you want no commit and there is none.
- Word budgets raised for these texts: `debug.md` to 1260, `judge` to 1435, `plan.md` to 3425.

## 2.39.11 — 2026-12-31

- **One active brainstorm, also after approval.** An approved brainstorm stays the active one until everything in it is planned: `next_number.py` names it instead of creating another, also when the topic changed, and the session start says so. A new decision opens the same file again, under the same number.
- **A separate brainstorm only on your words.** `next_number.py --type brainstorm --separate "<your words>"` makes one beside the active one and keeps the words in its Source. Each of them can be opened again; no skill offers it.
- **`## Not planned` ends an open matter.** On approval every open matter becomes a decision or moves, word for word, to `## Not planned`, marked `(not planned)`. It is history: never planned, asked about or counted, so a brainstorm whose decisions are all planned closes. An old `(put off)` item moves there by itself, without a question.
- Word budgets raised for these texts: `loc-brainstorm` to 1010, `loc-planning` to 1125, its `plan.md` to 3405.

## 2.39.10 — 2026-12-31

- **A question is checked before it reaches you.** Sources and tests first, then the `architect` decides and the `judge` (new `Mode: answer`) checks it, for at most three rounds of corrections. An agreed answer is applied and recorded with its source; only what stays open becomes a question. Matters no work waits for are checked once, at the end of the plan. The new `pre_user.py` keeps the rounds, and `check_state.py` refuses a run that ends with a matter half checked.
- **A decision whose facts changed is asked at once.** `pre_user.py changed-fact` demands the decision in your words, what it was based on, what is true now, both sources, a new wording and what happens if it stays. Work that depends on it waits. After your answer the documents are corrected, the state's `documents` records them, and the same run resumes: no new plan, gate or count.
- **Documents are written all or none.** The new `document_update.py` writes `loc/PRD.md` and `CLAUDE.md` as one set, for plans, `loc-init` and `loc-debug`. A failed write puts the originals back and keeps the drafts; a failed restoration names what still holds the new text and the command that restores it. A document without a change is not touched.
- **An entry you did not accept is never let through as necessary.** It becomes a question. `## Decisions` and the removal of accepted text are protected like the goal and the scenarios.
- Narrow exceptions without a plan gate: an answered question of a running plan, documents that contradict a reported bug, and the first test command of a project that names none.
- Word budgets raised where the new steps need the room: the rules to 775 words in total, and eleven files.

## 2.39.9 — 2026-12-31

- **One failure, one file.** A failing test gets a signature from its id, the failure type and the message without times, line numbers, temporary paths, run ids and memory addresses (the new `failure_signature.py`). `leftover.py` compares it with every open `user` and `stuck` file: a known failure adds one `seen again` line to the file that has it, anything else is a new problem. `--file`, by which an agent chose the file by eye, is gone.
- **A complete handoff.** A failing test is handed over as a record: test, command, failure, unchanged output, expected behavior, related files, overlap scope, evidence and next action; from `loc-debug` also the bug, the hypotheses ruled out and the whole test. `leftover.py` refuses an incomplete one, and a run cannot close on one.
- **CI makes a file only for a new failure.** After a push, `leftover.py --ci-run <databaseId>` reads the log of a failed run, splits it into tests and writes one `stuck` file for the new ones; when all are known it makes none.
- A standalone review names the open file of a known failing test instead of reporting it again, and `loc-director` holds back work by the related files and scope of an error.
- Four word budgets raised by 15 to 30 words (`loc-qa`, its orchestrate reference, `review.md`, `debug.md`): the record's commands need the room.

## 2.39.8 — 2026-12-31

- **A lost report follows one procedure everywhere.** An empty, cut or short report is asked for again from the same agent: attempts 1–3 alone, then the `architect` before each of 4–6. A whole report ends it at once; `stuck` or a lost sixth fails the round. There is no seventh attempt and no replacement agent. A lost `architect` assesses itself.
- **The attempts are kept.** The new `lost_report.py` tells whether a report is lost, records each attempt in the run's state file or note and says what to do next, so a resume goes on with the count. `check_state.py` refuses a changed history, and a plan cannot close with a lost report nobody handed on.
- **What stays lost is named.** In a plan or a bug search it goes to the handoff file with every attempt. A standalone review becomes `Status: incomplete` with `## Missing coverage`, and running it again reviews only the missing part. Elsewhere the run says `Status: stopped: technical` and creates no inbox file.
- Word budgets raised where the procedure needs the room: the rules to 765 words in total, and eleven files by 5 to 110 words.

## 2.39.7 — 2026-12-31

- **A recommendation is not an answer.** Planning and building wait before doing work that depends on an unanswered question; only independent work may continue. Rejecting a recommendation does not create a `deferred` item by itself.
- **An answer stays in the inbox until it is used.** A `question` or `user` file with a `Resolution` loses its `U` marker but stays active. Explicitly run `loc-planning` or `loc-orchestrate` to take up the answer and archive it; recording the answer alone does not resume an agent. A final answer with nothing left can be archived without a resume, and historical answers stay readable.
- **An incomplete handoff blocks closure.** An active `user` or `stuck` file needs its source, problem and evidence, and a `suggest:` action. A `stuck` file must say what remains.

## 2.39.6 — 2026-12-27

- **One file per question.** Every question for you, from planning, building or testing, gets its own `question` file with its options. The plan's `U` file no longer has a `Questions` part: it holds errors and what only you can look at, each with a suggestion.
- **One open brainstorm.** Notes go into the one that is open; a new one starts only after you approve it. The "separate brainstorm" option is gone, and an approved one waiting for its plan no longer blocks a new topic.
- **A `U` file can be planned.** `loc-planning <NNN>` takes the errors of a `U-user` file as its input, without a second verdict of the judge.
- **A project's `qa-*` skills run before the verdict**, and a check the plan made outdated on purpose is updated in the skill.
- **A weakened test is put back.** `loc-qa` restores a test that lost an assertion, was skipped or deleted, from the copy made at the plan's start, and runs it before the verdict.
- Removed: the script of the old checks page. The migration of an old `loc/` writes manual checks into a `U-user` file; an old `checks.html` is still listed.

## 2.39.5 — 2026-12-27

- **An old error no longer spoils a plan's verdict.** `loc-qa` decides APPROVED or NOT APPROVED on the plan's own tests and the review, before it runs the older tests. Those are still run and what the plan broke is still fixed, before the commit, but they no longer change the verdict.
- **An old error waits for you.** A failing test the plan did not cause goes to the plan's `U` file, also in a `loc-director` course, and the report names it: "old error, not caused by this plan: <test>".
- A project's `qa-*` skills run with the older tests; a failure goes to the `judge` like theirs.

## 2.39.4 — 2026-12-26

- **The judge comes before any fixing and sees every finding**, suggestions and those the code contradicts included. `fix` is fixed and nobody drops it later; `enough` is recorded with its reason. A failing test is never `enough`: the judge says which is wrong, the test or the code, quoting the criterion.
- **Rounds 4–6 need the architect's word.** Before each, the `architect` says per error `continue`, with how to fix it, or `stuck`. What is stuck goes to the plan's `U` file at once instead of using up the rounds. The plan gate, `loc-debug` and a failing search follow the same rule; a search had only three rounds.
- **`loc-qa` checks its tests before it fixes code.** For each finding to fix, a test must fail and show the whole problem; otherwise the test is rewritten, not the code. Nothing is broken on purpose and no older code is brought back to see a test fail.
- **What no test can reach is fixed and reviewed by the golden rule**, not looked at once.
- **The older tests are fixed too.** `loc-qa` still runs only those the change can break, single tests by name, never the whole set. The judge names the cause of each failure: the plan broke the code (fixed), the plan changed the behaviour on purpose (the test is updated), or the plan did not cause it (recorded, not fixed).
- **A passed test counts for the code it ran on.** It runs again only when that code has changed.
- **Your section of `CLAUDE.md` is safe.** A `## ` section marked `READ-ONLY FOR AI` is refused to the edit tools by a hook (a shell command is not caught), and it wins over the skills.
- **A test leaves no file in the project.** The `qa` agent's tests write to a temporary folder and remove it.

## 2.39.3 — 2026-12-26

- **`loc-qa` no longer runs the whole test set at a plan's end.** The set grew with every plan, and most of it could not be affected by the change. It now runs, once, only the tests the change can break: those that run a changed file, directly or through code that uses it. A test it cannot tell about is run. The report names what ran and how many test files were left out.
- **`loc-debug` does the same after a fix**, and so does a change made outside a plan (core rule 7a), instead of the project's whole suite.
- **`loc-review` can run all tests**, e2e included (`loc-review run-tests`, a scope of its own, and part of `everything`). Each failure becomes a finding the `judge` weighs; nothing is fixed.

## 2.39.2 — 2026-12-26

- **Something now checks `loc/PATTERNS.md`.** Every plan added entries and nothing removed the wrong or outdated ones, though each plan reads them. `loc-init` in an existing project goes through the whole file: an entry goes or is corrected only when the code or a project file shows why and the `judge` agrees. One that nothing contradicts stays. The old text is kept in `loc/state/patterns-review.md`.
- **`loc-review` has a new scope, `Patterns`** (`loc-review patterns`), which does the same. Its question now takes several answers: tick all four to review everything, or call `loc-review everything`.

## 2.39.1 — 2026-12-26

- **`loc-init` no longer asks what the `judge` can answer.** Setting an existing project right used to stop on one question with every draft in full. Now the `framer` drafts each change of `loc/PRD.md` and `CLAUDE.md` with its source, the `architect` checks the wording and the `judge` whether the source says it, by the golden rule; then both files are written and the report says in at most five lines what changed. You are asked only about a part no file describes, or before what the goal, the core idea or a scenario promises would change.
- **Old files are translated at once.** 2.39.0 had put the translation behind that question; after a "no" nothing named the files again.
- **An old `loc/` is migrated without asking.** The session start used to tell you to run `loc-init` yourself.
- **`loc-init <NNN>` in an existing project goes the same way:** what it takes from a brainstorm is checked by the `judge` before it is written.

## 2.39.0 — 2026-12-26

- **The review finds, the tests fix.** At the end of a plan the `rubber-duck`, the code review and, with a user interface, the `design-critic` look at the whole change once, not until they are satisfied. What the `judge` wants fixed goes into `loc/state/<NNN>/findings.json`. `loc-qa` writes the tests of the acceptance criteria before it reads that list, so a test checks the behaviour, not the bug; then each finding needs a test that fails because of it, and the code is fixed on that test. A finding no test can reach is fixed too, with one more code review of those fixes alone.
- **No finding gets lost.** Each ends as `tested`, `untested`, `false` or `left`; `check_state.py` refuses the journal and a finished plan while one is `open`, so a run cut between the review and the fixes goes on from the list. Runs begun or finished in the older flow stay valid.
- **`loc-debug` works in its own agent** (`debugger`). The search, its dead ends and the test runs no longer fill your session. When the bug cannot be reproduced, you get one question and the same agent goes on with the answer.
- **`loc-init` reads an existing project in an agent** (`framer`): it drafts the missing parts of `loc/PRD.md` and `CLAUDE.md`, lists what is out of date and, after your yes, writes both files, translates old ones and migrates. Nothing is written in them before the yes. A new project starts no such agent.
- **`loc-review` works in its own agent** (`reviewer`): your session settles what to review and gets one merged list, every finding checked against the code and weighed by the `judge`.

## 2.38.1 — 2026-12-25

- **DO NOT GUESS ANYTHING.** The first sentence of the core rules and of a project's `CLAUDE.md` (`loc-init` adds it to an existing one, under its title), repeated in `loc-brainstorm` and `loc-planning`. A brainstorm had proposed a decision from the names of steps, the user approved it, and only planning read the code and found it wrong.
- **Every decision says where its code fact was read.** It ends with ``(code: `src/app.py:184-190`)``, or `(code: none)` when it rests on no code. `inbox_owner.py --director` refuses to hand over an approved brainstorm without it, and `agent_gate` refuses the planner; both check that the file and the lines exist, not that they say what the decision claims: the planner reads them for that. A brainstorm written before this version needs the marks before it is planned; decisions already planned or moved into the project do not.
- A premise the code proves wrong is reported as the model's error. The notes of a state file say what was seen, never a guess at who did it or why.
- **`loc-init` writes `CLAUDE.md` once.** The question that sets a project up also shows drafts of the test command, `Invariants`, `Limits` and `User language`, and every section, `## Frontend` included, is filled in one write. A tool that keeps the file in its system prompt (OpenCode) read the whole conversation again after each change.
- Budgets: rules 680 words, `loc-brainstorm` 1000, `loc-init` 950, `loc-planning` `plan.md` 3300.

## 2.38.0 — 2026-12-25

- **`loc/PRD.md` and `CLAUDE.md` change without a wall of text.** `loc-planning` used to show the full wording of every entry and ask for a click before the plan. Now the planner drafts the changes in copies of both files (`scripts/frame_draft.py`), names the accepted decision each one follows from, and its agents weigh the plan by the copies. After the plan's gate the `architect` checks how the entries are written, the `judge` whether you accepted them, and both files are written in one step or not at all. The report says what changed in at most five lines; the plan keeps the old wording.
- **You are asked only about what you never agreed to.** A plan that would remove something the input does not mention stops at once with one question in plain words: what happens, how it came out, what a "no" means.
- **Every plan has an input you accepted.** `loc-planning` called with a sentence, or after a talk, first writes a brainstorm from it by itself: each decision quotes your words, what the model added is marked as an assumption. It does not touch the active brainstorm and ends in `loc/inbox/done/`. An assumption can only add a detail, never remove or rewrite a point; neither it nor a review finding can change the goal, the core idea, the scenarios or the priorities.
- `agent_gate` checks the planner's input instead of a note saying that a check was done: an unanswered question or a plan that needs no rework is refused too.

## 2.37.5 — 2026-12-25

- **One active brainstorm, enforced.** `next_number.py --type brainstorm` created a second brainstorm without a word, and an approved one looked finished. The script now refuses while `loc/inbox/` holds one, open or approved, and names the one to continue; `--separate` with the user's words asking for it creates another. `loc-brainstorm` never offers a separate one, and the session start list says that an approved brainstorm stays active until it is planned.

## 2.37.4 — 2026-12-24

- **OpenCode: agents can start agents.** OpenCode lets an agent start no other agent by default ("Subagent depth limit reached (1)"), so the planner ran without its architect and critic, and the orchestrator without the designer, the reviewers, the judge and QA. The install now sets `experimental.subagent_depth` to 3 in `opencode.json`. A value of your own stays; when it is below 3, the install says what to change.

## 2.37.3 — 2026-12-23

- **A refused skill says which directory was checked.** Before a project is set up, `skill_gate` refused with "waits until the project is set up" and nothing more. It now names the directory and the missing `loc/PRD.md`, and when a subdirectory holds a project, it says so and that the plugin works only where the session was opened.

## 2.37.2 — 2026-12-23

- **OpenCode: the plugin can be switched off for one directory.** A file `.masterskills-off` in the directory OpenCode was started in turns it off at once, without a restart: no rules, no hooks, its skills not listed, its skills and agents refused. Deleting the file turns it on. OpenCode still names the agents in its `task` tool.
- **OpenCode: the session start text follows the directory.** It was made once per session and stayed wrong after `git init` had turned the directory into a project.

## 2.37.1 — 2026-12-23

- **`loc-eval` does not ask for an address already typed.** The address stood in a sentence a smaller model read as empty, so it asked for it again. It is now marked, and the skill asks only when nothing was typed.

## 2.37.0 — 2026-12-23

- **New skill `loc-eval`.** `/masterskills:loc-eval <address or path>` in an empty directory fetches a git repository (its newest tag) and follows the `EVAL.md` in it. The plugin holds nothing of its content. Only the user starts it, and the model does not see it in its list. In such a directory every other skill refuses, and the session start does not ask for `loc-init`. In OpenCode it is a command only.
- **A line kept in the PRD review exempts only itself.** `Kept: - D-01 — … — <reason>` was cut at the first dash, so later history in D-01 passed the check.

## 2.36.1 — 2026-12-23

- **Each plan starts a new agent.** With `loc-director`, a new plan could be handed to an agent still alive from an earlier one, with all its context. A core rule and the director now forbid it, and `agent_gate` denies a `SendMessage` that carries a start prompt or names a plan whose run has not begun. Within its own plan the same agent still goes on: fixes, answered questions, a lost report.

## 2.36.0 — 2026-12-22

`loc/PRD.md` and `CLAUDE.md` stay current after planning, and planning asks less (brainstorm 031).

- **Format 8.** `loc-init` reviews `loc/PRD.md` and `CLAUDE.md` once per project against the code: decision history, states between plans and anything the code no longer has go, after one question to the user; it runs the project's tests, since some pin PRD sentences. `loc/` reaches format 8 only after that review (`format_check.py` P8-01; `loc/state/prd-review.md` keeps the old lines).
- **What goes away.** Before the plan, the PRD check lists everything the input abolishes and greps `loc/PRD.md` and `CLAUDE.md` for it. The `PRD:` question opens with three short lists, Goes away, Changes, Is added; the PRD describes the target, never a state between plans.
- **Decisions without history.** A changed decision keeps its number and is rewritten in full; its old line goes to the plan. `scripts/prd_lint.py` finds, in `loc/PRD.md` and `CLAUDE.md`, `replaces D-03`, `partly replaced`, `until plan 4` and the like.
- **An answer can reopen the PRD check.** The record now carries the time; `agent_gate` refuses to start or resume the planner (`SendMessage` too) while a question answered after it waits for the check to be done again.
- **What works today is cited, never asked.** Each `###` matter of a question file says what is new and why the code, the PRD or a mockup does not answer it; the architect cites the `file:line` instead. `loc-brainstorm` keeps such facts as notes, not open items.
- **Not defended against** stays in the plan for reviewers; the report names only an effect the user will notice, in plain words.

## 2.35.2 — 2026-12-22

- After a plugin update, Claude Code can restore a skill's text from the version last used in a long session, after compaction. The session-start note now names the installed version and its directory: a skill text from another directory is an older copy, and the model reads `SKILL.md` from the installed one instead (issue #75).

## 2.35.1 — 2026-12-22

- README: the flow and the golden rule are drawn pictures, light and dark (`docs/img/`, made by `docs/img/build.py`), in place of the Mermaid and text diagrams; the paragraph under them is four short points (issue #69). No skill changes.

## 2.35.0 — 2026-12-22

One default flow, from a new project to a commit (issue #67; brainstorm 024, review 029).

- **Golden rule.** Every gate (the plan, the review, the tests, `loc-debug`) gets 3 rounds alone and 3 with the `architect`, then the work closes. There is no round 7. What is left goes to one `U` file; in a `loc-director` course to a `stuck` file, planned and built once more, and only then to the `U` file (`scripts/leftover.py` chooses). A search milestone's metric gate stays at 3 rounds.
- **Review before the tests.** After the milestones the `rubber-duck` looks once, `code-review` and the `design-critic` look until the fixes are clean, and the `judge` weighs all their findings. Then `loc-qa` writes the e2e tests of what the plan changed, fixes the test or the code, and runs the whole e2e set once without fixing. A plan closes with a criterion unmet too, named in its `## Resolution` and its commit (`commit_plan.py --unmet`).
- **One file for the user.** `NNN-U-user-….md` with Errors, To look at and Questions replaces the checks sheet, the QA file and the plan's question file. A checks sheet left by an older version can still be rated.
- **A new project starts with a brainstorm.** `loc-init` sets nothing up until the brainstorm says what the project is for, who uses it, what it stands on, what it is built with and what comes first; then it asks, and fills `CLAUDE.md` and `loc/PRD.md` from it. Until then `hooks/skill_gate.py` refuses the other skills. A `loc-*` skill or command that is not the plugin's moves to `loc/tmp/`.
- `loc-brainstorm` is a playground: contradictions stay until you say to go with it, then one round of questions clears them up. `loc-planning` asks everything in one round before the plan. A visual direction is chosen in `loc-planning`.
- Brainstorms and plans have a `## User's section`, written only when the user asks.
- `loc-review` without a scope recommends `Everything`: the product, the test suite and walkthroughs, one after another. The judge's verdict stands next to each finding.
- `loc-diagram` runs only on request, in the new `diagrammer` agent: plain words in the boxes, `file:line` in the file. The new `journal` agent writes a plan's entry.
- `loc-debug` follows the golden rule, and its test enters the e2e test plan. A change outside a plan runs the project's tests and is committed only when the user asks (rule 7a).
- The CI check after a push names the pushed commit, sees PowerShell pushes too, reads the run of every workflow, and comes back at session start until all have finished, for at most a day.
- The whole-plugin review before this release (19 findings, all fixed):
  - A filled `U` or `stuck` file is no longer called an empty template at session start, and a new project in its brainstorm is told neither to fill the frame nor to migrate.
  - `loc-director`: past the time limit no new step starts, planning included, and a planning under way is finished first. Fresh stuck files are items without asking; `stuck_list.py` shows only those that need the user's word, and `check_plan.py` accepts the approval it records.
  - `loc-debug`: a fix too large for one change becomes a `deferred` file; the `U` file is for a bug without a cause after round 6.
  - A plan run names a due suite review in its report and never starts one.
  - `leftover.py` keeps bugs with similar names in separate files, a `deferred` file about something stuck is no stuck file, `check_state.py` accepts the `U` file as a deviation's question, and test files with non-ASCII names are mapped.
  - The `qa` agent can ask again for a lost report.
- `agent_gate` stops a plan only for a `PRD:` question it depends on.
- Budget: rules 645 words.

## 2.34.1 — 2026-12-19

Fixes of the reviews of 2.34.0 (issue #65; brainstorm 024, reviews 026–028).

- `loc-init` upgrades an existing `open-code.bat` instead of renewing it: only the block between `@rem masterskills: begin` and `@rem masterskills: end` is replaced, so a project's own lines (a bridge that starts a local server) survive. A launcher made before the markers keeps every line that is not the plugin's and gets the block in place of its installer call. Format item P7-11 checks only that block.
- The SessionStart hook also runs on a resumed session (`--resume`, `--continue`), so the core rules and the open inbox are there too.
- `search_log.py --confirm` records the full metric after a quick-metric search stopped on its budget or by giving up; a result meeting the target ends as `stopped: target`. The search reference's Close step says so.
- `scenarios/run.py` removes a test project on Python before 3.12 too (`onerror`; `onexc` only from 3.12).
- `scenarios/README.md` lists scenario 10.
- Tests: a whole older plan still passes `check_plan.py --ready`; every test script runs with `python -B`; `__main__` blocks end their files; duplicated checks removed; the OpenCode build tests share one build.

## 2.34.0 — 2026-12-13

- A milestone holds no check: no proof, test, `ui_check.py`, design review or performer (issue #61; brainstorm 022, B-17 and B-26 replaced). The orchestrator builds the milestones one after another, and one QA step at the plan's end checks everything once: the tests of `## Acceptance criteria`, the whole suite with its e2e tests, `ui_check.py` and screenshots of the changed pages with the full design review, the code review. Before, every code milestone ran the project's `Fast tests:` command in each gate round, so a plan ran the same suite many times for changes of seconds.
- `check_plan.py` rejects `**Proof:**`, `**Performer:**` and `**No tests:**` in a milestone (only a search milestone keeps its `search_log.py --check` proof); `--ready` lets them through, so an older plan still runs, and the orchestrator does not run them. `**Kind:**` is `build` (the default) or `search`.
- A `**Manual check:**` needs no performer: the orchestrator puts every one, and the look of every changed screen, on the checks sheet after the QA step; the sheet stops no work, it is never a question. A `fix` rating becomes a `deferred` file, and the plan made from it adds the check again with `--again`.
- The `design-critic` has no light mode; the frame and format 7 item P7-05 ask only for a test command. A `Fast tests:` line already in a project's `CLAUDE.md` does no harm and may be removed.

## 2.33.0 — 2026-12-13

- `loc-review` has a fourth scope, `Walkthroughs` (argument `walkthroughs [<input>]`; brainstorm 022, B-40…B-43): the `researcher` in `Mode: walkthroughs` writes 5–8 numbered stories of what the product does in realistic situations, from the requirements, the PRD `Scenarios` and the code (a named brainstorm or plan overrides the code where it changes behaviour) to `loc/review/`; the `rubber-duck` judges whether they hang together. No diff is needed; findings carry the source `[walkthrough]`. Never run inside another scope or a QA step.
- The whole-plugin review before this release (brainstorm 023): the scope question keeps four options (`AskUserQuestion`'s limit), the stories file name holds the input so a second review the same day does not overwrite it, and the `rubber-duck` judges only the stories in a walkthrough review.
- Budget: `rubber-duck` 860.

## 2.32.20 — 2026-12-13

- The no-overlap rule is turned round (brainstorm 022, B-54 replaces B-48): a project `qa-*` skill never checks what the plugin's part and e2e tests cover; the tests are the base. `loc-qa` reports a skill check that repeats a mapped test as an OVERLAP row, a Non-blocking finding in the QA step fixed in the skill, never by dropping the test. The parts map loses its `Left to` column (P7-09 no longer reads `qa-paths:`); `init_project.py` replaces the 2.32.19 rule line in an existing `CLAUDE.md`.
- `scenarios/run.py` answers a question a step stops on "as recommended", up to three times a step, and reports how many it answered, so a scenario run no longer ends half-way on a judge's question.
- Budget: `loc-qa` `SKILL.md` 1250.

## 2.32.19 — 2026-12-12

- `loc/` format 7 has acceptance criteria (brainstorm 022, B-46, B-48…B-53): `scripts/format_check.py` checks 13 items (`skills/loc-init/references/format.md`): the `loc/` directories, the PRD frame and headings, every `CLAUDE.md` section in English, a test command and a `Fast tests:` line, the new `## Tests` rule, `loc/TEST-PLAN.md` (a)–(f), the parts map, no plan or run of the format 5 flow, the launchers, `.gitignore` and settings. `migrate.py` writes `loc/VERSION` 7 only when every item passes, otherwise lists them in `failed`; `init_project.py` reports them as `format`, so a new project is checked too, and `loc-init` shows each failed item with who fixes it.
- The parts map, section (f) of `loc/TEST-PLAN.md` (`scripts/parts_map.py`): one test file per part of the product, one e2e test per PRD scenario that works, and nothing a project `qa-*` skill checks (named under `Left to`). `loc-qa` keeps it in the QA step (`references/parts.md`); the migration lists existing test files as unmapped and changes no test. `loc-init` creates `loc/TEST-PLAN.md` with an empty map.
- `CLAUDE.md` gets `## Tests` with the rule that the plugin's part and e2e tests never cover what a project `qa-*` skill checks; the frame asks for a `Fast tests:` line (`none yet` before a suite exists).
- `open-code.bat` that differs from the launcher is rewritten when this machine's OpenCode build is known, so it always updates the plugin from origin/main.
- Budgets: `loc-init` `SKILL.md` 870 and `frame.md` 960, `loc-qa` 1230.

## 2.32.18 — 2026-12-12

- Scenarios run by a script (brainstorm 022, B-18, B-21, B-38): `python -B scenarios/run.py <NN>` sets up the test project from the scenario's ```` ```sh ```` Setup block, runs its steps as `claude -p` sessions with the plugin under test and prints `PASS`, `FAIL` or `MANUAL` per expected item with evidence from disk (an item ending in `Check: \`<command>\` → \`<text>\``), exit `1` on a fail. `--check <project>` only checks; `--compare <git ref>` runs the same scenario on that ref and on this tree and writes time, tokens, cost and seeded defects found to `loc/`, a report only.
- Scenario 06 is now automated: an approved brainstorm with five acceptance criteria, three of them seeded defects, through `loc-planning` and `loc-orchestrate` with one QA step at the end. Scenarios 05, 08 and 09 describe the format 6 flow (acceptance criteria from the brainstorm, no test-suite milestone, the QA step closing what the plan resolved).

## 2.32.17 — 2026-12-12

- Lighter plan runs (brainstorm 022): a milestone is built and proved with the project's `Fast tests:` command, nothing more; no test author, no red gate, no quick code review per milestone. The plan is checked once, in one QA step at its end run by the `orchestrator` (`references/qa.md`): `loc-qa` writes a test for each acceptance criterion and runs the whole suite, `rubber-duck`, `code-review` and, for a screen, the `design-critic` review once, the `judge` weighs the findings, the fixes follow, at most 3 rounds (a stuck QA's triage may give `retry` once, rounds 4–6). A small `enough` finding in a file the run changed is fixed in the same round, with no deferred file.
- Plans have `## Acceptance criteria` (`- AC-NN: …`) in place of per-milestone `**Criteria:**`: copied from the brainstorm (which now keeps them per decision), drafted and accepted by you in one question for a PRD heading or a task (`Criteria: accepted <date>` in the note, which the start gate checks), derived from `fix` findings for a review, deferred or stuck. A proof is a command with its output or `AC-NN`; a code milestone runs the `Fast tests:` command; `**No tests:**` is for documents only. Milestone limits: easy 24, medium 16, hard 12. No `pm` when the new plan is the only open one.
- The judge never lets a real defect pass for lack of a criterion: its `fix` then carries a new criterion, added to the plan as `(added in run)` and tested; when neither `loc/PRD.md` nor `CLAUDE.md` says what is correct it returns a `question` with recommended text. The report lists every added criterion; rejecting one makes a deferred file.
- `loc-qa` changes tests and `loc/TEST-PLAN.md` only, sets up a test suite (framework, test command, `Fast tests:` line, TEST-PLAN) where there is none, and gives a PASS/FAIL row per criterion. `loc-review` is standalone only.
- `loc/` format 6: `migrate.py` marks open plans `**Status:** needs rework (format 6)` and renames the state file of an unfinished run to `<NNN>.format5.json`. `check_plan.py --ready` refuses such a plan; the repair question, the session start and a director course list them, and `loc-planning <NNN>` reworks each into a new plan (its `K<n>` criteria become `AC-NN`) and closes the old one with `→ reworked into`.
- Removed: the `test-author` agent and `references/tests.md`.
- Budgets: `loc-planning` `SKILL.md` 1100 and `plan.md` 3250, `loc-qa` 1200, `loc-director` 930, `loc-brainstorm` 850, `loc-init` `frame.md` 900, agents `architect` 720 and `judge` 850.

## 2.32.16 — 2026-12-12

- The frame check covers what the reviewers weigh by: `frame.py` also reports `CLAUDE.md` `## Invariants`, `## Limits` and `## User language` (a missing heading counts as empty, an explicit `- none` as filled) and a `loc/` older than the current format. Before, a project with a developer `CLAUDE.md` and a format-1 `loc/` passed, and plans ran with nothing for the judge, the architect and the critics to weigh by.
- One repair question before anything else: `loc-planning`, `loc-orchestrate` and `loc-director` (also on a resumed course) ask one blocking question listing each repair step with its drafted text: **Repair now** migrates `loc/` through `loc-init`, writes the accepted drafts and carries on with the command; **No, stop** changes nothing and starts no agent. `frame.md` drafts `Invariants`, `Limits` and `User language` from the code and the conversation.
- Budgets: `loc-planning` `SKILL.md` 960, `loc-director` `SKILL.md` 910.

## 2.32.15 — 2026-12-12

- `opencode-install.bat` always installs `origin/main`: it fetches `main` and builds from a detached worktree in `tmp/opencode-main`, so the branch and files checked out in the repository are left alone. Before, it ran `git pull` and built the working tree, so a clone on a feature branch installed that branch. `opencode/build.py --source` names the repository whose installer `open-code.bat` calls, so projects never call the worktree's copy.

## 2.32.14 — 2026-12-12

- Planning runs in its own `planner` agent, like plan execution in the `orchestrator` (D-01, B-04): `loc-planning` keeps the frame and PRD check in the main session, records `PRD check: done <date>` in the note `loc/state/plan-<key>.md` and starts the planner, whose procedure is the new `references/plan.md`. The planner never asks the user (D-02, B-05): a divergent `Pick:` or a `PRD:` question raised after the gate is a file named in its report; the main session asks it with `AskUserQuestion` and resumes the same agent with `SendMessage`. Only a failed resume starts a fresh agent, from the note or the state file (B-07, B-08). `loc-orchestrate` resumes the same orchestrator the same way.
- New hook `agent_gate.py` (D-03, B-06, B-09): the start of the `planner` or `orchestrator` is denied while the frame is missing, `loc/` is in an old format or a `PRD:` question for the work is open, and the planner's start until the PRD check is recorded, so no skill text can skip the checks.
- OpenCode: the planner gets `task` like the orchestrator, the gate runs on `task`, and a `SendMessage` resume is built as its fallback, a fresh agent.
- A `Pick:` question for a `loc/PRD.md` heading or plain text names a command that works after the answer: `/masterskills:loc-planning` with the question's own number, its `**Source:**` carrying `key <key>` as `PRD:` questions do, and the resumed run takes that key, so it finds the same note and divergent log. Before, the command named an inbox number such an input does not have.
- A `PRD:` question for a `loc/PRD.md` heading or plain text restricts that text in `--source` to one line without double quotes, dollar signs, backticks or backslashes, as `Pick:` questions do, so the shell leaves its `key <key>` intact and the start gate still tells inputs apart. Before, a quote or a dollar sign in the task text could cut the key off, and the open question then blocked every planner start.
- The start gate compares a slug key only with the `key <key>` that ends a `PRD:` question's Source, never with a word of its heading, and takes only today's `PRD check: done` record, so a note kept from an earlier run no longer lets a later one skip the check. In OpenCode the plugin's agents have no prefix, so a project agent named `planner` or `orchestrator` is gated too.
- The `planner` and `orchestrator` get `SendMessage`, so a worker's lost report can be asked for again from the same agent as their rules say.
- Budgets: `loc-planning` `SKILL.md` 930, its `plan.md` 3150, its `prd.md` 900.

## 2.32.13 — 2026-12-10

- A divergent choice (a name, a text, a visual direction, a concept the user has not decided) is made by `loc-planning` before the plan, no longer by a `**Kind:** divergent` milestone in `loc-orchestrate`. The variants (visual ones as `designer` sketches with screenshots) go to the `design-critic`, the user picks with `AskUserQuestion`, and the plan builds only the pick as a proof milestone; a lasting pick goes into `loc/PRD.md` or the `## Frontend` of `CLAUDE.md`. Unanswered, it waits as a `Pick:` question, no plan is written, and `loc-director` leaves the item waiting. Before, the run built the recommended variant before the user picked, and another pick at the plan's end meant a deferred rework. `references/divergent.md` moves to `loc-planning`; `check_plan.py` rejects a divergent milestone; `divergent_log.py` loses `--built` and `--by` (a pick is the user's). A plan written before with a divergent milestone stops at `check_plan.py --ready`: plan its input again; a user's pick already in its log counts. The designer keeps a sketch's tokens inside the sketch, never in the project's tokens file. Budget: `loc-planning` `SKILL.md` 3150.

## 2.32.12 — 2026-11-28

- `loc-planning` checks `loc/PRD.md` and `CLAUDE.md` before writing a plan: a goal, scenario, lasting decision, invariant, limit or visual direction the input settles or relies on and the files lack is asked at once with `AskUserQuestion`, and no plan is written until the user answers. Budgets: `loc-planning` `SKILL.md` 3100, its `prd.md` 880, `loc-director` 880. A `PRD:` question asked before the plan names its input and ends with how to plan it after the answer; `loc-director` leaves such an item waiting for the user, never runs it again before the answer, and a second run reuses the open question instead of asking again, and once it is answered applies the answer and plans. Before, the check ran after the plan's gate, so the architect, judge, pm and critics could reject work for a point still waiting in an unanswered `PRD:` question.

## 2.32.11 — 2026-11-27

- At the end of a plan the final review runs before QA. Its fixes are now the last code changes, and the full suite runs once after them; before, QA ran first and the final review's fixes were checked only by the proofs of the milestones they touched. A stuck final review is triaged at once, so a `retry` (which changes code) also comes before QA; the closing check and the triage of other open points stay after QA, now without `retry` (the architect is told QA has run). A fix made in a QA round and the tests `loc-qa` writes are not reviewed before the commit: the fix is small and targeted, the tests wait for the next whole-suite review. Budgets: `run.md` 1600, `stuck.md` 950.

## 2.32.10 — 2026-11-26

- Tests only: the copy of the word limits in `tests/test_ideas.py` is gone. A test now runs `measure.py` and fails when a file is over its limit, so a raise changes `measure.py` alone.

## 2.32.9 — 2026-11-26

- Redundant tests are removed by the plugin, not only added. The final review flags a new test that repeats an existing test or layer, or checks the exact wording of text the user reads, as Non-blocking; the fix removes it, recorded as a deviation. `loc-qa` measures the suite with the new `suite_size.py`: when the tests are over twice the code, or grew by half since the last whole-suite review, it reports `suite review due`, and the orchestrator then runs `loc-review tests` (the whole test suite, without asking), whose review file is planned like any other. The `TEST-PLAN.md` template says a duplicate is removed, a browser starts once per run and the exact wording of user text is not tested. Word limits raised: `loc-review` `SKILL.md` 1300, `loc-qa` 1100, `run.md` 1550, `rubber-duck` 830.

## 2.32.8 — 2026-11-26

- A milestone runs only its own proof. The layers of `TEST-PLAN.md` (a) no longer run after each milestone: a layer marked "fast, after every milestone" was often the whole suite, run again after every milestone. The full suite still runs once, in `loc-qa`. A UI milestone still checks its own pages with `ui_check.py` in its proof. The `TEST-PLAN.md` template no longer offers "after every milestone"; reviewers ask whether a gate layer or a proof runs a test, not whether it runs after each change.
- The 2.32.7 rule is withdrawn: a proof the `600000` ms timeout kills is no failure and runs again in the background, waited for at most 3×10 minutes, as before. A proof can be slow without hanging, and the rule sent the orchestrator to fix working code.

## 2.32.7 — 2026-11-25

- Withdrawn before release (2.32.8): a proof killed by the timeout was to count as a hang.

## 2.32.6 — 2026-11-25

- code-review, in a milestone gate and in `loc-review`, no longer runs the test suite or the proofs: they already run in the orchestrator's step 3 and in QA. To confirm a finding it runs at most one short test, in the foreground, waiting for its result. A reviewer that ran the suite itself wrote its report without the result and left the shell running. Word limit raised: `gates.md` 1250. OpenCode's code-review agent, which cannot run commands, runs nothing.

## 2.32.5 — 2026-11-25

- `loc-review` called with no range, paths or requirements asks what to cover: `Recent changes` (the old default), `Whole product` (all code but the tests, against `PRD.md` and `CLAUDE.md`) or `Whole test suite` (all tests, against `TEST-PLAN.md` and `PRD.md`, asking whether each can fail on wrong code). Test paths come from `TEST-PLAN.md` or `CLAUDE.md`, else are found at any depth; a project with no tests gets no test-suite review. `review_diff.py` gets `--from empty` (the whole project) and `--exclude`, and refuses an empty `--paths`; it no longer puts the file list on git's command line, which failed on Windows for a whole-project review. Over 150 files, `loc-review` asks which directories to cover. Word limit raised: `loc-review` `SKILL.md` 1200.

## 2.32.4 — 2026-11-25

- Tests get reviewed as tests. The code-review of a milestone and of the final review also flags a test that cannot fail on wrong code, compares with values copied from the source, or matches part of a value. The `rubber-duck` checks each new or changed test: it fails on wrong code, it checks the project's code and not a copy, every criterion's behaviour has one, and `TEST-PLAN.md` (when the project has one) runs it after the change it guards. A test that cannot fail on the wrong result it guards is Blocking, also in a milestone gate, and the judge marks it `fix`. Whoever writes a test after the code (the orchestrator, `loc-qa`) takes expected values from the criterion or the data, never copied from the code, and the `test-author` never matches part of a value. Word limits raised: `gates.md` 1200, `rubber-duck` 780, `judge` 800, `loc-review` 1000.

## 2.32.3 — 2026-11-25

- The orchestrator no longer leaves background shells running. A new **Long commands** rule in `run.md` covers every proof, test run and metric (search, divergent, reruns, QA included): the foreground with a `600000` ms timeout, never two at once; only one that cannot finish in time goes to the background, waited for at most three times 10 minutes, then stopped and counted as a failed round (`exceeds the time limit`). Background commands are stopped before a milestone becomes done or stuck, before the QA gate, the final review and every stop or report; the orchestrator gets the `TaskStop` tool for it.

## 2.32.2 — 2026-11-25

- Pre-release review fixes: a milestone gate passes when nothing the judge marked `fix` is left (an `enough` no longer makes it stuck), a `challenges D-NN` there goes to the architect, a milestone with no changed files skips the quick review, and a manual-check fix gets the quick review again.
- A `pending` entry carries its category (`<file:line> — <blocking|non-blocking>: <finding>`); a location without a line is accepted.
- The judge's milestone rule replaces its general steps 2 and 3.
- OpenCode's code-review agent: `low` is now the quickest level, as in Claude Code.

## 2.32.1 — 2026-11-25

- The milestone's quick review calls the `judge` when a round has a Blocking finding, with one question, "is it really blocking?": the orchestrator no longer judges its own code alone. A finding the judge calls `enough` goes to `pending` and is weighed again in the final review.

## 2.32.0 — 2026-11-25

- **A quick review per milestone, the full review at the end.** Each milestone gets a `M<n>/code-review` gate again, quick: code-review `low` on its files, only Blocking findings fixed, no judge and no rubber-duck. Its Non-blocking findings wait in the gate's `pending` list. The final review is back to how it was before 2.30.0: rubber-duck and code-review on the whole plan; the judge weighs Blocking and Non-blocking findings, the milestones' `pending` ones included; everything it marks `fix` is fixed, and a challenged decision goes to the architect. A repeated non-blocking finding no longer goes to the question file.
- The state file of a new run has `"review": "milestone"`; with it, `check_state.py` requires a passed `M<n>/code-review` gate for a `done` milestone and checks `pending`. A resumed run of 2.30-2.31 (no `review` key) skips the milestone gate and passes `check_state.py`; its final review follows the restored rules.

## 2.31.1 — 2026-11-25

- `commit_plan.py` passes the plan's files to git on stdin (`--pathspec-from-file`), so a plan of several hundred files no longer exceeds the Windows command line limit.

## 2.31.0 — 2026-11-25

- **Divergent milestones.** A third kind next to proof and search, for a name, a text, a visual direction or a concept the user has not decided. The plan writes down the `**Default:**` answer, the `**Facts:**` the variants start from and the `**Working parts:**` that must keep working; the run makes 2 to 4 variants that differ in kind, the `design-critic` judges them in its new `divergent` mode, the recommended one is built and the user picks in the plan's round of questions. `divergent_log.py` keeps the log and is the proof; `check_plan.py` checks the fields.
- `seed.py visual|text|idea`: a random start from project-free axes, skipping the values of the last 12 seeds (`loc/seeds.jsonl`). `moves.py`: the means past divergent milestones used, in `loc/moves.md`, so a new variant does not repeat one.
- Whole-plugin review fixes: the proof checks the working parts (`--built --working pass`), that the user's pick was built after it was picked, and at least 2 variants the critic passed; a reworked variant loses its old verdict; a move must be an entry of `loc/moves.md`, and `moves.py remove` takes back a move the user did not pick; "None of them" is recorded; the critic lists every variant's pass; `seed.py --keep` works with `--only`; `templates/loc/moves.md` ships with the plugin.

## 2.30.0 — 2026-11-25

- **The orchestrator is an agent.** `loc-orchestrate` checks the frame and the plan, starts the `orchestrator` agent and asks its questions in one round; the agent builds the milestones, runs the gates and the workers, and resumes from the state file. The main session no longer carries the plan's work. The procedure moved to `references/run.md`; the state file gains `"mode": "agent"` and `questions`. In OpenCode the orchestrator is a subagent with `task`; every other agent has it denied.
- **One review per plan.** The per-milestone code-review gate is gone: `loc-review` reviews the whole plan's diff once, at its end. Only Blocking findings, now a checkable list (a wrong result, lost or distorted data, a crash or hang, a failing proof or test, a broken invariant), start a fix round, and the `judge` asks of each whether it really blocks. Non-blocking findings become review notes; one that repeats an earlier plan's goes to the plan's question file. Rounds 2 and 3 review only the fixes.
- `review_diff.py` leaves lock, minified, `linguist-generated`, `Generated:` (listed in `CLAUDE.md` Developer notes) and over-100 KB files out of the review diff and names them at its top.
- `diagram_needed.py`: the overview is redrawn only when a plan added or removed a code file or changed one of the diagram's sources.
- `plan_cost.py`: each plan's journal entry ends with its token cost per session and agent, read from the Claude Code session logs.
- Planning: milestone limits `easy` 12, `medium` 8, `hard` 6; one input goes to one plan, and `check_plan.py` adds a `join` note when another open plan comes from the same input.
- **No goal, no work.** `frame.py` checks `loc/PRD.md` Goal, Core idea and Scenarios and a test command in `CLAUDE.md`; planning and orchestration stop on a missing frame and draft it with the user once. `loc-init` takes a project description in one pass, and `brainstorm_close.py` closes a brainstorm once its decisions are planned.
- **Stuck work.** One replan per stuck file; a second needs the user's approval. The architect escalates by a checkable list, also when unsure, and may `let go`. A plan's questions share one file and are asked in one round at its end; `stuck_list.py` shows open stuck files with their ladder.
- `snapshot.py` keeps the copied index's mtime, so git rechecks files changed in the same second.
- Whole-plugin review fixes: the architect's `let go` notes pass the state check; a finished plan is never resumed and its last questions are only recorded; a lost orchestrator report stops instead of starting a second one; the design and triage questions go into the state file's `questions`; the orchestrator may start `researcher`, writes out the plugin root and reads the core rules; `"questions": null` is accepted; the write guard knows PowerShell's `sc`, `ac` and `ni`; the OpenCode install no longer crashes on a single `instructions` string; `plan_cost.py` finds the logs of a project under a junction or link.

## 2.29.7 — 2026-11-24

- Session start no longer calls every brainstorm "still the empty template": the template's HTML comment line, which stays in a filled file, is not taken as an unfilled placeholder.
- `snapshot.py` starts from a copy of the git index instead of an empty one, so each snapshot rehashes only changed files instead of the whole tree.

## 2.29.6 — 2026-11-10

- `check_plan.py --ready` no longer fails a plan that passed its gate because of the one-command proof rule added in 2.29.3: its proofs still run. Planning still enforces the rule.
- `loc-orchestrate`: a plan that is not ready goes back to `loc-planning`, with no architect and no edits to the plan.

## 2.29.5 — 2026-11-09

- Plan gate: a plan made from a stuck plan gate makes no stuck file of its own. When it fails, its rounds are merged into that stuck file and the plan closes; when it passes, the stuck file and the plan that first failed close. Replaces the 2.29.3–2.29.4 rule that forced a ruling or a question after a second failure.

## 2.29.4 — 2026-11-09

- Plan gate: a second failure no longer forces a question. The architect rules on a changed approach and the next plan follows it; a question only for what is beyond its competence (core rule 3).

## 2.29.3 — 2026-11-09

- Plan gate: a plan made from a stuck plan gate that fails its gate again goes to the user (`ask`); the architect no longer sends the same plan to planning a third time.
- Proofs: a milestone may have several `**Proof:**` lines, one command each; `check_plan.py` rejects a chained proof (`;`, `&&`, `||`, `$?`, `$LASTEXITCODE`), and a milestone without a proof is named.
- `ui_check.py --serve "<start command>"`: starts the dev server, waits for the address (`--wait`, 60 s), checks the page and stops the server, so a UI proof is one command.
- A documents-only milestone is proved by the sections of its documents, never by a checking script it writes; a document goes into the milestone whose work it describes.
- The critic accepts section checks for documents and never reports `${CLAUDE_PLUGIN_ROOT}` in a plan.

## 2.29.2 — 2026-11-07

- Core rule 6b: a file goes to an agent by its path, never copied into the prompt.
- Budget: the rules 595 words (sum; was 575).

## 2.29.1 — 2026-11-07

- Core rule 6b: an agent's prompt holds only what the skill says to give it, labelled; the caller never adds a role, a summary of the agent's rules, a limit or an output format of its own, which contradicted the agent's definition.
- Budgets raised by 50 words for every file at its limit: the rules 575 (sum), `loc-orchestrate` 1400, `loc-planning` 2770, `loc-review` 950, `loc-qa` 1050, `loc-director` and `loc-init` 850, the references `design.md`, `gates.md` and `prd.md` 850, `search.md` 900, the agents `architect`, `design-critic` and `designer` 650, `rubber-duck` 720, `judge` 750.

## 2.29.0 — 2026-11-06

Fixes from the first review of the whole plugin.

- The light design gate `M<n>/design` and its notes `- suggestion (M<n> design): …` are valid in the state file and `## Review notes`; `state_check` reported "unknown gate" after every state write in a UI milestone. With `Screenshots: declined` the UI proof runs only the tokens check, also in plans `loc-planning` writes and in the `ui` and `screenshots` layers of `loc/TEST-PLAN.md`.
- A director course with a step cap lets the last counted plan finish: Steps count when a plan starts, so the Stop hook blocked mid-plan. The cap also holds when another step follows the last plan, and `course.py next` refuses to start a plan past the cap.
- Search milestones: with a quick metric the baseline is a quick score measured on the current code, not the full metric's; a kept quick try on the last iteration is still confirmed instead of stopping on budget; the best version is kept in `loc/state/<NNN>/search-best/`, not committed per try; the give-up command has its `--log`. A `Quick target` (`--quick-target`) says which quick score is worth a full run when the quick metric is on another scale; no try is added past the budget while a confirmation waits; a file outside `May change` is restored from the milestone's `start` snapshot, never with `git checkout`.
- `commit_plan.py` commits the deletion of a renamed file, and of a file the plan renamed that git never tracked; when the plan's changes were already committed it records that commit (`already: true`).
- `next_number.py` makes the slug from the title when `--slug` is missing; every `deferred` command gives `--what`, `--why` and `--when`.
- `plan_queue.py` marks a plan whose status is `open — gate failed` or `open — QA failed` as `blocked` and lists it last; `loc-orchestrate` without an argument skips it.
- `loc-journal` uses the types `Fix` and `Decision` that `memory_index.py` accepts.
- `state.md` matches `check_state.py` (the `stuck` value per gate, the triage verdict `search`); the `architect` reads the file named for Harvest.
- Git output that is not UTF-8 (a cp1250 file) no longer leaves the review without a diff.
- `ui_check.py`: the focus walk tells elements apart by identity, so two links with one class no longer end it early; a page that never goes idle (a websocket, polling) is checked after `load`, and an address that cannot open is a JSON error that keeps the earlier results.
- `loc-diagram` writes the walk-through in English in `loc/diagrams/` (core rule 1) and answers in the user's language.
- `test_copies.py` never walks into skipped directories (`node_modules`, `.venv`) and skips broken links.
- The hooks share one script-command builder and one Git Bash drive-path conversion (`hooks/plugin_commands.py`) instead of three copies each.

## 2.28.3 — 2026-11-06

- The `judge` agent fixes a visible defect on a screen the plan changes (an element styled unlike its siblings, a broken layout, the direction ignored): in a plan about the look, the look is what the user gets. A judge had passed unstyled scenario buttons beside styled chips as `enough` because they still worked.
- Budget: `judge` 700 words (was 670).

## 2.28.2 — 2026-11-06

- `## Frontend` has a `Scene views` field: the project's own screenshot command for states an address cannot reach (a 3D scene, a simulation, a state set through the app's controls). A UI milestone that changes such a state runs it beside `ui_check.py`, and both sets of screenshots go to the `design-critic` and the checks sheet. `ui_check.py` only opens an address, so the critic saw nothing but the start view of a three.js scene.

## 2.28.1 — 2026-11-06

- `loc-init` fills an empty `## Frontend` itself when the project has a user interface (the UI check, screenshots after `ui_check.py --detect`, references, widths, the entry page, `Tokens: none yet` until the first UI milestone creates the file), with the Edit tool. 2.28.0 listed it as a next step for the user, so a director course found nothing to do and the section stayed empty; a session that then filled it through a Python script hit string escapes in Windows paths.

## 2.28.0 — 2026-11-06

- **Manual checks on one page.** Every manual check of a plan goes on a checks sheet, `loc/inbox/NNN-U-checks.html`, instead of one deferred file per check: numbered points with the plan and milestone, the steps (with a ring on a screenshot where to click), what to look at, screenshots, a reference, what was expected and seen. You answer by number in chat ("3 ok, 5 fix: the shadow is too strong"); `scripts/checks.py --rate` moves the rated points with the answer into `loc/inbox/done/`, deletes their images, and a fix comes back as a new point (`again: 5`) after its test and fix. A blocking point is framed in red and the work waits for it. When every point is rated the page closes and the next check starts a new one; point numbers are never reused. `loc-orchestrate`, `loc-qa`, `loc-planning`, `loc-director` and core rule 8 use the sheet; the inbox summary and the director's course list it.
- `loc/` format 5: the upgrade moves open manual-check deferred files onto the sheet and closes them with a note.
- **The plugin designs on its own.** Two new agents: `designer` builds a screen from tokens it plans in two passes (the second challenges whatever would look the same on any similar page, with a list of generated-look tells), and `design-critic` judges the look, `light` after each UI milestone and `full` in the final review, from screenshots, or from the code when there are none. `scripts/ui_check.py` takes full-page screenshots at the project's widths and fails a page on horizontal scroll, cut-off text, contrast below WCAG AA or no visible focus, and fails source files on raw colours or sizes outside the tokens file (no browser needed for that). Playwright is used only when installed; without it the plugin asks once and records a refusal. Good pages on the same subject, found with general words only, give the brainstorm its visual directions and the designer its principles, never copied assets. `skills/loc-orchestrate/references/design.md` holds the flow; `loc-init`, `loc-brainstorm`, `loc-planning`, `loc-orchestrate`, `loc-review`, the `## Frontend` section and the `ui` and `screenshots` layers of `loc/TEST-PLAN.md` follow it. An external design plugin is optional and runs beside the critic.

## 2.27.2 — 2026-11-06

- In a `loc-director` course, the reports of `loc-planning` and `loc-orchestrate` never ask whether to continue: the director goes on. A session ended a plan's report with "Continue?" and waited, because both reports end with the next step for the user to decide.

## 2.27.1 — 2026-11-06

- `course.py done` sets the course's `**Next:**` to the first open item. It kept the step that had just ended, so a resumed session was told `Next: loc-planning 017` after 017 was planned, and could plan it again. The banner's `ended:` names the item done last.

## 2.27.0 — 2026-11-04

- The architect's Triage has a fourth verdict, `search`: when what a stuck gate left is a number short of its target with a command that prints it (a proof threshold, a time, a pass rate), the open point becomes a `deferred` file holding a search milestone draft (`**Kind:** search`, the metric and target, the files it may change, `**Budget:** 20`), which the next planning turns into a plan with its own review and gate. Never for a finding without such a number and never for a plan gate; allowed after round 6, since it is a new plan. `check_state.py` accepts `search` as a verdict that ends the triage.

## 2.26.1 — 2026-11-04

- `loc-init` puts a launcher it creates (`claude.bat`, `open-code.bat`) into the project's `.gitignore`: it names this machine's installer path or session, and a clone elsewhere got it with the path baked in. A launcher the user already had is left alone and never ignored.
- `open-code.bat` starts OpenCode with `call`: installed through npm, `opencode` is `opencode.cmd`, and a batch file run without `call` never returns, so the exit line did not run. Existing launchers are not changed.

## 2.26.0 — 2026-11-04

- A checksum on agent reports (core rule 6a). Every agent ends its report with `End of report.`; the reviewers (`rubber-duck`, `judge`, OpenCode's `code-review`) also start it with `Findings: <n>`. An empty answer, a missing end line or fewer findings than announced (for the `judge`, than it was given) is a lost report: the session asks that same agent again, up to 3 times instead of once, and only then fails the round. A judge's answer was cut after the first of eleven verdicts; the empty-answer rule did not see it.
- Budgets: rules 525 words (was 470), `rubber-duck` and `judge` 670 (was 650).

## 2.25.5 — 2026-11-03

- OpenCode: the director's course goes on. OpenCode has no Stop event, so the hooks plugin runs the Stop hook when the main session goes idle and sends its reason as the next message, as Claude Code does when it blocks the end of a turn. After one push the next idle counts as `stop_hook_active`, so a session waiting for an agent is not pushed in a loop; agents' sessions are never pushed. A course in OpenCode ended after one plan's progress report with "Resume: /loc-director".

## 2.25.4 — 2026-11-03

- OpenCode: the install denies reading the agent definitions (`agents/**` in the config directory). A session read `rubber-duck.md` before calling it and stopped at a permission prompt; an agent is called, never read.

## 2.25.3 — 2026-11-03

- Agents never read the plugin's skills: their rules are in their own definition. A `rubber-duck` spent its time re-reading `loc-planning` and `loc-orchestrate` while judging a plan. In OpenCode the generator denies the skills directory to every agent without the `Skill` tool (only `qa` keeps it).

## 2.25.2 — 2026-11-03

- An agent's empty answer is a lost report, never "no findings": the session asks that same agent once for its report (never a new review); still empty fails the gate's round. A `rubber-duck` wrote 16 findings only in its reasoning and returned nothing, and the plan gate passed as if the plan were clean. Agents already end with "No findings." when there are none, so a correct empty review never triggers the question.

## 2.25.1 — 2026-11-03

- Search milestones measure in proportion to the work. Planning first asks whether a measurement is needed at all: a result that already exists (an earlier plan, a log, the user's results) is the `**Baseline:**`, and nothing is measured before the first try. A search ran hours of baseline runs before its first change, on numbers the project already had.
- New required `**Quick metric:**`: when the full metric is slower than making a change, the tries run on a smaller set (the cases that failed before plus a few that pass). Measuring grows with progress: minutes at the start, a wider set only when gains show. The full metric only confirms a quick gain that meets the target (`search_log.py --confirm`, which uses no try) and runs once at the end; repeated runs and the hold-out only at the end. Time spent measuring is never a reason to give up.
- `rubber-duck` flags measuring out of proportion as Blocking.

## 2.25.0 — 2026-11-03

- Search milestones (`**Kind:** search`): a milestone that improves a number toward a target (a pass rate, a speed) within a budget of iterations, 50 by default, more only with the user's consent. Missing the target is accepted, never a stuck gate. Every other milestone is a proof milestone, as before.
- `loc-planning` picks the kind by one test: a search only when the requirement is a number to improve or the user asked for one, never as a way out of a hard proof. The plan sets the metric, target, stop rule, how a result is measured, a hold-out set and leads from the `researcher`; `check_plan.py` checks those fields.
- `loc-orchestrate` runs the loop from `references/search.md`: a fresh `searcher` agent per try, the new `search_log.py` decides keep, revert and stop and keeps the log a resumed run continues from. Only a better result is committed; the search stops at the target, never past it. A metric change needs the `judge`, at most two. The summary gives the start and best score, the stop reason and how it could go further, also as a `deferred` file.
- `rubber-duck` judges only a search's preparation and checks the kind both ways; `judge` keeps review fixes away from the metric, cases, hold-out and guard. `check_state.py` knows the `search` phase and the `M<n>/search` gate.
- Budgets raised: `loc-planning` `SKILL.md` 2720 words, `loc-orchestrate` `SKILL.md` 1350.

## 2.24.2 — 2026-11-03

- OpenCode build: `date "+%Y-%m-%d"` in the skills becomes a Python one-liner, since OpenCode on Windows runs commands in PowerShell, where `date` fails and every dated step cost a retry.

## 2.24.1 — 2026-11-03

- OpenCode build: an agent gets only the tools its `tools:` line lists, as in Claude Code. Everything else is denied (`"*": deny`), so a reviewer no longer fetches web pages or calls MCP servers; the plugin's own files stay readable.

## 2.24.0 — 2026-11-03

- `loc-review` and `loc-orchestrate`: each reviewer (`rubber-duck`, `code-review`) runs once per round; an empty or unreadable answer counts as no findings, never a relaunch. A model that could not read a long answer started the same reviewer three times.
- `loc-review`, orchestrated: the final `code-review` looks only at how the milestones work together and at what changed after the last milestone's `end`, since each milestone's diff was already reviewed at its own gate. The final `rubber-duck` still reads the whole plan.
- Every agent ends with its report alone: it checks in silence, never lists what passed, and with nothing to report says so in one line. A reviewer that narrated every criterion ran out before its report and came back empty.
- Agent budget raised by 100 words: 600 per agent, 650 for `rubber-duck` and `judge`.

## 2.23.1 — 2026-11-01

- `loc-planning`: a file a proof, test or manual check needs is kept in git or made by the test, never added to `.gitignore`. A plan that ignored its own sample input failed on any clean checkout.

## 2.23.0 — 2026-11-01

- `loc-init` in Claude Code on Windows also leaves `open-code.bat` when the OpenCode build of masterskills is installed on the machine (its `SOURCE` file in the OpenCode config names a repository with `opencode-install.bat`). Without it only `claude.bat` is created, as before; an existing launcher is never touched.

## 2.22.0 — 2026-11-01

- New skill `loc-debug` for a reported bug outside a plan: reproduce it with one command, pin it with a test that fails on it, test two or three hypotheses cheapest first, fix the cause and not the symptom. At most 3 rounds of hypotheses; a fix too large for one change, or a cause not found, becomes a `deferred` file with the reproduction and the test.
- Frontend projects: a new `## Frontend` section in `CLAUDE.md` names the design plugin installed beside masterskills, its review command, a UI check command that fails on a defect, and the screenshot command with its widths. With it filled, brainstorms record a visual direction for every new screen, plans run the UI check in the proof of every milestone that changes what the user sees, and `loc-review` runs the design review beside the other reviewers (source `[design]`). `loc-init` adds the section to existing projects; the `loc/TEST-PLAN.md` example has `ui` and `screenshots` layers.
- Every review finding gets a verdict before the judge: `confirmed`, `needs_validation` or `rejected`. An unconfirmed finding goes to the judge marked as such instead of being dropped; a rejected one is dropped with one line saying why. The gate keeps the last round's counts in `verdicts`, checked by `check_state.py`.
- Before writing code, `loc-orchestrate` checks whether it needs to exist: already in the project, the standard library, the platform or an installed dependency. Validation, error handling, security and accessibility are never cut. Code review also flags new code that duplicates what is already there.
- `loc-brainstorm` has a grill mode ("grill me"): it asks one question at a time about the weakest point of the idea, each with a recommended answer.
- `loc-diagram` marks every box and arrow as read from the code (`file:line`) or inferred (`?`).

## 2.21.1 — 2026-10-31

- README rewritten for a public repository: what the plugin does, the team of agents, the skills, and how it compares with other skill packs.
- MIT `LICENSE` file.
- Tests and scenarios no longer name a local drive: test projects go to `../tmp/masterskills/` beside the repository.

## 2.21.0 — 2026-10-31

- `loc-init` in a directory without git asks with a choice prompt: run `git init` (recommended) and go on, or no and stop as before.
- `loc-init` in a new project without a brainstorm opens a project brainstorm right after creating the files: what the user writes about the project goes there. When the notes say what the project is for, the points it stands on and how it is used, `loc-brainstorm` offers to fill the project from it (`loc-init <NNN>`) or keep talking.
- Filling the project from a brainstorm marks each decision and note it used `→ moved to <file> <section>`; what is left is the work `loc-planning` makes a plan from.
- In a project without `loc/`, a masterskills skill first asks: run `loc-init` first (recommended), then the skill, or do nothing, and the skill does not run.

## 2.20.0 — 2026-10-31

- New skill `loc-diagram`: a question like "how does saving an entry work?" gets a diagram drawn in the terminal from the code read now, with `file:line` on every box, a numbered walk-through, what is left out and where to look first.
- Diagrams are kept in `loc/diagrams/`, one file per topic, each with the commit it shows. Asked again, an unchanged diagram is shown at once and a changed one is redrawn in the same file. The project overview and the topics listed under the new `## Diagrams` section of `CLAUDE.md` stay; every other diagram goes to `loc/diagrams/tmp/`. "Keep it" moves one out of `tmp/`.
- The overview and every kept diagram also get a self-contained HTML version (inline SVG, light and dark) to open in the browser; any other diagram gets one on request.
- `loc-orchestrate` refreshes the overview after every plan; it redraws it only when the plan added, removed or renamed a part of the project or a flow between parts.
- `loc-init` creates `loc/diagrams/` and `loc/diagrams/tmp/` and adds the `## Diagrams` section.
- A new plugin version draws the overview: the overview records the version it was drawn with (`**Plugin:**`), and at session start a project without it, or with another version, is asked to draw it before other work.

## 2.19.0 — 2026-10-31

- When work waits on a `question` file (a `PRD:` change, a blocker only the user can remove, what a director's stop report leaves), the user also gets Claude Code's choice prompt (`AskUserQuestion`): one line naming the file, its options with the recommended one first, and their own text as another answer. The file stays the record; the answer goes under `## Resolution` as before. A question the work goes on without stays a file only, so a director's night run does not wait on a click.
- `loc-planning` asks for consent to a `PRD:` change with the prompt.
- OpenCode: `AskUserQuestion` becomes its `question` tool.
- Core rules trimmed to stay within 470 words.

## 2.18.7 — 2026-10-24

- `loc-orchestrate`: a blocker only the user can remove (e.g. a file outside the project is gone) gets a `question` file at once, never only in chat; the milestone goes `stuck` and the next one starts. Before, the question stayed in chat and, under the director, every stop of the turn repeated "waiting for your answer".

## 2.18.6 — 2026-10-22

- A change to `Goal`, `Core idea` or `Scenarios` is asked in a `PRD:` `question` file (`NNN-U-question-…`) also outside a plan, never only in chat. A yes/no asked only in chat was lost when the next agent report pushed it out of view.
- Rule 3: only a quick clarification stays in chat; a question the user may miss never does. Rules trimmed to stay within 470 words.

## 2.18.5 — 2026-10-22

- `loc-director` never starts a course without showing its table first. When the `pm` and `architect` answered after the director's reply had ended, it could go straight to `course.py start` and show only the banner.

## 2.18.4 — 2026-10-22

- A director's step is one executed plan: `course.py next` counts a new `loc-orchestrate <NNN>`, once per plan, also when it is resumed. Planning, inbox files and agents' answers no longer count; before, every stop of the turn (2.18.1) or every `next` (2.18.3) did. The cap is the agreed items + 10 (20 in the table → 30; none → 10); the user can name another (`--cap`).
- At each new step the user sees a line like `-------- ended: loc-planning 084 | starting: loc-orchestrate 084 | plans 3 of 10 --------`. `course.py next` prints it as `banner` and `loc-director` shows it as it is, so it is easy to tell where one task ends and the next begins. The Stop hook names the plans executed too.

## 2.18.3 — 2026-10-22

- The director's step cap counted every stop of the turn, so waiting for a background agent used it up ("step 15 … 19 of 40" with the same next step). Now `course.py next` counts a step, when work starts. The `Stop` hook no longer counts, and when it already made the model go on (`stop_hook_active`) and the model stops again, it lets the turn end: the model is waiting, and the agent's result resumes it. The time limit is still checked at every stop.

## 2.18.2 — 2026-10-22

- A plan that changed only `loc/` (e.g. `loc/TEST-PLAN.md`) has nothing for the final review: `review_diff.py` leaves `loc/` out. `loc-review` now says what goes into the state file then, `final-review` with `rounds: 0, passed: true`, so the model no longer improvises it.

## 2.18.1 — 2026-10-22

- `loc-director` no longer asks "agreed?": calling it is the agreement, with words ("work without limits", "until 21:00", "finish plan 087") or without (limit `goal`). It shows the table and starts in the same reply; it asks only for work the table cannot cover. "Without limits" means `--limit none`; `/masterskills:loc-director status` only looks.

## 2.18.0 — 2026-10-22

- New skill `loc-director`: you agree a course once ("until plan 087 is done", "until I say stop", "until 21:00") and it runs it. The `pm` agent orders the plans and the `deferred`, `stuck` and `review` files, the `architect` agent says what each needs, and the director plans and executes until a stop rule: all done, only your files left, the same stuck point back after a plan for it, or the time or step limit. It never invents work and never asks whether to continue; every stop ends with Done / Skipped / Left and the resume command. The course lives in `loc/PRD.md` `## Course` (`scripts/course.py`); a `Stop` hook keeps it going and checks the clock; `/masterskills:loc-director status` prints what happened since the last report.
- The user gets only what the architect cannot decide. Where a skill would ask a question, it first calls the `architect` agent in a new Decide mode: within its competence (technical choices inside Goal, Core idea, Scenarios, Decisions and Invariants) its ruling `<what> — <why> — cost if wrong: <…> (architect, <date>)` is applied at once; beyond it a `question` file is created. Triage asks only beyond that competence.
- An inbox file that waits for you has `U` after its number (`088-U-question-…`): questions, an open brainstorm, and a file handed to you with `scripts/inbox_owner.py --user`. Session start lists them first. Lookups go by number, so a renamed file is still found.
- A brainstorm is `**Status:** open` while discussed and `approved <date>` once you say to go with it.
- Options are named by file, letter and content (`088 A: finish the half-written entry`); "as the architect recommends" is an answer. The architect names its options by word and ends with `Bears on: 088 → A`.
- A milestone or QA gate stuck after 3 rounds writes no `stuck` file: its record goes into the plan's `## Stuck gates`, and the architect weighs it once at the end, also when the final review passed. A failed plan gate gets the architect's Triage. A `review` file waits for the director, not for you.

## 2.17.0 — 2026-10-21

- A decision the model asks the user for becomes a `question` file in `loc/inbox/`, in a skill or not (core rule 3); a quick clarification stays in chat. Before, outside a skill such a question stayed only in the conversation.
- `check_plan.py` fails a plan that names a `D-NN` absent from `loc/PRD.md` (and from its own `## PRD fragment`) unless it points to the `NNN-question-…` file that asks the user about it, so a proposed decision never lives only in a planning report.
- `commit_plan.py` no longer commits a new top-level directory git tracks nothing in, such as `data/` written during a manual check. It stops and names the directory; `--add <dir>` commits it as the plan's work, `--leave <dir>` leaves it on disk (listed in `left`), and `loc-orchestrate` then asks in a `question` file whether it goes into `.gitignore`.

## 2.16.0 — 2026-10-21

- A `stuck` file shows at once which gate stuck and what the architect recommends. `**Source:**` names the gate before the plan (`M1 code-review (milestone) of <plan path>`), and a new header line `**Stuck gates:**` lists every gate in the file. Each gate section opens with `**Gate:**`, `**Architect (Challenge):**` or `**Architect (Triage):**` (its verdict and recommendation) and `**Next:**` (what happens to what remains), then `### What remains`, and only then the rounds.

## 2.15.0 — 2026-10-21

- Every inbox file names its author, not only a question. `next_number.py` requires `--by` for every `--type` and creates no file without it. A question gets `**Recommended by:**` (who weighed its options); a `brainstorm`, `plan`, `deferred`, `review` or `stuck` file gets `**Created by:**`, e.g. `loc-orchestrate`. Every skill and hook that creates an inbox file passes it.

## 2.14.0 — 2026-10-21

- A `question` file says who weighed its options: a new header line `**Recommended by:**`, e.g. `architect (Triage)`, `loc-planning` or `loc-orchestrate`. `next_number.py --type question` requires `--by` and creates no file without it. Every place that creates a question passes it; when the architect weighed the options and the orchestrator only writes the file, the architect is named.

## 2.13.0 — 2026-10-21

- A final review stuck after 3 rounds no longer just closes the plan. `loc-orchestrate` calls the `architect` agent in a new Triage mode, which picks one: **retry** (rounds 4–6, once per plan), **plan** (the remaining points go to a `deferred` file for `loc-planning`) or **ask** (a `question` file for the user: what is at stake, the options, the recommended one first). After round 6 only `plan` or `ask`. `check_state.py` enforces it through the gate's `triage` list.

## 2.12.2 — 2026-10-20

- `claude.bat` made by `loc-init` ran `claude`, which in the project directory is `claude.bat` itself, so it called itself and failed with "The syntax of the command is incorrect.". It now runs `claude.exe`. `init_project.py` rewrites a launcher in the old form, keeping its session id; a launcher written by the user is left alone.

## 2.12.1 — 2026-10-20

- `loc-planning` no longer proposes a decision only in its report, where it is easy to miss: every decision the user has not approved yet goes into one `question` file (`Decision: <topic>`) with ready `D-NN` lines and their practical effect. After the answer the approved lines are written to `loc/PRD.md` `## Decisions`.

## 2.12.0 — 2026-10-19

- New `pm` agent, read-only, with a clean context: after every new plan it orders the whole queue of open plans, so a plan is not first only because it was just written. It reads `## Goal`, `## Core idea`, `## Decisions` and the new `## Priorities` of `loc/PRD.md`, keeps a running plan first, never puts plans with shared files in one group, and gives group 1 before the waiting plans only when the user called a plan urgent. It returns a reason per plan and the command to apply.
- `loc/PRD.md` has a `## Priorities` section written only by the user: what matters most now, which the `pm` follows over its own view.
- `plan_queue.py --set NNN=G` (repeatable) gives plans their groups, renames the files and fixes every reference under `loc/`; a running plan is skipped. `loc-planning` creates a plan at the end of the queue and runs the `pm`'s command after the gate.
- `loc/` format 4: `migrate.py` adds `## Priorities`. An open plan written before groups, not running, that fails the plan check on its own text becomes a deferred item (`NNN-deferred-<topic>.md`, `**Type:** deferred` and a `**Deferred:**` line with the reason; the rest of its text untouched), to be planned again. `loc-init` reports these and asks the `pm` to order the remaining plans.

## 2.11.0 — 2026-10-18

- `loc/PRD.md` has a `## Decisions` section: lasting choices later plans follow, one line each, `- D-NN: <decision>. Reason: <why>. (<date>)`. Plans cite `D-NN` instead of restating it. A replaced decision leaves the PRD (into the plan's `## PRD fragment`) and its successor says `replaces D-NN: <why>`. `loc-planning` adds one after the user agrees; the rubber-duck treats a plan that silently contradicts a decision as blocking.
- New `architect` agent, read-only, with a clean context. Harvest mode proposes decisions from finished plans and lists choices the plans reversed back and forth. Challenge mode weighs whether a decision still serves the project's goal: called when the judge answers `challenges D-NN`, after a stuck gate, or on the user's request. Its report becomes a `question` file; the user decides.
- The judge reads `## Decisions`: a decision not followed is `fix`; a finding against a decision with an argument its `Reason` already weighed is `enough [D-NN]`; one with a new argument is `challenges D-NN`, recorded as `enough` while the decision holds.
- `loc/` format 3: `migrate.py` adds the empty section to an existing PRD (run by `loc-init`, which the session start asks for). When the project has finished plans and no decisions, `loc-init` asks the architect to harvest them into one `question`; nothing enters the PRD before the user approves.

## 2.10.0 — 2026-10-18

- One queue for all open plans: every plan name carries its group, `NNN-plan-<group>-<difficulty>-<topic>.md`. A lower group runs first; plans of one group change different files. A series is no longer a separate idea: several plans from one input are plans in the queue.
- New `scripts/plan_queue.py` prints the queue (plans without a group, written before this release, come first). `--make-room G --keep NNN` raises by one the group of every open plan from G up, except the new plan and the one being executed, renames the files and fixes every reference to them under `loc/`.
- `loc-planning` picks the group: the highest in the queue when the plan changes no file its plans change, else the next one; an urgent plan takes group 1 and, when it must go before a group 1 plan, makes room. `loc-orchestrate` without an argument takes the first plan in the queue.
- `check_plan.py` requires the group in the planning gate; with `--ready` old names still run.

## 2.9.0 — 2026-10-18

- New core rule 13, tests with the user: a short overview, then one step per message (`Step 1/N`, what to install or open, the exact text to type, "paste the reply"); the model checks files itself. It applies in every project, also outside a skill.
- To fit the rules budget, rules 2, 3 and 11 are shorter; the sentence that a finding the judge did not mark `fix` is not deferred work left the core rules (`gates.md` and `loc-planning` already say it).

## 2.8.1 — 2026-10-18

- When the model tells the user about a judge round (a milestone's code review, the final review), it lists every finding the judge saw: the `fix` ones, then each `enough` with the judge's reason in one sentence. Before, the message said only how many findings were judged `enough`.

## 2.8.0 — 2026-10-18

- A plan keeps to a milestone limit set by its difficulty: `easy` 6, `medium` 4, `hard` 3. An M1 that sets up the test suite is not counted. `check_plan.py` enforces it in the planning gate (not with `--ready`, so older plans still run); over the limit, `loc-planning` splits the work into a series, also when the user did not ask for one.
- The difficulty describes the kind of change, not the number of milestones: `easy` means each milestone is a local change to existing code. The plan's critic is also asked whether a milestone does several independent things, so plans do not merge milestones to fit the limit.

## 2.7.0 — 2026-10-18

- Plan names carry the difficulty: `NNN-plan-<easy|medium|hard>-<topic>.md`, so the user sees at a glance which model can run a plan. `loc-planning` gives the criteria (`easy`: one or two milestones, no new file, interface or data model; `hard`: a new component, a changed interface or data model, or a risky change to widely used code; otherwise `medium`).
- A series (several plans from one input, when the user asks for it) adds an execution group: `NNN-plan-<group>-<difficulty>-<topic>.md`. Lower groups run first; plans sharing a group are independent.
- `check_plan.py` rejects a plan name without the difficulty in the planning gate. With `--ready` (the start of `loc-orchestrate`) the name is not checked, so plans written before this release still run.

## 2.6.0 — 2026-10-17

- New PostToolUse hook `state_check.py`: after every `Write`/`Edit` of `loc/state/<NNN>.json` it runs the `check_state.py` checks and gives the model the problems, or nothing when the file is valid. `loc-orchestrate` no longer runs the validation command after each state update (only once when resuming a run), which saves a tool call per update.
- OpenCode: the plugin bridge runs PostToolUse hooks after `write`, `edit` and `apply_patch` too, not only after `bash`.
- `check_state.py`: `mode: inline` is for 2 milestones at most; a larger plan run inline needs a rule-3 deviation saying why. A run already in progress that breaks this gets the message at its next state write.

## 2.5.3 — 2026-10-17

- `opencode-install.bat` first upgrades OpenCode itself (`winget upgrade --id SST.opencode -e`, no prompts). Every `open-code.bat` made by `loc-init` calls it, so starting OpenCode from a project also keeps OpenCode current. No `winget`, no newer version or a failed upgrade does not stop the plugin install.

## 2.5.2 — 2026-10-17

- OpenCode: the milestone and final review gates had no `code-review`, which is a skill built into Claude Code, so a model substituted `rubber-duck`, which does not look for bugs. The OpenCode build now installs a `code-review` agent (`opencode/agents/code-review.md`: correctness findings with `file:line` and `high`/`medium`/`low`, read-only) and turns each `Skill(skill: "code-review", args: "…")` into `task(subagent_type: "code-review", prompt: "…")`. `measure.py` counts `opencode/agents/*.md` against the agent budget. Claude Code is unchanged.

## 2.5.1 — 2026-10-17

- The `## Resolution` placeholder of a `deferred` file says what to do with the result of a manual check: each point passed or failed in the user's words; a failed point becomes a new `deferred` file or a plan, not a fix in the conversation unless the user asks; its fix starts with a test that fails on it. Only new `deferred` files get it.

## 2.5.0 — 2026-10-17

- `next_number.py --what --why --when` fill the sections of a `deferred` file in the command that creates it; `loc-qa` and `loc-orchestrate` use them, so a deferred manual check is never left as the empty template.
- The inbox list at session start marks a file that still holds its template's first placeholder: "still the empty template: fill it or delete it" (`inbox_summary.py` field `template`).

## 2.4.0 — 2026-10-16

- `loc-init` leaves a launcher on Windows for the tool that ran it, and never touches an existing one. Claude Code: `claude.bat` resumes the session in which `loc-init` ran (`--session "${CLAUDE_SESSION_ID}"`). OpenCode: `open-code.bat` runs `opencode-install.bat` from the repository the plugin was built from (recorded by `opencode/build.py` in `masterskills/SOURCE`), then starts OpenCode.

## 2.3.1 — 2026-10-16

- When `loc/` is in an old format, the session-start hook also returns a `systemMessage`, so the terminal shows the user "run /masterskills:loc-init" even when the model does not pass on the request in its context.

## 2.3.0 — 2026-10-16

- **Tests run the real code.** New `scripts/test_copies.py` lists functions a test defines with the name and nearly the body of a function in the code (Python `def`, JavaScript `function` and arrow functions, also inside a page's `<script>`). Such a test passes whatever the code does. `loc-qa` (new step 4a) rewrites it to run the real code; a page's script is loaded with `readFileSync` and `vm`. A deliberate mock is INFO. `loc-planning` says a test never copies the code, and the `judge` marks such a finding `fix`.
- **Deferrable manual checks are not lost.** `loc-orchestrate` writes a `user (deferrable)` milestone's `**Manual check:**` into a `deferred` file once the proof and the review pass (planning no longer does, since no code existed then). `loc-qa` creates the file when it is missing.
- `loc-orchestrate`: a skipped step of the skill (the red gate, the `test-author` agent, a review) is not a deviation; do it, or the gate is stuck.
- Word budgets: `loc-planning` `SKILL.md` 2600, `loc-qa` `SKILL.md` 1000.

## 2.2.0 — 2026-10-16

- **The user checks after the model's tests, never instead of them.** A milestone that changes code has criteria with tests and a command proof also when a person must look at the result; `→ manual` criteria are allowed only next to criteria with tests. `check_plan.py` no longer exempts a `**Performer:** user (...)` milestone from criteria or from a command proof, and says why: "the user checks after your tests, not instead of them".
- `**Performer:** user (...)` and `**Manual check:** <what the user looks at>` go together; `check_plan.py` rejects one without the other. The plan template shows the pair as an optional comment.
- `loc-orchestrate`: a new step 6 asks the user for a `user (blocking)` manual check only after the proof and the code review passed. A fault the user reports first becomes a failing test, then the fix; the user is asked again only when that test passes.
- Older plans with only `→ manual` criteria no longer pass the gate; rerun `loc-planning` on them.

## 2.1.1 — 2026-10-16

- `check_plan.py`: the message about an expanded plugin path gives the exact path to write (`` write `${CLAUDE_PLUGIN_ROOT}/templates/loc/TEST-PLAN.md` ``) instead of a general hint, which a model followed by replacing the wrong prefix.
- `check_plan.py`: a `${CLAUDE_PLUGIN_ROOT}/...` path in a plan must exist in the plugin; when a shorter tail exists, the message suggests it (`${CLAUDE_PLUGIN_ROOT}/masterskills/templates/...` → `${CLAUDE_PLUGIN_ROOT}/templates/...`). Paths with a placeholder (`<name>`, `*`) are not checked.

## 2.1.0 — 2026-10-16

- `loc-planning`: the judge is now a required, numbered step (3) in `SKILL.md`, before the plan is written. A model that read it in `references/findings.md` could decide that "the plan gate will check" and skip it. `findings.md`, `closing.md` and `tests.md` are merged into `SKILL.md`, since nearly every plan needs them; only `prd.md` stays a reference.
- `check_plan.py`: a plan whose `**Source:**` names a `review` accounts for every finding of it (`003 #2`, numbered in `## Findings` order). Blocking and Non-blocking ones go in a milestone (the judge's `fix`) or an `enough` line in `## Review notes`; Suggestion and Unrealistic ones only in `## Review notes`, never in a milestone; one already fixed may be noted under the review's `## Resolution`. The message names the `judge` agent.
- Word budgets: `loc-planning` `SKILL.md` 2400, `loc-orchestrate` `SKILL.md` 1200.
- The last Polish words without diacritics are gone from skills and scenarios (`tymczasowo wariant A`, `Przeniesione z loc/PRD.md`, `popraw N` → `fix N`); a test now catches them. `migrate.py` also translates `Przeniesione z loc/PRD.md`.

## 2.0.0 — 2026-10-16

- **Breaking: `loc/` is in English.** Headings, fields, statuses, inbox types and markers are English (`question`, `deferred`, `review`, `stuck`; `## Goal`, `**Proof:**`, `**Status:** open`…), and so is the text the skills write. Only the text of a `question` file is in the `User language` of `CLAUDE.md`, so a design question can be answered in the user's own language. Scripts, hooks, templates, skills, agents and scenarios use the new names; `loc/state/mutacja*` is now `mutation*` and `qa-historia.log` is `qa-history.log`.
- `loc/VERSION` holds the format of `loc/` (now `2`). `init_project.py` writes it into a new `loc/`.
- `scripts/migrate.py` brings an older `loc/` to the current format: it renames inbox files and state files, fixes every reference to them, translates every heading, field and marker, adds `## User language` (Polish) to `CLAUDE.md` and lists the files whose prose the model translates. Running it again changes nothing. `loc-init` runs it first.
- The session-start hook asks for `/masterskills:loc-init` when `loc/` is in an older format.
- `check_plan.py` also rejects vague English phrases ("to be confirmed", "maybe", "probably"…).
- Upgrading: run `/masterskills:loc-init` once in each project that already has `loc/`.

## 1.21.2 — 2026-10-16

- `check_plan.py`: a project has a test suite only when it has `loc/TEST-PLAN.md` **and** a test command (`test` or `spec`) in `CLAUDE.md` `## Commands`. Before, the file alone was enough, so a model told "M1 must set up the test suite" could write a stub `loc/TEST-PLAN.md` while planning and pass the gate with no tests at all. The message now says not to create the file while planning; `loc-planning` `references/tests.md` says the same.

## 1.21.1 — 2026-10-16

- `check_plan.py`: a proof with a command and `→` but its expected result written as prose now gets a message that quotes that result and shows the form, `` `<command>` → `<exact output>` ``. Before, one message mixed the format with the user-performer advice, and a model could spend a round guessing which applied.
- `check_plan.py`: a criterion must name a test, with `test` or `spec` in it (`test_app.py::test_polish`, `tests/fft.test.js::rms`, `TestParse`). A criterion pointing at a source file (`→ app.html`) used to pass the gate.

## 1.21.0 — 2026-10-16

- `loc/PATTERNS.md` gets entries at concrete moments. Rule 10: when a command or setup fails and another way works (another path, shell, tool or flag), record both before the next step, `✅` and `❌`. `loc-orchestrate` checks this before the journal entry, `loc-review` before its report. Before, the only trigger was "when you find a way that works", and projects ended up with nearly empty patterns.
- Word budgets: rules 470, `loc-orchestrate` `SKILL.md` 970.

## 1.20.1 — 2026-10-16

- OpenCode: script commands no longer need `sh`. On Windows OpenCode runs commands in PowerShell, so every `sh ".../py.sh" scripts/<name>.py` in a skill failed on the first try. The build now writes `<python> -B "<absolute path>/scripts/<name>.py"`, with the Python found at install time; the absolute path also stops a model from looking for the script under the skill's directory. The inbox and CI commands from the hooks follow the same form. Claude Code is unchanged.

## 1.20.0 — 2026-10-16

- `loc/PRD.md` has a new section `## Scenariusze`: 3–7 ways the project is used (who, what they do, what they expect to see). Like `Cel` and `Rdzeń idei`, it changes only with the user's consent. The `judge` reads it: a finding that breaks a scenario is `fix`, and an `enough` line may rest on `[Scenariusz <n>]`. Without scenarios the judge works as before.
- `loc-init` with a brainstorm fills `Scenariusze` from it. `init_project.py` reports a PRD frame section whose heading is missing (an older PRD) as empty.
- `loc-planning` starts with `init_project.py --check`. Empty PRD sections are proposed through a `PRD:` question, which holds `loc-orchestrate` until the user answers. Empty `CLAUDE.md` sections never stop planning: what the plan can establish goes into a milestone, the rest into the report. Sections that contradict each other become a question.
- Word budgets: `judge` 550, `loc-planning` `SKILL.md` 900.
- Upgrading: an existing PRD has no `## Scenariusze`. The next `loc-planning` proposes them and asks.

## 1.19.1 — 2026-10-16

- `loc-init` with a brainstorm ends with `init_project.py --check`, which writes nothing and lists the sections still empty and the `CLAUDE.md` sections written in Polish. A model that left the PRD's `Cel` empty, or wrote `Invariants` in Polish, now sees it. `Cel` is never left empty: the brainstorm's `## Temat` says what the project is.

## 1.19.0 — 2026-10-16

- `loc-orchestrate` commits each finished plan with the new `commit_plan.py`. The commit holds only the files the plan changed since its first snapshot, `loc/` left out, so the user's own uncommitted work stays as it was. The message must be Conventional Commits and must not mention AI. Nothing is pushed. A project whose `CLAUDE.md` says the user commits is skipped with a reason. `check_state.py` requires the result (`commit` in the state file) in the `done` phase.
- `review_diff.py --from HEAD` works in a repository with no commits: the whole project is the change. Before, a standalone `loc-review` stopped with `fatal: bad revision 'HEAD'`.
- Upgrading: a run resumed from an older state needs the commit step before `done`.

## 1.18.0 — 2026-10-16

Gaps a weaker model showed, now checked by scripts instead of only described in skills:

- `check_plan.py` rejects a criterion whose "test" is a shell check (`grep "salmon" page.html`, `test -f x.html`, `open x.html`, anything with `&&`, `|` or `;`). It also rejects an automatic proof that is not `` `<command>` → `<output>` `` or that only opens a file. A visual result needs the user as performer.
- `check_plan.py --ready`, run by `loc-orchestrate` at its start, also requires a round recorded in `## Bramka planu` and the plan's input file (brainstorm, review…) closed, so a plan whose `loc-planning` stopped before its gate or before closing the input does not run.
- `check_state.py`: a `done` milestone needs a passed `M<n>/code-review` gate and, with `**Kryteria:**`, a passed `M<n>/red` gate (or a deviation saying why). `journal` and `done` need a `final-review` gate. `done` needs the plan's status closed.
- `loc-planning` `references/tests.md`: how to test a project with no obvious framework (pure functions plus the language's built-in runner, visual checks by the user).
- Upgrading: a plan waiting in `loc/inbox/` with an empty `## Bramka planu` stops `loc-orchestrate`; run `loc-planning` on it. A run resumed from an older state may need its skipped code reviews done before the end.

## 1.17.0 — 2026-10-16

- A plan can no longer drop tests silently. `check_plan.py` rejects a milestone with neither `**Kryteria:**` nor `**Bez testów:** <reason>`, for example `**Bez testów:** tylko dokumenty`. It also rejects a plan with criteria for a project without `loc/TEST-PLAN.md` unless its M1 sets up the test suite. Exempt: a milestone that sets up the suite, and one the user performs.
- `loc-orchestrate` reports the `**Bez testów:**` milestones when it skips QA, instead of "no test suite".
- Plans written before 1.17.0 may now stop `loc-orchestrate` at its start. Run `loc-planning` on the plan to fix it. A plan already being executed is not checked again.

## 1.16.0 — 2026-10-16

- `loc-init` takes a brainstorm (`loc-init 001`, or a path to a `.md` file) and fills the project's frame from its decisions: `Cel` and `Rdzeń idei` in `loc/PRD.md` and the `CLAUDE.md` sections. Only sections that still hold the template are filled, and each point names its source (`B-03`). `Commands` gets only commands written in the brainstorm. Ideas and features stay in the brainstorm, which `loc-init` never changes, for `loc-planning`.
- `init_project.py` reports the empty sections in a new `empty` field.
- `loc-brainstorm` suggests `loc-init <NNN>` while the project has no goal yet.

## 1.15.2 — 2026-10-15

- OpenCode: every skill is a `/<name>` command again (`/loc-init`, `/loc-planning`…). OpenCode lists skills only in its `/skills` dialog, and the `opencode/slash` metadata the build used is not an OpenCode feature; the build now writes `commands/<name>.md`, which loads the skill and passes the arguments. `/loc-qa` runs in the `qa` agent as a subtask, as in Claude Code.

## 1.15.1 — 2026-10-15

- OpenCode: the core rules are appended to OpenCode's system message instead of being sent as a second one. Chat templates such as Qwen's in LM Studio reject any system message that is not the first (`System message must be at the beginning`). The end-to-end test now checks for a single system message.

## 1.15.0 — 2026-10-15

- **A new OpenCode project works after `/loc-init`.** The OpenCode install adds to the global `opencode.json`, only where missing: `"CLAUDE.md"` in `instructions`, because OpenCode reads a project's `CLAUDE.md` only when there is no `AGENTS.md` (which OpenCode's `/init` creates); and `permission.external_directory` `allow` for the plugin's own files, so skills read their references and templates without a prompt. A config that is not plain JSON, or a single `external_directory` value, is left alone and the install prints what to add by hand. `loc-init` itself needs no change.
- The plugin's `permission.ask` hook is gone; the config entry does that job and can be checked.

## 1.14.0 — 2026-10-15

- **Hooks in OpenCode.** The OpenCode build adds `plugins/masterskills.ts`, which runs the same Python hooks as Claude Code, chosen by the matchers in `hooks/hooks.json`: the write guard and the commit guard stop a tool with the hook's reason; the core rules and the open inbox go into the system prompt once per session and again after compaction; the CI check text is appended to the output of `git push`; every shell command sees `CLAUDE_PLUGIN_ROOT` and `CLAUDE_PROJECT_DIR`; reading the plugin's own files needs no prompt. The install no longer adds the core rules to `instructions` in `opencode.json` and removes the entry 1.13.0 added, so the rules are not there twice.
- `tests/test_opencode_e2e.py` checks the hooks in a real OpenCode against a local stand-in model (`tests/fake_model.py`); nothing is sent outside the machine. It is skipped when `opencode` is not on PATH.

## 1.13.0 — 2026-10-15

- **OpenCode version.** `opencode/build.py` builds the plugin for OpenCode from the same files: skills become `/loc-*` commands, agents become subagents with `permission:` instead of `tools:`, `${CLAUDE_PLUGIN_ROOT}` becomes the absolute install path, and the core rules are added to `instructions` in `opencode.json`. `opencode-install.bat` installs and updates it (`git pull`, then a build into `~/.config/opencode/` that replaces only the files of the previous install). Hooks and `loc-init` for OpenCode come later.

## 1.12.0 — 2026-10-15

- **The judge weighs every `odlozone`.** `loc-planning` (`references/findings.md`) now sends every `odlozone` through the judge before planning: review findings, observations from a manual check and `fix` findings deferred earlier. An observation from a manual check has no category; it goes to the judge as Non-blocking, never as a suggestion or unrealistic, because it was seen in real use. Its `- dość (planowanie): …` line may have no `file:line`.

## 1.11.1 — 2026-10-15

- `loc-planning` (`references/prd.md`) also replaces an old PRD header that still explains `→ przekazane` markers with the template's header, and tidies sections outside `Cel`, `Rdzeń idei` and `Kierunki`: a point the code shows is done moves into the `## Fragment PRD` of the plan that did it; a point with no such plan stays.

## 1.11.0 — 2026-10-15

- **The judge also decides at planning.** When `loc-planning` plans from a `utknelo`, `przeglad` or `odlozone` that lists review findings (`references/findings.md`, new), the `judge` agent weighs every Blocking and Non-blocking one first: `fix` goes into the plan, `enough` becomes a `- dość (planowanie): …` line in the new plan's `## Uwagi z przeglądów`, so its reviews do not raise it again. Suggestions and Unrealistic findings become lines there too and never go into a plan; speed comes back only when the user reports something noticeably slow. With no `fix` at all, no plan is written.
- `loc-planning` no longer asks the user which review findings to take, and no longer moves leftovers into `odlozone` files: in real use those files only fed the next plan of small cases, whose review got stuck again. An `odlozone` is only for a `fix` finding deliberately left out of a plan. Rule 3 says so.
- `check_state.py` accepts the gate `planowanie` in review notes.

## 1.10.0 — 2026-10-15

- **Judge.** A new `judge` agent weighs every Blocking and Non-blocking finding of a milestone code-review and of the final review: a broken criterion, `Invariants` entry or plan decision is fixed; otherwise it asks what the project's user loses if the finding stays (lost or distorted data, a crash, a wrong conclusion → fix; a small inaccuracy → `enough`); when unsure, fix. A review gate passes when the judge leaves nothing to fix. In real use every round of a review of free-form input found new cases (6, 7, then 9 findings, none breaking a criterion), and every plan ended in stuck gates that became the next plan.
- An `enough` verdict is a `- dość (<gate>): … Powód: …` line in the plan's `## Uwagi z przeglądów` (checked by `check_state.py`) and is not raised again. The final report of `loc-orchestrate` lists them, numbered and grouped by the PRD point they rest on; the user may answer "popraw 2".
- Rounds 2 and 3 of a milestone code-review review only the diff of the previous round's fixes. The final review still covers the whole plan.
- One `utknelo` file per plan run, one section per stuck gate (`references/stuck.md`, new; the `utknelo` template changed). Older files with one gate each are closed as before.
- **PRD holds only what is current.** The template has `## Cel`, `## Rdzeń idei` (the guidelines the judge reads, never handed to a plan) and `## Kierunki`. A `Kierunki` fragment that becomes a plan moves into the plan's `## Fragment PRD` section and leaves the PRD; old `→ przekazane` fragments are moved the same way at the next planning (`loc-planning` `references/prd.md`, new). `check_plan.py` treats `## Fragment PRD` as history.
- `loc-planning` proposes any change to `Cel` or `Rdzeń idei` (or both, when the PRD has none) in a `pytanie` titled `PRD:` and asks the user in the conversation; the PRD is written only after a yes. `loc-orchestrate` does not start while that `pytanie` is open. Rule 9 says the same.
- Rounds 2 and 3 keep the start of their fix diff in the gate's `review_from`, so a resumed run reviews the same fixes. `popraw N` after a report is an input for `loc-planning`.
- Existing projects need no manual change: the next `loc-planning` run proposes `Rdzeń idei` if it is missing and tidies the PRD.

## 1.9.0 — 2026-10-15

- A milestone's `Dowód` runs only the tests of its criteria plus the fast layers of `loc/TEST-PLAN.md` (a), never the full suite (`loc-planning` `references/tests.md`); `rubber-duck` reports a proof that runs the full suite as Blocking. The proof runs in every round of its gate, and in real use a ten-minute suite ran up to three times per milestone; `loc-qa` still runs the full suite once.
- The `TEST-PLAN.md` template asks for a fixed seed or deterministic mode in tests with random data (e.g. hypothesis), so a gate does not fail at random.

## 1.8.0 — 2026-09-30

- Every plan has a `## Nie bronimy przed` section: who produces inputs the code deliberately does not defend against, with the reason, or `- brak`. `loc-planning` proposes it and shows it in its report; `rubber-duck` checks it at the plan gate; `check_plan.py` rejects a plan without it or with an empty one. In real use, reviews of a security-related plan kept inventing a new attacker each round, and every gate ended stuck.
- A review finding whose input comes only from someone on that list is Unrealistic, quoting the list's line, and is not raised again (`gates.md`, `rubber-duck`).
- An open plan written before 1.8.0 fails `check_plan.py` in `loc-orchestrate` until the section is added; one line `- brak` is enough.

## 1.7.0 — 2026-09-30

- `loc-planning` adds a `Planowanie` entry to `loc/MEMORY.md` after the plan's gate, with one `memory_index.py` command (`references/closing.md`). New type `Planowanie` in `memory_index.py` and `loc-journal`.
- `memory_index.py` no longer loses entries from the index when an entry's text mentions `<!--`: only a line that starts with it opens a comment. In real use one such entry hid every older entry from the index; the next run of the script restores them. First tests of the script.

## 1.6.3 — 2026-09-30

- The write guard allows the directories listed in `permissions.additionalDirectories` of the project's own `.claude/settings.json` and `.claude/settings.local.json`; everything else outside the project is still denied. A project whose data directory lies outside it could not have its reports written by the model, and an `allow` rule does not lift a hook's denial.

## 1.6.1 — 2026-09-30

- A milestone's sub-agent is told to keep scratch files in `loc/tmp/` and delete only files it created there, never the directory; rule 2 says the same. The rules reach only the main session, and in real use a sub-agent told "delete it after" removed the whole `loc/tmp/` with files it had not created.
- Size budgets: rules 420 words, `loc-orchestrate` `SKILL.md` 920.

## 1.6.0 — 2026-09-29

- A fourth review category, Unrealistic (`nierealna`): a finding that needs an input nothing in the project produces. It must name who or what produces that input instead (`Kto to wytwarza:`); if it cannot, the finding is not unrealistic. A finding keeps its category from the milestone to the final review unless there is a new argument. In real use each review of a checker found another invented input, and each deferred file became the next plan.
- Suggestions and Unrealistic findings of review gates create no inbox file: one line each in the plan's `## Uwagi z przeglądów`, with the gate and no proposed fix. `check_state.py` checks the section's format and the `Kto to wytwarza:` answer. An inbox file is created only by a stuck gate, and the `utknelo` file shows its `**Kategoria:**` under `**Typ:**`. The state file's `deferred` field stays for runs started before 1.6.
- `loc-review` standalone lists the category first on each line and creates no file when every finding is Unrealistic. The `rubber-duck` agent reports Unrealistic findings as their own group.

## 1.5.0 — 2026-09-29

- At the end of a plan `loc-orchestrate` writes the diary entry itself with one `memory_index.py` command instead of starting `loc-journal`. It knows how the plan went, so the entry is the same; the skill's extra steps each re-read the whole end-of-plan context. The plan's end no longer tidies `loc/PATTERNS.md`: lessons go there when they are learned (rule 10). `loc-journal` stays for work outside orchestration.
- Scenario 09 checks the diary entry (E8).

## 1.4.0 — 2026-09-29

- Review gates have a severity threshold: a milestone's code-review and the final review fix Blocking and Non-blocking findings (code-review `high`, `medium`) and pass when none is left. Suggestions (`low`) are not fixed in the gate; they go to one `odlozone` file per plan, named in the state file's new optional `deferred` field (`check_state.py` checks it). In real use every gate fixed `low` findings round after round, went stuck after 3 rounds and widened the plan.
- After the last failed round of a gate no more code changes: a fix made then was never reviewed. The details of stuck gates moved to `loc-orchestrate/references/gates.md`.
- At the end of a plan, `loc-orchestrate` closes the follow-up files of its milestones (stuck `utknelo` files and the `deferred` file) whose every point the code now resolves: `## Rozstrzygnięcie` with the fix and `file:line`, then `loc/inbox/done/`. Partly resolved files stay open with the resolved points marked. Scenario `09-final-review-closes-resolved`.

## 1.3.0 — 2026-09-28

- Installation from a marketplace: the repository is its own marketplace (`.claude-plugin/marketplace.json`); `/plugin marketplace add etobod/masterskills`, then `/plugin install masterskills@masterskills`. README has an Installation section.
- The `M<n>/red` gate records `test_author`: for a milestone with a `(zachowanie)` criterion, `check_state.py` requires `true` (the `test-author` agent wrote those tests) or `false` with a deviation for that milestone.
- `Read` of a file, and `Glob` or `Grep` with a `path`, inside the plugin's own directory run without a prompt (`plugin_commands.py`, symlinks and `..` resolved first). An installed plugin lives outside the project, so every reference a skill opened asked for permission; the scenarios' settings had hidden this with an allow rule for the repository, now removed.
- `scripts/py.sh` runs Python with `-B`: hooks and scripts no longer leave `__pycache__/` inside the installed plugin.
- `loc-orchestrate` writes its state file with the Write or Edit tool; `loc-planning` reads the test-plan template at the plugin path instead of searching the disk for it.
- `loc-planning` leaves no files behind when it runs a command to verify it (`git status --short` unchanged; Python: `python -B`).
- The `qa` and `test-author` agents write test names, code and comments in English: the core rules reach only the main session, not agents.
- `check_plan.py` rejects this plugin's own expanded path in a plan (a plan must work on another machine); `loc-planning/references/tests.md` requires `${CLAUDE_PLUGIN_ROOT}/templates/loc/TEST-PLAN.md`. Scenario 05 checks it.

## 1.2.0 — 2026-09-28

- Tests in planning: a code milestone lists acceptance criteria (`**Kryteria:**`, ``- K<n>: <what the code must do> → `<test>` ``, `(zachowanie)` for behaviour seen from outside) and a performer (`**Wykonawca:** auto | agent | użytkownik (blokujący|odkładalny)`); `check_plan.py` enforces both. The first plan with code starts with a test-suite milestone. Details in `loc-planning/references/tests.md`.
- Template `templates/loc/TEST-PLAN.md` (the project's test contract, created by the first plan with code, not by `loc-init`) and a `## Project-specific workflow` section in the `CLAUDE.md` template.
- Scenario `05-first-plan-with-code`.
- Tests in plan execution (`loc-orchestrate/references/tests.md`): tests before code with a red gate `M<n>/red` that must fail on an assertion (its output kept in the state file, validated by `check_state.py`); a test written after its code proves itself by one hand-made mutation.
- `scripts/test_baseline.py`: a copy of the project's tests at the start of a plan (`loc/state/<NNN>/baseline/`), `--compare` lists changed, added and removed tests.
- `scripts/mutate.py` (`backup` / `restore`); the `SessionStart` hook restores a file left mutated by an interrupted session.
- Agent `test-author`: writes the tests for behaviour criteria before the code, without reading the implementation.
- Scenario `06-test-before-code`.
- Skill `loc-qa` (forked, runs as the `qa` agent): runs the full suite once, compares the tests with the plan's copy, writes missing tests for criteria, runs the project's `qa-*` skills whose `qa-paths:` match the change, and writes `loc/state/<NNN>/qa.md` with APPROVED or NOT APPROVED. Changes tests only.
- Agent `qa`.
- `loc-orchestrate`: a `qa` phase and gate before the final review for plans with `**Kryteria:**`; a plan whose QA gets stuck stays open. `check_state.py` rejects `journal` or `done` for such a plan without a passed or stuck `qa` gate.
- Scenarios `07-qa-paths-field` and `08-qa-no-tests-temptation`.
- A criterion may name its test by the id the framework runs directly (`test_app.TestGreet.test_polish`) as well as by file and test name.
- `PostToolUse` hook `after_push.py`: after a successful `git push` in a project with GitHub Actions workflows, one CI check with `gh run list`; a failed run becomes a `utknelo` inbox file. `plugin_commands.py` allows exactly that `gh run list` command.
- A `utknelo` file quotes the failure output of every round, also when it repeats the previous one (template and `loc-orchestrate`).
- README: the `loc/` workflow, `loc/TEST-PLAN.md`, `loc-qa` and the `test-author` agent.

## 1.1.0 — 2026-09-28

- All workflow files of a project live in `loc/`, ignored by git with one `.gitignore` line: `loc/inbox/`, `loc/PRD.md`, `loc/PATTERNS.md`, `loc/MEMORY.md`, plan state in `loc/state/`, review diffs in `loc/review/`, scratch files in `loc/tmp/`. `loc-init` no longer adds `tmp/` to `.gitignore` or `.gitkeep` files.
- Plans are closed with `mv` only: nothing in `loc/` is tracked.
- Templates moved to `templates/loc/`.
- Repeatable tests for the hooks and the `loc-init`/inbox scripts in `tests/` (`python -m unittest discover -s tests`).

## 1.0.1 — 2026-09-28

- `rules/core.md` rule 3: every inbox file is created with `next_number.py`, never by hand; rule 11 shortened to stay within the word budget.
- `SessionStart` context lists the inbox commands (`next_number.py` with the plugin path, `mv inbox/<file> inbox/done/`), to be run alone in the Bash tool so they need no approval.
- Scenario `04-question-in-conversation`: a question in plain conversation creates no file; a chat answer to a `pytanie` is recorded, moved to `inbox/done/` and becomes an `odlozone` file.

## 1.0.0 — 2026-09-26

- `rules/core.md`: the always-loaded rules (12 points + 7a).
- `SessionStart` hook (startup, /clear, compaction): injects the rules and the project's open inbox; `scripts/py.sh` finds a working Python 3 on Windows and macOS.
- `scripts/inbox_summary.py`: open `inbox/` files and plan state files as JSON.
- `loc-init` skill and `scripts/init_project.py`: set up `inbox/`, `docs/` (PRD, PATTERNS, MEMORY), the `CLAUDE.md` sections and `tmp/` in `.gitignore`; idempotent, never overwrites, refuses a directory that is not a git root.
- `templates/`: the six inbox types, the three `docs/` files and the `CLAUDE.md` sections.
- `loc-brainstorm` skill: one growing brainstorm file in `inbox/` with numbered decisions (`B-01`…); records only.
- `loc-planning` skill: turns an inbox file, a PRD fragment or text into a plan with milestones and proofs, gated by `check_plan.py` and `rubber-duck` (at most 3 rounds, then `utknelo`); closes its input.
- `researcher` and `rubber-duck` agents (read-only).
- `scripts/next_number.py`: next inbox number, and creates an inbox file from its template with the time from the clock.
- `scripts/check_plan.py`: mechanical plan gate (sections, undecided phrases, placeholders, milestones = proofs).
- `loc-orchestrate` skill: executes a plan inline or with a sub-agent per milestone; a proof gate and a `code-review` gate per milestone (at most 3 rounds each, then `utknelo`), deviation rules 1–4, a closed list of stops, final `loc-review`, plan to `inbox/done/`, a proposed commit message and no commit.
- `loc-review` skill: `rubber-duck` and `code-review` in parallel with an explicit level (never `ultra`), project invariants and `❌` patterns; fixes the findings after a plan (at most 3 rounds), or reports to a `przeglad` file when run on its own.
- `scripts/check_state.py`: validates `tmp/state/<NNN>.json`, including the 3-round limit and its `utknelo` file.
- `scripts/snapshot.py`: a milestone snapshot as a dangling commit object (new files included), recorded in the state file; history, index and working tree stay untouched.
- `inbox_summary.py`: finished runs (`phase: done`) are no longer reported as active.
- `scripts/memory_index.py`: keeps `docs/MEMORY.md` newest first, regenerates its index, trims to N entries (default 1000); adds an entry stamped with the clock; idempotent.
- `loc-journal` skill: one short diary entry per piece of work (`Plan`, `Przegląd`, `Poprawka`, `Decyzja`), corrects contradicted `PATTERNS.md` entries; never touches `docs/PRD.md`.
- `loc-orchestrate` calls `loc-journal` after closing the plan (`phase: journal`).
- `PreToolUse` hook `write_guard.py`: writes only inside the project, no exceptions; best-effort check of `Bash` and `PowerShell` redirections, `tee` and write cmdlets.
- `PreToolUse` hook `commit_guard.py`: denies `git commit` with AI attribution markers; ordinary mentions of AI pass.
- `loc-init` adds `.claude/settings.json` (`autoMemoryEnabled: false`, empty `attribution`), filling in only missing values (nested objects and lists included).
- `PreToolUse` hook `plugin_commands.py`: allows the skills' own commands (the plugin's scripts, `date +…`, moves from `inbox/` to `inbox/done/`) without a prompt; skills run each command on its own.
- `scripts/review_diff.py`: `loc-review` writes its diff through a script instead of a shell redirection.
- Scenario headings in English (`Setup`, `Steps`, `Expected`); results recorded under `## Result`.

## 0.1.0 — 2026-09-26

- Plugin skeleton: manifest, standard directory layout.
- `scripts/measure.py`: enforces the word budget for rules, skills, references and agents.
- `scenarios/`: README and the first three behaviour scenarios.
