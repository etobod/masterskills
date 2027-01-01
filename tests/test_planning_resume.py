"""planning_resume.py: the answer to a failed plan gate goes on with the same plan, note and rounds (035 B-11)."""

import contextlib
import io
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_frame_draft import PLAN  # noqa: E402
from test_scripts import ROOT, run, scratch_dir  # noqa: E402

sys.path.insert(0, str(ROOT / "scripts"))
import leftover  # noqa: E402

try:
    import planning_resume
except ImportError:  # before the script exists every test fails on what it asks, not on the import
    planning_resume = None

ROUNDS = "".join(f"- Round {n}: 1 fix left: the empty name.\n" for n in range(1, 7))
FAILED = PLAN.replace("**Status:** open", "**Status:** open — gate failed").replace(
    "loc/inbox/014", "loc/inbox/done/014").replace(
    "- Round 1: scan clean, critic has no blocking notes.\n", ROUNDS)
LOST = {"task": "gate", "role": "rubber-duck", "agent": "a1", "status": "failed", "attempts": [{"error": "empty"}] * 6}
NOTE = ("# Planning note 014\n\n**Stopped:** the answer in loc/inbox/031-U-user-plan-016.md\n\n## Research\n"
        "- `app.py:1` greets\n\n## Lost reports\n- " + json.dumps(LOST) + "\n")
USER = """# 031 — Plan 016: for you

**Type:** user
**Status:** open
**Source:** loc/inbox/016-plan-1-easy-export.md
**Created by:** leftover.py

## Errors
- the plan forgets an empty name; evidence: `app.py:1`; suggest: say what it does

## To look at
- none

## Resolution
{}
"""
LEFT = "the header line has no name; evidence: `app.py:1`; suggest: name the columns"


