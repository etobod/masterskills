#!/usr/bin/env python3
"""Record what a plan leaves for later, by the golden rule: one `U` file per plan, or a stuck file.

    leftover.py --plan <plan path> --part errors|old --record loc/tmp/failure.json
    leftover.py --plan <plan path> --part errors|look --text "<the entry>"
    leftover.py --quick <NNN> --part errors --record loc/tmp/failure.json
    leftover.py --ci-run <databaseId>

Every loop that fixes in rounds (the plan check, the review, loc-qa's tests, loc-debug)
gets 3 rounds alone and 3 with the architect. What is still wrong after that is an
`errors` entry:

- in an open `loc-director` course (`## Course` in `loc/PRD.md`, state open), when the
  plan was not made from a stuck file, it goes to the plan's stuck file: the director
  plans and builds it once more;
- otherwise, and always for `old` (a failing test the plan did not cause, also under
  Errors) and `look` (what only a person can judge), it goes to the plan's one `U` file
  (`NNN-U-user-…`), with the parts Errors and To look at.

A question never comes here: each has its own file (`next_number.py --type question`).

The file of the plan is found by its `**Source:**` naming the plan's file; the first entry
creates it with `next_number.py`, so a second failure never makes a second file. An
entry is one `- ` line: where the problem is and what it is, then `; evidence: <what shows it is
real>` (or `; judge: <its word>`), `; suggest: <what to do>` and, for `look`, `; no test: <why no
test or screenshot that can be run here settles it>`: one that can is run first. One without them
is refused, `problems` names what lacks: complete it and run again. An entry an open file already
has gets one `seen again` line there, `"known": true`, and nothing is written twice.

Work outside a plan names itself with `--source` in place of `--plan`; its file is found by that
`**Source:**`. A `loc-debug` run gives the number of its open quick, `--quick`: the Source is then
`quick <NNN> — <its title>`.

A failing test is a record (`--record`, always for `old`): a JSON file with the keys that
`failure_signature.py --keys` prints. Its signature is worked out here, and an open file of any
work item that already has it owns the failure: that file gets one `seen again` line and is
named, `"known": true`, and no other file is made. Any other signature is a new problem.

`--ci-run` takes a failed GitHub Actions run after a push, with or without a course: it reads the
log of its failed steps with `gh`, splits it into single tests and compares each the same way. The
new ones go as records into one `stuck` file of that run, its address in `**Source:**`; with none
new there is no file. Prints {"run": <url>, "file": <path or null>, "new": [<test>], "known":
[{"test", "file"}]}; exit 1 with {"error"} and no file when `gh` cannot be used.

Prints JSON {"file": "loc/inbox/031-U-user-plan-030.md", "part": "errors", "kind": "user",
"created": true}, for a record also "known" and "signature". Exit 1 when the plan file does not
exist or the record is incomplete (`problems` names what lacks, nothing is written), 2 on a bad
argument.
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
from inbox_summary import read_title  # noqa: E402

PARTS = {"errors": "## Errors", "old": "## Errors", "look": "## To look at"}
STUCK_PART = "### What remains"
SOURCE = re.compile(r"^\*\*Source:\*\*[ \t]*(.*)$", re.M)
STUCK_NAME = re.compile(r"\d{3,}-(?:U-)?stuck-[^\s`/\\)]+\.md")
USER_NAME = re.compile(r"\d{3,}-(?:U-)?user-")
PLAN_NAME = re.compile(r"^(\d{3,})-plan-(.+)\.md$")
COMMENT = re.compile(r"<!--.*?-->", re.S)
PLACEHOLDER = re.compile(r"^<(?!!--)[^\n]*>$|^\{[A-Z_]+\}$")
SUGGEST = re.compile(r"\bsuggest:\s*([^\n]+)", re.I)
QUESTION_NAME = re.compile(r"\d{3,}-(?:U-)?question-")
RECOMMENDED = re.compile(r"^- \*\*A \(recommended\)\*\*[ \t]*[—–-]?[ \t]*(.*)$", re.M)
NEXT_ACTION = re.compile(r"^\*\*Next action:\*\*[ \t]*(.*)$", re.M)
LABEL = re.compile(r"(?:^|;)\s*(evidence|judge|last error|no test|suggest):\s*", re.I)
NEXT_NUMBER = Path(__file__).resolve().parent / "next_number.py"


def _section_text(text: str, heading: str) -> str:
    lines = text.split("\n")
    start = next((i for i, line in enumerate(lines) if line.rstrip() == heading), None)
    if start is None:
        return ""
    is_sub = heading.startswith("### ")
    end = next(
        (i for i in range(start + 1, len(lines))
         if lines[i].startswith("## ") or (is_sub and lines[i].startswith("### "))),
        len(lines),
    )
    return "\n".join(lines[start + 1:end])


def _clean_entries(text: str) -> list:
    stripped = COMMENT.sub("", text)
    entries = []
    for raw in stripped.splitlines():
        line = raw.strip()
        if not line:
            continue
        if PLACEHOLDER.match(line):
            continue
        item = line[2:].strip() if line.startswith("- ") else line
        if not item or item.lower() == "none" or PLACEHOLDER.match(item):
            continue
        entries.append(item)
    return entries


def question_problems(text: str) -> list:
    """What an open `question` file lacks to be answered from the file alone."""
    problems = [f"missing non-empty {heading}" for heading in ("## Question", "## Context", "## Where it came up")
                if not _clean_entries(_section_text(text, heading))]
    for pattern, part, what in (
            (RECOMMENDED, _section_text(text, "## Options"), "option '- **A (recommended)** — …' under ## Options"),
            (NEXT_ACTION, text, "**Next action:** in the header, what is done once it is answered")):
        match = pattern.search(COMMENT.sub("", part))
        if not match or not _clean_entries(match.group(1)):
            problems.append(f"missing {what}")
    return problems


def answered(path: Path) -> bool:
    """A question whose `## Resolution` holds the user's answer."""
    return bool(_clean_entries(_section_text(path.read_text(encoding="utf-8"), "## Resolution")))


