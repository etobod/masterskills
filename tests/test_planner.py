"""Planning runs in the planner agent; the main session checks the frame and the PRD and asks (B-04…B-08)."""

import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_scripts import ROOT  # noqa: E402

PLANNING = ROOT / "skills" / "loc-planning"


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def front(text: str) -> str:
    return text.split("---", 2)[1] if text.startswith("---") else ""


def tools(text: str) -> list:
    line = re.search(r"(?m)^tools:(.*)$", front(text))
    return [tool.strip() for tool in line.group(1).split(",")] if line else []


class PlannerAgentTest(unittest.TestCase):
    def test_agent_definition(self):
        agent = read("agents/planner.md")
        self.assertIn("name: planner", front(agent))
        self.assertEqual(tools(agent), ["Read", "Grep", "Glob", "Write", "Edit", "Bash", "Skill", "Agent", "SendMessage"])
        for part in ("**Input**", "**Note**: `loc/state/plan-<key>.md`", "**Procedure**: `plan.md`. Read it first",
                     "Never ask the user", "`rules/core.md`", "Write it out in every command"):
            self.assertIn(part, agent)
        # The research goes into the note before the questions, and the starter's record stays.
        rule = [line for line in agent.splitlines() if "`Status: waiting: questions`" in line and "note" in line]
        self.assertTrue(rule, "no rule to write the note before returning questions")
        self.assertIn("`file:line`", rule[0])
        self.assertIn("are never edited by hand", agent)
        self.assertRegex(agent, r"Delete the note once the plan is written and the input closed")
        report = agent.split("## Report", 1)[1]
        self.assertIn("`Status: waiting: questions`", report)
        self.assertTrue(report.rstrip().endswith("Its last line is `End of report.`"), report[-120:])

    def test_the_planner_never_asks(self):
        for path in sorted((PLANNING / "references").glob("*.md")):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("AskUserQuestion", text, path.name)
        self.assertNotIn("AskUserQuestion", read("agents/planner.md"))


class PlannerStarterTest(unittest.TestCase):
    def skill(self) -> str:
        return read("skills/loc-planning/SKILL.md")

    def test_starter_steps(self):
        skill = self.skill()
        frame = skill.index("scripts/frame.py")
        approved = skill.index("set `**Status:** approved <date>`")
        start = skill.index('Agent(subagent_type: "masterskills:planner"')
        self.assertLess(frame, approved)
        self.assertLess(approved, start)
        # A PRD: question raised after the gate comes with a finished plan: still asked (M3 review).
        self.assertIn("- `Status: done` → §5; a question file it names → §4 first.", skill)
        prompt = skill[start:].split(")", 1)[0]
        for line in ("Input: <key>", "Note: loc/state/plan-<key>.md",
                     "Procedure: ${CLAUDE_PLUGIN_ROOT}/skills/loc-planning/references/plan.md"):
            self.assertIn(line, prompt)
        self.assertNotIn("## 3. The judge", skill)
        self.assertNotIn("## 6. Gate", skill)

    def test_the_answer_itself_carries_the_planning_on(self):
        skill = self.skill()
        self.assertIn("## 4. Questions", skill)
        questions = skill.split("## 4. Questions", 1)[1].split("\n## ", 1)[0]
        self.assertIn("one `AskUserQuestion` round", questions)
        self.assertIn("core rule 8", questions)
        self.assertIn("inbox_owner.py --number <NNN> --director", questions)
        self.assertIn("also after ESC and in another session", questions)
        self.assertIn("creates no `deferred` merely for rejecting the recommendation", questions)
        stop = questions.index("**The answer carries the same planning on, without a new command.**")
        explicit = questions.index("In a `loc-director` course (`**Started by:** director` in the note) do not ask and only record")
        archived = questions.index("move every answered file to `loc/inbox/done/`")
        self.assertLess(stop, explicit)
        for part in ("resume the same agent with `SendMessage`", "starts one fresh planner"):
            self.assertIn(part, questions)
        self.assertLess(explicit, archived)
        self.assertLess(archived, questions.index("resume the same agent"))
        self.assertIn("Only a `SendMessage` that fails (the agent is gone) starts one fresh planner", questions)
        self.assertIn("never a second planner", skill.split("## 3. Run the planner", 1)[1])
        self.assertIn("No answer: the question stays open and the planning waits in its note", questions)
        # A fresh planner finds the answered questions through the note after their explicit consumption.
        self.assertIn("each `question` file you return", read("agents/planner.md"))
        self.assertIn("a fresh planner reads the `question` files the note lists, answered ones in `loc/inbox/done/`",
                      read("skills/loc-planning/references/plan.md"))


    def test_only_a_complete_review_and_answered_files_are_input(self):  # 035 B-11
        inputs = self.skill().split("## 1. Input", 1)[1].split("### The hidden brainstorm", 1)[0]
        self.assertIn("a `review` with `**Status:** done`", inputs)
        self.assertIn("An `incomplete` review is no input", inputs)
        self.assertIn("`/masterskills:loc-review <NNN>` finishes it", inputs)
        self.assertIn("no planner, no plan, the file untouched", inputs)
        self.assertIn("a `question` or `user` file without `U`, answered under `## Resolution` "
                      "(in `loc/inbox/` or `loc/inbox/done/`)", inputs)
        procedure = read("skills/loc-planning/references/plan.md").split("## 1. Input", 1)[1].split("\n## 2.", 1)[0]
        self.assertIn("a `review` only with `**Status:** done`", procedure)

    def test_the_answer_to_a_failed_gate_goes_on_with_the_same_plan(self):  # 035 B-11
        skill = self.skill()
        resume = skill.split("### An answered `user` file", 1)[1].split("\n### ", 1)[0]
        for part in ("scripts/planning_resume.py resume --user <NNN>", "`same_plan: false`", "`key` is the key of the run",
                     "never a new plan", "resume the same agent with `SendMessage`", "Answered: <user>", "continue from the note",
                     "Only a `SendMessage` that fails", "The answer to a `user` file alone resumes nothing"):
            self.assertIn(part, resume)
        plan = read("skills/loc-planning/references/plan.md")
        again = plan.split("**Resumed after a failed gate**", 1)[1].split("\n\n", 1)[0]
        for part in ("`**Resumed:**`", "no research again", "no new plan number", "planning_resume.py resume",
                     "`next_action`"):
            self.assertIn(part, again)
        gate = plan.split("## 6. Gate", 1)[1].split("\n## 7.", 1)[0]
        for part in ("planning_resume.py passed --user <NNN>", "planning_resume.py failed --user <NNN>",
                     "**Stopped:** the answer in <user file>", "Keep the note, the copies and the counters"):
            self.assertIn(part, gate)
        close = plan.split("## 7. Write the documents", 1)[1].split("\n## 8.", 1)[0]
        self.assertIn("Not after a failed gate that waits for its `user` file", close)
        self.assertIn("a failed gate keeps it", read("agents/planner.md"))
        stuck = read("skills/loc-orchestrate/references/stuck.md").split("## The plan gate", 1)[1].split("\n## ", 1)[0]
        for part in ("the same plan", "/masterskills:loc-planning <user NNN>", "never a second plan"):
            self.assertIn(part, stuck)
        self.assertIn("A plan whose failed gate waits for its `user` file keeps its copies",
                      read("skills/loc-planning/references/prd.md"))

    def test_the_key_is_always_an_inbox_number(self):  # 033 B-60
        self.assertIn("The planner always gets an inbox file, and its number is the **key** of the run.", self.skill())
        self.assertIn("The key is the number of the input, a file in `loc/inbox/` or its history in `loc/inbox/done/`.",
                      read("skills/loc-planning/references/plan.md"))


