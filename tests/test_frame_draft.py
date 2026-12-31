"""Tests for scripts/frame_draft.py: planning changes loc/PRD.md and CLAUDE.md in copies, on a basis the user accepted."""

import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SCRATCH = Path("C:/BC/tmp/masterskills/tests")
sys.path.insert(0, str(ROOT / "scripts"))

import frame_draft  # noqa: E402

PRD = """# PRD — app

- `## Goal` never moves.

## Goal
Greet a visitor.

## Core idea
- **Fast.** One second at most.
- **Local.** Data never leave the machine.

## Scenarios
1. A visitor is greeted.
2. A visitor changes the language.

## Decisions
<!-- - D-01: <decision> -->
- D-01: greetings live in one file. Reason: easy to edit. (2026-01-01)

## Directions
### CSV export
Export the visits.
"""
CLAUDE = "# app\n\n## Commands\n```sh\nnpm test\n```\n\n## Invariants\n- one greeting file\n\n## Limits\n- no network\n"
BRAINSTORM = """# 014 — Export

**Type:** brainstorm
**Status:** approved 2026-12-01

## Decisions
- B-01: export the visits to CSV. The user: "I want a CSV export"
- B-02 (assumption): the separator is a comma
- ~~B-03: export to XML~~ → replaced by B-01

## Acceptance criteria
- AC-01 (B-01): the export writes one line per visit

## Resolution
<empty until handled: which plan came from this>
"""
REVIEW = """# 015 — Review

**Type:** review
**Status:** open

## Findings
- **[Blocking]** `app.py:1` — an empty name crashes

## Resolution
<empty until handled>
"""
PLAN = """# 016 — Plan: export

**Type:** plan
**Status:** open
**Source:** loc/inbox/014-brainstorm-export.md B-01

## Goal
A CSV export (B-01).

## Acceptance criteria
- AC-01 (B-01): the export writes one line per visit

## Out of scope
- XML

## Not defended against
- none

## Code context
- `app.py:1`

## Milestones

### M1 — export
The command `export`.

## Risks and decisions
- B-01

## Plan gate
- Round 1: scan clean, critic has no blocking notes.

## Resolution
<empty until handled>
"""
QUESTION = """# 017 — PRD: remove the greeting

**Type:** question
**Status:** open
**Source:** loc/inbox/014-brainstorm-export.md

## Question
The export needs the greeting gone.

## Resolution
{answer}
"""


