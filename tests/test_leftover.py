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

    def test_non_u_user_files_are_reused_but_done_history_is_not_reopened(self):
        cwd = project(self)
        first = leftover(cwd, "errors", "first failure")
        old = cwd / first["file"]
        path = old.with_name(old.name.replace("-U-user-", "-user-"))
        old.rename(path)
        relative = path.relative_to(cwd).as_posix()
        second = leftover(cwd, "errors", "second failure")
        self.assertEqual((second["code"], second["file"], second["created"]), (0, relative, False))
        (cwd / "loc" / "inbox" / "007-plan-3-easy-next.md").write_text("# 007\n\n**Source:** conversation\n",
                                                                      encoding="utf-8")
        explicit = leftover(cwd, "look", "check it", "loc/inbox/007-plan-3-easy-next.md", "--file", relative)
        self.assertEqual((explicit["code"], explicit["file"], explicit["created"]), (0, relative, False))
        self.assertIn("check it", section(path, "## To look at"))
        path.rename(cwd / "loc" / "inbox" / "done" / path.name)
        reopened = leftover(cwd, "errors", "must not reopen", PLAN, "--file", relative)
        self.assertEqual(reopened["code"], 1)
        fresh = leftover(cwd, "errors", "new active work")
        self.assertEqual((fresh["code"], fresh["created"]), (0, True))
        self.assertNotEqual(fresh["file"], relative)
        self.assertTrue((cwd / fresh["file"]).is_file())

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


