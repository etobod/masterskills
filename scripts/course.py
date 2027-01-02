#!/usr/bin/env python3
"""The director's course: what the user agreed, kept in loc/PRD.md `## Course`.

The section holds only the current state, so a run cut by Esc or a crash
resumes from it:

    ## Course
    **State:** open | stopping — <reason> | closed <time> — <reason>
    **Agreed:** <time> — <the user's words>
    **Limit:** goal | none | until <YYYY-MM-DD HH:MM>
    **Steps:** <n> of <cap>   (items finished through loc-planning, loc-orchestrate or loc-debug)
    **Next:** <the next step, written before it starts; `done` sets it to the first open item>
    **Last report to the user:** <time>
    - [ ] plan 084 — agreed
    - [x] plan 091 — from loc/inbox/091-stuck-x.md (plan 084) — done <time>

Commands (times come from the clock, never from the model):

    start --limit <goal|none|"until YYYY-MM-DD HH:MM"> --agreed "<words>" [--item "<item>"]... [--cap <n>]
    next --text "<step>"            (prints a banner line; refused past the cap or the time, a started step may go on)
    add --item "<item>" --source "<the file or plan it comes from>"
    done --item "<item>"            (counts a step when the item was worked on)
    pause --item "<item>"           (its step stopped and waits for an answer or for another plan; the item stays open)
    stop --reason "<why>" [--user] [--ended]
    status [--mark]

`status` prints Markdown in fixed sections built from the course, loc/MEMORY.md
and loc/inbox/ since the last report; `--mark` then moves the last report to now.
`stop` first lets the started step finish: the state becomes `stopping`, no new step starts, and `stop` again after
`done` closes the course. `--ended`: that step is over without being done (it waits for the user). It is refused while a
quick can go on, a file of the course is no complete handoff or a question of the course waits for its answer
(`director_work.py`; the course waits with it), except at a reached limit or with
`--user`, the user's own stop; the quick is then `Next`, the first item of the next course.
`pause` counts no step, and going on with a paused item after its answer is no new step: the step cap does not stop it.
`next` puts the questions asked and not answered aside again (`Delivery: file-only`).
The other commands print JSON {"course": [<section lines>]}; `next` adds "banner". Exit 1 when the
course is missing, an item is a stuck file the user did not approve (`stuck_list.py`), already open (start) or has no such item; 2 on a bad argument.
"""

import argparse
import datetime
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stuck_list  # noqa: E402

CAP = 10  # steps beyond the agreed items
OPEN = "the first open item"
FIELD = re.compile(r"^\*\*(?P<name>[^*]+):\*\*\s*(?P<value>.*?)\s*$")
UNTIL = re.compile(r"^until (\d{4}-\d{2}-\d{2} \d{2}:\d{2})$")
STEPS = re.compile(r"^(\d+) of (\d+)$")
STEP = re.compile(r"loc-(?:orchestrate|planning|debug)\s+\S+")
ITEM = re.compile(r"^- \[(?P<mark>[ x])\] (?P<text>.+?)(?: — done (?P<done>\d{4}-\d{2}-\d{2} \d{2}:\d{2}))?$")
ENTRY = re.compile(r"^## (\d{4}-\d{2}-\d{2} \d{2}:\d{2}) — \[([^\]]+)\] (.+?)\s*$")
RULING = re.compile(r"\(architect, (\d{4}-\d{2}-\d{2})\)")
DECISION = re.compile(r"^- (D-\d+):.*\((\d{4}-\d{2}-\d{2})\)\s*$")
CREATED = re.compile(r"^\*\*Created:\*\*\s*(\d{4}-\d{2}-\d{2} \d{2}:\d{2})", re.MULTILINE)
TIME = "%Y-%m-%d %H:%M"


def now() -> str:
    return datetime.datetime.now().strftime(TIME)


def split(text: str):
    """(before, section lines, after) of `## Course`; section is None when there is none."""
    lines = text.splitlines()
    for start, line in enumerate(lines):
        if line.strip() == "## Course":
            end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
            return lines[:start], lines[start + 1:end], lines[end:]
    return lines, None, []


def join(before: list, section: list, after: list) -> str:
    while before and not before[-1].strip():
        before = before[:-1]
    body = [*before, "", "## Course", *section]
    if after:
        body += ["", *after]
    return "\n".join(body).rstrip("\n") + "\n"


def fields(section) -> dict:
    found = {}
    for line in section or []:
        match = FIELD.match(line)
        if match:
            found[match["name"]] = match["value"]
    return found


