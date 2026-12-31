#!/usr/bin/env python3
"""PreToolUse hook: the planner and orchestrator agents start only after their skill's checks.

Acts on an `Agent` (or `Task`) call whose `subagent_type` is `masterskills:planner` or
`masterskills:orchestrator` (the OpenCode plugin adds the prefix to its `task` calls), and on a
`SendMessage` that resumes the planner (its message holds `Input: <key>` or "continue from the note"; one
without `Input:` is denied) or the orchestrator ("continue from the same state file"); every other tool and agent, a project's own `planner` included, passes
untouched. Denies when:
  - the frame is not ok (`scripts/frame.py`);
  - `loc/` is in an older format than `scripts/migrate.py` `FORMAT`;
  - a `quick` file is in `loc/inbox/`, also one that waits for an answer: `loc-debug` finishes it before any
    planning or building (the only check of an orchestrator's resume);
  - an open `PRD:` question waits in `loc/inbox/`: for the orchestrator one the plan depends on (its
    `**Source:**` names the plan's number or an input of the plan's own `**Source:**`, or the plan cannot be
    read, so the dependency is unknown); for the planner one whose `**Source:**` names its input's number;
  - (planner) the prompt's `Input:` line names no inbox number, or no file has it: every input is an inbox
    file, a text or a talk too (`loc-planning` makes a hidden brainstorm of it first);
  - (planner) the input is a question without an answer, or a plan not marked `needs rework`;
  - (planner) the input is a review without `**Status:** done`: an incomplete one is finished first. One closed by
    planning passes only while the note of its own run, `loc/state/plan-<key>.md`, is there;
  - (planner) the input is the answered `user` file of a plan with a failed gate, or that plan's own input while its
    note still waits (`**Stopped:** the answer in <user file>`): `planning_resume.py resume` goes on with that plan;
  - (planner) the input brainstorm is still `**Status:** open`: a plan stands on what the user approved;
  - (planner) the input is a hidden brainstorm that does not hold the user's words: a decision with neither a
    quote nor `(assumption)`, or no acceptance criteria;
  - (planner) a decision of the input brainstorm does not say where the code fact it rests on was read
    (`(code: `file:line`)`, or `(code: none)`), or names a place that does not exist.

A new plan needs a new agent with a clean context: a `SendMessage` is also denied when it carries a start
prompt (a `Procedure:` line with the procedure of the planner or the orchestrator) or names a plan whose
run has not begun (its state file is still at the start value).

In OpenCode the plugin's agents carry no prefix, so a project agent of the same name is gated too.

The gate stops a model that skipped a step of `loc-planning` or `loc-orchestrate`, not the user.
Reads the hook input JSON from stdin. Prints a deny decision as JSON, or nothing when the call is
allowed. Always exits 0.
"""

import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import frame  # noqa: E402
from check_plan import source_numbers  # noqa: E402
from frame_draft import ANY_NUMBER, FACT_HELP, fact_problems, hidden_problems, inbox_file, kind_of, ownership_problem  # noqa: E402
from inbox_summary import answered, is_hidden, open_prd_questions  # noqa: E402
from migrate import FORMAT, read_format  # noqa: E402
from planning_resume import Refused, failed_gate  # noqa: E402

GATED = ("masterskills:planner", "masterskills:orchestrator")
INPUT = re.compile(r"(?m)^Input:[ \t]*([\w.-]+)[ \t]*$")
PLAN_LINE = re.compile(r"(?m)^Plan:[ \t]*\S*?(\d{3,})-plan-[^\s/\\]*\.md")
START = re.compile(r"(?m)^Procedure:.*(?:loc-orchestrate/references/run|loc-planning/references/plan)\.md")
NAMED_PLAN = re.compile(r"(?<!\d)(\d{3,})-plan-|loc[/\\]+state[/\\]+(\d{3,})\.json")
RESUME = re.compile(r"continue from the note", re.I)
ORCHESTRATOR_RESUME = re.compile(r"(?m)^Answers:|continue from the (?:same )?state file", re.I)
QUICK = re.compile(r"\d{3,}-quick-.*\.md")


def deny(reason: str) -> None:
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": "masterskills: " + reason,
    }}))


KEY_TOKEN = re.compile(r"(?<![\w-])key ([\w-]+)\W*$")
INBOX_FILE = re.compile(r"(?<![\w-])\d{3,}-[\w-]+\.md")


