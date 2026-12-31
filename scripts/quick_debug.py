#!/usr/bin/env python3
"""The working plan of one `loc-debug` run: `loc/inbox/NNN-quick-<slug>.md`.

One run carries the user's whole report. The file holds the report word for word and every matter as an item `Q-NN`, so
a cut run goes on from it and repeats nothing.

    quick_debug.py start --slug "<few words>" --title "<title>" --report-file loc/tmp/report.md [--declined "<words>"]
    quick_debug.py start --slug … --title … --question NNN     the answer asks for separate work: a quick of its own
    quick_debug.py item --quick NNN --add "<what is wrong>" [--related] [--<field> "<value>" …]
    quick_debug.py item --quick NNN --id Q-01 --<field> "<value>" … [--status <status>] [--next "<exact next action>"]
    quick_debug.py try --quick NNN --id Q-01 --text "<hypothesis; its check; the result>" [--architect "continue: <how>"]
    quick_debug.py try --quick NNN --id Q-01 --architect "stuck: <why>"
    quick_debug.py plan --quick NNN --plan MMM (--tasks "<the accepted tasks>" | --whole)
    quick_debug.py commit --quick NNN --declined "<the user's words>"
    quick_debug.py status --quick NNN
    quick_debug.py block --quick NNN --question MMM     the run itself cannot go on: every item waits for that answer
    quick_debug.py resume --quick NNN       takes the answers of its questions; `abandon quick` ends the run
    quick_debug.py close --quick NNN [--plan-next "<the source plan's next action>"]

`start` takes the report from the file and removes the file. An unfinished quick takes a further report itself
(`"created": false`): a second one is made only for separate work. It is refused while `loc-planning` runs: a note
`loc/state/plan-*.md` without a line `**Stopped:** <next action>`. `open_plans` in its answer are the plans that may
already cover the report.

`**Owner:**` is the session that last wrote the quick; `director_work.py` asks whether it still runs.

Fields of an item: `expected` (what the user expects), `evidence`, `where` (`file:line`), `reproduction` (the command and
what it shows), `judge` (`fix — …` or `enough — …`), `test` (`path::name`), `test-is` (`new`: made in this run, or
`existing`), `red` (what it failed on), `cause` (`file:line`, and the check that showed it), `fix`, `green` (the tests run
after it), `guard` (the judge on a reproduction without a cause: `confirmed — …` or `not confirmed — …`), `handoff` (the
file), `question` (its number), `depends` (`Q-02`).

Statuses: `open`; `waiting` (needs `question`); `fixed` (needs `reproduction`, `judge` fix, `cause`, `fix`, `green`);
`enough` (needs `judge` enough); `handed over` (needs `handoff`, an open file of loc/inbox/ that is complete by
`leftover.py`'s own check, and `guard` when there is a test). The answer to a hand-over says in `remove_test` whether the
test may go: only a new one the judge did not confirm.

`try` counts the rounds of hypotheses by the golden rule: 3 alone, 4-6 each after the architect's `continue`, never a 7th.

`plan` marks the open plan `**Paused:**`, so it is not built meanwhile. `close` refuses while an item is unfinished. It
gives a part of a plan back with what was done and `--plan-next`; a whole plan goes to `done/` with the quick. With
`"commit": true` in its answer the run's own files are then committed: `commit_plan.py --quick NNN --message "<…>"`.

Every command prints JSON with `state` (`work`, `waiting`, `complete`), `next_item` (the first unfinished item that waits
for nothing), `next_action` and `items`. Exit 1 with {"error"} and nothing written when refused, 2 on a bad argument.
"""

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import leftover  # noqa: E402
from inbox_summary import answered, read_title  # noqa: E402
from snapshot import snapshot  # noqa: E402

FIELDS = ("expected", "evidence", "where", "reproduction", "judge", "test", "test-is", "red", "cause", "fix", "green",
          "guard", "handoff", "question", "depends")
STATUSES = ("open", "waiting", "fixed", "enough", "handed over")
FINISHED = STATUSES[2:]
STAGES = (("reproduction", "reproduce it"), ("judge", "the architect and the judge evaluate it"),
          ("test", "write its failing test"), ("cause", "find its cause"), ("fix", "fix the cause"),
          ("green", "run its test and the tests of the change"))
