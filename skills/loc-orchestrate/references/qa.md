# The end of a plan: the review, then loc-qa

The milestones are built and nothing has checked them yet. First the review, once: gate `review`, `phase: review`. It finds and sorts; it fixes nothing. Then `loc-qa`: gate `qa`, `phase: qa`. It writes the tests, and the code is fixed on tests that fail. A test seen failing before a fix and passing after it proves more than another round of opinions.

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

## 2. The review, once

Start them in the same step. A lost report is asked for again (core rule 6a).

- **`rubber-duck` agent**. What was asked: the plan path. What was produced: the diff file and the changed files. Add: "Check the `Invariants` and `Limits` of `CLAUDE.md` and the `❌` entries of `loc/PATTERNS.md`."
- **`Skill(skill: "code-review", args: "<changed files> medium — also flag new code the project, its standard library, platform or dependencies already provide; do not run the test suite, it runs elsewhere")`**: always the explicit files and level, **never `ultra`** (it leaves the machine).
- **Design review**, when the plan changes what the user sees (`## Frontend` filled in `CLAUDE.md`): first the `ui_check.py` checks and screenshots, then the `design-critic` agent in `full` mode (`references/design.md`, "End of the plan").

## 3. The judge

Give every finding a category and a verdict (`references/gates.md`). The `judge` gets every Blocking and Non-blocking finding not `rejected`, the rubber-duck's included. It also gets the plan path (its acceptance criteria), `loc/PRD.md` and `CLAUDE.md`. Per finding it answers one of:

- `fix`;
- `enough`;
- `challenges D-NN`;
- `fix` with a new criterion: a real defect that breaks no criterion. Keep it as `"criterion"` in the finding (§4), not in the plan: `loc-qa` adds it there when its own tests miss the defect.

A `question` verdict means no document says what is correct. Send it through `leftover.py --part questions` with the judge's recommended text. The work goes on.

## 4. The findings file

Fix nothing here. Write every `fix` into `loc/state/<NNN>/findings.json`, a list (`[]` when there is none):

```json
[
  {"id": "F1", "where": "export.py:41", "what": "an empty list writes no header", "status": "open"}
]
```

An `enough` Non-blocking finding of a few lines, in a file this run changed, joins the list too, with `"note": "small, no test"` and no review note. Other `enough` findings, Suggestions and Unrealistic ones become review notes, gate `review` (`references/gates.md`).

Then the gate `review` gets `rounds: 1`, `passed: true` and `"findings": "loc/state/<NNN>/findings.json"`. A reviewer whose report stays lost (core rule 6a): `leftover.py --part errors` says which review is missing, its file goes into the gate's `left`, `passed` is `false`, and the work goes on.

The list is the memory of the fixes: `loc-qa` gives each finding its outcome, and `check_state.py` refuses `journal` and `done` while one is `open`.

## 5. loc-qa

`Skill(skill: "masterskills:loc-qa", args: "plan <NNN>")`, in a clean context:

- writes the e2e tests of what the plan changed, before it reads the findings;
- compares them with the findings, and adds a test where a finding slipped through;
- fixes what no test can reach, with one look of `code-review`, then the code or the tests by the golden rule;
- runs only the tests the change can break, once, without fixes;
- sends what is left through `leftover.py`.

Its prompt is that line alone: never tell it what the review found, or its tests are written for the bugs instead of the behaviour.

It returns the verdict and each criterion `met`, `not met` or `for a person`. Record the gate `qa` from it: `rounds` its rounds, `passed` true on APPROVED, `left` the file it named. A finding still `open` after its report: run `loc-qa` again, once; it goes on from the list. Still `open`: `leftover.py --part errors` and status `left`. Never run its steps yourself, and never review its changes.

A criterion `for a person` (a look, a feel, a real device) goes through `leftover.py --part look`, with the steps and what to look at.

When QA reported `suite review due`, name it in your report with its command, `/masterskills:loc-review tests`; never start it: only the user does.
