"""review_run.py: the batches, the checkpoints and the resume of loc-review (035 B-10)."""

import contextlib
import io
import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_scripts import ROOT, run, scratch_dir  # noqa: E402

sys.path.insert(0, str(ROOT / "scripts"))
import lost_report  # noqa: E402
import review_run  # noqa: E402

SCRIPTS = {"review_run.py": review_run, "lost_report.py": lost_report}

FINDING = {"file": "app.py:1", "category": "Non-blocking", "problem": "says hello twice", "fix": "say it once",
           "check": "confirmed"}


class ReviewRunCase(unittest.TestCase):
    def setUp(self):
        self.project = scratch_dir(self)
        self.git("init", "-q")
        for rel in ("loc/inbox/done", "loc/state", "loc/tmp"):
            (self.project / rel).mkdir(parents=True)
        self.write(".gitignore", "loc/\n")

    def git(self, *args: str) -> str:
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=self.project,
                              check=True, capture_output=True, text=True, encoding="utf-8").stdout.strip()

    def commit(self) -> str:
        self.git("add", ".")
        self.git("commit", "-qm", "x")
        return self.git("rev-parse", "HEAD")

    def write(self, rel: str, text: str = "x = 1\n") -> str:
        path = self.project / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return rel

    def fill(self, folder: str, count: int) -> None:
        for i in range(count):
            self.write(f"{folder}m{i:03}.py", f"N = {i}\n")

    def script(self, name: str, *args: str, code: int = 0) -> dict:
        """In this process: a review is some twenty calls, and starting Python for each takes most of the time."""
        out = io.StringIO()
        with patch.object(sys, "argv", [name, "--project", str(self.project), *args]), contextlib.redirect_stdout(out):
            result = SCRIPTS[name].main()
        self.assertEqual(result, code, out.getvalue())
        return json.loads(out.getvalue())

    def call(self, command: str, *args: str, code: int = 0) -> dict:
        extra = ("--run", self.run_file) if command not in ("start", "resume") else ()
        return self.script("review_run.py", command, *extra, *args, code=code)

    def start(self, *scopes: dict, code: int = 0, **more) -> dict:
        spec = {"slug": "x", "level": "high", "source": "whole product",
                "scopes": [{"requirements": "CLAUDE.md", **scope} for scope in scopes], **more}
        self.write("loc/tmp/scopes.json", json.dumps(spec))
        out = self.call("start", "--scopes", "loc/tmp/scopes.json", code=code)
        self.run_file = out.get("run")
        return out

    def data(self) -> dict:
        return json.loads((self.project / self.run_file).read_text(encoding="utf-8"))

    def batches(self) -> list:
        return [part for part in self.data()["parts"] if part["kind"] == "batch"]

    def done(self, check: str, *findings: dict, code: int = 0) -> dict:
        self.write("loc/tmp/findings.json", json.dumps(list(findings)))
        return self.call("done", "--check", check, "--findings", "loc/tmp/findings.json", code=code)

    def lose(self, task: str, role: str) -> None:
        """The whole 3+3 of core rule 6a, recorded in the run file."""
        args = ("--store", self.run_file, "--task", task)
        for attempt in range(7):
            out = self.script("lost_report.py", "report", *args, "--role", role, "--agent", "a1")
            if out["next"] == "assess":
                self.script("lost_report.py", "ruling", *args, "--continue", "answer shorter")
        self.assertEqual(out["next"], "failed_round")

    def judge(self, *lines: tuple, code: int = 0) -> dict:
        self.write("loc/tmp/verdicts.json", json.dumps([{"id": i, "line": line} for i, line in lines]))
        return self.call("judge", "--verdicts", "loc/tmp/verdicts.json", code=code)

    def reviews(self, folder: str = "loc/inbox") -> list:
        return sorted(path.name for path in (self.project / folder).glob("*-review-*.md"))

    def text(self, rel: str) -> str:
        return (self.project / rel).read_text(encoding="utf-8")