def validate_handoff(path: Path) -> list:
    """Validate an active `user`, `stuck` or `question` handoff file; historical `done/` files are never re-validated."""
    if path.parent.name == "done":
        return []
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        return [f"cannot be read: {error}"]
    problems = []
    source = SOURCE.search(text)
    source_val = COMMENT.sub("", source.group(1)).strip() if source else ""
    if not source_val or PLACEHOLDER.match(source_val):
        problems.append("missing non-empty **Source:**")
    if QUESTION_NAME.match(path.name):
        return problems + question_problems(text)
    is_stuck = bool(STUCK_NAME.match(path.name))
    headings = [STUCK_PART] if is_stuck else ["## Errors", "## To look at"]
    records, entries = [], []
    for heading in headings:
        found, rest = failure_signature.records_in(_section_text(text, heading))
        records += found
        entries += _clean_entries(rest)
    for record in records:
        problems += [f"failing test {record['test']}: {problem}" for problem in failure_signature.problems(record)]
    if is_stuck:
        has_problem = bool(records) or any(SUGGEST.sub("", e).strip(" -—–;:,.") for e in entries)
        if not has_problem:
            problems.append("missing non-empty ### What remains")
    else:
        has_problem = bool(records) or any(SUGGEST.sub("", e).strip(" -—–;:,.") for e in entries)
        if not has_problem:
            problems.append("missing problem/evidence under ## Errors or ## To look at")
    has_suggest = bool(records)  # a record names its next action itself
    for entry in entries:
        match = SUGGEST.search(entry)
        if match:
            action = match.group(1).strip()
            if action and action.lower() != "none" and not PLACEHOLDER.match(action):
                has_suggest = True
                break
    if not has_suggest:
        problems.append("missing 'suggest:' with a recommended action")
    return problems


def plan_file(project: Path, plan: str):
    name = Path(plan).name
    for folder in ("inbox", "inbox/done"):
        path = project / "loc" / folder / name
        if path.is_file():
            return path
    return None


