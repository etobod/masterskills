"""Tests for hooks/agent_gate.py: the PreToolUse gate on starting the planner and orchestrator agents."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Test projects go outside the plugin (CLAUDE.md rule 1, loc/TEST-PLAN.md (e)).
SCRATCH = Path("C:/BC/tmp/masterskills/tests")

sys.path.insert(0, str(ROOT / "scripts"))
from migrate import FORMAT  # noqa: E402  the current loc/ format the gate compares with

PRD = ("# PRD\n\n## Goal\nGreet.\n\n## Core idea\n- Fast.\n\n"
       "## Scenarios\n1. A visitor is greeted.\n")
CLAUDE = "## Commands\n- Tests: `npm test`\n- Fast tests: none yet\n\n## Invariants\n- none\n\n## Limits\n- none\n\n## User language\nEnglish\n"
QUESTION_NAME = "021-question-prd-export.md"
QUESTION = ("# 021 — PRD: does the export stay in scope?\n\n"
            "**Type:** question\n"
            "**Status:** open\n"
            "**Created:** 2026-12-12 10:00\n"
            "**Source:** loc/inbox/014-brainstorm-export.md\n"
            "**Created by:** loc-planning\n\n"
            "## Question\nThe input adds a CSV export; loc/PRD.md does not mention exports.\n")


BRAINSTORM = """# 014 — Export

**Type:** brainstorm
**Status:** approved 2026-12-01

## Decisions
- B-01: export to CSV (code: none)

