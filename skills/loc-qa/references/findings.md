# The review's findings, against the tests

The tests of step 2 are written and have run. `loc/state/<NNN>/findings.json` holds what the judge marked `fix`, each `open`. Give each one an outcome, and write it into the file at once, so a cut run goes on from it: a finding that is no longer `open` is never done again.

## Each open finding

**It already has a `test`** (a cut run): run it. It passes: `tested`, without the judge. It fails: step 4 fixes the code on it.

Otherwise:

1. **It is about a test** (missing, weak, out of date). Correct or write the test and run it once. It passes: `tested`, its name in `test`. It fails: 2.
2. **A test fails because of it.** That is its test: write its name into `test` now, before any fix, the status still `open`; step 4 of the skill fixes the code on it.
3. **No test fails.** The finding shows a behaviour no criterion names. Add `- AC-NN (added in run): <the behaviour>` to the plan (the judge's `criterion` when the finding has one), never the bug's own words, and give it a normal e2e test like any other criterion, with several inputs, never only the finding's own. It need not fail. Run it once:
   - it fails: that is its test, written into `test` as above;
   - it passes: the `judge` agent gets the finding, the test with its output, the plan path, `loc/PRD.md` and `CLAUDE.md`. `false`: status `false`, its reason in `note`; the test stays. `fix`: fix the code without another test (4).
4. **No test can reach it** (duplicated code, a race, the look), or its `note` says `small, no test`: "Fixes without a test" below.

| `status` | When | Also |
|---|---|---|
| `tested` | its test passes, the code or the test corrected | `test`: its name |
| `untested` | fixed without a test | `note`: why no test reaches it |
| `false` | the judge said so | `note`: the judge's reason |
| `left` | still wrong after round 6, or cannot be fixed here | sent through `leftover.py --part errors` |

## Fixes without a test

All of them together, before step 4, with one look of code-review:

1. `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/snapshot.py`; write the printed `hash` as `"from"` into each of these findings, unless a cut run already did.
2. Fix them. The look of a page: the `designer` agent, then the checks and screenshots again and the `design-critic` once (`${CLAUDE_PLUGIN_ROOT}/skills/loc-orchestrate/references/design.md`, "End of the plan").
3. `sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/review_diff.py --from <from> --out loc/review/<NNN>-untested.diff`, then:

```
Skill(skill: "code-review", args: "<files review_diff listed> medium — Review only the changes in <diff file>; check that these findings are fixed: <the ones being fixed>. Do not review code outside the diff; do not run the test suite, it runs elsewhere: to confirm a finding, at most one short test, in the foreground, waiting for its result.")
```

4. Drop a finding outside that diff's hunks. The `judge` weighs the rest: a `fix` is made and not looked at again; one you cannot make is `left`.
