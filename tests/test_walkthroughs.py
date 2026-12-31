"""loc-review's walkthrough scope (brainstorm 022, B-40…B-43, AC-36…AC-38)."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


class WalkthroughTest(unittest.TestCase):
    def setUp(self):
        self.skill = read("skills/loc-review/SKILL.md")

    def test_a_fourth_scope_and_its_argument(self):
        # AC-36
        self.assertIn("walkthroughs [<input>]", self.skill.split("---", 2)[1])
        scope = self.skill.split("## 1. Scope and requirements", 1)[1].split("\n## ", 1)[0]
        options = [line.split("`")[1] for line in scope.splitlines() if line.startswith("  - `")]
        # AskUserQuestion takes at most four options, so the fifth scope is a question of its own.
        self.assertEqual(options, ["Whole product", "Whole test suite", "Walkthroughs", "Patterns", "Run all tests"])
        self.assertIn("never a fifth option", scope)
        self.assertIn("**`walkthroughs [<input>]`**: scope `Walkthroughs` below, without asking", scope)
        self.assertIn("Never inside a QA step", scope)
        for rel in ("skills/loc-orchestrate/references/qa.md", "skills/loc-qa/SKILL.md"):
            self.assertNotIn("walkthrough", read(rel).lower(), rel)

    def test_patterns_are_checked_by_the_review_and_the_setup(self):  # 033 B-74, B-75
        rules = "${CLAUDE_PLUGIN_ROOT}/skills/loc-init/references/patterns.md"
        self.assertIn("patterns | run-tests | everything", self.skill.split("---", 2)[1])
        self.assertIn("or all five scopes, without asking", self.skill)
        step = read("skills/loc-review/references/review.md").split("## 4. Patterns", 1)[1].split("\n## ", 1)[0]
        for text in (step, read("skills/loc-init/references/draft.md")):
            self.assertIn(rules, text)
        self.assertIn("`judge` agent, `Mode: entries`", step)
        self.assertIn("`patterns` joins that `Missing`", read("skills/loc-init/SKILL.md"))
        self.assertIn("`patterns` to check `loc/PATTERNS.md`", read("skills/loc-init/references/frame.md"))
        text = read("skills/loc-init/references/patterns.md")
        self.assertIn("loc/state/patterns-review.md", text)  # loc/ is not in git: the only copy of a removed entry
        self.assertIn("when nothing shows it is wrong, it stays", text)
        self.assertIn("A `❌` entry about something the project does not use stays", text)
        self.assertIn("once had and no longer has", text)
        self.assertIn("`Dropped: <its numbers>`", read("skills/loc-init/references/frame.md"))
        self.assertIn("except the numbers in `Dropped:`", read("skills/loc-init/references/draft.md"))
        self.assertLess(text.index("1. Copy the old text"), text.index("2. Change `loc/PATTERNS.md`"))
        self.assertIn("Only for the scope `patterns`", step)  # else a plan's review rewrites the notes
        self.assertIn("an entry not shown wrong or useless is `not allowed`", read("agents/judge.md"))

    def test_all_tests_run_only_when_the_user_asks(self):
        # loc-qa and loc-debug run only what a change can break: the review is the one place left for the whole set.
        self.assertIn("this one is its own question in the same call", self.skill)
        step = read("skills/loc-review/references/review.md").split("## 5. Run all tests", 1)[1].split("\n## ", 1)[0]
        for part in ("Only for the scope `run-tests`", "fixing nothing", "never `rejected`", "**Long commands**", "§6 waits for every result"):
            self.assertIn(part, step)
        self.assertIn("only for the scope `Run all tests`", read("agents/reviewer.md"))

    def test_each_scope_has_its_own_diff_file(self):  # 033 B-68: all diffs are made before the one agent starts
        skill = (ROOT / "skills" / "loc-review" / "SKILL.md").read_text(encoding="utf-8")
        # review_run.py writes them, one per batch (tests/test_review_run.py); the skill makes none of its own.
        self.assertIn("review_run.py start", skill)
        self.assertNotIn("review_diff.py", skill)
        self.assertIn('f"loc/review/{', read("scripts/review_run.py"))

    def test_no_diff_needed_and_the_requirements(self):
        # AC-37
        scope = self.skill.split("  - `Walkthroughs`", 1)[1].split("\n", 1)[0]
        self.assertIn("No diff: only its name and requirements", scope)
        self.assertIn("the input named (a brainstorm, a plan, a PRD fragment), else `loc/PRD.md`", scope)
        self.assertIn("`CLAUDE.md`", scope)

    def test_a_fresh_agent_writes_the_stories_and_the_duck_checks_them(self):
        # AC-38
        review = read("skills/loc-review/references/review.md")
        step = review.split("## 3. Walkthroughs", 1)[1].split("\n## ", 1)[0]
        self.assertIn("`researcher` agent, `Mode: walkthroughs`", step)
        self.assertIn("never the session history", step)
        self.assertIn("`loc/review/<date>-<input or product>-walkthroughs.md`, never over an earlier one", step)
        self.assertIn("that stories file, `Mode: walkthroughs`", step)
        self.assertIn("`rubber-duck` agent", step)
        self.assertIn("source `[walkthrough]`", step)
        self.assertIn("`[walkthrough]`)", review.split("## 6. Merge", 1)[1])
        agent = read("agents/researcher.md").split("## Walkthrough mode", 1)[1]
        for phrase in ("`Mode: walkthroughs`", "5–8 numbered stories", "each entry point", "the smallest and the largest case",
                       "a failure or stuck path", "the user saying no", "`Scenarios`", "never judge",
                       "its decisions override the code"):
            self.assertIn(phrase, agent)
        duck = read("agents/rubber-duck.md").split("**Walkthroughs.**", 1)[1].split("\n## ", 1)[0]
        self.assertIn("judge only the stories", duck)
        self.assertIn("Skip the plan and diff checks", duck)

    def test_the_release_is_at_least_2_33_0(self):
        import json
        version = json.loads(read(".claude-plugin/plugin.json"))["version"]
        self.assertRegex(version, r"^\d+\.\d+\.\d+$")
        self.assertGreaterEqual(tuple(int(n) for n in version.split(".")), (2, 33, 0))
        self.assertIn(f"## {version} —", read("CHANGELOG.md"))


if __name__ == "__main__":
    unittest.main()
