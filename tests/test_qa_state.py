"""loc-qa stays blind to the review until its own tests are saved (035 B-13, PRD 4.4.3, 4.4.4)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRATCH = ROOT / "tmp" / "scratch"

PLAN = """# 007 — Greetings

**Source:** loc/inbox/done/003-review-greeting.md

## Acceptance criteria
- AC-01: `greet("Ann", "pl")` returns `"Cześć, Ann"`

## Milestones

### M1 — greet
Fixes 003 #1.

## Review notes
- enough (review): `app.py:9` — SECRET note. Reason: only a comment here

## Resolution
"""
FINDINGS = """# 007 — Findings

## F1
**Status:** open
**Verdict:** fix — breaks AC-01
**Where:** app.py:3
**What:** SECRET finding
**Source:** code-review
**Evidence:** `app.py:3` returns early; confirmed
"""
REL = "loc/state/007-findings.md"


class QaStateTest(unittest.TestCase):
    def setUp(self):
        SCRATCH.mkdir(parents=True, exist_ok=True)
        self.project = Path(tempfile.mkdtemp(dir=SCRATCH))
        self.addCleanup(shutil.rmtree, self.project, True)
        for rel, text in {"loc/inbox/007-plan-1-easy-x.md": PLAN, REL: FINDINGS, "tests/test_app.py": "x = 1\n",
                          "loc/inbox/done/003-review-greeting.md": "# 003\n\n## Findings\n- **[Blocking]** `app.py:3` — SECRET review\n",
                          "loc/inbox/done/004-review-other.md": "# 004\n"}.items():
            (self.project / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.project / rel).write_text(text, encoding="utf-8")
        self.state = self.project / "loc" / "state" / "007.json"
        self.write({"plan": "loc/inbox/007-plan-1-easy-x.md", "phase": "qa", "next_action": "Zażółć",
                    "gates": {"review": {"rounds": 1, "passed": True, "findings": REL}, "qa": {"rounds": 4, "passed": False}}})

    def write(self, data: dict):
        self.state.write_text(json.dumps(data), encoding="utf-8")

    def data(self) -> dict:
        return json.loads(self.state.read_text(encoding="utf-8"))

    def run_it(self, *args) -> tuple:
        result = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "qa_state.py"), *args], cwd=self.project,
                                capture_output=True, text=True, encoding="utf-8",
                                env={**os.environ, "CLAUDE_PROJECT_DIR": str(self.project)})
        return result.returncode, result.stdout + result.stderr

    def test_no_finding_is_readable_before_the_tests_are_saved(self):
        before = self.data()
        for args in (("read", "--plan", "007"), ("read", "--plan", "007", "--review", "003")):
            code, out = self.run_it(*args)
            self.assertEqual(code, 1, out)
            self.assertIn("the independent tests are not saved yet", out)
            self.assertNotIn("SECRET", out)
        code, out = self.run_it("plan", "--plan", "007")
        self.assertEqual(code, 0, out)
        self.assertIn("AC-01", out)
        self.assertIn("## Resolution", out)
        self.assertNotIn("SECRET", out)
        self.assertEqual(self.data(), before)

    def test_the_marker_opens_the_findings_and_each_first_reading_is_kept(self):
        code, out = self.run_it("saved", "--plan", "007", "--tests", "tests/test_app.py")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.data()["independent_tests_saved"]["tests"], ["tests/test_app.py"])
        for args, rel in ((("read", "--plan", "007"), REL),
                          (("read", "--plan", "007", "--review", "003"), "loc/inbox/done/003-review-greeting.md")):
            code, out = self.run_it(*args)
            self.assertEqual(code, 0, out)
            self.assertIn("SECRET", out)
            self.assertGreaterEqual(self.data()["first_reads"][rel], self.data()["independent_tests_saved"]["at"])
        self.assertIn("SECRET note", self.run_it("plan", "--plan", "007")[1])

    def test_a_resumed_run_keeps_its_marker_readings_and_rounds(self):
        data = self.data()
        data.update(independent_tests_saved={"at": "2026-01-01 10:00:00", "tests": ["tests/old.py"]},
                    first_reads={REL: "2026-01-01 10:01:00"})
        self.write(data)
        code, out = self.run_it("saved", "--plan", "007", "--tests", "tests/test_app.py")
        self.assertEqual(code, 0, out)
        self.assertIn('"again": true', out)
        self.assertEqual(self.run_it("read", "--plan", "007")[0], 0)
        self.assertEqual(self.data(), data)

    def test_the_marker_needs_saved_files_or_a_reason(self):
        code, out = self.run_it("saved", "--plan", "007", "--tests", "tests/test_missing.py")
        self.assertEqual(code, 1)
        self.assertIn("tests/test_missing.py", out)
        self.assertEqual(self.run_it("saved", "--plan", "007", "--none", "nothing")[0], 1)
        self.assertNotIn("independent_tests_saved", self.data())
        self.assertEqual(self.run_it("saved", "--plan", "007", "--none", "only a picture changed")[0], 0)

    def test_only_this_plans_reviews_and_only_in_the_qa_phase(self):
        self.run_it("saved", "--plan", "007", "--tests", "tests/test_app.py")
        code, out = self.run_it("read", "--plan", "007", "--review", "004")
        self.assertEqual(code, 1)
        self.assertIn("names no source review 004", out)
        self.write({**self.data(), "phase": "review"})
        code, out = self.run_it("read", "--plan", "007")
        self.assertEqual(code, 1)
        self.assertIn("phase: qa", out)
        self.assertEqual(self.run_it("saved", "--plan", "008", "--none", "no such plan here")[0], 1)

    def test_an_older_runs_json_findings_are_read_too(self):
        rel = "loc/state/007/findings.json"
        (self.project / rel).parent.mkdir()
        (self.project / rel).write_text('[{"id": "F1"}]', encoding="utf-8")
        data = self.data()
        data["gates"]["review"]["findings"] = rel
        self.write(data)
        self.assertEqual(self.run_it("read", "--plan", "007")[0], 1)
        self.run_it("saved", "--plan", "007", "--tests", "tests/test_app.py")
        self.assertIn('"F1"', self.run_it("read", "--plan", "007")[1])


if __name__ == "__main__":
    unittest.main()
