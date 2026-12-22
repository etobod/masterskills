# The end of a plan: the review, then loc-qa

The milestones are built and nothing has checked them yet. First the review and its fixes: gate `review`, `phase: review`. Once it leaves nothing to fix, `loc-qa`: gate `qa`, `phase: qa`. The tests are written and run once, after the code has stopped changing. Nothing after `loc-qa` reviews code.

## The golden rule

Every loop that fixes in rounds follows it: rounds 1–3 alone, rounds 4–6 with the `architect`. Then whatever is still wrong goes to `leftover.py` and the work goes on. That is a stuck file in a `loc-director` course, otherwise the plan's `U` file. There is no round 7.

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/leftover.py --plan <plan path> --part errors --text "<file:line> — <what is wrong>; judge: <its word and reason>"
```

## 1. Scope

The plan, its `## Acceptance criteria` and the diff from the first milestone:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/review_diff.py --from <milestones[0].start> --out loc/review/<NNN>.diff
```

`empty: true` (only `loc/` changed): no review; the gate `review` gets `rounds: 0, passed: true`, and `loc-qa` still runs.

## 2. The review, round 1

Start them in the same step. A lost report is asked for again (core rule 6a).

- **`rubber-duck` agent**, in round 1 only. What was asked: the plan path. What was produced: the diff file and the changed files. Add: "Check the `Invariants` and `Limits` of `CLAUDE.md` and the `❌` entries of `loc/PATTERNS.md`."
- **`Skill(skill: "code-review", args: "<changed files> medium — also flag new code the project, its standard library, platform or dependencies already provide; do not run the test suite, it runs elsewhere")`**: always the explicit files and level, **never `ultra`** (it leaves the machine).
- **Design review**, when the plan changes what the user sees (`## Frontend` filled in `CLAUDE.md`): first the `ui_check.py` checks and screenshots, then the `design-critic` agent in `full` mode (`references/design.md`, "End of the plan").

## 3. The judge, every round

Give every finding a category and a verdict (`references/gates.md`). The `judge` gets every Blocking and Non-blocking finding not `rejected`, the rubber-duck's included. It also gets the plan path (its acceptance criteria), `loc/PRD.md` and `CLAUDE.md`. Per finding it answers one of:

- `fix`;
- `enough`;
- `challenges D-NN`;
- `fix` with a new criterion: a real defect that breaks no criterion. Add the criterion to the plan's `## Acceptance criteria` as `- AC-NN (added in run): <text>`; `loc-qa` tests it.

A `question` verdict means no document says what is correct. Send it through `leftover.py --part questions` with the judge's recommended text. The work goes on.

## 4. Fix, then the next round

Fix the code behind each `fix`. An `enough` Non-blocking finding of a few lines, in a file this run changed, is fixed in the same round too, with no review note. Other `enough` findings, Suggestions and Unrealistic ones become review notes, gate `review` (`references/gates.md`).

Rounds 2–6 run `code-review` and the judge on the fixes only (`references/gates.md`, "Later rounds"). From round 4 on, before fixing, call the `architect` agent in Triage mode. Give it the findings still to fix, the plan path, the rounds so far, `loc/PRD.md` and `CLAUDE.md`; for each point it says how to fix it. The gate **passes** when a round leaves nothing to fix. After a failed round 6, every finding still to fix goes to `leftover.py --part errors`. Record the file in the gate's `left`, then go on to `loc-qa`.

## 5. loc-qa

`Skill(skill: "masterskills:loc-qa", args: "plan <NNN>")` runs once the review gate passed or was left. In a clean context it:

- writes the e2e tests of what the plan changed;
- fixes the tests or the code by the golden rule;
- runs the whole e2e set once, without fixes;
- sends what is left through `leftover.py`.

It returns the verdict and each criterion `met`, `not met` or `for a person`. Record the gate `qa` from it: `rounds` its rounds, `passed` true on APPROVED, `left` the file it named. Never run its steps yourself, and never review its changes.

A criterion `for a person` (a look, a feel, a real device) goes through `leftover.py --part look`, with the steps and what to look at.

When QA reported `suite review due`, name it in your report with its command, `/masterskills:loc-review tests`; never start it: only the user does.