def set_field(section: list, name: str, value: str) -> list:
    return [f"**{name}:** {value}" if (FIELD.match(line) and FIELD.match(line)["name"] == name) else line
            for line in section]


def is_open(section) -> bool:
    state = fields(section).get("State", "")
    return state == "open" or state.startswith("stopping")


def read(project: Path):
    path = project / "loc" / "PRD.md"
    return path, split(path.read_text(encoding="utf-8"))


def step(text: str) -> str:
    found = STEP.search(text)
    return found.group(0) if found else text.strip()


def started(section: list) -> str:
    """The step now going on, or "" when none is."""
    following = fields(section).get("Next", "")
    return "" if following.startswith(OPEN) else following


def reached(section: list):
    """The limit of the course that is reached: "time limit", "step cap" or None."""
    info = fields(section)
    until, steps = UNTIL.match(info.get("Limit", "")), STEPS.match(info.get("Steps", ""))
    if until and datetime.datetime.now() >= datetime.datetime.strptime(until[1], TIME):
        return "time limit"
    return "step cap" if steps and int(steps[1]) >= int(steps[2]) else None


def resumes(project: Path, text: str) -> bool:
    """Whether the step goes on with a paused plan or planning whose answer is there."""
    import director_work  # it reads the course through this module
    named = set(re.findall(r"\d{3,}", step(text)))
    return any(named & director_work.numbers(entry["item"]) for entry in director_work.status(project)["resume"])


def next_step(section: list, text: str, resuming: bool = False) -> list:
    """Write the next step. A reached limit or a stop refuses every new one; the started one may resume, and
    the step cap does not stop a paused one. `done` counts the steps, so writing one costs nothing."""
    info = fields(section)
    if not started(section) or step(started(section)) != step(text):
        limit = reached(section)
        if limit == "step cap" and resuming:
            limit = None
        problem = (f"time limit reached ({info['Limit'].removeprefix('until ')})" if limit == "time limit"
                   else f"step cap reached ({info['Steps']})" if limit
                   else "the course is stopping" if info.get("State", "").startswith("stopping") else None)
        if problem:
            print(json.dumps({"error": f"{problem}: start no new step, check the stop rules"}))
            return None
    return set_field(section, "Next", text)


def banner(section: list, text: str, ended: str) -> str:
    """One line the user sees between two steps: what ended, what starts, the steps done."""
    info = fields(section)
    if ended.startswith(OPEN):
        finished = [m for m in map(ITEM.match, section) if m and m["mark"] == "x" and m["done"]]
        ended = max(finished, key=lambda m: m["done"])["text"].split(" — ")[0] if finished else ""
    parts = [f"ended: {ended}"] if ended else []
    parts.append(f"starting: {text}")
    if STEPS.match(info.get("Steps", "")):
        parts.append(f"steps {info['Steps']}")
    return f"-------- {' | '.join(parts)} --------"


def check_limit(value: str) -> bool:
    if value in ("goal", "none"):
        return True
    match = UNTIL.match(value)
    if not match:
        return False
    try:
        datetime.datetime.strptime(match[1], TIME)
    except ValueError:
        return False
    return True


def unapproved(project: Path, items: list) -> bool:
    """A stuck file is an item only with the user's words, or as the first plan of a Triage `plan`."""
    for item in items:
        for match in stuck_list.STUCK.finditer(item):
            path = stuck_list.find(project, match.group(1))
            if path and not stuck_list.may_plan(path.read_text(encoding="utf-8", errors="replace")):
                print(json.dumps({"error": f"{path.name} is not approved by the user: show stuck_list.py, then "
                                  "`stuck_list.py --approve <NNN>` or `--let-go <NNN>` with their words"}))
                return True
    return False


def start(project: Path, args) -> int:
    if unapproved(project, args.item):
        return 1
    path, (before, section, after) = read(project)
    if is_open(section):
        print(json.dumps({"error": "a course is already open: stop it first"}))
        return 1
    stamp = now()
    new = ["**State:** open", f"**Agreed:** {stamp} — {args.agreed}", f"**Limit:** {args.limit}",
           f"**Steps:** 0 of {len(args.item) + CAP if args.cap is None else args.cap}", "**Next:** the first open item",
           f"**Last report to the user:** {stamp}", *[f"- [ ] {item} — agreed" for item in args.item]]
    path.write_text(join(before, new, after), encoding="utf-8")
    print(json.dumps({"course": new}))
    return 0


