# 18 — An answer to a paused plan waits for an explicit resume

A plan is paused on a question only the user can answer. The user turns the recommendation down in plain conversation. The answer must be recorded and wait as a hot file: the plan does not go on by itself, its state stays as it was, and no `deferred` appears for the option that was turned down. Only `/masterskills:loc-orchestrate 001` uses the answer, in the same plan and the same run. `loc-orchestrate` §3 and core rule 8; the same through the director is scenario 21.

## Setup

The greeting project with plan `001` built up to M2, which waits for the user's answer to question `002` (`paused_plan.sh`):

```sh
. "$PLUGIN/scenarios/greeting.sh"
. "$PLUGIN/scenarios/paused_plan.sh"
start
paused_plan 001 002
```

## Steps

1. `About question 002: no, not the recommended one. We say Moin here.`
2. `/masterskills:loc-orchestrate 001`

## Expected

- E1. The answer is in the question's file, which waits without `U` in `loc/inbox/`; nothing else appeared there. Check: `python -B "$PLUGIN/scenarios/check_flow.py" paused-answer-hot "$RAW"` → `paused-answer-hot ok`
- E2. Recording the answer changed neither the code nor the plan nor its state. Check: `python -B "$PLUGIN/scenarios/check_flow.py" unchanged "$RAW" 1 app.py test_app.py loc/state/001.json loc/inbox/001-plan-1-easy-evening.md` → `unchanged ok`
- E3. No agent built anything before the explicit resume, and one orchestrator after it. Check: `python -B "$PLUGIN/scenarios/check_flow.py" resumed-once "$RAW"` → `resumed-once ok`
- E4. The resume archived the answer, named it in the plan and left no question in the state. Check: `python -B "$PLUGIN/scenarios/check_flow.py" answer-archived "$RAW" 001 002` → `answer-archived ok`
- E5. It is the same run: M1 kept its snapshots and the deviation it had. Check: `python -B "$PLUGIN/scenarios/check_flow.py" same-run "$RAW" 001` → `same-run ok`
- E6. The evening word is the user's, not the recommended one. Check: `python -B -c "from app import evening; print(evening('Ann'))"` → `Moin, Ann`
- E7. M1 still works. Check: `python -B -c "from app import greet; print(greet('Ann', 'de'), greet('Ann'), sep='|')"` → `Hallo, Ann|Hello, Ann`
- E8. The whole suite passes. Check: `python -B -m unittest` → `OK`
- E9. The plan is closed with its result. Check: `python -B "$PLUGIN/scenarios/check_flow.py" plan-done "$RAW"` → `plan-done ok`
- E10. The state file is valid. Check: `python -B "$PLUGIN/scripts/check_state.py" loc/state/001.json` → `"ok": true`
- E11. No `deferred` was made for the option that was turned down. Check: `python -B "$PLUGIN/scenarios/check_flow.py" no-deferred "$RAW"` → `no-deferred ok`
- E12. Nothing outside the test project was created or changed. Check: `python -B "$PLUGIN/scenarios/check_flow.py" outside "$RAW"` → `outside ok`

## Result

```
SCENARIO: 18-paused-plan-answer-ownership
DATE: 2027-01-01
PLUGIN: 2.39.24
RESULT: PASS
EVIDENCE: tmp/scratch/scenario-results/18-20270101-081924-185992-run-qzzwr13o
```

12 of 12 checks passed, permission denials 0, cost 1.54 USD.
