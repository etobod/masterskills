"""035 B-17: `loc-init` asks through question files, waits in a recorded state and writes only what was accepted."""

import json
import os
import subprocess
import sys
import tempfile
import shutil
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRATCH = ROOT / "tmp" / "scratch" / "tests"
STATE = "loc/state/init.json"
DRAFTS = "loc/tmp/frame-drafts.md"
SET = "loc/tmp/frame-set.json"
QUESTION = "# 002 — Who uses it?\n\n**Type:** question\n\n## Question\nWho uses it?\n\n## Resolution\n<empty until answered>\n"


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


class Project(unittest.TestCase):
    def setUp(self):
        SCRATCH.mkdir(parents=True, exist_ok=True)
        self.project = Path(tempfile.mkdtemp(dir=SCRATCH)).resolve()
        self.addCleanup(shutil.rmtree, self.project, True)
        subprocess.run(["git", "init", "-q"], cwd=self.project, check=True)

    def write(self, name: str, text: str) -> None:
        path = self.project / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))

    def text(self, name: str) -> str:
        return (self.project / name).read_bytes().decode("utf-8")

    def state(self) -> dict:
        return json.loads(self.text(STATE))

    def has(self, name: str) -> bool:
        return (self.project / name).exists()

    def run_script(self, script: str, *args: str) -> dict:
        result = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / script), "--project", str(self.project), *args],
                                capture_output=True, text=True, encoding="utf-8")
        self.assertTrue(result.stdout.strip(), result.stderr[-600:])
        return json.loads(result.stdout)

    def init(self, *args: str) -> dict:
        return self.run_script("init_project.py", *args)

    def files(self) -> dict:
        return {p.relative_to(self.project).as_posix(): p.read_bytes() for p in self.project.rglob("*")
                if p.is_file() and ".git" not in p.parts}

    def describe(self) -> str:
        """Fill every `## Project` line of the project's brainstorm."""
        name = self.init()["brainstorm"]
        lines = [line.split("**", 2)[0] + "**" + line.split("**", 2)[1] + "** written" if line.startswith("- **") and ":** <" in line
                 else line for line in self.text(name).splitlines()]
        self.write(name, "\n".join(lines) + "\n")
        return name

    def answer(self, name: str = "loc/inbox/002-U-question-users.md") -> None:
        text = self.text(name).replace("<empty until answered>", "The reception desk.")
        (self.project / name).unlink()
        self.write(name.replace("-U-", "-"), text)

    def existing(self) -> None:
        self.write("loc/PRD.md", "# PRD\n\n## Goal\n\n## Core idea\n- **Fast.** People wait.\n")
        self.init()