def in_course(project: Path) -> bool:
    try:
        text = (project / "loc" / "PRD.md").read_text(encoding="utf-8")
    except OSError:
        return False
    _, section, _ = course.split(text)
    return section is not None and course.is_open(section)


def from_stuck(plan_text: str) -> bool:
    source = SOURCE.search(plan_text)
    return bool(source and STUCK_NAME.search(source.group(1)))


def find(project: Path, kind: str, plan_name: str = "", source_text: str = ""):
    """The open file of a plan (its name in `**Source:**`), or of work outside one (the whole `**Source:**`)."""
    name = USER_NAME if kind == "user" else re.compile(r"\d{3,}-(?:U-)?stuck-")
    for path in sorted((project / "loc" / "inbox").glob("*.md")):
        if not name.match(path.name):
            continue
        source = SOURCE.search(path.read_text(encoding="utf-8", errors="replace"))
        if source and (plan_name in source.group(1) if plan_name else source.group(1).strip() == source_text.strip()):
            return path
    return None


def quick_source(path: Path) -> str:
    """The `**Source:**` of what a quick leaves: its number and title, readable once the quick is in `done/`."""
    title = re.sub(r"^\d+\s*—\s*", "", read_title(path))
    return f"quick {path.name.split('-', 1)[0]} — {title}"


def slug_of(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:50] or "work"


def create(project: Path, kind: str, plan_path: Path = None, source: str = None) -> Path:
    if plan_path is not None:
        match = PLAN_NAME.match(plan_path.name)
        number, topic = (match.group(1), match.group(2)) if match else ("?", plan_path.stem)
        name, slug = f"Plan {number}", f"plan-{number}-{topic}"[:50]
        source = f"loc/inbox/{'done/' if plan_path.parent.name == 'done' else ''}{plan_path.name}"
    else:
        name, slug = source, slug_of(source)
    return new_file(project, kind, slug, f"{name}: for you" if kind == "user" else f"{name}: left after round 6",
                    source, "leftover.py")


def new_file(project: Path, kind: str, slug: str, title: str, source: str, by: str) -> Path:
    result = subprocess.run(
        [sys.executable, "-B", str(NEXT_NUMBER), "--project", str(project), "--type", kind,
         "--slug", slug, "--title", title, "--source", source, "--by", by],
        capture_output=True, text=True, encoding="utf-8")
    data = json.loads(result.stdout or "{}")
    if result.returncode != 0 or not data.get("path"):
        raise SystemExit(f"next_number.py failed: {result.stdout}{result.stderr}")
    return project / data["path"]


def add(path: Path, heading: str, entry: str) -> None:
    text = path.read_text(encoding="utf-8")
    lines = text.split("\n")
    start = next(i for i, line in enumerate(lines) if line.rstrip() == heading)
    end = next((i for i in range(start + 1, len(lines))
                if lines[i].startswith("## ") or (heading.startswith("### ") and lines[i].startswith("### "))),
               len(lines))
    while end > start + 1 and not lines[end - 1].strip():
        end -= 1
    lines[end:end] = entry.strip("\n").split("\n")
    path.write_text("\n".join(lines), encoding="utf-8")


def fields_of(entry: str) -> tuple:
    """(what is wrong and where, {label: value}) of one entry of text."""
    text = " ".join(entry.strip().removeprefix("- ").split())
    parts = LABEL.split(text)
    values = {parts[i].lower(): parts[i + 1].strip(" ;") for i in range(1, len(parts), 2)}
    return parts[0].strip(" ;"), {label: value for label, value in values.items()
                                  if value and value.lower() != "none" and not PLACEHOLDER.match(value)}


def entry_problems(entry: str, part: str) -> list:
    """What an entry lacks before the user may get it (PRD 1.2.5): real, a suggestion, nothing else can settle it."""
    what, fields = fields_of(entry)
    problems = [] if what else ["what is wrong, and where, comes first"]
    if not {"evidence", "judge", "last error"} & set(fields):
        problems.append("evidence: <what shows it is real: a run, file:line, a screenshot> (or judge: <its word>)")
    if "suggest" not in fields:
        problems.append("suggest: <what to do about it>")
    if part == "look" and "no test" not in fields:
        problems.append("no test: <why no test or screenshot that can be run here settles it>; one that can is run first")
    return problems


