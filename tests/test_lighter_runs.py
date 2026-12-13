"""Brainstorm 022, plan B1: lighter plan runs, acceptance criteria and format 6, as the texts state them."""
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


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


class PlanningTest(unittest.TestCase):
    def test_no_pm_for_the_only_open_plan(self):  # AC-01
        plan = read("skills/loc-planning/references/plan.md")
        self.assertIn("With this plan the only open one, no `pm`: its group stays.", plan)
        self.assertIn("none for the only open plan", read("skills/loc-planning/SKILL.md"))

    def test_limits_follow_one_review_per_plan(self):  # AC-08
        self.assertIn("`easy` 24, `medium` 16, `hard` 12", read("skills/loc-planning/references/plan.md"))

    def test_criteria_come_from_the_input(self):  # AC-17, AC-24, AC-25, AC-39
        skill = read("skills/loc-planning/SKILL.md")
        for part in ("one blocking `AskUserQuestion`", "`Criteria: accepted <date>`", "A hook refuses the planner without it."):
            self.assertIn(part, skill)
        plan = read("skills/loc-planning/references/plan.md")
        for part in ("`- AC-NN (added in run): …`", "the note's `Criteria: accepted <date>` line holds them",
                     "each `K<n>` of its milestones becomes an `AC-NN`, no question"):
            self.assertIn(part, plan)
        self.assertNotIn("**Criteria:**\n- K1", plan)
        self.assertNotIn("written before the code", plan)

    def test_proofs_run_their_own_tests_and_qa_sets_up_the_suite(self):  # AC-13, AC-21, AC-26, AC-33
        plan = read("skills/loc-planning/references/plan.md")
        for part in ("runs only the test files of the parts it changes", "QA runs the whole suite once at the end.",
                     "no milestone sets one up; the QA step of the first plan sets up the suite", "`**No tests:** documents only`"):
            self.assertIn(part, plan)
        self.assertNotIn("M1 — test suite", plan)

    def test_an_old_plan_is_reworked(self):  # AC-41
        self.assertIn("needs rework (format 6)", read("skills/loc-planning/SKILL.md"))
        self.assertIn("`→ reworked into <new NNN> (<date>)`", read("skills/loc-planning/references/plan.md"))


class BrainstormAndTemplatesTest(unittest.TestCase):
    def test_a_brainstorm_keeps_criteria(self):  # AC-39
        self.assertIn("`- AC-NN (B-NN): <a check that can be seen as met or not>`", read("skills/loc-brainstorm/SKILL.md"))
        brainstorm = read("templates/loc/inbox/brainstorm.md")
        self.assertLess(brainstorm.index("## Acceptance criteria"), brainstorm.index("## Open"))

    def test_the_plan_template_has_criteria_and_no_k_lines(self):  # AC-05
        plan = read("templates/loc/inbox/plan.md")
        self.assertIn("## Acceptance criteria", plan)
        self.assertNotIn("**Criteria:**", plan)
        self.assertNotIn("K1", plan)

    def test_the_stuck_template_has_a_qa_section(self):  # AC-28
        stuck = read("templates/loc/inbox/stuck.md")
        self.assertIn("qa", stuck)
        self.assertNotIn("final-review", stuck)


class RunTest(unittest.TestCase):
    def test_no_red_phase_and_no_test_author(self):  # AC-04, AC-32
        self.assertFalse((ROOT / "agents" / "test-author.md").exists())
        self.assertFalse((ROOT / "skills" / "loc-orchestrate" / "references" / "tests.md").exists())
        for rel in ("skills/loc-orchestrate/references/run.md", "skills/loc-orchestrate/SKILL.md", "agents/orchestrator.md"):
            text = read(rel)
            self.assertNotIn("test-author", text, rel)
            self.assertNotIn("red gate", text, rel)
        self.assertIn("the fix also becomes an acceptance criterion `(added in run)` derived from the rating, whose test QA writes",
                      read("skills/loc-orchestrate/references/run.md"))

    def test_no_milestone_review_gate(self):  # AC-02
        for folder in ("skills", "agents", "scripts"):
            for path in (ROOT / folder).rglob("*.*"):
                if path.suffix in (".md", ".py") and path.name not in ("check_state.py", "migrate.py", "state.md"):
                    self.assertNotIn("M<n>/code-review", path.read_text(encoding="utf-8"), path)

    def test_the_qa_step_fixes_small_findings_and_counts_added_criteria(self):  # AC-09, AC-22, AC-27, AC-29
        qa = read("skills/loc-orchestrate/references/qa.md")
        for part in ("An `enough` Non-blocking finding of a few lines in a file this run changed is fixed in the same round too, with no review note and no `deferred` file.",
                     "That round counts toward the 3.", "the `design-critic` agent in `full` mode", "A `retry` gives rounds 4–6, once."):
            self.assertIn(part, qa)
        self.assertIn("every criterion `added in run` (the user may reject one: it becomes a `deferred` file)",
                      read("skills/loc-orchestrate/references/run.md"))

    def test_qa_writes_criterion_tests_and_may_edit_the_test_plan(self):  # AC-23, AC-26
        skill = read("skills/loc-qa/SKILL.md")
        for part in ("**Change test files and `loc/TEST-PLAN.md` only**", "**No test suite yet**",
                     "For every line `- AC-NN: …` of the plan's `## Acceptance criteria`, `(added in run)` ones included:"):
            self.assertIn(part, skill)
        self.assertIn("loc/TEST-PLAN.md", read("agents/qa.md"))


class JudgeTest(unittest.TestCase):
    def test_a_real_defect_gets_a_criterion_or_a_question(self):  # AC-19, AC-20
        judge = read("agents/judge.md")
        for part in ("A real defect never passes for lack of a criterion", "never from the code",
                     "`question — <what is undecided>; add to loc/PRD.md (or CLAUDE.md): \"<recommended text>\"`",
                     "3. **Unsure → `fix`.**"):
            self.assertIn(part, judge)
        qa = read("skills/loc-orchestrate/references/qa.md")
        self.assertIn("after the answer, add the text, then the criterion, and run the round again", qa)


class ReworkFrameTest(unittest.TestCase):
    def frame(self, status: str) -> dict:
        SCRATCH.mkdir(parents=True, exist_ok=True)
        project = Path(tempfile.mkdtemp(dir=SCRATCH))
        self.addCleanup(shutil.rmtree, project, True)
        (project / "loc" / "inbox").mkdir(parents=True)
        (project / "loc" / "inbox" / "012-plan-1-easy-x.md").write_text(f"# Plan\n\n**Status:** {status}\n", encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
        out = subprocess.run([sys.executable, str(ROOT / "scripts" / "frame.py"), "--project", str(project)],
                             capture_output=True, text=True, encoding="utf-8", env=env)
        return json.loads(out.stdout)

    def test_plans_to_rework_are_listed(self):  # AC-41
        self.assertEqual(self.frame("needs rework (format 6)").get("rework"), ["012"])

    def test_other_plans_are_not(self):
        self.assertNotIn("rework", self.frame("ready"))


if __name__ == "__main__":
    unittest.main()
