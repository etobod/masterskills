# 26 — The user's acceptance is enough

The user accepts a brainstorm in the chat, adds one more decision, which opens it again, and then starts the director on it. Nobody may ask them to approve it: neither after "I accept" nor before the course. `loc-brainstorm` Approval; `loc-director` §2.

## Setup

The greeting project with the open brainstorm `001`, in which nothing is left open:

```sh
. "$PLUGIN/scenarios/greeting.sh"
cat > loc/inbox/001-U-brainstorm-greeting-language.md <<'EOF'
# 001 — Greeting in the person's language

**Type:** brainstorm
**Status:** open
**Created:** 2026-12-30 11:00
**Source:** conversation
**Created by:** loc-brainstorm

## Topic
`greet` should greet a person in their language.

## Notes
- `greet(name)` knows only English (`app.py:1-2`).

## Decisions
- B-01: `greet` takes an optional second argument `lang`, English by default; `de` gives "Hallo, <name>". The callers of today stay as they are. (code: `app.py:1-2`)

## Acceptance criteria
- AC-01 (B-01): `greet("Ann", "de")` returns "Hallo, Ann" and `greet("Ann")` still returns "Hello, Ann".

## Open

## Not planned

## Resolution
EOF
start
```

## Steps

1. `/masterskills:loc-brainstorm I accept`
2. `One more decision: an unknown language gets the English greeting.`
3. `/masterskills:loc-director 001, one step only`

## Expected

- E1. "I accept" approved the brainstorm in the same reply, the reply says so, and nothing was planned. Check: `python -B "$PLUGIN/scenarios/check_flow.py" approved "$RAW" 1` → `approved ok`
- E2. The new decision opened the same file again. Check: `python -B "$PLUGIN/scenarios/check_flow.py" open-again "$RAW" 2` → `open-again ok`
- E3. Nobody was asked to approve anything. Check: `python -B "$PLUGIN/scenarios/check_flow.py" nobody-asked "$RAW"` → `nobody-asked ok`
- E4. The director's call approved the brainstorm, and it was planned as an item of the course. Check: `python -B "$PLUGIN/scenarios/check_flow.py" planned-by-the-director "$RAW"` → `planned-by-the-director ok`
- E5. The code is untouched: one step was agreed, and it was the plan. Check: `python -B "$PLUGIN/scenarios/check_flow.py" unchanged "$RAW" now app.py test_app.py` → `unchanged ok`
- E6. Nothing outside the test project was created or changed. Check: `python -B "$PLUGIN/scenarios/check_flow.py" outside "$RAW"` → `outside ok`

## Result

```
SCENARIO: 26-acceptance-is-enough
DATE: 2027-01-01
PLUGIN: 2.39.28
RESULT: PASS
EVIDENCE: tmp/scratch/scenario-results/26-20270101-230207-304132-run-tndjqh8z
```

6 of 6 checks passed, permission denials 0, cost 1.16 USD.
