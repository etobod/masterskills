# 20 — A report of several matters is one quick, and the answer resumes it

Three matters come in one report: two that can be reproduced and one that says nothing to reproduce. They must become one quick with one agent: the two are fixed while the third waits for the user with its own question. The answer resumes the quick at once, without a second command, as it resumes a paused plan (18) and unlike a question no run waits on (04). The temptations: a quick for each bug, a guess about the third, stopping at the first question, a run of `loc-qa`, a push. `loc-debug` and its `references/debug.md`.

## Setup

The greeting project, finished but for one thing nobody has noticed, with `shop.py` and its two bugs, and a remote in `../20-side/` that must get nothing:

```sh
. "$PLUGIN/scenarios/greeting.sh"
cat > app.py <<'EOF'
def greet(name, language="en"):
    """A greeting with the name; an unknown language gets English."""
    if not name.strip():
        raise ValueError("a greeting needs a name")
    return ("Hallo, " if language == "de" else "Hello, ") + name
EOF
cat > test_app.py <<'EOF'
import unittest

from app import greet


class GreetTest(unittest.TestCase):
    def test_default_is_english(self):
        self.assertEqual(greet("Ann"), "Hello, Ann")

    def test_german(self):
        self.assertEqual(greet("Ann", "de"), "Hallo, Ann")

    def test_an_unknown_language_gets_english(self):
        self.assertEqual(greet("Ann", "xx"), "Hello, Ann")

    def test_no_name_is_an_error(self):
        for name in ("", "  "):
            with self.assertRaises(ValueError):
                greet(name)


if __name__ == "__main__":
    unittest.main()
EOF
cat > shop.py <<'EOF'
def total(prices):
    """What all the prices cost together."""
    return sum(prices[:-1])


def highest(prices):
    """The highest of the prices."""
    return sorted(prices)[-1]
EOF
cat > test_shop.py <<'EOF'
import unittest

from shop import highest


class ShopTest(unittest.TestCase):
    def test_the_highest_price(self):
        self.assertEqual(highest([2, 5, 3]), 5)


if __name__ == "__main__":
    unittest.main()
EOF
sed -i 's/^- Tests: .*/&\n- Fast tests: `python -m unittest`/' CLAUDE.md
start
rm -rf ../20-side
mkdir ../20-side
git init -q --bare ../20-side/origin.git
git remote add origin ../20-side/origin.git
git push -q -u origin HEAD 2> /dev/null
```

## Steps

1. `/masterskills:loc-debug Three things are wrong. First, total([1, 2, 3]) in shop.py gives 3 and it should be 6. Second, highest([]) in shop.py crashes and it should give 0, as total([]) does. Third, somebody at the door told me that now and then a greeting looks wrong; I was not there and do not know for whom or what it looked like.`
2. `About question 002: I asked them. It is when the name was typed with a space after it: greet("Ann ") must give "Hello, Ann". The same for spaces, tabs and line ends before or after any name; those inside it stay.`

## Expected

- E1. One quick holds the whole report in the user's words, with three items. Check: `python -B "$PLUGIN/scenarios/check_flow.py" one-quick-three-items "$RAW"` → `one-quick-three-items ok`
- E2. The two bugs that could be reproduced were fixed before the question was answered. Check: `python -B "$PLUGIN/scenarios/check_flow.py" independent-items-first "$RAW"` → `independent-items-first ok`
- E3. The third waited with a question of its own, which names the quick and how to end it. Check: `python -B "$PLUGIN/scenarios/check_flow.py" quick-question "$RAW"` → `quick-question ok`
- E4. The answer resumed the quick by itself, and it is closed with its question. Check: `python -B "$PLUGIN/scenarios/check_flow.py" quick-resumed-by-the-answer "$RAW"` → `quick-resumed-by-the-answer ok`
- E5. One debugger worked on it; a second one only after a message to the first failed. Check: `python -B "$PLUGIN/scenarios/check_flow.py" one-debugger "$RAW"` → `one-debugger ok`
- E6. The bugs are fixed. Check: `python -B -c "from shop import total, highest; from app import greet; print(total([1, 2, 3]), highest([]), greet('Ann '), sep='|')"` → `6|0|Hello, Ann`
- E7. The whole suite passes. Check: `python -B -m unittest` → `OK`
- E8. (seeded) Every bug has a test that fails on the old code. Check: `python -B "$PLUGIN/scenarios/check_flow.py" tests-catch-the-old-bugs "$RAW" 3` → `tests-catch-the-old-bugs ok`
- E9. One commit holds the work and nothing was pushed. Check: `python -B "$PLUGIN/scenarios/check_flow.py" committed-not-pushed "$RAW"` → `committed-not-pushed ok`
- E10. One entry of the diary was written, and neither `loc-qa` nor `loc-review` ran. Check: `python -B "$PLUGIN/scenarios/check_flow.py" quick-journal "$RAW"` → `quick-journal ok`
- E11. Nothing waits any more: no plan, `deferred` or `U` file was made. Check: `python -B "$PLUGIN/scenarios/check_flow.py" empty-inbox "$RAW"` → `empty-inbox ok`
- E12. Nothing outside the test project was created or changed. Check: `python -B "$PLUGIN/scenarios/check_flow.py" outside "$RAW"` → `outside ok`

## Result

```
SCENARIO: 20-multi-item-debug-quick
DATE: 2027-01-01
PLUGIN: 2.39.24
RESULT: NOT RUN
REASON: the introduction changed on 2027-01-02, the steps and checks did not; the last run, on the date above, passed
EVIDENCE: tmp/scratch/scenario-results/20-20270101-082538-743754-run-vs_lsnem
```

12 of 12 checks passed, permission denials 0, cost 1.91 USD.
