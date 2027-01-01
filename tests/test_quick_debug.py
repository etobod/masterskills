"""quick_debug.py: one `loc-debug` run carries the whole report as one resumable working plan (PRD 4.6)."""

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
REPORT = "The export is broken: the last row is missing,\nand the button does nothing on a phone. Rows must all be there.\n"
PLAN = "loc/inbox/005-plan-2-medium-export.md"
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


class QuickCase(unittest.TestCase):
    def setUp(self):
        SCRATCH.mkdir(parents=True, exist_ok=True)
        self.project = Path(tempfile.mkdtemp(dir=SCRATCH))
        self.addCleanup(shutil.rmtree, self.project, True)
        for folder in ("inbox/done", "tmp", "state"):
            (self.project / "loc" / folder).mkdir(parents=True)

    def script(self, name: str, *args) -> dict:
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
        env["GIT_CEILING_DIRECTORIES"] = str(SCRATCH)  # this repository is not the project's
        result = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / name), "--project", str(self.project), *args],
                                capture_output=True, text=True, encoding="utf-8", env=env)
        try:
            return {"code": result.returncode, **json.loads(result.stdout)}
        except ValueError:
            self.fail(f"{name} {args}: {result.stdout}{result.stderr}")

    def quick(self, *args) -> dict:
        return self.script("quick_debug.py", *args)

    def ok(self, *args) -> dict:
        out = self.quick(*args)
        self.assertEqual(out["code"], 0, out)
        return out

    def refused(self, part: str, *args) -> None:
        before = self.files()
        out = self.quick(*args)
        self.assertEqual(out["code"], 1, out)
        self.assertIn(part, out["error"])
        self.assertEqual(self.files(), before, "a refusal writes nothing")

    def files(self) -> dict:
        return {path.relative_to(self.project).as_posix(): path.read_bytes()
                for path in self.project.rglob("*") if path.is_file() and ".git" not in path.parts}

    def write(self, rel: str, text: str) -> None:
        (self.project / rel).write_text(text, encoding="utf-8")

    def text(self, rel: str) -> str:
        return (self.project / rel).read_text(encoding="utf-8")

    def start(self, *extra, report: str = REPORT) -> dict:
        self.write("loc/tmp/report.md", report)
        return self.ok("start", "--slug", "export", "--title", "Export is broken", "--report-file", "loc/tmp/report.md", *extra)

    def git(self, *args) -> str:
        return subprocess.run(["git", *args], cwd=self.project, check=True, capture_output=True, text=True).stdout.strip()

    def repository(self) -> None:
        self.write(".gitignore", "loc/\n")
        self.git("init", "-q")
        for name, value in (("user.name", "t"), ("user.email", "t@example.com"), ("core.autocrlf", "false")):
            self.git("config", name, value)
        self.git("add", ".")
        self.git("commit", "-qm", "x")

    def items(self, *titles) -> str:
        number = self.start()["quick"].split("/")[-1][:3]
        for title in titles or ("last row missing", "button dead on a phone"):
            self.ok("item", "--quick", number, "--add", title)
        return number

    def fix(self, number: str, item: str) -> dict:
        return self.ok("item", "--quick", number, "--id", item, "--reproduction", "run export: 2 rows", "--judge", "fix — data lost",
                       "--cause", "export.py:4, the slice", "--fix", "export.py", "--green", "tests/test_export.py::test_rows",
                       "--status", "fixed")

    def question(self, number: str, answer: str = "") -> str:
        made = self.script("next_number.py", "--type", "question", "--slug", "phone", "--title", "Which phone?",
                           "--source", f"quick {number}", "--by", "architect (Decide)")
        path = made["path"]
        if answer:
            self.answer(path, answer)
        return path.split("/")[-1][:3]

    def answer(self, path: str, words: str) -> None:
        head = self.text(path).split("\n## Resolution", 1)[0]
        self.write(path, f"{head}\n## Resolution\n{words}\n")

    def handed(self, number: str, item: str, **over) -> str:
        """A complete hand-over of the item's failing test, by leftover.py."""
        record = {"test": "tests.test_export.ExportTest.test_rows", "test_path": "tests/test_export.py",
                  "command": "python -m unittest tests.test_export", "raw_output": RAW, "expected": "3 rows",
                  "evidence": "round 6", "related_files": "export.py", "overlap_scope": "the export", "next_action": "look at the writer",
                  "quick_item": f"{item}: the last row is missing", "ruled_out": "the slice: 3 rows after it",
                  "test_text": "def test_rows(self): ...", **over}
        self.write("loc/tmp/failure.json", json.dumps(record))
        out = self.script("leftover.py", "--quick", number, "--part", "errors", "--record", "loc/tmp/failure.json")
        self.assertEqual(out["code"], 0, out)
        return out["file"]


