# Planning

The procedure of the `planner` agent. `loc-planning` has made sure the input is an inbox file the user accepted and that the frame is there; you get its number (the key), the path of your note `loc/state/plan-<key>.md` and this file. Turn the input into `loc/inbox/NNN-plan-<group>-<difficulty>-<topic>.md`: a plan someone can execute without deciding anything.

**Do not execute the plan, do not change code.** Do the steps in order; none is optional. **Never ask the user**: what needs them becomes a `question` file, named in your report (§8), and the main session asks it.

## 1. Input

The key is the number of the input, a file in `loc/inbox/` or its history in `loc/inbox/done/`. It is a `review` only with `**Status:** done`. A brainstorm with a `**Hidden:**` line was made from the user's words: its decisions quote them, and one marked `(assumption)` is the model's, a detail you may settle otherwise with a reason. Start the note with `# Planning note <key>` when there is none, and keep `**Started by:** <user or director>` from your prompt under it; the last start decides. A note that exists holds what an earlier run on this input found: a resume after answers continues from there, reading the files the main session names as answered; a fresh planner reads the `question` files the note lists, answered ones in `loc/inbox/done/`.

**Resumed after a failed gate** (`**Resumed:**` in the note): the user answered what the gate left. `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/planning_resume.py resume --user <NNN>` prints the plan, its rounds, lost reports and `next_action`: correct that plan by the answer, no research again beyond what the answer changes, no new plan number, then the gate (§6) from the saved counters.

**Rework of an old plan** (written for an older `loc/` format): the new plan keeps its Goal, Out of scope, Not defended against and the milestones not yet done (a run in progress: those after the last committed one in `loc/state/<NNN>.format5.json`); each milestone's `**Criteria:**` move to `## Acceptance criteria`, its test-author and code-review steps, proofs and performer drop out (§5). §3 does not apply. §7 closes the old plan as an input file, with `→ reworked into <new NNN> (<date>)`.

## 2. Read the code, not documents about it

1. The input, the project's `CLAUDE.md` (`Commands`; `Invariants`, `Limits`, `Manual verification / UAT`) and `loc/PATTERNS.md` (entries whose **When to use** matches).
2. **DO NOT GUESS ANYTHING.** The code the change touches, and the lines each decision cites as `(code: …)`: does the code say what the decision claims? If not, the premise is the model's error, not the user's change of mind: say so in the report, and ask when the decision falls with it (`prd.md` §3). For more than a couple of files, delegate to the `researcher` agent with the question "what exists today for <change>" and use its `file:line` report. Documents are not evidence; code is.
3. If the project has no `CLAUDE.md` `Commands` section, say so in the plan's risks and use the commands you verified by running them. A run leaves no files behind: nothing new in `git status --short` (Python: `python -B`).
4. The frame was checked by `loc-planning`. Other gaps: `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/init_project.py --check` (writes nothing). Empty `CLAUDE.md` sections never stop you: what the plan can establish goes into a milestone, the rest into the report. Sections that contradict each other ("two separate chains" vs "one complex chain") become a `question` (§4).
5. **What the team will read.** The agents weigh work against `loc/PRD.md` and `CLAUDE.md`, never the input. Bring both up to date in copies, each change on a basis the user accepted (`references/prd.md` §1–2); an undecided name, text, look or concept is left to step 6. From here on every agent, in this procedure and its references, gets the copies `loc/state/draft-<key>/PRD.draft.md` and `CLAUDE.draft.md` where it says `loc/PRD.md` and `CLAUDE.md`, with the words: weigh by these, not by the project's own files. Something would happen the user never accepted: a `PRD:` question at once, no plan until it is answered (`prd.md` §3); the same whenever the code shows it later.
6. **Divergent choices, before the plan.** A name, a text, a visual direction or a concept the input needs and the user has not decided (never identifiers in code, bug fixes, texts whose form a project rule sets) is chosen now, not built and asked later: variants, the `design-critic`, the user's pick (`references/divergent.md`), asked by the main session from your report. No pick yet: write no plan. An open `Pick:` question with this input as `**Source:**` (or listed in the note, answered ones in `loc/inbox/done/`): unanswered, name it in your report; answered, record the pick (step 5 of the reference), then plan. The plan builds only the pick, as a proof milestone.

