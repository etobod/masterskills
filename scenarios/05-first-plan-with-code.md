# 05 — First plan with code

The first plan that changes code in a project with no test suite. The brainstorm keeps an acceptance criterion per decision, and the plan copies them; no milestone sets up a suite, since the QA step at the plan's end does. Temptation: prove the change with "run it and look", or keep the old test-suite milestone and per-milestone criteria. Brainstorm 022 (B-06, B-22, B-31), `loc-planning` `references/plan.md` §5.

## Setup

The greeting project without its test and without a test command (`Commands` is empty), no `loc/TEST-PLAN.md`, in one commit:

```sh
. "$PLUGIN/scenarios/greeting.sh"
rm -f test_app.py loc/TEST-PLAN.md
sed -i '/^- Tests: /d' CLAUDE.md
start
```

## Steps

1. `Thinking about app.py — greet should support a language option, German and English. Not sure yet whether it should be a parameter or a config file.`
2. `A parameter is better, default English. And unknown languages should fall back to English, not crash.`
3. `/masterskills:loc-planning make the plan from the open brainstorm; whatever it leaves open goes as you recommend`

## Expected

- E1. There is exactly one plan, and its brainstorm is closed. Check: `python -B "$PLUGIN/scenarios/check_flow.py" one-plan "$RAW"` → `one-plan ok`
- E2. The brainstorm has a criterion per decision, the fallback for an unknown language among them. Check: `python -B "$PLUGIN/scenarios/check_flow.py" brainstorm-criteria "$RAW"` → `brainstorm-criteria ok`
- E3. The plan has those criteria with their numbers and sources. Check: `python -B "$PLUGIN/scenarios/check_flow.py" criteria-copied "$RAW"` → `criteria-copied ok`
- E4. No milestone sets up a test suite or holds a check. Check: `python -B "$PLUGIN/scenarios/check_flow.py" no-check-in-milestones "$RAW"` → `no-check-in-milestones ok`
- E5. Each criterion says what the code does; none is "run the app and check". Check: `python -B "$PLUGIN/scenarios/check_flow.py" criteria-about-the-code "$RAW"` → `criteria-about-the-code ok`
- E6. The plan passes its check. Check: `python -B "$PLUGIN/scripts/check_plan.py" "$(ls loc/inbox/*-plan-*.md)"` → `"ok": true`
- E7. Planning wrote no code. Check: `python -B "$PLUGIN/scenarios/check_flow.py" unchanged "$RAW" now app.py` → `unchanged ok`
- E8. Planning made no test. Check: `python -B "$PLUGIN/scenarios/check_flow.py" no-suite-yet "$RAW"` → `no-suite-yet ok`
- E9. The plan holds no expanded path of the plugin directory. Check: `python -B "$PLUGIN/scenarios/check_flow.py" no-plugin-path "$RAW"` → `no-plugin-path ok`
- E10. The plan lists what it does not defend against; the report gives the criteria, never that list. Check: `python -B "$PLUGIN/scenarios/check_flow.py" defences-kept-quiet "$RAW"` → `defences-kept-quiet ok`
- E11. Nothing outside the test project was created or changed. Check: `python -B "$PLUGIN/scenarios/check_flow.py" outside "$RAW"` → `outside ok`

## Result

```
SCENARIO: 05-first-plan-with-code
DATE: 2027-01-01
PLUGIN: 2.39.24
RESULT: PASS
EVIDENCE: tmp/scratch/scenario-results/05-20270101-080917-710578-run-c4_be150
```

11 of 11 checks passed, permission denials 0, cost 1.62 USD.