class BatchTest(ReviewRunCase):
    def covered(self) -> list:
        return sorted(name for part in self.batches() for name in part["files"])

    def test_150_files_are_one_review_and_151_are_batches_by_top_level_directory(self):
        self.fill("a/", 100)
        self.fill("b/", 49)  # with .gitignore: 150
        self.commit()
        out = self.start({"name": "product", "from": "empty"})
        self.assertEqual((out["scopes"][0]["selected"], out["scopes"][0]["batches"]), (150, 1))
        self.write("b/last.py")
        self.commit()
        self.start({"name": "product", "from": "empty"})
        self.assertEqual([(part["directory"], len(part["files"])) for part in self.batches()],
                         [(".", 1), ("a/", 100), ("b/", 50)])

    def test_a_large_directory_is_split_by_subdirectory_then_into_file_lists(self):
        self.fill("src/deep/one/", 120)
        self.fill("src/deep/two/", 310)
        self.fill("src/deep/", 5)
        self.commit()
        self.start({"name": "product", "from": "empty"})
        self.assertEqual([(part["directory"], len(part["files"])) for part in self.batches()],
                         [(".", 1), ("src/deep/", 5), ("src/deep/one/", 120), ("src/deep/two/", 150),
                          ("src/deep/two/", 150), ("src/deep/two/", 10)])
        selected = self.git("ls-files").splitlines()
        self.assertEqual(self.covered(), sorted(selected))  # every file exactly once
        for part in self.batches():
            diff = self.text(part["diff"])
            self.assertEqual(diff.count("diff --git "), len(part["files"]), part["id"])

    def test_the_manifest_is_the_same_each_time(self):
        self.fill("a/", 160)
        self.commit()
        self.start({"name": "product", "from": "empty"})
        first = [(p["id"], p["files"]) for p in self.batches()]
        self.start({"name": "product", "from": "empty"}, level="low")  # another level: a new run
        self.assertEqual([(p["id"], p["files"]) for p in self.batches()], first)

    def test_no_selected_file_disappears(self):
        self.write("app.py")
        self.write("package-lock.json", "{}\n")
        self.write("big.txt", "words\n" * 30000)
        self.write("big.bin", "")
        (self.project / "big.bin").write_bytes(b"\0" * 200000)
        self.commit()
        self.start({"name": "product", "from": "empty"})
        part = self.batches()[0]
        self.assertEqual(part["large"], ["big.txt"])  # read in parts, a check of its own
        self.assertIn("product-01/large-files", [check["id"] for check in part["checks"]])
        self.assertEqual({item["file"]: item["reason"] for item in part["by_rule"]},
                         {"package-lock.json": "lock file", "big.bin": "binary"})
        self.assertEqual(sorted(part["files"] + part["large"] + [i["file"] for i in part["by_rule"]]),
                         sorted(self.git("ls-files").splitlines()))

    def test_a_file_named_by_the_user_is_read_whatever_it_is(self):
        self.write("package-lock.json", "{}\n")
        self.commit()
        out = self.start({"name": "files", "from": "empty", "paths": ["package-lock.json", "gone.py"]})
        self.assertEqual(self.batches()[0]["large"], ["package-lock.json"])
        self.assertEqual(out["scopes"][0]["unmatched"], ["gone.py"])

    def test_exclude_comes_before_the_manifest(self):
        self.write("app.py")
        self.write("tests/test_app.py")
        self.commit()
        self.start({"name": "product", "from": "empty", "exclude": ["tests", ".gitignore"]},
                   {"name": "tests", "from": "empty", "paths": ["tests"]})
        self.assertEqual([part["files"] for part in self.batches()], [["app.py"], ["tests/test_app.py"]])
        self.assertEqual(len({part["diff"] for part in self.batches()}), 2)


