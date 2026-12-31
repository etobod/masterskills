"""Tests for scripts/memory_index.py: the generated index of loc/MEMORY.md."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Scratch projects stay inside the repository (nothing is written outside it), in an ignored directory.
SCRATCH = ROOT / "tmp" / "scratch" / "tests"

JOURNAL = """# Dziennik

<!-- index:start -->
<!-- index:end -->

<!-- Entry format:
## 2026-01-15 14:30 — [Plan] Eksport do CSV
Up to 3 sentences. Details: loc/inbox/done/007-plan-csv-export.md
-->

## 2026-09-30 10:00 — [Plan] Najnowszy
Tekst. Details: loc/inbox/done/003-plan-c.md

## 2026-09-29 10:00 — [Plan] Checker komentarzy
Checker odrzuca każde <!-- poza znacznikami. Details: loc/inbox/done/002-plan-b.md

## 2026-09-28 10:00 — [Poprawka] Najstarszy
Tekst. Details: loc/inbox/done/001-plan-a.md
"""


class IndexCase(unittest.TestCase):
    def run_index(self, *args: str) -> dict:
        result = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "memory_index.py"),
                                 "--file", str(self.path), *args],
                                capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def setUp(self):
        SCRATCH.mkdir(parents=True, exist_ok=True)
        project = Path(tempfile.mkdtemp(dir=SCRATCH))
        self.addCleanup(shutil.rmtree, project, True)
        self.path = project / "MEMORY.md"
        self.path.write_text(JOURNAL, encoding="utf-8")

    def rows(self) -> list:
        lines = self.path.read_text(encoding="utf-8").split("\n")
        return lines, [line for line in lines if line.startswith("| 20")]


class MemoryIndexTest(IndexCase):
    def test_comment_marker_inside_an_entry_does_not_hide_older_entries(self):
        out = self.run_index()
        self.assertEqual(out["entries"], 3)
        lines, rows = self.rows()
        self.assertEqual([row.split(" | ")[2] for row in rows], ["Najnowszy", "Checker komentarzy", "Najstarszy"])
        for row in rows:
            number = int(row.rstrip(" |").rsplit("| ", 1)[1])
            self.assertTrue(lines[number - 1].startswith("## 20"), row)
        self.assertFalse(any("Eksport do CSV" in row for row in rows))

    def test_second_run_changes_nothing(self):
        self.run_index()
        self.assertFalse(self.run_index()["changed"])

    def test_added_entry_of_type_planning(self):
        out = self.run_index("--type", "Planning", "--title", "Plan eksportu",
                             "--text", "Zaplanowano eksport. Details: loc/inbox/004-plan-d.md")
        self.assertEqual(out["entries"], 4)
        self.assertIn("[Planning] Plan eksportu", out["added"])


class EntryContractTest(IndexCase):
    """B-19: a new entry is checked before anything is written; `loc/PRD.md` is never touched."""

    GOOD = "Added the CSV export. It writes UTF-8. Details: src/app.py"

    def setUp(self):
        super().setUp()
        self.prd = self.path.parent / "loc" / "PRD.md"
        self.prd.parent.mkdir()
        self.prd.write_bytes(b"# PRD\r\n\r\n## Goal\r\nKeep notes.\n")
        self.before_prd = self.prd.read_bytes()

    def tearDown(self):
        self.assertEqual(self.prd.read_bytes(), self.before_prd)

    def refused(self, *args: str) -> str:
        before = self.path.read_bytes()
        out = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "memory_index.py"), "--file", str(self.path), *args],
                             capture_output=True, text=True, encoding="utf-8", cwd=self.path.parent)
        self.assertEqual(out.returncode, 2, out.stdout + out.stderr)
        self.assertEqual(self.path.read_bytes(), before)
        return out.stdout + out.stderr

    def add(self, text: str, title: str = "CSV export", kind: str = "Fix") -> dict:
        return self.run_index("--type", kind, "--title", title, "--text", text)

    def test_a_wrong_entry_is_refused_and_nothing_is_written(self):
        for reason, kind, title, text in (
                ("invalid choice", "Poprawka", "T", self.GOOD),
                ("title", "Fix", "  ", self.GOOD),
                ("sentence", "Fix", "T", "Details: src/app.py"),
                ("sentence", "Fix", "T", "Cost: 1.8M tokens: main 100%. Details: src/app.py"),
                ("4 sentences", "Fix", "T", "One. Two! Three? Four. Details: src/app.py"),
                ("4 sentences", "Fix", "T", "One.\n- Two\n- Three\n\nFour. Details: src/app.py"),
                ("Details:", "Fix", "T", "Added the export."),
                ("Details:", "Fix", "T", "Added it. Details: src/app.py Details: src/b.py"),
                ("Details:", "Fix", "T", "Added it. Details:  "),
                ("Details:", "Fix", "T", "Added it. Details: ."),
                ("Details:", "Fix", "T", "Added it. Details: src/app.py. It also writes UTF-8."),
                ("Details:", "Fix", "T", "Added it. Details: src/app.py\nMore text"),
                ("heading", "Fix", "T", "Added it.\n## 2026-01-01 10:00 — [Fix] Second\nX. Details: src/app.py")):
            with self.subTest(text=text, title=title, kind=kind):
                self.assertIn(reason, self.refused("--type", kind, "--title", title, "--text", text))

    def test_a_title_or_a_text_without_a_type_is_refused(self):
        self.refused("--title", "T", "--text", self.GOOD)

    def test_three_sentences_pass_whatever_the_dots_inside_them(self):
        for text in ("One. Two. Three. Details: src/app.py",
                     "Raised the limit to 1.5 s in src/app.py, e.g. for v2.3.1 of the API. Tests pass. Two are open. Details: loc/inbox/done/004-plan-x.md",
                     "One. Two. Three. Cost: 1.8M tokens: main 35%, rubber-duck 40%. Details: loc/inbox/done/004-plan-x.md",
                     "One. Two. Three. Cost: cost unknown. Details: loc/inbox/done/004-plan-x.md."):
            with self.subTest(text=text):
                self.add(text)

    def test_a_new_entry_leaves_the_old_ones_as_they_are(self):
        old = JOURNAL[JOURNAL.index("## 2026-09-30"):]
        added = self.add(self.GOOD)["added"]
        text = self.path.read_text(encoding="utf-8")
        self.assertTrue(text.endswith(old))
        lines, rows = self.rows()
        self.assertIn("| Fix | CSV export |", rows[0])
        self.assertEqual(lines[lines.index("## " + added) + 1], self.GOOD)
        self.assertEqual(len(rows), 4)
        self.assertFalse(self.run_index()["changed"])

    def test_the_default_keeps_the_newest_thousand(self):
        entries = "".join(f"## 20{25 - n // 336:02d}-{12 - n // 28 % 12:02d}-{28 - n % 28:02d} 10:00 — [Fix] Entry {n}\nX. Details: a.py\n\n"
                          for n in range(1001))
        self.path.write_text(JOURNAL[:JOURNAL.index("## 2026-09-30")] + entries, encoding="utf-8")
        out = self.add(self.GOOD)
        self.assertEqual((out["entries"], out["trimmed"]), (1000, 2))
        _, rows = self.rows()
        self.assertEqual(len(rows), 1000)
        self.assertIn("| Entry 998 |", rows[-1])
        self.assertEqual(self.run_index()["trimmed"], 0)


if __name__ == "__main__":
    unittest.main()
