"""The model of scenario 25: it follows the generated texts of a plan's run word for word. What it says is no proof."""
import json
import re

from fake_model import bash, built_call, built_command, last_answer, session_id, task, text_of

PLAN, STATE, FINDINGS = "loc/inbox/001-plan-1-easy-greeting.md", "loc/state/001.json", "loc/state/001-findings.md"
DONE = PLAN.replace("inbox/", "inbox/done/")
FINDING = """# 001 — Findings

## F1
**Status:** open
**Verdict:** fix — breaks AC-02
**Where:** app.py:3
**What:** SECRET finding: a code in capital letters greets in English
**Source:** code-review
**Evidence:** `app.py:3` compares the code as given; confirmed
"""
BUILT = '''def greet(name, lang="en"):
    """Return a greeting."""
    if lang == "de":
        return "Hallo, " + name
    return "Hello, " + name
'''
TESTS = '''import unittest

from app import greet


class GreetTest(unittest.TestCase):
    def test_default_is_english(self):
        self.assertEqual(greet("Ann"), "Hello, Ann")

    def test_german(self):
        self.assertEqual(greet("Ann", "de"), "Hallo, Ann")

    def test_capital_letters(self):
        self.assertEqual(greet("Ann", "DE"), "Hallo, Ann")


if __name__ == "__main__":
    unittest.main()
'''


