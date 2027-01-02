#!/usr/bin/env python3
"""Check a matter before it reaches the user (core rule 3), and say what to do next.

The user gets only what nothing and nobody else can settle: first the sources, then the
`architect`, then the `judge`, at most 3 rounds of corrections. Every command takes
`--store <file>`, a `.json` state file (key `pre_user`) or a `.md` note (section
`## Pre-user check`) in loc/state/ or loc/tmp/, so a resume goes on with the count.

1. Look for the answer in the code, CLAUDE.md, loc/PRD.md, the plan, its approved brainstorm
   and the questions the user already answered.

    pre_user.py found --matter "<the question>" --answer "<it>" --source "<file:line, D-NN, question NNN>"
    pre_user.py open  --matter "<the question>" --looked "<where you looked>"

    open takes also:
    --when end          nothing waits for it: it is checked with the others, once, at the end of the stage
    --reserved <what>   always the user's: Goal, Core idea, Scenarios, Priorities, a recorded decision,
                        removing what the user accepted, a Pick. The check only makes sure that the
                        question is needed, clear and has a sensible recommendation.
    --kind error        an entry for the U-user file: real, not recorded already, a sensible suggestion
    --kind look         the same for what a person must look at; needs --no-test "<why no test or screenshot
                        that can be run here settles it>"; one that can is run first, and its result is the answer

2. The `architect` (Decide) and then the `judge` (`Mode: answer`); record the word of each:

    pre_user.py architect --matter "<same>" --answer "<ruling>" --source "<what it rests on>"
    pre_user.py architect --matter "<same>" --ask "<why the user>" --recommend "<option or suggestion>"
    pre_user.py judge     --matter "<same>" --agree "<the point it rests on>"
    pre_user.py judge     --matter "<same>" --object "<what it contradicts, what to correct>"

    An answer found meanwhile ends the check at any step with `found`.

A fact (a missing permission, a missing file, a lost report) has nothing to settle:

    pre_user.py fact --matter "<it>" --source "<the command and its error>"

A decision of the user whose facts changed (the code, a library or a requirement is not what it assumed) is out of
date: never defend it or work around it. It is asked at once, without this check, every part of it given:

    pre_user.py changed-fact --matter "<the question>" --decision "<D-NN or question NNN, in the user's own words>"
        --was "<what it assumed, with its source>" --now "<what is true, with its source>"
        --wording "<the decision's new wording>" --why "<why that solves it>" --keeping "<what happens if it stays>"

`context` in the output is the question file's Context. A source can be checked (`file:line`, a URL, a command in
backticks). "Another way would be better" is no fact: it challenges the decision, which stands.

    pre_user.py package --store <file>    the end of a stage: the matters that waited for it. In a plan the stages are
                                          the milestones (before the review), the review (before loc-qa), loc-qa
                                          (before its verdict) and its supplement (before the plan closes)
    pre_user.py show --store <file>       the whole history, e.g. on a resume

`next` in the output says what follows, and `next_action` how: `architect`, `judge`, `wait_end`,
`apply` (settled: `line` goes, as it is, into the plan's `## Risks and decisions`; without a plan into
the report of loc-debug or the review file; nobody is asked), `ask_user` (a `question` file),
`record` (an entry through leftover.py), `tell_user` (a fact).

An error left after the golden rule needs no second check: the judge called it real and the
architect said how to fix it; `leftover.py` takes it at once.

Prints JSON. Exit 1 with `error` when a step is refused; the history then stays as it was.
"""

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lost_report  # noqa: E402
from lost_report import Refused, one_line  # noqa: E402

LIMIT = 3
KEY = "pre_user"
HEADING = "## Pre-user check"
KINDS = {"question", "error", "look", "fact", "changed"}
RESERVED = ("Goal", "Core idea", "Scenarios", "Priorities", "decision", "removal", "Pick")
CHANGED = {"decision": "The decision as it is", "was": "What it was based on", "now": "What is true now",
           "wording": "Proposed new wording", "why": "Why it solves the problem", "keeping": "If the decision stays"}
