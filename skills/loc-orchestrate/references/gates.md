# Review gates, the judge and review notes

## Categories

Every finding of the review at the plan's end (`references/qa.md`) gets one category:

- **Blocking** (`blocking`), checkable: a wrong result (an acceptance criterion not met is one), data lost or distorted, a crash or a hang, a failing test, a test that cannot fail on the wrong result it guards, a broken `## Invariants` entry of `CLAUDE.md`. Nothing else is blocking. code-review `high`.
- **Non-blocking** (`non-blocking`): any other real defect, in a case that does happen. code-review `medium`.
- **Suggestion** (`suggestion`): real but minor: style, wording, a comment in the wrong place. code-review `low`.
- **Unrealistic** (`unrealistic`): the finding needs an input or a state that **nothing in this project produces**: not its code, not its real data, not a user mistake you can foresee. Ask "who or what here would produce this?" and name the answer: the code that writes that input and why it never writes this form (e.g. "the report is written by the model following `report-format.md`, which uses no numeric entities"). If you cannot name it, the finding is not unrealistic. An input produced only by someone listed in the plan's `## Not defended against` is Unrealistic: quote that line as the answer.

The code-review names are a finding's severity, not the level a review runs at. When code-review gives no severity, judge it by these definitions; never lower one to pass the gate. A finding settled by `Not defended against` is never raised again. What the judge marks `fix` is fixed in `loc-qa`.

## Verdicts

Before the judge, give every finding a verdict from the code: `confirmed` (the code shows it); `needs_validation` (plausible, but the code alone cannot settle it, e.g. a race between two writes), which goes to the judge marked unconfirmed, never dropped; `rejected` (the code contradicts it), which goes to the judge with one line why. The gate keeps the counts in `verdicts`.

## The judge

After categories and verdicts, the `judge` gets every finding, Suggestions, Unrealistic and `rejected` ones included, the rubber-duck's and code-review's alike (each with `file:line`, category and verdict), the plan path (its `## Acceptance criteria`), `loc/PRD.md` and `CLAUDE.md`. For each it answers `fix` or `enough` with a reason; a real defect that breaks no acceptance criterion is `fix` with the missing criterion, kept in the finding (`references/qa.md`). Every finding goes into the findings file with its verdict (`references/qa.md` §4), each `enough` also becomes an `enough` line in the plan (below). Never overrule an `enough`, and never fix a finding the judge was not shown. Telling the user about the review, list every finding the judge saw: the `fix` ones, then each `enough` with the judge's reason in one sentence.

**A challenged decision.** A `challenges D-NN` verdict is not fixed: the decision holds until the user changes it. Call the `architect` agent in Challenge mode with the finding, its argument, the plan path, `loc/PRD.md` and `CLAUDE.md`, have the `judge` check that the question is needed and clear (`pre_user.py open --reserved decision`, core rule 3), and turn it into a `question` file (`next_number.py --type question --by "architect (Challenge)"`, title `Decision D-NN: <topic>`) with its options, the recommended one first. In a plan's run the finding is `waiting for question` and is asked before `loc-qa` starts (`references/qa.md` §4). When the decision stays, record `- enough (<gate>): <finding> Reason: challenges D-NN: <the argument>; the user keeps it`.

## Review notes in the plan

The judge's `enough` creates **no inbox file**. Each becomes one line in the plan file, in a section `## Review notes` placed right before `## Resolution` (create it at the first note):

```
- enough (review): `app.py:14` — the LINE_PREFIX comment sits above RAW_HTML. Reason: a comment, no behaviour changes [Goal]
- enough (review): `check.py:88` — the entity `&#51;` in a report shows 3 but counts 51. Reason: nothing produces it, the model writes the report from report-format.md, which uses no entities
- enough (review): `time.py:88` — "In the morning, around seven" gives 08:00. Reason: same part of day, the goal is patterns [Goal 2]
```

The gate is `review`, `qa` (found by `loc-qa`) or `planning` (judged by `loc-planning`); older plans also have `M<n> design`, `non-blocking`, `M<n> code-review` and `final-review` lines. Only the finding, no proposed fix. The line ends with `Reason:`, the judge's reason and its PRD point; an older plan's `suggestion` and `unrealistic` lines stay (the latter ends with `Who produces it:`); `check_state.py` rejects the section otherwise. A finding already listed as `enough` goes to the judge marked as already judged; without a new argument it stays `enough`, with no second line.

An older run's `deferred` file (in the state file) keeps getting its milestone Suggestions; close it as below.
