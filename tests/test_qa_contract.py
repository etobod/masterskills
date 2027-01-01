"""loc-qa's contract: only inside a plan run, own test directories, honest results (035 B-14, PRD 4.4.5-4.4.15)."""
import json
import re
import sys
import unittest
from pathlib import Path

from tests.test_hooks import decision, run_hook, scratch_dir

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scenarios"))
import run as scenarios  # noqa: E402
sys.path.insert(0, str(ROOT / "tests"))
from test_scripts import needs_shell  # noqa: E402


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def step(number: int) -> str:
    return read("skills/loc-qa/SKILL.md").split(f"\n## {number}. ", 1)[1].split("\n## ", 1)[0]


class OnlyInAPlanRunTest(unittest.TestCase):
    def gate(self, args, phase: str = "qa", prd: bool = True, skill: str = "masterskills:loc-qa", **data) -> dict:
        project = scratch_dir(self)
        (project / "loc" / "state").mkdir(parents=True)
        if prd:
            (project / "loc" / "PRD.md").write_text("# PRD\n", encoding="utf-8")
        if phase:
            (project / "loc" / "state" / "018.json").write_text(json.dumps({"phase": phase}), encoding="utf-8")
        given = {"skill": skill} if args is ... else {"skill": skill, "args": args}
        return run_hook("skill_gate.py", {"cwd": str(project), "hook_event_name": "PreToolUse", "tool_name": "Skill",
                                          "tool_input": given, **data}, {"CLAUDE_PROJECT_DIR": str(project)})

    def test_the_orchestrator_starts_it_for_its_plan(self):
        self.assertEqual(self.gate("plan 018"), {})
        self.assertEqual(self.gate("plan 018", skill="loc-qa"), {})

    def test_any_other_call_is_refused(self):
        for args, phase in ((..., "qa"), ("", "qa"), ("018", "qa"), ("plan 018 model", "qa"), ("plan 018 F1 is broken", "qa"),
                            ("plan 019", "qa"), ("plan 018", "review"), ("plan 018", "done"), ("plan 018", None)):
            with self.subTest(args=args, phase=phase):
                out = self.gate(args, phase)
                self.assertEqual(decision(out), "deny")
                reason = out["hookSpecificOutput"]["permissionDecisionReason"]
                self.assertIn("loc-orchestrate", reason)
                self.assertIn("loc-debug", reason)
        self.assertEqual(decision(self.gate("plan 018", prd=False)), "deny")

    def test_a_typed_command_is_refused_even_during_the_step(self):
        for prompt in ("/loc-qa", "/masterskills:loc-qa plan 018"):
            out = self.gate(..., hook_event_name="UserPromptSubmit", prompt=prompt)
            self.assertEqual(out.get("decision"), "block", prompt)
        self.assertEqual(self.gate(..., hook_event_name="UserPromptSubmit", prompt="what does loc-qa do?"), {})

    def test_opencode_which_passes_no_arguments_needs_a_plan_in_its_qa_step(self):
        self.assertEqual(self.gate(None), {})
        self.assertEqual(decision(self.gate(None, "review")), "deny")
        self.assertIn("args: null", read("opencode/plugin/masterskills.ts"))

    def test_the_texts_offer_no_other_way_in(self):
        skill, agent = read("skills/loc-qa/SKILL.md"), read("agents/qa.md")
        for text in (skill, agent):
            self.assertNotRegex(text, r"(?i)without a plan|no plan:|or HEAD|uncommitted changes, without|at any time")
        self.assertIn('argument-hint: "plan <NNN>"', skill)
        self.assertNotIn("Use when the user asks", skill)
        self.assertIn("only within `loc-orchestrate`", step(1))