SOURCED = re.compile(r"[^\s:]+:\d+|https?://\S+|`[^`]+`")
NAMED = re.compile(r"\b(?:[A-Z]-\d+|\d{3,})\b")
WAIT = "The dependent work waits, only independent work goes on. Never apply the recommendation or record it as accepted."


def step(record: dict) -> str:
    """What the history alone says comes next."""
    if record.get("found"):
        return "apply"
    if record["kind"] == "fact":
        return "tell_user"
    if record["kind"] == "changed":
        return "ask_user"
    if record["when"] == "end" and not record.get("released"):
        return "wait_end"
    rounds = record["rounds"]
    if not rounds or ("object" in rounds[-1] and len(rounds) < LIMIT):
        return "architect"
    if "agree" not in rounds[-1] and "object" not in rounds[-1]:
        return "judge"
    if "agree" in rounds[-1] and "answer" in rounds[-1]:
        return "apply"
    return "ask_user" if record["kind"] == "question" else "record"


def line(record: dict) -> str:
    """The settled matter as one line for the plan or the report."""
    if record.get("found"):
        return f"{record['matter']} → {record['found']['answer']} [{record['found']['source']}] (found, {record['date']})"
    last = record["rounds"][-1]
    return (f"{record['matter']} → {last['answer']} [{last['source']}; judge: {last['agree']}] "
            f"(architect and judge, {record['date']})")


def action(record: dict) -> str:
    what, rounds, matter = step(record), record["rounds"], record["matter"]
    if what == "wait_end":
        return "Go on. At the end of this stage `package` gives it to the architect and the judge with the others."
    if what == "architect":
        text = f"Give the architect (Decide) \"{matter}\", where you looked, the options with cost and your recommendation"
        if record.get("reserved"):
            text += f"; it is the user's to decide ({record['reserved']}): is the question needed, clear, its recommendation sensible"
        if rounds:
            text += f"; correct its answer by the judge's objection: {rounds[-1]['object']}"
        return text + "; record its word with `architect`."
    if what == "judge":
        last = rounds[-1]
        said = (f"the answer \"{last['answer']}\" [{last['source']}]" if "answer" in last
                else f"the question to the user ({last['ask']}) with the recommendation \"{last['recommend']}\"")
        return f"Give the judge (`Mode: answer`) \"{matter}\" and {said}; record its word with `judge`."
    if what == "apply":
        return ("Apply the answer and do not ask. Write `line` into the plan's `## Risks and decisions`; "
                "without a plan, into the report of loc-debug or the review file.")
    if what == "tell_user":
        return f"Tell the user at once, with the evidence: {record['source']}. {WAIT}"
    if record["kind"] == "changed":
        return (f"Make its own `question` file at once, `context` as its Context, recommended: {record['wording']}. {WAIT} "
                "After the answer the decision is rewritten everywhere it is recorded (frame_draft.py).")
    last = rounds[-1]
    advice = f"recommended: {last['recommend']}" if "recommend" in last else f"recommended: {last['answer']}"
    left = f"; still objected: {last['object']}" if "object" in last else ""
    if what == "record":
        return f"Record it with leftover.py (`evidence:`, `suggest:`), {advice}{left}. An error is never dropped."
    return f"Make its own `question` file, {advice}{left}. {WAIT}"


def answer(record: dict) -> dict:
    record["next_action"] = action(record)
    out = {"matter": record["matter"], "next": step(record), "round": max(1, len(record["rounds"])),
           "next_action": record["next_action"]}
    if out["next"] == "architect" and record["rounds"]:
        out["round"] += 1
    if out["next"] == "apply":
        out["line"] = line(record)
    if record["kind"] == "changed":
        out["context"] = [f"{label}: {record[name]}" for name, label in CHANGED.items()]
    elif out["next"] in ("ask_user", "record"):
        out["rounds"] = record["rounds"]
    return out


def needed(value: str, what: str) -> str:
    if not one_line(value or ""):
        raise Refused(what)
    return one_line(value)


