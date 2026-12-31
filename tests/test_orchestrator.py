"""The orchestrator agent runs a plan; the main session only starts it and asks its questions (B-02, B-23).

poe: the main session used 61% of the tokens, about 135k of context per call and 179 compactions.
"""

import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_scripts import ROOT, scratch_dir  # noqa: E402


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def tools(text: str) -> set:
    line = re.search(r"^tools:(.*)$", text, re.MULTILINE)
    return {tool.strip() for tool in line.group(1).split(",")} if line else set()


class OrchestratorAgentTest(unittest.TestCase):
    def test_the_agent_reads_the_procedure_and_never_asks(self):
        agent = read("agents/orchestrator.md")
        self.assertIn("Agent", tools(agent))
        self.assertIn("TaskStop", tools(agent))  # rule 7 stops background commands
        self.assertIn("SendMessage", tools(agent))  # rule 8: a lost report is asked for again from the same agent
        self.assertIn("Skill", tools(agent))
        for part in ("**Plan**", "**State**", "**Procedure**: `run.md`. Read it first",
                     "You implement every milestone yourself", "**Never ask the user.**",
                     "`questions` in the state file", "`Status: waiting: questions`", "End of report.",
                     "Write it out in every command", "`rules/core.md`", "**No forgotten shells.**",
                     "follow **Long commands** in `run.md`", "only with a deadline", "stopped (`TaskStop`)"):
            self.assertIn(part, agent)
        self.assertNotIn("test-author", agent)  # no tests before the code since loc/ format 6 (022 B-04)
        for worker in ("designer", "design-critic", "searcher", "researcher", "rubber-duck", "judge", "architect"):
            self.assertIn(f"`{worker}`", agent)

    def test_redundant_tests_are_removed_by_the_plugin(self):
        # A suite grew to three times the code: tests were only ever added, never removed.
        duck = read("agents/rubber-duck.md")
        self.assertIn("a new test that repeats what an existing test or layer checks, or checks the exact wording "
                      "of text the user reads, Non-blocking, fixed by removing it", duck)
        review = read("skills/loc-review/SKILL.md")
        for part in ("- **`tests`**: scope `Whole test suite` below, without asking.",
                     "start its own browser or page load", "suite_size.py --reviewed",
                     "It splits a scope of over 150 files into batches itself: never ask the user to narrow it"):
            self.assertIn(part, review)
        qa = read("skills/loc-qa/SKILL.md")
        self.assertIn("suite_size.py --record <NNN>", qa)
        self.assertIn("`due: true` → row **INFO** `suite review due`", qa)
        run_qa = read("skills/loc-orchestrate/references/qa.md")
        self.assertIn("`/masterskills:loc-review tests`; never start it", run_qa)
        self.assertNotIn('Skill(skill: "masterskills:loc-review"', run_qa)
        template = read("templates/loc/TEST-PLAN.md")
        self.assertIn("is removed, not extended", template)
        self.assertIn("one browser per run, each page loaded once per width", template)

    def test_one_qa_step_ends_the_plan(self):
        # Every check ran twice or three times: red gate, milestone review, final review, QA (022 B-02).
        run = read("skills/loc-orchestrate/references/run.md")
        end = run.split("## 5. At the end", 1)[1].split("\n## ", 1)[0]
        self.assertLess(end.index("1. **The review**"), end.index("**2. `loc-qa`**"))
        self.assertLess(end.index("**2. `loc-qa`**"), end.index("3. **Close the plan**"))
        self.assertIn("its fixes are the last code changes", end)
        for gone in ("final-review", "red gate", "test-author", "M<n>/code-review"):
            self.assertNotIn(gone, run)
        stuck = read("skills/loc-orchestrate/references/stuck.md")
        self.assertIn("never a second stuck file", stuck)
        self.assertNotIn("**retry**", stuck)
        self.assertIn("then `review`, `qa`, `journal`, `done`", read("skills/loc-orchestrate/references/state.md"))
        self.assertFalse((ROOT / "skills" / "loc-orchestrate" / "references" / "tests.md").exists())
        self.assertFalse((ROOT / "agents" / "test-author.md").exists())

    def test_a_milestone_runs_no_tests(self):
        # Tests run in the QA step; a milestone runs none (issue #61).
        run = read("skills/loc-orchestrate/references/run.md")
        self.assertIn("No check here, not a test, a run of the program or a review", run)
        self.assertIn("`**Proof:**` and `**Performer:**` lines of an older plan are not run", run)
        self.assertNotIn("Fast tests", run)
        plan = read("skills/loc-planning/references/plan.md")
        self.assertIn("**A milestone holds no check**", plan)
        self.assertNotIn("Fast tests", plan)
        self.assertNotIn("after every", read("templates/loc/TEST-PLAN.md"))
        self.assertIn("no `ui_check.py`", plan)

    def test_a_proof_runs_in_the_foreground(self):
        # A proof sent to the background and polled forever kept shells running into the final review.
        run = read("skills/loc-orchestrate/references/run.md")
        for part in ("**Long commands.**", "in any step or reference (search, a rerun after a fix, QA)",
                     "timeout at its maximum, `600000` ms", "never start one while another still runs",
                     "A foreground run the timeout kills is no failure", "never with `&` or a detached start",
                     "No more rounds or code changes: stop your background commands", "killed included, never an endless `until` loop",
                     "count the round as failed, cause `exceeds the time limit`, never a code fix",
                     "Before a milestone becomes `done` or `stuck`, before the review and every stop or report",
                     "4. Stop your background commands (**Long commands**)"):
            self.assertIn(part, run)

    def test_resume_ways(self):
        agent = read("agents/orchestrator.md")
        self.assertIn("A resume comes as a message to this same agent or as a fresh start from the state file", agent)

    def test_only_the_leading_agents_start_agents(self):
        # The orchestrator, the planner, the debugger or the reviewer and its workers; of the workers only `qa` starts the judge and the
        # architect (024 B-35, B-42): three levels below the main session, the default depth limit.
        for path in sorted((ROOT / "agents").glob("*.md")):
            if path.name not in ("orchestrator.md", "planner.md", "qa.md", "debugger.md", "reviewer.md"):
                self.assertFalse(tools(path.read_text(encoding="utf-8")) & {"Agent", "Task"}, path.name)

    def test_nothing_the_agent_reads_asks_the_user(self):
        # The agent has no question tool: a reference that says AskUserQuestion leaves it with no path.
        for path in sorted((ROOT / "skills" / "loc-orchestrate" / "references").glob("*.md")):
            self.assertNotIn("AskUserQuestion", path.read_text(encoding="utf-8"), path.name)

    def test_run_md_holds_the_milestone_and_the_end(self):
        run = read("skills/loc-orchestrate/references/run.md")
        for part in ("## 2. Each milestone", "**Snapshot** `--point start`", "**Implement**",
                     "## 3. Deviations from the plan", "## 5. At the end", "**The review**", "**2. `loc-qa`**",
                     "`references/qa.md`", "**Close the plan**, always", "**Patterns.**", "**Journal**",
                     'Agent(subagent_type: "masterskills:journal"', "**Commit**", '--unmet "AC-03,AC-05"',
                     "Status: done | waiting: questions | stopped: permissions"):
            self.assertIn(part, run)
        # 024 B-33, B-38, B-43, B-51, B-52: the agent writes the diary, the plan always closes to done,
        # what a person checks goes to the U file, and no diagram step.
        for gone in ("memory_index.py", "checks.py --add", "diagram_needed.py", "open — QA failed", "**Checks sheet**"):
            self.assertNotIn(gone, run)
        self.assertNotIn("*inline*", run)
        self.assertNotIn("*subagent*", run)

    def test_the_journal_agent_writes_only_the_diary(self):
        agent = read("agents/journal.md")
        for part in ("loc/MEMORY.md", "plan_cost.py", "Never the plan, `loc/PATTERNS.md`", "End of report."):
            self.assertIn(part, agent)
        self.assertEqual(tools(agent), {"Read", "Grep", "Glob", "Bash"})
        self.assertNotIn("PATTERNS", read("skills/loc-journal/SKILL.md"))

    def test_the_skill_only_starts_and_asks(self):
        skill = read("skills/loc-orchestrate/SKILL.md")
        self.assertIn('Agent(subagent_type: "masterskills:orchestrator"', skill)
        self.assertIn("Procedure: ${CLAUDE_PLUGIN_ROOT}/skills/loc-orchestrate/references/run.md", skill)
        for part in ("check_plan.py --ready", "test_baseline.py", '"mode": "agent"',
                     "Ask them all in one `AskUserQuestion` round", "clears `questions` only on that explicit resume",
                     "A lost report (core rule 6a)", "never start a second orchestrator",
                     "`phase` `done`: the plan is finished", "the plan is done, so never back to §2"):
            self.assertIn(part, skill)
        for moved in ("**Proof gate**", "commit_plan.py", "memory_index.py"):
            self.assertNotIn(moved, skill)
        # No compaction rule: the agent keeps the main session small (B-04).
        self.assertNotIn("compact", skill.lower())


