#!/usr/bin/env python3
"""What `loc-director` may do now, read from the files and the running sessions, never from memory.

    director_work.py status [--item "<item>"]...       the quicks, the current hot file, what can run and what waits
    director_work.py wait --quick NNN                  returns when no other session works on that quick any more
    director_work.py file-only --question NNN [--item "<item>"]...
    director_work.py asked --question NNN               the blocking prompt with this question was presented

`status` prints {"action", "quick", "quicks", "hot", "runnable", "resume", "held", "present", "waiting", "scopes",
"unplaced", "file_only"}. The items are
those of `--item`, in the `pm`'s order, or the open ones of `## Course` in loc/PRD.md. `action`:

- `wait`: another session works on `quick`; no planning or building starts meanwhile;
- `resume`: `quick` is unfinished and no other session works on it: `loc-debug` goes on with it before any other work;
- `escalate`: whether its session still runs cannot be read (`error` holds the raw reason): a question to the user;
- `ask`: `quick` waits for the answers to `questions`; standard work waits with it;
- `work`: no quick is left; the first of `runnable` is next (none: only what waits for the user is left).

A quick is `active` only while the session of its `**Owner:**` line, written by `quick_debug.py`, is in the list of
`claude agents --json`; the file alone proves nothing. In the session that asks, it is `paused` with
`"owner": "this session"`: only that session knows whether its own debugger still runs. The other statuses: `waiting`,
`complete` (its items are finished, the journal and `close` are left), `unknown`, and `first-next-course` when the course
is closed.

`held` names each item that waits, with the file it waits for and why: an unanswered question holds the item, and the
plans, its `**Source:**` names; an error waiting in a `U-user` file holds what names one of its related files, or its
overlap scope, outside `## Code context` and `## Out of scope`. A stuck file whose failing test is recorded elsewhere
with another signature counts the same way and is itself the first item.

A paused plan (its state file has `questions` or `waits_for_plan`) also holds a plan paused later, or not started, that
changes one of its files: what the paused plan changed and did not commit, and what its text names. The workflow's own
records do not count, except `loc/MEMORY.md`, `loc/PATTERNS.md` or `loc/TEST-PLAN.md` named in the `## Milestones` of
either plan. A plan with `waits_for_plan` waits until that plan is closed. `resume` names the paused plans and plannings
with an answer not applied yet; they come first in `runnable`. `present` names the questions to ask now with a blocking
prompt: nothing else can run and they were not asked since the last step. `waiting` names every question the course waits
for, asked or not. `scopes` lists the overlap scopes, for the match
only a reader can see; `unplaced` the questions whose Source names no work.

`file-only` writes `Delivery: file-only` into a question while independent work can run, and is refused otherwise: then
the question is asked at once. `asked` writes `Delivery: asked` in its place; the next step of the course (`course.py
next`) turns it back into `file-only`, so what is still unanswered is asked again when the work runs out again.

Prints JSON. Exit 1 with {"error"} when refused, 2 on a bad argument.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import course  # noqa: E402
import failure_signature  # noqa: E402
import leftover  # noqa: E402
import quick_debug  # noqa: E402
import snapshot  # noqa: E402
from inbox_summary import COMMENT, SOURCE, answered, read_title  # noqa: E402

FILE_ONLY = "Delivery: file-only"
ASKED = "Delivery: asked"
DELIVERY = re.compile(r"(?m)^Delivery:[ \t]*(file-only|asked)[ \t]*$")
MILESTONES = re.compile(r"(?ms)^## Milestones[ \t]*$.*?(?=^## |\Z)")
RECORDS = ("loc/MEMORY.md", "loc/PATTERNS.md", "loc/TEST-PLAN.md")  # every plan may write them as its record
OPEN_FILE = re.compile(r"(\d{3,})-(U-)?([a-z]+)-")
NAMED = re.compile(r"(?:\b(?:plan|quick|question|stuck|brainstorm|deferred|review|loc-planning|loc-orchestrate|loc-debug)\s+(\d{3,})\b"
                   r"|(?<![\w-])(\d{3,})-(?:U-)?[a-z]+-)", re.I)
UNREAD_PARTS = re.compile(r"(?ms)^## (?:Code context|Out of scope|Not defended against)[ \t]*$.*?(?=^## |\Z)")
PATH_LIKE = re.compile(r"(?<![\w/.-])[\w.-]+(?:/[\w.-]+)*\.[A-Za-z]\w{0,5}\b")
INTERVAL = 15  # seconds between two looks at the running sessions


def numbers(text: str) -> set:
    """The inbox numbers a text names: `plan 084`, `loc/inbox/091-stuck-x.md`."""
    return {a or b for a, b in NAMED.findall(text)}


def text_of(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig", errors="replace").replace("\r\n", "\n")


def source_of(text: str) -> str:
    match = SOURCE.search(text)
    return COMMENT.sub("", match.group(1)).strip() if match else ""


def inbox(project: Path) -> list:
    """(path, number, has U, type) of each open file."""
    found = []
    for path in sorted((project / "loc" / "inbox").glob("*.md")):
        if match := OPEN_FILE.match(path.name):
            found.append((path, match[1], bool(match[2]), match[3]))
    return found


def name(project: Path, path: Path) -> str:
    return path.relative_to(project).as_posix()


# --- the quicks -------------------------------------------------------------------------------------------------------

def sessions() -> tuple:
    """(ids of the sessions running on this computer, None), or (None, why that cannot be read)."""
    program = os.environ.get("CLAUDE_CODE_EXECPATH") or shutil.which("claude")
    if not program:
        return None, "`claude` was not found, so the running sessions cannot be listed"
    try:
        result = subprocess.run([program, "agents", "--json"], capture_output=True, text=True, encoding="utf-8",
                                errors="replace", stdin=subprocess.DEVNULL, timeout=5)
        if result.returncode:
            return None, f"claude agents --json: exit {result.returncode}: {(result.stderr or result.stdout).strip()}"
        return {entry["sessionId"] for entry in json.loads(result.stdout) if entry.get("sessionId")}, None
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError) as error:
        return None, f"claude agents --json: {error}"


def quick_status(project: Path, path: Path, running) -> dict:
    """One quick; `running` gives the running sessions and is called only when an owner must be looked up."""
    quick = quick_debug.Quick(project, path)
    state = quick.answer()
    found = {"file": name(project, path), "number": quick_debug.number_of(path), "status": "paused", "owner": None,
             "next_action": state["next_action"], "questions": state["questions"]}
    owner = quick_debug.owner_of(quick)
    if owner and owner == os.environ.get("CLAUDE_CODE_SESSION_ID"):
        found["owner"] = "this session"
    elif owner:
        found["owner"] = owner
        alive, error = running()
        if error:
            return {**found, "status": "unknown", "error": error}
        if owner in alive:
            return {**found, "status": "active"}
        found["owner"] = None
    if state["state"] == "complete":
        found["status"] = "complete"
    elif state["state"] == "waiting" and not any(taken_up(project, number) for number in state["questions"]):
        found["status"] = "waiting"
    return found


def taken_up(project: Path, number: str) -> bool:
    """The question has its answer: the quick goes on with it."""
    path = quick_debug.inbox_file(project, number, "question")
    return bool(path) and answered(text_of(path))


def quicks(project: Path) -> list:
    seen = []

    def running():
        if not seen:
            seen.append(sessions())
        return seen[0]

    return [quick_status(project, path, running) for path in quick_debug.quicks(project)]


def quick_action(found: list) -> tuple:
    """(action, the quick it is about)."""
    for status, action in (("active", "wait"), ("unknown", "escalate"), ("paused", "resume"), ("complete", "resume"),
                           ("waiting", "ask")):
        if quick := next((entry for entry in found if entry["status"] == status), None):
            return action, quick
    return "work", None


# --- the items --------------------------------------------------------------------------------------------------------

def section(project: Path) -> list:
    path = project / "loc" / "PRD.md"
    return (course.split(text_of(path))[1] or []) if path.is_file() else []


def open_items(lines: list) -> list:
    found = [match for match in map(course.ITEM.match, lines) if match and match["mark"] == " "]
    return [re.split(r" — (?:agreed|from )", match["text"])[0] for match in found]


def questions(project: Path) -> list:
    """Every unanswered question: its file, number, title and Source."""
    found = []
    for path, number, _, kind in inbox(project):
        if kind == "question" and not answered(text := text_of(path)):
            delivery = DELIVERY.search(text)
            created = course.CREATED.search(text)
            found.append({"file": name(project, path), "number": number, "title": read_title(path),
                          "source": source_of(text), "created": created[1] if created else "",
                          "file_only": bool(delivery) and delivery[1] == "file-only",
                          "asked": bool(delivery) and delivery[1] == "asked"})
    return found


def paths_in(text: str) -> set:
    return {match.removeprefix("./") for match in PATH_LIKE.findall(text.replace("\\", "/"))}


def errors(project: Path) -> list:
    """What holds other work back: each error waiting for the user, and a known test that now fails in another way."""
    found, seen = [], {}
    for path, number, is_u, kind in inbox(project):
        text = text_of(path)
        waits = kind == "user" and (is_u or not answered(text))
        if not waits and kind not in ("user", "stuck"):
            continue
        records, rest = failure_signature.records_in(text)
        entries = [{"files": paths_in(f"{r.get('related_files', '')} {r.get('test_path', '')}"),
                    "scope": r.get("overlap_scope", "").strip(), "test": r["test"], "signature": r.get("signature")}
                   for r in records]
        if waits:  # an entry without a record: the files it names
            part = leftover._section_text(rest, "## Errors")
            entries += [{"files": paths_in(entry), "scope": "", "test": None, "signature": None}
                        for entry in leftover._clean_entries(part)]
        for entry in entries:
            entry.update(file=name(project, path), number=number, waits=waits, changed=False)
            if entry["test"]:
                seen.setdefault(entry["test"], set()).add(entry["signature"])
            found.append(entry)
    for entry in found:
        entry["changed"] = bool(entry["test"]) and len(seen[entry["test"]]) > 1
    return [entry for entry in found if entry["waits"] or entry["changed"]]


def item_file(project: Path, item: str):
    """The open file of an item: `plan 084` is the plan, `loc/inbox/091-stuck-x.md` that file."""
    wanted = numbers(item)
    files = [entry for entry in inbox(project) if entry[1] in wanted]
    exact = [entry for entry in files if entry[0].name in item]
    plans = [entry for entry in files if entry[3] == "plan"]
    chosen = (exact or plans or files or [None])[0]
    return chosen[0] if chosen else None


# --- paused plans -----------------------------------------------------------------------------------------------------

def run_state(project: Path, number: str) -> dict:
    """The state file of a plan whose run began and is not over, or {}."""
    try:
        data = json.loads((project / "loc" / "state" / f"{number}.json").read_text(encoding="utf-8-sig"))
        begun = data.get("phase") not in (None, "done") and any(m.get("start") for m in data["milestones"])
        return data if begun else {}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def changed_files(project: Path, start: str) -> set:
    """What changed since the snapshot `start` and is not committed; empty when git cannot say."""
    try:
        now = snapshot.snapshot(project)
        names = [set(snapshot.git(["-c", "core.quotePath=false", "diff", "--name-only", "--no-renames", revision, now],
                                  project).splitlines()) for revision in (start, "HEAD")]
        return names[0] & names[1]
    except (RuntimeError, OSError):
        return set()


def own_files(text: str) -> set:
    """The files a plan's text says it works on, without the workflow's own records."""
    return {path for path in paths_in(UNREAD_PARTS.sub("", COMMENT.sub("", text))) if not path.startswith("loc/")
            } | ({"loc/PRD.md"} & paths_in("\n".join(MILESTONES.findall(text))))


def tasks_on_records(text: str) -> set:
    return set(RECORDS) & paths_in(COMMENT.sub("", "\n".join(MILESTONES.findall(text))))


def paused_plans(project: Path) -> list:
    """The plans whose run waits for an answer or for another plan, the one paused first at the head."""
    found = []
    for path, number, _, kind in inbox(project):
        state = run_state(project, number) if kind == "plan" else {}
        if not (state.get("questions") or state.get("waits_for_plan")):
            continue
        text = text_of(path)
        start = next((m["start"] for m in state["milestones"] if m.get("start")), "")
        changed = {file for file in changed_files(project, start) if not file.startswith("loc/")}
        found.append({"file": name(project, path), "number": number, "updated": str(state.get("updated")),
                      "waits_for": numbers(str(state.get("waits_for_plan") or "")),
                      "files": own_files(text) | changed, "records": tasks_on_records(text)})
    return sorted(found, key=lambda plan: (plan["updated"], plan["number"]))


def held_by_plan(path: Path, number: str, paused: list):
    """(file, reason): the paused plan this plan must let finish first, or None."""
    me = next((plan for plan in paused if plan["number"] == number), None)
    for other in (me or {}).get("waits_for", ()):
        if open_ := next((p.name for p in path.parent.glob(f"{other}-plan-*.md")), None):
            return f"loc/inbox/{open_}", "changes its files; it goes first"
    text = text_of(path)
    files, records = (me["files"], me["records"]) if me else (own_files(text), tasks_on_records(text))
    for plan in paused:
        if plan is me:
            return None  # the plans after this one were paused later
        if number in plan["waits_for"]:
            continue
        if shared := sorted(plan["files"] & files | plan["records"] | records):
            return plan["file"], f"a paused plan; both change {', '.join(shared)}"
    return None


def answers_for(project: Path, item: str, path) -> list:
    """The answered questions of a paused plan or planning that its run has not applied yet."""
    if not path:
        return []
    number = path.name.split("-", 1)[0]
    if "-plan-" in path.name:
        state = run_state(project, number)
        if not state:
            return []
        listed = {n for q in state.get("questions") or [] if isinstance(q, dict) for n in numbers(str(q.get("file")))}
    elif (project / "loc" / "state" / f"plan-{number}.md").is_file():
        listed = set()
    else:
        return []
    return [name(project, file) for file, its, is_u, kind in inbox(project) if kind == "question" and not is_u
            and answered(text := text_of(file)) and (its in listed or number in numbers(source_of(text)))]


def why_held(item: str, path, asked: list, failing: list):
    """(file, reason) of what the item waits for, or None."""
    text = text_of(path) if path else ""
    own = numbers(item) | ({path.name.split("-", 1)[0]} if path else set())
    family = own | (numbers(source_of(text)) if path and "-plan-" in path.name else set())
    for question in asked:
        named = numbers(question["source"]) | {question["number"]}
        if named & family:
            return question["file"], "waits for the answer"
        if named == {question["number"]} and re.match(r"(?:PRD|Pick):", question["title"]):
            return question["file"], "its Source names no input: it may be about this one"
    work = UNREAD_PARTS.sub("", COMMENT.sub("", text)).replace("\\", "/")
    named_files = paths_in(work)
    mine = {error["test"] for error in failing if error["number"] in own and error["changed"]}
    for error in failing:
        if error["number"] in own or error["test"] in mine:  # its test fails in a new way: the old record is not this one
            continue
        if shared := sorted(error["files"] & named_files):
            return error["file"], f"touches {', '.join(shared)}"
        if error["scope"] and error["scope"].lower() in work.lower():
            return error["file"], f"touches {error['scope']}"
    return None


def sort_items(project: Path, items: list) -> dict:
    asked, failing = questions(project), errors(project)
    changed = {entry["number"] for entry in failing if entry["changed"] and not entry["waits"]}
    runnable, held, resume = [], [], []
    paused = paused_plans(project)
    for item in items:
        path = item_file(project, item)
        number = path.name.split("-", 1)[0] if path else ""
        if path and re.match(r"\d+-U-", path.name):
            held.append({"item": item, "by": name(project, path), "why": "waits for the user"})
        elif path and "-plan-" in path.name and (reason := held_by_plan(path, number, paused)):
            held.append({"item": item, "by": reason[0], "why": reason[1]})
        elif ready := answers_for(project, item, path):
            resume.append({"item": item, "answers": ready})
            runnable.append(item)
        elif reason := why_held(item, path, asked, failing):
            held.append({"item": item, "by": reason[0], "why": reason[1]})
        else:
            runnable.append(item)
    first = {entry["item"] for entry in resume}
    runnable.sort(key=lambda item: (item not in first, not numbers(item) & changed))  # stable: the pm's order stays
    agreed = course.fields(section(project)).get("Agreed", "")[:16]
    holding = {entry["by"] for entry in held}
    waiting = [q for q in asked if q["file"] in holding
               or ((q["file_only"] or q["asked"]) and agreed and q["created"] >= agreed)]
    return {"runnable": runnable, "resume": resume, "held": held,
            "present": [] if runnable else [q["file"] for q in waiting if not q["asked"]],
            "waiting": [q["file"] for q in waiting],
            "scopes": [{"file": e["file"], "scope": e["scope"]} for e in failing if e["scope"]],
            "unplaced": [q["file"] for q in asked if not numbers(q["source"])],
            "file_only": [q["file"] for q in asked if q["file_only"]]}


def status(project: Path, items: list = None) -> dict:
    lines = section(project)
    found = quicks(project)
    action, quick = quick_action(found)
    if quick and action == "resume" and lines and not course.is_open(lines):
        quick["status"] = "first-next-course" if quick["status"] == "paused" else quick["status"]
    result = {"action": action, "quick": quick["file"] if quick else None, "quicks": found,
              **sort_items(project, items or open_items(lines))}
    if action == "escalate":
        result["error"] = quick["error"]
    if action == "ask":
        result["questions"] = quick["questions"]
        mine = [q for q in questions(project) if q["number"] in quick["questions"]]
        result["present"] = [q["file"] for q in mine if not q["asked"]]
        result["waiting"] += [q["file"] for q in mine if q["file"] not in result["waiting"]]
    elif action != "work":
        result["present"] = []
    if action != "work":
        result["held"] = [{"item": item, "by": quick["file"], "why": "a quick run comes first"}
                          for item in result["runnable"]] + result["held"]
        result["runnable"] = []
    following = course.fields(lines).get("Next", "")
    started = "" if following.startswith(course.OPEN) else following
    hot = item_file(project, started) if started else None
    if not hot and result["runnable"]:
        hot = item_file(project, result["runnable"][0])
    result["hot"] = quick["file"] if quick else name(project, hot) if hot else None
    return result


# --- the end of a course ----------------------------------------------------------------------------------------------

def unfinished(project: Path) -> list:
    """What forbids an ordinary end: a quick that can go on, and a file of this course handed over without its facts."""
    found = [f"{entry['file']} is unfinished ({entry['status']}): {entry['next_action']}" for entry in quicks(project)
             if entry["status"] != "waiting"]
    agreed = course.fields(section(project)).get("Agreed", "")[:16]
    for path, _, _, kind in inbox(project):
        created = course.CREATED.search(text_of(path)) if kind in ("user", "stuck") else None
        if created and agreed and created[1] >= agreed and (problems := leftover.validate_handoff(path)):
            found.append(f"{name(project, path)} is no complete handoff: {'; '.join(problems)}")
    return found


# --- commands ---------------------------------------------------------------------------------------------------------

def wait(project: Path, number: int) -> dict:
    while True:
        entry = next((q for q in quicks(project) if int(q["number"]) == number), None)
        if not entry or entry["status"] != "active":
            return {"quick": entry["file"] if entry else None, "status": entry["status"] if entry else "closed"}
        time.sleep(INTERVAL)


def deliver(path: Path, line: str) -> None:
    """Write how the question reaches the user, in place of what the file says now."""
    text = text_of(path)
    if DELIVERY.search(text):
        new = DELIVERY.sub(line, text, count=1)
    else:
        head = re.search(r"(?m)^\*\*(?:Recommended by|Source):\*\*[^\n]*\n(?!\*\*)", text)
        if not head:
            raise quick_debug.Refused(f"{path.name} has no **Source:** line")
        new = f"{text[:head.end()]}{line}\n{text[head.end():]}"
    if new != text:
        quick_debug.write(path, new)


def asked_now(project: Path, number: int) -> dict:
    question = next((q for q in questions(project) if int(q["number"]) == number), None)
    if not question:
        raise quick_debug.Refused(f"no unanswered question {number} in loc/inbox/")
    deliver(project / question["file"], ASKED)
    return {"question": question["file"], "delivery": "asked"}


def put_aside_again(project: Path) -> None:
    """A step starts: what was asked and is not answered yet is asked again when the work runs out."""
    for question in questions(project):
        if question["asked"]:
            deliver(project / question["file"], FILE_ONLY)


def file_only(project: Path, number: int, items: list) -> dict:
    question = next((q for q in questions(project) if int(q["number"]) == number), None)
    if not question:
        raise quick_debug.Refused(f"no unanswered question {number} in loc/inbox/")
    now = status(project, items)
    if not now["runnable"]:
        raise quick_debug.Refused("no independent work can run: ask the question now, with a blocking prompt")
    deliver(project / question["file"], FILE_ONLY)
    return {"question": question["file"], "delivery": "file-only", "next": now["runnable"][0]}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--project", type=Path, default=Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()))
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("status").add_argument("--item", action="append", default=[])
    commands.add_parser("wait").add_argument("--quick", type=int, required=True, metavar="NNN")
    only = commands.add_parser("file-only")
    only.add_argument("--question", type=int, required=True, metavar="NNN")
    only.add_argument("--item", action="append", default=[])
    commands.add_parser("asked").add_argument("--question", type=int, required=True, metavar="NNN")
    args = parser.parse_args()
    project = args.project.resolve()
    try:
        if args.command == "status":
            result = status(project, args.item)
        elif args.command == "wait":
            result = wait(project, args.quick)
        elif args.command == "asked":
            result = asked_now(project, args.question)
        else:
            result = file_only(project, args.question, args.item)
    except quick_debug.Refused as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False))
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
