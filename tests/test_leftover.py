"""leftover.py: what a plan leaves after the golden rule goes to one U file, or a stuck file in a course."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
BOM = "\ufeff"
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


def leftover(cwd: Path, part: str, text: str, plan: str = PLAN, *extra: str, whole: bool = True) -> dict:
    """`whole`: the labelled fields an entry needs are added when the text of the test has none."""
    for label, value in (("evidence", "a run"), ("no test", "a feel"), ("suggest", "look again")) if whole else ():
        if f"{label}:" not in text and (label != "no test" or part == "look"):
            text += f"; {label}: {value}"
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


RAW = """======================================================================
FAIL: test_rows (tests.test_export.ExportTest.test_rows)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/app/tests/test_export.py", line 12, in test_rows
    self.assertEqual(rows, 3)
AssertionError: 2 != 3 : E1042

----------------------------------------------------------------------
Ran 1 test in 0.012s
"""
RECORD = {"test": "tests.test_export.ExportTest.test_rows", "test_path": "tests/test_export.py",
          "command": "python -m unittest tests.test_export", "raw_output": RAW,
          "expected": "the export keeps every row (AC-02)", "related_files": ["export.py", "tests/test_export.py"],
          "overlap_scope": "the row loop of the export", "evidence": "judge: not the plan, export.py is untouched",
          "next_action": "check the loop bound"}


def recorded(cwd: Path, part: str, *extra: str, plan: str = PLAN, **over) -> dict:
    (cwd / "loc" / "tmp").mkdir(exist_ok=True)
    (cwd / "loc" / "tmp" / "failure.json").write_text(json.dumps({**RECORD, **over}), encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
    whose = list(extra) if extra else ["--plan", plan]
    result = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "leftover.py"), "--project", str(cwd),
                             *whose, "--part", part, "--record", "loc/tmp/failure.json"],
                            capture_output=True, text=True, encoding="utf-8", env=env)
    return {"code": result.returncode, **json.loads(result.stdout or "{}")}


def another_plan(cwd: Path) -> str:
    plan = "loc/inbox/007-plan-3-easy-next.md"
    (cwd / plan).write_text("# 007\n\n**Source:** conversation\n", encoding="utf-8")
    return plan


def hot(cwd: Path) -> list:
    return sorted(p.name for p in (cwd / "loc" / "inbox").glob("*.md") if "-plan-2-" not in p.name
                  and "-plan-3-" not in p.name)


class FailureRecordTest(unittest.TestCase):
    """A known failing test: one record, one owner (PRD 1.3.3)."""

    def test_a_record_is_a_complete_handoff_with_its_raw_output(self):
        cwd = project(self)
        first = recorded(cwd, "old")
        self.assertEqual((first["code"], first["kind"], first["created"], first["known"]), (0, "user", True, False))
        text = (cwd / first["file"]).read_text(encoding="utf-8")
        for part in ("- failing test: tests.test_export.ExportTest.test_rows", "  - test path: tests/test_export.py",
                     "  - failure: AssertionError", "  - overlap scope: the row loop of the export",
                     "  - related files: export.py, tests/test_export.py", f"  - source: {PLAN}",
                     "  - signature: tests.test_export.ExportTest.test_rows | AssertionError | "):
            self.assertIn(part, section(cwd / first["file"], "## Errors"))
        self.assertIn("\n".join(f"    {line}" for line in RAW.split("\n")), text)
        sys.path.insert(0, str(ROOT / "scripts"))
        import leftover as module
        self.assertEqual(module.validate_handoff(cwd / first["file"]), [])

    def test_the_same_failure_of_another_plan_stays_in_the_file_that_has_it(self):
        # 024 B-49: found again by a later plan, without the caller naming the file.
        cwd = project(self)
        first = recorded(cwd, "errors")
        before = (cwd / first["file"]).read_text(encoding="utf-8")
        moved = RAW.replace("line 12", "line 90").replace("0.012s", "0.9s")
        again = recorded(cwd, "old", plan=another_plan(cwd), raw_output=moved, evidence="seen on 2026-12-22")
        self.assertEqual((again["code"], again["file"], again["created"], again["known"]),
                         (0, first["file"], False, True))
        self.assertEqual(hot(cwd), [Path(first["file"]).name])
        after = (cwd / first["file"]).read_text(encoding="utf-8")
        self.assertEqual(after.count("- failing test: "), 1)
        self.assertIn("  - seen again: loc/inbox/007-plan-3-easy-next.md — seen on 2026-12-22", after)
        self.assertEqual([line for line in after.split("\n") if not line.startswith("  - seen again: ")], before.split("\n"))
        recorded(cwd, "old", plan="loc/inbox/007-plan-3-easy-next.md", evidence="seen on 2026-12-22")
        self.assertEqual((cwd / first["file"]).read_text(encoding="utf-8"), after, "a repeated call adds nothing")

    def test_a_new_test_or_detail_is_a_new_problem_of_its_own_work_item(self):
        cwd = project(self)
        first = recorded(cwd, "errors")
        same_plan = recorded(cwd, "errors", raw_output=RAW.replace("2 != 3", "1 != 3"))
        self.assertEqual((same_plan["file"], same_plan["known"]), (first["file"], False))
        self.assertEqual((cwd / first["file"]).read_text(encoding="utf-8").count("- failing test: "), 2)
        other = recorded(cwd, "errors", plan=another_plan(cwd), raw_output=RAW.replace("E1042", "E1043"))
        self.assertEqual((other["created"], other["known"]), (True, False))
        self.assertEqual(len(hot(cwd)), 2)

    def test_a_stuck_file_of_a_course_owns_its_failure(self):
        cwd = project(self, course=True)
        first = recorded(cwd, "errors")
        self.assertEqual(first["kind"], "stuck")
        self.assertIn("- failing test: ", section(cwd / first["file"], "### What remains"))
        again = recorded(cwd, "old", plan=another_plan(cwd))
        self.assertEqual((again["file"], again["kind"], again["known"]), (first["file"], "stuck", True))

    def test_an_answered_file_owns_its_failure_and_a_closed_one_does_not(self):
        cwd = project(self)
        first = cwd / recorded(cwd, "errors")["file"]
        answered = first.rename(first.with_name(first.name.replace("-U-user-", "-user-")))
        self.assertEqual(recorded(cwd, "old", plan=another_plan(cwd))["file"], f"loc/inbox/{answered.name}")
        closed = answered.rename(cwd / "loc" / "inbox" / "done" / answered.name)
        before = closed.read_text(encoding="utf-8")
        fresh = recorded(cwd, "errors")
        self.assertEqual((fresh["created"], fresh["known"]), (True, False))
        self.assertEqual(closed.read_text(encoding="utf-8"), before)

    def test_an_incomplete_record_writes_nothing_and_says_what_is_missing(self):
        cwd = project(self)
        for key in ("expected", "overlap_scope", "next_action", "command"):
            result = recorded(cwd, "errors", **{key: ""})
            self.assertEqual(result["code"], 1)
            self.assertTrue(any(key in p for p in result["problems"]), result)
        self.assertEqual(hot(cwd), [])
        bug = recorded(cwd, "errors", "--source", "loc-debug: export")
        self.assertTrue(any("ruled_out" in p for p in bug["problems"]), bug)
        whole = recorded(cwd, "errors", "--source", "loc-debug: export", quick_item="the export loses a row",
                         ruled_out="the encoding: a BOM changes nothing", test_text="def test_rows(self):\n    x\n")
        self.assertEqual((whole["code"], whole["created"]), (0, True))
        self.assertIn("  - hypotheses ruled out: the encoding", (cwd / whole["file"]).read_text(encoding="utf-8"))

    def test_an_old_error_needs_a_record_and_the_caller_never_picks_the_file(self):
        cwd = project(self)
        self.assertEqual(leftover(cwd, "old", "`test_export` fails")["code"], 2)
        first = leftover(cwd, "errors", "a review finding; suggest: x")
        self.assertEqual(leftover(cwd, "errors", "again", PLAN, "--file", first["file"])["code"], 2)

    def test_raw_output_that_looks_like_the_file_breaks_nothing(self):
        cwd = project(self)
        raw = RAW.replace("E1042", "E1042\n## To look at\n## Resolution\n```\n<!-- open")
        first = recorded(cwd, "errors", raw_output=raw)
        leftover(cwd, "look", "check the colours")
        path = cwd / first["file"]
        real = path.read_text(encoding="utf-8").split("\n## To look at\n", 1)[1]
        self.assertIn("- check the colours", real.split("\n## Resolution", 1)[0])
        self.assertTrue(recorded(cwd, "errors", raw_output=raw)["known"])


CI_RAW = RAW.replace("E1042", "^[[31mE1042^[[0m")


def ci_log(*jobs) -> str:
    """The format of `gh run view --log-failed`: job, step, time and the line, with a mark at the start of a job."""
    lines = []
    for job, output in jobs:
        body = ["##[group]Run python -m unittest", "shell: bash -e {0}", "##[endgroup]", *output.split("\n"),
                "##[error]Process completed with exit code 1."]
        lines += [f"{job}\tUNKNOWN STEP\t{BOM if n == 0 else ''}2026-12-31T18:04:36.49{n:05d}Z {line}"
                  for n, line in enumerate(body)]
    return "\n".join(lines) + "\n"


class CiRunTest(unittest.TestCase):
    """A failed CI run: a `stuck` file only for a failure no open file has (PRD 1.3.3, 2.8)."""

    def run_ci(self, cwd: Path, log: str, run: str = "101", code: int = 0, error: str = "") -> dict:
        sys.path.insert(0, str(ROOT / "scripts"))
        import leftover as module
        url = f"https://github.com/a/app/actions/runs/{run}"

        def gh(project, *args):
            if "--json" in args:
                return 0, json.dumps({"workflowName": "Tests", "url": url, "status": "completed"}), ""
            self.assertEqual(args, ("run", "view", run, "--log-failed"))
            return code, log, error

        with mock.patch.object(module, "gh", gh):
            status, result = module.ci_run(cwd, run)
        return {"code": status, **result}

    def test_a_new_failure_is_one_complete_stuck_file_without_a_course(self):
        cwd = project(self)
        log = ci_log(("linux", CI_RAW), ("windows", CI_RAW.replace("line 12", "line 13")))
        result = self.run_ci(cwd, log)
        self.assertEqual((result["code"], result["known"]), (0, []))
        self.assertEqual(result["new"], ["tests.test_export.ExportTest.test_rows"], "one failure on two systems")
        self.assertRegex(result["file"], r"^loc/inbox/\d{3}-stuck-ci-tests")
        self.assertEqual(hot(cwd), [Path(result["file"]).name])
        text = (cwd / result["file"]).read_text(encoding="utf-8")
        self.assertIn("**Source:** git push: https://github.com/a/app/actions/runs/101", text)
        for line in log.split("\n")[3:10]:
            self.assertIn(f"    {line}\n", text)
        self.assertIn("  - command: python -m unittest", text)
        self.assertRegex(text, r"  - evidence: .*linux, windows")
        sys.path.insert(0, str(ROOT / "scripts"))
        import leftover as module
        self.assertEqual(module.validate_handoff(cwd / result["file"]), [])

    def test_a_failure_an_open_file_has_makes_no_stuck_file(self):
        cwd = project(self)
        owner = recorded(cwd, "old")["file"]
        result = self.run_ci(cwd, ci_log(("linux", CI_RAW.replace("/app/", "/home/runner/work/app/app/"))))
        self.assertEqual((result["code"], result["file"], result["new"]), (0, None, []))
        self.assertEqual(result["known"], [{"test": "tests.test_export.ExportTest.test_rows", "file": owner}])
        self.assertEqual(hot(cwd), [Path(owner).name])
        self.assertIn("  - seen again: https://github.com/a/app/actions/runs/101 — ",
                      (cwd / owner).read_text(encoding="utf-8"))

    def test_only_the_new_failures_of_a_run_enter_its_file(self):
        cwd = project(self)
        owner = recorded(cwd, "old")["file"]
        other = CI_RAW.replace("test_rows", "test_date").replace("E1042", "E7")
        job = "src/app.py:206: error: Incompatible types\nFound 1 error in 1 file"
        log = ci_log(("linux", RAW + other + CI_RAW.replace("E1042", "E1043")), ("typing", job))
        result = self.run_ci(cwd, log)
        self.assertEqual([k["file"] for k in result["known"]], [owner])
        self.assertEqual(result["new"], ["tests.test_export.ExportTest.test_date",
                                         "tests.test_export.ExportTest.test_rows", "Tests / typing"])
        text = (cwd / result["file"]).read_text(encoding="utf-8")
        self.assertEqual(text.count("\n- failing test: "), 3)
        self.assertIn("src/app.py:206: error: Incompatible types", text)
        again = self.run_ci(cwd, log.replace("app.py:206", "app.py:209"), "102")
        self.assertEqual((again["file"], again["new"], len(again["known"])), (None, [], 4))

    def test_a_run_without_a_log_is_never_taken_for_another(self):
        cwd = project(self)
        first = self.run_ci(cwd, "", "101", 1, "log not found")
        second = self.run_ci(cwd, "", "102", 1, "log not found")
        self.assertNotEqual(first["file"], second["file"])
        self.assertEqual(self.run_ci(cwd, "", "102", 1, "log not found")["file"], None)

    def test_no_access_writes_no_file(self):
        cwd = project(self)
        self.assertEqual(self.run_ci(cwd, "", "101", 4, "To get started with GitHub CLI, run: gh auth login")["code"], 1)
        self.assertEqual(hot(cwd), [])


class PreUserCheckTest(unittest.TestCase):
    """PRD 1.2.5: an entry reaches the user real, not recorded already and with a suggestion; no error is lost."""

    def test_an_entry_names_its_evidence_and_its_suggestion(self):
        cwd = project(self)
        for text, lacks in (("`app.py:4` — drops a row; suggest: check the bound", "evidence:"),
                            ("`app.py:4` — drops a row; evidence: the run", "suggest:"),
                            ("`app.py:4` — drops a row; evidence: ; suggest: none", "evidence:"),
                            ("evidence: the run; suggest: check the bound", "what is wrong")):
            with self.subTest(lacks=lacks):
                data = leftover(cwd, "errors", text, whole=False)
                self.assertEqual(data["code"], 1, data)
                self.assertIn(lacks, " ".join(data["problems"]))
        self.assertEqual(hot(cwd), [])
        for shown in ("judge: fix, AC-01", "last error: empty answer"):  # the words of qa.md and lost_report.py
            data = leftover(cwd, "errors", f"`app.py:{len(shown)}` — x; {shown}; suggest: run it again", whole=False)
            self.assertEqual(data["code"], 0, data)

    def test_a_look_says_why_no_test_or_screenshot_settles_it(self):
        cwd = project(self)
        data = leftover(cwd, "look", "the colours; evidence: shots/M1.png; suggest: open the page", whole=False)
        self.assertEqual(data["code"], 1, data)
        self.assertIn("no test:", " ".join(data["problems"]))
        data = leftover(cwd, "look", "the feel; evidence: AC-03; no test: a real phone; suggest: swipe the list", whole=False)
        self.assertEqual((data["code"], data["kind"]), (0, "user"))

    def test_the_same_entry_is_recorded_once_and_never_lost(self):
        cwd = project(self)
        first = leftover(cwd, "errors", "`app.py:4` — drops a row; judge: fix; suggest: a")
        again = leftover(cwd, "errors", "- `app.py:4` —  drops a row; judge: fix, again; suggest: b")
        self.assertEqual((again["file"], again["known"], again["created"]), (first["file"], True, False))
        other = leftover(cwd, "errors", "`app.py:4` — drops a row; judge: fix; suggest: c", PLAN, "--source", "loc-debug: rows")
        self.assertEqual((other["file"], other["known"]), (first["file"], True))
        text = (cwd / first["file"]).read_text(encoding="utf-8")
        self.assertEqual(text.count("drops a row"), 1)
        self.assertIn("  - seen again: loc-debug: rows — judge: fix; suggest: c", text)
        self.assertNotIn("known", leftover(cwd, "errors", "`app.py:9` — drops a row; judge: fix; suggest: a"))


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
        result = recorded(cwd, "old")
        self.assertEqual((result["code"], result["kind"]), (0, "user"))
        self.assertIn("- failing test: tests.test_export.ExportTest.test_rows", section(cwd / result["file"], "## Errors"))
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
        path.rename(cwd / "loc" / "inbox" / "done" / path.name)
        fresh = leftover(cwd, "errors", "new active work")
        self.assertEqual((fresh["code"], fresh["created"]), (0, True))
        self.assertNotEqual(fresh["file"], relative)
        self.assertTrue((cwd / fresh["file"]).is_file())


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

    def test_a_record_with_a_missing_or_changed_field_is_no_handoff(self):
        mod = self.sys_leftover()
        cwd = project(self)
        path = cwd / recorded(cwd, "errors")["file"]
        good = path.read_text(encoding="utf-8")
        self.assertEqual(mod.validate_handoff(path), [])
        for gone, key in (("  - overlap scope: the row loop of the export\n", "overlap_scope"),
                          ("  - recommended next action: check the loop bound\n", "next_action"),
                          ("  - failure message: 2 != 3 : E1042\n", "signature"),
                          ("  - expected behavior: the export keeps every row (AC-02)\n", "expected")):
            self.assertIn(gone, good)
            path.write_text(good.replace(gone, ""), encoding="utf-8")
            problems = mod.validate_handoff(path)
            self.assertTrue(any(key in p and "test_rows" in p for p in problems), (key, problems))

    def test_a_question_is_a_handoff_with_its_recommendation_and_next_action(self):  # 035 B-12, PRD 1.3.5
        mod = self.sys_leftover()
        cwd = project(self)
        good = ("# 009 — Which separator?\n\n**Type:** question\n**Source:** loc/inbox/005-plan-2-medium-export.md\n"
                "**Next action:** set it in `export.py:4`\n\n## Question\nWhich separator?\n\n## Context\n`export.py:4` writes commas.\n\n"
                "## Options\n- **A (recommended)** — a semicolon\n- **B** — a comma\n\n## Where it came up\n- 2026-12-31 — plan 005\n\n## Resolution\n")
        for name in ("009-U-question-separator.md", "009-question-separator.md"):
            self.assertEqual(mod.validate_handoff(self.write(cwd, f"loc/inbox/{name}", good)), [])
        for old, new, expected in (
            ("loc/inbox/005-plan-2-medium-export.md", "", "**Source:**"),
            ("Which separator?\n\n## Context", "<one question>\n\n## Context", "## Question"),
            ("`export.py:4` writes commas.", "<!-- later -->", "## Context"),
            ("A (recommended)", "A", "A (recommended)"),
            ("a semicolon", "<what it changes for the user, cost>", "A (recommended)"),
            ("- 2026-12-31 — plan 005", "", "## Where it came up"),
            ("set it in `export.py:4`", "<what is done>", "Next action"),
            ("**Next action:** set it in `export.py:4`", "", "Next action"),
        ):
            path = self.write(cwd, "loc/inbox/009-U-question-separator.md", good.replace(old, new))
            problems = mod.validate_handoff(path)
            self.assertEqual(len(problems), 1, (old, problems))
            self.assertIn(expected, problems[0])
        template = (ROOT / "templates" / "loc" / "inbox" / "question.md").read_text(encoding="utf-8")
        self.assertIn("\n**Next action:** <", template)
        self.assertGreaterEqual(len(mod.validate_handoff(self.write(cwd, "loc/inbox/010-U-question-x.md", template))), 5)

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
