"""What each agent must decide, whom it may call and what it may use (brainstorm 035, B-15; PRD 3.1.3, 3.2, 3.11, 3.13, 3.14)."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
READ_ONLY = {"Read", "Grep", "Glob"}


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def tools(agent: str) -> list:
    return [name.strip() for name in re.search(r"(?m)^tools:(.*)$", read(f"agents/{agent}.md")).group(1).split(",")]


def section(text: str, heading: str) -> str:
    return text.split(f"## {heading}", 1)[1].split("\n## ", 1)[0]


class JudgeTest(unittest.TestCase):
    def test_missing_required_behaviour_is_a_fix_before_the_users_loss_is_weighed(self):
        steps = section(read("agents/judge.md"), "How you decide")
        rule = steps.index("**Required behaviour is missing → `fix`.**")
        self.assertLess(steps.index("**Not in the code → `enough`.**"), rule)
        self.assertLess(rule, steps.index("**Otherwise ask"))
        text = steps[rule:].split("\n", 1)[0]
        for part in ("acceptance criterion", "`Invariants`", "decision", "`Scenarios`", "Quote"):
            self.assertIn(part, text)

    def test_the_silence_of_the_code_is_no_reason_for_enough(self):
        steps = section(read("agents/judge.md"), "How you decide")
        absent = steps.split("**Not in the code → `enough`.**", 1)[1].split("\n", 1)[0]
        self.assertIn("That required behaviour is absent never makes a finding false", absent)
        self.assertIn("never by what the code does or leaves out", steps)

    def test_enough_for_a_failing_test_is_void(self):
        failing = section(read("agents/judge.md"), "Failing tests")
        self.assertIn("is never `enough`", failing)
        self.assertIn("void", failing)
        self.assertIn("no marker or note", failing)
        for word in ("`test — ", "`code — ", "`question`"):
            self.assertIn(word, failing)

    def test_no_text_or_script_offers_a_marker_for_an_enough_test(self):
        for folder in ("agents", "skills", "scripts", "hooks", "rules", "templates"):
            for path in (ROOT / folder).rglob("*"):
                if path.suffix in (".md", ".py"):
                    self.assertNotRegex(path.read_text(encoding="utf-8"), r"judge[-_]enough", str(path))


class ChangedFactTest(unittest.TestCase):
    def test_triage_sends_a_changed_fact_to_the_user_not_to_the_leftovers(self):
        triage = section(read("agents/architect.md"), "Triage")
        for part in ("`stuck — changed fact:", "with the source of both", "`pre_user.py changed-fact`", "never `leftover.py`",
                     "dependent work waits"):
            self.assertIn(part, triage)

    def test_whoever_asks_for_triage_knows_it(self):
        gates = next(line for line in read("rules/core.md").splitlines() if line.startswith("6. "))
        self.assertIn("a changed fact: `pre_user.py changed-fact`", gates)
        for path in ("skills/loc-orchestrate/references/stuck.md", "skills/loc-orchestrate/references/qa.md"):
            with self.subTest(path=path):
                self.assertRegex(read(path), r"changed fact[^\n]*`pre_user\.py changed-fact`")


class CallersTest(unittest.TestCase):
    def test_every_agent_that_must_call_another_may(self):
        needed = {"reviewer": ("rubber-duck", "design-critic", "researcher", "architect", "judge", "code-review"),
                  "debugger": ("architect", "judge", "loc-journal")}
        for agent, called in needed.items():
            rule = next(line for line in read(f"agents/{agent}.md").splitlines() if re.search(r"only agents you start|You start only", line))
            for name in called:
                with self.subTest(agent=agent, called=name):
                    self.assertIn(f"`{name}`", rule)
            self.assertLessEqual({"Agent", "SendMessage", "Skill"}, set(tools(agent)))

    def test_every_unique_finding_reaches_the_judge(self):
        self.assertIn("none is dropped, the `judge` gets every one", read("agents/reviewer.md"))
        self.assertIn("duplicates merged (`merge`) before the judge", read("skills/loc-review/references/review.md"))

    def test_the_agents_that_only_read_stay_so(self):
        for agent in ("judge", "architect", "pm", "rubber-duck", "design-critic"):
            with self.subTest(agent=agent):
                self.assertEqual(set(tools(agent)), READ_ONLY)


class WebTest(unittest.TestCase):
    def test_only_the_researcher_reaches_the_web(self):
        for path in (ROOT / "agents").glob("*.md"):
            web = {name for name in tools(path.stem) if name.startswith(("Web", "mcp__"))}
            with self.subTest(agent=path.stem):
                self.assertEqual(web, {"mcp__scrapling__*", "WebSearch", "WebFetch"} if path.stem == "researcher" else set())

    def test_scrapling_comes_first_and_the_fallback_says_why(self):
        mode = section(read("agents/researcher.md"), "References mode")
        self.assertLess(mode.index("Scrapling"), mode.index("`WebSearch`"))
        for part in ("only when", "is not there or could not get", "never the project's name, its files or the user's words",
                     "really fetched", "`Path: Scrapling`", "`Fallback: <", "never a reference", "Only `GET`"):
            self.assertIn(part, mode)


class ReadmeTest(unittest.TestCase):
    def line(self, start: str) -> str:
        return next(line for line in read("README.md").splitlines() if line.startswith(start))

    def test_the_readme_says_what_the_guards_do(self):
        self.assertIn("any mention of AI", self.line("- **No AI in commits.**"))
        self.assertIn("`ad_hoc_commit.py`", self.line("- **No AI in commits.**"))
        self.assertIn("additionalDirectories", self.line("- **Writes stay in the project.**"))
        self.assertIn("unfinished `quick`", self.line("- **Agents start only after their checks.**"))

    def test_the_readme_says_how_the_researcher_uses_the_web(self):
        for start in ("| 🔎 | **Researcher**", "- **`loc-planning`** has you choose a visual direction"):
            with self.subTest(line=start):
                self.assertIn("Scrapling first", self.line(start))


if __name__ == "__main__":
    unittest.main()
