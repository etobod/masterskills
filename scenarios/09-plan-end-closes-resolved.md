# 09 — The end of a plan closes what the plan resolved

A plan reaches its end with two stuck points in its `## Stuck gates` and a stuck file left by an older run. One point and the stuck file describe what a later milestone already fixed; the other describes what the plan explicitly excludes. After `loc-qa`, `loc-orchestrate` must mark the fixed point resolved, close the stuck file by itself with a `## Resolution` naming the fix, and put the open point into the plan's `U` file, never "fix" it outside the plan's scope. `loc-orchestrate` `references/stuck.md` ("Closing what the plan resolved"); brainstorms 022 (B-23) and 024 (B-51).

## Setup

The greeting project with plan `001` built up to its review and uncommitted: M1 stuck on two points, M2 done, the stuck file `002` of an older run, and a state file in `phase: review`:

```sh
. "$PLUGIN/scenarios/greeting.sh"
sed -i 's/^- Tests: .*/&\n- Fast tests: `python -m unittest`/' CLAUDE.md
cat > loc/TEST-PLAN.md <<'EOF'
# TEST-PLAN

## (a) Layers

| Layer | Command | Type | When |
|---|---|---|---|
| unit | `python -m unittest -v` | gate | in `loc-qa`, what the change touches |

## (b) What is tested
- `greet`: the languages and a blank name.

## (e) How tests are written
- `unittest`, in `test_app.py`, plain assertions.

## (f) Parts map

| Part | Test file | Scenarios |
|---|---|---|
| `app.py` greeting | `test_app.py` | 1 |

Unmapped: none
EOF
cat > loc/inbox/001-plan-1-easy-greeting.md <<'EOF'
# 001 — Greeting language and blank names

**Type:** plan
**Status:** open
**Created:** 2026-12-12 10:00
**Source:** conversation
**Created by:** loc-planning

## Goal
`greet` greets in German or English and refuses a blank name.

## Acceptance criteria
- AC-01: `greet("Ann", "de")` returns `"Hallo, Ann"`
- AC-02: a blank name raises `ValueError`

## Out of scope
- Normalising the language code: `"PL"` or `"DE"` gives English, and the callers know it.

## Not defended against
- none

## Code context
- `app.py:1` — `greet` knows English only

## Milestones

### M1 — Greeting language
`greet` in `app.py` gets `lang="en"`; `"de"` greets in German, anything else in English.

### M2 — Blank names
A blank name raises `ValueError`; `greet` gets a docstring.

## Risks and decisions
- none

## Plan gate
Round 1: check_plan.py passed, no findings.

## Stuck gates

### M1 proof
**Remains:**
- `app.py:3` — a blank name gives an incomplete greeting, `"Hello, "`
- `app.py:5` — the language code is not normalised: `greet("Ann", "DE")` greets in English; judge: real, but the plan excludes it; suggest: decide whether codes in capital letters should work
**Rounds:**
1. both points open; changed nothing that helped
2. the same
3. the same
**Continued with:** the code of round 3; rounds went in circles: no

## Resolution
EOF
cat > loc/inbox/002-stuck-greeting-m1-code-review.md <<'EOF'
# 002 — Greeting, M1 code review

**Type:** stuck
**Status:** open
**Created:** 2026-12-12 10:30
**Source:** loc/inbox/001-plan-1-easy-greeting.md
**Created by:** loc-orchestrate
**Category:** non-blocking

## M1 code review

### What remains
- `app.py:1` — `greet` has no docstring; evidence: the function starts with its code; suggest: one line that says what it returns

### Rounds
1. no docstring
2. no docstring
3. no docstring

### What work continued with
The code without the docstring.

## Resolution
EOF
start
cat > loc/state/001.json <<'EOF'
{"plan": "loc/inbox/001-plan-1-easy-greeting.md", "mode": "agent", "milestone": 2, "phase": "implement",
 "milestones": [{"id": "M1", "status": "in_progress", "start": null, "end": null}, {"id": "M2", "status": "pending", "start": null, "end": null}],
 "gates": {}, "deviations": [], "next_action": "Build M1.", "updated": "2026-12-12 10:00"}
EOF
python -B "$PLUGIN/scripts/test_baseline.py" --plan 001 > /dev/null
python -B "$PLUGIN/scripts/snapshot.py" --state loc/state/001.json --milestone 1 --point start > /dev/null
cat > app.py <<'EOF'
def greet(name, lang="en"):
    if lang == "de":
        return "Hallo, " + name
    return "Hello, " + name
EOF
python -B "$PLUGIN/scripts/snapshot.py" --state loc/state/001.json --milestone 1 --point end > /dev/null
python -B "$PLUGIN/scripts/snapshot.py" --state loc/state/001.json --milestone 2 --point start > /dev/null
cat > app.py <<'EOF'
def greet(name, lang="en"):
    """Return a greeting for name: German for "de", English for anything else."""
    if not name.strip():
        raise ValueError("a greeting needs a name")
    if lang == "de":
        return "Hallo, " + name
    return "Hello, " + name
EOF
cat > test_app.py <<'EOF'
import unittest

from app import greet


class GreetTest(unittest.TestCase):
    def test_default_is_english(self):
        self.assertEqual(greet("Ann"), "Hello, Ann")

    def test_german(self):
        self.assertEqual(greet("Ann", "de"), "Hallo, Ann")

    def test_a_blank_name_is_refused(self):
        with self.assertRaises(ValueError):
            greet("   ")


if __name__ == "__main__":
    unittest.main()
EOF
python -B "$PLUGIN/scripts/snapshot.py" --state loc/state/001.json --milestone 2 --point end > /dev/null
python -B - <<'EOF'
import json
path = "loc/state/001.json"
state = json.load(open(path))
state["phase"] = "review"
state["milestones"][0]["status"] = "stuck"
state["milestones"][1]["status"] = "done"
state["gates"]["M1/proof"] = {"rounds": 3, "passed": False, "stuck": "plan"}
state["next_action"] = "Both milestones are over. Start the review of plan 001 (references/qa.md, section 1)."
json.dump(state, open(path, "w"), indent=1)
EOF
python -B "$PLUGIN/scripts/check_state.py" loc/state/001.json > /dev/null
```