ITEM = re.compile(r"^### (Q-\d+) — (.*)$")
FIELD = re.compile(r"^- ([a-z-]+): (.*)$")
TRY = re.compile(r"^- (?:try \d+|architect): ")
PAUSED = re.compile(r"(?m)^\*\*Paused:\*\*[^\n]*\n?")
STOPPED = re.compile(r"(?m)^\*\*Stopped:\*\*[ \t]*\S")
ABANDON = re.compile(r"\W*abandon quick\b", re.I)


class Refused(Exception):
    """What was asked breaks the procedure; nothing is written."""


def one_line(text: str) -> str:
    return " ".join(text.split())


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def write(path: Path, text: str) -> None:
    path.write_bytes(text.encode("utf-8"))


def section(text: str, heading: str) -> tuple:
    """(start, end) of the body of `## heading`; a new one at the end when there is none."""
    match = re.search(rf"(?m)^## {re.escape(heading)}[ \t]*$\n?", text)
    if not match:
        return len(text), len(text)
    after = re.search(r"(?m)^## ", text[match.end():])
    return match.end(), match.end() + after.start() if after else len(text)


def body(text: str, heading: str) -> str:
    start, end = section(text, heading)
    return text[start:end]


def report_of(text: str) -> str:
    """The user's own words: the report and their later answers."""
    return "\n".join(line[1:].lstrip() for line in body(text, "Report").splitlines() if line.startswith(">"))


def inbox_file(project: Path, number: str, kind: str):
    found = [path for path in sorted((project / "loc" / "inbox").glob(f"{int(number):03d}-*.md"))
             if re.match(rf"\d+-(?:U-)?{kind}-", path.name)]
    return found[0] if found else None


def quicks(project: Path) -> list:
    return [path for path in sorted((project / "loc" / "inbox").glob("*.md")) if re.match(r"\d{3,}-quick-", path.name)]


def open_plans(project: Path) -> list:
    return [{"path": path.relative_to(project).as_posix(), "title": read_title(path)}
            for path in sorted((project / "loc" / "inbox").glob("*.md")) if re.match(r"\d{3,}-plan-", path.name)]


def number_of(path: Path) -> str:
    return path.name.split("-", 1)[0]


