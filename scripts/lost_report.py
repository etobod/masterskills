#!/usr/bin/env python3
"""Count the attempts to get a lost agent report back (core rule 6a), and say what to do next.

A report is lost when it is empty, has no `End of report.` as its last line, or holds fewer
findings than it announced (the judge: than it was given). It never means "nothing found".

After every answer of the agent that looks lost, and after every retry:

    lost_report.py report --store <file> --task "<what it was to do>" --role <agent type> --agent <its id>
                   [--report <file with its answer>] [--given <n>] [--held <n>] [--error "<error>"]

    --report  the answer, saved word for word in loc/tmp/; left out: the answer was empty
    --given   the judge only: how many findings it was given
    --held    how many findings the answer really holds, counted by you, when it is no plain list
    --error   the error instead of an answer, e.g. a SendMessage that failed
    --resumed the user started the work again after a failed round: a new series, the old one kept

`next` in the output says what follows, and `next_action` how:

    done          the report is whole: use it; no more attempts
    retry_same    ask the same agent again with SendMessage (attempts 1-3; 4-6 once assessed)
    assess        ask the `architect` (Triage) first, giving it `attempts`, then record its word:
                  lost_report.py ruling --store <file> --task "<same>" --continue "<guidance>"
                  lost_report.py ruling --store <file> --task "<same>" --stuck "<why>"
    failed_round  the architect said stuck, or attempt 6 was lost too: the round failed. Never ask a
                  7th time, never start another agent for it. `summary` goes, as it is, into
                  `leftover.py --text`, the `Status: stopped: technical` line or `## Missing coverage`.

The `code-review` skill (`--role code-review --agent code-review`) has no end line or count of ours: only
an empty answer or an error is lost, and the same call is run again.

A lost architect gets no other architect: its own retries 4-6 ask it to assess the loss first.
When the architect's report on another agent stays lost, record `--stuck` with that reason.

    lost_report.py show --store <file>      the whole history, e.g. on a resume

`--store` is the memory of the run, so a resume goes on with the count: a `.json` state file
(key `lost`; it must exist) or a `.md` note (section `## Lost reports`) in loc/state/ or loc/tmp/.
A note that held nothing else is removed once every report in it is whole.
Prints JSON. Exit 1 with `error` when a step is refused; the count then stays as it was.
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

ALONE = 3
LIMIT = 6
END = "End of report."
ANNOUNCED = re.compile(r"^\W*(?:Findings|Changes):\W*(\d+)\b", re.M)
ITEM = re.compile(r"^(?:[-*+] |\d+[.)] |#{2,6} \W*\w{0,3}\d+\b)", re.M)
HEADING = "## Lost reports"
STARTED = {"planner", "orchestrator", "reviewer", "debugger", "diagrammer", "framer"}  # by the main session
SKILL = "code-review"  # a skill, not one of our agents
STATUSES = {"open", "done", "failed"}


class Refused(Exception):
    """A step the procedure does not allow; nothing is written."""


def one_line(text: str) -> str:
    return " ".join(str(text).split())


def classify(text: str, required: int = 0, held: int = None, role: str = "") -> tuple:
    """(cause, announced): `cause` is None for a whole report. `required`: findings given or announced before."""
    if not text.strip():
        return "empty answer", None
    if role == SKILL:
        return None, None
    first = ANNOUNCED.search(text)
    announced = int(first.group(1)) if first else None
    if text.strip().splitlines()[-1].strip(" *_`") != END:
        return f"no `{END}` line at the end", announced
    needed = max(required, announced or 0)
    if needed:
        found = len(ITEM.findall(text)) if held is None else held
        if held is None and not found:
            raise Refused(f"the answer announces {needed} findings but is no plain list: count them, pass --held <n>")
        if found < needed:
            return f"{found} of {needed} findings", announced
    return None, announced


def last(record: dict) -> int:
    return record["attempts"][-1]["n"]


def step(record: dict) -> tuple:
    """(next, attempt) that the history alone decides."""
    if record["status"] != "open":
        return ("done" if record["status"] == "done" else "failed_round"), last(record)
    due = last(record) + 1
    if due > LIMIT:
        return "failed_round", last(record)
    if due <= ALONE or record["role"] == "architect":
        return "retry_same", due
    ruling = record["attempts"][-1].get("ruling", "")
    if ruling.startswith("stuck"):
        return "failed_round", last(record)
    return ("retry_same" if ruling else "assess"), due


def action(record: dict) -> str:
    what, attempt = step(record)
    who = f"the same {record['role']} ({record['agent']})"
    if what == "done":
        return "Use the report; go on."
    if what == "failed_round" and record["role"] in STARTED:
        return ("Stop, no other agent. Tell the user `Status: stopped: technical` with `summary`; make no inbox file and "
                "delete nothing: what was written stays. When the user starts this work again, report with --resumed.")
    if what == "failed_round":
        return f"The round failed: no {LIMIT + 1}th attempt and no other agent for \"{record['task']}\"; record `summary`."
    if what == "assess":
        return (f"Give the architect (Triage) the lost report of {record['role']} and its attempts; "
                f"record its word with `ruling`, before attempt {attempt}.")
    need = max(record.get("given") or 0, record.get("announced") or 0)
    ask = "run the same call of code-review again" if record["role"] == SKILL else (
        f"ask {who} with SendMessage for its whole report again")
    text = (f"Attempt {attempt}: {ask}; "
            f"the last one was lost: {record['attempts'][-1]['error']}")
    if need:
        text += f"; it must hold all {need} findings"
    if attempt > ALONE and record["role"] == "architect":
        text += "; it must first assess why its reports are lost, from the earlier attempts, and change how it answers"
    elif attempt > ALONE:
        text += "; guidance of the architect: " + record["attempts"][-1]["ruling"].split(": ", 1)[1]
    return text + "."


def summary(record: dict) -> str:
    """One line for the file or status that records the failed round."""
    tries = "; ".join(f"{a['n']}: {a['error']}" + (f" (architect: {a['ruling']})" if a.get("ruling") else "")
                      for a in record["attempts"])
    return (f"{record['role']} report lost for \"{record['task']}\", so that part is not checked; last error: "
            f"{record['attempts'][-1]['error']}; attempts {tries}; suggest: run \"{record['task']}\" again")


def settle(record: dict) -> dict:
    if step(record)[0] == "failed_round":
        record["status"] = "failed"
    record["next_action"] = action(record)
    return record


def answer(record: dict) -> dict:
    what, attempt = step(record)
    out = {"next": what, "attempt": attempt, "agent": record["agent"], "cause": record["attempts"][-1].get("error"),
           "next_action": record["next_action"]}
    if what in ("assess", "failed_round"):
        out["attempts"] = record["attempts"]
    if what == "failed_round":
        out["summary"] = summary(record)
    return out


def latest(records: list, task: str):
    return next((r for r in reversed(records) if r["task"] == task), None)


def add_report(records: list, task: str, role: str, agent: str, text: str, error: str = None, given: int = None,
               held: int = None, resumed: bool = False) -> dict:
    record = latest(records, task)
    if record and record["status"] == "failed" and not resumed:
        return answer(record)
    if record and record["status"] != "open":
        record = None  # a later report of the same work: its own series, the finished one stays
    if record and record["agent"] != agent:
        raise Refused(f"the lost report is of agent {record['agent']}: ask that same agent, never a replacement")
    required = max(given or 0, *((record.get("given") or 0, record.get("announced") or 0) if record else (0,)))
    cause, announced = (one_line(error), None) if error else classify(text, required, held, role)
    if cause is None:
        if record is None:
            return {"next": "done", "attempt": 0, "agent": agent, "cause": None, "next_action": "Use the report; go on."}
        record["attempts"].append({"n": last(record) + 1})
        record["status"] = "done"
        return answer(settle(record))
    if record is None:
        record = {"task": task, "role": role, "agent": agent, "given": given, "announced": announced,
                  "status": "open", "attempts": [{"n": 0, "error": cause}]}
        records.append(record)
    else:
        if step(record)[0] == "assess":
            raise Refused(f"attempt {last(record) + 1} needs the architect's word first (`ruling`)")
        record["attempts"].append({"n": last(record) + 1, "error": cause})
        record["given"] = max(given or 0, record.get("given") or 0) or None
        record["announced"] = max(announced or 0, record.get("announced") or 0) or None
    return answer(settle(record))


def add_ruling(records: list, task: str, word: str, why: str) -> dict:
    record = latest(records, task)
    if record is None or step(record)[0] != "assess":
        raise Refused("no assessment is due: the architect is asked before attempts 4, 5 and 6 of a lost report")
    if not one_line(why):
        raise Refused(f"{word} needs its reason")
    record["attempts"][-1]["ruling"] = f"{word}: {one_line(why)}"
    return answer(settle(record))


def validate(records) -> list:
    """Problems of a stored history: no gap or 7th attempt, the architect's word before 4-6, no replacement."""
    if not isinstance(records, list):
        return ["expected a list"]
    problems, still_open = [], {}
    for index, record in enumerate(records, 1):
        where = f"[{index}]"
        texts = ("task", "role", "agent", "next_action")
        if not (isinstance(record, dict) and all(isinstance(record.get(k), str) and record[k].strip() for k in texts)
                and record.get("status") in STATUSES and isinstance(record.get("attempts"), list) and record["attempts"]
                and all(isinstance(a, dict) for a in record["attempts"])):
            problems.append(f"{where}: expected task, role, agent, next_action, status and attempts (lost_report.py writes them)")
            continue
        attempts, status = record["attempts"], record["status"]
        if [a.get("n") for a in attempts] != list(range(len(attempts))) or len(attempts) > LIMIT + 1:
            problems.append(f"{where}: attempts must be numbered 0, 1, 2… up to {LIMIT}, none removed")
            continue
        lost = attempts[:-1] if status == "done" else attempts
        if not lost or not all(isinstance(a.get("error"), str) and a["error"].strip() for a in lost):
            problems.append(f"{where}: every lost attempt needs its error")
        rulings = [a.get("ruling") for a in attempts]
        if not all(r is None or (isinstance(r, str) and re.match(r"(continue|stuck): \S", r)) for r in rulings):
            problems.append(f"{where}: a ruling is 'continue: <guidance>' or 'stuck: <why>'")
            continue
        if record["role"] != "architect" and any(not str(rulings[n - 1]).startswith("continue")
                                                 for n in range(ALONE + 1, len(attempts))):
            problems.append(f"{where}: an attempt from {ALONE + 1} on without the architect's `continue` before it")
        if status == "failed" and len(attempts) <= LIMIT and not str(rulings[-1]).startswith("stuck"):
            problems.append(f"{where}: failed before attempt {LIMIT} without the architect's `stuck`")
        if status == "open" and (len(attempts) > LIMIT or str(rulings[-1]).startswith("stuck")):
            problems.append(f"{where}: the attempts are over, so the status is failed")
        if record["task"] in still_open:
            problems.append(f"{where}: a second series for \"{record['task']}\" while {still_open[record['task']]} is open")
        if status == "open":
            still_open[record["task"]] = where
    return problems