class ScopeTest(ReviewRunCase):
    def test_an_empty_scope_does_not_stop_the_others(self):
        self.write("app.py")
        self.commit()
        out = self.start({"name": "changes", "from": "HEAD"}, {"name": "product", "from": "empty"})
        self.assertEqual([scope["empty"] for scope in out["scopes"]], [True, False])
        self.assertEqual(out["status"], "ready")
        self.assertEqual(len(self.batches()), 1)

    def test_all_scopes_empty_stop_without_a_run_or_a_file(self):
        self.write("app.py")
        self.commit()
        out = self.start({"name": "changes", "from": "HEAD"}, {"name": "patterns"})  # no loc/PATTERNS.md
        self.assertEqual(out["status"], "stopped: empty scope")
        self.assertNotIn("run", out)
        self.assertEqual(self.reviews(), [])
        self.assertFalse((self.project / "loc" / "state" / "review").exists())
        self.assertNotIn("no findings", json.dumps(out))

    def test_scopes_without_a_diff_run_on_a_clean_tree(self):
        self.write("app.py")
        self.commit()
        self.start({"name": "walkthroughs"}, {"name": "run-tests"})
        self.assertEqual([check["id"] for part in self.data()["parts"] for check in part["checks"]],
                         ["walkthroughs/researcher", "walkthroughs/rubber-duck", "run-tests/layers"])

    def test_a_finished_plan_is_reviewed_from_its_own_record(self):
        self.write("app.py")
        start = self.commit()
        self.write("feature.py")
        commit = self.commit()
        self.write("later.py")  # another plan's work
        state = {"milestones": [{"id": "M1", "start": start, "end": commit}], "phase": "done", "commit": commit}
        self.write("loc/state/018.json", json.dumps(state))
        self.start({"name": "plan-018", "plan": "018"})
        self.assertEqual(self.batches()[0]["files"], ["feature.py"])
        state["milestones"][0]["start"] = "0" * 40  # git removed the snapshot: the commit is still there
        self.write("loc/state/018.json", json.dumps(state))
        self.start({"name": "plan-018", "plan": "018"}, source="plan 018 again")
        self.assertEqual(self.batches()[0]["files"], ["feature.py"])
        state.update(phase="qa", commit=None)
        state["milestones"][0].update(start=start)
        self.write("loc/state/018.json", json.dumps(state))
        self.start({"name": "plan-018", "plan": "018"}, source="a plan still running")
        self.assertEqual(self.batches()[0]["files"], ["feature.py", "later.py"])

    def test_the_command_runs_as_the_skill_calls_it(self):
        self.write("app.py")
        self.commit()
        self.write("loc/tmp/scopes.json", json.dumps({"slug": "x", "level": "low", "source": "p", "scopes": [
            {"name": "product", "from": "empty", "requirements": "\u017c\u00f3\u0142w"}]}))
        out = run("review_run.py", "start", "--scopes", "loc/tmp/scopes.json", cwd=self.project)
        self.assertEqual(json.loads(out.stdout)["run"], "loc/state/review/x.json", out.stderr)

    def test_a_wrong_scope_file_is_refused(self):
        for scopes in ([], [{"name": "a", "requirements": ""}], [{"name": "../a", "from": "empty"}],
                       [{"name": "a"}], [{"name": "a", "from": "empty"}] * 2, [{"name": "a", "from": "no-such-rev"}]):
            with self.subTest(scopes):
                self.assertIn("error", self.start(*scopes, code=1))