class WorkingPlanTest(QuickCase):
    def test_the_report_is_kept_word_for_word_in_one_file(self):
        out = self.start()
        self.assertTrue(out["created"])
        self.assertRegex(out["quick"], r"^loc/inbox/001-quick-export\.md$")  # no `U`: the agent works on it
        text = self.text(out["quick"])
        for line in REPORT.splitlines():
            self.assertIn(f"> {line}\n", text)
        self.assertFalse((self.project / "loc/tmp/report.md").exists())
        again = self.start(report="And the title is wrong.\n")  # one run, one file: a further report joins it
        self.assertEqual((again["created"], again["quick"]), (False, out["quick"]))
        self.assertIn("> And the title is wrong.", self.text(out["quick"]))
        self.assertIn(f"> {REPORT.splitlines()[0]}", self.text(out["quick"]))

    def test_an_empty_report_or_one_outside_tmp_is_refused(self):
        self.write("loc/tmp/report.md", " \n")
        self.write("loc/report.md", REPORT)
        base = ("start", "--slug", "x", "--title", "X", "--report-file")
        self.refused("no report", *base, "loc/tmp/report.md")
        self.refused("loc/tmp/", *base, "loc/report.md")

    def test_no_start_while_planning_runs(self):
        self.write("loc/tmp/report.md", REPORT)
        self.write("loc/state/plan-004.md", "# 004\nresearch\n")
        args = ("start", "--slug", "x", "--title", "X", "--report-file", "loc/tmp/report.md")
        self.refused("loc/state/plan-004.md", *args)
        self.write("loc/state/plan-004.md", "# 004\nresearch\n**Stopped:** write the plan\n")
        self.ok(*args)
        self.assertIn("**Stopped:** write the plan", self.text("loc/state/plan-004.md"))

    def test_open_plans_are_named_so_overlap_can_be_asked(self):
        self.write(PLAN, "# 005 — Export\n\n**Status:** open\n")
        self.assertEqual(self.start()["open_plans"], [{"path": PLAN, "title": "Export"}])

    def test_items_run_one_after_another(self):
        number = self.items()
        self.ok("item", "--quick", number, "--add", "header twice", "--related", "--evidence", "export.py:9")
        out = self.ok("status", "--quick", number)
        self.assertEqual([i["id"] for i in out["items"]], ["Q-01", "Q-02", "Q-03"])
        self.assertEqual((out["state"], out["next_item"], out["next_action"]), ("work", "Q-01", "Q-01: reproduce it"))
        self.assertEqual(self.fix(number, "Q-01")["next_item"], "Q-02")
        self.assertIn("- kind: related", self.text(out["quick"]))

    def test_a_dependent_item_waits_for_the_one_it_needs(self):
        number = self.items()
        self.ok("item", "--quick", number, "--id", "Q-01", "--depends", "Q-02")
        self.assertEqual(self.ok("status", "--quick", number)["next_item"], "Q-02")
        question = self.question(number)
        out = self.ok("item", "--quick", number, "--id", "Q-02", "--question", question, "--status", "waiting")
        self.assertEqual((out["state"], out["next_item"]), ("waiting", None))

    def test_a_change_of_one_item_keeps_the_others_and_every_attempt(self):
        number = self.items()
        self.ok("try", "--quick", number, "--id", "Q-01", "--text", "the slice; print rows; 3 before it")
        self.ok("item", "--quick", number, "--id", "Q-02", "--evidence", "screenshot 1", "--next", "run it at 375 px")
        self.ok("item", "--quick", number, "--id", "Q-01", "--evidence", "2 of 3 rows")
        out = self.ok("try", "--quick", number, "--id", "Q-01", "--text", "the writer; log; 2 written")
        self.assertEqual(out["round"], 2)
        text = self.text(out["quick"])
        for part in ("- try 1: the slice; print rows; 3 before it", "- try 2: the writer; log; 2 written", "- evidence: screenshot 1",
                     "- evidence: 2 of 3 rows"):
            self.assertEqual(text.count(part), 1, part)

    def test_the_exact_next_action_survives_a_cut(self):
        number = self.items()
        self.ok("item", "--quick", number, "--id", "Q-01", "--next", "run it with --rows 3")
        self.assertEqual(self.ok("resume", "--quick", number)["next_action"], "Q-01: run it with --rows 3")

    def test_other_sections_of_the_file_survive(self):
        number = self.items()
        quick = self.ok("status", "--quick", number)["quick"]
        lost = self.script("lost_report.py", "report", "--store", quick, "--task", "judge-1", "--role", "judge", "--agent", "a1")
        self.assertEqual(lost["code"], 0, lost)
        kept = self.text(quick).split("## Lost reports", 1)[1]
        self.fix(number, "Q-01")
        self.assertEqual(self.text(quick).split("## Lost reports", 1)[1].strip(), kept.strip())
        self.assertEqual(len(self.ok("status", "--quick", number)["items"]), 2)

    def test_an_unknown_item_or_quick_is_refused(self):
        number = self.items()
        self.refused("no item Q-09", "item", "--quick", number, "--id", "Q-09", "--fix", "x")
        self.refused("no open quick 099", "status", "--quick", "099")


