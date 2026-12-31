"""Tests for scripts/commit_plan.py: one commit of the plan's files at the end of a plan."""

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


class CommitPlanTest(unittest.TestCase):
    def setUp(self):
        SCRATCH.mkdir(parents=True, exist_ok=True)
        self.project = Path(tempfile.mkdtemp(dir=SCRATCH))
        self.addCleanup(shutil.rmtree, self.project, True)
        self.git("init", "-q")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.com")
        self.git("config", "core.autocrlf", "false")
        (self.project / ".gitignore").write_text("loc/\n", encoding="utf-8")

    def git(self, *args: str) -> str:
        result = subprocess.run(["git", *args], cwd=self.project, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def write(self, rel: str, text: str) -> None:
        (self.project / rel).parent.mkdir(parents=True, exist_ok=True)
        (self.project / rel).write_text(text, encoding="utf-8")

    def start_plan(self) -> Path:
        """Take the plan's first snapshot and write the state file."""
        out = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "snapshot.py"), "--project", str(self.project)],
                             capture_output=True, text=True, encoding="utf-8")
        state = self.project / "loc" / "state" / "001.json"
        state.parent.mkdir(parents=True, exist_ok=True)
        state.write_text(json.dumps({"milestones": [{"id": "M1", "start": json.loads(out.stdout)["hash"]}]}),
                         encoding="utf-8")
        return state

    def commit(self, *args: str) -> tuple:
        result = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "commit_plan.py"),
                                 "--project", str(self.project), "--state", "loc/state/001.json", *args],
                                capture_output=True, text=True, encoding="utf-8")
        return result.returncode, json.loads(result.stdout)

    def state(self) -> dict:
        return json.loads((self.project / "loc" / "state" / "001.json").read_text(encoding="utf-8"))

    def test_commits_only_the_plans_files(self):
        self.write("app.py", "x = 1\n")
        self.write("notes.txt", "a\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "chore: start")
        self.write("notes.txt", "a\nthe user's own edit\n")
        self.start_plan()
        self.write("app.py", "x = 2\n")
        self.write("new.py", "y = 1\n")
        self.write("loc/inbox/001-plan-x.md", "# plan\n")
        code, out = self.commit("--message", "feat(app): change x")
        self.assertEqual(code, 0, out)
        self.assertEqual(sorted(out["files"]), ["app.py", "new.py"])
        self.assertEqual(self.git("show", "--name-only", "--format=", "HEAD").splitlines(), ["app.py", "new.py"])
        self.assertEqual(self.git("status", "--porcelain"), "M notes.txt")
        self.assertEqual(self.state()["commit"], self.git("rev-parse", "HEAD"))

    def test_unmet_criteria_go_into_the_commit_body(self):
        # 029 #5: a plan closed with unmet criteria says which in its commit.
        self.write("app.py", "x = 1\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "chore: start")
        self.start_plan()
        self.write("app.py", "x = 2\n")
        code, out = self.commit("--message", "feat: two", "--unmet", "AC-03, AC-05")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.git("log", "-1", "--format=%s"), "feat: two")
        self.assertEqual(self.git("log", "-1", "--format=%b").strip(), "Unmet: AC-03, AC-05")

    def changed_plan(self, verdict: bool = None) -> None:
        """A plan that changed `app.py`, with loc-qa's verdict in its state file."""
        self.write("app.py", "x = 1\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "chore: start")
        state = self.start_plan()
        self.write("app.py", "x = 2\n")
        if verdict is not None:
            data = self.state()
            data["gates"] = {"qa": {"rounds": 6, "passed": verdict}}
            state.write_text(json.dumps(data), encoding="utf-8")

    HOT = ("loc/inbox/008-U-user-plan-001.md", "loc/inbox/009-U-question-separator.md")

    def test_a_not_approved_checkpoint_names_every_criterion_and_hot_file(self):  # 035 B-12, PRD 4.3.9
        self.changed_plan(verdict=False)
        for path in self.HOT:
            self.write(path, "# x\n")
        code, out = self.commit("--message", "NOT APPROVED: feat(app): change x", "--unmet", "AC-03,AC-05",
                                "--hot", self.HOT[0], "--hot", self.HOT[1])
        self.assertEqual(code, 0, out)
        self.assertEqual(self.git("log", "-1", "--format=%s"), "NOT APPROVED: feat(app): change x")
        body = self.git("log", "-1", "--format=%b")
        self.assertIn("Unmet: AC-03, AC-05", body)
        self.assertIn("Hot files: " + ", ".join(self.HOT), body)
        self.assertEqual(self.git("show", "--name-only", "--format=", "HEAD").splitlines(), ["app.py"])
        self.assertEqual(self.state()["commit"], self.git("rev-parse", "HEAD"))

    def test_the_subject_follows_the_verdict_and_hot_files_exist(self):
        self.changed_plan(verdict=False)
        head = self.git("rev-parse", "HEAD")
        for args, expected in (
            (("--message", "feat: two"), "NOT APPROVED: "),
            (("--message", "NOT APPROVED feat: two"), "Conventional Commits"),
            (("--message", "not approved: feat: two"), "Conventional Commits"),
            (("--message", "NOT APPROVED: two"), "Conventional Commits"),
            (("--message", "NOT APPROVED: feat: two", "--hot", "loc/inbox/077-stuck-gone.md"), "077-stuck-gone.md"),
        ):
            code, out = self.commit(*args)
            self.assertEqual(code, 1, (args, out))
            self.assertIn(expected, out["error"])
            self.assertNotIn("commit", self.state())
        data = {**self.state(), "gates": {"qa": {"rounds": 1, "passed": True}}}
        self.write("loc/state/001.json", json.dumps(data))
        code, out = self.commit("--message", "NOT APPROVED: feat: two")
        self.assertEqual(code, 1, out)
        self.assertEqual(self.git("rev-parse", "HEAD"), head)

    def test_a_refused_commit_is_recorded_and_never_tried_again(self):  # 035 B-12, PRD 4.3.9
        self.changed_plan()
        head = self.git("rev-parse", "HEAD")
        hook = self.project / ".git" / "hooks" / "pre-commit"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text("#!/bin/sh\necho tried >> .git/tries\necho 'lint: app.py:1' >&2\necho 'fix it first' >&2\nexit 1\n",
                        encoding="utf-8", newline="\n")
        hook.chmod(0o755)
        inbox = sorted((self.project / "loc").rglob("*.md"))
        code, out = self.commit("--message", "feat: two")
        self.assertEqual((code, out["ok"], out["uncommitted"]), (2, False, ["app.py"]), out)
        self.assertNotIn("commit", out)
        self.assertRegex(self.state()["commit"], r"\Afailed: .*lint: app\.py:1 fix it first\Z")
        again, out = self.commit("--message", "feat: two")
        self.assertEqual((again, out["ok"], out["uncommitted"]), (2, False, ["app.py"]), out)
        self.assertEqual((self.project / ".git" / "tries").read_text(encoding="utf-8").split(), ["tried"])
        self.assertEqual(self.git("rev-parse", "HEAD"), head)
        self.assertIn("app.py", self.git("status", "--porcelain"))
        self.assertEqual(sorted((self.project / "loc").rglob("*.md")), inbox)

    def test_a_git_error_is_recorded_as_a_failure(self):
        self.changed_plan()
        head = self.git("rev-parse", "HEAD")
        (self.project / ".git" / "index.lock").write_text("", encoding="utf-8")
        code, out = self.commit("--message", "feat: two")
        self.assertEqual((code, out["ok"], out["uncommitted"]), (2, False, ["app.py"]), out)
        self.assertRegex(self.state()["commit"], r"\Afailed: [^\n]*index\.lock")
        self.assertEqual(self.git("rev-parse", "HEAD"), head)

    def test_a_plan_longer_than_the_command_line(self):
        # Windows caps a command line at 32767 characters; the paths go to git on stdin.
        self.write("app.py", "x = 1\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "chore: start")
        self.start_plan()
        names = [f"src/{i:03d}_" + "a" * 110 + ".py" for i in range(350)]
        for name in names:
            self.write(name, "x = 1\n")
        self.assertGreater(sum(len(name) + 1 for name in names), 32767)
        code, out = self.commit("--message", "feat(app): many files", "--add", "src")
        self.assertEqual(code, 0, out)
        self.assertEqual(len(self.git("show", "--name-only", "--format=", "HEAD").splitlines()), 350)

    def test_a_renamed_file_commits_its_deletion(self):
        self.write("old.py", "x = 1\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "chore: start")
        self.start_plan()
        (self.project / "old.py").rename(self.project / "new.py")
        code, out = self.commit("--message", "refactor(app): rename old to new")
        self.assertEqual(code, 0, out)
        self.assertEqual(sorted(out["files"]), ["new.py", "old.py"])
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_changes_already_committed_during_the_plan(self):
        self.write("app.py", "x = 1\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "chore: start")
        self.start_plan()
        self.write("app.py", "x = 2\n")
        self.git("commit", "-q", "-am", "feat(app): the user committed it")
        code, out = self.commit("--message", "feat(app): change x")
        self.assertEqual(code, 0, out)
        self.assertEqual((out["commit"], out["already"]), (self.git("rev-parse", "HEAD"), True))

    def test_an_untracked_file_the_plan_renamed(self):
        # The start snapshot holds untracked files; with --no-renames the old path is listed too.
        self.write("app.py", "x = 1\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "chore: start")
        self.write("notes.txt", "n\n")
        self.start_plan()
        (self.project / "notes.txt").rename(self.project / "docs.txt")
        code, out = self.commit("--message", "docs: rename notes")
        self.assertEqual(code, 0, out)
        self.assertEqual(out["files"], ["docs.txt"])

    def test_new_directory_needs_a_decision(self):
        self.write("app.py", "x = 1\n")
        self.write("src/kb/store.py", "s = 1\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "chore: start")
        self.start_plan()
        self.write("app.py", "x = 2\n")
        self.write("src/kb/sources.py", "r = 1\n")
        self.write("data/knowledge.jsonl", "{}\n")
        self.write("data/raw/thread.md", "# thread\n")
        code, out = self.commit("--message", "feat(kb): sources")
        self.assertEqual(code, 1, out)
        self.assertIn("data", out["error"])
        self.assertIn("--leave", out["error"])
        self.assertEqual(self.git("log", "--format=%s"), "chore: start")
        code, out = self.commit("--message", "feat(kb): sources", "--leave", "data")
        self.assertEqual(code, 0, out)
        self.assertEqual(sorted(out["files"]), ["app.py", "src/kb/sources.py"])
        self.assertEqual(sorted(out["left"]), ["data/knowledge.jsonl", "data/raw/thread.md"])
        self.assertTrue((self.project / "data" / "knowledge.jsonl").is_file())
        self.assertEqual(self.git("status", "--porcelain"), "?? data/")

    def test_new_directory_added_on_request(self):
        self.write("app.py", "x = 1\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "chore: start")
        self.start_plan()
        self.write("tests/test_app.py", "t = 1\n")
        code, out = self.commit("--message", "test: add tests", "--add", "tests")
        self.assertEqual(code, 0, out)
        self.assertEqual(out["files"], ["tests/test_app.py"])

    def test_first_commit_in_an_empty_repository(self):
        self.start_plan()
        self.write("page.html", "<p>hi</p>\n")
        code, out = self.commit("--message", "feat: add the page")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.git("log", "--format=%s"), "feat: add the page")
        self.assertIn("page.html", self.git("show", "--name-only", "--format=", "HEAD"))

    def test_rejects_a_bad_message(self):
        self.start_plan()
        self.write("page.html", "<p>hi</p>\n")
        for message in ("added the page", "feat: add the page\n\nCo-authored-by: Claude <x@y>",
                        "feat: add the page written by Claude", "fix: AI generated fix"):
            with self.subTest(message=message):
                code, out = self.commit("--message", message)
                self.assertEqual(code, 1, out)
        result = subprocess.run(["git", "rev-parse", "--verify", "-q", "HEAD"], cwd=self.project, capture_output=True)
        self.assertNotEqual(result.returncode, 0, "nothing may be committed")
        self.assertNotIn("commit", self.state())

    def test_the_name_of_a_file_is_no_mention_of_ai(self):
        self.write("CLAUDE.md", "# rules\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "chore: start")
        self.start_plan()
        self.write("CLAUDE.md", "# rules\n- one\n")
        code, out = self.commit("--message", "docs: add a rule to CLAUDE.md")
        self.assertEqual(code, 0, out)

    def test_nothing_to_commit_and_skip(self):
        self.start_plan()
        self.write("loc/MEMORY.md", "# Dziennik\n")
        code, out = self.commit("--message", "docs: plan notes")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.state()["commit"], "none")
        code, out = self.commit("--skip", "CLAUDE.md: the user commits")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.state()["commit"], "skipped: CLAUDE.md: the user commits")


if __name__ == "__main__":
    unittest.main()
