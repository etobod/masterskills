#!/usr/bin/env python3
"""Go on with a plan that failed its gate, once the user answered its `user` file.

    planning_resume.py resume --user <NNN>                      what to go on with
    planning_resume.py passed --user <NNN>                      the gate passed after the answer
    planning_resume.py failed --user <NNN> --text "<issue>" ... it failed again, one --text per issue left

The answer never makes a second plan. `resume` goes from the `user` file through its `**Source:**` to the one plan
with `**Status:** open — gate failed`, and through the plan's `**Source:**` to the input whose note
`loc/state/plan-<key>.md` is there. It puts `**Resumed:** <user file>, gate lines <n>` in the note in place of
`**Stopped:**` and prints {"ok", "same_plan": true, "key", "plan", "note", "user", "rounds", "gate", "lost_reports",
"next_action"}. The rounds and the lost reports are the saved ones, never counted anew. Any other answered `user`
file (its plan closed, or no plan) is an input of its own: {"ok": true, "same_plan": false, "key": "<NNN>"}.

`passed` needs a gate line written since `resume` and a plan without a form issue. The same plan becomes `open` and
the answered file goes to `loc/inbox/done/`. The note stays: the documents are written next (`frame_draft.py apply`).

`failed` keeps the plan and the note, moves the earlier errors and the answer, quoted, to `## Earlier answers` of the
same `user` file, writes the issues left (entries of `leftover.py`: evidence, suggest) under `## Errors` and gives the
file back to the user (`U`), also in a `loc-director` course.

A refusal is {"ok": false, "problems": [...]} with exit 1, and nothing is written.
"""

import argparse
import json
import os
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_plan  # noqa: E402
import leftover  # noqa: E402
import lost_report  # noqa: E402
from frame_draft import ANY_NUMBER, SOURCE, gate_rounds, kind_of, ownership_problem, read, styled  # noqa: E402
from inbox_summary import answered  # noqa: E402
from plan_queue import running  # noqa: E402

LIMIT, ALONE = 6, 3
STATUS = re.compile(r"(?m)^\*\*Status:\*\*[ \t]*(.*?)[ \t]*$")
STOPPED = re.compile(r"(?m)^\*\*Stopped:\*\*.*\n?")
RESUMED = re.compile(r"(?m)^\*\*Resumed:\*\*[ \t]*(\S+), gate lines (\d+)[ \t]*\n?")
PLAN_NUMBER = re.compile(r"(?<![\w-])(\d{3,})-plan-")
ROUND = re.compile(r"\bround\s+(\d+)", re.I)
EARLIER = "## Earlier answers"
WAITING = "<empty until answered>"


class Refused(Exception):
    pass


def relative(project: Path, path: Path) -> str:
    return path.relative_to(project).as_posix()


def save(path: Path, text: str) -> None:
    path.write_bytes(styled(text, path))


def status_of(text: str) -> str:
    found = STATUS.search(text)
    return found.group(1) if found else ""


def with_status(text: str, status: str) -> str:
    return STATUS.sub(lambda _: f"**Status:** {status}", text, count=1)


def failed_gate(project: Path, user: Path):
    """The open plan with a failed gate that this `user` file is about, or None: then it is an input of its own."""
    source = SOURCE.search(read(user))
    numbers = sorted(set(PLAN_NUMBER.findall(source.group(1) if source else "")))
    plans = {number: [path for folder in ("inbox", "inbox/done")
                      for path in sorted((project / "loc" / folder).glob(f"{number}-plan-*.md"))] for number in numbers}
    for number, found in plans.items():
        if len(found) != 1:
            raise Refused(f"{user.name}: its Source names plan {number}, and {len(found)} files have that number")
    note = [found[0] for found in plans.values() if found[0].parent.name == "inbox"
            and (status_of(read(found[0])).endswith("gate failed") or resumed_by(project, found[0], user))]
    if note and len(numbers) > 1:
        raise Refused(f"{user.name}: its Source names more than one plan ({', '.join(numbers)}); name the one with the "
                      "failed gate")
    return note[0] if note else None


def notes_of(project: Path, plan: Path) -> tuple:
    source = SOURCE.search(read(plan))
    keys = sorted(set(ANY_NUMBER.findall(source.group(1) if source else "")))
    return keys, [key for key in keys if (project / "loc" / "state" / f"plan-{key}.md").is_file()]


def resumed_by(project: Path, plan: Path, user: Path) -> bool:
    """A cut `passed`: the plan is `open` already and the note still names this file."""
    if status_of(read(plan)) != "open":
        return False
    for key in notes_of(project, plan)[1]:
        mark = RESUMED.search(read(project / "loc" / "state" / f"plan-{key}.md"))
        if mark and mark.group(1) == relative(project, user):
            return True
    return False


