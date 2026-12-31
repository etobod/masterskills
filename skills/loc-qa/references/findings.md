# The review's findings, against the tests

The findings file holds every finding of the review; those the judge marked `fix` are `open`, the `closed` ones are never opened again. Give each `open` one an outcome, and write it into the file at once (`**Status:**`, and the line it needs below), so a cut run goes on from it: a finding that is no longer `open` is never done again. An older run's `findings.json` has the same words as keys.

**Earlier findings.** For each review under the plan's `## Review traceability` (an older plan: in its `**Source:**`) run `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/qa_state.py read --plan <NNN> --review <number>`: it prints only those accepted into this plan. The same problem as a finding of the file: one finding with both sources (`code-review; 003 #1`). Otherwise add it (`open`, `fix — 003 #1`, source `003 #1`). Its verdict stands: never judge it again, never open an excluded one, never search other reviews.

**A new defect you find** goes into the file too, source `loc-qa`, with its evidence and the `judge`'s verdict.

## Validate the tests

No code is fixed here. **A finding with a `test` already** (a cut run): run it. It passes: `tested`, without the judge. It fails: step 4 fixes the code on it.

For each other `open` finding, run the tests that cover its area on the code as it is:

1. **It is only about a missing, weak or outdated test**, not a bug in the code. Write or correct the test. It need not fail. It passes: `tested`, its name in `test`. It fails: step 4, like any other failing test.
2. **A test fails and shows the whole problem.** It is valid: write its name into `test` now, before any fix, the status still `open`. Step 4 fixes the code.
3. **The test passes, shows only part of the problem or fails for another reason.** The test is badly written: rewrite the test, never the code, and run it again, by the golden rule (step 4). Still not valid when the rounds end: `left`.
4. **No test covers it.** Add `- AC-NN (added in run): <the behaviour>` to the plan (the judge's `criterion` when the finding has one), never the bug's own words, write its e2e test with several inputs, never only the finding's own, and validate it as in 2 and 3.
5. **No e2e test can check it** (duplicated code, a race, the look): "What no test reaches" below.

| `status` | When | Also |
|---|---|---|
| `tested` | its test passes, the code or the test corrected | `test`: its name |
| `untested` | fixed, seen by the review below | `note`: why no test reaches it |
| `left` | stuck, or still wrong after round 6 | sent through `leftover.py --part errors` |
| `waiting for question` | the right behaviour is the user's to decide (`question`, step 9) | `question`: its file |

`tested` and `untested` also need `**Requirement:**`, the plan's `AC-NN` it breaks (none: add one as in 4), and `**Result:**`, what was seen last on the code as it is now: the command and its line, or the review or manual check that saw it.

## What no test reaches

Step 5 of the skill: the findings moved here and the plan's changes no test can cover, together. A round is a fix and one review.

1. `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/snapshot.py`; write the printed `hash` as `**From:**` into each finding moved here, unless a cut run already did.
2. Fix the findings; they are already `fix`, the judge does not weigh them again. The look of a page: the `designer` agent, then the checks and screenshots again and the `design-critic` once (`${CLAUDE_PLUGIN_ROOT}/skills/loc-orchestrate/references/design.md`, "End of the plan").
3. `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/review_diff.py --from <from> --out loc/review/<NNN>-untested.diff`. For the plan's changes no test can cover, once: the same with `--from <the plan's start> --paths <their files>` and `-uncovered.diff`. Then, for each diff:

```
Skill(skill: "code-review", args: "<files review_diff listed> medium — Review only the changes in <diff file>; check that these findings are fixed: <the ones being fixed, or none>. Do not review code outside the diff; do not run the test suite, it runs elsewhere: to confirm a finding, at most one short test, in the foreground, waiting for its result.")
```

4. Drop a finding outside that diff's hunks or already in the plan's `## Review notes`. The `judge` rules on the new ones only: `enough` → a line in `## Review notes` (`- enough (qa): …`), `fix` → fixed in the next round. Each goes into the findings file with its verdict.
5. A finding not fixed, or a new `fix`: the next round, by the golden rule (step 4). Nothing left: each finding `untested`. Stuck: `left`.