class PlanningResumeTest(unittest.TestCase):
    def setUp(self):
        self.project = scratch_dir(self).resolve()
        self.inbox = self.project / "loc" / "inbox"
        (self.inbox / "done").mkdir(parents=True)
        (self.project / "loc" / "state").mkdir()
        self.write("loc/PRD.md", "# PRD\n\n## Goal\nGreet.\n")
        self.write("loc/inbox/done/014-brainstorm-export.md", "# 014 — Export\n\n**Type:** brainstorm\n**Status:** closed\n\n"
                   "## Decisions\n- B-01: a CSV export\n\n## Acceptance criteria\n"
                   "- AC-01 (B-01): the export writes one line per visit\n")
        self.plan = self.write("loc/inbox/016-plan-1-easy-export.md", FAILED)
        self.note = self.write("loc/state/plan-014.md", NOTE)
        self.user = self.write("loc/inbox/031-user-plan-016.md", USER.format("An empty name is an error (2026-12-31)"))

    def write(self, name: str, text: str) -> Path:
        path = self.project / name
        path.write_bytes(text.encode("utf-8"))
        return path

    def call(self, *args) -> dict:
        if planning_resume is None:
            self.fail("scripts/planning_resume.py does not exist: a failed gate cannot be resumed")
        out = io.StringIO()
        with contextlib.redirect_stdout(out), patch.object(sys, "argv", ["planning_resume.py", *args]), \
                patch.dict("os.environ", {"CLAUDE_PROJECT_DIR": str(self.project)}):
            code = planning_resume.main()
        data = json.loads(out.getvalue())
        self.assertEqual(code, 0 if data["ok"] else 1, data)
        return data

    def files(self) -> dict:
        return {p.relative_to(self.project).as_posix(): p.read_bytes()
                for p in sorted(self.project.rglob("*")) if p.is_file()}

    def refused(self, *phrases, command=("resume",)) -> dict:
        before = self.files()
        data = self.call(command[0], "--user", "031", *command[1:])
        self.assertFalse(data["ok"], data)
        for phrase in phrases:
            self.assertIn(phrase, " ".join(data["problems"]))
        self.assertEqual(self.files(), before)  # nothing written, no number taken
        return data

    def gate_line(self, line: str) -> None:
        self.write("loc/inbox/016-plan-1-easy-export.md",
                   self.plan.read_text(encoding="utf-8").replace("\n## Resolution", f"{line}\n\n## Resolution", 1))

    # ---- resume

    def test_the_answer_leads_to_the_same_plan_note_and_counters(self):
        names = set(self.files())
        data = self.call("resume", "--user", "031")
        self.assertEqual((data["same_plan"], data["key"]), (True, "014"))
        self.assertEqual(data["plan"], "loc/inbox/016-plan-1-easy-export.md")
        self.assertEqual(data["note"], "loc/state/plan-014.md")
        self.assertEqual(data["user"], "loc/inbox/031-user-plan-016.md")
        self.assertEqual(data["rounds"], 6)
        self.assertEqual(data["gate"][0], "- Round 1: 1 fix left: the empty name.")
        self.assertEqual(data["lost_reports"], [{"task": "gate", "role": "rubber-duck", "status": "failed", "attempts": 6}])
        self.assertIn("no round 7", data["next_action"])
        self.assertEqual(set(self.files()), names)
        self.assertEqual(self.plan.read_text(encoding="utf-8"), FAILED)
        note = self.note.read_text(encoding="utf-8")
        self.assertNotIn("**Stopped:**", note)
        self.assertIn("**Resumed:** loc/inbox/031-user-plan-016.md, gate lines 6", note)
        for kept in ("- `app.py:1` greets", json.dumps(LOST)):
            self.assertIn(kept, note)

    def test_a_second_resume_of_a_cut_run_changes_nothing(self):
        self.call("resume", "--user", "031")
        self.gate_line("- After the answer: 1 fix left.")
        before = self.files()
        self.assertEqual(self.call("resume", "--user", "031")["rounds"], 6)
        self.assertEqual(self.files(), before)

    def test_rounds_that_are_left_go_on_from_the_saved_one(self):
        self.write("loc/inbox/016-plan-1-easy-export.md", FAILED.replace(ROUNDS, "".join(ROUNDS.splitlines(True)[:3])))
        data = self.call("resume", "--user", "031")
        self.assertEqual(data["rounds"], 3)
        self.assertIn("round 4", data["next_action"])
        self.assertIn("architect", data["next_action"])

    def test_an_ordinary_answered_file_is_an_input_of_its_own(self):
        for status in ("closed 2026-12-30", "open — QA failed"):
            with self.subTest(status=status):
                self.write("loc/inbox/016-plan-1-easy-export.md", FAILED.replace("open — gate failed", status))
                before = self.files()
                self.assertEqual(self.call("resume", "--user", "031"), {"ok": True, "same_plan": False, "key": "031"})
                self.assertEqual(self.files(), before)
        self.write("loc/inbox/031-user-plan-016.md", USER.format("Fix it").replace(
            "loc/inbox/016-plan-1-easy-export.md", "quick 009 — x"))
        self.assertFalse(self.call("resume", "--user", "031")["same_plan"])

    def test_what_is_missing_or_ambiguous_is_refused(self):
        self.user.rename(self.inbox / "031-U-user-plan-016.md")
        self.refused("remove U")
        (self.inbox / "031-U-user-plan-016.md").rename(self.user)
        self.write(self.user.relative_to(self.project).as_posix(), USER.format("<empty until answered>"))
        self.refused("no answer yet")
        answered = USER.format("Yes (2026-12-31)")
        self.write("loc/inbox/031-user-plan-016.md", answered.replace("016-plan-1-easy-export", "099-plan-1-easy-gone"))
        self.refused("099")
        self.write("loc/inbox/031-user-plan-016.md", answered.replace(
            "**Source:** loc/inbox/016", "**Source:** loc/inbox/018-plan-1-easy-b.md, loc/inbox/016"))
        self.write("loc/inbox/018-plan-1-easy-b.md", "# 018 — b\n\n**Status:** open\n")
        self.refused("016", "018")
        (self.inbox / "018-plan-1-easy-b.md").unlink()
        self.write("loc/inbox/031-user-plan-016.md", answered)
        second = self.write("loc/inbox/033-U-user-plan-016.md", USER.format(""))
        self.refused("033-U-user-plan-016.md")
        second.unlink()
        self.note.unlink()
        self.refused("loc/state/plan-014.md", "# Planning note 014")
        self.write("loc/state/plan-014.md", NOTE)
        self.write("loc/inbox/016-plan-1-easy-export.md", FAILED.replace("014-brainstorm-export.md", "x.md"))
        self.refused("names no input")
        self.user.unlink()
        self.refused("no user file 031")

    def test_a_running_plan_or_two_notes_are_never_guessed_over(self):
        state = self.write("loc/state/016.json", json.dumps({"plan": "loc/inbox/016-plan-1-easy-export.md",
                                                             "phase": "milestones"}))
        self.refused("running state file")
        state.unlink()
        self.write("loc/inbox/016-plan-1-easy-export.md", FAILED.replace(
            "014-brainstorm-export.md", "014-brainstorm-export.md, loc/inbox/done/015-deferred-x.md", 1))
        self.write("loc/state/plan-015.md", "# Planning note 015\n")
        self.refused("014, 015")

    # ---- passed

    def test_a_passed_gate_opens_the_same_plan_and_archives_the_answer(self):
        self.refused("resume", command=("passed",))
        self.call("resume", "--user", "031")
        self.refused("no gate line", command=("passed",))
        self.gate_line("- After the answer 031: scan clean, critic has no blocking notes.")
        names = set(self.files())
        data = self.call("passed", "--user", "031")
        self.assertEqual(data["plan"], "loc/inbox/016-plan-1-easy-export.md")
        plan = self.plan.read_text(encoding="utf-8")
        self.assertIn("**Status:** open\n", plan)
        self.assertIn(ROUNDS, plan)
        done = self.inbox / "done" / "031-user-plan-016.md"
        self.assertEqual(data["user"], "loc/inbox/done/031-user-plan-016.md")
        self.assertIn("An empty name is an error (2026-12-31)\n→ plan loc/inbox/016-plan-1-easy-export.md passed its gate",
                      done.read_text(encoding="utf-8"))
        self.assertRegex(done.read_text(encoding="utf-8"), r"(?m)^\*\*Status:\*\* closed \d{4}-")
        self.assertEqual(set(self.files()), names - {"loc/inbox/031-user-plan-016.md"} | {data["user"]})
        note = self.note.read_text(encoding="utf-8")  # the documents come next: the note stays until they are written
        self.assertNotIn("**Resumed:**", note)
        self.assertEqual(json.loads(run("plan_queue.py", cwd=self.project).stdout)["queue"][0]["blocked"], None)

    def test_a_cut_passed_is_finished_by_the_same_command(self):
        self.call("resume", "--user", "031")
        self.gate_line("- After the answer 031: clean.")
        self.write("loc/inbox/016-plan-1-easy-export.md",
                   self.plan.read_text(encoding="utf-8").replace("open — gate failed", "open"))
        self.call("passed", "--user", "031")
        self.assertFalse(self.user.exists())

    def test_a_plan_with_an_open_form_issue_did_not_pass(self):
        self.call("resume", "--user", "031")
        self.gate_line("- After the answer 031: clean.")
        self.write("loc/inbox/016-plan-1-easy-export.md",
                   self.plan.read_text(encoding="utf-8").replace("## Out of scope\n- XML\n", ""))
        self.refused("Out of scope", command=("passed",))

    # ---- failed again

    def test_another_failure_keeps_the_plan_the_note_and_the_same_file(self):
        self.call("resume", "--user", "031")
        self.gate_line("- After the answer 031: 1 fix left.")
        plan, count = self.plan.read_bytes(), len(self.files())
        data = self.call("failed", "--user", "031", "--text", LEFT)
        self.assertEqual(data["user"], "loc/inbox/031-U-user-plan-016.md")
        self.assertFalse(self.user.exists())
        self.assertEqual((self.plan.read_bytes(), len(self.files())), (plan, count))
        path = self.inbox / "031-U-user-plan-016.md"
        text = path.read_text(encoding="utf-8")
        self.assertEqual(text.split("## Errors\n", 1)[1].split("\n## ", 1)[0].strip(), f"- {LEFT}")
        self.assertIn("## Earlier answers", text)
        self.assertIn("> - the plan forgets an empty name", text)
        self.assertIn("> An empty name is an error (2026-12-31)", text)
        self.assertFalse(planning_resume.answered(text))  # the next answer is still to come
        self.assertEqual(leftover.validate_handoff(path), [])
        note = self.note.read_text(encoding="utf-8")
        self.assertIn("**Stopped:** the answer in loc/inbox/031-U-user-plan-016.md", note)
        self.assertNotIn("**Resumed:**", note)
        self.assertIn("- `app.py:1` greets", note)

        # The next answer goes on once more: the same plan, the same file, both earlier answers kept.
        self.write(path.relative_to(self.project).as_posix(), text.replace(
            "## Resolution\n<empty until answered>", "## Resolution\nVisitor, date (2027-01-01)"))
        path.rename(self.user)
        self.assertIn("gate lines 7", self.note.read_text(encoding="utf-8") if self.call("resume", "--user", "031")["ok"] else "")
        self.call("failed", "--user", "031", "--text", LEFT)
        text = path.read_text(encoding="utf-8")
        self.assertIn("> An empty name is an error (2026-12-31)", text)
        self.assertIn("> Visitor, date (2027-01-01)", text)

    def test_an_open_course_makes_no_stuck_file_of_the_same_plan(self):
        self.call("resume", "--user", "031")
        with patch.object(leftover, "in_course", return_value=True):
            self.call("failed", "--user", "031", "--text", LEFT)
        self.assertEqual(list(self.inbox.glob("*-stuck-*.md")), [])

    def test_an_entry_without_its_evidence_is_refused(self):
        self.call("resume", "--user", "031")
        self.refused("evidence", command=("failed", "--text", "the header"))
        self.refused("--text", command=("failed",))

    def test_the_readers_docs_say_the_same(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for part in ("goes on with the same plan", "only a finished review", "`loc-review <NNN>` finishes an incomplete one",
                     "without the `U` marker"):
            self.assertIn(part, readme)

    def test_the_command_line_works(self):
        result = run("planning_resume.py", "resume", "--user", "031", cwd=self.project)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(json.loads(result.stdout)["key"], "014")


if __name__ == "__main__":
    unittest.main()