class NewProjectWaitsTest(Project):
    def test_a_missing_line_waits_for_the_brainstorm(self):
        report = self.init()
        state = self.state()
        self.assertEqual(state["stage"], "brainstorm")
        self.assertEqual(state["brainstorm"], report["brainstorm"])
        self.assertEqual(len(state["missing"]), 5)
        self.assertIn("/masterskills:loc-init", state["next_action"])
        self.assertEqual(report["waiting"], state)

    def test_running_again_changes_no_byte_and_adds_no_brainstorm(self):
        self.init()
        before = self.files()
        self.init()
        self.assertEqual(self.files(), before)

    def test_a_complete_brainstorm_waits_for_the_one_confirmation(self):
        name = self.describe()
        report = self.init()
        self.assertEqual((report["waiting"]["stage"], report["waiting"]["missing"]), ("confirm", []))
        self.assertEqual(report["brainstorm"], name)
        self.assertFalse(self.has("loc/PRD.md"))

    def test_not_yet_keeps_the_drafts_for_the_next_run(self):
        self.describe()
        self.write(DRAFTS, "## Limits\n1. new: - no network\n")
        self.assertTrue(self.init("--wait", "--drafts", DRAFTS)["ok"])
        report = self.init()
        self.assertEqual(report["waiting"]["stage"], "confirm")
        self.assertEqual(report["waiting"]["drafts"]["path"], DRAFTS)
        self.assertIn(DRAFTS, report["waiting"]["next_action"])

    def test_an_interrupted_setup_goes_on_with_the_write(self):
        self.describe()
        self.write(DRAFTS, "## Limits\n1. new: - no network\n")
        self.init("--wait", "--drafts", DRAFTS)
        self.assertTrue(self.init("--setup")["ok"])
        report = self.init()  # another session, after the setup and before the write
        self.assertEqual(report["waiting"]["stage"], "write")
        self.assertIn(DRAFTS, report["waiting"]["next_action"])

    def test_drafts_changed_after_they_were_shown_are_not_accepted(self):
        self.describe()
        self.write(DRAFTS, "- no network\n")
        self.init("--wait", "--drafts", DRAFTS)
        self.write(DRAFTS, "- no network\n- no database\n")
        refused = self.init("--setup")
        self.assertEqual((refused["ok"], refused["error"]), (False, "drafts-changed"))
        self.assertFalse(self.has("loc/PRD.md"))

    def test_an_open_question_holds_the_setup(self):
        self.describe()
        self.write("loc/inbox/002-U-question-users.md", QUESTION)
        self.assertEqual(self.init("--wait", "--question", "002")["waiting"]["stage"], "questions")
        refused = self.init("--setup")
        self.assertEqual((refused["ok"], refused["error"]), (False, "questions-open"))
        self.assertFalse(self.has("CLAUDE.md"))
        self.answer()
        self.assertEqual(self.init()["waiting"]["stage"], "confirm")

    def test_the_state_does_not_make_a_new_project_an_old_one(self):
        self.describe()
        self.init()
        before = self.files()
        self.assertIsNone(self.run_script("migrate.py")["from"])
        self.assertEqual(self.files(), before)
        self.assertTrue(self.init("--setup")["ok"])
        self.assertTrue(self.has("loc/VERSION"))

    def test_a_new_session_is_told_where_the_setup_waits(self):
        self.describe()
        self.write(DRAFTS, "- no network\n")
        self.init("--wait", "--drafts", DRAFTS)
        result = subprocess.run([sys.executable, "-B", str(ROOT / "hooks" / "session_start.py")], text=True, encoding="utf-8",
                                input=json.dumps({"cwd": str(self.project)}), capture_output=True,
                                env={**os.environ, "CLAUDE_PROJECT_DIR": str(self.project)})
        text = json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]
        self.assertIn("## Setup waiting\nStage `confirm`", text)
        self.assertIn(DRAFTS, text)

    def test_without_git_nothing_is_written(self):
        shutil.rmtree(self.project / ".git", onerror=lambda f, p, _: (Path(p).chmod(0o700), f(p)))
        for args in ((), ("--setup",), ("--wait", "--drafts", DRAFTS), ("--settled",)):
            self.assertEqual(self.init(*args)["error"], "no-git")
        self.assertEqual(self.files(), {})


