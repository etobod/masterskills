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
        self.assertIn("Keep its `PRD check: done` line", rule[0])
        self.assertRegex(agent, r"Delete the note once the plan is written and the input closed")
        report = agent.split("## Report", 1)[1]
        self.assertIn("`Status: waiting: questions`", report)
        self.assertTrue(report.rstrip().endswith("Its last line is `End of report.`"), report[-120:])

    def test_the_planner_never_asks(self):
        for path in sorted((PLANNING / "references").glob("*.md")):
            text = path.read_text(encoding="utf-8")
            if path.name == "prd.md":
                before, after = text.split("**Before the plan**", 1)[1].split("\n- **Yes**", 1)
                self.assertIn("AskUserQuestion", before)
                text = text.split("**Before the plan**", 1)[0] + after
            self.assertNotIn("AskUserQuestion", text, path.name)
        self.assertNotIn("AskUserQuestion", read("agents/planner.md"))


class PlannerStarterTest(unittest.TestCase):
    def skill(self) -> str:
        return read("skills/loc-planning/SKILL.md")

    def test_starter_steps(self):
        skill = self.skill()
        for part in ("scripts/frame.py", "references/prd.md", "PRD check: done",
                     'Agent(subagent_type: "masterskills:planner"'):
            self.assertIn(part, skill)
        frame = skill.index("scripts/frame.py")
        check = skill.index("references/prd.md")
        record = skill.index("PRD check: done")
        start = skill.index('Agent(subagent_type: "masterskills:planner"')
        self.assertLess(frame, check)
        self.assertLess(check, record)
        self.assertLess(record, start)
        self.assertIn("loc/state/plan-<key>.md", skill)
        # The key is a slug: plain text and `fix N` reach the planner only through the note (M3 review).
        self.assertIn("also `Task:` with the text or the chosen `enough` line", skill)
        self.assertIn("whose text is the note's `Task:` line", read("skills/loc-planning/references/plan.md"))
        # A PRD: question raised after the gate comes with a finished plan: still asked (M3 review).
        self.assertIn("- `Status: done` → §5; a question file it names (a `PRD:` raised after the gate) → §4 first.",
                      skill)
        prompt = skill[start:].split(")", 1)[0]
        for line in ("Input: <key>", "Note: loc/state/plan-<key>.md",
                     "Procedure: ${CLAUDE_PLUGIN_ROOT}/skills/loc-planning/references/plan.md"):
            self.assertIn(line, prompt)
        self.assertNotIn("## 3. The judge", skill)
        self.assertNotIn("## 6. Gate", skill)

    def test_resume_the_same_agent(self):
        skill = self.skill()
        self.assertIn("## 4. Questions", skill)
        questions = skill.split("## 4. Questions", 1)[1].split("\n## ", 1)[0]
        self.assertIn("one `AskUserQuestion` round", questions)
        self.assertIn("core rule 8", questions)
        for part in ("resume the same agent with `SendMessage`", "starts one fresh planner"):
            self.assertIn(part, questions)
        resume = questions.index("resume the same agent with `SendMessage`")
        fresh = questions.index("starts one fresh planner")
        self.assertLess(resume, fresh)
        # Only a gone agent gets a fresh one; a lost report stops as in §3, so no second planner (final review).
        self.assertIn("Only a `SendMessage` that fails (the agent is gone) starts one fresh planner", questions)
        self.assertIn("never start a second planner on it", skill.split("## 3. Run the planner", 1)[1])
        # An unanswered PRD: or Pick: question leaves the planner waiting (final review).
        self.assertIn("A `PRD:` or `Pick:` question left unanswered: no resume", questions)
        self.assertLess(questions.index("left unanswered: no resume"), resume)
        # A fresh planner finds the answered questions through the note (final review).
        self.assertIn("each `question` file you return", read("agents/planner.md"))
        self.assertIn("a fresh planner reads the `question` files the note lists, answered ones in `loc/inbox/done/`",
                      read("skills/loc-planning/references/plan.md"))


    def test_a_resumed_question_keeps_its_key(self):
        # A run from an answered question must find the note and divergent log of the first run (017 #1).
        skill = self.skill()
        planned = "An answered `PRD:` or `Pick:` question whose `**Source:**` is not a plan is planned from that input."
        self.assertIn(planned, skill)
        after = skill.split(planned, 1)[1]
        self.assertTrue(after.startswith(" Its key is the `key <key>` its `**Source:**` names, else the number of that input, never the question's own."))
        # An ordinary answered question keeps its own number as the key: only the resumed PRD:/Pick: case loses it (final review).
        self.assertIn("The **key** names the run: the inbox number (`014`), else a short slug of the PRD heading or the text (`csv-export`).", skill)
        # The resume command names an answered question, which core rule 8 moved to loc/inbox/done/ (M1 review).
        self.assertIn("find the file in `loc/inbox/`, an answered question in `loc/inbox/done/`.", skill)


class PlannerProcedureTest(unittest.TestCase):
    def test_procedure_sections(self):
        plan = read("skills/loc-planning/references/plan.md")
        for heading in ("## 2. Read the code", "## 3. The judge", "## 4. Unknowns", "## 5. Write the plan",
                        "## 6. Gate", "## 7. Close the input", "## 8. Report"):
            self.assertIn(heading, plan)
        self.assertIn("`architect` agent in Decide mode", plan)
        for part in ("check_plan.py", "`rubber-duck`", "brainstorm_close.py", "memory_index.py", "plan_queue.py --set",
                     "6. **Divergent choices, before the plan.**", "There is no divergent milestone",
                     "`Status: waiting: questions`", "End of report.", "delete the note"):
            self.assertIn(part, plan)
        self.assertNotIn("$ARGUMENTS", plan)


if __name__ == "__main__":
    unittest.main()
