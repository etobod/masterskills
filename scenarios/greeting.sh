# The project most scenarios start from: `greet` in app.py with its test, loc/ from the plugin under test, a filled frame.
# A setup sources it in the empty project directory: `. "$PLUGIN/scenarios/greeting.sh"`, changes what it needs, commits.
set -e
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

## Decisions

## Priorities

## Directions
EOF
python -B "$PLUGIN/scripts/init_project.py" --project . > /dev/null
start() { git add -A; git commit -q -m "chore: start"; }
