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

    def test_the_review_fixes_nothing_and_counts_added_criteria(self):  # AC-09, AC-22, AC-27, AC-29
        qa = read("skills/loc-orchestrate/references/qa.md")
        for part in ("Each `enough` becomes a review note too",
                     "the `design-critic` agent in `full` mode", "There is no round 7."):
            self.assertIn(part, qa)
        self.assertNotIn("`retry`", qa)
        self.assertIn("every criterion `added in run` (the user may reject one: it becomes a `deferred` file)",
                      read("skills/loc-orchestrate/references/run.md"))

    def test_the_tests_stay_blind_and_a_cut_run_keeps_what_it_saw(self):  # 033 B-70, AC-70, AC-71
        # The judge's criterion comes from the review: in the plan before loc-qa it would lead the tests.
        run_qa = read("skills/loc-orchestrate/references/qa.md")
        self.assertIn('Keep it as `**Criterion:**` in the finding (§4), not in the plan', run_qa)
        # 035 B-13: every verdict is kept, with its source and evidence, and QA is told only the number.
        self.assertIn("Write **every** finding, whatever its verdict, into `loc/state/<NNN>-findings.md`", run_qa)
        for field in ("Status", "Verdict", "Where", "What", "Source", "Evidence"):
            self.assertIn(f"**{field}:**", run_qa)
        self.assertIn("Its prompt is that line alone", run_qa)
        skill = read("skills/loc-qa/SKILL.md")
        order = [skill.index(part) for part in ("qa_state.py plan --plan <NNN>", "qa_state.py saved --plan <NNN> --tests",
                                                "## 3. Validate the tests", "qa_state.py read --plan <NNN>")]
        self.assertEqual(order, sorted(order))
        for rel in ("skills/loc-qa/SKILL.md", "agents/qa.md"):
            self.assertIn("source review", read(rel).split("## 3. ")[0], rel)
        findings = read("skills/loc-qa/references/findings.md")
        self.assertIn("the judge's `criterion` when the finding has one", findings)
        # The failure is written down before the fix, or a fixed bug would look like a false alarm.
        self.assertIn("write its name into `test` now, before any fix", findings)
        self.assertIn("It passes: `tested`, without the judge.", findings)

    def test_a_finding_that_waits_keeps_its_question(self):  # 035 B-12
        findings = read("skills/loc-qa/references/findings.md")
        self.assertIn("| `waiting for question` |", findings)
        self.assertIn("`question`: its file", findings)

    def test_a_passed_test_counts_for_the_code_it_ran_on(self):  # issue 106
        skill = read("skills/loc-qa/SKILL.md")
        findings = read("skills/loc-qa/references/findings.md")
        self.assertIn("**A passed test counts only for the code it ran on.**", skill)
        self.assertIn("One round: fix, then run, by name, only the tests that failed.", skill)
        self.assertIn("is chosen only when the code it ran on changed since", skill)
        self.assertIn("A passed test counts only for the code it ran on", read("agents/qa.md"))
        self.assertIn("No code is broken on purpose, no older code is brought back.", skill)
        self.assertNotIn("seen failing", findings + read("skills/loc-orchestrate/references/state.md")
                         + read("skills/loc-orchestrate/references/qa.md"))

    def test_the_tests_are_validated_before_any_fix(self):
        skill = read("skills/loc-qa/SKILL.md")
        findings = read("skills/loc-qa/references/findings.md")
        steps = [skill.index(f"## {n}. {name}") for n, name in
                 ((3, "Validate the tests"), (4, "Run the tests of the change"), (5, "Review what no test"), (6, "The project's `qa-*` skills"),
                  (7, "Questions, checks of the tests, then the verdict"), (8, "The other tests"), (9, "What is left"), (10, "Report"))]
        self.assertEqual(steps, sorted(steps))
        self.assertIn("No code is fixed here.", findings)
        self.assertIn("rewrite the test, never the code, and run it again, by the golden rule", findings)
        self.assertIn("It need not fail.", findings)
        self.assertNotIn("| `false` |", findings)

    def test_the_first_test_command_is_the_one_that_ran(self):  # PRD 1.2.6, 4.4.12
        setup = read("skills/loc-qa/SKILL.md").split("**No test suite yet**", 1)[1].split("\n\n", 1)[0]
        order = [setup.index(part) for part in ("run it", "`architect`", "`judge`", "document_update.py first-command")]
        self.assertEqual(order, sorted(order))
        self.assertIn("existing command", setup)
        self.assertIn("first-command", read("agents/qa.md"))

    def test_the_judge_says_what_a_failing_test_means(self):
        skill, judge = read("skills/loc-qa/SKILL.md"), read("agents/judge.md")
        self.assertIn('A failing test is never "enough".', skill)
        self.assertIn("A failing test is never `enough`.", judge)
        for word in ("`plan broke it", "`changed on purpose", "`not the plan", "`unclear`"):
            self.assertIn(word, skill)
            self.assertIn(word, judge)
        self.assertIn('`test — "<criterion>"`', judge)

    def test_an_older_test_never_changes_the_verdict(self):
        skill = read("skills/loc-qa/SKILL.md")
        verdict, other = skill.split("## 7. ", 1)[1].split("## 8. ", 1)
        self.assertIn("**NOT APPROVED** only when steps 1–7 left", verdict)
        self.assertIn("step 8 never changes it", verdict)
        self.assertIn("Old errors, challenged decisions and what a person must look at do not count.", verdict)
        self.assertNotIn("APPROVED", other.split("## 9. ")[0])
        self.assertIn("`--part old` (step 9), and in the report `old error, not caused by this plan: <test>`", other)
        self.assertIn("old error, not caused by this plan", read("agents/qa.md"))
        self.assertIn("old error, not caused by this plan", read("skills/loc-orchestrate/references/run.md"))

    def test_the_project_checks_run_before_the_verdict(self):
        step = read("skills/loc-qa/SKILL.md").split("## 6. ", 1)[1].split("## 7. ", 1)[0]
        for part in ("`qa-paths:` globs match a changed file", "It must end with a clear **PASS** or **FAIL**",
                     "update the check in the skill to the plan", "an old error (`--part old`, step 9)", "No `qa-paths:` → never run"):
            self.assertIn(part, step)

    def test_a_weakened_test_is_put_back_and_run(self):
        step = read("skills/loc-qa/SKILL.md").split("## 7. ", 1)[1].split("## 8. ", 1)[0]
        self.assertIn("is put back from there (that test, never the whole file) and run", step)
        self.assertIn("a weakened test not put back", step)

    def test_the_judge_gets_every_finding_before_any_fix(self):
        self.assertIn("The `judge` gets **every** finding", read("skills/loc-orchestrate/references/qa.md"))
        self.assertIn("at once: every finding", read("skills/loc-review/references/review.md"))
        self.assertIn("**Every finding goes to the judge**", read("skills/loc-planning/references/plan.md"))
        self.assertIn("**Not in the code → `enough`.**", read("agents/judge.md"))

    def test_qa_writes_criterion_tests_and_may_edit_the_test_plan(self):  # AC-23, AC-26
        skill = read("skills/loc-qa/SKILL.md")
        for part in ("**No test suite yet**", "Every new test enters the e2e plan of `loc/TEST-PLAN.md`",
                     "For every line `- AC-NN: …` of the plan's `## Acceptance criteria`, `(added in run)` ones included,",
                     "scripts/leftover.py --plan", "No limit on entries."):
            self.assertIn(part, skill)
        # The set grows with every plan; most of it cannot be affected by the change.
        for part in ("**Never the whole set**, also when TEST-PLAN says \"full\"", "**single tests, by name, never a whole file**",
                     "Cannot tell: leave it out, and say nothing of it.",
                     "unless the change reaches every test (say why)", "(check, also when no test is chosen)"):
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
        # 024 B-54: a question blocks dependent work; it never applies the recommended text.
        self.assertIn("**A question from the review is asked before `loc-qa` starts**", qa)
        self.assertIn("what depends on it waits for the answer, everything else goes on", read("skills/loc-qa/SKILL.md"))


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
