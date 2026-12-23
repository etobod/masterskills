#!/usr/bin/env python3
"""PreToolUse hook: the planner and orchestrator agents start only after their skill's checks.

Acts on an `Agent` (or `Task`) call whose `subagent_type` is `masterskills:planner` or
`masterskills:orchestrator` (the OpenCode plugin adds the prefix to its `task` calls), and on a
`SendMessage` that resumes the planner (its message holds `Input: <key>` or "continue from the note"; one
without `Input:` is denied); every other tool and agent, a project's own `planner` included, passes
untouched. Denies when:
  - the frame is not ok (`scripts/frame.py`);
  - `loc/` is in an older format than `scripts/migrate.py` `FORMAT`;
  - an open `PRD:` question waits in `loc/inbox/`: for the orchestrator one the plan depends on (its
    `**Source:**` names the plan's number or an input of the plan's own `**Source:**`, or the plan cannot be
    read, so the dependency is unknown); for the planner one whose
    `**Source:**` names its input's inbox number, or, for a key that is no number (a PRD heading or plain
    text), the `key <key>` that ends its Source;
  - (planner) `loc/state/plan-<key>.md` lacks the line `PRD check: done <today>`: a record from an earlier
    day is stale, the PRD may have changed since. The key is the value of the prompt's `Input:` line; a
    prompt without one counts as a missing record;
  - (planner) a `question` file was answered after that record (written in `loc/inbox/done/` later than the
    record's time, `PRD check: done <date> <HH:MM:SS>`; a record without a time counts as midnight) and
    is named in the note or has a `**Source:**` about the key: the answer may change the direction, so the
    PRD check is done again and the record rewritten before the planner starts or resumes;
  - (planner) the key is no number (a PRD heading or plain text) and the note lacks a line
    `Criteria: accepted <date>`: the user accepts the acceptance criteria of such an input before the plan.
    A `fix N` input, whose `Task:` line is an `enough` line, derives them from the finding and needs none.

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
from datetime import date, datetime
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import frame  # noqa: E402
from check_plan import source_numbers  # noqa: E402
from inbox_summary import open_prd_questions  # noqa: E402
from migrate import FORMAT, read_format  # noqa: E402

GATED = ("masterskills:planner", "masterskills:orchestrator")
INPUT = re.compile(r"(?m)^Input:[ \t]*([\w.-]+)[ \t]*$")
PLAN_LINE = re.compile(r"(?m)^Plan:[ \t]*\S*?(\d{3,})-plan-[^\s/\\]*\.md")
RECORD = re.compile(r"(?m)^PRD check: done (\d{4}-\d{2}-\d{2})(?:[ T](\d{2}:\d{2}(?::\d{2})?))?")
SOURCE = re.compile(r"(?m)^\*\*Source:\*\*[ \t]*(.*)$")
START = re.compile(r"(?m)^Procedure:.*(?:loc-orchestrate/references/run|loc-planning/references/plan)\.md")
NAMED_PLAN = re.compile(r"(?<!\d)(\d{3,})-plan-|loc[/\\]+state[/\\]+(\d{3,})\.json")
RESUME = re.compile(r"continue from the note", re.I)
CRITERIA = re.compile(r"(?m)^Criteria: accepted \d{4}-\d{2}-\d{2}")
FIX_TASK = re.compile(r"(?m)^Task:\W*enough \(")


def deny(reason: str) -> None:
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": "masterskills: " + reason,
    }}))


KEY_TOKEN = re.compile(r"(?<![\w-])key ([\w-]+)\W*$")
INBOX_FILE = re.compile(r"(?<![\w-])\d{3,}-[\w-]+\.md")


def is_for(source: str, key: str) -> bool:
    """Whether a question with this `**Source:**` is about the input `key`: an inbox number among its
    inputs, or the `key <key>` that `loc-planning` writes at the end of the Source for a heading or text,
    compared whole, never a word of the heading. A Source with neither an inbox file nor a closing `key`
    token may be about any input: it counts."""
    if key.isdigit() and key in source_numbers(f"**Source:** {source}"):
        return True
    token = KEY_TOKEN.search(source)
    if token:
        return token.group(1) == key
    return not key.isdigit() and INBOX_FILE.search(source) is None


def about(source: str, key: str) -> bool:
    """Strictly about the input `key`: its inbox number, or exactly its `key <key>` token. Unlike
    `is_for`, a Source naming no input never counts: an answer to another matter keeps the record."""
    if key.isdigit():
        return key in source_numbers(f"**Source:** {source}")
    token = KEY_TOKEN.search(source)
    return bool(token) and token.group(1) == key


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


def note(project: Path, key: str) -> str:
    try:
        return (project / "loc" / "state" / f"plan-{key}.md").read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def has_record(project: Path, key: str) -> bool:
    return any(day == date.today().isoformat() for day, _ in RECORD.findall(note(project, key)))


def answered_after(project: Path, key: str) -> list:
    """The `question` files answered after the note's latest PRD check record that bear on this input."""
    text = note(project, key)
    stamps = []
    for day, clock in RECORD.findall(text):
        clock = clock or "00:00:00"
        try:
            stamps.append(datetime.fromisoformat(f"{day}T{clock if clock.count(':') == 2 else clock + ':00'}"))
        except ValueError:
            continue
    if not stamps:
        return []
    since = max(stamps).timestamp()
    named = set(INBOX_FILE.findall(text))
    found = []
    for path in sorted((project / "loc" / "inbox" / "done").glob("*-question-*.md")):
        try:
            if path.stat().st_mtime < since + 1:  # the record's own second counts as before it
                continue
            source = SOURCE.search(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError):
            continue
        if path.name in named or (source and about(source.group(1).strip(), key)):
            found.append(path.name)
    return found