class PlannerProcedureTest(unittest.TestCase):
    def test_no_interim_or_automatic_corrective_deferred(self):
        paths = [ROOT / "rules" / "core.md", ROOT / "agents" / "planner.md",
                 ROOT / "agents" / "orchestrator.md", ROOT / "skills" / "loc-qa" / "SKILL.md",
                 ROOT / "templates" / "loc" / "inbox" / "question.md"]
        paths += list((PLANNING).rglob("*.md"))
        paths += list((ROOT / "skills" / "loc-orchestrate").rglob("*.md"))
        for path in paths:
            self.assertNotRegex(path.read_text(encoding="utf-8"), r"(?i)\binterim\b", path)
        plan = read("skills/loc-planning/references/plan.md")
        self.assertIn("Every escalation stops dependent planning without a plan", plan)
        self.assertIn("only independent milestones may continue", read("agents/orchestrator.md"))
        self.assertNotIn("continue on the recommendation", read("skills/loc-orchestrate/references/run.md"))

    def test_procedure_sections(self):
        plan = read("skills/loc-planning/references/plan.md")
        for heading in ("## 2. Read the code", "## 3. The judge", "## 4. Unknowns", "## 5. Write the plan",
                        "## 6. Gate", "## 7. Write the documents, close the input", "## 8. Report"):
            self.assertIn(heading, plan)
        self.assertIn("`architect` agent in Decide mode", plan)
        unknowns = plan.split("## 4.", 1)[1].split("## 5.", 1)[0]
        self.assertLess(unknowns.index("`architect` agent in Decide mode"), unknowns.index("`judge` agent, `Mode: answer`"))
        self.assertLess(unknowns.index("`judge` agent, `Mode: answer`"), unknowns.index("--type question"))
        for part in ("check_plan.py", "`rubber-duck`", "brainstorm_close.py", "memory_index.py", "plan_queue.py --set",
                     "6. **Divergent choices, before the plan.**", "There is no divergent milestone",
                     "`Status: waiting: questions`", "End of report.", "delete the note"):
            self.assertIn(part, plan)
        self.assertNotIn("$ARGUMENTS", plan)


if __name__ == "__main__":
    unittest.main()
