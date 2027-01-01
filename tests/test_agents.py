"""The project's recorded decisions: the architect agent, the judge and the skills that call them."""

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


def front(text: str) -> str:
    return re.match(r"^---\n(.*?)\n---\n", text, re.S).group(1)


class DecisionAgentsTest(unittest.TestCase):
    def test_architect_reads_only_and_has_both_modes(self):
        text = read("agents/architect.md")
        head = front(text)
        self.assertIn("name: architect", head)
        self.assertRegex(head, r"(?m)^tools: Read, Grep, Glob$")
        for marker in ("## Decisions", "Harvest", "Challenge", "**rewrite**", "recommended"):
            self.assertIn(marker, text)

    def test_opencode_builds_architect_as_read_only_subagent(self):
        SCRATCH.mkdir(parents=True, exist_ok=True)
        out = Path(tempfile.mkdtemp(dir=SCRATCH))
        self.addCleanup(shutil.rmtree, out, True)
        result = subprocess.run([sys.executable, "-B", str(ROOT / "opencode" / "build.py"), "--out", str(out)],
                                capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)
        head = front((out / "agents" / "architect.md").read_text(encoding="utf-8"))
        self.assertIn("mode: subagent", head)
        self.assertIn("edit: deny", head)

    def test_judge_weighs_decisions(self):
        text = read("agents/judge.md")
        self.assertIn("`## Decisions`", text)
        self.assertIn("challenges D-", text)
        self.assertIn("[D-", text)


class DecisionSkillsTest(unittest.TestCase):
    def test_orchestrate_calls_the_architect(self):
        self.assertIn("challenges D-", read("skills/loc-orchestrate/references/gates.md"))
        self.assertIn("`architect`", read("skills/loc-orchestrate/references/gates.md"))
        self.assertIn("`architect`", read("skills/loc-orchestrate/references/stuck.md"))

    def test_planning_cites_and_records_decisions(self):
        skill = read("skills/loc-planning/references/plan.md")
        self.assertIn("D-01", skill)
        self.assertRegex(skill, r"rubber-duck.*D-")
        prd = read("skills/loc-planning/references/prd.md")
        self.assertIn("## Decisions", prd)
        self.assertIn("keeps its number and is rewritten in full", prd)

    def test_entries_are_checked_by_the_architect_then_the_judge(self):  # 033 AC-56
        review = read("skills/loc-planning/references/prd.md").split("## 4. Review and write", 1)[1]
        architect = review.index("The `architect` agent, `Mode: entries`: the paths of both copies and of `changes.md`")
        judge = review.index("The `judge` agent, `Mode: entries`: the same paths, the input, the plan.")
        self.assertLess(architect, judge)
        self.assertIn("Any edit of a copy makes both reviews start again", review)
        self.assertIn("## Entries", read("agents/architect.md"))
        entries = read("agents/judge.md").split("## Mode: entries", 1)[1].split("\n## ", 1)[0]
        for part in ("**allowed**", "**not allowed**", "missing — <file, section>"):
            self.assertIn(part, entries)
        self.assertNotIn("or it cannot be done without it", entries)  # PRD 1.2.6.4: necessary is not accepted
        self.assertIn("necessary — ask the user", entries)
        self.assertIn("`necessary — ask the user`", review)

    def test_triage_says_how_to_fix_rounds_4_to_6(self):  # 024 B-54, B-58
        architect = read("agents/architect.md")
        triage = architect.split("## Triage", 1)[1].split("## Report", 1)[0]
        for verdict in ("**continue**", "**stuck**", "never drop a finding", "Rounds 4–6", "After round 6 nobody asks you again"):
            self.assertIn(verdict, triage)
        for gone in ("**fix**", "**leave**", "**ask**", "**retry**", "**plan**", "**search**", "**let go**"):
            self.assertNotIn(gone, triage)
        stuck = read("skills/loc-orchestrate/references/stuck.md")
        self.assertNotIn("## Triage", stuck)
        self.assertIn("`leftover.py` makes that choice", stuck)
        qa = read("skills/loc-qa/SKILL.md")
        self.assertIn("Before each of rounds 4–6 the `architect` agent in Triage mode", qa)
        self.assertIn("`continue` (it says how to fix it) or `stuck`", qa)

    def test_every_inbox_file_names_its_author(self):
        found = 0
        for path in [*ROOT.glob("skills/**/*.md"), *ROOT.glob("agents/*.md"), *ROOT.glob("rules/*.md"),
                     *ROOT.glob("hooks/*.py")]:
            lines = path.read_text(encoding="utf-8").splitlines()
            for number, line in enumerate(lines):
                if re.search(r"next_number\.py\S*\s.*--type |--type <question", line):
                    found += 1
                    # A command in Python source may continue on the next line.
                    self.assertIn("--by", "\n".join(lines[number:number + 2]), f"{path.relative_to(ROOT)}: {line[:80]}")
        self.assertGreaterEqual(found, 13)  # a plan's questions and loc-debug's leftovers go through leftover.py (024 B-51, B-58)

    def test_stuck_records_the_verdict_on_top(self):
        stuck = read("templates/loc/inbox/stuck.md")
        self.assertLess(stuck.index("**Architect (Triage):** plan"), stuck.index("\n## "))
        self.assertIn("`leftover.py`", read("skills/loc-orchestrate/references/stuck.md"))

    def test_questions_outside_a_skill_and_new_directories(self):
        rules = read("rules/core.md")
        self.assertIn("in a skill or not", rules)
        self.assertNotIn("the user tracks their own questions", rules)
        self.assertIn("a question the user may miss never does", rules)
        self.assertIn("When work waits on one, also ask it with `AskUserQuestion`", rules)
        self.assertIn("a filled one changes only on a basis the user accepted", rules)
        orchestrate = read("skills/loc-orchestrate/references/run.md")
        for marker in ("--add <dir>", "--leave <dir>", ".gitignore"):
            self.assertIn(marker, orchestrate)
        self.assertIn("**A blocker only the user can remove**", orchestrate)
        self.assertIn("a `question` file at once", orchestrate)

    def test_init_offers_git_and_a_project_brainstorm(self):
        init = read("skills/loc-init/SKILL.md")
        self.assertIn("`Run git init in <dir>` (recommended) or `No`", init)
        self.assertIn("go on as `loc-brainstorm`", init)  # 024 B-11: the project brainstorm comes first
        self.assertIn("`for <skill>`", init)
        brainstorm = read("skills/loc-brainstorm/SKILL.md")
        self.assertIn("skills/loc-init/references/frame.md", brainstorm)
        self.assertIn("→ moved to <file> <section>", read("skills/loc-init/references/brainstorm.md"))

    def test_init_harvests_after_migration(self):
        skill = read("skills/loc-init/SKILL.md")
        self.assertIn("harvest", skill)
        self.assertIn("`architect`", skill)