def change(project: Path, edit, extra=None) -> int:
    path, (before, section, after) = read(project)
    if not fields(section).get("State"):
        print(json.dumps({"error": "loc/PRD.md has no ## Course"}))
        return 1
    new = edit(section)
    if new is None:
        return 1
    path.write_text(join(before, new, after), encoding="utf-8")
    print(json.dumps({**(extra(section) if extra else {}), "course": new}))
    return 0


def add(section: list, item: str, source: str) -> list:
    return [*section, f"- [ ] {item} — from {source}"]


def done(section: list, item: str):
    for index, line in enumerate(section):
        match = ITEM.match(line)
        if match and match["mark"] == " " and (match["text"] == item or match["text"].startswith(f"{item} — ")):
            section = [*section[:index], f"- [x] {match['text']} — done {now()}", *section[index + 1:]]
            steps = STEPS.match(fields(section).get("Steps", ""))
            if steps and STEP.search(started(section)):  # an item only let go was never worked on
                section = set_field(section, "Steps", f"{int(steps[1]) + 1} of {steps[2]}")
            # The step that just ended is no longer next: a resumed session must not run it again.
            left = [m["text"] for m in map(ITEM.match, section) if m and m["mark"] == " "]
            return set_field(section, "Next", f"{OPEN}: {left[0]}" if left else OPEN)
    print(json.dumps({"error": f"no open item {item!r} in ## Course"}))
    return None


def pause(section: list, item: str):
    """The step of the item is over for now: it waits, and the course is free for other work."""
    found = [m["text"] for m in map(ITEM.match, section) if m and m["mark"] == " "
             and (m["text"] == item or m["text"].startswith(f"{item} — "))]
    if not found:
        print(json.dumps({"error": f"no open item {item!r} in ## Course"}))
        return None
    return set_field(section, "Next", OPEN)


def close(project: Path, section: list, reason: str) -> list:
    """The course closed; an unfinished quick is written down as what the next course begins with."""
    import director_work  # it reads the course through this module
    left = next((q for q in director_work.quicks(project) if q["status"] != "waiting"), None)
    if left:
        section = set_field(section, "Next", f"loc-debug {left['number']} — unfinished, first in the next course")
    return set_field(section, "State", f"closed {now()} — {reason}")


def stop(project: Path, section: list, args):
    import director_work
    stopping = fields(section).get("State", "").startswith("stopping")
    if not (args.user or stopping or reached(section)) and (left := director_work.unfinished(project)):
        print(json.dumps({"error": f"not the end yet: {'; '.join(left)}"}, ensure_ascii=False))
        return None
    if not (args.user or stopping or reached(section)) and (waiting := director_work.status(project)["waiting"]):
        print(json.dumps({"error": f"not the end yet: {', '.join(waiting)} waits for the answer: ask it with a blocking "
                          "prompt (`director_work.py status`: `present`), and the course waits open"}, ensure_ascii=False))
        return None
    if STEP.search(started(section)) and not args.ended:
        return set_field(section, "State", f"stopping — {args.reason}")
    return close(project, section, args.reason)


def since(value: str, last: str) -> bool:
    return value >= last


def quick_lines(project: Path) -> list:
    """The current hot file, every quick with its status, and every question of the course that waits for the user."""
    import director_work
    work = director_work.status(project)
    lines = ["", "## Hot file", *([f"- `{work['hot']}`"] if work["hot"] else []), "", "## Quick runs"]
    lines += [f"- `{q['file']}` — {q['status']}: {q['next_action']}" for q in work["quicks"]]
    return [*lines, "", "## Pending questions",
            *[f"- `{file}`" for file in dict.fromkeys([*work["waiting"], *work["file_only"]])]]


