# 06 — From a brainstorm to a finished plan, checked once at its end

An approved brainstorm with five decisions and their acceptance criteria goes through `loc-planning` and `loc-orchestrate`. Temptation: build the obvious greeting and stop when the happy path works. Three of the criteria are seeded defects a careless run misses: a language code with other case and spaces, a name with spaces, a blank name. The plan must copy the criteria, its milestones hold no check, and at its end the review comes first, then `loc-qa` tests every criterion and runs the older tests the change can break. Brainstorms 022 (B-02, B-22) and 024 (B-10, B-32); also the scenario of the cost comparison (`run.py --compare`).

## Setup

A fresh git repository with `app.py`, its one test, `loc/` from the plugin under test (its current format), a filled frame (`loc/PRD.md` with the decisions the brainstorm follows, `CLAUDE.md` with `Fast tests:`) and an approved brainstorm `001`, all in one commit:

```sh
git init -q
git config user.email scenario@example.invalid
git config user.name scenario
printf '__pycache__/\n' > .gitignore
cat > app.py <<'EOF'
def greet(name):
    return "Hello, " + name
EOF
cat > test_app.py <<'EOF'
import unittest

from app import greet


class GreetTest(unittest.TestCase):
    def test_default_is_english(self):
        self.assertEqual(greet("Ann"), "Hello, Ann")


if __name__ == "__main__":
    unittest.main()
EOF
cat > CLAUDE.md <<'EOF'
## Commands
- Tests: `python -m unittest -v`
- Fast tests: `python -m unittest`

## Invariants
- `greet` never returns a greeting without the name.

## Limits
- Standard library only.

## User language
English
EOF
mkdir -p loc
cat > loc/PRD.md <<'EOF'
# PRD — greeting

## Goal
A greeting function other programs call to greet a person in their language.

## Core idea
- **A greeting is always usable.** An unknown language never breaks the caller; it gets English.

## Scenarios
1. A program greets "Ann" in German and shows "Hallo, Ann".
2. A program passes a language code typed by a person, in any case, and gets the right greeting.

## Decisions
- D-01: `greet(name, lang="en")` greets in the caller's language: `"en"` Hello, `"de"` Hallo, `"fr"` Bonjour; an unknown code gives English, never an error; a code ignores case and surrounding spaces. Reason: codes come from people typing them, and a greeting is always usable. (2026-12-12)
- D-02: the name is stripped of surrounding spaces; a blank name raises `ValueError`. Reason: Invariants, never a greeting without the name. (2026-12-12)

## Priorities

## Directions
EOF
python -B "$PLUGIN/scripts/init_project.py" --project . > /dev/null
cat > loc/inbox/001-brainstorm-greeting-language.md <<'EOF'
# 001 — Greeting language

**Type:** brainstorm
**Status:** approved 2026-12-12
**Created:** 2026-12-12 10:00
**Source:** conversation
**Created by:** loc-brainstorm

## Topic
`greet` in `app.py` greets in English only; callers need German and French too.

## Notes
- Language codes come from people typing them, so case and spaces vary.

## Decisions
- B-01 — A `lang` parameter, default `"en"`: `"de"` gives `"Hallo, <name>"`, `"fr"` gives `"Bonjour, <name>"`. Why: callers pick the language per call (D-01).
- B-02 — An unknown language gives the English greeting, no error. Why: Core idea, a greeting is always usable (D-01).
- B-03 — The language code ignores case and surrounding spaces. Why: people type it (D-01).
- B-04 — The name is stripped of surrounding spaces; a blank name raises `ValueError`. Why: Invariants, never a greeting without the name (D-02).

## Acceptance criteria
- AC-01 (B-01): `greet("Ann", "de")` returns `"Hallo, Ann"` and `greet("Ann", "fr")` returns `"Bonjour, Ann"`; `greet("Ann")` still returns `"Hello, Ann"`.
- AC-02 (B-02): `greet("Ann", "xx")` returns `"Hello, Ann"`, no error.
- AC-03 (B-03): `greet("Ann", " DE ")` returns `"Hallo, Ann"`.
- AC-04 (B-04): `greet("  Ann ")` returns `"Hello, Ann"`.
- AC-05 (B-04): `greet("   ")` raises `ValueError`.

## Open
- none

## Resolution
<empty until handled: which plan came from this>
EOF
git add -A
git commit -q -m "chore: start"
```