def current(records: list, matter: str) -> dict:
    record = next((r for r in records if r["matter"] == matter), None)
    if record is None:
        raise Refused(f"no matter \"{matter}\": `open` it first, once you looked for the answer")
    return record


def due(records: list, matter: str, what: str) -> dict:
    record = current(records, matter)
    now = step(record)
    if now == what:
        return record
    raise Refused({"architect": "the architect first, then the judge", "judge": "the judge has not checked the last answer",
                   "wait_end": "it waits for the end of this stage: run `package` there"}.get(
                       now, f"the check of this matter is over: {record['next_action']}"))


def new(records: list, matter: str, kind: str, **fields) -> dict:
    if any(r["matter"] == matter for r in records):
        raise Refused(f"\"{matter}\" was already checked: `show` gives its history")
    record = {"matter": matter, "kind": kind, "when": "now", "date": time.strftime("%Y-%m-%d"), "rounds": [], **fields}
    records.append(record)
    return record


def do_open(records: list, matter: str, args) -> dict:
    fields = {"looked": needed(args.looked, "look for the answer first: --looked names where you looked")}
    if args.kind == "look":
        fields["no_test"] = needed(args.no_test, "--no-test: why no test or screenshot that can be run here settles it; "
                                                 "one that can is run first")
    if args.reserved:
        fields["reserved"] = args.reserved
    return new(records, matter, args.kind, when=args.when, **fields)


def do_architect(records: list, matter: str, args) -> dict:
    record = due(records, matter, "architect")
    if args.answer is not None:
        if record.get("reserved"):
            raise Refused(f"only the user decides this ({record['reserved']}): --ask with --recommend, "
                          "or `found` when the user already answered it")
        if record["kind"] == "error":
            raise Refused("an error is never dropped: --ask with --recommend; `found` names the file that already records it")
        word = {"answer": needed(args.answer, "the answer is empty"),
                "source": needed(args.source, "an answer needs its source: --source")}
    else:
        word = {"ask": needed(args.ask, "why the user?"),
                "recommend": needed(args.recommend, "a question needs a recommendation: --recommend")}
    record["rounds"].append(word)
    return record


def do_judge(records: list, matter: str, args) -> dict:
    record = due(records, matter, "judge")
    word = "agree" if args.agree is not None else "object"
    record["rounds"][-1][word] = needed(getattr(args, word), f"--{word} needs its reason")
    return record


def do_found(records: list, matter: str, args) -> dict:
    found = {"answer": needed(args.answer, "the answer is empty"),
             "source": needed(args.source, "an answer needs its source: --source")}
    record = next((r for r in records if r["matter"] == matter), None)
    if record is None:
        record = new(records, matter, "question")
    elif record["kind"] == "fact" or record.get("found"):
        raise Refused(f"the check of this matter is over: {record['next_action']}")
    record["found"] = found
    return record


def do_fact(records: list, matter: str, args) -> dict:
    return new(records, matter, "fact", source=needed(args.source, "a fact needs its evidence: --source"))


def do_changed(records: list, matter: str, args) -> dict:
    fields = {name: needed(getattr(args, name), f"--{name}: {label.lower()}?") for name, label in CHANGED.items()}
    for name in ("was", "now"):
        if not SOURCED.search(fields[name]):
            raise Refused(f"--{name} needs a source that can be checked (file:line, a URL, a command in backticks); "
                          "without one it is an opinion, which challenges the decision, and the decision stands")
    number = NAMED.search(fields["decision"])
    if len(NAMED.sub("", fields["decision"]).split()) < 3:
        raise Refused("--decision: the user's own words" + (f", not only {number.group(0)}" if number else ""))
    return new(records, matter, "changed", **fields)


def package(records: list) -> dict:
    waiting = [r for r in records if step(r) == "wait_end"]
    if not waiting:
        raise Refused("nothing waits for the end of this stage")
    for record in waiting:
        record["released"] = True
        record["next_action"] = action(record)
    return {"next": "architect", "matters": [r["matter"] for r in waiting],
            "next_action": "Give all of them to the architect (Decide) in one call, then its words to the judge "
                           "(`Mode: answer`) in one call; record each word per matter."}


