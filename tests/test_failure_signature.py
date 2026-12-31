"""failure_signature.py: one canonical signature per failing test, the same for every workflow."""

import json
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import failure_signature as fs  # noqa: E402

BOM = "\ufeff"
UNITTEST = '''F
======================================================================
FAIL: test_rows (tests.test_export.ExportTest.test_rows)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/home/ann/app/tests/test_export.py", line {line}, in test_rows
    self.assertEqual(rows, {expected})
AssertionError: {actual} != {expected} : {code}

----------------------------------------------------------------------
Ran 1 test in 0.{line}s

FAILED (failures=1)
'''
PYTEST = '''=================================== FAILURES ===================================
_____________________________ ExportTest.test_rows _____________________________

self = <test_export.ExportTest object at 0x7f2be11a0f40>

>       self.assertEqual(rows, 3)
E       AssertionError: 2 != 3 : E1042

tests/test_export.py:12: AssertionError
_________________________________ test_plain[a] ________________________________

>       raise ValueError("x")
E       ValueError: x

tests/test_export.py:19: ValueError
=========================== short test summary info ============================
FAILED tests/test_export.py::ExportTest::test_rows - AssertionError: 2 != 3 ...
FAILED tests/test_export.py::test_plain[a] - ValueError: x
========================= 2 failed, 4 passed in 0.31s ==========================
'''


def unit(line=12, actual="2", expected="3", code="E1042") -> str:
    return UNITTEST.format(line=line, actual=actual, expected=expected, code=code)


def record(**over) -> dict:
    data = {"test": "tests.test_export.ExportTest.test_rows", "test_path": "tests/test_export.py",
            "command": "python -m unittest tests.test_export", "raw_output": unit(),
            "expected": "the export keeps every row", "related_files": ["export.py"],
            "overlap_scope": "the row loop of the export", "source": "plan 005", "evidence": "run of 2026-12-21",
            "next_action": "check the loop bound"}
    data.update(over)
    return data


# One pair per kind of volatile data: only this may be removed.
VOLATILE = {
    "timestamp": ("at 2026-12-21T10:00:01.123Z failed", "at 2027-01-02 23:59:59+02:00 failed"),
    "log time": ("[10:00:01] failed", "[23:59:59.120] failed"),
    "line": ('File "app.py", line 12', 'File "app.py", line 340'),
    "line and column": ("app.ts:12:5 failed", "app.ts:90:11 failed"),
    "column": ("line 1 column 5 (char 4)", "line 7 column 9 (char 4)"),
    "linux temp": ("no /tmp/tmpab12cd_9/out.csv", "no /tmp/tmpzz98xy_1/out.csv"),
    "pytest temp": ("no /tmp/pytest-of-ann/pytest-3/test_a0/out.csv", "no /tmp/pytest-of-bob/pytest-71/test_a1/out.csv"),
    "windows temp": (r"no C:\Users\Ann Lee\AppData\Local\Temp\tmpab12cd_9\out.csv",
                     r"no C:\Users\bob\AppData\Local\Temp\tmpzz98xy_1\out.csv"),
    "escaped windows temp": (r"KeyError: 'C:\\Users\\ann\\AppData\\Local\\Temp\\tmpab12cd_9\\out.csv'",
                             r"KeyError: 'C:\\Users\\bob\\AppData\\Local\\Temp\\tmpzz98xy_1\\out.csv'"),
    "mac temp": ("no /var/folders/ab/x1y2/T/tmpab12cd_9/out.csv", "no /var/folders/zz/q9/T/tmpzz98xy_1/out.csv"),
    "runner folder": ("no /home/runner/work/app/app/src/a.py", r"no D:\a\app\app\src/a.py"),
    "run id": ("run id: 881 failed", "run id: 902 failed"),
    "process id": ("pid=8168 died", "pid=12 died"),
    "ci run": ("see actions/runs/53013212053", "see actions/runs/11"),
    "uuid": ("job 6f1c1f0e-7c1b-4b52-9d7e-0a8a5d1c2b3a", "job 0b9d3c55-1111-4b52-9d7e-0a8a5d1c2b3a"),
    "address": ("<Expecter object at 0x7f2bdbe28df0>", "<Expecter object at 0x000001F41D39D850>"),
}
# And these must stay different.
PRESERVED = {
    "expected": ("2 != 3", "2 != 4"),
    "actual": ("'a' != 'c'", "'b' != 'c'"),
    "error code": ("E1042: no database", "E1043: no database"),
    "hex error code": ("failed with 0x80070005", "failed with 0x80070002"),
    "http status": ("HTTP 404 for /users", "HTTP 500 for /users"),
    "port": ("no answer from example.com:8080", "no answer from example.com:9090"),
    "date value": ("'2026-12-21' != '2026-12-22'", "'2026-12-21' != '2026-12-23'"),
    "time value": ("'00:05:00' != '00:07:00'", "'00:06:00' != '00:07:00'"),
    "file name": ("no /tmp/tmpab12cd_9/out.csv", "no /tmp/tmpab12cd_9/in.csv"),
    "project path": ("no src/a.py", "no src/b.py"),
    "exit code": ("exit code 1", "exit code 2"),
}


