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
        import sys
        sys.path.insert(0, str(ROOT / "scripts"))
        import measure
        row = next(line for line in self.rows("Compared with other skill packs").splitlines() if line.startswith("| **Context** |"))
        self.assertIn(f"a skill core ≤ {measure.LIMITS['skill']} words", row)
        self.assertIn(f"an agent ≤ {measure.LIMITS['agent']}", row)
        self.assertEqual(bool(measure.OVERRIDES), "exception" in row, "a limit with exceptions is given with them")

    def test_the_current_release_is_the_first_of_the_changelog(self):
        import json
        import re
        version = json.loads(read(".claude-plugin/plugin.json"))["version"]
        releases = [tuple(map(int, one.split("."))) for one in re.findall(r"(?m)^## (\d+\.\d+\.\d+) — ", read("CHANGELOG.md"))]
        self.assertEqual(releases[0], tuple(map(int, version.split("."))))
        self.assertEqual(releases, sorted(set(releases), reverse=True))


BRAINSTORM = next(iter((ROOT / "loc" / "inbox").rglob("035-*brainstorm-prd-overriding-guidelines-audit.md")), None)


@unittest.skipUnless(BRAINSTORM, "the audit 035 is not here: loc/ is not in git, so a fresh clone has none")
class AuditRoadmapTest(unittest.TestCase):
    """035: every accepted decision has its criterion and one plan that owns it."""

    def test_every_decision_has_a_criterion_and_one_plan(self):
        import re
        # A decision moved to another brainstorm is that one's.
        text = re.sub(r"(?m)^.*→ moved to brainstorm \d+$\n?", "", BRAINSTORM.read_text(encoding="utf-8"))
        every = [f"{n:02}" for n in range(1, 27)]
        self.assertEqual(re.findall(r"(?m)^- B-(\d\d) — ", text), every)
        self.assertEqual(re.findall(r"(?m)^- AC-(\d\d) \(B-\1\): ", text), every)
        owners = {}
        for line in re.findall(r"(?m)^\| B-\d\d.*$", text):
            cells = [cell.strip() for cell in line.split("|")]
            link = re.search(r"\]\(\.\./\.\./((?:plans|tmp/done)/plan(\d+)\.md)\)", cells[2])
            if not link:
                continue  # another table about the decisions
            with self.subTest(decisions=cells[1]):
                self.assertTrue((ROOT / link[1]).is_file(), link[1])
                self.assertRegex(cells[3], r"^(done|in progress)\b")
            for number in re.findall(r"B-(\d\d)", cells[1]):
                owners.setdefault(number, []).append(int(link[2]))
        self.assertEqual(sorted(owners), every)
        self.assertEqual({number: plans for number, plans in owners.items() if len(plans) != 1}, {})
        self.assertEqual({plan for plans in owners.values() for plan in plans}, set(range(93, 113)))


if __name__ == "__main__":
    unittest.main()
