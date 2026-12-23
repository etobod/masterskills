"""Format 8 (brainstorm 031): loc/PRD.md and CLAUDE.md hold only what is current, reviewed once by loc-init."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
SCRATCH = ROOT / "tmp" / "scratch" / "tests"
sys.path.insert(0, str(SCRIPTS))

import format_check  # noqa: E402
import migrate  # noqa: E402
import prd_lint  # noqa: E402
from tests.test_format7 import COMMANDS, PRD_FRAME, WEIGHED  # noqa: E402


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


class PrdLintTest(unittest.TestCase):
    def test_finds_decision_history_and_states_between_plans(self):
        text = ("## Decisions\n"
                "- D-01: Notes are NDJSON. Reason: appends. (2026-01-01)\n"
                "- D-04: Exports are CSV. Reason: Excel. replaces D-02: users asked.\n"
                "- D-05: Ten items a page; the rest of D-03 still holds, partly replaced.\n"
                "- D-06: The cache lives in memory until plan 4.\n"
                "- D-07: Old reports, extended by D-05.\n")
        self.assertEqual([hit["line"] for hit in prd_lint.hits(text)], [3, 4, 5, 6])

    def test_an_ordinary_word_and_the_template_comment_pass(self):
        text = ("## Goal\nThe tool replaces a paper form.\n\n## Decisions\n"
                "<!-- A changed decision keeps its number.\n- D-01: x. replaces D-00: y. -->\n"
                "- D-01: The form is replaced by one page. Reason: fewer steps. (2026-01-01)\n")
        self.assertEqual(prd_lint.hits(text), [])

    def test_a_decision_that_names_another_passes(self):  # review 032 #4
        text = ("- D-05: Imports reuse the parser of D-02 and extend it to JSON. Reason: one parser.\n"
                "- D-06: The CSV export extends the column set of D-02. Reason: Excel.\n")
        self.assertEqual(prd_lint.hits(text), [])

    def test_crlf_lines_are_counted_like_lf(self):
        self.assertEqual(prd_lint.hits("# PRD\r\n\r\n- D-02: x. replaces D-01: y.\r\n")[0]["line"], 3)


class Project:
    def setUp(self):
        SCRATCH.mkdir(parents=True, exist_ok=True)
        self.project = Path(tempfile.mkdtemp(dir=SCRATCH))
        self.addCleanup(shutil.rmtree, self.project, ignore_errors=True)
        subprocess.run(["git", "init", "-q"], cwd=self.project, check=True)

    def format_7_project(self, prd: str = PRD_FRAME, decisions: str = "") -> None:
        loc = self.project / "loc"
        (loc / "inbox" / "done").mkdir(parents=True)
        (loc / "VERSION").write_text("6\n", encoding="utf-8")
        (loc / "PRD.md").write_text(f"# PRD\n\n{prd}\n## Decisions\n{decisions}\n## Priorities\n\n## Directions\n",
                                    encoding="utf-8")
        (self.project / "CLAUDE.md").write_text(f"# demo\n\n## Commands\n{COMMANDS}\n{WEIGHED}", encoding="utf-8")
        out = self.migrate()
        self.assertEqual(out["to"], 7, out["failed"])

    def migrate(self) -> dict:
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "migrate.py"), "--project", str(self.project)],
                                capture_output=True, text=True, encoding="utf-8", env=os.environ.copy())
        return json.loads(result.stdout)

    def review_done(self) -> None:
        (self.project / format_check.REVIEW).write_text(
            "# PRD review\n\n- D-02: old wording.\n\nPRD review: done 2026-12-22\n", encoding="utf-8")


class MigrationTo8Test(Project, unittest.TestCase):
    def test_format_8_waits_for_the_review_of_loc_init(self):  # AC-05
        self.format_7_project()
        self.assertEqual(migrate.FORMAT, 8)
        out = self.migrate()
        self.assertEqual((out["from"], out["to"]), (7, 7))
        self.assertEqual(len(out["failed"]), 1, out["failed"])
        self.assertTrue(out["failed"][0].startswith("P8-01 (loc-init reviewing)"), out["failed"])
        self.assertEqual(read(self.project / "loc" / "VERSION").strip(), "7")
        self.review_done()
        out = self.migrate()
        self.assertEqual((out["from"], out["to"], out["failed"]), (7, 8, []))
        result = format_check.check(self.project)
        self.assertTrue(result["ok"], format_check.failed(result))

    def test_history_left_in_the_prd_fails_after_the_review_too(self):  # AC-05
        self.format_7_project(decisions="- D-03: CSV. Reason: Excel. replaces D-01: asked.\n")
        self.review_done()
        out = self.migrate()
        self.assertEqual(out["to"], 7)
        self.assertIn("history in loc/PRD.md", out["failed"][0])

    def test_a_state_between_plans_in_claude_md_fails_too(self):  # 032 B-01
        self.format_7_project()
        self.review_done()
        claude = self.project / "CLAUDE.md"
        claude.write_text(claude.read_text(encoding="utf-8").replace(
            "## Invariants\n", "## Invariants\n- The cache stays in memory until plan 4.\n"), encoding="utf-8")
        out = self.migrate()
        self.assertEqual(out["to"], 7)
        self.assertIn("history in CLAUDE.md, line", " ".join(out["failed"]))
        self.assertNotIn("loc/PRD.md, line", " ".join(out["failed"]))

    def test_a_line_the_user_kept_reaches_format_8(self):  # review 032 #4
        line = "- D-03: CSV. Reason: Excel. replaces D-01: asked."
        self.format_7_project(decisions=line + "\n")
        self.review_done()
        review = self.project / format_check.REVIEW
        review.write_text(review.read_text(encoding="utf-8") + f"Kept: {line} — the user wants the reason kept\n",
                          encoding="utf-8")
        out = self.migrate()
        self.assertEqual((out["to"], out["failed"]), (8, []))

    def test_a_kept_line_exempts_only_itself(self):  # review 034 #9
        old, new = "- D-01 — CSV, replaces D-02 — asked", "- D-01 — JSON, replaces D-02 — asked again"
        self.assertEqual(prd_lint.hits(old, (f"{old} — the reason matters",)), [])
        self.assertEqual(len(prd_lint.hits(new, (f"{old} — the reason matters",))), 1)
        self.assertEqual(len(prd_lint.hits(old, (old,))), 1, "a kept line needs its reason")

    def test_a_prd_with_nothing_written_needs_no_review(self):
        # A project whose frame is still empty is asked the frame first (P7-02); nothing to review yet.
        self.assertTrue(self.fresh_project_has_no_review_item())

    def fresh_project_has_no_review_item(self) -> bool:
        loc = self.project / "loc"
        loc.mkdir()
        (loc / "PRD.md").write_text("# PRD\n\n## Goal\n\n## Core idea\n\n## Scenarios\n\n## Decisions\n"
                                    "<!-- - D-01: example. -->\n", encoding="utf-8")
        return format_check.prd_review(self.project, migrating=True) == ""

    def test_the_old_decisions_comment_is_rewritten(self):
        self.format_7_project(decisions="<!-- Lasting decisions plans follow instead of restating them, one line each:\n"
                                        "- D-01: <decision>. Reason: <why>. (<date>)\n"
                                        f"{migrate.OLD_DECISIONS} -->\n")
        self.review_done()
        out = self.migrate()
        self.assertEqual(out["to"], 8, out["failed"])
        prd = read(self.project / "loc" / "PRD.md")
        self.assertNotIn("replaces D-", prd)
        self.assertIn("keeps its number and is rewritten in full", prd)

    def test_the_review_item_is_in_the_reference_and_the_list(self):
        reference = read(ROOT / "skills" / "loc-init" / "references" / "format.md")
        self.assertIn("| P8-01 |", reference)
        self.assertIn("PRD review: done <date>", reference)
        self.assertIn("loc/state/prd-review.md", reference)
        self.assertIn("P8-01", [item[0] for item in format_check.ITEMS])
        self.assertIn("P8-01", read(ROOT / "skills" / "loc-init" / "SKILL.md"))


class TextTest(unittest.TestCase):
    def test_decisions_carry_no_history(self):  # B-03
        for path in ("skills/loc-planning/references/prd.md", "agents/architect.md", "templates/loc/PRD.md"):
            text = read(ROOT / path)
            self.assertNotIn("replaces D-", text.replace("never `replaces`", ""), path)
        prd = read(ROOT / "skills/loc-planning/references/prd.md")
        self.assertIn("keeps its number and is rewritten in full", prd)
        self.assertIn("scripts/prd_lint.py", prd)
        self.assertIn("**rewrite**", read(ROOT / "agents/architect.md"))

    def test_the_prd_check_lists_what_goes_away(self):  # AC-01
        prd = read(ROOT / "skills/loc-planning/references/prd.md")
        before = prd.split("**Before the plan**", 1)[1]
        self.assertIn("**What goes away.**", before)
        self.assertIn("grep `loc/PRD.md` and `CLAUDE.md`", before)
        for name in ("**Goes away**", "**Changes**", "**Is added**"):
            self.assertIn(name, before)
        self.assertIn("never into the PRD", prd)

    def test_code_answers_are_cited_not_asked(self):  # AC-03
        plan = read(ROOT / "skills/loc-planning/references/plan.md")
        self.assertIn("**What works today is cited, never asked.**", plan)
        self.assertIn("`New: <", plan)
        self.assertIn("**cited**", read(ROOT / "agents/architect.md"))
        # Review 032 #2: every caller of Decide says what a `cited` answer does.
        self.assertIn("**cited**: its `file:line` goes into `## Code context`", plan)
        self.assertIn("a `cited` one with its `file:line`", read(ROOT / "skills/loc-orchestrate/references/run.md"))

    def test_not_defended_against_is_not_put_to_the_user(self):  # AC-04
        for path in ("skills/loc-planning/SKILL.md", "skills/loc-planning/references/plan.md"):
            text = read(ROOT / path)
            self.assertNotIn("for the user to accept", text, path)
            self.assertIn("in plain words", text, path)

    def test_a_direction_change_reopens_the_prd_check(self):  # AC-02
        skill = read(ROOT / "skills/loc-planning/SKILL.md")
        questions = skill.split("## 4. Questions", 1)[1]
        self.assertIn("After every answer round rewrite the record", questions)
        self.assertIn("`Input: <key>`", questions)
        self.assertIn('date "+%Y-%m-%d %H:%M:%S"', skill)


if __name__ == "__main__":
    unittest.main()