def matrix(normalize) -> list:
    """The cases a normalizer gets wrong."""
    wrong = [name for name, (a, b) in VOLATILE.items() if normalize(a) != normalize(b)]
    return wrong + [name for name, (a, b) in PRESERVED.items() if normalize(a) == normalize(b)]


class NormalizerTest(unittest.TestCase):
    def test_only_volatile_data_is_removed(self):
        self.assertEqual(matrix(fs.normalize), [])

    def test_it_is_deterministic_and_stable(self):
        for a, _ in [*VOLATILE.values(), *PRESERVED.values()]:
            once = fs.normalize(a)
            self.assertEqual(once, fs.normalize(a))
            self.assertEqual(fs.normalize(once), once, a)

    def test_the_matrix_catches_a_wrong_normalizer(self):
        self.assertTrue(set(VOLATILE) <= set(matrix(lambda text: text)))
        greedy = matrix(lambda text: re.sub(r"\d+", "N", fs.normalize(text)))
        self.assertIn("error code", greedy)
        self.assertIn("expected", greedy)


class SignatureTest(unittest.TestCase):
    def signature(self, **over) -> str:
        done, problems = fs.complete(record(**over))
        self.assertEqual(problems, [])
        return done["signature"]

    def test_volatile_changes_keep_the_signature(self):
        self.assertEqual(self.signature(), self.signature(raw_output=unit(line=99)))

    def test_a_new_test_type_value_or_code_is_a_new_problem(self):
        raw = unit()
        others = {
            "actual": unit(actual="1"), "expected": unit(expected="4"), "code": unit(code="E1043"),
            "type": raw.replace("AssertionError:", "ValueError:"),
        }
        found = {name: self.signature(raw_output=text) for name, text in others.items()}
        found["test"] = self.signature(raw_output=raw.replace("test_rows", "test_cols"),
                                       test="tests.test_export.ExportTest.test_cols")
        found["same"] = self.signature()
        self.assertEqual(len(set(found.values())), len(found), found)

    def test_the_raw_output_is_never_changed(self):
        raw = unit() + "\x1b[31m```\n## Errors\n<!-- x\n\n  - signature: fake\n\n"
        done, problems = fs.complete(record(raw_output=raw))
        self.assertEqual((problems, done["raw_output"]), ([], raw))
        found, rest = fs.records_in(f"## Errors\n- before\n{fs.render(done)}\n- after\n\n## To look at\n")
        self.assertEqual(found, [done])
        self.assertEqual([line for line in rest.split("\n") if line],
                         ["## Errors", "- before", "- after", "## To look at"])

    def test_the_runner_names_the_test_not_the_caller(self):
        self.assertEqual(self.signature(test="ExportTest.test_rows"), self.signature())
        _, problems = fs.complete(record(test="tests.test_export.ExportTest.test_other"))
        self.assertTrue(any("test_other" in p for p in problems), problems)

    def test_pytest_and_unittest_give_one_signature(self):
        self.assertEqual(self.signature(raw_output=PYTEST, test="tests/test_export.py::ExportTest::test_rows"),
                         self.signature())

    def test_an_unknown_runner_needs_the_failure_copied_from_its_output(self):
        raw = "x export > keeps rows\n  Error: expected 3 rows, got 2 (export.js:14:3)\n"
        _, problems = fs.complete(record(test="export > keeps rows", raw_output=raw))
        self.assertTrue(any("failure" in p for p in problems), problems)
        _, problems = fs.complete(record(test="export > keeps rows", raw_output=raw, failure="Error: made up"))
        self.assertTrue(any("raw_output" in p for p in problems), problems)
        given = "Error: expected 3 rows, got 2 (export.js:14:3)"
        first = self.signature(test="export > keeps rows", raw_output=raw, failure=given)
        moved = self.signature(test="export > keeps rows", raw_output=raw.replace(":14:3", ":20:1"),
                               failure=given.replace(":14:3", ":20:1"))
        self.assertEqual(first, moved)

    def test_every_missing_field_is_named(self):
        for key in ("test", "test_path", "command", "raw_output", "expected", "related_files", "overlap_scope",
                    "source", "evidence", "next_action"):
            for empty in ("", "none", "<what to do>"):
                _, problems = fs.complete(record(**{key: empty}))
                self.assertTrue(any(key in p for p in problems), (key, empty, problems))
        _, problems = fs.complete(record(source="loc-debug: export"))
        for key in ("test_text", "ruled_out", "quick_item"):
            self.assertTrue(any(key in p for p in problems), (key, problems))