class CheckpointTest(ReviewRunCase):
    def setUp(self):
        super().setUp()
        self.fill("a/", 100)
        self.fill("b/", 100)
        self.write("app.py")
        self.commit()
        self.start({"name": "product", "from": "empty"})

    def first(self) -> None:
        self.done("product-01/rubber-duck", FINDING)
        self.done("product-01/code-review")

    def test_a_batch_is_saved_before_the_next_one_starts(self):
        out = self.call("next")
        self.assertIn("product-01/rubber-duck", out["next_action"])
        self.assertNotIn("product-02", out["next_action"])
        self.assertIn("product-01", self.done("product-02/rubber-duck", code=1)["error"])
        self.first()
        self.assertIn("product-02/rubber-duck", self.call("next")["next_action"])

    def test_a_finished_check_is_not_done_twice(self):
        self.first()
        self.assertIn("done already", self.done("product-01/rubber-duck", FINDING, code=1)["error"])
        self.assertEqual(len(self.data()["findings"]), 1)

    def test_an_interrupted_run_goes_on_at_the_first_unfinished_batch(self):
        self.first()
        out = self.start({"name": "product", "from": "empty"})
        self.assertEqual(out["status"], "continue")
        self.assertIn("product-02/rubber-duck", out["next_action"])
        self.assertEqual(len(self.data()["findings"]), 1)

    def test_an_interrupted_run_of_changed_code_starts_anew(self):
        self.first()
        self.write("app.py", "x = 2\n")
        out = self.start({"name": "product", "from": "empty"})
        self.assertEqual(out["status"], "ready")
        self.assertEqual(self.data()["findings"], [])

    def test_the_shared_checks_are_there_once(self):
        ids = [check["id"] for part in self.data()["parts"] for check in part["checks"]]
        self.assertEqual(ids.count("shared/invariants-patterns"), 1)

    def test_findings_are_complete_or_refused(self):
        for change in ({"check": "maybe"}, {"category": "Bad"}, {"file": ""}, {"problem": ""}):
            self.assertIn("error", self.done("product-01/rubber-duck", {**FINDING, **change}, code=1))
        self.assertIn("error", self.call("done", "--check", "product-01/rubber-duck", code=1))
        self.assertEqual(self.data()["findings"], [])


class OneBatchCase(ReviewRunCase):
    """app.py alone: rubber-duck, code-review and the shared check."""

    def setUp(self):
        super().setUp()
        self.write("app.py", "print('hello')\n")
        self.commit()
        self.start({"name": "product", "from": "empty"})

    def finish(self, code: int = 0) -> dict:
        return self.call("finish", "--title", "The product", code=code)


class JudgeTest(OneBatchCase):
    def test_duplicates_are_merged_before_the_judge_and_every_finding_gets_its_word(self):
        self.done("product-01/rubber-duck", FINDING)
        self.assertIn("error", self.judge(("F1", "Judge: fix — real"), code=1))  # code-review is not back yet
        self.done("product-01/code-review", FINDING, {**FINDING, "check": "rejected", "why": "it does not"},
                  {**FINDING, "category": "Suggestion"}, {**FINDING, "category": "Unrealistic"})
        self.done("shared/invariants-patterns")
        self.call("merge", "--into", "F1", "--from", "F2")
        self.assertIn("F1, F3, F4, F5", self.call("next")["next_action"])
        self.assertIn("F5", self.finish(code=1)["error"])
        self.judge(("F1", "Judge: fix — real"), ("F3", "Judge: enough — rejected"), ("F4", "Judge: enough — minor"),
                   ("F5", "Judge: enough — nobody writes it"))
        text = self.text(self.finish()["path"])
        self.assertIn("- **[Non-blocking]** `app.py:1` — says hello twice → say it once [rubber-duck] [code-review] "
                      "Judge: fix — real", text)
        self.assertEqual(text.count("\n- **["), 4)
        self.assertIn("(rejected: it does not)", text)  # the reader sees what the code did not confirm

    def test_a_verdict_is_given_once(self):
        self.done("product-01/rubber-duck", FINDING)
        self.done("product-01/code-review")
        self.done("shared/invariants-patterns")
        self.judge(("F1", "Judge: fix — real"))
        self.assertIn("already", self.judge(("F1", "Judge: enough — no"), code=1)["error"])

    def test_a_question_is_settled_before_it_ends_a_finding(self):
        self.done("product-01/rubber-duck", FINDING)
        self.done("product-01/code-review")
        self.done("shared/invariants-patterns")
        for line in ("Judge: question — which one", "Judge: challenges D-03 — it is slow", "fix"):
            self.assertIn("error", self.judge(("F1", line), code=1))
        self.judge(("F1", "Judge: question — which one; settled: loc/inbox/044-U-question-greeting.md"))
        self.assertIn("044-U-question", self.text(self.finish()["path"]))


