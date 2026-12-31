"""A project with a user interface: the `## Frontend` section, the UI checks in the QA step,
the visual direction in brainstorms and the design review."""

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRATCH = ROOT / "tmp" / "scratch" / "tests"


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def section(text: str, heading: str) -> str:
    return text.split(heading, 1)[1].split("\n## ", 1)[0]


class FrontendSectionTest(unittest.TestCase):
    def test_template_describes_the_section(self):
        body = section(read("templates/CLAUDE.md"), "## Frontend")
        for part in ("user interface", "empty", "design plugin", "review", "UI check",
                     "screenshot", "widths"):
            self.assertIn(part, body)

    def test_init_adds_the_section_to_an_existing_claude_md(self):
        SCRATCH.mkdir(parents=True, exist_ok=True)
        project = Path(tempfile.mkdtemp(dir=SCRATCH))
        self.addCleanup(shutil.rmtree, project, True)
        subprocess.run(["git", "init", "-q"], cwd=project, check=True)
        (project / "CLAUDE.md").write_text("## Commands\n`make test`\n", encoding="utf-8")
        from tests.test_scripts import describe_project
        describe_project(project)
        out = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "init_project.py"), "--project", ".", "--setup"],
                             cwd=project, capture_output=True, text=True, encoding="utf-8")
        report = json.loads(out.stdout)
        added = [u for u in report["updated"] if u["path"] == "CLAUDE.md"][0]["added"]
        self.assertIn("Frontend", added)
        self.assertIn("## Frontend", (project / "CLAUDE.md").read_text(encoding="utf-8"))

    def test_brainstorm_mapping_names_the_section(self):
        table = read("skills/loc-init/references/brainstorm.md")
        self.assertRegex(table, r"\| a user interface[^|]*\| `Frontend` \|")

    def test_test_plan_example_has_ui_layers(self):
        text = read("templates/loc/TEST-PLAN.md")
        self.assertRegex(text, r"\| ui \|[^\n]*Frontend")
        self.assertRegex(text, r"\| screenshots \|[^\n]*Frontend")


class PlanningUiTest(unittest.TestCase):
    def test_planning_leaves_the_ui_checks_to_qa(self):
        # Issue #61: a UI milestone holds no ui_check.py; the QA step runs it once, at the plan's end.
        text = read("skills/loc-planning/references/plan.md")
        self.assertIn("`ui_check.py` and the design review of the changed pages", text)
        self.assertIn("**Manual check:**", text)

    def test_the_look_is_picked_in_planning_not_in_a_brainstorm(self):
        # 024 B-26: a brainstorm takes everything; the visual direction is picked before the plan.
        self.assertNotIn("visual direction", read("skills/loc-brainstorm/SKILL.md"))
        self.assertIn("a visual direction or a concept", read("skills/loc-planning/references/plan.md"))


class DesignReviewTest(unittest.TestCase):
    def test_review_runs_the_design_review_alongside(self):
        text = read("skills/loc-review/references/review.md")
        step2 = section(text, "## 2. Review, in parallel")
        self.assertIn("## Frontend", step2)
        self.assertIn("`design-critic` agent in `full` mode", step2)
        self.assertIn("references/design.md", step2)
        self.assertIn("`Design plugin`", step2)
        self.assertIn("same step", step2)
        step3 = section(text, "## 6. Merge")
        self.assertIn("`[design]`", step3)


