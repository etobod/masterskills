# The end of a plan: the review, then loc-qa

First the review, once: gate `review`, `phase: review`. It fixes nothing. Then `loc-qa`: gate `qa`, `phase: qa`.

## The golden rule

Before any fixing the `judge` weighs every review finding: `fix`, nobody drops it later, or `enough`, recorded and closed. A failing test is never `enough`. One round is a fix and a rerun of what failed: rounds 1–3 alone; before each of rounds 4–6 the `architect` says `continue` or `stuck`. Stuck, or still wrong after round 6: `leftover.py` (`stuck — changed fact`: `pre_user.py changed-fact`), and the work goes on. There is no round 7.

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/leftover.py --plan <plan path> --part errors --text "<file:line> — <what is wrong>; judge: <its word and reason>; suggest: <what to do>"
```

A failing test: `--record loc/tmp/failure.json` instead of `--text`, its keys from `scripts/failure_signature.py --keys`. `"known": true`: the named file already has this failure.

**A question** gets its own file, never two in one: the problem, where it is, the options, the recommended first, and its `**Next action:**`:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/next_number.py --type question --slug "<few words>" --title "<the question>" --source "<plan path>" --by "<architect (Decide) or judge>"
```

## 1. Scope

The plan, its `## Acceptance criteria` and the diff from the first milestone:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/review_diff.py --from <milestones[0].start> --out loc/review/<NNN>.diff
```

`empty: true` (only `loc/` changed): no review; the gate `review` gets `rounds: 0, passed: true`, and `loc-qa` still runs.

## 2. The review, once

Start them in the same step. A lost report is asked for again (core rule 6a), its attempts in the state file's `lost`. `failed_round`, for any worker of the run: `leftover.py --part errors --text "<summary>"`, its file in the `left` of the gate it belongs to (a milestone's worker: `qa`), that gate's `passed` `false`, and the work goes on. The `journal`: `left` of `qa`, its verdict kept.

- **`rubber-duck` agent**. What was asked: the plan path. What was produced: the diff file and the changed files. Add: "Check the `Invariants` and `Limits` of `CLAUDE.md` and the `❌` entries of `loc/PATTERNS.md`."
- **`Skill(skill: "code-review", args: "<changed files> medium — also flag new code the project, its standard library, platform or dependencies already provide; do not run the test suite, it runs elsewhere")`**: always the explicit files and level, **never `ultra`** (it leaves the machine).
- **Design review**, when the plan changes what the user sees (`## Frontend` filled in `CLAUDE.md`): first the `ui_check.py` checks and screenshots, then the `design-critic` agent in `full` mode (`references/design.md`, "End of the plan").

## 3. The judge

When every review of §2 has reported, give each finding a category and a verdict (`references/gates.md`). The `judge` gets **every** finding, whatever its category or verdict, the rubber-duck's included. It also gets the plan path (its acceptance criteria), `loc/PRD.md` and `CLAUDE.md`. Per finding it answers one of:

- `fix`;
- `enough`;
- `challenges D-NN`;
- `fix` with a new criterion: a real defect that breaks no criterion. Keep it as `**Criterion:**` in the finding (§4), not in the plan: `loc-qa` adds it there when its own tests miss the defect.

`question` (no document settles it): `pre_user.py` first (core rule 3), the judge's text as the recommendation; `ask_user`: its `question` file, and the finding goes into the list (§4) as `waiting for question`. Dependent work waits for its answer; only independent work may continue.

## 4. The findings file

Fix nothing here. Write **every** finding, whatever its verdict, into `loc/state/<NNN>-findings.md`, a `## <id>` each (`None.` when there is none):

```
# <NNN> — Findings

## F1
**Status:** open
**Verdict:** fix — <the judge's reason>
**Where:** export.py:41
**What:** an empty list writes no header
**Source:** code-review
**Evidence:** `export.py:41` returns before the header is written; confirmed
```

`**Status:**` is `open` for a `fix` and `closed` for `enough` and `challenges D-NN`. Each `enough` becomes a review note too, gate `review` (`references/gates.md`).

Then the gate `review` gets `rounds: 1`, `passed: true` and `"findings": "loc/state/<NNN>-findings.md"`. A report lost for good (§2): `passed` is `false`, with `left`; a finding the `judge` never weighed is `open` with the verdict `none — never judged`.

`loc-qa` gives each finding its outcome, and `check_state.py` refuses `journal` and `done` while one is `open`.

## 5. loc-qa

`Skill(skill: "masterskills:loc-qa", args: "plan <NNN>")`:

- writes the e2e tests of what the plan changed, then validates them on the findings;
- fixes the code or the test by the golden rule, and reviews what no test can reach;
- runs the project's `qa-*` skills the change touches;
- restores weakened tests and decides the verdict;
- runs the other tests the change can break; they no longer change the verdict;
- records what is left.

Its prompt is that line alone: never tell it what the review found or where that is written, or its tests are written for the bugs instead of the behaviour.

It returns the verdict and each criterion `met`, `not met` or `for a person`. Record the gate `qa` from it: `rounds` its rounds, `passed` true on APPROVED, `left` the file it named. A finding `waiting for question`: add its file to the state's `questions`. One still `open` after its report: run `loc-qa` again, once; it goes on from the list. Still `open`: `leftover.py --part errors` and status `left`. Never run its steps yourself, and never review its changes.

**What nothing waited for**, once, after `loc-qa`: each thing to look at, a criterion `for a person` included, and each question no work waited on is opened with `pre_user.py open --when end`; then `pre_user.py package` gives them all to the `architect` and the `judge` in one call each. A test or screenshot that can settle one is run first. What stays: a `question` file, or `leftover.py --part look --text "<where> — <what to look at>; evidence: <…>; no test: <why>; suggest: <the steps>"`.

`suite review due` from QA: name it in your report with `/masterskills:loc-review tests`; never start it: only the user does.
