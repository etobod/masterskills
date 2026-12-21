# Review gates, the judge and review notes

## Categories

Every finding of the review at the plan's end (`references/qa.md`) gets one category:

- **Blocking** (`blocking`), checkable: a wrong result (an acceptance criterion not met is one), data lost or distorted, a crash or a hang, a failing test, a test that cannot fail on the wrong result it guards, a broken `## Invariants` entry of `CLAUDE.md`. Nothing else is blocking. code-review `high`.
- **Non-blocking** (`non-blocking`): any other real defect, in a case that does happen. code-review `medium`.
- **Suggestion** (`suggestion`): real but minor: style, wording, a comment in the wrong place. code-review `low`.
- **Unrealistic** (`unrealistic`): the finding needs an input or a state that **nothing in this project produces**: not its code, not its real data, not a user mistake you can foresee. Ask "who or what here would produce this?" and name the answer: the code that writes that input and why it never writes this form (e.g. "the report is written by the model following `report-format.md`, which uses no numeric entities"). If you cannot name it, the finding is not unrealistic. An input produced only by someone listed in the plan's `## Not defended against` is Unrealistic: quote that line as the answer.

The code-review names are a finding's severity, not the level a review runs at. When code-review gives no severity, judge it by these definitions; never lower one to pass the gate. A finding keeps its category from round to round unless there is a new argument, such as naming who produces the input; one settled by `Not defended against` is never raised again. The review fixes what the judge marks `fix`.

## Verdicts

Before the judge, give every finding a verdict from the code: `confirmed` (the code shows it); `needs_validation` (plausible, but the code alone cannot settle it, e.g. a race between two writes), which goes to the judge marked unconfirmed, never dropped; `rejected` (the code contradicts it), dropped with one line why. The gate keeps the last round's counts in `verdicts`.

## The judge

Every round of the review, after categories and verdicts, the `judge` gets the Blocking and Non-blocking findings not `rejected`, the rubber-duck's and code-review's alike (each with `file:line` and category), the plan path (its `## Acceptance criteria`), `loc/PRD.md` and `CLAUDE.md`. For each it answers `fix` or `enough` with a reason; a real defect that breaks no acceptance criterion is `fix` with the missing criterion, which joins the plan (`references/qa.md`). Fix the `fix` ones. Each `enough` becomes an `enough` line in the plan (below) and is not fixed. The gate **passes when a round leaves nothing to fix**. Never overrule an `enough` to fix it anyway, and never fix a finding the judge was not shown. Telling the user about a round, list every finding the judge saw: the `fix` ones, then each `enough` with the judge's reason in one sentence.

**A challenged decision.** A `challenges D-NN` verdict is not fixed: the decision holds until the user changes it. Record it as `- enough (<gate>): <finding> Reason: challenges D-NN: <the argument>`. Then call the `architect` agent in Challenge mode with the finding, its argument, the plan path, `loc/PRD.md` and `CLAUDE.md`, and turn its report into a `question` file (`next_number.py --type question --by "architect (Challenge)"`, title `Decision D-NN: <topic>`) with its options, the recommended one first. Work goes on under the decision as it stands.

## Later rounds

Rounds 2–6 review only the fixes; from round 4 the `architect` says how to fix each point (`references/qa.md`). Before fixing, take a snapshot and store it in the gate as `"review_from"`, so a resumed run still has it. After fixing, `review_diff.py --from <review_from> --out loc/review/<NNN>-r<round>.diff`, then:

```
Skill(skill: "code-review", args: "<files review_diff listed> <level> — Review only the changes in <diff file>; check that these findings are fixed: <the ones being fixed>. Do not review code outside the diff; do not run the test suite, it runs elsewhere: to confirm a finding, at most one short test, in the foreground, waiting for its result.")
```

The level is `medium`; the `rubber-duck` ran in round 1 only. Drop any finding whose `file:line` lies outside that diff's hunks.

## Review notes in the plan

Suggestions, Unrealistic findings and the judge's `enough` create **no inbox file**. Each becomes one line in the plan file, in a section `## Review notes` placed right before `## Resolution` (create it at the first note):

```
- suggestion (review): `app.py:14` — the LINE_PREFIX comment sits above RAW_HTML
- unrealistic (review): `check.py:88` — the entity `&#51;` in a report shows 3 but counts 51. Who produces it: the model writes the report from report-format.md, which uses no entities
- enough (review): `time.py:88` — "In the morning, around seven" gives 08:00. Reason: same part of day, the goal is patterns [Goal 2]
```

The gate is `review` or `planning` (judged by `loc-planning`); older plans also have `qa`, `M<n> design`, `non-blocking`, `M<n> code-review` and `final-review` lines. Only the finding, no proposed fix. An Unrealistic line ends with `Who produces it:` and the answer, an `enough` line with `Reason:`, the judge's reason and its PRD point; `check_state.py` rejects the section otherwise. A finding already listed as `enough` goes to the judge marked as already judged; without a new argument it stays `enough`, with no second line.

An older run's `deferred` file (in the state file) keeps getting its milestone Suggestions; close it as below.

A round that still leaves something to fix: the golden rule (`references/qa.md`).
