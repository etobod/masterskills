"""The `U` marker: an inbox file that waits for the user carries `U` right after its number."""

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


def project(test: unittest.TestCase) -> Path:
    SCRATCH.mkdir(parents=True, exist_ok=True)
    path = Path(tempfile.mkdtemp(dir=SCRATCH))
    test.addCleanup(shutil.rmtree, path, True)
    (path / "loc" / "inbox" / "done").mkdir(parents=True)
    return path


def run(script: str, *args: str, cwd: Path) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
    return subprocess.run([sys.executable, "-B", str(ROOT / script), *args], capture_output=True,
                          text=True, encoding="utf-8", cwd=cwd, env=env)


def create(cwd: Path, kind: str, *extra: str) -> subprocess.CompletedProcess:
    return run("scripts/next_number.py", "--project", str(cwd), "--type", kind, "--slug", "x", "--title", "X",
               "--by", "test", *extra, cwd=cwd)


class NextNumberTest(unittest.TestCase):
    def test_question_and_brainstorm_wait_for_the_user(self):
        cwd = project(self)
        self.assertEqual(json.loads(create(cwd, "question").stdout)["path"], "loc/inbox/001-U-question-x.md")
        self.assertEqual(json.loads(create(cwd, "brainstorm").stdout)["path"], "loc/inbox/002-U-brainstorm-x.md")
        self.assertEqual(json.loads(create(cwd, "deferred").stdout)["path"], "loc/inbox/003-deferred-x.md")
        self.assertEqual(json.loads(create(cwd, "plan").stdout)["path"], "loc/inbox/004-plan-x.md")

    def test_no_other_type_can_be_marked(self):
        cwd = project(self)
        for kind in ("deferred", "review", "stuck", "plan"):
            self.assertNotEqual(create(cwd, kind, "--user").returncode, 0, kind)
        self.assertEqual(list((cwd / "loc" / "inbox").glob("*.md")), [])

    def test_two_questions_are_two_files(self):
        cwd = project(self)
        self.assertNotEqual(*(json.loads(create(cwd, "question").stdout)["path"] for _ in range(2)))


class OneBrainstormTest(unittest.TestCase):
    def files(self, cwd):
        return sorted(path.name for path in (cwd / "loc" / "inbox").glob("*.md"))

    def test_a_second_one_is_refused_and_the_first_named(self):
        cwd = project(self)
        name = "004-U-brainstorm-look.md"
        (cwd / "loc" / "inbox" / name).write_text("# 004\n\n**Status:** open\n", encoding="utf-8")
        result = create(cwd, "brainstorm")
        self.assertEqual(result.returncode, 1, name)
        self.assertEqual(json.loads(result.stdout)["path"], f"loc/inbox/{name}")
        self.assertEqual(self.files(cwd), [name])

    def test_a_new_one_after_the_user_approved_the_first(self):
        cwd = project(self)
        inbox = cwd / "loc" / "inbox"
        (inbox / "004-brainstorm-look.md").write_text("# 004\n\n**Status:** approved 2026-01-02\n", encoding="utf-8")
        self.assertEqual(json.loads(create(cwd, "brainstorm").stdout)["path"], "loc/inbox/005-U-brainstorm-x.md")
        # The approved one cannot be opened again beside the new open one.
        result = run("scripts/inbox_owner.py", "--project", str(cwd), "--number", "004", "--user", cwd=cwd)
        self.assertEqual(result.returncode, 1)
        self.assertIn("005", json.loads(result.stdout)["error"])
        self.assertTrue((inbox / "004-brainstorm-look.md").is_file())

    def test_other_files_do_not_block_it(self):
        cwd = project(self)
        inbox = cwd / "loc" / "inbox"
        (inbox / "done").mkdir(exist_ok=True)
        (inbox / "done" / "001-brainstorm-old.md").write_text("# 001\n", encoding="utf-8")
        (inbox / "002-plan-1-easy-brainstorm-list.md").write_text("# 002\n", encoding="utf-8")
        self.assertEqual(json.loads(create(cwd, "brainstorm").stdout)["path"], "loc/inbox/003-U-brainstorm-x.md")

    def test_nothing_allows_a_second_open_one(self):
        cwd = project(self)
        create(cwd, "brainstorm")
        self.assertNotEqual(create(cwd, "brainstorm", "--separate", "a new file, please").returncode, 0)
        self.assertEqual(len(self.files(cwd)), 1)

    def test_session_start_says_an_approved_one_waits_for_planning(self):
        cwd = project(self)
        for name, active in (("004-brainstorm-look.md", True), ("005-U-brainstorm-x.md", False), ("006-deferred-y.md", False)):
            (cwd / "loc" / "inbox" / name).write_text(f"# {name[:3]} — X\n", encoding="utf-8")
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(cwd)}
        out = subprocess.run([sys.executable, "-B", str(ROOT / "hooks" / "session_start.py")], input="{}",
                             capture_output=True, text=True, encoding="utf-8", cwd=cwd, env=env)
        text = json.loads(out.stdout)["hookSpecificOutput"]["additionalContext"]
        lines = {line.split("inbox/")[1][:3]: line for line in text.splitlines() if line.startswith("- `loc/inbox/")}
        self.assertEqual({k: "approved, waits for" in v for k, v in lines.items()},
                         {"004": True, "005": False, "006": False})

    def test_a_hidden_one_stands_beside_the_active_one(self):  # 033 AC-59, AC-60
        cwd = project(self)
        active = cwd / "loc" / "inbox" / "004-U-brainstorm-look.md"
        active.write_text("# 004\n", encoding="utf-8")
        out = json.loads(create(cwd, "brainstorm", "--hidden").stdout)
        self.assertEqual(out["path"], "loc/inbox/005-brainstorm-x.md")
        text = (cwd / out["path"]).read_text(encoding="utf-8")
        self.assertRegex(text, r"\*\*Status:\*\* approved \d{4}-\d\d-\d\d")
        self.assertIn("**Hidden:**", text)
        self.assertEqual(active.read_text(encoding="utf-8"), "# 004\n")

    def test_a_cut_run_goes_on_with_its_hidden_one(self):
        cwd = project(self)
        first = json.loads(create(cwd, "brainstorm", "--hidden").stdout)["path"]
        again = create(cwd, "brainstorm", "--hidden")
        self.assertEqual(again.returncode, 1)
        self.assertEqual(json.loads(again.stdout)["path"], first)
        self.assertEqual(create(cwd, "brainstorm", "--hidden", "--new-matter").returncode, 0)
        self.assertEqual(len(self.files(cwd)), 2)

    def test_a_hidden_one_is_never_the_active_one(self):
        cwd = project(self)
        hidden = json.loads(create(cwd, "brainstorm", "--hidden").stdout)["path"]
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(cwd)}
        out = subprocess.run([sys.executable, "-B", str(ROOT / "hooks" / "session_start.py")], input="{}",
                             capture_output=True, text=True, encoding="utf-8", cwd=cwd, env=env)
        text = json.loads(out.stdout)["hookSpecificOutput"]["additionalContext"]
        line = next(line for line in text.splitlines() if line.startswith(f"- `{hidden}`"))
        self.assertNotIn("approved, waits for", line)
        self.assertEqual(create(cwd, "brainstorm").returncode, 0)


