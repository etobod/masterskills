"""Ideas taken from other skill packs: budgets, the "does this code need to exist" ladder,
the grill mode of brainstorming and the marking of diagram elements."""

import importlib.util
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def front(text: str) -> str:
    return re.match(r"^---\n(.*?)\n---\n", text, re.S).group(1)


def measure():
    spec = importlib.util.spec_from_file_location("measure", ROOT / "scripts" / "measure.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class BudgetTest(unittest.TestCase):
    def test_judge_fixes_visible_defects(self):
        # A judge passed unstyled buttons beside styled chips as "enough": still clickable.
        judge = (ROOT / "agents" / "judge.md").read_text(encoding="utf-8")
        self.assertIn("A visible defect on a screen the plan changes", judge)
        self.assertIn('"it still works" is no reason for `enough`', judge)

    def test_every_file_is_within_its_budget(self):
        # The limits live only in measure.py; a copy of them here had to change with every raise.
        self.assertEqual(measure().measure(ROOT)["over"], [])


class PrdBeforePlanTest(unittest.TestCase):
    def test_planning_asks_for_prd_points_before_the_plan(self):
        # Agents rejected work for a goal still waiting in an unanswered PRD question while planning went on.
        skill = read("skills/loc-planning/SKILL.md")
        step = skill.split("5. **What the team will read, before the plan.**", 1)[1].split("\n## ", 1)[0]
        # The check runs in the main session, before the planner agent that writes the plan (B-05).
        self.assertLess(skill.index("What the team will read, before the plan"),
                        skill.index('Agent(subagent_type: "masterskills:planner"'))
        self.assertIn("## 5. Write the plan", read("skills/loc-planning/references/plan.md"))
        self.assertIn("write no plan until they answer", step)
        prd = read("skills/loc-planning/references/prd.md")
        self.assertIn("**Before the plan** (SKILL.md §2 step 5)", prd)
        self.assertIn("`Invariants`, `Limits` and `## Frontend` of `CLAUDE.md`", prd)
        self.assertIn("before the plan, no plan is written", prd)
        self.assertIn("naming the refused point in `## Risks and decisions`", prd)
        # An unanswered question must not lose the input: it names it and how planning resumes.
        self.assertIn('--source "<input file, or the plan after its gate; a PRD heading or the task text (one line, without double quotes, dollar signs, backticks or backslashes), then key <key>>"', prd)
        self.assertIn("then /masterskills:loc-planning <input NNN>", prd)
        self.assertIn("An answered `PRD:` or `Pick:` question whose `**Source:**` is not a plan is planned from that input", skill)
        # A second run on the same input must not ask again: the director looped, one question per pass.
        self.assertIn("An open `PRD:` question with this input as `**Source:**` already asks it: unanswered, point to it", step)
        self.assertIn("answered under `## Resolution`, apply the answer (`references/prd.md`), then plan", step)
        self.assertIn("the item waits for the user on that `U` file, never run again before its answer",
                      read("skills/loc-director/SKILL.md"))


class DivergentCriticTest(unittest.TestCase):
    """plan 86, B-03: the critic judges divergent variants; it never picks."""

    def test_the_critic_has_a_divergent_mode(self):
        text = read("agents/design-critic.md")
        section = re.search(r"## Divergent\n(.*?)\n## ", text, re.S).group(1)
        for phrase in ("fit another project", "make it first", "names a fact from the Facts",
                       "known opposite", "`loc/moves.md`", "working parts are whole", "never pick"):
            self.assertIn(phrase, section)
        self.assertIn("`<name>: pass` or `<name>: fail`", text)
        self.assertIn("light, full or divergent", text)
        # a divergent report lists every pass; the "never list what passed" rule is for light and full
        self.assertIn("outside `divergent`, never list what passed", text)

    def test_the_designer_sketches_variants_then_builds_the_pick(self):
        text = read("agents/designer.md")
        self.assertIn("as a sketch", text)
        self.assertIn("a later plan builds the picked one in full", text)


class DivergentFlowTest(unittest.TestCase):
    """Brainstorm 014: loc-planning makes a divergent choice before the plan; no milestone builds an unpicked one."""

    def test_planning_picks_before_the_plan(self):
        skill = read("skills/loc-planning/SKILL.md")
        text = read("skills/loc-planning/references/plan.md")
        step = text.split("6. **Divergent choices, before the plan.**", 1)[1].split("\n", 1)[0]
        for phrase in ("A name, a text, a visual direction or a concept", "never identifiers in code",
                       "references/divergent.md", "No pick yet: write no plan", "An open `Pick:` question",
                       "The plan builds only the pick, as a proof milestone"):
            self.assertIn(phrase, step)
        self.assertIn("There is no divergent milestone", text)
        # Step 5 must not turn an undecided look into a bare PRD question, bypassing the variants (rubber-duck).
        self.assertIn("an undecided name, text, look or concept is left to step 6", skill.split("5. **What the team will read", 1)[1].split("\n", 1)[0])
        self.assertIn("An answered `PRD:` or `Pick:` question", skill)

    def test_orchestrate_no_longer_runs_divergent_milestones(self):
        for path in ("skills/loc-orchestrate/references/run.md", "skills/loc-orchestrate/SKILL.md"):
            text = read(path)
            for phrase in ("**Kind:** divergent", "divergent_log.py", "interim pick"):
                self.assertNotIn(phrase, text, path)
        self.assertFalse((ROOT / "skills/loc-orchestrate/references/divergent.md").exists())

    def test_the_procedure_asks_the_user_before_the_plan(self):
        text = read("skills/loc-planning/references/divergent.md")
        for step in ("1. **Default.**", "2. **Start.**", "3. **Variants.**", "4. **Critic.**", "5. **Pick.**"):
            self.assertIn(step, text)
        for phrase in ("seed.py visual|text|idea", "moves.py show --last 12", "`design-critic` agent in `divergent` mode",
                       "loc/state/divergent/<key>-<slug>.md", "loc/tmp/design/sketches/<key>/",
                       "loc/tmp/design/shots/<key>", 'moves.py add "<its move>" --plan <key>',
                       "Never ask yourself: the `Pick:` question below", "scripts/ui_check.py --detect` finds Playwright",
                       "otherwise the critic judges the sketch's code", "the recommended one first", "moves.py add",
                       "At most one is the **safe** variant", "reworked once"):
            self.assertIn(phrase, text)
        # A heading or text input has no number: the files of a resumed run are named by the key (017 #1).
        self.assertNotIn("<input NNN>-<slug>", text)
        for gone in ("--by interim", "--built", "deferred"):
            self.assertNotIn(gone, text)
        answer = text.split("## The user's answer", 1)[1]
        for phrase in ("**A variant**: the plan builds it", "`loc/PRD.md` `## Decisions`",
                       "**None of them** (`--name none`): new variants once",
                       "title starting `Pick:`",
                       "`After the answer: /masterskills:loc-planning <input NNN> (a heading or text: this question's NNN)`, which records the pick",
                       "No plan is written."):
            self.assertIn(phrase, answer)
        # A heading or text input has no inbox number: the question names its own, and keeps the key (017 #1).
        self.assertIn('--source "<input file; a PRD heading or the task text (one line, without double quotes, dollar signs, backticks or backslashes), then key <key>>"', answer)

    def test_the_director_waits_on_a_pick_question(self):
        self.assertIn("stopped on a `PRD:` or `Pick:` question wrote no plan", read("skills/loc-director/SKILL.md"))


class LadderTest(unittest.TestCase):
    def implement_step(self) -> str:
        text = read("skills/loc-orchestrate/references/run.md")
        return re.search(r"2\. \*\*Implement\*\*.*?\n3\. ", text, re.S).group(0)

    def test_orchestrate_climbs_the_ladder_before_code(self):
        step = self.implement_step()
        for rung in ("already in the project", "standard library", "platform",
                     "installed dependency", "one line"):
            self.assertIn(rung, step)
        for kept in ("validation", "error handling", "security", "accessibility"):
            self.assertIn(kept, step)

    def test_the_orchestrator_builds_and_climbs_the_ladder_itself(self):
        # The main session carried the plan's whole work (B-02): the orchestrator agent builds it.
        self.assertIn("exactly this milestone yourself", self.implement_step())

    def test_code_review_flags_code_that_already_exists(self):
        self.assertNotIn('Skill(skill: "code-review"', read("skills/loc-orchestrate/SKILL.md"))  # once per plan
        for rel in ("skills/loc-review/SKILL.md", "skills/loc-orchestrate/references/gates.md"):
            text = read(rel)
            calls = re.findall(r'Skill\(skill: "code-review", args: "[^"]*"\)', text)
            self.assertTrue(calls, rel)
            self.assertTrue(
                all("already provide" in call for call in calls if "Review only the changes" not in call),
                f"{rel}: every code-review call asks for code the project or platform already provides",
            )
            # A reviewer that ran the whole suite itself left its shell running after its report.
            for call in calls:
                self.assertIn("do not run the test suite or the proofs, they run elsewhere", call, rel)
                self.assertIn("at most one short test, in the foreground, waiting for its result", call, rel)
        self.assertIn("You run nothing, no tests and no proofs", read("opencode/agents/code-review.md"))  # it has no Bash


class GrillTest(unittest.TestCase):
    def test_brainstorm_has_a_grill_mode(self):
        text = read("skills/loc-brainstorm/SKILL.md")
        self.assertIn("## Grill mode", text)
        section = text.split("## Grill mode", 1)[1].split("\n## ", 1)[0]
        self.assertIn("grill me", section)
        self.assertIn("przepytaj mnie", section)
        self.assertIn("one question at a time", section)
        self.assertIn("recommend", section)
        self.assertIn("## Open", section)
        self.assertIn("grill me", front(text))


class DiagramMarksTest(unittest.TestCase):
    def test_every_element_is_read_or_marked(self):
        text = read("skills/loc-diagram/SKILL.md")
        self.assertIn("every box and every arrow", text)
        self.assertIn("inferred", text)
        self.assertIn("`?`", text)

    def test_the_file_is_english_the_answer_in_the_users_language(self):
        # Core rule 1: English in `loc/`; the walk-through was written there in the user's language.
        text = read("skills/loc-diagram/SKILL.md")
        self.assertIn("Under the diagram, in English", text)
        self.assertNotIn("Under the diagram, in the user's language", text)
        self.assertIn("those three in the user's language", text)


class TrackedInputsTest(unittest.TestCase):
    """A plan never gitignores a file its proofs, tests or manual checks need."""

    def test_planning_keeps_test_inputs_in_git(self):
        text = (ROOT / "skills" / "loc-planning" / "references" / "plan.md").read_text(encoding="utf-8")
        rule = [line for line in text.splitlines() if "`.gitignore`" in line and "proof" in line]
        self.assertTrue(rule, "no rule about test inputs in .gitignore")
        for part in ("test", "manual check", "in git", "made by the test"):
            self.assertIn(part, rule[0])


class LeanReviewTest(unittest.TestCase):
    """A reviewer runs once per round, and the final code review skips what the milestones reviewed."""

    def read(self, rel: str) -> str:
        return (ROOT / rel).read_text(encoding="utf-8")

    def test_reviewers_run_once_per_round(self):
        review = self.read("skills/loc-review/SKILL.md").split("## 2. Review, in parallel", 1)[1].split("\n## ", 1)[0]
        for text in (review,):
            self.assertIn("once per round", text)
            self.assertIn("never a relaunch", text)

    def test_an_empty_agent_answer_is_a_lost_report(self):
        gate = self.read("skills/loc-planning/references/plan.md").split("## 6. Gate", 1)[1].split("\n## ", 1)[0]
        review = self.read("skills/loc-review/SKILL.md").split("## 2. Review, in parallel", 1)[1].split("\n## ", 1)[0]
        for text in (gate, review):
            self.assertIn("lost agent report is asked for again (core rule 6a)", text)
        rule = read("rules/core.md").split("6a. ", 1)[1].split("\n7. ", 1)[0]
        for part in ("`Findings: <n>`", "`End of report.`", "empty answer", "no end line",
                     "fewer findings than announced", "`judge`", "never clean",
                     "same agent again, up to 3 times", "never a relaunch", "still lost fails the round"):
            self.assertIn(part, rule)

    def test_a_bare_review_asks_what_to_cover(self):
        review = self.read("skills/loc-review/SKILL.md")
        for part in ("**Standalone with no range, paths or requirements**", "`AskUserQuestion`",
                     "`Recent changes` (recommended)", "`Whole product`: `--from empty --exclude <test paths>`",
                     "`Whole test suite`: `--from empty --paths <test paths>`", "can it fail on wrong code",
                     "first says how many files `files` holds", "`**/tests/`",
                     "`Whole test suite` says the project has no tests and stops",
                     "else, when requirements were named, everything uncommitted from `HEAD`",
                     "over 150, ask with `AskUserQuestion`", "[--exclude <paths>]"):
            self.assertIn(part, review)

    def test_tests_are_reviewed_as_tests(self):
        # A review of a real project found tests comparing with literals copied from the source and
        # tests the test plan never ran: neither reviewer asked about the quality of a test.
        ask = ("in a test file, at any level, a test that cannot fail on wrong code: it compares with values copied "
               "from the source instead of taken from it, matches part of a value where the whole is meant, compares "
               "numbers as text, or re-implements a helper the code exports")
        self.assertIn(ask, self.read("skills/loc-orchestrate/references/gates.md"))
        self.assertIn(ask, self.read("skills/loc-review/SKILL.md"))
        duck = self.read("agents/rubber-duck.md")
        for part in ("- **Tests.**", "it fails on wrong code", "not a copy of it",
                     "every criterion's behaviour has one", "when `loc/TEST-PLAN.md` exists, a gate layer of its (a) (run by `loc-qa`) or the milestone's proof runs it",
                     "a test neither runs, Non-blocking"):
            self.assertIn(part, duck)
        self.assertIn("a test that cannot fail on the wrong result it guards", self.read("skills/loc-orchestrate/references/gates.md"))
        judge = self.read("agents/judge.md")
        self.assertIn("or cannot fail on wrong code (copied values, a partial match", judge)
        self.assertIn("a failing proof or test, a test that cannot fail,", judge)
        for path in ("skills/loc-orchestrate/references/tests.md", "skills/loc-qa/SKILL.md"):
            self.assertIn("never copied from the code", self.read(path))
        self.assertIn("never a part of a value where the whole is stated", self.read("agents/test-author.md"))
        self.assertIn("Report it at every level, as `high`.", self.read("opencode/agents/code-review.md"))

    def test_a_milestone_gets_a_quick_review_and_the_end_a_full_one(self):
        # Brainstorm 011: quick review per milestone (B-01, B-02), the end as before 2.30.0 (B-03).
        review = self.read("skills/loc-review/SKILL.md").split("## 2. Review, in parallel", 1)[1].split("\n## ", 1)[0]
        self.assertIn("Orchestrated, the whole plan's diff: the milestone gates fixed only Blocking findings and kept the Non-blocking ones in `pending`.", review)
        steps = self.read("skills/loc-orchestrate/references/run.md").split("## 2. Each milestone", 1)[1].split("\n## ", 1)[0]
        for part in ("**Quick code-review gate** (`M<n>/code-review`", "code-review `low`",
                     "only Blocking findings fixed, the judge only when there is one, no rubber-duck", "`pending`"):
            self.assertIn(part, steps)
        self.assertNotIn("reviewed once, at the end", steps)
        run = self.read("skills/loc-orchestrate/references/run.md")
        self.assertNotIn("review the whole plan once", run)
        self.assertIn('a state file without it (a run before 2.32) skips it', run)
        self.assertNotIn("one review of the whole plan", self.read("skills/loc-orchestrate/SKILL.md"))
        self.assertNotIn("reviewed with the plan, in the final review", self.read("skills/loc-orchestrate/references/search.md"))
        gates = self.read("skills/loc-orchestrate/references/gates.md")
        milestone = gates.split("## The milestone gate", 1)[1].split("\n## ", 1)[0]
        for part in ('args: "<changed files> low', "**never `ultra`**", "no rubber-duck", "Only a round with Blocking findings not `rejected` calls the `judge`",
                     '"is it really blocking?"', "a Blocking one the judge called `enough`",
                     '`"pending"`', "the final review's judge gets it",
                     "gate `M<n> code-review`", "**stuck**", "No changed files: record", "<category>: <finding>",
                     "A `challenges D-NN` follows", "leaves nothing the judge marked `fix`"):
            self.assertIn(part, milestone)

    def test_the_final_judge_weighs_blocking_and_non_blocking(self):
        gates = self.read("skills/loc-orchestrate/references/gates.md")
        for part in ("a wrong result", "data lost or distorted", "a crash or a hang", "a failing proof or test",
                     "a broken `## Invariants` entry", "Nothing else is blocking.",
                     "the `judge` gets the Blocking and Non-blocking findings not `rejected`",
                     "in round 1 also every milestone gate's `pending` finding", "## Rounds 2 and 3",
                     "**A challenged decision.**"):
            self.assertIn(part, gates)
        final = gates.split("## The judge", 1)[1]
        for gone in ("Only a round with Blocking findings", "is it really blocking"):
            self.assertNotIn(gone, final)
        for gone in ("Repeated non-blocking",
                     "Non-blocking findings never go to the judge"):
            self.assertNotIn(gone, gates)
        review = self.read("skills/loc-review/SKILL.md").split("## 4. Orchestrated mode", 1)[1].split("\n## ", 1)[0]
        for part in ("give the Blocking and Non-blocking findings to the `judge` agent",
                     "with the milestone gates' `pending` findings", "Rounds 2 and 3 review only the fixes' diff"):
            self.assertIn(part, review)
        self.assertIn("A milestone's quick review gives you only Blocking findings", self.read("agents/judge.md"))
        self.assertIn("This replaces steps 2 and 3 below", self.read("agents/judge.md"))
        self.assertIn("the fix, the proof and step 5 again", self.read("skills/loc-orchestrate/references/run.md"))
        agent = self.read("opencode/agents/code-review.md")  # low is the quickest level, as in Claude Code
        self.assertIn("- `low`: report only findings you are sure of", agent)

class AgentAnswerTest(unittest.TestCase):
    """An agent ends with its report alone, and says so when it found nothing."""

    def test_every_agent_ends_with_its_report(self):
        files = sorted((ROOT / "agents").glob("*.md")) + sorted((ROOT / "opencode" / "agents").glob("*.md"))
        self.assertTrue(files)
        for path in files:
            text = path.read_text(encoding="utf-8")
            for part in ("last message is this report alone", "no running commentary",
                         "never list what passed", "With nothing to report", "never end without it",
                         "Its last line is `End of report.`"):
                self.assertIn(part, text, path.name)

    def test_reviewers_announce_how_many_findings(self):
        for rel in ("agents/rubber-duck.md", "agents/judge.md", "agents/design-critic.md", "opencode/agents/code-review.md"):
            self.assertIn("Its first line is `Findings: <n>`, how many it lists.", read(rel), rel)

    def test_the_caller_never_restates_an_agents_rules(self):
        # A caller's own summary ("pick at most 10") contradicted the agent's definition.
        rule = read("rules/core.md").split("6b. ", 1)[1].split("\n7. ", 1)[0]
        for part in ("only what the skill says to give it", "each part labelled", "a file by its path, never copied", "never a role",
                     "a summary of its rules", "a limit or an output format of your own", "its definition has them"):
            self.assertIn(part, rule)

    def test_agent_budget_is_600(self):
        self.assertEqual(measure().LIMITS["agent"], 600)


class PlanGateLoopTest(unittest.TestCase):
    """A base plan was planned three times (stuck, plan, stuck…) and nothing ran: the proofs could not be written."""

    def test_a_failed_plan_from_a_stuck_plan_gate_merges_into_it(self):
        # Each failed replan made a new stuck file and left the plans before it open.
        gate = read("skills/loc-orchestrate/references/stuck.md").split("## Plan gate", 1)[1].split("\n## ", 1)[0]
        self.assertIn("makes no stuck file of its own", gate)
        self.assertIn("`**Status:** closed — replaced by <new plan>`", gate)
        self.assertIn("`**Status:** closed — merged into <stuck file>`", gate)
        self.assertIn("the stuck file stays open", gate)
        self.assertNotIn("**Ruling:**", gate)
        self.assertNotIn("stuck plan gate", read("agents/architect.md"))
        self.assertIn("except a stuck `## plan gate` (`stuck.md`)", read("skills/loc-planning/references/plan.md"))

    def test_a_plan_that_is_not_ready_goes_to_planning_without_the_architect(self):
        # A run asked the architect (Decide), which rewrote the proofs in place and used up the last gate round.
        self.assertIn("point to `/masterskills:loc-planning`; no architect, no edits to the plan.",
                      read("skills/loc-orchestrate/SKILL.md"))

    def test_proofs_are_single_commands(self):
        planning = read("skills/loc-planning/references/plan.md")
        self.assertIn("one command each (never chained: `;`, `&&`, `if ($?)`)", planning)
        self.assertNotIn("exactly one `**Proof:**` line", planning)
        self.assertIn("run each `Proof` line exactly as written, one at a time", read("skills/loc-orchestrate/references/run.md"))
        self.assertIn("One command per `**Proof:**` line", read("templates/loc/inbox/plan.md"))

    def test_documents_are_proved_by_their_sections(self):
        planning = read("skills/loc-planning/references/plan.md")
        self.assertIn("never a checking script it writes", planning)
        self.assertIn("A document goes into the milestone whose work it describes", planning)
        duck = read("agents/rubber-duck.md")
        self.assertIn("proofs that each document has its sections are enough", duck)
        self.assertIn("`${CLAUDE_PLUGIN_ROOT}` in a plan is filled in by whoever runs it, never a finding", duck)

    def test_a_dev_server_is_started_by_the_proof(self):
        self.assertIn("a dev server started by its `--serve`", read("skills/loc-planning/references/plan.md"))
        self.assertIn('`--serve "<its start command>"`', read("skills/loc-orchestrate/references/design.md"))


class SearchMilestoneTest(unittest.TestCase):
    """A search milestone improves a number toward a target; missing it is accepted, never stuck."""

    def test_skills_point_to_the_search_reference(self):
        reference = read("skills/loc-orchestrate/references/search.md")
        for part in ("**Kind:** search", "search_log.py --start", "search_log.py --add", "--metric-change",
                     "`searcher`", "`judge`", "Could go further", "`deferred`", "never stuck"):
            self.assertIn(part, reference)
        self.assertIn("references/search.md", read("skills/loc-orchestrate/references/run.md"))
        planning = read("skills/loc-planning/references/plan.md")
        self.assertIn("references/search.md", planning)
        self.assertIn("never a way out of a hard proof", planning)
        self.assertIn("whether a measurement is needed at all", planning)

    def test_measuring_stays_in_proportion(self):
        reference = read("skills/loc-orchestrate/references/search.md")
        for part in ("Is the number already known?", "**Baseline:**", "**Quick metric:**", "--confirm",
                     "nothing is measured before the first try", "Measuring grows with progress", "time spent measuring is never a reason",
                     "**Quick target:**", "--quick-target", "`git show <start>:<file>`", "never `git checkout`"):
            self.assertIn(part, reference)
        self.assertIn("measuring out of proportion", read("agents/rubber-duck.md"))
        self.assertIn("not one quick run at the start", read("agents/rubber-duck.md"))
        self.assertIn("**Kind:** search", read("templates/loc/inbox/plan.md"))

    def test_declined_screenshots_leave_only_the_tokens_check(self):
        # Without a browser, a proof with `--check` or `--out` exits 2 on every UI milestone.
        self.assertIn("(with `Screenshots: declined`, `--tokens` only;", read("skills/loc-planning/references/plan.md"))
        plan = read("templates/loc/TEST-PLAN.md")
        self.assertIn("(only this one with `Screenshots: declined`)", plan)
        self.assertIn("none with `Screenshots: declined`", plan)
        self.assertIn("None with `Screenshots: declined`.", read("skills/loc-orchestrate/references/design.md"))

    def test_kind_is_proof_or_search_never_traditional(self):
        for rel in ("skills/loc-orchestrate/references/search.md", "skills/loc-planning/references/plan.md",
                    "agents/searcher.md", "agents/rubber-duck.md"):
            self.assertNotIn("traditional", read(rel).lower(), rel)

    def test_agents_know_the_search(self):
        searcher = read("agents/searcher.md")
        self.assertIn("tools: Read, Grep, Glob, Edit, Write", front(searcher))
        self.assertIn("Never touch the metric", searcher)
        self.assertIn("never whether it reaches the target", read("agents/rubber-duck.md"))
        self.assertIn("metric, cases, hold-out or guard", read("agents/judge.md"))


class ProjectFrameTest(unittest.TestCase):
    """No goal, no work: the skills that start work check the frame and ask in the main session."""

    def test_skills_check_the_frame_before_their_work(self):
        for skill in ("loc-planning", "loc-orchestrate", "loc-director"):
            with self.subTest(skill=skill):
                text = read(f"skills/{skill}/SKILL.md")
                self.assertIn("scripts/frame.py", text)
                self.assertIn("skills/loc-init/references/frame.md", text)

    def test_frame_reference_asks_three_ways(self):
        text = read("skills/loc-init/references/frame.md")
        for part in ("AskUserQuestion", "**Repair now**", "**Correct in my words**", "**No, stop**", "Test command",
                     "next_number.py --type brainstorm", "**Invariants**", "**Limits**", "**User language**",
                     "`- none`", 'args: "for <skill>"', "Migrate loc/ from format"):
            self.assertIn(part, text)

    def test_repair_question_comes_before_anything_else(self):
        # One blocking question before any work; "no" stops with nothing changed (brainstorm 022 B-15).
        frame = read("skills/loc-init/references/frame.md")
        self.assertIn("before anything else the skill does", frame)
        self.assertIn("Write nothing, start no agent and no course", frame)
        planning = read("skills/loc-planning/SKILL.md")
        self.assertIn("The answer \"no\" stops: no note, no planner.", planning)
        orchestrate = read("skills/loc-orchestrate/SKILL.md")
        start = orchestrate.index("## 1. Start")
        self.assertLess(orchestrate.index("scripts/frame.py", start), orchestrate.index("1. `$ARGUMENTS`", start))
        self.assertIn("The answer \"no\" stops: no state file, no agent.", orchestrate)
        director = read("skills/loc-director/SKILL.md")
        self.assertIn("the frame first (§1 step 1); then with an open course", director)
        self.assertLess(director.index("scripts/frame.py"), director.index("Show a table"))
        self.assertIn('"no" stops, no course', director)

    def test_loc_init_takes_a_description_in_one_pass(self):
        init = read("skills/loc-init/SKILL.md")
        self.assertIn("any other text → a **description**", init)
        self.assertIn('"From a description"', init)
        self.assertIn("After their first answer, draft the frame", init)
        self.assertIn("nothing they wrote may be lost", read("skills/loc-init/references/frame.md"))
        brainstorm = read("skills/loc-brainstorm/SKILL.md")
        self.assertIn("skills/loc-init/references/frame.md", brainstorm)
        self.assertNotIn("Fill the project from", brainstorm)

    def test_rule_nine_asks_for_an_empty_frame(self):
        self.assertIn("an empty one is filled by asking", read("rules/core.md"))


class StuckLadderTest(unittest.TestCase):
    """poe: 28 architect calls, no question to the user after day one, stuck 017 -> plan 024 -> stuck 021."""

    def test_one_replan_per_stuck_file_then_only_ask(self):
        triage = read("agents/architect.md").split("## Triage", 1)[1].split("## Report", 1)[0]
        self.assertIn("A plan made from a stuck file that got stuck again: only **ask**", triage)
        stuck = read("skills/loc-orchestrate/references/stuck.md")
        self.assertIn("A plan whose `**Source:**` is a stuck file gets only **ask**", stuck)
        self.assertIn("after Triage (now only **ask**) the new plan", stuck)
        self.assertIn("a `stuck` also gets `**Replanned:** <plan NNN>`", read("skills/loc-planning/references/plan.md"))

    def test_architect_escalates_by_a_checkable_list(self):
        competence = read("agents/architect.md").split("## Competence", 1)[1].split("## Decide", 1)[0]
        for point in ("changes what the user sees or reads", "changes what counts as correct data",
                      "closes or drops work", "is empty", "When unsure, escalate", "name the point"):
            self.assertIn(point, competence)
        self.assertEqual(len(re.findall(r"(?m)^\d\. ", competence)), 5)

    def test_questions_of_a_plan_come_together(self):
        self.assertIn("a plan keeps one, a `###` per matter, asked together at its end", read("rules/core.md"))
        self.assertIn("asks them all in one round when the plan ends", read("skills/loc-orchestrate/references/stuck.md"))
        self.assertIn("every matter in one `AskUserQuestion` round", read("skills/loc-orchestrate/SKILL.md"))
        self.assertIn("`Plan <NNN>: questions`", read("templates/loc/inbox/question.md"))


if __name__ == "__main__":
    unittest.main()