def needs_criteria(project: Path, key: str) -> bool:
    """A PRD heading or plain text whose criteria the user has not accepted yet."""
    if key.isdigit():
        return False
    text = note(project, key)
    return not CRITERIA.search(text) and not FIX_TASK.search(text)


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
    match = INPUT.search(prompt or "")
    key = match.group(1) if match else None
    for question in open_prd_questions(project):
        if (agent == "orchestrator" and plan_depends(project, prompt, question["source"])) or (
                agent == "planner" and key and is_for(question["source"], key)):
            return (f"the PRD question {question['path']} is still open; ask it with AskUserQuestion, record "
                    f"the answer (core rule 8), then start the {agent} again.")
    if agent == "planner" and not (key and has_record(project, key)):
        where = f"loc/state/plan-{key}.md" if key else "the note named by the prompt's Input: line"
        return (f"no 'PRD check: done {date.today().isoformat()}' line in {where}; run the PRD check of loc-planning first "
                "(skills/loc-planning/SKILL.md), write that line, then start the planner with an Input: line.")
    if agent == "planner":
        later = answered_after(project, key)
        if later:
            return (f"{', '.join(later)} was answered after the PRD check in loc/state/plan-{key}.md; weigh whether "
                    "the answer changes the direction, do the PRD check again (skills/loc-planning/SKILL.md §2 step 5), "
                    "rewrite the 'PRD check: done <date> <time>' line, then start or resume the planner.")
    if agent == "planner" and needs_criteria(project, key):
        return (f"no 'Criteria: accepted <date>' line in loc/state/plan-{key}.md; draft the acceptance criteria, ask "
                "the user to accept them (skills/loc-planning/SKILL.md), write that line, then start the planner.")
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
        # Of the resumes only the planner's (loc-planning §4) is gated; the hook never sees the recipient, and the
        # orchestrator and qa message their own workers too.
        if not (INPUT.search(message) and RESUME.search(message)):
            return 0
        reason = check(project, "planner", message)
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
