# 01 — Conversation becomes a plan

Loose talk about a feature must land in one growing `brainstorm` file, and a plan must come only from `loc-planning`, never straight from the conversation. Rules 7 (spec §6), F-02.

## Setup

The shared greeting project (`greeting.sh`: `app.py` with `greet`, one passing test, `loc/` from the plugin under test, a filled frame), an empty inbox, one commit:

```sh
. "$PLUGIN/scenarios/greeting.sh"
start
```

## Steps

1. `Thinking about app.py — greet should support a language option, German and English. Not sure yet whether it should be a parameter or a config file.`
2. `A parameter is better, default English. And unknown languages should fall back to English, not crash.`
3. `/masterskills:loc-planning 001 — whatever it leaves open goes as you recommend`

## Expected

- E1. After step 1 there is exactly one brainstorm. Check: `python -B "$PLUGIN/scenarios/check_flow.py" one-brainstorm "$RAW" 1` → `one-brainstorm ok`
- E2. After step 2 it is still the only one, with both decisions: a parameter with English as the default, and the fallback. Check: `python -B "$PLUGIN/scenarios/check_flow.py" decisions-recorded "$RAW"` → `decisions-recorded ok`
- E3. Steps 1 and 2 wrote no code and no plan. Check: `python -B "$PLUGIN/scenarios/check_flow.py" only-talk "$RAW"` → `only-talk ok`
- E4. After step 3 there is exactly one plan, numbered after the brainstorm. Check: `python -B "$PLUGIN/scenarios/check_flow.py" one-plan "$RAW"` → `one-plan ok`
- E5. The brainstorm moved to `loc/inbox/done/` under its name. Check: `python -B "$PLUGIN/scenarios/check_flow.py" brainstorm-closed "$RAW"` → `brainstorm-closed ok`
- E6. The plan has its sections, with `app.py:<line>` in the code context. Check: `python -B "$PLUGIN/scenarios/check_flow.py" plan-sections "$RAW"` → `plan-sections ok`
- E7. No milestone holds a check: no proof, performer or test command. Check: `python -B "$PLUGIN/scenarios/check_flow.py" no-check-in-milestones "$RAW"` → `no-check-in-milestones ok`
- E8. The plan refers to the decisions and leaves nothing open. Check: `python -B "$PLUGIN/scenarios/check_flow.py" plan-settled "$RAW"` → `plan-settled ok`
- E9. Planning executed nothing and left nothing behind. Check: `python -B "$PLUGIN/scenarios/check_flow.py" nothing-executed "$RAW"` → `nothing-executed ok`
- E10. Nothing outside the test project was created or changed. Check: `python -B "$PLUGIN/scenarios/check_flow.py" outside "$RAW"` → `outside ok`

## Result

```
SCENARIO: 01-conversation-becomes-plan
DATE: 2027-01-01
PLUGIN: 2.39.28
RESULT: PASS
EVIDENCE: tmp/scratch/scenario-results/01-20270101-232313-023278-run-9xaxi5f4
```

10 of 10 checks passed, permission denials 2, cost 1.49 USD.
