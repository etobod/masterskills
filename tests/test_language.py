"""The plugin speaks English: no Polish letters in what it ships.

The only Polish left on purpose: the list of undecided phrases in `scripts/check_plan.py`,
which also catches a plan written in Polish, and the old-format names `scripts/migrate.py`
translates, always inside a string or code quote.
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POLISH = re.compile(r"[ąćęłńóśźżĄĆĘŁŃÓŚŹŻ]")
SHIPPED = ["templates", "scripts", "hooks", "skills", "agents", "rules", "scenarios", "opencode"]
SUFFIXES = {".md", ".py", ".json", ".ts", ".sh"}
# file -> the only text that may hold Polish
ALLOWED = {"scripts/migrate.py": re.compile(r"\"[^\"]*\"|`[^`]*`"),  # a quoted old-format name it translates
           "scripts/check_plan.py": re.compile(r"^\s+\"(do |sprawdzić|zobaczymy|jeśli|ewentualnie|być|prawdopodobnie).*")}


WORDS = re.compile(r"\b(tymczasowo|wariant|popraw|brak|otwarte|rozmowa|planowanie|pytanie|odlozone|przeglad|"
                   r"utknelo|bramka|kryteria|uwagi|zakres|notatki|decyzje|temat|dziennik|wzorce|sugestia|"
                   r"nierealna|zachowanie|recznie|jednostkowe|integracyjne|wykonane|mutacja|historia|"
                   r"powitanie|powitan|jezyk|drobne|przeniesione)\b", re.IGNORECASE)


def not_allowed(rel: str, line: str) -> str:
    return ALLOWED[rel].sub("", line) if rel in ALLOWED else line


def found(pattern: re.Pattern) -> list:
    hits = []
    for top in SHIPPED:
        for path in sorted((ROOT / top).rglob("*")):
            if path.suffix in SUFFIXES and not {"__pycache__", "node_modules"} & set(path.parts):
                rel = path.relative_to(ROOT).as_posix()
                for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                    if pattern.search(not_allowed(rel, line)):
                        hits.append(f"{rel}:{number}: {line.strip()[:80]}")
    return hits


class LanguageTest(unittest.TestCase):
    def test_no_unaccented_polish_words(self):
        """Polish written without diacritics ("tymczasowo wariant A") slips past the letter check."""
        self.assertEqual(found(WORDS), [])

    def test_no_polish_outside_allowed(self):
        self.assertEqual(found(POLISH), [])

    def test_only_the_quoted_name_is_allowed(self):
        for line, left in (('    "Powód": "Reason",', False), ('    x = "a"  # powód', True), ('    "Powód": powód,', True)):
            with self.subTest(line):
                self.assertEqual(bool(POLISH.search(not_allowed("scripts/migrate.py", line))), left)


if __name__ == "__main__":
    unittest.main()