class TerminalTest(OneBatchCase):
    def clean(self) -> None:
        for check in ("product-01/rubber-duck", "product-01/code-review", "shared/invariants-patterns"):
            self.done(check)

    def lose_code_review(self) -> None:
        self.done("product-01/rubber-duck")
        self.lose("product-01/code-review", "code-review")
        self.done("shared/invariants-patterns")

    def test_a_clean_complete_review_makes_no_file(self):
        self.clean()
        out = self.finish()
        self.assertEqual(out["status"], "done — no findings")
        self.assertNotIn("path", out)
        self.assertEqual(self.reviews() + self.reviews("loc/inbox/done"), [])

    def test_a_finished_run_takes_nothing_more(self):
        self.clean()
        self.finish()
        before = self.data()
        for call in (lambda: self.call("add", "--check", "shared/late", code=1), lambda: self.finish(code=1)):
            self.assertIn("the run is finished", call()["error"])
            self.assertEqual(self.data(), before)

    def test_only_rejected_or_unrealistic_findings_that_are_enough_make_no_file(self):
        self.done("product-01/rubber-duck", {**FINDING, "check": "rejected", "why": "no"})
        self.done("product-01/code-review")
        self.done("shared/invariants-patterns")
        self.judge(("F1", "Judge: enough — it does not"))
        self.assertEqual(self.finish()["status"], "done — no findings")
        self.assertEqual(self.reviews(), [])

    def test_findings_and_whole_coverage_are_done(self):
        self.done("product-01/rubber-duck", FINDING)
        self.done("product-01/code-review")
        self.done("shared/invariants-patterns")
        self.judge(("F1", "Judge: fix — real"))
        text = self.text(self.finish()["path"])
        self.assertIn("**Status:** done\n", text)
        self.assertNotIn("## Missing coverage", text)
        self.assertNotIn("<", text.split("## Scope", 1)[1].split("## Resolution")[0])  # no placeholder left
        self.assertEqual(len(self.reviews()), 1)

    def test_an_unfinished_check_cannot_be_passed_over(self):
        self.done("product-01/rubber-duck")
        self.assertIn("product-01/code-review", self.finish(code=1)["error"])
        self.assertIn("lost_report.py", self.call("missing", "--check", "product-01/code-review", "--error", "slow",
                                                  code=1)["error"])

    def test_a_lost_critic_is_incomplete_also_with_no_findings(self):
        self.lose_code_review()
        out = self.finish()
        self.assertEqual(out["status"], "incomplete")
        text = self.text(out["path"])
        self.assertIn("**Status:** incomplete\n", text)
        self.assertNotIn("no findings", text.lower())
        self.assertIn("level: high", text)
        missing = text.split("## Missing coverage", 1)[1].split("\n## ", 1)[0]
        for part in ("code-review", "product-01", "product-01/rubber-duck", "last error: empty answer", "attempts 0:",
                     "Next action:", self.run_file):
            self.assertIn(part, missing)

    def test_resume_runs_only_what_is_missing_and_keeps_the_number(self):
        self.lose_code_review()
        path = self.finish()["path"]
        number = Path(path).name.split("-")[0]
        text = self.text(path).replace("## Resolution\n", "## Resolution\nthe user's words\n")
        self.write(path, text)
        self.write("app.py", "print('changed since')\n")  # the review stays about what it was started for
        out = self.call("resume", "--review", number)
        self.run_file = out["run"]
        self.assertEqual(out["level"], "high")
        self.assertIn("product-01/code-review", out["next_action"])
        self.assertIn("--resumed", out["next_action"])
        self.assertNotIn("rubber-duck", out["next_action"])
        self.assertIn("done already", self.done("product-01/rubber-duck", code=1)["error"])
        self.done("product-01/code-review", FINDING)
        self.judge(("F1", "Judge: fix — real"))
        self.assertEqual(self.finish()["path"], path)
        text = self.text(path)
        self.assertIn("**Status:** done\n", text)
        self.assertNotIn("Missing coverage", text)
        self.assertIn("the user's words", text)
        self.assertEqual(len(self.reviews()), 1)
        self.assertIn("nothing is missing", self.call("resume", "--review", number, code=1)["error"])

    def test_a_resumed_review_without_findings_is_archived(self):
        self.lose_code_review()
        number = Path(self.finish()["path"]).name.split("-")[0]
        self.call("resume", "--review", number)
        self.done("product-01/code-review")
        out = self.finish()
        self.assertEqual(self.reviews(), [])
        self.assertEqual(self.reviews("loc/inbox/done"), [Path(out["path"]).name])
        self.assertIn("**Status:** done — no findings\n", self.text(out["path"]))

    def test_a_lost_judge_keeps_the_findings_and_their_verdicts(self):
        self.done("product-01/rubber-duck", FINDING, {**FINDING, "file": "app.py:2"})
        self.done("product-01/code-review")
        self.done("shared/invariants-patterns")
        self.judge(("F1", "Judge: fix — real"))
        self.lose("judge", "judge")
        out = self.finish()
        self.assertEqual(out["status"], "incomplete")
        text = self.text(out["path"])
        self.assertIn("Judge: fix — real", text)
        self.assertIn("Judge: no verdict yet", text)
        self.call("resume", "--review", Path(out["path"]).name.split("-")[0])
        self.assertIn("F2", self.call("next")["next_action"])
        self.assertNotIn("F1", self.call("next")["next_action"])

    def test_a_new_review_beside_an_incomplete_one_has_its_own_run(self):
        self.lose_code_review()
        self.finish()
        old = self.run_file
        self.assertEqual(self.start({"name": "product", "from": "empty"})["status"], "ready")
        self.assertNotEqual(self.run_file, old)

    def test_a_review_without_a_saved_run_is_refused(self):
        self.write("loc/inbox/007-review-old.md", "# 007 — Old\n\n**Status:** incomplete\n")
        self.assertIn("no saved run", self.call("resume", "--review", "007", code=1)["error"])