class FrameDraftTest(unittest.TestCase):
    def setUp(self):
        SCRATCH.mkdir(parents=True, exist_ok=True)
        self.project = Path(tempfile.mkdtemp(dir=SCRATCH)).resolve()
        self.addCleanup(shutil.rmtree, self.project, True)
        self.inbox = self.project / "loc" / "inbox"
        (self.inbox / "done").mkdir(parents=True)
        self.write("loc/PRD.md", PRD)
        self.write("CLAUDE.md", CLAUDE)
        self.write("loc/inbox/014-brainstorm-export.md", BRAINSTORM)
        self.write("loc/inbox/015-review-app.md", REVIEW)
        self.write("loc/inbox/016-plan-1-easy-export.md", PLAN)
        self.key = "014"

    def test_a_read_only_section_of_the_user_stays_word_for_word(self):
        self.write("CLAUDE.md", CLAUDE + "\n## My rules\n> **READ-ONLY FOR AI.**\n- Rounds: six.\n")
        self.run_script("start")
        draft = self.project / self.run_script("start")["paths"]["CLAUDE"]
        text = draft.read_text(encoding="utf-8")
        draft.write_bytes(text.replace("Rounds: six.", "Rounds: three.").encode("utf-8"))
        problems = "\n".join(self.run_script("check")["problems"])
        self.assertIn("CLAUDE.md ## My rules: marked READ-ONLY FOR AI", problems)
        draft.write_bytes(text.encode("utf-8"))
        self.assertNotIn("READ-ONLY", "\n".join(self.run_script("check").get("problems", [])))

    def write(self, name: str, text: str) -> Path:
        path = self.project / name
        path.write_bytes(text.encode("utf-8"))
        return path

    def text(self, name: str) -> str:
        return (self.project / name).read_bytes().decode("utf-8")

    def run_script(self, *args) -> dict:
        """The script's own main() with its command line, in this process: a new one each time took seconds."""
        out = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        with mock.patch.object(sys, "argv", ["frame_draft.py", args[0], "--key", self.key, *args[1:]]), \
                mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(self.project)}), \
                mock.patch.object(sys, "stdout", out), \
                mock.patch.object(frame_draft.check_plan, "PROJECT", None):
            code = frame_draft.main()
            out.flush()
        data = json.loads(out.buffer.getvalue().decode("utf-8"))
        self.assertEqual(code, 0 if data["ok"] else 1)
        return data

    def test_the_command_line_works(self):
        result = subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts" / "frame_draft.py"), "check", "--key", self.key],
            capture_output=True, text=True, encoding="utf-8",
            env={**os.environ, "CLAUDE_PROJECT_DIR": str(self.project)})
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("no drafts for 014", json.loads(result.stdout)["problems"][0])

    @property
    def folder(self) -> str:
        return f"loc/state/draft-{self.key}"

    def edit(self, old: str, new: str, stem: str = "PRD") -> None:
        name = f"{self.folder}/{stem}.draft.md"
        self.assertEqual(self.text(name).count(old), 1, old)
        self.write(name, self.text(name).replace(old, new))

    def basis(self, *values) -> None:
        """Run check, then write the values into the `Basis:` lines in order."""
        self.run_script("check")
        lines, values = self.text(f"{self.folder}/changes.md").split("\n"), list(values)
        for i, line in enumerate(lines):
            if line.startswith("Basis:"):
                lines[i] = f"Basis: {values.pop(0)}"
        self.assertEqual(values, [])
        self.write(f"{self.folder}/changes.md", "\n".join(lines))

    def refused(self, *phrases, command=("check",)) -> dict:
        data = self.run_script(*command)
        self.assertFalse(data["ok"], data)
        for phrase in phrases:
            self.assertIn(phrase, "\n".join(data["problems"]))
        return data

    def accepted(self, *command) -> dict:
        data = self.run_script(*command)
        self.assertTrue(data["ok"], data)
        return data

    def reviewed(self) -> None:
        self.accepted("reviewed", "--by", "architect")
        self.accepted("reviewed", "--by", "judge")

    def add_goal(self) -> None:
        self.accepted("start")
        self.edit("Greet a visitor.\n", "Greet a visitor.\n\nExport the visits to CSV.\n")
        self.basis("B-01")

    # ---- the whole way

    def test_nothing_changes_before_the_gate_then_both_files_at_once(self):  # AC-54, AC-58
        self.accepted("start")
        self.edit("- **Local.** Data never leave the machine.", "- **Local.** Data leave the machine only as a CSV file.")
        self.edit("- no network", "- no network\n- the export never overwrites a file", "CLAUDE")
        self.basis("B-01", "B-01")
        self.reviewed()
        self.write("loc/inbox/016-plan-1-easy-export.md", PLAN.replace("- Round 1: scan clean, critic has no blocking notes.", "<record>"))
        self.refused("Plan gate", command=("apply", "--plan", "016"))
        self.assertEqual((self.text("loc/PRD.md"), self.text("CLAUDE.md")), (PRD, CLAUDE))
        self.write("loc/inbox/016-plan-1-easy-export.md", PLAN)
        data = self.accepted("apply", "--plan", "016")
        self.assertIn("only as a CSV file", self.text("loc/PRD.md"))
        self.assertIn("never overwrites a file", self.text("CLAUDE.md"))
        self.assertEqual(len(data["summary"]), 2)
        plan = self.text("loc/inbox/016-plan-1-easy-export.md")
        self.assertIn("> - **Local.** Data never leave the machine.", plan)
        self.assertLess(plan.index("## PRD fragment"), plan.index("## Resolution"))
        self.assertFalse((self.project / self.folder).exists())

    def test_a_failed_write_leaves_both_files_as_they_were(self):  # AC-54
        self.add_goal()
        self.edit("- no network", "- no network but the export", "CLAUDE")
        self.basis("B-01", "B-01")
        self.reviewed()
        real, seen = os.replace, []

        def failing(source, target):
            if Path(target).name == "CLAUDE.md":
                seen.append(target)
                raise PermissionError("in use")
            real(source, target)

        frame_draft.check_plan.PROJECT = self.project
        self.addCleanup(setattr, frame_draft.check_plan, "PROJECT", None)
        with mock.patch.object(frame_draft.os, "replace", failing):
            data = frame_draft.apply(self.project, "014", ["016"])
        self.assertTrue(seen)
        self.assertFalse(data["ok"])
        self.assertEqual((self.text("loc/PRD.md"), self.text("CLAUDE.md")), (PRD, CLAUDE))
        self.assertEqual(self.text("loc/inbox/016-plan-1-easy-export.md"), PLAN)
        self.assertEqual(data["changed"], [])
        self.assertEqual({Path(p).name for p in data["kept"] if p.endswith(".new")}, {"PRD.md.new", "CLAUDE.md.new", "016-plan-1-easy-export.md.new"})
        self.assertTrue(all((self.project / p).is_file() for p in data["kept"]), data)
        self.assertEqual([p.name for p in self.project.rglob("*.old")], [])
        self.accepted("apply", "--plan", "016")
        self.assertEqual([p.name for p in self.project.rglob("*.new")], [])

    def both_changed(self) -> None:
        self.add_goal()
        self.edit("- no network", "- no network but the export", "CLAUDE")
        self.basis("B-01", "B-01")
        self.reviewed()

    def test_a_failed_restoration_is_told_and_can_be_put_right(self):  # PRD 1.2.6.3
        self.both_changed()
        real, broken = os.replace, []

        def failing(source, target):
            if Path(target).name == "CLAUDE.md" or (broken and Path(target).name == "PRD.md"):
                broken.append(target)
                raise PermissionError("in use")
            real(source, target)

        def unwritable(path, data):
            if broken and path.name == "PRD.md":
                raise PermissionError("in use")
            return write(path, data)

        write = Path.write_bytes
        frame_draft.check_plan.PROJECT = self.project
        self.addCleanup(setattr, frame_draft.check_plan, "PROJECT", None)
        with mock.patch.object(os, "replace", failing), mock.patch.object(Path, "write_bytes", unwritable):
            data = frame_draft.apply(self.project, "014", ["016"])
        self.assertFalse(data["ok"])
        self.assertNotIn("nothing was written", json.dumps(data))
        self.assertEqual([Path(p).name for p in data["changed"]], ["PRD.md"])
        self.assertEqual((self.project / "loc" / "PRD.md.old").read_text(encoding="utf-8"), PRD)
        self.assertTrue((self.project / self.folder / "PRD.draft.md").is_file())
        self.assertIn("document_update.py restore", data["recover"])
        self.refused("restore", command=("apply", "--plan", "016"))
        restored = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "document_update.py"), "restore",
                                   "--project", str(self.project), "loc/PRD.md"], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(restored.returncode, 0, restored.stdout + restored.stderr)
        self.assertEqual(self.text("loc/PRD.md"), PRD)
        self.accepted("apply", "--plan", "016")
        self.assertIn("Export the visits to CSV.", self.text("loc/PRD.md"))
        self.assertIn("but the export", self.text("CLAUDE.md"))

    # ---- without a plan gate (PRD 1.2.2.3, 1.2.6)

    def outdated(self, status: str = "in progress", source: str = "loc/inbox/016-plan-1-easy-export.md M1") -> None:
        self.write("loc/inbox/016-plan-1-easy-export.md", PLAN.replace("**Status:** open", f"**Status:** {status}")
                   .replace("- XML", "- <an older format>"))
        self.write("loc/inbox/done/018-question-greetings.md", QUESTION.format(answer="Two files, as recommended.")
                   .replace("loc/inbox/014-brainstorm-export.md", source))
        self.key = "018"
        self.accepted("start")
        self.edit("- D-01: greetings live in one file. Reason: easy to edit. (2026-01-01)",
                  "- D-01: greetings live in two files. Reason: the library reads two. (2026-12-31)")
        self.edit("- one greeting file", "- two greeting files", "CLAUDE")
        self.basis("018", "018")

    def test_an_answered_outdated_decision_changes_during_the_run_without_a_new_gate(self):
        self.outdated()
        self.refused("architect", "judge", command=("apply", "--plan", "016"))
        self.reviewed()
        self.refused("--plan", command=("apply",))
        self.accepted("apply", "--plan", "016")
        self.assertIn("two files", self.text("loc/PRD.md"))
        self.assertIn("- two greeting files", self.text("CLAUDE.md"))
        plan = self.text("loc/inbox/016-plan-1-easy-export.md")
        self.assertIn("> - D-01: greetings live in one file.", plan)
        self.assertEqual(plan.count("- Round 1"), 1)

    def test_that_way_needs_the_question_to_be_about_a_plan_that_passed_its_gate(self):
        self.outdated(source="loc/inbox/015-review-app.md")
        self.reviewed()
        self.refused("016", command=("apply", "--plan", "016"))
        plan = self.text("loc/inbox/016-plan-1-easy-export.md")
        self.write("loc/inbox/done/018-question-greetings.md", self.text("loc/inbox/done/018-question-greetings.md")
                   .replace("loc/inbox/015-review-app.md", "loc/inbox/016-plan-1-easy-export.md"))
        self.write("loc/inbox/016-plan-1-easy-export.md", plan.replace("- Round 1: scan clean, critic has no blocking notes.", ""))
        self.reviewed()
        self.refused("Plan gate", command=("apply", "--plan", "016"))
        self.assertEqual((self.text("loc/PRD.md"), self.text("CLAUDE.md")), (PRD, CLAUDE))

    def test_a_question_without_a_plan_keeps_the_old_wording_itself(self):
        self.outdated(source="loc-debug")
        self.reviewed()
        self.accepted("apply")
        self.assertIn("> - D-01: greetings live in one file.", self.text("loc/inbox/done/018-question-greetings.md"))

    def test_a_bug_report_is_a_basis_only_in_the_users_words(self):  # PRD 4.6.1
        self.key = "debug-greeting"
        self.refused("loc/tmp/debug-greeting.md", command=("start",))
        (self.project / "loc" / "tmp").mkdir()
        self.write("loc/tmp/debug-greeting.md", "Bug: the visitor should be greeted\nin Polish too\n")
        self.accepted("start")
        self.edit("1. A visitor is greeted.", "1. A visitor is greeted, in Polish too.")
        self.basis('user: "greeted in German too"')
        self.refused("not in")
        self.basis("B-01")
        self.refused('user: "')
        self.basis('user: "greeted in Polish too"')
        self.refused("architect", "judge", command=("apply",))
        self.reviewed()
        self.accepted("apply")
        self.assertIn("in Polish too", self.text("loc/PRD.md"))
        self.assertEqual(self.text("CLAUDE.md"), CLAUDE)
        self.assertIn("> 1. A visitor is greeted.", self.text("loc/tmp/debug-greeting.md"))

    def test_no_changes_need_no_review(self):
        self.accepted("start")
        self.assertEqual(self.accepted("apply", "--plan", "016")["written"], [])
        self.assertEqual(self.text("loc/PRD.md"), PRD)
        self.assertFalse((self.project / self.folder).exists())

    def test_a_linked_file_stays_a_link(self):
        real = self.project / "AGENTS.md"
        real.write_bytes(CLAUDE.encode("utf-8"))
        link = self.project / "CLAUDE.md"
        link.unlink()
        try:
            link.symlink_to(real)
        except OSError:
            self.skipTest("this system makes no symbolic links")
        self.accepted("start")
        self.edit("- no network", "- no network but the export", "CLAUDE")
        self.basis("B-01")
        self.reviewed()
        self.accepted("apply", "--plan", "016")
        self.assertTrue(link.is_symlink())
        self.assertIn("- no network but the export", self.text("AGENTS.md"))

    def test_line_ends_and_bom_stay(self):
        self.write("CLAUDE.md", "\ufeff" + CLAUDE.replace("\n", "\r\n"))
        self.accepted("start")
        self.edit("- no network\r\n", "- no network\r\n- no cloud\r\n", "CLAUDE")
        self.basis("B-01")
        self.reviewed()
        self.accepted("apply", "--plan", "016")
        self.assertEqual(self.text("CLAUDE.md"), "\ufeff" + (CLAUDE + "- no cloud\n").replace("\n", "\r\n"))

    # ---- the basis

    def test_a_change_without_a_basis_is_refused_before_any_review(self):  # AC-55
        self.accepted("start")
        self.edit("- **Fast.** One second at most.\n", "")
        self.refused("no basis")
        self.refused("no basis", command=("reviewed", "--by", "architect"))
        for basis, phrase in (("B-09", "not a current decision"), ("B-03", "not a current decision"),
                              ("because it is better", "no basis"), ("099", "no such file"),
                              ("015", "neither the input"), ("014", "name the decision")):
            with self.subTest(basis=basis):
                self.basis(basis)
                self.refused(phrase)
        self.basis("B-01 — the export replaces it")
        self.accepted("check")

    def test_an_open_brainstorm_is_no_basis(self):  # B-59
        self.add_goal()
        self.accepted("check")
        self.write("loc/inbox/014-brainstorm-export.md", BRAINSTORM.replace("approved 2026-12-01", "open"))
        self.refused("not approved")

    def test_an_assumption_removes_nothing_and_leaves_the_goal(self):  # AC-61
        self.accepted("start")
        self.edit("- one greeting file\n", "", "CLAUDE")
        self.basis("B-02")
        self.refused("an assumption only adds")
        self.write(f"{self.folder}/CLAUDE.draft.md", CLAUDE)
        for stem, old, new, why in (  # a rewrite removes as well
                ("CLAUDE", "- one greeting file", "- one greeting", "an assumption only adds"),
                ("PRD", "- D-01: greetings live in one file. Reason: easy to edit. (2026-01-01)",
                 "- D-01: visits go to CSV. Reason: a sheet reads them. (2026-12-02)", "not the user's word")):
            with self.subTest(rewritten=old):
                self.edit(old, new, stem)
                self.basis("B-02")
                self.refused(why)
                self.edit(new, old, stem)
        self.edit("2. A visitor changes the language.", "2. A visitor changes the language and the separator.")
        self.basis("B-02")
        self.refused("not the user's word")
        self.edit(" and the separator.", ".")
        self.edit("- no network", "- no network\n- CSV uses a comma", "CLAUDE")
        self.basis("B-02")
        self.accepted("check")

    def test_a_review_never_changes_the_goal(self):  # AC-62
        self.key = "015"
        self.accepted("start")
        for old, new in (("Greet a visitor.\n", "Greet a named visitor.\n"), ("- **Fast.** One second at most.\n", ""),
                         ("1. A visitor is greeted.", "1. A named visitor is greeted.")):
            with self.subTest(section=old):
                self.edit(old, new)
                self.basis("015 #1")
                self.refused("not the user's word")
                self.write(f"{self.folder}/PRD.draft.md", PRD)
        # What the user accepted: a decision, and any point a finding would remove or shorten.
        for stem, old, new, why in (
                ("PRD", "- D-01: greetings live in one file. Reason: easy to edit. (2026-01-01)",
                 "- D-01: greetings live in two files. Reason: easy to edit. (2026-01-01)", "not the user's word"),
                ("PRD", "Reason: easy to edit. (2026-01-01)", "Reason: easy to edit. (2026-01-01)\n- D-02: names are cut. "
                 "Reason: they crash. (2026-12-02)", "not the user's word"),
                ("CLAUDE", "- one greeting file\n", "", "removes nothing"),
                ("CLAUDE", "- one greeting file", "- one greeting", "removes nothing")):
            with self.subTest(rewritten=old):
                self.edit(old, new, stem)
                self.basis("015 #1")
                self.refused(why)
                self.write(f"{self.folder}/{stem}.draft.md", PRD if stem == "PRD" else CLAUDE)
        self.edit("- one greeting file", "- one greeting file, never an empty one", "CLAUDE")
        self.basis("015 #1")
        self.accepted("check")
        self.write(f"{self.folder}/CLAUDE.draft.md", CLAUDE)
        self.edit("- no network", "- no network\n- a name is never empty", "CLAUDE")
        self.basis("015 #1")
        self.accepted("check")
        self.basis("015 #2")
        self.refused("no finding #2")

    def test_an_answered_question_about_the_input_is_a_basis(self):  # B-58
        self.accepted("start")
        self.edit("- **Fast.** One second at most.\n", "")
        active = self.write("loc/inbox/017-U-question-prd.md", QUESTION.format(answer="<empty until answered>"))
        self.basis("017")
        self.refused("not answered yet")
        active.write_text(QUESTION.format(answer="Yes (2026-12-02)"), encoding="utf-8")
        self.basis("017")
        self.refused("remove U", "inbox_owner.py")
        active.rename(self.inbox / "017-question-prd.md")
        self.accepted("check")
        (self.inbox / "017-question-prd.md").unlink()
        self.write("loc/inbox/done/017-U-question-prd.md", QUESTION.format(answer="Yes (2026-12-02)"))
        self.accepted("check")
        self.write("loc/inbox/done/017-U-question-prd.md",
                   QUESTION.format(answer="Yes").replace("014-brainstorm-export", "090-brainstorm-other"))
        self.refused("not about the input")

    def test_a_user_input_needs_an_answer_and_ownership(self):
        user = ("# 019 — Export\n\n**Type:** user\n**Source:** loc/inbox/014-brainstorm-export.md\n\n"
                "## Interim\nA\n\n## Resolution\n{answer}\n")
        self.key = "019"
        active = self.write("loc/inbox/019-U-user-export.md", user.format(answer="<empty until answered>"))
        self.accepted("start")
        self.edit("- no network", "- no network\n- CSV uses a comma", "CLAUDE")
        self.basis("019")
        self.refused("not answered yet")
        active.write_text(user.format(answer="Yes (2026-12-31)"), encoding="utf-8")
        self.basis("019")
        self.refused("remove U", "inbox_owner.py")
        active.rename(self.inbox / "019-user-export.md")
        self.accepted("check")
        (self.inbox / "019-user-export.md").rename(self.inbox / "done" / "019-U-user-export.md")
        self.accepted("check")

    def test_a_stuck_input_rests_on_the_brainstorm_behind_it(self):  # B-59
        self.write("loc/inbox/018-stuck-export.md", "# 018 — Stuck\n\n**Type:** stuck\n**Status:** open\n"
                   "**Source:** loc/inbox/016-plan-1-easy-export.md\n\n## Left after round 6\n- the header\n")
        self.write("loc/inbox/done/017-question-prd.md", QUESTION.format(answer="Yes (2026-12-02)"))
        self.key = "018"
        self.accepted("start")
        self.edit("Greet a visitor.\n", "Greet a visitor.\n\nExport the visits to CSV.\n")
        for basis in ("B-01", "017"):
            with self.subTest(basis=basis):
                self.basis(basis)
                self.accepted("check")
        self.basis("B-02")
        self.refused("not the user's word")
        self.basis("B-07")
        self.refused("not a current decision of 014-brainstorm-export.md")
        self.key = "015"  # a review stands on itself
        self.accepted("start")
        self.edit("- no network", "- no network\n- a name is never empty", "CLAUDE")
        self.basis("B-01")
        self.refused("is no brainstorm")

    def test_course_belongs_to_its_script(self):
        self.write("loc/PRD.md", PRD + "\n## Course\n- [ ] plan 016\n")
        self.accepted("start")
        self.edit("- [ ] plan 016", "- [x] plan 016")
        self.basis("B-01")
        self.refused("course.py")

    def test_history_in_the_new_text_is_refused_but_not_the_old_one(self):
        self.write("loc/PRD.md", PRD.replace("easy to edit.", "easy to edit, formerly two files."))
        self.accepted("start")
        self.edit("## Directions", "- D-02: CSV only. This replaces D-01. (2026-12-02)\n\n## Directions")
        self.basis("B-01")
        data = self.refused("history", "D-02")
        self.assertEqual(len(data["problems"]), 1)

    # ---- the list of changes

    def test_the_list_shows_what_really_changed(self):  # AC-56
        self.accepted("start")
        name = f"{self.folder}/PRD.draft.md"
        text = self.text(name)
        self.write(name, text.replace("- D-01: greetings live in one file. Reason: easy to edit. (2026-01-01)",
                                      "- D-01: visits go to CSV. Reason: the user reads them in a sheet. (2026-12-02)")
                   .replace("1. A visitor is greeted.\n2. A visitor changes the language.",
                            "1. A visitor changes the language.\n2. A visitor is greeted.\n3. An owner exports the visits.")
                   .replace("### CSV export\nExport the visits.\n", ""))
        data = self.run_script("check")
        self.assertEqual([line.split(": ", 1)[1].split(" [")[0] for line in data["changes"]], ["added", "changed", "changed", "removed"])
        changes = self.text(f"{self.folder}/changes.md")
        self.assertIn("> 1. A visitor changes the language.\n> 2. A visitor is greeted.", changes)  # their order
        self.assertIn("> - D-01: greetings live", changes)
        self.assertIn("> - D-01: visits go to CSV", changes)
        self.assertEqual(sorted(data["paths"]), ["CLAUDE", "PRD", "changes"])
        for path in data["paths"].values():
            self.assertTrue((self.project / path).is_file(), path)

    def test_a_basis_stays_until_the_old_wording_changes(self):
        self.add_goal()
        self.edit("Export the visits to CSV.", "Export the visits to a CSV file.")
        self.edit("- no network", "- no network\n- no cloud", "CLAUDE")
        data = self.refused("no basis")
        self.assertEqual([line.rsplit(" [", 1)[1] for line in data["changes"]], ["B-01]", "?]"])

    def test_the_order_counts_where_it_says_something(self):
        self.write("loc/PRD.md", PRD + "\n## Priorities\n- Speed first.\n- Looks second.\n")
        self.write("CLAUDE.md", CLAUDE.replace("- no network\n", "- no network\n- no cloud\n"))
        self.accepted("start")
        self.edit("- no network\n- no cloud\n", "- no cloud\n- no network\n", "CLAUDE")
        self.assertEqual(self.accepted("check")["changes"], [])
        self.edit("- Speed first.\n- Looks second.", "- Looks second.\n- Speed first.")
        data = self.refused("no basis")
        self.assertEqual([line.split(" [")[0] for line in data["changes"]], ["1. loc/PRD.md ## Priorities: changed"])
        self.basis("B-01")
        self.accepted("check")

    def test_spaces_count_inside_a_code_block_only(self):
        self.write("CLAUDE.md", CLAUDE.replace("npm test\n", "if a:\n  b\n"))
        self.accepted("start")
        self.edit("- one greeting file", "-  one greeting  file", "CLAUDE")
        self.assertEqual(self.accepted("check")["changes"], [])
        self.edit("if a:\n  b\n", "if a:\nb\n", "CLAUDE")
        data = self.refused("no basis")
        self.assertEqual([line.split(" [")[0] for line in data["changes"]], ["1. CLAUDE.md ## Commands: changed"])

    def test_a_code_block_and_an_empty_section_count(self):
        self.accepted("start")
        self.edit("npm test\n", "npm test -- --fast\n", "CLAUDE")
        self.edit("## Limits", "## Frontend\n\n## Limits", "CLAUDE")
        data = self.run_script("check")
        self.assertEqual([line.split(" [")[0] for line in data["changes"]],
                         ["1. CLAUDE.md ## Commands: changed", "2. CLAUDE.md ## Frontend: added"])

    # ---- reviews and other people's changes

    def test_reviews_are_of_exactly_these_changes_and_in_order(self):
        self.add_goal()
        self.refused("the architect first", command=("reviewed", "--by", "judge"))
        self.refused("the architect has not", "the judge has not", command=("apply", "--plan", "016"))
        self.reviewed()
        self.edit("Export the visits to CSV.", "Export every visit to a CSV file.")
        self.refused("the architect has not", command=("apply", "--plan", "016"))
        self.assertEqual(self.text("loc/PRD.md"), PRD)

    def test_a_failed_gate_or_an_open_question_writes_nothing(self):
        self.add_goal()
        self.reviewed()
        self.write("loc/inbox/016-plan-1-easy-export.md", PLAN.replace("**Status:** open", "**Status:** open — gate failed"))
        self.refused("did not pass its gate", command=("apply", "--plan", "016"))
        self.write("loc/inbox/016-plan-1-easy-export.md", PLAN)
        self.write("loc/inbox/017-U-question-prd.md", QUESTION.format(answer="<empty until answered>"))
        self.refused("waits for the user", command=("apply", "--plan", "016"))
        self.assertEqual(self.text("loc/PRD.md"), PRD)

    def test_an_answer_after_the_review_is_weighed_first(self):
        self.add_goal()
        self.reviewed()
        path = self.write("loc/inbox/done/017-U-question-prd.md", QUESTION.format(answer="No"))
        later = path.stat().st_mtime + 60
        os.utime(path, (later, later))
        self.refused("answered after the review", command=("apply", "--plan", "016"))

    def test_a_late_answer_in_the_inbox_is_weighed_first(self):
        self.add_goal()
        self.reviewed()
        path = self.write("loc/inbox/017-question-prd.md", QUESTION.format(answer="No"))
        later = path.stat().st_mtime + 60
        os.utime(path, (later, later))
        self.refused("answered after the review", command=("apply", "--plan", "016"))

    def test_changes_made_meanwhile_stay(self):
        self.add_goal()
        self.reviewed()
        self.write("loc/PRD.md", PRD.replace("Export the visits.\n", "Export the visits.\n### Themes\nDark.\n"))
        self.accepted("apply", "--plan", "016")
        self.assertIn("### Themes\nDark.", self.text("loc/PRD.md"))
        self.assertIn("Export the visits to CSV.", self.text("loc/PRD.md"))

    def test_a_section_both_changed_is_refused(self):
        self.add_goal()
        self.reviewed()
        changed = PRD.replace("Greet a visitor.\n", "Greet a visitor.\n\nGreet in the dark too.\n")
        self.write("loc/PRD.md", changed)
        self.refused("## Goal", "someone else", command=("apply", "--plan", "016"))
        self.refused("change", command=("apply", "--plan", "016"))  # the lost line shows as a change without a basis
        self.assertEqual(self.text("loc/PRD.md"), changed)

    def test_start_again_keeps_the_drafts_and_discard_drops_them(self):
        self.add_goal()
        self.assertTrue(self.accepted("start")["continued"])
        self.assertIn("Export the visits to CSV.", self.text(f"{self.folder}/PRD.draft.md"))
        other = self.write(f"{self.folder}/mine.txt", "x")
        self.accepted("discard")
        self.assertEqual([p.name for p in other.parent.iterdir()], ["mine.txt"])
        self.assertEqual(self.text("loc/PRD.md"), PRD)

    def test_a_failed_gate_writes_nothing_and_its_copies_serve_the_resumed_plan(self):  # 035 B-11
        self.add_goal()
        self.reviewed()
        failed = PLAN.replace("**Status:** open", "**Status:** open — gate failed")
        self.write("loc/inbox/016-plan-1-easy-export.md", failed)
        self.refused("did not pass its gate", command=("apply", "--plan", "016"))
        self.assertEqual(self.text("loc/PRD.md"), PRD)
        self.assertIn("Export the visits to CSV.", self.text(f"{self.folder}/PRD.draft.md"))
        self.write("loc/inbox/016-plan-1-easy-export.md", PLAN)  # planning_resume.py passed
        self.accepted("apply", "--plan", "016")
        self.assertIn("Export the visits to CSV.", self.text("loc/PRD.md"))

    def test_the_plan_may_cite_a_decision_of_the_draft_but_is_not_ready_with_it(self):
        self.accepted("start")
        self.edit("## Directions", "- D-02: CSV only. Reason: B-01. (2026-12-02)\n\n## Directions")
        self.basis("B-01")
        plan = self.write("loc/inbox/016-plan-1-easy-export.md", PLAN.replace("- B-01\n", "- D-02\n"))
        command = [sys.executable, "-B", str(ROOT / "scripts" / "check_plan.py")]
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.project)}
        run = lambda *args: subprocess.run([*command, *args], capture_output=True, text=True, encoding="utf-8", env=env)
        self.assertNotIn("D-02", run(str(plan)).stdout)
        self.assertIn("D-02", run("--ready", str(plan)).stdout)
        self.reviewed()
        self.accepted("apply", "--plan", "016")
        self.assertNotIn("D-02", run("--ready", str(plan)).stdout)

    def test_the_summary_has_at_most_five_lines(self):  # B-59
        entry = {"file": "CLAUDE.md", "section": "## Limits", "kind": "added", "old": "", "new": "- " + "x" * 300}
        lines = frame_draft.summary([entry] * 9)
        self.assertEqual((len(lines), lines[-1]), (5, "and 5 more changes"))
        self.assertLess(max(map(len, lines)), 130)


if __name__ == "__main__":
    unittest.main()