def resolve(project: Path, number: str):
    """(user file, plan, key, note); plan, key and note are None for an ordinary answered file."""
    found = [path for path in sorted((project / "loc" / "inbox").glob(f"{number}-*.md")) if kind_of(path) == "user"]
    if len(found) != 1:
        raise Refused(f"no user file {number} in loc/inbox/" if not found else f"{len(found)} user files have the number {number}")
    user = found[0]
    if not answered(read(user)):
        raise Refused(f"{user.name} has no answer yet: record the user's words under ## Resolution first (core rule 8)")
    if problem := ownership_problem(user):
        raise Refused(problem)
    plan = failed_gate(project, user)
    if plan is None:
        return user, None, None, None
    if plan.name.split("-", 1)[0] in running(project):
        raise Refused(f"{plan.name} has a running state file: /masterskills:loc-orchestrate goes on with it")
    others = [path.name for path in sorted((project / "loc" / "inbox").glob("*.md")) if path != user
              and kind_of(path) == "user" and (source := SOURCE.search(read(path))) and plan.name in source.group(1)]
    if others:
        raise Refused(f"{plan.name} has more than one open user file: {user.name}, {', '.join(others)}; put the entries "
                      "and the answers into one")
    keys, notes = notes_of(project, plan)
    if not keys:
        raise Refused(f"{plan.name}: its Source names no input, so its note cannot be found")
    if len(notes) > 1:
        raise Refused(f"{plan.name}: more than one of its inputs has a note: {', '.join(notes)}")
    if not notes:
        raise Refused(f"no note loc/state/plan-{keys[0]}.md. An older version deleted it after a failed gate: write it with "
                      f"the line `# Planning note {keys[0]}` (the plan holds what was found) and run this again")
    return user, plan, notes[0], project / "loc" / "state" / f"plan-{notes[0]}.md"


def rounds_of(lines: list) -> int:
    """The last round the gate records, never above the limit; lines without a number count one each."""
    numbers = [int(number) for line in lines for number in ROUND.findall(line)]
    return min(max(numbers) if numbers else len(lines), LIMIT)


def next_action(rounds: int, user: str) -> str:
    start = f"correct the plan by the answer in {user}; no new research, no new plan number"
    if rounds >= LIMIT:
        return (f"{start}; then rerun the gate once: all {LIMIT} rounds are used, so there is no round {LIMIT + 1} and no "
                "fixing after it: `passed` or `failed`")
    word = " after the architect's word (Triage)" if rounds + 1 > ALONE else ""
    return f"{start}; then the gate goes on with round {rounds + 1}{word}"


def resume(project: Path, args) -> dict:
    user, plan, key, note = resolve(project, args.user)
    if plan is None:
        return {"same_plan": False, "key": args.user}
    lines, name, text = gate_rounds(read(plan)), relative(project, user), read(note)
    try:
        lost = lost_report.load(note)
    except ValueError as error:
        raise Refused(f"{note.name}: ## Lost reports cannot be read: {error}")
    mark = RESUMED.search(text)
    if not mark or mark.group(1) != name:
        text = RESUMED.sub("", STOPPED.sub("", text))
        head, _, rest = text.partition("\n")
        save(note, f"{head}\n\n**Resumed:** {name}, gate lines {len(lines)}\n\n{rest.lstrip()}")
    rounds = rounds_of(lines)
    return {"same_plan": True, "key": key, "plan": relative(project, plan), "note": relative(project, note), "user": name,
            "rounds": rounds, "gate": lines,
            "lost_reports": [{"task": r["task"], "role": r["role"], "status": r["status"], "attempts": len(r["attempts"])}
                             for r in lost],
            "next_action": next_action(rounds, name)}


def same_plan(project: Path, number: str) -> tuple:
    user, plan, key, note = resolve(project, number)
    if plan is None:
        raise Refused(f"{user.name} is about no plan with a failed gate")
    return user, plan, key, note


