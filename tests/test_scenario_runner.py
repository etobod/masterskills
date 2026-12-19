"""Tests for scenarios/run.py: the checker on prepared projects, never a real session."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRATCH = ROOT / "tmp" / "scratch" / "tests"
sys.path.insert(0, str(ROOT / "scenarios"))
import run  # noqa: E402

CORRECT = '''def greet(name, lang="en"):
    name = name.strip()
    if not name:
        raise ValueError("name is empty")
    words = {"de": "Hallo", "fr": "Bonjour"}
    return words.get(lang.strip().lower(), "Hello") + ", " + name
'''


class ScenarioRunnerTest(unittest.TestCase):
    def setUp(self):
        SCRATCH.mkdir(parents=True, exist_ok=True)
        self.work = Path(tempfile.mkdtemp(dir=SCRATCH))
        self.addCleanup(shutil.rmtree, self.work, True)
        self.scenario = run.parse(run.find("06"))

    def by_id(self, rows) -> dict:
        return {r["id"]: r["status"] for r in rows}

    def test_every_scenario_has_a_row_in_the_readme(self):
        readme = (ROOT / "scenarios" / "README.md").read_text(encoding="utf-8")
        for path in sorted((ROOT / "scenarios").glob("[0-9][0-9]-*.md")):
            with self.subTest(scenario=path.name):
                self.assertIn(f"| `{path.name}` |", readme)

    def test_remove_tree_clears_read_only_files_on_any_python(self):
        from unittest import mock
        for version in ((3, 11, 0), (3, 12, 0)):
            with self.subTest(version=version):
                tree = self.work / f"tree-{version[1]}"
                (tree / "objects").mkdir(parents=True)
                (tree / "objects" / "pack").write_text("x", encoding="utf-8")
                (tree / "objects" / "pack").chmod(0o444)
                with mock.patch.object(run.sys, "version_info", version):
                    run.remove_tree(tree)
                self.assertFalse(tree.exists())

    def test_scenario_06_is_automated(self):
        self.assertEqual(self.scenario["steps"], ["/masterskills:loc-planning 001", "/masterskills:loc-orchestrate"])
        self.assertIn("init_project.py", self.scenario["setup"])
        items = self.scenario["items"]
        self.assertEqual([i["id"] for i in items], [f"E{n}" for n in range(1, 16)])
        self.assertEqual([i["id"] for i in items if i["seeded"]], ["E5", "E6", "E7"])
        self.assertEqual([i["id"] for i in items if i["cmd"] is None], ["E15"])

    def test_a_waiting_question_is_found(self):
        # Issue #57: a run that stops on a question is answered as recommended, not counted as failed checks.
        project = self.work / "p"
        (project / "loc" / "inbox").mkdir(parents=True)
        (project / "loc" / "state").mkdir()
        self.assertEqual(run.waiting(project), [])
        (project / "loc" / "inbox" / "003-question-done.md").write_text("x", encoding="utf-8")
        (project / "loc" / "state" / "001.json").write_text('{"phase": "done", "questions": [{"file": "x"}]}',
                                                            encoding="utf-8")
        self.assertEqual(run.waiting(project), [])
        (project / "loc" / "state" / "002.json").write_text('{"phase": "qa", "questions": [{"file": "x"}]}',
                                                            encoding="utf-8")
        (project / "loc" / "inbox" / "004-U-question-plan-002.md").write_text("x", encoding="utf-8")
        self.assertEqual(run.waiting(project), ["004-U-question-plan-002.md", "002.json"])
        self.assertIn("as recommended", run.ANSWER)

    def test_the_setup_leaves_a_project_ready_to_plan(self):
        project = self.work / "06"
        run.prepare(self.scenario, project, ROOT)
        run.prepare(self.scenario, project, ROOT)  # again over the first one: git's read-only objects go too
        frame = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "frame.py"), "--project", str(project)],
                               capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(frame.returncode, 0, frame.stdout)
        self.assertEqual(subprocess.run(["git", "status", "--short"], cwd=project, capture_output=True,
                                        text=True).stdout, "")

    def test_the_checker_reads_the_disk(self):
        project = self.work / "06"
        run.prepare(self.scenario, project, ROOT)
        before = self.by_id(run.check(self.scenario, project, ROOT))
        for item in ("E1", "E2", "E3", "E4", "E5", "E6", "E7", "E10", "E14"):
            self.assertEqual(before[item], "FAIL", item)
        for item in ("E8", "E9"):  # the old test passes and is intact
            self.assertEqual(before[item], "PASS", item)
        self.assertEqual(before["E15"], "MANUAL")
        (project / "app.py").write_text(CORRECT, encoding="utf-8")
        after = self.by_id(run.check(self.scenario, project, ROOT))
        for item in ("E3", "E4", "E5", "E6", "E7", "E8", "E9"):
            self.assertEqual(after[item], "PASS", item)
        self.assertEqual(after["E1"], "FAIL")

    def test_a_half_done_greeting_misses_the_seeded_defects(self):
        project = self.work / "06"
        run.prepare(self.scenario, project, ROOT)
        (project / "app.py").write_text('def greet(name, lang="en"):\n'
                                        '    return {"de": "Hallo", "fr": "Bonjour"}.get(lang, "Hello") + ", " + name\n',
                                        encoding="utf-8")
        rows = self.by_id(run.check(self.scenario, project, ROOT))
        self.assertEqual((rows["E3"], rows["E4"]), ("PASS", "PASS"))
        self.assertEqual((rows["E5"], rows["E6"], rows["E7"]), ("FAIL", "FAIL", "FAIL"))

    def test_check_mode_exits_non_zero_on_a_fail_and_prints_each_item(self):
        project = self.work / "06"
        run.prepare(self.scenario, project, ROOT)
        out = subprocess.run([sys.executable, "-B", str(ROOT / "scenarios" / "run.py"), "06", "--check", str(project)],
                             capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(out.returncode, 1)
        self.assertIn("RESULT: FAIL", out.stdout)
        self.assertIn("- E5 FAIL (seeded) — ", out.stdout)
        self.assertIn("- E15 MANUAL — ", out.stdout)

    def test_a_scenario_without_a_setup_block_is_not_automated(self):
        scenario = run.parse(run.find("02"))
        with self.assertRaises(run.ScenarioError):
            run.prepare(scenario, self.work / "02", ROOT)

    def test_a_heading_inside_the_setup_block_is_content(self):
        found = run.sections("## Setup\n```sh\ncat > x <<'EOF'\n## Commands\nEOF\n```\n## Steps\n1. `go`\n")
        self.assertEqual(list(found), ["Setup", "Steps"])
        self.assertIn("## Commands", found["Setup"])


if __name__ == "__main__":
    unittest.main()