class LayersTest(ReviewRunCase):
    def setUp(self):
        super().setUp()
        self.write("app.py")
        self.commit()
        self.start({"name": "run-tests"})

    def test_a_failing_test_is_a_finding_and_a_layer_without_a_result_is_missing(self):
        for layer in ("unit", "e2e"):
            self.call("add", "--check", f"run-tests/{layer}")
        self.done("run-tests/layers")
        self.done("run-tests/unit", FINDING)
        self.call("missing", "--check", "run-tests/e2e", "--error", "zero tests")
        self.judge(("F1", "Judge: fix — real"))
        out = self.finish()
        self.assertEqual(out["status"], "incomplete")
        text = self.text(out["path"])
        self.assertIn("[tests] Judge: fix", text)
        missing = text.split("## Missing coverage", 1)[1]
        self.assertIn("run-tests/e2e", missing)
        self.assertIn("zero tests", missing)
        self.assertIn("run-tests/unit", missing.split("Covered:", 1)[1].splitlines()[0])

    def finish(self) -> dict:
        return self.call("finish", "--title", "Tests")

    def test_no_layer_is_never_a_clean_result(self):
        self.assertIn("no layer", self.done("run-tests/layers", code=1)["error"])

    def test_a_layer_is_there_once(self):
        self.call("add", "--check", "run-tests/unit")
        self.assertIn("error", self.call("add", "--check", "run-tests/unit", code=1))


if __name__ == "__main__":
    unittest.main()