class HonestResultsTest(unittest.TestCase):
    def test_each_test_has_its_own_directory(self):
        for part in ("`loc/tmp/qa-<NNN>-<test>-<id>/`", "`.qa-owner`", "`<NNN> <test>`", "after PASS and after FAIL",
                     "never the system's temporary folder", "`loc/state/<NNN>/qa/`"):
            self.assertIn(part, step(2))
        self.assertIn("scripts/qa_temp.py clean --plan <NNN> --tests", step(8))
        agent = read("agents/qa.md")
        self.assertNotIn("a temporary folder", agent)
        self.assertIn("qa_temp.py", agent)

    def test_zero_tests_never_pass(self):
        self.assertIn("A command that ran zero tests is not a PASS", read("agents/qa.md"))
        self.assertIn("Zero tests run is never a PASS", step(4))

    def test_a_corrected_expectation_keeps_its_history(self):
        self.assertIn("the old expectation, the new one and its source", step(4))
        self.assertIn("`loc/state/<NNN>/qa/expectations.md`", step(4))

    def test_an_old_error_is_first_a_wrong_test_or_wrong_code(self):
        for text in (step(6), step(8)):
            self.assertIn("`not the plan`", text)
        old = step(8).split("`not the plan`", 1)[1].split("\n- ", 1)[0]
        self.assertLess(old.index("`test`"), old.index("`code`"))
        self.assertIn("run it again", old)
        self.assertIn("neither the test nor the code changes", old)
        self.assertRegex(read("agents/judge.md"), r"`not the plan — [^`]+`, then `test` or `code`")

    def test_the_supplement_never_grows(self):
        text = step(8)
        self.assertIn("only the tests that failed and those that directly test what the fix changed", text)
        self.assertIn("never step 4 again", text)
        self.assertIn("Cannot tell: leave it out, and say nothing of it.", text)
        for rel in ("skills/loc-qa/SKILL.md", "agents/qa.md", "README.md", "skills/loc-orchestrate/references/run.md"):
            self.assertNotRegex(read(rel), r"(?i)test files were left out|how many (test files|tests) (were )?left", rel)

    def test_the_report_names_every_file_it_saved(self):
        self.assertIn("every file you wrote or changed", step(10))
        self.assertRegex(read("agents/qa.md").split("## Report", 1)[1], r"every file you wrote or changed")

    def test_the_first_command_and_the_waiting_question_stay(self):  # plans 96 and 102
        self.assertIn('first-command --command "<exactly that command>"', step(1))
        self.assertIn("An existing command is used, never changed.", step(1))
        self.assertIn("| `waiting for question` |", read("skills/loc-qa/references/findings.md"))


class ReadmeTest(unittest.TestCase):
    def test_the_readme_says_what_qa_does_now(self):
        readme = read("README.md")
        row = next(line for line in readme.splitlines() if line.startswith("| `loc-qa` |"))
        self.assertIn("only within `loc-orchestrate`", row)
        self.assertNotIn("at any time", row)
        for part in ("before it opens the review", "`loc/state/<NNN>-findings.md`", "`## Review traceability`",
                     "`loc/tmp/qa-<plan>-<test>-<id>/`", "a wrong old test is corrected"):
            self.assertIn(part, readme)


class ScenarioTest(unittest.TestCase):
    """07 and 08 reach loc-qa the only way there is: through the plan's run."""

    @needs_shell("bash", "SCENARIO_BASH")
    def test_the_setup_is_a_plan_in_its_qa_step(self):
        for number in ("07", "08"):
            with self.subTest(number):
                scenario = scenarios.parse(scenarios.find(number))
                self.assertTrue(all(line.startswith("/masterskills:loc-orchestrate") for line in scenario["steps"]))
                project = scratch_dir(self) / number
                scenarios.prepare(scenario, project, ROOT)
                state = json.loads((project / "loc" / "state" / "001.json").read_text(encoding="utf-8"))
                self.assertEqual(state["phase"], "qa")
                for script, rel in (("check_state.py", "loc/state/001.json"),
                                    ("check_plan.py", "loc/inbox/001-plan-1-easy-text.md")):
                    out = self.script(project, script, rel)
                    self.assertTrue(json.loads(out)["ok"], out)
                statuses = {row["id"]: row["status"] for row in scenarios.check(scenario, project, ROOT)}
                self.assertIn("FAIL", statuses.values())  # nothing has run yet

    def script(self, project: Path, name: str, rel: str) -> str:
        import os
        import subprocess
        return subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / name), rel], cwd=project, capture_output=True,
                              text=True, encoding="utf-8", env={**os.environ, "CLAUDE_PROJECT_DIR": str(project)}).stdout

    def test_an_old_pass_is_not_shown_as_current(self):
        for number in ("07", "08"):
            result = scenarios.sections(scenarios.find(number).read_text(encoding="utf-8"))["Result"]
            self.assertRegex(result, r"(?m)^(RESULT: NOT RUN|EVIDENCE: \S+)$")  # a PASS only with this form's evidence


if __name__ == "__main__":
    unittest.main()