## Acceptance criteria
- AC-01 (B-01): the export writes one line per entry
"""
HIDDEN = BRAINSTORM.replace("2026-12-01\n", "2026-12-01\n**Hidden:** made by loc-planning\n")


def run_hook(project: Path, data: dict) -> dict:
    result = subprocess.run(
        [sys.executable, "-B", str(ROOT / "hooks" / "agent_gate.py")],
        input=json.dumps({**data, "cwd": str(project)}), capture_output=True, text=True, encoding="utf-8",
        env={**os.environ, "CLAUDE_PROJECT_DIR": str(project)}, check=True,
    )
    return json.loads(result.stdout) if result.stdout.strip() else {}


def decision(output: dict) -> str:
    return output.get("hookSpecificOutput", {}).get("permissionDecision", "")


def reason(output: dict) -> str:
    return output.get("hookSpecificOutput", {}).get("permissionDecisionReason", "")


def agent_start(subagent_type: str, prompt: str) -> dict:
    return {"tool_name": "Agent",
            "tool_input": {"subagent_type": subagent_type, "description": "start", "prompt": prompt}}


def planner(key: str = "014") -> dict:
    return agent_start("masterskills:planner",
                       f"Input: {key}\nNote: loc/state/plan-{key}.md\nProcedure: references/plan.md\n")


def orchestrator() -> dict:
    return agent_start("masterskills:orchestrator", "Plan: loc/inbox/016-plan-x.md\n")


class AgentGateTest(unittest.TestCase):
    def project(self, frame: bool = True, version: int = None, inputs: tuple = ("014",)) -> Path:
        SCRATCH.mkdir(parents=True, exist_ok=True)
        project = Path(tempfile.mkdtemp(dir=SCRATCH))
        self.addCleanup(shutil.rmtree, project, True)
        (project / "loc" / "inbox" / "done").mkdir(parents=True)
        (project / "loc" / "state").mkdir(parents=True)
        (project / "loc" / "VERSION").write_text(f"{FORMAT if version is None else version}\n", encoding="utf-8")
        if frame:
            (project / "loc" / "PRD.md").write_text(PRD, encoding="utf-8")
            (project / "CLAUDE.md").write_text(CLAUDE, encoding="utf-8")
        for key in inputs:
            (project / "loc" / "inbox" / f"{key}-brainstorm-x.md").write_text(BRAINSTORM, encoding="utf-8")
        return project

    def assert_denied(self, out: dict, *phrases: str) -> None:
        self.assertEqual(decision(out), "deny")
        text = reason(out)
        self.assertTrue(text.startswith("masterskills: "), text)
        for phrase in phrases:
            self.assertIn(phrase, text)

    def test_allows_a_planner_on_an_approved_brainstorm(self):
        self.assertNotEqual(decision(run_hook(self.project(), planner("014"))), "deny")

    def test_every_input_is_an_inbox_number(self):  # B-60
        project = self.project()
        self.assert_denied(run_hook(project, planner("csv-export")), "csv-export", "hidden brainstorm")
        no_input = agent_start("masterskills:planner", "Plan the CSV export from loc/inbox/014.\n")
        self.assert_denied(run_hook(project, no_input), "Input:", "hidden brainstorm")
        self.assert_denied(run_hook(project, planner("099")), "099")

    def test_an_open_brainstorm_is_no_input_yet(self):  # B-58
        project = self.project()
        path = project / "loc" / "inbox" / "014-brainstorm-x.md"
        path.write_text(BRAINSTORM.replace("approved 2026-12-01", "open"), encoding="utf-8")
        self.assert_denied(run_hook(project, planner("014")), "still open")

    def test_a_question_needs_its_answer_and_a_plan_its_rework(self):
        project = self.project()
        inbox = project / "loc" / "inbox"
        question = "# 017 — x\n\n**Type:** question\n**Status:** open\n**Source:** conversation\n\n## Resolution\n"
        active = inbox / "017-U-question-x.md"
        active.write_text(question + "<empty until answered>\n", encoding="utf-8")
        self.assert_denied(run_hook(project, planner("017")), "no answer yet")
        active.write_text(question + "A (2026-12-02)\n", encoding="utf-8")
        self.assert_denied(run_hook(project, planner("017")), "remove U", "inbox_owner.py")
        active.rename(inbox / "017-question-x.md")
        self.assertNotEqual(decision(run_hook(project, planner("017"))), "deny")
        (inbox / "017-question-x.md").rename(inbox / "done" / "017-U-question-x.md")
        self.assertNotEqual(decision(run_hook(project, planner("017"))), "deny")
        (inbox / "020-question-legacy.md").write_text(question.replace("017", "020") + "<empty until answered>\n",
                                                       encoding="utf-8")
        self.assert_denied(run_hook(project, planner("020")), "no answer yet")
        plan = "# 018 — Plan: x\n\n**Type:** plan\n**Status:** {}\n"
        (inbox / "018-plan-1-easy-x.md").write_text(plan.format("open"), encoding="utf-8")
        self.assert_denied(run_hook(project, planner("018")), "is a plan already")
        (inbox / "018-plan-1-easy-x.md").write_text(plan.format("needs rework (format 6)"), encoding="utf-8")
        self.assertNotEqual(decision(run_hook(project, planner("018"))), "deny")

    def test_a_user_input_needs_an_answer_and_ownership(self):
        user = ("# 019 — x\n\n**Type:** user\n**Source:** conversation\n\n"
                "## Interim\nA\n\n## Resolution\n{}")
        cases = (
            ("", "019-U-user-x.md", "<empty until answered>", True, "no answer yet"),
            ("", "019-user-x.md", "<empty until answered>", True, "no answer yet"),
            ("", "019-U-user-x.md", "Yes (2026-12-31)", True, "remove U"),
            ("", "019-user-x.md", "Yes (2026-12-31)", False, ""),
            ("done", "019-U-user-x.md", "Yes (2026-12-31)", False, ""),
            ("done", "019-user-x.md", "<empty until answered>", True, "no answer yet"),
        )
        for folder, name, answer, denied, phrase in cases:
            with self.subTest(folder=folder, name=name, answer=answer):
                project = self.project(inputs=())
                (project / "loc" / "inbox" / folder / name).write_text(user.format(answer), encoding="utf-8")
                output = run_hook(project, planner("019"))
                if denied:
                    self.assert_denied(output, phrase)
                else:
                    self.assertNotEqual(decision(output), "deny")

    def test_only_a_complete_review_is_input(self):  # 035 B-11
        review = "# 021 — x\n\n**Type:** review\n{}**Source:** conversation\n\n## Findings\n- none\n"
        resume = {"tool_name": "SendMessage", "tool_input": {
            "to": "a1", "message": "Input: 021\nAnswered: loc/inbox/022-question-x.md\ncontinue from the note"}}
        cases = (("**Status:** done\n", ""), ("**Status:** done — no findings\n", ""),
                 ("**Status:** incomplete\n", "loc-review 021"), ("", "no `**Status:**`"),
                 ("**Status:** open\n", "`open`"), ("**Status:** not done\n", "`not done`"))
        for status, phrase in cases:
            for call in (planner("021"), resume):
                with self.subTest(status=status, tool=call["tool_name"]):
                    project = self.project(inputs=())
                    path = project / "loc" / "inbox" / "021-review-x.md"
                    path.write_text(review.format(status), encoding="utf-8")
                    before = path.read_bytes()
                    output = run_hook(project, call)
                    if phrase:
                        self.assert_denied(output, "021-review-x.md", phrase, "Status: done")
                    else:
                        self.assertNotEqual(decision(output), "deny")
                    self.assertEqual(path.read_bytes(), before)

    def test_a_closed_review_is_input_only_of_the_run_that_closed_it(self):  # 035 B-11
        project = self.project(inputs=())
        (project / "loc" / "inbox" / "done" / "021-review-x.md").write_text(
            "# 021 — x\n\n**Type:** review\n**Status:** closed 2026-12-31\n", encoding="utf-8")
        self.assert_denied(run_hook(project, planner("021")), "`closed 2026-12-31`")
        (project / "loc" / "state" / "plan-021.md").write_text("# Planning note 021\n", encoding="utf-8")
        self.assertNotEqual(decision(run_hook(project, planner("021"))), "deny")

    def test_the_answer_to_a_failed_gate_starts_no_second_plan(self):  # 035 B-11
        project = self.project(inputs=())
        inbox, note = project / "loc" / "inbox", project / "loc" / "state" / "plan-014.md"
        (inbox / "done" / "014-brainstorm-x.md").write_text(BRAINSTORM, encoding="utf-8")
        (inbox / "016-plan-1-easy-x.md").write_text(
            "# 016 — x\n\n**Status:** open — gate failed\n**Source:** loc/inbox/done/014-brainstorm-x.md\n", encoding="utf-8")
        user = inbox / "019-U-user-plan-016.md"
        text = "# 019 — x\n\n**Type:** user\n**Source:** loc/inbox/016-plan-1-easy-x.md\n\n## Resolution\n{}\n"
        user.write_text(text.format("<empty until answered>"), encoding="utf-8")
        note.write_text("# Planning note 014\n\n**Stopped:** the answer in loc/inbox/019-U-user-plan-016.md\n", encoding="utf-8")
        self.assert_denied(run_hook(project, planner("014")), "019-U-user-plan-016.md", "planning_resume.py resume")
        user.write_text(text.format("Yes (2026-12-31)"), encoding="utf-8")
        user.rename(inbox / "019-user-plan-016.md")
        self.assert_denied(run_hook(project, planner("019")), "016-plan-1-easy-x.md", "planning_resume.py resume --user 019")
        self.assert_denied(run_hook(project, planner("014")), "planning_resume.py resume")  # the answer alone resumes nothing
        note.write_text("# Planning note 014\n\n**Resumed:** loc/inbox/019-user-plan-016.md, gate lines 6\n", encoding="utf-8")
        for call in (planner("014"), {"tool_name": "SendMessage", "tool_input": {
                "to": "a1", "message": "Input: 014\nAnswered: loc/inbox/019-user-plan-016.md\ncontinue from the note"}}):
            self.assertNotEqual(decision(run_hook(project, call)), "deny")

    def test_a_hidden_brainstorm_holds_the_users_words(self):  # B-61
        project = self.project()
        path = project / "loc" / "inbox" / "014-brainstorm-x.md"
        decision_line = "- B-01: export to CSV (code: none)"
        for text, phrases in (
            (HIDDEN, ("B-01", "The user:")),
            (HIDDEN.replace(decision_line, "- B-01 (assumption): export to CSV"), ("user's words",)),
            (HIDDEN.replace(decision_line, decision_line + '. The user: "add a CSV export"')
             .replace("- AC-01 (B-01): the export writes one line per entry", "- AC-01 (B-01): <a check>"), ("AC-01",)),
        ):
            with self.subTest(phrases=phrases):
                path.write_text(text, encoding="utf-8")
                self.assert_denied(run_hook(project, planner("014")), *phrases)
        path.write_text(HIDDEN.replace(decision_line, decision_line + '. The user: "add a CSV export"\n'
                                       "- B-02 (assumption): the separator is a comma (code: none)"), encoding="utf-8")
        self.assertNotEqual(decision(run_hook(project, planner("014"))), "deny")

    def test_a_decision_names_where_its_code_fact_was_read(self):  # 033 B-65
        project = self.project()
        (project / "app.py").write_text("a = 1\nb = 2\n", encoding="utf-8")
        path = project / "loc" / "inbox" / "014-brainstorm-x.md"
        for fact, phrase in (("", "B-01 has no"), ("(code: the export step)", "no file:line"),
                             ("(code: `gone.py:1`)", "no such file"), ("(code: `app.py:2-3`)", "no such lines"),
                             ("(code: `app.py:1`, `app.py:9`)", "app.py:9")):
            with self.subTest(fact=fact):
                path.write_text(BRAINSTORM.replace("(code: none)", fact), encoding="utf-8")
                self.assert_denied(run_hook(project, planner("014")), phrase)
        for fact in ("(code: `app.py:1-2`)", "(code: `app.py:1`, `app.py:2`)", "because\n  it is short (code: `app.py:2`)",
                     "→ plan 009", "→ moved to loc/PRD.md Goal", "(code: none)\n- ~~B-02: old~~ → replaced by B-01"):
            with self.subTest(fact=fact):
                path.write_text(BRAINSTORM.replace("(code: none)", fact), encoding="utf-8")
                self.assertNotEqual(decision(run_hook(project, planner("014"))), "deny")

    def test_denies_while_the_frame_is_missing(self):
        project = self.project(frame=False)
        self.assert_denied(run_hook(project, planner("014")), "loc-init")
        self.assert_denied(run_hook(project, orchestrator()), "loc-init")

    def test_denies_an_old_loc_format(self):
        project = self.project(version=FORMAT - 1)
        self.assert_denied(run_hook(project, planner("014")), "/masterskills:loc-init")
        self.assert_denied(run_hook(project, orchestrator()), "/masterskills:loc-init")

    def test_open_prd_question(self):
        project = self.project(inputs=("014", "020"))
        inbox = project / "loc" / "inbox"
        path = inbox / QUESTION_NAME
        path.write_text(QUESTION, encoding="utf-8")
        self.assert_denied(run_hook(project, planner("014")), QUESTION_NAME)
        self.assert_denied(run_hook(project, orchestrator()), QUESTION_NAME)
        self.assertNotEqual(decision(run_hook(project, planner("020"))), "deny")
        for name in (QUESTION_NAME, "021-U-question-prd-export.md"):
            with self.subTest(answered=name):
                path = inbox / name
                path.write_text(QUESTION + "\n## Resolution\nYes (2026-12-31)\n", encoding="utf-8")
                try:
                    self.assertNotEqual(decision(run_hook(project, planner("014"))), "deny")
                    self.assertNotEqual(decision(run_hook(project, orchestrator())), "deny")
                finally:
                    path.unlink(missing_ok=True)
        path = inbox / QUESTION_NAME
        path.write_text(QUESTION, encoding="utf-8")
        path.rename(inbox / "done" / QUESTION_NAME)
        self.assertNotEqual(decision(run_hook(project, planner("014"))), "deny")
        self.assertNotEqual(decision(run_hook(project, orchestrator())), "deny")
        self.assertNotEqual(decision(run_hook(project, planner("020"))), "deny")

    def test_an_open_prd_question_blocks_only_the_plans_that_depend_on_it(self):
        # 024 B-61, 029 #7: one unanswered question stopped every ready plan of a course.
        project = self.project()
        inbox = project / "loc" / "inbox"
        (inbox / QUESTION_NAME).write_text(QUESTION, encoding="utf-8")
        (inbox / "016-plan-1-easy-export.md").write_text(
            "# 016\n\n**Source:** loc/inbox/done/014-brainstorm-export.md B-01\n", encoding="utf-8")
        (inbox / "017-plan-2-easy-colours.md").write_text(
            "# 017\n\n**Source:** loc/inbox/done/015-review-colours.md\n", encoding="utf-8")
        start = lambda name: agent_start("masterskills:orchestrator", f"Plan: loc/inbox/{name}\n")
        self.assert_denied(run_hook(project, start("016-plan-1-easy-export.md")), QUESTION_NAME)
        self.assertNotEqual(decision(run_hook(project, start("017-plan-2-easy-colours.md"))), "deny")
        asked_by_plan = QUESTION.replace("loc/inbox/014-brainstorm-export.md", "loc/inbox/017-plan-2-easy-colours.md")
        (inbox / QUESTION_NAME).write_text(asked_by_plan, encoding="utf-8")
        self.assert_denied(run_hook(project, start("017-plan-2-easy-colours.md")), QUESTION_NAME)
        self.assertNotEqual(decision(run_hook(project, start("016-plan-1-easy-export.md"))), "deny")

    def test_ignores_other_agents_and_tools(self):
        project = self.project(frame=False, inputs=())
        for data in (
            agent_start("researcher", "Input: 014\nFind the CSV library.\n"),
            # A project's own agents of the same names are not the plugin's (final review of plan 016).
            agent_start("planner", "Input: 014\nPlan it.\n"),
            agent_start("orchestrator", "Plan: loc/inbox/016-plan-x.md\n"),
            agent_start("masterskills:judge", "Input: 014\nJudge the plan.\n"),
            {"tool_name": "Read", "tool_input": {"file_path": str(project / "loc" / "PRD.md")}},
        ):
            with self.subTest(data=data):
                self.assertNotEqual(decision(run_hook(project, data)), "deny")

    def resume(self, message: str) -> dict:
        return {"tool_name": "SendMessage", "tool_input": {"to": "planner-1", "message": message}}

    def test_a_resume_names_its_input(self):  # 031 AC-02
        project = self.project(inputs=())
        # A message to another agent that only uses the words is no planner resume.
        self.assertNotEqual(decision(run_hook(project, self.resume("continue from the note"))), "deny")
        self.assertNotEqual(decision(run_hook(project, self.resume("Input: 014\nCheck the diff."))), "deny")
        self.assert_denied(run_hook(project, self.resume("Input: 014\ncontinue from the note")), "no file 014")
        self.assertNotEqual(decision(run_hook(project, self.resume("Thanks, all done."))), "deny")

    def test_a_quick_comes_before_any_standard_work(self):  # PRD 2.3, 4.6.1
        project = self.project()
        (project / "loc" / "inbox" / "016-plan-x.md").write_text(
            "# 016\n\n**Type:** plan\n**Source:** loc/inbox/014-brainstorm-x.md\n", encoding="utf-8")
        quick = project / "loc" / "inbox" / "075-quick-export.md"
        done = project / "loc" / "inbox" / "done" / quick.name
        done.write_text("# 075\n\n**Status:** done\n", encoding="utf-8")
        resumes = (self.resume("Input: 014\ncontinue from the note"),
                   self.resume("Answers: loc/inbox/done/030-question-cache.md\ncontinue from the same state file"))
        starts = (planner("014"), orchestrator(), {**orchestrator(), "tool_name": "Task"}, *resumes)
        for data in starts:
            with self.subTest(finished=data):
                self.assertNotEqual(decision(run_hook(project, data)), "deny")
        # Waiting for the user's answer or not: the quick is unfinished while it is in the inbox.
        for status in ("open", "waiting"):
            quick.write_text(f"# 075\n\n**Status:** {status}\n", encoding="utf-8")
            for data in starts:
                with self.subTest(status=status, data=data):
                    self.assert_denied(run_hook(project, data), "loc/inbox/075-quick-export.md", "/masterskills:loc-debug")
        for data in (agent_start("masterskills:debugger", "Quick: loc/inbox/075-quick-export.md"),
                     agent_start("masterskills:judge", "Findings: x"), agent_start("planner", "Input: 014"),
                     self.resume("Answer: yes, both rows"), self.resume("Fix the two findings.")):
            with self.subTest(passes=data):
                self.assertNotEqual(decision(run_hook(project, data)), "deny")

    def test_the_skills_check_the_quick_before_the_start(self):
        for name in ("loc-planning", "loc-orchestrate"):
            text = (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
            line = next((line for line in text.splitlines() if "loc/inbox/*-quick-*.md" in line), "")
            self.assertIn("/masterskills:loc-debug", line, name)
            self.assertLess(text.find("loc/inbox/*-quick-*.md"), text.find("Agent(subagent_type"), name)

    def test_a_new_plan_never_goes_to_an_agent_of_an_earlier_one(self):
        project = self.project()
        state = project / "loc" / "state" / "016.json"
        value = {"phase": "start", "milestones": [{"id": "M1", "status": "pending", "start": None, "end": None}]}
        state.write_text(json.dumps(value), encoding="utf-8")
        root = "C:/plugins/masterskills/skills"
        for message in (
            f"Plan: loc/inbox/017-plan-x.md\nState: loc/state/017.json\nProcedure: {root}/loc-orchestrate/references/run.md",
            f"Input: 014\nNote: loc/state/plan-014.md\nProcedure: {root}/loc-planning/references/plan.md",
            "Now execute loc/inbox/016-plan-1-easy-export.md.",
            "Go on with loc/state/016.json, continue from the state file.",
        ):
            with self.subTest(message=message):
                self.assert_denied(run_hook(project, self.resume(message)), "new agent")
        # Within the same plan the agent goes on, and a lost report is asked for again.
        value["milestones"][0]["start"] = "a1b2c3d"
        value["phase"] = "implement"
        state.write_text(json.dumps(value), encoding="utf-8")
        for message in ("Answered: loc/inbox/done/030-question-cache.md\nloc/state/016.json: continue from the state file",
                        "Fix the two findings of loc/inbox/016-plan-1-easy-export.md.",
                        "Your report was lost, send it again."):
            with self.subTest(message=message):
                self.assertNotEqual(decision(run_hook(project, self.resume(message))), "deny")

    def test_hook_is_registered(self):
        config = json.loads((ROOT / "hooks" / "hooks.json").read_text(encoding="utf-8"))
        groups = [group for group in config["hooks"]["PreToolUse"]
                  if any("hooks/agent_gate.py" in hook["command"] for hook in group["hooks"])]
        self.assertEqual(len(groups), 1)
        self.assertRegex("Agent", f"^(?:{groups[0]['matcher']})$")
        self.assertRegex("SendMessage", f"^(?:{groups[0]['matcher']})$")
        self.assertIn("agent", config["description"].split("masterskills:", 1)[1])
        self.assertIn("planner", config["description"])


if __name__ == "__main__":
    unittest.main()
