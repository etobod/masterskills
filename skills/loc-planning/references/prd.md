# Keeping `loc/PRD.md` current

`loc/PRD.md` holds only what is current: the target, as if every plan were done. `## Goal`, `## Core idea` and `## Scenarios` are the project's guidelines: they never move into a plan, and the `judge` agent weighs review findings against them. `## Directions` are ideas waiting for a plan. What stops being current moves into the plan that made it stale. A state between plans ("until plan 3", "for now") goes into the plan's `## Out of scope` or the brainstorm, never into the PRD.

Take the date with `date "+%Y-%m-%d"`. `loc/` is not in git: nothing removed from the PRD may be lost, so copy it into the plan **before** removing it; before a plan exists, the `PRD:` question holds it.

## A `Directions` fragment becomes a plan

1. Copy the fragment, heading and text unchanged, into the plan under a `## PRD fragment` section placed before `## Resolution`, with a first line `Moved from loc/PRD.md <date>.`
2. Remove the fragment from the PRD.

**Old markers.** A fragment still marked `→ moved to loc/inbox/NNN-plan-….md` moves the same way into the plan the marker names (in `loc/inbox/` or `loc/inbox/done/`), else the plan you are writing.

**Old header.** A header explaining `→ moved to` markers is replaced by that of `${CLAUDE_PLUGIN_ROOT}/templates/loc/PRD.md`, keeping any line pointing to the decisions.

**Other sections** (e.g. a list of features to cut): a point the code already does moves, word for word, into the `## PRD fragment` of the plan that did it, when you can name it. A section left empty is removed.

## `Goal`, `Core idea` and `Scenarios`

**Before the plan** (SKILL.md §2 step 5), compare the input with these three sections, `## Decisions` and the `Invariants`, `Limits` and `## Frontend` of `CLAUDE.md`; after the gate, once more for what only the plan added:

- **What goes away.** List everything the input abolishes (a mechanism, a file, a step, a name) and grep `loc/PRD.md` and `CLAUDE.md` for each. Every hit is removed or rewritten, or kept with a reason in the question.
- **The plan changes them**: it adds a goal, drops one, or makes a point untrue (a plan that sends data to a server, against "data never leave the machine").
- **They are thin**: a point the input shows missing, e.g. a decided goal the judge would reject as out of scope.

First create a `question` file (`next_number.py --type question --source "<input file, or the plan after its gate; a PRD heading or the task text (one line, without double quotes, dollar signs, backticks or backslashes), then key <key>>" --by loc-planning`, title `PRD: …`). It opens with three short lists, one line per point: **Goes away**, **Changes**, **Is added**, each with the file (`PRD`, `CLAUDE.md`). Below them the full proposed wording, the old wording of every point that changes or goes, proposed `D-NN` lines, and the line `After the answer: write loc/PRD.md and CLAUDE.md (the old wording stays here), then /masterskills:loc-planning <input NNN> (a heading or text: this question's NNN), whose plan copies the old wording into its ## PRD fragment` (after the gate: `copy the old wording into the ## PRD fragment of plan <NNN>`). `loc-orchestrate` does not start while it is open: the judge must not weigh findings against stale guidelines. Then **ask the user with `AskUserQuestion`** (after the gate the `planner` never asks: it names the file in its report and the main session asks), showing the three lists: do they say what you want from the project, and do the technical points still hold. A point is a goal or a priority with its reason, never a description of the code or a repeat of `Invariants`.

- **Yes**: write the PRD and `CLAUDE.md`, run the tests (some pin PRD sentences), close the `question` (rule 8) and plan; the plan's `## PRD fragment` gets the old wording of each removed or rewritten point.
- **Changes**: apply them to the `question` and ask again.
- **No**: leave the files as they are and close the `question` with that answer. The whole input refused: no plan; close the input with `→ no plan (<date>): refused by the user`. A part refused: plan the rest, the point under `## Out of scope`. Never propose it again unasked.
- **No answer in this session**: the `question` stays open; before the plan, no plan is written; whoever handles the answer later follows its last line, then plans.

## `Decisions`

A lasting choice later plans must follow (a format, a threshold) is a line `- D-NN: <decision>. Reason: <why>. (<date>)`, numbered after the last `D-`. Plans cite it (`D-03`) instead of restating it. One the input settles is asked before the plan, with the points above. Any other proposed decision goes into one question file, never only into the report (`sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/next_number.py --type question --slug "decisions" --title "Decision: <topic>" --source "<plan path>" --by loc-planning`): each ready `D-NN` line with its practical effect, ending with the line `After the answer: write the approved lines to loc/PRD.md ## Decisions.` A changed decision keeps its number and is rewritten in full, as if it had always said so: never `replaces`, `extends`, `partly` or a reference to the old wording. The old line goes verbatim into the plan's `## PRD fragment`. `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/prd_lint.py` finds history left in the PRD.

Nothing else in the PRD changes: no status, no summary, no milestone list.
