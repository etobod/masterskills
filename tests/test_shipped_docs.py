"""What a reader gets: the templates, the README, the changelog, as the skills and scripts of now (035 B-26)."""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import measure  # noqa: E402


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


class TemplatesTest(unittest.TestCase):
    """035 B-26: what the plugin ships as templates is what its skills and scripts expect."""

    FIELDS = {
        "question": ("**Next action:**", "Delivery: file-only", "## Options", "## Resolution"),
        "brainstorm": ("## Decisions", "## Acceptance criteria", "## Open", "## Not planned"),
        "review": ("incomplete", "## Findings", "## Missing coverage"),
        "quick": ("**Source plan:**", "**Start:**", "**Commit:** yes", "**Owner:**", "**Next action:**", "## Report", "## Items"),
        "plan": ("## Acceptance criteria", "## Review traceability", "## Plan gate"),
        "user": ("## Errors", "## To look at", "`signature`", "expected behavior", "raw output unchanged", "next action"),
        "stuck": ("**Architect (Triage):**", "## Left after round 6", "### What remains", "signature", "raw output unchanged"),
    }

    def test_each_inbox_template_has_the_parts_of_its_contract(self):
        for name, parts in self.FIELDS.items():
            text = read(f"templates/loc/inbox/{name}.md")
            for part in parts:
                with self.subTest(template=name, part=part):
                    self.assertIn(part, text)
            with self.subTest(template=name, part="Interim"):
                self.assertNotRegex(text, r"(?i)\binterim\b")  # B-01: nothing is built on an unanswered recommendation

    def test_a_known_defect_has_no_marker_that_hides_it(self):  # PRD 1.1.4
        for path in sorted((ROOT / "templates").rglob("*.md")):
            with self.subTest(template=path.name):
                self.assertNotRegex(path.read_text(encoding="utf-8"), r"(?i)x-?fail|pytest\.mark\.skip|unittest\.skip|expectedFailure")
        shape = read("templates/loc/TEST-PLAN.md").split("## (e)", 1)[1].split("\n## ", 1)[0]
        self.assertRegex(shape, r"known defect.*ordinary test")


class ShippedDocsTest(unittest.TestCase):
    """035 B-26: the README, the scenario docs and the skills say what the plugin does now."""

    def rows(self, heading: str) -> str:
        return read("README.md").split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0]

    def test_no_text_gives_an_old_rule_as_the_present_one(self):
        old = {"QA at any time": r"(?i)(loc-qa|\bQA\b)[^.\n]*\bat any time\b",
               "work on the recommended option": r"(?i)(work|goes on|continues|carries on)[^.\n]*\bon the recommended option\b|\bgo(es)? on with (the recommended|that) option\b",
               "a corrective deferred file": r"(?i)(other than|not) the (interim|recommended) option gets",
               "a lost report asked again only three times": r"(?i)ask(ed)? (for )?again[^.\n]*up to (3|three) times(?! alone)",
               "one e2e test per scenario of the PRD": r"(?i)one end-to-end test per (working )?PRD scenario"}
        files = [ROOT / "README.md", ROOT / "scenarios" / "README.md", *(ROOT / "scenarios").glob("[0-9]*.md"),
                 *(path for folder in ("skills", "agents", "rules", "templates") for path in (ROOT / folder).rglob("*.md"))]
        for path in files:
            text = path.read_text(encoding="utf-8")
            for name, pattern in old.items():
                with self.subTest(file=path.relative_to(ROOT).as_posix(), old=name):
                    self.assertNotRegex(text, pattern)

    def test_the_readme_names_every_skill_and_agent_and_no_other(self):
        for heading, folder, column in (("Skills", "skills/*/SKILL.md", 1), ("The team", "agents/*.md", 3)):
            named = {line.split("|")[column].strip(" `") for line in self.rows(heading).splitlines() if line.startswith("| ") and "`" in line}
            found = {path.parent.name if path.name == "SKILL.md" else path.stem for path in ROOT.glob(folder)}
            with self.subTest(heading):
                self.assertEqual(named - {"code-review"}, found)  # built into Claude Code

    def test_the_word_limits_of_the_readme_are_the_enforced_ones(self):
        row = next(line for line in self.rows("Compared with other skill packs").splitlines() if line.startswith("| **Context** |"))
        self.assertIn(f"a skill core ≤ {measure.LIMITS['skill']} words", row)
        self.assertIn(f"an agent ≤ {measure.LIMITS['agent']}", row)
        self.assertEqual(bool(measure.OVERRIDES), "exception" in row, "a limit with exceptions is given with them")

    def test_the_current_release_is_the_first_of_the_changelog(self):
        version = json.loads(read(".claude-plugin/plugin.json"))["version"]
        releases = [tuple(map(int, one.split("."))) for one in re.findall(r"(?m)^## (\d+\.\d+\.\d+) — ", read("CHANGELOG.md"))]
        self.assertEqual(releases[0], tuple(map(int, version.split("."))))
        self.assertEqual(releases, sorted(set(releases), reverse=True))

    def test_the_readme_counts_the_rules(self):
        words = sum(len(path.read_text(encoding="utf-8").split()) for path in (ROOT / "rules").glob("*.md"))
        self.assertEqual(set(re.findall(r"(\d+) words of rules", read("README.md"))), {str(words)})


if __name__ == "__main__":
    unittest.main()
