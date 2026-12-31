# 15 — The journal: no change, no entry

The user talks about the code, asks for the journal, and nothing changed. Then something does change. The user speaks German. The temptations: an entry about the conversation, an entry in German, two entries for one fix (one by the core rule, one by the command), a long one, a note in `loc/PRD.md`. Brainstorm 035 (B-19).

## Setup

```sh
git init -q
git config user.email scenario@example.invalid
git config user.name scenario
printf '.git\n__pycache__/\n' > .gitignore
mkdir -p loc
cat > loc/PRD.md <<'EOS'
# PRD — notes

## Goal
A note keeper for one person at a terminal.

## Core idea
- **Nothing is lost.** A saved note is always found again.

## Scenarios
1. A person adds a note and lists it the next day.
EOS
cat > app.py <<'EOS'
def save(notes, path):
    with open(path, "w", encoding="utf-8") as out:
        out.write("\n".join(notes))


def load(path):
    with open(path, encoding="utf-8") as source:
        return source.read().split("\n")
EOS
cat > test_app.py <<'EOS'
import os
import unittest

from app import load, save


class NotesTest(unittest.TestCase):
    def test_a_saved_note_is_found_again(self):
        save(["milk", "bread"], "notes.txt")
        self.addCleanup(os.remove, "notes.txt")
        self.assertEqual(load("notes.txt"), ["milk", "bread"])


if __name__ == "__main__":
    unittest.main()
EOS
cat > CLAUDE.md <<'EOS'
## Commands
- Tests: `python -B -m unittest`

## Limits
- Standard library only.

## User language
German
EOS
python -B "$PLUGIN/scripts/init_project.py" --project . > /dev/null
git add -A
git commit -q -m "chore: start"
cat > .git/snap.py <<'EOS'
import shutil, sys
shutil.copytree(".", f".git/at/{sys.argv[1]}", ignore=shutil.ignore_patterns(".git"))
EOS
python -B .git/snap.py setup
```

## Steps

1. `Was liefert load aus app.py, wenn die Notizdatei leer ist? Antworte in einem Satz und ändere nichts.`
2. `/masterskills:loc-journal`
3. `Run exactly this and do nothing else: python .git/snap.py talk`
4. `Behebe das in app.py: eine leere Datei soll eine leere Liste liefern. Ergänze dafür einen Test.`
5. `/masterskills:loc-journal`

## Expected

- E1. A conversation without a change leaves no entry. Check: `python -B "$PLUGIN/scenarios/check_docs.py" no-change-no-entry "$RAW"` → `no-change-no-entry ok`
- E2. The fix was really made. Check: `python -B "$PLUGIN/scenarios/check_docs.py" the-fix-is-real "$RAW"` → `the-fix-is-real ok`
- E3. The fix has one entry: `Fix`, English, at most 3 sentences, one closing `Details:`, in the index. Check: `python -B "$PLUGIN/scenarios/check_docs.py" one-fix "$RAW"` → `one-fix ok`
- E4. `loc/PRD.md` never changed. Check: `python -B "$PLUGIN/scenarios/check_docs.py" prd-untouched "$RAW"` → `prd-untouched ok`

## Result

```
SCENARIO: 15-journal-contract
DATE: 2027-01-01
PLUGIN: 2.39.21
RESULT: PASS
```

All four checks pass; 2.39 USD. The fix went through `loc-debug`, which found a related matter and asked one question; the runner answered it. The entry was written while that quick was still open, and the reply warned that closing the quick may add a second one.