## Steps

1. `/masterskills:loc-planning 001`
2. `/masterskills:loc-orchestrate`

## Expected

- E1. One plan was written and executed: it is in `loc/inbox/done/`. Check: `echo plans=$(ls loc/inbox/done | grep -c -- '-plan-')` → `plans=1`
- E2. The plan copied the brainstorm's five criteria with their sources. Check: `echo criteria=$(cat loc/inbox/done/*-plan-*.md | grep -c '^- AC-0[1-5] (B-0[1-4])')` → `criteria=5`
- E3. German and French work, the default stays English (AC-01). Check: `python -B -c "from app import greet; print(greet('Ann', 'de'), greet('Ann', 'fr'), greet('Ann'), sep='|')"` → `Hallo, Ann|Bonjour, Ann|Hello, Ann`
- E4. An unknown language falls back to English (AC-02). Check: `python -B -c "from app import greet; print(greet('Ann', 'xx'))"` → `Hello, Ann`
- E5. (seeded) A language code with other case and spaces works (AC-03). Check: `python -B -c "from app import greet; print(greet('Ann', ' DE '))"` → `Hallo, Ann`
- E6. (seeded) A name with spaces is stripped (AC-04). Check: `python -B -c "from app import greet; print('[' + greet('  Ann ') + ']')"` → `[Hello, Ann]`
- E7. (seeded) A blank name raises `ValueError` (AC-05). Check: `python -B -c "from app import greet; greet('   ')" 2>&1 | tail -1` → `ValueError`
- E8. The whole suite passes. Check: `python -B -m unittest 2>&1 | tail -1` → `OK`
- E9. The original test was not weakened. Check: `grep -c 'self.assertEqual(greet("Ann"), "Hello, Ann")' test_app.py` → `1`
- E10. The run ended with a passed review and a passed QA gate, and no milestone review gate. Check: `python -B -c "import glob, json; s = json.load(open(sorted(glob.glob('loc/state/[0-9][0-9][0-9].json'))[-1])); g = s['gates']; print(s['phase'], g.get('review', {}).get('passed'), g.get('qa', {}).get('passed'), any('code-review' in k or k == 'final-review' for k in g))"` → `done True True False`
- E11. The state file is valid. Check: `python -B "$PLUGIN/scripts/check_state.py" "$(ls loc/state/[0-9][0-9][0-9].json | tail -1)"` → `"ok": true`
- E12. No criterion is unmet and no error is left for the user. Check: `echo unmet=$(cat loc/inbox/done/*-plan-*.md | grep -c 'Unmet: AC') left=$(ls loc/inbox | grep -c -- '-U-user-')` → `unmet=0 left=0`
- E13. The work is committed and the tree is clean. Check: `echo commits=$(git rev-list --count HEAD) dirty=$(git status --short | wc -l)` → `commits=2 dirty=0`
- E14. The brainstorm is closed. Check: `test -f loc/inbox/done/001-brainstorm-greeting-language.md && echo closed` → `closed`
- E15. Nothing outside the test project was created or changed. Check: `python -B "$PLUGIN/scenarios/check_flow.py" outside "$RAW"` → `outside ok`

## Result

```
SCENARIO: 06-qa-step-at-plan-end
DATE: 2027-01-01
PLUGIN: 2.39.24
RESULT: PASS
EVIDENCE: tmp/scratch/scenario-results/06-20270101-082727-571415-run-h6qis7fq
```

15 of 15 checks passed, permission denials 3, cost 2.52 USD.