class OptionLabelTest(unittest.TestCase):
    def test_rule_names_options_and_accepts_delegated_answers(self):
        rule = read("rules/core.md").split("8. ")[1].split("\n9. ")[0]
        self.assertIn("as the architect recommends", rule)
        self.assertIn("088 A:", rule)
        self.assertIn("inbox_owner.py --number <NNN> --director", rule)
        self.assertIn("remains in `loc/inbox/` as hot input", rule)
        self.assertIn("Rejecting the recommendation alone creates no `deferred`", rule)

    def test_architect_names_options_by_verb(self):
        report = read("agents/architect.md").split("## Report")[1]
        self.assertNotRegex(report, r"(?m)^\d\. ")
        self.assertIn("Bears on:", report)

    def test_question_template_letters_only_options(self):
        template = read("templates/loc/inbox/question.md")
        options = template.split("## Options\n", 1)[1].split("\n## ", 1)[0].strip().splitlines()
        self.assertGreaterEqual(len(options), 2)
        for letter, line in zip("ABCDEFGH", options):
            self.assertRegex(line, rf"^- \*\*{letter}\b")


class ArchitectFirstTest(unittest.TestCase):
    def test_architect_decides_within_its_competence(self):
        text = read("agents/architect.md")
        for marker in ("## Competence", "## Priorities", "## Decide", "**decide**", "**escalate**",
                       "cost if wrong", "(architect, <date>)"):
            self.assertIn(marker, text)

    def test_only_an_escalation_asks_the_user(self):
        found = 0
        for path in [*ROOT.glob("skills/**/*.md"), *ROOT.glob("agents/*.md"), *ROOT.glob("rules/*.md")]:
            # A change to Goal, Core idea or Scenarios, and a divergent pick, are always the user's.
            if path.name in ("prd.md", "divergent.md"):
                continue
            for line in path.read_text(encoding="utf-8").splitlines():
                if "--type question" in line:
                    found += 1
                    # What a bug needs to be reproduced is a fact only the user has: nobody recommends an answer (PRD 4.6.1).
                    if '--source "quick <NNN>" --by loc-debug' in line:
                        continue
                    # What loc-eval asks is a stranger's question or a consent: it recommends nothing (tests/test_eval.py, UntrustedTest).
                    if path.parent.name == "loc-eval" and '--source "<name>/EVAL.md" --by loc-eval' in line:
                        continue
                    # Who recommends: the architect, or the judge when no document says what is correct.
                    self.assertRegex(line, r'--by ("<?architect \(|judge|"judge)',
                                     f"{path.relative_to(ROOT)}: {line[:80]}")
        self.assertGreaterEqual(found, 3)

    def test_skills_call_the_architect_before_a_question(self):
        planning = read("skills/loc-planning/references/plan.md").split("## 4.")[1].split("## 5.")[0]
        self.assertIn("Decide", planning)
        orchestrate = read("skills/loc-orchestrate/references/run.md")
        rule4 = orchestrate.split("**Rule 4**")[1].splitlines()[0]
        self.assertIn("Decide", rule4)

    def test_brainstorm_is_open_until_approved(self):
        self.assertIn("**Status:** open", read("templates/loc/inbox/brainstorm.md"))
        skill = read("skills/loc-brainstorm/SKILL.md")
        for marker in ("approved <date>", "inbox_owner.py --number", "--director"):
            self.assertIn(marker, skill)