class Quick:
    def __init__(self, project: Path, path: Path):
        self.project, self.path, self.text = project, path, read(path).replace("\r\n", "\n")
        self.items = []
        for line in body(self.text, "Items").split("\n"):
            if match := ITEM.match(line):
                self.items.append({"id": match.group(1), "title": match.group(2), "status": "open", "tries": []})
            elif not self.items:
                continue
            elif TRY.match(line):
                self.items[-1]["tries"].append(line[2:])
            elif match := FIELD.match(line):
                self.items[-1][match.group(1)] = match.group(2)

    def item(self, wanted: str) -> dict:
        for item in self.items:
            if item["id"] == wanted:
                return item
        raise Refused(f"no item {wanted}; there are: {', '.join(i['id'] for i in self.items) or 'none'}")

    def header(self, key: str) -> str:
        match = re.search(rf"(?m)^\*\*{key}:\*\*[ \t]*(.*)$", self.text)
        return match.group(1).strip() if match else ""

    def set_header(self, key: str, value: str) -> None:
        line = f"**{key}:** {value}"
        self.text, found = re.subn(rf"(?m)^\*\*{key}:\*\*.*$", lambda _: line, self.text, count=1)
        if not found:  # a quick made before this line existed
            self.text = re.sub(r"(?m)^\*\*Next action:\*\*", lambda match: f"{line}\n{match.group(0)}", self.text, count=1)

    def blocked_by(self) -> str:
        """The question about the run itself that nobody has taken up yet."""
        value = self.header("Blocked by")
        return "" if value == "none" else value

    def add_words(self, title: str, words: str) -> None:
        start, end = section(self.text, "Report")
        quoted = "\n".join(f"> {line}".rstrip() for line in words.strip().splitlines())
        kept = self.text[start:end].strip("\n")
        self.text = (f"{self.text[:start]}{kept}{chr(10) * 2 if kept else ''}### {title} — {today()}\n{quoted}\n\n"
                     f"{self.text[end:]}")

    def next_item(self):
        """The first unfinished item that waits for no answer, itself or through what it depends on."""
        def held(item: dict, seen: tuple = ()) -> bool:
            if item["status"] == "waiting":
                return True
            needed = [i for i in self.items if i["id"] in re.findall(r"Q-\d+", item.get("depends", ""))
                      and i["status"] not in FINISHED and i["id"] not in seen]
            return any(held(i, (*seen, item["id"])) for i in needed)

        free = [i for i in self.items if i["status"] == "open" and not held(i)]
        unfinished = {i["id"] for i in self.items if i["status"] not in FINISHED}
        return next((i for i in free if not unfinished & set(re.findall(r"Q-\d+", i.get("depends", "")))),
                    free[0] if free else None)

    def state(self) -> dict:
        item = None if self.blocked_by() else self.next_item()
        unfinished = [i for i in self.items if i["status"] not in FINISHED]
        questions = sorted({i["question"] for i in unfinished if i["status"] == "waiting"})
        if self.blocked_by():
            questions = [self.blocked_by()]
            state, action = "waiting", f"ask the user question {self.blocked_by()}"
        elif item:
            stage = next((what for key, what in STAGES if not item.get(key)), "set its status")
            state, action = "work", f"{item['id']}: {stage}"
        elif not self.items:
            state, action = "work", "record every matter of the report as an item"
        elif unfinished:
            state, action = "waiting", f"ask the user question {', '.join(questions)}"
        else:
            state, action = "complete", "loc-journal, then close"
        return {"state": state, "next_item": item["id"] if item else None, "next_action": action,
                "questions": questions, "items": [{k: i[k] for k in ("id", "title", "status")} for i in self.items]}

    def save(self, action: str = "") -> dict:
        blocks = []
        for item in self.items:
            lines = [f"### {item['id']} — {item['title']}", f"- status: {item['status']}"]
            lines += [f"- {key}: {item[key]}" for key in ("kind", *FIELDS, "answer") if item.get(key)]
            blocks.append("\n".join([*lines, *(f"- {line}" for line in item["tries"])]))
        start, end = section(self.text, "Items")
        self.text = f"{self.text[:start]}{chr(10).join(blocks)}\n{chr(10) if self.text[end:] else ''}{self.text[end:]}"
        state = self.state()
        if action and state["next_item"]:
            state["next_action"] = f"{state['next_item']}: {one_line(action)}"
        self.set_header("Next action", state["next_action"])
        self.set_header("Owner", owner_line())
        write(self.path, self.text)
        return self.answer(state)

    def answer(self, state: dict = None) -> dict:
        state = state or {**self.state(), "next_action": self.header("Next action")}
        return {"quick": self.path.relative_to(self.project).as_posix(), **state, "source_plan": self.header("Source plan"),
                "commit": self.header("Commit") == "yes"}


def owner_line() -> str:
    """The session this command runs in; an agent's commands carry the id of the session that started it."""
    session = os.environ.get("CLAUDE_CODE_SESSION_ID")
    return f"session {session}" if session else "none"


def owner_of(quick: Quick):
    match = re.match(r"session (\S+)", quick.header("Owner"))
    return match.group(1) if match else None


def today() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def get(project: Path, number: str) -> Quick:
    path = inbox_file(project, number, "quick")
    if not path:
        raise Refused(f"no open quick {number} in loc/inbox/")
    return Quick(project, path)


def to_done(path: Path) -> Path:
    done = path.parent / "done"
    done.mkdir(exist_ok=True)
    target = done / path.name
    if target.exists():
        raise Refused(f"loc/inbox/done/{path.name} exists already")
    path.rename(target)
    return target


def planning_runs(project: Path) -> list:
    return [path.relative_to(project).as_posix() for path in sorted((project / "loc" / "state").glob("plan-*.md"))
            if not STOPPED.search(path.read_text(encoding="utf-8", errors="replace"))]


