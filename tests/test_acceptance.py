"""The user's acceptance of a brainstorm is enough: brainstorm 037, loc/CCLLDD.MD 1.2, 3.3.1, 4.1.8 and 4.7.1."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def part(path: str, heading: str = "") -> str:
    text = (ROOT / path).read_text(encoding="utf-8")
    return text.split(f"\n{heading}\n", 1)[1].split("\n## ", 1)[0] if heading else text


class AcceptanceTest(unittest.TestCase):
    def has(self, text: str, *parts: str) -> None:
        for one in parts:
            with self.subTest(text=one):
                self.assertIn(one, text)

    def test_i_accept_approves_at_once_and_the_user_is_told(self):  # 037 AC-02
        approval = part("skills/loc-brainstorm/SKILL.md", "## Approval")
        self.has(approval, '"I accept"', "never asked for again", "approve in the same reply", "Always tell the user the result",
                 "not approved yet, and what keeps it open", "approving starts nothing")
        self.assertLess(approval.index("approve in the same reply"), approval.index("in one `AskUserQuestion` round"))
        self.has(part("skills/loc-brainstorm/SKILL.md", "## 3. Answer"), "/masterskills:loc-planning <NNN>", "/masterskills:loc-director <NNN>")

    def test_a_director_call_that_names_an_open_brainstorm_approves_it(self):  # 037 AC-01
        agree = part("skills/loc-director/SKILL.md", "## 2. Agree the course")
        self.has(agree, "that call approves its decisions", "neither the user nor an agent", "Ask only what is open or contradictory",
                 "scripts/inbox_owner.py --number <NNN> --director", "A call that names none approves none")
        self.assertLess(agree.index("that call approves"), agree.index("Call `pm`"))

    def test_the_architect_never_rules_on_an_approval(self):  # 037 AC-03
        self.has(part("agents/architect.md", "## Competence"), "approval of a brainstorm is needed or was given is never yours to say")
        self.has(part("agents/architect.md", "## Route"), "**plan**", "**decision**", "**nothing**", "An approved brainstorm always is")
        director = part("skills/loc-director/SKILL.md")
        self.has(director, "`architect` (Route: plan, decision or nothing")
        self.assertNotIn("Triage", director)

    def test_approved_brainstorms_are_ordered_with_the_rest(self):  # 037 AC-04
        self.has(part("agents/pm.md", "## What you read"), "`brainstorm` (approved)")
        self.has(part("skills/loc-director/SKILL.md", "## 2. Agree the course"), "approved `brainstorm`")


if __name__ == "__main__":
    unittest.main()