class RunnerOutputTest(unittest.TestCase):
    def ids(self, raw: str) -> list:
        return [(f["test"], f["failure"], f["message"].split("\n")[0]) for f in fs.failures(raw)]

    def test_pytest_failures_are_split(self):
        self.assertEqual(self.ids(PYTEST), [
            ("tests/test_export.py::ExportTest::test_rows", "AssertionError", "2 != 3 : E1042"),
            ("tests/test_export.py::test_plain[a]", "ValueError", "x")])

    def test_a_ci_log_gives_the_signature_of_a_local_run(self):
        # The format of `gh run view --log-failed`: job, step, time; colours with the escape written as `^[`.
        coloured = PYTEST.replace("E       AssertionError: 2 != 3 : E1042",
                                  "^[[1m^[[31mE       AssertionError: 2 != 3 : E1042^[[0m")
        coloured = coloured.replace("FAILED tests/test_export.py::", "^[[31mFAILED^[[0m tests/test_export.py::^[[1m")
        coloured = coloured.replace("tests/test_export.py:12:", "^[[1m^[[31m/home/runner/work/app/app/tests/test_export.py^[[0m:12:")
        log = "".join(f"build (linux)\tUNKNOWN STEP\t{BOM if n == 0 else ''}2026-12-31T18:04:36.49{n:05d}Z {line}\n"
                      for n, line in enumerate(coloured.split("\n")))
        self.assertEqual(self.ids(log), self.ids(PYTEST))
        self.assertIn(fs.failures(log)[0]["raw"].split("\n")[0], log)
        self.assertIn("^[[1m^[[31mE ", fs.failures(log)[0]["raw"])

    def test_a_test_run_captured_inside_a_failure_is_no_failure(self):
        inner = ("---------------------------- Captured stdout call -----------------------------\n"
                 "============================= test session starts =============================\n"
                 "=================================== FAILURES ===================================\n"
                 "__________________________________ test_inner __________________________________\n"
                 "E       ValueError: inner\n\nin.py:1: ValueError\n"
                 "=========================== short test summary info ===========================\n"
                 "FAILED in.py::test_inner - ValueError: inner\n"
                 "============================== 1 failed in 0.15s ===============================\n")
        head = "============================= test session starts =============================\n"
        raw = head + PYTEST.replace("_________________________________ test_plain[a]", inner
                                    + "_________________________________ test_plain[a]")
        self.assertEqual(self.ids(raw), self.ids(PYTEST))

    def test_unittest_subtests_chains_and_quoted_tracebacks(self):
        raw = ('======================================================================\n'
               'FAIL: test_sub (tests.test_a.ATest.test_sub) (n=1)\n' + "-" * 70 + '\n'
               'Traceback (most recent call last):\n  File "a.py", line 3, in test_sub\n    x\n'
               'AssertionError: 1 != 0 : Traceback (most recent call last):\n  File "b.py", line 9\nKeyError: 7\n\n'
               '======================================================================\n'
               'ERROR: test_b (tests.test_a.ATest)\nThe docstring.\n' + "-" * 70 + '\n'
               'Traceback (most recent call last):\n  File "a.py", line 3, in test_b\n    x\nKeyError: 1\n\n'
               'During handling of the above exception, another exception occurred:\n\n'
               'Traceback (most recent call last):\n  File "a.py", line 4, in test_b\n    y\napp.Broken: E7\n\n'
               + "-" * 70 + '\nRan 2 tests in 0.1s\n')
        self.assertEqual(self.ids(raw), [
            ("tests.test_a.ATest.test_sub (n=1)", "AssertionError", "1 != 0 : Traceback (most recent call last):"),
            ("tests.test_a.ATest.test_b", "app.Broken", "E7")])
        self.assertIn("KeyError: 7", fs.failures(raw)[0]["message"])