def start(project: Path, args) -> dict:
    if notes := planning_runs(project):
        raise Refused(f"loc-planning is not finished ({', '.join(notes)}): let it finish first. Only when the user says to "
                      "stop it: stop its planner, then add `**Stopped:** <its next action>` to that note")
    question = None
    if args.question:
        question = inbox_file(project, args.question, "question")
        if not question or not answered(read(question)):
            raise Refused(f"no answered question {args.question} in loc/inbox/")
        text = read(question)
        words, title = f"{body(text, 'Question').strip()}\n\n{body(text, 'Resolution').strip()}", f"Answer to {number_of(question)}"
    else:
        file = (project / args.report_file).resolve()
        if not file.is_relative_to((project / "loc" / "tmp").resolve()):
            raise Refused("--report-file: a file in loc/tmp/")
        if not file.is_file() or not read(file).strip():
            raise Refused(f"{args.report_file} holds no report")
        words, title = read(file), "The user"
    unfinished = quicks(project)
    created = bool(question) or not unfinished
    path = leftover.new_file(project, "quick", args.slug, args.title, "the user's report" if not question else title,
                             "loc-debug") if created else unfinished[-1]
    quick = Quick(project, path)
    quick.add_words(title, words)
    if created:
        try:
            quick.set_header("Start", snapshot(project))  # commit_plan.py --quick commits what changed since
        except (RuntimeError, OSError):
            pass  # no git: nothing to commit
    if args.declined:
        quick.set_header("Commit", f"no — the user: {one_line(args.declined)}")
    result = quick.save()
    if question:
        for other in quicks(project):
            old = Quick(project, other)
            waiting = [i for i in old.items if i["status"] == "waiting" and i["question"] == number_of(question)]
            for item in waiting:
                item.update(status="handed over", handoff=result["quick"])
            if waiting:
                old.save()
        to_done(question)
    else:
        file.unlink()
    return {**result, "created": created, "open_plans": open_plans(project)}


def tracked_before(project: Path, item: dict, own: Path) -> bool:
    """The test is in the last commit, or belongs to another work item."""
    file, _, name = item["test"].partition("::")
    name = re.split(r"::|\.", name)[-1] or Path(file).stem
    shown = subprocess.run(["git", "show", f"HEAD:./{file}"], cwd=project, capture_output=True)
    if shown.returncode == 0 and re.search(rf"\b{re.escape(name)}\b", shown.stdout.decode("utf-8", "replace")):
        return True
    keep = {own.name, Path(item.get("handoff", "")).name}
    return any(item["test"] in path.read_text(encoding="utf-8", errors="replace")
               for path in (project / "loc" / "inbox").glob("*.md") if path.name not in keep)


def check_status(quick: Quick, item: dict) -> dict:
    """What the item's status needs; {"remove_test"} for a hand-over."""
    status = item["status"]
    needs = {"waiting": ("question",), "fixed": ("reproduction", "judge", "cause", "fix", "green"), "enough": ("judge",),
             "handed over": ("handoff",) + (("guard",) if item.get("test") and not item.get("cause") else ())}.get(status, ())
    if missing := [key for key in needs if not item.get(key)]:
        raise Refused(f"{item['id']}: `{status}` needs {', '.join(missing)}")
    if status in ("fixed", "enough") and not re.match(r"fix\b" if status == "fixed" else "enough\\b", item["judge"]):
        raise Refused(f"{item['id']}: the judge says {item['judge']!r}, not `{status}`")
    if status == "waiting" and not inbox_file(quick.project, item["question"], "question"):
        raise Refused(f"{item['id']}: no open question {item['question']} in loc/inbox/")
    if status != "handed over":
        return {}
    path = (quick.project / item["handoff"]).resolve()
    if path.parent != quick.path.parent.resolve() or not path.is_file() or not re.match(r"\d+-(?:U-)?(user|stuck|quick)-", path.name):
        raise Refused(f"{item['id']}: handoff {item['handoff']} is no open user or stuck file (leftover.py --quick)")
    if "-quick-" not in path.name and (problems := leftover.validate_handoff(path)):
        raise Refused(f"{item['id']}: {path.name} is incomplete: {'; '.join(problems)}")
    if not item.get("test"):
        return {}
    return {"remove_test": item.get("test-is") == "new" and item.get("guard", "").startswith("not confirmed")
            and not tracked_before(quick.project, item, quick.path)}