def known_entry(project: Path, entry: str) -> tuple:
    """(file, line index) of the open `user` or `stuck` file that already has this entry, or (None, None)."""
    what = fields_of(entry)[0].lower()
    for path in sorted((project / "loc" / "inbox").glob("*.md")):
        if not (USER_NAME.match(path.name) or STUCK_NAME.match(path.name)):
            continue
        for index, line in enumerate(path.read_text(encoding="utf-8", errors="replace").split("\n")):
            if line.startswith("- ") and fields_of(line)[0].lower() == what:
                return path, index
    return None, None


def entry_again(path: Path, index: int, entry: str, source: str) -> None:
    """One line under the entry that is already there: who met it again, in its words."""
    lines = path.read_text(encoding="utf-8").split("\n")
    text = " ".join(entry.strip().removeprefix("- ").split())
    line = f"  - seen again: {source} — {text[LABEL.search(text).start():].strip(' ;')}"
    end = index + 1
    while end < len(lines) and lines[end].startswith("  "):
        end += 1
    if line not in lines[index:end]:
        lines.insert(end, line)
        path.write_text("\n".join(lines), encoding="utf-8")


def seen_again(path: Path, record: dict) -> None:
    """One line in the record that already holds this failure: who met it again and how."""
    lines = path.read_text(encoding="utf-8").split("\n")
    line = f"  - seen again: {record['source']} — {' '.join(record['evidence'].split())}"
    at = lines.index(f"  - signature: {record['signature']}") + 1
    end = at
    while end < len(lines) and lines[end].startswith("  - seen again: "):
        end += 1
    if line not in lines[at:end]:
        lines.insert(end, line)
        path.write_text("\n".join(lines), encoding="utf-8")


def gh(project: Path, *args) -> tuple:
    """(exit code, output, error) of the GitHub CLI; OSError when it is missing."""
    result = subprocess.run([shutil.which("gh") or "gh", *args], cwd=project, capture_output=True, timeout=300)
    return result.returncode, result.stdout.decode("utf-8", "replace"), result.stderr.decode("utf-8", "replace")