class OrchestrateSkillTest(unittest.TestCase):
    def test_answer_waits_for_explicit_consumption(self):
        skill = read("skills/loc-orchestrate/SKILL.md")
        questions = skill.split("## 3. Questions", 1)[1].split("\n## ", 1)[0]
        self.assertIn("inbox_owner.py --number <NNN> --director", questions)
        self.assertIn("leaves `questions` and `next_action` unchanged", questions)
        self.assertIn("creates no `deferred` merely for rejecting the recommendation", questions)
        stop = questions.index("Recording an answer never resumes the plan")
        explicit = questions.index("Only a later explicit `/masterskills:loc-orchestrate <NNN>` resumes it")
        archived = questions.index("moves every answered file to `loc/inbox/done/`")
        durable = questions.index("records their done paths in the plan's `## Resolution`")
        self.assertLess(stop, explicit)
        self.assertLess(explicit, durable)
        self.assertIn("clears `questions`", questions)
        self.assertIn("resume the same `orchestrator` with `SendMessage`", questions)
        self.assertIn("Only a `SendMessage` that fails (the agent is gone) starts one fresh orchestrator as in §2,"
                      " from the state file", questions)
        self.assertLess(durable, archived)
        self.assertLess(archived, questions.index("clears `questions`"))
        self.assertLess(questions.index("clears `questions`"), questions.index("`SendMessage`"))
        self.assertIn("an unanswered question means no resume", questions)
        run = read("skills/loc-orchestrate/references/run.md")
        self.assertIn("reads the recorded answer paths from the plan's `## Resolution`", run)
        state = read("skills/loc-orchestrate/references/state.md")
        self.assertIn("only after the plan holds their done paths", state)

    def test_an_outdated_decision_is_rewritten_before_the_work_goes_on(self):  # PRD 1.2.2.3
        run = read("skills/loc-orchestrate/references/run.md")
        outdated = run.split("**A decision no longer true**", 1)[1].split("\n- ", 1)[0]
        order = [outdated.index(part) for part in ("`pre_user.py changed-fact`", "dependent work waits", "frame_draft.py",
                                                   "`architect`", "`judge`", "`documents`")]
        self.assertEqual(order, sorted(order))
        self.assertIn("no new plan or gate", outdated)
        self.assertIn("`documents`", read("skills/loc-orchestrate/references/state.md"))
        self.assertIn("same state", read("skills/loc-orchestrate/SKILL.md").split("## 3. Questions", 1)[1])

    def test_dependent_work_waits_and_independent_work_goes_on(self):  # 035 B-12, PRD 4.3.4
        run = read("skills/loc-orchestrate/references/run.md")
        deviations = run.split("## 3. Deviations", 1)[1].split("\n## ", 1)[0]
        self.assertIn("never choose for them meanwhile", deviations)
        self.assertIn("never start a milestone that depends on it", deviations)
        stuck = run.split("**Stuck gate**", 1)[1].split("\n## ", 1)[0]
        self.assertIn("the next milestone that does not depend on it", stuck)
        self.assertIn("a course does only independent work", read("skills/loc-orchestrate/SKILL.md"))

    def test_the_plan_closes_with_every_outcome_and_hot_file(self):  # 035 B-12, PRD 4.3.7, 4.4.16
        end = read("skills/loc-orchestrate/references/run.md").split("## 5. At the end", 1)[1].split("\n## ", 1)[0]
        for part in ("**Close the plan**, always, also after NOT APPROVED", "every criterion `not met`",
                     "every hot file", "unblocks nothing"):
            self.assertIn(part, end)
        qa = read("skills/loc-orchestrate/references/qa.md")
        self.assertIn("run `loc-qa` again, once", qa)
        self.assertIn("`waiting for question`", qa)
        self.assertIn("add its file to the state's `questions`", qa)
        state = read("skills/loc-orchestrate/references/state.md")
        self.assertIn("`waiting for question`, with its `question`", state)
        for part in ("`independent_tests_saved`", "`first_reads`", "`loc/state/<NNN>-findings.md`", "`closed`"):  # 035 B-13
            self.assertIn(part, state)

    def test_the_checkpoint_and_a_failed_commit_are_reported_as_they_are(self):  # 035 B-12, PRD 4.3.9
        run = read("skills/loc-orchestrate/references/run.md")
        commit = run.split("6. **Commit**", 1)[1].split("\n## ", 1)[0]
        for part in ('--message "NOT APPROVED: <type(scope): summary>"', "`--hot <file>` for each hot file", "never push",
                     "`uncommitted`", "never tried again", "no new inbox file", "Then `phase: done`"):
            self.assertIn(part, commit)
        report = run.split("## 6. Report", 1)[1]
        checkpoint = ("Checkpoint committed on the working branch. QA verdict: NOT APPROVED. This is not release-ready; "
                      "unresolved work remains in the listed hot files.")
        self.assertIn(checkpoint, report)
        failure = report.split("**No commit**", 1)[1]
        for part in ("the reason", "the archived plan", "the uncommitted changes", "never the checkpoint sentence"):
            self.assertIn(part, failure)
        skill = read("skills/loc-orchestrate/SKILL.md").split("## 4. Report", 1)[1]
        self.assertIn("the checkpoint sentence", skill)
        self.assertIn("the changes stay uncommitted", skill)
        self.assertIn("never commit it yourself", skill)
        self.assertIn("`failed: <reason>`", read("skills/loc-orchestrate/references/state.md"))

    def test_the_readme_says_how_a_plan_closes(self):  # 035 B-12
        closing = read("README.md").split("**A plan always closes, and says how.**", 1)[1].split("\n", 1)[0]
        for part in ("complete file in `loc/inbox/`", "`NOT APPROVED:`", "not a release", "stay uncommitted",
                     "is not tried again"):
            self.assertIn(part, closing)

    def test_explicit_resume_preserves_answer_paths_for_continued_and_fresh_agents(self):
        # plan93 M2 finding 2: neither SendMessage nor the fresh fallback may drop consumed answer identities.
        skill = read("skills/loc-orchestrate/SKILL.md")
        run_agent = skill.split("## 2. Run the agent", 1)[1].split("\n## ", 1)[0]
        questions = skill.split("## 3. Questions", 1)[1].split("\n## ", 1)[0]
        self.assertIn("Answers: <done paths, or none>", run_agent)
        self.assertLess(run_agent.index("Answers: <done paths, or none>"),
                        run_agent.index("Procedure: ${CLAUDE_PLUGIN_ROOT}/skills/loc-orchestrate/references/run.md"))

        durable_plan = questions.index("records their done paths in the plan's `## Resolution`")
        durable_state = questions.index("appends them to `next_action`")
        archived = questions.index("moves every answered file to `loc/inbox/done/`")
        cleared = questions.index("clears `questions`")
        continued = questions.index("`SendMessage`: `Answers: <done paths>`")
        fresh_prompt = questions.index("Pass `Answers: <done paths>` in that fresh prompt too")

        self.assertIn("preserving its existing text", questions)
        self.assertLess(durable_plan, archived)
        self.assertLess(durable_state, archived)
        self.assertLess(durable_state, cleared)
        self.assertLess(cleared, continued)
        self.assertLess(continued, fresh_prompt)

        run = read("skills/loc-orchestrate/references/run.md")
        self.assertIn("appends them to `next_action` (preserving its existing text) before archiving them or clearing `questions`", run)
        self.assertIn("reads the recorded answer paths from the plan's `## Resolution`, `next_action` and the prompt's `Answers:`", run)
        self.assertIn("starts you again with `Answers: <done paths>`", run)

        state = read("skills/loc-orchestrate/references/state.md")
        self.assertIn("only after the plan holds their done paths and `next_action` appends them (keeping its text)", state)

        agent = read("agents/orchestrator.md")
        self.assertIn("**Answers**", agent)

    def test_final_questions_route_new_work_and_genuine_no_work(self):
        report = read("skills/loc-orchestrate/SKILL.md").split("## 4. Report", 1)[1]
        self.assertIn("Once answered, remove that entry from `questions` in `loc/state/<NNN>.json`", report)
        self.assertNotIn("keeps its `questions` entry", report)
        self.assertIn("requires a new plan stays non-U in `loc/inbox/`", report)
        self.assertIn("(sole hot input)", report)
        self.assertIn("explicit `/masterskills:loc-planning <NNN>`", report)
        self.assertIn("only a genuine no-further-work answer", report)
        self.assertIn("moves that answered file to `loc/inbox/done/`", report)
        self.assertIn("leaves no hot work item", report)
        self.assertIn("the plan is done, so never back to §2", report)
        removed = report.index("remove that entry from `questions` in `loc/state/<NNN>.json`")
        self.assertLess(removed, report.index("requires a new plan stays non-U in `loc/inbox/`"))
        self.assertLess(removed, report.index("only a genuine no-further-work answer"))

    def test_done_phase_handles_saved_final_questions_first(self):
        skill = read("skills/loc-orchestrate/SKILL.md")
        start = skill.split("## 1. Start", 1)[1].split("\n## ", 1)[0]
        self.assertIn("whose `phase` is not `done` or which still has `questions`", start)
        done_with_q = start.index("`phase` `done` with `questions` left → §4 final-question handling, stop (no agent resume/§2)")
        plain_done = start.index("`phase` `done`: the plan is finished")
        open_q = start.index("`questions` left → §3")
        self.assertLess(done_with_q, plain_done)
        self.assertLess(plain_done, open_q)
        report = skill.split("## 4. Report", 1)[1]
        self.assertIn("skipped or interrupted final questions stay saved", report)
        self.assertIn("handled on later explicit invocation in §4 (no agent resume/§2)", report)
        self.assertNotIn("handles them in §3", report)