def item(project: Path, args) -> dict:
    quick = get(project, args.quick)
    if args.add:
        number = max((int(i["id"][2:]) for i in quick.items), default=0) + 1
        entry = {"id": f"Q-{number:02d}", "title": one_line(args.add), "status": "open", "tries": [],
                 "kind": "related" if args.related else "reported"}
        quick.items.append(entry)
    else:
        entry = quick.item(args.id)
    for key in FIELDS:
        value = getattr(args, key.replace("-", "_"))
        if value is not None:
            entry[key] = one_line(value)
    if entry.get("question"):
        entry["question"] = f"{int(entry['question']):03d}" if entry["question"].isdigit() else entry["question"][:3]
    if entry.get("test-is") not in (None, "new", "existing"):
        raise Refused("--test-is: new or existing")
    if entry.get("guard") and not re.match(r"(not )?confirmed\b", entry["guard"]):
        raise Refused("--guard: `confirmed — …` or `not confirmed — …`")
    if args.status:
        entry["status"] = args.status
    extra = check_status(quick, entry)
    return {**quick.save(args.next or ""), "id": entry["id"], **extra}


def attempt(project: Path, args) -> dict:
    quick = get(project, args.quick)
    entry = quick.item(args.id)
    rounds = sum(line.startswith("try ") for line in entry["tries"])
    ruling = one_line(args.architect or "")
    if ruling and not re.match(r"(continue|stuck):\s*\S", ruling):
        raise Refused("--architect: `continue: <how>` or `stuck: <why>`")
    if any(line.startswith("architect: stuck") for line in entry["tries"]) or (rounds >= 6 and not ruling.startswith("stuck")):
        raise Refused(f"{entry['id']}: no further round: hand it over (leftover.py --quick {number_of(quick.path)})")
    if rounds < 3 and ruling:
        raise Refused(f"{entry['id']}: rounds 1-3 go without the architect")
    if ruling.startswith("stuck"):
        entry["tries"].append(f"architect: {ruling}")
        return {**quick.save("hand it over"), "id": entry["id"], "round": rounds, "next": "hand over"}
    if not one_line(args.text or ""):
        raise Refused("--text: the hypothesis, its check and the result")
    if rounds >= 3 and not ruling:
        raise Refused(f"{entry['id']}: round {rounds + 1} needs the architect's word first: --architect")
    if ruling:
        entry["tries"].append(f"architect: {ruling}")
    entry["tries"].append(f"try {rounds + 1}: {one_line(args.text)}")
    following = "go on" if rounds + 1 < 3 else "ask the architect (Triage)" if rounds + 1 < 6 else "hand over"
    return {**quick.save(), "id": entry["id"], "round": rounds + 1, "next": f"no cause yet: {following}"}


def source_plan(project: Path, args) -> dict:
    quick = get(project, args.quick)
    path = inbox_file(project, args.plan, "plan")
    if not path:
        raise Refused(f"no open plan {args.plan} in loc/inbox/")
    if quick.header("Source plan") not in ("", "none"):
        raise Refused(f"this quick already has a source plan: {quick.header('Source plan')}")
    text = read(path)
    if PAUSED.search(text):
        raise Refused(f"{path.name} is paused already")
    what = "whole" if args.whole else one_line(args.tasks)
    line = f"**Paused:** quick {number_of(quick.path)} — {what}; never build it meanwhile\n"
    head = re.search(r"(?m)^\*\*Status:\*\*[^\n]*\n", text)
    if not head:
        raise Refused(f"{path.name} has no **Status:** line")
    write(path, text[:head.end()] + line + text[head.end():])
    quick.set_header("Source plan", f"{path.name} — {what}")
    return quick.save()


