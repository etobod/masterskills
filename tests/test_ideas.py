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


class FrameDraftFlowTest(unittest.TestCase):
    """033 B-56..B-62: both files change in copies, on what the user accepted, once the plan passed."""

    def test_the_agents_weigh_by_the_copies(self):
        # Agents rejected work for a goal still waiting in an unanswered PRD question while planning went on.
        plan = read("skills/loc-planning/references/plan.md")
        step = plan.split("5. **What the team will read.**", 1)[1].split("\n6. ", 1)[0]
        for part in ("`loc/state/draft-<key>/PRD.draft.md` and `CLAUDE.draft.md`", "not by the project's own files",
                     "no plan until it is answered"):
            self.assertIn(part, step)
        self.assertLess(plan.index("5. **What the team will read.**"), plan.index("## 5. Write the plan"))
        self.assertLess(plan.index("## 6. Gate"), plan.index("only after a passed gate: `references/prd.md` §4"))

    def test_the_user_is_asked_only_about_what_they_never_accepted(self):  # AC-57
        ask = read("skills/loc-planning/references/prd.md").split("## 3. A question to the user", 1)[1].split("\n## ", 1)[0]
        # The behaviour itself: scenarios/11-what-the-user-accepted.md.
        for part in ("at most three plain sentences", "then the question itself", "Never the wording of an entry",
                     "After the answer: planning <key>"):
            self.assertIn(part, ask)
        basis = read("skills/loc-planning/references/prd.md").split("## 2.", 1)[1].split("\n## ", 1)[0]
        self.assertIn("`Priorities` or `Decisions`", basis)

    def test_every_run_has_an_input_the_user_accepted(self):  # AC-59, AC-62
        text = read("skills/loc-planning/SKILL.md").split("## 1. Input", 1)[1].split("\n## 2.", 1)[0]
        inputs, hidden = text.split("### The hidden brainstorm", 1)
        for kind in ("`review`", "`deferred`", "`stuck`", "`question`", "`user` file"):
            self.assertIn(kind, inputs)
        self.assertIn("When it is about the open brainstorm, or an approved one not planned yet, that file is the input", inputs)
        for part in ("--type brainstorm --hidden", "(assumption)", "## Acceptance criteria"):
            self.assertIn(part, hidden)
        self.assertIn("One with a `**Hidden:**` line", read("skills/loc-brainstorm/SKILL.md"))

    def test_a_question_keeps_the_run_of_its_input(self):
        # A run from an answered question must find the note and divergent log of the first run (017 #1),
        # and the director must not ask again: it looped, one question per pass.
        skill = read("skills/loc-planning/SKILL.md")
        self.assertIn("An answered `PRD:` or `Pick:` question whose `**Source:**` names another inbox file is planned from that file.", skill)
        self.assertIn("3. **An open `PRD:` or `Pick:` question about this input** (its `**Source:**`): go to §4 with it.", skill)
        self.assertIn('--source "<input file>"', read("skills/loc-planning/references/prd.md"))
        self.assertIn("Never a second item for one answer.", read("skills/loc-director/SKILL.md"))


