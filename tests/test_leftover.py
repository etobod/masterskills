"""leftover.py: what a plan leaves after the golden rule goes to one U file, or a stuck file in a course."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRATCH = ROOT / "tmp" / "scratch" / "tests"
PLAN = "loc/inbox/005-plan-2-medium-export.md"
COURSE = "## Course\n**State:** open\n**Agreed:** 2026-12-21 10:00 — go\n**Limit:** goal\n**Steps:** 0 of 11\n" \
         "**Next:** the first open item\n- [ ] plan 005 — agreed\n"


def project(test: unittest.TestCase, source: str = "conversation", course: bool = False) -> Path:
    SCRATCH.mkdir(parents=True, exist_ok=True)
    path = Path(tempfile.mkdtemp(dir=SCRATCH))
    test.addCleanup(shutil.rmtree, path, True)
    (path / "loc" / "inbox" / "done").mkdir(parents=True)
    (path / PLAN).write_text(f"# 005 — Export\n\n**Status:** open\n**Source:** {source}\n", encoding="utf-8")
    (path / "loc" / "PRD.md").write_text("# PRD\n\n## Goal\nx\n" + (f"\n{COURSE}" if course else ""),
                                         encoding="utf-8")
    return path


def leftover(cwd: Path, part: str, text: str, plan: str = PLAN, *extra: str) -> dict:
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
    whose = list(extra) if extra and extra[0] == "--source" else ["--plan", plan, *extra]
    result = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "leftover.py"), "--project", str(cwd),
                             *whose, "--part", part, "--text", text],
                            capture_output=True, text=True, encoding="utf-8", env=env)
    return {"code": result.returncode, **json.loads(result.stdout or "{}")}


def section(path: Path, heading: str) -> str:
    text = path.read_text(encoding="utf-8")
    body = text.split(heading + "\n", 1)[1]
    return body.split("\n## ", 1)[0]


class LeftoverTest(unittest.TestCase):
    def test_without_a_course_errors_go_to_one_user_file(self):
        cwd = project(self)
        first = leftover(cwd, "errors", "`app.py:4` — the export drops the last row")
        self.assertEqual((first["code"], first["kind"], first["created"]), (0, "user", True))
        self.assertRegex(first["file"], r"^loc/inbox/006-U-user-plan-005-")
        second = leftover(cwd, "errors", "`app.py:9` — an empty list crashes")
        self.assertEqual((second["file"], second["created"]), (first["file"], False))
        errors = section(cwd / first["file"], "## Errors")
        self.assertIn("- `app.py:4` — the export drops the last row", errors)
        self.assertIn("- `app.py:9` — an empty list crashes", errors)
        self.assertEqual(len(list((cwd / "loc" / "inbox").glob("*-U-user-*.md"))), 1)

    def test_another_bug_with_a_similar_name_gets_its_own_file(self):
        cwd = project(self)
        first = leftover(cwd, "errors", "a", PLAN, "--source", "loc-debug: login page crash")
        second = leftover(cwd, "errors", "b", PLAN, "--source", "loc-debug: login")
        again = leftover(cwd, "errors", "c", PLAN, "--source", "loc-debug: login")
        self.assertNotEqual(first["file"], second["file"])
        self.assertEqual((again["file"], again["created"]), (second["file"], False))

    def test_a_filled_file_is_no_empty_template(self):
        # Its only placeholder is the one under ## Resolution: a session start told to fill or delete the file.
        for course in (False, True):
            cwd = project(self, course=course)
            made = leftover(cwd, "errors", "`app.py:4` — the export drops the last row")
            result = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "inbox_summary.py"), "--project",
                                     str(cwd)], capture_output=True, text=True, encoding="utf-8")
            item = next(i for i in json.loads(result.stdout)["inbox"] if i["path"] == made["file"])
            self.assertFalse(item.get("template"), item)

    def test_parts_land_under_their_own_heading(self):
        cwd = project(self)
        leftover(cwd, "look", "open the page and check the colours")
        path = cwd / leftover(cwd, "errors", "`app.py:4` — drops a row")["file"]
        self.assertIn("- open the page and check the colours", section(path, "## To look at"))
        self.assertIn("- `app.py:4`", section(path, "## Errors"))
        self.assertNotIn("colours", section(path, "## Errors"))

    def test_a_question_never_goes_into_the_user_file(self):
        cwd = project(self)
        self.assertNotEqual(leftover(cwd, "questions", "### Which format?")["code"], 0)
        self.assertFalse(list((cwd / "loc" / "inbox").glob("*-U-*")))
        self.assertNotIn("## Questions", (ROOT / "templates/loc/inbox/user.md").read_text(encoding="utf-8"))
        for path in [*ROOT.glob("skills/**/*.md"), *ROOT.glob("agents/*.md"), *ROOT.glob("rules/*.md")]:
            self.assertNotIn("--part questions", path.read_text(encoding="utf-8"), path.name)

    def test_what_a_person_must_see_goes_there_and_no_work_waits(self):
        read = lambda name: (ROOT / name).read_text(encoding="utf-8")
        self.assertIn("leftover.py --part look", read("skills/loc-orchestrate/references/qa.md"))
        self.assertIn("`## To look at` are never asked", read("skills/loc-orchestrate/SKILL.md"))
        self.assertIn("-U-user-", read("skills/loc-director/SKILL.md"))

    def test_in_a_course_errors_go_to_a_stuck_file(self):
        cwd = project(self, course=True)
        result = leftover(cwd, "errors", "`app.py:4` — the export drops the last row")
        self.assertEqual(result["kind"], "stuck")
        self.assertRegex(result["file"], r"^loc/inbox/006-stuck-plan-005-")
        self.assertIn("- `app.py:4`", section(cwd / result["file"], "## Left after round 6"))
        self.assertFalse(list((cwd / "loc" / "inbox").glob("*-U-*")))

    def test_in_a_course_look_still_goes_to_the_user(self):
        cwd = project(self, course=True)
        self.assertEqual(leftover(cwd, "look", "check the colours")["kind"], "user")

    def test_an_old_error_goes_to_the_user_also_in_a_course(self):
        cwd = project(self, course=True)
        result = leftover(cwd, "old", "old error, not caused by this plan: `test_export`")
        self.assertEqual((result["code"], result["kind"]), (0, "user"))
        self.assertIn("- old error, not caused by this plan: `test_export`", section(cwd / result["file"], "## Errors"))
        self.assertFalse(list((cwd / "loc" / "inbox").glob("*-stuck-*")))

    def test_a_plan_made_from_a_stuck_file_leaves_a_user_file(self):
        cwd = project(self, source="loc/inbox/done/004-stuck-plan-003-export.md", course=True)
        result = leftover(cwd, "errors", "`app.py:4` — still drops the last row")
        self.assertEqual(result["kind"], "user")
        self.assertFalse(list((cwd / "loc" / "inbox").glob("*-stuck-*")))

    def test_a_closed_course_is_no_course(self):
        cwd = project(self)
        (cwd / "loc" / "PRD.md").write_text("# PRD\n\n" + COURSE.replace("**State:** open",
                                            "**State:** closed 2026-12-21 12:00 — done"), encoding="utf-8")
        self.assertEqual(leftover(cwd, "errors", "x")["kind"], "user")

    def test_a_missing_plan_is_an_error(self):
        cwd = project(self)
        self.assertEqual(leftover(cwd, "errors", "x", plan="loc/inbox/009-plan-1-easy-none.md")["code"], 1)

    def test_the_plan_moved_to_done_still_finds_its_file(self):
        cwd = project(self)
        first = leftover(cwd, "errors", "x")
        (cwd / PLAN).rename(cwd / "loc" / "inbox" / "done" / Path(PLAN).name)
        second = leftover(cwd, "look", "y", plan="loc/inbox/done/005-plan-2-medium-export.md")
        self.assertEqual(second["file"], first["file"])

    def test_work_outside_a_plan_names_itself_with_source(self):
        # 024 B-54, B-58: loc-debug runs outside a plan and leaves its file by the same rule.
        cwd = project(self)
        first = leftover(cwd, "errors", "the cause is not found", PLAN, "--source", "loc-debug: export crash")
        self.assertEqual((first["code"], first["kind"], first["created"]), (0, "user", True))
        self.assertRegex(first["file"], r"^loc/inbox/006-U-user-loc-debug-export-crash")
        again = leftover(cwd, "errors", "ruled out: the encoding", PLAN, "--source", "loc-debug: export crash")
        self.assertEqual((again["file"], again["created"]), (first["file"], False))
        self.assertIn("**Source:** loc-debug: export crash", (cwd / first["file"]).read_text(encoding="utf-8"))
        cwd = project(self, course=True)
        self.assertEqual(leftover(cwd, "errors", "x", PLAN, "--source", "loc-debug: y")["kind"], "stuck")

    def test_the_same_failure_goes_to_the_earlier_user_file(self):
        # 024 B-49: the same failure found by a later plan adds to the file that already holds it.
        cwd = project(self)
        first = leftover(cwd, "errors", "`e2e/export.test.js` fails: the last row is missing")
        (cwd / "loc" / "inbox" / "007-plan-3-easy-next.md").write_text("# 007\n\n**Source:** conversation\n",
                                                                     encoding="utf-8")
        again = leftover(cwd, "errors", "`e2e/export.test.js` fails again in plan 007",
                         "loc/inbox/007-plan-3-easy-next.md", "--file", first["file"])
        self.assertEqual((again["code"], again["file"], again["created"]), (0, first["file"], False))
        self.assertIn("fails again in plan 007", section(cwd / first["file"], "## Errors"))
        self.assertEqual(len(list((cwd / "loc" / "inbox").glob("*-U-user-*.md"))), 1)
        wrong = leftover(cwd, "errors", "x", PLAN, "--file", "loc/inbox/005-plan-2-medium-export.md")
        self.assertEqual(wrong["code"], 1)


if __name__ == "__main__":
    unittest.main()