class RoundsTest(QuickCase):
    def test_three_alone_three_with_the_architect_then_the_hand_over(self):
        number = self.items("last row missing")
        base = ("try", "--quick", number, "--id", "Q-01")
        self.refused("without the architect", *base, "--text", "a", "--architect", "continue: b")
        for n in range(1, 4):
            out = self.ok(*base, "--text", f"h{n}; check; ruled out")
        self.assertIn("architect", out["next"])
        self.refused("architect's word", *base, "--text", "h4; check; no")
        for ruling in ("the writer", "continue:", "stuck:"):  # a ruling says what to do or why not
            self.refused("continue: <how>", *base, "--text", "h4; check; no", "--architect", ruling)
        for n in range(4, 7):
            out = self.ok(*base, "--text", f"h{n}; check; ruled out", "--architect", "continue: the writer")
        self.assertEqual((out["round"], "hand over" in out["next"]), (6, True))
        self.assertEqual(self.text(f"loc/inbox/{number}-quick-export.md").count("architect: continue: the writer"), 3)
        self.refused("no further round", *base, "--text", "h7", "--architect", "continue: more")

    def test_stuck_ends_the_rounds(self):
        number = self.items("last row missing")
        base = ("try", "--quick", number, "--id", "Q-01")
        for n in range(3):
            self.ok(*base, "--text", f"h{n}")
        self.assertEqual(self.ok(*base, "--architect", "stuck: a library bug")["next"], "hand over")
        self.refused("no further round", *base, "--text", "h4", "--architect", "continue: more")