class DivergentCriticTest(unittest.TestCase):
    """plan 86, B-03: the critic judges divergent variants; it never picks."""

    def test_the_critic_has_a_divergent_mode(self):
        text = read("agents/design-critic.md")
        section = re.search(r"## Divergent\n(.*?)\n## ", text, re.S).group(1)
        for phrase in ("fit another project", "make it first", "names a fact from the Facts",
                       "known opposite", "`loc/moves.md`", "working parts are whole", "never pick"):
            self.assertIn(phrase, section)
        self.assertIn("`<name>: pass` or `<name>: fail`", text)
        self.assertIn("(full or divergent)", text)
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
        self.assertIn("an undecided name, text, look or concept is left to step 6", text.split("5. **What the team will read", 1)[1].split("\n", 1)[0])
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
        for phrase in ("**A variant**: the plan builds it", "goes into the drafts (`prd.md`)",
                       "**None of them** (`--name none`): new variants once",
                       "title starting `Pick:`",
                       "`After the answer: planning <key>`, which records the pick",
                       "No plan is written."):
            self.assertIn(phrase, answer)
        self.assertIn('--source "<input file>"', answer)

    def test_the_director_waits_on_a_pick_question(self):
        director = read("skills/loc-director/SKILL.md")
        for part in ("The skill reports `Status: waiting: …`: skip step 3", "a paused plan or planning (`resume` names it) goes on"):
            self.assertIn(part, director)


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
        for rel in ("skills/loc-review/references/review.md", "skills/loc-orchestrate/references/qa.md",
                    "skills/loc-qa/references/findings.md"):
            text = read(rel)
            calls = re.findall(r'Skill\(skill: "code-review", args: "[^"]*"\)', text)
            self.assertTrue(calls, rel)
            self.assertTrue(
                all("already provide" in call for call in calls if "Review only the changes" not in call),
                f"{rel}: every code-review call asks for code the project or platform already provides",
            )
            # A reviewer that ran the whole suite itself left its shell running after its report.
            for call in calls:
                self.assertIn("do not run the test suite, it runs elsewhere", call, rel)
        self.assertIn("You run nothing, no tests", read("opencode/agents/code-review.md"))  # it has no Bash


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
    """024 B-50, B-52: a simple picture for the user, drawn by an agent, only on request."""

    def test_every_element_is_read_or_marked(self):
        text = read("agents/diagrammer.md")
        self.assertIn("every box and every arrow", text)
        self.assertIn("inferred", text)
        self.assertIn("`?`", text)

    def test_boxes_are_plain_words_and_file_lines_stay_in_the_file(self):
        draw = read("agents/diagrammer.md")
        self.assertIn("no function names, no `file:line`, no code", draw)
        self.assertIn("**For the model**: per box its `file:line`", draw)
        self.assertIn('Nothing from "For the model"', draw)
        self.assertIn("the points as a list without `file:line`", draw)

    def test_a_diagram_is_kept_only_by_the_helper(self):
        command = 'sh "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" scripts/diagram_keep.py --project . --slug <slug> --topic "<topic>"'
        agent, skill = read("agents/diagrammer.md"), read("skills/loc-diagram/SKILL.md")
        self.assertIn(command, agent)
        self.assertNotIn("move it out", agent)
        self.assertIn("Write only in `loc/diagrams/`;", agent)
        self.assertIn("one box", agent)
        self.assertIn("scripts/diagram_keep.py", skill)

    def test_the_skill_starts_an_agent_only_on_request(self):
        skill = read("skills/loc-diagram/SKILL.md")
        self.assertIn('Agent(subagent_type: "masterskills:diagrammer"', skill)
        self.assertIn("Only on the user's own request", skill)
        self.assertNotIn("end of a plan", skill)
        self.assertTrue((ROOT / "agents" / "diagrammer.md").is_file())
        for rel in ("skills/loc-orchestrate/references/run.md", "skills/loc-qa/SKILL.md", "hooks/session_start.py",
                    "skills/loc-planning/SKILL.md", "skills/loc-director/SKILL.md", "rules/core.md"):
            self.assertNotIn("loc-diagram", read(rel), rel)
        self.assertFalse((ROOT / "scripts" / "diagram_needed.py").exists())


class ChangeOutsidePlanTest(unittest.TestCase):
    def test_a_change_outside_a_plan_runs_the_tests_and_commits_only_on_request(self):
        # 024 B-62, 029 #3: no plan, so no QA step; the project's tests still run before the journal entry.
        rule = next(line for line in read("rules/core.md").splitlines() if line.startswith("7a."))
        self.assertIn("run only the tests it can break (`Commands` of `CLAUDE.md`), never the whole set", rule)
        self.assertIn("commit only when the user asks", rule)
        self.assertIn("`loc-journal` adds an entry", rule)


class TrackedInputsTest(unittest.TestCase):
    """A plan never gitignores a file its proofs, tests or manual checks need."""

    def test_planning_keeps_test_inputs_in_git(self):
        text = (ROOT / "skills" / "loc-planning" / "references" / "plan.md").read_text(encoding="utf-8")
        rule = [line for line in text.splitlines() if "`.gitignore`" in line]
        self.assertTrue(rule, "no rule about test inputs in .gitignore")
        for part in ("test", "manual check", "in git", "made by the test"):
            self.assertIn(part, rule[0])


