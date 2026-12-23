"""The `loc-eval` skill: it fetches what the user names, and its directory belongs to it alone."""

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "loc-eval" / "SKILL.md"
sys.path.insert(0, str(ROOT / "scripts"))

from init_project import PLUGIN_SKILLS, is_eval  # noqa: E402


class EvalSkillTest(unittest.TestCase):
    def test_every_skill_is_known_to_the_gate(self):
        self.assertEqual(sorted(p.parent.name for p in (ROOT / "skills").glob("*/SKILL.md")), sorted(PLUGIN_SKILLS))

    def test_only_the_user_starts_it(self):
        self.assertRegex(SKILL.read_text(encoding="utf-8"), r"(?m)^disable-model-invocation: true$")
        for path in [*(ROOT / "skills").glob("*/**/*.md"), *(ROOT / "agents").glob("*.md"), *(ROOT / "rules").glob("*.md")]:
            if path != SKILL and path.name != "format.md":
                self.assertNotIn("loc-eval", path.read_text(encoding="utf-8"), path)

    def test_it_says_nothing_about_the_content(self):
        text = SKILL.read_text(encoding="utf-8")
        self.assertNotRegex(text, r"(?i)hidden|criteri|judg|verdict|score|benchmark|run\.py|--\w+ (?:claude|opencode)")
        self.assertEqual(set(re.findall(r"github\.com/([^`\")\s]+)", text)), {"<owner>/<name>"})


class EvalDirectoryTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.here = Path(temp.name)
        (self.here / "fetched" / ".git").mkdir(parents=True)
        (self.here / "fetched" / "EVAL.md").write_text("Do it.\n", encoding="utf-8")

    def hook(self, name: str, **data) -> dict:
        done = subprocess.run([sys.executable, "-B", str(ROOT / "hooks" / name)], input=json.dumps({"cwd": str(self.here), **data}),
                              capture_output=True, text=True, encoding="utf-8", env={**os.environ, "CLAUDE_PROJECT_DIR": str(self.here)})
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout or "{}")

    def test_what_is_one(self):
        self.assertTrue(is_eval(self.here))
        (self.here / ".git").mkdir()
        self.assertFalse(is_eval(self.here), "a project with a clone in it stays a project")

    def test_a_directory_with_an_eval_file_of_its_own_is_not_one(self):
        (self.here / "fetched" / ".git").rmdir()
        self.assertFalse(is_eval(self.here))

    def test_a_workspace_of_many_clones_is_not_one(self):
        (self.here / "other" / ".git").mkdir(parents=True)
        self.assertFalse(is_eval(self.here))

    def test_only_loc_eval_runs(self):
        for name in PLUGIN_SKILLS:
            typed = self.hook("skill_gate.py", hook_event_name="UserPromptSubmit", prompt=f"/masterskills:{name} x")
            with self.subTest(name=name):
                self.assertEqual(typed.get("decision"), None if name == "loc-eval" else "block")
        self.assertIn("belongs to `loc-eval`", typed["reason"])

    def test_the_session_start_offers_no_setup(self):
        text = self.hook("session_start.py")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("## Evaluation directory", text)
        self.assertNotIn("Run loc-init first", text)


if __name__ == "__main__":
    unittest.main()