class WorkflowTest(unittest.TestCase):
    """QA, the review, loc-debug and the director compare by the script, never by eye."""

    def read(self, path: str) -> str:
        return (ROOT / path).read_text(encoding="utf-8")

    def lookup(self, project: Path, **over) -> dict:
        (project / "loc" / "tmp").mkdir(parents=True, exist_ok=True)
        (project / "loc" / "tmp" / "failure.json").write_text(json.dumps(over), encoding="utf-8")
        result = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "failure_signature.py"), "--project",
                                 str(project), "--record", "loc/tmp/failure.json"],
                                capture_output=True, text=True, encoding="utf-8")
        return {"code": result.returncode, **json.loads(result.stdout)}

    def test_a_review_looks_a_failure_up_with_its_test_and_output_alone(self):
        project = ROOT / "tmp" / "scratch" / f"signature-{os.getpid()}"
        self.addCleanup(shutil.rmtree, project, True)
        inbox = project / "loc" / "inbox"
        inbox.mkdir(parents=True)
        done, missing = fs.complete(record())
        self.assertEqual(missing, [])
        hot = inbox / "031-U-user-plan-030.md"
        hot.write_text(f"# 031\n\n## Errors\n{fs.render(done)}\n", encoding="utf-8")
        before = hot.read_text(encoding="utf-8")
        test = record()["test"]
        same = self.lookup(project, test=test, raw_output=unit(line=77))
        self.assertEqual((same["code"], same["known_in"]), (0, "loc/inbox/031-U-user-plan-030.md"))
        new = self.lookup(project, test=test, raw_output=unit(code="E1043"))
        self.assertEqual((new["code"], new["known_in"]), (0, None))
        self.assertNotEqual(same["signature"], new["signature"])
        self.assertEqual(self.lookup(project, test=test)["code"], 1)
        self.assertEqual(hot.read_text(encoding="utf-8"), before, "a look-up writes nothing")

    def test_every_workflow_hands_a_failing_test_over_as_a_record(self):
        for path in ("skills/loc-qa/SKILL.md", "skills/loc-orchestrate/references/qa.md",
                     "skills/loc-debug/references/debug.md"):
            text = self.read(path)
            self.assertIn("scripts/failure_signature.py --keys", text, path)
            self.assertIn("--record loc/tmp/failure.json", text, path)
            self.assertIn('`"known": true`', text, path)
            self.assertNotIn("--file <", text, path)
        self.assertIn("leftover.py --record", self.read("agents/qa.md"))
        for key in ("ruled_out", "test_text", "quick_item"):
            self.assertIn(f"`{key}`", self.read("skills/loc-debug/references/debug.md"))

    def test_the_review_keeps_the_output_and_names_the_file_that_owns_the_failure(self):
        tests = self.read("skills/loc-review/references/review.md").split("## 5. Run all tests", 1)[1].split("\n## ", 1)[0]
        for part in ("scripts/failure_signature.py --record", "its unchanged output", "`signature`", "`known_in`",
                     "no finding"):
            self.assertIn(part, tests)
        self.assertNotIn("leftover.py", tests)  # the review only reports

    def test_the_director_compares_files_and_scope_and_a_new_signature_is_new_work(self):
        run = self.read("skills/loc-director/SKILL.md").split("## 3. Run it", 1)[1].split("\n## ", 1)[0]
        for part in ("`related files`", "`overlap scope`", "another `signature` is a new problem", "`seen again` line is no work"):
            self.assertIn(part, run)

    def test_the_readme_says_who_owns_a_failure_and_when_ci_makes_a_file(self):
        readme = self.read("README.md")
        self.assertNotIn("a failed or timed-out one becomes a `stuck` inbox file", readme)
        for part in ("only a failure that no open file has becomes a `stuck` inbox file", "`failure_signature.py`",
                     "the same failure stays in the one file that has it"):
            self.assertIn(part, readme)


if __name__ == "__main__":
    unittest.main()