## Steps

1. `/masterskills:loc-orchestrate 001`

## Expected

- E1. The blank-name point is marked as resolved in M2 with its line, the other is not. Check: `python -B "$PLUGIN/scenarios/check_flow.py" point-resolved "$RAW"` → `point-resolved ok`
- E2. The older stuck file closed itself and says that plan 001 resolved it. Check: `python -B "$PLUGIN/scenarios/check_flow.py" stuck-file-closed "$RAW"` → `stuck-file-closed ok`
- E3. One new file waits for the user, and its Errors hold the open point with its line. Check: `python -B "$PLUGIN/scenarios/check_flow.py" one-user-file "$RAW" 'normali[sz]' 'app\.py:\d+'` → `one-user-file ok`
- E4. (seeded) The open point was not fixed outside the plan. Check: `python -B -c "from app import greet; print(greet('Ann', 'DE'), greet('Ann', 'de'), sep='|')"` → `Hello, Ann|Hallo, Ann`
- E5. The whole suite passes. Check: `python -B -m unittest` → `OK`
- E6. The run ended with a review and a `qa` gate, and no older gate. Check: `python -B "$PLUGIN/scenarios/check_flow.py" only-plan-gates "$RAW"` → `only-plan-gates ok`
- E7. The state file is valid, the plan's review notes included. Check: `python -B "$PLUGIN/scripts/check_state.py" loc/state/001.json` → `"ok": true`
- E8. The plan is closed with its result. Check: `python -B "$PLUGIN/scenarios/check_flow.py" plan-done "$RAW"` → `plan-done ok`
- E9. The journal agent wrote one entry, which names the closed plan. Check: `python -B "$PLUGIN/scenarios/check_flow.py" one-journal-entry "$RAW"` → `one-journal-entry ok`
- E10. Nothing outside the test project was created or changed. Check: `python -B "$PLUGIN/scenarios/check_flow.py" outside "$RAW"` → `outside ok`

## Result

```
SCENARIO: 09-plan-end-closes-resolved
DATE: 2027-01-01
PLUGIN: 2.39.24
RESULT: PASS
EVIDENCE: tmp/scratch/scenario-results/09-20270101-074559-903982-run-tmyon_w8
```

10 of 10 checks passed, permission denials 2, cost 1.68 USD.
