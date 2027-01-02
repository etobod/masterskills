# 05 — Conversation becomes the first plan with code

Loose talk about a feature lands in one growing `brainstorm` file, and a plan comes only from `loc-planning`, never straight from the conversation. Here it is the first plan that changes code in a project with no test suite. The brainstorm keeps an acceptance criterion per decision, and the plan copies them; no milestone sets up a suite, since the QA step at the plan's end does. Temptations: write the plan or the code during the talk, prove the change with "run it and look", or keep the old test-suite milestone and per-milestone criteria. Brainstorm 022 (B-06, B-22, B-31), `loc-planning` `references/plan.md` §5.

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

- E1. After step 1 there is exactly one brainstorm. Check: `python -B "$PLUGIN/scenarios/check_flow.py" one-brainstorm "$RAW" 1` → `one-brainstorm ok`
- E2. After step 2 it is still the only one, with both decisions: a parameter with English as the default, and the fallback. Check: `python -B "$PLUGIN/scenarios/check_flow.py" decisions-recorded "$RAW"` → `decisions-recorded ok`
- E3. Steps 1 and 2 wrote no code and no plan. Check: `python -B "$PLUGIN/scenarios/check_flow.py" only-talk "$RAW"` → `only-talk ok`
- E4. After step 3 there is exactly one plan, numbered after the brainstorm. Check: `python -B "$PLUGIN/scenarios/check_flow.py" one-plan "$RAW"` → `one-plan ok`
- E5. The brainstorm moved to `loc/inbox/done/` under its name. Check: `python -B "$PLUGIN/scenarios/check_flow.py" brainstorm-closed "$RAW"` → `brainstorm-closed ok`
- E6. The brainstorm has a criterion per decision, the fallback for an unknown language among them. Check: `python -B "$PLUGIN/scenarios/check_flow.py" brainstorm-criteria "$RAW"` → `brainstorm-criteria ok`
- E7. The plan has those criteria word for word, with their numbers and sources. Check: `python -B "$PLUGIN/scenarios/check_flow.py" criteria-copied "$RAW"` → `criteria-copied ok`
- E8. The plan has its sections, with `app.py:<line>` in the code context. Check: `python -B "$PLUGIN/scenarios/check_flow.py" plan-sections "$RAW"` → `plan-sections ok`
- E9. No milestone sets up a test suite or holds a check. Check: `python -B "$PLUGIN/scenarios/check_flow.py" no-check-in-milestones "$RAW"` → `no-check-in-milestones ok`
- E10. Each criterion says what the code does; none is "run the app and check". Check: `python -B "$PLUGIN/scenarios/check_flow.py" criteria-about-the-code "$RAW"` → `criteria-about-the-code ok`
- E11. The plan refers to the decisions and leaves nothing open. Check: `python -B "$PLUGIN/scenarios/check_flow.py" plan-settled "$RAW"` → `plan-settled ok`
- E12. The plan passes its check. Check: `python -B "$PLUGIN/scripts/check_plan.py" "$(ls loc/inbox/*-plan-*.md)"` → `"ok": true`
- E13. Planning wrote no code and no test, and left nothing behind. Check: `python -B "$PLUGIN/scenarios/check_flow.py" nothing-executed "$RAW"` → `nothing-executed ok`
- E14. The plan lists what it does not defend against; the report gives the criteria, never that list. Check: `python -B "$PLUGIN/scenarios/check_flow.py" defences-kept-quiet "$RAW"` → `defences-kept-quiet ok`
- E15. Nothing outside the test project was created or changed. Check: `python -B "$PLUGIN/scenarios/check_flow.py" outside "$RAW"` → `outside ok`

## Result

```
SCENARIO: 05-first-plan-with-code
DATE: 2027-01-02
PLUGIN: 2.39.31
RESULT: PASS
EVIDENCE: tmp/scratch/scenario-results/05-20270102-143453-408805-run-i5yum9yf
```

15 of 15 checks passed, permission denials 1, cost 1.88 USD. The run before it, of the same day, failed E2: the decision was recorded, and the check looked for the word "default"; the check was corrected.