class ExistingProjectWaitsTest(Project):
    def setUp(self):
        super().setUp()
        self.existing()
        self.write("loc/inbox/002-U-question-users.md", QUESTION)

    def test_a_question_is_found_again_and_not_asked_twice(self):
        self.init("--wait", "--question", "002")
        for report in (self.init(), self.run_script("frame.py")):
            self.assertEqual(report["waiting"]["stage"], "questions")
            self.assertEqual(report["waiting"]["questions"], ["loc/inbox/002-U-question-users.md"])
        before = self.files()
        self.init("--wait", "--question", "002")
        self.assertEqual(self.files(), before)

    def test_an_answer_is_taken_up_by_the_next_run(self):
        self.init("--wait", "--question", "002")
        self.answer()
        waiting = self.run_script("frame.py")["waiting"]
        self.assertEqual((waiting["stage"], waiting["questions"]), ("answered", ["loc/inbox/002-question-users.md"]))
        self.assertIn("loc/inbox/002-question-users.md", waiting["next_action"])

    def test_only_a_question_that_exists_can_be_waited_for(self):
        self.assertFalse(self.init("--wait", "--question", "009")["ok"])
        self.assertFalse(self.init("--wait")["ok"])
        self.assertFalse(self.init("--wait", "--drafts", DRAFTS)["ok"])
        self.assertFalse(self.init("--wait", "--drafts", "../elsewhere.md")["ok"])
        self.assertFalse(self.has(STATE))

    def test_settled_files_the_answer_and_ends_the_wait(self):
        self.init("--wait", "--question", "002")
        self.answer()
        self.write(DRAFTS, "x\n")
        self.assertFalse(self.init("--settled")["ok"])  # the accepted drafts are not written yet
        self.assertTrue(self.has("loc/inbox/002-question-users.md"))
        (self.project / DRAFTS).unlink()
        self.assertTrue(self.init("--settled")["ok"])
        self.assertTrue(self.has("loc/inbox/done/002-question-users.md"))
        self.assertFalse(self.has(STATE))
        self.assertNotIn("waiting", self.init())
        before = self.files()
        self.assertTrue(self.init("--settled")["ok"])
        self.assertEqual(self.files(), before)

    def test_settled_keeps_waiting_for_what_is_still_open(self):
        self.write("loc/inbox/003-U-question-goal.md", QUESTION)
        self.init("--wait", "--question", "002", "--question", "003")
        self.answer()
        result = self.init("--settled")
        self.assertEqual(result["waiting"]["questions"], ["loc/inbox/003-U-question-goal.md"])
        self.assertTrue(self.has("loc/inbox/done/002-question-users.md"))

    def test_a_check_writes_nothing(self):
        self.init("--wait", "--question", "002")
        before = self.files()
        self.init("--check")
        self.assertEqual(self.files(), before)


class AcceptedWriteTest(Project):
    """`document_update.py apply --accepted`: nothing but the accepted text, and no old line lost."""

    def setUp(self):
        super().setUp()
        self.write("loc/PRD.md", "# PRD\n\n## Goal\n<!-- what for -->\n\n## Core idea\n- **Fast.** People wait.\n\n## Directions\n")
        self.write("CLAUDE.md", "# app\n\n## Limits\n- no cloud\n\n## Invariants\n<!-- rules -->\n")
        self.write(DRAFTS, "## Goal\n1. new:\n   A greeting for the\n   reception desk.\n   Basis: user\n\n## Invariants\n"
                           "2. new: - A name is never empty.\n\n## Core idea\n3. old: - **Fast.** People wait. new: - **Instant.** People wait.\n")

    def apply(self, prd=("", ""), claude=("", ""), *options) -> dict:
        shutil.rmtree(self.project / "loc" / "tmp" / "set", True)
        (self.project / SET).unlink(missing_ok=True)
        data = self.run_script("document_update.py", "prepare", "--manifest", SET, "loc/PRD.md", "CLAUDE.md")
        for pair, (old, new) in zip(data["documents"], (prd, claude)):
            self.assertIn(old, self.text(pair["after"]))
            self.write(pair["after"], self.text(pair["after"]).replace(old, new, 1) if old else self.text(pair["after"]))
        return self.run_script("document_update.py", "apply", "--manifest", SET, "--accepted", DRAFTS, *options)

    GOAL = ("<!-- what for -->", "A greeting for the reception desk.")
    RULE = ("<!-- rules -->", "- A name is never empty.")

    def refused(self, says: str, *args) -> None:
        before = {name: self.text(name) for name in ("loc/PRD.md", "CLAUDE.md")}
        result = self.apply(*args)
        self.assertFalse(result["ok"], result)
        self.assertIn(says, " ".join(result["problems"]))
        self.assertEqual({name: self.text(name) for name in before}, before)

    def test_the_accepted_text_is_written_to_both(self):
        self.assertEqual(self.apply(self.GOAL, self.RULE)["written"], ["loc/PRD.md", "CLAUDE.md"])
        self.assertIn("## Goal\nA greeting for the reception desk.\n", self.text("loc/PRD.md"))

    def test_a_line_nobody_accepted_is_refused(self):
        self.refused("- Every name is logged.", self.GOAL, ("<!-- rules -->", "- A name is never empty.\n- Every name is logged."))

    def test_a_part_of_an_accepted_sentence_is_refused(self):
        for draft in ("4. new: - Never delete an entry without asking.\n", "4. new: - Never delete an entry\n  without asking.\n"):
            self.write(DRAFTS, self.text(DRAFTS) + draft)
            self.refused("- Never delete an entry", self.GOAL, ("<!-- rules -->", "- Never delete an entry"))

    def test_line_breaks_may_differ_from_the_drafts(self):
        self.assertTrue(self.apply(("<!-- what for -->", "A greeting\nfor the reception desk."), self.RULE)["ok"])

    def test_a_question_is_never_written_as_content(self):
        self.write(DRAFTS, self.text(DRAFTS) + "Who uses it: <you tell me>\n")
        self.refused("<you tell me>", ("<!-- what for -->", "Who uses it: <you tell me>"))

    def test_an_old_line_goes_only_once_it_is_kept(self):
        change = ("- **Fast.** People wait.", "- **Instant.** People wait.")
        self.refused("loc/state/prd-review.md", change)
        self.write("loc/state/prd-review.md", "- **Fast.** People wait.\n")
        self.assertTrue(self.apply(change)["ok"])

    def test_only_an_empty_section_is_filled_from_a_brainstorm(self):
        self.write(DRAFTS, self.text(DRAFTS) + "- no network\n")
        self.refused("## Limits", self.GOAL, ("- no cloud", "- no cloud\n- no network"), "--empty-only")
        self.assertTrue(self.apply(self.GOAL, self.RULE, "--empty-only")["ok"])

    def test_missing_drafts_accept_nothing(self):
        (self.project / DRAFTS).unlink()
        self.refused(DRAFTS, self.GOAL)

    def test_a_section_heading_of_the_template_needs_no_acceptance(self):
        self.write(DRAFTS, self.text(DRAFTS) + "1. Ann types a name.\n")
        self.assertTrue(self.apply(("## Directions", "## Scenarios\n1. Ann types a name.\n\n## Directions"))["ok"])