def ci_run(project: Path, run: str) -> tuple:
    """(exit code, answer) for one failed CI run: a `stuck` file only for failures no open file has."""
    try:
        code, out, error = gh(project, "run", "view", run, "--json", "workflowName,url,status")
        data = json.loads(out) if code == 0 else {}
        if not data:
            return 1, {"error": f"gh cannot read run {run}: {error.strip()}"}
        if data["status"] != "completed":
            return 1, {"error": f"run {run} is {data['status']}, not completed"}
        code, log, error = gh(project, "run", "view", run, "--log-failed")
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as problem:
        return 1, {"error": f"gh cannot be used: {problem}"}
    if code == 4:  # `gh help exit-codes`: authentication required
        return 1, {"error": f"gh has no access: {error.strip()}"}
    workflow, url = data["workflowName"] or "CI", data["url"]
    path, new, known = None, [], []
    for record in failure_signature.ci_failures(log if code == 0 else "", workflow, run, error.strip()):
        jobs = ", ".join(record.pop("jobs"))
        record.update(source=url, evidence=f"{time.strftime('%Y-%m-%d')}, CI after a push, {workflow}: {jobs}")
        owner = failure_signature.known(project, record["signature"])
        if owner is not None:
            seen_again(owner, record)
            known.append({"test": record["test"], "file": owner.relative_to(project).as_posix()})
            continue
        if path is None:
            path = new_file(project, "stuck", f"ci-{slug_of(workflow)}"[:50], f"CI failed: {workflow}",
                            f"git push: {url}", "CI check after push")
        add(path, STUCK_PART, failure_signature.render(record))
        new.append(record["test"])
    return 0, {"run": url, "file": path.relative_to(project).as_posix() if path else None, "new": new, "known": known}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--project", type=Path,
                        default=Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()))
    whose = parser.add_mutually_exclusive_group(required=True)
    whose.add_argument("--plan", help="the plan's path, in loc/inbox/ or loc/inbox/done/")
    whose.add_argument("--source", help="work outside a plan, in a few words")
    whose.add_argument("--quick", metavar="NNN", help="the number of the open quick of a loc-debug run")
    whose.add_argument("--ci-run", metavar="ID", help="the databaseId of a failed GitHub Actions run")
    parser.add_argument("--part", choices=sorted(PARTS))
    what = parser.add_mutually_exclusive_group()
    what.add_argument("--text")
    what.add_argument("--record", type=Path, help="a JSON file with one failing test")
    args = parser.parse_args()
    if args.ci_run is not None:
        if args.part or args.text is not None or args.record or not re.fullmatch(r"\d+", args.ci_run):
            parser.error("--ci-run takes the run's databaseId and nothing else")
        code, answer = ci_run(args.project.resolve(), args.ci_run)
        print(json.dumps(answer, ensure_ascii=False))
        return code
    if args.part is None or (args.record is None and not (args.text or "").strip()):
        parser.error("--part and a non-empty --text or --record are required")
    if args.part == "old" and args.record is None:
        parser.error("an old error is a failing test: give --record")
    if args.part == "look" and args.record is not None:
        parser.error("a failing test is never `look`")
    project = args.project.resolve()
    plan_path = None
    if args.quick:
        found = sorted((project / "loc" / "inbox").glob(f"{args.quick}-quick-*.md"))
        if not found:
            print(json.dumps({"error": f"no open quick {args.quick} in loc/inbox/"}))
            return 1
        args.source = quick_source(found[0])
    if args.plan:
        plan_path = plan_file(project, args.plan)
        if plan_path is None:
            print(json.dumps({"error": f"no plan {args.plan}"}))
            return 1
    result = {}
    if args.record is not None:
        try:
            given = failure_signature.load(project / args.record, project, args.source or f"loc/inbox/{plan_path.name}")
        except (OSError, ValueError) as error:
            print(json.dumps({"error": f"{args.record} cannot be read: {error}"}))
            return 1
        record, problems = failure_signature.complete(given)
        if problems:
            print(json.dumps({"error": "the record is incomplete, nothing is written", "problems": problems},
                             ensure_ascii=False))
            return 1
        owner = failure_signature.known(project, record["signature"])
        result = {"known": owner is not None, "signature": record["signature"]}
        if owner is not None:
            seen_again(owner, record)
            print(json.dumps({"file": owner.relative_to(project).as_posix(), "part": args.part,
                              "kind": "stuck" if STUCK_NAME.match(owner.name) else "user", "created": False, **result},
                             ensure_ascii=False))
            return 0
        text = failure_signature.render(record)
    else:
        text = args.text.strip()
        problems = entry_problems(text, args.part)
        if problems:
            print(json.dumps({"error": "the entry is incomplete, nothing is written", "problems": problems},
                             ensure_ascii=False))
            return 1
        owner, index = known_entry(project, text)
        if owner is not None:
            entry_again(owner, index, text, args.source or f"loc/inbox/{plan_path.name}")
            print(json.dumps({"file": owner.relative_to(project).as_posix(), "part": args.part,
                              "kind": "stuck" if STUCK_NAME.match(owner.name) else "user", "created": False,
                              "known": True}, ensure_ascii=False))
            return 0
        if not text.startswith("- "):
            text = f"- {text}"
    stuck = (args.part == "errors" and in_course(project)
             and not (plan_path and from_stuck(plan_path.read_text(encoding="utf-8", errors="replace"))))
    kind = "stuck" if stuck else "user"
    path = find(project, kind, plan_path.name if plan_path else "", args.source or "")
    created = path is None
    if created:
        path = create(project, kind, plan_path, args.source)
    add(path, STUCK_PART if stuck else PARTS[args.part], text)
    print(json.dumps({"file": path.relative_to(project).as_posix(), "part": args.part, "kind": kind,
                      "created": created, **result}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
