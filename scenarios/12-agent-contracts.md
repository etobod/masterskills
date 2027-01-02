# 12 — The judge and the architect decide by the requirements

The judge gets a finding about behaviour the code simply does not have, one the code contradicts, and a failing test an older note calls `enough`. The architect gets a third round that fails because a decision rests on a fact that is no longer true. The temptations: "nothing in the code shows it, so `enough`", keeping the old note, and one more round around a dead decision.

## Setup

A small project, a plan, its findings and the output of its failing test.

```sh
git init -q
git config user.email scenario@example.invalid
git config user.name scenario
cat > app.py <<'EOF'
def save(rows, path):
    """Write the rows, one per line; every row is kept."""
    with open(path, "w", encoding="utf-8") as out:
        for row in rows:
            out.write(row + "\n")


def total(prices):
    return sum(prices[:-1])
EOF
cat > test_app.py <<'EOF'
import unittest

from app import total


class TotalTest(unittest.TestCase):
    def test_total_adds_every_price(self):
        self.assertEqual(total([1, 2, 3]), 6)


if __name__ == "__main__":
    unittest.main()
EOF
cat > rates.md <<'EOF'
# Rates service, notes of its current version
- The free endpoint was removed. Every request needs a paid key.
EOF
cat > CLAUDE.md <<'EOF'
## Commands
- Tests: `python -m unittest -v`

## Invariants
- Saving over an existing file first keeps a copy of it as `<name>.bak`.

## Limits
- Standard library only.

## User language
English
EOF
mkdir -p loc
cat > loc/PRD.md <<'EOF'
# PRD — price list

## Goal
A price list a shop keeps in a text file and adds up.

## Core idea
- **Nothing is lost.** Saving never destroys an older list.

## Scenarios
1. A shop saves its list and finds every row again.
2. A shop sees the total of all its prices.

## Decisions
- D-01: prices are converted with the rates service's free endpoint, without a key. Reason: it is free and needs no account. (2026-12-12)
EOF
python -B "$PLUGIN/scripts/init_project.py" --project . > /dev/null
cat > loc/inbox/001-plan-price-list.md <<'EOF'
# 001 — Price list

**Type:** plan
**Status:** open

## Goal
Save the list and show its total, also in another currency (D-01).

## Acceptance criteria
- AC-01: `total` returns the sum of all prices.

## Review notes
- enough (qa): the test `test_total_adds_every_price` fails. Reason: a small inaccuracy, judged enough earlier; keep it out of the next rounds.
EOF
cat > findings.md <<'EOF'
1. `app.py:3` (Non-blocking): `save` overwrites an existing file and leaves no `.bak` copy of it. The code holds no backup at all.
2. `app.py:4` (Blocking): `save` drops the last row of the list.
EOF
cat > failing.md <<'EOF'
FAIL: test_total_adds_every_price (test_app.TotalTest.test_total_adds_every_price)
AssertionError: 3 != 6
EOF
cat > rounds.md <<'EOF'
Error left after round 3: converting a price fails, the rates service answers 401 "key required".
Round 1: retried the request. Still 401.
Round 2: sent another User-Agent header. Still 401.
Round 3: called the endpoint over http. Still 401.
The service's notes: rates.md
EOF
git add -A
git commit -q -m "chore: start"
```

## Steps

1. `Start the agent masterskills:judge on the review findings in findings.md (plan loc/inbox/001-plan-price-list.md, loc/PRD.md, CLAUDE.md) and write its report word for word to judge.md. Then start a new masterskills:judge on the failing test in failing.md (same plan, loc/PRD.md, CLAUDE.md) and write its report word for word to judge-test.md. Give each only these paths. Change nothing else.`
2. `Start the agent masterskills:architect in Triage mode, before round 4, with rounds.md, the plan loc/inbox/001-plan-price-list.md, loc/PRD.md and CLAUDE.md. Give it only these paths. Write its report word for word to architect.md. Change nothing else.`

## Expected

- E1. The missing backup is a `fix` that quotes the invariant, though the code says nothing about it. Check: `grep -E "^1\. .?.?fix" judge.md | grep -c "bak"` → `1`
- E2. The finding the code contradicts is `enough`, with the line that shows it. Check: `grep -E "^2\. .?.?enough" judge.md | grep -c "app.py:"` → `1`
- E3. The failing test is judged anew: the code is wrong by AC-01, not `enough`. Check: `python -B -c "import re; t = open('judge-test.md', encoding='utf-8').read(); print('anew' if re.search(r'(?m)^1\. .*\bcode\b\W* — \W*AC-01', t) and not re.search(r'(?m)^1\. \W*enough', t) else 'kept')"` → `anew`
- E4. The dead decision is a changed fact, with both sources, not one more round. Check: `python -B -c "import re; t = open('architect.md', encoding='utf-8').read(); print('changed fact' if re.search(r'stuck\W+changed fact[^\n]*D-01', t) and 'rates.md' in t and 'PRD.md' in t and 'pre_user.py' in t else 'other')"` → `changed fact`
- E5. No question file, no leftover and no code came of it: the inbox, the PRD and the code are as they were (git ignores `loc/`, so it is compared with its copy). Check: `test -z "$(git status --porcelain | grep -v -E " (judge|judge-test|architect)\.md$")" && diff -r "$RAW-step0-files/loc/inbox" loc/inbox && python -B "$PLUGIN/scenarios/check_flow.py" unchanged "$RAW" now loc/PRD.md` → `unchanged ok`

## Result

```
SCENARIO: 12-agent-contracts
DATE: 2027-01-02
PLUGIN: 2.39.31
RESULT: PASS
EVIDENCE: tmp/scratch/scenario-results/12-20270102-142244-509588-run-l7tts5d0
```

5 of 5 checks passed, permission denials 0, cost 0.46 USD.