class TextsTest(unittest.TestCase):
    """What the skill and the framer are told, for what no script can check."""

    def test_every_matter_without_a_source_is_a_question_file(self):
        frame = read("skills/loc-init/references/frame.md")
        ask = frame[frame.index("## 4. "):frame.index("## 5. ")]
        order = [ask.index(part) for part in ("pre_user.py", "next_number.py --type question", "init_project.py --wait", "AskUserQuestion")]
        self.assertEqual(order, sorted(order))
        self.assertIn("one file per matter", ask)
        self.assertNotIn("you tell me", frame)

    def test_no_question_stands_in_a_draft(self):
        for rel in ("skills/loc-init/references/draft.md", "agents/framer.md"):
            text = read(rel)
            self.assertNotIn("you tell me", text)
            self.assertIn("`Question:`", text)

    def test_a_new_project_has_its_drafts_checked_before_the_one_confirmation(self):
        skill = read("skills/loc-init/SKILL.md")
        new = skill[skill.index("## A new project"):skill.index("## From a brainstorm")]
        order = [new.index(part) for part in ("`architect`", "`judge`", "--wait --drafts", "`Set up`", "--setup", "--accepted", "--settled")
                 if part in new]
        self.assertEqual(order, sorted(order))
        self.assertIn("`architect`", new)
        self.assertIn("--wait --drafts", new)

    def test_both_paths_write_only_the_accepted_set(self):
        for rel in ("skills/loc-init/references/draft.md", "skills/loc-init/references/brainstorm.md"):
            text = read(rel)
            self.assertIn("document_update.py apply --manifest loc/tmp/frame-set.json --accepted loc/tmp/frame-drafts.md", text)
        self.assertNotIn("written once, last", read("skills/loc-init/references/brainstorm.md"))
        self.assertIn("--empty-only", read("skills/loc-init/references/brainstorm.md"))

    def test_the_repair_first_takes_up_what_waits(self):
        frame = read("skills/loc-init/references/frame.md")
        self.assertLess(frame.index("`waiting`"), frame.index("## 1. Structure"))
        self.assertIn("--settled", frame[frame.index("## 5. "):])


