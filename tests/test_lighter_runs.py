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
        plan = read("skills/loc-planning/references/plan.md")
        for part in ("`- AC-NN (added in run): …`", "copy those of the decisions the plan covers",
                     "each `K<n>` of its milestones becomes an `AC-NN`, no question"):
            self.assertIn(part, plan)
        self.assertNotIn("**Criteria:**\n- K1", plan)
        self.assertNotIn("written before the code", plan)

    def test_proofs_run_no_tests_and_qa_sets_up_the_suite(self):  # AC-13, AC-21, AC-26, AC-33
        plan = read("skills/loc-planning/references/plan.md")
        for part in ("the older tests the change can break,",
                     "no milestone sets one up; the QA step of the first plan sets up the suite"):
            self.assertIn(part, plan)
        self.assertNotIn("M1 — test suite", plan)

    def test_an_old_plan_is_reworked(self):  # AC-41
        self.assertIn("needs rework (format 6)", read("skills/loc-planning/SKILL.md"))
        self.assertIn("`→ reworked into <new NNN> (<date>)`", read("skills/loc-planning/references/plan.md"))


class BrainstormAndTemplatesTest(unittest.TestCase):
    def test_a_brainstorm_keeps_criteria(self):  # AC-39
        self.assertIn("`- AC-NN (B-NN): <a check seen as met or not>`", read("skills/loc-brainstorm/SKILL.md"))
        brainstorm = read("templates/loc/inbox/brainstorm.md")
        self.assertLess(brainstorm.index("## Acceptance criteria"), brainstorm.index("## Open"))

    def test_the_plan_template_has_criteria_and_no_k_lines(self):  # AC-05
        plan = read("templates/loc/inbox/plan.md")
        self.assertIn("## Acceptance criteria", plan)
        self.assertNotIn("**Criteria:**", plan)
        self.assertNotIn("K1", plan)

    def test_the_stuck_template_follows_the_golden_rule(self):  # 024 B-57
        stuck = read("templates/loc/inbox/stuck.md")
        self.assertIn("## Left after round 6", stuck)
        self.assertNotIn("final-review", stuck)