class OwnerTest(unittest.TestCase):
    def test_rename_by_number(self):
        cwd = project(self)
        old = cwd / "loc" / "inbox" / "091-U-stuck-x.md"  # an older version could mark any type
        old.write_text("# 091\n", encoding="utf-8")
        result = run("scripts/inbox_owner.py", "--project", str(cwd), "--number", "91", "--director", cwd=cwd)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((cwd / "loc" / "inbox" / "091-stuck-x.md").is_file())
        result = run("scripts/inbox_owner.py", "--project", str(cwd), "--number", "091", "--director", cwd=cwd)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(json.loads(result.stdout)["changed"])
        result = run("scripts/inbox_owner.py", "--project", str(cwd), "--number", "091", "--user", cwd=cwd)
        self.assertEqual(result.returncode, 1)
        self.assertFalse(old.exists())

    def test_a_brainstorm_with_an_unread_code_fact_is_not_handed_over(self):  # 033 B-65
        cwd = project(self)
        path = cwd / "loc" / "inbox" / "093-U-brainstorm-x.md"
        path.write_text("# 093\n\n## Decisions\n- B-01 — show a dot\n", encoding="utf-8")
        args = ("scripts/inbox_owner.py", "--project", str(cwd), "--number", "093")
        result = run(*args, "--director", cwd=cwd)
        self.assertEqual(result.returncode, 1)
        self.assertIn("B-01", json.loads(result.stdout)["error"])
        self.assertTrue(path.is_file())
        path.write_text("# 093\n\n## Decisions\n- B-01 — show a dot (code: none)\n", encoding="utf-8")
        self.assertEqual(run(*args, "--director", cwd=cwd).returncode, 0)
        path.with_name("093-brainstorm-x.md").write_text("# 093\n\n## Decisions\n- B-01 — x\n", encoding="utf-8")
        self.assertEqual(run(*args, "--user", cwd=cwd).returncode, 0)  # back to the user: always

    def test_answered_question_and_user_drop_u_but_unanswered_cannot(self):
        for kind in ("question", "user"):
            with self.subTest(kind=kind):
                cwd = project(self)
                path = cwd / "loc" / "inbox" / f"092-U-{kind}-x.md"
                path.write_text(f"# 092\n\n**Type:** {kind}\n\n## Resolution\n<empty until answered>\n",
                                encoding="utf-8")
                args = ("scripts/inbox_owner.py", "--project", str(cwd), "--number", "092", "--director")
                refused = run(*args, cwd=cwd)
                self.assertEqual(refused.returncode, 1, refused.stdout)
                self.assertIn("no answer", json.loads(refused.stdout)["error"])
                path.write_text(f"# 092\n\n**Type:** {kind}\n\n## Resolution\nYes (2026-12-31)\n",
                                encoding="utf-8")
                result = run(*args, cwd=cwd)
                self.assertEqual(result.returncode, 0, result.stdout)
                answered = path.with_name(f"092-{kind}-x.md")
                self.assertTrue(answered.is_file())
                self.assertFalse(path.exists())
                again = run(*args, cwd=cwd)
                self.assertEqual(again.returncode, 0, again.stdout)
                self.assertFalse(json.loads(again.stdout)["changed"])

    def test_missing_file_fails(self):
        cwd = project(self)
        result = run("scripts/inbox_owner.py", "--project", str(cwd), "--number", "092", "--user", cwd=cwd)
        self.assertEqual(result.returncode, 1)