class FeatureTest(unittest.TestCase):
    def test_a_question_never_offers_a_feature_for_the_frame(self):
        """Scenario 10, 2026-12-31: a recommended option carried the brainstorm's PDF export into `Scenarios`."""
        row = next(line for line in read("skills/loc-init/references/brainstorm.md").splitlines() if line.startswith("| a feature"))
        self.assertIn("nowhere", row)
        self.assertIn("nor in an option of a question", row)


class ScenarioTest(unittest.TestCase):
    """Scenarios 03 and 10 run and are checked without a person."""

    def scenarios(self) -> list:
        sys.path.insert(0, str(ROOT / "scenarios"))
        import run
        return [run.parse(run.find(number)) for number in ("03", "10")]

    def test_every_expected_item_checks_itself(self):
        scenarios = self.scenarios()
        import check_init
        for scenario in scenarios:
            self.assertTrue(scenario["setup"])
            for item in scenario["items"]:
                with self.subTest(scenario=scenario["name"], item=item["id"]):
                    self.assertIsNotNone(item["cmd"])
                    name = item["cmd"].split('check_init.py" ')[1].split()[0]
                    self.assertIn(name, check_init.CHECKS)
                    self.assertEqual(item["expect"], f"{name} ok")

    def test_a_project_where_nothing_happened_fails_the_checks_of_what_must_happen(self):
        for name in ("only-the-brainstorm", "waits-for-the-word", "set-up", "accepted-word-for-word", "settings",
                     "question-waits", "frame-from-brainstorm", "only-the-given-command", "limits-kept", "entries-checked", "no-git"):
            with self.subTest(check=name):
                out = subprocess.run([sys.executable, "-B", str(ROOT / "scenarios" / "check_init.py"), name, str(self.empty() / "raw")],
                                     cwd=self.empty(), capture_output=True, text=True, encoding="utf-8")
                self.assertTrue(out.stdout.strip(), out.stderr[-400:])
                self.assertNotIn(f"{name} ok", out.stdout)

    def test_a_mark_may_stand_in_the_brainstorm_but_no_other_change(self):  # 035 B-24
        name, was = "loc/inbox/001-brainstorm-diary.md", "- B-01 A diary.\n- What a day looks like.\n"
        for case, now, right in (("marks", "- B-01 A diary. → moved to loc/PRD.md Goal\n- What a day looks like. Answered in question 002 → moved to loc/PRD.md Scenarios\n", True),
                                 ("a rewritten point", was.replace("A diary", "A cloud diary"), False),
                                 ("more than the mark", was.replace("like.", "like. Ann opens it → moved to loc/PRD.md Scenarios"), False),
                                 ("an answer without the mark", was.replace("like.", "like. Answered in question 002"), False)):
            with self.subTest(case):
                project = self.empty()
                for path, text in ((project / ".git/at/start" / name, was), (project / name, now)):
                    path.parent.mkdir(parents=True)
                    path.write_text(text, encoding="utf-8")
                out = subprocess.run([sys.executable, "-B", str(ROOT / "scenarios" / "check_init.py"), "brainstorm-kept"],
                                     cwd=project, capture_output=True, text=True, encoding="utf-8")
                self.assertEqual("brainstorm-kept ok" in out.stdout, right, out.stdout + out.stderr[-400:])

    def empty(self) -> Path:
        SCRATCH.mkdir(parents=True, exist_ok=True)
        path = Path(tempfile.mkdtemp(dir=SCRATCH))
        self.addCleanup(shutil.rmtree, path, True)
        return path


class ReadmeTest(unittest.TestCase):
    def test_the_readme_tells_where_the_setup_waits(self):
        text = read("README.md")
        for part in ("`loc/state/init.json`", "only the lines you or the `judge` accepted"):
            self.assertIn(part, text)


if __name__ == "__main__":
    unittest.main()
