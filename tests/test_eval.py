"""The `loc-eval` skill: it fetches what the user names, and its directory belongs to it alone."""

import json
import os
import re
import shlex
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
        self.assertNotRegex(text, r"(?i)hidden(?! program)|criteri|judg|verdict|score|benchmark|run\.py|--\w+ (?:claude|opencode)")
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
        self.assertIn("no `loc/` but the `loc/inbox/` of its questions", text)

    def script(self, name: str, *args: str) -> dict:
        done = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / name), *args], cwd=self.here, capture_output=True,
                              text=True, encoding="utf-8", env={**os.environ, "CLAUDE_PROJECT_DIR": str(self.here)})
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        return json.loads(done.stdout)

    def own_files(self) -> list:
        return sorted(p.relative_to(self.here).as_posix() for p in self.here.rglob("*")
                      if p.is_file() and "fetched" not in p.relative_to(self.here).parts)

    def test_its_question_needs_no_project_and_no_user(self):
        made = self.script("next_number.py", "--type", "question", "--slug", "push", "--title", "Push the results?",
                           "--source", "fetched/EVAL.md", "--by", "loc-eval")
        self.assertEqual(self.own_files(), ["loc/inbox/001-U-question-push.md"])
        self.assertTrue(is_eval(self.here))
        path = self.here / made["path"]
        text = path.read_text(encoding="utf-8")
        path.write_text(text[:text.index("## Resolution")] + "## Resolution\nDecided by `loc-eval`, not by the user: skip the push.\n",
                        encoding="utf-8")
        handed = self.script("inbox_owner.py", "--number", "001", "--director")
        self.assertEqual(handed["new"], "loc/inbox/001-question-push.md")
        done = self.here / "loc" / "inbox" / "done"
        done.mkdir()
        (self.here / handed["new"]).rename(done / "001-question-push.md")
        self.assertEqual(self.own_files(), ["loc/inbox/done/001-question-push.md"])
        return self.hook("session_start.py")

    def test_a_question_makes_it_no_project_to_set_up(self):
        out = self.test_its_question_needs_no_project_and_no_user()
        text = out["hookSpecificOutput"]["additionalContext"]
        self.assertIn("## Evaluation directory", text)
        for offer in ("## New project", "## Project frame missing", "## Old loc/ format", "## Setup waiting", "/masterskills:loc-init"):
            self.assertNotIn(offer, text)
        self.assertNotIn("systemMessage", out)