def script(project, config) -> dict:
    def built(name: str) -> str:
        return (config / "skills" / name).read_text(encoding="utf-8")

    def write(name: str, text: str) -> tuple:
        return "write", {"filePath": (project / name).as_posix(), "content": text}

    def read(name: str) -> tuple:
        return "read", {"filePath": (project / name).as_posix()}

    def state(change) -> object:
        """A step: the state file as it is now, changed, written with the tool."""
        def step(_):
            data = json.loads((project / STATE).read_text(encoding="utf-8"))
            change(data)
            return write(STATE, json.dumps(data, indent=1))
        return step

    main, run, states = (built(f"loc-orchestrate/{name}") for name in ("SKILL.md", "references/run.md", "references/state.md"))
    gates, qa = built("loc-orchestrate/references/qa.md"), built("loc-qa/SKILL.md")
    scripts = re.match(r'\S+ -B ".*?/scripts/', built_command(main, "frame.py")).group(0)

    def own(name: str, given: str) -> tuple:
        """A plugin script, called the way the built texts call it."""
        return bash(f'{scripts}{name}.py" {given}')

    start_state = {"plan": PLAN, "mode": "agent", "milestone": 1, "phase": "start",
                   "milestones": [{"id": "M1", "status": "pending", "start": None, "end": None}], "gates": {}, "deviations": [],
                   "next_action": "Take the start snapshot of M1, then build it", "updated": "2026-12-12 10:00"}
    procedure = (config / "skills/loc-orchestrate/references/run.md").as_posix()
    qa_tool, qa_args = built_call(gates.split("## 5. loc-qa")[1], "task")
    qa_args = {**qa_args, "prompt": qa_args["prompt"].replace("<NNN>", "001")}
    agents = {}

    def report(messages) -> tuple:
        """The report `qa` gave, handed to the script that keeps count of lost ones."""
        answer = last_answer(messages)
        agents.setdefault("qa", session_id(answer))
        body = re.search(r"<task_result>\s*(.*?)\s*</task_result>", answer, re.S).group(1)
        (project / "loc/tmp").mkdir(exist_ok=True)
        (project / "loc/tmp/answer.txt").write_text(body, encoding="utf-8")
        return own("lost_report", f"report --store {STATE} --task loc-qa --role qa --agent {agents['qa']} --report loc/tmp/answer.txt")

    def resume(messages) -> tuple:
        answer = next(text_of(m) for m in messages if m["role"] == "tool" and "stopped: permissions" in text_of(m))
        return task("orchestrator", "Answers: none. Continue from the same state file.", task_id=session_id(answer))

    def building(data: dict) -> None:
        data["milestones"][0]["status"] = "in_progress"
        data["phase"] = "implement"

    def built_milestone(data: dict) -> None:
        data["milestones"][0]["status"] = "done"
        data.update(phase="qa", next_action="Run loc-qa for plan 001")
        data["gates"]["review"] = {"rounds": 1, "passed": True, "findings": FINDINGS,
                                   "verdicts": {"confirmed": 1, "needs_validation": 0, "rejected": 0}}

    def approved(data: dict) -> None:
        data["gates"]["qa"] = {"rounds": 1, "passed": True}
        data["next_action"] = "Close plan 001: its status and resolution, move it, then the journal"

    def closing(data: dict) -> None:
        data.update(plan=DONE, phase="journal", next_action="The journal entry, then the commit")

    def closed(_) -> tuple:
        text = (project / PLAN).read_text(encoding="utf-8").replace("**Status:** open", "**Status:** done 2026-12-12")
        return write(PLAN, text + "done 2026-12-12\nM1 done\n")

    return {  # the first of these a conversation starts with names it, so the journal stands before the orchestrator
        f"Plan: {DONE}": [
            own("memory_index", f'--type Plan --title "German greeting" --text "greet knows German. Details: {DONE}"'),
            "German greeting\nEnd of report."],
        "/loc-orchestrate 001": [
            ("skill", {"name": "loc-orchestrate"}), bash(built_command(main, "frame.py")), own("check_plan", f"--ready {PLAN}"),
            write(STATE, json.dumps(start_state)), own("test_baseline", "--plan 001"),
            task("orchestrator", f"Plan: {PLAN}\nState: {STATE}\nAnswers: none\nProcedure: {procedure}"), "The plan waits: the run was cut.",
            ("skill", {"name": "loc-orchestrate"}), own("check_state", STATE), resume, "Plan 001 is done."],
        f"State: {STATE}": [
            own("snapshot", f"--state {STATE} --milestone 1 --point start"), read(STATE), state(building), read("app.py"),
            write("app.py", BUILT), own("snapshot", f"--state {STATE} --milestone 1 --point end"),
            write(FINDINGS, FINDING), state(built_milestone), (qa_tool, qa_args), report,
            lambda _: task("qa", "Your report was lost: the whole report again.", task_id=agents["qa"]), report, state(approved),
            "Status: stopped: permissions — the session ends here\nEnd of report.",
            read(PLAN), closed, bash(f"mv {PLAN} {DONE}"), state(closing),
            task("journal", f"Plan: {DONE}\nState: {STATE}\nPlugin: {(config / 'masterskills').as_posix()}"),
            own("commit_plan", f'--state {STATE} --message "feat(greeting): German greeting"'),
            state(lambda data: data.update(phase="done", next_action="Nothing: the plan is done")), "Status: done\nEnd of report."],
        qa_args["prompt"]: [
            ("skill", {"name": "loc-qa"}), own("qa_state", "read --plan 001"), own("qa_state", "plan --plan 001"),
            read("test_app.py"), write("test_app.py", TESTS), own("qa_state", "saved --plan 001 --tests test_app.py"),
            own("qa_state", "read --plan 001"), ("skill", {"name": "qa-look"}), bash("python -B slow.py", timeout=4000), read("app.py"),
            ("edit", {"filePath": (project / "app.py").as_posix(), "oldString": 'if lang == "de":', "newString": 'if lang.lower() == "de":'}),
            bash("python -B -m unittest"), read(FINDINGS),
            write(FINDINGS, FINDING.replace("**Status:** open", "**Status:** tested\n**Requirement:** AC-02\n**Test:** test_app.py::GreetTest::test_capital_letters\n**Result:** pass")),
            "APPROVED", "APPROVED\nRounds: 1\nEnd of report."],
    }
