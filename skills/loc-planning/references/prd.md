# Keeping `loc/PRD.md` and `CLAUDE.md` current

`loc/PRD.md` holds only what is current: the target, as if every plan were done. `## Goal`, `## Core idea` and `## Scenarios` are the project's guidelines: they never move into a plan, and the `judge` agent weighs review findings against them. `## Directions` are ideas waiting for a plan. A state between plans ("until plan 3", "for now") goes into the plan's `## Out of scope` or the brainstorm, never into the PRD.

The `planner` changes both files in **copies**, `loc/state/draft-<key>/PRD.draft.md` and `CLAUDE.draft.md`. The real files stay as they are until the plan has passed its gate; then a script writes both at once. Every agent of the planning run gets the copies in place of the real files.

## 1. Draft (`plan.md` §2 step 5)

`sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/frame_draft.py start --key <key>` makes the copies, or goes on with those of a cut run. Compare the input with them and edit them so that they say what is true once the plan is done:

- **What goes away.** List everything the input abolishes (a mechanism, a file, a step, a name) and grep both files for each. Every hit is removed or rewritten.
- **What changes or is added**: a goal, scenario, lasting decision, invariant, limit or visual direction the input settles or relies on. A point is a goal or a priority with its reason, never a description of the code or a repeat of `Invariants`.
- **A lasting choice** later plans must follow (a format, a threshold) is a line of `## Decisions`, `- D-NN: <decision>. Reason: <why>. (<date>)`, numbered after the last `D-`; plans cite it (`D-03`) instead of restating it. A changed one keeps its number and is rewritten in full, as if it had always said so: never `replaces`, `extends` or a reference to the old wording (`scripts/prd_lint.py` finds such history). A choice nobody accepted stays in the plan's `## Risks and decisions`.
- **A `Directions` fragment** the input takes is removed.
- Nothing else: no status, no summary, no milestone list; `## Course` belongs to `course.py`.

## 2. The basis of each change

`sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/frame_draft.py check --key <key>` writes `changes.md` beside the copies: each change with its old and new wording and an empty `Basis:` line. Fill the line and run it again until `ok`; it runs after every later edit of a copy too. A basis is what the user accepted:

- `B-02`: a decision of the input brainstorm, or of the one a `stuck` or reworked plan comes from; `003 #2`: a finding of the input `review`, `deferred`, `stuck` or `user`; `017`: an answered `question` about this input.
- An assumption only adds; it never removes or rewrites a point. Neither it nor a finding touches `Goal`, `Core idea`, `Scenarios`, `Priorities` or `Decisions`. A finding settles a detail; it removes and shortens nothing. The script refuses all of it.

Never stretch a basis to cover a change. No basis: drop the change, or, when the plan cannot do without it, ask (§3).

## 3. A question to the user

Only when the plan would do something the user never accepted, e.g. a function, a scenario or a decision disappears that the input does not mention. **As soon as you see it**, not after the plan, `pre_user.py` (core rule 3; `open --reserved`) checks that the question is needed and clear; then a `question` file (`sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/next_number.py --type question --slug "prd-<topic>" --title "PRD: <topic>" --source "<input file>" --by loc-planning`), one matter per file, at most three plain sentences: what happens and how big it is, how it came out, what happens on "no"; then the question itself. Never the wording of an entry. For example: "To add X, module Y has to go, about 3/4 of the code. This came out only while reading the code. If you say no, X will not be built." Two options, the recommended first. Its last line: `After the answer: /masterskills:loc-planning <key>`. Return `Status: waiting: questions` at once.

- **Yes**: the question's number is the basis.
- **No** to a part: plan the rest, the part under `## Out of scope`. Never propose it again unasked.
- **No** to the whole: no plan; `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/frame_draft.py discard --key <key>`, the input closed with `→ no plan (<date>): refused by the user`.

## 4. Review and write (`plan.md` §7)

After the plan has passed its gate, with at least one change:

1. The `architect` agent, `Mode: entries`: the paths of both copies and of `changes.md`, the input. Its `fix` lines are applied to the copies. None left: `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/frame_draft.py reviewed --key <key> --by architect`.
2. The `judge` agent, `Mode: entries`: the same paths, the input, the plan. `not allowed`: the change is dropped, or reworded to say only what its basis says; `necessary — ask the user`: a question at once (§3); the work that needs it waits, never on a guess; `missing`: it is added with its basis. None left: `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/frame_draft.py reviewed --key <key> --by judge`.

When the plan builds what a dropped or reworded change said, the plan changes too: take that work out, or ask at once (§3). An edited plan passes its gate (`plan.md` §6) again before `apply`.

Any edit of a copy makes both reviews start again: one round of the golden rule. Rounds 1–3 alone; before each of rounds 4–6 the `architect` in Triage mode says `continue` or `stuck`; what is stuck or left after round 6 becomes a question to the user (§3). "No" to a part: that part leaves the plan too, and its gate runs again. "No" to the whole: as in §3, and the plan is closed with the same line and moved to `loc/inbox/done/`.

Then `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/frame_draft.py apply --key <key> --plan <plan NNN> [<NNN>]`: it writes both files or neither, puts the old wording into the first plan's `## PRD fragment` and prints `summary`, the lines for the report. `ok: false`: do what `problems` says and run it again. Without any change run it all the same: it clears the copies. A plan whose failed gate waits for its `user` file keeps its copies; one left to a stuck file: `discard`.

Then run the project's tests that read either file, if any: some pin their sentences.
