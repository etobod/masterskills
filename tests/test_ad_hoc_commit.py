"""Tests for scripts/ad_hoc_commit.py: the commit the user asks for outside a plan takes every change."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRATCH = ROOT / "tmp" / "scratch" / "tests"


class AdHocCommitTest(unittest.TestCase):
    def setUp(self):
        SCRATCH.mkdir(parents=True, exist_ok=True)
        self.project = Path(tempfile.mkdtemp(dir=SCRATCH))
        self.addCleanup(shutil.rmtree, self.project, True)
        self.git("init", "-q")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.com")
        self.git("config", "core.autocrlf", "false")
        for name in ("staged.txt", "edited.txt", "gone.txt"):
            self.write(name, "a\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "chore: start")
        self.start = self.git("rev-parse", "HEAD")

    def git(self, *args: str) -> str:
        result = subprocess.run(["git", *args], cwd=self.project, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def write(self, rel: str, text: str) -> None:
        (self.project / rel).parent.mkdir(parents=True, exist_ok=True)
        (self.project / rel).write_text(text, encoding="utf-8")

    def hook(self, name: str, body: str) -> None:
        path = self.project / ".git" / "hooks" / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(f"#!/bin/sh\n{body}", encoding="utf-8", newline="\n")
        path.chmod(0o755)

    def commit(self, *args: str, cwd: str = ".") -> tuple:
        result = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "ad_hoc_commit.py"),
                                 "--project", str(self.project / cwd), *args],
                                capture_output=True, text=True, encoding="utf-8")
        return result.returncode, json.loads(result.stdout or "{}")

    def test_takes_every_change_in_one_commit(self):
        self.write("staged.txt", "b\n")
        self.git("add", "staged.txt")
        self.write("edited.txt", "b\n")
        (self.project / "gone.txt").unlink()
        self.write("new dir/data.csv", "1\n")
        self.write("sub/x.txt", "1\n")
        # From a subdirectory too: nothing is left out because of where it runs.
        code, out = self.commit("--message", "feat(app): take it all", cwd="sub")
        self.assertEqual(code, 0, out)
        names = ["edited.txt", "gone.txt", "new dir/data.csv", "staged.txt", "sub/x.txt"]
        self.assertEqual(sorted(out["files"]), names)
        self.assertEqual(sorted(self.git("show", "--no-renames", "--name-only", "--format=", "HEAD").splitlines()), names)
        self.assertEqual(self.git("status", "--porcelain", "--untracked-files=all"), "")
        self.assertEqual(self.git("rev-parse", "HEAD~1"), self.start)
        self.assertEqual(out["commit"], self.git("rev-parse", "HEAD"))

    def test_a_bad_message_changes_nothing(self):
        self.write("edited.txt", "b\n")
        for message in ("changed it", "feat: x\n\nCo-authored-by: A <a@b>", "feat: written by Claude", "fix: AI fix"):
            with self.subTest(message=message):
                code, out = self.commit("--message", message)
                self.assertEqual((code, out.get("ok")), (1, False))
                self.assertEqual(self.git("rev-parse", "HEAD"), self.start)
                self.assertEqual(self.git("diff", "--cached", "--name-only"), "")

    def test_nothing_to_commit_is_no_commit(self):
        code, out = self.commit("--message", "feat: x")
        self.assertEqual((code, out.get("commit")), (0, "none"))
        self.assertEqual(self.git("rev-parse", "HEAD"), self.start)

    def test_a_refused_commit_is_told_and_not_tried_again(self):
        self.hook("pre-commit", "echo try >> .git/tries\necho 'lint failed' >&2\nexit 1\n")
        self.write("edited.txt", "b\n")
        code, out = self.commit("--message", "feat: x")
        self.assertEqual(code, 2)
        self.assertIn("lint failed", out["error"])
        self.assertEqual(out["uncommitted"], ["edited.txt"])
        self.assertEqual((self.project / ".git" / "tries").read_text().split(), ["try"])
        self.assertEqual(self.git("rev-parse", "HEAD"), self.start)

    def test_a_tree_left_dirty_by_a_hook_is_told(self):
        self.hook("post-commit", "echo x > made.txt\n")
        self.write("edited.txt", "b\n")
        code, out = self.commit("--message", "feat: x")
        self.assertEqual((code, out.get("ok")), (2, False))
        self.assertEqual(out["commit"], self.git("rev-parse", "HEAD"))
        self.assertEqual(out["uncommitted"], ["made.txt"])

    def test_conflict_markers_are_never_committed(self):
        self.git("checkout", "-q", "-b", "other")
        self.write("edited.txt", "other\n")
        self.git("commit", "-q", "-am", "feat: other")
        self.git("checkout", "-q", "-")
        self.write("edited.txt", "mine\n")
        self.git("commit", "-q", "-am", "feat: mine")
        subprocess.run(["git", "merge", "other"], cwd=self.project, capture_output=True)
        head = self.git("rev-parse", "HEAD")
        code, out = self.commit("--message", "feat: x")
        self.assertEqual(code, 1)
        self.assertIn("edited.txt", out["error"])
        self.assertEqual(self.git("rev-parse", "HEAD"), head)

    def test_there_is_no_way_to_choose_files(self):
        self.write("edited.txt", "b\n")
        for args in (["--add", "x"], ["--leave", "x"], ["--state", "x"], ["edited.txt"]):
            with self.subTest(args=args):
                self.assertNotEqual(self.commit("--message", "feat: x", *args)[0], 0)
                self.assertEqual(self.git("rev-parse", "HEAD"), self.start)


if __name__ == "__main__":
    unittest.main()