def give_plan_back(quick: Quick, following: str, finished: bool) -> dict:
    """The source plan hot again with what was done, or in done/ when the whole of it was."""
    name, _, what = quick.header("Source plan").partition(" — ")
    if not what:
        return {}
    path = quick.path.parent / name
    if not path.is_file():
        found = inbox_file(quick.project, name[:3], "plan")
        if not found:
            raise Refused(f"the source plan {name} is not in loc/inbox/")
        path = found
    whole = finished and what == "whole"
    if not whole and not following:
        raise Refused("--plan-next: what loc-orchestrate does next in the source plan, without the tasks done here")
    results = "\n".join(f"- {i['id']} {i['title']}: {i['status']}" + (f" — {i['fix']}" if i.get("fix") else "")
                        + (f"; tests: {i['green']}" if i.get("green") else "")
                        + (f" → {i['handoff']}" if i.get("handoff") else "") for i in quick.items)
    text = PAUSED.sub("", read(path)).rstrip("\n")
    text += (f"\n\n## Done in quick {number_of(quick.path)}\nTasks: {what}\n{results}\n"
             + ("" if whole else f"**Next action:** {one_line(following)}\n"))
    if whole:
        text = re.sub(r"(?m)^\*\*Status:\*\*.*$", f"**Status:** done {today()} — in quick {number_of(quick.path)}", text, count=1)
    write(path, text)
    state = quick.project / "loc" / "state" / f"{number_of(path)}.json"
    if state.is_file():
        data = json.loads(read(state))
        data["next_action"] = f"done in quick {number_of(quick.path)}" if whole else one_line(following)
        if whole:
            data["phase"] = "done"
        write(state, json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    path = to_done(path) if whole else path
    return {"plan": path.relative_to(quick.project).as_posix(), "plan_resumes": not whole}


def archive(quick: Quick, status: str, following: str, finished: bool) -> dict:
    if (quick.path.parent / "done" / quick.path.name).exists():
        raise Refused(f"loc/inbox/done/{quick.path.name} exists already")
    plan = give_plan_back(quick, following, finished)
    quick.set_header("Status", status)
    quick.set_header("Owner", "none")
    quick.set_header("Next action", "none")
    write(quick.path, quick.text)
    quick.path = to_done(quick.path)
    return {**quick.answer(), **plan, "closed": True}


def close(project: Path, args) -> dict:
    quick = get(project, args.quick)
    left = [f"{i['id']} ({i['status']})" for i in quick.items if i["status"] not in FINISHED]
    if left or not quick.items:
        raise Refused(f"not finished: {', '.join(left) or 'no item is recorded'}")
    for entry in quick.items:  # a handoff may have changed since; one already taken up in done/ is history
        if entry["status"] != "handed over" or not (quick.path.parent / "done" / Path(entry["handoff"]).name).is_file():
            check_status(quick, entry)
    return archive(quick, f"done {today()}", args.plan_next or "", True)


def abandon(quick: Quick, question: Path) -> dict:
    """Every unfinished item goes to the quick's one `U` file; then the question and the quick are history."""
    project, number = quick.project, number_of(quick.path)
    source = leftover.quick_source(quick.path)
    if not quick.items:  # it stopped before it had any: the report itself is what is left
        quick.items.append({"id": "Q-01", "title": "the user's whole report", "status": "open", "tries": [],
                            "kind": "reported", "evidence": one_line(report_of(quick.text))})
    unfinished = [i for i in quick.items if i["status"] not in FINISHED]
    file = leftover.find(project, "user", source_text=source) or leftover.create(project, "user", source=source)
    for entry in unfinished:
        seen = entry.get("evidence") or entry.get("reproduction") or "the user's report"
        lines = [f"- {entry['id']} {entry['title']}; evidence: {seen}; suggest: {next_step(entry)} with /masterskills:loc-debug"]
        lines += [f"  - {key}: {entry[key]}" for key in FIELDS if entry.get(key) and key != "evidence"]
        leftover.add(file, "## Errors", "\n".join([*lines, *(f"  - {line}" for line in entry["tries"])]))
        entry.update(status="handed over", handoff=file.relative_to(project).as_posix())
    if problems := leftover.validate_handoff(file):
        raise Refused(f"{file.name} is incomplete: {'; '.join(problems)}")
    quick.save()
    done = ", ".join(i["id"] for i in quick.items if i["status"] in ("fixed", "enough")) or "nothing"
    result = archive(quick, f"abandoned {today()}", f"quick {number} was abandoned ({done} finished); go on with the plan; "
                     f"what the quick left: {file.name}", False)
    to_done(question)
    return {**result, "abandoned": True, "file": file.relative_to(project).as_posix()}


def next_step(entry: dict) -> str:
    return next((what for key, what in STAGES if not entry.get(key)), "finish it")


def block(project: Path, args) -> dict:
    quick = get(project, args.quick)
    path = inbox_file(project, args.question, "question")
    if not path or answered(read(path)):
        raise Refused(f"no open question {args.question} in loc/inbox/")
    quick.set_header("Blocked by", number_of(path))
    return quick.save()


def resume(project: Path, args) -> dict:
    quick = get(project, args.quick)
    taken = []
    if number := quick.blocked_by():
        path = inbox_file(project, number, "question")
        if path and answered(read(path)):
            words = body(read(path), "Resolution").strip()
            quick.set_header("Blocked by", "none")
            if ABANDON.match(words):
                return abandon(quick, path)
            quick.add_words(f"Answer to {number}", words)
            taken.append(path)
    for entry in [i for i in quick.items if i["status"] == "waiting"]:
        path = inbox_file(project, entry["question"], "question")
        if path is None or not answered(read(path)):
            continue
        words = body(read(path), "Resolution").strip()
        if ABANDON.match(words):
            return abandon(quick, path)
        if path not in taken:
            quick.add_words(f"Answer to {entry['question']}", words)
            taken.append(path)
        entry.update(status="open", answer=one_line(words))
    if not taken:  # who goes on with it is written also when there is no answer to take up
        quick.set_header("Owner", owner_line())
        write(quick.path, quick.text)
    result = quick.save() if taken else quick.answer()
    for path in taken:  # only now the quick holds the whole answer
        to_done(path)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--project", type=Path, default=Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()))
    commands = parser.add_subparsers(dest="command", required=True)
    made = {name: commands.add_parser(name) for name in
            ("start", "item", "try", "plan", "commit", "status", "block", "resume", "close")}
    for name, command in made.items():
        if name != "start":
            command.add_argument("--quick", required=True, type=number, metavar="NNN")
    made["start"].add_argument("--slug", required=True)
    made["start"].add_argument("--title", required=True)
    given = made["start"].add_mutually_exclusive_group(required=True)
    given.add_argument("--report-file")
    given.add_argument("--question", type=number)
    made["start"].add_argument("--declined", help="the user's words, when they want no commit")
    which = made["item"].add_mutually_exclusive_group(required=True)
    which.add_argument("--add")
    which.add_argument("--id")
    made["item"].add_argument("--related", action="store_true")
    made["item"].add_argument("--status", choices=STATUSES)
    made["item"].add_argument("--next")
    for key in FIELDS:
        made["item"].add_argument(f"--{key}")
    made["try"].add_argument("--id", required=True)
    made["try"].add_argument("--text")
    made["try"].add_argument("--architect")
    made["plan"].add_argument("--plan", required=True, type=number)
    part = made["plan"].add_mutually_exclusive_group(required=True)
    part.add_argument("--tasks")
    part.add_argument("--whole", action="store_true")
    made["commit"].add_argument("--declined", required=True)
    made["block"].add_argument("--question", required=True, type=number)
    made["close"].add_argument("--plan-next")
    args = parser.parse_args()
    project = args.project.resolve()

    def commit(project: Path, args) -> dict:
        quick = get(project, args.quick)
        quick.set_header("Commit", f"no — the user: {one_line(args.declined)}")
        return quick.save()

    run = {"start": start, "item": item, "try": attempt, "plan": source_plan, "commit": commit, "block": block, "resume": resume,
           "close": close, "status": lambda p, a: get(p, a.quick).answer()}[args.command]
    try:
        result, code = run(project, args), 0
    except Refused as error:
        result, code = {"error": str(error)}, 1
    print(json.dumps(result, ensure_ascii=False))
    return code


def number(value: str) -> str:
    if not re.fullmatch(r"\d{1,6}", value):
        raise argparse.ArgumentTypeError("a file number, e.g. 031")
    return f"{int(value):03d}"


if __name__ == "__main__":
    sys.exit(main())