class StatusTest(QuickCase):
    def test_fixed_needs_its_proofs(self):
        number = self.items("last row missing")
        self.refused("reproduction, judge, cause, fix, green", "item", "--quick", number, "--id", "Q-01", "--status", "fixed")
        self.refused("the judge says", "item", "--quick", number, "--id", "Q-01", "--reproduction", "r", "--judge", "enough — style",
                     "--cause", "c", "--fix", "f", "--green", "g", "--status", "fixed")
        self.refused("the judge says", "item", "--quick", number, "--id", "Q-01", "--judge", "fix — data lost", "--status", "enough")

    def test_a_hand_over_needs_a_complete_open_file(self):
        number = self.items("last row missing")
        args = ("item", "--quick", number, "--id", "Q-01", "--status", "handed over", "--handoff")
        self.refused("no open user or stuck file", *args, "loc/inbox/077-U-user-x.md")
        self.write("loc/inbox/077-U-user-x.md", "# 077 — x\n\n**Source:** quick\n\n## Errors\n")
        self.refused("is incomplete", *args, "loc/inbox/077-U-user-x.md")
        self.ok(*args, self.handed(number, "Q-01"))

    def test_the_record_of_a_quick_needs_what_the_search_found(self):
        number = self.items("last row missing")
        self.write("loc/tmp/failure.json", json.dumps({"test": "tests.test_export.ExportTest.test_rows", "raw_output": RAW}))
        out = self.script("leftover.py", "--quick", number, "--part", "errors", "--record", "loc/tmp/failure.json")
        self.assertEqual(out["code"], 1)
        for key in ("ruled_out", "test_text", "quick_item"):
            self.assertTrue(any(p.startswith(key) for p in out["problems"]), key)

    def test_only_a_new_unconfirmed_reproduction_may_go(self):
        (self.project / "tests").mkdir()
        self.write("tests/test_export.py", "def test_old(): pass\n")
        self.repository()
        self.write("tests/test_export.py", "def test_old(): pass\ndef test_rows(): assert False\n")
        number = self.items("last row missing")
        file = self.handed(number, "Q-01")
        base = ("item", "--quick", number, "--id", "Q-01", "--handoff", file, "--status", "handed over", "--test")
        self.refused("needs guard", *base, "tests/test_export.py::test_rows", "--test-is", "new")
        for test, made, guard, gone in (("test_rows", "new", "confirmed — 2 of 3 rows", False),
                                        ("test_rows", "existing", "not confirmed — flaky", False),
                                        ("test_old", "new", "not confirmed — flaky", False),  # in the last commit already
                                        ("test_rows", "new", "not confirmed — it checks its own copy", True)):
            with self.subTest(test=test, made=made, guard=guard):
                out = self.ok(*base, f"tests/test_export.py::{test}", "--test-is", made, "--guard", guard)
                self.assertIs(out["remove_test"], gone)

    def test_a_test_another_item_works_on_stays(self):
        self.write("loc/inbox/900-plan-1-easy-x.md", "# 900 — X\n\nUses `tests/test_export.py::test_rows`.\n")
        number = self.items("last row missing")
        out = self.ok("item", "--quick", number, "--id", "Q-01", "--handoff", self.handed(number, "Q-01"), "--status", "handed over",
                      "--test", "tests/test_export.py::test_rows", "--test-is", "new", "--guard", "not confirmed — flaky")
        self.assertIs(out["remove_test"], False)


