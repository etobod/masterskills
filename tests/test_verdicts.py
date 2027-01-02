"""Every review finding gets a verdict before the judge: confirmed, needs_validation or rejected."""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERDICTS = ("`confirmed`", "`needs_validation`", "`rejected`")


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def section(text: str, heading: str) -> str:
    return text.split(heading, 1)[1].split("\n## ", 1)[0]


class VerdictTextTest(unittest.TestCase):
    def test_gates_defines_the_verdicts(self):
        body = section(read("skills/loc-orchestrate/references/gates.md"), "## Verdicts")
        for part in VERDICTS + ("goes to the judge marked unconfirmed, never dropped", "goes to the judge with one line why"):
            self.assertIn(part, body)

    def test_skills_give_verdicts_before_the_judge(self):
        merge = section(read("skills/loc-review/references/review.md"), "## 6. Merge")
        self.assertIn("verdict", merge)
        self.assertIn('"Verdicts"', merge)

    def test_state_reference_names_the_field(self):
        text = read("skills/loc-orchestrate/references/state.md")
        self.assertIn('"verdicts"', text)
        self.assertIn("needs_validation", text)


if __name__ == "__main__":
    unittest.main()