def plan_depends(project: Path, prompt: str, source: str) -> bool:
    """Whether the orchestrator's plan waits on a question with this `**Source:**` (024 B-61): the question
    names the plan or one of its inputs. A plan that cannot be found or read counts as depending."""
    match = PLAN_LINE.search(prompt or "")
    if not match:
        return True
    plan = next((p for folder in ("inbox", "inbox/done")
                 for p in (project / "loc" / folder).glob(f"{match.group(1)}-plan-*.md")), None)
    try:
        text = plan.read_text(encoding="utf-8")
    except (AttributeError, OSError, UnicodeDecodeError):
        return True
    asked = {name.split("-", 1)[0] for name in INBOX_FILE.findall(source)}
    if asked:
        return bool(asked & ({match.group(1)} | set(source_numbers(text))))
    token = KEY_TOKEN.search(source)
    plan_source = re.search(r"(?m)^\*\*Source:\*\*(.*)$", text)
    plan_token = KEY_TOKEN.search(plan_source.group(1)) if plan_source else None
    # A question that names neither an inbox file nor a `key` may be about any input: it counts.
    return token is None or bool(plan_token and plan_token.group(1) == token.group(1))


WAITS = re.compile(r"(?m)^\*\*Stopped:\*\* the answer in (\S+-user-\S+)[ \t]*$")
REVIEW_STATUS = re.compile(r"(?m)^\*\*Status:\*\*[ \t]*(.*?)[ \t]*$")


def review_problem(project: Path, path: Path, text: str, key: str):
    """Why a review is no planning input (PRD 4.2.1: only `Status: done`), or None."""
    found = REVIEW_STATUS.search(text)
    status = found.group(1) if found else ""
    if re.match(r"done\b", status):
        return None
    if status.startswith("closed") and (project / "loc" / "state" / f"plan-{key}.md").is_file():
        return None
    said = f"has the status `{status}`" if found else "has no `**Status:**`"
    help_ = ("it was planned already." if status.startswith("closed") else
             f"/masterskills:loc-review {key} finishes an incomplete one. One written before that status existed, "
             "whole and without `## Missing coverage`: set it to `done`.")
    return f"{path.name} {said}; only a review with `Status: done` is planned: {help_}"


def input_problem(project: Path, key):
    """Why the planner's input is nothing to plan from yet, or None."""
    if not key or not key.isdigit():
        return (f"the prompt's Input: line {f'says {key!r}' if key else 'is missing'}: it names an inbox number. A text, "
                "a talk, a PRD heading or `fix N` first becomes a hidden brainstorm (skills/loc-planning/SKILL.md §1); "
                "start the planner with its number.")
    path = inbox_file(project, key)
    if not path:
        return f"no file {key} in loc/inbox/ or loc/inbox/done/; start the planner with the number of the input."
    text = path.read_text(encoding="utf-8", errors="replace")
    kind = kind_of(path)
    if kind in ("question", "user"):
        if not answered(text):
            return f"{path.name} has no answer yet: ask the user, record it (core rule 8), then start the planner."
        if problem := ownership_problem(path):
            return problem
    if kind == "user" and path.parent.name == "inbox":
        try:
            plan = failed_gate(project, path)
        except Refused as refusal:
            return str(refusal)
        if plan:
            return (f"{path.name} answers the failed gate of {plan.name}: no second plan. Run scripts/planning_resume.py "
                    f"resume --user {key} and start with the `key` it prints (skills/loc-planning/SKILL.md §1).")
    note = project / "loc" / "state" / f"plan-{key}.md"
    waits = WAITS.search(note.read_text(encoding="utf-8", errors="replace")) if note.is_file() else None
    if waits:
        return (f"a plan from {path.name} failed its gate and waits for the answer in {waits.group(1)}. Answered: run "
                "scripts/planning_resume.py resume --user <its number> first. The user gave that plan up: delete the note.")
    if kind == "review":
        return review_problem(project, path, text, key)
    if kind == "plan" and not frame.REWORK.search(text):
        return (f"{path.name} is a plan already: masterskills:loc-orchestrate builds it. Only one marked "
                "`**Status:** needs rework` is planned again.")
    if kind_of(path) != "brainstorm":
        return None
    if re.search(r"(?m)^\*\*Status:\*\* open", text):
        return (f"{path.name} is still open: settle its open points and set it to approved first "
                "(skills/loc-planning/SKILL.md §2), then start the planner.")
    problems = hidden_problems(text) if is_hidden(path) else []
    if problems:
        return f"{path.name}: {'; '.join(problems)}. Complete it (skills/loc-planning/SKILL.md §1), then start the planner."
    facts = fact_problems(project, text)
    if facts:
        return f"{path.name}: {'; '.join(facts)}. {FACT_HELP} Then start the planner."
    return None