class HandoffValidationTest(unittest.TestCase):
    def sys_leftover(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        import leftover as leftover_mod
        return leftover_mod

    def write(self, cwd: Path, rel: str, content: str) -> Path:
        path = cwd / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def test_complete_user_handoff_passes(self):
        mod = self.sys_leftover()
        cwd = project(self)
        path = self.write(
            cwd,
            "loc/inbox/006-U-user-plan-005.md",
            "# 006 — Plan 005: for you\n\n"
            "**Type:** user\n"
            "**Status:** open\n"
            "**Source:** loc/inbox/005-plan-2-medium-export.md\n\n"
            "## Errors\n"
            "- `app.py:4` — drops the last row; judge: fix; suggest: check the loop bound\n\n"
            "## To look at\n\n"
            "## Resolution\n<the user's answers and ratings, each with the date>\n",
        )
        self.assertEqual(mod.validate_handoff(path), [])

    def test_incomplete_user_handoff_reports_missing_fields(self):
        mod = self.sys_leftover()
        cwd = project(self)
        cases = {
            "missing_source": (
                "# 006 — x\n\n## Errors\n- `app.py:4` — drops row; suggest: fix loop\n\n## To look at\n",
                "Source",
            ),
            "placeholder_source": (
                "# 006 — x\n\n**Source:** {SOURCE}\n\n## Errors\n- `app.py:4` — drops row; suggest: fix loop\n",
                "Source",
            ),
            "missing_problem": (
                "# 006 — x\n\n**Source:** loc/inbox/005-plan-2-medium-export.md\n\n## Errors\n- none\n\n## To look at\n",
                "problem",
            ),
            "missing_suggest": (
                "# 006 — x\n\n**Source:** loc/inbox/005-plan-2-medium-export.md\n\n## Errors\n- `app.py:4` — drops row\n",
                "suggest:",
            ),
            "empty_suggest": (
                "# 006 — x\n\n**Source:** loc/inbox/005-plan-2-medium-export.md\n\n## Errors\n- `app.py:4` — drops row; suggest:   \n",
                "suggest:",
            ),
            "placeholder_suggest": (
                "# 006 — x\n\n**Source:** loc/inbox/005-plan-2-medium-export.md\n\n## Errors\n- `app.py:4` — drops row; suggest: <what to do>\n",
                "suggest:",
            ),
        }
        for name, (content, expected) in cases.items():
            path = self.write(cwd, f"loc/inbox/006-U-user-{name}.md", content)
            problems = mod.validate_handoff(path)
            self.assertTrue(any(expected in p for p in problems), (name, problems))

    def test_empty_templates_are_not_valid_handoffs(self):
        mod = self.sys_leftover()
        cwd = project(self)
        for kind, name in (("user", "006-U-user-empty.md"), ("stuck", "006-stuck-empty.md")):
            template = (ROOT / "templates" / "loc" / "inbox" / f"{kind}.md").read_text(encoding="utf-8")
            path = self.write(cwd, f"loc/inbox/{name}", template)
            problems = mod.validate_handoff(path)
            self.assertTrue(problems, (kind, problems))

    def test_stuck_handoff_requires_what_remains(self):
        mod = self.sys_leftover()
        cwd = project(self)
        complete = self.write(
            cwd,
            "loc/inbox/006-stuck-plan-005.md",
            "# 006 — Plan 005: left after round 6\n\n"
            "**Type:** stuck\n"
            "**Source:** loc/inbox/005-plan-2-medium-export.md\n\n"
            "## Left after round 6\n\n"
            "### What remains\n"
            "- `app.py:4` — drops the last row; suggest: fix the loop bound\n\n"
            "## Resolution\n<what closed it>\n",
        )
        self.assertEqual(mod.validate_handoff(complete), [])
        missing = self.write(
            cwd,
            "loc/inbox/007-stuck-plan-005.md",
            "# 007 — Plan 005: left after round 6\n\n"
            "**Type:** stuck\n"
            "**Source:** loc/inbox/005-plan-2-medium-export.md\n\n"
            "## Left after round 6\n\n"
            "### What remains\n"
            "<!-- empty -->\n\n"
            "## Resolution\n<what closed it>\n",
        )
        problems = mod.validate_handoff(missing)
        self.assertTrue(any("What remains" in p for p in problems), problems)

    def test_historical_done_handoff_is_not_revalidated(self):
        mod = self.sys_leftover()
        cwd = project(self)
        path = self.write(cwd, "loc/inbox/done/006-U-user-old.md", "# 006 — old history\n")
        self.assertEqual(mod.validate_handoff(path), [])

    def test_source_does_not_cross_newline_or_accept_html_comment(self):
        mod = self.sys_leftover()
        cwd = project(self)
        cases = {
            "empty_source_next_line": (
                "# 006 — x\n\n**Source:**\n**Created by:** leftover.py\n\n"
                "## Errors\n- `app.py:4` — drops row; suggest: fix loop\n",
            ),
            "comment_source": (
                "# 006 — x\n\n**Source:** <!-- todo -->\n\n"
                "## Errors\n- `app.py:4` — drops row; suggest: fix loop\n",
            ),
        }
        for name, (content,) in cases.items():
            path = self.write(cwd, f"loc/inbox/006-U-user-{name}.md", content)
            problems = mod.validate_handoff(path)
            self.assertTrue(any("Source" in p for p in problems), (name, problems))

    def test_user_file_with_stuck_in_slug_is_validated_as_user(self):
        mod = self.sys_leftover()
        cwd = project(self)
        path = self.write(
            cwd,
            "loc/inbox/006-user-plan-004-stuck-export.md",
            "# 006 — Plan 004: for you\n\n"
            "**Type:** user\n"
            "**Source:** loc/inbox/004-stuck-export.md\n\n"
            "## Errors\n"
            "- `app.py:4` — drops the last row; suggest: fix the loop bound\n\n"
            "## To look at\n",
        )
        self.assertEqual(mod.validate_handoff(path), [])

    def test_suggest_only_and_suggest_none_are_rejected(self):
        mod = self.sys_leftover()
        cwd = project(self)
        suggest_only = self.write(
            cwd,
            "loc/inbox/006-U-user-suggest-only.md",
            "# 006 — x\n\n"
            "**Source:** loc/inbox/005-plan-2-medium-export.md\n\n"
            "## Errors\n"
            "- suggest: check the loop bound\n",
        )
        problems = mod.validate_handoff(suggest_only)
        self.assertTrue(any("problem" in p for p in problems), problems)

        suggest_only_stuck = self.write(
            cwd,
            "loc/inbox/006-stuck-suggest-only.md",
            "# 006 — x\n\n"
            "**Source:** loc/inbox/005-plan-2-medium-export.md\n\n"
            "## Left after round 6\n\n"
            "### What remains\n"
            "- suggest: check the loop bound\n",
        )
        problems = mod.validate_handoff(suggest_only_stuck)
        self.assertTrue(any("What remains" in p for p in problems), problems)

        suggest_none = self.write(
            cwd,
            "loc/inbox/006-U-user-suggest-none.md",
            "# 006 — x\n\n"
            "**Source:** loc/inbox/005-plan-2-medium-export.md\n\n"
            "## Errors\n"
            "- `app.py:4` — drops row; suggest: none\n",
        )
        problems = mod.validate_handoff(suggest_none)
        self.assertTrue(any("suggest:" in p for p in problems), problems)


if __name__ == "__main__":
    unittest.main()