class LeanReviewTest(unittest.TestCase):
    """A reviewer runs once per round, and the final code review skips what the milestones reviewed."""

    def read(self, rel: str) -> str:
        return (ROOT / rel).read_text(encoding="utf-8")

    def test_reviewers_run_once_per_round(self):
        review = self.read("skills/loc-review/references/review.md").split("## 2. Review, in parallel", 1)[1].split("\n## ", 1)[0]
        for text in (review,):
            self.assertIn("once per round", text)
            self.assertIn("never a relaunch", text)

    def test_an_empty_agent_answer_is_a_lost_report(self):
        gate = self.read("skills/loc-planning/references/plan.md").split("## 6. Gate", 1)[1].split("\n## ", 1)[0]
        review = self.read("skills/loc-review/references/review.md").split("## 2. Review, in parallel", 1)[1].split("\n## ", 1)[0]
        for text in (gate, review):
            self.assertIn("lost agent report is asked for again (core rule 6a)", text)
        rule = read("rules/core.md").split("6a. ", 1)[1].split("\n7. ", 1)[0]
        for part in ("`Findings: <n>`", "`End of report.`", "empty answer", "no end line",
                     "fewer findings than announced", "`judge`", "never clean",
                     "same agent again", "never a replacement", "before each of 4–6 the `architect`", "fails the round"):
            self.assertIn(part, rule)

    def test_a_bare_review_asks_what_to_cover(self):
        review = self.read("skills/loc-review/SKILL.md")
        for part in ("**No range, paths or requirements**", "`AskUserQuestion`",
                     "To review everything (recommended), tick all four", "one `review` file", "`Whole product`: `\"from\": \"empty\", \"exclude\": [<test paths>]`",
                     "`Whole test suite`: `\"from\": \"empty\", \"paths\": [<test paths>]`", "can it fail on wrong code",
                     "Say how many files and batches each scope has", "name the `unmatched` paths", "`**/tests/`",
                     "`Whole test suite` says the project has no tests and is left out",
                     "else, when requirements were named, everything uncommitted from `HEAD`",
                     "over 150 files into batches itself: never ask the user to narrow it",
                     "the named paths, whole (`\"from\": \"empty\", \"paths\"`)"):
            self.assertIn(part, review)

    def test_a_review_goes_on_from_its_run(self):  # 035 B-10
        skill = self.read("skills/loc-review/SKILL.md")
        for part in ("argument-hint: \"[<NNN> | plan <NNN>", "review_run.py resume --review <NNN>",
                     "scope and level are the saved ones, ask nothing", "review_run.py start --scopes loc/tmp/review-scopes.json",
                     "An empty scope (only `loc/` changed) does not stop the others",
                     "`Status: stopped: empty scope`; no agent, no file", 'prompt: "Run: <run>', "One agent for the whole review"):
            self.assertIn(part, skill)
        steps = self.read("skills/loc-review/references/review.md")
        for part in ("one batch at a time", "never repeated", "with `done` before the next part starts",
                     "once for the whole review, after the last batch", "review_run.py finish --run <run>",
                     "never create one by hand or per batch", "a resumed one moves to `loc/inbox/done/`"):
            self.assertIn(part, steps)
        merge = steps.split("## 6. Merge", 1)[1].split("\n## ", 1)[0]
        for part in ("duplicates merged (`merge`) before the judge", "both go to the judge", "None is dropped",
                     "in one call", "`pre_user.py`"):
            self.assertIn(part, merge)
        agent = self.read("agents/reviewer.md")
        self.assertIn("none is dropped, the `judge` gets every one", agent)
        self.assertNotIn("is dropped,", agent.replace("none is dropped,", ""))

    def test_the_readme_and_the_template_tell_of_batches_and_resume(self):  # 035 B-10
        row = next(l for l in self.read("README.md").splitlines() if l.startswith("| `loc-review` |"))
        for part in ("over 150 files", "one after another", "one merged review", "`loc-review <NNN>`", "only what is missing"):
            self.assertIn(part, row)
        agent = next(l for l in self.read("README.md").splitlines() if "| **Reviewer** |" in l)
        self.assertIn("saves each part", agent)
        template = self.read("templates/loc/inbox/review.md")
        for part in ("done — no findings, or incomplete", "original scope and level", "## Missing coverage",
                     "`loc-review <this number>`, only the missing part"):
            self.assertIn(part, template)

    def test_tests_are_reviewed_as_tests(self):
        # A review of a real project found tests comparing with literals copied from the source and
        # tests the test plan never ran: neither reviewer asked about the quality of a test.
        ask = ("a test that cannot fail on wrong code: it compares with values copied "
               "from the source instead of taken from it, matches part of a value where the whole is meant, compares "
               "numbers as text, or re-implements a helper the code exports")
        self.assertIn(ask, self.read("skills/loc-review/references/review.md"))
        duck = self.read("agents/rubber-duck.md")
        for part in ("- **Tests.**", "it fails on wrong code", "not a copy of it",
                     "every criterion's behaviour has one", "when `loc/TEST-PLAN.md` exists, a gate layer of its (a) (run by `loc-qa`) runs it",
                     "a test neither runs, Non-blocking"):
            self.assertIn(part, duck)
        self.assertIn("a test that cannot fail on the wrong result it guards", self.read("skills/loc-orchestrate/references/gates.md"))
        judge = self.read("agents/judge.md")
        self.assertIn("or cannot fail on wrong code (copied values, a partial match", judge)
        self.assertIn("never copied from the code", self.read("skills/loc-qa/SKILL.md"))
        self.assertIn("Report it at every level, as `high`.", self.read("opencode/agents/code-review.md"))

    def test_no_review_per_milestone_one_at_the_end(self):
        # Brainstorm 022: the quick milestone review (011 B-01) and the final review gave way to one QA step (B-02).
        steps = self.read("skills/loc-orchestrate/references/run.md").split("## 2. Each milestone", 1)[1].split("\n## ", 1)[0]
        self.assertNotIn("code-review", steps)
        self.assertNotIn("## The milestone gate", self.read("skills/loc-orchestrate/references/gates.md"))
        review = self.read("skills/loc-review/SKILL.md")
        self.assertNotIn("Orchestrated", review)
        self.assertIn("A plan run reviews itself in its QA step", review)
        qa = self.read("skills/loc-orchestrate/references/qa.md")
        for part in ("`rubber-duck`", "code-review", "`design-critic`", "`judge`", "**never `ultra`**"):
            self.assertIn(part, qa)

    def test_the_final_judge_weighs_blocking_and_non_blocking(self):
        gates = self.read("skills/loc-orchestrate/references/gates.md")
        for part in ("a wrong result", "data lost or distorted", "a crash or a hang", "a failing test",
                     "a broken `## Invariants` entry", "Nothing else is blocking.",
                     "the `judge` gets every finding, Suggestions, Unrealistic and `rejected` ones included",
                     "the rubber-duck's and code-review's alike",
                     "**A challenged decision.**"):
            self.assertIn(part, gates)
        final = gates.split("## The judge", 1)[1]
        for gone in ("Only a round with Blocking findings", "is it really blocking"):
            self.assertNotIn(gone, final)
        for gone in ("Repeated non-blocking",
                     "Non-blocking findings never go to the judge"):
            self.assertNotIn(gone, gates)
        self.assertIn("`judge`", self.read("skills/loc-orchestrate/references/qa.md"))
        self.assertNotIn("quick review", self.read("agents/judge.md"))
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
        # The golden rule (024 B-54, B-57): after round 6 what is left goes to leftover.py, never a new stuck file.
        stuck = read("skills/loc-orchestrate/references/stuck.md")
        gate = stuck.split("## The plan gate", 1)[1].split("\n## ", 1)[0]
        self.assertIn("`leftover.py --plan <the plan> --part errors`", gate)
        self.assertIn("`open — gate failed`", gate)
        self.assertIn("never built", gate)
        self.assertIn("`**Status:** closed — replaced by <new plan>`", stuck)
        self.assertNotIn("**Ruling:**", gate)
        self.assertNotIn("stuck plan gate", read("agents/architect.md"))
        plan_gate = read("skills/loc-planning/references/plan.md").split("## 6. Gate", 1)[1].split("\n## ", 1)[0]
        for part in ("the golden rule", "Rounds 1–3 alone", "before each of rounds 4–6 the `architect`", "round 6 failed",
                     "scripts/leftover.py --plan <plan> --part errors", "`open — gate failed`", "never built"):
            self.assertIn(part, plan_gate)
        self.assertNotIn("third round", plan_gate)

    def test_a_plan_that_is_not_ready_goes_to_planning_without_the_architect(self):
        # A run asked the architect (Decide), which rewrote the proofs in place and used up the last gate round.
        self.assertIn("point to `/masterskills:loc-planning`; no architect, no edits to the plan.",
                      read("skills/loc-orchestrate/SKILL.md"))

    def test_a_milestone_holds_no_proof(self):
        # Issue #61: one check, at the plan's end; the template and the critic carry no proof.
        self.assertNotIn("**Proof:**", read("templates/loc/inbox/plan.md"))
        self.assertIn("A milestone holds no check", read("templates/loc/inbox/plan.md"))
        planning = read("skills/loc-planning/references/plan.md")
        self.assertIn("A document goes into the milestone whose work it describes", planning)
        duck = read("agents/rubber-duck.md")
        self.assertIn("A plan's milestones hold no check", duck)
        self.assertIn("`${CLAUDE_PLUGIN_ROOT}` in a plan is filled in by whoever runs it, never a finding", duck)

    def test_a_dev_server_is_started_by_the_check(self):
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
        self.assertIn("never a way out of hard work", planning)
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
        self.assertIn("(with `Screenshots: declined`, only the second)", read("skills/loc-orchestrate/references/design.md"))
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

    def test_frame_reference_names_its_steps(self):
        text = read("skills/loc-init/references/frame.md")
        for part in ("One blocking `AskUserQuestion` from those files", "next_number.py --type question", "next_number.py --type brainstorm", 'args: "for <skill>"', "Translate: <the migration's `translate` list, or none>"):
            self.assertIn(part, text)
        draft = read("skills/loc-init/references/draft.md")
        for part in ("**Test command**", "**Invariants**", "**Limits**", "**User language**", "`- none`"):
            self.assertIn(part, draft)

    def test_a_new_project_starts_no_framer(self):  # 033 B-67, AC-67
        frame = read("skills/loc-init/references/frame.md")
        self.assertIn("**An existing project** (it has `loc/PRD.md`): the `framer`", frame)
        self.assertIn("**A new project** (no `loc/PRD.md`, `stage: brainstorm`), whatever code it holds: "
                      "start no `framer`", frame)
        skill = read("skills/loc-init/SKILL.md")
        new = skill[skill.index("## A new project"):skill.index("## From a brainstorm")]
        self.assertIn('`references/draft.md`, "The missing parts"; no `framer` agent', new)
        self.assertEqual(new.count("frame.md"), new.count("`references/frame.md` §4 steps 1–3"))  # only how to ask

    def test_the_judge_accepts_the_drafts_not_the_user(self):  # 033 B-71, B-72
        frame = read("skills/loc-init/references/frame.md")
        self.assertIn("**Start without asking**", frame)
        self.assertNotIn("Repair now", frame)
        order = [frame.index(part) for part in ("## 2. Draft and translate", "The `architect` agent, `Mode: entries`",
                                                "The `judge` agent, `Mode: entries`", "## 4. Ask only", "`Accepted: loc/tmp")]
        self.assertEqual(order, sorted(order))
        self.assertIn("without asking", read("skills/loc-init/SKILL.md"))
        self.assertIn("`…-drafts.md`", read("agents/judge.md"))
        draft = read("skills/loc-init/references/draft.md")
        self.assertLess(draft.index("## Translate first"), draft.index("## The missing parts"))
        self.assertIn("P7-04", draft)
        self.assertIn("(a clean review): §5, step 1, all the same", frame)  # else P8-01 is never met
        self.assertIn("checks the drafts once more", frame)
        self.assertIn("in an existing project, `references/frame.md` from §2", read("skills/loc-init/SKILL.md"))
        self.assertNotIn("ask at once", read("skills/loc-brainstorm/SKILL.md"))
        self.assertIn("unless the user's answer is its basis", read("agents/judge.md"))
        self.assertIn("any other section stays empty", draft)
        self.assertNotIn("Translate", draft[draft.index("## Once accepted"):])

    def test_the_repair_comes_before_anything_else(self):
        # The frame before any work; still broken after the repair, the work stops.
        frame = read("skills/loc-init/references/frame.md")
        self.assertIn("before anything else the skill does", frame)
        planning = read("skills/loc-planning/SKILL.md")
        self.assertIn("Still not `ok`: stop, no planner.", planning)
        orchestrate = read("skills/loc-orchestrate/SKILL.md")
        start = orchestrate.index("## 1. Start")
        self.assertLess(orchestrate.index("scripts/frame.py", start), orchestrate.index("1. `$ARGUMENTS`", start))
        self.assertIn("Still not `ok`: stop, no state file, no agent.", orchestrate)
        director = read("skills/loc-director/SKILL.md")
        self.assertIn("the frame first (§2 step 1), then §1 and a named open brainstorm (§2 step 2); then with an open course", director)
        self.assertLess(director.index("scripts/frame.py"), director.index("Show a table"))
        self.assertIn("still not `ok`: no course", director)

    def test_loc_init_takes_a_description_in_one_pass(self):
        init = read("skills/loc-init/SKILL.md")
        self.assertIn("any other text → a **description**", init)
        self.assertIn('"From a description"', init)
        self.assertIn("## A new project", init)  # 024 B-11: a new project is described in its brainstorm first
        self.assertIn("never invent one", init)
        # 036 B-01, B-05: a task typed with it is written down, not done, and named at the end.
        given = init[init.index("any other text"):init.index("`stage: brainstorm`")]
        self.assertIn("also when it reads as a task", given)
        self.assertIn("do no part of it", given)
        self.assertIn("the task given with `loc-init`", read("skills/loc-init/references/brainstorm.md"))
        self.assertIn("nothing they wrote may be lost", read("skills/loc-init/references/frame.md"))
        brainstorm = read("skills/loc-brainstorm/SKILL.md")
        self.assertIn("skills/loc-init/references/frame.md", brainstorm)
        self.assertNotIn("Fill the project from", brainstorm)

    def test_an_open_question_is_plain_text(self):
        # 036 B-02, B-03: a choice such as "in my own words" returns no answer.
        brainstorm = read("skills/loc-brainstorm/SKILL.md")
        new = next(line for line in brainstorm.splitlines() if line.startswith("**A new project**"))
        for part in ("every empty one", "one plain chat message", "numbered", "end the turn"):
            self.assertIn(part, new)
        self.assertIn("in the user's own words is plain chat text, never `AskUserQuestion`", brainstorm)

    def test_rule_nine_fills_an_empty_frame(self):
        self.assertIn("an empty one is filled by `loc-init`", read("rules/core.md"))