def quick_problem(project: Path, agent: str):
    """Why nothing is planned or built while a quick is unfinished, or None."""
    inbox = project / "loc" / "inbox"
    quick = next((path for path in sorted(inbox.glob("*-quick-*.md")) if QUICK.fullmatch(path.name)), None)
    if quick is None:
        return None
    return (f"loc/inbox/{quick.name} is unfinished; /masterskills:loc-debug finishes it before any planning or "
            f"building (its answer first, when it waits for one), then start the {agent} again.")


def check(project: Path, agent: str, prompt: str):
    """The reason to deny this start, or None."""
    gaps = frame.missing(project)
    if gaps:
        return (f"the project's frame is not ok ({', '.join(gaps)}); fill it first with the frame step of "
                f"/masterskills:loc-init (skills/loc-init/references/frame.md), then start the {agent} again.")
    version = read_format(project / "loc")
    if version is not None and version < FORMAT:
        return (f"loc/ is in format {version}; run /masterskills:loc-init to migrate it to format {FORMAT}, "
                f"then start the {agent} again.")
    if problem := quick_problem(project, agent):
        return problem
    match = INPUT.search(prompt or "")
    key = match.group(1) if match else None
    for question in open_prd_questions(project):
        if (agent == "orchestrator" and plan_depends(project, prompt, question["source"])) or (
                agent == "planner" and key in ANY_NUMBER.findall(question["source"])):
            return (f"the PRD question {question['path']} is still open; ask it with AskUserQuestion, record "
                    f"the answer (core rule 8), then start the {agent} again.")
    if agent == "planner":
        problem = input_problem(project, key)
        if problem:
            return problem
    return None


def not_begun(project: Path, number: str) -> bool:
    """Whether the plan's state file exists and no milestone of it was started yet."""
    try:
        state = json.loads((project / "loc" / "state" / f"{number}.json").read_text(encoding="utf-8"))
        return state["phase"] == "start" and not any(m.get("start") for m in state["milestones"])
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return False


def reuses_agent(project: Path, message: str):
    """The reason to deny a message that hands a new plan to an agent of an earlier one, or None."""
    fresh = sorted({a or b for a, b in NAMED_PLAN.findall(message) if not_begun(project, a or b)})
    if not START.search(message) and not fresh:
        return None
    what = f"plan {', '.join(fresh)} has not begun" if fresh else "this is a start prompt"
    return (f"{what}: a new plan starts a new agent with a clean context, never one that worked on another "
            "plan. Start it with the Agent tool, as its skill says (loc-planning §3, loc-orchestrate §2). "
            "Only asking again for a lost report: do not name the plan.")


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except (ValueError, OSError):
        return 0
    args = data.get("tool_input") or {}
    project = Path(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd())
    if data.get("tool_name") == "SendMessage":
        message = str(args.get("message") or "")
        reused = reuses_agent(project, message)
        if reused:
            deny(reused)
            return 0
        # The hook never sees the recipient, and the orchestrator and qa message their own workers too: a resume
        # is known by its words (loc-planning §4, loc-orchestrate §3).
        if INPUT.search(message) and RESUME.search(message):
            reason = check(project, "planner", message)
        elif ORCHESTRATOR_RESUME.search(message):
            reason = quick_problem(project, "orchestrator")
        else:
            return 0
        if reason:
            deny(reason)
        return 0
    if data.get("tool_name") not in ("Agent", "Task"):
        return 0
    if args.get("subagent_type") not in GATED:
        return 0
    agent = args["subagent_type"].removeprefix("masterskills:")
    reason = check(project, agent, str(args.get("prompt") or ""))
    if reason:
        deny(reason)
    return 0


if __name__ == "__main__":
    sys.exit(main())