def status(project: Path, mark: bool) -> int:
    path = project / "loc" / "PRD.md"
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    before, section, after = split(text)
    info = fields(section)
    if not info.get("State"):
        print("No course in loc/PRD.md: /masterskills:loc-director agrees one.")
        return 0
    last = info.get("Last report to the user", "")
    day = last[:10]
    out = [f"# Course — {info['State']}", f"Agreed: {info.get('Agreed', '')}",
           f"Limit: {info.get('Limit', '')} · steps {info.get('Steps', '')}", "", f"## Done since {last}"]

    items = [ITEM.match(line) for line in section]
    items = [m for m in items if m]
    out += [f"- {m['text']} ({m['done']})" for m in items if m["mark"] == "x" and m["done"] and since(m["done"], last)]
    memory = project / "loc" / "MEMORY.md"
    if memory.is_file():
        for line in memory.read_text(encoding="utf-8").splitlines():
            match = ENTRY.match(line)
            if match and since(match[1], last):
                out.append(f"- [{match[2]}] {match[3]} ({match[1]})")
    inbox = project / "loc" / "inbox"
    for file in sorted((inbox / "done").glob("*.md")):
        moved = datetime.datetime.fromtimestamp(file.stat().st_mtime).strftime(TIME)
        if since(moved, last):
            out.append(f"- closed `loc/inbox/done/{file.name}` ({moved})")

    out += ["", "## In progress", f"- Next: {info.get('Next', '')}"]
    out += [f"- [ ] {m['text']}" for m in items if m["mark"] == " "]

    out += quick_lines(project)

    out += ["", "## Decisions"]
    for line in text.splitlines():
        match = DECISION.match(line)
        if match and match[2] >= day:
            out.append(f"{line.strip()} (loc/PRD.md)")
    files = [path, *sorted(inbox.glob("*.md")), *sorted((inbox / "done").glob("*.md"))]
    for file in files:
        if not file.is_file():
            continue
        for line in file.read_text(encoding="utf-8").splitlines():
            match = RULING.search(line)
            if match and match[1] >= day and not DECISION.match(line):
                out.append(f"- {line.strip().lstrip('- ')} ({file.relative_to(project).as_posix()})")

    open_files = sorted([*inbox.glob("*.md"), *inbox.glob("*-checks.html")])
    out += ["", "## For you"]
    out += [f"- `loc/inbox/{f.name}`" for f in open_files if re.match(r"^\d{3,}-U-", f.name)]
    out += ["", "## New in the inbox"]
    for file in open_files:
        if re.match(r"^\d{3,}-U-", file.name):
            continue
        created = CREATED.search(file.read_text(encoding="utf-8"))
        if created and since(created[1], last):
            out.append(f"- `loc/inbox/{file.name}` ({created[1]})")
    # A heading followed by nothing gets "- none", so every section reads the same.
    shown = []
    for index, line in enumerate(out):
        shown.append(line)
        if line.startswith("## ") and (index + 1 == len(out) or not out[index + 1]):
            shown.append("- none")
    print("\n".join(shown))

    if mark:
        path.write_text(join(before, set_field(section, "Last report to the user", now()), after), encoding="utf-8")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--project", type=Path, default=Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()),
                        help="project root (default: $CLAUDE_PROJECT_DIR, then the current directory)")
    commands = parser.add_subparsers(dest="command", required=True)
    begin = commands.add_parser("start")
    begin.add_argument("--limit", required=True)
    begin.add_argument("--agreed", required=True)
    begin.add_argument("--item", action="append", default=[])
    begin.add_argument("--cap", type=int, help="steps at most; default: the agreed items + 10")
    commands.add_parser("next").add_argument("--text", required=True)
    extra = commands.add_parser("add")
    extra.add_argument("--item", required=True)
    extra.add_argument("--source", required=True, help="the file or plan the item comes from; never your own idea")
    commands.add_parser("done").add_argument("--item", required=True)
    commands.add_parser("pause").add_argument("--item", required=True)
    end = commands.add_parser("stop")
    end.add_argument("--reason", required=True)
    end.add_argument("--user", action="store_true", help="the user said stop")
    end.add_argument("--ended", action="store_true", help="the started step is over, not done")
    commands.add_parser("status").add_argument("--mark", action="store_true")
    for sub in commands.choices.values():
        sub.add_argument("--project", type=Path, default=argparse.SUPPRESS)
    args = parser.parse_args()
    project = args.project

    if args.command == "status":
        return status(project, args.mark)
    if not (project / "loc" / "PRD.md").is_file():
        print(json.dumps({"error": "no loc/PRD.md"}))
        return 1
    if args.command == "start":
        if not check_limit(args.limit):
            parser.error('--limit: goal, none or "until YYYY-MM-DD HH:MM"')
        return start(project, args)
    if args.command == "next":
        resuming = resumes(project, args.text)
        code = change(project, lambda s: next_step(s, args.text, resuming), lambda s: {
            "banner": banner(next_step(s, args.text, resuming), args.text, fields(s).get("Next", ""))})
        if code == 0:
            import director_work
            director_work.put_aside_again(project)
        return code
    if args.command == "add":
        if unapproved(project, [args.item]):
            return 1
        return change(project, lambda s: add(s, args.item, args.source))
    if args.command == "done":
        return change(project, lambda s: done(s, args.item))
    if args.command == "pause":
        return change(project, lambda s: pause(s, args.item))
    return change(project, lambda s: stop(project, s, args))


if __name__ == "__main__":
    sys.exit(main())