class DesignFlowTest(unittest.TestCase):
    """The plugin designs on its own: designer builds, ui_check.py measures, design-critic judges."""

    def test_reference_wires_the_agents_the_checks_and_the_sheet(self):
        text = read("skills/loc-orchestrate/references/design.md")
        for part in ("`designer` agent", "`design-critic` agent in `full` mode",
                     "ui_check.py --detect", "--check", "--tokens <Tokens>", "ask once (a `question` file)", "declined <date>",
                     "loc/tmp/design/references", "general words", "never assets", "leftover.py --part look", "beside a reference",
                     "join the findings file"):
            self.assertIn(part, text)

    def test_skills_point_to_the_reference(self):
        for rel in ("skills/loc-orchestrate/references/run.md", "skills/loc-planning/references/plan.md", "skills/loc-review/references/review.md",
                    "skills/loc-init/SKILL.md"):
            self.assertIn("references/design.md", read(rel), rel)
        orchestrate = read("skills/loc-orchestrate/references/run.md")
        self.assertIn("`designer` agent", orchestrate)
        self.assertIn("its checks come at the plan's end", orchestrate)
        self.assertIn("ui_check.py", read("skills/loc-planning/references/plan.md"))
        self.assertIn("ui_check.py", read("templates/CLAUDE.md"))

    def test_init_fills_the_section_itself(self):
        # 2.28.0 told the user to fill it, so a course found nothing to do and the section stayed empty.
        init = read("skills/loc-init/SKILL.md")
        self.assertIn("fill an empty `## Frontend` before this report: in a new project yourself", init)
        next_step = init.split("Then point out the next step:", 1)[1].split("- **Project brainstorm.**", 1)[0]
        self.assertNotIn("Frontend", next_step)
        filled = section(read("skills/loc-orchestrate/references/design.md"), "## Filled by `loc-init`")
        for part in ("Edit tool", "ui_check.py --detect", "Pages", "Tokens: none yet"):
            self.assertIn(part, filled)

    def test_scene_views_reach_states_an_address_cannot(self):
        text = read("skills/loc-orchestrate/references/design.md")
        self.assertIn("Scene views: none", text)
        self.assertIn("states an address cannot reach", text)
        self.assertIn("the `Scene views` command", section(text, "## End of the plan"))
        self.assertIn("Scene views", read("templates/CLAUDE.md"))
        self.assertIn("scene views", read("agents/design-critic.md"))

    def test_agents_build_and_judge_but_never_both(self):
        designer = read("agents/designer.md")
        critic = read("agents/design-critic.md")
        self.assertIn("tools: Read, Grep, Glob, Edit, Write", designer)
        self.assertIn("tools: Read, Grep, Glob\n", critic)
        for part in ("Second pass", "tokens file", "375 px", "never assets", "Never run commands"):
            self.assertIn(part, designer)
        self.assertNotIn("## Light", critic)
        for part in ("## Full", "judged from code", "copy of one reference", "Findings: <n>"):
            self.assertIn(part, critic)


class ReadmeTest(unittest.TestCase):
    def test_readme_explains_frontend_projects(self):
        text = read("README.md")
        # The section quotes a `## Frontend` heading in a code block, so cut at the next section.
        body = text.split("## Frontend projects", 1)[1].split("\n## Guards", 1)[0]
        for part in ("## Frontend", "CLAUDE.md", "loc-review"):
            self.assertIn(part, body)

    def test_readme_says_what_the_agents_leave_on_disk(self):  # 035 B-19
        text = read("README.md")
        body = text.split("## Frontend projects", 1)[1].split("\n## Guards", 1)[0]
        for part in ("loc/tmp/design/sketches/", "every width", "loc/state/divergent/", "loc/state/<NNN>-findings.md"):
            self.assertIn(part, body)
        diagram = next(line for line in text.splitlines() if line.startswith("- **Answers with a picture.**"))
        for part in ("same file", "keep", "`## Diagrams`"):
            self.assertIn(part, diagram)
        journal = next(line for line in text.splitlines() if line.startswith("| `loc-journal` |"))
        for part in ("nothing when nothing changed", "checked"):
            self.assertIn(part, journal)


class ArtifactScenarioTest(unittest.TestCase):
    def test_a_scenario_proves_the_agents_on_real_files(self):  # 035 B-19
        text = read("scenarios/17-design-artifacts.md")
        expected = [line for line in section(text, "## Expected").splitlines() if line.startswith("- E")]
        self.assertEqual(len(expected), 7)
        for line in expected:
            self.assertIn("Check: `", line)
        self.assertNotIn("MANUAL", text)
        tasks = section(text, "## Steps")
        for part in ("references/divergent.md", "references/design.md", "designer agent", "design-critic agent"):
            self.assertIn(part, tasks)
        # The task must not give the answer away.
        for hint in ("sticker", "375", "generic", "cover"):
            self.assertNotIn(hint, tasks)


class ReferencesTest(unittest.TestCase):
    def test_a_reference_is_fetched_and_seen_scrapling_first(self):  # 035 B-15
        text = section(read("skills/loc-orchestrate/references/design.md"), "## References")
        for part in ("`Mode: references`", "3–5", "Scrapling", "only when Scrapling", "`Path:`", "`Fallback:`",
                     "is no reference", "what not to take"):
            self.assertIn(part, text)
        self.assertLess(text.index("ui_check.py"), text.index("Then a note per reference"))

    def test_the_visual_variants_start_from_the_references(self):
        variants = read("skills/loc-planning/references/divergent.md").split("3. **Variants.**", 1)[1].split("\n4. ", 1)[0]
        self.assertIn("With `References: on`", variants)
        self.assertIn("references/design.md", variants)


if __name__ == "__main__":
    unittest.main()