class QuestionsInStateTest(unittest.TestCase):
    def check(self, questions) -> list:
        project = scratch_dir(self)
        state = {"plan": "loc/inbox/007-plan-x.md", "mode": "agent", "milestone": 1, "phase": "implement",
                 "milestones": [{"id": "M1", "status": "in_progress", "start": None, "end": None}],
                 "gates": {}, "deviations": [], "next_action": "x", "updated": "2026-11-25 10:00",
                 "questions": questions}
        path = project / "loc" / "state" / "007.json"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(state), encoding="utf-8")
        out = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "check_state.py"), str(path)],
                             capture_output=True, text=True, cwd=project)
        return json.loads(out.stdout)["problems"]

    def test_a_question_file_or_the_sheet(self):
        self.assertEqual(self.check([{"file": "loc/inbox/009-U-question-plan-007.md", "ask": "Which store?"},
                                     {"file": "loc/inbox/008-U-checks.html", "ask": "Rate M2"}]), [])

    def test_null_is_no_questions(self):
        self.assertEqual(self.check(None), [])

    def test_anything_else_is_a_problem(self):
        for bad in ([{"file": "loc/inbox/009-deferred-x.md", "ask": "x"}],
                    [{"file": "loc/inbox/009-U-question-x.md", "ask": ""}],
                    [{"file": "loc/inbox/009-U-question-x.md"}], "x"):
            problems = self.check(bad)
            self.assertTrue(any(p.startswith("questions:") for p in problems), (bad, problems))


if __name__ == "__main__":
    unittest.main()
