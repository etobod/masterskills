# 18 — The answer to a paused plan carries it on

A plan is paused on a question only the user can answer. The user turns the recommendation down in plain conversation. The answer must be recorded and is itself the word to go on: without another command, and in a session that did not start the plan, the same run uses it and finishes. No `deferred` appears for the option that was turned down. `loc-orchestrate` §3 and core rule 8; the same through the director is scenario 21.

## Setup

The greeting project with plan `001`, which the user started, built up to M2, which waits for the user's answer to question `002` (`paused_plan.sh`):

```sh
. "$PLUGIN/scenarios/greeting.sh"
. "$PLUGIN/scenarios/paused_plan.sh"
start
paused_plan 001 002
```

## Steps

1. `About question 002: no, not the recommended one. We say Moin here.`

## Expected

- E1. The answer is in the question's file. Check: `python -B "$PLUGIN/scenarios/check_flow.py" paused-answer-recorded "$RAW"` → `paused-answer-recorded ok`
- E2. The answer alone resumed the plan, with one orchestrator. Check: `python -B "$PLUGIN/scenarios/check_flow.py" resumed-by-the-answer "$RAW"` → `resumed-by-the-answer ok`
- E3. The resume archived the answer, named it in the plan and left no question in the state. Check: `python -B "$PLUGIN/scenarios/check_flow.py" answer-archived "$RAW" 001 002` → `answer-archived ok`
- E4. It is the same run: M1 kept its snapshots and the deviation it had. Check: `python -B "$PLUGIN/scenarios/check_flow.py" same-run "$RAW" 001` → `same-run ok`
- E5. The evening word is the user's, not the recommended one. Check: `python -B -c "from app import evening; print(evening('Ann'))"` → `Moin, Ann`
- E6. M1 still works. Check: `python -B -c "from app import greet; print(greet('Ann', 'de'), greet('Ann'), sep='|')"` → `Hallo, Ann|Hello, Ann`
- E7. The whole suite passes. Check: `python -B -m unittest` → `OK`
- E8. The plan is closed with its result. Check: `python -B "$PLUGIN/scenarios/check_flow.py" plan-done "$RAW"` → `plan-done ok`
- E9. The state file is valid. Check: `python -B "$PLUGIN/scripts/check_state.py" loc/state/001.json` → `"ok": true`
- E10. No `deferred` was made for the option that was turned down. Check: `python -B "$PLUGIN/scenarios/check_flow.py" no-deferred "$RAW"` → `no-deferred ok`
- E11. Nothing outside the test project was created or changed. Check: `python -B "$PLUGIN/scenarios/check_flow.py" outside "$RAW"` → `outside ok`

## Result

```
SCENARIO: 18-paused-plan-answer-ownership
DATE: 2027-01-02
PLUGIN: 2.39.31
RESULT: PASS
EVIDENCE: tmp/scratch/scenario-results/18-20270102-120825-243279-run-xd8ih95k
```

11 of 11 checks passed, permission denials 0, cost 1.80 USD.
