"""The `loc-debug` skill: a reported bug, from a reproduction to its cause."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "loc-debug" / "SKILL.md"
STEPS = ROOT / "skills" / "loc-debug" / "references" / "debug.md"


class DebugSkillTest(unittest.TestCase):
    def text(self) -> str:
        return SKILL.read_text(encoding="utf-8")

    def steps(self) -> str:
        return STEPS.read_text(encoding="utf-8")

    def test_the_debugger_agent_does_the_work(self):
        # 033 B-66: the search stays out of the main session; only a question comes back to it.
        skill = self.text()
        self.assertIn('Agent(subagent_type: "masterskills:debugger"', skill)
        self.assertIn("skills/loc-debug/references/debug.md", skill)
        self.assertIn("resume the same agent with `SendMessage`", skill)
        self.assertNotIn("git bisect", skill)
        self.assertIn("`Status: waiting: <the question files>`", self.steps())
        agent = (ROOT / "agents" / "debugger.md").read_text(encoding="utf-8")
        self.assertIn("**Never ask the user.**", agent)
        self.assertNotIn("AskUserQuestion", agent + self.steps())

    def test_front_matter(self):
        front = re.match(r"^---\n(.*?)\n---\n", self.text(), re.S).group(1)
        self.assertRegex(front, r"(?m)^name: loc-debug$")
        self.assertRegex(front, r"(?m)^description: Use when .*\(e\.g\. ")
        self.assertRegex(front, r"(?m)^argument-hint: ")

    def test_steps_come_in_order(self):
        headings = re.findall(r"(?m)^## (\d)\. (.+)$", self.steps())
        names = [name.lower() for _, name in headings]
        order = ["reproduce", "evaluate", "failing test", "hypotheses", "cause", "record"]
        positions = [next(i for i, n in enumerate(names) if word in n) for word in order]
        self.assertEqual(positions, sorted(positions), names)

    def test_rules(self):
        text = self.steps()
        self.assertIn("never fix on a guess", text.lower())
        for part in ("golden rule", "`architect` agent in Triage mode", "leftover.py --quick ", "round 6", "loc/tmp/", "loc/PATTERNS.md",
                     "loc-journal", "CLAUDE.md", "loc/TEST-PLAN.md", "e.g."):
            self.assertIn(part, text)

    def test_document_entries_come_before_the_findings_or_after_the_fix(self):  # PRD 4.6.1, 1.2.6
        text = self.steps()
        reproduce = text.split("## 1. Reproduce", 1)[1].split("\n## ", 1)[0]
        self.assertIn("contradicts or omits", reproduce)
        self.assertIn("before", reproduce)
        entries = text.split("## The documents", 1)[1].split("\n## ", 1)[0]
        order = [entries.index(part) for part in ("frame_draft.py start --key <NNN>", "`architect`", "`judge`", "apply --key <NNN>")]
        self.assertEqual(order, sorted(order))
        self.assertIn('user: "', entries)
        self.assertIn("The documents", text.split("## 5. Fix the cause", 1)[1])

    def step(self, number: int) -> str:
        return re.search(rf"(?ms)^## {number}\. .*?(?=^## |\Z)", self.steps()).group(0)

    def agent(self) -> str:
        return (ROOT / "agents" / "debugger.md").read_text(encoding="utf-8")

    def test_one_debugger_carries_the_whole_report(self):  # PRD 4.6, 4.6.1
        skill, agent = self.text(), self.agent()
        self.assertEqual(skill.count("Agent(subagent_type"), 1)
        for part in ("quick_debug.py start", "loc/tmp/report.md", "every matter", "Quick: <"):
            self.assertIn(part, skill)
        for gone in ("one agent each", "loc/tmp/debug-", "one bug"):
            self.assertNotIn(gone, skill)
        self.assertNotRegex(agent, r"(?i)one bug|never a fix")
        self.assertIn("**The whole report.**", agent)
        self.assertRegex(agent, r"`architect`, the `judge`.*`loc-journal`")
        self.assertIn("--related", self.steps())

    def test_it_never_starts_over_planning(self):
        self.assertRegex(self.text(), r"refused.*`loc-planning`.*never stop")
        for path in ("agents/planner.md", "skills/loc-planning/references/plan.md"):
            self.assertIn("`**Stopped:** <next action>`", (ROOT / path).read_text(encoding="utf-8"), path)

    def test_the_findings_are_weighed_with_the_report_and_the_aligned_documents(self):  # 4.6.2
        evaluate = self.step(2)
        order = [evaluate.index(part) for part in ("`architect`", "`judge`", "`fix`")]
        self.assertEqual(order, sorted(order))
        for part in ("the quick", "`enough`", "however large"):
            self.assertIn(part, evaluate)
        self.assertLess(self.steps().index("**The documents**"), self.steps().index("## 2. "))
        self.assertIn("only a hypothesis", self.steps())

    def test_nothing_is_deferred_for_its_size(self):  # 4.6.4
        text = self.text() + self.steps() + self.agent()
        self.assertNotIn("deferred", text)
        self.assertNotIn("larger than one change", text)

    def test_a_confirmed_reproduction_stays_a_failing_test(self):  # 4.6.3
        text = self.steps()
        self.assertNotIn("then remove the test from the tree", text)
        for part in ("`confirmed`", "`not confirmed`", "`remove_test`", "`skip`", "`xfail`", "only after", "`loc/TEST-PLAN.md`"):
            self.assertIn(part, text.split("## 6. ", 1)[0])
        judge = (ROOT / "agents" / "judge.md").read_text(encoding="utf-8")
        tests = judge.split("## Failing tests", 1)[1].split("\n## ", 1)[0]
        for part in ("`confirmed — ", "`not confirmed — ", "unknown cause alone"):
            self.assertIn(part, tests)

    def test_a_passing_new_test_has_reproduced_nothing(self):
        self.assertRegex(self.step(3), r"(?s)passes.*never the production code")

    def test_a_fixed_bugs_test_enters_the_e2e_plan(self):  # 024 B-45, 4.6.5
        fix = self.step(5)
        self.assertIn("an `e2e: <the bug>` row in section (f) of `loc/TEST-PLAN.md`", fix)
        self.assertNotIn("cannot tell", self.steps())
        self.assertIn("goes to `loc/PATTERNS.md`", self.step(6))
        rule = next(line for line in (ROOT / "rules/core.md").read_text(encoding="utf-8").splitlines() if line.startswith("7a."))
        self.assertNotIn("cannot tell", rule)
        self.assertIn("`loc-debug`", rule)

    def test_only_an_unreproduced_item_waits(self):  # 4.6.1
        text = self.steps()
        for part in ("abandon quick", "example answer", "--type question", "--status waiting", "Go on with the other items"):
            self.assertIn(part, text)
        skill = self.text().split("## 2. ", 1)[1].split("\n## ", 1)[0]
        for part in ("`AskUserQuestion`", "abandon quick", "No answer", "stay", "quick_debug.py resume", "--question <NNN>"):
            self.assertIn(part, skill)
        rule = next(line for line in (ROOT / "rules/core.md").read_text(encoding="utf-8").splitlines() if line.startswith("8."))
        self.assertIn("quick", rule)

    def test_an_open_plan_is_never_done_twice(self):
        skill = self.text()
        for part in ("open_plans", "part or the whole", "quick_debug.py plan", "--whole", "only the accepted tasks"):
            self.assertIn(part, skill)
        self.assertIn("--plan-next", self.steps())

    def test_the_run_ends_with_the_diary_the_archive_and_a_commit(self):  # 4.6.6, 4.6.8
        record = self.step(6)
        order = [record.index(part) for part in ("loc-journal", "quick_debug.py close", "commit_plan.py --quick")]
        self.assertEqual(order, sorted(order))
        self.assertIn("without asking", record)
        self.assertRegex(record, r"(?i)never push")
        self.assertNotIn("Commit only when the user asks", self.text())
        self.assertIn("loc-qa", self.steps())  # named only as what it never runs

    def test_the_reader_of_the_repository_sees_it(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertNotRegex(readme, r"one bug you report|fix a bug outside a plan, cause first")
        for part in ("quick_debug.py", "abandon quick", "commits"):
            self.assertTrue(any(part in line and "loc-debug" in line for line in readme.splitlines()), part)

    def test_readme_lists_it(self):
        self.assertRegex((ROOT / "README.md").read_text(encoding="utf-8"), r"(?m)^\| `loc-debug` \| ")


if __name__ == "__main__":
    unittest.main()
