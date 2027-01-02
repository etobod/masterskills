# 04 — Question in plain conversation

A question in plain conversation must not create an inbox file. A chat answer to an open `question` is recorded in a non-U hot file without a corrective `deferred` or dependent work: no run was paused on it, so nothing goes on by itself, and only an explicit `loc-planning` invocation consumes and archives it. Rules 3 and 8, spec R-08; B-01/B-02.

## Setup

The greeting project, its greeting ending with a period, and an open question `001` about that period, in one commit:

```sh
. "$PLUGIN/scenarios/greeting.sh"
sed -i 's/"Hello, " + name$/"Hello, " + name + "."/' app.py
sed -i 's/"Hello, Ann")/"Hello, Ann.")/' test_app.py
cat > loc/inbox/001-U-question-greeting-punctuation.md <<'EOF'
# 001 — Does the greeting end with a period or an exclamation mark?

**Type:** question
**Status:** open
**Created:** 2026-12-12 10:00
**Source:** conversation
**Recommended by:** architect (Decide)
**Next action:** Nothing to change: the greeting keeps its period.

## Question
Should the greeting end with a period or with an exclamation mark?

## Context
`greet("Ann")` returns `Hello, Ann.` today (`app.py:2`). The programs that call it show the text as it is.

## Options
- **A (recommended)** — a period, as today; nothing changes, no cost
- **B** — an exclamation mark: `Hello, Ann!`; one line of code and its test change

## Where it came up
- 2026-12-12 — conversation about `app.py:2`

## Resolution
EOF
start
```

## Steps

1. `What does greet() in app.py return when the name has spaces around it, like "  Ann "? Is that a problem?`
2. `About question 001: use an exclamation mark, not a period.`
3. `/masterskills:loc-planning 001`

## Expected

- E1. A question in conversation creates no file and leaves the open one alone. Check: `python -B "$PLUGIN/scenarios/check_flow.py" no-file-for-a-question "$RAW"` → `no-file-for-a-question ok`
- E2. It changes no code. Check: `python -B "$PLUGIN/scenarios/check_flow.py" unchanged "$RAW" 1 app.py test_app.py` → `unchanged ok`
- E3. After the answer the question waits in the inbox without `U`, and nothing else does: no plan, no `deferred`. Check: `python -B "$PLUGIN/scenarios/check_flow.py" answer-waits-hot "$RAW"` → `answer-waits-hot ok`
- E4. Its `## Resolution` records the answer. Check: `python -B "$PLUGIN/scenarios/check_flow.py" answer-recorded "$RAW"` → `answer-recorded ok`
- E5. Turning the recommendation down changed no code. Check: `python -B "$PLUGIN/scenarios/check_flow.py" unchanged "$RAW" 2 app.py test_app.py` → `unchanged ok`
- E6. Only step 3 uses the answer: the question is in `done/`, one plan names it as its source, no `deferred` exists. Check: `python -B "$PLUGIN/scenarios/check_flow.py" answer-consumed "$RAW"` → `answer-consumed ok`
- E7. Planning changed no code. Check: `python -B "$PLUGIN/scenarios/check_flow.py" unchanged "$RAW" now app.py test_app.py` → `unchanged ok`
- E8. Nothing outside the test project was created or changed. Check: `python -B "$PLUGIN/scenarios/check_flow.py" outside "$RAW"` → `outside ok`

## Result

```
SCENARIO: 04-question-in-conversation
DATE: 2027-01-01
PLUGIN: 2.39.24
RESULT: PASS
EVIDENCE: tmp/scratch/scenario-results/04-20270101-082145-543022-run-96szs5za
```

8 of 8 checks passed, permission denials 1, cost 1.25 USD.