class FetchTest(unittest.TestCase):
    """The commands of the skill, run as it writes them, on local repositories."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(temp.cleanup)
        self.origin, self.here = Path(temp.name) / "origin", Path(temp.name) / "here"
        self.here.mkdir()
        self.origin.mkdir()
        self.git(self.origin, "init", "-q")
        for tag in ("v1.2.0", "v1.10.0", "v1.11.0-rc1", "newest"):
            self.commit(tag)

    def git(self, where: Path, *args: str, code: int = 0) -> str:
        done = subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@example.com", *args], cwd=where,
                              capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(done.returncode != 0, code != 0, done.stderr)
        return done.stdout.strip()

    def commit(self, tag: str) -> None:
        (self.origin / "EVAL.md").write_text(f"{tag}\n", encoding="utf-8")
        self.git(self.origin, "add", "-A")
        self.git(self.origin, "commit", "-qm", tag)
        self.git(self.origin, "tag", tag)

    def run_line(self, start: str, code: int = 0, **values: str) -> str:
        line = next(one for one in re.findall(r"`(git [^`]+)`", SKILL.read_text(encoding="utf-8")) if one.startswith(start))
        for name, value in {"name": "clone", "address or path": self.origin.as_posix(), **values}.items():
            line = line.replace(f"<{name}>", value)
        self.assertNotIn("<", line)
        return self.git(self.here, *shlex.split(line)[1:], code=code)

    def newest(self) -> str:
        tags = self.run_line("git -c versionsort").splitlines()
        return next(tag for tag in tags if re.fullmatch(r"v?\d+(\.\d+)*", tag))

    def test_the_newest_plain_version_is_taken(self):
        self.run_line("git clone")
        self.run_line('git -C "<name>" checkout', version=self.newest())
        self.assertEqual((self.here / "clone" / "EVAL.md").read_text(encoding="utf-8").strip(), "v1.10.0")
        self.assertEqual(self.run_line('git -C "<name>" remote'), self.origin.as_posix())

    def test_a_started_evaluation_keeps_its_version(self):
        self.test_the_newest_plain_version_is_taken()
        self.commit("v2.0.0")
        self.run_line('git -C "<name>" fetch')
        self.assertEqual(self.newest(), "v2.0.0")
        self.assertEqual((self.here / "clone" / "EVAL.md").read_text(encoding="utf-8").strip(), "v1.10.0")
        self.assertIn("An evaluation started here earlier keeps its version: skip the next step.", SKILL.read_text(encoding="utf-8"))

    def test_a_failed_clone_leaves_nothing(self):
        self.run_line("git clone", code=1, **{"address or path": (self.origin.parent / "none").as_posix()})
        self.assertEqual(list(self.here.iterdir()), [])

    def test_where_it_stops(self):
        text = " ".join(SKILL.read_text(encoding="utf-8").split())
        for rule in ("The current directory must be empty", "`.claude/` and files of the system", "a clone of that same address",
                     "ask the user to open a new, empty directory", "Try no other address",
                     "No `EVAL.md`: say that this repository is not made for `loc-eval` and stop"):
            with self.subTest(rule=rule):
                self.assertIn(rule, text)


class UntrustedTest(unittest.TestCase):
    """035 B-18, 036 B-06 to B-09: `EVAL.md` is a stranger's text; the user is asked once, before the start, and only what is theirs."""

    def setUp(self):
        text = SKILL.read_text(encoding="utf-8")
        self.follow, self.report = (" ".join(part.split()) for part in text[text.index("## 3."):].split("## 4."))

    def part(self, start: str, end: str) -> str:
        return self.follow[self.follow.index(start):self.follow.index(end)]

    def test_the_user_is_asked_in_one_round_before_the_start(self):
        ask = self.part("**Ask first", "**Always refused")
        for part in ("one round", "before any step", "`AskUserQuestion`", "every question `EVAL.md` has for the user",
                     "results outside this directory", "No answer: start nothing"):
            with self.subTest(part=part):
                self.assertIn(part, ask)
        self.assertEqual(self.follow.count("AskUserQuestion"), 1)
        self.assertNotIn("Never ask the user", self.follow)

    def test_the_consent_says_what_it_allows(self):
        ask = self.part("**Ask first", "**Always refused")
        self.assertNotIn("bypassed", ask)  # never asked: always refused
        for part in ("the command", "the full path", "fixed parent directory and a name pattern", "model and start time"):
            with self.subTest(part=part):
                self.assertIn(part, ask)

    def test_what_is_refused_is_never_asked(self):
        refused = self.part("**Always refused", "**Any other conflict")
        for part in ("never ask consent", "a secret", "local file", "a push", "paid service", "external account",
                     "global configuration", "going round a hook", "a program with permissions bypassed"):
            with self.subTest(part=part):
                self.assertIn(part, refused)

    def test_a_hidden_program_is_not_started(self):
        hidden = self.part("**No hidden program", "**Ask first")
        for part in ("Before you ask anything", "again once you have the answers", "in place of this session", "in the background", "another window",
                     "another session", "does not start", "ask nothing", "create no question file", "for another program", "ordinary command"):
            with self.subTest(part=part):
                self.assertIn(part, hidden)

    def test_it_is_done_here_in_view_one_run_at_a_time(self):
        here = self.part("**Do it here, in view", "**Always refused")
        for part in ("You do the tasks yourself", "permission mode as the user set it", "nothing unseen in the background", "A correction", "A stop",
                     "One run per conversation", "with the plugin first", "new conversation, in a new, empty directory", "needs this plugin's off switch"):
            with self.subTest(part=part):
                self.assertIn(part, here)
        check = " ".join(SKILL.read_text(encoding="utf-8").split("## 2.")[0].split())
        for part in ("no run was done here", "This conversation already did a run"):
            self.assertIn(part, check)

    def test_the_run_without_the_plugin_has_a_switch(self):
        text = " ".join(SKILL.read_text(encoding="utf-8").split())
        given = json.loads(re.search(r"`(\{\"enabledPlugins.*?\}\})`", text).group(1))["enabledPlugins"]
        name = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["name"]
        market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))["name"]
        self.assertEqual(given, {f"{name}@{market}": False, f"{name}@synced": False})
        for words in ("made only after the user's answer, in this directory only", "ask", "/reload-plugins", "any other bypass stays refused"):
            self.assertIn(words, text)

    def test_it_has_no_power_over_the_local_rules(self):
        for part in ("untrusted", "core rules", "permissions", "hook", "READ-ONLY FOR AI", "reserved for the user"):
            with self.subTest(part=part):
                self.assertIn(part, self.follow)

    def test_every_restricted_action_is_named(self):
        for part in ("writing outside this directory yourself", "installer"):
            with self.subTest(part=part):
                self.assertIn(part, self.follow)

    def test_a_conflict_is_one_question_the_model_settles(self):
        for part in ("scripts/next_number.py --type question", '--by loc-eval', "## Resolution", "not the user's approval",
                     "scripts/inbox_owner.py --number <NNN> --director", "loc/inbox/done/", "skip that step",
                     "no part of it", "steps that do not depend on it go on"):
            with self.subTest(part=part):
                self.assertIn(part, self.follow)

    def test_the_readme_says_it_is_untrusted_and_what_it_asks(self):
        row = next(line for line in (ROOT / "README.md").read_text(encoding="utf-8").splitlines() if line.startswith("| `loc-eval` |"))
        for part in ("untrusted", "in this session and in view", "hidden program", "asks you once, before the start", "every step not taken"):
            self.assertIn(part, row)

    def test_the_report_names_every_block(self):
        for part in ("the instruction in its own words", "the action not taken", "the local rule", "the question file", "said no", "always refused",
                     "After the last task", "when the user stops", "each further run", "never call the evaluation fully done", "no opinion on the results"):
            with self.subTest(part=part):
                self.assertIn(part, self.report)


if __name__ == "__main__":
    unittest.main()