def passed(project: Path, args) -> dict:
    user, plan, key, note = same_plan(project, args.user)
    text, mark = read(plan), RESUMED.search(read(note))
    if not mark or mark.group(1) != relative(project, user):
        raise Refused(f"{note.name} records no resume by {user.name}: planning_resume.py resume --user {args.user} first")
    if len(gate_rounds(text)) <= int(mark.group(2)):
        raise Refused(f"{plan.name}: ## Plan gate has no gate line since the answer: run the gate, write its line, then this")
    result = check_plan.check(text)
    check_plan.check_review(text, result["issues"])
    check_plan.check_decisions(text, result["issues"])
    if issues := [issue["problem"] for issue in result["issues"] if not issue.get("format")]:
        raise Refused("; ".join(f"{plan.name}: {issue}" for issue in issues))
    today = date.today().isoformat()
    save(plan, with_status(text, "open"))
    done = project / "loc" / "inbox" / "done" / user.name
    line = f"→ plan {relative(project, plan)} passed its gate ({today})"
    answer = read(user).rstrip("\n")
    save(user, with_status(answer if answer.endswith(line) else f"{answer}\n{line}", f"closed {today}") + "\n")
    user.replace(done)
    save(note, RESUMED.sub("", read(note)))
    return {"key": key, "plan": relative(project, plan), "note": relative(project, note), "user": relative(project, done),
            "next_action": "write the documents (frame_draft.py apply), then close up as after any passed gate"}


def replaced(text: str, heading: str, body: str) -> str:
    """`text` with the lines under `heading` replaced."""
    start = re.search(rf"(?m)^{re.escape(heading)}[ \t]*\n", text)
    if not start:
        return text.rstrip("\n") + f"\n\n{heading}\n{body}\n"
    end = re.search(r"(?m)^## ", text[start.end():])
    tail = text[start.end() + end.start():] if end else ""
    return f"{text[:start.end()]}{body}\n" + (f"\n{tail}" if tail else "")


def body_of(text: str, heading: str) -> str:
    return leftover.COMMENT.sub("", leftover._section_text(text, heading)).strip()


def handed_back(text: str, entries: list) -> str:
    """The `user` file with the errors left now; what it said before stays, quoted."""
    earlier = f"Errors:\n{body_of(text, '## Errors')}\n\nAnswer:\n{body_of(text, '## Resolution')}"
    quoted = "\n".join(f"> {line}".rstrip() for line in earlier.split("\n"))
    block = f"{date.today().isoformat()}, the gate failed again after this answer:\n\n{quoted}"
    known = body_of(text, EARLIER)
    if known:
        text = replaced(text, EARLIER, f"{known}\n\n{block}")
    else:
        text = re.sub(r"(?m)^## Resolution[ \t]*$", lambda _: f"{EARLIER}\n{block}\n\n## Resolution", text, count=1)
    text = replaced(text, "## Errors", "\n".join(entries))
    return with_status(replaced(text, "## Resolution", WAITING), "open")


def failed(project: Path, args) -> dict:
    user, plan, key, note = same_plan(project, args.user)
    entries = [" ".join(text.split()) for text in args.text or [] if text.strip()]
    if not entries:
        raise Refused("failed needs --text for each issue left")
    if problems := [f"{entry[:60]}: {problem}" for entry in entries for problem in leftover.entry_problems(entry, "errors")]:
        raise Refused("; ".join(problems))
    waiting = user.with_name(f"{args.user}-U-{user.name.split('-', 1)[1]}")
    text = STOPPED.sub("", RESUMED.sub("", read(note)))
    head, _, rest = text.partition("\n")
    save(note, f"{head}\n\n**Stopped:** the answer in {relative(project, waiting)}\n\n{rest.lstrip()}")
    save(user, handed_back(read(user), [entry if entry.startswith("- ") else f"- {entry}" for entry in entries]))
    user.replace(waiting)
    if status_of(read(plan)) == "open":
        save(plan, with_status(read(plan), "open — gate failed"))
    return {"key": key, "plan": relative(project, plan), "note": relative(project, note), "user": relative(project, waiting),
            "next_action": f"`Status: done` with {relative(project, waiting)}: only its answer goes on with this plan"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["resume", "passed", "failed"])
    parser.add_argument("--user", required=True, metavar="NNN", help="the number of the plan's answered user file")
    parser.add_argument("--text", action="append", help="failed: one issue left, as an entry of leftover.py")
    parser.add_argument("--project", type=Path, default=Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()))
    args = parser.parse_args()
    if not re.fullmatch(r"\d{3,}", args.user):
        parser.error("--user takes the file's number, e.g. 031")
    if args.text and args.command != "failed":
        parser.error("--text belongs to failed")
    try:
        answer = {"ok": True, **{"resume": resume, "passed": passed, "failed": failed}[args.command](args.project.resolve(), args)}
    except Refused as refusal:
        answer = {"ok": False, "problems": [str(refusal)]}
    except OSError as error:
        answer = {"ok": False, "problems": [f"cannot be read or written: {error}"]}
    print(json.dumps(answer, ensure_ascii=False))
    return 0 if answer["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