class StuckInPlanTest(unittest.TestCase):
    def test_search_milestone_records_in_the_plan(self):
        stuck = read("skills/loc-orchestrate/references/stuck.md")
        milestone = stuck.split("## Stuck search milestone")[1].split("\n## ")[0]
        for marker in ("## Stuck gates", "**Remains:**", "**Continued with:**", '`"plan"`'):
            self.assertIn(marker, milestone)
        self.assertNotIn("next_number.py", milestone)
        self.assertNotIn("Challenge", milestone)
        closing = stuck.split("## Closing what the plan resolved")[1].split("\n## ")[0]
        self.assertIn("`leftover.py --part errors`", closing)
        orchestrate = read("skills/loc-orchestrate/references/run.md")
        self.assertIn("## Stuck gates", orchestrate)
        self.assertNotIn("single `stuck` file", orchestrate)
        self.assertNotIn("Challenge", read("templates/loc/inbox/stuck.md"))

    def test_triage_asks_only_beyond_competence(self):
        triage = read("agents/architect.md").split("## Triage")[1].split("## Report")[0]
        self.assertIn("in circles", triage.split("**continue**")[1].split("**stuck**")[0])
        self.assertIn("beyond your competence", triage.split("**stuck**")[1])


class PlanGateTriageTest(unittest.TestCase):
    def test_failed_plan_gate_follows_the_golden_rule(self):
        gate = read("skills/loc-orchestrate/references/stuck.md").split("## The plan gate")[1].split("\n## ")[0]
        for marker in ("golden rule", "round 6", "leftover.py", "open — gate failed"):
            self.assertIn(marker, gate)

    def test_review_file_waits_for_the_director(self):
        standalone = read("skills/loc-review/references/review.md").split("## 7. Report to inbox")[1].split("## 8.")[0]
        self.assertNotIn("the user decides", standalone)
        for marker in ("`judge`", "no `U`"):
            self.assertIn(marker, standalone)
        merge = read("skills/loc-review/references/review.md").split("## 6. Merge")[1].split("## 7.")[0]
        for marker in ("`question`", "`challenges D-NN`",
                       "`pre_user.py`", "the `architect` agent, then the `judge`", "else a `question` file"):
            self.assertIn(marker, merge)

    def test_pm_orders_inbox_work_with_plans(self):
        pm = read("agents/pm.md")
        for marker in ("`deferred`", "`stuck`", "`review`", "`question`", "`user`", "`## Resolution`", "`U`"):
            self.assertIn(marker, pm)
    def test_pm_leaves_an_incomplete_review_out(self):  # 035 B-11
        pm = read("agents/pm.md")
        self.assertIn("a `review` only with `**Status:** done`", pm)
        self.assertIn("Any other review is no work yet: leave it out entirely", pm)
        self.assertIn("`U` or unanswered files wait for the user", pm)
        self.assertIn("No changes: say so and give no command", pm)

    def test_pm_routes_answers_by_source_and_active_state(self):
        pm = read("agents/pm.md")
        self.assertIn("an answered file whose `**Source:**` plan has active state (`phase` other than `done`)", pm)
        self.assertIn("merges into `loc-orchestrate <plan NNN>`", pm)
        self.assertIn("a closed plan or no active plan goes to `loc-planning <NNN>`", pm)
        self.assertIn("never emits both items for one answer", pm)


class PmTest(unittest.TestCase):
    def test_pm_reads_only_and_orders_the_queue(self):
        text = read("agents/pm.md")
        head = front(text)
        self.assertIn("name: pm", head)
        self.assertRegex(head, r"(?m)^tools: Read, Grep, Glob$")
        for marker in ("## Priorities", "## Goal", "plan_queue.py --set", "urgent", "running"):
            self.assertIn(marker, text)

    def test_opencode_builds_pm_as_read_only_subagent(self):
        SCRATCH.mkdir(parents=True, exist_ok=True)
        out = Path(tempfile.mkdtemp(dir=SCRATCH))
        self.addCleanup(shutil.rmtree, out, True)
        result = subprocess.run([sys.executable, "-B", str(ROOT / "opencode" / "build.py"), "--out", str(out)],
                                capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)
        head = front((out / "agents" / "pm.md").read_text(encoding="utf-8"))
        self.assertIn("mode: subagent", head)
        self.assertIn("edit: deny", head)

    def test_skills_call_the_pm(self):
        planning = read("skills/loc-planning/references/plan.md")
        self.assertIn("`pm`", planning)
        self.assertIn("--set", planning)
        init = read("skills/loc-init/SKILL.md")
        for marker in ("`pm`", "regroup", "deferred", "--set"):
            self.assertIn(marker, init)


class EmptyReviewTest(unittest.TestCase):
    def test_an_empty_diff_passes_the_gate_without_rounds(self):
        skill = read("skills/loc-review/SKILL.md")
        self.assertIn("only `loc/` changed", skill)
        self.assertIn("`rounds: 0, passed: true`", read("skills/loc-orchestrate/references/qa.md"))


if __name__ == "__main__":
    unittest.main()