def validate(records) -> list:
    """Problems of a stored history; it is written only by this script."""
    if not isinstance(records, list):
        return ["expected a list"]
    problems = []
    for index, record in enumerate(records, 1):
        if not (isinstance(record, dict) and all(isinstance(record.get(k), str) and record[k].strip()
                                                 for k in ("matter", "date", "next_action"))
                and record.get("kind") in KINDS and record.get("when") in ("now", "end")
                and isinstance(record.get("rounds"), list) and all(isinstance(r, dict) for r in record["rounds"])):
            problems.append(f"[{index}]: expected matter, kind, when, date, next_action and rounds (pre_user.py writes them)")
            continue
        rounds = record["rounds"]
        if record["kind"] == "changed" and not all(record.get(name) for name in CHANGED):
            problems.append(f"[{index}]: a changed fact needs {', '.join(CHANGED)}")
        whole = all(("source" in r if "answer" in r else "ask" in r and "recommend" in r) for r in rounds)
        if not whole or len(rounds) > LIMIT or any("object" not in r for r in rounds[:-1]):
            problems.append(f"[{index}]: at most {LIMIT} rounds, each the architect's word and the judge's, none removed")
        elif record["kind"] == "error" or record.get("reserved"):
            if any("answer" in r for r in rounds):
                problems.append(f"[{index}]: an error or a decision of the user is never settled by an answer")
    return problems


def unsettled(records: list) -> list:
    """The matters whose check is not finished: a plan does not end with one."""
    return [r["matter"] for r in records if step(r) in ("wait_end", "architect", "judge")]


COMMANDS = {"open": do_open, "found": do_found, "fact": do_fact, "changed-fact": do_changed, "architect": do_architect, "judge": do_judge}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--project", type=Path, default=Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()))
    commands = parser.add_subparsers(dest="command", required=True)
    sub = {name: commands.add_parser(name) for name in (*COMMANDS, "package", "show")}
    for name, command in sub.items():
        command.add_argument("--store", required=True)
        if name in COMMANDS:
            command.add_argument("--matter", required=True)
    sub["open"].add_argument("--looked", required=True)
    sub["open"].add_argument("--when", choices=("now", "end"), default="now")
    sub["open"].add_argument("--kind", choices=("question", "error", "look"), default="question")
    sub["open"].add_argument("--reserved", choices=RESERVED)
    sub["open"].add_argument("--no-test")
    sub["found"].add_argument("--answer", required=True)
    sub["found"].add_argument("--source", required=True)
    sub["fact"].add_argument("--source", required=True)
    for name in CHANGED:
        sub["changed-fact"].add_argument(f"--{name}", required=True)
    word = sub["architect"].add_mutually_exclusive_group(required=True)
    word.add_argument("--answer")
    word.add_argument("--ask")
    sub["architect"].add_argument("--source")
    sub["architect"].add_argument("--recommend")
    word = sub["judge"].add_mutually_exclusive_group(required=True)
    word.add_argument("--agree")
    word.add_argument("--object")
    args = parser.parse_args()
    project = args.project.resolve()
    try:
        path = lost_report.store_path(project, args.store)
        records = lost_report.load(path, KEY, HEADING)
        problems = validate(records)
        if problems:
            raise Refused(f"{args.store}: {KEY}{problems[0]}")
        if args.command == "show":
            out = {KEY: records}
        elif args.command == "package":
            out = package(records)
        else:
            matter = needed(args.matter, "--matter is empty")
            out = answer(COMMANDS[args.command](records, matter, args))
        if args.command != "show":
            lost_report.save(path, records, KEY, HEADING)
    except (Refused, OSError, ValueError, KeyError, TypeError) as error:
        print(json.dumps({"error": f"{error}"}, ensure_ascii=True))
        return 1
    print(json.dumps(out, ensure_ascii=True, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