class QuestionTest(QuickCase):
    def waiting(self, answer: str = "") -> tuple:
        number = self.items()
        question = self.question(number)
        out = self.ok("item", "--quick", number, "--id", "Q-01", "--question", question, "--status", "waiting")
        self.assertEqual((out["state"], out["next_item"]), ("work", "Q-02"))  # it holds only its own item
        path = next((self.project / "loc/inbox").glob(f"{question}-*")).relative_to(self.project).as_posix()
        if answer:
            self.answer(path, answer)
        return number, question, path

    def test_waiting_only_when_nothing_else_can_go_on(self):
        number, question, _ = self.waiting()
        out = self.fix(number, "Q-02")
        self.assertEqual((out["state"], out["questions"]), ("waiting", [question]))
        self.refused("not finished", "close", "--quick", number)

    def test_an_item_waits_only_for_an_open_question(self):
        number = self.items()
        self.refused("no open question 088", "item", "--quick", number, "--id", "Q-01", "--question", "088", "--status", "waiting")

    def test_an_answer_goes_into_the_quick_then_the_question_is_done(self):
        number, _, path = self.waiting("A small one, 375 px wide.\nAlways after a restart.")
        out = self.ok("resume", "--quick", number)
        self.assertEqual((out["state"], out["next_item"]), ("work", "Q-01"))
        text = self.text(out["quick"])
        self.assertIn("> Always after a restart.", text)
        self.assertIn("- answer: A small one, 375 px wide. Always after a restart.", text)
        self.assertFalse((self.project / path).exists())
        self.assertTrue((self.project / "loc/inbox/done" / Path(path).name).exists())

    def test_the_session_start_sees_whose_answer_it_is(self):
        number, question, _ = self.waiting()
        item = next(i for i in self.script("inbox_summary.py")["inbox"] if i["number"] == question)
        self.assertEqual(item["quick"], number)

    def test_no_answer_yet_changes_nothing(self):
        number, _, path = self.waiting()
        before = self.files()
        self.ok("resume", "--quick", number)
        self.assertEqual(self.files(), before)

    def test_an_answer_that_asks_for_separate_work_gets_its_own_quick(self):
        number, question, path = self.waiting("Leave it, fix the login instead.")
        out = self.ok("start", "--slug", "login", "--title", "Login", "--question", question)
        self.assertTrue(out["created"])
        self.assertIn("> Leave it, fix the login instead.", self.text(out["quick"]))
        self.assertFalse((self.project / path).exists())
        first = self.ok("status", "--quick", number)
        self.assertEqual(first["items"][0]["status"], "handed over")

    def test_abandon_hands_every_unfinished_item_to_the_user(self):
        number, _, path = self.waiting("abandon quick")
        self.ok("try", "--quick", number, "--id", "Q-02", "--text", "touch events; log; none came")
        self.ok("item", "--quick", number, "--id", "Q-02", "--evidence", "screenshot 1")
        out = self.ok("resume", "--quick", number)
        self.assertTrue(out["abandoned"])
        self.assertRegex(out["file"], r"-U-user-")
        left = self.text(out["file"])
        for part in ("Q-01 last row missing", "Q-02 button dead on a phone", "screenshot 1", "touch events; log; none came", "suggest:",
                     f"**Source:** quick {number} — Export is broken"):
            self.assertIn(part, left)
        self.assertIn("abandon quick", self.text(f"loc/inbox/done/{Path(path).name}"))
        self.assertEqual([p.name for p in (self.project / "loc/inbox").glob("*-quick-*") if "-U-" not in p.name], [])
        self.refused("no open quick", "resume", "--quick", number)


class SourcePlanTest(QuickCase):
    def paused(self, *what) -> str:
        self.write(PLAN, "# 005 — Export\n\n**Status:** open\n**Source:** conversation\n\n## Milestones\n### M1\n")
        self.write("loc/state/005.json", json.dumps({"phase": "build", "next_action": "M1"}))
        number = self.items("last row missing")
        self.ok("plan", "--quick", number, "--plan", "005", *what)
        self.assertRegex(self.text(PLAN), rf"(?m)^\*\*Paused:\*\* quick {number} — ")
        return number

    def test_a_part_gives_the_plan_back_with_what_was_done(self):
        number = self.paused("--tasks", "M1: all rows")
        self.fix(number, "Q-01")
        self.refused("--plan-next", "close", "--quick", number)
        out = self.ok("close", "--quick", number, "--plan-next", "M2, M1 is done")
        self.assertEqual((out["plan"], out["plan_resumes"]), (PLAN, True))
        plan = self.text(PLAN)
        self.assertNotIn("**Paused:**", plan)
        for part in (f"## Done in quick {number}", "M1: all rows", "Q-01 last row missing: fixed", "**Next action:** M2, M1 is done"):
            self.assertIn(part, plan)
        self.assertEqual(json.loads(self.text("loc/state/005.json")), {"phase": "build", "next_action": "M2, M1 is done"})

    def test_the_whole_plan_is_archived_with_the_quick(self):
        number = self.paused("--whole")
        self.fix(number, "Q-01")
        out = self.ok("close", "--quick", number)
        self.assertFalse(out["plan_resumes"])
        self.assertIn("**Status:** done", self.text(f"loc/inbox/done/{Path(PLAN).name}"))
        self.assertEqual(json.loads(self.text("loc/state/005.json"))["phase"], "done")

    def test_an_abandoned_quick_never_archives_its_plan(self):
        number = self.paused("--whole")
        question = self.question(number, "Abandon quick.")
        self.ok("item", "--quick", number, "--id", "Q-01", "--question", question, "--status", "waiting")
        out = self.ok("resume", "--quick", number)
        self.assertTrue(out["plan_resumes"])
        self.assertNotIn("**Paused:**", self.text(PLAN))

    def test_a_paused_plan_is_not_built(self):
        self.paused("--whole")
        result = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "check_plan.py"), "--ready", PLAN], cwd=self.project,
                                env={**os.environ, "CLAUDE_PROJECT_DIR": str(self.project)}, capture_output=True,
                                text=True, encoding="utf-8")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("**Paused:** quick", result.stdout)
        queue = self.script("plan_queue.py")["queue"]
        self.assertRegex(queue[0]["blocked"], "paused: quick")


