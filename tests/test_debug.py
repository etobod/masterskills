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
        self.assertIn("`Status: waiting: <one question>`", self.steps())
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
        order = ["reproduce", "failing test", "hypotheses", "cause", "record"]
        positions = [next(i for i, n in enumerate(names) if word in n) for word in order]
        self.assertEqual(positions, sorted(positions), names)

    def test_rules(self):
        text = self.steps()
        self.assertIn("never fix on a guess", text.lower())
        for part in ("golden rule", "`architect` agent in Triage mode", "leftover.py --source \"loc-debug: ", "round 6", "loc/tmp/", "loc/PATTERNS.md",
                     "loc-journal", "CLAUDE.md", "loc/TEST-PLAN.md", "e.g."):
            self.assertIn(part, text)

    def test_document_entries_come_before_the_findings_or_after_the_fix(self):  # PRD 4.6.1, 1.2.6
        text = self.steps()
        reproduce = text.split("## 1. Reproduce", 1)[1].split("\n## ", 1)[0]
        self.assertIn("contradicts or omits", reproduce)
        self.assertIn("before", reproduce)
        entries = text.split("## The documents", 1)[1].split("\n## ", 1)[0]
        order = [entries.index(part) for part in ("frame_draft.py start --key debug-", "`architect`", "`judge`", "apply --key debug-")]
        self.assertEqual(order, sorted(order))
        self.assertIn('user: "', entries)
        self.assertIn("The documents", text.split("## 4. Fix the cause", 1)[1])

    def test_a_fixed_bugs_test_enters_the_e2e_plan_and_an_unfixed_ones_leaves_the_tree(self):
        # 024 B-45, B-46, B-60 (029 #4).
        text = self.steps()
        fix = text.split("## 4. Fix the cause", 1)[1]
        self.assertIn("an `e2e: <the bug>` row in section (f) of `loc/TEST-PLAN.md`", fix)
        self.assertIn("the failing test's full text", text.split("## 3. Hypotheses", 1)[1].split("## 4.", 1)[0])
        self.assertIn("then remove the test from the tree", fix)
        self.assertIn("An unfixed bug's test never enters `loc/TEST-PLAN.md`", fix)
        large, unknown = fix.split("No cause after round 6:", 1)
        self.assertIn("--type deferred", large)
        self.assertNotIn("leftover.py", large)
        self.assertIn("leftover.py --source", unknown)
        self.assertIn("goes to `loc/PATTERNS.md`", text.split("## 5. Record", 1)[1])

    def test_readme_lists_it(self):
        self.assertRegex((ROOT / "README.md").read_text(encoding="utf-8"), r"(?m)^\| `loc-debug` \| ")


if __name__ == "__main__":
    unittest.main()