class UsersSectionTest(unittest.TestCase):
    """024 B-20 to B-25: a brainstorm and a plan open with the human's scratchpad, which no model fills unasked."""

    def test_the_brainstorm_and_the_planner_leave_it_to_the_user(self):
        template = read("templates/loc/inbox/brainstorm.md")
        self.assertLess(template.index("## User's section"), template.index("## Topic"))
        self.assertIn("A model writes here only when the user names this section", template)
        brainstorm = read("skills/loc-brainstorm/SKILL.md")
        self.assertIn("Write there only when the user names it", brainstorm)
        self.assertIn("\"add this to the brainstorm\" goes to your part", brainstorm)
        self.assertIn("Leave `## User's section` empty", read("skills/loc-planning/references/plan.md"))


class PlaygroundTest(unittest.TestCase):
    """024 B-26, B-27, B-29: a brainstorm takes everything and is cleared once, when the user says to go with it."""

    def test_a_brainstorm_asks_for_no_look_and_no_choice(self):
        brainstorm = read("skills/loc-brainstorm/SKILL.md")
        self.assertNotIn("visual direction", brainstorm)
        self.assertIn("contradictions and fantasies too", brainstorm)
        self.assertIn("you ask for no choice between them now", brainstorm)

    def test_go_with_it_clears_the_brainstorm_in_one_round(self):
        approval = read("skills/loc-brainstorm/SKILL.md").split("## Approval", 1)[1]
        self.assertIn("in one `AskUserQuestion` round", approval)
        # 035 AC-07: two outcomes for every matter, the same on both ways to approve
        planning = read("skills/loc-planning/SKILL.md").split("## 2. Before the planner", 1)[1].split("## 3.", 1)[0]
        for text in (approval, planning):
            self.assertIn("a decision `B-NN`", text)
            self.assertIn("moves unchanged to `## Not planned`, marked `(not planned)`", text)
            self.assertIn("An old `(put off)`", text)
            self.assertLess(text.index("(not planned)"), text.index("approved <date>"))

    def test_no_text_says_approval_lets_a_new_brainstorm_start(self):
        for path in ("README.md", "rules/core.md", "skills/loc-brainstorm/SKILL.md", "scripts/next_number.py", "hooks/session_start.py"):
            with self.subTest(path=path):
                self.assertNotRegex(read(path), r"new (one|brainstorm) only after (you|the user)|gets a new brainstorm")
        self.assertIn("until everything in it is planned", read("README.md"))
        self.assertIn("until everything in it is planned", read("rules/core.md"))
        self.assertIn("not planned", read("README.md"))

    def test_not_planned_is_history(self):
        template = read("templates/loc/inbox/brainstorm.md")
        self.assertLess(template.index("## Open"), template.index("## Not planned"))
        self.assertLess(template.index("## Not planned"), template.index("## Resolution"))
        self.assertIn("never planned, asked or analysed again", template)
        self.assertIn("`## Not planned`", read("skills/loc-planning/references/plan.md"))

    def test_an_approved_brainstorm_stays_the_active_one(self):
        find = read("skills/loc-brainstorm/SKILL.md").split("## 1. Find", 1)[1].split("\n## ", 1)[0]
        for part in ("open or approved", "until everything in it is planned", '--separate "<their words>"', "never offer it"):
            self.assertIn(part, find)
        self.assertNotIn("No second one before the user approves it", find)