class SummaryTest(unittest.TestCase):
    def test_user_files_come_first(self):
        cwd = project(self)
        (cwd / "loc" / "inbox" / "001-deferred-a.md").write_text("# 001 — A\n", encoding="utf-8")
        (cwd / "loc" / "inbox" / "002-U-question-b.md").write_text("# 002 — B\n", encoding="utf-8")
        summary = json.loads(run("scripts/inbox_summary.py", "--project", str(cwd), cwd=cwd).stdout)
        items = {item["number"]: item for item in summary["inbox"]}
        self.assertEqual((items["001"]["type"], items["001"]["user"]), ("deferred", False))
        self.assertEqual((items["002"]["type"], items["002"]["user"]), ("question", True))
        hook = subprocess.run([sys.executable, "-B", str(ROOT / "hooks" / "session_start.py")],
                              input=json.dumps({"cwd": str(cwd)}), capture_output=True, text=True, encoding="utf-8",
                              env={**os.environ, "CLAUDE_PROJECT_DIR": str(cwd)})
        text = json.loads(hook.stdout)["hookSpecificOutput"]["additionalContext"]
        self.assertLess(text.index("002-U-question-b.md"), text.index("001-deferred-a.md"))
        self.assertIn("waits for you", text.split("002-U-question-b.md")[1].splitlines()[0])

    def test_question_and_user_ownership_uses_u_and_resolution(self):
        cwd = project(self)
        inbox = cwd / "loc" / "inbox"
        expected = {}
        number = 0
        for kind in ("question", "user"):
            for marked in (False, True):
                for answered in (False, True):
                    number += 1
                    key = f"{number:03d}"
                    marker = "U-" if marked else ""
                    name = f"{key}-{marker}{kind}-x.md"
                    resolution = "Yes (2026-12-31)" if answered else "<empty until answered>\n<!-- still waiting -->"
                    (inbox / name).write_text(f"# {key} — X\n\n## Resolution\n{resolution}\n", encoding="utf-8")
                    expected[key] = marked or not answered
        (inbox / "done" / "009-U-question-old.md").write_text(
            "# 009 — Old\n\n## Interim\nA\n\n## Resolution\nB (2026-01-01)\n", encoding="utf-8")
        summary = json.loads(run("scripts/inbox_summary.py", "--project", str(cwd), cwd=cwd).stdout)
        items = {item["number"]: item for item in summary["inbox"]}
        self.assertEqual({key: items[key]["user"] for key in expected}, expected)
        self.assertNotIn("009", items)

    def test_checks_sheet_is_listed_with_its_title(self):
        cwd = project(self)
        (cwd / "loc" / "inbox" / "003-U-checks.html").write_text(
            "<!doctype html><html><head><title>003 — Manual checks</title></head><body></body></html>\n", encoding="utf-8")
        summary = json.loads(run("scripts/inbox_summary.py", "--project", str(cwd), cwd=cwd).stdout)
        item = {item["number"]: item for item in summary["inbox"]}["003"]
        self.assertEqual((item["type"], item["user"], item["title"]), ("checks", True, "Manual checks"))


class RuleTest(unittest.TestCase):
    def test_rule_three_names_the_marker(self):
        rule = (ROOT / "rules" / "core.md").read_text(encoding="utf-8").split("3. ")[1].split("\n4. ")[0]
        self.assertIn("open work", rule)
        self.assertIn("`U`", rule)

    def test_state_accepts_a_user_stuck_file(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        self.addCleanup(sys.path.remove, str(ROOT / "scripts"))
        import check_state
        self.assertTrue(check_state.STUCK.match("loc/inbox/091-U-stuck-x.md"))


if __name__ == "__main__":
    unittest.main()