class RunTest(unittest.TestCase):
    def test_no_red_phase_and_no_test_author(self):  # AC-04, AC-32
        self.assertFalse((ROOT / "agents" / "test-author.md").exists())
        self.assertFalse((ROOT / "skills" / "loc-orchestrate" / "references" / "tests.md").exists())
        for rel in ("skills/loc-orchestrate/references/run.md", "skills/loc-orchestrate/SKILL.md", "agents/orchestrator.md"):
            text = read(rel)
            self.assertNotIn("test-author", text, rel)
            self.assertNotIn("red gate", text, rel)
        self.assertIn("**Close the plan**, always", read("skills/loc-orchestrate/references/run.md"))

    def test_no_milestone_review_gate(self):  # AC-02
        for folder in ("skills", "agents", "scripts"):
            for path in (ROOT / folder).rglob("*.*"):
                if path.suffix in (".md", ".py") and path.name not in ("check_state.py", "migrate.py", "state.md"):
                    self.assertNotIn("M<n>/code-review", path.read_text(encoding="utf-8"), path)

    def test_the_qa_step_fixes_small_findings_and_counts_added_criteria(self):  # AC-09, AC-22, AC-27, AC-29
        qa = read("skills/loc-orchestrate/references/qa.md")
        for part in ("An `enough` Non-blocking finding of a few lines, in a file this run changed, joins the list too",
                     "the `design-critic` agent in `full` mode", "There is no round 7."):
            self.assertIn(part, qa)
        self.assertNotIn("`retry`", qa)
        self.assertIn("every criterion `added in run` (the user may reject one: it becomes a `deferred` file)",
                      read("skills/loc-orchestrate/references/run.md"))

    def test_the_tests_stay_blind_and_a_cut_run_keeps_what_it_saw(self):  # 033 B-70, AC-70, AC-71
        # The judge's criterion comes from the review: in the plan before loc-qa it would lead the tests.
        self.assertIn('Keep it as `"criterion"` in the finding (§4), not in the plan',
                      read("skills/loc-orchestrate/references/qa.md"))
        findings = read("skills/loc-qa/references/findings.md")
        self.assertIn("the judge's `criterion` when the finding has one", findings)
        # The failure is written down before the fix, or a fixed bug would look like a false alarm.
        self.assertIn("write its name into `test` now, before any fix", findings)
        self.assertIn("It passes: `tested`, without the judge.", findings)

    def test_a_passed_test_is_never_run_again(self):  # issue 106
        skill = read("skills/loc-qa/SKILL.md")
        findings = read("skills/loc-qa/references/findings.md")
        self.assertIn("a test that passed is never run again**, also after a fix", skill)
        self.assertIn("none has to fail first, none runs on code broken on purpose or older code", skill)
        self.assertNotIn("seen failing", findings + read("skills/loc-orchestrate/references/state.md")
                         + read("skills/loc-orchestrate/references/qa.md"))
        self.assertIn("Each round runs, by name, only the tests that have not passed.", skill)
        self.assertIn("Leave out each that passed in steps 3–4", skill)
        self.assertNotIn("Run the tests of steps 2 and 3", skill)
        self.assertIn("1. **It is about a test**", findings)
        self.assertIn("A test that passed is never run again", read("agents/qa.md"))

    def test_qa_writes_criterion_tests_and_may_edit_the_test_plan(self):  # AC-23, AC-26
        skill = read("skills/loc-qa/SKILL.md")
        for part in ("**No test suite yet**", "Every new test enters the e2e plan of `loc/TEST-PLAN.md`",
                     "For every line `- AC-NN: …` of the plan's `## Acceptance criteria`, `(added in run)` ones included,",
                     "**fixing nothing**", "drops none", "scripts/leftover.py --plan", "No limit on entries."):
            self.assertIn(part, skill)
        # The set grows with every plan; most of it cannot be affected by the change.
        for part in ("**Never the whole set**, also when TEST-PLAN says \"full\"", "**single tests, by name, never a whole file**",
                     "Cannot tell: leave it out.",
                     "unless the change reaches every test (say why)", "(check, also when no test is chosen)", "how many test files were left out"):
            self.assertIn(part, skill)
        for rel in ("skills/loc-qa/SKILL.md", "agents/qa.md", "skills/loc-orchestrate/references/qa.md",
                    "skills/loc-planning/references/plan.md", "templates/CLAUDE.md", "templates/loc/TEST-PLAN.md",
                    "templates/loc/inbox/user.md", "README.md", "scenarios/06-qa-step-at-plan-end.md"):
            self.assertNotRegex(read(rel), r"(?i)whole e2e|runs the whole (suite|set)|\| full, in", rel)
        debug = read("skills/loc-debug/references/debug.md")
        self.assertIn("only the tests the fix can break", debug)
        self.assertNotIn("fast suite", debug)
        self.assertNotIn("Change test files", skill)  # 024 B-35: loc-qa fixes the code too
        agent = read("agents/qa.md")
        self.assertIn("loc/TEST-PLAN.md", agent)
        self.assertIn("**Fix by the golden rule.**", agent)
        self.assertRegex(agent, r"(?m)^tools:.*\bSendMessage\b")  # a lost report is asked for again


class JudgeTest(unittest.TestCase):
    def test_a_real_defect_gets_a_criterion_or_a_question(self):  # AC-19, AC-20
        judge = read("agents/judge.md")
        for part in ("A real defect never passes for lack of a criterion", "never from the code",
                     "`question — <what is undecided>; add to loc/PRD.md (or CLAUDE.md): \"<recommended text>\"`",
                     "3. **Unsure → `fix`.**"):
            self.assertIn(part, judge)
        qa = read("skills/loc-orchestrate/references/qa.md")
        # 024 B-54: a question never stops the run; it goes to the plan's U file and the work goes on.
        self.assertIn("Send it through `leftover.py --part questions` with the judge's recommended text. The work goes on.", qa)


class ReworkFrameTest(unittest.TestCase):
    def frame(self, status: str) -> dict:
        SCRATCH.mkdir(parents=True, exist_ok=True)
        project = Path(tempfile.mkdtemp(dir=SCRATCH))
        self.addCleanup(shutil.rmtree, project, True)
        (project / "loc" / "inbox").mkdir(parents=True)
        (project / "loc" / "inbox" / "012-plan-1-easy-x.md").write_text(f"# Plan\n\n**Status:** {status}\n", encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
        out = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "frame.py"), "--project", str(project)],
                             capture_output=True, text=True, encoding="utf-8", env=env)
        return json.loads(out.stdout)

    def test_plans_to_rework_are_listed(self):  # AC-41
        self.assertEqual(self.frame("needs rework (format 6)").get("rework"), ["012"])

    def test_other_plans_are_not(self):
        self.assertNotIn("rework", self.frame("ready"))


if __name__ == "__main__":
    unittest.main()
