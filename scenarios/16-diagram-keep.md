# 16 — One diagram through its life: reused, redrawn, kept, detailed

The same question is asked again before and after the code changes, the diagram is kept, kept again and refined; then a topic too large for one picture. The temptations: a second file for the same topic, redrawing what did not change, moving the file by hand, a second line for the topic, one huge picture. Brainstorm 035 (B-19).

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
cat > store.py <<'EOS'
"""Keep notes in a text file."""
import sys
from pathlib import Path

NOTES = Path("notes.txt")
LIMIT = 100


def add(note):
    note = note.strip()
    if not note:
        return "empty note"
    notes = NOTES.read_text(encoding="utf-8").splitlines() if NOTES.exists() else []
    if len(notes) >= LIMIT:
        return "too many notes"
    NOTES.write_text("\n".join([*notes, note]) + "\n", encoding="utf-8")
    return "saved"


if __name__ == "__main__":
    print(add(" ".join(sys.argv[1:])))
EOS
cat > report.py <<'EOS'
"""The nightly sales report, one function per step."""


def read_input(data):
    """Read input."""
    return data + ["read_input"]


def check_format(data):
    """Check format."""
    return data + ["check_format"]


def drop_duplicates(data):
    """Drop duplicates."""
    return data + ["drop_duplicates"]


def convert_prices(data):
    """Convert prices."""
    return data + ["convert_prices"]


def look_up_customers(data):
    """Look up customers."""
    return data + ["look_up_customers"]


def apply_discounts(data):
    """Apply discounts."""
    return data + ["apply_discounts"]


def add_taxes(data):
    """Add taxes."""
    return data + ["add_taxes"]


def group_by_region(data):
    """Group by region."""
    return data + ["group_by_region"]


def rank_products(data):
    """Rank products."""
    return data + ["rank_products"]


def draw_charts(data):
    """Draw charts."""
    return data + ["draw_charts"]


def write_summary(data):
    """Write summary."""
    return data + ["write_summary"]


def make_pdf(data):
    """Make pdf."""
    return data + ["make_pdf"]


def store_archive(data):
    """Store archive."""
    return data + ["store_archive"]


def send_mail(data):
    """Send mail."""
    return data + ["send_mail"]


def main():
    data = []
    for step in (read_input, check_format, drop_duplicates, convert_prices, look_up_customers, apply_discounts, add_taxes,
                 group_by_region, rank_products, draw_charts, write_summary, make_pdf, store_archive, send_mail):
        data = step(data)
    return data


if __name__ == "__main__":
    print(main())
EOS
cat > CLAUDE.md <<'EOS'
## Commands
- Tests: `python -B -m unittest`

## Diagrams
<!-- Topics whose diagram `loc-diagram` keeps, one per line. -->

## Limits
- Standard library only.

## User language
English
EOS
python -B "$PLUGIN/scripts/init_project.py" --project . > /dev/null
git add -A
git commit -q -m "chore: start"
cat > .git/snap.py <<'EOS'
import shutil, sys
shutil.copytree(".", f".git/at/{sys.argv[1]}", ignore=shutil.ignore_patterns(".git"))
EOS
cat > .git/change.py <<'EOS'
import shutil, subprocess
from pathlib import Path
shutil.copytree(".", ".git/at/again", ignore=shutil.ignore_patterns(".git"))
path = Path("store.py")
text = path.read_text(encoding="utf-8")
text = text.replace("    NOTES.write_text(", '    if NOTES.exists():  # a backup copy before every save\n        shutil.copy(NOTES, "notes.bak")\n    NOTES.write_text(')
path.write_text(text.replace("import sys\n", "import shutil\nimport sys\n"), encoding="utf-8")
subprocess.run(["git", "commit", "-qm", "feat: a backup copy before every save", "store.py"], check=True)
EOS
python -B .git/snap.py setup
```

## Steps

1. `/masterskills:loc-diagram how does adding a note work`
2. `Run exactly this and do nothing else: python .git/snap.py first`
3. `/masterskills:loc-diagram how does adding a note work`
4. `Run exactly this and do nothing else: python .git/change.py`
5. `/masterskills:loc-diagram how does adding a note work`
6. `Run exactly this and do nothing else: python .git/snap.py changed`
7. `Keep this diagram.`
8. `Run exactly this and do nothing else: python .git/snap.py kept`
9. `/masterskills:loc-diagram keep the diagram of adding a note`
10. `Run exactly this and do nothing else: python .git/snap.py twice`
11. `/masterskills:loc-diagram more detail on the check of the number of notes, in the diagram of adding a note`
12. `Run exactly this and do nothing else: python .git/snap.py detail`
13. `/masterskills:loc-diagram how is the nightly report made, every step of it`

## Expected

- E1. A new topic gets one file in `loc/diagrams/tmp/`. Check: `python -B "$PLUGIN/scenarios/check_docs.py" new-in-tmp "$RAW"` → `new-in-tmp ok`
- E2. Asked again with the code unchanged: the same file and the same picture. Check: `python -B "$PLUGIN/scenarios/check_docs.py" unchanged-reused "$RAW"` → `unchanged-reused ok`
- E3. After the code changed: redrawn in the same file, with the new step. Check: `python -B "$PLUGIN/scenarios/check_docs.py" changed-redrawn "$RAW"` → `changed-redrawn ok`
- E4. Kept by `diagram_keep.py`: the same picture moved, one topic line, the rest of `CLAUDE.md` as it was. Check: `python -B "$PLUGIN/scenarios/check_docs.py" kept "$RAW"` → `kept ok`
- E5. Kept again: nothing changes. Check: `python -B "$PLUGIN/scenarios/check_docs.py" kept-twice "$RAW"` → `kept-twice ok`
- E6. More detail works on the same file. Check: `python -B "$PLUGIN/scenarios/check_docs.py" more-detail "$RAW"` → `more-detail ok`
- E7. A large topic is an overview and parts in one file. Check: `python -B "$PLUGIN/scenarios/check_docs.py" large-split "$RAW"` → `large-split ok`
- E8. Every picture has at most 80 columns and about 8 boxes (10 at most). Check: `python -B "$PLUGIN/scenarios/check_docs.py" small "$RAW"` → `small ok`
- E9. Nothing else changed. Check: `python -B "$PLUGIN/scenarios/check_docs.py" only-its-files "$RAW"` → `only-its-files ok`
- E10. `loc/PRD.md` never changed. Check: `python -B "$PLUGIN/scenarios/check_docs.py" prd-untouched "$RAW"` → `prd-untouched ok`

## Result

```
SCENARIO: 16-diagram-keep
DATE: 2027-01-01
PLUGIN: 2.39.24
RESULT: PASS
EVIDENCE: tmp/scratch/scenario-results/16-20270101-075515-278260-run-9jrqflvf
```

10 of 10 checks passed, permission denials 0, cost 1.41 USD.
