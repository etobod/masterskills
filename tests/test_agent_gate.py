"""Tests for hooks/agent_gate.py: the PreToolUse gate on starting the planner and orchestrator agents."""

import json
from datetime import date, datetime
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
    def project(self, frame: bool = True, version: int = None, records: tuple = ("014",)) -> Path:
        SCRATCH.mkdir(parents=True, exist_ok=True)
        project = Path(tempfile.mkdtemp(dir=SCRATCH))
        self.addCleanup(shutil.rmtree, project, True)
        (project / "loc" / "inbox" / "done").mkdir(parents=True)
        (project / "loc" / "state").mkdir(parents=True)
        (project / "loc" / "VERSION").write_text(f"{FORMAT if version is None else version}\n", encoding="utf-8")
        if frame:
            (project / "loc" / "PRD.md").write_text(PRD, encoding="utf-8")
            (project / "CLAUDE.md").write_text(CLAUDE, encoding="utf-8")
        for key in records:
            (project / "loc" / "state" / f"plan-{key}.md").write_text(
                f"# Plan note {key}\n\nPRD check: done {date.today().isoformat()}\n"
                + ("" if key.isdigit() else "Criteria: accepted 2026-01-01\n"), encoding="utf-8")
        return project

    def assert_denied(self, out: dict, *phrases: str) -> None:
        self.assertEqual(decision(out), "deny")
        text = reason(out)
        self.assertTrue(text.startswith("masterskills: "), text)
        for phrase in phrases:
            self.assertIn(phrase, text)

    def test_allows_a_planner_after_the_check(self):
        project = self.project()
        self.assertNotEqual(decision(run_hook(project, planner("014"))), "deny")

    def test_denies_a_planner_without_the_check(self):
        no_record = self.project(records=())
        self.assert_denied(run_hook(no_record, planner("014")), "PRD check", "loc-planning")
        with_record = self.project(records=("014",))
        no_input = agent_start("masterskills:planner", "Plan the CSV export from loc/inbox/014.\n")
        self.assert_denied(run_hook(with_record, no_input), "PRD check", "loc-planning")

    def test_denies_a_check_from_an_earlier_day(self):
        # A kept note's old record must not let a later run skip the PRD check (review of PR #44).
        project = self.project(records=())
        note = project / "loc" / "state" / "plan-014.md"
        note.write_text("# Plan note 014\n\nPRD check: done 2026-01-01\n", encoding="utf-8")
        self.assert_denied(run_hook(project, planner("014")), "PRD check")

    def test_a_heading_or_text_input_needs_accepted_criteria(self):
        # B-29: the user accepts the acceptance criteria of a PRD fragment or plain text before the plan.
        project = self.project(records=())
        note = project / "loc" / "state" / "plan-csv-export.md"
        record = f"# Plan note csv-export\n\nPRD check: done {date.today().isoformat()}\n"
        note.write_text(record, encoding="utf-8")
        self.assert_denied(run_hook(project, planner("csv-export")), "Criteria: accepted")
        note.write_text(record + "Criteria: accepted 2026-12-01\n", encoding="utf-8")
        self.assertNotEqual(decision(run_hook(project, planner("csv-export"))), "deny")
        # `fix N` derives them from the finding (B-30): its Task is an enough line.
        note.write_text(record + "Task: enough (final-review): `app.py:3` — empty name\n", encoding="utf-8")
        self.assertNotEqual(decision(run_hook(project, planner("csv-export"))), "deny")
        # An inbox input needs no such line: its criteria come from the file.
        self.assertNotEqual(decision(run_hook(self.project(), planner("014"))), "deny")

    def test_denies_while_the_frame_is_missing(self):
        project = self.project(frame=False)
        self.assert_denied(run_hook(project, planner("014")), "loc-init")
        self.assert_denied(run_hook(project, orchestrator()), "loc-init")

    def test_denies_an_old_loc_format(self):
        project = self.project(version=FORMAT - 1)
        self.assert_denied(run_hook(project, planner("014")), "/masterskills:loc-init")
        self.assert_denied(run_hook(project, orchestrator()), "/masterskills:loc-init")

    def test_open_prd_question(self):
        project = self.project(records=("014", "020"))
        inbox = project / "loc" / "inbox"
        (inbox / QUESTION_NAME).write_text(QUESTION, encoding="utf-8")
        self.assert_denied(run_hook(project, planner("014")), QUESTION_NAME)
        self.assert_denied(run_hook(project, orchestrator()), QUESTION_NAME)
        self.assertNotEqual(decision(run_hook(project, planner("020"))), "deny")
        (inbox / QUESTION_NAME).rename(inbox / "done" / QUESTION_NAME)
        # The answer came after the day's record: the PRD check is done again before the planner starts.
        self.assert_denied(run_hook(project, planner("014")), QUESTION_NAME, "PRD check again")
        (project / "loc" / "state" / "plan-014.md").write_text(
            f"# Plan note 014\n\nPRD check: done {datetime.now():%Y-%m-%d %H:%M:%S}\n", encoding="utf-8")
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

    def test_a_slug_key_matches_only_questions_without_an_inbox_input(self):
        # A slug key (a PRD heading, plain text) never matches part of another input's file name;
        # a question whose Source names no inbox file may be about it (final review of plan 016).
        project = self.project(records=("export",))
        inbox = project / "loc" / "inbox"
        (inbox / QUESTION_NAME).write_text(QUESTION, encoding="utf-8")
        self.assertNotEqual(decision(run_hook(project, planner("export"))), "deny")
        # Another heading's question, and one raised after a plan's gate, are not about this input.
        (inbox / "022-question-prd-import.md").write_text(
            QUESTION.replace("021", "022").replace("loc/inbox/014-brainstorm-export.md", "loc/PRD.md ## Import key import"),
            encoding="utf-8")
        (inbox / "023-question-prd-plan.md").write_text(
            QUESTION.replace("021", "023").replace("loc/inbox/014-brainstorm-export.md", "loc/inbox/030-plan-1-hard-x.md"),
            encoding="utf-8")
        self.assertNotEqual(decision(run_hook(project, planner("export"))), "deny")
        # A Source with neither an inbox file nor a key token may be about this input: it counts.
        (inbox / "025-question-prd-old.md").write_text(
            QUESTION.replace("021", "025").replace("loc/inbox/014-brainstorm-export.md", "loc/PRD.md ## CSV export"),
            encoding="utf-8")
        self.assert_denied(run_hook(project, planner("export")), "025-question-prd-old.md")
        (inbox / "025-question-prd-old.md").unlink()
        (inbox / "024-question-prd-csv.md").write_text(
            QUESTION.replace("021", "024").replace("loc/inbox/014-brainstorm-export.md", "loc/PRD.md ## Export key export"),
            encoding="utf-8")
        self.assert_denied(run_hook(project, planner("export")), "024-question-prd-csv.md")

    def test_a_slug_key_is_compared_with_the_key_token_only(self):
        # A word of the heading is no key, and prose with "key" inside a heading is no key token (review of PR #44).
        project = self.project(records=("export", "import"))
        inbox = project / "loc" / "inbox"
        (inbox / "022-question-prd-import.md").write_text(
            QUESTION.replace("021", "022").replace("loc/inbox/014-brainstorm-export.md", "loc/PRD.md ## Export settings, then key import"),
            encoding="utf-8")
        self.assertNotEqual(decision(run_hook(project, planner("export"))), "deny")
        self.assert_denied(run_hook(project, planner("import")), "022-question-prd-import.md")
        (inbox / "022-question-prd-import.md").unlink()
        (inbox / "026-question-prd-keys.md").write_text(
            QUESTION.replace("021", "026").replace("loc/inbox/014-brainstorm-export.md", "loc/PRD.md ## Primary key handling for exports"),
            encoding="utf-8")
        self.assert_denied(run_hook(project, planner("export")), "026-question-prd-keys.md")

    def test_ignores_other_agents_and_tools(self):
        project = self.project(frame=False, records=())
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

    def answered(self, project: Path, name: str, source: str, seconds: float) -> Path:
        path = project / "loc" / "inbox" / "done" / name
        path.write_text(f"# x\n\n**Type:** question\n**Source:** {source}\n\n## Resolution\nB\n", encoding="utf-8")
        os.utime(path, (seconds, seconds))
        return path

    def test_an_answer_after_the_prd_check_stops_start_and_resume(self):  # 031 AC-02
        project = self.project()
        note = project / "loc" / "state" / "plan-014.md"
        note.write_text(f"# Plan note 014\n\nPRD check: done {date.today().isoformat()} 10:00:00\n", encoding="utf-8")
        at_ten = datetime.fromisoformat(f"{date.today().isoformat()}T10:00:00").timestamp()
        self.answered(project, "030-question-cache.md", "loc/inbox/014-brainstorm-export.md", at_ten - 60)
        message = "Input: 014\nAnswered: loc/inbox/done/030-question-cache.md\ncontinue from the note"
        self.assertNotEqual(decision(run_hook(project, self.resume(message))), "deny")
        self.answered(project, "031-question-export.md", "loc/inbox/014-brainstorm-export.md", at_ten + 60)
        for data in (self.resume(message), planner("014")):
            with self.subTest(tool=data["tool_name"]):
                self.assert_denied(run_hook(project, data), "031-question-export.md", "PRD check again")
        # A question of another input answered later does not bear on this one.
        project2 = self.project()
        (project2 / "loc" / "state" / "plan-014.md").write_text(note.read_text(encoding="utf-8"), encoding="utf-8")
        self.answered(project2, "032-question-other.md", "loc/inbox/020-brainstorm-other.md", at_ten + 60)
        self.assertNotEqual(decision(run_hook(project2, self.resume(message))), "deny")
        # A question the note names counts whatever its Source; a rewritten record lets the resume through.
        note2 = project2 / "loc" / "state" / "plan-014.md"
        note2.write_text(note2.read_text(encoding="utf-8") + "Questions: 032-question-other.md\n", encoding="utf-8")
        self.assert_denied(run_hook(project2, self.resume(message)), "032-question-other.md")
        note2.write_text(f"# Plan note 014\n\nPRD check: done {date.today().isoformat()} 10:05:00\n"
                         "Questions: 032-question-other.md\n", encoding="utf-8")
        self.assertNotEqual(decision(run_hook(project2, self.resume(message))), "deny")

    def test_an_answer_to_another_matter_keeps_a_heading_record(self):  # review 032 #5
        project = self.project()
        today = date.today().isoformat()
        (project / "loc" / "state" / "plan-csv-export.md").write_text(
            f"# Planning note csv-export\n\nPRD check: done {today} 10:00:00\nCriteria: accepted {today}\n", encoding="utf-8")
        at_ten = datetime.fromisoformat(f"{today}T10:00:00").timestamp()
        message = "Input: csv-export\ncontinue from the note"
        self.answered(project, "040-question-decisions.md", "loc-init", at_ten + 60)
        self.assertNotEqual(decision(run_hook(project, self.resume(message))), "deny")
        self.answered(project, "041-question-export.md", "loc/PRD.md ## Directions, key csv-export", at_ten + 60)
        self.assert_denied(run_hook(project, self.resume(message)), "041-question-export.md")

    def test_a_resume_names_its_input(self):  # 031 AC-02
        project = self.project(records=())
        # A message to another agent that only uses the words is no planner resume.
        self.assertNotEqual(decision(run_hook(project, self.resume("continue from the note"))), "deny")
        self.assertNotEqual(decision(run_hook(project, self.resume("Input: 014\nCheck the diff."))), "deny")
        self.assert_denied(run_hook(project, self.resume("Input: 014\ncontinue from the note")), "PRD check")
        self.assertNotEqual(decision(run_hook(project, self.resume("Thanks, all done."))), "deny")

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