def section(text: str, heading: str = HEADING) -> tuple:
    """(before, records, after) around a note's section of records."""
    match = re.search(rf"(?m)^{re.escape(heading)}[ \t]*\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    if not match:
        return (text.rstrip() + "\n\n" if text.strip() else ""), [], ""
    records = [json.loads(line[2:]) for line in match.group(1).splitlines() if line.startswith("- ")]
    return text[:match.start()], records, text[match.end():]


def load(path: Path, key: str = "lost", heading: str = HEADING) -> list:
    if not path.exists():
        if path.suffix == ".json":
            raise Refused(f"{path.name} does not exist: the run writes its state file first; until then use a .md note in loc/tmp/")
        return []
    text = path.read_text(encoding="utf-8-sig")
    if path.suffix == ".json":
        data = json.loads(text)
        if not isinstance(data, dict):
            raise ValueError("expected a JSON object")
        return data.get(key, [])
    return section(text, heading)[1]


def save(path: Path, records: list, key: str = "lost", heading: str = HEADING) -> None:
    """Shared with pre_user.py, which names its own key and section."""
    path.parent.mkdir(parents=True, exist_ok=True)
    text = path.read_text(encoding="utf-8-sig") if path.exists() else ""
    if path.suffix == ".json":
        data = json.loads(text) if text else {}
        data[key] = records
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return
    before, _, after = section(text, heading)
    if not (before + after).strip() and all(record.get("status") == "done" for record in records):
        path.unlink(missing_ok=True)
        return
    lines = "\n".join("- " + json.dumps(record, ensure_ascii=False) for record in records)
    path.write_text(f"{before}{heading}\n{lines}\n" + (f"\n{after}" if after else ""), encoding="utf-8")


def store_path(project: Path, given: str) -> Path:
    path = (project / given).resolve()
    quick = path.parent == (project / "loc" / "inbox").resolve() and re.match(r"\d{3,}-quick-.+\.md$", path.name)
    if not quick and (path.suffix not in (".json", ".md") or not any(
            path.is_relative_to((project / "loc" / folder).resolve()) for folder in ("state", "tmp"))):
        raise Refused(f"--store {given}: a .json or .md file in loc/state/ or loc/tmp/, or the open quick of loc/inbox/")
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--project", type=Path, default=Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()))
    commands = parser.add_subparsers(dest="command", required=True)
    report = commands.add_parser("report")
    ruling = commands.add_parser("ruling")
    show = commands.add_parser("show")
    for command in (report, ruling, show):
        command.add_argument("--store", required=True)
    for command in (report, ruling):
        command.add_argument("--task", required=True)
    report.add_argument("--role", required=True)
    report.add_argument("--agent", required=True)
    report.add_argument("--report", type=Path)
    report.add_argument("--error")
    report.add_argument("--given", type=int)
    report.add_argument("--held", type=int)
    report.add_argument("--resumed", action="store_true")
    word = ruling.add_mutually_exclusive_group(required=True)
    word.add_argument("--continue", dest="go_on")
    word.add_argument("--stuck")
    args = parser.parse_args()
    project = args.project.resolve()
    try:
        path = store_path(project, args.store)
        records = load(path)
        problems = validate(records)
        if problems:
            raise Refused(f"{args.store}: lost{problems[0]}")
        if args.command == "show":
            out = {"lost": records}
        elif args.command == "ruling":
            stuck = args.stuck is not None
            out = add_ruling(records, one_line(args.task), "stuck" if stuck else "continue",
                             args.stuck if stuck else args.go_on)
        else:
            text = (project / args.report).read_text(encoding="utf-8-sig") if args.report else ""
            role = one_line(args.role).removeprefix("masterskills:")
            out = add_report(records, one_line(args.task), role, one_line(args.agent), text,
                             args.error, args.given, args.held, args.resumed)
        if args.command != "show" and records:
            save(path, records)
    except (Refused, OSError, ValueError, KeyError, TypeError) as error:
        print(json.dumps({"error": f"{error}"}, ensure_ascii=True))
        return 1
    print(json.dumps(out, ensure_ascii=True, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