class ReviewJudgeTest(unittest.TestCase):
    """024 B-48: a standalone review is judged before its file is written; planning takes those verdicts."""

    def test_the_review_file_carries_the_judges_verdicts(self):
        review = read("skills/loc-review/references/review.md")
        merge = review.split("## 6. Merge", 1)[1].split("## 7.", 1)[0]
        self.assertIn("Then the `judge` agent, at once", merge)
        self.assertIn("`Judge: fix — <reason>` or `Judge: enough — <reason> [<PRD point>]`", merge)
        self.assertIn("with no second `judge`", review)
        self.assertNotIn("Recent changes", review)

    def test_planning_takes_the_verdicts_of_a_judged_review(self):
        plan = read("skills/loc-planning/references/plan.md")
        self.assertIn("A finding of a `review` that ends with `Judge:` brings its verdict: take it, no second judge.", plan)


class OneQuestionRoundTest(unittest.TestCase):
    """024 B-30: calling loc-planning accepts a brainstorm; only what it leaves open is asked, once."""

    def test_only_open_points_are_asked_in_one_call(self):
        before = read("skills/loc-planning/SKILL.md").split("## 2. Before the planner", 1)[1].split("## 3.", 1)[0]
        self.assertIn("calling this skill on it accepts its decisions", before)
        self.assertIn("Only what it leaves open or contradicts is asked, all in one `AskUserQuestion` call", before)