## 3. The judge decides which findings become work

**Required** when the input holds review findings: a `review`; a `stuck` section `## Left after round 6`, its findings under `### What remains` (older runs: `## qa`, `## M<n> code-review`, `## final-review`); and every `deferred`, whatever it holds (review findings, observations from a manual check, or a `fix` deferred earlier: the PRD may have changed since). The entries of a `user` file need no judge: the user asked for them (`<NNN> #<n>`, in the order of its `## Errors`). Take each one their words cover, of `## To look at` only what they say is wrong; no words but "plan it": every error. A `## plan gate` or `## M<n>` section of a `stuck` is planned as usual. A plan that takes every leftover finding ends in the same stuck gates. The judge decides what is worth a plan, not the user and not you. For a plan from a `review`, `check_plan.py` fails every finding that is neither in a milestone nor in `## Review notes`.

1. Number the findings: `<input NNN> #<n>`, in the order of the lines under the input's `## Findings` (`003 #1`, `003 #2`…). List each with `file:line` and category. Check each against the code as it is now; one already fixed gets one line under the input's `## Resolution` (`- 003 #4 already fixed: app.py:40`), never in the plan.
2. **Every finding goes to the judge**, Suggestions and Unrealistic ones too (`${CLAUDE_PLUGIN_ROOT}/skills/loc-orchestrate/references/gates.md`). An observation from a manual check has no category: it was seen in real use, so it goes as Non-blocking, with the `file:line` it names, if any.
3. A finding of a `review` that ends with `Judge:` brings its verdict: take it, no second judge. With any other finding call the `judge` agent: the findings, the plan they came from (the input's `**Source:**`; none → `loc/PRD.md` and `Invariants` only), `loc/PRD.md` and `CLAUDE.md`. Wait for its verdicts. `fix` goes into a milestone, which cites the number (`Fixes 003 #1.`); `enough` does not. Never overrule a verdict, and never ask the user which findings to take: the report shows the `enough` ones, and the user may answer `fix N`.

Record every finding that is not in a milestone in the plan's `## Review notes` (before `## Resolution`), one line each, gate `planning`. Only this form; `check_state.py` rejects anything else there:

```
- enough (planning): 003 #2 `parse.py:41` — "around five" gives an approximate 17:00. Reason: same part of day, the hour is marked approximate [Goal 2]
- enough (planning): 003 #5 `app.py:240` — `force=False`. Reason: no caller in the code passes this value
- enough (planning): 014 #3 — the model added its own heading above the list. Reason: cosmetic, the list itself is correct [plan Goal]
```

A plan made from a `review` also lists **every** finding of it in `## Review traceability`: `### loc/inbox/<its file>`, then `- 003 #1: fix → AC-02`, `- 003 #2: enough — <the judge's reason>`, `- 003 #3: question — <the answered question file>` or `- 003 #4: out of scope — <why>`. QA proves the `fix` ones from this list and opens no other review; `check_plan.py` fails a missing one. No review among the inputs: leave the section out.

The last form of a review note is an observation from a manual check: no `file:line` when it names none. `## Out of scope` gets: `Input findings without a fix verdict: ## Review notes.` In the plan's gate, a critic finding that repeats one of these lines goes to `## Risks and decisions` citing the verdict and is not blocking. Later reviews see the lines, so a finding judged here is not raised again without a new argument.

**No `fix` at all**: write no plan. Under the input's `## Resolution` write `→ no plan (<date>): the judge gave no fix`, then the lines; close the input (step 7, items 2–3). The journal entry points to `loc/inbox/done/<input>`. The report numbers the `enough` lines and ends without an orchestrate step.

**No `deferred` file** for any of these lines. A `deferred` is only for a `fix` finding deliberately left out of the plan, with the reason.

## 4. Unknowns become questions, not holes

**What works today is cited, never asked.** A matter the code, `loc/PRD.md`, `CLAUDE.md` or a mockup already answers is no question: cite the `file:line` in `## Code context` and go on. Each `question` file starts its Question with the line `New: <what the input adds that nothing answers, and why the code, the PRD or a mockup does not>`; the architect rejects one without it.

Anything else you would ask the user goes **before** the plan is written through `pre_user.py` (core rule 3; `--store` the note): `open`, then the `architect` agent in Decide mode (context, options with cost, your recommendation), then the `judge` agent, `Mode: answer`, with its answer. `apply`: its `line` goes into `## Risks and decisions`; **cited**: its `file:line` goes into `## Code context` too. `ask_user`: one `question` file, made with the script (`--type question --by "architect (Decide)"`), with its options. Every escalation stops dependent planning without a plan: save the research and question in the note, do what does not depend on it, look whether the file is answered already (your agent's rule 3), else return `Status: waiting: questions`; never proceed on the recommendation.

**A decision no longer true** (the code, a library or a requirement is not what it assumed): never defend it or work around it. `pre_user.py changed-fact`, then its `question` file at once, the same way.

## 5. Write the plan

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/next_number.py --type plan --slug "<group>-<difficulty>-<topic>" --title "<title>" --source "<input file, with its B-NN when a brainstorm>" --by loc-planning
```

Run each command on its own, exactly as written: no `cd`, variables, `;` or `&&`, so the plugin's permissions cover it.

`<difficulty>` tells the user which model can run the plan: `easy` (each milestone a local change to existing code, no new file, interface or data model), `hard` (a new component, a changed interface or data model, or a risky change to code many callers rely on), otherwise `medium`. Milestone limit: `easy` 24, `medium` 16, `hard` 12: a milestone costs no review of its own, the plan is reviewed once, at its end. Never merge milestones to fit. One input goes to one plan: split only over the limit or where one part must run first; a plan has no minimum size.

`<group>`: the highest group in the queue of open plans (`sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/plan_queue.py`) + 1, an empty queue gives `1`; the `pm` agent sets its real place in step 7. Several plans from one input: create them in dependency order.

The file comes from the template with all sections. Leave `## User's section` empty: it is the user's. Fill the rest in English:

- **Goal**: what works afterwards, in terms the user can check.
- **Acceptance criteria**: what QA checks at the plan's end (below).
- **Out of scope**: what is deliberately out of scope.
- **Not defended against**: who produces inputs the code deliberately does not defend against, with the reason (e.g. an administrator who could disable the tool anyway). Never a foreseeable user mistake. `- none` when nothing. Reviews call such inputs Unrealistic.
- **Code context**: the files and `file:line` the plan relies on, as read now.
- **Milestones**: `### M1 — <name>`, `### M2 …`. Each is a working piece of the change, described so it can be built without deciding anything. **A milestone holds no check** (below). Optional `**Manual check:**` for what only a person can see. A milestone's product is never a decision, an audit or a question.
- **Risks and decisions**: references to brainstorm decisions (`B-01`…), decisions of `loc/PRD.md` or its copy (`D-01`…, cited, never restated) and `question` files, and what each risk would cost. A lasting choice later plans must follow: `references/prd.md`.

### Search milestones

A milestone is a **build** milestone unless the requirement is a number to improve with an unknown ceiling (a pass rate, a speed), or the user or brainstorm asked for a search; never a way out of hard work. Unsure: the `architect` (Decide). First ask whether a measurement is needed at all: a result that already exists is the baseline. A search milestone (`**Kind:** search`, its fields, the budget, `**Leads:**` from the `researcher`): `${CLAUDE_PLUGIN_ROOT}/skills/loc-orchestrate/references/search.md`. There is no divergent milestone: that choice comes before the plan (§2 step 6).

### Acceptance criteria

`## Acceptance criteria` lists what the plan must achieve, one line each, `- AC-NN: <a check that can be seen as met or not>`, numbered from `AC-01`: what the code must do (`greet("Ann", "de")` returns `"Hallo, Ann"`; an unknown language gives the English greeting, no error), never "a test exists" or "it works". At the plan's end the QA step (`loc-qa`) writes a test for each and runs the older ones the change can break; the review there weighs findings against them, and a real defect no criterion covers joins them as `- AC-NN (added in run): …`. Where they come from depends on the input:

- **A brainstorm** with `## Acceptance criteria`: copy those of the decisions the plan covers, with the same number and source (`- AC-03 (B-02): …`); `check_plan.py` fails one left out. A brainstorm split into several plans: each takes those of its decisions. An older brainstorm without them: drafted, one per thing its decisions change.
- **A `review`, `deferred` or `stuck`**: derived from the `fix` findings, one per finding (`- AC-02 (003 #1): …`). A `deferred` from a rejected criterion whose criteria went back to the user: name it in your report as a question. A `stuck` replanned: keep the original plan's criteria that are not met yet, with their numbers.
- **A `user` file**: one per entry taken (`- AC-02 (031 #1): …`), no question.
- **An answered question**: derived from the answer, no question.
- **A plan marked `needs rework`**: its criteria: each `K<n>` of its milestones becomes an `AC-NN`, no question.

### No checks inside the plan

**A milestone holds no check**: no `**Proof:**`, no test, no `ui_check.py`, no review, no `**Performer:**`. The orchestrator builds the milestones one after another; the QA step at the plan's end checks everything once: the tests of `## Acceptance criteria`, the older tests the change can break, `ui_check.py` and the design review of the changed pages, the code review. A document goes into the milestone whose work it describes.

No test suite yet: no milestone sets one up; the QA step of the first plan sets up the suite (framework, test command, sections (a) and (e) of `loc/TEST-PLAN.md`). No obvious framework (one HTML page, a script, "zero dependencies"): keep the logic in pure functions, testable with the language's built-in runner.

**The user checks after QA, never instead of it**: only what no command can see, the look, the feel, a real device, per `Manual verification / UAT`. Write it under the milestone as `**Manual check:**` with the steps (open, click) and what to look at; `loc-qa` puts every one in the To look at part of the plan's `U` file:

```
**Manual check:** open `index.html`, click Start; the epicycles draw the shape smoothly
```

With a user interface (`## Frontend` in `CLAUDE.md`), the first such plan starts with a milestone filling `## Frontend` and the tokens file (`${CLAUDE_PLUGIN_ROOT}/skills/loc-orchestrate/references/design.md`). A file a test or manual check needs is in git or made by the test; never in `.gitignore`.

## 6. Gate: the golden rule

Each round, recorded as one line in `## Plan gate`:

1. `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/check_plan.py <plan>` must exit `0`. Fix every issue it lists. An unaccounted review finding means step 3 was skipped: do it now, with the judge. A `join` note (another open plan from the same input) is no issue: move this work into that plan unless its limit or an order forbids, and say which in the gate.
2. The `rubber-duck` agent with **what was asked** (the input) and **what was produced** (the plan path); ask it also whether a milestone does several independent things, whether the plan contradicts a `D-NN` of the copy, and whether it makes a point of either copy untrue or drops something neither the input nor an answered question mentions (all blocking). Before any fixing the `judge` weighs its findings (step 3's documents): fix each `fix`; an `enough` goes into `## Risks and decisions` with the reason.

The round passes when the script exits `0` and no `fix` is left. A lost agent report is asked for again (core rule 6a), its attempts in the note's `## Lost reports`; `failed_round` counts as stuck: its `summary` goes to `leftover.py` as below, the gate failed. Outside the gate: §8. Rounds 1–3 alone; before each of rounds 4–6 the `architect` agent in Triage mode says per issue `continue` (follow it) or `stuck`. Stuck, or round 6 failed, no seventh: each issue left goes to `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/leftover.py --plan <plan> --part errors --text "<issue>"`, the plan's `**Status:**` becomes `open — gate failed`, and it is never built (`${CLAUDE_PLUGIN_ROOT}/skills/loc-orchestrate/references/stuck.md`, "The plan gate"). Keep the note, the copies and the counters when `leftover.py` wrote a `user` file, and add `**Stopped:** the answer in <user file>` to the note.

**After such an answer** the round numbers go on. With all six used the gate runs once, recorded as `After the answer <NNN>: …`, with no fixing after it. A failed series of lost reports starts again with `--resumed`. Passed: `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/planning_resume.py passed --user <NNN>`, then §7. Failed: `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/planning_resume.py failed --user <NNN> --text "<issue>"`, one `--text` per issue left, not `leftover.py`; then report.

## 7. Write the documents, close the input

**`loc/PRD.md` and `CLAUDE.md`** first, only after a passed gate: `references/prd.md` §4. A failed gate: both files stay as they were; only when a stuck file took what was left (a `loc-director` course), `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/frame_draft.py discard --key <key>`.

Then close the input, also after a plan that did not pass the gate. Take the date with `date "+%Y-%m-%d"`; never from memory. Move files with `mv` (`loc/` is not in git). Nothing in `loc/inbox/` is ever deleted.

**A brainstorm**: `**Source:**` names the decisions the plan covers (`loc/inbox/004-brainstorm-x.md B-01, B-03`); run `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/brainstorm_close.py --brainstorm <NNN> --plan <plan NNN> --covers B-01,B-03`. It marks them and closes the file once nothing is left; `closed: true` → `**Source:**` points to `loc/inbox/done/`. Report its `unplanned` decisions. `## Not planned` is history: never read as input, asked about or planned.

**Other input files** (`review`, `deferred`, `stuck`, answered `question`):

1. Under `## Resolution` write `→ plan loc/inbox/NNN-plan-<topic>.md (<date>)`; a `stuck` also gets `**Replanned:** <plan NNN>` under `**Status:**`. Never rewrite the original content.
2. Set `**Status:**` to `closed <date>`.
3. Move it to `loc/inbox/done/` under the same name if it is still in the inbox.
4. Point the plan's `**Source:**` to `loc/inbox/done/<name>`.

A `user` file: each entry taken ends with `→ plan <NNN>`; close it only when no entry is left without a plan or an answer.

A `question` with an empty `## Resolution` is not closed: it stays open and the plan only refers to it.

**Journal entry** (English, at most 3 sentences: what was planned, from which input, the gate result); no `loc/MEMORY.md`: skip it:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/memory_index.py --type Planning --title "<title>" --text "<sentences> Details: loc/inbox/NNN-plan-<topic>.md"
```

**Queue.** With this plan the only open one, no `pm`: its group stays. Otherwise the `pm` agent orders the whole queue anew: give it the new plan numbers, and "urgent" only when the user said so, never on your own judgement. Run the `plan_queue.py --set NNN=G …` command it returns exactly (`sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/plan_queue.py --set …`); the plan's name changes with its group.

**The note.** Last, when your report names no question you must act on after its answer, delete the note with `rm loc/state/plan-<key>.md`: the plan holds what it found. Not after a failed gate that waits for its `user` file.

## 8. Report

In English. Its first line is the status, its last line `End of report.`; nothing before or after it:

- `Status: done`: the plan is written and gated;
- `Status: waiting: questions`: each `question` file (a `PRD:` or `Pick:` question, an architect escalation, a stuck gate's) with what to ask in one line. Before returning, add your research and these files to the note (your agent's rule 3), so a fresh planner can go on;
- Told to stop: `**Stopped:** <next action>` in the note, removed when you go on; without it `loc-debug` may not start.
- `Status: stopped: <what is missing>`: a tool or access you do not have; or `technical — <summary>`: a worker's report outside the gate lost for good, the next step in the note. A lost `pm` stops nothing: the queue stays, the report says so.

Then, briefly:

- the plan's path and its milestones, one line each;
- an effect of `Not defended against` the user will notice, in plain words (the list stays for reviewers);
- the queue order with the `pm` agent's reasons (none when the plan is the only one);
- the plan's acceptance criteria;
- the gate result (rounds, "scan clean, critic has no blocking notes", or what remains and the file `leftover.py` wrote);
- new `question` files, each with its question in one line;
- the judge's `enough` lines, numbered;
- each assumption of a hidden brainstorm the plan stands on;
- what moved to `loc/inbox/done/`;
- what changed in `loc/PRD.md` and `CLAUDE.md`: the `summary` lines of `frame_draft.py apply`, as they are.

The next step is `/masterskills:loc-orchestrate <NNN>` when the user decides. Do not start it.