class CloseTest(QuickCase):
    def test_it_closes_only_when_every_item_is_finished(self):
        number = self.items()
        self.fix(number, "Q-01")
        self.refused("Q-02 (open)", "close", "--quick", number)
        out = self.ok("item", "--quick", number, "--id", "Q-02", "--handoff", self.handed(number, "Q-02"), "--status", "handed over")
        self.assertEqual(out["state"], "complete")
        out = self.ok("close", "--quick", number)
        self.assertRegex(out["quick"], r"^loc/inbox/done/")
        self.assertTrue(out["commit"])
        self.assertRegex(self.text(out["quick"]), r"(?m)^\*\*Status:\*\* done \d{4}")

    def test_a_quick_without_items_is_not_finished(self):
        number = self.start()["quick"].split("/")[-1][:3]
        self.refused("no item", "close", "--quick", number)

    def test_the_commit_holds_only_what_the_run_changed(self):
        for name in ("export.py", "notes.py"):
            self.write(name, "x = 1\n")
        self.repository()
        self.write("notes.py", "x = 2  # the user's own work\n")
        number = self.items("last row missing")
        self.write("export.py", "x = 3\n")
        self.fix(number, "Q-01")
        commit = ("commit_plan.py", "--quick", number, "--message", "fix(export): keep the last row")
        early = self.script(*commit)
        self.assertEqual((early["code"], "not closed" in early["error"]), (2, True))
        closed = self.ok("close", "--quick", number)
        out = self.script(*commit)
        self.assertEqual((out["code"], out["files"]), (0, ["export.py"]), out)
        self.assertEqual(self.git("status", "--short"), "M notes.py")
        self.assertIn(f"**Commit:** {self.git('rev-parse', 'HEAD')}", self.text(closed["quick"]))

    def test_a_declined_commit_is_never_made(self):
        self.write("export.py", "x = 1\n")
        self.repository()
        number = self.items("last row missing")
        self.write("export.py", "x = 3\n")
        self.fix(number, "Q-01")
        self.ok("commit", "--quick", number, "--declined", "leave it uncommitted")
        self.ok("close", "--quick", number)
        out = self.script("commit_plan.py", "--quick", number, "--message", "fix(export): keep the last row")
        self.assertIn("leave it uncommitted", out["error"])
        self.assertEqual(self.git("rev-list", "--count", "HEAD"), "1")

    def test_a_declined_commit_is_remembered(self):
        for declined in ("at the start", "later"):
            with self.subTest(declined):
                out = self.start(*(("--declined", "no commit please") if declined == "at the start" else ()))
                if declined == "later":
                    out = self.ok("commit", "--quick", Path(out["quick"]).name[:3], "--declined", "no commit please")
                self.assertFalse(out["commit"])
                self.assertIn("no commit please", self.text(out["quick"]))
                (self.project / out["quick"]).unlink()


if __name__ == "__main__":
    unittest.main()