class StuckLadderTest(unittest.TestCase):
    """poe: 28 architect calls, no question to the user after day one, stuck 017 -> plan 024 -> stuck 021."""

    def test_one_replan_per_stuck_file_then_only_ask(self):
        triage = read("agents/architect.md").split("## Triage", 1)[1].split("## Report", 1)[0]
        self.assertIn("After round 6 nobody asks you again", triage)
        for gone in ("**retry**", "**search**", "**let go**"):
            self.assertNotIn(gone, triage)
        stuck = read("skills/loc-orchestrate/references/stuck.md")
        self.assertIn("A plan made from a stuck file that fails again leaves a `U` file, never a second stuck file", stuck)
        self.assertIn("a `stuck` also gets `**Replanned:** <plan NNN>`", read("skills/loc-planning/references/plan.md"))

    def test_architect_escalates_by_a_checkable_list(self):
        competence = read("agents/architect.md").split("## Competence", 1)[1].split("## Decide", 1)[0]
        for point in ("changes what the user sees or reads", "changes what counts as correct data",
                      "closes or drops work", "is empty", "When unsure, escalate", "name the point"):
            self.assertIn(point, competence)
        self.assertEqual(len(re.findall(r"(?m)^\d\. ", competence)), 5)

    def test_each_question_has_its_file_and_they_are_asked_together(self):
        self.assertIn("one per question, never two in one", read("rules/core.md"))
        self.assertIn("--type question", read("skills/loc-orchestrate/references/qa.md"))
        self.assertIn("--type question", read("skills/loc-qa/SKILL.md"))
        self.assertIn("ask them all in one `AskUserQuestion` round", read("skills/loc-orchestrate/SKILL.md"))
        self.assertNotIn("<NNN>: questions", read("templates/loc/inbox/question.md"))


if __name__ == "__main__":
    unittest.main()
